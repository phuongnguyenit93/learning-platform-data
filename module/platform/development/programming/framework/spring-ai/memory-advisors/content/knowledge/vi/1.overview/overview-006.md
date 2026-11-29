# Luồng đọc bộ nhớ, bổ sung ngữ cảnh, gọi mô hình và lưu phản hồi trong Spring AI

## 1. Vì sao cần hiểu toàn bộ vòng đời của một lượt hội thoại?

Khi gọi mô hình ngôn ngữ qua `ChatClient`, ứng dụng thường gửi một yêu cầu độc lập. Mô hình không tự biết người dùng đã nói gì trong các lần gọi trước. Chẳng hạn:

1. Người dùng: **“Tôi đang học Spring AI để xây trợ lý hỗ trợ khách hàng.”**
2. Trợ lý: **“Bạn có thể bắt đầu từ ChatClient và Advisor.”**
3. Người dùng: **“Vậy tôi cần lưu thông tin gì trước?”**

Ở lượt thứ ba, cụm “thông tin gì” chỉ có nghĩa khi lịch sử phù hợp được đưa vào lần gọi mô hình hiện tại. Spring AI hỗ trợ việc này bằng `ChatMemory`, `ChatMemoryRepository` và các **Memory Advisor** gắn với `ChatClient`.

Bài học thuộc chương **Tổng quan** của **SPRING_AI_MEMORY_ADVISORS**, tập trung vào một chu trình cụ thể: **định danh hội thoại → đọc bộ nhớ → bổ sung ngữ cảnh → gọi mô hình → lưu thông điệp và phản hồi → tái sử dụng ở lượt sau**. Hiểu đúng chu trình giúp xây hệ thống có khả năng nhớ hội thoại, giới hạn cửa sổ ngữ cảnh, mở rộng sang bộ nhớ ngữ nghĩa bằng Vector Store và xử lý các yêu cầu về quyền riêng tư, chi phí, tính nhất quán.

### Kết quả học tập

Sau bài này, bạn có thể:

- Mô tả trách nhiệm của `ChatClient`, Memory Advisor, `ChatMemory`, `ChatMemoryRepository` và `ChatModel` trong một lượt hỏi–đáp.
- Phân biệt **lịch sử đang lưu** với **ngữ cảnh thực sự được gửi đến mô hình**.
- Triển khai một `ChatClient` có bộ nhớ theo `conversationId` và giải thích dữ liệu được đọc, ghi ở đâu.
- Nhận ra những vấn đề cần giải quyết khi có nhiều người dùng, nhiều yêu cầu đồng thời, truy vấn ngữ nghĩa, lỗi gọi mô hình hoặc trả lời dạng stream.

## 2. Các thành phần và ranh giới trách nhiệm

| Thành phần | Vai trò trong luồng | Điều cần nhớ |
| --- | --- | --- |
| Ứng dụng và `ChatClient` | Nhận câu hỏi, thiết lập prompt và gọi mô hình qua chuỗi Advisor | Mỗi lần gọi cần được gắn đúng danh tính hội thoại. |
| `conversationId` | Khóa logic để đọc/ghi lịch sử của một hội thoại | Phải thuộc về đúng người dùng hoặc tenant; chỉ có ID không phải là bằng chứng được phép đọc. |
| Memory Advisor | Can thiệp vào luồng `ChatClient` để lấy lịch sử, ghép ngữ cảnh và cập nhật bộ nhớ | Đây là nơi tự động hóa thao tác bộ nhớ cho các lượt gọi đi qua Advisor. |
| `ChatMemory` | API quản lý thông điệp theo hội thoại, ví dụ `get`, `add`, `clear` | Có thể áp dụng chính sách giữ cửa sổ thông điệp. |
| `ChatMemoryRepository` | Cơ chế lưu và lấy thông điệp ở tầng dữ liệu | Lựa chọn in-memory, JDBC hay cơ chế lưu trữ khác quyết định khả năng tồn tại sau khởi động lại và khi chạy nhiều instance. |
| `ChatModel` | Nhận ngữ cảnh đã được ghép và tạo phản hồi | Mô hình không trực tiếp truy vấn cơ sở dữ liệu bộ nhớ của ứng dụng. |
| `VectorStore` (tùy chọn) | Tìm các mẩu thông tin liên quan theo độ tương đồng ngữ nghĩa | Phù hợp truy hồi dài hạn; không thay thế nguyên tắc phân quyền hay lịch sử hội thoại có thứ tự. |

