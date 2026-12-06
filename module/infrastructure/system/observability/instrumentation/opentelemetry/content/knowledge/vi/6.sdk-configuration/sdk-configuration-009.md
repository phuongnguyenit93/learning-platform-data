# Giới hạn dữ liệu span, log và thuộc tính

OpenTelemetry thu thập dữ liệu từ nhiều thư viện và nhiều lớp trong ứng dụng Java/Spring Boot. Một request có thể tạo nhiều span; mỗi span có thể chứa hàng chục thuộc tính, sự kiện và liên kết. Logs có thể mang exception, stack trace và metadata; metrics có thể tạo nhiều chuỗi thời gian khi thuộc tính có quá nhiều giá trị khác nhau. Nếu không giới hạn, telemetry có thể chiếm nhiều bộ nhớ, tăng băng thông, làm backend tốn chi phí lưu trữ và khiến việc truy vấn chậm.

OpenTelemetry SDK cung cấp các giới hạn để kiểm soát kích thước từng bản ghi và số lượng thuộc tính. Cấu hình đúng giúp giữ lại dữ liệu có ích cho chẩn đoán trong khi hạn chế dữ liệu dư thừa. Cần phân biệt giới hạn bản ghi với sampling, batching và giới hạn ingest ở Collector hoặc backend: mỗi cơ chế kiểm soát một phần khác nhau của đường truyền telemetry.

## 1. Vì sao cần giới hạn dữ liệu telemetry?

Một span có thể chứa thuộc tính HTTP, database, messaging, exception và dữ liệu nghiệp vụ. Nếu ứng dụng đưa toàn bộ header, câu SQL, payload hoặc URL đầy đủ vào span, kích thước dữ liệu tăng nhanh. Một request fan-out qua nhiều dịch vụ còn tạo nhiều span, khiến tổng lượng telemetry tăng theo số lần gọi.

Logs cũng có thể rất lớn. Một exception có stack trace dài, một message body hoặc một object được serialize có thể tạo ra log record lớn hơn nhiều so với thông tin cần thiết để điều tra. Nếu log attributes chứa request ID, user ID hoặc URL duy nhất, backend có thể phải xử lý lượng giá trị thuộc tính rất lớn.

Giới hạn dữ liệu có ba mục tiêu:

- **Kiểm soát kích thước:** tránh một span hoặc log record chứa quá nhiều thuộc tính hoặc giá trị quá dài.
- **Kiểm soát số lượng cấu trúc con:** giới hạn số event và link trong một span.
- **Kiểm soát cardinality:** hạn chế số tổ hợp thuộc tính khác nhau của metric để tránh tạo quá nhiều time series.

Giới hạn phải được chọn theo nhu cầu điều tra. Nếu đặt quá thấp, thông tin lỗi hoặc quan hệ giữa các span có thể bị mất. Nếu đặt quá cao, SDK và backend phải xử lý dữ liệu không cần thiết.

## 2. Phân biệt các loại giới hạn

| Cơ chế | Kiểm soát điều gì? | Ví dụ |
|---|---|---|
| Attribute count limit | Số thuộc tính trong một span hoặc log record | Giữ tối đa 64 attributes trên span |
| Attribute value length limit | Độ dài giá trị thuộc tính dạng chuỗi | Cắt chuỗi dài vượt 1.024 ký tự theo giới hạn SDK |
| Span event limit | Số sự kiện gắn với một span | Giữ tối đa 32 events |
| Span link limit | Số liên kết gắn với một span | Giữ tối đa 32 links |
| Event/link attribute limit | Số thuộc tính bên trong mỗi event hoặc link | Giữ tối đa 16 attributes cho mỗi event |
| Metric cardinality limit | Số tập thuộc tính khác nhau được ghi nhận cho một metric stream | Giới hạn số series có thể được tạo |
| Batch/queue limit | Số lượng dữ liệu đang chờ export | Giới hạn bộ nhớ và dữ liệu trong hàng đợi |
| Collector/backend limit | Kích thước request, tốc độ ingest hoặc dung lượng lưu trữ | Giới hạn payload hoặc rate theo chính sách nền tảng |

Attribute count limit không giống attribute value length limit. Một span có thể có ít thuộc tính nhưng mỗi giá trị rất dài; ngược lại, span có thể có hàng trăm thuộc tính ngắn. Cần đánh giá cả hai chiều.

