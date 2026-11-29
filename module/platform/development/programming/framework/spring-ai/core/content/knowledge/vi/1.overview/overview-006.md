# Tổng quan

## Luồng xử lý từ yêu cầu người dùng đến kết quả mô hình

Spring AI Core cung cấp các abstraction để ứng dụng Spring Boot gửi yêu cầu đến mô hình ngôn ngữ và nhận kết quả theo một quy trình thống nhất. Ứng dụng làm việc với các kiểu như `ChatClient`, `ChatModel`, `Prompt` và `ChatResponse`; phần tích hợp provider chịu trách nhiệm chuyển yêu cầu sang định dạng API tương ứng và chuyển phản hồi về các kiểu dữ liệu của Spring AI.

Hiểu luồng này giúp xác định đúng nơi cần kiểm tra dữ liệu đầu vào, xây dựng prompt, cấu hình mô hình, xử lý lỗi và kiểm soát kết quả. Một yêu cầu chat thường đi qua các bước sau:

```mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng
    participant C as Controller
    participant S as Application service
    participant A as Spring AI
    participant P as Provider API
    participant M as Mô hình AI

    U->>C: Gửi câu hỏi
    C->>C: Xác thực và kiểm tra đầu vào
    C->>S: Chuyển yêu cầu hợp lệ
    S->>S: Tạo ngữ cảnh và prompt
    S->>A: Gọi ChatClient hoặc ChatModel
    A->>P: Chuyển prompt và tùy chọn thành request
    P->>M: Gửi request
    M-->>P: Sinh phản hồi
    P-->>A: Trả response từ provider
    A-->>S: ChatResponse hoặc nội dung stream
    S->>S: Kiểm tra, chuyển đổi và ghi nhận metadata
    S-->>C: Kết quả ứng dụng
    C-->>U: Trả HTTP response
```

Sơ đồ thể hiện một lần gọi thông thường. Với streaming, phản hồi được chuyển về thành nhiều phần trong khi mô hình đang sinh nội dung. Với tool calling, quy trình có thể có thêm bước thực thi công cụ và gửi kết quả công cụ trở lại mô hình trước khi có câu trả lời cuối cùng.

### 1. Tiếp nhận và kiểm tra yêu cầu

Người dùng thường gửi yêu cầu qua giao diện web, ứng dụng di động hoặc một API. Controller nhận HTTP request, chuyển dữ liệu thành DTO và kiểm tra các điều kiện của ứng dụng, chẳng hạn:

- Nội dung câu hỏi có tồn tại, có độ dài phù hợp và đúng định dạng hay không.
- Người gọi có quyền sử dụng chức năng và dữ liệu liên quan hay không.
- Người dùng còn hạn mức gọi mô hình hay không.
- Yêu cầu có chứa tệp, hình ảnh hoặc dữ liệu bổ sung cần xử lý hay không.

Không nên chuyển nguyên trạng mọi dữ liệu từ HTTP request vào prompt. Application service cần xác định phần nào là câu hỏi, phần nào là ngữ cảnh được phép sử dụng và phần nào phải loại bỏ hoặc chuẩn hóa. Việc xác thực người dùng và phân quyền dữ liệu phải được thực hiện ở ứng dụng; không giao trách nhiệm đó cho mô hình.

Ví dụ DTO đơn giản:

```java
public record ChatRequest(String message) {}

public record ChatReply(String answer) {}
```

Trong ứng dụng thực tế, có thể kết hợp Bean Validation để từ chối câu hỏi rỗng hoặc quá dài trước khi gọi dịch vụ AI. Cách này tiết kiệm lượt gọi và giúp API trả lỗi đầu vào nhất quán.

### 2. Chuẩn bị ngữ cảnh và xây dựng prompt

Sau khi xác thực yêu cầu, application service chuẩn bị thông tin mà mô hình cần để trả lời. Ngữ cảnh có thể gồm lịch sử hội thoại, dữ liệu nghiệp vụ đã được phân quyền, kết quả tìm kiếm hoặc các quy tắc định dạng đầu ra. Chỉ đưa vào prompt lượng thông tin cần thiết cho tác vụ.

