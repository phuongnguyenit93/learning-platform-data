# Native OTLP và chuyển đổi qua exporter riêng của backend

OpenTelemetry cung cấp một mô hình telemetry và giao thức truyền dữ liệu chung. Ứng dụng Java/Spring Boot có thể export traces, metrics và logs bằng OTLP đến Collector hoặc backend hỗ trợ OTLP. Trong một số hệ thống, backend chỉ nhận giao thức riêng, yêu cầu schema riêng hoặc cần một kiểu chuyển đổi đặc thù. Khi đó, Collector có thể dùng exporter tương ứng để chuyển dữ liệu OpenTelemetry sang định dạng mà backend hiểu.

Hai hướng này giải quyết cùng một nhu cầu nhưng có trade-off khác nhau. Native OTLP giảm số lớp chuyển đổi và giúp giữ dữ liệu gần với mô hình OpenTelemetry. Exporter riêng của backend có thể tích hợp với hệ thống cũ hoặc tận dụng API chuyên biệt, nhưng có thể đổi tên, làm phẳng hoặc loại bỏ một số semantics. Backend hỗ trợ OTLP cũng không đồng nghĩa mọi signal và field đều được lưu hoặc truy vấn đầy đủ.

Bài này giải thích cách chọn giữa native OTLP và backend-specific exporter, cách dữ liệu được ánh xạ theo từng signal, cách cấu hình Java/Spring Boot và Collector, cùng các bước kiểm thử tương thích trước khi chuyển đổi hoặc mở rộng pipeline.

## 1. Hai đường export chính

### 1.1. Native OTLP

OTLP (OpenTelemetry Protocol) là giao thức chuẩn để truyền OpenTelemetry telemetry. Nó hỗ trợ traces, metrics và logs; payload được biểu diễn theo OpenTelemetry data model và truyền qua gRPC hoặc HTTP/protobuf.

Một đường native OTLP thường có dạng:

~~~text
Spring Boot application
  |
  | OpenTelemetry SDK / Java Agent
  | OTLP: traces, metrics, logs
  v
OpenTelemetry Collector
  |
  | OTLP exporter
  v
Backend nhận OTLP
~~~

Ứng dụng gửi dữ liệu theo cùng một giao thức chuẩn. Collector có thể nhận, xử lý và chuyển tiếp dữ liệu bằng OTLP mà không cần đổi sang một mô hình telemetry hoàn toàn khác.

Native OTLP phù hợp khi backend nhận OTLP trực tiếp hoặc có endpoint ingest tương thích. Cần xác minh protocol, signal, authentication, TLS và các tính năng data model mà backend hỗ trợ.

### 1.2. Exporter riêng của backend

Một backend có thể cung cấp API hoặc giao thức ingest riêng. Collector khi đó dùng exporter hoặc adapter để chuyển đổi dữ liệu:

~~~text
Spring Boot application
  |
  | OTLP
  v
OpenTelemetry Collector
  |
  | Backend-specific exporter
  | Translate / map / flatten / filter
  v
Backend native ingest API
~~~

Exporter riêng có thể chuyển spans thành trace documents, metric datapoints thành time series hoặc log records thành event records theo schema của backend.

Chuyển đổi có thể bao gồm đổi tên field, ánh xạ kiểu dữ liệu, thay đổi temporality, flatten Resource attributes, chuyển status hoặc bỏ field backend không hỗ trợ. Những thay đổi này cần được xem là một phần của telemetry contract.

### 1.3. Native OTLP và backend-specific exporter không phải hai cách lưu trữ

OTLP là giao thức truyền và mô hình dữ liệu ở biên OpenTelemetry. Backend vẫn có thể chuẩn hóa, index hoặc ánh xạ dữ liệu vào storage model riêng sau khi nhận OTLP.

Vì vậy, cần phân biệt:

- **OTLP ingest:** backend nhận payload theo OTLP.
- **Backend data model:** cách backend lưu, index và hiển thị dữ liệu.
- **Backend query model:** cách người dùng truy vấn sau khi ingest.
- **Backend-specific exporter:** component chuyển đổi dữ liệu sang giao thức/schema riêng trước khi backend nhận.

Một endpoint OTLP thành công chỉ xác nhận backend chấp nhận request theo hợp đồng ingest. Nó không tự bảo đảm mọi attributes, exemplars, events hoặc log fields đều được giữ nguyên.

## 2. Khi nào nên dùng native OTLP?

Native OTLP thường là lựa chọn đầu tiên khi backend hỗ trợ đầy đủ các signal cần dùng.

Ưu điểm:

- Dùng một giao thức chuẩn cho traces, metrics và logs.
- Giảm logic chuyển đổi do exporter riêng thực hiện.
- Giữ Resource, Instrumentation Scope và các trường OpenTelemetry ở gần data model gốc.
- Dễ thay backend hoặc thêm đích export khi các backend cùng hỗ trợ OTLP.
- Có thể dùng OTLP từ ứng dụng đến Collector và từ Collector đến backend.
- Tách cấu hình ứng dụng khỏi API ingest riêng của từng nhà cung cấp.

Những điểm vẫn phải xác minh:

- Backend hỗ trợ OTLP/gRPC, OTLP/HTTP hay cả hai?
- Backend nhận những signal nào?
- Phiên bản OTLP và các field OpenTelemetry nào được hỗ trợ?
- Có hỗ trợ exemplars, exponential histograms, log trace context và Resource attributes không?
- Có giới hạn kích thước request, batch, rate hoặc số attributes không?
- Authentication, TLS, compression và tenant routing được cấu hình thế nào?
- Backend có chuyển đổi Resource hoặc semantic conventions sau ingest không?

Không chọn native OTLP chỉ dựa trên nhãn “OTLP supported”. Hãy xác nhận đúng tính năng mà service cần sử dụng.

## 3. Khi nào cần exporter riêng của backend?

Exporter riêng phù hợp khi backend chưa hỗ trợ OTLP hoặc cần một cách ingest đặc thù.

Các trường hợp thường gặp:

- Backend cũ chỉ nhận Prometheus exposition hoặc remote write.
- Hệ thống log chỉ nhận HTTP event API hoặc schema riêng.
- Backend yêu cầu field mapping, tenant routing hoặc authentication đặc biệt.
- Cần chuyển metric types sang mô hình time-series cụ thể.
- Một tính năng backend chỉ khả dụng qua API native.
- Đang chuyển đổi dần từ agent/exporter cũ sang OpenTelemetry.

Exporter riêng có thể giảm công việc tích hợp với backend, nhưng tạo thêm một lớp phải duy trì và kiểm thử.

### 3.1. Rủi ro của chuyển đổi

| Rủi ro | Ví dụ | Cách kiểm soát |
|---|---|---|
| Mất semantics | Span links hoặc events không được biểu diễn ở schema đích | Test field mapping và giới hạn backend |
| Đổi tên field | service.name thành label khác | Duy trì mapping contract |
| Mất kiểu dữ liệu | Log body có cấu trúc bị chuyển thành chuỗi | Kiểm tra kiểu và truy vấn sau ingest |
| Metric semantics thay đổi | Delta/Cumulative hoặc histogram được chuyển đổi | Test temporality và aggregation |
| Cardinality tăng | Resource attributes được flatten thành labels | Đặt allowlist và giới hạn dimensions |
| Lock-in | Cấu hình phụ thuộc API riêng của một backend | Đặt exporter tại Collector và tài liệu hóa |
| Version drift | Exporter không tương thích Collector mới | Pin version và kiểm thử nâng cấp |
| Vận hành phức tạp | Thêm retry, auth, queue và mapping riêng | Theo dõi exporter và failure behavior |

Exporter riêng không mặc nhiên làm mất dữ liệu. Mức độ giữ được dữ liệu phụ thuộc component, phiên bản và backend API. Phải kiểm tra bằng records đại diện thay vì giả định.

