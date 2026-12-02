# Kiểm chứng việc lưu bộ nhớ sau khi luồng kết thúc bình thường

## 1. Vì sao giao diện đã hiện đủ chữ mà vẫn cần kiểm tra memory?

Bạn xây dựng một trợ lý học Spring AI. Client nhận phản hồi theo từng phần qua **streaming** và hiển thị:

> “Để ghi nhớ hội thoại, hãy dùng Memory Advisor với một conversation ID riêng.”

Giao diện đã hiển thị đủ câu, nhưng ở lượt tiếp theo, trợ lý lại không nhớ mình vừa trả lời gì. Lỗi có thể không nằm ở mô hình. Một luồng `Flux` có thể đã bị **hủy** sau vài chunk, xảy ra lỗi trước terminal signal, kết thúc ở một nhánh khác với nhánh có Memory Advisor, hoặc lời ghi cuối cùng chưa được xác minh tại repository. Đôi khi UI tự ghép văn bản đầy đủ nhưng backend chưa nhận tín hiệu kết thúc bình thường.

Chính vì thế, yêu cầu “đã nhận được chữ” và yêu cầu “**đã lưu đủ assistant message để dùng ở lượt sau**” là hai tiêu chí khác nhau.

Bài thuộc chương **Streaming** của module **SPRING_AI_MEMORY_ADVISORS**. Nội dung kết nối `ChatClient`, `MessageChatMemoryAdvisor`, `ChatMemory`, `ChatMemoryRepository`, Session Memory, Vector Store và các yêu cầu về tính nhất quán, quyền riêng tư, chi phí.

### Mục tiêu

Sau bài này, bạn có thể:

1. Giải thích vòng đời `Flux`: subscribe → `onNext` → `onComplete` hoặc `onError` hoặc `cancel`.
2. Phân biệt thời điểm lưu **user message** với thời điểm lưu **assistant message tổng hợp** trong `MessageChatMemoryAdvisor`.
3. Kiểm chứng một stream hoàn tất bình thường **bằng việc đọc lại memory**, không chỉ quan sát UI hoặc log hoàn tất.
4. Viết kiểm thử Reactor `StepVerifier` dùng `ChatModel` giả, không gọi provider thật.
5. Nhận diện các trường hợp `take(...)`, timeout, mất kết nối SSE, retry và nhiều subscription gây kết luận sai.
6. Kiểm chứng tương đương với `SessionAdvisors` trên Spring AI 2.1 và hiểu khác biệt với kho memory cũ.
7. Đặt tiêu chí thành công đủ chặt cho sản phẩm có tool calling, dữ liệu cá nhân và nhiều instance.

## 2. Căn bản: `stream()` tạo một luồng reactive

Với `ChatClient`, đường streaming có dạng:

```java
import reactor.core.publisher.Flux;

Flux<String> tokens = chatClient.prompt()
    .user("Giải thích Spring AI Memory Advisor.")
    .stream()
    .content();
```

`stream()` chọn đường xử lý streaming. `content()` cung cấp `Flux<String>`; việc tạo đối tượng `Flux` **chưa bảo đảm luồng đã được subscribe và chạy đến hết**. Ví dụ:

```java
// Chỉ khai báo publisher: chưa phải chứng minh model đã được gọi.
Flux<String> publisher = chatClient.prompt()
    .user("Ví dụ ChatMemory.")
    .stream()
    .content();

// Trong kiểm thử, terminal này subscribe và chờ kết quả đầy đủ.
java.util.List<String> chunks = publisher.collectList().block();
```

`collectList().block()` chỉ thích hợp ở **test hoặc ranh giới imperative được kiểm soát**. Trong một controller WebFlux/SSE thực tế, đừng chặn event-loop bằng `block()`; hãy **trả `Flux` cho framework** hoặc tổ chức pipeline theo hướng reactive.

### 2.1. Ba loại tín hiệu phải phân biệt

| Tín hiệu | Khi nào xảy ra? | Điều suy ra được | Điều **chưa** được chứng minh |
| --- | --- | --- | --- |
| `onNext(chunk)` | Có thêm một phần kết quả | Luồng có tiến triển | Assistant đã sinh đủ văn bản hoặc đã được lưu |
| `onComplete()` | Publisher ở **nhánh đang quan sát** kết thúc bình thường | Nhánh không báo lỗi và đã kết thúc | Repository chắc chắn chứa đủ message nếu còn nhánh riêng, xử lý async hoặc biến đổi làm hủy upstream |
| `onError(error)` | Luồng kết thúc bằng lỗi | Nhánh đó thất bại | Không có bất kỳ phần nào được lưu trước lỗi |
| `cancel` | Subscriber không còn muốn nhận dữ liệu | Upstream có thể bị dừng sớm | Assistant đã hoàn chỉnh hoặc rollback toàn bộ memory |

Theo Reactive Streams, `onComplete` và `onError` là **terminal signals** (chỉ một trong hai), còn hủy là hành động của subscriber và không đồng nghĩa với `onComplete` từ publisher gốc.

```mermaid
flowchart TD
    A["Tạo Flux từ ChatClient.stream()"] --> B["Subscriber subscribe"]
    B --> C["Memory Advisor đọc history và xử lý request"]
    C --> D["Model phát các ChatResponse chunks"]
    D --> E{"Luồng đi đến đâu?"}
    E -->|"normal completion"| F["onComplete: có cơ hội tổng hợp & lưu assistant"]
    E -->|"model/provider error"| G["onError: không coi là hoàn thành"]
    E -->|"subscriber cancel"| H["CANCEL: có thể chỉ có phản hồi một phần"]
    F --> I["Đọc lại repository / session log"]
    I --> J{"Có user & assistant đúng scope, đầy đủ?"}
    J -->|"Có"| K["Kiểm chứng lưu thành công"]
    J -->|"Không"| L["Điều tra wiring, filter, DB, async, concurrency"]
```

### 2.2. Những toán tử Reactor dễ làm nhầm kết thúc

