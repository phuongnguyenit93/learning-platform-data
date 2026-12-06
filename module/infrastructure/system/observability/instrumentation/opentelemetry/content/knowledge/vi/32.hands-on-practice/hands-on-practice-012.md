# Rà soát một thiết kế OTel theo chất lượng, hiệu năng và bảo mật

Tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot không kết thúc khi trace xuất hiện trên dashboard. Một thiết kế tốt cần tạo telemetry có ý nghĩa, giữ được quan hệ xuyên dịch vụ, không làm chậm đường xử lý, kiểm soát chi phí và bảo vệ dữ liệu. Những mục tiêu này liên quan với nhau: thêm attributes có thể giúp điều tra nhưng làm tăng cardinality; tăng sampling có thể cải thiện khả năng quan sát nhưng tăng ingest; bật debug có thể giúp tìm lỗi nhưng làm lộ payload nhạy cảm.

Bài thực hành này đặt người học vào vai trò reviewer của một hệ thống đặt hàng gồm các service Java/Spring Boot, Java Agent hoặc SDK, OpenTelemetry Collector và backend. Nhiệm vụ là thu thập bằng chứng, phát hiện vấn đề, đánh giá mức độ rủi ro, đề xuất thay đổi và xác nhận thiết kế sau sửa đáp ứng các tiêu chí chất lượng, hiệu năng và bảo mật.

## 1. Mục tiêu và phạm vi rà soát

Sau bài thực hành, người học có thể:

- Lập bản đồ đường đi của traces, metrics và logs từ ứng dụng tới backend.
- Xác định thành phần sở hữu instrumentation và SDK trong mỗi JVM.
- Kiểm tra Resource, span names, attributes, metric instruments và log correlation.
- Đánh giá sampling, cardinality, histogram buckets, batching, memory và export overhead.
- Phát hiện dữ liệu nhạy cảm, kết nối không bảo mật và quyền truy cập chưa rõ.
- Phân loại finding theo mức độ nghiêm trọng và bằng chứng.
- Đề xuất bản sửa có thể review, kiểm thử và rollback.
- Viết báo cáo quyết định có owner, tiêu chí chấp nhận và rủi ro còn lại.

Phạm vi là thiết kế OpenTelemetry cho ứng dụng Java/Spring Boot và Collector. Bài không yêu cầu triển khai một backend cụ thể; các ví dụ endpoint và dữ liệu đều là giả định để thực hành review.

## 2. Kịch bản hệ thống

Một hệ thống thương mại điện tử có ba service:

| Service | Vai trò | Công nghệ |
|---|---|---|
| `checkout-service` | Nhận yêu cầu đặt hàng và điều phối | Java 21, Spring Boot |
| `inventory-service` | Kiểm tra và giữ tồn kho | Java 21, Spring Boot |
| `payment-service` | Ủy quyền thanh toán | Java 21, Spring Boot |

Các service gọi nhau qua HTTP. Ứng dụng gửi telemetry tới một OpenTelemetry Collector gateway trong namespace `observability`. Collector chuyển tiếp dữ liệu tới nền tảng lưu traces, metrics và logs.

~~~mermaid
flowchart LR
    U[Client] --> C[checkout-service]
    C --> I[inventory-service]
    C --> P[payment-service]
    C -->|OTLP| G[Collector gateway]
    I -->|OTLP| G
    P -->|OTLP| G
    G --> T[Traces backend]
    G --> M[Metrics backend]
    G --> L[Logs backend]
~~~

Yêu cầu nghiệp vụ cần trả lời:

1. Một request đặt hàng đã đi qua service nào và dừng ở đâu?
2. Thời gian xử lý checkout, inventory và payment là bao nhiêu?
3. Lỗi thanh toán có liên quan đến dependency hay do service nội bộ?
4. Phiên bản nào và môi trường nào phát sinh lỗi?
5. Khi có sự cố, nhóm vận hành có thể liên kết log với trace mà không phải đưa dữ liệu cá nhân vào metrics không?

## 3. Thiết kế ban đầu cần review

Nhóm triển khai gửi một bản thiết kế ban đầu. Các đoạn cấu hình dưới đây được rút gọn để tập trung vào vấn đề; không dùng nguyên trạng làm cấu hình production.

### 3.1. Cấu hình ứng dụng

~~~bash
OTEL_SERVICE_NAME=checkout-service-pod-7d8f9c
OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name=prod,service.version=latest
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
OTEL_TRACES_SAMPLER=always_on
OTEL_EXPORTER_OTLP_HEADERS=Authorization=Bearer%20example-placeholder-not-a-secret
~~~

Ứng dụng đồng thời:

- Nạp OpenTelemetry Java Agent qua tham số `-javaagent`.
- Khởi tạo một `OpenTelemetrySdk` khác trong Spring configuration.
- Tạo custom spans trong service layer.
- Ghi `request.id`, `user.id`, email và raw URL vào metric attributes để tiện lọc dashboard.
- Ghi request body khi có lỗi để debug.

### 3.2. Cách tạo custom span

