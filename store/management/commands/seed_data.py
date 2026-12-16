import random
from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from store.models import Product, Review

class Command(BaseCommand):
    help = '分析バリエーションを拡充したEC商品8種・レビュー150件を一括投入します'

    def handle(self, *args, **options):
        Review.objects.all().delete()
        Product.objects.all().delete()

        products_data = [
            ('PRD-001', 'ノイズキャンセリングヘッドホン Pro', 'オーディオ', 24800, '業界最高クラスの遮音性と30時間バッテリー'),
            ('PRD-002', '完全ワイヤレスイヤホン Lite', 'オーディオ', 6980, '軽量コンパクトで通勤・通学に最適'),
            ('PRD-003', '4K対応 27インチ USB-Cモニター', 'PC周辺機器', 42000, 'ケーブル1本で給電と映像出力が可能'),
            ('PRD-004', '静音ワイヤレスメカニカルキーボード', 'PC周辺機器', 13500, 'オフィスでも気兼ねなく使える静音赤軸モデル'),
            ('PRD-005', 'スマート加湿空気清浄機 AirPure', '生活家電', 19800, 'スマホアプリ連携・PM2.5センサー搭載'),
            ('PRD-006', '急速充電モバイルバッテリー 20000mAh', 'モバイル', 5480, 'ノートPCも充電できるPD 65W高出力対応'),
            ('PRD-007', 'エルゴノミクス縦型ワイヤレスマウス', 'PC周辺機器', 4200, '手首の疲労を軽減する人間工学デザイン'),
            ('PRD-008', 'スマートLEDデスクライト EyeCare', '生活家電', 7800, '自動調光機能付き・ブルーライト軽減モデル'),
        ]

        products = {}
        for code, name, cat, price, desc in products_data:
            products[code] = Product.objects.create(
                product_code=code, name=name, category=cat, base_price=price, description=desc
            )

        # 多様な不満ワード（8カテゴリ）・打ち消しトラップ・ポジティブ表現のコーパス
        complaint_templates = [
            ("バッテリー", 2, "充電の減りが異常に早く、外出先でバッテリーが半日も持ちません。"),
            ("バッテリー", 1, "フル充電してもすぐにバッテリー残量が低下してしまい使い物にならない。"),
            ("接続不良", 2, "Bluetoothの接続が頻繁に切れる。ペアリングのやり直しがストレスです。"),
            ("接続不良", 1, "PCとの接続が不安定で、作業中に何度も認識が外れます。"),
            ("重い・サイズ", 3, "性能は良いが本体がかなり重いので、毎日の持ち運びには向きません。"),
            ("重い・サイズ", 2, "想像していたよりもサイズが大きく、デスク上で場所を取りすぎます。"),
            ("発熱・騒音", 2, "長時間使っていると本体がかなり発熱し、ファンの騒音も気になります。"),
            ("発熱・騒音", 1, "充電中の発熱が凄まじく、触れないほど熱くなるのが怖いです。"),
            ("価格・コスパ", 3, "機能は十分ですが、他社製品と比べると価格が高すぎてコスパが悪いです。"),
            ("初期不良・故障", 1, "購入してわずか2週間で電源が入らなくなる初期不良に遭遇しました。"),
            ("操作性・UI", 2, "専用アプリの操作性が直感的ではなく、初期設定に1時間以上かかりました。"),
            ("梱包・説明書", 3, "日本語の説明書が分かりづらく、付属品の梱包も雑な印象を受けました。"),
        ]

        negation_traps = [
            (5, "以前は他社製でバッテリー持ちに悩んでいましたが、この商品は全く不満はありません！"),
            (5, "重いと聞いていましたが実際に持つと全然重くないし、接続が切れることもありません。"),
            (4, "価格が高いかと思いましたが、使ってみるとコスパが悪いとは一切感じませんでした。"),
            (5, "発熱や騒音の心配をしていましたが、驚くほど静かで熱くなることもなく快適です。"),
            (4, "初期設定が難しいという口コミもありましたが、特に使いにくくはないです。大満足。"),
        ]

        positive_templates = [
            (5, "デザインも質感も最高です。毎日仕事で使っていますが効率が劇的に上がりました。"),
            (5, "発送も早く梱包も丁寧でした。音質・機能ともに期待以上のクオリティです。"),
            (4, "全体的にバランスが良く、初めてこのジャンルの製品を買う人にも自信を持って勧められます。"),
            (4, "シンプルで使いやすく、家族用にもう一台追加購入を検討しています。"),
        ]

        now = timezone.now()
        reviews_to_create = []

        # 商品ごとに偏り（弱点）を持たせてリアルな分析結果が出るように生成（計150件）
        product_bias = {
            'PRD-001': ['価格・コスパ', '重い・サイズ'],
            'PRD-002': ['バッテリー', '接続不良'],
            'PRD-003': ['価格・コスパ', '梱包・説明書'],
            'PRD-004': ['接続不良', '操作性・UI'],
            'PRD-005': ['発熱・騒音', '操作性・UI'],
            'PRD-006': ['発熱・騒音', '重い・サイズ'],
            'PRD-007': ['初期不良・故障', '操作性・UI'],
            'PRD-008': ['接続不良', '梱包・説明書'],
        }

        for i in range(150):
            code = random.choice(list(products.keys()))
            product = products[code]
            days_ago = random.randint(0, 60)
            created_at = now - timedelta(days=days_ago, hours=random.randint(0, 23))

            roll = random.random()
            if roll < 0.45:
                # 商品の弱点に紐づく不満レビュー（45%）
                target_topics = product_bias[code]
                candidates = [c for c in complaint_templates if c[0] in target_topics]
                _, rating, comment = random.choice(candidates)
            elif roll < 0.65:
                # 打ち消しトラップレビュー（20%：キーワードを含むが実質高評価）
                rating, comment = random.choice(negation_traps)
            else:
                # 純粋な高評価レビュー（35%）
                rating, comment = random.choice(positive_templates)

            rev = Review(product=product, rating=rating, comment=comment)
            rev.save()
            # auto_now_add を上書きして過去60日分の時系列分布を作る
            Review.objects.filter(pk=rev.pk).update(created_at=created_at)

        self.stdout.write(self.style.SUCCESS('成功：商品8種・バリエーション拡張レビュー150件を生成しました！'))