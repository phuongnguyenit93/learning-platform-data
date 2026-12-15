# Thêm chỉ mục cho mọi cột hoặc tối ưu khi chưa có số liệu

Một bảng đơn hàng có 30 cột. Đội phát triển tạo index cho cả 30 cột vì nghĩ rằng truy vấn nào cũng sẽ nhanh hơn. Sau đó, trang tìm kiếm vẫn chậm, thao tác tạo đơn chậm hơn trước, dung lượng database tăng mạnh và mỗi lần import phải cập nhật rất nhiều index.

Một đội khác nhìn thấy một truy vấn mất vài giây và lập tức thêm index theo phỏng đoán. Truy vấn có thể nhanh hơn trên dữ liệu thử nghiệm nhỏ, nhưng khi chạy trên dữ liệu thật, optimizer vẫn chọn scan hoặc workload ghi bị suy giảm.

Hai tình huống có chung một vấn đề: **thiết kế index và tối ưu hiệu năng không dựa trên workload, execution plan và số liệu đo được**. Index là cấu trúc phụ giúp DBMS tìm hàng nhanh hơn cho một số access pattern. Mỗi index cũng cần dung lượng, cache, công việc ghi và bảo trì. Thêm index không đúng chỗ có thể làm hệ thống chậm hơn.

Bài học thuộc chương **Lỗi thiết kế thường gặp** của mô-đun **DATABASE_FUNDAMENTALS**. Mô-đun xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình dữ liệu, cấu trúc bảng, khóa và ràng buộc toàn vẹn, chuẩn hóa, SQL, giao dịch, truy cập đồng thời, chỉ mục và vận hành kho dữ liệu.

Sau bài này, người học có thể:

1. Giải thích index giúp tăng tốc truy vấn như thế nào và tạo ra những chi phí gì.
2. Nhận diện vì sao tạo index cho mọi cột là một quyết định thiếu căn cứ.
3. Chọn index theo điều kiện lọc, thứ tự sắp xếp, join và workload đọc/ghi.
4. Đọc execution plan và phân biệt ước lượng với số liệu thực thi.
5. Thiết lập baseline, kiểm thử giả thuyết và xác nhận lợi ích trước khi triển khai.
6. Phát hiện index trùng lặp, ít được dùng hoặc gây write amplification.

Các ví dụ SQL chính dùng PostgreSQL; phần so sánh có ghi chú về MySQL/InnoDB, SQL Server và SQLite. Cú pháp và khả năng optimizer thay đổi theo DBMS, phiên bản, cấu hình và dữ liệu.

## 1. Index giải quyết vấn đề gì?

Khi truy vấn cần tìm một nhóm hàng, DBMS phải xác định những hàng thỏa điều kiện. Nếu không có đường truy cập phù hợp, engine có thể đọc tuần tự nhiều hoặc toàn bộ page của bảng rồi kiểm tra từng hàng. Cách này gọi là **sequential scan/table scan**.

Index là cấu trúc dữ liệu phụ lưu khóa được sắp xếp hoặc tổ chức theo cách cho phép tìm đến các hàng phù hợp mà không phải quét toàn bộ bảng trong nhiều trường hợp.

