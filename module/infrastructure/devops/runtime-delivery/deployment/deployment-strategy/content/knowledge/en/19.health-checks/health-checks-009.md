# Xác minh hành vi khi một phần phụ thuộc suy giảm thay vì mất hoàn toàn

> **Chương:** Kiểm tra sức khỏe  
> **Học phần:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Trong production, dependency hiếm khi chỉ có hai trạng thái “hoạt động” và “mất hoàn toàn”. Database có thể phản hồi chậm nhưng vẫn nhận query; cache có thể mất một phần shard; dịch vụ thanh toán có thể timeout ở một vùng; message broker có thể nhận publish nhưng consumer lag tăng; DNS hoặc object storage có thể chập chờn theo từng request. Đây là trạng thái **degraded** (suy giảm một phần).

Nếu health check chỉ kiểm tra dependency có kết nối được hay không, service có thể tiếp tục nhận traffic dù gần như mọi request đều timeout. Ngược lại, nếu chỉ cần một dependency phụ trợ chậm là toàn bộ Pod bị đánh dấu NotReady hoặc restart, hệ thống có thể tự loại hết capacity và biến một sự cố cục bộ thành outage diện rộng.

Thiết kế đúng phải xác định service còn có thể phục vụ loại request nào, với chất lượng và giới hạn nào; sau đó dùng readiness, liveness, timeout, circuit breaker, fallback và load shedding phù hợp. Health check cung cấp tín hiệu cho điều phối, còn ứng dụng cần có cơ chế xử lý degradation ở cấp request.

Sau bài học, người học có thể:

- Phân biệt dependency healthy, degraded, unavailable và recovery.
- Phân loại dependency theo mức độ quan trọng đối với từng luồng nghiệp vụ.
- Thiết kế health endpoint không gây restart storm hoặc loại bỏ toàn bộ replica không cần thiết.
- Quyết định khi nào readiness vẫn đạt và khi nào service phải ngừng nhận traffic.
- Áp dụng timeout, retry budget, circuit breaker, bulkhead và load shedding.
- Chọn fallback có kiểm soát và xác định giới hạn stale data.
- Quan sát latency, error rate, saturation, queue lag và chất lượng nghiệp vụ.
- Kiểm tra hành vi degraded trong Rolling Update, Blue-Green và Canary.
- Khôi phục traffic theo từng bước sau khi dependency phục hồi.

## 1. Dependency không chỉ có trạng thái up/down

Một dependency có thể suy giảm theo nhiều cách:

- **Latency tăng:** kết nối thành công nhưng p95/p99 vượt ngưỡng, làm request giữ worker và connection lâu hơn.
- **Lỗi từng phần:** một tỷ lệ request trả 5xx, timeout hoặc lỗi nghiệp vụ; request khác vẫn thành công.
- **Capacity giảm:** database hết connection, cache quá tải, broker throttling hoặc API provider áp rate limit.
- **Mất một phân vùng:** một shard, partition, replica hoặc availability zone không truy cập được.
- **Dữ liệu chậm:** replication lag, cache stale, search index chưa cập nhật hoặc consumer backlog tăng.
- **Chức năng bị giới hạn:** dependency vẫn chạy nhưng tạm ngừng một API, phương thức thanh toán hoặc loại query.
- **Kết nối chập chờn:** DNS, TLS handshake, network packet loss hoặc connection reset không ổn định.

Một TCP connection mở được không có nghĩa dependency đủ khỏe để phục vụ nghiệp vụ. Ngược lại, một API phụ trợ trả lỗi không nhất thiết có nghĩa service chính không thể phục vụ bất kỳ request nào.

### 1.1. Mô hình trạng thái gợi ý

| Trạng thái | Dấu hiệu | Hành vi ứng dụng |
|---|---|---|
| `HEALTHY` | Latency, error và saturation trong ngưỡng | Phục vụ đầy đủ chức năng |
| `DEGRADED` | Một số chỉ số xấu nhưng còn khả năng phục vụ | Giới hạn concurrency, dùng fallback hoặc tắt chức năng phụ |
| `UNAVAILABLE` | Không thể thực hiện một capability cần thiết | Từ chối có kiểm soát các request phụ thuộc capability đó |
| `RECOVERING` | Dependency vừa phục hồi nhưng chưa ổn định | Mở traffic từ từ, giữ concurrency thấp và kiểm tra liên tục |
| `UNKNOWN` | Telemetry thiếu, stale hoặc không đáng tin | Không giả định healthy; áp dụng policy an toàn và cảnh báo |

Các trạng thái này có thể áp dụng cho từng dependency, capability hoặc region. Không nên gộp tất cả thành một boolean `healthy` duy nhất.

### 1.2. Health của process khác health của dependency

Một process có thể khỏe dù database đang chậm: event loop vẫn chạy, thread pool còn hoạt động và endpoint quản trị vẫn phản hồi. Một process cũng có thể bị treo dù mọi dependency bên ngoài đều khỏe.

Phân biệt:

- **Process health:** process còn sống, event loop/thread scheduler tiến triển, không deadlock hoặc bị kẹt.
- **Instance readiness:** instance có đủ khả năng nhận loại traffic mà service cam kết hay không.
- **Dependency health:** từng dependency có thể phục vụ ở mức nào.
- **Business health:** luồng nghiệp vụ quan trọng có đạt kết quả và SLO hay không.

