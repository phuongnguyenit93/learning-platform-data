# Đánh giá tải chuyển sang các instance còn lại trong từng lô

> **Chương:** Năng lực và chi phí  
> **Học phần:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — so sánh Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu downtime, tài nguyên và mức rủi ro; người học thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Khi triển khai theo từng lô (batch), một nhóm instance được drain hoặc tạm ngừng nhận traffic để cập nhật. Phần request và workload mà nhóm đó đang xử lý phải được chuyển sang những instance còn hoạt động. Nếu số instance còn lại không đủ năng lực, CPU có thể tăng, hàng đợi kéo dài, p95/p99 latency tăng mạnh và dependency như database bị quá tải. Một batch nhỏ giúp giảm tải chuyển giao nhưng kéo dài thời gian phát hành; batch lớn rút ngắn rollout nhưng làm tăng áp lực lên capacity và rủi ro SLO.

Đánh giá đúng cần dựa trên **tải thực tế của từng instance**, **năng lực phục vụ tại ngưỡng SLO**, **cách load balancer phân phối traffic** và **headroom cần giữ lại cho sự cố bất ngờ**. Phép chia đều số instance chỉ là mô hình sơ bộ. Fleet có instance khác cấu hình, traffic không đồng đều, session dài hoặc dependency dùng chung phải được tính theo workload thực.

Sau bài học, người học có thể:

- Ước lượng mức tải tăng trên các instance còn lại khi drain một batch.
- Tính hệ số tải chuyển giao cho fleet đồng nhất và không đồng nhất.
- Phân biệt throughput, concurrency, utilization, queue depth và capacity tại SLO.
- Chọn batch size theo headroom, giới hạn tài nguyên và mức dự phòng N+1/N-1.
- Phân tích tác động của connection draining, session affinity, retry và traffic skew.
- Kiểm tra bottleneck ở CPU, memory, network, disk, connection pool và dependency.
- Thiết lập gate để pause rollout trước khi capacity hoặc SLO vượt ngưỡng.
- So sánh chi phí surge capacity với chi phí kéo dài rollout và rủi ro gián đoạn.
- Diễn tập chuyển tải theo batch và ghi nhận bằng chứng trước khi tiếp tục.

## 1. Tải được chuyển đi đâu khi một batch rời khỏi pool?

Một fleet có (N) instance đang nhận tổng tải (L). Khi drain (b) instance, các request mới phải được phân phối sang (N-b) instance còn lại. Nếu tất cả instance giống nhau và traffic ban đầu phân phối đều, tải trung bình trên mỗi instance tăng theo hệ số:

\[
F = \frac{N}{N-b}
\]

Nếu utilization ban đầu của mỗi instance là (u_0), utilization trung bình mới xấp xỉ:

\[
u_1 = u_0 \times \frac{N}{N-b}
\]

Ví dụ: 10 instance đang chạy ở mức 60% utilization. Drain 2 instance làm tải còn lại tăng theo hệ số (10/8=1,25). Utilization trung bình mới ước tính là (60\%\times1,25=75\%\).

Đây là mô hình cân bằng lý tưởng. Nó chỉ đúng khi tải được phân phối đều, instance có năng lực tương đương, không có giới hạn session/connection và tổng workload không thay đổi trong lúc rollout.

### 1.1. Không phải lúc nào cũng chia đều theo số máy

Một instance lớn có thể xử lý gấp đôi request so với instance nhỏ. Một số máy có thể đang phục vụ tenant nặng, request tốn CPU hoặc session lâu. Nếu drain đúng nhóm máy đang mang tải cao, phần tải chuyển đi lớn hơn tỷ lệ số instance bị drain.

Thay vì chỉ hỏi “còn bao nhiêu máy?”, hãy hỏi:

- Mỗi máy đang nhận bao nhiêu request/giây và loại request nào?
- Năng lực bền vững của máy ở mức latency/error mục tiêu là bao nhiêu?
- Load balancer có phân phối theo số kết nối, request, weight hay hash không?
- Session sticky, WebSocket, gRPC hoặc job dài có thể chuyển đi không?
- Các máy còn lại có cùng zone, network path, cache locality và dependency không?
- Khi một máy nhận thêm traffic, dependency phía sau có chịu được tải tăng tương ứng không?

### 1.2. Tải chuyển giao và tải mới phát sinh

Tải trên instance còn lại sau khi drain có thể gồm:

1. Request đang được chuyển từ instance bị drain.
2. Request mới do người dùng tạo trong cùng thời gian.
3. Retry từ client, gateway hoặc service mesh sau timeout.
4. Background job hoặc queue consumer được phân phối lại.
5. Cache miss tăng do traffic chuyển sang máy chưa warm cache.
6. Replication, synchronization hoặc connection re-establishment.

Vì vậy, dùng tải hiện tại cộng phần tải chuyển giao là chưa đủ nếu rollout làm tăng retry, cache miss hoặc traffic người dùng. Hãy đo các yếu tố này trong lần phát hành thử nghiệm.

## 2. Công thức cho fleet đồng nhất

Đặt:

- (N): số instance khỏe đang phục vụ trước batch.
- (b): số instance rời pool trong batch hiện tại.
- (L): tổng offered load trước batch, ví dụ request/giây.
- (C): năng lực bền vững của một instance tại SLO.
- (u_0): utilization ban đầu trung bình, (u_0=L/(N\times C)).
- (u_{target}): utilization mục tiêu tối đa sau khi chuyển tải.