Ví dụ bảng:

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status TEXT NOT NULL,
    ordered_at TIMESTAMPTZ NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL
);
```

Truy vấn:

```sql
SELECT order_id, ordered_at, total_amount
FROM orders
WHERE customer_id = 2001;
```

Nếu bảng có hàng triệu đơn và không có index phù hợp, DBMS có thể phải đọc rất nhiều page. Index trên customer_id có thể giúp tìm vị trí các hàng của khách hàng 2001 nhanh hơn.

```sql
CREATE INDEX idx_orders_customer
ON orders (customer_id);
```

Tuy nhiên, index không bảo đảm truy vấn luôn dùng nó. Optimizer cân nhắc chi phí dự kiến của nhiều phương án, bao gồm số hàng cần đọc, số page, tính chọn lọc, thống kê, thứ tự truy vấn và chi phí truy cập bảng.

### 1.1. Index không phải bản sao đầy đủ của bảng

Một index thường lưu khóa index cùng thông tin định vị hàng hoặc dữ liệu cần thiết tùy cấu trúc và engine. Khi truy vấn cần cột không có sẵn trong index, DBMS có thể phải truy cập bảng gốc để lấy phần còn lại.

Vì vậy, một index có thể giảm số hàng/page phải tìm nhưng vẫn cần nhiều lần truy cập bảng. Ngược lại, index bao phủ (covering index) có thể cung cấp đủ cột cho truy vấn, giảm bước đọc bảng trong một số trường hợp.

### 1.2. Index phù hợp với access pattern cụ thể

Index nên được thiết kế để hỗ trợ truy vấn thực tế, chẳng hạn:

- Lọc theo customer_id.
- Lọc theo tenant_id và status.
- Lọc theo khoảng thời gian và sắp xếp mới nhất.
- Join hai bảng theo khóa.
- Tìm kiếm theo prefix hoặc biểu thức đã chuẩn hóa.

Không có index “tốt cho mọi truy vấn”. Một index hữu ích cho truy vấn A có thể không giúp truy vấn B.

## 2. Vì sao tạo index cho mọi cột là sai lầm?

Index giúp đọc trong một số tình huống nhưng tạo thêm công việc cho mọi thay đổi dữ liệu liên quan.

### 2.1. Tăng chi phí INSERT

Khi thêm một hàng, DBMS không chỉ ghi hàng vào bảng mà còn phải cập nhật các index có chứa khóa tương ứng. Nếu có 20 index, một lần insert có thể phát sinh nhiều lần cập nhật cấu trúc index, ghi log và page.

### 2.2. Tăng chi phí UPDATE

Nếu cập nhật một cột có trong index, DBMS có thể phải sửa entry index. Với một số engine và kiểu cập nhật, việc thay đổi khóa index có thể khiến hàng/index entry phải được ghi lại hoặc tạo phiên bản mới.

Index trên cột ít thay đổi có thể hữu ích cho đọc. Index trên nhiều cột thường xuyên thay đổi có thể làm tăng đáng kể write amplification.

### 2.3. Tăng chi phí DELETE

Khi xóa hàng, DBMS phải cập nhật hoặc đánh dấu entry tương ứng trong các index. Cơ chế dọn dẹp vật lý khác nhau giữa engine, nhưng index càng nhiều thì công việc bảo trì càng tăng.

### 2.4. Chiếm dung lượng và bộ nhớ cache

Index tiêu thụ disk. Các page index thường xuyên truy cập cũng cạnh tranh dung lượng buffer/cache với page dữ liệu và các index khác.

Nếu tạo nhiều index ít dùng:

- Backup lớn hơn và có thể mất nhiều thời gian hơn.
- Restore, rebuild và migration tốn thêm tài nguyên.
- Cache bị phân tán vào các cấu trúc ít giá trị.
- Storage và chi phí cloud tăng.

### 2.5. Tăng công việc bảo trì và phục hồi

Index có thể cần vacuum, analyze, reorganize hoặc rebuild tùy DBMS. Một số thao tác DDL index có thể tiêu thụ CPU, I/O, transaction log và ảnh hưởng khả năng ghi.

Index không được dùng vẫn có thể làm chậm ghi và tăng chi phí vận hành. Đó là lý do cần rà soát index định kỳ theo số liệu.

### 2.6. Có thể làm tăng cạnh tranh ghi

Khi nhiều transaction đồng thời cập nhật cùng index page hoặc các khóa gần nhau, engine có thể phát sinh contention. Một số workload insert tăng dần vào cùng vùng cuối B-tree cũng có thể tạo điểm nóng tùy engine và thiết kế.

Không phải cứ thêm index là gây deadlock, nhưng index thay đổi đường truy cập và tập khóa mà truy vấn cần lấy. Cần đo contention và kiểm tra execution plan khi workload ghi bị ảnh hưởng.

## 3. Chọn index dựa trên truy vấn, không dựa trên số cột

Trước khi tạo index, hãy thu thập những truy vấn quan trọng:

| Câu hỏi | Ví dụ |
| --- | --- |
| Cột nào xuất hiện trong điều kiện lọc? | WHERE customer_id = ? |
| Cột nào dùng để join? | orders.customer_id = customers.customer_id |
| Cột nào dùng để sắp xếp? | ORDER BY ordered_at DESC |
| Có lọc theo khoảng không? | ordered_at >= ? AND ordered_at < ? |
| Truy vấn lấy bao nhiêu hàng? | 1 hàng, vài chục hàng hay 70% bảng? |
| Cột có thường xuyên thay đổi không? | status, updated_at, balance. |
| Truy vấn chạy bao nhiêu lần? | 10 lần/ngày hay 5.000 lần/giây? |
| Chi phí hiện tại ở đâu? | CPU, I/O, lock wait, network hay ứng dụng? |

Một truy vấn chạy 1 giây nhưng chỉ chạy một lần mỗi tháng có thể ít quan trọng hơn truy vấn 30 ms chạy hàng nghìn lần mỗi giây. Hãy ưu tiên theo tổng tác động, không chỉ theo thời gian của một lần chạy.

### 3.1. Tần suất và tổng chi phí

Một cách xếp hạng ban đầu:

```text
Tổng thời gian truy vấn trong khoảng đo
    = số lần thực thi × thời gian thực thi trung bình
```

Ví dụ:

| Truy vấn | Số lần/giây | Trung bình mỗi lần | Tổng thời gian DB/giây (xấp xỉ) |
| --- | ---: | ---: | ---: |
| A | 100 | 20 ms | 2 giây |
| B | 1 | 800 ms | 0,8 giây |
| C | 20 | 5 ms | 0,1 giây |

Truy vấn A có tổng thời gian tích lũy lớn nhất dù mỗi lần chạy khá nhanh. Khi ưu tiên tối ưu, cần xem thêm concurrency, p95/p99, CPU/I/O và tác động nghiệp vụ.

## 4. Selectivity, cardinality và phân bố dữ liệu

**Cardinality** thường chỉ số lượng giá trị khác nhau của một cột hoặc số hàng trong một tập kết quả, tùy ngữ cảnh. **Selectivity** của điều kiện lọc thường biểu diễn tỷ lệ hàng thỏa điều kiện trên tổng số hàng.

Ví dụ bảng có 1.000.000 hàng:

| Cột | Giá trị phân biệt (ví dụ) | Điều kiện | Số hàng khớp | Selectivity |
| --- | ---: | --- | ---: | ---: |
| email | gần 1.000.000 | email cụ thể | 1 | 0,0001% |
| customer_id | 100.000 | một khách hàng | 10 | 0,001% |
| status | 4 | status = 'PAID' | 700.000 | 70% |
| is_active | 2 | is_active = true | 950.000 | 95% |

Điều kiện chọn rất ít hàng thường có selectivity thấp theo cách gọi tỷ lệ hàng khớp; nhiều tài liệu cũng gọi điều kiện đó là highly selective. Cần đọc định nghĩa trong công cụ/tài liệu vì thuật ngữ đôi khi được dùng theo chiều ngược lại (độ chọn lọc thay vì tỷ lệ khớp).

### 4.1. Cột ít giá trị khác nhau không tự động vô dụng

Index đơn trên cột status có thể ít hữu ích nếu truy vấn thường lấy 70% hàng. Đọc index rồi truy cập hàng rải rác có thể đắt hơn quét tuần tự.

Nhưng cột ít giá trị vẫn có thể hữu ích khi:

- Một giá trị hiếm, ví dụ chỉ 0,1% hàng có status = 'FAILED'.
- Có partial/filtered index chỉ chứa hàng cần theo dõi.
- Kết hợp với cột có tính chọn lọc cao trong composite index.
- Index bao phủ truy vấn hoặc dữ liệu được tổ chức phù hợp.

### 4.2. Phân bố lệch (skew) quan trọng

Hai bảng có cùng cardinality có thể có phân bố rất khác. Ví dụ 99% đơn hàng có trạng thái COMPLETED, 1% là PENDING. Index trên status có thể hữu ích cho truy vấn tìm pending nhưng không hữu ích cho truy vấn lấy completed.

Optimizer dựa vào statistics/histogram để ước lượng số hàng. Nếu thống kê cũ hoặc không phản ánh skew, optimizer có thể chọn kế hoạch không phù hợp.

### 4.3. Bảng nhỏ có thể không cần index phụ

Với bảng vài chục hàng, sequential scan có thể rẻ hơn index lookup cộng truy cập bảng. Không nên tạo index chỉ vì cột xuất hiện trong WHERE.

## 5. Composite index: thứ tự cột có ý nghĩa

Composite index (index ghép) lưu nhiều cột trong một cấu trúc index. Nó có thể hỗ trợ truy vấn kết hợp nhiều điều kiện.

Giả sử truy vấn:

```sql
SELECT order_id, ordered_at, total_amount
FROM orders
WHERE customer_id = 2001
  AND status = 'PAID'
