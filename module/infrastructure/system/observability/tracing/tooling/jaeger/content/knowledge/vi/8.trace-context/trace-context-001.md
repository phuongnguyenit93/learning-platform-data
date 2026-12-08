# Vì sao Jaeger chỉ ghép được luồng phân tán khi ngữ cảnh được truyền đúng

Jaeger hiển thị một trace xuyên qua nhiều tiến trình khi các span được tạo với cùng **trace ID** và quan hệ cha–con hoặc liên kết span chính xác. Khi một dịch vụ nhận request rồi gọi dịch vụ khác, thông tin ngữ cảnh phải được truyền qua ranh giới tiến trình để dịch vụ đích tiếp tục trace hiện tại. Nếu mỗi dịch vụ tự tạo trace mới, Jaeger sẽ hiển thị các trace rời rạc dù chúng thuộc cùng một yêu cầu nghiệp vụ.

Thông tin dùng để truyền ngữ cảnh được gọi là **trace context**. Nó thường đi trong HTTP headers hoặc metadata của message. OpenTelemetry SDK và instrumentation chịu trách nhiệm inject context vào lời gọi đi và extract context từ lời gọi đến. Jaeger v2 tiếp nhận các span đã được tạo, lưu trữ và hiển thị quan hệ mà instrumentation gửi lên; Jaeger không thể tự suy ra quan hệ giữa hai dịch vụ chỉ từ tên service, URL hoặc thời điểm gần nhau.

## 1. Trace context giải quyết vấn đề gì?

Một request phân tán thường đi qua nhiều thành phần:

```text
Client
  |
  v
api-gateway
  |
  v
orders-service
  |              \
  v               v
inventory-service payment-service
```

Mỗi thành phần tạo span để mô tả phần công việc mà nó thực hiện. Nếu không truyền ngữ cảnh, gateway có thể tạo trace A, orders-service tạo trace B, inventory-service tạo trace C và payment-service tạo trace D. Người vận hành phải mở nhiều trace riêng để tái dựng một request.

Khi trace context được truyền đúng, các thành phần tiếp tục dùng cùng trace ID. Span của service gọi chứa span ID hiện tại; service nhận dùng span context đó làm parent từ xa khi tạo span server. Jaeger có thể nhóm tất cả span theo trace ID và dựng cây quan hệ để hiển thị toàn bộ hành trình.

Trace context giúp trả lời các câu hỏi:

- Request ban đầu đã đi qua những service nào?
- Service nào gọi service nào và theo thứ tự nào?
- Span nào là cha của một lời gọi downstream?
- Lỗi hoặc độ trễ bắt đầu ở thành phần nào?
- Một tác vụ bất đồng bộ có liên quan đến request đã khởi tạo nó không?

## 2. Các thành phần trong trace context

Trace context thường bao gồm các thông tin sau:

| Thành phần | Vai trò |
|---|---|
| Trace ID | Định danh toàn bộ trace; các span thuộc cùng trace dùng chung giá trị này |
| Span ID | Định danh một span cụ thể |
| Parent span ID | Xác định span cha của span hiện tại nếu có quan hệ cha–con |
| Trace flags | Mang cờ điều khiển, trong W3C Trace Context có bit sampled |
| Trace state | Mang thông tin mở rộng theo vendor trong định dạng W3C |
| Baggage | Các cặp key/value ứng dụng muốn truyền xuyên qua các service; đây là dữ liệu bổ sung, không thay thế trace ID/span ID |

Trace ID và span ID dùng để liên kết dữ liệu truy vết. Baggage có mục đích khác: truyền một lượng nhỏ thông tin ngữ cảnh nghiệp vụ hoặc định tuyến cần thiết qua các service. Không nên đưa thông tin nhạy cảm, token, email, ID người dùng hoặc dữ liệu có cardinality cao vào baggage nếu không có lý do rõ ràng và cơ chế kiểm soát phù hợp.

## 3. W3C Trace Context: traceparent và tracestate

W3C Trace Context là định dạng phổ biến để truyền ngữ cảnh qua HTTP. Header `traceparent` có cấu trúc:

```text
<version>-<trace-id>-<parent-id>-<trace-flags>
```

