# Xử lý backlog tăng sau khi thay consumer hoặc tác vụ nền

**Chương: Sự cố và chẩn đoán**

Bài học thuộc dịch vụ DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY. Khi triển khai Recreate, Rolling Update, Blue-Green hoặc Canary trên Kubernetes/cloud, thay đổi consumer hoặc background worker có thể làm tốc độ xử lý giảm trong khi producer vẫn tiếp tục gửi message/job. Kết quả là queue backlog tăng, thời gian chờ dài hơn, dữ liệu đến trễ và các luồng nghiệp vụ phụ thuộc bị ảnh hưởng.

Backlog tăng sau release không nhất thiết có nghĩa queue thiếu tài nguyên. Nguyên nhân có thể nằm ở consumer version mới, group rebalance, số partition, giới hạn concurrency, database connection, API rate limit, retry loop, poison message, scheduler chạy trùng hoặc producer tăng tải. Tăng số worker ngay có thể làm database quá tải, tăng duplicate side effect hoặc khiến retry storm nghiêm trọng hơn.

Mục tiêu của bài là chẩn đoán bằng số liệu: so sánh message arrival rate với successful processing rate, đo backlog age, phân biệt producer spike và consumer regression, khoanh vùng theo version/partition/dependency, rồi chọn cách containment và recovery an toàn. Trong quá trình xử lý, phải bảo vệ message, checkpoint, thứ tự xử lý và tính idempotent của side effect.

## 1. Nhận diện sự cố backlog và ảnh hưởng nghiệp vụ

Backlog là lượng message/job đang chờ được xử lý hoặc chưa được xác nhận hoàn tất. Với một số hệ thống, chỉ số backlog là queue depth; với Kafka thường dùng consumer lag; với worker scheduler có thể là số job pending, overdue hoặc chưa claim.

Dấu hiệu thường gặp:

- Queue depth hoặc consumer lag tăng liên tục.
- Age of oldest message/job tăng.
- Throughput xử lý thành công giảm sau deployment.
- Worker vẫn Running nhưng số job completed thấp.
- Retry count, visibility timeout hoặc unacked message tăng.
- Database connection, lock wait hoặc downstream latency tăng.
- SLA nghiệp vụ bị trễ: email chưa gửi, order chưa cập nhật, inventory chưa đồng bộ.
- Queue partition bị lệch tải: một số partition lag lớn hơn nhiều partition khác.
- Autoscaler tăng worker nhưng backlog vẫn tăng hoặc dependency bắt đầu quá tải.

Đừng đánh giá chỉ bằng tổng số message. Một queue có 100.000 message mới trong vài giây có thể ít rủi ro hơn queue chỉ có 500 message nhưng message cũ nhất đã chờ 6 giờ và là job thanh toán/đối soát. Cần gắn backlog với tuổi message, loại nghiệp vụ và SLA.

## 2. Mô hình arrival rate và service rate

Đặt:

- `λ`: tốc độ message/job mới đến, tính bằng message/giây.
- `μ_worker`: tốc độ xử lý thành công của một worker trong điều kiện đạt SLO.
- `N`: số worker đang thực sự nhận và xử lý công việc.
- `μ_total`: tổng service rate của nhóm consumer.
- `B`: backlog hiện tại.

Mô hình đơn giản:

~~~text
μ_total ≈ N × μ_worker
ΔB/Δt ≈ λ - μ_total
~~~

Backlog chỉ giảm bền vững khi:

~~~text
μ_total > λ
~~~

Nếu `μ_total = λ`, queue không có năng lực dọn backlog cũ. Nếu `μ_total < λ`, backlog tiếp tục tăng dù worker vẫn đang xử lý message.

Khi tải và năng lực ổn định, thời gian ước tính để dọn backlog:

~~~text
T_drain ≈ B / (μ_total - λ)
~~~

Công thức chỉ là ước lượng khi arrival rate, service rate và workload mix gần ổn định. Nó không tính burst, retry, poison message, partition skew, downstream throttling hoặc thời gian warm-up. Nếu producer có thể tạm giảm tải, `λ` thay đổi; nếu tăng worker làm DB chậm hơn, `μ_total` không tăng tuyến tính.

