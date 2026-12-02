# Ứng phó tăng tải đột biến và tải vượt dự báo

Một chiến dịch mở bán bắt đầu lúc 09:00. Đội vận hành dự báo cao điểm khoảng **700 giao dịch checkout/giây**, nhưng sau vài phút hệ thống ghi nhận **1.200 lượt checkout hợp lệ/giây**, kèm hàng trăm request retry. API còn trả một số phản hồi HTTP 200, song p99 latency tăng, connection pool của database cạn và hàng đợi xác nhận đơn tích tụ. Hệ thống có autoscaling, nhưng thêm pod không giải quyết được nút cổ chai ở database. Đội nên mở rộng công suất, giảm tải, giới hạn tốc độ, chuyển luồng, bật chế độ suy giảm hay tạm dừng nhận đơn?

Không có một động tác đúng cho mọi đợt tăng tải. Cần phân biệt **nhu cầu thực**, **số request do retry**, **khả năng chấp nhận**, **công suất hoàn tất**, **thành công nghiệp vụ** và **tác động đến từng nhóm người dùng**. Một phương án có thể làm CPU hạ xuống nhưng khiến hàng nghìn khách hàng bị HTTP 429. Một phương án khác có thể giúp tiếp nhận nhiều đơn hơn nhưng làm backlog, timeout và nguy cơ ghi trùng tăng mạnh.

Bài này thuộc chương **Sự cố hiệu năng** trong module **DEVOPS_INCIDENT_MANAGEMENT**. Mục tiêu không chỉ là tối ưu throughput mà còn xây dựng năng lực phát hiện, phân cấp severity, điều phối Incident Command, giảm thiểu và xác nhận khôi phục, truyền thông khẩn cấp, viết postmortem không đổ lỗi, cập nhật runbook và diễn tập ứng phó với tải vượt dự báo.

**Mục tiêu học tập:** Sau bài này, bạn có thể nhận diện traffic spike và capacity incident; phân tích dòng tải từ client đến dependency; đánh giá điểm nghẽn, mức ảnh hưởng và headroom; lựa chọn biện pháp load shedding, backpressure, admission control, cache, retry control, autoscaling hoặc chuyển tải; tổ chức trách nhiệm ứng phó và xác nhận phục hồi bằng kết quả nghiệp vụ thay vì chỉ nhìn CPU.

## 1. Phân biệt tăng tải đột biến với suy giảm năng lực phục vụ

Một đồ thị requests/second (RPS) tăng đột ngột có thể xuất phát từ những nguyên nhân rất khác:

| Tình huống | Điều quan sát được | Bản chất cần kiểm tra |
|---|---|---|
| **Nhu cầu hợp lệ tăng thật** | Người dùng vào trang bán hàng, thanh toán, tìm kiếm đồng loạt. | Mức tải được dự báo, tính thời vụ, khả năng phục vụ từng hành trình. |
| **Chiến dịch đã biết nhưng dự báo thiếu** | Tải thực vượt dự báo đỉnh, nhiều vùng hoặc phương thức cùng tăng. | Giả định dự báo, capacity đã đặt trước, giới hạn downstream. |
| **Retry storm** | HTTP attempts tăng nhanh hơn số giao dịch/người dùng duy nhất. | Timeout, retry policy, backoff, jitter, idempotency, amplification. |
| **Batch/job chạy cùng giờ cao điểm** | Tải database, queue hoặc IO tăng dù lượng người dùng không tăng tương ứng. | Lịch batch, mức ưu tiên, resource isolation. |
| **Traffic bất thường/bot** | Request pattern khác thường, phân phối IP/client và endpoint thay đổi. | Phân tích an ninh được ủy quyền; tránh chặn nhầm người thật. |
| **Năng lực phục vụ giảm** | RPS hoàn tất giảm dù nhu cầu bằng trước; latency/queue tăng. | Dependency chậm, DB pool, GC, deploy lỗi, quota hoặc vùng hạ tầng suy giảm. |
| **Sai lệch telemetry** | RPS tăng/giảm vì instrumentation, thay đổi routing hoặc counter reset. | Nguồn, điểm đo, label, sample, ingestion delay. |

**Tăng tải không tự động là incident.** Nếu hệ thống đáp ứng SLO, kết quả nghiệp vụ và an toàn dữ liệu vẫn ổn, tăng tải có thể chỉ là một sự kiện kinh doanh thành công cần theo dõi. Ngược lại, **không cần RPS tăng** mới có capacity incident: cùng lượng người dùng nhưng dependency chậm hơn cũng đủ khiến hàng đợi tăng và giao dịch thất bại.

### Ba câu hỏi triage

1. **Tải đến có thật sự tăng không?** So logical operations và request attempts, xem phân đoạn và baseline.
2. **Năng lực phục vụ có còn đáp ứng không?** So accepted, completed, successful outcomes, latency, queue và saturation.
3. **Ai đang bị ảnh hưởng?** Luồng người dùng nào vượt deadline, bị từ chối, lỗi hoặc sai dữ liệu?

Từ “vượt dự báo” mô tả chênh lệch giữa nhu cầu thực và kế hoạch. Nó **không** tự xác định mức nghiêm trọng: severity phải dựa trên **ảnh hưởng và rủi ro hiện tại**, không chỉ dựa trên một con số tải cao hơn forecast.

## 2. Đo đúng các loại tải trước khi ra quyết định

Nếu một giao dịch checkout bị retry năm lần, hệ thống có thể ghi **năm HTTP requests** nhưng chỉ có **một nhu cầu mua hàng**. Dùng tổng requests để suy ra số người mua sẽ làm méo chẩn đoán.

| Chỉ số | Ý nghĩa | Điểm cần lưu ý |
|---|---|---|
| **Logical demand / unique operations** | Số thao tác nghiệp vụ người dùng thật sự muốn hoàn thành trong một khoảng. | Một checkout có nhiều attempt vẫn là một logical checkout; cần định danh an toàn. |
| **Offered load / ingress RPS** | Số request/attempt đến edge hoặc service. | Có thể gồm retry, bot, health check và traffic nội bộ. |
| **Admitted/accepted rate** | Số request/công việc vượt admission control để được xử lý. | Phải đo rejection tách riêng, không coi request bị chặn là thành công. |
| **Completion throughput** | Số yêu cầu/công việc hoàn thành mỗi giây, có thể gồm cả thành công và thất bại. | RPS hoàn tất cao có thể chủ yếu là lỗi trả nhanh. |
| **Goodput** | Số kết quả **nghiệp vụ đúng, duy nhất và hữu ích** hoàn tất mỗi giây. | Quan trọng hơn attempt RPS để đánh tác động. |
| **Rejection rate** | 429, 503, queue-full và các lần từ chối trước xử lý. | Load shedding có chủ đích vẫn có thể làm khách hàng thất bại. |
| **In-flight / active concurrency** | Công việc đang xử lý hoặc chờ kết thúc. | Tăng nhanh thường đi cùng latency và áp lực tài nguyên. |
| **Queue depth / oldest age** | Công việc đã nhận nhưng còn chờ, độ tuổi công việc lâu nhất. | Depth có thể giảm do drop; phải xem outcome và dead-letter. |
| **Latency p50/p95/p99** | Phân bố thời gian theo điểm đo đã xác định. | Request timeout/chưa hoàn tất có thể vắng mặt trong histogram. |
| **Errors và deadline misses** | Thất bại hoặc không kịp hoàn tất theo yêu cầu nghiệp vụ. | Ghi rõ tử số/mẫu số, client timeout, HTTP và business errors. |

### 2.1. Quan hệ dòng vào và dòng ra

Với một queue có phạm vi rõ, trong khoảng thời gian đo:

\[
\Delta Q = N_{\text{accepted}} - N_{\text{departed}}
\]

Đây là quan hệ bảo toàn số công việc **chỉ khi** đã hạch toán đầy đủ việc enqueue, dequeue, requeue, drop, cancellation và các luồng chuyển queue. Không thể lấy **ingress edge − completion app** để gọi ngay phần chênh là số request đang xếp hàng nếu hệ thống có rate limiting, nhiều nhánh hoặc retry.

Trong trạng thái ổn định, Little's Law có dạng:

\[
L = \lambda W
\]

Trong đó **L** là số công việc trung bình trong hệ thống, **λ** là throughput trung bình của dòng công việc ổn định, và **W** là thời gian trung bình ở trong hệ thống. Ví dụ hệ thống ổn định hoàn thành 800 request/s, thời gian trong hệ thống 0,25 s, thì số request đang ở trong hệ thống trung bình xấp xỉ **200**.

Nếu thời gian tăng lên 2 giây mà throughput vẫn thật sự duy trì 800/s trong trạng thái ổn định cùng điểm đo, concurrency trung bình tương ứng **1.600**. Con số này minh họa vì sao timeout/chờ lâu có thể làm cạn connection pool. **Không áp dụng Little's Law một cách máy móc** cho giai đoạn backlog đang tăng liên tục, tải biến động mạnh hoặc request bị mất khỏi hệ thống đo.

### 2.2. Hiệu năng có thể “cải thiện” giả

- Hệ thống bật circuit breaker trả 503 trong 20 ms: p95 của response hoàn tất giảm nhưng **goodput suy giảm**.
- Rate limit cắt 40% request: CPU giảm, queue giảm, nhưng **40% người dùng có thể không hoàn thành**.
- Phần lớn client bỏ trang: RPS giảm, latency trên nhóm còn ở lại tốt hơn, nhưng tác động kinh doanh tăng.
- Tắt monitoring hoặc đổi routing làm metric một vùng hết mẫu: **thiếu dữ liệu không phải phục hồi**.

Do đó một quyết định giảm thiểu cần có **bộ tiêu chí thành công đa chiều**, không phải “CPU dưới 70%” hoặc “p95 đã xanh”.

## 3. Nhu cầu, công suất và bottleneck thay đổi theo tầng

Một ứng dụng phân tán không có một con số “capacity = 1.000 RPS” dùng được cho mọi request. Chi phí một checkout có thể khác một trang đọc cache; mỗi logical checkout có thể gọi nhiều API, database, cache, payment provider và job nền.

