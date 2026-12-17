# Ứng dụng phân tích giỏ hàng, chuỗi hành vi và đồng xuất hiện

Trong một cửa hàng trực tuyến, khách hàng thường mua nhiều sản phẩm trong cùng đơn hàng. Trong một nền tảng học tập, người dùng có thể xem tài liệu, làm bài kiểm tra và tham gia diễn đàn trong cùng một phiên. Những sự kiện xuất hiện cùng nhau có thể gợi ý sản phẩm liên quan, nội dung bổ trợ hoặc hành vi thường gặp.

**Association Rule Mining (khai phá luật kết hợp)** tìm các tập mục thường xuất hiện cùng nhau và tạo các luật dạng \(X\Rightarrow Y\). Ví dụ, luật có thể cho biết trong các giỏ hàng chứa bánh mì, một tỷ lệ nhất định cũng chứa sữa. Các thước đo như support, confidence và lift giúp phân biệt luật phổ biến, luật có độ tin cậy cao và luật có mức đồng xuất hiện cao hơn kỳ vọng độc lập.

Trong module AI_MACHINE_LEARNING, luật kết hợp là một cách chuyển dữ liệu giao dịch hoặc sự kiện thành bài toán tìm mẫu đồng xuất hiện, xây dựng đặc trưng và hỗ trợ quyết định. Bài học tập trung vào cách xác định đơn vị giao dịch, tính và diễn giải metric, khai phá frequent itemsets bằng Apriori/FP-Growth, áp dụng cho giỏ hàng và hành vi, đồng thời phân biệt luật kết hợp không có thứ tự thời gian với khai phá mẫu tuần tự.

Sau bài học, người học có thể:

1. Chuyển dữ liệu đơn hàng hoặc sự kiện thành transaction phù hợp với câu hỏi phân tích.
2. Phân biệt itemset, frequent itemset và association rule.
3. Tính support, confidence, lift, leverage và conviction.
4. Giải thích vì sao confidence cao chưa đủ chứng minh một luật hữu ích.
5. Mô tả Apriori và FP-Growth ở mức ý tưởng.
6. Dùng Python và mlxtend để khai phá luật từ dữ liệu giỏ hàng.
7. Ứng dụng luật vào gợi ý sản phẩm, phân tích đồng xuất hiện và hành vi trong phiên.
8. Phân biệt co-occurrence với quan hệ trước–sau trong chuỗi sự kiện.
9. Đánh giá độ ổn định, khả năng hữu ích và rủi ro diễn giải nhân quả.

## 1. Bài toán: tìm các mục thường xuất hiện cùng nhau

Giả sử một cửa hàng có lịch sử đơn hàng. Mỗi đơn hàng là một tập sản phẩm khách đã mua. Nhóm phân tích muốn trả lời:

- Những sản phẩm nào thường được mua cùng nhau?
- Nếu giỏ hàng hiện tại có một số sản phẩm, sản phẩm nào có thể gợi ý thêm?
- Một mặt hàng có thường xuất hiện cùng một mặt hàng khác hơn mức kỳ vọng theo độ phổ biến riêng của chúng không?
- Các sản phẩm nào có thể được đặt gần nhau hoặc dùng chung một chiến dịch?

Tương tự, với nền tảng học tập, mỗi phiên người dùng có thể chứa các sự kiện như mở bài học, xem video, làm quiz hoặc tải tài liệu. Phân tích đồng xuất hiện có thể cho biết các hoạt động thường được thực hiện trong cùng phiên.

### 1.1. Association rule là gì?

Một luật kết hợp có dạng:

\[
X\Rightarrow Y,
\]

trong đó X và Y là hai tập mục không rỗng, không giao nhau. Luật mô tả xu hướng Y xuất hiện trong các transaction có X.

Ví dụ:

\[
\{\text{bread}\}\Rightarrow\{\text{milk}\}.
\]

Luật này nói về mức độ sữa xuất hiện trong những giỏ hàng có bánh mì. Nó không khẳng định khách mua bánh mì trước rồi mới quyết định mua sữa. Mũi tên là quan hệ điều kiện trong dữ liệu giao dịch, không phải mũi tên thời gian và cũng không phải quan hệ nhân quả.

### 1.2. Itemset và frequent itemset

- **Itemset:** một tập gồm một hoặc nhiều mục, chẳng hạn {bread, milk}.
- **Support count:** số transaction có chứa toàn bộ item trong itemset.
- **Support:** tỷ lệ transaction chứa itemset trên tổng số transaction.
- **Frequent itemset:** itemset có support không thấp hơn ngưỡng min_support đã chọn.

Frequent itemsets là nguyên liệu để sinh association rules. Không phải mọi frequent itemset đều tạo ra luật hữu ích; luật còn cần được đánh giá bằng confidence, lift và các tiêu chí nghiệp vụ.

## 2. Xác định transaction trước khi khai phá luật

