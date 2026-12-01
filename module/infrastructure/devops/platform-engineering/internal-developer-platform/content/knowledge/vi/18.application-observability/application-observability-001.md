# Cung cấp cấu hình log, chỉ số và dấu vết phân tán theo mặc định

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Một dịch vụ mới cần có khả năng quan sát ngay từ lần triển khai đầu tiên. Nếu mỗi nhóm phải tự chọn thư viện logging, tự đặt tên metric, tự cấu hình trace exporter và tự tạo dashboard, kết quả thường không đồng nhất, khó hỗ trợ và dễ bỏ sót tín hiệu quan trọng.

Observability by default đưa cấu hình log, metric và distributed trace vào golden path, project template và runtime platform. Khi lập trình viên tạo dịch vụ từ template, các thư viện và cấu hình cần thiết đã có sẵn; khi triển khai, workload tự gửi telemetry tới collector theo chuẩn của tổ chức; service catalog và portal cung cấp liên kết tới dashboard, log và trace phù hợp. Nhóm phát triển vẫn có thể bổ sung tín hiệu riêng, nhưng những thông tin cơ bản về service identity, environment, version và trace context được chuẩn hóa từ đầu.

Mục tiêu là giúp người vận hành trả lời ba câu hỏi: hệ thống đang hoạt động ra sao, điều gì đã xảy ra và request đã đi qua những thành phần nào. Log cung cấp sự kiện chi tiết, metric cho thấy xu hướng và mức độ ảnh hưởng, còn trace thể hiện đường đi của một request qua các service. Khi ba loại tín hiệu được liên kết, nhóm có thể điều tra sự cố nhanh hơn và đo chất lượng dịch vụ theo hành trình người dùng.

## 1. Observability by default là gì?

Observability là khả năng suy luận trạng thái nội bộ của một hệ thống từ các tín hiệu mà hệ thống phát ra. Với ứng dụng phân tán, những tín hiệu thường dùng gồm:

- **Logs:** bản ghi sự kiện theo thời điểm, có nội dung và thuộc tính mô tả điều gì đã xảy ra.
- **Metrics:** chuỗi số liệu được tổng hợp theo thời gian, dùng để theo dõi xu hướng, tải, lỗi, độ trễ và mức sử dụng tài nguyên.
- **Traces:** dấu vết của một request hoặc transaction đi qua nhiều thành phần, gồm các span mô tả từng bước và quan hệ thời gian.
- **Profiles:** dữ liệu về cách chương trình sử dụng CPU, bộ nhớ hoặc thời gian thực thi; có thể bổ sung khi cần điều tra hiệu năng sâu.
- **Events:** sự kiện có ý nghĩa vận hành như deployment, scale, policy change hoặc incident.

Trong phạm vi bài này, trọng tâm là ba tín hiệu nền tảng: log, metric và trace. Observability by default nghĩa là IDP cung cấp sẵn cách phát sinh, thu thập, định danh, bảo vệ và truy cập các tín hiệu đó ngay khi một dịch vụ được tạo.

Đây là một năng lực sản phẩm của nền tảng, không chỉ là cài một agent. Năng lực đó bao gồm:

1. Chuẩn metadata để nhận diện service và môi trường.
2. Thư viện hoặc API instrumentation phù hợp với ngôn ngữ.
3. Cấu hình mặc định cho log, metric và trace.
4. Cơ chế truyền telemetry tới collector.
5. Pipeline lọc, xử lý, định tuyến và xuất dữ liệu.
6. Dashboard, alert và runbook cơ bản.
7. Quyền truy cập, retention và kiểm soát dữ liệu nhạy cảm.
8. Hướng dẫn để nhóm phát triển mở rộng hoặc điều chỉnh cấu hình.

## 2. Vì sao cần chuẩn hóa từ template và runtime?

Nếu observability chỉ được bổ sung sau khi ứng dụng đã vận hành, nhóm thường phải thay đổi mã nguồn, pipeline và hạ tầng trong lúc đang xử lý sự cố. Một số dịch vụ có log nhưng thiếu service identity; dịch vụ khác có metric nhưng tên và label khác nhau; trace bị đứt khi request đi qua message queue hoặc một HTTP client chưa truyền context.

Những khác biệt này gây ra nhiều vấn đề:

- Không thể tìm log của một service bằng cùng một bộ lọc ở mọi môi trường.
- Dashboard không thể tái sử dụng vì mỗi nhóm đặt tên metric khác nhau.
- Trace không nối được giữa gateway, API và worker.
- Alert khó so sánh vì đơn vị, nhãn và ngưỡng không nhất quán.
- Log chứa thông tin nhạy cảm hoặc quá nhiều dữ liệu không cần thiết.
- Đội nền tảng phải hỗ trợ nhiều agent, exporter và định dạng riêng.
- Khi tạo service mới, lập trình viên phải tự tìm hiểu toàn bộ hệ thống telemetry.

Golden path có thể giải quyết phần lớn vấn đề bằng một baseline được kiểm thử. Template thêm thư viện và cấu hình; pipeline kiểm tra các trường metadata; runtime platform cung cấp collector và endpoint; service catalog liên kết dịch vụ với dữ liệu quan sát. Khi đó, một dịch vụ mới có log, metric và trace cơ bản trước khi đi vào production.

