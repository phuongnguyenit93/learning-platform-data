# Chỉ mục, truy cập dữ liệu và lựa chọn thuật toán vật lý

Một truy vấn khai báo mô tả dữ liệu cần lấy và điều kiện cần thỏa, nhưng thường không chỉ định chính xác cách đọc từng trang dữ liệu, cách nối hai bảng hoặc cách sắp xếp kết quả. Database engine phân tích truy vấn, xây dựng kế hoạch logic rồi chọn một kế hoạch vật lý để thực thi. Chỉ mục (index), thống kê dữ liệu và mô hình chi phí giúp engine chọn đường truy cập và thuật toán phù hợp.

Cùng một câu SQL có thể được thực hiện bằng sequential scan hoặc index scan; có thể nối bảng bằng nested-loop join, hash join hoặc merge join; có thể sắp xếp bằng sort hoặc tận dụng thứ tự sẵn có từ index. Các lựa chọn này có chi phí khác nhau tùy kích thước dữ liệu, độ chọn lọc của điều kiện, phân bố giá trị, bộ nhớ, cache, mức song song và đặc điểm của storage.

Điều quan trọng là phân biệt **kết quả logic** với **cách thực thi vật lý**. Optimizer được phép chọn đường truy cập khác nhau khi chúng bảo toàn semantics của truy vấn. Người viết truy vấn cần hiểu các lựa chọn đó để thiết kế index, viết predicate có thể tận dụng index, đọc execution plan và đo hiệu năng trên workload thực tế.

## 1. Từ truy vấn khai báo đến kế hoạch vật lý

Xét truy vấn:

~~~sql
SELECT order_id, total
FROM orders
WHERE customer_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 20;
~~~

Truy vấn nói rằng cần lấy một số cột của đơn hàng, lọc theo khách hàng và trạng thái, sắp xếp mới nhất trước rồi giới hạn 20 hàng. Nó không nói engine phải đọc bảng từ đầu đến cuối hay dùng index.

Pipeline điển hình:

~~~text
SQL source
    |
    v
Parse and resolve names
    |
    v
Logical query plan
    |
    v
Rewrite and simplify
    |
    v
Physical plan alternatives
    |
    v
Cost estimation
    |
    v
Chosen physical plan
    |
    v
Execution
~~~

**Logical plan** mô tả các phép toán theo nghĩa dữ liệu: scan relation, filter, project columns, join, aggregate, sort và limit.

**Physical plan** chỉ rõ cách thực hiện: sequential scan, index scan, hash join, nested loop, sort, hash aggregate, parallel scan hoặc các operator cụ thể của engine.

Một logical filter có thể được thực hiện bằng cách kiểm tra từng hàng sau khi đọc bảng, hoặc bằng cách tìm các key phù hợp trong index. Hai kế hoạch có thể trả cùng kết quả nhưng có chi phí rất khác nhau.

### 1.1. Optimizer không tối ưu theo câu chữ SQL

Thứ tự viết predicate hoặc thứ tự liệt kê bảng không nhất thiết quyết định thứ tự thực thi. Optimizer có thể chuẩn hóa biểu thức, đổi thứ tự join, đẩy filter xuống nguồn dữ liệu hoặc chọn index dựa trên thống kê.

Người viết SQL mô tả yêu cầu và semantics. Optimizer chọn physical plan trong phạm vi các phép biến đổi được xem là tương đương.

### 1.2. Một kế hoạch có nhiều operator

Ví dụ minh họa:

~~~text
Limit 20
  |
  v
Index Scan using idx_orders_customer_status_created
  Index condition: customer_id = 42 AND status = 'PAID'
~~~

Một engine khác có thể chọn:

~~~text
Limit 20
  |
  v
Sort by created_at DESC
  |
  v
Filter status = 'PAID'
  |
  v
Index Scan using idx_orders_customer
~~~

Đây là sơ đồ khái niệm, không phải output cố định của một database. Kế hoạch thực tế phụ thuộc engine, schema, statistics, dữ liệu và phiên bản.

## 2. Đường truy cập dữ liệu (access path)

Access path là cách engine tìm và đọc các hàng cần thiết từ một nguồn dữ liệu.

### 2.1. Sequential scan

Sequential scan đọc lần lượt các page của bảng hoặc vùng dữ liệu được chọn, sau đó kiểm tra predicate trên từng hàng.

Phù hợp khi:

- Bảng nhỏ.
- Truy vấn cần phần lớn hàng.
- Predicate có độ chọn lọc thấp.
- Index không tồn tại hoặc không hữu ích.
- Đọc tuần tự rẻ hơn nhiều lần truy cập ngẫu nhiên.
- Engine có thể scan song song hiệu quả.

Ví dụ:

~~~sql
SELECT *
FROM events
WHERE event_date >= DATE '2026-01-01';
~~~

Nếu phần lớn bảng thuộc khoảng thời gian này, đọc tuần tự có thể rẻ hơn đi qua index rồi truy cập nhiều page của bảng.

Sequential scan không đồng nghĩa với kế hoạch kém. Với một truy vấn đọc gần như toàn bộ bảng, đây thường là lựa chọn hợp lý.

### 2.2. Index scan

Index scan đi qua index để tìm key phù hợp, sau đó có thể truy cập các row/page tương ứng trong bảng.

Phù hợp khi predicate chọn được một phần nhỏ dữ liệu và index hỗ trợ điều kiện.

Ví dụ:

~~~sql
CREATE INDEX idx_orders_customer
ON orders(customer_id);

SELECT order_id, total
FROM orders
WHERE customer_id = 42;
~~~

Nếu customer_id = 42 chỉ khớp ít hàng, index có thể giảm số page phải đọc.

Nhưng nếu customer_id = 42 khớp một tỷ lệ lớn của bảng, index scan có thể phải nhảy qua nhiều page. Sequential scan có thể rẻ hơn.

### 2.3. Index-only scan hoặc covering access

