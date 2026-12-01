# Phát hiện cạn kết nối, khóa kéo dài và truy vấn gây tắc nghẽn

Các tác vụ nền thường xử lý dữ liệu theo lô, đọc và ghi nhiều bảng, giữ transaction lâu hơn một request tương tác và chạy đồng thời trên nhiều worker. Khi connection pool cạn, transaction giữ khóa quá lâu hoặc một truy vấn tiêu tốn tài nguyên bất thường, độ trễ có thể lan từ database sang hàng đợi, worker và cuối cùng tới trải nghiệm người dùng. Nếu chỉ nhìn một chỉ số như CPU hoặc số connection, người trực rất dễ xử lý nhầm lớp nguyên nhân.

Bài học này thuộc phạm vi **DEVOPS_ALERTING_STRATEGY**: thiết kế cảnh báo vận hành có thể hành động từ tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Mục tiêu là nhận biết sớm ba dạng tắc nghẽn, xác định đúng nơi đang chờ, định tuyến cảnh báo tới đội sở hữu và cung cấp runbook đủ an toàn để giảm tác động trong khi điều tra.

Sau bài học, người học có thể:

- Phân biệt ứng dụng chờ connection, database chờ lock và truy vấn chạy chậm.
- Đọc các chỉ số pool, session, transaction, lock wait, query latency và queue backlog trong cùng một timeline.
- Tìm session đang chặn, transaction mở lâu và truy vấn có chi phí cao bằng công cụ quan sát của database.
- Chọn biện pháp giảm tác động phù hợp với từng loại nghẽn, hiểu rủi ro trước khi hủy query hoặc kết thúc session.
- Thiết kế ngưỡng cảnh báo dựa trên thời gian chờ, mức sử dụng tài nguyên, SLO và tác động người dùng.
- Kiểm thử đường truyền cảnh báo từ metric tới đội trực và runbook.

## 1. Nhận diện ba lớp tắc nghẽn

Một request hoặc job có thể đi qua nhiều bước: lấy connection từ pool, gửi câu lệnh tới database, chờ khóa, thực thi kế hoạch truy vấn, đọc/ghi dữ liệu và trả connection về pool. Thời gian tổng thể vì vậy không đồng nghĩa với thời gian database thực thi SQL.

| Dấu hiệu | Lớp đang có vấn đề | Câu hỏi cần trả lời |
|---|---|---|
| Connection acquisition wait tăng, pool hết connection khả dụng, request timeout trước khi query bắt đầu | Ứng dụng hoặc connection pool | Connection đang được giữ bởi request/job nào? Có leak, concurrency tăng hoặc transaction giữ connection quá lâu không? |
| Session ở trạng thái chờ lock, nhiều session bị một session khác chặn, transaction age tăng | Cơ chế khóa và transaction trong database | Session nào giữ khóa? Transaction bắt đầu khi nào? Nó còn làm việc hay đang idle trong transaction? |
| Query execution time, I/O, CPU, số hàng đọc hoặc temp spill tăng; query plan bất lợi | Truy vấn và năng lực database | Query nào tiêu tốn tài nguyên? Có thay đổi dữ liệu, kế hoạch thực thi, thống kê hoặc lưu lượng không? |

Ba dạng này có thể xảy ra đồng thời. Một truy vấn chậm giữ connection lâu; connection bị giữ làm pool cạn; job mới phải chờ pool và backlog tăng. Một transaction mở lâu có thể giữ lock, chặn nhiều truy vấn khác và làm hàng loạt worker giữ connection trong lúc chờ. Vì vậy, cần tìm điểm chờ đầu tiên trong chuỗi thay vì chỉ xử lý triệu chứng cuối cùng.

### Đừng nhầm các khoảng thời gian

- **Pool acquisition time:** thời gian ứng dụng chờ lấy connection khả dụng.
- **Query execution time:** thời gian database xử lý câu lệnh sau khi đã nhận query.
- **Lock wait time:** phần thời gian query/session chờ một transaction khác nhả khóa.
- **Transaction duration:** thời gian từ khi transaction bắt đầu đến khi commit hoặc rollback; có thể dài dù session không chạy query liên tục.
- **End-to-end job duration:** thời gian từ lúc job được nhận tới lúc hoàn tất, bao gồm thời gian chờ queue, pool, lock, query và xử lý ở ứng dụng.

Nếu chỉ đo thời gian query ở database, hệ thống có thể bỏ sót thời gian chờ pool ở phía ứng dụng. Nếu chỉ đo thời gian job, người trực không biết phần thời gian nào đang chiếm ưu thế. Nên thu thập cả số liệu theo từng lớp và liên kết bằng service, database, job type, worker, vùng và khoảng thời gian.

## 2. Xác định tác động trước khi điều tra sâu

Một database có CPU cao không tự động đồng nghĩa người dùng đang bị ảnh hưởng. Ngược lại, pool có thể cạn ở một service nhỏ dù database tổng thể vẫn còn CPU và connection capacity. Hãy bắt đầu từ các hành trình nghiệp vụ và SLO liên quan:

- Request hoặc job quan trọng có đang timeout, thất bại hoặc xử lý chậm hơn cam kết không?
- Tuổi của message/job cũ nhất có tăng tới mức đe dọa SLA xử lý không?
- Tỷ lệ hoàn tất, throughput và số job lỗi có thay đổi so với baseline không?
- Ảnh hưởng chỉ tập trung ở một worker group, tenant, database, shard hay lan rộng?
- Error budget của SLO liên quan đang bị tiêu thụ với tốc độ nào?