Chuẩn hóa không có nghĩa mọi ứng dụng phải phát ra cùng nội dung log hoặc cùng metric nghiệp vụ. Nền tảng chuẩn hóa identity, schema, transport, bảo mật và các tín hiệu vận hành chung; nhóm phát triển định nghĩa những tín hiệu đặc thù của nghiệp vụ.

## 3. Thiết kế metadata chung cho mọi tín hiệu

Log, metric và trace cần có một tập metadata nhất quán để có thể liên kết và lọc. Một số thuộc tính quan trọng:

| Thuộc tính | Ví dụ | Mục đích |
|---|---|---|
| service.name | orders-api | Định danh service |
| service.namespace | commerce | Nhóm dịch vụ hoặc miền nghiệp vụ |
| service.version | 2.8.1 | Phân biệt phiên bản đang chạy |
| deployment.environment.name | production | Phân biệt môi trường |
| service.instance.id | pod UID hoặc instance ID | Nhận diện instance cụ thể |
| cloud.region | region-a | Xác định vùng triển khai |
| k8s.cluster.name | cluster-prod-a | Xác định cluster |
| k8s.namespace.name | commerce-prod | Xác định namespace |
| team/owner | team-commerce | Định tuyến hỗ trợ theo quyền |
| trace_id | định danh trace | Liên kết log với trace |
| span_id | định danh span | Xác định bước phát sinh log |

Tên thuộc tính cụ thể cần tuân theo schema telemetry được tổ chức chọn, chẳng hạn OpenTelemetry semantic conventions. Không nên để từng nhóm tự tạo nhiều tên tương đương như service, app, application_name và serviceName cho cùng một ý nghĩa.

### Phân biệt resource attributes và thuộc tính của sự kiện

Resource attributes mô tả thực thể phát telemetry, ví dụ service name, version, môi trường và cluster. Chúng thường lặp lại trên nhiều log, metric và span. Thuộc tính sự kiện mô tả một lần xảy ra cụ thể, ví dụ HTTP method, route, status code hoặc error type.

Không nên đưa những giá trị thay đổi theo từng request vào resource attributes. User ID, order ID hoặc request ID là thuộc tính sự kiện hoặc dữ liệu liên kết có kiểm soát, không phải identity của service.

### Dùng định danh ổn định

service.name nên ổn định giữa các lần triển khai và không chứa pod name hoặc IP. service.version nên xác định phiên bản ứng dụng hoặc artifact; deployment.environment.name xác định môi trường. service.instance.id có thể thay đổi khi workload được tạo lại.

Các trường này giúp trả lời những câu hỏi như: lỗi có bắt đầu sau khi triển khai version mới không, chỉ xảy ra ở một region hay mọi instance, và service nào là owner của trace đang điều tra.

## 4. Chuẩn hóa log có cấu trúc

Log có cấu trúc (structured logging) ghi sự kiện dưới dạng các trường có kiểu dữ liệu rõ ràng, thường là JSON. Công cụ có thể lọc theo service, severity, trace ID, error type hoặc môi trường mà không phải phân tích một chuỗi văn bản tự do.

Ví dụ log có cấu trúc:

~~~json
{
  "timestamp": "2026-12-01T09:42:18.321Z",
  "severity": "ERROR",
  "body": "Payment provider request failed",
  "service.name": "orders-api",
  "service.version": "2.8.1",
  "deployment.environment.name": "staging",
  "event.name": "payment.provider.request",
  "error.type": "TimeoutError",
  "http.request.method": "POST",
  "http.response.status_code": 504,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7"
}
~~~

Đây là ví dụ minh họa schema. Tên trường và định dạng thực tế nên thống nhất với collector và backend log. Timestamp nên có timezone rõ ràng, thường chuẩn hóa về UTC; severity cần có quy tắc ánh xạ nhất quán.

### Quy ước severity

Có thể dùng các mức phổ biến:

- **TRACE/DEBUG:** thông tin chi tiết phục vụ phát triển hoặc điều tra, thường không bật rộng ở production.
- **INFO:** sự kiện vận hành bình thường có giá trị theo dõi.
- **WARN:** tình huống bất thường nhưng chưa làm tác vụ thất bại.
- **ERROR:** một thao tác hoặc request thất bại cần điều tra.
- **FATAL/CRITICAL:** tiến trình hoặc thành phần không thể tiếp tục hoạt động bình thường.

Không nên ghi mọi lỗi ở mức ERROR nếu đó là kết quả nghiệp vụ dự kiến, chẳng hạn request bị từ chối do validation. Cần định nghĩa cách ghi lỗi theo ngữ cảnh để alert không bị nhiễu.

### Ghi sự kiện có ý nghĩa

Một log tốt giúp người đọc biết sự kiện nào xảy ra, với đối tượng nào và kết quả ra sao. Tránh các thông điệp chung chung như “something went wrong” hoặc “request failed”. Nên bổ sung event name, error type, operation và các thuộc tính kỹ thuật cần thiết.

Không ghi toàn bộ request/response body theo mặc định. Payload có thể chứa dữ liệu cá nhân, token, thông tin thanh toán hoặc bí mật nghiệp vụ. Nếu cần chẩn đoán, chỉ ghi trường đã được phê duyệt, đã loại bỏ dữ liệu nhạy cảm và có mục đích rõ.

## 5. Quy tắc log để tránh nhiễu và rò rỉ dữ liệu

Nhiều log không đồng nghĩa với khả năng quan sát tốt. Log quá chi tiết làm tăng chi phí lưu trữ, khó tìm sự kiện quan trọng và có thể làm lộ thông tin.