Ví dụ: backlog 72.000 job, arrival rate 80 job/s, nhóm worker xử lý thành công 140 job/s. Net drain rate là 60 job/s, thời gian dọn gần 1.200 giây, tức 20 phút. Nếu arrival rate tăng lên 130 job/s, thời gian dọn gần 72.000/10 = 7.200 giây, tức 2 giờ. Nếu arrival rate bằng hoặc cao hơn 140 job/s, backlog không tự giảm.

## 3. Phân biệt queue depth, lag và message age

Các hệ thống queue không dùng cùng một định nghĩa:

| Hệ thống | Chỉ số thường dùng | Ý nghĩa và giới hạn |
|---|---|---|
| Kafka | Consumer lag theo partition/group | Chênh lệch offset cuối và committed offset; không trực tiếp là số giây chờ |
| RabbitMQ | Ready, Unacked, consumer count, publish/deliver/ack rate | Ready đang chờ; Unacked đã giao nhưng chưa ack |
| Amazon SQS | ApproximateNumberOfMessagesVisible, NotVisible, ApproximateAgeOfOldestMessage | Visible đang chờ, NotVisible đang in-flight; metric có độ trễ/ước lượng |
| Kubernetes Job/controller | Pending/active/failed job, completion time | Phụ thuộc cách controller và application tạo job |
| Custom worker queue | Pending count, oldest created_at, lease/claim state | Phụ thuộc instrumentation của ứng dụng |

Kafka lag là chênh lệch offset, không phải số giây chờ; cùng một số lag có thể tương ứng với thời gian chờ rất khác tùy throughput của partition. Với partition có traffic thưa, oldest message age đặc biệt quan trọng. Queue depth cũng có thể giảm khi message được chuyển sang in-flight nhưng chưa được xử lý thành công. Vì vậy, luôn theo dõi ít nhất:

- Pending/visible backlog.
- In-flight/unacked/processing.
- Successful completion/ack rate.
- Age of oldest message/job.
- Retry và DLQ count.
- Arrival rate và processing rate.
- Lag theo partition hoặc shard.
- End-to-end business completion latency.

Một dashboard chỉ có queue depth có thể cho thấy backlog giảm trong khi unacked message và failed job tăng. Hãy đối chiếu với completion rate và business outcome.

## 4. Xác định phạm vi và mức độ ảnh hưởng

Trước khi thay đổi worker count, xác định:

- Queue/topic nào bị ảnh hưởng.
- Một service hay nhiều consumer group cùng bị ảnh hưởng.
- Toàn bộ partition/shard hay chỉ một vài partition.
- Chỉ Candidate hay cả Stable.
- Chỉ message mới hay cả backlog cũ.
- Một loại job/payload hay tất cả loại.
- Có mất message, duplicate, sai thứ tự hoặc side effect sai không.
- Nghiệp vụ nào vượt SLA và dữ liệu nào cần ưu tiên.

Phân loại mức độ:

| Mức | Tín hiệu | Hành động ban đầu |
|---|---|---|
| Sev 1 | Job quan trọng bị mất/sai side effect, payment/order bị ảnh hưởng diện rộng | Incident command, dừng exposure gây lỗi, bảo toàn evidence |
| Sev 2 | Oldest age vượt SLA quan trọng, backlog tăng nhanh, downstream bị ảnh hưởng | Freeze rollout, khoanh vùng version/dependency, containment |
| Sev 3 | Backlog tăng nhưng age/SLA còn trong giới hạn | Theo dõi rate, kiểm tra capacity và rollout |
| Unknown | Metrics stale, completion không đo được hoặc queue state không rõ | Không scale/delete/replay mù; khôi phục telemetry và xác minh |

Không dùng queue count làm severity duy nhất. Ưu tiên business impact và age của message quan trọng.

## 5. Thu thập baseline và dựng timeline deployment

So sánh ít nhất một cửa sổ trước release với thời điểm sau release có cùng đặc tính tải. Ghi:

- Deployment start/end và từng rollout wave.
- Image digest, release ID và config revision của Stable/Candidate.
- Consumer group ID, partition assignment và consumer count.
- Arrival rate, completion rate, retry rate và backlog age.
- CPU, memory, GC, restart, throttling và network.
- Database latency, pool usage, lock wait và error.
- Downstream API latency/rate-limit.
- Scheduler, queue configuration và concurrency change.

Timeline giúp kiểm tra backlog bắt đầu tăng đúng lúc Candidate nhận traffic/job hay đã tăng trước release. Nếu producer rate tăng cùng lúc, không quy toàn bộ nguyên nhân cho consumer version mới.

