# Nhận diện lịch sử đã có trong prompt và nguy cơ lặp thông điệp

> **Chương:** MessageChatMemoryAdvisor  
> **Phạm vi:** Spring AI Memory Advisors — phối hợp `ChatClient`, `MessageChatMemoryAdvisor`, `ChatMemory` và `ChatMemoryRepository` để đưa lịch sử hội thoại vào ngữ cảnh **một lần, đúng nguồn, đúng cuộc hội thoại**. Bài học tập trung vào nhận diện lịch sử đã tồn tại trong prompt và xử lý nguy cơ nhân đôi thông điệp, cùng các hệ quả về quyền riêng tư, token, chi phí và tính nhất quán.

## Mục tiêu học tập

Khi người dùng hỏi tiếp “Thế còn cách cấu hình?”, chatbot cần biết “thế” đang nói đến điều gì. Memory Advisor có thể đọc các message trước đó rồi thêm chúng vào yêu cầu gửi đến mô hình. Nhưng nếu ứng dụng **đã tự chèn lịch sử vào prompt**, hoặc **đã ghi cùng một lượt vào memory trước khi Advisor xử lý**, lịch sử có thể xuất hiện nhiều lần.

Sau bài này, bạn sẽ:

1. Phân biệt **lịch sử trong prompt** với **lịch sử đang lưu trong ChatMemory**.
2. Xác định các đường dẫn khiến message bị thêm lặp: `.messages(history)`, `ChatMemory.add(...)`, hai Advisor, dữ liệu RAG, retry và luồng đồng thời.
3. Kiểm tra bằng chứng ở cả **trước lời gọi**, **history đọc lại** và **request thực sự đi vào ChatModel**.
4. Thiết kế một nơi chịu trách nhiệm chèn và ghi message cho mỗi lượt chat.
5. Biết khi nào nên khử trùng lặp, khi nào việc lặp cùng một câu thực ra là hợp lệ.
6. Viết các bài kiểm thử thực tế cho cửa sổ memory, isolation, idempotency, chi phí và bảo vệ dữ liệu.

## 1. Tình huống: một câu nói xuất hiện hai lần

Người dùng chat hai lượt:

```text
Lượt 1:
USER:      Tôi đang học ChatMemory trong Spring AI.
ASSISTANT: ChatMemory cung cấp API để lưu và lấy thông điệp theo hội thoại.

Lượt 2:
USER:      Hãy cho ví dụ Java.
```

Nếu ứng dụng dùng memory Advisor đúng cách, request logic tới model ở lượt 2 sẽ có lịch sử cần thiết rồi tới câu hỏi hiện tại:

```text
[U1] Tôi đang học ChatMemory trong Spring AI.
[A1] ChatMemory cung cấp API ...
[U2] Hãy cho ví dụ Java.
```

Nhưng nếu service đã lấy `chatMemory.get(conversationId)` và tự truyền danh sách ấy vào `.messages(history)` **trước khi gọi một ChatClient đã gắn `MessageChatMemoryAdvisor`**, Advisor có thể tiếp tục đọc cùng lịch sử và bổ sung một bản nữa:

```text
[U1] Tôi đang học ChatMemory trong Spring AI.
[A1] ChatMemory cung cấp API ...
[U1] Tôi đang học ChatMemory trong Spring AI.   <-- lặp
[A1] ChatMemory cung cấp API ...                  <-- lặp
[U2] Hãy cho ví dụ Java.
```

Đây là mô hình minh họa nguy cơ **nhân đôi ngữ cảnh trong prompt**, không phải khẳng định thứ tự/định dạng chính xác của mọi phiên bản Spring AI. Cách ghép cụ thể tùy loại Advisor, API message và các bước biến đổi khác.

Điểm đáng chú ý: **kho memory có thể vẫn chỉ giữ U1 và A1 một lần**, trong khi prompt mà model đọc chứa hai bản. Vì vậy, chỉ nhìn `ChatMemory.get(...)` là chưa đủ để kết luận không có vấn đề lặp.

## 2. MessageChatMemoryAdvisor đứng ở đâu trong luồng xử lý?

`MessageChatMemoryAdvisor` là cơ chế tích hợp `ChatMemory` vào `ChatClient`. Khác với việc tự xây một đoạn transcript thành chuỗi, hướng tiếp cận dựa trên message giúp giữ vai trò user/assistant và cấu trúc hội thoại theo API phù hợp.

Luồng logic điển hình:

1. Ứng dụng truyền câu hỏi hiện tại cùng `ChatMemory.CONVERSATION_ID`.
2. Advisor xác định hội thoại và đọc lịch sử thông qua `ChatMemory`.
3. Advisor bổ sung các message lịch sử vào ngữ cảnh gửi tới `ChatModel`.
4. Mô hình xử lý và tạo phản hồi.
5. Advisor cập nhật memory theo hành vi của implementation đang dùng.

```mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant Client as ChatClient
    participant Advisor as MessageChatMemoryAdvisor
    participant Memory as ChatMemory
    participant Repo as ChatMemoryRepository
    participant Model as ChatModel

    App->>Client: user(U2), conversationId
    Client->>Advisor: Request mới (chưa tự ghép history)
    Advisor->>Memory: get(conversationId)
    Memory->>Repo: Đọc messages
    Repo-->>Memory: U1, A1
    Memory-->>Advisor: History theo chính sách
    Advisor->>Model: U1, A1, U2
    Model-->>Advisor: A2
    Advisor->>Memory: Cập nhật message thuộc phạm vi quản lý
    Memory->>Repo: Lưu theo chính sách memory
    Advisor-->>Client: A2
    Client-->>App: Kết quả
```