~~~java
Span span = tracer.spanBuilder("POST " + request.getRequestURI())
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    span.setAttribute("user.email", request.getUserEmail());
    span.setAttribute("request.id", request.getRequestId());
    span.setAttribute("order.id", request.getOrderId());
    return checkout();
} catch (RuntimeException error) {
    span.setAttribute("exception.message", error.getMessage());
    throw error;
} finally {
    span.end();
}
~~~

### 3.3. Cấu hình Collector

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

exporters:
  debug:
    verbosity: detailed
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [debug, otlp/backend]
    metrics:
      receivers: [otlp]
      exporters: [debug, otlp/backend]
    logs:
      receivers: [otlp]
      exporters: [debug, otlp/backend]
~~~

Thiết kế ban đầu chưa mô tả:

- Ai sở hữu SDK và cấu hình Resource.
- Cách xác thực workload gửi OTLP.
- Processor redaction, batching, memory limits và queue policy.
- Metric View, histogram boundaries và cardinality budget.
- Sampling policy giữa các service.
- Quyền truy cập, retention và quy trình xóa dữ liệu.
- Kiểm thử trước khi rollout và cách rollback.

## 4. Quy trình review có thể lặp lại

Không bắt đầu bằng việc sửa ngay từng dòng cấu hình. Reviewer cần hiểu mục tiêu, thu thập bằng chứng và xác định ranh giới thành phần trước.

~~~mermaid
flowchart TD
    A[1. Xác định mục tiêu và SLO] --> B[2. Lập bản đồ telemetry]
    B --> C[3. Thu thập cấu hình và runtime evidence]
    C --> D[4. Đánh giá chất lượng]
    D --> E[5. Đánh giá hiệu năng và chi phí]
    E --> F[6. Đánh giá bảo mật và dữ liệu]
    F --> G[7. Xếp hạng findings]
    G --> H[8. Đề xuất sửa và test]
    H --> I[9. Canary và xác nhận]
    I --> J[10. Quyết định chấp nhận]
~~~

### Bước 1: xác định mục tiêu và SLO

Ghi lại các câu hỏi vận hành, chẳng hạn:

- 99% request checkout hoàn tất trong 800 ms.
- Lỗi gọi inventory hoặc payment phải được nhìn thấy trong trace.
- Log lỗi có thể liên kết với trace mà không chứa credential hoặc dữ liệu cá nhân.
- Collector không làm tăng đáng kể latency của request.
- Chi phí ingest metrics và traces nằm trong ngân sách của nhóm.

SLO phải có định nghĩa đo lường rõ. Ví dụ latency SLO cần thống nhất điểm bắt đầu/kết thúc, route, loại request và cách xử lý timeout. Không đánh giá chất lượng instrumentation nếu chưa biết câu hỏi cần trả lời.

### Bước 2: lập bản đồ đường đi telemetry

Vẽ đường đi riêng cho từng signal:

| Signal | Nguồn | Đường xử lý | Nơi tiêu thụ |
|---|---|---|---|
| Traces | Java Agent và custom spans | OTLP receiver → processors → traces exporter | Trace backend |
| Metrics | Java Agent, SDK hoặc Micrometer bridge | OTLP receiver → processors → metrics exporter | Metrics backend |
| Logs | Logging framework/bridge | OTLP receiver → processors → logs exporter | Log backend |

Xác nhận endpoint, protocol, port, TLS termination, authenticator, processor order và exporter ở từng chặng. Một service có thể gửi trực tiếp tới gateway, qua sidecar hoặc qua agent proxy; không suy đoán topology chỉ từ tên endpoint.

### Bước 3: thu thập bằng chứng

Reviewer cần lấy tối thiểu:

- Phiên bản JDK, Spring Boot, Java Agent, OpenTelemetry API/SDK và Collector.
- Cách SDK được khởi tạo và component nào sở hữu exporter.
- Resource cuối cùng trên traces, metrics và logs.
- Một trace tổng hợp đi qua cả ba service.
- Một metric request duration và một metric request count.
- Một log record có trace context.
- Collector config đã render và phiên bản distribution thực sự chạy.
- Export failures, dropped points, queue pressure, CPU, memory và payload volume.
- Chính sách data classification, access, retention và redaction.

Không yêu cầu secret thật để review. Chỉ xác nhận secret được cấp từ đâu, ai có quyền đọc và cách rotation hoạt động.

## 5. Đánh giá chất lượng telemetry

Chất lượng trả lời câu hỏi: dữ liệu có đúng, đủ ngữ nghĩa, nhất quán và có thể liên kết không?

### 5.1. SDK ownership và instrumentation trùng lặp

Thiết kế ban đầu nạp Java Agent và tự tạo `OpenTelemetrySdk` trong cùng JVM. Đây là dấu hiệu cần điều tra. Hai SDK/provider có thể có Resource, sampler, exporter và lifecycle khác nhau; auto-instrumentation có thể tạo span trùng với custom instrumentation.

Reviewer cần xác định:

- Java Agent hay ứng dụng sở hữu SDK runtime?
- Custom instrumentation có dùng cùng `OpenTelemetry` instance không?
- Spring Boot starter có tự cấu hình provider không?
- Micrometer bridge có export cùng metric hai lần không?
- Có nhiều OTLP exporter cùng gửi một signal không?

