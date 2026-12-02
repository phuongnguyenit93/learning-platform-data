# Phân biệt phản hồi có cấu trúc với yêu cầu gọi công cụ

Trong module **SPRING_AI_CORE**, `ChatClient` và `ChatModel` cho phép ứng dụng Spring Boot yêu cầu mô hình tạo câu trả lời theo nhiều cách. Hai khả năng dễ bị nhầm lẫn là **structured output** và **tool calling**. Cả hai đều có thể dùng dữ liệu dạng JSON, nhưng mục đích và luồng thực thi khác nhau: structured output định hình dữ liệu mà mô hình trả về cho ứng dụng; tool calling cho phép mô hình đề xuất gọi một công cụ mà backend đã đăng ký để thực hiện một thao tác hoặc truy vấn.

Nếu ứng dụng chỉ cần một đối tượng Java như kết quả phân loại, bản tóm tắt hoặc thông tin sản phẩm đã trích xuất, structured output thường phù hợp. Nếu ứng dụng cần tra cứu đơn hàng, lấy dữ liệu từ hệ thống nội bộ hoặc thực hiện một thao tác qua service được cấp quyền, tool calling phù hợp hơn. Trong cả hai trường hợp, kết quả của mô hình vẫn cần được kiểm tra trước khi dùng trong nghiệp vụ.

Sau bài học, người học có thể:

- Giải thích sự khác nhau giữa structured output và tool calling.
- Chuyển phản hồi mô hình thành DTO bằng `.entity(...)` trên response spec của `ChatClient`.
- Đăng ký công cụ bằng `@Tool` và cung cấp công cụ cho `ChatClient`.
- Mô tả vòng đời tool call từ yêu cầu của mô hình đến kết quả trả về.
- Chọn đúng cơ chế theo mục tiêu dữ liệu hoặc hành động.
- Kiểm tra schema, tham số, quyền truy cập và tác động phụ trước khi dùng kết quả.
- Kiểm thử, quan sát và xử lý lỗi cho cả hai cơ chế.

## 1. Hai khả năng giải quyết hai bài toán khác nhau

Structured output trả lời câu hỏi: **“Tôi muốn kết quả có hình dạng dữ liệu nào?”** Ứng dụng mô tả kiểu đầu ra mong muốn, ví dụ `ProductSummary`, `TicketClassification` hoặc `InvoiceFields`. Mô hình tạo nội dung theo định dạng đó; Spring AI hoặc provider chuyển nội dung thành kiểu Java.

Tool calling trả lời câu hỏi: **“Mô hình có thể yêu cầu backend thực hiện thao tác nào?”** Ứng dụng đăng ký một tập công cụ có tên, mô tả và tham số. Mô hình có thể phát ra yêu cầu gọi một công cụ; Spring AI chuyển yêu cầu đó đến callback đã đăng ký, backend thực thi code tương ứng, rồi gửi kết quả trở lại cuộc hội thoại để mô hình tiếp tục trả lời.

| Tiêu chí | Structured output | Tool calling |
|---|---|---|
| Mục tiêu | Tạo dữ liệu theo schema/kiểu mong muốn. | Yêu cầu gọi một thao tác hoặc truy vấn được ứng dụng cung cấp. |
| Đầu ra trung gian | Nội dung có cấu trúc, thường là JSON hoặc dữ liệu có thể ánh xạ thành DTO. | Tool call gồm tên công cụ và arguments. |
| Ai thực hiện nghiệp vụ? | Backend đọc và xử lý DTO sau khi xác thực. | Backend thực thi callback/tool sau khi kiểm tra quyền và tham số. |
| Có tác động phụ không? | Bản thân việc tạo DTO không tự thay đổi hệ thống. | Có thể đọc dữ liệu hoặc tạo tác động phụ tùy công cụ được đăng ký. |
| Cách đọc qua ChatClient | Ví dụ `.call().entity(MyDto.class)`. | Ví dụ `.tools(new MyTools(...)).call()`. |
| Cần kiểm tra gì? | Schema, trường bắt buộc, miền giá trị và quy tắc nghiệp vụ. | Tên tool, arguments, quyền, giới hạn, idempotency và kết quả thực thi. |

