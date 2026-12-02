# Khởi tạo MessageChatMemoryAdvisor từ ChatMemory

## 1. Mục tiêu bài học

Người dùng hỏi một trợ lý AI: “Tôi học Java mỗi tối 35 phút.” Vài lượt sau, họ hỏi: “Hãy sắp xếp bài học theo thời gian tôi đã nói.” Nếu mô hình chỉ nhận câu hỏi mới, nó không biết chắc con số **35 phút**. Trong Spring AI, ứng dụng có thể quản lý lịch sử hội thoại thông qua `ChatMemory` và tích hợp bộ nhớ vào các lần gọi `ChatClient` bằng **`MessageChatMemoryAdvisor`**.

Bài này thuộc chương **MessageChatMemoryAdvisor** của module **SPRING_AI_MEMORY_ADVISORS**, tập trung vào việc **khởi tạo MessageChatMemoryAdvisor từ ChatMemory**, sau đó gắn Advisor với ChatClient để đọc và lưu thông điệp theo từng cuộc trò chuyện.

Sau bài học, bạn có thể:

- Tách bạch vai trò của `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor`, `ChatClient` và `conversationId`.
- Tạo `MessageWindowChatMemory` với repository và giới hạn `maxMessages`.
- Tạo Advisor bằng chính lời gọi `MessageChatMemoryAdvisor.builder(chatMemory).build()`.
- Đăng ký Advisor trong ChatClient và sử dụng cùng một conversation ID qua nhiều lượt.
- Đọc lại lịch sử bằng `chatMemory.get(conversationId)` để kiểm tra kết quả.
- Hiểu những giới hạn về quyền riêng tư, chi phí, đồng thời, lưu trữ bền vững và truy xuất ngữ nghĩa bằng Vector Store.

> **Lưu ý phiên bản:** Các ví dụ sử dụng hệ API Chat Memory truyền thống của Spring AI 1.x, vẫn có trong Spring AI 2.1.0. Từ **2.1.0**, `ChatMemory`, `MessageChatMemoryAdvisor` và các repository liên quan được đánh dấu **deprecated**, dự kiến loại bỏ ở **3.0.0**. Với ứng dụng mới trên dòng 2.1+, tài liệu khuyến nghị **Session Memory**; phần cuối bài giới thiệu mối liên hệ.

## 2. MessageChatMemoryAdvisor nằm ở đâu?

`ChatMemory` quản lý danh sách thông điệp theo `conversationId`, còn `ChatMemoryRepository` thực hiện thao tác lưu trữ. `MessageChatMemoryAdvisor` nối bộ nhớ đó với quá trình thực thi request của `ChatClient`.

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as ChatClient
    participant A as MessageChatMemoryAdvisor
    participant M as ChatMemory
    participant R as ChatMemoryRepository
    participant L as Chat Model
    U->>C: Câu hỏi + conversationId
    C->>A: Request với advisor context
    A->>M: get(conversationId)
    M->>R: Lấy thông điệp đã lưu
    R-->>M: List Message
    M-->>A: Lịch sử cần đưa vào prompt
    A->>L: Message cũ + câu hỏi mới
    L-->>A: Câu trả lời
    A->>M: Cập nhật thông điệp của lượt mới
    M->>R: Lưu trạng thái bộ nhớ
    A-->>C: Phản hồi
    C-->>U: Hiển thị câu trả lời
~~~

Sơ đồ là mô tả **khái niệm**. Cách gọi mô hình, thời điểm lưu, các bước streaming và tool calling có thể khác nhau theo phiên bản và cấu hình.

