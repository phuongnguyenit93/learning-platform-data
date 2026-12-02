# Thu thập trace và liên kết yêu cầu với Pod, namespace cùng phiên bản

## 1. Vì sao trace cần biết Pod, namespace và phiên bản?

Một Kubernetes Service thường chuyển request đến nhiều Pod. Khi Deployment rolling update, các Pod của phiên bản cũ và mới còn có thể cùng tồn tại. Nếu một giao dịch trả lỗi hoặc phản hồi chậm, câu hỏi vận hành không chỉ là **"request này đi qua những service nào?"** mà còn là:

- Request đã đến **Pod cụ thể nào**, trong **namespace** nào?
- Pod đó đang chạy **phiên bản ứng dụng nào**?
- Request chậm ở khâu xử lý của chính Pod đó, ở service downstream, ở database hay ở kết nối mạng?
- Vấn đề chỉ xảy ra ở phiên bản mới sau rollout hay ở mọi phiên bản?

Metric hỗ trợ phát hiện xu hướng (ví dụ p95 latency tăng), log ghi lại sự kiện cụ thể, còn **distributed tracing** cho biết quan hệ nhân quả và thời gian thực thi của các bước trong **một yêu cầu** xuyên qua nhiều thành phần. Khi trace được gắn metadata Kubernetes, người vận hành có thể đi từ *request bị lỗi* đến *workload, Pod và bản phát hành liên quan*, rồi kiểm tra log, Deployment, rollout và điều kiện cluster.

Bài học nằm trong chương **Quan sát hệ thống** của Kubernetes. Nội dung gắn với việc triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn (desired state)**, đặc biệt khi Pod bị thay thế do rollout, scheduling, restart hoặc autoscaling.

**Kết quả cần đạt:** hiểu cấu trúc trace/span và truyền ngữ cảnh; thu thập span qua OpenTelemetry; gắn metadata `k8s.namespace.name`, `k8s.pod.name`, `k8s.pod.uid`, `service.version`; tìm một trace theo phiên bản và Pod; nhận diện lỗi thường gặp, giới hạn sampling và yêu cầu bảo mật.

## 2. Phân biệt trace, span, resource và log correlation

### 2.1. Trace và span mô tả một yêu cầu ra sao?

**Trace** đại diện cho một luồng xử lý logic từ đầu đến cuối. Trace chứa nhiều **span**; mỗi span mô tả một thao tác có điểm bắt đầu, kết thúc, tên, trạng thái và các thuộc tính kèm theo. Span có thể có span cha và các span con, tạo thành cây quan hệ khi ngữ cảnh được truyền đúng.

Ví dụ với yêu cầu `POST /checkout`:

```text
Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736

POST /checkout               [Ingress / edge]       SERVER    910 ms
└── POST /checkout           [checkout]             SERVER    882 ms
    ├── reserve-stock        [checkout]             CLIENT    115 ms
    │   └── POST /reserve    [inventory]            SERVER    103 ms
    └── charge-payment       [checkout]             CLIENT    730 ms
        └── POST /charge     [payment]              SERVER    715 ms
            └── db.query    [payment]               CLIENT    684 ms
```

Các khoảng thời gian trong ví dụ là minh họa; tổng thời gian không nhất thiết bằng tổng thời lượng các span con vì chúng có thể chồng lấp hoặc thực hiện song song.

**Trace ID** xác định toàn bộ giao dịch; **Span ID** xác định một thao tác cụ thể trong trace đó. Hai span có cùng Trace ID có thể thuộc hai service, hai Pod và hai namespace khác nhau.

| Thành phần | Phạm vi | Ví dụ |
| --- | --- | --- |
| Trace ID | Toàn bộ yêu cầu phân tán | Một lần gọi checkout, từ ingress đến payment |
| Span ID, parent Span ID | Quan hệ thao tác trong trace | `checkout` gọi `payment` |
| Span kind | Vai trò thao tác | `SERVER`, `CLIENT`, `PRODUCER`, `CONSUMER`, `INTERNAL` |
| Span attributes | Bối cảnh của thao tác | `http.request.method`, `http.route`, `http.response.status_code` |
| Resource attributes | Nguồn phát telemetry | `service.name`, `service.version`, `k8s.namespace.name`, `k8s.pod.uid` |
| Span events, status | Sự kiện hoặc kết quả của thao tác | Lỗi có exception, span status `ERROR` |

Resource attribute mô tả thực thể sinh ra span; span attribute mô tả một thao tác của thực thể đó. Đây là điểm quan trọng để không gắn `service.version` vào một request riêng lẻ trong khi mọi span của tiến trình đều chạy cùng phiên bản.

### 2.2. Tại sao metadata Kubernetes không tự xuất hiện?