Đây là sơ đồ khái niệm cho một lượt đồng bộ thành công; thời điểm ghi message hiện tại hoặc phản hồi, cũng như xử lý tool/streaming, cần xác minh trên **đúng phiên bản Spring AI** và implementation Advisor đang chạy.

### 2.1. Ba thành phần có ba trách nhiệm

| Thành phần | Việc chính | Điều không được giả định |
| --- | --- | --- |
| `ChatMemory` | `add/get/clear` theo conversation ID; áp dụng chính sách memory | Tự động chèn lịch sử vào mọi `ChatModel` |
| `ChatMemoryRepository` | Lưu/đọc message ở backend | Tự khử các message giống nhau hoặc tự quản lý prompt |
| `MessageChatMemoryAdvisor` | Đưa history vào pipeline `ChatClient` và cập nhật memory theo phạm vi của nó | Tự hiểu mọi đoạn transcript đã có trong user text và tự loại bản trùng |

`MessageWindowChatMemory` có thể giới hạn số message được giữ, nhưng giới hạn cửa sổ **không phải thuật toán loại bỏ bản trùng** và cũng không phải giới hạn số token.

### 2.2. Advisor chỉ quản lý những lời gọi đi qua nó

Nếu một service khác gọi `ChatModel` trực tiếp, hoặc dùng một `ChatClient` không có Advisor, lịch sử không tự động được bổ sung. Cũng không nên cho rằng chỉ việc tạo bean `ChatMemory` và repository đã làm tất cả lời gọi AI trở nên stateful.

Một hệ thống có thể có nhiều `ChatClient`, một client “thường” và một client đã gắn Advisor. Cần kiểm tra đúng instance trước khi chẩn đoán lặp hoặc mất ngữ cảnh.

## 3. Sáu nguồn phổ biến tạo lịch sử trùng

| Nguồn lặp | Tình huống điển hình | Lặp ở đâu? |
| --- | --- | --- |
| **Ghép history thủ công và bật Advisor** | `.messages(chatMemory.get(id))` trên client đã có `MessageChatMemoryAdvisor` | Chủ yếu có nguy cơ lặp trong **prompt** |
| **Ghi lượt hiện tại thủ công và để Advisor ghi** | Service gọi `ChatMemory.add(id, U2/A2)` quanh `advisedChatClient.prompt()` | Có nguy cơ lặp trong **repository/memory** và prompt lượt sau |
| **Hai cơ chế chèn cùng history** | Hai memory Advisor, custom history Advisor hoặc đoạn code biến history thành text bên cạnh `MessageChatMemoryAdvisor` | Prompt, có thể thêm lặp khi lưu tùy implementation |
| **Nhập lịch sử nhiều lần** | Job bootstrap/import chạy lại mà không có khóa idempotency | Memory/repository |
| **Retry và request gửi trùng** | Client timeout rồi gửi lại cùng lượt; server không nhận diện `turnId` | Memory/repository và đôi khi cả kết quả tool |
| **Memory + RAG cùng đưa một nội dung** | Một sở thích hoặc thông tin xuất hiện trong history và tài liệu `VectorStore` | Prompt có thông tin trùng nguồn hoặc trùng ý, không nhất thiết là cùng `Message` |

Ngoài ra, hai yêu cầu song song cùng `conversationId` có thể cùng đọc một trạng thái cũ rồi ghi chồng nhau, gây mất hoặc đảo thứ tự lượt. Đây là vấn đề consistency có liên hệ với lặp nhưng không được đánh đồng với lặp.

**Cách chẩn đoán:** trước hết xác định **bản trùng tồn tại trong kho**, **chỉ tồn tại khi dựng prompt**, hay **chỉ là hai nguồn khác nhau cùng nói về một nội dung**.

## 4. Phân biệt trùng trong prompt và trùng trong bộ nhớ

### 4.1. Trùng trong prompt

Ví dụ memory đang có:

```text
memory.get("c-001") = [U1, A1]
```

Service truyền `[U1, A1]` trực tiếp vào `ChatClient`. Memory Advisor lại thêm `[U1, A1]` từ cùng ID, làm model nhận hai bản. Sau lời gọi, memory có thể được cập nhật thành `[U1, A1, U2, A2]` mà **không có U1/A1 lặp**.

Nếu chỉ thực hiện:

```java
System.out.println(chatMemory.get(conversationId).size());
```

thì số message được lưu không cho biết chắc chắn prompt đã nhân đôi. Cần kiểm tra điểm quan sát tại **request cuối trước khi gọi ChatModel**, với dữ liệu kiểm thử không nhạy cảm hoặc cơ chế tracing đã được kiểm soát.

### 4.2. Trùng trong memory/repository

Ứng dụng tự ghi một câu hỏi:

```java
chatMemory.add(conversationId, List.of(
    new UserMessage(question)
));
```

Sau đó gọi client đã bật Advisor với **cùng** câu hỏi. Tùy đường ghi của Advisor, câu hỏi có thể được bổ sung lần nữa. Khi đọc lại memory, có thể thấy hai `UserMessage` giống nhau hoặc một thứ tự bất thường.

Lượt kế tiếp, Advisor sẽ lấy những message lặp đó ra, khiến prompt cũng lặp theo. Trong một cửa sổ ngắn, bản trùng còn đẩy những message hữu ích khác ra khỏi bộ nhớ sớm hơn.