ORDER BY ordered_at DESC
LIMIT 20;
```

Index có thể cân nhắc:

```sql
CREATE INDEX idx_orders_customer_status_date
ON orders (customer_id, status, ordered_at DESC);
```

Thứ tự cột cần dựa trên workload:

- Các cột equality thường được đặt trước cột range/sort trong nhiều B-tree workload.
- Thứ tự giữa các cột equality còn phụ thuộc truy vấn khác, cardinality, phân bố và khả năng dùng prefix.
- Cột range thường ảnh hưởng việc sử dụng các cột đứng sau trong điều kiện tìm kiếm.
- Nếu truy vấn cần sắp xếp, hướng ASC/DESC và thứ tự index có thể giúp tránh sort riêng trong một số trường hợp.

### 5.1. Leftmost prefix

Với B-tree index (customer_id, status, ordered_at), các truy vấn lọc theo:

- customer_id.
- customer_id và status.
- customer_id, status và khoảng ordered_at.

thường có cơ hội khai thác index tốt. Truy vấn chỉ lọc status mà không có customer_id có thể không tận dụng hiệu quả prefix của index này (một số phiên bản/engine có chiến lược skip scan trong điều kiện nhất định; không nên mặc định).

Nếu một workload khác thường truy vấn theo status độc lập, có thể cần index riêng hoặc thiết kế lại index theo workload tổng thể. Không tạo thêm ngay trước khi kiểm tra plan và chi phí ghi.

### 5.2. Không đảo thứ tự cột theo một quy tắc máy móc

Quy tắc “cột có cardinality cao nhất luôn đứng đầu” không đúng cho mọi trường hợp. Hãy xét:

- Các điều kiện equality/range thực tế.
- Truy vấn có dùng prefix hay không.
- Thứ tự ORDER BY/GROUP BY.
- Phân bố và tần suất giá trị.
- Kích thước index và chi phí cập nhật.
- Các truy vấn khác dùng chung index.

### 5.3. Ví dụ hai index không tương đương

```sql
CREATE INDEX idx_a ON orders (customer_id, status);
CREATE INDEX idx_b ON orders (status, customer_id);
```

Hai index này không hoán đổi tự do. idx_a có thể phù hợp với truy vấn lọc theo customer hoặc customer+status; idx_b có thể phù hợp hơn với truy vấn lọc status trước. Cần xem toàn bộ workload và đo trên dữ liệu thật.

## 6. Covering index và INCLUDE

Một index bao phủ truy vấn (covering index) chứa đủ thông tin để DBMS trả kết quả mà không cần đọc lại bảng trong một số điều kiện.

Ví dụ truy vấn:

```sql
SELECT order_id, ordered_at, total_amount
FROM orders
WHERE customer_id = 2001
ORDER BY ordered_at DESC
LIMIT 20;
```

Trong PostgreSQL:

```sql
CREATE INDEX idx_orders_customer_date_cover
ON orders (customer_id, ordered_at DESC)
INCLUDE (total_amount);
```

customer_id và ordered_at là key columns dùng cho tìm kiếm/thứ tự; total_amount được lưu như payload để hỗ trợ index-only scan khi điều kiện visibility map cho phép. INCLUDE không biến cột payload thành phần khóa để tìm kiếm/sắp xếp.

### 6.1. Covering index cũng có chi phí

Thêm nhiều cột vào index làm index lớn hơn, tăng cache pressure và write cost. Nếu cột payload thay đổi thường xuyên, index cũng phải chịu thêm cập nhật. Chỉ thêm những cột thực sự giúp truy vấn quan trọng và đo lợi ích.

### 6.2. Cách hỗ trợ khác nhau theo DBMS

- PostgreSQL hỗ trợ INCLUDE trong một số loại index như B-tree; index-only scan còn phụ thuộc visibility map.
- SQL Server hỗ trợ INCLUDE cho nonclustered index.
- InnoDB/MySQL có thể tạo covering index bằng cách đưa các cột truy vấn cần vào secondary index; cơ chế lưu primary key trong secondary index cũng ảnh hưởng kích thước.
- SQLite có thể dùng covering index khi index chứa các cột cần thiết.

## 7. Partial, filtered và functional index

Không phải lúc nào cũng cần index tất cả hàng hoặc lưu nguyên giá trị cột.

### 7.1. Partial index

PostgreSQL hỗ trợ partial index, chỉ index các hàng thỏa predicate:

```sql
CREATE INDEX idx_orders_pending_recent
ON orders (ordered_at DESC)
WHERE status = 'PENDING';
```

Index này nhỏ hơn index trên toàn bộ bảng nếu hàng pending chiếm tỷ lệ thấp. Nó có thể hỗ trợ truy vấn:

```sql
SELECT order_id, ordered_at
FROM orders
WHERE status = 'PENDING'
ORDER BY ordered_at DESC
LIMIT 50;
```

Optimizer chỉ dùng partial index khi có thể chứng minh điều kiện truy vấn phù hợp với predicate của index. Predicate và cách viết query cần tương thích.

### 7.2. Filtered index

SQL Server có filtered index với mục đích tương tự:

```sql
CREATE INDEX IX_Orders_Pending
ON dbo.Orders (OrderedAt DESC)
WHERE Status = 'PENDING';
```

Khả năng và giới hạn predicate phụ thuộc SQL Server. MySQL không có cú pháp partial index tổng quát giống PostgreSQL; có thể cân nhắc generated column hoặc composite index theo thiết kế và phiên bản.

### 7.3. Functional/expression index

Nếu truy vấn thường chuẩn hóa email bằng lower(email):

```sql
SELECT customer_id
FROM customers
WHERE lower(email) = lower('User@example.test');
```

PostgreSQL có thể tạo expression index:

```sql
CREATE INDEX idx_customers_lower_email
ON customers (lower(email));
```

Index này có thể hỗ trợ biểu thức tương ứng. Nếu truy vấn dùng một biểu thức khác, cast hoặc collation khác, optimizer có thể không dùng index như mong đợi.

Một cách khác là lưu giá trị chuẩn hóa riêng, nhưng khi đó phải bảo đảm cập nhật đồng bộ và có constraint phù hợp.

## 8. Khóa, constraint và index không giống nhau

PRIMARY KEY và UNIQUE thường được DBMS bảo đảm bằng index hoặc cấu trúc tương đương. Nhưng không phải index nào cũng là constraint, và index không thay thế mọi quy tắc toàn vẹn.

### 8.1. Primary key và unique

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    email TEXT NOT NULL UNIQUE
);
```