## 4. So sánh ở cấp kiến trúc

| Tiêu chí | Native OTLP | Exporter riêng của backend |
|---|---|---|
| Giao thức | OTLP gRPC hoặc HTTP/protobuf | API/protocol do backend quy định |
| Mô hình dữ liệu đầu vào | OpenTelemetry data model | OpenTelemetry data model trước khi chuyển đổi |
| Mapping | Thường do backend thực hiện sau ingest | Exporter thực hiện trước khi gửi |
| Portability | Cao hơn giữa các backend hỗ trợ OTLP | Phụ thuộc exporter và backend |
| Feature support | Phụ thuộc OTLP support của backend | Phụ thuộc mapping và API riêng |
| Configuration | Endpoint, TLS, auth, protocol | Endpoint, auth, schema/mapping, exporter options |
| Troubleshooting | Kiểm tra OTLP và backend ingest | Kiểm tra thêm lớp chuyển đổi |
| Migration | Thường ít thay đổi ở app | Có thể phải đổi exporter hoặc mapping |
| Lock-in | Thấp hơn ở transport layer | Có thể cao hơn ở schema và API |

Đừng đánh giá chỉ theo số lượng cấu hình. Một exporter riêng có thể đơn giản ở cấu hình ban đầu nhưng cần nhiều công việc hơn để duy trì semantics khi nâng cấp.

## 5. Cấu hình Java/Spring Boot gửi native OTLP

Với Java Agent hoặc SDK exporter, ứng dụng có thể gửi telemetry đến Collector qua OTLP. Ví dụ dùng OTLP/gRPC:

~~~bash
OTEL_SERVICE_NAME=checkout
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
~~~

Nếu dùng OTLP/HTTP với protobuf:

~~~bash
OTEL_SERVICE_NAME=checkout
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
~~~

Các giá trị trên là ví dụ cho môi trường nội bộ không bật TLS. Production cần cấu hình TLS, chứng chỉ, authentication headers và endpoint phù hợp. Với HTTP/protobuf, endpoint tổng thể và endpoint riêng từng signal có quy tắc ghép path khác nhau; đối chiếu tài liệu Java exporter đang dùng trước khi đặt endpoint signal-specific.

### 5.1. Ứng dụng nên biết Collector, không cần biết schema backend

Khi ứng dụng export đến Collector, cấu hình Spring Boot không cần mang theo chi tiết API ingest của từng backend. Collector chịu trách nhiệm route và export đến đích tương ứng.

Điều này giúp:

- Giữ application configuration tương đối ổn định khi đổi backend.
- Quản lý credentials backend ở Collector hoặc secret store phù hợp.
- Thay đổi mapping tập trung.
- Tách lifecycle release của service khỏi lifecycle exporter/backend.

Nếu ứng dụng gửi trực tiếp bằng exporter vendor-specific, mỗi service có thể cần cấu hình riêng và việc thay backend có thể tác động nhiều ứng dụng.

### 5.2. Không khởi tạo nhiều exporter chỉ để thử backend

Cấu hình ứng dụng gửi cùng một signal trực tiếp đến backend và qua Collector có thể tạo duplicate, tăng network và storage. Nếu cần so sánh hai backend/export paths, hãy dùng test environment hoặc một cơ chế shadow export có kiểm soát, identity và retention rõ ràng.

## 6. Cấu hình Collector chuyển tiếp bằng native OTLP

Collector có thể nhận OTLP và export tiếp bằng OTLP đến backend.

Ví dụ:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512

  batch:
    timeout: 5s

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: false
      ca_file: /etc/otel/certs/backend-ca.pem
    headers:
      api-key: ${env:BACKEND_API_KEY}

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

Đây là cấu hình minh họa. Cần kiểm tra exporter component có trong Collector distribution đang triển khai, cú pháp TLS/auth của phiên bản đó và endpoint do backend cung cấp. Secret nên được cấp qua secret manager hoặc môi trường runtime phù hợp; không commit API key vào file cấu hình.