Trong Spring AI, `Prompt` biểu diễn đầu vào gửi đến mô hình. Một prompt hội thoại được tạo từ danh sách `Message` và có thể mang các tùy chọn dành cho lần sinh nội dung. Các loại message phổ biến gồm:

| Loại message | Vai trò trong hội thoại |
| --- | --- |
| `SystemMessage` | Đặt vai trò, mục tiêu, quy tắc và giới hạn cho mô hình. |
| `UserMessage` | Chứa yêu cầu hoặc dữ liệu do người dùng cung cấp. |
| `AssistantMessage` | Đại diện nội dung mà mô hình đã trả lời; cũng có thể mang yêu cầu gọi công cụ. |
| `ToolResponseMessage` | Chứa kết quả trả về từ công cụ đã được thực thi. |

Prompt template giúp tách cấu trúc chỉ dẫn khỏi dữ liệu thay đổi theo từng yêu cầu. Ví dụ, mẫu “Giải thích `{concept}` cho người mới học bằng một ví dụ Java” có thể được điền biến `concept` bằng nội dung của yêu cầu hiện tại. Khi dùng template, cần xử lý biến thiếu, giới hạn độ dài và mã hóa hoặc phân tách rõ dữ liệu không đáng tin cậy.

Ví dụ tạo prompt ở mức `ChatModel`:

```java
Prompt prompt = new Prompt(List.of(
    new SystemMessage("Bạn là trợ lý kỹ thuật. Trả lời bằng tiếng Việt, rõ ràng và có ví dụ."),
    new UserMessage(question)
));
```

Ngoài message, tùy chọn mô hình có thể điều khiển model được chọn, độ ngẫu nhiên khi sinh nội dung, giới hạn token đầu ra hoặc các tham số riêng của provider. Tên và phạm vi hỗ trợ của một số tùy chọn phụ thuộc provider, vì vậy cần đối chiếu cấu hình với model đang dùng.

Prompt là ranh giới quan trọng giữa dữ liệu của ứng dụng và chỉ dẫn gửi đến mô hình. Nội dung người dùng hoặc tài liệu truy xuất được phải được xem là dữ liệu không đáng tin cậy. Không ghép chúng vào phần chỉ dẫn hệ thống theo cách khiến chúng có thể ghi đè quy tắc của ứng dụng.

### 3. Gọi mô hình qua ChatClient hoặc ChatModel

Spring AI cung cấp hai mức API thường dùng:

| API | Trách nhiệm | Khi nên dùng |
| --- | --- | --- |
| `ChatClient` | API fluent cấp cao để tạo prompt, gọi mô hình, lấy nội dung, chuyển đổi đầu ra hoặc stream kết quả. | Phần lớn luồng xử lý trong application service. |
| `ChatModel` | Abstraction cấp thấp nhận `Prompt` và trả `ChatResponse`; hỗ trợ gọi thông thường và streaming. | Khi cần kiểm soát trực tiếp đối tượng prompt, response hoặc tích hợp logic ở mức model. |

`ChatClient` thường được tạo từ `ChatClient.Builder` do Spring Boot auto-configuration cung cấp khi dependency và cấu hình provider phù hợp đã có. Có thể tạo bean dùng chung:

```java
@Configuration
public class AiConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder.build();
    }
}
```

Controller hoặc service có thể nhận `ChatClient` qua constructor injection. Ví dụ endpoint đồng bộ:

```java
@RestController
@RequestMapping("/api/chat")
public class ChatController {

    private final ChatClient chatClient;

    public ChatController(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    @PostMapping
    public ChatReply chat(@RequestBody ChatRequest request) {
        String answer = chatClient.prompt()
            .system("Bạn là trợ lý kỹ thuật, trả lời ngắn gọn bằng tiếng Việt.")
            .user(request.message())
            .call()
            .content();

        return new ChatReply(answer);
    }
}
```

