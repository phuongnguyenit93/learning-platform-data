# Dùng tài nguyên chung để liên kết traces, metrics và logs

Trong hệ thống Java/Spring Boot, traces, metrics và logs thường được tạo bởi nhiều thư viện và được gửi qua các pipeline khác nhau. Khi mỗi tín hiệu dùng một bộ thông tin nhận diện khác nhau, người vận hành khó xác định metric nào thuộc service tạo ra log, hoặc log nào mô tả span đang làm request chậm. OpenTelemetry giải quyết phần nền tảng của vấn đề bằng cách gắn **Resource** nhất quán cho các tín hiệu, đồng thời cung cấp trace context để liên kết một sự kiện log với span và exemplar để nối một phép đo metric với trace liên quan.

Resource mô tả entity phát telemetry, chẳng hạn service, phiên bản, môi trường và instance. Khi traces, metrics và logs dùng cùng Resource identity, backend có thể nhóm chúng theo cùng service và deployment. Tuy nhiên, Resource không nhận diện từng request. Muốn liên kết một log cụ thể với một trace, log cần mang Trace ID và Span ID từ Context hiện hành. Muốn đi từ một metric data point đến trace đại diện cho phép đo, cần exemplar có trace context và backend hỗ trợ hiển thị liên kết đó.

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, chương Liên kết các tín hiệu. Nội dung phân biệt Resource, instrumentation scope và record attributes; thiết kế shared Resource cho traces/metrics/logs; truyền trace context vào logs; sử dụng exemplars cho metrics; cấu hình Java agent/Spring Boot; và kiểm chứng liên kết end-to-end mà không làm tăng cardinality ngoài kiểm soát.

## 1. Ba tín hiệu và ba cách liên kết

Mỗi signal trả lời một câu hỏi khác nhau:

- **Traces:** request đã đi qua những service và operation nào, mỗi bước mất bao lâu?
- **Metrics:** hệ thống đang hoạt động ra sao theo thời gian, ví dụ latency, throughput và error rate?
- **Logs:** sự kiện cụ thể nào đã xảy ra và có chi tiết gì để giải thích lỗi?

Để điều tra một sự cố, thường cần di chuyển giữa các góc nhìn:
1. Dashboard metric cho thấy latency p99 tăng.
2. Exemplar trên histogram đưa người vận hành đến một trace mẫu.
3. Trace cho thấy span database hoặc HTTP client bị chậm.
4. Log có cùng Trace ID/Span ID giải thích lỗi hoặc dữ liệu đầu vào của operation.

~~~mermaid
flowchart TD
    A["Metrics dashboard: latency p99 tăng"] --> B["Exemplar trên metric"]
    B --> C["Trace ID / Span ID"]
    C --> D["Distributed trace"]
    D --> E["Span cụ thể"]
    E --> F["Logs có cùng Trace ID và Span ID"]
    G["Shared Resource identity"] --> A
    G --> D
    G --> F
~~~

Shared Resource giúp nhóm dữ liệu cùng service/deployment. Trace context liên kết log với operation cụ thể. Exemplars liên kết metric measurement với trace context. Ba cơ chế bổ sung nhau và không thể thay thế hoàn toàn cho nhau.

## 2. Resource là danh tính chung của entity phát telemetry

Resource là tập attributes mô tả entity phát ra telemetry. Trong ứng dụng service, các thuộc tính thường dùng gồm:

| Resource attribute | Ý nghĩa | Ví dụ |
|---|---|---|
| `service.name` | Tên service ổn định | `orders-api` |
| `service.namespace` | Nhóm hoặc namespace logic của service | `commerce` |
| `service.version` | Phiên bản service đang chạy | `2.3.0` |
| `service.instance.id` | Định danh một instance cụ thể | Pod UID hoặc instance ID |
| `deployment.environment.name` | Môi trường triển khai | `production` |
| `cloud.region` | Region cloud nếu có | `ap-southeast-1` |
| `k8s.namespace.name` | Kubernetes namespace | `commerce-prod` |
| `k8s.pod.name` | Pod name | `orders-api-7d9c...` |