Ví dụ:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=value
```

Trong ví dụ:

- `00` là version của định dạng header.
- `4bf92f3577b34da6a3ce929d0e0e4736` là trace ID 128-bit, biểu diễn bằng 32 ký tự hex.
- `00f067aa0ba902b7` là parent span ID 64-bit, biểu diễn bằng 16 ký tự hex.
- `01` là trace flags; bit thấp nhất được dùng làm sampled flag.
- `tracestate` là header tùy chọn mang thông tin vendor theo quy tắc W3C.

Khi service A gửi request đến service B, instrumentation của A tạo client span rồi inject context của span đó vào header. B extract context và tạo server span với cùng trace ID, parent span ID trỏ đến client span của A. Mỗi service sau đó có thể tạo các span con mới theo cùng cơ chế.

`tracestate` không phải nơi tùy ý lưu dữ liệu nghiệp vụ. Nội dung phải tuân theo định dạng W3C và giới hạn kích thước của chuẩn. Phần lớn ứng dụng không cần tự chỉnh sửa header này; propagator của SDK sẽ quản lý nó.

### Trace flags và sampled flag

Trong ví dụ trên, `01` cho biết cờ sampled được bật. Đây là tín hiệu trong trace context, không phải cam kết rằng trace chắc chắn đã được lưu vào Jaeger. SDK có thể quyết định sampling theo cấu hình; Collector có thể tiếp tục lọc hoặc sampling; exporter và storage cũng có thể gặp lỗi. Vì vậy, sampled flag cần được xem cùng log và metric của toàn đường dữ liệu.

Nếu service downstream sử dụng parent-based sampler, quyết định sampling từ context cha có thể ảnh hưởng việc ghi span ở service đó. Khi các service dùng chính sách sampling không thống nhất, một số span có thể thiếu dù trace ID vẫn được truyền đúng.

## 4. Inject và extract context qua HTTP

Hai thao tác cơ bản của propagation là:

- **Inject:** ghi trace context hiện tại vào carrier của lời gọi đi, thường là HTTP headers.
- **Extract:** đọc context từ carrier của lời gọi đến và đặt nó làm parent context cho span mới.

Với HTTP instrumentation được hỗ trợ, OpenTelemetry Java agent hoặc SDK thường thực hiện hai thao tác này tự động. Ví dụ:

```text
Service A                                  Service B
---------                                  ---------
Current server span
      |
Create HTTP client span
      |
Inject traceparent ----------------------> Extract traceparent
      |                                           |
Send HTTP request                                 Create HTTP server span
                                                  |
                                                  Use extracted context
```

Ví dụ header được truyền trên request:

```http
GET /orders/42 HTTP/1.1
Host: orders.internal
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Không nên tự tạo trace ID mới cho mỗi HTTP request nếu request đó là lời gọi tiếp nối từ một trace hiện tại. Cũng không nên sao chép nguyên `traceparent` từ request đến sang request đi: instrumentation cần tạo client span mới và inject span ID của client span đó làm parent ID ở downstream.

### Khi nào phải tự inject/extract?

Nếu dùng framework hoặc HTTP client không được tự động instrument, ứng dụng cần tích hợp propagator của OpenTelemetry vào middleware hoặc adapter tương ứng. Ý tưởng tổng quát là dùng `TextMapPropagator` với carrier và getter/setter của transport:

```text
Outgoing request:
  context = current OpenTelemetry context
  propagator.inject(context, requestHeaders, headerSetter)

Incoming request:
  extractedContext = propagator.extract(parentContext, requestHeaders, headerGetter)
  create server span using extractedContext
```

Đây là pseudo-code mô tả luồng xử lý. API cụ thể phụ thuộc ngôn ngữ, framework và phiên bản OpenTelemetry. Trong Java, `TextMapPropagator` cung cấp các phương thức inject/extract; getter/setter chuyển dữ liệu giữa context và header của thư viện HTTP đang dùng.

## 5. B3 propagation trong hệ thống Zipkin cũ

Một số hệ thống đã dùng Zipkin hoặc Brave trước khi chuyển sang OpenTelemetry. Chúng có thể truyền context bằng B3. B3 hỗ trợ dạng single-header và multi-header.

Ví dụ B3 multi-header:

```http
X-B3-TraceId: 4bf92f3577b34da6a3ce929d0e0e4736
X-B3-SpanId: 00f067aa0ba902b7
X-B3-Sampled: 1
```

Dạng single-header thường dùng header `b3`, chứa trace ID, span ID và thông tin sampling theo cú pháp B3. Các thành phần phải thống nhất dạng B3 được sử dụng và cấu hình propagator tương ứng.

Khi kết nối service cũ và mới, có thể cấu hình OpenTelemetry SDK hỗ trợ cả W3C và B3 tại các điểm chuyển tiếp. Tuy nhiên, cần xác định thứ tự ưu tiên khi request mang đồng thời nhiều định dạng. Nếu gateway inject W3C nhưng downstream chỉ đọc B3, hoặc ngược lại, trace có thể bị tách. Không nên bật nhiều định dạng mà không kiểm tra hành vi extract thực tế.

