# Giới hạn bản ghi, thuộc tính và dữ liệu nhạy cảm

Log giúp điều tra lỗi và hiểu hành vi của ứng dụng Java/Spring Boot, nhưng mỗi log record cũng tiêu tốn bộ nhớ, băng thông, dung lượng lưu trữ và chi phí truy vấn. Một record chứa toàn bộ HTTP request, response, object nghiệp vụ hoặc stack trace quá lớn có thể làm pipeline nghẽn và vô tình đưa dữ liệu bí mật vào hệ thống quan sát.

OpenTelemetry cung cấp cấu trúc log có kiểu và các giới hạn cho attributes ở SDK. Tuy vậy, giới hạn kỹ thuật không thay thế việc thiết kế nội dung log an toàn. Ứng dụng cần quyết định trường nào thật sự cần ghi, giới hạn kích thước từng giá trị và tổng payload, đồng thời kiểm soát dữ liệu trước khi phát log. Collector có thể bổ sung lọc và redaction như một lớp bảo vệ tiếp theo.

## 1. Một LogRecord chứa những gì?

OpenTelemetry Log Data Model biểu diễn log record bằng nhiều trường có vai trò riêng:

| Trường | Mục đích | Ví dụ |
|---|---|---|
| `Timestamp` | Thời điểm sự kiện xảy ra | Thời điểm đơn hàng được tạo |
| `ObservedTimestamp` | Thời điểm hệ thống thu thập quan sát record | Thời điểm Collector đọc dòng log |
| `TraceId`, `SpanId`, `TraceFlags` | Liên kết log với trace/span hiện hành | Log phát sinh trong `orders.create` |
| `SeverityText`, `SeverityNumber` | Mức độ nghiêm trọng | `WARN`, `ERROR` |
| `Body` | Nội dung chính của log, có thể là giá trị có cấu trúc | `Payment authorization failed` |
| `Attributes` | Các trường key-value bổ sung | `payment.provider`, `error.type` |
| `Resource` | Nhận diện nguồn phát telemetry | `service.name`, `service.version` |
| `InstrumentationScope` | Nhận diện thư viện hoặc phạm vi instrumentation phát record | Tên instrumentation và phiên bản |

Không nên dồn mọi thứ vào `Body` dưới dạng một chuỗi JSON lớn. Những trường cần truy vấn nên có tên và kiểu rõ ràng; nội dung mô tả ngắn gọn nên nằm trong Body. Resource chứa thông tin ổn định của dịch vụ, còn Attributes mô tả sự kiện cụ thể.

## 2. Giới hạn số lượng và độ dài attributes

Attributes là các cặp key-value có kiểu. Chúng có thể là chuỗi, boolean, số nguyên, số thực hoặc mảng đồng kiểu. Nếu một record ghi hàng trăm trường hoặc có nhiều chuỗi rất dài, kích thước telemetry tăng nhanh và việc lập chỉ mục trở nên tốn kém.

OpenTelemetry SDK có các giới hạn chung cho attributes, trong đó có:

- **Attribute count limit**: giới hạn số lượng attributes được giữ trên một record.
- **Attribute value length limit**: giới hạn độ dài giá trị chuỗi của attribute.

Với log records, cấu hình SDK có thể dùng `OTEL_LOGRECORD_ATTRIBUTE_COUNT_LIMIT`. Nếu không đặt giới hạn riêng cho log record, `OTEL_ATTRIBUTE_COUNT_LIMIT` là cấu hình chung có thể được áp dụng theo quy tắc SDK. `OTEL_ATTRIBUTE_VALUE_LENGTH_LIMIT` đặt giới hạn độ dài giá trị chuỗi attributes theo cấu hình SDK hỗ trợ.

Ví dụ cấu hình cho Java agent hoặc SDK autoconfigure:

```bash
OTEL_LOGRECORD_ATTRIBUTE_COUNT_LIMIT=64
OTEL_ATTRIBUTE_COUNT_LIMIT=128
OTEL_ATTRIBUTE_VALUE_LENGTH_LIMIT=1024
```

Trong ví dụ, log record được giới hạn tối đa 64 attributes; giới hạn chung 128 áp dụng cho các trường hợp không có giới hạn signal-specific tương ứng. Giá trị chuỗi attribute được giới hạn theo cấu hình độ dài. Cần kiểm tra phiên bản Java agent/SDK đang dùng để xác nhận các biến môi trường được hỗ trợ và quy tắc ưu tiên giữa cấu hình chung với cấu hình riêng.