Chất lượng luật phụ thuộc mạnh vào cách định nghĩa một transaction. Cùng một tập sự kiện nhưng nếu thay đổi ranh giới giao dịch, support và confidence có thể thay đổi đáng kể.

### 2.1. Giỏ hàng là transaction

Trong phân tích bán lẻ:

- transaction_id thường là mã đơn hàng.
- item là mã sản phẩm hoặc nhóm sản phẩm.
- một transaction chứa tập các sản phẩm có trong đơn.

Nếu một đơn có ba dòng sản phẩm cùng mã do tách lô, có thể cần gộp thành một mục xuất hiện trong giỏ khi câu hỏi chỉ là có mua sản phẩm hay không. Nếu câu hỏi quan tâm số lượng, cần mô hình hóa quantity riêng; không tự động coi số lượng 5 là năm transaction độc lập.

### 2.2. Phiên hành vi là transaction

Với dữ liệu sự kiện:

- transaction_id có thể là session_id.
- item có thể là loại sự kiện, trang, nội dung hoặc hành động.
- một phiên chứa các loại sự kiện đã xuất hiện trong khoảng thời gian được định nghĩa.

Ví dụ một phiên gồm {search, view_product, add_to_cart, checkout}. Luật kết hợp có thể mô tả các hành động thường cùng xuất hiện trong phiên.

### 2.3. Chọn cửa sổ và đơn vị phân tích

Một transaction có thể là:

- Một đơn hàng.
- Một phiên truy cập.
- Một ngày hoạt động của một tài khoản.
- Một lần sử dụng một tính năng.
- Một phiên học hoặc một buổi học.

Không nên gom toàn bộ lịch sử của một người thành một transaction nếu mục tiêu là hiểu hành vi theo phiên. Gom quá rộng có thể khiến nhiều sự kiện không liên quan trở thành đồng xuất hiện. Ngược lại, cửa sổ quá ngắn có thể bỏ lỡ những hành động có liên hệ.

### 2.4. Làm sạch dữ liệu giao dịch

Trước khi khai phá, cần xác định:

- Cách xử lý đơn hủy, hoàn tiền, đơn thử nghiệm và đơn nội bộ.
- Cách gộp sản phẩm biến thể hoặc SKU vào danh mục chung.
- Cách loại bot, sự kiện lặp do retry và bản ghi logging trùng.
- Cách xử lý transaction rỗng hoặc item thiếu mã.
- Cách xử lý số lượng và sự kiện lặp trong cùng một transaction.
- Thời gian và phạm vi dữ liệu được dùng để fit luật.

Một luật chỉ có ý nghĩa trong bối cảnh dữ liệu và cách định nghĩa transaction đã chọn.

## 3. Support, confidence và lift

Gọi D là tập gồm N transaction. Với itemset A:

\[
support(A)=\frac{count(A)}{N},
\]

trong đó count(A) là số transaction chứa mọi mục trong A.

Với luật \(X\Rightarrow Y\), trong đó X và Y không giao nhau:

\[
support(X\Rightarrow Y)=support(X\cup Y).
\]

### 3.1. Support

Support của luật là tỷ lệ transaction chứa cả antecedent và consequent:

\[
support(X\Rightarrow Y)=
\frac{count(X\cup Y)}{N}.
\]

Support cho biết luật xuất hiện thường xuyên đến đâu trong toàn bộ dữ liệu. Luật có confidence cao nhưng support cực thấp có thể chỉ mô tả một vài trường hợp.

### 3.2. Confidence

Confidence là xác suất thực nghiệm có điều kiện:

\[
confidence(X\Rightarrow Y)=
\frac{support(X\cup Y)}{support(X)}
=P(Y\mid X).
\]

Nó trả lời: trong các transaction có X, tỷ lệ bao nhiêu cũng có Y?

Confidence có hướng. Nhìn chung:

\[
confidence(X\Rightarrow Y)\ne confidence(Y\Rightarrow X).
\]

### 3.3. Lift

Lift so sánh confidence của luật với support riêng của consequent:

\[
lift(X\Rightarrow Y)=
\frac{confidence(X\Rightarrow Y)}{support(Y)}
=\frac{support(X\cup Y)}
{support(X)\,support(Y)}.
\]

Diễn giải:

- Lift > 1: X và Y đồng xuất hiện nhiều hơn mức kỳ vọng nếu độc lập.
- Lift = 1: mức đồng xuất hiện phù hợp với giả định độc lập theo support biên.
- Lift < 1: X và Y đồng xuất hiện ít hơn mức kỳ vọng độc lập.

Lift giúp tránh nhầm một consequent rất phổ biến với một mối liên hệ mạnh. Tuy nhiên, lift lớn không đảm bảo luật xuất hiện đủ thường xuyên; luôn xem cùng support và số trường hợp.

### 3.4. Leverage

Leverage đo chênh lệch giữa support quan sát và support kỳ vọng nếu X, Y độc lập:

\[
leverage(X\Rightarrow Y)=
support(X\cup Y)-support(X)support(Y).
\]

Leverage bằng 0 khi mức đồng xuất hiện bằng kỳ vọng độc lập. Giá trị dương cho thấy đồng xuất hiện nhiều hơn kỳ vọng; giá trị âm cho thấy ít hơn. Leverage có cùng giá trị cho hai hướng X⇒Y và Y⇒X.

### 3.5. Conviction

Conviction xem xét mức độ consequent không xuất hiện khi antecedent xuất hiện:

\[
conviction(X\Rightarrow Y)=
\frac{1-support(Y)}
{1-confidence(X\Rightarrow Y)}.
\]

Conviction lớn hơn 1 thường cho thấy luật có mức liên hệ dương theo hướng đã xét. Nếu confidence bằng 1, mẫu số bằng 0 và conviction được xem là vô hạn theo quy ước. Cần cẩn trọng khi support nhỏ vì metric có thể biến động mạnh.

## 4. Ví dụ tính tay một luật kết hợp

Giả sử có 100 giỏ hàng:

- 60 giỏ có bánh mì.
- 50 giỏ có sữa.
- 40 giỏ có cả bánh mì và sữa.
- 20 giỏ có bánh mì nhưng không có sữa.
- 10 giỏ có sữa nhưng không có bánh mì.
- 30 giỏ không có cả hai sản phẩm.

Ta xét luật:

\[
\{\text{bread}\}\Rightarrow\{\text{milk}\}.
\]

### 4.1. Support

\[
support(\text{bread}\Rightarrow\text{milk})
=\frac{40}{100}=0{,}40.
\]

40% giỏ hàng chứa cả bánh mì và sữa.

### 4.2. Confidence

\[
confidence(\text{bread}\Rightarrow\text{milk})
=\frac{40}{60}\approx0{,}667.
\]

Trong các giỏ có bánh mì, khoảng 66,7% cũng có sữa.

### 4.3. Lift

\[
lift=\frac{0{,}667}{0{,}50}\approx1{,}333.
\]

Giỏ có bánh mì có tỷ lệ chứa sữa cao khoảng 1,33 lần tỷ lệ chứa sữa chung. Đây là dấu hiệu đồng xuất hiện dương so với giả định độc lập.

### 4.4. Leverage

\[
leverage=0{,}40-(0{,}60\times0{,}50)=0{,}10.
\]

Support quan sát cao hơn support kỳ vọng độc lập 0,10, tương đương 10 điểm phần trăm.

### 4.5. Conviction

\[
conviction=\frac{1-0{,}50}{1-0{,}667}
\approx1{,}50.
\]

### 4.6. Đổi chiều luật

Với luật milk⇒bread:

\[
confidence(\text{milk}\Rightarrow\text{bread})
=\frac{40}{50}=0{,}80.
\]

Lift vẫn xấp xỉ 1,333 và leverage vẫn là 0,10, nhưng confidence và conviction thay đổi theo hướng. Hai luật dùng cùng một cặp đồng xuất hiện, song trả lời hai câu hỏi điều kiện khác nhau.

## 5. Vì sao confidence cao chưa đủ?

Giả sử 90% đơn hàng đều có nước lọc. Một luật từ một sản phẩm bất kỳ sang nước lọc có thể có confidence cao chỉ vì nước lọc rất phổ biến.

Ví dụ:

- support(X) = 0,20.
- support(Y) = 0,90.
- support(X∪Y) = 0,19.

Khi đó:

\[
confidence(X\Rightarrow Y)=\frac{0{,}19}{0{,}20}=0{,}95,
\]

nhưng:

\[
lift=\frac{0{,}95}{0{,}90}\approx1{,}056.
\]

Confidence 95% nghe có vẻ rất cao, nhưng lift chỉ nhỉnh hơn 1 một chút. Consequent vốn đã phổ biến nên luật không tạo nhiều thông tin bổ sung.

Khi đánh giá một luật, nên xem đồng thời:

- Support và support count: có đủ trường hợp không?
- Confidence: antecedent có thường đi kèm consequent không?
- Lift: liên hệ có vượt mức phổ biến nền không?
- Leverage: chênh lệch đồng xuất hiện tuyệt đối có đáng kể không?
- Conviction: mức vi phạm của luật theo hướng đã xét ra sao?
- Tính ổn định: luật có còn xuất hiện ở giai đoạn khác không?
- Khả năng hành động: có thể dùng luật để đưa ra quyết định hữu ích không?

Không có một metric duy nhất thay thế được đánh giá nghiệp vụ.

## 6. Khai phá frequent itemsets bằng Apriori

Apriori khai thác tính chất phản đơn điệu của support:

> Nếu một itemset là frequent, mọi tập con không rỗng của nó cũng phải frequent. Tương đương, nếu một itemset không frequent, mọi superset chứa nó cũng không thể frequent.

### 6.1. Quy trình Apriori

