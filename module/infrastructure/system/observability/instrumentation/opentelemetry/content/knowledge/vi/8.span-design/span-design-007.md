# Trạng thái UNSET, OK, ERROR và cách diễn đạt kết quả

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích ý nghĩa của ba trạng thái span UNSET, OK và ERROR trong OpenTelemetry.
- Phân biệt trạng thái span với mã phản hồi HTTP, trạng thái nghiệp vụ và mức độ log.
- Xác định khi nào nên giữ trạng thái mặc định, khi nào cần đánh dấu lỗi và trường hợp nào nên xác nhận thành công rõ ràng.
- Sử dụng StatusCode, status description, error.type và exception event trong Java.
- Áp dụng semantic conventions khi ghi nhận lỗi HTTP và lỗi của thao tác nội bộ.
- Thiết kế span cha-con để phản ánh đúng kết quả của từng thao tác, kể cả khi có retry hoặc lỗi được xử lý.

## 1. Trạng thái span dùng để diễn đạt điều gì?

Một span biểu diễn một thao tác có thời điểm bắt đầu, thời điểm kết thúc và ngữ cảnh riêng. Ví dụ, một span có thể đại diện cho việc xử lý HTTP request, gọi dịch vụ thanh toán, truy vấn cơ sở dữ liệu hoặc xác thực đơn hàng.

Trạng thái span (Span Status) diễn đạt kết quả của thao tác được span mô tả. Nó giúp hệ thống phân tích nhận biết thao tác có kết thúc với lỗi hay đã được ứng dụng xác nhận thành công.

OpenTelemetry định nghĩa ba giá trị:

| Trạng thái | Ý nghĩa | Cách dùng |
|---|---|---|
| UNSET | Trạng thái mặc định; không có lỗi được ghi nhận | Giữ nguyên khi thao tác kết thúc mà không có lỗi cần ghi nhận |
| OK | Ứng dụng hoặc người vận hành xác nhận thao tác đã hoàn thành thành công | Dùng khi cần một kết luận thành công rõ ràng và có chủ đích |
| ERROR | Thao tác kết thúc với lỗi theo ngữ nghĩa của thao tác | Dùng khi thao tác thực sự thất bại |

Trạng thái không phải là trường mô tả mọi chi tiết của kết quả. Nó là tín hiệu tổng quát để truy vấn và phân tích. Những thông tin cụ thể như mã HTTP, loại lỗi, nguyên nhân, kết quả nghiệp vụ hoặc tên dependency cần được biểu diễn bằng attributes và events phù hợp.

Ví dụ, một span gọi dịch vụ tồn kho có thể có status ERROR, attribute error.type là kiểu lỗi timeout và exception event chứa thông tin ngoại lệ. Các dữ liệu này bổ sung cho nhau: status cho biết thao tác thất bại, error.type hỗ trợ phân nhóm, còn exception event ghi chi tiết sự kiện lỗi.

## 2. UNSET — trạng thái mặc định

Khi một span được tạo, trạng thái ban đầu là UNSET. Nếu thao tác hoàn thành mà không có lỗi cần ghi nhận, thông thường hãy giữ nguyên trạng thái này.

UNSET không có nghĩa là span chưa chạy, chưa kết thúc hoặc telemetry bị thiếu. Một span có thể đã được thực hiện đầy đủ, có thời lượng, attributes, events và quan hệ cha-con, nhưng status vẫn là UNSET vì không có lỗi xảy ra và không cần gán kết luận tường minh.

Ví dụ:

~~~text
Span: order.validate
Start: 10:00:00.000
End:   10:00:00.012
Status: UNSET
Attributes:
  order.validation.result = accepted
~~~

Thao tác xác thực đơn hàng hoàn thành bình thường. Ứng dụng không cần gọi setStatus(OK) chỉ để cho biết thao tác không có lỗi. Trạng thái UNSET đã phù hợp với trường hợp này.

### 2.1. Khi nào nên giữ UNSET?

- Thao tác hoàn thành theo đúng hành vi được thiết kế.
- HTTP request được xử lý bình thường theo semantic conventions.
- Một kết quả nghiệp vụ được xem là phản hồi hợp lệ, dù kết quả đó không phải điều người dùng mong muốn.
- Lỗi tạm thời đã được xử lý hoặc retry thành công và span đang mô tả toàn bộ thao tác đã hoàn tất.
- Không có bằng chứng cho thấy thao tác được instrument đã thất bại.