~~~mermaid
flowchart LR
    C["Khách hàng / đối tác<br/>logical operations"] --> E["CDN / Edge / WAF<br/>offered load"]
    E --> G["Gateway / admission<br/>accepted load"]
    G --> A["Checkout app<br/>concurrency, CPU"]
    A --> D["Database<br/>pool, locks, IO"]
    A --> P["Payment provider<br/>quota, timeout"]
    A --> Q["Queue / order-worker<br/>backlog, age"]
    Q --> B["Business result<br/>đơn hàng đúng"]
    P --> B
    D --> B
    G --> R["429/503 có kiểm soát<br/>rejected demand"]
~~~

Một nút cổ chai tại **database** có thể khiến thêm pod checkout làm số connection tới DB tăng, tăng wait time và làm tình hình nặng hơn. Một limit phía **payment provider** có thể không tự tăng khi tăng số máy. Một **global quota** không nhất thiết bằng tổng quota theo vùng.

### Bảng xác định nút cổ chai

| Tầng | Dấu hiệu | Cần xác minh | Điều không nên mặc định |
|---|---|---|---|
| **Edge/CDN/WAF** | Rejection tăng, cache miss cao, request không tới app. | 429/403/5xx theo edge, legitimate traffic, cache hit và network. | Không có app error tức người dùng khỏe. |
| **API gateway** | Connection/in-flight cao, upstream timeout, queue admission. | Timeout budget, route, pool, rejected rate. | Scale app sẽ giải quyết lỗi gateway. |
| **Ứng dụng** | CPU, GC, thread pool, event loop lag, pod saturation. | CPU throttling, limit, profile, concurrency, error, traffic per pod. | CPU cao là root cause cuối cùng. |
| **Database** | Pool wait, lock time, slow queries, WAL/replica lag, IO saturation. | Active connections, query shape, transaction duration và consistency. | Tăng pool vô hạn sẽ tăng throughput DB. |
| **Cache** | Miss burst, stampede, eviction, memory pressure. | Hit rate, key distribution, TTL expiry, backend origin rate. | Bật cache cho mọi dữ liệu là an toàn. |
| **Queue/worker** | Depth, oldest age, retry/dead-letter tăng. | Enqueue/dequeue/completion, poison messages, worker budget. | Queue depth giảm nghĩa là kết quả đúng. |
| **Vendor/dependency** | Timeout/429/quota tại bên thứ ba. | Giới hạn hợp đồng, rate limit, trạng thái nhà cung cấp, retry. | Scale dịch vụ mình có thể vượt quota vendor. |
| **Kênh dữ liệu/telemetry** | Dashboard thiếu series hoặc thay đổi mẫu đột ngột. | Scrape lag, counter reset, route/label, sampling. | Metric trống là service hết lỗi. |

**Phân tích theo đường đi giao dịch** (client → gateway → app → DB/vendor → worker → kết quả nghiệp vụ) giúp thấy tác động dây chuyền. Nếu login khỏe nhưng checkout chậm, tập trung vào đường có tác động thay vì tìm “CPU cao nhất toàn cluster”.

## 4. Phân loại tăng tải: đã dự báo, vượt dự báo và bất thường

Trước khi chọn ứng phó, đặt tăng tải vào bối cảnh:

### 4.1. Tải cao đã lên kế hoạch

Ví dụ flash sale hoặc mở bán vé: đội đã biết giờ và khu vực tăng traffic. **Đầu ra chuẩn bị** nên có forecast theo logical transactions, mức peak, đường tải, dependency quotas, kế hoạch pre-scale, cache warm-up, load test và người trực on-call. Đây là phần reliability readiness, chưa phải một incident nếu dịch vụ vẫn ổn.

### 4.2. Tải vượt dự báo

Tải có thể vượt cả **biên dự báo cao** do hiệu ứng lan truyền mạng xã hội, một nhà bán hàng lớn gửi chiến dịch khác giờ, người dùng tự làm mới trang hoặc retry. Cần so **tải thật và forecast**, nhưng điều quyết định cần phản ứng khẩn cấp là **SLO/nghiệp vụ đang hoặc sắp bị vi phạm với rủi ro xác minh được**.

### 4.3. Tải không xuất phát từ người dùng hợp lệ

Một lượng request bất thường có thể do bot, crawl, lỗi tích hợp hoặc hành vi tấn công. Đội SRE nên phối hợp Security/Anti-abuse để phân tích **theo chính sách và quyền truy cập**, không tự chặn cả một quốc gia, ASN hay nhóm khách hàng khi chưa có căn cứ. Các biện pháp WAF/rate-limit cần cơ chế kiểm tra false positive và mở lại lưu lượng hợp lệ.

### 4.4. Năng lực suy giảm khiến tải bình thường trở nên “quá tải”

Một DB failover, connection leak hoặc deploy làm mỗi request tốn gấp đôi CPU có thể khiến hệ thống quá tải **không có sự kiện người dùng tăng**. Nếu chỉ dựa vào tiêu đề “traffic spike”, IC sẽ dễ bỏ qua nguyên nhân giảm công suất. Tách hai chiều trên dashboard: **demand** và **service capacity/goodput**.

## 5. Phát hiện và phân cấp severity theo tác động

Không có một ngưỡng chung kiểu “RPS cao hơn dự báo 30% là SEV1”. Mỗi dịch vụ có SLO, deadline và rủi ro khác nhau. Để quyết định declare incident, xem:

- **Tác động người dùng:** tỷ lệ thao tác không hoàn tất, quá hạn, bị từ chối hoặc sai dữ liệu.
- **Phạm vi:** vùng, tenant, endpoint, phương thức thanh toán, đối tác quan trọng.
- **Xu hướng:** error rate, p95/p99, backlog, rejected load và saturation đang tăng hay giảm.
- **Thời gian còn lại trước mất kiểm soát:** oldest queue age gần deadline, pool sắp cạn, quota vendor gần chạm.
- **Hệ quả dữ liệu và tài chính:** giao dịch trùng, trạng thái đơn không nhất quán, batch không kịp kỳ đối soát.
- **Khả năng giảm thiểu:** fallback, cách giới hạn tải, khả năng hoàn nguyên thay đổi, mức headroom còn thực.

### Tình huống và quyết định minh họa

| Quan sát | Hướng xử lý ban đầu | Lưu ý |
|---|---|---|
| Tải tăng 80%, latency/error vẫn trong SLO và goodput đáp ứng. | Theo dõi tăng cường, kiểm tra headroom; chưa nhất thiết incident. | Không dùng RPS cao làm bằng chứng suy giảm. |
| Checkout p99 tăng 10 lần, giao dịch quá deadline tăng rõ. | Triage tác động và declare/escalate theo policy. | Có thể nghiêm trọng dù HTTP 5xx thấp. |
| Database pool bão hòa, queue age tăng theo phút, giao dịch đang treo. | Kích hoạt Incident Command, giảm load và cô lập bottleneck. | Không chờ toàn bộ request timeout rồi mới xử lý. |
| Một vùng bị rate limit nặng, vùng khác khỏe. | Đánh severity theo vùng/nhóm bị ảnh hưởng. | Trung bình toàn hệ thống có thể che cohort nhỏ. |
| Một số giao dịch bị xử lý trùng trong retry storm. | Huy động quy trình rủi ro dữ liệu/thanh toán phù hợp. | Không chờ đủ sample để tính percentile. |

**Severity là quyết định có thể điều chỉnh** khi thấy phạm vi mới. IC phải tách “dự báo vượt” khỏi “tác động hiện tại” trong báo cáo để tránh phóng đại hoặc đánh giá thấp sự cố.

## 6. Chu trình triage khẩn cấp trong 10 phút đầu

Mười phút là **khung tổ chức minh họa**, không phải SLA bắt buộc. Với rủi ro nghiêm trọng, nhiều bước diễn ra đồng thời.

1. **Xác minh tín hiệu:** telemetry có hoạt động, metric cùng điểm đo, đủ mẫu và có so sánh với baseline/forecast không?
2. **Xác định người dùng bị ảnh hưởng:** logical checkout success, deadline miss, 429/503, client timeout, vùng và tenant.
3. **Tách tải thật khỏi retry:** bao nhiêu unique operations, bao nhiêu HTTP attempts, retries per operation?
4. **Tìm nút nghẽn đang giới hạn:** CPU throttling, thread pool, DB pool wait, queue age, vendor quota, edge rejection.
5. **Đánh dấu nguồn và tốc độ tăng:** dashboard, traces, deploy/change event, thời điểm bắt đầu ảnh hưởng và thời điểm phát hiện.
6. **Kích hoạt chỉ huy khi đủ ngưỡng:** chỉ định IC, Technical Lead, người sở hữu từng dependency, Communications Lead, Scribe và nhịp update.
7. **Chọn “stop the bleeding” an toàn:** giới hạn retry, cô lập batch, ưu tiên giao dịch trọng yếu, rollback thay đổi khi có căn cứ, load shed có kiểm soát.
8. **Đặt tiêu chí đo sau can thiệp:** goodput, rejected count, p95/p99, timeout, queue age, dữ liệu đúng.

### Phân vai Incident Command

| Vai trò | Trách nhiệm |
|---|---|
| **Incident Commander (IC)** | Chọn ưu tiên giữ ổn định trải nghiệm và tính toàn vẹn; phân công/ủy quyền, điều phối các can thiệp, đánh severity, quyết định state và nhịp truyền thông. |
| **Technical Lead** | Khoanh vùng bottleneck, đưa ra giả thuyết và kế hoạch giảm tải có bằng chứng, xác nhận hiệu quả và guard phục hồi. |
| **On-call/SME** | Thực hiện thay đổi theo quyền, cung cấp telemetry của app, DB, cache, queue, network và vendor. |
| **Capacity/platform owner** | Nắm autoscaling, quota, giới hạn vùng, chi phí/độ trễ scale, đường failover. |
| **Security/anti-abuse** | Phối hợp nếu có dấu hiệu traffic không hợp lệ; kiểm tra nguy cơ chặn nhầm. |
| **Communications Lead** | Thông báo tác động, workaround, giới hạn dịch vụ và mốc cập nhật tiếp theo theo policy. |
| **Scribe** | Ghi mốc tác động/phát hiện, trạng thái, giả thuyết, quyết định, hành động, kết quả, owner và nguồn evidence. |