Các nguyên tắc:

- Ghi log ở ranh giới nghiệp vụ hoặc kỹ thuật có ý nghĩa.
- Dùng severity phù hợp với tác động.
- Không ghi password, access token, API key, private key, session cookie hoặc secret.
- Che hoặc loại bỏ dữ liệu cá nhân và payload nhạy cảm theo policy.
- Không ghi cùng một lỗi ở nhiều lớp mà không thêm thông tin mới.
- Tránh log trong vòng lặp tần suất cao nếu không có sampling hoặc rate limit.
- Gắn trace_id và span_id khi có trace context.
- Đưa thông tin lỗi vào trường riêng, không chỉ nối vào message.
- Dùng timestamp và event name nhất quán.
- Xác định retention theo loại log và mức độ nhạy cảm.

Với lỗi có stack trace, nên giữ stack trace đã được làm sạch và giới hạn kích thước. Một lỗi lặp hàng nghìn lần có thể được tổng hợp hoặc rate-limit, nhưng cần giữ bộ đếm và dấu hiệu cho biết sự kiện đã bị giới hạn để người vận hành không hiểu nhầm là lỗi không còn xảy ra.

## 6. Cấu hình metric phục vụ vận hành

Metric là số liệu được thu thập theo thời gian. Chúng giúp quan sát xu hướng, phát hiện bất thường và đánh giá service có đáp ứng mục tiêu hay không.

Các loại metric thường dùng:

- **Counter:** số lượng sự kiện tăng dần, ví dụ tổng request hoặc số lỗi.
- **Gauge:** giá trị có thể tăng/giảm, ví dụ số kết nối đang mở hoặc queue depth.
- **Histogram:** phân bố của một đại lượng, ví dụ request duration hoặc payload size.
- **UpDownCounter:** số lượng có thể tăng hoặc giảm theo sự kiện, tùy thư viện và mô hình metric.

Những metric nền tảng thường gồm:

| Nhóm | Metric gợi ý | Câu hỏi |
|---|---|---|
| Traffic | Request count, messages consumed | Có bao nhiêu công việc đang đi qua service? |
| Errors | Request failures, exception count | Tỷ lệ lỗi và loại lỗi nào đang tăng? |
| Duration | Request latency histogram | Người dùng phải chờ bao lâu? |
| Saturation | CPU, memory, connection pool, queue depth | Tài nguyên có gần giới hạn không? |
| Runtime | Thread count, GC pause, event loop lag | Runtime có dấu hiệu nghẽn không? |
| Dependency | DB query duration, outbound request failures | Thành phần phụ thuộc có ảnh hưởng không? |
| Queue | Consumer lag, retry count, dead-letter count | Công việc bất đồng bộ có bị tồn đọng không? |

### RED và USE

Với service xử lý request, mô hình RED thường hữu ích:

- **Rate:** số request trong một đơn vị thời gian.
- **Errors:** số hoặc tỷ lệ request thất bại.
- **Duration:** phân bố thời gian xử lý request.

Với tài nguyên và hạ tầng, USE giúp quan sát:

- **Utilization:** mức sử dụng tài nguyên.
- **Saturation:** mức hàng đợi hoặc áp lực vượt năng lực.
- **Errors:** lỗi của tài nguyên.

Các mô hình này là khung khởi đầu. Không phải metric nào cũng cần được tạo cho mọi service. Nên chọn tín hiệu gắn với kiến trúc và hành trình thực tế.

### Định nghĩa đơn vị và ý nghĩa

Tên metric cần thể hiện đơn vị hoặc tuân theo quy ước đặt tên. Duration nên dùng đơn vị thống nhất, thường là giây ở dạng histogram; byte nên dùng đơn vị byte; tỷ lệ nên được tính nhất quán. Không nên ghi metric tên request_time mà một service tính millisecond, service khác tính second.

## 7. Kiểm soát cardinality của metric

Cardinality là số lượng tổ hợp giá trị label khác nhau của một metric. Nếu label chứa user ID, order ID, request ID hoặc URL path chưa chuẩn hóa, số chuỗi thời gian có thể tăng rất lớn.

Ví dụ, metric có label service, method và status code thường có cardinality giới hạn. Nếu thêm customer_id hoặc full URL có ID động, số chuỗi thời gian có thể tăng theo số người dùng và request.

Nên ưu tiên label có tập giá trị hữu hạn và có ý nghĩa vận hành:

- service.name
- deployment.environment.name
- http.request.method
- http.response.status_code hoặc nhóm status
- route template đã chuẩn hóa
- region
- dependency name đã được kiểm soát

Tránh label không giới hạn như:

- user_id
- email
- order_id
- raw request path có ID động
- exception message
- trace_id hoặc span_id
- query string đầy đủ

Trace ID và span ID thuộc về trace/log correlation, không phải metric label. Nếu cần phân tích theo một đối tượng cá nhân hoặc giao dịch, nên truy vấn log/trace có quyền kiểm soát thay vì tạo một chuỗi thời gian cho từng ID.

IDP có thể cung cấp metric linting hoặc kiểm tra schema trong CI để phát hiện label không được phép. Collector cũng có thể giới hạn hoặc loại bỏ thuộc tính theo policy, nhưng nên sửa nguồn instrumentation trước khi dữ liệu cardinality cao được phát ra rộng rãi.

## 8. Thiết kế distributed tracing

