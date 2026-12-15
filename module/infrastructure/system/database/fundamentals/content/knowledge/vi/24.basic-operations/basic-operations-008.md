# Theo dõi kết nối, dung lượng, lỗi và truy vấn kéo dài

Một ứng dụng bắt đầu phản hồi chậm vào giờ cao điểm. Dashboard cho thấy số kết nối database tăng, ổ đĩa còn ít chỗ trống và một số truy vấn chạy lâu hơn bình thường. Nhóm vận hành cần biết liệu ba hiện tượng có liên quan hay không: truy vấn chậm có đang giữ connection và khóa quá lâu, connection pool có bị cạn, hay database đang phải ghi thêm dữ liệu tạm và log khiến dung lượng tăng nhanh?

Nếu chỉ nhìn một chỉ số, rất dễ xử lý sai. Tăng số connection có thể làm database quá tải hơn. Kill một truy vấn có thể làm rollback transaction lớn và kéo dài sự cố. Xóa file log thủ công có thể làm hỏng khả năng phục hồi. Một cảnh báo “disk 90%” cũng chưa cho biết file dữ liệu, transaction log, WAL hay vùng backup nào đang chiếm chỗ.

**Theo dõi vận hành database** là việc quan sát liên tục trạng thái kết nối, tải truy vấn, khóa, lỗi, dung lượng và khả năng phục hồi; từ đó phát hiện bất thường, xác định phạm vi ảnh hưởng và hành động theo quy trình an toàn.

Bài học thuộc chương **Vận hành cơ bản** của module DATABASE_FUNDAMENTALS. Ta sẽ học cách đọc các chỉ số quan trọng, phân biệt connection của ứng dụng với session trên server, phát hiện truy vấn kéo dài và blocking, theo dõi dung lượng, đọc lỗi và log, sử dụng các view giám sát phổ biến trong PostgreSQL, MySQL, SQL Server, Oracle và SQLite, rồi xây dựng cảnh báo và runbook phù hợp.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao cần theo dõi connection, query, lỗi và dung lượng cùng lúc.
- Phân biệt connection pool, connection đang mở, session đang chạy và request đang chờ.
- Theo dõi active/idle connections, pool wait, connection failures và giới hạn kết nối.
- Nhận diện truy vấn chậm, truy vấn kéo dài, transaction mở lâu và session chặn session khác.
- Theo dõi CPU, I/O, bộ nhớ, temporary space, data files, transaction log và WAL ở mức nhập môn.
- Đọc các chỉ số lỗi, timeout, deadlock và retry để tìm xu hướng bất thường.
- Dùng các view/công cụ giám sát phổ biến của năm DBMS.
- Thiết lập cảnh báo theo baseline, mức độ ảnh hưởng và thời gian kéo dài.
- Thực hiện kiểm tra ban đầu bằng truy vấn đọc dữ liệu, lưu bằng chứng và chuyển sự cố đúng nhóm.
- Tránh các thao tác vận hành nguy hiểm như kill session hoặc xóa file database khi chưa hiểu tác động.

## 2. Bức tranh quan sát vận hành

Một database phục vụ ứng dụng thường có các lớp:

```mermaid
flowchart TD
    A["Người dùng / API"] --> B["Application instances"]
    B --> C["Connection pools"]
    C --> D["Network / driver"]
    D --> E["Database sessions"]
    E --> F["SQL execution / transactions"]
    F --> G["Locks / memory / temporary work"]
    G --> H["Data files / log / WAL"]
    H --> I["Storage / backup / replica"]
    J["Metrics, logs, traces"] -.-> B
    J -.-> C
    J -.-> E
    J -.-> F
    J -.-> H
```

Cần theo dõi từ đầu đến cuối vì cùng một triệu chứng có thể có nguyên nhân khác nhau:

| Triệu chứng | Nguyên nhân có thể | Chỉ số cần xem |
|---|---|---|
| API chờ database | Pool cạn, network chậm, DB quá tải | Pool wait, connect latency, active sessions |
| Nhiều connection | Tăng tải hợp lệ, leak, pool quá lớn | Active/idle, tuổi connection, pool size |
| Query chậm | Plan kém, lock wait, I/O, CPU, dữ liệu tăng | Query duration, wait, reads, plan |
| Transaction log tăng | Giao dịch dài, ghi nhiều, backup/log truncation bị chặn | Log usage, open transaction, checkpoint/backup |
| Disk gần đầy | Data growth, index, log, temp, backup | File-level usage, free space, growth rate |
| Lỗi tăng đột ngột | Deploy, secret hết hạn, failover, resource exhaustion | Error rate, SQLSTATE/vendor code, deploy timeline |

**Không kết luận nguyên nhân chỉ từ một biểu đồ.** Hãy đối chiếu metric, log và trace trong cùng khoảng thời gian.

## 3. Connection: cần đếm đúng thứ đang được đếm

### 3.1. Connection pool ở ứng dụng

Connection pool giữ các kết nối đã tạo để nhiều request dùng lại. Một pool có thể có:

- **Maximum size:** số connection tối đa pool được phép quản lý.
- **Minimum/initial size:** số connection duy trì hoặc tạo ban đầu.
- **Active/in-use:** connection đang được request mượn.
- **Idle/available:** connection đang rảnh trong pool.
- **Pending/waiting borrowers:** request đang chờ connection.
- **Acquisition latency:** thời gian từ lúc yêu cầu mượn đến khi nhận được connection.
- **Creation/validation failures:** lỗi khi tạo hoặc kiểm tra connection.

Số connection trong pool không đồng nghĩa số query đang chạy. Một connection có thể idle trong khi vẫn được giữ ở ứng dụng; một request có thể chờ pool mà chưa tạo session mới trên server.

### 3.2. Session/connection trên DBMS

DBMS thường có thể báo số session đã kết nối, số session đang hoạt động, số session idle, số session đang chờ khóa hoặc I/O, và số kết nối bị từ chối.

