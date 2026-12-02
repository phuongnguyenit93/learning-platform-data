# Theo dõi tỷ lệ lỗi, độ trễ, lưu lượng và mức bão hòa

Một dịch vụ có thể vẫn trả lời request nhưng chất lượng phục vụ đã suy giảm: lỗi tăng ở một endpoint, p95 latency kéo dài, traffic tăng vượt capacity hoặc CPU, memory, connection pool và queue gần chạm giới hạn. Nếu chỉ nhìn trạng thái Pod Ready hoặc một metric tổng, đội vận hành có thể phát hiện sự cố quá muộn hoặc không biết nguyên nhân nằm ở ứng dụng, hạ tầng hay dependency.

Bốn tín hiệu vàng (golden signals) — **tỷ lệ lỗi (errors), độ trễ (latency), lưu lượng (traffic) và mức bão hòa (saturation)** — giúp quan sát sức khỏe của dịch vụ theo góc nhìn người dùng và khả năng chịu tải. Bài học này thuộc chương **Quan sát và phân tích** của DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, module so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro. Người học sẽ định nghĩa và đo bốn tín hiệu, xây dashboard/alert, diễn giải metric trong Kubernetes và dùng chúng làm gate khi rollout hoặc rollback.

## 1. Bốn tín hiệu vàng trả lời bốn câu hỏi

| Tín hiệu | Câu hỏi | Ví dụ metric | Dấu hiệu bất thường |
| --- | --- | --- | --- |
| Errors | Bao nhiêu request hoặc tác vụ thất bại? | HTTP 5xx rate, failed job ratio, timeout rate | Error rate tăng, lỗi tập trung ở một route hoặc release |
| Latency | Mất bao lâu để hoàn thành request? | p50/p95/p99 request duration | p95/p99 tăng dù trung bình vẫn thấp |
| Traffic | Có bao nhiêu công việc đi vào hệ thống? | Requests/second, messages/second, bytes/second | Burst, thay đổi traffic mix hoặc request size tăng |
| Saturation | Tài nguyên hoặc dependency còn bao nhiêu khả năng tiếp nhận tải? | CPU, memory, disk I/O, connection pool, queue depth | Resource gần giới hạn, throttling, backlog và thời gian chờ tăng |

Các tín hiệu có quan hệ với nhau. Traffic tăng có thể làm saturation tăng; saturation tăng thường kéo latency lên; khi timeout hoặc queue hết capacity, errors tăng. Nhưng không phải lúc nào chúng cũng xuất hiện theo thứ tự đó. Một bug logic có thể làm error rate tăng khi CPU thấp; một dependency chậm có thể làm latency tăng trong khi traffic không đổi.

~~~text
Traffic tăng / workload thay đổi
              |
              v
     Saturation tăng dần
              |
              v
      Latency tăng cao
              |
              v
       Timeout / Errors
              |
              v
       SLO bị ảnh hưởng
~~~

Sơ đồ mô tả một chuỗi thường gặp khi thiếu capacity. Trong sự cố thực tế, hãy dùng metric, log và trace để xác định quan hệ nhân quả; đừng mặc định mọi lỗi đều do thiếu tài nguyên.

## 2. Định nghĩa metric trước khi xây dashboard

Metric chỉ có ý nghĩa khi biết chính xác nó đếm gì, mẫu số là gì, được tổng hợp theo khoảng thời gian nào và có bao gồm retry/health check hay không.

Một service HTTP nên xác định tối thiểu:

- Request được tính tại đâu: gateway, ingress, application handler hay downstream client?
- Request nào nằm trong mẫu số: tất cả request, chỉ request nghiệp vụ, hay request đủ điều kiện?
- Request bị client hủy có tính là lỗi không?
- 4xx do người dùng gửi sai có được tính vào service error budget không?
- Timeout ở gateway nhưng backend vẫn tiếp tục xử lý được ghi nhận thế nào?
- Retry được đếm thành request riêng hay gắn với operation gốc?
- Health check, synthetic probe và internal traffic có được tách khỏi traffic người dùng không?

Ví dụ, gateway có thể ghi nhận một request thành 504 do timeout, trong khi backend vẫn xử lý xong sau đó. Nếu application chỉ đếm response cuối cùng là 200, hai góc nhìn sẽ khác nhau. Nên đo cả trải nghiệm tại edge và kết quả xử lý bên trong, rồi liên kết bằng trace/correlation ID.

### Counter, gauge và histogram

