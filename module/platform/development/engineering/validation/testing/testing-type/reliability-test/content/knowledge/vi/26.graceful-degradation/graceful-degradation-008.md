# Khôi phục dần lưu lượng và tránh dồn tải ngay khi dịch vụ hồi phục

## Mục tiêu bài học

Khi một dịch vụ vừa thoát khỏi sự cố, việc mở toàn bộ lưu lượng ngay lập tức có thể khiến dịch vụ suy sụp lần nữa. Trong thời gian outage, request có thể đã tích lũy ở queue, client có thể đang retry, cache có thể rỗng, connection pool có thể chưa được làm nóng và autoscaler có thể chưa bổ sung đủ capacity. Một đợt traffic spike ngay sau recovery có thể tạo ra thundering herd, làm cạn connection, tăng latency, kích hoạt retry dây chuyền hoặc gây lỗi ở dependency phía sau.

Khôi phục dần lưu lượng (gradual traffic restoration) là quá trình đưa tải trở lại theo từng bước có kiểm soát. Mỗi bước chỉ mở rộng khi dịch vụ và dependency chứng minh có đủ capacity, các SLI nằm trong ngưỡng và backlog đang giảm theo kế hoạch. Nếu tín hiệu xấu đi, hệ thống phải có khả năng giữ nguyên mức tải, giảm tải hoặc quay lại trạng thái degraded.

Sau bài học, bạn có thể:

- Giải thích vì sao traffic spike sau outage có thể gây sự cố thứ cấp.
- Phân biệt service health, readiness, capacity readiness và business recovery.
- Thiết kế các giai đoạn khôi phục với gate, owner và stop condition.
- Tăng traffic theo tỷ lệ, tenant, region, partition hoặc workload class.
- Kiểm soát retry, queue drain, cache warm-up và connection ramp-up.
- Dùng canary, rate limit, concurrency limit và backpressure để giới hạn blast radius.
- Đo goodput, latency, error budget, saturation và recovery time.
- Thực hiện kiểm thử phục hồi lặp lại và lưu bằng chứng cho từng bước.

## 1. Vì sao không nên mở toàn bộ lưu lượng ngay khi dịch vụ sống lại?

Một health endpoint trả OK chỉ chứng minh một số điều kiện cơ bản tại thời điểm kiểm tra. Nó không chứng minh dịch vụ có thể xử lý toàn bộ traffic, dependency đã ổn định hoặc dữ liệu/cache đã được đồng bộ.

### 1.1. Tải tích lũy trong thời gian outage

Trong outage, các thành phần xung quanh có thể tích lũy công việc:

- Queue chứa message chưa xử lý.
- Client giữ request chờ hoặc retry request thất bại.
- Scheduler tích lũy job đến hạn.
- Batch processor dồn nhiều file hoặc partition chưa chạy.
- Webhook sender lên lịch gửi lại các event chưa được xác nhận.
- Cache miss tăng vì node restart hoặc dữ liệu bị eviction.
- Autoscaler cần thời gian tạo instance mới và làm nóng runtime.

Nếu các nguồn này cùng phát tải khi dịch vụ hồi phục, offered load có thể lớn hơn nhiều so với traffic bình thường.

### 1.2. Các dependency chưa chắc đã phục hồi đồng thời

Một dịch vụ có thể khởi động lại trước database, broker, identity provider, DNS hoặc dịch vụ downstream. Một số dependency có thể trả lời request nhưng vẫn đang đồng bộ replica, rebuild index hoặc khôi phục connection pool.

Khôi phục một service đơn lẻ mà không kiểm tra chuỗi dependency có thể chuyển sự cố sang thành phần tiếp theo.

### 1.3. Capacity lúc đầu thấp hơn steady state

Sau restart hoặc failover:

- Số instance healthy có thể thấp hơn bình thường.
- JIT compilation, class loading và cache local chưa ổn định.
- Connection pool chưa có đủ connection sẵn sàng.
- TLS handshake, DNS lookup và service discovery tạo thêm chi phí.
- Database buffer cache và query plan cache có thể lạnh.
- Replication hoặc background compaction còn tiêu thụ tài nguyên.
- Autoscaler chưa đạt desired replica count.

Do đó, capacity đo được trong trạng thái ổn định trước sự cố không nhất thiết là capacity có thể sử dụng ngay sau recovery.

### 1.4. Retry có thể khuếch đại tải

Khi dependency chậm, nhiều client timeout gần nhau và retry cùng thời điểm. Nếu retry không có backoff, jitter và budget, một request ban đầu có thể tạo nhiều attempt. Khi dịch vụ hồi phục, các attempt cũ cùng request mới dồn vào tạo một đỉnh tải.

### 1.5. Ví dụ về thundering herd

Giả sử một API bình thường nhận 2.000 request/giây. Trong outage 3 phút, client và queue tích lũy thêm 180.000 operation. Khi endpoint trở lại, nếu toàn bộ queue được mở và client retry đồng loạt, dịch vụ có thể nhận nhiều lần mức tải bình thường trong một khoảng ngắn.

