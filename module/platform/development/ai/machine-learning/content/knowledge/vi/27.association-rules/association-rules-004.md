# FP-growth và giảm chi phí duyệt tổ hợp

Trong phân tích giỏ hàng, ta thường muốn tìm những mặt hàng xuất hiện cùng nhau, chẳng hạn khách mua cà phê thường mua thêm sữa. Từ các nhóm mặt hàng xuất hiện đủ thường xuyên, ta có thể sinh luật kết hợp như “nếu giỏ hàng có cà phê thì thường có sữa”. Bài toán này cần xử lý một không gian tổ hợp rất lớn: với \(m\) mặt hàng, có tới \(2^m-1\) tập con không rỗng có thể xem xét.

Apriori giảm số tập cần kiểm tra bằng tính chất mọi tập con của một tập phổ biến cũng phải phổ biến, nhưng vẫn có thể tạo nhiều candidate và quét cơ sở dữ liệu nhiều lần. **FP-growth (Frequent Pattern Growth)** dùng một cấu trúc cây nén giao dịch, gọi là FP-tree, rồi khai thác các cây điều kiện để tìm frequent itemsets mà không phải sinh candidate theo từng cấp như Apriori.

Trong mô-đun **AI_MACHINE_LEARNING**, FP-growth là ví dụ về cách biến một không gian tìm kiếm tổ hợp lớn thành các bài toán con có cấu trúc. Bài này giải thích FP-tree, header table, node-link, conditional pattern base, conditional FP-tree, cách sinh luật kết hợp và cách dùng Python để kiểm tra kết quả.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích frequent itemset và luật kết hợp.
2. Tính support, confidence và lift cho một luật.
3. Mô tả điểm nghẽn candidate generation của Apriori.
4. Xây dựng FP-tree từ các giao dịch đã lọc và sắp thứ tự mặt hàng.
5. Tạo conditional pattern base và conditional FP-tree cho một hậu tố.
6. Giải thích cách FP-growth khai thác đệ quy và xử lý cây chỉ có một nhánh.
7. Dùng mlxtend để khai thác frequent itemsets và sinh association rules.
8. Đánh giá lợi ích và giới hạn của FP-growth theo dữ liệu thực tế.

## 1. Từ frequent itemsets đến association rules

### 1.1. Giao dịch và itemset

Một giao dịch là một tập các mặt hàng xuất hiện trong cùng một lần mua, phiên truy cập hoặc sự kiện. Ví dụ:

| Mã giao dịch | Các mặt hàng |
| --- | --- |
| T1 | bánh mì, sữa, bơ |
| T2 | bánh mì, bơ |
| T3 | bánh mì, sữa |
| T4 | bánh mì, tã, bia |

Một **itemset** là tập một hoặc nhiều mặt hàng, ví dụ \(\{\text{bánh mì},\text{sữa}\}\). Một itemset là **phổ biến** (*frequent*) nếu support của nó không nhỏ hơn ngưỡng support tối thiểu.

### 1.2. Support

Với itemset \(X\), support count là số giao dịch chứa tất cả mặt hàng trong \(X\):

\[
\operatorname{count}(X)=
|\{T_i:X\subseteq T_i\}|.
\]

Support dạng tỷ lệ:

\[
\operatorname{support}(X)=
\frac{\operatorname{count}(X)}{N},
\]

trong đó \(N\) là tổng số giao dịch.

Nếu có 100 giao dịch và 12 giao dịch chứa cả cà phê lẫn sữa, support của itemset đó là \(12/100=0{,}12\), tức 12%.

Support đo độ phổ biến của một tập mặt hàng trong toàn bộ dữ liệu. Nó không nói rằng các mặt hàng có quan hệ nhân quả hoặc một mặt hàng làm tăng khả năng mua mặt hàng khác.

### 1.3. Luật kết hợp

Một luật kết hợp có dạng:

\[
X\Rightarrow Y,\qquad X\cap Y=\varnothing,
\]

trong đó \(X\) là vế trái (*antecedent*) và \(Y\) là vế phải (*consequent*).

Ba chỉ số thường dùng:

**Support của luật**

\[
\operatorname{support}(X\Rightarrow Y)
=\operatorname{support}(X\cup Y).
\]

**Confidence**

\[
\operatorname{confidence}(X\Rightarrow Y)
=\frac{\operatorname{support}(X\cup Y)}
{\operatorname{support}(X)}.
\]

Confidence là tỷ lệ giao dịch chứa \(X\) cũng chứa \(Y\). Nó có thể cao chỉ vì \(Y\) vốn đã rất phổ biến.