Chọn một cơ chế sở hữu SDK rõ ràng. Nếu Java Agent quản lý SDK, dùng API được agent hỗ trợ để tạo custom spans. Nếu ứng dụng tự quản lý SDK, cấu hình agent/starter để không tạo đường SDK thứ hai ngoài dự kiến.

### 5.2. Resource identity

`service.name` trong thiết kế ban đầu gắn với Pod name, khiến mỗi replica có thể xuất hiện như một service riêng. Giá trị `service.version=latest` không xác định được release cụ thể.

Resource contract nên quy định:

| Attribute | Giá trị kỳ vọng | Cách kiểm chứng |
|---|---|---|
| `service.name` | Tên service logic, ổn định giữa replicas | So sánh Resource của nhiều Pod |
| `service.namespace` | Nhóm logic theo taxonomy | Đối chiếu danh mục service |
| `service.version` | Version/build đang chạy | So sánh với release metadata |
| `service.instance.id` | ID của process/instance | Mỗi instance khác nhau, ổn định trong lifecycle |
| `deployment.environment.name` | `development`, `staging` hoặc `production` theo chuẩn | Kiểm tra giá trị trên cả ba signal |
| `k8s.namespace.name` | Kubernetes namespace | So sánh với Pod metadata |

Không thêm request ID, user ID hoặc order ID vào Resource. Resource mô tả nguồn phát telemetry, không mô tả từng request.

### 5.3. Span names và parent-child relationships

Span name cần mô tả operation với tập giá trị ổn định. Tên `POST /orders/12345` hoặc `POST /orders/98765` tạo nhiều tên khác nhau theo request. Dùng route template như `POST /orders/{orderId}` hoặc tên operation nghiệp vụ như `order.authorize`.

Kiểm tra:

- Server span đại diện request inbound.
- Client span bao quanh lời gọi HTTP outbound.
- Downstream server span có cùng trace ID và parent relationship hợp lệ.
- Custom span bao quanh đúng operation và luôn được kết thúc.
- Error được ghi bằng status/event phù hợp, không đưa toàn bộ exception message nhạy cảm vào attributes.
- Span name không chứa ID hoặc dữ liệu do người dùng nhập.

Ví dụ custom span đã chuẩn hóa:

~~~java
Span span = tracer.spanBuilder("order.validate").startSpan();
try (Scope scope = span.makeCurrent()) {
    span.setAttribute("order.operation", "validate");
    return validateOrder();
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
~~~

`order.operation` chỉ là attribute minh họa; dùng key theo schema đã được nhóm thống nhất. Exception recording cần kiểm soát nội dung để tránh lưu dữ liệu cá nhân hoặc secret trong message/stack context.

### 5.4. Context propagation

Một trace phân tán cần truyền trace context qua HTTP client/server và các async boundary. Reviewer nên chạy một request synthetic và xác minh:

1. `checkout-service` tạo server span.
2. Lời gọi inventory tạo client span.
3. `inventory-service` tạo server span với cùng trace ID.
4. Lời gọi payment tiếp tục trace context.
5. Log của từng service có trace ID/span ID tương ứng khi ghi trong active context.

Nếu trace bị chia thành nhiều trace độc lập, kiểm tra W3C Trace Context propagator, HTTP instrumentation, executor/thread context và messaging instrumentation. Không tự tạo trace ID bằng request ID.

### 5.5. Metric semantics

Chọn instrument theo ý nghĩa:

| Câu hỏi | Instrument phù hợp | Ví dụ |
|---|---|---|
| Có bao nhiêu request? | Counter | `app.checkout.requests` |
| Request đang xử lý bao nhiêu? | UpDownCounter hoặc Observable Gauge theo semantics | `app.checkout.active_requests` |
| Request mất bao lâu? | Histogram | `http.server.request.duration` hoặc metric ứng dụng có schema |
| Queue depth hiện tại? | Observable Gauge | `app.inventory.queue.depth` |

Metric duration cần unit nhất quán, thường là giây theo semantic convention hiện hành. Histogram boundaries nên phản ánh SLO và phân bố thực tế. Nếu SLO là 800 ms, có boundary tại `0.8` giây giúp tính tỷ lệ dưới ngưỡng rõ hơn.

### 5.6. Log correlation

Log record cần có Resource phù hợp và trace context khi log được ghi trong span đang active. Không cần chèn raw trace ID vào mọi metric. Kiểm tra logging bridge/MDC integration theo phiên bản Java Agent hoặc starter đang dùng; không giả định mọi logging framework tự động được correlate.

Log body nên chứa thông tin vận hành đã chuẩn hóa như `payment.authorization.failed`, error category hoặc mã lỗi. Tránh request body, Authorization header, email và SQL parameters.

## 6. Đánh giá hiệu năng và chi phí

Hiệu năng cần được đo trên workload đại diện. Không thể kết luận overhead chỉ từ cấu hình hoặc số lượng span.

### 6.1. Sampling

`always_on` giữ mọi trace được tạo, có thể làm tăng CPU, network, Collector memory và backend ingest. Tuy nhiên, giảm sampling quá mạnh có thể làm mất trace cần cho điều tra.

Reviewer cần ghi rõ:

- Tỷ lệ trace dự kiến theo service/environment.
- Head sampling hay tail sampling.
- Cách các service giữ cùng trace decision.
- Có yêu cầu ưu tiên giữ error hoặc latency outliers không.
- Tail sampler có đủ memory, decision wait và routing affinity không.
- Tác động tới trace completeness và exemplars.

Ví dụ head sampling theo tỷ lệ trong Java SDK:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

Đây là ví dụ giữ khoảng 10% trace theo trace ID ratio và tôn trọng parent decision theo sampler đã chọn. Nó không bảo đảm giữ tất cả error trace. Nếu yêu cầu phải giữ trace lỗi hoặc trace chậm, đánh giá tail sampling tại Collector; cần giữ các span của cùng trace đi tới cùng sampling decision point và cấp đủ tài nguyên cho decision window.

### 6.2. Metric cardinality

`request.id`, `user.id`, email, order ID và raw URL trong metric attributes tạo số tổ hợp rất lớn. Metrics backend có thể phát sinh hàng nghìn hoặc hàng triệu series ngoài dự kiến.

Thay bằng dimensions có tập giá trị giới hạn:

- `http.route` dùng route template.
- `http.request.method` dùng tập method hữu hạn.
- `http.response.status_code` dùng status code.
- `outcome` dùng nhóm `success`, `failure`, `timeout`.
- `deployment.environment.name` dùng taxonomy thống nhất.

Trace/log có thể giữ một số correlation IDs theo policy và quyền truy cập phù hợp; không biến chúng thành metric dimensions.

### 6.3. Histogram bucket budget

Với explicit histogram có `B` boundaries, mỗi data point có `B+1` bucket counts. Tăng boundaries làm payload của data point lớn hơn. Khi backend chuyển sang Prometheus classic histogram, mỗi bucket có thể trở thành một time series riêng.

Đánh giá:

- Có boundary tại SLO và các ngưỡng cảnh báo quan trọng không?
- Có quá nhiều bucket ở vùng không phục vụ quyết định vận hành không?
- Các service có cùng metric semantics dùng boundaries tương thích không?
- Backend đang giữ OTLP histogram hay chuyển sang Prometheus classic/native?
- Tổng số data points và attributes có nằm trong ngân sách không?

Không chọn số bucket tối đa theo cảm tính. Dùng phân bố latency và truy vấn cần hỗ trợ để quyết định.

### 6.4. Processor, batching và memory

Collector nên có memory limiter và batch processor phù hợp. `batch` giảm số lần export bằng cách gom data points; nó không giảm cardinality hoặc số bucket của từng histogram.

Ví dụ cấu hình minh họa:

~~~yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:
    timeout: 5s
    send_batch_size: 512
    send_batch_max_size: 1024

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
~~~

Ví dụ cần được ghép với receiver/exporter đầy đủ của deployment và kiểm tra theo Collector distribution/version. `send_batch_max_size` giới hạn số phần tử trong batch, không phải số byte. Cần đo request size, export latency, queue pressure và backend ingest thực tế.

### 6.5. Đo overhead

Chạy cùng workload ở ít nhất hai chế độ:

1. Không bật instrumentation hoặc baseline tương đương.
2. Bật instrumentation với cấu hình dự kiến production.

So sánh:

| Chỉ số | Baseline | Có OTel | Mức thay đổi |
|---|---:|---:|---:|
| p50 request latency | Đo | Đo | Tính từ số đo |
| p95 request latency | Đo | Đo | Tính từ số đo |
| p99 request latency | Đo | Đo | Tính từ số đo |
| CPU process | Đo | Đo | Tính từ số đo |
| Heap/GC pressure | Đo | Đo | Tính từ số đo |
| Export bytes/second | Không áp dụng hoặc đo nền | Đo | Tính từ số đo |
| Collector CPU/memory | Đo nền | Đo | Tính từ số đo |
| Dropped telemetry | Đo | Đo | Phải nằm trong ngưỡng chấp nhận |

Không điền số liệu giả vào báo cáo. Lặp lại benchmark với concurrency và request mix đại diện, ghi rõ máy chạy, JDK, agent/SDK version, sampling, exporter và Collector resources.

## 7. Đánh giá bảo mật và chính sách dữ liệu

Bảo mật cần kiểm tra dữ liệu ngay từ nguồn, đường truyền, Collector, backend và log vận hành.

### 7.1. Phân loại dữ liệu

| Loại | Ví dụ | Quy tắc |
|---|---|---|
| Technical | HTTP method, route template, status, service version | Thu thập theo schema |
| Internal operational | Cluster, namespace, queue name, error category | Chỉ truy cập theo nhu cầu vận hành |
| Confidential business | Order reference, tenant metadata, payment outcome | Có mục đích, giảm thiểu và kiểm soát truy cập |
| Personal data | Email, phone, user identity, IP theo ngữ cảnh | Tránh thu thập hoặc xử lý theo policy được duyệt |
| Secret/restricted | Password, token, API key, cookie, private key | Không ghi vào telemetry |

### 7.2. Kiểm tra các trường rủi ro

Thiết kế ban đầu có:

- `user.email` trong span.
- `request.id` và `user.id` trong metric attributes.
- Raw URL chứa path identifiers.
- Request body trong log lỗi.
- Authorization token trong OTLP header.
- Debug exporter `detailed` có thể in toàn bộ payload.

Đây là các điểm phải xử lý trước production. Collector redaction không thể ngăn dữ liệu nhạy cảm đã đi qua network hoặc xuất hiện trong log trước processor. Ngăn instrumentation tạo trường bị cấm là lớp kiểm soát đầu tiên.

### 7.3. TLS, mTLS và authentication

OTLP endpoint production cần TLS. Client phải xác minh CA và hostname của Collector. Nếu dùng mTLS, Collector xác minh client certificate theo CA tin cậy. Receiver có thể yêu cầu thêm authenticator cho bearer token hoặc credential theo extension được hỗ trợ.

Ví dụ Java Agent dùng OTLP gRPC qua TLS/mTLS:

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.observability.svc:4317
OTEL_EXPORTER_OTLP_CERTIFICATE=/var/run/otel-certs/collector-ca.crt
OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE=/var/run/otel-certs/client.crt
OTEL_EXPORTER_OTLP_CLIENT_KEY=/var/run/otel-certs/client.key
~~~

Các file phải được mount từ Secret/secret manager, giới hạn quyền đọc và có rotation. Không đưa private key hoặc token vào Git, image hay log. Nếu cần bearer token, inject từ Secret và xác minh receiver authenticator thực sự được bật.

### 7.4. Debug exporter và log exposure

`debug` exporter với `verbosity: detailed` có thể in span attributes, log bodies và metric data points vào stdout/stderr. Nếu log Collector được chuyển tới hệ thống log dùng chung, payload có thể được nhân bản sang một nơi có quyền truy cập rộng hơn.

Trong production:

- Không bật debug exporter thường trực nếu không có mục đích và giới hạn rõ.
- Redact trước mọi nhánh exporter có thể ghi payload.
- Giới hạn signal, replica, verbosity và thời gian bật.
- Hạn chế quyền đọc Collector logs.
- Tắt debug sau khi điều tra.

### 7.5. Access, tenant và retention

Xác định ai có quyền xem traces/logs chứa dữ liệu nghiệp vụ, ai quản lý retention, ai có thể export hoặc chia sẻ dữ liệu. Nếu multi-tenant, không route chỉ dựa vào `tenant.id` do client tự khai báo mà chưa xác thực.

Retention phải được quy định theo signal và mục đích. Nếu phát hiện secret đã được ingest, xóa attribute ở pipeline hiện tại không xóa dữ liệu đã lưu trong backend, index, archive hoặc backup. Cần quy trình incident response, rotate credential và xử lý các bản sao theo policy.

## 8. Bảng findings của thiết kế ban đầu

Bảng dưới đây minh họa cách ghi nhận finding. Mức độ cần được xác nhận theo exposure thực tế và quy định tổ chức.

| ID | Nhóm | Finding | Mức độ gợi ý | Tác động |
|---|---|---|---|---|
| Q-01 | Chất lượng | Java Agent và SDK programmatic cùng sở hữu runtime | High | Telemetry trùng, Resource/sampler/exporter không nhất quán |
| Q-02 | Chất lượng | `service.name` thay theo Pod và version là `latest` | High | Không thể nhóm service và xác định release |
| Q-03 | Chất lượng | Span name chứa raw URL; chưa chứng minh context propagation | Medium/High | Cardinality span name và trace bị đứt |
| P-01 | Hiệu năng | Request/user IDs và raw URL làm metric dimensions | Critical/High | Series explosion, tăng ingest và storage |
| P-02 | Hiệu năng | `always_on` không có volume budget | High | Tăng CPU, network và backend cost |
| P-03 | Hiệu năng | Histogram/collection/export budget chưa được xác định | Medium | Payload và memory có thể vượt dự toán |
| S-01 | Bảo mật | OTLP plaintext và exporter backend insecure | Critical nếu đi qua mạng không tin cậy | Có thể bị nghe lén hoặc sửa dữ liệu |
| S-02 | Bảo mật | Token được khai báo tĩnh trong cấu hình | Critical nếu token thật bị commit/log | Credential exposure và khó rotation |
| S-03 | Bảo mật | Email, request body và exception message vào telemetry | High/Critical theo loại dữ liệu | Rò rỉ dữ liệu cá nhân/nghiệp vụ |
| S-04 | Bảo mật | Debug detailed trên mọi signal | High | Payload nhạy cảm xuất hiện trong Collector logs |
| G-01 | Governance | Không có owner, retention, access và rollback | Medium/High | Khó kiểm soát thay đổi và ứng phó sự cố |

### 8.1. Cách xếp mức độ

| Mức | Ý nghĩa | Hành động |
|---|---|---|
| Critical | Secret/dữ liệu bị cấm bị lộ hoặc endpoint không bảo vệ trong trust boundary không an toàn | Chặn rollout hoặc xử lý ngay theo incident process |
| High | Lỗi có thể làm mất khả năng quan sát quan trọng, tạo chi phí lớn hoặc mở rộng bề mặt tấn công | Sửa trước production/canary mở rộng |
| Medium | Có ảnh hưởng đáng kể nhưng có kiểm soát tạm thời | Có owner và deadline trong kế hoạch release |
| Low | Cải thiện độ rõ ràng hoặc maintainability | Ghi backlog và theo dõi |

Không gán mức Critical chỉ vì một pattern xuất hiện trong ví dụ. Reviewer cần xác minh endpoint có public hay không, token là placeholder hay credential thật, dữ liệu có được gửi tới production hay không và backend/log retention đang áp dụng thế nào.

## 9. Đề xuất thiết kế sau review

Thiết kế đích nên phân định rõ trách nhiệm:

- Java Agent hoặc SDK/starter là chủ sở hữu instrumentation runtime theo một lựa chọn được ghi nhận.
- Ứng dụng tạo custom spans có tên ổn định và attributes đã được duyệt.
- Resource identity lấy từ release/deployment metadata.
- Metrics dùng dimensions hữu hạn, histogram boundaries theo SLO.
- Sampling có owner và ngân sách.
- OTLP tới Collector qua TLS/mTLS và receiver authentication.
- Collector áp dụng memory limiter, redaction, batching và export routing.
- Backend có access control, tenant isolation và retention.
- CI có resource contract, policy tests và integration test.

~~~mermaid
flowchart LR
    A[Spring Boot services] -->|OTLP TLS / mTLS| B[Collector receiver]
    B --> C[Memory limiter]
    C --> D[Redaction / policy]
    D --> E[Batch]
    E --> F[Signal exporters]
    F --> G[Traces backend]
    F --> H[Metrics backend]
    F --> I[Logs backend]
    J[CI policy and integration tests] --> A
    J --> B
~~~

## 10. Cấu hình ứng dụng sau khi sửa

### 10.1. Resource ổn định

~~~bash
OTEL_SERVICE_NAME=checkout-service
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.4.1,deployment.environment.name=production
~~~

Service name giống nhau giữa replicas. Instance identity có thể được bổ sung từ runtime detector hoặc deployment metadata theo policy. Version lấy từ build/release thay vì `latest`.

### 10.2. Chọn một SDK owner

Nếu dùng Java Agent, không tự tạo provider/exporter thứ hai ngoài thiết kế. Custom instrumentation dùng API được agent hỗ trợ và không tạo một global SDK khác. Nếu ứng dụng sở hữu SDK, cấu hình exporter, Resource, sampler, reader và shutdown tập trung trong application configuration.

### 10.3. OTLP endpoint và TLS

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.observability.svc:4317
OTEL_EXPORTER_OTLP_CERTIFICATE=/var/run/otel-certs/collector-ca.crt
OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE=/var/run/otel-certs/client.crt
OTEL_EXPORTER_OTLP_CLIENT_KEY=/var/run/otel-certs/client.key
~~~

Nếu receiver yêu cầu token ngoài mTLS, inject header từ Kubernetes Secret hoặc secret manager theo cơ chế deployment. Không commit giá trị thật. Xác minh hostname endpoint khớp SAN của server certificate.

### 10.4. Sampling và metric dimensions

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

Tỷ lệ chỉ là giá trị thử nghiệm; chọn theo volume, SLO, khả năng điều tra và ngân sách. Metrics giữ dimensions như route template, method, status hoặc outcome; không giữ request/user/trace IDs.

## 11. Cấu hình Collector sau khi sửa

Ví dụ sau minh họa receiver gRPC mTLS, memory limiter, redaction cho một số attribute đã biết, batch và export tới backend có TLS. Cần ghép với auth extension, receiver/exporter phù hợp và schema của Collector distribution/version đang chạy.

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        tls:
          cert_file: /etc/otelcol/tls/server.crt
          key_file: /etc/otelcol/tls/server.key
          client_ca_file: /etc/otelcol/client-ca/ca.crt

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  attributes/redact:
    actions:
      - key: user.email
        action: delete
      - key: http.request.header.authorization
        action: delete
  batch:
    timeout: 5s
    send_batch_size: 512
    send_batch_max_size: 1024

exporters:
  otlp/backend:
    endpoint: telemetry-backend.observability.svc:4317
    tls:
      ca_file: /etc/otelcol/backend-ca/ca.crt

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, attributes/redact, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, attributes/redact, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, attributes/redact, batch]
      exporters: [otlp/backend]
