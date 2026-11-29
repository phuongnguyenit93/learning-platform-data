# Bổ sung hướng dẫn định dạng khi sử dụng ChatModel trực tiếp

Khi gọi trực tiếp `ChatModel`, ứng dụng chịu trách nhiệm xây dựng `Prompt`, hướng dẫn model trả kết quả theo một định dạng xác định, đọc `ChatResponse` và chuyển phần văn bản thành kiểu Java. Spring AI cung cấp `StructuredOutputConverter` cùng các implementation như `BeanOutputConverter` để hỗ trợ hai bước quan trọng: tạo hướng dẫn định dạng trước khi gọi model và chuyển đổi nội dung sau khi nhận response.

Khác với `ChatClient.entity(...)`, lời gọi `ChatModel.call(...)` không tự tạo DTO từ class đích. Ứng dụng phải lấy hướng dẫn bằng `converter.getFormat()`, chèn hướng dẫn đó vào prompt, gọi model và gọi `converter.convert(...)` trên nội dung trả về. Cách làm này phù hợp khi cần kiểm soát trực tiếp message, options, response metadata hoặc luồng tích hợp ở mức thấp.

## 1. Luồng structured output khi dùng ChatModel

Structured output chuyển văn bản do model sinh thành một kiểu dữ liệu mà phần còn lại của ứng dụng có thể xử lý. Với API mức thấp, luồng xử lý gồm:

1. Xác định kiểu dữ liệu Java cần nhận.
2. Tạo một converter tương ứng với kiểu đó.
3. Lấy format instructions từ converter.
4. Chèn hướng dẫn định dạng và dữ liệu đầu vào vào `Prompt`.
5. Gọi `ChatModel.call(prompt)` để nhận `ChatResponse`.
6. Kiểm tra response, generation và nội dung đầu ra.
7. Chuyển văn bản thành DTO bằng converter.
8. Xác thực dữ liệu và áp dụng quy tắc nghiệp vụ trước khi sử dụng.

~~~mermaid
flowchart TD
    A[Kiểu Java đích] --> B[StructuredOutputConverter]
    B --> C[getFormat]
    D[Dữ liệu nghiệp vụ] --> E[PromptTemplate]
    C --> E
    E --> F[Prompt]
    F --> G[ChatModel.call]
    G --> H[ChatResponse]
    H --> I[Kiểm tra generation và finish reason]
    I --> J[Văn bản đầu ra]
    J --> K[converter.convert]
    K --> L[DTO]
    L --> M[Bean Validation và quy tắc nghiệp vụ]
    M --> N[Kết quả đã được kiểm tra]
~~~

Converter không điều khiển model trực tiếp. Nó cung cấp hướng dẫn để model cố gắng tạo đúng định dạng và cung cấp bộ chuyển đổi để parse kết quả. Hướng dẫn trong prompt là cơ chế best-effort; model vẫn có thể trả sai JSON, thiếu trường hoặc thêm lời giải thích ngoài cấu trúc.

## 2. Khai báo kiểu dữ liệu đích

Giả sử ứng dụng cần trích xuất thông tin từ yêu cầu hỗ trợ khách hàng. Có thể định nghĩa một Java record:

~~~java
public record SupportTicket(
    String category,
    String priority,
    String summary,
    List<String> suggestedActions
) {
}
~~~

Kiểu dữ liệu đích nên mô tả đúng dữ liệu mà ứng dụng cần, không nên đưa toàn bộ nội dung tự do của model vào domain object. Nên ưu tiên:

- Tên trường rõ nghĩa và nhất quán.
- Kiểu dữ liệu cụ thể như enum, số, boolean, danh sách hoặc record lồng nhau khi phù hợp.
- Phân biệt trường bắt buộc với trường có thể vắng mặt.
- Xác định quy ước ngày giờ, đơn vị đo và giá trị chưa biết.
- Tránh dùng `Object` hoặc `Map<String, Object>` cho dữ liệu có cấu trúc ổn định nếu có thể định nghĩa DTO.

Có thể dùng annotation Jackson để điều chỉnh tên hoặc thứ tự thuộc tính trong schema được sinh:

~~~java
@JsonPropertyOrder({"category", "priority", "summary", "suggestedActions"})
public record SupportTicket(
    String category,
    String priority,
    String summary,
    List<String> suggestedActions
) {
}
~~~