Các key cần theo semantic conventions của OpenTelemetry và phiên bản schema được sử dụng. Không tự tạo nhiều key gần nghĩa như `env`, `environment`, `deployment.env` nếu đã có thuộc tính chuẩn phù hợp.

### 2.1 Shared Resource giúp nhóm signal

Giả sử cùng một process phát traces, metrics và logs:

~~~text
Resource:
  service.name = orders-api
  service.namespace = commerce
  service.version = 2.3.0
  deployment.environment.name = production
  service.instance.id = orders-api-pod-7d9c
~~~

Nếu cả ba signal dùng cùng các thuộc tính này, backend có thể lọc theo:
- Service `orders-api`.
- Namespace `commerce`.
- Version `2.3.0`.
- Environment `production`.
- Instance cụ thể `orders-api-pod-7d9c`.

Khi rollout phiên bản mới, `service.version` giúp phân biệt telemetry của bản cũ và bản mới. Khi một pod có vấn đề, `service.instance.id` hỗ trợ khoanh vùng instance.

### 2.2 Resource không phải request context

Không đưa các giá trị thay đổi theo request vào Resource:
- Trace ID hoặc Span ID.
- User ID hoặc tenant ID.
- URL, route hoặc database query.
- Request ID.
- Cart/order ID.
- HTTP status của một request.

Resource được gắn với entity phát telemetry và thường ổn định trong vòng đời process. Dữ liệu theo operation thuộc span/log attributes; Trace ID và Span ID thuộc trace context. Đưa giá trị động vào Resource có thể làm mỗi request tạo một Resource identity khác nhau, gây phân mảnh và cardinality cao.

## 3. Phân biệt Resource, instrumentation scope và record attributes

Ba lớp metadata có vai trò riêng:

| Lớp | Mô tả | Ví dụ |
|---|---|---|
| Resource | Entity phát telemetry | `service.name=orders-api` |
| Instrumentation scope | Thư viện/component tạo telemetry | `com.example.orders`, version `2.3.0` |
| Record attributes | Chi tiết của span, log hoặc metric data point | `http.route=/orders/{id}` |

Ví dụ một span:

~~~text
Resource:
  service.name = orders-api
  deployment.environment.name = production

Instrumentation scope:
  name = com.example.orders.persistence
  version = 2.3.0

Span:
  name = orders.load
  attributes:
    db.system.name = postgresql
    db.operation.name = SELECT
~~~

Resource cho biết service nào phát telemetry. Scope cho biết instrumentation library nào tạo span. Span attributes mô tả operation cụ thể. Không sao chép toàn bộ Resource thành attributes của từng span hoặc metric point nếu SDK đã mang Resource metadata riêng.

## 4. Tạo một Resource và dùng cho các provider

Khi tự cấu hình OpenTelemetry SDK, tạo Resource một lần rồi áp dụng cho TracerProvider, MeterProvider và LoggerProvider. Cách này giúp các signal dùng cùng service identity.

Ví dụ khởi tạo Resource:

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.sdk.resources.Resource;

Resource serviceResource = Resource.create(
    Attributes.of(
        AttributeKey.stringKey("service.name"), "orders-api",
        AttributeKey.stringKey("service.namespace"), "commerce",
        AttributeKey.stringKey("service.version"), "2.3.0",
        AttributeKey.stringKey("deployment.environment.name"), "production",
        AttributeKey.stringKey("service.instance.id"), "orders-api-pod-7d9c"
    )
);
~~~

Sau đó truyền cùng Resource vào từng provider:

~~~java
SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .setResource(serviceResource)
        // Add sampler and span processors here.
        .build();

SdkMeterProvider meterProvider =
    SdkMeterProvider.builder()
        .setResource(serviceResource)
        // Register metric readers and views here.
        .build();

SdkLoggerProvider loggerProvider =
    SdkLoggerProvider.builder()
        .setResource(serviceResource)
        // Add log record processors here.
        .build();