Một người có thể kiêm vai trò trong đội nhỏ, nhưng mỗi quyết định thay đổi production vẫn cần **người chịu trách nhiệm rõ và người phê duyệt theo policy**. IC điều phối sự cố; IC không mặc nhiên được bỏ qua kiểm soát an toàn dữ liệu cho thay đổi DB hoặc payment.

## 7. Chọn biện pháp giảm thiểu theo bottleneck, không theo thói quen

| Biện pháp | Khi hữu ích | Rủi ro hoặc giới hạn | Kiểm chứng thành công |
|---|---|---|---|
| **Pre-scale/scale app** | CPU/worker app là nút cổ chai và downstream còn headroom. | Warm-up chậm; thêm connections làm DB quá tải; quotas. | Goodput tăng, app latency giảm, DB/vendor không xấu hơn. |
| **Giảm retry, backoff + jitter** | Attempts tăng nhanh hơn logical demand. | Retry giảm có thể khiến một số yêu cầu thất bại sớm hơn. | Attempts/logical operation giảm, tỷ lệ hoàn tất đúng hạn tăng. |
| **Admission control/rate limit** | Backend cần giới hạn tải để tránh sập hoàn toàn. | Người dùng bị từ chối, fairness và UX ảnh hưởng. | Rejection được công khai, ưu tiên nghiệp vụ được giữ, goodput ổn. |
| **Load shedding/graceful degradation** | Cần bảo vệ giao dịch cốt lõi bằng cách bỏ tính năng ít quan trọng. | Tính năng bị giảm không thể gọi là đã phục hồi đầy đủ. | Tác động ưu tiên được giảm và phạm vi suy giảm được ghi rõ. |
| **Backpressure/queue có giới hạn** | Công việc có thể chờ mà vẫn còn deadline và có cơ chế xử lý lại đúng. | Queue phình, chậm tích lũy, timeout, mất tính nhất quán. | Queue age, backlog và deadline misses trong giới hạn. |
| **Cache/CDN/stale fallback** | Đọc lặp, dữ liệu cho phép dùng cache và origin đang bão hòa. | Staleness, cache stampede, quyền truy cập, dữ liệu nhạy cảm. | Hit ratio tăng, origin load giảm, kết quả vẫn đúng policy. |
| **Tắt batch không thiết yếu** | Batch cạnh tranh CPU/IO/DB với checkout. | Tác vụ nền bị trễ, nguy cơ vi phạm hạn khác. | Interactive goodput tăng; backlog có owner và kế hoạch xử lý. |
| **Rollback feature/config** | Thay đổi gần đây làm tăng chi phí mỗi request hoặc retry. | Schema/compatibility, session, dữ liệu đang xử lý. | Metrics và kết quả nghiệp vụ cải thiện, không tạo lỗi thứ cấp. |
| **Chuyển vùng/đổi dependency** | Một vùng/vendor lỗi, nơi dự phòng đủ capacity. | Đổ tải vào vùng còn lại, consistency và quota. | Cả nhóm chuyển đi và nhóm tiếp nhận đạt tiêu chí. |
| **Tối ưu truy vấn/index nóng** | Query cụ thể gây lock/IO lớn và thay đổi có rủi ro thấp. | DDL/index build có thể làm DB nghẽn thêm. | Query latency/lock giảm, dữ liệu và tải tổng ổn. |

**Cùng một động tác có thể tạo hệ quả ngược** tùy bottleneck. Tăng thread pool có thể tăng throughput khi app thiếu worker; cũng có thể tạo thêm request đang chờ DB và đẩy p99 tệ hơn. Do đó không có “runbook scale 2× ngay” áp dụng cho mọi sự cố.

## 8. Admission control và load shedding: bảo vệ lõi mà không giấu tác động

Khi nhu cầu vượt công suất mà không thể scale ngay, một lựa chọn là **không nhận mọi request**. Từ chối có kiểm soát có thể tốt hơn để toàn bộ hệ thống treo, timeout rồi retry vô hạn. Tuy nhiên, việc từ chối vẫn là **tác động người dùng**, cần đo và truyền thông trung thực.

### 8.1. Admission control ở đúng nơi

- **Trước backend nặng:** giới hạn số request vào ứng dụng hoặc số job được enqueue khi queue gần đầy.
- **Theo concurrency:** giới hạn số tác vụ đồng thời để tránh làm cạn connection hoặc thread pool.
- **Theo dependency:** giới hạn riêng request tới vendor/DB bị quota, không áp global limit cho toàn bộ hệ thống nếu không cần.
- **Theo người dùng/tenant:** quản lý fairness để một đối tác retry quá nhiều không chiếm hết capacity chung.
- **Theo mức ưu tiên công việc:** giữ giao dịch tiền/dữ liệu thiết yếu trước những tác vụ báo cáo, gợi ý hoặc recompute không khẩn cấp.

### 8.2. Response và trải nghiệm

Khi từ chối có chủ đích, dùng outcome phù hợp với hợp đồng API và cơ chế retry của client: có thể là **429** nếu giới hạn tốc độ hoặc **503** nếu tạm không phục vụ. Nếu hỗ trợ **Retry-After**, phải bảo đảm giá trị có ý nghĩa với chính sách và không khiến mọi client retry **đồng thời**.

Không khuyên mọi client “retry ngay”: một burst thứ hai có thể làm hỏng giai đoạn hồi phục. Client và server cần thống nhất **deadline**, retry budget, exponential backoff với jitter và **idempotency** cho thao tác ghi.

### 8.3. Fairness không đồng nghĩa phân phối đều mù quáng

Một tenant có 10.000 logical operations và một tenant có 10 operations không nhất thiết phải được cấp cùng 10 requests/s. Chính sách có thể dựa trên hợp đồng, mức ưu tiên nghiệp vụ và tính công bằng, nhưng phải được **định nghĩa trước, giải thích được và có cơ chế bảo vệ nhóm dễ bị ảnh hưởng**. Trong incident, IC cần ghi rõ nếu một chính sách ưu tiên làm thay đổi phạm vi tác động.

### 8.4. Không coi hệ thống khỏe chỉ vì load shedding thành công

Ví dụ 1.000 logical checkout/s đi vào, chỉ 750/s được nhận và hoàn tất, 250/s bị từ chối. Backend có thể ổn, nhưng **25% nhu cầu hợp lệ chưa được phục vụ**. Đây là trạng thái **giảm thiểu một phần**, chưa tự đủ điều kiện RESOLVED cho toàn bộ checkout.

## 9. Retry, timeout, circuit breaker và bulkhead

Tải thực có thể tự khuếch đại khi lỗi bắt đầu:

~~~mermaid
flowchart TD
    A["Dependency phản hồi chậm"] --> B["Timeout / deadline miss"]
    B --> C["Client và service retry"]
    C --> D["Attempt rate tăng vượt logical demand"]
    D --> E["Pool, queue và dependency quá tải"]
    E --> A
    E --> F["Goodput giảm; tác động lan rộng"]
    G["Retry budget + jitter + deadline"] -.-> C
    H["Circuit breaker / bulkhead"] -.-> E
~~~

### Biện pháp kiểm soát

1. **Giới hạn retry theo ngân sách:** một logical operation có số lần thử tối đa và tổng deadline; tránh mỗi tầng tự retry nhiều lần làm phép nhân attempts.
2. **Exponential backoff với jitter:** giảm đồng bộ retry khi cả nghìn client cùng gặp lỗi; tuân thủ hợp đồng API và Retry-After.
3. **Deadline truyền qua các tầng:** một thao tác có 3 giây không thể cho mỗi trong năm dependency chờ 3 giây cộng dồn.
4. **Circuit breaker:** tạm dừng gọi dependency đang lỗi sau điều kiện hợp lệ, giúp bảo vệ pool và trả kết quả suy giảm có chủ đích.
5. **Bulkhead/concurrency isolation:** không để một dependency lỗi chiếm hết worker hoặc connection dùng cho các luồng khác.
6. **Idempotency và dedup của thao tác ghi:** request retry không tạo đơn/thu tiền trùng; xử lý trạng thái “không biết đã thành công chưa” theo giao thức nghiệp vụ.
7. **Theo dõi tỷ lệ attempt/logical operation:** khi retry giảm mà logical success tăng, đó mới là dấu hiệu giảm tải có giá trị.

**Fail fast không phải lúc nào cũng là recovery.** Circuit breaker có thể làm p95 response hoàn tất đẹp hơn nhưng tăng tỷ lệ lỗi. Cần đo **goodput và tỷ lệ thành công đúng hạn** của từng nhóm trước khi đánh tình trạng khỏe.

## 10. Autoscaling và mở rộng công suất: hiểu độ trễ và giới hạn

Autoscaling là công cụ quan trọng nhưng **không tạo ra công suất tức thời vô hạn**. Với HPA, KEDA, hệ thống cloud hoặc một autoscaler tự thiết kế, cần kiểm tra các yếu tố:

| Yếu tố | Câu hỏi |
|---|---|
| **Tín hiệu scale** | Scale theo CPU, queue, concurrency, requests hay một SLI có liên hệ thực với bottleneck? |
| **Độ trễ phát hiện** | Metric được thu thập, tổng hợp và ra quyết định sau bao lâu? |
| **Thời gian cấp tài nguyên** | Pod/node/VM cần bao lâu để tạo, pull image, khởi tạo, warm cache và sẵn sàng thật? |
| **Giới hạn scale** | Max replicas, node pool quota, IP, CPU/memory quota, license và vùng? |
| **Downstream headroom** | DB, cache, message broker, payment provider có chịu được thêm concurrency không? |
| **Scale-in** | Thu hẹp quá sớm có thể tạo dao động, mất cache ấm hoặc cắt in-flight work không? |
| **Dữ liệu và session** | Chuyển vùng/instance có yêu cầu sticky session, consistency, read replica lag không? |
| **Chi phí và chính sách** | Có ngân sách/đường phê duyệt scaling khẩn cấp; ai được quyền thay đổi giới hạn? |

