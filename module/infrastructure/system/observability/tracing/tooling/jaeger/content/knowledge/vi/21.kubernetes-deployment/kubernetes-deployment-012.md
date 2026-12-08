# Kiểm chứng luồng trace xuyên pod và cấu hình môi trường sau triển khai

Sau khi triển khai Jaeger v2 trên Kubernetes, việc pod ở trạng thái Running hoặc Service có endpoint chưa chứng minh rằng trace đi xuyên qua toàn bộ ứng dụng và có thể tìm kiếm trong Jaeger. Cần kiểm tra từ lúc ứng dụng tạo span, truyền trace context qua HTTP/gRPC hoặc message, gửi OTLP tới Collector, qua processor và storage exporter, đến khi Query đọc được trace. Đồng thời, cấu hình sau triển khai phải phân biệt rõ dev, staging và production để tránh gửi nhầm dữ liệu, lộ credential hoặc tạo tải ngoài dự kiến.

Bài viết trình bày quy trình kiểm chứng end-to-end giữa nhiều pod, cách xác minh trace ID và parent relationship, kiểm tra DNS/Service/port, quan sát pipeline OTLP, cũng như tổ chức ConfigMap, Secret, Resource attributes và rollout theo môi trường. Mục tiêu là tạo được bằng chứng có thể lặp lại rằng một request đi qua các service/pod dự kiến và trace xuất hiện đúng trong Jaeger.

## 1. Luồng trace xuyên pod trong Kubernetes

Một request có thể đi qua ingress, frontend, backend và một hoặc nhiều dependency. Mỗi service cần tạo span và truyền trace context tới service tiếp theo. Collector nhận OTLP và ghi dữ liệu vào storage; Query đọc dữ liệu đã lưu.

```mermaid
flowchart LR
    U["Client / test request"] --> I["Ingress / Gateway"]
    I --> A["Pod: frontend"]
    A -->|HTTP + traceparent| B["Pod: checkout"]
    B -->|gRPC + trace context| C["Pod: inventory"]
    B -->|OTLP| D["Jaeger v2 Collector"]
    A -->|OTLP| D
    C -->|OTLP| D
    D --> P["Processors / storage exporter"]
    P --> S["Trace storage"]
    S --> Q["Jaeger Query"]
    Q --> UI["Jaeger UI"]
```

Mỗi service thường chạy nhiều pod. Một trace có thể đi qua pod frontend-1, checkout-2 và inventory-3; pod name có thể khác nhau giữa các lần request. Trace ID liên kết các span thuộc cùng một trace, còn span ID và parent span ID mô tả quan hệ giữa các thao tác. Kubernetes chỉ định tuyến request tới pod; việc nối span thành một trace phụ thuộc instrumentation và propagation trong ứng dụng.

Cần phân biệt ba đường mạng:

- **Đường ứng dụng:** request đi từ pod này sang pod khác qua Kubernetes Service, ingress, gateway hoặc service mesh.
- **Đường telemetry:** ứng dụng gửi OTLP tới Collector Service, thường qua gRPC hoặc HTTP.
- **Đường truy vấn:** Jaeger Query truy cập storage và UI/API được người vận hành sử dụng.

Một request nghiệp vụ thành công không đảm bảo telemetry cũng thành công. Ứng dụng có thể gọi được inventory nhưng OTLP exporter không kết nối được Collector. Ngược lại, Collector có thể nhận span nhưng storage exporter bị lỗi, khiến trace chưa xuất hiện trong Query.

## 2. Trace context phải được truyền qua ranh giới service

OpenTelemetry dùng propagator để inject và extract context. Với W3C Trace Context, header phổ biến là `traceparent` và `tracestate`. Khi service A gọi service B, client instrumentation của A inject context vào request; server instrumentation của B extract context và tạo span con với trace ID tương ứng.

Luồng đúng:

```mermaid
sequenceDiagram
    participant A as Pod service A
    participant B as Pod service B
    A->>A: Tạo span A
    A->>B: HTTP request + traceparent
    B->>B: Extract context
    B->>B: Tạo span B, parent là span A
    B-->>A: Response
```

Khi propagation bị mất, service B có thể tạo root span mới với trace ID khác. Jaeger khi đó hiển thị hai trace độc lập dù request nghiệp vụ vẫn thành công. Các nguyên nhân thường gặp gồm:

- Client hoặc server instrumentation chưa được bật.
- Propagator ở hai phía không tương thích, ví dụ một phía chỉ đọc B3 còn phía kia chỉ gửi W3C.
- Ingress, proxy, gateway hoặc service mesh loại bỏ header trace context.
- Code tự tạo HTTP client hoặc gRPC channel nhưng chưa instrument.
- Request chạy qua thread pool, coroutine hoặc background task mà context không được truyền.
- Message producer/consumer không inject/extract context trong message metadata.
- Một service bắt đầu trace mới thay vì tiếp tục context nhận được.

Đừng chỉ kiểm tra log của service nguồn. Cần xác minh header tại ranh giới nơi request rời pod A và nơi request đi vào pod B. Với gRPC, context được truyền qua metadata; với HTTP, thường là header. Với queue hoặc event bus, context cần được lưu trong carrier của message. Trong luồng bất đồng bộ, span link có thể phù hợp hơn quan hệ cha-con trực tiếp tùy mô hình nghiệp vụ.

## 3. Kiểm tra service name và resource attributes

Jaeger nhóm span theo service name. Nếu mỗi pod tự đặt tên khác nhau, một service logic có thể xuất hiện thành nhiều service trong UI. Ngược lại, nếu tất cả ứng dụng dùng chung một tên, dependency graph không phân biệt được các thành phần.

Nên đặt `service.name` ổn định theo tên workload hoặc service logic, ví dụ `checkout` và `inventory`. Dùng các Resource attributes khác để mô tả môi trường và phiên bản:

| Attribute | Ví dụ | Mục đích |
|---|---|---|
| `service.name` | `checkout` | Tên service logic ổn định |
| `service.namespace` | `commerce` | Nhóm hoặc domain nghiệp vụ |
| `service.version` | `2.8.1` | Phân biệt bản phát hành |
| `deployment.environment.name` | `staging` | Phân biệt môi trường |
| `k8s.namespace.name` | `commerce-staging` | Namespace Kubernetes |
| `k8s.pod.name` | Tên pod thực tế | Điều tra instance cụ thể |
| `k8s.deployment.name` | `checkout` | Liên kết với workload Kubernetes |

Tên và cách phát ra Resource attributes phụ thuộc SDK, auto-instrumentation agent và Collector processor. Không giả định mọi SDK tự thêm toàn bộ thuộc tính Kubernetes. Nếu cần enrich metadata từ pod, có thể dùng Kubernetes attributes processor khi component đó có trong Collector distribution và được cấu hình quyền đọc Kubernetes API phù hợp.

Không dùng pod name làm `service.name`. Pod thay đổi khi rollout hoặc reschedule; nếu pod name trở thành service name, Jaeger sẽ tạo nhiều node cho cùng một workload và làm dependency graph phân mảnh.

## 4. Xác minh Kubernetes Service, DNS và port

Ứng dụng thường gửi OTLP tới một Kubernetes Service ổn định thay vì pod IP. Trong cùng namespace, service DNS có thể dùng tên ngắn; giữa namespace, dùng dạng FQDN:

```text
<service-name>.<namespace>.svc.cluster.local
```

Ví dụ endpoint nội bộ có thể là:

```text
jaeger-collector.observability.svc.cluster.local:4317
```

Cổng 4317 thường dùng cho OTLP/gRPC và 4318 cho OTLP/HTTP nếu Collector được cấu hình nhận trên các cổng đó. Cần kiểm tra Service port và targetPort thực tế của bản triển khai; không chỉ dựa trên cổng mặc định. Jaeger v2 distribution cần có OTLP receiver được bật trong pipeline.

