from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Avg, Q
from django.db.models.functions import Round
from django.utils import timezone
from functools import wraps
from .models import Product, Review
from .forms import ReviewForm


def staff_required_403(view_func):
    @login_required
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_staff:
            raise PermissionDenied
        return view_func(request, *args, **kwargs)
    return _wrapped_view


def product_list(request):
    products = Product.objects.all().order_by('product_code')
    return render(request, 'store/product_list.html', {
        'products': products,
        'page_title': '取扱商品一覧',
    })


def product_detail(request, product_code):
    product = get_object_or_404(Product, pk=product_code)
    if request.method == 'POST':
        form = ReviewForm(request.POST, product=product)
        if form.is_valid():
            review = form.save(commit=False)
            review.product = product
            review.save()
            return redirect('product_detail', product_code=product.product_code)
    else:
        form = ReviewForm(product=product)

    reviews = product.reviews.all().order_by('-created_at')
    return render(request, 'store/product_detail.html', {
        'product': product,
        'reviews': reviews,
        'form': form,
    })


@staff_required_403
def marketing_report(request):
    reviews = Review.objects.select_related('product').all().order_by(
        'product__product_code', '-created_at'
    )
    now = timezone.now()
    negations = ['不満はありません', 'ありません', 'ないです', '重くない', 'なく快適', '感じませんでした']

    for review in reviews:
        has_negation = any(word in review.comment for word in negations)
        if review.rating <= 2 and not has_negation:
            review.flag = '要対応'
        else:
            review.flag = '正常'

        delta = now - review.created_at
        review.days_ago = max(0, delta.days)

    return render(request, 'store/report.html', {
        'reviews': reviews,
    })


@staff_required_403
def marketing_dashboard(request):
    tier = request.GET.get('tier', 'all')
    if tier == 'premium':
        products_qs = Product.objects.filter(base_price__gte=15000)
        reviews_qs = Review.objects.filter(product__base_price__gte=15000)
    else:
        tier = 'all'
        products_qs = Product.objects.all()
        reviews_qs = Review.objects.all()

    kpi = reviews_qs.aggregate(
        total_reviews=Count('id'),
        avg_rating=Round(Avg('rating'), 2),
        low_rating_count=Count('id', filter=Q(rating__lte=2)),
        high_rating_count=Count('id', filter=Q(rating__gte=4)),
    )
    total = kpi['total_reviews'] or 1
    kpi['satisfaction_rate'] = round((kpi['high_rating_count'] / total) * 100, 1)

    product_stats = list(products_qs.annotate(
        review_count=Count('reviews'),
        avg_score=Round(Avg('reviews__rating'), 2),
        low_count=Count('reviews', filter=Q(reviews__rating__lte=2)),
    ))

    for item in product_stats:
        if item.review_count > 0:
            avg_val = float(item.avg_score or 0)
            risk = (item.low_count * 10) / item.review_count * (6.0 - avg_val)
            item.risk_score = round(risk, 1)
        else:
            item.risk_score = 0.0

    product_stats.sort(key=lambda x: x.risk_score, reverse=True)

    category_stats = products_qs.values('category').annotate(
        review_count=Count('reviews'),
        avg_score=Round(Avg('reviews__rating'), 2),
    ).order_by('-review_count')

    negation_q = (
        Q(comment__icontains='不満はありません') |
        Q(comment__icontains='ありません') |
        Q(comment__icontains='ないです') |
        Q(comment__icontains='重くない') |
        Q(comment__icontains='なく快適') |
        Q(comment__icontains='感じませんでした')
    )
    valid_reviews = reviews_qs.exclude(negation_q)

    topics = [
        ('バッテリー', Q(comment__icontains='バッテリー') | Q(comment__icontains='充電') | Q(comment__icontains='電池')),
        ('接続不良', Q(comment__icontains='接続') | Q(comment__icontains='ペアリング') | Q(comment__icontains='途切れ')),
        ('重い・サイズ', Q(comment__icontains='重い') | Q(comment__icontains='大きい') | Q(comment__icontains='サイズ')),
        ('発熱・騒音', Q(comment__icontains='発熱') | Q(comment__icontains='騒音') | Q(comment__icontains='熱い') | Q(comment__icontains='うるさい')),
        ('価格・コスパ', Q(comment__icontains='価格') | Q(comment__icontains='高い') | Q(comment__icontains='コスパ')),
        ('初期不良・故障', Q(comment__icontains='初期不良') | Q(comment__icontains='故障') | Q(comment__icontains='壊れ')),
        ('操作性・UI', Q(comment__icontains='操作性') | Q(comment__icontains='使いにくい') | Q(comment__icontains='わかりにくい')),
        ('梱包・説明書', Q(comment__icontains='説明書') | Q(comment__icontains='梱包') | Q(comment__icontains='箱')),
    ]

    topic_labels = []
    topic_counts = []
    for label, query in topics:
        topic_labels.append(label)
        topic_counts.append(valid_reviews.filter(query).count())

    chart_data = {
        'product_labels': [p.product_code for p in product_stats],
        'product_names': [p.name for p in product_stats],
        'product_avg_scores': [float(p.avg_score or 0) for p in product_stats],
        'product_low_counts': [p.low_count for p in product_stats],
        'category_labels': [c['category'] for c in category_stats],
        'category_counts': [c['review_count'] for c in category_stats],
        'topic_labels': topic_labels,
        'topic_counts': topic_counts,
    }

    return render(request, 'store/dashboard.html', {
        'kpi': kpi,
        'product_stats': product_stats,
        'chart_data': chart_data,
        'excluded_negations': reviews_qs.filter(negation_q).count(),
        'tier': tier,
    })