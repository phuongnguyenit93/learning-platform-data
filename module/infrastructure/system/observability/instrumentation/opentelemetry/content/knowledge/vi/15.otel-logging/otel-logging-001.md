# Mô hình LogRecord: thời gian, mức độ, nội dung và thuộc tính

OpenTelemetry biểu diễn một bản ghi log bằng cấu trúc **LogRecord** có các trường riêng cho thời gian, mức độ nghiêm trọng, nội dung, thuộc tính và ngữ cảnh trace. Mô hình có cấu trúc giúp hệ thống phân tích log theo trường dữ liệu thay vì phải phân tích lại một chuỗi văn bản không đồng nhất.

Trong ứng dụng Java/Spring Boot, một log record có thể được tạo trực tiếp qua OpenTelemetry Logs API hoặc được chuyển đổi từ SLF4J, Logback, Log4j hay JUL thông qua bridge/appender phù hợp. Dù nguồn phát khác nhau, dữ liệu khi đi vào pipeline OpenTelemetry cần giữ rõ ý nghĩa của từng trường.

## 1. LogRecord gồm những thành phần nào?

Một LogRecord có thể mang các trường chính sau:

| Trường | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Timestamp | Thời điểm sự kiện xảy ra theo nguồn phát | Thời điểm đơn hàng được xác nhận |
| ObservedTimestamp | Thời điểm hệ thống thu thập quan sát bản ghi | Thời điểm logging bridge nhận log |
| SeverityText | Mức độ dạng văn bản từ nguồn | `WARN`, `INFO`, `ERROR` |
| SeverityNumber | Mức độ chuẩn hóa theo thang OpenTelemetry | `INFO` thường là 9 |
| Body | Nội dung chính của log | `Order accepted` |
| EventName | Tên ổn định của loại sự kiện, nếu có | `order.accepted` |
| Attributes | Các trường key-value mô tả sự kiện | `order.channel=mobile` |
| TraceId, SpanId, TraceFlags | Ngữ cảnh trace liên quan | Trace và span hiện hành |
| Resource | Thực thể phát log | `service.name=order-service` |
| Instrumentation Scope | Thư viện/thành phần phát telemetry | `com.example.orders` |

Không phải mọi trường đều bắt buộc có giá trị trong mọi bản ghi. Ví dụ, một log khởi động JVM có thể không thuộc request nào nên không có TraceId hoặc SpanId. Một log từ thư viện cũ có thể không cung cấp Timestamp nguồn, khi đó ObservedTimestamp giúp giữ lại thời điểm hệ thống quan sát được bản ghi.

## 2. Timestamp và ObservedTimestamp

Hai trường thời gian trả lời hai câu hỏi khác nhau:

- **Timestamp:** sự kiện được ghi nhận đã xảy ra khi nào theo nguồn phát.
- **ObservedTimestamp:** hệ thống OpenTelemetry quan sát hoặc tiếp nhận bản ghi khi nào.

Ví dụ, một tác vụ tạo log tại 10:00:00 nhưng logging bridge chỉ chuyển bản ghi vào pipeline lúc 10:00:02:

| Trường | Giá trị minh họa |
| --- | --- |
| Timestamp | 10:00:00 |
| ObservedTimestamp | 10:00:02 |

Chênh lệch có thể xuất hiện do queue, batching, xử lý bất đồng bộ hoặc độ trễ trong logging pipeline. Nó không nhất thiết là lỗi đồng hồ.

Thời gian trong mô hình dữ liệu OpenTelemetry được biểu diễn theo Unix epoch nanoseconds. Khi đọc OTLP JSON, các giá trị timestamp 64-bit thường được biểu diễn dưới dạng chuỗi số nguyên.

### 2.1 Khi nào dùng từng timestamp?

Nếu ứng dụng biết thời điểm sự kiện thực sự xảy ra, nên giữ thời điểm đó trong Timestamp. ObservedTimestamp hữu ích để xác định thời điểm hệ thống nhận được log, đặc biệt khi log đến muộn hoặc được chuyển đổi từ nguồn khác.

Nếu nguồn không cung cấp Timestamp, hệ thống thu thập có thể dùng ObservedTimestamp làm mốc thời gian thay thế khi cần hiển thị hoặc xử lý. Không nên ghi cùng một giá trị vào cả hai trường một cách máy móc nếu có thể giữ được thời gian sự kiện và thời gian quan sát riêng biệt.

### 2.2 Không nhầm thời gian log với thời gian span

Một log record và span có timestamp độc lập:

- Span có thời điểm bắt đầu và kết thúc mô tả thời lượng thao tác.
- Log record có timestamp mô tả một sự kiện cụ thể bên trong hoặc ngoài thao tác.
- ObservedTimestamp mô tả thời điểm hệ thống thu thập thấy log.

Một log lỗi có thể xảy ra ở giữa span dài. Timestamp của log không phải start time hoặc end time của span.

## 3. SeverityText và SeverityNumber

Severity thể hiện mức độ nghiêm trọng hoặc mức độ quan trọng của log. OpenTelemetry có hai trường:

- **SeverityText:** nhãn mức độ nguyên bản hoặc văn bản từ logging framework.
- **SeverityNumber:** giá trị số chuẩn hóa để các backend có thể so sánh và lọc nhất quán.

Các nhóm SeverityNumber được chia thành những dải:

| Nhóm | Dải SeverityNumber | Giá trị đại diện thường dùng |
| --- | ---: | ---: |
| TRACE | 1–4 | 1 |
| DEBUG | 5–8 | 5 |
| INFO | 9–12 | 9 |
| WARN | 13–16 | 13 |
| ERROR | 17–20 | 17 |
| FATAL | 21–24 | 21 |
| Unspecified | 0 | 0 |

Các giá trị trong cùng một nhóm cho phép biểu diễn mức độ chi tiết hơn nếu nguồn phát hỗ trợ. Ví dụ, TRACE2 hoặc DEBUG3 vẫn thuộc nhóm tương ứng nhưng có mức số cao hơn trong dải đó.

SeverityNumber không phải mã HTTP status và cũng không phải trạng thái của span. Một log có Severity ERROR không tự động có nghĩa span hiện hành đã được đặt status ERROR.

### 3.1 Ánh xạ từ logging framework

Khi bridge chuyển log từ framework khác, mức độ thường được ánh xạ theo ngữ nghĩa:

| Mức nguồn phổ biến | Nhóm OpenTelemetry |
| --- | --- |
| SLF4J TRACE | TRACE |
| SLF4J DEBUG | DEBUG |
| SLF4J INFO | INFO |
| SLF4J WARN | WARN |
| SLF4J ERROR | ERROR |

Một số framework có mức FATAL riêng; khi có, bridge có thể ánh xạ sang nhóm FATAL. Hãy kiểm tra mapping của bridge/appender đang sử dụng thay vì giả định mọi integration ánh xạ giống hệt nhau.

Giữ SeverityText hữu ích khi cần biết chính xác nhãn nguồn. SeverityNumber giúp backend chuẩn hóa truy vấn giữa nhiều framework và dịch vụ.

## 4. Body là nội dung chính của bản ghi

Body chứa nội dung log chính. Trong OpenTelemetry Log Data Model, Body có thể là một giá trị AnyValue, không chỉ là chuỗi văn bản.

Các kiểu Body có thể gặp:

- Chuỗi: `Order accepted`.
- Số hoặc boolean khi nguồn log biểu diễn một giá trị đơn.
- Danh sách hoặc cấu trúc key-value khi cần giữ payload có cấu trúc.

Ví dụ chuỗi:

```text
Body = "Payment authorization completed"
```

Ví dụ body có cấu trúc:

```json
{
  "action": "payment.authorized",
  "result": "success",
  "provider": "bank-a"
}
```

Trong thực tế, nên ưu tiên body ngắn gọn, dễ đọc. Các trường cần truy vấn hoặc lọc thường xuyên nên được đưa vào Attributes thay vì nhúng toàn bộ vào một câu văn.

Body không nên chứa token, mật khẩu, session cookie hoặc payload nhạy cảm. Log là dữ liệu được sao chép và lưu trữ qua nhiều hệ thống; nội dung không cần thiết làm tăng rủi ro và chi phí.

## 5. EventName và tên sự kiện ổn định

Một LogRecord có thể có EventName để định danh loại sự kiện theo một tên ổn định, chẳng hạn:

- `order.accepted`
- `payment.authorization.failed`
- `inventory.reservation.completed`

EventName giúp nhóm các bản ghi cùng loại ngay cả khi Body có thông tin thay đổi theo từng lần xảy ra.

Ví dụ:

| EventName | Body |
| --- | --- |
| `order.accepted` | `Order 812 was accepted` |
| `order.accepted` | `Order 913 was accepted` |

Tên sự kiện ổn định nên được tách khỏi dữ liệu động như order ID. Nếu framework hoặc bridge chưa hỗ trợ EventName, có thể dùng một attribute có quy ước rõ ràng, nhưng không nên tạo nhiều cách biểu diễn cùng một sự kiện trong cùng hệ thống.