| Tình trạng | Ưu tiên phản ứng |
|---|---|
| Pool acquisition timeout gây lỗi request hoặc job quan trọng; backlog tăng nhanh | Giảm tác động ngay, kiểm tra pool và mức concurrency; chuyển cấp nếu không có biện pháp an toàn đã biết |
| Lock wait kéo dài chặn luồng nghiệp vụ hoặc làm transaction queue tăng | Xác định blocker và phạm vi bị chặn; phối hợp chủ sở hữu transaction trước khi cancel/terminate |
| Một query chậm gây tải cao, nhiều workload khác bắt đầu chậm theo | Khoanh vùng query và workload; cân nhắc giới hạn concurrency hoặc tạm dừng batch không thiết yếu |
| Chỉ số database bất thường nhưng chưa có tác động tới SLO hoặc SLA | Điều tra có kiểm soát, theo dõi xu hướng và đặt điều kiện nâng cấp severity |
| Alert trùng lặp từ nhiều service cùng chờ một database | Group theo database/cluster và giữ lại tín hiệu tác động trực tiếp tới người dùng |

Không kết thúc sự cố chỉ vì metric database đã giảm hoặc alert đã hết firing. Cần xác minh tỷ lệ hoàn tất, latency, backlog và trạng thái dữ liệu của luồng nghiệp vụ.

## 3. Phát hiện cạn connection pool

### Connection pool hoạt động như thế nào?

Connection pool giữ sẵn một tập connection để ứng dụng tái sử dụng, tránh chi phí tạo kết nối mới cho mỗi request hoặc job. Một connection đang được sử dụng thường gắn với một thao tác database hoặc transaction. Khi tất cả connection trong pool đều bận, request tiếp theo phải chờ tới khi có connection được trả về hoặc hết thời gian chờ.

Các chỉ số cơ bản nên có theo từng pool:

- `connections_active` hoặc `connections_in_use`: số connection đang được mượn.
- `connections_idle`: số connection đang rảnh.
- `connections_max`: giới hạn tối đa của pool.
- `connections_pending` hoặc số waiter: số request đang chờ connection.
- `connection_acquire_duration`: phân bố thời gian chờ lấy connection.
- `connection_acquire_timeout_total`: số lần hết thời gian chờ.
- `connection_create_total` và lỗi tạo connection: phát hiện database từ chối kết nối hoặc kết nối liên tục bị tạo lại.
- Thời gian giữ connection và số connection đang giữ theo loại workload nếu thư viện hỗ trợ.

Tỷ lệ sử dụng pool có thể tính như sau:

\[
PoolUtilization = \frac{ConnectionsInUse}{ConnectionsMax}
\]

Tỷ lệ cao kéo dài là tín hiệu cần điều tra, nhưng một mình nó chưa đủ để page. Pool có thể đạt 90% trong giờ cao điểm mà acquisition wait vẫn gần bằng không; ngược lại, một pool nhỏ có thể bắt đầu timeout ở tỷ lệ thấp nếu connection bị giữ quá lâu hoặc tải đến theo đợt. Kết hợp utilization với waiter, acquisition latency, timeout và tác động tới request/job.

### Những nguyên nhân thường gặp

**Concurrency vượt capacity:** số worker hoặc request đồng thời tăng nhanh hơn khả năng database xử lý. Tăng worker có thể làm pool cạn nhanh hơn và khuếch đại tải lên database.

**Connection bị giữ quá lâu:** job thực hiện xử lý CPU, gọi API bên ngoài hoặc chờ người dùng trong khi vẫn giữ transaction/connection. Nên giới hạn phạm vi thời gian giữ connection và đưa phần xử lý không cần database ra ngoài transaction.

**Connection leak:** một nhánh code không trả connection về pool khi hoàn tất hoặc khi có exception. Số connection in-use tăng dần theo thời gian và không giảm tương ứng khi tải đã hạ.

**Transaction mở lâu hoặc idle in transaction:** ứng dụng đã mở transaction nhưng không commit/rollback kịp thời. Connection bị giữ, lock có thể còn tồn tại và vacuum/cleanup của database có thể bị ảnh hưởng tùy hệ quản trị.

**Query chậm hoặc lock wait:** connection vẫn được dùng hợp lệ, nhưng query không thể hoàn tất. Pool cạn là hậu quả của nghẽn phía dưới.

**Pool cấu hình quá nhỏ hoặc quá lớn:** pool quá nhỏ gây chờ ở ứng dụng; tổng pool quá lớn trên nhiều instance có thể vượt giới hạn database, làm tăng context switching, memory và cạnh tranh tài nguyên. Cần tính tổng connection potential trên toàn bộ replica, worker group và tác vụ quản trị.

### Tính capacity trên toàn hệ thống

Không chỉ nhìn `maximumPoolSize` của một instance. Nếu có nhiều replica, mỗi replica có pool riêng. Ví dụ, 8 replica với pool tối đa 20 có thể tạo tối đa 160 connection cho cùng database. Nếu database chỉ dành 120 connection cho workload ứng dụng, cấu hình này không an toàn dù mỗi pool riêng lẻ có vẻ hợp lý.

Một ngân sách connection thực dụng cần tính:

1. Giới hạn connection của database và phần dự phòng cho quản trị, migration, monitoring và các service khác.
2. Số replica tối đa có thể chạy đồng thời khi autoscaling hoặc rollout.
3. Pool tối đa của từng service và worker group.
4. Connection dành cho job batch, consumer, scheduler và tác vụ bảo trì.
5. Biên dự phòng để xử lý failover hoặc tăng tải ngắn hạn.

Không đặt tổng pool tối đa bằng đúng `max_connections` của database. Cần chừa headroom và xem xét giới hạn theo workload. Pool size lớn không làm database xử lý nhanh hơn nếu bottleneck là CPU, I/O, lock hoặc query plan.

### Tách pool wait khỏi query time

Đối chiếu timestamp ở ứng dụng và database:

1. Request/job bắt đầu chờ connection lúc nào?
2. Connection được cấp lúc nào?
3. Query được gửi tới database lúc nào và kết thúc lúc nào?
4. Transaction commit/rollback lúc nào và connection được trả về pool lúc nào?