### 10.1. Vì sao scale app có thể làm sự cố nặng hơn?

Giả sử database chịu được khoảng **650 giao dịch ghi/s** với query shape hiện tại, còn ứng dụng có thể mở rộng từ 5 lên 20 pod. Nếu mỗi pod mở thêm connection và gửi thêm truy vấn đồng thời, DB có thể tăng lock wait, timeouts và retry. App có nhiều pod hơn nhưng **goodput không vượt công suất của đường ghi**, thậm chí giảm.

Trong trường hợp đó, cần **giảm tác vụ không cốt lõi, giới hạn concurrency tới DB, kiểm soát retry và chờ/giãn công việc có thể trì hoãn**, đồng thời xem xét mở rộng/tối ưu DB khi đủ điều kiện an toàn.

### 10.2. Pre-scale cho lịch tăng tải đã biết

Nếu đã biết giờ mở bán, việc kích hoạt công suất trước giúp tránh cold start. Nhưng pre-scale chỉ có giá trị khi **load test đại diện cho phân bố request thật và phụ thuộc**. Một test chỉ gửi API đọc từ cache không chứng minh checkout ghi DB/payment sẽ chịu được cùng RPS.

### 10.3. Chuyển vùng không làm mất công việc

Khi điều phối traffic qua vùng dự phòng, cần kiểm tra **quota, consistency, phiên đang xử lý, idempotency và dữ liệu chậm đồng bộ**. Đừng tuyên bố tải vùng A đã giảm là thành công nếu vùng B bắt đầu timeout. Trên status page và trong recovery guard phải theo dõi **cả hai nhóm người dùng**.

## 11. Cache, CDN và bảo vệ backend nóng

Caching có thể giảm tải lớn đối với **nội dung đọc lặp lại**, nhưng không phải mọi dữ liệu đều được phép trả từ cache.

### Những biện pháp thường hữu ích

- **CDN/static caching:** tài nguyên tĩnh, ảnh, CSS/JS, nội dung công khai có chính sách TTL phù hợp.
- **Application cache:** kết quả đọc có thể chấp nhận độ cũ và được khóa theo tenant/quyền truy cập đúng.
- **Request coalescing/single flight:** khi một key hot bị miss, chỉ một lần gọi backend trong khi các request khác chờ kết quả.
- **TTL jitter:** tránh hàng loạt key hết hạn cùng thời điểm gây cache stampede.
- **Stale-while-revalidate:** chỉ cho những dữ liệu mà sản phẩm chấp nhận stale và chính sách an toàn cho phép.
- **Pre-warm hợp lý:** làm ấm cache/connection trước flash sale, tránh warm-up dồn tải vào DB lúc cao điểm.

### Rủi ro cần kiểm soát

Không cache bừa kết quả thanh toán cuối cùng, số dư, dữ liệu cá nhân hoặc thông tin cần consistency mạnh. Với giá bán/tồn kho, phải định nghĩa rõ độ cũ chấp nhận được để không bán vượt kho hoặc hiển thị sai giá. Cache key cần tách tenant/quyền truy cập; lỗi key có thể làm lộ dữ liệu giữa khách hàng.

**Cache hit rate tăng** chưa đủ chứng minh hồi phục nếu checkout vẫn không hoàn tất. Cần kiểm tra origin load, business outcome, consistency và tác động ở các đường **không cache được**.

## 12. Queue và backpressure: trì hoãn không có nghĩa giải quyết

Queue giúp hấp thụ burst khi **công việc có thể chờ** và có cơ chế xử lý bất đồng bộ đúng. Nhưng một queue không giới hạn sẽ đổi lỗi tức thời thành **nợ latency**.

Giả sử accepted vào queue trung bình 900 jobs/s còn worker chỉ hoàn tất 600 jobs/s trong một khoảng, và không có drop/requeue đáng kể. Backlog sẽ tăng khoảng **300 jobs/s**, tương đương **18.000 jobs sau một phút**. Nếu tốc độ không đổi, sau 10 phút backlog tăng khoảng **180.000 jobs**. Đây là phép tính minh họa trong giả định dòng vào/ra nhất quán.

### Cần đo nhiều hơn queue depth

| Tín hiệu | Tại sao quan trọng? |
|---|---|
| **Enqueue/accepted rate** | Bao nhiêu công việc được nhận và hứa sẽ xử lý? |
| **Completion throughput** | Bao nhiêu công việc thực sự hoàn tất đúng? |
| **Oldest message age / lag** | Công việc lâu nhất sắp hoặc đã vượt deadline chưa? |
| **Retry/dead-letter/drop** | Queue có “giảm” vì loại bỏ hoặc thất bại công việc không? |
| **Idempotency/dedup** | Một giao dịch có bị xử lý/thu tiền hai lần không? |
| **Deadline và quyền ưu tiên** | Công việc nào cần kết quả ngay, công việc nào có thể trì hoãn? |
| **Drain time estimate** | Với throughput dư hiện tại, cần bao lâu để xử lý tồn đọng? Giả định có ổn định không? |

### Công thức ước lượng thời gian xả backlog

Nếu backlog hiện có **Q** công việc, tốc độ hoàn tất bình quân **μ**, tốc độ công việc mới được chấp nhận **λ**, và trong giai đoạn này **μ > λ**, thì:

\[
T_{\text{drain}} \approx \frac{Q}{\mu-\lambda}
\]

Ví dụ Q = 30.000 jobs, worker hoàn tất 900 jobs/s, công việc mới chấp nhận 600 jobs/s, tốc độ xử lý phần tồn ròng 300 jobs/s; thời gian xả theo mô hình đơn giản khoảng **100 giây**. Công thức **không đúng khi** tốc độ biến động, công việc có chi phí khác nhau, retry, dead-letter hoặc thay đổi mức ưu tiên. Trong incident, dùng nó như một **ước lượng có nêu giả định**, không hứa ETA cứng với khách hàng.

Để xác nhận phục hồi, không chỉ đợi queue depth về 0. Cần kiểm tra **kết quả nghiệp vụ cuối**, số giao dịch lỗi/thiếu/ghi trùng và các task bị chuyển dead-letter hoặc bị hủy.

## 13. Forecast, headroom và kế hoạch cho sự kiện đã biết

Với sự kiện marketing, mở bán hoặc batch cuối tháng, forecast nên dựa trên **logical operations, mix request và công suất phụ thuộc**, không chỉ peak RPS năm trước.

### 13.1. Những đầu vào cần có

1. **Số người dùng/giao dịch dự kiến** theo giờ, khu vực và loại hành trình.
2. **Độ đồng thời (burstiness)**, không chỉ trung bình 5 phút; chiến dịch có thể có spike theo giây.
3. **Request fan-out:** một logical checkout tạo bao nhiêu HTTP calls, queries, payment calls và jobs?
4. **Retry và cache miss** trong tình huống dependency chậm.
5. **Capacity theo nút cổ chai:** app, DB, cache, broker, vendor quota, mạng, region.
6. **Headroom cho failover:** mất một vùng mà vùng còn lại vẫn chịu được tải dự kiến không?
7. **Độ trễ autoscaling/pre-warm**, thời gian bật quyền/giới hạn theo cloud/provider.
8. **SLO và ngưỡng giảm tải**, kế hoạch rollback, người được phê duyệt và nhịp thông báo.

### 13.2. Headroom không phải một tỷ lệ chung

Nếu công suất hiệu quả đã **kiểm chứng** là 1.000 logical checkouts/s cho cùng workload, còn forecast peak là 700/s, chênh lệch tuyệt đối là **300/s**, tức **30% của công suất** hoặc khoảng **42,9% so với nhu cầu forecast**. Cần ghi rõ mẫu số khi nói “headroom 30%”.

Nhưng công suất này có thể thay đổi nếu request mix nghiêng về thanh toán thẻ, cache miss tăng, provider giảm quota hoặc một vùng mất. **Capacity test phải đại diện cho tình huống xấu hợp lý**, không suy từ thông lượng của một luồng đọc nhẹ sang giao dịch ghi phức tạp.

### 13.3. Thực hành trước sự kiện

| Thời điểm chuẩn bị | Đầu ra |
|---|---|
| **Trước chiến dịch** | Forecast có low/base/high scenario, bottleneck map và capacity test theo user journey. |
| **Trước giờ cao điểm** | Pre-scale/warm-up, xác nhận quotas, dashboards, owner, rollback/admission-control policy. |
| **Trong sự kiện** | Theo dõi logical demand, goodput, saturation, rejection và SLO theo cohort; truyền thông rõ nhịp. |
| **Khi chạm guard** | Quyết định giảm tải, ưu tiên dịch vụ hoặc failover theo runbook; ghi owner và tác động. |
| **Sau sự kiện** | Đối chiếu forecast–actual, incident timeline, action items, test lại biện pháp và sửa giả định. |

## 14. Tình huống xuyên suốt: flash sale vượt dự báo checkout

**Bối cảnh giả định:** Hệ thống mở bán vé/đơn hàng lúc 09:00. Dự báo peak **700 logical checkout/s**. Trong load test trước sự kiện, đường ghi database ổn định ở khoảng **850 logical operations/s** cho request mix thử nghiệm. Ngày diễn ra, nhu cầu hợp lệ tăng tới **1.200 logical checkout/s**; client retry và request fan-out làm ingress attempts vượt nhu cầu logic. Các số liệu và mốc giờ là **ví dụ học tập**, không phải dữ liệu một hệ thống thực.

### 14.1. Dashboard cho thấy điều gì?

