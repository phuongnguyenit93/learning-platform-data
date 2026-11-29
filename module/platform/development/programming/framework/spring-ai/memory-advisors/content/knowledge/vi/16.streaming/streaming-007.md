# Tránh gọi repository chặn luồng trên luồng xử lý phản ứng trong Spring AI Streaming

## 1. Vấn đề thực tế: streaming token vẫn có thể bị nghẽn vì bộ nhớ

Một ứng dụng Spring WebFlux trả lời câu hỏi bằng `ChatClient.stream().content()`. Trình duyệt nhận từng đoạn văn bản liên tục qua Server-Sent Events (SSE). Nhóm phát triển bổ sung bộ nhớ hội thoại bằng `ChatMemory` và một repository JDBC để nhớ thông tin sau khi ứng dụng restart.

Ban đầu chatbot hoạt động bình thường. Khi nhiều người dùng gửi câu hỏi cùng lúc, các kết nối SSE chậm bất thường, request khác cũng tăng độ trễ. Quan sát thread cho thấy một số luồng xử lý reactive đang chờ kết nối database.

Vấn đề không nằm ở việc “streaming không hỗ trợ memory”. Nó nằm ở chỗ **một lời gọi truy xuất bộ nhớ đồng bộ có thể giữ luồng Reactor đang phải phục vụ nhiều kết nối**.

Ví dụ kiểu mã cần tránh:

```java
Flux<String> reply(String conversationId, String question) {
    // NGUY HIỂM trong endpoint WebFlux nếu backend memory dùng I/O đồng bộ:
    List<Message> history = chatMemory.get(conversationId);

    // Mã mới trả Flux, nhưng thao tác đọc phía trên đã chặn caller.
    return callModelWithHistory(history, question);
}
```

Ngược lại, một Advisor **tích hợp sẵn** của Spring AI có thể đã thực hiện việc chuyển scheduler thích hợp cho nhánh streaming. Vì vậy không nên sửa dựa trên giả định “cứ có `ChatMemoryRepository` là chắc chắn block event loop”. Cần phân biệt **API lưu trữ đồng bộ**, **vị trí gọi**, **scheduler của Advisor** và **luồng thực tế thực thi**.

Bài thuộc chương **Streaming** của module **SPRING_AI_MEMORY_ADVISORS**. Module học quản lý ngữ cảnh hội thoại trong Spring AI bằng `ChatMemory`, `ChatMemoryRepository`, Memory Advisor gắn với `ChatClient`, giới hạn cửa sổ ngữ cảnh, truy hồi ngữ nghĩa qua Vector Store, đồng thời kiểm soát quyền riêng tư, chi phí và tính nhất quán.

**Mục tiêu bài:** nhận diện và loại bỏ việc gọi repository chặn luồng **trực tiếp trên luồng xử lý phản ứng**, mà vẫn giữ đúng vai trò message, vòng đời lưu phản hồi và hành vi streaming.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt reactive publisher với thao tác I/O thực sự không chặn.
2. Xác định những vị trí đọc/ghi `ChatMemory` có nguy cơ chặn luồng.
3. Kiểm tra scheduler của Memory Advisor tích hợp sẵn trên phiên bản Spring AI đang dùng.
4. Dùng `Mono.fromCallable(...)` hoặc `Mono.fromRunnable(...)` kết hợp `Schedulers.boundedElastic()` để cô lập thao tác đồng bộ do ứng dụng tự viết.
5. Hiểu khác biệt `subscribeOn` và `publishOn`, đặc biệt khi xây một `Flux` nhiều bước.
6. Thiết kế chính sách ghi memory khi stream hoàn tất, bị hủy, lỗi hoặc retry.
7. Kiểm thử thread, độ trễ, backpressure, tính nhất quán và phân quyền theo `conversationId`.

## 2. Reactor “không chặn” nghĩa là gì?

WebFlux và Project Reactor dùng các kiểu `Mono<T>` hoặc `Flux<T>` để mô tả luồng dữ liệu bất đồng bộ. Với một mô hình xử lý dựa trên event loop, một nhóm nhỏ thread có thể phục vụ nhiều kết nối trong lúc chờ I/O mạng.

Khi một thread event loop phải đợi một truy vấn JDBC hoặc một lời gọi HTTP đồng bộ, nó không thể tiếp tục xử lý các sự kiện khác trong khoảng chờ đó. Hậu quả có thể là latency tăng cho cả những request không liên quan.

```mermaid
flowchart TD
    R[Request WebFlux / SSE] --> E[Reactor event-loop]
    E --> A[Chuẩn bị prompt]
    A --> B{Đọc memory bằng cách nào?}
    B -->|Gọi JDBC đồng bộ ngay trên event-loop| X[Thread chờ DB]
    X --> Y[Giảm khả năng phục vụ request khác]
    B -->|Offload thao tác đồng bộ| W[boundedElastic worker]
    W --> DB[(ChatMemoryRepository)]
    DB --> W
    W --> N[Tiếp tục reactive pipeline]
    N --> M[ChatModel streaming]
    M --> S[SSE đến client]
```

### Lưu ý về bản chất của các kiểu Reactor

Chỉ vì một phương thức trả `Mono` hay `Flux` **không đủ** để kết luận nó không chặn.

Ví dụ:

```java
Mono<List<Message>> historyMono = Mono.just(chatMemory.get(id));
```

`chatMemory.get(id)` được **thực thi ngay** để tạo đối số cho `Mono.just(...)`. Nếu thao tác này chạm JDBC đồng bộ, thread gọi phương thức vẫn bị chặn trước khi `Mono` được tạo.

Tương tự, bên trong `map(...)` hoặc `doOnNext(...)`, gọi trực tiếp `repository.save(...)` vẫn là lời gọi đồng bộ; không phải cứ nằm trong một operator Reactor là tự trở nên bất đồng bộ.

## 3. ChatClient streaming và repository là hai loại công việc khác nhau

Trong Spring AI, `ChatClient` cung cấp đường gọi streaming thường gặp:

```java
Flux<String> output = chatClient.prompt()
        .user("Giải thích sự khác nhau giữa ChatMemory và Vector Store.")
        .stream()
        .content();
```

`Flux<String>` cung cấp các đoạn text trong quá trình model sinh phản hồi, khi nhà cung cấp và model hỗ trợ streaming. Đây không phải một `String` hoàn chỉnh ngay lập tức.

Trong khi đó, API `ChatMemory` legacy có các thao tác dạng đồng bộ:

```java
List<Message> history = chatMemory.get(conversationId);
chatMemory.add(conversationId, messages);
chatMemory.clear(conversationId);
```

Backend của `ChatMemoryRepository` có thể là in-memory hoặc cơ sở dữ liệu dùng driver đồng bộ. Các method `get`/`add` trong giao diện trên **không trả publisher** và không tự biểu đạt thời điểm hoàn tất bất đồng bộ cho Reactor.

