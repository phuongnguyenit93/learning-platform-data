# Function Compute tăng cold start hoặc vượt giới hạn concurrency

Trong Alibaba Cloud, **Function Compute (FC)** giúp ứng dụng chạy theo yêu cầu mà không cần tự vận hành ECS. Một luồng thực tế có thể bắt đầu từ API Gateway/HTTP Trigger, Object Storage Service (OSS), EventBridge, ApsaraMQ for RocketMQ hoặc một tác vụ định kỳ; Function Compute khởi chạy code Java/Python/Node.js hoặc web application Spring Boot, rồi kết nối RDS, OSS, VPC và các dịch vụ nội bộ. Khi tải tăng đột ngột, người dùng có thể gặp **p95/p99 latency tăng**, thời gian chờ khởi tạo instance dài hoặc **HTTP 429 / `ResourceExhausted`** vì thiếu khả năng xử lý đồng thời.

Bài thuộc chương **Khắc phục sự cố** trong module `CLOUD_PROVIDERS_ALIBABA`. Trong bối cảnh tích hợp ứng dụng trên Alibaba Cloud từ tài khoản, RAM, VPC, ECS, OSS và database tới container, serverless, sự kiện, bảo mật, monitoring và quản lý chi phí, chúng ta xây dựng một quy trình **phân biệt cold start, quá tải bên trong một instance, giới hạn concurrency và chậm ở dịch vụ phụ thuộc** trước khi thay đổi cấu hình.

**Hai triệu chứng khác nhau nhưng có thể cùng xuất hiện:**

- **Cold start tăng:** request phải đợi một function instance mới được chuẩn bị, runtime khởi động và ứng dụng tải dependencies. Nó làm tăng độ trễ nhưng **không đồng nghĩa** đã chạm quota.
- **Concurrency vượt giới hạn:** yêu cầu đồng thời nhiều hơn số lượng instance/CPU/memory mà FC có thể tạo hoặc mức giới hạn được cấu hình. Request có thể bị throttling **ngay cả khi code Java không có lỗi** và thậm chí không chạy vào handler.

> **Nguyên tắc xử lý:** đừng tăng đồng thời memory, instance concurrency, max instances và retry count mà chưa hiểu bottleneck. Hãy tìm dữ liệu chứng minh **request chậm ở giai đoạn nào** và **limit nào đang bị vượt**. Việc tăng concurrency ở FC có thể đẩy tải xuống RDS; việc bật minimum instances có thể giảm cold starts nhưng tăng chi phí chạy không tải.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích cold start của Function Compute và phân biệt **platform preparation → runtime initialization → application initialization → invocation duration**.
2. Đọc Function Compute **request-level metric logs, instance-level metrics, monitoring, SLS và traces** để xác định tỷ lệ cold start, thời gian khởi tạo và lỗi.
3. Phân biệt **instance concurrency**, số instance của một function, hạn mức account/region, scale-out speed và tài nguyên CPU/memory với queue/backlog.
4. Cấu hình phù hợp **Minimum Instances** của CPU elastic functions và **Provisioned Instances** của các GPU functions được hỗ trợ; hiểu chi phí, warm-up và ranh giới giữa hai cơ chế.
5. Chọn biện pháp tối ưu startup cho ZIP/JAR, custom runtime/container image và Spring Boot; đánh giá tác động đến thread safety, DB connection pool và VPC.
6. Thiết kế timeout, retry/backoff/jitter, idempotency, backpressure và async invocation để tránh biến 429 thành retry storm.
7. Xây dựng runbook chẩn đoán và kiểm thử fault injection có tiêu chí success, rollback và cost guardrails.

## 1. Kiến trúc tham chiếu: FC phục vụ HTTP và sự kiện OSS

Giả sử nền tảng bán hàng có hai function tại region được phê duyệt:

- `shop-api`: **Web Function** chạy Spring Boot trong **Custom Runtime**, nhận request qua HTTP Trigger/API Gateway, đọc RDS MySQL, ghi metadata vào OSS.
- `image-processor`: Event Function hoặc Task Function được gọi khi OSS có object mới; xử lý hình ảnh và lưu kết quả về OSS. Nếu xử lý dài, dùng asynchronous invocation theo khả năng trigger.
- CloudMonitor/SLS và ARMS hoặc OpenTelemetry quan sát function, request, dependency và downstream.

~~~mermaid
flowchart LR
  U[Người dùng] --> G[API Gateway / HTTP Trigger]
  G --> F[FC: shop-api<br/>Custom Runtime Spring Boot]
  F --> R[(ApsaraDB RDS)]
  F --> O[(OSS)]
  O --> E[OSS Trigger / EventBridge]
  E --> I[FC: image-processor]
  I --> O
  M[FC Monitoring + CloudMonitor] -. metrics .-> F
  M -. metrics .-> I
  S[SLS logs / request metrics] -. logs, cold-start fields .-> F
  S -. logs .-> I
  T[ARMS / tracing] -. dependency latency .-> R
~~~

Trong giờ thấp điểm, `shop-api` có thể không còn instance sẵn và request đầu tiên gặp cold start. Trong ngày khuyến mại, số request và số object OSS có thể tăng rất nhanh, khiến FC phải tạo instance mới. Nếu cùng account/region có nhiều function dùng chung pool/quota, cả hai luồng có thể ảnh hưởng lẫn nhau.

### 1.1. Dấu hiệu và câu hỏi đầu tiên

| Dấu hiệu | Khả năng cần kiểm tra | Bằng chứng phân biệt |
|---|---|---|
| Request đầu sau thời gian nhàn rỗi chậm, request sau nhanh | Cold start | `isColdStart=true` trong request-level metrics, log startup, latency đầu tiên |
| Mọi request chậm, kể cả warm | App hoặc dependency chậm, CPU/memory saturation | Instance-level CPU/memory, traces SQL/HTTP, application duration |
| Traffic tăng gây 429/`ResourceExhausted` | Function max instances, account/region quota hoặc tốc độ scale-out | FC invocation errors, concurrent requests/instances, Quota Center, scaling events |
| 429 do ứng dụng trả | Rate limiter hoặc dependency ở app | Request được handler nhận và trả status, app log/trace có mã 429 |
| 503 sau deploy image mới | Image pull, startup command, readiness/port, service chưa sẵn | Init logs, container startup failures, deployment diff |
| Nhiều lỗi timeout khi RDS connection pool đầy | Downstream bottleneck, concurrency mỗi instance quá cao | Hikari metrics, RDS connection count, ARMS SQL latency |
| OSS event backlog tăng nhưng HTTP API vẫn khỏe | Async trigger throughput/retry/instance quota | Async invocation events/queue age, function metrics và trigger errors |
| Chỉ một alias/version lỗi | Config hoặc release riêng, minimum instance policy khác nhau | Dimension theo qualifier, code hash, image digest và policy lịch |

**Không kết luận rằng tất cả 429 đều do FC.** API Gateway, RAM/IAM, ứng dụng, SDK gọi OSS/RDS hoặc trigger service cũng có thể trả throttling. Cần ghi chính xác **điểm phát ra response**, error code, Alibaba Cloud request ID và các dữ liệu trace liên quan.

### 1.2. Định nghĩa độ tin cậy

Đội sản phẩm có thể đặt một ví dụ SLO: 99,9% requests hợp lệ của `shop-api` trả thành công, p95 latency dưới 500 ms và p99 dưới 1.200 ms ở giờ cao điểm. Đó là **mục tiêu ví dụ**, không phải SLA FC mặc định. Với `image-processor`, SLO có thể đo bằng **thời gian từ object tạo ra đến kết quả xử lý xong** và tỷ lệ lỗi/đưa vào dead-letter queue (DLQ), thay vì latency HTTP.

**Lưu ý:** p99 không phải phép đo riêng cold start. Độ trễ tổng có thể gồm client network, gateway, queue/wait, instance preparation, application execution và downstream. Phân tích cần tách các phần có thể quan sát được.

## 2. Cold start: thực chất chậm ở đâu?

### 2.1. Vòng đời instance và request

Theo tài liệu Function Compute, instance mới được khởi tạo khi chưa có instance đủ sẵn sàng hoặc hệ thống cần scale-out. Các bước có thể gồm:

1. **Instance create / platform preparation:** cấp resource, tải code package/layers hoặc pull image container, mount/cấu hình runtime và network cần thiết.
2. **Runtime init:** khởi chạy Java runtime/JVM, Python interpreter, Node.js hoặc HTTP server của custom runtime.
3. **User/app init:** tải class, dependency injection, Spring Boot context, logging config, KMS/secret/DB clients, custom initializer, model hoặc file từ NAS/OSS.
4. **Invoke:** function xử lý request, gọi downstream, trả response.
5. **Reuse:** instance đủ điều kiện có thể xử lý request tiếp; khi không còn nhu cầu, elastic instance có thể chuyển trạng thái idle/shallow hibernation hoặc bị thu hồi theo chính sách dịch vụ.

~~~mermaid
sequenceDiagram
  participant C as Client
  participant FC as FC routing / scheduler
  participant I as New instance
  participant DB as RDS / OSS
  C->>FC: Invoke request
  alt Không có instance sẵn
    FC->>I: Create, load artifact/image
    I->>I: Runtime / JVM init
    I->>I: Spring Boot / Initializer
    Note over FC,I: Cold-start overhead
  end
  FC->>I: Dispatch request
  I->>DB: Query / SDK operation
  DB-->>I: Response
  I-->>FC: Business response
  FC-->>C: HTTP response
~~~

Một function **lâu không được gọi** dễ xuất hiện cold start nhiều lần vì elastic instance đã bị thu hồi. Tuy nhiên lịch thu hồi thực tế có thể thay đổi theo cơ chế delayed release, trạng thái hibernation và bản cập nhật nền tảng; không hardcode thời gian idle là một bảo đảm.

### 2.2. Phân biệt cold-start latency và execution latency

Giả sử cùng endpoint có hai loại request:

| Loại | Platform/runtime init | Business execution | Tổng quan sát tại FC (mô phỏng) |
|---|---:|---:|---:|
| Warm request | 0 ms | 85 ms | ~85 ms + overhead |
| Cold request | 700 ms | 90 ms | ~790 ms + overhead |
| Warm nhưng RDS quá tải | 0 ms | 1.100 ms | ~1.100 ms + overhead |
| Cold và RDS quá tải | 700 ms | 1.100 ms | ~1.800 ms + overhead |

Các thời gian là **dữ liệu mô phỏng**. Nếu chỉ có p99 tổng, có thể nhầm RDS quá tải thành cold start; nếu chỉ có `isColdStart` mà không đo duration, không biết cold start có đóng góp chính vào độ trễ hay không.

### 2.3. Những yếu tố làm init chậm

| Nhóm | Ví dụ | Biện pháp cần đo thử |
|---|---|---|
| **Artifact lớn** | ZIP/JAR nhiều dependency không sử dụng; container image nhiều layer, image pull chậm. | Rút nhỏ artifact, multi-stage build, tối ưu layers, registry cùng region khi phù hợp. |
| **Runtime/JVM** | Spring Boot scan nhiều package, class loading, reflection, GC setup. | Profile Spring startup, lazy loading chọn lọc, tối ưu dependency graph, đánh giá AOT/native khi phù hợp. |
| **CPU/memory** | Cấp quá ít vCPU làm JVM khởi động chậm; memory pressure. | Benchmark tăng specification; so chi phí với giảm cold start. |
| **Initializer** | Mở nhiều DB connections, tải cấu hình lớn, gọi API phụ thuộc chậm. | Đưa chỉ những bước thật sự cần vào init, timeout/budget và cache hợp lý. |
| **VPC/network** | DNS, vSwitch thiếu IP, security group/route, NAS mount hoặc OSS access. | Kiểm tra endpoint, vSwitch available IP, kết nối và dependency timings. |
| **External model/config** | Tải model/NAS/OSS object mỗi instance, TLS handshake dài. | Kiểm soát kích thước, local cache tạm và pre-warm khi phù hợp; không lưu state nghiệp vụ duy nhất trên disk tạm. |
| **Release/cấu hình** | Đổi version/alias làm instance mới cần khởi tạo; min-instance policy chưa có hiệu lực. | So sánh trước–sau deploy, cấu hình của alias, cold-start ratio. |

