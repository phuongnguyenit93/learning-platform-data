# Phân biệt xóa khỏi kho bộ nhớ với chỉ rút gọn ngữ cảnh gửi đi trong Spring AI

## 1. Cùng là “cửa sổ thông điệp”, nhưng có hai kết quả rất khác nhau

Một trợ lý hội thoại đã trao đổi với người dùng 100 thông điệp, nhưng ở lượt hỏi tiếp theo chỉ gửi 12 thông điệp gần đây đến mô hình. Khi đó, **98 thông điệp còn lại đã bị xóa khỏi nơi lưu trữ, hay chúng vẫn tồn tại nhưng tạm thời không được đưa vào prompt?**

Đây là hai cách quản lý dữ liệu khác nhau về kiến trúc, hành vi và nghĩa vụ bảo vệ thông tin:

- **Cắt cửa sổ tại bộ nhớ lưu trữ (retention/eviction):** thông điệp cũ không còn thuộc tập thông điệp mà `ChatMemory` duy trì trong repository tương ứng. Khi thao tác lưu gây vượt giới hạn, cơ chế cửa sổ có thể loại các thông điệp cũ khỏi trạng thái được lưu.
- **Rút gọn ngữ cảnh khi gọi mô hình (prompt-time trimming):** lịch sử gốc vẫn được lưu trong kho có thẩm quyền; ứng dụng chỉ **chọn một phần** lịch sử để gửi cho `ChatModel` ở lượt hiện tại.

Kết quả mô hình nhìn thấy có thể giống nhau, nhưng khả năng truy xuất về sau, chi phí lưu trữ, quyền xóa dữ liệu và tính nhất quán **khác nhau căn bản**.

Bài thuộc chương **Cửa sổ thông điệp** của module **SPRING_AI_MEMORY_ADVISORS**. Phạm vi module là quản lý ngữ cảnh hội thoại trong Spring AI bằng `ChatMemory`, `ChatMemoryRepository` và Advisor của `ChatClient`; thực hành đọc/ghi lịch sử, giới hạn cửa sổ, bổ sung truy hồi ngữ nghĩa bằng Vector Store và kiểm soát quyền riêng tư, chi phí, tính nhất quán.

### Mục tiêu học tập

Sau bài này, bạn sẽ:

1. Phân biệt **lịch sử được lưu**, **lịch sử `ChatMemory` trả về** và **ngữ cảnh mô hình nhận được**.
2. Giải thích cách `MessageWindowChatMemory` giới hạn lịch sử và tại sao đây không đơn thuần là thao tác cắt prompt.
3. Thiết kế cơ chế rút gọn ngữ cảnh nhưng vẫn giữ bản ghi hội thoại đầy đủ khi nghiệp vụ yêu cầu.
4. Đánh giá lựa chọn theo quyền riêng tư, chính sách lưu giữ, ngân sách token và chi phí hạ tầng.
5. Kiểm tra được thông điệp bị loại khỏi repository thật hay chỉ bị loại khỏi prompt.
6. Nhận diện các sai lầm khi kết hợp Memory Advisor, transcript archive, tóm tắt và Vector Store.

## 2. Ba phạm vi dữ liệu phải tách riêng

Hãy tưởng tượng hệ thống có ba tập dữ liệu liên quan:

| Phạm vi | Định nghĩa | Ai điều khiển? | Có nhất thiết đầy đủ? |
| --- | --- | --- | --- |
| **Transcript gốc** | Những lượt trao đổi ứng dụng chủ động lưu làm bản ghi hệ thống | Tầng lưu trữ lịch sử riêng nếu ứng dụng thiết kế | Có thể đầy đủ, tùy chính sách ghi nhận và xóa |
| **Trạng thái `ChatMemory`** | Các `Message` ứng dụng có thể đọc theo `conversationId` qua API bộ nhớ | `ChatMemory` và `ChatMemoryRepository` | Không; có thể chỉ giữ cửa sổ mới nhất |
| **Prompt gửi mô hình** | Các message/instruction/context được chọn cho một lần gọi | `ChatClient`, Advisor và logic ghép ngữ cảnh | Thường là tập con của dữ liệu sẵn có |

**Không phải ứng dụng nào cũng có ba lớp độc lập.** Nếu chỉ triển khai `MessageWindowChatMemory` trên một repository, tập thông điệp của repository đó có thể chính là lịch sử duy nhất đang được lưu cho `ChatMemory`. Nếu muốn vừa giữ lịch sử đầy đủ vừa chỉ gửi một phần, ứng dụng phải **thiết kế thêm cơ chế lưu transcript** hoặc một `ChatMemory` tùy biến có quy tắc lưu đầy đủ và truy xuất có giới hạn.

Hai đẳng thức dễ gây nhầm lẫn cần bác bỏ:

```text
"Không có trong prompt"        != "Đã bị xóa khỏi storage"
"Không có trong ChatMemory.get" != "Đã bị xóa khỏi mọi nơi lưu trữ"
```

Trái lại, nếu đã xác nhận repository duy nhất bị cắt khi ghi và không có archive, bản sao, index hay backup nào khác thì dữ liệu cũ không còn được truy xuất qua repository đó.