```java
Flux<String> all = chatClient.prompt()
    .user("Hãy giải thích đầy đủ một chủ đề.")
    .stream()
    .content();

// Chỉ muốn lấy 3 phần đầu: thường HỦY upstream sau phần thứ ba.
Flux<String> onlyThree = all.take(3);

// Đừng coi việc onlyThree có onComplete là mô hình đã sinh hết.
// Nó hoàn tất do chính toán tử take đặt giới hạn.
```

Tương tự, `next()`, `takeUntil(...)`, timeout cộng `onErrorResume(...)`, một số cách race giữa nhiều publisher và client SSE đóng sớm có thể làm nguồn streaming **không đi tới kết thúc tự nhiên**.

Điểm kiểm tra đúng là **chuỗi thực thi end-to-end và dữ liệu đã persist**, không phải một `doOnComplete` được đặt sau một toán tử có thể chuyển cancel thành completion.

## 3. `MessageChatMemoryAdvisor` lưu những gì khi streaming?

Trong Spring AI 2.1, `MessageChatMemoryAdvisor` (API cũ, đã deprecated) thực hiện hai thao tác khác thời điểm. Mã triển khai hiện tại dùng `ChatClientMessageAggregator` để ghép chunks thành `AssistantMessage` trước khi gọi logic lưu phản hồi.

Luồng cơ bản:

```mermaid
sequenceDiagram
    participant S as Subscriber
    participant A as MessageChatMemoryAdvisor
    participant R as ChatMemoryRepository
    participant M as ChatModel.stream
    S->>A: subscribe(prompt, conversationId)
    A->>R: get(conversationId)
    R-->>A: history
    A->>R: add(UserMessage)
    A->>M: gửi prompt đã có history
    M-->>A: chunk 1: "Xin "
    A-->>S: "Xin "
    M-->>A: chunk 2: "chào"
    A-->>S: "chào"
    M-->>A: chunk 3: "!"
    A-->>S: "!"
    M-->>A: onComplete
    A->>A: ChatClientMessageAggregator: tổng hợp AssistantMessage
    A->>R: add(AssistantMessage "Xin chào!")
    A-->>S: onComplete
    S->>R: get(conversationId) để xác minh
    R-->>S: UserMessage + AssistantMessage
```

**Điểm mấu chốt:** trong đường mặc định, `before(...)` đọc history và ghi `UserMessage` **trước** khi stream phản hồi hoàn tất. `after(...)` lưu assistant message được tổng hợp **sau khi** downstream streaming hoàn thành bình thường.

### 3.1. Trước khi subscribe

`ChatClient.prompt().stream().content()` tạo publisher; việc chưa subscribe không chứng minh `before(...)` đã chạy. Trong unit test, đọc memory **trước subscribe** và bảo đảm nó vẫn ở trạng thái ban đầu (trừ khi một request khác đang ghi vào cùng ID).

### 3.2. Sau chunk đầu tiên

Trong cấu hình mặc định, request user có thể đã được ghi ngay khi Advisor bắt đầu xử lý, nhưng câu trả lời mới chỉ là vài ký tự. Không được đọc repository vào lúc này rồi khẳng định “trả lời đã hoàn tất”.

### 3.3. Sau kết thúc bình thường

`ChatClientMessageAggregator` gom các chunks của response để xây một assistant message và đưa vào thao tác ghi của Memory Advisor. Nếu luồng chạy trọn vẹn, `ChatMemoryRepository` hoạt động bình thường, không có filter/eviction tác động và không có writer đồng thời, đọc lại phải thấy **user + assistant message**, với nội dung assistant là câu cuối đầy đủ theo cách provider phát chunks.

### 3.4. Sau lỗi hoặc bị hủy

Không suy ra rằng memory “đã rollback tất cả”:
- User message có thể đã được ghi trong `before(...)`.
- Assistant có thể **không** được lưu như một câu trả lời hoàn chỉnh vì aggregator không thấy normal completion.
- Một hệ thống tùy biến khác có thể cố lưu partial output, nên cần kiểm tra implementation và chính sách.
- Nếu tool đã chạy, side effect ngoài database không được rollback chỉ vì stream bị cancel.

Vì vậy chỉ dùng thuật ngữ **“đã lưu assistant hoàn chỉnh”** khi đã xác minh dữ liệu được ghi, không dựa trên việc có bất kỳ message nào trong repository.

### 3.5. Vì sao lưu ngay từng chunk là ý tưởng nguy hiểm?

```java
// PHẢN VÍ DỤ: KHÔNG làm thế này cho mỗi chunk nếu đã có Memory Advisor.
return chatClient.prompt()
    .user(question)
    .stream()
    .content()
    .doOnNext(chunk -> {
        // chatMemory.add(conversationId, new AssistantMessage(chunk));
        // => mỗi chunk thành một "câu trả lời" riêng, sai cấu trúc turn!
    });
```

Cách ghi từng chunk có thể tạo 10, 100 hay 1.000 assistant messages cho một lượt, phá cửa sổ ngữ cảnh, tạo nội dung thiếu và khiến retry viết trùng. Hãy để Memory Advisor thực hiện aggregation theo hợp đồng; nếu tự viết pipeline, phải thiết kế rõ **phản hồi hoàn chỉnh được chốt** và **trạng thái partial** riêng.

## 4. Thiết lập `ChatClient` cho bài kiểm chứng

Ví dụ dùng bộ nhớ in-memory để quan sát rõ trạng thái, không cần cơ sở dữ liệu hoặc Vector Store:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.model.ChatModel;

ChatMemory memory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(new InMemoryChatMemoryRepository())
    .maxMessages(12)
    .build();

ChatClient client = ChatClient.builder(chatModel)
    .defaultSystem("""
        Bạn là trợ lý học Spring AI.
        Trả lời bằng tiếng Việt. Không suy đoán thông tin riêng tư.
        """)
    .defaultAdvisors(
        MessageChatMemoryAdvisor.builder(memory).build()
    )
    .build();
```

Trong ví dụ, `chatModel` là bean `ChatModel` đã được ứng dụng cấu hình. ID hội thoại **phải được truyền trên từng lượt** và kiểm tra quyền ở backend:

```java
String verifiedConversationId = "user-42:streaming-lab-1";