Nếu database chỉ còn capacity dự phòng nhỏ, API có thể sống nhưng database sẽ quá tải. Một lần recovery không có kiểm soát có thể tạo outage thứ hai dài hơn.

## 2. Phân biệt health, readiness và recovery

Không dùng một tín hiệu duy nhất để quyết định mở traffic.

| Trạng thái | Câu hỏi | Ví dụ bằng chứng |
|---|---|---|
| Process alive | Process còn chạy không? | Liveness probe, process heartbeat |
| Service healthy | Các chức năng cơ bản có phản hồi không? | Health check nội bộ, lỗi nghiêm trọng |
| Dependency ready | Dependency bắt buộc có thể phục vụ thao tác đại diện không? | Query test, broker metadata, identity validation |
| Capacity ready | Có đủ tài nguyên để nhận thêm tải không? | Headroom CPU, memory, pool, queue và concurrency |
| Data ready | Dữ liệu và replica đã ở trạng thái có thể dùng không? | Replication lag, consistency check, schema state |
| Business recovered | Luồng nghiệp vụ có hoàn tất đúng và đúng hạn không? | Goodput, invariant, error rate và latency |

### 2.1. Liveness không phải readiness

Liveness trả lời process có cần được khởi động lại hay không. Nếu dependency ngoài tạm thời lỗi, process có thể vẫn sống và có thể tự phục hồi; restart liên tục có thể làm tăng tải và xóa trạng thái hữu ích.

Readiness quyết định instance có nên nhận traffic mới không. Instance có thể alive nhưng chưa ready vì cache warm-up chưa xong, dependency chưa đồng bộ hoặc capacity chưa đủ.

### 2.2. Capacity readiness

Capacity readiness phải xét cả ứng dụng lẫn dependency. Ví dụ, API instance có CPU thấp nhưng database connection pool đã gần cạn thì không nên mở rộng traffic.

Một gate có thể kiểm tra:

- Healthy instance count và desired replica count.
- CPU, memory, GC pause và thread pool saturation.
- Database active/pending connection và query latency.
- Broker publish/consume rate, lag và partition health.
- Dependency error rate và p95/p99 latency.
- Cache hit ratio, warm-up progress và eviction.
- Rate limit, concurrency limit và queue depth.

### 2.3. Business recovery

Business recovery cần xác nhận operation hoàn tất đúng. Một API trả HTTP 200 nhưng ghi dữ liệu sai, xử lý message trùng hoặc bỏ sót transaction không phải đã phục hồi đầy đủ.

Định nghĩa SLI theo logical operation và kiểm tra invariant dữ liệu trước khi nâng mức traffic.

## 3. Mô hình khôi phục theo giai đoạn

Chia recovery thành các giai đoạn giúp giới hạn rủi ro và tạo điểm đánh giá rõ ràng. Tên và tỷ lệ ở đây là ví dụ; cần điều chỉnh theo capacity, SLO và mức criticality của dịch vụ.

### 3.1. Giai đoạn 0 — cô lập và xác nhận an toàn

Mục tiêu là ngăn tải mới đi vào một hệ thống chưa chứng minh được khả năng phục vụ.

- Giữ traffic ở mức degraded, maintenance hoặc failover route đã định.
- Xác minh nguyên nhân outage đã được xử lý hoặc đã có mitigation.
- Xác minh database, broker, identity, network và storage ở trạng thái phù hợp.
- Kiểm tra data integrity, replication lag và các operation đang ở trạng thái chưa rõ.
- Xác minh stop switch và rollback route hoạt động.
- Xác định recovery lead, service owner và người theo dõi dependency.

Không mở traffic chỉ vì alert đã clear. Cần có bằng chứng về nguyên nhân và trạng thái hiện tại.

### 3.2. Giai đoạn 1 — smoke traffic có giới hạn

Cho một tập nhỏ request tổng hợp hoặc traffic canary đi qua luồng thực tế.

Kiểm tra:

- Authentication và authorization.
- Read/write path đại diện.
- Database transaction và broker interaction.
- Cache behavior.
- Metric, log, trace và alert.
- Không tạo duplicate side effect.

Traffic smoke phải nhỏ, có thể nhận diện và có dữ liệu test an toàn. Nếu smoke test tạo side effect nghiệp vụ, phải có cách cleanup hoặc reconciliation.

### 3.3. Giai đoạn 2 — canary traffic

Mở một tỷ lệ traffic nhỏ hoặc một nhóm tenant/region có thể cô lập. Theo dõi một khoảng thời gian đủ dài để quan sát p95/p99 latency, error rate và các tác động tích lũy.

Chỉ tăng tỷ lệ khi:

- Goodput đạt mục tiêu.
- Error rate và latency nằm trong ngưỡng.
- Dependency có headroom.
- Queue/backlog không tăng ngoài dự kiến.
- Không có vi phạm consistency hoặc side effect trùng.
- Không có dấu hiệu retry amplification.

