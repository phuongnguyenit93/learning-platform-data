# Kiểm thử khởi động, dừng, khởi động lại và mất kết nối

Một dịch vụ có thể chạy đúng trong điều kiện ổn định nhưng thất bại khi tiến trình khởi động, nhận lệnh dừng, bị restart hoặc mất kết nối với dependency. Những thời điểm chuyển trạng thái này thường làm lộ lỗi mà kiểm thử chức năng thông thường không phát hiện: ứng dụng nhận traffic trước khi sẵn sàng, shutdown cắt ngang giao dịch, restart làm mất công việc đang xử lý, connection pool giữ socket chết hoặc reconnect đồng loạt gây quá tải dependency.

Kiểm thử end-to-end (E2E) cho vòng đời dịch vụ xác minh toàn bộ luồng từ tín hiệu điều khiển, runtime, dependency đến hành vi người dùng và dữ liệu. Bài kiểm thử cần quan sát không chỉ process có chạy hay không mà cả thời điểm service sẵn sàng nhận traffic, cách nó ngừng nhận việc mới, cách hoàn tất hoặc bàn giao công việc đang chạy, cách khôi phục kết nối và cách chứng minh trạng thái nghiệp vụ vẫn đúng.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, đây là một phần của kiểm chứng tổng thể trước khi đưa dịch vụ vào production. Kết quả cần cung cấp bằng chứng rằng startup, shutdown, restart và connection recovery có hành vi dự đoán được, có giới hạn thời gian, có telemetry, có runbook và có điều kiện dừng an toàn. Bài kiểm thử phải được thực hiện trong môi trường được phê duyệt với dữ liệu thử nghiệm, phạm vi rõ ràng và phương án phục hồi.

## 1. Mục tiêu và phạm vi kiểm thử vòng đời

Bốn nhóm hành vi chính cần được kiểm chứng:

- **Startup:** tiến trình khởi động, nạp cấu hình, xác thực dependency, mở listener và chỉ nhận traffic khi đạt điều kiện readiness.
- **Shutdown:** ngừng nhận công việc mới, drain request/job đang chạy, đóng kết nối và kết thúc trong giới hạn thời gian.
- **Restart:** tiến trình cũ kết thúc, tiến trình mới khởi động, trạng thái cần thiết được phục hồi và hệ thống trở lại hoạt động mà không mất hoặc xử lý trùng công việc.
- **Connection loss/recovery:** ứng dụng phát hiện kết nối bị mất, xử lý request đang dở, reconnect có kiểm soát và xác minh dependency cùng nghiệp vụ hoạt động trở lại.

Mục tiêu kiểm thử cần được viết dưới dạng outcome có thể quan sát, ví dụ:

- Sau khi deploy một instance mới, traffic chỉ được route đến instance khi readiness đạt.
- Khi nhận tín hiệu shutdown, instance ngừng nhận request mới, hoàn tất request đang xử lý trong thời hạn cho phép và đóng kết nối sạch.
- Khi worker restart giữa một job, job được tiếp tục hoặc retry theo semantics đã định nghĩa; không tạo duplicate side effect.
- Khi database connection bị reset, ứng dụng không giữ pool connection lỗi vô thời hạn và không retry vô hạn.
- Khi network trở lại, reconnect traffic không tạo retry storm hoặc vượt quota của dependency.
- Sau phục hồi, synthetic transaction thành công, backlog trở về ngưỡng và dữ liệu được đối soát.

### Phạm vi hệ thống

Một bài E2E có thể cần kiểm tra:

- Application process, container, pod hoặc VM.
- Load balancer, ingress, service discovery và health probe.
- Database, cache, message broker, object storage và external API.
- DNS, TLS, mTLS, firewall, proxy và network route.
- Worker, scheduler, consumer group và background job.
- Persistent volume, local state, checkpoint và queue.
- Secret/configuration provider và identity service.
- Deployment controller, orchestrator và autoscaler.
- Monitoring, alerting, log, trace và incident tooling.

Không nhất thiết thử mọi dependency trong một lần. Chọn các dependency nằm trên critical path và các failure mode có thể làm service không khởi động, không dừng an toàn hoặc không phục hồi.

## 2. Phân biệt process state, health và service readiness

Một process đang chạy không đồng nghĩa dịch vụ sẵn sàng. Cần xác định rõ các trạng thái mà hệ thống và operator sử dụng.

| Trạng thái | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Process alive | Runtime/process còn tồn tại | Phát hiện process chết hoặc crash |
| Liveness | Process có thể tiếp tục hoạt động hay cần restart | Orchestrator quyết định có cần thay instance |
| Startup probe | Ứng dụng đã hoàn thành giai đoạn khởi động dài hay chưa | Tránh liveness probe giết process trước khi init xong |
| Readiness | Instance có thể nhận traffic hoặc công việc mới hay không | Load balancer/orchestrator đưa instance vào hoặc ra khỏi pool |
| Dependency health | Dependency có đáp ứng các điều kiện cần thiết hay không | Hỗ trợ quyết định degradation, retry hoặc failover |
| Business readiness | Hành trình nghiệp vụ đại diện hoạt động đúng | Xác nhận service thực sự phục vụ người dùng |

Không nên làm readiness phụ thuộc vào mọi dependency phụ trợ nếu điều đó khiến toàn bộ service bị loại khỏi traffic khi một tính năng không thiết yếu gặp lỗi. Ngược lại, nếu database là dependency bắt buộc để xử lý request, readiness có thể cần phản ánh khả năng sử dụng database. Quyết định phải dựa trên chức năng, degraded mode và failure policy.

### Thiết kế health check

Health endpoint nên:

- Trả trạng thái rõ ràng và có ý nghĩa cho orchestrator.
- Không thực hiện query nặng hoặc tạo side effect.
- Có timeout ngắn và giới hạn tài nguyên.
- Không tiết lộ secret, connection string hoặc topology nhạy cảm.
- Phân biệt liveness với readiness.
- Tránh phụ thuộc vòng: health check gọi một endpoint khác lại gọi chính health check.
- Có metric/log để biết vì sao readiness chuyển sang false.

Health check không thay thế synthetic transaction. Một endpoint trả HTTP 200 có thể chỉ chứng minh web server hoạt động, không chứng minh thanh toán, ghi dữ liệu hoặc xử lý message thành công.

## 3. Xác định điều kiện trước khi khởi động

Startup cần có một tập điều kiện rõ ràng để ứng dụng không nhận traffic khi cấu hình hoặc dependency chưa sẵn sàng.

Các điều kiện thường gặp:

- Artifact, image và runtime version đúng.
- Configuration được tải đầy đủ và hợp lệ.
- Secret/certificate có thể đọc và còn hiệu lực.
- DNS, network route và service discovery hoạt động.
- Database schema tương thích với application version.
- Database connection pool khởi tạo được.
- Message broker và consumer group sẵn sàng nếu workload yêu cầu.
- Cache hoặc object storage ở trạng thái phù hợp.
- Migration hoặc initialization đã hoàn tất theo quy trình.
- Listener mở trên đúng port/interface.
- Readiness chuyển sang true sau khi critical initialization hoàn tất.

### Thứ tự startup và dependency

Không nên giả định mọi dependency phải hoạt động trước khi process có thể khởi động. Một số ứng dụng có thể khởi động ở degraded mode và phục hồi khi dependency trở lại; một số workload cần fail fast vì không thể thực hiện nhiệm vụ an toàn nếu thiếu dependency.

Tài liệu cần chỉ rõ:

- Dependency bắt buộc để process khởi động.
- Dependency chỉ cần trước khi nhận một loại traffic cụ thể.
- Dependency có thể thiếu tạm thời trong degraded mode.
- Timeout cho mỗi bước init.
- Số lần retry và backoff.
- Điều kiện fail fast.
- Cách ghi nhận init failure.
- Ai được gọi khi startup không đạt.

### Tránh retry vô hạn khi khởi động

Nếu database không sẵn sàng, một process có thể retry mãi, giữ tài nguyên và tạo log liên tục. Startup policy nên có deadline hoặc số lần thử phù hợp, backoff có jitter và kết quả rõ ràng. Orchestrator có thể restart theo policy, nhưng cần tránh vòng crash/restart quá nhanh làm tăng tải hoặc che nguyên nhân.

## 4. Kiểm thử cold start và warm restart

Cold start và warm restart có thể tạo hành vi khác nhau.

- **Cold start:** process mới không có cache hoặc state trong memory; phải tải cấu hình và dựng kết nối từ đầu.
- **Warm restart:** một số state hoặc dependency bên ngoài còn tồn tại; cache, DNS, connection pool hoặc session có thể ảnh hưởng kết quả.
- **Scale-out start:** nhiều instance cùng khởi động khi autoscaler hoặc rollout tăng replica.
- **Crash recovery:** process chết bất ngờ, không chạy shutdown hook đầy đủ.
- **Host/node restart:** runtime và local ephemeral state có thể mất cùng lúc.

### Kiểm tra cold start

- Thời gian từ process start đến startup complete.
- Thời gian đến readiness.
- Thời gian đến synthetic transaction thành công.
- Số lần gọi dependency trong init.
- Connection pool warm-up và DNS lookup.
- Cache warm-up hoặc tải dữ liệu ban đầu.
- Migration/leader election nếu có.
- Memory/CPU spike và lỗi timeout.
- Khả năng nhiều instance cùng cold start.

### Kiểm tra warm restart

- Config và secret version được tải đúng.
- Instance mới không dùng connection cũ hoặc DNS cache stale.
- Lease/lock cũ được giải phóng hoặc hết hạn an toàn.
- Consumer group rebalance đúng.
- Session hoặc checkpoint được phục hồi theo thiết kế.
- Không có hai instance cùng thực hiện một singleton task ngoài ý muốn.

Không đo startup bằng một lần duy nhất. Lặp lại với điều kiện đại diện và ghi nhận phân bố thời gian, đặc biệt khi service có nhiều dependency hoặc cache lớn.

## 5. Kiểm thử readiness và traffic admission

Readiness là cổng kiểm soát traffic. Nếu bật quá sớm, request có thể đi đến instance chưa sẵn sàng; nếu false quá lâu, capacity khả dụng giảm và instance có thể bị loại khỏi load balancer không cần thiết.

### Kịch bản kiểm tra

1. Khởi động instance mới.
2. Quan sát startup probe, liveness và readiness.
3. Gửi request hoặc synthetic check trong khi init.
4. Xác nhận instance chưa nhận traffic nghiệp vụ trước khi readiness đạt.
5. Khi critical dependency sẵn sàng, xác nhận readiness chuyển true.
6. Xác nhận load balancer/orchestrator bắt đầu route traffic.
7. Kiểm tra request thành công và telemetry bình thường.
8. Làm dependency critical mất kết nối theo kịch bản được phê duyệt.
9. Xác nhận readiness/degraded behavior theo policy.
10. Khôi phục dependency và xác nhận instance trở lại pool đúng cách.

### Những lỗi thường gặp

- Readiness endpoint luôn trả 200 dù database chưa kết nối.
- Liveness phụ thuộc database nên orchestrator restart mọi instance khi database outage, làm sự cố nặng hơn.
- Startup mất nhiều phút nhưng liveness bắt đầu quá sớm.
- Readiness chuyển true trước khi consumer group nhận partition.
- Load balancer tiếp tục gửi traffic trong lúc instance đang drain.
- Health check có timeout quá ngắn gây flapping.

### Tiêu chí

Ghi rõ expected transition và thời gian tối đa cho mỗi trạng thái. Nếu readiness flapping, cần xác định hysteresis, consecutive failures/successes và cooldown policy. Không sửa probe chỉ để làm dashboard xanh nếu service chưa thực sự đáp ứng yêu cầu.

## 6. Kiểm thử graceful shutdown

Graceful shutdown cho phép ứng dụng kết thúc có kiểm soát khi deploy, scale-in, maintenance hoặc nhận tín hiệu dừng. Mục tiêu là ngừng nhận việc mới, hoàn tất hoặc bàn giao công việc đang chạy, giải phóng tài nguyên và kết thúc trước deadline của runtime.

### Chuỗi shutdown tham khảo

1. Nhận shutdown signal hoặc lifecycle event.
2. Đánh dấu instance không còn readiness.
3. Ngừng nhận request mới từ load balancer/ingress.
4. Ngừng poll hoặc nhận message/job mới.
5. Drain request, transaction và job đang chạy.
6. Commit/ack công việc chỉ sau khi xử lý đạt điều kiện an toàn.
7. Đóng producer/consumer, database pool và outbound client.
8. Flush telemetry/log cần thiết.
9. Giải phóng lease, lock và tài nguyên.
10. Kết thúc process trước termination deadline.

Thứ tự cụ thể phụ thuộc framework và workload. Ví dụ worker có thể cần pause consumer trước khi đóng database pool; API server cần ngừng nhận request mới trước khi đợi in-flight request hoàn tất.

### Drain và timeout

Xác định:

- Thời gian chờ load balancer ngừng route.
- Thời gian tối đa cho request/job đang chạy.
- Số request/job tối đa có thể drain đồng thời.
- Deadline shutdown của orchestrator/service manager.
- Hành vi khi job không thể hoàn tất trước deadline.
- Cách đánh dấu job retryable hoặc checkpoint.
- Cách tránh commit/ack trước khi side effect hoàn tất.

Nếu shutdown timeout ngắn hơn thời gian xử lý tối đa của job, hệ thống có thể bị kill trước khi hoàn tất. Cần đồng bộ application timeout, load balancer drain timeout, orchestrator termination grace period và job deadline.