### 6.1. OTLP/gRPC và OTLP/HTTP

Hai transport thường dùng:

| Transport | Đặc điểm | Cần kiểm tra |
|---|---|---|
| OTLP/gRPC | Dùng HTTP/2 và protobuf qua gRPC | Port, TLS, proxy và gRPC support |
| OTLP/HTTP | Dùng HTTP với protobuf payload | Endpoint/path theo signal, status code và proxy behavior |

Không suy ra transport chỉ từ port. Kiểm tra cấu hình receiver/exporter và tài liệu backend. Một proxy hoặc load balancer có thể hỗ trợ HTTP nhưng không chuyển tiếp gRPC đúng cách.

### 6.2. Tách endpoint theo signal khi backend yêu cầu

Một số backend có endpoint hoặc authentication khác nhau cho traces, metrics và logs. Collector cho phép khai báo exporter instances riêng và gắn chúng vào pipeline tương ứng.

Nếu tách exporter, cần giữ các processor và Resource normalization tương thích giữa các signal. Nếu traces dùng service.name=checkout nhưng metrics được đổi thành một tên khác, dashboard và alert có thể không tìm được cùng service.

## 7. Chuyển metrics sang Prometheus exposition

Một ví dụ backend-specific integration phổ biến là chuyển OTLP metrics thành Prometheus exposition format.

Collector Prometheus exporter thường mở một HTTP endpoint để Prometheus scrape. Đây là mô hình pull:

~~~text
Spring Boot
  |
  | OTLP metrics
  v
Collector
  |
  | Prometheus exposition endpoint
  v
Prometheus server
  |
  | scrape /metrics
  v
Time series storage
~~~

Ví dụ cấu hình:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:

processors:
  batch:
    timeout: 5s

exporters:
  prometheus:
    endpoint: 0.0.0.0:8889
    namespace: checkout

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [prometheus]
~~~

Ví dụ dùng component Prometheus exporter có sẵn trong distribution phù hợp. Prometheus server cần được cấu hình scrape endpoint của Collector. Endpoint exporter phải được bảo vệ bằng network policy hoặc cơ chế xác thực phù hợp nếu không được phép truy cập công khai.

### 7.1. Prometheus exporter khác Prometheus Remote Write exporter

Hai component có mô hình truyền khác nhau:

- Prometheus exporter mở endpoint exposition để Prometheus scrape.
- Prometheus Remote Write exporter đẩy metrics đến endpoint remote-write.

Không cấu hình Prometheus server scrape endpoint nếu mục tiêu là push remote write, và không xem endpoint scrape là một API ingest push.

Các component có thể thuộc Collector distribution khác nhau. Kiểm tra component inventory và version trước khi dùng trong production.

### 7.2. Metric mapping cần được kiểm tra

Khi chuyển từ OTLP metrics sang Prometheus:

- Resource attributes có thể trở thành labels hoặc target metadata.
- Instrumentation Scope có thể được biểu diễn hoặc bị bỏ tùy cấu hình.
- Metric names có thể đổi theo naming convention.
- Unit có thể được gắn vào tên hoặc metadata.
- Histogram có thể thành bucket series.
- Temporality và aggregation có thể được chuyển đổi.
- Exemplar chỉ được giữ nếu exporter và backend hỗ trợ.

Không giả định tên metric ở Prometheus giống hệt tên OTLP. Tạo mapping contract cho metric quan trọng và kiểm tra query sau scrape.

## 8. Mapping traces, metrics và logs khi đổi exporter

Chuyển đổi phải được đánh giá riêng cho từng signal vì semantics khác nhau.

### 8.1. Traces

Một span OpenTelemetry có các thành phần quan trọng:

- Trace ID và Span ID.
- Parent Span ID hoặc parent context.
- Span Kind.
- Name.
- Start/end timestamps.
- Status.
- Attributes.
- Events.
- Links.
- Resource và Instrumentation Scope.

