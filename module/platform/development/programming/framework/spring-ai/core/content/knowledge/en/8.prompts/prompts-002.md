# Tạo Prompt từ chuỗi văn bản

Trong Spring AI, một prompt là dữ liệu đầu vào hướng dẫn mô hình tạo câu trả lời. Với bài toán đơn giản, dữ liệu này có thể bắt đầu từ một chuỗi `String`. Khi ứng dụng cần thêm quy tắc, ngữ cảnh hoặc lịch sử hội thoại, chuỗi văn bản có thể được chuyển thành các `Message` có vai trò riêng rồi đóng gói trong `Prompt`.

Bài học tập trung vào cách tạo `Prompt` từ chuỗi, cách truyền prompt cho `ChatModel`, và cách dùng template để thay dữ liệu tại thời điểm chạy. Các ví dụ dùng API Spring AI 2.1.0. Nếu dự án dùng release train cũ, hãy đối chiếu package và chữ ký constructor với Javadoc của phiên bản đó.

## 1. Từ chuỗi văn bản đến Prompt

`Prompt` là đối tượng Java đại diện cho đầu vào của một lần gọi chat. Nó chứa danh sách `Message` và các tùy chọn chat (`ChatOptions`) nếu có. Mỗi message có nội dung và vai trò, nhờ đó model biết đâu là chỉ dẫn hệ thống, đâu là câu hỏi người dùng, đâu là phản hồi trước đó.

Khi chỉ có một chuỗi văn bản, constructor `Prompt(String contents)` là cách ngắn gọn để tạo prompt. Nội dung chuỗi được dùng làm nội dung của user message.

```java
import org.springframework.ai.chat.prompt.Prompt;

String text = "Giải thích dependency injection trong Spring Boot bằng một ví dụ.";
Prompt prompt = new Prompt(text);
```

Ở đây, `text` là nội dung người dùng muốn hỏi. `Prompt` chuyển chuỗi thành cấu trúc đầu vào mà `ChatModel` hiểu được. Ứng dụng không cần tự tạo JSON hay HTTP request cho provider.

Có thể hình dung luồng chuyển đổi như sau:

```mermaid
flowchart LR
    A[String văn bản] --> B[new Prompt(text)]
    B --> C[Prompt]
    C --> D[ChatModel]
    D --> E[Provider integration]
    E --> F[Model]
    F --> G[ChatResponse]
```

Tạo `Prompt` chỉ chuẩn bị dữ liệu. Model chỉ được gọi khi ứng dụng truyền prompt vào `ChatModel.call(prompt)` hoặc dùng prompt trong một lời gọi `ChatClient` và thực sự yêu cầu kết quả.

## 2. Gọi ChatModel với Prompt tạo từ String

`ChatModel` cung cấp API cấp thấp để gửi `Prompt` và nhận `ChatResponse`. Ví dụ service sau nhận câu hỏi từ tầng nghiệp vụ, tạo prompt từ chuỗi và trả về nội dung model sinh ra:

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.stereotype.Service;

@Service
public class ExplanationService {

    private final ChatModel chatModel;

    public ExplanationService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String explain(String topic) {
        String text = "Giải thích khái niệm sau cho người mới học: " + topic;
        Prompt prompt = new Prompt(text);

        ChatResponse response = chatModel.call(prompt);
        return response.getResult().getOutput().getText();
    }
}
```

Ví dụ này minh họa cách gọi tối thiểu. Trong ứng dụng thật, nên kiểm tra `topic` không rỗng, giới hạn độ dài đầu vào và xử lý trường hợp response hoặc generation không có nội dung trước khi truy cập output.

Nếu chỉ cần chuỗi kết quả và đang sử dụng API cấp cao, `ChatClient` cho phép truyền thẳng chuỗi vào `prompt(String)`:

```java
String answer = chatClient.prompt("Giải thích IoC container trong Spring.")
    .call()
    .content();
```

`chatClient.prompt(String)` khởi tạo fluent API với nội dung user message. Đây là cách viết ngắn hơn khi không cần giữ một đối tượng `Prompt` riêng. Nếu đã tạo `Prompt` bằng API non-fluent, có thể truyền đối tượng đó qua `chatClient.prompt(prompt)`.

## 3. Tạo Prompt từ nhiều Message

Một chuỗi duy nhất phù hợp với câu hỏi độc lập. Khi cần phân biệt chỉ dẫn của ứng dụng và nội dung người dùng, hãy tạo các message riêng.

Spring AI thường dùng các vai trò sau:

| Message | Vai trò | Cách sử dụng |
|---|---|---|
| `SystemMessage` | Chỉ dẫn hệ thống | Định nghĩa nhiệm vụ, phong cách và giới hạn phản hồi |
| `UserMessage` | Nội dung người dùng | Chứa câu hỏi, yêu cầu hoặc dữ liệu cần xử lý |
| `AssistantMessage` | Phản hồi trước đó của model | Duy trì lịch sử hội thoại |
| `ToolResponseMessage` | Kết quả trả về từ công cụ | Đưa kết quả tool call trở lại luồng hội thoại |

Ví dụ tạo prompt có system message và user message:

```java
import java.util.List;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