OpenTelemetrySdk openTelemetry =
    OpenTelemetrySdk.builder()
        .setTracerProvider(tracerProvider)
        .setMeterProvider(meterProvider)
        .setLoggerProvider(loggerProvider)
        .build();
~~~

Đây là khung minh họa phần Resource/provider. Cấu hình đầy đủ cần thêm exporter, sampler, processor, reader và lifecycle shutdown phù hợp. Dùng cùng một OpenTelemetry SDK instance trong ứng dụng để các instrumentation cùng sử dụng provider đã cấu hình.

### 4.1 Kết hợp Resource mặc định và Resource của ứng dụng

SDK hoặc environment detector có thể cung cấp Resource mặc định, ví dụ process, host hoặc container attributes. Ứng dụng có thể kết hợp Resource mặc định với Resource do service khai báo:

~~~java
Resource detected = Resource.getDefault();
Resource application = Resource.create(
    Attributes.of(
        AttributeKey.stringKey("service.name"), "orders-api",
        AttributeKey.stringKey("service.version"), "2.3.0"
    )
);

Resource serviceResource = detected.merge(application);
~~~

Kiểm tra quy tắc merge và precedence theo phiên bản SDK đang dùng; không dựa vào thứ tự merge mà không xác minh. Sau khi tạo, kiểm tra Resource thực tế được export để bảo đảm `service.name`, environment và instance identity có giá trị đúng. Tránh để hai nguồn cấu hình ghi đè nhau ngoài dự kiến.

## 5. Cấu hình Resource khi dùng OpenTelemetry Java agent

Nếu dùng Java agent, thường có thể khai báo service identity qua environment variables:

~~~bash
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.3.0,deployment.environment.name=production
~~~

Agent dùng các giá trị này để cấu hình Resource cho các signal mà agent quản lý. Các thư viện instrumentation được tích hợp đúng qua agent sẽ dùng chung Resource identity.

Trong Kubernetes, instance identity có thể được đưa vào môi trường bằng Downward API hoặc cơ chế tương ứng của nền tảng. Ví dụ:

~~~yaml
env:
  - name: POD_UID
    valueFrom:
      fieldRef:
        fieldPath: metadata.uid
  - name: OTEL_SERVICE_NAME
    value: orders-api
  - name: OTEL_RESOURCE_ATTRIBUTES
    value: service.namespace=commerce,deployment.environment.name=production,service.instance.id=$(POD_UID)
~~~

Cú pháp expansion của biến môi trường trong manifest phụ thuộc nền tảng và cách khai báo. Kiểm tra giá trị thực tế bên trong container và Resource được export; không đưa pod UID vào `service.name` vì tên service cần ổn định giữa các replica.

### 5.1 Resource phải nhất quán ở mọi nguồn telemetry

Nếu traces được phát bởi Java agent nhưng metrics được phát bởi một SDK tự cấu hình riêng, hai nguồn có thể vô tình dùng Resource khác nhau. Ví dụ:
- Agent dùng `service.name=orders-api`.
- SDK metrics dùng `service.name=orders`.
- Log appender không mang service Resource hoặc dùng environment khác.

Backend khi đó hiển thị ba nhóm service riêng. Cần thống nhất các giá trị identity và kiểm tra từng signal sau khi export.

## 6. Liên kết logs với traces bằng Trace ID và Span ID

Trace context gồm Trace ID, Span ID và các cờ/trạng thái liên quan. Khi log được ghi trong lúc một span đang active, log record có thể mang Trace ID và Span ID để backend tìm đúng trace/span.

~~~mermaid
sequenceDiagram
    participant C as HTTP Client
    participant S as Spring Boot
    participant T as Tracer
    participant L as Logger
    participant B as Backend
    C->>S: Request với traceparent
    S->>T: Tạo server span
    T->>L: Context hiện hành
    L->>B: Log record + trace_id + span_id
    T->>B: Span
    Note over B: Log và span có thể mở chéo nhau
~~~