~~~

Các lưu ý khi review ví dụ:

- `client_ca_file` và server certificate/key phục vụ mTLS ở receiver; xác minh behavior của Collector version bằng test client có và không có certificate.
- TLS của exporter là cấu hình riêng với TLS của receiver.
- Attributes processor chỉ xóa attribute keys được khai báo; nó không tự xóa log record body, nested payload hoặc exception message. Ngăn dữ liệu đó ở instrumentation hoặc dùng transform processor phù hợp với Collector version, rồi kiểm thử bằng synthetic marker.
- Redaction ở Collector là lớp phòng vệ bổ sung. Instrumentation không được tạo dữ liệu bị cấm ngay từ đầu.
- `memory_limiter` cần được đặt sớm trong pipeline và giới hạn phải dựa trên memory limit thực của container.
- `send_batch_max_size` giới hạn số phần tử, không phải byte.
- Nếu cần receiver authentication bằng bearer/OIDC, khai báo extension tương ứng có trong binary và kiểm tra schema/version.

## 12. Kế hoạch kiểm thử sau sửa

Một bản sửa chỉ được chấp nhận khi có bằng chứng. Chia kiểm thử thành các lớp:

| Test | Dữ liệu/đầu vào | Kết quả cần xác nhận |
|---|---|---|
| Resource contract | Khởi động từng service | service name/version/environment đúng và nhất quán trên ba signal |
| Trace integration | Request checkout gọi inventory và payment | Cùng trace ID, span hierarchy và route template đúng |
| Error path | Payment trả lỗi giả lập | Span status/error category đúng, không lộ exception payload |
| Metric contract | Ghi request count/duration có giá trị biết trước | Instrument, unit, count/sum/buckets và attributes đúng |
| Cardinality test | Gửi nhiều request IDs khác nhau | Không tạo metric dimensions theo request ID |
| Log correlation | Ghi log khi span active | Log record có trace/span context nếu integration hỗ trợ |
| TLS/mTLS | Client hợp lệ và client thiếu/sai certificate | Client hợp lệ được nhận; client không hợp lệ bị từ chối |
| Auth test | Token hợp lệ, hết hạn và sai audience | Receiver xử lý đúng theo policy |
| Redaction test | Synthetic marker trong attribute/body | Marker bị cấm không xuất hiện ở exporter output |
| Load test | Workload đại diện | Latency, CPU, memory, queue và export bytes nằm trong budget |
| Upgrade test | Agent/SDK/Collector version đích | Không có schema regression hoặc dropped data ngoài ngưỡng |