| Kiểu metric | Ý nghĩa | Ví dụ | Cách phân tích |
| --- | --- | --- | --- |
| Counter | Chỉ tăng trong vòng đời process, có thể reset khi restart | Tổng request, tổng lỗi, tổng retry | Dùng rate/increase theo cửa sổ thời gian |
| Gauge | Giá trị tại thời điểm hiện tại, có thể tăng/giảm | CPU usage, memory, queue depth, active connections | Xem current value, trend, max/min và thời gian gần ngưỡng |
| Histogram | Phân phối quan sát được theo bucket và tổng/count | Request duration, processing duration | Tính percentile/quantile hoặc tỷ lệ vượt ngưỡng |
| Summary | Client-side quantile và count/sum tùy thư viện | Latency quantile cục bộ | Khó tổng hợp quantile chính xác giữa nhiều instance; ưu tiên histogram khi cần aggregate |

Không áp dụng rate() cho gauge như queue depth hoặc memory usage. Không cộng trực tiếp percentile đã tính riêng từng Pod để suy ra percentile toàn service. Với histogram, tổng hợp bucket trước rồi mới tính quantile.

## 3. Errors — tỷ lệ lỗi và cách phân loại

Error rate thường là số request lỗi chia cho tổng request trong cùng cửa sổ:

$$
\text{Error rate} =
\frac{\text{Failed requests}}{\text{Total requests}}
\times 100\%
$$

Ví dụ, trong 5 phút có 20.000 request và 100 request thất bại; error rate là 0,5%. Cần ghi rõ “failed” được định nghĩa thế nào. Một API có thể coi 5xx và timeout là lỗi dịch vụ; 4xx như validation error có thể là hành vi nghiệp vụ bình thường, nhưng 401/403 tăng đột biến sau deploy có thể chỉ ra lỗi auth/config.

### Phân loại lỗi hữu ích

| Nhóm | Ví dụ | Cách diễn giải |
| --- | --- | --- |
| Server errors | HTTP 500, 502, 503, 504 | Service hoặc dependency không xử lý được request |
| Client/business errors | HTTP 400, 404, 409, 422 | Có thể là request không hợp lệ hoặc kết quả nghiệp vụ dự kiến |
| Authentication/authorization | HTTP 401, 403 | Token, policy, identity hoặc cấu hình quyền có thể thay đổi |
| Timeout | Gateway timeout, DB timeout, client timeout | Cần xác định timeout xảy ra ở lớp nào và request còn chạy không |
| Dependency errors | DB connection failure, downstream 5xx, broker unavailable | Lỗi có thể lan truyền qua service |
| Background job failures | Job failed, retry, dead-letter | Không nhất thiết xuất hiện trong HTTP error rate |

Không gộp mọi 4xx vào error budget nếu người dùng có thể gửi dữ liệu không hợp lệ bình thường. Nhưng cũng không loại toàn bộ 4xx: ví dụ 401 tăng sau khi rotate key có thể là regression nghiêm trọng. Phân loại theo semantics endpoint và SLO.

### Tỷ lệ lỗi cần đi cùng số lượng tuyệt đối

Error rate 50% trên 2 request có thể chỉ là một lỗi thử nghiệm; error rate 0,1% trên 10 triệu request có thể là hàng nghìn người dùng bị ảnh hưởng. Dashboard nên hiển thị cả tỷ lệ, số lỗi và traffic mẫu số.

Với traffic thấp, dùng cửa sổ quan sát dài hơn hoặc ngưỡng số lượng tối thiểu để tránh alert do một request đơn lẻ. Với giao dịch trọng yếu như thanh toán, ngay cả một lỗi có thể cần cảnh báo nghiệp vụ riêng.

## 4. Latency — đo độ trễ đúng cách

Latency là thời gian từ một mốc bắt đầu tới mốc kết thúc đã định nghĩa. Có thể đo:

- End-to-end latency từ lúc gateway nhận request tới khi trả response.
- Application handler duration từ lúc vào handler tới lúc trả kết quả.
- Dependency latency cho database, Redis hoặc service được gọi.
- Queue wait time và processing duration cho tác vụ nền.
- Time-to-first-byte hoặc thời gian tải nội dung ở phía client nếu trải nghiệm cần đo ở browser/mobile.

Phải thống nhất ranh giới đo. Gateway latency bao gồm network và một số bước middleware; handler latency có thể không bao gồm thời gian chờ ở ingress hoặc load balancer.

### Vì sao cần percentile?

Trung bình (average) có thể che khuất nhóm request chậm. Giả sử 99 request hoàn tất trong 100 ms và một request mất 10 giây; trung bình khoảng 199 ms, nhưng một người dùng đã phải chờ 10 giây. Percentile thể hiện phần đuôi của phân phối:

| Chỉ số | Cách hiểu |
| --- | --- |
| p50 | 50% request hoàn tất trong thời gian này hoặc nhanh hơn; gần với trải nghiệm điển hình |
| p90 | 90% request hoàn tất trong thời gian này hoặc nhanh hơn |
| p95 | 95% request hoàn tất trong thời gian này hoặc nhanh hơn; thường hữu ích cho SLO |
| p99 | 99% request hoàn tất trong thời gian này hoặc nhanh hơn; phản ánh tail latency |
| Max | Request chậm nhất trong tập quan sát; nhạy với outlier và kích thước mẫu |

Không có percentile nào luôn đúng cho mọi sản phẩm. p95 phù hợp với nhiều API tương tác; p99 có thể quan trọng với luồng thanh toán hoặc dependency chain; batch job cần đo thời gian hoàn tất toàn job. Định nghĩa mục tiêu theo trải nghiệm và cam kết dịch vụ.

### Histogram và quantile

Với Prometheus histogram, metric duration thường có các chuỗi bucket, sum và count. Ví dụ:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Biểu thức minh họa p95 trên toàn bộ service. Metric name và label cần thay theo instrumentation thực tế. Histogram bucket phải đủ chi tiết quanh ngưỡng SLO; nếu bucket quá thưa, percentile chỉ là ước lượng thô.

Không lấy trung bình p95 của từng Pod. Hãy cộng bucket theo label cần giữ rồi tính quantile trên histogram đã tổng hợp.

## 5. Traffic — đo lượng tải và cấu trúc tải

Traffic không chỉ là requests per second (RPS). Một request đơn giản đọc cache có thể rẻ hơn rất nhiều so với request tạo đơn hàng gọi nhiều dependency.

Các góc nhìn traffic:

- Request rate theo service, route, method và status class.
- Throughput theo byte/giây và response size.
- Số request đồng thời và số kết nối đang mở.
- Message publish/consume rate của queue.
- Batch size, job arrival rate và số workflow bắt đầu.
- Traffic theo tenant group, region, client type hoặc release cohort.
- Tỷ lệ cache hit/miss và tỷ lệ request cần gọi downstream.

### Traffic mix quan trọng hơn một con số tổng

Nếu tổng RPS không đổi nhưng tỷ lệ request tạo báo cáo tăng từ 5% lên 40%, CPU và database có thể tăng mạnh. Dashboard nên tách các route hoặc workload class quan trọng, nhưng giới hạn số label để tránh cardinality cao.

| Workload class | Metric tải | Lý do tách |
| --- | --- | --- |
| Read API | RPS, cache hit ratio, response bytes | Chủ yếu tiêu thụ CPU/DB read/cache |
| Write API | RPS, transaction rate, conflict/retry | Tác động tới lock, WAL và consistency |
| Search/report | Concurrent queries, duration, bytes scanned | Có thể tiêu thụ nhiều CPU/I/O hơn request thông thường |
| Background worker | Jobs received/completed, processing rate | Backlog và thời gian hoàn tất ảnh hưởng SLA khác |
| External callback | Requests, retry, signature failures | Có thể tạo burst từ đối tác và cần rate limit riêng |

### So sánh traffic qua thời gian

Luôn so sánh với baseline cùng thời điểm/ngữ cảnh nếu traffic có tính chu kỳ. Ví dụ giờ cao điểm ngày thường khác ban đêm; ngày chạy payroll khác ngày bình thường. Dùng rate theo cửa sổ 1–5 phút cho dashboard vận hành và thêm cửa sổ dài hơn để nhìn xu hướng.

Không kết luận release gây lỗi chỉ vì traffic tăng đồng thời. Cần chuẩn hóa theo request mix, region, tenant cohort hoặc so sánh stable/candidate dưới tải tương đương.

## 6. Saturation — mức bão hòa của tài nguyên và dependency

Saturation cho biết một tài nguyên đang tiến gần giới hạn hoặc công việc phải chờ để được phục vụ. CPU 70% chưa chắc là bão hòa; nhưng CPU throttling cao, run queue dài và latency tăng có thể cho thấy container bị giới hạn CPU. Memory 80% có thể bình thường; memory tăng liên tục, GC pause và OOMKilled mới là dấu hiệu đáng chú ý.

### Các loại saturation