Nếu workload đồng nhất và được phân phối đều, sau khi drain batch:

\[
L_{per\ instance,1} = \frac{L}{N-b}
\]

\[
u_1 = \frac{L}{(N-b)C} = u_0\frac{N}{N-b}
\]

Để không vượt utilization mục tiêu:

\[
u_0\frac{N}{N-b} \leq u_{target}
\]

Suy ra giới hạn batch lý thuyết:

\[
b \leq N\left(1-\frac{u_0}{u_{target}}\right)
\]

Lấy phần nguyên phù hợp và áp dụng thêm giới hạn tối đa theo policy. Nếu kết quả nhỏ hơn 1, fleet không có đủ headroom để drain an toàn một instance theo giả định hiện tại; cần thêm capacity, giảm tải hoặc chọn maintenance window.

### 2.1. Ví dụ tính batch size

Giả sử:

- 12 instance giống nhau.
- Utilization hiện tại trung bình 55%.
- Mục tiêu không vượt 75% sau khi chuyển tải.

\[
b \leq 12\left(1-\frac{0,55}{0,75}\right)=3,2
\]

Giới hạn lý thuyết là 3 instance mỗi batch. Kiểm tra lại:

| Batch (b) | Instance còn lại | Hệ số tải (12/(12-b)) | Utilization ước tính |
|---:|---:|---:|---:|
| 1 | 11 | 1,091 | 60,0% |
| 2 | 10 | 1,200 | 66,0% |
| 3 | 9 | 1,333 | 73,3% |
| 4 | 8 | 1,500 | 82,5% |

Batch 3 còn trong mục tiêu 75% theo mô hình lý tưởng; batch 4 vượt mục tiêu. Trong production nên dành thêm margin cho skew, traffic tăng và một instance lỗi bất ngờ, vì vậy batch tối đa được phê duyệt có thể nhỏ hơn 3.

### 2.2. Dự phòng thêm một instance lỗi (N+1)

Nếu muốn rollout vẫn chịu được thêm một instance bất ngờ mất khả năng phục vụ trong lúc batch đang drain, số instance phục vụ là (N-b-1):

\[
u_{failure} = u_0\frac{N}{N-b-1}
\]

Với ví dụ 12 instance, (u_0=55\%\), (u_{target}=75\%\), batch 3 và thêm một instance lỗi:

\[
u_{failure}=55\%\times\frac{12}{8}=82,5\%
\]

Mức này vượt mục tiêu. Nếu cần chịu thêm một lỗi, batch 2 cho:

\[
55\%\times\frac{12}{9}=73,3\%
\]

Do đó batch 2 phù hợp hơn với yêu cầu dự phòng một instance trong tình huống minh họa. Đây là cách kiểm tra N+1/N-1 theo capacity; không thay thế việc kiểm tra quorum, zone diversity hoặc failure domain.

### 2.3. Giới hạn mô hình

Không dùng công thức đồng nhất làm bằng chứng duy nhất khi:

- Instance khác CPU/memory hoặc loại máy.
- Load balancer phân phối theo connection hoặc hash.
- Workload có request mix không đồng đều.
- Một số request có thời gian chạy rất dài.
- Instance bị drain có cache/session/local data riêng.
- Một dependency chung là bottleneck.
- HPA/autoscaler thay đổi số instance trong batch.

Trong các trường hợp đó, chuyển sang mô hình theo từng instance và đo tải theo nhóm request.

## 3. Mô hình theo từng instance và trọng số traffic

Với fleet không đồng nhất, ký hiệu:

- (c_i): năng lực bền vững của instance (i) tại SLO.
- (l_i): tải instance (i) đang nhận.
- (B): tập instance bị drain.
- (R_B=\sum_{j\in B}l_j): tải thực tế rời khỏi các instance trong batch.
- (w_i): tỷ trọng phần tải (R_B) được chuyển tới instance còn lại (i), với tổng các (w_i) bằng 1.

Tải mới trên mỗi instance còn lại:

\[
l'_i = l_i + w_iR_B
\]

Utilization tương ứng:

\[
u'_i = \frac{l'_i}{c_i}
\]

Điều kiện an toàn là từng instance còn lại không vượt capacity target, đồng thời mọi resource/dependency liên quan vẫn trong giới hạn. Trung bình fleet có thể còn thấp nhưng một instance cụ thể đã quá tải.

### 3.1. Xác định trọng số (w_i)

Trọng số phải phản ánh cách traffic thực sự được phân phối:

- Round-robin: tỷ lệ gần bằng nhau nếu request/connection có chi phí tương đương.
- Weighted routing: tỷ lệ dựa trên weight được cấu hình.
- Least connections: tỷ lệ thay đổi theo số connection đang mở và thời gian sống của chúng.
- Consistent hashing/sticky session: một số key/session vẫn gắn với instance hoặc shard cụ thể.
- Capacity-aware routing: instance có năng lực lớn hơn có thể nhận tỷ trọng cao hơn.

Không suy ra (w_i) từ số instance nếu load balancer có weight hoặc session affinity. Dùng access log, per-target metric và cấu hình routing để ước lượng.

