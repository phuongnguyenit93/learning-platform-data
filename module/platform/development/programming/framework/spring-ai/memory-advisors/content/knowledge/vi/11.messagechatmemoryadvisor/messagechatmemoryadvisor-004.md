# Thời điểm lưu câu hỏi và câu trả lời trong vòng đời Advisor

## 1. Bài toán: tại sao thời điểm ghi memory lại quan trọng?

Một trợ lý học lập trình dùng Spring AI nhận yêu cầu: “Mình đang học Java 21. Hãy giải thích records”. Ứng dụng gắn `MessageChatMemoryAdvisor` vào `ChatClient` để lần gọi tiếp theo có thể sử dụng thông tin đã trao đổi. Một câu hỏi quan trọng xuất hiện: **câu hỏi vừa gửi được ghi vào bộ nhớ lúc nào và phản hồi của assistant được ghi lúc nào?**

Nếu chỉ quan sát kết quả sau một lời gọi thành công, bạn dễ nghĩ rằng hai thông điệp được lưu **cùng lúc** sau khi model trả lời. Nhưng trong triển khai `MessageChatMemoryAdvisor` của Spring AI 2.1, chúng được ghi **ở hai giai đoạn khác nhau**:

- **Trước khi gọi model**, bước `before(...)` nạp ngữ cảnh cũ, xây dựng prompt rồi **ghi thông điệp người dùng mới** vào `ChatMemory`.
- **Sau khi chuỗi xử lý trả về response**, bước `after(...)` **ghi thông điệp trả lời của assistant** vào `ChatMemory`.

Điều này ảnh hưởng trực tiếp đến trạng thái memory khi model báo lỗi, request bị hủy, hệ thống retry hoặc hai request cùng dùng một mã hội thoại. Bài học trong chương **MessageChatMemoryAdvisor** của module **SPRING_AI_MEMORY_ADVISORS** sẽ quan sát toàn bộ vòng đời này, từ `ChatClient` đến `ChatMemoryRepository`, kèm giới hạn cửa sổ ngữ cảnh, khác biệt với Vector Store và các biện pháp bảo vệ dữ liệu, chi phí, tính nhất quán.

**Sau bài học, bạn có thể:**

1. Mô tả chính xác thứ tự **đọc memory → dựng prompt → lưu câu hỏi → gọi model → lưu câu trả lời**.
2. Giải thích hành vi của `before` và `after` khi lời gọi `call()` thành công, thất bại hoặc được streaming.
3. Kiểm chứng trình tự bằng một `ChatMemory` có ghi nhận sự kiện đọc/ghi, thay vì suy đoán chỉ từ nội dung model trả lời.
4. Phân biệt message **đã được ghi**, message **đã được gửi đến model** và message **còn nằm trong cửa sổ memory**.
5. Phân tích ảnh hưởng của `conversationId`, `MessageWindowChatMemory`, `ChatMemoryRepository`, tool calling, retry và request đồng thời.
6. Biết khi nào phải dùng kho lịch sử nghiệp vụ hoặc chuyển sang `SessionAdvisors` ở Spring AI mới.

> **Lưu ý phiên bản:** Ví dụ thực hành dùng API `ChatMemory` và `MessageChatMemoryAdvisor` của các phiên bản Spring AI 2.0–2.1. Từ **2.1.0**, API Chat Memory cũ được đánh dấu *deprecated*, dự kiến loại bỏ trong **3.0.0** để chuyển sang Session Memory. Khi kiểm tra hành vi cụ thể, phải đối chiếu phiên bản dependency của ứng dụng với mã nguồn của đúng phiên bản ấy.

## 2. Các thành phần trong một lần gọi

`MessageChatMemoryAdvisor` là một Advisor dùng các `Message` có vai trò riêng để đưa hội thoại cũ vào prompt. Nó khác `VectorStoreChatMemoryAdvisor`: Advisor thứ hai truy hồi nội dung liên quan từ Vector Store và thêm nội dung như văn bản ngữ cảnh. Với `MessageChatMemoryAdvisor`, message trong memory vẫn mang loại như `UserMessage` và `AssistantMessage`.

| Thành phần | Trách nhiệm trong bài |
| --- | --- |
| `ChatClient` | Xây dựng request và điều phối chuỗi Advisor trước/sau model. |
| `MessageChatMemoryAdvisor` | Nạp message cũ, chuẩn bị prompt, ghi message mới ở `before` và ghi response ở `after`. |
| `ChatMemory` | Cung cấp `get`, `add`, `clear` theo `conversationId`; quyết định message nào được giữ. |
| `MessageWindowChatMemory` | Implementation cửa sổ giữ số lượng message gần đây, có chính sách riêng cho `SystemMessage`. |
| `ChatMemoryRepository` | Lưu và đọc trạng thái message mà memory yêu cầu; có thể trong RAM, JDBC hoặc NoSQL. |
| `ChatModel` | Thực hiện yêu cầu suy luận để tạo phản hồi. |

Một bean `ChatClient` có thể tái sử dụng cho nhiều người dùng. **Chính `conversationId` của từng request** quyết định Advisor nạp/ghi vào vùng nhớ nào. ID không tự động chứng minh quyền sở hữu; ứng dụng phải kiểm tra người dùng trước khi sử dụng.

## 3. Sơ đồ thời gian của một lượt thành công

Trường hợp đơn giản: một request gồm một `UserMessage`, model trả một `AssistantMessage`, không gọi tool và không bị lỗi.