Không chỉ so sánh thời gian deploy và backlog chart; kiểm tra sự kiện config, autoscaling, broker maintenance, database failover, network incident và scheduled batch trùng thời điểm.

## 6. Phân biệt producer spike và consumer regression

Backlog tăng khi arrival rate vượt service rate. Cần đo hai phía độc lập.

| Quan sát | Khả năng | Cách kiểm tra |
|---|---|---|
| Arrival rate tăng, completion rate giữ nguyên | Producer spike/campaign/retry upstream | Producer metrics, scheduler, upstream event |
| Arrival ổn định, completion giảm sau Candidate | Consumer regression | So sánh throughput/worker theo image |
| Arrival tăng và completion giảm | Hai nguyên nhân cùng lúc | Tách producer và consumer timeline |
| Pending giảm nhưng in-flight tăng | Consumer nhận nhiều nhưng xử lý/ack chậm | Processing duration, unacked, visibility timeout |
| Retry tăng mạnh, success không tăng | Poison message hoặc lỗi dependency | Retry reason, payload class, error distribution |
| Một partition lag lớn | Hot key/partition skew hoặc consumer assignment | Lag/throughput theo partition và key |
| Worker CPU thấp nhưng throughput thấp | I/O wait, lock, pool starvation, throttling | Dependency latency, thread pool, socket, DB |
| Worker CPU cao, latency cao | CPU-bound, serialization hoặc loop | CPU profile, GC, hot path, payload size |

Nếu producer đang phát message lỗi hoặc retry từ upstream, chỉ tăng consumer có thể làm lỗi lan nhanh hơn. Trước khi scale, xác định worker đang xử lý thành công hay chỉ nhận/đọc rồi retry.

## 7. Kiểm tra thay đổi consumer giữa Stable và Candidate

Một release consumer có thể thay đổi:

- Batch size và poll interval.
- Concurrency, thread pool hoặc async task limit.
- Prefetch, max in-flight hoặc visibility timeout.
- Deserialization và schema validation.
- Database query, transaction size hoặc connection pool.
- Ack/commit timing.
- Retry policy, backoff và DLQ routing.
- Lock/lease duration.
- Idempotency key hoặc deduplication logic.
- Consumer group ID hoặc subscription.
- Timeout và max processing duration.

So sánh config thực tế được nạp trong Pod với config dự kiến. Environment variable hoặc ConfigMap có thể đã thay đổi mà Pod template/release record không phản ánh đầy đủ. Kiểm tra config hash/version, không log secret.

Nếu Candidate nhận ít message nhưng throughput trên mỗi worker giảm mạnh, benchmark bằng cùng payload mix và dependency. Nếu Candidate xử lý nhiều message hơn nhưng backlog không giảm, kiểm tra retry, duplicate hoặc metric đang đo delivery thay vì successful completion.

## 8. Kiểm tra consumer group rebalance và partition assignment

Với Kafka, consumer trong cùng group chia nhau partition. Khi thay version, scale Pod hoặc restart liên tục, group có thể rebalance. Trong thời gian rebalance, một số consumer tạm ngừng xử lý; rebalance lặp lại sẽ làm throughput suy giảm.

Dấu hiệu:

- Rebalance count tăng.
- Partition assignment thay đổi liên tục.
- Consumer join/leave thường xuyên.
- Heartbeat/session timeout.
- Processing vượt max poll interval.
- Một consumer giữ partition quá lâu hoặc chết khi xử lý batch.
- Một số partition không có consumer active.

Kiểm tra:

- Consumer group ID có bị đổi giữa Stable và Candidate không.
- Rolling Update có làm nhiều consumer rời group cùng lúc không.
- Candidate và Stable có dùng cùng group ID như thiết kế không.
- Processing time có vượt timeout/poll interval không.
- Shutdown hook có commit offset và leave group đúng cách không.
- Partition count có đủ để sử dụng số consumer mong muốn không.

Nếu Stable và Candidate dùng **cùng group ID**, chúng chia sẻ partition assignment; mỗi partition được giao cho một consumer trong group tại một thời điểm. Nếu dùng **group ID khác**, mỗi group có offset riêng và có thể đọc cùng một tập message (tùy offset/reset policy), làm tăng tải và có thể tạo side effect trùng nếu Candidate ghi ra hệ thống thật. Không đổi group ID để “thử song song” trên production mà chưa thiết kế isolation.

