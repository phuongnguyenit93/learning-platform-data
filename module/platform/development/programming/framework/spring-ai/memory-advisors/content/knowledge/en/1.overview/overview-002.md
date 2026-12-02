# Phân biệt bộ nhớ ngữ cảnh, lịch sử đầy đủ và tri thức của mô hình

Khi xây dựng chatbot với Spring AI, câu “AI có nhớ những gì người dùng đã nói không?” thực ra gồm nhiều câu hỏi khác nhau: mô hình **đang được nhìn thấy thông tin nào**, ứng dụng **còn lưu những thông điệp nào**, và mô hình **vốn đã biết những gì**. Nhầm lẫn ba khái niệm này có thể làm chatbot quên thông tin quan trọng, trả lời sai về những lần trao đổi trước, lưu quá nhiều dữ liệu cá nhân hoặc tiêu tốn token không cần thiết.

Bài học này đặt các khái niệm vào bối cảnh `ChatClient`, `ChatMemory`, `ChatMemoryRepository` và các Advisor của Spring AI; đồng thời giới thiệu bộ nhớ ngữ nghĩa với Vector Store và sự chuyển dịch sang Session Memory ở các phiên bản mới.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **ngữ cảnh gửi đến mô hình**, **bộ nhớ ngữ cảnh hội thoại (chat memory)**, **lịch sử đầy đủ (chat history)** và **tri thức tham số (parametric knowledge)** của mô hình.
2. Giải thích vì sao `ChatMemoryRepository` có thể lưu dữ liệu trong cơ sở dữ liệu mà vẫn **không bảo đảm** giữ được toàn bộ lịch sử.
3. Xác định trách nhiệm của `ChatMemory`, `MessageWindowChatMemory`, Advisor và `ChatClient` trong một lượt hỏi đáp.
4. Chọn giữa cửa sổ thông điệp gần đây, lưu vết đầy đủ và truy hồi ngữ nghĩa khi thiết kế ứng dụng thực tế.
5. Nhận diện tác động đến quyền riêng tư, tính đúng đắn, chi phí token và khả năng truy xuất.

## 2. Một tình huống xuyên suốt

Giả sử bạn xây dựng trợ lý học lập trình bằng Spring AI. Người học trao đổi trong cùng một cuộc hội thoại:

| Thời điểm | Nội dung người học nói |
| --- | --- |
| Lượt 1 | “Mình đang dùng Java 17.” |
| Lượt 2 | “Mình mới bắt đầu với Spring AI.” |
| Lượt 3 | “Hãy giải thích bằng ví dụ Java ngắn.” |
| Lượt 4–30 | Trao đổi nhiều câu hỏi về prompt, ChatClient và Advisor. |
| Lượt 31 | “Hãy nhắc lại phiên bản Java mình nói lúc đầu.” |

Ở lượt 31, kết quả phụ thuộc vào kiến trúc:

- **Chỉ gửi câu hỏi mới:** mô hình không có căn cứ để biết người học từng nói “Java 17”.
- **Bộ nhớ cửa sổ gần đây:** các lượt 1–3 có thể đã bị loại khỏi bộ nhớ. Việc thông điệp từng xuất hiện trong cùng `conversationId` không có nghĩa nó còn nằm trong prompt.
- **Lịch sử đầy đủ:** ứng dụng có thể tìm chính xác lượt 1 trong kho lưu trữ, rồi đưa đoạn liên quan trở lại prompt.
- **Bộ nhớ ngữ nghĩa:** một hệ thống truy hồi có thể tìm lại thông tin “người học dùng Java 17” dù nó nằm ở lượt rất xa, nếu thông tin đó đã được lập chỉ mục và được truy hồi đúng.
- **Tri thức của mô hình:** mô hình có thể giải thích Java 17 là gì, nhưng không thể tự suy ra người học này đã nói mình dùng phiên bản nào.

Đây là điểm mấu chốt: **“đã từng nói”, “còn được lưu”, “được truy hồi” và “đang có trong prompt” là bốn trạng thái khác nhau**.

## 3. Bốn lớp thông tin cần phân biệt

### 3.1. Ngữ cảnh đầu vào của một lần gọi (context / prompt)

Ngữ cảnh là tập thông tin mà mô hình **nhận được trong lần suy luận hiện tại**. Nó có thể bao gồm system instructions, câu hỏi hiện tại, một số thông điệp cũ, nội dung truy hồi từ kho tài liệu và kết quả của công cụ.

