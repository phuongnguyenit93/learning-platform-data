# Tạo nội dung, Message hoặc Prompt từ mẫu

Trong ứng dụng Spring Boot dùng Spring AI, nội dung gửi đến mô hình thường thay đổi theo người dùng, dữ liệu nghiệp vụ hoặc ngữ cảnh truy xuất. Nếu ghép chuỗi bằng phép nối trong nhiều service, prompt sẽ khó đọc, khó kiểm thử và dễ thiếu biến. `PromptTemplate` giải quyết việc này bằng cách tách mẫu văn bản khỏi dữ liệu thay thế. Từ cùng một mẫu, ứng dụng có thể render ra chuỗi, tạo một `Message` hoặc tạo một `Prompt` hoàn chỉnh để gọi `ChatModel`.

Spring AI cũng cho phép dùng mẫu ngay trong API fluent của `ChatClient`. Nhờ vậy, nhóm phát triển có thể chọn mức trừu tượng phù hợp: render chuỗi khi cần xử lý văn bản, tạo message khi cần kiểm soát vai trò, hoặc tạo prompt khi muốn gửi thẳng đến model.

## 1. PromptTemplate hoạt động như thế nào?

Một template thường gồm ba phần:

1. **Nội dung mẫu:** các chỉ dẫn và phần văn bản cố định.
2. **Biến:** các placeholder được đặt trong mẫu, ví dụ `{customerName}`, `{question}` hoặc `{context}`.
3. **Dữ liệu thay thế:** một `Map<String, Object>` chứa giá trị tương ứng với tên biến.

Spring AI dùng `TemplateRenderer` để thay thế placeholder. Renderer mặc định là `StTemplateRenderer`, dựa trên StringTemplate. Với cấu hình mặc định của Spring AI, placeholder thường được viết bằng cặp dấu ngoặc nhọn `{` và `}`.

Ví dụ mẫu:

```text
Bạn là trợ lý hỗ trợ khách hàng của cửa hàng {storeName}.
Khách hàng: {customerName}
Ngôn ngữ trả lời: {language}

Hãy trả lời câu hỏi sau dựa trên chính sách được cung cấp:
{question}
```

Khi ứng dụng truyền dữ liệu:

```java
Map<String, Object> variables = Map.of(
        "storeName", "My Business Shop",
        "customerName", "Nguyễn An",
        "language", "Tiếng Việt",
        "question", "Tôi có thể đổi sản phẩm trong bao lâu?");
```

Renderer thay placeholder bằng giá trị tương ứng và tạo nội dung cuối cùng. Tên biến trong map phải khớp với tên trong template. Một biến bị thiếu hoặc viết sai tên có thể khiến quá trình render thất bại hoặc tạo nội dung không như mong muốn, tùy chế độ kiểm tra của renderer.

## 2. Render mẫu thành chuỗi String

Nếu cần xem trước prompt, ghi nhận nội dung đã render để kiểm thử hoặc chuyển văn bản qua một bước xử lý khác, dùng `render()` hoặc `render(Map<String, Object>)`.

```java
import java.util.Map;

import org.springframework.ai.chat.prompt.PromptTemplate;

public class PromptTextExample {

    public String renderQuestion(String productName, String question) {
        PromptTemplate template = new PromptTemplate("""
                Bạn là chuyên viên tư vấn sản phẩm.
                Sản phẩm: {productName}
                Câu hỏi: {question}
                Hãy trả lời bằng tiếng Việt, rõ ràng và ngắn gọn.
                """);

        return template.render(Map.of(
                "productName", productName,
                "question", question));
    }
}
```

`render()` không có tham số phù hợp với mẫu không có placeholder. `render(Map)` nhận dữ liệu động và trả về một chuỗi đã hoàn chỉnh. Nó chưa gọi model, chưa tạo response và cũng chưa thực hiện kiểm tra quyền nghiệp vụ.