EventName là trường riêng của LogRecord trong mô hình dữ liệu hiện hành; không nên nhầm nó với tên logger hoặc instrumentation scope.

## 6. Attributes mô tả ngữ cảnh có cấu trúc

Attributes là tập key-value bổ sung thông tin cho log record. Chúng phù hợp với dữ liệu cần tìm kiếm, lọc, nhóm hoặc tạo cảnh báo.

Ví dụ:

```text
event.name = payment.authorization.failed
payment.provider = bank-a
payment.method = card
error.type = PaymentTimeout
retry.attempt = 2
```

Các giá trị attribute có kiểu, không chỉ là chuỗi. OpenTelemetry AnyValue hỗ trợ các giá trị như string, boolean, integer, double, byte array, array và key-value list.

### 6.1 Chọn Body hay Attribute?

| Thông tin | Vị trí phù hợp | Lý do |
| --- | --- | --- |
| Câu mô tả dễ đọc | Body | Nội dung chính cho người đọc |
| Loại sự kiện ổn định | EventName | Nhóm các bản ghi cùng loại |
| Mã trạng thái nghiệp vụ | Attribute | Dễ lọc và tổng hợp |
| Nhà cung cấp thanh toán | Attribute | Trường có cấu trúc để truy vấn |
| Nội dung stack trace | Attribute theo semantic convention | Có thể được phân tích riêng |
| Dữ liệu payload lớn | Thường không đưa toàn bộ vào log | Tránh tăng chi phí và rủi ro dữ liệu |

Không đưa tất cả dữ liệu vào Body chỉ vì logging framework hỗ trợ chuỗi. Một câu log như `Payment failed for bank-a after 2 retries` dễ đọc nhưng khó truy vấn chính xác hơn khi các trường `payment.provider` và `retry.attempt` được cấu trúc riêng.

### 6.2 Attributes phải có kiểu và tên nhất quán

Nếu một dịch vụ ghi `retry.attempt` là số nguyên nhưng dịch vụ khác ghi cùng key dưới dạng chuỗi, truy vấn có thể phải xử lý nhiều kiểu dữ liệu. Hãy thống nhất key, kiểu và ý nghĩa giữa các thành phần.

Ưu tiên semantic conventions đã có khi phù hợp. Với thuộc tính nghiệp vụ riêng, dùng namespace ổn định như `order.*`, `payment.*` hoặc `app.*`.

## 7. Resource và Instrumentation Scope không phải Attributes của log

Một LogRecord gắn với Resource và Instrumentation Scope, nhưng hai thành phần này có phạm vi khác với Attributes của bản ghi.

| Thành phần | Mô tả | Ví dụ |
| --- | --- | --- |
| Resource | Thực thể phát telemetry | `service.name=order-service`, `service.version=1.4.0` |
| Instrumentation Scope | Thư viện hoặc thành phần phát log | `com.example.orders`, version `1.0.0` |
| LogRecord Attributes | Chi tiết riêng của sự kiện | `order.channel=mobile` |

Resource thường được dùng chung bởi nhiều log record của cùng tiến trình hoặc cùng nguồn phát. Instrumentation Scope giúp xác định thành phần tạo telemetry. Attributes mô tả sự kiện cụ thể.

Không đưa `service.name` vào mọi log record nếu pipeline đã gắn Resource chính xác. Việc lặp lại làm dữ liệu phình to và có thể gây mâu thuẫn khi service đổi phiên bản hoặc instance.

## 8. TraceId, SpanId và TraceFlags

LogRecord có thể mang trace context để liên kết log với trace:

- **TraceId:** định danh trace.
- **SpanId:** định danh span hiện hành liên quan đến log.
- **TraceFlags:** các cờ của trace context, trong đó có sampled flag.

Khi log được phát trong lúc một span hợp lệ đang current, logging bridge hoặc Logs API integration có thể gắn trace context để backend mở trace tương ứng từ log.

Một log khởi động ứng dụng hoặc tác vụ độc lập có thể không có TraceId/SpanId. Đây là trường hợp bình thường, không phải mọi log đều bắt buộc thuộc một trace.

Trace context không nên được nhúng thủ công vào Body như một chuỗi nếu integration có thể gắn các trường chuẩn. Các trường riêng giúp backend liên kết dữ liệu mà không phải phân tích lại nội dung log.

## 9. Ví dụ LogRecord bằng OpenTelemetry Logs API trong Java

Ví dụ sau tạo log record có severity, body và attributes:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.logs.Logger;
import io.opentelemetry.api.logs.Severity;

public final class OrderAuditLog {
    private final Logger logger;

    public OrderAuditLog(OpenTelemetry openTelemetry) {
        this.logger = openTelemetry.getLogsBridge()
            .get("com.example.orders", "1.0.0");
    }