Các giới hạn SDK thường tác động khi bản ghi được tạo hoặc xử lý trong SDK. Chúng không thay thế giới hạn kích thước request ở tầng HTTP/gRPC, giới hạn queue của exporter hay giới hạn ingest của backend.

## 3. Giới hạn span attributes

Span attributes mô tả một hoạt động cụ thể, chẳng hạn HTTP method, route, status code, database operation hoặc loại nghiệp vụ. Những thuộc tính này hỗ trợ lọc và phân tích trace.

Ví dụ span của một request:

~~~text
http.request.method = "POST"
http.route = "/orders"
http.response.status_code = 503
server.address = "orders.internal"
app.order.type = "express"
app.retry.count = 2
~~~

Một số giới hạn cần quan tâm:

- Số thuộc tính tối đa trên mỗi span.
- Độ dài tối đa của giá trị thuộc tính dạng chuỗi.
- Số event tối đa gắn với span.
- Số link tối đa gắn với span.
- Số thuộc tính tối đa bên trong mỗi event.
- Số thuộc tính tối đa bên trong mỗi link.

Khi vượt giới hạn số lượng, các thuộc tính, event hoặc link vượt ngưỡng có thể bị loại bỏ theo quy tắc SDK. Khi vượt giới hạn độ dài, giá trị chuỗi có thể bị cắt ngắn. Hành vi cụ thể cần được kiểm tra theo SDK và phiên bản đang dùng; không nên dựa vào giả định rằng mọi backend sẽ tự cắt dữ liệu giống nhau.

### 3.1. Chọn thuộc tính span có giá trị

Nên ưu tiên thuộc tính giúp trả lời câu hỏi vận hành:

- Request đi qua route hoặc operation nào?
- Thành phần nào trả về lỗi?
- Database hay messaging system nào được gọi?
- Loại lỗi hoặc trạng thái nghiệp vụ là gì?
- Phiên bản service hoặc dependency nào liên quan?

Tránh đưa các giá trị ít có ích hoặc quá lớn như toàn bộ HTTP headers, request body, response body, câu SQL có tham số nhạy cảm, token, cookie hoặc object đã serialize.

Nếu cần lưu thông tin nghiệp vụ, hãy chọn một tập trường nhỏ và ổn định. Ví dụ, dùng `app.order.type` thay vì serialize toàn bộ đối tượng Order. Không đưa email, số điện thoại, access token hoặc thông tin cá nhân vào span attributes nếu không có nhu cầu và chính sách xử lý rõ ràng.

## 4. Cấu hình SpanLimits trong Java SDK

Khi tự khởi tạo SDK, có thể cấu hình giới hạn qua `SpanLimits` và gắn vào `SdkTracerProvider`.

Ví dụ:

~~~java
SpanLimits spanLimits = SpanLimits.builder()
    .setMaxNumberOfAttributes(64)
    .setMaxAttributeValueLength(1024)
    .setMaxNumberOfEvents(32)
    .setMaxNumberOfLinks(32)
    .setMaxNumberOfAttributesPerEvent(16)
    .setMaxNumberOfAttributesPerLink(16)
    .build();

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .setSpanLimits(spanLimits)
        .addSpanProcessor(
            BatchSpanProcessor.builder(spanExporter).build()
        )
        .build();
~~~

Các con số trong ví dụ là giá trị minh họa, không phải cấu hình phù hợp cho mọi service. Một hệ thống có nhiều span database và messaging có thể cần event/link limit khác với service HTTP đơn giản. Cần đo kích thước dữ liệu thực tế và kiểm tra số thuộc tính quan trọng bị loại bỏ trước khi áp dụng rộng.

Nếu dùng Java Agent hoặc SDK auto-configuration, có thể đặt giới hạn bằng biến môi trường thay vì tạo provider thủ công. Cần xác minh biến được hỗ trợ trong phiên bản agent/SDK đang chạy.

## 5. Giới hạn events và links

Span event ghi nhận một sự kiện xảy ra trong khoảng thời gian của span, ví dụ exception hoặc một mốc xử lý quan trọng. Span link biểu diễn quan hệ với span khác mà không nhất thiết là quan hệ cha-con, thường hữu ích với xử lý bất đồng bộ, batch hoặc fan-in.

Một span có thể phát sinh nhiều event nếu ứng dụng ghi log từng bước lặp hoặc ghi từng message trong một batch. Một span cũng có thể có nhiều link khi gom nhiều message hoặc trace đầu vào. Nếu số lượng không được kiểm soát, kích thước span tăng nhanh.