Mô hình chỉ có thể trực tiếp sử dụng nội dung được đưa vào ngữ cảnh của lần gọi, cùng với tri thức đã học trong trọng số của nó. Một lần gọi API mới không mặc nhiên mang theo những tin nhắn của lần trước. Cửa sổ ngữ cảnh (context window) của model giới hạn tổng lượng token đầu vào và đầu ra mà model có thể xử lý trong một lần gọi.

**Ngữ cảnh đầu vào không tự động là nơi lưu dữ liệu dài hạn.** Sau khi xử lý xong một request, việc còn giữ được những thông điệp nào phụ thuộc vào ứng dụng và các cơ chế lưu trữ, không phụ thuộc vào việc model “nhớ” nội dung request trước.

### 3.2. Bộ nhớ ngữ cảnh hội thoại (chat memory)

Chat memory là **phần thông tin từ các tương tác trước mà ứng dụng chọn giữ hoặc truy hồi để hỗ trợ lượt hiện tại**. Nó phục vụ chất lượng trả lời: biết người dùng đang nói tiếp vấn đề gì, tránh hỏi lại những dữ kiện gần đây và duy trì mạch hội thoại.

Trong các API `ChatMemory` của Spring AI, `MessageWindowChatMemory` là một chiến lược giữ cửa sổ thông điệp gần đây. Bộ nhớ này có thể được đặt trên repository lưu trong RAM hoặc cơ sở dữ liệu; quy tắc giữ/bỏ thông điệp thuộc về chiến lược memory.

Ví dụ, khi cấu hình `maxMessages(10)`, ứng dụng chủ yếu giữ tối đa 10 **thông điệp** trong phần cửa sổ (không phải 10 lượt hỏi đáp và cũng không phải 10.000 token). Một lượt thông thường có hai thông điệp là user và assistant; riêng lượt dùng tool có thể phức tạp hơn. Phiên bản Spring AI 2.1 điều chỉnh việc loại bỏ theo ranh giới lượt và bảo toàn system messages; vì thế số thông điệp thực tế có thể nhỏ hơn giới hạn đã đặt.

**Dữ liệu bị đẩy ra khỏi cửa sổ không thể được kỳ vọng vẫn còn trong `ChatMemory` chỉ vì repository được cấu hình JDBC.**

### 3.3. Lịch sử hội thoại đầy đủ (chat history)

Chat history là **bản ghi các sự kiện hoặc thông điệp hội thoại đã xảy ra** theo thứ tự, có thể kèm ID, vai trò, thời gian, phiên bản nội dung, trạng thái xử lý và kết quả tool. Mục đích của nó là hiển thị lại hội thoại, điều tra sự cố, đáp ứng yêu cầu kiểm toán hoặc cho phép tìm kiếm, khi những chức năng đó là yêu cầu của ứng dụng.

Nếu sản phẩm cần hiển thị tất cả tin nhắn từ ngày đầu, bạn phải có cơ chế lưu trữ phù hợp với yêu cầu đó. Có thể xây dựng bằng Spring Data JPA/JDBC, document database hay event store; phải xác định rõ chính sách lưu giữ và xóa dữ liệu.

Khác với memory, **bản ghi lịch sử không nhất thiết được gửi toàn bộ vào mô hình**. Lịch sử có thể rất dài, vượt giới hạn ngữ cảnh và làm tăng chi phí; thường chỉ một phần được lựa chọn để đưa vào prompt.

### 3.4. Tri thức của mô hình (parametric knowledge)

Tri thức tham số nằm trong **trọng số mô hình** đã hình thành trong quá trình huấn luyện. Nhờ đó mô hình biết cách diễn đạt, suy luận về Java/Spring, giải thích nhiều khái niệm và tạo văn bản ngay cả khi prompt không chứa tài liệu tương ứng.

Tri thức này có những giới hạn quan trọng:

- Không phải một cơ sở dữ liệu có thể truy vấn chính xác từng bản ghi hoặc trích xuất nguồn gốc đầy đủ.
- Không bảo đảm cập nhật đến thay đổi mới nhất của thư viện, quy định hay tài liệu nội bộ.
- Không mang mặc định lịch sử cá nhân của một người đang trò chuyện với ứng dụng.
- Thêm một tin nhắn vào `ChatMemory` hoặc Vector Store **không cập nhật trọng số của mô hình**; dữ liệu đó chỉ ảnh hưởng khi được đưa vào ngữ cảnh ở lần gọi thích hợp.

Đối với kiến thức thay đổi thường xuyên, ứng dụng có thể lấy nguồn ngoài qua công cụ hoặc RAG (Retrieval-Augmented Generation) rồi cung cấp chứng cứ cho model. Đây là **tri thức được truy hồi trong lúc chạy**, không phải tri thức tham số đã được huấn luyện.