Thuật ngữ khác nhau theo hệ quản trị. Một số hệ phân biệt connection, session, worker và request; không nên so sánh các con số nếu chưa biết định nghĩa.

### 3.3. Tổng pool trên nhiều instance

Nếu có nhiều instance ứng dụng, tổng số connection tối đa được tính từ tất cả pool:

`Tổng connection tiềm năng = số instance × max pool mỗi instance + connection của job/worker và công cụ quản trị`

Ví dụ 12 instance, mỗi instance max pool 30, cộng 40 connection cho job và công cụ quản trị, có thể tạo nhu cầu tới 400 connection. Nếu DBMS chỉ dành 350 slot cho ứng dụng, cấu hình này có thể vượt giới hạn.

Hãy dành phần capacity cho DBA, monitoring, migration, failover và tác vụ khẩn cấp. Không đặt tổng pool bằng đúng giới hạn server.

### 3.4. Vì sao connection tăng?

- Lượng request hoặc số worker tăng.
- Pool được cấu hình lớn hơn.
- Instance mới được triển khai nhưng pool cũ chưa giảm.
- Request giữ connection trong lúc gọi API bên ngoài.
- Transaction không được commit/rollback.
- Connection bị rò rỉ hoặc không được trả về pool.
- Query chậm làm connection bị giữ lâu hơn.
- Client tạo connection mới thay vì dùng pool.

Khi connection tăng, cần xem đồng thời active/idle và thời gian giữ connection. Idle cao có thể là pool được cấu hình rộng; active cao kèm pool wait có thể là pool saturation hoặc database xử lý không kịp.

## 4. Các trạng thái connection và dấu hiệu cần chú ý

| Trạng thái | Ý nghĩa | Cần điều tra khi |
|---|---|---|
| Active / Running | Đang thực thi câu lệnh | Tăng đột ngột hoặc query kéo dài |
| Idle | Không chạy câu lệnh tại thời điểm quan sát | Có quá nhiều session không cần thiết |
| Idle in transaction | Không chạy câu lệnh nhưng transaction vẫn mở | Giữ snapshot/lock, gây vacuum hoặc log bị giữ |
| Waiting / Blocked | Đang chờ lock, I/O hoặc tài nguyên | Thời gian chờ và số session bị ảnh hưởng tăng |
| Connecting / Authenticating | Đang tạo session hoặc xác thực | Connection churn hoặc auth failure |
| Aborted / Broken | Kết nối hoặc transaction không còn dùng bình thường | Pool tái sử dụng connection lỗi |
| Sleeping | Tên trạng thái trong một số DBMS; thường là session chưa có request đang chạy | Không đồng nghĩa connection bị rò rỉ |

Một session idle không nhất thiết là vấn đề; đó có thể là connection sẵn sàng trong pool. Session idle in transaction đáng chú ý hơn vì transaction chưa kết thúc dù ứng dụng không chạy SQL tại thời điểm đó.

## 5. Connection saturation và pool wait

### 5.1. Dấu hiệu pool bị cạn

- Số active connection gần max pool trong thời gian dài.
- Số request chờ mượn connection tăng.
- Acquisition timeout xuất hiện.
- Thời gian chờ pool tăng cùng với API latency.
- Connection được giữ lâu hơn baseline.
- Query hoặc transaction duration tăng.

### 5.2. Không vội tăng max pool

Tăng max pool chỉ có ích nếu DBMS còn capacity và nguyên nhân là pool quá nhỏ. Nếu database đã bão hòa CPU, I/O hoặc lock, thêm connection có thể tăng contention và làm tất cả request chậm hơn.

Điều tra theo thứ tự:

1. Pool có pending borrower không?
2. Active connection có thật sự chạy query hay đang chờ khóa?
3. Có connection leak hoặc transaction mở lâu không?
4. Query duration có tăng trước khi pool wait tăng không?
5. DBMS còn CPU, I/O và connection capacity không?
6. Số instance và tổng pool có phù hợp giới hạn server không?

### 5.3. Connection churn

Tỷ lệ tạo/đóng connection cao có thể làm tăng chi phí TCP/TLS/authentication và tạo tải cho listener. Theo dõi connection creation rate, connection lifetime, reconnect sau deploy/failover và lỗi handshake.

Pool cần kiểm tra connection stale theo chính sách của driver. Không đặt lifetime quá ngắn khiến mọi connection liên tục bị thay mới; cũng không giữ connection vô hạn nếu hạ tầng có idle timeout hoặc failover.

## 6. Theo dõi truy vấn kéo dài và truy vấn chậm

### 6.1. Long-running query và slow query không hoàn toàn giống nhau

- **Long-running query:** câu lệnh vẫn đang chạy hoặc session còn giữ trạng thái lâu hơn ngưỡng vận hành.
- **Slow query:** câu lệnh đã hoàn tất nhưng thời gian thực thi vượt ngưỡng/SLA.
- **High-frequency query:** mỗi lần chạy nhanh nhưng tổng thời gian/tải lớn do chạy rất thường xuyên.
- **Blocked query:** có thể không dùng CPU nhiều vì đang chờ một session khác giữ khóa.

Một query chạy 3 giây có thể bình thường trong batch ban đêm nhưng quá chậm đối với API cần phản hồi dưới 200 ms. Ngưỡng phải theo workload và SLA.

### 6.2. Các trường cần ghi nhận

- Query fingerprint hoặc normalized SQL.
- Database/schema và application/service name.
- Số lần thực thi.
- Mean, median, p95 và p99 duration.
- CPU time và elapsed time nếu có.
- Rows returned/affected.
- Logical reads, physical reads, writes.
- Wait type/event.
- Plan hash hoặc query plan identifier.
- Thời điểm bắt đầu, thời điểm kết thúc.
- Client/request ID ở dạng phù hợp.

Không log bind values nhạy cảm hoặc toàn bộ SQL có PII. Query fingerprint giúp gom các câu SQL cùng cấu trúc dù giá trị tham số khác nhau.

### 6.3. Percentile hữu ích hơn chỉ nhìn trung bình

