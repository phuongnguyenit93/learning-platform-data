# Giảm tải, cô lập nguồn lỗi và phục hồi có giới hạn

Khi runtime cạn thread, heap, direct memory, socket, file descriptor hoặc connection pool, tăng capacity ngay lập tức thường không giải quyết được nguyên nhân. Nếu request đang chờ một database đã quá tải, thêm worker chỉ tạo thêm waiter. Nếu retry storm đang chiếm socket, tăng connection pool có thể đẩy tải sang dependency. Nếu container gần memory limit, scale thêm replica có thể làm tổng tải backend tăng nhanh hơn khả năng phục hồi.

Ứng phó đúng cần làm ba việc theo thứ tự: **giảm lượng công việc mới đi vào**, **cô lập failure domain đang gây áp lực**, rồi **phục hồi tải từng bước có giới hạn**. Mục tiêu là giữ cho hệ thống còn khả năng xử lý phần công việc quan trọng, bảo toàn tài nguyên dành cho health check/observability/control plane, và tránh sự cố lan từ một dependency hoặc tenant sang toàn service.

Bài học thuộc module **RUNTIME_RESOURCE_MANAGEMENT**: học quản lý tài nguyên runtime của ứng dụng gồm CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm. Người học kiểm soát vòng đời cấp phát và thu hồi, đặt timeout, giới hạn tải, theo dõi chỉ số JVM/container và xử lý hiện tượng nghẽn hoặc rò rỉ. Trọng tâm là điều tra cạn tài nguyên, giảm tải có chọn lọc, cô lập nguồn lỗi và mở tải trở lại khi đã có bằng chứng capacity ổn định.

## 1. Mục tiêu khi xử lý resource exhaustion

Trong incident, mục tiêu không chỉ là làm một con số trên dashboard giảm xuống. Cần đồng thời:

1. Dừng xu hướng tiêu thụ tài nguyên nhanh hơn khả năng giải phóng.
2. Giữ phần capacity tối thiểu cho request quan trọng và hoạt động quản trị.
3. Ngăn một dependency, route, tenant hoặc workload chiếm toàn bộ tài nguyên dùng chung.
4. Không tạo thêm tải qua retry, reconnect, cache refresh hoặc consumer redelivery.
5. Bảo toàn dữ liệu và semantics của operation đang xử lý.
6. Thu thập đủ bằng chứng để xác định nguyên nhân gốc.
7. Phục hồi từ từ và chứng minh hệ thống chịu được tải trước khi mở hoàn toàn.

### 1.1. Phân biệt triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân có thể |
|---|---|
| CPU gần 100%, latency tăng | CPU-bound work, retry amplification, serialization, GC hoặc lock contention |
| Heap tăng liên tục | Object retention, cache không giới hạn, queue/payload tích tụ |
| Container memory tăng nhưng heap ổn định | Direct/native memory, thread stack, page cache, mmap, tmpfs hoặc kernel memory |
| Thread count tăng, request không tiến triển | Blocking I/O, pool starvation, thread leak hoặc retry wait |
| JDBC pending tăng | Query chậm, transaction dài, connection leak hoặc pool capacity không phù hợp |
| Open FD gần limit | File/socket leak, log rotation lỗi hoặc connection churn |
| Socket/ephemeral port pressure | Connection churn, peer không đóng, TIME_WAIT tăng hoặc NAT limit |
| Disk đầy | Log flood, temp file, dump, spool hoặc dữ liệu tăng không được dọn |
| Queue age tăng | Consumer chậm, downstream unavailable, admission vượt service rate |

Một metric đơn lẻ hiếm khi đủ để chọn hành động. Ví dụ CPU thấp cùng request timeout có thể là thread đang block chờ connection; CPU cao cùng queue tăng có thể là overload thật. Luôn ghép request metrics với resource metrics và dependency health.

## 2. Playbook phản ứng ban đầu

Khi alert báo cạn tài nguyên, thực hiện một vòng kiểm tra ngắn trước khi thay đổi capacity:

1. Xác định service, replica, route, dependency và workload bị ảnh hưởng.
2. Xem resource nào đang tiến gần limit: CPU, memory, thread, FD, socket, pool, queue hay disk.
3. So sánh current usage với configured limit và baseline gần nhất.
4. Xem tốc độ tăng, thời gian còn lại trước khi chạm limit và mức độ ảnh hưởng người dùng.
5. Kiểm tra request in-flight, queue age, timeout, rejection và operation còn chạy sau caller timeout.
6. Xác định tải mới đến từ traffic bình thường, burst, retry, batch, tenant nóng hay một dependency.
7. Chọn một biện pháp giảm tải có phạm vi nhỏ nhất nhưng đủ chặn xu hướng.
8. Theo dõi tác động sau mỗi thay đổi; ghi lại thời điểm, phạm vi và kết quả.

