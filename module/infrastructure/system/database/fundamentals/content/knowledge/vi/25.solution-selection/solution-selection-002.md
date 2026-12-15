# Xác định cách đọc, cách ghi, quy mô dữ liệu và số người truy cập

Hai hệ thống cùng có một triệu tài khoản vẫn có thể cần kiến trúc cơ sở dữ liệu rất khác nhau. Một ứng dụng lưu hồ sơ nhân sự có thể chỉ có vài trăm người truy cập trong giờ làm việc, nhưng thường xuyên JOIN nhiều bảng và cần giao dịch nhất quán. Một nền tảng nội dung có thể có hàng trăm nghìn người đọc đồng thời, phần lớn là truy vấn đọc và dữ liệu có thể được cache. Một hệ thống ghi sự kiện có thể có ít người dùng trực tiếp nhưng nhận hàng chục nghìn bản ghi mỗi giây.

Vì vậy, lựa chọn giải pháp cơ sở dữ liệu phải bắt đầu từ **workload thực tế**: ứng dụng đọc những gì, ghi những gì, dữ liệu lớn và tăng nhanh tới đâu, có bao nhiêu yêu cầu hoạt động đồng thời, và hệ thống cần phản hồi trong bao lâu. Số tài khoản đã đăng ký hoặc tổng số hàng trong bảng riêng lẻ không đủ để quyết định loại DBMS hay cấu hình máy chủ.

Bài học thuộc chương **Lựa chọn giải pháp** của mô-đun **DATABASE_FUNDAMENTALS**, kết nối kiến thức hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, bảng, khóa, ràng buộc, SQL, giao dịch, chỉ mục và vận hành kho dữ liệu. Các con số trong ví dụ là giả định để minh họa cách phân tích, không phải cấu hình mặc định cho production.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Thu thập yêu cầu nghiệp vụ và mô tả workload đọc/ghi của một ứng dụng.
2. Phân biệt truy vấn điểm, truy vấn phạm vi, JOIN, tìm kiếm, tổng hợp và xử lý phân tích.
3. Phân biệt ghi giao dịch, cập nhật, xóa, upsert, append-only và bulk load.
4. Ước lượng dung lượng hiện tại, tốc độ tăng trưởng, retention và phần dung lượng phụ trợ.
5. Phân biệt người dùng đăng ký, người dùng hoạt động, yêu cầu đồng thời và kết nối DB.
6. Dùng định luật Little để ước lượng mức đồng thời từ throughput và thời gian xử lý.
7. So sánh lựa chọn relational, document, key-value, columnar và các mô hình lưu trữ chuyên biệt.
8. Đánh giá scale-up, read replica, partitioning, sharding và connection pooling theo workload.
9. Thiết kế phép đo và benchmark gần với dữ liệu, truy vấn và mức tải thực tế.

## 2. Bắt đầu từ workload, không bắt đầu từ tên sản phẩm

**Workload** là tập hợp các thao tác mà ứng dụng thực hiện trên DBMS trong một khoảng thời gian. Một mô tả workload có ích cần trả lời:

- Ai hoặc dịch vụ nào tạo ra yêu cầu?
- Các thao tác đọc và ghi là gì?
- Mỗi thao tác truy cập bao nhiêu hàng và bao nhiêu bảng?
- Tần suất trung bình và tải cao điểm là bao nhiêu?
- Có bao nhiêu yêu cầu chạy cùng lúc?
- Dữ liệu hiện tại lớn bao nhiêu và tăng nhanh thế nào?
- Kết quả cần mới tới mức nào?
- Giao dịch nào phải nguyên tử và nhất quán?
- Thời gian phản hồi chấp nhận được là bao nhiêu?
- Khi DBMS ngừng hoạt động, hệ thống chấp nhận mất dữ liệu và gián đoạn tới mức nào?

Không nên chỉ hỏi “có bao nhiêu người dùng?” hoặc “cần bao nhiêu GB?”. Cần chuyển câu trả lời thành mẫu truy vấn, tốc độ đọc/ghi, mức đồng thời, kích thước dữ liệu và mục tiêu chất lượng dịch vụ.

### 2.1. Lập danh sách thao tác nghiệp vụ

Ví dụ với một cửa hàng trực tuyến:

| Nghiệp vụ | Thao tác DB thường gặp | Đặc điểm cần xác định |
|---|---|---|
| Xem danh sách sản phẩm | SELECT, lọc, sắp xếp, phân trang | Tần suất đọc, cache, độ mới dữ liệu |
| Xem chi tiết sản phẩm | SELECT theo khóa, JOIN | Độ trễ, số quan hệ cần đọc |
| Tạo đơn hàng | INSERT nhiều bảng, kiểm tra tồn kho | Transaction, khóa, tính nguyên tử |
| Thanh toán | UPDATE trạng thái, ghi giao dịch | Idempotency, consistency, audit |
| Cập nhật tồn kho | UPDATE cùng một số hàng nóng | Tranh chấp ghi, lock wait |
| Báo cáo doanh thu | Scan, JOIN, GROUP BY | Khối lượng đọc, tải phân tích |
| Nhập dữ liệu đối tác | Bulk insert hoặc upsert | Batch size, tốc độ ghi, xử lý trùng |

Mỗi nghiệp vụ có thể tạo nhiều câu SQL. Hãy xác định các truy vấn quan trọng nhất theo tần suất, tổng thời gian DB tiêu thụ và mức độ quan trọng đối với người dùng.

### 2.2. Phân biệt tải trung bình và tải đỉnh

Tải trung bình giúp ước lượng chi phí vận hành dài hạn. Tải đỉnh quyết định hệ thống có chịu được các thời điểm như mở bán, chốt đơn, chiến dịch quảng cáo hoặc đầu giờ làm việc hay không.

Một hệ thống có trung bình 100 request/giây nhưng tăng lên 1.500 request/giây trong vài phút cần thiết kế khác với hệ thống ổn định ở 100 request/giây. Ghi nhận cả:

- Throughput trung bình, p95 và peak.
- Mức tăng đột biến và thời gian duy trì đỉnh.
- Tỷ lệ đọc/ghi theo từng khung giờ.
- Job nền, batch và báo cáo chạy trùng với tải người dùng.

## 3. Xác định cách đọc dữ liệu

