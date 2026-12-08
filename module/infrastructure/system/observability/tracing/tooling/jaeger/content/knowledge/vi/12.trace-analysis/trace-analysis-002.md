# Xem thuộc tính, sự kiện, trạng thái lỗi và thông tin tài nguyên của span

Khi mở một trace trong Jaeger, mỗi span cho biết một operation đã diễn ra ở đâu, trong khoảng thời gian nào và kết quả ra sao. Để hiểu vì sao request chậm hoặc thất bại, cần đọc đúng bốn nhóm dữ liệu: **Attributes** mô tả operation, **Span Events** ghi lại những sự kiện tại một thời điểm, **Status** biểu thị kết quả của span và **Resource** nhận diện service hoặc tiến trình tạo ra span.

Jaeger v2 sử dụng OpenTelemetry trace data model và hiển thị các thuật ngữ OpenTelemetry trong giao diện. Điều này quan trọng khi đọc tài liệu cũ: Attributes từng được gọi là Tags, Span Events từng được gọi là Span Logs và Resource từng được gọi là Process trong các định dạng Jaeger legacy. Các khái niệm có quan hệ tương ứng nhưng tên gọi khác nhau. [Jaeger v2 — Terminology](https://www.jaegertracing.io/docs/2.23/architecture/terminology/).

Bài học này hướng dẫn đọc bốn nhóm dữ liệu đó, xác định thông tin hữu ích khi điều tra lỗi và latency, bổ sung thuộc tính/sự kiện bằng OpenTelemetry Java API, rồi đối chiếu kết quả trong Jaeger UI. Phạm vi là Jaeger v2 làm backend nhận trace qua OTLP, lưu trữ và phục vụ truy vấn; chất lượng phân tích phụ thuộc vào instrumentation và dữ liệu mà ứng dụng gửi lên.

## 1. Cấu trúc dữ liệu của một span

Một span đại diện cho một đơn vị công việc có thời điểm bắt đầu và kết thúc, ví dụ xử lý HTTP request, gọi database, gửi message hoặc tính toán một bước nghiệp vụ. Nhiều span có thể được lồng theo quan hệ cha-con để tạo thành trace.

Một span OpenTelemetry có các thành phần chính:

| Thành phần | Ý nghĩa | Câu hỏi khi phân tích |
|---|---|---|
| Name | Tên operation | Span đang mô tả công việc gì? |
| Span Context | TraceId, SpanId, trace flags và trace state | Span thuộc trace nào và có sampling decision gì? |
| Parent | Span cha nếu có | Operation được gọi từ đâu? |
| Kind | Vai trò của span như SERVER, CLIENT, INTERNAL, PRODUCER hoặc CONSUMER | Đây là xử lý inbound, outbound hay nội bộ? |
| Start/End time | Thời điểm bắt đầu và kết thúc | Operation kéo dài bao lâu? |
| Attributes | Key/value mô tả operation | Request, dependency hoặc kết quả có đặc điểm gì? |
| Events | Các điểm xảy ra có timestamp | Điều gì đã xảy ra trong lúc span chạy? |
| Links | Liên kết tới span khác | Có quan hệ nhân quả nào ngoài mô hình cha-con? |
| Status | Unset, Ok hoặc Error | Operation có được đánh dấu thất bại không? |
| Resource | Thực thể tạo ra telemetry | Span đến từ service, instance, pod hay host nào? |

Có thể hình dung một span như sau:

~~~text
Trace
  |
  +-- Span: POST /orders/{orderId}
        Context:
          trace_id = ...
          span_id  = ...
          parent   = ...
        Resource:
          service.name = checkout-api
          service.version = 2.4.1
          k8s.namespace.name = commerce
        Attributes:
          http.request.method = POST
          http.route = /orders/{orderId}
          http.response.status_code = 503
        Events:
          order.validation.started
          exception
        Status:
          ERROR
~~~

Các nhóm dữ liệu bổ sung cho nhau. Attribute mô tả operation, event đánh dấu một thời điểm, status cho biết kết quả và Resource cho biết nguồn phát sinh span. Không nên dồn tất cả thông tin vào một nhóm duy nhất. [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/).

## 2. Attributes: thuộc tính mô tả operation

Attributes là các cặp key/value được gắn vào span. Chúng mô tả đặc điểm của operation và giúp người vận hành lọc, tìm kiếm, nhóm hoặc so sánh các span.

Ví dụ một span xử lý HTTP có thể có:

~~~text
http.request.method = "POST"
http.route = "/orders/{orderId}"
http.response.status_code = 503
server.address = "orders.internal"
server.port = 8080
error.type = "java.net.SocketTimeoutException"
~~~

Một span database có thể có các thuộc tính mô tả hệ quản trị, operation và đích kết nối. Một span nghiệp vụ có thể có thuộc tính như loại đơn hàng, phương thức thanh toán hoặc nhóm xử lý, miễn là các giá trị được phép thu thập.

### 2.1. Chọn thuộc tính có ý nghĩa

Một thuộc tính hữu ích thường trả lời được ít nhất một câu hỏi điều tra:

- Request sử dụng HTTP method và route nào?
- Service gọi tới dependency nào?
- Database operation thuộc loại nào?
- Kết quả giao thức là gì?
- Operation lỗi theo loại exception nào?
- Request chạy ở môi trường hoặc phiên bản nào?

Ưu tiên OpenTelemetry Semantic Conventions khi có quy ước tương ứng. Các convention chuẩn hóa tên thuộc tính để nhiều ngôn ngữ, framework và backend có thể hiểu cùng một ý nghĩa. Ví dụ, HTTP instrumentation nên dùng các thuộc tính HTTP đã được quy định thay vì tự đặt những key không thống nhất. [OpenTelemetry — Trace semantic conventions](https://opentelemetry.io/docs/specs/semconv/general/trace/).

| Nhóm | Ví dụ thuộc tính | Công dụng |
|---|---|---|
| HTTP | http.request.method, http.route, http.response.status_code | Xác định loại request và kết quả HTTP |
| Network | server.address, server.port, network.protocol.name | Nhận diện đích hoặc giao thức |
| Database | db.system.name, db.operation.name | Phân tích dependency database |
| Error | error.type | Phân loại lỗi của operation |
| Application | order.type, payment.method | Phân tích luồng nghiệp vụ |
| Runtime/SDK | telemetry.sdk.language, telemetry.sdk.name, telemetry.sdk.version | Nhận diện công cụ tạo telemetry |

Tên thuộc tính cụ thể phụ thuộc phiên bản Semantic Conventions và loại instrumentation. Khi nâng cấp OpenTelemetry SDK hoặc instrumentation library, hãy kiểm tra migration notes vì một số key cũ có thể được thay thế hoặc đánh dấu deprecated.

### 2.2. Attribute mô tả toàn bộ operation, event đánh dấu thời điểm

Dùng attribute khi dữ liệu mô tả span nói chung, ví dụ route, HTTP method, loại database hoặc loại thanh toán. Dùng event khi cần biết một điều đã xảy ra tại thời điểm cụ thể, ví dụ bắt đầu retry, nhận callback hoặc hoàn tất bước xác thực.

Ví dụ:

| Thông tin | Nên dùng | Lý do |
|---|---|---|
| HTTP method là POST | Span attribute | Mô tả operation |
| Route là /orders/{orderId} | Span attribute | Mô tả request |
| Bắt đầu retry lần thứ hai | Span event | Là một điểm xảy ra trong thời gian span |
| Nhận kết quả thanh toán | Span event | Có timestamp riêng |
| Loại payment provider | Span attribute | Mô tả operation |
| Exception xảy ra | Exception event và Error status khi phù hợp | Có thời điểm và kết quả lỗi |

Nếu một giá trị thay đổi nhiều lần trong một span, không ghi đè attribute liên tục rồi kỳ vọng có thể khôi phục lịch sử. Dùng event cho từng lần thay đổi có ý nghĩa.

### 2.3. Cardinality và kích thước thuộc tính

Attributes có thể làm trace dễ điều tra hơn, nhưng số lượng giá trị duy nhất quá lớn sẽ làm tăng chi phí lưu trữ và khiến việc truy vấn khó kiểm soát.

Các ví dụ cần cân nhắc:

- order.id có giá trị gần như khác nhau cho từng request.
- user.id có thể tạo cardinality rất cao.
- URL đầy đủ có thể chứa query string biến thiên.
- SQL statement có thể chứa literal hoặc dữ liệu nhạy cảm.
- request body hoặc response body có thể rất lớn.

Hãy ưu tiên các thuộc tính có giá trị phân loại ổn định như http.route, db.system.name, error.type hoặc payment.method. Nếu cần correlation ID hoặc order ID để điều tra một trường hợp cụ thể, đánh giá chính sách retention, indexing và bảo vệ dữ liệu của backend trước khi thu thập rộng rãi.

Không dùng span name làm nơi chứa ID biến thiên. Ví dụ, dùng **GET /orders/{orderId}** thay cho một tên span mới cho từng order. Attribute có thể giữ ID nếu thật sự cần và được cho phép, còn tên span nên đại diện cho lớp operation ổn định.

### 2.4. Không đưa dữ liệu nhạy cảm vào span

Trace có thể được nhiều nhóm vận hành truy cập và có thể tồn tại lâu trong storage. Tránh ghi:

- Password, access token, API key, session cookie hoặc private key.
- Số thẻ thanh toán và thông tin xác thực.
- Nội dung request/response chứa dữ liệu cá nhân.
- SQL có literal chứa thông tin người dùng.
- Stack trace hoặc exception message có dữ liệu nhạy cảm nếu chưa được kiểm soát.

Dùng allowlist thuộc tính thay vì thu thập mọi header hoặc payload. Nếu cần giữ một mã tham chiếu, hãy ưu tiên mã đã được pseudonymize hoặc mã không tiết lộ danh tính.

## 3. Span Events: sự kiện xảy ra trong thời gian span

Span Event là một annotation có timestamp gắn vào span. Nó biểu diễn một sự kiện có ý nghĩa xảy ra tại một thời điểm trong operation, thay vì mô tả toàn bộ operation.

Ví dụ một span xử lý đơn hàng có thể ghi:

~~~text
Span: checkout.process
  22:10:01.120  order.validation.started
  22:10:01.145  payment.authorization.started
  22:10:01.390  payment.authorization.completed
  22:10:01.410  order.persisted
~~~

Mỗi event có tên, timestamp và có thể có các attribute riêng. Event giúp trả lời câu hỏi “điều gì đã xảy ra trong lúc span chạy?” mà không cần tạo một span con cho mọi điểm kiểm tra nhỏ.

### 3.1. Khi nào nên dùng event?

Dùng event khi occurrence có thời điểm riêng và không cần một span mới có duration:

- Một lần retry bắt đầu.
- Một trạng thái nghiệp vụ thay đổi.
- Một callback quan trọng được nhận.
- Một exception phát sinh trong operation.
- Một bước xác thực hoàn thành.
- Một message được xác nhận hoặc chuyển sang dead-letter queue.

Dùng span con khi công việc có thời gian bắt đầu/kết thúc riêng hoặc là một sub-operation đáng phân tích độc lập, chẳng hạn gọi payment gateway, chạy SQL query hoặc gọi service khác.

Dùng attribute khi thông tin mô tả operation nói chung và không cần timestamp riêng. Không tạo event cho mọi dòng log hoặc mọi vòng lặp; quá nhiều event làm trace lớn và khó đọc.

### 3.2. Thêm event bằng OpenTelemetry Java API

Ví dụ thêm event vào span hiện tại:

~~~java
span.addEvent("payment.authorization.started");

span.addEvent(
    "payment.authorization.completed",
    Attributes.of(
        AttributeKey.stringKey("payment.provider"), "example-pay",
        AttributeKey.stringKey("payment.result"), "accepted"
    )
);
~~~

Event thứ hai có timestamp được SDK ghi nhận tại thời điểm gọi addEvent. Các thuộc tính event chỉ mô tả occurrence đó; chúng không tự trở thành span attribute.

Nếu cần truyền một timestamp tùy chỉnh, OpenTelemetry API có overload nhận timestamp. Chỉ dùng timestamp bên ngoài khi hệ thống nguồn có thời điểm sự kiện đáng tin cậy và đơn vị thời gian được chuyển đổi đúng.

### 3.3. Exception event

Một exception chưa được xử lý khi span kết thúc và làm operation thất bại nên được ghi nhận theo exception semantic conventions. Event có tên **exception**; các thuộc tính thường gặp gồm:

- exception.type: kiểu exception.
- exception.message: thông báo lỗi.
- exception.stacktrace: stack trace nếu được phép và hữu ích.

OpenTelemetry Java API cung cấp **span.recordException(exception)** để ghi exception event theo cách chuẩn hóa. Khi operation thực sự thất bại, đồng thời đặt span status thành ERROR. Không phải mọi exception được bắt và xử lý thành công đều cần đánh dấu span lỗi; quyết định dựa trên kết quả của operation mà span đại diện. [OpenTelemetry — Exceptions](https://opentelemetry.io/docs/specs/otel/trace/exceptions/).

Một exception event có thể chứa stack trace dài hoặc thông tin nhạy cảm. Hãy giới hạn dữ liệu, kiểm soát quyền truy cập và tránh ghi lại cùng một exception ở mọi tầng nếu điều đó chỉ tạo bản sao không có thêm giá trị.

## 4. Status: trạng thái của operation

OpenTelemetry định nghĩa ba giá trị span status:

| Status | Ý nghĩa | Cách đọc |
|---|---|---|
| Unset | Trạng thái mặc định, chưa có status tường minh được đặt | Không tự hiểu là một lỗi |
| Ok | Operation được đánh dấu rõ ràng là thành công | Có quyết định thành công tường minh |
| Error | Operation thất bại | Cần xem exception, error.type và event liên quan |

Một span mới thường có status Unset. Không cần đặt OK cho mọi operation thành công; Unset là trạng thái mặc định và thường đủ khi không có lỗi. OK hữu ích khi ứng dụng muốn đưa ra kết luận thành công tường minh. Error được dùng khi operation thất bại theo ngữ nghĩa của operation đó. [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/).

### 4.1. Status khác với HTTP response code

HTTP response code là thuộc tính mô tả kết quả giao thức. Span status là kết luận về operation mà span đại diện. Hai thông tin có liên quan nhưng không đồng nhất.

Ví dụ:

- Một HTTP server span trả 503 thường biểu thị operation xử lý request thất bại và có thể được đánh dấu Error.
- Một HTTP client span nhận 404 có thể là lỗi hoặc kết quả nghiệp vụ bình thường tùy semantics của operation.
- Một endpoint tìm kiếm trả về danh sách rỗng với 200 có thể hoàn thành bình thường.
- Một request bị client hủy có thể cần cách diễn giải riêng theo instrumentation và ngữ cảnh.

Không áp dụng quy tắc “mọi mã 4xx đều là Error” cho mọi loại span. Hãy theo Semantic Conventions của HTTP và ý nghĩa của operation. Thuộc tính http.response.status_code giúp biết mã giao thức; status Error giúp thể hiện kết luận lỗi của span.

### 4.2. Đặt Error status trong Java

Ví dụ ghi nhận lỗi khi gọi dependency:

~~~java
Span span = tracer.spanBuilder("payment.authorize").startSpan();

try (Scope scope = span.makeCurrent()) {
    authorizePayment();
} catch (PaymentException exception) {
    span.recordException(exception);
    span.setAttribute("error.type", exception.getClass().getName());
    span.setStatus(StatusCode.ERROR, "Payment authorization failed");
    throw exception;
} finally {
    span.end();
}
~~~

Trong ví dụ, exception event lưu chi tiết lỗi, error.type giúp phân loại và status ERROR đánh dấu operation thất bại. Không ghi nội dung exception vào status description nếu nó có thể chứa token, dữ liệu cá nhân hoặc thông tin nội bộ không được phép.

Nếu exception được xử lý và operation vẫn hoàn tất thành công theo hợp đồng của method, không nên tự động đánh dấu span Error chỉ vì có exception đã được bắt. Ngược lại, nếu lỗi được chuyển thành fallback nhưng kết quả nghiệp vụ vẫn không đạt yêu cầu, cần xác định status theo ý nghĩa của operation thay vì chỉ dựa vào việc code có ném exception hay không.

### 4.3. Status message và error.type

Status có thể có description khi mã Error được đặt. error.type là attribute theo Semantic Conventions, hữu ích để nhóm lỗi theo loại. exception.type mô tả kiểu exception cụ thể trong exception event.

Không dùng một trường duy nhất cho mọi thông tin lỗi. Ví dụ:

| Trường | Giá trị minh họa | Mục đích |
|---|---|---|
| Status | ERROR | Operation thất bại |
| Status description | Payment authorization failed | Tóm tắt kết quả lỗi |
| error.type | timeout | Phân loại lỗi theo convention của operation |
| exception.type | java.net.SocketTimeoutException | Kiểu exception |
| exception.message | Read timed out | Thông báo chi tiết, cần kiểm tra dữ liệu nhạy cảm |

Tên và giá trị error.type nên theo convention tương ứng nếu đã có quy định; không tự đặt nhiều dạng khác nhau cho cùng một loại lỗi.

## 5. Resource: thông tin về thực thể tạo span

Resource mô tả thực thể phát ra telemetry. Nhiều span từ cùng một service instance có thể dùng chung một Resource. Resource thường được xác định ở SDK/provider hoặc do Collector bổ sung, thay vì gắn lặp lại từng thuộc tính service vào mọi span.

Các Resource attribute thường hữu ích:

| Attribute | Ý nghĩa | Ví dụ |
|---|---|---|
| service.name | Tên service ổn định | checkout-api |
| service.version | Phiên bản ứng dụng | 2.4.1 |
| service.instance.id | Định danh instance | checkout-api-7f8d9c |
| service.namespace | Nhóm hoặc namespace logic của service | commerce |
| deployment.environment.name | Môi trường triển khai | production |
| k8s.namespace.name | Kubernetes namespace | commerce |
| k8s.pod.name | Tên pod | checkout-api-7f8d9c-x2m4p |
| host.name | Tên host | node-03 |
| telemetry.sdk.language | Ngôn ngữ SDK | java |
| telemetry.sdk.name | Tên SDK | opentelemetry |
| telemetry.sdk.version | Phiên bản SDK | phiên bản đang dùng |

Resource cho biết span được tạo bởi service hoặc instance nào. Span attribute cho biết operation cụ thể của service đó có đặc điểm gì. Không lặp service.name vào mọi span như một span attribute nếu nó đã có trong Resource.

### 5.1. Cấu hình Resource cho ứng dụng Java

Có thể đặt Resource qua biến môi trường OpenTelemetry:

~~~bash
OTEL_SERVICE_NAME=checkout-api
OTEL_RESOURCE_ATTRIBUTES=service.version=2.4.1,service.namespace=commerce,deployment.environment.name=production
~~~

Trong Kubernetes, Resource có thể được bổ sung metadata pod và namespace thông qua OpenTelemetry SDK resource detector hoặc Kubernetes Attributes Processor của Collector. Cách cấu hình phụ thuộc deployment pattern và component đang dùng.

Giữ service.name ổn định qua các replica để Jaeger nhóm đúng service. Dùng service.instance.id hoặc k8s.pod.name để phân biệt instance. Không đặt service.name theo pod name, vì khi pod thay đổi, UI sẽ coi mỗi pod là một service riêng.

### 5.2. Resource khác với Baggage

Resource mô tả thực thể tạo telemetry; Baggage là metadata được truyền theo distributed context giữa các service. Ví dụ:

- service.name thuộc Resource.
- service.version thuộc Resource.
- tenant.tier có thể là Baggage nếu cần truyền qua nhiều service và được phép.
- http.route thuộc span attribute.
- payment.authorization.started là span event.

Không đưa các thuộc tính nhận diện service vào Baggage để thay thế Resource. Baggage có thể đến từ remote caller; Resource cần phản ánh đúng service instance đang phát span.

### 5.3. Process trong tài liệu Jaeger cũ

Nếu đọc tài liệu hoặc JSON của Jaeger legacy, có thể thấy phần Process chứa serviceName và tags. Trong mô hình OpenTelemetry, khái niệm tương ứng là Resource. Jaeger v2 sử dụng tên OpenTelemetry trong UI; legacy API/storage vẫn có thể dùng tên Process hoặc Tags trong một số schema. [Jaeger v2 — Terminology](https://www.jaegertracing.io/docs/2.23/architecture/terminology/).

## 6. Xem dữ liệu trong Jaeger v2 UI

Jaeger Query Extension cung cấp Jaeger UI để tìm trace và xem span. Khi ứng dụng export OTLP thành công và storage đã ghi dữ liệu, hãy mở UI và thực hiện theo trình tự:

1. Chọn service cần điều tra.
2. Chọn operation nếu cần thu hẹp phạm vi.
3. Đặt time range bao phủ thời điểm request xảy ra.
4. Dùng duration hoặc thuộc tính có liên quan để lọc trace.
5. Mở trace phù hợp và chọn span cần phân tích.
6. Mở phần chi tiết span để xem Attributes, Events, Status và Resource.
7. Đối chiếu span với parent, child và các service liên quan trong cùng trace.

Tên và bố cục chi tiết có thể thay đổi theo phiên bản UI, nhưng Jaeger v2 dùng thuật ngữ OpenTelemetry cho dữ liệu trace. Đừng nhầm phần Events của OpenTelemetry với log ứng dụng độc lập; đây là các occurrence có timestamp gắn với span. [Jaeger v2 — Frontend/UI Configuration](https://www.jaegertracing.io/docs/2.23/deployment/frontend-ui/).

### 6.1. Đọc Attributes

Khi mở chi tiết span, xem các thuộc tính theo nhóm:

- HTTP method, route và response status.
- Dependency như server.address, server.port hoặc database operation.
- error.type nếu span thất bại.
- Thuộc tính nghiệp vụ cần thiết để phân loại operation.
- Resource attributes cho biết service, version, namespace và instance.

Tìm thuộc tính có liên quan trực tiếp đến giả thuyết điều tra. Nếu span gọi database mất nhiều thời gian, tập trung vào database operation và dependency; nếu request trả lỗi, xem response code, error.type và exception event. Không cần đọc mọi attribute theo thứ tự nếu không phục vụ câu hỏi đang điều tra.

### 6.2. Đọc Events theo dòng thời gian

Event giúp xác định một mốc trong operation. Đối chiếu timestamp của event với start/end time của span:

- Event xảy ra ngay đầu span có thể đánh dấu bước khởi tạo.
- Event ở giữa span có thể cho thấy retry hoặc chờ dependency.
- Event gần cuối span có thể ghi kết quả hoặc exception.
- Event xảy ra sau thời điểm dự kiến có thể chỉ ra bước xử lý kéo dài.

Nếu một span có nhiều event cùng tên, kiểm tra attribute của từng event để phân biệt attempt, trạng thái hoặc dependency. Không suy ra duration của một sub-operation chỉ từ hai event nếu không có span con hoặc timestamp đầy đủ.

### 6.3. Đọc Status và quan hệ với span con

Nếu span có Status ERROR, xem event exception và error.type trước. Sau đó mở các span con để xác định lỗi phát sinh ở service hiện tại hay dependency phía dưới.

Một parent span có thể có Error vì một child operation thất bại, nhưng không phải mọi child Error đều buộc parent phải Error. Điều này phụ thuộc operation cha có xử lý được lỗi và hoàn thành đúng hợp đồng hay không. Ví dụ, một service có thể retry một database call thất bại rồi hoàn thành request thành công; trace sẽ có một child span lỗi và một child span retry thành công, trong khi span cha có thể vẫn thành công.

### 6.4. Đọc Resource để xác định nguồn phát sinh

Khi nhiều replica cùng xử lý request, Resource giúp phân biệt span đến từ service instance nào. Đối chiếu service.name, service.version, service.instance.id, namespace và pod name để xác định:

- Chỉ một phiên bản ứng dụng bị lỗi hay tất cả replica?
- Lỗi có tập trung ở một pod hoặc node?
- Trace được tạo từ staging hay production?
- Hai span cùng tên có thực sự đến từ cùng service instance không?

Nếu service.name không ổn định, Jaeger có thể hiển thị nhiều service riêng cho cùng một ứng dụng. Nếu Resource thiếu instance metadata, sẽ khó xác định replica gây lỗi.

## 7. Ví dụ: phân tích một request thanh toán thất bại

Giả sử một request POST tới checkout-api trả về 503. Trong Jaeger, trace có các span:

~~~text
checkout-api: POST /orders/{orderId}          SERVER   ERROR
  checkout-api: order.validate                INTERNAL OK
  checkout-api: payment.authorize             INTERNAL ERROR
    payment-gateway: POST /authorize          CLIENT   ERROR
  checkout-api: order.persist                 INTERNAL UNSET
~~~

Khi mở span payment.authorize, quan sát:

**Resource**

~~~text
service.name = checkout-api
service.version = 2.4.1
deployment.environment.name = production
k8s.namespace.name = commerce
k8s.pod.name = checkout-api-7f8d9c-x2m4p
~~~

**Attributes**

~~~text
payment.provider = example-pay
payment.method = card
server.address = payment-gateway.internal
error.type = timeout
~~~

**Events**

~~~text
payment.authorization.started
exception
~~~

**Status**

~~~text
ERROR
description = Payment authorization timed out
~~~

Từ dữ liệu trên có thể đưa ra hướng điều tra:

1. Request được xử lý bởi checkout-api phiên bản 2.4.1 trong pod cụ thể.
2. Validation hoàn tất, nên lỗi không xuất phát từ bước kiểm tra đơn hàng.
3. Span payment.authorize thất bại khi gọi payment gateway.
4. error.type và exception event cho thấy timeout.
5. Span CLIENT phía payment gateway giúp xác định thời gian chờ và endpoint đích.
6. Nếu lỗi chỉ xuất hiện ở một pod, kiểm tra node, network hoặc cấu hình riêng của instance đó.

Đây là một ví dụ minh họa. Giá trị thực tế phụ thuộc instrumentation và Resource detector; không nên tự tạo thuộc tính hoặc status chỉ để làm trace giống mẫu.

## 8. Thêm Attributes, Events và Status bằng Java

Ví dụ sau minh họa cách instrument một operation nghiệp vụ. Trong ứng dụng thực tế, nên dùng instrumentation tự động cho HTTP server/client và chỉ tạo custom span cho phần logic cần phân tích riêng.

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public class OrderService {

    private final Tracer tracer;

    public OrderService(Tracer tracer) {
        this.tracer = tracer;
    }

    public void authorizeOrder(String orderType) {
        Span span = tracer.spanBuilder("order.payment.authorize")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("order.type", orderType);
            span.setAttribute("payment.provider", "example-pay");

            span.addEvent("payment.authorization.started");

            authorizeWithProvider();

            span.addEvent(
                    "payment.authorization.completed",
                    Attributes.of(
                            AttributeKey.stringKey("payment.result"),
                            "accepted"
                    )
            );
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setAttribute(
                    "error.type",
                    exception.getClass().getName()
            );
            span.setStatus(
                    StatusCode.ERROR,
                    "Payment authorization failed"
            );
            throw exception;
        } finally {
            span.end();
        }
    }

    private void authorizeWithProvider() {
        // Gọi payment provider hoặc service tương ứng.
    }
}
~~~

Ví dụ có các điểm cần lưu ý:

- Tên span là tên operation ổn định, không chứa order ID.
- SpanKind được chọn theo vai trò operation. Nếu đây là lời gọi mạng ra ngoài, instrumentation của client nên tạo span CLIENT riêng.
- order.type và payment.provider là span attribute.
- Hai event đánh dấu thời điểm bắt đầu và hoàn thành authorization.
- Exception được ghi lại, error.type được đặt và status chuyển sang ERROR.
- Scope được đóng bằng try-with-resources; span được kết thúc trong finally.

Không tạo custom span bao quanh một operation đã được auto-instrument nếu điều đó chỉ làm xuất hiện hai span trùng lặp mà không tăng giá trị phân tích. Nếu có span con CLIENT từ HTTP instrumentation, span nghiệp vụ INTERNAL có thể bao quanh nó để biểu diễn bước nghiệp vụ cấp cao.

## 9. Đọc Resource và cấu hình SDK trong Java

Với OpenTelemetry SDK, Resource thường được thiết lập khi khởi tạo SDK hoặc qua autoconfiguration. Không cần thêm service.name vào từng span.

Ví dụ cấu hình môi trường cho ứng dụng:

~~~bash
OTEL_SERVICE_NAME=checkout-api
OTEL_RESOURCE_ATTRIBUTES=service.version=2.4.1,service.namespace=commerce,deployment.environment.name=production
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger.observability.svc.cluster.local:4318
~~~

Khi chạy trong Kubernetes, có thể bổ sung pod name qua Downward API hoặc Collector Kubernetes Attributes Processor. Ví dụ:

~~~yaml
env:
  - name: OTEL_SERVICE_NAME
    value: checkout-api
  - name: OTEL_RESOURCE_ATTRIBUTES
    value: service.version=2.4.1,deployment.environment.name=production
  - name: POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
  - name: POD_NAMESPACE
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
~~~

Để các biến POD_NAME và POD_NAMESPACE xuất hiện trong Resource, cần cấu hình Resource detector hoặc cơ chế mapping phù hợp. Chỉ khai báo biến môi trường không tự biến chúng thành Resource attribute.

Nếu Collector bổ sung metadata Kubernetes, cấp quyền RBAC tối thiểu cần thiết để đọc pod metadata và kiểm tra processor chỉ gắn thông tin cho đúng pod nguồn. Tránh gắn nhầm metadata của Collector pod lên span của ứng dụng.

## 10. Chẩn đoán khi dữ liệu span thiếu hoặc khó hiểu

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Không thấy attribute mong đợi | Instrumentation không ghi, SDK không có giá trị hoặc Collector processor lọc | Kiểm tra code, instrumentation và traces pipeline |
| Attribute có giá trị sai | Key bị ghi đè hoặc Resource/Span attribute bị nhầm | Kiểm tra nguồn tạo và processor enrichment |
| Event exception không xuất hiện | Exception được xử lý, instrumentation không record hoặc event bị giới hạn | Kiểm tra exception path và span limits |
| Span có lỗi nhưng Status Unset | Code chỉ ghi log exception mà không đặt span status | Kiểm tra instrumentation và error handling |
| Status Error nhưng không có exception event | Lỗi không phải exception hoặc event chưa được ghi | Kiểm tra semantics của operation và event policy |
| Resource hiển thị sai service | service.name không ổn định hoặc cấu hình bị override | Kiểm tra SDK Resource và biến môi trường |
| Mỗi pod thành một service | Đặt service.name theo pod name | Dùng service.name ổn định, đưa pod vào service.instance.id hoặc k8s.pod.name |
| Trace có ít thuộc tính hơn mong đợi | SDK span limits hoặc Collector filter/drop | Kiểm tra dropped attribute/event counts và processor |
| Trace không xuất hiện trong Jaeger | Sampling loại span, exporter lỗi hoặc storage chưa nhận | Kiểm tra sampling, OTLP receiver và exporter metrics |
| Trace quá lớn và khó đọc | Quá nhiều attribute, event hoặc stack trace | Giảm dữ liệu, chỉ ghi occurrence có ý nghĩa và đặt giới hạn |

### 10.1. Kiểm tra dropped counts

OpenTelemetry data model có các bộ đếm cho số attribute, event hoặc link bị drop do giới hạn cấu hình. Nếu span có dropped attribute count hoặc dropped event count lớn hơn 0, dữ liệu đã bị loại trước khi đến Jaeger. Đây là dấu hiệu cần xem lại span limits, instrumentation hoặc cách ghi telemetry.

Không tăng giới hạn một cách mù quáng. Trước tiên xác định loại dữ liệu nào thực sự có ích. Nếu span chứa hàng trăm event cho một vòng lặp, giảm số event hoặc tổng hợp kết quả có thể tốt hơn tăng bộ nhớ và kích thước trace.

### 10.2. Phân biệt sampling với thiếu instrumentation

Nếu một trace không có trong Jaeger, có thể do sampling hoặc export thất bại. Nếu trace có nhưng thiếu một span, có thể do service chưa instrument, context propagation bị đứt, filter processor loại span hoặc exporter bị lỗi. Nếu span có nhưng thiếu attribute, kiểm tra instrumentation và giới hạn attribute.

Không kết luận storage bị mất dữ liệu chỉ từ một trường trống. Hãy lần theo từng giai đoạn: SDK tạo span, sampler giữ span, exporter gửi OTLP, Jaeger receiver nhận, pipeline xử lý và storage ghi dữ liệu.

## 11. Nguyên tắc đặt tên và tổ chức dữ liệu

Để trace có thể phân tích nhất quán giữa nhiều service:

- Đặt tên span theo operation ổn định, dễ đọc và không chứa ID biến thiên.
- Ưu tiên Semantic Conventions cho HTTP, database, messaging và RPC.
- Dùng Resource để mô tả service, version, instance và môi trường.
- Dùng span attribute để mô tả operation.
- Dùng event cho occurrence có timestamp.
- Đặt status Error khi operation thất bại theo ngữ nghĩa của nó.
- Ghi exception event khi exception chưa được xử lý và làm operation thất bại, theo convention hiện hành.
- Kiểm soát cardinality, kích thước và dữ liệu nhạy cảm.
- Tránh tạo span trùng với instrumentation tự động.
- Kiểm tra dropped counts để biết dữ liệu có bị giới hạn trước khi export không.

## 12. Quy trình phân tích một span trong Jaeger

Khi điều tra một request chậm hoặc lỗi, thực hiện theo thứ tự:

1. **Xác định trace:** chọn service, operation và time range phù hợp.
2. **Chọn span:** tìm span có duration bất thường hoặc status Error.
3. **Kiểm tra Resource:** xác định service, version, instance, pod và môi trường.
4. **Đọc Attributes:** xem route, dependency, protocol result và error.type.
5. **Đọc Events:** xác định retry, state change, exception hoặc checkpoint theo timestamp.
6. **Đọc Status:** phân biệt Unset, Ok và Error; đối chiếu với protocol response.
7. **Mở span con:** xác định dependency hoặc operation cụ thể gây chậm/lỗi.
8. **So sánh replica:** xem lỗi có tập trung ở một instance hoặc version không.
9. **Đối chiếu logs/metrics:** dùng TraceId để tìm log tương ứng và metrics để xác nhận mức độ phổ biến.
10. **Đánh giá chất lượng dữ liệu:** kiểm tra sampling, missing spans, dropped counts và giới hạn storage.

Cách đọc này giúp tránh kết luận vội từ một attribute hoặc một mã HTTP riêng lẻ. Một span Error cần được đặt trong bối cảnh parent, child, Resource và operation mà nó đại diện.

## 13. Checklist hoàn thành

- [ ] Đã phân biệt Attributes, Span Events, Status và Resource.
- [ ] Hiểu mapping trong Jaeger v2: Attributes/Tags, Events/Span Logs, Resource/Process.
- [ ] Đã nhận diện TraceId, SpanId, Parent và SpanKind.
- [ ] Thuộc tính sử dụng Semantic Conventions khi có quy ước phù hợp.
- [ ] Span name ổn định, không chứa ID biến thiên.
- [ ] Event chỉ ghi occurrence có timestamp và ý nghĩa rõ ràng.
- [ ] Exception được ghi nhận theo convention và status Error được đặt khi operation thất bại.
- [ ] Không nhầm HTTP response code với span status.
- [ ] Resource có service.name, version và môi trường nhất quán.
- [ ] service.name không thay đổi theo pod hoặc instance.
- [ ] Không đưa secret hoặc dữ liệu cá nhân vào span.
- [ ] Đã kiểm tra cardinality và kích thước attribute/event.
- [ ] Đã xem dropped attribute/event/link counts nếu dữ liệu thiếu.
- [ ] Đã đối chiếu span cha-con và dependency trong Jaeger UI.
- [ ] Đã kiểm tra sampling và export khi trace hoặc span không xuất hiện.

## Tài liệu tham khảo

- [Jaeger v2 — Terminology](https://www.jaegertracing.io/docs/2.23/architecture/terminology/)
- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 — Frontend/UI Configuration](https://www.jaegertracing.io/docs/2.23/deployment/frontend-ui/)
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/)
- [OpenTelemetry — Trace data model](https://opentelemetry.io/docs/specs/otel/trace/data-model/)
- [OpenTelemetry — Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/)
- [OpenTelemetry — Exceptions](https://opentelemetry.io/docs/specs/otel/trace/exceptions/)
- [OpenTelemetry — Trace semantic conventions](https://opentelemetry.io/docs/specs/semconv/general/trace/)
- [OpenTelemetry — Semantic conventions](https://opentelemetry.io/docs/concepts/semantic-conventions/)