```mermaid
sequenceDiagram
    autonumber
    participant App as Ứng dụng
    participant Client as ChatClient
    participant Advisor as MessageChatMemoryAdvisor
    participant Memory as ChatMemory
    participant Model as ChatModel
    App->>Client: prompt().user(U1).advisors(id).call()
    Client->>Advisor: before(request)
    Advisor->>Memory: get(id)
    Memory-->>Advisor: Memory trước lượt này (M0)
    Note over Advisor: Tạo prompt từ M0 và U1
    Advisor->>Memory: add(id, U1)
    Note over Memory: U1 đã được lưu trước khi model chạy
    Advisor->>Model: Prompt = M0 + U1
    Model-->>Advisor: ChatResponse chứa A1
    Advisor->>Memory: add(id, A1)
    Advisor-->>Client: after(response)
    Client-->>App: Nội dung phản hồi A1
```

Thứ tự trên dựa trên cách triển khai `before(...)` và `after(...)` trong mã nguồn Spring AI; không phải lời bảo đảm tuyệt đối rằng mọi Advisor tùy chỉnh đều có cùng quy tắc lưu. Nếu có Advisor cache, retry hoặc tool calling, “response được trả về” có thể đi qua nhiều bước trung gian trước khi tới `after`.

### 3.1. Bảng trạng thái ngay trong một lượt

Giả sử `M0 = [U0, A0]` và bộ nhớ còn đủ chỗ:

| Mốc thời gian | Thao tác | Nội dung memory | Model đã được gọi? |
| --- | --- | --- | --- |
| T0 | Trước khi `ChatClient` nhận request mới | `[U0, A0]` | Chưa |
| T1 | `before` gọi `get(id)` | `[U0, A0]` | Chưa |
| T2 | `before` dựng prompt rồi `add(id, U1)` | `[U0, A0, U1]` | Chưa |
| T3 | Chuỗi Advisor gọi model | `[U0, A0, U1]` | Đang chạy |
| T4 | Model trả `A1`, `after` gọi `add(id, A1)` | `[U0, A0, U1, A1]` | Đã có response |
| T5 | `call().content()` kết thúc thành công | `[U0, A0, U1, A1]` | Đã hoàn tất |

Nếu `MessageWindowChatMemory.maxMessages` quá nhỏ, một số message cũ có thể bị loại **ngay tại T2** hoặc **tại T4**. Vì vậy `get(id)` giữa một lượt có thể khác `get(id)` sau lượt, ngay cả khi cả hai truy vấn dùng cùng conversation ID.

## 4. `before(...)`: nạp ngữ cảnh, dựng prompt, rồi lưu câu hỏi

Trong mã nguồn `MessageChatMemoryAdvisor` của Spring AI 2.1, phần xử lý `before` về mặt logic thực hiện những bước sau:

1. Lấy `conversationId` từ **Advisor context** của request.
2. Gọi `chatMemory.get(conversationId)` để nạp message đã được giữ từ các lượt trước.
3. Đọc các message nằm trong prompt hiện tại.
4. Ghép message cũ vào prompt nếu chúng chưa có sẵn, tránh nạp trùng toàn bộ danh sách memory; đặt `SystemMessage` ở đầu khi có.
5. Tạo request mới với prompt đã được bổ sung.
6. Lấy **message cuối kiểu user hoặc tool response** từ request đã xử lý và gọi `chatMemory.add(conversationId, message)`.
7. Trả request cho Advisor kế tiếp và cuối cùng là model.

Đoạn **mã giả rút gọn** giúp tập trung vào thời điểm đọc/ghi:

```java
ChatClientRequest before(ChatClientRequest request) {
    String id = conversationIdFromAdvisorContext(request);

    List<Message> oldMessages = chatMemory.get(id);
    ChatClientRequest enriched = combineWithoutDuplicateHistory(
            request, oldMessages);

    Message currentMessage = enriched.prompt()
            .getLastUserOrToolResponseMessage();
    chatMemory.add(id, currentMessage); // TRƯỚC lời gọi model

    return enriched;
}
```

Đây là **pseudocode minh họa thuật toán**, không phải đầy đủ chữ ký/constructor của Spring AI; xem mã nguồn chính thức trong phần tài liệu tham khảo.

### 4.1. Tại sao phải đọc memory **trước** khi ghi câu hỏi mới?

Prompt đang được dựng **đã có câu hỏi mới** từ `ChatClient.prompt().user(...)`. Nếu Advisor thêm câu hỏi mới vào memory rồi đọc toàn bộ memory để ghép vào prompt, nó có nguy cơ đưa cùng câu hỏi vào prompt **hai lần**. Trình tự `get → dựng prompt → add` tránh lỗi logic này trong luồng thông thường.

Ví dụ:

```text
Memory trước lượt 2: [USER: "Mình học Java 21.", ASSISTANT: "Đã rõ."]
Request mới:          USER: "Mình học Java phiên bản nào?"
Prompt đến model:    USER đầu + ASSISTANT đầu + USER mới
Memory sau before:   USER đầu + ASSISTANT đầu + USER mới
```

Câu hỏi mới vẫn xuất hiện trong prompt đến model, nhưng **không phải vì vừa được đọc từ repository**. Nó đã thuộc request ban đầu; thao tác `add` nhằm lưu nó cho những lượt tiếp theo.

### 4.2. Câu hỏi được lưu trước khi có phản hồi: ý nghĩa thực tế

Đây là điểm dễ bỏ sót nhất. Khi `before` hoàn thành, ứng dụng đã có thể đọc lại câu hỏi từ `chatMemory.get(id)` **ngay cả khi model chưa trả lời**.