| Thành phần | Vai trò chính | Ví dụ |
|---|---|---|
| `ChatClient` | API gửi prompt và nhận kết quả từ model | `ChatClient.builder(chatModel)` |
| `MessageChatMemoryAdvisor` | Lấy thông điệp cũ, bổ sung vào yêu cầu và cập nhật bộ nhớ | `MessageChatMemoryAdvisor.builder(chatMemory).build()` |
| `ChatMemory` | Chiến lược thêm, đọc, xóa lịch sử theo cuộc trò chuyện | `MessageWindowChatMemory` |
| `ChatMemoryRepository` | Lưu và truy xuất danh sách message ở một nơi lưu trữ | `InMemoryChatMemoryRepository`, `JdbcChatMemoryRepository` |
| `conversationId` | Khóa logic phân biệt các chuỗi trao đổi | `"student-17:conversation-001"` |
| `ChatModel` | Sinh câu trả lời từ những Message thực nhận được | Model do ứng dụng cấu hình |

**Advisor không phải là database**. **Repository không tự gắn lịch sử vào prompt**. `MessageChatMemoryAdvisor` sử dụng `ChatMemory` để thực hiện việc đưa lịch sử phù hợp vào luồng ChatClient, thường dưới dạng các đối tượng `Message` vẫn giữ vai trò user/assistant/system.

### Vì sao builder nhận ChatMemory, không nhận Repository?

`ChatMemoryRepository` chỉ cung cấp khả năng lưu và đọc message. `ChatMemory` quyết định cách thêm mới, truy xuất, cắt cửa sổ hoặc xóa dữ liệu của hội thoại. Advisor cần hành vi này nên constructor/builder lấy **`ChatMemory`**, không phải `ChatMemoryRepository`.

Nếu bạn có một repository, hãy xây `ChatMemory` từ repository trước khi xây Advisor.

## 3. Chuẩn bị đối tượng ChatMemory

### 3.1. Repository dùng RAM cho ví dụ học tập

`InMemoryChatMemoryRepository` thích hợp để hiểu nguyên lý vì không cần cấu hình cơ sở dữ liệu:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;

ChatMemory chatMemory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(new InMemoryChatMemoryRepository())
    .maxMessages(12)
    .build();
~~~

Ý nghĩa:

- `InMemoryChatMemoryRepository` giữ thông điệp trong RAM của tiến trình hiện tại.
- `MessageWindowChatMemory` triển khai chính sách cửa sổ.
- `maxMessages(12)` thiết lập giới hạn **12 thông điệp**, không phải 12 lượt hỏi đáp hay 12 token.
- `ChatMemory` là giao diện mà Advisor sử dụng, cho phép ứng dụng thay một chiến lược bộ nhớ khác khi cần.

Nếu không truyền repository vào builder, `MessageWindowChatMemory.builder().build()` dùng cấu hình repository mặc định tương ứng. Trong ứng dụng nhiều instance hoặc cần ghi bền vững, hãy chọn repository chủ động thay vì dựa vào bộ nhớ RAM.

### 3.2. Tạo repository lưu bền vững

Ứng dụng có thể thay repository RAM bằng một triển khai khác như JDBC, MongoDB hay Redis tùy phiên bản Spring AI và starter đã cài.

Ví dụ khi Spring Boot đã cung cấp bean `ChatMemoryRepository`:

~~~java
ChatMemory chatMemory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(repository)
    .maxMessages(12)
    .build();
~~~

`repository` ở đây là biến đã được inject từ Spring, không phải biến do `MessageChatMemoryAdvisor` tự tạo. Nhờ đó, **cùng một cách khởi tạo Advisor** dùng được cho nhiều loại kho dữ liệu.

Tuy nhiên, lưu bền vững không đồng nghĩa giữ toàn bộ transcript. Nếu `MessageWindowChatMemory` loại thông điệp cũ, repository có thể chỉ còn phần lịch sử mà chính sách này quản lý.

## 4. Khởi tạo MessageChatMemoryAdvisor bằng builder

Lời gọi trung tâm của bài:

~~~java
MessageChatMemoryAdvisor advisor =
    MessageChatMemoryAdvisor.builder(chatMemory).build();
~~~

Toàn bộ đoạn ghép các thành phần:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.model.ChatModel;