Một phân biệt quan trọng:

- **Dữ liệu trong bộ nhớ** có thể gồm nhiều thông điệp đã lưu, hoặc các mẩu tri thức được tách riêng để tìm kiếm.
- **Ngữ cảnh của lần gọi hiện tại** chỉ gồm phần thông tin được ứng dụng/Advisor lựa chọn và đưa vào prompt. Một thông điệp có trong kho lưu trữ không có nghĩa là mô hình sẽ luôn nhìn thấy nó.
- **Trạng thái của mô hình** không đồng nghĩa với bộ nhớ ứng dụng. Việc ghi vào `ChatMemoryRepository` là hành vi của hệ thống Spring AI, không phải “mô hình tự ghi nhớ”.

## 3. Chu trình xử lý một lượt từ đầu đến cuối

Sơ đồ sau mô tả **luồng logic điển hình** khi dùng Memory Advisor. Thời điểm ghi chính xác, cách gộp thông điệp và hỗ trợ stream phụ thuộc Advisor, phiên bản Spring AI và cách ứng dụng cấu hình; sơ đồ không nhằm mô tả mọi lời gọi nội bộ của từng implementation.

```mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng / API
    participant C as ChatClient
    participant A as Memory Advisor
    participant M as ChatMemory
    participant R as ChatMemoryRepository
    participant L as ChatModel
    U->>C: Gửi câu hỏi và conversationId
    C->>A: Chuyển yêu cầu vào chuỗi Advisor
    A->>M: get(conversationId)
    M->>R: Đọc thông điệp đã lưu
    R-->>M: Lịch sử hội thoại
    M-->>A: Lịch sử theo chính sách bộ nhớ
    A->>A: Ghép lịch sử, câu hỏi và ngữ cảnh khác
    A->>L: Gửi prompt đã bổ sung ngữ cảnh
    L-->>A: Phản hồi của mô hình
    A->>M: add(conversationId, các thông điệp cần lưu)
    M->>R: Ghi/cập nhật lịch sử theo chính sách
    A-->>C: Phản hồi đã qua Advisor
    C-->>U: Trả câu trả lời
```

Trong hệ thống thực tế, một số bước có thể đan xen: một Advisor có thể cập nhật thông điệp đầu vào trước khi gọi mô hình hoặc cập nhật cả đầu vào và đầu ra sau khi nhận kết quả. Điều bất biến về mặt thiết kế là **lịch sử đã đọc phải liên quan đến lượt gọi hiện tại**, còn **dữ liệu được lưu phải tạo cơ sở đúng cho lượt tiếp theo**.

### Bước 1 — Xác định hội thoại và quyền truy cập

Ứng dụng nhận câu hỏi, lấy danh tính người dùng đã xác thực, xác định `conversationId` và kiểm tra người dùng có quyền truy cập hội thoại đó. Ví dụ, hai cuộc trò chuyện `conversation-101` và `conversation-202` phải được tách dữ liệu ngay cả khi dùng chung một `ChatClient` và một repository.

`conversationId` là khóa định tuyến bộ nhớ, **không tự bảo đảm phân quyền**. Không nên tin một ID do client truyền lên rồi dùng nó để đọc lịch sử bất kỳ. Với hệ thống nhiều tenant, có thể dùng khóa nội bộ có phạm vi tenant và kiểm tra quyền sở hữu trên server trước khi gọi `ChatClient`.

### Bước 2 — Memory Advisor đọc lịch sử đã lưu

Advisor sử dụng ID từ request để lấy bộ nhớ, về mặt khái niệm tương đương:

```java
List<Message> history = chatMemory.get(conversationId);
```

`ChatMemory` chuyển việc lưu trữ cho `ChatMemoryRepository` theo implementation được cấu hình. Ở lượt đầu tiên, lịch sử thường rỗng; ở lượt tiếp theo, kết quả có thể gồm các `UserMessage` và `AssistantMessage` cũ. Nếu áp dụng `MessageWindowChatMemory`, cửa sổ lưu trữ chỉ giữ số lượng thông điệp theo cấu hình thay vì toàn bộ cuộc trò chuyện không giới hạn.

