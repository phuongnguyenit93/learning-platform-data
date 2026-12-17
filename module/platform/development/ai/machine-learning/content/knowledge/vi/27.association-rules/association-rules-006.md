# Loại bỏ luật dư thừa hoặc phản ánh quan hệ hiển nhiên

## Mục tiêu bài học

Trong **AI_MACHINE_LEARNING**, ta chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển; sau đó phân tích sai số và khả năng khái quát hóa. Với khai phá luật kết hợp, thuật toán có thể sinh ra hàng trăm hoặc hàng nghìn luật từ cùng một tập giao dịch. Nhiều luật có nội dung gần giống nhau, chỉ thêm một mặt hàng vào vế trái nhưng không cung cấp thông tin mới; một số luật khác chỉ phản ánh quy tắc hiển nhiên hoặc cách hệ thống ghi nhận dữ liệu.

Nếu giữ toàn bộ luật, người dùng khó tìm ra tín hiệu hữu ích, báo cáo trở nên dài và các quy tắc quan trọng bị chìm giữa những quan hệ lặp lại. Bài học này trình bày cách loại bỏ luật dư thừa và luật phản ánh quan hệ hiển nhiên bằng tiêu chí có thể giải thích, kiểm tra và điều chỉnh theo nghiệp vụ.

Sau bài học, bạn có thể:

1. Đọc support, confidence, lift và leverage để đánh giá luật kết hợp.
2. Phân biệt luật trùng lặp, luật dư thừa theo tập con và luật hiển nhiên theo tri thức miền.
3. Dùng confidence improvement để đo thông tin tăng thêm của luật phức tạp hơn.
4. Xây dựng quy tắc lọc có kiểm soát thay vì xóa luật chỉ vì confidence thấp hoặc quan hệ phổ biến.
5. Dùng `mlxtend` và pandas để sinh, xếp hạng và lọc luật.
6. Kiểm tra luật còn lại trên dữ liệu giữ lại và qua các giai đoạn khác nhau.

## 1. Ôn lại luật kết hợp

### 1.1. Dạng luật X → Y

Luật kết hợp có dạng:

\[
X\rightarrow Y,\qquad X\cap Y=\varnothing,
\]

trong đó X là vế trái (antecedent), Y là vế phải (consequent). Luật mô tả rằng các giao dịch chứa X thường đồng thời chứa Y.

Ví dụ:

- `{cà phê} → {sữa}`: giao dịch có cà phê thường có sữa.
- `{bánh mì, bơ} → {mứt}`: giao dịch có cả bánh mì và bơ thường có mứt.

Luật kết hợp mô tả đồng xuất hiện trong dữ liệu. Nó không chứng minh rằng mua X gây ra việc mua Y, cũng không tự động cho biết thứ tự thời gian giữa hai sự kiện.

### 1.2. Support

Support của một tập mặt hàng A là tỷ lệ giao dịch chứa toàn bộ A:

\[
support(A)=\frac{|\{t:A\subseteq t\}|}{N},
\]

trong đó N là tổng số giao dịch.

Support của luật X → Y là support của hợp X ∪ Y:

\[
support(X\rightarrow Y)=support(X\cup Y).
\]

Ví dụ, nếu 100 giao dịch có 25 giao dịch chứa cả cà phê và sữa, support của `{cà phê} → {sữa}` là 0,25.

Support giúp loại các luật quá hiếm theo ngưỡng được chọn. Tuy nhiên, một mẫu hiếm có thể rất quan trọng trong phát hiện gian lận hoặc sự cố an toàn; không nên đặt min_support cao chỉ để làm bảng luật ngắn hơn.

### 1.3. Confidence

Confidence đo tỷ lệ giao dịch có Y trong số giao dịch có X:

\[
confidence(X\rightarrow Y)
=\frac{support(X\cup Y)}{support(X)}
=P(Y\mid X).
\]

Nếu confidence bằng 0,8, nghĩa là trong dữ liệu quan sát, 80% giao dịch chứa X cũng chứa Y.

Confidence phụ thuộc vào mức phổ biến của Y. Nếu Y xuất hiện trong 95% giao dịch, nhiều luật có confidence cao ngay cả khi X hầu như không cung cấp thông tin gì thêm.

### 1.4. Lift và leverage

Lift so sánh confidence với tỷ lệ xuất hiện nền của Y:

\[
lift(X\rightarrow Y)
=\frac{confidence(X\rightarrow Y)}{support(Y)}.
\]