Không dùng một chỉ số thay thế cho tất cả các loại sức khỏe.

## 2. Phân loại dependency theo khả năng phục vụ

Trước khi viết health check, lập bản đồ dependency theo từng capability. Một service có thể cần database cho ghi đơn hàng, cache cho tăng tốc, search index cho tìm kiếm và notification provider cho gửi email. Khi cache mất, service có thể đọc database chậm hơn; khi notification provider mất, đơn hàng vẫn có thể được tạo và notification gửi bù sau.

### 2.1. Nhóm dependency

| Nhóm | Ví dụ | Khi suy giảm |
|---|---|---|
| Critical synchronous | Database chính cho thao tác ghi, authorization service bắt buộc | Từ chối đúng request cần dependency nếu không có phương án an toàn |
| Important synchronous | Pricing, inventory, payment provider | Giảm chức năng hoặc dùng fallback được nghiệp vụ phê duyệt |
| Optional synchronous | Recommendation, avatar, analytics enrichment | Bỏ qua, dùng cache hoặc trả kết quả tối giản |
| Asynchronous | Email, webhook, report generation | Ghi durable task/outbox, retry sau |
| Performance dependency | Cache, CDN, read replica | Có thể fallback sang nguồn gốc nếu còn capacity |
| Observability dependency | Log exporter, tracing backend | Buffer/drop có giới hạn; không để mất telemetry làm treo request |

“Critical” phải được định nghĩa theo capability và request type, không chỉ theo tên hệ thống. Database có thể critical cho tạo đơn nhưng không critical cho endpoint trả health diagnostics. Cache có thể optional với profile read nhưng critical nếu hệ thống chỉ lưu session trong cache và không có fallback.

### 2.2. Dependency matrix theo luồng nghiệp vụ

Ví dụ cho một dịch vụ đặt hàng:

| Luồng | Database | Cache | Pricing | Notification | Search |
|---|---|---|---|---|---|
| Xem chi tiết đơn | Critical | Optional | Không cần | Không cần | Không cần |
| Tạo đơn | Critical | Optional | Critical hoặc snapshot đã xác nhận | Async | Không cần |
| Gợi ý sản phẩm | Không cần/đọc tùy chọn | Important | Không cần | Không cần | Important |
| Gửi email xác nhận | Đọc outbox | Không cần | Không cần | Async dependency | Không cần |
| Health diagnostics | Không nên phụ thuộc | Không nên phụ thuộc | Không nên phụ thuộc | Không nên phụ thuộc | Không nên phụ thuộc |

Ma trận này giúp xác định capability nào cần giảm tải, capability nào có thể tiếp tục và endpoint nào nên phản hồi degraded. Một dependency không cần thiết cho mọi request không nên làm toàn service mất readiness.

### 2.3. Xác định mức degraded chấp nhận được

Với mỗi capability, ghi rõ:

- Có thể tiếp tục phục vụ khi dependency chậm bao lâu?
- Có thể dùng cache hoặc dữ liệu snapshot cũ tối đa bao lâu?
- Có được phép bỏ qua chức năng phụ không?
- Khi nào phải trả lỗi thay vì đoán hoặc trả dữ liệu cũ?
- Request nào được ưu tiên khi capacity giảm?
- Khi nào cần ngừng nhận traffic mới để bảo vệ dependency?

Không tự đặt fallback cho các quyết định có tác động tài chính, quyền truy cập hoặc tính toàn vẹn dữ liệu. Ví dụ không được dùng giá sản phẩm cũ vô thời hạn nếu nghiệp vụ yêu cầu giá hiện hành.

## 3. Readiness, liveness và startup probe khi dependency suy giảm

Kubernetes có ba probe phổ biến nhưng chúng giải quyết ba câu hỏi khác nhau.

### 3.1. Liveness: process có cần được khởi động lại không?

Liveness nên kiểm tra khả năng sống và tiến triển của process: event loop còn chạy, worker thread không deadlock, internal watchdog không phát hiện trạng thái treo nghiêm trọng.

Không nên để liveness ping database, cache hoặc API bên ngoài theo cách mà dependency chậm làm probe thất bại. Nếu database đang sự cố và mọi Pod đều fail liveness, Kubernetes có thể restart đồng loạt; restart không sửa database, còn làm mất connection state, tăng tải reconnect và tạo restart storm.

Chỉ đưa một dependency vào liveness khi process thực sự không thể tự phục hồi hoặc không thể tiến triển nếu thiếu dependency đó, và đã chứng minh restart là biện pháp khôi phục đúng. Trường hợp này hiếm hơn nhiều so với việc chỉ cần trả degraded cho request liên quan.

### 3.2. Readiness: instance có nên nhận traffic mới không?

Readiness quyết định endpoint có được đưa vào Service/Load Balancer hay không. Readiness nên phản ánh khả năng instance phục vụ workload dự kiến, bao gồm local saturation và những dependency thật sự bắt buộc cho capability được route tới instance.

Nếu một dependency optional suy giảm nhưng instance vẫn phục vụ được request cốt lõi bằng fallback an toàn, readiness thường nên tiếp tục thành công. Ứng dụng có thể trả degraded response cho chức năng phụ.

Nếu một dependency critical cho tất cả request được route tới service bị unavailable và không có fallback, readiness có thể fail để ngừng gửi request mới tới instance. Tuy nhiên, cần cân nhắc phạm vi lỗi:

- Nếu dependency lỗi riêng một Pod hoặc một zone, loại instance/zone đó có thể giúp traffic chuyển sang replica khỏe.
- Nếu dependency dùng chung toàn fleet đang lỗi, tất cả Pod có thể cùng fail readiness. Việc này không khôi phục dependency và có thể làm endpoint biến mất hoàn toàn.
- Nếu service còn phục vụ được một số capability, readiness boolean không thể route theo từng capability. Có thể giữ Pod Ready, còn application/gateway trả lỗi có kiểm soát cho request không thể xử lý.

### 3.3. Startup probe: ứng dụng đã khởi động đủ chưa?

Startup probe bảo vệ ứng dụng khởi động chậm khỏi bị liveness kiểm tra quá sớm. Nó có thể đợi local initialization, load config và tạo listener. Không biến startup probe thành một lần kiểm tra phụ thuộc ngoài dài vô hạn.

Nếu app bắt buộc phải đồng bộ schema/config từ dependency trước khi phục vụ, startup gate có thể chờ trong một deadline rõ ràng. Khi hết deadline, báo lỗi khởi động và lý do cụ thể.

### 3.4. Ma trận quyết định probe

| Tình huống | Liveness | Readiness | Hành vi request |
|---|---|---|---|
| Process khỏe, cache chậm, fallback còn tốt | Pass | Pass | Dùng cache stale trong giới hạn hoặc đọc nguồn gốc có rate limit |
| Process khỏe, recommendation API lỗi | Pass | Pass | Bỏ recommendation hoặc trả nội dung cơ bản |
| Database ghi unavailable, không có đường ghi an toàn | Pass nếu process vẫn tiến triển | Có thể fail nếu service chỉ có capability ghi | Từ chối thao tác ghi có kiểm soát; giữ capability độc lập nếu có |
| Một Pod không có connection pool usable do lỗi cục bộ | Pass nếu process sống | Fail sau threshold phù hợp | Traffic chuyển sang Pod khác |
| Tất cả replica đều bị dependency chung throttling | Pass | Tránh đồng loạt fail chỉ để che outage; chọn policy service-level | Circuit breaker, queue/load shed, trả retryable error |
| Process deadlock | Fail | Thường cũng fail | Restart instance |
| Telemetry dependency mất nhưng service vẫn phục vụ | Pass | Pass | Buffer/drop telemetry có giới hạn |

### 3.5. Health endpoint nên tách mức độ

Có thể cung cấp các endpoint khác nhau:

- `/live`: chỉ phản ánh khả năng sống của process.
- `/ready`: dùng cho Kubernetes readiness, trả 2xx khi instance có thể nhận workload được route tới nó.
- `/health/details`: diagnostics có cấu trúc về từng dependency, capability, latency, circuit state và last successful check; chỉ mở cho operator có quyền.
- `/metrics`: số liệu định lượng để alert và rollout analysis.

Kubernetes HTTP probe chủ yếu diễn giải mã trạng thái HTTP thành success/failure; không hiểu JSON như `{"status":"degraded"}`. Nếu `/ready` trả 200 với trạng thái degraded, Pod vẫn Ready. Nếu diagnostics cần thể hiện suy giảm, có thể trả JSON với `overall=DEGRADED` nhưng cần tách khỏi endpoint probe hoặc định nghĩa rõ status code.

## 4. Health check dependency mà không tạo thêm tải

### 4.1. Kiểm tra nông và kiểm tra sâu

- **Shallow check:** xác nhận process và local listener phản hồi nhanh.
- **Dependency check:** kiểm tra khả năng kết nối hoặc thao tác tối thiểu với dependency.
- **Synthetic transaction:** thực hiện luồng nhỏ đại diện nghiệp vụ, ví dụ ghi/đọc một record probe trong môi trường/namespace được kiểm soát.
- **Business signal:** đo kết quả thật như tỷ lệ tạo đơn thành công hoặc thanh toán được xác nhận.

Không chạy synthetic transaction nặng trên mỗi lần kubelet probe. Probe được gọi thường xuyên từ nhiều replica; nếu mỗi lần đều truy vấn DB hoặc gọi nhiều API, health check có thể làm dependency quá tải đúng lúc nó đang suy giảm.

### 4.2. Cache kết quả dependency check

Một background checker có thể lấy mẫu định kỳ và lưu kết quả gần nhất:

- Trạng thái và timestamp lần kiểm tra cuối.
- Latency và loại lỗi.
- Số lần thành công/thất bại liên tiếp.
- Circuit breaker state.
- Độ tuổi của dữ liệu health.

Readiness/diagnostics đọc snapshot này thay vì tạo một loạt request đồng thời tới dependency. Snapshot quá cũ phải chuyển thành `UNKNOWN`, không tự xem là healthy.

### 4.3. Timeout, threshold và hysteresis

Health check cần có:

- Timeout ngắn hơn request timeout thông thường.
- Failure threshold để tránh một packet loss đơn lẻ làm đổi trạng thái.
- Success threshold hoặc recovery window để tránh flapping.
- Cooldown trước khi thay đổi readiness/circuit state nếu phù hợp.
- Jitter để các replica không đồng bộ kiểm tra cùng lúc.
- Giới hạn concurrency và connection pool riêng cho probe.

Không đặt threshold quá cao khiến degradation kéo dài mà không phát hiện; cũng không đặt quá thấp để một lỗi transient làm toàn fleet thay đổi trạng thái.