| Thành phần | Hình thức API thường gặp | Vị trí cần chú ý |
| --- | --- | --- |
| `ChatClient.stream().content()` | `Flux<String>` | Provider streaming, subscription, cancel |
| `ChatMemory.get(id)` | `List<Message>` | Có thể đọc database đồng bộ |
| `ChatMemory.add(id, messages)` | `void` | Có thể đọc/ghi/evict và lưu đồng bộ |
| `ChatMemoryRepository` JDBC hoặc adapter sync | Method đồng bộ | I/O blocking, connection pool |
| `VectorStore.similaritySearch(...)` ở implementation sync | Danh sách document | Cũng có thể chặn khi truy vấn mạng/database |
| `MessageChatMemoryAdvisor` | `CallAdvisor`/`StreamAdvisor` | Cần kiểm tra scheduler nhánh streaming |
| Custom `StreamAdvisor` | `Flux<ChatClientResponse>` | Không gọi blocking I/O trực tiếp trong `map/doOnNext` |

**Phân biệt:** API đồng bộ là dấu hiệu cần kiểm tra, nhưng một Advisor có thể bao bọc lời gọi đó trong scheduler thích hợp. Nơi thread chạy quan trọng hơn tên của repository.

## 4. Đọc bộ nhớ có thể chặn ở đâu?

Một lượt streaming có các thời điểm cần dùng memory:

```mermaid
sequenceDiagram
    autonumber
    participant B as WebFlux/SSE
    participant A as Memory Advisor
    participant R as ChatMemoryRepository
    participant L as ChatModel
    B->>A: Request kèm conversationId
    A->>R: Đọc lịch sử theo ID
    R-->>A: User/Assistant messages
    A->>L: Prompt gồm history + question
    loop Streaming
        L-->>A: Chunk tiếp theo
        A-->>B: Chuyển chunk cho client
    end
    Note over A,R: Sau hoàn tất, policy có thể ghi phản hồi
    A->>R: Cập nhật memory theo chính sách
    R-->>A: Thành công hoặc lỗi
```

Trong vòng đời này, ba điểm cần soi:

1. **Trước khi model chạy:** đọc history để xây prompt. Nếu repository chậm, người dùng chưa nhận token đầu tiên.
2. **Trong khi stream phát tín hiệu:** một custom Advisor có thể gọi repository cho mỗi chunk. Đây là thiết kế thường không hiệu quả và nguy hiểm.
3. **Sau khi stream hoàn tất hoặc thay đổi trạng thái:** ghi user/assistant message hoặc trạng thái lượt. Nếu ghi đồng bộ trong callback của streaming thread, có thể giữ thread phục vụ tín hiệu.

Ngoài ra, việc **kiểm tra ownership** của `conversationId`, ghi audit log, truy hồi Vector Store hoặc gọi tool cũng có thể dùng các dịch vụ đồng bộ. Không nên chỉ offload mỗi `ChatMemory.get(...)` rồi quên các thao tác I/O khác.

## 5. Đừng kết luận Advisor tích hợp sẵn luôn chặn event loop

Tài liệu chính thức Spring AI mô tả các Advisor tích hợp thực hiện nhánh streaming theo hướng reactive và sử dụng một `Scheduler` có thể cấu hình từ builder; nhiều API Advisor có phương thức `scheduler(Scheduler)`.

Ví dụ ở dòng `MessageChatMemoryAdvisor` có hỗ trợ builder:

```java
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import reactor.core.scheduler.Schedulers;

MessageChatMemoryAdvisor memoryAdvisor =
        MessageChatMemoryAdvisor.builder(chatMemory)
                .scheduler(Schedulers.boundedElastic())
                .build();
```

Với `ChatMemory` có repository JDBC đồng bộ, một scheduler phù hợp giúp các bước blocking của nhánh streaming không phải thực hiện ngay trên event loop. **Không có nghĩa rằng mọi custom callback của bạn cũng được chuyển thread tự động.**

### Phải kiểm tra phiên bản

- `MessageChatMemoryAdvisor.Builder.scheduler(...)` có trong Javadoc của những dòng hỗ trợ; đối chiếu BOM và JAR thực sự.
- Scheduler mặc định của Advisor có thể đã phù hợp. Không thêm scheduler riêng chỉ vì một hướng dẫn chung.
- Từ Spring AI 2.1, `ChatMemory` và `MessageChatMemoryAdvisor` legacy được đánh dấu deprecated; Session Memory cung cấp hướng thay thế. Tài liệu Session Advisor cũng mô tả việc thực thi đọc/ghi trên Scheduler cho streaming.
- `.call()` và `.stream()` là hai nhánh thực thi khác nhau. Một cấu hình an toàn cho stream không tự chứng minh lời gọi đồng bộ trong một endpoint WebFlux sẽ không block.

**Thứ tự kiểm tra nên là:** dùng API có sẵn phù hợp phiên bản → xem scheduler đang được Advisor dùng → quan sát thread thực tế → chỉ tùy biến khi đã xác định điểm blocking.

### Ví dụ ChatClient dùng Memory Advisor

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import reactor.core.scheduler.Schedulers;

@Configuration
class StreamingMemoryConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();
    }

    @Bean
    ChatClient streamingChatClient(
            ChatClient.Builder builder,
            ChatMemory memory) {

        var advisor = MessageChatMemoryAdvisor.builder(memory)
                .scheduler(Schedulers.boundedElastic())
                .build();

        return builder
                .defaultSystem("Bạn là trợ lý học Spring AI, trả lời tiếng Việt.")
                .defaultAdvisors(advisor)
                .build();
    }
}
```

Ví dụ theo nhóm API `ChatMemory` legacy. Spring AI có thể đã auto-configure `ChatMemory`; cần tránh bean trùng. Khi dự án dùng Session Memory hoặc phiên bản khác, tên class/builder có thể thay đổi.

## 6. Cách gọi sai: chặn trước khi trả Flux

```java
import reactor.core.publisher.Flux;

Flux<String> streamBad(String id, String question) {
    List<Message> history = chatMemory.get(id); // Gọi ngay trên thread hiện tại.
    List<Message> messages = new ArrayList<>(history);
    messages.add(new UserMessage(question));
    return chatClientWithoutMemoryAdvisor
            .prompt(new Prompt(messages))
            .stream()
            .content();
}
```

Đoạn code dùng API tạo prompt hợp lệ nhưng **vẫn đọc repository sai vị trí**. Trong phần thực hành phía sau, ta sẽ đưa `chatMemory.get(...)` vào `Mono.fromCallable(...)` để loại bỏ thao tác blocking trên luồng gọi.

Vấn đề cốt lõi: `chatMemory.get(id)` chạy **trước** khi Reactor có cơ hội lên lịch subscription. Kể cả sau đó bạn viết:

```java
return streamBad(id, question)
        .subscribeOn(Schedulers.boundedElastic());
```

thì `streamBad(...)` đã chạy phần đọc memory trước khi `subscribeOn(...)` được gắn. Bởi vậy không thể sửa bằng cách thêm `subscribeOn` ở một vị trí tùy ý sau một thao tác blocking đã thực thi.

## 7. Cách đúng: bao bọc từng thao tác blocking trong Mono lười

Project Reactor khuyến nghị một mẫu rõ ràng khi tích hợp API đồng bộ:

```java
import java.util.List;
import org.springframework.ai.chat.messages.Message;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<List<Message>> historyMono =
        Mono.fromCallable(() -> chatMemory.get(conversationId))
                .subscribeOn(Schedulers.boundedElastic());
