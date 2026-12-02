# Fluent API và các giai đoạn xây dựng yêu cầu

Trong module **SPRING_AI_CORE**, `ChatClient` là API fluent của Spring AI giúp ứng dụng Spring Boot xây dựng yêu cầu chat, gọi mô hình và đọc kết quả theo một chuỗi thao tác dễ theo dõi. Thay vì tự tạo `Prompt`, gọi `ChatModel` rồi trích xuất `ChatResponse` cho mọi tác vụ, ứng dụng có thể bắt đầu từ `chatClient.prompt()`, thêm system/user message, truyền tùy chọn và kết thúc bằng `call()` hoặc `stream()`.

Fluent API được tổ chức thành các giai đoạn có trách nhiệm riêng: cấu hình và tạo client, khai báo nội dung yêu cầu, chọn cách thực thi, rồi đọc kết quả theo kiểu dữ liệu phù hợp. Hiểu các giai đoạn này giúp code dễ đọc, tránh gọi mô hình quá sớm, đồng thời biết điểm nào cần kiểm tra dữ liệu, xử lý lỗi và quan sát metadata.

Sau bài học, người học có thể:

- Giải thích vai trò của `ChatClient.Builder`, `ChatClient`, request spec và response spec.
- Tạo `ChatClient` từ `ChatModel` và thiết lập cấu hình mặc định.
- Xây dựng request bằng các lời gọi fluent như `system()`, `user()`, `messages()` và `options()`.
- Phân biệt thời điểm thực thi `call()` với `stream()`.
- Đọc kết quả dạng văn bản, `ChatResponse` hoặc structured output.
- Tổ chức service Spring Boot sử dụng `ChatClient` và xử lý lỗi ở đúng ranh giới.

## 1. ChatClient trong luồng xử lý chat

`ChatClient` là façade cấp cao xây dựng trên một `ChatModel`. Nó cung cấp API để mô tả yêu cầu và lựa chọn cách nhận phản hồi. Provider/model thực tế vẫn do `ChatModel` và cấu hình Spring AI quyết định.

```mermaid
flowchart TD
    A[ChatModel bean] --> B[ChatClient.Builder]
    B --> C[build]
    C --> D[ChatClient]
    D --> E[prompt]
    E --> F[System / User / Messages / Options]
    F --> G{Execution}
    G -->|call| H[CallResponseSpec]
    G -->|stream| I[StreamResponseSpec]
    H --> J[content / ChatResponse / entity]
    I --> K[Flux content / Flux ChatResponse]
```

| Thành phần | Trách nhiệm | Thời điểm sử dụng |
|---|---|---|
| `ChatClient.Builder` | Nhận model và thiết lập mặc định cho client. | Khi cấu hình bean hoặc tạo client. |
| `ChatClient` | Giữ cấu hình và cung cấp điểm bắt đầu tạo request. | Trong service cần gọi mô hình. |
| Request spec | Thu thập message, options, advisors hoặc thông tin liên quan cho một request. | Sau `prompt()` và trước khi thực thi. |
| `CallResponseSpec` | Cung cấp cách đọc phản hồi của lời gọi đồng bộ. | Sau `call()`. |
| `StreamResponseSpec` | Cung cấp luồng phản hồi theo thời gian. | Sau `stream()`. |

Tên các kiểu spec cụ thể có thể thay đổi theo phiên bản Spring AI, nhưng cách sử dụng API vẫn theo chuỗi: cấu hình client → xây dựng request → chọn call/stream → đọc response.

## 2. Tạo ChatClient từ ChatModel