Backend tracing chỉ có thể tìm Pod, namespace hoặc version nếu dữ liệu đã được gửi kèm span hay được Collector bổ sung từ Kubernetes API. Một `trace_id` không chứa sẵn tên Pod hoặc phiên bản; Pod cũng không tự ghi trace nếu workload chưa được instrument.

Ví dụ resource attributes kỳ vọng ở span từ dịch vụ `checkout`:

```text
service.name = checkout
service.version = 1.8.3
deployment.environment.name = production
k8s.namespace.name = shop-prod
k8s.pod.name = checkout-746cb56d6b-v72mt
k8s.pod.uid = 124d52ad-9bf9-4d2a-a7c2-a4c1bc51433a
k8s.deployment.name = checkout
```

**`service.name`** là tên service ở mức OpenTelemetry; **`k8s.namespace.name`** là namespace thực sự của Pod trong cluster; **`service.version`** là phiên bản ứng dụng được tổ chức định nghĩa (thường là image version hoặc release version). `service.namespace` trong OpenTelemetry, nếu được dùng, là tên miền logic để phân nhóm service và **không mặc nhiên bằng** namespace Kubernetes.

Pod name có thể được tái sử dụng ở bối cảnh khác, còn **Pod UID** định danh một đời Pod cụ thể. Khi Pod bị xóa và tạo lại, UID đổi. Vì vậy, UID giúp truy ngược một trace lịch sử về đúng đối tượng, trong khi tên Deployment giúp nhóm các Pod thuộc cùng workload.

## 3. Ngữ cảnh trace đi qua các service như thế nào?

Distributed tracing chỉ hữu ích khi các thành phần **truyền ngữ cảnh trace (context propagation)** qua lời gọi HTTP/RPC hoặc hàng đợi. Chuẩn HTTP phổ biến là **W3C Trace Context**, gồm header `traceparent` và `tracestate` tùy chọn.

Ví dụ:

```http
POST /checkout HTTP/1.1
Host: shop.example.internal
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Các phần của `traceparent` gồm phiên bản giao thức, Trace ID, parent Span ID và cờ trace (*trace flags*). Khi `checkout` gọi `payment`, HTTP client instrumentation cần chèn ngữ cảnh hiện tại vào request mới; HTTP server instrumentation ở `payment` đọc ngữ cảnh đó và tạo span con.

```mermaid
flowchart LR
    U["Người dùng"] --> I["Ingress / API gateway"]
    I --> C["checkout<br/>Pod A, namespace shop-prod<br/>service.version=1.8.3"]
    C --> P["payment<br/>Pod B, namespace payments<br/>service.version=2.4.0"]
    C --> S["inventory<br/>Pod C, namespace stock<br/>service.version=3.1.1"]
    I -. "traceparent" .-> C
    C -. "traceparent" .-> P
    C -. "traceparent" .-> S
```

Mỗi service có thể chạy trong namespace và có phiên bản khác nhau, nhưng các span vẫn cùng Trace ID nếu context được truyền đúng.

Những tình huống cần lưu ý:

- **Ingress/mesh:** Có thể tạo thêm span trước khi request đến ứng dụng; không phải ingress controller nào cũng tạo hoặc chuyển tiếp trace theo cùng cách nếu chưa cấu hình.
- **HTTP/RPC client:** Cần instrumentation ở cả phía nhận và gửi, hoặc cơ chế phù hợp của framework. Chỉ tạo span nội bộ ở server chưa chắc đã nối được sang downstream.
- **Hàng đợi/message broker:** Producer cần inject context vào message headers/properties, consumer cần extract context. Các workflow bất đồng bộ có thể dùng quan hệ span parent-child hoặc *span links* tùy ngữ nghĩa.
- **Bên thứ ba không được instrument:** Trace có thể dừng ở client span của hệ thống mình; việc thiếu downstream server span không chứng minh lời gọi không xảy ra.
- **`X-Request-ID`:** Là mã tương quan ứng dụng/gateway hữu ích nhưng không mặc định là Trace ID. Nếu muốn nối hai loại mã, hãy ghi lại cả hai ở log và/hoặc span phù hợp.

Không nên tự tạo Trace ID mới ở mỗi service khi nhận một request đã có context hợp lệ; điều đó khiến một hành trình bị chia thành nhiều trace rời rạc.

## 4. Kiến trúc thu thập trace trên Kubernetes

Một mô hình vendor-neutral là **OpenTelemetry SDK/auto-instrumentation → OpenTelemetry Collector → trace backend** (ví dụ Grafana Tempo, Jaeger hoặc nền tảng hỗ trợ OTLP).

```mermaid
flowchart TD
    APP["Ứng dụng trên Pod<br/>SDK / auto-instrumentation"] -->|"OTLP gRPC :4317<br/>hoặc OTLP HTTP :4318"| AG["OpenTelemetry Collector<br/>agent/gateway"]
    KAPI["Kubernetes API Server<br/>Pod, namespace, owner references"] -->|"Pod metadata qua RBAC"| AG
    AG -->|"enrich: k8sattributes<br/>batch, export"| BACK["Trace backend<br/>Tempo / Jaeger / nhà cung cấp khác"]
    BACK --> UI["Trace search và waterfall"]
    UI --> LOG["Đối chiếu log có trace_id"]
    UI --> KUB["kubectl: Pod / Deployment / Events"]