Primary key xác định duy nhất mỗi hàng và không cho NULL. UNIQUE bảo đảm không có giá trị trùng theo semantics DBMS (cách xử lý NULL có thể khác nhau). DBMS thường tạo unique index để thực thi các constraint này.

Không cần tạo thêm một index trùng hệt trên customer_id nếu primary key đã có index phù hợp.

### 8.2. Foreign key và index phía bảng con

Foreign key bảo đảm giá trị tham chiếu đến hàng cha hợp lệ. Index trên cột FK ở bảng con có thể giúp join và giúp DBMS tìm hàng con khi xóa/cập nhật hàng cha.

Nhưng việc DBMS tự tạo index cho FK khác nhau:

- PostgreSQL không tự động tạo index trên cột tham chiếu ở bảng con.
- SQL Server không tự động tạo index cho foreign key.
- InnoDB thường yêu cầu index phù hợp và có thể tự tạo index cho cột FK nếu chưa có.

Vì vậy hãy kiểm tra index hiện có và workload. Không tạo index FK trùng với một composite index đã có prefix phù hợp.

## 9. Khi nào optimizer không dùng index?

Thấy index tồn tại không có nghĩa query sẽ dùng nó. Một số lý do:

1. Bảng nhỏ nên scan rẻ hơn.
2. Điều kiện khớp tỷ lệ lớn hàng.
3. Index không phù hợp thứ tự cột hoặc predicate.
4. Query áp dụng hàm/cast lên cột khiến index thường không khớp biểu thức.
5. Kiểu dữ liệu hoặc collation làm phát sinh implicit conversion.
6. Statistics cũ hoặc không phản ánh phân bố.
7. Truy vấn cần nhiều cột và random heap lookup đắt hơn scan.
8. Parameter value có phân bố lệch và plan được cache không phù hợp.
9. Index không thể dùng do điều kiện OR, pattern tìm kiếm hoặc operator không có operator class phù hợp.

### 9.1. Sargable predicate

Một predicate có thể tận dụng index thường được gọi là sargable (search argument able). Ví dụ:

```sql
-- Thường dễ tận dụng B-tree index trên ordered_at hơn:
WHERE ordered_at >= TIMESTAMPTZ '2026-12-01 00:00:00+00'
  AND ordered_at <  TIMESTAMPTZ '2027-01-01 00:00:00+00'
```

So với:

```sql
-- Có thể không tận dụng index B-tree thường trên ordered_at:
WHERE DATE(ordered_at) = DATE '2026-12-15'
```

Với biểu thức thứ hai, có thể cần expression index phù hợp hoặc viết lại thành khoảng thời gian. Phải chú ý timezone và semantics ngày nghiệp vụ khi viết lại.

### 9.2. Index scan không luôn tốt hơn sequential scan

Nếu query trả về phần lớn bảng, index scan có thể phải thực hiện rất nhiều truy cập ngẫu nhiên vào heap. Sequential scan đọc page tuần tự có thể rẻ hơn.

Optimizer chọn plan theo chi phí ước lượng. Mục tiêu không phải ép mọi query dùng index, mà là để query đạt chi phí tổng thể phù hợp.

## 10. Đọc execution plan trước khi thêm index

Execution plan mô tả cách DBMS dự định hoặc đã thực hiện truy vấn: scan, join, sort, aggregate, filter và các thao tác khác.

### 10.1. PostgreSQL EXPLAIN

```sql
EXPLAIN
SELECT order_id, ordered_at, total_amount
FROM orders
WHERE customer_id = 2001
ORDER BY ordered_at DESC
LIMIT 20;
```

EXPLAIN hiển thị plan ước lượng, không chạy câu SELECT theo chế độ thông thường. Hãy đọc:

- Node scan: Seq Scan, Index Scan, Index Only Scan, Bitmap Heap/Index Scan.
- Estimated rows và cost.
- Filter và Index Cond.
- Sort, join method và aggregate.
- Có dùng index dự kiến hay không.

### 10.2. EXPLAIN ANALYZE

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, ordered_at, total_amount
FROM orders
WHERE customer_id = 2001
ORDER BY ordered_at DESC
LIMIT 20;
```

ANALYZE thực thi câu lệnh để thu thập thời gian và số hàng thực tế. BUFFERS giúp xem hoạt động đọc/ghi buffer. Với SELECT, câu lệnh vẫn thực sự chạy và tiêu thụ tài nguyên; với INSERT/UPDATE/DELETE, EXPLAIN ANALYZE thực thi thay đổi dữ liệu.

Khi thử DML có side effect, dùng transaction có thể rollback và dữ liệu thử phù hợp:

```sql
BEGIN;

EXPLAIN (ANALYZE, BUFFERS)
UPDATE orders
SET status = 'REVIEW'
WHERE order_id = -999999;