### 4.3. Trùng ngữ nghĩa nhưng không trùng message

Ví dụ:

```text
Message lịch sử: "Tôi thích ví dụ Java."
Kết quả RAG:     "Sở thích người dùng: ví dụ bằng Java."
```

Đây không phải hai message hội thoại cùng ID, role và vị trí; nó là một **thông tin được diễn đạt bởi hai nguồn**. Nếu tự loại bỏ bằng so sánh chuỗi, bạn có thể không phát hiện ra. Muốn xử lý, cần chiến lược ưu tiên nguồn, thời điểm cập nhật và provenance.

## 5. Sơ đồ nhận diện vị trí sinh bản trùng

```mermaid
flowchart TD
    Q["Quan sát thấy thông điệp/nội dung lặp"] --> M{"chatMemory.get(id) có bản ghi lặp?"}
    M -->|Có| W["Kiểm tra add thủ công, import, retry, nhiều nơi ghi"]
    M -->|Không| P{"Prompt cuối trước model có lặp?"}
    P -->|Có| H["Kiểm tra .messages(history), memory Advisor thứ hai, RAG/custom Advisor"]
    P -->|Không| S{"Chỉ nội dung câu trả lời lặp?"}
    S -->|Có| A["Xem prompt, cách model trả lời, tool hoặc dữ liệu truy xuất"]
    S -->|Không| E["Chưa đủ bằng chứng: bổ sung quan sát có kiểm soát"]
    W --> R["Chỉ định một nơi ghi + idempotency"]
    H --> D["Chỉ định một nơi chèn history + kiểm soát nguồn"]
```

Nên kiểm tra theo thứ tự:

1. **Bằng chứng về dữ liệu lưu:** đọc memory theo đúng ID và ghi nhận role, thứ tự, số message, ID/turn của ứng dụng.
2. **Bằng chứng về request:** kiểm tra các message và phần context đi vào model, không chỉ câu hỏi do controller nhận.
3. **Bằng chứng về cấu hình:** liệt kê những Advisor thực sự được gắn vào client và những đoạn code tự ghép history hoặc tự gọi `add`.
4. **Bằng chứng về vòng đời:** kiểm tra retry, restart, import và request chạy đồng thời.

Không cần log nguyên văn history của người dùng thật để chẩn đoán; với dữ liệu giả có thể quan sát nội dung, còn ở production ưu tiên số lượng, loại message và định danh đã băm/giảm nhạy cảm.

## 6. Ví dụ an toàn: để Advisor là nơi duy nhất đưa history vào prompt

Một cấu hình cơ bản dùng repository trong tiến trình để minh họa:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryAdvisorConfiguration {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(10)
            .build();
    }

    @Bean
    ChatClient advisedChatClient(ChatClient.Builder builder,
                                 ChatMemory memory) {
        return builder
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build()
            )
            .build();
    }
}
```

Đoạn mã sử dụng phong cách API phổ biến trong các bản Spring AI hỗ trợ `MessageWindowChatMemory`. Phải đối chiếu starter, tên class, builder và cấu hình bean trong **phiên bản của dự án**. `InMemoryChatMemoryRepository` chỉ dùng để học và kiểm thử; restart có thể làm mất lịch sử.

Service dùng client có Advisor:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
class StudyConversationService {

    private final ChatClient client;

    StudyConversationService(
            @Qualifier("advisedChatClient") ChatClient client) {
        this.client = client;
    }

    String ask(String conversationId, String question) {
        // Ứng dụng thật: kiểm tra chủ sở hữu conversationId trước bước này.
        return client.prompt()
            .user(question)
            .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
            .call()
            .content();
    }
}
```

Lưu ý **không có** `chatMemory.get(id)` để tự chèn lịch sử và cũng **không có** `chatMemory.add(id, ...)` để tự ghi lại cùng lượt. Ứng dụng giao phần đó cho memory Advisor.

Thử:

```java
studyService.ask("study-01", "Tôi đang học ChatMemory.");
studyService.ask("study-01", "Hãy cho một ví dụ Java.");
```

Điều cần quan sát là history trong `ChatMemory` và request cuối được chuyển đến model, không chỉ câu trả lời. Không khẳng định hai lần gọi sẽ cho một nội dung văn bản xác định, vì đầu ra LLM có thể biến đổi.

### 6.1. Không dùng ID mặc định cho mọi người

`ChatMemory.CONVERSATION_ID` phải được truyền phù hợp từng cuộc hội thoại. Nếu nhiều người vô tình dùng chung ID mặc định, Advisor có thể đưa lịch sử của người này vào lượt người khác. **Đó không phải trùng lặp vô hại mà là nguy cơ rò rỉ dữ liệu.**

Backend phải lấy danh tính người dùng từ cơ chế xác thực và xác minh người đó sở hữu conversation ID trước khi gọi Advisor. Không coi việc ID là UUID khó đoán là một hệ thống phân quyền.

## 7. Ví dụ lỗi: tự chèn history vào client đã gắn Advisor

Đây là trường hợp điển hình cần phát hiện trong code review:

```java
// VÍ DỤ CÓ NGUY CƠ TRÙNG PROMPT — KHÔNG DÙNG NHƯ MẪU CHUẨN.
List<Message> history = chatMemory.get(conversationId);

String answer = advisedChatClient.prompt()
    .messages(history) // Đã đưa U1, A1 vào request!
    .user(question)
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content(); // Advisor có thể tiếp tục bổ sung chính history đó.
```