Không phải mọi SELECT đều có cùng chi phí. Một truy vấn lấy một hàng theo khóa chính khác xa truy vấn JOIN nhiều bảng hoặc tổng hợp hàng trăm triệu sự kiện.

### 3.1. Các kiểu đọc phổ biến

| Kiểu đọc | Ví dụ | Yếu tố ảnh hưởng hiệu năng |
|---|---|---|
| Point lookup | Lấy hồ sơ theo customer_id | Index, cache hit, độ chọn lọc |
| Range scan | Đơn hàng trong một khoảng ngày | Thứ tự khóa, số hàng trong khoảng, partition |
| JOIN | Đơn hàng kèm khách hàng và chi tiết | Cardinality, index, join strategy, dữ liệu trung gian |
| Sort và pagination | Danh sách đơn mới nhất | Index hỗ trợ ORDER BY, OFFSET, kích thước trang |
| Search | Tìm nội dung hoặc từ khóa | Full-text index, inverted index, độ rộng dữ liệu |
| Aggregate | Tổng doanh thu theo tháng | Số hàng cần quét, nhóm, memory và I/O |
| Analytical scan | Phân tích lịch sử nhiều năm | Columnar storage, partition, scan song song |
| Read-after-write | Đọc ngay dữ liệu vừa ghi | Consistency và vị trí đọc sau ghi |

### 3.2. Đọc theo khóa hay quét nhiều dữ liệu?

Ứng dụng giao dịch thường có nhiều truy vấn chọn một nhóm nhỏ hàng bằng khóa. Index phù hợp giúp DBMS tránh quét toàn bộ bảng.

Ví dụ:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = $1
ORDER BY created_at DESC
LIMIT 20;
```

Truy vấn này có thể được hỗ trợ bởi B-tree index ghép trên (customer_id, created_at DESC). Tuy nhiên, index chỉ có ích khi thứ tự cột và điều kiện thực tế phù hợp; phải xác nhận bằng kế hoạch truy vấn.

Ngược lại, truy vấn báo cáo có thể đọc phần lớn dữ liệu:

```sql
SELECT date_trunc('month', created_at) AS month,
       sum(total_amount) AS revenue
FROM orders
WHERE created_at >= $1
  AND created_at < $2