`BeanOutputConverter` tạo JSON Schema từ class hoặc record đích và dùng Jackson để chuyển JSON thành object. Annotation Jackson như `@JsonPropertyOrder` có thể ảnh hưởng schema được sinh. Tuy nhiên, không nên giả định các annotation Bean Validation tự động trở thành ràng buộc trong JSON Schema; hãy kiểm tra schema thực tế và vẫn chạy validation ở ứng dụng.

## 3. Tạo BeanOutputConverter và lấy format instructions

Với một kiểu Java cụ thể, tạo `BeanOutputConverter<T>`:

~~~java
BeanOutputConverter<SupportTicket> converter =
    new BeanOutputConverter<>(SupportTicket.class);

String formatInstructions = converter.getFormat();
~~~

`getFormat()` trả hướng dẫn định dạng mà model cần tuân theo. Với `BeanOutputConverter`, hướng dẫn này thường yêu cầu JSON và mô tả cấu trúc tương ứng với class đích. Converter cũng cung cấp `getJsonSchema()` để lấy JSON Schema khi cần tích hợp với tính năng structured output native của provider.

Không cần tự viết lại toàn bộ schema trong prompt nếu converter đã tạo được hướng dẫn. Dùng một nguồn định nghĩa kiểu Java để giảm nguy cơ DTO thay đổi nhưng prompt vẫn mô tả schema cũ.

## 4. Chèn format instructions vào PromptTemplate

Đặt placeholder, ví dụ `{format}`, trong template rồi truyền giá trị `converter.getFormat()` cùng dữ liệu nghiệp vụ:

~~~java
String ticketText = """
    Tôi đã thanh toán đơn hàng nhưng hệ thống vẫn báo chưa thanh toán.
    Mã đơn hàng: ORD-2048.
    Giao dịch được thực hiện lúc 09:30 sáng nay.
    """;

Prompt prompt = PromptTemplate.builder()
    .template("""
        Hãy phân tích yêu cầu hỗ trợ sau và trích xuất thông tin:

        {ticket}

        Chỉ sử dụng thông tin có trong yêu cầu. Nếu không xác định được
        một trường, hãy dùng giá trị chưa biết theo hướng dẫn schema.

        {format}
        """)
    .variables(Map.of(
        "ticket", ticketText,
        "format", converter.getFormat()
    ))
    .build()
    .create();
~~~

`PromptTemplate` chỉ thay các biến đã khai báo. Giá trị `format` được converter cung cấp, còn `ticket` là dữ liệu nghiệp vụ. Tách hai phần này giúp prompt dễ kiểm soát và giảm nguy cơ nối trực tiếp nội dung người dùng vào chuỗi template.

Renderer mặc định dùng `{` và `}` làm delimiter. Nếu template viết trực tiếp một JSON object hoặc mã nguồn có nhiều dấu ngoặc nhọn, hãy truyền khối đó qua một biến dữ liệu hoặc cấu hình delimiter khác cho `StTemplateRenderer`. Giá trị format do converter chèn vào không cần được render lần thứ hai.

Nếu cần thêm system message, có thể tạo message riêng và ghép cùng message do template tạo:

~~~java
Message userMessage = PromptTemplate.builder()
    .template("""
        Trích xuất thông tin từ nội dung sau:
        {ticket}
        {format}
        """)
    .variables(Map.of(
        "ticket", ticketText,
        "format", converter.getFormat()
    ))
    .build()
    .createMessage();

Prompt prompt = new Prompt(List.of(
    new SystemMessage("""
        Bạn là bộ trích xuất dữ liệu hỗ trợ khách hàng.
        Không suy đoán thông tin không có trong đầu vào.
        """),
    userMessage
));
~~~

System message nên nêu nhiệm vụ và nguyên tắc chung. Format instructions nên được chèn đúng vào prompt gửi model. Không đặt format instructions chỉ trong một biến Java rồi quên thêm vào message.

## 5. Gọi ChatModel và chuyển đổi response thành DTO

Sau khi tạo prompt, gọi model trực tiếp:

~~~java
ChatResponse response = chatModel.call(prompt);

if (response == null || response.getResults().isEmpty()) {
    throw new IllegalStateException("Model không trả về generation.");
}

Generation generation = response.getResult();
AssistantMessage output = generation.getOutput();

if (output == null || output.getText() == null || output.getText().isBlank()) {
    throw new IllegalStateException("Model không trả về nội dung JSON.");
}

