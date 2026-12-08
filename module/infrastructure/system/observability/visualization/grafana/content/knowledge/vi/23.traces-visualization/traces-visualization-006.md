# Kiểm tra thuộc tính tài nguyên, sự kiện và mã trạng thái

## Mục tiêu bài học

Trace chứa nhiều spans. Mỗi span mô tả một operation, nhưng để đọc đúng cần phân biệt:
- Resource attributes: thực thể tạo telemetry.
- Span attributes: đặc điểm của operation.
- Span events: sự kiện xảy ra tại một thời điểm.
- Span status: kết quả được đánh dấu theo tracing convention.

Bài thuộc chương **Hiển thị trace** của module OBSERVABILITY_VISUALIZATION_GRAFANA. Grafana giúp truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích.

Sau bài học, người học có thể phân biệt Resource, Span attributes, Events, HTTP/RPC status và Span Status; đọc các trường này trong Grafana Tempo; phát hiện metadata thiếu hoặc sai scope.

Các năng lực cụ thể gồm:

1. Nhận diện Resource attributes như service.name, service.version, deployment environment, pod, cluster và cloud region.
2. Phân biệt metadata của producer với HTTP, RPC, database và messaging attributes của từng operation.
3. Đọc event name, timestamp và exception attributes trong span details.
4. Giải thích sự khác nhau giữa UNSET, OK, ERROR, HTTP response codes và gRPC status codes.
5. Đối chiếu parent/child spans, Span Kind, events và duration để xác định vị trí phát sinh lỗi.
6. Dùng TraceQL theo đúng resource/span scope và hiểu giới hạn search/index của Tempo.
7. Phát hiện vấn đề do SDK, Resource detectors, Collector processors, sampling, propagation và retention.
8. Liên kết trace với logs và metrics mà không coi một trace sample là toàn bộ population.
9. Kiểm soát cardinality, kiểu dữ liệu và thông tin nhạy cảm trong attributes.
10. Ghi nhận bằng chứng điều tra và xác minh lại bằng trace mới trong môi trường phù hợp.


---

## 1. Đọc một trace trước khi xem từng thuộc tính

### 1.1. Trace và span

Một **trace** mô tả đường đi của một request hoặc một công việc qua một hay nhiều thành phần. Trace gồm các spans có quan hệ nhân quả, thường thông qua parent-child context.

Một **span** đại diện cho một operation có thời điểm bắt đầu, thời lượng, tên, context và metadata. Ví dụ:

- `HTTP GET /checkout` ở gateway.
- `POST /payments` ở checkout-api.
- `AuthorizePayment` ở payment-api.
- `SELECT payment_methods` ở database client.

Mỗi span có thể chứa:

- Trace ID và Span ID.
- Parent Span ID nếu có.
- Operation name và Span Kind.
- Start timestamp, end timestamp và duration.
- Resource attributes của thực thể phát telemetry.
- Span attributes riêng của operation.
- Events.
- Status.

### 1.2. Một trace minh họa

~~~mermaid
flowchart TD
  A["Trace: checkout request"] --> B["gateway<br/>HTTP SERVER span"]
  B --> C["checkout-api<br/>HTTP SERVER span"]
  C --> D["payment-api<br/>HTTP CLIENT / SERVER spans"]
  D --> E["database<br/>CLIENT span"]
  D --> F["exception event<br/>timeout"]
  E --> G["Span Status: ERROR<br/>nếu instrumentation đánh dấu"]
~~~

Sơ đồ cho thấy quan hệ operation, không có nghĩa tất cả spans nhất thiết có cùng Resource. Gateway, checkout-api, payment-api và database client có thể được instrument bởi các process hoặc service khác nhau.

### 1.3. Resource gắn với telemetry producer

Trong OpenTelemetry, Resource mô tả entity phát ra telemetry. Nhiều spans do cùng một process/service tạo có thể dùng cùng Resource. Ví dụ một process checkout-api chạy trong một Kubernetes pod tạo nhiều request spans; các spans đó thường mang Resource attributes nhận diện process/service/pod.

Khi request được truyền sang payment-api, service kia tạo spans của chính nó với Resource tương ứng. Trace có thể chứa nhiều Resource groups.

### 1.4. Resource không phải parent span

Parent-child biểu diễn quan hệ operation. Resource biểu diễn nguồn tạo telemetry.

- Parent span ở gateway không có nghĩa Resource của child span phải là gateway.
- Child span do payment-api tạo có thể thuộc Resource payment-api.
- Một process có thể tạo nhiều spans với cùng Resource.
- Một trace có thể đi qua nhiều resources.

Đây là lý do Trace view có thể nhóm hoặc hiển thị Resource attributes ở các span thuộc cùng một producer.

---

## 2. Phân biệt Resource attributes và Span attributes

### 2.1. Resource attributes

Resource attributes mô tả service/process/host/container/cloud hoặc thực thể phát telemetry. Chúng thường ổn định trong vòng đời resource/process, không thay đổi theo từng request.

Ví dụ:

~~~text
service.name = "checkout-api"
service.namespace = "commerce"
service.version = "2.14.0"
service.instance.id = "checkout-pod-7d9a"
deployment.environment.name = "production"
k8s.namespace.name = "commerce-prod"
k8s.pod.name = "checkout-api-7d9a"
k8s.cluster.name = "cluster-a"
cloud.region = "ap-southeast-1"
~~~

Các giá trị là minh họa. Tên và trạng thái ổn định/deprecated của semantic conventions có thể thay đổi theo phiên bản; kiểm tra convention được SDK/collector/backend sử dụng.

### 2.2. Span attributes

Span attributes mô tả operation cụ thể. Chúng có thể khác nhau giữa hai spans do cùng một service tạo.

Ví dụ:

~~~text
http.request.method = "POST"
http.route = "/payments/{paymentId}"
http.response.status_code = 503
server.address = "payment.internal"
server.port = 8443
rpc.system = "grpc"
rpc.method = "Authorize"
db.system.name = "postgresql"
db.operation.name = "SELECT"
messaging.destination.name = "payment-events"
~~~

Các key trên minh họa semantic conventions hiện đại; một số hệ thống cũ có thể còn dùng key legacy như http.method, http.status_code hoặc db.system. Khi điều tra, hãy kiểm tra đúng schema của telemetry đang được lưu, không giả định mọi trace đã migrate đồng bộ.

### 2.3. Bảng phân biệt

| Câu hỏi | Resource attribute | Span attribute |
| --- | --- | --- |
| Service nào tạo span? | `service.name` | Thường không nên lặp lại nếu resource đã có |
| Phiên bản ứng dụng? | `service.version` | Chỉ khi operation có ý nghĩa riêng |
| Pod/cluster nào? | `k8s.pod.name`, `k8s.cluster.name` | Không phải đặc điểm riêng của request |
| HTTP method? | Thường không | `http.request.method` |
| Route nào? | Không phải identity của producer | `http.route` |
| HTTP response code? | Không | `http.response.status_code` |
| Database operation? | Không | `db.operation.name` |
| Một service chạy ở region nào? | `cloud.region` | Không nên gán lại từng span nếu không cần |
| Retry count của operation? | Không | Có thể là span attribute hoặc event tùy semantics |

### 2.4. Vì sao không gắn mọi thứ vào Resource?

Nếu gắn http.response.status_code, http.route hoặc request.id vào Resource, bạn đang mô tả producer bằng những giá trị thay đổi theo request. Điều đó làm metadata sai scope và có thể gây ra rất nhiều Resource identities khác nhau.

Resource nên chứa thông tin nhận diện producer có tính ổn định; span attributes chứa thông tin operation; events ghi nhận mốc xảy ra trong operation.

### 2.5. Vì sao không gắn mọi thứ vào Span attributes?

Service identity, version, pod và environment thường lặp lại ở hàng nghìn spans. OpenTelemetry Resource cho phép mô tả nguồn telemetry ở một scope phù hợp. Backend có thể lưu/trình bày Resource attributes riêng, giúp người điều tra phân biệt metadata của producer với operation.

---

## 3. Các Resource attributes thường gặp

### 3.1. Service identity