```

Các vai trò cần phân biệt:

1. **Instrumentation:** Tạo span và truyền Trace Context; có thể là auto-instrumentation theo ngôn ngữ/framework, SDK hoặc span thủ công.
2. **OTLP:** Giao thức chuyển telemetry. OTLP/gRPC thường dùng cổng `4317`, OTLP/HTTP thường dùng `4318`, nhưng cổng có thể cấu hình khác.
3. **Collector:** Nhận, biến đổi/bổ sung metadata, batch, xử lý sampling và chuyển tiếp dữ liệu. Collector không tự tạo ra các span nghiệp vụ nếu ứng dụng không được instrument.
4. **Trace backend:** Lưu trữ, lập chỉ mục/tìm kiếm theo điều kiện được hỗ trợ và hiển thị waterfall của trace.
5. **Kubernetes API:** Cung cấp metadata để Collector liên kết nguồn dữ liệu với Pod và workload. Đây không phải nơi lưu trace.

Có hai mẫu triển khai Collector phổ biến:

- **Agent gần workload** (ví dụ DaemonSet, sidecar): thường dễ liên kết nguồn với Pod khi dùng network connection/IP, và có thể giảm lưu lượng telemetry tập trung.
- **Gateway tập trung** (Deployment): dễ quản lý điểm xuất ra backend, nhưng kết nối mà gateway nhìn thấy có thể là từ agent/proxy thay vì Pod gốc. Nên gửi **Pod UID/resource attributes** từ nguồn hoặc làm giàu tại agent trước khi chuyển tiếp.

Tùy hệ thống, có thể dùng agent và gateway nối tiếp. Đường dữ liệu cần đảm bảo metadata Pod vẫn đi cùng telemetry khi được chuyển tiếp.

## 5. Instrument ứng dụng để tạo trace có ý nghĩa

### 5.1. Bắt đầu từ những điểm có tác động đến người dùng

Thông thường cần tạo span cho:

- Request vào (HTTP/RPC server) với method, route dạng khuôn mẫu, status và duration.
- Lời gọi ra downstream (HTTP/RPC client), database, cache hoặc message broker.
- Các bước nghiệp vụ có chi phí đáng kể, ví dụ `checkout.reserve_inventory`, `checkout.charge_payment`.
- Lỗi quan trọng: ghi exception vào span và đặt status phù hợp, đồng thời giữ thông tin chẩn đoán trong log.

Không nên tạo một span cho từng dòng code hay lưu nội dung request/response vào mọi span. Trace nên giúp khoanh vùng nơi thời gian bị tiêu tốn hoặc thao tác lỗi, với chi phí dữ liệu hợp lý.

### 5.2. Ví dụ span thủ công trong ứng dụng Java

Đoạn minh họa giả định ứng dụng đã cấu hình OpenTelemetry SDK và framework HTTP đã tạo span của request đầu vào. Các kiểu nghiệp vụ `Order` và `paymentClient` chỉ là ví dụ:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

private final Tracer tracer =
    GlobalOpenTelemetry.getTracer("checkout");

public Receipt placeOrder(Order order) {
    Span span = tracer.spanBuilder("checkout.place_order").startSpan();
    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("checkout.item_count", order.itemCount());
        return paymentClient.charge(order);
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
}
```

Khi method chạy dưới context của span HTTP đầu vào, span `checkout.place_order` thường trở thành span con. Để chuỗi trace tiếp tục sang `payment`, HTTP client trong `paymentClient` cần được instrument nhằm inject context; server phía `payment` cần extract context. Thư viện/framework có thể hỗ trợ tự động hoặc yêu cầu cấu hình riêng.

Các biến môi trường `OTEL_*` chỉ cấu hình exporter/resource của thành phần **đã instrument**; chúng không tự biến một tiến trình Java chưa có agent hoặc SDK thành ứng dụng phát trace.

### 5.3. Liên kết log với trace

Nên phát log có trường `trace_id` và `span_id` đang hoạt động, ví dụ:

```json
{
  "timestamp": "2026-11-29T02:10:11Z",
  "level": "ERROR",
  "service": "checkout",
  "message": "Payment provider timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "8ac0e50d42a2b5a6",
  "order_operation": "charge"
}
```

Trường `trace_id` trong log phải lấy từ context trace đang hoạt động, không tạo bằng bộ sinh ID độc lập. Muốn click từ trace sang log hoặc ngược lại, backend log và dashboard cần truy vấn được trường tương quan đó. **Không đưa Trace ID, Span ID hay Request ID vào nhãn metric Prometheus** vì mỗi ID gần như duy nhất, gây bùng nổ cardinality.

