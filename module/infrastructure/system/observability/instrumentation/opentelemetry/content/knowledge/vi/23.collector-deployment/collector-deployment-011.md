# OpenTelemetry Operator và cơ chế tự động chèn đo lường khi phù hợp

OpenTelemetry Operator giúp quản lý OpenTelemetry Collector và tự động chèn instrumentation vào workload Kubernetes. Với ứng dụng Java/Spring Boot, Operator có thể quản lý một hoặc nhiều Collector thông qua custom resource `OpenTelemetryCollector`, đồng thời dùng custom resource `Instrumentation` và admission webhook để thêm Java agent vào Pod khi Pod được tạo. Nhờ đó, nhóm vận hành có thể chuẩn hóa endpoint, propagator, sampler và cấu hình instrumentation theo namespace mà không phải sửa từng Docker image của ứng dụng.

Operator không thay thế OpenTelemetry SDK, Java agent hay Collector. Nó điều phối vòng đời các tài nguyên Kubernetes và thực hiện thay đổi Pod spec theo cấu hình. Java agent mới là thành phần chạy trong JVM để instrument thư viện; Collector mới là thành phần nhận, xử lý và xuất telemetry. Cần phân biệt rõ ba lớp này để triển khai, nâng cấp và xử lý lỗi đúng chỗ.

## 1. Ba thành phần trong kiến trúc

Một triển khai thường gồm ba thành phần:

1. **OpenTelemetry Operator:** controller và admission webhook theo dõi custom resources, tạo/cập nhật Collector workload và hỗ trợ auto-instrumentation.
2. **OpenTelemetry Collector:** nhận OTLP từ ứng dụng, xử lý traces/metrics/logs rồi chuyển tiếp tới backend.
3. **Java auto-instrumentation agent:** được chèn vào Pod và nạp vào JVM để tự động tạo telemetry từ các thư viện được hỗ trợ.

```mermaid
flowchart TD
    A[OpenTelemetry Operator] --> B[OpenTelemetryCollector CR]
    A --> C[Instrumentation CR]
    B --> D[Collector Deployment / DaemonSet]
    C --> E[Mutating admission webhook]
    E --> F[Spring Boot Pod được inject Java agent]
    F -->|OTLP| D
    D --> G[Processors]
    G --> H[Telemetry backend]
```

Operator điều khiển cấu hình và tài nguyên Kubernetes. Agent instrument ứng dụng tại runtime. Collector xử lý và vận chuyển telemetry. Nếu ứng dụng không được inject agent hoặc không có SDK instrumentation riêng, Collector vẫn có thể chạy bình thường nhưng sẽ không tự tạo span cho các lời gọi trong ứng dụng.

## 2. Operator quản lý điều gì?

Operator được triển khai trong Kubernetes và thường cài đặt các thành phần sau:

- Controller theo dõi custom resources.
- Custom Resource Definitions (CRDs) như `OpenTelemetryCollector` và `Instrumentation`.
- Mutating admission webhook để sửa Pod spec khi Pod được tạo nếu annotation yêu cầu instrumentation.
- RBAC và ServiceAccount để controller quản lý các tài nguyên cần thiết.
- TLS certificate/secret cho webhook theo cách cài đặt của phiên bản Operator.

Operator không tự động biến mọi workload thành workload có telemetry. Cần tạo `Instrumentation` resource và bật injection bằng annotation hoặc cơ chế cấu hình được phiên bản Operator hỗ trợ. Webhook chỉ tác động tới các Pod được admission sau khi cấu hình có hiệu lực; Pod đã chạy thường cần rollout/restart để được inject.

## 3. Cài đặt và kiểm tra Operator

Có thể cài Operator bằng Helm chart hoặc manifest phát hành chính thức. Chọn cách cài phù hợp với quy trình quản lý cluster, sau đó cố định phiên bản Operator thay vì luôn lấy tag mới nhất.

Quy trình triển khai ở mức tổng quát:

1. Kiểm tra Kubernetes version và quyền cài CRD/RBAC/webhook.
2. Chọn phiên bản Operator tương thích với Kubernetes và các CRD đang sử dụng.
3. Cài CRDs và Operator vào namespace quản trị, ví dụ `opentelemetry-operator-system`.
4. Cấu hình certificate management cho admission webhook theo hướng dẫn của bản phát hành.
5. Xác nhận Deployment, Service, webhook configuration và CRDs đã sẵn sàng.
6. Tạo `OpenTelemetryCollector` và `Instrumentation` trong namespace ứng dụng hoặc namespace observability theo thiết kế.

