# PromptTemplate

## Phát hiện biến thiếu, dữ liệu rỗng và đầu vào không hợp lệ

Prompt template giúp tách cấu trúc chỉ dẫn khỏi dữ liệu thay đổi theo từng request. Tuy nhiên, template chỉ hoạt động đúng khi ứng dụng cung cấp đủ biến và các giá trị đó hợp lệ. Một biến không được truyền, một giá trị `null`, chuỗi rỗng, chuỗi chỉ chứa khoảng trắng và dữ liệu sai định dạng là những tình huống khác nhau; nếu không phân biệt, prompt có thể thiếu ngữ cảnh, chứa nội dung vô nghĩa hoặc khiến mô hình đưa ra câu trả lời sai.

Trong Spring AI, có thể tạo prompt bằng `PromptTemplate` hoặc dùng template trực tiếp trong `ChatClient`. Việc render template nên diễn ra sau bước kiểm tra request và chuẩn hóa dữ liệu. Không nên dựa vào việc template engine có tự báo lỗi khi thiếu biến hay không, vì hành vi cụ thể phụ thuộc renderer và phiên bản. Ứng dụng cần chủ động kiểm tra các biến bắt buộc trước khi render.

```mermaid
flowchart TD
    A[HTTP request] --> B[Bind DTO]
    B --> C[Kiểm tra cú pháp và kiểu dữ liệu]
    C --> D{Đầu vào hợp lệ?}
    D -->|Không| E[Trả lỗi 400 có thông tin trường]
    D -->|Có| F[Chuẩn hóa giá trị]
    F --> G[Phân loại biến bắt buộc và tùy chọn]
    G --> H[Kiểm tra đủ biến template]
    H --> I{Có biến thiếu hoặc null?}
    I -->|Có| J[Dừng và báo lỗi cấu hình/ứng dụng]
    I -->|Không| K[Render PromptTemplate]
    K --> L[Kiểm tra kích thước và nội dung prompt]
    L --> M[ChatClient / ChatModel]
    M --> N[Validate kết quả]
```

### 1. Phân biệt các trạng thái của biến

Giả sử template cần biến `customerName`, `question` và `orderContext`. Các trạng thái sau không tương đương:

| Trạng thái | Ví dụ | Ý nghĩa và cách xử lý |
| --- | --- | --- |
| Thiếu biến (missing) | Map không có key `question` | Lỗi ghép dữ liệu hoặc thiếu nguồn; phải dừng nếu biến bắt buộc |
| Giá trị null | `question` có key nhưng value là `null` | Chưa có giá trị; xử lý như thiếu với biến bắt buộc |
| Chuỗi rỗng | `question = ""` | Có key nhưng không có nội dung; từ chối nếu bắt buộc |
| Chỉ có khoảng trắng | `question = "   "` | Không có nội dung hữu ích; dùng `isBlank()` sau đó chuẩn hóa bằng `strip()` |
| Giá trị hợp lệ | `question = "Kiểm tra đơn hàng của tôi"` | Có thể đưa vào prompt sau khi kiểm tra độ dài và quy tắc nghiệp vụ |
| Sai định dạng | `orderId = "123-ABC"` trong khi cần `ORD-123456` | Từ chối hoặc yêu cầu người dùng sửa; không tự sửa theo phỏng đoán |
| Sai ngữ nghĩa | Ngày kết thúc sớm hơn ngày bắt đầu | Cần kiểm tra quy tắc nghiệp vụ, dù định dạng từng trường đều hợp lệ |

Một renderer có thể thay biến thiếu bằng chuỗi rỗng hoặc báo lỗi khi render; không nên xem hành vi đó là validation. Nếu `question` bị thiếu mà template vẫn được render, mô hình có thể nhận một prompt có câu “Câu hỏi:” nhưng không có nội dung, sau đó tự đoán ý định.

### 2. Xác định biến bắt buộc và biến tùy chọn

Trước khi viết template, lập danh sách biến và quy tắc cho từng biến. Ví dụ:

| Biến | Bắt buộc? | Quy tắc |
| --- | --- | --- |
| `customerName` | Có | Không null/rỗng; tối đa 120 ký tự; chuẩn hóa khoảng trắng đầu/cuối |
| `question` | Có | Không blank; tối đa 2.000 ký tự; kiểm tra nội dung theo nghiệp vụ |
| `orderContext` | Không | Nếu thiếu hoặc blank thì bỏ phần ngữ cảnh hoặc thay bằng câu mặc định đã định nghĩa |
| `locale` | Không | Nếu không cung cấp thì dùng locale mặc định của ứng dụng |
| `sourceIds` | Không | Danh sách rỗng nếu không có nguồn; không tự sinh ID |