1. Đếm support của từng item và giữ các item đạt min_support.
2. Kết hợp các frequent itemset kích thước k để tạo ứng viên kích thước k+1.
3. Loại ứng viên nếu có bất kỳ tập con kích thước k nào không frequent.
4. Đếm support của các ứng viên còn lại trên dữ liệu.
5. Lặp đến khi không còn frequent itemset mới.
6. Sinh luật từ các frequent itemset có ít nhất hai mục, rồi lọc theo confidence/lift hoặc tiêu chí khác.

### 6.2. Ví dụ trực giác

Nếu {bread, milk} không đạt min_support, thì {bread, milk, butter} cũng không thể đạt min_support vì mọi transaction chứa cả ba chắc chắn chứa bread và milk. Apriori dùng điều này để cắt bỏ nhiều ứng viên trước khi đếm.

### 6.3. Độ phức tạp

Khi vocabulary lớn và min_support thấp, số ứng viên có thể tăng rất nhanh. Apriori có thể phải quét dữ liệu nhiều lần. Chọn ngưỡng support phù hợp và giới hạn itemset size theo mục tiêu có thể giảm số lượng ứng viên.

## 7. FP-Growth và các cách khai phá khác

FP-Growth khai thác frequent patterns bằng cấu trúc FP-tree:

1. Quét dữ liệu để đếm support từng item.
2. Loại item không đạt ngưỡng và sắp item còn lại theo thứ tự phổ biến.
3. Nén transaction vào cây tiền tố FP-tree, chia sẻ các tiền tố chung.
4. Khai thác các conditional pattern base và conditional FP-tree để tìm frequent itemsets.

FP-Growth tránh việc sinh một lượng lớn candidate itemsets tường minh như Apriori và thường hiệu quả hơn trên dữ liệu có nhiều mẫu phổ biến chia sẻ tiền tố. Tuy nhiên, hiệu năng còn phụ thuộc cấu trúc dữ liệu, implementation và bộ nhớ.

### 7.1. Chọn Apriori hay FP-Growth?

| Tình huống | Apriori | FP-Growth |
| --- | --- | --- |
| Dữ liệu nhỏ, muốn học cách thuật toán hoạt động | Dễ theo dõi từng vòng ứng viên | Cấu trúc cây khó quan sát hơn |
| Nhiều item và nhiều frequent patterns | Candidate có thể tăng nhanh | Thường giảm chi phí sinh ứng viên |
| Muốn giải thích quá trình pruning | Trực tiếp qua tính chất Apriori | Qua conditional pattern trees |
| Dữ liệu rất lớn | Có thể tốn nhiều lần quét | Có thể hiệu quả hơn nhưng vẫn cần đánh giá bộ nhớ |

Không nên mặc định một thuật toán luôn nhanh hơn trong mọi dữ liệu. Hãy đo runtime và bộ nhớ trên tập đại diện.

## 8. Từ frequent itemsets đến association rules

Với frequent itemset \(L\) có ít nhất hai mục, ta có thể chia L thành hai tập không rỗng X và Y sao cho:

\[
X\cap Y=\varnothing,\qquad X\cup Y=L.
\]

Mỗi cách chia tạo một luật X⇒Y. Support của luật bằng support(L); confidence được tính bằng support(L)/support(X).

### 8.1. Lọc luật

Quy trình thường gặp:

1. Chọn min_support để bỏ các itemset quá hiếm.
2. Sinh luật từ frequent itemsets.
3. Lọc min_confidence để giữ các luật có điều kiện đủ mạnh.
4. Xem lift, leverage hoặc conviction để tránh luật chỉ dựa vào consequent phổ biến.
5. Loại luật trùng lặp hoặc quá dài, khó hành động.
6. Kiểm tra số lượng transaction và độ ổn định theo thời gian.

### 8.2. Ngưỡng phụ thuộc quy mô

min_support=0,01 tương đương 1% transaction. Với một triệu đơn, đó là 10.000 đơn; với 100 đơn, chỉ là một đơn. Vì vậy, cần xem cả support count và support ratio. Một ngưỡng phần trăm giống nhau có thể đại diện cho lượng bằng chứng rất khác nhau.

### 8.3. Luật dài và luật dư thừa

Nếu {A}⇒{C} và {A,B}⇒{C} đều có confidence/lift tương tự, luật dài hơn có thể không thêm nhiều thông tin. Có thể ưu tiên luật ngắn, dễ hành động hoặc so sánh phần tăng thêm khi thêm antecedent B. Tuy nhiên, không loại luật chỉ dựa trên độ dài nếu B có ý nghĩa nghiệp vụ riêng.

## 9. Thực hành Python với mlxtend

Ví dụ dùng một tập gồm 100 giỏ hàng giả lập. Trong đó có 40 giỏ chứa cả bread và milk, 20 giỏ chỉ có bread, 10 giỏ chỉ có milk và 30 giỏ không chứa hai sản phẩm này.