Giả sử 99 request mất 50 ms nhưng một request mất 8 giây. Mean có thể vẫn trông chấp nhận được trong khi một số người dùng gặp độ trễ rất cao.

- p50: một nửa request nhanh hơn hoặc bằng mức này.
- p95: 95% request nhanh hơn hoặc bằng mức này.
- p99: 99% request nhanh hơn hoặc bằng mức này.

Theo dõi p95/p99 theo endpoint và query fingerprint để phát hiện tail latency.

### 6.4. Truy vấn chậm vì chờ không giống truy vấn chậm vì xử lý

Elapsed time có thể bao gồm thời gian chờ lock, I/O hoặc network. CPU time thấp nhưng elapsed cao thường gợi ý query đang chờ; CPU và logical reads cao có thể gợi ý xử lý nhiều dữ liệu hoặc plan kém. Cần xem wait event/type cùng plan và I/O.

## 7. Transaction dài và session blocking

### 7.1. Vì sao transaction mở lâu nguy hiểm?

Transaction mở lâu có thể giữ lock, ngăn cleanup/version cũ, giữ transaction log/WAL cần thiết, làm replica lag, tăng nguy cơ deadlock và khiến connection bị chiếm dụng.

Nguyên nhân thường gặp:

- Ứng dụng mở transaction rồi gọi API bên ngoài.
- Chờ người dùng xác nhận trong khi transaction còn mở.
- Quên COMMIT/ROLLBACK trên nhánh lỗi.
- Batch xử lý quá nhiều hàng trong một transaction.
- Session idle in transaction.
- Một transaction bị chờ lock lâu.

### 7.2. Blocking chain

Một session có thể chặn session thứ hai, rồi session thứ hai chặn thêm nhiều session. Cần tìm blocker gốc, không chỉ session đang chờ ở cuối chuỗi.

Thông tin quan trọng gồm session ID, blocker ID, thời gian chờ, loại lock/wait, câu lệnh liên quan, transaction start time và application name.

### 7.3. Deadlock khác blocking

- **Blocking:** một session chờ khóa do session khác giữ; có thể kết thúc khi blocker commit/rollback.
- **Deadlock:** các session chờ nhau theo chu trình; DBMS thường chọn một transaction làm victim để phá chu trình.

Một blocking kéo dài có thể gây sự cố mà không có deadlock. Không đợi deadlock alert mới điều tra lock wait.

### 7.4. Có nên kill session?

Không phải cứ query lâu là nên kill. Trước khi kết thúc session, cần biết:

- Session thuộc service/owner nào?
- Đang chạy câu lệnh đọc hay ghi?
- Có transaction chưa commit không?
- Rollback có thể mất bao lâu và tạo thêm I/O không?
- Session đang chặn bao nhiêu request?
- Có cách để ứng dụng tự hủy hoặc kết thúc transaction an toàn không?

Việc terminate/cancel session cần theo runbook và quyền vận hành. Một lệnh kill có thể làm rollback lớn, gây thêm tải hoặc ảnh hưởng nghiệp vụ.

## 8. Theo dõi dung lượng: nhìn file và tốc độ tăng

### 8.1. Tổng dung lượng không nói hết câu chuyện

Cần phân biệt:

- Data files: bảng, index và cấu trúc lưu trữ.
- Transaction log/WAL/redo: ghi nhận thay đổi và hỗ trợ phục hồi.
- Temporary files/tablespace: sort, hash, temp table và công việc tạm.
- Backup/archive: bản sao lưu và log lưu trữ.
- System metadata: catalog và cấu trúc quản trị.
- File của ứng dụng hoặc export đặt cùng volume: không thuộc DBMS nhưng vẫn chiếm disk.

Một database có file dữ liệu lớn chưa chắc sắp hết chỗ nếu còn free space bên trong file; ngược lại volume có thể đầy vì transaction log, temp hoặc backup.

### 8.2. Phân biệt file size và free space bên trong database

Ví dụ file dữ liệu 500 GB có 180 GB đang dùng và 320 GB free bên trong file. DBMS có thể tái sử dụng phần trống đó mà không cần mở rộng file ngay.

Nhưng nếu volume chứa file chỉ còn 5 GB, việc autogrowth có thể thất bại khi cần thêm chỗ. Cần theo dõi cả:

- Dung lượng file hiện tại.
- Dung lượng đã dùng bên trong file.
- Dung lượng trống của volume.
- Growth rate theo ngày/tuần.
- Autogrowth event và thời gian mở rộng.
- Giới hạn file/tablespace.
- Dung lượng dự kiến tới ngày đầy.

### 8.3. Dung lượng index và bảng

Index có thể chiếm dung lượng đáng kể, nhất là khi có nhiều index ít dùng hoặc index chứa cột rộng. Theo dõi top tables/indexes theo size và tốc độ tăng. Không xóa index chỉ dựa trên dung lượng; kiểm tra workload, dependency, usage statistics và khả năng tái tạo.

### 8.4. Transaction log, WAL và archive log

Log tăng có thể do lượng ghi lớn, transaction mở lâu, replication/backup chưa theo kịp hoặc checkpoint/log truncation bị chặn. Không xóa file log/WAL thủ công để giải phóng dung lượng.

Hãy xác định cơ chế log của DBMS, trạng thái backup/checkpoint/replication và runbook đúng phiên bản. Một file log cần thiết cho recovery; xóa sai có thể làm mất khả năng phục hồi.

### 8.5. Temporary space

Sort/hash lớn, truy vấn thiếu memory, báo cáo đồng thời hoặc temp table có thể làm temp space tăng. Theo dõi temp bytes/files, spill count, top query và thời điểm. Nếu temp tăng theo một truy vấn cụ thể, xem plan, số hàng trung gian và cột cần xử lý trước khi chỉ tăng dung lượng.

## 9. Theo dõi lỗi và sự kiện vận hành

### 9.1. Nhóm lỗi cần đếm