Khi vượt giới hạn, SDK có thể bỏ bớt attributes hoặc cắt ngắn giá trị chuỗi theo quy tắc của SDK; số lượng attributes bị loại có thể được phản ánh trong metadata `dropped_attributes_count`. Không dựa vào thứ tự attributes để bảo đảm một trường quan trọng luôn được giữ. Hãy giảm dữ liệu ngay từ ứng dụng và đặt các giới hạn phù hợp trước khi phát record.

## 3. Giới hạn attributes không tự giới hạn toàn bộ Body

Giới hạn số lượng và độ dài attributes không đồng nghĩa mọi phần của log record đều có cùng giới hạn. Body có thể chứa chuỗi dài hoặc một giá trị có cấu trúc. Một stack trace, serialized request hoặc response JSON có thể lớn dù số lượng attributes rất thấp.

Do đó, cần có chính sách riêng cho:

- Độ dài Body và thông điệp lỗi.
- Số lượng và độ dài stack trace frames.
- Kích thước object hoặc mảng được chuyển thành log body.
- Tổng kích thước record và batch OTLP.
- Kích thước request mà Collector và backend chấp nhận.

Đừng xem SDK attribute limit là cơ chế bảo vệ payload tổng thể. Hãy giới hạn Body ở nơi tạo log, tránh serialize object lớn và kiểm tra giới hạn batch/export ở các tầng vận chuyển.

## 4. Chọn dữ liệu cần ghi theo mục đích điều tra

Mỗi trường log nên giúp trả lời một câu hỏi vận hành cụ thể. Trước khi thêm attribute, hãy xác định ai sẽ dùng nó, truy vấn nào cần trường đó và giá trị có nhạy cảm hay không.

Ví dụ một log record cho thao tác thanh toán có thể cần:

| Trường | Ví dụ | Lý do |
|---|---|---|
| Body | `Payment authorization failed` | Mô tả ngắn sự kiện |
| `payment.provider` | `acme-pay` | Phân biệt hệ thống thanh toán |
| `payment.operation` | `authorize` | Xác định thao tác |
| `error.type` | `GatewayTimeout` | Nhóm lỗi |
| `retry.attempt` | `2` | Theo dõi lần thử |
| `service.name` | `checkout-api` | Nhận diện dịch vụ qua Resource |

Không nhất thiết phải ghi toàn bộ request để điều tra một lỗi thanh toán. Một tập trường nhỏ, ổn định và có ngữ nghĩa rõ thường hữu ích hơn một payload đầy đủ nhưng khó truy vấn và có rủi ro dữ liệu.

## 5. Tránh log dữ liệu nhạy cảm ngay từ nguồn

Biện pháp tốt nhất là không đưa dữ liệu nhạy cảm vào log nếu không có nhu cầu hợp lệ và được phê duyệt. Những dữ liệu thường cần loại trừ hoặc xử lý đặc biệt gồm:

- Password, API key, access token, refresh token, private key và session secret.
- Cookie, header `Authorization` và thông tin xác thực trong URL.
- Số thẻ thanh toán, mã bảo mật thẻ và dữ liệu tài chính không cần cho chẩn đoán.
- Email, số điện thoại, địa chỉ, số định danh hoặc thông tin cá nhân khác.
- Nội dung request/response có thể chứa dữ liệu người dùng hoặc bí mật nghiệp vụ.
- SQL bind parameters, connection string hoặc cấu hình có credential.

Không log nguyên object request, principal, session hoặc exception message nếu chúng có thể chứa các trường trên. Cũng không đưa secret vào baggage, span attributes hay metric attributes với suy nghĩ rằng chúng chỉ xuất hiện trong log ở một nơi; các tín hiệu có thể được chuyển tiếp và lưu ở nhiều hệ thống.

Nếu cần liên kết sự kiện với một đối tượng, cân nhắc dùng mã tham chiếu nội bộ đã được kiểm soát hoặc giá trị giả danh hóa theo chính sách tổ chức. Hash không tự động làm dữ liệu vô danh: giá trị có miền nhỏ hoặc có thể đoán được vẫn có thể bị dò ngược.

## 6. Allowlist tốt hơn việc cố gắng che mọi thứ

Một cách an toàn là xây dựng log record từ các trường được cho phép thay vì serialize toàn bộ object rồi tìm cách xóa những trường nhạy cảm. Allowlist giúp thay đổi schema nghiệp vụ ít có khả năng vô tình làm lộ trường mới.