Nên:

- Chỉ tạo event cho mốc có giá trị chẩn đoán, không dùng event thay cho log từng vòng lặp.
- Không thêm toàn bộ nội dung message vào event attributes.
- Dùng link để thể hiện quan hệ trace khi mô hình xử lý phù hợp, nhưng tránh tạo link cho từng phần tử không cần thiết.
- Đặt giới hạn event/link theo tải và kiểm tra các trường hợp batch lớn.
- Ghi nhận rõ trong tài liệu rằng một số event/link có thể bị loại bỏ khi vượt giới hạn.

Exception event cần giữ thông tin đủ để chẩn đoán, nhưng stack trace và message có thể chứa dữ liệu nhạy cảm hoặc rất dài. Hãy lọc thông tin trước khi ghi và cân nhắc giới hạn giá trị thuộc tính.

## 6. Giới hạn dữ liệu log record

Một log record của OpenTelemetry có thể chứa timestamp, severity, body, attributes và context như trace ID, span ID. Log attributes giúp lọc log theo service, operation hoặc loại lỗi; body thường chứa thông điệp chính.

Ví dụ:

~~~text
Timestamp: 2026-12-05T10:15:30Z
Severity: ERROR
Body: "Payment authorization failed"
Attributes:
  payment.provider = "gateway-a"
  payment.failure.code = "TIMEOUT"
  retry.count = 2
TraceId: "..."
SpanId: "..."
~~~

Cần phân biệt hai phần:

- **Attributes:** metadata có cấu trúc, phù hợp để lọc hoặc nhóm log.
- **Body:** nội dung chính của log, có thể là chuỗi hoặc giá trị có cấu trúc.

Giới hạn số lượng và độ dài thuộc tính của log record không đồng nghĩa giới hạn mọi nội dung trong body. Nếu body chứa stack trace hoặc payload lớn, cần kiểm soát tại logging framework/appender, chính sách tạo log hoặc tầng Collector/backend. Không giả định `LogRecordLimits` tự động xóa secret hay giới hạn toàn bộ body.

### 6.1. Cấu hình LogRecordLimits

Với phiên bản OpenTelemetry Java SDK hỗ trợ `LogRecordLimits`, có thể cấu hình số lượng và độ dài thuộc tính log khi tạo `SdkLoggerProvider`:

~~~java
LogRecordLimits logLimits = LogRecordLimits.builder()
    .setMaxNumberOfAttributes(64)
    .setMaxAttributeValueLength(1024)
    .build();

SdkLoggerProvider loggerProvider =
    SdkLoggerProvider.builder()
        .setLogRecordLimits(logLimits)
        .addLogRecordProcessor(logRecordProcessor)
        .build();
~~~

API logs và tên phương thức có thể thay đổi theo phiên bản SDK. Cần dùng đúng artifact và phiên bản đang triển khai; nếu dùng Java Agent hoặc starter, kiểm tra khả năng cấu hình log limits của cơ chế đó trước khi thêm một LoggerProvider thủ công.

### 6.2. Giữ context mà không làm log phình to

Trace ID và span ID giúp liên kết log với trace. Chúng thường có giá trị chẩn đoán cao và kích thước cố định. Nên giữ các trường context này khi log được phát trong một span đang hoạt động.

Không đưa toàn bộ request headers hoặc object nghiệp vụ vào log attributes chỉ để hỗ trợ tìm kiếm. Thay vào đó, chọn một số trường có kiểm soát như `http.route`, `error.type`, `payment.failure.code` hoặc `app.operation`. Những trường này dễ chuẩn hóa và ít tạo cardinality hơn giá trị duy nhất theo từng request.

## 7. Giới hạn attribute count và value length

Attribute count limit kiểm soát số cặp key-value. Attribute value length limit kiểm soát độ dài của giá trị, chủ yếu với chuỗi. Hai giới hạn cần được cấu hình theo mục đích khác nhau.

Ví dụ, một span có thể có:

~~~text
http.request.method = "POST"
http.route = "/orders/{orderId}"
app.customer.note = "<một chuỗi văn bản rất dài>"
app.debug.payload = "<toàn bộ request body>"
~~~

Nếu giới hạn số lượng là 64, những thuộc tính vượt ngưỡng có thể không được giữ. Nếu giới hạn độ dài chuỗi là 1.024, giá trị quá dài có thể bị cắt theo cách SDK quy định. Cắt chuỗi không tương đương che dữ liệu nhạy cảm: phần đầu của token hoặc thông tin cá nhân vẫn có thể còn nguyên.