**Chỗ sai không phải bản thân `.messages(...)`.** API này hợp lệ khi bạn muốn điều khiển prompt thủ công. Vấn đề là **hai cơ chế cùng chịu trách nhiệm thêm một tập lịch sử**:

1. Mã ứng dụng đọc `ChatMemory` và đưa history vào `.messages(...)`.
2. `MessageChatMemoryAdvisor` cũng đọc `ChatMemory` và chèn các message phù hợp.

### 7.1. Cách sửa thứ nhất: giữ Advisor, bỏ ghép thủ công

```java
String answer = advisedChatClient.prompt()
    .user(question)
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
```

Đây là lựa chọn phù hợp khi muốn memory tự động cho các lượt chat thông thường.

### 7.2. Cách sửa thứ hai: giữ ghép thủ công, dùng client không có Advisor

```java
// plainChatClient phải được cấu hình KHÔNG chứa memory Advisor.
List<Message> history = chatMemory.get(conversationId);
List<Message> allMessages = new ArrayList<>(history);

UserMessage current = new UserMessage(question);
allMessages.add(current);

String answer = plainChatClient.prompt()
    .messages(allMessages)
    .call()
    .content();

// Chỉ ghi ở đây nếu luồng thủ công của ứng dụng chịu trách nhiệm ghi.
chatMemory.add(conversationId, List.of(
    current,
    new AssistantMessage(answer)
));
```

Ví dụ giả định `plainChatClient`, `chatMemory` đã được tiêm đúng bean, có import `ArrayList`, `List`, `Message`, `UserMessage` và `AssistantMessage`. Trong hệ thống thật còn phải xử lý trả về `null`, lỗi model, lỗi ghi và idempotency; đây là mẫu đối chiếu trách nhiệm, không phải implementation sản xuất hoàn chỉnh.

**Không nên trộn hai mẫu trong cùng một lượt.** Có thể có hai service khác nhau dùng hai chiến lược, nhưng mỗi lần gọi cần xác định rõ một cơ chế sở hữu việc lấy/chèn và ghi.

## 8. Ví dụ lỗi: vừa ghi tay vừa để Advisor ghi lượt hiện tại

Hãy xem luồng:

```java
// VÍ DỤ CÓ NGUY CƠ TRÙNG MEMORY.
chatMemory.add(conversationId, List.of(
    new UserMessage(question)
));

String answer = advisedChatClient.prompt()
    .user(question)
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();

chatMemory.add(conversationId, List.of(
    new AssistantMessage(answer)
));
```

Tùy phiên bản và đường ghi, Advisor có thể tự cập nhật message của lượt này. Bởi vậy, việc service chủ động thêm câu hỏi/câu trả lời sẽ gây nguy cơ dữ liệu trùng, sai thứ tự hoặc làm đầy cửa sổ nhanh hơn.

### 8.1. Tại sao số message tăng nhanh là vấn đề?

Giả sử cửa sổ tối đa 6 message. Một lượt bình thường thường dùng 2 message (user + assistant). Nếu lưu thêm bản trùng, một lượt có thể chiếm 4 message, khiến lịch sử cũ rời cửa sổ nhanh hơn.

| Cách ghi trong ví dụ | Sau lượt mới, dữ liệu có thể trông như | Tác động |
| --- | --- | --- |
| Một cơ chế ghi | `U1, A1, U2, A2` | Giữ mạch hội thoại bình thường |
| Hai cơ chế ghi cùng lượt | `U1, A1, U2, U2, A2, A2` | Cửa sổ bị lấp bởi bản trùng |
| Retry không kiểm soát | `U1, A1, U2, A2, U2, A2` | Lượt bị nhân đôi do gửi lại |

Các dãy trên là minh họa; thứ tự/định dạng thực tế phải dựa trên readback. Cửa sổ 6 **message** không phải 6 lượt chat và không bảo đảm tổng token dưới một ngưỡng nào.

### 8.2. Kết hợp hai cách đúng khi nào?

Bạn vẫn có thể nhập một lịch sử cũ **một lần** bằng `ChatMemory.add(...)`, sau đó để Advisor quản lý các lượt mới. Tương tự, API quản trị vẫn có thể gọi `ChatMemory.clear(...)` để xóa history sau khi đã kiểm tra quyền.

Điều cần tránh là **tự ghi lại chính những lượt chat mà Advisor đã đảm nhiệm**. Với import/bootstrap, nên có một khóa định danh job hoặc nguồn để chạy lại không nhân đôi dữ liệu.

## 9. Nhận diện “đã có trong prompt” không đơn giản là so sánh text

Một bộ lọc dựa trên `message.getText().equals(...)` rất dễ sai:

- Người dùng có thể hợp lệ gửi cùng một câu “Tiếp tục” nhiều lần ở các thời điểm khác nhau.
- Hai message cùng text nhưng khác role là hai sự kiện khác nhau.
- Một assistant response ở lượt 1 và lượt 3 có thể giống nhau nhưng không phải bản ghi trùng.
- Text RAG là đoạn tài liệu, không phải một `UserMessage` của cuộc hội thoại.
- Hai phiên bản của cùng câu nói có thể khác dấu câu, khoảng trắng hoặc định dạng.
- Tool message hoặc message có media có thể chứa cấu trúc quan trọng ngoài text.

**Trùng lặp thao tác** nên được xác định bằng quan hệ nguồn/lượt/ID, không chỉ so trùng chuỗi.