Khi render ra chuỗi, ứng dụng có thể tiếp tục dùng chuỗi đó để tạo `UserMessage`, ghi vào một bộ kiểm thử hoặc hiển thị trong công cụ quản trị prompt. Không nên mặc định rằng chuỗi đã render an toàn để ghi log; nội dung có thể chứa dữ liệu cá nhân, thông tin đơn hàng hoặc tài liệu nội bộ.

## 3. Tạo Message từ mẫu

Một `Message` biểu diễn một phần nội dung trong prompt và có vai trò cụ thể. Các vai trò thường gặp là:

- `SystemMessage`: chỉ dẫn tổng quát về hành vi và phạm vi trả lời.
- `UserMessage`: yêu cầu hoặc dữ liệu đầu vào của người dùng.
- `AssistantMessage`: nội dung assistant đã phát ra, thường dùng trong lịch sử hoặc ví dụ few-shot.
- `ToolResponseMessage`: kết quả trả về từ công cụ được gọi trong một lượt hội thoại.

`PromptTemplate.createMessage(Map<String, Object>)` tạo một message từ nội dung mẫu và dữ liệu thay thế. Khi cần tạo system message, dùng `SystemPromptTemplate`, một lớp chuyên biệt kế thừa `PromptTemplate` và tạo message mang vai trò system.

```java
import java.util.Map;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.ai.chat.prompt.SystemPromptTemplate;

public class MessageTemplateExample {

    public Message createSystemMessage(String companyName, String language) {
        SystemPromptTemplate systemTemplate = new SystemPromptTemplate("""
                Bạn là trợ lý của {companyName}.
                Luôn trả lời bằng {language}.
                Chỉ sử dụng dữ liệu được cung cấp trong yêu cầu.
                Nếu thiếu thông tin, hãy nói rõ điều chưa xác định.
                """);

        return systemTemplate.createMessage(Map.of(
                "companyName", companyName,
                "language", language));
    }

    public Message createUserMessage(String orderCode, String question) {
        PromptTemplate userTemplate = new PromptTemplate("""
                Mã đơn hàng: {orderCode}
                Câu hỏi của khách hàng: {question}
                """);

        return userTemplate.createMessage(Map.of(
                "orderCode", orderCode,
                "question", question));
    }
}
```

Ở đây, `SystemPromptTemplate` tạo message mang vai trò system; `PromptTemplate` thông thường phù hợp để tạo nội dung user. Nếu cần biểu diễn một ví dụ assistant trong prompt few-shot, Spring AI cũng có `AssistantPromptTemplate` để tạo message assistant từ mẫu.

Tạo `Message` hữu ích khi cần kiểm soát vai trò và ghép nhiều phần nội dung theo thứ tự. Ví dụ, một prompt có thể gồm system message, một vài cặp user/assistant minh họa và câu hỏi thực tế ở cuối.

## 4. Tạo Prompt trực tiếp từ mẫu

`Prompt` là đối tượng request chứa danh sách `Message` và tùy chọn chat (`ChatOptions`) nếu có. Nếu không cần tự ghép từng message, có thể gọi `PromptTemplate.create(Map<String, Object>)` để nhận một `Prompt`.

```java
import java.util.Map;

import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.chat.prompt.PromptTemplate;

public class PromptTemplateService {

    private final ChatModel chatModel;

    public PromptTemplateService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String summarize(String document, String targetAudience) {
        PromptTemplate template = new PromptTemplate("""
                Tóm tắt nội dung sau cho đối tượng {targetAudience}.
                Giữ lại các ý chính, số liệu và cảnh báo quan trọng.
                Không tự thêm dữ kiện không xuất hiện trong văn bản.

                Nội dung:
                {document}
                """);

        Prompt prompt = template.create(Map.of(
                "targetAudience", targetAudience,
                "document", document));

        ChatResponse response = chatModel.call(prompt);
        return response.getResult().getOutput().getText();
    }
}
```

