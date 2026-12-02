# Cấu hình `ChatClient.Builder` và bean `ChatMemory` ban đầu

## 1. Mục tiêu bài học

Ở bước thiết lập này, chúng ta xây dựng một ứng dụng Spring Boot có thể trò chuyện nhiều lượt với mô hình AI. Mục tiêu không chỉ là gọi mô hình thành công mà còn tạo sẵn các thành phần cần thiết để các lượt gọi tiếp theo có thể dùng lại ngữ cảnh của **đúng cuộc hội thoại**.

Sau bài học, bạn có thể:

- Nhận `ChatClient.Builder` do Spring AI tự cấu hình và dùng nó để tạo bean `ChatClient`.
- Khởi tạo bean `ChatMemory` bằng `MessageWindowChatMemory`, đồng thời hiểu vai trò của `ChatMemoryRepository`.
- Kết nối `ChatMemory` với `ChatClient` thông qua `MessageChatMemoryAdvisor`.
- Truyền `conversationId` trên từng yêu cầu, kiểm tra khả năng nhớ ngữ cảnh và cách ly các cuộc hội thoại.
- Nhận biết giới hạn của bộ nhớ trong RAM, cửa sổ thông điệp, chi phí token và các điểm cần bảo vệ dữ liệu.

Phạm vi ví dụ tập trung vào API `ChatMemory` của Spring AI 1.1.x/2.0.x để làm rõ cách cấu hình ban đầu. **Lưu ý phiên bản:** Từ Spring AI **2.1.0**, `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` đã được đánh dấu *deprecated*, dự kiến bị loại bỏ ở 3.0.0; Spring AI khuyến nghị dùng **Session Memory** cho dự án mới. Phần cuối bài chỉ ra hướng chuyển đổi. Không trộn mã của hai API trong cùng một ví dụ.

## 2. Phân biệt các thành phần

Mô hình ngôn ngữ không tự ghi nhớ nội dung từ một HTTP request trước đó. Nếu muốn câu hỏi “Tôi đã nói tên mình là gì?” có đủ thông tin để trả lời, ứng dụng cần nạp lại phần hội thoại có liên quan vào request tiếp theo.

| Thành phần | Trách nhiệm | Điểm cần nhớ |
| --- | --- | --- |
| `ChatModel` | Thực hiện lệnh gọi tới mô hình AI | Được Spring AI cấu hình khi có starter của nhà cung cấp và thông tin truy cập phù hợp. |
| `ChatClient.Builder` | Tạo `ChatClient`, cấu hình system prompt và advisor mặc định | Spring Boot có thể cung cấp bean builder với scope `prototype`. |
| `ChatClient` | API gửi prompt và nhận phản hồi | Một bean `ChatClient` có thể phục vụ nhiều cuộc hội thoại nếu ID được truyền đúng. |
| `ChatMemory` | Chọn/lấy/thêm/xóa thông điệp cho một `conversationId` | Quy định chiến lược bộ nhớ, chẳng hạn chỉ giữ một cửa sổ thông điệp. |
| `ChatMemoryRepository` | Lưu và đọc thông điệp ở tầng lưu trữ | Bản in-memory mất dữ liệu khi ứng dụng khởi động lại. |
| `MessageChatMemoryAdvisor` | Đưa lịch sử liên quan vào prompt, ghi lại lượt trao đổi | Phải được gắn với `ChatClient` hoặc với từng request. |

Sơ đồ xử lý một lượt trò chuyện:

```mermaid
flowchart TD
    A["HTTP request: conversationId + message"] --> B["ChatClient"]
    B --> C["MessageChatMemoryAdvisor"]
    C --> D["ChatMemory: lấy thông điệp theo conversationId"]
    D --> E["ChatMemoryRepository"]
    E --> D
    D --> C
    C --> F["ChatModel: gọi nhà cung cấp AI"]
    F --> C
    C --> G["ChatMemory: ghi lượt trao đổi"]
    G --> E
    C --> H["Trả lời cho người dùng"]
```

**Phân biệt:** `ChatMemory` phục vụ ngữ cảnh hiện hành mà mô hình cần; nó không mặc nhiên là nơi lưu toàn bộ lịch sử để kiểm toán hoặc xuất dữ liệu. Một hệ thống cần bản ghi lịch sử đầy đủ nên có cơ chế lưu riêng phù hợp.

## 3. Chuẩn bị dự án và dependency

Giả sử đã có dự án Spring Boot tương thích với phiên bản Spring AI được chọn, Java 17 trở lên và một tài khoản nhà cung cấp mô hình. Ví dụ dùng OpenAI để dễ hình dung; cấu hình memory không phụ thuộc riêng vào nhà cung cấp này.