ROLLBACK;
```

Rollback không hoàn tác mọi side effect ngoài transaction, ví dụ sequence advancement hoặc tác động tới hệ thống ngoài qua trigger/extension. Chỉ thử trên môi trường an toàn và hiểu hành vi câu lệnh.

### 10.3. MySQL và SQL Server

- MySQL có EXPLAIN; các phiên bản hỗ trợ EXPLAIN ANALYZE thực thi statement để báo số liệu thực tế. Hãy kiểm tra phiên bản và cú pháp; không dùng trên DML production chỉ để xem plan.
- SQL Server có estimated execution plan và actual execution plan; actual plan thu thập dữ liệu khi query thực thi. Query Store có thể hỗ trợ theo dõi lịch sử plan và hiệu năng theo workload.
- SQLite hỗ trợ EXPLAIN QUERY PLAN để xem chiến lược truy cập.

Tên node và cách ước lượng khác nhau. Không áp dụng cách đọc plan của PostgreSQL nguyên xi cho DBMS khác.

### 10.4. Cập nhật statistics sau khi dữ liệu thay đổi đáng kể

Optimizer cần statistics để ước lượng số hàng, phân bố giá trị và chọn join/scan. Sau khi nạp lượng lớn dữ liệu, xóa nhiều hàng hoặc thay đổi phân bố, statistics có thể không còn đại diện.

Ví dụ PostgreSQL:

```sql
ANALYZE orders;
```

ANALYZE thu thập thống kê cho planner; nó không tạo index và không bảo đảm plan sẽ thay đổi theo hướng nhanh hơn. Với workload nhiều cột tương quan, PostgreSQL còn có extended statistics trong một số trường hợp. Hãy cập nhật statistics theo cơ chế tự động của DBMS và chỉ can thiệp thủ công khi có lý do đo được.

## 11. Tối ưu khi chưa có số liệu: vì sao nguy hiểm?

Tối ưu dựa trên cảm giác thường bắt đầu từ một giả định chưa được kiểm chứng:

- “Bảng lớn thì chắc chắn cần thêm index.”
- “Query có WHERE nên phải có index.”
- “Index càng nhiều thì đọc càng nhanh.”
- “CPU cao chắc là thiếu index.”
- “EXPLAIN có Index Scan nghĩa là query đã tối ưu.”
- “Một lần chạy nhanh trên máy dev chứng minh hiệu quả production.”

Các giả định này có thể sai vì bottleneck thực tế nằm ở network, lock, pool, sort, join, I/O, thiếu memory, plan cache hoặc code ứng dụng.

### 11.1. Đo trước khi thay đổi

Thu thập baseline:

- Query text/normalized query và tần suất thực thi.
- p50, p95, p99 latency.
- Throughput và error rate.
- CPU, I/O, buffer hit/read, temp spill và memory.
- Rows estimated so với rows actual.
- Lock wait, deadlock, connection wait và replication lag.
- Write latency và transaction log/redo volume.

Một thay đổi index có thể cải thiện SELECT nhưng làm INSERT/UPDATE chậm hơn. Baseline phải bao gồm cả read workload lẫn write workload.

### 11.2. Dùng dữ liệu đại diện

Thử nghiệm trên bảng 1.000 hàng không dự đoán chính xác hành vi của bảng 100 triệu hàng. Dữ liệu test nên gần với production về:

- Số hàng và kích thước bản ghi.
- Cardinality, skew và tỷ lệ NULL.
- Phân bố theo thời gian/tenant.
- Số hàng khớp điều kiện truy vấn.
- Tỷ lệ đọc/ghi và concurrency.

Không nhất thiết phải sao chép dữ liệu nhạy cảm thật. Có thể tạo dữ liệu tổng hợp giữ phân bố và quan hệ cần thiết.

## 12. Quy trình tối ưu có kiểm chứng

Một quy trình lặp lại được:

1. **Xác định triệu chứng:** người dùng thấy chậm ở đâu? Query nào? Từ khi nào?
2. **Đo baseline:** thời gian, tần suất, p95/p99, CPU/I/O, lock và write latency.
3. **Chọn truy vấn ưu tiên:** theo tổng tác động và mức quan trọng nghiệp vụ.
4. **Thu execution plan:** estimated và actual trên dữ liệu đại diện.
5. **Tìm node tốn kém:** scan quá rộng, sort lớn, join sai cardinality, spill hoặc row estimate lệch.
6. **Đưa ra giả thuyết:** index nào hỗ trợ predicate/order/join cụ thể? Có thể viết lại query hoặc cập nhật statistics không?
7. **Thử một thay đổi nhỏ:** tạo index tối thiểu hoặc sửa query trên môi trường kiểm thử.
8. **So sánh cùng điều kiện:** cùng dataset, concurrency, cache state và thời gian đo phù hợp.
9. **Đánh giá side effect:** insert/update/delete, storage, backup, replication, maintenance.
10. **Triển khai có kiểm soát:** theo dõi metric và có kế hoạch rollback/drop index.
11. **Rà soát sau triển khai:** xác nhận query thật sự dùng index và workload tổng thể tốt lên.

Khi tạo index trên bảng đang phục vụ production, kiểm tra cách DDL ảnh hưởng lock và thời gian sẵn sàng. PostgreSQL hỗ trợ `CREATE INDEX CONCURRENTLY` trong điều kiện phù hợp để giảm chặn ghi, nhưng lệnh chạy lâu hơn, có giới hạn và có thể để lại index INVALID nếu thất bại; phải kiểm tra trạng thái trước khi dùng hoặc xóa. Các lựa chọn online/in-place của MySQL và SQL Server phụ thuộc engine, edition, phiên bản và loại index.

```mermaid
flowchart TD
    A["Triệu chứng hiệu năng"] --> B["Đo baseline workload"]
    B --> C["Chọn query có tác động lớn"]
    C --> D["Đọc estimated/actual plan"]
    D --> E["Đưa giả thuyết nguyên nhân"]
    E --> F["Thử thay đổi nhỏ trên môi trường test"]
    F --> G["So sánh read, write và tài nguyên"]
    G --> H{"Lợi ích ròng đã được chứng minh?"}
    H -->|Không| I["Bỏ thay đổi / thử giả thuyết khác"]
    H -->|Có| J["Triển khai có kiểm soát"]
    J --> K["Theo dõi production và rà soát"]
```

### 12.1. Không thay nhiều thứ cùng lúc

Nếu cùng lúc thêm 5 index, viết lại query, tăng memory và thay cấu hình pool, rất khó xác định thay đổi nào tạo lợi ích hoặc gây regression.

Thay một nhóm nhỏ có lý do rõ, lưu plan trước/sau và ghi nhận metric. Điều này giúp quyết định có thể giải thích và rollback.

### 12.2. Đo lợi ích ròng

Đừng chỉ so sánh latency SELECT. Hãy xem:

```text
Lợi ích ròng =
    giá trị đọc nhanh hơn
    - chi phí ghi tăng thêm
    - chi phí storage/cache/backup
    - chi phí bảo trì và vận hành