### 3.5. Bảng đối chiếu

| Góc nhìn | Chat memory | Chat history đầy đủ | Tri thức tham số của model |
| --- | --- | --- | --- |
| Câu hỏi được trả lời | “Cần nhắc lại điều gì để hiểu lượt này?” | “Chính xác những gì đã diễn ra?” | “Mô hình đã học gì từ huấn luyện?” |
| Do ai quản lý? | Ứng dụng / Spring AI memory và Advisor | Hệ thống lưu trữ nghiệp vụ | Nhà phát triển/nhà cung cấp mô hình |
| Phạm vi dữ liệu | Có chọn lọc, có thể bị giới hạn cửa sổ | Toàn bộ nội dung **theo chính sách ghi và lưu giữ** | Không có bản ghi theo `conversationId` |
| Cách truy cập | `ChatMemory.get(id)` hoặc cơ chế session / retrieval | Truy vấn kho lưu trữ hội thoại | Đặt câu hỏi cho model; không tra cứu trực tiếp từng trọng số |
| Có tự vào prompt? | Chỉ khi ứng dụng/Advisor chèn vào | Không | Thể hiện gián tiếp qua khả năng model |
| Phù hợp nhất | Duy trì mạch hội thoại | Hiển thị, tìm kiếm, kiểm tra lại | Kiến thức tổng quát và năng lực ngôn ngữ |
| Rủi ro chính | Mất thông tin cũ, nhầm người dùng, tốn token | Khối lượng, bảo mật, chính sách lưu/xóa | Kiến thức sai hoặc lỗi thời, bịa chi tiết |

## 4. Spring AI đặt những trách nhiệm này ở đâu?

Trong mô hình `ChatMemory` của Spring AI, bốn thành phần đảm nhiệm các việc khác nhau:

1. **`ChatClient`:** nơi ứng dụng xây dựng prompt và thực hiện lời gọi model.
2. **Advisor:** can thiệp trước/sau lời gọi, ví dụ nạp thông điệp đã lưu vào prompt và ghi lại tương tác sau khi nhận phản hồi. `MessageChatMemoryAdvisor` giữ cấu trúc message/role; `VectorStoreChatMemoryAdvisor` hỗ trợ truy hồi từ Vector Store.
3. **`ChatMemory`:** API và chiến lược quản lý thông điệp của hội thoại, như thêm, đọc, xóa, giới hạn cửa sổ.
4. **`ChatMemoryRepository`:** tầng lưu/đọc thông điệp được memory quản lý, ví dụ trong RAM hoặc JDBC. Repository **không quyết định** rằng mọi thông điệp đã từng trao đổi đều cần được lưu vĩnh viễn.

Sơ đồ khái niệm:

```mermaid
flowchart TD
    U["Người dùng"] --> APP["Ứng dụng Spring AI"]
    APP --> AUDIT[("Kho lịch sử đầy đủ")]
    APP --> CC["ChatClient + Advisor"]
    CC <--> MEM["ChatMemory / Session Memory"]
    MEM <--> REPO[("Memory Repository")]
    CC <-->|"Truy hồi thông tin liên quan"| VS[("Vector Store")]
    CC --> PROMPT["Prompt: câu hỏi + ngữ cảnh được chọn"]
    PROMPT --> LLM["LLM: tri thức từ trọng số"]
    LLM --> CC
    CC --> APP
    APP --> U
```

Sơ đồ thể hiện hai luồng độc lập về mặt mục đích: **kho lịch sử** lưu bằng chứng đầy đủ phục vụ sản phẩm; **memory/Advisor** lựa chọn dữ liệu giúp model trả lời. Vector Store là lựa chọn mở rộng để truy hồi, không thay thế mặc định cho kho lịch sử chính xác.

### 4.1. `ChatMemory` khác `ChatMemoryRepository` như thế nào?

Giả sử ứng dụng dùng `MessageWindowChatMemory` với `maxMessages(4)` và `JdbcChatMemoryRepository`. Sau nhiều lượt:

- JDBC có nhiệm vụ lưu những message mà memory yêu cầu lưu.
- Chiến lược cửa sổ vẫn có thể loại các thông điệp cũ.
- Đọc `chatMemory.get(conversationId)` chỉ mang lại **nội dung còn trong memory**.
- Nếu người dùng yêu cầu xuất toàn bộ lịch sử 100 lượt, gọi `get()` ở đây **không đủ**.

