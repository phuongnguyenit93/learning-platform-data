# Thống kê dữ liệu, ước lượng số lượng và lựa chọn theo chi phí

Một câu truy vấn khai báo mô tả dữ liệu cần lấy và điều kiện cần thỏa. Người viết truy vấn thường không chỉ định phải đọc bảng nào trước, dùng index nào hay nối hai bảng theo thuật toán nào. Query optimizer nhận đặc tả logic, dùng metadata và thống kê dữ liệu để ước lượng số dòng trung gian, so sánh các phương án thực thi rồi chọn execution plan có chi phí ước tính phù hợp.

Ba khái niệm nối liền quá trình đó:

- **Statistics:** thông tin tóm tắt về kích thước và phân bố dữ liệu.
- **Cardinality estimation:** ước lượng số dòng đi qua một toán tử hoặc xuất hiện ở kết quả trung gian.
- **Cost-based optimization:** dùng cardinality cùng mô hình chi phí để so sánh các execution plan.

Ước lượng không cần chính xác tuyệt đối trong mọi trường hợp, nhưng phải đủ tốt để xếp hạng các phương án. Một sai số nhỏ ở bước đầu có thể lan qua nhiều phép join, khiến optimizer chọn sai thứ tự join, sai thuật toán hoặc cấp phát bộ nhớ không phù hợp. Vì vậy, hiểu statistics và cardinality là nền tảng để đọc execution plan và chẩn đoán hiệu năng truy vấn.

## 1. Vì sao optimizer cần thống kê?

Giả sử truy vấn:

~~~sql
SELECT c.customer_name, o.total
FROM customers c
JOIN orders o ON o.customer_id = c.id
WHERE o.status = 'PAID'
  AND c.region = 'VN';
~~~

Có nhiều cách thực hiện:

1. Quét orders, lọc status, rồi nối với customers.
2. Quét customers, lọc region, rồi tìm orders theo customer_id.
3. Dùng index trên status, customer_id hoặc region.
4. Hash join, nested-loop join hoặc merge join tùy dữ liệu và thứ tự đầu vào.

Chỉ nhìn SQL không thể biết phương án nào rẻ hơn. Optimizer cần biết hoặc ước lượng:

- Bảng có bao nhiêu dòng và chiếm bao nhiêu page.
- `status = 'PAID'` thường chọn bao nhiêu phần trăm dòng.
- `region = 'VN'` chọn bao nhiêu khách hàng.
- Một customer có trung bình bao nhiêu order.
- Giá trị khóa có phân bố đều hay tập trung ở một số giá trị.
- Có bao nhiêu giá trị khác nhau trong cột join.
- Index có độ chọn lọc đủ cao để tránh đọc phần lớn bảng hay không.
- Các dòng trung gian có vừa bộ nhớ hay phải spill ra đĩa.

Statistics cung cấp các tín hiệu đó. Chúng là bản tóm tắt, không phải bản sao đầy đủ của dữ liệu và cũng không đảm bảo mô tả mọi tương quan.

## 2. Cardinality là gì?

Cardinality của một quan hệ hoặc kết quả trung gian là số dòng trong đó. Trong tối ưu truy vấn, optimizer ước lượng cardinality tại mỗi node của execution plan.

Ví dụ:

~~~text
Table Scan orders                 10,000,000 rows
Filter status = 'PAID'                500,000 rows
Join customers                         500,000 rows
Project customer_name, total           500,000 rows
~~~

Các con số trên là minh họa. Filter giảm từ 10 triệu xuống 500 nghìn dòng; optimizer gọi tỷ lệ giảm đó là selectivity của predicate.

Nếu relation R có N dòng và predicate P có selectivity s:

\[
\widehat{| \sigma_P(R) |} = N \times s
\]

Trong đó dấu mũ biểu thị giá trị ước lượng. Nếu ước lượng s = 0,05 trên bảng 10 triệu dòng, kết quả dự kiến là:

\[
10.000.000 \times 0,05 = 500.000
\]

Cardinality ảnh hưởng trực tiếp tới lựa chọn plan. Một phép join được ước lượng chỉ có vài chục dòng có thể dùng nested loop; nếu thực tế tạo ra hàng triệu dòng, cùng plan đó có thể trở nên rất đắt.

## 3. Selectivity và cardinality khác nhau thế nào?

**Selectivity** là tỷ lệ dòng thỏa điều kiện. **Cardinality** là số dòng ước lượng còn lại.

| Đại lượng | Ví dụ | Đơn vị |
|---|---|---|
| Table cardinality | Bảng orders có 10 triệu dòng | Dòng |
| Predicate selectivity | 5% order có status PAID | Tỷ lệ 0 đến 1 |
| Filter cardinality | 500 nghìn order PAID | Dòng |

Trong một số tài liệu và hệ quản trị, thuật ngữ selectivity có thể được dùng theo quy ước khác, chẳng hạn tỷ lệ phân biệt hoặc độ chọn lọc của index. Khi đọc tài liệu cụ thể, cần kiểm tra định nghĩa. Trong bài này, selectivity của predicate được dùng theo nghĩa tỷ lệ dòng thỏa điều kiện.