## 6. Gắn namespace, Pod UID và phiên bản vào ứng dụng

Kubernetes cung cấp **Downward API** để container lấy metadata của chính Pod. Một cách dễ kiểm soát là ghi các giá trị vào biến môi trường, sau đó khai báo **OpenTelemetry Resource Attributes**.

Ví dụ Deployment `checkout`. Nhãn version trên Pod template được cập nhật cùng phiên bản image và rollout:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: shop-prod
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
        app.kubernetes.io/version: "1.8.3"
    spec:
      containers:
        - name: checkout
          image: example/checkout:1.8.3
          ports:
            - containerPort: 8080
          env:
            - name: OTEL_SERVICE_NAME
              value: checkout
            - name: K8S_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
            - name: K8S_POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: K8S_POD_UID
              valueFrom:
                fieldRef:
                  fieldPath: metadata.uid
            - name: APP_VERSION
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['app.kubernetes.io/version']
            - name: OTEL_RESOURCE_ATTRIBUTES
              value: "k8s.namespace.name=$(K8S_NAMESPACE),k8s.pod.name=$(K8S_POD_NAME),k8s.pod.uid=$(K8S_POD_UID),service.version=$(APP_VERSION)"
            - name: OTEL_EXPORTER_OTLP_ENDPOINT
              value: "http://otel-collector.observability.svc.cluster.local:4318"
            - name: OTEL_EXPORTER_OTLP_PROTOCOL
              value: "http/protobuf"
```

**Giải thích:**

- `metadata.namespace`, `metadata.name`, `metadata.uid` là fieldPath hợp lệ để đọc metadata Pod; label phiên bản được lấy qua `metadata.labels['app.kubernetes.io/version']`.
- Kubernetes hỗ trợ mở rộng biến môi trường được khai báo **trước đó** bằng cú pháp `$(VAR_NAME)` trong giá trị của biến môi trường đến sau. Vì vậy, `OTEL_RESOURCE_ATTRIBUTES` lấy được các trường từ `K8S_NAMESPACE`, `K8S_POD_NAME`, `K8S_POD_UID` và `APP_VERSION`.
- `OTEL_SERVICE_NAME` và `OTEL_RESOURCE_ATTRIBUTES` theo quy ước OpenTelemetry; cần kiểm tra runtime/SDK hoặc agent có hỗ trợ. `OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf` chọn OTLP/HTTP.
- Địa chỉ Collector và image chỉ là **ví dụ**; phải thay cho đúng service DNS, registry, cấu hình giao thức và quyền truy cập của cluster.
- Nhãn `app.kubernetes.io/version` chỉ đúng khi quy trình build/deploy cập nhật nhãn cùng artifact thật. Không thể suy phiên bản chính xác chỉ từ một tag image có thể bị ghi đè hoặc từ tên Deployment.

**Điểm thiết kế:** `service.version` nên lấy từ cùng nguồn dữ liệu release đã quyết định image digest/build. Nếu đội triển khai dùng immutable digest, có thể gắn thêm `service.instance.id` hoặc revision/build SHA phù hợp để phân biệt, nhưng phải định nghĩa nhất quán. Tránh đưa tên Pod vào `service.name`; nhiều Pod của cùng service cần được gom về một danh tính service, còn Pod là một thuộc tính riêng.

Pod UID và phiên bản được gắn **khi ứng dụng phát telemetry**, nên trace lịch sử vẫn giữ thông tin bản phát hành cũ sau khi Pod bị xóa. Nếu chỉ truy vấn trạng thái Kubernetes hiện tại, bạn có thể không còn thấy Pod đã nhận request lúc xảy ra lỗi.

## 7. Bổ sung metadata bằng OpenTelemetry Collector

Không phải ứng dụng nào cũng có thể tự gửi đầy đủ `k8s.*` attributes. Trong OpenTelemetry Collector Contrib có processor **`k8sattributes`**, dùng Kubernetes API để xác định Pod tương ứng và thêm metadata vào telemetry.

Ví dụ cấu hình Collector **mang tính minh họa**:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 5s
    limit_mib: 400
    spike_limit_mib: 100
  k8sattributes:
    auth_type: serviceAccount
    extract:
      metadata:
        - k8s.namespace.name
        - k8s.pod.name
        - k8s.pod.uid
        - k8s.deployment.name
        - k8s.node.name
    pod_association:
      - sources:
          - from: resource_attribute
            name: k8s.pod.uid
      - sources:
          - from: connection
  batch: {}

exporters:
  otlphttp:
    endpoint: http://tempo.observability.svc.cluster.local:4318

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, k8sattributes, batch]
      exporters: [otlphttp]
```

Để ví dụ vận hành được cần:

1. Image Collector có processor `k8sattributes` (chẳng hạn bản phân phối **otelcol-contrib**), service lắng nghe cổng đã khai báo và OTLP exporter tương thích.
2. Service Account của Collector được cấp quyền **read-only** phù hợp (thường `get/list/watch`) đối với các loại đối tượng Kubernetes mà processor cần đọc, bao gồm Pod và metadata workload liên quan. Cấu hình RBAC cụ thể tùy môi trường.
3. Backend (ví dụ Tempo trong ví dụ) đã bật OTLP/HTTP receiver tại địa chỉ tương ứng; trong production cần cơ chế xác thực/mã hóa luồng telemetry theo hạ tầng.
4. Namespace và tên Service của Collector đúng với `OTEL_EXPORTER_OTLP_ENDPOINT` phía ứng dụng.

Trong cấu hình này, processor ưu tiên ghép dữ liệu theo `k8s.pod.uid` đã được ứng dụng gửi kèm. Nếu không có UID, nó thử thông tin **connection**. Cách dựa vào connection/IP có thể sai hoặc không đủ thông tin nếu traffic đi qua proxy, NAT, agent hoặc một Collector gateway khác. Khi đó nên truyền Pod UID từ ứng dụng hoặc bổ sung metadata tại agent có vị trí gần Pod.

Nếu không cần khai báo metadata thủ công, có thể dùng cơ chế **resource detection** của một số SDK/agent; tuy nhiên khả năng phát hiện Pod/namespace/version phụ thuộc runtime và môi trường thực tế. Dù dùng cách nào, nên kiểm tra trực tiếp resource attributes trên span đã được backend nhận.

## 8. Tìm trace và liên kết ngược về Kubernetes

### 8.1. Quy trình điều tra từ một request chậm

Giả sử dashboard metric ứng dụng cho thấy `checkout` bắt đầu tăng p95 latency sau rollout. Một quy trình đọc dữ liệu:

1. Xác định **thời gian xảy ra vấn đề**, route/operation và nếu có, Trace ID từ log hoặc phản hồi lỗi.
2. Mở trace trong backend, quan sát waterfall: span nào kéo dài, span nào trả `ERROR`, lời gọi downstream nào lặp lại.
3. Chọn span thuộc `checkout`; đọc `service.name`, `service.version`, `k8s.namespace.name`, `k8s.pod.name` và `k8s.pod.uid`.
4. Lọc thêm các trace cùng version hoặc Pod để xem sự cố là cá biệt hay tập trung ở một bản phát hành.
5. Dùng `kubectl` xem Deployment, Pod, Events và log; kiểm tra thời điểm rollout, restart và tình trạng readiness.
6. Đối chiếu metric tài nguyên và metric ứng dụng để xác định tác động và xác minh phục hồi sau khi sửa.

Các lệnh đọc trạng thái Kubernetes:

```bash
kubectl -n shop-prod get deployment checkout -o wide
kubectl -n shop-prod rollout history deployment/checkout
kubectl -n shop-prod get pods -l app=checkout -o wide --show-labels
kubectl -n shop-prod describe pod <pod-name>
kubectl -n shop-prod logs <pod-name> -c checkout --since=30m
kubectl -n shop-prod get events --sort-by=.lastTimestamp
```

Với Pod đã bị xóa sau rollout, `kubectl describe pod` và `kubectl logs` thông thường không còn truy cập được dữ liệu của Pod cũ. Khi đó dùng lịch sử trace, hệ thống log tập trung, metrics lưu lịch sử và lịch sử rollout/deployment theo thời gian. `rollout history` cho biết revision đang được giữ trong cluster; mức độ chi tiết phụ thuộc thay đổi và lịch sử còn được lưu.

### 8.2. Ví dụ truy vấn trace theo namespace và phiên bản

Một số backend như Grafana Tempo hỗ trợ ngôn ngữ truy vấn **TraceQL**. Ví dụ:

```text
{ resource.service.name = "checkout" && resource.k8s.namespace.name = "shop-prod" && resource.service.version = "1.8.3" }
```

Truy vấn lọc trace có span phù hợp resource attributes trên. Cú pháp, phạm vi tìm kiếm, indexing và cách nhóm kết quả có thể khác giữa các backend hoặc phiên bản. Với Jaeger hay backend khác, dùng tính năng tìm theo **service, thời gian, operation, tag/resource attribute** tương ứng; không giả định mọi nơi hỗ trợ TraceQL.

Để cô lập một Pod cụ thể, thêm điều kiện `resource.k8s.pod.uid` hoặc `resource.k8s.pod.name` nếu backend đã nhận và cho phép tìm theo trường đó. **Pod UID chính xác hơn Pod name** khi cần phân biệt Pod cũ/mới qua các lần tạo lại.

### 8.3. Kiểm tra sự tương thích giữa dữ liệu trace và Pod

