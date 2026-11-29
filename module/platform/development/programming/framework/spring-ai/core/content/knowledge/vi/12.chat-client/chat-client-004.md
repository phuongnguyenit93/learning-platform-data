# Kết hợp văn bản, Resource và tham số trong yêu cầu

Trong ứng dụng Spring Boot tích hợp mô hình AI, nội dung gửi đến model thường gồm chỉ dẫn ổn định, câu hỏi thay đổi theo từng request và dữ liệu nghiệp vụ được tải từ hệ thống. Spring AI `ChatClient` cho phép ghép các phần này trong cùng một lời gọi bằng văn bản trực tiếp, `Resource` và tham số template. Nhờ vậy, nội dung dài có thể được quản lý trong file riêng, còn dữ liệu động được truyền từ service tại thời điểm chạy.

`ChatClient` xây dựng một `Prompt` từ các message system và user, sau đó gửi prompt đến `ChatModel`. API fluent hỗ trợ cả nội dung chuỗi và nội dung đọc từ `org.springframework.core.io.Resource`. Khi cần thay placeholder trong văn bản hoặc Resource, dùng consumer `PromptSystemSpec` hoặc `PromptUserSpec` cùng `.param(...)` hay `.params(...)`.

## 1. Các thành phần của một yêu cầu ChatClient

Một request thường có các thành phần sau:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| System text | Chỉ dẫn ổn định về vai trò, phạm vi và cách trả lời | “Bạn là trợ lý hỗ trợ đơn hàng, trả lời bằng tiếng Việt” |
| User text | Câu hỏi hoặc nhiệm vụ cụ thể ở lượt hiện tại | “Kiểm tra điều kiện đổi sản phẩm của đơn hàng này” |
| Resource | Nội dung mẫu được đóng gói hoặc cung cấp qua Spring Resource | `classpath:/prompts/order-user.st` |
| Template parameters | Giá trị thay thế placeholder trong system/user template | `orderCode`, `question`, `policyContext` |
| Message metadata | Metadata gắn với message để advisor hoặc thành phần xử lý phía sau sử dụng | `requestId`, `tenantId`, `source` |
| Chat options | Tham số điều khiển model như model ID, temperature hoặc giới hạn output | `ChatOptions` hoặc options riêng của provider |

Các thành phần này có mục đích khác nhau. `.param(...)` thay thế biến trong nội dung mẫu; `.metadata(...)` gắn metadata vào message; `.options(...)` cấu hình lần gọi model. Không dùng metadata để truyền một biến mà template cần render.

## 2. Tạo ChatClient và gửi văn bản trực tiếp