Không chờ tới lúc OOM hoặc hết file descriptor mới giảm tải. Khi memory.high, queue age, pool pending hoặc rejection bắt đầu tăng kéo dài, đó đã là tín hiệu để bảo vệ capacity.

### 2.1. Bảo vệ control plane và khả năng quan sát

Giữ capacity cho:

- Health/readiness checks và endpoint quản trị cần thiết.
- Metrics scrape, tracing export và log pipeline.
- Graceful shutdown và consumer coordination.
- Các request ưu tiên cao có thể giúp hệ thống hoàn tất công việc quan trọng.

Nếu mọi worker, connection hoặc CPU đều bị business workload chiếm hết, hệ thống có thể mất khả năng báo trạng thái, điều phối traffic hoặc shutdown an toàn. Có thể dành riêng executor, thread, connection quota hoặc admission lane cho control-plane work; không để health check phụ thuộc vào cùng một queue đang bị nghẽn.

## 3. Đọc mức độ cạn tài nguyên trước khi chọn hành động

Một vài phép đo giúp phân biệt saturation với leak:

- **Usage:** số lượng/byte đang dùng so với limit.
- **Rate:** tốc độ cấp phát, mở, submit hoặc tiêu thụ mỗi giây.
- **Release rate:** tốc độ hoàn tất, đóng, reclaim hoặc trả resource.
- **Pending:** công việc đang chờ resource.
- **Age:** thời gian item hoặc operation giữ resource.
- **Headroom:** capacity còn lại trước giới hạn.

Nếu allocation rate cao nhưng release rate cũng cao và usage ổn định, workload có thể chỉ đang bận. Nếu usage tăng đều trong khi completion/release không theo kịp, backlog hoặc leak có thể đang hình thành.

### 3.1. Little's Law như một tín hiệu

Trong hệ thống ổn định, quan hệ gần đúng:

\[
L=\lambda W
\]

Trong đó \(L\) là số công việc trung bình đang ở trong hệ thống, \(\lambda\) là throughput trung bình và \(W\) là thời gian trung bình trong hệ thống.

Nếu throughput không đổi nhưng latency tăng, số request/operation in-flight thường tăng. Điều này giải thích vì sao downstream chậm có thể làm đầy thread pool, queue và connection pool dù request rate không tăng.

Little's Law chỉ có ý nghĩa khi đo cùng một boundary và khoảng thời gian ổn định. Không dùng một snapshot trong lúc queue đang bùng nổ để suy ra capacity chính xác.

### 3.2. Tính headroom và tốc độ cạn

Với giới hạn \(C\), usage \(U\) và tốc độ tăng ròng \(g\) byte/giây:

\[
H=C-U
\]

\[
T_{exhaust}\approx\frac{H}{g},\quad g>0
\]

Ví dụ cgroup còn 600 MiB headroom và memory tăng ròng 30 MiB/giây, thời gian lý thuyết tới limit khoảng 20 giây. Đây là ước lượng tức thời; reclaim, GC, traffic và allocation rate có thể thay đổi. Nếu tốc độ tăng không ổn định, dùng cửa sổ ngắn và dài để tránh dự báo quá tự tin.

Không chỉ nhìn phần trăm utilization. Một resource có 10% headroom nhưng tăng rất chậm có thể ít khẩn cấp hơn resource còn 30% nhưng đang tăng nhanh.

## 4. Giảm tải ở ingress và admission

Admission control là lớp đầu tiên ngăn công việc mới chiếm tài nguyên. Có thể giới hạn theo:

- Tổng concurrency của service.
- Concurrency theo route hoặc operation class.
- Request rate theo client/tenant.
- Byte budget theo payload hoặc retained buffer.
- Dependency-specific concurrency.
- Queue capacity và thời gian chờ tối đa.

Khi resource gần cạn, giảm admission có chọn lọc. Ưu tiên giữ luồng thiết yếu, từ chối sớm workload có thể retry sau hoặc workload tiêu tốn nhiều tài nguyên.

### 4.1. Ưu tiên theo giá trị và chi phí

Một policy có thể chia:

| Nhóm | Ví dụ | Hành động khi overload |
|---|---|---|
| Critical | Thanh toán đã bắt đầu, thao tác bảo toàn dữ liệu | Dành quota có giới hạn; không cắt giữa transaction nếu không an toàn |
| Important | Đọc/ghi nghiệp vụ chính | Giữ concurrency trong budget |
| Deferrable | Báo cáo, export, batch, reindex | Pause hoặc chuyển sang queue có giới hạn |
| Optional | Recommendation, enrichment, analytics phụ | Degrade, bỏ qua hoặc trả stale result nếu semantics cho phép |
| Excessive/abusive | Burst vượt quota, payload quá lớn | Rate limit hoặc reject sớm |

Thứ tự ưu tiên phải được định nghĩa theo nghiệp vụ. Không tự suy ra rằng request ghi luôn quan trọng hơn request đọc; một số hệ thống cần giữ read path để phục vụ luồng phục hồi hoặc điều tra.

### 4.2. Trả lỗi overload sớm

Nếu không thể nhận request, trả kết quả overload rõ ràng ở boundary gần ingress nhất. Với HTTP có thể dùng status phù hợp như 429 cho rate limit hoặc 503 khi service tạm không có capacity; chọn semantics nhất quán với API contract và gateway.

Response có thể chứa Retry-After khi hệ thống biết thời điểm thử lại hợp lý. Không gửi thời gian retry quá ngắn trong lúc capacity vẫn cạn; điều đó tạo retry storm. Client cần exponential backoff, jitter và retry budget.

Không giữ request trong queue dài hơn deadline chỉ để tránh rejection. Queue có giới hạn và tuổi tối đa; reject task đã hết deadline trước khi bắt đầu để tránh tiêu CPU/connection cho kết quả không còn giá trị.

### 4.3. Giới hạn theo byte, không chỉ theo số request

Một trăm request nhỏ và một trăm request upload nhiều gigabyte có chi phí rất khác nhau. Với payload/buffer:

- Đặt max request body size.
- Giới hạn tổng retained bytes đang chờ.
- Áp dụng backpressure khi consumer chậm.
- Streaming theo chunk thay vì materialize toàn bộ nội dung.
- Giới hạn số upload/download đồng thời.
- Giải phóng buffer khi cancel/reject/complete.

Một queue có 100 item vẫn có thể giữ vài gigabyte heap nếu mỗi item giữ payload lớn. Theo dõi cả item count và byte count.

## 5. Cô lập nguồn lỗi theo failure domain

Không để một nguồn tải dùng hết tài nguyên của phần còn khỏe. Các boundary có thể cô lập:

- Dependency: database, cache, search, payment hoặc external API.
- Operation class: read, write, export, batch hoặc streaming.
- Tenant/client: một tenant có traffic hoặc payload bất thường.
- Route: endpoint tốn CPU/memory cao.
- Replica/zone: instance có leak hoặc host/container bất thường.
- Resource pool: executor, connection pool, buffer pool hoặc file worker.

### 5.1. Bulkhead theo dependency

Mỗi dependency có giới hạn in-flight và timeout riêng. Khi Inventory chậm, giới hạn Inventory concurrency và giữ worker/connection cho Catalog. Nếu mọi dependency dùng chung executor và pool, sự cố vẫn có thể lan dù retry budget đã tách.

Có thể dùng:

- Semaphore/bulkhead riêng.
- Executor và queue riêng có capacity hữu hạn.
- Connection pool riêng với max size phù hợp.
- Timeout và retry budget theo dependency.
- Circuit breaker để fail fast khi dependency đang hỏng.

Tổng capacity của các pool riêng phải nằm trong ngân sách process và backend. Tách nhiều pool mà mỗi pool đều cấu hình lớn có thể làm tổng thread/socket vượt giới hạn.

### 5.2. Cô lập tenant và workload

Tenant nóng có thể làm queue và connection pool chung bị chiếm. Dùng quota theo tenant hoặc class để:

- Giới hạn concurrency và request rate.
- Giới hạn payload/retained bytes.
- Giới hạn batch size và số job đang chạy.
- Đặt queue riêng hoặc weighted fair queue.
- Dừng tenant vượt quota mà vẫn giữ phần capacity của tenant khác.

Không tạo state limiter không giới hạn theo tenant ID. Dùng TTL, giới hạn số entry hoặc cơ chế quota có cardinality được kiểm soát.

### 5.3. Cô lập replica lỗi

Nếu chỉ một replica có thread count, FD hoặc memory tăng bất thường:

1. So sánh cùng metric giữa các replica.
2. Kiểm tra node/container, traffic distribution và phiên bản deploy.
3. Đánh dấu replica không nhận thêm traffic nếu readiness/liveness và policy cho phép.
4. Drain request đang chạy trong thời gian có giới hạn.
5. Giữ bằng chứng như thread dump, heap/native metrics, FD/socket snapshot và logs.
6. Chỉ restart khi đã cân nhắc tác động và có kế hoạch đưa replica trở lại an toàn.