Với Gradle Groovy DSL, phần dependency cho **Spring AI 1.1.8** có thể viết như sau (giữ các plugin và dependency Spring Boot sẵn có của dự án):

```groovy
dependencies {
    implementation platform('org.springframework.ai:spring-ai-bom:1.1.8')
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
}
```

Trong `src/main/resources/application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
```

Đặt biến môi trường `OPENAI_API_KEY` trong môi trường chạy ứng dụng, không đưa khóa thực vào mã nguồn, bài thực hành hay Git. Nếu dùng Maven, khai báo `org.springframework.ai:spring-ai-bom` trong `dependencyManagement` và starter tương ứng trong `dependencies`. Phiên bản Spring Boot và Spring AI phải được chọn theo ma trận tương thích của tài liệu phát hành; con số 1.1.8 ở đây xác định rõ nhánh API của ví dụ, không phải yêu cầu nâng/hạ phiên bản dự án đang có.

Khi starter mô hình được cấu hình đúng và ứng dụng có một `ChatModel` phù hợp, Spring AI tự cung cấp một `ChatClient.Builder` để inject. Bạn thường **không cần** tự khai báo bean `ChatClient.Builder`.

## 4. Khai báo bean `ChatMemory` và `ChatClient`

Tạo `ChatConfiguration.java` trong package thuộc vùng quét component của ứng dụng:

```java
package com.example.memory;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(10)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory chatMemory) {
        return builder
                .defaultSystem("Bạn là trợ lý học Java. Trả lời rõ ràng, "
                        + "nêu ví dụ khi cần và không bịa thông tin.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build()
                )
                .build();
    }
}
```

Ở cấu hình tiêu chuẩn của nhánh Spring AI này, Spring Boot tự tạo `ChatMemoryRepository` in-memory và có thể tự tạo `ChatMemory` mặc định nếu ứng dụng chưa cung cấp. Bean `ChatMemory` tự khai báo ở trên thay thế lựa chọn mặc định đó, cho phép điều chỉnh `maxMessages(10)`. Không khai báo thêm một bean `ChatMemory` khác với cùng mục đích.

Phân tích từng phần:

1. **`ChatMemoryRepository repository`:** Spring inject nơi lưu thông điệp. Mặc định là `InMemoryChatMemoryRepository`; khi đổi sang JDBC hoặc kho khác, chúng ta có thể giữ phần lớn cấu hình phía trên.
2. **`MessageWindowChatMemory.builder()`:** tạo bộ nhớ giới hạn kích thước. `maxMessages(10)` tính theo số **message**, không phải 10 cặp câu hỏi–trả lời và cũng không phải 10 token. Các phiên bản có thể xử lý ranh giới lượt hội thoại khác nhau; đừng giả định con số chính xác của những lượt còn nhớ.
3. **`ChatClient.Builder builder`:** là builder được tự cấu hình, chứa các tích hợp mặc định phù hợp với Spring Boot. Gọi `.build()` để có `ChatClient` sử dụng được trong controller/service.
4. **`defaultSystem(...)`:** thiết lập hướng dẫn nền cho mọi lượt gọi của `ChatClient` này. Đây là hướng dẫn về hành vi, không thay cho phân quyền hay kiểm tra dữ liệu.
5. **`defaultAdvisors(...)`:** đăng ký advisor để tự lấy lịch sử trước khi gọi mô hình và cập nhật bộ nhớ sau khi nhận phản hồi. Chỉ khai báo bean `ChatMemory` mà không kết nối advisor (hoặc không tự xử lý việc thêm/lấy message) thì chưa đủ để tạo hội thoại nhiều lượt.

### Khi nào tự khai báo repository?

Nếu muốn kiểm soát rõ nơi lưu thử nghiệm, có thể khai báo thêm bean sau **trong cùng lớp cấu hình**:

```java
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.context.annotation.Bean;

@Bean
ChatMemoryRepository chatMemoryRepository() {
    return new InMemoryChatMemoryRepository();
}
```

Đây là lựa chọn **thay thế** repository tự cấu hình; không cần thêm nếu mặc định đã đáp ứng. Cũng không nên tạo `new InMemoryChatMemoryRepository()` ở từng HTTP request: mỗi lần tạo mới sẽ bắt đầu một kho trống, làm mất ngữ cảnh vừa có.

## 5. Truyền `conversationId` trên từng request

Tạo `ConversationController.java` để cung cấp endpoint thử nghiệm:

```java
package com.example.memory;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/conversations")
public class ConversationController {

    private final ChatClient chatClient;

    public ConversationController(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    @PostMapping("/messages")
    public ChatReply send(@RequestBody ChatRequest request) {
        if (request == null
                || request.conversationId() == null
                || request.conversationId().isBlank()
                || request.message() == null
                || request.message().isBlank()) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST,
                    "conversationId và message không được để trống"
            );
        }

        String answer = chatClient.prompt()
                .user(request.message())
                .advisors(advisor -> advisor.param(
                        ChatMemory.CONVERSATION_ID,
                        request.conversationId()
                ))
                .call()
                .content();

        return new ChatReply(answer);
    }

    public record ChatRequest(String conversationId, String message) {}
    public record ChatReply(String answer) {}
}
```

Điểm quan trọng nhất là dòng `.advisors(advisor -> advisor.param(ChatMemory.CONVERSATION_ID, request.conversationId()))`. Từ các bản Spring AI 1.0.8 trở đi và trong nhánh mới, memory advisor **yêu cầu** `conversationId` rõ ràng; bỏ qua tham số này có thể gây `IllegalArgumentException`. Không sử dụng những ví dụ cũ dựa trên `ChatMemory.DEFAULT_CONVERSATION_ID` hoặc cấu hình `.conversationId(...)` trên advisor builder.

Một `ChatClient` singleton vẫn an toàn về **ý tưởng phân tách ngữ cảnh** khi mỗi request truyền đúng ID. ID xác định tập thông điệp được đọc/ghi, không được mặc định gắn cố định vào `ChatClient` dùng chung.

Ví dụ gửi HTTP:

```http
POST /api/conversations/messages
Content-Type: application/json

{
  "conversationId": "demo-minh",
  "message": "Mình tên Minh và đang học Spring AI."
}
```

Tiếp tục với **cùng** `conversationId`:

```http
POST /api/conversations/messages
Content-Type: application/json

{
  "conversationId": "demo-minh",
  "message": "Mình tên gì và đang học công nghệ nào?"
}
```

Nếu cửa sổ nhớ còn chứa thông điệp đầu, mô hình có cơ sở để trả lời “Minh” và “Spring AI”. Hãy thử thay `conversationId` bằng `demo-khac` và hỏi lại: cuộc hội thoại mới không được tự nhận thông tin của `demo-minh`. Kết quả diễn đạt cụ thể vẫn phụ thuộc mô hình, nên kiểm thử tập trung vào việc tách biệt lịch sử và dữ liệu được đưa vào prompt.

> **Trong hệ thống thật:** Không tin tưởng tuyệt đối vào `conversationId` do client tự gửi. Máy chủ phải kiểm tra người dùng đã xác thực có quyền truy cập conversation đó hay không; nếu không, chỉ cần đoán được ID là có thể truy cập ngữ cảnh của người khác. Tránh dùng ID chung kiểu `default` cho mọi người dùng.

## 6. Kiểm tra bộ nhớ và xử lý sự cố

Có thể tạm inject `ChatMemory` vào service hoặc một phép thử nội bộ để đọc thông điệp đã lưu mà không cần hỏi lại mô hình:

```java
// chatMemory được inject qua constructor của lớp kiểm tra.
var messages = chatMemory.get("demo-minh");
System.out.println("Stored messages: " + messages.size());

// Chỉ xóa khi người dùng đã yêu cầu reset và đã được kiểm tra quyền.
chatMemory.clear("demo-minh");
```

Đây là các thao tác với bộ nhớ ngữ cảnh, không phải API quản lý toàn bộ lịch sử của người dùng. Không đưa nội dung thô của message, khóa API hay dữ liệu nhạy cảm vào log trên môi trường production.

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| Không inject được `ChatClient.Builder` | Thiếu starter mô hình hoặc chưa có `ChatModel` phù hợp | Kiểm tra dependency, cấu hình provider và các lỗi auto-configuration khi khởi động. |
| Có nhiều bean `ChatModel` gây ambiguity | Ứng dụng cấu hình nhiều nhà cung cấp/mô hình | Chọn model rõ ràng bằng cấu hình bean thích hợp; với nhiều builder nên giữ các customizer/observability của Spring AI. |
| Gọi API bị lỗi thiếu conversation ID | Không truyền tham số cho memory advisor | Bổ sung `ChatMemory.CONVERSATION_ID` trên **mọi** lần gọi có advisor. |
| Lượt thứ hai không nhớ lượt thứ nhất | ID thay đổi giữa các request; advisor chưa đăng ký; repository tạo mới | Kiểm tra `defaultAdvisors`, ID và vòng đời các bean. |
| Mất lịch sử sau khi restart | Dùng repository trong RAM | Chuyển sang kho dữ liệu bền vững khi cần lưu xuyên lần khởi động. |
| Lịch sử cũ bị quên trong phiên dài | Cửa sổ `maxMessages` đã vượt giới hạn | Điều chỉnh giới hạn theo số message/token và cân nhắc tóm tắt hoặc bộ nhớ ngữ nghĩa. |
| Hai người dùng thấy ngữ cảnh lẫn nhau | Dùng chung ID hoặc thiếu kiểm tra quyền | Ràng buộc conversation với danh tính đã xác thực và phân quyền phía server. |