| Tài nguyên | Metric cần xem | Dấu hiệu bão hòa |
| --- | --- | --- |
| CPU | Usage, throttling, run queue, load | Throttling tăng, CPU gần limit, request chờ xử lý |
| Memory | Working set, RSS, heap, GC, OOM | Memory tăng liên tục, GC pause, OOMKilled/eviction |
| Disk/storage | IOPS, throughput, latency, queue depth, free space | I/O wait, disk latency tăng, dung lượng gần đầy |
| Network | Throughput, packet drop, retransmit, connection errors | Băng thông hoặc connection limit chạm ngưỡng |
| Database | Active connections, pool wait, lock wait, query latency, replication lag | Pool exhaustion, lock contention, query chậm |
| Cache | Connections, ops/sec, memory, evictions, hit ratio | Eviction tăng, latency hoặc cache miss tăng |
| Thread/worker pool | Active threads, pending tasks, queue length | Hết worker, task wait và timeout tăng |
| Message broker | Queue depth, consumer lag, in-flight, oldest age | Consumer không theo kịp producer |
| External API | Concurrency, rate limit, timeout, retry | 429/5xx tăng hoặc giới hạn quota bị chạm |

Saturation thường cần nhìn cả utilization và waiting. Một queue chờ dài là dấu hiệu tài nguyên không đáp ứng đủ tốc độ đến; một connection pool đầy cùng thời gian acquire tăng cho biết request phải chờ dù CPU có thể còn thấp.

### CPU throttling trong Kubernetes

Container CPU limit có thể khiến process bị throttled dù node còn CPU tổng. Theo dõi CPU usage cùng throttled periods/time. Nếu CPU usage thấp nhưng request latency cao, kiểm tra throttling, thread pool, lock và dependency thay vì chỉ tăng replica.

### Memory và OOM

Memory gần limit có thể kích hoạt OOM kill hoặc eviction. Quan sát working set, heap/GC, restart reason và memory growth theo thời gian. Nếu memory tăng theo số request hoặc số object được giữ, scale-out có thể làm tổng memory cluster tăng nhưng không sửa leak trong mỗi Pod.

## 7. RED và USE — hai cách tổ chức quan sát

RED và USE là hai khung bổ sung cho bốn tín hiệu vàng:

- **RED** cho service/request: Rate, Errors, Duration.
- **USE** cho resource: Utilization, Saturation, Errors.

| Khung | Thành phần | Câu hỏi |
| --- | --- | --- |
| RED | Rate | Service đang nhận bao nhiêu request? |
| RED | Errors | Bao nhiêu request thất bại? |
| RED | Duration | Request mất bao lâu? |
| USE | Utilization | Tài nguyên đang được dùng bao nhiêu phần trăm/thời gian? |
| USE | Saturation | Có công việc phải chờ hoặc bị xếp hàng không? |
| USE | Errors | Có lỗi phần cứng/driver/resource không? |

RED phù hợp để xây dashboard cho API hoặc worker; USE phù hợp khi điều tra node, disk, network, database và pool. Không cần ép mọi service vào một dashboard giống nhau; giữ bộ tín hiệu nhất quán nhưng chọn metric đặc thù theo workload.

## 8. SLI, SLO và error budget

Metric quan sát chỉ trở thành tiêu chí vận hành khi được gắn với mục tiêu dịch vụ.

- **SLI (Service Level Indicator):** phép đo chất lượng thực tế, ví dụ tỷ lệ request thành công hoặc tỷ lệ request hoàn tất dưới 300 ms.
- **SLO (Service Level Objective):** mục tiêu đặt cho SLI trong một cửa sổ, ví dụ 99,9% request thành công trong 30 ngày.
- **SLA (Service Level Agreement):** cam kết dịch vụ với khách hàng/đối tác, có thể gắn với điều khoản hỗ trợ hoặc bồi hoàn.
- **Error budget:** phần không đạt mục tiêu còn được phép trong cửa sổ SLO.

Ví dụ SLO:

| SLI | Mục tiêu minh họa | Cách đo |
| --- | --- | --- |
| Availability/success | 99,9% request nghiệp vụ thành công trong 30 ngày | Good requests / eligible requests |
| Latency | 95% request đủ điều kiện hoàn tất dưới 300 ms | Good latency events / eligible latency events |
| Async completion | 99% job hoàn tất trong 5 phút | Jobs completed within 5 min / eligible jobs |

Các con số chỉ là ví dụ. SLO thực tế cần dựa trên kỳ vọng người dùng, kiến trúc, baseline và chi phí đạt mục tiêu. Định nghĩa rõ request đủ điều kiện, loại trừ maintenance/synthetic nếu phù hợp và tránh loại trừ lỗi chỉ vì chúng bất tiện.

### Error budget

Nếu SLO availability là 99,9%, error budget tương ứng là 0,1% số request đủ điều kiện trong cửa sổ. Khi error budget tiêu thụ nhanh, nhóm có thể giảm tốc độ phát hành tính năng rủi ro, tăng kiểm thử hoặc tập trung xử lý reliability.