- Lift > 1: X và Y đồng xuất hiện nhiều hơn mức kỳ vọng nếu độc lập.
- Lift ≈ 1: quan hệ gần với độc lập theo thước đo này.
- Lift < 1: X và Y đồng xuất hiện ít hơn mức kỳ vọng độc lập.

Leverage đo chênh lệch giữa support quan sát và support kỳ vọng dưới giả định độc lập:

\[
leverage(X\rightarrow Y)
=support(X\cup Y)-support(X)support(Y).
\]

Lift có tính tương đối; leverage cho biết chênh lệch tuyệt đối theo tỷ lệ giao dịch. Nên xem cả hai vì một luật có lift cao nhưng support cực thấp có thể tác động đến rất ít giao dịch.

### 1.5. Conviction

Một thước đo khác là conviction:

\[
conviction(X\rightarrow Y)
=\frac{1-support(Y)}{1-confidence(X\rightarrow Y)}.
\]

Conviction so sánh mức độ vi phạm kỳ vọng của luật với mức vi phạm dưới độc lập. Khi confidence tiến tới 1, conviction có thể rất lớn; trong triển khai cần chú ý trường hợp mẫu số bằng 0.

Không có một metric đơn lẻ đủ để kết luận luật hữu ích. Cần xem support, confidence, lift/leverage, độ ổn định và mục đích nghiệp vụ.

## 2. Vì sao cần loại luật dư thừa?

### 2.1. Nhiều luật có thể kể cùng một câu chuyện

Giả sử dữ liệu bán lẻ sinh ra:

- `{cà phê} → {sữa}`
- `{cà phê, bánh mì} → {sữa}`
- `{cà phê, bánh mì, bơ} → {sữa}`

Nếu các luật phức tạp hơn không cải thiện đáng kể confidence so với luật đơn giản `{cà phê} → {sữa}`, chúng có thể không cung cấp thông tin tăng thêm. Giữ cả ba luật làm danh sách dài hơn nhưng chưa chắc giúp quyết định tốt hơn.

### 2.2. Luật trùng lặp

Luật trùng lặp có thể xuất hiện do:

- Tên mặt hàng hoặc mã sản phẩm khác nhau nhưng cùng đại diện một thực thể.
- Quy trình tiền xử lý tạo nhiều cột tương đương.
- Luật được sinh lặp từ các bước ghép dữ liệu hoặc hợp nhất kết quả.
- Cách hiển thị khác nhau về thứ tự phần tử trong tập hợp.

Vì antecedent và consequent là tập hợp, `{A, B} → {C}` và `{B, A} → {C}` là cùng một luật. Cần chuẩn hóa biểu diễn tập hợp trước khi đếm và loại trùng.

### 2.3. Luật dư thừa theo tập con

Một luật phức tạp hơn có thể là dư thừa nếu luật đơn giản hơn với cùng consequent đã giải thích gần hết mối liên hệ.

Xét hai luật:

\[
A\rightarrow C
\qquad\text{và}\qquad
\{A,B\}\rightarrow C.
\]

Nếu confidence của luật `{A,B} → C` không cao hơn đáng kể confidence của `A → C`, việc thêm B vào antecedent chưa đem lại nhiều thông tin về C.

Đây là tiêu chí thực dụng để rút gọn luật, không phải định luật nói rằng mọi luật có antecedent dài hơn đều dư thừa. Một nhóm con có thể quan trọng về nghiệp vụ dù confidence chỉ tăng ít, hoặc có lợi ích riêng về support, lift, chi phí hay khả năng hành động.

### 2.4. Luật phản ánh quan hệ hiển nhiên

Một luật có thể mạnh về thống kê nhưng không tạo ra tri thức mới. Ví dụ:

- Mã sản phẩm cha luôn đi kèm mã linh kiện bắt buộc do hệ thống ghi nhận theo cấu trúc bộ sản phẩm.
- Một dịch vụ luôn được ghi cùng phí cơ bản vì quy tắc lập hóa đơn.
- Hai mã là hai cách biểu diễn cùng một sản phẩm do lỗi chuẩn hóa dữ liệu.
- Một mặt hàng luôn được thêm tự động khi người dùng chọn gói dịch vụ.

Những luật này có thể phản ánh quy trình ghi nhận hoặc ràng buộc danh mục thay vì hành vi mua hàng tự nhiên. Có thể loại khỏi danh sách khám phá, nhưng cần lưu lý do và phạm vi loại trừ.