### 3.2. Ví dụ fleet có năng lực khác nhau

Fleet có bốn instance với năng lực bền vững tại SLO và tải hiện tại như sau:

| Instance | Capacity (c_i) (req/s) | Load (l_i) (req/s) | Utilization |
|---|---:|---:|---:|
| A | 100 | 60 | 60% |
| B | 80 | 48 | 60% |
| C | 60 | 36 | 60% |
| D | 60 | 36 | 60% |
| **Tổng** | **300** | **180** | **60%** |

Drain instance A, nên tải (R_B=60) req/s phải chuyển sang B, C và D. Nếu chia đều request:

- B nhận thêm 20 req/s: (68/80=85\%\).
- C nhận thêm 20 req/s: (56/60=93,3\%\).
- D nhận thêm 20 req/s: (56/60=93,3\%\).

Utilization trung bình theo tổng capacity là (180/200=90\%\), nhưng C và D đã lên 93,3%. Nếu mục tiêu là 80%, cách phân phối đều không an toàn.

Nếu routing theo capacity, B nhận 40% phần tải chuyển, C và D mỗi máy nhận 30%:

- B nhận thêm 24 req/s: (72/80=90\%\).
- C nhận thêm 18 req/s: (54/60=90\%\).
- D nhận thêm 18 req/s: (54/60=90\%\).

Phân phối theo capacity làm utilization đồng đều hơn nhưng vẫn vượt mục tiêu 80%. Cần bổ sung capacity hoặc giảm batch/tải. Ví dụ cho thấy routing tốt không thể bù cho tổng capacity thiếu.

### 3.3. Chọn batch theo bottleneck instance

Khi đánh giá nhiều lựa chọn batch, mô phỏng từng tập instance sẽ rời pool. Drain một máy lớn có thể chuyển nhiều tải hơn drain hai máy nhỏ. Drain một máy ở zone cụ thể còn có thể làm traffic cross-zone tăng và gây bottleneck network hoặc chi phí egress.

Ưu tiên chọn batch theo failure domain, năng lực và tải quan sát được, không chỉ theo thứ tự hostname. Tuy nhiên, không chọn toàn bộ máy cùng một zone nếu việc đó làm mất zone redundancy hoặc vi phạm quorum.

## 4. Capacity phải đo tại ngưỡng SLO

Một instance có thể đạt throughput cao hơn nhiều khi chấp nhận latency rất lớn hoặc error tăng. Capacity dùng để tính batch phải là **sustainable capacity tại mức chất lượng dịch vụ được chấp nhận**, không phải mức tối đa trong benchmark.

### 4.1. Xác định capacity thực dụng

Đo trên workload đại diện:

- Request mix và payload gần production.
- CPU/memory request và limit giống production.
- Dependency latency, database pool và cache behavior thực tế.
- p95/p99 latency dưới SLO.
- Error/timeout rate dưới error budget threshold.
- Không có queue/backlog tăng liên tục.
- Không có throttling, OOM hoặc saturation kéo dài.

Ví dụ một instance có thể xử lý 1.000 req/s nhưng p99 vượt SLO từ 850 req/s. Khi tính rollout, dùng capacity khoảng 850 req/s hoặc mức thấp hơn có headroom, không dùng con số benchmark 1.000 req/s.

### 4.2. Headroom

Headroom là phần năng lực chưa sử dụng để hấp thụ biến động, burst, retry, instance failure và rollout. Nếu target utilization là 70%, hệ thống giữ khoảng 30% capacity dự phòng ở resource đó.

Headroom cần xác định theo từng resource và dependency. CPU còn 30% không giúp ích nếu database connection pool đã đầy hoặc network throughput chạm giới hạn.

### 4.3. Resource vector

Không gộp mọi thứ thành một số CPU utilization. Theo dõi ít nhất:

| Resource | Metric nên xem | Dấu hiệu thiếu capacity |
|---|---|---|
| CPU | Usage, throttling, run queue | CPU saturation, request latency tăng |
| Memory | Working set, RSS, page fault, OOM | Swap/GC pressure, OOM kill, restart |
| Network | Throughput, packet drop, conntrack | NIC saturation, retransmit, connection timeout |
| Disk | IOPS, throughput, latency, queue depth | I/O wait, fsync chậm, storage timeout |
| File descriptors | Open FD, limit, socket count | `too many open files`, accept failure |
| Threads/processes | Thread pool, process limit | Thread starvation, scheduler delay |
| Connection pools | DB/cache/broker active, idle, wait | Pool exhausted, wait time tăng |
| Queue | Depth, age, consumer lag | Backlog tăng nhanh hơn tốc độ xử lý |
| Cache | Hit ratio, eviction, warmup | Cache miss spike và downstream load tăng |
| Dependency | DB QPS, lock, quota, rate limit | Bottleneck chuyển từ app sang downstream |

Capacity của hệ thống bị giới hạn bởi resource/dependency đầu tiên chạm ngưỡng. Kiểm tra tất cả thành phần trong đường request.

## 5. Throughput, concurrency và queueing

Khi tải chuyển sang ít instance hơn, số request/giây mỗi máy tăng. Nhưng nếu request mất nhiều thời gian hơn, số request đang xử lý đồng thời có thể tăng nhanh hơn throughput.

### 5.1. Little's Law

Trong trạng thái ổn định, định luật Little mô tả:

\[
N = \lambda W
\]

Trong đó:

- (N): số request trung bình đang ở trong hệ thống.
- (\lambda): throughput (request/giây).
- (W): thời gian response trung bình (giây).

Nếu một instance nhận 100 req/s với thời gian xử lý trung bình 0,1 giây, số request đang xử lý trung bình khoảng 10. Nếu latency tăng lên 0,3 giây trong khi throughput vẫn 100 req/s, concurrency trung bình tăng lên khoảng 30. Thread/connection pool có thể cạn dù RPS không tăng thêm.

### 5.2. Queueing delay tăng phi tuyến

Khi utilization tiến gần 100%, thời gian chờ thường tăng nhanh hơn mức tăng tải. Vì vậy không nên đặt rollout target sát capacity tối đa. Một service ở 70% có thể còn ổn định; lên 90% có thể bắt đầu có tail latency và queue spikes tùy phân phối service time.

Không có một utilization threshold chung cho mọi ứng dụng. Dùng load test và dữ liệu production để xác định vùng an toàn cho CPU-bound, I/O-bound, latency-sensitive và batch workload.

### 5.3. Queue consumer và background job

Khi drain một worker, các worker còn lại nhận thêm message/job. Đánh giá:

- Số message được xử lý mỗi giây trên mỗi worker.
- Processing time và concurrency.
- Visibility timeout/lease và retry behavior.
- Queue age, lag và dead-letter rate.
- Idempotency khi job bị retry hoặc chuyển worker.
- Downstream rate limit và database write capacity.

Nếu backlog tăng, tăng worker concurrency không phải lúc nào cũng giải quyết được; có thể làm database hoặc API downstream quá tải. Đặt giới hạn đồng thời và backpressure.

## 6. Drain thực tế và lượng tải cần chuyển

Drain một instance thường có hai giai đoạn:

1. Ngừng gửi request/connection mới tới instance.
2. Cho request/session đang mở hoàn tất hoặc hết thời gian drain, sau đó mới dừng process/instance.

Trong giai đoạn drain, instance vẫn có thể xử lý in-flight traffic. Nếu load balancer loại target quá sớm, client có thể retry sang máy còn lại làm tăng tải đột ngột. Nếu drain quá lâu, capacity của fleet có thể vẫn bị giữ bởi instance cũ nhưng instance đó không còn nhận request mới.

### 6.1. Connection draining

Kiểm tra:

- Load balancer có ngừng tạo connection mới tới target không?
- Existing connection được giữ bao lâu?
- Keep-alive, HTTP/2, gRPC, WebSocket và streaming được xử lý thế nào?
- Request có deadline và cancellation không?
- Client có retry khi connection reset không?
- Instance có chuyển readiness/health sang trạng thái drain trước khi shutdown không?

### 6.2. Session affinity

Sticky session hoặc consistent hashing có thể khiến traffic không chuyển ngay khi target rời pool. Session local memory có thể mất khi instance dừng. Nếu session không externalize, rollout có thể gây logout hoặc lỗi request.

Đo số session active, session lifetime và tỷ lệ request có thể chuyển. Có thể cần session store dùng chung, drain window hoặc migration session theo cơ chế của ứng dụng.

### 6.3. Cache warmup

Instance mới hoặc instance còn lại có thể phải tải lại cache. Cache miss làm tăng DB QPS và latency, dù app CPU vẫn còn headroom. Đánh giá warmup strategy, cache hit ratio, request fan-out và giới hạn concurrency khi warm.

### 6.4. Retry amplification

Khi một target bị drain hoặc timeout, nhiều client có thể retry cùng request. Nếu retry không có jitter/backoff và giới hạn, một lần rollout nhỏ có thể tạo retry storm. Theo dõi retry rate, duplicate request và downstream QPS; đặt retry budget và circuit breaker.

## 7. Tải chuyển giao có thể làm quá tải dependency

Ứng dụng instance có thể còn capacity nhưng database, cache, broker hoặc external API không còn capacity. Mỗi request chuyển sang instance khác có thể mở thêm connection, tạo query hoặc tăng concurrency.

### 7.1. Database

Đánh giá:

- Tổng connection từ toàn bộ instance và connection pool max.
- Query per request, transaction duration và lock wait.
- CPU, IOPS, buffer/cache hit và replication lag.
- Migration hoặc background job chạy cùng lúc.
- Retry/reconnect storm khi instance bị drain.

Không nhân `max_connections` của database theo số instance rồi coi đó là capacity an toàn. Database còn giới hạn CPU, memory, I/O và lock contention.

### 7.2. Cache và broker

Drain batch có thể tạo reconnect spike tới Redis/Memcached, Kafka, RabbitMQ hoặc broker khác. Kiểm tra connection churn, consumer rebalance, partition ownership, lag, rebalance duration và retry. Với broker có quorum/replication, không drain đồng thời quá nhiều node trong cùng failure domain.

### 7.3. External API và quota

Các instance còn lại có thể tăng outbound request tới payment provider, identity service hoặc API SaaS. Xem per-account rate limit, burst quota, connection limit và billing tier. Client-side throttling/backoff cần được giữ khi traffic chuyển.

### 7.4. Cross-zone traffic