Không drain quá nhiều replica cùng lúc; phần còn lại có thể bị quá tải. Nếu nguyên nhân là bug trong bản deploy, restart cùng phiên bản có thể chỉ tạm giải phóng resource rồi lặp lại.

## 6. Retry, reconnect và consumer redelivery không được khuếch đại sự cố

Trong lúc resource exhaustion, retry thường làm tải tăng:

- Retry HTTP/database tạo thêm attempt và socket/connection.
- Reconnect đồng loạt tạo connection storm.
- Message redelivery có thể tạo duplicate work.
- Cache miss đồng thời có thể tạo thundering herd.
- Scheduled job có thể chạy bù tất cả lần bị bỏ lỡ.

Biện pháp:

1. Giới hạn retry bằng per-dependency budget và max attempts.
2. Exponential backoff có jitter; tôn trọng Retry-After.
3. Không retry lỗi không retryable hoặc request hết deadline.
4. Mở circuit breaker và giới hạn half-open probes.
5. Không retry overlap khi attempt trước vẫn chạy, trừ khi semantics cho phép.
6. Jitter reconnect và giới hạn connection creation rate.
7. Với queue, dùng backoff/redelivery policy và dead-letter handling phù hợp.
8. Với cache refresh, single-flight hoặc coalesce request cho cùng key.

Không xóa retry budget hoặc tăng quota chỉ để làm request tiếp tục thử. Khi backend chưa hồi phục, dừng retry là một phần của load shedding.

## 7. Hành động theo loại tài nguyên

Giảm tải phải phù hợp resource đang cạn. Một biện pháp đúng với CPU có thể không giúp memory hoặc FD.

### 7.1. CPU saturation

Triệu chứng:

- CPU process/container cao hoặc CPU throttling tăng.
- Runnable threads và queue tăng.
- Request latency/p95/p99 tăng.
- CPU profile cho thấy một số hot path chiếm nhiều cycles.

Hành động:

- Tạm dừng hoặc giảm concurrency của batch, export, reindex và background jobs.
- Giảm admission cho route CPU-heavy.
- Hạn chế retry và duplicate computation.
- Cache/coalesce công việc lặp nếu tính đúng đắn cho phép.
- Dùng CPU profile/JFR có thời lượng giới hạn để xác định hot path.
- Kiểm tra GC CPU, lock contention, serialization và regex/crypto workload.

Không tăng worker count khi CPU đã bão hòa. Nếu container bị CPU quota throttle, thêm thread thường làm context switching và queue tệ hơn. Scale out chỉ giúp khi có CPU capacity thật và dependency phía sau còn chịu được tải.

### 7.2. Heap pressure

Triệu chứng:

- Heap occupancy sau GC tăng qua nhiều chu kỳ.
- Allocation rate cao, GC frequency/pause tăng.
- Old generation hoặc retained object tăng.
- Queue/cache/payload giữ nhiều object.

Hành động:

- Giảm admission cho payload lớn và request tạo nhiều object.
- Giới hạn queue length, cache size, batch size và response aggregation.
- Chuyển sang streaming hoặc xử lý theo chunk.
- Pause workload không thiết yếu.
- Chụp heap dump khi có đủ disk và đã đánh giá pause/storage cost.
- Kiểm tra dominator/retained size sau khi hệ thống ổn định hoặc trên replica điều tra.

Không tăng Xmx vượt container budget. Nếu cần heap dump, lưu ý file có thể gần bằng heap size, làm disk đầy và tạo pause đáng kể. Không chạy nhiều heap dump đồng thời trên mọi replica.

### 7.3. Off-heap/direct/native memory

Triệu chứng:

- Container memory tăng trong khi heap tương đối ổn định.
- Direct buffer count/capacity/used tăng.
- NMT native categories tăng hoặc RSS/PSS tăng.
- Native allocator hoặc library giữ memory.

Hành động:

- Giới hạn direct buffer và tổng retained bytes.
- Giảm concurrent network/file operations.
- Kiểm tra buffer retain/release và ownership reference counting.
- Hạn chế mapping window và số file mapping.
- Pause workload tạo native allocation lớn.
- Dùng NMT, process mapping và cgroup metrics để phân loại.

Không kết luận memory leak chỉ từ RSS tăng; page cache/mmap có thể là nguyên nhân. Không dùng System.gc() như biện pháp phục hồi mặc định cho native/direct memory.