Cần thiết kế thuộc tính trước khi cấu hình giới hạn:

1. Xác định thuộc tính bắt buộc cho điều tra.
2. Đặt tên theo semantic conventions nếu đã có quy ước chuẩn.
3. Chọn kiểu dữ liệu phù hợp, tránh serialize object lớn thành chuỗi.
4. Giới hạn giá trị có thể tăng không kiểm soát.
5. Loại bỏ hoặc che dữ liệu nhạy cảm trước khi tạo telemetry.
6. Kiểm tra thuộc tính quan trọng có còn hiện diện sau khi áp dụng giới hạn.

## 8. Các biến môi trường cấu hình giới hạn

Khi dùng Java Agent hoặc SDK auto-configuration, có thể cấu hình nhiều giới hạn bằng biến môi trường. Bảng sau liệt kê các tên thường dùng theo OpenTelemetry SDK configuration; hỗ trợ cụ thể cần được xác nhận với phiên bản agent/SDK:

| Biến môi trường | Ý nghĩa |
|---|---|
| `OTEL_ATTRIBUTE_COUNT_LIMIT` | Giới hạn số thuộc tính chung cho các loại dữ liệu áp dụng |
| `OTEL_ATTRIBUTE_VALUE_LENGTH_LIMIT` | Giới hạn độ dài giá trị thuộc tính dạng chuỗi |
| `OTEL_SPAN_ATTRIBUTE_COUNT_LIMIT` | Giới hạn số thuộc tính trên mỗi span |
| `OTEL_SPAN_EVENT_COUNT_LIMIT` | Giới hạn số event trên mỗi span |
| `OTEL_SPAN_LINK_COUNT_LIMIT` | Giới hạn số link trên mỗi span |
| `OTEL_EVENT_ATTRIBUTE_COUNT_LIMIT` | Giới hạn số thuộc tính trên mỗi event |
| `OTEL_LINK_ATTRIBUTE_COUNT_LIMIT` | Giới hạn số thuộc tính trên mỗi link |
| `OTEL_LOGRECORD_ATTRIBUTE_COUNT_LIMIT` | Giới hạn số thuộc tính trên mỗi log record |
| `OTEL_LOGRECORD_ATTRIBUTE_VALUE_LENGTH_LIMIT` | Giới hạn độ dài giá trị thuộc tính của log record |
| `OTEL_CARDINALITY_LIMIT` | Giới hạn cardinality metrics nếu SDK và phiên bản hỗ trợ |

Các giới hạn riêng theo signal thường ghi đè giới hạn chung cho phạm vi tương ứng. Nếu không đặt giá trị riêng, SDK có thể dùng giá trị chung hoặc mặc định theo đặc tả. Không nên giả định mọi biến đều được hỗ trợ bởi mọi bản Java Agent, starter hoặc SDK; hãy kiểm tra cấu hình của đúng phiên bản.

Ví dụ cấu hình cho một service Spring Boot:

~~~bash
OTEL_SERVICE_NAME=orders-service
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc

OTEL_ATTRIBUTE_COUNT_LIMIT=64
OTEL_ATTRIBUTE_VALUE_LENGTH_LIMIT=1024
OTEL_SPAN_ATTRIBUTE_COUNT_LIMIT=64
OTEL_SPAN_EVENT_COUNT_LIMIT=32
OTEL_SPAN_LINK_COUNT_LIMIT=32
OTEL_EVENT_ATTRIBUTE_COUNT_LIMIT=16
OTEL_LINK_ATTRIBUTE_COUNT_LIMIT=16
OTEL_LOGRECORD_ATTRIBUTE_COUNT_LIMIT=64
OTEL_LOGRECORD_ATTRIBUTE_VALUE_LENGTH_LIMIT=1024
OTEL_CARDINALITY_LIMIT=1000

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
~~~

Các giá trị ở đây chỉ minh họa cách cấu hình. Trước khi áp dụng production, cần xác nhận phiên bản Java Agent hỗ trợ từng biến và kiểm tra ảnh hưởng đến trace, log và metrics thực tế.

## 9. Cardinality của metric attributes

Metrics khác traces và logs ở cách dữ liệu được tổng hợp. Mỗi tổ hợp thuộc tính của một metric có thể tạo một time series riêng. Nếu một histogram `http.server.request.duration` hoặc metric đếm request có thêm `user.id`, `request.id` hay URL đầy đủ, số time series có thể tăng rất nhanh.

