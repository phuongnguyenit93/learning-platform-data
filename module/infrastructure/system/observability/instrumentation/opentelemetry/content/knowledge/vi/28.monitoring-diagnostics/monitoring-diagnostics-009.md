# Span trùng hoặc số đo trùng do nhiều lớp tích hợp

Trong ứng dụng Java/Spring Boot, telemetry có thể được tạo bởi nhiều lớp: OpenTelemetry Java agent, Spring Boot starter, SDK được cấu hình thủ công, Micrometer, instrumentation của thư viện và mã nghiệp vụ tự tạo span/metric. Mỗi lớp đều có thể hoạt động đúng khi đứng riêng, nhưng nếu hai lớp cùng đo một thao tác hoặc cùng gửi một bộ số đo đến một backend, kết quả có thể xuất hiện span hoặc metric trùng lặp.

Không phải mọi span có tên gần giống nhau đều là duplicate. Một request HTTP hợp lệ thường có server span ở service nhận, client span ở service gọi đi, rồi các span JDBC hoặc messaging ở phía dưới. Chúng mô tả các thao tác khác nhau trong cùng trace. Cần xác định duplicate bằng ID, quan hệ cha/con, instrumentation scope, resource, timestamp và đường export trước khi tắt instrumentation.

## 1. Phân biệt span lặp thật sự với span lồng nhau hợp lệ

Một distributed trace có thể chứa nhiều span cho cùng một request vì mỗi span đại diện cho một thao tác hoặc một ranh giới quan sát. Ví dụ:

```mermaid
flowchart TD
    A[checkout-api: server span] --> B[checkout-api: HTTP client span]
    B --> C[payment-api: server span]
    C --> D[payment-api: JDBC client span]
    D --> E[database operation]
```

Đây là cấu trúc bình thường: server span, client span và database span có Span ID khác nhau, parent relationship phù hợp và thời gian bao phủ nhau. Nếu xóa một trong các span chỉ vì tên operation tương tự, trace có thể mất thông tin về latency ở một ranh giới quan trọng.

Các trường hợp cần phân biệt:

| Dấu hiệu | Cách hiểu có thể có | Cách xác minh |
|---|---|---|
| Cùng Trace ID, Span ID và cùng nội dung span xuất hiện hai lần | Cùng span đã được export/ingest nhiều lần, retry hoặc replay | Kiểm tra exporter, Collector fan-out, broker replay và backend ingestion |
| Cùng Trace ID, Span ID khác nhau, cùng tên/parent và thời gian gần như trùng nhau | Hai instrumentation cùng đo một operation hoặc code tạo span lặp | So sánh instrumentation scope, span kind, attributes và call path |
| Cùng Trace ID, span có parent-child rõ ràng | Có thể là các lớp quan sát khác nhau trong cùng request | Kiểm tra span kind và ranh giới client/server/database |
| Hai Trace ID khác nhau cho một request nghiệp vụ | Context propagation bị đứt, có hai SDK/agent hoặc hai trace độc lập | Kiểm tra `traceparent`, thread/executor context và các provider |
| Cùng metric name nhưng khác resource/labels | Có thể là hai instance hoặc hai cách scrape/đo khác nhau | So sánh `service.instance.id`, target, job, scope và labels |
| Cùng metric name, cùng resource/labels, cùng timestamp và value bị lặp | Có thể có hai đường export hoặc scrape trùng | Truy ngược target, receiver, exporter và scrape configuration |

Định danh span là cặp Trace ID và Span ID. Hai bản ghi có cùng cặp ID thường là cùng một span được gửi lại hoặc được nhân bản trên đường ingest. Hai span có Span ID khác nhau không phải cùng một span theo định danh, dù có thể là instrumentation overlap tạo ra hai span mô tả gần như cùng operation.

## 2. Các lớp instrumentation trong Java/Spring Boot

Một ứng dụng có thể kết hợp nhiều cơ chế tạo telemetry:

| Lớp | Vai trò thường gặp | Nguy cơ overlap |
|---|---|---|
| OpenTelemetry Java agent | Tự động instrument servlet, Spring MVC, HTTP client, JDBC, messaging và runtime tùy thư viện/version | Starter hoặc agent khác cũng instrument cùng framework/library |
| OpenTelemetry Spring Boot starter | Tích hợp SDK/autoconfiguration và instrumentation theo các module được bật | Cấu hình cùng Java agent hoặc bridge khác cho cùng operation |
| OpenTelemetry SDK cấu hình thủ công | Tạo provider, exporter, processors và instrument API | Tạo thêm provider hoặc export cùng dữ liệu với SDK tự cấu hình |
| OpenTelemetry API thủ công | Tạo span/metric cho nghiệp vụ riêng | Code tạo span bao quanh operation vốn đã được auto-instrument |
| Micrometer Observation/Tracing | Ghi nhận observations, metrics và tracing trong Spring ecosystem | Micrometer bridge và OTel instrumentation cùng ghi nhận một observation |
| Micrometer Prometheus registry | Xuất metrics qua endpoint Prometheus | Cùng metric cũng được gửi qua OTLP đến cùng backend |
| Agent/APM của vendor | Tự động đo framework và runtime | Có thể cùng instrument HTTP/JDBC với OpenTelemetry agent/starter |

Điều quan trọng là kiểm kê instrumentation theo từng thư viện và operation. Không nhất thiết phải chọn một công cụ duy nhất cho toàn ứng dụng; có thể dùng Java agent cho HTTP/JDBC, API thủ công cho business operation và Micrometer cho metric nghiệp vụ. Nhưng cần có chủ sở hữu rõ cho từng ranh giới để không đo cùng operation hai lần.

## 3. Java agent và Spring Boot starter cùng instrument một thư viện

Java agent thường được gắn khi JVM khởi động bằng `-javaagent`. Agent có thể tự tạo server/client spans và inject/extract context. Spring Boot starter hoặc các module instrumentation khác cũng có thể tạo telemetry ở một số ranh giới tương tự.

Ví dụ cấu hình khởi động agent:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=checkout-api \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -jar app.jar
```

Nếu ứng dụng đồng thời thêm starter hoặc agent khác có instrumentation cho cùng Spring MVC/servlet/HTTP client, trace có thể có hai span tương tự hoặc có hai đường metric. Điều này phụ thuộc chính xác vào module, version và cách các integration đăng ký instrumentation; không phải cứ có starter là chắc chắn tạo duplicate.

Hướng xử lý:

1. Xác định ai đang tạo server span cho servlet/Spring MVC.
2. Xác định ai đang tạo client span cho HTTP client cụ thể (RestTemplate, WebClient, Apache HttpClient, OkHttp...).
3. Chọn một lớp tự động instrument cho mỗi thư viện/ranh giới.
4. Tắt instrumentation overlap ở lớp còn lại bằng property tương ứng với phiên bản.
5. Giữ instrumentation cho các thư viện khác nếu chúng không overlap.

Java agent hỗ trợ cấu hình bật/tắt từng instrumentation theo tên module. Ví dụ dạng cấu hình thường dùng:

```bash
OTEL_INSTRUMENTATION_SPRING_WEBMVC_ENABLED=false
OTEL_INSTRUMENTATION_JDBC_ENABLED=false
```

Các tên instrumentation chính xác và property được hỗ trợ phụ thuộc Java agent version; tra danh sách instrumentation của đúng release trước khi áp dụng. Không tắt tất cả instrumentation mặc định chỉ để xử lý một duplicate ở một thư viện.

## 4. Tạo span thủ công quanh operation đã được auto-instrument

Một nguyên nhân phổ biến khác là code thêm span thủ công quanh một lời gọi đã có auto-instrumentation. Ví dụ HTTP client đã tạo client span, nhưng service lại tạo thêm span tên `http.call` bao quanh chính lời gọi đó. Span thủ công có thể hữu ích nếu nó biểu diễn business operation riêng; nếu chỉ lặp lại cùng ranh giới HTTP, trace trở nên dư thừa.

Ví dụ tạo span cho business operation:

```java
Span span = tracer.spanBuilder("checkout.calculate-total")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

