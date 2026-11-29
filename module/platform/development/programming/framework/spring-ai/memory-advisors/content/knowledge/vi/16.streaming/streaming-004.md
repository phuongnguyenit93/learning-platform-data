# Vai trò của MessageAggregator hoặc ChatClientMessageAggregator theo phiên bản

> **Chương:** Streaming  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Bối cảnh:** Quản lý ngữ cảnh hội thoại trong Spring AI bằng `ChatMemory`, `ChatMemoryRepository`, các Advisor gắn với `ChatClient` và tùy chọn ký ức từ `VectorStore`. Khi trả lời theo luồng, cần ghép các phần phản hồi đúng cách để ghi nhớ, quan sát lỗi, kiểm soát token, quyền riêng tư và tính nhất quán.  
> **Phiên bản thực hành:** Spring AI **2.0.x**, Java **17+**, Reactor `Flux`. Bài có bảng đối chiếu mã cũ trước 2.0 và ghi chú Spring AI 2.1.x; kiểm tra dependency đang dùng trước khi sao chép import.

## 1. Vì sao phải tổng hợp response khi mô hình đang streaming?

Trong một lời gọi đồng bộ `ChatClient.prompt().call()`, ứng dụng nhận được câu trả lời hoàn chỉnh. Với `.stream()`, model gửi **nhiều phần nhỏ (chunks)** qua `Flux`. Ví dụ một câu trả lời:

```text
Chunk 1: "Spring AI "
Chunk 2: "ChatMemory "
Chunk 3: "giữ ngữ cảnh hội thoại."

Kết quả hoàn chỉnh: "Spring AI ChatMemory giữ ngữ cảnh hội thoại."
```

Nếu ghi **mỗi chunk** thành một `AssistantMessage` trong `ChatMemoryRepository`, memory sẽ có ba message rời rạc thay vì một câu trả lời; `MessageWindowChatMemory` có thể eviction sớm và các lượt sau bị sai cấu trúc. Nếu chỉ lấy **chunk cuối**, memory mất phần đầu. Nếu tự nối text bằng `StringBuilder` mà không quan tâm tool calls, metadata hoặc nhiều generation, dữ liệu hợp nhất cũng có thể sai.

Spring AI cung cấp utility **aggregation** để quan sát một phản hồi hoàn chỉnh trong khi vẫn cho phép những chunks được chuyển tiếp đến người dùng:

- `MessageAggregator`: làm việc với **`Flux<ChatResponse>`** ở tầng `ChatModel`.
- `ChatClientMessageAggregator`: làm việc với **`Flux<ChatClientResponse>`** ở tầng `ChatClient`/Advisor (từ Spring AI **2.0**).

Trong bài này, **“tổng hợp” không đồng nghĩa “lưu memory”**. Aggregator chỉ tạo một kết quả tổng hợp và gọi callback; logic lưu vào repository, chặn response không hợp lệ hoặc ghi trạng thái nghiệp vụ thuộc về Advisor/service.

### Mục tiêu học tập

Sau bài học, bạn sẽ có thể:

1. Nhận diện đúng kiểu `ChatResponse` và `ChatClientResponse`, chọn đúng lớp aggregator.
2. Biết thay đổi package/module và phương thức khi nâng Spring AI 1.x lên 2.0.x.
3. Dùng aggregator mà **không biến stream thành một response đơn duy nhất** ở luồng gửi client.
4. Giải thích cách memory Advisor tổng hợp câu trả lời trước khi ghi vào `ChatMemory`.
5. Kiểm thử complete, empty, error, cancel, tool calls và retry mà không lưu nội dung riêng tư ngoài ý muốn.

## 2. Phân biệt tầng model và tầng ChatClient

Spring AI có hai kiểu response thường bị nhầm:

| Đối tượng | Package | Chứa dữ liệu gì? | Điển hình |
| --- | --- | --- | --- |
| `ChatResponse` | `org.springframework.ai.chat.model` | `Generation`, `AssistantMessage`, metadata/usage của model | `chatModel.stream(prompt)` |
| `ChatClientResponse` | `org.springframework.ai.chat.client` | `ChatResponse` cùng map `context` của Advisor chain | `chain.nextStream(request)` hoặc `chatClient.prompt().stream().chatClientResponse()` |

**`ChatClientResponse` không phải chỉ là alias của `ChatResponse`.** Nó bao bọc model response và mang thông tin context giữa các Advisor. Vì thế API aggregate ở hai tầng có kiểu đầu vào và callback khác nhau.

```mermaid
flowchart LR
    USER["User request"] --> CLIENT["ChatClient / StreamAdvisor chain"]
    CLIENT --> MODEL["ChatModel.stream(prompt)"]
    MODEL --> M["Flux&lt;ChatResponse&gt;<br/>chunks"]
    M --> A["MessageAggregator<br/>tầng model"]
    A --> C["Flux&lt;ChatResponse&gt;<br/>vẫn streaming"]
    CLIENT --> CR["Flux&lt;ChatClientResponse&gt;<br/>bao gồm advisor context"]
    CR --> B["ChatClientMessageAggregator<br/>tầng ChatClient"]
    B --> OUT["Flux&lt;ChatClientResponse&gt;<br/>vẫn streaming"]
    A -. "Callback cuối" .-> AC["ChatResponse tổng hợp"]
    B -. "Callback cuối" .-> BC["ChatClientResponse tổng hợp"]
```

> Sơ đồ tách hai **cấp abstraction**, không yêu cầu application xếp hai aggregator nối tiếp cho mỗi request. Khi dùng `ChatClient` với memory advisor thông thường, bạn **không cần tự gắn thêm aggregator chỉ để memory hoạt động**.

## 3. Bảng tương thích phiên bản: lớp nào, method nào?

Spring AI thay đổi API aggregation qua các mốc phát triển. Điểm được xác nhận trong **Upgrade Notes 2.0** là phương thức `aggregateChatClientResponse` được tách khỏi `MessageAggregator`.