Ví dụ xem lag và assignment:

~~~bash
kafka-consumer-groups.sh   --bootstrap-server kafka.example:9092   --describe   --group billing-worker
~~~

Lệnh là ví dụ Kafka CLI; tên binary, authentication và quyền truy cập phụ thuộc môi trường. Không đưa credential vào command history.

## 9. Kiểm tra partition, shard và giới hạn song song

Tăng consumer replicas không phải lúc nào cũng tăng throughput.

Với Kafka, số consumer active trong một group không thể vượt số partition đang được assign một cách hữu ích; consumer thừa có thể idle. Một partition thường chỉ được một consumer trong group xử lý tại một thời điểm để giữ ordering theo partition.

Với queue khác, throughput có thể bị giới hạn bởi:

- Message group/FIFO ordering.
- Shard hoặc subscription count.
- Lock/lease semantics.
- Queue prefetch.
- Broker connection/channel limits.
- Rate limit của downstream.
- Một hot key khiến phần lớn message dồn vào một partition.

Kiểm tra lag và processing rate theo partition/shard. Nếu một partition tăng lag còn phần khác gần 0, tăng tổng worker có thể không giúp. Cần xem partition key, phân bố key và workload của hot key. Thay partitioning strategy cần đánh giá ordering và compatibility.

## 10. Kiểm tra throughput và concurrency của worker

Đo các chỉ số ở từng worker/version:

- Messages received/polled.
- Messages completed successfully.
- Processing duration p50/p95/p99.
- In-flight count và batch size.
- Retry, timeout, ack/commit failure.
- CPU, memory, GC, thread count và event-loop delay.
- Connection pool wait và downstream request rate.
- Worker restart và graceful shutdown duration.

Concurrency cao có thể tăng throughput khi worker chờ I/O, nhưng cũng có thể gây:

- Database connection exhaustion.
- Lock contention và transaction deadlock.
- API rate limit.
- Memory tăng do nhiều payload cùng nằm trong flight.
- Context switching và GC pressure.
- Queue lease/visibility timeout bị hết hạn trong lúc xử lý.

Tăng concurrency từng bước và đo successful throughput, không chỉ số message được nhận. Đặt giới hạn theo dependency capacity.

## 11. Chẩn đoán dependency bottleneck

Consumer thường là tầng điều phối; bottleneck thật có thể nằm ở dependency.

| Dependency | Dấu hiệu | Kiểm tra |
|---|---|---|
| Database | Pool wait, lock, slow query, connection max | Active connections, query latency, lock wait, IOPS |
| External API | 429/503, timeout, retry | Rate-limit header, quota, latency và error |
| Cache | Miss tăng, eviction, timeout | Hit ratio, memory, backend QPS |
| Object storage | Upload/download chậm, throttling | Request latency, throughput, retry |
| Broker | Publish/ack latency, disk/network pressure | Broker health, partition leader, queue storage |
| DNS/network | Connect timeout, retransmit, TLS error | DNS latency, flow log, connection error |
| CPU/runtime | CPU saturation, GC pause, event loop lag | Profile, throttling, heap, runtime metrics |

Nếu Candidate tăng số query hoặc mở connection pool lớn hơn, DB có thể chậm cho cả Stable. Trong tình huống đó, rollback Candidate có thể giảm tải; nhưng nếu migration/schema đã đổi, phải kiểm tra compatibility trước khi rollback code.

Không scale worker vượt quota downstream. Mục tiêu là tăng successful service rate mà vẫn giữ dependency trong SLO.

## 12. Poison message, retry storm và DLQ

Poison message là message luôn thất bại do payload, schema, dữ liệu hoặc logic. Nếu worker retry liên tục với backoff ngắn, một message có thể chiếm worker, tăng tải broker và dependency, đồng thời làm backlog các message tốt bị chặn.

Dấu hiệu:

- Cùng message ID hoặc partition offset xuất hiện nhiều lần.
- Retry count tăng nhưng successful completion không tăng.
- Processing duration cao bất thường trên một nhóm payload.
- DLQ tăng hoặc redrive liên tục.
- Một message đầu partition chặn các message sau do ordering.

Biện pháp:

- Ghi failure category và correlation ID, không log raw PII/secret.
- Phân biệt transient error với permanent/poison error.
- Dùng exponential backoff có jitter và giới hạn retry.
- Đưa message không thể xử lý vào DLQ theo policy.
- Lưu source queue, original message ID, attempt count và failure reason.
- Không xóa message hoặc reset offset chỉ để dashboard về 0.
- Redrive theo batch nhỏ sau khi sửa nguyên nhân, có rate limit và idempotency.

DLQ không phải nơi “vứt” message rồi quên. Cần owner, retention, alert, quy trình phân loại và quyết định replay/discard có audit.

## 13. Ack, commit, visibility timeout và duplicate processing

Backlog và duplicate có thể phát sinh từ semantics xác nhận message.

- **Kafka:** commit offset trước khi xử lý bền vững có thể mất công việc khi crash; commit sau xử lý có thể dẫn đến xử lý lặp nếu crash trước commit. Thiết kế handler idempotent.
- **RabbitMQ:** ack sau khi hoàn tất; nếu consumer chết trước ack, message có thể được requeue. Prefetch quá lớn có thể giữ nhiều message unacked.
- **SQS:** visibility timeout phải đủ cho thời gian xử lý hoặc được gia hạn đúng cách; nếu hết hạn khi worker vẫn chạy, message có thể được giao lại.
- **Custom lease queue:** lease expiry, heartbeat và fencing token cần được xử lý để worker cũ không tiếp tục ghi sau khi quyền sở hữu đã đổi.

Đừng “fix” backlog bằng cách ack/commit sớm. Việc đó có thể làm message biến mất trước khi side effect hoàn tất. Cũng không tăng visibility timeout vô hạn vì message bị kẹt sẽ khó phát hiện và phục hồi.

## 14. Kiểm tra retry policy và backpressure

Retry chỉ phù hợp với lỗi có khả năng hồi phục. Nếu downstream trả 429/503, retry ngay lập tức có thể làm tình hình tệ hơn.

Thiết kế retry:

- Exponential backoff và jitter.
- Max attempts hoặc max elapsed time.
- Phân loại retryable/permanent error.
- Circuit breaker hoặc concurrency limiter cho dependency.
- DLQ/parking queue cho message vượt retry policy.
- Alert theo retry rate và oldest retry age.

Backpressure có thể áp dụng ở producer, scheduler hoặc consumer:

- Giảm tốc độ tạo job không khẩn cấp.
- Tạm dừng batch/cron trùng giờ.
- Giới hạn concurrency để bảo vệ DB/API.
- Ưu tiên queue nghiệp vụ quan trọng.
- Dùng admission control hoặc quota theo tenant.
- Giữ message trong broker thay vì nạp toàn bộ vào memory worker.

Không drop message quan trọng để giảm backlog. Nếu phải throttle producer, bảo đảm upstream có retry/durable buffer và có thể chịu được thời gian trì hoãn.

## 15. Autoscaling consumer theo backlog

CPU-based HPA có thể không phản ánh queue backlog. Worker chờ DB/API có CPU thấp nhưng throughput thấp; autoscaler sẽ không scale dù queue age tăng.

Có thể scale theo metric phù hợp như:

- Pending messages hoặc consumer lag.
- Oldest message age.
- Messages per active worker.
- Queue processing latency.
- Partition lag và consumer utilization.

Cần đặt:

- Min/max replicas.
- Scale-up stabilization và cooldown.
- Scale-down protection khi có in-flight job.
- Pod disruption/termination handling.
- Node quota và startup time.
- Dependency-aware concurrency cap.

Không scale theo queue depth một cách tuyến tính nếu mỗi worker tạo thêm DB connection hoặc external API request. Đặt upper bound dựa trên dependency capacity. Với Kafka, không scale consumer vượt partition parallelism hữu ích. Với FIFO/grouped queue, giới hạn song song có thể thấp hơn tổng message count.

## 16. Ảnh hưởng của rollout strategy đến consumer

Consumer rollout khác HTTP stateless service vì worker giữ partition assignment, lease, connection và in-flight job.