| Chỉ số | Bình thường trước chiến dịch | 09:06 — đang sự cố | Sau biện pháp đầu tiên |
|---|---:|---:|---:|
| **Logical checkout demand** | 400/s | 1.200/s | 1.200/s |
| **HTTP attempt ingress** | 450/s | 1.800/s | 1.300/s |
| **Admitted logical checkouts** | ~400/s | ~900/s | ~750/s |
| **Business goodput** | ~398/s | ~520/s | ~735/s |
| **Rejection/deferred demand** | Rất thấp | Tăng, cần phân loại | ~450/s chưa được nhận ngay |
| **p95 checkout trên request thành công** | 250 ms | 2.400 ms | 450 ms |
| **Client timeout / deadline miss** | Trong baseline | Tăng mạnh | Giảm rõ nhưng chưa hết |
| **Queue age** | Ổn định | Tăng liên tục | Bắt đầu chậm lại/giảm ở luồng ưu tiên |
| **Database pool wait** | Thấp | Cao | Giảm khi giới hạn concurrency |

**Giải thích:** Accepted logical operations khoảng 900/s **không có nghĩa 900 giao dịch/s hoàn thành**. Một phần bị treo hoặc thất bại, nên goodput chỉ khoảng 520/s. Sau admission control và giới hạn retry, hệ thống chỉ nhận ngay ~750/s nhưng hoàn thành hữu ích ~735/s: trải nghiệm của nhóm được nhận cải thiện, còn khoảng 450/s nhu cầu hợp lệ **chưa được phục vụ ngay**. Đây là **giảm tác động một phần**, chưa phải phục hồi toàn bộ.

Số **HTTP attempt ingress** khác logical demand do retry, các lệnh gọi phụ hoặc tác vụ kiểm tra, tùy điểm đo. Không dùng phép trừ trực tiếp giữa hai số này để suy ra số lượng request cụ thể đang nằm trong queue.

### 14.2. Timeline điều phối

| Thời gian (UTC+07:00) | Quan sát/quyết định | Đầu ra vận hành |
|---|---|---|
| **08:40** | Pre-scale checkout app và xác nhận trạng thái đợt mở bán; forecast 700/s. | Readiness checkpoint, on-call và kênh liên lạc. |
| **09:00** | Mở bán; logical demand tăng rất nhanh. | Ghi event campaign start, chưa tự gọi incident. |
| **09:02** | Checkout p95, deadline misses và queue age bắt đầu xấu. | **Impact start ước lượng**; cần xác minh cohort và điểm đo. |
| **09:04** | On-call nhận alert error-budget burn và queue age tăng. | DETECTED, link dashboard và ticket khách hàng. |
| **09:06** | 1.200 logical/s, 1.800 attempts/s, goodput ~520/s; DB pool wait tăng. | Xác nhận nhu cầu vượt forecast và bottleneck có thể ở DB. |
| **09:08** | IC declare SEV2 tạm theo ảnh hưởng, gọi DB/checkout/SRE, mở nhịp cập nhật. | Incident Command, phân quyền và phạm vi. |
| **09:12** | Trace cho thấy retry khuếch đại tải; DB query write chậm. | Hai giả thuyết có bằng chứng; chưa kết luận chỉ một nguyên nhân. |
| **09:16** | IC duyệt giới hạn retry, concurrency tới DB và tạm dừng batch báo cáo không thiết yếu. | Kế hoạch giảm thiểu có người thực hiện, khả năng đảo ngược và chỉ số kiểm chứng. |
| **09:21** | Goodput của traffic được nhận tăng, latency giảm, nhưng 450 logical checkout/s đang bị giới hạn/hoãn. | **Mitigated một phần**, vẫn có ảnh hưởng khách hàng. |
| **09:25** | Communications Lead thông báo một số giao dịch chưa được phục vụ ngay; không tuyên bố đã phục hồi. | Cập nhật trạng thái công khai trung thực. |
| **09:33** | Đội DB tối ưu truy vấn nóng và xác minh mở thêm capacity an toàn; scale bước nhỏ có giám sát. | Change đã duyệt, theo dõi lock/pool và tác động dữ liệu. |
| **09:42** | Goodput đáp ứng nhu cầu hiện tại trong các cohort trọng yếu, rejection về dải nền, backlog bắt đầu được xả. | Bằng chứng phục hồi khả năng phục vụ, tiếp tục kiểm tra queue và dữ liệu. |
| **09:48** | E2E checkout đạt, backlog tồn giảm về ngưỡng, đối soát không phát hiện ghi trùng/mất, vào Monitoring. | IC duyệt Monitoring, owner và cửa sổ ổn định minh họa 20 phút. |
| **10:08** | Qua 20 phút liên tục đủ mẫu, latency, goodput, timeout và rejection đều đạt ngưỡng; kiểm tra giao dịch đầu-cuối pass. | IC xác nhận **RESOLVED** theo phạm vi đã thống nhất. |
| **10:12** | Gửi thông báo phục hồi và hướng dẫn nếu khách còn thao tác chưa hoàn tất. | Thời điểm thông báo khác recovered_at. |
| **10:25** | Đóng điều phối; bàn giao theo dõi capacity và postmortem. | CLOSED, action items còn được quản lý. |

### 14.3. Vì sao không chọn một động tác “scale tất cả”?

App đã được pre-scale. Lúc 09:06, **DB pool wait tăng** và giao dịch ghi chậm; tăng app replicas có thể làm thêm nhiều connection/truy vấn đồng thời. Đội cần:

1. **Dập retry amplification** để tải attempts không tự nhân lên.
2. **Giới hạn concurrency/admission** bảo vệ DB và luồng checkout ưu tiên.
3. **Giảm workload nền không cốt lõi** cạnh tranh tài nguyên.
4. **Tối ưu/mở rộng đúng bottleneck** có guard dữ liệu và theo dõi sau từng bước.
5. **Khôi phục phục vụ nhóm đang bị từ chối**, xử lý backlog và kiểm tra tính đúng của giao dịch.

Scale không phải sai; sai là scale **không xem downstream limit** và bỏ qua rủi ro data consistency.

### 14.4. Phân biệt mitigation và recovery

Từ 09:21, latency của nhóm được chấp nhận tốt lên và database bớt nghẽn. Tuy nhiên, một phần lớn nhu cầu hợp lệ **chưa hoàn tất**, nên chỉ có thể công bố **đang giảm tác động**. Đến 09:42, hệ thống bắt đầu đáp ứng nhu cầu hiện tại; tới 09:48 đã kiểm tra backlog và dữ liệu để vào Monitoring; 10:08 mới có **quyết định Resolved** sau cửa sổ ổn định.

Trong ví dụ, khoảng từ impact start 09:02 đến recovered 10:08 là **66 phút** theo định nghĩa phục hồi đã chọn. Detection delay 09:02–09:04 là **2 phút**; từ detect đến declare là **4 phút**. Không gọi 10:25 là mốc kết thúc ảnh hưởng chỉ vì đó là giờ Closed.

Mốc hồi phục chính xác trong thực tế có thể khác mốc IC xác nhận nếu telemetry chứng minh ảnh hưởng đã kết thúc trước đó. Hãy lưu **impact end theo evidence**, **recovered decision time**, **public update** và **closed** tách biệt, ghi ước lượng/hiệu chỉnh có audit.

## 15. Truyền thông trong sự cố quá tải

Khách hàng không cần nghe mọi metric CPU/RPS, nhưng cần biết **dịch vụ nào chậm, giao dịch nào bị từ chối, có nên retry và khi nào có cập nhật tiếp**. Tuyệt đối không khuyến khích retry liên tục khi backend đang bão hòa.

### Mẫu thông báo ban đầu

> **09:10 — Đang điều tra.** Do lượng yêu cầu tăng mạnh, một phần người dùng đang gặp tình trạng checkout chậm hoặc không hoàn tất. Đội kỹ thuật đang xác định phạm vi ảnh hưởng và áp dụng biện pháp bảo vệ giao dịch. Nếu thao tác chưa có kết quả, vui lòng kiểm tra trạng thái đơn trước khi thử lại. Chúng tôi sẽ cập nhật lúc 09:25.

### Mẫu thông báo khi đang giới hạn tải

> **09:25 — Đang giảm tác động.** Chúng tôi đã điều chỉnh cách tiếp nhận và xử lý yêu cầu để hạn chế lỗi lan rộng. Tốc độ phản hồi đã cải thiện cho những giao dịch được nhận, nhưng một số yêu cầu vẫn có thể phải chờ hoặc bị từ chối tạm thời. Đội ngũ tiếp tục tăng khả năng phục vụ và đối soát các giao dịch; cập nhật tiếp lúc 09:40.

### Mẫu thông báo theo dõi

> **09:49 — Đang theo dõi.** Lượng giao dịch hiện được xử lý ổn định trở lại, các hạn chế tiếp nhận đã được nới phù hợp. Chúng tôi đang tiếp tục kiểm tra giao dịch đầu-cuối, hàng đợi và tính đúng của đơn đã xử lý trước khi xác nhận phục hồi đầy đủ.

### Mẫu thông báo đã phục hồi

> **10:12 — Đã xác nhận phục hồi.** Dịch vụ checkout được xác minh ổn định từ 10:08 sau khi đội kỹ thuật điều chỉnh kiểm soát tải và xử lý tồn đọng. Các giao dịch đầu-cuối, độ trễ và dữ liệu liên quan đã được kiểm tra theo tiêu chí phục hồi. Chúng tôi tiếp tục đánh giá đợt tăng tải để cải thiện năng lực phục vụ.

**Trạng thái load shedding phải được nói đúng:** “Backend hoạt động ổn định” không có nghĩa “mọi người dùng đã giao dịch thành công” khi vẫn còn 429/503 đáng kể. Nếu có hàng đợi khách hàng hoặc cơ chế giữ chỗ, cần nêu **cách kiểm tra trạng thái** để tránh tạo thêm retry/đơn trùng.

## 16. Guard chuyển Monitoring và xác nhận Resolved

### 16.1. Điều kiện vào Monitoring

Thông thường chỉ nên chuyển sau khi:

- **Goodput của logical operations** đã tăng và đáp ứng mức nhu cầu cần phục vụ theo policy; tác động còn lại có phạm vi/owner rõ.
- Latency p95/p99 và deadline misses trên **nhóm bị ảnh hưởng** giảm về ngưỡng chấp nhận.
- Rejection/rate limit không còn gây suy giảm nghiêm trọng chưa được thông báo hoặc xử lý.
- Queue depth/oldest age và retries không còn tăng mất kiểm soát.
- Dependency, DB pool và quota không còn ở nguy cơ sập dây chuyền ngay.
- Có **monitoring plan**, owner, cửa sổ kiểm tra và điều kiện quay lại ứng phó.

Điều kiện cụ thể tùy loại dịch vụ. Một hệ thống hàng đợi chấp nhận công việc với deadline dài có thể vào Monitoring khi backlog đang giảm và có phương án hoàn tất an toàn; một checkout tương tác thời gian thực không thể gọi “đã ổn” nếu phần lớn khách hàng vẫn bị từ chối.

### 16.2. Bằng chứng để Resolved

| Nhóm kiểm tra | Bằng chứng cần có | Lỗi diễn giải cần tránh |
|---|---|---|
| **Business outcome** | Logical checkout hoàn thành đúng, không giao dịch trùng/mất. | HTTP 200 hoặc queue empty là đủ. |
| **Nhu cầu và công suất** | Offered/accepted/completed/goodput cân bằng trong ngưỡng, không còn hứa việc vượt sức. | RPS thấp vì khách bỏ đi được coi là phục hồi. |
| **Latency và errors** | p95/p99, client timeout, error/rejection theo đúng denominator và cohort. | Chỉ xem latency của response thành công. |
| **Tác động của load shedding** | Nhóm bị giới hạn trước đã có khả năng giao dịch lại hoặc có phương án phục hồi được chấp nhận. | CPU xanh trong khi 429 vẫn cao. |
| **Queue và dữ liệu** | Backlog/dead-letter/oldest age và đối soát đạt guard; pending work có kế hoạch rõ. | Depth giảm do drop nhưng dữ liệu sai. |
| **Downstream capacity** | DB/vendor/queue không còn cận ngưỡng nguy hiểm; thay đổi không gây quá tải ở vùng khác. | Chỉ nhìn app replicas tăng. |
| **Độ ổn định** | Đủ thời gian hoặc chu kỳ nghiệp vụ đại diện, telemetry và synthetic còn hoạt động. | Một điểm dữ liệu xanh hoặc traffic về 0. |
| **Chấp thuận** | Technical Lead/owner dữ liệu khi cần cung cấp evidence, IC ra quyết định Resolved. | Bot tự chuyển state khi một alert hết firing. |

Nếu tải lại tăng trong Monitoring, IC quay về RESPONDING theo tiêu chí, đánh severity lại và **reset cửa sổ ổn định** khi policy yêu cầu. Nếu đã Resolved rồi tái phát, ghi event mới và áp dụng chính sách reopen/new linked incident; không xóa mốc phục hồi cũ.

## 17. Runbook “tăng tải vượt dự báo” cho on-call

~~~text
1. VERIFY SIGNAL
   Xác nhận nguồn, dashboard, traffic mix, sample count và giờ bắt đầu.

2. MEASURE IMPACT
   Logical operations, user deadline misses, errors, rejected/429/503.

3. SEPARATE DEMAND FROM ATTEMPTS
   Unique operations vs retries, ingress vs accepted/completed/goodput.

4. IDENTIFY BOTTLENECK
   App CPU/thread pool, DB pool/lock/IO, cache, queue, vendor quota.

5. ESCALATE
   Severity theo impact; IC, Tech Lead, Comms, Scribe và dependency SMEs.

6. CONTAIN
   Hạn retry, pause batch, admission control, bảo vệ dữ liệu và core flow.

7. EVALUATE SCALE/FAILOVER
   Kiểm tra downstream headroom, cold start, quotas, consistency.

8. EXECUTE SAFELY
   Owner, approver, scope, reversal, expected metric và next check.

9. VERIFY EFFECT
   Goodput + p95/p99 + timeouts + rejection + oldest queue age.

10. RESTORE ALL USERS
    Nới kiểm soát tải theo capacity thực; xử lý backlog và đối soát.

11. MONITOR
    Cửa sổ, owner, cohort coverage, ngưỡng quay lại RESPONDING.

12. RESOLVE & LEARN
    IC xác nhận evidence, Comms thông báo, handoff, postmortem/game day.
~~~

### Mẫu “mitigation action card”

~~~yaml
incident_id: INC-2026-093
action_id: mitigate-03
type: reduce_retry_and_concurrency
status: proposed
reason: 'Attempt ingress tăng nhanh hơn logical demand; DB pool wait cao'
hypothesis_confidence: suspected
scope: 'Checkout production vùng A'
owner: 'Checkout Technical Lead'
decision_owner: 'Incident Commander'
requires_change_approval: true
risk:
  - 'Một số thao tác có thể trả lỗi sớm hơn khi hết retry budget'
  - 'Cần giữ idempotency cho giao dịch chưa rõ trạng thái'
rollback_plan: 'Khôi phục tham số có kiểm soát theo change policy'
expected_signals:
  - 'Attempts/logical checkout giảm'
  - 'DB pool wait và p99 giảm'
  - 'Logical goodput và deadline success tăng'
  - 'Không tăng giao dịch trùng hoặc sai đối soát'
next_review_at: '2026-12-01T09:21:00+07:00'
~~~

Schema này **chỉ minh họa**, không phải cấu hình mặc định của một hệ thống cụ thể. Khi áp dụng vào production, cần điều chỉnh quyền phê duyệt, chỉ số, rollback guard, giới hạn và nhịp kiểm tra theo dịch vụ.

## 18. Ví dụ cấu hình policy và biểu thức monitoring

### 18.1. Policy mô tả bằng YAML

~~~yaml
capacity_incident_policy:
  service: checkout
  environment: production
  logical_operation: confirmed_checkout
  key_dimensions: [region, payment_method, client_cohort]
  signals:
    - logical_demand_rate
    - attempt_ingress_rate
    - admitted_rate
    - business_goodput_rate
    - client_deadline_miss_ratio
    - rejection_ratio
    - latency_p95_p99
    - database_pool_wait
    - oldest_queue_age
  guardrails:
    protect_data_integrity: true
    deduplicate_payment_attempts: true
    preserve_client_timeout_visibility: true
    escalate_new_critical_cohort: true
  response:
    first: verify_impact_and_bottleneck
    if_retries_amplify: evaluate_retry_budget
    if_capacity_exceeded: evaluate_admission_and_graceful_degradation
    if_downstream_has_headroom: consider_targeted_scale
    if_backlog_rises: assign_queue_owner_and_drain_plan
  recovered_when:
    - core_goodput_and_deadline_within_service_policy
    - critical_rejection_back_to_acceptable_level
    - backlog_and_business_data_verified
    - affected_cohorts_pass_monitoring_window
    - incident_commander_approves
~~~

Đây là **mẫu tư duy**, không phải file cấu hình có thể chạy trong Kubernetes, API gateway, Alertmanager hoặc vendor cụ thể. Không tự triển khai các guardrail khi chưa kiểm tra tính đúng dữ liệu, đối tượng bị từ chối và khả năng failover.

### 18.2. PromQL minh họa

Giả định có các counter do hệ thống tự instrument: **checkout_attempts_total** (HTTP attempts), **checkout_logical_completed_total** (mỗi logical operation được ghi đúng một lần khi có outcome cuối), và histogram **http_request_duration_seconds_bucket** theo service/route/outcome. Tên và labels chỉ là ví dụ.

~~~promql
# Offered attempt rate, requests/second:
sum(rate(checkout_attempts_total{service="checkout"}[5m]))

# Goodput: logical checkouts thành công, operations/second:
sum(rate(checkout_logical_completed_total{
  service="checkout",outcome="success"
}[5m]))

# Failure ratio của logical operations đã có outcome cuối:
sum(rate(checkout_logical_completed_total{
  service="checkout",outcome="failure"
}[5m]))
/
sum(rate(checkout_logical_completed_total{service="checkout"}[5m]))

# p95 response thành công của HTTP checkout, tính theo giây:
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout",route="/checkout",outcome="success"
    }[5m])
  )
)
~~~

**Quan trọng:** Tỷ lệ lỗi trong ví dụ có thể không xác định khi mẫu số bằng 0; cần xử lý trạng thái **no data** riêng. Nó không tự bao gồm thao tác đang chờ, client timeout chưa thành outcome cuối hoặc lỗi nghiệp vụ thiếu instrumentation. p95 success-only không phản ánh mọi timeout/cancellation. Muốn đo **admitted, rejection và queue**, cần counter riêng đúng điểm đo và không trộn đơn vị operations với attempts.

### 18.3. Kiểm tra forecast bằng số liệu

~~~text
Forecast peak logical demand:        700 operations/s
Actual peak logical demand:        1.200 operations/s
Chênh lệch:                        +500 operations/s
Vượt forecast theo mẫu số forecast: 500 / 700 ≈ 71,4%

Capacity đã test cho workload:      850 operations/s
Actual demand / tested capacity:  1.200 / 850 ≈ 1,41 lần
~~~

Những phép tính giúp thấy sự chênh lệch nhưng **không trực tiếp cho biết downtime**, vì công suất thực có thể đổi theo mix request, cache, dependency và biện pháp giảm tải. Để đánh tác động phải quay lại **goodput, error, timeout, rejection và business outcome**.

## 19. Kịch bản đặc biệt và bẫy quyết định

### 19.1. “Bot traffic” và người dùng thật bị chặn

Nếu nghi ngờ bot, không nên vội chặn tất cả request theo IP hoặc vùng vì nhiều người dùng hợp lệ có thể dùng chung NAT/CDN. Phối hợp Security, dùng nguồn tin cậy và policy cho loại traffic, đo **false positive** và có đường khôi phục cho người dùng thật. Trong giao tiếp, chỉ nêu thông tin được xác minh và được phép công bố.

### 19.2. Flash crowd theo sự kiện thực