Distributed trace mô tả đường đi của một request qua nhiều thành phần. Một trace gồm các span; mỗi span đại diện cho một thao tác hoặc đoạn công việc, có thời gian bắt đầu/kết thúc, parent relationship và attributes.

Ví dụ một request tạo đơn hàng có thể đi qua:

1. API gateway nhận HTTP request.
2. orders-api xác thực và kiểm tra dữ liệu.
3. orders-api gọi inventory service.
4. orders-api ghi database.
5. orders-api gửi message tới queue.
6. payment-worker nhận message và gọi payment provider.

Trace giúp xác định thời gian nằm ở gateway, service, database hay dependency bên ngoài. Nó cũng giúp nhìn thấy lỗi ở một span cụ thể mà log của từng service có thể không thể hiện đầy đủ mối liên hệ.

### Trace ID và Span ID

Trace ID định danh toàn bộ trace; span ID định danh một thao tác trong trace. Span con tham chiếu span cha để thể hiện cấu trúc. Khi log được phát trong context của span, log có thể mang trace_id và span_id để người vận hành mở trực tiếp trace tương ứng.

Không nên tự sinh một trace ID mới ở mọi service nếu request đã có context hợp lệ. Việc tạo trace mới tại mỗi ranh giới sẽ làm trace bị đứt thành nhiều phần độc lập.

### Span attributes và events

Span nên có thuộc tính mô tả thao tác, chẳng hạn HTTP method, route, status code, database system hoặc messaging destination. Span event có thể ghi một sự kiện xảy ra trong span, như retry hoặc exception.

Không đưa nội dung nhạy cảm vào span attributes. Trace backend có thể được nhiều người truy cập để điều tra; việc đưa payload, token hoặc dữ liệu cá nhân vào span làm tăng rủi ro và dung lượng.

## 9. Truyền trace context xuyên qua các service

Để nối các span giữa service, context cần được truyền qua ranh giới giao tiếp. Với HTTP, W3C Trace Context thường dùng header traceparent và có thể có tracestate. Với gRPC hoặc message broker, context được truyền qua metadata hoặc message headers theo convention phù hợp.

Một luồng HTTP:

~~~text
Client
  |
  | traceparent
  v
API Gateway
  |
  | traceparent
  v
orders-api
  |
  | traceparent
  v
inventory-service
~~~

Khi gửi message bất đồng bộ, producer cần inject trace context vào message metadata; consumer extract context khi nhận. Với fan-out, batch hoặc workflow dài, quan hệ span có thể phức tạp hơn quan hệ cha-con trực tiếp. Có thể dùng span links để liên kết một span với nhiều context liên quan.

Cần kiểm tra cả thư viện HTTP client, server framework, gRPC interceptor và message middleware. Nếu một thư viện không truyền context, trace có thể dừng tại ranh giới đó. Golden path nên cấu hình instrumentation và cung cấp ví dụ cho các kiểu giao tiếp mà tổ chức sử dụng.

### Không tin cậy context từ nguồn không xác định

Trace context là dữ liệu truyền qua request. Với traffic từ bên ngoài, không nên cho phép người gọi tùy ý tạo baggage hoặc thuộc tính có thể ảnh hưởng chi phí, bảo mật hoặc routing. Gateway có thể xác thực, lọc hoặc khởi tạo context mới theo trust boundary. Baggage chỉ nên chứa metadata nhỏ, không nhạy cảm và được giới hạn.

## 10. Sử dụng OpenTelemetry làm chuẩn tích hợp

OpenTelemetry (OTel) cung cấp API, SDK, semantic conventions và collector để phát và xử lý telemetry. Một IDP có thể chọn OTel làm chuẩn tích hợp nhằm giảm phụ thuộc vào một backend quan sát cụ thể.

Các thành phần chính:

- **API:** giao diện instrumentation mà ứng dụng gọi.
- **SDK:** triển khai sampling, processor, exporter và cấu hình runtime.
- **Instrumentation libraries:** tích hợp tự động hoặc bán tự động với framework, HTTP client, database và messaging.
- **Collector:** nhận, xử lý và chuyển tiếp telemetry.
- **Exporter:** gửi dữ liệu tới backend hoặc hệ thống quan sát đích.

Ứng dụng nên dùng API/SDK và cấu hình được tổ chức hỗ trợ. Collector giúp tách ứng dụng khỏi địa chỉ backend, credential và routing cụ thể. Khi thay đổi backend, đội nền tảng có thể điều chỉnh exporter hoặc pipeline mà không cần sửa từng ứng dụng, miễn là contract telemetry được giữ tương thích.

### Mô hình triển khai Collector

Có thể triển khai collector theo hai mô hình phổ biến:

- **Agent/sidecar hoặc DaemonSet:** nhận telemetry gần workload, hỗ trợ enrich metadata và giảm việc mỗi ứng dụng gọi trực tiếp backend.
- **Gateway collector:** tập trung xử lý, lọc, tail sampling, định tuyến và export telemetry.

Một kiến trúc có thể kết hợp agent ở node/cluster với gateway collector tập trung. Cần đánh giá failure domain, throughput, network, resource overhead và yêu cầu bảo vệ dữ liệu.

~~~mermaid
flowchart LR
    APP[Application SDK and Instrumentation] --> AGENT[Node or Sidecar Collector]
    AGENT --> GATEWAY[Telemetry Gateway]
    GATEWAY --> PROC[Filter, Enrich, Sample, Batch]
    PROC --> LOGS[Log Backend]
    PROC --> METRICS[Metrics Backend]
    PROC --> TRACES[Trace Backend]
    CATALOG[Service Catalog Metadata] --> GATEWAY
    PORTAL[IDP Portal] --> LOGS
    PORTAL --> METRICS
    PORTAL --> TRACES