Ví dụ:

| Attribute | Cardinality dự kiến | Khuyến nghị |
|---|---|---|
| `service.name` | Thấp | Dùng để nhóm theo service |
| `http.request.method` | Thấp | Dùng nếu theo convention |
| `http.route` | Thấp đến vừa nếu route được chuẩn hóa | Dùng route template, không dùng URL đầy đủ |
| `http.response.status_code` | Hữu hạn | Hữu ích cho phân tích lỗi |
| `user.id` | Rất cao | Không dùng làm metric dimension |
| `request.id` | Gần như duy nhất mỗi request | Không dùng làm metric dimension |
| `url.full` | Có thể rất cao | Tránh dùng trực tiếp làm dimension |

Metric cardinality limit có thể khiến SDK tổng hợp các phép đo vượt ngưỡng vào một nhóm overflow hoặc áp dụng hành vi giới hạn theo implementation. Điều này giúp bảo vệ bộ nhớ nhưng làm giảm khả năng phân tách theo những thuộc tính vượt giới hạn. Hãy kiểm tra hành vi overflow và các chỉ số báo hiệu cardinality limit của SDK đang dùng.

Đối với traces và logs, thuộc tính có nhiều giá trị vẫn có thể hữu ích cho điều tra nếu được kiểm soát và bảo vệ. Đối với metrics, nên chọn dimensions có tập giá trị hữu hạn và có ý nghĩa tổng hợp.

## 10. Giới hạn SDK khác sampling và batching như thế nào?

Ba cơ chế thường bị nhầm lẫn:

- **Sampling:** quyết định trace hoặc span nào được giữ lại để xử lý và export. Sampling kiểm soát số lượng telemetry được chọn.
- **Record limits:** giới hạn số thuộc tính, event, link hoặc độ dài giá trị bên trong một bản ghi đã được tạo. Record limits kiểm soát kích thước từng bản ghi.
- **Batching và queue:** gom dữ liệu và giữ dữ liệu chờ export. Chúng kiểm soát cách dữ liệu được gửi và lượng dữ liệu tạm thời trong bộ nhớ.

Ví dụ, sampler giữ 10% trace nhưng mỗi trace được giữ vẫn có thể chứa span quá lớn nếu không có record limits. Ngược lại, giới hạn 64 attributes trên span không làm giảm số trace được tạo. Batch processor có thể gom nhiều span nhỏ thành một request, nhưng không tự loại bỏ các thuộc tính dư thừa bên trong span.

Collector và backend còn có các giới hạn riêng như request body size, rate limit, memory limit, retention và quota ingest. Cấu hình SDK tốt vẫn cần được kết hợp với giám sát và giới hạn ở các tầng sau.

## 11. Chiến lược chọn giá trị giới hạn

Không nên chọn mọi giới hạn bằng cùng một con số cho mọi ứng dụng. Hãy dựa vào dữ liệu thực tế và tình huống chẩn đoán:

1. **Lập danh sách trường bắt buộc:** xác định attributes, events và links cần có để điều tra lỗi, độ trễ và dependency.
2. **Đo dữ liệu hiện tại:** quan sát kích thước span/log, số thuộc tính, độ dài chuỗi và cardinality metrics.
3. **Đặt ngưỡng ban đầu:** chọn giới hạn đủ cao để giữ trường quan trọng và đủ thấp để loại dữ liệu dư thừa.
4. **Kiểm tra trường bị loại bỏ:** tạo request đại diện, bao gồm lỗi, batch, fan-out và exception dài.
5. **So sánh trước và sau:** kiểm tra khả năng tìm trace, liên kết log, phân tích metrics và chi phí ingest.
6. **Điều chỉnh theo từng signal:** traces, logs và metrics có nhu cầu khác nhau; tránh ép một giới hạn chung nếu không phù hợp.
7. **Theo dõi sau triển khai:** quan sát exporter errors, SDK warnings, Collector receiver/exporter metrics và backend ingestion.

Một service thanh toán có thể cần giữ exception event và một số thuộc tính provider để chẩn đoán lỗi. Một service xử lý ảnh có thể cần kiểm soát log body hoặc metadata kích thước lớn. Một API gateway có thể cần route và status code nhưng không cần toàn bộ headers.

## 12. Bảo mật và lọc dữ liệu trước khi áp dụng limits