Không nên chỉ dùng uptime của Pod làm SLI. Pod Ready 99,99% nhưng người dùng không hoàn tất được checkout vì payment dependency lỗi thì service chưa đạt trải nghiệm mong muốn.

## 9. Instrumentation — đặt metric ở đúng ranh giới

Để đo bốn tín hiệu đáng tin cậy, instrument ở các lớp phù hợp:

1. **Edge/gateway:** request count, response status, end-to-end latency, route và upstream.
2. **Application:** handler duration, business result, exception class và dependency call.
3. **Runtime/container:** CPU, memory, GC, thread pool, restart và throttling.
4. **Dependency:** DB query/connection/lock, cache latency/hit, downstream API errors.
5. **Queue/worker:** publish, consume, completion, retry, lag và oldest message age.
6. **Client/synthetic:** trải nghiệm từ browser/mobile hoặc probe ngoài cluster.

Dùng OpenTelemetry hoặc instrumentation tương đương để tạo metric, trace và log có thể liên kết. Ghi service name, service version, environment, region và deployment/release identifier ở mức phù hợp. Không đưa token, email, raw user ID hoặc dữ liệu nhạy cảm vào telemetry.

### Metric naming và label

Tên metric cần thể hiện đơn vị:

- http_requests_total — counter, số request.
- http_request_duration_seconds — histogram, thời gian tính bằng giây.
- worker_jobs_completed_total — counter, số job hoàn tất.
- db_pool_connections_active — gauge, số connection đang hoạt động.
- process_resident_memory_bytes — gauge, memory theo byte.

Giữ label có cardinality hữu hạn như service, route template, method, status class, region, release. Tránh label có giá trị gần như duy nhất cho mỗi request như full URL chứa ID, request ID, user ID, order ID hoặc exception message.

## 10. Dashboard tổng quan cho một service

Một dashboard vận hành có thể chia thành các hàng:

| Hàng | Panel | Câu hỏi cần trả lời |
| --- | --- | --- |
| Service overview | Request rate, success/error rate, p50/p95/p99 | Người dùng đang thấy điều gì? |
| Traffic mix | RPS theo route/method/region | Tải đến từ đâu và workload nào tăng? |
| Saturation | CPU, throttling, memory, disk, network | Resource nào gần giới hạn? |
| Dependencies | DB pool wait, query latency, cache hit, downstream error | Nút thắt nằm ở đâu? |
| Kubernetes | Ready replicas, restarts, pending Pods, HPA, rollout status | Workload có đủ replica và ổn định không? |
| Async processing | Queue depth, oldest age, consumer lag, DLQ | Tác vụ nền có theo kịp không? |
| Release comparison | Stable/candidate metrics theo version | Release mới có regression không? |
| SLO/error budget | SLI hiện tại, burn rate, budget còn lại | Có đang tiêu thụ reliability budget quá nhanh? |

Dashboard nên bắt đầu bằng câu hỏi người trực cần trả lời, không phải liệt kê mọi metric có thể thu thập. Panel có link sang log/trace và runbook giúp giảm thời gian điều tra.

## 11. PromQL mẫu cho bốn tín hiệu

Các biểu thức dưới đây là ví dụ với tên metric giả định. Thay metric và label theo instrumentation thực tế; xác minh counter/gauge/histogram trước khi dùng trong production.

### Traffic — request rate

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Request rate theo route template:

~~~promql
sum by (route) (
  rate(http_requests_total[5m])
)
~~~

### Errors — tỷ lệ HTTP 5xx

~~~promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
clamp_min(sum(rate(http_requests_total[5m])), 0.001)
~~~

Nếu instrumentation dùng status_class hoặc label khác, điều chỉnh selector. Cần quyết định 4xx nào thuộc error SLI và có thể tách timeout/dependency failure thành nhóm riêng.

### Latency — p95 từ histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Latency trung bình từ histogram:

~~~promql
sum(rate(http_request_duration_seconds_sum[5m]))
/
clamp_min(sum(rate(http_request_duration_seconds_count[5m])), 0.001)
~~~

Average hữu ích để nhìn xu hướng tổng thể nhưng không thay percentile. Luôn giữ p95/p99 cho luồng có yêu cầu tail latency.

### Saturation — CPU usage theo container

Với metric container CPU phổ biến:

~~~promql
sum by (pod) (
  rate(container_cpu_usage_seconds_total{container!="",image!=""}[5m])
)
~~~

CPU usage so với CPU limit cần join đúng metric limit từ kube-state-metrics hoặc nguồn tương đương. Metric và label có thể khác theo cluster/runtime; tránh dùng một biểu thức không kiểm chứng làm alert.

### Saturation — memory working set

~~~promql
sum by (pod) (
  container_memory_working_set_bytes{container!="",image!=""}
)
~~~