Nếu acquisition wait tăng nhưng database không thấy query tương ứng, vấn đề có thể nằm ở pool, connection leak, transaction giữ connection hoặc client network. Nếu query đã tới database và thời gian thực thi tăng, điều tra lock, query plan, I/O và tải database. Nếu query kết thúc nhưng connection chưa được trả về, kiểm tra code giữ connection sau query hoặc transaction chưa đóng.

## 4. Quan sát session và transaction trong PostgreSQL

Các câu lệnh trong phần này dành cho PostgreSQL. Tên view, quyền truy cập và cột quan sát khác nhau giữa các hệ quản trị; với MySQL, SQL Server hoặc hệ thống managed database, hãy dùng công cụ tương đương và kiểm tra tài liệu phiên bản đang chạy. Các truy vấn chỉ đọc catalog/statistics view, nhưng vẫn cần quyền phù hợp và nên giới hạn phạm vi để tránh tạo thêm tải khi database đang quá tải.

### Xem session, trạng thái và tuổi query/transaction

```sql
SELECT
    pid,
    usename,
    application_name,
    client_addr,
    state,
    wait_event_type,
    wait_event,
    CASE WHEN state = 'active' THEN now() - query_start END AS active_query_age,
    CASE WHEN state = 'idle in transaction' THEN now() - state_change END AS idle_in_transaction_age,
    now() - xact_start AS transaction_age,
    left(query, 200) AS query_sample
FROM pg_stat_activity
WHERE datname = current_database()
  AND pid <> pg_backend_pid()
ORDER BY xact_start NULLS LAST, query_start NULLS LAST;
```

Các trường cần chú ý:

- `state = 'active'`: backend đang thực thi query; cần xem `wait_event_type` để biết nó có đang chờ tài nguyên hay không.
- `state = 'idle'`: backend đang chờ lệnh mới; thường không đồng nghĩa với lỗi.
- `state = 'idle in transaction'`: transaction còn mở nhưng session không chạy query tại thời điểm quan sát. Trạng thái này kéo dài có thể giữ lock và connection.
- `wait_event_type = 'Lock'`: session đang chờ khóa; cần tìm blocker.
- `active_query_age`: tuổi câu lệnh đang chạy; với session không active, `query_start` có thể chỉ thời điểm bắt đầu câu lệnh gần nhất nên không nên coi là query đang chạy.
- `idle_in_transaction_age`: thời gian session đã ở trạng thái idle trong transaction, bổ sung cho `transaction_age` để nhận diện session đang mở transaction nhưng không thực thi query.
- `transaction_age`: thời gian transaction đã mở; thường quan trọng khi tìm lock giữ lâu.

Không kết luận mọi session lâu đời đều bất thường. Một truy vấn báo cáo hợp lệ có thể chạy lâu; cần đối chiếu workload, thời gian dự kiến, wait event, mức ảnh hưởng và runbook của đội sở hữu.

### Tìm session đang chặn session khác

PostgreSQL cung cấp `pg_blocking_pids()` để tìm PID đang chặn một backend. Truy vấn dưới đây ghép session bị chặn với từng blocker:

```sql
SELECT
    blocked.pid AS blocked_pid,
    blocked.application_name AS blocked_app,
    now() - blocked.query_start AS blocked_query_age,
    blocked.wait_event_type,
    blocked.wait_event,
    left(blocked.query, 160) AS blocked_query,
    blocker.pid AS blocker_pid,
    blocker.application_name AS blocker_app,
    blocker.state AS blocker_state,
    now() - blocker.xact_start AS blocker_transaction_age,
    left(blocker.query, 160) AS blocker_query
FROM pg_stat_activity AS blocked
CROSS JOIN LATERAL unnest(pg_blocking_pids(blocked.pid)) AS p(blocker_pid)
JOIN pg_stat_activity AS blocker
  ON blocker.pid = p.blocker_pid
WHERE blocked.datname = current_database()
ORDER BY blocked.query_start NULLS LAST;
```

Kết quả giúp xác định một blocker đang làm nhiều session phải chờ. Một session `idle in transaction` vẫn có thể là blocker dù câu query gần nhất đã hoàn tất. Hãy xem transaction age và chủ sở hữu ứng dụng trước khi quyết định hành động.

### Phân biệt lock wait và deadlock

Lock wait là một session đang đợi khóa do session khác nắm giữ; nó có thể tự tiếp tục khi blocker commit hoặc rollback. Deadlock xảy ra khi các transaction tạo thành vòng chờ mà không transaction nào có thể tiến lên. PostgreSQL thường phát hiện deadlock và hủy một transaction để phá vòng; log database và counter deadlock giúp nhận biết trường hợp này.

Vì vậy:

- Lock wait kéo dài cần tìm blocker, tuổi transaction và phạm vi session bị chặn.
- Deadlock cần xem log, thứ tự lấy khóa, transaction tham gia và tính lặp lại.
- Không nên dùng cảnh báo deadlock để thay cho cảnh báo lock wait; hai tình huống cần điều tra và phản ứng khác nhau.

## 5. Phát hiện khóa kéo dài và transaction giữ tài nguyên

### Vì sao transaction mở lâu nguy hiểm?

Transaction thường giữ lock tới khi commit hoặc rollback. Nếu transaction cập nhật một hàng rồi tiếp tục xử lý dữ liệu lớn, gọi API ngoài hoặc chờ một bước không liên quan trước khi kết thúc, các transaction khác có thể phải đợi. Một blocker duy nhất có thể tạo ra nhiều session chờ, làm số connection đang bận tăng và backlog lan rộng.

Các tín hiệu nên quan sát:

- Số session đang chờ lock và tổng thời gian lock wait.
- Tuổi transaction dài nhất theo database, application và workload.
- Số session `idle in transaction` và thời gian ở trạng thái đó.
- Số session bị chặn trên mỗi blocker; một blocker có nhiều waiter cần ưu tiên xem xét.
- Deadlock count và tần suất lặp lại theo query/workload.
- Tỷ lệ job/request timeout, transaction rollback và queue age.

### Tìm transaction idle in transaction