| Strategy | Hành vi khi thay consumer | Rủi ro cần kiểm tra |
|---|---|---|
| Recreate | Dừng consumer cũ rồi tạo consumer mới | Processing gap, rebalance, lease expiry, backlog tăng trong downtime |
| Rolling Update | Consumer cũ/mới cùng tồn tại trong lúc thay Pod | Rebalance, mixed-version behavior, duplicate side effect nếu group/identity sai |
| Blue-Green | Hai pool tồn tại trước/sau cutover | Group ID/partition ownership, hai pool cùng consume hoặc Blue rollback |
| Canary | Candidate xử lý một phần workload hoặc nhóm message | Routing theo key/group, sample bias, Candidate write/side effect và backlog riêng |

Không áp dụng traffic weight HTTP trực tiếp cho queue consumer. Queue thường phân phối theo partition, subscription, consumer group, message attribute hoặc routing key. Nếu cần Canary cho worker, phải xác định chính xác message nào thuộc Candidate, cách giữ ordering và cách tránh xử lý trùng.

Một mô hình an toàn là Candidate đọc từ bản sao/test stream hoặc dùng consumer group riêng với dependency sandbox. Nếu Candidate đọc production topic bằng group riêng, nó sẽ nhận toàn bộ stream từ offset riêng; không phải tự động chỉ nhận 5% message.

## 17. Kiểm tra schema compatibility và mixed-version consumer

Trong Rolling Update hoặc Blue-Green, consumer cũ và mới có thể cùng xử lý message được tạo bởi producer hiện tại. Message schema phải tương thích trong toàn bộ cửa sổ overlap.

Kiểm tra:

- Producer có bắt đầu phát field mới hoặc đổi kiểu dữ liệu không.
- Consumer cũ có bỏ qua unknown field an toàn không.
- Consumer mới có đọc message cũ không.
- Enum mới có làm consumer cũ fail không.
- Serialization format/schema registry compatibility mode.
- Database migration có còn hỗ trợ cả consumer version cũ và mới không.
- Event version, idempotency key và ordering có được giữ không.

Dùng expand-contract cho schema: thêm field optional trước, deploy consumer tương thích, chuyển producer, backfill/validate, rồi mới contract trong release riêng sau rollback window. Không xóa field hoặc đổi semantics ngay khi consumer cũ vẫn có thể nhận message.

Nếu Candidate fail do schema mismatch, pause progression và xác định message nào đã bị đọc/commit hoặc đưa vào DLQ trước khi quyết định rollback.

## 18. Chọn biện pháp containment theo nguyên nhân

Không có một thao tác chung cho mọi backlog.

| Nguyên nhân được xác nhận | Containment phù hợp | Tránh |
|---|---|---|
| Candidate processing regression | Dừng tăng rollout, cô lập Candidate, cân nhắc chuyển về Stable sau compatibility check | Tiếp tục tăng Candidate share |
| Producer spike hợp lệ | Rate limit/backpressure, tăng capacity có kiểm soát | Drop message |
| Retry storm | Giảm retry rate, circuit breaker, quarantine poison message | Retry ngay liên tục |
| DB bottleneck | Giới hạn worker concurrency, xử lý query/pool/lock | Scale consumer không giới hạn |
| Partition skew | Điều tra key/partition, xử lý hot key theo kế hoạch | Chỉ tăng replica |
| Rebalance loop | Ổn định membership/config, xử lý timeout và shutdown | Restart tất cả consumer liên tục |
| Schema incompatibility | Pause consumer progression, sửa tương thích/roll-forward | Reset offset hoặc xóa queue |
| Downstream outage | Backpressure, durable buffering, retry có backoff | Gửi request dồn dập vào dependency |

Khi rollback Candidate, xác minh nó không còn giữ lease/connection và không còn side effect đang chạy. Nếu Candidate đã ghi dữ liệu bằng schema mới, rollback code cũ có thể không an toàn.

## 19. Recovery: dọn backlog mà không làm mất hoặc nhân đôi công việc

Sau khi nguyên nhân được xử lý:

1. Xác nhận consumer version/config mới đạt health gate.
2. Đặt concurrency ban đầu ở mức an toàn.
3. Mở worker theo từng wave và theo dõi dependency.
4. So sánh arrival rate với successful completion rate.
5. Tăng capacity chỉ khi throughput/worker ổn định và downstream còn headroom.
6. Xử lý DLQ riêng theo batch nhỏ, có owner và audit.
7. Kiểm tra idempotency, duplicate và missing side effect.
8. Xác nhận backlog age giảm liên tục.
9. Giữ observation window đủ dài để bao phủ batch/scheduler cycle.
10. Scale-down dần khi queue đã trở về mức vận hành bình thường.