GROUP BY 1
ORDER BY 1;
```

Với báo cáo lớn, chỉ thêm index chưa chắc giải quyết được chi phí scan và aggregate. Có thể cần partition theo thời gian, bảng tổng hợp, materialized view hoặc kho dữ liệu phân tích.

### 3.3. Xác định yêu cầu độ mới của dữ liệu

Hỏi nghiệp vụ:

- Sau khi cập nhật, người dùng có phải thấy dữ liệu mới ngay không?
- Báo cáo có thể chậm 5 phút, 1 giờ hoặc một ngày không?
- Có chấp nhận đọc từ replica bị trễ không?
- Kết quả có phải nhất quán trong toàn bộ một phiên làm việc không?

Nếu truy vấn đọc phải thấy ngay thay đổi vừa commit, cần bảo đảm đường đọc có consistency phù hợp. Read replica bất đồng bộ có thể trả dữ liệu cũ trong một khoảng thời gian; cache cũng có thể giữ kết quả cũ nếu invalidation không đúng.

### 3.4. Đo tỷ trọng đọc theo chi phí

Tỷ lệ 90% SELECT và 10% ghi không có nghĩa 90% tài nguyên dành cho đọc. Một truy vấn báo cáo 30 giây có thể tiêu tốn tài nguyên nhiều hơn hàng nghìn point lookup.

Hãy đo theo:

- Số lần gọi.
- Tổng thời gian thực thi.
- Thời gian trung bình và p95/p99.
- Số hàng đọc/trả.
- Buffer hit/read và I/O.
- Mức tiêu thụ CPU, memory và lock.

## 4. Xác định cách ghi dữ liệu

Ghi dữ liệu gồm nhiều kiểu thao tác với đặc tính khác nhau. Cần phân biệt:

### 4.1. INSERT giao dịch

Một thao tác nghiệp vụ có thể INSERT vào nhiều bảng trong cùng transaction. Ví dụ tạo đơn hàng có thể ghi order header, order items, payment intent và lịch sử trạng thái. Cần xác định:

- Những hàng nào phải được ghi nguyên tử?
- Có kiểm tra tồn kho hoặc hạn mức không?
- Có nhiều transaction cùng sửa một hàng không?
- Unique constraint và foreign key nào cần được duy trì?
- Commit latency tối đa chấp nhận được là bao nhiêu?

### 4.2. UPDATE và DELETE

UPDATE có thể tạo tranh chấp nếu nhiều request cùng sửa một hàng nóng, chẳng hạn số lượng tồn kho. DELETE có thể tạo dead tuple, WAL và công việc vacuum/compaction.

Đừng chỉ đo số câu UPDATE/DELETE; hãy đo số hàng bị tác động, mức độ trùng khóa và thời gian giữ transaction.

### 4.3. Upsert và xử lý sự kiện

Upsert kết hợp insert và update khi gặp khóa trùng. Nó tiện cho đồng bộ dữ liệu nhưng vẫn có thể gây tranh chấp trên unique index nếu nhiều worker cùng ghi một khóa.

Append-only phù hợp với event log hoặc lịch sử giao dịch khi dữ liệu chủ yếu được thêm mới. Nhưng truy vấn lịch sử, retention, partition và compaction vẫn cần được thiết kế.

### 4.4. Bulk load và batch write

Nạp hàng triệu bản ghi khác với ghi từng hàng từ API. Bulk load có thể tối ưu throughput nhưng cần kiểm soát:

- Kích thước batch và transaction.
- Kiểm tra trùng, ràng buộc và thứ tự nạp.
- WAL, replication lag và tài nguyên I/O.
- Khả năng retry một batch mà không nhân đôi dữ liệu.
- Tác động tới truy vấn người dùng đang chạy.

### 4.5. Write hotspot và contention

Nếu mọi request đều cập nhật cùng một hàng đếm tổng, một khóa hoặc một partition, hệ thống có thể bị nghẽn dù CPU tổng thể chưa cao. Đây là write hotspot.

Có thể cân nhắc:

- Giảm số lần cập nhật cùng một hàng.
- Gom cập nhật theo batch.
- Phân tán counter hoặc key theo shard khi có thể tổng hợp lại.
- Dùng hàng đợi để điều tiết tốc độ ghi.
- Thiết kế lại ranh giới transaction và mức khóa.

Các lựa chọn này có thể làm tăng độ phức tạp và độ trễ; phải kiểm tra yêu cầu nhất quán trước khi thay đổi.

## 5. Tỷ lệ đọc/ghi và hình dạng workload

Tỷ lệ đọc/ghi là điểm khởi đầu hữu ích nhưng không phải tiêu chí duy nhất.

| Workload | Đặc điểm | Hướng thiết kế cần cân nhắc |
|---|---|---|
| Read-heavy | Nhiều truy vấn đọc, ít ghi | Index, cache, read replica, materialized view |
| Write-heavy | Nhiều insert/update, commit thường xuyên | Giảm index dư thừa, WAL/storage throughput, batch và contention |
| Balanced OLTP | Đọc và ghi giao dịch đan xen | Transaction, index, lock, pool và latency |
| Analytical / OLAP | Quét và tổng hợp lượng dữ liệu lớn | Columnar storage, warehouse, partition, parallel scan |
| Event/time-series | Ghi liên tục theo thời gian, truy vấn theo khoảng | Append pattern, partition, retention, compression |
| Mixed / HTAP | Giao dịch và phân tích cùng hoạt động | Tách workload, replica/CDC hoặc nền tảng hỗ trợ HTAP |

### 5.1. OLTP

OLTP (Online Transaction Processing) phục vụ các giao dịch nghiệp vụ ngắn, nhiều người dùng và thường truy cập một số lượng hàng tương đối nhỏ. Ví dụ tạo đơn, chuyển trạng thái, đặt chỗ và cập nhật tồn kho.

Đặc điểm cần quan tâm:

- Nhiều transaction đồng thời.
- Độ trễ p95/p99.
- Khóa, deadlock và tính nguyên tử.
- Index và tính chọn lọc của truy vấn.
- Khả năng bảo đảm consistency.

### 5.2. OLAP

OLAP (Online Analytical Processing) thực hiện truy vấn phân tích, scan nhiều hàng, JOIN và aggregate. Ví dụ báo cáo doanh thu nhiều năm hoặc phân tích hành vi.

Đặc điểm cần quan tâm:

- Throughput scan và tốc độ đọc storage.
- Nén dữ liệu và layout theo cột.
- Partition và xử lý song song.
- Khả năng chạy truy vấn dài mà không ảnh hưởng OLTP.
- Tần suất cập nhật dữ liệu phân tích.

### 5.3. Tách workload đọc phân tích

Nếu truy vấn báo cáo làm chậm giao dịch, có thể đưa dữ liệu sang read replica, analytical replica hoặc warehouse qua CDC/ETL. Cách này giảm cạnh tranh tài nguyên trên primary nhưng tạo thêm:

- Độ trễ đồng bộ dữ liệu.
- Pipeline cần giám sát và khôi phục.
- Chi phí lưu trữ và vận hành.
- Khác biệt schema hoặc logic biến đổi.

Chỉ tách khi mức tải và yêu cầu nghiệp vụ chứng minh cần thiết. Một hệ thống nhỏ có thể bắt đầu với một relational DB và truy vấn được tối ưu.

## 6. Ước lượng quy mô dữ liệu

Quy mô không chỉ là số hàng hiện tại. Cần biết kích thước hàng, index, tốc độ tăng, thời gian lưu, lịch sử và số bản sao.

### 6.1. Các đại lượng cần thu thập

| Đại lượng | Câu hỏi |
|---|---|
| Số hàng hiện tại | Có bao nhiêu khách hàng, đơn hàng, sự kiện? |
| Kích thước trung bình một hàng | Có text dài, JSON, ảnh hoặc blob không? |
| Index | Có bao nhiêu index và độ rộng khóa ra sao? |
| Tốc độ tăng | Mỗi ngày/tháng thêm bao nhiêu hàng hoặc GB? |
| Retention | Dữ liệu được giữ 30 ngày, 1 năm hay lâu hơn? |
| Tỷ lệ cập nhật/xóa | Dữ liệu append-only hay thay đổi thường xuyên? |
| Backup/WAL | Cần giữ bao nhiêu bản backup và WAL archive? |
| Replica/snapshot | Có bao nhiêu bản sao và nằm ở đâu? |
| Tốc độ truy vấn | Working set có vừa bộ nhớ hay phải đọc storage thường xuyên? |

### 6.2. Ước lượng dung lượng logic

Một phép ước lượng ban đầu:

```text
Logical data size ≈ row count × average logical row size
Growth per period ≈ new rows per period × average logical row size
```

Ví dụ, một bảng sự kiện thêm 2 triệu hàng mỗi ngày, kích thước logic trung bình 500 byte:

```text
2,000,000 × 500 bytes = 1,000,000,000 bytes/day
≈ 1 GB/day (decimal, chưa tính overhead)
```

Nếu giữ 365 ngày, phần dữ liệu logic mới phát sinh xấp xỉ 365 GB. Đây chưa phải dung lượng storage cần cấp: còn overhead hàng/page, index, TOAST/compression, WAL, temporary files, free space, backup và replica.

### 6.3. Ước lượng dung lượng vật lý

Nên chia thành các thành phần thay vì áp một hệ số tùy ý:

```text
Primary storage ≈
    heap/table files
  + index files
  + TOAST / large values
  + WAL headroom
  + temporary-workspace headroom
  + free-space and growth margin

Backup storage ≈
    retained base backups
  + retained WAL archives
  + snapshots / exported copies
