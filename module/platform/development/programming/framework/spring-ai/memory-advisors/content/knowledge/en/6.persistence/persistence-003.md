# Đọc thông điệp bằng findByConversationId

## 1. Mục tiêu bài học

Trong một trợ lý AI có bộ nhớ, người dùng có thể hỏi liên tiếp: "Tôi đang học Spring Boot" rồi "Hãy gợi ý phần tiếp theo". Ứng dụng cần biết các thông điệp trước đó thuộc cuộc trò chuyện nào và lấy chúng từ nơi lưu trữ.

Ở Spring AI, **ChatMemoryRepository** đảm nhiệm việc lưu và truy xuất thông điệp theo **conversation ID**. Phương thức trọng tâm của bài này là:

~~~java
List<Message> findByConversationId(String conversationId);
~~~

Sau khi học, bạn sẽ:

- Phân biệt **ChatMemoryRepository** (tầng lưu trữ) với **ChatMemory** (chính sách quản lý bộ nhớ) và **Advisor** (đưa lịch sử vào yêu cầu ChatClient).
- Dùng đúng phương thức **findByConversationId** để đọc danh sách **Message** của một cuộc trò chuyện.
- Tự tạo dữ liệu, đọc lại, kiểm tra thứ tự và so sánh với cuộc trò chuyện có ID khác.
- Hiểu quan hệ giữa **saveAll**, **findByConversationId**, **deleteByConversationId** và **findConversationIds**.
- Nhận biết vì sao dữ liệu được đọc từ repository có thể khác toàn bộ lịch sử người dùng từng nhìn thấy.
- Thiết kế thao tác đọc an toàn trong ứng dụng nhiều người dùng, chú ý quyền riêng tư, chi phí và tính nhất quán.

Bài thuộc chương **Kho lưu trữ** của module **SPRING_AI_MEMORY_ADVISORS**. Phạm vi chính là khả năng đọc dữ liệu đã được lưu; kết nối bộ nhớ với ChatClient và Vector Store được giới thiệu để thấy dữ liệu sẽ được dùng ở đâu.

> **Lưu ý phiên bản:** Các ví dụ dùng hệ API **ChatMemory/ChatMemoryRepository** của Spring AI 1.x, trong đó `findByConversationId` được định nghĩa rõ ràng. Theo tài liệu Spring AI hiện hành, hệ API này được đánh dấu deprecated từ **2.1.0** và đang được thay thế bằng **Session Memory**. Khi triển khai dự án mới trên phiên bản mới, cần đối chiếu hướng dẫn migration thay vì mặc định hai API có cùng hợp đồng.

## 2. ChatMemoryRepository nằm ở đâu trong luồng hội thoại?

Một luồng phổ biến gồm ba lớp trách nhiệm:

~~~mermaid
flowchart TD
    U["Người dùng<br/>Gửi câu hỏi + conversation ID"] --> C["ChatClient"]
    C --> A["MessageChatMemoryAdvisor"]
    A --> M["ChatMemory<br/>Quản lý cửa sổ/chiến lược bộ nhớ"]
    M --> R["ChatMemoryRepository<br/>Lưu và đọc danh sách Message"]
    R <--> DB[("In-memory / JDBC / kho lưu trữ khác")]
    M --> A
    A --> L["Chat Model<br/>Nhận ngữ cảnh và tạo trả lời"]
    L --> A
    A --> C
    C --> U
~~~

**ChatMemoryRepository** cung cấp thao tác đọc và ghi vào kho dữ liệu. Nó không tự quyết định lịch sử nào nên xuất hiện trong prompt và không tự gọi mô hình.

**ChatMemory**, ví dụ `MessageWindowChatMemory`, triển khai chiến lược bộ nhớ. Nó có thể giới hạn số thông điệp được giữ, đồng thời dùng repository để lưu kết quả.