| Bằng chứng trên trace | Đối chiếu trong Kubernetes | Câu hỏi cần trả lời |
| --- | --- | --- |
| `k8s.namespace.name=shop-prod` | Namespace của workload | Trace có đến từ môi trường đúng không? |
| `k8s.pod.name` và `k8s.pod.uid` | Pod, labels, owner references | Đúng Pod của rollout/revision nào? |
| `service.version=1.8.3` | Pod label, image digest/build metadata, release record | Phiên bản đang chạy có trùng với release được công bố? |
| Span status `ERROR`, duration cao | Log cùng `trace_id`; Events và container status | Lỗi nghiệp vụ, dependency hay lỗi đời sống Pod? |
| Nhiều span cùng service/version | So sánh các Pod thuộc version đó | Lỗi trên toàn version hay tập trung một Pod? |

Không có trường `service.version` trong trace là **thiếu metadata**, không chứng minh request chạy trên phiên bản mặc định. Tương tự, thấy `k8s.pod.name` trên một span không có nghĩa mọi span của trace đều đi qua Pod đó.

## 9. Tình huống: rolling update làm một phiên bản checkout chậm

Giả sử Deployment `checkout` đang chuyển từ **1.8.2** sang **1.8.3**. Service `checkout` tiếp tục phân phối request giữa các Pod đủ readiness của hai phiên bản trong một khoảng thời gian. Dashboard ghi nhận p95 tăng từ khoảng 200 ms lên trên 2 giây, tỷ lệ timeout tăng.

Một trace cụ thể cho thấy:

```text
trace_id = e2e0a5c6525740a98a2c3d18a0947751

edge [1100 ms]
└── checkout [1050 ms]
    resource.k8s.namespace.name = shop-prod
    resource.k8s.pod.name = checkout-746cb56d6b-v72mt
    resource.k8s.pod.uid = 124d52ad-9bf9-4d2a-a7c2-a4c1bc51433a
    resource.service.version = 1.8.3
    ├── inventory [35 ms]
    └── payment [940 ms]
        └── db.query [910 ms]  (db timeout/retry)
```

**Diễn giải theo bằng chứng:**

1. Nhờ `trace_id`, các span được nối từ gateway đến `checkout` và `payment`. Waterfall chỉ ra phần lớn độ trễ nằm ở nhánh payment/database.
2. Từ resource của span `checkout`, biết request đi vào **Pod cụ thể thuộc phiên bản 1.8.3** trong namespace `shop-prod`.
3. Lọc trace của version `1.8.3` và so sánh với `1.8.2`. Nếu chỉ version mới phát sinh nhiều timeout, điều tra thay đổi trong cách checkout gọi payment, retry, timeout hoặc định dạng payload.
4. Xem log với cùng Trace ID, kiểm tra Pod restart/readiness và đối chiếu trạng thái Deployment, usage CPU/memory và metric lỗi/latency.
5. Nếu xác định release 1.8.3 gây lỗi và đáp ứng quy trình vận hành, có thể cân nhắc giảm traffic/rollback theo cơ chế triển khai của hệ thống, rồi tiếp tục theo dõi **tỷ lệ lỗi, p95 latency, trạng thái Pod** để xác nhận phục hồi.

**Không suy luận quá mức:** việc một trace chậm đi qua Pod `1.8.3` chưa đủ kết luận phiên bản mới là nguyên nhân. Span `payment` và `db.query` cho thấy cần điều tra downstream; có thể phiên bản mới tạo truy vấn nặng, nhưng cũng có thể database chung đang quá tải. Phải so sánh nhiều trace, tỷ lệ lỗi, lưu lượng và lịch sử rollout trước khi quyết định.

Với autoscaling, HPA có thể tăng replica của Deployment sau khi tải tăng. Các Pod mới có UID khác, nhưng cùng `service.name` và `service.version` nếu thuộc cùng release. Trace giúp phân biệt vấn đề theo **phiên bản** với vấn đề theo **một Pod/Node**; metric về HPA và trạng thái replica cho thấy Kubernetes có đạt desired state hay không.

## 10. Cách xác minh đường thu thập trace