### Kiểm thử

- Gửi traffic liên tục rồi yêu cầu shutdown.
- Xác nhận instance ngừng nhận request mới.
- Theo dõi in-flight request có hoàn tất hoặc trả lỗi được định nghĩa.
- Xác nhận message/job không bị mất hoặc ack sớm.
- Kiểm tra connection và file descriptor được đóng.
- Xác nhận process kết thúc trong deadline.
- Kiểm tra log không có exception bất ngờ khi teardown.

## 7. Phân biệt graceful shutdown với crash/kill đột ngột

Production có thể gặp process crash, node failure, OOM kill, container eviction hoặc mất điện. Các trường hợp này không chạy đủ shutdown hook.

Cần kiểm thử cả hai nhóm:

- **Graceful termination:** ứng dụng nhận tín hiệu và có thời gian drain.
- **Abrupt termination:** process biến mất ngay hoặc không thể hoàn tất cleanup.

Với abrupt termination, hệ thống cần dựa vào durability, transaction boundary, lease expiry, idempotency và retry để phục hồi.

Ví dụ, worker lấy message rồi chết trước khi ack. Broker có thể redeliver message. Consumer phải chịu được duplicate delivery hoặc có cơ chế deduplication. Nếu ứng dụng ack trước khi ghi kết quả bền vững, message có thể bị mất.

### Những điểm cần kiểm tra

- In-flight request có timeout và client retry an toàn không?
- Database transaction được rollback khi connection/process chết không?
- Message chưa ack có được redeliver không?
- Lease/lock có hết hạn để worker khác tiếp quản không?
- Job checkpoint có thể resume mà không lặp side effect không?
- File tạm và partial output được dọn hoặc nhận diện không?
- Idempotency key có được giữ qua retry không?
- Recovery có tạo backlog hoặc retry storm không?

Không coi việc restart thành công là bằng chứng rằng crash recovery an toàn. Cần kiểm tra outcome dữ liệu và nghiệp vụ.

## 8. Kiểm thử restart và rolling replacement

Restart có thể được kích hoạt thủ công, bởi orchestrator, deployment, health controller, autoscaler hoặc crash recovery. Cần xác định chính xác cơ chế và phạm vi.

### Restart một instance

- Chọn instance thử nghiệm và xác minh environment/resource.
- Đảm bảo có capacity dự phòng nếu service cần availability.
- Ghi baseline về traffic, latency, error rate và saturation.
- Restart theo runbook.
- Xác nhận instance cũ rời khỏi pool.
- Xác nhận instance mới đạt readiness.
- Theo dõi traffic được phân phối lại.
- Xác minh không mất request hoặc tạo side effect trùng.
- So sánh SLI và business transaction trước/sau.

### Rolling restart

Với nhiều replica:

- Xác định minimum available replicas và rollout surge.
- Kiểm tra disruption budget hoặc cơ chế tương đương.
- Đảm bảo không restart đồng thời toàn bộ replica.
- Xác nhận mỗi replica mới đạt readiness trước khi tiếp tục.
- Theo dõi capacity và dependency connection count.
- Kiểm tra session affinity, consumer rebalance và leader election.
- Xác minh rollback khi replica mới không healthy.

### Restart loop

Nếu process liên tục crash/restart, kiểm tra:

- Exit code và termination reason.
- Startup log và dependency error.
- Liveness/readiness probe configuration.
- OOM, CPU throttling hoặc resource limit.
- Config/secret version và permission.
- Schema/API incompatibility.
- Crash loop backoff và alert.
- Sự khác biệt giữa node/region.

Không tăng restart frequency hoặc bỏ liveness check chỉ để che một lỗi startup. Cần giữ lại evidence đủ để xác định nguyên nhân.

## 9. Kiểm thử mất kết nối mạng và dependency

Mất kết nối có nhiều dạng. Một test chỉ tắt hoàn toàn endpoint không đại diện cho mọi failure mode.

| Failure mode | Hành vi có thể thấy | Rủi ro |
|---|---|---|
| Connection refused | TCP bị từ chối ngay | Retry nhanh gây tải |
| Connect timeout | Không nhận phản hồi khi thiết lập kết nối | Request kéo dài và thread/socket bị giữ |
| Read timeout | Kết nối đã mở nhưng response không đến | Kết quả nghiệp vụ có thể không xác định |
| Connection reset | Socket bị đóng bất ngờ | Request in-flight thất bại |
| Packet loss | Một phần packet bị mất | Latency, retransmission và timeout |
| High latency | Dependency phản hồi chậm | Thread pool/pool connection cạn |
| DNS failure/stale record | Không phân giải hoặc trỏ endpoint cũ | Reconnect không tới đúng đích |
| TLS/certificate failure | Handshake bị từ chối | Kết nối không thể thiết lập |
| Partial network partition | Một chiều hoặc một vùng không liên lạc được | Trạng thái hai phía không đồng nhất |
| Rate limiting | Provider trả 429 hoặc throttling | Retry amplification và backlog |
| Provider outage | Endpoint hoặc một vùng không sẵn sàng | Cần degraded mode/fallback |

### Nguyên tắc fault injection

- Dùng môi trường được phê duyệt và target rõ ràng.
- Chỉ inject vào dependency hoặc network path nằm trong scope.
- Xác định blast radius, thời gian và điều kiện dừng trước khi chạy.
- Có người giám sát và rollback injection.
- Không gây mất dữ liệu thật hoặc làm ảnh hưởng tenant khác.
- Bắt đầu với failure nhỏ, tăng phạm vi có kiểm soát.
- Ghi lại thời điểm inject và thời điểm phục hồi.
- Xác nhận hệ thống trở lại trạng thái bình thường sau khi kết thúc.

Không dùng lệnh chặn network diện rộng hoặc thay đổi firewall production trong bài kiểm thử thông thường. Dùng fault injection tool, proxy test, mock dependency hoặc môi trường staging theo quy trình được duyệt.

## 10. Thiết kế timeout, retry và reconnect

Khi connection bị mất, retry cần có giới hạn và hiểu semantics của thao tác.

### Timeout

Tách các timeout:

- DNS resolution timeout.
- TCP connect timeout.
- TLS handshake timeout.
- Request/read timeout.
- Database statement/transaction timeout.
- Connection acquisition timeout.
- Overall request deadline.
- Shutdown/drain timeout.

Timeout ở tầng thấp không nên vượt deadline của request ở tầng trên. Nếu mỗi dependency call có timeout riêng nhưng không chia sẻ deadline, một request có thể kéo dài quá lâu.

### Retry

Retry chỉ phù hợp với lỗi có thể phục hồi và thao tác an toàn khi thực hiện lại. Cần:

- Phân loại transient/permanent/unknown error.
- Giới hạn attempt và tổng thời gian.
- Exponential backoff với jitter.
- Tôn trọng Retry-After hoặc provider guidance.
- Không retry lỗi xác thực/cấu hình vô hạn.
- Dùng idempotency key hoặc deduplication khi có side effect.
- Tránh retry ở nhiều tầng cùng lúc.
- Có retry budget và circuit breaker khi dependency suy giảm.

### Reconnect

Khi reconnect:

- Loại bỏ connection đã biết là stale/broken.
- Dùng backoff có jitter để tránh herd effect.
- Giới hạn số kết nối mới đồng thời.
- Kiểm tra credential/certificate và DNS resolution.
- Recreate pool hoặc client theo cách an toàn.
- Theo dõi connection churn và handshake failure.
- Chỉ đưa traffic trở lại khi dependency và service readiness đạt.

Nếu network phục hồi sau outage, tất cả instance có thể reconnect cùng lúc. Connection pool warm-up, token refresh và backlog replay cần được giới hạn để tránh làm dependency quá tải lần thứ hai.

## 11. Xử lý request có kết quả không xác định

Một connection có thể mất sau khi server đã thực hiện side effect nhưng trước khi client nhận response. Client không biết giao dịch đã commit hay chưa.

Ví dụ, client gửi lệnh tạo đơn hàng; server commit database nhưng response bị mất. Nếu client retry như request mới, có thể tạo hai đơn hàng.

Cần xác định:

- Operation có idempotent không?
- Có idempotency key hoặc business reference ổn định không?
- Có thể query trạng thái theo transaction ID không?
- Có transaction boundary và durable record không?
- Retry có tạo side effect trùng không?
- Khi không xác định được kết quả, có quy trình reconciliation không?

### Mẫu xử lý

1. Gán request/operation ID ổn định trước khi gọi dependency.
2. Ghi trạng thái intent theo transaction model phù hợp.
3. Gửi request với idempotency key nếu provider hỗ trợ.
4. Khi timeout, không tự động tạo operation mới.
5. Query trạng thái hoặc chờ webhook/reconciliation.
6. Retry cùng key theo policy nếu kết quả vẫn chưa rõ.
7. Xác nhận final state trước khi trả kết quả cho người dùng.

Không giả định HTTP timeout nghĩa là server chưa xử lý request.

## 12. Kiểm thử database connection loss

Database là dependency critical của nhiều service. Connection loss có thể xảy ra do database failover, idle timeout, network partition, credential rotation, pool exhaustion hoặc server restart.

### Các tình huống cần thử

- Connection reset giữa query.
- Database restart trong khi có transaction.
- Primary failover sang node khác.
- DNS/endpoint thay đổi.
- Connection pool chứa socket stale.
- Pool hết connection do query lâu.
- Authentication credential bị rotate.
- Transaction timeout hoặc deadlock.
- Read replica lag hoặc không sẵn sàng.

### Hành vi mong đợi

- Ứng dụng không giữ connection lỗi vô thời hạn.
- Connection acquisition có timeout.
- Pool loại bỏ connection stale và tạo connection mới có giới hạn.
- Transaction thất bại được rollback hoặc trạng thái được xác định.
- Retry không lặp side effect ngoài ý muốn.
- Readiness/degraded mode phản ánh khả năng thực tế.
- Database failover không tạo reconnect storm.
- Sau phục hồi, query và business transaction thành công.

### Connection pool

Theo dõi active/idle/pending connection, acquisition wait, connection creation rate, validation failure và timeout. Không tăng pool size ngay khi thấy pool exhausted nếu database đã gần giới hạn. Cần xác định leak, query latency, concurrency và max connection budget trên toàn bộ application replicas.

## 13. Kiểm thử message broker và background worker

Worker có lifecycle và semantics khác API server. Khi dừng hoặc restart, cần kiểm soát poll, lease, acknowledgement, offset và in-flight message.

### Graceful stop của consumer

- Ngừng poll/nhận message mới.
- Hoàn tất hoặc checkpoint message đang xử lý.
- Commit offset/ack sau khi side effect đạt durability requirement.
- Rời consumer group hoặc giải phóng lease đúng cách.
- Đóng producer/consumer connection.
- Cho phép worker khác tiếp quản.
- Theo dõi rebalance và lag sau restart.

### Crash trong quá trình xử lý

Kiểm thử các điểm:

- Chết trước khi nhận message.
- Chết sau khi nhận nhưng trước side effect.
- Chết giữa side effect.
- Chết sau commit nhưng trước ack.
- Chết sau ack nhưng trước khi ghi log/metric.

Mỗi điểm có semantics khác nhau. Nếu có khả năng redelivery, consumer cần idempotency/deduplication. Nếu message đã ack trước khi kết quả bền vững, có thể mất công việc.

### Recovery

Sau reconnect/restart:

- Consumer group ổn định.
- Partition/lease được phân phối đúng.
- Lag và oldest message age giảm.
- Retry/DLQ không tăng bất thường.
- Message ordering và duplicate policy được giữ.
- Business transaction đại diện hoàn tất.
- Không có message bị bỏ qua hoặc xử lý hai lần gây side effect.

## 14. Kiểm thử cache, object storage và external API

Mỗi dependency có semantics riêng; cần chọn failure mode theo cách service sử dụng.

### Cache

- Cache timeout hoặc connection reset.
- Cache node failover.
- Stale data hoặc cache miss storm.
- Cold cache sau restart.
- Cache invalidation trong lúc reconnect.
- Fallback sang database có giới hạn để tránh overload.

### Object storage

- Upload bị ngắt giữa chừng.
- Multipart upload chưa hoàn tất.
- Download stream bị reset.
- Credential hoặc pre-signed URL hết hạn.
- Retry có tạo object trùng hoặc overwrite không mong muốn.
- Object metadata/checksum được xác minh sau retry.

### External API

- DNS/TLS failure.
- 429/rate limit.
- Provider timeout sau khi đã nhận request.
- Webhook delivery chậm, trùng hoặc sai thứ tự.
- Provider outage một region.
- Credential rotation trong lúc request đang chạy.

Không dùng cùng một retry policy cho mọi dependency. Xem idempotency, quota, deadline và business impact của từng integration.

## 15. Xác minh dữ liệu và công việc đang xử lý

Lifecycle test phải xác nhận dữ liệu không bị mất, trùng hoặc ở trạng thái nửa hoàn tất.

Các kiểm tra có thể gồm:

- Số request accepted so với completed/failed.
- Transaction ID và idempotency key.
- Message accepted, acknowledged, redelivered và DLQ count.
- Database row/state transition.
- Outbox/inbox hoặc event delivery record.
- Queue lag và oldest age.
- File/object checksum và metadata.
- Job checkpoint và lease ownership.
- Reconciliation giữa hệ thống nguồn và đích.
- Audit trail và timestamp.

