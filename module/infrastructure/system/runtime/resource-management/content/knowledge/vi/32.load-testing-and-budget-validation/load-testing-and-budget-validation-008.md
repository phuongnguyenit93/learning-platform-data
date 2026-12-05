# Chèn lỗi downstream chậm, mất kết nối và timeout

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, timeout và giới hạn tải; theo dõi chỉ số JVM/container và xử lý nghẽn hoặc rò rỉ. Một service có thể hoạt động tốt khi dependency khỏe nhưng cạn thread, connection hoặc memory khi downstream chậm, mất kết nối hay không phản hồi. Kiểm thử tải vì thế cần chủ động chèn lỗi ở dependency để xác minh timeout, cancellation, retry, circuit breaker, backpressure và cleanup hoạt động cùng nhau.

Fault injection phải trả lời câu hỏi cụ thể: khi database phản hồi chậm, HTTP dependency reset socket hoặc broker không trả lời trước deadline, service có giữ tài nguyên vô hạn không; có retry khuếch đại tải không; request quan trọng còn capacity không; và hệ thống phục hồi thế nào khi dependency khỏe lại?

## 1. Mục tiêu của fault injection downstream

Chèn lỗi có kiểm soát để kiểm chứng các thuộc tính:

- Request kết thúc trong deadline đã cam kết.
- Thread/worker không bị giữ vô hạn bởi blocking call.
- Connection lease, socket, buffer và semaphore được release đúng lifecycle.
- Retry có giới hạn, backoff và jitter; không nhân tải khi dependency đang lỗi.
- Circuit breaker hoặc bulkhead cô lập failure theo destination.
- Queue và in-flight work không tăng không giới hạn.
- Load shedding giữ capacity cho workload quan trọng.
- Sau khi fault được gỡ, client/pool và service phục hồi mà không cần restart ngoài dự kiến.

Fault injection không nhằm chứng minh service luôn thành công. Khi downstream không thể phục vụ, kết quả đúng có thể là fail fast, trả lỗi có semantics rõ, hoặc defer công việc bền vững theo contract.

## 2. Phân biệt các loại lỗi downstream

| Fault | Biểu hiện | Điều cần kiểm chứng |
|---|---|---|
| Latency tăng | Kết nối thành công nhưng response chậm | Deadline propagation, pool occupancy, tail latency |
| Connection refused | TCP connect bị từ chối ngay | Connect error handling, retry budget, breaker |
| Connection reset | Socket bị peer/proxy reset | I/O exception, lease cleanup, retry semantics |
| Packet blackhole | Không có response hoặc FIN/RST | Connect/read timeout, cancellation, FD release |
| Half-open/partial close | Một chiều truyền dữ liệu bị gián đoạn | Read/write timeout và protocol handling |
| DNS failure/slow resolution | Resolve lỗi hoặc kéo dài | DNS timeout/cache behavior, overall deadline |
| TLS handshake delay/failure | Handshake chậm hoặc cert/protocol lỗi | Handshake timeout, CPU, socket cleanup |
| Pool exhaustion | Không lấy được connection/stream slot | Acquire timeout, pending queue cap, admission |
| Slow response body | Header đến nhưng body bị treo/chậm | Body/read deadline, stream cancellation |
| Partial response | Body bị truncate hoặc protocol frame sai | Decoder error, retry safety, partial result cleanup |
| Downstream overload | 429/503 hoặc queue phía dependency tăng | Retry-After, backoff, load shedding |

Không gộp mọi tình huống thành một test timeout duy nhất. Connect timeout, pool acquire timeout, TLS handshake timeout, response/read timeout và end-to-end deadline có thể thất bại ở các giai đoạn khác nhau.

## 3. Đặt fault ở đúng ranh giới

Fault có thể được chèn ở nhiều tầng:

```text
Application
   |
   v
HTTP/JDBC/Broker client
   |
   v
Fault proxy / test stub / network namespace
   |
   v
Downstream test service
```

- **Stub/mock:** phù hợp kiểm thử logic retry, status code và response delay trong unit/component test.
- **Fault proxy:** chèn latency, bandwidth limit, reset hoặc timeout giữa client và test dependency.
- **Network emulation:** mô phỏng packet loss, delay, reordering hoặc blackhole ở network layer; cần môi trường cô lập và quyền phù hợp.
- **Dependency test instance:** mô phỏng query chậm, lock contention, pool saturation hoặc broker lag bên trong dependency.

Fault phải nằm trên đường traffic thật mà client sử dụng. Nếu ứng dụng bypass proxy qua một địa chỉ khác, test sẽ không thực sự chèn lỗi.

## 4. Chọn công cụ theo tầng kiểm thử

