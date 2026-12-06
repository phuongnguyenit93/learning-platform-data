# Tích hợp hệ nhật ký Loki hoặc nền tảng khác qua OTLP

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích cách LogRecord của OpenTelemetry mang Resource, Instrumentation Scope, timestamp, severity, body, attributes và trace context.
- Phân biệt log correlation qua MDC với việc xuất log thành OpenTelemetry Logs qua OTLP.
- Chọn cách thu thập log từ Java/Spring Boot bằng Java Agent, Logback appender hoặc stdout/file receiver.
- Cấu hình OpenTelemetry Collector nhận Logs và gửi đến Loki bằng OTLP/HTTP.
- Cấu hình Loki native OTLP ingestion, Structured Metadata và schema storage cần thiết.
- Hiểu cách Resource attributes, Scope attributes và LogRecord attributes được ánh xạ vào Loki labels, log line và Structured Metadata.
- Thiết kế label strategy có cardinality thấp và truy vấn logs bằng LogQL.
- Gửi Logs đến các nền tảng khác có hỗ trợ OTLP, đồng thời kiểm tra endpoint, protocol, authentication và tenant.
- Chẩn đoán lỗi ingestion, dữ liệu bị drop, sai timestamp, metadata vượt giới hạn và log bị nhân đôi.
- Liên kết logs với traces bằng Trace ID và Span ID để điều tra request xuyên dịch vụ.

## Bối cảnh

Bài thuộc chương **Tương thích hệ sinh thái** trong module **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**. Module hướng dẫn tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot để thu thập traces, metrics và logs có ngữ cảnh thống nhất, thiết kế spans, propagation, sampling, semantic conventions và xuất telemetry qua Collector để chẩn đoán luồng yêu cầu xuyên dịch vụ.

Ứng dụng Java thường đã dùng SLF4J, Logback hoặc Log4j để ghi log. OpenTelemetry không yêu cầu thay toàn bộ logging framework này. Thay vào đó, Logs API, SDK và các appender/bridge có thể chuyển log event thành LogRecord theo data model thống nhất, bổ sung Resource và trace context rồi export qua OTLP.

Grafana Loki là một hệ thống lưu trữ và truy vấn logs. Loki hỗ trợ native OTLP ingestion qua HTTP. OpenTelemetry Collector có thể nhận log từ Java/Spring Boot hoặc từ các nguồn khác, xử lý và gửi đến Loki bằng exporter OTLP/HTTP. Các nền tảng log khác có thể nhận OTLP/gRPC hoặc OTLP/HTTP; cần kiểm tra protocol, endpoint path, authentication và signal support của từng nền tảng.

Điểm quan trọng là **MDC correlation và OTLP log export là hai chức năng khác nhau**. MDC có thể thêm Trace ID/Span ID vào dòng log để người vận hành tìm liên kết. Logback OpenTelemetry appender hoặc Java Agent log instrumentation mới chuyển log event thành LogRecord và gửi nó qua Logs pipeline.

## 1. Kiến trúc đường đi của logs

Một pipeline phổ biến cho Java/Spring Boot:

```mermaid
flowchart LR
    A[Java / Spring Boot] --> B[SLF4J + Logback]
    B --> C[OpenTelemetry Log appender or Java Agent bridge]
    C --> D[OpenTelemetry Logs SDK]
    D --> E[OTLP exporter]
    E --> F[OpenTelemetry Collector]
    F --> G[Loki OTLP HTTP endpoint]
    G --> H[Grafana Explore / LogQL]
    B --> I[stdout or file]
    I --> J[Collector filelog receiver]
    J --> F
```

Có hai đường thu thập chính:

- **Direct appender/bridge:** logging event được chuyển thành LogRecord trong process và gửi qua OTLP. Đường này có thể giữ trace context chính xác nếu appender đọc active Context tại thời điểm ghi log.
- **stdout/file collection:** ứng dụng ghi log ra console hoặc file; Collector đọc, parse và chuyển thành LogRecord. Cách này phù hợp với ứng dụng cũ hoặc log hệ thống, nhưng cần định dạng ổn định và parser đúng.

Collector thường là điểm trung tâm để batch, lọc, làm giàu Resource, xử lý retry, quản lý authentication và định tuyến đến nhiều backend. Với môi trường nhỏ, ứng dụng có thể gửi trực tiếp đến một backend hỗ trợ OTLP, nhưng khi đó mỗi ứng dụng phải quản lý endpoint, credential và retry policy.