### Saturation — connection pool pending

~~~promql
max by (service) (
  db_pool_pending_acquire
)
~~~

Nếu pending acquire tăng cùng với acquire latency và request latency, pool có thể đang thiếu capacity hoặc connection bị giữ quá lâu. Xem active/idle/max và database health trước khi chỉ tăng pool size.

## 12. Alerting theo triệu chứng và mức độ ảnh hưởng

Alert tốt cần cho biết người dùng hoặc SLO đang bị ảnh hưởng và gợi ý hướng điều tra. Không nên cảnh báo mọi metric vừa vượt một ngưỡng ngắn hạn.

Các alert có thể thiết kế:

- Error rate vượt ngưỡng trong cửa sổ liên tục và có đủ request volume.
- p95/p99 latency vượt SLO trong nhiều cửa sổ.
- Traffic tăng đột biến so với baseline và saturation tiến gần giới hạn.
- CPU throttling, memory pressure hoặc OOM restart tăng.
- Connection pool pending/acquire timeout kéo dài.
- Disk space hoặc queue storage gần giới hạn.
- Dependency latency/error tăng đồng thời với service latency.
- SLO burn rate cho thấy error budget sẽ bị tiêu thụ nhanh.

### Multi-window, multi-burn-rate

Để tránh alert theo một spike ngắn, có thể dùng nhiều cửa sổ thời gian và nhiều tốc độ tiêu thụ error budget. Ví dụ, một alert nghiêm trọng có thể yêu cầu burn rate cao ở cửa sổ ngắn và vẫn cao ở cửa sổ dài hơn; alert warning có thể dùng cửa sổ dài hơn với ngưỡng thấp hơn.

Không áp dụng một bộ burn-rate threshold cho mọi SLO mà không tính cửa sổ SLO, mức độ quan trọng và lưu lượng. Cấu hình cần được kiểm thử với dữ liệu lịch sử để cân bằng giữa phát hiện nhanh và noise.

### Alert cần có runbook

Mỗi alert nên có:

- Tên service, route, region và release liên quan.
- Metric, ngưỡng, cửa sổ và điều kiện kích hoạt.
- Mức độ ảnh hưởng và SLO bị đe dọa.
- Dashboard/trace/log cần mở đầu tiên.
- Các nguyên nhân thường gặp và bước kiểm tra an toàn.
- Người/nhóm sở hữu và điều kiện escalation.
- Hành động giảm tác động được phép như pause rollout, scale trong giới hạn hoặc route traffic.

Alert CPU trên 80% không đủ nếu không biết CPU thuộc node hay container, trong bao lâu, có throttling không và service có bị ảnh hưởng không.

## 13. Kubernetes: quan sát workload và node

Kubernetes cung cấp trạng thái workload và resource usage cơ bản; Prometheus/exporter hoặc nền tảng monitoring thường bổ sung lịch sử và metric chi tiết.

Một số lệnh kiểm tra nhanh:

~~~bash
kubectl get deploy,pods -n checkout -o wide
kubectl get hpa -n checkout
kubectl top pods -n checkout
kubectl top nodes
kubectl describe pod <pod-name> -n checkout
kubectl get events -n checkout --sort-by=.lastTimestamp
kubectl rollout status deployment/checkout-api -n checkout
~~~

Các lệnh trên giúp xem trạng thái hiện tại, không thay thế time series hoặc SLO dashboard. Lệnh kubectl top cần Metrics Server và thường không cung cấp lịch sử, p95 latency, request rate hay dependency saturation.

Khi điều tra Pod:

- Xem Ready condition, restart count và last termination reason.
- Kiểm tra CPU/memory request và limit.
- Kiểm tra OOMKilled, eviction, pending scheduling và probe failure.
- Xem HPA desired/current replicas và metric dùng để scale.
- Xem node pressure, disk pressure và topology placement.
- So sánh resource usage theo release và theo workload class.

Không tăng limit hoặc replica một cách máy móc. Nếu bottleneck ở database connection hoặc một partition Kafka, thêm Pod có thể không tăng throughput.

## 14. So sánh stable và candidate trong quá trình deployment

Bốn tín hiệu vàng là bằng chứng quan trọng khi triển khai Rolling Update, Blue-Green và Canary. Gắn metric với release/version giúp biết phiên bản mới có gây regression không.

| Tín hiệu | So sánh stable/candidate | Câu hỏi trước khi promote |
| --- | --- | --- |
| Errors | 5xx, timeout, business failure theo release | Candidate có error rate cao hơn baseline không? |
| Latency | p50/p95/p99 theo route và release | Candidate có tail latency xấu hơn không? |
| Traffic | Request volume, route mix, request size, cohort | Hai nhóm có tải đủ tương đương để so sánh không? |
| Saturation | CPU, memory, throttling, pool, queue và dependency | Candidate có tiêu thụ nhiều tài nguyên hơn hoặc gây tải lan truyền không? |