Các lệnh kiểm tra cơ bản:

```bash
kubectl get pods -n opentelemetry-operator-system
kubectl get crd | grep opentelemetry
kubectl get validatingwebhookconfigurations,mutatingwebhookconfigurations
```

Tên namespace và tên resource phụ thuộc cách cài đặt. Dùng namespace thực tế trong cluster. Nếu webhook chưa Ready hoặc certificate không hợp lệ, Pod admission có thể bị trì hoãn hoặc không được mutate theo cấu hình failure policy.

Không tự ý xóa CRD khi nâng cấp hoặc gỡ Operator. CRD chứa định nghĩa API cho custom resources; xóa CRD có thể ảnh hưởng tới các resource đang được quản lý. Thực hiện upgrade/rollback theo tài liệu của phiên bản đang triển khai.

## 4. `OpenTelemetryCollector` custom resource

`OpenTelemetryCollector` CR mô tả một Collector instance do Operator quản lý. Resource này thường khai báo mode triển khai, số replica, cấu hình Collector, image/version và các tùy chọn tài nguyên.

Ví dụ một gateway Collector chạy dạng Deployment:

```yaml
apiVersion: opentelemetry.io/v1beta1
kind: OpenTelemetryCollector
metadata:
  name: otel-gateway
  namespace: observability
spec:
  mode: deployment
  replicas: 2
  config:
    receivers:
      otlp:
        protocols:
          grpc:
            endpoint: 0.0.0.0:4317
          http:
            endpoint: 0.0.0.0:4318
    processors:
      memory_limiter:
        check_interval: 1s
        limit_mib: 1024
      batch:
        timeout: 5s
    exporters:
      debug:
        verbosity: basic
    service:
      pipelines:
        traces:
          receivers: [otlp]
          processors: [memory_limiter, batch]
          exporters: [debug]
        metrics:
          receivers: [otlp]
          processors: [memory_limiter, batch]
          exporters: [debug]
        logs:
          receivers: [otlp]
          processors: [memory_limiter, batch]
          exporters: [debug]
```

Ví dụ dùng `debug` exporter để kiểm tra Collector nhận dữ liệu. Không dùng debug output làm backend production. Khi triển khai thật, thay bằng exporter tương ứng và cấu hình endpoint, TLS, authentication, queue và retry phù hợp.

`apiVersion` và schema của CRD thay đổi theo phiên bản Operator. Kiểm tra CRD đã cài trong cluster và tài liệu của đúng release trước khi áp dụng manifest. Không giả định manifest từ một phiên bản cũ luôn tương thích với CRD hiện tại.

## 5. Các mode triển khai Collector

Operator hỗ trợ nhiều cách chạy Collector. Mode phù hợp phụ thuộc vị trí thu thập telemetry, lưu lượng, yêu cầu network và phạm vi xử lý.

| Mode | Cách chạy | Trường hợp thường dùng |
|---|---|---|
| `deployment` | Một nhóm Pod Collector sau Service | Gateway tập trung, xử lý và export telemetry của nhiều workload |
| `daemonset` | Một Collector Pod trên mỗi node phù hợp | Agent gần workload, thu telemetry node/container và nhận OTLP nội bộ |
| `statefulset` | Pod có identity/volume ổn định | Pipeline cần identity hoặc storage gắn với từng replica |
| `sidecar` | Collector đi cùng Pod ứng dụng | Cô lập pipeline theo workload hoặc cần đường telemetry cục bộ |

Không phải mode nào cũng phù hợp cho mọi component hoặc mọi topology. Xác minh khả năng của Operator version và giới hạn của môi trường Kubernetes trước khi chọn.

### Agent và gateway

Một kiến trúc phổ biến dùng DaemonSet làm agent và Deployment làm gateway:

- Agent nhận telemetry từ ứng dụng trên node, có thể thêm metadata Kubernetes và chuyển tiếp.
- Gateway thực hiện xử lý tập trung như tail sampling, routing, filtering hoặc export tới nhiều backend.

