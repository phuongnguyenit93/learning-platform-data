# Đầu ra có cấu trúc

## Đầu ra có cấu trúc do nhà cung cấp hỗ trợ trực tiếp

Khi ứng dụng cần đọc một trường, lưu dữ liệu hoặc rẽ nhánh theo kết quả của mô hình, văn bản tự do thường chưa đủ. Ứng dụng cần một đối tượng có kiểu và cấu trúc rõ ràng, chẳng hạn một bản phân loại yêu cầu hỗ trợ gồm `category`, `priority` và `needsHumanReview`.

Spring AI hỗ trợ chuyển phản hồi của model thành kiểu Java qua `.entity(...)`. Ở cách mặc định, Spring AI tạo JSON Schema từ kiểu đích, đưa hướng dẫn định dạng vào prompt rồi phân tích JSON do model trả về. Với **provider-native structured output**, schema được gửi trực tiếp trong request API của nhà cung cấp. Provider và model dùng cơ chế ràng buộc đầu ra của mình để giới hạn phản hồi theo schema thay vì chỉ đọc hướng dẫn trong prompt.

```mermaid
flowchart TD
    A[Định nghĩa Java record và schema] --> B[ChatClient.entity]
    B --> C[useProviderStructuredOutput]
    C --> D[Spring AI chuyển schema vào provider options]
    D --> E[Provider API áp dụng ràng buộc schema]
    E --> F[Model sinh phản hồi có cấu trúc]
    F --> G[Spring AI parse thành Java object]
    G --> H[Ứng dụng validate kiểu và quy tắc nghiệp vụ]
    H --> I[Đưa kết quả vào domain logic]
```

### 1. Phân biệt prompt-based và provider-native

Hai cách đều có thể trả về một đối tượng Java, nhưng cơ chế ràng buộc khác nhau:

| Cách | Cơ chế | Mức bảo đảm |
| --- | --- | --- |
| Structured output mặc định | Schema được chuyển thành chỉ dẫn văn bản trong prompt; sau đó converter parse nội dung trả về | Model được yêu cầu tuân thủ, nhưng có thể trả sai cấu trúc hoặc thêm lời giải thích |
| Provider-native structured output | Schema được gửi trong trường API dành riêng cho structured output/JSON Schema | Provider áp dụng ràng buộc ở tầng request và model runtime; độ hỗ trợ phụ thuộc model và tập schema provider chấp nhận |
| JSON mode | Yêu cầu phản hồi là JSON hợp lệ | Bảo đảm cú pháp JSON theo API, nhưng không nhất thiết bảo đảm các trường, kiểu và quy tắc của schema ứng dụng |

Ví dụ, yêu cầu “trả JSON” không nói rõ `priority` phải thuộc `LOW`, `MEDIUM` hay `HIGH`. JSON mode có thể tạo ra JSON hợp lệ nhưng vẫn có giá trị `priority: "URGENT"`. JSON Schema có thể giới hạn enum này nếu provider hỗ trợ phần schema tương ứng.

Provider-native không thay thế kiểm tra nghiệp vụ. Schema có thể ràng buộc một trường là số nguyên, nhưng không tự xác minh rằng số đó đúng với dữ liệu trong hệ thống. Ứng dụng vẫn phải kiểm tra quyền, tính hợp lệ, nguồn dữ liệu và các quan hệ giữa trường.

### 2. Khai báo kiểu Java làm hợp đồng đầu ra

Bắt đầu bằng một kiểu Java thể hiện chính xác dữ liệu mà phần còn lại của ứng dụng cần. Ví dụ phân loại yêu cầu hỗ trợ:

```java
import java.util.List;

public enum TicketCategory {
    BILLING,
    DELIVERY,
    ACCOUNT,
    TECHNICAL,
    OTHER
}

public enum TicketPriority {
    LOW,
    MEDIUM,
    HIGH
}

public record TicketClassification(
    TicketCategory category,
    TicketPriority priority,
    String summary,
    boolean needsHumanReview,
    List<String> evidenceIds
) {}
```