Các overload của `create` cho phép tạo prompt không có biến, tạo prompt từ map biến hoặc truyền thêm `ChatOptions` cho request. Nhờ đó, template mô tả nội dung còn cấu hình model có thể được cung cấp riêng theo từng yêu cầu.

Ví dụ ghép system và user message thành một `Prompt`:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.ai.chat.prompt.SystemPromptTemplate;

SystemPromptTemplate systemTemplate = new SystemPromptTemplate("""
        Bạn là chuyên gia hỗ trợ kỹ thuật cho {product}.
        Trả lời bằng {language}; nếu chưa đủ dữ liệu thì hỏi lại.
        """);

PromptTemplate userTemplate = new PromptTemplate("""
        Phiên bản đang dùng: {version}
        Vấn đề: {issue}
        """);

Message systemMessage = systemTemplate.createMessage(Map.of(
        "product", "Spring AI",
        "language", "Tiếng Việt"));

Message userMessage = userTemplate.createMessage(Map.of(
        "version", "2.1.0",
        "issue", "Ứng dụng không nhận được phản hồi từ model"));

Prompt prompt = new Prompt(List.of(systemMessage, userMessage));
```

Danh sách message nên được sắp theo thứ tự hội thoại có ý nghĩa. System message thường đứng trước các message user và assistant. `Prompt` là đầu vào cho `ChatModel.call(prompt)`; kết quả của model được trả về dưới dạng `ChatResponse`.

## 5. Dùng template trực tiếp trong ChatClient

Với `ChatClient`, không nhất thiết phải tạo `PromptTemplate` thành một biến riêng. API fluent hỗ trợ cung cấp nội dung mẫu và giá trị cho placeholder ngay tại lời gọi:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class ProductAssistant {

    private final ChatClient chatClient;

    public ProductAssistant(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String productName, String question) {
        return chatClient.prompt()
                .user(user -> user
                        .text("""
                                Sản phẩm: {productName}
                                Câu hỏi: {question}
                                Hãy trả lời dựa trên thông tin sản phẩm đã được cung cấp.
                                """)
                        .param("productName", productName)
                        .param("question", question))
                .call()
                .content();
    }
}
```

`ChatClient` sử dụng `PromptTemplate` nội bộ để render nội dung `.user(...)` và `.system(...)`. Có thể dùng `.param(name, value)` cho từng placeholder hoặc cung cấp map biến theo overload tương ứng của API trong phiên bản đang dùng. Cách này phù hợp khi mẫu chỉ được dùng ở một điểm gọi và không cần tái sử dụng thành đối tượng riêng.

Khi một mẫu được dùng ở nhiều service hoặc cần kiểm thử độc lập, tạo `PromptTemplate` riêng sẽ giúp tách nội dung khỏi logic gọi model. Khi cần nhiều vai trò hoặc tự kiểm tra `Prompt` trước khi gọi, tạo `Message` và `Prompt` tường minh sẽ dễ kiểm soát hơn.

## 6. Lưu template trong file Resource

Với prompt dài hoặc cần được chỉnh sửa độc lập với mã Java, lưu nội dung mẫu thành file trong `src/main/resources`. Spring AI hỗ trợ `org.springframework.core.io.Resource`, vì vậy `PromptTemplate` hoặc `SystemPromptTemplate` có thể được khởi tạo từ resource.

Ví dụ cấu trúc:

```text
src/main/resources/
  prompts/
    support-system.st
    support-user.st
```

Nội dung `support-system.st`:

```text
Bạn là trợ lý chăm sóc khách hàng của {storeName}.
Trả lời bằng {language}.
Không suy đoán chính sách nếu không có dữ liệu nguồn.
```

Nội dung `support-user.st`:

```text
Khách hàng hỏi: {question}

Thông tin chính sách đã truy xuất:
{policyContext}

Hãy trả lời dựa trên thông tin ở trên và nêu rõ nếu dữ liệu chưa đủ.
```