Cài thư viện nếu môi trường chưa có:

```bash
python -m pip install pandas "mlxtend>=0.23.3"
```

### 9.1. Tạo dữ liệu transaction

```python
transactions = (
    [["bread", "milk"] for _ in range(40)]
    + [["bread"] for _ in range(20)]
    + [["milk"] for _ in range(10)]
    + [["rice"] for _ in range(30)]
)

print("Number of baskets:", len(transactions))
```

### 9.2. Mã hóa transaction thành ma trận nhị phân

```python
import pandas as pd

from mlxtend.preprocessing import TransactionEncoder

encoder = TransactionEncoder()
encoded = encoder.fit(transactions).transform(transactions)

basket_df = pd.DataFrame(
    encoded,
    columns=encoder.columns_,
)

print(basket_df.head())
print("Shape:", basket_df.shape)
```

Mỗi hàng là một transaction; mỗi cột là một item; True nghĩa item xuất hiện trong transaction. Với dữ liệu lớn, ma trận có thể rất thưa. Có thể dùng chế độ sparse của TransactionEncoder và sparse DataFrame nếu phiên bản thư viện cùng thuật toán hỗ trợ.

### 9.3. Khai phá frequent itemsets

```python
from mlxtend.frequent_patterns import apriori

frequent_itemsets = apriori(
    basket_df,
    min_support=0.05,
    use_colnames=True,
)

frequent_itemsets["support_count"] = (
    frequent_itemsets["support"] * len(transactions)
).round().astype(int)

frequent_itemsets = frequent_itemsets.sort_values(
    "support",
    ascending=False,
)

print(frequent_itemsets.to_string(index=False))
```

min_support=0,05 giữ các itemset xuất hiện trong ít nhất 5% giỏ. Với ví dụ này, bread có support 0,60; milk có support 0,50; bread và milk cùng xuất hiện có support 0,40; rice có support 0,30.

### 9.4. Sinh luật kết hợp

```python
from mlxtend.frequent_patterns import association_rules

rules = association_rules(
    frequent_itemsets,
    num_itemsets=len(transactions),
    metric="confidence",
    min_threshold=0.60,
)

columns = [
    "antecedents",
    "consequents",
    "support",
    "confidence",
    "lift",
    "leverage",
    "conviction",
]

rules["support_count"] = (
    rules["support"] * len(transactions)
).round().astype(int)

rules = rules.sort_values(
    ["lift", "confidence", "support"],
    ascending=False,
)

print(rules[columns + ["support_count"]].to_string(index=False))
```

Với dữ liệu đã tạo, luật bread⇒milk có support 0,40, confidence xấp xỉ 0,667 và lift xấp xỉ 1,333. Luật milk⇒bread có support 0,40, confidence 0,80 và lift xấp xỉ 1,333. Hai luật có lift và support giống nhau nhưng confidence khác nhau vì support của antecedent khác nhau.

### 9.5. Kiểm tra một luật cụ thể

```python
target_rule = rules[
    rules["antecedents"].apply(lambda s: s == frozenset({"bread"}))
    & rules["consequents"].apply(lambda s: s == frozenset({"milk"}))
]

print(
    target_rule[
        [
            "support",
            "confidence",
            "lift",
            "leverage",
            "conviction",
        ]
    ]
)
```

## 10. Ứng dụng phân tích giỏ hàng

### 10.1. Gợi ý sản phẩm bổ sung

Khi giỏ hàng hiện tại chứa X, có thể tìm luật X⇒Y và gợi ý các sản phẩm Y chưa có trong giỏ. Một hệ thống gợi ý thực tế cần kết hợp:

- Confidence để ước lượng tần suất Y xuất hiện trong giỏ có X.
- Lift để so sánh với độ phổ biến nền của Y.
- Support count để tránh luật chỉ dựa trên quá ít giao dịch.
- Tồn kho, giá, danh mục, biên lợi nhuận và chính sách kinh doanh.
- Giới hạn số gợi ý và loại bỏ sản phẩm đã có trong giỏ.

Không nên chỉ xếp hạng theo confidence vì mặt hàng rất phổ biến có thể đứng đầu mọi luật.

### 10.2. Cross-sell và bundle

Luật kết hợp có thể gợi ý các cặp hoặc nhóm sản phẩm để thiết kế bundle, voucher hoặc chương trình cross-sell. Trước khi triển khai, cần xem mức lợi nhuận, khả năng thay thế, tồn kho và chi phí khuyến mãi.

### 10.3. Bố trí hàng hóa và nội dung

Các sản phẩm thường đồng xuất hiện có thể được đặt gần nhau hoặc liên kết bằng nội dung hướng dẫn. Tuy nhiên, dữ liệu mua cùng nhau không nhất thiết có nghĩa khách muốn nhìn thấy hai sản phẩm cạnh nhau; cần thử nghiệm bố cục và đo kết quả.

### 10.4. Hạn chế thiên lệch do độ phổ biến