Đối với các đợt mở bán hợp lệ, ưu tiên UX rõ ràng: waiting room, slot hoặc admission tokens nếu sản phẩm được thiết kế sẵn; **không tự phát minh logic giữ chỗ** trong lúc incident mà chưa kiểm chứng fairness, expiration và tính đúng đơn hàng.

### 19.3. Một tenant chiếm hết shared capacity

Giới hạn theo tenant/concurrency và tách workload có thể tránh một bên làm ảnh hưởng nhiều bên. Tuy nhiên, “công bằng” phải khớp hợp đồng, loại công việc và tác động; không đặt ngưỡng giống nhau cho mọi tenant mà không xem nhu cầu hợp lệ và ưu tiên nghiệp vụ.

### 19.4. Autoscaler chạm max replica nhưng DB vẫn cạn

Thêm replica hoặc tăng maxReplica không tự sửa database. Kiểm tra pool wait, query và giới hạn downstream, có thể giảm concurrency và batch; scale chỉ sau khi xác minh headroom.

### 19.5. Cache stampede sau deploy

Một đợt hết hạn TTL đồng loạt có thể tạo RPS backend tăng nhưng user demand không đổi. Phân biệt cache miss, origin requests và logical demand. Cân nhắc request coalescing/TTL jitter cho dữ liệu được phép cache; kiểm tra stale content và tính đúng nghiệp vụ.

### 19.6. Rate limit có tác dụng kỹ thuật nhưng khách vẫn lỗi

Nếu 429 chiếm 30% thao tác hợp lệ, backend có thể tạm ổn nhưng **incident chưa kết thúc**. Có thể công nhận mitigated một phần, công bố giới hạn và tiếp tục khôi phục capacity/đường phục vụ.

### 19.7. Queue rỗng vì drop hoặc dead-letter

Một hàng đợi giảm nhanh sau thay đổi không chứng minh công việc hoàn tất. Đối chiếu **completed success, dead-letter, rejected/cancelled và data reconciliation** trước khi cập nhật trạng thái.

### 19.8. Traffic giảm sau thời điểm mở bán

RPS xuống dưới forecast có thể chỉ vì người dùng ngừng mua hoặc chiến dịch kết thúc. Nếu chưa phục vụ được các giao dịch đã chấp nhận, không coi việc traffic giảm là recovery. Kiểm tra backlog và outcomes theo transaction ID.

### 19.9. Load test khác production mix

Một test 2.000 RPS phần lớn là GET cache-hit không chứng minh 2.000 checkouts/s sẽ thành công. Cần test đa đường, transaction mix, timeout, burstiness, data correctness và dependency quota. Không chạy load test gây thêm tải trên production đang sự cố nếu không có phương án an toàn và phê duyệt.

## 20. Postmortem không đổ lỗi: học từ tải vượt dự báo

Postmortem nên trả lời không chỉ “tải đã tăng bao nhiêu”, mà còn **vì sao hệ thống suy giảm trước khi công cụ bảo vệ phát huy tác dụng** và điều gì giúp ứng phó.

### Câu hỏi phân tích

1. Forecast dựa trên nguồn nào, peak window nào và giả định về **logical demand** hay attempts?
2. Có những thay đổi về traffic mix, retry, cache miss, phương thức thanh toán hoặc vùng nào mà load test chưa mô phỏng?
3. Bottleneck đầu tiên ở đâu: app CPU, DB pool, lock, vendor quota, queue hay gateway? Bằng chứng nào xác nhận cơ chế?
4. Autoscaling phát hiện đủ sớm không? Cold start, max replicas, quotas và downstream headroom có được kiểm tra trước sự kiện?
5. Load shedding/rate limiting có bảo vệ đúng công việc thiết yếu không, có gây ảnh hưởng không công bằng hoặc chặn nhầm không?
6. Retry, timeout và circuit breaker có làm khuếch đại hay cô lập sự cố? Có lỗ hổng idempotency không?
7. Cảnh báo nào phát trước, chỉ số nào che khuất tác động, nhóm khách hàng ít traffic có bị bỏ qua không?
8. Incident Commander có đủ dữ liệu và quyền điều phối, hay thiếu runbook/quy trình phê duyệt khiến hành động chậm?
9. Khi nào người dùng thật phục hồi? Có khoảng tác động vẫn tồn tại dù backend đã bớt saturation không?
10. Những thay đổi thiết kế, quan sát, capacity planning và game day nào có thể kiểm chứng giúp giảm rủi ro tái phát?

Không nên kết luận “người forecast đã đoán sai” hoặc “on-call không scale đủ nhanh” như nguyên nhân cuối. Cần tìm các **giới hạn hệ thống và quy trình**: forecast không chứa scenario cao, test không có retry storm, vendor quota không được tính, scaling guard thiếu, dashboard chỉ nhìn ingress hoặc quyền giảm tải chưa rõ.

### Action items có owner và điều kiện nghiệm thu

| Phát hiện | Hành động cụ thể | Owner minh họa | Cách kiểm chứng |
|---|---|---|---|
| Forecast chỉ dựa vào RPS trung bình. | Xây low/base/high scenario theo logical demand, burst và retry amplification. | Capacity owner | So forecast với đợt thật, game day high scenario, cập nhật giả định. |
| Autoscaling app làm DB pool wait tăng. | Thêm guard theo DB headroom, thử giới hạn concurrency/bulkhead. | Platform + DB owner | Load test nhiều pod, DB không giảm goodput khi scale. |
| Retry storm nhân tải gấp nhiều lần. | Chuẩn hóa retry budget, deadline, jitter và idempotency trên client/service. | Checkout owner | Chaos test dependency timeout, attempts/logical operation không vượt policy. |
| Rate limit che khuất user impact. | Dashboard accepted/rejected và goodput theo cohort; mẫu thông báo suy giảm. | Observability + Comms | Diễn tập 429 cao, dashboard và status page phản ánh đúng ảnh hưởng. |
| Queue giảm nhưng dead-letter tăng. | Thêm guard đối soát và cảnh báo oldest age/dead-letter. | Data/queue owner | Game day drop/retry, không cho Resolved khi có giao dịch chưa hoàn tất. |
| Chưa chuẩn bị scaling quota cho flash sale. | Pre-scale checklist, quota/vendor capacity check và warm-up trước chiến dịch. | Infra owner | Rehearsal trước mở bán, kiểm tra cold start và đường failover. |
| Một vùng trở nên chậm khi chuyển tải. | Bổ sung capacity/fairness check theo vùng nhận traffic. | SRE + networking | Diễn tập failover, cohort cũ và mới đều đạt recovery guards. |

Mỗi action cần **owner thực, deadline, mức ưu tiên, tiêu chí pass/fail và bằng chứng thử nghiệm**. “Đã tăng max replicas” không phải bằng chứng đã giải quyết bottleneck nếu database vẫn bị lock.

## 21. Game day: diễn tập tải vượt dự báo có kiểm soát

Một buổi diễn tập trong môi trường được phê duyệt nên kiểm tra cả **khả năng phát hiện, quyết định, khôi phục và truyền thông**, không chỉ biểu đồ throughput.

### Kịch bản gợi ý

1. **Baseline:** 400 logical operations/s, p95 250 ms, goodput và dữ liệu ổn.
2. **Ramp hợp lệ:** tăng theo forecast lên 700/s; đội kiểm tra readiness và headroom.
3. **Spike vượt dự báo:** tăng tới 1.200 logical/s với cùng request mix; giả lập dependency DB chạm giới hạn.
4. **Retry amplification:** một nhóm client retry nhiều lần khi timeout; theo dõi offered attempts khác logical demand.
5. **Biện pháp thử nghiệm:** đội triage bottleneck, chọn admission/retry control, dự kiến tác động và rollback.
6. **Tác động thứ cấp:** queue già đi, một vùng nhận traffic chuyển tải; đo fallback capacity và fairness.
7. **Khôi phục:** nới kiểm soát tải có điều kiện, xả backlog, đối soát giao dịch và theo dõi độ ổn định.
8. **Dữ kiện bất ngờ:** alert success-only p95 xanh do fail fast, hoặc queue trống vì dead-letter; đội phải nhận ra.
9. **Bàn giao và hậu kiểm:** timeline, IC handoff, thông báo, action item và kiểm chứng runbook.

### Tiêu chí đánh giá game day

| Tiêu chí | Câu hỏi đánh giá |
|---|---|
| **Detection** | Có phân biệt nhu cầu thật với HTTP attempts và phát hiện cohort chịu ảnh hưởng? |
| **Triage** | Có chỉ ra bottleneck downstream thay vì scale app vô điều kiện? |
| **Command** | IC và Technical Lead, người duyệt thay đổi, Comms, Scribe rõ chưa? |
| **Safety** | Các thao tác có phạm vi, đường lui và bảo vệ dữ liệu/idempotency? |
| **Impact** | Có đo goodput, timeouts, rejection và logical completion, không chỉ CPU? |
| **Recovery** | Có xác minh backlog, dữ liệu, các nhóm bị từ chối và vùng nhận traffic? |
| **Communication** | Có nói trung thực “giảm tác động một phần” và mốc cập nhật tiếp? |
| **Learning** | Action items có owner, deadline và test chấp nhận? |

Không nên thực hiện stress test hoặc chaos gây thêm gián đoạn trên production thật nếu chưa có kế hoạch bảo vệ, phê duyệt và kịch bản hoàn nguyên phù hợp.

## 22. Bài tập tự kiểm tra và đáp án

### Bài 1 — Tải tăng có luôn là incident?

RPS tăng gấp đôi trong giờ mở bán, p95, error rate, goodput và nghiệp vụ đều đạt SLO. Có cần declare SEV cao chỉ vì traffic vượt forecast?

**Đáp án:** **Không tự động.** Tăng tải là tín hiệu cần theo dõi headroom, dependency quota và rủi ro; incident/severity được quyết định theo tác động hoặc nguy cơ nghiêm trọng đủ bằng chứng theo policy, không dựa riêng vào RPS.

