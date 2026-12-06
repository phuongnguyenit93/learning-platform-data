# Khoanh vùng không có dữ liệu từ ứng dụng đến backend

Khi traces, metrics hoặc logs không xuất hiện trong backend, lỗi có thể nằm ở bất kỳ ranh giới nào: ứng dụng không tạo telemetry, SDK không export, mạng không chuyển được OTLP, Collector không nhận hoặc loại dữ liệu, exporter không gửi được, hoặc backend đã nhận nhưng truy vấn không tìm thấy. Cách điều tra hiệu quả là lần theo một tín hiệu kiểm thử từ ứng dụng đến từng điểm quan sát, xác định nơi dữ liệu biến mất rồi mới thay đổi cấu hình.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, ứng dụng Java/Spring Boot tạo traces, metrics và logs có ngữ cảnh thống nhất, gửi qua OTLP đến OpenTelemetry Collector rồi export đến backend. Bài này cung cấp runbook khoanh vùng end-to-end, bao gồm instrumentation và SDK, endpoint/protocol/TLS, Collector receivers/pipelines/processors/exporters, sampling, queue, backend tenant/retention/query và cách kiểm chứng riêng cho từng signal.

## 1. Xác định chính xác triệu chứng trước khi điều tra

“Không có dữ liệu” có thể chỉ một trong nhiều tình huống khác nhau:

- Không có bất kỳ signal nào từ ứng dụng.
- Chỉ traces mất, trong khi metrics và logs vẫn đến.
- Chỉ một service instance hoặc một phiên bản ứng dụng không có dữ liệu.
- Collector nhận dữ liệu nhưng backend không hiển thị.
- Dữ liệu xuất hiện trễ, không liên tục hoặc chỉ mất trong một khoảng thời gian.
- Trace có root span nhưng thiếu spans con.
- Metrics có series nhưng không có datapoints mới.
- Logs có trong file/stdout nhưng không có trong logs backend.

Trước khi sửa cấu hình, ghi lại:

1. Signal bị ảnh hưởng: traces, metrics, logs hay cả ba.
2. Service name, service version, environment và instance/pod liên quan.
3. Khoảng thời gian chính xác, bao gồm timezone.
4. Một request hoặc event có thể tái tạo.
5. Collector agent/gateway mà ứng dụng đang gửi đến.
6. Backend, tenant/project/datasource và truy vấn đang dùng.
7. Thời điểm gần nhất dữ liệu còn hoạt động và thay đổi gần nhất của app/Collector/backend.

Không bắt đầu bằng cách restart toàn bộ hệ thống. Restart có thể xóa queue trong RAM, batch buffers hoặc tail-sampling state, làm mất bằng chứng về vị trí lỗi.

## 2. Sơ đồ các ranh giới cần kiểm tra

```mermaid
flowchart TD
    A[Spring Boot request / event] --> B[Instrumentation creates telemetry]
    B --> C[Java SDK provider, sampler, reader]
    C --> D[OTLP exporter in application]
    D --> E[DNS, network, TLS, authentication]
    E --> F[Collector receiver]
    F --> G[Signal service pipeline]
    G --> H[Processors / sampling / filtering]
    H --> I[Exporter queue and retry]
    I --> J[Backend ingest endpoint]
    J --> K[Tenant, retention, indexing]
    K --> L[Dashboard / query]
```

Mỗi bước cần một bằng chứng quan sát được. Ví dụ, ứng dụng báo exporter success chưa chứng minh backend đã index dữ liệu; Collector health endpoint trả OK cũng chưa chứng minh receiver đang nhận hoặc exporter đang gửi thành công.

## 3. Dùng một marker kiểm thử có thể truy vết

Tạo một request hoặc operation synthetic, có thể nhận diện mà không chứa dữ liệu nhạy cảm. Ví dụ:

- Gọi endpoint kiểm thử `/diagnostics/otel-check`.
- Ghi một log có `diagnostic.marker=otel-check-2026-12-05-a`.
- Ghi một metric counter test với attribute ổn định `diagnostic.source=smoke-test`.
- Tạo một span có operation name `diagnostics.otel-check`.

Marker cần đủ độc nhất để tìm kiếm, nhưng không dùng trace ID/request ID làm metric label. Có thể dùng trace ID trong truy vấn trace và log correlation; metric chỉ cần một dimension có cardinality thấp.

Thực hiện request sau khi đã ghi lại thời gian UTC và service identity. Sau đó kiểm tra từng ranh giới theo cùng khoảng thời gian. Nếu dùng production, marker phải tuân thủ chính sách dữ liệu và không làm tăng cardinality đáng kể.

## 4. Kiểm tra ứng dụng có thực sự tạo telemetry

Trước khi kiểm tra mạng hoặc Collector, xác nhận instrumentation đã tạo dữ liệu.

### 4.1. Java agent và SDK có được nạp không?

Với OpenTelemetry Java agent, kiểm tra:

- JVM startup command có `-javaagent:/path/to/opentelemetry-javaagent.jar` không.
- File JAR tồn tại và process có quyền đọc không.
- Startup logs có thông báo agent initialization hoặc lỗi class loading không.
- Agent version có tương thích với Java runtime và framework version không.
- Instrumentation tương ứng có được bật và không bị exclude không.

Nếu dùng SDK hoặc Spring Boot starter, xác nhận dependency/configuration đã được nạp và đúng `OpenTelemetry`/`MeterProvider`/`TracerProvider` instance được inject vào code. Tạo một provider riêng nhưng không gắn exporter/reader có thể khiến custom instrumentation ghi dữ liệu vào provider không được export.

### 4.2. Kiểm tra cấu hình SDK

Các biến môi trường thường cần xem xét:

| Biến | Mục đích | Vấn đề thường gặp |
|---|---|---|
| `OTEL_SDK_DISABLED` | Tắt SDK nếu đặt true | SDK bị vô hiệu hóa ngoài ý muốn |
| `OTEL_SERVICE_NAME` | Service identity | Service name rỗng hoặc khác tên backend query |
| `OTEL_RESOURCE_ATTRIBUTES` | Resource metadata bổ sung | Sai cú pháp hoặc giá trị không như dự kiến |
| `OTEL_TRACES_EXPORTER` | Chọn trace exporter | Đặt `none` hoặc exporter không được hỗ trợ |
| `OTEL_METRICS_EXPORTER` | Chọn metrics exporter | Không có reader/exporter metrics |
| `OTEL_LOGS_EXPORTER` | Chọn logs exporter nếu SDK/agent hỗ trợ | Logging bridge/appender chưa được cấu hình |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | Endpoint OTLP chung | Sai host, port hoặc protocol |
| `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` | Endpoint riêng cho traces | Ghi đè endpoint chung bằng URL sai |
| `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` | Endpoint riêng cho metrics | Metrics gửi đến sai receiver/backend |
| `OTEL_EXPORTER_OTLP_LOGS_ENDPOINT` | Endpoint riêng cho logs | Logs gửi đến sai endpoint |
| `OTEL_EXPORTER_OTLP_PROTOCOL` | OTLP transport/protocol | Client và receiver không cùng protocol |

Tên property, giá trị mặc định và signal support phụ thuộc Java agent/SDK version. Kiểm tra cấu hình hiệu lực của process, không chỉ file `.env` hoặc manifest mà bạn nghĩ process đang dùng.

### 4.3. Xác nhận span được tạo và kết thúc

Một span chưa được kết thúc có thể chưa được export bởi batch processor. Với custom instrumentation, kiểm tra:

- `startSpan()` thực sự được gọi.
- Scope/current context được thiết lập đúng.
- `span.end()` luôn được gọi, kể cả khi có exception.
- Context được truyền qua executor, `CompletableFuture`, Reactor hoặc thread boundary.
- Không có instrumentation suppression hoặc exclusion làm bỏ qua operation.