## 3. Hai luồng xử lý: cắt lúc ghi và cắt lúc đọc

### 3.1. Cắt cửa sổ của bộ nhớ khi ghi

```mermaid
flowchart TD
    A[Nhận lượt hội thoại mới] --> B[ChatMemory đọc trạng thái hiện có]
    B --> C[Ghép các message mới]
    C --> D{Vượt giới hạn maxMessages?}
    D -->|Có| E[Áp dụng chính sách giữ cửa sổ]
    D -->|Không| F[Giữ toàn bộ trạng thái hợp lệ]
    E --> G[ChatMemoryRepository lưu trạng thái sau cắt]
    F --> G
    G --> H[ChatMemory.get ở lượt sau]
    H --> I[Advisor bổ sung phần lịch sử còn lại]
    I --> J[ChatModel]
```

Đây là mô hình tư duy cho bộ nhớ có **giới hạn lưu giữ**. Với `MessageWindowChatMemory` trong Spring AI, giới hạn message là một phần của **chính sách quản lý bộ nhớ**. Khi ghi các message mới, cửa sổ có thể loại những message cũ và cập nhật trạng thái trong `ChatMemoryRepository`; `get(conversationId)` về sau trả lại tập hiện được giữ. Không nên xem `maxMessages` là bộ lọc chỉ chạy ở phút cuối trước khi gọi model.

Chi tiết về cách xử lý `SystemMessage`, ranh giới cửa sổ và thao tác repository có thể khác theo phiên bản/implementation; khi cần cam kết dữ liệu có còn lưu hay không, phải kiểm chứng hành vi của phiên bản đang triển khai **và kiểm tra chính repository**.

### 3.2. Chỉ rút gọn khi xây prompt

```mermaid
flowchart TD
    A[Nhận lượt hội thoại mới] --> B[Đọc lịch sử gốc từ Transcript Store]
    B --> C[Chọn các lượt gần đây hoặc theo ngân sách token]
    C --> D[Thêm system instruction và câu hỏi mới]
    D --> E[ChatModel chỉ thấy ngữ cảnh đã chọn]
    E --> F[Nhận AssistantMessage]
    F --> G[Append câu hỏi và phản hồi vào Transcript Store]
    G --> H[Transcript Store vẫn giữ lịch sử theo retention policy]
```

Ở chiến lược này, thao tác chọn `history.subList(...)` hoặc truy vấn `LIMIT N` chỉ quyết định **phần đi vào prompt**; nó không thay đổi toàn bộ lịch sử gốc. Một luồng ghi riêng lưu các message mới vào kho dài hạn, trừ khi ứng dụng chủ động xóa theo chính sách.

Hai sơ đồ có thể cùng gửi 6 message đến model, nhưng trong sơ đồ thứ hai vẫn có thể truy vấn 100 message từ transcript store. Ngay cả khi không gửi lịch sử cũ vào prompt, nó vẫn phát sinh chi phí lưu, yêu cầu phân quyền và trách nhiệm xóa.

## 4. Thí dụ bằng dữ liệu cụ thể: 10 thông điệp và cửa sổ 6

Giả sử hội thoại có 5 lượt thành công. Mỗi lượt đơn giản gồm một `UserMessage` và một `AssistantMessage`:

```text
Lượt 1: U1 A1
Lượt 2: U2 A2
Lượt 3: U3 A3
Lượt 4: U4 A4
Lượt 5: U5 A5

Tổng: 10 message (không tính system/tool)
```

Sau khi dùng giới hạn 6 message, trong tình huống thông thường không có ràng buộc giữ message đặc biệt:

| Câu hỏi | Cửa sổ được áp dụng khi lưu | Chỉ rút gọn ngữ cảnh gửi đi |
| --- | --- | --- |
| Model được cung cấp lịch sử nào ở lượt sau? | `U3,A3,U4,A4,U5,A5` | Có thể cùng tập `U3,A3,U4,A4,U5,A5` |
| Kho dùng làm lịch sử chính còn dữ liệu gì? | Có thể chỉ còn cửa sổ 6 message | Vẫn giữ `U1,A1,...,U5,A5` |
| `get(conversationId)` của một bộ nhớ cửa sổ trả gì? | Tập message còn trong cửa sổ | Tùy cách viết adapter; transcript gốc vẫn đủ 10 |
| Có thể khôi phục nội dung lượt 1 từ chính kho này? | Không, nếu kho đã loại và không có bản khác | Có, nếu retention policy còn cho phép |
| Chi phí token của prompt giống nhau? | Có thể | Có thể |
| Nghĩa vụ bảo vệ thông tin cũ kết thúc chưa? | Chỉ khi dữ liệu thật sự không còn ở mọi nơi thuộc phạm vi cần xóa | Chưa; transcript cũ vẫn tồn tại |

Bảng dùng hai **thiết kế minh họa** và cố tình tách “kho lịch sử chính” khỏi backup, log, event store, summary hoặc Vector Store. Trong một hệ thống production, phải kiểm tra tất cả nơi có bản sao để xác định dữ liệu đã bị xóa hoàn toàn hay chưa.

