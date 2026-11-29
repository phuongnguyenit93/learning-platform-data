# ChatClient

## Khởi tạo yêu cầu bằng prompt và bổ sung system, user, messages

`ChatClient` là API fluent của Spring AI để tạo một yêu cầu hội thoại và gửi yêu cầu đó đến `ChatModel`. Một request có thể chứa chỉ dẫn hệ thống (`system`), nội dung người dùng (`user`) hoặc một danh sách message theo thứ tự hội thoại (`messages`). Việc chọn cách khởi tạo phù hợp giúp ứng dụng giữ rõ vai trò của từng phần nội dung, tái sử dụng lịch sử hội thoại có kiểm soát và đọc kết quả theo mức chi tiết cần thiết.

Luồng cơ bản gồm ba bước: tạo request, bổ sung nội dung hội thoại và chọn cách thực thi. `.call()` thực hiện lời gọi đồng bộ; sau đó `.content()` lấy văn bản thuận tiện hoặc `.chatResponse()` trả về đối tượng phản hồi đầy đủ.

```mermaid
flowchart TD
    A[Application service] --> B[chatClient.prompt]
    B --> C[Thêm system instructions]
    C --> D[Thêm user request]
    D --> E{Có lịch sử hoặc nhiều message?}
    E -->|Có| F[Bổ sung danh sách messages theo thứ tự]
    E -->|Không| G[Request đơn giản]
    F --> H[call]
    G --> H
    H --> I[Model / provider]
    I --> J[ChatResponse]
    J --> K[content hoặc chatResponse]
```

### 1. Khởi tạo ChatClient trong Spring Boot

Khi provider starter và cấu hình Spring AI hợp lệ, auto-configuration thường cung cấp `ChatModel` cùng `ChatClient.Builder`. Ứng dụng có thể tạo một bean `ChatClient` để inject vào service:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiClientConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder.build();
    }
}
```

`ChatClient.Builder` được cấu hình từ model mặc định do provider integration cung cấp. Nếu ứng dụng có nhiều provider hoặc nhiều model, hãy tạo client tương ứng và đặt tên bean rõ ràng, sau đó inject bằng `@Qualifier`. Đừng dựa vào bean mặc định khi có nhiều `ChatModel` cùng kiểu.

Một cách tạo client trực tiếp khác là `ChatClient.create(chatModel)` khi đã có một `ChatModel` cụ thể. Cách này hữu ích trong cấu hình thủ công hoặc khi tạo client cho một model đã chọn. Trong ứng dụng Spring, constructor injection và bean configuration thường giúp quản lý vòng đời, cấu hình và kiểm thử dễ hơn.

### 2. Tạo request đơn giản bằng user message

Với tác vụ chỉ cần gửi câu hỏi, có thể khởi tạo request và thêm user message:

```java
String answer = chatClient.prompt()
    .user("Spring AI ChatClient dùng để làm gì?")
    .call()
    .content();
```

Các thành phần có ý nghĩa như sau:

- `prompt()` tạo một request spec mới cho lần gọi.
- `user(...)` thêm nội dung do người dùng cung cấp.
- `call()` gửi request đồng bộ đến model.
- `content()` lấy phần văn bản đầu ra thuận tiện cho trường hợp chỉ cần câu trả lời.

Đây là cách ngắn gọn cho một câu hỏi đơn lẻ. Trong ứng dụng thực tế, nội dung user message thường đến từ DTO đã được kiểm tra, giới hạn độ dài và phân quyền ở tầng controller/application service.

### 3. Bổ sung system instructions

System message chứa chỉ dẫn do ứng dụng kiểm soát, chẳng hạn vai trò, phong cách trả lời, phạm vi nhiệm vụ và cách xử lý khi thiếu dữ liệu. User message chứa yêu cầu cụ thể của lần gọi.

```java
String answer = chatClient.prompt()
    .system("""
        Bạn là trợ lý kỹ thuật cho người mới học Spring.
        Trả lời bằng tiếng Việt, giải thích theo từng bước.
        Nếu thiếu thông tin để kết luận, hãy nói rõ giới hạn.
        """)
    .user("Giải thích dependency injection bằng một ví dụ Java.")
    .call()
    .content();