### 4.4. Ví dụ cấu hình policy

```yaml
healthPolicy:
  checks:
    database:
      criticalFor: [order-read, order-write]
      timeout: 250ms
      interval: 5s
      failureThreshold: 3
      recoverySuccesses: 5
    cache:
      criticalFor: []
      timeout: 100ms
      interval: 10s
      failureThreshold: 3
      recoverySuccesses: 3
      fallback:
        mode: stale-while-revalidate
        maxStaleness: 60s
    recommendation:
      criticalFor: []
      timeout: 150ms
      interval: 15s
      failureThreshold: 2
      fallback:
        mode: disable-feature
  readiness:
    includeProcessProgress: true
    includeOptionalDependencies: false
    failWhenNoCoreCapabilityAvailable: true
```

Đây là cấu hình minh họa cho policy của ứng dụng, không phải schema Kubernetes chuẩn. Các timeout, interval và threshold phải được chọn từ latency/SLO, capacity và đặc tính dependency thực tế.

## 5. Hành vi graceful degradation

Graceful degradation cho phép service tiếp tục cung cấp phần chức năng còn an toàn khi một dependency suy giảm. Nó cần được thiết kế trước sự cố; không nên ứng biến bằng cách bỏ qua mọi lỗi.

### 5.1. Fallback có điều kiện

Các fallback thường gặp:

- Cache gần nhất khi nguồn dữ liệu chậm.
- Snapshot đã xác nhận cho dữ liệu ít thay đổi.
- Bỏ nội dung recommendation, analytics hoặc enrichment.
- Ghi công việc phụ vào durable queue/outbox để xử lý sau.
- Chuyển sang read-only mode khi ghi không an toàn.
- Trả `202 Accepted` với job ID khi công việc được lưu bền vững và xử lý bất đồng bộ.

Mỗi fallback phải định nghĩa điều kiện sử dụng, thời gian tối đa, nguồn dữ liệu, metric và hành vi khi hết hạn.

### 5.2. Stale data và giới hạn độ cũ

Cache stale có thể giữ trải nghiệm khi dependency chậm, nhưng chỉ an toàn nếu nghiệp vụ chấp nhận độ trễ dữ liệu.

Ví dụ:

- Danh mục sản phẩm có thể chấp nhận cache 60 giây.
- Tồn kho có thể cần dữ liệu gần thời gian thực; stale quá lâu có thể bán vượt tồn.
- Số dư tài khoản hoặc trạng thái thanh toán không nên fallback bằng giá trị cũ nếu có thể dẫn đến quyết định sai.

Mỗi response dùng stale data nên có telemetry nội bộ về `source_age`, cache hit/miss và fallback reason. Chỉ trả metadata stale cho client nếu API contract cho phép.

### 5.3. Không giả lập thành công

Nếu payment provider unavailable, không trả “payment successful” chỉ để request không lỗi. Có thể trả trạng thái `PENDING` khi yêu cầu đã được lưu bền vững và có quy trình xác nhận sau; nếu chưa thể đảm bảo xử lý, trả lỗi retryable hoặc thông báo chức năng tạm thời không khả dụng.

Fallback không được làm thay đổi semantics nghiệp vụ. Một response ít dữ liệu hơn có thể hợp lệ; một response báo thành công giả thì không.

### 5.4. Feature degradation theo capability

Tách chức năng phụ thành module/capability có thể tắt độc lập:

- Recommendation feature.
- Personalized ranking.
- Avatar/image enrichment.
- Analytics event enrichment.
- Notification dispatch.

Khi dependency tương ứng suy giảm, tắt capability đó và ghi lý do. Giữ luồng cốt lõi tiếp tục nếu còn an toàn.

## 6. Timeout, retry và retry budget

Dependency degraded thường kéo dài request, làm thread/connection pool bị chiếm dụng. Timeout là biện pháp bảo vệ tài nguyên đầu tiên.

### 6.1. Timeout theo từng hop

Mỗi request có tổng deadline. Timeout của dependency con phải ngắn hơn deadline còn lại của request cha, có phần dự phòng để serialize response và ghi log.

Ví dụ tổng deadline 1.5 giây:

| Bước | Budget minh họa |
|---|---:|
| Gateway và authentication | 150 ms |
| Database query | 450 ms |
| Pricing API | 350 ms |
| Optional recommendation | 150 ms |
| Serialize/response margin | 200 ms |
| Dự phòng | 200 ms |

Nếu mỗi dependency dùng timeout 2 giây độc lập, một request có thể vượt xa SLO và giữ tài nguyên quá lâu. Propagate deadline/cancellation tới downstream thay vì chỉ timeout ở gateway.

### 6.2. Retry có chọn lọc

Retry chỉ phù hợp khi:

- Lỗi có khả năng transient.
- Thao tác idempotent hoặc có idempotency key.
- Còn thời gian trong request deadline.
- Dependency có capacity để nhận lần thử lại.
- Số lần retry được giới hạn.

Không retry liên tục lỗi validation, authorization hoặc lỗi schema. Với timeout, client có thể không biết server đã commit hay chưa; cần idempotency hoặc query trạng thái.

### 6.3. Exponential backoff và jitter

Ví dụ delay tăng theo cấp số nhân và thêm jitter:

```text
delay = random(0, min(max_delay, base_delay * 2^attempt))
```