Với workload Java/Spring Boot, có thể gửi OTLP trực tiếp tới gateway nếu network và throughput cho phép. Nếu cần Collector gần node để giảm cross-node traffic hoặc thu host metrics/logs, dùng DaemonSet làm tầng đầu.

## 6. Kubernetes Service và endpoint Collector

Operator thường tạo Service tương ứng cho Collector CR. Tên Service có thể phụ thuộc tên custom resource, mode và phiên bản Operator. Sau khi apply CR, kiểm tra Service thật:

```bash
kubectl get svc -n observability
kubectl get pods -n observability -o wide
```

Ứng dụng trong namespace khác có thể dùng DNS đầy đủ của Service, theo dạng:

```text
http://<collector-service>.observability.svc:4318
```

Không đoán tên Service chỉ từ tên CR. Lấy tên do Operator tạo hoặc khai báo Service riêng theo thiết kế. Đảm bảo Service target đúng Pod port và NetworkPolicy cho phép traffic từ namespace ứng dụng tới Collector.

## 7. `Instrumentation` custom resource

`Instrumentation` CR mô tả cách Operator inject và cấu hình auto-instrumentation cho workload. Với Java, resource có thể chỉ định image của auto-instrumentation agent, exporter endpoint, propagators, sampler và các environment variables cần thiết.

Ví dụ cấu hình Instrumentation trong namespace `apps`:

```yaml
apiVersion: opentelemetry.io/v1alpha1
kind: Instrumentation
metadata:
  name: default
  namespace: apps
spec:
  exporter:
    endpoint: http://otel-gateway.observability.svc:4318
  propagators:
    - tracecontext
    - baggage
  sampler:
    type: parentbased_traceidratio
    argument: "0.10"
  java:
    image: ghcr.io/open-telemetry/opentelemetry-operator/autoinstrumentation-java:<compatible-version>
    env:
      - name: OTEL_EXPORTER_OTLP_PROTOCOL
        value: http/protobuf
      - name: OTEL_RESOURCE_ATTRIBUTES
        value: deployment.environment.name=production
```

`<compatible-version>` là placeholder; thay bằng tag image tương thích với Operator release, Java runtime và chính sách image registry của cluster. Không áp dụng nguyên văn placeholder này vào production.

Trong cấu hình trên, `exporter.endpoint` trỏ tới OTLP HTTP endpoint của Collector gateway. Sampler `parentbased_traceidratio` với argument `0.10` là ví dụ lấy mẫu theo tỷ lệ 10% cho trace root, đồng thời kế thừa quyết định từ parent theo semantics của sampler. Nếu triển khai tail sampling ở Collector, cần xem xét cấu hình head sampler upstream để không loại span mà tail sampler cần quan sát.

CRD `Instrumentation` và các trường trong `spec.java` phụ thuộc phiên bản Operator. Hãy kiểm tra schema được cài trong cluster; nếu field không được hỗ trợ, Kubernetes có thể từ chối manifest hoặc Operator bỏ qua cấu hình.

## 8. Bật auto-instrumentation cho Spring Boot Pod

Để yêu cầu Operator inject Java agent, thêm annotation vào metadata của Pod template trong Deployment, không chỉ đặt ở metadata của Deployment object.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: apps
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
      annotations:
        instrumentation.opentelemetry.io/inject-java: "true"
    spec:
      containers:
        - name: application
          image: registry.example.com/order-service:1.4.2
          ports:
            - name: http
              containerPort: 8080