Chuỗi `.prompt()`, `.system()` và `.user()` mô tả đầu vào. `.call()` thực hiện lần gọi đồng bộ; `.content()` lấy nội dung văn bản của phản hồi. Ứng dụng vẫn cần xác thực request, xử lý trường hợp nội dung rỗng và chuyển các lỗi từ tầng AI thành lỗi API phù hợp.

Ở mức thấp hơn, `ChatModel` nhận `Prompt` và trả `ChatResponse`:

```java
ChatResponse response = chatModel.call(prompt);
String answer = response.getResult().getOutput().getText();
```

`ChatClient` thường giúp mã ứng dụng dễ đọc hơn. `ChatModel` hữu ích khi cần quan sát hoặc xử lý trực tiếp cấu trúc response. Cả hai đều dựa trên abstraction của Spring AI nên application service có thể giữ logic nghiệp vụ tương đối độc lập với provider cụ thể.

### 4. Spring AI chuyển yêu cầu đến provider

Khi nhận prompt, triển khai `ChatModel` của provider chuyển các message và tùy chọn thành request theo API mà nhà cung cấp hỗ trợ. Thành phần tích hợp thực hiện giao tiếp mạng, áp dụng thông tin xác thực và ánh xạ dữ liệu phản hồi về kiểu của Spring AI.

Ở bước này, các cấu hình thường ảnh hưởng trực tiếp đến kết quả và vận hành gồm:

- **Provider và model:** xác định dịch vụ AI và model cụ thể sẽ xử lý yêu cầu.
- **Thông tin xác thực:** API key hoặc thông tin kết nối được cung cấp qua cấu hình an toàn ở phía server.
- **Tham số sinh nội dung:** temperature, giới hạn token, top-p và các tùy chọn được provider hỗ trợ.
- **Kết nối:** timeout, proxy, giới hạn tốc độ và chính sách retry.

Application service nên phụ thuộc vào abstraction của Spring AI thay vì tự xây dựng HTTP request riêng cho từng provider. Khi đổi provider, phần cấu hình và một số tùy chọn có thể phải thay đổi, nhưng luồng nghiệp vụ có thể giữ nguyên nếu các khả năng cần dùng đều được hỗ trợ.

Không đưa API key vào mã nguồn, prompt, response trả cho trình duyệt hoặc log. Chỉ server được phép gọi provider bằng thông tin xác thực đã cấu hình.

### 5. Mô hình sinh nội dung và trả phản hồi

Provider gửi request đến model. Mô hình xử lý các message, ngữ cảnh và tham số sinh nội dung để tạo một hoặc nhiều kết quả. Kết quả có thể là văn bản, yêu cầu gọi công cụ hoặc dữ liệu đa phương thức tùy model và khả năng của provider.

Provider chuyển phản hồi từ API của mình thành `ChatResponse`. Trong mô hình đối tượng của Spring AI:

- `ChatResponse` đại diện phản hồi tổng thể và chứa các `Generation` cùng metadata.
- `Generation` đại diện một phương án sinh nội dung.
- `AssistantMessage` chứa nội dung do assistant tạo ra và có thể chứa thông tin tool call.
- Metadata có thể cung cấp thông tin về model, trạng thái kết thúc, mức sử dụng token hoặc dữ liệu bổ sung do provider trả về.

Với trường hợp đơn giản, ứng dụng lấy nội dung từ generation đầu tiên. Khi cần kiểm soát chi tiết hơn, hãy đọc metadata và kiểm tra số lượng kết quả, trạng thái kết thúc cũng như loại nội dung thay vì giả định mọi phản hồi đều là một chuỗi văn bản hoàn chỉnh.

Một số model có thể yêu cầu gọi công cụ. Khi đó, assistant trả về thông tin công cụ cần chạy; ứng dụng hoặc cơ chế tool calling đã đăng ký thực thi công cụ với quyền hạn phù hợp, đưa kết quả vào hội thoại rồi tiếp tục gọi mô hình. Không được thực thi tên công cụ hoặc tham số tùy ý mà không kiểm tra quyền, kiểu dữ liệu và phạm vi thao tác.