Exporter đích cần giữ được những trường cần thiết cho trace tree và điều tra. Nếu backend chỉ lưu span name, duration và tags mà không giữ links hoặc events, một số khả năng phân tích sẽ mất.

Acceptance test cho traces nên kiểm tra:

1. Trace ID và Span ID giữ nguyên hoặc được ánh xạ có thể truy xuất.
2. Parent-child relationship còn đúng.
3. Span Kind và status được biểu diễn đúng.
4. Timestamp và duration không bị đổi đơn vị.
5. Resource và attributes quan trọng vẫn có thể truy vấn.
6. Events, links và exception details được giữ theo contract hoặc ghi rõ giới hạn.

### 8.2. Metrics

Metrics có nhiều khái niệm không thể chuyển đổi bằng cách đổi tên đơn thuần:

- Counter/Sum monotonic và non-monotonic.
- Delta và cumulative temporality.
- Histogram và exponential histogram.
- Explicit bucket boundaries.
- Unit và description.
- Resource, Scope và datapoint attributes.
- Exemplars.

Một exporter có thể chuyển histogram thành nhiều bucket series hoặc chuyển cumulative data sang định dạng đích. Nếu mapping sai, rate hoặc percentile query có thể cho kết quả khác.

Test metrics cần kiểm tra giá trị, aggregation, temporality, bucket boundaries, labels và exemplar behavior ở backend cuối.

### 8.3. Logs

OpenTelemetry LogRecord có:

- Timestamp và Observed Timestamp.
- Severity number và severity text.
- Body có thể là kiểu dữ liệu có cấu trúc.
- Attributes.
- Trace ID và Span ID.
- Resource và Instrumentation Scope.
- Event name khi có.

Backend log cũ có thể chỉ nhận timestamp, level, message và tags. Khi đó body cấu trúc có thể bị stringify, severity number bị bỏ, hoặc trace correlation fields được chuyển thành tên field khác.

Kiểm tra log query sau ingest để xác nhận Trace ID/Span ID còn dùng được, body không bị biến dạng ngoài ý muốn và timestamp có semantics đúng.

## 9. Resource và semantic conventions qua lớp chuyển đổi

Resource attributes xác định nguồn tạo telemetry. Các key như service.name, service.version, deployment.environment.name và cloud.region thường quan trọng cho dashboard, routing và phân bổ chi phí.

Khi chuyển đổi sang backend-specific schema, Resource có thể:

- Được giữ thành một object riêng.
- Được flatten thành labels/fields.
- Được chuyển thành metadata của host/container.
- Bị lọc theo allowlist.
- Bị đổi tên theo convention của backend.

### 9.1. Duy trì service identity

Đảm bảo cùng service có identity nhất quán trên traces, metrics và logs. Nếu backend yêu cầu tên field khác, tạo mapping tường minh và áp dụng nhất quán.

Không dùng hostname hoặc Pod UID thay cho service.name nếu muốn gom các replica cùng một service logic.

### 9.2. Semantic conventions có thể thay đổi theo version

Semantic conventions được phát triển và cập nhật theo thời gian. Java Agent, instrumentation libraries và Collector có thể được nâng cấp không đồng thời.

Khi nâng version, một số attribute có thể được thêm, đổi tên hoặc đánh dấu deprecated. Backend exporter hoặc mapping rule có thể vẫn chờ key cũ.

Cần pin version, ghi lại mapping và chạy contract tests trước khi rollout. Không giả định mọi component trong pipeline dùng cùng một semantic convention version.

## 10. Authentication, TLS và tenant routing

Native OTLP và backend-specific exporter đều cần bảo vệ đường truyền và quyền truy cập.

Kiểm tra:

- TLS được bật và certificate chain được xác minh.
- API key/token lấy từ secret store hoặc runtime secret.
- Credential có scope tối thiểu cần thiết.
- Tenant/project/org routing được cấu hình đúng.
- Header không bị log ở dạng raw.
- Collector không expose scrape/debug endpoints ra mạng không tin cậy.
- Certificate rotation không làm gián đoạn export ngoài mức cho phép.

Nếu backend exporter dùng auth extension hoặc custom headers, test cấu hình ở đúng Collector distribution. Không hard-code secret trong YAML hoặc application image.

## 11. Version compatibility và quản lý component

Một pipeline gồm nhiều phiên bản độc lập:

- OpenTelemetry Java Agent.
- OpenTelemetry Java SDK và instrumentation libraries.
- OTLP exporter/protocol implementation.
- OpenTelemetry Collector distribution.
- Collector receiver, processor và exporter components.
- Backend ingest API và backend data model.

Một tổ hợp component có thể biên dịch và khởi động nhưng vẫn có khác biệt về field support hoặc mapping.

Duy trì compatibility matrix:

| Thành phần | Phiên bản được triển khai | Điều cần xác nhận |
|---|---|---|
| Java Agent | Pin theo release | Instrumentation và semantic attributes |
| Java SDK | Pin theo dependency management | API, SDK và exporter compatibility |
| Collector | Pin theo distribution | Component availability và config schema |
| Exporter | Pin theo Collector build | Signal support và mapping behavior |
| Backend | API/cluster version | OTLP support, limits và query mapping |

### 11.1. Core và contrib distributions

Không phải mọi Collector distribution đều chứa cùng component. Một cấu hình dùng exporter có trong contrib build có thể không chạy khi đổi sang core distribution.

Trước khi triển khai:

- Xác định chính xác Collector distribution và version.
- Kiểm tra component có được build vào binary/container image không.
- Validate config bằng chính binary sẽ deploy.
- Pin image digest hoặc version theo release policy.
- Kiểm tra breaking changes khi nâng cấp.

### 11.2. Tránh nâng cấp đồng thời mọi lớp

Nếu cùng lúc đổi Java Agent, Collector và backend exporter, khi semantics thay đổi sẽ khó tìm nguyên nhân. Nâng từng lớp theo đợt, chạy cùng một telemetry contract suite và so sánh output trước/sau.

## 12. Kiểm thử tương thích giữa native OTLP và exporter riêng

Nên xây dựng một bộ telemetry fixture đại diện cho các semantics cần giữ.

Fixture có thể bao gồm:

- Trace có root span, child spans, event, link, status error và Resource.
- Metric Counter, Histogram, attributes, temporality và exemplar.
- Log record có body cấu trúc, severity, Trace ID/Span ID và Resource.
- Attributes có Unicode, số, boolean, array hoặc map nếu model/component hỗ trợ.
- Record có field cần redaction.
- Resource có service/version/environment.

### 12.1. So sánh ở ranh giới output

Gửi cùng fixture qua hai đường trong test environment:

~~~text
                         +--> Native OTLP backend test
Input telemetry --> Collector
                         +--> Backend-specific exporter test
~~~

So sánh những field thuộc contract:

- Record count và signal type.
- Trace ID, Span ID và parent relationship.
- Metric values, unit, aggregation và temporality.
- Log body, severity và correlation.
- Resource identity và semantic attributes.
- Exemplars, events, links và exception fields.
- Redaction và forbidden values.

Không so sánh payload byte-for-byte vì encoding và backend schema có thể khác. So sánh ý nghĩa sau khi decode/query.

### 12.2. Golden tests và tolerance

Golden test lưu expected mapping cho một fixture cố định. Khi nâng exporter, chạy lại fixture và review các khác biệt.

Cho phép tolerance với field không ổn định như ingest timestamp hoặc backend-generated IDs. Không nới tolerance cho Trace ID, Span ID, metric values, unit, status hoặc privacy fields nếu chúng thuộc contract.

### 12.3. Kiểm tra load và failure

Ngoài correctness, kiểm tra:

- Batch size và request rate.
- Retry/backoff khi backend unavailable.
- Queue growth và dropped records.
- Rate limit/429 và 5xx.
- Payload quá lớn.
- Authentication failure.
- Shutdown/flush.
- Duplicate risk khi response bị mất.

Exporter riêng có thể có retry behavior khác OTLP exporter. Cần xác minh riêng theo component.

## 13. Quy trình chọn exporter

Có thể ra quyết định theo thứ tự:

1. Xác định backend có OTLP ingest cho từng signal không.
2. Kiểm tra backend giữ được các semantics cần thiết không.
3. Nếu OTLP đáp ứng contract, ưu tiên native OTLP.
4. Nếu backend chỉ nhận protocol/schema riêng, chọn exporter hoặc adapter được hỗ trợ.
5. Xác định mapping, field loss và conversion rules.
6. Đặt chuyển đổi ở Collector nếu muốn quản lý tập trung và tránh cấu hình vendor-specific trong từng service.
7. Viết compatibility tests cho từng signal.
8. Đo CPU, memory, network, queue và backend ingest cost.
9. Pin version và cấu hình rollback.
10. Chỉ chuyển traffic sau khi test và dashboard xác nhận output đúng.

### 13.1. Bảng quyết định nhanh

| Tình huống | Hướng phù hợp |
|---|---|
| Backend nhận OTLP đầy đủ cho ba signal | Native OTLP |
| Backend nhận OTLP traces nhưng metrics/logs cần API riêng | Kết hợp exporter theo signal, test mapping riêng |
| Prometheus scrape metrics | Prometheus exporter endpoint |
| Backend metrics chỉ nhận remote write | Prometheus Remote Write exporter nếu component/version hỗ trợ |
| Backend legacy không nhận OTLP | Backend-specific exporter hoặc adapter tại Collector |
| Cần chuyển backend thường xuyên | Giữ OTLP làm boundary và giới hạn mapping riêng ở Collector |
| Backend hỗ trợ OTLP nhưng bỏ mất field cần thiết | Kiểm tra backend capability; dùng adapter chỉ khi mapping giữ được semantics cần thiết |

Không phải mọi backend-specific exporter đều hỗ trợ mọi signal. Chọn exporter theo component inventory, signal support và version cụ thể.

## 14. Troubleshooting khi đổi đường export

| Biểu hiện | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| OTLP connection refused | Sai endpoint/port hoặc receiver chưa bật | Kiểm tra Collector/backend receiver và network |
| gRPC lỗi qua proxy | Proxy không hỗ trợ HTTP/2 hoặc cấu hình route sai | Kiểm tra protocol và load balancer |
| HTTP 401/403 | Credential hoặc tenant scope sai | Kiểm tra auth extension/headers và quyền |
| TLS handshake failure | CA, hostname hoặc certificate chain sai | Kiểm tra trust store và server certificate |
| Traces có nhưng metrics không có | Backend/exporter không hỗ trợ metrics hoặc pipeline chưa gắn | Kiểm tra signal pipeline và component support |
| Logs mất Trace ID | Backend mapping bỏ trace context fields | Kiểm tra log schema sau ingest |
| Span tree bị đứt | Parent Span ID hoặc Trace ID không được giữ | So sánh output trace graph |
| Histogram khác kết quả | Bucket/temporality/aggregation bị chuyển đổi | Kiểm tra datapoints và backend query |
| Metric names thay đổi | Prometheus naming/mapping rules | Ghi mapping và sửa query contract |
| Cardinality tăng | Resource attributes bị flatten thành labels | Kiểm tra label set và allowlist |
| Exemplars không xuất hiện | Exporter/backend không hỗ trợ hoặc bị loại | Kiểm tra tại từng ranh giới pipeline |
| Dữ liệu bị nhân đôi | Direct export và Collector export cùng đến backend | Kiểm tra exporter topology và routing |
| Collector không khởi động | Component không có trong distribution hoặc config sai | Validate bằng đúng binary/version |