```sql
SELECT
    pid,
    usename,
    application_name,
    client_addr,
    now() - xact_start AS transaction_age,
    state_change,
    wait_event_type,
    wait_event,
    left(query, 200) AS last_query
FROM pg_stat_activity
WHERE datname = current_database()
  AND state = 'idle in transaction'
ORDER BY xact_start NULLS LAST;
```

Kết quả cho biết session đã mở transaction bao lâu và câu lệnh gần nhất. Cần ghép với lock graph để xác định session đó có đang chặn workload khác không. Một transaction idle trong thời gian ngắn có thể xuất hiện tự nhiên giữa các câu lệnh; ngưỡng cảnh báo phải xét thời lượng, loại workload và ảnh hưởng thực tế.

### Cách giảm rủi ro lock

- Giữ transaction ngắn và chỉ bao gồm các thao tác dữ liệu cần tính nguyên tử.
- Không gọi HTTP, chờ queue hoặc xử lý CPU dài bên trong transaction đang giữ lock.
- Cập nhật nhiều bảng theo thứ tự nhất quán để giảm nguy cơ deadlock.
- Chia batch lớn thành các lô nhỏ có checkpoint và cơ chế tiếp tục an toàn.
- Đặt timeout phù hợp cho lock wait và statement theo loại workload; timeout quá ngắn có thể làm job hợp lệ thất bại, quá dài có thể giữ tài nguyên lâu.
- Thiết kế retry có giới hạn, backoff và tính idempotent; retry ngay lập tức có thể tạo thêm cạnh tranh khóa.

Nếu cần hủy một query hoặc kết thúc session, phải xác định tác động rollback, tính nhất quán dữ liệu và chủ sở hữu workload. Trong PostgreSQL, `pg_cancel_backend(pid)` yêu cầu hủy query hiện tại; `pg_terminate_backend(pid)` kết thúc backend và làm transaction chưa commit rollback. Đây là thao tác có ảnh hưởng production, chỉ thực hiện theo runbook và quyền được cấp. Không dùng PID cũ từ một ảnh chụp đã lỗi thời; xác minh lại session ngay trước khi hành động.

## 6. Phát hiện truy vấn gây tắc nghẽn

### Các dạng truy vấn thường gây nghẽn

- Quét toàn bảng hoặc quét phạm vi dữ liệu quá lớn khi thiếu index phù hợp.
- Join, sort hoặc aggregate trên tập dữ liệu lớn gây spill ra temporary storage.
- Truy vấn N+1 tạo nhiều round trip cho cùng một công việc.
- Điều kiện lọc không chọn lọc hoặc biểu thức làm database không dùng được index dự kiến.
- Batch cập nhật quá lớn giữ lock lâu và tạo nhiều WAL/IO.
- Truy vấn chạy đồng thời quá nhiều, tranh chấp CPU, I/O, memory hoặc cache.
- Kế hoạch truy vấn thay đổi do thống kê cũ, phân bố dữ liệu đổi hoặc parameter khác biệt.
- Một truy vấn bị gọi lặp lại quá thường xuyên dù từng lần chạy không quá chậm.

### Không chỉ nhìn query có thời gian lớn nhất

Để xác định tác động tổng thể, xem ít nhất bốn chiều:

1. **Latency mỗi lần chạy:** query nào có p95/p99 cao hoặc vượt SLA?
2. **Tần suất:** query nào chạy rất nhiều lần và tạo tổng thời gian tiêu tốn lớn?
3. **Tài nguyên:** query nào đọc nhiều block, tạo temp file, tiêu thụ CPU hoặc gây lock?
4. **Phạm vi ảnh hưởng:** query thuộc service/job nào, chặn những workload nào và ảnh hưởng SLO nào?

Một query chạy 200 ms nhưng được gọi hàng chục nghìn lần có thể chiếm tài nguyên lớn hơn một truy vấn báo cáo chạy 30 giây mỗi giờ. Ngược lại, một query dài có thể là blocker quan trọng nếu nó giữ khóa trên hàng được cập nhật thường xuyên.

### Dùng pg_stat_statements để xem workload

Nếu extension `pg_stat_statements` đã được bật và người trực có quyền đọc, có thể xem thống kê theo query fingerprint:

```sql
SELECT
    queryid,
    calls,
    total_exec_time,
    mean_exec_time,
    max_exec_time,
    rows,
    shared_blks_hit,
    shared_blks_read,
    temp_blks_written,
    left(query, 180) AS query_sample
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

Đây là thống kê tích lũy từ thời điểm reset hoặc khởi động phù hợp với cấu hình; không phải biểu đồ latency theo thời gian thực. So sánh các khoảng thời gian hoặc dùng hệ thống giám sát query chuyên dụng để phát hiện thay đổi. `mean_exec_time` không thay thế percentile; nếu có histogram hoặc trace theo query fingerprint, hãy xem p95/p99 và phân bố.

### Đọc query plan một cách an toàn

`EXPLAIN` cho biết kế hoạch mà database dự kiến sử dụng. `EXPLAIN (ANALYZE, BUFFERS)` thực sự chạy câu lệnh để thu thập thời gian và số liệu buffer; không chạy tùy tiện trên query ghi dữ liệu hoặc query nặng trong production. Hãy kiểm tra trên staging hoặc bản sao dữ liệu phù hợp, hoặc làm theo quy trình chẩn đoán production đã được phê duyệt.

Khi đọc plan, chú ý:

- Estimated rows so với actual rows: sai lệch lớn có thể làm optimizer chọn kế hoạch không phù hợp.
- Sequential scan/index scan và số hàng thực sự đọc so với số hàng trả về.
- Join strategy, thứ tự join và số vòng lặp (*loops*).
- Sort/hash có spill ra disk hoặc dùng temp blocks không?
- Buffer hit/read và thời gian chờ I/O.
- Filter loại bỏ quá nhiều hàng sau khi đã đọc lượng dữ liệu lớn không?

Không thêm index ngay chỉ vì thấy sequential scan. Với bảng nhỏ hoặc truy vấn đọc phần lớn dữ liệu, sequential scan có thể là lựa chọn đúng. Index mới làm tăng chi phí ghi, dung lượng và bảo trì; cần xác nhận bằng query plan, workload và thử nghiệm.

## 7. Kết nối tín hiệu với cảnh báo có thể hành động

### Bộ tín hiệu tối thiểu

| Lớp | Metric hoặc tín hiệu | Dùng để trả lời |
|---|---|---|
| Connection pool | in-use, idle, max, pending, acquisition wait p95/p99, timeout count | Ứng dụng đang chờ connection hay không? |
| Database connection | active/total sessions, connection limit và headroom | Database còn khả năng nhận kết nối không? |
| Transaction | transaction age, idle-in-transaction count, transaction timeout | Connection/lock có bị giữ quá lâu không? |
| Lock | waiting sessions, lock wait duration, blocker count, deadlocks | Session nào đang chặn workload? |
| Query | execution latency, calls, total time, rows, buffer read, temp spill | Query nào đang tiêu tốn tài nguyên? |
| Workload | job duration, queue age, throughput, retry, failure rate | Tác động tới xử lý nền và người dùng là gì? |
| Service/SLO | success rate, latency, availability, error budget burn | Có cần page ngay không? |

Metric cần có nhãn đủ để định tuyến và điều tra như `service`, `database`, `pool`, `workload`, `environment` và `region`. Tránh đưa SQL nguyên văn, user ID, tenant nhạy cảm hoặc giá trị có cardinality cao vào label. Dùng query fingerprint hoặc nhóm workload đã chuẩn hóa; lưu câu query mẫu trong hệ thống truy vấn có kiểm soát quyền truy cập.

### Đặt ngưỡng theo tín hiệu kết hợp

Không có một ngưỡng utilization đúng cho mọi pool hoặc database. Ngưỡng nên được hiệu chỉnh theo baseline, pool size, thời gian acquisition, SLA job, mức độ quan trọng và tốc độ tăng của tác động.

Ví dụ nguyên tắc:

- Warning khi pool utilization cao kéo dài và acquisition p95 tăng so với baseline.
- Page khi acquisition timeout tăng hoặc request/job quan trọng thất bại, đồng thời pool không còn headroom.
- Warning khi số session chờ lock hoặc transaction age vượt ngưỡng phù hợp với workload.
- Page khi lock wait kéo dài gây ảnh hưởng SLO hoặc backlog của luồng quan trọng tăng nhanh.
- Warning khi query latency hoặc tổng thời gian tiêu tốn của query fingerprint tăng đáng kể.
- Page khi query gây nghẽn làm tỷ lệ hoàn tất, latency hoặc error budget của dịch vụ vượt ngưỡng.

Một cảnh báo dựa trên nhiều tín hiệu có thể giảm nhiễu, nhưng phải tránh phụ thuộc vào metric không được thu thập liên tục. Nếu exporter hoặc database telemetry mất dữ liệu, cần có cảnh báo riêng cho tình trạng mất quan sát.

### Ví dụ PromQL minh họa

Các tên metric dưới đây là tên quy ước minh họa, không phải tên mặc định của mọi connection pool exporter. Cần ánh xạ sang metric thật, thống nhất đơn vị và label trước khi triển khai.

Tỷ lệ connection đang sử dụng trên giới hạn pool:

```promql
sum by (service, database, pool) (db_pool_connections_in_use)
/
sum by (service, database, pool) (db_pool_connections_max)
```

Số waiter hiện tại theo pool:

```promql
sum by (service, database, pool) (db_pool_connections_pending)
```

Tốc độ tăng timeout lấy connection trong 5 phút:

```promql
sum by (service, database, pool) (
  rate(db_pool_connection_acquire_timeouts_total[5m])
)
```

Ví dụ rule warning khi pool gần đầy liên tục và đã có request chờ:

```yaml
groups:
  - name: database-pool-health
    rules:
      - alert: DatabaseConnectionPoolSaturated
        expr: |
          (
            sum by (service, database, pool) (db_pool_connections_in_use)
            /
            sum by (service, database, pool) (db_pool_connections_max)
          ) > 0.85
          and on (service, database, pool)
          sum by (service, database, pool) (db_pool_connections_pending) > 0
        for: 5m
        labels:
          severity: warning
          category: database-pool
        annotations:
          summary: "Connection pool gần bão hòa"
          description: "Pool của {{ $labels.service }} đang có waiter; kiểm tra acquisition wait và connection holder."
          runbook_url: "https://runbooks.example/database-pool-saturation"
```

Đây là ví dụ cấu trúc. Trước khi dùng, xác nhận metric `max` có được xuất theo đúng label và không bị nhân bản trên từng instance; nếu mỗi replica xuất một giá trị max, phải tính theo từng pool instance hoặc chuẩn hóa metric để tránh cộng giới hạn nhiều lần. Điều kiện page cần bổ sung tín hiệu timeout hoặc tác động SLO theo chính sách của dịch vụ.

### Ví dụ cảnh báo lock wait

Nếu hệ thống có metric chuẩn hóa số session đang chờ lock và tuổi lock wait dài nhất, có thể dùng điều kiện kết hợp. Metric minh họa:

```yaml
- alert: DatabaseLockWaitSustained
  expr: db_lock_waiting_sessions > 0 and db_lock_wait_oldest_seconds > 30
  for: 2m
  labels:
    severity: warning
    category: database-lock
  annotations:
    summary: "Có session chờ lock kéo dài"
    description: "Kiểm tra blocker, transaction age và workload bị ảnh hưởng trên {{ $labels.database }}."
    runbook_url: "https://runbooks.example/database-lock-wait"