**Lift**

\[
\operatorname{lift}(X\Rightarrow Y)
=\frac{\operatorname{confidence}(X\Rightarrow Y)}
{\operatorname{support}(Y)}.
\]

- Lift lớn hơn 1: \(X\) và \(Y\) xuất hiện cùng nhau nhiều hơn mức kỳ vọng nếu độc lập theo support biên.
- Lift gần 1: mức đồng xuất hiện gần với kỳ vọng độc lập.
- Lift nhỏ hơn 1: \(X\) và \(Y\) xuất hiện cùng nhau ít hơn mức kỳ vọng độc lập.

Lift giúp đặt confidence vào bối cảnh tần suất nền của \(Y\), nhưng vẫn chỉ là quan hệ kết hợp, không chứng minh quan hệ nhân quả.

## 2. Vì sao Apriori có thể tốn kém?

### 2.1. Tính chất Apriori

Apriori dựa trên tính chất phản đơn điệu của support:

> Nếu một itemset là phổ biến thì mọi tập con không rỗng của nó cũng phải phổ biến.

Tương đương, nếu một itemset không đạt minimum support thì mọi tập lớn hơn chứa nó cũng không thể đạt ngưỡng.

Ví dụ, nếu \(\{\text{bánh mì},\text{bơ}\}\) không phổ biến, thì không cần kiểm tra \(\{\text{bánh mì},\text{bơ},\text{sữa}\}\), vì tập ba mặt hàng này chắc chắn không phổ biến.

### 2.2. Candidate generation và nhiều lượt quét

Apriori thường hoạt động theo cấp:

1. Quét dữ liệu để đếm support của từng mặt hàng.
2. Sinh candidate 2-itemsets từ các mặt hàng phổ biến và quét dữ liệu để đếm.
3. Dùng frequent itemsets cấp trước để sinh candidate cấp tiếp theo.
4. Lặp lại cho đến khi không còn frequent itemset mới.

Ở mỗi cấp, thuật toán phải tạo, lưu và đếm support cho các candidate. Nếu có nhiều mặt hàng phổ biến hoặc nhiều tổ hợp cùng xuất hiện, số candidate có thể tăng nhanh.

Với \(m\) mặt hàng phổ biến, số cặp có thể có là:

\[
\binom{m}{2}=\frac{m(m-1)}{2}.
\]

Số tập có đúng \(k\) mặt hàng là:

\[
\binom{m}{k}.
\]

Tổng số tập con không rỗng là \(2^m-1\). Apriori cắt tỉa được nhiều tập nhờ tính chất support, nhưng trong dữ liệu dày đặc hoặc có nhiều itemset phổ biến dài, candidate generation và các lượt quét vẫn có thể rất tốn kém.

### 2.3. FP-growth thay đổi cách tìm kiếm

FP-growth không sinh candidate theo từng cấp. Thay vào đó:

1. Quét dữ liệu để đếm support từng mặt hàng.
2. Loại mặt hàng không đạt minimum support và xác định thứ tự toàn cục theo tần suất giảm dần.
3. Quét dữ liệu lần hai, sắp các mặt hàng trong mỗi giao dịch theo thứ tự đó và chèn vào FP-tree.
4. Khai thác các conditional pattern base và conditional FP-tree để tìm frequent patterns đệ quy.

Hai lượt quét ban đầu tạo ra cấu trúc nén. Sau đó thuật toán làm việc trên cây và các cây điều kiện thay vì liên tục sinh rồi đếm candidate trên toàn bộ cơ sở dữ liệu.

## 3. FP-tree: cấu trúc nén giao dịch

### 3.1. Hai lượt quét đầu tiên

**Lượt 1 — đếm tần suất.** Đếm số giao dịch chứa từng mặt hàng. Mỗi mặt hàng dưới minimum support bị loại khỏi bước khai thác.

**Lượt 2 — xây cây.** Sắp các mặt hàng còn lại trong từng giao dịch theo một thứ tự chung, thường là support giảm dần. Sau đó chèn lần lượt vào cây, bắt đầu từ root.

Nếu hai giao dịch có cùng tiền tố sau khi sắp xếp, chúng dùng chung các nút tiền tố. Bộ đếm ở nút được tăng lên thay vì tạo một nhánh trùng lặp.

Thứ tự khi tần suất bằng nhau cần được xác định nhất quán, chẳng hạn theo thứ tự chữ cái. Thứ tự này không thay đổi support của itemset, nhưng giúp cây và kết quả triển khai có thể tái lập.