Nếu ứng dụng đã có bean `ChatModel`, có thể tạo `ChatClient` bằng builder:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatClientConfiguration {

    @Bean
    ChatClient supportChatClient(ChatModel chatModel) {
        return ChatClient.builder(chatModel)
            .defaultSystem("""
                Bạn là trợ lý hỗ trợ khách hàng.
                Trả lời bằng tiếng Việt, rõ ràng và lịch sự.
                Nếu dữ liệu được cung cấp không đủ, hãy nêu rõ giới hạn.
                """)
            .build();
    }
}
```

`ChatClient.builder(chatModel)` tạo builder gắn với model đã cấu hình. `defaultSystem(...)` đặt chỉ dẫn hệ thống mặc định cho các request được tạo từ client này. `build()` hoàn tất việc tạo client để Spring inject vào service.

Với trường hợp đơn giản, có thể dùng `ChatClient.create(chatModel)` để tạo client nhanh từ model mà không cần tùy chỉnh builder. Builder hữu ích khi cần system prompt, options hoặc advisors mặc định.

Nên tạo client ở cấu hình Spring và tái sử dụng qua dependency injection. Tránh tạo một client mới cho mỗi HTTP request nếu cấu hình của client không thay đổi. Nếu ứng dụng có nhiều model hoặc nhiều chính sách hội thoại, tạo client riêng theo chức năng và dùng `@Qualifier` để inject đúng bean.

## 3. Giai đoạn xây dựng request bằng prompt()

Sau khi có `ChatClient`, gọi `prompt()` để bắt đầu tạo một yêu cầu mới:

```java
var request = supportChatClient.prompt();
```

Lệnh này bắt đầu một request spec. Ở giai đoạn này, ứng dụng có thể thêm chỉ dẫn hệ thống, câu hỏi người dùng, danh sách message, options và các thành phần mở rộng được hỗ trợ. Chưa có lời gọi model nào được thực hiện chỉ vì gọi `prompt()`.

Có thể bắt đầu từ một `Prompt` đã tạo sẵn:

```java
import java.util.List;

import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

Prompt prompt = new Prompt(List.of(
    new SystemMessage("Bạn là trợ lý kỹ thuật Spring."),
    new UserMessage("Giải thích Spring Bean.")
));

String answer = supportChatClient.prompt(prompt)
    .call()
    .content();
```

`prompt(Prompt)` phù hợp khi tầng khác đã chịu trách nhiệm xây dựng đối tượng `Prompt`. Nếu muốn tận dụng cách viết fluent của `ChatClient`, hãy dùng `prompt()` rồi thêm từng phần trực tiếp.

## 4. Thêm system instruction và user message

Request spec cung cấp các phương thức để thêm nội dung theo vai trò. `system(...)` dùng cho chỉ dẫn do ứng dụng quản lý; `user(...)` dùng cho câu hỏi hoặc dữ liệu của người dùng.

```java
String answer = supportChatClient.prompt()
    .system("Chỉ giải thích dựa trên tài liệu kỹ thuật được cung cấp.")
    .user("Dependency injection trong Spring hoạt động như thế nào?")
    .call()
    .content();
```

Trong ví dụ, lời gọi `.system(...)` và `.user(...)` chỉ xây dựng nội dung request. Model được gọi khi chuỗi thao tác đi đến `.call()`.

Client có thể đã có `defaultSystem(...)`. System instruction ở request nên bổ sung yêu cầu riêng cho tác vụ và cần được quản lý bởi backend. Không lấy nguyên văn nội dung do người dùng gửi rồi chuyển thành system instruction; điều đó có thể làm thay đổi ranh giới tin cậy của ứng dụng.

### Truyền user message có tham số

Khi nội dung user có biến, dùng overload nhận lambda để khai báo template và tham số:

```java
String answer = supportChatClient.prompt()
    .user(user -> user.text("""
        Hãy giải thích chủ đề {topic} cho người mới học.
        Giới hạn câu trả lời trong {maxPoints} ý.
        """)
        .param("topic", topic)
        .param("maxPoints", maxPoints))
    .call()
    .content();
```

Các khóa trong `.param(...)` phải trùng với placeholder trong nội dung mẫu. Hãy kiểm tra giá trị trước khi render, đặc biệt là độ dài, kiểu dữ liệu và giá trị `null`. Dữ liệu người dùng vẫn là dữ liệu không tin cậy; việc truyền biến không tự làm sạch nội dung hoặc ngăn prompt injection.

## 5. Dùng messages() khi đã có danh sách Message

Khi ứng dụng đã chuẩn bị các message, có thể truyền chúng vào request bằng `messages(...)`:

```java
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;

List<Message> messages = List.of(
    new SystemMessage("Bạn là trợ lý Java. Trả lời bằng tiếng Việt."),
    new UserMessage("Bean trong Spring là gì?"),
    new AssistantMessage("Bean là đối tượng do Spring IoC container quản lý."),
    new UserMessage("Vậy singleton scope có nghĩa gì?")
);