Flux<String> answerStream = client.prompt()
    .user("Định nghĩa MessageWindowChatMemory trong một câu.")
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, verifiedConversationId))
    .stream()
    .content();
```

ID là **khóa phân tách memory**, không phải chứng cứ quyền sở hữu. Trong production, nó phải được server cấp hoặc tra từ người dùng đã xác thực; ví dụ chỉ dùng ID giả.

### 4.1. Điều kiện để bài test không nhận kết quả nhiễu

- Một `conversationId` **mới và riêng** cho mỗi test.
- Một repository/`ChatMemory` được test **thực sự cùng instance** với Advisor.
- Cửa sổ đủ lớn để giữ cả user và assistant; test chỉ có một lượt.
- Không có request khác chạy đồng thời trên cùng ID.
- Không dùng token streaming provider thực để làm test deterministic.
- Không dùng `take(...)`, timeout biến thành fallback hoặc tự cancel trong **happy-path test**.
- Chờ publisher kết thúc bình thường rồi **đọc lại memory**.

## 5. Happy-path: kiểm chứng bằng ba bằng chứng độc lập

Một phép thử đáng tin nên xác nhận cả:

1. **Output:** các chunks ghép lại thành câu assistant dự kiến.
2. **Lifecycle:** publisher phát `onComplete`, không lỗi và không bị cancel do test.
3. **Persistence:** repository chứa đúng user/assistant messages cho conversation ID đó **sau** khi luồng kết thúc.

Bước 3 là trọng tâm: một ứng dụng có thể trả đúng văn bản nhưng save xuống database thất bại hoặc đang ghi vào repository khác.

### 5.1. Ví dụ Java kết hợp `StepVerifier` và repository

Ví dụ sau sử dụng Mockito để giả lập `ChatModel.stream(Prompt)`. Nó dựa trên các constructor `ChatResponse(List<Generation>)`, `Generation(AssistantMessage)` của Spring AI 2.1. Không cần gọi mô hình thật.

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class MemoryStreamCompletionTest {

    @Test
    void persistsWholeAssistantAfterNormalCompletion() {
        ChatModel model = mock(ChatModel.class);
        when(model.stream(any(Prompt.class)))
            .thenReturn(Flux.just(
                new ChatResponse(List.of(
                    new Generation(new AssistantMessage("Xin ")))),
                new ChatResponse(List.of(
                    new Generation(new AssistantMessage("chào!"))))
            ));

        ChatMemory memory = MessageWindowChatMemory.builder()
            .chatMemoryRepository(new InMemoryChatMemoryRepository())
            .maxMessages(12)
            .build();

        ChatClient client = ChatClient.builder(model)
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
            .build();

        String id = "user-42:completion-test";
        assertTrue(memory.get(id).isEmpty());

        Flux<String> chunks = client.prompt()
            .user("Hãy chào bằng tiếng Việt.")
            .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, id))
            .stream()
            .content();

        // Subscribe, tiêu thụ toàn bộ, xác nhận terminal onComplete.
        StepVerifier.create(chunks.collectList())
            .assertNext(parts ->
                assertEquals("Xin chào!", String.join("", parts)))
            .verifyComplete();

        // Đọc lại thực tế, không dựa vào chunks đã hiển thị.
        List<Message> stored = memory.get(id);

        List<Message> users = stored.stream()
            .filter(m -> m.getMessageType() == MessageType.USER)
            .toList();
        List<Message> assistants = stored.stream()
            .filter(m -> m.getMessageType() == MessageType.ASSISTANT)
            .toList();

        assertEquals(1, users.size());
        assertEquals("Hãy chào bằng tiếng Việt.", users.get(0).getText());
        assertEquals(1, assistants.size());
        assertEquals("Xin chào!", assistants.get(0).getText());

        verify(model, times(1)).stream(any(Prompt.class));
    }
}
```

Để chạy test cần `spring-boot-starter-test` hoặc JUnit 5/Mockito, và `io.projectreactor:reactor-test` ở phạm vi test. Nếu dùng một `ChatClient` đã tích hợp tool calling tùy biến, stub phải phản ánh những lời gọi model thực sự; ở đây **không có tool** nên mục tiêu chỉ là xác nhận một lần phát response và một lượt memory.

### 5.2. Vì sao `collectList()` được dùng?

`collectList()` lấy tất cả chunks rồi phát một `List<String>` cuối cùng khi source **hoàn tất**. `StepVerifier.verifyComplete()` xác nhận terminal bình thường. Nhờ đó test phân biệt “một vài chunk đã đến” với “mô hình đã phát xong trong luồng đang thử”.

Tuy nhiên, `verifyComplete` chỉ đo tín hiệu của publisher **đang được subscribe**. Đọc lại `memory.get(id)` sau đó mới kiểm chứng hành vi lưu. Trong implementation dùng repository ghi bất đồng bộ hoặc eventual consistency, cần dùng cơ chế đối soát/`Awaitility` có giới hạn thay vì so ngay và giả định dữ liệu tức thì.

### 5.3. Kiểm chứng qua lời gọi kế tiếp

Bằng chứng mạnh hơn nữa là hỏi một câu mới cùng ID rồi **capture Prompt** gửi Chat Model, xác nhận prompt gồm `AssistantMessage("Xin chào!")` từ lượt trước. Cần phân biệt kiểm tra “repository đã chứa dữ liệu” với “Advisor lượt kế tiếp đã **đọc đúng và đưa dữ liệu vào prompt**”.

Một model có thể đoán đúng câu cũ mà không có memory; vì vậy test phải quan sát messages đầu vào, không chỉ kiểm tra câu trả lời tự nhiên.

## 6. Đánh dấu hoàn tất ở reactive pipeline cho đúng

Ví dụ muốn đo các terminal signal tại ranh giới service:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

Flux<String> stream = client.prompt()
    .user(question)
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, verifiedConversationId))
    .stream()
    .content()
    .doOnSubscribe(s -> metrics.streamStarted())
    .doOnComplete(() -> metrics.streamCompleted())
    .doOnError(error -> metrics.streamFailed())
    .doFinally(signal -> {
        if (signal == SignalType.CANCEL) {
            metrics.streamCancelled();
        }
    });