Nếu model timeout hoặc throw exception sau T2, bước `after` thông thường sẽ không được thực thi thành công và **không có phản hồi tương ứng được ghi**. Memory có thể kết thúc ở trạng thái:

```text
[USER lượt trước, ASSISTANT lượt trước, USER lượt hiện tại]
```

Đó là trạng thái hợp lý theo thứ tự thực thi, nhưng không phải một “lượt trao đổi hoàn chỉnh”. Ứng dụng cần xác định cách xử lý những câu hỏi chưa có câu trả lời, tùy chức năng: giữ để tiếp tục xử lý, hiển thị lỗi, ghi trạng thái thất bại vào history hoặc bắt đầu lượt mới có kiểm soát.

### 4.3. Không phải mọi message trong prompt đều được tự động lưu

`before` chọn `getLastUserOrToolResponseMessage()`, không gọi `add` với **toàn bộ prompt**. Một `SystemMessage` do `ChatClient.defaultSystem(...)` tạo ra hoặc những tài liệu RAG bổ sung **không mặc nhiên trở thành bản ghi trong `ChatMemory` chỉ vì nằm trong prompt**.

Tương tự, nếu ứng dụng đưa nhiều message vào một request bằng API `messages(...)`, đừng tự suy ra Advisor sẽ lưu toàn bộ danh sách đó. Muốn ghi chính xác mọi sự kiện đầu vào, dùng một cơ chế lưu lịch sử rõ ràng hoặc Session Memory theo yêu cầu.

## 5. `after(...)`: khi nào câu trả lời được lưu?

Trong luồng đồng bộ thành công, bước `after` nhận `ChatClientResponse` sau khi chuỗi Advisor phía trong đã tạo response. Mã nguồn đọc `chatResponse().getResults()`, lấy `getOutput()` từ từng generation, rồi thêm các output message vào `ChatMemory` của conversation tương ứng.

Thuật toán rút gọn:

```java
ChatClientResponse after(ChatClientResponse response) {
    List<Message> assistantMessages = response.chatResponse() == null
            ? List.of()
            : response.chatResponse().getResults().stream()
                    .map(generation -> (Message) generation.getOutput())
                    .toList();

    chatMemory.add(
            conversationIdFromAdvisorContext(response),
            assistantMessages); // SAU khi response được tạo

    return response;
}
```

Đây là **mã giản lược để diễn giải vòng đời**. Điều quan trọng là phần ghi assistant diễn ra sau khi đã có `ChatClientResponse`, không nằm trong `before`. Khi model trả nhiều generation, `after` có thể ghi nhiều output message theo cách model/Advisor đã cấu hình; không nên khẳng định mọi lần gọi luôn sinh chính xác một `AssistantMessage`.

### 5.1. “Sau khi model trả về” khác “sau khi ứng dụng đã nhận nội dung”

Khi `after` đang chạy, nội dung phản hồi đã được tạo trong pipeline nhưng lời gọi `chatClient.prompt()...call().content()` ở phía ứng dụng **chưa nhất thiết hoàn tất**. Nếu thao tác `chatMemory.add(id, assistantMessages)` thất bại do database gián đoạn, người gọi có thể nhận lỗi dù model đã sinh câu trả lời.

Từ đó xuất hiện một trường hợp cần thiết kế khi production: model đã phát sinh chi phí, nhưng người dùng chưa nhận được phản hồi thành công và hệ thống chưa lưu đầy đủ. Việc retry **toàn bộ** request có thể tạo thêm một câu hỏi trùng hoặc câu trả lời khác.

### 5.2. Trường hợp `ChatClientResponse.chatResponse() == null`

`after` có nhánh cho response không có `ChatResponse`: nó chuyển danh sách output thành **rỗng**, thay vì tự bịa một câu trả lời. Hành vi thực tế của `chatMemory.add(id, List.of())` tùy implementation memory; dù thế nào cũng **không có một `AssistantMessage` hợp lệ để ghi** từ response rỗng.

Ứng dụng không được coi “`after` đã chạy” là bằng chứng đã có câu trả lời có nội dung. Cần kiểm tra response, thông điệp được giữ và trạng thái nghiệp vụ thực tế.

## 6. Thực hành: quan sát thời điểm ghi bằng TrackingChatMemory

Ví dụ sau **ghi log loại message và số lượng**, không ghi nguyên văn nội dung vào log. Ta bọc một `ChatMemory` thật bằng lớp `TrackingChatMemory` để xem thứ tự `get` và `add` trong quá trình Advisor chạy. Không cần can thiệp mã nguồn của Spring AI.

### 6.1. Lớp theo dõi sự kiện

```java
import java.util.List;
import java.util.stream.Collectors;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;

public final class TrackingChatMemory implements ChatMemory {

    private final ChatMemory delegate;

    public TrackingChatMemory(ChatMemory delegate) {
        this.delegate = delegate;
    }

    @Override
    public void add(String conversationId, List<Message> messages) {
        String types = messages.stream()
                .map(m -> m.getMessageType().name())
                .collect(Collectors.joining(", "));

        System.out.printf(
                "[MEMORY] add id=%s, count=%d, types=[%s]%n",
                conversationId, messages.size(), types);

        delegate.add(conversationId, messages);
    }

    @Override
    public List<Message> get(String conversationId) {
        List<Message> result = delegate.get(conversationId);
        System.out.printf(
                "[MEMORY] get id=%s, count=%d%n",
                conversationId, result.size());
        return result;
    }

    @Override
    public void clear(String conversationId) {
        System.out.printf("[MEMORY] clear id=%s%n", conversationId);
        delegate.clear(conversationId);
    }
}
```