| Công cụ/cách làm | Phù hợp với | Lưu ý |
|---|---|---|
| Mock/stub trong test | Status, exception, delay có kiểm soát | Không mô phỏng đầy đủ TCP/TLS/pool behavior |
| WireMock hoặc HTTP test server | HTTP latency, response body chậm, status/error | Kiểm tra timeout ở client thực tế |
| Toxiproxy hoặc fault proxy tương đương | TCP latency, bandwidth, reset, timeout | Proxy trở thành một thành phần cần quan sát |
| Test database/proxy | Query delay, connection drop, pool behavior | Dùng dữ liệu và schema thử nghiệm |
| Broker test cluster | Consumer pause, broker unavailable, ack delay | Xác minh redelivery và offset semantics |
| Network namespace / `tc netem` | Packet delay/loss/reorder | Cần quyền mạng; chỉ dùng namespace/host thử nghiệm |

Chọn công cụ ít phức tạp nhất vẫn tạo đúng failure mode. Một mock ném `SocketTimeoutException` có thể test nhánh xử lý exception, nhưng không chứng minh socket/connection pool thật được release đúng khi peer blackhole.

## 5. An toàn khi chèn lỗi

Fault injection có thể làm hỏng cả môi trường nếu proxy hoặc network rule áp dụng nhầm scope. Trước mỗi lần chạy:

1. Dùng staging, ephemeral environment hoặc canary được phê duyệt.
2. Giới hạn target bằng hostname/port của dependency thử nghiệm.
3. Xác nhận không trỏ tới production database, broker hoặc API thật.
4. Ghi lại cách tắt fault và rollback network rule.
5. Đặt thời gian tự hết hạn cho fault nếu công cụ hỗ trợ.
6. Giới hạn concurrency, duration, request rate và test data.
7. Đặt stop condition theo error rate, resource headroom và SLO.
8. Có người sở hữu test và quan sát dashboard trong suốt run.

Không áp `tc netem`, firewall drop hoặc proxy toxic lên interface/host dùng chung nếu chưa cô lập network namespace. Không dùng dữ liệu production có side effect; ưu tiên account, schema và topic riêng.

## 6. Xác định baseline trước khi chèn fault

Chạy workload khỏe trước để có baseline:

- Request arrival rate và successful throughput.
- p50/p95/p99 latency theo endpoint.
- CPU process/container và throttling.
- Heap used/post-GC occupancy, allocation rate, RSS/direct memory.
- Platform/virtual threads, executor active/queued/rejected.
- Connection pool active/idle/pending/acquire wait.
- Socket/FD count và connection creation rate.
- Retry attempts, breaker state và timeout count.
- Downstream latency/error rate.

Baseline phải dùng cùng payload, concurrency, pool size, replica count và workload mix với fault run. Nếu baseline không ổn định, kết quả fault test khó diễn giải.

## 7. Thiết kế workload và test matrix

Mỗi test case cần ghi:

- Target dependency và protocol.
- Fault type, direction và intensity.
- Tỷ lệ request bị ảnh hưởng.
- Duration và ramp-up/ramp-down.
- Request rate/concurrency và payload size.
- Timeout/deadline đang cấu hình.
- Expected client outcome.
- Expected resource bounds.
- Recovery behavior sau khi bỏ fault.

Ví dụ ma trận:

| Scenario | Fault injection | Expected behavior |
|---|---|---|
| S1 – Slow response | Thêm latency cố định 200 ms | Request hoàn tất nếu deadline đủ; pool wait không tăng vô hạn |
| S2 – Tail latency | 5% request chậm 3–5 s | p99 tăng có giới hạn; deadline hết thì cancel và release |
| S3 – Connect refused | Từ chối TCP connect | Fail nhanh; retry bị giới hạn |
| S4 – Reset after accept | Reset socket sau khi accept | Client xử lý I/O error; lease được trả/evict đúng |
| S5 – Blackhole | Drop traffic không trả lời | Timeout xảy ra theo budget; worker/FD không bị giữ vô hạn |
| S6 – Slow body | Trả header rồi stream body chậm | Read/body deadline được áp dụng |
| S7 – Pool saturation | Dependency giữ connection lâu | Acquire timeout; pending queue bounded |
| S8 – Recovery | Gỡ fault sau một khoảng | Breaker đóng lại có kiểm soát; latency và pool trở baseline |

Không chạy tất cả fault cùng lúc ở vòng đầu. Thay một biến mỗi run để biết cơ chế nào tạo ra kết quả.

## 8. Chèn downstream latency cố định

Latency cố định giúp xác minh timeout budget và pool hold time. Ví dụ dependency vốn phản hồi 30 ms, fault proxy thêm 250 ms.

Kiểm tra:

- Client timeout có lớn hơn latency mới cộng network/processing budget không?
- Connection lease bị giữ thêm bao lâu?
- Concurrency cần thiết có tăng theo thời gian service time không?
- Queue age và pool pending có tăng dù arrival rate không đổi không?
- p95/p99 có nằm trong SLO hoặc có reject đúng khi không thể đáp ứng?

Đừng chỉ đo average latency. Một dependency chậm làm connection lease giữ lâu hơn; theo Little's Law, active concurrency có thể tăng gần `arrival rate × service time` khi arrival rate giữ nguyên.

## 9. Chèn tail latency và latency distribution

Downstream thực tế thường không chậm đều. Một phần nhỏ request có thể kéo dài nhiều giây do GC, lock, disk hoặc queueing.

Test nên có phân phối:

- 90% response trong 40 ms.
- 9% response trong 300 ms.
- 1% response trong 3 s hoặc quá deadline.

Đây là profile giả lập, không phải mục tiêu chung. Chọn phân phối dựa trên dependency SLO và failure history.

Quan sát p50/p95/p99, timeout rate, request concurrency, connection hold duration và queue age. Một average đẹp có thể che p99 gây timeout hàng loạt.

## 10. Chèn connection refused

Connection refused thường xuất hiện khi port không listen hoặc proxy chủ động từ chối connect. Đây là lỗi nhanh, khác với blackhole.

Kiểm tra:

- Client phân loại connect exception đúng không?
- Retry có giới hạn theo operation/deadline không?
- Circuit breaker có mở khi lỗi liên tục không?
- Client có tạo connection mới liên tục gây SYN/handshake storm không?
- Pool có loại connection lỗi và phục hồi khi destination hoạt động lại không?

Không retry connection refused theo vòng lặp không delay. Backoff và jitter giúp giảm đồng bộ reconnect từ nhiều replica.

## 11. Chèn connection reset

Reset có thể xảy ra trước khi gửi request, giữa lúc gửi body, sau khi server xử lý nhưng trước khi response về, hoặc giữa response body.

Test các thời điểm khác nhau vì semantics khác nhau:

- Reset trước khi server nhận request: retry có thể an toàn tùy operation.
- Reset sau khi server đã nhận request nhưng client chưa biết kết quả: side effect có thể đã xảy ra.
- Reset giữa response body: response không đầy đủ; không được coi là success.

Với operation ghi dữ liệu, retry sau reset cần idempotency key hoặc deduplication contract. Không giả định network exception đồng nghĩa downstream chưa thực hiện side effect.

## 12. Chèn packet blackhole

Blackhole làm packet bị drop mà không gửi RST/FIN. Client có thể không nhận được lỗi ngay; thời gian phát hiện phụ thuộc connect/read timeout, TCP retransmission và client implementation.

Đây là test quan trọng để phát hiện call bị treo lâu hơn deadline. Cần kiểm tra:

- Connect timeout cho SYN/handshake.
- Read/response timeout cho response không đến.
- Overall deadline cho toàn operation.
- Cancellation có đóng/cancel socket exchange thật không.
- Thread, connection lease và in-flight counter giảm sau timeout.

Blackhole khác reset: reset thường báo lỗi nhanh; blackhole kiểm tra timeout và resource retention.

## 13. Chèn slow response body

Server có thể gửi response headers nhanh rồi stream body từng chunk chậm hoặc ngừng giữa chừng. Một response timeout chỉ áp dụng đến headers có thể không giới hạn thời gian đọc body.

Test:

- Header delay.
- Inter-chunk delay.
- Body stall sau một số byte.
- Body truncate trước content length.
- Stream kéo dài hơn overall deadline.

Kiểm tra client đóng response body/stream khi timeout, trả connection về pool hay evict socket lỗi theo contract. Không để response body chưa consume/close giữ connection lease sau khi caller đã bỏ request.

## 14. Phân biệt timeout theo giai đoạn

| Timeout | Giới hạn giai đoạn | Ví dụ failure |
|---|---|---|
| DNS timeout | Resolve hostname | DNS server chậm/không trả lời |
| Connect timeout | Thiết lập TCP connection | SYN blackhole hoặc connect refused |
| TLS handshake timeout | Thỏa thuận TLS | Peer chậm hoặc handshake bị treo |
| Pool acquire timeout | Chờ connection/stream slot | Pool hết capacity |
| Write timeout | Gửi request/body | Peer không đọc hoặc network congestion |
| Read/response timeout | Chờ response hoặc byte tiếp theo | Downstream xử lý chậm/body stall |
| Overall deadline | Toàn bộ operation qua mọi stage | Tổng thời gian vượt caller budget |