Nếu drain một zone, load balancer có thể chuyển request sang zone khác. Điều này có thể tăng cross-zone bandwidth, latency, NAT usage và egress cost. Đánh giá capacity theo từng zone thay vì chỉ tổng region.

## 8. Chọn batch size và thứ tự rollout

### 8.1. Batch nhỏ

Ưu điểm:

- Ít tải phải chuyển cùng lúc.
- Dễ cô lập lỗi theo target/zone.
- Có thời gian quan sát health và metric sau mỗi batch.
- Dễ rollback nhóm nhỏ nếu release gây regression.

Chi phí:

- Nhiều vòng drain/warmup/verification.
- Rollout tổng thể lâu hơn.
- Có thể phát sinh chi phí nhân công, orchestration và kéo dài thời gian chạy song song hai version.

### 8.2. Batch lớn

Ưu điểm:

- Ít vòng triển khai và thời gian phát hành có thể ngắn hơn.
- Có thể hoàn tất migration fleet nhanh hơn.

Rủi ro:

- Tải chuyển giao lớn hơn.
- Headroom giảm mạnh.
- Nếu lỗi xảy ra, blast radius rộng.
- Nhiều instance cùng warm cache/reconnect dependency.
- Khó phân biệt lỗi release với lỗi do saturation.

### 8.3. Chọn thứ tự target

Không nhất thiết cập nhật theo thứ tự inventory. Cân nhắc:

- Chọn một canary đại diện có traffic và cấu hình điển hình.
- Tránh lấy toàn bộ target từ cùng zone/rack hoặc failure domain.
- Giữ quorum và replica distribution của stateful service.
- Drain máy có capacity thấp hoặc cao có thể tạo tác động khác nhau; mô phỏng từng tập target.
- Đảm bảo mỗi batch còn đủ năng lực ở từng zone.
- Không cập nhật toàn bộ máy có cùng dependency/cache shard trong một batch nếu làm mất redundancy.

### 8.4. Batch theo zone

Với fleet phân bố nhiều zone, tính riêng:

- Capacity và offered load của từng zone.
- Số instance còn lại trong mỗi zone.
- Cross-zone failover policy và load balancer behavior.
- Zone quota/autoscaling headroom.
- Dependency hoặc storage có affinity theo zone.

Tổng capacity region đủ không có nghĩa từng zone đều đủ. Nếu policy ưu tiên local-zone traffic, zone còn lại có thể không tự động nhận phần tải của zone bị drain.

## 9. Capacity gate trước và sau từng batch

Một batch chỉ nên bắt đầu khi capacity hiện tại đủ headroom và chỉ nên tiếp tục khi batch trước đã được xác minh.

### 9.1. Gate trước batch

- Offered load hiện tại và forecast trong cửa sổ rollout.
- Per-instance utilization và năng lực sustainable tại SLO.
- Số target khỏe theo zone/failure domain.
- Capacity dự kiến sau khi drain batch và sau một lỗi bổ sung nếu policy yêu cầu.
- CPU, memory, network, disk, connection pool và queue headroom.
- Database/external dependency quota.
- Load balancer health, connection drain và session behavior.
- Autoscaler quota và thời gian scale-out.
- Release/config/schema compatibility của version cũ và mới.

### 9.2. Gate trong batch

Theo dõi liên tục:

- Traffic thực tế chuyển sang từng target còn lại.
- p95/p99 latency, error/timeout và throughput.
- CPU throttling, memory/GC/OOM, network drop và disk latency.
- Active connection, thread/connection pool wait.
- DB query/connection/lock, cache hit, broker lag và external API rate limit.
- Load balancer unhealthy target, reset và retry rate.
- Business success rate và duplicate/failed transaction.

### 9.3. Gate sau batch

Trước khi bắt đầu batch tiếp theo:

1. Target đã drain được xác nhận ở trạng thái cập nhật hoặc quarantined.
2. Instance còn lại Ready/Healthy và đúng release/config.
3. Metric đã ổn định qua bake window.
4. Không có queue/backlog hoặc dependency saturation tăng liên tục.
5. Headroom cho batch kế tiếp vẫn đủ theo mô hình cập nhật.
6. Nếu cần N+1/N-1, điều kiện dự phòng vẫn đạt.
7. Release owner ghi nhận kết quả và cho phép tiếp tục.

Không bắt đầu batch tiếp theo chỉ vì deployment command của batch trước trả exit code 0.

### 9.4. Pause threshold và rollback threshold

Tách ngưỡng cảnh báo với ngưỡng dừng:

- **Warning:** utilization hoặc latency tăng nhưng còn trong SLO; giảm tốc độ và kéo dài bake window.
- **Pause/Hold:** headroom xuống dưới ngưỡng, dependency gần quota, telemetry thiếu hoặc queue tăng không ổn định.
- **Abort/Rollback:** error/SLO/business invariant vượt hard limit và có bằng chứng liên quan release; thực hiện theo compatibility/runbook.

Ngưỡng cụ thể phải dựa trên SLO và baseline của service. Không sao chép một con số CPU chung cho mọi workload.

## 10. Autoscaling có thể giúp nhưng không thay thế capacity planning

Autoscaler có thể tạo thêm instance khi utilization tăng, nhưng node/VM provisioning mất thời gian và có thể bị giới hạn bởi quota hoặc capacity vùng. Rollout không nên giả định scale-out xảy ra tức thời.