Đọc resource và tạo message:

```java
import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.Resource;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.prompt.SystemPromptTemplate;
import org.springframework.ai.chat.prompt.PromptTemplate;

public class ResourcePromptFactory {

    @Value("classpath:/prompts/support-system.st")
    private Resource systemResource;

    @Value("classpath:/prompts/support-user.st")
    private Resource userResource;

    public Message createSystemMessage() {
        return new SystemPromptTemplate(systemResource).createMessage(Map.of(
                "storeName", "My Business Shop",
                "language", "Tiếng Việt"));
    }

    public Message createUserMessage(String question, String policyContext) {
        return new PromptTemplate(userResource).createMessage(Map.of(
                "question", question,
                "policyContext", policyContext));
    }
}
```

Các file Resource giúp nhóm nội dung prompt dễ rà soát, version hóa và thay đổi mà không làm service Java quá dài. Tuy nhiên, thay đổi template vẫn có thể làm thay đổi hành vi model; cần review và chạy bộ kiểm thử prompt trước khi phát hành.

## 7. Tùy chỉnh TemplateRenderer và dấu phân cách

Renderer mặc định sử dụng `{variable}`. Điều này có thể xung đột với nội dung JSON vì JSON dùng dấu ngoặc nhọn để biểu diễn object.

Ví dụ template muốn yêu cầu model trả JSON:

```text
Trả về JSON theo cấu trúc:
{
  "category": "...",
  "priority": "...",
  "summary": "..."
}

Vấn đề cần phân loại: {issue}
```

Khi renderer coi dấu ngoặc nhọn JSON là cú pháp template, nội dung có thể bị phân tích sai. Một cách giải quyết là đổi placeholder sang delimiter khác, chẳng hạn `<issue>`:

```java
import java.util.Map;

import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.ai.template.st.StTemplateRenderer;

PromptTemplate jsonTemplate = PromptTemplate.builder()
        .renderer(StTemplateRenderer.builder()
                .startDelimiterToken('<')
                .endDelimiterToken('>')
                .build())
        .template("""
                Trả về JSON hợp lệ theo cấu trúc:
                {
                  "category": "...",
                  "priority": "...",
                  "summary": "..."
                }

                Vấn đề cần phân loại: <issue>
                """)
        .build();

String rendered = jsonTemplate.render(Map.of(
        "issue", "Khách hàng không đăng nhập được sau khi đổi mật khẩu"));
```

`StTemplateRenderer` cho phép tùy chỉnh delimiter và một số hành vi kiểm tra template. Có thể cấu hình renderer trên `PromptTemplate` bằng builder hoặc cấu hình renderer cho nội dung prompt được khai báo trực tiếp trong `ChatClient` qua `.templateRenderer(...)`.

Ví dụ với `ChatClient`:

```java
import org.springframework.ai.template.st.StTemplateRenderer;

String answer = chatClient.prompt()
        .user(user -> user
                .text("""
                        Phân loại sự cố: <issue>
                        Chỉ trả về nhãn và mô tả ngắn.
                        """)
                .param("issue", issue))
        .templateRenderer(StTemplateRenderer.builder()
                .startDelimiterToken('<')
                .endDelimiterToken('>')
                .build())
        .call()
        .content();
```

Renderer đặt trực tiếp trên `ChatClient` áp dụng cho nội dung `.user(...)` và `.system(...)` được khai báo trong fluent chain của client đó. Nó không tự thay đổi renderer nội bộ của advisor hoặc template do một advisor khác quản lý. Nếu dùng RAG advisor hay custom advisor có template riêng, cần cấu hình template ở đúng advisor.

## 8. Chọn giữa String, Message và Prompt