Một số engine có thể lấy tất cả cột truy vấn cần từ index mà không phải đọc lại row trong bảng, nếu index chứa đủ dữ liệu và các điều kiện về visibility/consistency của engine được thỏa.

Ví dụ theo cú pháp PostgreSQL:

~~~sql
CREATE INDEX idx_orders_customer_status
ON orders(customer_id, status)
INCLUDE (order_id, total);

SELECT order_id, total
FROM orders
WHERE customer_id = 42
  AND status = 'PAID';
~~~

Index chứa các key lọc và các cột cần trả về. Điều này có thể giảm truy cập heap/table.

Index-only scan không phải lúc nào cũng tránh hoàn toàn việc đọc bảng. Một số engine cần kiểm tra visibility hoặc trạng thái phiên bản hàng. Cú pháp INCLUDE và điều kiện index-only khác nhau theo hệ quản trị.

### 2.4. Bitmap access

Một số database dùng bitmap để biểu diễn tập row/page thỏa từng điều kiện rồi kết hợp chúng. Cách này có thể hữu ích khi nhiều index riêng lẻ cùng đóng góp vào truy vấn và số hàng phù hợp không quá ít cũng không quá nhiều.

Ví dụ về ý tưởng:

~~~text
Index scan on status
       |
       v
Bitmap A
                  \
                   AND / OR
                  /
Index scan on date
       |
       v
Bitmap B
       |
       v
Visit matching table pages
~~~

Bitmap giúp gom các vị trí cần đọc và có thể giảm việc truy cập cùng page nhiều lần. Chi tiết triển khai phụ thuộc engine.

### 2.5. Index scan không bảo đảm thứ tự kết quả

Ngay cả khi index lưu key theo thứ tự, truy vấn chỉ được bảo đảm thứ tự đầu ra khi semantics của truy vấn yêu cầu và engine có thể cung cấp thứ tự đó. Với SQL, cần ORDER BY để yêu cầu thứ tự kết quả.

Nếu không có ORDER BY, không nên dựa vào thứ tự tình cờ từ index scan, sequential scan hoặc parallel execution.

## 3. Các cấu trúc chỉ mục phổ biến

Index là cấu trúc phụ trợ giúp tìm dữ liệu nhanh hơn cho một số kiểu truy cập. Nó tăng tốc một số truy vấn nhưng tiêu tốn dung lượng và làm tăng chi phí ghi/cập nhật.

### 3.1. B-tree và B+ tree

B-tree family là cấu trúc phổ biến cho truy vấn equality và range. Nhiều database triển khai biến thể B+ tree, trong đó các key được tổ chức theo thứ tự và leaf pages hỗ trợ duyệt tuần tự.

Hỗ trợ tốt các dạng:

~~~sql
WHERE customer_id = 42
WHERE created_at >= TIMESTAMP '2026-01-01 00:00:00'
WHERE total BETWEEN 100 AND 500
ORDER BY created_at DESC
~~~

B-tree cũng có thể hỗ trợ tìm prefix của composite index theo quy tắc của engine.

Ưu điểm:

- Equality lookup.
- Range scan.
- Có thể hỗ trợ ORDER BY.
- Có thể hỗ trợ MIN/MAX hoặc merge join trong một số kế hoạch.
- Phù hợp với nhiều loại truy vấn OLTP.

### 3.2. Hash index

Hash index ánh xạ key qua hàm băm để hỗ trợ tìm kiếm equality.

~~~sql
WHERE session_token = 'abc123'
~~~

Hash index thường không hỗ trợ range scan hoặc thứ tự key như B-tree. Khả năng, giới hạn và tính năng crash recovery khác nhau giữa hệ quản trị; không nên giả định mọi database đều có hash index với cùng semantics hoặc hiệu năng.

### 3.3. Bitmap index

Bitmap index lưu thông tin membership theo bit. Có thể phù hợp với một số workload phân tích, nhất là khi cột có số lượng giá trị phân biệt thấp và truy vấn kết hợp nhiều điều kiện.

Ví dụ các thuộc tính:

- region.
- subscription_type.
- active_flag.

Bitmap index có thể rất gọn cho dữ liệu đọc nhiều. Tuy nhiên, việc cập nhật đồng thời và thường xuyên có thể khiến cấu trúc này không phù hợp với workload ghi cao. Hỗ trợ bitmap index và bitmap access path tùy engine.

### 3.4. Inverted index và full-text index

Inverted index ánh xạ một term sang danh sách document/record chứa term đó.

~~~text
"declarative" -> [doc-2, doc-8, doc-19]
"database"    -> [doc-1, doc-2, doc-8]
~~~

Phù hợp với:

- Full-text search.
- Tìm kiếm token.
- JSON/document containment trong một số engine.
- Array membership hoặc cấu trúc dữ liệu đa giá trị.
- Search engine.

Nó không thay thế B-tree cho mọi predicate. Truy vấn kết hợp full-text và filter có thể cần nhiều index hoặc một search engine riêng.

### 3.5. Spatial index

Spatial index hỗ trợ tìm kiếm theo vị trí, vùng hoặc quan hệ hình học. Một số engine dùng R-tree family, GiST hoặc cấu trúc tương tự.

Ví dụ:

~~~sql
SELECT id
FROM delivery_zones
WHERE ST_Contains(area, :point);
~~~

Index có thể nhanh chóng tìm các vùng ứng viên, sau đó engine vẫn cần kiểm tra predicate hình học chính xác. Một số index không gian dùng bounding box để lọc sơ bộ nên có thể tạo false positives cần recheck.

### 3.6. BRIN hoặc index theo vùng page

Một số hệ quản trị cung cấp index nhẹ dựa trên summary của các block/page range. BRIN trong PostgreSQL là ví dụ.