### 7.4. Thread exhaustion

Triệu chứng:

- Thread count tăng gần giới hạn process/container.
- Nhiều thread WAITING/BLOCKED hoặc stuck trong I/O.
- Executor active và queue cao.
- Thread creation thất bại hoặc request không được schedule.

Hành động:

- Giảm admission và concurrency của workload block.
- Kiểm tra thread dump để phân nhóm stack trace giống nhau.
- Tìm lock contention, pool starvation và blocking call không có timeout.
- Dừng producer tạo task nhanh hơn consumer.
- Dùng bounded executor/queue và giới hạn thread creation.
- Xác minh interrupt/cancellation và resource cleanup.

Không tăng max thread hoặc chuyển toàn bộ sang virtual thread mà chưa kiểm tra carrier pinning, native call, socket/DB limits và downstream concurrency. Virtual thread không làm backend có thêm connection hoặc CPU.

### 7.5. File descriptor và socket exhaustion

Triệu chứng:

- Open FD gần RLIMIT_NOFILE.
- Lỗi Too many open files.
- Socket state tăng, connect/accept thất bại.
- Ephemeral port hoặc NAT table cạn.

Hành động:

- Dừng hoặc giảm client tạo connection churn.
- Kiểm tra FD theo loại: socket, file, pipe, log và temp file.
- Xác định owner của FD lâu sống và kiểm tra close lifecycle.
- Giảm connection creation rate; reuse pool nếu phù hợp.
- Áp dụng connect/read timeout và giới hạn pending connect.
- Drain socket/connection theo policy của protocol.

Không tăng ulimit hoặc thay đổi kernel TCP settings theo cảm tính. Nếu có leak, limit cao hơn chỉ kéo dài thời gian tới khi cạn. Không kill process hoặc force-close socket khi chưa hiểu transaction/data semantics.

### 7.6. Connection pool exhaustion

Triệu chứng:

- Active connection chạm max.
- Pending borrower và acquire timeout tăng.
- Query/transaction duration kéo dài.
- Connection không quay lại idle.

Hành động:

- Giảm concurrency tới dependency.
- Pause batch/reporting dùng cùng pool.
- Kiểm tra connection leak, transaction mở lâu và query chậm.
- Giới hạn thời gian acquire và query.
- Bảo vệ connection quota cho luồng quan trọng.
- Mở circuit nếu dependency đang lỗi hoặc không còn capacity.

Không tăng pool max nếu database đã đạt CPU, lock, IOPS hoặc connection limit. Pool lớn hơn có thể làm database tệ hơn.

### 7.7. Queue và buffer exhaustion

Triệu chứng:

- Queue depth/oldest age tăng.
- Retained bytes tăng.
- Consumer throughput thấp hơn producer rate.
- Rejection hoặc deadline expiry tăng.

Hành động:

- Giảm producer/admission rate.
- Pause hoặc throttle consumer theo khả năng downstream.
- Giới hạn queue theo cả item count, byte và age.
- Bỏ task hết deadline trước khi thực thi.
- Coalesce duplicate task hoặc deduplicate message.
- Giữ semantics ack/commit; chỉ ack khi dữ liệu đã được xử lý hoặc lưu bền vững theo contract.

Không tăng queue size để che throughput deficit. Queue lớn hơn thường biến overload thành memory growth và latency dài hơn.

### 7.8. Disk exhaustion

Triệu chứng:

- Filesystem gần đầy hoặc inode cạn.
- Log/temp/spool tăng nhanh.
- Dump hoặc export giữ dung lượng lớn.
- Write failure làm request hoặc queue bị kẹt.

Hành động:

- Dừng log flood hoặc job sinh file lớn.
- Kiểm tra dung lượng và inode theo filesystem/mount.
- Xác định file thuộc ứng dụng nào và retention policy.
- Rotate/compress/xóa file tạm chỉ khi owner xác nhận file không còn được sử dụng.
- Tạm dừng dump/export và kiểm soát dung lượng output.
- Giữ đủ disk cho log, journal, metadata và hoạt động phục hồi.

Không xóa file đang mở hoặc file dữ liệu chưa xác minh. Unlink file đang mở có thể không giải phóng disk cho tới khi handle đóng; kiểm tra deleted-open files khi disk usage không giảm.

## 8. Cô lập dependency bằng circuit breaker và bulkhead

Khi một dependency suy giảm:

1. Giới hạn concurrency và queue dành cho dependency đó.
2. Dừng retry khi budget cạn hoặc breaker open.
3. Fail fast các request mới phụ thuộc vào dependency.
4. Dùng fallback/cache/stale result nếu semantics cho phép.
5. Giữ capacity cho dependency khác và health/control-plane.
6. Chỉ cho phép số probe nhỏ khi half-open.

