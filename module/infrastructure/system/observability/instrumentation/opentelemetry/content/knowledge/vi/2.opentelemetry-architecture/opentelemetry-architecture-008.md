# OpenTelemetry Protocol (OTLP) và ranh giới truyền dữ liệu

OpenTelemetry Protocol (OTLP) là hợp đồng truyền telemetry giữa các thành phần OpenTelemetry. Ứng dụng Java/Spring Boot có thể tạo traces, metrics và logs bằng OpenTelemetry API, SDK hoặc Java agent, rồi gửi các tín hiệu đó đến OpenTelemetry Collector hay backend hỗ trợ OTLP. Giao thức chuẩn hóa cách đóng gói và trao đổi dữ liệu; nó không quyết định toàn bộ cách dữ liệu được lưu trữ, truy vấn hoặc sử dụng ở đích nhận.

Muốn thiết kế đường truyền đáng tin cậy, cần xác định rõ từng ranh giới: từ mã ứng dụng đến SDK, từ SDK qua mạng đến Collector, qua các processor và exporter, rồi đến backend. Mỗi ranh giới có giao thức, cấu hình, giới hạn tài nguyên và cách xử lý lỗi riêng.

## 1. OTLP giải quyết vấn đề gì?

Nếu mỗi thư viện instrumentation gửi dữ liệu bằng giao thức riêng, hệ thống phải duy trì nhiều exporter và cách cấu hình khác nhau. OTLP cung cấp một giao diện truyền thống nhất cho ba loại tín hiệu:

- **Traces:** span, quan hệ cha-con, sự kiện, trạng thái và thuộc tính mô tả một luồng công việc.
- **Metrics:** điểm đo, thuộc tính, thời gian, giá trị và thông tin aggregation.
- **Logs:** log record với timestamp, severity, body, attributes và context liên quan như trace ID, span ID.

Các thành phần hỗ trợ OTLP có thể trao đổi dữ liệu theo cùng mô hình giao thức. Ứng dụng vì thế không cần biết backend sử dụng cơ chế lưu trữ hay truy vấn nào.

~~~text
Ứng dụng → OpenTelemetry SDK → OTLP → Collector → Backend
~~~

Đây là đường truyền dữ liệu quan sát, khác với đường truyền request nghiệp vụ giữa các dịch vụ.

## 2. OTLP không phải giao thức truyền trace context

Hai khái niệm thường bị nhầm lẫn:

| Cơ chế | Mục đích | Ví dụ |
|---|---|---|
| OTLP | Gửi dữ liệu telemetry từ SDK hoặc Collector đến thành phần nhận | Export một batch gồm các span đến Collector |
| Context propagation | Mang định danh trace và span qua request hoặc message giữa các dịch vụ | Chuyển tiếp header `traceparent` qua HTTP |

Khi dịch vụ A gọi dịch vụ B, W3C Trace Context thường mang thông tin trace trong header HTTP như `traceparent` và tùy chọn `tracestate`. Instrumentation đọc context đó để tạo span tiếp nối cùng trace. Sau đó, SDK của từng dịch vụ mới export span bằng OTLP.

Vì vậy, hệ thống có OTLP hoạt động vẫn có thể bị đứt trace nếu gateway hoặc thư viện HTTP không truyền context. Ngược lại, context có thể được truyền giữa hai dịch vụ dù chúng xuất telemetry đến các Collector khác nhau.

Baggage cũng thuộc cơ chế propagation. Nó mang các cặp key-value xuyên dịch vụ theo chính sách đã cấu hình; baggage không phải signal OTLP riêng. Chỉ đưa thông tin cần thiết vào baggage và tránh dữ liệu bí mật hoặc dữ liệu cá nhân.

## 3. Cấu trúc giao thức và dữ liệu

OTLP sử dụng định nghĩa Protocol Buffers (Protobuf) để mô tả request, response và dữ liệu telemetry. Mỗi signal có dịch vụ export tương ứng: Trace service export resource spans, Metrics service export resource metrics, Logs service export resource logs.