```

System instructions thường ổn định hơn giữa các request và nên được định nghĩa trong cấu hình hoặc service. User content thay đổi theo người dùng và phải được xem là dữ liệu không đáng tin cậy. Không đưa API key, secret hoặc quy tắc phân quyền nhạy cảm vào prompt với kỳ vọng mô hình sẽ bảo vệ chúng; quyền truy cập phải được kiểm tra bằng code phía server.

Có thể dùng lambda để tạo system message từ template có biến:

```java
String answer = chatClient.prompt()
    .system(system -> system.text("""
        Bạn là trợ lý của bộ phận {department}.
        Chỉ trả lời về phạm vi {topic}.
        """)
        .param("department", department)
        .param("topic", allowedTopic))
    .user(question)
    .call()
    .content();
```

Các biến system template cần được kiểm tra trước khi render. Giá trị như `department` và `allowedTopic` nên đến từ cấu hình đáng tin cậy của ứng dụng, không lấy nguyên trạng từ request nếu chúng quyết định phạm vi hoặc vai trò của trợ lý.

### 4. Truyền user message bằng template và tham số

Khi nội dung có biến động, lambda của `.user(...)` cho phép định nghĩa template và bind tham số bằng `.param(...)`:

```java
String answer = chatClient.prompt()
    .system("Bạn là trợ lý hỗ trợ khách hàng. Không tự suy đoán trạng thái đơn hàng.")
    .user(user -> user.text("""
        Khách hàng: {customerName}
        Câu hỏi: {question}
        Mã đơn hàng: {orderId}
        """)
        .param("customerName", customerName)
        .param("question", question)
        .param("orderId", orderId))
    .call()
    .content();
```

Template giúp giữ cấu trúc prompt ổn định, còn các giá trị được truyền riêng theo từng request. Trước khi gọi, ứng dụng cần kiểm tra biến bắt buộc không null hoặc blank, giới hạn độ dài và xác thực quyền xem đơn hàng. `.param(...)` chỉ cung cấp giá trị cho template; nó không thay thế Bean Validation hoặc kiểm tra nghiệp vụ.

Nếu một giá trị là tùy chọn, hãy quyết định rõ cách biểu diễn: bỏ phần đó khỏi prompt hoặc truyền một câu báo thiếu dữ liệu đã định nghĩa. Không dùng một giá trị giả như `DELIVERED` làm mặc định cho trạng thái đơn hàng chưa được truy xuất.

### 5. Dùng nhiều message để biểu diễn hội thoại

Khi cần gửi lịch sử hội thoại hoặc nhiều phần nội dung có vai trò khác nhau, dùng `.messages(...)`. Mỗi message mang một vai trò:

| Kiểu message | Vai trò trong request |
| --- | --- |
| `SystemMessage` | Chỉ dẫn do ứng dụng đặt |
| `UserMessage` | Câu hỏi hoặc dữ liệu người dùng cung cấp |
| `AssistantMessage` | Phản hồi assistant trước đó trong lịch sử |
| `ToolResponseMessage` | Kết quả của công cụ được đưa lại vào hội thoại |

Ví dụ hội thoại nhiều lượt:

```java
import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;

List<Message> conversation = List.of(
    new SystemMessage("Bạn là trợ lý Java. Trả lời ngắn gọn bằng tiếng Việt."),
    new UserMessage("Interface trong Java là gì?"),
    new AssistantMessage("Interface định nghĩa một hợp đồng mà class có thể triển khai."),
    new UserMessage("Cho tôi một ví dụ có phương thức default.")
);

String answer = chatClient.prompt()
    .messages(conversation)
    .call()
    .content();