Phù hợp khi thứ tự vật lý của dữ liệu có tương quan với giá trị cột, ví dụ bảng sự kiện append theo thời gian. Index lưu min/max hoặc summary cho từng vùng, giúp bỏ qua block không thể chứa giá trị phù hợp.

BRIN nhỏ hơn nhiều B-tree trong một số workload nhưng không có cùng độ chính xác truy cập. Engine có thể phải đọc và recheck các block ứng viên.

### 3.7. Unique index

Unique index bảo vệ tính duy nhất của key và thường hỗ trợ lookup nhanh.

~~~sql
CREATE UNIQUE INDEX uq_users_email
ON users(email);
~~~

Unique constraint thường là một phần của hợp đồng dữ liệu. Không nên chỉ kiểm tra uniqueness ở application rồi tin rằng không có request đồng thời khác chèn cùng key. Database constraint là hàng rào cuối cùng bảo vệ tính nhất quán.

### 3.8. Partial hoặc filtered index

Partial index chỉ chứa các hàng thỏa một predicate:

~~~sql
CREATE INDEX idx_open_orders_customer
ON orders(customer_id, created_at)
WHERE status = 'OPEN';
~~~

Có thể nhỏ và hiệu quả khi một nhóm hàng được truy vấn thường xuyên. Optimizer chỉ dùng được khi có thể chứng minh predicate truy vấn tương thích với predicate của index theo quy tắc hệ quản trị.

### 3.9. Expression hoặc function-based index

Index có thể được xây trên biểu thức:

~~~sql
CREATE INDEX idx_users_lower_email
ON users(LOWER(email));
~~~

Truy vấn tương ứng:

~~~sql
SELECT id
FROM users
WHERE LOWER(email) = LOWER(:email);
~~~

Điều này hữu ích khi workload thường xuyên chuẩn hóa giá trị theo cùng biểu thức. Biểu thức, collation và semantics phải khớp với index definition theo quy tắc engine.

## 4. Composite index và thứ tự cột

Composite index chứa nhiều key column:

~~~sql
CREATE INDEX idx_orders_customer_status_date
ON orders(customer_id, status, created_at);
~~~

Với B-tree theo thứ tự key, quy tắc leftmost prefix thường rất quan trọng. Index này có thể hỗ trợ tốt:

~~~sql
WHERE customer_id = 42
~~~

hoặc:

~~~sql
WHERE customer_id = 42
  AND status = 'PAID'
~~~

và có thể hỗ trợ range/order trên created_at khi các cột đứng trước được ràng buộc phù hợp.

Nó thường không hiệu quả cho truy vấn chỉ lọc status mà không có customer_id, vì key được tổ chức theo customer_id trước. Optimizer và engine có thể có một số chiến lược bổ sung, nhưng không nên giả định composite index tự phục vụ mọi cột thành phần.

### 4.1. Equality, range và ordering

Một nguyên tắc thiết kế thường gặp là đặt các cột equality quan trọng trước, rồi đến cột range hoặc ordering, nhưng phải kiểm tra workload cụ thể.

Ví dụ:

~~~sql
SELECT order_id, total
FROM orders
WHERE customer_id = 42
  AND status = 'PAID'
  AND created_at >= :start_time
ORDER BY created_at DESC;
~~~

Index:

~~~sql
CREATE INDEX idx_orders_customer_status_created
ON orders(customer_id, status, created_at DESC)
INCLUDE (order_id, total);
~~~

có thể hỗ trợ lọc theo customer/status, range trên created_at, thứ tự và projection. Index không bảo đảm plan sẽ dùng nó; optimizer so sánh chi phí với các lựa chọn khác.

### 4.2. Không tạo index theo từng truy vấn riêng lẻ một cách máy móc

Nhiều index gần giống nhau có thể tăng dung lượng và write amplification. Nên xem workload tổng thể:

- Truy vấn nào chạy thường xuyên?
- Truy vấn nào có latency quan trọng?
- Cột nào thường được kết hợp?
- Dữ liệu phân bố thế nào?
- Tần suất INSERT/UPDATE/DELETE?
- Index nào trùng lặp hoặc ít được dùng?
- Có yêu cầu uniqueness hoặc foreign key không?

Một index tốt cho một truy vấn hiếm có thể làm chậm toàn bộ workload ghi.

## 5. Selectivity, cardinality và thống kê

Optimizer cần ước lượng số hàng sẽ đi qua từng operator. Thống kê giúp nó dự đoán độ chọn lọc và cardinality.

**Selectivity** là tỷ lệ hàng dự kiến thỏa predicate. **Cardinality** là số hàng ước lượng hoặc thực tế tại một bước của plan.

Ví dụ bảng có 10 triệu hàng:

- customer_id = 42 khớp 20 hàng: selectivity rất thấp.
- status = 'PAID' khớp 7 triệu hàng: selectivity cao.
- created_at trong một ngày khớp 50 nghìn hàng: mức trung gian.

Ở đây selectivity được dùng theo nghĩa tỷ lệ hàng thỏa predicate: tỷ lệ càng thấp thì predicate càng có tính chọn lọc cao. Vì vậy, index có thể rất hữu ích cho điều kiện đầu, nhưng không nhất thiết cho điều kiện status nếu nó khớp phần lớn bảng.

### 5.1. Các loại thống kê

Database có thể duy trì:

- Số hàng ước lượng.
- Số page.
- Số giá trị phân biệt (NDV).
- Histogram phân bố giá trị.
- Most-common values.
- Null fraction.
- Correlation giữa thứ tự key và vị trí vật lý.
- Extended/multicolumn statistics trong một số engine.

Các thống kê giúp optimizer dự đoán số hàng và chi phí của từng kế hoạch.

### 5.2. Tương quan giữa các cột

Giả sử status = 'PAID' thường xuất hiện ở các khách hàng lớn. Nếu optimizer giả định customer_id và status độc lập, nó có thể ước lượng sai số hàng thỏa cả hai điều kiện.

Sai cardinality có thể dẫn đến:

- Chọn nested loop trong khi inner side lớn.
- Chọn hash join quá lớn.
- Cấp memory không phù hợp.
- Chọn sai index.
- Sort hoặc materialize quá nhiều dữ liệu.

Một số engine hỗ trợ extended statistics hoặc multi-column histograms để mô tả tương quan này.

### 5.3. Statistics có thể cũ

Sau khi dữ liệu thay đổi lớn, thống kê cũ có thể không còn đại diện. Khi đó optimizer có thể chọn plan kém.

Cần hiểu cơ chế auto-analyze, statistics sampling và lệnh cập nhật statistics của engine cụ thể. Không nên chạy lệnh analyze thủ công theo thói quen mà không xem chính sách vận hành.

### 5.4. Skew và parameter sensitivity

Một tham số có thể khớp rất ít hàng trong một lần gọi nhưng khớp phần lớn bảng trong lần khác.

Ví dụ:

~~~sql
SELECT *
FROM events
WHERE tenant_id = :tenant_id;
~~~

Tenant nhỏ có vài trăm event; tenant lớn có hàng triệu event. Một plan tối ưu cho tenant nhỏ có thể tệ với tenant lớn.

Một số engine dùng parameter sniffing, bind peeking hoặc plan cache. Khi phân bố tham số lệch mạnh, cần xem plan theo nhiều giá trị đại diện và cơ chế plan stability của engine.

## 6. Cost model: optimizer ước lượng điều gì?

Cost model gán chi phí ước lượng cho operator và plan. Mục tiêu không phải luôn chọn ít phép toán nhất, mà là chọn kế hoạch có chi phí dự kiến thấp theo mô hình engine.

Các yếu tố thường gồm:

- Số page đọc/ghi.
- Sequential I/O và random I/O.
- CPU để lọc, so sánh, hash hoặc sort.
- Số hàng trung gian.
- Bộ nhớ và spill ra disk.
- Network transfer trong hệ phân tán.
- Chi phí khởi tạo operator.
- Khả năng song song.
- Cache residency và đặc tính storage.

### 6.1. Startup cost và total cost

Một số operator có startup cost cao nhưng total cost thấp khi xử lý nhiều hàng. Ví dụ sort thường cần đọc nhiều input trước khi trả hàng đầu tiên; index scan có thể trả một vài hàng sớm.

Với truy vấn LIMIT nhỏ, startup latency có thể quan trọng. Với batch query đọc toàn bộ dữ liệu, total cost thường quan trọng hơn.

### 6.2. Cost là ước lượng, không phải thời gian thực tế

Cost units thường là đơn vị nội bộ để so sánh plan, không phải milliseconds. Hai plan có cost thấp hơn chưa chắc luôn chạy nhanh hơn trong mọi điều kiện cache, concurrency hoặc storage.

Hãy dùng EXPLAIN để hiểu dự đoán và đo execution thực tế bằng công cụ phù hợp.

### 6.3. Không có ngưỡng index cố định cho mọi database

Không thể kết luận rằng index luôn tốt khi predicate trả về dưới 5% hoặc 10% hàng. Điểm hòa vốn phụ thuộc:

- Row width.
- Clustering/correlation.
- Page size.
- Cache.
- Random I/O cost.
- Table size.
- Index depth.
- Parallel scan.
- Storage hardware.
- Visibility checks và MVCC.

Hãy coi selectivity là một yếu tố của cost model, không phải quy tắc phần trăm phổ quát.

## 7. Chọn thuật toán JOIN

Join kết hợp các hàng từ hai nguồn theo điều kiện. Cùng một logical join có thể được thực hiện bằng nhiều physical algorithm.

### 7.1. Nested-loop join

Với mỗi hàng bên ngoài, engine tìm hàng phù hợp ở phía trong.

~~~text
for each row in outer:
    find matching rows in inner
    emit joined rows
~~~

Phù hợp khi:

- Outer side nhỏ.
- Inner side có index phù hợp.
- Điều kiện join là equality hoặc lookup có thể dùng index.
- Truy vấn cần trả kết quả sớm.

Nếu outer có nhiều hàng và inner phải scan lại toàn bộ mỗi lần, chi phí có thể rất lớn.

Ví dụ:

~~~sql
SELECT o.order_id, c.name
FROM orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.order_id = 1001;
~~~

Nếu chỉ có một vài order và customers.id là unique index, nested loop có thể rất hiệu quả.

### 7.2. Hash join

Hash join thường xây hash table từ một phía, sau đó scan phía còn lại để tìm key khớp.

~~~text
Build hash table from smaller input
              |
              v
Scan larger input
              |
              v
Probe hash table
              |
              v
Emit matches
~~~

Phù hợp với equality join khi hai input đủ lớn và không có index lookup phù hợp.

Đánh đổi:

- Cần memory để giữ hash table.
- Nếu vượt memory budget có thể spill ra disk.
- Thường không tự cung cấp thứ tự kết quả.
- Có thể rất hiệu quả với batch joins.

### 7.3. Merge join

Merge join cần hai input được sắp xếp theo join key. Engine tiến qua hai dãy theo thứ tự và ghép các key tương ứng.

~~~text
Sorted left input  ----\
                        > Merge by key
Sorted right input ----/
~~~

Phù hợp khi:

- Input đã có thứ tự từ index hoặc operator trước.
- Sort cost chấp nhận được.
- Join key có ordering semantics phù hợp.
- Dữ liệu lớn và có thể duyệt tuần tự.

Nếu cả hai input chưa được sắp xếp, chi phí sort có thể làm merge join kém hấp dẫn.

### 7.4. So sánh join algorithms

| Thuật toán | Thường phù hợp | Chi phí/rủi ro chính |
|---|---|---|
| Nested loop | Outer nhỏ, inner có index | Lặp lookup nhiều lần |
| Hash join | Equality join, input lớn | Memory, hash build, spill |
| Merge join | Input đã sorted hoặc sort rẻ | Sort và yêu cầu ordering |
| Index nested loop | Lookup theo key có index | Nhiều random access nếu outer lớn |