Client library có thể đặt tên timeout khác nhau hoặc gộp một số giai đoạn. Đọc đúng contract của phiên bản thư viện đang dùng và kiểm tra bằng fault injection; không suy ra semantics chỉ từ tên property.

## 15. Deadline end-to-end và timeout budget

Timeout từng hop không được cộng thành thời gian vượt deadline của caller. Một operation có thể tiêu thụ thời gian ở queue, pool acquire, DNS, connect, TLS, write, server processing, read và cleanup.

\[
T_{remaining} = D_{absolute} - now_{monotonic}
\]

Budget cho downstream call nên là phần còn lại sau các giai đoạn trước và reserve cho response/cleanup. Khi remaining deadline không đủ, fail fast thay vì bắt đầu call mới.

Không reset timeout đầy đủ tại mỗi retry hoặc mỗi hop. Truyền relative timeout/absolute deadline theo protocol contract; mỗi process dùng monotonic clock cục bộ để tính elapsed time.

## 16. Timeout phải giải phóng resource

Timeout chỉ hữu ích nếu nó dẫn đến cancellation và cleanup thật:

- Cancel future/call qua API của client.
- Đóng hoặc evict connection nếu protocol state không còn reusable.
- Release semaphore/connection lease khi operation thực sự kết thúc.
- Đóng response body và stream.
- Hủy timer và callback không còn cần.
- Xóa/rollback temporary buffer hoặc file theo ownership.
- Giảm in-flight counter và ghi metric timeout.

Caller timeout không chứng minh worker hoặc I/O đã dừng. Nếu worker vẫn dùng connection, không release permit sớm khiến concurrency cap mất ý nghĩa. Cần đo cancellation completion time và resource release latency.

## 17. Retry dưới downstream failure

Retry làm tăng tải khi dependency yếu. Test phải xác minh:

- Retry chỉ cho exception/status có thể retry.
- Số attempt có giới hạn.
- Backoff tăng dần và có jitter.
- Retry budget theo operation/tenant/destination.
- Deadline còn đủ trước khi bắt đầu attempt mới.
- Không giữ connection lease hoặc worker trong lúc backoff.
- Idempotency cho operation có side effect.
- Retry-After được tôn trọng nếu contract yêu cầu.

Không retry local pool-acquire timeout vô hạn: đó có thể là saturation nội bộ. Không retry 4xx nghiệp vụ hoặc validation failure như lỗi tạm thời.

## 18. Test retry amplification

Giả sử mỗi request có tối đa 3 attempts. Nếu mỗi replica nhận 500 request/s và tất cả retry đủ 3 lần, downstream có thể nhận tới 1.500 attempts/s từ một replica trong tình huống xấu. Với nhiều replica, amplification lớn hơn.

Trong test:

1. Chèn lỗi 503/reset theo tỷ lệ đã chọn.
2. Đo logical request rate và downstream attempt rate riêng.
3. Xem attempt count phân phối theo request, không chỉ trung bình.
4. Kiểm tra backoff/jitter có tránh retry đồng bộ không.
5. Kiểm tra deadline khiến retry cuối không được bắt đầu khi không còn budget.
6. Xác minh retry budget cắt amplification trước khi dependency bị quá tải.

Metric cần có `logical_requests`, `downstream_attempts`, `retries`, `retry_exhausted` và `retry_delay` với label cardinality giới hạn.

## 19. Circuit breaker trong fault test

Circuit breaker có các trạng thái thường gặp:

- **Closed:** cho phép call và quan sát failures.
- **Open:** fail fast hoặc trả fallback mà không gọi dependency.
- **Half-open:** cho một số probe giới hạn kiểm tra phục hồi.

Test:

1. Downstream khỏe, breaker closed.
2. Chèn latency/error liên tục đủ điều kiện mở breaker.
3. Xác minh call mới fail fast và không chiếm connection pool.
4. Giữ fault trong thời gian open.
5. Gỡ fault, đợi open duration và xác minh half-open chỉ gửi số probe giới hạn.
6. Khi probe thành công, breaker đóng lại và traffic tăng dần.
7. Nếu probe thất bại, breaker quay lại open theo policy.

Không dùng circuit breaker thay timeout. Một call đang treo vẫn cần timeout/cancellation; breaker thường dựa trên kết quả call đã kết thúc.

## 20. Bulkhead và per-destination isolation

Chèn lỗi vào một dependency để xác minh workload khác vẫn hoạt động:

- Destination A chậm; destination B vẫn giữ latency và throughput bình thường.
- JDBC pool cạn; health/control-plane và API không dùng DB vẫn phản hồi.
- Bulk export chậm; interactive request vẫn có worker/connection share.
- Một tenant gây retry storm; tenant khác không bị chiếm hết quota.

