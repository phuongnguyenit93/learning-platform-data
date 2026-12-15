# Đọc kế hoạch thực thi ở mức nhập môn trước khi tối ưu

Một trang quản trị hiển thị danh sách đơn hàng trong vài giây. Câu SQL ngắn: lọc đơn theo khách hàng, sắp xếp theo ngày tạo rồi lấy 20 dòng mới nhất. Nhóm phát triển đã thêm một chỉ mục nhưng màn hình vẫn chậm. Một người khác đề nghị thêm tiếp vài chỉ mục nữa.

Trước khi thay đổi cấu trúc dữ liệu, cần trả lời: DBMS đang đọc bao nhiêu hàng để tìm 20 hàng cần thiết? Có dùng chỉ mục không? Có bước sắp xếp hoặc nối bảng tốn kém không? Ước lượng số hàng có sát thực tế không? Thời gian chậm nằm ở truy vấn, chờ khóa, đọc đĩa, truyền dữ liệu hay xử lý phía ứng dụng?

**Kế hoạch thực thi (execution plan)** mô tả cách DBMS dự định hoặc đã thực hiện một câu truy vấn. Nó cho thấy các bước như scan, seek, join, sort và aggregate, cùng ước lượng chi phí hoặc số liệu thực tế tùy công cụ.

Bài học thuộc chương **Chỉ mục** của module **DATABASE_FUNDAMENTALS**. Mục tiêu là xây nền tảng đọc kế hoạch thực thi trước khi tối ưu: hiểu cây kế hoạch, nhận diện các toán tử thường gặp, so sánh estimated và actual rows, biết khi nào chỉ mục hữu ích và khi nào quét tuần tự là hợp lý. Ví dụ đối chiếu PostgreSQL, MySQL, SQL Server, SQLite và Oracle.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích kế hoạch thực thi dùng để làm gì và vì sao cùng câu SQL có thể có kế hoạch khác nhau.
- Phân biệt estimated plan với actual plan.
- Đọc cấu trúc cây kế hoạch từ scan, filter, join, sort đến aggregate.
- Hiểu ý nghĩa nhập môn của cost, rows, width, actual time, loops và buffer statistics.
- Nhận diện sequential/table scan, index scan, index seek, bitmap scan và index-only access.
- Phân biệt Nested Loop, Hash Join và Merge Join.
- Nhận biết ước lượng sai số hàng, sort/hash spill, đọc quá nhiều hàng và chỉ mục không phù hợp.
- Dùng EXPLAIN hoặc công cụ tương đương an toàn, hiểu rằng một số chế độ thực sự chạy câu truy vấn.
- Thực hiện quy trình đo trước, đọc kế hoạch, thay đổi một yếu tố và đo lại.

## 2. Kế hoạch thực thi là gì?

### 2.1. DBMS không chạy SQL theo đúng thứ tự viết

SQL là ngôn ngữ khai báo. Người viết mô tả kết quả mong muốn, còn DBMS quyết định cách lấy dữ liệu và kết hợp các bước.

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 101
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
FETCH FIRST 20 ROWS ONLY;
```

Về mặt logic, truy vấn chọn các hàng trong bảng orders, lọc khách hàng và trạng thái, sắp xếp theo ngày/ID giảm dần rồi trả tối đa 20 hàng. Nhưng DBMS có thể quét toàn bảng, dùng index theo customer_id, dùng index ghép theo customer_id/status/date, hoặc đọc index rồi tra bảng để lấy cột còn thiếu.

Các phương án có cùng mục tiêu kết quả nhưng chi phí và thời gian khác nhau. Optimizer cần chọn một phương án phù hợp với dữ liệu, thống kê, index, tham số và cấu hình.

### 2.2. Optimizer chọn kế hoạch

**Query optimizer** phân tích câu SQL, lược đồ, chỉ mục, thống kê dữ liệu, ràng buộc và tham số để chọn kế hoạch.

```mermaid
flowchart TD
    A["Câu SQL và tham số"] --> B["Parse và kiểm tra"]
    B --> C["Rewrite / chuẩn hóa"]
    C --> D["Optimizer"]
    E["Schema, index, constraint"] --> D
    F["Statistics về dữ liệu"] --> D
    D --> G["Execution plan"]
    G --> H["Executor đọc/ghi dữ liệu"]
    H --> I["Kết quả truy vấn"]
```

Optimizer thường so sánh các phương án theo mô hình chi phí. Nó không nhất thiết chạy thử mọi kế hoạch có thể; thuật toán tìm kiếm và số phương án phụ thuộc DBMS.

### 2.3. Kế hoạch có thể thay đổi

Cùng câu SQL có thể nhận kế hoạch khác khi số hàng hoặc phân bố dữ liệu thay đổi, statistics được cập nhật, index được thêm/xóa, tham số có độ chọn lọc khác nhau, DBMS được nâng phiên bản hoặc cấu hình memory/parallelism thay đổi. Kế hoạch từ môi trường phát triển không nhất thiết đại diện cho production.

## 3. Estimated plan và actual plan

### 3.1. Estimated plan

Estimated plan cho biết optimizer **dự đoán** cách truy vấn sẽ chạy: node được chọn, số hàng ước lượng, cost và các thông tin về index, join, sort, parallelism. Công cụ estimated plan thường không thực thi truy vấn chỉ để tạo kế hoạch, nhưng cần kiểm tra hành vi cụ thể của DBMS.

### 3.2. Actual plan

Actual plan được thu thập khi câu truy vấn thực sự chạy. Tùy DBMS, nó có thể cung cấp actual rows, actual time, loops, buffers/logical reads, memory và thông tin spill. Nó cho phép so sánh dự đoán với thực tế.

### 3.3. Actual plan có thể thực thi câu SQL

Một số công cụ cần chạy truy vấn để thu thập actual statistics. Vì vậy SELECT có thể đọc lượng dữ liệu lớn; UPDATE/DELETE có thể thật sự thay đổi dữ liệu; stored procedure có thể tạo side effect. Rollback không hoàn tác email hoặc API đã gọi ra ngoài.

Hãy kiểm tra chế độ trước khi dùng actual plan trên production. Với truy vấn ghi, nên dùng estimated plan hoặc môi trường cô lập nếu mục tiêu chỉ là xem optimizer dự định làm gì.

## 4. Đọc cây kế hoạch

### 4.1. Node là một bước xử lý

Kế hoạch thường được biểu diễn bằng cây. Node con cung cấp dữ liệu cho node cha.

```text
Limit
  -> Sort
       -> Filter
            -> Table Scan orders