```

Số liệu phải lấy từ dữ liệu mẫu có phân bố gần production. Một cột JSON trung bình 500 byte trong môi trường thử nghiệm có thể lớn hơn nhiều khi dữ liệu thật phát triển. Index cũng có thể chiếm tỷ trọng đáng kể, đặc biệt với khóa text dài hoặc nhiều index.

### 6.4. Retention làm thay đổi tổng dung lượng

Nếu mỗi ngày thêm 1 GB dữ liệu logic và giữ 90 ngày, dữ liệu logic lịch sử có thể tiến tới khoảng 90 GB khi tốc độ ghi ổn định. Nếu retention tăng lên 3 năm, quy mô khác hẳn.

Cần xác định:

- Dữ liệu nào phải giữ online để truy vấn thường xuyên?
- Dữ liệu nào có thể archive sang storage rẻ hơn?
- Dữ liệu nào phải purge sau thời hạn?
- Có cần truy vấn lịch sử đầy đủ hay chỉ một phần tổng hợp?
- Backup và snapshot có retention riêng không?

### 6.5. Dữ liệu lớn nhưng working set nhỏ

Một database có thể chứa nhiều TB lịch sử nhưng ứng dụng thường chỉ truy cập dữ liệu 7 ngày gần nhất. Khi đó, working set và khả năng cache có thể quan trọng hơn tổng dung lượng logic.

Ngược lại, nếu truy vấn ngẫu nhiên trên toàn bộ lịch sử, cache hit thấp và storage IOPS/latency trở thành yếu tố lớn. Hãy đo phân bố truy cập theo thời gian và khóa.

## 7. Xác định số người truy cập và mức đồng thời

Không đồng nhất các khái niệm:

- **Registered users:** tổng số tài khoản đã đăng ký.
- **Active users:** người dùng có hoạt động trong một khoảng thời gian như ngày hoặc tháng.
- **Concurrent users:** số người đang sử dụng hệ thống cùng thời điểm.
- **Concurrent requests:** số request đang được xử lý đồng thời.
- **Concurrent DB operations:** số thao tác DB đang chạy hoặc chờ.
- **Open connections:** số session/kết nối hiện mở tới DBMS.

Một người dùng có thể tạo nhiều request, một request có thể gọi DB nhiều lần, và một connection trong pool có thể được tái sử dụng bởi nhiều request theo thời gian. Vì vậy, số tài khoản không phải số connection cần mở.

### 7.1. Từ người dùng tới request

Để ước lượng tải, cần hỏi:

1. Bao nhiêu người dùng hoạt động trong giờ cao điểm?
2. Bao nhiêu phần trăm đang thao tác cùng lúc?
3. Mỗi người tạo bao nhiêu request mỗi phút?
4. Mỗi request thực hiện bao nhiêu DB operation?
5. Một DB operation giữ connection trong bao lâu?
6. Có job nền hoặc service-to-service traffic không?

Ví dụ, 20.000 người dùng đăng nhập không có nghĩa 20.000 người cùng chạy truy vấn. Nếu chỉ 3% hoạt động tại cùng thời điểm, số concurrent users ước lượng là 600; vẫn cần đo số request và DB operation do 600 người đó tạo ra.

### 7.2. Định luật Little

Định luật Little liên hệ số yêu cầu trung bình trong hệ thống, tốc độ yêu cầu đi vào và thời gian trung bình một yêu cầu ở trong hệ thống:

```text
L = λ × W
```

Trong đó:

- L: số yêu cầu trung bình đang ở trong hệ thống.
- λ: tốc độ đến trung bình, ví dụ request/giây.
- W: thời gian trung bình một yêu cầu ở trong hệ thống, tính bằng giây.

Ví dụ, ứng dụng gửi 300 DB operations mỗi giây và mỗi operation giữ connection trung bình 0,12 giây:

```text
L = 300 operations/second × 0.12 second
  = 36 operations in flight on average