### Vì sao không nói “cửa sổ 6 = ba lượt”?

Một message có thể rất dài, một lượt có thể có tool call, tool result, nhiều phản hồi hoặc system message. Chính sách của `MessageWindowChatMemory` dựa trên **số lượng message**, không tự bảo đảm luôn giữ trọn ba cặp hỏi–đáp hay vừa đúng một ngân sách token cố định. Nếu bắt buộc giữ toàn bộ lượt trao đổi hoặc chuỗi tool call có liên hệ, hãy thiết kế phép chọn phù hợp cấu trúc giao dịch.

## 5. MessageWindowChatMemory thực sự là thành phần nào?

`MessageWindowChatMemory` là một implementation của `ChatMemory`; nó áp dụng cửa sổ thông điệp lên dữ liệu mà bộ nhớ quản lý. `ChatMemoryRepository` là lớp chịu trách nhiệm lưu trữ message theo `conversationId`. `MessageChatMemoryAdvisor` là thành phần đưa lịch sử phù hợp vào luồng `ChatClient`.

```java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;

ChatMemoryRepository repository = new InMemoryChatMemoryRepository();

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(6)
        .build();
```

Ở cấu hình trên:

- `repository` là nơi lưu dữ liệu mà `ChatMemory` dùng.
- `memory.add(conversationId, messages)` áp dụng chính sách cập nhật bộ nhớ, có thể loại message cũ khi vượt giới hạn.
- `memory.get(conversationId)` lấy những message **hiện được bộ nhớ giữ**; nó không đảm bảo trả toàn bộ lịch sử từ đầu cuộc đời hội thoại.
- `maxMessages(6)` không phải `maxTokens(6)` và không phải “sáu message được gửi, trong khi kho chắc chắn giữ tất cả”.
- Repository in-memory không duy trì dữ liệu khi ứng dụng khởi động lại. Việc lưu bền vững phụ thuộc loại repository được cấu hình.

Khi chuyển sang repository bền vững như JDBC, `MessageWindowChatMemory` vẫn là lớp thực thi chính sách cửa sổ. **Chuyển từ in-memory sang JDBC không tự biến bộ nhớ cửa sổ thành kho lưu transcript vĩnh viễn.**

### Một ngoại lệ cần chú ý: SystemMessage

Một số implementation cửa sổ có quy tắc đặc biệt để giữ hoặc thay thế system message. Vì vậy không nên khẳng định cứ đủ `maxMessages` thì **chính xác N message mới nhất theo timestamp** luôn được giữ trong mọi trường hợp. Khi nghiên cứu hành vi xóa, hãy kiểm tra loại message, thông điệp hệ thống được quản trị thế nào và phiên bản Spring AI đang dùng.

## 6. Ví dụ A: bộ nhớ cửa sổ gắn với ChatClient

Cấu hình theo API Spring AI 1.x, giả sử môi trường đã có `ChatClient.Builder` và dependency model:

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
class BoundedMemoryConfig {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(6)
                .build();
    }

    @Bean
    ChatClient boundedChatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultSystem("Bạn là trợ lý học Spring AI; trả lời tiếng Việt.")
                .defaultAdvisors(MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

Service:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;

class ConversationService {

    private final ChatClient chatClient;

    ConversationService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    // Caller phải kiểm tra quyền sở hữu conversationId trước khi gọi.
    String reply(String conversationId, String text) {
        return chatClient.prompt()
                .user(text)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, conversationId
                ))
                .call()
                .content();
    }
}
```

Ở đây Memory Advisor tự đọc/ghi message qua `ChatMemory`. **Nếu chỉ có repository này, ứng dụng chưa triển khai kho transcript dài hạn độc lập.** Đừng kỳ vọng sau khi vượt ngưỡng có thể truy hồi mọi phát ngôn cũ từ chính `ChatMemory.get(...)`.

### Quan sát kết quả

Sau mỗi lượt thành công, có thể đọc số message còn lưu qua API:

```java
String id = "demo-window";
int currentMessages = memory.get(id).size();
System.out.println("Messages in ChatMemory: " + currentMessages);
```

Ví dụ này chỉ dùng để quan sát trong môi trường thử nghiệm. Trong thực tế, để chứng minh dữ liệu bị xóa **khỏi repository**, cần kiểm tra cơ sở dữ liệu/repository theo hành vi thật của implementation, không kết luận chỉ từ số lượng message được trả về ở một lớp wrapper có thể áp dụng filter khi đọc.

## 7. Ví dụ B: lưu transcript đầy đủ, chỉ chọn cửa sổ lúc gọi mô hình

Nếu nghiệp vụ cần tra cứu, xuất, kiểm toán hoặc tái xử lý toàn bộ lịch sử theo thời hạn lưu trữ được phép, hãy tách kho transcript dài hạn và bước chọn context.

Thiết kế minh họa:

```text
Authenticated Request
    |
    +--> TranscriptStore.read(conversationId)  [đủ lịch sử được phép lưu]
    |        |
    |        +--> ContextSelector.select(...)   [chỉ các message cần gửi]
    |                      |
    |               ChatModel / Prompt
    |
    +<-- AssistantMessage
             |
             +--> TranscriptStore.append(user + assistant)