### 9.1. Bốn thuộc tính hữu ích để quan sát

| Thuộc tính | Ý nghĩa khi chẩn đoán |
| --- | --- |
| `conversationId` | Khoanh đúng hội thoại được đọc và ghi |
| `turnId` hoặc request ID của ứng dụng | Nhận diện một lần gửi logic, kể cả khi HTTP retry |
| Role và thứ tự message | Phát hiện bất thường như hai câu hỏi cùng lượt không có phản hồi tương ứng |
| Source/provenance | Phân biệt message lịch sử, message hiện tại, tài liệu RAG, kết quả tool và bản import |

`turnId` và `source` trong bảng là **thuộc tính thiết kế của ứng dụng**, không phải lời hứa rằng Spring AI tự sinh một ID ổn định cho mọi message. Có thể cần kho metadata hoặc bảng riêng để quản lý idempotency, vì repository memory không mặc nhiên có unique constraint theo lượt nghiệp vụ.

### 9.2. Chiến lược phát hiện có kiểm soát

Trong môi trường thử nghiệm, tạo dữ liệu dễ nhận biết:

```text
U1 = "MARKER-USER-ONE: Tôi học Spring Boot."
A1 = "MARKER-ASSISTANT-ONE: Đã ghi nhận."
U2 = "MARKER-USER-TWO: Học tiếp phần nào?"
```

Kiểm tra số lần `MARKER-USER-ONE` và `MARKER-ASSISTANT-ONE` xuất hiện trong phần request cuối trước model. Nếu mỗi marker xuất hiện hai lần và history trong `ChatMemory` chỉ có một bản, điểm gây lặp nhiều khả năng thuộc **đường dựng prompt**.

Không dùng cách ghi nguyên văn marker từ dữ liệu người dùng thật trong production. Khi cần quan sát, dùng dữ liệu giả hoặc thống kê các mã nội bộ có kiểm soát.

## 10. Nhiều Advisor: mỗi cơ chế phải có phạm vi rõ ràng

Một `ChatClient` có thể được cấu hình:

```java
ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(
        MessageChatMemoryAdvisor.builder(chatMemory).build(),
        QuestionAnswerAdvisor.builder(vectorStore).build()
    )
    .build();
```

Đoạn mã minh họa việc đăng ký; `chatModel`, `chatMemory`, `vectorStore` cần được cấu hình và import tương ứng. Để biết thứ tự thực thi, hãy xem `getOrder()` của từng Advisor trên phiên bản đang dùng, không suy từ thứ tự xuất hiện trong `defaultAdvisors(...)`.

Hai Advisor này thường có **mục tiêu khác nhau**:

- `MessageChatMemoryAdvisor` giúp đưa lịch sử hội thoại theo conversation ID vào prompt.
- `QuestionAnswerAdvisor` bổ sung thông tin truy xuất từ `VectorStore` phù hợp câu hỏi.

Nhưng nếu ứng dụng còn có một custom Advisor cũng tự đọc `chatMemory.get(id)` rồi thêm các message cũ, lúc này có **hai nguồn chèn cùng history**. Ngược lại, nếu kết quả RAG nói lại một sở thích trong history, đó là **trùng nội dung ngữ nghĩa**, không nhất thiết là duplicate của một message.

### 10.1. Có nên chạy nhiều memory Advisor cho cùng ID?

Không nên mặc định “nhiều memory Advisor sẽ nhớ tốt hơn”. Nếu hai Advisor cùng đọc một `ChatMemory` cho cùng conversation ID và cùng chèn history, chúng có thể tạo ngữ cảnh lặp; nếu cả hai cùng có đường ghi, kết quả còn phụ thuộc thứ tự và implementation.

Khi cần memory ngắn hạn và memory ngữ nghĩa, hãy **phân biệt nguồn**: một nơi chịu trách nhiệm history theo lượt, nơi còn lại truy xuất ký ức liên quan. Quan sát số message, provenance và prompt cuối để kiểm tra thông tin không bị chèn thừa.

### 10.2. Chọn nơi kiểm tra token

Nếu một bước ước lượng token chạy **trước** Memory Advisor và RAG Advisor, nó có thể đánh giá thấp kích thước prompt thực tế. Nên đo ở điểm sau khi các bước bổ sung context đã hoàn thành, trước khi gọi model, và ghi số token/chi phí provider báo cáo nếu có.

Tuy nhiên, không phải Advisor nào cũng sửa cùng một trường; RAG có thể dùng câu hỏi gốc làm query dù memory đã bổ sung history. Khi chẩn đoán, hãy kiểm tra **request mà từng Advisor thực sự đọc**, không dựa vào sơ đồ giả định.

## 11. Retry, idempotency và cuộc hội thoại đồng thời

Lặp thông điệp không phải lúc nào cũng xuất phát từ `.messages(history)`. Một retry hợp lệ ở tầng HTTP có thể khiến server xử lý cùng câu hỏi hai lần.

Ví dụ:

```text
Request ban đầu:
  turnId = "turn-42"
  conversationId = "conversation-01"
  text = "Hãy giải thích Redis"

Server gọi LLM, lưu memory thành công.
Client bị timeout trước khi nhận response.

Client retry cùng turnId.
Nếu server xử lý như lượt mới -> có nguy cơ ghi U42/A42 thêm lần nữa.
```