Một export request có thể chứa nhiều resource. Mỗi resource mô tả thực thể tạo telemetry, ví dụ service name, service version hoặc deployment environment. Bên dưới resource là instrumentation scope và các bản ghi thuộc signal tương ứng.

~~~text
Export Request
└── Resource*
    ├── Resource attributes
    └── Scope*
        ├── Scope name / version
        └── Signal records*
            ├── Trace: Span
            ├── Metrics: Metric / DataPoint
            └── Logs: LogRecord
~~~

Một span chứa trace ID, span ID, parent span ID (nếu có), tên, kind, thời gian bắt đầu/kết thúc, attributes, events, links và status. Metric data point chứa giá trị đo cùng thời gian và thuộc tính. Log record chứa body, severity, timestamp và các thuộc tính liên quan.

Resource và instrumentation scope giúp phân biệt **ai tạo dữ liệu** và **thư viện nào tạo dữ liệu**. OTLP không tự đặt ý nghĩa nghiệp vụ cho mọi attribute. Semantic conventions quy định những tên và ý nghĩa được dùng chung; thuộc tính tùy chỉnh vẫn cần quy ước của tổ chức.

## 4. Hai kiểu truyền OTLP phổ biến

| Đặc điểm | OTLP/gRPC | OTLP/HTTP |
|---|---|---|
| Transport | gRPC trên HTTP/2 | HTTP POST |
| Payload phổ biến | Protobuf nhị phân | Protobuf nhị phân |
| Endpoint mặc định thường gặp | Cổng 4317 | Cổng 4318 |
| Đường dẫn | RPC export của từng signal | `/v1/traces`, `/v1/metrics`, `/v1/logs` |
| Đặc điểm vận hành | Cần hỗ trợ HTTP/2 qua các lớp mạng trung gian | Dễ tích hợp với hạ tầng HTTP và công cụ kiểm tra HTTP |

Cả hai transport đều có thể truyền cùng mô hình dữ liệu OTLP. Việc chọn transport phụ thuộc khả năng tương thích của SDK, Collector, backend và hạ tầng mạng. Một cổng đang mở không đồng nghĩa transport tương ứng đã được cấu hình đúng.

### 4.1. OTLP/gRPC

gRPC sử dụng HTTP/2 và các phương thức export được định nghĩa trong Protobuf. SDK gửi request export theo từng signal đến địa chỉ Collector, ví dụ:

~~~text
otel-collector:4317
~~~

Khi triển khai qua proxy, ingress hoặc service mesh, cần xác minh lớp trung gian hỗ trợ HTTP/2 và không làm gián đoạn gRPC. Một proxy chỉ hỗ trợ HTTP/1.1 ở upstream có thể khiến kết nối gRPC thất bại dù DNS và TCP đã thông.

### 4.2. OTLP/HTTP

OTLP/HTTP gửi request HTTP POST đến endpoint theo signal. Với Protobuf, các đường dẫn thường dùng là:

~~~text
POST /v1/traces
POST /v1/metrics
POST /v1/logs
~~~

Ví dụ địa chỉ gốc:

~~~text
http://otel-collector:4318
~~~

Khi dùng endpoint chung, SDK có thể ghép đường dẫn signal tương ứng. Nếu cấu hình endpoint riêng cho một signal, cần kiểm tra quy tắc endpoint của SDK đang dùng vì giá trị riêng có thể phải chứa đầy đủ đường dẫn. Cấu hình sai đường dẫn dễ dẫn đến HTTP 404 dù kết nối đến máy chủ thành công.

OTLP/HTTP thường dùng Protobuf nhị phân. Một số triển khai hỗ trợ JSON mapping của Protobuf, nhưng cần xác minh định dạng mà client và server cùng hỗ trợ.

## 5. Đường đi của telemetry qua các ranh giới