```

Khi Pod được tạo, mutating webhook tìm `Instrumentation` resource phù hợp và sửa Pod spec để gắn Java agent. Cơ chế inject thường bổ sung init container/volume và cấu hình JVM như `JAVA_TOOL_OPTIONS`; chi tiết triển khai phụ thuộc phiên bản Operator và runtime.

Annotation có thể tham chiếu resource cụ thể thay vì `"true"`, tùy quy tắc của Operator version. Thông thường có thể dùng tên resource trong cùng namespace hoặc dạng `namespace/name` để tham chiếu resource ở namespace khác. Kiểm tra tài liệu của phiên bản trước khi dùng cross-namespace reference.

Các annotation injection phổ biến có dạng:

```yaml
instrumentation.opentelemetry.io/inject-java: "true"
```

Giá trị `"true"` thường chọn resource `Instrumentation` mặc định trong namespace của workload. Nếu namespace có nhiều Instrumentation resources, chỉ rõ resource để tránh chọn nhầm cấu hình.

## 9. Chọn container cần inject

Một Pod có thể chứa nhiều container: ứng dụng chính, proxy, sidecar hoặc helper. Không phải container nào cũng chạy Java. Khi Pod có nhiều container phù hợp hoặc annotation injection ở Pod level, hãy dùng cơ chế chọn container được Operator version hỗ trợ để giới hạn việc inject vào đúng container ứng dụng.

Kiểm tra Pod sau admission:

```bash
kubectl get pod -n apps <pod-name> -o yaml
```

Quan sát:

- Init container được thêm.
- Volume chứa agent được mount vào container đích.
- Environment variables như `JAVA_TOOL_OPTIONS` được thiết lập.
- Container không phải Java không bị sửa ngoài ý muốn.
- Image pull và volume mount thành công.

Tên annotation chọn container và cú pháp danh sách có thể thay đổi theo release. Không tự thêm annotation chưa được hỗ trợ; xác minh schema/tài liệu trước khi dùng.

## 10. Agent injection không yêu cầu sửa Docker image ứng dụng

Auto-instrumentation thường cung cấp Java agent từ image do Operator quản lý và mount agent vào Pod khi admission. Nhờ vậy, image Spring Boot có thể giữ nguyên trong khi cấu hình instrumentation được quản lý ở Kubernetes.

Điều này không có nghĩa ứng dụng không cần tương thích. Cần kiểm tra:

- Phiên bản JDK/JRE của container.
- Phiên bản Java agent được inject.
- Framework và thư viện có trong support matrix của agent.
- Chính sách image pull, registry mirror và image signing.
- Quyền của Pod và cơ chế mount volume.
- `JAVA_TOOL_OPTIONS` đã được ứng dụng hoặc entrypoint sử dụng trước đó.

Nếu ứng dụng đã có `-javaagent` khác hoặc đã tự nạp OpenTelemetry Java Agent, injection thêm một agent thứ hai có thể tạo instrumentation trùng hoặc xung đột. Hãy kiểm tra command line/JVM options và chọn một cơ chế quản lý agent rõ ràng.

## 11. Cấu hình Resource, sampler và propagators

Instrumentation CR có thể áp dụng cấu hình chung cho các ứng dụng trong namespace. Các giá trị quan trọng gồm:

- `service.name`: định danh service, cần ổn định giữa các replica.
- `service.version`: phiên bản ứng dụng để phân tích thay đổi.
- `deployment.environment.name`: môi trường như staging hoặc production.
- OTLP endpoint/protocol: đích gửi telemetry và transport.
- Propagators: ví dụ W3C Trace Context và Baggage.
- Sampler: quyết định trace nào được SDK ghi nhận trước khi export.

Resource attributes có thể được đặt qua environment variables trong `Instrumentation` resource hoặc cấu hình riêng của workload. Tránh đặt một `service.name` chung cho mọi ứng dụng nếu muốn phân biệt các service. Dùng giá trị theo workload hoặc cho phép ứng dụng override theo chính sách.

Không đưa user ID, email, token hoặc request ID có cardinality cao vào Resource. Resource mô tả service/process/deployment; dữ liệu theo request nên nằm ở span/log attributes có kiểm soát và không chứa thông tin nhạy cảm.

## 12. Endpoint và protocol giữa agent với Collector

Nếu Instrumentation CR đặt endpoint HTTP Protobuf:

```yaml
spec:
  exporter:
    endpoint: http://otel-gateway.observability.svc:4318
  java:
    env:
      - name: OTEL_EXPORTER_OTLP_PROTOCOL
        value: http/protobuf