```

Mẫu mã dưới đây dùng `TranscriptStore` là **giao diện do ứng dụng tự thiết kế**, không phải lớp có sẵn trong Spring AI. Để mã ngắn và nhấn mạnh cơ chế chọn context, `lastMessages(...)` chọn theo số lượng; trong production cần xét ngân sách token, thứ tự cặp message và tính toàn vẹn của tool message.

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

// Giao diện tùy biến do ứng dụng triển khai trên một kho lưu bền vững.
interface TranscriptStore {
    List<Message> read(String conversationId);
    void append(String conversationId, List<Message> messages);
}

class FullTranscriptAssistant {

    private final ChatModel model;
    private final TranscriptStore transcriptStore;

    FullTranscriptAssistant(ChatModel model, TranscriptStore transcriptStore) {
        this.model = model;
        this.transcriptStore = transcriptStore;
    }

    String reply(String conversationId, String question) {
        // Tầng gọi phải xác thực và phân quyền với conversationId.
        List<Message> persisted = transcriptStore.read(conversationId);
        int start = Math.max(0, persisted.size() - 6);
        List<Message> recent = persisted.subList(start, persisted.size());

        List<Message> prompt = new ArrayList<>();
        prompt.add(new SystemMessage(
                "Bạn là trợ lý học Spring AI; trả lời bằng tiếng Việt."
        ));
        prompt.addAll(recent);
        UserMessage currentQuestion = new UserMessage(question);
        prompt.add(currentQuestion);

        ChatResponse response = model.call(new Prompt(prompt));
        AssistantMessage answer = response.getResult().getOutput();

        // Chỉ thêm lượt mới; không ghi đè toàn bộ transcript.
        transcriptStore.append(
                conversationId, List.of(currentQuestion, answer)
        );
        return answer.getText();
    }
}
```

**Ý nghĩa quan trọng:**

- `persisted` vẫn chứa lịch sử đầy đủ mà kho đang giữ, ví dụ 100 message.
- `recent` chỉ là phần dùng để dựng `Prompt`; `subList(...)` không xóa dữ liệu trong `TranscriptStore`.
- Sau câu trả lời, `append(...)` lưu thêm message mới, **không thay thế transcript bằng tập `recent`**.
- Đoạn mã **không gắn Memory Advisor**; ứng dụng đang tự điều phối đọc/ghép prompt/lưu để tránh cơ chế ghi trùng.
- `append` cần được triển khai theo chính sách bền vững, xử lý lỗi và idempotency của ứng dụng. Một method tên `append` tự nó chưa bảo đảm atomicity hoặc tính nhất quán dưới tải đồng thời.

Trong production, nên truy vấn đúng phần history cần thiết (theo lượt, token hoặc thời gian) ngay tại storage thay vì luôn tải hàng chục nghìn message rồi cắt trong bộ nhớ JVM. Nếu vẫn phải giữ transcript đầy đủ, hãy có API riêng để đọc toàn bộ với phân trang và quyền truy cập rõ ràng.

### Nếu vẫn muốn dùng ChatClient/Advisor?

Có thể viết một `ChatMemory` tùy biến hoặc một Advisor điều phối đọc transcript, chỉ lựa chọn message để ghép prompt nhưng không xóa bản ghi đầy đủ. Trọng tâm thiết kế là tách **write policy** (append/retention của kho) và **read policy** (chọn ngữ cảnh cho lần gọi). Cần chắc chắn Advisor được dùng không đồng thời ghi/cắt vào kho transcript gốc theo cách trái với mục tiêu lưu đầy đủ.

## 8. So sánh quyết định thiết kế

| Tiêu chí | Cắt/xóa trạng thái trong repository của ChatMemory | Chỉ rút gọn prompt, giữ transcript đủ |
| --- | --- | --- |
| Khi nào loại thông điệp khỏi tập đang dùng? | Khi cập nhật bộ nhớ theo chính sách cửa sổ | Khi chọn ngữ cảnh cho mỗi lần gọi |
| Kho lịch sử gốc | Có thể chỉ còn cửa sổ; bản cũ đã bị loại khỏi kho này | Vẫn còn theo chính sách retention độc lập |
| Khả năng tìm lại lượt rất cũ | Không nếu đã bị loại và không có kho khác | Có khi bản ghi vẫn còn và người gọi được phân quyền |
| Token gửi model | Có thể giảm | Cũng có thể giảm tương đương |
| Chi phí lưu trữ | Thường thấp hơn ở kho bộ nhớ cửa sổ | Cao hơn vì giữ nhiều transcript |
| Chi phí đọc prompt | Đơn giản nếu memory đã giới hạn | Cần truy vấn/chọn context hiệu quả |
| Hỗ trợ kiểm toán lịch sử đầy đủ | Chưa đủ nếu không có archive | Phù hợp hơn, nhưng cần quản trị retention và quyền |
| Quyền xóa dữ liệu | Xóa khỏi kho window không chứng minh mọi bản sao đã xóa | Phải xóa cả archive và các bản sao/index |
| Tóm tắt/RAG dài hạn | Cần thiết kế bổ sung vì message cũ có thể mất | Có thể dựng từ transcript được phép lưu |
| Độ phức tạp triển khai | Ít hơn nếu chỉ cần trí nhớ ngắn hạn | Lớn hơn: lưu bền vững, truy vấn, phân quyền, retention |