```

36 là mức trung bình theo giả định, không phải cấu hình pool cuối cùng. Cần cộng ảnh hưởng burst, truy vấn chậm, transaction nhiều câu, tác vụ nền và thời gian chờ. Nếu latency tăng, số operation đang chờ có thể tăng dù request rate không đổi.

### 7.3. Pool size không bằng số concurrent users

Một pool 40 connection không có nghĩa chỉ 40 người dùng được phục vụ. Nhiều request có thể được xử lý mà không cần DB cùng lúc; connection được mượn trong đoạn code truy cập DB rồi trả lại.

Ngược lại, tăng pool từ 40 lên 400 không tự làm DBMS nhanh hơn. Nhiều session cùng chạy có thể tăng context switching, memory, lock contention và làm latency xấu hơn.

Kích thước pool cần dựa trên:

- Năng lực CPU, RAM và I/O của DBMS.
- Số truy vấn có thể chạy hiệu quả đồng thời.
- Thời gian giữ connection.
- Số instance ứng dụng và tổng pool toàn hệ thống.
- Kết nối dành cho DBA, job nền, replication và monitoring.
- Giới hạn max_connections và nhu cầu dùng pooler.

### 7.4. Burst và hàng đợi

Nếu 2.000 request đến gần như cùng lúc nhưng DB chỉ xử lý hiệu quả 100 operation đồng thời, pool/queue sẽ điều tiết phần còn lại. Hệ thống cần giới hạn thời gian chờ và có backpressure; nếu mọi request đều chờ vô hạn, latency tăng dây chuyền và có thể dẫn tới timeout hàng loạt.

## 8. Đặt mục tiêu hiệu năng: latency và throughput

Hai chỉ số thường dùng:

- **Latency:** thời gian hoàn tất một request hoặc truy vấn.
- **Throughput:** số request hoặc transaction hoàn tất trong một đơn vị thời gian.

Một hệ thống có throughput cao nhưng latency p99 quá lớn vẫn có thể gây trải nghiệm kém. Một hệ thống có latency thấp ở tải nhỏ nhưng sụp khi peak cũng chưa đáp ứng yêu cầu.

### 8.1. Dùng percentile thay vì chỉ nhìn trung bình

| Chỉ số | Ý nghĩa |
|---|---|
| p50 | Một nửa yêu cầu nhanh hơn hoặc bằng mức này |
| p95 | 95% yêu cầu nhanh hơn hoặc bằng mức này |
| p99 | 99% yêu cầu nhanh hơn hoặc bằng mức này |
| Max | Yêu cầu chậm nhất trong khoảng đo; nhạy với outlier |

Ví dụ API có p50 = 40 ms, p95 = 180 ms nhưng p99 = 2,5 giây. Trung bình hoặc p50 không thể hiện được nhóm request chậm ở đuôi phân bố.

### 8.2. Đo riêng thời gian DB và thời gian ứng dụng

Request có thể chậm vì:

- Chờ connection từ pool.
- Chờ mạng hoặc TLS.
- Chờ khóa.
- DBMS lập kế hoạch hoặc thực thi query.
- Driver nhận kết quả lớn.
- Ứng dụng xử lý dữ liệu hoặc gọi dịch vụ khác.

Ghi nhận thời gian từng giai đoạn để biết nút thắt ở DBMS hay ở tầng ứng dụng.

## 9. Chọn mô hình cơ sở dữ liệu theo đặc tính dữ liệu

Không có một mô hình phù hợp cho mọi workload. Hãy so sánh theo cấu trúc dữ liệu, quan hệ, transaction, truy vấn, consistency và khả năng mở rộng.

| Mô hình | Phù hợp khi | Cần cân nhắc |
|---|---|---|
| Relational (quan hệ) | Dữ liệu có cấu trúc, quan hệ rõ, JOIN, constraint và transaction nhiều bảng | Thiết kế schema, index, contention và chiến lược scale |
| Document | Bản ghi dạng tài liệu, cấu trúc linh hoạt, thường đọc/ghi theo aggregate | Quan hệ chéo, cập nhật nhiều document và consistency |
| Key-value | Truy cập chủ yếu theo key, cache, session hoặc trạng thái đơn giản | Truy vấn theo nhiều thuộc tính và quan hệ phức tạp |
| Wide-column | Ghi/đọc phân tán quy mô lớn theo access pattern đã xác định | Thiết kế partition key, query model và consistency |
| Columnar / analytical | Scan nhiều hàng, aggregate và phân tích | Ghi từng hàng giao dịch và cập nhật thường xuyên |
| Time-series | Dữ liệu có timestamp, ghi liên tục và truy vấn theo khoảng thời gian | Retention, downsampling, cardinality và truy vấn ngoài thời gian |

### 9.1. Khi nào relational là lựa chọn hợp lý?

Relational DBMS thường là điểm bắt đầu tốt khi:

- Dữ liệu có quan hệ rõ như khách hàng, đơn hàng, sản phẩm và thanh toán.
- Cần foreign key, unique constraint và kiểm tra toàn vẹn.
- Một nghiệp vụ cập nhật nhiều bảng trong transaction.
- Truy vấn cần JOIN và điều kiện linh hoạt.
- Đội ngũ đã có năng lực SQL và vận hành relational DBMS.

Không nên chọn NoSQL chỉ vì nghe nói “scale tốt hơn”. Phải xác định access pattern, consistency, cách phân vùng và chi phí vận hành cụ thể.

### 9.2. Khi nào mô hình chuyên biệt có lợi?

Document store có thể phù hợp với nội dung dạng JSON thay đổi cấu trúc thường xuyên và thường được đọc như một aggregate. Key-value phù hợp khi hầu hết thao tác tra cứu bằng key. Columnar warehouse phù hợp với báo cáo scan và aggregate lớn.

Một hệ thống có thể dùng nhiều loại storage cho các workload khác nhau, nhưng mỗi loại bổ sung pipeline đồng bộ, backup, quyền truy cập và kỹ năng vận hành. Chỉ thêm công nghệ khi lợi ích vượt chi phí phức tạp.

## 10. Lựa chọn chiến lược mở rộng

### 10.1. Scale-up (vertical scaling)

Tăng CPU, RAM hoặc hiệu năng storage cho một máy chủ.

Ưu điểm:

- Dễ triển khai hơn sharding.
- Không cần chia dữ liệu qua nhiều node.
- Giữ mô hình transaction và truy vấn đơn giản hơn.

Giới hạn:

- Chi phí phần cứng tăng theo cấp.
- Có ngưỡng tối đa của máy/instance.
- Không tự giải quyết mọi vấn đề query, lock hoặc thiết kế dữ liệu.

### 10.2. Read replica

Read replica có thể phân tải truy vấn đọc khi workload cho phép đọc dữ liệu có độ trễ. Cần kiểm tra:

- Truy vấn có chấp nhận stale read không?
- Có cần read-after-write trên cùng request không?
- Replication lag tối đa bao nhiêu?
- Báo cáo có thể chạy trên replica hoặc warehouse không?

Read replica không tự chia tải ghi và không thay thế backup.

### 10.3. Partitioning

Partitioning chia một bảng logic thành các phần vật lý theo khóa, ví dụ theo tháng. Nó có thể giúp quản lý retention, pruning và truy vấn trên một khoảng dữ liệu.

Partitioning không làm mọi truy vấn tự động nhanh hơn. Query cần điều kiện phù hợp để planner loại bỏ partition không liên quan; thiết kế khóa partition và số lượng partition cần được đo.

### 10.4. Sharding

Sharding phân dữ liệu qua nhiều node. Nó có thể tăng năng lực lưu trữ/ghi ngang nhưng tạo thêm độ phức tạp:

- Chọn shard key và phân bố dữ liệu.
- Tránh hotspot hoặc shard mất cân bằng.
- JOIN và transaction xuyên shard.
- Rebalance khi dữ liệu tăng.
- Backup, restore và failover từng shard.
- Định tuyến truy vấn và xử lý dữ liệu chuyển shard.

Không sharding trước khi đã đo giới hạn thực tế của một node, tối ưu query/index, xem xét scale-up và partitioning.

## 11. Ví dụ phân tích workload và ước lượng ban đầu

Giả sử một ứng dụng bán hàng có các giả định:

| Thông số | Giá trị giả định |
|---|---:|
| Tài khoản đã đăng ký | 500.000 |
| Người dùng hoạt động mỗi ngày | 40.000 |
| Concurrent users giờ cao điểm | 1.200 |
| Request ứng dụng giờ cao điểm | 500 request/giây |
| DB operations trung bình mỗi request | 1,6 |
| Tỷ lệ truy vấn đọc theo số lần gọi | 85% |
| Tỷ lệ thao tác ghi theo số lần gọi | 15% |
| Dữ liệu logic tăng mỗi ngày | 3 GB |
| Retention dữ liệu giao dịch online | 2 năm |

Các con số này chỉ để minh họa; cần đo thực tế và phân biệt tỷ lệ theo số lần gọi với tỷ lệ theo tài nguyên.

### 11.1. Ước lượng tốc độ DB operation

```text
Peak DB operations ≈
    peak application requests × DB operations per request