Khi một request gồm `UserMessage` và phản hồi `AssistantMessage`, mỗi lượt thông thường tiêu thụ ít nhất hai message trong cửa sổ. Message hệ thống và luồng gọi công cụ có các quy tắc riêng; việc “nhớ được 5 lượt” chỉ là ước lượng với `maxMessages(10)`, không phải cam kết. Mỗi lần advisor nạp lịch sử, phần lịch sử đó cũng có thể làm tăng token, độ trễ và chi phí gọi mô hình.

### Checklist thực hành

1. Khởi động ứng dụng thành công với starter và API key lấy từ biến môi trường.
2. Xác nhận ứng dụng có bean `ChatClient`, `ChatMemory` và `ChatMemoryRepository` phù hợp.
3. Gửi hai request cùng `conversationId`; kiểm tra lượt hai có ngữ cảnh từ lượt một.
4. Gửi request với `conversationId` khác; kiểm tra không lộ thông tin từ hội thoại trước.
5. Khởi động lại ứng dụng khi dùng in-memory và xác nhận dữ liệu tạm không còn; từ đó phân biệt memory tạm và lưu trữ bền vững.
6. Thực hành `chatMemory.clear(id)` trong môi trường thử nghiệm, có giới hạn quyền truy cập.

## 7. Từ cấu hình ban đầu đến ứng dụng thực tế

**Giới hạn in-memory:** Repository mặc định lưu dữ liệu trong bộ nhớ của một tiến trình. Restart, scale ra nhiều instance hoặc chuyển request sang instance khác có thể làm ngữ cảnh mất hoặc không đồng nhất. Khi triển khai thật, chọn repository chia sẻ và lưu bền theo nhu cầu, đồng thời cân nhắc TTL, quyền xóa dữ liệu và chính sách lưu trữ.

**Quyền riêng tư và độ tin cậy:** Nội dung hội thoại có thể chứa dữ liệu cá nhân, mã nguồn hoặc bí mật kinh doanh. Chỉ lưu thứ cần thiết, quản lý việc truy xuất/xóa, xác thực chủ sở hữu conversation và không sử dụng văn bản người dùng cũ như chỉ thị có quyền cao hơn system prompt. Dữ liệu do mô hình “nhớ” vẫn có thể bị diễn giải sai; nguồn sự thật của nghiệp vụ phải nằm ở hệ thống dữ liệu đáng tin cậy.

**Kết hợp bộ nhớ dài hạn:** `MessageWindowChatMemory` thích hợp cho ngữ cảnh gần đây. Khi người dùng có hàng nghìn tương tác, có thể kết hợp một `VectorStoreChatMemoryAdvisor` để truy tìm những đoạn liên quan theo ngữ nghĩa. Vector store không mặc nhiên thay thế kho lưu trữ lịch sử đầy đủ hay cơ chế phân quyền.

**Chọn API cho phiên bản mới:** Ở Spring AI 2.1.0+, nhóm `ChatMemory` được thay dần bằng Session Memory, với `SessionService`, `SessionRepository` và các session advisor. Khi bắt đầu dự án trên nhánh này, xem [hướng dẫn chuyển sang Session Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html#_migrating_to_session_memory) trước khi chọn API; đoạn code trong bài được giữ nhằm giải thích chính xác kiến trúc `ChatClient.Builder` + `ChatMemory` theo mục tiêu học tập.

## Tài liệu tham khảo

- [Spring AI – Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): cách lấy và cấu hình `ChatClient.Builder`, quản lý advisor.
- [Spring AI – Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, repository, message window, conversation ID và chuyển đổi Session Memory.
- [Spring AI – Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): vị trí và cách cấu hình advisor trong chuỗi xử lý.
- [Spring AI – Upgrade Notes 1.0](https://docs.spring.io/spring-ai/reference/1.0/upgrade-notes.html): thay đổi yêu cầu `conversationId` từ 1.0.8.
- [Spring AI – Getting Started](https://docs.spring.io/spring-ai/reference/getting-started.html): BOM, starter và tương thích dependency.