Đo executor active/queue, per-destination permits, connection pools, rejection và latency theo route. Nếu mọi request cùng dùng một executor/connection pool, breaker đơn lẻ có thể không đủ isolation.

## 21. Connection pool exhaustion

Giữ connection trong downstream test server lâu hơn bình thường hoặc giảm max pool size trong môi trường test để tạo saturation.

Kiểm tra:

- Active/idle/pending connections.
- Acquire latency và timeout count.
- Max lifetime/idle timeout và validation behavior.
- Connection leak detection nếu pool hỗ trợ.
- Request timeout có cancel query/call hay không.
- Pool không tạo connection vượt max trong reconnect storm.

Pool pending queue cần bounded. Tăng max pool không phải cách sửa mặc định: database có thể chịu ít connection hơn số client muốn mở.

## 22. Database query chậm, lock và transaction timeout

Fault có thể được chèn ở DB test instance:

- Query delay có kiểm soát.
- Lock row/table khiến query chờ.
- Transaction kéo dài.
- Connection bị terminate giữa query.
- DB restart/failover.

Kiểm tra statement/query timeout, transaction deadline, connection lease duration, rollback behavior và pool return/eviction. Sau khi client timeout, database query có thể vẫn tiếp tục nếu driver/server không cancel thực sự; đo server-side active query để xác nhận.

Không dùng query gây lock rộng hoặc load test destructive trên database production.

## 23. HTTP dependency trả 429/503

HTTP 429 thường biểu thị quota/rate limit; 503 thường biểu thị service tạm thời không có capacity. Fault test nên xác minh:

- Client phân loại status đúng theo API contract.
- `Retry-After` được parse và tuân thủ khi có.
- Backoff/jitter và retry budget hoạt động.
- Request không retry khi deadline đã hết.
- Circuit breaker và load shedding phối hợp mà không tạo retry loop.
- Response body được consume/close để connection không bị giữ.

Không retry tất cả 5xx giống nhau nếu contract phân biệt permanent và transient failure. Một số operation không idempotent cần fail rõ thay vì tự retry.

## 24. DNS failure và endpoint rotation

Chèn DNS NXDOMAIN, SERVFAIL, delay hoặc endpoint đổi IP trong test để kiểm tra:

- DNS resolution timeout và retry policy.
- Negative caching và TTL behavior.
- Connection pool có stale connection tới endpoint cũ không.
- Client có refresh endpoint sau failover không.
- DNS retry không làm tạo thread/socket storm.

DNS resolution có thể chạy ngoài request path hoặc dùng cache; kiểm tra behavior thực tế của resolver/JDK/client. Không giả định thay DNS record sẽ lập tức thay socket đang được pool giữ.

## 25. TLS handshake và certificate failure

Test TLS có thể bao gồm handshake chậm, peer đóng trong handshake, certificate hết hạn/không tin cậy và protocol/cipher mismatch.

Kiểm tra:

- TLS handshake timeout nằm trong overall deadline.
- Socket được đóng khi handshake thất bại.
- Không retry certificate/configuration errors như transient network errors vô hạn.
- CPU và thread usage không tăng không giới hạn khi handshake chậm.
- Truststore/certificate rotation có lifecycle rõ.

Không hạ verification hoặc tắt TLS validation để làm test pass. Dùng test certificate/CA riêng cho môi trường thử nghiệm.

## 26. Broker chậm hoặc mất kết nối

Với message broker, chèn broker unavailable, publish ack delay, consumer fetch stall hoặc connection reset.

Kiểm tra:

- Producer send timeout và delivery confirmation.
- Consumer poll/fetch timeout và heartbeat behavior.
- In-flight message cap và prefetch.
- Ack/offset chỉ sau durable processing.
- Rebalance/reconnect không làm xử lý duplicate sai.
- Retry/DLQ và backoff có giới hạn.
- Queue lag và disk retention không tăng vô hạn.

Broker client có thể dùng background threads và connections riêng. Đo thread/FD/pool metrics sau fault và sau recovery.

## 27. Fan-out và một dependency chậm

Một request gọi nhiều downstream có thể hoàn thành theo policy all-required, quorum hoặc partial result. Khi một nhánh chậm:

- Deadline của nhánh không vượt deadline request.
- Hủy nhánh không còn cần khi response đã đủ điều kiện.
- Không giữ kết quả/buffer của nhánh chậm vô hạn.
- Không retry nhánh chậm sau khi caller đã hết deadline.
- Optional enrichment có thể bị bỏ để giữ phần cốt lõi.

Test các trường hợp một nhánh chậm, nhiều nhánh chậm, một nhánh reset và một nhánh trả lỗi. Xác minh cancellation thật sự đi tới client transport và in-flight count giảm.

## 28. Queue buildup khi downstream chậm

Theo Little's Law:

\[
L = \lambda W
\]

Trong đó `L` là số operation trung bình đang ở hệ thống, `lambda` là arrival rate và `W` là thời gian trung bình trong hệ thống. Nếu downstream latency tăng 10 lần trong khi arrival rate không đổi, in-flight work có thể tăng gần 10 lần cho đến khi chạm cap.

Test cần xác minh:

- Queue capacity và queued bytes có hard bound.
- Admission reject/defer khi pool/worker capacity hết.
- Oldest queue age được theo dõi.
- Backpressure truyền về producer/ingress.
- Stale work hết deadline được drop/cancel.
- Best-effort bị shed trước workload quan trọng theo policy.

Không để queue unbounded che giấu saturation bằng cách đổi latency thành memory growth.

## 29. Theo dõi resource trong suốt fault run

Thu thập theo cùng timeline:

| Resource | Metric | Kỳ vọng cần kiểm chứng |
|---|---|---|
| CPU | Process cores, cgroup usage/throttling | Không tăng vô hạn do retry/reconnect |
| Heap | Used, post-GC live set, allocation rate | Không leak qua mỗi failed request |
| Direct/native memory | Buffer capacity, RSS, NMT nếu có | Buffer được release sau timeout |
| Threads | Active/platform/carrier threads, executor queue | Không tạo thread theo từng retry vô hạn |
| FD/socket | Open FD, socket state, connection creation | Connection reset/timeout được cleanup |
| Connection pool | Active/idle/pending/acquire wait | Active lease giảm sau completion/cancel |
| Queue | Depth, bytes, oldest age | Bounded và drain khi fault được gỡ |
| Retry/breaker | Attempts, retry budget, state | Amplification có giới hạn |
| User impact | Throughput, p95/p99, errors, deadline exceeded | Failure được giới hạn trong contract |

Đặt dashboard theo destination và workload class. Tránh label request ID, raw user ID hoặc URL động gây cardinality explosion.

## 30. Assertions cho mỗi fault scenario

Mỗi test nên có assertions ở bốn lớp:

1. **Functional:** caller nhận success, partial result hoặc lỗi đúng contract.
2. **Timing:** operation kết thúc trong deadline/tolerance đã đặt.
3. **Resource:** active leases, threads, FD, buffers và queue quay về baseline hoặc plateau có giải thích.
4. **Recovery:** sau khi fault gỡ, successful throughput và latency phục hồi trong thời gian dự kiến.

Không chỉ assert status code. Một test trả 504 nhưng để connection lease và worker tồn tại vô hạn là test thất bại.

## 31. Ví dụ test harness giả lập latency và disconnect

Ví dụ pseudocode JUnit để minh họa các assertion; `FaultProxy` là adapter tới proxy/test server có khả năng thêm latency và reset socket:

```java
@Test
void slowDownstreamRespectsDeadlineAndReleasesLease() {
    faultProxy.setLatency(Duration.ofSeconds(2));
    Duration callerBudget = Duration.ofMillis(300);

    long started = System.nanoTime();
    assertThrows(DownstreamTimeoutException.class,
        () -> service.callDependency(callerBudget));
    Duration elapsed = Duration.ofNanos(System.nanoTime() - started);

    assertTrue(elapsed.compareTo(Duration.ofMillis(500)) < 0);
    await().atMost(Duration.ofSeconds(2)).untilAsserted(() -> {
        assertEquals(0, metrics.activeDownstreamLeases());
        assertEquals(0, metrics.inFlightCalls());
    });
}

@Test
void resetConnectionDoesNotLeakPoolLease() {
    faultProxy.resetAfterAccept();

    assertThrows(IOException.class, () -> service.callDependency());
    await().atMost(Duration.ofSeconds(2)).untilAsserted(() ->
        assertEquals(0, metrics.activeDownstreamLeases()));
}
```

Đây là pseudocode: tên exception, proxy API, Awaitility và metric accessor tùy test stack. Test cần chờ cleanup bất đồng bộ có giới hạn thay vì sleep cố định. Trong reset scenario, loại exception và khả năng retry phụ thuộc thời điểm reset và idempotency của operation.

## 32. Ví dụ ma trận tải kết hợp fault

Chạy cùng một workload baseline qua các mức concurrency:

| Concurrency | Downstream khỏe | 10% latency spike | 100% blackhole |
|---:|---|---|---|
| 10 | Đo throughput/latency | Xác minh timeout đơn lẻ | Xác minh fail fast/deadline |
| 50 | Xác minh pool/worker sizing | Xác minh tail latency và queue | Xác minh cap và rejection |
| 100 | Tìm saturation threshold | Xác minh backpressure/load shedding | Xác minh resource không cạn |
| 200 | Chỉ chạy nếu capacity plan cho phép | Đo degradation/recovery | Chỉ chạy trong test environment có hard caps |