Kiểm tra:

- Minimum/maximum instance count.
- Scale-out trigger và cooldown.
- Thời gian boot, agent registration, app warmup và readiness.
- Quota cloud, instance availability và subnet IP.
- Image pull/cache và startup dependency.
- Scale-in protection để autoscaler không xóa instance đang drain hoặc canary.
- Hành vi khi metric không có dữ liệu hoặc agent mất heartbeat.

Nếu scale-out cần 5 phút nhưng rollout chuyển tải trong 30 giây, autoscaler không thể bảo vệ SLO trong khoảng trống đó. Cần pre-scale hoặc dùng batch nhỏ hơn.

### 10.1. Pre-scale trước rollout

Có thể tăng desired capacity trước khi drain:

1. Tăng số instance và chờ tất cả instance mới Ready.
2. Warm cache và xác minh dependency connections.
3. Chuyển traffic dần để xác nhận load distribution.
4. Bắt đầu rollout batch khi headroom đủ.
5. Sau rollout và bake window, giảm capacity tạm thời theo policy.

Pre-scale tăng chi phí ngắn hạn nhưng giảm rủi ro thiếu capacity và giúp rollout nhanh hơn.

## 11. Chi phí của capacity dự phòng và rollout kéo dài

Batch size là một trade-off giữa rủi ro capacity và thời gian/chi phí phát hành.

### 11.1. Chi phí surge

Nếu cần thêm (s) instance trong thời gian (t), với đơn giá (p) mỗi instance-giờ, chi phí compute bổ sung xấp xỉ:

\[
Cost_{surge}=s\times t_{hours}\times p
\]

Ví dụ thêm 3 VM trong 2 giờ với giá 0,20 USD/VM-giờ:

\[
3\times2\times0,20=1,20\ USD
\]

Đây chỉ là compute cost; cần tính thêm disk, IP, load balancer, license, data transfer, monitoring và chi phí tối thiểu theo billing model của provider.

### 11.2. Chi phí rollout kéo dài

Batch nhỏ hơn có thể kéo dài:

- Thời gian chạy song song version cũ/mới.
- Thời gian giữ capacity cũ và mới.
- Chi phí orchestration, on-call và change window.
- Thời gian tồn tại của config/secret compatibility window.
- Rủi ro release bị gián đoạn giữa chừng.

Batch lớn hơn có thể giảm số vòng nhưng làm tăng nguy cơ incident, overtime, customer impact và chi phí phục hồi. Không tối ưu chỉ theo VM-hour; tính cả expected incident cost và SLO impact.

### 11.3. Expected cost theo rủi ro

Một mô hình ra quyết định có thể dùng:

\[
ExpectedCost = DirectCost + P(incident)\times ImpactCost
\]

Đây là mô hình đơn giản để so sánh phương án, không phải dự báo chính xác xác suất sự cố. Impact cost có thể gồm downtime, giao dịch lỗi, hỗ trợ khách hàng, khôi phục dữ liệu và công sức điều tra.

## 12. Ví dụ hoàn chỉnh: chọn batch cho API stateless

Giả sử một fleet có 10 instance đồng nhất, mỗi instance có sustainable capacity 500 req/s tại SLO. Tải hiện tại là 2.500 req/s, phân phối đều.

Utilization ban đầu:

\[
u_0=\frac{2500}{10\times500}=50\%
\]

Service owner đặt utilization target 70% trong rollout và muốn kiểm tra thêm một instance bất ngờ lỗi.

### 12.1. So sánh batch

| Batch | Instance còn lại sau batch | Utilization bình thường | Nếu thêm 1 instance lỗi | Đánh giá |
|---:|---:|---:|---:|---|
| 1 | 9 | 55,6% | 62,5% (8 máy) | Đạt mục tiêu 70% |
| 2 | 8 | 62,5% | 71,4% (7 máy) | Không đạt N+1 70% |
| 3 | 7 | 71,4% | 83,3% (6 máy) | Không đạt cả mục tiêu bình thường |
| 4 | 6 | 83,3% | 100% (5 máy) | Không an toàn |

Với yêu cầu chịu thêm một instance lỗi ở mức 70%, batch 1 là lựa chọn phù hợp theo mô hình đồng nhất. Nếu không yêu cầu N+1 trong lúc rollout, batch 2 vẫn ở 62,5% bình thường nhưng chỉ còn 7 máy khi có lỗi, utilization 71,4%, hơi vượt target.

### 12.2. Xác minh dependency

Mỗi request tạo trung bình 2 query database. Ở 2.500 req/s, database nhận khoảng 5.000 query/s. Drain một instance không làm tổng query giảm; workload chuyển sang máy còn lại và vẫn tạo khoảng 5.000 query/s, nhưng có thể tăng concurrency, connection churn và retry.

Nếu connection pool của mỗi instance được cấu hình tối đa 100, tổng maximum connection từ 10 instance là 1.000. Khi còn 9 instance, tổng pool max giảm xuống 900 nếu mỗi instance vẫn giữ cùng cấu hình. Nhưng nếu mỗi instance tăng concurrency để bù traffic, số connection đang active có thể tăng. Cần kiểm tra database connection budget và không tự động nâng pool max khi database đã gần giới hạn.

### 12.3. Quyết định rollout