### 6. Chuyển đổi và trả kết quả cho người dùng

Sau khi nhận response, application service quyết định cách sử dụng kết quả. Các bước xử lý thường gồm:

1. Kiểm tra phản hồi có kết quả và nội dung hợp lệ hay không.
2. Chuyển nội dung thành DTO hoặc kiểu dữ liệu mà API công bố.
3. Kiểm tra các ràng buộc nghiệp vụ, quyền truy cập và dữ liệu nhạy cảm.
4. Ghi nhận metadata vận hành cần thiết, sau đó trả response cho controller.

Với câu trả lời văn bản, `ChatClient` có thể trả trực tiếp nội dung qua `.call().content()`. Nếu ứng dụng cần dữ liệu có cấu trúc, có thể yêu cầu chuyển đổi sang kiểu Java:

```java
public record StudyPlan(String summary, List<String> steps) {}

StudyPlan plan = chatClient.prompt()
    .user("Tạo kế hoạch học Spring AI trong 5 bước.")
    .call()
    .entity(StudyPlan.class);
```

Chuyển đổi sang `StudyPlan` giúp ứng dụng làm việc với dữ liệu có kiểu, nhưng không chứng minh nội dung do mô hình sinh ra là đúng. Hãy kiểm tra trường bắt buộc, miền giá trị, độ dài và quy tắc nghiệp vụ trước khi sử dụng hoặc lưu kết quả. Cần xử lý riêng lỗi khi đầu ra không thể chuyển đổi theo kiểu mong đợi.

### 7. Streaming khi cần hiển thị kết quả từng phần

Với lời gọi thông thường, ứng dụng thường chờ provider hoàn tất rồi mới nhận response. Streaming cho phép nhận các phần nội dung trong khi mô hình đang sinh câu trả lời. `ChatModel` có phương thức `stream(Prompt)` trả về `Flux<ChatResponse>`; ở mức `ChatClient`, có thể lấy các phần văn bản bằng `.stream().content()`.

Ví dụ endpoint streaming với Spring WebFlux:

```java
@GetMapping(value = "/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
public Flux<String> stream(@RequestParam String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content();
}
```

Client có thể hiển thị từng phần khi nhận được. Các phần phát ra không nhất thiết trùng với ranh giới từ hoặc câu; ứng dụng không nên giả định mỗi phần là một token hoàn chỉnh. Cần xử lý trường hợp stream kết thúc do lỗi, bị hủy hoặc không có nội dung. Endpoint cũng cần giới hạn thời gian và tài nguyên để tránh giữ kết nối vô thời hạn.

### 8. Đa phương thức và ngữ cảnh mở rộng

Không phải mọi yêu cầu đều chỉ có văn bản. Một `UserMessage` có thể mang nội dung văn bản cùng media như hình ảnh hoặc dữ liệu khác, tùy abstraction, provider và model được chọn. Ứng dụng cần kiểm tra loại media, kích thước, định dạng và quyền truy cập trước khi gửi. Việc một provider hỗ trợ chat không có nghĩa mọi model của provider đó đều hỗ trợ cùng loại media.

Lịch sử hội thoại và dữ liệu truy xuất cũng là đầu vào của quá trình tạo prompt. Nên chọn đúng các message liên quan, giới hạn tổng kích thước ngữ cảnh và kiểm tra quyền đối với từng tài liệu. Không gửi toàn bộ lịch sử hoặc dữ liệu nội bộ theo mặc định.

### 9. Xử lý lỗi, bảo mật và quan sát

Lỗi có thể phát sinh ở nhiều giai đoạn: request không hợp lệ, thiếu cấu hình provider, xác thực thất bại, timeout, lỗi mạng, giới hạn tốc độ, model không hỗ trợ tùy chọn, response rỗng hoặc đầu ra không chuyển đổi được. Nên phân loại lỗi theo nguyên nhân và ánh xạ sang phản hồi API phù hợp. Không trả stack trace, thông tin xác thực hoặc nội dung nội bộ cho người dùng.