Trace ID liên kết các span thuộc cùng distributed trace. Span ID xác định operation cụ thể. Log có cùng Trace ID có thể mở trace; log có cả Span ID có thể định vị span chính xác hơn.

### 6.1 Trace context phải được truyền qua service boundary

W3C Trace Context thường dùng header `traceparent` và có thể có `tracestate`. HTTP instrumentation của OpenTelemetry có thể inject context vào outbound request và extract context ở inbound request.

Nếu service không propagate context:
- Trace mới có thể được tạo thay vì tiếp nối trace cha.
- Log tại service downstream có Trace ID khác.
- Span không có quan hệ parent-child dự kiến.
- Backend không thể mở toàn bộ request path từ một trace.

Kiểm tra propagation cho HTTP client/server, messaging, executor và async callbacks. Thread-local Context không tự động đi qua mọi ranh giới async nếu framework/library không hỗ trợ propagation.

### 6.2 Ghi log trong Context hiện hành

Với OpenTelemetry Logs API, có thể gắn Context hiện hành vào LogRecord:

~~~java
Logger otelLogger = openTelemetry.getLogsBridge()
    .get("com.example.orders", "2.3.0");

otelLogger.logRecordBuilder()
    .setSeverity(Severity.INFO)
    .setBody("Order accepted")
    .setContext(Context.current())
    .setAttribute(
        AttributeKey.stringKey("order.operation"),
        "accept"
    )
    .emit();
~~~

Khi có active span, Context chứa SpanContext để Logs SDK có thể gắn Trace ID và Span ID vào log record theo data model. Nếu không có active span hợp lệ, log vẫn có thể được ghi nhưng không có trace correlation.

Tên API và package cần đồng bộ với OpenTelemetry Java version. Nếu dùng SLF4J/Logback/Log4j bridge hoặc appender, xác minh integration có chuyển trace context vào log record.

### 6.3 Structured logging và MDC

Nhiều hệ thống dùng structured JSON logs. Có thể đưa các trường `trace_id` và `span_id` vào JSON hoặc MDC để backend liên kết logs và traces.

Ví dụ dạng log:

~~~json
{
  "timestamp": "2026-12-05T09:30:00Z",
  "severity": "INFO",
  "message": "Order accepted",
  "service.name": "orders-api",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "order.operation": "accept"
}
~~~

Đây là ví dụ minh họa payload. Key naming phụ thuộc logging framework, appender và backend mapping. Một số integration tự thêm trace/span IDs vào MDC; một số yêu cầu cấu hình pattern hoặc encoder. Không giả định chỉ bật JSON logging là tự có correlation.

MDC có thể giữ giá trị theo thread. Với thread pool và async execution, cần bảo đảm MDC được cập nhật và dọn dẹp đúng để không mang trace ID của request trước sang request sau. Ưu tiên integration có context propagation được hỗ trợ thay vì tự quản lý ThreadLocal không kiểm soát.

## 7. Liên kết metrics với traces bằng exemplars

Metric thường tổng hợp dữ liệu của nhiều request. Một histogram latency có thể chứa hàng nghìn hoặc hàng triệu phép đo, nên không thể gắn toàn bộ Trace ID vào metric attributes mà không làm cardinality tăng rất lớn.

**Exemplar** là mẫu đại diện được gắn với metric data point, có thể chứa Trace ID và Span ID của một phép đo. Khi backend hỗ trợ, người vận hành có thể chọn exemplar từ histogram hoặc metric chart để mở trace liên quan.

~~~mermaid
flowchart LR
    A["Active span: orders.submit"] --> B["Record latency = 240 ms"]
    B --> C["Histogram data point"]
    C --> D["Exemplar"]
    D --> E["Trace ID / Span ID"]
    E --> F["Trace backend"]
~~~

Exemplar tạo cầu nối từ metric aggregation đến một trace cụ thể mà không cần thêm Trace ID vào mọi metric series.

### 7.1 Ghi metric trong active span

Ví dụ ghi latency histogram khi span đang active:

~~~java
Span span = tracer.spanBuilder("orders.submit").startSpan();