~~~

Sơ đồ thể hiện mô hình khái niệm. Kiến trúc triển khai thực tế có thể dùng collector riêng cho từng tín hiệu hoặc một pipeline chung, tùy backend và quy mô.

## 11. Cấu hình mặc định trong project template

Project template nên cung cấp một baseline hoạt động được mà không yêu cầu lập trình viên tự cấu hình mọi thành phần. Tùy ngôn ngữ và runtime, template có thể tạo:

- Dependency hoặc package cho OTel SDK.
- Auto-instrumentation cho framework được hỗ trợ.
- Cấu hình structured logging.
- Middleware ghi request duration, status và trace context.
- Metric cơ bản cho HTTP, database client và runtime.
- Health/readiness endpoint.
- Cấu hình OTLP exporter tới collector nội bộ.
- Resource attributes lấy từ service metadata và môi trường.
- Ví dụ custom span, metric và log.
- Kiểm tra CI để xác minh metadata và cấu hình telemetry.

Một cấu hình biến môi trường minh họa:

~~~text
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=staging,service.version=2.8.1
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector.observability.svc:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_PROPAGATORS=tracecontext,baggage
~~~

Các giá trị cần được cấp theo môi trường từ runtime platform hoặc deployment system. Không nên hard-code endpoint production, token hoặc credential vào repository. Nếu collector dùng TLS hoặc xác thực, secret cần được cấp qua secret manager hoặc workload identity.

### Cấu hình phải có khả năng override có kiểm soát

Giá trị mặc định nên phù hợp với phần lớn service, nhưng không phải ứng dụng nào cũng có cùng traffic hoặc yêu cầu retention. IDP có thể cho phép nhóm chọn profile như standard, high-throughput hoặc sensitive-data, với các giới hạn và giải thích rõ.

Không nên để mỗi nhóm tùy chỉnh hoàn toàn không kiểm soát sampling, log level hoặc exporter. Các thay đổi có thể làm tăng chi phí, mất dữ liệu điều tra hoặc gửi telemetry ra ngoài trust boundary. Cấu hình override cần được xác thực theo policy.

## 12. Cung cấp cấu hình Collector dùng chung

Collector có thể nhận OTLP qua gRPC hoặc HTTP, enrich metadata, lọc dữ liệu, batch và export tới backend. Một cấu hình minh họa:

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
    send_batch_size: 1024

exporters:
  otlp:
    endpoint: telemetry-gateway.internal:4317
    tls:
      insecure: false

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
~~~

Đây là cấu hình khái niệm cần điều chỉnh theo phiên bản Collector, exporter và môi trường triển khai. Trong production cần bổ sung xác thực, TLS trust, retry/queue phù hợp, health check, resource limits, filter, redaction và giám sát chính collector.

Collector là thành phần vận hành quan trọng. Nếu collector ngừng hoạt động, ứng dụng không nên bị treo chỉ vì không gửi được telemetry. Exporter cần timeout và queue có giới hạn; collector cần metric riêng về dropped data, queue size, export failure và memory pressure.

## 13. Sampling và quản lý chi phí trace

Trace có thể phát sinh nhiều span, đặc biệt ở hệ thống có traffic lớn hoặc fan-out. Gửi toàn bộ trace có thể tốn dung lượng và chi phí. Sampling chọn một phần trace để lưu.

Các cách thường gặp:

- **Head sampling:** quyết định ở đầu trace, trước khi biết toàn bộ kết quả. Cách này đơn giản và giảm lượng dữ liệu sớm.
- **Parent-based sampling:** span con tuân theo quyết định sampling của context cha để giữ trace nhất quán.
- **Tail sampling:** quyết định sau khi collector nhận đủ hoặc gần đủ trace, có thể ưu tiên trace lỗi hoặc chậm. Cách này cần buffer và tài nguyên collector.
- **Rate limiting:** giới hạn số trace hoặc span được giữ trong một khoảng thời gian.

Sampling cần giữ tính nhất quán xuyên service. Nếu mỗi service tự quyết định độc lập, trace có thể bị thiếu span. Với tail sampling, cần bảo đảm các span của cùng trace được định tuyến tới cùng collector hoặc cùng nhóm xử lý phù hợp.

Một chính sách có thể ưu tiên:

- Trace có lỗi hoặc exception.
- Trace vượt latency threshold.
- Trace liên quan tới service critical.
- Trace thuộc canary hoặc rollout mới.
- Một tỷ lệ baseline của traffic bình thường.

Không nên dựa vào sampling để thay thế log và metric. Metric vẫn cần phản ánh toàn bộ traffic theo cách tổng hợp; log quan trọng cần được quản lý riêng theo policy. Sampling có thể làm mất một số trace cụ thể, vì vậy giao diện nên hiển thị sampling status hoặc giới hạn dữ liệu khi cần.

## 14. Bảo mật và quyền riêng tư của telemetry

Telemetry có thể chứa thông tin nhạy cảm. Log có thể chứa payload hoặc email; span attributes có thể chứa URL với query string; metric label có thể vô tình chứa user ID. Dữ liệu quan sát cần được quản lý như một tập dữ liệu có phân loại và quyền truy cập.