Biến bắt buộc phải có giá trị trước khi render. Biến tùy chọn cần có chính sách rõ ràng: dùng giá trị mặc định, bỏ hẳn một phần template hoặc biểu diễn rõ là không có dữ liệu. Không nên để renderer tự quyết định cách biểu diễn một giá trị thiếu.

Ví dụ, nếu `orderContext` không có thì ứng dụng có thể chọn một trong hai cách:

- Không thêm phần “Thông tin đơn hàng” vào prompt.
- Thêm câu rõ ràng như “Không có dữ liệu đơn hàng được cung cấp.”

Không nên truyền chuỗi rỗng vào một template có chỉ dẫn “Dựa trên thông tin đơn hàng sau đây” vì mô hình có thể hiểu rằng dữ liệu bị lược bỏ hoặc tự bổ sung thông tin.

### 3. Kiểm tra request bằng Bean Validation

Với API Spring Boot, kiểm tra đầu vào ngay tại ranh giới HTTP bằng Bean Validation. Ví dụ:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record SupportRequest(
    @NotBlank(message = "question không được để trống")
    @Size(max = 2000, message = "question tối đa 2000 ký tự")
    String question,

    @NotBlank(message = "customerName không được để trống")
    @Size(max = 120, message = "customerName tối đa 120 ký tự")
    String customerName,

    @Size(max = 4000, message = "orderContext tối đa 4000 ký tự")
    String orderContext
) {}
```

`@NotBlank` từ chối `null`, chuỗi rỗng và chuỗi chỉ có whitespace. `@Size` kiểm tra giới hạn độ dài khi giá trị không null; với trường tùy chọn, cần quyết định riêng xem chuỗi blank được chấp nhận, chuẩn hóa thành không có giá trị hay bị từ chối.

Controller kích hoạt validation bằng `@Valid`:

```java
@RestController
@RequestMapping("/api/support")
public class SupportController {

    private final SupportService supportService;

    public SupportController(SupportService supportService) {
        this.supportService = supportService;
    }

    @PostMapping("/answer")
    public SupportReply answer(@Valid @RequestBody SupportRequest request) {
        return supportService.answer(request);
    }
}
```

Để Bean Validation hoạt động, dự án cần có dependency validation phù hợp với Spring Boot đang dùng, thường là `spring-boot-starter-validation`. Lỗi validation nên được ánh xạ thành HTTP 400 với tên trường và thông báo có ích. Không trả stack trace hoặc chi tiết nội bộ của template engine cho client.

### 4. Chuẩn hóa dữ liệu trước khi tạo biến template

Validation kiểm tra dữ liệu có chấp nhận được không; normalization đưa dữ liệu về dạng nhất quán. Hai bước này nên được phân biệt:

- `strip()` loại khoảng trắng ở đầu và cuối chuỗi.
- `isBlank()` không thể gọi trên giá trị `null`; cần kiểm tra null trước. Với chuỗi không null, method này nhận diện chuỗi rỗng hoặc chỉ có whitespace.
- Chuyển mã định danh sang chữ hoa chỉ khi quy tắc nghiệp vụ quy định không phân biệt hoa thường.
- Parse ngày, số hoặc enum thành kiểu dữ liệu phù hợp thay vì giữ chuỗi chưa kiểm tra.
- Không tự cắt ngắn hoặc sửa nội dung câu hỏi theo cách làm thay đổi ý nghĩa.

Ví dụ helper cho trường bắt buộc và tùy chọn:

```java
private static String requireText(String field, String value) {
    if (value == null || value.isBlank()) {
        throw new IllegalArgumentException(field + " không được để trống");
    }
    return value.strip();
}

private static String optionalText(String value, String fallback) {
    if (value == null || value.isBlank()) {
        return fallback;
    }
    return value.strip();
}
```

`requireText` phù hợp cho dữ liệu bắt buộc ở tầng service. `optionalText` chỉ nên dùng khi sản phẩm đã định nghĩa giá trị mặc định cụ thể. Nếu cần phân biệt “không được gửi” với “được gửi nhưng để rỗng”, hãy giữ thêm thông tin trạng thái trong DTO hoặc dùng kiểu dữ liệu biểu diễn presence thay vì gộp cả hai thành một chuỗi.

### 5. Kiểm tra đủ biến trước khi render PromptTemplate

Một cách đơn giản là tạo map sau khi đã kiểm tra từng trường:

```java
String customerName = requireText("customerName", request.customerName());
String question = requireText("question", request.question());
String orderContext = optionalText(
    request.orderContext(),
    "Không có dữ liệu đơn hàng được cung cấp."
);