| Nhóm | Ví dụ | Chỉ số |
|---|---|---|
| Connection | Refused, reset, timeout | Connect failure rate |
| Authentication | Password sai, token hết hạn | Login failure rate |
| Capacity | Too many connections, out of memory | Resource rejection count |
| Query | Syntax error, timeout, cancellation | Statement error rate |
| Constraint | Unique/FK/Check violation | Constraint error rate theo loại |
| Concurrency | Deadlock, serialization, lock timeout | Deadlock/wait/retry rate |
| Storage | Disk full, I/O error, log full | Storage error và free space |
| Recovery | Crash recovery, failover, restore | Recovery duration và outcome |

Không phải mọi lỗi SQL đều là sự cố database. Constraint violation có thể là phản hồi nghiệp vụ bình thường; nhưng tăng đột ngột sau deploy có thể cho thấy bug ở ứng dụng.

### 9.2. Error rate cần có mẫu số

100 lỗi trong một phút có thể rất nghiêm trọng nếu chỉ có 200 request, nhưng ít đáng kể hơn nếu có 10 triệu request và đó là lỗi validation dự kiến. Theo dõi tỷ lệ lỗi trên tổng request, số tuyệt đối, loại lỗi và tác động người dùng.

### 9.3. Đối chiếu timeline

Khi lỗi tăng, đối chiếu với deploy ứng dụng hoặc migration schema, thay đổi cấu hình pool/timeout, DB restart/failover/backup, batch load và báo cáo định kỳ, tăng lưu lượng, thay đổi certificate/secret, storage expansion hoặc maintenance.

Timeline giúp phân biệt tương quan thời gian và nguyên nhân gốc; cần kiểm chứng bằng log/metrics trước khi kết luận.

## 10. Metrics nền tảng cần có

| Nhóm | Metric | Tại sao quan trọng |
|---|---|---|
| Connections | Total, active, idle, max, rejected | Nhận biết capacity và pool saturation. |
| Pool | Active, idle, pending, acquisition latency | Tìm request chờ và connection leak. |
| Query | Count, p50/p95/p99, errors, rows | Tìm slow query và thay đổi workload. |
| Transactions | Open duration, idle-in-transaction, rollback | Phát hiện transaction giữ tài nguyên. |
| Locks | Waiters, blockers, deadlocks, wait duration | Tìm contention và blocking chain. |
| CPU | Utilization, runnable queue | Phát hiện CPU saturation. |
| Memory/cache | Buffer/cache usage, memory pressure | Hiểu đọc đĩa và áp lực bộ nhớ. |
| I/O | Read/write latency, throughput, queue depth | Phân biệt CPU-bound và I/O-bound. |
| Storage | File size, used/free, volume free, growth | Dự báo hết dung lượng. |
| Logs | WAL/log usage, archive backlog, log backup | Phát hiện log bị giữ hoặc backup chậm. |
| Temporary | Temp space, spills, temp files | Tìm sort/hash/temp workload lớn. |
| Replication | Lag, queue/backlog, apply rate | Phát hiện replica chậm. |
| Recovery | Last backup, backup age, restore test | Xác nhận khả năng khôi phục. |

### 10.1. Cache hit ratio cần được đọc trong ngữ cảnh

Một cache hit ratio cao không bảo đảm query nhanh; query vẫn có thể xử lý quá nhiều hàng hoặc chờ khóa. Một tỷ lệ thấp cũng không tự động chứng minh cần thêm RAM; workload quét tuần tự lớn có thể đọc nhiều block từ storage một cách hợp lý.

Đọc cache metrics cùng physical reads, query shape, working set, I/O latency và loại truy vấn.

### 10.2. Connection count không phải throughput

Số session cao không có nghĩa database đang làm được nhiều công việc. Nhiều session có thể idle hoặc blocked. Throughput cần đo số transaction/query hoàn tất mỗi giây cùng latency và lỗi.

### 10.3. Không thu thập mọi thứ với tần suất quá dày

Polling quá thường xuyên trên catalog hoặc DMV có thể tạo tải và log lớn. Chọn sampling interval phù hợp, dùng extension/monitoring agent đã được kiểm chứng, giới hạn số dòng và tránh truy vấn chẩn đoán nặng trong lúc hệ thống đang quá tải.

## 11. PostgreSQL: các view và truy vấn quan sát phổ biến

Tên view và cột có thể thay đổi theo phiên bản; kiểm tra tài liệu của phiên bản đang chạy. Các truy vấn dưới đây chủ yếu đọc trạng thái hiện tại.

### 11.1. Xem session đang hoạt động và thời gian chạy

```sql
SELECT
    pid,
    usename,
    application_name,
    state,
    wait_event_type,
    wait_event,
    now() - query_start AS query_age,
    now() - xact_start AS transaction_age,
    left(query, 160) AS query_sample
FROM pg_stat_activity
WHERE pid <> pg_backend_pid()
ORDER BY query_start NULLS LAST;
```

Đọc kết quả:

- state cho biết active/idle/idle in transaction.
- wait_event_type và wait_event giúp hiểu session đang chờ gì.
- query_age là thời gian từ khi query bắt đầu nếu có query start.
- transaction_age cho biết transaction đã mở bao lâu.
- application_name giúp nhận diện service/client.

Query text có thể chứa literal nhạy cảm. Chỉ hiển thị/log ở mức được phép và tránh xuất toàn bộ câu lệnh ra dashboard công khai.

### 11.2. Xem session chặn session khác

```sql
SELECT
    blocked.pid AS blocked_pid,
    blocker.pid AS blocker_pid,
    now() - blocked.query_start AS blocked_query_age,
    blocked.wait_event_type,
    blocked.wait_event,
    left(blocked.query, 120) AS blocked_query,
    left(blocker.query, 120) AS blocker_query
FROM pg_stat_activity AS blocked
JOIN LATERAL unnest(pg_blocking_pids(blocked.pid)) AS p(blocker_pid)
    ON true
JOIN pg_stat_activity AS blocker
    ON blocker.pid = p.blocker_pid
ORDER BY blocked.query_start;
```