Một predicate có selectivity nhỏ thường lọc mạnh. Ví dụ `status = 'CANCELLED'` chỉ chọn 0,2% dòng có thể có selectivity 0,002. Predicate `created_at >= ...` chọn 70% dòng có selectivity 0,7 và ít chọn lọc hơn.

Selectivity thấp không tự động có nghĩa index tốt hơn. Index scan có thể cần nhiều random I/O nếu số dòng được chọn lớn hoặc các dòng nằm rải rác trên nhiều page. Optimizer phải so sánh chi phí toàn bộ.

## 4. Những loại statistics thường gặp

Hệ quản trị cơ sở dữ liệu có thể lưu nhiều dạng thống kê:

| Statistic | Mô tả | Dùng để ước lượng |
|---|---|---|
| Row count | Số dòng của bảng hoặc partition | Cardinality gốc |
| Page/block count | Số page dữ liệu hoặc page index | Chi phí đọc |
| Average row width | Độ rộng dòng trung bình | Số byte, bộ nhớ, I/O |
| NDV / distinct count | Số giá trị khác nhau | Selectivity equality và join |
| Null fraction | Tỷ lệ giá trị NULL | Filter IS NULL/IS NOT NULL |
| Histogram | Phân bố giá trị theo bucket | Range predicate, skew |
| MCV / frequent values | Các giá trị xuất hiện nhiều nhất | Equality trên giá trị phổ biến |
| Physical correlation | Mức tương quan giữa thứ tự giá trị khóa và thứ tự dòng vật lý | Ước lượng locality/I/O của index scan ở một số engine |
| Index statistics | Độ sâu, leaf pages, phân bố key | Chi phí truy cập index |

Không phải DBMS nào cũng lưu tất cả các trường trên hoặc dùng cùng thuật toán. Tên, phạm vi và cách cập nhật statistics phụ thuộc hệ quản trị, phiên bản và loại storage.

## 5. Row count, page count và average row width

Row count cho biết kích thước logic của bảng. Page count cho biết dữ liệu chiếm bao nhiêu đơn vị I/O của storage engine. Hai bảng có cùng số dòng nhưng row width khác nhau có thể có chi phí quét khác nhau.

Ví dụ:

| Bảng | Số dòng | Độ rộng trung bình | Dữ liệu thô ước tính |
|---|---:|---:|---:|
| event_ids | 20 triệu | 24 byte | khoảng 480 MB |
| event_payloads | 20 triệu | 900 byte | khoảng 18 GB |

Đây là phép nhân đơn giản, chưa tính overhead của tuple/page, alignment, index, compression và storage format. Tuy vậy, nó cho thấy row count một mình không đủ để ước lượng I/O và memory.

Page count thường hữu ích hơn số byte thô khi mô hình chi phí dựa trên page read. Optimizer có thể ước lượng sequential scan bằng số page cần đọc, rồi bổ sung CPU cost để kiểm tra predicate và tạo tuple kết quả.

## 6. NDV và ước lượng equality predicate

NDV (Number of Distinct Values) là số giá trị khác nhau của một cột. Nếu cột `status` có 5 giá trị khác nhau và phân bố đều, equality predicate trên một giá trị có thể được ước lượng:

\[
s \approx \frac{1}{NDV} = \frac{1}{5} = 0,2
\]

Với 10 triệu dòng, cardinality dự kiến là 2 triệu dòng.

Đây chỉ là giả định phân bố đều. Nếu 80% order có status PAID và 20% còn lại chia cho bốn trạng thái, ước lượng 20% sẽ sai đáng kể đối với PAID.

NDV cũng cần phân biệt số giá trị khác nhau với số dòng không NULL. Nếu cột có NULL, một số hệ thống tính NDV không bao gồm NULL và lưu null fraction riêng. Công thức equality phải dựa trên số dòng có thể so sánh, cùng quy ước cụ thể của DBMS.

## 7. Null fraction

Null fraction là tỷ lệ dòng có giá trị NULL ở một cột. Nếu bảng có 1 triệu dòng và 10% `shipped_at` là NULL:

\[
\widehat{|\text{shipped\_at IS NULL}|}
= 1.000.000 \times 0,10 = 100.000
\]

Với `IS NOT NULL`, ước lượng đơn giản là 900.000 dòng.

NULL không giống một giá trị bình thường. Trong SQL, so sánh `column = NULL` tạo UNKNOWN chứ không phải TRUE; phải dùng `IS NULL`. Khi ước lượng predicate kết hợp, optimizer cũng cần xét null fraction để tránh coi NULL như một giá trị equality thông thường.

## 8. Histogram mô tả phân bố dữ liệu

Histogram chia miền giá trị thành các bucket để tóm tắt số lượng hoặc tần suất dữ liệu. Nó giúp ước lượng range predicate như:

~~~sql
WHERE created_at >= DATE '2026-01-01'
  AND created_at < DATE '2026-02-01'
~~~

Nếu chỉ biết min, max và NDV, optimizer khó biết tháng 1 có nhiều hay ít dữ liệu. Histogram cung cấp thêm thông tin về phân bố.

Có hai ý tưởng thường gặp:

- **Equi-width:** chia miền giá trị thành các khoảng có độ rộng gần bằng nhau.
- **Equi-depth/equi-height:** chia bucket sao cho mỗi bucket chứa số dòng gần tương đương.

Một số engine dùng histogram theo giá trị, histogram theo tần suất, bucket boundaries hoặc các biến thể riêng. Không nên giả định mọi histogram đều có cùng semantics.

Ví dụ một histogram theo range:

| Bucket | Miền ngày | Tỷ lệ dòng |
|---|---|---:|
| 1 | Tháng 1 đến tháng 3 | 10% |
| 2 | Tháng 4 đến tháng 6 | 15% |
| 3 | Tháng 7 đến tháng 9 | 25% |
| 4 | Tháng 10 đến tháng 12 | 50% |

Nếu predicate chọn tháng 12, histogram giúp optimizer nhận ra lượng dữ liệu có thể lớn hơn nhiều so với tháng 2. Một giả định phân bố đều theo thời gian sẽ bỏ lỡ hiện tượng mùa vụ này.

## 9. Most Common Values (MCV) và skew

MCV là danh sách một số giá trị xuất hiện thường xuyên nhất cùng tần suất của chúng. MCV đặc biệt hữu ích khi phân bố lệch (skew).

Ví dụ cột `status`:

| Giá trị | Tỷ lệ |
|---|---:|
| PAID | 72% |
| PENDING | 18% |
| CANCELLED | 8% |
| REFUNDED | 2% |

Nếu optimizer chỉ dùng NDV = 4 và giả định đều, mỗi trạng thái được ước lượng 25%. Khi truy vấn `status = 'PAID'`, ước lượng 25% thấp hơn thực tế gần ba lần.

MCV cho phép dùng tần suất thực nghiệm của PAID thay vì 1/NDV. Với giá trị không nằm trong MCV, optimizer có thể dùng phần tần suất còn lại và NDV còn lại để ước lượng.

Skew xuất hiện thường xuyên trong dữ liệu thực:

- Một tenant lớn hơn nhiều tenant khác.
- Một sản phẩm bán chạy vượt trội.
- Một trạng thái chiếm phần lớn đơn hàng.
- Một ngày có traffic cao do chiến dịch.
- Một khóa mặc định hoặc giá trị sentinel xuất hiện ở nhiều dòng.

Nếu một giá trị rất phổ biến, index trên cột đó có thể không có lợi cho predicate equality tương ứng. Một giá trị hiếm trên cùng cột lại có thể dùng index rất hiệu quả.

## 10. Correlation giữa các cột

Optimizer thường cần ước lượng predicate kết hợp. Một giả định đơn giản là các predicate độc lập:

\[
sel(P \land Q) \approx sel(P) \times sel(Q)
\]

Ví dụ:

- 20% khách hàng ở Việt Nam.
- 10% khách hàng thuộc nhóm VIP.

Nếu hai thuộc tính độc lập, tỷ lệ vừa ở Việt Nam vừa là VIP được ước lượng 2%.

Nhưng nếu chương trình VIP chỉ áp dụng cho khách hàng Việt Nam, tỷ lệ giao có thể lớn hơn 2%. Nếu VIP chủ yếu ở quốc gia khác, tỷ lệ có thể nhỏ hơn.

Đây là correlation giữa các cột (multivariate correlation). Nó khác với physical correlation trong một số catalog: physical correlation mô tả thứ tự giá trị của một cột có gần với thứ tự dòng trên storage hay không, từ đó ảnh hưởng locality khi đọc heap qua index. Statistics riêng cho từng cột không đủ mô tả mọi quan hệ kết hợp. Một số DBMS hỗ trợ extended statistics, multivariate MCV, distinct-count hoặc dependency statistics để ghi nhận một phần quan hệ giữa nhiều cột.

Ví dụ:

~~~sql
WHERE country = 'VN'
  AND currency = 'VND'
~~~

Hai điều kiện có quan hệ gần như phụ thuộc: currency thường được xác định bởi country trong miền dữ liệu này. Nhân hai selectivity độc lập có thể đánh giá quá thấp số dòng thỏa cả hai.

## 11. Công thức ước lượng filter

Với bảng R có N dòng:

### Equality

Nếu giá trị không NULL, phân bố đều và không có skew:

\[
sel(A = v) \approx \frac{1-nullFrac(A)}{NDV(A)}
\]

Đây là xấp xỉ cơ bản. Nếu có MCV cho v, dùng tần suất của v thường tốt hơn.

### Range

Với điều kiện `A < x` hoặc một khoảng `[a,b)`, optimizer cần phân bố theo miền giá trị. Nếu chỉ có min/max, có thể giả định uniform trong khoảng; histogram giúp thay thế giả định đơn giản bằng ước lượng theo bucket.

### IS NULL

\[
sel(A\ IS\ NULL) \approx nullFrac(A)
\]

### AND

Nếu độc lập:

\[
sel(P \land Q) \approx sel(P)sel(Q)
\]

### OR

Nếu độc lập:

\[
sel(P \lor Q)
\approx sel(P)+sel(Q)-sel(P)sel(Q)
\]