= 500 × 1.6
= 800 DB operations/second
```

Đây là tổng trung bình theo giả định ở giờ cao điểm. Nếu một request gọi DB song song, số operation đồng thời có thể cao hơn; nếu một số request được cache hoàn toàn, thấp hơn. Cần phân tách loại query và đo latency từng nhóm.

### 11.2. Ước lượng dung lượng logic

```text
3 GB/day × 365 days × 2 years
= 2,190 GB
≈ 2.19 TB logical data
```

Dung lượng vật lý cần cấp lớn hơn hoặc khác đáng kể tùy index, row overhead, TOAST, nén, WAL, temp, free space, backup và replica. Không thể dùng 2,19 TB làm kích thước volume cuối cùng.

### 11.3. Phân tích read/write

85% read theo số lần gọi không đủ để quyết định dùng read replica. Trước hết cần biết:

- 85% đọc là point lookup hay báo cáo scan lớn?
- 15% ghi có cập nhật cùng hàng tồn kho không?
- Query đọc có yêu cầu read-after-write không?
- Ghi có tạo nhiều WAL hoặc cập nhật index lớn không?
- Báo cáo có thể chuyển sang analytical store không?

Nếu đa số đọc là point lookup ngắn, index/cache và một primary có thể đáp ứng tốt. Nếu có nhiều báo cáo scan lớn, tách analytical workload có thể hiệu quả hơn việc chỉ tăng số read replica.

### 11.4. Ước lượng mức đồng thời từ Little's Law

Giả sử 800 DB operations/giây và thời gian giữ connection trung bình 80 ms:

```text
Average DB operations in flight
= 800 × 0.080
= 64
```

64 là mức operation trung bình đang ở trong hệ thống theo giả định. Không nên kết luận pool cần đúng 64 connection. Cần đo phân bố latency, burst, query chạy song song, transaction nhiều câu và năng lực DBMS khi có 64 operation cùng hoạt động.

### 11.5. Kết luận kiến trúc ban đầu

Với dữ liệu quan hệ về đơn hàng, thanh toán và tồn kho, một relational DBMS có transaction và constraint là điểm bắt đầu hợp lý để thử nghiệm. Trước khi thêm công nghệ:

1. Tối ưu truy vấn và index theo workload.
2. Đo CPU, RAM, storage, lock và connection pool ở tải peak.
3. Kiểm thử scale-up.
4. Chuyển báo cáo nặng sang replica/warehouse nếu chúng ảnh hưởng OLTP.
5. Chỉ partition hoặc sharding khi số liệu chứng minh cần thiết.

Đây là giả thuyết kiến trúc để benchmark, không phải quyết định cuối cùng khi chưa có số liệu production.

## 12. Đo workload trong PostgreSQL

### 12.1. Kích thước database

```sql
SELECT
    current_database() AS database_name,
    pg_size_pretty(pg_database_size(current_database())) AS database_size;
```

Kích thước database là điểm tổng quan. Để tìm bảng lớn và index:

```sql
SELECT
    schemaname,
    relname,
    pg_size_pretty(pg_total_relation_size(relid)) AS total_size,
    pg_size_pretty(pg_relation_size(relid)) AS table_size,
    pg_size_pretty(pg_indexes_size(relid)) AS indexes_size
FROM pg_catalog.pg_statio_user_tables
ORDER BY pg_total_relation_size(relid) DESC
LIMIT 20;
```

### 12.2. Đếm kết nối theo ứng dụng và trạng thái

```sql
SELECT
    application_name,
    state,
    count(*) AS connections
FROM pg_stat_activity
WHERE backend_type = 'client backend'
GROUP BY application_name, state
ORDER BY application_name, state;
```

Đối chiếu với tổng pool của mọi instance. Các session idle in transaction kéo dài cần được điều tra vì có thể giữ snapshot hoặc lock.

### 12.3. Quan sát hoạt động đọc/ghi của bảng

```sql
SELECT
    relname,
    seq_scan,
    seq_tup_read,
    idx_scan,
    idx_tup_fetch,
    n_tup_ins,
    n_tup_upd,
    n_tup_del
FROM pg_stat_user_tables
ORDER BY n_tup_ins + n_tup_upd + n_tup_del DESC
LIMIT 20;
```

Đây là thống kê tích lũy; cần biết thời điểm reset và khoảng quan sát. Số seq_scan lớn không mặc nhiên là xấu: quét tuần tự có thể phù hợp với bảng nhỏ hoặc truy vấn đọc phần lớn dữ liệu.

### 12.4. Tìm truy vấn tốn thời gian

Nếu đã bật extension pg_stat_statements, có thể xem các query tiêu thụ tổng thời gian cao:

```sql
SELECT
    calls,
    round(total_exec_time::numeric, 2) AS total_ms,
    round(mean_exec_time::numeric, 2) AS mean_ms,
    rows,
    shared_blks_hit,
    shared_blks_read,
    left(query, 180) AS query_sample
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

Query có tổng thời gian cao có thể do chạy rất thường xuyên hoặc mỗi lần chạy đều chậm. Xem cả calls, mean_exec_time, số hàng và buffer; sau đó dùng EXPLAIN để phân tích query cụ thể.