`ChatMemory` có overload mặc định `add(String, Message)`; nó chuyển thành `add(String, List<Message>)`. Nhờ vậy cả lần ghi câu hỏi trong `before` lẫn lần ghi assistant trong `after` đều đi qua lớp wrapper này.

### 6.2. Gắn vào ChatClient bằng defaultAdvisors

Trong Spring Boot đã có `ChatModel` phù hợp:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AdvisorLifecycleConfig {

    @Bean
    ChatMemory chatMemory() {
        ChatMemory delegate = MessageWindowChatMemory.builder()
                .maxMessages(10)
                .build();
        return new TrackingChatMemory(delegate);
    }

    @Bean
    ChatClient chatClient(ChatModel chatModel, ChatMemory chatMemory) {
        return ChatClient.builder(chatModel)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build()
                )
                .build();
    }
}
```

Ví dụ dùng repository RAM mặc định để dễ thử nghiệm. Có thể truyền một `ChatMemoryRepository` JDBC/NoSQL cho `MessageWindowChatMemory` nếu muốn xem trạng thái lưu bền vững sau restart; pipeline trước/sau của Advisor về nguyên tắc vẫn tương tự.

### 6.3. Gọi hai lượt và đọc kết quả

```java
import java.util.UUID;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class LifecycleRun {

    @Bean
    CommandLineRunner showLifecycle(ChatClient chatClient, ChatMemory memory) {
        return args -> {
            String id = UUID.randomUUID().toString();
            System.out.println("conversationId=" + id);

            String first = chatClient.prompt()
                    .user("Mình đang học Java 21.")
                    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
                    .call().content();
            System.out.println("Lượt 1 hoàn tất: " + first);

            String second = chatClient.prompt()
                    .user("Mình đang học Java phiên bản nào?")
                    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
                    .call().content();
            System.out.println("Lượt 2 hoàn tất: " + second);

            System.out.println(
                    "Tổng message hiện còn: " + memory.get(id).size());
        };
    }
}
```

Với model trả về một assistant message mỗi lần và không có tool, một chuỗi log **minh họa** có thể là:

```text
conversationId=<uuid>
[MEMORY] get id=<uuid>, count=0
[MEMORY] add id=<uuid>, count=1, types=[USER]
[MEMORY] add id=<uuid>, count=1, types=[ASSISTANT]
Lượt 1 hoàn tất: ...
[MEMORY] get id=<uuid>, count=2
[MEMORY] add id=<uuid>, count=1, types=[USER]
[MEMORY] add id=<uuid>, count=1, types=[ASSISTANT]
Lượt 2 hoàn tất: ...
[MEMORY] get id=<uuid>, count=4
Tổng message hiện còn: 4
```

Quan sát:

- Trong **mỗi lượt**, `get` xảy ra **trước** lần `add` cho `USER`.
- `add(USER)` xảy ra **trước** khi lời gọi hoàn thành; `add(ASSISTANT)` xuất hiện **sau khi có response**.
- Lượt hai đọc được dữ liệu của lượt một vì cả hai dùng cùng ID.
- `get` cuối cùng do **mã kiểm tra sau hai lượt** chủ động gọi, không phải lần `get` của Advisor.

Kết quả chính xác phụ thuộc vào phiên bản Spring AI, model, Advisor chain và các giới hạn memory. Log trong chương trình chỉ dành cho học tập; production phải giới hạn metadata được ghi và kiểm soát quyền xem log.

## 7. Trạng thái memory khi có lỗi hoặc retry

### 7.1. Model lỗi sau khi câu hỏi đã được lưu

Giả sử request thứ nhất nhận được:

```text
before: get(id) -> []
before: add(id, U1)
model : timeout / exception
after : không chạy thành công
memory: [U1]
```

Điều này quan trọng vì **message tồn tại trong memory không đồng nghĩa lượt gọi đã thành công**. Nếu người dùng bấm “thử lại” và ứng dụng gọi lại cùng câu hỏi, `before` có thể đọc lại `U1` rồi thêm `U1` lần nữa. Nếu không có cơ chế kiểm soát ở tầng nghiệp vụ, memory có nguy cơ chứa bản trùng, cửa sổ bị đẩy sớm hoặc model thấy hai câu giống nhau.

Một chiến lược xử lý thực tế:

1. Cấp `requestId` hoặc idempotency key cho lần gửi tin nhắn ở tầng HTTP/service.
2. Lưu trạng thái như `RECEIVED`, `PROCESSING`, `COMPLETED`, `FAILED` trong kho **history nghiệp vụ**, không cố gắng gắn toàn bộ quy tắc nghiệp vụ vào `ChatMemory`.
3. Nếu người dùng retry cùng `requestId`, xử lý lại theo một chính sách rõ ràng, ví dụ trả kết quả đã hoàn tất hoặc tiếp tục công việc dang dở.
4. Khi cần làm sạch memory của lượt thất bại, thao tác trên một nguồn dữ liệu có thể xác minh và bảo toàn các lượt khác; **không tùy tiện `clear(id)`** vì lệnh đó xóa toàn bộ memory của conversation.

Không có bảo đảm **exactly once** cho toàn bộ chuỗi `before → model → after` chỉ vì `ChatMemoryRepository` lưu trong database. Việc ghi memory và gọi provider thường là những thao tác khác hệ thống, không chia sẻ một transaction bao trùm.

### 7.2. Lỗi tại thời điểm ghi câu hỏi

Nếu `chatMemory.get(id)` hoặc `chatMemory.add(id, U1)` trong `before` lỗi, lời gọi downstream có thể **không tới model**. Trường hợp này khác hẳn lỗi provider sau khi đã ghi U1. Khi điều tra, hãy ghi rõ lỗi xảy ra ở **READ**, **WRITE USER**, **MODEL** hay **WRITE ASSISTANT**.

### 7.3. Lỗi khi ghi phản hồi trong `after`

Nếu model sinh thành công `A1` nhưng repository ngừng hoạt động trước khi `add(id, A1)` hoàn tất, ứng dụng có thể không nhận được câu trả lời thành công dù provider đã xử lý và có chi phí. Khi retry request, không mặc định có thể tái lập cùng `A1`. Hệ thống cần cân nhắc lưu riêng response theo `requestId` và chính sách bù trừ/sửa trạng thái.

### 7.4. Bảng phân loại nhanh

| Điểm lỗi | `UserMessage` có thể đã lưu? | `AssistantMessage` có thể đã lưu? | Hướng xử lý |
| --- | --- | --- | --- |
| Thiếu `conversationId` | Chưa, vì Advisor không lấy được ID hợp lệ. | Chưa | Kiểm tra tham số request. |
| `get(id)` lỗi | Thường chưa | Chưa | Kiểm tra repository và kết nối. |
| `add(id, user)` lỗi | Không chắc ghi thành công hay không | Chưa | Kiểm tra trạng thái thực tế, tránh retry mù. |
| Model timeout sau `before` | **Có thể đã lưu** | Thường chưa | Ghi trạng thái thất bại và đối chiếu memory. |
| `add(id, assistant)` lỗi | Đã có khả năng lưu | Không chắc | Kiểm tra response/history và repository. |
| Toàn bộ pipeline thành công | Có | Có, nếu response chứa output hợp lệ | Kiểm tra cửa sổ và số message thực tế. |

**Lưu ý:** bảng thể hiện trạng thái **có thể xảy ra**. Memory implementation có thể loại message cũ, repository có thể lỗi sau khi ghi một phần, và các Advisor khác có thể điều chỉnh luồng.

## 8. Streaming: `before` và `after` khác gì?

Với `.stream()`, `MessageChatMemoryAdvisor` dùng `adviseStream(...)`. Theo mã nguồn Spring AI 2.1, luồng này:

1. Đưa request qua bước `before` trên scheduler của Advisor.
2. Chuyển request đã xử lý cho `streamAdvisorChain.nextStream(...)`.
3. **Gom các phần response streaming** bằng `ChatClientMessageAggregator`.
4. Khi đã có kết quả tổng hợp phù hợp, callback gọi `after` để ghi assistant messages.

Sơ đồ:

```mermaid
flowchart TD
    START["Subscriber bắt đầu tiêu thụ stream"] --> BEFORE["before: get + add(USER)"]
    BEFORE --> STREAM["Model trả nhiều chunk"]
    STREAM --> AGG["Aggregator tổng hợp ChatClientResponse"]
    AGG --> AFTER["after: add(ASSISTANT output)"]
    AFTER --> DONE["Luồng hoàn tất"]
    STREAM -. "error/cancel" .-> PARTIAL["Có thể còn USER mà thiếu ASSISTANT hoàn chỉnh"]