### 3.2. Thành phần của FP-tree

Một FP-tree gồm:

- **Root:** nút gốc, thường không đại diện cho mặt hàng.
- **Item node:** lưu tên mặt hàng, số lần đường đi qua nút và liên kết cha/con.
- **Header table:** danh sách mặt hàng phổ biến, kèm support và điểm đầu của chuỗi node-link.
- **Node-link:** nối tất cả các nút cùng tên mặt hàng để có thể truy cập các lần xuất hiện của mặt hàng đó trong cây.

FP-tree không lưu lại mọi giao dịch thành một danh sách độc lập. Các tiền tố chung được nén thành một nhánh và bộ đếm thể hiện số giao dịch đi qua nhánh đó.

### 3.3. Minh họa nén tiền tố

Giả sử hai giao dịch sau khi sắp xếp là:

- Giao dịch 1: bánh mì → sữa → bơ
- Giao dịch 2: bánh mì → sữa → tã

Hai giao dịch chia sẻ tiền tố bánh mì → sữa. Cây chỉ cần một đường tiền tố chung với bộ đếm tăng lên; từ nút sữa, cây rẽ thành hai nhánh bơ và tã. Đây là cách FP-tree tiết kiệm bộ nhớ khi nhiều giao dịch có tiền tố giống nhau.

~~~text
            ROOT
              |
          bánh mì: 2
              |
            sữa: 2
            /   \
         bơ: 1  tã: 1
~~~

Nếu các giao dịch ít chia sẻ tiền tố, cây sẽ ít nén hơn và có thể gần với tổng số phần tử giao dịch sau lọc. FP-growth giảm chi phí khi dữ liệu có cấu trúc tiền tố lặp lại; nó không bảo đảm cây luôn nhỏ.

## 4. Conditional pattern base và conditional FP-tree

Đây là bước cốt lõi của FP-growth.

### 4.1. Conditional pattern base

Với một mặt hàng hậu tố \(x\), **conditional pattern base** là tập các đường đi tiền tố kết thúc tại các nút \(x\), kèm số đếm của từng đường.

Nói cách khác:

1. Tìm tất cả các nút mang tên \(x\) thông qua node-link trong header table.
2. Với mỗi nút \(x\), lần ngược các nút cha lên root để lấy đường tiền tố (không bao gồm chính \(x\)).
3. Gắn số đếm của nút \(x\) làm trọng số cho đường tiền tố đó.
4. Gộp các lần xuất hiện thành conditional pattern base của \(x\).

Các đường tiền tố có thể trùng nhau hoặc chồng lấp; khi xây conditional FP-tree, support được cộng theo trọng số đường đi.

### 4.2. Conditional FP-tree

Từ conditional pattern base:

1. Cộng support có trọng số của từng mặt hàng trong các đường tiền tố.
2. Loại mặt hàng không đạt minimum support.
3. Sắp mặt hàng còn lại theo thứ tự support giảm dần trong cơ sở điều kiện.
4. Chèn các đường tiền tố đã lọc vào cây điều kiện.

Conditional FP-tree biểu diễn các mẫu thường đi cùng hậu tố \(x\). Thuật toán có thể khai thác cây này đệ quy để tìm các frequent itemsets chứa \(x\).

### 4.3. Khai thác theo thứ tự tăng dần support

FP-growth thường xét các mặt hàng từ ít phổ biến hơn đến phổ biến hơn theo header table. Với mỗi hậu tố:

- Tạo conditional pattern base.
- Tạo conditional FP-tree.
- Nếu cây điều kiện rỗng, chỉ có thể tạo pattern với hậu tố hiện tại.
- Nếu cây có nhiều nhánh, tiếp tục khai thác đệ quy.
- Nếu cây chỉ có một đường, có thể sinh các tổ hợp từ các nút trên đường đó, kết hợp với hậu tố, miễn support của tổ hợp thỏa ngưỡng.

Việc khai thác từ hậu tố giúp phân rã không gian tìm kiếm thành các bài toán con, đồng thời tránh lặp lại candidate generation toàn cục như Apriori.

### 4.4. Trường hợp cây chỉ có một đường

Nếu conditional FP-tree chỉ có một đường, mọi tổ hợp không rỗng của các nút trên đường đều có thể kết hợp với hậu tố. Support của tổ hợp được xác định bằng bộ đếm nhỏ nhất trong các nút được chọn trên đường đó.

Ví dụ, một đường có:

~~~text
ROOT → A:5 → B:4 → C:3
~~~

Khi khai thác cùng hậu tố X, các pattern có thể gồm:

- A, X với support 5.
- B, X với support 4.
- C, X với support 3.
- A, B, X với support 4.
- A, C, X với support 3.
- B, C, X với support 3.
- A, B, C, X với support 3.

Chỉ giữ các tổ hợp đạt minimum support. Trường hợp một đường có thể khai thác trực tiếp từ các tổ hợp này mà không phải tiếp tục phân nhánh cây.

## 5. Ví dụ tính FP-growth từng bước

### 5.1. Bộ giao dịch

Xét 8 giao dịch giỏ hàng:

| Giao dịch | Mặt hàng |
| --- | --- |
| T1 | bánh mì, sữa, bơ |
| T2 | bánh mì, bơ |
| T3 | bánh mì, sữa |
| T4 | bánh mì, tã, bia |
| T5 | bánh mì, sữa, bơ |
| T6 | bánh mì, tã, bia |
| T7 | sữa, tã, bia |
| T8 | bánh mì, sữa, tã |

Chọn minimum support count bằng 3, tương ứng:

\[
\text{min\_support}=\frac{3}{8}=0{,}375.
\]

### 5.2. Đếm support từng mặt hàng

| Mặt hàng | Support count | Support |
| --- | ---: | ---: |
| bánh mì | 7 | 0,875 |
| sữa | 5 | 0,625 |
| tã | 4 | 0,500 |
| bia | 3 | 0,375 |
| bơ | 3 | 0,375 |

Tất cả năm mặt hàng đều đạt ngưỡng. Chọn thứ tự toàn cục theo support giảm dần, khi bằng nhau dùng thứ tự chữ cái:

\[
\text{bánh mì} \succ \text{sữa} \succ \text{tã}
\succ \text{bia} \succ \text{bơ}.
\]

### 5.3. Sắp xếp các giao dịch

Sau khi sắp theo thứ tự toàn cục:

| Giao dịch | Đường đi đưa vào cây |
| --- | --- |
| T1 | bánh mì → sữa → bơ |
| T2 | bánh mì → bơ |
| T3 | bánh mì → sữa |
| T4 | bánh mì → tã → bia |
| T5 | bánh mì → sữa → bơ |
| T6 | bánh mì → tã → bia |
| T7 | sữa → tã → bia |
| T8 | bánh mì → sữa → tã |

### 5.4. FP-tree sau khi chèn

~~~text
ROOT
├── bánh mì:7
│   ├── sữa:4
│   │   ├── bơ:2
│   │   └── tã:1
│   ├── bơ:1
│   └── tã:2
│       └── bia:2
└── sữa:1
    └── tã:1
        └── bia:1
~~~

Ví dụ, nút bánh mì có count 7 vì bảy giao dịch chứa bánh mì. Nút sữa dưới bánh mì có count 4 vì T1, T3, T5 và T8 cùng có tiền tố đó. Nút sữa ngay dưới root đại diện T7, giao dịch không chứa bánh mì.

Trong header table, các nút cùng tên được nối bằng node-link. Chẳng hạn các nút bia được nối với nhau, cho phép lấy mọi đường tiền tố kết thúc tại bia.

### 5.5. Conditional pattern base của bơ

Có hai nút bơ:

- Nút bơ dưới bánh mì: đường tiền tố bánh mì, count 1.
- Nút bơ dưới sữa dưới bánh mì: đường tiền tố bánh mì → sữa, count 2.

Conditional pattern base:

| Đường tiền tố | Trọng số |
| --- | ---: |
| bánh mì | 1 |
| bánh mì, sữa | 2 |

Support có trọng số:

- bánh mì: \(1+2=3\).
- sữa: \(2\).

Với minimum support count 3, chỉ bánh mì còn lại trong conditional FP-tree. Vì vậy, pattern mở rộng chứa bơ là:

\[
\{\text{bánh mì},\text{bơ}\},\quad \text{count}=3.
\]

### 5.6. Conditional pattern base của bia

Có hai nút bia:

- Đường tiền tố bánh mì → tã, count 2.
- Đường tiền tố sữa → tã, count 1.

Conditional pattern base:

| Đường tiền tố | Trọng số |
| --- | ---: |
| bánh mì, tã | 2 |
| sữa, tã | 1 |

Support có trọng số:

- tã: \(2+1=3\).
- bánh mì: \(2\).
- sữa: \(1\).

Chỉ tã đạt minimum support count 3, do đó:

\[
\{\text{tã},\text{bia}\},\quad \text{count}=3.
\]

### 5.7. Các frequent itemsets thu được

Kết quả khai thác với minimum support count 3:

| Itemset | Support count | Support |
| --- | ---: | ---: |
| {bánh mì} | 7 | 0,875 |
| {sữa} | 5 | 0,625 |
| {tã} | 4 | 0,500 |
| {bia} | 3 | 0,375 |
| {bơ} | 3 | 0,375 |
| {bánh mì, sữa} | 4 | 0,500 |
| {bánh mì, tã} | 3 | 0,375 |
| {bánh mì, bơ} | 3 | 0,375 |
| {tã, bia} | 3 | 0,375 |

Không có frequent itemset ba mặt hàng trong ví dụ này vì mọi tổ hợp ba mặt hàng đều có support count nhỏ hơn 3.

## 6. Sinh luật kết hợp từ frequent itemsets

FP-growth tìm frequent itemsets; nó **không tự động kết luận luật nào hữu ích**. Sau khi có frequent itemsets, ta sinh luật bằng cách chia itemset thành vế trái và vế phải không giao nhau, rồi tính confidence, lift và các tiêu chí khác.

### 6.1. Ví dụ luật bia → tã

Trong 8 giao dịch:

- Support của {bia, tã} là \(3/8=0{,}375\).
- Support của {bia} là \(3/8=0{,}375\).
- Support của {tã} là \(4/8=0{,}5\).

Luật bia → tã có:

\[
\operatorname{support}=0{,}375.
\]

\[
\operatorname{confidence}
=\frac{0{,}375}{0{,}375}=1.
\]

\[
\operatorname{lift}=\frac{1}{0{,}5}=2.
\]

Diễn giải: cả ba giao dịch có bia đều có tã; support của luật là 37,5% và confidence là 100% trong bộ dữ liệu này. Lift bằng 2 nghĩa là tã xuất hiện cùng bia gấp đôi mức support nền của tã. Điều này không chứng minh bia làm khách hàng mua tã; có thể còn biến ẩn như loại khách hàng hoặc thời điểm mua.

### 6.2. Confidence có thể gây hiểu lầm

Nếu một mặt hàng Y xuất hiện trong 95% giao dịch, nhiều luật có Y ở vế phải sẽ có confidence cao ngay cả khi X không cung cấp thêm thông tin. Lift giúp so sánh confidence với support nền của Y.

Ngoài lift, có thể xem:

- **Leverage:** chênh lệch giữa support quan sát của \(X\cup Y\) và support kỳ vọng nếu X, Y độc lập.
- **Conviction:** đo mức độ một luật tránh các trường hợp X xảy ra mà Y không xảy ra; nhạy với confidence và support của Y.
- **Kulczynski hoặc cosine:** các thước đo khác khi cần giảm một số thiên lệch của support/confidence.

Không nên chọn luật chỉ vì confidence cao. Cần cân nhắc support đủ lớn, lift có ý nghĩa, số lượng luật cần review và khả năng hành động.

### 6.3. Lọc luật theo nghiệp vụ

Một luật có support cao nhưng quá hiển nhiên có thể ít giá trị. Một luật có lift cao nhưng chỉ xuất hiện trong hai giao dịch có thể không đáng tin. Có thể đặt điều kiện đồng thời:

- Minimum support để loại các kết hợp quá hiếm.
- Minimum confidence để kiểm soát tỷ lệ đồng xuất hiện có điều kiện.
- Lift lớn hơn 1 hoặc một ngưỡng nghiệp vụ.
- Minimum transaction count để tránh kết luận từ quá ít dữ liệu.
- Giới hạn độ dài vế trái/vế phải để luật dễ giải thích.

Sau đó chuyên gia cần kiểm tra tính hợp lý, tính ổn định theo thời gian và khả năng sử dụng của luật.

## 7. Thực hành FP-growth bằng Python

### 7.1. Cài đặt và mã hóa giao dịch

Thư viện mlxtend cung cấp hàm fpgrowth để khai thác frequent itemsets từ bảng one-hot. Mỗi dòng là một giao dịch, mỗi cột là một mặt hàng; giá trị True nghĩa mặt hàng có mặt trong giao dịch.

~~~python
import pandas as pd

items = ["bánh mì", "sữa", "tã", "bia", "bơ"]