```

Điều gì diễn ra?

1. `Mono.fromCallable(...)` nhận lambda, **không gọi repository ngay lúc khai báo**.
2. Khi có subscription, `subscribeOn(Schedulers.boundedElastic())` đưa công việc nguồn sang scheduler phù hợp với việc chờ I/O đồng bộ.
3. Sau khi `get(...)` trả danh sách, phần reactive tiếp theo nhận history.
4. Nếu read lỗi, `Mono` phát tín hiệu `onError` thay vì che giấu lỗi.

**Mẫu này đúng cho chỗ đọc.** Nó không tự bảo đảm các thao tác ghi ở cuối stream cũng đã được offload; ghi phải được xử lý riêng.

### Ghi memory dưới dạng Mono<Void>

```java
import java.util.List;
import org.springframework.ai.chat.messages.Message;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Void> saveMessages(String id, List<Message> messages) {
    return Mono.fromRunnable(() -> chatMemory.add(id, messages))
            .subscribeOn(Schedulers.boundedElastic())
            .then();
}
```

`Mono.fromRunnable` dùng cho công việc đồng bộ không trả kết quả. Trong pipeline, **phải compose/chain publisher này** để nó được thực thi:

```java
return saveMessages(id, messages)
        .thenReturn("Đã lưu");
```

Không nên gọi `saveMessages(...)` rồi bỏ Mono không được subscribe, vì khi đó công việc có thể không chạy. Đồng thời không tự `subscribe()` bên trong business service để “đẩy ghi sang nền”: làm vậy tách lỗi và vòng đời commit khỏi request.

## 8. subscribeOn và publishOn: giống tên nhưng không thay nhau được

| Operator | Chức năng điển hình | Dùng cho repository đồng bộ thế nào? |
| --- | --- | --- |
| `subscribeOn(scheduler)` | Chọn scheduler cho subscription của chuỗi upstream | Đặt sát `Mono.fromCallable`/`fromRunnable` bọc I/O |
| `publishOn(scheduler)` | Chuyển nơi chạy tín hiệu của các operator downstream | Có thể hữu ích cho xử lý downstream, nhưng không tự chuyển blocking đã xảy ra ở upstream |
| `flatMap(...)` | Ghép publisher bất đồng bộ | Chỉ an toàn nếu blocking call bên trong được bao bọc đúng |
| `map(...)` | Biến đổi dữ liệu đồng bộ | Không trực tiếp gọi repository chậm trong mapper |
| `doOnNext(...)` | Side-effect quan sát tín hiệu | Không phải cơ chế ghi database đáng tin hoặc tự offload |
| `doFinally(...)` | Quan sát COMPLETE/ERROR/CANCEL | Không nên dùng cho thao tác I/O blocking trực tiếp |
| `then(...)`/`concatWith(...)` | Thiết lập thứ tự giữa các publisher | Phù hợp khi cần stream hoàn tất trước khi ghi |

### Ví dụ sai: blocking bên trong map

```java
return questionMono.map(question -> {
    chatMemory.add(id, List.of(new UserMessage(question)));
    return question;
});
```

`map` sẽ chạy theo scheduler của tín hiệu tại vị trí đó. Nếu đó là event-loop thread, thao tác JDBC sẽ chặn nó.

### Cách có kiểm soát

```java
return questionMono.flatMap(question ->
        Mono.fromRunnable(() ->
                        chatMemory.add(id, List.of(new UserMessage(question))))
                .subscribeOn(Schedulers.boundedElastic())
                .thenReturn(question)
);
```

Cách này vẫn chưa quyết định **nên lưu user message trước khi model trả lời hay không**; đó là lựa chọn về tính nhất quán, không phải vấn đề scheduler. Ví dụ chỉ minh họa cách tách blocking I/O khỏi signal thread.

### Không chuyển toàn bộ stream sang boundedElastic một cách mù quáng

`flux.publishOn(Schedulers.boundedElastic())` ở đầu pipeline có thể chuyển cả khâu xử lý token sang worker, thêm chi phí scheduling và **không chắc** bao phủ chỗ read đã xảy ra trước đó. Tốt hơn là xác định chính xác vị trí I/O đồng bộ và bọc nó bằng một publisher riêng.

## 9. Thiết kế hai lựa chọn: Advisor sẵn có hoặc tự điều phối

Có hai hướng kiến trúc hợp lệ nhưng khác trách nhiệm.

### Hướng A — tiếp tục dùng Memory Advisor

```text
WebFlux endpoint
  -> ChatClient.stream()
      -> Memory Advisor (scheduler phù hợp)
          -> ChatMemory / repository đồng bộ
          -> ChatModel streaming
          -> Memory Advisor cập nhật khi đáp ứng điều kiện
  -> SSE client
```

Ưu điểm: ít code, theo hợp đồng Spring AI và xử lý những phần memory mà Advisor được thiết kế để quản lý.

Cần làm:

- Xác minh scheduler của Advisor ở đúng phiên bản.
- Không tự gọi `chatMemory.get` hoặc `add` thêm ở controller theo cách blocking.
- Không tự thêm history khi Advisor đã bổ sung.
- Kiểm tra behavior khi stream complete/cancel/error và khi tool calls xảy ra.
- Quan sát thread tên `reactor-http-...`, `boundedElastic-...` hoặc thread pool khác trong test, không đoán theo tên class.

### Hướng B — tự điều phối đọc, stream và ghi

```text
Authorized request
  -> Mono.fromCallable(memory.get) trên boundedElastic
  -> Dựng Prompt từ history + current UserMessage
  -> ChatClient KHÔNG gắn Memory Advisor
  -> Flux<String> model chunks
  -> Tích lũy text hợp lệ
  -> Mono.fromRunnable(memory.add) trên boundedElastic
  -> Complete stream
```

Hướng này phù hợp khi cần chính sách ghi riêng, nhất là dự án có thể phải giữ transcript đầy đủ, theo dõi trạng thái lượt hoặc kiểm soát cancel. Nhưng nó đòi hỏi ứng dụng chịu trách nhiệm **không ghi trùng**, **giữ role**, **không nhầm tool parts** và **xử lý concurrency**.

Không được trộn hai hướng bằng cách vừa để `MessageChatMemoryAdvisor` tự ghi, vừa tự `chatMemory.add` cùng cặp user/assistant.

## 10. Mã mẫu: streaming với repository đồng bộ được offload

Ví dụ sau dùng `ChatClient.prompt(Prompt)` và `ChatClient.stream().content()` để minh họa việc đọc/ghi đúng scheduler. Đây là đường **tự điều phối**: `ChatClient` được truyền vào **không có Memory Advisor mặc định**.

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Scheduler;
import reactor.core.scheduler.Schedulers;

class OffloadedMemoryStreamingService {

    private final ChatMemory chatMemory;
    private final ChatClient clientWithoutMemoryAdvisor;
    private final Scheduler blockingIoScheduler = Schedulers.boundedElastic();

    OffloadedMemoryStreamingService(
            ChatMemory chatMemory,
            ChatClient clientWithoutMemoryAdvisor) {
        this.chatMemory = chatMemory;
        this.clientWithoutMemoryAdvisor = clientWithoutMemoryAdvisor;
    }

    Flux<String> stream(String authorizedConversationId, String question) {
        if (authorizedConversationId == null
                || authorizedConversationId.isBlank()) {
            return Flux.error(
                    new IllegalArgumentException("conversationId is required"));
        }
        if (question == null || question.isBlank()) {
            return Flux.error(new IllegalArgumentException("question required"));
        }

        UserMessage current = new UserMessage(question);

        // Đọc history là I/O đồng bộ, chạy ở worker thích hợp.
        Mono<List<Message>> history =
                Mono.fromCallable(
                        () -> chatMemory.get(authorizedConversationId))
                        .subscribeOn(blockingIoScheduler);

        return history.flatMapMany(previous -> Flux.defer(() -> {
            List<Message> messages = new ArrayList<>();
            messages.add(new SystemMessage(
                    "Bạn là trợ lý học Spring AI. Trả lời bằng tiếng Việt."));
            messages.addAll(previous);
            messages.add(current); // Chỉ thêm câu hỏi hiện tại một lần.

            // Chỉ dành cho luồng text đơn giản một lần đăng ký.
            StringBuilder completedText = new StringBuilder();

            Flux<String> modelText = clientWithoutMemoryAdvisor
                    .prompt(new Prompt(messages))
                    .stream()
                    .content();

            Mono<Void> persistCompletedTurn =
                    Mono.fromRunnable(() -> chatMemory.add(
                            authorizedConversationId,
                            List.of(
                                    current,
                                    new AssistantMessage(completedText.toString())
                            )))
                            .subscribeOn(blockingIoScheduler)
                            .then();

            return modelText
                    .doOnNext(completedText::append)
                    // Chỉ ghi sau khi Flux từ model COMPLETE thành công.
                    .concatWith(persistCompletedTurn.thenMany(
                            Flux.<String>empty()));
        }));
    }
}
```