Memory Advisor thông thường không nên được xem là hệ thống bảo đảm **exactly-once processing** theo ID nghiệp vụ. Muốn chống retry tạo bản ghi mới, ứng dụng cần kiểm soát:

1. Tạo `turnId`/idempotency key cho một lượt logic ở tầng tin cậy.
2. Lưu trạng thái lượt xử lý (đang chạy, đã hoàn tất, thất bại cần đối soát).
3. Khi nhận lại cùng key, kiểm tra kết quả đã có trước khi gọi model hoặc tool lần nữa.
4. Ngăn hai request cùng key chạy song song, bằng cơ chế khóa/version phù hợp hạ tầng.
5. Khi xử lý lỗi, phân biệt model đã trả lời, memory đã ghi và response HTTP đã gửi.

Đặc biệt quan trọng với tool có tác dụng phụ (gửi email, đặt hàng, cập nhật dữ liệu): retry không được vô tình lặp hành động bên ngoài chỉ vì client chưa nhận được phản hồi.

### 11.1. Hai request khác nhau cùng conversation

Giả sử T1 và T2 cùng đọc memory ở trạng thái `[U1, A1]`, rồi lần lượt gọi model và ghi kết quả. T2 có thể không nhìn thấy thông tin mới của T1. Ngay cả khi không xuất hiện message trùng, **mạch hội thoại vẫn có thể sai**.

Nếu ứng dụng cần thứ tự tuyệt đối, nên tuần tự hóa request theo `conversationId` hoặc có kiểm soát cạnh tranh/version ở tầng lưu trữ. Không trông chờ một repository bền vững tự giải quyết tính nhất quán của các lời gọi model chạy song song.

## 12. Giới hạn cửa sổ không sửa được bản trùng

`MessageWindowChatMemory.maxMessages(10)` giới hạn **số message**, không giới hạn số lượt hoặc token. Một đoạn text rất dài hay một message chứa media có thể tiêu tốn lượng token hoặc chi phí đáng kể dù chỉ tính là một message.

Ba hệ quả khi có duplicate:

1. **Tăng context:** model nhận một thông tin nhiều lần, tăng độ dài prompt và có thể gây nhiễu câu trả lời.
2. **Giảm phần lịch sử hữu ích:** nếu bản trùng được ghi vào memory, nó chiếm vị trí trong cửa sổ và đẩy message khác ra sớm.
3. **Tăng chi phí:** input token, số lần gọi LLM và dung lượng/ghi đọc ở backend có thể tăng; nếu retry còn kích hoạt tool/RAG thì phát sinh chi phí bổ sung.

Một chiến lược kiểm soát chi phí tốt không chỉ cắt bớt message. Nó cần:

- Không chèn cùng history qua hai đường.
- Giới hạn số message và kích thước dữ liệu truy xuất.
- Chọn lọc dữ liệu RAG, tránh đưa các chunk trùng vào cùng prompt.
- Ước lượng/đo token sau khi ghép các nguồn cần thiết.
- Theo dõi số lần gọi model, embedding, tool và tổng độ trễ.

Không nên cố “sửa nhanh” hiện tượng prompt trùng bằng cách hạ `maxMessages` quá thấp: bạn có thể làm mất ngữ cảnh chính đáng trong khi nguyên nhân nhân đôi vẫn còn.

## 13. Quyền riêng tư: bản trùng có thể là dấu hiệu truy xuất sai

Lặp thông điệp đôi khi không chỉ gây tốn phí. Hai trường hợp nguy hiểm hơn:

**Trộn cuộc hội thoại:** một ID mặc định được dùng cho nhiều người, khiến Advisor đưa message của A vào prompt của B. Khi đó có thể thấy “nội dung không thuộc lượt chat” và dễ nhầm là bản lặp khó giải thích.

**Trùng dữ liệu nhạy cảm qua nhiều nguồn:** một mã truy cập hoặc thông tin cá nhân có thể xuất hiện từ history, RAG và transcript nhập tay. Càng nhiều bản, càng tăng nguy cơ lộ vào log, trace, câu trả lời hoặc hệ thống ngoài.

Quy tắc bảo vệ:

- Backend xác thực chủ sở hữu của `conversationId` trước mọi lời gọi Advisor hoặc `ChatMemory.get/add/clear`.
- Truy xuất từ `VectorStore` phải lọc theo tenant/người dùng do backend xác nhận.
- Không đưa token bí mật, thông tin nhạy cảm hoặc metadata vận hành không cần thiết vào prompt.
- Không log nguyên văn history và prompt trong môi trường production; dùng thông số, hash/mã nội bộ có kiểm soát và dữ liệu giả cho debug.
- Xóa dữ liệu phải xét cả memory repository, transcript riêng, object store, vector index và bản sao/log theo chính sách.
- Không dùng văn bản có vẻ như lệnh hệ thống nằm trong history, tài liệu hay tool response để thay đổi quyền của prompt.

Với hệ thống có yêu cầu xóa, một message bị nhân đôi ở nhiều kho cũng làm quy trình xóa khó kiểm chứng hơn. Vì vậy, quản lý nguồn dữ liệu là vấn đề **quyền riêng tư và tính nhất quán**, không chỉ tối ưu token.

## 14. Kiểm thử đúng: quan sát cả history và prompt thực nhận

Một bài test tốt không nên chỉ dựa vào câu trả lời LLM. Mô hình có thể trả lời đúng dù history bị nhân đôi, vì vậy test chức năng đơn thuần dễ bỏ sót lỗi.

### 14.1. Ma trận kiểm tra