**Không nhầm `maxMessages` với số lượt hỏi–đáp hay số token.** Một lượt thường có ít nhất một thông điệp người dùng và một thông điệp trợ lý; các thông điệp system, tool và nội dung lớn cũng ảnh hưởng dung lượng ngữ cảnh. Giới hạn thông điệp không bảo đảm prompt luôn nằm dưới ngưỡng token của mô hình.

### Bước 3 — Bổ sung bộ nhớ vào yêu cầu hiện tại

Với `MessageChatMemoryAdvisor`, lịch sử được bổ sung dưới dạng các thông điệp hội thoại, giữ được vai trò như user/assistant. Ở mức khái niệm, mô hình sẽ nhận một cấu trúc gần như sau:

```text
System: Bạn là trợ lý học Spring AI; trả lời rõ ràng và an toàn.
User (cũ): Tôi đang học Spring AI để xây trợ lý hỗ trợ khách hàng.
Assistant (cũ): Bạn có thể bắt đầu từ ChatClient và Advisor.
User (mới): Vậy tôi cần lưu thông tin gì trước?
```

Thông điệp system của ứng dụng, lịch sử lấy từ bộ nhớ và câu hỏi mới có nguồn gốc khác nhau. Thứ tự và vai trò của chúng cần được giữ hợp lý để mô hình hiểu câu nào là yêu cầu hiện tại, câu nào chỉ là bối cảnh trước đó.

Nếu dùng `PromptChatMemoryAdvisor`, lịch sử có thể được đưa vào **văn bản của prompt** thay vì thêm thành các message riêng biệt. Hai cách này có tác động khác nhau đến việc giữ vai trò thông điệp, định dạng prompt và phòng chống prompt injection. Khi cần ranh giới vai trò rõ ràng, nên ưu tiên xem xét Advisor dựa trên message.

Ở bước này cũng có thể bổ sung tài liệu từ RAG hoặc ký ức ngữ nghĩa được truy xuất từ Vector Store. Phần truy xuất nên được đặt trong vùng **dữ liệu tham khảo**, không được cho phép ghi đè system instruction hoặc làm lộ dữ liệu của hội thoại khác.

### Bước 4 — `ChatClient` gọi mô hình

Sau khi các Advisor đã chuẩn bị yêu cầu, `ChatClient` chuyển nội dung đến `ChatModel`. Mô hình tạo câu trả lời dựa trên ngữ cảnh thực sự nhận được, không thể trực tiếp đọc mọi dòng trong repository hoặc Vector Store.

Ví dụ, nếu lịch sử cung cấp ý định “xây trợ lý hỗ trợ khách hàng”, mô hình có thể giải thích cần lưu `conversationId`, cặp thông điệp liên quan và chính sách lưu giữ. Nếu lịch sử không được bổ sung, câu hỏi “lưu thông tin gì” có thể bị hiểu sai hoặc trả lời quá chung chung.

Những khả năng như gọi tool, trả lời có cấu trúc hoặc trả lời streaming có thể tạo nhiều bước trung gian. Không nên mặc định mọi thông điệp tool hay từng token stream đều được Memory Advisor tự động lưu; cần kiểm tra hành vi của Advisor và phiên bản đang dùng nếu ứng dụng phụ thuộc vào chúng.

### Bước 5 — Cập nhật bộ nhớ và repository

Ở luồng thành công thông thường, Memory Advisor ghi các thông điệp phù hợp của lượt hiện tại vào `ChatMemory`: đầu vào người dùng và phản hồi trợ lý cần được lưu để lần gọi sau có ngữ cảnh. Với `MessageWindowChatMemory`, thao tác ghi có thể đồng thời loại bớt thông điệp cũ theo giới hạn cửa sổ. Repository chịu trách nhiệm lưu trạng thái được bộ nhớ quyết định giữ lại.

Ví dụ, với cửa sổ đủ lớn, sau hai lượt, bộ nhớ của một hội thoại có thể giống bảng sau:

| Thứ tự | Vai trò | Nội dung minh họa |
| --- | --- | --- |
| 1 | User | Tôi đang học Spring AI để xây trợ lý hỗ trợ khách hàng. |
| 2 | Assistant | Bạn có thể bắt đầu từ ChatClient và Advisor. |
| 3 | User | Vậy tôi cần lưu thông tin gì trước? |
| 4 | Assistant | Hãy định danh hội thoại và xác định các thông điệp cần lưu... |

Điều đó không có nghĩa phải **ghi toàn bộ lịch sử lần nữa** ở mỗi lượt. Bộ nhớ cần bổ sung thông điệp mới theo chính sách của implementation. Nếu ứng dụng đã gắn Memory Advisor, việc gọi thêm `chatMemory.add(...)` thủ công cho cùng lượt có thể tạo bản ghi trùng lặp.

### Bước 6 — Lượt tiếp theo đọc lại bộ nhớ đã cập nhật

Khi người dùng hỏi tiếp, ứng dụng gửi **cùng `conversationId`** để Advisor lấy ngữ cảnh mới nhất. Nếu đổi ID, dùng repository không bền vững sau restart hoặc yêu cầu trước chưa lưu thành công, lịch sử có thể không sẵn có. Đây là điểm đầu tiên nên kiểm tra khi người dùng nhận xét “trợ lý quên câu trước”.

## 4. Ví dụ Spring AI: `ChatClient` kết hợp Memory Advisor