Circuit breaker ngăn gọi liên tục tới dependency có tỷ lệ lỗi cao. Bulkhead giới hạn lượng tài nguyên đang bị chiếm. Retry budget giới hạn attempt bổ sung. Ba cơ chế này bổ trợ nhau; không thay thế admission control.

### 8.1. Fallback phải có ngân sách riêng

Fallback có thể cũng tiêu tài nguyên:

- Cache fallback có thể tạo cache stampede.
- Stale read có thể làm cache memory tăng.
- Local computation có thể tăng CPU.
- Secondary database có thể bị chuyển toàn bộ traffic.
- Queue deferred work có thể tăng retained bytes.

Đặt quota, TTL, concurrency và byte budget cho fallback. Không chuyển tải vô hạn từ dependency A sang dependency B.

### 8.2. Graceful degradation

Giảm chức năng phụ để giữ chức năng cốt lõi:

- Bỏ enrichment/recommendation tùy chọn.
- Trả cached/stale data có thời hạn và gắn rõ freshness semantics.
- Tắt báo cáo/export/batch không khẩn cấp.
- Giảm response fields hoặc page size.
- Hạn chế upload/streaming lớn.
- Trả lỗi rõ ràng cho operation không thể thực hiện an toàn.

Không trả dữ liệu stale cho nghiệp vụ yêu cầu consistency nghiêm ngặt. Fallback phải được xác định trong contract, không được tự ý làm sai semantics nghiệp vụ.

## 9. Phục hồi có giới hạn

Sau khi usage giảm, không mở toàn bộ traffic ngay. Capacity có thể chưa ổn định; cache lạnh, connection pool rỗng, GC backlog hoặc retry từ client có thể tạo đợt tải mới.

Một quy trình phục hồi:

1. Xác nhận xu hướng resource usage đã ổn định hoặc giảm.
2. Xác nhận queue age và pending borrower đang drain.
3. Xác nhận dependency khỏe bằng health signal và probe có giới hạn.
4. Mở lại một nhóm traffic nhỏ hoặc tăng một nấc admission/concurrency.
5. Quan sát latency, error rate, queue, pool, CPU và memory trong một cửa sổ đủ dài.
6. Nếu các chỉ số giữ ổn định, tăng thêm một nấc.
7. Nếu bất kỳ resource nào tăng nhanh hoặc SLO xấu, dừng tăng và quay về mức trước.
8. Mở lại batch/consumer/optional workload sau cùng.
9. Xác nhận backlog được xử lý với rate không vượt downstream capacity.
10. Giữ alert và guardrail tăng cường trong giai đoạn hậu phục hồi.

### 9.1. Tăng tải theo nấc

Có thể dùng một kế hoạch minh họa:

| Giai đoạn | Admission | Điều kiện chuyển tiếp |
|---|---|---|
| Stabilize | Chỉ giữ critical traffic | Resource không còn tăng ròng, error rate giảm |
| Probe | Một lượng probe nhỏ | Dependency response ổn định, không tăng pending |
| Canary | Một phần nhỏ traffic bình thường | Latency, queue và resource nằm trong guardrail |
| Ramp | Tăng từng nấc có đo lường | Mỗi nấc ổn định qua observation window |
| Restore | Mở workload còn lại | Backlog, pool, memory và SLO ổn định |

Phần trăm cụ thể phải dựa trên capacity test và mức độ sự cố; không có một tỷ lệ ramp phù hợp cho mọi hệ thống. Giữ mỗi nấc đủ lâu để thấy tail latency, GC, connection reuse và queue drain.

### 9.2. Không xả backlog cùng lúc

Consumer restart hoặc dependency hồi phục có thể khiến toàn bộ queue được xử lý đồng thời. Dùng:

- Consumer concurrency cap.
- Rate limit theo dependency.
- Jitter cho scheduled/batch jobs.
- Queue age và deadline expiration.
- Retry budget và deduplication.
- Drain rate không vượt service rate của backend.

Nếu backlog đã quá deadline hoặc không còn giá trị, áp dụng expiration/quarantine theo business policy thay vì xử lý vô điều kiện.

### 9.3. Theo dõi sau mỗi bước ramp

Guardrail cần có:

- CPU usage và throttling.
- Heap after-GC, allocation rate và GC pause.
- Container memory current/max và OOM/high events.
- Thread count, runnable/blocked và executor queue.
- FD/socket và connection pool pending.
- Request p95/p99, timeout, rejection và retry ratio.
- Queue oldest age, retained bytes và consumer lag.
- Dependency latency/error rate và circuit state.