| Kết quả cần tạo | API | Khi nên dùng |
|---|---|---|
| Chuỗi văn bản | `render()` hoặc `render(Map)` | Xem trước nội dung, kiểm thử, xử lý chuỗi hoặc truyền sang thành phần khác |
| Một message | `createMessage()` hoặc `createMessage(Map)` | Cần gắn nội dung với vai trò system, user hoặc assistant |
| Một prompt | `create()` hoặc `create(Map)` | Muốn tạo request có thể truyền trực tiếp cho `ChatModel` |
| Nhiều message theo vai trò | Ghép các message vào `new Prompt(List<Message>)` | Cần system instruction, user input và ví dụ assistant trong cùng request |
| Nội dung trong ChatClient | `.user(...)`, `.system(...)` cùng `.param(...)` | Muốn viết gọn tại điểm gọi fluent API |

Việc chọn API phụ thuộc vào nơi cần kiểm soát. Nếu chỉ cần một câu hỏi động, `ChatClient` có thể render trực tiếp. Nếu cần tái sử dụng mẫu ở nhiều luồng, dùng `PromptTemplate`. Nếu cần giữ vai trò và thứ tự message, tạo `Message` riêng rồi ghép vào `Prompt`.

## 9. Thiết kế biến template rõ ràng

Một template dễ bảo trì nên có tên biến mô tả đúng ý nghĩa, chẳng hạn `{customerQuestion}`, `{policyContext}` và `{responseLanguage}`. Tránh dùng tên quá chung như `{data}` hoặc `{value}` trong mẫu dài vì người đọc khó biết dữ liệu nào cần truyền.

Một số nguyên tắc thực tế:

- Đặt tên biến nhất quán giữa template, map và test.
- Tạo một lớp hoặc factory chịu trách nhiệm cung cấp map biến để tránh lặp tên placeholder ở nhiều service.
- Kiểm tra biến bắt buộc trước khi render; xử lý rõ trường hợp dữ liệu tùy chọn bị thiếu.
- Chuẩn hóa định dạng ngày, tiền tệ, danh sách và object trước khi đưa vào prompt.
- Với dữ liệu phức tạp, chuyển thành JSON hoặc văn bản có cấu trúc trước khi render, thay vì dựa vào `toString()` mặc định của object.
- Tách instruction ổn định khỏi context và câu hỏi thay đổi theo request.
- Dùng một template cho một nhiệm vụ rõ ràng; tránh gom nhiều tác vụ không liên quan vào một prompt khổng lồ.
- Đưa ví dụ đầu vào/đầu ra vào template khi định dạng kết quả cần được minh họa.

`Map.of(...)` không chấp nhận giá trị `null`. Nếu dữ liệu có thể vắng mặt, hãy kiểm tra và thay bằng giá trị mặc định phù hợp hoặc dùng map có thể chứa null trước khi gọi renderer. Không để một trường rỗng âm thầm thay đổi ý nghĩa nghiệp vụ của prompt.

## 10. An toàn khi render dữ liệu động

Template chỉ thay thế placeholder. Nó không xác thực quyền truy cập, không lọc dữ liệu nhạy cảm và không ngăn prompt injection.

Khi đưa dữ liệu người dùng hoặc tài liệu truy xuất vào template:

1. Xác thực người dùng và quyền truy cập dữ liệu ở backend trước khi lấy nội dung.
2. Chỉ đưa vào prompt các trường cần thiết cho nhiệm vụ.
3. Đánh dấu rõ ràng đâu là chỉ dẫn hệ thống, đâu là dữ liệu tham khảo không đáng tin cậy.
4. Không cho phép dữ liệu đầu vào ghi đè quy tắc bảo mật hoặc quyết định quyền của backend.
5. Không đưa API key, mật khẩu, token hay bí mật hệ thống vào placeholder.
6. Không ghi prompt đã render vào log nếu chưa che dữ liệu nhạy cảm.
7. Kiểm tra đầu ra của model trước khi chuyển cho hệ thống khác hoặc thực hiện hành động.