try (Scope scope = span.makeCurrent()) {
    long start = System.nanoTime();

    orderService.submit(order);

    double elapsedMs =
        (System.nanoTime() - start) / 1_000_000.0;

    requestLatency.record(
        elapsedMs,
        Attributes.of(
            AttributeKey.stringKey("operation"), "submit"
        )
    );
} finally {
    span.end();
}
~~~

Khi measurement được ghi trong Context có span hợp lệ, SDK có thể chọn exemplar mang trace context tùy exemplar filter/reservoir và cấu hình SDK. Việc ghi measurement trong active span là điều kiện quan trọng để exemplar có thể liên kết trace; nó không bảo đảm mọi phép đo đều tạo exemplar.

### 7.2 Exemplar không phải metric attribute

Không làm như sau:

~~~java
requestLatency.record(
    elapsedMs,
    Attributes.of(
        AttributeKey.stringKey("trace_id"),
        Span.current().getSpanContext().getTraceId()
    )
);
~~~

Đưa Trace ID vào metric attributes tạo một time series/dimension mới cho mỗi trace, làm cardinality tăng nhanh và có thể khiến backend vượt giới hạn series. Trace ID thuộc exemplar/context correlation, không phải dimension metric thông thường.

### 7.3 Điều kiện để exemplar hoạt động

Cần kiểm tra toàn bộ chuỗi:
- SDK có exemplar reservoir/filter phù hợp.
- Measurement được ghi khi Context có span hợp lệ.
- Metric exporter/OTLP pipeline giữ được exemplar data.
- Collector không loại bỏ hoặc làm mất exemplar trong quá trình xử lý.
- Backend hỗ trợ lưu và hiển thị exemplars.
- Dashboard/query được cấu hình để mở trace từ exemplar.
- Trace backend và metrics backend dùng cùng Trace ID namespace/trace store có thể truy cập.

Một số backend chỉ hỗ trợ exemplar cho một số metric type hoặc visualization. Nếu metric chart không hiển thị exemplar, kiểm tra backend capability và ingestion mapping trước khi kết luận SDK không ghi exemplar.

## 8. Dùng Resource chung trong Collector

Nếu ứng dụng đã gắn Resource đúng, Collector thường giữ Resource khi nhận và export telemetry. Tuy nhiên, Collector có thể thêm, sửa hoặc xóa Resource attributes bằng resource processor hoặc transform processor. Cần bảo đảm mọi pipeline traces, metrics và logs áp dụng cùng quy tắc identity.

Ví dụ Resource processor:

~~~yaml
processors:
  resource/service-identity:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert
      - key: service.namespace
        value: commerce
        action: upsert

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [resource/service-identity, batch]
      exporters: [otlp/traces]
    metrics:
      receivers: [otlp]
      processors: [resource/service-identity, batch]
      exporters: [otlp/metrics]
    logs:
      receivers: [otlp]
      processors: [resource/service-identity, batch]
      exporters: [otlp/logs]
~~~

Đây là ví dụ gắn environment/namespace ở Collector. Trong production, tránh ghi đè giá trị service identity chính xác do ứng dụng hoặc resource detector cung cấp nếu không có policy rõ ràng. Nếu pipeline khác nhau áp dụng Resource processor khác nhau, các signal có thể không còn nhóm chung.

### 8.1 Resource processor không tạo trace correlation

Resource processor có thể làm traces, metrics và logs cùng mang `service.name`, nhưng nó không tự thêm Trace ID/Span ID vào logs và không tạo exemplar cho metrics. Những liên kết đó cần trace context ở log record và exemplar data ở metric.

## 9. Correlation giữa các service

Trong distributed system, mỗi service có Resource riêng nhưng các span của cùng một request dùng chung Trace ID.

Ví dụ luồng đặt hàng:

~~~text
orders-api
  Resource:
    service.name = orders-api
  Span:
    trace_id = T1
    span_id = S1