1. Preflight capacity 10 instance, database và load balancer.
2. Drain 1 instance, theo dõi traffic thực chuyển sang 9 máy.
3. Chờ app health, p99, DB connections và queue ổn định qua bake window.
4. Nếu gate đạt, tiếp tục instance tiếp theo.
5. Nếu utilization/latency chạm pause threshold, giữ batch và pre-scale hoặc giảm traffic.
6. Nếu release gây regression vượt hard gate, rollback/roll-forward theo compatibility.

## 13. Ví dụ: worker xử lý queue và batch theo failure domain

Một nhóm 8 worker nhận workload 4.800 job/phút, trung bình 600 job/phút mỗi worker. Khi drain 2 worker, 6 worker còn lại phải xử lý khoảng 800 job/phút mỗi worker, tăng 33,3%.

Nếu mỗi worker chỉ xử lý ổn định 750 job/phút tại ngưỡng latency mục tiêu, 6 worker không đủ năng lực. Queue backlog sẽ tăng ngay cả khi CPU chưa đạt 100%. Giả sử downstream API có quota 5.500 job/phút, dependency vẫn còn đủ capacity cho workload này; bottleneck trong ví dụ là năng lực worker còn lại.

Giải pháp:

- Drain 1 worker mỗi batch, khi đó 7 worker cần khoảng 686 job/phút, dưới capacity 750.
- Giữ concurrency có giới hạn để không tạo burst vượt quota downstream khi batch được chuyển.
- Theo dõi queue age và oldest message, không chỉ queue depth.
- Dừng batch tiếp theo nếu backlog tăng liên tục hoặc retry/DLQ vượt ngưỡng.
- Đảm bảo worker xử lý idempotent để job retry không tạo side effect trùng.

Nếu downstream quota thực tế chỉ là 4.500 job/phút, thì 4.800 job/phút đã vượt capacity dependency ngay cả trước rollout. Khi đó drain một worker không giải quyết được nguyên nhân: cần giảm tốc độ producer, tăng quota, chuyển workload sang dependency khác hoặc chấp nhận backlog theo SLA đã thống nhất. Trong queue system, capacity cần được đánh giá cả ở worker và downstream; thêm worker hoặc chuyển tải không làm tăng giới hạn xử lý của dependency.

## 14. Những sai lầm thường gặp

### 14.1. Chia tải theo số instance mà bỏ qua năng lực

Hai instance có thể khác loại CPU, memory, network hoặc workload. Dùng capacity benchmark/telemetry từng nhóm, không giả định một VM bằng một VM khác.

### 14.2. Dùng CPU trung bình toàn fleet

CPU trung bình 50% có thể che một instance ở 95% và nhiều máy ở 20%. Xem p95/max theo target, per-zone và per-workload; kết hợp CPU với latency, queue và dependency.

### 14.3. Chỉ đo RPS, bỏ qua request mix

Một request tìm kiếm có thể tốn CPU/IO gấp nhiều lần request health. Dùng weighted workload units hoặc tách metric theo endpoint/operation.

### 14.4. Quên retry và cache miss

Traffic shift có thể làm retry tăng và cache lạnh. Tải mới lên dependency có thể lớn hơn tải rời khỏi target. Đo retry ratio, cache hit và DB QPS trong rollout.

### 14.5. Bỏ qua zone/failure domain

Tổng capacity region đủ nhưng zone còn lại có thể không nhận được traffic vì routing policy hoặc quota. Mô phỏng theo từng zone và kiểm tra cross-zone latency/cost.

### 14.6. Tin autoscaler sẽ cứu mọi tình huống

Provisioning, boot, warmup và quota có độ trễ. Pre-scale hoặc batch nhỏ nếu SLO không chịu được khoảng trống scale-out.

### 14.7. Coi deployment command thành công là batch khỏe

Command exit 0 không chứng minh target đã nhận đúng release, app healthy hoặc SLO ổn định. Cần runtime version, load balancer health và application metric.

## 15. Runbook đánh giá tải trước từng batch