Support cao có thể chỉ phản ánh mặt hàng bán chạy. Lift chuẩn hóa theo support biên, nhưng có thể cao bất thường với cặp cực hiếm. Nên đặt ngưỡng support count tối thiểu và kiểm tra hiệu quả trên các transaction mới.

## 11. Ứng dụng phân tích chuỗi hành vi

Dữ liệu hành vi thường có timestamp và thứ tự sự kiện. Trước khi chọn thuật toán, cần xác định câu hỏi là đồng xuất hiện trong cùng cửa sổ hay quan hệ trước–sau.

### 11.1. Session basket

Có thể gom các event type xuất hiện trong cùng session thành một transaction:

| Session | Các sự kiện có xuất hiện |
| --- | --- |
| S1 | login, search, view_content, quiz_start |
| S2 | login, view_content, download |
| S3 | login, search, view_content, quiz_start, quiz_submit |

Luật {search}⇒{view_content} mô tả tỷ lệ session có view_content trong các session có search. Nó không nói search xảy ra trước view_content trong mọi session.

### 11.2. Mũi tên luật không phải thứ tự thời gian

Trong association rule:

\[
X\Rightarrow Y
\]

nghĩa là Y có xu hướng xuất hiện trong transaction có X, theo confidence và các metric liên quan. Transaction thường được xem là tập không có thứ tự. Đổi thứ tự sự kiện trong cùng session không làm thay đổi itemset.

Nếu cần trả lời câu hỏi "sau khi xem nội dung A, người dùng thường làm gì tiếp theo?", luật kết hợp thông thường không đủ.

### 11.3. Sequential pattern mining

Khai phá mẫu tuần tự dùng chuỗi có thứ tự. Một chuỗi có thể biểu diễn:

\[
\langle login,\ search,\ view\_content,\ quiz\_start\rangle.
\]

Ta có thể tìm các subsequence thường xuất hiện theo thứ tự, chẳng hạn:

\[
\langle search,\ view\_content,\ quiz\_start\rangle.
\]

Các thuật toán như GSP, SPADE hoặc PrefixSpan được thiết kế cho frequent sequential patterns. Bài toán dự đoán event tiếp theo có thể cần mô hình chuỗi hoặc next-event model. Không được gọi luật đồng xuất hiện là bằng chứng của trình tự.

### 11.4. Kết hợp hai góc nhìn

Trong phân tích sản phẩm hoặc hành vi, có thể dùng:

- Association rules để tìm các item/event cùng xuất hiện trong đơn hoặc phiên.
- Sequential pattern mining để tìm thứ tự sự kiện thường lặp lại.
- Phân tích thời gian để đo khoảng cách giữa các sự kiện.
- Mô hình dự đoán để ước lượng hành động tiếp theo trên dữ liệu đã gán nhãn.

Chọn phương pháp theo câu hỏi nghiệp vụ, không chỉ theo định dạng dữ liệu có sẵn.

## 12. Phân tích đồng xuất hiện và đồ thị item-item

Từ transaction data, có thể tạo ma trận đồng xuất hiện:

\[
C_{ij}=count(\{i,j\}),
\]

trong đó \(C_{ij}\) là số transaction chứa cả item i và j. Ma trận này có thể chuyển thành đồ thị:

- Node là sản phẩm, nội dung hoặc event type.
- Edge nối hai node nếu chúng cùng xuất hiện đủ thường xuyên hoặc có lift đủ lớn.
- Trọng số edge có thể là support count, lift, leverage hoặc một điểm kết hợp.

### 12.1. Count và lift trả lời hai câu hỏi khác nhau

- Co-occurrence count cho biết cặp xuất hiện bao nhiêu lần; nó ưu tiên các cặp phổ biến.
- Lift cho biết mức đồng xuất hiện so với kỳ vọng độc lập; nó chuẩn hóa theo độ phổ biến riêng.

Có thể cần cả hai: một cạnh có lift cao nhưng chỉ xuất hiện ba lần có thể thiếu bằng chứng; một cạnh có count lớn nhưng lift gần 1 có thể chỉ do hai item đều phổ biến.

### 12.2. Jaccard similarity

Một độ đo khác là Jaccard:

\[
J(A,B)=\frac{|T_A\cap T_B|}{|T_A\cup T_B|},
\]

trong đó \(T_A\) và \(T_B\) là tập transaction chứa A và B. Jaccard đo tỷ lệ giao trên hợp, không giống lift hoặc confidence. Mỗi metric nhấn mạnh một khía cạnh của quan hệ đồng xuất hiện.

### 12.3. Ứng dụng đồ thị

Đồ thị đồng xuất hiện có thể giúp:

- Khám phá nhóm sản phẩm thường đi cùng nhau.
- Tìm nội dung bổ trợ trong thư viện học tập.
- Nhận diện event type có quan hệ đồng diễn ra trong phiên.
- Tạo đặc trưng mạng cho mô hình tiếp theo.