**Không có một lựa chọn đúng cho mọi ứng dụng.** Chatbot hỏi–đáp đơn giản có thể chỉ cần bộ nhớ cửa sổ, trong khi hệ thống chăm sóc khách hàng phải tra soát hội thoại thường cần transcript archive riêng với chính sách lưu giữ rõ ràng.

## 9. Prompt-time trimming khác gì “tóm tắt rồi ghi đè”?

Có ít nhất ba cách giảm lượng ngữ cảnh:

1. **Loại khỏi prompt:** vẫn giữ transcript gốc, nhưng không gửi một số message cũ. Đây là **rút gọn chọn lọc**.
2. **Tóm tắt để gửi:** giữ hoặc truy xuất được lịch sử gốc, tạo bản tóm tắt và chỉ gửi tóm tắt cùng cửa sổ gần đây. Bản tóm tắt cần có nguồn/thời điểm và có thể sai hoặc thiếu chi tiết.
3. **Tóm tắt rồi thay thế dữ liệu lưu:** xóa hoặc ghi đè các message chi tiết trong kho bằng bản tóm tắt. Đây là **biến đổi trạng thái lưu trữ** và có thể mất khả năng phục hồi nguyên văn hội thoại.

Cả ba đều có thể tạo prompt ngắn, nhưng chỉ hai cách đầu **có thể** giữ nguyên bản ghi gốc nếu retention policy không xóa nó.

Một rủi ro khác: thông tin đã bị loại khỏi phần lịch sử gần đây có thể vẫn xuất hiện trong bản tóm tắt hoặc kết quả truy hồi Vector Store. Vì vậy, “không còn trong cửa sổ message” không có nghĩa mô hình **không thể** nhìn thấy dữ liệu đó qua kênh ngữ cảnh khác.

## 10. Tương tác với Vector Store và bộ nhớ ngữ nghĩa

`ChatMemoryRepository` chủ yếu phục vụ lịch sử theo `conversationId` và thứ tự message; Vector Store phục vụ truy hồi các mẩu tri thức liên quan về mặt ngữ nghĩa. Chúng có thể được kết hợp nhưng là **những kho khác nhau với vòng đời dữ liệu khác nhau**.

Ví dụ trợ lý đã quên trong cửa sổ rằng người dùng chọn PostgreSQL ở lượt đầu. Nếu ứng dụng trước đó lưu quyết định này dưới dạng tri thức ngữ nghĩa, truy vấn “Lúc trước tôi chọn cơ sở dữ liệu nào?” có thể truy hồi lại mẩu ký ức “đã chọn PostgreSQL” dù các `UserMessage` cũ đã bị loại khỏi `MessageWindowChatMemory`.

```mermaid
flowchart LR
    A[Người dùng hỏi hiện tại] --> C[Context Builder]
    M[ChatMemory gần đây] --> C
    V[Vector Store: tri thức liên quan có phân quyền] --> C
    S[System instructions] --> C
    C --> P[Prompt có giới hạn token]
    P --> L[ChatModel]
```

Lưu ý:

- Cắt `MessageWindowChatMemory` không tự xóa embedding hoặc tài liệu trong Vector Store.
- Chỉ bỏ mẩu ký ức vector khỏi một kết quả tìm kiếm **không** phải xóa khỏi Vector Store.
- Muốn “quên” một thông tin theo yêu cầu hợp lệ của người dùng, phải xem xét repository, transcript archive, tóm tắt, semantic memory, cache, logs và backup theo quy trình lưu/xóa đã định.
- Dữ liệu truy hồi có thể đã lỗi thời hoặc mâu thuẫn với lời người dùng mới; chỉ đưa vào prompt như dữ liệu tham khảo, kèm lọc tenant/quyền và ưu tiên thông tin cập nhật khi thích hợp.

## 11. Tác động đến chi phí và hiệu năng

### 11.1. Token và độ trễ của mô hình

Chi phí lần gọi model phụ thuộc lượng token thực sự đi vào prompt và token đầu ra, không chỉ số dòng repository đang chứa. Nếu cả hai thiết kế đều gửi 6 message tương tự nhau, chi phí **phần lịch sử gửi model** có thể gần nhau.

Ngân sách cần tính toàn bộ:

```text
Input tokens = system instructions
             + lịch sử đang chọn
             + tóm tắt và dữ liệu RAG (nếu có)
             + câu hỏi hiện tại
             + overhead của format/tool/multimodal
```

`maxMessages(6)` chỉ là giới hạn **số message**, không bảo đảm mô hình nhận tối đa một số token cố định. Một `UserMessage` có thể chứa tài liệu dài hàng nghìn token. Nếu có ngân sách token nghiêm ngặt, cần đo/ước lượng token theo model và dành chỗ cho đầu ra.