Ví dụ:

```java
Span span = tracer.spanBuilder("diagnostics.otel-check").startSpan();
try (Scope scope = span.makeCurrent()) {
    performDiagnosticOperation();
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
```

Đây là ví dụ tối giản; đảm bảo exception được xử lý phù hợp với semantics của ứng dụng. Nếu span được tạo nhưng không kết thúc, exporter có thể không nhận được dữ liệu như mong đợi.

## 5. Kiểm tra sampling trước khi tìm trace

Sampling có thể loại trace ngay trong SDK hoặc tại Collector.

### 5.1. Head sampling trong Java SDK

Nếu SDK dùng sampler như `always_off` hoặc tỷ lệ sampling rất thấp, trace có thể không được export. Với `parentbased` sampler, quyết định từ parent context có thể ảnh hưởng đến spans con.

Kiểm tra:

- Sampler thực tế được cấu hình trong process.
- Sampling ratio và parent-based behavior.
- Parent context có sampled flag hay không.
- Có custom sampler hoặc instrumentation policy loại trace không.

Để kiểm tra đường export trong staging, có thể tạm dùng sampler giữ mọi trace cho một workload nhỏ. Không bật sampling 100% trên toàn bộ production traffic nếu chưa đánh giá throughput, storage và chi phí.

### 5.2. Tail sampling tại Collector

Nếu SDK gửi spans đến Collector rồi Collector dùng `tail_sampling`, trace có thể bị loại sau khi Collector đã nhận spans. Kiểm tra policy, decision wait, trace-aware routing và metrics của tail-sampling processor.

Nếu các spans cùng trace bị gửi đến nhiều Collector gateway instances, tail sampler có thể không nhìn thấy toàn bộ trace để đưa ra quyết định đúng. Cần định tuyến theo trace ID đến cùng sampling instance.

Không nhầm “receiver đã nhận spans” với “trace đã được export đến backend”. Tail sampling hoặc filter processor có thể loại dữ liệu ở giữa hai bước.

## 6. Kiểm tra metrics reader và logs bridge riêng

### 6.1. Metrics

Metrics không nhất thiết được export cùng cách với traces. Với SDK push, cần có `MeterProvider`, `MetricReader` và exporter. Với Prometheus pull, cần endpoint scrape và scraper/Collector có thể truy cập endpoint đó.

Kiểm tra:

- Metrics reader có được đăng ký không.
- Collection/export interval có phù hợp không.
- Observable callbacks có được gọi và hoàn tất không.
- Callback có lỗi, block hoặc đọc snapshot stale không.
- View/aggregation có loại instrument hoặc đổi metric name không.
- Cardinality limit hoặc attribute filtering có làm datapoint bị loại không.
- Scraper có scrape đúng endpoint/port/path không.

Nếu request count tăng trong app nhưng metrics backend không đổi, xác nhận instrument thuộc MeterProvider đang export, reader đang collect và exporter đang gửi metrics signal.

### 6.2. Logs

Logs có thể đi qua logging appender/bridge OTLP, stdout collector hoặc filelog receiver. Xác định đúng một đường ingest trước khi debug:

- Logback/Log4j appender có được cấu hình và khởi tạo không.
- Ứng dụng ghi stdout hay file; file đó có được mount vào Collector không.
- `filelog` include pattern có khớp file thực tế không.
- Collector process có quyền đọc và traverse thư mục không.
- Parser có tạo LogRecord hay loại record do lỗi định dạng không.
- Logs pipeline có receiver, processor và exporter đúng signal không.

Nếu cùng một log event được gửi qua OTLP appender và `filelog` đọc từ file, backend có thể nhận duplicate. Chọn đường ingest chính hoặc phân tách nguồn rõ ràng.

## 7. Kiểm tra OTLP endpoint, protocol và port

OTLP thường dùng gRPC hoặc HTTP/protobuf. Client và Collector receiver phải thống nhất protocol.