```

Đọc từ trên xuống giúp hiểu kết quả cuối cùng; đọc từ dưới lên giúp thấy dữ liệu được lấy, lọc, nối, sắp xếp và giới hạn như thế nào. Khi phân tích thực thi, đọc từ node lá lên thường hữu ích.

### 4.2. Ví dụ kế hoạch có index

```text
Limit: 20 rows
  -> Index Scan using idx_orders_customer_status_date
       Index Cond:
         customer_id = 101
         AND status = 'PAID'
```

Index có thể hỗ trợ cả điều kiện lọc và thứ tự ngày. Nếu thứ tự khóa tương thích, DBMS có thể tránh sort riêng. Nhưng phải xác minh trên plan thật; không suy ra chỉ từ tên index.

### 4.3. Không cộng cost của mọi node tùy tiện

Trong nhiều cây kế hoạch, cost của node cha đã bao gồm chi phí ước lượng của node con. Cộng cost của mọi node có thể đếm trùng. Đọc định nghĩa của DBMS và so sánh kế hoạch trong cùng hệ thống/ngữ cảnh.

## 5. Các trường thông tin thường gặp

| Trường | Ý nghĩa nhập môn | Cách dùng |
|---|---|---|
| Node / Operation | Bước xử lý: scan, join, sort. | Xác định DBMS đang làm gì. |
| Estimated Rows | Số hàng optimizer dự đoán. | So với actual rows. |
| Actual Rows | Số hàng thực tế ở runtime. | Tìm sai lệch ước lượng. |
| Cost | Ước lượng chi phí theo mô hình DBMS. | So sánh kế hoạch trong cùng ngữ cảnh. |
| Width | Độ rộng hàng ước lượng; PostgreSQL thường báo byte. | Hiểu kích thước dữ liệu trung gian. |
| Actual Time | Thời gian node theo cách công cụ báo cáo. | Tìm bước tốn thời gian; đọc cùng loops. |
| Loops | Số lần node chạy. | Node nhỏ nhưng chạy nhiều lần có thể tốn kém. |
| Buffers / Reads | Trang/khối được hit hoặc đọc. | Đánh giá I/O và cache. |
| Filter | Điều kiện lọc sau khi node lấy hàng. | Xem hàng bị loại muộn. |
| Index Cond / Seek Predicate | Điều kiện dùng để định vị trong index. | Phân biệt tìm kiếm bằng index với lọc sau scan. |
| Sort Method / Spill | Cách sắp xếp và việc dùng bộ nhớ/đĩa tạm. | Phát hiện sort lớn hoặc spill. |

Tên trường khác nhau giữa DBMS. Hãy hiểu ý nghĩa, không học thuộc một định dạng rồi áp dụng nguyên xi sang hệ khác.

## 6. Cost không phải mili giây

PostgreSQL có thể hiển thị:

```text
(cost=0.42..18.50 rows=25 width=64)
```

- **0.42**: startup cost, chi phí ước lượng trước khi node có thể trả hàng đầu tiên.
- **18.50**: total cost, chi phí ước lượng để node hoàn tất.
- **rows=25**: số hàng đầu ra ước lượng.
- **width=64**: độ rộng trung bình ước lượng của mỗi hàng.

**Cost không phải thời gian chạy tính bằng millisecond.** Đơn vị và mô hình cost do DBMS định nghĩa; không so sánh cost của PostgreSQL với SQL Server hay Oracle như cùng một đơn vị.

Startup cost có ý nghĩa với truy vấn có LIMIT vì một kế hoạch có thể trả hàng đầu tiên sớm dù tổng cost cao hơn. Total cost hữu ích khi cần toàn bộ kết quả. Optimizer cân nhắc các yếu tố này theo truy vấn.

## 7. Estimated rows và actual rows

### 7.1. Ước lượng sai có thể dẫn tới lựa chọn sai

Nếu optimizer dự đoán điều kiện trả 10 hàng nhưng thực tế trả 100.000 hàng, nó có thể chọn Nested Loop vì nghĩ tập ngoài nhỏ; khi chạy thật, node bên trong bị lặp quá nhiều. Ngược lại, dự đoán hàng trăm nghìn nhưng thực tế chỉ có 2 hàng có thể khiến optimizer chọn scan không phù hợp.

### 7.2. Tìm nơi sai lệch bắt đầu

- Scan đầu tiên ước lượng sai vì statistics cũ hoặc dữ liệu lệch.
- Filter loại nhiều hàng hơn dự kiến.
- Hai cột có tương quan nhưng optimizer giả định phân bố độc lập.
- Join tạo nhiều hàng hơn dự đoán.
- Tham số hiện tại khác tham số khi kế hoạch được biên dịch/cache.

Đừng chỉ nhìn node cuối. Sai lệch ở node sớm có thể lan qua các join và làm kế hoạch phía trên kém phù hợp.

### 7.3. Ví dụ so sánh

| Node | Estimated rows | Actual rows | Nhận xét |
|---|---:|---:|---|
| Index Scan orders | 20 | 22 | Ước lượng khá sát. |
| Filter status | 15 | 18 | Sai lệch nhỏ. |
| Join customers | 15 | 18 | Hợp lý với dữ liệu thử. |
| Seq Scan events | 10 | 120.000 | Sai lệch lớn, cần điều tra. |

Các số chỉ minh họa. Không có một tỷ lệ sai lệch duy nhất tự động chứng minh kế hoạch xấu; hãy xét ảnh hưởng tới thời gian, I/O và node phía trên.

### 7.4. Loops làm thay đổi cách đọc

Trong PostgreSQL, actual rows thường được báo theo mỗi lần thực thi node cùng số loops. Nếu node trả trung bình 5 hàng và chạy 10.000 loops, tổng lượng hàng xử lý có thể rất lớn. Đọc đồng thời actual rows, loops và actual time; không kết luận node rẻ chỉ vì số hàng mỗi vòng nhỏ.

## 8. Scan: DBMS lấy hàng từ đâu?

### 8.1. Sequential Scan / Table Scan

DBMS đọc lần lượt các trang của bảng rồi áp dụng điều kiện.

Ưu điểm: hiệu quả khi cần phần lớn hàng, tránh nhiều lần nhảy ngẫu nhiên giữa index và bảng, phù hợp với bảng nhỏ và có thể tận dụng đọc tuần tự/parallel scan.

Nhược điểm: tốn kém nếu bảng lớn nhưng chỉ cần rất ít hàng; có thể đọc nhiều dữ liệu bị filter loại bỏ.

**Sequential scan không tự động là dấu hiệu xấu.** Nếu truy vấn trả 70% bảng, quét tuần tự có thể nhanh hơn dùng index rồi tra bảng nhiều lần.

### 8.2. Index Scan / Index Seek

DBMS dùng cấu trúc chỉ mục để định vị khóa hoặc phạm vi khóa.

- **Index Seek** thường là thuật ngữ SQL Server: đi tới vùng khóa phù hợp trong index.
- **Index Scan** trong PostgreSQL/MySQL/Oracle có thể đọc một phần hoặc toàn bộ cấu trúc index tùy điều kiện.
- Index scan có thể cần tra bảng để lấy các cột không có trong index.

Seek không phải lúc nào cũng tốt hơn scan. Seek có thể đọc rất nhiều hàng; scan một index nhỏ có thể là lựa chọn hợp lý.

### 8.3. Bitmap Scan

PostgreSQL có thể dùng Bitmap Index Scan để thu thập vị trí hàng từ một hoặc nhiều index, sau đó Bitmap Heap Scan để đọc trang dữ liệu theo cách giảm truy cập ngẫu nhiên. Cách này hữu ích khi điều kiện trả nhiều hàng hơn một index scan đơn lẻ nhưng chưa đủ nhiều để quét toàn bảng.

### 8.4. Index Only Scan / Covering Index

Nếu index chứa đủ các cột truy vấn cần và DBMS có thể xác minh khả năng nhìn thấy phiên bản hàng phù hợp, nó có thể trả dữ liệu từ index mà không tra bảng cho từng hàng.

PostgreSQL Index Only Scan vẫn có thể cần heap fetch nếu visibility map chưa đủ thông tin. SQL Server có covering index, thường dùng INCLUDE cho cột bổ sung. MySQL InnoDB secondary index chứa khóa chính nên truy vấn có thể được cover nếu các cột cần đã nằm trong index.

Index-only/covering có thể giảm I/O, nhưng làm index lớn hơn và tăng chi phí ghi/cập nhật.

## 9. Filter, Index Condition và Predicate

Một kế hoạch có thể hiển thị:

- **Index Cond / Seek Predicate:** điều kiện dùng để tìm vị trí/phạm vi trong index.
- **Filter / Residual Predicate:** điều kiện được đánh giá sau khi hàng đã được đọc vào node.
- **Recheck Cond:** điều kiện cần kiểm tra lại sau bước truy xuất gần đúng, ví dụ một số bitmap hoặc index đặc thù.

Ví dụ:

```sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = 101
  AND status = 'PAID'
  AND total_amount > 1000000;