### 11.2. Chi phí kho dữ liệu và truy vấn

- **Cắt tại repository:** ít bản ghi trong bộ nhớ hội thoại hơn, đọc nhanh hơn và ít tốn dung lượng hơn nếu không có kho khác.
- **Giữ transcript đầy đủ:** tốn dung lượng lưu, backup, mã hóa, quyền truy cập, truy vấn phân trang và dọn dẹp theo retention policy.
- **Truy hồi theo ngữ nghĩa:** thêm chi phí tạo embedding, lưu vector và truy vấn, nhưng hỗ trợ tìm kiến thức cũ theo độ liên quan.
- **Tóm tắt:** thêm chi phí gọi mô hình hoặc thuật toán tạo summary, đồng thời cần kiểm soát sai lệch nội dung.

Đừng tối ưu chỉ trên số message đang nằm trong prompt. Nếu mỗi lượt tải toàn bộ lịch sử dài nhiều năm rồi `subList(...)`, ứng dụng vẫn chịu chi phí truy vấn, băng thông và heap; hãy giới hạn kết quả ở database hoặc tạo chỉ mục phù hợp.

## 12. Quyền riêng tư: “không gửi” và “đã xóa” là hai khái niệm pháp lý/kỹ thuật khác nhau

Khi người dùng yêu cầu “hãy quên thông tin trước đó”, ứng dụng phải xác định mục tiêu của yêu cầu:

- **Không dùng trong các phản hồi sắp tới:** ngừng đưa thông tin liên quan vào prompt, summary hoặc retrieval. Thông tin có thể vẫn đang lưu theo chính sách retention.
- **Xóa dữ liệu đã lưu:** thực hiện quy trình xóa tại các kho nằm trong phạm vi xóa, bao gồm ChatMemoryRepository, transcript archive, summary/vector index và dữ liệu dẫn xuất; xử lý bản sao lưu theo chính sách và yêu cầu pháp lý áp dụng.
- **Kết thúc phiên hội thoại:** có thể dùng `chatMemory.clear(conversationId)` để xóa trạng thái bộ nhớ của hội thoại trong phạm vi implementation; nó không tự xóa các hệ thống lưu trữ khác.

Về mặt kiến trúc, **chỉ rút gọn prompt không đáp ứng yêu cầu xóa khỏi kho**. Ngược lại, **xóa cửa sổ khỏi ChatMemoryRepository cũng chưa chứng minh mọi dữ liệu liên quan đã được xóa** nếu có lưu log, archive, vector hoặc backup.

### Ví dụ với dữ liệu nhạy cảm

Người dùng từng cung cấp số tài khoản ngân hàng, sau đó hội thoại dài đến mức message ấy không còn trong prompt. Nếu transcript archive vẫn lưu nguyên văn, dữ liệu vẫn cần được bảo vệ như thông tin cá nhân có thể truy cập lại. Nếu một bộ nhớ ngữ nghĩa đã trích xuất thông tin đó, chỉ xóa message khỏi ChatMemory chưa đủ.

Các kiểm soát căn bản gồm phân quyền theo `conversationId` và tenant, tối thiểu hóa dữ liệu, mã hóa khi phù hợp, giới hạn thời gian lưu, che dữ liệu nhạy cảm trong log và quy trình xóa có thể kiểm chứng.

## 13. Tính nhất quán khi có retry, lỗi và hội thoại đồng thời

Cắt ở lúc ghi hoặc chỉ cắt lúc đọc đều cần quy tắc xử lý các trường hợp ngoại lệ.

| Tình huống | Nếu cắt ở ChatMemory | Nếu giữ transcript đủ và cắt prompt |
| --- | --- | --- |
| Gọi model lỗi | Có thể có trạng thái đầu vào đã được lưu hoặc chưa, tùy Advisor | Cần quyết định ghi yêu cầu lỗi hay chỉ ghi khi có phản hồi hợp lệ |
| Ghi dữ liệu lỗi | Lượt sau có thể không thấy phản hồi | Transcript thiếu lượt hoặc có partial record nếu append không bảo đảm atomicity |
| Hai request cùng conversationId | Cả hai có thể cùng đọc lịch sử cũ; thứ tự cập nhật không như mong đợi | Cả hai có thể chọn cùng snapshot, sau đó append chồng chéo |
| Client retry | Có nguy cơ lặp UserMessage/AssistantMessage | Cũng có nguy cơ append trùng |
| Stream bị ngắt | Trạng thái memory sau stream phụ thuộc Advisor/implementation | Phải định nghĩa rõ có append response dở dang hay không |
| Đổi chính sách cửa sổ | Dữ liệu đã bị loại trước đó không tự quay lại | Có thể chọn cửa sổ lớn hơn nếu archive còn chứa dữ liệu |

Với sản phẩm cần thứ tự chính xác, nên tuần tự hóa xử lý theo `conversationId` hoặc dùng cơ chế version/checkpoint. Dùng `requestId`/idempotency key ở tầng nghiệp vụ để nhận diện retry; `conversationId` là khóa hội thoại nên **không thay thế** khóa chống trùng request.