| Nhánh | `MessageAggregator` | Aggregation ở tầng ChatClient | Điều cần làm |
| --- | --- | --- | --- |
| Spring AI 1.0 milestone đời sớm | Từng có các method cho `AdvisedResponse` như `aggregateAdvisedResponse` | Phụ thuộc milestone, chưa phải API 2.0 | Đọc Javadoc của **tag thực tế**, không sao chép ví dụ milestone vào 2.0 |
| Spring AI 1.x **trước refactor 2.0** | `org.springframework.ai.chat.model.MessageAggregator`; ngoài `aggregate` còn có `aggregateChatClientResponse` ở các phiên bản tương ứng | Đi qua `MessageAggregator` | Khi nâng cấp phải đổi lời gọi method |
| **Spring AI 2.0.x** | `org.springframework.ai.chat.model.MessageAggregator` trong module **`spring-ai-model`**; giữ method `aggregate(Flux<ChatResponse>, Consumer<ChatResponse>)` | Lớp **`org.springframework.ai.chat.client.ChatClientMessageAggregator`**, method `aggregateChatClientResponse(...)` | Đổi class/import khi aggregate `ChatClientResponse` |
| **Spring AI 2.1.x** | Hai tầng aggregator vẫn được phân biệt | `ChatClientMessageAggregator` vẫn có trong API | Kiểm tra các thay đổi về streaming parts và Session Memory; không áp quy tắc lưu memory cũ một cách máy móc |

**Package của `MessageAggregator` không đổi ở bước chuyển sang 2.0**, nhưng artifact/module sở hữu class đổi từ `spring-ai-client-chat` sang **`spring-ai-model`**. Nếu project dùng Spring AI starter và BOM đúng version, các module liên quan thường được kéo theo theo dependency graph; không trộn jar 1.x với jar 2.x để “sửa” lỗi import.

### 3.1. Chuyển đoạn code cũ sang Spring AI 2.0.x

**Cũ — trong những phiên bản cung cấp method này trên `MessageAggregator`:**

```java
// Code cũ, KHÔNG phải API Spring AI 2.0.x.
import org.springframework.ai.chat.model.MessageAggregator;

new MessageAggregator()
        .aggregateChatClientResponse(chatClientResponses, aggregationHandler);
```

**Mới — Spring AI 2.0.x:**

```java
import org.springframework.ai.chat.client.ChatClientMessageAggregator;

new ChatClientMessageAggregator()
        .aggregateChatClientResponse(chatClientResponses, aggregationHandler);
```

Hai biến ở trên phải có kiểu đúng. Ví dụ khai báo từ một `ChatClient` đã được khởi tạo:

```java
Flux<ChatClientResponse> chatClientResponses = chatClient.prompt()
        .user("Xin chào")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .stream()
        .chatClientResponse();

Consumer<ChatClientResponse> aggregationHandler = complete -> {
    // Chỉ quan sát metadata cần thiết sau khi đã tổng hợp.
};
```

Đây là **minh họa chữ ký**; ví dụ đầy đủ, có import và callback xử lý response, nằm ở mục 5. Giả sử `chatClient`, `conversationId` đã có sẵn; chỉ cần `ChatMemory.CONVERSATION_ID` khi client dùng memory advisor. Đặc biệt, **đừng** đổi `MessageAggregator` thành `ChatClientMessageAggregator` khi input vẫn là `Flux<ChatResponse>`.

### 3.2. Lỗi build thường gặp sau nâng cấp

| Lỗi | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| `cannot find symbol: aggregateChatClientResponse` trên `MessageAggregator` | Dùng class cũ với Spring AI 2.0 | Đổi sang `ChatClientMessageAggregator` |
| `incompatible types: Flux<ChatResponse>` với `Flux<ChatClientResponse>` | Nhầm cấp model và ChatClient | Chọn `MessageAggregator.aggregate` cho `ChatResponse` |
| Import `ChatClientMessageAggregator` không tồn tại | Module/version Spring AI không đúng, hoặc dùng 1.x | Kiểm tra BOM và version thực, không trộn artifact |
| Mã dùng `AdvisedResponse` hoặc `aggregateAdvisedResponse` | Copy từ milestone API cũ | Chuyển sang `ChatClientResponse` và API 2.0 |
| Stream không có kết quả ở callback | Chưa subscribe hoặc bị error/cancel | Hiểu lifecycle reactive; kiểm tra error/completion |

## 4. MessageAggregator: ghép Flux<ChatResponse> ở tầng ChatModel

Chữ ký Spring AI 2.0.x:

```java
// org.springframework.ai.chat.model.MessageAggregator
Flux<ChatResponse> aggregate(
        Flux<ChatResponse> fluxChatResponse,
        Consumer<ChatResponse> onAggregationComplete);
```

Ứng dụng dùng utility này khi **trực tiếp** gọi `chatModel.stream(prompt)`, chẳng hạn tự điều phối streaming tool calls hoặc cần một summary cuối cho metric.

```java
import java.util.function.Consumer;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.MessageAggregator;
import org.springframework.ai.chat.prompt.Prompt;
import reactor.core.publisher.Flux;

// chatModel và prompt đã có từ ứng dụng.
Flux<ChatResponse> chunks = chatModel.stream(prompt);

Consumer<ChatResponse> onComplete = complete -> {
    if (complete == null || complete.getResult() == null) {
        return;
    }
    String content = complete.getResult().getOutput().getText();
    // Chỉ quan sát độ dài, không log toàn bộ nội dung người dùng.
    System.out.println("Aggregated text characters: "
            + (content == null ? 0 : content.length()));
};

Flux<ChatResponse> forwarded = new MessageAggregator()
        .aggregate(chunks, onComplete);

// Trả forwarded cho HTTP/SSE adapter có subscriber.
// KHÔNG subscribe lần hai chỉ để tạo aggregate.
```

**Ý nghĩa:** `forwarded` **vẫn là `Flux<ChatResponse>`**. Người dùng có thể thấy các chunk lần lượt. Callback `onComplete` nhận một `ChatResponse` tổng hợp sau khi luồng nguồn hoàn tất thành công theo hợp đồng. Nó không biến các phần tử của `Flux` thành một phần tử duy nhất cho client.