Các công thức trên là mô hình gần đúng. Optimizer thực tế có thể dùng MCV, histogram, constraint, extended statistics, biểu thức đặc biệt và các hiệu chỉnh riêng. Không nên tự dùng công thức independence khi đã biết hai cột có correlation mạnh.

## 12. Ước lượng cardinality của equality join

Xét:

~~~sql
SELECT *
FROM orders o
JOIN customers c ON o.customer_id = c.id;
~~~

Một công thức ước lượng thường dùng cho equality join là:

\[
\widehat{|R \bowtie S|}
\approx
\frac{|R| \times |S|}
{\max(NDV_R(A), NDV_S(B))}
\]

Trong đó A và B là hai cột join tương ứng. Công thức giả định phân bố tương đối đều, miền giá trị có giao nhau phù hợp và bỏ qua các hiệu chỉnh về NULL, skew, uniqueness hoặc constraint.

Ví dụ:

- orders có 10 triệu dòng.
- customers có 1 triệu dòng.
- NDV của orders.customer_id là 800 nghìn.
- NDV của customers.id là 1 triệu.

Ước lượng đơn giản:

\[
\frac{10.000.000 \times 1.000.000}{1.000.000}
= 10.000.000
\]

Kết quả gần bằng số order vì mỗi order thường tham chiếu một customer. Nếu `customers.id` là primary key và mọi customer_id đều có tham chiếu hợp lệ, số dòng join bằng số order có customer_id không NULL. Khi có foreign key, uniqueness và null constraints, optimizer có thể dùng các ràng buộc này để cải thiện ước lượng.

Nếu hai miền khóa chỉ giao nhau một phần, hoặc khóa bị skew, công thức trên có thể sai đáng kể. Một số optimizer dùng MCV join statistics, histogram và constraint để điều chỉnh.

## 13. Join cardinality lan truyền qua plan

Ước lượng cardinality ở một node trở thành đầu vào cho node kế tiếp. Sai số vì vậy có thể tích lũy:

~~~text
orders: 10,000,000 rows
    |
Filter status = 'PAID'
    | estimated: 500,000
    v
Join customers
    | estimated: 500,000
    v
Join products
    | estimated: 700,000
    v
Aggregate by category
    | estimated: 40 rows
~~~

Nếu filter đầu tiên thực tế chọn 4 triệu dòng thay vì 500 nghìn, join tiếp theo có thể xử lý nhiều dữ liệu hơn đáng kể. Plan được chọn dựa trên ước lượng nhỏ có thể không còn phù hợp.

Một sai số cardinality không chỉ ảnh hưởng thời gian chạy:

- Nested loop có thể thực hiện số lần lookup lớn hơn dự kiến.
- Hash table có thể vượt memory grant và spill.
- Sort có thể ghi temporary runs ra đĩa.
- Parallelism có thể được phân bổ không phù hợp.
- Join order có thể làm dữ liệu trung gian phình to sớm.

Khi đọc plan, hãy tìm node đầu tiên có chênh lệch lớn giữa estimated rows và actual rows. Sai lệch ở node đó thường là nguồn gây sai số cho các node phía trên.

## 14. Cost model là gì?

Cardinality cho biết số dòng; cost model ước lượng tài nguyên cần để tạo ra chúng. Cost không nhất thiết là thời gian thực tế tính bằng millisecond. Nhiều optimizer dùng cost unit nội bộ để so sánh tương đối các plan.

Một mô hình khái niệm:

\[
Cost(plan) =
w_{io} \cdot I/O
+ w_{cpu} \cdot CPU
+ w_{mem} \cdot Memory
+ w_{net} \cdot Network
+ Penalties
\]

Trong đó:

- I/O: số page đọc/ghi và kiểu truy cập tuần tự hay ngẫu nhiên.
- CPU: số phép so sánh, hash, sort, expression evaluation và tuple processing.
- Memory: bộ nhớ cho hash table, sort, aggregation và buffer.
- Network: dữ liệu truyền giữa node trong hệ thống phân tán.
- Penalties: spill ra đĩa, skew, materialization hoặc chi phí đặc thù.

Các hệ quản trị có cost model khác nhau. Công thức trên giải thích các thành phần tư duy, không phải công thức chính xác của một DBMS cụ thể.

Một số optimizer phân biệt **startup cost** (chi phí trước khi có thể trả những dòng đầu tiên) và **total cost** (chi phí để tạo toàn bộ kết quả). Điều này quan trọng với truy vấn có LIMIT hoặc client đọc kết quả từng phần: plan có startup cost thấp có thể trả kết quả sớm dù total cost cao hơn. Với truy vấn cần đọc hết dữ liệu, total cost thường có trọng số lớn hơn.

Memory cũng không phải lúc nào được cộng như một đại lượng cost độc lập. Nhiều engine xem memory grant như một giới hạn tài nguyên; nếu hash/sort vượt giới hạn, plan phải spill và chi phí I/O bổ sung có thể tăng mạnh. Vì vậy, memory vừa ảnh hưởng tính khả thi của plan vừa ảnh hưởng chi phí thực thi.

## 15. Sequential scan và index scan