### Invariant

Định nghĩa invariant nghiệp vụ trước khi thử. Ví dụ:

- Một payment reference không được capture hai lần.
- Một order chỉ có một transition từ pending sang confirmed.
- Một message không bị ack trước khi side effect bền vững.
- Tổng số bản ghi được xử lý khớp với accepted + explicitly rejected + still pending.
- File đã upload phải có checksum khớp.
- Một job chỉ có một owner hợp lệ tại một thời điểm, trừ cơ chế concurrency được thiết kế.

Không chỉ so sánh số lượng tổng; cần kiểm tra trạng thái và identity của từng operation quan trọng trong tập test.

## 16. Kiểm thử nhiều instance và orchestrator

Trong hệ thống phân tán, restart một instance có thể ảnh hưởng routing, membership, leader election, lock và distributed coordination.

Kiểm tra:

- Instance mới đăng ký service discovery đúng.
- Instance cũ bị loại khỏi routing khi shutdown.
- Readiness của từng replica được cập nhật đúng.
- Load balancer không gửi traffic đến instance đang drain.
- Pod disruption budget hoặc cơ chế tương đương giữ capacity tối thiểu.
- Rolling update không làm gián đoạn toàn bộ service.
- Leader election không tạo hai leader.
- Lease/lock hết hạn hoặc được chuyển giao.
- Consumer group rebalance không gây duplicate/lost processing.
- Autoscaler không tạo quá nhiều instance trong lúc dependency đang lỗi.
- Restart policy không tạo crash loop hoặc restart storm.

### Capacity khi restart

Khi một replica bị loại, các replica còn lại phải chịu thêm tải. Kiểm tra headroom CPU, memory, connection pool, thread pool, queue concurrency và quota dependency. Một service có đủ capacity khi chạy đủ replica có thể quá tải trong rolling restart nếu surge hoặc max unavailable cấu hình sai.

## 17. Kiểm thử network partition và DNS/TLS change

Mất kết nối không phải lúc nào cũng là endpoint down hoàn toàn. Network partition một chiều có thể khiến client nghĩ request timeout trong khi server đã xử lý.

### DNS

- Resolver không phản hồi.
- Record đổi nhưng client cache cũ.
- TTL quá dài hoặc quá ngắn.
- Split-horizon DNS trả kết quả khác nhau theo network.
- Endpoint chuyển region nhưng certificate/SAN không khớp.

### TLS/mTLS

- Certificate hết hạn.
- Chain thiếu intermediate.
- Trust store chưa cập nhật.
- Client certificate bị rotate nhưng server chưa trust.
- Clock skew làm certificate/token chưa valid hoặc đã expired.
- SNI/hostname mismatch.

### Network path

- Firewall/security group thay đổi.
- NAT/ephemeral port exhaustion.
- Proxy hoặc service mesh sidecar restart.
- MTU/fragmentation issue.
- Packet loss hoặc latency tăng.
- Egress route hoặc private endpoint không sẵn sàng.

Kết quả test cần ghi rõ failure ở DNS, TCP, TLS, application protocol hay business layer. Một thông báo “connection failed” chung chung không đủ để điều tra.

## 18. Thiết kế test matrix

Ma trận giúp bao phủ lifecycle theo loại service và dependency.

| Nhóm | Kịch bản | Kết quả mong đợi | Bằng chứng |
|---|---|---|---|
| Startup | Cold start khi mọi dependency healthy | Readiness đạt trong budget | Startup timeline, probe history |
| Startup | Critical dependency chưa sẵn sàng | Fail fast hoặc degraded theo policy | Init log, readiness state |
| Startup | Secret/certificate không hợp lệ | Không nhận traffic; alert đúng owner | Auth/TLS error, alert event |
| Readiness | Dependency mất sau startup | Readiness/degradation theo thiết kế | Probe, routing history |
| Shutdown | SIGTERM khi có request in-flight | Drain hoặc trả lỗi có kiểm soát | Request trace, shutdown log |
| Shutdown | Worker stop khi đang xử lý message | Ack/checkpoint đúng semantics | Broker event, job state |
| Crash | Kill process bất ngờ | Request/job phục hồi an toàn | Restart event, reconciliation |
| Restart | Restart một replica | Capacity và routing ổn định | Replica state, SLI |
| Rolling | Restart nhiều replica theo rollout | Minimum capacity được giữ | Deployment history |
| Network | Connect timeout | Timeout và retry có giới hạn | Client metrics, logs |
| Network | Read timeout sau side effect | Không tạo duplicate operation | Idempotency record |
| Network | Connection reset | Pool loại connection lỗi, reconnect | Pool metrics, trace |
| Network | DNS stale/failed | Recovery khi resolver trở lại | DNS lookup telemetry |
| TLS | Certificate/trust failure | Fail closed theo policy và cảnh báo | Handshake error, cert details |
| Dependency | Database failover | Reconnect, transaction correctness | DB events, query metrics |
| Dependency | Broker outage | Backpressure/buffer và recovery | Lag, retry, DLQ |
| Recovery | Network restored | Reconnect không gây storm | Connection rate, dependency load |
| Business | Synthetic transaction sau recovery | Hành trình nghiệp vụ thành công | Transaction ID/result |
| Data | Replay/retry sau crash | Invariant dữ liệu được giữ | Reconciliation report |

### Chọn độ sâu

Không phải mọi service đều cần mọi test. API stateless có thể tập trung request drain và dependency reconnect; worker cần kiểm tra ack/lease/idempotency; database-backed service cần transaction recovery; hệ thống stateful cần kiểm tra volume và recovery. Ghi rõ các nhánh chưa thử.

## 19. Trình tự thực hiện một bài E2E có kiểm soát

Một quy trình tổng quát:

1. Xác định service, version, environment, dependency và owner.
2. Đọc runbook lifecycle và xác định thao tác có side effect.
3. Chọn scenario, expected outcome, pass/fail và stop condition.
4. Xác nhận dữ liệu synthetic, target thử và blast radius.
5. Kiểm tra capacity, rollback và người giám sát.
6. Thu thập baseline SLI, health, queue, connection và business state.
7. Thực hiện startup/shutdown/restart/connection injection theo thứ tự.
8. Ghi timestamp, action, output và state transition.
9. Xác minh service readiness và business transaction.
10. Đối soát request/job/message và dữ liệu.
11. Khôi phục môi trường, gỡ fault injection và kiểm tra resource.
12. Theo dõi trong monitoring window.
13. Ghi gap, owner, deadline và evidence.
14. Retest sau khi sửa các gap quan trọng.
15. Đưa kết quả và giới hạn vào ORR.

### Điều kiện dừng

Dừng ngay khi:

- Test target không đúng environment hoặc resource scope.
- Có dấu hiệu ảnh hưởng production hoặc tenant ngoài phạm vi.
- Dữ liệu thật có nguy cơ mất hoặc bị thay đổi ngoài kế hoạch.
- Blast radius vượt giới hạn đã phê duyệt.
- Không có người giám sát hoặc rollback mechanism.
- Fault injection không thể được dừng đúng cách.
- Error rate, latency, saturation hoặc backlog vượt stop threshold.
- Không thể xác định trạng thái giao dịch đang chạy.
- Credential hoặc certificate bị lộ trong evidence.
- Dependency có dấu hiệu bị quá tải do test.

Sau khi dừng, ghi trạng thái và chuyển sang recovery procedure; không tiếp tục inject để “hoàn thành bài”.

## 20. Metrics, logs và traces cần quan sát

Telemetry cần giúp phân biệt startup chậm, shutdown không hoàn tất, reconnect lỗi và dependency quá tải.

### Process/lifecycle metrics

- Process start count và restart count.
- Startup duration và time-to-ready.
- Readiness/liveness transition.
- Shutdown duration và timeout count.
- Graceful termination success/failure.
- Crash/OOM/exit reason.
- Replica available/unavailable.

### Request/job metrics

- Request rate, error rate và latency percentile.
- In-flight request và request rejected during drain.
- Job duration, active job, checkpoint và retry.
- Consumer lag, oldest message age, redelivery và DLQ.
- Duplicate/idempotency conflict count.
- Accepted/completed/failed/pending operation count.

### Connection/dependency metrics

- Connect attempts, failures và duration.
- DNS lookup duration/failure.
- TLS handshake failure.
- Active/idle/pending pool connection.
- Connection creation/close rate.
- Timeout, reset, refused và retry count.
- Circuit breaker state.
- Dependency latency, quota response và saturation.
- Reconnect burst và recovery duration.

### Logging/tracing

Log lifecycle event với service, instance, version, environment, reason và correlation ID. Trace cần liên kết request trước/sau reconnect nếu có thể. Không log credential, raw token, private key hoặc payload nhạy cảm. Dùng structured field và redaction.

### Alert cần có

- Startup vượt budget hoặc crash loop.
- Readiness flapping.
- Shutdown timeout hoặc forced kill.
- Restart rate tăng bất thường.
- Connection pool exhaustion.
- Dependency timeout/reset tăng.
- Reconnect rate hoặc retry budget vượt ngưỡng.
- Queue lag/oldest age tăng sau restart.
- Synthetic transaction thất bại sau recovery.
- Data reconciliation mismatch.

Alert nên gắn runbook và owner. Không page cho từng connection reset đơn lẻ nếu đó là noise đã được xử lý; cảnh báo dựa trên mức độ và xu hướng ảnh hưởng.

## 21. Xác định tiêu chí pass/fail

Tiêu chí phải được xác định trước khi chạy và gắn với service tier/SLO.

### Startup

- Process khởi động trong budget.
- Critical config/secret/dependency được kiểm tra.
- Readiness không bật sớm.
- Synthetic transaction thành công sau readiness.
- Không có crash loop hoặc retry storm.

### Shutdown

- Ngừng nhận traffic/job mới đúng thời điểm.
- In-flight operation được hoàn tất, checkpoint hoặc trả lỗi an toàn.
- Không ack/commit trước durability requirement.
- Process kết thúc trong deadline.
- Tài nguyên được đóng hoặc giải phóng.

### Restart

- Capacity tối thiểu được giữ theo thiết kế.
- Instance mới đạt readiness trước khi nhận traffic.
- Không mất hoặc xử lý trùng operation ngoài semantics cho phép.
- Consumer/lease/leader state ổn định.
- SLI phục hồi trong thời gian mục tiêu.

### Connection loss/recovery

- Failure được phát hiện trong thời gian phù hợp.
- Timeout, retry và backoff có giới hạn.
- Unknown outcome được xử lý bằng idempotency/reconciliation.
- Reconnect không tạo quá tải.
- Service trở lại healthy và business transaction thành công.
- Không còn connection/queue backlog bất thường.

### Trạng thái kết luận

- **PASS:** tất cả mục tiêu trọng yếu đạt và có bằng chứng.
- **PASS WITH ACTIONS:** còn gap nhỏ, có owner và deadline, không ảnh hưởng safety hoặc critical capability.
- **FAIL:** có mất dữ liệu, duplicate side effect ngoài thiết kế, thao tác không an toàn hoặc không phục hồi trong tiêu chí.
- **BLOCKED/NOT VERIFIED:** môi trường, dependency hoặc công cụ test không đủ để kết luận.

Không chuyển BLOCKED thành PASS. Cũng không hạ tiêu chí sau khi thấy kết quả thất bại mà không có quyết định thay đổi được phê duyệt.

## 22. Ví dụ: API service restart trong lúc database mất kết nối

Một Order API chạy ba replica. Database có đợt failover, một replica đang xử lý request tạo đơn và hai replica còn lại tiếp tục nhận traffic. Kịch bản kiểm tra connection reset và restart một instance trong cùng cửa sổ test.

### Trạng thái ban đầu

- Ba replica Ready.
- Database healthy.
- Synthetic order transaction thành công.
- Request rate, latency, error rate và pool usage trong baseline.
- Test data có idempotency key và transaction reference riêng.

### Diễn biến

1. Fault injector làm connection từ một replica đến database bị reset.
2. Request đang xử lý nhận lỗi timeout; client không biết transaction đã commit hay chưa.
3. Ứng dụng ghi nhận operation ID và query trạng thái trước khi quyết định retry.
4. Readiness của replica chuyển theo policy; load balancer ngừng route request mới nếu instance không thể phục vụ.
5. Operator restart replica theo runbook.
6. Replica mới khởi động, kiểm tra config/secret, tạo pool mới và chỉ chuyển Ready khi database connection hợp lệ.
7. Synthetic request được gửi lại cùng idempotency key.
8. Nhóm kiểm tra chỉ có một order record và trạng thái payment/order nhất quán.
9. Theo dõi connection creation rate, DB load, latency và error rate.
10. Fault injection được gỡ và cả ba replica trở lại Ready.

### Tiêu chí đánh giá

- Không tạo order duplicate.
- Không mất transaction đã commit.
- Request không treo vô hạn.
- Pool loại bỏ connection lỗi.
- Restart không làm tất cả replica cùng mất readiness.
- Database không bị reconnect storm.
- Synthetic order flow thành công.
- Timeline, operation ID và metric được lưu làm evidence.

Nếu ứng dụng chỉ restart thành công nhưng tạo hai order cho một idempotency key, bài kiểm thử vẫn FAIL về business correctness.

## 23. Ví dụ: worker dừng và restart khi đang xử lý message

Một worker consumer nhận message cập nhật trạng thái shipment. Khi rollout, orchestrator gửi shutdown signal trong lúc worker đang xử lý message.