Giới hạn kích thước không phải cơ chế bảo vệ dữ liệu nhạy cảm. Một access token dài 2.000 ký tự nếu bị cắt còn 1.024 ký tự vẫn là dữ liệu bí mật. Tương tự, giới hạn số thuộc tính không bảo đảm thuộc tính bị loại bỏ chính là thuộc tính nhạy cảm.

Nên áp dụng các biện pháp sau:

- Không tạo telemetry chứa password, access token, cookie hoặc private key.
- Allowlist header cần thiết thay vì thu thập toàn bộ request headers.
- Chuẩn hóa URL thành route template để loại query string và ID động.
- Che hoặc loại dữ liệu cá nhân trước khi tạo span/log record.
- Không serialize toàn bộ request/response object vào attributes.
- Kiểm soát việc ghi exception message nếu message có thể chứa thông tin đầu vào nhạy cảm.
- Dùng Collector processor hoặc chính sách backend để lọc bổ sung trước khi lưu trữ.

Việc lọc càng sớm càng tốt giúp giảm nguy cơ dữ liệu nhạy cảm đi qua mạng và queue. Collector là lớp bảo vệ bổ sung, không nên là nơi duy nhất chịu trách nhiệm loại secret nếu ứng dụng đã tạo ra dữ liệu đó.

## 13. Ví dụ kiểm tra một request sau khi cấu hình limits

Giả sử một request tạo span với 90 attributes, 40 events và một attribute có chuỗi rất dài. SDK được cấu hình:

- Tối đa 64 span attributes.
- Tối đa 32 events.
- Giá trị attribute dạng chuỗi tối đa 1.024.
- Tối đa 16 attributes cho mỗi event.

Sau khi chạy request, nhóm kiểm tra trace tại backend và xác minh:

1. Các thuộc tính quan trọng như route, method, status code và service identity còn hiện diện.
2. Số event không vượt giới hạn đã cấu hình.
3. Các giá trị dài đã được xử lý theo hành vi SDK.
4. Không có token hoặc dữ liệu cá nhân trong attributes còn lại.
5. Log record liên quan giữ trace ID và span ID.
6. Metrics không tạo dimensions theo request ID hoặc user ID.
7. Collector không báo lỗi do request payload hoặc ingest vượt giới hạn.

Nếu thiếu một trường quan trọng, cần điều chỉnh instrumentation hoặc giới hạn. Không nên chỉ tăng mọi giới hạn; trước tiên xác định trường nào thực sự cần cho chẩn đoán.

## 14. Checklist cấu hình giới hạn telemetry

- [ ] Đã xác định span attributes cần thiết cho chẩn đoán.
- [ ] Đã đặt giới hạn số lượng span attributes.
- [ ] Đã đặt giới hạn độ dài giá trị attribute phù hợp.
- [ ] Đã giới hạn số event và link trên mỗi span.
- [ ] Đã giới hạn attributes bên trong event và link.
- [ ] Đã kiểm soát số lượng và độ dài attributes của log record.
- [ ] Log body và stack trace lớn có chính sách riêng ở logging pipeline.
- [ ] Metric dimensions dùng tập giá trị có cardinality được kiểm soát.
- [ ] Đã phân biệt record limits với sampling, batching và queue.
- [ ] Secret và dữ liệu cá nhân được lọc trước khi export; truncation không được xem là redaction.
- [ ] Biến môi trường và API cấu hình được xác minh theo phiên bản SDK/agent.
- [ ] Đã kiểm thử trace, log và metrics sau khi áp dụng giới hạn.

## 15. Kết luận

Giới hạn span, log và thuộc tính giúp OpenTelemetry SDK kiểm soát kích thước telemetry và bảo vệ tài nguyên của ứng dụng. Span limits quản lý số thuộc tính, độ dài giá trị, event và link; log record limits kiểm soát metadata có cấu trúc của log; metric cardinality limits kiểm soát số tổ hợp thuộc tính tạo time series.

Trong Java/Spring Boot, có thể cấu hình qua SDK builder khi tự quản lý provider hoặc dùng biến môi trường khi Java Agent/auto-configuration hỗ trợ. Giá trị giới hạn cần dựa trên dữ liệu thực tế, được kiểm tra theo từng signal và kết hợp với sampling, batching, Collector và backend. Đặc biệt, giới hạn kích thước không thay thế việc lọc secret và dữ liệu cá nhân trước khi telemetry rời khỏi ứng dụng.