| Transport | Port thường gặp | Endpoint shape |
|---|---:|---|
| OTLP/gRPC | 4317 | Host/port của receiver gRPC |
| OTLP/HTTP | 4318 | Host/port HTTP; signal paths như `/v1/traces`, `/v1/metrics`, `/v1/logs` |

Port là convention phổ biến, không phải bằng chứng receiver đang bind trên port đó. Kiểm tra cấu hình Collector thực tế và port mapping/container Service.

### 7.1. Endpoint chung và endpoint theo signal

`OTEL_EXPORTER_OTLP_ENDPOINT` là endpoint chung. Với OTLP/HTTP, SDK thường xây dựng signal path từ base endpoint theo quy tắc của exporter. Endpoint riêng như `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` có thể được hiểu là URL hoàn chỉnh cho signal, tùy SDK specification/version.

Với gRPC, endpoint thường là host/port và không dùng HTTP signal path. Không ghép `/v1/traces` vào endpoint gRPC.

Ví dụ cần kiểm tra:

```text
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
```

Hoặc OTLP/HTTP:

```text
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
```

Các ví dụ chỉ là cấu hình minh họa. TLS, authentication headers và endpoint riêng cho từng signal có thể cần cấu hình bổ sung. Kiểm tra exporter logs để biết URL/transport thực tế được sử dụng.

### 7.2. DNS và network reachability

Kiểm tra từ chính network namespace/container của ứng dụng:

- Hostname Collector có resolve đúng không.
- Pod/service có thể kết nối đến port đích không.
- NetworkPolicy, firewall, service mesh hoặc proxy có chặn kết nối không.
- Collector có bind `0.0.0.0` hoặc interface phù hợp thay vì chỉ `127.0.0.1` không.
- Kubernetes Service targetPort có khớp containerPort không.
- Collector pod có Ready endpoints không.

Một `curl` từ laptop hoặc node khác không chứng minh app container truy cập được endpoint. Test từ đúng workload network hoặc dùng ephemeral diagnostic container được phép.

## 8. Kiểm tra TLS, authentication và proxy

Lỗi TLS/auth thường khiến client không gửi được dữ liệu hoặc exporter liên tục retry.

Kiểm tra:

- CA certificate của Collector/backend có được client tin cậy không.
- Certificate còn hạn và SAN khớp hostname không.
- Client certificate có cần thiết không và có được cấu hình đúng không.
- Authentication headers/token có được gửi đến đúng endpoint không.
- Token/credential có hết hạn hoặc thiếu quyền ingest không.
- Proxy có hỗ trợ gRPC/HTTP2 nếu dùng OTLP/gRPC không.
- TLS termination ở load balancer có chuyển tiếp đúng protocol không.

Không tắt TLS verification để “thử cho nhanh” trong production. Nếu cần cô lập lỗi, dùng staging với chứng thư kiểm thử và khôi phục xác minh certificate trước khi triển khai.

## 9. Xác nhận Collector process và component availability

Collector process chạy không đồng nghĩa mọi component được cấu hình đều hoạt động. Trước tiên xác nhận:

- Đúng binary/distribution đang chạy, ví dụ core, contrib hoặc custom build.
- Version/image digest đúng như dự kiến.
- Config file/ConfigMap thực tế được mount và process đang nạp.
- Receiver/exporter/processor/extension có trong distribution.
- Collector không báo lỗi component type, factory hoặc config field khi khởi động.
- Pod không restart loop, OOMKilled hoặc bị probe restart liên tục.

Component chỉ tồn tại trong YAML top-level chưa chắc được kích hoạt. Receiver, processor và exporter phải được tham chiếu trong pipeline; extension cần được bật trong `service.extensions`.

## 10. Kiểm tra receiver có nhận dữ liệu không

Với OTLP receiver, kiểm tra:

- Receiver type và component ID được khai báo.
- Protocol `grpc`/`http` được bật đúng.
- Endpoint bind/port khớp ứng dụng.
- Request đến đúng Collector instance.
- Internal telemetry có accepted/refused counts tương ứng.
- Collector logs không báo decode, auth hoặc transport errors.

Với Prometheus receiver:

- Target discovery có tìm thấy target.
- Target status là scrape success.
- `metrics_path`, port, TLS/auth và scrape timeout đúng.
- Collector có network access đến target.

Với filelog receiver:

- Include glob khớp file.
- File tồn tại trong filesystem Collector.
- Collector user có quyền đọc.
- `start_at`, checkpoint và file rotation không làm bỏ qua dữ liệu.
- Operators parse đúng timestamp/body/severity và không drop record.

## 11. Kiểm tra pipeline đúng signal

OpenTelemetry Collector có pipeline riêng cho traces, metrics và logs. Một receiver được khai báo không tự động đưa dữ liệu vào pipeline.

Ví dụ:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces-backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/metrics-backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/logs-backend]
```

Kiểm tra component IDs khớp chính xác với top-level declarations. Ví dụ pipeline phải tham chiếu `otlp/traces-backend` nếu exporter được khai báo với ID đó; `otlp` và `otlp/backend` là hai component IDs khác nhau.

Một receiver có thể được tham chiếu trong nhiều pipelines nếu component hỗ trợ và cấu hình mong muốn. Tuy nhiên, cần hiểu semantics fan-out và nguy cơ gửi duplicate.

## 12. Tìm dữ liệu bị loại ở processor

Nếu receiver accepted tăng nhưng exporter sent không tăng tương ứng, kiểm tra processors theo đúng thứ tự:

- `filter`: có điều kiện loại spans/log records/datapoints không?
- `tail_sampling`: policy có loại trace không?
- `memory_limiter`: có từ chối do áp lực RAM không?
- `transform`/OTTL: có lỗi hoặc thay đổi key khiến filter sau đó không khớp không?
- `attributes`/`resource`: có xóa nhầm metadata dùng để query không?
- `batch`: dữ liệu có đang chờ flush hoặc reader/exporter có bị chậm không?
- Routing processor/connector: dữ liệu có được chuyển sang pipeline khác hoặc exporter khác không?

Đọc config theo thứ tự pipeline, không chỉ tìm tên processor. Một filter có thể chạy trước bước enrich và đánh giá thiếu attribute; một transform có thể đổi `service.name` khiến backend query cũ không còn khớp.

### 12.1. Dùng debug exporter để xem dữ liệu sau pipeline

Trong môi trường phát triển hoặc staging, có thể thêm `debug` exporter để quan sát payload Collector xử lý:

```yaml
exporters:
  debug/inspect:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend, debug/inspect]