### 3.4. Giai đoạn 3 — mở rộng theo bậc

Tăng traffic theo các bước có thời gian quan sát ở giữa. Có thể mở rộng theo phần trăm, tenant, region, route hoặc workload class.

Mỗi bậc cần có:

- Target traffic share.
- Tốc độ tăng tối đa.
- Thời gian quan sát tối thiểu.
- Gate metric và owner phê duyệt.
- Ngưỡng dừng và hành động rollback.

Tránh tăng nhiều chiều cùng lúc. Nếu đồng thời tăng traffic, concurrency, consumer count và batch size, sẽ khó xác định thay đổi nào gây ra saturation.

### 3.5. Giai đoạn 4 — phục hồi đầy đủ và ổn định

Chỉ đưa traffic về mức bình thường khi service và dependency đã có headroom, backlog đang giảm, cache và runtime đã ổn định, dữ liệu đã đối soát và SLI đạt mục tiêu qua một khoảng quan sát phù hợp.

Sau khi traffic trở lại bình thường, tiếp tục theo dõi để phát hiện leak, queue growth, retry storm hoặc saturation xuất hiện muộn.

## 4. Chọn cách chia traffic

Không phải dịch vụ nào cũng có thể chia theo phần trăm request. Chọn đơn vị ramp-up sao cho có thể kiểm soát blast radius và giữ tính nhất quán nghiệp vụ.

### 4.1. Theo phần trăm traffic

Dùng weighted routing hoặc load balancer để chuyển dần một tỷ lệ request tới service vừa phục hồi.

Ưu điểm:

- Dễ quan sát tỷ lệ traffic.
- Có thể tăng/giảm nhanh.
- Phù hợp với stateless service và canary deployment.

Hạn chế:

- Một user có thể đi qua nhiều phiên bản hoặc nhiều trạng thái khác nhau.
- Session affinity và cache locality có thể ảnh hưởng kết quả.
- Một số request có side effect không thể tùy tiện chuyển qua lại.

### 4.2. Theo tenant hoặc customer cohort

Mở traffic cho một nhóm tenant đã chọn. Cách này giúp giới hạn blast radius và quan sát hành vi theo nhóm.

Đảm bảo cohort có workload đại diện, không chỉ chọn tenant ít hoạt động. Kiểm tra quota, fairness và tránh một tenant lớn làm méo kết quả.

### 4.3. Theo region hoặc availability zone

Khôi phục một region hoặc zone trước, sau đó mở rộng. Cách này phù hợp khi lỗi nằm ở failure domain cụ thể.

Kiểm tra replication, data ownership, routing, cross-region latency và capacity của region nhận traffic. Không chuyển tải sang region dự phòng vượt quá headroom của nó.

### 4.4. Theo route hoặc workload class

Có thể mở read-only traffic trước, sau đó mới mở write hoặc các operation có side effect. Cũng có thể ưu tiên API critical path và trì hoãn batch không khẩn cấp.

Không chỉ dựa trên HTTP method. Một GET có thể gọi downstream gây tải lớn; một POST có thể là thao tác idempotent và có thể khôi phục an toàn. Phân loại theo semantics nghiệp vụ.

### 4.5. Theo partition hoặc shard

Với hệ thống phân vùng, khôi phục từng partition/shard có thể giảm tải tập trung. Cần giữ ordering, ownership và routing đúng; không để hai consumer cùng xử lý một partition trong thời gian chuyển quyền nếu semantics không hỗ trợ.

## 5. Gate trước mỗi lần tăng traffic

Một gate tốt kết hợp metric kỹ thuật, metric nghiệp vụ và điều kiện dữ liệu. Không tăng traffic chỉ vì một metric riêng lẻ tốt.

### 5.1. Gate về lỗi và latency

- Error rate nằm dưới ngưỡng trong cửa sổ quan sát.
- p95/p99 latency không tăng nhanh qua từng bậc.
- Timeout và retry rate không tăng theo cấp số nhân.
- Không xuất hiện lỗi mới ở dependency hoặc downstream.

### 5.2. Gate về capacity

- CPU, memory, GC và thread pool còn headroom.
- Database connection pool có idle capacity và pending borrower thấp.
- Query latency và lock wait ổn định.
- Broker, cache và storage chưa chạm quota.
- Autoscaler đã có đủ replica hoặc có kế hoạch tăng capacity trước khi tăng tải.

### 5.3. Gate về dữ liệu

- Replication lag nằm trong giới hạn.
- Không có transaction chưa rõ kết quả vượt quá ngưỡng.
- Queue consumer không bỏ sót hoặc xử lý trùng.
- Cache invalidation và version state được đồng bộ.
- Invariant nghiệp vụ và reconciliation không báo sai lệch.

### 5.4. Gate về vận hành

- Dashboard và alert đang hoạt động.
- Có owner quan sát trong toàn bộ ramp window.
- Stop switch và traffic rollback đã được thử.
- Không có deployment hoặc maintenance chồng lấn làm nhiễu kết quả.
- Runbook và communication channel sẵn sàng.