Nếu chỉ số bắt đầu xấu, dừng ramp ngay. Không đợi hard limit hoặc alert critical mới rollback admission.

## 10. Khi nào restart hoặc scale out?

Restart có thể giải phóng resource bị giữ trong process, nhưng cũng xóa một phần bằng chứng và có thể gây reconnect storm. Chỉ restart khi:

- Đã xác định replica cụ thể là bất thường hoặc không còn phục hồi tại chỗ.
- Đã drain hoặc chấp nhận mất các request in-flight theo policy.
- Đã lưu đủ diagnostics cần thiết.
- Các replica còn lại có capacity nhận traffic.
- Có giới hạn tốc độ restart và kế hoạch warm-up.

Scale out có thể giúp khi bottleneck là tài nguyên có thể phân tán theo replica và backend còn capacity. Không scale out để chữa:

- Database connection limit đã cạn.
- Shared downstream overload.
- Global quota hoặc rate limit.
- Shared filesystem/disk bottleneck.
- Retry storm.
- Memory leak lặp lại ở mọi replica.

Trước khi scale, tính tổng downstream concurrency mới. Nếu mỗi replica có pool max 40 và tăng từ 5 lên 10 replica, potential database connections tăng từ 200 lên 400. Backend có thể quá tải hơn dù CPU mỗi container giảm.

## 11. Điều phối incident và ghi nhận thay đổi

Khi sự cố kéo dài, phân vai rõ:

- **Incident lead:** quyết định mức độ, ưu tiên và thứ tự hành động.
- **Service owner:** hiểu semantics request, queue, pool và dependency.
- **Runtime/platform owner:** theo dõi JVM, cgroup, OS và container limits.
- **Communicator:** cập nhật trạng thái và ảnh hưởng cho bên liên quan.

Ghi lại mỗi thay đổi:

| Trường | Nội dung |
|---|---|
| Thời điểm | Timestamp và timezone |
| Phạm vi | Service, replica, route, tenant, dependency |
| Tín hiệu | Metric/log/trace dẫn tới quyết định |
| Hành động | Admission, pause, breaker, drain, restart hoặc ramp |
| Kỳ vọng | Chỉ số nào cần giảm/ổn định |
| Kết quả | Quan sát sau thay đổi |
| Rollback | Điều kiện quay lại cấu hình trước |

Chỉ thay đổi một nhóm biến có liên quan mỗi lần nếu tình huống cho phép. Nếu đồng thời tăng pool, giảm timeout, scale out và restart, sẽ khó biết biện pháp nào có tác dụng hoặc gây tác dụng phụ.

## 12. Quy trình điều tra sau khi đã ổn định

Sau khi áp lực giảm, tìm nguyên nhân gốc thay vì dừng ở hành động giảm tải:

1. Xây timeline từ deploy, traffic change, dependency incident và resource metrics.
2. Xác định resource đầu tiên vượt baseline, không chỉ resource cuối cùng bị cạn.
3. Phân biệt leak, burst, overload, capacity mismatch và external failure.
4. Tìm workload/route/tenant/dependency đóng góp nhiều nhất.
5. Kiểm tra allocation/release lifecycle, timeout và cancellation.
6. Kiểm tra retry, queue, cache và fallback có khuếch đại tải không.
7. Xem capacity limit ở JVM, container, OS và backend.
8. Xác định guardrail hoặc alert nào đã thiếu/chậm.
9. Đề xuất sửa code/config, quota, observability và runbook.
10. Tạo load/fault test tái hiện failure mode và chứng minh biện pháp phòng ngừa.

### 12.1. Phân loại nguyên nhân gốc

| Nhóm | Dấu hiệu | Hướng khắc phục lâu dài |
|---|---|---|
| Leak | Usage tăng qua nhiều chu kỳ dù tải không tăng | Sửa ownership/close/release, bounded cache |
| Burst | Tải tăng đột ngột, sau đó tự giảm | Admission, rate limit, queue bound |
| Overload | Arrival rate dài hạn lớn hơn service rate | Capacity plan, load shedding, backpressure |
| Dependency failure | Downstream latency/error tăng trước resource exhaustion | Bulkhead, breaker, timeout, fallback |
| Configuration mismatch | Pool/threads/heap không phù hợp container/backend | Recalculate budgets và limits |
| Retry amplification | Attempt rate tăng nhanh hơn logical request rate | Retry budget, jitter, single retry owner |
| Unbounded data | Queue/cache/buffer giữ dữ liệu không giới hạn | Item/byte/age cap và eviction |
| Host/container pressure | Cgroup/OS limit bị chạm dù process metric bình thường | Container sizing, node capacity, kernel limits |