String answer = supportChatClient.prompt()
    .messages(messages)
    .call()
    .content();
```

`messages(...)` hữu ích khi cần gửi lịch sử hội thoại, hoặc khi một lớp riêng đã chuyển đổi dữ liệu lưu trữ thành `Message`. Hãy giữ đúng thứ tự trao đổi và chỉ nạp lịch sử của conversation mà người dùng hiện tại được phép truy cập.

Không nên vừa truyền toàn bộ danh sách qua `messages(...)` vừa thêm lại cùng câu hỏi bằng `.user(...)` nếu không có chủ đích. Việc lặp message có thể khiến mô hình nhận cùng một câu hỏi nhiều lần hoặc hiểu sai cấu trúc hội thoại.

## 6. Cấu hình options cho từng request

`options(...)` cho phép truyền các tùy chọn chat áp dụng cho request hiện tại. Tùy chọn có thể bao gồm model, temperature hoặc giới hạn token, tùy abstraction và provider.

Ví dụ minh họa với OpenAI integration:

```java
import org.springframework.ai.openai.OpenAiChatOptions;

String answer = supportChatClient.prompt()
    .user("Tóm tắt lợi ích của dependency injection trong ba ý.")
    .options(OpenAiChatOptions.builder()
        .temperature(0.2)
        .build())
    .call()
    .content();
```

`OpenAiChatOptions` là kiểu options dành cho provider OpenAI. Nếu dùng provider khác, hãy sử dụng options tương ứng và kiểm tra tham số mà model hỗ trợ. Options theo request có thể ghi đè hoặc kết hợp với mặc định theo quy tắc của phiên bản và provider; không nên giả định mọi tham số đều được xử lý giống nhau.

Không để người dùng cuối tùy ý điều khiển model, token limit hoặc tham số chi phí nếu tính năng không cho phép. Hãy xác định allowlist ở backend và đặt giới hạn phù hợp cho từng loại tác vụ.

## 7. Các thành phần mở rộng của request

Ngoài message và options, request spec có thể nhận các thành phần mở rộng tùy phiên bản Spring AI:

- **Advisors:** bổ sung hành vi quanh quá trình gọi, ví dụ quản lý hội thoại hoặc kết hợp truy xuất dữ liệu.
- **Tools/tool callbacks:** khai báo công cụ mà mô hình có thể đề xuất gọi trong quá trình xử lý.
- **Tool context:** truyền ngữ cảnh phục vụ xử lý tool call.

Các thành phần này mở rộng cách request được xử lý nhưng không thay thế việc xác thực dữ liệu và quyền. Ví dụ, nếu dùng advisor truy xuất tài liệu, backend vẫn cần lọc kết quả theo tenant và quyền của người dùng. Nếu dùng tool, backend phải kiểm tra tham số và quyền thực thi trước khi gọi dịch vụ có tác động.

API chi tiết của advisors và tools thay đổi theo phiên bản và cách tích hợp. Hãy dùng các overload được provider/starter đang cài đặt hỗ trợ và giữ logic phân quyền trong tầng ứng dụng.

## 8. Giai đoạn thực thi: call() và stream()

Sau khi request đã có đầy đủ message và options, ứng dụng chọn một trong hai cách thực thi chính:

| Phương thức | Cách hoạt động | Trường hợp sử dụng |
|---|---|---|
| `call()` | Thực hiện lời gọi và cung cấp response spec để đọc kết quả hoàn chỉnh. | API hỏi đáp, phân loại, sinh nội dung cần xử lý sau khi có kết quả. |
| `stream()` | Nhận kết quả tăng dần theo luồng reactive khi model sinh nội dung. | Giao diện cần hiển thị nội dung sớm hoặc xử lý từng chunk. |

### Gọi đồng bộ bằng call()

```java
String answer = supportChatClient.prompt()
    .user("Giải thích sự khác nhau giữa @Component và @Service.")
    .call()
    .content();
```

`call()` đánh dấu thời điểm request được thực thi theo cách gọi đồng bộ của API. Các phương thức trước đó chỉ cấu hình request; phần kết quả được đọc từ response spec sau `call()`.

### Streaming bằng stream()

```java
import reactor.core.publisher.Flux;