**MessageChatMemoryAdvisor** tích hợp ChatMemory vào luồng gọi **ChatClient**. Khi gọi chat ở cùng một conversation ID, Advisor có thể đọc lịch sử và bổ sung vào ngữ cảnh mô hình. Việc gọi riêng `repository.findByConversationId(id)` chỉ **trả dữ liệu cho code Java**; bản thân thao tác đọc này không làm cho mô hình nhớ điều gì.

### Các phương thức cơ bản của ChatMemoryRepository

Ở API Spring AI 1.x, interface có các thao tác sau:

| Phương thức | Trả về | Ý nghĩa |
|---|---|---|
| `findByConversationId(id)` | `List<Message>` | Đọc thông điệp thuộc conversation ID được chỉ định |
| `saveAll(id, messages)` | `void` | **Thay thế** toàn bộ danh sách thông điệp hiện có của ID bằng danh sách cung cấp |
| `deleteByConversationId(id)` | `void` | Xóa các thông điệp của conversation ID |
| `findConversationIds()` | `List<String>` | Liệt kê các conversation ID mà repository quản lý |

**Điểm quan trọng:** `saveAll` không có nghĩa "append thêm một message". Trong hợp đồng API, nó **thay thế** những thông điệp hiện có của cuộc trò chuyện. Nếu tự gọi với danh sách chỉ chứa message mới, bạn có thể làm mất lịch sử cũ trong repository.

## 3. Hợp đồng của findByConversationId

Chữ ký:

~~~java
List<Message> messages = repository.findByConversationId(conversationId);
~~~

Trong đó:

- **repository**: một đối tượng triển khai `ChatMemoryRepository`.
- **conversationId**: `String` dùng để xác định chính xác cuộc trò chuyện muốn đọc.
- **messages**: danh sách các đối tượng thuộc giao diện `org.springframework.ai.chat.messages.Message`. Ví dụ phổ biến là `UserMessage`, `AssistantMessage`, `SystemMessage`.

Đây là thao tác **đọc**: nó không tạo câu trả lời từ mô hình, không tự thêm thông điệp và không tự tóm tắt lịch sử.

### Conversation ID là ranh giới truy xuất

~~~text
Repository
├─ conversation-id = "java-001"
│  ├─ UserMessage("Tôi học Spring Boot")
│  └─ AssistantMessage("Ta bắt đầu từ dependency injection")
└─ conversation-id = "java-002"
   ├─ UserMessage("Tôi học PostgreSQL")
   └─ AssistantMessage("Ta bắt đầu từ SQL cơ bản")
~~~

Nếu gọi:

~~~java
repository.findByConversationId("java-001");
~~~

thì mục tiêu là đọc các thông điệp được lưu dưới khóa `java-001`, không phải thông điệp của `java-002`.

Trong ứng dụng thật, ID phải được gắn với chủ sở hữu ở phía máy chủ; API repository **không tự xác thực người gọi**. Nếu một người biết ID của cuộc trò chuyện khác, việc ứng dụng cho phép họ truyền ID đó trực tiếp vào repository có thể làm lộ dữ liệu.

### Nếu chưa có thông điệp thì sao?

Với triển khai `InMemoryChatMemoryRepository`, một ID chưa được lưu sẽ cho kết quả danh sách rỗng. Ở tầng nghiệp vụ, hãy kiểm tra `isEmpty()` trước khi hiển thị.

~~~java
List<Message> messages = repository.findByConversationId("chua-co-du-lieu");
if (messages.isEmpty()) {
    System.out.println("Chưa có thông điệp được lưu cho cuộc trò chuyện này.");
}
~~~

**Danh sách rỗng không chứng minh ID hợp lệ hoặc người gọi có quyền truy cập**; nó chỉ cho biết lần đọc không trả về thông điệp.

## 4. Thực hành 1: ghi dữ liệu mẫu rồi đọc bằng findByConversationId