```

Nếu index chỉ gồm customer_id, DBMS có thể dùng index để tìm đơn của khách 101, rồi lọc trạng thái và số tiền sau đó. Index ghép phù hợp có thể đưa thêm điều kiện vào bước định vị. Một điều kiện nằm trong Filter không có nghĩa nó không được xử lý; hãy xem số hàng vào node, số hàng bị loại và chi phí tổng thể.

## 10. Join: cách DBMS kết hợp hai tập hàng

### 10.1. Nested Loop Join

Ý tưởng: đọc một hàng từ tập ngoài, tìm các hàng khớp ở tập trong, rồi lặp lại cho từng hàng ngoài.

```text
Nested Loop
  -> Scan customers (ước lượng 10 hàng)
  -> Index Scan orders by customer_id
       Index Cond: orders.customer_id = customers.customer_id
```

Phù hợp khi tập ngoài nhỏ và tập trong có index tốt trên cột join. Nếu tập ngoài thực tế có 500.000 hàng, index lookup lặp lại có thể rất tốn kém. Hãy đọc actual rows và loops.

### 10.2. Hash Join

DBMS xây dựng hash table từ một phía, rồi dò phía còn lại theo khóa join. Thường phù hợp với tập dữ liệu lớn và điều kiện equality khi không có lợi thế rõ từ thứ tự sắp xếp.

Nếu hash table vượt bộ nhớ, engine có thể chia partition hoặc spill ra vùng lưu trữ tạm. Kế hoạch/runtime statistics có thể cho biết batch, memory hoặc disk usage.

### 10.3. Merge Join

Hai đầu vào được sắp theo khóa join, rồi DBMS tiến qua chúng theo thứ tự để ghép hàng. Có thể hiệu quả khi dữ liệu đã có thứ tự từ index hoặc sort dùng chung cho bước khác. Nếu phải sort hai tập lớn chỉ để merge, chi phí sort cần được tính đến.

### 10.4. So sánh nhanh

| Thuật toán | Thường phù hợp | Điều cần kiểm tra |
|---|---|---|
| Nested Loop | Một phía nhỏ, phía còn lại tra index hiệu quả. | Số loops và actual rows của tập ngoài. |
| Hash Join | Hai tập tương đối lớn, join equality. | Kích thước hash, memory, spill/batches. |
| Merge Join | Hai đầu vào có thứ tự phù hợp. | Chi phí sort và thứ tự index. |

Không có join algorithm tốt nhất cho mọi truy vấn. Optimizer chọn theo ước lượng; khi ước lượng sai, thuật toán có thể không còn phù hợp kích thước dữ liệu thực.

## 11. Sort, Aggregate và Limit

### 11.1. Sort

Node Sort sắp xếp hàng theo ORDER BY hoặc để phục vụ join/aggregate. Sort có thể dùng bộ nhớ, ghi các run tạm ra đĩa nếu dữ liệu lớn hơn memory budget, biến mất nếu index cung cấp thứ tự phù hợp, hoặc dùng chiến lược top-N.

Sort không luôn là vấn đề. Sắp xếp 20 hàng thường rẻ; sắp xếp hàng triệu hàng đáng để điều tra.

### 11.2. Aggregate

Các dạng phổ biến gồm Hash Aggregate, Sort/Group Aggregate và Stream Aggregate (tên gọi tùy DBMS). Cần xem số nhóm ước lượng/thực tế, bộ nhớ và spill. GROUP BY có thể tạo ít nhóm hoặc rất nhiều nhóm; điều này ảnh hưởng kế hoạch.

### 11.3. Limit / Top-N

LIMIT, FETCH FIRST hoặc TOP giới hạn số hàng trả về. Optimizer có thể chọn kế hoạch trả kết quả sớm thay vì xử lý toàn bộ tập dữ liệu.

Nhưng nếu không có ORDER BY xác định, “20 hàng đầu” không có thứ tự được bảo đảm. Nếu ORDER BY không có index phù hợp, DBMS vẫn có thể phải đọc và sắp xếp nhiều hàng trước khi trả 20 hàng.

## 12. Ví dụ xuyên suốt: truy vấn đơn hàng của một khách

### 12.1. Lược đồ minh họa

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    display_name VARCHAR(150) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    total_amount DECIMAL(14, 2) NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
);
```