Ví dụ, khách hàng gửi yêu cầu kiểm tra đơn hàng không tồn tại. API trả về 404 theo hợp đồng của ứng dụng. Nếu việc kiểm tra tồn tại là mục đích hợp lệ của request, thao tác phía server có thể hoàn thành bình thường và span server giữ UNSET.

### 2.2. Không suy luận lỗi chỉ từ nội dung log

Một log mức ERROR không tự động có nghĩa span hiện tại phải mang status ERROR. Log có thể ghi một điều kiện bất thường đã được xử lý, một lần retry thất bại nhưng lần sau thành công hoặc một sự kiện nghiệp vụ không làm thao tác tổng thể thất bại.

Hãy xác định span đang mô tả thao tác nào và thao tác đó có thực sự thất bại hay không. Severity của log và Span Status là hai khái niệm khác nhau.

## 3. ERROR — thao tác kết thúc với lỗi

Dùng ERROR khi thao tác mà span mô tả kết thúc với lỗi theo ngữ nghĩa của thao tác. Lỗi có thể được thể hiện bằng exception, mã lỗi hoặc một kết quả lỗi khác.

Ví dụ:

- Lời gọi HTTP không thể kết nối đến dịch vụ đích.
- Truy vấn cơ sở dữ liệu thất bại vì timeout.
- Một thao tác nội bộ ném exception và không hoàn thành công việc được yêu cầu.
- Dịch vụ từ xa trả về lỗi máy chủ theo semantic conventions của giao thức.
- Một thao tác xử lý message kết thúc thất bại và message không được xử lý thành công.

Khi ghi nhận lỗi, nên kết hợp status với thông tin phân loại phù hợp:

| Trường | Vai trò | Ví dụ |
|---|---|---|
| Span Status | Kết luận tổng quát về kết quả thao tác | ERROR |
| error.type | Phân loại lỗi với giá trị có thể truy vấn | java.net.SocketTimeoutException |
| Status description | Bổ sung diễn giải ngắn, an toàn và có ích | inventory service unavailable |
| Exception event | Ghi chi tiết exception, nếu phù hợp | Kiểu exception, thông điệp và stack trace |

Không phải lỗi nào cũng cần toàn bộ các trường trên. Hãy tuân theo semantic conventions của loại thao tác và chỉ ghi dữ liệu cần thiết.

### 3.1. ERROR không đồng nghĩa với mọi kết quả không mong muốn

Một thao tác có thể trả về kết quả không thuận lợi nhưng vẫn hoàn thành đúng chức năng.

Ví dụ, dịch vụ thanh toán trả về kết quả declined vì phương thức thanh toán không được chấp nhận. Nếu đây là kết quả nghiệp vụ hợp lệ mà dịch vụ xử lý đúng theo hợp đồng, span của thao tác xử lý yêu cầu có thể giữ UNSET. Ứng dụng có thể ghi một attribute có tập giá trị giới hạn, chẳng hạn payment.result = declined, để phân tích kết quả nghiệp vụ.

Ngược lại, nếu lời gọi đến payment service bị timeout và không nhận được kết quả, thao tác gọi dependency đã thất bại. Span của lời gọi đó nên được đánh dấu ERROR và ghi error.type phù hợp.

Phân biệt hai trường hợp giúp dashboard không coi mọi từ chối nghiệp vụ là sự cố kỹ thuật.

### 3.2. Lỗi đã được xử lý và retry

Giả sử ứng dụng gọi inventory service. Lần đầu timeout, nhưng ứng dụng retry và lần tiếp theo thành công.

Nếu span cha mô tả toàn bộ thao tác reserve inventory và thao tác cuối cùng đã hoàn thành thành công, không nên đánh dấu span cha ERROR chỉ vì một lần thử trung gian thất bại. Nếu có span con riêng mô tả lần gọi thất bại, span con đó có thể phản ánh lỗi của chính lần thử đó.

Với HTTP client instrumentation tuân theo semantic conventions, mỗi lần gửi request trên mạng thường được biểu diễn bằng một span riêng. Vì vậy, một attempt nhận 500 có thể mang ERROR, còn attempt retry nhận 200 giữ UNSET. Span nghiệp vụ bao quanh toàn bộ quy trình, nếu được tạo riêng, cần phản ánh kết quả cuối cùng của quy trình đó.