~~~mermaid
flowchart LR
    A["Ứng dụng Java / Spring Boot"] --> B["OpenTelemetry API / Agent"]
    B --> C["SDK: batch và exporter"]
    C -->|"OTLP qua mạng"| D["Collector Receiver"]
    D --> E["Processors"]
    E --> F["Collector Exporter"]
    F -->|"OTLP hoặc giao thức đích"| G["Backend quan sát"]
~~~

### 5.1. Từ ứng dụng đến API hoặc Java agent

Instrumentation tạo span, metric instrument và log record tại nơi phát sinh hoạt động. Java agent có thể tự động instrument nhiều thư viện; mã nghiệp vụ có thể dùng OpenTelemetry API để bổ sung span và metric riêng.

Tại ranh giới này, nhóm cần xác định thư viện nào được instrument tự động, mã nghiệp vụ nào tạo telemetry thủ công, resource attributes nào được gắn vào dữ liệu, context có được giữ qua executor/scheduler/reactive pipeline/message listener hay không, và có tạo instrumentation trùng lặp không.

### 5.2. Từ SDK đến Collector

SDK nhận dữ liệu từ instrumentation, áp dụng cấu hình processor/exporter và gửi request OTLP. Với traces, Batch Span Processor thường gom span trước khi export để giảm số request. Metrics thường được export theo chu kỳ; logs có thể được chuyển qua bridge hoặc appender phù hợp.

Ranh giới mạng này phụ thuộc vào DNS, kết nối TCP, TLS, chứng thư, xác thực, timeout, kích thước request, hàng đợi, batching, retry và khả năng chịu tải. Kết nối mạng thành công chỉ chứng minh client tiếp cận endpoint; Collector vẫn có thể từ chối request vì dữ liệu không hợp lệ, thiếu pipeline hoặc giới hạn tài nguyên.

### 5.3. Tại Collector Receiver và Processor

Receiver chấp nhận dữ liệu theo giao thức được cấu hình, giải mã request và đưa dữ liệu vào pipeline tương ứng. Processor có thể gom batch, giới hạn bộ nhớ, thêm hoặc xóa attributes, lọc, lấy mẫu hoặc định tuyến dữ liệu.

Collector xử lý traces, metrics và logs qua các pipeline riêng. Một receiver có thể được dùng bởi nhiều pipeline, nhưng mỗi pipeline vẫn phải khai báo signal và các processor/exporter phù hợp.

### 5.4. Từ Collector Exporter đến backend

Exporter chuyển telemetry từ Collector đến đích. Đích có thể hỗ trợ OTLP hoặc giao thức khác mà Collector có exporter tương ứng. Cần kiểm tra endpoint, transport, chứng thư, xác thực, quyền ghi, giới hạn ingest, rate limit, khả năng giữ các thuộc tính quan trọng và chính sách retry/queue/timeout khi backend gián đoạn.

Collector tách ứng dụng khỏi endpoint backend, nhưng bản thân Collector vẫn là thành phần vận hành cần được giám sát và mở rộng phù hợp.

## 6. Cấu hình Java/Spring Boot gửi OTLP

Một cách triển khai phổ biến là chạy OpenTelemetry Java agent cùng ứng dụng Spring Boot. Các biến môi trường giúp cấu hình endpoint mà không nhúng địa chỉ backend vào mã nghiệp vụ.

Ví dụ dùng OTLP/HTTP với Protobuf:

~~~bash
OTEL_SERVICE_NAME=orders-service
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.0,deployment.environment.name=staging

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
~~~

Nếu dùng OTLP/gRPC, cấu hình protocol và endpoint tương ứng:

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
~~~

Lưu ý:

- `OTEL_EXPORTER_OTLP_ENDPOINT` là endpoint chung cho các signal. Có thể cấu hình riêng `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`, `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` hoặc `OTEL_EXPORTER_OTLP_LOGS_ENDPOINT` khi cần định tuyến khác nhau.
- `OTEL_EXPORTER_OTLP_PROTOCOL` phải phù hợp với protocol mà Collector nhận.
- `OTEL_SERVICE_NAME` và resource attributes giúp phân biệt nguồn dữ liệu; không đặt ID người dùng hoặc giá trị thay đổi theo request ở resource.
- Với endpoint HTTPS, cần cấu hình chứng thư và xác thực theo môi trường. Không commit token, API key hoặc private key vào repository.
- Tên biến, protocol được hỗ trợ và mặc định có thể khác theo phiên bản agent hoặc SDK. Nên pin phiên bản và kiểm tra tài liệu đúng phiên bản đang triển khai.

## 7. Cấu hình Collector nhận và chuyển tiếp OTLP

Ví dụ sau tạo receiver OTLP cho cả gRPC và HTTP, áp dụng giới hạn bộ nhớ và batching, rồi gửi ba signal đến một backend OTLP:

~~~yaml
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
  otlp/backend:
    endpoint: telemetry-backend.example:4317
    tls:
      insecure: false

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

Đây là cấu hình minh họa. Endpoint, TLS, xác thực, giới hạn tài nguyên và component phải được điều chỉnh cho môi trường triển khai. Bản phân phối Collector phải thực sự chứa các component được khai báo. Tùy phiên bản, exporter có thể cần thêm sending queue, retry hoặc authentication extension.

Nguyên tắc thiết kế pipeline:

1. Đặt memory limiter sớm để bảo vệ Collector khi dữ liệu tăng đột biến.
2. Dùng batch để giảm overhead khi export, nhưng chọn timeout và kích thước batch phù hợp với độ trễ và giới hạn payload.
3. Tách pipeline theo signal để áp dụng chính sách riêng cho traces, metrics và logs.
4. Nếu định tuyến đến nhiều backend, xác định signal nào được gửi đến từng đích và cách xử lý khi một exporter lỗi.
5. Bảo vệ receiver bằng mạng nội bộ, TLS hoặc xác thực khi endpoint có thể được truy cập từ vùng mạng không tin cậy.

Không nên công khai receiver trên mọi interface nếu không có yêu cầu. Trong container hoặc Kubernetes, endpoint lắng nghe và địa chỉ service mà ứng dụng gọi có thể khác nhau; cần phân biệt địa chỉ bind bên trong Collector với địa chỉ được công bố qua Service hoặc load balancer.

## 8. Độ tin cậy, batching và xử lý lỗi

OTLP là giao thức export, nhưng giao thức không tự bảo đảm telemetry luôn đến backend. Độ tin cậy phụ thuộc vào SDK, Collector, mạng và backend.

### 8.1. Batching và kích thước request

Batching gom nhiều span hoặc data point vào một request để giảm overhead mạng. Batch quá nhỏ làm tăng số request; batch quá lớn có thể vượt giới hạn payload, tăng bộ nhớ hoặc gây timeout.

Nên theo dõi kích thước batch, thời gian export, số request, số lần retry và thời gian chờ trong queue. Cần cân bằng throughput với độ trễ và khả năng phục hồi.

### 8.2. Timeout và retry

Timeout giới hạn thời gian chờ phản hồi từ receiver hoặc backend. Retry có ích khi lỗi tạm thời như mất kết nối ngắn hạn hoặc backend quá tải. Tuy nhiên, retry không thay thế queue đủ dung lượng và chính sách xử lý khi đích ngừng hoạt động lâu.

Có tình huống client gửi request, backend đã nhận dữ liệu nhưng phản hồi bị mất trên đường về. Client có thể gửi lại request sau timeout. Vì vậy không nên giả định toàn bộ đường truyền có bảo đảm exactly-once. Cần xem xét khả năng xuất hiện dữ liệu trùng, giới hạn retry và thời gian lưu queue.

### 8.3. Queue và backpressure