String systemText = "Bạn là giảng viên Java. Giải thích ngắn gọn, dùng ví dụ và tránh giả định người học đã biết thuật ngữ nâng cao.";
String userText = "Hãy giải thích interface và abstract class.";

Prompt prompt = new Prompt(List.of(
    new SystemMessage(systemText),
    new UserMessage(userText)
));
```

Hai chuỗi được giữ trong hai message khác vai trò. Điều này giúp phân biệt chỉ dẫn do ứng dụng thiết lập với yêu cầu do người dùng gửi. Nếu cần tiếp tục hội thoại nhiều lượt, có thể bổ sung các message assistant và user trước đó theo đúng thứ tự.

Không nên ghép lịch sử hội thoại thành một chuỗi dài có nhãn `USER:` và `ASSISTANT:` nếu ứng dụng có thể biểu diễn chúng bằng message có vai trò tương ứng. Cấu trúc role giúp model và provider hiểu rõ hơn từng phần của cuộc hội thoại.

## 4. Thêm ChatOptions khi tạo Prompt

Ngoài message, `Prompt` có thể mang `ChatOptions` để chỉ định model hoặc các tham số sinh nội dung. Có thể truyền options cùng chuỗi khi tạo prompt:

```java
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.chat.prompt.ChatOptions;

ChatOptions options = ChatOptions.builder()
    .model("MODEL_NAME")
    .temperature(0.2)
    .build();

Prompt prompt = new Prompt(
    "Trả lời câu hỏi sau bằng một đoạn văn ngắn: Spring Bean là gì?",
    options
);
```

Đây là ví dụ về ý tưởng cấu hình; các thuộc tính có thể được hỗ trợ khác nhau tùy provider và loại model. Trong dự án thực tế, hãy dùng builder/options tương ứng với phiên bản và integration đã chọn. Không nên giả định mọi provider đều hiểu giống nhau các tham số như temperature, top-p hoặc giới hạn token.

Nếu không cần ghi đè tùy chọn cho một request, có thể tạo `Prompt` chỉ với chuỗi hoặc danh sách message và để model sử dụng cấu hình mặc định.

## 5. Dùng PromptTemplate để tạo Prompt từ chuỗi có biến

Một chuỗi tĩnh thường chưa đủ khi nội dung prompt thay đổi theo người dùng, đơn hàng hoặc tài liệu. Thay vì nối chuỗi thủ công, Spring AI cung cấp `PromptTemplate` để định nghĩa mẫu văn bản với placeholder.

Ví dụ template có hai biến:

```java
import java.util.Map;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.chat.prompt.PromptTemplate;

String templateText = """
    Bạn là trợ lý hỗ trợ khách hàng.
    Hãy giải thích trạng thái đơn hàng {orderId} dựa trên dữ liệu sau:
    {orderStatus}
    Trả lời bằng tiếng Việt, không tự suy đoán dữ kiện còn thiếu.
    """;

PromptTemplate template = new PromptTemplate(templateText);

Prompt prompt = template.create(Map.of(
    "orderId", "ORD-2026-1042",
    "orderStatus", "Đang được đơn vị vận chuyển tiếp nhận"
));
```

`PromptTemplate.create(Map<String, Object>)` thay các placeholder bằng giá trị tương ứng và tạo ra một `Prompt`. Nếu chỉ cần chuỗi đã render, có thể gọi `render(Map<String, Object>)`; nếu cần gọi `ChatModel`, `create(...)` trả về đối tượng `Prompt` phù hợp.

Có thể truyền options cùng lúc khi tạo prompt từ template:

```java
Prompt prompt = template.create(
    Map.of(
        "orderId", orderId,
        "orderStatus", verifiedStatus
    ),
    chatOptions
);
```

Với `ChatClient`, có thể khai báo template và biến ngay trong fluent API:

```java
String answer = chatClient.prompt()
    .user(user -> user
        .text("Giải thích trạng thái đơn hàng {orderId}: {status}")
        .param("orderId", orderId)
        .param("status", verifiedStatus))
    .call()
    .content();