Không có thuật toán join tốt nhất cho mọi truy vấn. Optimizer chọn dựa trên cardinality, index, memory và cost model.

### 7.5. Join order cũng quan trọng

Với nhiều bảng, số cách sắp xếp join tăng nhanh. Chọn bảng nhỏ hoặc selective relation sớm có thể giảm kích thước intermediate results, nhưng thứ tự tối ưu phụ thuộc điều kiện join và cardinality.

Một sai lệch lớn trong row estimates có thể khiến optimizer chọn join order kém. Vì vậy, statistics và EXPLAIN rất quan trọng.

## 8. Sort, LIMIT và top-N

ORDER BY yêu cầu sắp xếp kết quả theo semantics đã khai báo. Nếu không có index phù hợp hoặc thứ tự từ operator trước, engine có thể thực hiện sort.

### 8.1. Full sort

Full sort thường cần thu thập input, sắp xếp rồi trả kết quả. Với lượng dữ liệu lớn, sort có thể dùng bộ nhớ hoặc spill ra disk.

### 8.2. Top-N optimization

Với:

~~~sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC
LIMIT 20;
~~~

engine có thể dùng thuật toán top-N để giữ một tập ứng viên giới hạn thay vì sắp xếp toàn bộ input, tùy implementation.

Nếu có index phù hợp theo created_at DESC, engine có thể đọc 20 hàng đầu trực tiếp. Tuy nhiên, khi có filter khác hoặc join, thứ tự thực thi có thể phức tạp hơn.

### 8.3. LIMIT không thay thế ORDER BY

~~~sql
SELECT *
FROM orders
LIMIT 20;
~~~

không xác định 20 hàng nào theo một thứ tự nghiệp vụ. Engine có thể trả các hàng khác nhau khi plan, parallelism hoặc dữ liệu thay đổi.

Nếu cần 20 hàng mới nhất, phải viết ORDER BY với tie-breaker ổn định:

~~~sql
SELECT *
FROM orders
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
~~~

### 8.4. Pagination bằng OFFSET và keyset

OFFSET lớn có thể buộc engine bỏ qua nhiều hàng trước khi trả trang tiếp theo.

~~~sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC, order_id DESC
LIMIT 50 OFFSET 50000;
~~~

Keyset pagination dùng giá trị cuối trang trước để tìm tiếp:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE (created_at, order_id) < (:last_created_at, :last_order_id)
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
~~~

Cú pháp row comparison và cách tối ưu tùy engine. Cần index phù hợp và khóa sắp xếp tạo thứ tự toàn phần. Keyset thường ổn định và hiệu quả hơn với trang sâu, nhưng không hỗ trợ nhảy tùy ý tới trang bất kỳ dễ dàng như OFFSET.

## 9. Aggregation và lựa chọn thuật toán

GROUP BY, DISTINCT, COUNT và SUM có thể được thực hiện bằng nhiều chiến lược.

### 9.1. Hash aggregate

Engine xây hash table theo group key rồi cập nhật aggregate state cho từng hàng.

Phù hợp khi:

- Input không có thứ tự theo group key.
- Hash table vừa memory budget.
- Có thể xử lý một pass.

Nếu có nhiều group hoặc group key lớn, hash table có thể spill hoặc dùng nhiều memory.

### 9.2. Sort-based hoặc stream aggregate

Nếu input đã được sắp xếp theo group key, engine có thể xử lý từng nhóm liên tiếp và chỉ giữ state của nhóm hiện tại.

Có thể tận dụng index order hoặc sort operator trước đó. Nếu phải sort toàn bộ input chỉ để aggregate, chi phí sort cần được tính.

### 9.3. DISTINCT

DISTINCT có thể dùng hash hoặc sort để loại trùng. Cách chọn phụ thuộc cardinality, memory, ordering và engine.

### 9.4. Partial aggregation

Trong parallel/distributed execution, mỗi worker có thể tính aggregate cục bộ rồi combine. Phép aggregate cần có cách combine đúng semantics; floating-point rounding, DISTINCT và ordered aggregates có thể cần xử lý đặc biệt.

## 10. Predicate sargability và cách viết truy vấn thân thiện với index

Sargable predicate là predicate có hình thức cho phép engine sử dụng index hoặc access method hiệu quả. Không phải mọi biểu thức đều sargable trong mọi engine.

### 10.1. Tránh bọc cột bằng function khi không có expression index phù hợp

Có thể khó dùng index B-tree thông thường cho:

~~~sql
WHERE LOWER(email) = 'linh@example.com'
~~~

nếu index chỉ được tạo trên email. Có thể tạo expression index phù hợp hoặc lưu giá trị canonicalized theo thiết kế dữ liệu.

### 10.2. So sánh cùng kiểu dữ liệu

Ép kiểu ngầm trên cột có thể làm index khó sử dụng hoặc thay đổi semantics. Hãy dùng parameter có kiểu phù hợp và kiểm tra plan của engine.

### 10.3. Prefix search và leading wildcard

Điều kiện:

~~~sql
WHERE name LIKE 'Ada%'
~~~

có thể tận dụng một số B-tree/collation/operator class nhất định.

Trong khi:

~~~sql
WHERE name LIKE '%Ada%'
~~~

thường không thể dùng B-tree prefix lookup thông thường. Có thể cần full-text, trigram hoặc search index tùy yêu cầu và database.

### 10.4. Range nửa mở cho timestamp

Thay vì áp dụng function lấy ngày trên cột:

~~~sql
WHERE DATE(created_at) = DATE '2026-12-01'
~~~

có thể dùng khoảng nửa mở:

~~~sql
WHERE created_at >= TIMESTAMP '2026-12-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-12-02 00:00:00'
~~~