Ví dụ, chỉ chọn các trường an toàn từ command:

```java
logger.logRecordBuilder()
        .setSeverity(Severity.INFO)
        .setBody("Order accepted")
        .setAttribute(AttributeKey.stringKey("order.channel"), command.channel())
        .setAttribute(AttributeKey.stringKey("order.type"), command.type())
        .setAttribute(AttributeKey.stringKey("order.region"), command.region())
        .emit();
```

Ví dụ không serialize `command` đầy đủ. Trước khi thêm trường mới, xác nhận trường đó không chứa thông tin cá nhân, token hoặc dữ liệu nghiệp vụ cần hạn chế. Nếu có thể, định nghĩa một DTO logging riêng chỉ gồm các trường được phép.

## 7. Rút gọn và chuẩn hóa giá trị có kiểm soát

Một số giá trị không nhạy cảm vẫn có thể quá dài, ví dụ tên lỗi từ thư viện bên ngoài hoặc thông điệp do hệ thống downstream trả về. Nên giới hạn độ dài và chuẩn hóa trước khi gắn vào log record.

```java
static String boundedText(String value, int maxCodePoints) {
    if (value == null) {
        return "";
    }

    String normalized = value.replace('\r', ' ').replace('\n', ' ');
    int count = normalized.codePointCount(0, normalized.length());
    if (count <= maxCodePoints) {
        return normalized;
    }

    int end = normalized.offsetByCodePoints(0, maxCodePoints);
    return normalized.substring(0, end) + "…";
}
```

Hàm ví dụ giới hạn theo Unicode code points để tránh cắt đôi một surrogate pair. Nó chỉ xử lý độ dài và xuống dòng; nó không phát hiện hoặc che mọi loại secret. Redaction cần hiểu cấu trúc và nguồn dữ liệu, không nên phụ thuộc vào một regex tổng quát duy nhất.

Không rút gọn stack trace đến mức mất nguyên nhân gốc. Có thể giới hạn số frame, giữ exception type, thông điệp đã làm sạch và chuỗi nguyên nhân cần thiết. Nếu cần stack trace đầy đủ để điều tra, xác định nơi lưu, quyền truy cập và thời gian retention phù hợp.

## 8. Redaction và lọc ở Collector

Ứng dụng nên loại dữ liệu không được phép trước khi tạo record. Collector có thể bổ sung lớp phòng vệ để xóa, hash, thay thế hoặc lọc các trường theo chính sách. Một pipeline có thể dùng:

- **Attributes processor** để insert, update, hash hoặc delete các attributes được chọn.
- **Transform processor** để biến đổi log body/attributes theo quy tắc OTTL.
- **Filter processor** để loại log record theo điều kiện.
- **Redaction processor** nếu bản phân phối Collector đang dùng có hỗ trợ, để áp dụng allowlist/blocklist hoặc che giá trị theo chính sách.
- **Memory limiter và batch processor** để kiểm soát tải và gom lô; chúng không thay thế việc loại secret khỏi nội dung.

Tên processor, khả năng và cú pháp cấu hình phụ thuộc bản phân phối Core/Contrib và phiên bản Collector. Kiểm tra component có trong binary đang triển khai trước khi dựa vào nó. Không giả định một processor có mặt chỉ vì tài liệu của bản phân phối khác có đề cập.

```mermaid
flowchart LR
    A[Ứng dụng: allowlist và sanitize] --> B[OTLP receiver]
    B --> C[Memory limiter]
    C --> D[Redaction / Transform / Filter]
    D --> E[Batch]
    E --> F[Backend]
```

Collector là lớp bảo vệ bổ sung, không phải nơi duy nhất xử lý dữ liệu nhạy cảm. Nếu secret đã được gửi qua mạng đến Collector, dữ liệu đã đi qua một ranh giới hệ thống và có thể xuất hiện trong diagnostic logs, queue hoặc retry buffer trước khi bị redaction.

## 9. Giới hạn payload và backpressure

Kích thước một log record ảnh hưởng đến tổng kích thước batch OTLP. Một record rất lớn có thể làm request export vượt giới hạn receiver, tăng bộ nhớ đệm hoặc gây retry. Khi pipeline bị nghẽn, log có thể bị trễ hoặc bị drop theo chính sách queue và exporter.

Kiểm soát theo từng lớp:

1. **Ứng dụng**: giới hạn Body, số attributes và độ dài chuỗi; tránh serialize object lớn.
2. **SDK/exporter**: cấu hình batch, queue và timeout theo phiên bản, kiểm tra hành vi khi queue đầy.
3. **Collector receiver/processors**: đặt giới hạn phù hợp, dùng memory limiter và batch theo tài nguyên.
4. **Backend**: hiểu giới hạn ingest, kích thước event và retention.

Không nên khắc phục record quá lớn bằng cách chỉ tăng giới hạn payload ở mọi tầng. Trước tiên xác định trường nào tạo ra kích thước và liệu có thực sự cần giữ nó hay không.

## 10. Giới hạn log không giống giới hạn metric cardinality

Metrics có vấn đề cardinality vì mỗi tổ hợp attributes có thể tạo một time series riêng. Logs không tạo time series theo cùng cách, nhưng attributes có độ đa dạng cao vẫn làm tăng chi phí lưu trữ, indexing và truy vấn. Ví dụ, đưa `user.email`, `request.id` hoặc URL đầy đủ vào mọi log có thể tạo chỉ mục lớn và làm truy vấn đắt hơn.

Với logs, ưu tiên các trường phân loại có tập giá trị kiểm soát như `payment.provider`, `error.type`, `http.request.method`. Nếu cần định danh request để nối các record, cân nhắc trace/span IDs hoặc một correlation ID đã được phê duyệt thay vì sao chép dữ liệu cá nhân.

## 11. Severity, body và attributes cần có vai trò rõ

Severity cho biết mức độ nghiêm trọng; Body mô tả sự kiện; Attributes cung cấp dữ liệu có cấu trúc để lọc và phân tích. Không dùng severity để mã hóa loại nghiệp vụ, và không đưa toàn bộ dữ liệu có cấu trúc vào một body string chỉ để tránh attribute limit.

Ví dụ:

```java
logger.logRecordBuilder()
        .setSeverity(Severity.ERROR)
        .setBody("Payment authorization failed")
        .setAttribute(AttributeKey.stringKey("payment.provider"), "acme-pay")
        .setAttribute(AttributeKey.stringKey("error.type"), "GatewayTimeout")
        .setAttribute(AttributeKey.longKey("retry.attempt"), 2L)
        .emit();
```

Thông tin nhạy cảm không nên xuất hiện trong Body, Attributes hoặc exception message. Nếu record được liên kết với trace hiện hành, trace ID và span ID giúp chuyển từ log sang trace để xem chi tiết kỹ thuật đã được instrument ở đó.

## 12. Resource attributes cần ít và ổn định

Resource attributes được gắn với nhiều record từ cùng một nguồn. Chỉ đặt các giá trị nhận diện dịch vụ hoặc môi trường có tính ổn định, ví dụ `service.name`, `service.version`, `deployment.environment.name` và các thuộc tính runtime được chuẩn hóa.

Không đặt `user.id`, `request.id`, email hoặc thông tin của một giao dịch cụ thể vào Resource. Nếu làm vậy, mọi log từ cùng tiến trình có thể bị gắn với một giá trị không đúng phạm vi hoặc Resource bị tạo quá nhiều biến thể. Metadata của từng sự kiện thuộc LogRecord attributes nếu thật sự cần và được phép.

## 13. Quyền truy cập và retention cũng là một phần của bảo vệ log

Ngay cả khi log đã được làm sạch, dữ liệu vẫn có thể tiết lộ cấu trúc hệ thống, lỗi nội bộ hoặc hoạt động người dùng. Cần kiểm soát:

- Quyền truy cập theo vai trò và mục đích công việc.
- Mã hóa khi truyền và khi lưu theo chính sách nền tảng.
- Retention phù hợp với nhu cầu điều tra và yêu cầu quản trị dữ liệu.
- Audit truy cập và xuất dữ liệu nếu hệ thống yêu cầu.
- Tách môi trường production, staging và development khi có dữ liệu khác mức độ nhạy cảm.
- Quy trình xử lý khi phát hiện secret hoặc dữ liệu cá nhân đã bị log nhầm.

Nếu credential bị ghi vào log, xóa record khỏi backend chưa đủ. Cần xem xét rotate/revoke credential, xử lý các bản sao trong queue, archive, export và hệ thống downstream theo quy trình bảo mật của tổ chức.