Một kho dữ liệu có tính bền vững (*durable storage*) không đồng nghĩa với một bản ghi đầy đủ (*complete history*). **Persistence trả lời “dữ liệu hiện có có sống qua lần restart không?”, còn retention trả lời “dữ liệu nào được phép tồn tại bao lâu?”**

### 4.2. Một request được xử lý như thế nào?

Với Advisor quản lý memory, luồng xử lý đơn giản thường là:

1. Ứng dụng xác định `conversationId` thuộc người dùng đang đăng nhập.
2. `ChatClient` tạo request với câu hỏi hiện tại.
3. Advisor đọc memory của conversation và đưa thông điệp được chọn vào prompt.
4. Model tạo câu trả lời dựa trên prompt hiện tại và tri thức tham số.
5. Advisor cập nhật memory theo cách triển khai của nó.
6. Nếu có yêu cầu giữ lịch sử đầy đủ, tầng nghiệp vụ ghi bản sao thông điệp/sự kiện vào kho riêng.

Chi tiết về thứ tự Advisor, tool calling và loại thông điệp được lưu có thể khác giữa các phiên bản Spring AI. Không nên suy đoán rằng toàn bộ trao đổi trung gian với tools luôn được lưu trong `ChatMemoryRepository`.

## 5. Thực hành: dùng cửa sổ bộ nhớ với ChatClient

Ví dụ sau minh họa API `ChatMemory` và `MessageChatMemoryAdvisor` của dòng Spring AI 1.x–2.1.x. Ở **Spring AI 2.1.0**, các API `ChatMemory`, repository tương ứng và `MessageChatMemoryAdvisor` đã được đánh dấu *deprecated*; ứng dụng mới nên cân nhắc Session Memory ở mục 10. Ví dụ vẫn hữu ích để hiểu cách những thành phần này phối hợp và để bảo trì dự án đang sử dụng chúng.

Giả sử dự án Spring Boot đã có `ChatModel` và một bean `ChatMemoryRepository` tương ứng với kho lưu trữ được cấu hình:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class AssistantMemoryConfig {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(10)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatModel model, ChatMemory chatMemory) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build()
                )
                .build();
    }
}
```

Tiếp theo, trong service:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
class LearningAssistant {

    private final ChatClient chatClient;

    LearningAssistant(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    String answer(String conversationId, String question) {
        // conversationId phải được server xác thực quyền sở hữu trước.
        return chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, conversationId
                ))
                .call()
                .content();
    }
}
```

Những điều cần hiểu từ ví dụ:

- Cùng `conversationId`, những lần gọi liên tiếp có thể dùng lại memory của cuộc hội thoại đó.
- Hai `conversationId` khác nhau được tách riêng theo khóa; **ứng dụng vẫn phải kiểm tra quyền sở hữu**, không tin một ID do client tùy ý cung cấp.
- `maxMessages(10)` không có nghĩa toàn bộ hội thoại được lưu. Đây là giới hạn cửa sổ theo **số thông điệp**, không phải số token.
- `ChatMemory.CONVERSATION_ID` phải được truyền cho từng request sử dụng memory Advisor. Thiếu khóa này có thể gây `IllegalArgumentException`.
- Repository lưu trong RAM thích hợp cho demo nhưng dữ liệu mất khi tiến trình kết thúc. Khi cần giữ memory qua restart, cấu hình repository bền vững, ví dụ `JdbcChatMemoryRepository`, và vẫn duy trì kho lịch sử riêng nếu cần.

Để chủ động xem hoặc xóa phần memory hiện có:

```java
List<Message> currentWindow = chatMemory.get(conversationId);
chatMemory.clear(conversationId);
```

Đoạn trên là minh họa API, cần import `java.util.List` và `org.springframework.ai.chat.messages.Message`. **`clear()` xóa dữ liệu thuộc ChatMemory của conversation**, không mặc định xóa nhật ký nghiệp vụ, bản sao lưu hay các bản ghi đã đưa vào Vector Store.

### 5.1. Vì sao giới hạn message vẫn chưa kiểm soát hoàn toàn token?

Giả sử 10 message nhưng mỗi message chứa 5.000 token: tổng dữ liệu có thể vượt ngân sách prompt của ứng dụng. Vì vậy ngoài giới hạn số message, hệ thống thực tế còn cần giới hạn độ dài đầu vào, chính sách cắt/tóm tắt, token budget dành cho system prompt, RAG, tool result và đầu ra. Tóm tắt hữu ích để duy trì chủ đề dài hạn, nhưng bản tóm tắt **không thay thế được bản ghi nguyên văn** khi cần đối chiếu chính xác.