Một JSON object không tự động là tool call. Ngược lại, arguments của tool call thường có cấu trúc JSON nhưng mục đích là truyền tham số cho callback, không phải trả DTO nghiệp vụ cuối cùng.

## 2. Structured output: yêu cầu kết quả theo kiểu dữ liệu

Giả sử trợ lý cần tóm tắt một sản phẩm theo ba trường. Có thể định nghĩa record:

```java
public record ProductSummary(
    String name,
    String category,
    String summary
) {}
```

Sau đó yêu cầu `ChatClient` ánh xạ câu trả lời thành kiểu dữ liệu:

```java
import org.springframework.ai.chat.client.ChatClient;

ProductSummary result = chatClient.prompt()
    .user(user -> user.text("""
        Tóm tắt sản phẩm sau đây.
        Trả về tên, danh mục và mô tả ngắn theo cấu trúc ProductSummary.

        Nội dung sản phẩm:
        {productText}
        """)
        .param("productText", productText))
    .call()
    .entity(ProductSummary.class);
```

`entity(ProductSummary.class)` yêu cầu Spring AI chuyển nội dung kết quả sang kiểu Java. Tùy phiên bản và provider, việc này có thể dựa trên output converter hướng dẫn mô hình tạo JSON rồi parse, hoặc tận dụng chế độ structured output/JSON schema native của provider nếu được cấu hình và hỗ trợ.

Structured output hữu ích cho các tác vụ như:

- Trích xuất tên, ngày tháng, mã tham chiếu từ tài liệu.
- Phân loại yêu cầu thành một trong các nhãn đã định nghĩa.
- Tạo bản tóm tắt gồm tiêu đề, ý chính và nguồn tham chiếu.
- Chuẩn hóa kết quả phân tích thành DTO để backend xử lý.
- Trả dữ liệu cho giao diện hoặc hệ thống khác qua một hợp đồng ổn định.

### 2.1. Output converter và schema native

Output converter có thể bổ sung chỉ dẫn định dạng vào prompt, sau đó chuyển nội dung trả về thành kiểu Java. Cách này linh hoạt và có thể dùng với nhiều model, nhưng mô hình vẫn có thể trả JSON sai cú pháp, thiếu trường hoặc giá trị không hợp lệ.

Một số provider hỗ trợ chế độ structured output native, ví dụ constrained JSON hoặc JSON Schema. Khi dùng chế độ này, provider có thể ràng buộc cấu trúc mạnh hơn trong quá trình sinh. Tuy nhiên, mức hỗ trợ các từ khóa schema, enum, trường optional và cấu trúc lồng nhau phụ thuộc API/model. Không suy ra rằng mọi annotation Java đều được chuyển thành ràng buộc native giống nhau.

Với các phiên bản Spring AI có `BeanOutputConverter`, ứng dụng cũng có thể tạo hướng dẫn định dạng và tự chuyển đổi:

```java
import org.springframework.ai.converter.BeanOutputConverter;

BeanOutputConverter<ProductSummary> converter =
    new BeanOutputConverter<>(ProductSummary.class);

String formatInstructions = converter.getFormat();
String raw = chatClient.prompt()
    .user(user -> user.text("""
        Tóm tắt sản phẩm sau đây.
        {format}
        Nội dung: {productText}
        """)
        .param("format", formatInstructions)
        .param("productText", productText))
    .call()
    .content();

ProductSummary result = converter.convert(raw);
```

Đây là ví dụ dùng converter trực tiếp. API converter và cách tích hợp structured output có thể thay đổi theo phiên bản Spring AI; nếu dùng `.entity(...)`, Spring AI có thể quản lý bước chuyển đổi thay cho ứng dụng. Dù dùng cách nào, parse thành công không đồng nghĩa dữ liệu đã đúng về mặt nghiệp vụ.