Truy vấn:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 101
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
FETCH FIRST 20 ROWS ONLY;
```

### 12.2. Kế hoạch A: quét bảng và sắp xếp

```text
Limit / Top-N
  -> Sort (created_at DESC, order_id DESC)
       -> Table Scan orders
            Filter:
              customer_id = 101
              AND status = 'PAID'
```

Có thể hợp lý khi bảng rất nhỏ hoặc điều kiện trả về phần lớn hàng. Nếu bảng có hàng chục triệu dòng nhưng khách 101 chỉ có vài chục đơn, hãy xem vì sao optimizer không chọn index.

### 12.3. Kế hoạch B: dùng index ghép

Một index tiềm năng:

```sql
CREATE INDEX idx_orders_customer_status_created
ON orders (
    customer_id,
    status,
    created_at DESC,
    order_id DESC
);
```

Kế hoạch có thể chuyển thành:

```text
Limit / Top-N
  -> Index Scan / Seek
       using idx_orders_customer_status_created
       Index condition:
         customer_id = 101
         AND status = 'PAID'
```

Vì hai cột đầu được lọc bằng equality, các hàng trong phạm vi index có thể đã theo thứ tự ngày và ID mong muốn. DBMS có thể tránh sort nếu thứ tự index và kế hoạch hỗ trợ điều đó.

Index này không mặc định tốt cho mọi truy vấn. Nó chiếm dung lượng và làm tăng chi phí INSERT/UPDATE/DELETE. Nếu truy vấn khác chủ yếu lọc theo status hoặc ngày mà không có customer_id, thứ tự cột có thể không phù hợp.

### 12.4. Kiểm tra index có hữu ích không

So sánh trước/sau trên cùng bộ dữ liệu đại diện:

- Actual rows và loops.
- Buffer hits/reads hoặc logical reads.
- Thời gian thực tế.
- Sort có biến mất không?
- Có tra bảng nhiều lần không?
- Truy vấn ghi có chậm đi đáng kể không?
- Dung lượng index tăng bao nhiêu?

Đừng chỉ nhìn thấy Index Scan rồi kết luận đã tối ưu. Kế hoạch cần cải thiện workload thật, không chỉ thay đổi tên node.

## 13. EXPLAIN trên các DBMS phổ biến

Cú pháp và mức chi tiết khác nhau. Hãy dùng tài liệu đúng phiên bản.

### 13.1. PostgreSQL

Estimated plan:

```sql
EXPLAIN
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 101
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

Actual plan cùng buffer statistics:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 101
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

EXPLAIN ANALYZE thực thi câu truy vấn. BUFFERS bổ sung block hit/read/dirtied/written. Nếu truy vấn là UPDATE/DELETE, nó thật sự chạy thay đổi; không dùng trên production nếu chưa hiểu tác động.

Lệnh ANALYZE orders riêng của PostgreSQL cập nhật statistics cho optimizer. Nó **khác** EXPLAIN ANALYZE, vốn chạy truy vấn và đo thực tế.

### 13.2. MySQL

```sql
EXPLAIN
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 101
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

Có thể yêu cầu định dạng TREE ở các phiên bản hỗ trợ:

```sql
EXPLAIN FORMAT=TREE
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 101
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