Retry chỉ nên áp dụng cho lỗi tạm thời có thể phục hồi, với số lần giới hạn và backoff. Không retry mọi lỗi đầu vào hoặc lỗi xác thực. Mỗi lần gọi lại có thể phát sinh chi phí và tạo câu trả lời khác, vì vậy cần cân nhắc khi thao tác có tác động đến dữ liệu hoặc hệ thống bên ngoài.

Đối với bảo mật:

- Giữ thông tin xác thực trong secret manager hoặc cấu hình môi trường được bảo vệ.
- Xác thực và phân quyền trước khi truy xuất dữ liệu hoặc thực thi tool.
- Xem prompt từ người dùng và tài liệu truy xuất là dữ liệu không đáng tin cậy; phòng vệ trước prompt injection bằng ranh giới dữ liệu, quyền hạn tối thiểu và kiểm tra ở phía server.
- Giới hạn kích thước đầu vào, số lượt gọi, thời gian xử lý và ngân sách token.
- Không ghi toàn bộ prompt hoặc response chứa dữ liệu cá nhân, bí mật nghiệp vụ vào log nếu không có lý do và biện pháp bảo vệ phù hợp.

Để quan sát vận hành, có thể ghi nhận mã tương quan của request, provider/model, thời gian xử lý, trạng thái thành công hoặc lỗi, lượng token và metadata được provider hỗ trợ. Các số liệu này giúp phân tích độ trễ, chi phí và lỗi mà không cần lưu nội dung nhạy cảm.

### 10. Kết quả mô hình không mang tính tất định

Hai lần gọi cùng một prompt có thể cho câu trả lời khác nhau. Kết quả chịu ảnh hưởng của model, phiên bản model, tham số sinh nội dung, ngữ cảnh và trạng thái dịch vụ của provider. Temperature thấp có thể giảm mức biến thiên nhưng không đảm bảo mọi lần chạy tạo ra văn bản giống hệt nhau.

Vì vậy, kiểm thử nên tập trung vào hợp đồng và hành vi mà ứng dụng cần bảo đảm: response có cấu trúc hợp lệ, có đủ trường bắt buộc, tuân thủ giới hạn, xử lý được lỗi và không vượt quyền. Với bài kiểm thử cần so sánh nội dung, nên dùng model giả lập hoặc response cố định để kiểm tra logic ứng dụng; các bài kiểm thử tích hợp với model thật cần tiêu chí chấp nhận linh hoạt và kiểm soát chi phí.

### Tóm tắt luồng xử lý

| Giai đoạn | Thành phần thường tham gia | Kết quả cần có |
| --- | --- | --- |
| Tiếp nhận | Controller, DTO, validation | Yêu cầu hợp lệ và đã được phân quyền |
| Chuẩn bị | Application service, lịch sử hội thoại, dữ liệu truy xuất, prompt template | Prompt gồm message và tùy chọn phù hợp |
| Gọi AI | `ChatClient` hoặc `ChatModel` | Lời gọi đến model qua abstraction Spring AI |
| Tích hợp provider | Provider-specific `ChatModel` và client kết nối | Request được gửi và response được ánh xạ |
| Sinh nội dung | Model AI | Một hoặc nhiều generation, hoặc yêu cầu gọi công cụ |
| Xử lý kết quả | `ChatResponse`, `Generation`, `AssistantMessage`, converter | Nội dung hoặc dữ liệu đã kiểm tra |
| Trả kết quả | Application service, controller | HTTP response hoặc các phần stream |

Khi thiết kế chức năng AI, hãy lần theo các giai đoạn này để xác định dữ liệu nào đi vào prompt, abstraction nào thực hiện lời gọi, metadata nào cần giữ và nơi nào phải kiểm tra kết quả. Cách phân tách đó giúp ứng dụng tận dụng Spring AI Core, thay đổi provider có kiểm soát và xử lý được các đặc tính riêng của mô hình sinh nội dung.