Để tách việc truy xuất dữ liệu khỏi hành vi của mô hình AI, ví dụ đầu tiên chỉ dùng repository trong bộ nhớ tiến trình. Không cần API key, model hay mạng.

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

public class RepositoryReadDemo {

    public static void main(String[] args) {
        ChatMemoryRepository repository = new InMemoryChatMemoryRepository();

        String javaConversation = "java-learning-001";
        String sqlConversation = "sql-learning-002";

        // saveAll thay thế toàn bộ danh sách thông điệp của mỗi ID.
        repository.saveAll(javaConversation, List.of(
            new UserMessage("Tôi đang học Spring Boot."),
            new AssistantMessage("Hãy tìm hiểu dependency injection trước."),
            new UserMessage("Tôi học 30 phút mỗi ngày.")
        ));

        repository.saveAll(sqlConversation, List.of(
            new UserMessage("Tôi đang học PostgreSQL."),
            new AssistantMessage("Ta có thể bắt đầu với SELECT.")
        ));

        // Chỉ đọc các thông điệp của cuộc trò chuyện Java.
        List<Message> javaMessages =
            repository.findByConversationId(javaConversation);

        System.out.println("Số thông điệp Java: " + javaMessages.size());
        for (Message message : javaMessages) {
            System.out.println(message.getMessageType()
                + ": " + message.getText());
        }

        List<Message> sqlMessages =
            repository.findByConversationId(sqlConversation);

        System.out.println("Số thông điệp SQL: " + sqlMessages.size());
    }
}
~~~

**Kết quả kỳ vọng** khi dùng `InMemoryChatMemoryRepository` với dữ liệu trên:

~~~text
Số thông điệp Java: 3
USER: Tôi đang học Spring Boot.
ASSISTANT: Hãy tìm hiểu dependency injection trước.
USER: Tôi học 30 phút mỗi ngày.
Số thông điệp SQL: 2
~~~

Điều cần quan sát:

1. `findByConversationId(javaConversation)` trả về **ba** thông điệp đã lưu cho ID Java.
2. Danh sách giữ thông tin về **loại thông điệp** qua `getMessageType()` và nội dung văn bản qua `getText()`.
3. Lời gọi đọc ID SQL trả về hai thông điệp khác; việc dùng chung một repository không làm trộn hai cuộc trò chuyện.
4. Ở ví dụ này, danh sách Java chưa tạo thành hai lượt hỏi đáp hoàn chỉnh vì thông điệp cuối là `UserMessage`. Repository lưu **message**, không bắt buộc mỗi lượt phải có đủ cặp User/Assistant.

**Cẩn trọng khi ghi log:** việc in toàn bộ `getText()` chỉ phù hợp với dữ liệu giả lập hoặc môi trường học tập; trong dịch vụ thật, nội dung có thể chứa thông tin nhạy cảm.

## 5. Thực hành 2: phân biệt đọc, ghi thay thế và xóa

Một lỗi phổ biến là gọi `saveAll` với đúng một thông điệp mới rồi tưởng repository sẽ nối vào lịch sử cũ.

Giả sử repository đang có ba thông điệp của `java-learning-001`, tiếp tục thao tác:

~~~java
// Ví dụ nối tiếp Thực hành 1, dùng cùng repository và javaConversation.
repository.saveAll(javaConversation, List.of(
    new UserMessage("Tôi sẽ chuyển sang học Java Streams.")
));

List<Message> afterReplace =
    repository.findByConversationId(javaConversation);

System.out.println(afterReplace.size()); // 1
System.out.println(afterReplace.get(0).getText());
// Tôi sẽ chuyển sang học Java Streams.
~~~

**Vì sao chỉ còn một message?** Vì `saveAll` **thay thế** danh sách cũ bằng danh sách mới. Nếu cần thao tác thêm thông điệp theo chính sách bộ nhớ, hãy làm việc qua **ChatMemory.add(...)** thay vì tự giả định `saveAll` là append.