Flux<String> answerChunks = supportChatClient.prompt()
    .user("Giải thích dependency injection bằng ví dụ thực tế.")
    .stream()
    .content();
```

`stream().content()` trả về luồng các phần nội dung. Ứng dụng có thể chuyển từng chunk đến giao diện hoặc một subscriber. Chunk có thể là đoạn văn bản chưa hoàn chỉnh; chỉ khi luồng kết thúc bình thường mới có thể xem nội dung tích lũy là kết quả hoàn tất.

Không thực hiện giao dịch, gửi email hoặc thay đổi dữ liệu nghiệp vụ chỉ dựa trên chunk đầu tiên. Nếu cần structured output, hãy thu thập luồng theo cơ chế phù hợp, xác định luồng hoàn tất, phân tích toàn bộ nội dung rồi mới xác thực schema và quy tắc nghiệp vụ.

## 9. Giai đoạn đọc kết quả sau call()

Sau `call()`, response spec cung cấp các cách đọc kết quả khác nhau. Chọn cách đọc dựa trên điều service cần sử dụng.

### Lấy nội dung văn bản bằng content()

```java
String answer = supportChatClient.prompt()
    .user("Spring IoC container có vai trò gì?")
    .call()
    .content();
```

`content()` phù hợp khi ứng dụng chỉ cần văn bản của kết quả chat mặc định. Nếu cần metadata, finish reason hoặc usage token, không nên chỉ giữ lại chuỗi.

### Lấy ChatResponse bằng chatResponse()

```java
import org.springframework.ai.chat.model.ChatResponse;

ChatResponse response = supportChatClient.prompt()
    .user("Spring IoC container có vai trò gì?")
    .call()
    .chatResponse();

String answer = response.getResult().getOutput().getText();
```

`chatResponse()` cho phép truy cập cấu trúc phản hồi của Spring AI. Ứng dụng có thể kiểm tra generation, output message và metadata nếu provider cung cấp. Cần xử lý trường hợp không có kết quả hoặc output không phải văn bản.

### Chuyển kết quả sang kiểu dữ liệu bằng entity()

Với tác vụ cần dữ liệu có cấu trúc, có thể yêu cầu chuyển đầu ra sang một kiểu Java:

```java
record ProductSummary(String name, String category, String summary) {}

ProductSummary summary = supportChatClient.prompt()
    .user("Tóm tắt sản phẩm sau đây thành các trường phù hợp: " + productText)
    .call()
    .entity(ProductSummary.class);
```

`entity(...)` giúp ánh xạ kết quả sang kiểu dữ liệu mong muốn thông qua cơ chế structured output/converter được cấu hình. Việc ánh xạ thành công không bảo đảm giá trị đúng. Ứng dụng vẫn phải kiểm tra trường bắt buộc, độ dài, miền giá trị và đối chiếu dữ liệu nguồn trước khi sử dụng.

## 10. Tổ chức ChatClient trong service Spring Boot

Một service nên nhận `ChatClient` qua constructor injection và tập trung logic tạo request ở phương thức nghiệp vụ:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeAssistantService {

    private final ChatClient chatClient;

    public KnowledgeAssistantService(
            @Qualifier("supportChatClient") ChatClient supportChatClient) {
        this.chatClient = supportChatClient;
    }

    public String answer(String question, String context) {
        return chatClient.prompt()
            .user(user -> user.text("""
                Chỉ sử dụng ngữ cảnh sau để trả lời câu hỏi.
                Nếu không có căn cứ, hãy nêu rõ chưa đủ thông tin.

                Ngữ cảnh:
                {context}

                Câu hỏi:
                {question}
                """)
                .param("context", context)
                .param("question", question))
            .call()
            .content();
    }
}
```

Ví dụ tập trung vào cách sử dụng fluent API; trong ứng dụng nhiều client cùng kiểu, hãy gắn `@Qualifier` vào tham số constructor để xác định đúng bean. `context` phải được truy xuất và lọc quyền trước khi truyền vào phương thức. Không nên để controller tự ghép system prompt hoặc tự chọn provider tùy ý.

Nếu service cần trả metadata cho tầng trên, đổi kiểu trả về thành `ChatResponse` hoặc một DTO do ứng dụng định nghĩa. Giữ abstraction ở mức phù hợp để controller không phải hiểu chi tiết provider.