Cách này thường thân thiện với index range và tránh một số vấn đề về precision. Cần xác định timezone và quy tắc chuyển ngày rõ ràng.

### 10.5. OR và nhiều predicate

Một số engine có thể kết hợp nhiều index hoặc biến đổi OR thành nhiều nhánh. Nhưng không phải mọi OR đều được tối ưu như nhau. Nếu logic cho phép, UNION ALL hoặc query rewrite có thể tạo plan tốt hơn, nhưng phải kiểm tra duplicates và semantics.

### 10.6. Đừng hy sinh readability để đoán optimizer

Viết predicate rõ ràng, dùng parameterized query và giữ đúng semantics. Chỉ rewrite khi execution plan và benchmark cho thấy vấn đề cụ thể. Optimizer thay đổi theo phiên bản và statistics.

## 11. Index có chi phí: write amplification và vận hành

Mỗi index là một cấu trúc cần duy trì khi dữ liệu thay đổi.

INSERT có thể phải thêm entry vào nhiều index. UPDATE cột được index có thể cần sửa entry. DELETE cần đánh dấu hoặc xóa entry theo cơ chế engine.

Hệ quả:

- Ghi chậm hơn.
- Transaction giữ lock hoặc latch lâu hơn.
- Tốn disk và cache.
- Tăng chi phí backup/replication.
- Tăng maintenance và vacuum/rebuild tùy engine.
- Có thể gây page split hoặc fragmentation.
- Index ít dùng vẫn tiêu tốn tài nguyên.

### 11.1. Index không thay thế constraint và transaction

Index có thể hỗ trợ unique constraint, nhưng tính đúng đắn vẫn phụ thuộc database enforcement. Kiểm tra trước ở application không đủ để bảo vệ uniqueness dưới concurrency.

### 11.2. Online index build và migration

Tạo index trên bảng lớn có thể ảnh hưởng workload. Một số engine hỗ trợ concurrent/online index creation với giới hạn riêng. Cần xem lock behavior, disk headroom, replication lag và rollback plan.

### 11.3. Theo dõi index usage

Có thể xem thống kê index scans, số lần đọc, dung lượng và index trùng lặp. Nhưng số lần dùng thấp không tự động có nghĩa index vô ích: index có thể phục vụ constraint, query hiếm nhưng quan trọng hoặc workload theo mùa.

## 12. Đọc execution plan bằng EXPLAIN

EXPLAIN cho biết engine dự kiến hoặc đã thực hiện những operator nào.

Ví dụ cú pháp PostgreSQL:

~~~sql
EXPLAIN
SELECT order_id, total
FROM orders
WHERE customer_id = 42
  AND status = 'PAID';
~~~

EXPLAIN ANALYZE thực thi truy vấn và báo số liệu thực tế:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, total
FROM orders
WHERE customer_id = 42
  AND status = 'PAID';
~~~

Tên option và format khác nhau theo database.

### 12.1. Những thông tin cần đọc

- Scan type: sequential, index, index-only, bitmap.
- Join type: nested loop, hash, merge.
- Estimated rows và actual rows.
- Loops.
- Filter và rows removed.
- Sort method và memory/spill.
- Hash buckets/batches.
- Buffer hits/reads.
- Planning time và execution time.
- Parallel workers.
- Predicate được áp dụng ở đâu.

### 12.2. So sánh estimated rows với actual rows

Nếu estimated rows là 100 nhưng actual rows là 500.000, optimizer đã đánh giá sai cardinality rất lớn. Điều này có thể giải thích tại sao join hoặc access path kém.

Hãy tìm node đầu tiên có sai lệch đáng kể, rồi xem statistics, skew, correlation, parameter values và predicate semantics.

### 12.3. EXPLAIN ANALYZE có thể thực thi câu lệnh

Với SELECT, nó thực sự chạy truy vấn. Với một số hệ quản trị, EXPLAIN ANALYZE cho INSERT/UPDATE/DELETE cũng thực thi DML. Dùng transaction rollback hoặc môi trường an toàn khi cần đo thao tác ghi; không chạy lệnh thay đổi dữ liệu trên production chỉ để xem plan nếu chưa hiểu tác động.

### 12.4. Plan thay đổi theo dữ liệu và tham số

Plan được cache có thể không phản ánh mọi tham số. Plan cũng có thể thay đổi sau analyze, vacuum, upgrade hoặc khi dữ liệu tăng. Không nên chỉ chụp một plan cho một input rồi kết luận chung.

## 13. Ví dụ thiết kế index cho workload đơn hàng

Giả sử workload thường xuyên:

1. Tìm đơn theo customer và trạng thái.
2. Lấy 20 đơn mới nhất của customer.
3. Đếm đơn theo trạng thái trong một khoảng ngày.
4. Cập nhật trạng thái đơn.

Truy vấn chính:

~~~sql
SELECT order_id, total, created_at
FROM orders
WHERE customer_id = :customer_id
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 20;
~~~

Một index ứng viên:

~~~sql
CREATE INDEX idx_orders_customer_status_created
ON orders(customer_id, status, created_at DESC)
INCLUDE (order_id, total);
~~~

Phân tích:

- customer_id và status là equality predicates.
- created_at phục vụ range/order sau hai key equality.
- order_id và total có thể giúp covering access nếu engine hỗ trợ.
- Index có thêm chi phí ghi và dung lượng.
- Nếu truy vấn trả nhiều hàng hoặc bảng nhỏ, optimizer vẫn có thể chọn scan khác.

Truy vấn tổng hợp:

~~~sql
SELECT status, COUNT(*)
FROM orders
WHERE created_at >= :from_time
  AND created_at < :to_time
GROUP BY status;
~~~

Index theo created_at có thể hỗ trợ range scan. Nhưng nếu khoảng thời gian bao phủ phần lớn bảng, sequential scan cộng hash aggregate có thể rẻ hơn.

Không thể chọn index chỉ từ tên cột. Phải đo với phân bố và tần suất thực tế.