```

Đây là cách nghĩ định tính, không phải một công thức tiền tệ chính xác. Hãy dùng workload và mục tiêu dịch vụ để đánh giá.

## 13. Rà soát index trùng lặp và ít được dùng

Một database có thể tích lũy index qua nhiều năm: index do migration cũ tạo, index thêm để xử lý incident, index trùng prefix hoặc index không còn phục vụ truy vấn hiện tại.

### 13.1. Index trùng hoặc chồng lấp

Ví dụ:

```sql
CREATE INDEX idx_orders_customer
ON orders (customer_id);

CREATE INDEX idx_orders_customer_status
ON orders (customer_id, status);
```

Index thứ hai có thể hỗ trợ truy vấn chỉ lọc customer_id trong nhiều trường hợp do customer_id là prefix. Vì vậy index thứ nhất có thể dư thừa, nhưng chưa được kết luận chỉ từ tên/cột:

- Index đơn có thể nhỏ hơn và nhanh hơn cho một số workload.
- Unique constraint hoặc khác biệt operator/collation có thể khiến hai index không tương đương.
- Index ghép có thể có INCLUDE, predicate hoặc sort direction khác.
- Engine có thể chọn index khác theo cache và cost.

Kiểm tra định nghĩa đầy đủ, constraint phụ thuộc, usage statistics và plan trước khi xóa.

### 13.2. PostgreSQL: xem index và thống kê sử dụng

```sql
SELECT
    schemaname,
    relname AS table_name,
    indexrelname AS index_name,
    idx_scan,
    idx_tup_read,
    idx_tup_fetch
FROM pg_stat_user_indexes
ORDER BY idx_scan ASC;
```

idx_scan = 0 không tự chứng minh index vô dụng:

- Statistics có thể được reset gần đây.
- Index có thể phục vụ constraint hoặc truy vấn hiếm nhưng quan trọng.
- Một số loại index/đường truy cập không phản ánh đầy đủ trong một metric đơn.
- Index có thể được dùng trong thời điểm chưa quan sát.

Hãy xem thời gian từ lần reset statistics, workload đủ dài, dependency và định nghĩa constraint. Đặc biệt không xóa index hỗ trợ PK/UNIQUE hoặc index cần cho nghiệp vụ chỉ vì số lần scan thấp.

### 13.3. Không drop index ngay sau một lần quan sát

Trước khi drop:

1. Xác định index có backing constraint hay không.
2. Kiểm tra query log/plan trên chu kỳ workload đầy đủ.
3. Kiểm tra batch, báo cáo, job định kỳ và mùa cao điểm.
4. Xem index có giúp FK check, sort, uniqueness hoặc maintenance không.
5. Lên kế hoạch rollback nếu workload suy giảm.

Ở PostgreSQL có thể dùng DROP INDEX CONCURRENTLY trong điều kiện hỗ trợ để giảm chặn ghi, nhưng lệnh có giới hạn (ví dụ không chạy bên trong transaction block). Cú pháp và lựa chọn tương đương khác nhau giữa DBMS.

## 14. Khác biệt giữa các DBMS

| DBMS | Đặc điểm index cần nhớ | Công cụ quan sát thường gặp |
| --- | --- | --- |
| PostgreSQL | B-tree mặc định cho nhiều workload; có GIN, GiST, BRIN, hash và expression/partial index tùy nhu cầu. | EXPLAIN (ANALYZE, BUFFERS), pg_stat_user_indexes, pg_stat_statements nếu được bật. |
| MySQL/InnoDB | B-tree cho nhiều index; secondary index chứa primary key; composite index phụ thuộc leftmost prefix; optimizer dựa vào statistics. | EXPLAIN, EXPLAIN ANALYZE ở phiên bản hỗ trợ, Performance Schema, optimizer trace. |
| SQL Server | Clustered/nonclustered index, included columns, filtered index và statistics. | Estimated/actual execution plan, Query Store, DMVs. |
| SQLite | B-tree index, composite/covering/partial index tùy phiên bản; planner đơn giản hơn hệ thống server lớn. | EXPLAIN QUERY PLAN, ANALYZE/statistics theo phiên bản. |

### 14.1. PostgreSQL

Không phải mọi index đều là B-tree. Ví dụ:

- B-tree: equality, range và ordering phổ biến.
- GIN: dữ liệu chứa nhiều thành phần như array, full-text hoặc JSONB operator phù hợp.
- GiST: một số kiểu dữ liệu không gian, range và truy vấn theo operator class.
- BRIN: bảng rất lớn có tương quan vật lý với giá trị cột, ví dụ dữ liệu theo thời gian.

Chọn loại index theo operator/query và kiểu dữ liệu. Index GIN/GiST có chi phí ghi và đặc tính khác B-tree; không chọn chỉ vì tên loại index nghe phù hợp.

### 14.2. MySQL/InnoDB

InnoDB dùng clustered index, thường là primary key, để tổ chức hàng. Secondary index lưu khóa secondary cùng primary key để định vị hàng. Primary key quá rộng làm các secondary index lớn hơn.

Composite index thường được sử dụng theo leftmost prefix. Hãy xem EXPLAIN và EXPLAIN ANALYZE (nếu phiên bản hỗ trợ), kiểm tra statistics và workload thực tế.

### 14.3. SQL Server

SQL Server có clustered index và nonclustered index. Một bảng thường có tối đa một clustered index vì nó quyết định cách hàng được tổ chức theo key; nonclustered index là các cấu trúc riêng.

Included columns có thể tạo covering nonclustered index mà không làm các cột đó thành key. Filtered index hữu ích khi chỉ cần một tập con hàng. Cần cân nhắc fragmentation, statistics, rebuild/reorganize và write cost.

### 14.4. SQLite

SQLite thường phù hợp ứng dụng nhúng hoặc file database. EXPLAIN QUERY PLAN giúp xem scan/search và index được dùng. Không tạo index mọi cột; index vẫn làm file lớn và tăng chi phí ghi.

## 15. Ví dụ thực hành: từ truy vấn chậm đến index có lý do

Giả sử bảng orders có 20 triệu hàng. API thường hiển thị 20 đơn gần nhất của một khách hàng, chỉ lấy đơn đã thanh toán.

### 15.1. Truy vấn ban đầu

```sql
SELECT order_id, ordered_at, total_amount
FROM orders
WHERE customer_id = 2001
  AND status = 'PAID'