```

Điều cần nhớ: **không đồng nhất từng token/chunk streaming với một assistant message đã lưu**. Repository không nhất thiết được cập nhật sau mỗi chunk. Trong triển khai này, Advisor cố gắng ghi phản hồi khi aggregator có output phù hợp.

Ví dụ sử dụng stream:

```java
chatClient.prompt()
        .user("Tóm tắt sự khác nhau giữa ChatMemory và ChatMemoryRepository.")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .stream()
        .content()
        .doOnNext(System.out::print)
        .blockLast(); // Chỉ dùng để demo; UI reactive thường subscribe thích hợp.
```

Trong Reactor, chỉ tạo một `Flux` chưa có nghĩa request đã thực hiện; luồng phải được **subscribe/tiêu thụ**. Nếu consumer hủy giữa chừng, mạng lỗi hoặc model stream không hoàn tất, không nên giả định `after` đã lưu một message hoàn chỉnh. Hãy thử với mô hình thật, kiểm tra memory sau khi kết thúc/hủy stream và thiết kế trạng thái lỗi phù hợp.

**Thận trọng với log:** không phát tán toàn bộ nội dung người dùng hoặc chunk model trong log production. Ví dụ `System.out::print` chỉ phù hợp với chương trình demo trên dữ liệu giả lập.

## 9. Tool calling: Advisor nhìn thấy bao nhiêu lần ghi?

Trong Spring AI 2.0/2.1, vị trí tương đối giữa `MessageChatMemoryAdvisor` và `ToolCallingAdvisor` quyết định phạm vi sự kiện mà memory có thể quan sát.

Theo cấu hình mặc định:

- `MessageChatMemoryAdvisor` có thứ tự `Ordered.HIGHEST_PRECEDENCE + 200`.
- `ToolCallingAdvisor` có thứ tự `Ordered.HIGHEST_PRECEDENCE + 300`.
- Giá trị order **nhỏ hơn chạy trước** trên đường request; memory Advisor nằm **ngoài vòng lặp tool**.

```mermaid
sequenceDiagram
    autonumber
    participant C as ChatClient
    participant M as Memory Advisor (+200)
    participant T as ToolCallingAdvisor (+300)
    participant L as Model/Tool
    C->>M: Một request người dùng
    Note over M: before: đọc memory + ghi USER
    M->>T: Prompt đã bổ sung
    T->>L: Vòng 1: model yêu cầu tool
    L-->>T: Tool call / tool result
    T->>L: Vòng 2: tiếp tục với kết quả tool
    L-->>T: Câu trả lời cuối
    T-->>M: Response cuối của một lần ChatClient call
    Note over M: after: ghi ASSISTANT cuối
    M-->>C: Response cuối
