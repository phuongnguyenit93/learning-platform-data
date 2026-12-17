# Mô hình hóa giao dịch, item và itemset

Phân tích luật kết hợp bắt đầu từ một câu hỏi tưởng như đơn giản: những mặt hàng nào thường xuất hiện cùng nhau trong một lần mua, một phiên sử dụng hoặc một sự kiện? Trước khi tìm các kết hợp phổ biến, ta phải biểu diễn dữ liệu sao cho mỗi lần quan sát có một ranh giới rõ ràng, mỗi mặt hàng có một định danh nhất quán và mỗi giao dịch trở thành một tập các item.

Ba khái niệm nền tảng:

- **Giao dịch (transaction):** một đơn vị quan sát chứa các item cùng xuất hiện theo định nghĩa của bài toán.
- **Item:** một loại đối tượng hoặc sự kiện được xem là một phần tử trong giao dịch.
- **Itemset:** một tập gồm một hoặc nhiều item, không xét thứ tự và không chứa phần tử lặp.

Ví dụ, một hóa đơn có bánh mì, sữa và trứng được biểu diễn thành giao dịch {bánh mì, sữa, trứng}. Itemset {bánh mì, sữa} xuất hiện trong giao dịch đó. Nếu hóa đơn có hai dòng cùng mã sữa, trong phân tích hiện diện/không hiện diện, sữa vẫn là một item trong basket; số lượng mua là một thuộc tính khác cần giữ riêng nếu bài toán cần phân tích số lượng.

Trong mô-đun **AI_MACHINE_LEARNING**, mô hình hóa giao dịch là bước chuẩn bị dữ liệu cho frequent itemset mining và association rule mining. Nếu định nghĩa transaction hoặc item sai, các support và luật được khai thác sau đó cũng sai, dù thuật toán tính toán chính xác.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định đơn vị giao dịch và ranh giới của một transaction.
2. Phân biệt transaction, item, itemset và chuỗi sự kiện có thứ tự.
3. Chuẩn hóa mã item và xử lý dòng trùng, số lượng, hủy và hoàn trả.
4. Biểu diễn dữ liệu từ dạng transaction-line thành basket.
5. Tạo ma trận transaction–item dạng nhị phân hoặc thưa.
6. Tính support count và support của một itemset.
7. Chọn cách định nghĩa basket phù hợp với hóa đơn, phiên truy cập hoặc sự kiện.
8. Nhận diện các lỗi mô hình hóa có thể làm sai kết quả khai thác luật.

## 1. Giao dịch là đơn vị quan sát

### 1.1. Transaction không nhất thiết là một khách hàng

Trong phân tích giỏ hàng bán lẻ, một transaction thường là một hóa đơn hoặc đơn hàng. Một khách hàng có thể tạo nhiều transaction:

| transaction_id | customer_id | items |
| --- | --- | --- |
| T1001 | C01 | bánh mì, sữa |
| T1002 | C01 | cà phê, đường |
| T1003 | C02 | sữa, trứng |

Nếu gộp mọi mặt hàng của C01 thành một basket, ta sẽ biến hai lần mua riêng thành một giao dịch giả. Điều này trả lời câu hỏi “khách hàng này từng mua những gì trong toàn bộ lịch sử”, không còn trả lời câu hỏi “những mặt hàng nào thường được mua cùng một lần”.

Vì vậy, cần chọn đơn vị quan sát trước khi tổng hợp:

- Hóa đơn: item xuất hiện trong cùng lần thanh toán.
- Đơn hàng: item thuộc cùng một đơn, có thể khác hóa đơn nếu đơn được giao nhiều đợt.
- Phiên truy cập: hành động của người dùng trong cùng một session.
- Phiên học: các hoạt động được thực hiện trong cùng một lần học.
- Sự kiện: các item cùng xuất hiện trong một khoảng thời gian hoặc một ngữ cảnh được định nghĩa.

Không có một ranh giới transaction đúng cho mọi bài toán. Ranh giới phải khớp với câu hỏi cần trả lời.

### 1.2. Khóa giao dịch phải xác định duy nhất một basket

Một bảng chi tiết hóa đơn thường có nhiều dòng cho cùng một transaction:

| transaction_id | customer_id | item_id | quantity |
| --- | --- | --- | ---: |
| T1001 | C01 | bread | 1 |
| T1001 | C01 | milk | 2 |
| T1001 | C01 | eggs | 1 |
| T1002 | C01 | coffee | 1 |
| T1002 | C01 | sugar | 1 |

Ở đây, transaction_id xác định basket. Nếu mã giao dịch chỉ duy nhất trong từng cửa hàng hoặc từng ngày, khóa thực tế có thể phải là tổ hợp như (store_id, transaction_id) hoặc (business_date, receipt_number).

Không dùng customer_id làm khóa basket khi mục tiêu là phân tích đồng mua trong từng lần giao dịch. Cũng không dùng item_id làm khóa giao dịch.

### 1.3. Định nghĩa ranh giới trong dữ liệu sự kiện

Với dữ liệu web hoặc ứng dụng, có thể không có sẵn hóa đơn. Ta phải quy định thế nào là một session:

- Một phiên đăng nhập.
- Một lần truy cập một trang hoặc một quy trình.
- Một nhóm sự kiện của cùng user trong một cửa sổ thời gian.
- Một phiên được ngăn cách bởi khoảng thời gian không hoạt động.

Ví dụ, nhóm click của một người dùng thành session dựa trên thời gian im lặng có thể hữu ích, nhưng khoảng ngắt 15, 30 hay 60 phút phải được chọn theo hành vi sản phẩm và kiểm tra độ nhạy. Không nên áp dụng một con số mặc định cho mọi hệ thống.

Nếu mục tiêu là phân tích thứ tự hành động, cần giữ timestamp và dùng phương pháp khai thác chuỗi (*sequential pattern mining*). Association rules trên transaction thông thường chỉ quan tâm item có cùng xuất hiện, không quan tâm item nào xảy ra trước.

## 2. Item là gì?

### 2.1. Định danh item

Item là đơn vị được tính là một phần tử trong basket. Với bán lẻ, item có thể là:

- SKU hoặc mã biến thể sản phẩm.
- Sản phẩm ở cấp product family.
- Nhãn hàng hoặc danh mục.
- Một thuộc tính được rời rạc hóa, chẳng hạn price_high.

Với hệ thống số, item có thể là:

- Một trang đã xem.
- Một tính năng đã sử dụng.
- Một loại sự kiện.
- Một khóa học hoặc tài liệu đã mở.

Điều quan trọng là cấp độ item phải nhất quán. Nếu hôm nay milk_1L được xem là một item riêng, nhưng ngày mai lại gộp vào milk, support của item sẽ không còn cùng ý nghĩa.

### 2.2. Mã chuẩn và tên hiển thị

Nên dùng mã định danh ổn định để khai thác, còn tên hiển thị chỉ phục vụ đọc báo cáo:

| item_id | canonical_name | category | variant |
| --- | --- | --- | --- |
| P001 | sữa tươi | đồ uống | 1 lít |
| P002 | sữa tươi | đồ uống | 2 lít |
| P003 | bánh mì | thực phẩm | nguyên cám |

Hai mã P001 và P002 có thể là hai item riêng ở cấp SKU, nhưng cùng một item sữa tươi ở cấp product family. Chọn cấp nào phụ thuộc câu hỏi:

- Muốn gợi ý đúng biến thể khách sẽ mua: dùng SKU.
- Muốn hiểu quan hệ giữa các loại sản phẩm: có thể dùng product family hoặc category.

Không nên gộp các biến thể chỉ vì tên gần giống nhau nếu khác biệt đó có ý nghĩa với quyết định kinh doanh.

### 2.3. Chuẩn hóa item

Trước khi tạo basket, kiểm tra:

- Khoảng trắng đầu/cuối và ký tự không nhìn thấy.
- Viết hoa/viết thường và dấu tiếng Việt.
- Mã sản phẩm cũ và mã thay thế.
- Biến thể, dung tích, kích thước hoặc gói sản phẩm.
- Mã rỗng, null, mã không có trong danh mục.
- Item bị đổi tên nhưng thực chất cùng một thực thể.

Nên tạo bảng ánh xạ từ mã nguồn sang mã chuẩn và lưu phiên bản ánh xạ. Không dùng tên tự do làm khóa nếu hệ thống có mã định danh ổn định.