## 2. OpenTelemetry Logs data model

OpenTelemetry chuẩn hóa log thành LogRecord. Các trường quan trọng:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Timestamp | Thời điểm sự kiện xảy ra | 2026-12-05T10:15:30Z |
| ObservedTimestamp | Thời điểm hệ thống thu thập quan sát log | Thời điểm Collector nhận log |
| TraceId | Trace chứa hoạt động tạo log | ID của request |
| SpanId | Span đang active khi log được tạo | ID span xử lý request |
| TraceFlags | Cờ trace context | Sampled flag |
| SeverityText | Mức log dạng chữ | INFO, WARN, ERROR |
| SeverityNumber | Mức log chuẩn hóa dạng số | Giá trị severity của OTel |
| Body | Nội dung log chính | Payment authorization failed |
| Attributes | Trường có cấu trúc của log event | payment.provider, error.type |
| Resource | Nguồn phát log | service.name, service.version |
| InstrumentationScope | Thư viện/module phát telemetry | Tên instrumentation scope |

Resource mô tả service hoặc process phát log; LogRecord attributes mô tả sự kiện cụ thể. Không đưa request ID, user ID hoặc order ID thành Resource attribute vì chúng thay đổi theo từng request. Chúng thuộc log attributes nếu có mục đích hợp lệ và đã được phân loại dữ liệu.

### 2.1. Trace correlation

Khi một request có active span, LogRecord có thể mang TraceId và SpanId của span đó. Điều này giúp tìm các log liên quan đến một trace mà không phải suy đoán chỉ dựa trên timestamp hoặc tên service.

Để correlation hoạt động:

1. HTTP server instrumentation extract trace context từ request đến.
2. Server span trở thành active context trong quá trình xử lý.
3. Logging bridge đọc context khi ứng dụng phát log.
4. LogRecord được tạo với TraceId/SpanId tương ứng.
5. OTLP exporter chuyển LogRecord qua Collector đến backend.

Nếu log được ghi từ thread hoặc executor không nhận context, TraceId/SpanId có thể trống. Cần kiểm tra context propagation qua async executor, CompletableFuture, Reactor hoặc message consumer.

## 3. Chọn cách đưa log Java/Spring Boot vào OpenTelemetry

### 3.1. Java Agent log instrumentation

OpenTelemetry Java Agent có instrumentation cho một số logging frameworks. Với cấu hình tương thích, agent có thể bridge log events sang OpenTelemetry Logs và dùng SDK/exporter mà agent quản lý.

Ví dụ cấu hình khởi chạy ứng dụng:

```bash
OTEL_SERVICE_NAME=orders-api \
OTEL_LOGS_EXPORTER=otlp \
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf \
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318 \
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

Ví dụ trên khai báo rõ Logs exporter và OTLP/HTTP endpoint của Collector. Java Agent 2.x dùng http/protobuf làm protocol mặc định; vẫn nên khai báo rõ protocol để cấu hình dễ kiểm tra và tránh nhầm với các SDK/autoconfigure version khác.

Agent cũng có thể bổ sung trace context vào MDC để ứng dụng đưa Trace ID/Span ID vào console/file pattern. Việc MDC có trace fields không tự chứng minh log đã được export qua OTLP; hãy xác minh Logs exporter và Collector pipeline.

### 3.2. Dùng Logback OpenTelemetry appender

Nếu ứng dụng tự quản lý OpenTelemetry SDK hoặc dùng Spring Boot starter phù hợp, có thể dùng OpenTelemetry Logback appender để chuyển Logback events thành LogRecord.

Dependency Maven có dạng:

```xml
<dependency>
  <groupId>io.opentelemetry.instrumentation</groupId>
  <artifactId>opentelemetry-logback-appender-1.0</artifactId>
  <version>OPENTELEMETRY_VERSION</version>
</dependency>
```

Thay OPENTELEMETRY_VERSION bằng phiên bản tương thích với SDK và instrumentation libraries đang sử dụng. Không trộn tùy tiện các version alpha/stable hoặc các release train khác nhau.

Ví dụ cấu hình Logback:

```xml
<configuration>
  <appender name="CONSOLE"
            class="ch.qos.logback.core.ConsoleAppender">
    <encoder>
      <pattern>%d{ISO8601} %-5level %logger - %msg%n</pattern>
    </encoder>
  </appender>

  <appender name="OTEL"
            class="io.opentelemetry.instrumentation.logback.appender.v1_0.OpenTelemetryAppender"/>

  <root level="INFO">
    <appender-ref ref="CONSOLE"/>
    <appender-ref ref="OTEL"/>
  </root>