Nếu cần replay message, giữ nguyên message ID hoặc idempotency key khi nghiệp vụ yêu cầu deduplication. Không replay toàn bộ DLQ cùng lúc. Xác minh thứ tự theo key/partition nếu các job phụ thuộc nhau.

Đừng kết thúc incident chỉ vì queue depth về 0. Cần xác nhận business completion, failed/DLQ disposition, data reconciliation và downstream state.

## 20. Runbook chẩn đoán backlog sau release

**Bước 1 – Xác nhận impact**

- Xác định queue/topic, job type và business SLA.
- Ghi backlog count, oldest age, in-flight và DLQ.
- Xác định phạm vi service/tenant/partition bị ảnh hưởng.
- Mở incident và chỉ định owner.

**Bước 2 – Freeze thay đổi**

- Dừng tăng rollout wave hoặc Candidate exposure.
- Ghi release ID, image digest và config revision.
- Không xóa queue, reset offset hoặc ack message hàng loạt.
- Giữ evidence/log/metric cần thiết.

**Bước 3 – Đo arrival và completion**

- Đo producer arrival rate.
- Đo successful completion/ack rate.
- Tính net drain rate và ước lượng drain time.
- So sánh trước/sau release và theo Stable/Candidate.

**Bước 4 – Khoanh vùng consumer**

- Kiểm tra replica, restart, readiness, CPU/memory/GC.
- Kiểm tra consumer group, rebalance và partition lag.
- Kiểm tra batch size, concurrency, prefetch, timeout và ack.
- So sánh processing duration theo version.

**Bước 5 – Kiểm tra dependency và retry**

- DB pool/lock/query, API 429/5xx, cache, storage và broker.
- Retry reason, attempt count, poison message và DLQ.
- Xác minh worker không tạo duplicate side effect.

**Bước 6 – Chọn containment**

- Candidate regression: đóng băng hoặc giảm exposure, rollback/roll-forward sau compatibility check.
- Producer spike: backpressure và ưu tiên job.
- Dependency bottleneck: giới hạn concurrency và phục hồi dependency.
- Poison message: quarantine/DLQ theo policy.
- Rebalance: ổn định consumer membership và timeout.

**Bước 7 – Recovery có kiểm soát**

- Tăng worker/concurrency theo từng bước.
- Theo dõi dependency và successful throughput.
- Replay DLQ theo batch và idempotency.
- Xác minh ordering, duplicate và missing record.

**Bước 8 – Xác minh đóng incident**

- Oldest age nằm trong SLA qua observation window.
- Arrival rate và completion rate ổn định.
- Queue lag giảm về baseline.
- DLQ và retry có disposition rõ ràng.
- Business transaction và data invariant đạt.
- Ghi RTO, backlog peak, thời gian drain và action item.

## 21. Lệnh kiểm tra tham khảo trên Kubernetes

Xác định Deployment, Pod, HPA và events:

~~~bash
kubectl get deploy,rs,pods,hpa -n production -l app=invoice-worker
kubectl describe deployment invoice-worker -n production
kubectl get events -n production --sort-by=.lastTimestamp
kubectl logs deployment/invoice-worker -n production --since=30m
~~~

Xem trạng thái rollout:

~~~bash
kubectl rollout history deployment/invoice-worker -n production
kubectl rollout status deployment/invoice-worker -n production
~~~

Nếu cần pause rollout:

~~~bash
kubectl rollout pause deployment/invoice-worker -n production
~~~

Pause chỉ ngăn Deployment controller tiến triển rollout. Nó không dừng consumer đang chạy, không pause queue và không ngăn worker nhận message. Muốn ngừng Candidate xử lý, phải dùng cơ chế routing/consumer ownership hoặc scale/stop có kiểm soát, đồng thời xử lý in-flight job và ack semantics.

Trước khi scale hoặc rollback, kiểm tra Pod nào thuộc version nào, consumer group ID, config và downstream connection. Không chạy lệnh scale về 0 nếu chưa biết queue/lease/worker shutdown behavior.

## 22. Bài thực hành: xử lý backlog tăng sau khi thay worker

Thực hiện trong staging/lab với queue test, hai worker version, dữ liệu giả và downstream sandbox.

**Bước 1 – Tạo baseline**