Optimizer thường so sánh ít nhất hai cách đọc:

### Sequential/table scan

- Đọc nhiều hoặc toàn bộ page của bảng theo thứ tự storage.
- Tốt khi truy vấn cần phần lớn dòng hoặc bảng nhỏ.
- Có thể tận dụng read-ahead và I/O tuần tự.
- CPU vẫn phải kiểm tra predicate và tạo kết quả.

### Index scan

- Dùng index để tìm key thỏa điều kiện.
- Đọc các entry phù hợp và có thể lookup row trong bảng.
- Tốt khi số dòng chọn nhỏ và index phù hợp.
- Có thể tốn random I/O nếu row nằm rải rác.

Ví dụ bảng 10 triệu dòng:

| Predicate selectivity | Số dòng ước lượng | Khả năng |
|---:|---:|---|
| 0,01% | 1.000 | Index scan thường đáng xem xét |
| 1% | 100.000 | Phụ thuộc clustering, row width và cache |
| 40% | 4.000.000 | Sequential scan có thể rẻ hơn |
| 95% | 9.500.000 | Sequential scan thường có lợi |

Đây không phải ngưỡng cố định. Một index covering có thể tránh lookup vào heap; bảng trong cache có thể làm random read rẻ hơn; index clustered hoặc storage columnar thay đổi bài toán. Optimizer dùng cost chứ không chỉ một ngưỡng selectivity chung.

## 16. So sánh các thuật toán join bằng cost

Ba thuật toán join phổ biến:

### Nested loop join

Với mỗi dòng ở outer input, tìm dòng phù hợp trong inner input. Nếu inner có index phù hợp và outer nhỏ, nested loop có thể rất hiệu quả.

Chi phí khái niệm:

\[
Cost_{NL} \approx Cost(outer)
+ |outer| \times Cost(inner\ lookup)
\]

Nếu outer bị ước lượng nhỏ nhưng thực tế lớn, số lookup có thể tăng mạnh.

### Hash join

Xây hash table từ một input (thường input nhỏ hơn), rồi quét input còn lại để probe:

\[
Cost_{Hash} \approx Cost(build) + Cost(probe)
\]

Hash join phù hợp với equality join và dữ liệu đủ nhỏ để hash table nằm trong memory. Nếu vượt memory grant, engine có thể partition và spill ra đĩa.

### Merge join

Hai input được đọc theo thứ tự khóa join. Nếu đã có thứ tự phù hợp từ index hoặc operator trước, merge join có thể tránh sort. Nếu chưa được sắp xếp, chi phí sort có thể đáng kể.

\[
Cost_{Merge} \approx Cost(sort_R) + Cost(sort_S)
+ Cost(merge)
\]

Đây là mô hình đơn giản; engine còn tính duplicate keys, buffering và khả năng streaming.

## 17. Join order và intermediate result

Với ba bảng A, B và C, có thể thực hiện:

~~~text
(A JOIN B) JOIN C

hoặc

A JOIN (B JOIN C)
~~~

Về relational algebra, inner join có tính kết hợp trong điều kiện phù hợp. Nhưng hai thứ tự có thể tạo cardinality trung gian rất khác và có chi phí khác nhau.

Ví dụ:

- A có 10 triệu dòng.
- B có 100 nghìn dòng.
- C có 1 nghìn dòng.
- Join A với B tạo 5 triệu dòng.
- Join B với C tạo 200 dòng.

Nếu join B với C trước, intermediate result có thể nhỏ hơn nhiều trước khi kết hợp với A. Nhưng điều này chỉ đúng nếu cardinality và chi phí truy cập thực tế tương ứng; thứ tự tốt phụ thuộc predicate, key, index, partition và join semantics.

Outer join, semi join, anti join và các biểu thức có side effect/volatile function có thể hạn chế việc reorder. Optimizer chỉ được thay đổi thứ tự khi bảo toàn semantics.

## 18. Ví dụ cost-based choice

Giả sử có bảng `orders` với 10 triệu dòng và index trên `status`. Truy vấn:

~~~sql
SELECT order_id, total
FROM orders
WHERE status = 'CANCELLED';
~~~

Statistics ước lượng:

- Table: 10 triệu dòng.
- PAID: 70%.
- PENDING: 20%.
- CANCELLED: 1%.
- REFUNDED và các trạng thái khác: 9%.

Với CANCELLED, cardinality dự kiến là 100 nghìn dòng. Index scan có thể tiết kiệm I/O nếu index đủ chọn lọc và lookup không quá phân tán.

Nếu truy vấn đổi thành:

~~~sql
SELECT order_id, total
FROM orders
WHERE status = 'PAID';
~~~

Cardinality dự kiến là 7 triệu dòng. Quét index rồi lookup 7 triệu row có thể đắt hơn đọc bảng tuần tự. Optimizer có thể chọn sequential scan dù index tồn tại.

Index không phải một mệnh lệnh bắt buộc. Nó là một phương án vật lý mà optimizer cân nhắc theo dữ liệu và cost.

Các con số cardinality cho thấy vì sao hai giá trị trên cùng một cột có thể dẫn đến hai plan khác nhau. Optimizer không chọn index chỉ vì index tồn tại; nó so sánh chi phí ước lượng của index path, heap lookup, sequential scan và các operator tiếp theo.