MySQL 8.0.18 trở lên có EXPLAIN ANALYZE cho các truy vấn được hỗ trợ; nó thực thi câu lệnh và báo actual timing/rows/loops theo dạng tree. Kiểm tra phiên bản và loại câu lệnh trước khi chạy.

### 13.3. SQL Server

Có thể bật Display Estimated Execution Plan trong công cụ như SQL Server Management Studio, hoặc dùng T-SQL:

```sql
SET SHOWPLAN_XML ON;
GO

SELECT order_id, created_at, total_amount
FROM dbo.orders
WHERE customer_id = 101
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
OFFSET 0 ROWS FETCH NEXT 20 ROWS ONLY;
GO

SET SHOWPLAN_XML OFF;
GO
```

SHOWPLAN_XML ON trả kế hoạch ước lượng thay vì thực thi câu lệnh trong batch đó. Để thu actual plan, bật Include Actual Execution Plan trong công cụ hoặc dùng tùy chọn thống kê phù hợp; actual plan thực thi câu truy vấn.

```sql
SET STATISTICS IO ON;
SET STATISTICS TIME ON;

-- Chạy câu SELECT cần đo.

SET STATISTICS IO OFF;
SET STATISTICS TIME OFF;
```

Các lệnh này giúp quan sát logical reads và thời gian CPU/elapsed theo cách SQL Server báo cáo. Hãy tắt lại sau khi đo nếu session còn được dùng.

### 13.4. SQLite

```sql
EXPLAIN QUERY PLAN
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 101
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

Kết quả thường mô tả SCAN, SEARCH, index được dùng và bước tạo temporary B-tree cho sort/group/order. Đây là dạng giải thích kế hoạch, không giống actual runtime plan giàu thống kê như một số DBMS server.

Có thể dùng EXPLAIN để xem bytecode VDBE ở mức thấp hơn, nhưng người mới nên bắt đầu với EXPLAIN QUERY PLAN.

### 13.5. Oracle Database

Oracle hỗ trợ EXPLAIN PLAN FOR và hiển thị kế hoạch bằng DBMS_XPLAN:

```sql
EXPLAIN PLAN FOR
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 101
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
FETCH FIRST 20 ROWS ONLY;

SELECT *
FROM TABLE(DBMS_XPLAN.DISPLAY);
```

Đây là kế hoạch ước lượng được lưu vào plan table. Để xem kế hoạch cursor đã chạy và thống kê thực tế, có thể dùng DBMS_XPLAN.DISPLAY_CURSOR với runtime statistics được thu thập phù hợp, chẳng hạn hint GATHER_PLAN_STATISTICS hoặc cấu hình thống kê theo phiên.

### 13.6. Bảng ghi nhớ

| DBMS | Kế hoạch ước lượng | Actual/runtime |
|---|---|---|
| PostgreSQL | EXPLAIN | EXPLAIN ANALYZE, có thể thêm BUFFERS. |
| MySQL | EXPLAIN, EXPLAIN FORMAT=TREE | EXPLAIN ANALYZE ở phiên bản hỗ trợ; thực thi câu lệnh. |
| SQL Server | Estimated plan, SET SHOWPLAN_XML ON | Actual Execution Plan, STATISTICS IO/TIME. |
| SQLite | EXPLAIN QUERY PLAN | Công cụ profiling/runtime riêng; EQP không phải actual plan đầy đủ. |
| Oracle | EXPLAIN PLAN FOR + DBMS_XPLAN.DISPLAY | DISPLAY_CURSOR với runtime statistics đã thu thập. |

## 14. Thống kê dữ liệu ảnh hưởng kế hoạch ra sao?

### 14.1. Optimizer cần biết phân bố dữ liệu

Optimizer sử dụng statistics như số hàng/trang của bảng, số giá trị phân biệt, tần suất giá trị, histogram, tỷ lệ NULL, tương quan và thống kê index. Ví dụ cột status có ba giá trị nhưng 95% đơn ở trạng thái PAID. Optimizer cần biết phân bố này để ước lượng điều kiện PAID trả về nhiều hàng.

### 14.2. Statistics cũ hoặc thiếu có thể làm kế hoạch kém

Nếu bảng tăng từ 10.000 lên 50 triệu hàng nhưng statistics chưa được cập nhật phù hợp, estimated rows có thể sai. Kế hoạch chọn Nested Loop hoặc scan không còn thích hợp.

Một số DBMS tự động thu thập/cập nhật statistics; DBA vẫn cần theo dõi sau bulk load, thay đổi phân bố dữ liệu hoặc khi truy vấn quan trọng suy giảm.

### 14.3. ANALYZE có hai cách dùng tên dễ nhầm

- PostgreSQL ANALYZE table_name thu thập/cập nhật statistics.
- PostgreSQL EXPLAIN ANALYZE query thực thi query và thu runtime statistics.
- MySQL có ANALYZE TABLE để cập nhật thống kê engine.
- SQL Server quản lý auto statistics và có cơ chế cập nhật riêng.
- Oracle quản lý optimizer statistics bằng DBMS_STATS.
- SQLite có ANALYZE và các bảng thống kê như sqlite_stat theo phiên bản.

Không nhầm lệnh cập nhật thống kê với việc chạy truy vấn để lấy actual plan.

## 15. Vì sao index không được sử dụng?

### 15.1. Bảng nhỏ hoặc điều kiện trả quá nhiều hàng

Nếu bảng chỉ có vài trăm hàng, quét bảng có thể rẻ hơn đọc index rồi tra nhiều trang. Nếu điều kiện trả 80% hàng, index có thể không có lợi.

### 15.2. Kiểu dữ liệu hoặc phép biến đổi làm điều kiện khó dùng index

```sql
-- Có thể khó dùng index thường trên created_at tùy DBMS/kiểu index.
SELECT *
FROM orders
WHERE CAST(created_at AS DATE) = DATE '2026-12-15';
```

Một cách viết khoảng ngày có thể giúp index trên cột gốc được sử dụng:

```sql
SELECT *
FROM orders
WHERE created_at >= TIMESTAMP '2026-12-15 00:00:00'
  AND created_at <  TIMESTAMP '2026-12-16 00:00:00';