**Chú ý về Initializer:** hook có thể chuyển thao tác nặng sang giai đoạn khởi tạo trước invocation nhưng **không biến CPU work thành miễn phí**; việc init có thể vẫn tác động đến khả năng sẵn sàng khi instance mới được tạo. Chỉ kết luận cải thiện p99 sau khi đo request thực và startup metrics.

### 2.4. Tên gọi dễ nhầm trong tài liệu FC 2026

Tài liệu mới năm 2026 phân biệt rõ:

- **CPU elastic functions:** sử dụng **Minimum Instances** cao hơn 0 để giữ tài nguyên đã được chuẩn bị, giảm xác suất cold start; có thể kết hợp dynamic elastic policy theo thời gian/metric.
- **GPU functions:** ngoài elastic instances còn có mô hình **Provisioned Instances** (resident/dedicated resource pool) và mixed mode, với capacity được đặt trước theo lựa chọn hỗ trợ.
- **Instance concurrency:** số request xử lý song song trên **một instance**, nếu runtime hỗ trợ; không phải số instance tối thiểu và không tự bảo đảm không cold start.
- **Max instances / quotas:** giới hạn tạo instance của function/account/region. Tăng instance concurrency không nâng được CPU/memory hoặc vCPU quota vật lý.
- **Shallow hibernation:** trạng thái idle được dịch vụ quản lý, có cơ chế billing riêng; không đồng nhất với “không có instance nào”.

Các trang tài liệu cũ có thể dùng từ “provisioned concurrency” khi diễn giải minimum instances. Với **CPU function trên phiên bản giao diện và bảng instance types tháng 9/2026**, nên tìm cấu hình **Minimum Instances/Elastic Policy**, không tự suy rằng có thể mua dedicated Provisioned pool như GPU.

## 3. Concurrency: giới hạn nào đang bị vượt?

### 3.1. Bốn cấp cần kiểm tra

1. **Single-instance concurrency (`C`):** số requests một instance hỗ trợ cùng lúc. Theo tài liệu FC 2026, với **Custom Runtime/Custom Container** có thể cấu hình trong khoảng **1–200**; built-in runtimes không hỗ trợ tùy chỉnh instance concurrency theo cách này.
2. **Function-level max instances (`I_max`):** trần số instance một function được phép dùng. Nếu có function quota riêng thấp hơn nhu cầu, function có thể bị 429 dù account quota còn.
3. **Account/region quotas và tốc độ scale-out:** nhiều function cùng account/region chia sẻ nguồn lực; số instance có thể được tạo tức thời và **tốc độ tăng instance mỗi phút** là hai giới hạn khác nhau.
4. **Tài nguyên và downstream:** vCPU/memory quota, vSwitch IP khi kết nối VPC, RDS max connections, network throughput, external API rate limit. Khi vượt những mức này, tăng `C` đôi khi chỉ chuyển lỗi sang dependency.

### 3.2. Tính capacity lý thuyết

Giả sử một instance chạy custom runtime có thể phục vụ tối đa \(C\) concurrent requests, và đang có \(I\) instances sẵn:

\[
K_{\mathrm{theory}} = I \times C
\]

Đây là **trần số concurrent in-flight tại lớp FC**, không phải throughput (requests/second) và không bảo đảm mỗi request hoàn thành trong SLO. Nếu service CPU-bound, hoặc connection pool nhỏ, concurrency thực tế có ích có thể thấp hơn nhiều.

Với mô hình ổn định, sử dụng **Little's Law** để ước lượng:

\[
L \approx \lambda \times W
\]

- \(L\): số request trung bình đang xử lý;
- \(\lambda\): tốc độ request trung bình (request/s);
- \(W\): thời gian xử lý trung bình (s).

Ví dụ \(\lambda=160\) request/s và \(W=0{,}4\) s thì \(L \approx 64\) concurrent requests. Nếu `C=8`, tối thiểu cần \(\lceil64/8\rceil=8\) instance về mặt **số học**. Dành thêm headroom cho burst/p99, có thể chọn 12 instance đã chuẩn bị **trong bài toán lab**, rồi kiểm chứng CPU/RAM/DB và chi phí.

**Không thay thế average duration bằng p99 trong Little's Law một cách máy móc.** Để tính dự phòng cho burst, cần đo arrival rate theo cửa sổ nhỏ, concurrency peak, distribution của duration, scale-out delay và SLO. Một ví dụ 12 instances không phải cấu hình chuẩn cho mọi hệ thống.

### 3.3. Concurrency quá cao có thể gây quá tải

Nếu một Java web function đặt `C=100` trên instance cấu hình thấp:

- 100 HTTP requests có thể tranh CPU, heap, thread, file descriptors và event loop.
- HikariCP có thể giới hạn 10 kết nối; 90 request còn lại chờ pool, tăng latency và làm timeout.
- Nếu mỗi instance giữ pool 20 connections và FC scale lên 50 instances, tổng khả năng mở đến **1.000 connections** — có thể vượt RDS limit.
- Concurrent requests có thể dùng chung các Java singleton/fields/cache. Code giữ mutable request state trong instance field không thread-safe sẽ sinh race và rò dữ liệu giữa tenants.
- Memory leak hoặc full GC tác động đồng thời nhiều request; một instance lớn có thể trở thành bottleneck.

Vì vậy tăng `C` nên thực hiện **sau benchmark** và đi kèm thread safety, connection pool, async I/O, backpressure và đo p95/p99. Với workload CPU-bound, `C=1` hoặc mức thấp có thể cho kết quả tốt hơn; với I/O-bound có headroom CPU và downstream, `C>1` thường hiệu quả hơn.

### 3.4. 429: quota tuyệt đối hay tốc độ scale-out?

Tài liệu FC cập nhật tháng 9/2026 nêu các giới hạn riêng cho:

- **Burst instance count:** số instance mới có thể tạo trong một đợt tăng tải.
- **Instance growth rate:** số instance có thể thêm trong mỗi phút.
- **Regional/account capacity:** trần tổng tài nguyên, gồm vCPU/memory hoặc instance quota thực tế.
- **Function max instances:** trần do người vận hành đặt cho một function.

Đường cong tải điển hình:

~~~mermaid
flowchart LR
  A[Traffic spike] --> B{Có instance rảnh?}
  B -->|Có| C[Dispatch trên instance sẵn]
  B -->|Không| D{Có thể scale-out?}
  D -->|Có, trong burst/rate limit| E[Tạo elastic instance]
  E --> F[Cold start rồi xử lý]
  D -->|Vượt burst/rate/instance quota| G[429 / ResourceExhausted]
  G --> H[Rate limit + bounded retry / async buffer]
~~~

Một 429 có thể xảy ra **trong giai đoạn scale-out**, ngay cả trước khi số instance chạm trần quota account/region. Ngược lại, tăng quota tổng mà không cải thiện giới hạn **growth rate** có thể vẫn gặp throttling khi burst quá đột ngột. Với workloads khó dự báo, cân nhắc pre-warm đúng thời điểm và giới hạn tốc độ gửi từ trigger/upstream.

**Số liệu giới hạn tham khảo:** một số tài liệu FC công bố mặc định khoảng 100 on-demand instances/account/region và burst/growth rates khác theo vùng; tuy nhiên **Quota Center và giới hạn hiện tại trên account/function của bạn là nguồn quyết định**. Không hardcode số mặc định vào IaC hoặc capacity plan, đặc biệt khi dự án dùng GPU, account được cấp quota riêng hoặc nhiều function cùng region.

## 4. Thu thập bằng chứng: Function Compute, CloudMonitor, SLS và ARMS

Khi nhận alert "FC cold start cao" hoặc "FC throttling", bước đầu là **xác định chức năng, alias/version, region và cửa sổ thời gian**. Đừng sửa cấu hình ngay từ một biểu đồ CPU mà không biết request nào đã lỗi.

### 4.1. Ma trận telemetry

| Nguồn | Trường/chỉ số cần xem | Câu hỏi |
|---|---|---|
| **FC Monitoring / CloudMonitor** | Số lần invoke, lỗi, duration, độ trễ, instance count, concurrency, throttles, async event/queue theo chức năng đã bật. | Tải và lỗi bắt đầu tăng lúc nào? Có bị giới hạn ở platform không? |
| **FC request-level metric logs** | `isColdStart`, `instanceEvent`, request duration, error type, request ID, qualifier, instance ID theo định dạng thực tế. | Những request p99 có phải cold start không? |
| **FC instance-level metrics** | vCPU usage, memory, network, **concurrent request count** theo instance/function, khi tính năng được bật. | Có instance nào CPU/memory/concurrency bão hòa không? |
| **SLS application logs** | Spring startup, Java exceptions, dependency timeout, init steps, runtime error và custom business metrics. | Chậm do code/application init hay downstream? |
| **ARMS / OpenTelemetry** | Traces HTTP → FC → RDS/OSS; p95/p99 theo dependency, connection pool wait. | Hop nào thực sự chiếm latency? |
| **Quota Center / FC configurations** | Regional quota, max instances của function, vCPU/memory, scale-out tốc độ/burst theo tài liệu region. | Giới hạn có phải do quota được cấu hình hay limit khu vực? |
| **RDS, OSS, VPC** | RDS connection count/CPU/SQL, OSS API 429/5xx, vSwitch IP capacity/route/SG/NAT. | Tăng concurrency ở FC có làm phụ thuộc quá tải không? |
| **ActionTrail / deployment history** | Thay code/image, memory/vCPU, alias, scaling policy, roles và VPC configuration. | Sự cố trùng một thay đổi nào? |

Theo tài liệu FC tháng 8/2026, **request-level metrics** và **instance-level metrics** có định dạng riêng và chỉ quan sát được đúng những trường/tính năng đã bật. Request log `isColdStart` dùng để đánh dấu request đã đi qua toàn bộ quá trình tạo instance. Các event types cũng có thể thay đổi theo phiên bản; không suy diễn mọi request có `instanceEvent`.

**Không nhập nhằng:**
- `InvokeCount` hoặc metric tổng request không đồng nghĩa số instance cần có.
- `Instance concurrency` là giới hạn số requests cùng một instance; `Concurrent requests` là lượng dùng thực tế.
- `Duration` của application handler không mặc định bao gồm thời gian platform phải cấp phát instance.
- Một ứng dụng trả HTTP 429 có thể **đã chạy handler**; một throttling error ở FC có thể **không hề khởi động handler**.

### 4.2. Quy trình đọc dữ liệu trong console

1. Vào **Function Compute console → chọn region → Functions → chọn function**; ghi chính xác function name/qualifier, runtime, specs và alias/version đang nhận traffic.
2. Trong **Monitoring Metrics** hoặc trang monitoring chi tiết, chọn khoảng sự cố và nhóm các biểu đồ **Invocation/Error/Duration**, **Instances/Concurrency**, **Cold Start** nếu có; đối chiếu trước và sau sự cố cùng khung thời gian.
3. Trong **Logs/Log Monitoring**, kiểm tra SLS Project/Logstore được cấu hình, nguồn platform logs, invocation logs, request-level metrics và log init của runtime. Nếu không có logs, trước hết xác nhận tính năng đã bật, RAM và đường ingest.
4. Đọc **instance-level metrics** để biết một số instance có CPU/memory/network/active concurrency cao trong khi aggregate trung bình có vẻ bình thường hay không.
5. Kiểm tra **Scaling Policy**: minimum instances, elastic policies theo schedule/threshold, max instance quota và instance concurrency thực tế; nhớ **qualifier/alias** có thể khác `LATEST`.
6. Vào **Quota Center** (và trang limits FC nếu quota không nằm trong Quota Center), xác định account/region/function quotas. Ghi số liệu và screenshot đã ẩn định danh nhạy cảm.
7. Đối chiếu **Deployments/ActionTrail** và traffic từ OSS triggers/EventBridge/API Gateway; xem lỗi bắt đầu trước hay sau release/campaign.
8. Kiểm tra RDS/OSS network và lệnh gọi outbound của function để không bỏ sót bottleneck phụ thuộc.