// Đoạn mã nằm trong một phương thức đã nhận ChatModel chatModel.
ChatMemory chatMemory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(new InMemoryChatMemoryRepository())
    .maxMessages(12)
    .build();

MessageChatMemoryAdvisor advisor =
    MessageChatMemoryAdvisor.builder(chatMemory).build();

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(advisor)
    .build();
~~~

Thứ tự thao tác:

1. Chọn nơi lưu và tạo `ChatMemory`.
2. Truyền đối tượng `ChatMemory` vừa tạo vào `MessageChatMemoryAdvisor.builder(...)`.
3. Gọi `build()` để lấy đối tượng Advisor.
4. Gắn Advisor vào ChatClient qua `defaultAdvisors(...)`.
5. Gửi conversation ID khi thực hiện từng request.

Bạn cũng có thể viết ngắn gọn:

~~~java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(
        MessageChatMemoryAdvisor.builder(chatMemory).build()
    )
    .build();
~~~

**Không cần tự ghép lịch sử vào user prompt** khi đã cấu hình Advisor và sử dụng đúng conversation ID. Nếu ứng dụng còn có xử lý memory thủ công, hãy kiểm tra để tránh thêm trùng thông điệp.

### 4.1. Khi nào Advisor được tạo?

Thông thường Advisor là một cấu hình dùng chung của ChatClient, còn **conversation ID thay đổi theo từng yêu cầu**. Không nên tạo một ChatMemory RAM mới cho mỗi request nếu muốn các request sau nhìn thấy dữ liệu đã lưu của request trước.

Nếu có nhiều ChatClient với cấu hình khác nhau, phải bảo đảm các lời gọi cần duy trì hội thoại đi qua **đúng** ChatClient đã gắn Advisor.

## 5. Cấu hình dưới dạng bean trong Spring Boot

Spring Boot hỗ trợ dependency injection để tái sử dụng cùng repository và ChatMemory:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MemoryConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(12)
            .build();
    }

    @Bean
    ChatClient memoryChatClient(ChatModel chatModel, ChatMemory chatMemory) {
        return ChatClient.builder(chatModel)
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build()
            )
            .build();
    }
}
~~~

Trong ví dụ này, Spring cung cấp `ChatModel` và `ChatMemoryRepository` đã được cấu hình. Bean ChatMemory sử dụng repository tương ứng; ChatClient luôn nhận cùng bean ChatMemory đó.

Một số cấu hình Spring AI tự tạo sẵn bean `ChatMemory` mặc định. Nếu tự khai báo bean, cần kiểm tra điều kiện auto-configuration và xử lý các trường hợp có nhiều bean cùng loại bằng `@Qualifier` hoặc cấu hình rõ ràng. Không nên đăng ký nhiều repository mà không chọn cái nào được dùng cho cuộc trò chuyện.

### 5.1. Chọn repository bền vững mà không đổi Advisor

~~~text
                         ChatClient
                             |
                   MessageChatMemoryAdvisor
                             |
                   MessageWindowChatMemory
                             |
                  ChatMemoryRepository
                     /            \
                InMemory          JDBC / NoSQL
                (demo)            (lưu bền vững)
~~~

Để chuyển từ RAM sang JDBC, bạn cấu hình bean repository và DataSource phù hợp; dòng `MessageChatMemoryAdvisor.builder(chatMemory).build()` giữ nguyên.

### 5.2. Đừng nhầm vòng đời bean với vòng đời cuộc trò chuyện

Một bean ChatClient có thể phục vụ nhiều conversation ID. Nó không cần tạo lại cho mỗi người dùng. Ngược lại, mỗi cuộc trò chuyện cần **ID riêng** để không lấy nhầm lịch sử.

## 6. Đưa conversation ID vào đúng chỗ

Spring AI dùng key `ChatMemory.CONVERSATION_ID` trong Advisor context để xác định hội thoại cần đọc/ghi.

~~~java
String conversationId = "student-17:conversation-001";