- Deploy Stable worker.
- Tạo tải producer ổn định.
- Đo arrival rate, successful processing rate, oldest age và queue depth.
- Ghi throughput/worker và dependency metrics.

**Bước 2 – Deploy Candidate**

- Thay đổi có kiểm soát batch size hoặc processing logic.
- Deploy Candidate theo Rolling Update hoặc Canary.
- Ghi release ID, config, group ID và schema version.
- Theo dõi lag theo partition/queue.

**Bước 3 – Mô phỏng regression**

- Giảm processing throughput hoặc thêm dependency latency trong sandbox.
- Xác minh backlog tăng và oldest age thay đổi.
- So sánh producer rate với successful completion rate.
- Xác định Candidate hay dependency là bottleneck.

**Bước 4 – Dừng exposure**

- Pause rollout progression.
- Giữ queue data và checkpoint.
- Cô lập Candidate theo cơ chế worker/consumer đã thiết kế.
- Xác minh in-flight, lease, ack/commit và side effect.

**Bước 5 – Khắc phục**

- Sửa config/concurrency hoặc phục hồi dependency.
- Xử lý poison message test bằng retry/DLQ.
- Xác minh schema compatibility và idempotency.
- Resume hoặc rollback theo quyết định.

**Bước 6 – Dọn backlog**

- Tăng worker từng bước.
- Theo dõi DB connection, latency và queue lag.
- Tính drain time từ net service rate.
- Replay DLQ test theo batch nhỏ.

**Bước 7 – Xác minh**

- Backlog age và lag giảm về baseline.
- Không có duplicate/missing side effect.
- Business transaction test đạt.
- Ghi timeline, root cause, containment và recovery time.

### Phiếu ghi nhận

| Nội dung | Kết quả cần ghi |
|---|---|
| Release | Stable/Candidate ID, image digest, config revision |
| Queue | Type, topic/queue, partition/shard |
| Arrival | Producer rate và burst |
| Processing | Successful rate, throughput/worker, duration |
| Backlog | Pending, in-flight, lag và oldest age |
| Consumer | Replica, group ID, rebalance, concurrency |
| Dependency | DB, API, cache, broker và network |
| Retry/DLQ | Attempt, failure category, DLQ count |
| Data safety | Ack/commit, idempotency, ordering, schema compatibility |
| Action | Freeze, scale, backpressure, resume hoặc rollback |
| Recovery | Net drain rate, estimated/actual drain time |
| Result | PASS / FAIL / INCONCLUSIVE và action item |

## 23. Tiêu chí hoàn thành

Một nhóm vận hành xử lý backlog sau release đạt yêu cầu khi chứng minh được:

- Backlog count, oldest age, in-flight, retry và DLQ được phân biệt.
- Arrival rate và successful service rate được đo độc lập.
- Net drain rate và thời gian dọn backlog được ước lượng có giả định rõ.
- Producer spike được phân biệt với consumer regression.
- Stable/Candidate throughput được so sánh theo version và workload mix.
- Consumer group rebalance, partition skew và parallelism limit được kiểm tra.
- CPU/runtime, concurrency, ack/commit, lease và visibility timeout được kiểm tra.
- Database, cache, broker và external API bottleneck được xác định.
- Poison message và retry storm được xử lý bằng backoff/DLQ có kiểm soát.
- Autoscaling dựa trên metric phù hợp và không vượt dependency capacity.
- Mixed-version consumer tương thích schema trong rollout window.
- Pause/rollback không làm mất message hoặc tạo side effect không kiểm soát.
- Replay và recovery có idempotency, ordering và audit evidence.
- Backlog age, business completion và data invariant đạt trong observation window.
- Có timeline, root cause, RTO, backlog peak và action item sau incident.

Backlog tăng là kết quả của chênh lệch giữa tốc độ message đến và tốc độ xử lý thành công. Sau khi thay consumer hoặc tác vụ nền, cần kiểm tra cả release, consumer group, partition, retry, dependency và semantics xác nhận message. Tăng worker chỉ có ích khi service rate thực sự tăng mà không làm downstream quá tải. Khi freeze exposure đúng lớp, giữ nguyên message/checkpoint, khôi phục consumer tương thích và dọn backlog theo từng bước có đo lường, nhóm có thể phục hồi SLA mà vẫn bảo toàn dữ liệu và side effect nghiệp vụ.