~~~text
Span: order.reserve-inventory       Status: UNSET
  |
  +-- Span: inventory.attempt-1     Status: ERROR
  |
  +-- Span: inventory.attempt-2     Status: UNSET
~~~

Sơ đồ minh họa sự khác biệt giữa kết quả của một lần thử và kết quả của thao tác tổng thể. Cần đặt ranh giới span đúng với phạm vi công việc mà mỗi span mô tả.

Nếu exception được bắt và xử lý để thao tác hoàn tất bình thường, không ghi lỗi lên span tổng thể chỉ vì exception từng xuất hiện. Tuy nhiên, nếu lần thử riêng là một thao tác được đo đạc độc lập và thực sự thất bại, có thể ghi nhận kết quả của lần thử đó theo semantic conventions tương ứng.

## 4. OK — xác nhận thành công tường minh

OK biểu thị rằng ứng dụng hoặc người vận hành đã xác nhận thao tác hoàn thành thành công. Đây là một kết luận tường minh, không phải trạng thái cần gán cho mọi span thành công.

Theo OpenTelemetry Specification, instrumentation library thông thường không nên tự động đặt OK, trừ khi có cấu hình hoặc quy ước rõ ràng. Ứng dụng và người vận hành có thể đặt OK khi muốn xác nhận dứt khoát rằng thao tác đã thành công.

Một trường hợp có thể cân nhắc OK là khi ứng dụng chủ động đánh giá kết quả tổng thể của một quy trình và muốn kết luận đó được thể hiện rõ trong telemetry. Nếu không có nhu cầu như vậy, UNSET vẫn là lựa chọn thông thường cho thao tác không có lỗi.

### 4.1. OK có tính chất kết luận cuối cùng

Các trạng thái có thứ tự ưu tiên:

~~~text
OK > ERROR > UNSET
~~~

Điều này có ý nghĩa quan trọng:

- Đặt ERROR có thể thay thế trạng thái UNSET.
- Đặt OK có thể thay thế trạng thái ERROR hoặc UNSET.
- Sau khi status được đặt thành OK, các lần đặt ERROR hoặc UNSET về sau nên bị bỏ qua theo quy tắc của specification.

Vì vậy, không đặt OK ngay đầu thao tác hoặc trước khi hoàn tất các bước có thể thất bại. Nếu ứng dụng đánh dấu OK quá sớm rồi gặp lỗi ở bước tiếp theo, status ERROR có thể không còn thay thế được kết luận OK.

### 4.2. Description không có ý nghĩa với OK

Status description chỉ được dùng với ERROR. Với OK hoặc UNSET, description bị bỏ qua theo specification.

Không dùng description của OK để ghi thông điệp kiểu "đã xử lý thành công". Nếu cần thông tin bổ sung, hãy dùng attributes hoặc events có ngữ nghĩa rõ ràng.

## 5. Quy tắc quyết định trạng thái

Trước khi đặt status, hãy trả lời ba câu hỏi:

1. Span đang mô tả thao tác nào và phạm vi của thao tác kết thúc ở đâu?
2. Theo hợp đồng của thao tác và semantic conventions, kết quả có phải là lỗi không?
3. Có cần xác nhận thành công tường minh hay UNSET đã diễn đạt đúng kết quả?

Bảng quyết định:

| Tình huống | Trạng thái thường dùng | Giải thích |
|---|---|---|
| Thao tác hoàn thành bình thường | UNSET | Không có lỗi cần ghi nhận |
| Thao tác kết thúc với exception không được xử lý | ERROR | Thao tác thất bại |
| Dependency timeout và thao tác không hoàn thành | ERROR | Lời gọi phụ thuộc thất bại |
| Lỗi tạm thời được retry và thao tác tổng thể thành công | UNSET ở span tổng thể | Kết quả cuối cùng của thao tác là thành công |
| Kết quả nghiệp vụ bị từ chối nhưng được xử lý đúng hợp đồng | UNSET | Kết quả không thuận lợi không nhất thiết là lỗi kỹ thuật |
| Ứng dụng chủ động xác nhận thao tác thành công | OK, nếu có chủ đích | Kết luận thành công tường minh |
| Có log ERROR nhưng thao tác vẫn hoàn thành | Không tự động đổi status | Phân biệt log severity và kết quả span |
| HTTP server trả 4xx theo quy ước thông thường | UNSET | 4xx phía server không mặc định là lỗi server |
| HTTP client nhận 5xx | ERROR | Phản hồi biểu thị lỗi phía dịch vụ |