ORDER BY ordered_at DESC
LIMIT 20;
```

Trước khi tạo index, thu plan và số liệu:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, ordered_at, total_amount
FROM orders
WHERE customer_id = 2001
  AND status = 'PAID'
ORDER BY ordered_at DESC
LIMIT 20;
```

Giả sử plan cho thấy DBMS đọc nhiều page, lọc nhiều hàng và sort một tập kết quả lớn. Khi đó có giả thuyết rằng index theo customer/status/date sẽ giảm số hàng cần đọc và hỗ trợ thứ tự.

### 15.2. Thử composite index

```sql
CREATE INDEX idx_orders_customer_status_date
ON orders (customer_id, status, ordered_at DESC);
```

Chạy lại cùng truy vấn, cùng dữ liệu và tải tương đương. Kiểm tra:

- Actual rows và loops.
- Shared/local buffer hits/reads.
- Sort có biến mất hoặc giảm không.
- p50/p95/p99 latency.
- CPU và I/O.
- Thời gian INSERT/UPDATE trạng thái.
- Kích thước index.

Nếu truy vấn nhanh hơn nhưng cập nhật status rất thường xuyên và chậm hơn đáng kể, phải đánh giá lợi ích ròng.

### 15.3. Thử partial index nếu PAID chiếm tỷ lệ nhỏ hoặc truy vấn cố định

```sql
CREATE INDEX idx_orders_paid_customer_date
ON orders (customer_id, ordered_at DESC)
INCLUDE (total_amount)
WHERE status = 'PAID';
```

Partial index có thể nhỏ hơn vì chỉ chứa hàng PAID. Nhưng nó chỉ phù hợp nếu predicate của truy vấn khớp với điều kiện index và workload có lợi. Nếu trạng thái thay đổi thường xuyên từ PENDING sang PAID, việc chuyển hàng vào/ra partial index cũng tạo write cost.

Không giữ cả hai index thử nghiệm nếu một index đã đủ và index còn lại không có workload riêng. Sau thử nghiệm, chỉ giữ cấu trúc có lợi ích ròng đã chứng minh.

### 15.4. Kiểm tra cả truy vấn ghi

```sql
EXPLAIN (ANALYZE, BUFFERS)
UPDATE orders
SET status = 'PAID'
WHERE order_id = 9001001;
```

Ví dụ này thực thi UPDATE. Chỉ chạy trên môi trường thử nghiệm hoặc trong transaction rollback an toàn sau khi hiểu side effect. Việc cập nhật status có thể phải cập nhật mọi index chứa status hoặc index partial mà hàng tham gia.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm phù hợp |
| --- | --- | --- |
| Tạo index cho mọi cột | Tăng write cost, storage, cache pressure và maintenance. | Chọn index theo truy vấn quan trọng và đo lợi ích. |
| Tạo index chỉ vì cột xuất hiện trong WHERE | Có thể không cải thiện nếu query trả phần lớn bảng hoặc index không phù hợp. | Đọc plan, selectivity và actual rows. |
| Chỉ nhìn cardinality | Bỏ qua skew và tỷ lệ hàng khớp. | Kiểm tra histogram, phân bố và giá trị truy vấn thực tế. |
| Đảo thứ tự composite index tùy tiện | Query không dùng được prefix như mong đợi. | Thiết kế theo equality/range/order và toàn workload. |
| Tạo index trùng PK/UNIQUE | Tốn storage và chi phí ghi vô ích. | Kiểm tra index backing constraint trước khi tạo. |
| Index cột status/boolean mà không xem phân bố | Có thể phải đọc phần lớn bảng. | Cân nhắc composite hoặc partial/filtered index. |
| Bỏ qua query ghi | SELECT nhanh hơn nhưng insert/update/delete chậm đi. | Đo read và write cùng lúc. |
| Tối ưu trên dữ liệu dev nhỏ | Plan khác xa production. | Dùng dữ liệu tổng hợp đại diện về quy mô và skew. |
| Dùng EXPLAIN mà không xem actual | Chỉ biết ước lượng, không biết thực tế lệch bao nhiêu. | Dùng actual plan/ANALYZE an toàn và so estimated với actual. |
| Chạy EXPLAIN ANALYZE DML trên production | Câu lệnh thật sự thay đổi dữ liệu. | Thử trong môi trường an toàn và hiểu rollback/side effect. |
| Xóa index vì idx_scan = 0 | Có thể xóa index hiếm dùng hoặc hỗ trợ constraint. | Kiểm tra thời gian thống kê, dependency và workload chu kỳ. |
| Thêm nhiều index trong một lần | Không xác định được thay đổi nào có ích hoặc gây hại. | Thử từng giả thuyết và lưu plan trước/sau. |
| Ép optimizer dùng index | Có thể khiến query chậm hơn khi dữ liệu/phân bố thay đổi. | Sửa statistics, predicate, index hoặc query dựa trên plan. |
| Không rà soát index sau migration | Index cũ không còn cần nhưng vẫn làm chậm ghi. | Rà soát định kỳ, có quy trình drop an toàn. |

## 17. Bài tập vận dụng có lời giải

### Bài 1 — Chi phí index

Một bảng có 12 index. INSERT chậm hơn sau khi thêm index dù SELECT nhanh hơn. Vì sao?

**Đáp án:** Mỗi INSERT có thể phải cập nhật nhiều cấu trúc index, tạo thêm I/O, log và page split/maintenance. Cần đo lợi ích đọc so với chi phí ghi và bỏ index không phục vụ workload quan trọng.

### Bài 2 — Cột boolean

Một bảng có 1 triệu hàng, 98% is_active = true. Có nên mặc định tạo index đơn trên is_active?

**Đáp án:** Không. Truy vấn lấy 98% hàng có thể rẻ hơn bằng sequential scan. Nếu truy vấn thường tìm 2% hàng inactive, có thể đánh giá partial/filtered index cho is_active = false.

### Bài 3 — Selectivity