Record thể hiện tên trường và kiểu dữ liệu rõ ràng. Enum giúp thu hẹp tập giá trị hợp lệ của `category` và `priority`; `boolean` biểu diễn cờ kiểm tra; danh sách `evidenceIds` chứa mã nguồn tham chiếu mà ứng dụng đã cung cấp.

Không thêm trường chỉ vì model có thể tạo ra chúng. Mỗi trường nên phục vụ một quyết định hoặc quy trình cụ thể trong ứng dụng. Tránh đưa các trường như `isAuthorized`, `canRefund` hoặc `approved` vào đầu ra rồi dùng trực tiếp để cấp quyền hoặc phê duyệt giao dịch. Model có thể đề xuất hoặc phân loại; quyền quyết định phải nằm ở logic nghiệp vụ.

### 3. Yêu cầu provider-native qua ChatClient

Với API Spring AI hiện hành, `EntityParamSpec.useProviderStructuredOutput()` bật chế độ structured output do provider hỗ trợ cho lần gọi đó:

```java
TicketClassification result = chatClient.prompt()
    .system("""
        Bạn phân loại yêu cầu hỗ trợ khách hàng.
        Chỉ sử dụng nội dung yêu cầu và mã bằng chứng được cung cấp.
        Nếu chưa đủ căn cứ, đặt needsHumanReview thành true.
        Không tự tạo evidence ID.
        """)
    .user("""
        Phân loại yêu cầu sau:
        Khách hàng chưa nhận được đơn hàng ORD-2048 dù trạng thái
        hiển thị là đã giao. Khách hàng đề nghị kiểm tra lại.

        Mã bằng chứng được phép tham chiếu: [ORDER-2048, DELIVERY-LOG-17]
        """)
    .call()
    .entity(TicketClassification.class,
        spec -> spec.useProviderStructuredOutput());
```

Trong luồng này, Spring AI tạo schema từ `TicketClassification`, sau đó gửi schema tới provider qua options hỗ trợ structured output. Khi provider và model không hỗ trợ native structured output, Spring AI có thể bỏ qua cờ này và quay về cách mặc định dựa trên prompt. Vì vậy, cần xác minh đúng provider, model ID, API version và release Spring AI trước khi dựa vào tính năng native.

`.entity(...)` là thao tác đồng bộ sau `.call()`. Nó trả về đối tượng Java đã parse; nếu chỉ cần kết quả có kiểu thì đây là API tiện dụng hơn việc tự lấy chuỗi JSON rồi parse bằng Jackson.

### 4. Kết hợp ràng buộc provider với validateSchema()

Provider-native và `validateSchema()` giải quyết hai lớp khác nhau:

- `useProviderStructuredOutput()` gửi schema đến provider để ràng buộc định dạng ngay tại API.
- `validateSchema()` kiểm tra dữ liệu sau khi nhận và có thể yêu cầu model sửa phản hồi nếu không đạt schema.

Có thể kết hợp cả hai:

```java
TicketClassification result = chatClient.prompt()
    .user("Phân loại yêu cầu hỗ trợ: Khách hàng không đăng nhập được.")
    .call()
    .entity(TicketClassification.class, spec -> spec
        .useProviderStructuredOutput()
        .validateSchema());
```

Theo cấu hình mặc định của Spring AI 2.1.0, vòng tự sửa schema thử lại tối đa ba lần. Có thể phát sinh thêm request, độ trễ và chi phí. Cần xem xét giới hạn retry của ứng dụng, timeout và loại lỗi; không dùng retry để che lỗi schema không được provider hỗ trợ hoặc request sai.