</configuration>
```

Appender cần được cài đặt với OpenTelemetry instance do ứng dụng hoặc Spring Boot starter quản lý. Với SDK tự cấu hình, việc cài đặt có dạng:

```java
OpenTelemetryAppender.install(openTelemetrySdk);
```

Trong ứng dụng production, đảm bảo SDK đã được khởi tạo trước khi Logback phát các log cần export. Nếu Spring Boot starter đã tự cấu hình appender và SDK, không cài thêm một SDK global thứ hai.

Appender OpenTelemetry nên được gắn trực tiếp với logger. Đặt nó phía sau Logback AsyncAppender có thể làm mất trace correlation vì logging thread context không tự được truyền sang worker thread của AsyncAppender. Dùng BatchLogRecordProcessor của SDK cho việc export bất đồng bộ; console/file appenders vẫn có thể dùng AsyncAppender riêng.

### 3.3. Phân biệt appender export và appender MDC

Hai thư viện thường gặp:

| Thư viện | Vai trò |
|---|---|
| opentelemetry-logback-appender-1.0 | Chuyển Logback events thành OpenTelemetry LogRecords |
| opentelemetry-logback-mdc-1.0 | Thêm Trace ID, Span ID và Trace Flags vào MDC để định dạng log |

MDC appender có thể giúp console/file logs hiển thị trace fields. Nó không thay thế Logs SDK hoặc OTLP exporter. Ngược lại, OpenTelemetry Logback appender có thể export LogRecord mà không cần đưa Trace ID vào text body.

Không cài nhiều bridge có cùng chức năng nếu chưa xác định rõ pipeline. Java Agent có thể đã instrument Logback appender; thêm standalone appender đồng thời có thể làm log bị gửi hai lần. Chọn một đường export và kiểm tra số LogRecord thực tế.

### 3.4. Thu thập stdout/file cho ứng dụng cũ

Nếu ứng dụng chỉ ghi log ra stdout hoặc file, có thể dùng Collector filelog receiver hoặc một agent thu thập log để đọc dữ liệu rồi chuyển thành OpenTelemetry Logs.

Ưu điểm:

- Không phải sửa từng câu lệnh logging.
- Thu thập được ứng dụng bên thứ ba hoặc ứng dụng cũ.
- Có thể chuẩn hóa JSON/text format và thêm Resource attributes ở Collector.

Giới hạn:

- Log text tự do khó parse chính xác.
- Trace context chỉ có nếu dòng log đã chứa trace fields hoặc có cách enrich hợp lệ.
- Phải xử lý log rotation, multiline stack trace, encoding và file permissions.
- Cần bảo đảm parser không biến toàn bộ message thành một attribute không có cấu trúc.

Với Java/Spring Boot mới, direct appender/bridge thường cho LogRecord có cấu trúc và context tốt hơn. Với hệ thống cũ, stdout/file collection là bước chuyển tiếp thực tế.

## 4. Loki native OTLP ingestion

Loki nhận OpenTelemetry Logs qua HTTP native OTLP endpoint. Khi dùng OpenTelemetry Collector, Grafana hướng dẫn dùng exporter otlphttp.

### 4.1. Điều kiện của Loki

Native OTLP ingestion sử dụng Structured Metadata để lưu các thuộc tính không được chọn làm index labels hoặc log line. Vì vậy:

- Loki cần cho phép Structured Metadata bằng limits_config.allow_structured_metadata.
- Structured Metadata được bật mặc định từ Loki 3.0.
- Structured Metadata yêu cầu schema TSDB và schema version v13 trở lên.
- Nếu Loki đang dùng schema cũ, phải lập kế hoạch schema migration trước khi bật native OTLP ingestion.

Ví dụ phần cấu hình limits:

```yaml
limits_config:
  allow_structured_metadata: true