### Giải thích kỹ vòng đời

- `Mono.fromCallable(...)` trì hoãn `chatMemory.get` đến lúc subscribe và đưa nó sang `boundedElastic`.
- `Flux.defer(...)` tạo `StringBuilder` mới **cho mỗi subscription** và dựng Prompt từ history đã đọc.
- `ChatClient.prompt(new Prompt(messages))` tạo prompt có `SystemMessage`, history và đúng một `UserMessage` mới.
- `.stream().content()` gửi chunk dần cho client; `doOnNext` chỉ thêm văn bản vào buffer trong bộ nhớ JVM, **không gọi I/O chặn**.
- `concatWith(...)` đảm bảo đường persist chỉ được subscribe **sau khi modelText hoàn tất thành công**.
- `Mono.fromRunnable(...).subscribeOn(...)` chuyển thao tác `ChatMemory.add` ra khỏi thread đang phát token.
- Nếu model phát `onError` hoặc subscription bị hủy trước khi hoàn tất, nhánh `concatWith` thường **không chạy**, nên cặp message không được ghi bởi đường này.

**Cảnh báo:** đây là mẫu minh họa cho chat **text-only**, không phải giải pháp production đầy đủ. `StringBuilder` không thay thế một aggregator hiểu tool/media/reasoning parts; hãy dùng cơ chế tập hợp `ChatResponse` phù hợp khi cần lưu message giàu cấu trúc. Một request có thể đã đưa token tới client nhưng bị cancel trước commit; ứng dụng phải định nghĩa trạng thái và chính sách retry.

### Vì sao không tự subscribe trong service?

Không viết:

```java
chatMemoryWriteMono.subscribe(); // Fire-and-forget dễ mất lỗi và tách lifecycle.
return modelText;
```

Bởi vì lúc đó lỗi ghi có thể không đi vào kết quả request; việc ghi có thể tiếp tục sau khi user đã hủy, và khó đảm bảo thứ tự với lượt tiếp theo. Nếu cần ghi bất đồng bộ độc lập request, hãy sử dụng một cơ chế job/event/outbox thực sự có quản lý trạng thái và idempotency, không dùng `subscribe()` tùy tiện.

## 11. Ranh giới của mẫu code: streaming không đồng nghĩa ghi thành công

Mẫu trên phát token trước và chỉ ghi sau. Hãy phân biệt hai thứ:

- **Delivery:** người dùng có thể đã thấy nội dung phản hồi trên SSE.
- **Persistence:** repository đã chấp nhận và lưu cặp message theo chính sách.

Ví dụ:

```text
12:00:00.000  Model bắt đầu stream
12:00:00.800  Client thấy chunk "Bạn có thể dùng..."
12:00:01.400  Model hoàn tất
12:00:01.450  Ghi memory bắt đầu
12:00:02.100  JDBC timeout
```

Ở tình huống trên, client đã nhận câu trả lời, nhưng request có thể kết thúc bằng lỗi ghi sau các chunk. Lượt tiếp theo sẽ không có memory đầy đủ. Không được suy rằng “đã stream xong” đồng nghĩa “lưu bền vững thành công”.

### Khi cần cam kết mạnh hơn

Nếu sản phẩm yêu cầu **không báo hoàn tất trước khi ghi thành công**, có thể:

1. Gửi các chunk kèm trạng thái `IN_PROGRESS`.
2. Sau khi lưu thành công, phát một sự kiện ứng dụng `COMMITTED` hoặc `DONE`.
3. Nếu ghi thất bại, phát sự kiện `PERSISTENCE_FAILED`/kết thúc có kiểm soát.
4. Trên retry, dựa vào `requestId` và trạng thái lưu để tránh tạo câu trả lời trùng.

Đây là giao thức **tự xây**, không phải tên SSE event bắt buộc của Spring AI. Một khi HTTP response headers/SSE stream đã bắt đầu, không thể tùy ý đổi HTTP status của toàn request sang 500 như một response đồng bộ chưa gửi dữ liệu.

### Lựa chọn khác: chỉ trả sau commit

Nếu phải chắc chắn commit trước khi bất kỳ câu trả lời nào xuất hiện, ứng dụng có thể buffer toàn bộ output, ghi repository rồi mới gửi dữ liệu cho client. Cách này **đánh đổi khả năng streaming thực sự** lấy tính nhất quán mạnh hơn về thứ tự công bố và lưu trữ. Không nên gọi mô hình buffer-to-completion như thế là trải nghiệm streaming token.

## 12. Cancellation và lỗi: đừng lưu partial response như hoàn chỉnh

Các tín hiệu quan trọng của Reactor:

| Tín hiệu | Ý nghĩa | Chính sách memory gợi ý |
| --- | --- | --- |
| `onNext(chunk)` | Một chunk mới | Buffer/hiển thị, không ghi DB mỗi chunk |
| `onComplete` | Publisher hoàn tất | Có thể tiến hành persist completed turn |
| `onError` | Luồng thất bại | Ghi lỗi ở audit/event store, quyết định có giữ user input không |
| `cancel` | Subscriber ngừng nhận dữ liệu | Quyết định rõ việc giữ partial, hủy model, retry |
| `doFinally(signalType)` | Quan sát kết thúc gồm cancel/error/complete | Logging/metrics nhẹ; không làm I/O blocking trực tiếp |

**Điểm tinh tế:** `onComplete` của `.stream().content()` chỉ có nghĩa Flux đã hoàn tất theo contract của publisher. Nếu provider kết thúc vì **truncated/filtered/tool call**, nghiệp vụ có thể không coi đó là câu trả lời đầy đủ. Khi cần phân biệt finish reason hoặc usage, hãy dùng đường `.stream().chatResponse()`/loại response có metadata, theo API phiên bản, thay vì chỉ nối `String` chunks.