// Lượt 1
String answer1 = chatClient.prompt()
    .user("Tôi tên là Lan và học 35 phút mỗi tối.")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();

// Lượt 2, dùng lại cùng conversation ID
String answer2 = chatClient.prompt()
    .user("Tôi có bao nhiêu phút học mỗi tối?")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
~~~

**Lượt 1:** Advisor sử dụng conversation ID để đọc lịch sử hiện có (có thể rỗng), đưa câu hỏi vào lần gọi mô hình và cập nhật bộ nhớ khi có kết quả.

**Lượt 2:** Advisor đọc lại lịch sử của cùng ID, nhờ đó mô hình có thể trả lời dựa trên dữ kiện **35 phút**.

Câu trả lời mô hình vẫn có thể sai vì giới hạn ngữ cảnh, nội dung đã bị loại hoặc khả năng suy luận. Hãy kiểm tra message thực được lưu nếu cần đánh giá hành vi bộ nhớ.

### 6.1. Tham số Advisor khác biến mẫu prompt

Đúng:

~~~java
.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
~~~

Không tương đương với:

~~~java
.user(u -> u
    .text("Cuộc trò chuyện của tôi là {conversationId}.")
    .param("conversationId", conversationId))
~~~

Đoạn thứ hai render `{conversationId}` thành văn bản gửi mô hình; nó **không truyền conversation ID vào Advisor context**. Memory Advisor không tự tìm ID trong nội dung câu văn.

Với các bản Spring AI hiện hành, bỏ qua conversation ID trong Advisor context sẽ dẫn tới `IllegalArgumentException`; không có ID mặc định. Một số phiên bản cũ từng có phương thức builder đặt ID, nên hãy đối chiếu release notes khi nâng cấp. Trong ví dụ đa người dùng, cách an toàn và rõ ràng là cung cấp ID **tại từng request**.

### 6.2. Các conversation ID độc lập

| Request | ID sử dụng | Kỳ vọng |
|---|---|---|
| Lượt 1 | A | Ghi dữ kiện vào A |
| Lượt 2 | A | Nhận được lịch sử A đang được giữ |
| Lượt 3 | B | Không tự truy xuất lịch sử A |
| Người dùng khác gọi ID A | A nhưng không có quyền | Bị từ chối ở tầng ứng dụng trước khi đọc |

**ID không phải cơ chế xác thực.** Không tin tưởng một ID bất kỳ mà client gửi lên nếu server chưa xác minh nó thuộc người dùng/tenant tương ứng.

## 7. Kiểm tra bộ nhớ sau khi gọi Advisor

Để phân biệt mô hình thực sự có lịch sử với việc mô hình chỉ đoán đúng, đọc danh sách `Message` trong cùng bean ChatMemory đã truyền cho Advisor:

~~~java
import java.util.List;
import org.springframework.ai.chat.messages.Message;

List<Message> messages = chatMemory.get(conversationId);

System.out.println("Số message còn trong bộ nhớ: " + messages.size());
for (Message message : messages) {
    System.out.println(message.getMessageType());
}
~~~

Trong hội thoại đơn giản, bạn thường thấy các `UserMessage` và `AssistantMessage` theo thứ tự từ cũ đến mới. Số lượng và loại thực tế phụ thuộc luồng xử lý, system messages, tool calling và chính sách cắt cửa sổ.

Có thể kiểm tra riêng logic lưu/đọc `ChatMemory` mà không cần gọi mô hình:

~~~java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

ChatMemory memory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(new InMemoryChatMemoryRepository())
    .maxMessages(10)
    .build();

String id = "memory-check-001";

memory.add(id, List.of(
    new UserMessage("Mã học tập là Q7M-42."),
    new AssistantMessage("Tôi ghi nhận Q7M-42.")
));

List<Message> saved = memory.get(id);
System.out.println(saved.size()); // 2 nếu không có thao tác nào khác