Unit test cho SDK có thể dùng in-memory reader/exporter. Integration test cần chạy Java Agent hoặc Spring Boot context thật và Collector test instance. Không dùng production backend làm nơi thử dữ liệu nhạy cảm.

## 13. Tiêu chí chấp nhận

Trước khi mở rộng rollout, reviewer và owner cần thống nhất các tiêu chí đo được:

### Chất lượng

- Tất cả service có `service.name`, version và environment đúng schema.
- Một request synthetic tạo được trace xuyên checkout, inventory và payment.
- Span names ổn định; parent-child relationships và status đúng.
- Metric name, unit, attributes và histogram boundaries đáp ứng SLO.
- Logs có correlation context theo integration đã chọn.
- Không có duplicate spans/metrics do SDK ownership chồng lấn.

### Hiệu năng

- Sampling rate và tail-sampling policy có owner, mục tiêu và ngân sách.
- Metric cardinality nằm trong budget đã thống nhất.
- Histogram buckets được chọn theo SLO và backend representation.
- p95/p99 overhead, CPU, heap/GC, Collector memory và export bytes đã được đo.
- Không có dropped telemetry vượt ngưỡng chấp nhận.
- Collector queue/retry và backend ingest có dashboard/alert.

### Bảo mật

- OTLP production được bảo vệ bằng TLS; mTLS/auth được kiểm thử nếu policy yêu cầu.
- Không có token, password, cookie, private key hoặc request body nhạy cảm trong telemetry.
- Redaction test pass trước exporter branches.
- Secret lấy từ secret manager/Kubernetes Secret, có quyền đọc và rotation.
- Debug exporter không bật thường trực ngoài chính sách đã duyệt.
- Backend access, tenant isolation và retention có owner.