## 14. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Ghi toàn bộ request/response body | Record lớn và có thể chứa dữ liệu nhạy cảm | Chỉ log trường allowlist và summary có giới hạn |
| Chỉ cấu hình attribute count limit | Body hoặc stack trace vẫn có thể quá lớn | Đặt giới hạn riêng cho body, exception và payload |
| Cho rằng SDK limit bảo vệ mọi đường log | Log file hoặc agent pipeline có thể đi qua cơ chế khác | Kiểm soát ở nguồn và từng pipeline |
| Chỉ redaction tại Collector | Secret đã rời ứng dụng trước khi bị xóa | Sanitize trước khi phát, Collector là defense in depth |
| Dùng regex tổng quát để che secret | Bỏ sót định dạng mới hoặc che nhầm dữ liệu hợp lệ | Dùng schema/allowlist và xử lý theo trường |
| Đưa ID động vào mọi attribute | Tăng chi phí indexing và truy vấn | Chỉ giữ định danh cần thiết, dùng trace correlation |
| Dùng Resource cho dữ liệu từng request | Sai phạm vi và tạo nhiều Resource variants | Đưa dữ liệu sự kiện vào LogRecord attributes |
| Tăng batch/payload limit để xử lý record phình to | Tăng bộ nhớ và nguy cơ nghẽn | Giảm payload tại nguồn và đo kích thước thực tế |
| Coi hash là ẩn danh tuyệt đối | Dữ liệu miền nhỏ có thể bị dò ngược | Dùng pseudonymization có quản lý khóa hoặc loại bỏ trường |

## 15. Kiểm thử giới hạn và redaction

Kiểm thử nên xác nhận cả dữ liệu hợp lệ được giữ và dữ liệu không được phép bị loại:

1. Tạo log record với số lượng attributes dưới và trên giới hạn.
2. Tạo attribute string ngắn và dài hơn value-length limit.
3. Tạo Body dài và stack trace lớn để xác nhận chính sách riêng cho nội dung.
4. Đưa dữ liệu giả lập như `Authorization`, cookie và số thẻ thử nghiệm vào input, rồi xác nhận chúng không xuất hiện trong record đầu ra.
5. Kiểm tra Collector transform/redaction bằng record thử và xác nhận trường đã xóa không còn trong OTLP output.
6. Kiểm tra batch lớn, queue đầy, export timeout và memory pressure.
7. Xác nhận `dropped_attributes_count` hoặc diagnostic tương ứng khi SDK loại attributes do giới hạn, nếu SDK cung cấp.
8. Kiểm tra quyền truy cập và retention ở backend theo chính sách triển khai.

Không dùng credential production thật để kiểm thử redaction. Dùng dữ liệu giả lập có cấu trúc tương tự và xác minh cả đường log ứng dụng, filelog, agent và Collector nếu hệ thống có nhiều nguồn.

## Checklist triển khai

- [ ] Chỉ ghi trường cần thiết để điều tra một câu hỏi cụ thể.
- [ ] Đặt giới hạn số lượng attributes cho log record.
- [ ] Đặt giới hạn độ dài giá trị chuỗi attributes phù hợp.
- [ ] Giới hạn Body, stack trace và tổng payload độc lập với attribute limits.
- [ ] Dùng allowlist/DTO logging thay vì serialize toàn bộ request hoặc entity.
- [ ] Không ghi password, token, cookie, payment secrets hoặc dữ liệu cá nhân không cần thiết.
- [ ] Sanitize tại ứng dụng trước khi gửi; dùng Collector redaction/filter như lớp bổ sung.
- [ ] Giữ Resource attributes ổn định và đúng phạm vi dịch vụ.
- [ ] Kiểm soát độ đa dạng của attributes để giảm indexing cost.
- [ ] Cấu hình batch, queue, timeout và memory limiter theo tải thực tế.
- [ ] Bảo vệ log bằng quyền truy cập, mã hóa, retention và audit.
- [ ] Kiểm thử giới hạn, redaction, payload lớn và tình huống pipeline bị nghẽn.

Giới hạn log record giúp kiểm soát kích thước và chi phí, còn data minimization giúp bảo vệ thông tin trước khi nó rời khỏi ứng dụng. Hãy chọn trường có chủ đích, đặt giới hạn cho attributes lẫn Body, làm sạch dữ liệu tại nguồn và dùng Collector như một lớp bảo vệ bổ sung. Cách tiếp cận này giúp logs của OpenTelemetry đủ ngữ cảnh để chẩn đoán nhưng vẫn ổn định, tiết kiệm và an toàn trong hệ thống Java/Spring Boot.