SupportTicket ticket = converter.convert(output.getText());
~~~

Trong ví dụ này:

- `chatModel.call(prompt)` thực hiện lời gọi đồng bộ và trả `ChatResponse`.
- `getResult()` lấy generation đại diện đầu tiên sau khi đã kiểm tra danh sách.
- `getOutput().getText()` lấy nội dung văn bản của assistant.
- `converter.convert(text)` parse JSON và tạo `SupportTicket`.

Đoạn kiểm tra trên là bước tối thiểu. Trong ứng dụng thực tế, cần đọc metadata của generation trước khi chuyển đổi, đặc biệt là finish reason hoặc trạng thái filtered/truncated. Nếu response yêu cầu tool call, bị từ chối hoặc không có text vì một loại message part khác, không nên đưa chuỗi rỗng vào converter.

## 6. Ví dụ service hoàn chỉnh

Có thể đóng gói quy trình vào một service để các thành phần khác không phải tự lặp lại việc tạo prompt và chuyển đổi:

~~~java
@Service
public class TicketExtractionService {

    private final ChatModel chatModel;
    private final Validator validator;
    private final BeanOutputConverter<SupportTicket> converter =
        new BeanOutputConverter<>(SupportTicket.class);

    public TicketExtractionService(ChatModel chatModel, Validator validator) {
        this.chatModel = chatModel;
        this.validator = validator;
    }

    public SupportTicket extract(String ticketText) {
        Prompt prompt = PromptTemplate.builder()
            .template("""
                Trích xuất category, priority, summary và suggestedActions
                từ yêu cầu hỗ trợ sau:

                {ticket}

                Không tự tạo mã đơn hàng, số tiền hoặc dữ liệu không xuất hiện
                trong yêu cầu. Nếu thiếu thông tin, biểu diễn theo schema.

                {format}
                """)
            .variables(Map.of(
                "ticket", ticketText,
                "format", converter.getFormat()
            ))
            .build()
            .create();

        ChatResponse response = chatModel.call(prompt);
        if (response == null || response.getResults().isEmpty()) {
            throw new IllegalStateException("Không nhận được generation.");
        }

        Generation generation = response.getResult();
        ChatGenerationMetadata metadata = generation.getMetadata();

        if (metadata != null
                && metadata.getFinishReasonCategory()
                    == FinishReasonCategory.FILTERED) {
            throw new IllegalStateException("Yêu cầu bị model hoặc provider lọc.");
        }

        if (metadata != null
                && metadata.getFinishReasonCategory()
                    == FinishReasonCategory.TRUNCATED) {
            throw new IllegalStateException("Kết quả bị cắt trước khi hoàn tất.");
        }

        AssistantMessage output = generation.getOutput();
        if (output == null || output.getText() == null || output.getText().isBlank()) {
            throw new IllegalStateException("Model không trả về JSON dạng văn bản.");
        }

        SupportTicket result = converter.convert(output.getText());
        Set<ConstraintViolation<SupportTicket>> violations =
            validator.validate(result);

        if (!violations.isEmpty()) {
            throw new ConstraintViolationException(violations);
        }

        return result;
    }
}
~~~

Đây là ví dụ minh họa cho luồng điều khiển. Ứng dụng production nên dùng exception riêng cho refusal, truncation, lỗi parse và lỗi validation; không gộp tất cả thành `IllegalStateException`. Cũng cần kiểm tra null của metadata, output và kết quả converter theo contract của phiên bản đang dùng.

## 7. StructuredOutputConverter và các converter có sẵn

`StructuredOutputConverter<T>` kết hợp hai vai trò:

- `FormatProvider` cung cấp `getFormat()` để hướng dẫn model.
- `Converter<String, T>` chuyển văn bản model trả về thành kiểu đích.

Spring AI có các converter thường dùng:

| Converter | Đầu ra | Khi phù hợp |
| --- | --- | --- |
| `BeanOutputConverter<T>` | Java bean hoặc record | Dữ liệu có schema và kiểu rõ ràng |
| `MapOutputConverter` | `Map<String, Object>` | Cấu trúc thay đổi hoặc chưa biết trước |
| `ListOutputConverter` | `List<T>` | Danh sách đơn giản, thường là các giá trị phân tách bằng dấu phẩy |
| Converter tùy chỉnh | Kiểu do ứng dụng định nghĩa | YAML, CSV, JSON có wrapper hoặc định dạng riêng |