Giới hạn số attempt và tổng retry time. Nếu mọi replica retry cùng thời điểm, dependency vừa phục hồi có thể nhận một burst lớn.

### 6.4. Retry budget

Đặt giới hạn tổng retry trên mỗi request hoặc tỷ lệ retry trên traffic gốc. Khi budget cạn, trả lỗi có kiểm soát hoặc đưa công việc vào queue. Retry budget giúp tránh một lỗi nhỏ tạo thành lượng request gấp nhiều lần tải ban đầu.

### 6.5. Tránh retry chồng tầng

Nếu gateway retry 3 lần, service A retry 3 lần và service B retry 3 lần, một request có thể tạo nhiều lần gọi downstream. Xác định retry owner ở một tầng phù hợp, truyền deadline và thống nhất số attempt tối đa.

## 7. Circuit breaker và bulkhead

### 7.1. Circuit breaker

Circuit breaker ngừng gọi dependency khi tỷ lệ lỗi/latency vượt ngưỡng, cho dependency thời gian phục hồi.

Các trạng thái:

- `CLOSED`: cho request đi qua và đo kết quả.
- `OPEN`: từ chối nhanh hoặc dùng fallback, không tiếp tục tạo tải lên dependency.
- `HALF_OPEN`: cho một số probe/request giới hạn đi qua để kiểm tra phục hồi.

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: lỗi/latency vượt ngưỡng
    OPEN --> HALF_OPEN: hết open timeout
    HALF_OPEN --> CLOSED: probe thành công đủ điều kiện
    HALF_OPEN --> OPEN: probe thất bại
```

Circuit breaker nên được cấu hình theo dependency và capability. Không dùng một breaker toàn service nếu các endpoint có mức phụ thuộc khác nhau. Cần giới hạn số request ở `HALF_OPEN` để tránh tạo recovery storm.

### 7.2. Bulkhead

Bulkhead chia tài nguyên để một dependency chậm không chiếm hết worker/connection của service:

- Thread pool riêng cho call tới pricing hoặc recommendation.
- Connection pool riêng cho database read/write nếu workload phù hợp.
- Semaphore giới hạn số request đồng thời tới provider.
- Queue riêng với capacity và deadline rõ.

Khi pool của dependency phụ đầy, fail fast hoặc dùng fallback thay vì chiếm toàn bộ worker của API chính.

### 7.3. Circuit breaker không thay timeout

Breaker cần có timeout để một request không giữ slot vô hạn. Timeout phát hiện một call chậm; breaker tổng hợp kết quả để quyết định có tiếp tục gọi hay không. Bulkhead giới hạn tài nguyên bị chiếm. Ba cơ chế giải quyết các vấn đề liên quan nhưng khác nhau.

### 7.4. Phạm vi breaker

Chọn key theo dependency endpoint/region/tenant khi cần. Breaker quá rộng có thể mở cho mọi request dù chỉ một API con lỗi; breaker quá nhỏ có thể tạo quá nhiều state và khó quan sát. Phạm vi phải phản ánh đơn vị lỗi độc lập.

## 8. Load shedding và backpressure

Khi dependency giảm capacity, service cần giảm công việc đi vào trước khi queue, thread pool và connection pool cạn.

### 8.1. Ưu tiên request

Phân loại traffic:

- Giao dịch cốt lõi và request có cam kết SLO cao.
- Request người dùng có thể retry.
- Background job có thể trì hoãn.
- Analytics, recommendation và tác vụ không thiết yếu.
- Health probe và control-plane operation.

Khi quá tải, có thể giảm/tạm dừng nhóm ưu tiên thấp trước. Không để background job cạnh tranh toàn bộ database connection với giao dịch trực tiếp.

### 8.2. Backpressure

Backpressure làm producer chậm lại khi consumer/dependency không theo kịp:

- Giới hạn queue depth và concurrency.
- Từ chối enqueue khi durable queue gần đầy theo policy.
- Dùng `429` hoặc `503` cùng retry guidance phù hợp.
- Dùng `Retry-After` khi có thể ước lượng thời điểm thử lại.
- Tạm dừng consumer hoặc giảm prefetch khi downstream chậm.

Không tạo queue vô hạn để che dependency chậm. Queue đầy là tín hiệu cần alert và quyết định load shedding hoặc tăng capacity.

### 8.3. Phân biệt lỗi overload với lỗi chức năng

Một service có thể trả degraded response cho recommendation nhưng vẫn trả thành công cho tạo đơn. Nếu toàn bộ request bị trả 503 chỉ vì một tính năng phụ, service đã mất khả năng graceful degradation.

## 9. Thiết kế readiness policy cho dependency degradation

Readiness là boolean ở cấp endpoint/Pod, trong khi dependency có nhiều capability và trạng thái. Policy cần chọn một ngưỡng có ý nghĩa.

### 9.1. Quy tắc gợi ý

1. Process deadlock hoặc không thể nhận request: liveness/readiness fail tùy nguyên nhân.
2. Dependency phụ chậm nhưng fallback còn tốt: readiness pass; capability phụ degraded.
3. Dependency quan trọng lỗi ở một instance nhưng instance khác khỏe: readiness fail instance lỗi sau threshold, để traffic chuyển sang instance khỏe.
4. Dependency chung toàn fleet lỗi: không để mọi Pod restart; readiness decision phải dựa trên khả năng phục vụ còn lại và policy cấp service.
5. Một số capability vẫn phục vụ được: giữ instance Ready nếu routing không thể tách route; trả trạng thái lỗi có kiểm soát cho capability không dùng được.
6. Telemetry không đáng tin: đánh dấu dependency `UNKNOWN`, alert và dùng fail-safe cho thao tác rủi ro cao.

### 9.2. Không biến readiness thành dependency aggregator ngây thơ

Một endpoint `/ready` gọi tuần tự 8 dependency rồi fail nếu bất kỳ dependency nào lỗi có thể:

- Tăng thời gian probe và gây timeout.
- Tạo burst health check tới các dependency.
- Làm một dependency optional loại toàn bộ Pod.
- Tạo flapping khi một dependency chập chờn.
- Tạo vòng lặp: dependency chậm → Pod NotReady → traffic dồn vào Pod còn lại → các Pod còn lại cũng chậm.

Thay vào đó, readiness đọc trạng thái đã lấy mẫu, đánh giá capability cốt lõi và saturation cục bộ. Diagnostics mới trình bày đầy đủ dependency health.

### 9.3. Ví dụ Deployment probes

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: prod
spec:
  replicas: 4
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: api
          image: registry.example.com/checkout@sha256:REPLACE_WITH_VERIFIED_DIGEST
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startup
              port: http
            periodSeconds: 2
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 10
            timeoutSeconds: 1
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 3
            timeoutSeconds: 1
            failureThreshold: 2
            successThreshold: 2
```