## 19. Covering index và chi phí lookup

Một index có thể chứa tất cả cột cần cho truy vấn:

~~~sql
CREATE INDEX ix_orders_status_cover
ON orders(status)
INCLUDE (order_id, total);
~~~

Với DBMS hỗ trợ INCLUDE, truy vấn chỉ cần status, order_id và total có thể được phục vụ từ index mà không phải lookup thêm row trong bảng (tùy engine và visibility rules).

Điều này thay đổi cost:

- Index scan không cần random lookup cho mỗi row.
- Index rộng hơn, tốn storage và chi phí ghi/update cao hơn.
- Cache footprint tăng.
- Insert/update phải duy trì thêm index entries.

Cost-based optimizer có thể thích covering index ở selectivity cao hơn so với index không covering. Nhưng thiết kế index còn phải cân bằng workload đọc và ghi, không chỉ một truy vấn.

## 20. Statistics stale và lý do plan xuống cấp

Statistics là ảnh chụp hoặc ước lượng tại một thời điểm. Khi dữ liệu thay đổi, chúng có thể không còn đại diện:

- Bulk load thêm một nhóm giá trị mới.
- Xóa phần lớn dữ liệu cũ.
- Một tenant tăng trưởng đột biến.
- Phân bố status thay đổi theo chu kỳ.
- Partition mới được tạo.
- Data skew tăng lên sau một chiến dịch.

Khi statistics stale, optimizer có thể chọn plan dựa trên cardinality sai. Ví dụ, trước đây PAID chiếm 10%; sau một chiến dịch, PAID chiếm 90%. Nếu MCV/histogram chưa cập nhật, optimizer có thể tiếp tục nghĩ index scan là rẻ.

Các DBMS có cơ chế auto statistics, threshold, sampling và manual analyze/update statistics khác nhau. Không nên chạy một lệnh cập nhật thống kê chung cho mọi hệ quản trị; hãy dùng công cụ đúng DBMS và xem statistics được thu thập lúc nào.

## 21. Sampling và trade-off giữa chi phí thu thập với độ chính xác

Để thống kê toàn bộ bảng, hệ thống có thể phải đọc nhiều dữ liệu. Sampling lấy một mẫu đại diện để giảm chi phí:

- Sample lớn hơn thường cung cấp ước lượng ổn định hơn nhưng tốn thời gian hơn.
- Sample nhỏ có thể bỏ lỡ giá trị hiếm hoặc skew.
- Random sample có thể không đại diện tốt cho partition nhỏ hoặc vùng dữ liệu mới.
- Histogram và MCV có thể được xây từ sample, nên có sai số.

Statistics collection cũng tiêu thụ I/O và CPU. Với bảng lớn hoặc hệ thống OLTP bận, cần chọn lịch thu thập, mức sample và incremental statistics theo khả năng DBMS.

Không phải lúc nào tăng sample cũng giải quyết được correlation. Một sample lớn vẫn cần mô hình thống kê phù hợp để biểu diễn tương quan giữa các cột.

## 22. Estimated rows và actual rows trong EXPLAIN

Execution plan thường hiển thị estimated rows; một số công cụ có thể thu thập actual rows, loops, timing và buffer reads khi chạy thật.

Ví dụ PostgreSQL:

~~~sql
EXPLAIN
SELECT *
FROM orders
WHERE status = 'PAID';
~~~

EXPLAIN hiển thị plan và estimates mà không thực thi truy vấn thông thường.

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM orders
WHERE status = 'PAID';
~~~

EXPLAIN ANALYZE thực thi câu truy vấn và báo số liệu thực tế; BUFFERS cung cấp thông tin về buffer hit/read. Chạy trên truy vấn có tác dụng phụ cần thận trọng: ANALYZE thật sự thực thi statement. Với DML, hãy dùng transaction và rollback khi phù hợp, hoặc kiểm thử trên môi trường an toàn; rollback không nhất thiết đảo được mọi side effect bên ngoài database.

Trong PostgreSQL, `rows` trong plan là số dòng ước lượng hoặc số dòng trung bình mỗi lần thực thi node theo cách hiển thị của plan; actual rows có thể đi cùng loops. Cần nhân/diễn giải đúng loops khi so sánh tổng số tuple đã xử lý.

Các hệ quản trị khác có cú pháp và semantics của EXPLAIN khác nhau. Luôn xem tài liệu đúng phiên bản.

## 23. Cách đọc sai lệch cardinality

Một cách chẩn đoán:

1. Tìm node đầu tiên có estimated rows khác actual rows đáng kể.
2. Xác định predicate hoặc join tại node đó.
3. Kiểm tra statistics của các cột liên quan: row count, NDV, MCV, histogram, null fraction.
4. Kiểm tra correlation giữa nhiều cột.
5. Kiểm tra filter có biểu thức/function/cast khiến optimizer khó dùng statistics không.
6. Kiểm tra partition pruning và parameter values.
7. Xem statistics có stale hoặc sample chưa đại diện không.
8. Cập nhật statistics hoặc bổ sung multivariate stats nếu DBMS hỗ trợ.
9. Chạy lại EXPLAIN ANALYZE trong điều kiện tương đương và so sánh plan.