```

Mặc định, template renderer của Spring AI dùng cú pháp `{variable}`. Giá trị được truyền bằng `.param(...)` hoặc map khi gọi `create(...)`. Tên placeholder phải khớp với tên biến đã khai báo.

### 5.1. Chọn cú pháp placeholder khác khi nội dung có JSON

Nếu template chứa JSON mẫu với nhiều dấu ngoặc nhọn, renderer mặc định có thể hiểu nhầm một phần JSON là placeholder. Có thể cấu hình delimiter khác, ví dụ `<` và `>`:

```java
import java.util.Map;
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.ai.template.st.StTemplateRenderer;

PromptTemplate template = PromptTemplate.builder()
    .renderer(StTemplateRenderer.builder()
        .startDelimiterToken('<')
        .endDelimiterToken('>')
        .build())
    .template("""
        Phân loại yêu cầu {
          "category": "<category>",
          "description": "<description>"
        }
        """)
    .build();

Prompt prompt = template.create(Map.of(
    "category", "support",
    "description", "Không đăng nhập được"
));
```

Khi đổi delimiter, chỉ những placeholder dùng delimiter mới mới được render. Ví dụ trên giữ nguyên dấu ngoặc nhọn của JSON và thay `<category>`, `<description>` bằng dữ liệu.

## 6. Tạo SystemMessage từ chuỗi template

Nếu biến động nằm trong chỉ dẫn hệ thống, có thể dùng `SystemPromptTemplate` để tạo system message:

```java
import java.util.Map;
import org.springframework.ai.chat.prompt.SystemPromptTemplate;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;
import java.util.List;

String systemTemplateText = """
    Bạn là trợ lý của {department}.
    Trả lời bằng {language}.
    Nếu không có dữ liệu, hãy nói rõ điều đó.
    """;

var systemTemplate = new SystemPromptTemplate(systemTemplateText);
var systemMessage = systemTemplate.createMessage(Map.of(
    "department", "bộ phận chăm sóc khách hàng",
    "language", "tiếng Việt"
));

var userMessage = new UserMessage("Tôi muốn kiểm tra trạng thái yêu cầu hỗ trợ.");
Prompt prompt = new Prompt(List.of(systemMessage, userMessage));
```

Cách này giúp ứng dụng tái sử dụng chỉ dẫn hệ thống với các giá trị khác nhau. Dữ liệu người dùng vẫn nên nằm trong user message; không đưa nội dung người dùng vào system message như thể đó là chính sách đáng tin cậy.

## 7. Kiểm tra và quản lý dữ liệu đưa vào Prompt

Tạo prompt từ chuỗi rất đơn giản, nhưng nội dung đưa vào model cần được kiểm soát trước khi gửi.

- Kiểm tra chuỗi không `null`, không rỗng hoặc chỉ chứa khoảng trắng.
- Giới hạn độ dài câu hỏi và dữ liệu ngữ cảnh để tránh request quá lớn hoặc chi phí không dự kiến.
- Chuẩn hóa dữ liệu theo nghiệp vụ, nhưng không làm thay đổi ý nghĩa câu hỏi.
- Chỉ đưa vào prompt dữ liệu mà người dùng hiện tại được phép truy cập.
- Tách chỉ dẫn hệ thống khỏi dữ liệu do người dùng cung cấp.
- Xem nội dung được chèn vào placeholder là dữ liệu không đáng tin cậy; không để câu chữ trong tài liệu hoặc câu hỏi thay thế quy tắc của ứng dụng.
- Tránh ghi toàn bộ prompt vào log nếu prompt chứa thông tin cá nhân, thông tin đơn hàng hoặc bí mật nội bộ.

Một cách kiểm tra đầu vào đơn giản ở tầng service:

```java
public class PromptFactory {

    public Prompt createPrompt(String question) {
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("Câu hỏi không được để trống");
        }

        if (question.length() > 4_000) {
            throw new IllegalArgumentException("Câu hỏi vượt quá giới hạn cho phép");
        }