`validateSchema()` kiểm tra cấu trúc theo schema được sinh ra. Nó không chứng minh nội dung đúng về mặt thực tế. Ví dụ `evidenceIds` có thể là một danh sách chuỗi hợp lệ về kiểu nhưng chứa mã không tồn tại. Ứng dụng phải đối chiếu từng ID với danh sách nguồn thực tế.

### 5. Lấy cả đối tượng đã parse và ChatResponse

`.entity(...)` trả về kiểu đích. Khi cần cả kết quả có cấu trúc lẫn metadata của lần gọi, dùng `.responseEntity(...)`:

```java
import org.springframework.ai.chat.model.ChatResponse;

var response = chatClient.prompt()
    .user("Phân loại yêu cầu: Khách hàng cần cập nhật địa chỉ giao hàng.")
    .call()
    .responseEntity(TicketClassification.class,
        spec -> spec.useProviderStructuredOutput());

TicketClassification classification = response.entity();
ChatResponse rawResponse = response.response();
```

Đối tượng `ChatResponse` cho phép đọc metadata như model và token usage nếu provider trả về. Đây là dữ liệu hữu ích để quan sát chi phí, độ trễ và model đã xử lý request. Metadata có thể không đầy đủ ở mọi provider hoặc mọi chế độ, vì vậy cần xử lý trường hợp thiếu thay vì giả định mọi trường luôn tồn tại.

### 6. JSON mode khác JSON Schema

Một số provider có nhiều chế độ định dạng đầu ra. Cần chọn đúng mức ràng buộc:

| Chế độ | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Text | Văn bản tự do | Một câu giải thích hoặc đoạn tóm tắt |
| JSON mode / `JSON_OBJECT` | JSON hợp lệ về cú pháp | `{ "category": "DELIVERY" }` |
| JSON Schema / `JSON_SCHEMA` | JSON phù hợp với schema được cung cấp | `category` chỉ nhận enum cho phép, `needsHumanReview` phải là boolean |

JSON mode hữu ích khi chỉ cần JSON có thể parse. Khi downstream cần một hợp đồng trường và kiểu ổn định, hãy ưu tiên JSON Schema nếu model/provider hỗ trợ. Cả hai vẫn cần parse và kiểm tra dữ liệu sau khi nhận.

Với OpenAI, Spring AI có các tùy chọn `response-format.type` như `JSON_OBJECT` và `JSON_SCHEMA`; chế độ JSON Schema cần schema đi kèm. Khi dùng API portable `.entity(..., spec -> spec.useProviderStructuredOutput())`, Spring AI sẽ dùng options của model để chuyển schema theo tích hợp provider. Không cấu hình JSON mode riêng rồi giả định rằng nó tự mang theo schema của DTO.

### 7. Khác biệt và điều kiện hỗ trợ theo provider

Native structured output không phải tính năng đồng nhất ở mọi model. Tài liệu Spring AI 2.1.0 liệt kê các tích hợp hỗ trợ, nhưng model cụ thể và tập JSON Schema được chấp nhận vẫn cần được kiểm tra:

| Provider | Cơ chế native | Điểm cần xác minh |
| --- | --- | --- |
| OpenAI | Structured Outputs với JSON Schema; có JSON mode riêng | Model hỗ trợ schema, API và subset JSON Schema; không hỗ trợ top-level array trong native structured output |
| Anthropic Claude | Structured output extension, cấu hình schema qua API | Tài liệu Spring AI 2.1.0 yêu cầu `claude-sonnet-4-6` hoặc mới hơn; object schema cần `additionalProperties: false` |
| Google GenAI | `responseSchema` | Model Gemini cụ thể và các kiểu schema được API chấp nhận |
| Mistral AI | `response_format` với JSON object hoặc JSON Schema | Model và API hỗ trợ JSON Schema |
| Ollama | JSON Schema/format theo model | Khả năng khác nhau theo model local; cần thử với chính model và phiên bản đã cài |