| Tình huống | Cấu hình cần xem |
|---|---|
| Java service gọi service cũ dùng Zipkin/Brave | B3 propagator ở client và service đích |
| Gateway nhận B3 nhưng các service mới dùng W3C | Gateway cần extract B3 và inject định dạng downstream hỗ trợ |
| Một request có cả `traceparent` và B3 headers | Thứ tự ưu tiên của propagator và hành vi khi có nhiều context |
| Một số service tạo trace ID mới | Kiểm tra extract, inject và middleware xóa header |

Payload Zipkin và B3 propagation là hai việc khác nhau. Zipkin receiver của Jaeger v2 nhận span theo giao thức ghi dữ liệu; B3 là định dạng truyền trace context giữa các tiến trình. Bật Zipkin receiver không tự động cấu hình B3 propagator cho ứng dụng.

## 6. Truyền context qua message queue và tác vụ bất đồng bộ

Không phải mọi luồng phân tán đều dùng HTTP. Với Kafka, RabbitMQ hoặc message broker khác, producer cần inject context vào metadata/headers của message. Consumer extract context từ message trước khi tạo span xử lý.

```text
HTTP request
    |
    v
orders-service
    |
    | Producer span + inject context vào message headers
    v
Message broker
    |
    | Consumer extract context
    v
inventory-worker
    |
    v
Process message
```

Ví dụ metadata của message có thể chứa:

```text
traceparent = 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate  = vendor=value
```

Consumer dùng context đã extract làm parent cho consumer span nếu quan hệ cha–con phù hợp với mô hình xử lý. Khi message được lưu lâu trong queue, thời gian giữa producer và consumer có thể rất dài; trace view sẽ phản ánh khoảng thời gian thực tế của từng span, không có nghĩa consumer xử lý liên tục trong suốt thời gian message nằm chờ.

### Khi dùng span link thay cho parent

Một consumer có thể xử lý batch gồm nhiều message, mỗi message có trace context riêng. Một span không thể có nhiều parent span. Trong trường hợp một công việc tổng hợp nhiều message, có thể tạo consumer/process span độc lập rồi dùng **span links** để liên kết đến context của từng message. Links biểu diễn quan hệ nhân quả hoặc liên quan mà không ép tất cả message vào một cây cha–con duy nhất.

Span link cũng hữu ích cho fan-in, batch job, scheduled task hoặc công việc được khởi tạo bởi nhiều nguồn. Hãy chọn parent hoặc link dựa trên mô hình nghiệp vụ và semantics của instrumentation, không chỉ dựa trên cách hiển thị mong muốn trong UI.

## 7. Context propagation qua thread và executor

Trong một tiến trình Java, trace context thường được lưu trong context hiện tại của luồng thực thi. Khi mã đồng bộ gọi hàm con, context hiện tại có thể được dùng để tạo span con. Nhưng khi công việc chuyển sang thread khác, executor, callback hoặc coroutine, context không tự động được bảo toàn trong mọi cơ chế thực thi.

Ví dụ vấn đề:

```text
HTTP server span (thread A)
        |
        +-- submit task to executor
                  |
                  v
            worker thread B
            context không được chuyển tiếp
                  |
                  +-- tạo span mới thành trace riêng
```

Instrumentation cho executor hoặc thư viện async có thể tự truyền context. Nếu dùng cơ chế riêng, cần capture context trước khi submit và restore context trong worker khi thực thi. Với Java, có thể dùng API context propagation của OpenTelemetry hoặc instrumentation tương ứng; tránh tự quản lý `ThreadLocal` mà không khôi phục context sau khi tác vụ kết thúc.

Khi kiểm tra, tạo một request kích hoạt async task rồi so sánh trace ID của server span và span trong worker. Nếu khác nhau, kiểm tra instrumentation của executor, callback hoặc messaging framework trước khi thay đổi cấu hình Jaeger.

## 8. Baggage: truyền dữ liệu phụ trợ có kiểm soát

Baggage là tập cặp key/value có thể được truyền qua nhiều service cùng trace context. Ví dụ, một ứng dụng có thể truyền `tenant.tier=gold` để các service downstream điều chỉnh xử lý hoặc thêm ngữ cảnh cho quan sát.