### 12.5. Đọc kế hoạch truy vấn

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 123
ORDER BY created_at DESC
LIMIT 20;
```

EXPLAIN ANALYZE thực thi câu truy vấn. Chỉ chạy trên dữ liệu/môi trường phù hợp; với câu lệnh ghi, nó có thể thực sự thay đổi dữ liệu nếu không được rollback đúng cách. Đọc estimated rows, actual rows, loops, buffers và thời gian để tìm sai lệch thống kê hoặc scan không phù hợp.

## 13. Benchmark gần với thực tế

Benchmark tốt phải tái hiện được workload, phân bố dữ liệu và mức đồng thời dự kiến. Một phép đo chỉ chạy một SELECT trên bảng nhỏ trong cache không dự báo được hiệu năng production.

### 13.1. Chuẩn bị dữ liệu

- Kích thước dữ liệu gần quy mô mục tiêu hoặc có thể suy rộng hợp lý.
- Phân bố giá trị, độ lệch (skew), hot key và tỷ lệ NULL gần dữ liệu thật.
- Index, constraint, partition và schema giống dự kiến production.
- Dữ liệu đủ lớn để không luôn nằm trong cache nếu production working set lớn hơn RAM.

### 13.2. Chuẩn bị hỗn hợp truy vấn

Tạo workload có tỷ lệ đọc/ghi gần thực tế và bao gồm:

- Point lookup thường xuyên.
- Range query và pagination.
- JOIN nghiệp vụ.
- INSERT/UPDATE/DELETE.
- Transaction nhiều câu.
- Batch hoặc báo cáo nặng.
- Tác vụ nền chạy đồng thời.

Không chỉ đo câu SQL nhanh nhất; đo các luồng nghiệp vụ hoàn chỉnh.

### 13.3. Tăng tải theo từng nấc

1. Chạy tải nền thấp để lấy baseline.
2. Tăng số client/request theo từng nấc.
3. Giữ mỗi nấc đủ lâu để hệ thống ổn định.
4. Ghi throughput, p50/p95/p99, lỗi và timeout.
5. Theo dõi CPU, RAM, IOPS, cache, lock wait, connection wait và WAL.
6. Xác định điểm mà throughput không tăng nhưng latency tăng mạnh.
7. Lặp lại sau khi thay đổi index, pool, storage hoặc query.

### 13.4. Kiểm tra độ bền và phục hồi

Ngoài tốc độ, cần kiểm tra:

- DB restart hoặc failover khi có tải.
- Backup/restore với kích thước dữ liệu dự kiến.
- Replication lag trong giờ cao điểm.
- Hành vi khi pool cạn hoặc storage chậm.
- Khả năng phục hồi sau khi một batch ghi lỗi.
- Tính đúng đắn dữ liệu sau khi benchmark kết thúc.

Không benchmark bằng cách tạo tải không giới hạn trên production. Dùng môi trường staging hoặc cửa sổ kiểm thử được kiểm soát.

## 14. Quy trình ra quyết định lựa chọn giải pháp

```mermaid
flowchart TD
    A["Thu thập yêu cầu nghiệp vụ"] --> B["Mô tả pattern đọc và ghi"]
    B --> C["Ước lượng dữ liệu và tăng trưởng"]
    C --> D["Ước lượng người dùng và mức đồng thời"]
    D --> E["Xác định consistency, latency, availability"]
    E --> F["Chọn mô hình DB và kiến trúc ứng viên"]
    F --> G["Benchmark workload đại diện"]
    G --> H{"Đạt mục tiêu ở tải peak?"}
    H -->|"Có"| I["Đánh giá chi phí và khả năng vận hành"]
    H -->|"Không"| J["Tìm nút thắt và điều chỉnh"]
    J --> G
    I --> K["Chốt thiết kế và kế hoạch theo dõi"]