Các bước kiểm tra mạng:

1. Xác nhận pod ứng dụng và Collector ở namespace mong đợi.
2. Kiểm tra Service selector có khớp label của Collector pod không.
3. Kiểm tra EndpointSlice hoặc endpoints có pod Ready không.
4. Kiểm tra port của Service ánh xạ đúng container port.
5. Kiểm tra DNS resolve từ pod nguồn.
6. Kiểm tra NetworkPolicy, service mesh authorization và firewall.
7. Kiểm tra TLS/mTLS nếu OTLP endpoint yêu cầu mã hóa hoặc xác thực.

Service có thể tồn tại nhưng không có endpoint nếu selector sai hoặc pod chưa Ready. DNS có thể resolve nhưng kết nối vẫn bị từ chối do port hoặc NetworkPolicy. Kiểm tra từ chính namespace và workload nguồn để tránh kết luận sai từ máy quản trị.

## 5. Xác minh OTLP exporter ở ứng dụng

Ứng dụng phải có SDK hoặc auto-instrumentation agent được cấu hình để export trace. Các biến môi trường phổ biến của OpenTelemetry gồm:

```text
OTEL_SERVICE_NAME=checkout
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector.observability.svc.cluster.local:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=staging
```

Đây là ví dụ minh họa. Với OTLP/gRPC, endpoint thường là host và port theo cấu hình SDK; một số SDK có quy tắc khác khi dùng biến endpoint chung và endpoint riêng cho traces. Với OTLP/HTTP, đường dẫn traces có thể được SDK tự ghép hoặc cần khai báo theo quy ước của SDK. Xác nhận cú pháp của ngôn ngữ và SDK đang sử dụng.

Nếu dùng TLS, không dùng endpoint HTTP không mã hóa khi chính sách cluster yêu cầu TLS. Cấu hình certificate, CA và authentication headers theo cách được SDK hỗ trợ. Tránh đưa token hoặc password vào manifest dạng plaintext hay log khởi động.

Kiểm tra log exporter để tìm lỗi DNS, connection refused, deadline exceeded, TLS handshake, HTTP 401/403 hoặc gRPC unavailable. Nếu ứng dụng gửi OTLP thành công nhưng trace vẫn không thấy, tiếp tục kiểm tra Collector và storage; không thay đổi sampling trước khi xác định span bị mất ở tầng nào.

## 6. Kiểm chứng trace end-to-end bằng một request có kiểm soát

Chọn một luồng nghiệp vụ đơn giản đi qua ít nhất hai service. Dùng một request test có thể nhận diện được trong log và metric. Có thể thêm một request ID nghiệp vụ riêng; không dùng request ID thay cho trace ID.

Quy trình:

1. Gửi request tới endpoint của ứng dụng qua ingress hoặc service.
2. Ghi lại thời điểm, môi trường, service nguồn và mã phản hồi.
3. Lấy trace ID từ response header, log ứng dụng hoặc instrumentation diagnostic nếu hệ thống có cung cấp.
4. Xác nhận service nguồn tạo span server và span client cho lời gọi downstream.
5. Xác nhận service đích tạo span server với cùng trace ID.
6. Kiểm tra parent span ID hoặc span link phù hợp với mô hình.
7. Xác nhận từng service export OTLP tới Collector.
8. Tìm trace ID trong Jaeger Query/UI.
9. Kiểm tra span count, duration, status và service name.
10. Đối chiếu với log và metrics của từng pod.

Một trace mẫu nên có các dấu hiệu sau:

- Một trace ID nhất quán trên các span thuộc cùng luồng đồng bộ.
- Span server ở service nguồn và span client thể hiện lời gọi đi ra.
- Span server ở service đích, có parent relationship hợp lý.
- Resource attributes phân biệt service, namespace, environment và version.
- Timestamp có thứ tự hợp lý, có tính đến clock skew.
- Status và exception event phản ánh kết quả request.