Ví dụ dùng MapOutputConverter với ChatModel:

~~~java
MapOutputConverter converter = new MapOutputConverter();

Prompt prompt = PromptTemplate.builder()
    .template("""
        Trích xuất các số liệu trong báo cáo thành một map có khóa
        "revenue", "orders" và "currency".

        Báo cáo: {report}
        {format}
        """)
    .variables(Map.of(
        "report", reportText,
        "format", converter.getFormat()
    ))
    .build()
    .create();

Generation generation = chatModel.call(prompt).getResult();
Map<String, Object> result =
    converter.convert(generation.getOutput().getText());
~~~

`MapOutputConverter` tiện cho dữ liệu linh hoạt nhưng kiểu giá trị thường cần kiểm tra thêm khi đọc. Nếu cấu trúc ổn định, record/DTO thường giúp compiler và validation hỗ trợ tốt hơn.

`ListOutputConverter` phù hợp với danh sách văn bản hoặc giá trị đơn giản. Với danh sách record lồng nhau, dùng `BeanOutputConverter` kết hợp `ParameterizedTypeReference` để giữ thông tin generic.

## 8. Chuyển đổi generic type

Java xóa generic type ở runtime. Nếu cần nhận `List<SupportTicket>`, không thể chỉ truyền `List.class` vì converter không biết kiểu phần tử. Dùng `ParameterizedTypeReference`:

~~~java
BeanOutputConverter<List<SupportTicket>> converter =
    new BeanOutputConverter<>(
        new ParameterizedTypeReference<List<SupportTicket>>() {}
    );

Prompt prompt = PromptTemplate.builder()
    .template("""
        Trích xuất tất cả yêu cầu hỗ trợ trong nội dung sau thành một danh sách.
        {source}
        {format}
        """)
    .variables(Map.of(
        "source", sourceText,
        "format", converter.getFormat()
    ))
    .build()
    .create();

Generation generation = chatModel.call(prompt).getResult();
List<SupportTicket> tickets =
    converter.convert(generation.getOutput().getText());
~~~

Với dữ liệu lồng nhau hoặc map có giá trị generic, áp dụng cùng nguyên tắc. Định nghĩa kiểu đích cụ thể giúp schema mô tả đúng cấu trúc và giúp parser tạo đúng kiểu Java.

## 9. Tạo converter tùy chỉnh

Converter có sẵn như `BeanOutputConverter` yêu cầu nội dung parse được là JSON. Nếu model thường bọc JSON trong Markdown code fence hoặc ứng dụng cần một định dạng khác, có thể triển khai `StructuredOutputConverter<T>`.

Ví dụ converter chấp nhận JSON nằm trong code fence:

~~~java
public final class FencedJsonConverter<T>
        implements StructuredOutputConverter<T> {

    private static final String FENCE = String.valueOf((char) 96).repeat(3);
    private static final Pattern FENCE_PATTERN = Pattern.compile(
        Pattern.quote(FENCE) + "(?:json)?\\s*([\\s\\S]*?)" + Pattern.quote(FENCE)
    );

    private final BeanOutputConverter<T> delegate;

    public FencedJsonConverter(Class<T> targetType) {
        this.delegate = new BeanOutputConverter<>(targetType);
    }

    @Override
    public String getFormat() {
        return delegate.getFormat();
    }

    @Override
    public String getJsonSchema() {
        return delegate.getJsonSchema();
    }

    @Override
    public T convert(String source) {
        Matcher matcher = FENCE_PATTERN.matcher(source);
        String json = matcher.find()
            ? matcher.group(1).trim()
            : source.trim();
        return delegate.convert(json);
    }
}
~~~

Converter này chỉ bóc code fence rồi giao JSON cho converter chuẩn. Không nên dùng regex rộng để xóa mọi đoạn văn bản xung quanh và cố đoán JSON, vì điều đó có thể che giấu output sai hoặc làm thay đổi dữ liệu. Nếu cần YAML hoặc CSV, tự định nghĩa format instructions và parser phù hợp; khi không có JSON Schema, các cơ chế dựa trên schema không thể áp dụng tự động.

## 10. Kết hợp ChatModel với structured output native của provider