```

Debug exporter cần được nối vào đúng pipeline signal. Khi thêm exporter thứ hai, Collector fan-out dữ liệu đến cả hai exporters; hãy dùng trong staging hoặc trong khoảng thời gian kiểm tra có kiểm soát. Payload có thể chứa PII, credentials hoặc nội dung nhạy cảm, vì vậy không bật detailed debug trên production traffic nếu chưa có redaction và kiểm soát log access.

Nếu debug exporter thấy dữ liệu nhưng backend không có, lỗi nằm sau điểm debug trong đường exporter/backend. Nếu debug exporter không thấy, kiểm tra receiver, pipeline và processor trước vị trí đó.

## 13. Kiểm tra exporter queue, retry và backend connectivity

Nếu dữ liệu đã qua processors, kiểm tra exporter:

- Endpoint/port/protocol có đúng backend không.
- TLS/authentication/tenant headers có hợp lệ không.
- Exporter send failures, retries và latency có tăng không.
- Sending queue có tăng liên tục hoặc đạt capacity không.
- Persistent queue storage có mount và ghi được không.
- Retry window có hết hạn không.
- Backend có rate limit hoặc từ chối payload không.

Queue trong RAM có thể mất khi Collector restart. Persistent queue chỉ giữ batch đã được ghi bền vững và cần component/storage hỗ trợ. Không restart Collector đang có backlog nếu chưa hiểu queue state và nguy cơ mất dữ liệu.

Nếu exporter có retry nhưng lỗi là endpoint/TLS/auth sai, retry không giải quyết được. Sửa nguyên nhân gốc và theo dõi queue drain sau khi backend phục hồi.

## 14. Backend đã nhận nhưng truy vấn không tìm thấy

Nếu Collector exporter báo gửi thành công, kiểm tra backend trước khi kết luận dữ liệu mất:

1. Query đúng tenant, project, organization hoặc account chưa?
2. Chọn đúng datasource và signal chưa?
3. Khoảng thời gian có đúng timezone và retention window không?
4. Backend có ingest/index delay không?
5. `service.name`, environment, version hoặc namespace có bị đổi không?
6. Query có lọc theo attribute không tồn tại hoặc sai tên không?
7. Backend có reject/drop do quota, cardinality hoặc schema không?
8. Trace có bị sampling hoặc retention policy loại không?
9. Metrics có đổi temporality/name/unit sau conversion không?
10. Logs có parser chuyển message/severity sang field khác không?

Tìm rộng theo khoảng thời gian ngắn và marker trước, sau đó mới thêm filter theo `service.name`, `deployment.environment.name` hoặc Resource attributes. Query quá chặt có thể làm dữ liệu có thật trông như không tồn tại.

## 15. Chẩn đoán riêng cho traces

Khi traces không xuất hiện:

1. Xác nhận Java agent/SDK tạo spans cho request.
2. Xác nhận spans được end và context propagation hoạt động.
3. Kiểm tra SDK sampler và parent sampled flag.
4. Kiểm tra `OTEL_TRACES_EXPORTER` và traces endpoint.
5. Kiểm tra OTLP receiver traces pipeline.
6. Kiểm tra filter và tail-sampling policy.
7. Kiểm tra trace exporter queue/retry/send failures.
8. Kiểm tra backend tenant, trace retention và query time range.

Nếu chỉ thiếu spans con, kiểm tra async context propagation, instrumentation exclusions, client libraries và trace-aware routing khi dùng tail sampling. Nếu trace có nhưng thiếu Resource attributes, kiểm tra SDK Resource config và Collector enrichment processor.

## 16. Chẩn đoán riêng cho metrics

Khi metrics không xuất hiện:

1. Xác nhận instrument được gọi hoặc observable callback được thực thi.
2. Xác nhận instrument thuộc MeterProvider đang export.
3. Kiểm tra `MetricReader`, export interval và metrics exporter.
4. Nếu dùng Prometheus pull, kiểm tra endpoint và scrape target health.
5. Kiểm tra views, aggregation, cardinality limits và attribute filters.
6. Kiểm tra OTLP receiver/metrics pipeline và exporter.
7. Kiểm tra backend query, metric name, temporality và time range.

Một counter không đổi có thể là do instrument chưa được gọi, không nhất thiết exporter lỗi. Một observable gauge không đổi có thể là callback đọc snapshot cũ. Một metric có thể được export nhưng query dùng tên khác sau khi chuyển đổi semantic conventions hoặc Prometheus naming.

## 17. Chẩn đoán riêng cho logs

Khi logs không xuất hiện:

1. Xác định log được gửi bằng OTLP appender, stdout hay filelog.
2. Xác nhận log statement thực sự chạy và logger level cho phép.
3. Với OTLP appender, kiểm tra appender initialization, endpoint và logs exporter.
4. Với stdout/filelog, kiểm tra runtime log driver, file mount, include path và permissions.
5. Kiểm tra parser operators, multiline, timestamp và severity mapping.
6. Kiểm tra logs pipeline receiver/processor/exporter.
7. Kiểm tra backend query theo body, severity, Resource và timestamp.

Nếu log xuất hiện trong container stdout nhưng không có trong backend, đó chỉ chứng minh ứng dụng đã ghi ra stdout. Cần xác minh log collector/runtime path từ stdout đến Collector hoặc backend.

## 18. Dùng internal telemetry của Collector

Collector có thể expose internal metrics và logs để tự giám sát. Tên metric cụ thể thay đổi theo version; cần khám phá output của binary đang chạy thay vì giả định dashboard metric names cố định.

Các nhóm chỉ số cần theo dõi:

| Nhóm | Câu hỏi cần trả lời |
|---|---|
| Receiver accepted/refused | Collector có nhận request và bao nhiêu dữ liệu bị từ chối? |
| Processor dropped/refused/errors | Có processor nào loại hoặc không xử lý được dữ liệu? |
| Exporter sent/failed | Backend export có thành công không? |
| Exporter queue size/capacity | Có backlog hoặc queue saturation không? |
| Exporter retries/latency | Backend chậm, rate limit hoặc network lỗi không? |
| Memory/CPU | Collector có quá tải hoặc bị throttling/OOM không? |
| Filelog/Kubernetes errors | Receiver có đọc file hoặc truy cập API thành công không? |
| Pipeline throughput | Số items đầu vào và đầu ra có chênh lệch bất thường không? |

Health check cho biết process/extension theo cách health check được cấu hình; nó không thay thế kiểm tra receiver, exporter và backend ingest.

## 19. Ma trận xác định boundary gây mất dữ liệu

| Bằng chứng cuối cùng đã thấy | Điểm cần kiểm tra tiếp theo | Diễn giải có thể |
|---|---|---|
| Không thấy span/metric/log trong app instrumentation | Agent, SDK, logger hoặc instrument | Dữ liệu chưa được tạo hoặc chưa được ghi |
| App có telemetry nhưng exporter báo lỗi | Endpoint, protocol, TLS, auth, network | Dữ liệu chưa đến Collector |
| Collector receiver không có accepted data | Receiver bind, port, protocol, service routing | Request chưa vào đúng Collector/pipeline |
| Receiver accepted tăng nhưng processor drop/refuse tăng | Filter, sampler, transform, memory limiter | Dữ liệu bị loại hoặc từ chối trong pipeline |
| Processor đã chạy nhưng exporter queue tăng | Backend latency, exporter config, queue | Backend không theo kịp hoặc từ chối |
| Exporter sent tăng nhưng backend query rỗng | Tenant, datasource, time range, indexing, retention | Backend ingest/query/visibility issue |
| Backend có dữ liệu nhưng dashboard không hiện | Query, labels, panel transformation, permissions | Lỗi hiển thị hoặc truy vấn |

Ma trận này là hướng điều tra, không phải bằng chứng tuyệt đối. Dùng cùng marker và thời gian ở mỗi ranh giới để xác nhận.

## 20. Các lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không có signal nào | SDK disabled, exporter `none`, endpoint sai | Kiểm tra process environment và SDK initialization |
| Chỉ một signal mất | Signal exporter/reader/pipeline riêng bị thiếu | Kiểm tra cấu hình traces/metrics/logs riêng |
| App kết nối được nhưng Collector không nhận | Protocol/port sai hoặc receiver chưa được kích hoạt | Kiểm tra OTLP protocol và service pipeline |
| HTTP OTLP trả 404 | Sai signal path hoặc gửi đến receiver không phải OTLP/HTTP | Kiểm tra `/v1/traces`, `/v1/metrics`, `/v1/logs` và port |
| gRPC connection refused | Sai port, bind localhost hoặc Service targetPort | Kiểm tra listener và network mapping |
| TLS handshake failure | CA/SAN/certificate/proxy không khớp | Sửa trust chain và hostname verification |
| Receiver nhận nhưng backend không có | Processor drop, exporter fail hoặc queue đầy | Theo dõi processor/exporter internal metrics |
| Trace thiếu spans | Head/tail sampling, async context hoặc routing | Kiểm tra sampler và trace affinity |
| Metric không đổi | Instrument chưa gọi, callback stale hoặc reader thiếu | Kiểm tra recording và collection |
| Log có ở file nhưng không ở backend | Filelog path/permissions/parser/pipeline | Kiểm tra mount, include và logs pipeline |
| Query không tìm thấy | Service name/resource/time/tenant sai | Tìm theo marker và khoảng thời gian rộng hơn |
| Data đến trễ | Batch timeout, retry hoặc backend indexing | Kiểm tra queue, export latency và index delay |

## 21. Runbook xử lý incident “không có telemetry”

Thực hiện theo thứ tự:

1. Chốt signal, service, instance, time range và marker kiểm thử.
2. Xác nhận app tạo span/measurement/log tương ứng.
3. Kiểm tra SDK provider, reader, sampler và exporter config.
4. Kiểm tra endpoint/protocol/port, DNS, network, TLS và auth từ đúng app container.
5. Kiểm tra Collector process/version/config thực tế.
6. Kiểm tra receiver accepted/refused và pipeline signal đúng.
7. Đọc processor order, filter/sampling và dropped/refused metrics.
8. Kiểm tra exporter queue, retries, send failures và backend reachability.
9. Tìm marker ở backend với đúng tenant, datasource, timezone và retention.
10. Nếu cần, thêm debug exporter trong staging để quan sát payload sau processor.
11. Sửa đúng boundary, gửi lại marker và xác nhận dữ liệu đi qua đến backend.
12. Ghi lại nguyên nhân, phạm vi ảnh hưởng, dữ liệu bị mất và biện pháp phòng ngừa.

Tránh thay đổi đồng thời nhiều lớp. Mỗi lần chỉ thay một cấu hình hoặc một boundary, sau đó gửi lại marker để biết thay đổi nào giải quyết vấn đề.

## 22. Sau khi khôi phục

Khi dữ liệu bắt đầu xuất hiện lại, chưa nên kết thúc điều tra ngay. Kiểm tra:

- Queue backlog đã giảm và không tăng lại.
- Exporter retry/send failures trở về mức bình thường.
- Receiver refused và processor dropped không còn tăng bất thường.
- Metrics không có gap hoặc duplicate ngoài dự kiến.
- Traces có đủ spans và sampling đúng policy.
- Logs không bị mất do file rotation hoặc duplicate do nhiều đường ingest.
- Backend indexing/retention/query hoạt động bình thường.
- Alert và dashboard phát hiện được cùng loại sự cố trong lần tiếp theo.

Nếu có dữ liệu đã mất, xác định khoảng thời gian, signal và nguồn. Không tuyên bố đã phục hồi hoàn toàn chỉ vì một marker mới xuất hiện.

## 23. Những điểm cần ghi nhớ

- Khoanh vùng theo từng boundary từ instrumentation đến backend query.
- Dùng một marker synthetic, thời gian và service identity nhất quán để kiểm tra end-to-end.
- SDK disabled, provider sai, sampler, reader hoặc exporter thiếu có thể khiến app không tạo/export telemetry.
- OTLP protocol, endpoint, signal path, port, DNS, TLS và authentication phải khớp.
- Collector health không chứng minh receiver nhận hoặc exporter gửi thành công.
- Receiver phải được nối vào pipeline đúng signal; component declaration đơn lẻ chưa kích hoạt pipeline.
- Processor filter, tail sampling, memory limiter và transform có thể làm dữ liệu biến mất sau receiver.
- Exporter queue/retry và backend ingest cần được kiểm tra riêng.
- Backend có thể đã nhận dữ liệu nhưng query sai tenant, datasource, time range hoặc Resource attributes.
- Traces, metrics và logs có reader/exporter/pipeline riêng; điều tra signal bị mất theo đường riêng.
- Debug exporter hữu ích trong staging nhưng có thể in payload nhạy cảm.
- Sau khi khôi phục, kiểm tra backlog, gap, duplicate và dữ liệu thực tế trước khi đóng incident.