Ví dụ, nếu `{policyContext}` chứa nội dung do người dùng tải lên, prompt nên nói rõ đây là tài liệu tham khảo và chỉ dùng nó để trả lời câu hỏi. Tuy vậy, hướng dẫn trong prompt không thay thế các kiểm soát ở backend; quyền truy cập đơn hàng hoặc thực hiện hoàn tiền phải được xác minh bằng logic nghiệp vụ.

## 11. Kiểm thử template

Prompt template nên được kiểm thử như một thành phần của ứng dụng. Không cần gọi model thật để xác nhận placeholder được render đúng.

Ví dụ kiểm thử đơn giản:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.prompt.PromptTemplate;

class SupportPromptTemplateTest {

    @Test
    void rendersAllRequiredVariables() {
        PromptTemplate template = new PromptTemplate("""
                Khách hàng {customerName} hỏi: {question}
                Trả lời bằng {language}.
                """);

        String rendered = template.render(Map.of(
                "customerName", "An",
                "question", "Tôi đổi hàng thế nào?",
                "language", "Tiếng Việt"));

        assertThat(rendered)
                .contains("Khách hàng An")
                .contains("Tôi đổi hàng thế nào?")
                .contains("Trả lời bằng Tiếng Việt");
    }
}
```

Ngoài kiểm tra chuỗi, có thể kiểm tra:

- Template có đủ placeholder cần thiết và không còn biến chưa được cung cấp.
- `SystemPromptTemplate` tạo message có vai trò system.
- `PromptTemplate` tạo message user đúng nội dung.
- `Prompt` có đủ message và đúng thứ tự.
- Template chứa JSON render nguyên vẹn khi dùng delimiter tùy chỉnh.
- Resource template được tải đúng từ classpath.
- Giá trị rỗng, chuỗi dài, ký tự Unicode và dữ liệu đặc biệt được xử lý theo quy ước.

Để đánh giá chất lượng model, xây dựng bộ dữ liệu prompt và response kỳ vọng riêng. Kết quả LLM có thể không tất định, vì vậy không nên chỉ dùng so khớp chuỗi đầu ra chính xác cho mọi bài kiểm thử. Có thể kiểm tra schema, tiêu chí nghiệp vụ hoặc dùng người đánh giá cho những trường hợp quan trọng.

## 12. Ví dụ tổng hợp: tạo Prompt từ mẫu hỗ trợ đơn hàng

Một service hỗ trợ khách hàng cần nhận mã đơn, câu hỏi và nội dung chính sách đã được backend truy xuất. Service tạo system message và user message từ hai template, sau đó ghép thành `Prompt`.

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.ai.chat.prompt.SystemPromptTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderSupportService {

    private final ChatModel chatModel;

    public OrderSupportService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String answer(
            String orderCode,
            String question,
            String verifiedPolicyContext) {

        SystemPromptTemplate systemTemplate = new SystemPromptTemplate("""
                Bạn là trợ lý hỗ trợ khách hàng.
                Trả lời bằng tiếng Việt, lịch sự và ngắn gọn.
                Chỉ dùng nội dung chính sách đã được cung cấp.
                Nếu không đủ thông tin, hãy nêu rõ điều cần xác minh.
                """);

        PromptTemplate userTemplate = new PromptTemplate("""
                Mã đơn hàng: {orderCode}
                Câu hỏi: {question}

                Nội dung chính sách đã xác minh:
                {policyContext}
                """);

        Message systemMessage = systemTemplate.createMessage();
        Message userMessage = userTemplate.createMessage(Map.of(
                "orderCode", orderCode,
                "question", question,
                "policyContext", verifiedPolicyContext));

        Prompt prompt = new Prompt(List.of(systemMessage, userMessage));
        ChatResponse response = chatModel.call(prompt);

        return response.getResult().getOutput().getText();
    }
}
```