Format instructions là cách dùng chung cho nhiều model, nhưng chỉ hướng dẫn model. Một số provider có API ràng buộc định dạng ở tầng request, ví dụ JSON mode hoặc JSON Schema structured output.

Với OpenAI Chat Completions, Spring AI cung cấp `OpenAiChatOptions` để đặt `responseFormat`. Khi dùng JSON Schema, ứng dụng có thể lấy schema từ `BeanOutputConverter.getJsonSchema()` rồi truyền vào options của provider. Ví dụ cấu hình theo API Spring AI 2.1:

~~~java
import org.springframework.ai.openai.OpenAiChatModel.ResponseFormat;
import org.springframework.ai.openai.OpenAiChatOptions;

BeanOutputConverter<SupportTicket> converter =
    new BeanOutputConverter<>(SupportTicket.class);

String jsonSchema = converter.getJsonSchema();

OpenAiChatOptions options = OpenAiChatOptions.builder()
    .responseFormat(ResponseFormat.builder()
        .type(ResponseFormat.Type.JSON_SCHEMA)
        .jsonSchema(jsonSchema)
        .build())
    .build();

Prompt prompt = new Prompt(
    List.of(new UserMessage(ticketText)),
    options
);

ChatResponse response = openAiChatModel.call(prompt);
SupportTicket ticket =
    converter.convert(response.getResult().getOutput().getText());
~~~

Trong API này, `ResponseFormat` là kiểu lồng `OpenAiChatModel.ResponseFormat`. OpenAI chỉ hỗ trợ một tập con của JSON Schema; schema sinh từ DTO có thể cần được điều chỉnh nếu dùng kiểu hoặc ràng buộc ngoài tập được hỗ trợ.

Phân biệt hai chế độ:

| Chế độ | Mục tiêu |
| --- | --- |
| JSON mode | Ràng buộc response là JSON hợp lệ, không nhất thiết khớp schema ứng dụng |
| JSON Schema / Structured Outputs | Ràng buộc response theo schema được provider hỗ trợ |

Native structured output có thể tăng độ tin cậy về cấu trúc, nhưng không loại bỏ refusal, lỗi mạng, output bị giới hạn hoặc kiểm tra quy tắc nghiệp vụ. Ứng dụng vẫn cần kiểm tra response và validate DTO. Các provider khác có options riêng; không dùng `OpenAiChatOptions` với model không thuộc integration tương ứng.

## 11. Kiểm tra và xác thực DTO sau khi convert

Converter chủ yếu parse và ánh xạ cấu trúc. Nó không chứng minh nội dung model trả về đúng với thực tế hoặc hợp lệ theo nghiệp vụ.

Ví dụ thêm Bean Validation:

~~~java
public record SupportTicket(
    @NotBlank String category,
    @NotBlank String priority,
    @NotBlank @Size(max = 500) String summary,
    @NotNull List<@NotBlank String> suggestedActions
) {
}
~~~

Sau khi convert, chạy validator:

~~~java
Set<ConstraintViolation<SupportTicket>> violations =
    validator.validate(ticket);

if (!violations.isEmpty()) {
    throw new ConstraintViolationException(violations);
}
~~~

Tiếp theo, kiểm tra quy tắc domain mà annotation không mô tả được:

- `priority` chỉ nhận một trong các giá trị được phép.
- `category` phải thuộc danh mục nghiệp vụ.
- Danh sách action không được chứa thao tác ngoài quyền hạn.
- Số tiền, số lượng và ngày tháng phải nằm trong miền hợp lệ.
- ID, trạng thái hoặc dữ liệu tham chiếu phải tồn tại trong hệ thống.
- Quan hệ giữa các trường phải nhất quán.

Không tự động lưu DTO hoặc thực hiện side effect chỉ vì converter tạo object thành công. Với hành động quan trọng, hãy đối chiếu dữ liệu nguồn hoặc yêu cầu người dùng xác nhận.

## 12. Thiết kế format instructions và prompt

Format instructions do converter sinh là nền tảng. Prompt nghiệp vụ nên bổ sung các quy tắc về ý nghĩa dữ liệu:

1. Yêu cầu chỉ trả dữ liệu theo cấu trúc được chỉ định.
2. Nêu rõ ý nghĩa từng trường nếu tên trường chưa đủ rõ.
3. Quy định cách biểu diễn thông tin không có trong nguồn, chẳng hạn `null`, danh sách rỗng hoặc enum `UNKNOWN`.
4. Nêu đơn vị và định dạng ngày giờ.
5. Không cho phép model tự tạo ID, số liệu hoặc sự kiện không có trong đầu vào.
6. Nếu một trường cần bằng chứng, yêu cầu trích dẫn đoạn nguồn hoặc vị trí tương ứng trong một trường riêng.
7. Giữ dữ liệu đầu vào tách biệt với chỉ dẫn, nhất là khi nội dung do người dùng cung cấp có thể chứa prompt injection.

Không đưa toàn bộ dữ liệu nhạy cảm vào system message hoặc format instructions mặc định. Chỉ gửi phần dữ liệu cần thiết và áp dụng chính sách log/retention phù hợp.

## 13. Xử lý lỗi trong luồng ChatModel trực tiếp

Các lỗi thường xuất hiện ở những giai đoạn khác nhau:

| Giai đoạn | Hiện tượng | Cách xử lý |
| --- | --- | --- |
| Gọi model | Timeout, rate limit, authentication hoặc provider error | Ánh xạ lỗi, timeout và retry có giới hạn |
| Response | Không có generation hoặc output | Kiểm tra response và metadata trước khi convert |
| Finish reason | `FILTERED` hoặc `TRUNCATED` | Xử lý refusal hoặc kết quả chưa hoàn chỉnh |
| Parse | JSON sai cú pháp, có lời dẫn hoặc code fence | Ghi nhận parse error; chỉ dùng custom converter khi định dạng đó được dự kiến |
| Validation | Thiếu trường, sai enum hoặc sai miền giá trị | Reject, yêu cầu bổ sung dữ liệu hoặc chuyển người kiểm tra |
| Domain | Dữ liệu không khớp hệ thống nguồn | Không thực hiện side effect; đối chiếu nguồn đáng tin cậy |

Không retry parse error vô hạn. Có thể thực hiện một lần sửa prompt có kiểm soát nếu lỗi định dạng có thể khắc phục, nhưng cần giới hạn số lần, chi phí và thời gian. Không tự động lặp lại refusal để tìm cách vượt qua bộ lọc an toàn.

## 14. Structured output và streaming

`BeanOutputConverter.convert(String)` cần toàn bộ chuỗi đầu ra. Khi dùng `ChatModel.stream(prompt)`, mỗi chunk chỉ là một phần của response và có thể chưa tạo thành JSON hợp lệ.

Nếu cần DTO:

- Ưu tiên lời gọi đồng bộ `chatModel.call(prompt)` để nhận response hoàn chỉnh.
- Nếu nghiệp vụ bắt buộc streaming, thu thập các phần text cần thiết, đợi luồng hoàn tất bình thường rồi mới parse toàn bộ chuỗi.
- Nếu stream bị hủy hoặc lỗi giữa chừng, không parse phần JSON chưa hoàn chỉnh như kết quả thành công.
- Không hiển thị chunk từng phần như DTO đã được xác thực.

Streaming giúp giao diện nhận văn bản sớm; nó không tự tạo một object có cấu trúc hoàn chỉnh trước khi model kết thúc.

## 15. Kiểm thử structured output với ChatModel

Nên tách kiểm thử converter, prompt construction, adapter và provider thật:

| Loại test | Nội dung |
| --- | --- |
| Converter unit test | JSON hợp lệ, thiếu trường, sai kiểu, code fence và dữ liệu rỗng |
| Prompt test | Có format instructions, dữ liệu đầu vào và system message đúng |
| Service test | Mock ChatModel, trả ChatResponse giả và kiểm tra luồng convert/validate |
| Validation test | Enum không hợp lệ, chuỗi quá dài, trường null và quy tắc domain |
| Provider contract test | Model hỗ trợ JSON Schema, options và giới hạn schema cần thiết |
| Evaluation test | Chất lượng trích xuất trên bộ dữ liệu đại diện và nhiều lần chạy |

Ví dụ kiểm tra converter mà không gọi model:

~~~java
@Test
void convertsValidTicketJson() {
    BeanOutputConverter<SupportTicket> converter =
        new BeanOutputConverter<>(SupportTicket.class);

    String json = """
        {
          "category": "PAYMENT",
          "priority": "HIGH",
          "summary": "Đơn hàng chưa được ghi nhận thanh toán.",
          "suggestedActions": ["Kiểm tra giao dịch ORD-2048"]
        }
        """;

    SupportTicket ticket = converter.convert(json);

    assertThat(ticket.category()).isEqualTo("PAYMENT");
    assertThat(ticket.priority()).isEqualTo("HIGH");
    assertThat(ticket.suggestedActions()).hasSize(1);
}
~~~