Truy vấn dùng pg_blocking_pids, có ở các phiên bản PostgreSQL hỗ trợ hàm này. Nó giúp thấy blocker trực tiếp; cần lần tiếp chuỗi nếu blocker cũng đang chờ session khác.

### 11.3. Xem thống kê database

```sql
SELECT
    datname,
    numbackends,
    xact_commit,
    xact_rollback,
    blks_read,
    blks_hit,
    deadlocks,
    temp_files,
    temp_bytes,
    stats_reset
FROM pg_stat_database
WHERE datname = current_database();
```

Đây là các bộ đếm tích lũy kể từ lần reset statistics gần nhất. Hãy so sánh delta giữa hai lần lấy mẫu cùng khoảng thời gian, không coi bộ đếm tích lũy là tốc độ tức thời.

### 11.4. Xem dung lượng database

```sql
SELECT
    current_database() AS database_name,
    pg_size_pretty(pg_database_size(current_database())) AS database_size;
```

Để xem bảng kèm index/toast, có thể dùng pg_total_relation_size trên các quan hệ được chọn. Kích thước database không cho biết dung lượng volume còn trống; cần giám sát filesystem/storage riêng.

### 11.5. Query statistics

Extension pg_stat_statements có thể tổng hợp số lần chạy, thời gian và I/O theo query fingerprint. Extension cần được cài đặt/cấu hình phù hợp; không giả định có sẵn ở mọi instance. Dùng nó để tìm query có tổng thời gian lớn hoặc p95 cao, sau đó lấy execution plan riêng.

## 12. MySQL: connection, statement và storage

### 12.1. Xem session

```sql
SHOW FULL PROCESSLIST;
```

Kết quả hiển thị thread/session, user, host, database, command, time, state và query. Cần quyền phù hợp; query text có thể chứa dữ liệu nhạy cảm.

### 12.2. Xem status connection và lỗi

```sql
SHOW GLOBAL STATUS
WHERE Variable_name IN (
    'Threads_connected',
    'Threads_running',
    'Max_used_connections',
    'Connections',
    'Aborted_connects',
    'Slow_queries',
    'Created_tmp_disk_tables'
);
```

Đây là bộ đếm/trạng thái toàn server. Max_used_connections là mức cao nhất đã quan sát trong khoảng counter còn hiệu lực; hãy đọc cùng max_connections và pool metrics.

### 12.3. Xem transaction InnoDB đang mở

```sql
SELECT
    trx_id,
    trx_state,
    trx_started,
    TIMESTAMPDIFF(SECOND, trx_started, NOW()) AS transaction_seconds,
    trx_wait_started,
    trx_mysql_thread_id,
    trx_query
FROM information_schema.innodb_trx
ORDER BY trx_started;
```

View này hữu ích để tìm transaction dài và transaction đang chờ. Cấu trúc cột/quyền truy cập phụ thuộc phiên bản MySQL.

### 12.4. Xem dung lượng bảng và index

```sql
SELECT
    table_schema,
    table_name,
    data_length,
    index_length,
    data_free
FROM information_schema.tables
WHERE table_schema = DATABASE()
ORDER BY data_length + index_length DESC
LIMIT 20;
```

Các giá trị là metadata/ước lượng theo engine và có thể không phản ánh chính xác dung lượng filesystem có thể thu hồi. Đối chiếu với công cụ hệ điều hành và cấu hình tablespace.

### 12.5. Performance Schema

Performance Schema và sys schema có thể tổng hợp statement digest, waits, locks và I/O. Chúng cần được bật/cấu hình và có overhead nhất định. Ưu tiên summary theo digest để tìm workload; dùng processlist và transaction views để điều tra session cụ thể.

## 13. SQL Server: DMV và Query Store

### 13.1. Xem request đang chạy

```sql
SELECT
    r.session_id,
    s.login_name,
    s.host_name,
    s.program_name,
    r.status,
    r.command,
    r.total_elapsed_time,
    r.cpu_time,
    r.logical_reads,
    r.reads,
    r.writes,
    r.wait_type,
    r.wait_time,
    r.blocking_session_id,
    SUBSTRING(
        t.text,
        (r.statement_start_offset / 2) + 1,
        (
            (CASE r.statement_end_offset
                WHEN -1 THEN DATALENGTH(t.text)
                ELSE r.statement_end_offset
             END - r.statement_start_offset) / 2
        ) + 1
    ) AS running_statement
FROM sys.dm_exec_requests AS r
JOIN sys.dm_exec_sessions AS s
    ON s.session_id = r.session_id
CROSS APPLY sys.dm_exec_sql_text(r.sql_handle) AS t
WHERE r.session_id <> @@SPID
ORDER BY r.total_elapsed_time DESC;
```

Các DMV yêu cầu quyền server state phù hợp tùy phiên bản. Query text có thể chứa literal nhạy cảm. blocking_session_id giúp nhận diện blocker trực tiếp.

### 13.2. Xem dung lượng file database

```sql
SELECT
    name,
    type_desc,
    size * 8.0 / 1024 AS size_mb,
    CASE
        WHEN type_desc = 'ROWS'
        THEN FILEPROPERTY(name, 'SpaceUsed') * 8.0 / 1024
    END AS data_used_mb,
    physical_name
FROM sys.database_files;
```

Đây là thông tin file trong database hiện tại. Cần phân biệt file data, file log và dung lượng volume thực tế.

### 13.3. Query Store

Query Store lưu lịch sử query, plan và runtime statistics khi được bật. Nó giúp so sánh hiệu năng trước/sau deploy, tìm plan regression và xác định query có tổng thời gian hoặc số lần chạy lớn.

Query Store có thể chiếm dung lượng riêng; theo dõi retention, capture mode và giới hạn storage để tránh chính công cụ quan sát trở thành nguồn tăng dung lượng.

## 14. Oracle Database: session, SQL và tablespace

### 14.1. Xem session và wait

```sql
SELECT
    sid,
    serial#,
    username,
    status,
    machine,
    program,
    sql_id,
    event,
    wait_class,
    seconds_in_wait,
    blocking_session,
    last_call_et
FROM v$session
WHERE type = 'USER'
ORDER BY last_call_et DESC;
```