### Bài 2 — Logical operations và HTTP attempts

100 khách mỗi người checkout một lần, trong đó 30 khách retry thêm hai HTTP requests vì timeout. Có bao nhiêu logical checkouts và bao nhiêu HTTP attempts nếu mỗi khách ban đầu gửi một request?

**Đáp án:** **100 logical checkouts** và **160 HTTP attempts** (100 ban đầu + 30 × 2). Đếm 160 lượt mua là sai; phải bảo đảm định danh giao dịch và idempotency để tránh kết quả trùng.

### Bài 3 — Giảm CPU bằng rate limit

Hệ thống đang nhận 1.000 logical checkout/s. Sau giới hạn tải, backend phục vụ thành công 750/s, 250/s bị từ chối, CPU hạ xuống 60%. Có thể gọi Resolved hoàn toàn không?

**Đáp án:** **Không.** Khoảng **25% nhu cầu hợp lệ** vẫn không được phục vụ. Đây là mitigation một phần nếu tác động được kiểm soát, cần tiếp tục phục hồi công suất/luồng thay thế và đo rejected demand, goodput, deadline misses.

### Bài 4 — Thêm pod khi DB là nút cổ chai

App 10 pod, CPU app chỉ 45%, DB connection pool wait cao và queries chậm. On-call đề xuất tăng lên 50 pod ngay. Rủi ro gì?

**Đáp án:** Thêm pod có thể **tăng đồng thời connection và truy vấn tới DB**, làm lock/wait/timeout nặng hơn. Cần khoanh vùng bottleneck, giới hạn concurrency, xử lý truy vấn/batch/retry và chỉ scale ở tầng có headroom.

### Bài 5 — Ước lượng backlog

Queue nhận 900 jobs/s, hoàn tất 600 jobs/s, không có retry/drop/requeue đáng kể. Sau 2 phút, backlog tăng thêm khoảng bao nhiêu?

**Đáp án:** Chênh lệch ròng **300 jobs/s**; trong 120 giây backlog tăng khoảng **36.000 jobs**, với giả định dòng vào/ra ổn định và cùng phạm vi đo.

### Bài 6 — Thời gian xả tồn

Backlog Q=24.000 jobs, worker hoàn tất 800 jobs/s, công việc mới được nhận 500 jobs/s; tốc độ ổn định và không có retry. Ước lượng drain time?

**Đáp án:** \(24.000/(800-500)=80\) giây. Đây là **ước lượng**, không là ETA chắc chắn nếu workload, ưu tiên hoặc retry thay đổi.

### Bài 7 — Retry storm

Logical demand giữ 600 operations/s nhưng attempt ingress tăng từ 650 lên 1.500 requests/s, timeout tăng sau khi provider chậm. Nên kiểm tra gì trước khi scale?

**Đáp án:** Attempts/logical operation, retry policy ở từng tầng, timeout budgets, backoff/jitter, circuit breaker, DB/vendor quota và idempotency. Retry có thể đang tự khuếch đại lỗi; tăng capacity app chưa chắc sửa được dependency.

### Bài 8 — Queue rỗng có nghĩa dữ liệu đúng?

Sau một thay đổi, queue depth rơi về 0, nhưng dead-letter tăng nhanh và khách không nhận được đơn. Có thể Resolved?

**Đáp án:** **Không.** Queue rỗng có thể do chuyển công việc sang dead-letter/drop chứ không hoàn tất đúng. Cần đối chiếu business outcomes, retry, DLQ và dữ liệu trước khi xác nhận phục hồi.

### Bài 9 — Capacity forecast

Forecast peak 700 logical operations/s, thực tế 1.200/s. Tải vượt dự báo bao nhiêu phần trăm nếu mẫu số là forecast?

**Đáp án:** \((1.200 - 700)/700 \times 100\% \approx 71,4\%\). Con số này mô tả sai lệch dự báo, **không trực tiếp là error rate hay mức downtime**.

### Bài 10 — Fail fast làm p95 đẹp hơn

Sau circuit breaker, p95 response giảm còn 50 ms nhưng tỷ lệ 503 tăng lên 35%. Dịch vụ đã phục hồi?

**Đáp án:** **Chưa.** Nhiều request bị trả lỗi nhanh. Phải kiểm tra logical goodput, client deadline success, 503/rejection và tác động nghiệp vụ, không dựa riêng vào p95 response đã hoàn tất.

### Bài 11 — Flash sale và bot traffic

Trong spike, đội nghi có bot và muốn chặn tất cả request từ một vùng địa lý. Cần làm gì?

**Đáp án:** Phối hợp Security/Anti-abuse, xác minh mẫu hành vi và rủi ro **false positive**, dùng biện pháp có phạm vi/khả năng đảo ngược theo policy, giám sát tác động người dùng hợp lệ. Không chặn rộng khi chưa đủ bằng chứng và quyền phê duyệt.

### Bài 12 — Autoscaling và cold start

HPA chỉ tăng pod sau khi CPU cao, nhưng mỗi pod mới cần vài phút để ready, còn surge đạt đỉnh trong 30 giây. Với chiến dịch đã biết, giải pháp nào cần chuẩn bị?

**Đáp án:** Capacity planning và **pre-scale/pre-warm trước giờ mở bán**, kiểm tra quotas, load test theo traffic mix thật, đo cold start và có admission/queue guard nếu tải vượt. Không chờ phản ứng autoscaler sau khi ảnh hưởng đã xảy ra.

### Bài 13 — Headroom có hai mẫu số

Đã test công suất 1.000 operations/s, forecast peak 700/s. Chênh lệch 300/s bằng bao nhiêu phần trăm của công suất và forecast?

**Đáp án:** **30% của công suất** (300/1.000) hoặc khoảng **42,9% của forecast** (300/700). Phải nói rõ mẫu số khi báo cáo “headroom”.

### Bài 14 — Tính mốc incident

Tác động bắt đầu 09:02, alert 09:04, declare 09:08, Monitoring 09:48, Resolved 10:08, khách hàng được thông báo 10:12 và Closed 10:25. Detection delay và khoảng từ impact start tới recovered bao nhiêu?

**Đáp án:** Detection delay **2 phút**; thời gian từ 09:02 đến 10:08 là **66 phút** theo tiêu chí của ví dụ. Public update và Closed không tự là mốc kết thúc ảnh hưởng.

### Bài 15 — Chỉ phục hồi được một nhóm

Sau failover, checkout vùng A khỏe nhưng vùng B nhận tải chuyển sang và p99 tăng, payment provider vùng B bắt đầu từ chối giao dịch. Có được Resolved toàn bộ incident?

**Đáp án:** **Chưa.** Biện pháp có thể chỉ chuyển tác động từ vùng này sang vùng khác. IC phải cập nhật scope/severity, bổ sung workstream và xác minh cả cohort cũ lẫn mới, vendor quota, outcome và dữ liệu trước khi Resolved.

## 23. Checklist tổng hợp dành cho Incident Commander

- [ ] Đã phân biệt **logical demand, attempt ingress, admitted, completed và business goodput**?
- [ ] Đã kiểm tra **mẫu số tỷ lệ lỗi**, client timeout, 429/503 và deadline misses?
- [ ] Tác động được đánh giá theo **journey, vùng, tenant/nhóm người dùng, dữ liệu và doanh thu**, không chỉ RPS?
- [ ] Tăng tải là hợp lệ, retry, bot, batch hay **capacity bị giảm**; bằng chứng và mức chắc chắn đã ghi?
- [ ] Có **IC, Technical Lead, SMEs, Comms, Scribe** cùng owner biện pháp và nhịp cập nhật?
- [ ] Bottleneck xác định theo **tầng và dependency**, không chỉ CPU app?
- [ ] Thay đổi admission/rate limit/scale/cache/retry có **scope, người duyệt, rủi ro, rollback và metric kỳ vọng**?
- [ ] Nếu load shedding, **tác động của nhóm bị từ chối** có được ghi rõ và phục hồi tiếp?
- [ ] Autoscaling có xét **warm-up, quota, DB/vendor headroom và vùng nhận traffic**?
- [ ] Hàng đợi có **oldest age, dead-letter, retry và kế hoạch drain**, không chỉ queue depth?
- [ ] Giao dịch thanh toán/ghi dữ liệu có **idempotency và reconciliation**?
- [ ] Monitoring có **owner, cửa sổ liên tục, coverage theo nhóm và điều kiện quay RESPONDING**?
- [ ] Quyết định RESOLVED dựa trên **goodput, errors, latency, rejection, backlog, nghiệp vụ và dữ liệu**?
- [ ] Truyền thông nói đúng **đang giới hạn tải, giảm tác động một phần, hay đã phục hồi**?
- [ ] Postmortem có **forecast vs actual, bottleneck, guard thiếu, owner/deadline và game day chứng minh cải tiến**?

## 24. Kết luận

**Ứng phó tăng tải đột biến không phải cuộc đua tăng số lượng máy.** Đội vận hành cần biết bao nhiêu nhu cầu là thật, bao nhiêu request là retry, năng lực phục vụ đang giới hạn ở tầng nào, tác động đến khách hàng ra sao và biện pháp nào giảm rủi ro mà không sinh hậu quả dữ liệu.

Khi tải vượt dự báo, hãy ưu tiên **bảo vệ tính đúng của giao dịch, giảm khuếch đại tải, giữ luồng nghiệp vụ cốt lõi và điều phối thay đổi có kiểm chứng**. Admission control, backpressure, cache, autoscaling, failover và load shedding đều có chỗ dùng, nhưng mỗi biện pháp phải được đánh giá bằng **goodput, latency, errors, rejection, backlog và business outcomes**.

Incident Commander chỉ xác nhận phục hồi khi những nhóm bị ảnh hưởng đã được phục vụ trong tiêu chí chấp nhận và hậu quả tồn đọng đã được xử lý hoặc quản lý an toàn theo chính sách. Sau đó, postmortem không đổ lỗi, capacity planning, runbook và game day giúp biến một đợt tải vượt dự báo thành năng lực vận hành bền vững hơn.