## 11. Xử lý lỗi tại ranh giới gọi mô hình

Lời gọi `call()` có thể phát sinh lỗi do timeout, mạng, rate limit, credential, quota, model không hợp lệ hoặc provider từ chối request. Với streaming, lỗi có thể xuất hiện sau khi luồng đã phát một số chunk.

Một service cần xác định rõ cách xử lý:

- **Lỗi cấu hình/xác thực:** ghi nhận lỗi vận hành đã che secret và trả trạng thái phù hợp; không retry liên tục.
- **Lỗi tạm thời:** cân nhắc retry có giới hạn với backoff và jitter nếu thao tác an toàn để thử lại.
- **Rate limit/quota:** tôn trọng giới hạn của provider, kiểm soát tốc độ theo người dùng và hệ thống.
- **Timeout hoặc hủy stream:** giải phóng tài nguyên và thông báo trạng thái chưa hoàn tất.
- **Đầu ra không hợp lệ:** chuyển qua validator, yêu cầu tạo lại có giới hạn hoặc trả trạng thái không đủ thông tin.

Không retry vô hạn. Một lần gọi lại có thể tạo nội dung khác và phát sinh chi phí mới. Với stream, không xem phần nội dung đã nhận là một câu trả lời thành công nếu luồng kết thúc bằng lỗi.

## 12. Những lỗi thường gặp khi dùng Fluent API

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không thấy model được gọi | Request mới chỉ dừng ở `prompt()`, chưa gọi `call()` hoặc `stream()`. | Kết thúc chuỗi bằng phương thức thực thi phù hợp. |
| Client dùng sai model | Bean `ChatClient` được tạo từ `ChatModel` khác hoặc inject nhầm bean. | Dùng tên bean và `@Qualifier` rõ ràng. |
| Prompt chứa biến chưa thay thế | Tên placeholder không trùng `.param(...)` hoặc thiếu tham số. | Đối chiếu template và kiểm tra map tham số. |
| Câu hỏi xuất hiện hai lần | Vừa truyền `.messages(...)` vừa thêm `.user(...)` trùng nội dung. | Xác định một nơi chịu trách nhiệm thêm câu hỏi hiện tại. |
| Không đọc được metadata | Chỉ lấy `.content()` và bỏ response spec. | Dùng `.chatResponse()` khi cần metadata hoặc generation. |
| Structured output sai dữ liệu | Chuyển đổi kiểu thành công nhưng giá trị không hợp lệ. | Thêm validator và kiểm tra nghiệp vụ. |
| Stream bị cắt giữa chừng | Provider, mạng hoặc client hủy subscription. | Xử lý onError/cancel và chỉ lưu kết quả sau khi luồng hoàn tất. |

## 13. Checklist xây dựng request bằng ChatClient

- [ ] `ChatClient` được tạo từ đúng `ChatModel` và cấu hình mặc định.
- [ ] `prompt()` bắt đầu một request mới cho đúng tác vụ.
- [ ] System instruction do ứng dụng quản lý; user message chứa dữ liệu người dùng.
- [ ] Placeholder và tham số được kiểm tra trước khi gọi.
- [ ] Lịch sử message đúng thứ tự và đúng conversation.
- [ ] Options tương thích với model/provider và nằm trong giới hạn vận hành.
- [ ] Advisors/tools chỉ được cấp quyền cần thiết và backend xác thực mọi hành động.
- [ ] Đã chọn `call()` hoặc `stream()` theo yêu cầu của giao diện và nghiệp vụ.
- [ ] Dùng `content()`, `chatResponse()` hoặc `entity(...)` theo dữ liệu cần nhận.
- [ ] Đầu ra được kiểm tra trước khi lưu, hiển thị hoặc thực hiện hành động.
- [ ] Có xử lý timeout, rate limit, lỗi provider và stream bị hủy.

Fluent API của `ChatClient` giúp diễn đạt một lần gọi AI theo trình tự dễ đọc: cấu hình client, xây dựng request, chọn cách thực thi và đọc response. Khi phân biệt rõ từng giai đoạn, ứng dụng Spring Boot có thể tổ chức code nhất quán, kiểm soát dữ liệu đầu vào và xử lý kết quả của mô hình một cách có chủ đích.