### Hành vi cần kiểm tra

1. Worker ngừng poll message mới.
2. Message hiện tại được xử lý đến transaction boundary.
3. Side effect được commit hoặc checkpoint.
4. Ack/offset được commit sau khi trạng thái bền vững.
5. Worker đóng connection và kết thúc trong termination deadline.
6. Worker mới tham gia consumer group.
7. Nếu message chưa ack, broker redeliver theo semantics.
8. Consumer idempotency/deduplication ngăn duplicate side effect.
9. Lag và oldest message age giảm sau restart.
10. Một shipment test có trạng thái cuối đúng và chỉ một transition hợp lệ.

### Các nhánh bổ sung

- Process bị kill trước commit.
- Process bị kill sau commit nhưng trước ack.
- Consumer mất broker connection trong khi poll.
- Rebalance xảy ra cùng lúc với shutdown.
- Worker mới khởi động nhưng database chưa sẵn sàng.

Mỗi nhánh cần có expected outcome riêng. Không gộp mọi trường hợp vào kết luận “message được retry”.

## 24. Quản lý rủi ro và an toàn của bài kiểm thử

Lifecycle test có thể làm service mất traffic, restart worker, reset connection hoặc tạo retry. Vì vậy cần có risk review phù hợp.

Trước khi thử:

- Chọn môi trường và resource scope.
- Xác nhận có dữ liệu thử và không ảnh hưởng khách hàng thật.
- Ghi blast radius và dependency liên quan.
- Có approval theo change policy.
- Đặt stop threshold và monitoring.
- Có người giám sát và người điều phối.
- Chuẩn bị rollback hoặc cách gỡ fault injection.
- Thông báo các nhóm liên quan và tránh maintenance conflict.
- Xác nhận không có incident production đang diễn ra có thể bị ảnh hưởng.
- Xác định nơi lưu evidence đã redaction.

Với bài kiểm tra production có kiểm soát, cần quy trình riêng, giới hạn phạm vi, canary và người có thẩm quyền. Không tự suy ra rằng một thao tác an toàn trong staging cũng được phép thực hiện trên production.

## 25. Phân tích gap và corrective action

Khi test không đạt, phân loại nguyên nhân trước khi giao việc.

| Nhóm gap | Ví dụ | Hướng khắc phục |
|---|---|---|
| Application lifecycle | Không có drain hoặc shutdown hook sai thứ tự | Sửa lifecycle handling và kiểm thử lại |
| Probe/routing | Readiness bật sớm hoặc load balancer route khi drain | Điều chỉnh probe, propagation và routing |
| Dependency | Timeout/reconnect không phù hợp | Sửa client policy, pool và fallback |
| Data correctness | Retry tạo duplicate hoặc mất operation | Idempotency, transaction boundary, reconciliation |
| Orchestration | Rolling restart làm mất capacity | Surge/unavailable policy, disruption budget |
| Configuration/secret | Process mới dùng secret/certificate cũ | Sửa reload, version reference và rollout |
| Observability | Không thấy restart, connection reset hoặc drain timeout | Bổ sung metric/log/trace/alert |
| Runbook/process | Operator không biết điều kiện dừng hoặc recovery | Cập nhật runbook và exercise |
| Capacity | Cold start hoặc reconnect gây quá tải | Giới hạn concurrency, warm-up và headroom |
| Test environment | Mô phỏng không đại diện hoặc inject sai scope | Sửa exercise design và ghi lại giới hạn |

Mỗi corrective action cần:

- Gap ID và scenario.
- Expected/actual cùng evidence.
- Severity và ảnh hưởng readiness.
- Root cause và contributing factors.
- Action cụ thể.
- Một accountable owner.
- Due date và dependency.
- Acceptance criteria.
- Retest plan và người xác minh.
- Trạng thái: open, in progress, blocked, ready for retest, verified hoặc accepted risk.

Không đóng action chỉ vì code đã merge hoặc cấu hình đã deploy. Cần retest outcome bị lỗi và kiểm tra regression liên quan.

## 26. Runbook vận hành cho startup, shutdown, restart và connection loss

Runbook cần mô tả rõ khi nào áp dụng, quyền cần có, target, bước thao tác, kết quả mong đợi và điều kiện dừng.

### Startup failure

- Xác định instance, version, environment và exit reason.
- Kiểm tra startup log, config, secret, certificate và dependency.
- Phân biệt fail fast với dependency tạm thời không sẵn sàng.
- Kiểm tra restart loop, resource pressure và probe.
- Không tăng retry hoặc restart liên tục nếu dependency đang quá tải.
- Escalate đến owner phù hợp và ghi evidence.

### Shutdown không hoàn tất

- Xác định process đang drain hay bị treo.
- Kiểm tra in-flight request/job, thread, connection và deadline.
- Xác định có thể chờ thêm theo policy hay phải dừng.
- Không force kill khi chưa đánh giá nguy cơ mất dữ liệu, trừ điều kiện emergency được phê duyệt.
- Ghi trạng thái job/message và thực hiện reconciliation nếu cần.

### Restart không phục hồi

- Kiểm tra readiness và routing.
- Kiểm tra version/config/secret mới.
- So sánh dependency connection và pool.
- Kiểm tra crash loop, OOM và startup timeout.
- Dùng rollback hoặc restore theo release procedure nếu bản mới gây lỗi.
- Xác minh business flow sau khi phục hồi.

### Connection loss

- Xác định tầng lỗi: DNS, TCP, TLS, protocol hay dependency application.
- Kiểm tra timeout, reset, pool exhaustion và retry budget.
- Kiểm tra provider status và network path.
- Áp dụng degraded mode/fallback theo runbook.
- Tránh reconnect storm và retry amplification.
- Khi kết nối trở lại, đối soát operation có kết quả không xác định.
- Xác minh SLI và business transaction trước khi đóng incident.

## 27. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác nhận dịch vụ có thể khởi động, dừng, restart và phục hồi kết nối trong điều kiện đại diện.