### 5.5. Dùng nhiều cửa sổ thời gian

Một spike lỗi ngắn có thể không phản ánh xu hướng; một cửa sổ quá dài có thể che giấu sự cố đang tiến triển. Dùng cửa sổ ngắn để phát hiện spike và cửa sổ dài hơn để đánh giá ổn định.

Điều kiện tăng tải có thể yêu cầu tất cả gate đạt liên tục trong một khoảng thời gian, không chỉ một lần scrape.

## 6. Kiểm soát retry và client reconnect

Client retry là một nguồn tải lớn ngay sau recovery. Cần khôi phục retry behavior cùng với traffic routing.

### 6.1. Exponential backoff và jitter

Retry nên tăng khoảng chờ giữa các lần thử và thêm jitter để client không đồng loạt retry. Có giới hạn attempt và tổng retry budget theo operation.

Không retry vô hạn các lỗi không thể khắc phục như validation error, authorization denial hoặc request không idempotent.

### 6.2. Retry budget

Đặt ngân sách retry theo tỷ lệ hoặc số attempt trên mỗi logical request. Khi budget cạn, trả lỗi có kiểm soát hoặc đưa công việc vào queue phù hợp.

Retry budget cần được tính xuyên qua các lớp. Nếu API gateway, service A và service B đều retry ba lần, một request ban đầu có thể tạo ra nhiều lần gọi downstream.

### 6.3. Reconnect ramp-up

Sau khi endpoint phục hồi, không để mọi client tạo connection đồng thời. Dùng reconnect backoff, jitter, giới hạn connection attempt và connection pool warm-up theo từng nhóm instance.

Theo dõi:

- New connection rate.
- TLS handshake rate và failure.
- DNS/service discovery query rate.
- Connection pool active/idle/pending.
- Authentication/token refresh rate.

### 6.4. Circuit breaker half-open

Half-open probe phải giới hạn. Nếu tất cả client cùng thử lại khi breaker chuyển half-open, dependency vừa hồi phục có thể bị dồn tải.

Dùng một số probe nhỏ, có timeout và chỉ mở rộng sau khi kết quả ổn định. Breaker không nên tự chuyển sang closed chỉ dựa vào một phản hồi thành công.

## 7. Drain queue và backlog có kiểm soát

Queue backlog cần được xử lý theo capacity thực tế và độ ưu tiên nghiệp vụ. Drain toàn bộ ngay lập tức có thể cạnh tranh tài nguyên với traffic mới.

### 7.1. Đo backlog

Theo dõi:

- Queue depth và tuổi message cũ nhất.
- Arrival rate và completion rate.
- Consumer lag theo partition.
- Retry và dead-letter rate.
- Processing latency và goodput.
- Số consumer healthy và concurrency hiện tại.

Nếu arrival rate lớn hơn completion rate, backlog tiếp tục tăng. Nếu completion rate chỉ vừa bằng arrival rate, backlog cũ không được giải quyết.

### 7.2. Ưu tiên công việc

Phân nhóm:

- Critical transaction hoặc công việc có deadline.
- Event cần cập nhật trạng thái nghiệp vụ.
- Notification có thể gửi chậm.
- Analytics hoặc batch có thể trì hoãn.
- Retry/DLQ cần điều tra riêng.

Không bỏ qua message cũ chỉ để làm queue depth giảm. Thứ tự, fairness và deadline phải được tính trong policy.

### 7.3. Ramp consumer concurrency

Tăng số consumer hoặc concurrency theo bậc, quan sát DB pool, broker partition, downstream và processing latency. Thêm consumer không luôn làm throughput tăng; có thể chỉ làm tăng lock contention, connection pressure hoặc duplicate processing nếu ownership sai.

### 7.4. Backpressure và pause/resume

Khi dependency chạm saturation, giảm consumer rate hoặc pause partition/queue theo khả năng broker. Resume từng nhóm khi downstream đủ capacity.

Backpressure phải truyền ngược tới producer hoặc ingress khi cần. Nếu chỉ dừng consumer mà producer tiếp tục gửi vô hạn, backlog và storage pressure vẫn tăng.

### 7.5. Tính thời gian drain

Ước lượng thời gian drain dựa trên backlog, completion rate và arrival rate:

\[
T_{drain} \approx \frac{B_0}{\mu-\lambda}
\]

Trong đó \(B_0\) là backlog ban đầu, \(\mu\) là completion rate và \(\lambda\) là arrival rate. Công thức chỉ có ý nghĩa khi \(\mu > \lambda\) và tốc độ tương đối ổn định.

Ví dụ, backlog 120.000 message, consumer hoàn tất 900 message/giây và traffic mới thêm 300 message/giây thì tốc độ giảm backlog là 600 message/giây; thời gian drain xấp xỉ 200 giây. Trong thực tế cần tính retry, partition skew, message size và dependency saturation.