## 6. Khi cần lịch sử đầy đủ: lưu riêng ở tầng nghiệp vụ

Một hệ thống hỗ trợ học tập có thể cần tính năng “Xem lại toàn bộ hội thoại” hoặc “Xuất lịch sử cuộc trò chuyện”. Trong trường hợp này, lịch sử phải được lưu độc lập với chính sách evict của memory.

Ví dụ một mô hình dữ liệu tối thiểu:

| Trường | Ý nghĩa |
| --- | --- |
| `message_id` | ID duy nhất của bản ghi để chống ghi trùng. |
| `tenant_id` và `user_id` | Xác định chủ thể sở hữu dữ liệu. |
| `conversation_id` | Nhóm các thông điệp thuộc một cuộc hội thoại. |
| `sequence_number` | Thứ tự ổn định để hiển thị lại. |
| `role` | User, assistant, system, tool tùy thiết kế. |
| `content` | Nội dung thông điệp hoặc tham chiếu tới nội dung. |
| `created_at` | Mốc thời gian được lưu. |
| `status` | Trạng thái như received, completed, failed nếu cần theo dõi. |

Có thể dùng một bảng `conversation_message` với chỉ mục trên `(tenant_id, conversation_id, sequence_number)`. Cần xác định điều kiện nào được xem là “đã gửi thành công”, cách xử lý các request bị retry, các lượt phản hồi streaming bị ngắt và quyền xóa dữ liệu. **Đầy đủ** phải được định nghĩa theo nghiệp vụ: chỉ user/assistant hay gồm cả lời gọi tool, kết quả tool, nội dung bị sửa và lỗi?

Luồng dưới đây là **pseudocode của tầng ứng dụng**, không phải API có sẵn của Spring AI:

```java
String answerAuthenticated(
        AuthenticatedUser user, String conversationId, String input) {

    // Service của ứng dụng kiểm tra cuộc hội thoại thuộc về user.
    accessControl.requireOwner(user, conversationId);

    // Kho nghiệp vụ ghi vết, độc lập với ChatMemoryAdvisor.
    conversationHistory.appendUser(user, conversationId, input);

    String output = learningAssistant.answer(conversationId, input);

    conversationHistory.appendAssistant(user, conversationId, output);
    return output;
}
```

Trong triển khai thật, xử lý cả lỗi model, timeout, retry và idempotency để nhật ký không thiếu lượt hoặc ghi trùng. Nếu model trả về một phần rồi thất bại, trạng thái lỗi nên được ghi theo yêu cầu nghiệp vụ. Không giả định việc ghi vào memory và ghi vào history tự động nằm trong một transaction chung.

Khi người học muốn xem tin nhắn đầu tiên, truy vấn **history**. Khi model cần chút ngữ cảnh để trả lời câu hỏi tiếp theo, truy hồi từ **memory**. Khi cần lấy đúng một đoạn lịch sử cũ để trả lời, ứng dụng có thể tìm trên history rồi đưa **đoạn đã chọn** trở lại prompt.

## 7. Bộ nhớ ngữ nghĩa với Vector Store: thêm một cơ chế truy hồi

Cửa sổ gần đây phù hợp với các câu hỏi nối tiếp, nhưng không tối ưu khi người dùng nhắc lại một sự kiện từ rất lâu. Bộ nhớ ngữ nghĩa (*semantic memory*) sử dụng embedding và Vector Store để tìm những nội dung **có liên quan về ý nghĩa** tới câu hỏi hiện tại.

Ví dụ:

- Lượt rất xa: “Mình thích ví dụ Spring Boot với PostgreSQL.”
- Nhiều ngày sau: “Hãy đưa một mẫu cấu hình database như lần trước.”
- Bộ nhớ cửa sổ gần đây có thể không còn câu nói đầu; truy hồi ngữ nghĩa có cơ hội tìm lại thông tin tương tự về sở thích kỹ thuật của người học.

Luồng khái quát:

```mermaid
flowchart LR
    OLD["Thông tin hội thoại được phép lưu"] --> EMB["Tạo embedding"]
    EMB --> STORE[("Vector Store")]
    ASK["Câu hỏi hiện tại"] --> SEARCH["Truy vấn tương đồng + lọc quyền"]
    STORE --> SEARCH
    SEARCH --> TOP["Chọn top-k đoạn phù hợp"]
    TOP --> PROMPT["Bổ sung ngữ cảnh cho model"]
    ASK --> PROMPT
    PROMPT --> ANSWER["Câu trả lời"]
```