try (Scope scope = span.makeCurrent()) {
    calculateOrderTotal(orderId);
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
```

Span `checkout.calculate-total` có ý nghĩa nghiệp vụ riêng. Nếu `calculateOrderTotal` gọi JDBC, auto-instrumentation có thể tạo thêm client/database spans bên dưới; đó là quan hệ hợp lệ. Tránh tạo thêm một span thủ công tên `jdbc.query` quanh đúng lời gọi JDBC đã được instrument nếu span đó không cung cấp thêm semantics.

## 5. Nhiều SDK provider hoặc nhiều global registration

Một ứng dụng nên có một cấu hình OpenTelemetry SDK/provider rõ ràng cho từng runtime và signal pipeline. Nếu vừa dùng SDK autoconfigure của agent/starter vừa tự tạo một `OpenTelemetrySdk` khác, code có thể phát telemetry qua provider khác nhau. Hệ quả có thể là:

- Spans thủ công không nằm trong trace được tạo bởi HTTP auto-instrumentation.
- Cùng business event được ghi qua hai MeterProvider/exporter.
- Hai exporter gửi dữ liệu cùng loại đến một backend.
- Shutdown chỉ đóng một provider, provider còn lại giữ thread hoặc mất dữ liệu khi JVM dừng.

Không gọi `GlobalOpenTelemetry.set(...)` nhiều lần để thay provider trong runtime. Nếu dùng agent, ưu tiên lấy API/global instance mà agent cung cấp. Nếu tự cấu hình SDK, quản lý lifecycle và đăng ký global provider theo một nơi duy nhất. Nếu dùng starter, theo cách starter quản lý SDK và không tự dựng thêm provider trừ khi có kiến trúc rõ ràng.

## 6. Micrometer và OpenTelemetry cùng xuất một metric

Spring Boot thường dùng Micrometer cho application metrics. Một metric như request duration có thể được ghi nhận qua Micrometer Observation/Timer và cũng được tạo bởi OTel instrumentation. Nếu cả hai đường xuất cùng tên/semantics đến cùng backend, dashboard có thể hiển thị số đo trùng hoặc bị cộng hai lần.

Các tình huống thường gặp:

- Micrometer Observation ghi HTTP server duration, trong khi OTel Java agent cũng ghi HTTP server duration.
- Ứng dụng publish Micrometer metrics qua `/actuator/prometheus`, đồng thời gửi OTel metrics qua OTLP.
- Collector scrape endpoint Prometheus của ứng dụng trong khi ứng dụng đã gửi cùng instrument qua OTLP.
- Hai registry/reader được đăng ký và export cùng một measurement.

Không phải mọi metric cùng tên đều là duplicate. Một metric có thể khác đơn vị, histogram temporality, aggregation hoặc attribute dimensions. Hãy so sánh semantic meaning và series identity trước khi gộp hoặc xóa.

## 7. Prometheus scrape và OTLP export cùng thu thập một metric

Ví dụ một ứng dụng Spring Boot xuất Micrometer metrics ở `/actuator/prometheus`. Cùng lúc, ứng dụng hoặc instrumentation gửi metric tương đương qua OTLP đến Collector. Nếu Collector scrape endpoint đó rồi cũng nhận OTLP từ ứng dụng, hai bản đo có thể đến cùng backend.

```mermaid
flowchart TD
    A[Spring Boot Micrometer meter] --> B[/actuator/prometheus]
    B --> C[Prometheus scrape / Collector Prometheus receiver]
    A --> D[OTel MeterProvider / OTLP]
    D --> E[Collector OTLP receiver]
    C --> F[Same metrics backend]
    E --> F
```

Chọn một đường làm nguồn chuẩn cho từng metric family:

- Nếu metric được thu qua Prometheus scrape, không gửi cùng instrument qua OTLP đến cùng backend trừ khi có mục đích và labels phân biệt rõ.
- Nếu metric được gửi qua OTLP, loại target/metric tương ứng khỏi scrape job hoặc bỏ Prometheus receiver cho endpoint đó.
- Nếu cần hai hệ thống nhận cùng dữ liệu, gửi đến hai đích có chủ đích và tránh ingest hai bản vào cùng namespace/tenant backend.

Ví dụ Collector nhận OTLP metrics:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  batch:

exporters:
  otlp/metrics-backend:
    endpoint: metrics-backend:4317

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/metrics-backend]
```

Đây là đường OTLP đơn giản. Nếu cấu hình thêm `prometheus` receiver scrape cùng endpoint và cùng metric family, hãy kiểm tra xem hai đường có cùng ghi vào backend hay không.

## 8. Phân biệt duplicate metric với các series hợp lệ

Metric series được xác định bởi metric name cùng tập attributes/labels và resource identity theo data model/backend. Hai series có cùng tên nhưng khác `service.instance.id`, `http.route`, `deployment.environment.name` hoặc `job` có thể là hai nguồn khác nhau, không phải duplicate.

Với histogram, các series `_bucket`, `_sum` và `_count` là thành phần bình thường của một histogram Prometheus exposition; không coi chúng là ba bản metric trùng. Với OTLP, histogram có thể được biểu diễn bằng một data point có buckets/count/sum. Backend có thể chuyển đổi hoặc expand thành các series khác nhau.

Khi kiểm tra duplicate, đối chiếu:

- Metric name và unit.
- Instrumentation scope name/version.
- Resource attributes: `service.name`, `service.instance.id`, `deployment.environment.name`.
- Data point attributes/Prometheus labels.
- Timestamp, start timestamp và temporality (cumulative/delta).
- Aggregation type: counter, gauge, histogram, exponential histogram.
- Target/job/endpoint và scrape interval.
- Đường ingest: Prometheus scrape, OTLP, remote write, broker replay hoặc Collector fan-out.

Hai điểm có cùng name/labels nhưng timestamp khác nhau có thể là hai lần đo liên tiếp. Hai counter có giá trị tăng theo thời gian không phải duplicate chỉ vì dashboard hiển thị hai dòng; cần kiểm tra identity và source labels.

## 9. Collector fan-out có thể gửi cùng telemetry đến một backend hai lần

Một receiver có thể được nối vào nhiều pipeline. Nếu hai pipeline cùng nhận một signal và cùng export đến một backend/tenant, backend có thể nhận hai bản của mỗi record. Fan-out có chủ đích khi gửi đến hai backend khác nhau; nó trở thành duplicate khi hai nhánh cùng ghi vào một đích mà không có lý do.

Ví dụ cấu hình có nguy cơ:

```yaml
receivers:
  otlp:
    protocols:
      grpc:

processors:
  batch/one:
  batch/two:

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317

service:
  pipelines:
    traces/primary:
      receivers: [otlp]
      processors: [batch/one]
      exporters: [otlp/backend]
    traces/secondary:
      receivers: [otlp]
      processors: [batch/two]
      exporters: [otlp/backend]
```

Hai pipeline traces tham chiếu cùng receiver và cùng exporter instance. Nếu mục đích là gửi bản sao đến cùng backend, đây sẽ tạo ingest trùng. Nếu mục đích là tách dữ liệu, cần routing/filter theo điều kiện thay vì chỉ đặt tên pipeline khác nhau.

Kiểm tra toàn bộ Collector topology, gồm gateway/agent tiers, connectors, broker consumers và backend tenants. Một Collector đơn lẻ có thể không thể hiện được duplicate nếu một bản được gửi từ Collector khác.

## 10. Retry và replay có thể tạo duplicate dù instrumentation chỉ chạy một lần

Duplicate không nhất thiết bắt nguồn từ Java instrumentation. Khi exporter gửi batch, backend có thể lưu thành công nhưng response acknowledgement bị mất. Exporter không biết batch đã commit nên retry. Với message broker, consumer có thể xử lý lại message sau rebalance hoặc crash trước khi commit offset. Đây là hành vi at-least-once thường gặp.

Các tình huống:

- Collector exporter retry sau timeout/ambiguous acknowledgement.
- Kafka consumer đọc lại message sau restart hoặc offset commit thất bại.
- Persistent queue phục hồi batch chưa được đánh dấu hoàn tất.
- Backend ingest cùng payload từ hai Collector replica hoặc hai pipeline.
- Một batch được replay thủ công để khôi phục dữ liệu.

Nếu duplicate có cùng Trace ID và Span ID, ưu tiên điều tra export/ingest/replay. Nếu cùng Trace ID nhưng Span ID khác nhau, ưu tiên kiểm tra instrumentation overlap hoặc logic tạo span nhiều lần. Với metrics, kiểm tra retry/replay cùng scrape path và backend dedup semantics.

## 11. Kiểm tra instrumentation scope và Resource attributes

Span và metric records thường mang instrumentation scope (tên thư viện/module instrumentation và có thể có version). Dữ liệu từ hai scope khác nhau giúp xác định nguồn tạo telemetry.

Khi có hai span tương tự, so sánh:

| Trường | Câu hỏi chẩn đoán |
|---|---|
| Trace ID / Span ID | Cùng span bị gửi hai lần hay hai span khác nhau? |
| Parent Span ID | Hai span cùng parent hay một span là con của span kia? |
| Span kind | Server/client/internal có phản ánh hai ranh giới khác nhau không? |
| Name | Cùng operation hay hai operation có tên gần giống? |
| Instrumentation scope | Java agent, starter, Micrometer bridge hay code thủ công tạo span? |
| Resource | Có hai service instance/process hoặc hai service.name cùng export không? |
| Start/end time | Hai span có thực sự trùng toàn bộ khoảng thời gian không? |
| Attributes | HTTP route, client address, db.system và library metadata có khác không? |

Không dựa riêng vào `service.name`. Nhiều lớp instrumentation có thể cùng dùng một Resource; ngược lại, cùng một ứng dụng có thể vô tình dùng hai `service.name` khiến duplicate trông như hai service khác nhau.

## 12. Quy trình điều tra span trùng

Thực hiện theo thứ tự:

1. Chọn một request mẫu và lấy Trace ID từ trace backend hoặc log đã correlate.
2. Tìm các spans có cùng Trace ID và nhóm theo operation name, parent ID, kind và thời gian.
3. So sánh Span ID. Cùng Span ID gợi ý duplicate export/ingest; khác Span ID gợi ý hai lần tạo span.
4. Kiểm tra instrumentation scope, scope version và các attributes mô tả library/framework.
5. Đối chiếu Java startup arguments, `-javaagent`, dependencies/starter và vendor agents.
6. Kiểm tra code có tạo span thủ công quanh operation auto-instrument hay không.
7. Kiểm tra `traceparent` propagation qua executor, async callbacks, message consumer và HTTP client.
8. Kiểm tra Collector pipelines, exporters, broker replay và backend ingestion path.
9. Tắt đúng một instrumentation overlap trong môi trường test rồi so sánh trace trước/sau.
10. Xác nhận server/client/database spans hợp lệ vẫn còn và trace context không bị đứt.

Nếu hai Trace ID khác nhau cho cùng một request, kiểm tra xem có hai trace thực sự độc lập (ví dụ một background job mới) hay propagation bị mất. Không gộp Trace ID bằng business ID; hãy sửa context propagation.

## 13. Quy trình điều tra metric trùng

1. Chọn metric name và một label/resource set cụ thể trong backend.
2. Kiểm tra metric scope, unit, type, temporality và aggregation.
3. Tìm nguồn scrape/OTLP tương ứng: `/actuator/prometheus`, OTel MeterProvider, Prometheus server, Collector Prometheus receiver hoặc OTLP receiver.
4. Kiểm tra scrape jobs, target discovery và số Prometheus/Collector replicas đang scrape cùng endpoint.
5. Kiểm tra Micrometer registry, OTel metric exporter/reader và instrumentation modules có đo cùng semantics không.
6. Kiểm tra Collector pipelines có fan-out cùng metrics đến cùng backend không.
7. Kiểm tra broker consumer replay và retry behavior.
8. So sánh `service.instance.id`, `job`, `instance`, environment và target labels.
9. Tắt một đường ingest ở staging và so sánh số series/rate trước/sau.
10. Xác nhận không loại nhầm series từ replica hoặc environment khác.

Nếu hai đường ingest có label khác nhau, backend có thể không hiển thị là duplicate exact series mà vẫn làm dashboard cộng hai lần. Kiểm tra query aggregation và source labels, không chỉ nhìn bảng series.

## 14. Ma trận sở hữu instrumentation

Một bảng ownership ngăn hai lớp cùng đo một ranh giới. Ví dụ:

| Operation | Nguồn instrumentation được chọn | Lớp không dùng cho cùng operation |
|---|---|---|
| Servlet/Spring MVC server request | Java agent hoặc Spring integration đã chọn | Tắt integration overlap ở lớp còn lại |
| HTTP client call | Instrumentation của client library đang dùng | Không tạo thêm client span thủ công cùng ranh giới |
| JDBC call | Java agent JDBC instrumentation | Không thêm JDBC span thủ công lặp lại |
| Business operation `checkout.calculate-total` | Span API thủ công | Không cần auto instrumentation vì đây là logic domain |
| JVM/runtime metrics | Một nguồn OTel/Micrometer đã chọn | Tránh export cùng measurement từ hai registry |
| HTTP request metrics | Một pipeline Micrometer hoặc OTel có semantics rõ | Không scrape và OTLP-export cùng series vào cùng backend |

Ma trận cần được cập nhật khi thêm starter, agent, thư viện HTTP client hoặc thay đổi cách export metrics. Không nên tắt một module instrumentation rộng hơn phạm vi cần thiết nếu nó còn thu thập các operation khác.

## 15. Nguyên tắc remediation

Khi đã xác định nguồn duplicate, xử lý ở đúng tầng:

- **Hai instrumentation cùng tạo span:** giữ một instrumentation cho ranh giới đó; tắt module overlap hoặc bỏ span thủ công trùng.
- **Hai SDK/provider:** thống nhất lifecycle/provider; không đăng ký global nhiều lần; bỏ exporter trùng.
- **Micrometer và OTel cùng ghi metric:** chọn một nguồn chuẩn cho metric family hoặc phân biệt semantics/namespace rõ ràng.
- **Prometheus scrape và OTLP cùng ingest:** loại một đường scrape/export cho cùng target/series.
- **Collector fan-out cùng backend:** gộp pipeline hoặc định tuyến để mỗi record đến backend một lần.
- **Retry/replay:** xác định at-least-once behavior và kiểm tra dedup/idempotency của backend; không tắt retry chỉ để che duplicate nếu điều đó làm tăng data loss.
- **Propagation bị đứt:** sửa context propagation thay vì dùng business ID để ghép trace.

Sau khi thay đổi, kiểm tra cả ba signal. Tắt instrumentation có thể loại duplicate spans nhưng cũng loại metric hoặc context propagation do cùng module cung cấp.

## 16. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Coi server/client spans cùng request là duplicate | Mất ranh giới latency giữa service | Kiểm tra Span ID, kind và parent relationship |
| Bật Java agent và instrumentation trùng từ starter | Hai span cho cùng framework operation | Kiểm kê module và tắt đúng instrumentation overlap |
| Tạo span thủ công quanh mọi HTTP/JDBC call | Trace quá dày, operation lặp | Chỉ tạo span thủ công cho business operation riêng |
| Tạo hai SDK provider | Trace bị tách hoặc metric được export hai lần | Dùng một SDK/provider lifecycle rõ ràng |
| Scrape `/actuator/prometheus` và nhận cùng metric qua OTLP | Dashboard cộng hai nguồn đo | Chọn một ingest path cho metric family |
| Hai Collector pipelines cùng export một receiver đến cùng backend | Mỗi record được ingest nhiều lần | Kiểm tra fan-out và backend destination |
| Coi histogram bucket/sum/count là duplicate | Xóa nhầm dữ liệu histogram | Hiểu cách Prometheus biểu diễn histogram |
| Tắt toàn bộ agent instrumentation | Mất cả spans cần thiết và context propagation | Tắt từng module overlap sau khi xác minh |
| Tắt retry để hết duplicate | Mất telemetry khi lỗi mạng tạm thời | Xử lý acknowledgement/replay và dedup đúng tầng |
| Gộp traces theo order ID | Gộp các lần thực thi khác nhau | Giữ Trace ID riêng; dùng business ID làm attribute/log field |

## Checklist chẩn đoán

- [ ] Phân biệt span lồng nhau hợp lệ với duplicate thực sự.
- [ ] So sánh Trace ID, Span ID, parent ID, span kind và thời gian.
- [ ] Kiểm tra instrumentation scope và Resource attributes.
- [ ] Kiểm kê Java agent, Spring Boot starter, SDK thủ công, Micrometer và vendor agents.
- [ ] Chỉ định một nguồn instrumentation cho từng HTTP/JDBC/messaging boundary.
- [ ] Không tạo span thủ công trùng với auto-instrumentation.
- [ ] Kiểm tra số SDK/provider/global registration và exporter.
- [ ] Đối chiếu Micrometer/Prometheus scrape với OTLP metric export.
- [ ] Kiểm tra Collector receiver, pipeline fan-out, exporter và broker replay.
- [ ] So sánh metric name, unit, scope, resource, labels, timestamp và temporality.
- [ ] Tắt một đường overlap trong staging và xác nhận cả trace context lẫn metrics mong muốn vẫn còn.
- [ ] Giữ retry cần thiết và xử lý duplicate do at-least-once ở đúng tầng.

Span hoặc metric trùng có thể bắt nguồn từ instrumentation overlap trong JVM, nhiều SDK/provider, hai đường Micrometer/Prometheus và OTLP, Collector fan-out hoặc retry/replay. Dùng Trace ID/Span ID và parent relationship để phân biệt hai span được tạo với cùng một span bị gửi hai lần; dùng metric scope, Resource, labels, timestamp và ingest path để tìm nguồn số đo lặp. Khi đã xác định nguồn, chọn một lớp sở hữu cho từng operation/metric family và loại đúng đường overlap sẽ giảm dữ liệu trùng mà vẫn giữ được các span lồng nhau, metrics và context cần thiết cho chẩn đoán.