    public void accepted(String orderId, String channel) {
        logger.logRecordBuilder()
            .setSeverity(Severity.INFO)
            .setSeverityText("INFO")
            .setEventName("order.accepted")
            .setBody("Order accepted")
            .setAttribute(
                AttributeKey.stringKey("order.id"),
                orderId
            )
            .setAttribute(
                AttributeKey.stringKey("order.channel"),
                channel
            )
            .emit();
    }
}
```

Đoạn mã minh họa sử dụng OpenTelemetry Logs API. Cần có Logs SDK và pipeline exporter tương thích trong runtime; chỉ có API mà không có SDK/provider hoạt động thì log có thể không được xử lý hoặc xuất.

Các phiên bản OpenTelemetry Java có thể khác nhau về trạng thái hỗ trợ Logs API và method có sẵn. Hãy đồng bộ version bằng BOM và kiểm tra API của phiên bản đang dùng trước khi tích hợp vào ứng dụng.

Trong ví dụ, `order.id` chỉ được thêm để minh họa một trường nghiệp vụ; trước khi đưa ID có độ phân biệt cao vào production, hãy cân nhắc nhu cầu truy vấn, chính sách dữ liệu và chi phí lưu trữ. Không dùng ID duy nhất làm metric dimension.

## 10. Tích hợp SLF4J/Logback trong Spring Boot

Phần lớn ứng dụng Spring Boot sử dụng SLF4J với Logback hoặc logging framework tương ứng. Để đưa log vào OpenTelemetry, có thể dùng bridge/appender hoặc instrumentation phù hợp với framework và phiên bản đang triển khai.

Ví dụ mã ứng dụng:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private static final Logger log =
        LoggerFactory.getLogger(OrderService.class);

    public void accept(String orderId, String channel) {
        log.info(
            "Order accepted orderId={} channel={}",
            orderId,
            channel
        );
    }
}
```

Đoạn mã trên chỉ phát log qua SLF4J. Để log trở thành LogRecord trong OpenTelemetry pipeline, cần có appender/bridge tương thích và cấu hình export logs. Không nên giả định thêm OpenTelemetry Java agent là mọi log framework sẽ tự động được gửi đến OTLP trong mọi cấu hình.

Khi tích hợp, xác minh:

- Logging framework đang dùng và phiên bản.
- Bridge/appender được cấu hình đúng.
- Severity và Body được ánh xạ như mong đợi.
- Attributes được giữ dưới dạng trường có cấu trúc.
- TraceId/SpanId được gắn khi log phát trong Context có span.
- Không có hai appender gửi cùng một log đến cùng backend.

## 11. Exception và semantic conventions

Khi log một exception, nên giữ loại lỗi và stack trace ở các trường có cấu trúc theo semantic conventions phù hợp. Các thuộc tính thường gặp gồm:

- `exception.type`: loại exception.
- `exception.message`: thông điệp lỗi.
- `exception.stacktrace`: stack trace dạng văn bản.

Ví dụ:

```text
SeverityText = ERROR
SeverityNumber = 17
Body = "Payment authorization failed"
Attributes:
  exception.type = "com.example.PaymentTimeoutException"
  exception.message = "Payment provider timed out"
  payment.provider = "bank-a"
```

Không phải mọi lỗi đều cần ghi stack trace đầy đủ ở mọi lớp. Nếu cùng một exception được log nhiều lần qua các tầng, dữ liệu có thể bị lặp và làm tăng chi phí. Chọn một vị trí chịu trách nhiệm log lỗi có đầy đủ ngữ cảnh; các tầng khác có thể bổ sung trạng thái hoặc rethrow mà không phát lại toàn bộ stack trace.

Thông điệp exception có thể chứa dữ liệu đầu vào hoặc chi tiết nhạy cảm. Cần lọc trước khi export và tránh ghi thông tin xác thực.

## 12. Cardinality và dữ liệu nhạy cảm trong LogRecord

Log attributes thường linh hoạt hơn metric attributes, nhưng không có nghĩa là không giới hạn. Mỗi attribute làm tăng kích thước record và có thể ảnh hưởng chi phí index, truy vấn và lưu trữ.

Một số nguyên tắc:

- Chỉ thêm thuộc tính có giá trị điều tra.
- Không đưa token, password, cookie hoặc secret vào Body/Attributes.
- Cân nhắc loại bỏ hoặc băm dữ liệu định danh cá nhân theo chính sách.
- Không ghi toàn bộ request/response body theo mặc định.
- Giới hạn kích thước stack trace và payload.
- Dùng key ổn định và kiểu dữ liệu nhất quán.
- Tránh biến log thành bản sao của database record.