Tên menu có thể thay đổi theo giao diện. Mục tiêu là **thu bằng chứng tương ứng**, không phải khẳng định mọi tenant đều có cùng vị trí click.

### 4.3. Chỉ số cold start cần tính

Trong một cửa sổ quan sát \(T\):

\[
\mathrm{ColdStartRatio} =
\frac{\mathrm{Requests\ with\ isColdStart=true}}
     {\mathrm{Requests\ observed\ with\ known\ flag}}
\]

Cần ghi rõ bao nhiêu request **không có trường `isColdStart`** hoặc không được ghi metric; nếu chỉ một phần request được sampled thì tỷ lệ này không mặc nhiên đại diện cho toàn bộ traffic.

Cùng với tỷ lệ, đo:

- p50/p95/p99 **end-to-end latency** cho request cold và warm.
- p95 **init/startup duration** nếu logs cho phép tách; correlation với artifact size/CPU/memory.
- Cold-start ratio theo **alias/version, region, time bucket và loại trigger**.
- Số lượng instances được tạo/mất mỗi phút và sự kiện tăng/giảm minimum instances.
- Tỷ lệ lỗi 429/`ResourceExhausted` và số request có chạy handler.
- Số requests sau deploy/idle dài và sự khác biệt giữa bình thường và peak.

**Ví dụ bảng khảo sát giả lập:**

| Phân nhóm | Requests | Cold start | p95 latency | Kết luận sơ bộ |
|---|---:|---:|---:|---|
| Trước deploy | 8.000 | 80 (1%) | 180 ms | Baseline ổn định. |
| 15 phút sau deploy | 8.000 | 1.600 (20%) | 890 ms | Release/instance churn có tương quan, kiểm tra init logs. |
| Khi traffic tăng gấp đôi | 16.000 | 2.000 (12,5%) | 1.200 ms | Có thể cần scale-out và ảnh hưởng downstream. |
| Sau prewarm | 8.000 | 120 (1,5%) | 230 ms | Đánh giá thêm error rate, cost, downstream health. |

Bảng này **không phải bằng chứng hiện thực** và không mô tả hiệu năng được Alibaba Cloud cam kết. Tỷ lệ cold start giảm chưa đủ nếu p95 warm còn cao do RDS.

### 4.4. Truy vấn SLS phục vụ điều tra

Phân tích các trường đã index trong Logstore **thực tế**. Ví dụ truy vấn mang tính khái niệm:

~~~sql
-- SLS Search/Analysis: chỉ minh họa logic.
-- Kiểm tra tên index, kiểu field và cú pháp SQL của Logstore thực tế.
* | SELECT
      count(*) AS observed_requests,
      sum(CASE WHEN "isColdStart" = true THEN 1 ELSE 0 END) AS cold_requests,
      sum(CASE WHEN "errorType" IS NOT NULL THEN 1 ELSE 0 END) AS error_requests
~~~

Nếu `isColdStart` được ingest dưới dạng **string** thay vì boolean, phải dùng điều kiện phù hợp kiểu dữ liệu, chẳng hạn `'true'` hoặc cách cast chính xác. Nếu field nested JSON không được index, cần cấu hình ingest/extraction đã kiểm thử, không copy query rồi kết luận “không có cold start” khi câu truy vấn trả 0 vì field sai.

Để điều tra từng request:

~~~text
time_utc        = 2026-11-29T07:01:11.123Z
function        = shop-api
qualifier       = prod-v3
request_id      = <FC-request-id>
instance_id     = <instance-id>
isColdStart     = true
instanceEvent   = ColdStart
business_route  = GET /api/orders/{id}
app_startup_ms  = 810  # Timer riêng của ứng dụng, không phải total FC cold start.
status          = 200
duration_ms     = <observed>
trace_id        = <trace-id>
~~~

Đây là **một event hợp nhất giả lập**, không phải mẫu payload FC chuẩn. Trong hệ thống thật, request-level logs và app logs có thể là **hai bản ghi khác nhau**; ghép theo request ID, trace ID và timestamp.

### 4.5. Tìm 429 phát ra từ đâu

1. Tại ingress, lưu **HTTP status, error code, request ID và upstream response**. Phân biệt 429 do WAF/API Gateway/rate limiter và FC.
2. Nếu FC trả lỗi `ResourceExhausted` hoặc limit error, tìm invocation log. Không có handler start log là tín hiệu hữu ích nhưng chưa đủ nếu logging bị mất.
3. Kiểm tra function max instances, regional quota, CPU/memory limits, tốc độ scale-out và lượng traffic của **các function khác cùng account/region**.
4. Nếu handler đã chạy và trả 429, kiểm tra **application rate limiter**, connection pool và SDK outbound throttling. Tăng FC quota lúc đó thường không sửa lỗi.
5. Nếu event trigger đang gọi FC bất đồng bộ, xem **async queue state/retries/max message lifetime/destinations** thay vì chỉ HTTP status của producer.
6. Đặt **evidence confidence**: đã có FC code/error rõ ràng hay chỉ suy đoán từ p99? Nếu thiếu metric, trước hết sửa monitoring hoặc dùng synthetic test.

## 5. Runbook RB-FC-COLD: Cold start tăng sau deploy hoặc idle

**Trigger:** p95/p99 tăng, tỷ lệ `isColdStart=true` tăng, nhiều instance mới hoặc init logs kéo dài; user-visible latency vượt SLO. **Owner:** service owner + platform/serverless SRE.

### 5.1. Chẩn đoán theo thứ tự tác động nhỏ nhất

1. **Định vị:** chức năng/qualifier/region, code version, image digest, specs, instance concurrency, minimum instances và mốc deploy gần nhất.
2. **Phân nhóm request:** cold vs warm. Nếu warm cũng chậm, chuyển sang RB-FC-DEPENDENCY/CONCURRENCY thay vì chỉ prewarm.
3. **Tách giai đoạn:** image/artifact download, runtime/JVM startup, application init/initializer, dependency calls, invocation; đọc event logs và profiler trước khi đổi memory.
4. **Kiểm tra tài nguyên:** vCPU/memory quá thấp? Có OOM, timeout hoặc GC cao không? Startup lỗi rồi retry có thể nhìn giống cold start nhiều lần.
5. **Kiểm tra mạng:** code/init có phải chờ DB/OSS/KMS/secret? VPC route/SG/DNS/NAS mount có bị thay đổi không?
6. **Kiểm tra scaling:** minimum instances đang 0, policy schedule chưa kích hoạt, alias khác policy, hoặc surge lớn hơn ready capacity?
7. **Chọn một thay đổi:** rollback image/cấu hình lỗi; rút nhỏ artifact; tăng CPU/memory có đo; hoặc bật minimum instances với budget cap.
8. **Đo sau change:** cold-start ratio, startup phase duration, p95/p99 ở warm/cold, error rate, instance count và chi phí idle.
9. **Duy trì rollback path:** nếu memory tăng không giúp hoặc gây cost vượt budget, quay lại specs cũ; nếu prewarm không đúng version/alias, sửa policy trước khi tăng số instance tiếp.

**Điều kiện dừng:** lỗi liên quan mất dữ liệu, key/secret, thay đổi runtime không tương thích, thiếu quyền hoặc đang có incident region-scale. Không dùng emergency action như xoá mọi function instances (FC quản lý lifecycle) hoặc xóa function rồi tạo lại để thử trong production.

### 5.2. Tối ưu artifact và runtime

**ZIP/JAR:**
- Kiểm tra dependencies và size distribution; loại test fixtures, SDK không dùng, logging bridges trùng hoặc các resource không được sử dụng.
- Với Spring Boot, đo startup trước/sau từng thay đổi; giảm component scan và tự động cấu hình không cần thiết khi có thể.
- Một web app Spring Boot lớn sẽ có nhiều bước reflection/class loading; chỉ chọn Spring AOT/native image sau khi kiểm tra độ tương thích, build pipeline, dependencies và vận hành thực.
- Giữ package nhỏ không đủ nếu app init vẫn mở hàng trăm DB connections; đo riêng startup của dependency.

**Custom Container:**
- Tối ưu image layers, giữ base image phù hợp, multi-stage build và xóa build tools khỏi runtime image.
- Sử dụng registry, VPC/network path và region hợp lý theo cấu hình; tránh pull image quá lớn hoặc tải model từ public Internet mỗi lần.
- Kiểm tra startup command/port/readiness; custom runtime phải khởi chạy HTTP server đúng contract mà FC hỗ trợ.
- Dùng immutable image digest và rollback alias/traffic có kiểm chứng; không tự động đổi nhiều config khi chưa đo nguyên nhân.

**CPU/Memory:**
- Với runtime Java, vCPU/memory đủ giúp class loading/JIT/GC thuận lợi, nhưng cấu hình lớn hơn làm tăng đơn giá theo spec.
- Kiểm thử 2–3 cấu hình ở cùng traffic/lab; so **p99 end-to-end + cold start init + chi phí trên 1.000 requests**, không tối ưu một chỉ số riêng.
- Không dùng memory ảo từ logs ứng dụng làm thay thế metric memory của FC instance.

### 5.3. Initializer, PreStop và reuse tài nguyên

Function Compute có các lifecycle hooks **Initializer** và **PreStop** trong những runtime được hỗ trợ:

- Initializer chạy khi instance được chuẩn bị và chỉ nên tạo tài nguyên dùng chung như client, cache cấu hình nhỏ hoặc DB connection pool đã giới hạn.
- PreStop giúp giải phóng kết nối, flush telemetry/buffer khi instance chuẩn bị bị thu hồi. Không dùng PreStop làm điểm lưu giao dịch bền vững duy nhất.
- Các objects giữ trong memory **có thể được reuse** giữa requests; không coi đó là database hoặc cache có consistency bền vững.
- Với multi-concurrency, các objects reuse phải **thread-safe**; hạn chế request-specific state trong static/singleton mutable fields.
- Dependency không được sẵn có ở thời điểm init có thể làm instance fail start: thiết lập timeout, retry có giới hạn và cơ chế khởi động thất bại rõ ràng.

### 5.4. Ví dụ Java/Spring Boot đo thời gian khởi động của ứng dụng

Ví dụ dưới đây **chỉ đo user-code startup trong JVM** từ lúc method `main` bắt đầu đến `ApplicationReadyEvent`. Nó **không đo** thời gian FC cấp tài nguyên, tải artifact/image hay khởi tạo JVM trước `main`. Giữ timer này trong app log để kết hợp request-level metrics của FC.

~~~java
package com.example.shop.fc;

import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;

@SpringBootApplication
public class ShopFunctionApp {
    private static final Logger LOG =
            LoggerFactory.getLogger(ShopFunctionApp.class);
    private static final AtomicLong BOOT_STARTED = new AtomicLong();

    public static void main(String[] args) {
        BOOT_STARTED.set(System.nanoTime());
        SpringApplication.run(ShopFunctionApp.class, args);
    }