Các endpoint trong ví dụ có semantics riêng: `/live` không gọi database/cache; `/ready` đánh giá process progress, local saturation và capability cốt lõi theo policy; `/startup` chỉ xác nhận khởi tạo hoàn tất. Digest và thông số phải thay bằng giá trị đã kiểm chứng trong môi trường thật.

## 10. Ví dụ: cache chậm nhưng database vẫn khỏe

Giả sử `catalog-api` dùng database làm nguồn sự thật và Redis để tăng tốc. Redis p99 tăng từ 5 ms lên 800 ms, timeout ở 15% request. Database vẫn khỏe nhưng không đủ capacity để nhận toàn bộ traffic nếu mọi request cache miss cùng lúc.

### 10.1. Hành vi không phù hợp

- Readiness fail trên mọi Pod chỉ vì Redis chậm.
- Liveness gọi Redis và restart tất cả Pod.
- Mọi request retry Redis nhiều lần rồi fallback sang database.
- Cache miss tạo burst query vào database làm database quá tải.

### 10.2. Hành vi được thiết kế

1. Background health checker phát hiện Redis degraded dựa trên latency/error window.
2. Circuit breaker Redis chuyển `OPEN` khi vượt threshold.
3. Cache client fail fast, không chờ timeout dài cho mọi request.
4. Dùng stale cache trong giới hạn, ví dụ 60 giây nếu nghiệp vụ chấp nhận.
5. Giới hạn concurrency đọc database cho cache miss; có request budget và backpressure.
6. Tắt hoặc giảm chức năng không thiết yếu cần cache.
7. Readiness vẫn pass nếu service còn phục vụ catalog bằng fallback an toàn và local capacity còn đủ.
8. Diagnostics báo `redis=DEGRADED`, còn metrics theo dõi stale response, fallback rate, DB QPS và latency.

### 10.3. Khi database bắt đầu chịu tải

Nếu fallback khiến DB QPS và p99 vượt guardrail:

- Giảm concurrency fallback.
- Trả 503/429 cho request không thiết yếu hoặc không thể phục vụ đúng.
- Dùng stale cache chỉ trong thời gian đã phê duyệt.
- Giữ capacity cho endpoint cốt lõi.
- Alert operator và tạm dừng rollout nếu degradation bắt đầu cùng một release.

Không chuyển từ Redis degradation sang database overload bằng cách fallback không giới hạn.

## 11. Ví dụ: payment provider chỉ timeout một phần

Một payment provider trả timeout 20% request ở region EU nhưng vẫn hoạt động ở APAC. `checkout-api` có thể dùng nhiều provider hoặc đưa payment intent vào trạng thái pending nếu hợp đồng nghiệp vụ hỗ trợ.

### 11.1. Phân loại kết quả

- Provider trả decline rõ ràng: kết quả nghiệp vụ từ chối, không retry như lỗi mạng.
- Provider timeout: chưa biết giao dịch đã được xử lý hay chưa; query trạng thái bằng idempotency key trước khi thử lại.
- Provider 5xx: có thể transient; retry giới hạn theo policy.
- Provider throttling: giảm concurrency và tôn trọng retry guidance.
- Provider unavailable toàn region: chuyển provider dự phòng chỉ khi tokenization, currency, idempotency và routing policy tương thích.

### 11.2. Không dùng fallback giả

Không đánh dấu payment thành công chỉ vì đã gửi request. Có thể lưu `PAYMENT_PENDING` nếu intent được ghi bền vững và một worker có trách nhiệm reconcile. API phải mô tả trạng thái pending rõ ràng để client không tạo đơn trùng hoặc giao hàng trước khi xác nhận.

### 11.3. Readiness

Nếu payment provider lỗi nhưng checkout service còn phục vụ giỏ hàng, xem đơn hàng, hoặc các phương thức thanh toán khác, readiness không nhất thiết fail toàn Pod. Gateway/ứng dụng cần từ chối có chọn lọc capability phụ thuộc provider lỗi.