Log có thể chứa nhiều giá trị động vì mỗi bản ghi là một sự kiện riêng, nhưng lượng dữ liệu lớn vẫn làm tăng chi phí và rủi ro. Với truy vấn tổng hợp theo số lượng lớn, metrics thường phù hợp hơn; với chi tiết một request, traces và logs phù hợp hơn.

## 13. Một LogRecord đi qua pipeline như thế nào?

Luồng tổng quát:

```mermaid
flowchart LR
    A[SLF4J / Logback / OTel Logs API] --> B[Bridge or Logs SDK]
    B --> C[LogRecord]
    C --> D[LogRecordProcessor]
    D --> E[OTLP Log Exporter]
    E --> F[OpenTelemetry Collector]
    F --> G[Log backend]
```

SDK có thể gắn Resource, Instrumentation Scope và Context vào record. Processor xử lý bản ghi theo pipeline cấu hình; exporter chuyển dữ liệu sang OTLP hoặc đích khác. Collector có thể enrich, filter, transform hoặc định tuyến log đến backend.

Nếu không thấy log ở backend, hãy kiểm tra theo từng chặng: logging framework có phát record không, bridge có nhận không, Logs SDK có processor/exporter không, Collector có nhận OTLP logs không và backend có lưu/hiển thị không.

## 14. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Log có message nhưng không có trường để lọc | Dữ liệu bị ghép hết vào Body | Tách thuộc tính cần truy vấn thành Attributes |
| Severity trên backend không đúng | Mapping giữa framework và OTel không đúng | Kiểm tra SeverityText/SeverityNumber mapping |
| Log xuất hiện với thời gian lệch | Nhầm Timestamp và ObservedTimestamp hoặc clock skew | Kiểm tra thời gian nguồn và thời gian quan sát |
| Log không liên kết trace | Log phát ngoài span hoặc bridge không giữ Context | Kiểm tra Context propagation và logging integration |
| Mỗi log lặp service name/version | Resource không được gắn đúng hoặc bị copy vào Attributes | Kiểm tra Resource provider |
| Không có logs ở Collector | Thiếu Logs SDK, processor, exporter hoặc receiver | Kiểm tra từng chặng pipeline |
| Log bị gửi hai lần | Nhiều appender/bridge cùng export | Chọn một đường export rõ ràng |
| Log record quá lớn | Body chứa payload hoặc stack trace không giới hạn | Giới hạn kích thước và lọc dữ liệu |
| Event cùng loại khó nhóm | EventName hoặc tên sự kiện không ổn định | Chuẩn hóa EventName |

## 15. Checklist thiết kế LogRecord

- [ ] Timestamp phản ánh thời điểm sự kiện; ObservedTimestamp phản ánh thời điểm thu thập quan sát.
- [ ] SeverityText giữ nhãn nguồn phù hợp.
- [ ] SeverityNumber được ánh xạ đúng nhóm TRACE/DEBUG/INFO/WARN/ERROR/FATAL.
- [ ] Body chứa nội dung chính, dễ đọc và có giới hạn kích thước.
- [ ] EventName ổn định nếu bản ghi đại diện cho loại sự kiện đã định danh.
- [ ] Attributes chứa dữ liệu có cấu trúc cần truy vấn.
- [ ] Resource mô tả dịch vụ/instance phát log.
- [ ] Instrumentation Scope nhận diện thư viện hoặc thành phần phát log.
- [ ] TraceId/SpanId được gắn khi có Context hợp lệ.
- [ ] Exception attributes tuân thủ semantic conventions khi phù hợp.
- [ ] Không ghi credential, secret hoặc payload nhạy cảm.
- [ ] Logging bridge không tạo đường export trùng.
- [ ] Logs SDK, processor, exporter và Collector receiver hoạt động.
- [ ] Kiểm tra record thực tế ở Collector/backend sau triển khai.

LogRecord tách thời gian, mức độ, nội dung và thuộc tính thành các trường có ngữ nghĩa rõ ràng. Timestamp cho biết sự kiện xảy ra khi nào; ObservedTimestamp cho biết khi nào hệ thống nhận thấy nó; SeverityText/SeverityNumber chuẩn hóa mức độ; Body giữ nội dung chính; Attributes hỗ trợ truy vấn; Resource, Instrumentation Scope và trace context bổ sung nguồn phát và quan hệ với request. Khi giữ đúng ranh giới này, logs của ứng dụng Java/Spring Boot có thể liên kết với traces và được phân tích nhất quán trong OpenTelemetry pipeline.