```

Cần lưu ý timezone nếu cột là thời điểm có múi giờ; mốc ngày phải được tính theo múi giờ nghiệp vụ.

### 15.3. Wildcard ở đầu chuỗi

```sql
WHERE customer_name LIKE '%An'
```

B-tree index thông thường thường khó hỗ trợ tìm kiếm có wildcard đầu chuỗi vì không có prefix cố định. Tùy DBMS, collation và loại index, có thể cần full-text, trigram, reverse index hoặc giải pháp khác.

### 15.4. Composite index và thứ tự cột

```sql
CREATE INDEX idx_orders_customer_status
ON orders(customer_id, status);
```

Index ghép thường hữu ích cho điều kiện bắt đầu từ customer_id, hoặc cả customer_id và status. Truy vấn chỉ lọc status có thể không tận dụng hiệu quả index này theo cách mong đợi, tùy DBMS và khả năng skip scan.

Quy tắc leftmost-prefix là hướng dẫn quan trọng với B-tree composite index ở nhiều hệ, nhưng không phải lời khẳng định tuyệt đối cho mọi optimizer và mọi loại index. Đọc plan thực tế.

### 15.5. Hàm, cast và collation

Điều kiện dùng LOWER(email) so sánh với giá trị đầu vào có thể không dùng index B-tree thông thường trên email, tùy DBMS. Có thể cần expression/function-based index hoặc chuẩn hóa dữ liệu khi ghi. Không tạo index biểu thức trước khi xác định quy tắc so sánh, Unicode và collation đúng với nghiệp vụ.

### 15.6. Parameter sensitivity và kế hoạch cache

Một tham số có thể rất chọn lọc, tham số khác lại trả hàng triệu dòng. Nếu DBMS tái sử dụng kế hoạch đã biên dịch cho nhiều giá trị, kế hoạch có thể không tối ưu cho mọi trường hợp.

SQL Server thường được nhắc đến với parameter sniffing; PostgreSQL có generic/custom plan cho prepared statements trong một số tình huống; Oracle có bind peeking/adaptive cursor sharing. Cùng câu SQL không bảo đảm cùng độ chọn lọc hay cùng kế hoạch tối ưu.

Không vội thêm hint hoặc tắt plan cache. Trước hết đo với nhiều giá trị tham số đại diện và xác minh nguyên nhân.

## 16. Những dấu hiệu đáng điều tra trong kế hoạch

| Dấu hiệu | Câu hỏi cần đặt ra |
|---|---|
| Seq/Table Scan trên bảng lớn | Truy vấn có cần phần lớn hàng không? Có index phù hợp? Statistics có chính xác? |
| Estimated rows lệch xa actual rows | Statistics cũ, histogram thiếu, tương quan cột hay tham số đặc biệt? |
| Nested Loop có loops rất lớn | Tập ngoài có lớn hơn dự đoán? Inner lookup có index? |
| Sort lớn hoặc spill | Có thể dùng thứ tự từ index? Có quá nhiều hàng/cột? |
| Hash Join nhiều batch/spill | Ước lượng sai hay tập dữ liệu quá lớn so với memory? |
| Nhiều Key Lookup / heap fetch | Covering/index-only access có hợp lý không? Chi phí index lớn thêm có đáng? |
| Filter loại gần hết hàng sau scan | Có thể đẩy điều kiện vào index hoặc giảm hàng sớm hơn không? |
| Logical reads rất cao | Đang đọc quá nhiều trang? Điều kiện lọc/join/index có phù hợp? |
| Query nhanh ở test nhưng chậm production | Dữ liệu, cache, tham số, concurrency, storage hoặc workload khác nhau? |
| Plan thay đổi sau deploy | Statistics, schema, index, version, parameter hoặc cấu hình có đổi? |

Một dấu hiệu là điểm bắt đầu điều tra, không phải chỉ thị tự động thêm index.

## 17. Quy trình đọc và tối ưu kế hoạch

### Bước 1: xác định truy vấn và mục tiêu

Ghi SQL đầy đủ, tham số đại diện, kết quả mong đợi, số hàng trả về, thời gian hiện tại, tần suất chạy, độ trễ mục tiêu và yêu cầu đồng thời.

### Bước 2: đo baseline

Thu thời gian thực tế, số lần chạy, logical reads/buffers và mức tải. Không so sánh một lần cache nóng với một lần cache lạnh mà không ghi nhận điều kiện.

### Bước 3: lấy estimated plan

Dùng công cụ không thực thi nếu chỉ muốn xem kế hoạch dự kiến. Kiểm tra scan, join, sort, estimated rows, cost và index được chọn.

### Bước 4: lấy actual plan an toàn

Với SELECT có thể chạy trên dữ liệu đại diện, thu actual plan. Đọc actual rows, loops, buffers/reads, timing và spill. Đừng chạy EXPLAIN ANALYZE trên câu lệnh ghi hoặc procedure có side effect khi chưa cô lập tác động.

### Bước 5: tìm node có tác động lớn

Ưu tiên sai lệch ước lượng lớn ở node sớm, node xử lý nhiều hàng/lặp nhiều lần, I/O cao, sort/hash spill, join không phù hợp và tra bảng lặp lại quá nhiều.

### Bước 6: hình thành một giả thuyết

Ví dụ: “Truy vấn đọc quá nhiều đơn vì index chỉ có customer_id, còn status lọc muộn; index ghép có thể giảm hàng đầu vào và hỗ trợ thứ tự.” Giả thuyết phải gắn với node và số liệu, không chỉ là “thêm index sẽ nhanh”.

### Bước 7: thay đổi một yếu tố

Có thể thử viết lại điều kiện để dùng index, cập nhật statistics đã cũ, tạo index phù hợp filter/join/order, giảm cột cần trả về hoặc sửa cast không cần thiết. Không thay nhiều yếu tố cùng lúc.

### Bước 8: đo lại và kiểm tra workload

So sánh cùng dữ liệu, tham số, điều kiện cache và tải gần tương đương. Kiểm tra cả lợi ích đọc lẫn chi phí ghi, dung lượng index và truy vấn khác dùng bảng.

### Bước 9: ghi lại quyết định

Lưu SQL, plan trước/sau, số liệu, DBMS/phiên bản, tham số, dữ liệu thử và lý do chấp nhận thay đổi. Theo dõi sau triển khai vì plan có thể đổi khi dữ liệu tăng.

```mermaid
flowchart TD
    A["Xác định truy vấn chậm và mục tiêu"] --> B["Đo baseline"]
    B --> C["Lấy estimated plan"]
    C --> D["Lấy actual plan an toàn"]
    D --> E["Tìm node và sai lệch quan trọng"]
    E --> F["Đưa ra một giả thuyết"]
    F --> G["Thay đổi một yếu tố"]
    G --> H["Đo lại cùng điều kiện"]
    H --> I{"Cải thiện và không gây hồi quy?"}
    I -->|"Có"| J["Ghi nhận và triển khai có kiểm soát"]
    I -->|"Không"| K["Hoàn tác / thử giả thuyết khác"]
    J --> L["Theo dõi production"]