Map<String, Object> variables = Map.of(
    "customerName", customerName,
    "question", question,
    "orderContext", orderContext
);

PromptTemplate template = new PromptTemplate("""
    Bạn là trợ lý hỗ trợ khách hàng.
    Khách hàng: {customerName}
    Câu hỏi: {question}
    Thông tin đơn hàng: {orderContext}

    Nếu dữ liệu không đủ, hãy nói rõ giới hạn.
    """);

Prompt prompt = template.create(variables);
```

`Map.of(...)` không chấp nhận key hoặc value là `null`, nên ví dụ chỉ tạo map sau khi đã chuẩn hóa và kiểm tra. Đây là một lớp bảo vệ bổ sung, nhưng không thay thế việc kiểm tra biến nào bắt buộc theo hợp đồng template.

Nếu cần kiểm tra hợp đồng biến một cách tường minh, có thể khai báo tập biến bắt buộc:

```java
private static final Set<String> REQUIRED_VARIABLES =
    Set.of("customerName", "question", "orderContext");

private static void requireTemplateVariables(Map<String, ?> variables) {
    Set<String> missing = new HashSet<>(REQUIRED_VARIABLES);
    missing.removeAll(variables.keySet());

    if (!missing.isEmpty()) {
        throw new IllegalStateException(
            "Thiếu biến prompt template: " + String.join(", ", missing)
        );
    }

    for (String name : REQUIRED_VARIABLES) {
        if (variables.get(name) == null) {
            throw new IllegalStateException("Biến prompt bị null: " + name);
        }
    }
}
```

Tập biến cần được quản lý cùng template để tránh cập nhật template mà quên cập nhật validation. Với template phức tạp hoặc được tái sử dụng nhiều nơi, nên đóng gói template và danh sách biến thành một component/factory duy nhất thay vì để mỗi controller tự tạo map.

### 6. Xử lý biến tùy chọn và phần template có điều kiện

Không phải mọi biến tùy chọn đều phù hợp với một giá trị fallback. Ví dụ, nếu `orderContext` không tồn tại thì đoạn “Thông tin đơn hàng” có thể nên được bỏ khỏi prompt. Có thể tạo các phần nội dung có điều kiện trước khi render:

```java
String orderSection = request.orderContext() == null
        || request.orderContext().isBlank()
    ? ""
    : "Thông tin đơn hàng:\n" + request.orderContext().strip();

Map<String, Object> variables = Map.of(
    "customerName", requireText("customerName", request.customerName()),
    "question", requireText("question", request.question()),
    "orderSection", orderSection.isEmpty()
        ? "Không có ngữ cảnh đơn hàng."
        : orderSection
);
```

Nếu renderer hỗ trợ điều kiện hoặc template fragment, có thể dùng tính năng đó; nhưng không nên giả định mọi template renderer đều hỗ trợ cùng cú pháp. Cách dễ kiểm soát là quyết định phần nào được đưa vào prompt trong Java rồi truyền biến đã hoàn chỉnh.

Tránh dùng giá trị mặc định có thể tạo ra dữ kiện giả. Ví dụ, không mặc định `orderStatus` thành `DELIVERED` chỉ vì API không trả trạng thái. Giá trị mặc định nên mô tả sự thiếu dữ liệu, hoặc ứng dụng nên bỏ trường đó và yêu cầu mô hình không suy luận trạng thái.

### 7. Sử dụng biến trong ChatClient

`ChatClient` hỗ trợ khai báo template và truyền tham số qua `.param(...)`. Ví dụ:

```java
String answer = chatClient.prompt()
    .system("Bạn là trợ lý hỗ trợ khách hàng. Không tự suy đoán dữ liệu đơn hàng.")
    .user(user -> user.text("""
        Khách hàng: {customerName}
        Câu hỏi: {question}
        Thông tin đơn hàng: {orderContext}
        """)
        .param("customerName", customerName)
        .param("question", question)
        .param("orderContext", orderContext))
    .call()
    .content();