Concurrency là ví dụ; thay bằng mức phù hợp service. Không nâng tải nếu previous step đã chạm hard limit hoặc stop condition.

## 33. Fault duration và recovery phase

Test không kết thúc khi fault được inject. Cần đo recovery:

1. Warm-up và baseline ổn định.
2. Ramp tới workload mục tiêu.
3. Bật fault trong khoảng thời gian định trước.
4. Giữ tải trong fault để quan sát steady degradation.
5. Gỡ fault.
6. Tiếp tục tải để quan sát reconnect, pool refill, breaker half-open/closed và queue drain.
7. Hạ tải và xác minh resource quay về baseline.

Connection pool có thể tạo reconnect burst sau recovery. Giới hạn connection creation rate và dùng jitter để không làm dependency vừa hồi phục lại quá tải.

## 34. Recovery criteria

Định nghĩa trước khi chạy:

- Error/timeout rate trở về baseline hoặc SLO.
- Successful throughput phục hồi.
- p95/p99 ổn định trong cửa sổ quan sát.
- Breaker chuyển về closed theo policy.
- Connection pool pending giảm và active/idle ổn định.
- Queue depth/oldest age giảm về mức bình thường.
- Retry attempts không còn cao hơn logical request bất thường.
- Heap/RSS/direct memory và FD/thread count không tiếp tục tăng.

Không đánh dấu recovery chỉ vì proxy đã bỏ fault. Service có thể còn stale connections, breaker open, retry backlog hoặc queue tích tụ.

## 35. Soak test và repeated fault cycles

Chạy fault cycle lặp lại để phát hiện resource leak tích lũy:

- Nhiều chu kỳ slow response.
- Nhiều chu kỳ reset/reconnect.
- Timeout rồi recovery liên tục.
- Broker disconnect/rebalance lặp lại.
- Pool saturation rồi drain.

Giữa các chu kỳ, so sánh baseline của FD, thread, heap post-GC, direct buffer, connection count và queue. Nếu mỗi chu kỳ kết thúc ở mức resource cao hơn mà không có workload retention giải thích, điều tra leak hoặc pool recreation.

## 36. Fault test cho idempotency và side effects

Network failure có thể xảy ra sau khi downstream đã commit side effect nhưng trước khi caller nhận response. Test:

1. Downstream thực hiện write/commit.
2. Fault proxy drop/reset response trước khi client nhận.
3. Client timeout hoặc retry.
4. Xác minh idempotency key/deduplication ngăn duplicate side effect.
5. Kiểm tra caller nhận trạng thái cuối có thể xác định.

Không retry write operation chỉ dựa trên exception. Nếu kết quả không rõ, dùng operation ID/status lookup hoặc idempotent API contract.

## 37. Fault test và distributed tracing

Trace cần phân biệt thời gian:

- Queue wait trước khi call.
- Pool acquire wait.
- DNS/connect/TLS.
- Request write.
- Downstream processing.
- Response first byte/body read.
- Retry backoff và attempt.
- Cancellation/cleanup.

Span của downstream call nên có destination/service name, attempt number và error category đã chuẩn hóa; không gắn payload/secret. Nếu tail sampling, đảm bảo trace collector không trở thành bottleneck trong test overload.

## 38. Kiểm tra timeout ở các client khác nhau

Không giả định HTTP, JDBC và broker có cùng semantics:

| Client | Timeout cần xem | Cleanup cần xác minh |
|---|---|---|
| HTTP | Connect, TLS, response/read, call deadline | Cancel exchange, close body, release/evict connection |
| JDBC | Pool acquire, login/connect, statement/query, transaction | Cancel statement nếu hỗ trợ, rollback, return/evict connection |
| Redis/cache | Connect, command/socket read, pool acquire | Cancel command, release connection, reconnect policy |
| Broker producer | Send/ack/delivery timeout | Pending future cleanup, retry/DLQ policy |
| Broker consumer | Poll/fetch, processing deadline, heartbeat/session | Pause intake, ack/commit ordering, redelivery |

Đọc driver/client version và test thực tế. Một JDBC `Statement.setQueryTimeout()` không nhất thiết giới hạn DNS/connect/login hoặc pool acquire; phải có timeout riêng cho các stage đó.

## 39. Kiểm tra timeout khi process shutdown

Fault downstream chậm có thể trùng thời điểm deploy/termination. Test:

- SIGTERM trong khi downstream call đang treo.
- Admission đóng, request mới bị reject.
- Existing call tiếp tục trong drain budget.
- Hết deadline thì client cancellation được gọi.
- Executor worker kết thúc hoặc được báo chưa dừng.
- Shared pool chỉ đóng sau khi user không còn sử dụng.