Nếu không thể lấy trace ID từ response, có thể tìm theo service, operation và khoảng thời gian hẹp, sau đó xác minh bằng attributes hoặc log correlation. Đối với production, nên có một endpoint hoặc luồng synthetic transaction an toàn, tránh tạo dữ liệu nghiệp vụ thật.

## 7. Kiểm tra span khi request đi qua nhiều pod

Kubernetes Service có thể phân phối request qua nhiều pod. Khi kiểm tra, hãy phân biệt service logic với pod instance. Ví dụ, một request đi qua pod frontend và một pod checkout cùng một pod inventory; pod instance có thể khác nhau ở mỗi lần request nhưng service logic vẫn ổn định.

Kiểm tra:

- `service.name` cho biết service logic nào tạo span.
- `k8s.pod.name` cho biết instance nào xử lý span nếu attribute được thu thập.
- `k8s.namespace.name` giúp xác định workload nằm ở namespace nào.
- `service.version` giúp phát hiện pod cũ và pod mới cùng xử lý traffic trong rollout.
- Trace ID giúp nối span qua các service.
- Parent span ID giúp xác định cây span; span link thể hiện quan hệ liên kết không nhất thiết là cha-con.

Khi một request đi qua nhiều replica của cùng service, không phải mọi lần chuyển pod đều tạo một span mới. Service mesh có thể tạo span riêng nếu được cấu hình; cần phân biệt span do mesh proxy và span do ứng dụng tạo. Hai span có thể cùng phản ánh một hop mạng ở hai góc nhìn khác nhau, không phải duplicate.

## 8. Kiểm chứng Collector pipeline và storage

Khi Collector nhận span, dữ liệu có thể đi qua nhiều processor trước khi export. Cần xác định pipeline thực tế đang chạy:

- Receiver OTLP có nhận request và tạo telemetry không?
- Batch processor có flush theo timeout và batch size không?
- Memory limiter có từ chối dữ liệu khi áp lực bộ nhớ cao không?
- Filter hoặc sampling processor có loại trace/span theo policy không?
- Exporter có kết nối được storage backend không?
- Bulk response có partial failure hoặc item-level rejection không?
- Storage có đủ disk, shard allocation và quyền ghi không?

Không phải component nào cũng có trong mọi Jaeger v2 build. Kiểm tra component được đóng gói và schema cấu hình của release đang triển khai. Log khởi động thường giúp phát hiện component không tồn tại hoặc cấu hình sai.

Phân biệt các trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| OTLP receiver accepted | Collector đã nhận telemetry theo metric/log của receiver |
| Processor output | Span còn lại sau các processor |
| Exporter success | Exporter báo xử lý thành công theo semantics của component |
| Storage indexed | Backend đã ghi document và hoàn tất điều kiện để tìm kiếm |
| Query visible | Jaeger Query trả được trace theo điều kiện tìm kiếm |

Các trạng thái không đồng nghĩa. Ví dụ, storage có thể ghi thành công nhưng trace chưa tìm thấy ngay do refresh/indexing delay. Nếu exporter báo lỗi, kiểm tra queue, retry và backend. Nếu exporter thành công nhưng Query không thấy, xác minh Query đang đọc đúng backend, index prefix, time range và sampling/filter.

## 9. Phân biệt lỗi propagation, sampling và lỗi storage

Khi thiếu một span trong trace, hãy dùng dấu hiệu để khoanh vùng:

| Dấu hiệu | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Service đích có trace ID khác service nguồn | Mất hoặc không extract trace context | Header/metadata, propagator, proxy |
| Có span client nhưng thiếu span server | Downstream chưa instrument, context bị mất hoặc span bị loại | SDK/agent, propagation, sampling |
| Không có span ở bất kỳ service nào | SDK không export, request không đi qua code được instrument | Endpoint, instrumentation, OTLP exporter |
| Collector nhận span nhưng không thấy ở storage | Processor drop, exporter lỗi hoặc backend từ chối | Pipeline, queue, exporter logs, bulk errors |
| Storage ghi nhưng Query không thấy | Sai backend/index prefix, refresh delay hoặc query filter/time range | Query config, index, time window |
| Chỉ một số pod thiếu span | Config drift, agent version khác hoặc NetworkPolicy theo pod | Deployment revision, env, pod logs |
| Trace bị chia sau ingress | Gateway/proxy loại header | Header allowlist và propagation config |

Sampling có thể làm trace bị loại trước khi tới storage. Head sampling ở SDK quyết định sớm; tail sampling tại Collector cần nhận đủ span và có thể giữ trace theo lỗi hoặc latency. Nếu dùng tail sampling, cần định tuyến span của cùng trace tới cùng sampler theo thiết kế; nếu không, sampler có thể quyết định trên dữ liệu không đầy đủ.

Không giảm hoặc tắt sampling toàn production để điều tra một request đơn lẻ. Tạo một test path có policy sampling được kiểm soát hoặc tăng tỷ lệ trong phạm vi nhỏ và thời gian ngắn theo quy trình vận hành.

## 10. Cấu hình môi trường dev, staging và production

Mỗi môi trường có thể khác endpoint, sampling, retention, resource limits và bảo mật. Nên giữ cùng cấu trúc cấu hình và thay giá trị theo môi trường bằng overlay hoặc cơ chế templating đã chuẩn hóa.

| Thuộc tính | Dev | Staging | Production |
|---|---|---|---|
| Collector endpoint | Namespace dev | Namespace staging | Endpoint production nội bộ |
| Sampling | Cao hoặc giữ toàn bộ trong test ngắn | Gần chính sách production | Theo tải và mục tiêu quan sát |
| Storage retention | Ngắn | Đủ cho kiểm thử rollout | Theo yêu cầu vận hành |
| Replicas | Ít | Gần tải dự kiến | HA theo SLO |
| Resource limits | Nhỏ, phù hợp tải test | Gần tải dự kiến | Sizing theo tải thực tế |
| Authentication/TLS | Theo chính sách dev | Bật như production nếu có thể | Bắt buộc theo chính sách bảo mật |
| Access UI | Nhóm phát triển | QA/engineering | RBAC và audit |

Không nên chỉ phân biệt môi trường bằng tên namespace. Gắn Resource attribute môi trường và tách endpoint/storage/index theo chính sách để tránh trace staging xuất hiện trong production dashboard hoặc ngược lại. Nếu dùng chung backend, cần có cơ chế phân vùng và quyền truy cập rõ ràng; tránh dùng một index prefix hoặc tenant không phân biệt môi trường khi dữ liệu có yêu cầu cô lập.

## 11. Quản lý ConfigMap và Secret

ConfigMap phù hợp cho cấu hình không nhạy cảm như endpoint, sampling policy, tên pipeline và giới hạn batch. Secret dành cho password, token, private key và credential storage. Kubernetes Secret mặc định chỉ là đối tượng API mã hóa base64 trong biểu diễn YAML; cần cấu hình encryption at rest, RBAC, secret management và hạn chế quyền đọc.

Nguyên tắc:

- Không commit secret thật vào Git hoặc Helm values công khai.
- Dùng External Secrets, Sealed Secrets hoặc secret manager nếu nền tảng hỗ trợ.
- Mount Secret dưới dạng file hoặc inject env theo chính sách; hạn chế in env vào log.
- Cấp quyền ServiceAccount tối thiểu cần thiết.
- Tách credential ghi storage khỏi credential đọc của Query nếu plugin hỗ trợ.
- Xoay vòng credential và certificate có kế hoạch.
- Kiểm tra pod mới thực sự nhận phiên bản Secret/ConfigMap dự kiến.