| Attribute | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `service.name` | Tên service logic | checkout-api |
| `service.namespace` | Namespace logic của service | commerce |
| `service.version` | Phiên bản service | 2.14.0 |
| `service.instance.id` | Định danh instance cụ thể | checkout-pod-7d9a |

`service.name` là thuộc tính đặc biệt hữu ích khi lọc traces theo service. Nên dùng tên ổn định, có quy ước, không nhét pod ID vào service.name. Instance identity thuộc field riêng.

### 3.2. Deployment environment

`deployment.environment.name` có thể mô tả môi trường như production, staging hoặc development.

Không nhầm environment với namespace. Một Kubernetes namespace có thể là commerce-prod, trong khi deployment environment theo convention là production; hai giá trị có liên hệ nhưng không nhất thiết giống nhau.

### 3.3. Kubernetes attributes

Một số attributes thường hữu ích:

- `k8s.cluster.name`
- `k8s.namespace.name`
- `k8s.pod.name`
- `k8s.container.name`
- `k8s.deployment.name`
- `k8s.node.name`

Chúng giúp trả lời service đang chạy ở cluster/namespace/pod nào. Việc thu thập phụ thuộc SDK, auto-instrumentation, Kubernetes metadata enrichment processor hoặc collector pipeline.

### 3.4. Cloud/host attributes

Ví dụ:

- `cloud.provider`
- `cloud.region`
- `cloud.availability_zone`
- `host.name`
- `host.id`
- `os.type`
- `process.runtime.name`
- `process.runtime.version`

Các thuộc tính này giúp so sánh traces theo vùng, máy chủ và runtime. Chỉ thu thập những trường cần thiết và phù hợp privacy/security policy.

### 3.5. Attributes không có nghĩa là đúng

Trace có thể chứa `service.name = "unknown_service"` hoặc một giá trị rỗng/không thống nhất. Khi đó Grafana vẫn hiển thị được attribute, nhưng metadata chưa đủ để nhận diện service đáng tin.

Một số nguyên nhân:

- SDK chưa cấu hình service.name.
- Resource detector không chạy hoặc không được cấp quyền.
- Collector processor không enrich Kubernetes/cloud metadata.
- Nhiều service dùng chung tên mặc định.
- Deployment đổi naming convention.
- Resource attributes bị mất khi transform/export.

### 3.6. Resource attributes phải được thiết lập ở đúng nơi

Thông thường, Resource được tạo bởi OpenTelemetry SDK hoặc được enrich ở collector. Ví dụ cấu hình môi trường SDK có thể đặt:

~~~bash
OTEL_SERVICE_NAME=checkout-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.14.0,deployment.environment.name=production
~~~

Đây là ví dụ cấu hình phổ biến; cách ưu tiên giữa OTEL_SERVICE_NAME, service.name trong resource attributes và cấu hình SDK có thể phụ thuộc SDK/version. Không đặt secrets vào Resource attributes.

Nếu một collector processor sửa Resource, hãy kiểm tra thứ tự pipeline và phạm vi receiver/exporter. Không giả định mọi spans đã lưu được cập nhật hồi tố khi Resource mapping đổi.


---

## 4. Các Span attributes thường dùng khi điều tra

### 4.1. HTTP attributes

Một HTTP server span có thể chứa:

~~~text
http.request.method = "POST"
http.route = "/orders/{orderId}"
http.response.status_code = 503
server.address = "orders.internal"
url.scheme = "https"
network.protocol.version = "2"
~~~

Các trường này giúp trả lời request dùng method nào, route nào, trả response code gì và giao tiếp với server nào.

Không nên dùng URL đầy đủ có query string chứa token hoặc thông tin người dùng làm attribute nếu không có redaction. Ưu tiên route template ổn định như /orders/{orderId} thay vì path có hàng triệu order IDs.

### 4.2. RPC attributes

Một span RPC có thể ghi:

~~~text
rpc.system = "grpc"
rpc.service = "payments.v1.PaymentService"
rpc.method = "Authorize"
rpc.grpc.status_code = 14
server.address = "payment.internal"
~~~

Các RPC attributes giúp phân biệt lỗi ở client call, server handler và method cụ thể. Tên key và kiểu dữ liệu cần theo semantic conventions được instrumentation sử dụng.

### 4.3. Database attributes

Ví dụ:

~~~text
db.system.name = "postgresql"
db.namespace = "commerce"
db.operation.name = "SELECT"
server.address = "postgres.internal"
server.port = 5432
~~~

Không ghi nguyên câu SQL chứa literal nhạy cảm vào span attributes. Nếu cần query summary, chuẩn hóa operation/statement theo chính sách instrumentation và tránh lộ credentials, email, customer data hoặc values.

### 4.4. Messaging attributes

Ví dụ:

~~~text
messaging.system = "kafka"
messaging.destination.name = "payment-events"
messaging.operation.type = "process"
messaging.consumer.group.name = "checkout-workers"
~~~

Các attributes này hỗ trợ theo dõi publish/consume và queue processing. Một span producer và một span consumer có thể có quan hệ qua trace context hoặc span links; không phải lúc nào chúng cũng là parent-child trực tiếp.

### 4.5. Span Kind

Span Kind giúp hiểu vai trò operation:

- **INTERNAL:** operation nội bộ.
- **SERVER:** xử lý request đến.
- **CLIENT:** gọi hệ thống bên ngoài.
- **PRODUCER:** tạo message.
- **CONSUMER:** nhận/xử lý message.

Khi điều tra latency, hãy xem cả span kind và parent/child. Một HTTP CLIENT span dài có thể chỉ ra thời gian chờ downstream; SERVER span dài ở service khác giúp khoanh vùng phía xử lý.

---

## 5. Span events: sự kiện có timestamp nằm trong span

### 5.1. Event là gì?

Một span event là một bản ghi có **tên, timestamp và tập attributes** gắn với span. Event đánh dấu một điều xảy ra tại một thời điểm trong thời lượng span, ví dụ:

- Exception được ghi nhận.
- Một lần retry bắt đầu.
- Cache fallback được kích hoạt.
- Một message được nhận.
- Một mốc xử lý nghiệp vụ.

Event không phải một span con. Nó không có duration riêng theo mô hình span; nếu cần đo một operation kéo dài độc lập, hãy cân nhắc tạo span riêng.

### 5.2. Cấu trúc event minh họa

~~~text
Span: POST /payments
Start: 14:00:00.100
End:   14:00:02.400

Event:
  name: exception
  timestamp: 14:00:02.250
  attributes:
    exception.type: TimeoutException
    exception.message: Payment provider did not respond
    exception.stacktrace: ...
~~~

Timestamp event cho biết exception được ghi nhận lúc nào trong span. Nó không tự nói exception là nguyên nhân đầu tiên; cần so sánh với các child spans, retries và downstream timing.

### 5.3. Event khác span attributes

Một span attribute mô tả operation hoặc trạng thái/đặc điểm của operation, ví dụ retry count cuối cùng. Một event ghi lại mốc cụ thể, ví dụ retry attempt 2 bắt đầu lúc 14:00:01.300.

Nếu cần timeline nhiều retries, events có thể giúp hiển thị các mốc. Nếu mỗi retry là một operation có thời lượng, child spans có thể phù hợp hơn.

### 5.4. Event khác log record

Một log record là tín hiệu logs độc lập với timestamp, body, severity và attributes riêng. Một span event được gắn trực tiếp vào span context.

Hai loại có thể được liên kết qua Trace ID/Span ID hoặc được tạo từ cùng một instrumentation event, nhưng không mặc định mọi log line được biến thành span event.

### 5.5. Exception event

OpenTelemetry exception conventions thường dùng event name exception và attributes như:

- exception.type
- exception.message
- exception.stacktrace

Tên/chi tiết field phụ thuộc semantic convention version và instrumentation. Exception event giúp đọc nội dung lỗi trong trace. Tuy nhiên:

- Exception có thể bị catch và xử lý thành công.
- Một exception event có thể tồn tại trong span status UNSET nếu code không đánh dấu ERROR.
- Một span có thể ERROR mà không có exception event, ví dụ HTTP 503 từ downstream.
- Một lỗi nghiệp vụ có thể được biểu diễn bằng status/attributes khác mà không có stacktrace.

Do đó phải kiểm tra cả event, status, attributes và operation context.