Khi backend không có trace, hãy kiểm tra từng mắt xích theo thứ tự:

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Không có span nào từ service | Chưa instrument; agent/SDK chưa nạp; exporter sai endpoint | Xác nhận SDK/auto-instrumentation thực sự được bật; kiểm tra log ứng dụng và cấu hình OTLP |
| Collector nhận lỗi kết nối | Service DNS/port, NetworkPolicy, TLS/auth hoặc receiver chưa bật | Kiểm tra đường mạng ứng dụng → Collector và giao thức gRPC/HTTP |
| Collector nhận span nhưng backend không có | Exporter sai endpoint, credential, network hoặc dữ liệu bị drop | Kiểm tra telemetry/log/metric Collector, exporter và giới hạn queue |
| Trace có các đoạn rời nhau | Thiếu inject/extract `traceparent`; tự tạo root span; message context thất lạc | Kiểm tra client/server instrumentation và propagation ở từng hop |
| Có span nhưng thiếu namespace/Pod | `k8sattributes` chưa chạy, không đủ RBAC hoặc không liên kết được Pod | Kiểm tra resource `k8s.pod.uid`, association, quyền đọc Pod và topology agent/gateway |
| `service.version` trống hoặc không đúng | Label Pod vắng mặt, biến môi trường không mở rộng, release metadata lệch image | So sánh Pod template, runtime env, resource của span và build/version thực |
| Trace chỉ có một ít request | Sampling đã bật, Collector/backend giới hạn hoặc request chưa được instrument | Xác minh sampler, sampling decision và đường thu thập |
| Duration không hợp lý | Đồng hồ lệch hoặc instrumentation không tạo span đúng khoảng thời gian | Kiểm tra time sync và thời điểm start/end span |

Nếu Collector được đặt tên `otel-collector` trong namespace `observability`, các lệnh đọc cơ bản:

```bash
kubectl -n observability get pods
kubectl -n observability get services
kubectl -n observability logs deployment/otel-collector --tail=100
kubectl -n shop-prod get deployment checkout -o yaml
```

Tên workload Collector có thể là DaemonSet, StatefulSet hoặc khác hoàn toàn tùy cách cài; điều chỉnh lệnh theo tài nguyên thật. Không dùng log Collector ở mức ghi toàn bộ payload trace trong production chỉ để kiểm tra vì có thể lộ dữ liệu nhạy cảm và tạo lượng log lớn.

Một phép thử có thể lặp lại là gửi **một request mẫu** tới endpoint đã instrument, ghi lại Trace ID, tìm trace trong khoảng thời gian tương ứng, xác nhận có span đầu vào, downstream và đủ resource attributes, sau đó đối chiếu version/Pod với thông tin Deployment. Nếu ứng dụng có sampling, một request đơn lẻ có thể không được lưu; cần kiểm tra sampler hoặc dùng môi trường thử nghiệm đã bật trace phù hợp.

## 11. Sampling, độ tin cậy và bảo mật

### 11.1. Sampling ảnh hưởng đến khả năng tra cứu

Không phải mọi request đều phải lưu trace đầy đủ. **Head sampling** quyết định lưu từ sớm (thường lúc bắt đầu trace); **tail sampling** quyết định sau khi quan sát thêm span và thời lượng, ví dụ ưu tiên giữ các trace lỗi/chậm.

Ví dụ biến môi trường theo quy ước OpenTelemetry của các SDK hỗ trợ:

```yaml
- name: OTEL_TRACES_SAMPLER
  value: parentbased_traceidratio
- name: OTEL_TRACES_SAMPLER_ARG
  value: "0.10"
```

Với trace root phù hợp, cấu hình minh họa lấy mẫu khoảng 10% theo Trace ID và cố gắng tôn trọng quyết định sampling của parent. Tỷ lệ này **không có nghĩa mọi nhóm lỗi/version đều có đúng 10% mẫu**, cũng không cho phép kết luận không có trace tương đương không có lỗi.

Tail sampling cần Collector/topology có khả năng nhìn thấy các span của cùng trace, thường đòi hỏi routing nhất quán và đủ tài nguyên chờ quyết định. Tự bật tail sampling ở một gateway bất kỳ khi span của trace phân tán trên nhiều Collector có thể tạo quyết định không hoàn chỉnh.

### 11.2. Các nguyên tắc vận hành an toàn

- **Giới hạn dữ liệu nhạy cảm:** Không ghi mật khẩu, token, cookie, dữ liệu thẻ, toàn bộ body request hoặc thông tin cá nhân không cần thiết vào span attributes, events, `baggage` hay log. Trường route nên dùng dạng khuôn mẫu như `/orders/{id}` thay vì URL mang ID người dùng.
- **RBAC tối thiểu:** Collector chỉ cần quyền đọc metadata Kubernetes cần thiết. Không cấp quyền sửa Deployment/Secret cho Collector chỉ để enrich trace.
- **Bảo vệ đường telemetry:** Dùng TLS, xác thực phù hợp, NetworkPolicy và phân quyền backend. Trace chứa thông tin kiến trúc dịch vụ, đường đi request và có thể chứa dữ liệu nội bộ.
- **Giới hạn tài nguyên Collector:** Bật batching, memory limiter và kiểm soát queue/backpressure; theo dõi span bị từ chối, lỗi export, độ trễ pipeline và tình trạng backend.
- **Retention và chi phí:** Định nghĩa thời gian lưu trace theo nhu cầu điều tra; kiểm soát sampling và độ lớn attributes. Một bảng tra cứu với filter Pod UID/version hữu ích hơn việc phát mọi thuộc tính tùy ý.
- **Đồng hồ hệ thống:** Đồng bộ thời gian giữa node/Pod để biểu đồ trace phản ánh chính xác quan hệ và duration giữa các hệ.