Tài liệu native structured output của Spring AI 2.1.0 cũng mô tả hỗ trợ cho Qxotic jinfer, nơi schema có thể được biên dịch thành grammar. Danh sách provider và model thay đổi theo release; hãy tra tài liệu đúng phiên bản của dự án trước khi bật.

Ví dụ, tài liệu Anthropic hiện hành yêu cầu `claude-sonnet-4-6` trở lên cho JSON Schema output và yêu cầu `additionalProperties: false` cho mọi object trong schema. Điều kiện này minh họa vì sao không thể lấy một schema chung rồi mặc định mọi provider sẽ chấp nhận nguyên trạng.

### 8. Thiết kế schema để tương thích nhiều provider

JSON Schema là một tập tính năng rộng, nhưng provider thường chỉ hỗ trợ một phần. Để tăng khả năng tương thích:

1. Dùng object làm schema gốc khi provider yêu cầu object ở top level.
2. Khai báo rõ các trường cần thiết và kiểu dữ liệu của từng trường.
3. Dùng enum cho tập giá trị hữu hạn.
4. Khai báo required fields theo đúng hợp đồng của provider.
5. Đặt `additionalProperties: false` nếu provider yêu cầu hoặc ứng dụng không chấp nhận trường ngoài schema.
6. Hạn chế schema lồng nhau quá sâu và các cấu trúc phức tạp nếu không cần thiết.
7. Kiểm tra cách biểu diễn nullable/optional theo API của provider.

Một số giới hạn thường gặp trong native schema là `$ref`, mảng lồng sâu, `allOf`/`anyOf`/`oneOf`, regex pattern và kiểu đệ quy. Mức hỗ trợ khác nhau theo provider. Nếu schema phức tạp, cân nhắc làm phẳng cấu trúc, chia tác vụ thành các bước nhỏ hoặc dùng prompt-based conversion khi phù hợp.

Ví dụ OpenAI Structured Outputs không nhận một JSON array ở cấp cao nhất làm response schema. Nếu cần trả nhiều bản ghi, bọc danh sách trong một record:

```java
import java.util.List;

public record TicketBatch(List<TicketClassification> tickets) {}

TicketBatch batch = chatClient.prompt()
    .user("Phân loại ba yêu cầu hỗ trợ được cung cấp.")
    .call()
    .entity(TicketBatch.class,
        spec -> spec.useProviderStructuredOutput());
```

Schema gốc giờ là object có trường `tickets` chứa mảng, phù hợp với yêu cầu top-level object của OpenAI native structured output. Nếu provider khác hỗ trợ top-level array, khả năng đó vẫn cần được kiểm tra theo tài liệu riêng.

### 9. Xử lý refusal, truncation và lỗi parse

Schema không bảo đảm mọi request đều trả về một object sử dụng được. Model có thể từ chối yêu cầu, provider có thể trả lỗi, response có thể bị cắt do giới hạn token hoặc schema có thể bị từ chối trước khi sinh nội dung.

| Tình huống | Biểu hiện | Cách xử lý |
| --- | --- | --- |
| Schema không được hỗ trợ | Provider từ chối request hoặc báo lỗi schema | Đơn giản hóa schema hoặc dùng model/API hỗ trợ |
| Model không hỗ trợ native output | Cờ native không được áp dụng, request rơi về prompt-based | Xác minh capability; không giả định native đã bật |
| Refusal | Model từ chối nội dung yêu cầu | Xử lý như trạng thái nghiệp vụ riêng, không parse như kết quả thành công |
| Output bị cắt | Thiếu phần JSON cuối hoặc lỗi parse | Tăng giới hạn output phù hợp, kiểm tra finish reason và retry có kiểm soát |
| Lỗi deserialize | JSON không ánh xạ được vào kiểu Java | Kiểm tra schema, converter, enum, kiểu số và trường bắt buộc |
| Schema hợp lệ nhưng dữ liệu sai | ID không tồn tại, số ngoài miền hoặc quan hệ trường không hợp lệ | Chạy validation nghiệp vụ sau parse |