Nếu muốn lưu transcript đầy đủ mà vẫn dùng một Memory Advisor tự động ghi, hãy kiểm tra có đúng **một đường ghi chính** hoặc dùng thiết kế đồng bộ có kiểm soát. Việc vừa để Advisor ghi `ChatMemory` vừa append vào archive có thể hợp lệ nếu đó là **hai mục đích lưu khác nhau**, nhưng cần xác định thứ tự, khả năng lỗi từng bên và quy trình hòa giải dữ liệu.

## 14. Quy trình kiểm thử để phân biệt thật sự xóa hay chỉ ẩn khỏi prompt

Một bài kiểm tra đáng tin phải quan sát ít nhất ba nơi:

1. **Prompt gửi đến ChatModel:** xác minh danh sách message thực tế đã ghép, tránh log toàn văn dữ liệu nhạy cảm.
2. **Kết quả API `ChatMemory.get(conversationId)`:** cho biết bộ nhớ đang trả gì, nhưng một wrapper có thể lọc khi đọc.
3. **Kho dữ liệu gốc mà ứng dụng coi là authoritative:** query trực tiếp repository/transcript store bằng phương thức hợp lệ để biết message cũ còn tồn tại hay không.

### Kịch bản kiểm thử

Giả sử dùng `conversationId = "window-test-A"`, thực hiện 5 lượt hỏi–đáp thành công (10 message) với `maxMessages(6)`:

| Phép kiểm tra | Kết quả cần xác minh | Kết luận hợp lệ |
| --- | --- | --- |
| Sau 2 lượt, quan sát `ChatMemory.get(id)` | Có các message của hai lượt theo chính sách | Bộ nhớ đang giữ lịch sử gần đây |
| Sau 5 lượt, quan sát `ChatMemory.get(id)` | Chỉ còn cửa sổ phù hợp, có thể có ngoại lệ loại message | Bộ nhớ có giới hạn về số message |
| Query repository của `MessageWindowChatMemory` | Các message cũ đã bị loại hay còn ở repository? | Cho biết chính sách thật sự cập nhật storage như thế nào |
| Query transcript archive (nếu có) | Liệu U1/A1 vẫn còn không? | Xác định đã giữ bản ghi lịch sử độc lập hay chưa |
| Quan sát prompt đã tạo | Thông điệp nào thực sự được gửi model? | Xác định rút gọn context hoạt động đúng |
| Thử tăng giới hạn từ 6 lên 12 | U1/A1 có thể đọc trở lại không? | Chỉ khôi phục được khi dữ liệu gốc vẫn tồn tại |

**Sai lầm về kiểm thử:** chỉ hỏi chatbot “Bạn có nhớ câu đầu tiên không?” rồi kết luận dữ liệu đã bị xóa. Mô hình có thể trả lời bằng suy đoán, bằng summary/RAG khác hoặc không nhớ dù repository còn nguyên. Cần kiểm tra trạng thái storage và prompt bằng quan sát kỹ thuật.

### Đặt hai chiến lược cạnh nhau

**Thử nghiệm A — bounded memory:**

```java
ChatMemory boundedMemory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(6)
        .build();
```

Sau các lượt ghi, gọi `boundedMemory.get(id)` và kiểm tra repository đang dùng. Chú ý chính sách đặc biệt dành cho `SystemMessage` nếu có.

**Thử nghiệm B — prompt-time trimming:**

```java
List<Message> fullHistory = transcriptStore.read(id);
int start = Math.max(0, fullHistory.size() - 6);
List<Message> selectedForPrompt =
        fullHistory.subList(start, fullHistory.size());

// Không gọi delete, replace hoặc saveAll với selectedForPrompt.
// Transcript gốc vẫn do lớp lưu trữ quản lý.
```

Sau lời gọi, truy vấn lại `transcriptStore.read(id)` để chứng minh `fullHistory` vẫn tồn tại. Nếu code riêng vô tình dùng `selectedForPrompt` để ghi đè archive thì thiết kế đã biến thành **cắt trạng thái lưu trữ**, dù tên chức năng là `trimPrompt`.

### Tiêu chí chấp nhận

- Cùng `conversationId` mới đọc được lịch sử đúng phạm vi; ID khác không có dữ liệu chéo.
- Có thể chỉ ra rõ đâu là bản lưu dài hạn, đâu là bản bộ nhớ cửa sổ, đâu là prompt.
- Khi đổi giới hạn cửa sổ, dữ liệu chỉ khôi phục được nếu kho nguồn còn bản gốc.
- Nếu có yêu cầu xóa, kết quả được xác minh ở tất cả kho/index thuộc phạm vi.
- Các log phục vụ kiểm thử không tiết lộ toàn bộ transcript nhạy cảm.

## 15. Khi nào nên chọn cách nào?

### Trường hợp A: trợ lý luyện tập ngắn hạn

Người dùng học một chủ đề trong một phiên, không có yêu cầu truy xuất lại mọi câu hỏi cũ. `MessageWindowChatMemory` với giới hạn phù hợp có thể đủ để giúp model nhớ các lượt gần nhất và giới hạn trạng thái bộ nhớ. Cần nêu rõ thời hạn lưu và không hứa lưu transcript đầy đủ nếu thực tế không có.