transactions = [
    ["bánh mì", "sữa", "bơ"],
    ["bánh mì", "bơ"],
    ["bánh mì", "sữa"],
    ["bánh mì", "tã", "bia"],
    ["bánh mì", "sữa", "bơ"],
    ["bánh mì", "tã", "bia"],
    ["sữa", "tã", "bia"],
    ["bánh mì", "sữa", "tã"],
]

basket = pd.DataFrame(
    [
        [item in transaction for item in items]
        for transaction in transactions
    ],
    columns=items,
    dtype=bool,
)

print(basket)
~~~

Trong dữ liệu thật, cần xác định rõ một giao dịch là gì. Nếu dữ liệu nguồn có nhiều dòng cho cùng một hóa đơn, phải gom thành một basket trước. Một mặt hàng xuất hiện nhiều dòng trong cùng hóa đơn thường chỉ được tính một lần nếu bài toán là hiện diện/không hiện diện.

### 7.2. Khai thác frequent itemsets

~~~python
from mlxtend.frequent_patterns import fpgrowth

frequent_itemsets = fpgrowth(
    basket,
    min_support=3 / 8,
    use_colnames=True,
)

frequent_itemsets = frequent_itemsets.sort_values(
    by="support",
    ascending=False,
)

print(frequent_itemsets.to_string(index=False))
~~~

Tham số min_support là tỷ lệ, không phải support count. Với 8 giao dịch và ngưỡng 3/8, các itemset có ít nhất 3 lần xuất hiện được giữ lại. Khi dữ liệu lớn, có thể dùng min_support dạng tỷ lệ theo mục tiêu và cân nhắc giới hạn độ dài itemset nếu thư viện hỗ trợ.

### 7.3. Sinh luật kết hợp

~~~python
from mlxtend.frequent_patterns import association_rules

rules = association_rules(
    frequent_itemsets,
    metric="confidence",
    min_threshold=0.70,
)

selected_rules = rules[
    ["antecedents", "consequents", "support", "confidence", "lift"]
].sort_values(
    by=["lift", "confidence", "support"],
    ascending=False,
)

print(selected_rules.to_string(index=False))
~~~

Trong ví dụ, luật bia → tã có support 0,375, confidence 1,0 và lift 2,0. Kết quả cụ thể phụ thuộc phiên bản thư viện và cách sắp xếp hiển thị, nhưng các giá trị support/confidence/lift theo bộ giao dịch trên phải khớp phép tính tay.

### 7.4. Lọc luật theo lift và số lần xuất hiện

~~~python
min_support_count = 3
n_transactions = len(basket)
min_support = min_support_count / n_transactions

rules_with_count = rules.assign(
    support_count=(rules["support"] * n_transactions).round().astype(int)
)

useful_rules = rules_with_count[
    (rules_with_count["support"] >= min_support)
    & (rules_with_count["lift"] > 1.0)
    & (rules_with_count["support_count"] >= min_support_count)
]

print(
    useful_rules[
        [
            "antecedents",
            "consequents",
            "support_count",
            "support",
            "confidence",
            "lift",
        ]
    ]
)
~~~

Đoạn lọc trên minh họa cách đặt tiêu chí; ngưỡng thực tế cần được chọn theo mục tiêu và quy mô dữ liệu. Nếu support được làm tròn quá sớm, không nên dùng giá trị đã làm tròn để quyết định ngưỡng; hãy giữ số thực đầy đủ và chỉ làm tròn khi hiển thị.

## 8. FP-growth so với Apriori

| Tiêu chí | Apriori | FP-growth |
| --- | --- | --- |
| Cách tìm | Sinh candidate theo từng cấp và đếm support | Nén dữ liệu vào FP-tree rồi khai thác conditional trees |
| Quét dữ liệu ban đầu | Thường nhiều lượt, theo từng cấp | Hai lượt để đếm item và xây FP-tree |
| Candidate generation | Có | Không sinh candidate toàn cục theo kiểu Apriori |
| Cấu trúc dữ liệu | Candidate sets và support counts | FP-tree, header table, node-link |
| Lợi thế | Đơn giản, dễ giải thích và triển khai | Tránh nhiều candidate, tận dụng tiền tố giao dịch lặp |
| Hạn chế | Candidate có thể bùng nổ, quét dữ liệu nhiều lần | Cây điều kiện/đệ quy có thể tốn bộ nhớ; ít nén khi tiền tố ít trùng |
| Khi phù hợp | Dữ liệu nhỏ hoặc itemset ngắn, cần thuật toán dễ kiểm tra | Dữ liệu có nhiều mẫu phổ biến, giao dịch chia sẻ tiền tố và candidate lớn |