## 12. Quan sát trạng thái degraded

Health endpoint cho biết trạng thái gần nhất; metrics và traces giúp hiểu mức độ ảnh hưởng và xu hướng.

### 12.1. Metric theo dependency

| Metric | Ý nghĩa |
|---|---|
| `dependency_request_duration_seconds` | Latency theo dependency/operation |
| `dependency_requests_total{result}` | Số request thành công, timeout, 5xx, throttled |
| `dependency_health_state` | Healthy/degraded/unavailable/unknown theo snapshot |
| `dependency_health_snapshot_age_seconds` | Độ cũ của lần health check gần nhất |
| `circuit_breaker_state` | Closed/open/half-open |
| `circuit_breaker_rejected_total` | Call bị fail-fast do breaker |
| `fallback_total{reason}` | Số lần dùng fallback và nguyên nhân |
| `fallback_data_age_seconds` | Độ cũ của dữ liệu fallback |
| `bulkhead_in_use` | Số slot/concurrency đang sử dụng |
| `bulkhead_rejected_total` | Số call bị từ chối do giới hạn tài nguyên |
| `request_shed_total{class}` | Request bị load shed theo loại |
| `queue_lag_seconds` | Độ trễ công việc bất đồng bộ |
| `business_success_rate` | Tỷ lệ hoàn thành nghiệp vụ |

Các metric là tên gợi ý. Giữ label có cardinality giới hạn như dependency, region, operation và result; không dùng raw customer ID, request ID hoặc URL động làm label.

### 12.2. Alert theo SLO và symptom

Alert nên kết hợp:

- p95/p99 latency tăng.
- Error/timeout rate tăng.
- Business success rate giảm.
- Saturation của thread pool, connection pool, CPU hoặc queue tăng.
- Circuit breaker mở kéo dài.
- Fallback rate hoặc stale data age vượt ngưỡng.
- Dependency health snapshot quá cũ.

Một alert “dependency down” không đủ để xác định impact. Cần biết request class nào bị ảnh hưởng, ở region nào, và fallback có đang giữ được SLO hay không.

### 12.3. Phân biệt symptom và cause

Ví dụ latency API tăng có thể do database chậm, cache miss, retry storm hoặc thread pool bão hòa. Trace theo từng dependency, log timeout budget còn lại và metrics pool giúp xác định nguyên nhân. Không chỉ tăng replica nếu dependency là nút thắt.

## 13. Health gate cho deployment

Trong rollout, health gate cần phát hiện release làm dependency sử dụng nhiều hơn hoặc thay đổi fallback behavior.

### 13.1. Canary theo dependency metric

Khi đưa 5% traffic vào candidate, so sánh stable và candidate:

- Request latency và error theo dependency.
- Số call trung bình trên mỗi request (để phát hiện retry amplification).
- Cache hit ratio và stale fallback rate.
- Database QPS, connection pool saturation và lock wait.
- Circuit breaker open/reject rate.
- Business success rate.

Candidate có thể trả HTTP 200 nhưng tạo gấp 5 lần query database do cache key sai. Chỉ kiểm tra Pod readiness sẽ không phát hiện vấn đề này.

### 13.2. Pause hoặc rollback

Pause rollout khi:

- Dependency saturation tăng tương quan với candidate.
- Error budget burn vượt threshold.
- Fallback/stale response vượt giới hạn nghiệp vụ.
- Circuit breaker candidate mở thường xuyên hơn stable.
- Candidate làm queue lag hoặc downstream error tăng.

Rollback binary nếu regression do code mới và phiên bản cũ vẫn tương thích dữ liệu/config. Nếu dependency đang có outage độc lập, pause/hold rollout và xử lý dependency; rollback không nhất thiết sửa được outage.

### 13.3. Recovery gate

Không promotion ngay khi dependency vừa có một probe thành công. Chờ nhiều cửa sổ ổn định, giảm concurrency half-open, kiểm tra backlog và dữ liệu stale, sau đó tăng traffic theo wave nhỏ.

## 14. Phục hồi sau degradation

Dependency chuyển từ degraded sang healthy không có nghĩa hệ thống đã phục hồi hoàn toàn. Có thể còn backlog, cache invalidation, connection pool cũ hoặc request pending.

### 14.1. Recovery sequence

1. Xác minh dependency ổn định qua nhiều cửa sổ latency/error.
2. Đặt circuit breaker sang `HALF_OPEN` và cho một số request thử nghiệm đi qua.
3. Tăng concurrency theo bước nhỏ nếu probe thành công.
4. Làm mới connection pool nếu connection cũ đã lỗi, có jitter để tránh reconnect storm.
5. Giảm dần fallback và kiểm tra freshness dữ liệu.
6. Xử lý queue backlog theo rate limit; ưu tiên tác vụ theo tuổi và nghiệp vụ.
7. Đối soát các giao dịch pending hoặc side effect chưa rõ kết quả.
8. Đưa circuit breaker về `CLOSED` khi đủ điều kiện.
9. Khôi phục capability bị tắt và theo dõi SLO.

### 14.2. Không mở toàn bộ traffic cùng lúc

Nếu 100 Pod cùng reconnect và bỏ qua cache stale trong cùng một giây, dependency có thể quá tải lần nữa. Dùng jitter, gradual ramp-up, connection pool warm-up và concurrency cap.