```

Trước khi gọi đoạn mã này, cần bảo đảm cả ba biến đã được kiểm tra. Không truyền trực tiếp DTO chưa validate vào template và không giả định `.param(...)` tự kiểm tra `@NotBlank`, độ dài hoặc quy tắc nghiệp vụ.

Khi dùng `PromptTemplate` riêng, có thể render prompt trước rồi gửi prompt đã tạo qua `ChatModel.call(prompt)`. Khi dùng `ChatClient`, template thường nằm trong user message. Chọn cách nào tùy nhu cầu kiểm soát prompt; quy tắc kiểm tra dữ liệu nên được dùng chung ở tầng application service.

### 8. Phát hiện dữ liệu sai định dạng và sai ngữ nghĩa

Một giá trị không blank vẫn có thể không hợp lệ. Ví dụ `orderId = "hello"` có nội dung nhưng không đúng định dạng mã đơn hàng. Một ngày có dạng `2026-13-40` không phải ngày hợp lệ. Một số lượng `-5` có định dạng số nhưng không có ý nghĩa với nghiệp vụ đặt hàng.

Kiểm tra theo từng loại:

| Loại dữ liệu | Kiểm tra cú pháp | Kiểm tra ngữ nghĩa |
| --- | --- | --- |
| Mã định danh | Regex hoặc parser đúng định dạng | Bản ghi có tồn tại và người dùng có quyền xem không? |
| Ngày giờ | Parse thành `LocalDate`, `Instant` hoặc `OffsetDateTime` | Thời điểm có nằm trong khoảng được phép không? Múi giờ nào áp dụng? |
| Số lượng/giá trị | Parse số, giới hạn precision | Có âm không? Có vượt giới hạn nghiệp vụ không? |
| Enum/trạng thái | Chỉ nhận giá trị trong danh sách cho phép | Trạng thái có chuyển hợp lệ từ trạng thái hiện tại không? |
| URL | Parse URI và kiểm tra scheme/host | Có được phép truy cập host đó không? Có nguy cơ SSRF không? |
| Nội dung văn bản | Không blank, giới hạn độ dài và encoding | Có chứa dữ liệu nhạy cảm hoặc nội dung ngoài phạm vi không? |

Validation cú pháp có thể thực hiện bằng Bean Validation như `@Pattern`, `@Min`, `@Max`, `@Past` hoặc validator tùy chỉnh. Validation ngữ nghĩa thường cần application service truy vấn dữ liệu và kiểm tra quyền. Chỉ sau khi các bước đó thành công, dữ liệu mới được đưa vào template.

### 9. Không nhầm lỗi đầu vào với lỗi template hoặc lỗi provider

Phân loại lỗi giúp API phản hồi đúng và giúp vận hành tìm đúng lớp:

| Nhóm lỗi | Ví dụ | Phản hồi/xử lý phù hợp |
| --- | --- | --- |
| Request không hợp lệ | Thiếu `question`, quá dài, mã đơn sai format | HTTP 400; nêu trường cần sửa |
| Dữ liệu nghiệp vụ không tồn tại | Mã đơn không tồn tại hoặc người dùng không được xem | HTTP 404 hoặc 403 theo chính sách API |
| Thiếu biến do lỗi lập trình | Template yêu cầu `customerName` nhưng factory không cung cấp | Lỗi nội bộ; log template ID và tên biến, không gửi prompt thiếu tới model |
| Renderer/template lỗi | Cú pháp template không hợp lệ hoặc lỗi parse | Lỗi cấu hình nội bộ; kiểm tra template và renderer version |
| Provider lỗi | Timeout, quota, credential hoặc model không khả dụng | Ánh xạ lỗi dịch vụ phù hợp, có correlation ID và retry có giới hạn khi thích hợp |
| Đầu ra không hợp lệ | JSON sai schema hoặc thiếu trường | Xử lý parse/validation; có thể yêu cầu sửa lại có giới hạn hoặc chuyển review |

Không trả lỗi nội bộ như tên class, template source hoặc stack trace cho người dùng. Log có thể ghi template ID, danh sách tên biến thiếu và correlation ID; tránh ghi giá trị biến nếu chúng chứa dữ liệu cá nhân hoặc thông tin nghiệp vụ nhạy cảm.

### 10. Kiểm soát kích thước và nội dung trước khi gọi model

Ngay cả khi tất cả biến đều có giá trị, tổng prompt vẫn có thể quá lớn. Độ dài từng trường và tổng context cần được giới hạn:

- Giới hạn số ký tự của câu hỏi và từng trường văn bản.
- Giới hạn số đoạn retrieval và kích thước tổng của ngữ cảnh.
- Loại bỏ trường không liên quan đến tác vụ.
- Chuẩn hóa dữ liệu có cấu trúc trước khi serialize.
- Không nối toàn bộ lịch sử hội thoại vào mọi prompt nếu không cần.
- Kiểm tra giới hạn context window và token đầu vào của model được chọn.

Giới hạn ký tự không tương đương giới hạn token; văn bản ở các ngôn ngữ khác nhau có thể tạo số token khác nhau. Với tác vụ quan trọng, có thể dùng tokenizer phù hợp với model/provider hoặc giới hạn bảo thủ ở tầng ứng dụng. Nếu vượt giới hạn, trả lỗi đầu vào hoặc rút gọn dữ liệu theo chính sách có thể giải thích; không cắt tùy tiện giữa một đoạn dữ liệu quan trọng.

Nội dung biến cũng có thể chứa prompt injection. Đưa giá trị vào placeholder thay vì ghép nó thành một phần của template giúp giữ cấu trúc cố định, nhưng không loại bỏ nguy cơ nội dung đó ảnh hưởng đến mô hình. Hãy đánh dấu dữ liệu là nội dung tham chiếu, phân quyền nguồn và kiểm tra kết quả trước khi dùng.

### 11. Kiểm thử các tình huống thiếu và không hợp lệ

Nên kiểm thử riêng các trạng thái của biến, không chỉ một trường hợp request thành công:

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Không gửi biến bắt buộc | Validation từ chối request trước khi render |
| Biến bắt buộc là `null` | Từ chối với lỗi trường tương ứng |
| Biến bắt buộc là `""` | Từ chối |
| Biến bắt buộc chỉ có whitespace | Từ chối sau kiểm tra `isBlank()` |
| Biến hợp lệ có khoảng trắng hai đầu | Chuẩn hóa theo quy tắc đã định rồi render |
| Biến tùy chọn không có | Dùng fallback hoặc bỏ section theo chính sách |
| Biến tùy chọn sai định dạng | Từ chối nếu giá trị được cung cấp nhưng không hợp lệ |
| Template có placeholder chưa được factory cung cấp | Test phát hiện hợp đồng biến bị thiếu trước khi gọi model |
| Tổng prompt vượt giới hạn | Từ chối hoặc xử lý rút gọn theo chính sách |
| Model trả kết quả sai schema | Parse/validation phát hiện và xử lý có kiểm soát |

Ví dụ kiểm thử helper:

```java
class PromptInputValidationTests {