### 5.6. Event không có nghĩa được lưu đầy đủ

Events có thể bị mất vì:

- Sampling loại trace/span.
- SDK không ghi event.
- Collector processor lọc/transform.
- Exporter/backend giới hạn kích thước hoặc số events.
- Retention hết hạn.
- Redaction loại trường nhạy cảm.

Không kết luận “không có exception” chỉ vì Trace view không hiển thị exception event.


---

## 6. Span status: UNSET, OK và ERROR

### 6.1. Status là gì?

OpenTelemetry Span Status mô tả kết quả của span theo mô hình tracing. Ba giá trị phổ biến:

| Status | Ý nghĩa | Cách đọc |
| --- | --- | --- |
| **UNSET** | Không đặt trạng thái rõ ràng | Không thể suy ra thành công hay thất bại chỉ từ giá trị này |
| **OK** | Span được đánh dấu thành công | Instrumentation hoặc ứng dụng chủ động đánh dấu OK |
| **ERROR** | Span được đánh dấu có lỗi | Cần đọc status description, attributes và events để hiểu lỗi |

UNSET là trạng thái mặc định khi không có status được đặt. Nó **không đồng nghĩa Healthy**, cũng không nhất thiết là instrumentation bị lỗi. Nhiều spans bình thường có thể để UNSET theo conventions.

### 6.2. Status description

Span có thể có status description, thường dùng để giải thích lỗi. Ví dụ:

~~~text
status.code = ERROR
status.description = "payment provider timeout"
~~~

Description giúp người điều tra hiểu lý do, nhưng không nên chứa thông tin nhạy cảm, secrets hoặc payload người dùng. Tên field hiển thị trong Grafana có thể là Status/Status message thay vì literal attribute.

### 6.3. Status không phải HTTP status code

Hai trường này có bản chất khác nhau:

- `http.response.status_code` = 503 là mã HTTP response.
- Span Status `ERROR` là trạng thái tracing của span.
- `rpc.grpc.status_code` = 14 là mã trạng thái RPC gRPC.
- Business result `payment_declined` có thể là outcome nghiệp vụ riêng.

Không có phép chuyển đổi một-một cho mọi giao thức và mọi loại span. Mapping cần theo OpenTelemetry semantic conventions, span kind và instrumentation.

### 6.4. HTTP status mapping phụ thuộc vai trò span

Ví dụ HTTP server span và HTTP client span có thể áp dụng cách diễn giải khác nhau:

- Với server span, HTTP 5xx thường là dấu hiệu lỗi server và có thể được đánh dấu ERROR.
- HTTP 4xx ở server thường đại diện request không hợp lệ hoặc bị từ chối từ phía client; không phải lúc nào cũng là lỗi của server.
- Với client span, response 4xx/5xx có thể được xem là lỗi của thao tác client tùy semantic conventions và loại operation.
- Một số status code đặc biệt hoặc cancellation cần được xử lý theo convention cụ thể.

Vì vậy, không dùng quy tắc “mọi 4xx/5xx đều ERROR” cho mọi span. Kiểm tra span kind, response code, convention version và logic instrumentation.

### 6.5. gRPC status mapping

Một gRPC span có thể chứa rpc.grpc.status_code. Giá trị OK cho thấy RPC hoàn tất theo giao thức; các status non-OK có thể cần đánh dấu ERROR theo convention áp dụng. Tuy nhiên, ý nghĩa vận hành còn phụ thuộc loại method, cancellation, retry và business semantics.

Ví dụ mã gRPC UNAVAILABLE có thể chỉ ra dependency không sẵn sàng; DEADLINE_EXCEEDED có thể chỉ ra timeout. Hãy xem cả client và server spans để xác định bên nào tạo kết quả lỗi.

### 6.6. Không đánh dấu OK quá sớm

Nếu ứng dụng đánh dấu span OK ngay khi bắt đầu operation rồi sau đó phát sinh lỗi, trạng thái cuối cùng có thể gây hiểu nhầm. Instrumentation nên đặt status sau khi biết kết quả operation, theo lifecycle và API của SDK.

### 6.7. Không tự đặt ERROR cho mọi exception bị bắt

Một exception có thể được catch, retry và xử lý thành công. Nếu operation cuối cùng hoàn thành đúng contract, việc đánh dấu toàn bộ parent span ERROR chỉ vì từng có exception tạm thời có thể làm metrics lỗi bị phóng đại.

Hãy phân biệt:
- Lỗi cuối cùng của operation.
- Exception đã được xử lý.
- Retry thất bại rồi retry thành công.
- Error ở child span nhưng parent vẫn trả kết quả thành công.
- Lỗi kỹ thuật và outcome nghiệp vụ được chấp nhận.

---

## 7. Đọc kết hợp attributes, events và status

### 7.1. Một tình huống payment timeout

Giả sử Trace view cho thấy:

~~~text
Resource:
  service.name = checkout-api
  service.version = 2.14.0
  deployment.environment.name = production

Span:
  name = POST /payments
  kind = CLIENT
  http.request.method = POST
  server.address = payment.internal
  http.response.status_code = 503
  status = ERROR

Event:
  name = exception
  exception.type = TimeoutException
  timestamp = 14:00:02.250
~~~

Có thể diễn giải:

- Resource nhận diện service/version/environment tạo span.
- Span attributes cho biết operation gọi HTTP POST đến payment.internal.
- Response code 503 mô tả kết quả HTTP.
- Status ERROR cho biết span được đánh dấu lỗi.
- Event exception cung cấp chi tiết exception tại một thời điểm.

Từ đây có thể mở child/server span ở payment-api, xem queue/database operations, so sánh log có trace ID và kiểm tra metrics của service.

### 7.2. Một exception event nhưng status UNSET

Ví dụ một thư viện ghi exception event khi thử kết nối lần đầu, sau đó retry thành công. Parent span có thể hoàn thành thành công và status để UNSET hoặc OK tùy instrumentation. Không nên tự động phân loại trace là lỗi chỉ từ event này.

### 7.3. Status ERROR nhưng không có exception event

Ví dụ downstream trả HTTP 503 nhưng instrumentation không ghi exception event. Span vẫn có thể ERROR theo HTTP semantic conventions. Điều tra bằng response code, status description, child spans và logs.

### 7.4. Resource sai nhưng operation đúng

Một trace có spans và status hợp lý, nhưng tất cả Resource đều có service.name = unknown_service. Bạn vẫn có thể đọc operation và event, nhưng khó nhóm theo service/version/team. Đây là lỗi metadata/instrumentation cần xử lý ở SDK/collector, không phải sửa bằng cách đổi tên span thủ công trong Grafana.

### 7.5. Không lấy status của root span làm kết luận duy nhất

Một child span có thể ERROR trong khi root span vẫn UNSET/OK do lỗi đã được xử lý hoặc được chuyển thành fallback. Ngược lại root span có thể ERROR dù một số child spans thành công.

Khi điều tra:
1. Xem root span và duration.
2. Lọc các spans có status ERROR.
3. Xem child spans có duration bất thường.
4. Kiểm tra events ở các spans liên quan.
5. Đối chiếu HTTP/RPC codes và exception details.
6. Xác định lỗi có lan truyền lên caller hay được xử lý tại chỗ.
## 8. Kiểm tra trace trong Grafana Tempo

### 8.1. Mở trace từ Explore

Khi datasource Tempo được cấu hình và người dùng có quyền:

1. Mở **Explore**.
2. Chọn Tempo datasource.
3. Tìm trace theo Trace ID nếu đã có ID từ logs/incident.
4. Hoặc dùng trace search/TraceQL nếu backend và Grafana version hỗ trợ.
5. Mở kết quả để xem trace timeline và danh sách spans.
6. Chọn một span để đọc Resource attributes, Span attributes, Events và Status.
7. So sánh span đang chọn với parent/child và các spans cùng trace.
8. Dùng links sang logs hoặc dashboard metrics nếu được cấu hình.

Tên tab/nhãn trong giao diện có thể khác theo Grafana version. Có thể thấy các khu vực như Trace, Spans, Span details, Attributes, Events hoặc Logs.

### 8.2. Trace timeline

Timeline giúp quan sát:

- Span nào bắt đầu trước.
- Span nào kéo dài bất thường.
- Child span nào nằm trong thời lượng parent.
- Có khoảng chờ giữa các operations không.
- Có nhiều calls tới cùng dependency không.
- Exception event xuất hiện ở thời điểm nào.
- Span nào được đánh dấu ERROR.

Độ dài thanh span thể hiện duration theo timeline. Một span dài không tự chứng minh đó là bottleneck; hãy xem child spans, queueing, network waits và concurrency.

### 8.3. Resource attributes trong Trace view

Khi chọn span, kiểm tra nhóm Resource attributes để nhận diện producer:

- Service name/version.
- Environment.
- Namespace/cluster/pod.
- Host/cloud region.
- Runtime/process nếu có.

Nếu cùng một service có nhiều pod, so Resource instance attributes để xem lỗi có tập trung một instance không. Nếu nhiều spans thuộc cùng Resource, đó là dấu hiệu chúng được tạo từ cùng một producer context; không có nghĩa các spans thực hiện cùng operation.

### 8.4. Span attributes

Kiểm tra operation-specific fields:

- HTTP method/route/status.
- RPC service/method/status.
- Database system/operation.
- Messaging destination/operation.
- Peer/server address.
- Các custom business attributes được phép.

Chú ý kiểu dữ liệu. Ví dụ http.response.status_code thường là integer. Nếu một pipeline biến nó thành string "503", phép so sánh số trong TraceQL hoặc filter UI có thể không hoạt động như dự kiến.

### 8.5. Events và status

Trong Span details, tìm phần Events và Status. Kiểm tra:

- Tên event.
- Event timestamp.
- Event attributes.
- Status code.
- Status description.
- Span kind.

Nếu UI không có tab Events, có thể span không có events hoặc datasource/version không trình bày theo cách đó. Hãy xác nhận dữ liệu gốc trước khi kết luận instrumentation không ghi event.


---

### 8.6. Một span không có đầy đủ metadata

Không phải mọi spans đều có tất cả các attributes. Ví dụ:

- Span INTERNAL không có HTTP status.
- Span producer Kafka không có HTTP method.
- Database span không nhất thiết có route.
- Resource không có Kubernetes attributes nếu ứng dụng chạy ngoài Kubernetes.
- Event exception chỉ có khi instrumentation ghi nhận.

Không coi field không áp dụng là lỗi. Phân biệt **not applicable**, **not recorded**, **dropped** và **not indexed**.

---

## 9. Tìm kiếm và lọc theo attributes

### 9.1. Tìm theo service resource

TraceQL có thể cho phép lọc theo Resource attributes, ví dụ:

~~~traceql
{ resource.service.name = "checkout-api" }
~~~

Query này minh họa cách chọn traces có span thuộc resource service tương ứng trong môi trường hỗ trợ cú pháp đó.

### 9.2. Tìm theo HTTP response code

Ví dụ khái niệm:

~~~traceql
{
  resource.service.name = "checkout-api"
  && span.http.response.status_code >= 500
}
~~~

Cú pháp attribute scope, kiểu dữ liệu và operator được hỗ trợ phụ thuộc Tempo/TraceQL version. Hãy xác nhận autocomplete/query editor và schema của dữ liệu thực tế.

### 9.3. Tìm span có exception event

Một số phiên bản TraceQL hỗ trợ truy vấn span events theo tên và attributes. Cấu trúc truy vấn chính xác phụ thuộc phiên bản. Trước khi viết query, xác nhận:

- Event có thực sự được export.
- Event name có đúng exception không.
- Attribute names có đúng semantic convention không.
- Backend có cho phép tìm kiếm trên event fields không.
- Field có được index hoặc chỉ được đọc sau khi tìm candidate traces.

Không mặc định mọi span event đều được index như Resource/Span attributes.

### 9.4. Resource scope và Span scope trong TraceQL

Phân biệt:

- Resource attribute: thuộc producer, ví dụ service name.
- Span attribute: thuộc operation, ví dụ HTTP status.
- Event attribute: thuộc một event cụ thể, ví dụ exception.type.

Dùng sai scope có thể trả rỗng dù giá trị có tồn tại ở scope khác. Trong Grafana query editor, dùng autocomplete hoặc xem trace mẫu để xác nhận scope.

### 9.5. Không phải attribute nào cũng được index

Tempo thường tối ưu tìm kiếm theo các thuộc tính được cấu hình hoặc được hỗ trợ trong search/index path; các thuộc tính khác có thể cần đọc trace blocks và có chi phí lớn hơn. Cơ chế cụ thể phụ thuộc cấu hình backend, version và deployment mode.

Nếu truy vấn theo một custom attribute rất chậm:

1. Xác nhận attribute có nằm trong trace.
2. Kiểm tra đúng scope và type.
3. Xem cấu hình search/index hoặc dedicated columns nếu có.
4. Cân nhắc thêm attribute vào tập searchable phù hợp.
5. Đánh giá cardinality, kích thước index và chi phí ingest.
6. Không biến mọi field thành index key.

### 9.6. TraceQL không thay việc đọc span details

Search giúp tìm candidate traces/spans. Khi đã mở trace, vẫn cần xem timeline, Resource, events, status và các spans liên quan để hiểu nguyên nhân.

---

## 10. Kiểu dữ liệu, naming và semantic conventions

### 10.1. Kiểu dữ liệu có ý nghĩa

Attributes có thể là:

- String.
- Boolean.
- Integer.
- Double.
- Array hoặc kiểu cấu trúc được SDK/protocol hỗ trợ.

Ví dụ:

~~~text
http.response.status_code = 503       # integer
retry.count = 2                       # integer
payment.retryable = true              # boolean
payment.amount = 125.50               # double, nếu được phép lưu
service.name = "checkout-api"         # string
~~~

Không để collector transform tất cả values thành string nếu muốn query/filter theo numeric operators.

### 10.2. Phân biệt key cũ và key mới

Các phiên bản OpenTelemetry semantic conventions có thể chuyển đổi tên fields. Ví dụ HTTP instrumentation cũ có thể dùng http.method hoặc http.status_code; convention mới có các key như http.request.method và http.response.status_code.

Khi dashboard/TraceQL trả kết quả khác sau khi nâng SDK:

- So raw spans trước/sau.
- Kiểm tra semantic convention version.
- Kiểm tra collector processors có rename/drop attributes không.
- Cập nhật queries có chủ đích.
- Nếu phải hỗ trợ dữ liệu lịch sử có schema cũ, có thể cần query tương thích hai tên trong giai đoạn migration.

Không giả định tên field được Grafana tự động chuẩn hóa.

### 10.3. Naming của custom attributes

Custom attributes nên:

- Có namespace rõ, ví dụ app.payment.provider.
- Dùng tên ổn định và nhất quán.
- Mô tả operation hoặc business context cụ thể.
- Có kiểu dữ liệu thống nhất.
- Tránh trùng semantic convention chính thức.
- Không chứa secrets/PII.
- Có tài liệu cho đội tiêu thụ.

### 10.4. Tránh high-cardinality attributes làm index

Trace ID và Span ID vốn là định danh riêng, nhưng không nên đưa các IDs tùy ý vào tập index/search dimensions rộng mà không đánh giá. Các attributes như user ID, order ID, raw URL, SQL literal và exception message cũng có thể có cardinality rất cao.

Dùng các dimensions có tập giá trị giới hạn để lọc phổ biến; dùng Trace ID để mở một trace cụ thể khi đã có ID.

### 10.5. Attributes không phải lúc nào cũng an toàn

Không ghi:

- Authorization headers.
- Cookies/session tokens.
- Passwords/API keys.
- Raw request/response bodies.
- Payment card data.
- Email/phone/address nếu không có căn cứ và biện pháp bảo vệ.
- SQL literals chứa dữ liệu người dùng.

Redaction nên thực hiện ở nguồn hoặc collector theo policy. Ẩn một field trong Grafana UI không xóa dữ liệu đã lưu trong backend.


---

## 11. Kiểm tra instrumentation và Collector pipeline

### 11.1. SDK tạo Resource

Kiểm tra service name/version/environment được thiết lập ở đâu:

- SDK Resource configuration.
- Environment variables.
- Resource detectors.
- Auto-instrumentation agent.
- Runtime/container metadata.