## 15. Checklist triển khai

- [ ] Xác nhận backend nhận OTLP cho từng signal.
- [ ] Kiểm tra protocol gRPC/HTTP và endpoint/path.
- [ ] Xác nhận backend giữ Resource và semantic attributes cần thiết.
- [ ] Kiểm tra span hierarchy, events, links và status sau ingest.
- [ ] Kiểm tra metric type, unit, temporality, histogram và exemplars.
- [ ] Kiểm tra log body, severity, timestamp và Trace ID/Span ID.
- [ ] Nếu dùng exporter riêng, ghi rõ mapping và field loss.
- [ ] Đặt exporter tại Collector nếu cần quản lý tập trung.
- [ ] Xác nhận component có trong Collector distribution/version.
- [ ] Bảo vệ TLS, credentials và tenant routing.
- [ ] Pin Java Agent, SDK, Collector, exporter và backend versions.
- [ ] Chạy golden/contract tests cho cả ba signal.
- [ ] Chạy load test và failure test cho queue/retry/export.
- [ ] Kiểm tra không có direct+Collector duplicate path ngoài chủ đích.
- [ ] Đo usage và chi phí ở application, Collector, network và backend.
- [ ] Có rollback path và dashboard xác nhận sau chuyển đổi.

## 16. Bài tập thực hành: so sánh hai đường export

Một checkout service gửi traces, metrics và logs đến Collector. Hãy dựng hai môi trường test:

- Đường A: Collector export native OTLP đến backend test hỗ trợ OTLP.
- Đường B: Collector dùng exporter riêng để chuyển metrics sang Prometheus exposition; traces và logs tiếp tục dùng đích tương thích của chúng.

Thực hiện:

1. Tạo một request checkout thành công và một request payment timeout.
2. Thu traces, metrics và logs ở mỗi đường.
3. So sánh Resource identity và service attributes.
4. Kiểm tra trace IDs, parent relationships, status, events và exception.
5. Kiểm tra metric name, unit, value, histogram buckets và labels.
6. Kiểm tra log body, severity và trace correlation.
7. Kiểm tra exemplar nếu đường export/backend hỗ trợ.
8. Gửi metric dimensions có route template và xác nhận không phát sinh ID duy nhất.
9. Tạo lỗi endpoint/auth để kiểm tra retry và error reporting.
10. Ghi lại field nào được giữ, đổi tên, flatten hoặc không hỗ trợ.
11. Đo records/second, bytes/second, CPU, memory, queue và export latency.
12. Chọn đường đáp ứng telemetry contract với chi phí và độ phức tạp vận hành phù hợp.

Báo cáo cần phân biệt ba kết quả:

- **Transport compatibility:** dữ liệu đến được endpoint.
- **Semantic compatibility:** dữ liệu sau ingest còn đúng ý nghĩa và có thể truy vấn.
- **Operational compatibility:** auth, retry, queue, scale, monitoring và upgrade hoạt động theo yêu cầu.

Một endpoint nhận được payload chỉ chứng minh transport compatibility. Chỉ đánh dấu tương thích đầy đủ khi cả ba nhóm đạt.

## Kết luận

Native OTLP cung cấp boundary chuẩn giữa ứng dụng, Collector và backend, giúp giảm phụ thuộc vào giao thức riêng. Exporter riêng của backend hữu ích khi cần tích hợp API cũ hoặc chuyển đổi sang schema đích, nhưng tạo thêm mapping và compatibility surface phải kiểm thử. Quyết định đúng dựa trên hỗ trợ thực tế của từng signal, mức độ giữ semantics, component/version, bảo mật, vận hành và chi phí. Với Java/Spring Boot, giữ OTLP ở ranh giới ứng dụng và quản lý chuyển đổi tập trung tại Collector thường giúp thay đổi backend có kiểm soát hơn, miễn là contract traces, metrics và logs được xác minh sau ingest.