## 8. Warm-up cache và runtime

Cache rỗng hoặc runtime lạnh có thể làm miss rate và latency tăng khi traffic trở lại.

### 8.1. Cache warm-up có giới hạn

- Xác định key nóng dựa trên dữ liệu truy cập thực tế.
- Warm-up theo batch nhỏ và concurrency giới hạn.
- Dùng TTL jitter để tránh nhiều key hết hạn cùng lúc.
- Ưu tiên key phục vụ critical path.
- Theo dõi cache hit ratio, eviction và backend QPS.
- Dừng hoặc giảm warm-up nếu source of truth quá tải.

Không nạp toàn bộ dataset nếu nó vượt cache capacity hoặc làm eviction key quan trọng.

### 8.2. Runtime warm-up

Với JVM hoặc runtime có JIT, cần thời gian để class loading, compilation và cache nội bộ ổn định. Theo dõi latency theo tuổi instance, GC, allocation và CPU.

Có thể gửi synthetic traffic có giới hạn trước khi đưa instance vào rotation. Synthetic request phải an toàn, có thể nhận diện và không tạo side effect ngoài dự kiến.

### 8.3. Connection pool warm-up

Không mở tối đa tất cả connection trên mọi instance cùng lúc. Tạo connection theo bậc, giới hạn handshake và kiểm tra database capacity. Giữ pool size phù hợp với tổng số instance, không chỉ từng process.

### 8.4. Autoscaler warm-up

Autoscaler cần thời gian tạo instance, tải image, mount secret, join service discovery và warm runtime. Đặt minimum replica hoặc capacity reservation phù hợp với recovery objective; tránh tăng traffic nhanh hơn tốc độ tăng capacity.

## 9. Điều phối traffic với canary và weighted routing

Canary là một cách thực hiện gradual restoration khi service có thể nhận một phần traffic độc lập.

### 9.1. Luồng điều phối

```mermaid
flowchart TD
    A[Dependency and service checks] --> B{Recovery gates pass?}
    B -->|No| C[Keep traffic restricted]
    B -->|Yes| D[Send small canary share]
    D --> E[Observe SLI, capacity and data]
    E --> F{All gates remain healthy?}
    F -->|No| G[Stop ramp and reduce or rollback]
    F -->|Yes| H{Target share reached?}
    H -->|No| I[Increase one step]
    I --> E
    H -->|Yes| J[Full traffic with continued watch]
```

### 9.2. Chọn canary cohort

Chọn cohort có đủ đại diện về:

- Request rate và payload size.
- Tenant/region mix.
- Read/write ratio.
- Dependency path.
- Các loại authentication và authorization.
- Message/event volume.

Một cohort quá nhỏ hoặc chỉ có read traffic không thể chứng minh write path đã phục hồi.

### 9.3. Giữ cohort nhất quán

Nếu request của cùng một operation đi qua nhiều phiên bản hoặc region, có thể tạo trạng thái khó đối soát. Dùng routing key, session affinity hoặc cohort assignment ổn định khi phù hợp.

Với operation có side effect, cần idempotency và trace ID để phát hiện retry/duplicate khi routing thay đổi.

### 9.4. Weighted routing không thay thế capacity gate

Chuyển 5% traffic vẫn có thể quá tải một dependency nếu cohort đó có payload lớn hoặc truy vấn đắt. Đo tải thực tế và dependency utilization, không suy ra capacity chỉ từ tỷ lệ phần trăm.

## 10. Stop condition, rollback và giảm tải

Recovery plan phải định nghĩa rõ khi nào dừng tăng tải và ai có quyền thực hiện.

### 10.1. Stop condition

Dừng ramp-up nếu có một trong các dấu hiệu:

- Goodput giảm hoặc không tăng tương ứng với offered load.
- p95/p99 latency vượt ngưỡng.
- Error/timeout/retry rate tăng nhanh.
- Database pending connection, lock wait hoặc query latency vượt giới hạn.
- Queue lag tăng thay vì giảm.
- Cache miss/fallback làm backend vượt budget.
- Replication lag hoặc data integrity violation.
- CPU, memory, GC hoặc thread pool saturation.
- Alert cho dependency hoặc downstream bắt đầu firing.

### 10.2. Rollback traffic

Rollback có thể là:

- Giảm weighted traffic về bậc trước.
- Chuyển tenant/region trở lại degraded route.
- Pause queue consumer hoặc batch.
- Hạ concurrency hoặc rate limit.
- Mở circuit breaker theo policy.
- Tạm ngừng workload không thiết yếu.

Rollback cần nhanh, quan sát được và không phụ thuộc vào thành phần đang lỗi. Thử đường rollback trước khi bắt đầu diễn tập.

### 10.3. Giữ dữ liệu và xử lý operation đang chạy

Giảm traffic không có nghĩa hủy tùy tiện mọi operation. Cần xác định request nào đang in-flight, transaction nào đã commit, message nào chưa ACK và job nào cần resume. Dùng idempotency, checkpoint và reconciliation để tránh mất hoặc lặp side effect.