Tránh cấu hình chồng chéo làm Resource có hai giá trị mâu thuẫn hoặc service name không ổn định.

### 11.2. Collector enrich Resource

Một OpenTelemetry Collector có thể dùng processors để enrich metadata, batch, filter hoặc transform. Khi attributes thiếu hoặc bị đổi:

1. Xác định telemetry được tạo từ SDK nào.
2. Kiểm tra receiver nhận OTLP.
3. Kiểm tra processor order.
4. Kiểm tra resource detection/Kubernetes attributes processor.
5. Kiểm tra transform/filter processors.
6. Kiểm tra exporter và backend nhận spans.
7. So dữ liệu trước/sau collector nếu có môi trường kiểm thử.

Không sửa dashboard để che một lỗi Resource detector.

### 11.3. Events bị lọc hoặc giới hạn

Collector hoặc exporter có thể filter/transform spans và events. Kiểm tra:

- Event có trong SDK output không?
- Có processor xóa event/attribute không?
- Batch/queue có drop telemetry khi quá tải?
- Exporter có lỗi?
- Backend có ingest limits?
- Sampling có loại trace trước khi lưu?

### 11.4. Span status được đặt ở đâu?

Status thường được SDK instrumentation hoặc ứng dụng đặt theo kết quả operation. Collector có thể transform một số attributes nhưng không nên được dùng như cách tùy tiện suy ra status từ mọi HTTP response code nếu không xét span kind và convention.

Nếu HTTP code là 503 nhưng status UNSET:

- Xác nhận instrumentation version và mapping behavior.
- Xác nhận span kind.
- Kiểm tra response code attribute type/value.
- Kiểm tra SDK có đặt status hay không.
- Đối chiếu convention áp dụng.

### 11.5. Test bằng trace mẫu

Tạo một request test ở staging với:

- Một server span.
- Một client span.
- Một child span downstream.
- Một exception event có kiểm soát.
- Một response status code được xác định.
- Resource attributes service/version/environment.

Mở trace trong Grafana Tempo và xác nhận các trường đến đúng scope. Không gây lỗi trên production chỉ để kiểm tra UI.

---

## 12. Sampling, retention và trace thiếu spans/events

### 12.1. Sampling ảnh hưởng trace completeness

Head sampling có thể quyết định giữ hay bỏ trace ngay khi bắt đầu. Tail sampling có thể chờ trace hoặc một phần dữ liệu rồi quyết định giữ theo policy. Tùy pipeline, một trace được lưu có thể thiếu spans do propagation lỗi, exporter drop hoặc collector limits.

Không thấy một child span không nhất thiết chứng minh request không gọi dependency đó.

### 12.2. Exception event không được giữ

Nếu trace bị drop bởi sampling, toàn bộ event của trace có thể không có trong Tempo. Nếu event bị lọc riêng, trace có thể còn nhưng exception details không còn.

### 12.3. Retention

Tempo retention giới hạn thời gian dữ liệu còn có thể truy vấn. Không tìm thấy Trace ID cũ có thể do retention hoặc block availability, không nhất thiết trace ID sai.

### 12.4. Trace propagation

Nếu service không truyền trace context đúng qua HTTP headers, messaging metadata hoặc async boundary, spans có thể tạo thành trace khác hoặc không có parent liên kết. Resource attributes vẫn có thể đúng nhưng cây trace không đầy đủ.

Kiểm tra propagation format, W3C Trace Context, baggage policy và instrumentation ở cả hai phía.

### 12.5. Trace links không giống parent-child

Một span có thể có **span links** tới spans khác, ví dụ batch consumer xử lý nhiều messages từ nhiều traces. Không ép mọi quan hệ thành một cây parent-child đơn giản. Khi UI hiển thị links, dùng chúng để hiểu quan hệ nhân quả bổ sung.


---

## 13. Liên kết trace với logs và metrics

### 13.1. Trace ID trong logs

Khi ứng dụng ghi logs có trace context, một log record có thể chứa:

~~~json
{
  "timestamp": "2026-12-08T07:00:02Z",
  "level": "error",
  "service": "checkout-api",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "message": "payment provider timeout"
}
~~~

Trace ID và Span ID giúp liên kết log với span tương ứng. Đảm bảo định dạng ID, chữ hoa/thường và field mapping nhất quán giữa logger, collector và datasource.

### 13.2. Từ trace sang logs trong Grafana

Nếu Grafana được cấu hình **trace-to-logs** hoặc data links phù hợp, người dùng có thể mở Loki logs liên quan từ span. Kiểm tra:

- Tempo datasource UID.
- Loki datasource UID.
- Mapping Trace ID/Span ID.
- Labels cần truyền, như service và environment.
- Time range quanh span.
- Quyền truy cập cả hai datasource.

Không giả định mọi phiên bản hoặc mọi plugin có cùng UI/cấu hình trace-to-logs.

### 13.3. Từ logs sang trace

Một log có trace_id có thể tạo link mở Tempo trace. Khi mở, hãy kiểm tra trace ID có tồn tại trong retention và người dùng có quyền. Nếu trace không có, có thể do sampling, propagation hoặc retention.

### 13.4. Metrics và exemplars

Một số metrics backend/instrumentation có thể phát **exemplars** chứa trace ID tham chiếu đến một trace mẫu. Người xem có thể đi từ spike metric sang trace tương ứng khi Grafana và datasource được cấu hình.

Exemplar là một liên kết tới ví dụ trace, không phải toàn bộ population. Một exemplar chậm không tự đại diện p95/p99 của mọi requests.

### 13.5. Trace không thay thế metrics

Trace giúp xem đường đi và chi tiết một request; metrics phù hợp theo dõi xu hướng/aggregate trên population lớn. Dùng metrics để phát hiện spike, trace để điều tra ví dụ cụ thể, logs để đọc nội dung sự kiện.

---

## 14. Thực hành đọc một span trong Trace view

Giả sử bạn có Trace ID từ một alert. Mục tiêu là xác định service nào tạo span, operation nào thất bại, event nào ghi exception và status có phù hợp không.

1. Mở Grafana Explore và chọn Tempo.
2. Nhập Trace ID hoặc tìm theo service/time range.
3. Mở trace và xác định root span.
4. Chọn span có duration bất thường hoặc Status ERROR.
5. Đọc Resource attributes: service.name, service.version, environment, pod/region nếu có.
6. Đọc Span attributes: method, route, status code, peer address, database/RPC operation.
7. Mở Events và sắp theo timestamp.
8. So exception event với status description.
9. Mở parent và child spans để tìm nơi bắt đầu latency/error.
10. Từ trace ID mở Loki logs liên quan.
11. So metrics của service trong cùng time range.
12. Ghi nhận giả thuyết và bằng chứng, không suy diễn nguyên nhân chỉ từ một status code.

### 14.1. Bảng ghi nhận điều tra

| Trường | Giá trị cần ghi | Vì sao |
| --- | --- | --- |
| Trace ID | ID đầy đủ | Tái lập điều tra |
| Root service | service.name | Xác định entry point |
| Span lỗi | Span ID/name | Khoanh operation |
| Resource | version, environment, instance | Tìm phạm vi triển khai |
| Span attributes | method/route/status/dependency | Hiểu operation |
| Event | name, timestamp, exception fields | Xem sự kiện trong span |
| Span status | UNSET/OK/ERROR | Đọc kết quả tracing |
| Parent/child | Span relationships | Tìm nơi phát sinh vấn đề |
| Logs | Trace ID/Span ID | Bổ sung message/stack |
| Metrics | latency/error/traffic | Xác định mức độ population |

---

## 15. Những sai lệch thường gặp và cách chẩn đoán

### 15.1. Resource attributes trống

**Triệu chứng:** Trace view có spans nhưng không thấy service.name hoặc version.

**Kiểm tra:**
- SDK có cấu hình Resource không?
- Auto-instrumentation có đặt service name mặc định không?
- Resource detector có chạy?
- Collector có drop Resource attributes?
- Exporter/backend có giữ chúng?
- Trace được tạo bởi SDK cũ hay service chưa instrument?

**Xử lý:** Sửa Resource configuration ở nguồn/collector, tạo trace mới trong staging và xác minh. Dữ liệu cũ đã lưu không tự đổi.