memory.clear(id);
System.out.println(memory.get(id).isEmpty()); // true
~~~

Ví dụ riêng lẻ này chứng minh `ChatMemory` hoạt động; muốn kiểm thử `MessageChatMemoryAdvisor` phải gọi một ChatClient **có gắn Advisor** rồi đọc cùng một ChatMemory để xác nhận thay đổi.

Trong môi trường thật, hạn chế log toàn bộ nội dung của `getText()` vì hội thoại có thể chứa dữ liệu nhạy cảm.

## 8. Giới hạn cửa sổ maxMessages

`MessageWindowChatMemory` thường được dùng để tránh gửi lịch sử quá dài:

~~~java
ChatMemory memory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(repository)
    .maxMessages(20)
    .build();
~~~

Cần hiểu rõ:

- `maxMessages(20)` giới hạn số `Message` trong bộ nhớ cửa sổ, không phải 20 lượt hay 20 token.
- Một lượt có thể chứa nhiều message, đặc biệt ở luồng tool calling.
- Trong Spring AI 2.1.0, tài liệu mô tả ưu tiên giữ `SystemMessage` và loại bỏ theo **ranh giới lượt hoàn chỉnh** khi cắt cửa sổ; số message giữ lại có thể thấp hơn giới hạn. Hành vi chi tiết cần đối chiếu phiên bản thư viện đang chạy.
- Một message rất dài vẫn chỉ được tính là một đối tượng, nên maxMessages không bảo đảm tổng token dưới mức giới hạn của model.
- Khi thông điệp cũ bị loại, mô hình không thể dựa vào thông tin đó nếu ứng dụng không có cơ chế bổ sung.

Đối với thông tin cần giữ lâu, có thể kết hợp bản tóm tắt, kho dữ liệu cấu trúc hoặc **Vector Store** truy xuất ngữ nghĩa. `MessageChatMemoryAdvisor` tự nó không tạo embedding hoặc tự tìm kiếm vector.

### 8.1. Phân biệt Chat Memory và bản ghi hội thoại đầy đủ

`ChatMemory` tập trung vào dữ liệu cần thiết cho ngữ cảnh hiện tại, không phải giải pháp bảo đảm lưu transcript vĩnh viễn. Nếu ứng dụng cần lưu toàn bộ phiên để phục vụ giao diện, hỗ trợ khách hàng hay kiểm toán, nên thiết kế kho lịch sử riêng với phân quyền và quy định xóa phù hợp.

## 9. MessageChatMemoryAdvisor so với những cơ chế khác

| Phương án | Cách đưa thông tin vào yêu cầu | Mục đích |
|---|---|---|
| **MessageChatMemoryAdvisor** | Đưa các đối tượng `Message` từ `ChatMemory` vào prompt | Duy trì mạch hội thoại gần đây theo conversation ID |
| **VectorStoreChatMemoryAdvisor** | Truy xuất dữ liệu liên quan từ Vector Store rồi bổ sung vào system text | Gợi lại dữ kiện xa trong lịch sử hoặc kho ngữ nghĩa |
| Tự dùng `ChatMemory` với `ChatModel` | Code ứng dụng tự đọc/ghi và tạo `Prompt` | Kiểm soát thủ công, không dùng ChatClient Advisor |
| **Session Memory** | Xây ngữ cảnh từ log sự kiện lưu theo session | Kiến trúc khuyến nghị cho ứng dụng mới trên Spring AI 2.1+ |

Khi dùng MessageChatMemoryAdvisor, thông điệp cũ vẫn giữ vai trò user/assistant/system ở mức đối tượng `Message`. Điều này khác với cách dồn toàn bộ lịch sử thành một chuỗi ký tự trong system prompt.

### 9.1. Lưu tool calls và message trung gian