Khi đồ thị lớn, cần lọc cạnh theo support count, lift hoặc top-k lân cận để tránh mạng quá dày và khó diễn giải.

## 13. Đánh giá và triển khai luật

Khai phá luật là bước khám phá mẫu, nhưng luật chỉ hữu ích khi có khả năng lặp lại và hỗ trợ quyết định.

### 13.1. Holdout theo thời gian

Nếu luật được dùng cho đơn hàng tương lai, nên khai phá trên giai đoạn lịch sử rồi kiểm tra support/confidence của luật trên giai đoạn sau. Điều này giúp phát hiện luật chỉ phản ánh một chiến dịch hoặc mùa vụ đã qua.

Với dữ liệu nhiều session của cùng người dùng, cân nhắc chia theo user hoặc thời gian tùy mục tiêu. Không để các transaction tương lai ảnh hưởng vocabulary, lựa chọn itemset hoặc ngưỡng nếu muốn mô phỏng triển khai thực tế.

### 13.2. Độ ổn định của luật

Kiểm tra:

- Luật có xuất hiện ở nhiều khoảng thời gian không?
- Support và confidence có biến động mạnh không?
- Luật có phụ thuộc một nhóm người dùng hoặc một cửa hàng duy nhất không?
- Luật có còn đúng sau khi loại đơn nội bộ, bot hoặc chiến dịch đặc biệt không?
- Một thay đổi nhỏ trong min_support có làm danh sách luật thay đổi mạnh không?

### 13.3. Đánh giá gợi ý sản phẩm

Nếu dùng luật để gợi ý, có thể đánh giá:

- Precision@k: trong k gợi ý, bao nhiêu sản phẩm được mua hoặc tương tác.
- Recall@k: bao nhiêu sản phẩm liên quan trong đơn tương lai được gợi ý.
- Coverage: tỷ lệ sản phẩm hoặc người dùng nhận được gợi ý.
- Diversity: mức đa dạng của danh sách gợi ý.
- Business metrics: conversion, revenue per session, margin, return rate.

Đánh giá offline là bước lọc ban đầu. Thử nghiệm A/B hoặc thử nghiệm có kiểm soát giúp xác định tác động của gợi ý đến hành vi và kết quả kinh doanh.

### 13.4. Association không chứng minh causation

Nếu X và Y thường xuất hiện cùng nhau, không thể kết luận X gây ra Y. Có thể có yếu tố thứ ba Z làm cả hai cùng xuất hiện, chẳng hạn mùa vụ, chiến dịch giảm giá, vị trí trưng bày hoặc đặc điểm người dùng.

Muốn kết luận một khuyến mãi X làm tăng mua Y, cần thiết kế thử nghiệm hoặc phương pháp suy luận nhân quả phù hợp. Luật kết hợp chỉ mô tả mẫu đồng xuất hiện trong dữ liệu quan sát.

## 14. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Không định nghĩa transaction rõ ràng | Support và confidence khó diễn giải | Chọn đơn hàng, session hoặc cửa sổ phù hợp câu hỏi |
| Gộp toàn bộ lịch sử người dùng thành một giỏ | Tạo nhiều đồng xuất hiện giả do cửa sổ quá rộng | Chia session hoặc thời gian hợp lý |
| Chỉ nhìn confidence | Luật có thể dựa vào consequent phổ biến | Xem lift, support và leverage |
| Chỉ nhìn lift | Chọn cặp hiếm, thiếu bằng chứng | Đặt support count tối thiểu |
| Nhầm mũi tên luật với thứ tự thời gian | Kết luận sai về hành vi trước–sau | Dùng sequential pattern mining khi cần thứ tự |
| Coi association là nhân quả | Đưa ra khuyến mãi hoặc quyết định sai | Thử nghiệm có kiểm soát để đo tác động |
| Đếm lặp item trong một giỏ như transaction riêng | Phóng đại support | Xác định item presence hay quantity |
| Dùng min_support quá thấp | Quá nhiều candidate và luật hiếm | Chọn ngưỡng theo quy mô và mục tiêu |
| Bỏ qua mùa vụ và chiến dịch | Luật không ổn định khi triển khai | Kiểm tra theo thời gian và phân khúc |
| Khai phá và đánh giá trên cùng một giai đoạn | Ước lượng độ hữu ích quá lạc quan | Holdout theo thời gian hoặc theo user |
| Gợi ý sản phẩm đã có trong giỏ | Trải nghiệm dư thừa | Lọc consequent đã xuất hiện |
| Bỏ qua tồn kho và biên lợi nhuận | Gợi ý không thể triển khai | Kết hợp luật với ràng buộc vận hành |

## 15. Bài tập thực hành và tự đối chiếu

### Bài tập 1 — Tính metric cho luật

Một tập có 200 transaction:

- 80 transaction chứa A.
- 50 transaction chứa B.
- 30 transaction chứa cả A và B.