    @Test
    void rejectsBlankRequiredQuestion() {
        IllegalArgumentException error = assertThrows(
            IllegalArgumentException.class,
            () -> requireText("question", "   ")
        );

        assertEquals("question không được để trống", error.getMessage());
    }

    @Test
    void trimsValidRequiredText() {
        assertEquals("Xin kiểm tra đơn hàng",
            requireText("question", "  Xin kiểm tra đơn hàng  "));
    }
}
```

Các bài test application service nên mock `ChatModel` hoặc `ChatClient` để xác nhận khi request không hợp lệ thì model không bị gọi. Với trường hợp hợp lệ, có thể kiểm tra prompt được tạo chứa đúng biến đã chuẩn hóa. Không cần gọi provider thật để kiểm tra `null`, blank hoặc lỗi template.

### 12. Checklist trước khi render prompt

- [ ] Đã xác định danh sách biến của template và biến nào bắt buộc.
- [ ] DTO được validate trước khi gọi application service.
- [ ] Biến bắt buộc không null, không blank và nằm trong giới hạn.
- [ ] Biến tùy chọn có fallback hoặc quy tắc bỏ section rõ ràng.
- [ ] Dữ liệu được chuẩn hóa mà không làm thay đổi ý nghĩa.
- [ ] Dữ liệu có cấu trúc được parse và kiểm tra ngữ nghĩa.
- [ ] Tất cả placeholder cần thiết có mặt trong map tham số.
- [ ] Không có secret hoặc dữ liệu ngoài quyền trong prompt.
- [ ] Tổng kích thước prompt phù hợp context window của model.
- [ ] Có test chứng minh lỗi đầu vào không gọi provider.

### Tóm tắt

Template không thay thế validation. Trước khi render, ứng dụng cần phân biệt biến thiếu, `null`, chuỗi rỗng, whitespace và dữ liệu sai cú pháp hoặc ngữ nghĩa. Dùng Bean Validation ở ranh giới HTTP, chuẩn hóa trong application service, kiểm tra hợp đồng biến và quyết định rõ cách xử lý trường tùy chọn. Chỉ tạo `Prompt` và gọi `ChatClient` hoặc `ChatModel` khi dữ liệu đã hợp lệ; nhờ vậy lỗi đầu vào được trả sớm, prompt có đủ ngữ cảnh và chi phí gọi mô hình được kiểm soát.