Unit test nên kiểm tra schema và quy tắc, không yêu cầu model thật trả về chính xác cùng một JSON trong mọi lần chạy. Evaluation test cần chấm độ chính xác của từng trường, tỷ lệ parse thành công, tỷ lệ validation pass và số lần cần con người sửa.

## 16. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Khắc phục |
| --- | --- | --- |
| Model trả văn bản tự do thay vì JSON | Chưa chèn `converter.getFormat()` hoặc prompt chưa rõ | Chèn format instructions và mô tả nhiệm vụ |
| `convert()` ném lỗi parse | JSON sai, bị bọc lời dẫn hoặc code fence | Kiểm tra raw output; dùng custom converter nếu wrapper là định dạng đã dự kiến |
| DTO có trường null hoặc thiếu | Model không biết dữ liệu hoặc không tuân thủ schema | Quy định cách biểu diễn giá trị chưa biết và validate |
| Generic list không convert đúng | Chỉ truyền `List.class`, mất kiểu phần tử | Dùng `ParameterizedTypeReference` |
| Native schema bị provider từ chối | Schema dùng keyword không được hỗ trợ | Kiểm tra subset JSON Schema và model đích |
| Convert thành công nhưng dữ liệu sai | Parse chỉ xác nhận cấu trúc | Chạy Bean Validation và domain validation |
| Parse chunk streaming thất bại | Chunk chưa phải response hoàn chỉnh | Đợi stream hoàn tất rồi mới convert |
| Response bị từ chối nhưng vẫn cố convert | Không kiểm tra finish reason | Phân loại response trước khi gọi converter |

## 17. Quy trình thực hiện trong ứng dụng

Khi dùng structured output với ChatModel trực tiếp, hãy theo trình tự:

1. Định nghĩa record hoặc DTO thể hiện đúng cấu trúc cần nhận.
2. Tạo `BeanOutputConverter` hoặc converter phù hợp.
3. Chèn `getFormat()` vào `PromptTemplate` cùng dữ liệu đầu vào.
4. Tạo `Prompt` với system/user message và options cần thiết.
5. Gọi `ChatModel.call(prompt)` để lấy `ChatResponse`.
6. Kiểm tra generation, finish reason và nội dung assistant.
7. Gọi `convert()` trên nội dung hoàn chỉnh.
8. Chạy Bean Validation và quy tắc domain.
9. Chỉ chuyển DTO đã hợp lệ sang bước nghiệp vụ tiếp theo.
10. Ghi nhận model, usage, lỗi và tỷ lệ parse/validation mà không làm lộ dữ liệu nhạy cảm.

Với cách này, ứng dụng tận dụng được abstraction chung của Spring AI nhưng vẫn kiểm soát trực tiếp prompt, options và response. Khi cần ràng buộc cấu trúc mạnh hơn, có thể kết hợp converter với native JSON Schema của provider được hỗ trợ.

## 18. Tài liệu tham khảo

- [Spring AI Reference — Structured Output](https://docs.spring.io/spring-ai/reference/api/structured-output.html): khái niệm structured output, best-effort và giới hạn streaming.
- [Spring AI Reference — Output Converters](https://docs.spring.io/spring-ai/reference/api/structured-output/converters.html): `StructuredOutputConverter`, `BeanOutputConverter`, `MapOutputConverter`, `ListOutputConverter` và cách dùng trực tiếp với `ChatModel`.
- [Spring AI Reference — Provider-Native Structured Output](https://docs.spring.io/spring-ai/reference/api/structured-output/native.html): ràng buộc schema ở tầng provider và các integration được hỗ trợ.
- [Spring AI Reference — OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html): JSON mode, JSON Schema và `OpenAiChatOptions`.
- [Spring AI Reference — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html): `Prompt`, `ChatModel`, `ChatResponse` và runtime options.

Ví dụ trong bài dựa trên Spring AI 2.1.0. Khi dùng phiên bản khác, hãy đối chiếu Javadoc và tài liệu provider tương ứng vì package, builder và khả năng JSON Schema có thể thay đổi.