1. **Chụp baseline:** offered load, per-instance load/capacity, SLO và dependency metric.
2. **Chọn batch:** liệt kê target ID, zone, instance type và lý do chọn.
3. **Tính tải rời pool:** lấy traffic/job thực tế của đúng target, không chỉ nhân theo số máy.
4. **Mô hình phân phối:** xác định (w_i) theo load balancer, sticky session và capacity weight.
5. **Dự báo từng target:** tính (l'_i=l_i+w_iR_B) và utilization (u'_i=l'_i/c_i).
6. **Kiểm tra resource vector:** CPU, memory, network, disk, pool, queue và dependency.
7. **Kiểm tra dự phòng:** mô phỏng thêm một instance/zone lỗi nếu yêu cầu N+1/N-1.
8. **Pre-scale:** tạo thêm capacity nếu mô hình không đạt hoặc headroom quá thấp.
9. **Drain có kiểm soát:** ngừng request mới, cho in-flight traffic drain, theo dõi retry/session.
10. **Quan sát:** so sánh dự báo với metric thực tế và SLO.
11. **Gate:** tiếp tục, pause hoặc abort theo ngưỡng đã phê duyệt.
12. **Cập nhật mô hình:** dùng số đo batch hiện tại để tính lại batch tiếp theo.
13. **Ghi nhận:** lưu release ID, target list, baseline, dự báo, observed peak và quyết định.

### 15.1. Mẫu bảng capacity review

| Trường | Giá trị trước batch | Dự báo sau batch | Quan sát sau batch |
|---|---:|---:|---:|
| Healthy instances | … | … | … |
| Offered load (RPS/jobs/s) | … | … | … |
| Batch targets/load removed | … | … | … |
| Per-instance utilization p95/max | … | … | … |
| CPU throttling | … | … | … |
| Memory/GC/OOM | … | … | … |
| Network/disk saturation | … | … | … |
| DB connections/query rate | … | … | … |
| Queue depth/oldest age | … | … | … |
| p95/p99 latency | … | … | … |
| Error/retry rate | … | … | … |
| Business success | … | … | … |
| N+1/N-1 headroom | … | … | … |
| Decision/owner | … | … | … |

## 16. Bài thực hành: mô phỏng tải chuyển giao theo batch

Thực hiện trên staging hoặc load-test environment. Không drain production chỉ để hoàn thành bài lab.

1. **Chọn workload.** Dùng service có ít nhất 6 instance hoặc mô hình giả lập có capacity từng instance.
2. **Đo baseline.** Thu thập RPS/request mix, capacity tại SLO, per-instance utilization, latency, error, CPU/memory và dependency metrics.
3. **Tính mô hình đồng nhất.** Với (N) instance, tính utilization sau khi drain 1, 2 và 3 instance.
4. **Tính N+1.** Với từng batch, mô phỏng thêm một instance lỗi và kiểm tra target utilization.
5. **Mô hình heterogeneous.** Gán capacity khác nhau cho từng instance và phân phối tải theo routing weight.
6. **Chọn batch canary.** Chọn batch nhỏ nhất đại diện và xác định gate trước khi drain.
7. **Drain.** Loại một target khỏi nhận connection mới, quan sát in-flight request và tải trên các target còn lại.
8. **Kiểm tra skew.** So sánh traffic dự báo với traffic thực tế; xác định ảnh hưởng của sticky session/long-lived connection.
9. **Kiểm tra dependency.** Theo dõi DB pool, cache hit, broker lag và external quota.
10. **Thử batch tiếp theo.** Chỉ tiếp tục nếu capacity/SLO gate đạt; nếu không, pause và pre-scale/giảm batch.
11. **Khôi phục target.** Cập nhật, xác minh release/config, warm cache và đưa target trở lại pool theo admission gate.
12. **Đối chiếu.** So sánh dự báo, observed peak, SLO impact, rollout duration và chi phí.

Bảng kết quả:

| Kịch bản | Batch size | Utilization dự báo | Utilization thực tế p95/max | p99 | Error/retry | Dependency | Kết quả gate |
|---|---:|---:|---:|---:|---:|---|---|
| Baseline | 0 | … | … | … | … | … | … |
| Batch 1 | … | … | … | … | … | … | … |
| Batch 2 | … | … | … | … | … | … | … |
| Batch + 1 instance failure | … | … | … | … | … | … | … |
| Pre-scale rồi rollout | … | … | … | … | … | … | … |

**Tiêu chí hoàn thành:** người học tính được hệ số tải chuyển giao; phân biệt mô hình đồng nhất và mô hình theo từng instance; chọn batch theo utilization target và N+1; giải thích được chênh lệch giữa dự báo với traffic thực; nhận diện bottleneck dependency; và quyết định đúng lúc tiếp tục, pause hoặc tăng capacity.

## 17. Checklist trước khi chuyển tải

- [ ] Offered load và request mix đã được đo trong cửa sổ đại diện.
- [ ] Sustainable capacity được xác định tại ngưỡng SLO, không lấy peak benchmark.
- [ ] Per-instance load/capacity và routing weight đã được kiểm tra.
- [ ] Batch targets không làm mất quorum hoặc redundancy của failure domain.
- [ ] Utilization sau batch và sau lỗi bổ sung đã được mô phỏng.
- [ ] Headroom được kiểm tra cho CPU, memory, network, disk và connection pools.
- [ ] Database, cache, broker và external API còn capacity/quota.
- [ ] Session affinity, long-lived connection, in-flight request và drain window đã được tính.
- [ ] Retry/backoff, cache warmup và queue lag có guardrail.
- [ ] Autoscaler, quota, scale-out delay và scale-in protection đã được xác minh.
- [ ] Có capacity pre-scale hoặc phương án giảm batch nếu cần.
- [ ] Có warning/pause/abort threshold gắn với SLO và business metric.
- [ ] Có bake window và người có quyền cho phép batch tiếp theo.
- [ ] Release/config/schema tương thích trong giai đoạn nhiều version cùng chạy.
- [ ] Runtime version và application health được xác minh sau từng batch.
- [ ] Dự báo và số đo thực tế được lưu trong release record.

**Nguyên tắc vận hành:** batch size phải được chọn từ tải thực sự cần chuyển, năng lực của từng instance còn lại và headroom của toàn bộ đường request. Dùng công thức đồng nhất để ước lượng ban đầu, mô hình theo từng target để ra quyết định cuối, rồi xác minh bằng metric sau mỗi batch. Chỉ tiếp tục rollout khi các instance còn lại và dependency vẫn đáp ứng SLO, kể cả mức dự phòng sự cố mà service yêu cầu.