    @EventListener(ApplicationReadyEvent.class)
    public void onReady() {
        long begun = BOOT_STARTED.get();
        if (begun != 0L) {
            long elapsedMillis = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - begun);
            LOG.info("event=app_startup_ready startup_ms={}", elapsedMillis);
        }
    }
}
~~~

**Giới hạn đo lường:**
- `System.nanoTime()` chỉ dùng so thời lượng **trong một process**, không so giữa instances hoặc truyền qua HTTP headers.
- ApplicationReadyEvent báo Spring Boot context sẵn, **không mặc định** bảo đảm kết nối RDS/OSS thành công hay nghiệp vụ sẵn sàng. Dùng synthetic health/business check riêng.
- Khi app được cấu hình như **Custom Runtime web function**, vẫn phải đảm bảo entrypoint, HTTP port, startup timeout, container image hoặc ZIP deploy theo Function Compute runtime guide tương ứng.
- Đừng log environment variables hoặc access tokens để “debug startup”; dùng RAM role/STS và secret injection được bảo vệ.

### 5.5. Bật Minimum Instances đúng phạm vi cho CPU function

Với web/API CPU function nhạy cảm p99, truy cập **Function Compute → Function details → Scaling Policy**:

1. Xác định **qualifier/alias** đang nhận production traffic, không chỉ `LATEST`.
2. Xem `Minimum Instances` hiện tại và dynamic policies có hiệu lực. Nếu có nhiều policy, FC lấy giá trị lớn nhất trong các policy đang active theo tài liệu.
3. Đặt minimum > 0 cho thời gian cần phục vụ, ví dụ **2 instances** trong giờ cao điểm (chỉ là giá trị lab, không phải chuẩn FC).
4. Nếu traffic theo lịch, dùng **scheduled elastic policy** và timezone đúng; **prewarm trước** giờ peak, đừng đặt đúng mốc peak rồi yêu cầu ready ngay lập tức.
5. Nếu workload biến động theo metrics, cân nhắc threshold-based policy theo instance-concurrency/memory utilization khi tính năng áp dụng.
6. Giữ **Max Instances** phù hợp để cho phép elastic overflow; không đặt minimum=2 rồi assume chỉ hai instance là đủ khi traffic tăng gấp 20.
7. Quan sát **cold-start ratio, ready capacity, p99 và idle instance billing**; lập rollback và cost alert.

**Chi phí:** FC billing 2026 tính phí instance idle/shallow hibernation theo chính sách khi minimum > 0 và có cơ chế minimum hourly charge/delayed release trong một số vùng/đợt triển khai. Bật minimum 24/7 có thể cải thiện latency nhưng làm tăng chi phí khi lưu lượng thấp. Không dùng cron ping function mỗi vài phút làm bảo đảm không cold start; một warm ping **không bảo lưu được toàn bộ capacity** và có thể tốn tiền mà không giải quyết surge.

### 5.6. GPU: Provisioned Instances khác Minimum CPU

Đối với **GPU function** cần tải model lớn, tài liệu loại instance cập nhật tháng 9/2026 mô tả mô hình **Provisioned Instances** sử dụng dedicated resource pool cho các loại GPU hỗ trợ, và **Mixed Mode** kết hợp dedicated + elastic.

- Tài nguyên provisioned được chuẩn bị trước, giảm/loại bỏ cold start cho request **nằm trong capacity đã cấp**.
- Request vượt capacity có thể bị throttling hoặc được đưa sang elastic overflow theo chế độ và cấu hình; overflow vẫn có cold start.
- Cần tính \(I_\mathrm{provisioned}\times C\), loại GPU, memory, throughput và chi phí subscription/resident resource pool.
- Không áp cấu hình dedicated GPU pool lên CPU function như thể là cùng một SKU; CPU dùng **Elastic + Minimum Instances** theo tài liệu mới.
- Nếu thay model version/image, vẫn cần đo thời gian load và rollback, đừng khẳng định “GPU provisioned = không bao giờ có latency”.

## 6. Runbook RB-FC-429: Vượt giới hạn concurrency hoặc scale-out

**Trigger:** FC trả `HTTP 429`, `ResourceExhausted` hoặc mã throttling được xác nhận; request throughput không theo kịp, instance count/quota đạt ngưỡng hoặc event queue backlog tăng. **Owner:** platform/serverless SRE, service owner, on-call; phối hợp DBA khi RDS bị ảnh hưởng.

### 6.1. Phân loại sự cố trước khi tăng quota

| Kết quả điều tra | Diễn giải | Hành động ưu tiên |
|---|---|---|
| `Max Instances` của function đặt thấp hơn nhu cầu và regional quota còn dư | **Limit do đội triển khai cố ý đặt** hoặc đã lỗi thời. | Kiểm tra mục đích giới hạn (bảo vệ DB/cost), mở rộng có approval và load test. |
| Tổng instance/vCPU/memory của account/region đạt quota | **Giới hạn cấp vùng/tài khoản**. | Giảm tải/buffer, kiểm tra Quota Center, đề nghị tăng quota khi có capacity plan. |
| Chưa chạm trần tổng nhưng 429 trong spike rất dốc | **Burst/growth limit** hoặc thiếu tài nguyên kịp thời. | Prewarm, điều tiết producer, tăng thời gian ramp, kiểm tra scale-out speed. |
| CPU/memory rất cao, concurrency/instance lớn | **Saturation trong instance**, không đơn thuần thiếu instance count. | Giảm C, tăng spec hoặc tăng instances theo benchmark; giảm thread/blocking. |
| FC invocation thành công, handler log có 429 | **Ứng dụng tự rate limit** hoặc dependency trả 429. | Kiểm tra app/API gateway/downstream; không tăng regional FC quota vô ích. |
| FC max count chưa cao nhưng vSwitch gần hết IP hoặc network lỗi | **VPC/network capacity** và tạo instance có thể thất bại. | Kiểm tra vSwitch CIDR/IP free, route, SG và region; bổ sung network capacity theo review. |
| Async queue tăng, sync HTTP không lỗi | **Producer nhanh hơn consumer** hoặc async retry kéo dài. | Điều tiết trigger, giới hạn async concurrency, xử lý DLQ/TTL, tăng capacity có kiểm soát. |
| 429 chỉ xuất hiện sau tăng `C` | Có thể FC bị tác động gián tiếp bởi code/RDS; cần xem nguồn lỗi. | Test concurrency + resource, không coi C cao là nguyên nhân trực tiếp quota account. |

**Đừng lấy một biểu đồ instance count của duy nhất function làm bằng chứng account còn quota.** Các function cùng account/region chia sẻ giới hạn vùng; vCPU/memory và scale-out tốc độ cũng có thể cản ngay khi instance count chưa chạm mức được quảng bá.

### 6.2. Quy trình trong 15 phút đầu

1. **Ack, định vị và đặt severity:** function/alias/region, trigger type, error code và mốc thời gian. SEV cao khi ảnh hưởng checkout/payment, upload hoặc event bị mất/không xử lý kịp.
2. **Phân biệt source của 429:** từ FC, gateway, ứng dụng hay service phụ thuộc. Lấy request ID, log response và request-level error khi có.
3. **Giữ bằng chứng:** time series traffic, concurrency, instance count, CPU/mem, regional quotas, scaling policy, deployments và queue lag. Không xóa logs, không hạ retention để che lỗi.
4. **Giảm nguồn tải gây bão:** bật rate limit/admission control ở upstream, phân nhóm ưu tiên, tạm hoãn batch/OSS backfill job; không tắt các luồng giao dịch quan trọng không có phương án.
5. **Ngăn retry storm:** kiểm kê retry từ client/API Gateway, SDK, trigger, queue và app. Giữ retry budget có backoff/jitter và giới hạn attempts/deadline; không cho mọi tầng tự retry 3 lần.
6. **Kiểm tra quotas/limit:** function max instances, account/region quota thực tế ở Quota Center, scale-out rate, vCPU/memory và network; nêu rõ limit bị chạm.
7. **Chọn mitigation nhỏ nhất:** tăng min instances để prewarm nếu burst có lịch; tăng function max khi DB còn dư; điều chỉnh C khi CPU/mem còn đủ; xin tăng quota nếu limit là yếu tố chính.
8. **Theo dõi sau thay đổi:** 429, user-visible SLO, attempts, CPU/mem, RDS connections, OSS errors, queue age và billing. Nếu chỉ chuyển 429 thành DB timeout, rollback phương án.
9. **Escalate:** khi bị giới hạn cấp vùng chưa mở được, outage hoặc liên quan dữ liệu, chuyển incident commander và Alibaba Cloud support qua kênh chính thức.

### 6.3. Tránh sửa nhầm cấu hình quota

Có ít nhất ba thao tác khác nhau:

- **Tăng Maximum Instances của function:** nới giới hạn do function đặt, nhưng **không** thay quota tổng của tài khoản và không tăng tốc độ scale-out khu vực.
- **Yêu cầu tăng quota ở Quota Center:** mở rộng quota dịch vụ được quản lý và phê duyệt khi có điều kiện, nhưng **không** chứng minh RDS/OSS/downstream đã có capacity.
- **Tăng Instance Concurrency:** nhiều requests trên một instance, giảm nhu cầu instance mới **khi workload phù hợp**; không cấp thêm vCPU và có thể tăng contention/memory.
- **Tăng Minimum Instances/Provisioned GPU capacity:** tăng ready capacity, giảm cold start trong baseline, nhưng có **chi phí cố định/idle** và không tự xử lý mọi burst.

Nếu không biết rõ giới hạn bị chạm, đừng thay cả bốn. Trước mỗi thay đổi ghi **hypothesis → expected metric → rollback condition → approval**, và thực hiện canary ở alias/test function phù hợp.

### 6.4. Capacity planning nhanh khi traffic tăng

Giả sử `shop-api` nhận **240 request/s** trong giờ cao điểm, thời gian xử lý trung bình **0,25 s** trên một hệ thống đã đo ổn định:

\[
L = 240 \times 0{,}25 = 60\ \text{concurrent requests}
\]

Nếu custom runtime `C=10`, cần ít nhất \(\lceil 60/10\rceil=6\) instances về mặt lý thuyết. Khi đo peak và overhead, nhóm có thể cân nhắc minimum **8 instances** trước sự kiện, cho phép elastic scale-out khi có thêm traffic và giữ limit theo regional quota/DB capacity. Nhưng:

- Nếu p99 gần 2 s hoặc số requests tăng thành 600/s chỉ trong một phút, 8 instances có thể hoàn toàn không đủ.
- Nếu mỗi instance chỉ có 0,5 vCPU, 10 concurrent CPU-heavy requests có thể làm tăng latency, khiến \(W\) và \(L\) tăng vòng lặp.
- Nếu mỗi instance có Hikari pool 15 connections, 8 instances có thể giữ tới **120 connections**; khi elastic scale tới 40 instances, tổng có thể tới **600 connections** nếu pool được dùng hết.
- Nếu function dùng account/region cùng nhiều function khác, chi phí và quota còn lại phải được chia sẻ.

**Cách đúng:** dùng load test với request shape thật, kiểm tra CPU/mem/network/DB, 429 và p99; dùng mô hình trên như **ước lượng đầu tiên**, không như SLA.

## 7. Async invocation và trigger: đừng để 429 thành event storm

Một function có thể được kích hoạt bằng OSS event, EventBridge, API Gateway, RocketMQ hoặc được gọi bằng synchronous/asynchronous API. Retry behavior **phụ thuộc invocation type**, không thể copy retry policy của HTTP cho mọi sự kiện.

### 7.1. Synchronous khác asynchronous

Theo tài liệu Function Compute **Configure a retry mechanism** và **Asynchronous invocation** (2026):