### 15.2. Service name bị dùng chung

**Triệu chứng:** Nhiều service khác nhau đều hiển thị service.name = unknown_service hoặc cùng một tên generic.

**Nguyên nhân:** SDK default, env vars dùng chung hoặc pipeline gán một Resource cố định cho nhiều services.

**Xử lý:** Cấp service.name ổn định theo service logic; service.version và instance ID ở field riêng; xác minh collector không ghi đè sai.

### 15.3. HTTP 503 nhưng Span Status UNSET

**Triệu chứng:** Span attributes có response status code 503, nhưng status không phải ERROR.

**Kiểm tra:** Span Kind, semantic convention version, SDK mapping, code path có set status hay không và attribute type.

**Xử lý:** Xác định đây có phải mapping gap theo convention đang dùng. Không sửa bằng cách suy luận mọi span có 503 đều cần ERROR mà không xét role.

### 15.4. Exception event nhưng status OK

**Triệu chứng:** Trace có event exception, status lại OK hoặc UNSET.

**Nguyên nhân có thể:** Exception bị catch/retry thành công; instrumentation ghi event nhưng parent operation không lỗi; hoặc status bị đặt sai.

**Xử lý:** Xem thời điểm exception, child spans sau đó, final response và business outcome. Xác nhận status semantics của operation.

### 15.5. Status ERROR nhưng không có event

**Triệu chứng:** Span được đánh dấu ERROR nhưng Events trống.

**Nguyên nhân:** Error được trả qua response code, instrumentation không record exception, event bị filter, sampling/export pipeline giới hạn.

**Xử lý:** Xem status description, HTTP/RPC attributes, child spans và logs; không coi thiếu event là trace không hợp lệ.

### 15.6. TraceQL không tìm được attribute đang nhìn thấy trong UI

**Kiểm tra:**
- Attribute nằm trong Resource, Span hay Event?
- Key chính xác và kiểu dữ liệu?
- Query scope có đúng?
- Field có được backend hỗ trợ search/index?
- Dữ liệu đã được ingest trước query chưa?
- Attribute có chỉ xuất hiện ở span khác trong cùng trace?

**Xử lý:** Dùng query editor/autocomplete, tìm theo Trace ID, kiểm tra span cụ thể và xem cấu hình backend search.

### 15.7. Không thấy child span của downstream

**Nguyên nhân có thể:** Context propagation sai, instrumentation thiếu, sampling, collector drop hoặc span link thay vì parent-child.

**Xử lý:** Kiểm tra cả hai service, trace context headers/message metadata, sampling và pipeline. Không kết luận downstream không được gọi chỉ vì cây trace thiếu node.

### 15.8. Resource khác nhau trong cùng trace

Điều này thường hợp lệ khi trace đi qua nhiều services/processes. Hãy so Resource của từng span với operation name và span kind; không cố làm tất cả Resource giống nhau.

### 15.9. Trace không mở được

Kiểm tra Trace ID, Tempo datasource, tenant, permissions, retention, backend availability và sampling. Nếu link từ Loki sai định dạng ID, query có thể không tìm thấy trace dù trace tồn tại.


## 16. Case study 1 — Resource attributes cho thấy sai service

### Bối cảnh

Một trace có root span từ gateway, child span xử lý checkout và một span gọi payment. Khi mở Trace view, cả ba spans đều có service.name = gateway.

### Điều tra

1. So từng span's Resource attributes.
2. Xác định spans được tạo bởi process nào.
3. Kiểm tra SDK service name ở gateway, checkout-api và payment-api.
4. Kiểm tra collector Resource processor có gán một giá trị tĩnh cho mọi spans không.
5. Kiểm tra auto-instrumentation agent và environment variables.
6. So trace mới sau khi sửa ở staging.

### Kết luận

Parent-child không quyết định Resource. Nếu mỗi service tạo spans của nó, Resource cần nhận diện đúng producer. Gán cùng service.name cho toàn trace làm sai phân tích service ownership.

---

## 17. Case study 2 — HTTP 503 nhưng không thấy ERROR

### Bối cảnh

Một HTTP CLIENT span có http.response.status_code = 503, nhưng Span Status hiển thị UNSET.

### Điều tra

- Xác nhận span kind là CLIENT.
- Kiểm tra semantic convention và SDK version.
- Kiểm tra response code có đúng integer 503.
- Xem instrumentation có đặt status theo convention hay không.
- So với server span của payment-api.
- Xem status description và exception event.

### Kết luận

HTTP response code và Span Status là hai trường khác nhau. Có thể là mapping gap, schema cũ hoặc behavior instrumentation. Cần xử lý theo convention/role của span, không đổi status dựa trên một quy tắc chung cho mọi giao thức.

---

## 18. Case study 3 — Exception event không đồng nghĩa operation thất bại

### Bối cảnh

Span của checkout-api có event exception TimeoutException ở lần gọi đầu. Sau đó child span retry thành công và root span trả HTTP 200.

### Điều tra

- Đọc event timestamp.
- Xem child spans sau event.
- Kiểm tra retry count/final response.
- Xem status của child và parent.
- Đối chiếu logs theo trace ID.

### Kết luận

Exception là một sự kiện đã xảy ra, nhưng operation cuối cùng có thể được phục hồi. Phân loại dựa trên final outcome và convention của từng span.

---

## 19. Case study 4 — TraceQL không tìm được status code

### Bối cảnh

Trace view hiển thị http.response.status_code = 503, nhưng query TraceQL theo span.http.response.status_code trả rỗng.

### Nguyên nhân có thể

- UI đang hiển thị Resource hoặc event field chứ không phải span field.
- Query scope sai.
- Field type là string thay vì integer.
- Backend search/index chưa hỗ trợ hoặc chưa cấu hình field.
- Query time range/service scope sai.
- Grafana/Tempo version dùng syntax khác.

### Khắc phục

- Mở đúng span và xác nhận attribute scope/type.
- Dùng autocomplete trong TraceQL editor.
- Tìm trực tiếp theo Trace ID.
- Kiểm tra cấu hình searchable attributes của Tempo.
- Test query trên một trace mẫu mới.

---

## 20. Case study 5 — Thiếu child spans do propagation

### Bối cảnh

Checkout span gọi payment-api nhưng Trace view chỉ có checkout spans; không có payment child/server span.

### Kiểm tra

- Request có truyền W3C traceparent không?
- Client instrumentation có inject context?
- Payment server instrumentation có extract context?
- Có async/message boundary không?
- Sampling policy ở hai services có nhất quán không?
- Collector/exporter có drop spans?
- Hai spans có thể liên kết qua span link thay vì parent-child không?

### Kết luận

Trace không đầy đủ có thể do context propagation hoặc pipeline. Không thể kết luận payment-api không nhận request chỉ từ một cây trace thiếu child.

---

## 21. Case study 6 — Resource version bị thiếu sau deployment

### Bối cảnh

Service.name đúng nhưng service.version rỗng ở một số pods sau rollout.

### Nguyên nhân

Một số deployments không đặt version env var; một số pods dùng SDK cũ; collector chỉ enrich một phần resource.

### Cải tiến

- Chuẩn hóa version injection trong deployment manifest.
- Xác minh Resource detector/SDK.
- Kiểm tra từng instance.
- Dùng trace mẫu từ từng version.
- Không dùng span attribute tùy tiện để thay Resource version nếu nó mô tả service producer.

---

## 22. Case study 7 — Trace có ERROR ở child nhưng root span thành công

### Bối cảnh

Một child span gọi cache bị ERROR; service fallback sang database và trả kết quả thành công.

### Diễn giải

- Child span phản ánh lỗi cache call.
- Root span có thể vẫn UNSET/OK nếu operation tổng thể thành công.
- Cần xác định lỗi cache có tác động latency/capacity không.
- Không gộp status mọi spans thành “request thất bại”.

Dashboard có thể đếm số spans ERROR, nhưng metric user-facing availability cần dựa trên request outcome/SLI phù hợp.

---

## 23. Case study 8 — Exception details không có vì sampling/redaction

### Bối cảnh

Một trace có status ERROR nhưng event exception/stacktrace không xuất hiện.