v$session cung cấp trạng thái session, SQL ID, wait event và blocker. Quyền truy cập các dynamic performance views phụ thuộc grant và môi trường.

### 14.2. Xem thao tác dài

```sql
SELECT
    sid,
    serial#,
    opname,
    sofar,
    totalwork,
    units,
    elapsed_seconds,
    time_remaining
FROM v$session_longops
WHERE totalwork > 0
  AND sofar < totalwork
ORDER BY elapsed_seconds DESC;
```

Không phải mọi query dài đều xuất hiện trong v$session_longops; view này ghi nhận một số thao tác có tiến độ được DBMS theo dõi.

### 14.3. Xem dung lượng datafile và free space

```sql
SELECT
    tablespace_name,
    SUM(bytes) / 1024 / 1024 AS allocated_mb
FROM dba_data_files
GROUP BY tablespace_name
ORDER BY allocated_mb DESC;
```

```sql
SELECT
    tablespace_name,
    SUM(bytes) / 1024 / 1024 AS free_mb
FROM dba_free_space
GROUP BY tablespace_name
ORDER BY free_mb;
```

Hai truy vấn này cho allocated/free extents theo tablespace. Cần xem autoextend/maxsize, temporary tablespace, undo, recovery area và dung lượng filesystem/ASM theo kiến trúc triển khai.

## 15. SQLite: vận hành database nhúng

SQLite thường chạy trong tiến trình ứng dụng, không có mô hình server session và connection pool giống PostgreSQL/MySQL. Cần theo dõi ở cả ứng dụng lẫn file database.

### 15.1. Dung lượng và page usage

```sql
PRAGMA page_count;
PRAGMA page_size;
PRAGMA freelist_count;
PRAGMA journal_mode;
```

Ước lượng kích thước file chính bằng page_count nhân page_size. File WAL/journal có thể làm tổng dung lượng thực tế lớn hơn file database chính.

### 15.2. Busy và locked

Theo dõi lỗi SQLITE_BUSY/SQLITE_LOCKED, thời gian chờ và số lần retry. SQLite cho phép nhiều reader nhưng chỉ một writer tại một thời điểm. Busy timeout có thể giúp chờ ngắn; nếu write contention kéo dài, cần giảm thời gian transaction, gom ghi hoặc cân nhắc kiến trúc phù hợp.

### 15.3. WAL và checkpoint

Nếu dùng WAL mode, theo dõi kích thước file WAL và checkpoint. Reader lâu có thể ngăn checkpoint thu hồi một phần WAL. Không xóa file WAL khi database đang hoạt động; dùng cơ chế checkpoint SQLite theo tài liệu và kiểm tra trạng thái kết nối trước.

### 15.4. Đo thời gian câu lệnh ở ứng dụng

Có thể dùng tracing/profiling API của SQLite hoặc instrumentation ở lớp truy cập dữ liệu để ghi thời gian statement, số lần chạy, lỗi busy/locked và transaction duration. Vì không có server process tập trung, metrics thường cần được xuất từ từng tiến trình ứng dụng.

## 16. Phân biệt CPU-bound, I/O-bound và lock-bound

| Dấu hiệu | Khả năng | Kiểm tra tiếp |
|---|---|---|
| CPU cao, query active, logical reads cao | CPU-bound hoặc xử lý quá nhiều hàng | Plan, cardinality, sort/hash, query frequency |
| CPU thấp, elapsed cao, wait I/O | I/O-bound | Read/write latency, queue depth, cache, storage |
| CPU thấp, nhiều session blocked | Lock-bound | Blocking chain, transaction age, lock owner |
| Pool wait cao, DB session thấp | Pool/app-bound | Leak, request giữ connection, pool config |
| DB connections cao, throughput không tăng | Contention hoặc quá nhiều concurrent work | Active vs idle, waits, CPU/I/O, queue |
| Temp/log tăng nhanh | Spill, transaction dài hoặc workload ghi lớn | Top query, transaction age, log/checkpoint state |

Không chẩn đoán chỉ dựa trên CPU. Một database có CPU thấp vẫn có thể không đáp ứng vì chờ storage hoặc khóa.

## 17. Thiết kế cảnh báo có ích

### 17.1. Cảnh báo theo ngưỡng và thời gian

Cảnh báo nên có metric và phạm vi (instance/database/service), ngưỡng, thời gian duy trì ngưỡng, mức độ severity, link dashboard/log/runbook, người hoặc nhóm nhận, và hướng dẫn kiểm tra ban đầu.

Ví dụ: pool pending borrower lớn hơn 0 liên tục 5 phút; connection utilization vượt ngưỡng trong 10 phút; disk free dưới mức dự phòng; p95 query duration tăng gấp nhiều lần baseline; deadlock rate tăng đột ngột.

### 17.2. Ngưỡng chỉ là điểm khởi đầu

Mốc 70%, 80% hay 90% không phù hợp cho mọi hệ thống. Một database có workload ổn định và khả năng mở rộng tốt khác với hệ thống có burst, failover và log growth lớn.

Thiết lập ngưỡng dựa trên baseline theo giờ/ngày/tuần, tốc độ tăng và thời gian còn lại trước khi hết tài nguyên, khả năng autogrowth và thời gian cấp thêm storage, SLA latency/throughput, capacity dành cho failover/maintenance và mức độ ảnh hưởng khi chạm giới hạn.

### 17.3. Alert về dung lượng nên dự báo

Không chỉ cảnh báo disk 90%. Hãy tính gần đúng:

`Thời gian tới khi đầy = dung lượng trống / tốc độ tăng trung bình`

Ví dụ volume còn 100 GB và tăng trung bình 20 GB/ngày thì còn khoảng 5 ngày nếu tốc độ không đổi. Đây là ước lượng, cần tính biến động, log burst, backup và thời gian cấp thêm storage.

### 17.4. Tránh alert fatigue