```

Collector phải bật OTLP HTTP receiver trên cổng `4318`. Nếu dùng gRPC, endpoint thường là cổng `4317` và protocol phải tương ứng. Không thêm `/v1/traces` vào endpoint chung nếu exporter tự thêm signal path; endpoint riêng theo signal có quy tắc khác.

Kiểm tra DNS từ namespace ứng dụng, Service selector, target port, NetworkPolicy và TLS. Một Pod có thể được inject thành công nhưng không gửi telemetry được nếu endpoint không phân giải hoặc Collector không lắng nghe đúng protocol.

## 13. Cấu hình bảo mật cho Collector và agent

Không nên dùng OTLP plaintext qua mạng không tin cậy. Trong production:

- Bật TLS cho receiver của Collector.
- Cấu hình CA/trust chain và hostname phù hợp.
- Dùng authentication extension hoặc gateway auth theo topology.
- Quản lý token/client certificate bằng Kubernetes Secret hoặc secret manager.
- Chỉ mount secret vào container cần thiết.
- Giới hạn NetworkPolicy giữa ứng dụng, edge Collector và gateway.
- Không ghi credentials vào annotation hoặc ConfigMap công khai.

Nếu cần truyền header xác thực từ Java agent, dùng cơ chế cấu hình được Operator hỗ trợ và lấy giá trị từ Secret. Ví dụ về nguyên tắc:

```yaml
spec:
  java:
    env:
      - name: OTEL_EXPORTER_OTLP_HEADERS
        valueFrom:
          secretKeyRef:
            name: otel-export-credentials
            key: headers