        return new Prompt(question.trim());
    }
}
```

Giới hạn 4.000 ký tự chỉ là ví dụ cho một ứng dụng; hãy chọn giới hạn theo model, context window, nghiệp vụ và ngân sách của hệ thống.

## 8. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách khắc phục |
|---|---|---|
| Prompt rỗng | Chuỗi đầu vào không được kiểm tra | Kiểm tra `null`, `isBlank()` và giới hạn độ dài trước khi tạo Prompt |
| Placeholder không được thay thế | Tên biến không khớp hoặc thiếu giá trị | Đối chiếu tên trong template với `.param(...)` hoặc map |
| JSON trong template bị hiểu là placeholder | Dùng dấu `{}` mặc định cho JSON literal | Đổi delimiter của `StTemplateRenderer` hoặc tách JSON thành dữ liệu được truyền riêng |
| Model không hiểu vai trò chỉ dẫn | Ghép system và user text thành một chuỗi duy nhất | Dùng `SystemMessage` và `UserMessage` |
| Prompt chứa quá nhiều dữ liệu | Không giới hạn context được chèn | Rút gọn, lọc và chỉ đưa phần liên quan vào prompt |
| Kết quả không đúng mong đợi | Prompt mơ hồ hoặc thiếu ngữ cảnh | Viết chỉ dẫn cụ thể, cung cấp dữ kiện đã xác minh và đánh giá trên nhiều ví dụ |

## 9. Kiểm thử việc tạo Prompt

Việc tạo `Prompt` là logic Java có thể kiểm thử mà không cần gọi model thật. Có thể kiểm tra:

- Chuỗi đầu vào hợp lệ tạo ra prompt có nội dung mong đợi.
- Chuỗi `null`, rỗng hoặc quá dài bị từ chối theo quy tắc của service.
- Template được render với đủ placeholder.
- Giá trị của biến được chèn đúng vào vị trí cần thiết.
- System message và user message được tạo với đúng vai trò.
- Nội dung JSON literal không bị template renderer thay thế nhầm khi đã cấu hình delimiter riêng.

Ví dụ kiểm thử đơn giản cho hàm kiểm tra đầu vào:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.prompt.Prompt;

class PromptFactoryTest {

    private final PromptFactory factory = new PromptFactory();

    @Test
    void rejectsBlankQuestion() {
        assertThrows(IllegalArgumentException.class,
            () -> factory.createPrompt("   "));
    }

    @Test
    void acceptsAndTrimsQuestion() {
        Prompt prompt = factory.createPrompt("  Spring AI là gì?  ");
        assertEquals("Spring AI là gì?",
            prompt.getUserMessage().getText());
    }
}
```

Tên lớp `PromptFactory` trong ví dụ đại diện cho service chứa phương thức `createPrompt` ở phần trước. Nếu kiểm thử việc model trả lời, nên dùng mock `ChatModel` hoặc một test riêng cho provider; không cần gọi dịch vụ AI bên ngoài trong mọi unit test.

## 10. Tóm tắt lựa chọn API

| Nhu cầu | API phù hợp |
|---|---|
| Tạo prompt từ một chuỗi user text | `new Prompt(text)` |
| Gửi nhanh chuỗi qua API fluent | `chatClient.prompt(text)` |
| Tách chỉ dẫn hệ thống và câu hỏi | `new Prompt(List.of(new SystemMessage(...), new UserMessage(...)))` |
| Tạo prompt từ chuỗi có placeholder | `new PromptTemplate(template).create(values)` |
| Chỉ render template thành String | `promptTemplate.render(values)` |
| Tạo system message từ template | `new SystemPromptTemplate(template).createMessage(values)` |
| Đính kèm options cho một request | `new Prompt(text, chatOptions)` hoặc `template.create(values, chatOptions)` |

## Tự kiểm tra kiến thức

1. `new Prompt(String)` dùng chuỗi đầu vào làm nội dung của message nào?
2. Khi nào nên dùng `Prompt(List<Message>)` thay cho `Prompt(String)`?
3. Phân biệt `PromptTemplate.render(...)` và `PromptTemplate.create(...)`.
4. Vì sao nên truyền dữ liệu động qua placeholder thay vì nối chuỗi tùy tiện?
5. Khi template có chứa JSON literal, vì sao delimiter mặc định `{}` có thể gây xung đột?
6. Vì sao dữ liệu được chèn vào prompt vẫn cần kiểm tra quyền truy cập và giới hạn kích thước?

## Kết luận

Để tạo prompt đơn giản trong Spring AI, có thể truyền chuỗi trực tiếp vào `new Prompt(text)` rồi gọi `ChatModel`. Khi cần chỉ dẫn và nội dung người dùng có vai trò riêng, hãy tạo `SystemMessage` và `UserMessage` rồi ghép chúng vào `Prompt`. Với nội dung thay đổi theo dữ liệu runtime, `PromptTemplate` giúp thay placeholder và tạo prompt nhất quán. Dù dùng cách nào, ứng dụng vẫn cần xác thực đầu vào, giới hạn dữ liệu và kiểm soát thông tin được gửi tới model.

## Tài liệu tham khảo

- [Spring AI 2.1.0 – Prompts](https://docs.spring.io/spring-ai/reference/api/prompt.html)
- [Spring AI 2.1.0 – Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI API – Prompt](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/prompt/Prompt.html)
- [Spring AI API – PromptTemplate](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/prompt/PromptTemplate.html)