Không retry mọi lỗi. Lỗi xác thực, schema sai hoặc model không hỗ trợ thường không được khắc phục bằng việc gửi lại cùng request. Retry cần có số lần giới hạn, backoff và theo dõi chi phí.

### 10. Kiểm tra kiểu Java và quy tắc nghiệp vụ sau parse

Provider-native tập trung vào hình dạng dữ liệu. Ứng dụng cần kiểm tra ít nhất hai lớp sau khi nhận đối tượng:

- **Validation cấu trúc:** trường bắt buộc không null, độ dài chuỗi, miền giá trị số, enum và giới hạn số phần tử.
- **Validation nghiệp vụ:** ID có tồn tại, nguồn có thuộc request, ngày có hợp lệ, trạng thái có phù hợp và người dùng có quyền thực hiện hành động tiếp theo hay không.

Nếu muốn thêm kiểm tra cấu trúc ở tầng Java, có thể dùng Jakarta Bean Validation. Đây là phiên bản có annotation của record ở ví dụ trên:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.util.List;

public record TicketClassification(
    @NotNull TicketCategory category,
    @NotNull TicketPriority priority,
    @NotBlank @Size(max = 500) String summary,
    boolean needsHumanReview,
    @NotNull @Size(max = 10) List<@NotBlank String> evidenceIds
) {}
```

Việc gắn annotation không có nghĩa đối tượng trả về từ `.entity(...)` tự động được validate. Gọi `Validator` hoặc một lớp validation của ứng dụng sau khi parse. Tiếp theo, kiểm tra `evidenceIds` có nằm trong danh sách nguồn đã cung cấp và người dùng có quyền xem những nguồn đó hay không.

Không dùng giá trị model sinh ra làm quyết định phân quyền hoặc phê duyệt tự động. Ví dụ `needsHumanReview = false` chỉ là một kết quả phân loại; ứng dụng vẫn có thể bắt buộc review theo chính sách rủi ro, số tiền hoặc loại yêu cầu.

### 11. Structured output và streaming

Trong Spring AI 2.1.0, `.entity(...)` cần toàn bộ phản hồi để parse thành kiểu Java, vì vậy đây là API dùng với `.call()`. `.stream()` trả về các phần nội dung theo thời gian và không cung cấp đối tượng typed entity theo cách này.

Nếu nghiệp vụ cần streaming, ứng dụng có thể nhận chunk, chờ stream hoàn tất rồi parse/validate kết quả cuối. Không nên parse mỗi chunk riêng như một JSON object hoàn chỉnh, vì ranh giới chunk không nhất thiết trùng với ranh giới JSON. Nếu cần cập nhật giao diện từng phần, có thể hiển thị trạng thái tiến trình và chỉ công bố object có cấu trúc sau khi hoàn tất, parse và validate.

### 12. Phân biệt structured output với tool calling

Tool calling và structured output đều có dữ liệu có cấu trúc, nhưng mục đích khác nhau:

| Structured output | Tool calling |
| --- | --- |
| Trả dữ liệu theo schema để ứng dụng đọc hoặc lưu | Model yêu cầu ứng dụng thực thi một công cụ đã đăng ký |
| Ví dụ: phân loại ticket thành enum và summary | Ví dụ: gọi `lookupOrder(orderId)` |
| Ứng dụng parse và kiểm tra kết quả | Ứng dụng xác thực tên tool, tham số, quyền và thực thi |
| Không tự tạo tác động bên ngoài | Có thể tạo tác động nếu tool cho phép, nên cần kiểm soát quyền và xác nhận |

Không dùng structured output như một cách thay thế cơ chế tool execution. Ngược lại, không nên tạo tool chỉ để nhận một DTO nếu tác vụ thực chất chỉ cần model trả dữ liệu có cấu trúc.

### 13. Kiểm thử native structured output

Kiểm thử nên tách logic ứng dụng khỏi phụ thuộc provider:

| Loại kiểm thử | Nội dung cần xác minh |
| --- | --- |
| Unit test | Validation DTO, kiểm tra enum, giới hạn và quy tắc nghiệp vụ bằng object cố định |
| Context test | Bean `ChatClient` và provider options được cấu hình đúng |
| Provider integration test | Model cụ thể chấp nhận schema, trả output parse được và hỗ trợ các trường yêu cầu |
| Compatibility test | Schema hoạt động với từng provider/model dự kiến trong hệ thống |
| Failure test | Refusal, schema không hỗ trợ, output bị cắt, lỗi parse và timeout được xử lý đúng |
| Cost test | Đo token usage và số lần retry khi bật `validateSchema()` |

Không nên chỉ kiểm tra rằng code gọi `.useProviderStructuredOutput()` rồi kết luận native constraint đã được bật. Cần một integration test với provider/model thật hoặc kiểm tra request/response ở mức adapter để xác nhận schema được gửi qua API. Khi Spring AI không phát hiện `StructuredOutputChatOptions`, cờ native có thể bị bỏ qua và luồng mặc định vẫn hoạt động.

Do nội dung mô hình không tất định, test không nên yêu cầu một câu trả lời văn bản cố định. Hãy kiểm tra schema, trường bắt buộc, enum, miền giá trị, source ID và các quy tắc nghiệp vụ có thể xác minh.

### 14. Checklist trước khi dùng provider-native

- [ ] Đã chọn provider, model ID và API version có hỗ trợ native structured output.
- [ ] Đã xác nhận release Spring AI có `useProviderStructuredOutput()`.
- [ ] Java type thể hiện đúng hợp đồng mà downstream cần.
- [ ] Schema dùng các kiểu và cấu trúc provider hỗ trợ.
- [ ] Đã chọn object gốc nếu provider không nhận top-level array.
- [ ] Đã kiểm tra yêu cầu `required`, nullable và `additionalProperties`.
- [ ] Đã phân biệt JSON mode với JSON Schema.
- [ ] Đã quyết định có cần `validateSchema()` và giới hạn retry không.
- [ ] Đã validate DTO và quy tắc nghiệp vụ sau khi parse.
- [ ] Đã xử lý refusal, truncation, schema error và provider không hỗ trợ.
- [ ] Đã xác minh native constraint bằng kiểm thử với model cụ thể.
- [ ] Không dùng trường do model sinh để tự cấp quyền hoặc phê duyệt giao dịch.

### Tài liệu tham khảo

- [Spring AI 2.1.0 — Provider-Native Structured Output](https://docs.spring.io/spring-ai/reference/api/structured-output/native.html)
- [Spring AI 2.1.0 — Structured Output](https://docs.spring.io/spring-ai/reference/api/structured-output.html)
- [Spring AI 2.1.0 — OpenAI Chat / Structured Outputs](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html)
- [Spring AI 2.1.0 — Anthropic Chat / Structured Output](https://docs.spring.io/spring-ai/reference/api/chat/anthropic-chat.html)
- [Spring AI 2.1.0 — Output Converters](https://docs.spring.io/spring-ai/reference/api/structured-output/converters.html)

### Tóm tắt

Provider-native structured output đưa JSON Schema vào request API để provider và model ràng buộc hình dạng phản hồi. Trong Spring AI, dùng `.entity(Type.class, spec -> spec.useProviderStructuredOutput())`; kết hợp `.validateSchema()` khi cần kiểm tra và tự sửa cấu trúc không hợp lệ. Cơ chế này mạnh hơn việc chỉ ghi “hãy trả JSON” trong prompt, nhưng hỗ trợ schema khác nhau theo provider và model. Sau khi parse thành Java object, ứng dụng vẫn phải validate dữ liệu, quyền và quy tắc nghiệp vụ trước khi sử dụng.