Sai lệch ước lượng không phải lúc nào cũng do statistics stale. Có thể optimizer thiếu thông tin correlation, dùng assumption không phù hợp, không biết phân bố runtime parameter hoặc bị giới hạn bởi search space.

## 24. Parameter sensitivity và parameter sniffing

Một prepared statement có thể được gọi với các parameter rất khác nhau:

~~~sql
SELECT *
FROM orders
WHERE customer_id = :customer_id;
~~~

Customer A có 5 order; customer B có 2 triệu order. Một plan tối ưu cho A có thể không phù hợp với B.

Một số DBMS dùng parameter sniffing hoặc parameter-sensitive planning để lấy giá trị parameter khi compile và chọn plan. Hành vi cụ thể phụ thuộc engine, phiên bản, cache và chế độ prepare.

Các chiến lược có thể gồm:

- Recompile cho một số truy vấn hoặc parameter.
- Dùng generic plan nếu chi phí compile cao và phân bố tương đối ổn định.
- Dùng nhiều plan cho các nhóm parameter khác nhau nếu engine hỗ trợ.
- Tách query path cho nhóm trường hợp có cardinality rất khác nhau.

Không nên tắt parameter sniffing hoặc ép recompile một cách đại trà. Compile plan cũng có chi phí; cần đo workload và hiểu semantics của DBMS.

## 25. Partition statistics và dữ liệu phân vùng

Với bảng partitioned, statistics có thể tồn tại ở mức từng partition và mức toàn bảng. Predicate trên partition key có thể giúp loại bỏ partition không liên quan (partition pruning).

Ví dụ:

~~~sql
SELECT *
FROM events
WHERE event_date >= DATE '2026-10-01'
  AND event_date < DATE '2026-11-01';
~~~

Nếu dữ liệu được partition theo tháng, optimizer có thể chỉ đọc partition tháng 10. Cardinality của partition đó khác với cardinality toàn bảng.

Statistics toàn cục giúp ước lượng toàn bảng; statistics từng partition giúp ước lượng local distribution. Một số engine có incremental statistics để cập nhật phần thay đổi thay vì quét toàn bộ dữ liệu.

Partition pruning và statistics là hai cơ chế bổ trợ: pruning xác định partition nào cần đọc; statistics ước lượng số dòng và chi phí bên trong các partition được chọn.

## 26. Cost trong hệ thống phân tán

Trong distributed query engine, chi phí không chỉ là đọc page và CPU tại một node. Một plan có thể cần:

- Shuffle dữ liệu giữa worker.
- Broadcast một bảng nhỏ đến nhiều worker.
- Exchange partition theo join key.
- Serialize/deserialize record.
- Đọc dữ liệu từ object storage hoặc remote source.
- Spill local disk khi hash/sort vượt memory.

Network bytes có thể chi phối tổng thời gian nếu dữ liệu lớn. Một join plan broadcast bảng nhỏ có thể rẻ hơn shuffle cả hai phía; nhưng nếu statistics đánh giá bảng nhỏ là 10 MB trong khi thực tế 8 GB, broadcast có thể làm memory của mỗi worker cạn.

Cost model phân tán cần xét:

- Cardinality và row width của mỗi input.
- Số worker và mức song song.
- Network bandwidth và latency.
- Data locality.
- Partition skew.
- Memory per worker.
- Chi phí spill và remote read.

Skew trong join key có thể khiến một worker nhận phần lớn dữ liệu dù tổng bytes không quá lớn. Statistics về NDV và MCV giúp nhận biết phần nào, nhưng runtime metrics vẫn quan trọng.

## 27. Adaptive query execution

Một số engine có thể điều chỉnh plan trong lúc chạy khi quan sát cardinality thực tế:

- Đổi sort-merge join thành broadcast hash join nếu một input nhỏ hơn dự kiến.
- Coalesce hoặc điều chỉnh số partition.
- Xử lý skew bằng cách tách partition quá lớn.
- Thay đổi chiến lược join dựa trên runtime statistics.

Đây thường được gọi là adaptive query execution (AQE) hoặc runtime adaptive optimization. Khả năng và điều kiện áp dụng phụ thuộc engine.

Adaptive execution không thay thế statistics ban đầu. Plan vẫn cần một quyết định ban đầu; runtime adaptation chỉ có thể điều chỉnh những phần engine hỗ trợ và có thể đã tiêu tốn một phần công việc trước đó.

## 28. Cardinality feedback và cập nhật mô hình

Một số hệ thống có thể dùng kết quả thực thi hoặc feedback để cải thiện ước lượng trong lần sau. Ý tưởng:

1. Optimizer dự đoán node có 100 nghìn dòng.
2. Runtime quan sát node tạo 5 triệu dòng.
3. Hệ thống ghi nhận sai lệch.
4. Statistics hoặc model được cập nhật.
5. Lần compile tiếp theo có thể chọn plan khác.

Feedback có thể là statistics thực tế, cached plan correction, query store insight hoặc runtime learning. Cơ chế cụ thể khác nhau giữa DBMS.