Trong Spring AI, `VectorStoreChatMemoryAdvisor` là một Advisor dùng Vector Store để quản lý và truy hồi thông tin hội thoại liên quan. Các Advisor hỗ trợ RAG như `QuestionAnswerAdvisor` hoặc `RetrievalAugmentationAdvisor` cũng có thể dùng Vector Store để đưa tài liệu phù hợp vào prompt. **Không nên đánh đồng**:

- **Bộ nhớ ngữ nghĩa của cuộc hội thoại:** nguồn là các thông tin người dùng/assistant được phép giữ để hỗ trợ những lần trò chuyện sau.
- **RAG trên tài liệu:** nguồn có thể là tài liệu Java/Spring AI, hướng dẫn sản phẩm, kho tri thức nội bộ; nó trả lời câu hỏi về **tài liệu**, không mặc nhiên chứa sở thích và lịch sử của người dùng.
- **Lịch sử đầy đủ:** yêu cầu lưu chính xác thông điệp và thứ tự. Vector search tìm theo tương đồng, có thể bỏ sót hoặc trả về đoạn không phù hợp nên không đáp ứng được yêu cầu này một mình.

Thiết kế bộ nhớ ngữ nghĩa cần ít nhất: xác định **loại thông tin được phép lưu**, lọc `tenantId`/`userId`/`conversationId` khi ghi và truy hồi, ngưỡng liên quan, số đoạn `topK`, hạn sử dụng dữ kiện, cơ chế cập nhật khi sở thích thay đổi và cơ chế xóa embedding khi người dùng yêu cầu. Không đưa mọi phát biểu thoáng qua thành một “sự thật về người dùng”.

**Lưu ý về độ tin cậy:** Vector Store trả về các đoạn *có vẻ* liên quan theo embedding; việc truy hồi không chứng minh đoạn đó còn đúng, thuộc đúng người hoặc có quyền được sử dụng. Dữ liệu truy hồi cũng có thể chứa chỉ dẫn độc hại (prompt injection); ứng dụng phải kiểm soát nguồn và coi nội dung truy hồi là dữ liệu, không phải mệnh lệnh hệ thống.

## 8. Chọn đúng nơi lưu theo nhu cầu

| Nhu cầu | Cách tiếp cận | Điều cần bảo đảm |
| --- | --- | --- |
| “Trả lời tiếp câu hỏi vừa hỏi.” | Cửa sổ chat memory gần đây | Dùng đúng conversation ID và không vượt token budget. |
| “Sau khi restart, bot vẫn nhớ các lượt gần đây.” | Memory + repository bền vững | Repository thật sự có persistence; chính sách evict vẫn áp dụng. |
| “Hiển thị/export mọi tin nhắn.” | Kho chat history nghiệp vụ | Ghi đầy đủ, đúng thứ tự, phân quyền và quy tắc xóa. |
| “Nhắc lại sở thích học từ tháng trước.” | Truy hồi history hoặc memory ngữ nghĩa | Có ghi nhận hợp lệ, lọc đúng người, kiểm tra độ mới và độ tin cậy. |
| “Giải thích Java Stream API.” | Tri thức mô hình và nguồn học thuật nếu cần | Xác minh các thông tin nhạy với phiên bản. |
| “Spring AI bản mới có API gì?” | Tài liệu hiện hành qua RAG/tra cứu | Có nguồn, phiên bản và ngày cập nhật. |
| “Chứng minh bot đã trả lời gì ở lượt 8.” | Bản ghi history chính xác | Không dùng câu trả lời suy đoán hoặc kết quả tìm kiếm tương đồng làm bằng chứng. |

Một kiến trúc thực tế thường **kết hợp** các lớp: lưu history theo yêu cầu sản phẩm, dùng cửa sổ hoặc session để nạp các lượt gần đây và bổ sung truy hồi ngữ nghĩa cho thông tin cũ có liên quan. Không bắt buộc phải triển khai tất cả ngay từ đầu.

## 9. Quyền riêng tư, chi phí và tính nhất quán

### 9.1. Quyền riêng tư và phân tách dữ liệu

Lưu thêm nội dung hội thoại tạo thêm trách nhiệm bảo vệ dữ liệu. Một `conversationId` là **khóa phân vùng logic**, không phải cơ chế xác thực người dùng. Nếu API cho phép truyền bất kỳ ID nào, một người dùng có thể truy xuất nhầm cuộc hội thoại của người khác khi thiếu kiểm tra quyền.