```

Đây chỉ là phần cấu hình giới hạn; một Loki deployment đầy đủ còn cần schema_config, storage_config, compactor và backend storage phù hợp. Không dùng riêng đoạn này làm cấu hình server hoàn chỉnh.

### 4.2. Endpoint và path

Loki native OTLP endpoint dùng đường dẫn:

```text
POST /otlp/v1/logs
```

Khi cấu hình Collector otlphttp exporter, đặt endpoint gốc là:

```text
http://loki:3100/otlp
```

Exporter tự thêm path signal /v1/logs. Nếu cấu hình sẵn endpoint đầy đủ /otlp/v1/logs trong trường endpoint gốc, exporter có thể nối thêm path lần nữa và tạo URL sai. Đây là lỗi cấu hình phổ biến khi Loki trả HTTP 404.

Loki native OTLP ingestion dùng HTTP. Không mặc định rằng OTLP/gRPC trên cổng 4317 cũng được Loki hỗ trợ; ứng dụng có thể gửi gRPC đến Collector, sau đó Collector chuyển tiếp sang Loki bằng OTLP/HTTP.

## 5. Cấu hình OpenTelemetry Collector gửi Logs đến Loki

Ví dụ pipeline nhận OTLP/gRPC hoặc OTLP/HTTP từ ứng dụng, xử lý và gửi Logs đến Loki:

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
    check_interval: 1s
    limit_mib: 512
  batch:
    timeout: 5s

exporters:
  otlphttp/loki:
    endpoint: http://loki:3100/otlp

service:
  pipelines:
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlphttp/loki]
```

Giải thích:

- Receiver otlp nhận Logs từ Java Agent/SDK. Cùng receiver có thể nhận traces và metrics nếu các pipeline tương ứng được khai báo.
- memory_limiter giúp giới hạn memory của Collector khi tải tăng.
- batch gom LogRecords để giảm số lần gửi và overhead mạng.
- otlphttp/loki gửi Logs đến Loki native OTLP endpoint qua HTTP.
- service.pipelines.logs bật đường xử lý Logs; chỉ khai báo component ở đầu file chưa làm component hoạt động.

Endpoint 0.0.0.0 mở listener trên mọi network interface. Trong production, giới hạn network bằng firewall, Kubernetes NetworkPolicy, service mesh hoặc bind localhost nếu chỉ có local clients. Bảo vệ receiver bằng TLS/auth khi nhận dữ liệu qua network không tin cậy.

### 5.1. Xác thực Basic Auth

Nếu Loki gateway hoặc dịch vụ đích yêu cầu Basic Auth, Collector có thể dùng basicauth extension:

```yaml
extensions:
  basicauth/loki:
    client_auth:
      username: loki-writer
      password: REPLACE_WITH_SECRET

exporters:
  otlphttp/loki:
    endpoint: https://loki.example.internal/otlp
    auth:
      authenticator: basicauth/loki
    tls:
      ca_file: /etc/otel/certs/loki-ca.pem

service:
  extensions: [basicauth/loki]
  pipelines:
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlphttp/loki]
```

Đây là ví dụ cấu trúc. Thay credential bằng secret injection từ môi trường quản lý secrets; không commit password vào repository. Component basicauth phải có trong Collector distribution đang dùng.

### 5.2. Multi-tenancy

Một số triển khai Loki bật multi-tenancy và yêu cầu header X-Scope-OrgID. Khi đó Collector phải gửi tenant ID hợp lệ theo quy tắc của hệ thống:

```yaml
exporters:
  otlphttp/loki:
    endpoint: https://loki.example.internal/otlp
    headers:
      X-Scope-OrgID: team-orders
```

Chỉ dùng header này khi backend đã bật tenant enforcement. Không nhận tenant ID tùy ý từ request của ứng dụng rồi chuyển thẳng thành header; tenant routing phải được xác thực ở gateway hoặc Collector.

## 6. Ánh xạ OpenTelemetry Logs vào Loki

OTLP data model và Loki data model khác nhau. Loki cần một tập labels để tổ chức log streams, còn các thuộc tính có cardinality cao có thể được lưu dưới dạng Structured Metadata.

### 6.1. Index labels

Một số Resource attributes mặc định được Loki chuyển thành index labels, ví dụ:

- service.name
- service.namespace
- deployment.environment.name
- cloud.region
- k8s.cluster.name
- k8s.namespace.name
- container.name

Tên attribute có dấu chấm được đổi thành dấu gạch dưới trong Loki. Ví dụ:

| OpenTelemetry Resource attribute | Loki label |
|---|---|
| service.name | service_name |
| service.namespace | service_namespace |
| deployment.environment.name | deployment_environment_name |
| k8s.namespace.name | k8s_namespace_name |
| cloud.region | cloud_region |

Khi viết LogQL, dùng tên đã chuẩn hóa. Loki không dùng dấu chấm trong tên label.

### 6.2. Structured Metadata