Thao tác xóa:

~~~java
repository.deleteByConversationId(javaConversation);

List<Message> afterDelete =
    repository.findByConversationId(javaConversation);

System.out.println(afterDelete.isEmpty()); // true với InMemoryChatMemoryRepository
~~~

Một số lưu ý:

- `findConversationIds()` dùng để tìm danh sách ID, nhưng không đồng nghĩa đó là danh sách **được phép hiển thị cho bất kỳ người dùng nào**.
- Đọc danh sách thông điệp không đảm bảo có một **bản sao lịch sử đầy đủ vĩnh viễn**. Nếu ChatMemory đã cắt bớt khi lưu, repository chỉ còn dữ liệu mà chiến lược bộ nhớ quyết định lưu.
- Gọi `saveAll` từ nhiều luồng xử lý đồng thời có thể gây xung đột theo kiểu ghi thay thế. Ứng dụng cần chính sách đồng bộ hoặc kiểm soát phiên bản khi cho phép cập nhật đồng thời cùng ID.

## 6. Thực hành 3: đọc dữ liệu do ChatMemory quản lý

Trong ứng dụng Spring AI, thông điệp thường được ghi qua `ChatMemory` chứ không thao tác trực tiếp với repository. Ví dụ sau dùng chung một repository cho cả **MessageWindowChatMemory** và thao tác kiểm tra dữ liệu đã lưu.

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

ChatMemoryRepository repository = new InMemoryChatMemoryRepository();

ChatMemory memory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(repository)
    .maxMessages(10)
    .build();

String conversationId = "learning-plan-001";

memory.add(conversationId, List.of(
    new UserMessage("Tôi có 45 phút học Java mỗi tối."),
    new AssistantMessage("Tôi sẽ gợi ý kế hoạch phù hợp.")
));

// Đọc qua giao diện quản lý bộ nhớ.
List<Message> viaMemory = memory.get(conversationId);

// Đọc trực tiếp thông điệp đã lưu trong repository.
List<Message> viaRepository =
    repository.findByConversationId(conversationId);

System.out.println("Qua ChatMemory: " + viaMemory.size());
System.out.println("Qua repository: " + viaRepository.size());
~~~

Trong ví dụ đơn giản này, cả hai lần đọc đều có thể trả về hai thông điệp. Hai API vẫn có **ý nghĩa khác nhau**:

| API | Trách nhiệm | Dùng khi nào? |
|---|---|---|
| `memory.get(conversationId)` | Đọc thông điệp dưới góc nhìn của **chiến lược bộ nhớ** | Khi xây dựng ngữ cảnh cho mô hình hoặc logic dựa trên bộ nhớ |
| `repository.findByConversationId(conversationId)` | Đọc trực tiếp danh sách **đã được lưu ở repository** | Khi kiểm tra kho lưu trữ hoặc xây tính năng đọc dữ liệu có kiểm soát |

Nếu dùng `MessageWindowChatMemory`, các message cũ có thể đã bị loại trong lúc cập nhật bộ nhớ. Đọc trực tiếp repository **không có nghĩa vượt qua được chính sách cắt cửa sổ để lấy lại lịch sử đã bị xóa khỏi kho**.

Ví dụ: một trợ lý lưu thông điệp với `maxMessages(10)`, sau đó trò chuyện hàng trăm lượt. Danh sách trả về có thể chỉ là phần lịch sử đang được duy trì, không phải hàng trăm lượt đầy đủ.

## 7. Đọc repository sau khi dùng ChatClient và Advisor

Ở trường hợp ChatClient được cấu hình `MessageChatMemoryAdvisor`, Advisor lấy và cập nhật thông điệp qua `ChatMemory` tương ứng. Repository vẫn có thể được đọc sau lời gọi để kiểm tra nội dung đã ghi.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;

// Giả sử chatModel đã được cấu hình và memory dùng chung repository ở mục 6.
ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(MessageChatMemoryAdvisor.builder(memory).build())
    .build();