Trong Spring AI 1.x, các bước trung gian của tool calling không được lưu như một transcript sự kiện đầy đủ bởi Memory Advisor thông thường. Ở Spring AI 2.x, vị trí Memory Advisor so với `ToolCallingAdvisor` tác động đến những message mà Advisor nhìn thấy; mặc định phù hợp với việc lưu câu hỏi và phản hồi cuối.

Không nên giả định mọi repository đều tuần tự hóa đầy đủ `ToolResponseMessage` hoặc `AssistantMessage` chứa tool calls. Nếu ứng dụng cần lịch sử công cụ chính xác, phải kiểm tra khả năng của repository và xem xét Session Memory.

## 10. Lỗi thường gặp

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Lượt hai “quên” lượt đầu | ChatClient chưa gắn Advisor hoặc đi qua ChatClient khác | Kiểm tra `defaultAdvisors(...)` và bean đang sử dụng |
| Thiếu conversation ID | Không gọi `.advisors(a -> a.param(...))` ở lượt hiện tại | Truyền key `ChatMemory.CONVERSATION_ID` cho từng request |
| Không thể khởi tạo Advisor | Truyền `ChatMemoryRepository` thay cho `ChatMemory` | Dùng `MessageWindowChatMemory.builder().chatMemoryRepository(...).build()` trước |
| Lịch sử A lẫn sang B | Dùng chung ID cố định hoặc thiếu phân quyền | Sinh ID riêng và kiểm tra ownership trên server |
| Mất lịch sử sau restart | Kho lưu RAM | Dùng repository bền vững nếu nghiệp vụ cần |
| Dữ kiện cũ không còn | Đã vượt cửa sổ message | Kiểm tra `maxMessages`, bổ sung tóm tắt hoặc truy xuất |
| Bộ nhớ có dữ liệu nhưng mô hình không thấy | Advisor không chạy, sai ID hoặc ngữ cảnh được xử lý khác dự kiến | Quan sát các Message được đưa vào prompt, kiểm tra chain |
| Sinh Advisor và RAM repository mới ở mọi request | Các request dùng những kho lưu độc lập | Quản lý cùng repository/ChatMemory như bean dùng chung |
| Thông tin cũ và mới mâu thuẫn | Chưa có chính sách cập nhật dữ kiện | Quản lý thời điểm hiệu lực và nguồn xác nhận |
| Chi phí token tăng | Lịch sử dài và tài liệu truy xuất nhiều | Đo token thực tế, độ trễ, chất lượng; điều chỉnh chiến lược |

Để kiểm chứng khả năng nhớ, dùng một dữ kiện tùy ý như mã `Q7M-42`, rồi đọc trực tiếp `chatMemory.get(id)` sau từng lượt. Câu trả lời đoán đúng không đủ chứng minh đã lưu và đưa đúng lịch sử vào prompt.

## 11. Advisor chain và lựa chọn cấu hình nâng cao

Builder cơ bản đã đủ cho hầu hết bài thực hành:

~~~java
MessageChatMemoryAdvisor advisor =
    MessageChatMemoryAdvisor.builder(chatMemory).build();
~~~

Một số phiên bản có tùy chọn `order(int)` để điều chỉnh thứ tự xử lý Advisor. Trong ChatClient có thể đồng thời có Advisor bộ nhớ, Advisor RAG và Advisor quan sát. Thứ tự thực thi có thể quyết định RAG truy xuất theo câu hỏi gốc hay câu hỏi đã được bổ sung lịch sử và ảnh hưởng tới việc lưu các bước tool calling.

~~~text
ChatClient
  |-- MessageChatMemoryAdvisor
  |-- Retrieval Advisor
  |-- Observability Advisor
  +-- Chat Model
~~~

Không cần thay đổi thứ tự chỉ để khởi tạo MessageChatMemoryAdvisor. Nếu điều chỉnh `order`, hãy kiểm tra hành vi trong cả chiều request và response, nhất là khi dùng streaming hay tool calling.

## 12. Quyền riêng tư, chi phí và tính nhất quán

### 12.1. Tách dữ liệu theo người dùng và hội thoại