### 2.4. Itemset là tập hợp, không phải danh sách có thứ tự

Itemset {bread, milk} và {milk, bread} là cùng một tập. Thứ tự các item trong transaction không ảnh hưởng support.

Một itemset không chứa lặp. {milk, milk} vẫn chỉ là {milk} trong biểu diễn tập hợp.

Điều này khác với chuỗi:

- view_product → add_to_cart → purchase
- purchase → view_product

Hai chuỗi trên khác nhau vì thứ tự sự kiện có ý nghĩa. Association rules cơ bản không mô hình hóa thứ tự đó.

## 3. Transaction, item và itemset trong một mô hình dữ liệu

### 3.1. Hai bảng nguồn thường gặp

Một mô hình dữ liệu đơn giản có thể gồm:

**Bảng giao dịch**

| transaction_id | customer_id | occurred_at | channel |
| --- | --- | --- | --- |
| T1001 | C01 | 2026-04-01 09:10 | store |
| T1002 | C01 | 2026-04-03 18:25 | web |

**Bảng dòng giao dịch**

| transaction_id | item_id | quantity | unit_price |
| --- | --- | ---: | ---: |
| T1001 | P001 | 1 | 28000 |
| T1001 | P003 | 2 | 18000 |
| T1002 | P002 | 1 | 52000 |

Có thể bổ sung bảng danh mục item để ánh xạ mã, tên, nhóm hàng và biến thể. Khi tạo basket, nối đúng khóa giao dịch và lấy các item hợp lệ.

### 3.2. Quan hệ giữa các khái niệm