Các nguyên tắc:

- Không ghi secret, token, mật khẩu, private key hoặc session cookie.
- Không đưa payload nghiệp vụ nhạy cảm vào log hoặc span mặc định.
- Loại bỏ hoặc che dữ liệu cá nhân theo policy.
- Chỉ thu thập thuộc tính cần cho vận hành và chẩn đoán.
- Áp dụng RBAC theo team, service, environment và data classification.
- Mã hóa dữ liệu khi truyền và khi lưu.
- Giới hạn quyền truy vấn, export và chia sẻ dashboard.
- Ghi audit cho truy cập dữ liệu quan sát nhạy cảm.
- Thiết lập retention và deletion theo loại tín hiệu.
- Kiểm tra dữ liệu trước khi gửi qua ranh giới mạng hoặc nhà cung cấp bên ngoài.

Collector có thể thực hiện redaction hoặc filter như một lớp bảo vệ bổ sung, nhưng không nên xem đó là lý do để ứng dụng phát dữ liệu nhạy cảm. Tốt nhất là ngăn dữ liệu không cần thiết ngay tại nguồn. Cần kiểm tra cả log, trace, metric labels, baggage và exception message.

## 15. Retention và phân tầng lưu trữ

Log, metric và trace có đặc điểm sử dụng khác nhau. Log có thể cần giữ lâu hơn cho điều tra; trace thường có dung lượng lớn và có thể dùng retention ngắn hơn; metric đã tổng hợp có thể lưu lâu để phân tích xu hướng.

Chính sách nên xét:

- Mục đích sử dụng và mức độ quan trọng.
- Data classification và yêu cầu tuân thủ.
- Tần suất truy vấn và thời gian điều tra thông thường.
- Chi phí ingest, index, storage và query.
- Khả năng archive hoặc downsample.
- Yêu cầu xóa và legal hold.

Có thể phân tầng:

| Tín hiệu | Lưu trữ gần (hot) | Lưu trữ dài hạn |
|---|---|---|
| Logs | Sự kiện gần đây để điều tra nhanh | Archive theo policy hoặc chỉ giữ nhóm log cần thiết |
| Metrics | Độ phân giải cao cho vận hành hiện tại | Downsample để phân tích xu hướng |
| Traces | Trace chi tiết gần đây hoặc được ưu tiên | Chỉ giữ theo nhu cầu và sampling policy |
| Audit events | Truy vấn theo quy trình kiểm soát | Lưu giữ theo yêu cầu kiểm toán |

Không nên đặt một retention period chung cho mọi service nếu mức độ nhạy cảm và yêu cầu khác nhau. IDP có thể cung cấp profile mặc định, nhưng cần hiển thị thời hạn và quyền truy cập cho owner.

## 16. Dashboard và alert mặc định

Một dịch vụ mới nên có dashboard cơ bản để owner nhìn thấy tình trạng vận hành mà không phải tự xây dựng từ đầu. Dashboard mặc định có thể gồm:

- Request rate, error rate và latency percentiles.
- CPU, memory, restart và saturation.
- Dependency latency và error rate.
- Queue depth, consumer lag và retry nếu có xử lý bất đồng bộ.
- Deployment version và thời điểm rollout.
- Availability hoặc SLI liên quan.
- Collector/exporter health và tình trạng telemetry.

Alert mặc định nên tập trung vào triệu chứng ảnh hưởng người dùng hoặc nguy cơ mất khả năng vận hành. Ví dụ, tỷ lệ lỗi tăng kéo dài, latency vượt ngưỡng, queue lag tăng liên tục hoặc workload không ready. Alert theo CPU cao đơn lẻ có thể gây nhiễu nếu không liên hệ với saturation và ảnh hưởng dịch vụ.

### SLI và SLO

Service Level Indicator (SLI) là phép đo chất lượng thực tế, chẳng hạn tỷ lệ request thành công hoặc latency dưới một ngưỡng. Service Level Objective (SLO) là mục tiêu cho SLI trong một cửa sổ thời gian.

IDP có thể cung cấp mẫu SLI/SLO theo loại service, nhưng owner cần xác nhận mục tiêu phù hợp với hành trình nghiệp vụ. Không nên tự đặt cùng một SLO cho API đồng bộ, worker nền và batch job nếu yêu cầu khác nhau.

Alert nên gắn với SLO hoặc error budget khi có thể, đồng thời có runbook và owner. Một alert không có người chịu trách nhiệm hoặc không có hành động đề xuất thường chỉ tạo thêm nhiễu.

## 17. Liên kết log, metric và trace trong portal

Portal nên giúp người dùng đi từ một tín hiệu sang tín hiệu liên quan. Ví dụ, từ dashboard thấy latency tăng, người dùng có thể mở trace chậm; từ trace có thể mở log của span; từ log có thể xem deployment version và service owner.

Các liên kết cần dùng cùng service identity, environment, version và thời gian. Nếu log có trace_id, portal có thể mở trace tương ứng. Nếu trace cho thấy span gọi database chậm, dashboard dependency có thể mở với cùng khoảng thời gian.

Một trang service catalog có thể hiển thị:

- Dashboard tổng quan của service.
- Log explorer đã lọc theo service và môi trường.
- Trace search theo trace ID hoặc thời gian.
- Deployment history và version hiện tại.
- Runbook cho alert quan trọng.
- Owner và kênh hỗ trợ.