Thay đổi ConfigMap được mount dưới dạng volume có thể được kubelet cập nhật sau một khoảng thời gian, nhưng ứng dụng không nhất thiết tự reload cấu hình. ConfigMap được đưa qua environment variable thường không đổi trong tiến trình đang chạy. Dùng checksum annotation hoặc rollout có kiểm soát để tạo pod mới khi cấu hình thay đổi, trừ khi component có cơ chế reload được tài liệu hóa.

## 12. Quản lý cấu hình bằng Helm hoặc Kustomize

Helm values hoặc Kustomize overlays giúp dùng chung cấu trúc manifest nhưng tách giá trị theo môi trường. Ví dụ tổ chức thư mục:

```text
deploy/
  base/
    collector-deployment.yaml
    collector-service.yaml
    query-deployment.yaml
    query-service.yaml
    configmap.yaml
  overlays/
    dev/
      kustomization.yaml
      config-patch.yaml
    staging/
      kustomization.yaml
      config-patch.yaml
    production/
      kustomization.yaml
      config-patch.yaml
```

Đây là sơ đồ tổ chức minh họa, không phải yêu cầu tạo đúng cấu trúc này. Dùng convention hiện có của nhóm. Tránh copy toàn bộ manifest thành ba bản độc lập vì các bản dễ drift về image, port, probe, security context và resource limit.

Các giá trị thường khác nhau theo môi trường:

- Namespace và service DNS.
- OTLP endpoint của ứng dụng.
- Storage endpoint và index prefix.
- Sampling policy và batch timeout.
- Replica count, CPU/memory requests/limits.
- Retention và policy backup do storage quản lý.
- TLS CA, Secret reference và authentication.
- Ingress host, access policy và NetworkPolicy.

Dùng `helm template` hoặc `kustomize build` trong quy trình CI để xem manifest kết quả trước khi apply. Không render Secret thành log CI nếu output chứa giá trị nhạy cảm. Đối chiếu cấu hình thực tế trong cluster với Git để phát hiện drift.

## 13. Rollout cấu hình sau triển khai

Khi thay endpoint OTLP, sampling, storage credentials hoặc Resource attributes, cần biết pod nào đã nhận cấu hình mới. Một rollout có thể tạo giai đoạn hai phiên bản cùng phục vụ traffic; trace trong khoảng này có thể chứa nhiều service version hoặc sampling policy.

Quy trình an toàn:

1. Thay đổi overlay/values trong version control.
2. Render manifest và kiểm tra diff.
3. Kiểm tra ConfigMap/Secret reference, Service selector, port và resource limits.
4. Apply thay đổi theo quy trình release.
5. Theo dõi rollout status và pod readiness.
6. Xác nhận pod mới chạy image/config revision mong đợi.
7. Gửi synthetic request qua nhiều service.
8. Tìm trace ID và kiểm tra service version/environment attributes.
9. Kiểm tra refused spans, exporter errors, queue và backend health.
10. Rollback nếu ingestion hoặc Query không đạt điều kiện chấp nhận.

Readiness probe nên phản ánh khả năng pod nhận traffic; không dùng probe chỉ kiểm tra process còn sống nếu component chưa sẵn sàng nhận OTLP. Liveness probe quá nhạy có thể restart pod trong lúc backend chậm, làm mất queue trong RAM và tạo thêm retry. Probe endpoint phụ thuộc health extension hoặc cách đóng gói Jaeger v2; xác minh port và path của release thực tế.

## 14. Kiểm tra môi trường sau triển khai

Sau rollout, kiểm tra từ workload đến storage:

- Pod collector/query/ingester (nếu có) đã Ready và dùng đúng image.
- Service selector và EndpointSlice trỏ tới pod đúng.
- DNS từ application pod resolve đúng collector Service.
- NetworkPolicy cho phép OTLP và Query đúng hướng.
- TLS certificate còn hạn và hostname khớp endpoint.
- Ứng dụng dùng đúng endpoint, protocol và service name.
- Trace context được giữ qua ingress, service mesh và downstream.
- Collector pipeline nhận, xử lý và export span.
- Storage có thể ghi và Query có thể đọc.
- Jaeger UI tìm được trace test trong time range dự kiến.
- Resource attributes phản ánh đúng environment, namespace và version.
- Sampling policy và retention đúng với môi trường.