Gom nhiều sự kiện cùng nguyên nhân, dùng deduplication/suppression hợp lý, phân biệt warning với critical, và gắn cảnh báo với tác động. Một cảnh báo lặp mỗi phút mà không có hành động rõ ràng sẽ bị bỏ qua.

## 18. Runbook điều tra khi database chậm

Khi nhận alert database latency tăng:

1. Xác định phạm vi: một endpoint, một database hay toàn hệ thống?
2. Kiểm tra thời điểm bắt đầu và các deploy/maintenance gần đó.
3. Xem p95/p99, throughput và error rate.
4. Kiểm tra pool active/idle/pending và connection failures.
5. Xem session active, long-running và idle in transaction.
6. Tìm blocking chain và wait event.
7. Xác định top query theo tổng thời gian, thời gian mỗi lần và I/O.
8. Kiểm tra CPU, memory pressure, storage latency và temp usage.
9. Kiểm tra file/log growth, disk free và replication lag.
10. Thu thập bằng chứng trước khi cancel/terminate session.
11. Áp dụng biện pháp đã được phê duyệt và theo dõi tác động.
12. Sau sự cố, ghi nguyên nhân, thời lượng, ảnh hưởng và hành động phòng ngừa.

Nếu database vẫn xử lý giao dịch, ưu tiên chẩn đoán bằng truy vấn đọc và dashboard. Tránh chạy thêm query profiling nặng hoặc dump toàn bộ process list liên tục trong lúc hệ thống quá tải.

## 19. Runbook khi dung lượng gần đầy

1. Xác định volume/tablespace/file nào gần đầy.
2. Phân biệt data, index, log/WAL, temp, backup và archive.
3. Xem tốc độ tăng và thời điểm dự kiến chạm giới hạn.
4. Kiểm tra transaction mở lâu, backup/checkpoint/replication và temp query.
5. Xác định file có thể autogrow không, giới hạn maxsize và volume có đủ chỗ không.
6. Kiểm tra backup/archive retention theo chính sách.
7. Lập kế hoạch mở rộng storage hoặc xử lý đúng loại dữ liệu.
8. Xác minh backup/restore và replication trước/sau thay đổi.
9. Theo dõi dung lượng, log truncation/checkpoint và cảnh báo sau xử lý.

**Không xóa file database, transaction log, WAL hoặc archive log bằng thao tác filesystem thủ công.** Dùng công cụ và quy trình của DBMS; nếu không chắc, chuyển DBA/on-call có thẩm quyền.

## 20. Lịch theo dõi định kỳ

| Tần suất | Việc kiểm tra |
|---|---|
| Liên tục | Connection/pool saturation, latency, error rate, deadlock, disk alert, replication health |
| Hàng ngày | Slow query, long transaction, storage growth, backup status, failed jobs |
| Hàng tuần | Top tables/indexes, query trends, pool sizing, stale connections, alert noise |
| Hàng tháng | Capacity forecast, retention, index growth, restore test, threshold review |
| Sau deploy/migration | Error/latency regression, plan change, connection churn, schema/constraint mismatch |
| Sau failover/restore | Connection recovery, replication state, data integrity, backup chain and application readiness |

Tần suất phải phù hợp mức độ quan trọng của hệ thống. Database nghiệp vụ cốt lõi có thể cần theo dõi và trực on-call liên tục; môi trường phát triển có thể dùng lịch nhẹ hơn.

## 21. Bảo mật khi giám sát

Metrics và log cũng có thể chứa thông tin nhạy cảm:

- Query text có thể chứa email, số tài khoản hoặc dữ liệu người dùng.
- Connection string có thể chứa username/password.
- Hostname, IP và tên schema có thể tiết lộ topology.
- Session metadata có thể cho biết người dùng hoặc tenant.
- Log lỗi có thể chứa bind values và stack trace.

Áp dụng quyền đọc tối thiểu, mask/redact dữ liệu, giới hạn thời gian lưu, audit truy cập và phân tách dashboard vận hành với dashboard người dùng. Không cấp quyền DBA chỉ để đọc một vài metrics nếu DBMS có role monitoring phù hợp.

## 22. Những ngộ nhận thường gặp

| Ngộ nhận | Vì sao sai | Cách hiểu đúng |
|---|---|---|
| Nhiều connection nghĩa là database khỏe | Có thể nhiều session đang idle hoặc blocked | Xem active/idle, throughput và wait |
| Pool cạn thì cứ tăng max pool | Có thể DBMS đã quá tải | Tìm nguyên nhân giữ connection và capacity |
| Query chạy lâu chắc đang dùng CPU | Có thể chỉ đang chờ lock hoặc I/O | Đọc elapsed, CPU và wait event |
| Session idle luôn là leak | Pool thường giữ connection idle để tái sử dụng | Xem tuổi, pool ownership và transaction state |
| Disk file lớn nghĩa database sắp đầy | File có thể còn free space bên trong | Xem file usage và volume free riêng |
| Log file lớn có thể xóa bằng filesystem | Có thể phá recovery chain hoặc làm DBMS lỗi | Dùng backup/checkpoint/log management đúng DBMS |
| Cache hit ratio cao nghĩa mọi query nhanh | Query có thể xử lý quá nhiều hàng hoặc chờ khóa | Kết hợp plan, latency và I/O |
| Chỉ cần xem trung bình query time | Tail latency có thể rất xấu | Theo dõi p95/p99 và fingerprint |
| Kill query lâu là cách tối ưu | Có thể rollback lớn hoặc gây lỗi nghiệp vụ | Xác định blocker, owner và tác động trước |
| Monitoring chỉ cần cài dashboard | Không có runbook thì alert không dẫn tới hành động | Gắn metric với owner, severity và quy trình |

## 23. Bài tập tình huống

**Tình huống 1 — Pool wait.** API latency tăng, pool active đạt max và pending borrower tăng, nhưng database chỉ có ít query active. Cần kiểm tra điều gì?

**Gợi ý:** connection có thể bị giữ trong ứng dụng, transaction chưa đóng, hoặc code chờ thao tác ngoài DB khi đang giữ connection. Kiểm tra acquisition/hold time, leak và idle-in-transaction.