Không dùng `blockLast()` bên trong event-loop WebFlux production. Với ví dụ console/test, `blockLast()` có thể là cách chờ stream; trong API reactive, trả `Flux` và để tầng HTTP subscribe.

## 5. ChatClientMessageAggregator: ghép Flux<ChatClientResponse> của Advisor

Chữ ký Spring AI 2.0.x:

```java
// org.springframework.ai.chat.client.ChatClientMessageAggregator
Flux<ChatClientResponse> aggregateChatClientResponse(
        Flux<ChatClientResponse> chatClientResponses,
        Consumer<ChatClientResponse> aggregationHandler);
```

Bạn sẽ dùng utility này trong `StreamAdvisor.adviseStream` hoặc luồng `ChatClient.stream().chatClientResponse()` khi cần quan sát kết quả cuối cùng **và** Advisor context.

### 5.1. Ví dụ chạy trong service dùng ChatClient

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.ChatClientMessageAggregator;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.memory.ChatMemory;
import reactor.core.publisher.Flux;

// chatClient đã được cấu hình model + advisor phù hợp.
String conversationId = "tenant7:user42:thread9";

Flux<ChatClientResponse> chunks = chatClient.prompt()
        .user("Giải thích vai trò của MessageAggregator.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .stream()
        .chatClientResponse();

Flux<ChatClientResponse> forwarded =
        new ChatClientMessageAggregator()
                .aggregateChatClientResponse(chunks, complete -> {
                    if (complete.chatResponse() == null
                            || complete.chatResponse().getResult() == null) {
                        return;
                    }
                    var output = complete.chatResponse()
                            .getResult().getOutput();
                    String text = output.getText();
                    System.out.println("Final answer chars: "
                            + (text == null ? 0 : text.length()));
                });

// Đưa forwarded tới subscriber/chunk renderer.
```

Nếu muốn đọc thông tin **context** do Advisor thêm, callback có thể dùng `complete.context()` với những key đã được ứng dụng/Advisor định nghĩa. Tuy nhiên, **đừng log nguyên context**: nó có thể chứa dữ liệu phục vụ retrieval, memory hoặc tool.

`.stream().chatClientResponse()` khác `.stream().chatResponse()`: phương thức thứ nhất giữ wrapper và Advisor context, còn phương thức thứ hai chỉ trả `ChatResponse`. Hãy chọn lớp aggregator theo **kiểu thực tế** của `Flux`.

### 5.2. Ví dụ StreamAdvisor quan sát phản hồi hoàn chỉnh

Đoạn sau tập trung vào khả năng tổng hợp để ghi metric, **không tự ghi memory**:

```java
package com.example.learning.advisor;

import java.util.function.IntConsumer;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.ChatClientMessageAggregator;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import reactor.core.publisher.Flux;

public final class StreamLengthAdvisor implements StreamAdvisor {

    private final IntConsumer completedLength;

    public StreamLengthAdvisor(IntConsumer completedLength) {
        this.completedLength = completedLength;
    }

    @Override
    public String getName() {
        return "StreamLengthAdvisor";
    }

    @Override
    public int getOrder() {
        return 100;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request, StreamAdvisorChain chain) {

        Flux<ChatClientResponse> chunks = chain.nextStream(request);

        return new ChatClientMessageAggregator()
                .aggregateChatClientResponse(chunks, complete -> {
                    if (complete == null
                            || complete.chatResponse() == null
                            || complete.chatResponse().getResult() == null) {
                        return;
                    }

                    String text = complete.chatResponse()
                            .getResult().getOutput().getText();
                    completedLength.accept(
                            text == null ? 0 : text.length());
                });
    }
}
```

Đăng ký:

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(new StreamLengthAdvisor(
                length -> metrics.recordCompletedLength(length)))
        .build();
```

`metrics` là component nghiệp vụ giả định, **không thuộc Spring AI**. Test cần xác minh callback chỉ ghi metric cho response đã tổng hợp theo contract. Nếu ứng dụng cũng dùng `MessageChatMemoryAdvisor`, không tự `memory.add` lại trong callback này vì dễ ghi trùng một lượt.

## 6. Aggregator làm được gì và không làm được gì?

| Khả năng | Có phải trách nhiệm aggregator? | Ghi chú |
| --- | --- | --- |
| Ghép các phần text của streaming response | **Có** | Kết quả tổng hợp theo semantics của phiên bản |
| Cho stream chunks tiếp tục tới downstream | **Có** | Không tự thay thành một response duy nhất |
| Đọc response hoàn chỉnh trong callback | **Có** | Hữu ích cho metric/logging/after-advice |
| Giữ `ChatClientResponse.context()` ở tầng Advisor | **Có, qua wrapper** | Dùng `ChatClientMessageAggregator` |
| Ghi `ChatMemoryRepository` | **Không tự thực hiện** | Memory Advisor hoặc ứng dụng phải ghi |
| Bảo đảm không lưu câu trả lời rỗng | **Không** | Cần kiểm tra nội dung hợp lệ riêng |
| Retry mô hình khi provider lỗi | **Không** | Cần retry policy, idempotency |
| Khôi phục tất cả chunks sau client cancel | **Không** | Stream có thể chưa hoàn tất |
| Tự đảm bảo thứ tự sự kiện tool/role qua mọi provider | **Không** | Phụ thuộc payload và phiên bản aggregator |
| Làm `Flux` trở thành hot stream dùng chung vô hạn | **Không** | Tuân theo quy tắc subscription của Reactor |

**Lưu ý:** việc tổng hợp thường bao gồm thêm các phần của `AssistantMessage`/metadata, không đơn giản chỉ `String.join`. Một số provider gửi token usage hoặc finish reason ở chunk riêng; cần kiểm chứng kết quả tổng hợp **theo provider và phiên bản**, không mặc định chunk nào cũng có đủ metadata.

## 7. Reactive lifecycle: lúc nào callback chạy?

Một `Flux` thường chỉ thực sự được xử lý khi có **subscriber**. Với luồng tiêu chuẩn, có thể quan sát bốn trạng thái:

```mermaid
stateDiagram-v2
    [*] --> CREATED: Khởi tạo Flux
    CREATED --> SUBSCRIBED: Subscriber đăng ký
    SUBSCRIBED --> EMITTING: Nhận chunk
    EMITTING --> EMITTING: Thêm chunk
    EMITTING --> COMPLETED: onComplete
    EMITTING --> FAILED: onError
    EMITTING --> CANCELLED: cancel
    SUBSCRIBED --> COMPLETED: Luồng rỗng
    COMPLETED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

| Diễn biến | Có chunks? | Có bảo đảm callback aggregation nhận response cuối? | Việc ứng dụng cần làm |
| --- | --- | --- | --- |
| `onComplete` sau nhiều chunks | Có | Callback hoàn tất theo contract, nếu dữ liệu đủ để tổng hợp | Kiểm tra response/text trước khi công nhận |
| `onComplete` với `Flux.empty()` | Không | **Không được giả định** có một assistant message hữu ích | Ghi trạng thái `EMPTY` ở tầng nghiệp vụ |
| `onError` | Có thể có một phần | **Không**: không mặc định đã có final callback | Theo dõi lỗi và trạng thái memory |
| `cancel` (người dùng đóng SSE/HTTP) | Có thể có một phần | **Không**: chưa thể coi là response hoàn chỉnh | Ghi nhận `CANCELLED`, tránh lưu partial answer như hoàn tất |
| Retry/subscribe lại cùng `Flux` | Có thể gọi lại model | Không phải hành vi replay cache mặc định | Idempotency và giới hạn model calls |

**Aggregator là tiện ích quan sát trong một stream, không phải transaction manager.** Ngay cả khi một chunk văn bản đã được gửi cho người dùng, model hoặc repository vẫn có thể gặp lỗi trước khi một lượt hoàn tất. Không báo thành công chỉ vì callback thấy một vài ký tự text.

### 7.1. Quan sát kết thúc luồng mà không lộ nội dung

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

// Thông tin requestId được xác định tại service và không chứa PII.
Flux<String> response = chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .stream()
        .content()
        .doOnError(ex -> audit.recordFailure(requestId, ex.getClass().getSimpleName()))
        .doFinally(signal -> {
            if (signal == SignalType.ON_COMPLETE) {
                audit.recordTermination(requestId, "COMPLETE");
            }
            else if (signal == SignalType.CANCEL) {
                audit.recordTermination(requestId, "CANCEL");
            }
            else if (signal == SignalType.ON_ERROR) {
                audit.recordTermination(requestId, "ERROR");
            }
        });
```

`audit` ở ví dụ là dịch vụ tự định nghĩa, **không phải API Spring AI**. Không log `ex.getMessage()` tùy tiện vì lỗi provider có thể chứa prompt, URL, metadata hoặc thông tin nhạy cảm. `ON_COMPLETE` chỉ cho biết publisher kết thúc bình thường, **không chứng minh** dữ liệu đã được commit vào mọi repository.

### 7.2. Tránh subscribe hai lần

Mẫu sai:

```java
Flux<ChatResponse> chunks = chatModel.stream(prompt);

chunks.subscribe(chunk -> logChunk(chunk)); // Lần subscription thứ nhất
return chunks;                               // HTTP layer subscribe lần hai
```

Với một publisher cold, mỗi subscription có thể kích hoạt **một yêu cầu model riêng**, làm chi phí tăng, response khác nhau và memory ghi trùng. Không dùng `subscribe()` chỉ để quan sát; hãy chèn `doOnNext`, `doOnError`, `doFinally` hoặc aggregator vào **cùng một pipeline** rồi để HTTP adapter quản lý subscription.

Khi cần gửi chunks tới SSE/HTTP, việc thực hiện callback side-effect chậm hoặc blocking trên đường streaming có thể làm tăng latency. Giữ callback nhẹ, giới hạn queue và dùng scheduler riêng nếu cần thao tác DB/metric blocking.

## 8. Kết hợp MessageChatMemoryAdvisor với ChatClientMessageAggregator

Ở Spring AI 2.0.x, `MessageChatMemoryAdvisor` thường thực hiện:

1. Trong bước **before**: tải message cũ theo `ChatMemory.CONVERSATION_ID` và ghi USER hiện tại vào memory.
2. Khi stream xuống model: chuyển `Flux<ChatClientResponse>` qua **`ChatClientMessageAggregator`**.
3. Sau khi có response tổng hợp: chạy bước **after** để thêm assistant output vào `ChatMemory`.

```mermaid
sequenceDiagram
    participant UI as UI/SSE subscriber
    participant Advisor as MessageChatMemoryAdvisor
    participant Memory as ChatMemory
    participant Agg as ChatClientMessageAggregator
    participant LLM as Model
    UI->>Advisor: Stream request + conversationId
    Advisor->>Memory: get + add(USER)
    Advisor->>LLM: nextStream
    LLM-->>Agg: Chunk 1
    Agg-->>UI: Chunk 1
    LLM-->>Agg: Chunk 2
    Agg-->>UI: Chunk 2
    LLM-->>Agg: onComplete
    Agg->>Advisor: Aggregated ChatClientResponse
    Advisor->>Memory: add(ASSISTANT)
    Note over Memory: Lưu assistant phụ thuộc kết quả và repository
```

**Điều kiện trước tiên:** mọi request dùng memory advisor phải có conversation ID hợp lệ, được backend kiểm tra quyền sở hữu:

```java
ChatMemory memory = MessageWindowChatMemory.builder()
        .maxMessages(10)
        .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
        .build();

Flux<String> answer = client.prompt()
        .user("Bài trước tôi học gì?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .stream()
        .content();
```

**Không cần gọi aggregator trực tiếp** chỉ để `MessageChatMemoryAdvisor` hoạt động: Advisor đã có pipeline xử lý streaming. Việc gắn thêm aggregator ở service **chỉ phù hợp** khi bạn muốn metric/observability riêng; không nên dùng callback thứ hai để ghi lại cùng lượt vào memory.

### 8.1. Vì sao USER có thể còn khi stream thất bại?

`before()` thường ghi USER **trước khi model bắt đầu sinh output**. Nếu publisher gặp lỗi hoặc bị client hủy giữa chừng, callback tổng hợp final có thể không chạy, và ASSISTANT chưa được lưu. Như vậy cửa sổ có thể có USER “mồ côi”.

Giả sử memory gần đầy:

```text
Trước: SYSTEM | U1 A1 | U2 A2
Trong before của stream: thêm U3
Sau khi cắt: SYSTEM | U2 A2 | U3
Stream lỗi: không có A3 hoàn chỉnh
```

Một request thất bại đã có thể làm eviction U1/A1. **Đừng gọi `memory.clear(conversationId)` để rollback**: lệnh này xóa cả hội thoại. Nếu sản phẩm yêu cầu chỉ lưu cặp USER/ASSISTANT thành công, cần workflow commit theo lượt hoặc session/event store có trạng thái và điều phối thứ tự — aggregator **không tự cung cấp** chức năng đó.

### 8.2. Ghi assistant nào vào memory?

Phần aggregation tạo response ở tầng ChatClient; Advisor quyết định sử dụng output của `ChatResponse` để thêm vào `ChatMemory`. Những điều cần test:

- Response rỗng hoặc không có generation có thể không sinh assistant mới.
- Một `AssistantMessage` tồn tại nhưng text trống có thể vẫn bị đưa vào memory; đừng suy rằng aggregator tự lọc.
- Tool call hoặc media có thể không có text nhưng vẫn có payload quan trọng; không dùng duy nhất `getText().isBlank()` làm tiêu chí khi ứng dụng hỗ trợ tool/multimodal.
- Một số repository truyền thống không lưu đầy đủ tool-call messages; aggregator không khắc phục được giới hạn serialization của repository.
- Khi có nhiều generations, cần xác định chính sách chọn candidate cho UI và memory.

## 9. Tool calling: không chỉ nối chuỗi ký tự

Trong một vòng gọi tool, model có thể stream **các phần arguments** theo nhiều chunk, rồi mới trả tool-call hoàn chỉnh. Tự làm:

```java
StringBuilder text = new StringBuilder();
chunkStream.doOnNext(chunk ->
        text.append(chunk.getResult().getOutput().getText()));
```

không khôi phục đúng các field như tool call ID, function name, JSON argument chunks và trạng thái kết thúc. Khi cần tool execution, sử dụng `ToolCallingAdvisor` hoặc `ToolCallingManager` theo API phiên bản, và aggregation được thiết kế cho dạng response tương ứng.

| Tình huống | Tầng phù hợp | Lưu ý |
| --- | --- | --- |
| Tự gọi `ChatModel.stream(prompt)` và xử lý tool loop | `MessageAggregator` + kiểm tra `ChatResponse.hasToolCalls()` | Cần quản lý prompt/tool results, retry và trạng thái |
| Dùng `ChatClient`, tự điều khiển tool loop ở ngoài | `ChatClientMessageAggregator` với `chatClientResponse()` | Preserve Advisor context; tránh tool auto-execution chạy trùng |
| Để Spring AI quản lý tool loop mặc định | `ToolCallingAdvisor` | Thường **không cần** tự viết aggregator |
| Có memory advisor mặc định | `MessageChatMemoryAdvisor` ở ngoài tool loop | Memory thường chỉ ghi USER và final ASSISTANT |

**Theo tài liệu 2.0**, `MessageChatMemoryAdvisor` mặc định ưu tiên `Ordered.HIGHEST_PRECEDENCE + 200`, còn `ToolCallingAdvisor` ưu tiên `HIGHEST_PRECEDENCE + 300`. Như vậy memory nằm **ngoài** tool loop, thường chỉ lưu final user/assistant, không ghi mọi tool event trung gian. Việc thay đổi order để đưa memory vào trong loop chỉ phù hợp khi repository và workflow hỗ trợ đầy đủ các message tool.

Các phiên bản mới có logic aggregation phức tạp hơn cho các **content parts** và tool-call argument deltas. Ví dụ Javadoc Spring AI 2.1 nêu cơ chế ghép theo content-block index; do đó một custom aggregator tự nối text rất dễ khác hành vi của bản thư viện. **Kiểm tra tag Javadoc đang dùng** nếu ứng dụng cần replay chính xác tool calls, reasoning hoặc dữ liệu đa phương tiện.

## 10. ChatModel, ChatClient hay Session Memory?

Không phải mọi request streaming đều cần cùng cấp aggregation:

| Kiến trúc | Dữ liệu quan sát | Utility phù hợp | Cách lưu memory |
| --- | --- | --- | --- |
| `ChatModel` trực tiếp | `ChatResponse` từ model | `MessageAggregator` | Tự thiết kế hoặc không lưu |
| `ChatClient` với custom `StreamAdvisor` | `ChatClientResponse` có context | `ChatClientMessageAggregator` | Advisor/service quản lý |
| `ChatClient` có `MessageChatMemoryAdvisor` | Chuỗi request/response có ChatMemory | **Advisor dùng aggregator nội bộ** | ChatMemoryRepository nhận lượt theo chính sách |
| `ChatClient` có `VectorStoreChatMemoryAdvisor` | Truy hồi/ghi semantic memory qua vector store | Tùy pipeline Advisor | Không tự đổi thành chronological chat history |
| Spring AI **2.1.x Session Memory** | Session events và view của lịch sử | Session advisors có cơ chế streaming riêng | Quản lý event log/compaction theo contract Session Memory |

Từ Spring AI **2.1.0**, `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` truyền thống được đánh dấu **deprecated**, hướng thay thế là **Session Memory**. Tuy nhiên, việc chọn giữa `MessageAggregator` và `ChatClientMessageAggregator` **vẫn dựa vào kiểu `Flux`** — đây là một vấn đề khác với quyết định dùng memory API nào.

Trong thiết kế có Vector Store, một câu trả lời được aggregate thành công **không đồng nghĩa** mọi embedding đã được index hay toàn bộ memory đã nhất quán; write của vector store cũng có trạng thái lỗi, trễ index và chính sách xóa riêng. Đừng dùng callback aggregate làm bằng chứng “mọi dữ liệu đã lưu”.

## 11. Kiểm thử aggregator không cần gọi model thật

Unit test của aggregator có thể dùng `Flux.just(...)` giả lập các chunk. Không cần API key, không cần kết nối model và không cần mở SSE endpoint.

### 11.1. JUnit 5 + Reactor StepVerifier cho MessageAggregator

Ví dụ tạo hai `ChatResponse` có một phần text mỗi lần:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.model.MessageAggregator;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class ModelAggregatorTest {

    @Test
    void forwardsChunksAndBuildsFullResponse() {
        ChatResponse part1 = new ChatResponse(
                List.of(new Generation(new AssistantMessage("Xin "))));
        ChatResponse part2 = new ChatResponse(
                List.of(new Generation(new AssistantMessage("chào"))));

        AtomicReference<ChatResponse> aggregate = new AtomicReference<>();
        Flux<ChatResponse> forwarded = new MessageAggregator()
                .aggregate(Flux.just(part1, part2), aggregate::set);

        // Cả hai chunk vẫn được phát cho downstream.
        StepVerifier.create(forwarded)
                .expectNextCount(2)
                .verifyComplete();

        assertNotNull(aggregate.get());
        assertNotNull(aggregate.get().getResult());
        assertEquals("Xin chào",
                aggregate.get().getResult().getOutput().getText());
    }
}
```

**Điều kiện của test:** kiểm tra theo API Spring AI 2.0.x, với các chunk chỉ có text đơn giản. Đây không phải test đủ cho tool calls, media, reasoning hoặc metadata usage. Trong bản triển khai thực, cần tái tạo format chunk của provider để xác nhận aggregator nối đúng payload mà provider đó phát.

### 11.2. Kiểm tra wrapper ChatClientResponse

`ChatClientMessageAggregator` dùng kiểu có thêm `context`. Có thể kiểm tra việc callback nhận đúng **kiểu response tổng hợp**, mà không cần ChatClient thật:

```java
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;
import org.springframework.ai.chat.client.ChatClientMessageAggregator;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

ChatResponse a = new ChatResponse(
        List.of(new Generation(new AssistantMessage("Spring "))));
ChatResponse b = new ChatResponse(
        List.of(new Generation(new AssistantMessage("AI"))));

Flux<ChatClientResponse> source = Flux.just(
        new ChatClientResponse(a, Map.of("requestId", "test-001")),
        new ChatClientResponse(b, Map.of("requestId", "test-001")));

AtomicReference<ChatClientResponse> finalResponse = new AtomicReference<>();
Flux<ChatClientResponse> observed =
        new ChatClientMessageAggregator()
                .aggregateChatClientResponse(source, finalResponse::set);

StepVerifier.create(observed)
        .expectNextCount(2)
        .verifyComplete();

assertNotNull(finalResponse.get());
assertNotNull(finalResponse.get().chatResponse());
assertEquals("Spring AI",
        finalResponse.get().chatResponse()
                .getResult().getOutput().getText());
```

Khi đưa test này vào project, đặt assertions trong phương thức `@Test`. `requestId` là metadata do **ứng dụng tự thêm** vào context của ví dụ; không phải Spring AI tự tạo. Nếu cần kiểm chứng cách context được gom qua nhiều Advisor, hãy có integration test với chuỗi thật, thay vì suy từ các wrapper tự dựng.

### 11.3. Ma trận kiểm thử nên có

| Ca | Luồng giả lập | Kỳ vọng cần kiểm tra |
| --- | --- | --- |
| Một chunk | `Flux.just(c1)` | Forward 1 chunk; callback có response tương ứng |
| Nhiều text chunks | `Flux.just(c1,c2,c3)` | Forward đúng số chunk; text tổng hợp đúng |
| Response rỗng | `Flux.empty()` | Không tự coi là assistant hoàn chỉnh; kiểm tra behavior đúng version |
| Có `onError` | `Flux.concat(Flux.just(c1), Flux.error(error))` | Downstream thấy error; không tự ghi final success |
| Client hủy subscription | `Flux.never()` kết hợp phép kiểm cancel | Không báo đã hoàn thành khi chưa complete |
| Trùng subscription | Hai subscriber trên cùng cold publisher | Phát hiện nguy cơ gọi model hai lần |
| Nhiều generation | Provider trả nhiều candidate | Giữ đúng cấu trúc/không ghép sai candidate |
| Tool-call arguments streaming | Chunk tool call từng phần | Không mất ID hoặc JSON arguments hoàn chỉnh |
| Metadata/usage ở chunk cuối | Finish reason/token usage chỉ phát cuối | Aggregate đúng theo provider/version |
| Nhiều request song song | Hai conversation ID | Không trộn callback, context hoặc nội dung giữa request |
| Memory advisor | Stream hoàn tất và query `ChatMemory.get` | Một lượt hoàn chỉnh theo hành vi version |
| Memory + stream cancel | Hủy giữa chừng rồi query memory | Không mặc định có final ASSISTANT |

**Cách đánh giá đúng:** phân biệt *số chunks gửi ra* với *số assistant messages còn lại trong ChatMemory*. Một stream có 100 chunks vẫn nên được coi là **một lời đáp logic** khi đã tổng hợp thành công, thay vì 100 lượt hội thoại.

## 12. Thiết kế SSE và retry không làm phát sinh hai lời gọi model

Một REST controller muốn stream text có thể trả trực tiếp một `Flux<String>`, để Spring WebFlux/SSE adapter subscribe một lần:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
class LearningStreamController {
    private final ChatClient chatClient;

    LearningStreamController(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    @GetMapping(value = "/learning/stream",
            produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    Flux<String> stream(
            @RequestParam String question,
            @RequestParam String threadId) {

        // Minh họa cơ chế streaming. Production PHẢI xác thực user,
        // kiểm tra quyền thread và lấy canonical conversationId từ backend.
        String conversationId = threadId;

        return chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, conversationId))
                .stream()
                .content();
    }
}
```

**Ví dụ controller cố tình tối giản**, không phải endpoint đủ an toàn để triển khai production. Trên hệ thống thật, không được dùng trực tiếp `threadId` từ client làm conversation ID trước khi xác thực/quyền sở hữu. Nên đưa kiểm tra quyền vào service và chỉ stream sau khi đã xác minh user–tenant–thread.

Ngoài ra, không gọi `subscribe()` thủ công rồi trả lại cùng `Flux`. Nếu cần đo số chunks, dùng `doOnNext` với counter riêng của mỗi request; nếu cần tổng hợp để log độ dài, dùng aggregator ở **đúng tầng**. Đừng ghi từng chunk vào repository.

### 12.1. Nếu mạng đứt và trình duyệt retry?

Giả sử lần đầu đã phát 30 chunks, sau đó SSE ngắt. Một request mới có thể gọi model lần nữa. Không có bảo đảm bản sinh mới trùng bản cũ hoặc nhà cung cấp chưa tính phí lần trước.

Để quản lý:

- Gán `requestId`/`turnId` cho mỗi lượt logic, **khác** `conversationId`.
- Lưu trạng thái `PENDING / SUCCEEDED / FAILED / CANCELLED` theo requestId.
- Không coi hai câu hỏi text giống nhau luôn cùng một request logic.
- Đặt giới hạn retry/backoff, timeout và ngân sách chi phí.
- Nếu ứng dụng cho phép resume, thiết kế event buffer/replay và cursor có thời hạn. Aggregator **không tự là bộ nhớ phát lại SSE**.
- Khi memory advisor đã ghi USER trước lỗi stream, retry cần xử lý chống lưu trùng và khôi phục/đánh dấu lượt thất bại theo nghiệp vụ.

Một `ChatMemoryRepository` được dùng qua nhiều instance không tự tuần tự hóa read–modify–write của cùng conversation. Nếu hai request đến đồng thời, cần điều phối theo ID (queue, optimistic concurrency, transaction hoặc khóa phân tán phù hợp), không trông chờ aggregator giải quyết lost update.

## 13. Quyền riêng tư, ngữ cảnh và chi phí khi aggregate

Callback nhìn thấy **response hoàn chỉnh**, đôi khi còn mang tool arguments, dữ liệu truy hồi hoặc metadata của provider. Nó có thể chứa nhiều thông tin nhạy cảm hơn một chunk ngắn.

**Nguyên tắc quan sát:**

- Chỉ log tên Advisor, requestId đã ẩn danh, thời lượng, số chunks, số ký tự/token nếu thực sự cần.
- Không ghi nguyên `ChatClientResponse.toString()` vào log production: wrapper có thể chứa `context` với dữ liệu nội bộ.
- Không ghi toàn bộ câu trả lời vào metric label; cardinality và rủi ro lộ PII sẽ tăng.
- Nếu lưu transcript đầy đủ cho sản phẩm, dùng kho event có phân quyền/retention, không dùng `ChatMemory` hoặc callback aggregator làm kho audit ngẫu nhiên.
- Khi có `VectorStoreChatMemoryAdvisor`, semantic memory được index bằng cơ chế riêng: xóa khỏi short-term ChatMemory **không tự xóa** document vector.
- Nếu kết quả chứa tool call/media hoặc reasoning, bảo đảm policy quyết định có được lưu các phần đó hay không.

**Ngân sách token và tài nguyên:**

Aggregator phải tích lũy trạng thái đủ để tạo kết quả cuối. Với câu trả lời rất dài hoặc nhiều parts, cần đánh giá bộ nhớ và thời gian sống của mỗi subscription. Tránh tự tạo thêm `collectList()`, `StringBuilder` và nhiều aggregator song song cho cùng stream nếu không cần: bạn sẽ giữ **nhiều bản sao** câu trả lời trong RAM.

Nếu provider gửi token usage/finish reason, đọc từ response tổng hợp **khi có**; không suy ra rằng `text.length()` chính là số token. Theo dõi token input/output và số model calls từ API provider/observability được hỗ trợ, kết hợp chi phí embedding khi dùng vector memory.

## 14. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Import `ChatClientMessageAggregator` không tồn tại | Dùng Spring AI 1.x hoặc module sai | Đối chiếu BOM, classpath và upgrade notes |
| `MessageAggregator.aggregateChatClientResponse` không compile | Dùng Spring AI 2.0+ sau khi method được chuyển | Đổi sang `ChatClientMessageAggregator` |
| `aggregate` nhận sai Flux generic | Đưa `ChatClientResponse` vào API `ChatResponse` hoặc ngược lại | Chọn class theo input type |
| Người dùng chỉ nhận một message ở cuối | Ứng dụng tự `collectList()`/`reduce()` trước HTTP response | Forward chunks; aggregate bằng callback ngoài luồng |
| Callback không được gọi | Chưa subscribe, có error/cancel hoặc stream rỗng | Kiểm tra Reactor signals, đừng giả định success |
| Model bị gọi hai lần | Subscribe nguồn hai lần | Tạo một pipeline duy nhất và một subscriber chính |
| Memory chứa rất nhiều assistant messages | Ghi từng chunk vào `ChatMemory` | Chỉ lưu final message qua Advisor hoặc commit logic phù hợp |
| Memory thiếu final assistant sau cancel | USER đã ghi trước model, stream không complete | Quản lý trạng thái lượt, không giả định rollback |
| Tool arguments sai/thiếu ID | Tự nối text thay vì dùng aggregator/tool APIs | Dùng mechanism tool calling có hỗ trợ phiên bản |
| Text đầy đủ nhưng usage bằng 0 | Provider không gửi usage hoặc gửi khác chỗ | Kiểm tra metadata/phiên bản/model, không ước lượng tùy tiện |
| Log gây lộ conversation | Callback log nguyên response/context | Ghi metadata tối thiểu và áp dụng masking/retention |
| Hai người dùng thấy memory nhau | Dùng chung conversation ID, thiếu quyền sở hữu | Canonical ID theo tenant/user/thread, kiểm tra ACL |

## 15. Bài tập thực hành

**Tình huống:** Một trợ giảng Java dùng `ChatClient.stream()` để trả về văn bản theo thời gian thực. Nó có `MessageChatMemoryAdvisor` giữ 10 message gần nhất, một custom Advisor ghi độ dài câu trả lời và thỉnh thoảng gọi tool lấy dữ liệu học tập.

1. Cho luồng trả các chunks `"Tôi "`, `"đang "`, `"học Spring AI"`. Giải thích vì sao lưu mỗi chunk như `AssistantMessage` là sai và kết quả tổng hợp mong đợi là gì.
2. Viết hai đoạn khai báo, một cho `Flux<ChatResponse>` từ `ChatModel` và một cho `Flux<ChatClientResponse>` từ `ChatClient`. Chọn đúng aggregator cho từng đoạn.
3. Một project Spring AI 1.x có `new MessageAggregator().aggregateChatClientResponse(...)`. Đổi code/import sang 2.0.x mà không thay đổi loại `Flux`.
4. Viết `StreamAdvisor` dùng `ChatClientMessageAggregator` để đo số ký tự của final response; chỉ ghi metric chứ không lưu nguyên answer.
5. Giả sử stream bị `onError` sau hai chunks. Tại sao callback aggregate không được coi là bằng chứng lưu thành công? Kiểm tra memory sau lỗi theo chính sách nào?
6. Giả sử frontend tự subscribe rồi controller lại trả cùng `Flux` cho HTTP adapter. Giải thích nguy cơ gọi model hai lần và sửa pipeline.
7. Khi stream chứa tool-call argument deltas, vì sao không thể chỉ nối `getText()` để quyết định tool cần chạy?
8. Thiết kế test phân biệt `COMPLETE`, `ERROR`, `CANCEL`, `EMPTY` và nhiều generations; trong trường hợp nào cần test backend repository thật?
9. Với hai tenant dùng cùng `ChatClient`, bạn sẽ cấp conversation ID, ngăn leak và đặt giới hạn chi phí/retention thế nào?

**Đối chiếu câu 1–3:** câu trả lời hoàn chỉnh là “Tôi đang học Spring AI”, memory cần một `AssistantMessage` hoàn chỉnh thay vì ba chunk; `MessageAggregator.aggregate(...)` nhận `Flux<ChatResponse>`; `ChatClientMessageAggregator.aggregateChatClientResponse(...)` nhận `Flux<ChatClientResponse>` từ Spring AI 2.0.x.

## 16. Checklist trước khi dùng trong sản phẩm

- [ ] Đã xác định đúng Spring AI version và module chứa aggregator.
- [ ] Biết input là `Flux<ChatResponse>` hay `Flux<ChatClientResponse>`.
- [ ] Không gọi API `aggregateChatClientResponse` trên `MessageAggregator` ở 2.0.x.
- [ ] Không biến luồng chunk thành một item nếu UI cần streaming.
- [ ] Có đúng một đường subscription chính; không gọi model hai lần để quan sát.
- [ ] Không tự ghi từng chunk thành `AssistantMessage`.
- [ ] Phân biệt response đã aggregate với response đã được lưu vào memory.
- [ ] Kiểm thử `COMPLETE`, `ERROR`, `CANCEL`, `EMPTY` và kết quả có tool/media.
- [ ] Có conversation ID theo tenant/user/thread, được backend xác minh quyền.
- [ ] Có idempotency và điều phối request đồng thời cho một conversation.
- [ ] Có cơ chế log/metric không lộ prompt, context hoặc tool arguments.
- [ ] Có ngân sách token và kiểm soát chi phí khi có retry/tool/RAG.
- [ ] Đã xác minh đúng repository, retention và khả năng xóa memory/vector theo chính sách.

## 17. Tài liệu tham khảo và lưu ý phiên bản

Nguồn chính thức cho sự thay đổi API và hành vi streaming:

- [Spring AI 2.0 — Upgrade Notes: Message Aggregator Refactoring](https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html)
- [Spring AI 2.0 — Advisors API, ví dụ StreamAdvisor + ChatClientMessageAggregator](https://docs.spring.io/spring-ai/reference/2.0/api/advisors.html)
- [Spring AI 2.0.1 — Javadoc MessageAggregator](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/model/MessageAggregator.html)
- [Spring AI 2.0.1 — Javadoc ChatClientMessageAggregator](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/ChatClientMessageAggregator.html)
- [Spring AI 1.0.0-M5 — Javadoc MessageAggregator lịch sử](https://docs.spring.io/spring-ai/docs/1.0.0-M5/api/org/springframework/ai/chat/model/MessageAggregator.html)
- [Spring AI 2.0 — ChatClient streaming, chatClientResponse() và ChatResponse](https://docs.spring.io/spring-ai/reference/2.0/api/chatclient.html)
- [Spring AI — ChatModel Tool Calling, ví dụ MessageAggregator](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html)
- [Spring AI 2.0 — ToolCallingAdvisor, sử dụng ChatClientMessageAggregator](https://docs.spring.io/spring-ai/reference/2.0/api/tools/tool-calling-advisor.html)
- [Spring AI — Chat Memory: API truyền thống và Session Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — Session Memory và Streaming](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Project Reactor — Flux reference](https://projectreactor.io/docs/core/release/reference/coreFeatures/flux.html)

**Lưu ý khi nâng cấp:** với Spring AI 2.1.x, các API `ChatMemory` và `MessageChatMemoryAdvisor` truyền thống đã được đánh dấu deprecated để hướng đến Session Memory. Nhưng điều này **không làm hai lớp aggregator trở thành một lớp**: vẫn phải phân biệt `ChatResponse` của tầng model và `ChatClientResponse` của tầng Advisor. Với model phát các content parts có chỉ số hay tool-call deltas, đọc Javadoc đúng tag để hiểu cách ghép chi tiết.

**Kết luận:** `MessageAggregator` và `ChatClientMessageAggregator` cùng giải quyết việc **tổng hợp các phần streaming thành một response hoàn chỉnh để quan sát/xử lý**, nhưng hoạt động ở **hai kiểu dữ liệu khác nhau**. Đặc biệt từ Spring AI **2.0**, method `aggregateChatClientResponse` nằm trên `ChatClientMessageAggregator`. Aggregation không tự ghi memory, không bảo đảm retry/an toàn khi cancel và không thay thế phân quyền hay chính sách commit. Hãy để Advisor quản lý lưu ngữ cảnh hoặc tự thiết kế một workflow ghi có kiểm soát.