| Kiểu | Hành vi mặc định được tài liệu mô tả | Hàm ý vận hành |
|---|---|---|
| **Synchronous invocation** | FC **không tự retry** request thất bại. | Nếu client muốn retry, tự giới hạn theo idempotency/deadline/backoff. |
| **Asynchronous function errors** | Có thể retry tự động, mặc định tối đa **3 lần retry** cho handled/unhandled invocation error; điều chỉnh theo task mode. | Cần idempotent handler, DLQ/failure destination và tránh xử lý side effect trùng. |
| **Async vượt concurrency** | Tài liệu mô tả cơ chế backoff exponential và có thể retry tới **5 giờ** cho lỗi vượt concurrency. | Có nguy cơ kết quả đến trễ; phải xét **message lifetime** và deadline nghiệp vụ. |
| **Async internal/platform errors** | Hành vi riêng theo error type, có trường hợp không retry. | Không mặc định mọi lỗi đều được dịch vụ đưa lại vào queue. |
| **Callback tới destination thất bại** | Cơ chế retry khác theo loại callback/error; phải kiểm tra docs. | Có thể handler đã hoàn thành nhưng event gửi đích chưa thành công. |

Với async invocation, các giới hạn **Maximum Retries** và **Maximum Message Lifetime** phải cấu hình theo nghiệp vụ. Tài liệu 2026 nêu Maximum Retries dạng cấu hình task mode từ 0 đến 8 (mặc định 3) và Maximum Message Lifetime theo giây (mặc định **86.400 giây**) trong phạm vi hỗ trợ. **Không suy ra** một payment event luôn hợp lệ để xử lý lại sau 24 giờ.

Với OSS event hoặc nguồn trigger bên ngoài, cũng phải xem trigger's own delivery/retry semantics. Có thể có **hai lớp retries**: ở nguồn sự kiện và queue FC. Handler phải tự bảo vệ bằng event ID/idempotency key và durable dedup storage khi tạo side effect.

### 7.2. Backpressure từ nguồn và async backlog

~~~mermaid
flowchart TD
  A[OSS / EventBridge / client events] --> B[Admission / rate control]
  B --> C[FC async invocation queue]
  C --> D{FC capacity available?}
  D -->|Có| E[Invoke worker]
  D -->|Không| F[Backoff / queue / throttling]
  F --> C
  E --> G{Success?}
  G -->|Có| H[Ack / completion]
  G -->|Lỗi transient| I[Bounded retry theo policy]
  I --> C
  G -->|Lỗi permanent / TTL hết| J[Failure destination / DLQ / audit]
~~~

Sơ đồ **khái niệm**, không diễn giải chính xác mọi hop mà OSS trigger/FC internal queue triển khai. Không coi mỗi trigger event là bảo đảm exactly once.

**Thiết kế xử lý khi 1.000 objects OSS xuất hiện trong vài giây:**

1. **Đo arrival rate và backlog:** số events mới, queue oldest age, retries, DLQ/failure destination và throughput worker.
2. **Chia workload:** object nhỏ/đơn giản có thể xử lý nhanh; object lớn nên dùng task mode/async với limit và timeout phù hợp, không biến HTTP sync thành công việc 30 phút.
3. **Chọn concurrency phù hợp:** với CPU-bound image transform, C quá cao làm CPU bão hòa; có thể hiệu quả hơn khi dùng nhiều instances C thấp.
4. **Hạn chế DB connection/write load:** giới hạn number of in-flight downstream calls; lưu progress/checkpoint nếu job dài.
5. **Tách poison events:** payload không hợp lệ không nên retry vô hạn; đưa vào failure destination hoặc DLQ có owner.
6. **Idempotency:** nếu cùng object event bị phát lại, dùng object key + version/event ID theo semantics nguồn, lưu trạng thái xử lý durable để tránh tạo file/thu phí trùng.
7. **Gỡ backlog có kiểm soát:** không tăng từ 10 lên 1.000 workers tức thời khi RDS/API quota chỉ chịu 100 writes/s; áp rate limiter ở sink.
8. **Quan sát chi phí:** retries/do-over work và max message lifetime có thể làm hóa đơn và thời gian hoàn thành tăng.

### 7.3. Tình huống lỗi đặc biệt

**Function Error vs throttling:** một handler xử lý ảnh lớn bị `FunctionOOMError` không được sửa bằng cách tăng function max instances. Cần kiểm tra memory usage, image size, batch size và thuật toán; retry OOM cùng payload có thể chỉ tăng chi phí.

**Function timeout:** tăng execution timeout không giải quyết mạng bị chặn, deadlock hoặc SQL query không kết thúc. Phải đo latency, pool wait, API request timeout và có business deadline.

**Error trên asynchronous destination:** function đã xử lý event xong nhưng callback tới EventBridge/RocketMQ lỗi. Retry callback có thể gửi lại event thành công nhiều lần; consumer đích phải idempotent và có correlation ID.

**Quota hết nhưng payload còn trong queue:** cần xác minh queue retention/maximum message lifetime và trạng thái event, không nói “không mất event” khi chưa có evidence. Có thể có dead-letter hoặc discard theo cấu hình.

## 8. Downstream và VPC: concurrency không chỉ là FC

### 8.1. RDS connection budget

Với Java Spring Boot, một instance FC có thể giữ **HikariCP**. Nếu function scale-out nhanh, số kết nối dự kiến là:

\[
\mathrm{DBConnPossible} \approx
I_{\mathrm{active}}\times \mathrm{PoolMaxPerInstance}
+ \mathrm{OtherClients}
\]

Ví dụ 30 instances, mỗi pool tối đa 12, cùng 80 kết nối từ dịch vụ khác:

\[
30\times12+80=440\ \text{connections}
\]

Nếu RDS có hạn mức thấp hơn mức này, startup/requests có thể nhận `Too many connections` hoặc timeout. Hệ thống có thể sinh thêm FC instances vì request chậm, khiến connection storm nặng hơn.

Ví dụ cấu hình HikariCP nhỏ cho **lab**, không phải thông số mặc định:

~~~yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 4
      minimum-idle: 0
      connection-timeout: 1000
      validation-timeout: 1000
      max-lifetime: 1200000
~~~

- `maximum-pool-size` phải xét đồng thời số FC instances tối đa, latency truy vấn và các dịch vụ khác cùng RDS.
- `connection-timeout` là thời gian **chờ lấy connection**, không phải SQL statement execution timeout; giới hạn JDBC query/transaction riêng.
- `minimum-idle: 0` giảm số kết nối sẵn khi chưa có việc nhưng có thể làm request đầu chờ mở kết nối; phải benchmark cold/warm path.
- Với nhiều concurrent requests trên một instance, pool quá nhỏ có thể làm queue wait tăng; đừng giảm pool vô điều kiện khi throughput/SLO đòi hỏi khác.
- Nếu startup/initializer mở connection ngay lập tức, prewarm nhiều instances sẽ gây burst connection trước khi có user traffic.

### 8.2. VPC, vSwitch, IP, NAT và outbound API

Function Compute được cấu hình kết nối VPC để gọi RDS/NAS/ECS hoặc private service endpoints. Khi tăng instance count:

1. Kiểm tra **VPC/vSwitch/SG** khớp region, AZ, allowed routes; không mở `0.0.0.0/0` chỉ vì connection timeout.
2. Kiểm tra **available IP addresses** của vSwitch. Tài liệu instance concurrency FC yêu cầu ít nhất **hai IP khả dụng** khi dùng VPC; triển khai quy mô cao cần đánh giá capacity/network design rộng hơn mức tối thiểu này.
3. Nếu function gọi Internet qua NAT/EIP, kiểm tra SNAT port exhaustion, NAT throughput, DNS và proxy/cert; lỗi mạng này có thể làm cả cold và warm requests chậm.
4. Với OSS/API Alibaba Cloud, cân nhắc endpoints được hỗ trợ trong region/VPC, xác thực bằng RAM role/STS, giữ least privilege.
5. Với ACR image pull, NAS mount, OSS remote model file, xem network path đến nguồn artifact và latency ở giai đoạn init.
6. Nếu phải thay VPC/vSwitch/SG, thực hiện qua change review, kiểm tra subnet routing và các chức năng production khác, không đổi nhiều đường cùng một lúc.

### 8.3. JVM, thread safety và resource sharing

Khi tăng `Instance Concurrency` > 1:

- Code không nên giữ `currentUser`, `orderId`, raw request body hoặc token vào mutable static/singleton fields. Những fields này có thể bị requests khác ghi đè, gây **rò dữ liệu liên tenant**.
- Dùng dependency injection singleton cho **client thread-safe** và cấu hình immutable; với request context, dùng scope/context phù hợp và làm sạch sau request.
- Kiểm tra connection pool, HTTP keep-alive reuse, thread pool, blocking I/O, JVM heap/direct memory và GC; một instance nhận nhiều requests không đồng nghĩa có thêm CPU cores.
- Với CPU-heavy image processing, đo throughput và p99 khi `C=1/2/4` để chọn điểm tối ưu thay vì đặt 200.
- Bảo vệ secrets qua RAM/STS/KMS, không cache credential dài hạn khi đã hết hạn; function lifecycle không bảo đảm một instance sống mãi.
- Không tin local filesystem của instance như storage bền vững; khi FC reclaim instance, dữ liệu tạm có thể mất. Dùng OSS/RDS/NAS theo yêu cầu về persistence.

### 8.4. Thay vì tăng FC quota, có lúc cần giảm concurrency

Giả sử RDS chỉ chịu 150 query concurrency hữu ích. Một function có 50 instances, mỗi instance C=10 và code có thể gọi RDS cho từng request, về lý thuyết có **500 requests đang tranh DB**. Việc tăng FC max instances lên 100 có thể khiến backlog FC giảm tạm thời nhưng RDS latency tăng mạnh; sau đó retries sinh thêm calls.

Cần phối hợp:
- **Function max instances / instance concurrency** như guardrail phía FC;
- **Hikari max pool và query limits** để bảo vệ DB;
- **Rate limiting / semaphore / bulkhead** quanh dependency;
- **Circuit breaker** khi RDS không khả dụng, không retry đồng loạt;
- **Async buffering** cho công việc có thể chờ;
- **SLO và priority**: checkout quan trọng hơn batch image metadata nếu dùng chung RDS.

Không có một giá trị C hoặc max instances đúng cho mọi endpoint. Mục tiêu là **hoàn thành các requests có ý nghĩa trong SLO và giữ dependency ổn định**, không phải chỉ đạt 0 HTTP 429 ở FC.

## 9. Cây quyết định tổng hợp và runbook RB-FC-DEPENDENCY

Khi một alert cho thấy cả latency và 429 tăng, xác định **nguyên nhân ưu tiên** dựa trên dấu hiệu:

~~~mermaid
flowchart TD
  A[FC timeout / latency / 429 tăng] --> B{Có FC throttling code / ResourceExhausted?}
  B -->|Có| C[Quota Center + max instances + burst/growth]
  C --> D{Có chạm limit FC?}
  D -->|Có| E[RB-FC-429: load shape, quota, prewarm, producer rate]
  D -->|Chưa xác nhận| F[Kiểm tra gateway/app/OSS/RDS 429]
  B -->|Không| G{isColdStart tăng đồng thời p99?}
  G -->|Có| H[RB-FC-COLD: artifact/init/memory/min instances]
  G -->|Không| I[Đo warm latency và downstream traces]
  I --> J{DB/OSS/network hoặc app CPU chậm?}
  J -->|Có| K[RB-FC-DEPENDENCY]
  J -->|Không rõ| L[Bổ sung metrics, synthetic, trace và so timeline]
  H --> M[Canary + đo cold/warm + cost]
  E --> M
  F --> M
  K --> M
  M --> N{SLO, tính đúng đắn, chi phí đều đạt?}
  N -->|Có| O[Đóng sau observation]
  N -->|Không| P[Rollback / escalate]
~~~