## 13. Ví dụ tình huống: database chậm làm cạn thread và connection

Giả sử request rate không đổi nhưng database latency tăng từ 50 ms lên 2 giây:

1. Request giữ JDBC connection lâu hơn.
2. Active connection chạm pool max.
3. Request mới chờ pool; worker bị giữ trong trạng thái waiting.
4. Queue và request in-flight tăng.
5. Deadline hết, caller trả timeout nhưng query cũ có thể vẫn chạy.
6. Retry tạo query mới, tăng tải database và connection pressure.

Phản ứng:

- Giảm admission của route phụ thuộc database.
- Pause batch/reporting dùng cùng database.
- Giới hạn retry và mở circuit khi cần.
- Kiểm tra query, transaction và connection release.
- Giữ quota cho operation quan trọng.
- Xác minh cancellation thực sự dừng query và trả connection.
- Khi database hồi phục, mở probe nhỏ rồi ramp concurrency từng nấc.

Không tăng JDBC pool max trong lúc database đã chậm và connection limit gần cạn. Tăng pool có thể làm số query đồng thời tăng và kéo dài incident.

## 14. Ví dụ tình huống: memory tăng do queue và payload

Giả sử consumer xử lý 500 message/giây nhưng producer gửi 900 message/giây. Mỗi message giữ trung bình 256 KiB:

\[
\text{backlog growth}=400\ \text{message/s}
\]

\[
\text{retained growth}\approx400\times256\ \text{KiB}=100\ \text{MiB/s}
\]

Chưa tính object overhead, decoded payload, retry metadata và buffer copy. Heap có thể tăng rất nhanh dù mỗi message riêng lẻ nhỏ.

Phản ứng:

- Throttle producer hoặc pause nguồn không khẩn cấp.
- Đặt queue cap theo item count và retained bytes.
- Giảm payload bằng streaming/chunking nếu protocol hỗ trợ.
- Reject hoặc expire message không còn deadline.
- Tăng consumer concurrency chỉ khi downstream và CPU còn capacity.
- Theo dõi heap after-GC, queue age và consumer lag khi ramp.

Không tăng queue capacity để “không mất message”. Dùng durable broker, acknowledgment và retry policy đúng semantics thay vì giữ backlog vô hạn trong heap.

## 15. Checklist giảm tải, cô lập và phục hồi

### Khi bắt đầu incident

- Xác định resource đang cạn và limit thực tế.
- Đo usage, allocation/release rate, pending, age và headroom.
- Xác định route, tenant, dependency, workload hoặc replica gây áp lực.
- Bảo vệ health, metrics và control-plane capacity.
- Chọn load shedding có phạm vi nhỏ và có thể rollback.

### Khi giảm tải và cô lập

- Admission/concurrency/byte budget có giới hạn.
- Queue có cap theo item, byte và age.
- Pause batch/optional workload khi cần.
- Bulkhead và connection quota tách theo dependency.
- Tenant fairness ngăn một nguồn chiếm capacity.
- Retry/reconnect/redelivery có budget, backoff và jitter.
- Circuit breaker/fallback có giới hạn riêng.
- Không tăng worker, pool hoặc queue khi chưa xác định bottleneck.

### Khi phục hồi

- Dependency được probe bằng concurrency nhỏ.
- Queue/backlog drain rate không vượt service rate.
- Traffic được mở từng nấc và quan sát đủ lâu.
- CPU, heap, native, thread, FD, socket, pool và queue còn headroom.
- Timeout, rejection, retry ratio và SLO trở về baseline.
- Có rollback condition cho từng nấc ramp.
- Restart/scale out được thực hiện có kiểm soát và không tạo reconnect storm.

### Sau incident

- Timeline và nguyên nhân gốc được ghi nhận.
- Có bằng chứng về resource đầu tiên mất headroom.
- Sửa ownership, boundedness, timeout hoặc admission policy.
- Thêm metrics/alerts/runbook còn thiếu.
- Load/fault test tái hiện và xác nhận biện pháp mới.

Giảm tải có chọn lọc ngăn công việc mới tiếp tục chiếm tài nguyên; bulkhead và quota cô lập failure domain; phục hồi từng bước ngăn backlog, retry và reconnect tạo ra đợt overload thứ hai. Chỉ mở lại toàn bộ workload khi resource usage, queue age, dependency health và user-facing SLO cùng cho thấy hệ thống đã ổn định.