Một truy vấn theo email trả về đúng một hàng trong bảng 5 triệu hàng. Vì sao index trên email có thể hữu ích?

**Đáp án:** Điều kiện thường khớp rất ít hàng so với toàn bảng, giúp index định vị nhanh hàng cần tìm. Cần bảo đảm email có quy tắc uniqueness/case normalization phù hợp.

### Bài 4 — Composite index

Truy vấn lọc tenant_id = ?, status = ?, lọc khoảng created_at và sắp xếp theo created_at DESC. Đề xuất một index B-tree ban đầu để thử.

**Đáp án:** Có thể thử (tenant_id, status, created_at DESC). Cần xác nhận bằng execution plan, phân bố dữ liệu và workload khác; đây không phải thứ tự đúng cho mọi truy vấn.

### Bài 5 — Leftmost prefix

Có index (customer_id, status, ordered_at). Truy vấn chỉ lọc status = 'PAID' có chắc sử dụng index hiệu quả không?

**Đáp án:** Không chắc. status không phải cột đầu tiên nên B-tree thường không tận dụng prefix trực tiếp như truy vấn bắt đầu bằng customer_id. Một số engine/version có skip scan trong trường hợp nhất định, nhưng phải xem plan.

### Bài 6 — Covering index

Truy vấn lọc theo customer_id và lấy ordered_at, total_amount. Vì sao có thể thêm total_amount vào INCLUDE trong PostgreSQL?

**Đáp án:** Cột này có thể được cung cấp từ index mà không cần lấy lại từ heap trong điều kiện visibility phù hợp, giúp index-only scan. Đổi lại index lớn hơn và cập nhật tốn thêm chi phí.

### Bài 7 — Partial index

Chỉ 0,5% đơn có status = 'FAILED', và đội vận hành thường truy vấn các đơn lỗi. Đề xuất hướng index.

**Đáp án:** Có thể thử partial index trên thời gian hoặc khóa tra cứu với predicate WHERE status = 'FAILED'. Cần kiểm tra query predicate khớp và việc thay đổi status có làm tăng write cost.

### Bài 8 — Index và foreign key

PostgreSQL có tự động tạo index trên cột FK ở bảng con không?

**Đáp án:** Không. Cần xem truy vấn join, xóa/cập nhật hàng cha và tạo index phù hợp nếu có lợi. Không tạo trùng với index ghép đã có prefix phù hợp.

### Bài 9 — Optimizer chọn scan

Index tồn tại nhưng PostgreSQL chọn Seq Scan. Điều đó có nhất thiết là lỗi optimizer không?

**Đáp án:** Không. Bảng có thể nhỏ, query trả nhiều hàng, index lookup tốn hơn scan, hoặc statistics cho thấy scan rẻ hơn. Cần xem actual plan và dữ liệu.

### Bài 10 — EXPLAIN ANALYZE

EXPLAIN ANALYZE UPDATE ... có thực thi UPDATE không?

**Đáp án:** Có. Nó chạy câu lệnh để đo thực tế. Dùng môi trường thử nghiệm hoặc transaction rollback an toàn sau khi đánh giá side effect; không mặc định rollback hoàn tác mọi tác động ngoài transaction.

### Bài 11 — Ước lượng sai

Estimated rows là 10 nhưng actual rows là 500.000. Điều gì cần kiểm tra?

**Đáp án:** Statistics, skew, histogram, parameter value, predicate và correlation giữa cột. Ước lượng sai có thể làm optimizer chọn join/scan không phù hợp.

### Bài 12 — Index không dùng

Một index có idx_scan = 0 trong PostgreSQL sau khi statistics vừa reset một giờ trước. Có nên drop ngay?

**Đáp án:** Không. Thời gian quan sát quá ngắn và số liệu vừa reset. Cần theo dõi qua chu kỳ workload đầy đủ, kiểm tra constraint/dependency và query hiếm quan trọng.

### Bài 13 — Tối ưu khi chưa có số liệu

Một truy vấn chậm theo phản ánh của người dùng. Nêu bốn thông tin nên thu thập trước khi thêm index.

**Đáp án gợi ý:** (1) Query và tần suất; (2) p50/p95/p99; (3) estimated/actual plan và rows; (4) CPU/I/O/buffer/lock wait; có thể bổ sung dữ liệu, concurrency và tác động workload ghi.

### Bài 14 — Đánh giá index mới

Index mới giảm SELECT từ 200 ms xuống 20 ms nhưng làm INSERT tăng từ 3 ms lên 15 ms. Có thể kết luận index tốt không?

**Đáp án:** Chưa. Cần biết tần suất đọc/ghi, concurrency, p95/p99 và tổng tác động. Nếu đọc rất nhiều và ghi ít, lợi ích có thể lớn; nếu ghi liên tục, index có thể làm throughput tổng thể giảm.

### Bài 15 — Xác định index dư thừa

Có hai index (customer_id) và (customer_id, status). Có thể xóa index đầu tiên ngay không?

**Đáp án:** Không. Index ghép có prefix customer_id nên có thể thay thế index đơn cho nhiều query, nhưng index đơn nhỏ hơn và có thể phục vụ workload khác; cần kiểm tra uniqueness, predicate, usage, execution plan và constraint trước khi drop.

## Ghi nhớ

**Index là một khoản đầu tư cho access pattern cụ thể, không phải thứ cần tạo cho mọi cột.** Index có thể giảm lượng dữ liệu phải tìm, nhưng mỗi index cũng làm tăng chi phí INSERT/UPDATE/DELETE, dung lượng, cache pressure, backup và bảo trì. Cardinality, selectivity, skew, thứ tự cột và khả năng bao phủ truy vấn đều ảnh hưởng hiệu quả.

Đừng tối ưu chỉ bằng cảm giác hoặc một lần chạy trên dữ liệu nhỏ. Hãy đo workload, chọn query có tác động lớn, đọc execution plan, đưa giả thuyết, thử thay đổi nhỏ và so sánh cả đọc lẫn ghi trên dữ liệu đại diện. Kiểm tra dependency và statistics trước khi xóa index cũ.

**Một index tốt là index cải thiện workload tổng thể theo số liệu và vẫn giữ chi phí vận hành trong giới hạn chấp nhận được.** Tối ưu hiệu năng là quá trình đo, thử, xác nhận và theo dõi liên tục.