### Điều tra

- SDK có record exception không?
- Collector có filter event/attributes?
- Redaction policy có loại stacktrace?
- Tail/head sampling có giữ trace không?
- Backend có giới hạn event payload?
- Các spans liên quan có export thành công?

### Kết luận

Thiếu exception event không chứng minh không có exception. Có thể trace pipeline đã lọc hoặc sampling. Dữ liệu nhạy cảm cũng có thể được redaction có chủ đích.

---

## 24. Quy trình thực hành A — Kiểm tra Resource và Span attributes

**Mục tiêu:** Nhận diện đúng producer và operation.

1. Chọn một trace có nhiều services trong Grafana Tempo.
2. Mở root span và ghi Resource service.name/version/environment.
3. Chọn một child span thuộc service khác.
4. So Resource attributes của child.
5. Đọc Span Kind và operation name.
6. Đọc HTTP/RPC/database attributes.
7. Phân biệt field ở Resource với field ở Span.
8. Kiểm tra kiểu dữ liệu.
9. Ghi lại những fields thiếu và xác định chúng có áp dụng cho span không.
10. Tạo ghi chú về instrumentation/collector nếu metadata sai.

**Tiêu chí đạt:** Không gán Resource của parent cho child và không nhầm operation fields thành producer identity.

---

## 25. Quy trình thực hành B — Đọc event và status

**Mục tiêu:** Giải thích exception và outcome của span.

1. Chọn span có status ERROR hoặc exception event.
2. Đọc start/end time và duration.
3. Mở Events.
4. Ghi event name, timestamp và attributes.
5. Đọc Span Status và status description.
6. Đối chiếu HTTP/RPC response code.
7. Xem parent/child spans trước và sau event.
8. Xác định exception có được catch/retry hay không.
9. Mở logs theo Trace ID.
10. Viết kết luận phân biệt event, protocol code và Span Status.

**Tiêu chí đạt:** Không kết luận mọi exception event đều là operation failure hoặc mọi status ERROR đều phải có stacktrace.

---

## 26. Quy trình thực hành C — Tìm kiếm bằng TraceQL

**Mục tiêu:** Tìm candidate traces theo Resource và Span attributes.

1. Mở Explore với Tempo.
2. Xác nhận TraceQL editor và version.
3. Dùng một query tìm service Resource.
4. Mở một trace kết quả.
5. Xác nhận đúng scope của Resource attribute.
6. Dùng query status code nếu backend hỗ trợ.
7. Thử một field có type string và một field integer trong trace mẫu.
8. Xác minh autocomplete và search/index config.
9. So kết quả với truy vấn trực tiếp theo Trace ID.
10. Ghi lại syntax đã kiểm chứng theo version.

**Tiêu chí đạt:** Biết giới hạn của search/index và không coi mọi attributes/events đều searchable giống nhau.

---

## 27. Quy trình thực hành D — Liên kết logs và metrics

**Mục tiêu:** Đi từ một trace lỗi tới logs và xu hướng hệ thống.

1. Chọn trace có status ERROR.
2. Sao chép Trace ID.
3. Mở Loki Explore với service/environment tương ứng.
4. Tìm logs có trace_id.
5. Đọc event/log timestamps.
6. Mở dashboard metrics cùng time range.
7. So error ratio, request rate và latency.
8. Nếu có exemplar, thử mở trace tham chiếu từ metric.
9. Ghi rõ trace là một request sample, không đại diện toàn bộ population.
10. Xác định thêm dữ liệu cần thiết trước khi kết luận root cause.

**Tiêu chí đạt:** Kết hợp metrics để đánh giá population, logs để đọc message và traces để xem request path.

---

## 28. Checklist kiểm tra trace metadata

### Resource

- [ ] service.name có giá trị ổn định, nhận diện đúng service.
- [ ] service.version có mặt khi cần so sánh releases.
- [ ] deployment.environment.name phân biệt production/staging.
- [ ] service.instance.id và Kubernetes attributes có scope đúng.
- [ ] Không gắn request-specific values vào Resource.
- [ ] Resource detector và Collector processors được xác minh.
- [ ] Không có secrets/PII trong Resource.

### Span attributes

- [ ] HTTP/RPC/database attributes đúng semantic convention.
- [ ] Span Kind đúng vai trò CLIENT/SERVER/INTERNAL/PRODUCER/CONSUMER.
- [ ] Kiểu dữ liệu numeric/boolean/string được giữ đúng.
- [ ] Route template không chứa IDs nhạy cảm.
- [ ] Không ghi raw SQL/payload/token không cần thiết.
- [ ] Custom attributes có namespace và naming ổn định.

### Events

- [ ] Event name có ý nghĩa.
- [ ] Event timestamp nằm trong lifecycle phù hợp.
- [ ] Exception attributes đúng convention.
- [ ] Retry/fallback events không bị nhầm thành child spans.
- [ ] Không giả định mọi logs tự trở thành span events.
- [ ] Sampling/filtering/redaction được xem xét khi event thiếu.

### Status

- [ ] Hiểu UNSET khác OK và ERROR.
- [ ] Không coi UNSET là Healthy.
- [ ] Phân biệt Span Status với HTTP/RPC status codes.
- [ ] Mapping xem xét Span Kind và convention version.
- [ ] Exception đã catch/retry không bị đánh dấu lỗi sai.
- [ ] Child status và root status được đọc riêng.

### Grafana/Tempo

- [ ] Trace ID và datasource/tenant đúng.
- [ ] Trace timeline, Resource, Span attributes, Events và Status được xem.
- [ ] TraceQL query đúng scope/type/version.
- [ ] Search/index limitations được hiểu.
- [ ] Logs/metrics links được kiểm tra.
- [ ] Quyền truy cập Tempo/Loki phù hợp.
- [ ] Freshness, sampling và retention được xem xét.

---

## 29. Câu hỏi tự kiểm tra

### Câu 1 — Resource

Resource attributes mô tả điều gì trong OpenTelemetry?

### Câu 2 — Span attributes

HTTP method và response status nên thuộc Resource hay Span attributes?

### Câu 3 — Producer identity

Một trace có gateway và payment-api. Có phải mọi spans đều phải có cùng service.name không?

### Câu 4 — Service version

service.version nên nhận diện phiên bản nào?

### Câu 5 — Environment

Kubernetes namespace và deployment environment có nhất thiết là cùng một giá trị không?

### Câu 6 — Event

Một span event có những thành phần cốt lõi nào?

### Câu 7 — Event vs child span

Một event retry có duration riêng như child span không?

### Câu 8 — Exception

Exception event có tự động làm Span Status thành ERROR trong mọi instrumentation không?

### Câu 9 — Status UNSET

UNSET có nghĩa request chắc chắn thành công không?

### Câu 10 — Status OK

Span Status OK có giống HTTP 200 không?

### Câu 11 — HTTP 503

http.response.status_code = 503 có tự động bảo đảm mọi span đều status ERROR không?

### Câu 12 — HTTP 4xx

Vì sao phải xem Span Kind và semantic convention khi đọc 4xx?

### Câu 13 — gRPC

rpc.grpc.status_code và Span Status có phải cùng một field không?

### Câu 14 — Exception được catch

Một exception được catch, retry thành công. Có nên tự động đánh dấu parent span ERROR không?

### Câu 15 — Root/child

Child span ERROR nhưng root span OK/UNSET có thể hợp lệ không?

### Câu 16 — Resource sai

Nếu service.name là unknown_service, có nên đổi tên span trong Grafana để sửa metadata không?

### Câu 17 — Resource scope

service.name thường thuộc scope nào?

### Câu 18 — HTTP route

Vì sao nên dùng route template thay path chứa order ID?

### Câu 19 — Event timestamp

Event timestamp giúp hiểu điều gì trong span lifecycle?

### Câu 20 — TraceQL scope

Resource attribute và Span attribute có thể cần scope khác nhau trong TraceQL không?

### Câu 21 — Searchable attributes

Có phải mọi custom attributes đều được Tempo index và tìm kiếm nhanh như nhau không?

### Câu 22 — Attribute type

Status code được biến từ integer 503 thành string "503" có thể ảnh hưởng gì?

### Câu 23 — Sampling