Những Resource attributes không được chọn làm index labels, Scope attributes và phần lớn LogRecord attributes được lưu dưới dạng Structured Metadata. Ví dụ:

- trace_id
- span_id
- severity_text
- severity_number
- thread_name
- exception_type
- request_id
- process_id

Structured Metadata cho phép lọc các trường này mà không tạo log stream mới cho mỗi giá trị. Trace ID, Pod name hoặc instance ID thường có cardinality cao; không nên đưa chúng thành index labels.

Loki có giới hạn về số index labels và số lượng/kích thước Structured Metadata trên mỗi log entry. Tài liệu hiện hành nêu giới hạn mặc định 15 index labels, tối đa 128 structured metadata entries và tổng dung lượng metadata 64 KB cho mỗi log line. Kiểm tra limits của Loki version/tenant trước khi triển khai.

### 6.3. Log line và timestamp

Loki dùng LogRecord.Body làm nội dung log line. Body không phải string sẽ được chuyển sang dạng string theo quy tắc của Collector. Timestamp lấy từ LogRecord.TimeUnixNano hoặc ObservedTimestamp tùy trường nào được đặt; nếu cả hai không có, Loki dùng thời điểm ingestion.

Điều này có nghĩa:

- Nên phát Timestamp phản ánh thời điểm sự kiện xảy ra.
- ObservedTimestamp giúp phân biệt lúc hệ thống thu thập quan sát log.
- Log đến trễ có thể được sắp xếp theo event time.
- Không đưa toàn bộ JSON object lớn vào body nếu các trường cần truy vấn nên được biểu diễn thành attributes.

### 6.4. Điều chỉnh mapping

Loki hỗ trợ cấu hình OTLP attributes theo tenant để chọn Resource attributes nào là index labels, Structured Metadata hoặc bị drop. Ví dụ:

```yaml
limits_config:
  otlp_config:
    resource_attributes:
      ignore_defaults: true
      attributes_config:
        - action: index_label
          attributes:
            - service.name
            - service.namespace
            - deployment.environment.name
```

Ví dụ này minh họa việc chỉ định tập Resource attributes được index khi bỏ danh sách mặc định. Các Resource attributes còn lại được lưu theo quy tắc Structured Metadata mặc định. Kiểm tra schema cấu hình Loki và tenant override trước khi áp dụng; cấu hình toàn cục và cấu hình theo tenant có thể khác nhau.

## 7. Thiết kế label strategy và cardinality

Loki index các log streams dựa trên tập labels. Cardinality cao tạo nhiều streams, làm index và chunk storage phình lớn, giảm hiệu năng truy vấn và tăng chi phí.

Nên dùng labels có tập giá trị nhỏ, ổn định:

- service_name
- service_namespace
- deployment_environment_name
- cluster hoặc namespace có số lượng giới hạn
- cloud_region

Nên để Structured Metadata hoặc LogRecord attributes:

- trace_id và span_id
- user_id, order_id, request_id
- session_id
- k8s_pod_name và service_instance_id nếu giá trị thay đổi thường xuyên
- exception stack trace và các thông tin chi tiết theo request

Không dùng log level, message text hoặc timestamp làm label. Không tạo label cho mỗi URL đầy đủ nếu URL chứa ID động. Hãy dùng route template ổn định hoặc attributes có cấu trúc.

## 8. Truy vấn logs bằng LogQL

### 8.1. Tìm logs theo service và môi trường

Ví dụ tìm lỗi của orders-api trong production:

```logql
{service_name="orders-api", deployment_environment_name="production"} |= "payment failed"
```

Selector trong dấu ngoặc nhọn chỉ dùng các index labels có cardinality phù hợp. Bộ lọc |= tìm chuỗi trong log line.

### 8.2. Lọc theo severity

Severity text thường được lưu dưới dạng Structured Metadata:

```logql
{service_name="orders-api"} | severity_text="ERROR"
```

### 8.3. Tìm log theo Trace ID

Với native OTLP ingestion, TraceId được chuyển thành Structured Metadata trace_id. Truy vấn:

```logql
{service_name="orders-api"} | trace_id="0123456789abcdef0123456789abcdef"
```

Trace ID được đặt ở pipeline filter sau dấu |, không đưa vào stream selector. Nhờ vậy, mỗi trace không tạo một log stream riêng.

### 8.4. Thống kê số log lỗi theo thời gian

```logql
sum by (service_name) (
  count_over_time(
    {deployment_environment_name="production"} | severity_text="ERROR" [5m]
  )
)
```