**Tình huống 2 — Nhiều connection idle.** DB có 300 session nhưng chỉ 12 session active. Có nên kill 288 session idle?

**Gợi ý:** không. Chúng có thể thuộc pool và sẵn sàng tái sử dụng. Xem pool config, tuổi connection, transaction state và giới hạn tổng.

**Tình huống 3 — Query elapsed cao, CPU thấp.** Một truy vấn mất 30 giây nhưng CPU chỉ 200 ms. Khả năng nào cần xem?

**Gợi ý:** lock wait, I/O wait, network hoặc chờ tài nguyên. Đọc wait event/type, blocker và storage latency.

**Tình huống 4 — Disk gần đầy.** Volume còn 8 GB, file data còn free space bên trong nhưng transaction log đang tăng nhanh. Cần kiểm tra gì?

**Gợi ý:** transaction dài, log backup/checkpoint, replication hoặc cơ chế truncation của DBMS. Không xóa log bằng filesystem.

**Tình huống 5 — Connection tăng sau deploy.** Sau khi triển khai thêm 5 instance, số connection tăng tương ứng. Cần kiểm tra cấu hình nào?

**Gợi ý:** tổng pool tối đa trên mọi instance, worker/job connections và phần reserve cho quản trị/failover. Đừng chỉ nhìn pool của một instance.

**Tình huống 6 — Deadlock tăng.** Dashboard ghi deadlock tăng sau khi thêm tính năng chuyển tiền. Cần xem gì?

**Gợi ý:** transaction và thứ tự lấy khóa, query liên quan, index và tần suất cạnh tranh. Dùng deadlock graph/log theo DBMS để tìm chu trình.

**Tình huống 7 — Query chậm theo p99.** p50 vẫn ổn nhưng p99 tăng từ 300 ms lên 8 giây. Trung bình gần như không đổi. Có thể kết luận hệ thống bình thường không?

**Gợi ý:** không. Một nhóm nhỏ request có tail latency nghiêm trọng. Phân tích theo query fingerprint, tham số, tenant, wait và thời điểm.

**Tình huống 8 — MySQL Max_used_connections.** Giá trị Max_used_connections cao nhưng Threads_connected hiện tại thấp. Điều đó nói lên điều gì?

**Gợi ý:** đây là mức cao nhất đã quan sát trong khoảng counter còn hiệu lực; hiện tại số kết nối có thể đã giảm. So sánh với max_connections và lịch sử pool/load.

**Tình huống 9 — PostgreSQL idle in transaction.** Một session không chạy query nhưng transaction_age là 40 phút. Vì sao cần chú ý?

**Gợi ý:** transaction giữ snapshot/lock và có thể ngăn cleanup phiên bản cũ. Xác định owner và đường code quên kết thúc transaction.

**Tình huống 10 — SQL Server blocking.** Một số request có blocking_session_id giống nhau. Nên xem gì trước khi kill blocker?

**Gợi ý:** xác định session owner, query/transaction, thời gian mở, loại khóa và số request bị ảnh hưởng; cân nhắc rollback cost và runbook.

**Tình huống 11 — Oracle longops.** Không thấy một query chậm trong v$session_longops. Có thể kết luận không có query dài?

**Gợi ý:** không. View này chỉ ghi nhận một số thao tác có tiến độ; cần kết hợp v$session, SQL ID, wait và công cụ lịch sử.

**Tình huống 12 — SQLite WAL lớn.** Ứng dụng dùng WAL mode, file WAL tăng liên tục. Cần kiểm tra gì?

**Gợi ý:** reader lâu có thể cản checkpoint; kiểm tra transaction/reader duration, checkpoint status và cách ứng dụng đóng statement. Không xóa WAL khi DB đang hoạt động.

**Tình huống 13 — Slow query tăng sau migration.** Số lần chạy không đổi nhưng p95 tăng sau migration. Hướng điều tra?

**Gợi ý:** so execution plan, statistics, index, schema và query fingerprint trước/sau; kiểm tra data distribution và parameter sensitivity.

**Tình huống 14 — Temp space tăng.** Temp files tăng mạnh khi báo cáo chạy đồng thời. Cần kiểm tra gì?

**Gợi ý:** top query, sort/hash spill, số hàng trung gian, memory và concurrency. Xem có thể giảm dữ liệu đầu vào hoặc chạy báo cáo theo lịch không.

**Tình huống 15 — Alert disk 85%.** Một volume tăng đều 3 GB/ngày và còn 60 GB. Ước lượng thời gian tới khi đầy là bao lâu nếu tốc độ giữ nguyên?

**Gợi ý:** khoảng 20 ngày. Đây là dự báo đơn giản; cần thêm dự phòng cho burst, log, backup và thời gian mở rộng storage.

## Tổng kết

**Theo dõi database cần kết hợp connection, query, transaction, lỗi và dung lượng.** Connection count phải được đọc cùng active/idle và pool wait; query duration phải được đọc cùng CPU, I/O và wait; dung lượng phải phân biệt file data, index, log/WAL, temp, backup và free space của volume.

Các view như pg_stat_activity, Performance Schema, SQL Server DMVs, Oracle dynamic performance views và SQLite PRAGMA giúp quan sát trạng thái theo từng DBMS. Chúng cần được dùng với quyền phù hợp, tần suất hợp lý và hiểu biết về phiên bản. Metrics, logs và traces nên liên kết với service/request để tìm nguyên nhân, nhưng phải bảo vệ query text, bind values và thông tin kết nối.

Khi có sự cố, hãy khoanh vùng, kiểm tra bằng chứng đọc trước, xác định blocker hoặc tài nguyên bị cạn, rồi làm theo runbook. Không tăng pool, kill session hay xóa file log chỉ dựa trên một chỉ số. **Theo dõi tốt giúp phát hiện sớm, dự báo capacity và xử lý sự cố có kiểm soát trước khi người dùng bị ảnh hưởng trên diện rộng.**