### 14.3. Xử lý backlog

Queue lag có thể tiếp tục tăng sau khi dependency đã khỏe vì worker vẫn bị giới hạn concurrency. Tăng consumer từ từ và bảo đảm:

- Side effect idempotent.
- Message cũ vẫn tương thích với consumer hiện tại.
- Retry/DLQ không tạo vòng lặp.
- Database và provider có capacity cho traffic nền cộng traffic trực tiếp.
- Backlog drain không làm latency người dùng tăng ngoài SLO.

## 15. Bài thực hành: dependency degraded nhưng chưa unavailable

Thực hành trong staging với dependency giả lập hoặc fault injection có kiểm soát. Không làm chậm dependency production.

1. **Dựng service mẫu.** Có API chính, cache, database và một dependency optional như recommendation.
2. **Ghi baseline.** Đo p50/p95/p99, error rate, cache hit, DB QPS, active connection và business success rate.
3. **Tạo degradation một phần.** Làm cache latency tăng hoặc trả lỗi theo tỷ lệ 10–20%, nhưng vẫn cho một số request thành công.
4. **Kiểm tra health endpoints.** Xác minh `/live` vẫn pass; `/ready` phản ánh khả năng phục vụ cốt lõi; diagnostics báo dependency degraded.
5. **Kiểm tra fallback.** Bật stale cache hoặc tắt recommendation; xác minh giới hạn freshness và response contract.
6. **Kiểm tra timeout/retry.** Tăng latency dependency; xác minh request deadline, retry budget và jitter.
7. **Kiểm tra circuit breaker.** Đưa breaker từ CLOSED sang OPEN rồi HALF_OPEN; xác minh probe/concurrency được giới hạn.
8. **Kiểm tra bulkhead.** Làm dependency phụ chậm; xác minh pool của API chính vẫn còn capacity.
9. **Tạo overload.** Tăng request để queue/connection pool gần đầy; xác minh backpressure/load shedding theo priority.
10. **Chạy Canary.** Đưa candidate vào một phần traffic; so sánh downstream QPS, fallback rate, breaker state và business metric với stable.
11. **Phục hồi dependency.** Khôi phục latency/error; xác minh gradual ramp-up, cache freshness và backlog drain.
12. **Báo cáo.** Ghi trạng thái probe, readiness, lỗi, latency, fallback, retry amplification và recovery time.

Bảng ghi nhận:

| Chỉ số | Healthy baseline | Degraded | Recovering |
|---|---:|---:|---:|
| Dependency p95/p99 latency | … | … | … |
| Dependency timeout/error rate | … | … | … |
| `/live` result | … | … | … |
| `/ready` result | … | … | … |
| Diagnostics state | … | … | … |
| Business success rate | … | … | … |
| Fallback/stale response rate | … | … | … |
| Circuit breaker state | … | … | … |
| Retry amplification | … | … | … |
| DB/connection pool saturation | … | … | … |
| Queue lag/backlog | … | … | … |
| Recovery ramp duration | … | … | … |

**Tiêu chí hoàn thành:** người học chứng minh dependency có thể degraded mà process vẫn sống; readiness không bị đánh fail chỉ vì dependency optional; request phụ thuộc dependency lỗi được timeout/fallback/load shed có kiểm soát; tài nguyên cốt lõi không bị chiếm hết; và recovery không tạo burst tải mới.

## 16. Checklist thiết kế health check cho dependency degraded

- [ ] Đã lập dependency matrix theo capability và request class.
- [ ] Đã xác định fallback có được nghiệp vụ chấp nhận, cùng giới hạn freshness.
- [ ] Liveness không phụ thuộc vào dependency ngoài theo cách gây restart storm.
- [ ] Readiness phản ánh khả năng phục vụ và local saturation, không fail vì dependency optional.
- [ ] Dependency health check có timeout, interval, threshold, hysteresis và jitter.
- [ ] Probe không tạo truy vấn nặng hoặc burst tới dependency đang yếu.
- [ ] Có trạng thái `UNKNOWN` khi telemetry stale/mất.
- [ ] Mỗi downstream call có timeout nằm trong request deadline.
- [ ] Retry có giới hạn, backoff/jitter, idempotency và retry budget.
- [ ] Circuit breaker có CLOSED/OPEN/HALF_OPEN và giới hạn probe.
- [ ] Bulkhead tách tài nguyên cho dependency quan trọng/phụ.
- [ ] Load shedding và backpressure có priority, queue limit và retry guidance.
- [ ] Không giả lập thành công cho payment, authorization hoặc nghiệp vụ quan trọng.
- [ ] Metrics bao gồm latency, error, saturation, fallback age, breaker, queue lag và business success.
- [ ] Canary gate so sánh dependency load và business metric giữa stable/candidate.
- [ ] Recovery có gradual ramp-up, connection warm-up và backlog control.
- [ ] Đã diễn tập partial failure, dependency chung toàn fleet và telemetry loss.

**Nguyên tắc vận hành:** khi dependency suy giảm, hãy đánh giá capability nào còn phục vụ an toàn. Giữ process sống nếu nó vẫn tiến triển; chỉ loại instance khỏi traffic khi readiness thực sự không còn khả năng phục vụ workload được giao. Dùng timeout, retry budget, circuit breaker, bulkhead và fallback để giới hạn tác động, rồi phục hồi traffic từ từ khi dependency ổn định.