```

Danh sách được truyền theo thứ tự hội thoại: chỉ dẫn, câu hỏi trước, câu trả lời trước và câu hỏi hiện tại. Assistant message trong ví dụ là lịch sử đã có; không phải chỉ dẫn mới. Khi lưu và tải lại hội thoại, cần gắn lịch sử với đúng user/session, giới hạn số lượt và loại bỏ dữ liệu không còn liên quan.

Không nên thêm một `SystemMessage` mới vào mọi lượt mà không hiểu cách ứng dụng đang xây dựng danh sách message. Hãy giữ một system instruction nhất quán ở vị trí phù hợp và tránh tạo nhiều chỉ dẫn mâu thuẫn nhau.

### 6. Phân biệt messages với system() và user()

`system(...)` và `user(...)` thuận tiện khi request chỉ cần một chỉ dẫn và một câu hỏi. `.messages(...)` phù hợp khi ứng dụng cần tự cung cấp cả chuỗi message, đặc biệt là lịch sử hội thoại.

| Cách khởi tạo | Khi nên dùng | Lưu ý |
| --- | --- | --- |
| `.prompt().user(...)` | Câu hỏi đơn giản | Không có chỉ dẫn hệ thống riêng trong request nếu không cấu hình mặc định |
| `.prompt().system(...).user(...)` | Một lần gọi có vai trò và câu hỏi rõ ràng | Phù hợp với phần lớn endpoint chat |
| `.prompt().messages(list)` | Hội thoại nhiều lượt hoặc nhiều loại message | Ứng dụng chịu trách nhiệm chuẩn bị đúng thứ tự và lịch sử |
| `.prompt(promptObject)` | Đã tạo sẵn `Prompt` ở một tầng khác | Có thể tái sử dụng logic xây dựng prompt cấp thấp |

Không nên trộn nhiều cách thêm message một cách tùy tiện. Nếu vừa dùng `.messages(...)` vừa gọi `.system(...)`/`.user(...)`, cần kiểm tra thứ tự và nội dung thực tế của prompt được tạo ra theo API của phiên bản đang dùng. Một request nên có cấu trúc rõ ràng và tránh lặp lại câu hỏi hoặc chỉ dẫn.

### 7. Tái sử dụng Prompt đã tạo sẵn

Khi một tầng khác đã xây dựng `Prompt`, `ChatClient` có thể nhận prompt đó:

```java
Prompt prompt = new Prompt(List.of(
    new SystemMessage("Bạn là trợ lý kỹ thuật."),
    new UserMessage("Phân biệt List và Set trong Java.")
));

String answer = chatClient.prompt(prompt)
    .call()
    .content();
```

Cách này hữu ích khi prompt được tạo bởi một component chuyên trách như prompt factory, lớp orchestration hoặc tầng retrieval. Nó cho phép tách logic chuẩn bị message khỏi logic thực thi request.

`Prompt` có thể chứa các tùy chọn model cùng với danh sách message. Khi tái sử dụng prompt, cần kiểm tra options phù hợp với model mà `ChatClient` đang dùng. Nếu ứng dụng chuyển provider, một số options riêng có thể không tương thích hoặc có cách diễn giải khác.

### 8. Chọn content hay ChatResponse

Sau `.call()`, có thể chọn cách lấy kết quả tùy nhu cầu:

```java
// Khi chỉ cần văn bản trả lời.
String content = chatClient.prompt()
    .system("Trả lời bằng tiếng Việt.")
    .user("ChatClient là gì?")
    .call()
    .content();

// Khi cần response đầy đủ và metadata.
ChatResponse response = chatClient.prompt()
    .system("Trả lời bằng tiếng Việt.")
    .user("ChatClient là gì?")
    .call()
    .chatResponse();