## 14. Từ SQL đến Java Stream và cấu trúc dữ liệu trong bộ nhớ

Java Stream cung cấp cách mô tả pipeline trên dữ liệu đã có trong JVM. Khác database, Stream API không tự cung cấp query optimizer dựa trên statistics và index catalog của một database.

Ví dụ:

~~~java
List<Order> result = orders.stream()
    .filter(order -> order.customerId().equals(customerId))
    .filter(order -> order.status() == Status.PAID)
    .sorted(Comparator.comparing(Order::createdAt).reversed())
    .limit(20)
    .toList();
~~~

Pipeline mô tả filter, sort và limit. Nếu orders là một List thông thường, việc filter thường duyệt các phần tử. sorted có thể cần lưu và sắp xếp dữ liệu trước khi trả kết quả.

### 14.1. Chọn cấu trúc dữ liệu phù hợp

Nếu workload thường xuyên lookup theo customerId, có thể xây map:

~~~java
Map<CustomerId, List<Order>> ordersByCustomer;
~~~

Nếu cần lookup theo key có thứ tự hoặc range, TreeMap/NavigableMap có thể phù hợp hơn HashMap.

| Cấu trúc | Lookup điển hình | Hữu ích khi |
|---|---|---|
| ArrayList | O(n) theo giá trị; O(1) theo index | Duyệt tuần tự, truy cập vị trí |
| HashMap | O(1) trung bình theo key | Equality lookup |
| TreeMap | O(log n) theo key | Ordered lookup, range |
| HashSet | O(1) trung bình membership | Kiểm tra tồn tại |
| TreeSet | O(log n) membership | Membership và range có thứ tự |
| Specialized index | Phụ thuộc cấu trúc | Search, spatial hoặc domain-specific |

Độ phức tạp là mô hình trung bình/điển hình, không phải cam kết thời gian thực. Hash collision, memory locality, comparator cost và kích thước dữ liệu đều ảnh hưởng hiệu năng.

### 14.2. Index trong bộ nhớ có chi phí cập nhật

Duy trì Map hoặc TreeMap song song với List có thể làm đọc nhanh hơn nhưng phải cập nhật đồng bộ khi thêm, sửa hoặc xóa Order. Nếu có nhiều nguồn mutation, cấu trúc phụ có thể stale hoặc không nhất quán.

### 14.3. Parallel Stream không thay thế index

Parallel stream có thể chia công việc trên dữ liệu đã có, nhưng không tự giảm số phần tử phải duyệt nếu không có access path thích hợp. Parallel scan vẫn có thể tốn nhiều CPU và memory hơn một lookup bằng index.

Hãy chọn cấu trúc dữ liệu trước, rồi xem parallelism có giúp workload còn lại hay không.

## 15. Constraint solver cũng chọn cấu trúc và heuristic vật lý

Trong constraint solving, người dùng khai báo biến, domain và constraint. Solver chọn chiến lược để tìm nghiệm: variable ordering, value ordering, propagation và search heuristics.

Các lựa chọn như:

- Chọn biến có domain nhỏ nhất trước.
- Chọn constraint có sức lan truyền mạnh.
- Dùng watched literals trong SAT solver.
- Duy trì bounds hoặc domain indexes.
- Cache kết quả propagation.

là quyết định thực thi của solver, không làm thay đổi tập nghiệm nếu implementation đúng semantics.

Tuy nhiên, heuristic có thể ảnh hưởng mạnh đến thời gian tìm nghiệm và nghiệm đầu tiên được trả về. Khi có nhiều nghiệm, nếu contract không quy định thứ tự hoặc tối ưu, không nên dựa vào một nghiệm cụ thể tình cờ xuất hiện.

Tương tự database optimizer, solver cần cân bằng chi phí tìm kiếm và chất lượng heuristic theo đặc điểm model.

## 16. DSL và desired state: tách đặc tả khỏi lựa chọn vật lý

Một query DSL có thể cho người dùng viết:

~~~text
from orders
where customerId == 42 and status == PAID
select orderId, total
order by createdAt desc
limit 20
~~~

Compiler chuyển DSL thành logical plan. Query engine chọn index, join algorithm, sort hoặc scan.

Một DSL desired-state có thể khai báo:

~~~yaml
service:
  replicas: 3
  image: catalog-api:2.4.1
  resources:
    cpu: 500m
    memory: 512Mi
~~~

Controller chọn cách tạo hoặc cập nhật resource để đạt trạng thái mong muốn. Người dùng không chỉ định từng API call hoặc thứ tự nội bộ của controller.

Cả hai đều tách ý định khỏi cơ chế thực thi, nhưng mục tiêu khác nhau:

- Query engine tối ưu đường đọc và tính toán dữ liệu.
- Desired-state controller tối ưu và điều phối việc hội tụ trạng thái.
- Constraint solver tìm cấu hình thỏa điều kiện.
- Java Stream thực thi pipeline trên nguồn dữ liệu trong bộ nhớ.

Không nên áp dụng khái niệm index database trực tiếp cho mọi DSL. Một DSL có thể dùng catalog, cache, precomputed lookup hoặc specialized data structure tùy engine.

## 17. Vì sao optimizer đôi khi chọn plan không tốt?

Optimizer dựa trên thông tin có sẵn và mô hình chi phí. Plan sai có thể xuất phát từ:

- Statistics stale.
- Skew hoặc correlation không được mô tả.
- Parameter sensitivity.
- Cardinality estimate sai.
- Cost constants không phản ánh storage thực tế.
- Memory grant không đủ.
- Concurrent workload làm cache hoặc I/O thay đổi.
- Function hoặc expression khó ước lượng selectivity.
- Query rewrite làm mất cơ hội pushdown.
- Engine version hoặc optimizer settings khác nhau.

Khi gặp query chậm, đừng vội thêm index. Trước hết xác định operator tốn thời gian, row estimate sai ở đâu, có spill hoặc random I/O không, và index có thực sự là bottleneck.