### 9.1. RB-FC-DEPENDENCY: warm latency cao, chưa chứng minh cold start

**Trigger:** p99 tăng dù `isColdStart=false`, instance CPU/memory/queue wait cao, hoặc RDS/OSS/HTTP dependency chậm. **Owner:** service owner + DBA/network/platform theo dependency.

1. So sánh p95/p99 **warm requests** với **cold requests**, tách HTTP route và workload. Nếu warm đã xấu, việc bật min instances chỉ che một phần.
2. Đọc ARMS traces hoặc instrumentation app: RDS query duration, connection acquire wait, OSS request duration, DNS/TLS handshake, event processing và GC.
3. Kiểm tra instance-level CPU/memory/concurrent request count; nếu C tăng gần đây, thử giảm C tại alias canary thay vì nâng hết Max Instances.
4. Với RDS, đo connection counts, active sessions, slow SQL, pool pending, lock waits và max connections; tìm connection storm do nhiều instances mới.
5. Với network, xác minh VPC/vSwitch, IP free, SG/route/NAT, registry/OSS endpoint; phân biệt lỗi khởi tạo container với lỗi request runtime.
6. Áp **concurrency limiter/bulkhead** tại nguồn gọi, bounded retries, cache khi nghiệp vụ cho phép; tránh retry write/charge khi response timeout và commit có thể đã xảy ra.
7. Nếu lỗi xuất hiện sau release, rollback image/config/alias theo kế hoạch tương thích data; không đổi schema/secret bằng hành động vội vàng.
8. Sau mitigation, xác minh **request errors, latency, RDS pool, network errors, CPU/heap và việc xử lý đúng dữ liệu**. Nếu làm giảm FC 429 nhưng tăng timeout ở RDS, coi kết quả chưa đạt.

### 9.2. Dừng sớm một thay đổi nguy hiểm

Đội phản ứng nên **dừng và escalate** nếu:

- Đang có dấu hiệu dữ liệu ghi/charge trùng; một request đã commit nhưng client trả timeout.
- Thay alias hoặc container image có thể làm schema/serialization không tương thích.
- RDS đang quá tải mà đề xuất tăng concurrency FC thêm nhiều lần.
- Chưa biết 429 do gateway, FC hay dependency nhưng thay quota hàng loạt.
- Cần chỉnh RAM/KMS/VPC security group rộng hơn hoặc mở public access.
- Chưa có telemetry xác minh và nguồn ảnh hưởng là giao dịch trọng yếu.
- Việc nâng min instances/max instances làm chi phí vượt cap đã phê duyệt.

Khi đó, ưu tiên **giảm lưu lượng không thiết yếu, giữ bằng chứng, thông báo incident commander và chủ dữ liệu**. Không đoán thao tác an toàn chỉ vì deployment pipeline có nút rollback.

## 10. Retry, timeout và chống retry storm

### 10.1. Không retry 429 vô điều kiện

Một 429 của FC có thể cho biết đang bị giới hạn scaling. Nếu mọi client gọi lại ngay và số requests đang tăng theo cấp số nhân, dịch vụ khó phục hồi hơn.

**Policy tối thiểu cho synchronous GET hoặc một operation đã chứng minh idempotent:**

- Tối đa **hai attempts gồm lần đầu** trong ví dụ, không phải mặc định FC.
- Thử lại khi lỗi được phép (một số 429/502/503/504 và network errors), không retry 400/401/403 hoặc lỗi validation.
- Dùng **exponential backoff + full jitter** trong budget.
- Tôn trọng `Retry-After` khi có và đúng ý nghĩa, nhưng nếu vượt deadline thì không retry.
- Có **retry budget toàn route/dependency**, ví dụ không quá 5% attempts bổ sung trong một cửa sổ, cùng cap burst; không tự tạo ngân sách không giới hạn tại từng pod.
- Truyền `operation_id`/idempotency key và kiểm tra hậu điều kiện cho write/async side effects.
- Có rate limiting phía nguồn trigger để lỗi không tái phát khi scaling chưa bắt kịp.

Ví dụ pseudocode độc lập SDK:

~~~text
invokeWithBudget(operation, deadline):
    attempt = 1
    while attempt <= 2:
        if deadlineExpired() or operationCancelled():
            return DEADLINE_EXCEEDED

        result = invokeFcWithPerAttemptTimeout(min(remainingBudget(), attemptCap))
        if result.success:
            return result
        if not retryable(result.code):
            return result
        if not operation.isIdempotentOrProtected:
            return NEEDS_RECONCILIATION
        if attempt == 2:
            return result

        jitter = randomBetween(0, min(200ms, remainingBudget()))
        if not globalRetryBudget.tryConsumeOneToken():
            return RETRY_BUDGET_EXHAUSTED
        if remainingBudget() <= jitter + minimumUsefulAttemptTime + responseReserve:
            return DEADLINE_EXCEEDED

        sleep(jitter)
        attempt = attempt + 1
~~~

Pseudocode thể hiện **nguyên tắc**, không phải code FC SDK có thể chạy trực tiếp. Nếu trigger hoặc SDK đã có retry tự động, cần đưa chúng vào tổng budget; không thêm vòng lặp bên ngoài rồi tự nhân số attempts.

### 10.2. Idempotency cho OSS events, order writes và payment

**Ví dụ:** OSS gửi event `ObjectCreated` cho `invoices/INV-001.pdf`, image-processor xử lý, rồi timeout trước khi ACK. Sự kiện có thể đến lại. Nếu handler ghi result và gửi email mà không dedup, email có thể bị gửi hai lần.

Thiết kế:

1. Tạo **business operation key** ổn định: ví dụ `bucket + object key + object version/event identifier` theo nguồn event và versioning; không dùng timestamp hiện tại làm key mỗi retry.
2. Ghi trạng thái `NEW → PROCESSING → COMPLETED` trong store durable có uniqueness/transaction hoặc compare-and-swap; có lease/recovery khi worker crash.
3. Nếu event đã `COMPLETED`, không thực hiện side effects thêm, nhưng có thể trả thành công theo hợp đồng trigger.
4. Nếu side effect bên ngoài đã commit nhưng local state chưa nhận ACK, truy vấn external provider bằng idempotency key/transaction ID trước retry.
5. Đặt deadline nghiệp vụ, message lifetime, DLQ và audit; không replay hàng loạt event đã hết ý nghĩa.
6. Với shared storage, bảo vệ khỏi hai workers cùng chạy bằng unique constraint/lock/fencing, không dựa vào in-memory Boolean.

**Exactly-once delivery không được giả định.** Thiết kế cần chịu **at-least-once/replay**, đặc biệt khi platform hoặc trigger được cấu hình retry.

### 10.3. Kiểm soát burst từ nguồn gọi

Với traffic từ API Gateway hoặc ứng dụng:

- Rate-limit theo route/tenant/priority và cho phản hồi có `Retry-After` khi hợp lệ.
- Đặt max concurrency cho requests critical vs batch, tránh cùng tranh một pool RDS.
- Đối với tasks có thể trì hoãn, chuyển sang async invocation/queue có TTL, failure destination và backpressure; không biến tất cả HTTP requests thành nền việc chạy vô hạn.
- Phân phối workload theo thời gian khi có lịch marketing, thay vì bật 10.000 timers cùng giây.
- Đặt threshold cho **ngừng nhận event mới** khi queue age vượt SLO, tránh backlog không thể phục hồi.

Với OSS/EventBridge:

- Kiểm tra rate/quota của trigger service, lỗi delivery và liệu request được FC xử lý đồng bộ hay bất đồng bộ.
- Nếu nhiều objects xuất hiện cùng lúc, có thể dùng buffer/queue intermediate phù hợp để san tải khi được kiến trúc chấp thuận; không phát thêm events trùng để tăng throughput.
- Trước khi tăng parallelism, kiểm tra tài nguyên đích như RDS, NAS, OSS API limits và quota của FC account/region.

## 11. Observability, cảnh báo và thay đổi có kiểm soát

### 11.1. Dashboard cho một function production

Đề xuất chia dashboard thành năm nhóm, với **alias/version + region + trigger type** để tránh trộn các luồng khác nhau:

| Nhóm | Chỉ số / câu hỏi | Cách sử dụng |
|---|---|---|
| **User impact** | RPS, success rate, 4xx/5xx, p50/p95/p99 latency, synthetic success. | Có khách hàng bị lỗi thật không? |
| **Cold-start** | `isColdStart` ratio, startup stage durations, instance creation/churn. | Cold start có gây tail latency không? |
| **FC capacity** | Concurrent requests, instances in use, min/max, throttled requests, function/regional quotas. | Đang gần trần nào? |
| **Instance health** | vCPU/memory/network, OOM, function timeout, initialization failures. | Một instance có quá tải hoặc không ready không? |
| **Downstream + cost** | RDS connection pool wait, SQL latency, OSS errors, async queue lag, billed instance duration/cost. | Tăng FC capacity làm hệ thống khác và bill bị ảnh hưởng thế nào? |

**Metric tên gợi ý (không phải metric FC mặc định):**
`fc_cold_start_ratio`, `fc_throttled_requests_total`, `fc_instance_concurrent_requests`, `fc_app_startup_ms`, `fc_downstream_pool_wait_ms`, `fc_async_oldest_event_age_seconds` và `fc_billed_idle_instance_hours`. Mapping sang FC logs/CloudMonitor/ARMS/SLS phải được ghi trong implementation; không giả định FC tự xuất đúng những tên này.

### 11.2. Alert rules mẫu

| Alert | Điều kiện ví dụ trong lab | Hành động |
|---|---|---|
| Cold start latency cao | `cold_ratio > 10%` và p95 > SLO trong 10 phút, đủ request count. | RB-FC-COLD; so cold/warm, deploy và scaling policy. |
| FC throttling | FC `ResourceExhausted` > 1% requests trong 5 phút. | RB-FC-429; quota/function max/burst trước khi tăng limits. |
| Instance CPU / memory saturation | CPU > 85% hoặc memory > 90% kéo dài, đồng thời latency tăng. | RB-FC-DEPENDENCY; xem C/spec/GC. |
| RDS connection storm | Hikari pending tăng, RDS connection gần limit sau FC scale-out. | Rate/concurrency limit và DB runbook. |
| Async queue deadline risk | Oldest event age > 80% processing SLA. | Điều tiết producer, xử lý batch/poison events. |
| Logging gap | Không có request-level metrics dù ingress traffic còn tăng. | Sửa SLS ingest/permission/telemetry, dùng synthetic dự phòng. |
| Cost anomaly | Minimum instances > 0 ngoài giờ nhưng traffic gần 0. | Xác minh lịch, SLO và idle billing; không tự scale về 0 nếu ảnh hưởng production. |

Đây là **ngưỡng thiết kế minh họa**, không phải thông số Alibaba Cloud. Nếu 5 requests mà 1 cold, cold ratio là 20% nhưng không đủ số mẫu để kết luận một outage lớn. Với workload ít request nhưng cực kỳ quan trọng, dùng synthetic/lab test và on-call context thay vì chỉ đặt một tỷ lệ.

### 11.3. Đổi cấu hình như một experiment

Mỗi thay đổi (memory, C, min instances, max instances, image, initializer, alias) cần:

1. **Baseline:** ghi current config, alias, code hash, region/quota, RPS, cold ratio, p99, 429 và billing.
2. **Hypothesis:** ví dụ “cold requests tốn 800 ms vì Spring startup; tăng vCPU giúp p99 giảm 30%”.
3. **Change scope:** canary alias/version hoặc lab, thay **một nhóm tham số mỗi lần** khi có thể; giới hạn tài nguyên và chi phí.
4. **Load shape:** cùng tỷ lệ warm/cold, cùng đường HTTP/OSS event và kích thước payload, đủ traffic/iterations.
5. **Verification:** giảm cold-start **và** warm latency/429 không xấu hơn; downstream và security controls vẫn đạt.
6. **Rollback:** quay về image/spec/policy đã biết tốt nếu vượt ngưỡng; lưu change ID và request/log evidence.
7. **Promotion:** chỉ rollout toàn bộ sau observation và approval; tài khoản/region khác có quota hoặc VPC capacity khác, phải test riêng.