```

`content()` phù hợp cho trường hợp đơn giản chỉ cần văn bản. `chatResponse()` trả về `ChatResponse` để ứng dụng có thể đọc generation, metadata, usage hoặc thông tin kết thúc tùy provider. Nếu cần nhiều generation hoặc tool call, hãy kiểm tra cấu trúc response thay vì giả định nội dung luôn là một chuỗi hoàn chỉnh.

Không nên ghi toàn bộ prompt và response vào log mặc định. Chỉ ghi metadata vận hành cần thiết như correlation ID, provider/model, thời gian, trạng thái và token usage khi có; bảo vệ dữ liệu cá nhân và nội dung nghiệp vụ nhạy cảm.

### 9. Quản lý lịch sử hội thoại an toàn

Một request nhiều message có thể giúp model hiểu ngữ cảnh, nhưng lịch sử dài sẽ tăng chi phí token và có thể chứa dữ liệu không còn liên quan. Ứng dụng nên:

1. Lưu lịch sử theo định danh người dùng và conversation/session.
2. Xác thực quyền trước khi tải lịch sử.
3. Chỉ lấy các lượt cần thiết cho câu hỏi hiện tại.
4. Giới hạn số message và tổng kích thước prompt.
5. Giữ vai trò message chính xác khi tái tạo hội thoại.
6. Không coi nội dung assistant cũ là sự thật đã được xác minh; kiểm tra lại dữ kiện quan trọng từ nguồn có thẩm quyền.

Nếu ứng dụng dùng memory/advisor của Spring AI để tự động bổ sung lịch sử, hãy hiểu rõ advisor nào đang chạy và message nào được thêm vào request. Tránh vừa tự truyền toàn bộ lịch sử qua `.messages(...)` vừa bật cơ chế memory tự bổ sung cùng một lịch sử, vì có thể gây trùng lặp hoặc vượt context window.

### 10. Lỗi thường gặp khi tạo request

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Model không nhận system instruction như mong đợi | System message bị thiếu, lặp hoặc xung đột | Kiểm tra danh sách message và cấu hình mặc định của client |
| Câu hỏi xuất hiện hai lần | Vừa truyền user qua `.messages(...)` vừa gọi `.user(...)` | Chọn một cách dựng request và kiểm tra prompt cuối |
| Câu trả lời không hiểu ngữ cảnh trước | Thiếu assistant/user message trong lịch sử hoặc sai thứ tự | Tái tạo đủ lượt theo thứ tự hội thoại |
| Nội dung bị cắt hoặc prompt quá lớn | Lịch sử và dữ liệu tham chiếu vượt giới hạn context | Giới hạn lịch sử, rút gọn ngữ cảnh theo chính sách |
| Biến template không được thay | Sai tên placeholder hoặc thiếu `.param(...)` | Kiểm tra hợp đồng biến trước khi gọi |
| Lỗi injection hoặc dữ liệu lộ qua prompt | Nội dung bên ngoài bị đưa vào như chỉ dẫn hoặc truy xuất không phân quyền | Tách vai trò, lọc dữ liệu và enforce quyền ở server |
| Không đọc được metadata | Dùng `.content()` trong khi cần response đầy đủ | Dùng `.chatResponse()` và kiểm tra metadata được provider hỗ trợ |

### 11. Ví dụ service hoàn chỉnh

Ví dụ sau kết hợp system instruction, user template và constructor injection. DTO cần được validate trước khi gọi service:

```java
public record QuestionRequest(String question, String audience) {}

@Service
public class LearningAssistant {

    private final ChatClient chatClient;

    public LearningAssistant(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String answer(QuestionRequest request) {
        return chatClient.prompt()
            .system("""
                Bạn là trợ lý giảng dạy Java.
                Giải thích chính xác, có ví dụ ngắn.
                Nếu không chắc chắn, hãy nêu rõ giới hạn.
                """)
            .user(user -> user.text("""
                Đối tượng học: {audience}
                Câu hỏi: {question}
                Hãy giải thích phù hợp với trình độ người học.
                """)
                .param("audience", request.audience())
                .param("question", request.question()))
            .call()
            .content();
    }
}
```

Service chịu trách nhiệm điều phối request; controller chịu trách nhiệm bind và validate dữ liệu HTTP. Nếu `audience` là trường tùy chọn, hãy chuẩn hóa hoặc áp dụng giá trị mặc định ở application service trước khi truyền vào template. Không để biến bắt buộc bị null hoặc blank.

### 12. Checklist trước khi gọi ChatClient

- [ ] Đã tạo `ChatClient` từ builder hoặc model phù hợp.
- [ ] System instruction mô tả rõ vai trò và giới hạn của ứng dụng.
- [ ] User message chỉ chứa yêu cầu và dữ liệu cần thiết cho lần gọi.
- [ ] Nếu dùng `.messages(...)`, danh sách đúng thứ tự và đúng vai trò.
- [ ] Lịch sử hội thoại được phân quyền, giới hạn và lọc dữ liệu.
- [ ] Biến template đã được kiểm tra và chuẩn hóa.
- [ ] Không đưa secret hoặc dữ liệu ngoài quyền vào prompt.
- [ ] Đã chọn `.content()` hay `.chatResponse()` theo nhu cầu xử lý.
- [ ] Đã có xử lý lỗi provider, timeout và response rỗng.

### Tóm tắt

Khởi tạo request bằng `chatClient.prompt()`, thêm chỉ dẫn ứng dụng qua `.system(...)`, thêm câu hỏi qua `.user(...)` hoặc truyền cả danh sách hội thoại bằng `.messages(...)`. Dùng lambda template và `.param(...)` khi cần bind biến; dùng `prompt(Prompt)` khi một tầng khác đã chuẩn bị sẵn đối tượng prompt. Sau `.call()`, chọn `.content()` cho văn bản đơn giản hoặc `.chatResponse()` khi cần metadata và cấu trúc response. Luôn giữ đúng vai trò, thứ tự message, quyền truy cập lịch sử và validation dữ liệu trước khi gửi đến model.