## 3. Tool calling: mô hình yêu cầu backend gọi công cụ

Tool là một chức năng mà ứng dụng chủ động cung cấp cho mô hình. Một tool thường có:

- **Tên:** định danh ổn định, ví dụ `lookupOrder`.
- **Mô tả:** nói rõ công cụ làm gì và khi nào nên dùng.
- **Tham số:** schema của arguments mà mô hình cần cung cấp.
- **Callback thực thi:** code backend thực hiện thao tác thực tế.

Ví dụ, ứng dụng có service tra cứu đơn hàng. Ta tạo một lớp công cụ chỉ cung cấp thao tác đọc trạng thái:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public class OrderLookupTools {

    private final OrderQueryService orderQueryService;

    public OrderLookupTools(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @Tool(description = "Tra cứu trạng thái hiện tại của một đơn hàng")
    public OrderStatus lookupOrder(
            @ToolParam(description = "Mã đơn hàng cần tra cứu") String orderId) {
        return orderQueryService.findStatus(orderId);
    }
}
```

`OrderQueryService` và `OrderStatus` là kiểu của ứng dụng. Annotation `@Tool` đánh dấu phương thức có thể được gọi; `@ToolParam` mô tả tham số để mô hình biết cần cung cấp gì. Chỉ đưa vào danh sách những công cụ mà tác vụ thực sự cần.

Đăng ký tool với `ChatClient`:

```java
String answer = chatClient.prompt()
    .user("Đơn hàng ORD-2048 hiện đang ở trạng thái nào?")
    .tools(new OrderLookupTools(orderQueryService))
    .call()
    .content();
```

Khi provider và model hỗ trợ tool calling, mô hình có thể chọn `lookupOrder` và tạo arguments như `{"orderId":"ORD-2048"}`. Spring AI chuyển tool call đến callback tương ứng; kết quả từ `OrderQueryService` được đưa trở lại luồng hội thoại để mô hình diễn đạt câu trả lời.

**Mô hình không trực tiếp truy cập database hoặc tự chạy Java method.** Nó chỉ tạo yêu cầu gọi tool theo schema đã đăng ký. Backend mới là thành phần thực thi callback và chịu trách nhiệm về quyền, validation, transaction và side effect.

## 4. Vòng đời một tool call

Một lượt tool calling thường diễn ra như sau:

```mermaid
sequenceDiagram
    participant U as User
    participant A as Spring Boot app
    participant M as Chat model
    participant T as Tool callback
    participant S as Internal service
    U->>A: Câu hỏi hoặc yêu cầu
    A->>M: Prompt + tool definitions
    M-->>A: Tool call request + arguments
    A->>A: Kiểm tra tool và arguments
    A->>T: Thực thi callback
    T->>S: Gọi service nội bộ
    S-->>T: Kết quả
    T-->>A: Tool result
    A->>M: Tool result trong hội thoại
    M-->>A: Câu trả lời cuối hoặc tool call tiếp theo
    A-->>U: Kết quả đã xử lý
```

Các bước quan trọng:

1. Ứng dụng gửi prompt cùng mô tả các tool được phép dùng.
2. Model quyết định có cần tool hay có thể trả lời trực tiếp.
3. Nếu cần, model phát ra tool call với tên và arguments.
4. Framework tìm callback đã đăng ký và chuyển arguments đến đó.
5. Backend thực thi tool, sau khi các kiểm tra cần thiết thành công.
6. Tool result được gửi lại model như một phần của hội thoại.
7. Model có thể tạo câu trả lời cuối hoặc yêu cầu thêm tool call.

Một request có thể có nhiều vòng gọi tool. Một số provider/model còn hỗ trợ nhiều tool call trong cùng một lượt. Cách thực thi tuần tự hay song song phụ thuộc cấu hình và integration; không giả định mọi tool luôn chạy theo thứ tự bạn mong muốn nếu chưa kiểm soát rõ.

## 5. Tool calling không phải là “cho model quyền tự do chạy code”

Mô hình chỉ có thể yêu cầu những tool mà ứng dụng đã đăng ký và gửi trong request. Vì vậy, thiết kế tool là thiết kế bề mặt quyền của AI assistant. Một tool có thể chỉ đọc dữ liệu, nhưng cũng có thể tạo đơn hàng, gửi email, hoàn tiền hoặc thay đổi trạng thái tài khoản.

Nên phân loại tool theo tác động:

| Nhóm tool | Ví dụ | Kiểm soát phù hợp |
|---|---|---|
| Read-only | Tra cứu trạng thái đơn hàng, xem tồn kho. | Xác thực danh tính, kiểm tra quyền đọc và giới hạn dữ liệu trả về. |
| Reversible write | Tạo bản nháp, thêm ghi chú chưa công bố. | Kiểm tra quyền, xác thực dữ liệu và lưu audit. |
| Irreversible/high-impact | Hoàn tiền, hủy đơn, gửi thông báo hàng loạt. | Xác nhận người dùng, phê duyệt phù hợp, idempotency và audit chi tiết. |

Không đăng ký một tool tổng quát như `executeSql`, `runShellCommand` hoặc `callAnyApi` cho model. Hãy cung cấp các thao tác hẹp, có tên và mô tả cụ thể, tham số giới hạn và quyền tối thiểu.

## 6. So sánh trực tiếp bằng một tình huống

Giả sử khách hàng hỏi: “Cho tôi biết đơn hàng ORD-2048 có đang vận chuyển không, rồi trả lời ngắn gọn.” Có hai cách thiết kế:

**Cách A — Structured output:** ứng dụng đã có dữ liệu trạng thái đơn hàng từ một service khác và chỉ cần model chuẩn hóa thành DTO:

```java
public record OrderAnswer(
    String orderId,
    String status,
    String explanation
) {}

OrderAnswer answer = chatClient.prompt()
    .user(user -> user.text("""
        Chuẩn hóa thông tin đơn hàng sau thành OrderAnswer.
        Không thêm trạng thái ngoài dữ liệu được cung cấp.
        orderId: {orderId}
        status: {status}
        """)
        .param("orderId", order.getId())
        .param("status", order.getStatus().name()))
    .call()
    .entity(OrderAnswer.class);
```

Ở đây model chỉ chuyển dữ liệu đã có thành cấu trúc phù hợp. Nó không cần gọi service để tra cứu.

**Cách B — Tool calling:** model cần lấy trạng thái từ hệ thống đơn hàng thông qua một thao tác được cung cấp:

```java
String answer = chatClient.prompt()
    .user("Tra cứu ORD-2048 và cho biết đơn hàng có đang vận chuyển không.")
    .tools(new OrderLookupTools(orderQueryService))
    .call()
    .content();
```

Ở đây tool callback gọi `OrderQueryService` để lấy dữ liệu hiện tại. Kết quả được đưa lại cho model để diễn đạt. Backend cần kiểm tra người dùng có quyền xem đơn hàng đó trước khi trả dữ liệu.

Nếu ứng dụng vừa cần tra cứu dữ liệu vừa cần kết quả chuẩn hóa, có thể kết hợp hai bước: tool lấy dữ liệu; structured output chuyển kết quả cuối thành DTO. Không bắt buộc chọn một cơ chế duy nhất cho toàn bộ tác vụ.

## 7. Đầu ra JSON có phải là tool call không?

Không. Hai dạng payload có thể trông giống nhau nhưng có ngữ nghĩa khác nhau.

Structured output:

```json
{
  "orderId": "ORD-2048",
  "status": "IN_TRANSIT",
  "explanation": "Đơn hàng đang được vận chuyển."
}
```

Tool call:

```json
{
  "name": "lookupOrder",
  "arguments": {
    "orderId": "ORD-2048"
  }
}
```

Đối tượng đầu tiên là dữ liệu kết quả mà ứng dụng có thể đọc. Đối tượng thứ hai là yêu cầu gọi một chức năng. Trong giao thức provider, tool call thường được biểu diễn bằng một message có metadata/type riêng, không chỉ là đoạn JSON thông thường trong nội dung văn bản.

Nếu prompt yêu cầu model trả `{"action":"refund","orderId":"..."}`, đó vẫn chỉ là structured output. Không có tool nào tự chạy chỉ vì JSON chứa tên hành động. Tuy nhiên, nếu backend tự động diễn giải DTO đó thành lệnh hoàn tiền, ứng dụng đã tạo một cơ chế thực thi riêng và phải áp dụng xác thực, quyền và phê duyệt như tool calling.

## 8. Kết hợp structured output và tool calling

Một quy trình có thể sử dụng cả hai khả năng ở các giai đoạn khác nhau:

1. Structured output phân loại yêu cầu và trích xuất `orderId` từ câu hỏi.
2. Backend xác thực định dạng mã và kiểm tra người dùng có quyền truy cập đơn hàng.
3. Tool calling tra cứu trạng thái hiện tại từ hệ thống.
4. Model tạo câu trả lời cuối theo cấu trúc `OrderAnswer`.
5. Backend validate DTO và chỉ trả dữ liệu được phép.

```mermaid
flowchart TD
    A[User request] --> B[Structured extraction]
    B --> C[Validate extracted fields]
    C --> D[Authorize order access]
    D --> E[Tool lookupOrder]
    E --> F[Current order data]
    F --> G[Structured final response]
    G --> H[Validate DTO and business rules]
    H --> I[Return allowed fields]
```

Phân tách các bước giúp dễ kiểm thử và kiểm soát. Không dùng `orderId` do model trích xuất làm bằng chứng quyền truy cập; backend phải xác thực quyền độc lập.

## 9. Kiểm tra structured output trước khi sử dụng

DTO nhận từ `.entity(...)` nên được xem là dữ liệu ứng viên. Kiểm tra tối thiểu:

- Trường bắt buộc có tồn tại.
- Enum và giá trị nằm trong miền được phép.
- Chuỗi và danh sách nằm trong giới hạn kích thước.
- ID tham chiếu thực sự tồn tại và thuộc phạm vi dữ liệu đã truy xuất.
- Quan hệ giữa các trường nhất quán.
- Nội dung không tự thêm cam kết hoặc dữ kiện ngoài nguồn.

Có thể dùng Jakarta Bean Validation:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record OrderAnswer(
    @NotBlank String orderId,
    @NotNull OrderStatus status,
    @NotBlank @Size(max = 300) String explanation
) {}
```

Sau khi chuyển đổi, gọi `Validator.validate(...)` tường minh nếu luồng không tự kích hoạt validation. Chuyển đổi thành công không đồng nghĩa Bean Validation đã chạy. Với các trường phụ thuộc dữ liệu hệ thống, cần kiểm tra thêm trong service/domain layer.

## 10. Kiểm tra tool arguments và quyền truy cập

Tool arguments do model tạo ra là dữ liệu không tin cậy. Ngay cả khi provider dùng schema để ràng buộc JSON, backend vẫn phải xác thực:

- Tham số bắt buộc và kiểu dữ liệu.
- Định dạng ID, độ dài chuỗi, số lượng phần tử và giới hạn truy vấn.
- Người dùng hiện tại có quyền đọc/ghi tài nguyên được yêu cầu không.
- Tenant hoặc chủ sở hữu tài nguyên có khớp với phiên đăng nhập không.
- Hành động có được phép trong trạng thái hiện tại không.
- Tool có nằm trong allowlist cho tác vụ hiện tại không.

Không để model tự quyết định `userId`, `tenantId`, vai trò hoặc quyền. Lấy danh tính từ security context phía server và truyền vào service theo cơ chế nội bộ an toàn. Nếu tool cần một ID tài nguyên do model cung cấp, backend vẫn phải kiểm tra ID đó thuộc người dùng hiện tại.

Ví dụ, không nên viết:

```java
@Tool
public OrderStatus lookupOrder(String orderId, String userId) {
    return repository.findByOrderIdAndUserId(orderId, userId);
}
```

trong đó `userId` do model tự sinh hoặc tự chọn. Thay vào đó, tool lấy user identity từ service/security context đã xác thực, hoặc nhận context do backend truyền vào theo API được phiên bản Spring AI hỗ trợ. Model chỉ cung cấp thông tin nghiệp vụ cần thiết như `orderId`.

## 11. Tool có tác động phụ cần kiểm soát bổ sung

Với công cụ ghi dữ liệu hoặc thực hiện giao dịch, cần thêm các biện pháp:

- **Confirmation:** yêu cầu người dùng xác nhận rõ hành động và đối tượng trước khi thực thi.
- **Idempotency:** dùng idempotency key hoặc kiểm tra trạng thái để retry không tạo thao tác lặp.
- **Authorization:** kiểm tra quyền tại thời điểm thực thi, không dựa vào prompt.
- **Validation:** xác thực mọi tham số, giới hạn số tiền/số lượng và trạng thái hiện tại.
- **Audit:** lưu ai yêu cầu, tool nào chạy, tham số đã chuẩn hóa, kết quả và thời điểm.
- **Approval:** yêu cầu người có thẩm quyền duyệt với hành động có rủi ro cao.

Không cấp quyền thực thi cho model chỉ vì nó tạo ra tool call hợp lệ về schema. Tool call là yêu cầu của model; quyết định thực thi thuộc backend và chính sách nghiệp vụ.

## 12. Giới hạn vòng lặp tool và xử lý lỗi

Tool calling có thể tạo nhiều vòng model → tool → model. Cần giới hạn:

- Số tool call tối đa cho một request.
- Số vòng gọi lại model.
- Thời gian thực thi từng tool và tổng deadline.
- Số lượng bản ghi được trả về.
- Kích thước tool result đưa trở lại context.
- Rate limit và concurrency theo người dùng/tính năng.

Khi tool lỗi, cần phân biệt lỗi có thể thử lại với lỗi nghiệp vụ:

| Lỗi | Cách xử lý |
|---|---|
| Tham số sai hoặc thiếu | Trả lỗi tool có cấu trúc và giới hạn số lần model được yêu cầu bổ sung. |
| Không có quyền | Từ chối thao tác; không thử đổi user/tenant hoặc đoán quyền khác. |
| Không tìm thấy tài nguyên | Trả kết quả không tìm thấy theo hợp đồng tool, tránh tiết lộ dữ liệu ngoài quyền. |
| Timeout/lỗi mạng tạm thời | Retry có giới hạn nếu thao tác an toàn và còn deadline. |
| Hành động đã thực hiện | Dùng idempotency hoặc trạng thái giao dịch để tránh thực hiện lần nữa. |
| Provider không hỗ trợ tool calling | Dùng luồng khác đã thiết kế hoặc trả lỗi capability; không giả định JSON text là tool call. |

Không đưa stack trace, SQL, token hoặc thông tin nội bộ vào tool result gửi lại model. Trả thông tin đủ để model diễn đạt cho người dùng nhưng không vượt quyền truy cập.

## 13. Streaming và structured output/tool call

Structured output thường dễ xử lý nhất khi nhận đầy đủ kết quả, sau đó parse và validate. Nếu stream từng phần, không coi DTO đã hoàn chỉnh trước khi nhận tín hiệu kết thúc bình thường và parse thành công.

Tool call trong streaming có thể được phát thành nhiều phần, ví dụ tên tool hoặc arguments được truyền theo delta. Không thực thi tool khi arguments còn đang được sinh hoặc chưa được ráp thành payload hoàn chỉnh. Hãy dùng cơ chế tool calling do Spring AI/provider integration quản lý hoặc tự xác thực đầy đủ sau khi nhận xong call.

Nếu stream bị hủy hoặc lỗi giữa chừng:

- Không coi nội dung partial là structured output hợp lệ.
- Không thực thi tool call còn thiếu arguments.
- Không gửi trạng thái `complete` cho giao diện.
- Ghi nhận attempt bị gián đoạn và áp dụng retry theo chính sách.

Hành vi streaming và tool calling khác nhau theo provider/model và phiên bản Spring AI. Kiểm thử chính xác integration đang sử dụng thay vì suy ra từ khả năng của API provider khác.

## 14. Kiểm thử hai cơ chế riêng biệt

Structured output nên có unit test cho:

- Chuyển đổi JSON hợp lệ sang DTO.
- JSON sai cú pháp hoặc thiếu trường.
- Enum ngoài tập cho phép.
- Trường quá dài hoặc danh sách vượt giới hạn.
- Dữ liệu tham chiếu không tồn tại hoặc không thuộc phạm vi truy xuất.
- Kết quả chuyển đổi thành công nhưng vi phạm quy tắc nghiệp vụ.

Tool calling nên có unit/integration test cho:

- Tool được đăng ký với tên và mô tả đúng.
- Arguments hợp lệ và không hợp lệ.
- Model chọn tool hoặc trả lời trực tiếp khi không cần tool.
- Backend chặn truy cập trái quyền dù arguments hợp schema.
- Tool timeout, lỗi hệ thống và tài nguyên không tồn tại.
- Retry không tạo side effect trùng lặp.
- Giới hạn số vòng tool call và xử lý tool result quá lớn.

Ví dụ unit test cho logic tool service không cần gọi model thật:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class OrderLookupToolsTest {

    @Test
    void returnsStatusFromAuthorizedOrderService() {
        OrderQueryService service = new InMemoryOrderQueryService();
        OrderLookupTools tools = new OrderLookupTools(service);

        OrderStatus result = tools.lookupOrder("ORD-2048");

        assertThat(result).isNotNull();
        assertThat(result.orderId()).isEqualTo("ORD-2048");
    }
}
```

`InMemoryOrderQueryService` là fake do test định nghĩa. Test thực tế nên xác minh cả nhánh không có quyền và không tìm thấy đơn hàng. Integration test với model thật chỉ cần chạy trong môi trường kiểm soát, có credential riêng và giới hạn chi phí; không dùng một câu trả lời văn bản cố định làm tiêu chí duy nhất vì model có tính không tất định.

## 15. Quan sát và truy vết

Để vận hành tốt, nên ghi nhận dữ liệu riêng cho từng loại hoạt động:

| Dữ liệu quan sát | Structured output | Tool calling |
|---|---|---|
| Model/provider và response ID | Có | Có cho từng vòng gọi model nếu provider trả về. |
| Kết quả parse/schema | Thành công, lỗi parse, lỗi validation. | Kết quả parse arguments và schema tool. |
| Tool name | Không áp dụng nếu không có tool. | Tên tool được yêu cầu và callback thực tế. |
| Thời gian | Model generation và validation. | Model generation, thời gian từng tool và tổng vòng lặp. |
| Token usage/cost | Usage của lần sinh. | Usage của tất cả vòng model, tránh đếm trùng. |
| Kết quả nghiệp vụ | DTO đã được validate hay bị từ chối. | Tool thành công, bị từ chối, timeout hoặc thực hiện side effect. |

Không ghi prompt, tool arguments hoặc tool result nhạy cảm vào log phổ thông. Có thể dùng correlation ID để liên kết một yêu cầu người dùng với các lần gọi model và tool. Metric label nên có cardinality thấp; định danh chi tiết đặt trong log/trace có kiểm soát quyền truy cập.

## 16. Cách chọn cơ chế phù hợp

Hãy dùng các câu hỏi sau khi thiết kế:

1. **Ứng dụng cần dữ liệu theo schema?** Dùng structured output để chuyển kết quả thành DTO.
2. **Mô hình cần truy cập một khả năng backend cụ thể?** Đăng ký tool callback với phạm vi hẹp.
3. **Có side effect không?** Nếu có, bổ sung confirmation, authorization, idempotency và audit.
4. **Dữ liệu có phải từ nguồn hiện hành?** Dùng tool/service để truy vấn hệ thống có thẩm quyền thay vì để model đoán.
5. **Cần cả hai?** Dùng tool để lấy dữ liệu hoặc thực hiện thao tác, rồi structured output để chuẩn hóa kết quả cuối.

| Nhu cầu | Cơ chế phù hợp |
|---|---|
| Trích xuất trường từ hóa đơn đã cung cấp | Structured output |
| Phân loại ticket theo enum | Structured output |
| Tra cứu trạng thái đơn hàng hiện tại | Tool calling |
| Lấy tồn kho từ hệ thống quản lý | Tool calling |
| Đề xuất kế hoạch dưới dạng DTO, chờ người dùng xác nhận | Structured output |
| Gửi email qua dịch vụ đã cấp quyền | Tool calling có xác nhận và audit |
| Tra cứu dữ liệu rồi trả kết quả theo schema cố định | Kết hợp tool calling và structured output |

## 17. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| JSON được trả về nhưng tool không chạy | Đầu ra chỉ là structured output, không phải tool call. | Đăng ký callback và dùng API tool calling. |
| `.entity(...)` parse thành công nhưng dữ liệu sai | Chưa chạy validation hoặc kiểm tra nghiệp vụ. | Validate DTO và đối chiếu nguồn dữ liệu. |
| Model yêu cầu tool không tồn tại | Tool không được đăng ký, tên/mô tả không rõ hoặc model tạo call không hợp lệ. | Kiểm tra tool definitions và xử lý call không được hỗ trợ. |
| Tool được gọi với ID của người khác | Backend tin arguments do model tạo. | Lấy danh tính từ security context và kiểm tra quyền ở service. |
| Tool ghi dữ liệu hai lần | Retry không có idempotency hoặc kiểm tra trạng thái. | Dùng idempotency key và transaction phù hợp. |
| Tool result quá lớn | Callback trả toàn bộ dữ liệu thay vì phần cần thiết. | Giới hạn kết quả, phân trang và lọc trường. |
| Tool call bị cắt trong stream | Arguments chưa hoàn chỉnh khi thực thi. | Chỉ xử lý call hoàn chỉnh sau khi parser/framework ráp xong. |
| Đổi provider làm tool/schema lỗi | Hỗ trợ native và API mapping khác nhau. | Kiểm tra capability và chạy integration test cho model mới. |

## 18. Checklist thiết kế extension point

- [ ] Mục tiêu là tạo dữ liệu hay yêu cầu thực thi một khả năng backend đã xác định?
- [ ] Structured output có DTO/schema rõ ràng và được validate sau chuyển đổi.
- [ ] Tool có tên, mô tả, tham số và phạm vi trách nhiệm hẹp.
- [ ] Chỉ đăng ký những tool cần thiết cho tác vụ hiện tại.
- [ ] Tool arguments được xem là dữ liệu không tin cậy.
- [ ] Backend tự xác thực danh tính, tenant và quyền tài nguyên.
- [ ] Tool có side effect dùng confirmation, idempotency và audit phù hợp.
- [ ] Có giới hạn số vòng gọi, thời gian, concurrency và kích thước tool result.
- [ ] Lỗi provider, tool, parse và validation được phân loại riêng.
- [ ] Streaming không thực thi tool từ arguments chưa hoàn chỉnh.
- [ ] Unit test bao phủ logic DTO và callback; integration test xác nhận provider thực tế.
- [ ] Log/trace không làm lộ prompt, arguments hoặc dữ liệu nghiệp vụ nhạy cảm.

Structured output và tool calling là hai extension point bổ sung cho nhau trong Spring AI. Structured output định hình dữ liệu mô hình trả về; tool calling đưa ra yêu cầu để backend thực hiện một chức năng đã đăng ký. Khi tách rõ hai mục đích, kiểm tra mọi dữ liệu và giữ quyền thực thi ở backend, ứng dụng Spring Boot có thể xây dựng trợ lý vừa trả kết quả nhất quán vừa tương tác an toàn với hệ thống nghiệp vụ.