`conversationId` cần được kiểm soát ở phía server. Khi nhận request, ứng dụng xác thực người dùng, xác minh họ có quyền với ID đã chọn, sau đó mới truyền ID vào Advisor context. ID khó đoán chỉ giảm nguy cơ dò quét, không thay thế kiểm tra quyền.

### 12.2. Lưu trữ và xóa dữ liệu

ChatMemoryRepository có thể chứa tên, email hoặc nội dung nghiệp vụ. Nên có chính sách lưu/xóa, giới hạn quyền truy cập kho dữ liệu và hạn chế ghi log nội dung. Nếu dùng thêm cache, summary hoặc Vector Store, xóa thông điệp khỏi ChatMemoryRepository không tự xóa bản sao ở các nơi khác.

### 12.3. Nhiều yêu cầu cùng ghi một hội thoại

Hai request đồng thời cùng cập nhật một conversation ID có thể làm thứ tự message không còn như dự kiến hoặc gây mất cập nhật, tùy repository và chiến lược ghi. Hãy xác định yêu cầu nhất quán của ứng dụng rồi áp dụng đồng bộ/transaction phù hợp.

### 12.4. Kiểm soát token và độ trễ

Advisor tăng khả năng trả lời theo ngữ cảnh, nhưng đưa thêm message vào prompt có thể tăng chi phí. `maxMessages` là giới hạn theo số message; bạn vẫn cần quan sát token, độ trễ, độ chính xác của câu trả lời và số message thực sự được gửi.

## 13. Bài thực hành

### Bài A — Xây dựng đầy đủ ChatMemory và Advisor

Tạo repository trong RAM, tạo `MessageWindowChatMemory` với `maxMessages(12)`, sau đó khởi tạo `MessageChatMemoryAdvisor.builder(chatMemory).build()`. Gắn Advisor vào ChatClient và thực hiện hai lượt dùng cùng ID: lượt 1 chứa thông tin “35 phút”, lượt 2 hỏi lại thời lượng.

**Tiêu chí đạt:** ChatClient gọi được mô hình; dữ kiện còn xuất hiện trong danh sách message được quản lý; không cần tự ghép lịch sử vào prompt ở mỗi lần gọi.

### Bài B — Tách conversation ID

Tạo hai ID khác nhau, chỉ đưa mã học tập `Q7M-42` vào ID A. Hỏi về mã đó trong B. Đọc danh sách `chatMemory.get(A)` và `chatMemory.get(B)` để so sánh.

**Tiêu chí đạt:** không nhầm lịch sử giữa A và B; hiểu vì sao cùng một repository có thể chứa nhiều cuộc trò chuyện.

### Bài C — Thử sai cấu hình

Bỏ tham số `ChatMemory.CONVERSATION_ID` ở một request; quan sát lỗi Advisor. Tiếp theo, thử gửi ID qua biến mẫu `{conversationId}` trong user message rồi giải thích vì sao Advisor vẫn không có key context.

**Tiêu chí đạt:** chỉ ra đúng API cần truyền ID và mô tả khác nhau giữa Advisor context và prompt template.

### Bài D — Lưu bền vững và cửa sổ

Thay repository RAM bằng JDBC được cấu hình đúng, khởi động lại dịch vụ và dùng lại cùng ID để đọc lịch sử. Sau đó giới hạn `maxMessages` nhỏ, tạo nhiều lượt và kiểm tra các dữ kiện cũ.

**Tiêu chí đạt:** phân biệt được khả năng lưu qua restart với phạm vi lịch sử mà mô hình được cung cấp.

### Câu hỏi tự kiểm tra