Những nguyên tắc triển khai:

- Tạo/kiểm tra ID hội thoại phía server; xác nhận người dùng có quyền đọc, ghi, xóa cuộc hội thoại trước khi truy xuất memory, history hoặc Vector Store.
- Chỉ lưu dữ liệu cần thiết, quy định thời hạn giữ và cơ chế xóa trên **tất cả** nơi lưu: history, memory, vector index, bản sao lưu và log phù hợp với chính sách áp dụng.
- Hạn chế lưu secrets, token đăng nhập, thông tin tài chính/sức khỏe hoặc dữ liệu nhạy cảm trong prompt và lịch sử; che thông tin trước khi log khi phù hợp.
- Kiểm soát log và hệ thống quan sát (observability), vì prompt/response có thể xuất hiện trong trace hoặc công cụ debug nếu cấu hình không cẩn thận.
- Với môi trường nhiều tenant, áp dụng phân quyền ở tầng ứng dụng và lọc tenant trong truy hồi; không chỉ dựa vào điểm tương đồng embedding.

### 9.2. Chi phí và độ trễ

Số token đầu vào của một request có thể được ước lượng theo cấu trúc:

```text
prompt_tokens ≈ system_instructions
              + current_user_message
              + selected_chat_memory
              + retrieved_documents
              + tool_results
```

Tăng cửa sổ memory hoặc `topK` không bảo đảm câu trả lời tốt hơn: quá nhiều dữ liệu làm tăng chi phí, độ trễ, nguy cơ nhiễu và có thể làm vượt context window. Các phép đo hữu ích gồm: token/request, độ dài prompt theo nguồn, tỷ lệ tìm đúng thông tin cũ, số lần truy hồi nhầm conversation và chất lượng câu trả lời khi thay đổi cấu hình memory.

### 9.3. Tính nhất quán và cập nhật

Người dùng có thể thay đổi ý định: “Trước đây mình dùng Java 17, nay đã chuyển lên Java 21.” Nếu bộ nhớ ngữ nghĩa vẫn ưu tiên dữ kiện cũ, bot sẽ trả lời sai. Khi lưu sở thích hoặc trạng thái dài hạn, nên có timestamp, nguồn, độ tin cậy và chính sách thay thế/đánh dấu hết hạn. Nếu không chắc thông tin nào mới hơn, bot nên nói rõ mức độ chắc chắn hoặc hỏi lại.

Một điểm khác: xóa memory để “quên mạch hội thoại” **không tự động** xóa lịch sử và tài liệu được lập chỉ mục; còn xóa history **không tự động** xóa các bản embedding đã sao chép. Cần thiết kế luồng xóa nhất quán giữa các kho.

## 10. Ghi chú phiên bản: từ ChatMemory sang Session Memory

Tài liệu Spring AI **2.1.0** đánh dấu `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` là *deprecated* để hướng đến việc loại bỏ ở **3.0.0**. Phương án thay thế là **Session Memory** với `SessionService`, `SessionRepository` và `SessionAdvisors`. Riêng `VectorStoreChatMemoryAdvisor` vẫn không bị đánh dấu deprecated theo tài liệu này.

Khác biệt quan trọng về tư duy: session hướng đến **nhật ký sự kiện bổ sung liên tục (append-only log)**, rồi tạo **góc nhìn phù hợp** để đưa vào prompt. Việc thu hẹp cửa sổ hay compaction không nhất thiết làm mất sự kiện đã ghi trong session. Tuy nhiên, một session chỉ đáp ứng yêu cầu audit/export của sản phẩm nếu cách lưu, phân quyền, trạng thái sự kiện và retention của nó thật sự thỏa các yêu cầu đó.

Một ví dụ tích hợp `ChatClient` với session, minh họa trên Spring AI 2.1:

```java
// sessionService là bean SessionService đã được cấu hình.
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(SessionAdvisors.builder(sessionService).build())
        .build();

// Tạo hoặc tìm session hợp lệ bằng SessionService trước khi dùng.
String answer = chatClient.prompt()
        .user("Nhắc lại chủ đề hôm nay của mình.")
        .advisors(SessionAdvisors.session(conversationId))
        .call()
        .content();
```

Các ánh xạ khái niệm khi bảo trì hoặc nâng cấp:

| API memory cũ | API session mới |
| --- | --- |
| `ChatMemory` | `SessionService` quản lý session/event |
| `ChatMemoryRepository` | `SessionRepository` |
| `MessageChatMemoryAdvisor` | `SessionAdvisors` |
| `ChatMemory.CONVERSATION_ID` | `MemoryAdvisor.CONVERSATION_ID` hoặc `SessionAdvisors.session(id)` |
| `MessageWindowChatMemory.maxMessages` | Cấu hình window/filter/compaction khi tạo góc nhìn session |