Baggage không tự động trở thành span attribute trong mọi SDK hoặc Collector. Nếu cần dùng baggage làm attribute, phải cấu hình instrumentation hoặc processor chuyển đổi rõ ràng. Cũng cần kiểm soát key được phép truyền, kích thước, số lượng phần tử và nơi dữ liệu được sử dụng.

Không đưa vào baggage:

- Access token, session cookie, mật khẩu hoặc secret.
- Email, số điện thoại, thông tin định danh cá nhân hoặc dữ liệu thanh toán.
- Payload lớn hoặc giá trị thay đổi liên tục theo từng request.
- Thông tin không cần thiết cho service downstream.

Baggage có thể được chuyển tiếp qua nhiều ranh giới mạng và có thể xuất hiện trong telemetry nếu được ghi thành attribute. Chỉ chấp nhận các key đã được cho phép từ nguồn tin cậy; không để client bên ngoài tự do gửi baggage rồi ghi thẳng vào trace hoặc log.

## 9. Sampling liên quan thế nào đến trace context?

Trace context mang trace flags, trong đó có sampled flag của W3C. Khi SDK dùng parent-based sampler, quyết định từ span cha có thể ảnh hưởng việc ghi span ở service con. Điều này giúp các thành phần trong cùng trace có hành vi nhất quán hơn, nhưng không bảo đảm mọi span đều được lưu.

Có ba điểm cần phân biệt:

1. **Propagation:** trace ID và parent context có được truyền đến service tiếp theo không?
2. **Recording/sampling:** SDK có ghi span vào dữ liệu export hay không?
3. **Delivery/storage:** span đã ghi có được gửi qua OTLP, xử lý và lưu trong backend Jaeger không?

Trace ID giống nhau chứng minh các span có chung định danh trace, nhưng không chứng minh tất cả span đã được sampling hoặc lưu thành công. Nếu một service dùng sampler khác, hoặc Collector filter/tail sampling loại span, trace có thể thiếu đoạn.

Với tail sampling ở Collector, các span cùng trace cần đến cùng một instance hoặc nhóm xử lý có trạng thái tương ứng. Nếu load balancer phân phối span ngẫu nhiên sang nhiều Collector độc lập, mỗi instance có thể chỉ nhìn thấy một phần trace và đưa ra quyết định sampling không đầy đủ. Cần định tuyến theo trace ID hoặc dùng kiến trúc phù hợp với processor tail sampling.

## 10. Vai trò của Jaeger v2 trong việc hiển thị trace

Jaeger v2 tiếp nhận span qua OTLP hoặc receiver tương thích được bật, đưa span qua pipeline và ghi vào storage. Jaeger Query đọc dữ liệu đã lưu để Search và dựng trace view. Jaeger sử dụng trace ID, span ID và parent span ID được gửi trong span để nhóm và hiển thị quan hệ.

Jaeger không tự động nối hai trace chỉ vì:

- Hai request có cùng URL hoặc tên service.
- Hai span có timestamp gần nhau.
- Hai service có tên trong cùng dependency graph.
- Một span chứa attribute trông giống trace ID nhưng không phải trường định danh trace.

Nếu trace context không được truyền, cần sửa instrumentation/propagator tại ranh giới nơi context bị mất. Thay đổi storage hoặc UI không thể tái tạo chính xác parent span ID mà ứng dụng chưa gửi.

Trong Jaeger UI, hãy mở một trace và kiểm tra:

- Các span có cùng trace ID hay không.
- Span cha có tồn tại và parent ID có khớp span ID của nó không.
- Có nhiều root span bất thường trong một trace không.
- Service và operation có đúng với từng thành phần không.
- Span client ở service gọi và span server ở service nhận có quan hệ hợp lý không.
- Có span bị thiếu do sampling, filter hoặc export lỗi không.

## 11. Chẩn đoán trace bị tách hoặc thiếu span

| Triệu chứng | Nguyên nhân thường gặp | Cách xác minh |
|---|---|---|
| Mỗi service xuất hiện thành một trace riêng | Không inject hoặc extract trace context; propagator không tương thích | So sánh trace ID và headers ở từng ranh giới |
| Cùng trace ID nhưng có nhiều root span | Parent ID bị thiếu, parent span không được gửi hoặc span được tạo như root | Kiểm tra `parentSpanId`, sampling và dữ liệu span ở service gọi |
| Client span có nhưng server span downstream không có | Service đích chưa instrument, request bị chặn hoặc instrumentation server không hỗ trợ | Kiểm tra log service đích, agent và endpoint nhận |
| Context mất sau gateway/proxy | Proxy không chuyển tiếp header hoặc middleware ghi đè | Kiểm tra cấu hình forward headers và capture request tại ranh giới |
| Context mất khi chạy async | Executor, callback hoặc consumer không truyền context | So sánh trace ID trước/sau khi chuyển thread hoặc message |
| B3 và W3C tạo hai trace khác nhau | Hai phía dùng propagator khác nhau hoặc extract sai định dạng | Kiểm tra cấu hình propagator, header thực tế và thứ tự ưu tiên |
| Một số span không xuất hiện dù trace ID đúng | Sampling, filter, exporter hoặc storage loại/mất span | Kiểm tra sampled flag, sampler, processor và metric receiver/exporter |
| Trace có dữ liệu nhưng baggage bị thiếu | Baggage propagator chưa bật hoặc middleware không chuyển header | Kiểm tra cấu hình baggage riêng với trace context |