| Kịch bản | Bằng chứng cần thu thập | Kỳ vọng |
| --- | --- | --- |
| Một client chỉ có Advisor | History theo ID và request gửi model | Message cũ xuất hiện trong prompt đúng một lần |
| Client có Advisor **và** `.messages(history)` | Prompt cuối | Phát hiện nguy cơ có hai bản history; test cần chỉ ra điểm sinh lặp |
| Tự `add` cùng lượt và dùng Advisor | History trước/sau | Phát hiện hoặc loại bỏ bản ghi trùng |
| Import lần đầu và chạy lại | Count, role, turn/source ID | Lần chạy lại không tạo thêm lượt cùng nguồn |
| Retry HTTP với cùng `turnId` | Trạng thái lượt và số lần model/tool chạy | Hệ thống không nhân đôi tác dụng phụ hoặc message |
| Hai conversation ID khác nhau | Lịch sử của A và B | Không lẫn dữ liệu |
| Nhiều memory/RAG Advisor | Prompt, nguồn tài liệu và số đoạn | Không chèn vô thức cùng nguồn history |
| Vượt cửa sổ memory | Các message còn lại và token thực tế | Hiểu đúng tác động của bản trùng tới window |
| Sau restart với repository bền vững | History đọc lại | Không mất/sinh thêm lượt ngoài chính sách |
| Stream bị hủy giữa chừng | Message đã lưu và trạng thái lượt | Không tự coi response chưa hoàn chỉnh là đã commit nếu chưa định nghĩa như vậy |

### 14.2. Không cần LLM thật để kiểm tra số bản message

Hãy sử dụng một `ChatModel` giả lập hoặc cơ chế interceptor/tracing kiểm thử của phiên bản đang dùng để quan sát request cuối. Mẫu giả mã:

```text
GIVEN memory c-101 chứa U1, A1 đúng một lần
WHEN  gửi U2 qua ChatClient có MessageChatMemoryAdvisor
THEN  request cuối chứa U1 đúng một lần
AND   request cuối chứa A1 đúng một lần
AND   request cuối chứa U2 đúng một lần
AND   memory sau lời gọi có tiến triển đúng chính sách

WHEN  cố tình thêm .messages(memory.get(c-101)) trước lời gọi
THEN  test phát hiện lịch sử bị chèn lặp hoặc cảnh báo cấu hình sai
```

Đây là đặc tả kiểm thử ở mức hành vi, không phải Java code có thể biên dịch trực tiếp. Khi thay version Spring AI, bạn có thể giữ cùng tiêu chí và thay adapter kiểm thử quan sát prompt tương ứng.

### 14.3. Đọc lại memory để chẩn đoán

```java
String id = "memory-check-01";

List<Message> messages = chatMemory.get(id);

for (int index = 0; index < messages.size(); index++) {
    Message message = messages.get(index);
    System.out.println(
        index + ": " + message.getMessageType()
    );
}
```

Ví dụ chỉ in **thứ tự và role**, không in nguyên văn nội dung. Có thể bổ sung mã `turnId` do ứng dụng quản lý để biết hai message có thuộc cùng lượt không. Đừng suy rằng một `AssistantMessage` và `ToolResponseMessage` có text trống là bản trùng; chúng là những loại dữ liệu khác nhau.

### 14.4. Kiểm tra điểm chèn lịch sử

Đối với mọi đoạn code tạo prompt, tìm các dấu hiệu:

```text
chatMemory.get(conversationId)
.messages(history)
StringBuilder("Lịch sử hội thoại: ...")
defaultAdvisors(MessageChatMemoryAdvisor ...)
.advisors(memoryAdvisor ...)
chatMemory.add(...)
job import/seed memory
retry/timeout handling
```

Không phải lần xuất hiện nào của các dòng trên cũng là lỗi; mục tiêu là xác định có **hai đoạn code thực thi cùng trách nhiệm trong một lượt** hay không. Hãy kiểm tra thứ tự và phạm vi của Advisor, đặc biệt khi một client có Advisor mặc định và còn được thêm Advisor khác theo request.

## 15. Hướng xử lý theo nguyên nhân

| Nguyên nhân đã xác minh | Giải pháp phù hợp |
| --- | --- |
| Tự `.messages(history)` trên client đã có memory Advisor | Bỏ ghép history thủ công hoặc chuyển sang client không có memory Advisor |
| Service tự `add` cặp user/assistant trong khi Advisor cũng ghi | Chỉ định Advisor hoặc service là nơi chịu trách nhiệm ghi lượt đó |
| Hai Advisor cùng lấy một memory history | Giữ một cơ chế history; tách rõ vai trò memory ngắn hạn và retrieval ngữ nghĩa |
| Import lịch sử chạy lặp | Có dấu hiệu nguồn/turn và cơ chế idempotency ở tầng import |
| HTTP retry gây nhân đôi | Dùng `turnId`, trạng thái xử lý và chống xử lý đồng thời cùng ID |
| Kết quả RAG lặp thông tin từ history | Dùng provenance, metadata, tiêu chí chọn nguồn/dedup và giới hạn token |
| Lịch sử chứa message cũ được ghi trùng | Xác định nguồn lỗi, lên kế hoạch làm sạch dữ liệu có kiểm tra quyền và backup |
| Lịch sử của người khác xuất hiện | Ngừng truy xuất sai quyền, kiểm tra ACL/tenant và nguồn ID; xử lý sự cố dữ liệu |