```

## 18. Các lỗi thường gặp khi đọc execution plan

| Lỗi suy luận | Vì sao sai | Cách hiểu tốt hơn |
|---|---|---|
| “Index Scan luôn nhanh hơn Seq Scan.” | Index lookup có thể đọc nhiều trang ngẫu nhiên và tra bảng. | Xem số hàng, buffers, selectivity và thời gian. |
| “Cost là millisecond.” | Cost là đại lượng nội bộ của optimizer. | Dùng actual timing và I/O. |
| “Estimated rows nhỏ nghĩa truy vấn nhanh.” | Node có thể lặp nhiều lần hoặc có I/O đắt. | Đọc loops, buffers và node cha. |
| “Có Sort là kế hoạch xấu.” | Sắp xếp ít hàng có thể rẻ. | Xem số hàng, sort method, spill và timing. |
| “EXPLAIN ANALYZE chỉ xem kế hoạch.” | Nó thực thi truy vấn ở các DBMS hỗ trợ. | Đánh giá tác động trước khi chạy, nhất là DML. |
| “Thêm index luôn cải thiện đọc mà không có giá.” | Index tốn storage và làm chậm ghi/bảo trì. | Đo workload tổng thể. |
| “Plan tốt ở dev sẽ tốt ở production.” | Dữ liệu, thống kê, tham số, cache và concurrency khác. | Dùng dữ liệu và workload đại diện. |
| “Hint ép optimizer là cách đầu tiên.” | Hint có thể khóa hệ thống vào kế hoạch kém khi dữ liệu đổi. | Sửa thống kê/query/index trước; hint chỉ khi có bằng chứng. |
| “Plan không dùng index nghĩa index hỏng.” | Optimizer có thể chọn scan vì rẻ hơn. | Xem selectivity, bảng nhỏ và cost thực tế. |

## 19. Checklist trước khi thêm hoặc thay index

1. Truy vấn nào sẽ được cải thiện? Tần suất và mức độ quan trọng đủ lớn không?
2. Điều kiện lọc, join và order by là gì?
3. Index hiện có đã hỗ trợ cùng prefix hoặc thứ tự chưa?
4. Actual plan có đọc quá nhiều hàng/trang không?
5. Estimated rows có đáng tin không?
6. Có thể sửa query hoặc cập nhật statistics trước không?
7. Cột nào cần nằm trong key, cột nào chỉ cần include/cover?
8. Index mới có trùng lặp với index hiện tại không?
9. Chi phí INSERT/UPDATE/DELETE và dung lượng tăng bao nhiêu?
10. Có ảnh hưởng lock, maintenance, replication hoặc backup không?
11. Có thể tạo index online/concurrently không, và DBMS hỗ trợ cú pháp nào?
12. Có test kế hoạch với tham số chọn lọc cao và thấp không?

## 20. Bài tập tình huống

**Tình huống 1 — Bảng nhỏ.** Một bảng có 80 hàng. Truy vấn lọc theo cột đã có index nhưng plan chọn Table Scan. Đây có chắc là lỗi không?

**Gợi ý:** không. Với bảng nhỏ, quét bảng có thể rẻ hơn truy cập index rồi tra dữ liệu. Đọc actual timing và buffers trước khi kết luận.

**Tình huống 2 — Sai lệch ước lượng.** PostgreSQL dự đoán filter trả 10 hàng nhưng actual trả 200.000. Vì sao cần điều tra node filter và statistics trước khi đổi join?

**Gợi ý:** sai lệch sớm có thể khiến optimizer chọn thuật toán join dựa trên kích thước sai. Kiểm tra statistics, phân bố lệch và tương quan cột.

**Tình huống 3 — Nested Loop.** Một plan có Nested Loop, inner Index Scan chạy 500.000 loops. Node inner mỗi vòng chỉ trả 1 hàng. Có thể vẫn chậm không?

**Gợi ý:** có. Một thao tác nhỏ lặp hàng trăm nghìn lần có tổng chi phí lớn. Xem tập ngoài, loops, buffer và liệu Hash/Merge Join có phù hợp hơn.

**Tình huống 4 — Sort.** Truy vấn trả 15 hàng nhưng plan có Sort. Có cần thêm index ngay không?

**Gợi ý:** chưa. Sort 15 hàng có thể rất rẻ. Xem số hàng đầu vào, sort method và timing; index có thể không đáng với chi phí ghi.

**Tình huống 5 — Composite index.** Có index (customer_id, status, created_at). Truy vấn chỉ lọc status. Có chắc index sẽ được dùng hiệu quả không?

**Gợi ý:** không. Cột đầu customer_id không có điều kiện; khả năng dùng phụ thuộc DBMS và optimizer. Đọc plan, không chỉ dựa vào quy tắc nhớ máy móc.

**Tình huống 6 — Function trên cột.** Truy vấn dùng LOWER(email) so sánh với giá trị đầu vào nhưng index trên email không được chọn. Có thể làm gì?

**Gợi ý:** kiểm tra collation/case-sensitivity và cân nhắc expression/function-based index hoặc chuẩn hóa giá trị khi ghi. Phải giữ đúng quy tắc Unicode/nghiệp vụ.

**Tình huống 7 — Actual plan trên UPDATE.** Một kỹ sư chạy EXPLAIN ANALYZE UPDATE trên production chỉ để xem kế hoạch. Điều gì có thể xảy ra?

**Gợi ý:** câu UPDATE có thể thực sự thay đổi dữ liệu. Dùng estimated plan hoặc môi trường thử nghiệm; rollback không hoàn tác ngoại tác ngoài DBMS.

**Tình huống 8 — Cost.** Plan A có cost 100, plan B có cost 200. Có thể kết luận A chạy nhanh gấp đôi không?

**Gợi ý:** không. Cost không phải đơn vị thời gian; chỉ là ước lượng nội bộ để so sánh trong mô hình optimizer.

**Tình huống 9 — Index-only.** PostgreSQL plan có Index Only Scan nhưng vẫn báo heap fetch. Điều này có mâu thuẫn không?

**Gợi ý:** không. Visibility map có thể chưa xác nhận đủ khả năng nhìn thấy hàng nên engine vẫn phải kiểm tra heap cho một số hàng.

**Tình huống 10 — MySQL.** Người học thấy EXPLAIN ANALYZE nhưng phiên bản MySQL đang dùng cũ hơn 8.0.18. Cần làm gì?

**Gợi ý:** kiểm tra khả năng hỗ trợ của phiên bản; dùng EXPLAIN/FORMAT phù hợp và công cụ profiling khác. Không giả định cú pháp mới có trên mọi bản.

**Tình huống 11 — SQL Server parameter sniffing.** Một query nhanh với customer có 10 đơn nhưng chậm với customer có 2 triệu đơn. Vì sao cùng SQL vẫn có thể có vấn đề?

**Gợi ý:** độ chọn lọc tham số khác nhau và kế hoạch cache/parameter sensitivity có thể khiến một plan không phù hợp mọi giá trị. Đo nhiều tham số và xem actual plan.

**Tình huống 12 — SQLite temporary B-tree.** EXPLAIN QUERY PLAN báo dùng temporary B-tree cho ORDER BY. Có nhất thiết phải thêm index không?

**Gợi ý:** chưa. Xem số hàng cần sort, tần suất truy vấn và chi phí index. Với kết quả nhỏ, sort tạm có thể là lựa chọn tốt.

**Tình huống 13 — Sort spill.** Actual plan cho thấy sort ghi dữ liệu tạm ra đĩa. Nên kiểm tra điều gì?

**Gợi ý:** số hàng/độ rộng hàng, memory grant hoặc work memory, thống kê, cột không cần thiết và khả năng cung cấp thứ tự từ index. Không tăng memory toàn hệ thống một cách mù quáng.

**Tình huống 14 — Plan sau khi thêm index.** Truy vấn chính nhanh hơn nhưng INSERT/UPDATE chậm hơn và dung lượng tăng mạnh. Có nên giữ index?

**Gợi ý:** đánh giá workload tổng thể, tần suất đọc/ghi, lợi ích kinh doanh và khả năng gộp/thay index. Không tối ưu một query mà bỏ qua chi phí hệ thống.

**Tình huống 15 — Plan thay đổi sau deploy.** Không sửa SQL nhưng sau khi dữ liệu tăng, truy vấn chậm rõ rệt. Nên bắt đầu từ đâu?

**Gợi ý:** lấy actual plan mới, so estimated/actual rows, statistics, tham số, buffer/I/O và node tốn thời gian. Không mặc định DBMS tự chọn sai chỉ vì tên node khác trước.

## Tổng kết

**Execution plan cho biết DBMS dự định hoặc đã thực hiện truy vấn bằng những bước nào.** Khi đọc cây kế hoạch, hãy nhận diện scan, filter, join, sort, aggregate và limit; sau đó so sánh estimated rows với actual rows, xem loops, buffers/reads và thời gian thực tế nếu công cụ cung cấp.

Không có quy tắc đơn giản rằng index luôn tốt hơn scan, Nested Loop luôn xấu hay cost là thời gian. Một kế hoạch chỉ có ý nghĩa khi gắn với DBMS/phiên bản, dữ liệu, tham số và workload cụ thể. EXPLAIN ANALYZE hoặc actual execution plan có thể thực thi câu lệnh, vì vậy cần kiểm tra tác động trước khi dùng.

Quy trình an toàn là **đo baseline, đọc plan, xác định node gây chi phí, đưa ra một giả thuyết, thay đổi một yếu tố và đo lại**. Hãy kiểm tra cả lợi ích đọc lẫn chi phí ghi, dung lượng chỉ mục và các truy vấn liên quan. Đó là nền tảng để tối ưu dựa trên bằng chứng thay vì phỏng đoán.