**Đặc biệt:** khi tăng `Minimum Instances`, chờ instances thực sự được chuẩn bị trước khi đọc latency rồi kết luận. Khi tăng `Max Instances`, giới hạn nguồn tải để tránh làm vỡ RDS connection capacity trong khi đo.

## 12. Chi phí và đánh đổi độ trễ

Function Compute có chi phí theo **resource spec × thời gian sử dụng và trạng thái instance**, cộng chi phí của các dịch vụ khác như SLS, network, OSS, RDS và monitoring. Tài liệu billing 2026 mô tả tính phí active/idle (shallow hibernation), minimum-instance policies và các chính sách delayed release/hourly minimum charge theo phạm vi hỗ trợ.

### 12.1. Minimum Instances giảm cold start, không phải miễn phí

Giả sử function CPU có 0 min instances và chỉ nhận 20 requests trong một giờ. Khi set minimum 2 suốt 24 giờ, một phần tài nguyên có thể được chuẩn bị sẵn để giảm cold start, nhưng **idle instance time vẫn được tính phí theo chính sách dịch vụ**. Vì đơn giá phụ thuộc vCPU/memory/region/trạng thái và billing model, không thể lấy “2 instances × 24 giờ” nhân một giá giả mà khẳng định bill thực tế.

Đội cần theo dõi:

- Cold-start ratio và user-visible p99 **trước/sau** minimum instances.
- Số giờ active/idle/shallow hibernation, instance specification và số instances được policy giữ.
- Mức tăng cost cho mỗi **1.000 requests thành công**, gồm chi phí downstream và retries.
- Lợi ích kinh doanh: giảm thời gian chờ/giảm lỗi có thực sự đáp ứng SLO?
- Ảnh hưởng của scheduled policies vào cuối tuần, đợt nghỉ lễ và giờ cao điểm khác timezone.

Nếu chạy API quan trọng theo giờ làm việc, có thể **schedule minimum > 0 trước giờ cần phục vụ**, và giảm về 0 khi không có nhu cầu nếu đã chấp nhận cold starts ngoài giờ. Với function nhận webhook 24/7, không nên scale-to-zero chỉ vì ít traffic nếu các webhook đó có SLO nghiêm ngặt.

### 12.2. Tối ưu theo toàn hệ thống

| Điều chỉnh | Có thể cải thiện | Chi phí/rủi ro |
|---|---|---|
| Rút nhỏ ZIP/JAR/image | Giảm tải artifact, tăng tốc init, ít storage/network. | Cần test dependency và reproducible build. |
| Tăng vCPU/memory | JVM startup/execution nhanh hơn. | Tăng đơn giá theo spec, có thể không sửa network bottleneck. |
| Bật min CPU instances | Giảm cold starts trong baseline capacity. | Tốn phí idle/hibernation và tác động quota. |
| Dùng provisioned GPU pool | Giảm model cold start cho capacity dành riêng. | Chi phí subscription/resident và quota GPU. |
| Tăng instance concurrency | Ít instances mới, ít cold starts cho I/O-bound. | CPU/heap/threads contention và DB pool saturation. |
| Tăng function max instances | Xử lý nhiều instances đồng thời hơn khi còn regional capacity. | Tăng tài nguyên, API/QPS downstream và chi phí, chưa tăng scale-out speed. |
| Buffer async events | Hấp thụ burst, chống 429 trực tiếp. | Tăng queue latency, TTL, DLQ, storage, complexity. |
| Tăng retries | Một số transient errors có thể hồi phục. | Khuếch đại traffic và chi phí, side effects trùng. |
| Tách accounts/regions theo kiến trúc | Cô lập quota và blast radius. | Khó quản trị data consistency, network, IAM, DR và billing. |

Đặt mục tiêu tối ưu **SLO + correctness + cost**. Một cấu hình “0 cold starts” nhưng tốn phí cố định cao và vẫn làm DB quá tải không phải phương án tốt.

## 13. Bài thực hành: khắc phục cold start và 429 cho Spring Boot FC

**Bối cảnh:** `shop-api` là Function Compute Web Function chạy Java/Spring Boot Custom Runtime ở region lab, gọi RDS MySQL hoặc mock database, đẩy log vào SLS. `image-processor` xử lý các object giả tạo bởi OSS trigger. Cần bảo đảm latency trong SLO giả lập, không gây duplicate writes khi retry và không vượt ngân sách.

**Giới hạn an toàn:** chỉ sử dụng **Alibaba Cloud lab account** và dữ liệu giả lập; không bắn tải vào function, RDS, domain hoặc OSS bucket production. Có budget cap, owner, thời điểm dọn tài nguyên và rollback plan. Mọi bước giả lập throttling nên thực hiện bằng **mock/stub hoặc quota function lab** được duyệt, không cố tình gây cạn quota chung cả region.

### 13.1. Chuẩn bị hai function và dữ liệu quan sát

1. Tạo `shop-api-lab` **Web Function** trong **Custom Runtime**, dùng CPU elastic instance, IAM/RAM role least privilege, VPC/vSwitch/SG nếu mock RDS nằm trong VPC.
2. Triển khai app Spring Boot có hai route:
   - `GET /health`: trả 200 nếu app ready, không truy cập DB và không gây write.
   - `GET /catalog/sample`: trả dữ liệu giả; có flag lab chỉ để giả lập một số calls chậm hoặc 503.
3. Bật **Function Compute monitoring**, SLS logs và request-level metrics; app ghi `event=app_startup_ready startup_ms=...`.
4. Tạo dashboard cho request count, `isColdStart` ratio, p95/p99, 429, instance concurrency/CPU/memory và logs theo alias.
5. Tạo `image-processor-lab` với OSS trigger hoặc gọi async trực tiếp theo nguồn thử đã được duyệt; thêm stable idempotency key/event ID, failure destination/DLQ nếu hỗ trợ.
6. Ghi trạng thái cấu hình đầu tiên: function max instances, instance concurrency C, vCPU/memory, minimum instances, code/image digest, version, VPC và Quota Center values.
7. Xác nhận RDS/OSS/test endpoint không có PII thật, không log token/AccessKey và có cleanup plan.

### 13.2. Bộ thử nghiệm kiểm chứng

| Test | Thao tác lab | Bằng chứng cần thu | Kết quả mong đợi |
|---|---|---|---|
| **T01 Cold baseline** | Minimum=0, gọi request sau giai đoạn idle phù hợp. | `isColdStart`, startup log, p95, instance ID. | Phân biệt cold vs warm mà không suy đoán. |
| **T02 Warm request** | Gọi vài request ổn định sau khi instance đã sẵn. | Flag cold, execution duration, dependency trace. | Warm latency thấp hơn khi startup là bottleneck. |
| **T03 Prewarm CPU** | Minimum=2 trên alias lab, chờ ready rồi test cùng shape. | Cold ratio, p99, idle cost, instance count. | Cold-start tail giảm trong capacity 2 instances. |
| **T04 Version change** | Đổi image/JAR phiên bản nhỏ với startup marker mới. | Alias/digest, time to ready, cold ratio. | Phát hiện startup/regression theo release. |
| **T05 CPU/memory** | Thử hai specs được duyệt, giữ input/traffic giống nhau. | Startup, CPU/heap, cost per request. | Chọn cấu hình tốt theo latency và cost, không chỉ max spec. |
| **T06 Instance concurrency** | So C=1, 4, 10 trên Custom Runtime. | Inflight, p99, vCPU/memory, 429, DB pool pending. | Thấy tradeoff I/O-bound vs CPU-bound. |
| **T07 Function max cap** | Dùng function lab max-instance thấp và tải mô phỏng nhỏ. | FC error code, instance count, errors không vào handler. | Phân biệt FC throttling với app 429. |
| **T08 Regional quota** | Kiểm tra Quota Center và giả lập quota response bằng mock. | Quota, request errors, scaling history. | Không tăng quota mù hoặc gây throttling account thực. |
| **T09 Scale-out spike** | Tăng RPS theo bước nhỏ, có stop condition. | Burst instances/growth, latency, 429. | Nhận ra giới hạn tốc độ scale-out khác max total. |
| **T10 RDS bottleneck** | Stub DB delay 700 ms, giới hạn pool nhỏ. | Hikari pending, warm latency, RDS/DB load. | Không đổ mọi lỗi vào cold start. |
| **T11 VPC/IP issue** | Giả lập lỗi tạo network path hoặc mock socket timeout. | VPC error, IP free, connection errors. | Không tăng min instances để sửa lỗi permission/network. |
| **T12 Async OSS burst** | Tạo 50 objects giả, điều tiết trigger theo cấu hình lab. | Async queue age, retries, completion IDs. | Không mất hoặc nhân business side effects. |
| **T13 Poison event** | Tạo một payload giả không hợp lệ. | Error type, retries, failure destination. | Dừng theo retry/TTL policy, có đường xử lý thủ công. |
| **T14 Lost response** | Mock giả lập đã ghi kết quả nhưng client timeout. | Idempotency store và object IDs. | Retry không tạo invoice/file trùng. |
| **T15 Billing** | So min=0 và min>0 trong cửa sổ quan sát. | Active/idle billed duration, số instance, bill. | Báo cáo tiết kiệm/chi phí **có nguồn**. |
| **T16 Rollback** | Quay về cấu hình canary trước thay đổi. | Old alias/config, metrics, health. | SLO và downstream không xấu đi sau rollback. |

Nếu test nào không có đủ logs/metrics, kết quả là **INCONCLUSIVE**, không tự điền PASS.

### 13.3. Ví dụ script k6 chỉ cho GET route trong lab

Dùng k6 hoặc công cụ tải tương đương **chỉ khi đã cài và được chủ môi trường phê duyệt**. Script sau là ví dụ **không có thao tác ghi và không có credential**, thiết kế ramp ngắn cho môi trường nhỏ. Không chạy vào endpoint production.

~~~javascript
import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  scenarios: {
    lab_ramp: {
      executor: 'ramping-arrival-rate',
      startRate: 1,
      timeUnit: '1s',
      preAllocatedVUs: 10,
      maxVUs: 30,
      stages: [
        { target: 3, duration: '30s' },
        { target: 10, duration: '1m' },
        { target: 3, duration: '30s' },
        { target: 0, duration: '10s' },
      ],
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.05'],
  },
};

const base = __ENV.LAB_FUNCTION_URL;

export default function () {
  if (!base || !base.startsWith('https://')) {
    throw new Error('LAB_FUNCTION_URL must be a trusted HTTPS lab endpoint');
  }

  const r = http.get(base + '/catalog/sample', {
    timeout: '3s',
    tags: { experiment: 'fc-cold-concurrency-lab' },
  });

  check(r, {
    'status 200 or expected throttling': (x) =>
      x.status === 200 || x.status === 429,
  });
  sleep(0.1);
}
~~~

**Cảnh báo thực hành:**
- Script không kiểm tra hostname nằm trong allowlist thật; người vận hành **phải tự xác minh** `LAB_FUNCTION_URL` là tài nguyên lab có quyền thử tải.
- Việc `check` cho phép 429 để đo **không có nghĩa 429 là thành công của bài lab**. Đo riêng 429 error rate và mục tiêu nghiệm thu.
- Có thể có thêm retries từ load-test client/gateway: kiểm tra cấu hình trước khi so attempts.
- Đặt RPS thấp và stop ngay nếu tăng lỗi, ảnh hưởng RDS dùng chung, vượt budget hoặc có cảnh báo quota cấp region.
- Nếu URL chứa token/signature, không in nó ra log/script/report và không commit environment variables vào repository.