```

Thời gian 30 giây và thời gian `for` chỉ là giá trị minh họa. Batch job có thể chấp nhận thời gian chờ dài hơn request tương tác; luồng thanh toán hoặc cập nhật tồn kho có thể cần ngưỡng ngắn hơn. Alert nên phân loại theo workload hoặc database role khi các SLA khác nhau đáng kể.

## 8. Grouping, inhibition và routing cho cảnh báo database

Một blocker có thể làm hàng chục query và service cùng phát cảnh báo. Nếu page riêng từng query, người trực sẽ nhận nhiều thông báo mô tả hậu quả của cùng một nguyên nhân. Grouping theo database, cluster, service hoặc incident key giúp tập hợp tín hiệu liên quan.

Inhibition có thể ức chế cảnh báo thứ cấp khi đã có cảnh báo nguyên nhân cấp cao hơn. Ví dụ, khi database mất khả năng nhận kết nối được xác nhận, có thể giảm page lặp từ từng pool timeout. Tuy nhiên, vẫn cần giữ một cảnh báo về ảnh hưởng người dùng hoặc job SLA nếu nó giúp đánh giá phạm vi, mức độ và thời điểm phục hồi.

Routing cần phân biệt chủ sở hữu:

- Đội ứng dụng/worker sở hữu vòng đời connection, pool config, transaction scope và concurrency.
- Đội database/platform sở hữu capacity, lock telemetry, query performance và cấu hình database.
- Đội dữ liệu sở hữu logic batch, lịch chạy, kích thước lô, tính idempotent và SLA của pipeline.
- Đội trực dịch vụ nhận page khi tác động tới người dùng hoặc SLO cần phản ứng ngay.

Một alert có thể cần nhiều đội phối hợp, nhưng phải có một người/đội chịu trách nhiệm điều phối. Annotation cần chỉ ra database, workload, triệu chứng, tác động, dashboard và runbook. Không định tuyến chỉ dựa trên tên metric nếu label service hoặc team không đáng tin cậy.

## 9. Runbook: từ cảnh báo đến hành động an toàn

Runbook phải giúp người trực xác định đúng lớp nghẽn trước khi thay đổi production. Mỗi thao tác cần nêu điều kiện áp dụng, tác động dự kiến, cách kiểm tra kết quả, điều kiện dừng và đường quay lui.

### Runbook cạn connection pool

1. Xác nhận pool nào bão hòa; xem in-use, idle, max, pending, acquisition p95/p99 và timeout rate.
2. Kiểm tra số replica, worker concurrency, autoscaling và rollout gần đây; tính tổng connection potential trên toàn hệ thống.
3. Xác định connection đang được giữ bởi workload nào; đối chiếu transaction age, query time và connection hold time.
4. Nếu một batch không thiết yếu gây tải, giảm concurrency hoặc tạm dừng nhận batch mới theo quy trình; không tăng pool ngay khi chưa xác nhận database còn capacity.
5. Nếu phát hiện leak, chuyển cấp đội sở hữu ứng dụng và dùng biện pháp giới hạn tải đã được phê duyệt.
6. Xác minh acquisition wait, timeout, tỷ lệ hoàn tất và queue age giảm; theo dõi để bảo đảm backlog không chỉ chuyển sang giai đoạn sau.

### Runbook lock wait kéo dài

1. Xác định database, số session bị chặn, thời gian chờ dài nhất và workload bị ảnh hưởng.
2. Truy vấn lock graph và session activity; tìm blocker, transaction age, trạng thái và application name.
3. Kiểm tra blocker có phải migration, batch hợp lệ hoặc thao tác quản trị đang được điều phối không.
4. Liên hệ chủ sở hữu transaction; cân nhắc chờ commit, dừng batch ở điểm an toàn hoặc hủy query theo runbook.
5. Chỉ terminate backend khi đã đánh giá rollback, tác động dữ liệu, quyền thực hiện và đã xác minh PID hiện tại.
6. Theo dõi số waiter, lock wait duration, job retry và tính nhất quán của dữ liệu sau hành động.

### Runbook query gây tắc nghẽn

1. Xác định query fingerprint, calls, latency, total execution time, buffer read, temp spill và workload liên quan.
2. Kiểm tra query plan, thay đổi release, thống kê dữ liệu và lưu lượng gần thời điểm bắt đầu.
3. Đánh giá query có đang giữ lock, làm tăng I/O hoặc tiêu thụ connection không.
4. Nếu cần giảm tải tức thời, giới hạn concurrency hoặc tạm dừng batch không thiết yếu theo chính sách; tránh sửa query/index trực tiếp trong lúc incident nếu chưa có quy trình an toàn.
5. Xác minh latency, throughput, queue age và SLO sau thay đổi; tạo follow-up để tối ưu query và thêm regression test.

### Những hành động cần cân nhắc kỹ

- **Tăng pool size:** chỉ có ích khi database còn capacity và pool thực sự là giới hạn. Tăng pool khi database đã bão hòa có thể làm sự cố nặng hơn.
- **Tăng worker:** có thể tăng throughput khi còn headroom; cũng có thể nhân số query đồng thời và tăng lock contention.
- **Restart ứng dụng:** có thể giải phóng connection leak tạm thời nhưng cũng làm tăng connection storm khi tất cả instance khởi động lại.
- **Kill blocker:** có thể giải phóng nhiều waiter nhưng làm transaction rollback, tạo tải rollback và khiến job phải chạy lại.
- **Tạo index hoặc đổi query trực tiếp:** có thể gây lock, I/O và thay đổi kế hoạch; cần quy trình migration, đánh giá tác động và phương án rollback.

## 10. Ví dụ thực tế: worker batch giữ transaction và làm cạn pool

Một pipeline nhập dữ liệu chạy 12 worker trên mỗi replica. Sau khi autoscaling tăng từ 3 lên 7 replica, số worker tăng từ 36 lên 84. Mỗi worker lấy connection, mở transaction, đọc một nhóm bản ghi, gọi dịch vụ chuẩn hóa dữ liệu rồi mới cập nhật trạng thái và commit.

Sau vài phút, pool utilization ở nhiều replica đạt gần giới hạn, acquisition p95 tăng, số waiter tăng và một số job timeout. Database CPU chỉ tăng vừa phải, nhưng số session active và transaction age tăng. Dashboard cho thấy một phần thời gian giữ connection nằm ngoài query execution.

Người trực xác định tác động: tuổi job cũ nhất vượt SLA, throughput pipeline giảm và một luồng downstream đang chờ dữ liệu. Runbook đề xuất giảm concurrency của batch, ngừng nhận thêm lô mới trong thời gian ngắn và giữ đủ worker để hoàn tất transaction đang an toàn. Đội không tăng pool vì tổng connection potential sau autoscaling đã gần chạm ngân sách database.

Điều tra cho thấy worker giữ transaction trong lúc gọi dịch vụ chuẩn hóa bên ngoài. Giải pháp dài hạn là đọc dữ liệu theo lô nhỏ, đóng transaction trước khi gọi dịch vụ ngoài, rồi mở transaction ngắn để ghi kết quả với cơ chế idempotent. Đội bổ sung metric connection hold duration, cảnh báo acquisition wait kết hợp waiter, và kiểm thử tải ở số replica tối đa.

Mitigation làm giảm concurrency và ngừng nhận lô mới; investigation xác định transaction scope kéo dài cùng autoscaling là yếu tố góp phần. Chỉ số xác nhận phục hồi là acquisition wait giảm, job throughput trở lại, queue age nằm trong SLA và không có bản ghi bị xử lý lặp hoặc mất.

## 11. Ví dụ thực tế: transaction giữ lock chặn cập nhật dữ liệu

Một job đối soát mở transaction để cập nhật trạng thái nhiều bản ghi. Một nhánh xử lý gặp lỗi logic nhưng ứng dụng không rollback; session chuyển sang `idle in transaction`. Các job cập nhật cùng nhóm bản ghi bắt đầu chờ lock. Pool pending tăng, số job hoàn tất giảm và tuổi message cũ nhất tăng.

Người trực xem lock graph và tìm thấy một blocker có transaction age lớn, `application_name` trùng với job đối soát. Nhiều waiter có query cập nhật cùng bảng. Người trực xác minh batch đã dừng nhận bản ghi mới, liên hệ chủ sở hữu dữ liệu và đánh giá phạm vi rollback. Theo runbook, đội kết thúc session blocker sau khi xác nhận thao tác an toàn và chuẩn bị chạy lại job theo khóa idempotency.

Sau hành động, lock wait và số waiter giảm; job được xử lý lại theo lô nhỏ. Investigation phát hiện nhánh exception bỏ qua rollback và thiếu timeout cho transaction. Đội bổ sung quản lý transaction bằng cấu trúc đảm bảo đóng trong mọi nhánh, cảnh báo idle-in-transaction theo workload và test lỗi giữa transaction.

## 12. Kiểm thử đường truyền cảnh báo

Một rule cảnh báo đúng về mặt biểu thức vẫn có thể thất bại khi metric không được scrape, label không khớp routing, inhibition che mất cảnh báo quan trọng hoặc runbook không mở được. Hãy kiểm thử toàn bộ chuỗi:

1. **Sinh tín hiệu:** tạo tải có kiểm soát trong staging hoặc môi trường thử nghiệm để tạo pool wait, lock wait và query latency.
2. **Thu thập:** xác nhận exporter và application instrumentation xuất metric đúng đơn vị, label và tần suất.
3. **Đánh giá rule:** kiểm tra threshold, `for`, missing data, reset counter, label matching và khả năng phân biệt warning/page.
4. **Grouping/inhibition:** xác nhận alert liên quan được nhóm hợp lý; cảnh báo tác động người dùng cần thiết vẫn hiển thị.
5. **Routing:** kiểm tra service/team/database label dẫn tới đúng đội trực và escalation khi không có ack.
6. **Nội dung thông báo:** summary, impact, dashboard và runbook link đủ ngữ cảnh để người trực bắt đầu hành động.
7. **Runbook:** diễn tập bước xác minh, giảm concurrency, tìm blocker và đánh giá kết quả trong môi trường an toàn.
8. **Phục hồi:** xác nhận alert resolve khi tín hiệu trở lại bình thường, không resolve chỉ vì telemetry biến mất.

### Kịch bản kiểm thử tối thiểu

| Kịch bản | Kết quả mong đợi |
|---|---|
| Pool gần đầy nhưng không có waiter và acquisition wait thấp | Không page chỉ vì utilization cao; có thể ghi nhận xu hướng hoặc warning theo baseline |
| Pool có waiter kéo dài và acquisition timeout tăng | Cảnh báo pool saturation kích hoạt và định tuyến tới đội sở hữu pool/service |
| Một transaction giữ lock khiến nhiều session chờ | Cảnh báo lock wait nhóm theo database; runbook chỉ ra cách tìm blocker |
| Query chạy lâu nhưng là workload báo cáo đã biết, không ảnh hưởng SLO | Không tạo page sai mức; vẫn có thể gửi cảnh báo hoặc ticket theo chính sách workload |
| Query chậm làm job SLA và user SLO bị đe dọa | Page tới đội trực liên quan, có impact và runbook cụ thể |
| Exporter mất dữ liệu | Cảnh báo mất telemetry được phát hiện; không coi việc metric biến mất là database đã khỏe |
| Inhibition từ cảnh báo database cấp cao | Giảm alert con trùng lặp nhưng vẫn giữ tín hiệu tác động người dùng cần thiết |

Kiểm thử cần có bằng chứng: thời điểm sinh tín hiệu, alert fingerprint, nhóm nhận, nội dung thông báo, thời gian ack, runbook đã mở và metric phục hồi. Không tạo tải hoặc cố tình giữ lock trên production nếu chưa có kế hoạch kiểm thử được phê duyệt.

## 13. Sai lầm thường gặp

- **Chỉ tăng pool khi thấy timeout:** có thể đẩy tổng connection vượt giới hạn database. Trước tiên xác định connection đang được giữ ở đâu và database còn headroom không.
- **Chỉ nhìn active connection:** bỏ sót thời gian acquisition wait ở ứng dụng và session idle in transaction ở database.
- **Coi query duration là lock wait:** query có thể chậm do I/O hoặc plan; session chờ lock cần được xác định riêng bằng wait event và blocker graph.
- **Kill session theo PID cũ:** session có thể đã kết thúc hoặc PID được tái sử dụng. Xác minh lại danh tính, transaction và tác động ngay trước khi thao tác.
- **Tăng worker để xử lý backlog mà không kiểm tra DB capacity:** concurrency cao hơn có thể làm pool, lock và I/O tệ hơn.
- **Chạy EXPLAIN ANALYZE tùy tiện:** lệnh này thực thi query; query ghi dữ liệu hoặc query nặng có thể tạo tác động thật.
- **Đặt ngưỡng cứng cho mọi workload:** job batch, request tương tác và truy vấn báo cáo có SLA khác nhau.
- **Group quá rộng hoặc inhibition quá mạnh:** có thể che mất service hoặc hành trình người dùng bị ảnh hưởng độc lập.
- **Không kiểm tra trạng thái dữ liệu sau mitigation:** giải phóng lock hoặc retry job có thể gây xử lý lặp nếu thiếu idempotency.
- **Không kiểm thử khi telemetry bị mất:** exporter lỗi có thể khiến cảnh báo biến mất dù tình trạng database chưa được biết.

## 14. Checklist cho người trực

### Khi pool có dấu hiệu cạn

- [ ] Xác định đúng service, database và pool instance bị ảnh hưởng.
- [ ] Đã xem in-use, idle, max, pending, acquisition p95/p99 và timeout rate.
- [ ] Đã tính tổng connection potential trên mọi replica và worker group.
- [ ] Đã phân biệt pool wait với query execution và transaction duration.
- [ ] Đã kiểm tra database headroom trước khi đề xuất tăng pool hoặc worker.
- [ ] Biện pháp giảm concurrency có phạm vi, người sở hữu và tiêu chí phục hồi rõ ràng.

### Khi lock wait kéo dài

- [ ] Đã xác định số waiter, thời gian chờ và workload bị ảnh hưởng.
- [ ] Đã tìm blocker và kiểm tra transaction age/state.
- [ ] Đã xác minh chủ sở hữu và mục đích của transaction.
- [ ] Đã đánh giá rollback, tính nhất quán và rủi ro trước cancel/terminate.
- [ ] Đã kiểm tra lock wait, queue age và job retry sau hành động.

### Khi query gây nghẽn

- [ ] Đã xác định query fingerprint và workload sở hữu.
- [ ] Đã xem latency, calls, total time, I/O, temp spill và lock.
- [ ] Đã kiểm tra query plan và thay đổi gần đây bằng phương pháp an toàn.
- [ ] Đã cân nhắc concurrency và tác động của việc thay index/query.
- [ ] Đã tạo follow-up có chủ sở hữu để sửa nguyên nhân và kiểm thử hồi quy.

### Khi kết thúc sự cố

- [ ] SLO/SLA, tỷ lệ hoàn tất và backlog đã trở về mức chấp nhận được.
- [ ] Không còn blocker hoặc session bất thường chưa được giải thích.
- [ ] Trạng thái dữ liệu và khả năng chạy lại job đã được xác minh.
- [ ] Alert, grouping, inhibition, routing và runbook đã được cập nhật nếu cần.
- [ ] Có người phụ trách và thời hạn cho hành động phòng ngừa.

## 15. Tự kiểm tra

**Tình huống A:** pool utilization đạt 95%, nhưng không có waiter, acquisition p95 bình thường và job throughput ổn định. Có nên page ngay không?

Trả lời mong đợi: không page chỉ dựa trên utilization. Theo dõi headroom và xu hướng; warning có thể phù hợp nếu mức này kéo dài hoặc tăng nhanh. Page khi có waiter/timeout hoặc tác động SLO/SLA.

**Tình huống B:** nhiều session chờ lock, tất cả cùng bị một session `idle in transaction` chặn. Nên tăng pool để các job khác có thêm connection không?

Trả lời mong đợi: không. Tăng pool không giải phóng khóa và có thể làm số waiter tăng. Cần xác minh blocker, transaction owner, tác động rollback và chọn hành động theo runbook.

**Tình huống C:** một query báo cáo chạy 40 giây nhưng chỉ chạy một lần mỗi giờ; một query khác chạy 150 ms nhưng được gọi hàng nghìn lần mỗi phút. Query nào cần ưu tiên điều tra?

Trả lời mong đợi: so sánh tổng thời gian tiêu tốn, tài nguyên, lock và phạm vi ảnh hưởng. Query ngắn nhưng tần suất cao có thể tiêu tốn tổng tài nguyên lớn hơn; query dài vẫn cần ưu tiên nếu giữ lock hoặc đe dọa SLA.

**Tình huống D:** alert lock wait đã resolve sau khi blocker biến mất, nhưng queue age vẫn vượt SLA. Có thể đóng incident không?

Trả lời mong đợi: chưa. Cần xác minh job đã tiếp tục, backlog đang giảm và dữ liệu nhất quán. Alert resolve chỉ xác nhận điều kiện lock wait không còn đúng tại thời điểm đó.

## Kết luận

Cạn connection pool, lock kéo dài và query gây tắc nghẽn thường liên quan nhưng đại diện cho những điểm chờ khác nhau. Người trực cần tách thời gian chờ pool, thời gian chờ lock, thời gian thực thi query và thời gian transaction; sau đó nối chúng với throughput, backlog và SLO. Cảnh báo tốt kết hợp tín hiệu kỹ thuật với tác động thực tế, định tuyến tới đúng đội và mở ra runbook an toàn. Khi giảm tác động, hãy kiểm chứng kết quả bằng khả năng hoàn tất công việc và tính nhất quán dữ liệu, rồi tiếp tục điều tra để ngăn sự cố lặp lại.