```

Trong ví dụ, `metrics` là dịch vụ **do ứng dụng tự thiết kế**; API `streamStarted()/streamCompleted()/...` không có sẵn trong Spring AI. Đoạn mã dùng `doOnComplete` để ghi nhận kết thúc bình thường của publisher **tại vị trí đặt toán tử**, và `doFinally(CANCEL)` để phát hiện trường hợp client dừng nhận.

**Không** sử dụng một log `streamCompleted` làm chứng nhận database đã commit, hoặc cập nhật bảng trạng thái “SAVED” chỉ vì callback này được gọi. Nếu nghiệp vụ cần ghi nhận `SAVED` chắc chắn, hãy:
- Chờ stream hoàn tất;
- Đọc/đối soát repository hoặc nhận xác nhận từ pipeline persistence có hợp đồng cụ thể;
- Ghi nhận state sau khi điều kiện đó được chứng minh;
- Giữ riêng `STREAM_COMPLETE` và `MEMORY_PERSISTED` trong metrics nếu hai sự kiện có thể khác thời điểm.

### 6.1. `doFinally` không chỉ có COMPLETED

`doFinally` nhận `SignalType.ON_COMPLETE`, `ON_ERROR` hoặc `CANCEL`. Nếu ghi mọi tín hiệu vào biến boolean `finished=true`, một request bị ngắt giữa chừng vẫn có thể được coi là “hoàn tất”.

```java
.doFinally(signal -> {
    switch (signal) {
        case ON_COMPLETE -> logger.debug("flux completed normally");
        case ON_ERROR -> logger.warn("flux failed");
        case CANCEL -> logger.info("subscriber cancelled");
        default -> logger.debug("flux terminated: {}", signal);
    }
})
```

Trong production không log prompt/chunks nhạy cảm vào metric để tiện debug. Dùng correlation ID có quyền và tránh tag `conversationId` dạng tự do trên metrics vì dễ làm bùng cardinality/lộ thông tin.

### 6.2. Đặt toán tử đúng chỗ

```java
Flux<String> source = client.prompt()
    .user(question)
    .stream()
    .content();

// onComplete của take(2) là completion của NHÁNH GIỚI HẠN;
// source phía trên có thể vừa bị hủy.
Flux<String> limited = source.take(2)
    .doOnComplete(() -> logger.info("limited branch completed"));
```

Khi cần biết **model upstream** đã kết thúc bình thường, tránh đo “thành công” ở nhánh đã biến đổi tín hiệu. Và dù upstream hoàn tất, phải đọc lại memory để xác minh việc ghi response cuối.

### 6.3. Một subscription cho một lượt

`Flux` của model thường là publisher cold. Subscribe hai lần có thể dẫn đến **hai lần gọi model và hai lần Memory Advisor ghi message**:

```java
Flux<String> output = client.prompt()
    .user("Giải thích Reactive Streams.")
    .stream()
    .content();

// PHẢN VÍ DỤ:
output.subscribe(this::printToConsole);
output.subscribe(this::saveChunkToAnotherPlace);
// Hai subscriptions có thể tạo hai lượt thực thi khác nhau!
```

Nếu UI, logger và analytics cần cùng quan sát một lượt, hãy thiết kế một pipeline thống nhất, tránh subscribe lặp. Cẩn thận với `share()`/`cache()` vì chúng có vòng đời, replay và retention riêng; không phải giải pháp miễn phí để bảo đảm exactly-once.

## 7. Streaming qua SSE/WebFlux: client disconnect có ý nghĩa gì?

Ví dụ API Spring WebFlux:

```java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.*;
import reactor.core.publisher.Flux;

@RestController
@RequestMapping("/api/conversations")
public class ChatStreamController {
    private final ConversationStreamService service;

    public ChatStreamController(ConversationStreamService service) {
        this.service = service;
    }