```

Schema cho environment variables dạng `valueFrom` cần được xác nhận theo CRD `Instrumentation` của phiên bản đang dùng. Nếu CRD không chấp nhận cấu trúc này, tham chiếu Secret bằng cơ chế Pod env injection được Operator hỗ trợ hoặc cấu hình qua workload template; không chuyển secret thành plain text trong manifest.

## 14. Quyền Kubernetes và admission webhook

Operator cần quyền đọc custom resources và tạo/cập nhật các tài nguyên Collector. Admission webhook cần được Kubernetes API server gọi khi Pod được tạo. Vì vậy, triển khai phải xem xét:

- RBAC của Operator ServiceAccount.
- MutatingWebhookConfiguration và Service endpoint.
- TLS certificate và CA bundle của webhook.
- Namespace selector/object selector nếu webhook giới hạn phạm vi.
- Failure policy và tác động khi webhook không sẵn sàng.
- Quyền pull image auto-instrumentation.
- Pod security standards, volume mounts và security context.

Nếu webhook dùng `failurePolicy: Fail`, Pod matching có thể không được tạo khi webhook unavailable. Nếu dùng `Ignore`, Pod có thể được tạo mà không được inject. Chọn theo yêu cầu sẵn sàng của ứng dụng và cách phát hiện Pod chưa có instrumentation; không thay đổi failure policy chỉ để bỏ qua lỗi certificate.

## 15. Vòng đời và nâng cấp

Operator quản lý vòng đời Collector theo custom resource. Khi thay đổi cấu hình CR, Operator reconcile và cập nhật workload tương ứng. Khi thay đổi `Instrumentation` resource, các Pod mới sẽ nhận cấu hình injection mới; Pod đang chạy thường cần rollout/restart để áp dụng agent image hoặc environment mới.

Quy trình nâng cấp an toàn:

1. Kiểm tra release notes và compatibility matrix của Operator, CRDs, Collector và Java agent.
2. Backup các custom resource đang dùng.
3. Nâng cấp CRD và Operator theo đúng thứ tự tài liệu phát hành.
4. Xác minh webhook, certificate và controller readiness.
5. Nâng cấp Collector image/config trên staging.
6. Cập nhật Java agent image/version trong Instrumentation resource.
7. Rollout từng workload, kiểm tra Pod spec và JVM startup.
8. So sánh trace/metrics/logs trước và sau nâng cấp.
9. Theo dõi CPU, memory, startup time và lỗi exporter.
10. Mở rộng dần và giữ phương án rollback tương thích với CRD/API version.

Không nâng cấp Operator và đổi agent/Collector version đồng thời trên toàn bộ production nếu chưa có canary. Khi rollback, bảo đảm CRD version và Operator binary còn tương thích với custom resources đang lưu.

## 16. Khi nào nên dùng Operator auto-instrumentation?

Phù hợp khi:

- Workload chạy trên Kubernetes và nhóm vận hành quản lý được CRD/webhook.
- Nhiều ứng dụng Java cần một cấu hình instrumentation thống nhất.
- Muốn cập nhật agent hoặc endpoint qua cấu hình Kubernetes.
- Có thể chấp nhận admission mutation và kiểm soát Pod lifecycle.
- Các thư viện/framework chính nằm trong support matrix của Java agent.

Không nhất thiết phù hợp khi:

- Ứng dụng không chạy trên Kubernetes.
- Môi trường không cho phép mutating admission webhook.
- Pod security hoặc image policy không cho phép init container/volume injection.
- Ứng dụng đã có cơ chế instrumentation/agent được quản lý riêng.
- Cần instrumentation thủ công sâu cho logic nghiệp vụ hoặc thư viện không được agent hỗ trợ.

Operator injection thường là lựa chọn tốt cho auto-instrumentation chuẩn. Các span nghiệp vụ riêng vẫn có thể cần OpenTelemetry API trong code; Operator không tự hiểu logic domain của ứng dụng.

## 17. Tránh chồng lấn với Spring Boot starter hoặc SDK thủ công

Java agent được Operator inject có thể instrument HTTP server/client, JDBC, messaging và các thư viện khác. Nếu ứng dụng đồng thời thêm OpenTelemetry Spring Boot starter, tự khởi tạo SDK hoặc dùng Micrometer Tracing bridge để instrument cùng ranh giới, có thể xuất hiện span/metric trùng hoặc nhiều pipeline SDK.

Trước khi bật nhiều cơ chế, xác định:

- Ai sở hữu SDK, sampler, Resource và exporter.
- Agent module nào đang instrument HTTP, JDBC và messaging.
- Starter/bridge có tạo span cho cùng ranh giới không.
- Code ứng dụng có tự tạo server/client span trùng với auto-instrumentation không.
- Có bao nhiêu OTLP exporter đang gửi cùng dữ liệu tới Collector/backend.

Chọn một cơ chế làm owner chính cho automatic instrumentation. Nếu cần kết hợp, phân chia ranh giới rõ ràng, tắt module chồng lấn theo tài liệu đúng version và kiểm thử trace/metrics thực tế. Không thêm starter chỉ để lấy bean `OpenTelemetry` nếu nó tạo SDK thứ hai; có thể dùng API từ global instance của agent hoặc adapter bean theo thiết kế.

## 18. Kiểm tra Pod sau khi inject

Sau khi rollout Deployment:

```bash
kubectl rollout restart deployment/order-service -n apps
kubectl rollout status deployment/order-service -n apps
kubectl get pods -n apps
```

Kiểm tra Pod spec:

```bash
kubectl get pod -n apps <pod-name> -o yaml
```

Xác minh init container/volume, mount và environment variables. Sau đó xem log ứng dụng để xác nhận JVM nhận `JAVA_TOOL_OPTIONS` và agent khởi tạo. Nếu container dùng entrypoint ghi đè hoặc xóa biến môi trường, cần kiểm tra command/args thực tế.

Không kết luận auto-instrumentation hoạt động chỉ vì annotation xuất hiện trong Deployment. Annotation chỉ là yêu cầu cho webhook; phải xác minh Pod đã được mutate và agent thực sự được nạp trong JVM.

## 19. Kiểm tra telemetry end-to-end

Một quy trình kiểm tra sau triển khai:

1. Xác nhận Operator controller và admission webhook Ready.
2. Xác nhận `Instrumentation` CR được chấp nhận và có đúng endpoint/sampler/propagators.
3. Xác nhận `OpenTelemetryCollector` CR reconcile thành workload và Service.
4. Xác nhận Pod Spring Boot được mutate và Java agent được nạp.
5. Gửi một request HTTP đại diện tới ứng dụng.
6. Kiểm tra server span và client/database span được tạo.
7. Kiểm tra trace ID được propagation qua service downstream.
8. Kiểm tra Collector receiver nhận OTLP và pipeline xử lý dữ liệu.
9. Kiểm tra exporter đưa telemetry tới backend.
10. Kiểm tra Resource `service.name`, `service.version` và environment đúng.
11. Kiểm tra sampling và log correlation theo cấu hình.
12. Đo overhead CPU, memory, startup và latency sau khi bật agent.

Nếu traces tới backend nhưng metrics/logs không có, kiểm tra instrumentation/exporter của từng tín hiệu và Collector pipeline tương ứng. Operator inject Java agent không tự bảo đảm mọi tín hiệu đã được cấu hình và export.

## 20. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `Instrumentation` CR bị từ chối | API version hoặc field không khớp CRD | Kiểm tra CRD/schema của Operator release |
| Pod không được inject | Annotation đặt sai vị trí, webhook selector không match hoặc resource không được tìm thấy | Đặt annotation trong Pod template và kiểm tra webhook/resource namespace |
| Pod tạo thất bại | Webhook unavailable, TLS certificate hoặc CA bundle sai | Kiểm tra webhook Service, certificate và Operator logs |
| Pod có init container nhưng image pull lỗi | Registry không truy cập hoặc image tag sai | Kiểm tra image/tag, imagePullSecrets và registry policy |
| JVM không nạp agent | Volume/mount hoặc `JAVA_TOOL_OPTIONS` không có hiệu lực | Kiểm tra Pod spec, container command và startup logs |
| Không có span | Agent không được nạp, sampler drop hoặc thư viện chưa hỗ trợ | Kiểm tra JVM options, support matrix và sampler |
| Span trùng | Agent, starter, Micrometer bridge hoặc custom instrumentation overlap | Chọn instrumentation owner cho từng ranh giới |
| Collector không nhận OTLP | Endpoint/DNS/port/protocol hoặc NetworkPolicy sai | Kiểm tra Service, receiver và kết nối từ Pod |
| Collector nhận nhưng backend không có dữ liệu | Pipeline/exporter lỗi hoặc sampling/filter loại dữ liệu | Kiểm tra Collector logs, pipeline và exporter health |
| Resource sai | Instrumentation env hoặc workload override không đúng | Kiểm tra Resource cuối cùng trong backend |
| Sau upgrade không inject | CRD/webhook/API version không đồng bộ | Kiểm tra thứ tự nâng cấp và compatibility matrix |
| Pod mới có agent, Pod cũ không có | Pod cũ chưa rollout | Restart/rollout workload theo kế hoạch |

## 21. Checklist production

- [ ] Operator, CRDs và webhook được pin phiên bản tương thích.
- [ ] RBAC, ServiceAccount và TLS certificate của webhook hoạt động.
- [ ] `OpenTelemetryCollector` CR có mode, replicas, config và resource limits phù hợp.
- [ ] Collector Service/DNS, receiver và NetworkPolicy được xác minh.
- [ ] `Instrumentation` CR nằm đúng namespace và có Java agent image tương thích.
- [ ] Exporter endpoint, protocol, sampler và propagators được cấu hình có chủ đích.
- [ ] Annotation nằm trong Pod template và chọn đúng Instrumentation resource.
- [ ] Chỉ container Java cần thiết được inject.
- [ ] Pod spec cho thấy agent init/mount/env đã được thêm.
- [ ] Không có agent/starter/SDK thứ hai tạo instrumentation chồng lấn.
- [ ] TLS, authentication và Secret được quản lý an toàn.
- [ ] Đã kiểm tra traces/metrics/logs end-to-end tại backend.
- [ ] Có quy trình rollout, upgrade, rollback và xử lý Pod cũ.
- [ ] Đã đo overhead và kiểm tra startup compatibility.

## 22. Nguyên tắc thiết kế

OpenTelemetry Operator quản lý Collector và hỗ trợ auto-instrumentation trong Kubernetes. `OpenTelemetryCollector` CR mô tả Collector workload; `Instrumentation` CR định nghĩa cấu hình agent; mutating admission webhook inject Java agent vào Pod khi workload có annotation phù hợp. Agent chạy trong JVM để instrument thư viện, còn Collector nhận, xử lý và export telemetry.

Hãy chọn mode Collector theo topology agent/gateway, dùng đúng Service endpoint, đặt `Instrumentation` resource trong phạm vi namespace phù hợp và bật injection ở Pod template. Pin version Operator/CRD/agent, kiểm tra Pod sau admission, tránh chồng lấn với starter hoặc SDK khác, bảo vệ endpoint bằng TLS/Secret và xác minh telemetry end-to-end. Cách triển khai có kiểm soát giúp các ứng dụng Java/Spring Boot nhận instrumentation nhất quán mà vẫn giữ được khả năng nâng cấp, rollback và vận hành Kubernetes an toàn.