### 10.4. Hysteresis để tránh dao động

Nếu điều kiện tăng/giảm traffic dùng cùng một ngưỡng, controller có thể liên tục bật/tắt khi metric dao động quanh ngưỡng. Dùng ngưỡng khác nhau cho scale-up và scale-down, cùng thời gian ổn định tối thiểu.

Không tăng lại ngay sau khi rollback. Yêu cầu một cửa sổ quan sát ổn định và xác nhận nguyên nhân trước khi thử lại.

## 11. SLI/SLO và goodput trong quá trình recovery

Recovery không chỉ là đưa RPS về mức cũ. Mục tiêu là khôi phục các logical operation đúng, đúng hạn và không vi phạm invariant.

### 11.1. SLI cần theo dõi

| SLI | Cách nhìn trong recovery |
|---|---|
| Goodput | Logical operation hoàn tất hợp lệ mỗi giây |
| Offered load | Request/operation được gửi tới hệ thống |
| Success/error rate | Tỷ lệ hoàn tất và lỗi theo loại |
| p95/p99 latency | Độ trễ của operation thành công và thất bại |
| Retry amplification | Số attempt trên mỗi logical operation |
| Queue age/lag | Tuổi backlog và tốc độ giảm |
| Dependency saturation | Mức sử dụng pool, CPU, storage, connection và quota |
| Cache hit ratio | Mức độ cache phục hồi theo workload |
| Data consistency | Duplicate, missing update và invariant violation |
| Recovery convergence | Thời gian các instance/region hội tụ về trạng thái ổn định |

### 11.2. Goodput và throughput

Throughput có thể tăng vì hệ thống đang retry nhiều lần cùng một message. Goodput chỉ tính logical operation hoàn tất đúng theo yêu cầu nghiệp vụ.

Ví dụ, 1.000 attempt/giây nhưng chỉ 700 operation duy nhất thành công tương ứng goodput 700 operation/giây. Trong recovery, theo dõi cả attempt và logical operation để nhận diện retry amplification.

### 11.3. Error budget trong recovery

SLO error budget giúp xác định mức rủi ro có thể chấp nhận, nhưng không nên dùng hết budget chỉ để đạt tốc độ phục hồi. Nếu ramp-up làm tăng lỗi vượt mục tiêu, giữ mức tải thấp hơn có thể giảm tổng thời gian ảnh hưởng người dùng.

### 11.4. Recovery objective

Đặt mục tiêu riêng cho:

- Thời gian đến khi service ready.
- Thời gian đến khi canary đạt SLI.
- Thời gian đến khi traffic phục hồi đầy đủ.
- Thời gian drain backlog.
- Thời gian data reconciliation hoàn tất.
- Thời gian dependency convergence.

Một service có thể nhận traffic mới trước khi backlog cũ được drain, nhưng phải bảo đảm hai luồng không cạnh tranh capacity ngoài giới hạn.

## 12. Thiết kế experiment kiểm thử gradual restoration

Một bài kiểm thử tốt có giả thuyết, baseline, fault, recovery stage, workload và stop condition rõ ràng.

### 12.1. Giả thuyết ví dụ

“Sau khi database phục hồi, nếu traffic và queue consumer được mở theo từng bậc, với retry budget và cache warm-up có giới hạn, goodput sẽ tăng ổn định trong khi p99 latency, database saturation và duplicate operation vẫn nằm trong SLO.”

### 12.2. Biến độc lập

- Traffic share mỗi bậc.
- Khoảng thời gian giữa các bậc.
- Consumer concurrency.
- Retry budget và backoff.
- Cache warm-up rate.
- Số instance và pool size.
- Workload mix và payload size.

Chỉ thay đổi một hoặc một nhóm biến có kiểm soát trong mỗi experiment để hiểu nguyên nhân.

### 12.3. Biến quan sát

- Goodput, offered load và retry amplification.
- p95/p99 latency và error rate.
- DB connection/pool/query saturation.
- Queue lag, oldest message age và drain rate.
- Cache hit/miss, warm-up progress và eviction.
- CPU, memory, GC và thread pool.
- Data integrity và side effect duplicate.

### 12.4. Kịch bản test mẫu

1. Chạy baseline với workload đại diện.
2. Tạo outage có kiểm soát ở service hoặc dependency trong môi trường test.
3. Giữ ingress/queue theo degraded policy và ghi nhận backlog.
4. Phục hồi dependency nhưng chưa mở toàn bộ traffic.
5. Chạy readiness, capacity và data gates.
6. Mở canary share nhỏ và quan sát.
7. Tăng từng bậc theo thời gian quan sát cố định.
8. Tăng consumer concurrency và warm-up theo budget riêng.
9. Dừng tăng khi đạt mục tiêu hoặc stop condition xuất hiện.
10. Đối soát backlog, dữ liệu và side effect sau khi traffic ổn định.

## 13. Ví dụ policy khôi phục theo bậc