Spring Boot auto-configuration cung cấp `ChatClient.Builder` khi ứng dụng đã thêm starter model phù hợp. Có thể inject builder và tạo `ChatClient` trong service:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class SimpleAssistant {

    private final ChatClient chatClient;

    public SimpleAssistant(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String ask(String question) {
        return chatClient.prompt()
                .system("Bạn là trợ lý kỹ thuật Spring AI. Trả lời bằng tiếng Việt.")
                .user(question)
                .call()
                .content();
    }
}
```

`prompt()` bắt đầu một request mới. `.system(String)` đặt nội dung system, `.user(String)` đặt nội dung user. `.call()` chọn cách gọi đồng bộ; `.content()` thực hiện lời gọi và trả về nội dung dạng `String`.

Nếu đã có sẵn một câu hỏi hoàn chỉnh, có thể dùng `chatClient.prompt(question).call().content()` như một cách viết ngắn. Khi cần thay placeholder hoặc gắn metadata vào message, dùng dạng consumer để cấu hình chi tiết hơn.

## 3. Truyền tham số cho template bằng param và params

Khi nội dung có placeholder, khai báo text trong consumer và truyền giá trị tương ứng:

```java
String answer = chatClient.prompt()
        .user(user -> user
                .text("""
                        Sản phẩm: {productName}
                        Câu hỏi: {question}
                        Hãy trả lời ngắn gọn bằng tiếng Việt.
                        """)
                .param("productName", "Bình giữ nhiệt 500 ml")
                .param("question", "Sản phẩm có giữ nóng được bao lâu?"))
        .call()
        .content();
```

`.param(name, value)` thêm một biến. Nếu đã có nhiều biến trong một `Map<String, Object>`, dùng `.params(map)`:

```java
import java.util.Map;

Map<String, Object> parameters = Map.of(
        "productName", "Bình giữ nhiệt 500 ml",
        "question", "Sản phẩm có giữ nóng được bao lâu?",
        "language", "Tiếng Việt");

String answer = chatClient.prompt()
        .user(user -> user
                .text("""
                        Sản phẩm: {productName}
                        Câu hỏi: {question}
                        Ngôn ngữ trả lời: {language}
                        """)
                .params(parameters))
        .call()
        .content();
```

Có thể dùng tham số trong system template theo cách tương tự:

```java
String answer = chatClient.prompt()
        .system(system -> system
                .text("Bạn là trợ lý của {shopName}. Hãy trả lời bằng {language}.")
                .param("shopName", "My Business Shop")
                .param("language", "Tiếng Việt"))
        .user("Tôi muốn hỏi về đơn hàng của mình.")
        .call()
        .content();
```

Spring AI dùng template renderer để thay placeholder khi tạo prompt. Renderer mặc định nhận diện biến bằng cú pháp `{name}`. Tên placeholder phải khớp với key truyền vào `.param(...)` hoặc `.params(...)`.

### 3.1. Tham số là dữ liệu, không phải một cơ chế bảo mật

Thay placeholder giúp phân tách cấu trúc mẫu và dữ liệu, nhưng không tự xác thực dữ liệu, không kiểm tra quyền truy cập và không ngăn prompt injection. Nếu một biến chứa nội dung người dùng tải lên, model vẫn có thể đọc nội dung đó như một phần prompt.

Trước khi đưa dữ liệu vào template, backend cần:

- Xác thực người dùng và quyền truy cập bản ghi hoặc tài liệu.
- Chỉ chọn các trường cần thiết cho tác vụ.
- Chuẩn hóa ngày tháng, tiền tệ, danh sách và object thành định dạng rõ ràng.
- Phân định instruction đáng tin cậy với nội dung tham khảo không đáng tin cậy.
- Không truyền API key, mật khẩu, access token hoặc bí mật hệ thống vào template.

`Map.of(...)` của Java không chấp nhận key hoặc value là `null`. Nếu biến có thể vắng mặt, hãy xác định giá trị mặc định hoặc loại bỏ placeholder tùy chọn khỏi template trước khi render. Không biến dữ liệu thiếu thành chuỗi `"null"` mà không có chủ đích.

## 4. Đưa nội dung template vào Resource

Khi system prompt hoặc user prompt dài, thay đổi thường xuyên hay cần review độc lập với mã Java, có thể lưu nội dung thành file trong `src/main/resources`.

Ví dụ cấu trúc:

```text
src/main/resources/
  prompts/
    order-system.st
    order-user.st
```

Nội dung `order-system.st`:

```text
Bạn là trợ lý chăm sóc khách hàng của {shopName}.
Trả lời bằng {language}, lịch sự và rõ ràng.
Chỉ khẳng định thông tin có căn cứ trong chính sách được cung cấp.
Nếu thiếu dữ liệu, hãy nói rõ điều cần xác minh.
```

Nội dung `order-user.st`:

```text
Mã đơn hàng: {orderCode}
Câu hỏi của khách hàng: {question}

Chính sách đã được hệ thống truy xuất:
{policyContext}

Hãy trả lời dựa trên nội dung chính sách ở trên.
```

`Resource` là abstraction của Spring Framework cho nội dung có thể đến từ classpath, file hoặc nguồn tài nguyên khác. Với template được đóng gói cùng ứng dụng, `classpath:` thường là lựa chọn dễ triển khai và dễ version hóa.

## 5. Kết hợp Resource và tham số trong cùng request

Để render placeholder trong Resource, dùng consumer và gọi `.text(resource)` hoặc `.text(resource, charset)`, sau đó truyền biến bằng `.param(...)` hoặc `.params(...)`.

Ví dụ inject Resource và tạo request:

```java
import java.nio.charset.StandardCharsets;
import java.util.Map;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.Resource;
import org.springframework.stereotype.Service;

@Service
public class OrderAssistant {

    private final ChatClient chatClient;
    private final Resource systemTemplate;
    private final Resource userTemplate;

    public OrderAssistant(
            ChatClient.Builder builder,
            @Value("classpath:/prompts/order-system.st") Resource systemTemplate,
            @Value("classpath:/prompts/order-user.st") Resource userTemplate) {
        this.chatClient = builder.build();
        this.systemTemplate = systemTemplate;
        this.userTemplate = userTemplate;
    }

    public String answer(
            String orderCode,
            String question,
            String verifiedPolicyContext) {

        return chatClient.prompt()
                .system(system -> system
                        .text(systemTemplate, StandardCharsets.UTF_8)
                        .params(Map.of(
                                "shopName", "My Business Shop",
                                "language", "Tiếng Việt")))
                .user(user -> user
                        .text(userTemplate, StandardCharsets.UTF_8)
                        .params(Map.of(
                                "orderCode", orderCode,
                                "question", question,
                                "policyContext", verifiedPolicyContext)))
                .call()
                .content();
    }
}
```

Trong ví dụ, cả system và user đều lấy nội dung từ Resource. Các giá trị `shopName`, `language`, `orderCode`, `question` và `policyContext` được thay thế khi request được tạo. Dùng overload có `StandardCharsets.UTF_8` để chỉ rõ encoding của file template, nhất là khi nội dung có tiếng Việt.

`verifiedPolicyContext` phải được backend truy xuất từ nguồn mà người dùng có quyền xem. Việc đặt dữ liệu vào một placeholder không làm cho dữ liệu trở nên đáng tin cậy; model vẫn có thể gặp chỉ dẫn độc hại trong tài liệu. Quyền truy cập đơn hàng và mọi hành động có hậu quả phải được xác minh ở backend.

### 5.1. Dùng Resource không có placeholder

Nếu file chỉ chứa văn bản cố định, có thể truyền Resource trực tiếp:

Giả sử `systemResource` và `userResource` đã được inject hoặc nạp từ nguồn Resource hợp lệ:

```java
String answer = chatClient.prompt()
        .system(systemResource)
        .user(userResource)
        .call()
        .content();
```

Các overload `system(Resource)` và `user(Resource)` phù hợp với nội dung đã hoàn chỉnh. Khi file có placeholder cần thay thế, dùng dạng consumer `.system(spec -> spec.text(resource).param(...))` hoặc `.user(spec -> spec.text(resource).params(...))` để cung cấp dữ liệu cho renderer.

## 6. Kết hợp văn bản trực tiếp với Resource

Một prompt có thể dùng system text trực tiếp và user template từ Resource, hoặc ngược lại. Mỗi thành phần giữ vai trò riêng trong prompt:

Đoạn mã sau giả định `chatClient`, `questionTemplate`, `productName`, `version` và `question` đã được cung cấp trong service:

```java
import java.nio.charset.StandardCharsets;
import java.util.Map;

String answer = chatClient.prompt()
        .system("""
                Bạn là trợ lý kỹ thuật.
                Không tiết lộ thông tin nội bộ hoặc bí mật cấu hình.
                Nếu câu hỏi không đủ rõ, hãy hỏi lại.
                """)
        .user(user -> user
                .text(questionTemplate, StandardCharsets.UTF_8)
                .params(Map.of(
                        "product", productName,
                        "version", version,
                        "question", question)))
        .call()
        .content();
```

Ở đây, system instruction là chuỗi Java ngắn, còn nội dung user được lưu trong Resource và nhận các giá trị động. Có thể đảo cách tổ chức nếu system prompt dài và user input chỉ là một chuỗi đã được chuẩn bị.

Không nên hiểu việc gọi `.system(...)` rồi `.user(...)` là nối hai chuỗi thành một message duy nhất. Chúng tạo các message theo vai trò khác nhau trong `Prompt`. Nếu cần một user message có cả phần cố định và dữ liệu động, hãy đặt tất cả nội dung cần thiết trong một template user hoặc chuẩn bị một chuỗi hoàn chỉnh trước khi gọi.

## 7. Đặt system hoặc user template mặc định trên Builder

Nếu nhiều request dùng chung một system instruction, có thể đặt nó làm mặc định khi tạo `ChatClient`. Builder hỗ trợ `defaultSystem(...)` và `defaultUser(...)` với String, Resource hoặc consumer spec.

Ví dụ cấu hình system Resource làm mặc định:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.Resource;

@Configuration
public class AssistantClientConfiguration {

    @Bean
    ChatClient assistantChatClient(
            ChatClient.Builder builder,
            @Value("classpath:/prompts/assistant-system.st") Resource systemTemplate) {

        return builder.defaultSystem(system -> system
                        .text(systemTemplate, StandardCharsets.UTF_8)
                        .param("shopName", "My Business Shop"))
                .build();
    }
}
```

Nếu template mặc định còn biến thay đổi theo request, có thể truyền thêm tham số ở thời điểm gọi:

```java
String answer = assistantChatClient.prompt()
        .system(system -> system.param("language", "Tiếng Việt"))
        .user(question)
        .call()
        .content();
```

Trong ví dụ, system template mặc định chứa `{shopName}` và `{language}`. Builder đặt giá trị mặc định cho `shopName`; request bổ sung `language` mà không cần lặp lại toàn bộ system text.

Khi runtime cung cấp nội dung system hoặc user mới, nội dung đó thay thế nội dung mặc định tương ứng. Các tham số và metadata được cung cấp ở runtime được kết hợp với tham số và metadata mặc định theo quy tắc của `ChatClient`. Hãy xác định rõ giá trị nào là mặc định và giá trị nào phải thay đổi theo từng request để tránh vô tình ghi đè chỉ dẫn chung.

## 8. Phân biệt param, metadata và options

Ba nhóm API có mục đích khác nhau:

| API | Tác dụng | Có thay placeholder không? |
|---|---|---|
| `.param("name", value)` | Cung cấp một giá trị cho biến template của message | Có |
| `.params(map)` | Cung cấp nhiều giá trị template cùng lúc | Có |
| `.metadata("key", value)` | Gắn metadata vào message để thành phần xử lý phía sau sử dụng | Không |
| `.options(builder)` | Cấu hình model và cách sinh nội dung cho request | Không |
| `.toolContext(map)` | Truyền context cho quá trình thực thi tool | Không |

Ví dụ gắn metadata cùng tham số:

```java
String answer = chatClient.prompt()
        .user(user -> user
                .text("Câu hỏi về đơn hàng {orderCode}: {question}")
                .param("orderCode", orderCode)
                .param("question", question)
                .metadata("requestId", requestId)
                .metadata("source", "order-support"))
        .call()
        .content();
```

`orderCode` và `question` được đưa vào nội dung message. `requestId` và `source` là metadata gắn với message, không được chèn vào chuỗi template. Metadata hữu ích cho advisor, tracing hoặc xử lý phía ứng dụng; không nên mặc định rằng mọi provider sẽ gửi metadata này đến model hoặc lưu chúng theo cùng một cách.

## 9. Khi nào dùng String, Resource hay Prompt có sẵn?

| Cách cung cấp | Nên dùng khi | Điểm cần chú ý |
|---|---|---|
| `.user(String)` hoặc `.system(String)` | Nội dung ngắn, đã hoàn chỉnh và chỉ dùng tại một điểm | Không thuận tiện khi có nhiều placeholder hoặc cần quản lý version riêng |
| Consumer `.text(String).param(...)` | Mẫu ngắn nhưng có dữ liệu động | Tên biến phải nhất quán; kiểm tra dữ liệu trước khi render |
| `.user(Resource)` hoặc `.system(Resource)` | Nội dung cố định được lưu trong file | File phải có mặt trong runtime classpath hoặc nguồn Resource hợp lệ |
| Consumer `.text(Resource).params(...)` | Template dài, cần version hóa và có nhiều biến | Chỉ rõ charset; kiểm tra đủ placeholder và biến |
| `.prompt(Prompt)` | Ứng dụng đã xây dựng prompt và message ở tầng khác | Cần tự quản lý thứ tự message, role và ChatOptions |

Không cần đưa mọi câu chữ vào Resource. Nội dung ngắn, chỉ dùng một lần có thể giữ trong mã Java. Các chỉ dẫn dài, dùng chung hoặc cần được nhóm nghiệp vụ review độc lập thường phù hợp với Resource.

## 10. Xử lý dấu ngoặc trong JSON và nội dung đặc biệt

Renderer mặc định dùng `{variable}` để nhận diện placeholder. Nếu template có JSON literal, dấu ngoặc nhọn của JSON có thể xung đột với cú pháp biến.

Ví dụ template:

```text
Trả về JSON theo cấu trúc:
{
  "status": "...",
  "reason": "..."
}

Yêu cầu cần xử lý: {question}
```

Có thể đổi delimiter cho request bằng `StTemplateRenderer`:

```java
import org.springframework.ai.template.st.StTemplateRenderer;

String answer = chatClient.prompt()
        .user(user -> user
                .text("""
                        Trả về JSON có cấu trúc:
                        {
                          "status": "...",
                          "reason": "..."
                        }
                        Yêu cầu: <question>
                        """)
                .param("question", question))
        .templateRenderer(StTemplateRenderer.builder()
                .startDelimiterToken('<')
                .endDelimiterToken('>')
                .build())
        .call()
        .content();
```

Renderer cấu hình trực tiếp trên request áp dụng cho nội dung system/user được định nghĩa trong fluent chain của `ChatClient`. Nó không tự thay đổi renderer riêng bên trong advisor như `QuestionAnswerAdvisor`; nếu advisor có template riêng, hãy cấu hình ở chính advisor đó.

## 11. Lưu ý với Resource và nội dung đa phương thức

`text(Resource)` đọc nội dung Resource như văn bản của message. Nếu muốn gửi ảnh hoặc media, API dùng `.media(MimeType, Resource)` với loại MIME phù hợp và model/provider phải hỗ trợ modality đó. Hai mục đích này khác nhau:

- `text(Resource)`: đọc file văn bản/template để tạo nội dung message.
- `media(mimeType, resource)`: thêm dữ liệu media vào user message.

Không truyền ảnh qua `text(Resource)` và kỳ vọng model tự hiểu nội dung nhị phân. Với media, cần kiểm tra giới hạn kích thước, định dạng được hỗ trợ, cách provider tính usage và quyền truy cập file trước khi gửi.

## 12. Kiểm thử việc ghép văn bản, Resource và tham số

Nên kiểm tra prompt template độc lập trước khi gọi provider thật. Có thể tạo test cho file Resource, kiểm tra placeholder và xác nhận request được dựng với đúng message role.

Ví dụ kiểm tra Resource tồn tại và có thể đọc:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.core.io.ClassPathResource;

class OrderPromptResourceTest {

    @Test
    void rendersOrderTemplateFromClasspathResource() {
        var resource = new ClassPathResource("prompts/order-user.st");
        var template = new PromptTemplate(resource);

        String rendered = template.render(Map.of(
                "orderCode", "ORD-1001",
                "question", "Điều kiện đổi hàng là gì?",
                "policyContext", "Sản phẩm phải còn nguyên tem."));

        assertThat(rendered)
                .contains("ORD-1001")
                .contains("Điều kiện đổi hàng là gì?")
                .contains("Sản phẩm phải còn nguyên tem.");
    }
}
```

Ví dụ trên kiểm tra Resource và renderer ở mức template. Với kiểm thử tích hợp `ChatClient`, dùng mock `ChatModel` hoặc test double để xác nhận nội dung `Prompt` được gửi, tránh gọi provider thật trong unit test.

Các trường hợp nên có trong bộ test:

- Resource có mặt trong classpath của artifact sau khi đóng gói.
- File tiếng Việt được đọc đúng encoding UTF-8.
- Tất cả placeholder bắt buộc có giá trị.
- Giá trị rỗng, null, chuỗi dài và ký tự đặc biệt được xử lý theo quy ước.
- System và user message được đặt đúng vai trò.
- Runtime parameters có giá trị dự kiến và không làm lộ dữ liệu của tenant khác.
- JSON literal không xung đột với placeholder khi dùng delimiter tùy chỉnh.
- Thay đổi file Resource được kiểm thử lại trước khi phát hành.

## 13. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không tìm thấy Resource | Sai classpath path hoặc file không được đóng gói | Kiểm tra `src/main/resources`, tên file và nội dung JAR |
| Tiếng Việt bị lỗi dấu | Đọc Resource bằng charset không phù hợp | Dùng overload `text(resource, StandardCharsets.UTF_8)` |
| Placeholder không được thay thế | Dùng `.user(Resource)` trực tiếp nhưng cần truyền biến, hoặc thiếu `.param/.params` | Dùng consumer `.user(spec -> spec.text(resource).params(...))` |
| Thiếu biến template | Tên placeholder không khớp key trong map | Soát lại tên biến, kiểm tra map trước khi gọi |
| JSON bị coi là template | Dấu `{}` trong JSON trùng delimiter mặc định | Chọn delimiter khác bằng `StTemplateRenderer` |
| Nội dung system mặc định biến mất | Request đặt system text mới và thay thế default text | Chỉ truyền tham số nếu muốn giữ default; nếu cần thay, ghép lại chỉ dẫn có chủ đích |
| Biến null gây lỗi | `Map.of` không cho phép null hoặc template không xử lý trường thiếu | Xác định default/optional value trước khi render |
| Prompt chứa dữ liệu người dùng trái phép | Backend đưa Resource/context vào mà không kiểm tra quyền | Xác thực quyền và lọc dữ liệu trước khi dựng request |
| Prompt dài bất thường | Resource hoặc context chứa nội dung trùng lặp/quá dài | Rút gọn template, giới hạn context và theo dõi token usage |

## 14. Checklist trước khi đưa ChatClient vào sử dụng

- [ ] Đã xác định phần nào là system text, user text và dữ liệu động.
- [ ] Đã chọn String hay Resource theo độ dài và cách quản lý template.
- [ ] Đã dùng `.param(...)` hoặc `.params(...)` cho mọi placeholder cần thay.
- [ ] Đã dùng UTF-8 rõ ràng cho Resource có nội dung tiếng Việt.
- [ ] Đã phân biệt template parameters, message metadata và ChatOptions.
- [ ] Đã hiểu cách request-specific system/user tương tác với default trên Builder.
- [ ] Đã xử lý xung đột dấu ngoặc JSON bằng delimiter phù hợp.
- [ ] Đã xác thực quyền truy cập trước khi đưa dữ liệu nghiệp vụ vào prompt.
- [ ] Đã không đưa secret vào Resource, template parameters hoặc log.
- [ ] Đã kiểm thử Resource trong classpath đóng gói và kiểm tra prompt bằng model giả.
- [ ] Đã đánh giá lại chất lượng khi thay đổi nội dung template.

## Tài liệu tham khảo

- [Spring AI Reference – ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI Javadoc – ChatClient.Builder](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/ChatClient.Builder.html)
- [Spring AI Reference – Prompts](https://docs.spring.io/spring-ai/reference/api/prompt.html)
- [Spring AI Javadoc – ChatClient.PromptUserSpec](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/ChatClient.PromptUserSpec.html)
- [Spring AI Javadoc – ChatClient.PromptSystemSpec](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/ChatClient.PromptSystemSpec.html)

## Kết luận

`ChatClient` cho phép kết hợp system text, user text, nội dung từ `Resource` và tham số template trong cùng một request. Dùng String cho nội dung ngắn đã hoàn chỉnh; dùng Resource cho template dài hoặc cần quản lý độc lập; dùng `.param(...)` và `.params(...)` để đưa dữ liệu động vào đúng placeholder. Khi triển khai, cần phân biệt parameters với metadata/options, hiểu cách request override default, đọc Resource bằng encoding phù hợp và xác thực dữ liệu trước khi gửi đến model.