Trong ví dụ này, `verifiedPolicyContext` phải được lấy từ nguồn mà người dùng có quyền truy cập. Việc kiểm tra quyền đối với `orderCode` cần thực hiện trước khi gọi service. Prompt hướng dẫn model sử dụng nội dung chính sách, nhưng backend vẫn chịu trách nhiệm xác minh đơn hàng và xử lý mọi hành động có hậu quả.

## 13. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Placeholder không được thay thế | Tên biến trong map không khớp template | So sánh chính xác tên biến và kiểm tra map trước khi render |
| Render thất bại do thiếu biến | Một placeholder bắt buộc chưa được truyền | Bổ sung biến hoặc quy định giá trị mặc định rõ ràng |
| JSON trong prompt bị phân tích như template | Dùng `{}` cho cả JSON literal và placeholder | Chọn delimiter khác như `<` và `>` bằng `StTemplateRenderer` |
| Message có sai vai trò | Dùng template loại khác với vai trò mong muốn | Dùng `SystemPromptTemplate`, `AssistantPromptTemplate` hoặc message class phù hợp |
| Prompt có thứ tự message sai | Ghép danh sách message không theo thứ tự hội thoại | Đặt system trước, sau đó là lịch sử và user input hiện tại |
| Nội dung template khó bảo trì | Ghép chuỗi ở nhiều service hoặc trùng lặp instruction | Tách template thành class factory hoặc Resource có version |
| Dữ liệu người dùng làm thay đổi hành vi model | Đưa nội dung không đáng tin cậy vào prompt mà không phân định | Phân tách instruction và dữ liệu, kiểm tra quyền và kiểm tra output ở backend |
| Prompt bị lộ trong log | Ghi toàn bộ chuỗi đã render để debug | Log mã template, phiên bản, thời gian và trạng thái; che nội dung nhạy cảm |

## 14. Checklist khi xây dựng PromptTemplate

- [ ] Đã xác định rõ kết quả cần tạo: String, Message hay Prompt.
- [ ] Đã đặt tên placeholder có ý nghĩa và cung cấp đủ biến.
- [ ] Đã chọn đúng loại template cho vai trò system, user hoặc assistant.
- [ ] Đã ghép message theo đúng thứ tự khi tạo prompt nhiều vai trò.
- [ ] Đã dùng delimiter tùy chỉnh nếu nội dung mẫu chứa nhiều JSON hoặc dấu ngoặc nhọn.
- [ ] Đã tách template dài thành Resource khi cần quản lý độc lập.
- [ ] Đã kiểm tra giá trị null, rỗng, Unicode và dữ liệu dài.
- [ ] Đã xác thực quyền trước khi đưa dữ liệu nghiệp vụ vào prompt.
- [ ] Đã tránh đưa secret vào template và log.
- [ ] Đã viết unit test cho render, message, prompt và các trường hợp thiếu biến.
- [ ] Đã version hóa template và đánh giá lại chất lượng sau khi thay đổi.

## Tài liệu tham khảo

- [Spring AI Reference – Prompts](https://docs.spring.io/spring-ai/reference/api/prompt.html)
- [Spring AI Reference – ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI Javadoc – SystemPromptTemplate](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/prompt/SystemPromptTemplate.html)
- [Spring AI Javadoc – StTemplateRenderer](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/template/st/StTemplateRenderer.html)

## Kết luận

`PromptTemplate` giúp tách nội dung mẫu khỏi dữ liệu thay thế và cung cấp ba kết quả chính: `render()` tạo chuỗi, `createMessage()` tạo message theo vai trò của template, còn `create()` tạo `Prompt` để gửi đến `ChatModel`. `SystemPromptTemplate` hỗ trợ system message; `ChatClient` cũng có thể render biến trực tiếp trong fluent API. Hãy chọn delimiter phù hợp với nội dung như JSON, kiểm tra biến bắt buộc, bảo vệ dữ liệu động và kiểm thử template độc lập trước khi dùng trong ứng dụng Spring AI.