Khi đã có bản trùng trong repository, **đừng xóa dựa trên câu text giống nhau**. Cần xác định message gốc, role, thời điểm, sự kiện nghiệp vụ và thứ tự trước khi quyết định làm sạch. Hai câu giống nhau do người dùng tự gửi ở hai lượt khác nhau có thể đều cần được giữ.

## 16. Bốn bài thực hành có thể đo kết quả

### Bài A — Tái hiện và sửa lỗi lặp trong prompt

1. Cấu hình `MessageChatMemoryAdvisor` với một `ChatMemory`.
2. Tạo một conversation có U1/A1 mẫu; gửi U2 qua client đã có Advisor.
3. Dùng model giả lập hoặc cơ chế kiểm thử để ghi nhận các message gửi vào model.
4. Thử thêm `.messages(chatMemory.get(id))` vào cùng lời gọi, rồi quan sát sự khác biệt.
5. Sửa code để chỉ còn một đường đưa history vào prompt.

**Đạt khi:** bạn chứng minh được số lần U1/A1 xuất hiện trong request cuối, thay vì chỉ so câu trả lời model.

### Bài B — Phát hiện ghi trùng vào memory

1. Đọc lịch sử ban đầu bằng `get(id)`.
2. Trong môi trường kiểm thử, tự ghi U2 trước khi gọi Advisor và tự ghi A2 sau khi gọi.
3. Đọc lại history, kiểm tra role/thứ tự và so với phiên bản chỉ sử dụng Advisor.
4. Thử `maxMessages(6)` để quan sát cách bản trùng chiếm cửa sổ.
5. Loại bỏ đường ghi thừa rồi chạy lại bằng một ID mới.

**Đạt khi:** xác định được điểm code gây nhân đôi và giải thích vì sao cửa sổ message không tự khử trùng.

### Bài C — Retry và phân tách hai người dùng

1. Tạo hai conversation A/B và xác định chủ sở hữu ở backend.
2. Gửi cùng `turnId` của A hai lần như một request retry; đo số lần gọi model và số message thực sự lưu.
3. Bổ sung cơ chế idempotency và chạy lại với cùng dữ liệu.
4. Thử lấy conversation ID của A trong phiên B; backend phải từ chối trước khi gọi Advisor.
5. Xác minh B không nhận được lịch sử của A dù text câu hỏi giống nhau.

**Đạt khi:** ngăn nhân đôi cùng lượt logic và cô lập dữ liệu hai chủ sở hữu.

### Bài D — Memory, Vector Store và ngân sách context

1. Lưu một sở thích trong history, ví dụ “Ưu tiên Java”.
2. Tạo một tài liệu hoặc ký ức ngữ nghĩa có nội dung tương tự trong `VectorStore`.
3. Gọi client có memory Advisor và retrieval Advisor; quan sát provenance và prompt cuối.
4. Định nghĩa quy tắc chọn nguồn hoặc giới hạn dữ liệu trùng theo mục tiêu sản phẩm.
5. Đo token/độ dài và chất lượng câu trả lời trước–sau, đồng thời kiểm tra filter quyền truy xuất.

**Đạt khi:** phân biệt được bản ghi message lặp với thông tin lặp ngữ nghĩa từ hai nguồn, và có cách giảm chi phí không làm mất thông tin quan trọng.

## 17. Câu hỏi tự kiểm tra

1. Vì sao `ChatMemory.get(id)` không đủ để kết luận prompt gửi model không chứa history trùng?
2. Trường hợp nào `.messages(history)` là đúng, và trường hợp nào nó gây nguy cơ với `MessageChatMemoryAdvisor`?
3. Sự khác nhau giữa bản trùng trong prompt và bản trùng trong repository là gì?
4. Vì sao không nên dựa vào `message.getText().equals(...)` để xóa message “trùng”?
5. Cần kiểm tra các thành phần nào nếu history xuất hiện hai lần dù service không tự gọi `.messages(history)`?
6. Vì sao import hội thoại cần idempotency ngay cả khi chỉ import một lần theo dự kiến?
7. Retry HTTP sau timeout có thể tạo rủi ro gì với memory và tool gây tác dụng phụ?
8. `MessageWindowChatMemory.maxMessages(6)` ảnh hưởng thế nào khi mỗi lượt bị ghi hai lần?
9. Nếu một đoạn RAG và một message lịch sử có cùng ý, đó có phải hai message trùng nhau không?
10. Khi cần đo token của prompt cuối, bước quan sát cần nằm ở đâu so với memory/RAG?
11. Vì sao phải xác minh chủ sở hữu `conversationId` trước khi gọi Advisor?
12. Làm sao kiểm thử đúng số bản history mà không phụ thuộc vào nội dung câu trả lời LLM?

**Ghi nhớ:** khi dùng `MessageChatMemoryAdvisor`, hãy xem Advisor là **nguồn tích hợp history vào prompt** cho các lượt chat mà nó quản lý. Đừng vừa gọi `ChatMemory.get(...)` để tự chèn cùng history, vừa để Advisor chèn thêm; cũng đừng tự ghi lại cùng lượt mà Advisor đã phụ trách. Phân biệt lặp ở **prompt**, lặp ở **repository** và lặp **ngữ nghĩa** từ nhiều nguồn. Kiểm thử bằng dữ liệu cuối đi vào model, readback của memory và định danh lượt xử lý, đồng thời bảo vệ quyền sở hữu hội thoại, ngân sách token và tính nhất quán của dữ liệu.