Nên lưu lại kết quả smoke test theo release: thời điểm, môi trường, commit/version, namespace, trace ID mẫu, service/pod xuất hiện, số span mong đợi và kết quả Query. Đây là bằng chứng để so sánh trước/sau rollout và giúp người trực xác định thời điểm bắt đầu lỗi.

## 15. Troubleshooting khi trace không đi xuyên pod

**Trường hợp 1: Request thành công nhưng trace bị chia.** Kiểm tra `traceparent` tại ranh giới service, propagator ở SDK và header allowlist của ingress/proxy. So sánh trace ID ở span client và span server.

**Trường hợp 2: Một pod không gửi telemetry.** So sánh image, env, SDK/agent version, endpoint OTLP, NetworkPolicy và log exporter giữa pod lỗi và pod khỏe. Kiểm tra readiness và Service endpoint.

**Trường hợp 3: Collector nhận nhưng storage không có trace.** Xem processor filter/sampling, memory limiter, exporter queue, retry và bulk rejection. Xác nhận exporter ghi vào backend và index prefix mà Query đang đọc.

**Trường hợp 4: Storage có dữ liệu nhưng UI không thấy.** Tìm theo trace ID trực tiếp, mở rộng time range, kiểm tra timezone, Query backend, index prefix và refresh delay. Đảm bảo Query có quyền đọc index.

**Trường hợp 5: Trace chỉ thiếu span khi rollout.** Kiểm tra ConfigMap/Secret revision, mixed service versions, sampling policy, pod termination và queue flush. Đối chiếu thời điểm pod cũ bị dừng với khoảng span bị thiếu.

**Trường hợp 6: Trace staging lẫn production.** Kiểm tra Resource attributes, endpoint Collector, namespace, tenant/index prefix và routing. Không dựa duy nhất vào tên pod để phân biệt môi trường.

## 16. Checklist smoke test sau triển khai

- [ ] Collector Service tồn tại, có endpoint Ready và đúng port OTLP.
- [ ] Application pod resolve được DNS collector.
- [ ] OTLP protocol và TLS/authentication khớp cấu hình server.
- [ ] Request test đi qua ít nhất hai service/pod.
- [ ] Trace context được inject/extract qua từng hop.
- [ ] Trace ID nhất quán với luồng đồng bộ.
- [ ] Parent span ID hoặc span link phản ánh đúng quan hệ.
- [ ] Service name ổn định và pod metadata không bị dùng thay service name.
- [ ] Collector nhận span và exporter không báo lỗi.
- [ ] Storage ghi được, Query đọc được trace.
- [ ] Trace ID test xuất hiện trong Jaeger UI với span dự kiến.
- [ ] Environment, namespace và version attributes đúng.
- [ ] ConfigMap/Secret revision đúng với release.
- [ ] Sampling, retention, resource limits và replica count phù hợp môi trường.
- [ ] Có dashboard/alert cho refused spans, exporter failures, queue, storage và Query latency.
- [ ] Có kết quả smoke test được lưu cùng release record.

Kiểm chứng luồng trace xuyên pod cần xác nhận cả propagation trong ứng dụng lẫn đường OTLP tới Jaeger. Kubernetes Service, DNS và pod readiness chỉ chứng minh khả năng định tuyến; trace ID, span ID và parent relationship mới cho thấy các thao tác đã được nối đúng. Sau triển khai, quản lý ConfigMap, Secret, Resource attributes và overlay theo môi trường giúp tránh cấu hình drift và lẫn dữ liệu. Một smoke test lặp lại được từ request đến Jaeger Query là điều kiện thực tế để xác nhận release đã hoạt động đúng.