inventory-api
  Resource:
    service.name = inventory-api
  Span:
    trace_id = T1
    span_id = S2
    parent_span_id = S1

payment-api
  Resource:
    service.name = payment-api
  Span:
    trace_id = T1
    span_id = S3
    parent_span_id = S1
~~~

Trace ID chung liên kết các service trong một request. Resource khác nhau cho biết mỗi span thuộc service nào. Logs tại từng service cần mang Trace ID và Span ID tương ứng. Metrics của từng service có Resource riêng; exemplar có thể dẫn đến span cụ thể trong trace T1.

Không đặt `service.name` giống nhau cho tất cả service chỉ để chúng xuất hiện trong cùng nhóm. Làm vậy phá vỡ khả năng phân biệt service. Dùng Trace ID để liên kết request và Resource để phân biệt entity.

## 10. Correlation và cardinality

Một sai lầm thường gặp là đưa mọi ID vào metric dimensions để truy vấn dễ hơn. Các giá trị như Trace ID, Span ID, user ID, order ID và session ID có cardinality rất cao.

| Thuộc tính | Vị trí phù hợp thường gặp | Lý do |
|---|---|---|
| `service.name` | Resource | Nhóm theo service |
| `service.version` | Resource | So sánh release |
| `service.instance.id` | Resource | Khoanh vùng instance |
| `http.route` | Span attributes / metric dimension có kiểm soát | Route template có tập giá trị hữu hạn tương đối |
| `http.response.status_code` | Span/log/metric dimension | Phân nhóm theo status |
| `trace_id` | Trace context, log correlation, exemplar | Định danh trace, không phải metric dimension |
| `span_id` | Trace context, log correlation, exemplar | Định danh span |
| `user.id` | Span/log attributes khi có policy | Có thể nhạy cảm và cardinality cao |
| `order.id` | Span/log attributes khi cần | Không phù hợp làm metric label |

Metrics nên dùng dimensions có tập giá trị được kiểm soát. Nếu cần liên kết metric với một request cụ thể, dùng exemplar. Nếu cần tìm log theo request, dùng Trace ID/Span ID.

### 10.1 Instance identity và cardinality

`service.instance.id` có thể khác giữa các replica. Nó hữu ích cho Resource-level troubleshooting nhưng làm số Resource combinations tăng theo số instance. Đây là điều thường chấp nhận được nếu số instance có giới hạn hợp lý và backend hỗ trợ Resource grouping.

Không dùng request ID hoặc timestamp làm `service.instance.id`. Giá trị này nên ổn định trong vòng đời instance và khác biệt giữa các instance đồng thời.

## 11. Query và điều hướng trong backend

Cách dùng correlation tùy backend, nhưng quy trình thường gồm:

1. Lọc traces theo Resource `service.name`, version và environment.
2. Lọc metrics theo cùng Resource identity.
3. Chọn metric chart hoặc histogram có latency/error bất thường.
4. Mở exemplar để lấy Trace ID.
5. Mở trace theo Trace ID.
6. Chọn span gây chậm và tìm logs có cùng Trace ID/Span ID.
7. So sánh Resource, scope và attributes để xác định service/version/instance.

Không có một cú pháp query chung cho mọi backend. Tên trường và UI link phụ thuộc sản phẩm, nhưng dữ liệu nền phải có Resource identity, log trace context và exemplar để hỗ trợ navigation.

### 11.1 Khi các backend lưu signal riêng biệt

Metrics, traces và logs có thể được gửi đến ba backend khác nhau. Correlation vẫn hoạt động nếu:
- Trace ID được giữ nguyên trong logs.
- Exemplar giữ Trace ID/Span ID.
- Metrics/traces/logs dùng cùng Resource identity.
- Backend có cấu hình datasource/link đến nhau.
- Trace ID format và tenant/namespace mapping tương thích.

Nếu một backend thay đổi Trace ID hoặc loại bỏ exemplar, navigation có thể hỏng dù các signal vẫn được ingest.

## 12. Kiểm thử shared Resource và signal correlation

Kiểm thử cần xác nhận cả metadata và các liên kết cụ thể.