```

**Hệ quả:** trong thiết lập mặc định, `MessageChatMemoryAdvisor` **ghi câu hỏi đầu và câu trả lời cuối**, không ghi các message tool request/tool result trung gian của vòng lặp. Đây là lựa chọn an toàn với phần lớn `ChatMemoryRepository` cũ, vì không phải repository nào cũng lưu đủ loại tool message.

Nếu đặt memory Advisor **bên trong** vòng lặp bằng order lớn hơn `ToolCallingAdvisor`, Advisor sẽ chạy qua nhiều vòng và có thể quan sát/lưu thêm các message liên quan tool. Tuy nhiên đây **không phải** việc chỉ thay một con số rồi hoàn tất:

- Repository phải hỗ trợ lưu loại message tool cần thiết.
- Cần tắt lịch sử tool loop nội bộ khi dùng memory Advisor bên trong vòng lặp để tránh đưa message trùng.
- Cần kiểm thử thứ tự message, lỗi partial tool call và việc khôi phục conversation.

Ở Spring AI 2.1, **Session Memory** được thiết kế để tích hợp với tool loop, giữ các sự kiện theo lượt đầy đủ hơn; phần lớn ứng dụng mới nên đánh giá `SessionAdvisors` trước khi tự điều chỉnh memory Advisor cũ.

## 10. Khi message window hoặc repository ảnh hưởng kết quả

`MessageWindowChatMemory` mặc định giữ cửa sổ message gần đây (thường 20 message khi không cấu hình). Với `maxMessages(4)`, sau hai lượt user/assistant, memory có thể chứa 4 message. Ở lượt thứ ba:

1. `before` đọc message cũ.
2. `before` tạo prompt từ ngữ cảnh **đang có ở đầu lượt** và câu hỏi mới.
3. `before` ghi câu hỏi lượt ba; tại lần ghi này, cửa sổ có thể **evict** một hoặc nhiều message cũ.
4. Model xử lý prompt đã được dựng.
5. `after` ghi phản hồi lượt ba; cửa sổ lại có thể cắt bớt message.

Vì vậy trạng thái memory **sau** lượt ba có thể không còn những message đã hiện diện trong **prompt** lượt ba. Đây không phải mâu thuẫn: prompt là ảnh chụp ở thời điểm dựng, còn memory là trạng thái lưu hiện tại.

Hai khái niệm khác nhau:

- `maxMessages` giới hạn **số message**, không tự giới hạn số token.
- Repository JDBC/NoSQL có persistence có thể giữ **trạng thái message còn lại** qua restart; nó không bảo đảm mọi message đã bị evict đều được lưu trong một lịch sử đầy đủ.

### 10.1. Hậu quả với SystemMessage

`MessageWindowChatMemory` giữ `SystemMessage` khi cắt cửa sổ và thay các system cũ khi thêm một system mới theo quy tắc implementation. Nhưng trong `before`, `MessageChatMemoryAdvisor` thường chỉ ghi **message user/tool response cuối của request**. System prompt của `ChatClient.defaultSystem(...)` không nên mặc định được xem là một `SystemMessage` đã ghi trong repository.

Nếu tổ chức cập nhật system prompt mới, hãy xác định **nguồn cấu hình hệ thống** của ứng dụng và tránh đặt các chỉ dẫn mâu thuẫn trong memory lâu dài.

## 11. Khi nào cần kho lịch sử đầy đủ?

`ChatMemory` phục vụ **ngữ cảnh đang cần để trả lời**, còn một hệ thống quản lý lịch sử có thể cần thêm:

- Thông điệp có `messageId`, `conversationId`, `userId`, `tenantId`, thời điểm, role và nội dung.
- Trạng thái `RECEIVED`, `PROCESSING`, `COMPLETED` hoặc `FAILED` của request.
- Liên kết `requestId` với phản hồi, kết quả tool, lỗi và retry.
- Khả năng đối chiếu mọi sự kiện theo thứ tự, phân quyền, giới hạn retention và xóa dữ liệu.

`ChatMemory.get(id)` không cam kết có toàn bộ các thông điệp từ ngày đầu. Việc `before` ghi user và `after` ghi assistant thành **hai thao tác** càng cho thấy không nên dùng memory window như một transaction audit của một lượt hoàn chỉnh.

Một kiến trúc có thể dùng:

```mermaid
flowchart LR
    API["API nhận requestId và conversationId"] --> AUTH["Xác thực chủ sở hữu"]
    AUTH --> HIST[("Kho history có trạng thái từng request")]
    AUTH --> CC["ChatClient + Advisor"]
    CC <--> MEM[("ChatMemory / Repository")]
    CC --> MODEL["LLM"]
    MODEL --> CC
    CC --> HIST
    CC --> API