### Có nên lưu text khi client hủy?

Không có một chính sách phổ quát:

- **Không lưu:** tránh lịch sử chứa câu trả lời dở dang; nhưng người dùng có thể đã đọc một phần mà lần sau model không biết.
- **Lưu partial có đánh dấu:** phù hợp với transcript/audit riêng, không nên giả làm `AssistantMessage` hoàn chỉnh trong ChatMemory.
- **Tiếp tục công việc phía server và commit:** chỉ khi kiến trúc cho phép và nghiệp vụ thực sự cần, với khả năng chống trùng/cost control.

Nếu cần lưu trạng thái sau cancel nhưng subscriber đã hủy, không dựa vào `concatWith` sẽ chạy. Phải có cơ chế lưu bền vững độc lập request, được thiết kế có chủ đích.

## 13. Vì sao không ghi một message cho mỗi token?

Một ví dụ phản mẫu:

```java
return modelText.doOnNext(chunk ->
        chatMemory.add(id, List.of(new AssistantMessage(chunk))));
```

Nó có thể gây:

1. **Blocking I/O trên signal thread** mỗi lần nhận chunk.
2. Hàng trăm hoặc hàng nghìn lệnh ghi cho một câu trả lời.
3. Lịch sử chứa nhiều `AssistantMessage` rời rạc, không phải một lượt hoàn chỉnh.
4. `MessageWindowChatMemory` có thể evict dữ liệu không mong muốn khi liên tục nhận chunks.
5. Khi stream lỗi giữa chừng, memory chứa nội dung partial không có trạng thái.
6. Nếu provider phát lại một chunk hoặc client retry, repository có thể chứa trùng.
7. Rủi ro contention lớn khi nhiều cuộc hội thoại đang streaming.

**Thực hành đúng:** tập hợp kết quả theo **lượt hoàn chỉnh** và ghi ở thời điểm đã định nghĩa rõ, hoặc dùng API Session/Advisor có sẵn giúp quản lý lifecycle. Với response có tool calls/media, cần aggregator hiểu cấu trúc message chứ không chỉ ghép text.

## 14. Custom StreamAdvisor: chỗ nào phải đưa việc blocking ra scheduler?

Trong Spring AI, `StreamAdvisor` có nhánh `adviseStream(...)` và `StreamAdvisorChain.nextStream(...)`. Một Advisor tự viết có thể muốn đọc thêm dữ liệu nghiệp vụ trước khi model chạy:

```java
// Pseudocode mô tả CẤU TRÚC, không cố định constructor/API mọi version.
Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request,
        StreamAdvisorChain chain) {

    return Mono.fromCallable(() -> blockingDataSource.read(request))
            .subscribeOn(Schedulers.boundedElastic())
            .flatMapMany(data -> {
                ChatClientRequest enriched = enrich(request, data);
                return chain.nextStream(enriched);
            });
}
```

`blockingDataSource` và `enrich` là thành phần **do ứng dụng tự xây**. Cần kiểm tra chữ ký `StreamAdvisor` và kiểu request/response theo version. Mục đích là minh họa **nguồn đồng bộ được trì hoãn và offload**, còn chuỗi streaming vẫn được compose bằng Reactor.

### Ví dụ anti-pattern trong Advisor

```java
return chain.nextStream(request)
        .map(response -> {
            jdbcRepository.save(entity); // Không được bảo đảm an toàn trên signal thread.
            return response;
        });
```

Nếu phải ghi dữ liệu dựa trên response, hãy chuyển sang một luồng ghi có quản lý thứ tự và scheduler, **không** chỉ gắn `publishOn` ở đâu đó mà không kiểm tra thread đang thực thi.

### Thêm guard ở đâu?

Nếu một authorization check dùng database đồng bộ, nó cũng phải offload khi chạy bên trong reactive pipeline. Nhưng điều quan trọng hơn là check **trước khi truy xuất memory của conversation**; không được chỉ chuyển lịch sử sang `boundedElastic` rồi đọc dữ liệu trái quyền trên một thread khác.

## 15. Spring WebFlux controller: trả publisher, không tự block hoặc subscribe

Một endpoint SSE đơn giản:

```java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
class StreamingController {

    private final OffloadedMemoryStreamingService service;

    StreamingController(OffloadedMemoryStreamingService service) {
        this.service = service;
    }

    @GetMapping(value = "/api/chat/stream",
                produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    Flux<String> stream(@RequestParam String conversationId,
                        @RequestParam String question) {

        // MINH HỌA: production phải xác thực, kiểm tra ownership và
        // nên dùng POST cho nội dung câu hỏi nhạy cảm/truy vấn dài.
        return service.stream(conversationId, question);
    }
}
```

`GetMapping` dùng cho minh họa luồng SSE nhanh; nó **không phải thiết kế production được khuyến nghị cho dữ liệu chat nhạy cảm** vì query string có thể vào URL logs/cache. Khi triển khai thật, dùng một route phù hợp, xác thực và phân quyền trước service; nếu bước authorization dùng database sync trong WebFlux, bản thân nó cũng phải được thiết kế reactive hoặc offload.

**Không viết:**

```java
String text = service.stream(id, question)
        .collectList()
        .block()  // Chặn luồng nhận request; phá lợi ích streaming.
        .toString();
```

Cũng không viết:

```java
service.stream(id, question).subscribe(System.out::println);
return Flux.empty();
```

Framework phải sở hữu subscription và vòng đời response. Tự subscribe trong controller tạo một công việc tách khỏi kết nối client, làm mất backpressure/cancellation và khó quản lý lỗi.

## 16. Đọc/ghi nhiều lần: batching, boundedElastic và tải cao

`Schedulers.boundedElastic()` hữu ích để thích ứng với thư viện blocking nhưng **không làm JDBC thành driver non-blocking**. Mỗi truy vấn còn chờ vẫn dùng một thread trong thời gian đó.

### Khi lưu lượng tăng

| Triệu chứng | Điều có thể xảy ra |
| --- | --- |
| Nhiều request cùng lúc | Nhiều công việc chờ I/O trong boundedElastic |
| Connection pool nhỏ | Worker chờ lấy connection, tăng latency |
| Database chậm | Queue tăng, time-to-first-token kéo dài |
| Mỗi token ghi một lần | Số công việc/số ghi tăng đột biến |
| Mỗi request tạo scheduler riêng | Tốn thread, memory và khó kiểm soát tài nguyên |
| Quên giới hạn số hội thoại đồng thời | Cạn thread/connection hoặc backlog lớn |

Nên sử dụng scheduler được chia sẻ hoặc **một scheduler chuyên biệt có giới hạn** khi cần cô lập tải, có kế hoạch đóng tài nguyên đúng vòng đời ứng dụng. Không tạo `Schedulers.newBoundedElastic(...)` mới cho từng message hoặc từng subscription.

Nếu throughput lớn và hệ thống đã có driver **reactive thật sự**, cân nhắc xây tầng lưu trữ reactive phù hợp. Tuy vậy, nếu vẫn đi qua giao diện `ChatMemoryRepository` đồng bộ, việc thay backend bên dưới **không tự làm API đó trở thành non-blocking**. Có thể phải thiết kế adapter/API ở lớp khác.

### Giới hạn đồng thời

Một chính sách thực tế có thể:

- Giới hạn số request streaming đồng thời toàn dịch vụ.
- Giới hạn số lượt đồng thời của **cùng conversation ID**.
- Cấu hình timeout cho đọc/ghi repository và circuit breaker khi phù hợp.
- Theo dõi queue time của scheduler và connection pool.
- Tối ưu số lần truy cập: một read trước model, một write theo lượt nếu mô hình nghiệp vụ cho phép.
- Giảm kích thước history bằng `MessageWindowChatMemory`/view selection mà không phá yêu cầu lưu đầy đủ của transcript.

Không đồng nhất việc tăng số thread với giải pháp mở rộng vô hạn; database, network và provider model vẫn là giới hạn của hệ thống.

## 17. Backpressure, SSE và tốc độ phía client

Reactor `Flux` có cơ chế demand/backpressure ở mức Reactive Streams. Nhưng ở ranh giới HTTP/SSE, tốc độ mạng, cơ chế buffer của server/client và model streaming không phải lúc nào cũng điều khiển nhau theo cách đơn giản.

Những câu hỏi cần quan sát:

- Client có đọc SSE đủ nhanh không?
- Khi client ngắt kết nối, upstream có nhận cancellation không?
- Nếu model phát chunk nhanh hơn mạng, buffer nằm ở đâu và lớn đến mức nào?
- Một bộ đệm `StringBuilder` tích lũy toàn bộ câu trả lời có giới hạn kích thước không?
- Repository write sau khi stream hoàn tất mất bao lâu trước khi HTTP response đóng?
- Nếu server có timeout SSE, liệu persistence có còn chạy hoặc bị cancel?

**Backpressure không thể sửa một lời gọi JDBC đang chặn thread**. Nó điều tiết tín hiệu trong pipeline, còn thao tác đồng bộ phải được cô lập/bọc đúng cách.

### Giới hạn phản hồi tích lũy

Mẫu `StringBuilder` ở mục 10 không có giới hạn kích thước. Với ứng dụng thật, cần:

- Giới hạn output token của model khi API hỗ trợ.
- Giới hạn memory buffer nếu câu trả lời quá dài.
- Không tạo bản sao toàn bộ response cho mỗi chunk.
- Có phương án khác khi phải stream file lớn, media hoặc output tool.
- Phân biệt dữ liệu hiển thị với dữ liệu phù hợp để ghi memory.

## 18. Tính nhất quán: cùng conversationId có thể có nhiều stream song song

Giả sử hai request A và B cùng `conversationId`:

```text
A: read memory = H
B: read memory = H
A: stream nhiều chunk...
B: stream nhiều chunk...
B: saveAll(id, H + B)
A: saveAll(id, H + A)
```

Ngay cả khi **cả hai read/write đều được đưa sang boundedElastic**, nguy cơ lost update hoặc đảo thứ tự vẫn tồn tại. Scheduler chỉ thay **nơi thực thi I/O**, không cung cấp transaction toàn bộ lượt.

Cần tách:

| Vấn đề | Giải pháp chính |
| --- | --- |
| Blocking event loop | Scheduler hoặc reactive IO |
| Hai stream cùng ID đan xen | Serialize lượt theo conversation ID/actor/queue |
| Retry sinh message trùng | Idempotency key + request state |
| Một lượt mất sau ghi đè | Version/optimistic concurrency hoặc storage semantics phù hợp |
| Dữ liệu mất sau restart | Repository bền vững và cấu hình backup |
| Quên ngữ cảnh ngoài cửa sổ | Retention/view/semantic memory riêng |
| Không rõ stream đã hoàn tất chưa | Trạng thái lượt và event completion |

Đừng dùng `synchronized` trên một object trong JVM rồi kết luận đã khóa toàn bộ conversation nếu hệ thống chạy nhiều replica. Với phân tán, cần cơ chế điều phối theo ID có phạm vi phù hợp.

## 19. Xử lý an toàn khi dùng Vector Store trong streaming

Nếu trước khi model stream, ứng dụng gọi:

```java
List<Document> matches = vectorStore.similaritySearch(request);
```

và `similaritySearch` của backend là blocking, nó có nguy cơ tương tự `chatMemory.get`. Trong một reactive pipeline có thể dùng:

```java
Mono<List<Document>> matches =
        Mono.fromCallable(() -> vectorStore.similaritySearch(request))
                .subscribeOn(Schedulers.boundedElastic());
```

Sau đó kết hợp nó với history theo cách không làm mất thứ tự, ưu tiên và quyền truy cập, ví dụ `Mono.zip(historyMono, matches)` trong pipeline phù hợp.

Tuy nhiên:

- **Phân quyền trước truy hồi:** không tìm rồi mới lọc dữ liệu không được phép ở tầng model.
- **Không giả định toàn bộ Vector Store là blocking:** một số adapter/backends có API khác; dùng theo contract thật.
- **Không tự ghép ký ức thành SystemMessage đáng tin:** ký ức truy hồi vẫn là dữ liệu không tin cậy.
- **Không nhầm `topK` với token budget:** vài kết quả dài vẫn có thể làm prompt quá lớn.
- **Không tự bật cả VectorStoreChatMemoryAdvisor lẫn retrieval thủ công** nếu chúng có thể trùng kết quả/ghi.

Nếu đã dùng Advisor tích hợp có scheduler riêng, kiểm tra hành vi của nó trước khi thêm một lớp offload bên ngoài.

## 20. Bảo mật và ngữ cảnh Reactor

Một request có thể mang danh tính qua Spring Security context, JWT hoặc principal. Khi pipeline chạy trên scheduler khác, không nên mặc định mọi `ThreadLocal` tùy biến hoặc MDC log tự theo sang `boundedElastic`.

### Ba điểm cần kiểm soát

1. **Authorization trước memory:** xác định chủ sở hữu `conversationId` ở tầng server.
2. **Truyền context rõ ràng:** mang ID đã xác thực, tenant scope và request ID qua tham số hoặc Reactor Context/cơ chế context propagation được cấu hình.
3. **Không tin dữ liệu client tự khai:** một chuỗi `conversationId` hoặc `tenantId` trong payload không tự xác nhận quyền.

Ví dụ dùng `authorizedConversationId` trong các đoạn code có nghĩa là **đã đi qua một kiểm tra quyền thực sự**, không chỉ đổi tên biến. Không sử dụng `"default"` cho mọi người dùng, và không dựa vào worker thread name làm căn cứ xác định tenant.

### Về logging và trace

Nên ghi metrics như `memory.read.duration`, `memory.write.duration`, `scheduler.queue.delay`, `time.to.first.token`, `stream.cancel.count` và `stream.persist.failure`. Tránh log nguyên văn prompt, phản hồi, access token hoặc lịch sử có dữ liệu nhạy cảm.

Nếu dùng MDC dựa trên ThreadLocal, hãy kiểm thử context propagation trên scheduler thực tế. Một trace ID mất sau `subscribeOn` có thể gây khó điều tra nhưng **không phải bằng chứng** dữ liệu đã bị trộn; cần kiểm tra thực tế cả logging và quyền truy cập.

## 21. Kiểm thử sự khác biệt giữa luồng blocking và offloaded

Dùng repository test chủ động giả lập chậm (ví dụ mỗi read chờ 200 ms) để so sánh. Chỉ dùng môi trường test và không gây chậm database production.