Đây là cách kiểm tra timeout, cancellation và graceful shutdown phối hợp; timeout riêng lẻ có thể đúng nhưng lifecycle tổng thể vẫn sai nếu shutdown đóng pool quá sớm.

## 40. Stop conditions và rollback

Dừng test ngay khi một trong các điều kiện xảy ra:

- Production endpoint hoặc dependency ngoài phạm vi test bị ảnh hưởng.
- CPU, memory, FD, pids hoặc disk chạm hard limit.
- Error rate/latency vượt stop threshold đã thống nhất.
- Queue hoặc retry attempts tăng không kiểm soát.
- Fault proxy/test dependency mất khả năng tự phục hồi.
- Không còn người giám sát hoặc không thể xác định test traffic.

Rollback theo thứ tự:

1. Ngừng phát request test mới.
2. Gỡ fault rule/proxy toxic.
3. Chờ in-flight request timeout/cancel trong budget.
4. Xác minh proxy và dependency nhận lại traffic khỏe.
5. Kiểm tra connection pool stale/broken connections và reconnect.
6. Xác minh queue/retry backlog được drain có giới hạn.
7. Thu thập final metrics và dọn test resource.

## 41. Báo cáo kết quả test

Mỗi run nên lưu:

- Build/version/config và replica topology.
- Workload profile, concurrency, request rate và payload distribution.
- Fault location/type/intensity/duration.
- Timeout/deadline/retry/breaker configuration.
- Baseline, fault, recovery metrics.
- Throughput, p50/p95/p99, errors và deadline exceeded.
- CPU/heap/RSS/direct memory/thread/FD/connection/queue peak.
- Retry amplification và circuit breaker transitions.
- Resource cleanup time và recovery time.
- Assertion pass/fail, deviation và follow-up owner.

Không chỉ ghi “test pass”. Nêu rõ fault đã được inject thật ở layer nào, tỷ lệ request chịu fault và metric nào chứng minh resource được giải phóng.

## 42. Checklist review

Khi review fault-injection load test, hãy kiểm tra:

1. Fault được inject đúng network/client/dependency path?
2. Target là test environment cô lập và có rollback?
3. Baseline và workload mix đã ổn định?
4. Có test latency cố định và tail latency?
5. Có phân biệt refused, reset, blackhole, slow body và partial response?
6. Connect, pool acquire, TLS, read và overall deadline được test riêng?
7. Timeout thực sự cancel I/O và release resource?
8. Retry budget/backoff/jitter/idempotency được kiểm chứng?
9. Circuit breaker/bulkhead/load shedding hoạt động đúng?
10. Queue, thread, FD, buffer và connection có hard bounds?
11. Metrics theo destination cho thấy resource usage và hold time?
12. Recovery sau khi gỡ fault có reconnect ramp-up và queue drain?
13. Soak/repeated cycles có phát hiện resource leak?
14. Stop condition và rollback được định nghĩa trước?
15. Artifact/report có đủ baseline, fault và recovery evidence?

## 43. Những điểm cần ghi nhớ

- Chèn lỗi downstream để xác minh timeout, cancellation, retry, breaker, backpressure và resource cleanup dưới tải.
- Phân biệt latency, refused, reset, blackhole, slow body, partial response và pool exhaustion.
- Fault phải được đặt đúng path traffic thực tế; mock exception không thay thế hoàn toàn network fault.
- Connect, TLS, pool acquire, write, read và overall deadline là các budget khác nhau.
- Timeout chỉ hoàn tất khi I/O/task được cancel và resource được release đúng owner.
- Retry cần deadline, attempt cap, backoff, jitter, budget và idempotency cho side effects.
- Circuit breaker không thay timeout; bulkhead bảo vệ destination khác khỏi dependency chậm.
- Downstream latency làm connection/worker hold time tăng và queue tích tụ theo Little's Law.
- Đo active/pending pool, threads, FD, direct buffers, queue age, retries và user-facing p99 cùng timeline.
- Test recovery sau khi gỡ fault; pool reconnect hoặc retry backlog có thể tạo overload thứ hai.
- Chạy soak/repeated cycles để phát hiện leak tích lũy.
- Chỉ inject fault trong môi trường cô lập với stop condition và rollback rõ ràng.

Chèn lỗi downstream chậm, mất kết nối và timeout giúp xác minh service bảo vệ resource trong điều kiện dependency không đáng tin cậy. Khi test cả failure lẫn recovery, đo resource hold time và chứng minh cancellation/cleanup, đội phát triển có thể xác nhận ngân sách CPU, memory, threads, sockets, connection pools và queue vẫn bounded ngay cả khi downstream suy giảm.