Đây là hướng dẫn khái quát. Với HTTP, database, messaging và RPC, cần áp dụng semantic conventions đúng phiên bản và loại span.

## 6. HTTP status và Span Status

HTTP response status code và Span Status là hai trường khác nhau. HTTP status code ghi mã giao thức được gửi hoặc nhận; Span Status diễn đạt kết quả của thao tác theo ngữ nghĩa và góc nhìn của span.

Không nên chuyển trực tiếp mọi mã HTTP từ 400 trở lên thành ERROR cho tất cả span. Semantic conventions phân biệt HTTP server span và HTTP client span.

### 6.1. Quy tắc HTTP phổ biến

| HTTP response | HTTP SERVER span | HTTP CLIENT span |
|---|---|---|
| 1xx, 2xx, 3xx | UNSET, trừ khi có lỗi khác | UNSET, trừ khi có lỗi khác |
| 4xx | UNSET theo quy ước chung | SHOULD ERROR theo quy ước chung |
| 5xx | SHOULD ERROR | SHOULD ERROR |
| Không gửi/nhận được request hoặc response do lỗi mạng | ERROR | ERROR |
| Client chủ động hủy request và instrumentation nhận biết được | Theo ngữ cảnh; không mặc định là lỗi | UNSET, không đặt error.type |

Quy ước 4xx cần được hiểu theo ngữ cảnh. Ví dụ, 404 có thể là kết quả dự kiến khi ứng dụng kiểm tra một tài nguyên có tồn tại hay không. Nếu instrumentation biết được ngữ cảnh đó, nó có thể diễn đạt trạng thái chính xác hơn. Một client 4xx theo quy ước chung được xem là lỗi của thao tác client, nhưng không nên bỏ qua ngữ nghĩa cụ thể của request.

Với HTTP server span, một yêu cầu không hợp lệ do client gửi thường không có nghĩa server gặp lỗi nội bộ. Vì vậy, 4xx không tự động làm server span thành ERROR.

Nếu nhận được HTTP 200 nhưng kết nối bị ngắt khi đang đọc response body, thao tác vẫn có thể thất bại. Khi instrumentation phát hiện lỗi truyền nhận, span nên được đánh dấu ERROR và có error.type phù hợp.

Nếu HTTP client nhận biết request bị hủy có chủ đích bởi caller, chẳng hạn context cancellation hoặc abort signal, việc hủy đó không nên được phân loại thành lỗi. Trong trường hợp này, status nên giữ UNSET và không đặt error.type.

### 6.2. Không lặp lại thông tin đã có

Nếu nguyên nhân có thể suy ra từ http.response.status_code, không cần đưa lại mã HTTP vào status description. Ví dụ, span đã có status code 503 và error.type tương ứng, description nên được để trống nếu không có thông tin bổ sung có ích.

Hãy dùng:

- http.response.status_code để lưu mã HTTP.
- error.type để phân loại lỗi theo quy ước.
- Status description cho thông tin bổ sung không nhạy cảm, khi thực sự cần.

## 7. Status description và cách diễn đạt lỗi

Status description là phần diễn giải bổ sung cho status ERROR. Nó không phải nơi ghi toàn bộ stack trace hoặc một bản sao của mọi thuộc tính lỗi.

Một description tốt:

- Ngắn và dễ hiểu.
- Có ý nghĩa ổn định, dễ phân tích.
- Bổ sung thông tin không thể suy ra từ status code hoặc error.type.
- Không chứa token, dữ liệu cá nhân, câu truy vấn nhạy cảm hoặc payload.
- Không dùng nội dung thay đổi theo từng request nếu không cần thiết.

Ví dụ:

| Description | Đánh giá |
|---|---|
| inventory service unavailable | Có thể dùng nếu bổ sung ngữ cảnh cần thiết |
| HTTP 503 | Thường dư thừa nếu http.response.status_code đã là 503 |
| TimeoutException | Thường nên dùng error.type để phân loại |
| Payment request failed for user 928371 | Không nên, chứa định danh cá nhân và không có ích cho phân nhóm |
| Connection timed out while contacting inventory | Có thể hữu ích nếu không tiết lộ dữ liệu nhạy cảm |