### 13.4. Ví dụ báo cáo nghiệm thu

~~~yaml
# Mẫu báo cáo, KHÔNG phải FC deploy config.
experiment_id: "FC-LAB-2026-11-29-01"
environment: "lab"
region: "<approved-region>"
function: "shop-api-lab"
qualifier: "canary"
changes:
  before:
    instance_concurrency: 1
    minimum_instances: 0
  after:
    instance_concurrency: 4
    minimum_instances: 2
observations:
  requests: "<measured>"
  cold_ratio_before: "<measured>"
  cold_ratio_after: "<measured>"
  p95_before_ms: "<measured>"
  p95_after_ms: "<measured>"
  fc_429_before: "<measured>"
  fc_429_after: "<measured>"
  max_rds_connections: "<measured>"
  cost_per_1000_requests: "<measured>"
  duplicate_business_side_effects: 0
acceptance:
  user_slo_met: "<true-or-false>"
  no_throttle_regression: "<true-or-false>"
  downstream_stable: "<true-or-false>"
  budget_ok: "<true-or-false>"
  rollback_test_passed: "<true-or-false>"
status: "INCONCLUSIVE"
~~~

Đây là **schema báo cáo** để học viên điền bằng dữ liệu; giá trị `duplicate_business_side_effects: 0` chỉ là kết quả kỳ vọng cần chứng minh. `status` phải chuyển `PASS` chỉ khi có đủ evidence và người chịu trách nhiệm xác nhận.

### 13.5. Tiêu chí đạt của bài thực hành

- Phân biệt đúng FC platform 429 và app/downstream 429 bằng **error code + request/log/trace**.
- Tính được cold-start ratio từ request-level metrics có giải thích dữ liệu thiếu/sample.
- Đã thử CPU Minimum Instances/Instance Concurrency đúng runtime; không nhầm GPU Provisioned pool.
- Có capacity plan dựa trên measured QPS/latency/concurrency, giới hạn bởi DB/CPU/region quota.
- Sau tối ưu, p95/p99, error rate, 429, DB connections và bill không vượt ngưỡng cho phép.
- Async event retries và thời hạn message không làm mất/tạo trùng nghiệp vụ.
- Có canary, rollback config, incident notes và đường escalation.
- Không tạo chi phí không kiểm soát; đã dọn lab và vô hiệu các scaling policies/test triggers không dùng.

## 14. Những sai lầm phổ biến

**“Cold start tăng nên Function Compute bị outage.”** Cold start là hành vi có thể xuất hiện khi tạo instance. Chỉ khi nó ảnh hưởng SLO và có evidence mới kết luận cần biện pháp; phân biệt với lỗi init hoặc mạng.

**“Tăng `Memory` chắc chắn hết lạnh.”** VCPU/memory cao hơn có thể giúp JVM startup nhưng không sửa image pull chậm, dependency timeout hoặc startup command lỗi. Cần benchmark và theo dõi chi phí.

**“Đặt instance concurrency=200 là xử lý được 200 request/s.”** Đây là số **request đồng thời/instance**, không phải throughput. RPS phụ thuộc latency, CPU, request shape và downstream; C quá cao còn có thể tăng p99.

**“Mọi runtime đều hỗ trợ multi-concurrency.”** Trong tài liệu FC 2026, built-in runtime không hỗ trợ tùy chỉnh single-instance concurrency giống Custom Runtime/Custom Container.

**“Minimum Instances và Provisioned Instances là cùng một SKU.”** CPU elastic dùng Minimum Instances; dedicated Provisioned pool theo tài liệu instance types mới thuộc GPU functions được hỗ trợ.

**“Tăng regional quota là hết 429.”** Nếu vướng burst growth rate, function max instance cap hoặc RDS throttling thì quota tổng cao hơn không giải quyết nguyên nhân.

**“HTTP 429 chứng minh code đã chạy.”** FC có thể từ chối trước handler; gateway/app cũng có thể trả 429. Phải xác định nguồn lỗi.

**“Thấy 429 thì retry ngay cho mọi request.”** Retry đồng loạt có thể khuếch đại lỗi, nhất là event trigger có retry riêng. Bounded backoff/jitter và idempotency là cần thiết.

**“Có async queue nên event không bao giờ mất.”** Message lifetime, failure destination, DLQ, trigger delivery semantics và permissions có thể làm event bị loại/bỏ sót; cần monitoring và audit.

**“Scale up làm RDS khỏe hơn.”** Nhiều instances có thể mở nhiều connection và khiến DB bị connection storm; đo downstream trước khi tăng FC.

**“Dùng `Thread.sleep` trong initializer vài giây để tránh cold start.”** Điều này tăng thời gian sẵn sàng, không giải quyết nguyên nhân và có thể ảnh hưởng startup timeout.

**“Cứ ping định kỳ là function không bao giờ cold.”** Ping có chi phí, không bảo đảm tất cả instances hay versions được chuẩn bị và không thay thế Minimum Instances policy.

**“FC instance giống ECS lưu được state trên disk.”** Instance elastic có thể bị reclaim; local disk tạm không phải nơi lưu dữ liệu bền vững.

**“Không có log nghĩa là không có lỗi.”** FC platform throttling có thể xảy ra trước handler; còn SLS ingest/permission lỗi cũng làm mất log. Có no-data alert và metric nguồn khác.

**“Giảm cold ratio là đủ để đóng incident.”** Cần kiểm tra user-visible SLO, event completion, downstream health, độ đúng dữ liệu và bill.

## 15. Checklist production-ready

- [ ] Đã xác định function name, alias/version, region, runtime và trigger type đúng.
- [ ] Có SLO về latency/error và/hoặc completion time của async jobs, có owner và on-call.
- [ ] Có FC request-level metric logs (`isColdStart`), instance-level metrics và CloudMonitor/SLS correlation.
- [ ] Theo dõi cold vs warm latency, startup duration, errors, 429, concurrent requests và instance count.
- [ ] Đã kiểm tra quota function/account/region, burst/growth limits, vCPU/memory và VPC IP capacity.
- [ ] Biết nguồn của 429 là FC, gateway, application hay downstream.
- [ ] Custom Runtime/Container concurrency được load test với CPU/memory/DB pool và thread safety.
- [ ] CPU Minimum Instances được đặt đúng alias và lịch, có cost cap và rollback.
- [ ] GPU Provisioned Instances (nếu dùng) được tính capacity, region/hardware support và billing.
- [ ] Artifact/image/init được đo; code startup không phụ thuộc network hoặc DB vô hạn.
- [ ] Có deadline, bounded retries, jitter, retry budget và idempotency cho event/write operations.
- [ ] Async invocation/trigger có message lifetime, retries, failure destination/DLQ và queue-age alerts.
- [ ] Không tăng FC max instances vượt khả năng chịu tải của RDS/OSS/network.
- [ ] Có VPC SG/routes, RAM role/STS, secrets hygiene và SLS retention/audit phù hợp.
- [ ] Có canary/change review, đo trước–sau và stop conditions khi SLO/cost/downstream xấu đi.
- [ ] Đã thử cold-after-idle, post-deploy, peak-burst, quota cap, 429, OOM, timeout, async replay và rollback.
- [ ] Có runbook escalation và support ticket với error code, request ID, region, timestamp và quota evidence.
- [ ] Có kế hoạch cleanup lab/test functions, minimum instance policies, trigger và resource storage.

## 16. Tài liệu tham khảo chính thức

Các tài liệu Function Compute dưới đây phản ánh **giới hạn và thuật ngữ được công bố trong năm 2026**. Khi triển khai phải kiểm tra lại docs của runtime/function type, region, Quota Center, chính sách IAM và tình trạng tài khoản. Tránh sao chép cố định quota mặc định vào thiết kế production.

1. [Function Compute — Best practices for optimizing cold starts](https://www.alibabacloud.com/help/en/functioncompute/best-practice-for-reducing-cold-start-latencies) (26/06/2026): nguyên nhân cold start, package size, memory, minimum instances và latency.
2. [Function Compute — Why infrequently used functions take longer to invoke](https://www.alibabacloud.com/help/en/functioncompute/why-infrequently-used-functions-take-a-longer-period-of-time-to-invoke-1) (01/04/2026): request khi không có instance sẵn.
3. [Function Compute — Instance types and specifications](https://www.alibabacloud.com/help/en/functioncompute/instance-types-and-specifications) (24/09/2026): CPU Elastic, GPU Provisioned/Mixed Mode, memory/CPU và billing.
4. [Function Compute — Configure elastic policies for minimum instances](https://www.alibabacloud.com/help/en/functioncompute/configure-launch-snapshot-and-auto-scaling-rules) (08/07/2026): minimum instances, scheduled/threshold-based policies và các lưu ý chi phí.
5. [Function Compute — Configure instance concurrency](https://www.alibabacloud.com/help/en/functioncompute/configure-the-concurrency-of-a-single-instance) (21/08/2026): C=1–200 đối với runtime hỗ trợ, VPC/IP và `ResourceExhausted`.
6. [Function Compute — Instance scaling limits and elastic policies](https://www.alibabacloud.com/help/en/functioncompute/instance-scaling-restrictions-and-rules) (04/09/2026): burst/rate limits, function maximum và dynamic scaling.
7. [Function Compute — Quotas and limits](https://www.alibabacloud.com/help/en/functioncompute/limits-of-usage) (2026): regional/vCPU/memory quotas, function resource limits.
8. [Function Compute — Request-level metric logs](https://www.alibabacloud.com/help/en/functioncompute/request-level-metric-logs) (2026): `isColdStart`, instanceEvent và error types.
9. [Function Compute — Instance-level metrics](https://www.alibabacloud.com/help/en/functioncompute/instance-level-metrics) (04/08/2026): per-instance CPU/memory/network/concurrency.
10. [Function Compute — Instance lifecycle hook methods](https://www.alibabacloud.com/help/en/functioncompute/lifecycle-hooks-for-function-instances-4-1) (01/04/2026): Java Initializer và PreStop.
11. [Function Compute — Create a web function](https://www.alibabacloud.com/help/en/functioncompute/creating-a-web-function) (02/09/2026): Custom Runtime, Spring Boot web app, specs, startup, logging và network.
12. [Function Compute — Custom Runtime principles](https://www.alibabacloud.com/help/en/functioncompute/principles-1) (01/04/2026): startup command/port và runtime initialization.
13. [Function Compute — Asynchronous invocation](https://www.alibabacloud.com/help/en/functioncompute/fc-asynchronous-invocation) (29/10/2026): retry behavior, message lifetime và destinations.
14. [Function Compute — Configure a retry mechanism](https://www.alibabacloud.com/help/en/functioncompute/error-handling-1-2) (01/04/2026): sync không tự retry và async retry theo error type.
15. [Function Compute — Billing overview](https://www.alibabacloud.com/help/en/functioncompute/billing-overview-of-fc) (31/08/2026): active/idle billing, minimum instances và cost.
16. [Function Compute — Changes to billing and delayed instance release](https://www.alibabacloud.com/help/en/functioncompute/product-change-description-on-optimizing-function-billing-mode) (2025–2026): idle/shallow hibernation, delayed release, minimum hourly charge.
17. [Function Compute — Technology selection](https://www.alibabacloud.com/help/en/functioncompute/selection-of-method-to-create-functions) (09/09/2026): loại functions, built-in/custom runtime/container và instance concurrency.
18. [Function Compute — Handle concurrent trigger events](https://www.alibabacloud.com/help/en/functioncompute/how-to-ensure-the-function-respond-normally-under-heavy-requests) (09/09/2026): instance concurrency, prepared capacity và scale-out limits.