Queue hấp thụ dao động tải hoặc gián đoạn ngắn ở backend. Queue hữu hạn sẽ đầy nếu tốc độ nhận dữ liệu lớn hơn tốc độ export đủ lâu. Khi đó, dữ liệu mới có thể bị loại bỏ hoặc bị từ chối tùy thành phần và cấu hình.

Cần xác định queue nằm ở SDK, Collector hay cả hai; queue có bền vững qua restart hay chỉ nằm trong bộ nhớ; dung lượng và thời gian gián đoạn cần chịu được; hành vi khi queue đầy; và năng lực xử lý lượng dữ liệu dồn sau khi backend phục hồi.

### 8.4. Phản hồi thành công một phần

Một export response có thể cho biết request được xử lý một phần, ví dụ một số span, metric data point hoặc log record bị từ chối. Vì thế, HTTP status hoặc trạng thái RPC thành công không phải lúc nào cũng chứng minh mọi record đều được lưu.

Khi điều tra, cần kiểm tra partial success response, log của Collector, exporter metrics và thống kê phía backend. Nếu chỉ kiểm tra trạng thái kết nối, nhóm có thể bỏ sót dữ liệu bị loại bỏ do schema, giới hạn hoặc thuộc tính không hợp lệ.

## 9. Bảo mật tại ranh giới truyền dữ liệu

Telemetry có thể chứa URL, tên operation, thuộc tính nghiệp vụ, exception message và thông tin định danh. Những dữ liệu này có thể nhạy cảm dù không phải payload request đầy đủ.

- **Mã hóa khi truyền:** dùng TLS giữa ứng dụng và Collector, cũng như giữa Collector và backend khi dữ liệu đi qua mạng không tin cậy.
- **Xác thực và phân quyền:** giới hạn thành phần nào được phép gửi telemetry vào receiver và exporter nào được phép ghi dữ liệu vào backend.
- **Quản lý bí mật:** lấy token và chứng thư từ secret manager hoặc cơ chế secret của nền tảng; giới hạn quyền đọc và xoay vòng định kỳ.
- **Giảm thiểu dữ liệu:** không ghi password, access token, session cookie hoặc dữ liệu cá nhân không cần thiết vào span, metric attributes, logs hay baggage.
- **Lọc tại ranh giới phù hợp:** dùng processor hoặc chính sách instrumentation để xóa, che hoặc chuẩn hóa dữ liệu trước khi rời khỏi vùng tin cậy.
- **Giới hạn mạng:** chỉ mở cổng OTLP cho workload cần thiết; không để receiver không xác thực có thể bị truy cập công khai.

TLS bảo vệ dữ liệu trên đường truyền nhưng không tự loại bỏ dữ liệu nhạy cảm khỏi telemetry. Việc lọc và kiểm soát quyền truy cập vẫn cần thiết ở Collector lẫn backend.

## 10. Các lỗi thường gặp khi tích hợp OTLP

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Connection refused | Collector chưa lắng nghe, sai cổng hoặc Service chưa sẵn sàng | Kiểm tra receiver, port mapping và địa chỉ service |
| DNS lookup failure | Tên service không phân giải được trong namespace hoặc network hiện tại | Kiểm tra DNS, namespace và endpoint |
| gRPC unavailable | Proxy không hỗ trợ HTTP/2, TLS sai hoặc endpoint gRPC không đúng | Kiểm tra HTTP/2, chứng thư và receiver gRPC |
| HTTP 404 | Đường dẫn signal không đúng hoặc endpoint bị ghép path sai | Kiểm tra base endpoint và `/v1/traces`, `/v1/metrics`, `/v1/logs` |
| HTTP 401/403 | Thiếu hoặc sai thông tin xác thực, không đủ quyền ghi | Kiểm tra header, token scope và auth extension |
| TLS handshake failure | CA không tin cậy, chứng thư hết hạn hoặc hostname không khớp | Kiểm tra certificate chain và SAN |
| Export timeout | Backend chậm, mạng nghẽn, batch quá lớn hoặc timeout quá ngắn | Kiểm tra latency, queue, batch và giới hạn payload |
| Dữ liệu chỉ đến một signal | Pipeline chưa khai báo signal tương ứng hoặc SDK chưa bật exporter | Kiểm tra pipeline traces, metrics, logs và cấu hình SDK |
| Thiếu một phần record | Backend từ chối dữ liệu, partial success hoặc giới hạn cardinality/ingest | Kiểm tra response, Collector logs và backend ingest metrics |