Không nên tạo URL bằng cách nối tham số tùy tiện ở từng màn hình. Dùng adapter hoặc URL builder chung để bảo đảm encoding, quyền, bộ lọc và phiên bản tích hợp. Không đưa token hoặc payload nhạy cảm vào URL.

## 18. Kiểm tra telemetry trong CI/CD và sau triển khai

Observability mặc định cần được kiểm tra như một phần của chất lượng dịch vụ. Pipeline có thể xác minh:

- Service identity và environment attributes có được cấu hình không.
- Log output tuân theo structured schema.
- Các endpoint hoặc exporter cần thiết được cấu hình.
- Instrumentation không phát ra secret hoặc trường bị cấm trong test.
- Metric có tên, đơn vị và label hợp lệ.
- Trace context được truyền qua các ranh giới chính.
- Health/readiness endpoint hoạt động.
- Dashboard và alert được đăng ký hoặc sinh từ template.

Sau triển khai, có thể chạy smoke test tạo một request mẫu và xác minh log, metric hoặc trace xuất hiện trong hệ thống quan sát. Cần có timeout và cách phân biệt telemetry chưa tới do pipeline delay với instrumentation bị lỗi.

Không nên làm pipeline production phụ thuộc vào việc backend quan sát luôn sẵn sàng nếu mục tiêu kiểm tra chỉ là xác nhận ứng dụng có cấu hình hợp lệ. Có thể dùng test collector hoặc environment kiểm thử để xác minh format và transport, sau đó giám sát pipeline telemetry thực tế sau deploy.

## 19. Xử lý lỗi trong pipeline telemetry

Telemetry là đường dữ liệu phụ trợ cho ứng dụng, nhưng có thể trở thành nguồn gây ảnh hưởng nếu cấu hình sai. Ví dụ, exporter đồng bộ có thể làm chậm request; collector hết bộ nhớ có thể làm mất dữ liệu; backend chậm có thể khiến queue tăng.

Thiết kế cần có:

- Timeout cho export.
- Queue có giới hạn và chính sách overflow rõ.
- Retry với backoff và giới hạn.
- Batch để giảm overhead.
- Memory limiter và resource limits cho collector.
- Monitoring riêng cho collector.
- Cơ chế fail-open/fail-closed phù hợp với từng tín hiệu.
- Cảnh báo dropped telemetry và export failures.
- Tách luồng telemetry khỏi request path khi có thể.

Với phần lớn telemetry phục vụ quan sát, ứng dụng thường nên tiếp tục xử lý request khi collector tạm thời không sẵn sàng, đồng thời ghi nhận dropped data hoặc buffer có giới hạn. Tuy nhiên, audit event hoặc bằng chứng bắt buộc có thể cần pipeline và chính sách độ tin cậy riêng. Không nên coi mọi log vận hành và audit record là cùng một loại dữ liệu.

## 20. Phân vai giữa đội nền tảng và đội phát triển

Observability là năng lực dùng chung nhưng nội dung tín hiệu cần sự tham gia của owner ứng dụng.

| Hoạt động | Đội nền tảng | Đội phát triển/service owner |
|---|---|---|
| Chuẩn telemetry schema | Định nghĩa và duy trì | Áp dụng trong ứng dụng |
| SDK và collector | Cung cấp, cấu hình và vận hành | Tích hợp và cập nhật theo hướng dẫn |
| Resource attributes | Lấy từ catalog/runtime | Khai báo metadata service chính xác |
| Log và metric nghiệp vụ | Cung cấp baseline và guideline | Chọn sự kiện, metric phù hợp |
| Trace instrumentation | Cung cấp auto/manual instrumentation | Instrument các luồng nghiệp vụ quan trọng |
| Dashboard mặc định | Cung cấp template | Bổ sung dashboard theo nghiệp vụ |
| Alert và SLO | Cung cấp pattern và công cụ | Xác định mục tiêu và chịu trách nhiệm phản ứng |
| Data protection | Cung cấp filter, RBAC và retention | Tránh phát dữ liệu nhạy cảm |
| Incident investigation | Hỗ trợ nền tảng telemetry | Điều tra hành vi ứng dụng và dependency |

Đội nền tảng chịu trách nhiệm khả năng tiếp nhận, xử lý và truy cập telemetry. Đội phát triển chịu trách nhiệm phát ra tín hiệu có ý nghĩa và bảo đảm nội dung đúng với hành vi ứng dụng. Owner dịch vụ cần có runbook và lịch hỗ trợ phù hợp.

## 21. Ví dụ: tạo dịch vụ orders-api với observability mặc định

Một nhóm chọn template web service trong IDP và tạo service orders-api. Template thực hiện:

1. Sinh mã ứng dụng với logging library và OTel SDK đã được tổ chức hỗ trợ.
2. Cấu hình service.name, service.version và environment từ metadata.
3. Thêm middleware cho HTTP server và client.
4. Thêm instrumentation cho database client và message producer.
5. Cấu hình OTLP exporter tới collector của môi trường.
6. Tạo log JSON với timestamp, severity, event name và trace context.
7. Tạo metric request rate, error rate, duration và runtime.
8. Tạo health/readiness endpoint.
9. Đăng ký service vào catalog và liên kết dashboard/runbook.
10. Pipeline kiểm tra cấu hình telemetry và chạy smoke test sau deploy.