Đảm bảo labels và Structured Metadata thực tế khớp với mapping của tenant. Nếu field không tồn tại hoặc đã bị drop, query sẽ không trả kết quả như mong đợi.

## 9. Liên kết logs với traces trong Grafana

Nếu logs có trace_id và span_id, Grafana có thể liên kết Loki với Tempo hoặc một trace datasource khác.

Hai hướng điều hướng cần được cấu hình:

- **Trace to logs:** từ span trong Tempo mở query Loki theo service name, thời gian và trace_id.
- **Logs to trace:** từ log entry trích xuất trace_id và tạo derived field link đến trace datasource.

Với Loki native OTLP, TraceId được lưu dưới Structured Metadata trace_id. Dùng service_name làm selector và trace_id làm pipeline filter. Không biến trace_id thành index label.

Khi cấu hình Grafana:

1. Thêm Loki datasource và kiểm tra LogQL query hoạt động.
2. Thêm Tempo hoặc trace datasource.
3. Trong Tempo datasource, cấu hình trace-to-logs target là Loki và ánh xạ service.name sang service_name.
4. Bật filter by trace ID nếu log records có TraceId.
5. Trong Loki datasource, thêm derived field nhận trace_id và liên kết đến Tempo datasource.
6. Kiểm tra cả hai chiều bằng một trace ID đã biết.

Trace-to-logs link chỉ hoạt động nếu span có các tag được ánh xạ và log có cùng Trace ID. Nếu log được ghi ngoài active span hoặc mất context qua async boundary, link có thể không tìm thấy log.

## 10. Gửi Logs đến nền tảng khác qua OTLP

Nhiều nền tảng observability cung cấp OTLP Logs endpoint. Kiến trúc vẫn tương tự:

```mermaid
flowchart LR
    A[Java / Spring Boot] --> B[OTel Logs SDK]
    B --> C[OTLP]
    C --> D[Collector]
    D --> E[Loki]
    D --> F[Grafana Cloud Logs]
    D --> G[Vendor OTLP endpoint]
    D --> H[Self-hosted log platform]
```

Trước khi chọn exporter, xác minh:

- Backend có nhận Logs signal hay chỉ traces/metrics.
- Hỗ trợ OTLP/gRPC, OTLP/HTTP hay cả hai.
- Endpoint path, ví dụ /v1/logs hoặc một base path riêng.
- Authentication headers, API token, Basic Auth hoặc OAuth.
- TLS CA, mTLS và certificate rotation.
- Tenant/project/org ID và giới hạn ingestion.
- LogRecord attributes được giữ, đổi tên, loại bỏ hay chuyển thành labels như thế nào.
- Có hỗ trợ TraceId/SpanId và trace-to-logs correlation hay không.

Với backend hỗ trợ chuẩn OTLP/HTTP thông thường, Collector otlphttp exporter có thể được cấu hình với base endpoint của dịch vụ. Với Loki, base endpoint là /otlp theo hướng dẫn riêng; không giả định mọi backend dùng cùng path.

Nếu backend yêu cầu gRPC, dùng OTLP gRPC exporter và cấu hình endpoint/port tương ứng. Không đổi protocol chỉ bằng cách đổi port; client và receiver phải thống nhất transport.

### 10.1. Định tuyến cùng một Logs pipeline đến nhiều backend

Collector có thể fan-out Logs đến nhiều exporter:

```yaml
exporters:
  otlphttp/loki:
    endpoint: http://loki:3100/otlp
  otlphttp/archive:
    endpoint: https://logs-archive.example.internal

service:
  pipelines:
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlphttp/loki, otlphttp/archive]
```

Đây là ví dụ minh họa; exporter thứ hai cần endpoint và authentication đúng theo nền tảng archive thực tế. Fan-out làm tăng network traffic và dung lượng lưu trữ. Kiểm tra queue/retry/failure riêng của từng exporter vì một backend có thể nhận dữ liệu trong khi backend khác đang lỗi.

## 11. Bảo mật và quản trị dữ liệu logs

Logs thường chứa dữ liệu nhạy cảm hơn metrics. Trước khi export:

- Không ghi password, access token, cookie, authorization header hoặc private key.
- Tránh ghi toàn bộ request/response body nếu có PII hoặc dữ liệu thanh toán.
- Redact query parameters nhạy cảm và SQL bind values.
- Chỉ giữ các attributes cần cho điều tra.
- Giới hạn quyền query/export theo service, environment và tenant.
- Dùng TLS khi gửi qua network không tin cậy.
- Bảo vệ Collector credentials và tenant headers.
- Cấu hình retention và deletion tại Loki/backend đích.