Khi debug, hãy kiểm tra lần lượt từ nguồn đến đích: SDK có tạo dữ liệu không, exporter có gửi request không, receiver có nhận không, pipeline có xử lý không và exporter cuối có gửi thành công không. Cách kiểm tra theo ranh giới giúp xác định lỗi nằm ở cấu hình, mạng, giao thức hay backend.

## 11. Kiểm thử đường truyền từ đầu đến cuối

Một bài kiểm thử thực tế nên tạo được cả ba signal và chứng minh chúng đi qua đúng các ranh giới:

1. Khởi chạy ứng dụng Spring Boot với service name và endpoint OTLP rõ ràng.
2. Gửi một request nghiệp vụ có thể nhận diện trong môi trường thử nghiệm.
3. Xác nhận instrumentation tạo span và trace ID hợp lệ.
4. Kiểm tra Collector nhận traces, metrics và logs; theo dõi receiver và exporter metrics.
5. Kiểm tra backend lưu được dữ liệu, giữ resource attributes quan trọng và cho phép truy vấn.
6. Tạo tình huống lỗi có kiểm soát để kiểm tra exception, status và log correlation.
7. Mô phỏng gián đoạn backend trong thời gian ngắn để quan sát retry, queue, timeout và cảnh báo.
8. Xác minh context propagation riêng qua HTTP hoặc messaging để bảo đảm các span thuộc cùng trace.

Trong môi trường phát triển, có thể dùng exporter debug của Collector để xem dữ liệu nhận được. Đây là cách xác minh nhanh payload và attributes; nó không thay thế kiểm thử backend thật, TLS, xác thực hoặc tải thực tế.

## 12. Checklist thiết kế ranh giới OTLP

- [ ] Đã chọn OTLP/gRPC hoặc OTLP/HTTP dựa trên khả năng tương thích của các thành phần.
- [ ] Endpoint và cổng của ứng dụng, Collector và backend được khai báo rõ ràng.
- [ ] SDK gửi đủ traces, metrics và logs theo cấu hình mong muốn.
- [ ] Resource attributes và instrumentation scope có giá trị nhất quán.
- [ ] Đã phân biệt OTLP export với W3C context propagation.
- [ ] Collector có receiver, pipeline và exporter cho từng signal cần thiết.
- [ ] Batching, timeout, retry, queue và memory limit phù hợp với tải.
- [ ] Đã xử lý partial success và có cách phát hiện record bị từ chối.
- [ ] TLS, xác thực, secret và chính sách lọc dữ liệu được cấu hình ở các ranh giới cần thiết.
- [ ] Có kiểm thử end-to-end và giám sát chính Collector.

## 13. Kết luận

OTLP tạo ra hợp đồng truyền dữ liệu chung cho traces, metrics và logs. OTLP/gRPC và OTLP/HTTP cung cấp hai cách vận chuyển phổ biến; OpenTelemetry SDK đóng gói và export telemetry, còn Collector tiếp nhận, xử lý và chuyển tiếp dữ liệu đến backend.

Độ tin cậy của hệ thống phụ thuộc vào toàn bộ đường đi, từ instrumentation và cấu hình exporter đến mạng, queue, pipeline Collector và khả năng ingest của backend. Khi xác định rõ trách nhiệm ở từng ranh giới, nhóm phát triển có thể cấu hình, bảo mật, kiểm thử và chẩn đoán luồng telemetry một cách có hệ thống.