### Chuẩn hóa phép so sánh

Nếu candidate chỉ nhận 1% traffic và stable nhận 99%, so sánh tổng CPU hoặc tổng lỗi là không công bằng. Hãy xem rate trên mỗi request, latency distribution, error ratio và resource per request. Đảm bảo candidate nhận traffic có route/tenant mix đủ đại diện; nếu traffic quá ít, chưa thể kết luận chắc chắn.

### Promotion gate ví dụ

Một gate minh họa có thể yêu cầu:

- Không có lỗi nghiệp vụ nghiêm trọng hoặc vi phạm data correctness.
- Error rate candidate không vượt ngưỡng đã định và không xấu hơn stable quá mức cho phép.
- p95/p99 không vi phạm SLO.
- Saturation và dependency load còn trong headroom.
- Đủ request volume và thời gian quan sát.
- Không có DLQ/retry/queue lag bất thường nếu service có xử lý nền.

Ngưỡng cụ thể phải dựa trên baseline và SLO. Không promote chỉ vì tất cả Pod Ready; readiness không chứng minh chất lượng dưới tải production.

## 15. Các sai lầm khi diễn giải metric

| Sai lầm | Vì sao sai | Cách làm tốt hơn |
| --- | --- | --- |
| Chỉ nhìn average latency | Tail latency bị che khuất | Theo dõi p50/p95/p99 và phân phối |
| Chỉ nhìn CPU | Có thể nghẽn DB, network, lock hoặc pool khi CPU thấp | Theo dõi saturation ở từng dependency |
| Chỉ nhìn error count | Traffic thay đổi làm số tuyệt đối khó so sánh | Dùng error ratio và hiển thị denominator |
| Gộp mọi route | Endpoint hiếm nhưng quan trọng bị che bởi endpoint nhiều traffic | Tách route template/workload class quan trọng |
| Cộng p95 của từng Pod | Percentile không cộng/tổng hợp tuyến tính | Tổng hợp histogram bucket rồi tính quantile |
| Dùng rate() cho gauge | Giá trị biến thiên không phải counter tích lũy | Xem gauge trực tiếp, trend và threshold |
| Alert theo một spike | Dễ gây noise và alert fatigue | Dùng cửa sổ, persistence, burn rate và minimum traffic |
| Scale khi backlog tăng mà không kiểm tra dependency | Có thể làm DB hoặc API downstream quá tải hơn | Xác định bottleneck và capacity trước khi scale |
| Gắn user/request ID làm label | Cardinality tăng rất lớn, chi phí và hiệu năng monitoring tăng | Đưa ID vào trace/log có kiểm soát |
| So sánh release với traffic mix khác | Kết luận có thể bị lệch do workload | Chuẩn hóa theo route/cohort và so sánh cùng điều kiện |
| Chỉ nhìn metric tổng cluster | Một Pod/zone/tenant có thể lỗi riêng | Drill down theo instance, region, route và release |

## 16. Từ triệu chứng tới nguyên nhân: ví dụ điều tra

### Trường hợp A — Latency tăng, CPU thấp

Khả năng: database query chậm, connection pool pending, downstream timeout, lock contention hoặc network. Kiểm tra dependency latency, pool wait, DB lock, trace span và timeout theo từng lớp. Tăng CPU limit không giải quyết được nếu request đang chờ database.

### Trường hợp B — CPU throttling tăng sau deploy

Khả năng: release mới dùng nhiều CPU hơn, serialization/algorithm thay đổi hoặc request mix nặng hơn. So sánh CPU per request, throttled time, route mix và profile theo release. Có thể pause rollout hoặc tăng capacity tạm thời trong khi điều tra, nhưng cần tìm nguyên nhân gốc.

### Trường hợp C — Error rate tăng nhưng p95 không đổi

Khả năng: một nhánh request fail nhanh, auth/config sai hoặc business validation thay đổi. Tách lỗi theo status/error code, route, client version và release. Không dựa vào latency để kết luận service khỏe.

### Trường hợp D — Traffic ổn định, backlog và oldest age tăng

Khả năng: consumer throughput giảm, worker crash, dependency chậm hoặc message schema không tương thích. So sánh publish/completion rate, active consumer, processing duration, retry/DLQ và release version.

### Trường hợp E — Memory tăng dần sau mỗi rollout