### 12.1 Kiểm tra Resource trên từng signal

Phát một request test tạo:
- Một server span và một child span.
- Một histogram measurement.
- Một log record trong active span.

Sau export, kiểm tra:
- Traces có đúng `service.name`, namespace, version và environment.
- Metrics có cùng Resource identity.
- Logs có cùng Resource identity.
- Instance ID đúng với process/pod đang chạy.
- Instrumentation scope có tên/version đúng nhưng không bị nhầm với service Resource.

Không chỉ kiểm tra cấu hình environment variable; đọc dữ liệu thực tế ở Collector/backend để xác nhận Resource cuối cùng sau các processor.

### 12.2 Kiểm tra log-trace correlation

Dùng một Trace ID test cố định hoặc lấy Trace ID từ response/test instrumentation. Xác minh:
- Log record có Trace ID.
- Span ID trỏ đến span tồn tại.
- Parent/child relationship đúng.
- Backend mở trace từ log và mở log từ span nếu UI hỗ trợ.
- Async task không ghi nhầm Context của request khác.

### 12.3 Kiểm tra metric exemplar

Ghi nhiều phép đo trong active spans và kiểm tra:
- Histogram/data point được export.
- Exemplar xuất hiện theo sampling/reservoir policy.
- Exemplar có Trace ID/Span ID hợp lệ.
- Trace ID trỏ đến trace backend có thể truy vấn.
- Không có Trace ID trong metric attributes thông thường.
- Cardinality metric không tăng theo số request.

Exemplar được chọn theo policy nên không nhất thiết có ở mọi measurement. Test nên phát đủ phép đo và xác nhận exemplar xuất hiện trong điều kiện SDK/backend đã cấu hình, thay vì yêu cầu mọi data point đều có exemplar.

## 13. Ví dụ test với canary request

Một kịch bản end-to-end có thể dùng request test:

~~~http
POST /orders HTTP/1.1
Host: orders.test
Content-Type: application/json
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

{"sku":"SKU-731","quantity":2}
~~~

Trong môi trường test:
- Server span của orders-api nhận Trace ID từ traceparent.
- HTTP client instrumentation truyền context đến inventory-api.
- Service ghi histogram latency khi span đang active.
- Log record ghi trong cùng Context.
- OTLP exporter gửi cả ba signal đến Collector.

Expected relationship:

~~~text
Resource service.name = orders-api

Trace:
  trace_id = 4bf92f3577b34da6a3ce929d0e0e4736
  span_id = 00f067aa0ba902b7

Log:
  trace_id = 4bf92f3577b34da6a3ce929d0e0e4736
  span_id = 00f067aa0ba902b7

Metric exemplar:
  trace_id = 4bf92f3577b34da6a3ce929d0e0e4736
  span_id = 00f067aa0ba902b7
~~~

Fixture này minh họa mối liên hệ. Trong test thực tế, Trace ID/Span ID có thể do test harness tạo và cần kiểm tra format hợp lệ. Không đưa ID test cố định vào production configuration.

## 14. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Traces, metrics, logs hiển thị thành ba service khác nhau | Resource attributes không nhất quán | Chuẩn hóa service.name, namespace, version và environment |
| Trace có nhưng log không có Trace ID | Log không được ghi trong active Context hoặc bridge thiếu correlation | Kiểm tra Context, appender/MDC và Logs API |
| Log có Trace ID nhưng không tìm thấy trace | Trace bị sampling/drop hoặc backend/tenant khác | Kiểm tra sampler, Collector và trace storage |
| Log mở sai span | Span ID bị lấy ngoài Context hoặc MDC stale | Kiểm tra async propagation và cleanup |
| Metric chart không có exemplar | SDK filter/reservoir, exporter hoặc backend không hỗ trợ | Kiểm tra từng tầng exemplar |
| Metric cardinality tăng đột biến | Trace ID/user ID/order ID bị thêm vào dimensions | Chuyển sang exemplar hoặc log/trace attributes |
| Một số service không nối cùng trace | W3C propagation bị thiếu hoặc bị ghi đè | Kiểm tra traceparent/tracestate qua HTTP/messaging |
| Resource service.name thay đổi giữa replica | Gắn pod name vào service.name | Dùng service.name ổn định, instance ID riêng |
| Logs và traces có environment khác nhau | Java agent và logging SDK dùng Resource riêng | Dùng cùng Resource/config cho mọi provider |
| Correlation mất sau Collector | Processor xóa Trace ID/exemplar hoặc Resource | Kiểm tra transform/filter và OTLP output |