String answer = client.prompt()
    .user("Tôi có bao nhiêu phút học Java mỗi tối?")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();

List<Message> saved =
    repository.findByConversationId(conversationId);

System.out.println("Số message đang lưu: " + saved.size());
~~~

Ở đây:

- `ChatClient` gửi câu hỏi mới đến mô hình.
- `MessageChatMemoryAdvisor` dùng **conversation ID** để liên hệ với `ChatMemory`.
- `ChatMemory` sử dụng repository đã cấu hình để quản lý dữ liệu.
- `findByConversationId` chỉ **kiểm tra dữ liệu sau thao tác**; nó không tự gọi lại mô hình.

**Cần dùng cùng repository và đúng conversation ID.** Nếu bạn tạo một `new InMemoryChatMemoryRepository()` độc lập để đọc sau lời gọi, đối tượng mới không chia sẻ dữ liệu đang ở repository cũ.

Bộ nhớ hội thoại cho mô hình không đồng nghĩa với hồ sơ lịch sử dùng để hiển thị UI, audit hoặc thống kê. Nếu cần bản ghi đầy đủ, nên thiết kế một **kho lưu lịch sử riêng** thay vì phụ thuộc vào repository có chính sách loại bớt message.

## 8. Đọc từ bộ nhớ tiến trình và từ kho lưu bền vững

Phương thức `findByConversationId` là một phần của interface chung. Triển khai repository quyết định dữ liệu đến từ đâu.

| Kiểu lưu trữ | Đặc điểm đọc | Trường hợp phù hợp |
|---|---|---|
| `InMemoryChatMemoryRepository` | Đọc từ dữ liệu trong RAM của tiến trình hiện tại | Demo, bài tập, thử nghiệm đơn giản |
| `JdbcChatMemoryRepository` | Đọc dữ liệu từ cơ sở dữ liệu quan hệ qua JDBC | Ứng dụng cần lưu bền vững và chia sẻ qua nhiều lần khởi động |
| Repository dùng MongoDB, Cassandra hoặc Neo4j | Đọc từ kho tương ứng, tùy module và phiên bản Spring AI | Khi ứng dụng đã chọn công nghệ dữ liệu đó |

Ở repository trong RAM, việc tạo một đối tượng mới hoặc khởi động lại ứng dụng thường không khôi phục được hội thoại cũ. Với cơ sở dữ liệu bền vững, khả năng khôi phục còn phụ thuộc kết nối, schema, giao dịch, chính sách lưu dữ liệu và chiến lược ChatMemory.

**Thứ tự thông điệp quan trọng.** LLM cần đọc lịch sử theo thứ tự từ cũ đến mới. Với `JdbcChatMemoryRepository` trong tài liệu hiện hành, thông điệp được truy xuất theo thứ tự tăng dần của thứ tự lưu; tuy nhiên khi đổi triển khai hoặc dùng repository tự viết, hãy kiểm tra và duy trì rõ quy tắc sắp xếp.

Ngoài ra, khả năng lưu **tool call** và các loại message chuyên biệt có thể khác nhau giữa repository và phiên bản. Không nên kết luận "đã lưu" chỉ từ việc Advisor xử lý thành công. Hãy kiểm tra danh sách thực sự nhận được từ `findByConversationId` trong kịch bản ứng dụng.

## 9. Quyền riêng tư, phân quyền và tính nhất quán khi đọc lịch sử

Đọc lịch sử hội thoại có vẻ chỉ là thao tác truy vấn, nhưng dữ liệu có thể gồm email, số điện thoại, nội dung tài liệu nội bộ, hoặc chỉ dẫn dành riêng cho người dùng. Vì vậy, API đọc lịch sử phải có ranh giới bảo mật rõ ràng.

### 9.1. Xác thực và kiểm tra quyền sở hữu trước khi đọc

Giả sử client gửi request:

~~~http
GET /api/conversations/learning-plan-001/messages
Authorization: Bearer <access-token>
~~~

Luồng xử lý hợp lý ở phía server là:

1. Xác thực người gọi.
2. Kiểm tra conversation ID thuộc người dùng hoặc người dùng có quyền truy cập.
3. Chỉ khi được phép, gọi `repository.findByConversationId(conversationId)`.
4. Chuyển dữ liệu sang DTO cần hiển thị; không gửi bừa metadata hoặc nội dung nhạy cảm.
5. Áp dụng giới hạn số kết quả, hạn chế log nội dung và chính sách lưu/xóa.

~~~text
Request + người dùng đã xác thực
    │
    ▼
Kiểm tra quyền trên conversation ID
    ├── Không được phép → Từ chối truy cập
    └── Được phép
          │
          ▼
repository.findByConversationId(id)
          │
          ▼
Lọc trường + trả dữ liệu được phép hiển thị
~~~

**Không dùng conversation ID làm token truy cập bí mật.** Việc sinh ID khó đoán giúp giảm nguy cơ dò quét, nhưng không thay cho kiểm tra quyền.

### 9.2. Tránh trộn dữ liệu giữa người dùng

Một lỗi nguy hiểm là dùng chung ID cố định như `"default"` cho toàn bộ khách hàng. Khi đó các cuộc trò chuyện có thể đọc hoặc ghi vào cùng một luồng. Hãy tạo ID riêng cho từng cuộc trò chuyện, ràng buộc nó với danh tính/phiên ở server và xác minh phân quyền ở mọi thao tác.

### 9.3. Quan sát dữ liệu mà không làm lộ nội dung

Khi debug, ưu tiên log các trường như số message, loại message, ID truy vết đã được che hoặc băm phù hợp, thời gian truy vấn và trạng thái lỗi. Tránh in toàn văn `Message.getText()` của người dùng lên log tập trung.

Nếu ứng dụng lưu nội dung hội thoại vào cả ChatMemoryRepository và Vector Store, thao tác xóa lịch sử có thể cần xử lý thêm các bản nhúng, bản tóm tắt, cache hoặc bản ghi bổ trợ. Xóa một nơi lưu không tự động xóa dữ liệu ở các hệ thống khác.

### 9.4. Đọc dữ liệu trong môi trường nhiều request đồng thời

Hai request cùng thao tác `saveAll` cho một ID có thể khiến lần ghi cuối thay thế kết quả của lần trước. Các thao tác đọc và ghi đồng thời cần chính sách đồng bộ phù hợp, nhất là với tác vụ streaming hoặc nhiều worker cập nhật cùng một cuộc trò chuyện.

Đừng giả định hai lần đọc liên tiếp luôn trả về nội dung giống nhau khi có request đang ghi hoặc cơ chế hết hạn dữ liệu.

## 10. Lỗi thường gặp và cách kiểm tra

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `findByConversationId` trả về danh sách rỗng | Sai ID, chưa ghi dữ liệu, lịch sử bị xóa, đang đọc repository khác | So khớp ID và đối tượng repository; kiểm tra đường ghi |
| Đọc được ít message hơn kỳ vọng | `MessageWindowChatMemory` đã loại thông điệp cũ; `saveAll` đã ghi thay thế | Kiểm tra maxMessages, các lần ghi và dữ liệu còn lại |
| Lịch sử của người dùng A xuất hiện ở B | Dùng trùng ID hoặc thiếu kiểm tra quyền | Sinh ID theo conversation, gắn owner và kiểm tra phân quyền |
| Đọc sau restart không còn dữ liệu | Dùng repository trong RAM | Chuyển sang repository lưu bền vững nếu nghiệp vụ cần |
| Trình tự hiển thị sai | Repository tùy biến không duy trì thứ tự, hoặc UI sắp xếp không đúng | Kiểm tra thứ tự từ cũ đến mới và quy tắc timestamp/sequence |
| Mô hình không nhớ dù repository có dữ liệu | ChatClient không dùng đúng Advisor/ChatMemory/conversation ID | Kiểm tra cấu hình Advisor và dữ liệu thực được đưa vào prompt |