FP-growth thường giảm chi phí duyệt tổ hợp so với Apriori trong dữ liệu phù hợp, nhưng không phải lúc nào cũng nhanh hơn. Nếu dữ liệu rất thưa, giao dịch ít chia sẻ tiền tố hoặc số item phổ biến nhỏ, chi phí xây cây và cấp phát conditional trees có thể không đem lại lợi ích rõ rệt.

### 8.1. FP-growth có thể gặp giới hạn gì?

- **FP-tree ít nén:** nếu các giao dịch có thứ tự mặt hàng khác biệt, cây có thể có nhiều nhánh.
- **Conditional trees lớn:** một số hậu tố có nhiều đường tiền tố và tạo cây điều kiện lớn.
- **Nhiều frequent patterns:** nếu minimum support quá thấp, số kết quả có thể rất lớn dù không có candidate generation.
- **Bộ nhớ:** FP-tree và các cấu trúc đệ quy vẫn cần lưu nhiều nút.
- **Dữ liệu cập nhật liên tục:** FP-growth cổ điển thường khai thác trên một tập giao dịch cố định; cập nhật cây theo luồng cần kỹ thuật incremental/streaming riêng.

Vì vậy, giảm candidate generation không đồng nghĩa chi phí tính toán bằng hằng số hoặc không phụ thuộc số frequent patterns.

## 9. Chọn ngưỡng và sử dụng luật trong thực tế

### 9.1. Minimum support quá cao hoặc quá thấp

Minimum support cao:

- Ít itemset và luật hơn.
- Dễ tập trung vào kết hợp phổ biến.
- Có thể bỏ lỡ mẫu hành vi hiếm nhưng có giá trị.

Minimum support thấp:

- Tìm được nhiều kết hợp hiếm hơn.
- Số frequent itemsets và luật có thể tăng mạnh.
- Nhiều luật chỉ dựa trên ít giao dịch và dễ không ổn định.

Nên chọn ngưỡng bằng cách xem số giao dịch tối thiểu cần để một kết hợp đáng tin, sau đó kiểm tra số itemsets/luật được sinh ra và khả năng review.

### 9.2. Chú ý thời gian và nhóm khách hàng

Một luật có thể đúng trong một giai đoạn nhưng biến mất ở giai đoạn khác. Khi dùng luật để gợi ý hoặc ra quyết định:

- So sánh support và lift theo cửa sổ thời gian.
- Kiểm tra luật trên giai đoạn tương lai chưa dùng để khai thác.
- Phân tích riêng theo nhóm cửa hàng, khu vực hoặc phân khúc nếu có cơ sở.
- Tránh trộn các giai đoạn có thay đổi lớn về danh mục sản phẩm hoặc chính sách bán hàng.

Nếu dùng dữ liệu tương lai để chọn luật rồi báo kết quả trên cùng giai đoạn, đánh giá sẽ lạc quan. Nên khai thác trên giai đoạn quá khứ và kiểm tra luật ở giai đoạn sau.

### 9.3. Association không phải causation

Luật “mua bia → mua tã” không chứng minh bia khiến khách mua tã. Có thể có biến ẩn, mùa vụ, chương trình khuyến mãi hoặc đặc điểm nhóm khách hàng. Luật kết hợp hữu ích cho khám phá, gợi ý và tạo giả thuyết; để kết luận tác động của một chương trình bán hàng cần thiết kế thử nghiệm hoặc phương pháp suy luận nhân quả phù hợp.

### 9.4. Quy trình thực hành

~~~mermaid
flowchart TD
    A["Xác định đơn vị giao dịch"] --> B["Chuẩn hóa danh mục và basket"]
    B --> C["Chọn minimum support"]
    C --> D["Đếm item và sắp thứ tự toàn cục"]
    D --> E["Xây FP-tree"]
    E --> F["Tạo conditional pattern base/tree"]
    F --> G["Khai thác frequent itemsets"]
    G --> H["Sinh luật kết hợp"]
    H --> I["Lọc support, confidence, lift"]
    I --> J["Kiểm tra theo thời gian và nghiệp vụ"]
    J --> K["Thử nghiệm và theo dõi"]
~~~

## 10. Bài tập tự luyện

Hãy tự giải trước khi xem gợi ý đối chiếu.

### Bài 1 — Tính support và confidence

Có 20 giao dịch; 8 giao dịch chứa cà phê, 6 giao dịch chứa cả cà phê và sữa, 10 giao dịch chứa sữa.

a. Tính support của itemset {cà phê, sữa}.