## 15. Quy trình triển khai correlation

1. Chọn bộ Resource attributes chuẩn cho service.
2. Dùng cùng Resource cho TracerProvider, MeterProvider và LoggerProvider nếu tự cấu hình SDK.
3. Nếu dùng Java agent, khai báo service identity qua OTEL_SERVICE_NAME và OTEL_RESOURCE_ATTRIBUTES.
4. Xác minh các thư viện instrumentation dùng cùng OpenTelemetry instance/Resource.
5. Bảo đảm HTTP/messaging propagation giữ Trace Context.
6. Cấu hình logging bridge/appender để log record nhận Context hiện hành.
7. Ghi logs trong active span và kiểm tra Trace ID/Span ID.
8. Ghi metrics trong active Context nếu muốn exemplar liên kết trace.
9. Kiểm tra SDK exemplar filter/reservoir, OTLP exporter và backend support.
10. Không thêm Trace ID/Span ID vào metric dimensions.
11. Kiểm tra Collector không làm mất Resource, log context hoặc exemplars.
12. Dùng request canary để kiểm tra đường đi từ ứng dụng đến ba backend.
13. Cấu hình datasource/link và quyền truy cập giữa metrics, traces và logs backend.
14. Theo dõi cardinality và xác minh correlation sau mỗi lần nâng SDK/agent/backend.

## 16. Checklist nghiệm thu

### Resource identity
- [ ] Traces, metrics và logs có cùng `service.name`.
- [ ] Namespace, version và environment nhất quán.
- [ ] Instance ID ổn định trong vòng đời instance và khác giữa replica.
- [ ] Resource không chứa Trace ID, user ID hoặc request ID.
- [ ] Scope metadata không bị nhầm với Resource.

### Logs và traces
- [ ] HTTP/messaging trace context được propagate.
- [ ] Logs ghi trong active Context có Trace ID/Span ID.
- [ ] MDC/structured logging không giữ Context cũ qua thread reuse.
- [ ] Backend có thể tìm log theo Trace ID và mở span tương ứng.
- [ ] Sampling/drop policy được tính đến khi log tham chiếu trace.

### Metrics và traces
- [ ] Measurement được ghi khi Context có span hợp lệ nếu cần exemplar.
- [ ] SDK/exporter/backend giữ được exemplar.
- [ ] Exemplar Trace ID/Span ID trỏ đến trace có thể truy vấn.
- [ ] Trace ID không nằm trong metric attributes thông thường.
- [ ] Cardinality và số series nằm trong giới hạn.

### End-to-end
- [ ] Collector giữ Resource và trace context đúng.
- [ ] Ba signal đến đúng backend/tenant.
- [ ] Backend links/datasources được cấu hình.
- [ ] Canary request đi qua đủ service và có log/metric/trace liên quan.
- [ ] Có kiểm thử regression khi nâng SDK, Java agent hoặc Collector.

Shared Resource identity giúp traces, metrics và logs được nhóm theo cùng service, version, environment và instance. Trace context cung cấp liên kết chính xác giữa log và span; exemplars cung cấp đường từ metric data point đến trace mẫu. Khi ba cơ chế được cấu hình nhất quán trong Java/Spring Boot, được giữ nguyên qua Collector và được backend hỗ trợ, người vận hành có thể chuyển từ dashboard đến trace rồi đến log mà không phải đưa Trace ID vào metric dimensions hoặc làm cardinality tăng mất kiểm soát.