```

Khi cần phục hồi request thất bại, kho history giúp phân biệt **câu hỏi đã nhận** với **câu trả lời đã hoàn tất**. Khi muốn đưa những dữ kiện lâu trước vào prompt, ứng dụng có thể truy hồi từ history, hoặc dùng bộ nhớ ngữ nghĩa có kiểm soát để tìm đoạn liên quan.

## 12. Vector Store bổ sung gì và không bổ sung gì?

`VectorStoreChatMemoryAdvisor` truy hồi những nội dung hội thoại có liên quan về ý nghĩa và thêm chúng vào ngữ cảnh model. Cơ chế đó phù hợp khi hội thoại rất dài và dữ kiện cần nhớ đã ra khỏi cửa sổ ngắn. Nhưng nó có **quy trình ghi và truy hồi khác `MessageChatMemoryAdvisor`** và không nhất thiết giữ vai trò message dưới dạng typed `Message`.

Không đồng nhất:

- **Chat Memory Repository:** lưu/đọc message theo conversation và chính sách cửa sổ.
- **Vector Store:** lưu embedding/document để tìm theo tương đồng; có thể truy hồi sai, thiếu hoặc trúng dữ kiện cũ không còn chính xác.
- **History nghiệp vụ:** ghi sự kiện đã xảy ra theo ID, thời gian và trạng thái, phục vụ kiểm tra chính xác.

Đặc biệt, **truy hồi thông tin từ Vector Store không chứng minh một request đã hoàn tất**, và không thay thế theo dõi lỗi giữa hai bước lưu user/assistant của `MessageChatMemoryAdvisor`. Nếu dùng cả hai Advisor trong `ChatClient`, cần kiểm tra thứ tự `getOrder()`, lượng nội dung vào prompt và chi phí token.

## 13. Quyền riêng tư, chi phí và tính nhất quán

### 13.1. Bảo vệ conversation ID

Mã hội thoại là **khóa phân vùng logic**, không phải một cơ chế xác thực. Mọi lần gọi cần truyền cùng ID nếu muốn tiếp tục hội thoại, nhưng ID phải được **server xác minh quyền sở hữu** trước khi đọc hoặc ghi. Hai người dùng dùng chung `"default"` có thể vô tình chia sẻ memory.

Đặt `requestId` riêng cho lần gửi tin để xử lý retry; đừng dùng `conversationId` làm idempotency key vì một cuộc hội thoại có nhiều request hợp lệ.

### 13.2. Giảm log có nội dung nhạy cảm

Trong ví dụ `TrackingChatMemory`, ta chỉ log loại và số lượng message. Trong production, cần che cả `conversationId` nếu nó có thể liên kết đến người dùng, giới hạn thời gian lưu trace và không ghi thẳng prompt, response, tool result, API key hoặc dữ liệu cá nhân.

### 13.3. Tránh mất cập nhật khi nhiều request cùng ID

Giả sử request A và B cùng conversation, cả hai đều đi qua `before` gần như đồng thời. Mỗi lần `get` có thể đọc cùng một trạng thái cũ và mỗi lần `add` có thể dẫn đến ghi đè nội dung theo implementation/repository. Câu trả lời A/B cũng có thể hoàn thành ngược thứ tự câu hỏi. Một conversation có thứ tự tuần tự rõ ràng sẽ dễ đảm bảo tính đúng đắn hơn.

Với ứng dụng yêu cầu consistency mạnh, có thể tuần tự hóa request theo conversation, áp dụng version/lock theo thiết kế repository và có cách xử lý timeout/retry mà không tạo tin nhắn trùng. Không mặc định `ChatMemory.add/get` là transaction xuyên qua các lời gọi provider.

### 13.4. Tối ưu chi phí

Mỗi lượt có thể phải gửi lại system prompt + message hiện đang lưu + câu hỏi mới + RAG/tool context. `MessageWindowChatMemory.maxMessages(10)` chỉ giới hạn **số lượng message**, không phải token. Đo token thực tế và số message trong prompt để chọn cửa sổ phù hợp; nếu cần tóm tắt hoặc truy hồi ngữ nghĩa, đánh giá cả độ chính xác và nguy cơ lộ dữ liệu.

## 14. Cách tiếp cận mới: Session Memory trong Spring AI 2.1+

Từ Spring AI 2.1.0, `SessionAdvisors` là hướng thay thế cho `MessageChatMemoryAdvisor` và `ChatMemory`. Session lưu các sự kiện hội thoại theo log và tạo một **active view** cho prompt, giúp phân biệt dữ liệu đã ghi với dữ liệu được chọn vào context window.

Trong tích hợp `ChatClient`, `SessionAdvisors.builder(sessionService).build()` tạo **hai Advisor**:

| Advisor của Session | Vị trí và trách nhiệm |
| --- | --- |
| `SessionTurnAdvisor` | Nằm ngoài tool-calling loop; theo dõi vòng đời một lượt `ChatClient`, tạo session khi cần, xử lý kết quả đặc biệt và chạy compaction sau lượt. |
| `SessionMemoryAdvisor` | Nằm trong tool-calling loop; mỗi model round nạp active view, ghi message cuối của request/tool result và phản hồi model theo chính sách. |

Ví dụ cấu hình:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build()
        )
        .build();

String sessionId = java.util.UUID.randomUUID().toString();

String answer = chatClient.prompt()
        .user("Tóm tắt vai trò của MessageChatMemoryAdvisor.")
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();
```

Đoạn mã giả định đã có `chatModel`, `sessionService` và import `ChatClient`, `SessionAdvisors` tương ứng Spring AI 2.1. Không đặt cả Advisor memory cũ và hai Advisor session mới lên cùng một client mà chưa xác định rõ nguồn lưu và khả năng ghi trùng.

**Khác biệt quan trọng:** Session Memory có event log và cơ chế view/compaction, còn `MessageWindowChatMemory` có thể loại message cũ khỏi trạng thái lưu. Thay đổi Advisor **không tự chuyển dữ liệu cũ** từ `ChatMemoryRepository` sang `SessionRepository`; nếu cần nối tiếp hội thoại đang có, phải lập kế hoạch migration.

## 15. Bài tập và câu hỏi tự kiểm tra