Feedback cần được dùng cẩn thận: workload thay đổi, parameter khác nhau hoặc dữ liệu drift có thể khiến quan sát cũ không còn đại diện. Một lần chạy không nhất thiết là mẫu tốt cho mọi parameter.

## 29. Vì sao cost thấp nhất ước lượng không luôn chạy nhanh nhất?

Cost model là mô hình, không phải đồng hồ đo chính xác. Sai khác có thể đến từ:

- Cache state và buffer pool.
- Concurrent workload và lock contention.
- Storage latency biến động.
- CPU throttling và network congestion.
- Runtime skew không được mô hình đủ tốt.
- Parameter thực tế khác lúc compile.
- Parallel worker không cân bằng.
- Statistics không phản ánh dữ liệu mới.

Do đó, optimizer chọn plan có cost ước lượng thấp nhất trong search space của nó, không bảo đảm plan nhanh nhất trên mọi lần chạy. Người vận hành cần kết hợp EXPLAIN, runtime metrics, wait events, buffer statistics và workload context.

## 30. Khi nào cần can thiệp thủ công?

Ưu tiên sửa nguyên nhân trước khi ép plan:

- Cập nhật statistics phù hợp.
- Bổ sung extended statistics cho correlation.
- Tạo hoặc điều chỉnh index có căn cứ.
- Viết lại predicate để tránh cast/function không cần thiết trên cột.
- Cập nhật constraint để optimizer có thêm thông tin nếu dữ liệu thực sự bảo đảm.
- Điều chỉnh partitioning hoặc clustering khi workload yêu cầu.
- Tách query cho nhóm parameter có phân bố rất khác nhau.

Plan hint, forced join order hoặc index hint có thể hữu ích khi đã có bằng chứng optimizer chọn sai và không có cách sửa statistics/model phù hợp. Nhưng hint có thể trở nên lỗi thời khi dữ liệu hoặc phiên bản thay đổi. Cần ghi lại lý do, giới hạn phạm vi và kiểm tra lại theo thời gian.

Không nên tạo index chỉ vì thấy một predicate trong SQL. Index tăng chi phí ghi, storage và bảo trì; phải đánh giá workload tổng thể.

## 31. Ví dụ đọc plan theo estimated và actual rows

Giả sử plan hiển thị dạng minh họa:

~~~text
Hash Join
  estimated rows: 500,000
  actual rows:    4,200,000
  |
  +-- Seq Scan orders
  |     Filter: status = 'PAID'
  |     estimated rows: 500,000
  |     actual rows:    4,000,000
  |
  +-- Hash customers
        estimated rows: 1,000,000
        actual rows:    1,000,000
~~~

Chênh lệch lớn xuất hiện ngay ở filter orders. Join output cũng lệch, nhưng đó có thể là hệ quả của sai số filter. Bước đầu nên kiểm tra:

- Tần suất PAID trong MCV.
- Statistics có cập nhật sau đợt bulk update không.
- Predicate có cast hoặc collation làm thay đổi so sánh không.
- Partition statistics có đại diện không.

Sau khi cập nhật statistics, chạy lại truy vấn và xem optimizer có chọn plan khác không. Đừng chỉ nhìn tổng cost; hãy kiểm tra node nào gây sai số và liệu plan mới cải thiện runtime thực tế.

## 32. Thực hành xây dựng quy trình chẩn đoán

Với một truy vấn chậm:

1. Lấy execution plan và runtime metrics trong điều kiện có thể so sánh.
2. Ghi lại estimated rows và actual rows ở mỗi node.
3. Tìm điểm divergence đầu tiên.
4. Xác định predicate/join và statistics liên quan.
5. Kiểm tra skew, correlation, null fraction, histogram và NDV.
6. Kiểm tra stale statistics, sampling và partition coverage.
7. Xem lựa chọn physical operator, join order, memory grant và spill.
8. Thử cập nhật statistics hoặc thay đổi schema/index trong môi trường kiểm thử.
9. So sánh plan và thời gian thực tế trên nhiều lần chạy.
10. Theo dõi sau triển khai để phát hiện data drift.

Không so sánh một lần chạy lạnh cache với một lần chạy nóng cache rồi kết luận optimizer tốt hơn. Cần kiểm soát hoặc ghi nhận điều kiện đo như cache, concurrency, parameter và data volume.

## Ghi nhớ

Statistics mô tả kích thước và phân bố dữ liệu; cardinality estimation dự đoán số dòng sau filter, join và các toán tử; cost-based optimizer dùng các ước lượng đó để chọn physical plan. Row count, page count, width, NDV, null fraction, histogram, MCV và correlation bổ sung các góc nhìn khác nhau. Các giả định uniform và independence có thể sai khi dữ liệu skew hoặc các cột tương quan; sai số ở node sớm lan qua join order và memory decisions. Hãy đọc estimated so với actual rows, tìm node lệch đầu tiên, kiểm tra statistics và runtime context, rồi mới cân nhắc index hoặc hint. Cost là mô hình tương đối, không phải cam kết thời gian; execution plan tốt cần được kiểm chứng trên workload thực tế.