Khi lỗi xuất phát từ exception, semantic conventions khuyến nghị description có thể dùng thông điệp exception. Tuy nhiên, cần kiểm tra nội dung exception vì message có thể chứa dữ liệu đầu vào, thông tin xác thực hoặc dữ liệu nghiệp vụ nhạy cảm. Hãy lọc hoặc dùng thông điệp an toàn trước khi đưa vào telemetry.

## 8. error.type và exception event

Status ERROR cho biết thao tác thất bại. Attribute error.type giúp phân loại loại lỗi với giá trị có thể truy vấn.

Ví dụ:

~~~text
error.type = java.net.SocketTimeoutException
~~~

Giá trị error.type nên dự đoán được và có cardinality thấp. Tránh dùng nguyên văn exception message, URL đầy đủ, ID request hoặc nội dung thay đổi theo từng lần gọi làm error.type.

Exception event bổ sung thông tin chi tiết về exception xảy ra trong span. Trong Java, Span API có phương thức recordException để ghi nhận exception event. Việc ghi event không tự động thay thế việc đặt Span Status; khi thao tác thất bại, cần áp dụng cả quy tắc status phù hợp.

Các thông tin exception thường có:

- exception.type: kiểu exception.
- exception.message: thông điệp exception.
- exception.stacktrace: stack trace nếu được ghi nhận.

Không phải exception nào cũng cần ghi vào telemetry. Hãy xem xét exception có thực sự đại diện cho lỗi của thao tác, có được xử lý hay retry thành công không, và dữ liệu exception có chứa thông tin nhạy cảm không.

## 9. Thực hành trong Java/Spring Boot

Trong OpenTelemetry Java, có thể dùng StatusCode.UNSET, StatusCode.OK và StatusCode.ERROR để đặt trạng thái span. Thông thường, chỉ cần gọi setStatus khi thao tác kết thúc với lỗi hoặc khi ứng dụng có chủ đích xác nhận thành công bằng OK.

### 9.1. Ghi nhận thao tác thất bại

Ví dụ sau minh họa một thao tác gọi dịch vụ tồn kho. Khi lời gọi thất bại với exception, span ghi exception event, error.type và status ERROR:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public class InventoryService {
    private final Tracer tracer;
    private final InventoryClient inventoryClient;

    public InventoryService(Tracer tracer, InventoryClient inventoryClient) {
        this.tracer = tracer;
        this.inventoryClient = inventoryClient;
    }

    public Reservation reserve(String sku) {
        Span span = tracer.spanBuilder("inventory.reserve").startSpan();

        try (Scope scope = span.makeCurrent()) {
            return inventoryClient.reserve(sku);
        } catch (InventoryUnavailableException exception) {
            span.recordException(exception);
            span.setAttribute("error.type", exception.getClass().getName());
            span.setStatus(StatusCode.ERROR, "inventory service unavailable");
            throw exception;
        } finally {
            span.end();
        }
    }
}
~~~

InventoryClient, Reservation và InventoryUnavailableException là các kiểu minh họa thuộc ứng dụng. Ví dụ giả định exception không chứa dữ liệu nhạy cảm; nếu message hoặc stack trace có dữ liệu không được phép thu thập, cần lọc trước khi ghi exception event.

Scope đặt span vào context hiện hành để instrumentation của các thao tác lồng bên trong có thể tiếp tục trace. Khối finally bảo đảm span được kết thúc dù thao tác thành công hay thất bại. Status ERROR chỉ được đặt trong nhánh lỗi.

### 9.2. Thao tác hoàn thành bình thường

Với thao tác không có lỗi, không cần đặt status:

~~~java
public Order validate(Order order) {
    Span span = tracer.spanBuilder("order.validate").startSpan();

    try (Scope scope = span.makeCurrent()) {
        return validationService.validate(order);
    } finally {
        span.end();
    }
}
~~~

Khi validationService hoàn thành bình thường, span kết thúc với status UNSET. Không cần thêm setStatus(StatusCode.OK) chỉ để đánh dấu thành công thông thường.

### 9.3. Xác nhận OK có chủ đích

Nếu ứng dụng có lý do cần xác nhận kết quả thành công một cách tường minh, có thể đặt OK sau khi toàn bộ công việc đã hoàn tất:

~~~java
Span span = tracer.spanBuilder("report.publish").startSpan();
try (Scope scope = span.makeCurrent()) {
    reportPublisher.publish(report);
    span.setStatus(StatusCode.OK);
} catch (PublishException exception) {
    span.recordException(exception);
    span.setAttribute("error.type", exception.getClass().getName());
    span.setStatus(StatusCode.ERROR, "report publication failed");
    throw exception;
} finally {
    span.end();
}
~~~

Đoạn mã trên minh họa nguyên tắc đặt OK sau khi thao tác đã thành công. Trong thực tế, hãy chỉ dùng OK nếu có nhu cầu xác nhận tường minh; nếu không, để UNSET là đủ. Nếu đặt OK trước một bước còn có thể thất bại, quy tắc ưu tiên trạng thái có thể khiến lỗi xảy ra sau đó không được phản ánh bằng ERROR.

### 9.4. Ghi nhận kết quả nghiệp vụ

Một thao tác nghiệp vụ có thể trả về nhiều kết quả hợp lệ. Ví dụ, một lệnh kiểm tra thanh toán trả về approved hoặc declined. Có thể biểu diễn kết quả bằng attribute có tập giá trị giới hạn:

~~~java
span.setAttribute("payment.result", "declined");
~~~

Nếu dịch vụ đã xử lý yêu cầu và trả kết quả declined đúng hợp đồng, span có thể giữ UNSET. Nếu thao tác gọi dịch vụ thanh toán thất bại do timeout hoặc lỗi kết nối, span của lời gọi đó nên được đánh dấu ERROR.

Không đưa số thẻ, mã khách hàng, token hoặc thông tin xác thực vào attribute. Hãy chọn tên và giá trị thuộc tính ổn định, có cardinality phù hợp.

## 10. Trạng thái span cha và span con

Mỗi span có status riêng. Status của span con không tự động ghi đè status của span cha và ngược lại.

Ví dụ, một yêu cầu tạo đơn hàng có thể gọi dịch vụ tồn kho, sau đó gọi dịch vụ thanh toán. Dịch vụ tồn kho thành công, nhưng thanh toán thất bại:

~~~text
Span: POST /orders                  ERROR
  |
  +-- Span: order.validate          UNSET
  |
  +-- Span: inventory.reserve       UNSET
  |
  +-- Span: payment.authorize       ERROR
~~~

Trong ví dụ này, span thanh toán phản ánh lỗi của dependency; span gốc cũng có thể mang ERROR vì toàn bộ thao tác tạo đơn hàng đã thất bại. Các span xác thực và tồn kho vẫn UNSET vì chúng hoàn thành bình thường.

Một trường hợp khác: dịch vụ thanh toán trả kết quả declined như một kết quả nghiệp vụ được xử lý hợp lệ. Khi đó, span payment.authorize có thể giữ UNSET và span POST /orders cũng giữ UNSET nếu API hoàn thành đúng hợp đồng. Attribute payment.result mô tả kết quả cụ thể.

Việc gán status cần dựa trên phạm vi thao tác của từng span. Đừng đánh dấu mọi span trong trace là ERROR chỉ vì span gốc thất bại.

## 11. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Đặt OK cho mọi span thành công | Làm mất ý nghĩa của trạng thái mặc định và có thể che lỗi đặt sau đó | Giữ UNSET nếu không có nhu cầu xác nhận tường minh |
| Đánh dấu ERROR cho mọi HTTP 4xx | Phân loại sai lỗi phía server và kết quả nghiệp vụ | Áp dụng quy tắc theo SERVER/CLIENT và ngữ cảnh |
| Chỉ ghi log exception nhưng không đặt status | Công cụ phân tích khó nhận biết span thất bại | Đặt ERROR khi thao tác thực sự thất bại |
| Đánh dấu span cha ERROR khi retry đã thành công | Tăng sai tỷ lệ lỗi của thao tác tổng thể | Phân biệt span lần thử và span thao tác tổng thể |
| Đặt OK trước khi thao tác hoàn tất | ERROR về sau có thể không thay thế được OK | Chỉ đặt OK sau khi đã xác nhận kết quả cuối cùng |
| Ghi exception message chứa dữ liệu nhạy cảm | Rò rỉ dữ liệu qua backend telemetry | Lọc message và kiểm soát exception event |
| Đưa message động vào error.type | Cardinality tăng và truy vấn khó tổng hợp | Dùng kiểu lỗi hoặc mã lỗi ổn định |
| Dùng status description để lặp mã HTTP | Dữ liệu trùng lặp, ít giá trị phân tích | Giữ mã ở http.response.status_code |
| Coi log severity là Span Status | Kết quả thao tác bị phân loại sai | Đánh giá status theo phạm vi span |