| Nhóm bằng chứng | Nội dung | Câu hỏi review |
|---|---|---|
| Lifecycle design | Startup sequence, readiness/liveness, shutdown order và timeout | Các trạng thái và điều kiện chuyển có rõ không? |
| Startup test | Cold/warm start, init failure và time-to-ready | Instance chỉ nhận traffic khi đã sẵn sàng không? |
| Shutdown test | Drain, in-flight request/job, ack/commit và termination deadline | Có kết thúc an toàn mà không mất việc không? |
| Restart test | Single instance, rolling restart, crash recovery và capacity | Restart có giữ availability và state correctness không? |
| Network/dependency test | Timeout, reset, DNS, TLS, partition và provider outage | Service có phát hiện và xử lý đúng các dạng mất kết nối không? |
| Recovery behavior | Retry, backoff, reconnect, circuit breaker và fallback | Phục hồi có giới hạn và tránh overload không? |
| Data integrity | Idempotency, transaction, queue, checkpoint và reconciliation | Có mất hoặc tạo duplicate side effect không? |
| Observability | Lifecycle metrics, connection telemetry, logs, traces và alerts | Operator có nhận ra trạng thái và nguyên nhân không? |
| Runbook | Startup/shutdown/restart/connection-loss procedure và stop condition | Người trực có thể thao tác và escalation an toàn không? |
| Capacity | Headroom, pool, thread, queue và reconnect burst | Hệ thống chịu được lifecycle transition không? |
| Exercise record | Scenario, timestamp, environment, owner và actual outcome | Kết quả có thể tái dựng và kiểm tra không? |
| Corrective actions | Gap, severity, owner, deadline, acceptance và retest | Các gap quan trọng đã được khắc phục và xác minh chưa? |
| Residual risk | Mục chưa thử, environment difference và approved exception | Quyết định readiness có phản ánh giới hạn bằng chứng không? |

Bằng chứng có thể gồm test plan, deployment/termination event, probe history, dashboard, trace, broker/database audit, reconciliation report, runbook, change record và retest report. Không đưa secret, private key hoặc dữ liệu khách hàng thật vào ORR pack.

### Câu hỏi review trước go-live

- Startup sequence có nêu dependency bắt buộc, timeout và fail-fast/degraded policy không?
- Liveness, startup và readiness probe có mục đích riêng và được thử không?
- Traffic có bị chặn đến khi instance thực sự ready không?
- Shutdown có ngừng nhận request/job mới trước khi drain không?
- Application timeout và orchestrator termination deadline có tương thích không?
- In-flight request/job có semantics hoàn tất, checkpoint, retry và ack rõ không?
- Crash/kill đột ngột có được thử ngoài graceful shutdown không?
- Restart đơn lẻ và rolling restart có giữ capacity tối thiểu không?
- Connection loss có thử connect timeout, read timeout, reset, DNS và TLS failure không?
- Retry/reconnect có bounded attempt, backoff, jitter, deadline và budget không?
- Request có kết quả không xác định có idempotency hoặc reconciliation không?
- Database/broker/worker recovery có kiểm tra data integrity và duplicate side effect không?
- Connection pool và reconnect có tránh tạo tải đột biến khi dependency phục hồi không?
- Telemetry và alert có chỉ ra startup, shutdown, restart và connection recovery không?
- Runbook có owner, quyền, stop condition, escalation và post-check không?
- Test evidence có ghi rõ môi trường, phiên bản, giới hạn và kết quả chưa xác minh không?
- Gap Critical/High có owner, deadline, acceptance criteria và retest không?

## 28. Những sai lầm thường gặp

- **Chỉ kiểm tra process alive:** bỏ sót readiness và business flow chưa hoạt động.
- **Gộp liveness với dependency health:** database outage có thể làm orchestrator restart toàn bộ instance.
- **Readiness bật quá sớm:** traffic đi đến instance chưa khởi tạo xong.
- **Shutdown chỉ gửi signal rồi chờ:** không xác minh request/job đã drain và dữ liệu đã bền vững.
- **Ack message trước khi commit:** crash có thể làm mất công việc.
- **Chỉ thử graceful shutdown:** bỏ qua crash, OOM và abrupt termination.
- **Restart mọi replica cùng lúc:** gây mất capacity và outage.
- **Retry vô hạn khi dependency down:** làm tăng tải và kéo dài sự cố.
- **Reconnect đồng loạt sau network recovery:** tạo connection storm.
- **Coi timeout nghĩa là request chưa được xử lý:** retry có thể tạo duplicate transaction.
- **Chỉ test endpoint down hoàn toàn:** bỏ qua latency, packet loss, DNS stale và TLS failure.
- **Tăng connection pool để xử lý pool exhaustion:** có thể làm database quá tải hơn.
- **Chỉ kiểm tra HTTP 200:** không chứng minh business transaction đúng.
- **Không kiểm tra worker chạy theo lịch ít thường xuyên:** credential hoặc connection cũ có thể bị bỏ sót.
- **Không đối soát dữ liệu sau restart:** mất hoặc trùng công việc không được phát hiện.
- **Đóng test khi dashboard xanh:** chưa xác nhận recovery và invariant nghiệp vụ.
- **Không ghi giới hạn môi trường:** kết luận bị áp dụng rộng hơn điều đã thử.

## 29. Checklist kiểm thử vòng đời trước go-live

1. Đã xác định service, version, environment, dependency và owner của bài kiểm thử chưa?
2. Startup có kiểm tra config, secret, certificate, schema và dependency bắt buộc không?
3. Liveness, startup probe và readiness có được phân biệt và kiểm chứng không?
4. Instance có bị chặn traffic cho đến khi đạt readiness không?
5. Cold start, warm restart và dependency-not-ready có scenario riêng không?
6. Shutdown có ngừng nhận việc mới, drain request/job và kết thúc trong deadline không?
7. Timeout của request, job, load balancer và orchestrator có tương thích không?
8. Graceful shutdown và abrupt termination có được thử không?
9. Restart đơn lẻ, rolling restart và crash loop có được kiểm tra không?
10. Database, broker, cache và external API connection loss có được thử theo failure mode phù hợp không?
11. DNS, TLS/mTLS, timeout, reset, latency và partial network failure có được bao phủ không?
12. Retry/reconnect có bounded attempts, exponential backoff, jitter và retry budget không?
13. In-flight operation có idempotency, checkpoint, ack/commit và reconciliation phù hợp không?
14. Queue, transaction và business invariant có được xác minh sau recovery không?
15. Reconnect và backlog drain có giới hạn concurrency để tránh dependency overload không?
16. Metrics, logs, traces và alerts có thể chỉ ra lifecycle transition và recovery failure không?
17. Runbook có quyền, owner, pre-check, stop condition, escalation và post-check không?
18. Test có môi trường, dữ liệu, blast radius, approval và rollback an toàn không?
19. Kết quả có expected/actual, timestamp, evidence và giới hạn chưa xác minh không?
20. Corrective action có owner, deadline, acceptance criteria và retest evidence không?
21. ORR decision có phản ánh gap còn mở và mức độ đã thực sự được kiểm chứng không?

Kiểm thử khởi động, dừng, khởi động lại và mất kết nối giúp chứng minh dịch vụ hoạt động an toàn trong những thời điểm chuyển trạng thái dễ phát sinh lỗi. Khi readiness được kiểm tra riêng với liveness, shutdown drain giữ đúng transaction boundary, restart không làm mất hoặc nhân đôi công việc, reconnect có giới hạn và business flow được xác minh sau phục hồi, tổ chức có bằng chứng thực tế để quyết định dịch vụ đã sẵn sàng vận hành production.