```yaml
recovery:
  service: order-api
  initial_state: restricted
  gates:
    require_dependency_health: true
    require_data_reconciliation: true
    require_capacity_headroom: true
    max_p99_latency_ms: 450
    max_error_rate_percent: 1.0
    max_db_pool_pending: 5
    max_replication_lag_seconds: 2
  traffic_steps:
    - share_percent: 2
      observe_seconds: 120
    - share_percent: 10
      observe_seconds: 180
    - share_percent: 25
      observe_seconds: 300
    - share_percent: 50
      observe_seconds: 300
    - share_percent: 100
      observe_seconds: 600
  queue_drain:
    start_after_canary_pass: true
    initial_concurrency: 2
    max_concurrency: 12
    increase_step: 2
    require_backlog_decreasing: true
  retry:
    max_attempts: 3
    exponential_backoff: true
    jitter: true
    shared_retry_budget: true
  cache_warmup:
    enabled: true
    max_backend_qps: 200
    batch_size: 100
    concurrency: 2
  stop_if:
    - p99_latency_above_limit
    - error_rate_above_limit
    - db_pool_saturation
    - backlog_increasing
    - data_integrity_failure
```

Các giá trị chỉ minh họa. Policy thực tế cần lấy từ SLO, baseline, capacity test và business priority. Controller phải kiểm tra lại gate trước mỗi bậc; không chạy toàn bộ lịch nếu điều kiện đã thay đổi.

## 14. Ví dụ: phục hồi order service sau database outage

Giả sử Order API và consumer cùng phụ thuộc vào database. Trong outage, ingress giảm traffic, producer tiếp tục lưu message vào broker và consumer pause để tránh retry liên tục.

### 14.1. Trạng thái ban đầu

- Database vừa trở lại nhưng replica lag còn cao.
- API instance đã alive, nhưng connection pool mới khởi tạo.
- Queue backlog tăng.
- Cache order summary bị lạnh.
- Một số client đang retry request timeout.

### 14.2. Recovery theo thứ tự

1. Xác minh database primary/replica, transaction và replication lag.
2. Khôi phục một nhóm API instance và chạy read/write smoke test.
3. Mở canary traffic cho một cohort có giới hạn.
4. Quan sát goodput, p99 latency, DB pool pending và query latency.
5. Mở rộng API traffic từng bậc nếu các gate đạt.
6. Bật consumer với concurrency thấp, theo dõi backlog drain rate.
7. Tăng consumer concurrency khi DB còn headroom.
8. Warm cache theo key nóng với QPS budget.
9. Xử lý request retry và operation chưa rõ qua idempotency/reconciliation.
10. Đối soát order, inventory reservation và event phát ra.

### 14.3. Điều kiện dừng

Nếu DB pending connection tăng nhanh, p99 vượt SLO hoặc backlog không giảm, dừng tăng traffic. Giảm canary share hoặc consumer concurrency, giữ các luồng quan trọng theo policy và điều tra bottleneck.

### 14.4. Điều kiện hoàn tất

- Goodput của Order API ổn định ở mức mục tiêu.
- Queue backlog giảm và oldest message age nằm trong recovery objective.
- Không có duplicate order hoặc inventory reservation.
- Database pool/query latency có headroom.
- Cache hit ratio và latency trở lại vùng baseline.
- Replication và data reconciliation đạt tiêu chí.

## 15. Phục hồi theo dependency graph

Khi nhiều dịch vụ phụ thuộc lẫn nhau, cần khôi phục theo thứ tự phù hợp. Không mở traffic cho service upstream nếu downstream chưa có capacity.

Ví dụ một luồng:

```mermaid
flowchart LR
    A[Identity and configuration] --> B[Database and broker]
    B --> C[Core domain services]
    C --> D[API gateway and user traffic]
    B --> E[Background consumers]
    E --> F[Search and analytics projections]
```

Sơ đồ chỉ minh họa một dependency order. Thực tế cần dựa trên dependency graph, ownership và failure mode. Một số read path có thể phục hồi độc lập với write path; một số consumer cần chờ schema hoặc source data hoàn tất.

### 15.1. Tránh phục hồi đồng loạt

Nếu tất cả service cùng reconnect, refresh config, tải cache và drain queue tại một thời điểm, shared dependency sẽ nhận burst lớn. Dùng recovery wave, jitter và quota theo service.

### 15.2. Capacity budget chung

Tính tổng tải từ:

- Traffic mới của người dùng.
- Retry từ client và service-to-service.
- Queue consumer.
- Cache warm-up.
- Health check và synthetic probe.
- Replication, compaction, backup hoặc recovery job.

Tất cả đều dùng chung CPU, network, connection và storage. Capacity budget phải tính cả tải phục hồi, không chỉ user traffic.

## 16. Thời gian quan sát và quyết định tăng tải

Khoảng quan sát cần đủ dài để thấy tác động của request duration, retry delay, cache TTL, queue processing và autoscaler. Một vài giây healthy không đủ cho workload có transaction dài hoặc background job.