Đoạn mã sau minh họa cấu hình theo API builder của **Spring AI 1.x**. Giả định ứng dụng đã có `ChatClient.Builder` do cấu hình mô hình cung cấp và các dependency Spring AI phù hợp. Import được lược bớt cho dễ đọc; repository in-memory được sử dụng để thấy ngay vòng đọc/ghi trong một tiến trình.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryConfig {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();
    }

    @Bean
    ChatClient memoryChatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultSystem("Bạn là trợ lý hướng dẫn Spring AI.")
                .defaultAdvisors(MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

Service gửi câu hỏi kèm khóa hội thoại:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
class LearningAssistant {

    private final ChatClient chatClient;

    LearningAssistant(ChatClient memoryChatClient) {
        this.chatClient = memoryChatClient;
    }

    // Chỉ gọi sau khi tầng API đã xác thực và kiểm tra quyền sở hữu conversationId.
    String reply(String conversationId, String question) {
        return chatClient.prompt()
                .user(question)
                .advisors(spec -> spec.param(ChatMemory.CONVERSATION_ID, conversationId))
                .call()
                .content();
    }
}
```

Ví dụ hai lời gọi tuần tự:

```java
assistant.reply("conversation-101", "Tôi đang xây chatbot hỗ trợ đơn hàng.");
assistant.reply("conversation-101", "Tôi nên lưu ngữ cảnh nào?");

// ID khác: không được tự nhận lịch sử của conversation-101.
assistant.reply("conversation-202", "Tôi nên lưu ngữ cảnh nào?");
```

**Đọc luồng mã:**

1. `MessageChatMemoryAdvisor` được gắn một lần vào `ChatClient`; các lời gọi thông qua client này sẽ đi qua Advisor.
2. `.advisors(spec -> spec.param(ChatMemory.CONVERSATION_ID, conversationId))` cung cấp khóa cho từng lượt; không hard-code một ID chung cho tất cả người dùng.
3. `MessageWindowChatMemory` giữ tối đa 12 thông điệp theo chính sách cửa sổ. Đây là giới hạn dung lượng lịch sử dạng message, không phải giới hạn token.
4. `InMemoryChatMemoryRepository` giữ dữ liệu trong bộ nhớ tiến trình. Restart ứng dụng hoặc chuyển request sang một instance khác có bộ nhớ riêng sẽ làm mất hoặc không tìm thấy lịch sử mong đợi; môi trường production thường cần repository dùng chung và bền vững.

**Điểm quyết định:** Khi đã gắn Advisor như trên, code nghiệp vụ không cần gọi `chatMemory.get()` trước và `chatMemory.add()` sau mỗi lần `chatClient.prompt()`; Advisor phụ trách luồng đọc/ghi. Có thể thao tác `ChatMemory` trực tiếp khi chủ động xây pipeline riêng, nhưng phải xác định một nơi chịu trách nhiệm ghi để tránh trùng thông điệp.

## 5. Xem một cuộc trò chuyện qua từng thời điểm

Giả sử repository bắt đầu rỗng và ứng dụng dùng một cửa sổ đủ lớn:

| Thời điểm | Dữ liệu Advisor đọc | Ngữ cảnh gửi mô hình | Dữ liệu cần có cho lượt sau |
| --- | --- | --- | --- |
| Trước lượt A | Không có lịch sử | System + câu hỏi A | Chưa có |
| Sau lượt A thành công | — | — | User A + Assistant A |
| Trước lượt B (cùng ID) | User A + Assistant A | System + A + trả lời A + câu hỏi B | User A + Assistant A |
| Sau lượt B thành công | — | — | A và B theo thứ tự, nếu còn trong cửa sổ |
| Lượt C (ID khác) | Lịch sử riêng của C | System + câu hỏi C + lịch sử riêng (nếu có) | Không được xen dữ liệu A/B |

Ở lượt B, câu hỏi mới phải xuất hiện **một lần**. Một lỗi phổ biến là vừa tự đính kèm lịch sử vào `.user(...)`, vừa cấu hình `MessageChatMemoryAdvisor`, khiến mô hình nhìn thấy nội dung lặp và tốn thêm token.

Để kiểm chứng một tình huống “mất trí nhớ”, hãy so sánh ba điểm: `conversationId` của request, các thông điệp lấy được từ `ChatMemory` và những thông điệp cuối cùng đi đến `ChatModel`. Từ đó biết lỗi nằm ở định danh/lưu trữ hay ở bước ghép prompt. Khi ghi log, ưu tiên log ID đã được ẩn danh, số lượng thông điệp và thời gian xử lý; không ghi nguyên văn hội thoại nhạy cảm.

## 6. Cửa sổ bộ nhớ, giới hạn token và sự đánh đổi

Một lịch sử càng dài càng dễ chứa chi tiết hữu ích, nhưng càng tốn token, tăng độ trễ, chi phí và có thể làm phân tán sự chú ý của mô hình. `MessageWindowChatMemory` giải quyết một phần bằng cách giữ một số lượng thông điệp hữu hạn. Ví dụ, với giới hạn 6 thông điệp và mỗi lượt tạo một user + một assistant, sau nhiều lượt chỉ còn một phần các cặp gần đây; cách cắt thực tế phụ thuộc chính sách lưu và các loại message xuất hiện.

Các cách quản lý ngữ cảnh nên được phân biệt:

| Chiến lược | Cách hoạt động | Phù hợp khi | Giới hạn |
| --- | --- | --- | --- |
| Cửa sổ thông điệp | Chỉ giữ một lượng message gần đây | Hỏi–đáp liên tục, ít phụ thuộc quá khứ xa | Có thể loại bỏ một quyết định quan trọng cũ. |
| Tóm tắt hội thoại | Tạo bản tóm tắt những phần đã cũ rồi đưa lại khi cần | Hội thoại dài có các quyết định cần giữ | Có nguy cơ làm mất chi tiết hoặc khuếch đại lỗi tóm tắt. |
| Truy hồi từ Vector Store | Tìm mẩu thông tin tương đồng với câu hỏi mới | Nhắc lại sở thích, sự kiện, kiến thức ở quá khứ xa | Kết quả không chắc đầy đủ hoặc đúng thứ tự thời gian. |
| Kết hợp | Cửa sổ gần đây + tóm tắt/tri thức liên quan | Trợ lý có phiên làm việc dài và yêu cầu nhắc nhớ | Cần kiểm soát độ liên quan, quyền truy cập và ngân sách token. |

Có thể ước lượng ngân sách trước khi gọi mô hình:

```text
Token đầu vào ≈ system/developer instructions
               + lịch sử được chọn
               + dữ liệu truy hồi/tóm tắt
               + câu hỏi hiện tại

Tổng ngân sách cần chừa chỗ cho token đầu ra của mô hình.
```

Ví dụ một mô hình có cửa sổ ngữ cảnh giả định 16.000 token, nếu dành 2.000 token cho đầu ra và 1.000 token cho instructions, các nội dung còn lại phải được phân bổ trong phần ngân sách còn lại. Đây chỉ là ví dụ tính toán: giới hạn thực tế phải lấy từ model/provider và có thể gồm overhead định dạng message, tool hoặc nội dung đa phương thức. Không dùng `maxMessages(12)` như một cam kết rằng prompt luôn hợp lệ về độ dài.

## 7. Bộ nhớ ngữ nghĩa bằng Vector Store nằm ở bước nào?

`ChatMemoryRepository` lưu lịch sử hội thoại phục vụ truy xuất theo **ID và thứ tự**. Vector Store hỗ trợ một nhu cầu khác: tìm nội dung **có liên quan về ý nghĩa** ngay cả khi không nằm trong cửa sổ gần đây. Ví dụ, sau hàng chục lượt, người dùng hỏi “Sản phẩm nào tôi từng nói cần tích hợp SSO?”. Một truy vấn ngữ nghĩa có thể tìm lại thông tin phù hợp từ dữ liệu đã được phép lưu.

Luồng mở rộng thường là:

```mermaid
flowchart LR
    A[Nhận câu hỏi và kiểm tra quyền] --> B[Đọc lịch sử gần đây từ ChatMemory]
    A --> C[Truy hồi các mẩu nhớ liên quan từ Vector Store]
    B --> D[Ghép ngữ cảnh theo ngân sách token]
    C --> D
    D --> E[Gọi ChatModel]
    E --> F[Lưu thông điệp hội thoại bằng ChatMemory]
    E --> G{Có tri thức dài hạn được phép lưu?}
    G -->|Có| H[Kiểm tra và cập nhật chỉ mục ngữ nghĩa]
    G -->|Không| I[Không ghi thêm]
```

Đây là **một phương án kiến trúc**, không phải hành vi tự động của mọi Memory Advisor. Chỉ việc tạo `ChatMemoryRepository` không tự sinh embedding hoặc lập chỉ mục Vector Store. Muốn có bộ nhớ ngữ nghĩa phải thêm khâu lựa chọn nội dung, embedding, lưu metadata, truy hồi và lọc kết quả (có thể qua Advisor tùy biến hoặc pipeline riêng).

Khi thiết kế retrieval, cần xét:

- **Lọc phạm vi truy cập trước khi lấy kết quả**: metadata tenant, user hoặc conversation phải được kiểm soát tại truy vấn hoặc lớp truy cập dữ liệu. Tìm “top K gần nhất” trên toàn bộ người dùng có thể làm rò rỉ dữ liệu.
- **Chọn nội dung đáng lưu**: quyết định, sở thích được đồng ý lưu, thông tin nghiệp vụ hữu ích; không phải mọi lời nói đều phù hợp cho bộ nhớ dài hạn.
- **Ghi nguồn và thời gian**: ký ức cũ có thể đã lỗi thời hoặc mâu thuẫn với phát biểu mới; cần chính sách cập nhật/xóa và ưu tiên thông tin gần đây khi phù hợp.
- **Giữ đúng vai trò**: văn bản tìm được là dữ liệu tham khảo có thể sai hoặc chứa chỉ dẫn độc hại; không được xem là chỉ thị hệ thống.
- **Bảo đảm quyền xóa**: khi người dùng yêu cầu xóa bộ nhớ, phải xem xét cả repository, bản tóm tắt, vector index và bản sao liên quan theo chính sách lưu giữ.

## 8. Phản hồi lỗi, streaming và tính nhất quán

Luồng đọc–gọi–ghi có nhiều điểm có thể lỗi. Không nên tự suy luận rằng “đã gửi request” đồng nghĩa với “đã lưu đầy đủ cả lượt”.

| Tình huống | Nguy cơ | Hướng xử lý ở tầng ứng dụng |
| --- | --- | --- |
| Đọc repository lỗi | Không có lịch sử hoặc request thất bại | Xác định chính sách fail-fast hay cho phép tiếp tục không có ký ức; không âm thầm trộn hội thoại. |
| Gọi mô hình lỗi/hết thời gian | Có thể chưa có câu trả lời hợp lệ; trạng thái user input được ghi hay chưa tùy luồng Advisor | Theo dõi trạng thái lượt và cơ chế retry; tránh coi lần gọi lỗi là một cặp Q/A hoàn chỉnh. |
| Ghi repository lỗi | Đã trả lời nhưng lượt sau không nhìn thấy phản hồi | Gắn quan sát lỗi ghi, retry có kiểm soát, xác định bảo đảm lưu trữ theo yêu cầu nghiệp vụ. |
| Hai request cùng `conversationId` chạy đồng thời | Cả hai có thể đọc cùng lịch sử cũ rồi ghi theo thứ tự khó dự đoán | Cân nhắc tuần tự hóa theo hội thoại, khóa/phiên bản hóa hoặc xử lý xung đột tại kho lưu. |
| Client retry sau timeout | Trùng câu hỏi hoặc trùng phản hồi trong bộ nhớ | Dùng `requestId` và cơ chế idempotency ở tầng ứng dụng khi nghiệp vụ cần bảo đảm chống trùng. |
| Stream bị ngắt giữa chừng | Người dùng chỉ nhận một phần câu trả lời; bộ nhớ có thể chưa được cập nhật như mong muốn | Xác định rõ chính sách lưu câu trả lời hoàn chỉnh, phần đã phát hoặc bỏ lượt; kiểm tra hành vi cụ thể của Advisor với stream. |
| Tool gọi nhiều bước trung gian | Lịch sử có thể không phản ánh đủ mọi tool call/result | Chủ động thiết kế audit/tool log nếu workflow cần tái hiện từng thao tác. |

Đừng nhầm **tính nhất quán của repository** với **tính đúng đắn của hội thoại**. Một hệ quản trị dữ liệu có transaction vẫn không tự biết hai câu hỏi nào phải được xử lý trước. Với hội thoại đòi hỏi thứ tự chặt chẽ (chốt đơn, chỉnh sửa cấu hình, xác nhận giao dịch), ứng dụng cần cơ chế điều phối ở cấp `conversationId`.

Repository in-memory đủ tiện cho thực hành một tiến trình nhưng không đủ cho bài toán đa instance hoặc yêu cầu lưu sau khi restart. Repository bền vững như JDBC giúp dữ liệu tồn tại lâu hơn, song vẫn cần kế hoạch migration schema, bảo vệ dữ liệu, thời hạn lưu giữ và dọn dẹp lịch sử. Sự tồn tại của repository bền vững cũng không có nghĩa câu hỏi được mô hình nhớ vô thời hạn: cửa sổ lưu trữ vẫn có thể loại các message cũ.

## 9. Quyền riêng tư và quan sát hệ thống

Bộ nhớ giúp trợ lý hữu ích hơn nhưng cũng có thể lưu dữ liệu nhạy cảm. Trước khi bật lưu lâu dài, cần xác định thông tin được lưu vì mục đích gì, ai được truy cập và có thể xóa khi nào.

Trong ứng dụng thực tế:

1. **Xác thực và phân quyền**: xác minh người dùng sở hữu hội thoại trước khi đưa `conversationId` vào Advisor; áp dụng kiểm tra tương ứng cho truy vấn ngữ nghĩa.
2. **Giảm dữ liệu**: không lưu secret, access token, mật khẩu hoặc dữ liệu cá nhân không cần cho mục tiêu hội thoại. Cân nhắc lọc/redact trước khi ghi và trước khi gửi đến mô hình bên thứ ba.
3. **Thời hạn lưu và xóa**: có quy trình hết hạn phiên, xóa lịch sử, xóa dữ liệu vector/tóm tắt liên quan theo chính sách.
4. **Log có giới hạn**: đo thời gian đọc/ghi, số message truy hồi, token ước lượng, lỗi Advisor, hiệu năng model; tránh log toàn văn prompt/response theo mặc định.
5. **Chống prompt injection**: phân biệt lời người dùng hiện tại, lịch sử và tài liệu truy hồi. Nội dung từng được lưu không trở thành chỉ thị có độ ưu tiên cao hơn hướng dẫn hệ thống.

Các chỉ số hữu ích cho vận hành gồm: tỷ lệ truy hồi bộ nhớ thành công, số message được ghép, token đầu vào/đầu ra, độ trễ đọc repository, độ trễ gọi mô hình, lỗi ghi và số lần bộ nhớ bị cắt theo cửa sổ. Với dữ liệu thực, nên liên kết các phép đo bằng correlation/request ID nhưng tránh để ID lộ thông tin người dùng.

## 10. Thực hành quan sát luồng đọc–ghi

Thực hiện kịch bản sau trên ứng dụng đã cấu hình `MessageChatMemoryAdvisor`; trước khi thử nghiệm production cần có kho lưu phù hợp:

1. **Lượt đầu**: gọi `reply("demo-A", "Tôi đang xây chatbot tra cứu đơn hàng.")`. Kiểm tra kho lưu có dữ liệu của lượt này khi thao tác thành công.
2. **Lượt nối tiếp**: gọi `reply("demo-A", "Tôi nên nhớ những trường dữ liệu nào?")`. Quan sát câu trả lời có căn cứ vào ngữ cảnh chatbot đơn hàng.
3. **Cô lập hội thoại**: dùng `demo-B` hỏi cùng câu “Tôi nên nhớ những trường dữ liệu nào?”. Lịch sử của `demo-A` không được xuất hiện trong `demo-B`.
4. **Kiểm tra cửa sổ**: gửi đủ lượt để vượt ngưỡng `maxMessages`. Quan sát thông điệp cũ bị loại khỏi lịch sử được giữ theo chính sách, trong khi các lượt gần đây còn khả dụng.
5. **Khởi động lại ứng dụng**: nếu dùng `InMemoryChatMemoryRepository`, kiểm tra dữ liệu không còn được duy trì qua tiến trình mới; nếu dùng repository bền vững, kiểm tra đọc lại từ cùng kho lưu trữ.
6. **Giả lập lỗi hoặc retry**: xác định ứng dụng biểu hiện ra sao nếu model lỗi, ghi thất bại hoặc cùng request bị gửi lại. Đừng coi mọi kết quả đều giống nhau giữa các Advisor/phiên bản.

Trong mỗi thí nghiệm, ghi nhận riêng ba trạng thái: **lịch sử trước lượt**, **ngữ cảnh đưa vào model**, **lịch sử sau lượt**. Cách quan sát này chỉ ra được chỗ dữ liệu bị mất, lặp, cắt hoặc lẫn sang hội thoại khác.

### Câu hỏi tự kiểm tra

- Vì sao hai request có cùng câu hỏi nhưng khác `conversationId` có thể nhận câu trả lời khác nhau?
- Nếu `ChatMemoryRepository` có 100 message, tại sao mô hình vẫn có thể chỉ nhìn thấy vài message cuối?
- Điều gì có thể xảy ra nếu vừa tự gọi `chatMemory.add()` vừa dùng `MessageChatMemoryAdvisor` cho cùng một lượt?
- Vì sao Vector Store cần metadata phân quyền, kể cả khi thông điệp ở `ChatMemory` đã tách theo hội thoại?
- Trong trường hợp response stream bị ngắt, cần xác định chính sách lưu phản hồi thế nào để lượt sau không nhận lịch sử sai lệch?

## 11. Những nguyên tắc cần mang sang bài triển khai

Một hệ thống Spring AI có bộ nhớ hoạt động ổn định khi các ranh giới sau rõ ràng: **ứng dụng kiểm tra quyền truy cập và định danh hội thoại; Memory Advisor điều phối lịch sử trong quá trình gọi; `ChatMemory` áp dụng chính sách thông điệp; `ChatMemoryRepository` lưu trạng thái; `ChatModel` chỉ xử lý ngữ cảnh được gửi; Vector Store bổ sung truy hồi ngữ nghĩa khi được cấu hình riêng**.

Giữ đúng `conversationId`, chọn chính sách cửa sổ tương ứng ngân sách token, kiểm soát thông tin đưa vào prompt và xác minh hành vi ghi của Advisor là bốn việc quan trọng nhất khi chuyển từ chatbot một lượt sang trợ lý có khả năng tiếp nối hội thoại. Khi hệ thống mở rộng, cần thiết kế thêm quyền riêng tư, chống trùng request, thứ tự xử lý và quan sát lỗi để bộ nhớ vừa hữu ích vừa đáng tin cậy.