1. Đối số của `MessageChatMemoryAdvisor.builder(...)` là gì? Tại sao không truyền trực tiếp repository?
2. Có Advisor trong ChatClient nhưng không có conversation ID thì điều gì xảy ra?
3. Vì sao phải dùng cùng ID giữa các lượt của một cuộc trò chuyện?
4. `maxMessages(12)` có đồng nghĩa giữ 12 lượt hoặc 12 token không?
5. Điều gì thay đổi khi thay `InMemoryChatMemoryRepository` bằng `JdbcChatMemoryRepository`?
6. `MessageChatMemoryAdvisor` có tự truy xuất thông tin ngữ nghĩa qua Vector Store không?
7. Vì sao không nên dùng `ChatMemory` như một kho lưu toàn bộ transcript phục vụ kiểm toán?
8. Với Spring AI 2.1.0 trở lên, vì sao nên xem xét Session Memory?

## 14. Định hướng nâng cấp lên Session Memory

Theo tài liệu Spring AI 2.1.0, `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` thuộc nhóm deprecated, dự kiến bỏ ở 3.0.0. **Session Memory** tổ chức dữ liệu hội thoại thành log sự kiện append-only, còn phần tạo prompt lấy một view phù hợp của log. Kiến trúc này tách việc lưu lịch sử với việc giới hạn context.

Bảng ánh xạ:

| Chat Memory truyền thống | Session Memory |
|---|---|
| `MessageChatMemoryAdvisor.builder(chatMemory)` | `SessionAdvisors.builder(sessionService)` |
| `ChatMemory.CONVERSATION_ID` | `MemoryAdvisor.CONVERSATION_ID` hoặc `SessionAdvisors.session(id)` |
| `MessageWindowChatMemory.maxMessages` | Window trên Advisor, `EventFilter.lastN` hoặc compaction |
| `chatMemory.get/add/clear` | `sessionService.getActiveMessages/appendMessage/delete` |
| `ChatMemoryRepository` | `SessionRepository` |

Ví dụ định hướng:

~~~java
// Ở dự án đã cấu hình sessionService theo Session Memory.
ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(
        SessionAdvisors.builder(sessionService).build()
    )
    .build();

client.prompt()
    .user("Xin chào")
    .advisors(SessionAdvisors.session(conversationId))
    .call()
    .content();
~~~

Đây là đoạn minh họa cho **dòng API mới**; bạn cần dependency Session Memory đúng phiên bản và session service đã cấu hình. Kho chat memory cũ không tự chia sẻ bảng hoặc dữ liệu với `SessionRepository` mới, nên nếu chuyển ứng dụng đang có lịch sử phải lập kế hoạch migration.

## 15. Tổng kết

Muốn tạo `MessageChatMemoryAdvisor`, hãy xây dựng một `ChatMemory` trước, thường bằng `MessageWindowChatMemory` kết hợp một `ChatMemoryRepository`. Sau đó dùng **`MessageChatMemoryAdvisor.builder(chatMemory).build()`** và đăng ký Advisor vào `ChatClient` bằng `defaultAdvisors(...)`.

Với mỗi lần gọi, ứng dụng truyền **`ChatMemory.CONVERSATION_ID`** vào Advisor context để Advisor truy xuất đúng thông điệp và cập nhật bộ nhớ. Khi triển khai thật, cần kiểm tra phân quyền theo ID, lựa chọn repository, giới hạn cửa sổ, token, xử lý đồng thời và tính nhất quán của dữ kiện. Bộ nhớ dài hạn theo ngữ nghĩa cần chiến lược riêng, chẳng hạn Vector Store.

### Tài liệu tham khảo

- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): cấu hình ChatMemory, MessageChatMemoryAdvisor, conversation ID và Session Memory.
- [Spring AI Reference — Chat Client](https://docs.spring.io/spring-ai/reference/api/chatclient.html): gắn Advisor với ChatClient và thực hiện request.
- [Spring AI Reference — Advisors](https://docs.spring.io/spring-ai/reference/api/advisors.html): thứ tự xử lý và các Advisor tích hợp.
- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tương tác giữa Memory Advisor và vòng gọi công cụ.
- [Spring AI Reference — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): thay đổi hành vi và API trong các bản nâng cấp.