b. Tính confidence của luật cà phê → sữa.

c. Tính lift của luật đó.

### Bài 2 — Apriori và tính chất downward closure

Một itemset {A, B} có support 0,08, trong khi minimum support là 0,10.

a. Có cần kiểm tra support của {A, B, C} không?

b. Nêu tính chất giúp loại candidate này.

c. Vì sao Apriori vẫn có thể tốn kém khi số mặt hàng phổ biến lớn?

### Bài 3 — FP-tree

Hai giao dịch sau khi sắp xếp là A → B → C và A → B → D.

a. Vẽ FP-tree sau khi chèn cả hai giao dịch.

b. Nút A và B có count bao nhiêu?

c. FP-tree tiết kiệm bộ nhớ ở điểm nào?

### Bài 4 — Conditional pattern base

Một hậu tố X có hai đường tiền tố:

- A, B với trọng số 2.
- A, C với trọng số 3.

Minimum support count là 3.

a. Tính support có trọng số của A, B, C.

b. Những mặt hàng nào còn trong conditional FP-tree?

c. Nêu các pattern hai mặt hàng có thể tạo cùng X từ các tiền tố còn lại.

### Bài 5 — Confidence và lift

Một luật có support 0,12, confidence 0,80 và support của vế phải là 0,40.

a. Tính lift.

b. Diễn giải lift.

c. Nếu confidence cao nhưng lift gần 1, cần thận trọng điều gì?

### Bài 6 — Chọn thuật toán

Một tập dữ liệu có hàng triệu giao dịch, nhiều giao dịch chia sẻ các tiền tố mặt hàng phổ biến và Apriori tạo rất nhiều candidate.

a. Vì sao FP-growth là lựa chọn đáng thử?

b. Hai cấu trúc nào giúp FP-growth khai thác hiệu quả?

c. Nêu hai giới hạn vẫn cần đo trong benchmark.

### Gợi ý tự đối chiếu

**Bài 1.** a. \(6/20=0{,}30\). b. \(6/8=0{,}75\). c. Support sữa là \(10/20=0{,}50\), nên lift \(=0{,}75/0{,}50=1{,}5\).

**Bài 2.** a. Không. b. Tính chất downward closure: tập con của một frequent itemset phải frequent; tương đương, siêu tập của một itemset không frequent cũng không frequent. c. Số candidate có thể tăng theo tổ hợp của nhiều item phổ biến và thuật toán cần nhiều lượt quét để đếm.

**Bài 3.** a. Root → A:2 → B:2, sau đó từ B rẽ thành C:1 và D:1. b. A=2, B=2. c. Hai giao dịch dùng chung tiền tố A → B nên chỉ lưu một lần với count tăng lên.

**Bài 4.** a. A=5, B=2, C=3. b. A và C đạt ngưỡng; B bị loại. c. Pattern {A, X} có count 5; {C, X} có count 3. Không có {A, C, X} vì không có đường nào chứa cả A và C.

**Bài 5.** a. \(0{,}80/0{,}40=2\). b. Vế phải xuất hiện cùng vế trái gấp đôi mức kỳ vọng theo support nền. c. Vế phải vốn rất phổ biến nên confidence cao có thể không thể hiện mối liên hệ mạnh; cần xem lift và support.

**Bài 6.** a. FP-growth nén các tiền tố lặp trong FP-tree và tránh sinh candidate toàn cục theo từng cấp. b. FP-tree cùng header table/node-link; conditional pattern base/tree giúp khai thác đệ quy. c. Cây có thể ít nén nếu giao dịch ít tiền tố chung; conditional trees và số frequent patterns vẫn có thể tốn bộ nhớ/thời gian.

## Tổng kết

FP-growth tìm frequent itemsets bằng cách nén giao dịch vào FP-tree rồi khai thác các conditional pattern base và conditional FP-tree. Cách làm này tránh candidate generation theo từng cấp và thường giảm số lượt quét cơ sở dữ liệu so với Apriori. Header table và node-link giúp truy cập các nút cùng mặt hàng; khai thác đệ quy theo hậu tố tạo ra các mẫu phổ biến. Sau đó, association rules được sinh từ frequent itemsets và đánh giá bằng support, confidence, lift cùng các chỉ số bổ sung. Hiệu quả thực tế phụ thuộc mức chia sẻ tiền tố, ngưỡng support, kích thước cây và số pattern đầu ra; luật kết hợp chỉ mô tả đồng xuất hiện, không chứng minh quan hệ nhân quả.