```

Thực hiện theo trình tự:

1. Xác định luồng nghiệp vụ và truy vấn quan trọng.
2. Đo read/write mix theo số lần gọi và tài nguyên tiêu thụ.
3. Tính dung lượng hiện tại, tăng trưởng, retention và bản sao.
4. Ước lượng peak throughput và concurrency.
5. Xác định consistency, transaction, latency, RPO/RTO và yêu cầu bảo mật.
6. Chọn một vài kiến trúc ứng viên phù hợp, không chọn quá nhiều sản phẩm cùng lúc.
7. Benchmark cùng dữ liệu, query mix, concurrency và SLA.
8. So sánh hiệu năng, chi phí, khả năng backup/restore, kỹ năng đội ngũ và độ phức tạp.
9. Chọn phương án có thể vận hành lâu dài và đặt ngưỡng theo dõi khi tải tăng.

### 14.1. Bảng so sánh phương án

| Tiêu chí | Phương án A | Phương án B | Cách đánh giá |
|---|---|---|---|
| Read latency p95/p99 | Đo thực tế | Đo thực tế | So với SLA |
| Write throughput | Đo thực tế | Đo thực tế | Có đạt peak không? |
| Transaction/consistency | Đối chiếu yêu cầu | Đối chiếu yêu cầu | Có bảo đảm nghiệp vụ không? |
| Dung lượng và tăng trưởng | Ước lượng/đo | Ước lượng/đo | Có đủ headroom không? |
| Concurrency | Benchmark | Benchmark | Có queue/lock contention không? |
| Backup/restore | Restore drill | Restore drill | Có đạt RPO/RTO không? |
| Vận hành | Kỹ năng, monitoring, upgrade | Kỹ năng, monitoring, upgrade | Đội ngũ có duy trì được không? |
| Tổng chi phí | Hạ tầng + license + vận hành | Hạ tầng + license + vận hành | Tính theo vòng đời |

Không chấm điểm theo cảm tính như “NoSQL nhanh hơn SQL”. Cần đặt trọng số theo yêu cầu thực tế và giữ lại bằng chứng đo được.

## 15. Những sai lầm thường gặp

| Sai lầm | Vì sao không đúng | Cách làm tốt hơn |
|---|---|---|
| Chọn DB theo xu hướng | Không gắn với query pattern và consistency | Mô tả workload trước |
| Dùng tổng số tài khoản làm số connection | Phần lớn tài khoản không truy cập cùng lúc | Đo concurrent requests và DB operations |
| Chỉ nhìn tỷ lệ SELECT/UPDATE | Không phản ánh chi phí từng query | Đo tổng thời gian, rows, buffers và I/O |
| Ước lượng storage chỉ bằng số hàng | Bỏ qua index, WAL, temp, backup và retention | Tính theo thành phần |
| Benchmark bằng dữ liệu nhỏ | Cache và phân bố không giống production | Dùng dữ liệu đại diện và tải peak |
| Tăng pool để chữa mọi vấn đề | Có thể làm DB quá nhiều session | Tìm pool wait, query latency và lock |
| Thêm read replica nhưng không kiểm tra consistency | Có thể trả dữ liệu cũ | Xác định read-after-write và replica lag |
| Shard quá sớm | Tăng độ phức tạp JOIN, transaction và vận hành | Tối ưu, scale-up và partition trước khi cần |
| Chỉ đo throughput | Bỏ qua p99 và lỗi ở tải cao | Đo cả latency percentile và error rate |
| Không tính job nền | Tải batch có thể tranh tài nguyên với API | Benchmark workload đồng thời |

## 16. Bài tập vận dụng

### Bài 1. Đọc hay ghi?

Một ứng dụng có 95% thao tác là SELECT và 5% là UPDATE. Tuy nhiên, một truy vấn báo cáo SELECT quét 50 triệu hàng mỗi phút.

**Câu hỏi:** Có thể kết luận hệ thống là read-light không? Cần đo thêm những gì trước khi chọn read replica hoặc warehouse?

### Bài 2. Dung lượng dữ liệu

Một hệ thống ghi 800.000 sự kiện mỗi ngày, kích thước logic trung bình 700 byte và giữ online 180 ngày.

1. Ước lượng dung lượng logic của dữ liệu trong 180 ngày.
2. Nêu ít nhất năm thành phần khiến dung lượng storage thực tế khác con số logic.

### Bài 3. Số người truy cập và connection

Ứng dụng có 50.000 tài khoản, 5.000 active users mỗi ngày và 600 concurrent users vào giờ cao điểm. Vì sao không nên cấu hình DB pool 600 connection ngay? Cần thu thập những số liệu nào?

### Bài 4. Định luật Little

Một dịch vụ tạo 250 DB operations/giây. Thời gian giữ connection trung bình là 0,2 giây.

1. Ước lượng số operation đang thực hiện trung bình.
2. Vì sao kết quả không phải cấu hình pool cuối cùng?

### Bài 5. Chọn mô hình lưu trữ

Một hệ thống quản lý đơn hàng cần transaction giữa order, order_items, inventory và payment; đồng thời có báo cáo doanh thu nhiều năm.

Đề xuất cách tổ chức storage cho workload giao dịch và phân tích. Nêu lợi ích và chi phí đồng bộ dữ liệu.

### Bài 6. Đánh giá benchmark

Một nhà cung cấp báo database đạt 100.000 SELECT/giây trong benchmark, nhưng không nêu kích thước dữ liệu, tỷ lệ ghi, p99 hay số client.

Hãy liệt kê các thông tin cần có để kết quả benchmark có thể dùng trong quyết định lựa chọn giải pháp.

<details>
<summary>Gợi ý đáp án</summary>

**Bài 1.** Không thể kết luận chỉ từ 95% SELECT. Truy vấn báo cáo scan 50 triệu hàng có thể chiếm phần lớn CPU/I/O và ảnh hưởng OLTP. Cần đo calls, total/mean execution time, p95/p99, rows, buffers, I/O, thời gian chạy, mức trùng với giờ cao điểm và độ mới dữ liệu chấp nhận được. Nếu báo cáo nặng, warehouse hoặc analytical replica có thể phù hợp hơn read replica dùng chung OLTP.

**Bài 2.**

```text
800,000 × 700 bytes × 180
= 100,800,000,000 bytes
≈ 100.8 GB (decimal, logical)
```

Storage thực tế còn phụ thuộc heap/page overhead, index, TOAST, WAL, temporary files, free space, compression, backup, snapshot và replica.

**Bài 3.** Concurrent users không đồng nghĩa tất cả cùng truy cập DB tại cùng thời điểm. Một request có thể không gọi DB hoặc chỉ giữ connection trong thời gian ngắn; pool quá lớn có thể làm DB quá tải. Cần đo requests/giây, DB operations/request, connection hold time, pool wait, query latency, số transaction đồng thời, CPU/RAM/IOPS, lock wait và tổng pool của mọi instance.

**Bài 4.**

```text
L = λ × W = 250 × 0.2 = 50 operations in flight
```

Đây là mức trung bình theo giả định. Cần xét burst, p95/p99, query chạy song song, transaction nhiều câu, background jobs và năng lực DBMS trước khi chọn pool size.

**Bài 5.** Dùng relational DBMS cho order, order_items, inventory và payment để bảo đảm transaction, foreign key và constraint. Đưa dữ liệu qua CDC/ETL sang analytical store hoặc warehouse dạng columnar để chạy báo cáo lịch sử. Đổi lại cần vận hành pipeline, xử lý lag, schema evolution, replay và xác định báo cáo chấp nhận dữ liệu trễ bao lâu.

**Bài 6.** Cần biết loại SELECT và query plan, schema/index, kích thước và phân bố dữ liệu, cache state, concurrency/client count, read/write mix, transaction pattern, throughput và latency p50/p95/p99, error/timeout rate, CPU/RAM/IOPS/network, thời gian chạy, warm-up, phiên bản/phần cứng, cấu hình pool và phương pháp đo. Cần benchmark cùng workload đại diện cho hệ thống dự kiến.

</details>

## 17. Tổng kết

- Lựa chọn DBMS bắt đầu từ workload và yêu cầu nghiệp vụ, không bắt đầu từ số tài khoản hay tên sản phẩm.
- Cần mô tả cách đọc: point lookup, range, JOIN, search, pagination, aggregate và analytical scan.
- Cần mô tả cách ghi: insert, update, delete, upsert, append-only, batch và mức contention.
- Tỷ lệ SELECT/ghi theo số lần gọi không thể hiện đầy đủ chi phí; hãy đo thời gian, rows, buffers, I/O và lock.
- Dung lượng cần tính dữ liệu logic, index, TOAST, WAL, temp, free space, backup, snapshot, replica và retention.
- Registered users, active users, concurrent requests, DB operations và open connections là các đại lượng khác nhau.
- Định luật Little giúp ước lượng concurrency trung bình từ throughput và thời gian giữ tài nguyên, nhưng không thay thế benchmark tải đỉnh.
- Chọn relational, document, key-value, wide-column hay columnar theo cấu trúc dữ liệu, transaction, consistency và access pattern.
- Scale-up, replica, partitioning và sharding có lợi ích cùng chi phí; chỉ áp dụng khi số liệu chứng minh cần thiết.
- Benchmark phải dùng dữ liệu, query mix, concurrency và điều kiện gần production; đo cả throughput, latency percentile, lỗi và khả năng vận hành.

Trước khi chốt giải pháp, hãy viết được một mô tả workload có số liệu: **đọc gì, ghi gì, bao nhiêu lần mỗi giây, dữ liệu tăng bao nhiêu mỗi ngày, bao nhiêu thao tác DB đồng thời và truy vấn cần phản hồi trong bao lâu**. Mô tả này là cơ sở để so sánh kiến trúc và kiểm chứng bằng benchmark.
