from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Avg, Q, FloatField
from django.db.models.functions import Round
from .models import Product, Review


def product_list(request):
    products = Product.objects.all().order_by('product_code')
    return render(request, 'store/product_list.html', {
        'products': products,
        'page_title': '取扱商品一覧',
    })


def product_detail(request, product_code):
    product = get_object_or_404(Product, pk=product_code)
    reviews = product.reviews.all().order_by('-created_at')
    return render(request, 'store/product_detail.html', {
        'product': product,
        'reviews': reviews,
    })


@login_required
def marketing_report(request):
    reviews = Review.objects.select_related('product').all().order_by(
        'product__product_code', '-created_at'
    )
    return render(request, 'store/report.html', {
        'reviews': reviews,
    })


@login_required
def marketing_dashboard(request):
    """Django ORM 集約関数によるBIマーケティング・ダッシュボード"""
    # 1. 全体KPI集計（aggregate）
    kpi = Review.objects.aggregate(
        total_reviews=Count('id'),
        avg_rating=Round(Avg('rating'), 2),
        low_rating_count=Count('id', filter=Q(rating__lte=2)),
        high_rating_count=Count('id', filter=Q(rating__gte=4)),
    )
    total = kpi['total_reviews'] or 1
    kpi['satisfaction_rate'] = round((kpi['high_rating_count'] / total) * 100, 1)

    # 2. 商品別パフォーマンス集計（annotate + 条件付きCount）
    product_stats = Product.objects.annotate(
        review_count=Count('reviews'),
        avg_score=Round(Avg('reviews__rating'), 2),
        low_count=Count('reviews', filter=Q(reviews__rating__lte=2)),
    ).order_by('-low_count', 'avg_score')

    # 3. カテゴリ別集計（Chart.js ドーナツグラフ用）
    category_stats = Product.objects.values('category').annotate(
        review_count=Count('reviews'),
        avg_score=Round(Avg('reviews__rating'), 2),
    ).order_by('-review_count')

    # 4. 不満トピック別出現件数（打ち消し表現を除外した精密ORMフィルタリング）
    negation_q = Q(comment__icontains='不満はありません') | Q(comment__icontains='ありません') | Q(comment__icontains='ないです') | Q(comment__icontains='感じませんでした')
    valid_reviews = Review.objects.exclude(negation_q)

    topics = [
        ('バッテリー', Q(comment__icontains='バッテリー') | Q(comment__icontains='充電')),
        ('接続不良', Q(comment__icontains='接続') | Q(comment__icontains='ペアリング')),
        ('重い・サイズ', Q(comment__icontains='重い') | Q(comment__icontains='サイズ')),
        ('発熱・騒音', Q(comment__icontains='発熱') | Q(comment__icontains='騒音') | Q(comment__icontains='熱く')),
        ('価格・コスパ', Q(comment__icontains='価格') | Q(comment__icontains='コスパ')),
        ('初期不良・故障', Q(comment__icontains='初期不良') | Q(comment__icontains='故障') | Q(comment__icontains='電源が入らなくなる')),
        ('操作性・UI', Q(comment__icontains='操作性') | Q(comment__icontains='初期設定')),
        ('梱包・説明書', Q(comment__icontains='説明書') | Q(comment__icontains='梱包')),
    ]

    topic_labels = []
    topic_counts = []
    for label, query in topics:
        topic_labels.append(label)
        topic_counts.append(valid_reviews.filter(query).count())

    # Chart.js へ安全に渡すJSONデータ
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
        'excluded_negations': Review.objects.filter(negation_q).count(),
    })