### Bài tập A — Xác nhận hai mốc ghi

Chạy `TrackingChatMemory` với hai câu hỏi cùng ID. Từ log, chỉ ra vị trí `get`, `add(USER)`, `add(ASSISTANT)` và thời điểm `call().content()` trả về.

**Tiêu chí đạt:** nêu được `USER` được ghi ở `before`, `ASSISTANT` được ghi ở `after`; không nói rằng cả hai luôn chỉ được lưu sau khi model trả lời.

### Bài tập B — Mô phỏng request lỗi

Ở môi trường học tập, dùng một `ChatModel` giả lập ném lỗi, hoặc chủ động ngắt kết nối provider sau khi `before` đã chạy. Dùng `get(id)` để quan sát có còn `USER` không; giải thích vì sao chưa có `ASSISTANT` tương ứng.

**Tiêu chí đạt:** nhận diện trạng thái lượt dang dở và đề xuất cách ghi `FAILED` trong lịch sử nghiệp vụ.

### Bài tập C — Retry

Với cùng `conversationId`, thử gửi lại cùng câu hỏi sau lỗi. Quan sát memory có bị trùng user message không. Đề xuất cách dùng **idempotency key ở tầng ứng dụng** để phân biệt gửi lại request với một câu hỏi mới có nội dung giống hệt.

**Tiêu chí đạt:** giải thích `ChatMemory` không tự bảo đảm exactly-once cho cả workflow.

### Bài tập D — Cửa sổ nhỏ

Đổi `maxMessages(10)` thành `maxMessages(4)`; chạy ba lượt. Đọc memory ở đầu, giữa và cuối lượt ba bằng kỹ thuật quan sát thích hợp. So sánh dữ liệu ở prompt của lượt ba và các message còn trong repository sau lượt đó.

**Tiêu chí đạt:** hiểu việc eviction có thể xảy ra khi ghi user và khi ghi assistant.

### Bài tập E — Streaming và tool calling

Thử `.stream().content()` rồi tiêu thụ hết luồng; so sánh với một luồng bị hủy. Sau đó dùng tool calling mặc định và kiểm tra repository có lưu tool response trung gian hay không.

**Tiêu chí đạt:** giải thích aggregate trước khi ghi assistant của streaming và phạm vi lưu message khi Advisor nằm ngoài tool loop.

### Bài tập F — Session Memory

Trong ứng dụng Spring AI 2.1+, thay `MessageChatMemoryAdvisor` bằng `SessionAdvisors`, thực hiện hai lượt và quan sát active view/event của session. Nêu điểm khác giữa **event log** và **memory window**.

**Tiêu chí đạt:** không suy diễn session repository là cùng bảng/collection với Chat Memory cũ.

### Câu hỏi củng cố

1. `before` đọc history trước hay sau khi thêm user message mới? Vì sao?
2. Nếu model timeout, vì sao `chatMemory.get(id)` có thể chứa một `UserMessage` chưa có câu trả lời?
3. Trong trường hợp nào `after` chạy nhưng không có assistant output hợp lệ để thêm?
4. Khi streaming, mỗi chunk có được ghi riêng vào `ChatMemoryRepository` không?
5. Khi memory Advisor nằm ngoài tool loop, nó thấy những message nào?
6. Vì sao một lần `ChatClient.call()` không phải transaction nguyên tử xuyên model và database?
7. `maxMessages` có bảo đảm mọi message đã đưa vào prompt vẫn còn trong repository sau lượt không?

## 16. Ghi nhớ

- **`before`:** lấy `conversationId`, gọi `get`, đưa ngữ cảnh cũ vào prompt, sau đó **ghi câu hỏi user trước khi model chạy**.
- **`after`:** khi có response, lấy assistant output và **ghi câu trả lời sau giai đoạn xử lý model**.
- **Lời gọi thất bại:** memory có thể còn **user message đơn lẻ**; retry có nguy cơ trùng nếu không có cơ chế idempotency ở tầng nghiệp vụ.
- **Streaming:** phản hồi được gom rồi `after` xử lý; cancellation/error có thể khiến không có assistant output hoàn chỉnh để lưu.
- **Tool calling mặc định:** memory Advisor nằm ngoài tool loop, nên chủ yếu lưu câu hỏi người dùng và phản hồi cuối, không phải transcript mọi tool call.
- **Memory và history khác nhau:** `MessageWindowChatMemory` được phép loại message cũ, còn audit/history cần kho lưu được thiết kế theo yêu cầu nghiệp vụ.
- **An toàn:** kiểm tra quyền sở hữu `conversationId`, tránh ghi thông tin nhạy cảm và điều phối các request đồng thời cùng conversation.

### Tài liệu tham khảo

- [Spring AI source — MessageChatMemoryAdvisor.java](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-client-chat/src/main/java/org/springframework/ai/chat/client/advisor/MessageChatMemoryAdvisor.java): `before`, `after` và `adviseStream`, thứ tự đọc/ghi memory.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): cấu hình `MessageChatMemoryAdvisor`, `ChatMemory`, `MessageWindowChatMemory` và yêu cầu conversation ID.
- [Spring AI — Advisors](https://docs.spring.io/spring-ai/reference/api/advisors.html): vòng đời chain, thứ tự Advisor và tích hợp `ChatClient`.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): vị trí memory Advisor bên ngoài/bên trong vòng lặp và giới hạn lưu tool message.
- [Spring AI — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionMemoryAdvisor` và `SessionTurnAdvisor`, ghi event theo model round.
- [Spring AI — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): thay thế `ChatMemory` và chuyển đổi kiến trúc.