Khi orders-api gọi inventory-service rồi ghi database, trace được truyền qua HTTP client. Log lỗi của request chứa trace ID; metric ghi nhận latency và status code. Nếu latency tăng sau deployment, owner có thể xem dashboard, lọc trace chậm, mở log của span lỗi và so sánh version đang chạy.

Nếu collector tạm thời không sẵn sàng, exporter dùng timeout và queue có giới hạn; ứng dụng không để request nghiệp vụ bị treo vô hạn vì telemetry. Portal hiển thị tình trạng telemetry pipeline để owner biết dữ liệu quan sát có thể thiếu trong khoảng thời gian đó.

## 22. Đo hiệu quả của observability by default

Đội nền tảng cần đo cả độ bao phủ, chất lượng và khả năng sử dụng telemetry.

| Nhóm đo lường | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Coverage | Tỷ lệ service có log, metric và trace cơ bản | Dịch vụ mới có được quan sát từ đầu không? |
| Metadata quality | Tỷ lệ tín hiệu có service, version và environment attributes hợp lệ | Có thể lọc và phân đoạn đúng không? |
| Trace continuity | Tỷ lệ hành trình mẫu có trace context xuyên service | Trace có bị đứt ở ranh giới không? |
| Telemetry reliability | Export success, dropped records, collector queue pressure | Pipeline có chuyển dữ liệu ổn định không? |
| Signal quality | Tỷ lệ metric có label cardinality trong giới hạn; log schema validation | Dữ liệu có dễ phân tích và kiểm soát không? |
| Security | Số trường nhạy cảm bị phát hiện; vi phạm quyền truy cập | Telemetry có được bảo vệ không? |
| Operational outcome | Thời gian phát hiện và chẩn đoán sự cố; MTTR | Telemetry có giúp xử lý nhanh hơn không? |
| Adoption | Tỷ lệ service dùng template và dashboard chuẩn | Năng lực mặc định có được sử dụng không? |
| Cost | Ingest volume, storage, query cost theo service | Chi phí có tương xứng giá trị không? |

Nên phân đoạn theo loại service, ngôn ngữ, môi trường và mức độ quan trọng. Tỷ lệ trace continuity thấp có thể đến từ một thư viện chưa được instrument hoặc một message broker chưa truyền context. Tỷ lệ dropped logs tăng có thể phản ánh collector quá tải hoặc backend chậm.

Không nên chỉ dùng số lượng log hoặc span làm thước đo thành công. Mục tiêu là cung cấp tín hiệu đủ chính xác, có thể truy cập đúng quyền và giúp người vận hành hiểu hành vi hệ thống.

## 23. Những sai lầm cần tránh

- **Chỉ cài agent mà không chuẩn hóa metadata:** dữ liệu có nhưng khó lọc theo service và environment.
- **Dùng log tự do cho mọi sự kiện:** khó truy vấn, tổng hợp và liên kết.
- **Ghi quá nhiều payload:** tăng chi phí và nguy cơ lộ dữ liệu.
- **Đưa ID duy nhất vào metric label:** cardinality tăng mạnh.
- **Tạo trace mới ở mỗi service:** trace bị đứt và không thể theo dõi end-to-end.
- **Không truyền context qua queue:** hành trình bất đồng bộ mất liên kết.
- **Đăng ký endpoint trước readiness:** telemetry có thể cho thấy instance tồn tại nhưng chưa phục vụ.
- **Sampling độc lập ở từng service:** trace thiếu span hoặc khó phân tích.
- **Không giám sát collector:** pipeline mất dữ liệu mà ứng dụng vẫn hoạt động.
- **Để exporter làm chậm request nghiệp vụ:** telemetry ảnh hưởng availability.
- **Dùng cùng retention cho mọi tín hiệu:** lãng phí hoặc không đáp ứng nhu cầu điều tra.
- **Không có owner và runbook cho alert:** dashboard tồn tại nhưng không tạo hành động.

## 24. Tiêu chí của một golden path có observability mặc định

Một golden path đáp ứng tốt yêu cầu này thường có:

- Service identity và resource attributes được cấp nhất quán.
- Structured logging với timestamp, severity, event và trace correlation.
- Metric nền tảng cho traffic, error, duration và saturation phù hợp loại service.
- Distributed tracing có context propagation qua HTTP, gRPC và messaging.
- OTel SDK/instrumentation và collector được cấu hình theo chuẩn.
- Exporter có timeout, retry, queue và giới hạn tài nguyên.
- Sampling, cardinality, redaction và retention có policy rõ.
- Dashboard, alert, SLI/SLO mẫu và runbook được liên kết với catalog.
- CI/CD kiểm tra schema và smoke test telemetry sau deploy.
- Quyền truy cập và bảo vệ dữ liệu được áp dụng xuyên suốt.
- Có owner chịu trách nhiệm về tín hiệu nghiệp vụ và pipeline telemetry.
- Đo coverage, continuity, reliability, quality, MTTR và cost.

Khi log, metric và trace được cung cấp theo mặc định, dịch vụ mới có thể được quan sát ngay từ lần triển khai đầu tiên. Đội nền tảng duy trì chuẩn, collector và trải nghiệm truy cập; đội phát triển bổ sung tín hiệu nghiệp vụ và bảo vệ dữ liệu; service catalog kết nối owner, dashboard, log, trace và runbook. Nhờ đó, IDP giúp các nhóm phát hiện vấn đề, hiểu nguyên nhân và cải thiện độ tin cậy mà không phải tự xây dựng lại nền tảng quan sát cho từng ứng dụng.