Không nên gọi một quan hệ là hiển nhiên chỉ vì nó nghe quen thuộc. Ví dụ “cà phê → sữa” có thể là một phát hiện hữu ích trong một cửa hàng, dù ở cửa hàng khác quan hệ này phổ biến. Cần dựa trên tri thức miền, quy tắc hệ thống hoặc mục tiêu phân tích.

## 3. Đo thông tin tăng thêm bằng confidence improvement

### 3.1. Định nghĩa

Với luật \(X\rightarrow Y\), xem xét tất cả luật đơn giản hơn có cùng consequent Y và antecedent là tập con thực sự của X. Confidence improvement (mức cải thiện confidence) được định nghĩa:

\[
CI(X\rightarrow Y)
=confidence(X\rightarrow Y)
-\max_{X'\subset X}confidence(X'\rightarrow Y).
\]

Trong đó \(X'\subset X\) là tập con thực sự và các luật so sánh phải có cùng consequent Y.

Nếu không có luật con phù hợp để so sánh, CI chưa xác định; không nên tự gán bằng 0. Luật đó có thể được giữ lại để đánh giá bằng các tiêu chí khác.

### 3.2. Diễn giải

- CI dương lớn: thêm điều kiện vào antecedent làm confidence tăng đáng kể so với luật đơn giản hơn.
- CI gần 0: điều kiện bổ sung hầu như không tăng khả năng dự đoán consequent.
- CI âm: luật phức tạp hơn có confidence thấp hơn một luật đơn giản hơn.

Ví dụ, nếu:

\[
confidence(A\rightarrow C)=0{,}75,
\]

\[
confidence(\{A,B\}\rightarrow C)=0{,}80,
\]

thì:

\[
CI(\{A,B\}\rightarrow C)=0{,}80-0{,}75=0{,}05.
\]

Nếu ngưỡng cải thiện tối thiểu là 0,03, luật phức tạp hơn vượt ngưỡng. Nếu ngưỡng là 0,06, nó không vượt ngưỡng và có thể bị xem là không đủ thông tin tăng thêm theo chính sách lọc.

### 3.3. Ví dụ luật dư thừa

Giả sử:

| Luật | Support của vế trái | Support của cả luật | Confidence |
|---|---:|---:|---:|
| A → C | 0,40 | 0,30 | 0,75 |
| {A, B} → C | 0,20 | 0,14 | 0,70 |

Confidence improvement của `{A,B} → C` so với `A → C` là:

\[
CI=0{,}70-0{,}75=-0{,}05.
\]

Trong bộ luật này, B không làm confidence tăng; luật phức tạp hơn có thể được loại nếu mục tiêu là giữ luật ngắn, có khả năng dự đoán tốt hơn.

Tuy nhiên, nếu B đại diện cho một phân khúc khách hàng đặc biệt cần phục vụ, vẫn có thể giữ luật để phân tích riêng. Bộ lọc thống kê nên hỗ trợ quyết định, không thay thế mục tiêu nghiệp vụ.

### 3.4. Vì sao phải giữ cùng consequent?

Không so sánh trực tiếp confidence của `A → C` với `A → D` để tính CI cho `A → D`. Hai consequent có tỷ lệ nền khác nhau. CI ở đây đo giá trị tăng thêm của điều kiện X so với các điều kiện con khi dự đoán cùng một Y.

Nếu muốn so sánh các consequent khác nhau, cần dùng metric có hiệu chỉnh theo tỷ lệ nền như lift hoặc leverage, và vẫn phải xét mục tiêu nghiệp vụ.

## 4. Phân biệt dư thừa thống kê và hiển nhiên theo nghiệp vụ

| Loại luật | Dấu hiệu | Cách xử lý |
|---|---|---|
| Trùng lặp | Cùng antecedent và consequent sau chuẩn hóa | Giữ một bản, hợp nhất metadata |
| Dư thừa theo tập con | Antecedent dài hơn nhưng CI thấp so với luật con cùng consequent | Cân nhắc loại theo ngưỡng CI |
| Không có liên hệ đáng kể | Lift gần 1, leverage gần 0 dù confidence cao | Hạ mức ưu tiên hoặc loại khỏi danh sách |
| Hiển nhiên theo nghiệp vụ | Được suy ra từ danh mục, gói sản phẩm hoặc quy tắc ghi nhận | Đưa vào danh sách loại trừ có lý do |
| Hiếm nhưng hữu ích | Support thấp nhưng liên quan sự cố hoặc hành vi quan trọng | Không loại chỉ vì support thấp; đánh giá riêng |

Hai loại lọc đầu dựa trên cấu trúc và metric của luật. Loại hiển nhiên cần tri thức miền. Loại “không có liên hệ” dựa vào so sánh với nền độc lập. Các nhóm này không hoàn toàn loại trừ nhau; một luật có thể vừa dư thừa vừa phản ánh quy tắc hệ thống.

## 5. Quy trình lọc luật

### 5.1. Sinh tập luật ứng viên

Quy trình phổ biến:

1. Chuẩn hóa mã/tên mặt hàng và định nghĩa đơn vị giao dịch.
2. Tạo ma trận giao dịch–mặt hàng.
3. Khai phá frequent itemsets với min_support phù hợp.
4. Sinh luật theo confidence hoặc metric khác.
5. Lưu support, confidence, lift, leverage, conviction và độ dài hai vế.

Không nên sinh luật từ dữ liệu chưa được kiểm tra trùng lặp hoặc gộp giao dịch sai đơn vị. Nếu một đơn hàng bị tách thành nhiều dòng, cần gom theo mã đơn hàng trước khi tạo transaction basket.

### 5.2. Lọc theo chất lượng thống kê

Có thể áp dụng các điều kiện ban đầu:

- Support đủ lớn để có bằng chứng quan sát phù hợp với mục tiêu.
- Confidence đạt ngưỡng tối thiểu nếu cần luật có tính dự báo.
- Lift lớn hơn 1 một mức có ý nghĩa hoặc leverage dương đủ lớn nếu tìm đồng xuất hiện dương.
- Số giao dịch hỗ trợ luật đủ lớn để tránh một vài giao dịch quyết định toàn bộ kết quả.

Không đặt ngưỡng tùy tiện. Ngưỡng support, confidence, lift cần dựa vào kích thước dữ liệu, tỷ lệ nền, chi phí sai lầm và số luật có thể xem xét.

### 5.3. Loại trùng và chuẩn hóa

Vì itemset không có thứ tự, hãy biểu diễn antecedent/consequent dưới dạng frozenset hoặc dạng chuẩn hóa tương đương. Trước khi loại trùng, cần chuẩn hóa tên và mã sản phẩm theo danh mục đáng tin cậy.

Không gộp hai mặt hàng chỉ vì tên gần giống. Hai SKU có thể khác kích thước, thành phần hoặc mục đích; việc hợp nhất cần dựa trên quy tắc dữ liệu rõ ràng.

### 5.4. Lọc luật dư thừa

Với mỗi luật X → Y:

1. Tìm các luật X' → Y có cùng consequent và X' là tập con thực sự của X.
2. Lấy confidence cao nhất trong các luật đơn giản hơn.
3. Tính CI bằng confidence của luật hiện tại trừ confidence tốt nhất đó.
4. Nếu CI nhỏ hơn ngưỡng cải thiện tối thiểu, đánh dấu luật là ứng viên dư thừa.
5. Giữ lại các luật không có luật con để so sánh và xem xét chúng theo các tiêu chí khác.

Nên lưu CI và luật đơn giản hơn đã dùng làm baseline để người đọc hiểu lý do lọc.

### 5.5. Loại luật hiển nhiên bằng danh sách có kiểm soát

Tạo danh sách các cặp hoặc nhóm luật được xác nhận là hiển nhiên từ tri thức miền, chẳng hạn quan hệ linh kiện bắt buộc hoặc cặp mã luôn được hệ thống tự động ghi cùng nhau.

Danh sách loại trừ nên có:

- Antecedent và consequent chính xác.
- Lý do loại trừ.
- Nguồn xác nhận (catalog, quy trình, chủ sở hữu dữ liệu hoặc chuyên gia).
- Phạm vi áp dụng và ngày xem xét lại.

Không xóa vĩnh viễn luật khỏi dữ liệu gốc. Nên lưu trạng thái hoặc lý do loại để có thể kiểm toán và khôi phục khi mục tiêu phân tích thay đổi.

### 5.6. Xếp hạng luật còn lại

Sau lọc, xếp hạng theo mục tiêu:

- Lift/leverage nếu muốn tìm liên hệ mạnh hơn nền.
- Support nếu muốn ưu tiên quan hệ tác động đến nhiều giao dịch.
- Confidence nếu cần quy tắc có tỷ lệ đồng xuất hiện cao.
- CI nếu muốn biết antecedent dài có đóng góp thêm hay không.
- Độ ổn định theo thời gian nếu luật cần dùng trong vận hành.

Có thể tạo một bảng ngắn gồm luật, support, confidence, lift, CI, số giao dịch và lý do giữ. Tránh tạo một điểm tổng hợp tùy ý mà không giải thích trọng số.

## 6. Ví dụ tính toán bằng tay

Giả sử có 1.000 giao dịch và:

- 400 giao dịch chứa A.
- 500 giao dịch chứa C.
- 300 giao dịch chứa cả A và C.
- 200 giao dịch chứa cả A và B.
- 140 giao dịch chứa cả A, B và C.

Với luật A → C:

\[
support(A\cup C)=300/1000=0{,}30,
\]

\[
confidence(A\rightarrow C)=300/400=0{,}75,
\]

\[
lift(A\rightarrow C)=0{,}75/0{,}50=1{,}50.
\]

Với luật {A,B} → C:

\[
support(A\cup B\cup C)=140/1000=0{,}14,
\]

\[
confidence(\{A,B\}\rightarrow C)=140/200=0{,}70,
\]

\[
lift(\{A,B\}\rightarrow C)=0{,}70/0{,}50=1{,}40.
\]

Confidence improvement:

\[
CI=0{,}70-0{,}75=-0{,}05.
\]

Luật `{A,B} → C` có antecedent phức tạp hơn, support thấp hơn và confidence/lift thấp hơn luật A → C. Nếu không có mục tiêu phân khúc đặc biệt, luật này là ứng viên dư thừa.

Lưu ý: số giao dịch chứa cả A, B và C không đủ để tính confidence nếu chưa biết số giao dịch chứa A và B; trong ví dụ này, số đó được cung cấp là 200. Luôn kiểm tra mẫu số đúng với antecedent.

## 7. Thực hành với mlxtend và pandas

### 7.1. Tạo transaction matrix và sinh luật

Ví dụ dưới đây dùng giỏ hàng nhỏ để minh họa API. Dữ liệu nhỏ chỉ nhằm kiểm tra quy trình; không dùng kết quả từ vài giao dịch làm kết luận kinh doanh.

```python
import pandas as pd
from mlxtend.preprocessing import TransactionEncoder
from mlxtend.frequent_patterns import fpgrowth, association_rules

transactions = [
    ["coffee", "milk", "bread"],
    ["coffee", "milk"],
    ["coffee", "bread"],
    ["tea", "milk", "bread"],
    ["coffee", "milk", "sugar"],
    ["tea", "bread"],
    ["coffee", "milk", "bread"],
    ["tea", "milk"],
    ["coffee", "sugar"],
    ["tea", "milk", "bread"],
    ["coffee", "milk", "sugar"],
    ["tea", "bread", "butter"],
]

encoder = TransactionEncoder()
matrix = encoder.fit(transactions).transform(transactions)
basket = pd.DataFrame(
    matrix,
    columns=encoder.columns_,
)

frequent_itemsets = fpgrowth(
    basket,
    min_support=0.15,
    use_colnames=True,
)

rules = association_rules(
    frequent_itemsets,
    metric="confidence",
    min_threshold=0.3,
)

print(rules[
    ["antecedents", "consequents", "support",
     "confidence", "lift", "leverage"]
].sort_values("lift", ascending=False).head(10))
```

### 7.2. Tính confidence improvement

Để so sánh một luật với luật đơn giản hơn, cần giữ consequent giống hệt và antecedent của luật đơn giản phải là tập con thực sự:

```python
import numpy as np

def confidence_improvement(row, all_rules):
    antecedent = row["antecedents"]
    consequent = row["consequents"]

    simpler = all_rules[
        all_rules["consequents"].map(
            lambda value: value == consequent
        )
        & all_rules["antecedents"].map(
            lambda value: value < antecedent
        )
    ]

    if simpler.empty:
        return np.nan

    best_simple_confidence = simpler["confidence"].max()
    return row["confidence"] - best_simple_confidence

rules["confidence_improvement"] = rules.apply(
    lambda row: confidence_improvement(row, rules),
    axis=1,
)

print(rules[
    ["antecedents", "consequents", "confidence",
     "confidence_improvement"]
].sort_values("confidence_improvement", ascending=False))
```

Giá trị NaN nghĩa là chưa có luật đơn giản hơn cùng consequent trong tập luật hiện tại để làm baseline. Không tự động xem NaN là 0 hoặc loại luật đó; giữ lại để đánh giá theo support, lift và tri thức miền.

### 7.3. Đánh dấu luật dư thừa theo ngưỡng

Ví dụ dùng ngưỡng cải thiện 0,02 (tăng 2 điểm phần trăm confidence). Đây là tham số minh họa, cần hiệu chỉnh theo dữ liệu và mục tiêu:

```python
min_confidence_improvement = 0.02

rules["redundant_by_confidence"] = (
    rules["confidence_improvement"].notna()
    & (
        rules["confidence_improvement"]
        < min_confidence_improvement
    )
)

nonredundant_rules = rules.loc[
    ~rules["redundant_by_confidence"]
].copy()

print("Candidate rules:", len(rules))
print("After redundancy filter:", len(nonredundant_rules))
```

Bộ lọc này chỉ xem xét confidence improvement theo tập con antecedent. Nó không khẳng định luật bị loại vô dụng trong mọi mục tiêu. Nếu luật mô tả một phân khúc quan trọng hoặc có ý nghĩa về chi phí, có thể giữ lại với nhãn “phân khúc” thay vì “luật tổng quát”.

### 7.4. Loại luật hiển nhiên theo danh sách miền

Danh sách sau để trống cho đến khi người hiểu dữ liệu xác nhận các quan hệ hiển nhiên. Không điền luật chỉ dựa trên phỏng đoán:

```python
# Mỗi phần tử là (antecedent, consequent) đã được xác nhận.
# Ví dụ minh họa khi catalog xác nhận phụ kiện luôn được ghi tự động:
# (frozenset({"device"}), frozenset({"required_accessory"}))
known_obvious_rules = set()

def is_known_obvious(row):
    key = (row["antecedents"], row["consequents"])
    return key in known_obvious_rules

nonredundant_rules["is_obvious"] = nonredundant_rules.apply(
    is_known_obvious,
    axis=1,
)

review_rules = nonredundant_rules.loc[
    ~nonredundant_rules["is_obvious"]
].copy()

review_rules = review_rules.sort_values(
    ["lift", "support", "confidence"],
    ascending=[False, False, False],
)

print(review_rules[
    ["antecedents", "consequents", "support",
     "confidence", "lift", "leverage",
     "confidence_improvement"]
].head(20))
```

Trong ứng dụng thực tế, nên lưu thêm bảng metadata cho `known_obvious_rules` gồm lý do, người xác nhận, nguồn và ngày hiệu lực. Bộ lọc mẫu chỉ minh họa so khớp chính xác hai vế; nếu cần loại các biến thể của một quy tắc, phải định nghĩa rõ phạm vi và kiểm thử để tránh loại nhầm.

## 8. Kiểm tra luật còn lại trên dữ liệu giữ lại

### 8.1. Vì sao cần validation?

Luật được sinh từ cùng dữ liệu dùng để đánh giá có thể phản ánh nhiễu lấy mẫu. Khi dữ liệu lớn, thuật toán có thể tạo rất nhiều ứng viên; một số luật có metric cao chỉ do ngẫu nhiên.

Có thể chia giao dịch theo thời gian hoặc theo đơn vị độc lập:

- Train: sinh frequent itemsets và luật.
- Validation: kiểm tra support, confidence, lift và CI của các luật đã sinh.
- Test: đánh giá cuối sau khi chốt ngưỡng và danh sách luật.

Với dữ liệu mua hàng theo thời gian, chia ngẫu nhiên có thể làm rò rỉ xu hướng mùa vụ. Chia theo giai đoạn thường phản ánh tốt hơn việc luật có giữ được ở tương lai không.

### 8.2. Đánh giá trên tập validation

Với mỗi luật X → Y đã sinh từ train, tính lại trên validation:

\[
support_{val}(X\cup Y),\qquad
confidence_{val}(X\rightarrow Y).
\]

Đồng thời tính lift/leverage theo tỷ lệ nền của validation. Nếu consequent trở nên phổ biến hơn hoặc ít phổ biến hơn theo thời gian, lift có thể đổi dù confidence gần như giữ nguyên.

Một luật có confidence train cao nhưng confidence validation giảm mạnh có thể không ổn định. Cần xem cỡ mẫu hỗ trợ; luật có ít giao dịch sẽ có dao động lớn hơn.

### 8.3. Độ ổn định qua bootstrap hoặc nhiều giai đoạn

Có thể lấy mẫu lại giao dịch nhiều lần hoặc khai phá luật ở các khoảng thời gian riêng. Theo dõi:

- Tỷ lệ lần luật xuất hiện.
- Độ biến thiên support, confidence và lift.
- Tần suất antecedent/consequent được giữ nguyên.
- Luật có tiếp tục mang lại confidence improvement hay không.

Một luật ổn định qua nhiều mẫu thường đáng tin cậy hơn một luật chỉ xuất hiện trong một lần chạy, nhưng ổn định không đồng nghĩa có ích về nghiệp vụ hoặc có quan hệ nhân quả.

## 9. Chọn ngưỡng lọc theo mục tiêu

### 9.1. Không có ngưỡng chung

Ngưỡng confidence improvement 0,02 có thể phù hợp cho một bài toán nhưng quá nhỏ hoặc quá lớn cho bài toán khác. Cần xem:

- Số lượng giao dịch và tỷ lệ nền của mặt hàng.
- Số luật ứng viên và năng lực rà soát.
- Chi phí false positive và false negative.
- Giá trị của luật hiếm nhưng quan trọng.
- Mục tiêu là gợi ý sản phẩm, phát hiện rủi ro hay hiểu hành vi.

### 9.2. Kết hợp nhiều metric

Một chính sách lọc có thể gồm:

1. Loại luật trùng sau chuẩn hóa.
2. Giữ luật đạt support tối thiểu phù hợp.
3. Ưu tiên lift/leverage có ý nghĩa, tránh confidence cao chỉ vì consequent phổ biến.
4. Loại luật có CI thấp khi tồn tại luật con cùng consequent.
5. Loại quan hệ được xác nhận là hiển nhiên theo danh sách miền.
6. Giữ ngoại lệ hiếm có lý do nghiệp vụ và đánh dấu để rà soát riêng.
7. Xác minh trên validation/test và theo dõi drift.

Đây là quy trình có thể cấu hình, không phải một công thức tối ưu duy nhất. Mỗi điều kiện loại cần được ghi lại để có thể giải thích kết quả.

### 9.3. Tách lọc tự động và duyệt chuyên gia

Máy có thể phát hiện trùng lặp, tập con, CI thấp và metric không đạt ngưỡng. Nhưng máy khó biết một quan hệ có hiển nhiên theo quy trình kinh doanh hay không nếu không có metadata.

Nên để bộ lọc tự động tạo danh sách ứng viên cùng lý do; người hiểu miền xác nhận các luật hiển nhiên hoặc ngoại lệ cần giữ. Quyết định chuyên gia phải được lưu thành quy tắc có phiên bản.

## 10. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ dùng confidence | Giữ luật có consequent vốn rất phổ biến | Xem lift, leverage và tỷ lệ nền |
| Xóa mọi luật có antecedent dài | Mất các phân khúc có giá trị | Đo confidence improvement và mục tiêu nghiệp vụ |
| So CI giữa các consequent khác nhau | So sánh không cùng baseline | Giữ consequent giống nhau khi tìm luật con |
| Coi CI NaN là 0 | Loại nhầm luật không có baseline | Đánh dấu chưa so sánh được |
| Gọi quan hệ quen thuộc là hiển nhiên | Loại bỏ phát hiện có giá trị ở miền mới | Yêu cầu bằng chứng từ catalog/quy trình/chuyên gia |
| Dùng support quá cao | Bỏ lỡ luật hiếm quan trọng | Xem chi phí và mục tiêu phát hiện |
| Không chuẩn hóa mã sản phẩm | Sinh luật trùng hoặc sai | Chuẩn hóa theo danh mục có kiểm soát |
| Chỉ đánh giá trên train | Giữ luật do nhiễu lấy mẫu | Dùng validation/test hoặc chia theo thời gian |
| Diễn giải luật là quan hệ nhân quả | Đưa ra kết luận vượt quá dữ liệu | Gọi đúng là đồng xuất hiện |
| Không lưu lý do loại | Không kiểm toán hoặc khôi phục được | Lưu trạng thái, nguồn và ngày hiệu lực |

## 11. Bài tập tự luyện

**Bài 1 — Confidence và lift.** Có 1.000 giao dịch, 400 giao dịch chứa A, 500 chứa C và 300 chứa cả A lẫn C. Tính support của A → C, confidence và lift.

**Bài 2 — Consequent phổ biến.** Một luật có confidence 0,9 nhưng support(C)=0,9. Tính lift và giải thích vì sao confidence cao chưa chắc có thông tin.

**Bài 3 — Confidence improvement.** Confidence(A → C)=0,75 và confidence({A,B} → C)=0,80. Tính CI. Nếu ngưỡng CI là 0,06, luật phức tạp hơn có vượt ngưỡng không?

**Bài 4 — Luật con.** Vì sao khi tính CI của `{A,B,D} → C`, cần xét các luật có antecedent là tập con thực sự của `{A,B,D}` và consequent đúng bằng C?

**Bài 5 — Dữ liệu hiển nhiên.** Một hóa đơn luôn tự động ghi mã phí dịch vụ cơ bản khi có gói dịch vụ. Vì sao luật này có thể nên được loại khỏi báo cáo khám phá hành vi mua?

**Bài 6 — Luật hiếm.** Một luật có support 0,001 nhưng mô tả tổ hợp liên quan đến lỗi an toàn nghiêm trọng. Có nên loại chỉ vì support thấp không? Nêu cách xử lý.

**Bài 7 — Validation.** Một luật có confidence train 0,92 nhưng validation 0,58. Nêu ít nhất hai nguyên nhân có thể và cách điều tra.

**Bài 8 — Lift và leverage.** Vì sao nên xem cả lift và leverage khi xếp hạng luật?

**Bài 9 — Chuẩn hóa.** Hai mã SKU khác nhau thực chất là cùng sản phẩm do hệ thống cũ và mới. Việc này ảnh hưởng danh sách luật như thế nào?

**Bài 10 — Chính sách lọc.** Đề xuất một quy trình gồm ít nhất bốn bước để lọc luật dư thừa mà vẫn giữ luật hiếm có giá trị.

<details>
<summary>Gợi ý đáp án — mở sau khi tự giải</summary>

1. Support = 300/1000 = 0,30; confidence = 300/400 = 0,75; lift = 0,75/0,50 = 1,5.
2. Lift = 0,9/0,9 = 1. X gần như không làm C phổ biến hơn nền; confidence cao chủ yếu do C vốn phổ biến.
3. CI = 0,80 - 0,75 = 0,05. Không vượt ngưỡng 0,06.
4. CI đo phần confidence tăng thêm do điều kiện bổ sung so với luật đơn giản hơn dự đoán cùng consequent. Khác consequent thì tỷ lệ nền và câu hỏi dự đoán khác.
5. Luật phản ánh quy tắc ghi hóa đơn chứ không phải lựa chọn tự nhiên của khách hàng; có thể làm báo cáo khám phá dài và gây hiểu sai.
6. Không tự động loại. Đánh dấu luật hiếm quan trọng, xác minh dữ liệu và chuyên gia an toàn, xem số sự kiện và chi phí bỏ sót; báo rõ độ bất định.
7. Có thể overfit/nhiễu, thay đổi mùa vụ, thay đổi tỷ lệ nền hoặc lỗi pipeline/định nghĩa giao dịch. Kiểm tra số hỗ trợ, chia thời gian, phân phối mặt hàng và metric trên các giai đoạn.
8. Lift đo mức liên hệ tương đối so với nền; leverage đo chênh lệch tuyệt đối theo tỷ lệ giao dịch. Lift cao với support rất thấp có thể tác động rất ít giao dịch.
9. Không chuẩn hóa sẽ chia tần suất giữa hai mã, tạo luật trùng hoặc bỏ sót quan hệ thực. Chuẩn hóa theo danh mục có kiểm soát trước khi khai phá.
10. Ví dụ: chuẩn hóa giao dịch/SKU; lọc support theo mục tiêu; loại luật trùng; tính CI so với antecedent con cùng consequent; lọc luật hiển nhiên bằng danh sách đã xác nhận; giữ ngoại lệ hiếm quan trọng; kiểm tra trên validation/test và lưu lý do.

</details>

## 12. Tổng kết

Luật kết hợp mô tả đồng xuất hiện, thường được đánh giá bằng support, confidence, lift và leverage. Confidence cao chưa đủ để kết luận luật hữu ích vì consequent có thể vốn rất phổ biến. Lift và leverage giúp so sánh với mức đồng xuất hiện kỳ vọng dưới độc lập.

Luật dư thừa có thể là bản trùng, hoặc là luật phức tạp hơn nhưng không tăng thông tin so với luật đơn giản hơn có cùng consequent. Confidence improvement đo phần tăng confidence so với luật con tốt nhất. Luật hiển nhiên theo nghiệp vụ cần được xác nhận bằng catalog, quy tắc hệ thống hoặc chuyên gia; không nên loại chỉ vì quan hệ nghe quen thuộc.

Một quy trình tốt chuẩn hóa dữ liệu, sinh luật ứng viên, loại trùng, lọc theo metric và confidence improvement, áp dụng danh sách quan hệ hiển nhiên có lý do, rồi kiểm tra luật còn lại trên dữ liệu giữ lại. Hãy lưu cả luật bị loại và lý do để có thể kiểm toán, điều chỉnh và khôi phục khi mục tiêu phân tích thay đổi.