### Trường hợp B: hỗ trợ khách hàng cần tra soát lịch sử

Ứng dụng cần nhân viên được phép truy xuất các cuộc trò chuyện quá khứ hoặc xuất lịch sử theo quy định nội bộ. Khi đó cần một transcript store có chính sách lưu bền vững/retention, trong khi prompt chỉ chọn các message cần thiết cho mỗi lượt. `ChatMemory` dạng cửa sổ có thể được dùng **song song** cho trí nhớ ngắn hạn, nhưng không được nhầm nó với archive.

### Trường hợp C: trợ lý dài hạn ghi nhớ các quyết định

Ứng dụng cần nhớ “người dùng từng chọn phương án B” sau nhiều tuần. Có thể kết hợp transcript archive, tóm tắt và Vector Store theo quyền truy cập; khi gọi model chỉ chọn phần phù hợp và đặt ngân sách token. Thiết kế cần bảo vệ dữ liệu cũ, giải quyết mâu thuẫn và thực thi quyền xóa trên các kho liên quan.

### Khung quyết định ngắn

Trước khi chọn một cơ chế, trả lời bốn câu hỏi:

1. **Có cần truy xuất lại nguyên văn thông điệp cũ không?** Nếu có, đừng dùng bộ nhớ cửa sổ làm nơi lưu đầy đủ duy nhất.
2. **Yêu cầu “quên” nghĩa là ngừng dùng làm ngữ cảnh hay xóa dữ liệu đã lưu?** Hai mục tiêu cần hai cơ chế khác nhau.
3. **Mô hình cần bao nhiêu ngữ cảnh cho một lượt?** Giới hạn theo token và các message liên quan, không chỉ theo số lượt.
4. **Thông điệp cũ còn tồn tại ở đâu khác?** Xem xét archive, log, cache, summary, vector index và backup.

## 16. Bài tập tự kiểm tra

1. Một `MessageWindowChatMemory` có `maxMessages(6)`, và bạn muốn lấy lại lời nói đầu tiên sau 50 lượt. Vì sao chỉ tăng `maxMessages` lên 100 chưa đủ nếu dữ liệu cũ đã bị loại khỏi repository?
2. Nếu một `TranscriptStore` chứa 1.000 message nhưng ứng dụng chỉ gửi 10 message gần nhất vào `ChatModel`, điều gì đã được rút gọn và điều gì chưa bị xóa?
3. Khi `ChatMemory.get(id)` chỉ trả về 6 message, tại sao vẫn cần quan sát repository và các kho bản sao trước khi khẳng định hệ thống đã “quên” dữ liệu?
4. Có gì khác nhau giữa **cắt khỏi prompt**, **tóm tắt rồi giữ bản gốc** và **tóm tắt rồi ghi đè bản gốc**?
5. Vì sao `maxMessages(12)` không bảo đảm prompt dưới một ngân sách 4.000 token?
6. Nếu người dùng yêu cầu xóa thông tin cá nhân, việc loại message khỏi cửa sổ gần nhất đã đáp ứng yêu cầu xóa toàn bộ chưa?
7. Trong ứng dụng có nhiều người dùng, tại sao cả `TranscriptStore` và `ChatMemory` đều cần ranh giới `conversationId`/tenant và phân quyền?
8. Nếu hai request đồng thời chọn cùng một snapshot lịch sử, điều gì có thể xảy ra với thứ tự transcript được append?
9. Nếu Vector Store đã lưu một mẩu ký ức từ message cũ, vì sao chỉ xóa khỏi `MessageWindowChatMemory` chưa đủ?
10. Trong ví dụ prompt-time trimming, điều gì sẽ xảy ra nếu lập trình viên thay `append(newMessages)` bằng `replaceAll(selectedForPrompt)`?

## 17. Những nguyên tắc cần ghi nhớ

**Cửa sổ thông điệp có thể tồn tại ở hai tầng khác nhau: tầng lưu trữ bộ nhớ và tầng chọn ngữ cảnh cho mô hình.** `MessageWindowChatMemory` thực thi chính sách giữ số message hữu hạn của `ChatMemory`; khi quá giới hạn, thông điệp cũ có thể không còn trong repository mà bộ nhớ này quản lý. Ngược lại, prompt-time trimming chỉ chọn một phần lịch sử để gửi đi; kho transcript gốc vẫn được giữ nếu ứng dụng không chủ động xóa hoặc ghi đè nó.

Khi dùng `ChatMemoryRepository`, Memory Advisor và `ChatClient`, hãy luôn xác định **nguồn dữ liệu có thẩm quyền**, **thời điểm cắt**, **cách chọn prompt**, **nơi lưu bản sao** và **quy trình xóa**. Rút gọn prompt giúp giảm token, còn giới hạn lưu giữ giúp hạn chế trạng thái bộ nhớ; hai việc có thể bổ sung cho nhau nhưng không thể dùng thay thế nhau. Kết luận “đã xóa dữ liệu” chỉ có cơ sở khi kiểm tra đúng các kho lưu trữ liên quan theo chính sách hệ thống.