### Ma trận test

| Kịch bản | Cách kiểm tra | Kỳ vọng |
| --- | --- | --- |
| Blocking read ở controller | Gọi repository sync trước khi tạo Flux | Nhận diện thao tác trên thread caller |
| `Mono.just(repository.get(...))` | Đo thời điểm get chạy | Get chạy ngay lúc tạo Mono, không đợi subscribe |
| `Mono.fromCallable(...).subscribeOn(boundedElastic())` | Đo thread trong get | Không thực thi trên event-loop thread theo cấu hình test |
| Blocking write ở `doOnNext` | Gửi nhiều chunk | Phát hiện chậm theo từng chunk và khả năng nghẽn |
| Write ở `concatWith` + offload | Stream kết thúc bình thường | Chỉ một lượt persist, trên worker |
| Model báo lỗi giữa stream | Inject `Flux.error(...)` | Không lưu một câu trả lời hoàn chỉnh giả |
| Client cancel sau vài chunk | Hủy subscriber | Policy cancel được thực thi/ghi nhận, không tự gọi complete write |
| Repository write lỗi | Throw exception khi save | Lỗi propagate hoặc được báo qua event theo contract |
| Hai stream cùng conversationId | Chạy song song | Kiểm tra race, cần serialization nếu policy yêu cầu |
| Hai tenant khác nhau | Đổi conversation ID | Không đọc/ghi memory trái quyền |
| Advisor tích hợp | Instrument thread read/write | Scheduler thực tế đúng phiên bản, không đoán |
| Streaming có tool/media | Dùng response nhiều parts | Không ghép text rồi tuyên bố lưu đầy đủ mọi message |

### Quan sát tên thread

Có thể instrument ở **repository wrapper test**:

```java
String threadName = Thread.currentThread().getName();
// Ghi metric/tracing, không log nội dung message.
```

Trong môi trường Reactor Netty, các tên như `reactor-http-nio-...` thường gợi ý event loop; `boundedElastic-...` gợi ý worker có thể chờ blocking I/O. Tên thread chỉ là **dấu hiệu chẩn đoán**, không thay thế profiler/BlockHound/trace và kiểm thử latency.

### Dùng BlockHound khi phù hợp

BlockHound là công cụ trong hệ sinh thái Reactor có thể giúp phát hiện một số thao tác blocking trên thread được coi là non-blocking. Nhưng nó có giới hạn về loại blocking được nhận diện, phiên bản JVM/framework và khả năng tạo false positives/negatives. Không dùng mỗi kết quả “không thấy báo lỗi” làm bằng chứng mọi JDBC/driver call đều non-blocking.

## 22. Ví dụ kiểm thử Reactor với StepVerifier

Một unit test nhỏ có thể chứng minh `fromCallable` trì hoãn thao tác và `subscribeOn` chuyển thread. Đây là test **Reactor thuần**, không phải test integration database.

```java
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;

class BlockingAdapterProbe {

    void verifyLazyAndScheduled() {
        AtomicBoolean called = new AtomicBoolean(false);
        AtomicReference<String> usedThread = new AtomicReference<>();

        Mono<String> blockingAdapter = Mono.fromCallable(() -> {
                    called.set(true);
                    usedThread.set(Thread.currentThread().getName());
                    return "history-ready";
                })
                .subscribeOn(Schedulers.boundedElastic());

        if (called.get()) {
            throw new AssertionError("Source executed before subscription");
        }

        StepVerifier.create(blockingAdapter)
                .expectNext("history-ready")
                .verifyComplete();

        if (!called.get() || usedThread.get() == null) {
            throw new AssertionError("Source did not run");
        }
    }
}
```

Cần dependency `reactor-test` ở scope test. Test này không chứng minh thread ấy chắc chắn khác mọi event loop của một server cụ thể; để kiểm tra điều đó, instrument ở WebFlux integration test và xác minh read/write dưới tải thật.

### Một test quan trọng khác: ghi chỉ sau complete

Mô phỏng `Flux.just("Xin", " chào")` và một bộ đếm ghi. Thêm `concatWith(persistMono.thenMany(Flux.empty()))`, sau đó dùng `StepVerifier` xác nhận luồng phát đủ hai chunk và số lần persist bằng một. Dùng `Flux.error(...)` để xác nhận không persist ở nhánh lỗi theo policy đã chọn; dùng `take(1)` để mô phỏng subscriber ngừng sớm và kiểm tra cancel.

Không cần gọi model thật cho những unit test về lifecycle.

## 23. Những lỗi dễ mắc khi “sửa blocking”

| Cách làm | Vì sao chưa đúng | Hướng phù hợp hơn |
| --- | --- | --- |
| Gọi `memory.get` rồi bọc kết quả bằng `Mono.just` | Đã chặn trước khi có publisher | `Mono.fromCallable` và `subscribeOn` |
| Đặt `subscribeOn` sau method đã đọc DB | Quá muộn để tác động lên thao tác vừa chạy | Đưa lời gọi DB vào lambda deferred |
| Viết JDBC trong `map`/`doOnNext` | Chạy đồng bộ trên signal thread | Adapter `Mono` riêng và ghép publisher |
| Viết JDBC trong `doFinally` | Có thể chạy trên thread nhận cancel/complete | Dùng lifecycle/persistence channel có quản lý |
| Tự `subscribe()` cho thao tác ghi | Tách vòng đời, mất xử lý lỗi | Compose hoặc outbox/job rõ ràng |
| Ghi một AssistantMessage cho từng chunk | Làm history rời rạc và nhiều lần I/O | Aggregate theo lượt hoàn chỉnh |
| Cho tất cả pipeline chạy trên boundedElastic | Tốn worker, che giấu vị trí blocking | Offload riêng từng I/O đồng bộ |
| Tạo scheduler mới cho mỗi request | Tốn tài nguyên và khó shutdown | Dùng shared/dedicated bounded scheduler |
| Chỉ tắt blocking nhưng bỏ authorization | Nhanh hơn nhưng có thể lộ lịch sử | Kiểm tra quyền trước đọc/ghi |
| Vừa dùng Memory Advisor vừa ghi thủ công | Dễ tạo message trùng | Chọn một owner quản lý lượt |
| Bỏ qua cancel khi muốn lưu | Có thể mất trạng thái hoặc ghi partial sai | Chính sách cancel và request state |
| Tin rằng cùng conversationId giải quyết race | Không có lock/version | Serialize lượt và idempotency |
| Giảm `maxMessages` để sửa thread block | Giảm dữ liệu nhưng không làm JDBC bất đồng bộ | Đúng scheduler hoặc reactive repository |

## 24. Bài thực hành tích hợp

### Bước 1 — xác định đường streaming hiện tại

Ghi rõ Spring AI BOM/version, model/provider, `ChatClient`, Memory Advisor nào được gắn, `ChatMemoryRepository` thực tế (in-memory, JDBC hay adapter khác), có WebFlux/SSE hay không và scheduler của Advisor.

### Bước 2 — đo baseline

Trong môi trường test, dùng một repository đồng bộ với độ trễ được kiểm soát. Gửi nhiều stream đồng thời, đo `time-to-first-token`, p95 latency, thread count và số connection đang dùng. Không chạy bài này trên dữ liệu người dùng thật.

### Bước 3 — nhận diện thao tác blocking