Không đưa trace_id, user_id hoặc request_id thành index labels chỉ để truy vấn dễ hơn. Các giá trị này phù hợp hơn với Structured Metadata hoặc log attributes.

## 12. Kiểm thử ingestion end-to-end

Thực hiện kiểm tra theo từng chặng:

1. Gửi một request test vào Spring Boot có active span.
2. Ghi một log event ở bên trong request handler.
3. Xác nhận console/file vẫn nhận log nếu đó là đích vận hành mong muốn.
4. Kiểm tra Java Agent/Logback appender có tạo LogRecord và có TraceId/SpanId.
5. Kiểm tra Collector nhận Logs và không drop do processor/filter.
6. Kiểm tra exporter gửi request đến Loki hoặc backend đích.
7. Truy vấn theo service_name và nội dung log.
8. Truy vấn theo trace_id để xác nhận correlation.
9. Kiểm tra timestamp, severity, Resource attributes và Structured Metadata.
10. Gửi một batch lớn hơn để quan sát retry, queue và ingestion limits.

Nếu dùng Collector filelog receiver, thêm test multiline stack trace, file rotation và quyền đọc file. Nếu dùng direct appender, kiểm tra shutdown hook để SDK flush batch trước khi JVM dừng.

## 13. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Loki trả HTTP 404 | Endpoint path bị nối hai lần hoặc dùng nhầm query port | Đặt Collector endpoint gốc là /otlp; kiểm tra request thực tế |
| Loki trả HTTP 400 malformed | Structured Metadata chưa được bật hoặc schema không hỗ trợ | Kiểm tra allow_structured_metadata, TSDB và schema v13+ |
| Loki trả HTTP 401/403 | Basic Auth, token hoặc tenant không hợp lệ | Kiểm tra auth extension, credential và gateway policy |
| Loki trả HTTP 429 | Tenant vượt ingestion/rate limit | Kiểm tra quota, batch rate và retry policy |
| Loki trả HTTP 413 | OTLP request hoặc log entry quá lớn | Giảm batch size/body/stack trace; kiểm tra giới hạn request |
| Một số log bị loại bỏ | Structured Metadata quá lớn hoặc quá nhiều entries | Kiểm tra exception.stacktrace, metadata size và entry count |
| Log có trong console nhưng không có trong Loki | Chưa bật Logs exporter, appender chưa cài hoặc pipeline logs chưa khai báo | Kiểm tra Java Agent, SDK, receiver và service.pipelines.logs |
| Log xuất hiện hai lần | Java Agent và standalone appender cùng bridge một Logback event | Chọn một cơ chế export, kiểm tra agent instrumentation toggle |
| Log có nhưng TraceId rỗng | Không có active span hoặc context propagation bị mất | Kiểm tra request instrumentation, async executor và Reactor context |
| Log tìm thấy nhưng trace link không hoạt động | Trace không được gửi/lưu hoặc Grafana datasource mapping sai | Kiểm tra trace_id, Tempo datasource và derived field |
| Query theo service không có dữ liệu | service.name chưa được đặt hoặc tên label đã chuẩn hóa khác | Kiểm tra Resource và label service_name |
| Query theo attribute không có kết quả | Field bị drop hoặc đang ở Structured Metadata thay vì label | Kiểm tra mapping OTLP và dùng pipeline filter |
| Cardinality tăng mạnh | Pod ID, instance ID, user ID hoặc trace ID được index | Chuyển field động sang Structured Metadata |
| Log timestamp lệch | Timestamp/ObservedTimestamp không đúng hoặc timezone parse sai | Kiểm tra LogRecord timestamps và parser |
| Exporter queue tăng liên tục | Loki/backend chậm, network lỗi hoặc retry không thoát | Kiểm tra exporter failures, queue capacity và backend health |

## 14. Migration từ Loki exporter cũ sang native OTLP

Các pipeline cũ có thể dùng Loki exporter để chuyển LogRecord thành JSON/logfmt rồi gửi qua Loki push API. Native OTLP ingestion của Loki 3.x giữ LogRecord.Body làm log line và lưu các attributes còn lại dưới dạng labels hoặc Structured Metadata.

Khi chuyển sang native OTLP:

1. Xác nhận Loki version và schema hỗ trợ Structured Metadata.
2. Bật native OTLP endpoint và kiểm tra allow_structured_metadata.
3. Thay Loki-specific exporter bằng Collector otlphttp exporter trỏ đến /otlp.
4. Kiểm tra Resource attributes nào trở thành index labels.
5. Chuyển truy vấn cũ từ JSON parsing sang Structured Metadata filters khi phù hợp.
6. Kiểm tra TraceId, SpanId, SeverityText và timestamp mapping.
7. Cập nhật Grafana dashboards, alerts và trace-to-logs correlations.
8. So sánh ingestion volume và query performance trước khi ngừng pipeline cũ.

Hai format có cách lưu và query khác nhau. Ví dụ, query cũ có thể cần parser json để lấy trace ID; native OTLP dùng structured metadata trace_id trực tiếp. Không chuyển đổi backend mà không rà soát LogQL dashboards và alert rules.

## 15. Checklist triển khai

- [ ] Xác định log source: Java Agent, Logback appender, stdout hay file.
- [ ] Phân biệt MDC correlation với OpenTelemetry Logs export.
- [ ] Chọn một cơ chế export để tránh duplicate LogRecords.
- [ ] Đặt service.name, service.version và deployment.environment.name.
- [ ] Kiểm tra LogRecord có Timestamp, Severity, Body và attributes phù hợp.
- [ ] Xác nhận TraceId/SpanId được gắn khi log phát sinh trong active span.
- [ ] Cấu hình OTLP Logs exporter và Collector logs pipeline.
- [ ] Với Loki, dùng otlphttp exporter và endpoint gốc /otlp.
- [ ] Bật Structured Metadata và xác nhận TSDB/schema v13+.
- [ ] Giữ labels ít và có cardinality thấp.
- [ ] Đưa trace_id, span_id và các giá trị động vào Structured Metadata.
- [ ] Cấu hình TLS, authentication, tenant isolation và secret management.
- [ ] Kiểm tra LogQL theo service_name, severity_text và trace_id.
- [ ] Kiểm thử ingestion, retry, queue, limits và shutdown flush.
- [ ] Cập nhật dashboards, alerts và trace-to-logs links sau migration.

## Kết luận

OpenTelemetry Logs cho phép ứng dụng Java/Spring Boot giữ nguyên logging framework hiện có nhưng chuẩn hóa LogRecord và gửi logs qua OTLP. Java Agent hoặc Logback appender có thể bridge log events; MDC chỉ bổ sung Trace ID/Span ID vào dòng log và không tự thay thế export. Loki nhận native OTLP Logs qua HTTP, trong đó Collector dùng otlphttp exporter với endpoint gốc /otlp. Loki ánh xạ một số Resource attributes thành index labels, còn phần lớn Scope/LogRecord attributes được lưu dưới Structured Metadata. Hãy giữ labels có cardinality thấp, dùng trace_id/span_id làm metadata, cấu hình đúng schema và bảo mật, rồi kiểm tra cả đường ingestion lẫn truy vấn LogQL. Các backend khác có thể dùng cùng OpenTelemetry Logs data model, nhưng endpoint, protocol, authentication và mapping cần được xác minh theo tài liệu của từng nền tảng.

## Tài liệu tham khảo

- [OpenTelemetry — Logs data model and correlation](https://opentelemetry.io/docs/specs/otel/logs/)
- [OpenTelemetry — Java instrumentation ecosystem](https://opentelemetry.io/docs/languages/java/instrumentation/)
- [OpenTelemetry Java — Logback appender](https://github.com/open-telemetry/opentelemetry-java-instrumentation/tree/main/instrumentation/logback/logback-appender-1.0/library)
- [OpenTelemetry Java — Logback MDC instrumentation](https://github.com/open-telemetry/opentelemetry-java-instrumentation/tree/main/instrumentation/logback/logback-mdc-1.0/library)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)
- [Grafana Loki — Ingesting logs using OpenTelemetry Collector](https://grafana.com/docs/loki/latest/send-data/otel/)
- [Grafana Loki — Understand labels](https://grafana.com/docs/loki/latest/get-started/labels/)
- [Grafana Loki — Structured Metadata](https://grafana.com/docs/loki/latest/get-started/labels/structured-metadata/)
- [Grafana Loki — Native OTLP versus Loki exporter](https://grafana.com/docs/loki/latest/send-data/otel/native_otlp_vs_loki_exporter/)
- [Grafana — Configure trace to logs correlation](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/configure-trace-to-logs/)