### Vận hành và governance

- Có owner cho agent/SDK, Resource schema, Collector pipeline và data policy.
- Version matrix được pin và có release notes review.
- Config được quản lý bằng code và có audit.
- Có canary, rollback và incident procedure.
- Runtime config sau rollout khớp desired config.

## 14. Báo cáo review mẫu

Mỗi finding nên có bằng chứng và hành động cụ thể. Tránh ghi nhận xét chung như “cần tối ưu observability” mà không chỉ ra vị trí, tác động và cách xác minh.

~~~text
REVIEW ID:
SERVICE:
REVIEWER:
DATE:
AGENT / SDK / SPRING BOOT / COLLECTOR VERSIONS:
SCOPE:

DECISION:
  ACCEPT
  ACCEPT WITH ACTIONS
  BLOCK

FINDING:
  ID:
  CATEGORY: QUALITY | PERFORMANCE | SECURITY | GOVERNANCE
  SEVERITY: CRITICAL | HIGH | MEDIUM | LOW
  EVIDENCE:
  IMPACT:
  RECOMMENDATION:
  OWNER:
  DUE DATE:
  VALIDATION:

MEASUREMENTS:
  BASELINE:
  INSTRUMENTED:
  SAMPLING:
  CARDINALITY:
  EXPORT VOLUME:
  COLLECTOR CPU / MEMORY:
  DROPPED TELEMETRY:

RESIDUAL RISKS:
ROLLBACK PLAN:
ACCEPTANCE EVIDENCE:
~~~

Một finding tốt có thể được kiểm chứng độc lập. Ví dụ:

~~~text
ID: P-01
CATEGORY: PERFORMANCE
SEVERITY: HIGH
EVIDENCE: Metric app.checkout.requests có request.id trong data point attributes.
IMPACT: Mỗi request có thể tạo một series mới, làm tăng ingest và storage.
RECOMMENDATION: Loại request.id khỏi metric dimensions; giữ correlation ID trong trace/log theo policy.
OWNER: checkout-service team
VALIDATION: Gửi 10.000 request với IDs khác nhau; số series không tăng theo số request.
~~~

## 15. Thực hành review theo nhóm

Chia nhóm thành ba vai trò:

- **Application owner:** giải thích instrumentation, Resource, span/metric/log schema và SDK lifecycle.
- **Platform/SRE reviewer:** giải thích Collector topology, sampling, batching, capacity và export path.
- **Security/data reviewer:** phân loại dữ liệu, xác minh TLS/auth, redaction, access và retention.

Mỗi nhóm thực hiện:

1. Đọc thiết kế ban đầu và đánh dấu các điểm chưa có bằng chứng.
2. Chọn ba finding có tác động lớn nhất.
3. Viết bằng chứng cần thu thập để xác nhận từng finding.
4. Đề xuất một bản sửa nhỏ nhất đáp ứng yêu cầu.
5. Xây test chứng minh bản sửa hoạt động.
6. Ghi rủi ro còn lại và quyết định ACCEPT, ACCEPT WITH ACTIONS hoặc BLOCK.

Không đánh giá dựa trên số lượng finding. Một review tốt tìm được các rủi ro quan trọng, chỉ ra tác động và đưa ra tiêu chí xác nhận rõ ràng.

## 16. Câu hỏi phản biện

1. Nếu Java Agent và SDK programmatic cùng khởi tạo, làm thế nào chứng minh có telemetry trùng hoặc Resource khác nhau?
2. Vì sao `service.name` không nên chứa Pod name hoặc version?
3. Khi nào nên giữ request ID trong span/log nhưng loại khỏi metric attributes?
4. Head sampling có bảo đảm giữ mọi trace lỗi không? Khi nào cần tail sampling?
5. Vì sao thêm histogram boundaries làm tăng payload nhưng không nhất thiết làm tăng OTLP series?
6. Khi OTLP HTTP dùng endpoint chung và endpoint theo signal, path được xử lý khác nhau thế nào?
7. Vì sao redaction ở Collector không thay thế việc ngăn secret tại instrumentation?
8. Làm thế nào chứng minh mTLS thực sự yêu cầu và xác minh client certificate?
9. Debug exporter có thể làm lộ dữ liệu ở những nơi nào ngoài Collector?
10. Nếu test in-memory pass nhưng backend không có metric, cần điều tra những lớp nào tiếp theo?
11. Làm thế nào phát hiện config runtime bị drift khỏi Git?
12. Khi đổi semantic convention hoặc metric name, cần kế hoạch backward compatibility nào?

## 17. Checklist quyết định cuối cùng

- [ ] Mục tiêu observability và SLO được xác định.
- [ ] Đường đi traces, metrics, logs đã được lập bản đồ.
- [ ] SDK owner trong mỗi JVM đã rõ.
- [ ] Resource schema ổn định và thống nhất.
- [ ] Span names, attributes và context propagation đúng.
- [ ] Metrics có instrument, unit, dimensions và boundaries phù hợp.
- [ ] Sampling có policy và ngân sách.
- [ ] Overhead được đo với workload đại diện.
- [ ] Collector có memory, batching và export policy phù hợp.
- [ ] OTLP transport, TLS/mTLS và authentication được xác minh.
- [ ] Secret và dữ liệu cá nhân không xuất hiện trong telemetry.
- [ ] Redaction được test trước exporter branches.
- [ ] Backend access, tenant và retention có owner.
- [ ] Version/config được pin, review và audit.
- [ ] Có canary, rollback và incident response.
- [ ] Findings có owner, deadline và validation evidence.

## 18. Nguyên tắc kết luận review

Một thiết kế OpenTelemetry chỉ nên được chấp nhận khi telemetry trả lời đúng câu hỏi vận hành, overhead được đo trong ngân sách và dữ liệu được bảo vệ trên toàn đường đi. Chất lượng phụ thuộc vào SDK ownership, Resource identity, span hierarchy, context propagation, metric semantics và log correlation. Hiệu năng phụ thuộc vào sampling, cardinality, histogram resolution, collection frequency, batching, queue và Collector capacity. Bảo mật phụ thuộc vào data minimization, redaction tại nguồn, TLS/mTLS, authentication, secret lifecycle, access control và retention.

Reviewer cần ghi rõ finding, bằng chứng, tác động, mức độ, owner, cách sửa và test xác nhận. Các thay đổi lớn nên được canary, so sánh với baseline và có rollback. Một cấu hình trông hợp lệ chưa chứng minh telemetry end-to-end hoạt động; chỉ kết quả kiểm thử và số đo runtime mới xác nhận được thiết kế trong điều kiện thực tế.

## Tài liệu tham khảo

- [OpenTelemetry Java SDK](https://opentelemetry.io/docs/languages/java/sdk/)
- [OpenTelemetry Collector configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/)
- [OpenTelemetry sampling](https://opentelemetry.io/docs/concepts/sampling/)
- [OpenTelemetry security](https://opentelemetry.io/docs/security/)