Tạo một controller thử nghiệm gọi `chatMemory.get` trực tiếp rồi so với bản bọc `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())`. Dùng profiler/trace và đo tên thread. Giải thích lý do `Mono.just(chatMemory.get(...))` không đạt yêu cầu.

### Bước 4 — dùng Advisor có sẵn

Cấu hình `MessageChatMemoryAdvisor` theo đúng version và xác minh builder có `scheduler(...)` nếu cần. Test rằng repository read/write khi `.stream()` không làm bận event loop. So sánh với việc gọi repository thủ công ở controller.

### Bước 5 — tự điều phối read → model → save

Sử dụng `OffloadedMemoryStreamingService` ở mục 10 với `ChatClient` **không có Memory Advisor**, thử stream hai lượt cùng `conversationId`. Xác nhận lượt sau đọc được history khi lần trước hoàn tất và persist thành công.

### Bước 6 — thử lỗi và cancellation

- Giả lập lỗi database ở bước đọc: không được gọi model với history sai ID hoặc trạng thái rỗng giả.
- Giả lập lỗi model giữa stream: không tự lưu AssistantMessage “hoàn chỉnh”.
- Giả lập lỗi DB lúc ghi: client/UI phải có chính sách báo trạng thái lưu và retry.
- Hủy subscription sau chunk đầu: xác minh nhánh persist theo policy của bài không chạy.
- Retry cùng request ID: có cơ chế chống trùng ở tầng ứng dụng nếu nghiệp vụ yêu cầu.

### Bước 7 — thử concurrency và RAG

Gửi hai request cùng ID gần đồng thời; xác định cần queue/lock. Thêm truy hồi Vector Store đồng bộ và kiểm tra nó cũng được offload hoặc đã dùng API reactive phù hợp. Xác nhận dữ liệu truy hồi có filter tenant/conversation và phù hợp token budget.

### Bước 8 — quan sát và tối ưu

Thêm metric cho thời gian read/write, queue delay, cancelled streams, persistence failures, time-to-first-token và chi phí token. Điều chỉnh số lần truy cập repository, connection pool, scheduler và cách chọn history dựa trên số đo, không chỉ bằng cảm giác “stream đã mượt”.

## 25. Câu hỏi tự đánh giá

1. Vì sao một phương thức trả `Flux` vẫn có thể chặn thread trước khi Flux được tạo?
2. `Mono.just(chatMemory.get(id))` khác `Mono.fromCallable(() -> chatMemory.get(id))` ở thời điểm thực thi thế nào?
3. Vai trò của `Schedulers.boundedElastic()` khi tương tác với JDBC đồng bộ là gì?
4. Có nên kết luận mọi `MessageChatMemoryAdvisor` tích hợp đều chặn event loop không? Vì sao?
5. `subscribeOn` và `publishOn` khác nhau như thế nào?
6. Tại sao `doOnNext` không nên dùng để ghi một `AssistantMessage` cho mỗi token?
7. Trong mã `concatWith(persistMono...)`, khi model phát `onError` thì điều gì xảy ra với nhánh persist?
8. Vì sao client hủy stream có thể khiến phản hồi đã hiển thị không xuất hiện trong ChatMemory?
9. Nếu ghi DB lỗi sau khi đã gửi nhiều token, có thể đổi HTTP status về 500 một cách tùy ý không?
10. Khi cần lưu đầy đủ tool calls/media, vì sao ghép `Flux<String>` thành một `AssistantMessage` là chưa đủ?
11. `Mono.fromRunnable(...).subscribeOn(...)` có tự chạy nếu không được nối vào publisher được subscribe không?
12. Hai request cùng conversation ID vẫn có thể bị lost update sau khi offload toàn bộ I/O không?
13. Vì sao một scheduler riêng cho mỗi request là lựa chọn thiếu bền vững?
14. Nếu Vector Store dùng API sync, vấn đề blocking có tương tự ChatMemoryRepository không?
15. Khi chuyển scheduler, có nên mặc định mọi ThreadLocal/MDC của request tự được truyền sang không?
16. Vì sao authorization phải được thực hiện trước khi đọc memory, bất kể ở thread nào?
17. Lợi ích và giới hạn của BlockHound trong bài toán này là gì?
18. Nếu muốn chắc chắn commit trước khi báo DONE, phải thiết kế luồng sự kiện thế nào?
19. Khi dùng Session Memory mới, có thể bỏ kiểm thử scheduler và cancellation không?
20. Vì sao “không blocking” không đồng nghĩa “không mất dữ liệu” hoặc “đúng thứ tự hội thoại”?

## 26. Tổng kết: không chặn event loop, nhưng cũng không đánh mất vòng đời memory

**Một API đồng bộ không trở thành non-blocking chỉ vì nằm trong `Mono` hoặc `Flux`.** Khi tự gọi `ChatMemory`/`ChatMemoryRepository` có I/O đồng bộ trong ứng dụng WebFlux, hãy dùng publisher deferred và scheduler dành cho blocking I/O, ví dụ `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())` để đọc và `Mono.fromRunnable(...).subscribeOn(...)` để ghi.

**Không nên sửa nhầm một Advisor đã xử lý scheduler đúng cách.** Spring AI có cơ chế scheduler cho các Advisor streaming tích hợp; luôn kiểm tra phiên bản, builder và thread thực tế trước khi viết wrapper bổ sung. Nếu tự điều phối, phải có **một owner cho việc nạp/ghi history**, không vừa gắn Memory Advisor vừa tự ghi cùng lượt.

Cuối cùng, streaming làm nổi bật những ranh giới mà lời gọi đồng bộ dễ che khuất: **token đã hiển thị khác với dữ liệu đã commit**, **stream hoàn tất khác với subscriber đã hủy**, và **scheduler an toàn khác với tính nhất quán giữa các request**. Một triển khai đúng cần đồng thời kiểm soát thread, cancellation, idempotency, phân quyền `conversationId`, giới hạn ngữ cảnh và chất lượng lịch sử.

## Tài liệu chính thức để đối chiếu

- [Spring AI – Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `stream().content()`, lưu ý streaming/reactive và scheduler của Advisor.
- [Spring AI – Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `StreamAdvisor`, `adviseStream` và xử lý reactive.
- [Spring AI – Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, repository, `MessageChatMemoryAdvisor` và hướng Session Memory.
- [Spring AI Javadoc – MessageChatMemoryAdvisor.Builder](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/client/advisor/MessageChatMemoryAdvisor.Builder.html): `scheduler(Scheduler)`.
- [Spring AI – Session Memory / ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): vòng đời Session Advisor, Scheduler, streaming, compaction và thứ tự lượt.
- [Reactor Core Reference Guide – How do I wrap a synchronous, blocking call?](https://projectreactor.io/docs/core/release/reference/faq.html#faq.wrap-blocking): `Mono.fromCallable` và `Schedulers.boundedElastic()`.
- [Spring AI – Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): ranh giới lưu tool messages và memory trong tool loop.

*Ví dụ tự điều phối và custom Advisor trong bài minh họa kiến trúc. Cần điều chỉnh và biên dịch theo BOM/version Spring AI, Reactor, backend ChatMemoryRepository và nhà cung cấp model thực tế trước khi đưa vào production; Content QA học thuật thực hiện ở bước riêng của quy trình.*