~~~mermaid
erDiagram
    TRANSACTION ||--o{ TRANSACTION_ITEM : contains
    ITEM ||--o{ TRANSACTION_ITEM : appears_in
    TRANSACTION {
        string transaction_id
        string customer_id
        datetime occurred_at
    }
    TRANSACTION_ITEM {
        string transaction_id
        string item_id
        int quantity
    }
    ITEM {
        string item_id
        string canonical_name
        string category
    }
~~~

Một transaction có thể có nhiều dòng item; một item có thể xuất hiện trong nhiều transaction. Bảng transaction-item là quan hệ nhiều-nhiều giữa hai thực thể.

### 3.3. Từ dòng giao dịch sang basket

Sau khi làm sạch, có thể biểu diễn dữ liệu ở dạng:

~~~python
transactions = [
    {"bread", "milk", "eggs"},
    {"bread", "milk"},
    {"bread", "butter"},
]
~~~

Mỗi phần tử của danh sách ngoài là một transaction. Mỗi set bên trong là basket gồm các item duy nhất của transaction đó.

Nếu cần giữ số lượng hoặc giá trị, lưu chúng trong bảng chi tiết riêng hoặc cấu trúc có trọng số. Không nên làm mất dữ liệu số lượng chỉ vì bước khai thác association rules cơ bản dùng hiện diện/không hiện diện.

## 4. Mô hình nhị phân transaction–item

### 4.1. Ma trận incidence

Gọi \(N\) là số giao dịch và \(M\) là số item khác nhau. Ta có thể tạo ma trận nhị phân:

\[
X\in\{0,1\}^{N\times M},
\]

với:

\[
X_{tj}=
\begin{cases}
1 & \text{nếu transaction }t\text{ chứa item }j,\\
0 & \text{nếu không chứa item }j.
\end{cases}
\]

Ví dụ:

| Transaction | bread | milk | eggs | butter |
| --- | ---: | ---: | ---: | ---: |
| T1 | 1 | 1 | 1 | 0 |
| T2 | 1 | 1 | 0 | 0 |
| T3 | 1 | 0 | 0 | 1 |
| T4 | 0 | 1 | 1 | 0 |
| T5 | 1 | 1 | 1 | 0 |
| T6 | 0 | 1 | 0 | 1 |

Mỗi hàng là một basket; mỗi cột là một item. Giá trị 1 chỉ nói item xuất hiện ít nhất một lần trong transaction.

### 4.2. Dạng nhị phân và dạng số lượng

Hai cách biểu diễn trả lời hai câu hỏi:

**Binary presence:** item có xuất hiện hay không. Đây là dạng chuẩn cho nhiều thuật toán frequent itemset và association rules.

**Quantity/count:** số lượng item xuất hiện trong transaction. Ví dụ T1 có hai hộp sữa thì giá trị cột milk là 2.

Nếu câu hỏi là “sữa có thường được mua cùng bánh mì không?”, binary presence thường phù hợp. Nếu câu hỏi là “mua bao nhiêu sữa khi mua bánh mì?”, cần mô hình có xét số lượng hoặc luật định lượng (*quantitative association rules*).

Không nên chuyển count thành binary mà quên ghi lại quyết định đó; cũng không nên đưa số lượng vào thuật toán chỉ nhận dữ liệu boolean mà không biết thư viện xử lý giá trị khác 0 như thế nào.

### 4.3. Vì sao ma trận thường rất thưa?

Mỗi transaction thường chỉ chứa một số ít item so với toàn bộ catalog. Nếu có 100.000 mặt hàng nhưng mỗi hóa đơn chỉ có 10 mặt hàng, phần lớn ô trong ma trận bằng 0.

Lưu ma trận dense cần bộ nhớ tỷ lệ với \(N\times M\). Dữ liệu sparse chỉ lưu vị trí và giá trị khác 0, tiết kiệm bộ nhớ đáng kể khi mật độ thấp. Với dữ liệu lớn, nên giữ basket hoặc sparse matrix thay vì tạo DataFrame dense toàn bộ catalog nếu không cần thiết.

## 5. Support count và support của itemset

### 5.1. Support count

Với itemset \(A\), support count là số transaction chứa toàn bộ item trong \(A\):

\[
\operatorname{count}(A)
=\sum_{t=1}^{N}\mathbf{1}[A\subseteq T_t],
\]

trong đó \(\mathbf{1}[\cdot]\) bằng 1 nếu điều kiện đúng và 0 nếu sai.

### 5.2. Support dạng tỷ lệ

Support của itemset:

\[
\boxed{
\operatorname{support}(A)
=\frac{\operatorname{count}(A)}{N}
}
\]

Trong đó \(N\) là số transaction hợp lệ được đưa vào phân tích. Cần định nghĩa rõ mẫu số sau khi lọc các giao dịch hủy, hoàn trả hoặc basket rỗng.

### 5.3. Ví dụ tính support

Xét sáu transaction:

| Transaction | Basket |
| --- | --- |
| T1 | bread, milk, eggs |
| T2 | bread, milk |
| T3 | bread, butter |
| T4 | milk, eggs |
| T5 | bread, milk, eggs |
| T6 | milk, butter |

Support count của từng item:

| Item | Số transaction chứa item | Support |
| --- | ---: | ---: |
| bread | 4 | \(4/6\approx0{,}667\) |
| milk | 5 | \(5/6\approx0{,}833\) |
| eggs | 3 | \(3/6=0{,}5\) |
| butter | 2 | \(2/6\approx0{,}333\) |

Itemset {bread, milk} xuất hiện trong T1, T2 và T5:

\[
\operatorname{count}(\{\text{bread},\text{milk}\})=3,
\]

\[
\operatorname{support}(\{\text{bread},\text{milk}\})
=\frac{3}{6}=0{,}5.
\]

Itemset {milk, eggs} xuất hiện trong T1, T4 và T5, cũng có support 0,5.

### 5.4. Support của itemset không phải support của từng item cộng lại

Support của {bread, milk} là tỷ lệ giao dịch có **cả hai** item. Không cộng support bread và support milk:

\[
P(\text{bread}\cap\text{milk})
\neq
P(\text{bread})+P(\text{milk}).
\]

Theo công thức xác suất:

\[
P(A\cap B)\leq\min(P(A),P(B)).
\]

Do đó support của một itemset không thể lớn hơn support của bất kỳ item đơn nào nằm trong itemset đó.

### 5.5. Minimum support

Minimum support là ngưỡng tối thiểu để một itemset được coi là frequent. Có thể biểu diễn dưới dạng tỷ lệ hoặc số lần xuất hiện:

- min_support = 0.5: itemset phải xuất hiện trong ít nhất 50% transaction.
- min_count = 3: itemset phải xuất hiện ít nhất ba transaction.

Với \(N\) transaction, hai cách liên hệ bằng:

\[
\operatorname{min\_count}
=\left\lceil \operatorname{min\_support}\times N\right\rceil.
\]

Ngưỡng quá cao có thể bỏ qua các kết hợp có giá trị nhưng ít phổ biến; ngưỡng quá thấp có thể tạo ra rất nhiều itemset hiếm, khó kiểm tra và dễ thiếu ổn định.

### 5.6. Tính chất tập con

Nếu \(B\subseteq A\), mọi transaction chứa \(A\) cũng phải chứa \(B\). Vì vậy:

\[
\operatorname{support}(A)\leq\operatorname{support}(B).
\]

Ví dụ, support {bread, milk, eggs} không thể lớn hơn support {bread, milk}. Đây là tính chất downward closure (hay anti-monotonicity) được dùng để cắt tỉa tìm kiếm trong Apriori và nhiều thuật toán khai thác frequent itemsets.

## 6. Tạo basket từ dữ liệu dòng bằng Python

### 6.1. Dữ liệu giao dịch dạng long

Nguồn dữ liệu thường có một dòng cho mỗi item trong một transaction:

~~~python
import pandas as pd

lines = pd.DataFrame(
    [
        ("T1", "bread", 1, "completed"),
        ("T1", "milk", 1, "completed"),
        ("T1", "eggs", 1, "completed"),
        ("T2", "bread", 1, "completed"),
        ("T2", "milk", 1, "completed"),
        ("T3", "bread", 1, "completed"),
        ("T3", "butter", 1, "completed"),
        ("T4", "milk", 1, "completed"),
        ("T4", "eggs", 1, "completed"),
        ("T5", "bread", 1, "completed"),
        ("T5", "milk", 1, "completed"),
        ("T5", "eggs", 1, "completed"),
        ("T6", "milk", 1, "completed"),
        ("T6", "butter", 1, "completed"),
    ],
    columns=["transaction_id", "item_id", "quantity", "status"],
)
~~~

Đây là dữ liệu minh họa. Trong dữ liệu thật, cần có khóa transaction đúng, item ID đã chuẩn hóa và quy tắc xác định trạng thái giao dịch hợp lệ.

### 6.2. Làm sạch và tạo basket nhị phân

~~~python
# Chỉ lấy các dòng thuộc giao dịch hoàn tất theo định nghĩa bài toán.
valid_lines = lines.loc[
    lines["status"].eq("completed")
].copy()

valid_lines = valid_lines.dropna(
    subset=["transaction_id", "item_id"]
)
valid_lines["item_id"] = (
    valid_lines["item_id"]
    .astype(str)
    .str.strip()
)

valid_lines = valid_lines.loc[
    valid_lines["item_id"].ne("")
]

# Một item chỉ xuất hiện một lần trong basket nhị phân.
basket_lines = valid_lines[
    ["transaction_id", "item_id"]
].drop_duplicates()

basket_by_id = (
    basket_lines
    .groupby("transaction_id", sort=False)["item_id"]
    .apply(list)
)

transaction_ids = basket_by_id.index.tolist()
baskets = basket_by_id.tolist()

print(baskets)
~~~

drop_duplicates ở đây áp dụng cho bài toán hiện diện/không hiện diện. Nếu cần phân tích số lượng, hãy tổng hợp quantity theo transaction–item trước và lưu riêng bảng số lượng; không bỏ mất số lượng nguồn.

Nếu transaction ID chỉ duy nhất trong từng cửa hàng, phải nhóm theo cả khóa cửa hàng và transaction ID, hoặc tạo một khóa tổng hợp duy nhất trước bước groupby.

### 6.3. Tạo ma trận one-hot bằng TransactionEncoder

Thư viện mlxtend có TransactionEncoder để chuyển danh sách basket thành ma trận boolean:

~~~python
import pandas as pd
from mlxtend.preprocessing import TransactionEncoder

encoder = TransactionEncoder()
encoded = encoder.fit(baskets).transform(baskets)

basket_matrix = pd.DataFrame(
    encoded,
    columns=encoder.columns_,
    index=transaction_ids,
)

print(basket_matrix.astype(int))
~~~

Mỗi dòng là transaction, mỗi cột là item. Giá trị True biểu thị item có mặt. Có thể chuyển sang số nguyên để hiển thị hoặc tính toán.

### 6.4. Tạo sparse matrix cho dữ liệu lớn

Khi số item rất lớn và ma trận rất thưa, có thể yêu cầu encoder tạo sparse matrix:

~~~python
from mlxtend.preprocessing import TransactionEncoder

encoder = TransactionEncoder()
encoded_sparse = encoder.fit(baskets).transform(
    baskets,
    sparse=True,
)

print(encoded_sparse.shape)
print("Non-zero entries:", encoded_sparse.nnz)
~~~

Sparse matrix lưu các phần tử khác 0, giảm bộ nhớ khi phần lớn transaction không chứa phần lớn item. Một số hàm khai thác frequent itemsets nhận DataFrame boolean hoặc sparse DataFrame; hãy kiểm tra định dạng đầu vào mà thư viện và phiên bản đang dùng yêu cầu.

### 6.5. Tính support count bằng ma trận boolean

~~~python
itemset = ["bread", "milk"]

contains_itemset = basket_matrix[itemset].all(axis=1)
support_count = int(contains_itemset.sum())
support = support_count / len(basket_matrix)

print("Support count:", support_count)
print("Support:", support)
~~~

Với dữ liệu minh họa, support count của {bread, milk} là 3 và support là 0,5. Phép all(axis=1) kiểm tra tất cả cột của itemset đều True trong cùng một transaction.

## 7. Số lượng, dòng trùng, hủy và hoàn trả

### 7.1. Dòng trùng trong cùng transaction

Một hóa đơn có thể có hai dòng cùng mã item do hệ thống tách dòng theo giá, khuyến mãi hoặc lô hàng. Nếu mục tiêu là đồng xuất hiện, item chỉ cần có mặt một lần trong basket.

Ví dụ:

| transaction_id | item_id | quantity |
| --- | --- | ---: |
| T1 | milk | 1 |
| T1 | milk | 2 |
| T1 | bread | 1 |

Basket nhị phân là {milk, bread}. Tổng quantity của milk là 3 nếu phân tích số lượng. Hai phép biểu diễn không mâu thuẫn; chúng trả lời câu hỏi khác nhau.

### 7.2. Hủy đơn và hoàn trả

Một dòng đã hủy không nên được xem như item đã mua nếu mục tiêu là phân tích giỏ hàng hoàn tất. Với hoàn trả, cần xác định câu hỏi:

- Phân tích item được mua ban đầu: giữ sự kiện bán, xử lý hoàn trả riêng.
- Phân tích lượng hàng ròng: có thể trừ quantity hoàn trả.
- Phân tích hành vi đổi trả: xem return như một loại event riêng.

Không trộn quantity âm của hoàn trả vào basket boolean mà không có quy tắc rõ ràng. Nếu quantity ròng bằng 0, item có được xem là đã xuất hiện trong giao dịch hay không tùy định nghĩa nghiệp vụ.

### 7.3. Bundle và combo

Một combo có thể được lưu thành một mã item duy nhất hoặc được bung thành các thành phần. Nếu vừa giữ mã combo vừa bung các item con, các luật có thể phản ánh cấu trúc đóng gói do doanh nghiệp tạo ra thay vì hành vi mua độc lập. Hãy chọn một cấp biểu diễn phù hợp với câu hỏi và ghi rõ.

### 7.4. Item phân cấp

Một sản phẩm có thể thuộc nhiều cấp: SKU → product family → category. Có thể khai thác ở từng cấp riêng để trả lời các câu hỏi khác nhau. Tránh đưa đồng thời mọi cấp vào cùng basket nếu điều đó khiến item cha và item con luôn xuất hiện cùng nhau, tạo ra nhiều luật hiển nhiên.

## 8. Những quyết định mô hình hóa ảnh hưởng đến support

### 8.1. Chọn mẫu số transaction

Support dùng số transaction trong tập phân tích làm mẫu số. Nếu lọc các transaction rỗng sau khi loại item không hợp lệ, số lượng transaction có thể thay đổi.

Hãy xác định:

- Có tính đơn bị hủy không?
- Có tính transaction không còn item hợp lệ sau làm sạch không?
- Có tính đơn hoàn tất một phần không?
- Có tính đơn thử nghiệm hoặc giao dịch nội bộ không?

Nếu giữ các transaction không chứa item trong mẫu số, support sẽ thấp hơn. Nếu loại chúng, support phản ánh tỷ lệ trên các transaction có ít nhất một item hợp lệ. Cả hai có thể dùng được nếu câu hỏi và cách tính được ghi rõ.

### 8.2. Transaction có thể có một item

Một basket chỉ có một item vẫn là transaction hợp lệ nếu phù hợp định nghĩa. Nó đóng góp vào support của item đó nhưng không đóng góp vào support của itemset có từ hai item trở lên.

Không nên tự động loại mọi transaction một item chỉ vì chúng không tạo luật; việc loại có thể làm thay đổi mẫu số và support của các item đơn.

### 8.3. Phân nhóm theo thời gian, kênh hoặc khách hàng

Có thể khai thác riêng:

- Cửa hàng hoặc khu vực.
- Kênh online và offline.
- Nhóm khách hàng.
- Ngày trong tuần hoặc mùa vụ.
- Khoảng thời gian trước và sau một chiến dịch.

Nhưng cần đủ số transaction trong từng nhóm. Một luật có support cao trong nhóm nhỏ có thể chỉ xuất hiện do vài giao dịch. Hãy báo cả support count và support tỷ lệ để người đọc thấy quy mô bằng chứng.

### 8.4. Thay đổi catalog

Nếu item bị đổi mã, hết hàng hoặc thay đổi cách phân loại, support qua các giai đoạn có thể không so sánh trực tiếp được. Cần phiên bản hóa catalog và quy tắc ánh xạ item. Khi item mới xuất hiện, cũng cần phân biệt “không được mua” với “chưa có trong catalog ở giai đoạn đó”.

## 9. Từ itemset sang luật kết hợp

### 9.1. Itemset không có hướng

Itemset {bread, milk} không có hướng. Support của nó không thay đổi khi đổi thứ tự item.

### 9.2. Luật có hướng

Từ itemset {bread, milk}, có thể tạo hai luật:

- bread → milk
- milk → bread

Support của hai luật bằng nhau vì cả hai cùng dựa trên itemset {bread, milk}. Confidence có thể khác nhau vì mẫu số là support của vế trái:

\[
confidence(\text{bread}\Rightarrow\text{milk})
=\frac{support(\{\text{bread},\text{milk}\})}
{support(\{\text{bread}\})}.
\]

\[
confidence(\text{milk}\Rightarrow\text{bread})
=\frac{support(\{\text{bread},\text{milk}\})}
{support(\{\text{milk}\})}.
\]

Với dữ liệu sáu transaction ở trên:

- Support {bread, milk} = 3/6 = 0,5.
- Support {bread} = 4/6.
- Support {milk} = 5/6.

Do đó:

\[
confidence(\text{bread}\Rightarrow\text{milk})
=\frac{3/6}{4/6}=\frac{3}{4}=0{,}75.
\]

\[
confidence(\text{milk}\Rightarrow\text{bread})
=\frac{3/6}{5/6}=\frac{3}{5}=0{,}60.
\]

Hai hướng có support như nhau nhưng confidence khác nhau. Đây là lý do phải phân biệt itemset với association rule.

### 9.3. Không suy luận nhân quả

Nếu bread và milk thường xuất hiện cùng nhau, dữ liệu chỉ cho thấy quan hệ đồng xuất hiện trong tập transaction được quan sát. Nó không chứng minh mua bread khiến khách mua milk. Mùa vụ, chương trình khuyến mãi, vị trí trưng bày hoặc nhóm khách hàng có thể ảnh hưởng đến cả hai.

## 10. Quy trình mô hình hóa dữ liệu giao dịch

~~~mermaid
flowchart TD
    A["Xác định câu hỏi phân tích"] --> B["Chọn đơn vị transaction"]
    B --> C["Xác định khóa giao dịch và khóa item"]
    C --> D["Chuẩn hóa mã item và catalog"]
    D --> E["Lọc trạng thái, hủy, hoàn trả"]
    E --> F["Gộp dòng theo transaction-item"]
    F --> G["Tạo basket hoặc ma trận nhị phân"]
    G --> H["Kiểm tra số transaction, item và độ thưa"]
    H --> I["Tính support và khai thác itemset"]
    I --> J["Sinh và đánh giá association rules"]
~~~

Trước khi chạy thuật toán, nên kiểm tra tối thiểu:

1. Một transaction ID có xác định đúng một đơn vị quan sát không?
2. Một item ID có cùng ý nghĩa trên toàn bộ khoảng thời gian không?
3. Có item null, mã rỗng hoặc mã không hợp lệ không?
4. Dòng trùng đã được xử lý theo đúng mục tiêu chưa?
5. Hủy, hoàn trả và đơn hoàn tất một phần đã có quy tắc chưa?
6. Basket có chứa đúng item duy nhất hay đang trộn cả quantity?
7. Mẫu số support có được xác định và ghi rõ không?
8. Transaction có bị gộp nhầm theo customer hoặc session không?
9. Nếu so sánh theo thời gian, catalog và quy tắc tạo basket có nhất quán không?

## 11. Bài tập tự luyện

Hãy tự giải trước khi xem phần tự đối chiếu.

### Bài 1 — Chọn đơn vị transaction

Một khách hàng mua hàng ba lần trong một tháng. Hóa đơn thứ nhất có bánh mì và sữa; hóa đơn thứ hai có cà phê; hóa đơn thứ ba có sữa và trứng.

a. Nếu mục tiêu là tìm mặt hàng thường được mua cùng một lần, cần tạo bao nhiêu transaction?

b. Vì sao không nên gộp cả tháng thành một basket?

c. Nếu mục tiêu đổi thành phân tích các loại sản phẩm khách hàng từng mua trong tháng, đơn vị quan sát có thể thay đổi thế nào?

### Bài 2 — Item và itemset

Một transaction có các dòng: milk, milk, bread, eggs.

a. Basket nhị phân gồm những item nào?

b. Có bao nhiêu item khác nhau?

c. {milk, bread} và {bread, milk} có phải hai itemset khác nhau không?

### Bài 3 — Tính support

Có 6 transaction:

- T1: bread, milk, eggs
- T2: bread, milk
- T3: bread, butter
- T4: milk, eggs
- T5: bread, milk, eggs
- T6: milk, butter

a. Tính support count và support của bread.

b. Tính support count và support của {bread, milk}.

c. Tính support của {milk, eggs}.

### Bài 4 — Dòng trùng và quantity

Hóa đơn T1 có hai dòng milk với quantity lần lượt 1 và 2, cùng một dòng bread quantity 1.

a. Basket nhị phân là gì?

b. Tổng quantity của milk là bao nhiêu?

c. Khi nào cần giữ quantity thay vì chỉ dùng binary presence?

### Bài 5 — Ranh giới session

Một website ghi các click theo user và timestamp, không có transaction ID. Bạn muốn tìm các trang thường được xem trong cùng một phiên.

a. Cần định nghĩa thêm điều gì trước khi tạo transaction?

b. Vì sao một ngưỡng thời gian im lặng phải được kiểm tra theo ngữ cảnh?

c. Nếu muốn tìm trang A thường được xem trước trang B, association rules có đủ không?

### Bài 6 — Mẫu số support

Một tập có 100 hóa đơn; sau khi lọc trạng thái hủy và item không hợp lệ, còn 80 transaction có ít nhất một item hợp lệ. Một itemset xuất hiện trong 16 transaction.

a. Support trên tập transaction hợp lệ là bao nhiêu?

b. Nếu vẫn dùng 100 làm mẫu số thì support là bao nhiêu?

c. Vì sao báo cáo cần nói rõ mẫu số đã chọn?

### Gợi ý tự đối chiếu

**Bài 1.** a. Ba transaction, mỗi hóa đơn là một basket. b. Gộp theo tháng tạo ra đồng xuất hiện giả giữa các lần mua riêng. c. Có thể định nghĩa một basket theo customer-month nếu mục tiêu là tổng hợp hành vi của khách hàng trong tháng; cần ghi rõ đơn vị mới.

**Bài 2.** a. {milk, bread, eggs}. b. Ba item khác nhau. c. Không; itemset không có thứ tự.

**Bài 3.** a. Bread xuất hiện ở T1, T2, T3, T5 nên count 4, support 4/6 ≈ 0,667. b. {bread, milk} xuất hiện ở T1, T2, T5 nên count 3, support 0,5. c. {milk, eggs} xuất hiện ở T1, T4, T5 nên count 3, support 0,5.

**Bài 4.** a. {milk, bread}. b. 3. c. Khi câu hỏi liên quan lượng mua, giá trị giỏ hàng hoặc luật định lượng; với luật hiện diện cơ bản, binary presence thường phù hợp.

**Bài 5.** a. Định nghĩa session, khóa user/session, cách xử lý sự kiện hệ thống và khoảng thời gian kết thúc phiên. b. Hành vi session khác nhau giữa sản phẩm; một khoảng ngắt có thể tách nhầm hoặc gộp nhầm. c. Không; association rules cơ bản bỏ qua thứ tự, cần sequential pattern mining hoặc mô hình chuỗi.

**Bài 6.** a. 16/80 = 0,20 hay 20%. b. 16/100 = 0,16 hay 16%. c. Hai mẫu số trả lời hai câu hỏi khác nhau; không nêu mẫu số khiến người đọc không thể diễn giải hoặc so sánh support đúng.

## Tổng kết

Transaction là đơn vị quan sát; item là phần tử được ghi nhận trong transaction; itemset là tập item không có thứ tự và không lặp. Chất lượng khai thác luật kết hợp phụ thuộc vào cách xác định ranh giới transaction, khóa item, chuẩn hóa danh mục, xử lý dòng trùng và chọn mẫu số support. Dữ liệu dòng cần được chuyển thành basket hoặc ma trận transaction–item, thường ở dạng nhị phân và sparse. Support count đếm số transaction chứa toàn bộ itemset; support chia count cho số transaction hợp lệ. Trước khi dùng Apriori, FP-growth hoặc sinh luật, hãy bảo đảm dữ liệu biểu diễn đúng câu hỏi nghiệp vụ và ghi rõ mọi quyết định mô hình hóa.
# Mô hình hóa giao dịch, item và itemset

Trong mô-đun **AI_MACHINE_LEARNING**, một bài toán thực tế cần được chuyển thành biểu diễn dữ liệu phù hợp trước khi áp dụng thuật toán học máy hoặc khai phá mẫu. Với dữ liệu bán hàng, lượt mua, đơn hàng hoặc sự kiện sử dụng dịch vụ, mỗi quan sát thường chứa nhiều sản phẩm hay hành động xuất hiện cùng nhau. **Luật kết hợp (Association Rules)** khai thác các mẫu đồng xuất hiện đó để tìm những mối liên hệ có thể hữu ích cho phân tích giỏ hàng, gợi ý sản phẩm, bố trí danh mục hoặc khám phá hành vi.

Trước khi tìm luật, cần mô hình hóa dữ liệu thành các **giao dịch (transactions)**, xác định **item** là đơn vị gì và biểu diễn mỗi giao dịch thành một **itemset**. Quyết định này ảnh hưởng trực tiếp tới support, số lượng itemset, ý nghĩa của luật và khả năng diễn giải kết quả. Nếu gom sai ranh giới giao dịch, trộn nhiều cấp sản phẩm hoặc đếm lặp dòng hàng, các mẫu đồng xuất hiện có thể phản ánh lỗi dữ liệu thay vì hành vi thực.

Bài thuộc chương **Luật kết hợp**, tập trung vào mô hình hóa giao dịch, item và itemset. Người học sẽ đi từ bảng dữ liệu dòng hàng đến biểu diễn giỏ hàng, hiểu support và itemset phổ biến, thực hành chuyển đổi bằng Python, đồng thời xác định các quyết định tiền xử lý cần ghi lại trước khi khai thác luật.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Giải thích giao dịch, item, itemset và cơ sở dữ liệu giao dịch.
2. Chọn đơn vị giao dịch phù hợp với câu hỏi nghiệp vụ.
3. Phân biệt dữ liệu dòng hàng, danh sách item và ma trận giao dịch nhị phân.
4. Chuẩn hóa mã item, xử lý dòng trùng, số lượng, hàng hủy và hàng hoàn.
5. Tính support count và support của một itemset.
6. Giải thích itemset phổ biến và tính chất downward closure.
7. Phân biệt itemset với sequence và hiểu giới hạn của mô hình giỏ hàng không thứ tự.
8. Chuyển dữ liệu giao dịch thành biểu diễn phù hợp cho thuật toán khai thác luật.
9. Nhận diện ảnh hưởng của ngưỡng support, độ dài itemset và mật độ dữ liệu.
10. Thiết kế quy trình dữ liệu có thể tái lập, tránh leakage và bảo vệ thông tin khách hàng.

## 2. Luật kết hợp bắt đầu từ dữ liệu nào?

Luật kết hợp tìm các tập item thường xuất hiện cùng nhau trong một tập giao dịch. Ví dụ, trong cửa hàng tạp hóa, một số khách mua bánh mì cũng mua sữa; trong hệ thống thương mại điện tử, người xem một nhóm sản phẩm có thể thường thêm một sản phẩm bổ trợ vào cùng đơn hàng.

Một luật có dạng:

\[
A\Rightarrow B,
\]

trong đó \(A\) và \(B\) là các tập item không rỗng, rời nhau:

\[
A\cap B=\varnothing.
\]

Luật diễn đạt rằng các giao dịch chứa tất cả item trong \(A\) có xu hướng đồng thời chứa các item trong \(B\), theo các thước đo được tính từ dữ liệu. Luật kết hợp là mô tả quan hệ đồng xuất hiện; tự nó không chứng minh \(A\) gây ra \(B\).

### 2.1. Ví dụ nghiệp vụ

Một cửa hàng có thể đặt câu hỏi:

- Sản phẩm nào thường được mua cùng nhau?
- Nhóm mặt hàng nào thường xuất hiện trong cùng đơn?
- Một mặt hàng có thể gợi ý thêm mặt hàng nào tại thời điểm thanh toán?
- Những bộ sản phẩm nào thường được mua trong một lần?

Các câu hỏi này đều cần xác định rõ thế nào là “cùng nhau”. Nếu cùng đơn hàng là một giao dịch, itemset mô tả đồng xuất hiện trong đơn. Nếu cùng khách hàng trong một tháng là một giao dịch, itemset mô tả các sản phẩm khách đã mua trong cả tháng. Hai cách mô hình hóa có thể tạo ra các luật rất khác nhau.

### 2.2. Không phải bài toán dự đoán có nhãn

Khai phá luật kết hợp thường là học không giám sát. Không có cột nhãn đích bắt buộc như “mua sản phẩm X” để mô hình học trực tiếp. Thuật toán tìm các itemset phổ biến và sinh luật từ chúng theo tiêu chí đã chọn.

Nếu mục tiêu là dự đoán khách hàng sẽ mua gì tiếp theo, luật có thể là một nguồn tín hiệu hoặc baseline, nhưng cần thiết kế đánh giá dự đoán riêng theo thời gian.

## 3. Giao dịch (transaction) là gì?

**Transaction** là đơn vị quan sát chứa một tập các item được ghi nhận cùng nhau theo quy tắc nghiệp vụ. Trong bài toán giỏ hàng, transaction thường tương ứng với một đơn hàng hoặc một lần thanh toán.

Một giao dịch có thể được ký hiệu:

\[
T_i\subseteq I,
\]

trong đó \(I\) là tập tất cả item có thể xuất hiện trong dữ liệu.

Cơ sở dữ liệu giao dịch gồm:

\[
D=\{T_1,T_2,\ldots,T_N\},
\]

với \(N\) là số giao dịch.

Ví dụ:

| Transaction ID | Các item |
|---|---|
| T1 | bánh mì, sữa, bơ |
| T2 | bánh mì, sữa |
| T3 | bánh mì, tã, bia, trứng |
| T4 | sữa, tã, bia, nước ngọt |
| T5 | bánh mì, sữa, tã, bia |

Mỗi hàng ở bảng trên là một giao dịch; các item trong cùng hàng xuất hiện trong cùng đơn vị quan sát đã định nghĩa.

### 3.1. Chọn ranh giới giao dịch

Ranh giới transaction là quyết định mô hình hóa quan trọng nhất. Một số lựa chọn thường gặp:

| Đơn vị giao dịch | Một transaction biểu diễn | Câu hỏi phù hợp |
|---|---|---|
| Đơn hàng | Các item trong một đơn | Sản phẩm nào được mua cùng đơn? |
| Phiên truy cập | Các trang hoặc sản phẩm trong một session | Nội dung nào được xem trong cùng phiên? |
| Khách hàng trong tuần/tháng | Các item đã phát sinh trong cửa sổ thời gian | Hành vi mua theo kỳ của khách là gì? |
| Giỏ hàng tại thời điểm thanh toán | Các item có trong giỏ ở thời điểm đó | Nên gợi ý bổ sung gì trước khi trả tiền? |
| Lần sử dụng dịch vụ | Các tính năng được dùng trong cùng lần | Tính năng nào thường được dùng cùng nhau? |

Không có một đơn vị đúng cho mọi bài toán. Đơn hàng phù hợp với cross-sell trong một lần mua; cửa sổ khách hàng-tháng phù hợp với phân tích mức độ sử dụng theo kỳ. Không nên trộn các đơn vị này trong cùng một tập giao dịch mà không có lý do.

### 3.2. Khóa giao dịch và khóa thực thể

Dữ liệu thường có nhiều khóa:

- **transaction_id**: định danh đơn hoặc phiên;
- **customer_id**: định danh khách hàng;
- **item_id** hoặc **sku_id**: định danh mặt hàng;
- **line_id**: định danh dòng hàng;
- **event_time**: thời điểm sự kiện.

customer_id không tự động là transaction ID. Nếu một khách có 20 đơn, gom tất cả thành một transaction sẽ biến câu hỏi “mua cùng đơn” thành “đã từng mua trong toàn bộ lịch sử”. Cần chọn khóa nhóm theo câu hỏi phân tích.

### 3.3. Cửa sổ thời gian

Nếu dùng cửa sổ thời gian, phải ghi rõ:

- Cửa sổ theo ngày, tuần hay tháng;
- Mốc bắt đầu và kết thúc;
- Múi giờ;
- Cửa sổ trượt hay cố định;
- Cách xử lý sự kiện ở ranh giới;
- Có cho phép một khách tạo nhiều transaction trong cùng kỳ hay không.

Cửa sổ quá dài có thể gom các hành vi không thực sự liên quan vào một itemset. Cửa sổ quá ngắn có thể làm mất các quan hệ mua hàng theo chu kỳ.

## 4. Item là gì?

**Item** là đơn vị nguyên tử được ghi nhận trong transaction. Trong bán lẻ, item có thể là SKU, sản phẩm chuẩn hóa, ngành hàng hoặc một thuộc tính sản phẩm đã được rời rạc hóa.

Một tập item có thể ký hiệu:

\[
I=\{i_1,i_2,\ldots,i_M\},
\]

với \(M\) là số item phân biệt trong toàn bộ dữ liệu.

Mỗi item nên có một mã định danh ổn định và một định nghĩa rõ ràng. Tên hiển thị có thể thay đổi, nhưng mã định danh cần duy trì khả năng đối chiếu giữa các lần tải dữ liệu.

### 4.1. Chọn cấp độ item

Ví dụ một sản phẩm có thể có các cấp:

- SKU: sữa tươi 1 lít, nhãn A, ít đường;
- Product: sữa tươi nhãn A;
- Category: sữa;
- Department: thực phẩm.

Nếu dùng SKU, luật có thể rất cụ thể nhưng số item lớn và dữ liệu thưa. Nếu gộp lên category, support có thể tăng nhưng luật mất độ chi tiết.

Nên chọn cấp item theo hành động cần thực hiện. Gợi ý một SKU cụ thể cần item ở cấp SKU; bố trí ngành hàng trong cửa hàng có thể cần cấp category.

### 4.2. Mã item và tên hiển thị

Không nên dùng trực tiếp tên tự do làm định danh nếu có nhiều cách viết:

- “Sữa tươi 1L”;
- “Sữa tươi 1 lít”;
- “Sữa tuoi 1000ml”.

Nếu ba tên cùng đại diện một mặt hàng, cần ánh xạ về một item ID chuẩn. Nếu chúng là các biến thể khác nhau có ý nghĩa kinh doanh, không gộp chúng chỉ vì tên gần nhau.

Một bảng danh mục item có thể gồm:

| Trường | Ý nghĩa |
|---|---|
| item_id | Mã item chuẩn, duy nhất |
| item_name | Tên hiển thị |
| category_id | Ngành hàng |
| brand_id | Thương hiệu |
| unit | Đơn vị đo |
| valid_from / valid_to | Khoảng thời gian mã có hiệu lực |
| is_active | Trạng thái kinh doanh |

Bảng danh mục giúp quản lý thay đổi tên, SKU ngừng bán, gộp mã và phân tích theo cấp sản phẩm.

### 4.3. Item có thể là sự kiện hoặc thuộc tính

Trong web usage mining, item có thể là trang đã xem, chức năng đã sử dụng hoặc loại sự kiện. Trong phân tích hồ sơ, item có thể là một thuộc tính đã được rời rạc hóa, chẳng hạn “tuổi_25_34” hoặc “chi_tiêu_cao”.

Tuy nhiên, nếu biến liên tục được chuyển thành item, cần ghi rõ ngưỡng và quy tắc phân nhóm. Rời rạc hóa tùy tiện có thể tạo ra luật khó diễn giải hoặc không ổn định.

## 5. Itemset là gì?

**Itemset** là một tập hợp gồm một hoặc nhiều item, không xét thứ tự và không chứa phần tử lặp.

Ví dụ:

\[
\{\text{bánh mì},\text{sữa}\}
\]

là itemset có hai item, thường gọi là 2-itemset.

Ký hiệu:

- 1-itemset: tập gồm một item;
- 2-itemset: tập gồm hai item;
- k-itemset: tập gồm \(k\) item.

Một transaction chứa itemset \(X\) nếu mọi item của \(X\) đều có mặt trong transaction:

\[
X\subseteq T_i.
\]

Ví dụ transaction gồm bánh mì, sữa và bơ chứa các itemset đơn, các cặp và itemset ba phần tử tương ứng.

### 5.1. Itemset là tập, không phải danh sách có thứ tự

Hai biểu diễn:

\[
\{\text{bánh mì},\text{sữa}\}
\quad\text{và}\quad
\{\text{sữa},\text{bánh mì}\}
\]

là cùng một itemset. Thứ tự xuất hiện trong file hoặc thứ tự nhập hàng không làm thay đổi membership.

Nếu thứ tự mua hàng quan trọng, chẳng hạn khách mua A trước rồi mới mua B, bài toán chuyển sang khai phá mẫu tuần tự (sequential pattern mining). Luật kết hợp dạng giỏ hàng không giữ thứ tự đó.

### 5.2. Một transaction có item trùng không?

Về mặt itemset nhị phân, một item chỉ cần được ghi nhận là có hoặc không có trong transaction. Nếu khách mua ba hộp cùng SKU, transaction vẫn chứa item đó một lần:

\[
T_i=\{\text{sữa}\},
\]

không phải một multiset có ba phần tử sữa.

Nếu số lượng quan trọng, lưu quantity ở bảng dòng hàng riêng hoặc tạo đặc trưng rời rạc có chủ đích, chẳng hạn một item biểu thị “số lượng sữa từ ba trở lên”. Không để số dòng lặp vô tình làm support của item tăng sai.

### 5.3. Itemset rỗng và transaction rỗng

Itemset rỗng không hữu ích cho việc sinh luật kết hợp thông thường. Transaction rỗng có thể phát sinh khi đơn hàng không còn dòng hợp lệ sau lọc hàng hủy hoặc hoàn. Cần xác định có giữ transaction rỗng trong mẫu số support hay không.

Thông thường, tập giao dịch phân tích nên gồm các giao dịch hợp lệ theo định nghĩa nghiệp vụ và có ít nhất một item. Nếu loại transaction rỗng, cần ghi quy tắc lọc và số lượng đã loại.

## 6. Cơ sở dữ liệu giao dịch và các dạng biểu diễn

Dữ liệu nguồn thường không có sẵn dưới dạng danh sách itemset. Nó thường ở dạng dòng hàng (long format), mỗi dòng mô tả một item trong một transaction.

Ví dụ:

| transaction_id | item_id | quantity |
|---|---|---:|
| T1 | bread | 1 |
| T1 | milk | 2 |
| T1 | butter | 1 |
| T2 | bread | 1 |
| T2 | milk | 1 |
| T3 | bread | 1 |
| T3 | diapers | 1 |
| T3 | beer | 2 |

Từ bảng dòng hàng, ta có thể chuyển sang danh sách giao dịch hoặc ma trận nhị phân.

### 6.1. Dạng long format

Mỗi dòng là một cặp transaction-item, có thể kèm quantity, price, timestamp và metadata.

Ưu điểm:

- Dễ lưu trong cơ sở dữ liệu quan hệ;
- Dễ join với danh mục item và thông tin đơn hàng;
- Dễ lọc theo thời gian, trạng thái và cửa hàng;
- Không cần tạo hàng nghìn cột item.

Đây thường là dạng nguồn phù hợp để làm sạch và kiểm tra dữ liệu.

### 6.2. Dạng danh sách giao dịch

Mỗi transaction được biểu diễn bằng một danh sách hoặc tập item:

§§§python
transactions = [
    ["bread", "milk", "butter"],
    ["bread", "milk"],
    ["bread", "diapers", "beer", "eggs"],
    ["milk", "diapers", "beer", "coke"],
    ["bread", "milk", "diapers", "beer"],
]
§§§

Dạng này gần với định nghĩa toán học, dễ hiểu và thuận tiện cho các thư viện khai phá itemset.

### 6.3. Dạng ma trận giao dịch nhị phân

Một ma trận giao dịch có hàng là transaction và cột là item:

\[
X_{ij}=
\begin{cases}
1,& \text{transaction }i\text{ chứa item }j,\\
0,& \text{ngược lại}.
\end{cases}
\]

Ví dụ:

| Transaction | bread | milk | butter | diapers | beer | eggs | coke |
|---|---:|---:|---:|---:|---:|---:|---:|
| T1 | 1 | 1 | 1 | 0 | 0 | 0 | 0 |
| T2 | 1 | 1 | 0 | 0 | 0 | 0 | 0 |
| T3 | 1 | 0 | 0 | 1 | 1 | 1 | 0 |
| T4 | 0 | 1 | 0 | 1 | 1 | 0 | 1 |
| T5 | 1 | 1 | 0 | 1 | 1 | 0 | 0 |

Ma trận này cho phép tính support bằng phép AND trên các cột item rồi đếm số hàng có giá trị đúng.

### 6.4. Ma trận thường rất thưa

Trong hệ thống có hàng chục nghìn hoặc hàng triệu item tiềm năng, mỗi transaction chỉ chứa một số nhỏ item. Phần lớn ô của ma trận bằng 0.

Dùng ma trận dense có thể tốn bộ nhớ rất lớn. Nên cân nhắc sparse matrix hoặc biểu diễn danh sách giao dịch nếu thuật toán và thư viện hỗ trợ. Cần kiểm tra kiểu dữ liệu và cách thư viện xử lý sparse để tránh vô tình chuyển toàn bộ ma trận thành dense.

## 7. Từ bảng dòng hàng sang transaction

Một quy trình biến đổi phổ biến gồm:

1. Chọn nguồn đơn hàng và dòng hàng;
2. Lọc giao dịch hợp lệ;
3. Chuẩn hóa transaction ID và item ID;
4. Xử lý quantity và dòng trùng;
5. Gom các item theo transaction ID;
6. Chuyển thành danh sách item hoặc ma trận nhị phân;
7. Kiểm tra số transaction, số item và các trường hợp bất thường.

### 7.1. Lọc trạng thái đơn hàng

Cần thống nhất có đưa các trạng thái sau vào dữ liệu hay không:

- Đã thanh toán;
- Đã hoàn tất;
- Đang xử lý;
- Đã hủy;
- Hoàn một phần;
- Hoàn toàn bộ;
- Đơn thử nghiệm hoặc nội bộ.

Nếu mục tiêu là các sản phẩm thực sự được mua cùng nhau, chỉ lấy đơn hợp lệ theo trạng thái nghiệp vụ đã chọn. Đơn hủy toàn bộ thường không đại diện cho hành vi mua hoàn tất. Với hoàn một phần, cần quyết định dùng trạng thái cuối cùng hay sự kiện tại thời điểm thanh toán.

### 7.2. Dòng hàng trùng

Một đơn có thể có nhiều dòng cho cùng item do tách lô, khác kho hoặc hệ thống nguồn ghi nhiều lần. Trước khi tạo itemset, cần xác định:

- Trùng thật do lỗi dữ liệu;
- Nhiều dòng hợp lệ cùng SKU;
- Khác biến thể nhưng bị ánh xạ nhầm mã;
- Dòng điều chỉnh hoặc đổi trả.

Với biểu diễn binary, sau khi xác minh các dòng hợp lệ, có thể khử trùng cặp transaction-item. Không xóa dòng trước khi kiểm tra quantity và nghiệp vụ.

### 7.3. Quantity và giá trị

Luật kết hợp cơ bản thường dùng sự hiện diện của item, không dùng trực tiếp quantity. Nếu một đơn có quantity 5, item vẫn có mặt một lần trong transaction.

Nếu muốn tìm quan hệ theo lượng mua, có thể tạo item rời rạc theo mức số lượng hoặc dùng các phương pháp khai phá định lượng phù hợp. Cần tránh biến số lượng thành số lần lặp item mà không có quy tắc rõ ràng, vì điều đó làm sai định nghĩa support nhị phân.

### 7.4. Hàng khuyến mại, combo và bundle

Một combo có thể được ghi thành một SKU bundle hoặc thành các SKU thành phần. Nếu chỉ dùng mã bundle, ta có thể bỏ qua thành phần sản phẩm. Nếu bung bundle thành item thành phần, cần tránh đếm thêm chính mã bundle như một item riêng khi điều đó làm luật trở nên hiển nhiên.

Quy tắc xử lý bundle phải nhất quán với câu hỏi: phân tích sản phẩm khách thực sự nhận hay mã hàng được bán trên hóa đơn?
## 8. Support count và support của itemset

Support đo tỷ lệ giao dịch chứa một itemset.

Với itemset \(X\), **support count** là số giao dịch chứa toàn bộ item trong \(X\):

\[
\sigma(X)
=
|\{T_i\in D:X\subseteq T_i\}|.
\]

Support tương đối:

\[
support(X)
=
\frac{\sigma(X)}{N},
\]

trong đó \(N\) là tổng số transaction hợp lệ.

### 8.1. Ví dụ tính support

Dùng năm transaction:

- T1 = {bread, milk, butter}
- T2 = {bread, milk}
- T3 = {bread, diapers, beer, eggs}
- T4 = {milk, diapers, beer, coke}
- T5 = {bread, milk, diapers, beer}

Itemset {bread, milk} xuất hiện trong T1, T2 và T5:

\[
\sigma(\{bread,milk\})=3,
\]

\[
support(\{bread,milk\})=\frac35=0.6.
\]

Itemset {diapers, beer} xuất hiện trong T3, T4 và T5:

\[
support(\{diapers,beer\})=\frac35=0.6.
\]

Itemset {bread, butter} chỉ xuất hiện trong T1:

\[
support(\{bread,butter\})=\frac15=0.2.
\]

### 8.2. Support tuyệt đối và tương đối

Support count là số giao dịch, còn support tương đối là tỷ lệ. Khi so sánh hai tập dữ liệu có kích thước khác nhau, support tương đối thường dễ đối chiếu hơn.

Tuy nhiên, một support tương đối nhỏ trong tập dữ liệu rất lớn vẫn có thể tương ứng với nhiều giao dịch. Vì vậy, nên báo cáo cả support count và support tương đối khi diễn giải kết quả.

### 8.3. Ngưỡng minimum support

Một itemset được gọi là **frequent itemset** nếu support của nó lớn hơn hoặc bằng ngưỡng minimum support đã chọn:

\[
support(X)\ge min\_support.
\]

Nếu \(N=100{,}000\) và minimum support bằng 0.01, itemset cần xuất hiện trong ít nhất 1.000 transaction.

Ngưỡng thấp tạo nhiều itemset, tăng chi phí tính toán và nguy cơ phát hiện mẫu hiếm khó ổn định. Ngưỡng cao có thể bỏ qua các nhóm nhỏ nhưng quan trọng. Cần chọn theo quy mô dữ liệu, mục tiêu và chi phí xử lý.

## 9. Tính chất downward closure

Một tính chất quan trọng của support là tính phản đơn điệu theo quan hệ bao hàm:

Nếu \(X\subseteq Y\), thì:

\[
support(X)\ge support(Y).
\]

Nói cách khác, itemset càng nhiều item thì số giao dịch chứa toàn bộ item đó không thể lớn hơn số giao dịch chứa một tập con của nó.

### 9.1. Hệ quả đối với frequent itemset

Nếu một itemset không đạt minimum support, mọi itemset mở rộng của nó cũng không thể đạt ngưỡng.

Ví dụ, nếu {bread, butter} có support 0.01 nhưng minimum support là 0.05, thì {bread, butter, milk} chắc chắn không thể có support từ 0.05 trở lên.

Tính chất này cho phép thuật toán Apriori cắt tỉa nhiều ứng viên mà không cần đếm support cho tất cả tập hợp.

### 9.2. Apriori ở mức khái niệm

Apriori khai thác frequent itemset theo từng kích thước:

1. Tìm frequent 1-itemset;
2. Ghép các frequent itemset cùng kích thước để tạo ứng viên lớn hơn;
3. Loại ứng viên nếu có tập con không frequent;
4. Đếm support các ứng viên còn lại;
5. Lặp cho đến khi không còn frequent itemset mới.

Bài này tập trung vào mô hình hóa transaction và itemset. Chi tiết thuật toán Apriori, FP-Growth và tối ưu khai phá sẽ được xem như các bước tiếp theo của chủ đề luật kết hợp.

## 10. Từ itemset đến luật kết hợp

Sau khi tìm được frequent itemset, có thể tạo luật bằng cách chia itemset thành hai phần rời nhau. Với \(L\) là frequent itemset và \(A\subset L\), đặt:

\[
B=L\setminus A.
\]

Khi đó có luật:

\[
A\Rightarrow B.
\]

Ví dụ từ itemset {bread, milk}, có thể tạo hai hướng:

- {bread} => {milk};
- {milk} => {bread}.

Hai luật dùng cùng support của itemset kết hợp, nhưng confidence có thể khác nhau vì support của antecedent khác nhau.

### 10.1. Confidence

Confidence của luật \(A\Rightarrow B\):

\[
confidence(A\Rightarrow B)
=
\frac{support(A\cup B)}{support(A)}.
\]

Nó ước lượng tỷ lệ transaction chứa \(A\) cũng chứa \(B\), tương ứng với xác suất có điều kiện thực nghiệm:

\[
P(B\mid A).
\]

Confidence cao không tự chứng minh quan hệ mạnh hơn mức nền, vì \(B\) có thể vốn rất phổ biến.

### 10.2. Lift

Lift so sánh confidence với support nền của consequent:

\[
lift(A\Rightarrow B)
=
\frac{confidence(A\Rightarrow B)}{support(B)}.
\]

- Lift lớn hơn 1: \(A\) và \(B\) đồng xuất hiện nhiều hơn mức kỳ vọng nếu độc lập theo support biên;
- Lift bằng 1: mức đồng xuất hiện phù hợp với độc lập theo thước đo này;
- Lift nhỏ hơn 1: đồng xuất hiện ít hơn mức kỳ vọng độc lập.

Lift không chứng minh quan hệ nhân quả và có thể rất lớn với item hiếm. Nên xem cùng support count, confidence và quy mô mẫu.

### 10.3. Leverage và conviction

Leverage đo chênh lệch giữa support quan sát và support kỳ vọng nếu \(A,B\) độc lập:

\[
leverage(A\Rightarrow B)
=
support(A\cup B)-support(A)support(B).
\]

Conviction so sánh tần suất \(A\) xuất hiện mà không có \(B\) với mức kỳ vọng theo độc lập:

\[
conviction(A\Rightarrow B)
=
\frac{1-support(B)}
{1-confidence(A\Rightarrow B)}.
\]

Khi confidence bằng 1, conviction có thể được xem là vô hạn theo quy ước. Các metric bổ sung giúp xem quan hệ từ nhiều góc độ, nhưng không thay thế đánh giá nghiệp vụ.

## 11. Tính luật trên ví dụ giao dịch

Với năm giao dịch đã nêu:

| Itemset | Support count | Support |
|---|---:|---:|
| {bread} | 4 | 0.8 |
| {milk} | 4 | 0.8 |
| {butter} | 1 | 0.2 |
| {diapers} | 3 | 0.6 |
| {beer} | 3 | 0.6 |
| {bread, milk} | 3 | 0.6 |
| {diapers, beer} | 3 | 0.6 |
| {bread, butter} | 1 | 0.2 |

Xét luật:

\[
\{bread\}\Rightarrow\{butter\}.
\]

Ta có:

\[
support(\{bread,butter\})=0.2,
\]

\[
confidence=\frac{0.2}{0.8}=0.25,
\]

\[
lift=\frac{0.25}{0.2}=1.25.
\]

Chiều ngược lại:

\[
\{butter\}\Rightarrow\{bread\}
\]

có cùng support 0.2 nhưng confidence:

\[
confidence=\frac{0.2}{0.2}=1.
\]

Lift vẫn là 1.25. Điều này cho thấy luật có hướng: mọi giao dịch có butter đều có bread trong mẫu nhỏ này, nhưng chỉ 25% giao dịch có bread có butter. Mẫu chỉ có năm giao dịch nên không thể suy rộng kết luận này; ví dụ nhằm minh họa phép tính.

## 12. Những quyết định tiền xử lý ảnh hưởng đến itemset

### 12.1. Chuẩn hóa item ID

Cần thống nhất:

- Kiểu dữ liệu của ID;
- Khoảng trắng đầu/cuối;
- Chữ hoa/chữ thường nếu ID không phân biệt;
- Mã cũ và mã thay thế;
- Item đã ngừng bán;
- Biến thể và quy cách đóng gói.

Không dùng phép chuẩn hóa tên làm gộp hai sản phẩm khác nhau. Bảng ánh xạ mã cần có quy tắc, người chịu trách nhiệm và thời điểm hiệu lực.

### 12.2. Đơn hàng nhiều trạng thái

Một giao dịch có thể thay đổi theo thời gian: tạo đơn, thanh toán, giao hàng, hủy hoặc hoàn. Cần chọn snapshot hoặc trạng thái cuối cùng theo mục tiêu. Nếu lấy mọi sự kiện trạng thái làm dòng hàng, một sản phẩm có thể bị đếm nhiều lần.

### 12.3. Giao dịch lặp theo khách hàng

Một khách có thể mua cùng item ở nhiều đơn. Điều đó là hợp lệ nếu transaction là đơn hàng. Không khử trùng theo customer-item trên toàn bộ lịch sử trừ khi câu hỏi thật sự là “khách đã từng mua item này trong kỳ”.

### 12.4. Item rất hiếm và item quá phổ biến

Item xuất hiện một vài lần có thể tạo luật có confidence cao nhưng rất ít bằng chứng. Item xuất hiện gần như mọi giao dịch có thể làm nhiều luật có lift thấp.

Nên thống kê tần suất item trước khi khai thác, xác định ngưỡng support có ý nghĩa và giữ số giao dịch hỗ trợ mỗi luật để người đọc đánh giá độ tin cậy thực nghiệm.

### 12.5. Transaction quá lớn

Một transaction chứa hàng trăm item có thể tạo rất nhiều tổ hợp. Cần kiểm tra các transaction bất thường như đơn nhập kho, đơn bán sỉ, đơn combo hoặc dữ liệu gộp nhiều kỳ. Không loại chỉ vì kích thước lớn; xác minh xem chúng có thuộc quần thể phân tích không.

## 13. Dữ liệu thưa, quy mô và chi phí

Nếu có \(N\) transaction và \(M\) item, ma trận nhị phân đầy đủ có \(N\times M\) ô. Khi mỗi transaction chỉ chứa một số ít item, phần lớn ô bằng 0.

Với dữ liệu lớn, nên:

- Lưu bảng dòng hàng ở dạng long;
- Dùng item ID dạng số hoặc mã chuẩn ngắn;
- Tạo biểu diễn sparse khi thuật toán hỗ trợ;
- Lọc item quá hiếm theo tiêu chí đã ghi;
- Theo dõi số ứng viên và bộ nhớ;
- Giới hạn độ dài itemset nếu mục tiêu nghiệp vụ cho phép;
- Tách theo thời gian hoặc phân khúc khi có câu hỏi rõ ràng.

Lọc item hiếm làm thay đổi mẫu số hoặc tập item có thể khai thác. Cần ghi rõ transaction có bị loại theo đó hay chỉ item bị loại khỏi tập itemset.