Không thấy child span trong trace có chứng minh downstream không được gọi không?

### Câu 24 — Propagation

Trace context propagation sai có thể gây hậu quả gì?

### Câu 25 — Span links

Span links có luôn tương đương parent-child không?

### Câu 26 — Logs

Trace ID trong log giúp ích gì?

### Câu 27 — Exemplars

Một exemplar dẫn tới trace có đại diện toàn bộ request population không?

### Câu 28 — Redaction

Ẩn attribute trên Grafana UI có xóa dữ liệu đã lưu trong Tempo không?

### Câu 29 — Collector

Nếu Resource attributes bị mất, nên kiểm tra những thành phần nào?

### Câu 30 — Error status

Span status ERROR nhưng không có exception event có thể xảy ra không?

---

## 30. Đáp án tham khảo

1. Resource mô tả entity/producer tạo telemetry như service, process, host, container, cloud resource.
2. Thường là Span attributes vì chúng mô tả operation/request cụ thể.
3. Không. Mỗi service/process tạo spans có Resource tương ứng.
4. Phiên bản của service logic, không phải ID của từng pod.
5. Không. Namespace là Kubernetes grouping; environment là môi trường deployment theo convention.
6. Event name, timestamp và attributes.
7. Không. Event là mốc thời gian, không có duration độc lập như span.
8. Không. Exception event và Span Status là hai thành phần riêng; instrumentation quyết định status theo outcome/convention.
9. Không. UNSET chỉ nói status chưa được đặt rõ.
10. Không. OK là Span Status; HTTP 200 là protocol response code.
11. Không. Mapping phụ thuộc span kind, convention và instrumentation.
12. 4xx có thể là client error trên server span nhưng là kết quả lỗi của client operation; cần xem role/convention.
13. Không. RPC code mô tả protocol result; Span Status là tracing status.
14. Không mặc định. Nếu operation cuối cùng hoàn thành đúng contract, exception tạm thời có thể được xử lý.
15. Có. Child operation có thể lỗi nhưng parent fallback thành công.
16. Không. Sửa Resource ở SDK/collector; đổi span name không sửa producer identity.
17. Resource scope.
18. Route template giảm cardinality và tránh lộ ID trong path.
19. Thời điểm event xảy ra trong duration của span.
20. Có. Cần chỉ rõ resource, span hoặc event scope theo query syntax.
21. Không. Index/search support phụ thuộc cấu hình Tempo và backend.
22. Numeric comparison/filter có thể không hoạt động như mong đợi do khác type.
23. Không. Sampling, propagation hoặc collector/exporter drop có thể làm trace thiếu spans.
24. Spans có thể thành traces rời hoặc mất quan hệ parent-child.
25. Không. Links thể hiện quan hệ tham chiếu/nhân quả bổ sung, không nhất thiết là cây.
26. Liên kết log record với trace/span để mở điều tra tương ứng.
27. Không. Exemplar là một trace mẫu, không đại diện toàn bộ population.
28. Không. Cần redaction ở nguồn/pipeline và quản lý dữ liệu backend.
29. SDK Resource config, detectors, receiver, processors, exporter, backend ingest.
30. Có. Ví dụ HTTP 503 hoặc lỗi protocol được đánh dấu ERROR mà không có exception event.

---

## 31. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| service.name trống | SDK/Resource detector chưa cấu hình | Kiểm tra Resource ở trace mới |
| Nhiều services có cùng service.name | Env/config dùng chung hoặc collector ghi đè | So từng Resource và pipeline |
| service.version không đồng nhất | Deployment/SDK versions khác nhau | Kiểm tra từng instance |
| Thiếu Kubernetes attributes | Collector enrichment hoặc quyền metadata | Kiểm tra resource detection processor |
| HTTP status có nhưng Status UNSET | Mapping/instrumentation/convention | Xem Span Kind và SDK version |
| Status ERROR nhưng không có event | Error không phải exception hoặc event bị lọc | Xem response code/status description/logs |
| Event exception nhưng root OK | Exception được catch/retry | Xem child spans và final outcome |
| TraceQL query trả rỗng | Sai scope/type/index/query syntax | Mở trace mẫu, autocomplete |
| Không thấy child span | Propagation, sampling hoặc exporter drop | Kiểm tra cả hai services và collector |
| Một trace có nhiều Resources | Trace qua nhiều processes/services | Đối chiếu service.name của từng span |
| Trace ID trong log không mở được | ID mapping, retention, sampling, permissions | Kiểm tra Loki field và Tempo datasource |
| Trace view thiếu events | SDK không record, processor filter, limits | Kiểm tra pipeline |
| Status code thành string | Transform/schema mismatch | Kiểm tra OTLP attributes type |
| Route cardinality cao | Dùng raw URL/path IDs | Dùng route template |
| SQL lộ literal | Instrumentation ghi statement nhạy cảm | Redact/normalize tại nguồn |
| Không tìm được custom attribute | Field chưa index hoặc scope sai | Kiểm tra Tempo search config |
| Exemplar mở trace không được | Trace đã hết retention hoặc sampling | Kiểm tra backend và link ID |
| Root status khác child | Fallback/catch hoặc mapping | Đọc từng span riêng |
| Trace tách thành nhiều phần | Trace context propagation lỗi | Kiểm tra W3C traceparent |
| Logs link sai datasource | UID/mapping không đúng | Kiểm tra trace-to-logs config |
| Resource cũ không đổi sau sửa | Trace cũ đã lưu | Tạo trace mới và so sánh |
| Span duration lớn nhưng không có child | Chờ network/queue hoặc thiếu instrumentation | Xem events, links và logs |
| RPC status không khớp Span Status | Protocol mapping/version | Đối chiếu RPC convention |
| Dữ liệu nhạy cảm trong attributes | Thiếu redaction | Sửa SDK/collector pipeline |

---

## 32. Tổng kết

Khi kiểm tra trace trong Grafana, hãy đọc dữ liệu theo đúng scope:

- **Resource attributes** nhận diện producer: service, version, environment, instance, Kubernetes và cloud.
- **Span attributes** mô tả operation: HTTP, RPC, database, messaging, peer và business context.
- **Span events** đánh dấu một sự kiện có timestamp trong vòng đời span, như exception hoặc retry.
- **Span Status** là trạng thái tracing UNSET/OK/ERROR, không phải HTTP/RPC status code.

Một exception event không tự chứng minh operation thất bại; status ERROR không bắt buộc phải có stacktrace; UNSET không đồng nghĩa Healthy. HTTP 4xx/5xx cần được đọc cùng Span Kind và semantic convention. Resource của các services khác nhau trong cùng trace là điều bình thường.

Quy trình điều tra nên là:

**Mở trace → xác định Resource producer → đọc operation attributes → xem Events/timestamps → kiểm tra Span Status và protocol codes → so parent/child → liên kết logs/metrics → xác minh instrumentation và pipeline.**

Tài liệu tham khảo chính thức:

- [OpenTelemetry — Traces concepts](https://opentelemetry.io/docs/concepts/signals/traces/)
- [OpenTelemetry — Resources](https://opentelemetry.io/docs/concepts/resources/)
- [OpenTelemetry — Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/)
- [OpenTelemetry — Span status](https://opentelemetry.io/docs/specs/otel/trace/api/#set-status)
- [OpenTelemetry — Semantic conventions](https://opentelemetry.io/docs/specs/semconv/)
- [OpenTelemetry — HTTP semantic conventions](https://opentelemetry.io/docs/specs/semconv/http/)
- [OpenTelemetry — RPC semantic conventions](https://opentelemetry.io/docs/specs/semconv/rpc/)
- [OpenTelemetry — Exception conventions](https://opentelemetry.io/docs/specs/semconv/exceptions/exceptions-spans/)
- [OpenTelemetry — Kubernetes resource attributes](https://opentelemetry.io/docs/specs/semconv/resource/k8s/)
- [Grafana — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/)
- [Grafana — Explore traces](https://grafana.com/docs/grafana/latest/explore/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
- [Grafana Tempo — Search](https://grafana.com/docs/tempo/latest/traceql/search/)
- [Grafana Tempo — Trace to logs](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/)
- [Grafana — Correlations](https://grafana.com/docs/grafana/latest/administration/correlations/)

---