Tính support, confidence và lift cho luật A⇒B. Diễn giải lift.

### Bài tập 2 — Đổi chiều luật

Với cùng dữ liệu bài tập 1:

1. Tính confidence của B⇒A.
2. Lift của hai hướng có giống nhau không?
3. Vì sao confidence khác nhau?

### Bài tập 3 — Confidence cao nhưng lift thấp

Một item Y xuất hiện trong 95% transaction. Luật X⇒Y có confidence 96%.

1. Tính lift.
2. Vì sao không nên kết luận luật rất hữu ích chỉ dựa trên confidence?
3. Cần xem thêm metric nào?

### Bài tập 4 — Chọn đơn vị hành vi

Một nền tảng muốn biết người học thường xem video nào trước khi làm quiz.

1. Nếu gom event type trong cả session thành một transaction, có thể trả lời câu hỏi nào?
2. Vì sao cách đó không chứng minh video xảy ra trước quiz?
3. Cần dùng kiểu dữ liệu và phương pháp nào để khai phá thứ tự?

### Bài tập 5 — Chọn thuật toán

Một tập có hàng triệu transaction và rất nhiều frequent itemsets. Apriori sinh nhiều candidate và chạy chậm.

1. Vì sao FP-Growth có thể phù hợp hơn?
2. FP-tree nén dữ liệu bằng cách nào?
3. Có nên bỏ qua việc đo bộ nhớ và runtime không?

### Bài tập 6 — Đánh giá luật trong triển khai

Một luật có lift 2,4 nhưng chỉ xuất hiện trong 6 đơn hàng. Luật khác có lift 1,3 và xuất hiện trong 8.000 đơn.

1. Vì sao luật lift cao chưa chắc đáng ưu tiên?
2. Cần kiểm tra gì trên giai đoạn thời gian tiếp theo?
3. Nếu dùng luật để gợi ý, nên theo dõi metric nào?

### Gợi ý tự đối chiếu

**Bài 1:** Support của luật là \(30/200=0,15\). Confidence là \(30/80=0,375\). Support(B)=0,25 nên lift \(=0,375/0,25=1,5\). A và B đồng xuất hiện nhiều hơn 1,5 lần so với kỳ vọng độc lập theo support biên.

**Bài 2:** Confidence B⇒A là \(30/50=0,60\). Lift hai hướng đều bằng 1,5 vì cùng tử số support(A∪B) và tích support(A)support(B). Confidence khác vì mẫu số antecedent khác nhau.

**Bài 3:** Lift \(=0,96/0,95\approx1,011\). Y vốn đã rất phổ biến nên confidence 96% chỉ cao hơn nền một chút. Xem support count, leverage, conviction và tính ổn định.

**Bài 4:** Session basket trả lời video và quiz có thường xuất hiện trong cùng session không. Nó bỏ thứ tự sự kiện. Cần lưu chuỗi có timestamp và dùng sequential pattern mining hoặc mô hình dự đoán event tiếp theo.

**Bài 5:** FP-Growth nén các tiền tố transaction chung vào FP-tree và khai thác conditional pattern bases, tránh sinh candidate itemsets tường minh ở từng vòng như Apriori. Vẫn phải đo runtime và bộ nhớ trên dữ liệu thực.

**Bài 6:** Sáu đơn hàng là ít bằng chứng; lift có thể biến động lớn. Kiểm tra support count, confidence, độ ổn định trên thời gian sau và các phân khúc. Với gợi ý, theo dõi Precision@k, Recall@k, coverage, conversion và margin.

## 16. Ghi nhớ

Luật kết hợp biến transaction thành các mẫu đồng xuất hiện có thể diễn giải:

1. **Định nghĩa transaction:** đơn hàng, session hoặc cửa sổ sự kiện quyết định ý nghĩa của luật.
2. **Frequent itemset:** tập mục có support đạt ngưỡng.
3. **Support:** tần suất X và Y xuất hiện cùng nhau.
4. **Confidence:** tỷ lệ transaction có Y trong số transaction có X.
5. **Lift và leverage:** đo mức đồng xuất hiện so với kỳ vọng độc lập.
6. **Apriori/FP-Growth:** tìm frequent itemsets theo hai chiến lược khai phá khác nhau.
7. **Ứng dụng:** gợi ý sản phẩm, bundle, phân tích nội dung và đồ thị đồng xuất hiện.
8. **Hành vi có thứ tự:** dùng sequential pattern mining; mũi tên association rule không phải thứ tự thời gian.
9. **Đánh giá:** kiểm tra support count, độ ổn định theo thời gian và hiệu quả downstream.
10. **Giới hạn:** association không chứng minh causation.

Luật kết hợp hữu ích khi cần khám phá những mục thường xuất hiện cùng nhau trong giao dịch hoặc phiên. Giá trị của luật phụ thuộc cách định nghĩa transaction, độ phổ biến nền, độ ổn định và khả năng chuyển thành hành động có thể kiểm chứng.