### Quy trình điều tra theo ranh giới

1. Chọn một request cụ thể và ghi nhận trace ID ở service đầu tiên.
2. Kiểm tra header hoặc message metadata trước khi rời service đó.
3. Kiểm tra carrier có đến service kế tiếp nguyên vẹn không.
4. Xác nhận service nhận extract được cùng trace ID và tạo server/consumer span với parent phù hợp.
5. Lặp lại tại từng ranh giới cho đến nơi trace ID thay đổi hoặc parent bị mất.
6. Nếu trace ID vẫn đúng nhưng thiếu span, kiểm tra sampling, processor filter, exporter và storage.
7. Mở trace trong Jaeger để đối chiếu span ID, parent ID, service name và thời gian.

Kiểm tra theo ranh giới giúp xác định nơi context bị mất. Đừng bắt đầu bằng cách tăng sampling nếu trace ID đã thay đổi ở gateway; sampling không sửa được propagation.

## 12. Bảo mật khi nhận trace context từ bên ngoài

Trace headers và baggage có thể đến từ client ngoài hệ thống. Không nên mặc nhiên tin mọi context bên ngoài, vì một client có thể tự đặt trace ID, sampled flag hoặc baggage. Tùy ranh giới tin cậy, gateway có thể cần loại bỏ hoặc thay thế context không đáng tin, giới hạn baggage được phép và tạo trace mới cho request bên ngoài. Nếu cần giữ liên kết xuyên ranh giới, hãy dùng chính sách rõ ràng để tiếp nhận context từ các upstream đã được xác thực.

Không ghi token hoặc dữ liệu cá nhân vào baggage hay span attributes. Giới hạn header capture, kiểm soát quyền truy cập Jaeger UI/API và bảo vệ endpoint OTLP/Zipkin trong mạng nội bộ. Trace context giúp quan sát luồng xử lý; nó không phải cơ chế xác thực hay phân quyền.

## 13. Bài thực hành kiểm tra propagation xuyên hai service

Thực hiện trong môi trường local hoặc staging có hai ứng dụng đã instrument và Jaeger v2 nhận OTLP:

1. Khởi động `orders-service` và `inventory-service`, đặt `OTEL_SERVICE_NAME` khác nhau cho từng ứng dụng.
2. Cấu hình cả hai service dùng cùng định dạng propagation, ví dụ W3C Trace Context.
3. Gửi một request đến `orders-service` để nó gọi `inventory-service` qua HTTP.
4. Mở Jaeger UI, tìm trace theo `orders-service` và mở waterfall.
5. Xác nhận client span của `orders-service` và server span của `inventory-service` có cùng trace ID.
6. Kiểm tra parent span ID của server span tương ứng với client span đã inject context.
7. Thử tạm thời bỏ middleware propagation ở một môi trường thử nghiệm và gửi lại request để quan sát hai trace tách rời.
8. Khôi phục propagation, xác minh trace được nối lại và ghi nhận header được dùng.
9. Nếu service dùng B3, lặp lại bài thử với B3 propagator ở cả hai phía.

Kết quả đạt yêu cầu khi trace ID được giữ nguyên qua lời gọi, span client/server có quan hệ phù hợp và Jaeger hiển thị một hành trình thống nhất. Khi cố ý tắt propagation, phải quan sát được điểm trace bị tách; sau khi bật lại, cùng request phải được liên kết chính xác.

## Tài liệu tham khảo

- [W3C Trace Context](https://www.w3.org/TR/trace-context/)
- [W3C Baggage](https://www.w3.org/TR/baggage/)
- [OpenTelemetry - Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [OpenTelemetry - Propagators](https://opentelemetry.io/docs/specs/otel/context/api-propagators/)
- [Jaeger - Getting Started](https://www.jaegertracing.io/docs/latest/getting-started/)