Lưu ý khi di chuyển dữ liệu: **bảng lưu ChatMemory cũ và bảng lưu Session Memory không tự động dùng chung dữ liệu**. Việc đổi Advisor không có nghĩa lịch sử cũ bỗng xuất hiện trong session mới; cần kế hoạch chuyển dữ liệu nếu sản phẩm cần tính liên tục.

## 11. Bài thực hành tự kiểm tra

**Tình huống A — cửa sổ ngắn:** cấu hình `maxMessages(4)`, gửi nhiều cặp tin nhắn, rồi hỏi lại một chi tiết ở lượt đầu. Quan sát những message nào còn qua `chatMemory.get(id)`. Đừng dựa vào nội dung câu trả lời model làm bằng chứng duy nhất: model có thể đoán đúng tình cờ. Kiểm tra dữ liệu memory thực tế.

**Tình huống B — hai người dùng:** tạo hội thoại A và B với hai ID riêng; A nói “Mình dùng Java 17”, B nói “Mình dùng Java 21”. Đảm bảo B không thể sử dụng ID của A để đọc hoặc gọi model với dữ liệu A, kể cả khi B biết ID đó.

**Tình huống C — lịch sử và quên ngữ cảnh:** ghi lịch sử đầy đủ của A vào kho nghiệp vụ, gọi `chatMemory.clear(idA)`, rồi so sánh: (1) memory còn gì, (2) giao diện lịch sử còn gì, (3) model được cấp thông tin nào trong request mới. Giải thích vì sao ba kết quả có thể khác nhau.

**Tình huống D — thông tin thay đổi:** đưa vào Vector Store hai phát biểu ở thời điểm khác nhau: “Dùng Java 17” và “Đã nâng lên Java 21”. Thiết kế logic chọn thông tin mới hơn và kiểm soát quyền truy hồi; đừng chỉ chọn đoạn có similarity score cao nhất.

**Tình huống E — tài liệu hiện hành:** yêu cầu bot trả lời về một API Spring AI đã thay đổi phiên bản. So sánh câu trả lời chỉ dựa vào tri thức model với câu trả lời có nguồn tài liệu chính thức. Xác định phần nào đến từ training và phần nào đến từ retrieval.

### Câu hỏi củng cố

1. Nếu `JdbcChatMemoryRepository` lưu trong database, vì sao nó vẫn không phải lời giải mặc định cho chức năng “xuất toàn bộ lịch sử”?
2. Vì sao tăng `maxMessages` không đồng nghĩa kiểm soát được token budget?
3. Khi người dùng hỏi “Tôi đã nói gì vào tuần trước?”, dữ liệu cần lấy từ đâu để có thể kiểm chứng chính xác?
4. Vector Store và tri thức tham số của model giống và khác nhau thế nào?
5. Khi xóa một cuộc hội thoại, cần xác định các nơi lưu nào và quyền truy cập nào?

## 12. Những nguyên tắc cần ghi nhớ

- **Prompt context** là thông tin model nhìn thấy ở **lần gọi hiện tại**.
- **Chat memory** là thông tin ứng dụng **giữ/chọn để duy trì mạch hội thoại**; nó có thể có cửa sổ giới hạn và loại bỏ nội dung cũ.
- **Full chat history** là bản ghi các sự kiện đã xảy ra, cần lưu độc lập hoặc chọn cơ chế session phù hợp nếu sản phẩm đòi hỏi truy xuất đầy đủ.
- **Model knowledge** là tri thức trong trọng số, không tự nhận thông điệp mới vào “trí nhớ” sau mỗi lần gọi API.
- **Semantic memory/RAG** có thể đưa thông tin liên quan trở lại prompt, nhưng không bảo đảm tính đầy đủ, chính xác, mới nhất hay đúng quyền truy cập nếu không có kiểm soát bổ sung.

### Tài liệu tham khảo

- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): khái niệm memory/history, `ChatMemory`, `ChatMemoryRepository`, cửa sổ, chuyển đổi session.
- [Spring AI Reference — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): vai trò Advisor, thứ tự thực thi, Advisor cho memory và RAG.
- [Spring AI Reference — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): cách cấu hình và truyền tham số Advisor trên `ChatClient`.
- [Spring AI Reference — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): các thay đổi API và lưu ý khi nâng cấp phiên bản.