## 18. Quy trình tối ưu truy cập dữ liệu

1. **Xác định workload.** Liệt kê query, tần suất, latency mục tiêu, tỷ lệ đọc/ghi và kích thước dữ liệu.
2. **Xác định semantics.** Kiểm tra predicate, ordering, duplicates, NULL và pagination có đúng yêu cầu không.
3. **Đo baseline.** Lấy execution plan, actual rows, buffers, latency và throughput.
4. **Kiểm tra statistics.** Xem row count, NDV, skew, correlation và độ mới của statistics.
5. **Xác định access path.** Sequential scan, index scan, index-only, bitmap hoặc partition pruning.
6. **Thiết kế index theo workload.** Chọn key order, covering columns, partial/expression index nếu phù hợp.
7. **Kiểm tra join/sort/aggregate.** So sánh nested loop, hash, merge, sort và hash/stream aggregate.
8. **Đo chi phí ghi.** Xác nhận index mới không làm write latency hoặc storage vượt giới hạn.
9. **Thử nhiều tham số.** Bao gồm tenant nhỏ/lớn, giá trị phổ biến/hiếm và khoảng thời gian rộng/hẹp.
10. **Kiểm thử sau thay đổi.** So sánh plan và số liệu với baseline trên dữ liệu đại diện.
11. **Theo dõi production.** Quan sát p50/p95/p99, rows examined, buffer reads, lock waits, spill và index usage.
12. **Loại bỏ index không cần thiết có kiểm soát.** Kiểm tra constraint, query hiếm và chu kỳ workload trước khi drop.

## 19. Benchmark đúng cách

Một phép đo đơn lẻ có thể gây hiểu nhầm do cache, warm-up, concurrency hoặc dữ liệu không đại diện.

Nên:

- Dùng dataset gần production về số lượng và phân bố.
- Chạy nhiều lần và báo median/percentiles.
- Tách cold-cache và warm-cache khi phù hợp.
- Giữ concurrency tương đương.
- Đo cả throughput và tail latency.
- Ghi nhận CPU, memory, I/O và network.
- Đo write workload khi thêm index.
- Dùng tham số đại diện, không chỉ một giá trị.
- Kiểm tra plan trước và sau khi statistics thay đổi.
- Tránh benchmark trên production nếu gây tải hoặc rủi ro.

Một index có thể giảm latency của một query nhưng làm giảm throughput tổng thể vì mỗi write phải cập nhật thêm index.

## 20. Các sai lầm thường gặp

### 20.1. Nghĩ rằng có index thì optimizer luôn dùng

Index scan có thể đắt hơn sequential scan khi nhiều hàng phù hợp hoặc dữ liệu phân tán trên nhiều page.

### 20.2. Tạo index cho mọi cột

Index tiêu tốn storage và làm chậm INSERT/UPDATE/DELETE. Chọn index theo workload và constraint.

### 20.3. Bỏ qua thứ tự cột composite index

Index có key order cụ thể. Truy vấn chỉ lọc cột phía sau có thể không tận dụng được prefix như mong đợi.

### 20.4. Dùng EXPLAIN mà không xem actual rows

Estimate có thể sai lớn. Hãy so sánh estimated và actual rows, loops, buffers và spill.

### 20.5. Tin vào thứ tự ngầm định

Index scan hoặc parallel scan không thay thế ORDER BY. LIMIT không có ORDER BY không xác định hàng nào được trả.

### 20.6. Chỉ benchmark một tham số

Skew và parameter sensitivity có thể khiến cùng query có nhiều plan và latency khác nhau.

### 20.7. Thêm index nhưng không đo write cost

Một workload ghi cao có thể bị chậm đáng kể khi có quá nhiều index.

### 20.8. Nhầm tối ưu logical với physical

Viết lại SQL cho ngắn hơn không nhất thiết tạo physical plan tốt hơn. Cần xem plan và đo thực tế.

## 21. Checklist review index và physical plan

- [ ] Truy vấn có semantics đúng về filter, NULL, duplicates và ordering.
- [ ] Có baseline execution plan và số đo thực tế.
- [ ] Statistics phản ánh dữ liệu hiện tại.
- [ ] Estimated rows gần actual rows ở các operator quan trọng.
- [ ] Access path phù hợp với selectivity và số page cần đọc.
- [ ] Composite index có thứ tự key phù hợp với predicate/order.
- [ ] Covering columns thực sự phục vụ workload cần thiết.
- [ ] Index không trùng lặp hoặc gây write amplification quá mức.
- [ ] Join algorithm phù hợp với cardinality và index.
- [ ] Sort, hash aggregate và spill được kiểm tra.
- [ ] LIMIT có ORDER BY ổn định nếu yêu cầu thứ tự.
- [ ] Pagination phù hợp với quy mô và cách truy cập trang.
- [ ] Query được kiểm thử với tham số phổ biến và hiếm.
- [ ] Write latency, storage và maintenance được đo.
- [ ] Plan và latency được theo dõi sau triển khai.

## 22. Nguyên tắc ghi nhớ

Index là cấu trúc phụ giúp tìm dữ liệu theo những access pattern cụ thể. Nó không tự làm mọi truy vấn nhanh hơn và luôn có chi phí lưu trữ, cập nhật và bảo trì. Optimizer dùng statistics và cost model để chọn sequential scan, index access, join algorithm, sort hoặc aggregate strategy phù hợp với dữ liệu và workload.

**Tối ưu hóa thực thi bắt đầu bằng việc hiểu workload và execution plan.** Hãy thiết kế index theo predicate, ordering và projection thực tế; kiểm tra selectivity, cardinality và statistics; so sánh estimated với actual rows; đo cả chi phí đọc lẫn ghi. Giữ semantics của truy vấn làm chuẩn, rồi mới đánh giá physical plan có thực sự tốt hơn hay không.