Khả năng: cache không giới hạn, object retention hoặc leak. So sánh memory per Pod theo tuổi process, heap/GC, working set và số request đã xử lý. Restart có thể giảm tạm thời nhưng không sửa nguyên nhân.

## 17. Thực hành: đánh giá release Checkout API bằng bốn tín hiệu vàng

**Bối cảnh:** checkout-api v1 đang phục vụ production. Nhóm triển khai v2 bằng Canary, ban đầu gửi một phần traffic nhỏ tới candidate. Sau vài phút, dashboard cho thấy p95 latency tăng, CPU candidate cao hơn và 5xx có xu hướng tăng ở route tạo đơn.

### Phần A — Xác định SLI và baseline

1. Định nghĩa request đủ điều kiện và success/error cho checkout.
2. Ghi baseline request rate, 5xx ratio, p50/p95/p99 và CPU/memory/pool usage.
3. Chọn route nghiệp vụ quan trọng và loại trừ health check/internal traffic theo policy.
4. Xác định SLO và promotion gate trước khi tăng traffic.

### Phần B — Đọc bốn tín hiệu

1. Errors: so sánh 5xx/timeout và business failure giữa stable và candidate.
2. Latency: xem histogram p95/p99 theo route, không chỉ average.
3. Traffic: xác minh candidate nhận workload mix và request volume phù hợp.
4. Saturation: so sánh CPU throttling, memory, DB pool pending, query latency và downstream errors.
5. Kiểm tra log/trace của request lỗi để xác định span hoặc dependency gây chậm.

### Phần C — Ra quyết định

1. Nếu có lỗi dữ liệu hoặc giao dịch nghiêm trọng, dừng Canary và giảm traffic candidate ngay theo runbook.
2. Nếu latency tăng do DB pool exhaustion, xác minh tổng connection budget và tải database trước khi scale.
3. Nếu CPU per request tăng do code path mới, pause rollout và profile candidate.
4. Chỉ tiếp tục tăng traffic khi metric ổn định, đủ mẫu và mọi gate đạt.

### Phần D — Xác minh sau hành động

1. Xác nhận traffic candidate đã dừng hoặc tăng theo tỷ lệ được phê duyệt.
2. Theo dõi error rate, latency và saturation trở về baseline hoặc nằm trong ngưỡng.
3. Đối soát đơn hàng, payment/event và queue nếu có tác động nghiệp vụ.
4. Ghi release ID, thời điểm, metric trước/sau, quyết định promote/rollback và nguyên nhân.

### Phiếu ghi kết quả

| Hạng mục | Bằng chứng cần lưu |
| --- | --- |
| SLI/SLO | Định nghĩa good/bad event, cửa sổ và mục tiêu |
| Errors | Request count, error count/ratio, status và error code |
| Latency | p50/p95/p99 theo route và release |
| Traffic | RPS, route mix, request size và candidate share |
| Saturation | CPU/throttling, memory, DB pool, queue, disk/network |
| Dependencies | DB/query, cache, downstream latency/error |
| Release comparison | Stable/candidate, thời gian quan sát và mẫu |
| Decision | Promote, pause hay rollback; gate nào đạt/không đạt |
| Verification | SLO, data correctness và trạng thái sau hành động |

## 18. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành bài khi có thể:

1. Giải thích bốn tín hiệu errors, latency, traffic và saturation, cùng mối liên hệ giữa chúng.
2. Định nghĩa metric có mẫu số, cửa sổ đo và semantics rõ ràng.
3. Phân biệt counter, gauge, histogram và summary.
4. Đo error ratio, request rate, p95/p99 và saturation ở ứng dụng/dependency.
5. Giải thích vì sao average latency và CPU đơn lẻ không đủ để đánh giá sức khỏe.
6. Áp dụng RED và USE để tổ chức dashboard.
7. Xây SLI/SLO/error budget phù hợp với trải nghiệm nghiệp vụ.
8. Viết và kiểm tra PromQL cơ bản cho traffic, errors, latency và resource usage.
9. Thiết kế alert có cửa sổ, mức độ ảnh hưởng, owner và runbook.
10. So sánh stable/candidate dưới traffic mix phù hợp để quyết định promote, pause hoặc rollback.

Bốn tín hiệu vàng giúp đội vận hành nối trải nghiệm người dùng với năng lực của hệ thống: errors cho biết request có thành công không, latency cho biết người dùng phải chờ bao lâu, traffic cho biết hệ thống đang nhận tải gì và saturation cho biết còn bao nhiêu headroom. Khi định nghĩa metric rõ ràng, quan sát theo route/release và gắn với SLO, nhóm có thể phát hiện regression sớm và đưa ra quyết định triển khai dựa trên bằng chứng.