    @GetMapping(
        path = "/{conversationId}/stream",
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    public Flux<String> stream(
            @PathVariable String conversationId,
            @RequestParam String question,
            java.security.Principal principal) {
        // Production: yêu cầu xác thực, từ chối principal == null,
        // kiểm tra người gọi có quyền với conversationId ở service.
        return service.replyStream(principal, conversationId, question);
    }
}
```

`ConversationStreamService` là interface/service ứng dụng phải tự xây, **không** thuộc API Spring AI. Đoạn code tập trung vào đường truyền `Flux<String>`; trong sản phẩm thật, hãy kiểm tra `Principal` và quyền sở hữu trước khi gọi Memory Advisor. Không dùng query GET chứa thông tin bí mật nếu log HTTP/gateway có thể lưu URL; endpoint POST cho câu hỏi nhạy cảm là lựa chọn nên cân nhắc.

Nếu người dùng đóng tab, điện thoại đổi mạng hoặc proxy timeout:
- Client có thể đã nhận nhiều chunk hữu ích nhưng subscriber server phát hiện **cancel**.
- Không được tự coi toàn bộ assistant answer đã được chốt.
- Memory có thể đã lưu **user message** trước đó.
- Việc mô hình/provider đã thực thi và tính token có thể vẫn xảy ra; hủy luồng **không tự bảo đảm được hoàn tiền hoặc thu hồi side effect**.
- Cần phân biệt “người dùng đã thấy nội dung” với “lượt chat đã hoàn tất và được lưu”.

### 7.1. Chính sách khi bị cancel

Một số sản phẩm lựa chọn **không lưu assistant partial** để tránh gây hiểu sai khi nạp làm history. Sản phẩm khác lưu partial transcript để hiển thị UI nhưng **gắn trạng thái `INCOMPLETE`**, không đưa vào active memory như một phản hồi đã xác nhận.

Dù chọn cách nào, cần phân tách:
- **Transcript UI**: có thể ghi các chunk để phục vụ khôi phục giao diện.
- **Chat memory**: nên chứa các message đủ cấu trúc để dựng prompt.
- **Turn status**: `PROCESSING`, `COMPLETED`, `FAILED`, `CANCELLED` theo quy tắc ứng dụng.
- **Tool action status**: do hệ thống nghiệp vụ quyết định, không dựa trên SignalType đơn thuần.

Đừng tự ghi từng chunk vào `ChatMemoryRepository.saveAll(...)` để “chữa” tình huống cancel.

## 8. Session Memory 2.1: kiểm chứng lưu event thay vì chỉ đếm message

**Lưu ý về phiên bản:** `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory` và `MessageChatMemoryAdvisor` được đánh dấu **deprecated từ Spring AI 2.1.0**, dự kiến bỏ ở 3.0. Với ứng dụng mới, dùng **Session Memory** qua `SessionAdvisors`. `VectorStoreChatMemoryAdvisor` không thuộc nhóm deprecated đó.

Trong Session Memory:
- `SessionRepository` giữ **event log append-only**;
- `SessionService.getActiveMessages(sessionId)` trả những message dùng để dựng prompt theo active view;
- `SessionMemoryAdvisor` lưu user/tool message và assistant reply theo từng model round;
- `SessionTurnAdvisor` quản lý toàn turn, kết thúc tool loop và compaction;
- Cả hai được dựng từ `SessionAdvisors.builder(sessionService).build()`.

### 8.1. Ví dụ Session Memory cho stream

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;
import reactor.core.publisher.Flux;

ChatClient sessionClient = ChatClient.builder(chatModel)
    .defaultAdvisors(
        SessionAdvisors.builder(sessionService).build())
    .build();

Flux<String> stream = sessionClient.prompt()
    .user("Hãy tóm tắt hai điểm của Session Memory.")
    .advisors(SessionAdvisors.session(verifiedSessionId))
    .stream()
    .content();
```

`sessionService` là bean đã được cấu hình với repository phù hợp. Test `stream` hoàn tất, sau đó xác nhận `sessionService.getMessages(verifiedSessionId)` hoặc `getActiveMessages(...)` chứa các message cần thiết. Sử dụng **event log** để chứng minh đã lưu các sự kiện, còn active view để xem **model sẽ thấy gì**; nếu compaction hoặc filter có hiệu lực, số message active có thể khác số event trong log.

### 8.2. Một lưu ý quan trọng về công cụ

`SessionMemoryAdvisor` nằm **bên trong `ToolCallingAdvisor` loop** ở thứ tự mặc định, giúp lưu tool calls, tool results và assistant messages của các vòng. `SessionTurnAdvisor` nằm bên ngoài và xử lý những trường hợp vòng tool kết thúc không có model round. Điều này khác `MessageChatMemoryAdvisor` mặc định nằm ngoài loop và thường chỉ lưu câu hỏi user/câu trả lời assistant cuối.

**Không kiểm chứng Session Memory bằng điều kiện “phải có đúng hai event”** nếu lượt test có gọi tool, retry hoặc compaction; thay vào đó kiểm tra event/role/turn ID phù hợp với scenario.

### 8.3. Compaction có thể chạy sau phản hồi

Với cấu hình `asyncCompaction(true)`, compaction có thể diễn ra sau khi câu trả lời đã trả về cho caller. Vì vậy không được khẳng định active view đã được compact chỉ vì stream vừa `onComplete`. Hãy tách:
1. Lưu các event của turn và đọc lại;
2. Trigger/hoàn tất compaction (nếu cấu hình);
3. Kiểm tra active view sau compaction và event gốc còn đúng.

Spring AI chạy phần read/write của Session Advisors và tổng hợp streaming trên một `Scheduler` (theo cấu hình). Điều này làm kiểm tra thời điểm ghi cần chú ý các tác vụ bất đồng bộ và không dùng một lệnh `Thread.sleep(...)` ngẫu nhiên để chứng minh tính đúng.

### 8.4. Session context ở các chunk

`SessionMemoryAdvisor.RESPONSE_EVENT_IDS_CONTEXT_KEY` dùng để tham chiếu các response event đã lưu ở **phản hồi được tổng hợp**. Tài liệu Spring AI cảnh báo **streamed chunks không mang key này**. Vì vậy không viết test duyệt từng chunk rồi yêu cầu mỗi chunk đều có response event ID; hãy kiểm tra kết quả đã tổng hợp và/hoặc đọc trực tiếp repository.

## 9. Tình huống lỗi và các lời khẳng định phải tránh

| Tình huống | Dấu hiệu | Cách đánh giá đúng |
| --- | --- | --- |
| Stream chưa subscribe | Có `Flux` object, chưa thấy signal | Chưa có bằng chứng đã chạy Advisor |
| Chỉ có `onNext` | UI hiển thị “Xin chào” | Chưa chứng minh completion hoặc assistant persistence |
| Normal completion | `verifyComplete` pass | Kiểm tra thêm `ChatMemory.get`/repository |
| Cancel sau vài chunk | `doFinally(CANCEL)` | Có thể có user message, không coi assistant hoàn chỉnh |
| `take(n)` khiến nhánh downstream complete | Log `onComplete` hiện ra | Kiểm tra upstream đã bị cancel hay chưa |
| Stream báo `onError` | Provider timeout, DB exception, tool error | Không khẳng định rollback mọi write hay side effect |
| Lưu user message thành công, assistant lỗi | Repository chỉ có USER | Cần retry có idempotency/đối soát |
| Lưu assistant xong, client mất kết nối | UI có thể không thấy terminal | Backend/repository là nguồn kiểm tra commit, không đoán từ UI |
| Tool loop nhiều vòng | Có nhiều model calls | Xem loại memory advisor; đừng giả định chỉ 2 events |
| Chat memory window quá nhỏ | Assistant hoặc user cũ bị evict | Test với window đủ lớn hoặc kiểm tra archived log |
| Filter bỏ message | Event log ít hơn expected | Kiểm tra `MessageFilter` và loại message |
| Compaction bất đồng bộ | Active view thay đổi sau khi stream đã trả | Đợi cơ chế quan sát compaction/đối soát |
| Hai lượt cùng ID chạy song song | Lịch sử bị chen hoặc mất cập nhật | Serialize theo session/conversation, test race |
| Lỗi wiring | Controller đọc repository A, Advisor ghi B | So sánh bean, `DataSource`, tenant và config |
| Mất kết nối JDBC | Có output nhưng write fail | Đánh giá exception/metrics và đọc lại DB |

**Mục đích học:** một kết quả “không có trong memory” không tự chứng minh aggregator lỗi; có thể do eviction, session filter, lệch ID, dữ liệu chưa commit, dữ liệu bị xóa hoặc repository khác.

## 10. Kiểm tra persistence ở kho JDBC và nhiều instance

Bộ nhớ in-memory phù hợp để kiểm thử logic; nó **không chứng minh bền vững qua restart**. Với `JdbcChatMemoryRepository` hoặc `JdbcSessionRepository`:

1. Dùng database thử nghiệm cô lập, schema đúng version, không dùng dữ liệu người thật.
2. Chạy một stream đã subscribe đầy đủ tới `onComplete`.
3. Đọc lại bằng **cùng ID**, từ một repository **độc lập** dùng cùng database.
4. Nếu cần, restart ứng dụng hoặc dùng một instance khác để xác nhận dữ liệu không nằm riêng trong RAM.
5. Kiểm tra cả loại message, nội dung assistant và thứ tự, không chỉ số hàng.
6. Thử fail database đúng lúc ghi phản hồi cuối để xác minh hành vi lỗi/đối soát.
7. Với nhiều tenant, luôn kiểm tra quyền sở hữu ID trước khi truy xuất.

### 10.1. Không dùng `maxMessages` làm bằng chứng lưu vĩnh viễn

`MessageWindowChatMemory.maxMessages(12)` có thể loại message cũ khi có nhiều lượt. Kiểm chứng stream hoàn tất chỉ nói về **những message còn được memory giữ theo chính sách**. Muốn transcript đầy đủ, dùng archive riêng hoặc Session Memory event log (với retention thích hợp).

Đối với JDBC Chat Memory cũ, một số tool call/tool result messages không được lưu vào repository; không đòi hỏi test legacy ghi đầy đủ lịch sử tool vào bảng `SPRING_AI_CHAT_MEMORY`.

### 10.2. Vấn đề lost update khi hai stream cùng hội thoại

Hai request cùng `conversationId` có thể đọc cùng history cũ, sinh phản hồi đồng thời rồi ghi đè memory window khi `saveAll` thay thế danh sách của ID. Mỗi lần SQL ghi có transaction vẫn không tự đảm bảo thứ tự hai lượt.

Khi nghiệp vụ yêu cầu hội thoại tuyến tính, cách đơn giản là **một active turn per conversation** với queue hoặc từ chối lượt mới theo policy. Không dùng khóa Java trong một pod rồi tưởng đã bảo vệ các pod khác; không giữ JDBC transaction xuyên suốt thời gian streaming model.

### 10.3. Restart và retry HTTP

Nếu client không thấy terminal do mất mạng, **đừng tự động replay toàn bộ `ChatClient.stream()`** chỉ để biết lượt có thành công không. Replay có thể sinh câu trả lời khác, tốn token và gọi lại công cụ có side effect. Dùng `requestId`, turn status và phương thức tra trạng thái đã lưu để đối soát trước khi quyết định tiếp tục/retry.

## 11. Kiểm thử lỗi/cancel: không ép mọi kết quả thành “PASS”

Happy path phải có kiểm thử đối chứng để tránh những giả định nguy hiểm:

### 11.1. Nhà cung cấp phát lỗi sau chunk đầu

Stub nguồn:

```java
Flux<ChatResponse> brokenResponse =
    Flux.concat(
        Flux.just(new ChatResponse(List.of(
            new Generation(new AssistantMessage("Phần đầu"))))),
        Flux.error(new IllegalStateException("Provider interrupted"))
    );
```

Trong test, `StepVerifier` phải thấy `onError`. Sau đó đọc memory:
- Có thể đã có user message, vì Advisor đã chạy `before`.
- Không mặc định có assistant text đầy đủ.
- Nếu ứng dụng lưu transcript partial theo policy, nó phải gắn trạng thái `INCOMPLETE`.
- Không khẳng định mọi kho dữ liệu đã rollback.

### 11.2. Subscriber chủ động cancel

```java
Flux<String> source = client.prompt()
    .user("Một câu trả lời dài.")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
    .stream()
    .content();

// Test này KHÔNG phải happy-path persistence test:
StepVerifier.create(source)
    .thenCancel()
    .verify();
```

`thenCancel()` có thể xảy ra **trước khi model phát chunks**, nên không dùng test này để kết luận memory đã hoặc chưa lưu user. Muốn mô phỏng “đã phát vài chunks rồi bị hủy”, dùng một stream giả có thời gian/điều kiện điều khiển và `StepVerifier.thenCancel` sau `expectNextCount(n)`; sau đó kiểm tra trạng thái theo policy của ứng dụng.

### 11.3. Timeout đổi thành fallback

```java
Flux<String> withFallback = source
    .timeout(java.time.Duration.ofSeconds(5))
    .onErrorResume(ex -> Flux.just("Dịch vụ đang bận."));
```

Nhánh `withFallback` có thể phát một câu dự phòng rồi **complete bình thường**, nhưng model upstream thực tế đã **timeout và bị hủy**. Câu fallback không nhất thiết là assistant reply đã được Memory Advisor ghi vào cùng lịch sử. Nếu muốn nó xuất hiện trong transcript/UI, ứng dụng phải thiết kế cách lưu thông báo fallback và phân biệt với phản hồi thật của mô hình.

### 11.4. Nhánh error test không được làm bẩn happy path

Mỗi test nên có conversation ID riêng hoặc xóa repository test đúng cách. Không cho một test bị cancel ghi user message rồi khiến happy-path test sau đó đọc thêm một user message, dẫn đến kết luận sai là Advisor đã nhân đôi dữ liệu.

## 12. Kiểm thử thêm: đọc memory ở lượt kế tiếp

Sau happy path:

1. Gọi stream A, tiêu thụ đến `verifyComplete`.
2. Đọc `memory.get(id)` và xác nhận assistant text đầy đủ.
3. Gọi stream B **cùng conversation ID**.
4. Capture `Prompt` mà `ChatModel.stream(...)` nhận ở lượt B.
5. Chứng minh `Prompt` có câu trả lời của A, với `MessageType.ASSISTANT`.
6. Gọi stream C **ID khác**, chứng minh không chứa lịch sử của A.

Ví dụ minh họa một cách kiểm tra bằng Mockito sau khi hai lượt đã chạy:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import org.mockito.ArgumentCaptor;

ArgumentCaptor<Prompt> promptCaptor =
    ArgumentCaptor.forClass(Prompt.class);

// Giả định client đã gọi model.stream(Prompt) hai lượt.
verify(model, times(2)).stream(promptCaptor.capture());

Prompt secondPrompt = promptCaptor.getAllValues().get(1);

boolean hasEarlierAssistant = secondPrompt.getInstructions()
    .stream()
    .anyMatch(m -> m.getMessageType() == MessageType.ASSISTANT
        && "Xin chào!".equals(m.getText()));

assertTrue(hasEarlierAssistant);
```

Đoạn này cần nằm trong test đã điều phối chính xác hai lượt không dùng tool; đừng copy standalone mà chưa tạo `model` hoặc chưa chạy lượt B. Khi provider tự nối state ở server bằng ID riêng, ý nghĩa kiểm tra prompt có thể khác; ở đây đang dùng `MessageChatMemoryAdvisor`, tức **lịch sử do ứng dụng đưa vào prompt**.

## 13. Lưu ý với `VectorStoreChatMemoryAdvisor`

`VectorStoreChatMemoryAdvisor` lưu thông điệp văn bản user/assistant vào Vector Store và truy hồi theo ngữ nghĩa. Nó **không** dùng cùng repository với `MessageWindowChatMemory`, nên test cần kiểm tra bằng API `VectorStore` hoặc metadata/document ID phù hợp. Đường streaming cũng cần đợi các kết quả được tổng hợp và các ghi có hợp đồng cụ thể.

Không lấy một kết quả similaritySearch và gọi đó là bằng chứng assistant text vừa lưu:
- Truy hồi chỉ trả **những document gần nghĩa**, có thể không chọn bản ghi vừa lưu.
- `topK`/threshold/filter có thể làm tài liệu không xuất hiện.
- Vector Store có thể có độ trễ cập nhật index.
- Cần phân biệt **ghi thành công** với **retrieval có chọn đúng**.

Với yêu cầu “assistant reply đã được persist”, nên dùng document ID ổn định hoặc truy vấn được kiểm soát để xác nhận trực tiếp, thay vì xem câu trả lời LLM. Phải kiểm tra quyền tenant/người dùng trước mọi truy xuất.

## 14. Quyền riêng tư, chi phí và phản hồi bị cắt

### 14.1. Reactive complete không bảo đảm câu trả lời “đủ ý”

Một stream có thể phát `onComplete` đúng chuẩn nhưng model trả lời ngắn vì `maxOutputTokens`, kết thúc với finish reason `TRUNCATED` hoặc bị filter. Do đó:
- **Transport completed:** không còn event mới từ publisher;
- **Assistant message persisted:** đã có dữ liệu được ghi trong memory;
- **Answer semantically complete:** câu trả lời đầy đủ và hợp lệ theo nhiệm vụ.

Đây là **ba tiêu chí khác nhau**. Đường `stream().chatResponse()` cho phép quan sát metadata/finish reason nếu provider hỗ trợ; không mặc định mọi chunk đều có metadata cuối.

### 14.2. Token và timeouts

Một lần streaming có thể phát hàng trăm chunk nhưng chỉ có một request model, hoặc có nhiều model rounds khi tool calling. Không coi số chunks là số token hoặc số calls.

Theo dõi thời gian tới chunk đầu, thời gian tới complete, lỗi/cancel, số model/tool calls, token usage cuối và độ trễ ghi memory. Đặt timeout đồng bộ với chính sách nghiệp vụ; một timeout nhỏ có thể khiến nhiều lượt bị cancel ngay trước khi assistant được persist.

### 14.3. Không lưu bí mật trong log streaming

Không log tất cả chunks, prompt đầy đủ, `conversationId` thật hay thông tin riêng tư vào log chung. Metrics nên ghi trạng thái, độ trễ, loại lỗi và correlation ID được cấp quyền. Memory repository/Vector Store phải được cô lập theo tenant; context của Advisor không tự cấp quyền truy cập.

### 14.4. “Chỉ có response, không có memory” có thể là đúng chính sách

Nếu ứng dụng chủ động tắt memory cho một lượt, dùng `MessageFilter` loại assistant rỗng trong Session Memory hoặc người dùng yêu cầu chế độ không lưu, thì stream hoàn tất nhưng assistant không hiện trong kho là hành vi **mong đợi**. Kiểm thử phải dùng đúng cấu hình và hợp đồng lưu dữ liệu, không áp một kỳ vọng chung lên mọi sản phẩm.

## 15. Ma trận kiểm thử đề xuất

| Kịch bản | Điều khiển trong test | Kết quả cần xác minh |
| --- | --- | --- |
| Cold Flux | Chỉ tạo `Flux`, không subscribe | Chưa coi là một lượt đã hoàn thành |
| Normal completion | Fake model phát 2 chunk rồi `onComplete` | Ghép đúng text; repository có user + assistant đầy đủ |
| Lượt kế tiếp cùng ID | Dùng model giả capture prompt | Prompt nạp assistant ở lượt trước |
| Lượt kế tiếp khác ID | Gọi ID mới | Không lẫn memory |
| Provider báo lỗi | Chunk rồi `onError` | Không đánh dấu lượt hoàn chỉnh |
| Subscriber cancel | Dùng `thenCancel` sau khi nhận chunk | Không khẳng định persisted final assistant |
| `take(2)` | Giới hạn downstream | Completion ở nhánh take không chứng minh upstream hoàn tất |
| Timeout + fallback | Dùng `timeout/onErrorResume` | Phân biệt fallback UI với model reply được lưu |
| Streaming không có message text | Fake output empty / tool result | Kiểm tra filter và loại message hợp lệ |
| Model finish reason bị cắt | Metadata `TRUNCATED` | Có thể persist text nhưng không chấm “đã trả lời đủ” |
| Kho memory khác | Wiring sai bean repo | Test đọc kho thật sự mà Advisor dùng |
| JDBC persistence | Read from independent connection/instance | Xác minh sau commit/restart |
| Session Memory có tool | Tool rounds + final response | Kiểm tra event log/role, không đếm đúng 2 |
| Session async compaction | Bật `asyncCompaction(true)` | Đối soát events và view riêng |
| VectorStore semantic memory | Thử retrieval và document ID | Phân biệt insert với similarity hit |
| Hai request cùng conversation | Chạy song song có kiểm soát | Không lost update/interleaved session |
| Quyền giữa tenants | Principal B thử ID của A | Bị chặn trước khi vào Advisor |
| Retry cùng request ID | Gửi yêu cầu lặp | Không sinh side effect/ghi memory trùng ngoài ý muốn |

## 16. Bài thực hành

### Bài tập A — Chứng minh lưu khi `onComplete`

Dùng `MessageWindowChatMemory` với `maxMessages(10)` và `MessageChatMemoryAdvisor`. Dùng Chat Model giả phát ba chunk `"Tôi "`, `"thích "` và `"Java."`, sau đó hoàn tất bình thường. Tạo `StepVerifier` kiểm tra chuỗi ghép `"Tôi thích Java."`; đọc lại `chatMemory.get(id)` và xác nhận đúng một `UserMessage`, một `AssistantMessage` có **nội dung đầy đủ**.

### Bài tập B — Lỗi sau một chunk

Cho model phát `"Tôi "` rồi `onError`. So sánh trạng thái memory với bài A. Giải thích vì sao user message vẫn có thể tồn tại và vì sao không thể coi `"Tôi "` là phản hồi cuối.

### Bài tập C — Hủy sau 2 chunks

Dùng model có độ trễ giữa các phần, `StepVerifier` nhận hai chunk rồi hủy. Ghi lại `SignalType.CANCEL`; kiểm tra memory và transcript UI riêng theo policy. Không thay cancellation bằng `take(2).doOnComplete(...)` rồi gọi nó là “model completed”.

### Bài tập D — Session Memory mới

Dùng `DefaultSessionService` với `InMemorySessionRepository`, tích hợp `SessionAdvisors`, chạy một lượt streaming bình thường. Sau khi verify complete, gọi `sessionService.getMessages(id)` và `getActiveMessages(id)`; giải thích nếu hai danh sách khác nhau khi có compaction/filter. Với bài thử không có tool, kiểm tra các message user/assistant mà chính sách lưu cho phép.

### Bài tập E — JDBC và mất kết nối SSE

Đổi repository sang JDBC trong môi trường test. Client SSE bắt đầu nhận câu trả lời rồi đóng kết nối. Đối soát trạng thái turn và memory qua một kết nối DB mới. Thiết kế cơ chế `requestId` để client hỏi lại trạng thái thay vì gọi model hai lần và trả chi phí/side effect trùng.

### Câu hỏi tự kiểm tra

**1. Chỉ tạo `Flux<String>` đã chứng minh memory được lưu chưa?** Chưa. Cần subscription và xác minh kết quả.

**2. `onNext` có nghĩa assistant message đã hoàn chỉnh không?** Không, đó chỉ là một phần phản hồi.

**3. Vì sao sau `verifyComplete` vẫn đọc repository?** Vì test cần chứng minh **persistence**, không chỉ terminal signal của publisher.

**4. `MessageChatMemoryAdvisor` ghi user trước hay sau khi model phát xong?** Ở bước `before(...)`, trước khi stream phản hồi hoàn tất.

**5. Advisor ghi assistant ở lúc nào trong happy path streaming?** Khi các chunks được tổng hợp thành response sau kết thúc bình thường, rồi logic `after(...)` ghi vào memory.

**6. `take(3)` có thể khiến nhánh downstream `onComplete` dù model chưa sinh xong không?** Có; `take` thường cancel nguồn sau khi nhận đủ 3 phần.

**7. `doFinally(CANCEL)` có tương đương `doOnComplete` không?** Không. Hủy không phải hoàn thành bình thường của upstream.

**8. Session Memory compaction có xóa event log gốc không?** Không; compaction chỉnh active view bằng boundary event, không xóa event gốc.

**9. Stream đã complete có bảo đảm nội dung không bị `TRUNCATED` không?** Không; cần xem finish reason/metadata và tiêu chí nghiệp vụ.

**10. Có nên dùng nhiều subscription cho cùng một Flux model để vừa log vừa gửi SSE không?** Không nên mặc định; có thể kích hoạt nhiều model calls và ghi memory trùng.

## 17. Tài liệu tham khảo

- [Spring AI Reference — Advisors API: StreamAdvisor và ChatClientMessageAggregator](https://docs.spring.io/spring-ai/reference/api/advisors.html)
- [Spring AI Reference — ChatClient: streaming responses và các kiểu kết quả](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI Reference — Chat Memory / MessageChatMemoryAdvisor](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI Reference — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Spring AI Reference — Session ChatClient Integration: Streaming and threads](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring AI Reference — Tool Calling và memory trong tool loop](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI Javadoc — ChatClientMessageAggregator](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/ChatClientMessageAggregator.html)
- [Spring AI Javadoc — ChatResponse](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/model/ChatResponse.html)
- [Reactor Reference — Testing with StepVerifier](https://projectreactor.io/docs/core/release/reference/testing.html)
- [Project Reactor — doFinally and SignalType](https://projectreactor.io/docs/core/release/reference/coreFeatures/side-effect.html)

> **Ghi nhớ:** Trong streaming, **user message có thể được lưu trước khi model trả lời**, còn **assistant message cần được tổng hợp từ các chunks và ghi khi luồng kết thúc bình thường**. Muốn nói “bộ nhớ đã lưu đúng”, hãy xác nhận **terminal signal, nội dung assistant đầy đủ và trạng thái repository/session sau khi stream kết thúc**. `onNext`, `take(n)`, SSE đã hiển thị chữ hay một log `doOnComplete` riêng lẻ đều không đủ chứng minh toàn bộ điều đó.