**Lưu ý về alert:** Trace mạnh ở điều tra nguyên nhân từng yêu cầu, còn đánh giá tổng thể độ tin cậy nên dựa vào metric có mẫu số và khoảng thời gian rõ ràng (tỷ lệ lỗi, latency, throughput). Một tập trace lấy mẫu không thay thế được SLI/SLO hay metric alert của ứng dụng.

## 12. Bài thực hành đề xuất

**Bối cảnh:** Có một Deployment `checkout` trong namespace `shop-prod`, service `payment` ở namespace khác; cluster đã cài trace backend và có thể cấu hình OpenTelemetry Collector.

**Bước 1 — Tạo dữ liệu có thể liên kết.** Bật instrumentation đầu vào và đầu ra cho `checkout`, inject/extract W3C Trace Context, cấu hình `OTEL_SERVICE_NAME=checkout`, `service.version`, `k8s.namespace.name` và `k8s.pod.uid` từ metadata Pod.

**Bước 2 — Thu thập và enrich.** Đảm bảo Collector nhận OTLP từ ứng dụng, processor `k8sattributes` có quyền đọc phù hợp và backend nhận được span. Kiểm tra trong một trace có trường `k8s.pod.name`, `k8s.namespace.name`, `service.version` cùng thao tác HTTP liên quan.

**Bước 3 — Tạo một request theo dõi được.** Gửi request kiểm thử với dữ liệu không nhạy cảm; ghi Trace ID từ log/response nếu ứng dụng hỗ trợ; mở trace và tìm nhánh call sang `payment`. Nếu có sampling, chọn cấu hình phù hợp trong môi trường thử nghiệm.

**Bước 4 — Đổi phiên bản có kiểm soát.** Trong môi trường lab, triển khai bản `1.8.4` với nhãn version tương ứng và quan sát Pod mới. Khi có traffic tới cả bản cũ/mới trong rollout, tìm trace theo `service.version`, kiểm tra namespace và Pod UID. Không giả định request đã vào bản mới khi chưa thấy bằng chứng trên span.

**Bước 5 — Đánh giá đầy đủ.** So sánh lỗi/latency theo version, kiểm tra trạng thái Deployment và mức sử dụng tài nguyên, rồi dùng log có Trace ID để xác nhận nguyên nhân nếu có một request lỗi.

**Tiêu chí hoàn thành:**

- Tìm được ít nhất một trace đầy đủ từ `checkout` đến `payment` có chung Trace ID và quan hệ span hợp lý.
- Span từ `checkout` có đủ `service.name`, `service.version`, `k8s.namespace.name` và `k8s.pod.uid`; có thể xác định Pod tương ứng.
- Lọc/nhóm được trace theo phiên bản để so sánh khi rollout, và giải thích được trường hợp Pod cũ đã bị xóa.
- Phân biệt được **mất trace do sampling** với **mất trace do lỗi instrumentation/exporter/propagation**, dựa trên bằng chứng kiểm tra.

## 13. Những điều cần ghi nhớ

| Khi cần biết | Nguồn/thuộc tính ưu tiên |
| --- | --- |
| Một yêu cầu đã đi qua những service nào? | Trace ID, quan hệ parent/child span và `service.name` |
| Độ trễ nằm ở bước nào? | Waterfall, duration, span kind/status, thuộc tính thao tác |
| Request được xử lý ở namespace nào? | `k8s.namespace.name` trên **resource của span** |
| Pod cụ thể thuộc đời nào đã nhận request? | `k8s.pod.uid`, kiểm tra thêm `k8s.pod.name` |
| Phiên bản nào gây lỗi sau rollout? | `service.version` + điều kiện thời gian + so sánh nhiều trace/metric |
| Vì sao span bị rời rạc? | Kiểm tra truyền `traceparent` giữa các hop |
| Vì sao không tìm thấy Pod cũ? | Pod lifecycle, log/trace retention và lịch sử rollout |
| Có thể kết luận dịch vụ khỏe từ trace được không? | Cần kết hợp metric SLI/SLO, trạng thái Kubernetes và log |

Kubernetes quản lý trạng thái mong muốn của Deployment, Pod và Service, nhưng không trực tiếp biết toàn bộ hành trình một giao dịch. **Trace gắn đúng metadata Pod, namespace và phiên bản** tạo cầu nối giữa trải nghiệm request và thực thể Kubernetes đang phục vụ request đó. Khi áp dụng đúng propagation, instrumentation, enrichment và sampling, đội vận hành có thể truy vấn sự cố theo từng lần rollout, phân biệt lỗi theo version với lỗi tại một Pod, và đưa ra quyết định rollback, scale hay sửa dependency dựa trên bằng chứng.