Chọn observation window theo:

- p99 request duration và timeout.
- Retry backoff lớn nhất.
- Consumer processing time và visibility timeout.
- Cache refresh/TTL behavior.
- Autoscaler stabilization window.
- Replication lag và consistency check interval.

Nếu có sự kiện hiếm hoặc workload theo chu kỳ, cần lặp test hoặc giữ mức traffic thấp lâu hơn để quan sát.

## 17. Bằng chứng và báo cáo recovery

Mỗi recovery run cần có timeline liên kết fault, gate, traffic share và metric.

### 17.1. Metadata

- Run ID, service, build/config revision.
- Fault start/end và dependency bị ảnh hưởng.
- Recovery owner và approver.
- Traffic share theo từng stage.
- Consumer concurrency và queue pause/resume events.
- Cache warm-up rate và connection ramp-up.
- Stop/rollback event và lý do.

### 17.2. Metric

- Offered load và goodput theo stage.
- Error rate, p95/p99 latency và timeout.
- Retry attempts trên mỗi logical operation.
- Queue depth, oldest age, arrival/completion rate.
- DB pool active/idle/pending và query latency.
- Cache hit ratio, miss rate và backend QPS.
- CPU, memory, GC, thread pool và network.
- Replication lag và data integrity result.

### 17.3. Kết luận cần trả lời

- Mỗi gate có đạt trước khi tăng traffic không?
- Capacity nào giới hạn tốc độ phục hồi?
- Backlog có giảm trong khi traffic mới vẫn được phục vụ không?
- Có duplicate, missing operation hoặc consistency violation không?
- Có phải rollback hoặc giảm concurrency không?
- Recovery có nằm trong RTO/SLO mục tiêu không?
- Cần thay đổi ramp schedule, retry budget hoặc warm-up policy nào?

Không báo cáo chỉ “service green”. Ghi rõ traffic share, workload, thời gian quan sát và giới hạn của bằng chứng.

## 18. Những sai lầm thường gặp

- **Mở 100% traffic khi health check vừa xanh:** không chứng minh capacity hoặc dependency readiness.
- **Drain toàn bộ queue ngay lập tức:** có thể làm database và downstream quá tải.
- **Bỏ qua client retry:** request cũ dồn vào cùng request mới.
- **Warm cache không giới hạn:** backend bị quá tải trước khi user traffic tăng.
- **Tăng consumer concurrency quá nhanh:** làm cạn connection và tăng lock contention.
- **Chỉ nhìn CPU:** database pool, network, queue hoặc storage có thể đã bão hòa.
- **Tăng nhiều biến cùng lúc:** không xác định được nguyên nhân khi SLI xấu đi.
- **Dùng cohort không đại diện:** canary pass nhưng workload thật vẫn thất bại.
- **Không có stop switch:** không thể giảm tải nhanh khi recovery xấu đi.
- **Không tính tải background:** health probe, replication và recovery job cũng tiêu thụ capacity.
- **Đánh đồng throughput với goodput:** retry hoặc duplicate có thể làm throughput tăng giả.
- **Không kiểm tra dữ liệu sau recovery:** API thành công nhưng business state có thể sai.
- **Tăng traffic lại ngay sau rollback:** hệ thống chưa có thời gian ổn định và nguyên nhân chưa được xử lý.

## 19. Checklist hoàn thành

- [ ] Đã phân biệt liveness, readiness, capacity readiness và business recovery.
- [ ] Đã xác định dependency graph và thứ tự phục hồi.
- [ ] Có giai đoạn restricted, smoke, canary, staged ramp và full recovery.
- [ ] Mỗi stage có traffic target, observation window, gate và owner.
- [ ] Traffic được chia theo đơn vị phù hợp: percentage, tenant, region, route hoặc partition.
- [ ] Retry có backoff, jitter và shared budget.
- [ ] Reconnect, circuit breaker half-open và connection warm-up có giới hạn.
- [ ] Queue drain có concurrency cap, priority và backpressure.
- [ ] Cache warm-up có rate limit và theo dõi backend load.
- [ ] Capacity budget tính cả user traffic, retry, consumer, warm-up và recovery job.
- [ ] Stop condition và rollback đã được thử.
- [ ] Goodput, latency, error rate, backlog và data integrity được theo dõi.
- [ ] Có timeline và evidence cho từng traffic stage.
- [ ] Chỉ đánh dấu recovery hoàn tất sau khi service, dependency và business invariant ổn định.

Khôi phục dần lưu lượng giúp dịch vụ trở lại hoạt động theo capacity đã chứng minh. Bằng cách kiểm tra readiness và headroom trước mỗi bậc, giới hạn retry và backlog drain, làm nóng cache có kiểm soát, đồng thời theo dõi goodput cùng dữ liệu nghiệp vụ, đội vận hành có thể giảm nguy cơ tạo ra một outage thứ cấp ngay sau khi dịch vụ vừa hồi phục.