Lưu ý: Một API trả về `List<Message>` không mặc nhiên cung cấp phân trang, bộ lọc theo ngày hay truy vấn trên nội dung. Khi số lượng dữ liệu lớn, có thể cần xây repository mở rộng hoặc hệ lưu lịch sử chuyên biệt để đáp ứng nghiệp vụ.

## 11. Bài tập ứng dụng

Xây dựng một dịch vụ nhỏ ghi và đọc lịch sử học tập cho hai người dùng khác nhau. Không cần gọi mô hình ở bước đầu.

**Yêu cầu:**

1. Tạo một `ChatMemoryRepository` dùng RAM và hai conversation ID riêng.
2. Dùng `saveAll` để lưu ba message cho cuộc trò chuyện A và hai message cho B.
3. Gọi `findByConversationId(A)` và `findByConversationId(B)` để xác nhận số lượng, vai trò và nội dung không bị trộn.
4. Tạo danh sách mới gồm một message, gọi `saveAll(A, newMessages)` rồi quan sát danh sách A thay đổi từ ba xuống một message.
5. Gọi `deleteByConversationId(B)` rồi kiểm tra kết quả đọc B.
6. Kết nối `MessageWindowChatMemory` với repository, đặt `maxMessages` nhỏ và thêm nhiều message để so sánh những gì `memory.get` và `repository.findByConversationId` đọc được.
7. Giả lập tình huống người dùng A yêu cầu đọc ID của B: bổ sung kiểm tra quyền trước khi gọi repository.

**Câu hỏi tự kiểm tra**

- `findByConversationId` trả về đối tượng gì? Phương thức đó có tự gọi ChatClient không?
- Vì sao `saveAll(id, List.of(newMessage))` có thể làm mất các message cũ?
- Vì sao `ChatMemoryRepository` không nên được coi là nguồn bảo đảm lưu **toàn bộ** transcript khi ứng dụng dùng cửa sổ thông điệp?
- Làm thế nào để kiểm tra một API đọc lịch sử không làm lộ dữ liệu giữa hai người dùng?
- Trong ứng dụng cần nhớ dữ kiện lâu dài bằng Vector Store, việc đọc message từ ChatMemoryRepository có tự động thực hiện truy vấn vector không?

## 12. Tổng kết

**`ChatMemoryRepository.findByConversationId(conversationId)` là thao tác đọc `List<Message>` đã được lưu cho một conversation ID cụ thể.** Nó giúp kiểm tra và truy xuất dữ liệu hội thoại, nhưng không tự quản lý prompt hoặc cung cấp ký ức cho mô hình.

Trong Spring AI, **ChatMemory** đảm nhiệm chiến lược giữ thông điệp, **ChatMemoryRepository** phụ trách lưu/truy xuất và **MessageChatMemoryAdvisor** giúp ChatClient sử dụng bộ nhớ đúng lúc. `saveAll` thay thế danh sách hiện có; chính sách cửa sổ có thể làm mất phần lịch sử cũ trong repository. Khi đưa chức năng đọc lịch sử vào sản phẩm, cần kiểm soát conversation ID, quyền truy cập, lựa chọn kho lưu bền vững, tính nhất quán dữ liệu, chi phí và chính sách xóa.

### Tài liệu tham khảo

- [Spring AI 1.1.4 API — ChatMemoryRepository](https://docs.spring.io/spring-ai/docs/1.1.4/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html): chữ ký và hợp đồng của bốn phương thức repository.
- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): cơ chế ChatMemory, repository, Advisor, cấu hình lưu trữ và hướng dẫn chuyển sang Session Memory trên các phiên bản mới.