## 12. Kiểm tra chất lượng trạng thái span

Sau khi instrument, hãy tạo các tình huống đại diện và kiểm tra trace ở backend:

1. **Thành công thông thường:** thao tác hoàn tất, span có status UNSET.
2. **Thất bại kỹ thuật:** thao tác timeout hoặc exception không được xử lý, span có status ERROR và error.type phù hợp.
3. **Kết quả nghiệp vụ không thuận lợi:** thao tác xử lý declined hoặc not found đúng hợp đồng, status phản ánh đúng semantics và attribute ghi kết quả.
4. **Retry thành công:** span tổng thể không bị đánh dấu ERROR chỉ vì một lần thử trung gian thất bại; span con được thiết kế theo từng lần thử nếu cần quan sát.
5. **HTTP server/client:** status tuân theo semantic conventions của từng SpanKind và loại response.
6. **Status description:** chỉ xuất hiện khi status là ERROR và nội dung an toàn, có giá trị bổ sung.
7. **Exception event:** chỉ ghi khi cần, không làm lộ token, thông tin cá nhân hoặc payload nhạy cảm.
8. **Span cha-con:** mỗi span phản ánh kết quả của chính thao tác nó mô tả.

Khi xem dashboard, hãy đối chiếu status với attributes, events, HTTP response code và log có cùng trace ID. Nếu tỷ lệ ERROR tăng nhưng log không có lỗi tương ứng, có thể instrumentation đang phân loại quá rộng hoặc thiếu ngữ cảnh. Nếu log có nhiều exception nhưng span vẫn UNSET, hãy xác định exception có thực sự làm thao tác thất bại hay đã được xử lý.

## 13. Nguyên tắc diễn đạt kết quả

Một span tốt cần truyền đạt rõ thao tác, kết quả và ngữ cảnh mà không lặp lại thông tin hoặc làm lộ dữ liệu.

- Giữ UNSET cho thao tác hoàn thành mà không có lỗi cần ghi nhận.
- Dùng ERROR khi thao tác thất bại theo hợp đồng và semantic conventions.
- Chỉ dùng OK khi ứng dụng có chủ đích xác nhận thành công tường minh.
- Dùng error.type cho phân loại lỗi ổn định và có cardinality thấp.
- Dùng status description để bổ sung thông tin an toàn, không lặp lại mã lỗi.
- Dùng exception event khi cần chi tiết exception và chính sách dữ liệu cho phép.
- Đặt attributes nghiệp vụ cho kết quả hợp lệ như approved, declined hoặc not_found.
- Giữ status của từng span phù hợp với phạm vi thao tác mà span mô tả.

Với ứng dụng Java/Spring Boot, các nguyên tắc này cần được áp dụng đồng nhất giữa instrumentation tự động và span nghiệp vụ do nhóm phát triển tạo ra. Khi dùng HTTP, database hoặc messaging instrumentation, hãy tuân theo semantic conventions đúng phiên bản để tránh tự đặt quy tắc mâu thuẫn.

## Tài liệu tham khảo

- [OpenTelemetry Tracing API — Span Status](https://opentelemetry.io/docs/specs/otel/trace/api/#set-status)
- [OpenTelemetry Semantic Conventions — Recording errors](https://opentelemetry.io/docs/specs/semconv/general/recording-errors/)
- [OpenTelemetry Semantic Conventions — HTTP spans](https://opentelemetry.io/docs/specs/semconv/http/http-spans/)
- [OpenTelemetry Traces concepts](https://opentelemetry.io/docs/concepts/signals/traces/)

## Kết luận

UNSET là trạng thái mặc định và phù hợp với thao tác hoàn thành mà không có lỗi cần ghi nhận. ERROR biểu thị thao tác thất bại theo ngữ nghĩa của nó; OK là xác nhận thành công tường minh và có tính chất kết luận cuối cùng. Việc chọn status phải xét phạm vi span, loại thao tác, semantic conventions và ngữ cảnh nghiệp vụ. Kết hợp status với error.type, status description, exception events và attributes giúp trace diễn đạt kết quả rõ ràng, hỗ trợ điều tra lỗi xuyên dịch vụ trong ứng dụng Java/Spring Boot.
