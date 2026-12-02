# Triển khai StreamAdvisor mà không phá vỡ luồng phản hồi

## 1. Mục tiêu và bối cảnh

Ứng dụng học Java sử dụng `ChatClient`, `MessageChatMemoryAdvisor` và một RAG Advisor để phát câu trả lời từng phần qua HTTP/SSE. Nhóm phát triển muốn viết thêm một Advisor đo số chunk, thời lượng và lỗi của mỗi request. Cách làm tưởng như đơn giản:

~~~java
// SAI: chờ gom toàn bộ phản hồi thì không còn streaming thực sự.
return chain.nextStream(request)
    .collectList()
    .flatMapMany(Flux::fromIterable);
~~~

Đoạn code vẫn trả `Flux` nhưng **trì hoãn mọi chunk đến khi nguồn hoàn tất**, khiến người dùng không thấy token nào trong lúc mô hình đang sinh. Một lỗi khác là tự `subscribe()` để log rồi trả lại cùng `Flux`, dẫn tới **hai subscription**, hai lượt gọi mô hình hoặc hai lần cập nhật bộ nhớ.

Bài thuộc chương **Tùy biến Advisor** của module **SPRING_AI_MEMORY_ADVISORS**. Trong hệ thống này, `ChatMemory`, `ChatMemoryRepository`, các Advisor nối với `ChatClient` và bộ nhớ ngữ nghĩa qua Vector Store cùng tham gia vào vòng đời request. Vì vậy, một `StreamAdvisor` tùy biến không được vô tình phá thứ tự thông điệp, xử lý sai tín hiệu kết thúc hoặc nhân đôi các thao tác lưu/truy xuất.

Sau bài học, bạn có thể:

1. Triển khai đúng giao diện `StreamAdvisor` và gọi `StreamAdvisorChain.nextStream(request)`.
2. Quan sát chunk bằng các toán tử Reactor mà **không tiêu thụ hoặc trì hoãn** luồng.
3. Phân biệt `onNext`, `onComplete`, `onError` và `cancel`, bao gồm tác động tới SSE.
4. Dùng `ChatClientRequest.context()` một cách an toàn, không lưu trạng thái của một request vào field của Advisor dùng chung.
5. Đặt `getOrder()` phù hợp với Memory Advisor, RAG Advisor và `ToolCallingAdvisor`.
6. Chuyển tác vụ chặn luồng sang Scheduler thích hợp; tránh `block()`/`subscribe()` bên trong Advisor.
7. Quan sát phản hồi cuối bằng `ChatClientMessageAggregator` khi thật sự cần, thay vì tự `collectList()`.
8. Kiểm thử hoàn tất, lỗi, cancel, thứ tự và số lần gọi chain bằng `StepVerifier`.
9. Bảo toàn phân quyền, tính nhất quán bộ nhớ, token budget và khả năng truy xuất theo conversation ID.

> **Lưu ý phiên bản:** Các ví dụ sử dụng `ChatClientRequest`/`ChatClientResponse` và `StreamAdvisor` trong Spring AI 1.1–2.1.0, ưu tiên kiểu API hiện hành trong tài liệu Spring AI 2.1.0. Từ 2.1.0, `ChatMemory` và `MessageChatMemoryAdvisor` truyền thống được đánh dấu deprecated để hướng tới **Session Memory**; bản thân nguyên tắc thiết kế `StreamAdvisor` vẫn áp dụng. Kiểm tra dependency và JavaDoc đúng phiên bản trước khi tích hợp vào ứng dụng.

## 2. Hợp đồng StreamAdvisor: trả tiếp một Flux, không phải một String

Spring AI định nghĩa `StreamAdvisor` với các phương thức chính:

~~~java
package org.springframework.ai.chat.client.advisor.api;

public interface StreamAdvisor extends Advisor {

    Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request,
        StreamAdvisorChain chain
    );
}
~~~

Các phần quan trọng:

| Thành phần | Ý nghĩa |
|---|---|
| `ChatClientRequest` | Chứa `Prompt` và advisor context của lần gọi |
| `StreamAdvisorChain` | Chuỗi Advisor còn lại, có `nextStream(request)` |
| `Flux<ChatClientResponse>` | Các phản hồi theo luồng; có thể mang chunk, metadata, context |
| `Advisor.getOrder()` | Quyết định vị trí Advisor khi request đi vào chain |
| `Advisor.getName()` | Tên dùng cho log và observability |
| `ChatClientResponse.chatResponse()` | `ChatResponse` từ model, có thể null trong một số tình huống |
| `ChatClientResponse.context()` | Dữ liệu Advisor context truyền qua chain |

`StreamAdvisor` **không trực tiếp trả `Flux<String>`**. Kiểu `Flux<String>` mà controller nhận từ `ChatClient.stream().content()` là kết quả đã được ChatClient chuyển đổi sau quá trình xử lý Advisor.

Hành động thông thường của Advisor là:

~~~java
@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request, StreamAdvisorChain chain) {

    return chain.nextStream(request); // Pass-through, không mất chunk.
}
~~~

Nếu Advisor muốn chặn request vì chính sách, nó phải có hợp đồng xử lý rõ ràng. Với ứng dụng học về bộ nhớ hội thoại, các Advisor quan sát/tính toán nên **chuyển tiếp** request thay vì tự tạo phản hồi rỗng, vì phản hồi rỗng có thể khiến controller và Memory Advisor hiểu sai trạng thái.

## 3. Phản hồi streaming đi qua chuỗi Advisor như thế nào?

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as ChatClient
    participant O as StreamAdvisor tùy biến
    participant M as Memory/RAG Advisor
    participant L as ChatModel
    U->>C: prompt + conversationId
    C->>O: ChatClientRequest
    O->>M: chain.nextStream(request)
    M->>L: Prompt đã có context
    L-->>M: ChatResponse chunk 1
    M-->>O: ChatClientResponse chunk 1
    O-->>C: Cùng chunk 1
    C-->>U: delta 1
    L-->>M: ChatResponse chunk 2
    M-->>O: ChatClientResponse chunk 2
    O-->>C: Cùng chunk 2
    C-->>U: delta 2
    L-->>M: finish / completion
    M-->>O: Chunk kết thúc nếu có
    O-->>C: Chuyển tiếp không đổi
    C-->>U: Kết thúc luồng
~~~

Sơ đồ là **luồng khái niệm**, không bắt buộc tất cả provider đều phát cùng số chunk, cùng finish reason hoặc luôn có một chunk cuối chứa nội dung. Đối với tool calling, một request của người dùng còn có thể gây nhiều vòng gọi model.

Một StreamAdvisor chỉ đo số chunk phải giữ những bất biến:

- **Đúng số phần tử đi qua**, nếu không được giao nhiệm vụ filter.
- **Đúng thứ tự** giữa các chunk.
- **Không thay `ChatResponse` hoặc advisor context** một cách vô ý.
- **Không phát lại phần tử** khi gặp lỗi.
- **Không biến lỗi/cancel thành success** trừ khi giao thức ứng dụng chủ động yêu cầu.
- **Không tạo subscription phụ** chỉ để logging.
- **Không bắt nguồn mô hình phải đợi kết quả đã gom đủ** trước khi gửi chunk đầu tiên.

## 4. Mẫu an toàn: StreamAdvisor quan sát, không sửa dữ liệu

Đây là ví dụ Java hoàn chỉnh cho Advisor chỉ ghi nhận **số chunk**, **thời lượng** và **tín hiệu kết thúc**. Nó không ghi nội dung prompt, câu trả lời hoặc conversation ID vào log.

~~~java
import java.util.concurrent.atomic.AtomicInteger;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;

import reactor.core.publisher.Flux;

public final class StreamMetricsAdvisor implements StreamAdvisor {

    private static final Logger log =
        LoggerFactory.getLogger(StreamMetricsAdvisor.class);

    private final int order;

    public StreamMetricsAdvisor(int order) {
        this.order = order;
    }

    @Override
    public String getName() {
        return "StreamMetricsAdvisor";
    }

    @Override
    public int getOrder() {
        return this.order;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request, StreamAdvisorChain chain) {

        // Biến cục bộ được tạo cho từng subscription.
        return Flux.defer(() -> {
            AtomicInteger chunks = new AtomicInteger();
            long startedAt = System.nanoTime();

            return chain.nextStream(request)
                .doOnNext(response -> chunks.incrementAndGet())
                .doOnError(error ->
                    log.warn("stream failed, type={}",
                        error.getClass().getSimpleName()))
                .doOnCancel(() ->
                    log.debug("stream subscription cancelled"))
                .doFinally(signal ->
                    log.info("stream ended, signal={}, chunks={}, elapsedMs={}",
                        signal, chunks.get(),
                        (System.nanoTime() - startedAt) / 1_000_000));
        });
    }
}
~~~

Điểm mạnh của cách triển khai:

1. `Flux.defer(...)` tạo bộ đếm riêng cho mỗi subscription; Advisor dùng chung không có field `chunks` để các người dùng ghi đè nhau.
2. `chain.nextStream(request)` được gọi để cho request tiếp tục đi qua các Advisor và ChatModel.
3. `doOnNext` chỉ quan sát, **không đổi hoặc bỏ `ChatClientResponse`**.
4. `doOnError` ghi nhận lỗi nhưng để lỗi tiếp tục lan truyền.
5. `doOnCancel` phân biệt subscription bị hủy với lỗi.
6. `doFinally` thấy `ON_COMPLETE`, `ON_ERROR` hoặc `CANCEL`, phục vụ metrics/cleanup nhẹ.

**Cảnh báo:** `defer` không làm việc re-subscribe cùng một luồng trở nên an toàn về nghiệp vụ. Nếu caller dùng `retry` hoặc tự subscribe hai lần, chuỗi Advisor và model có thể bị gọi lại. Với ứng dụng có Memory Advisor, điều đó có thể dẫn tới nhân đôi chi phí hoặc trạng thái hội thoại sai. Thiết kế cần bảo đảm một request nghiệp vụ có đúng số subscription dự kiến.

### 4.1. Dùng số thứ tự Advisor có chủ đích

~~~java
import org.springframework.core.Ordered;

var metricsAdvisor = new StreamMetricsAdvisor(
    Ordered.HIGHEST_PRECEDENCE + 100
);
~~~

Ở Spring AI 2.1.x, `ToolCallingAdvisor.DEFAULT_ORDER` mặc định gần `HIGHEST_PRECEDENCE + 300`. Đặt metrics Advisor **trước** tool loop giúp đo một lượt ở mức người dùng, thay vì một lần cho mỗi vòng tool.

Nếu đặt Advisor **sau** một Advisor có khả năng gọi lại phần còn lại của chain, như `ToolCallingAdvisor` hoặc validation/retry Advisor, nó có thể được thực thi nhiều lần trong một request. **Không xem số lần chạy Advisor là số request người dùng** khi chưa xét thứ tự.

## 5. Đăng ký vào ChatClient và gọi streaming

Giả sử Spring Boot đã cấu hình `ChatModel` và `ChatMemory` tương thích:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.core.Ordered;

ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(
        new StreamMetricsAdvisor(Ordered.HIGHEST_PRECEDENCE + 100),
        MessageChatMemoryAdvisor.builder(chatMemory).build()
    )
    .build();
~~~

Gửi một request gắn đúng conversation ID:

~~~java
import reactor.core.publisher.Flux;

String conversationId = "student-17:ai-memory-001";

Flux<String> output = client.prompt()
    .user("Hãy giải thích cách hoạt động của ChatMemoryRepository.")
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId
    ))
    .stream()
    .content();
~~~

`ChatClient.stream().content()` trả về `Flux<String>` sau khi đi qua Advisor chain. Controller WebFlux có thể trả publisher đó cho framework quản lý subscription; ứng dụng **không cần tự `subscribe()`**.

Ở Spring AI 2.1.x, dùng `MemoryAdvisor.CONVERSATION_ID` thay cho hằng số trong `ChatMemory` đã deprecated, nhưng giá trị key không đổi. Mỗi request dùng Memory Advisor cần cung cấp conversation ID; quyền đọc/ghi conversation phải được kiểm tra ở phía server trước khi model hoặc Advisor truy xuất lịch sử.

### Advisor chỉ hỗ trợ stream thì sao?

`StreamMetricsAdvisor` ở mục 4 chỉ implements `StreamAdvisor`, do đó nó phù hợp với `.stream()`. Nếu ứng dụng cũng gọi `.call()`, hãy:

- Cung cấp thêm implementation `CallAdvisor` cho cùng chức năng; **hoặc**
- Tách cấu hình ChatClient stream/non-stream; **hoặc**
- Chuyển sang `BaseAdvisor` nếu logic chỉ gồm `before/after` và không cần kiểm soát stream thủ công.

Không giả định `StreamAdvisor` đơn lẻ luôn được xử lý giống một `CallAdvisor` ở mọi đường gọi.

## 6. BaseAdvisor hay StreamAdvisor trực tiếp?

Spring AI có `BaseAdvisor` để giảm boilerplate khi chỉ muốn xử lý trước/sau request:

| Nhu cầu | Lựa chọn |
|---|---|
| Đọc metadata request, biến đổi prompt trước model và kiểm tra phản hồi cuối | `BaseAdvisor` với `before/after` |
| Quan sát từng chunk và tín hiệu lỗi/hủy | `StreamAdvisor` trực tiếp |
| Kiểm soát subscription, retry, filter hay kết nối nhiều publisher | `StreamAdvisor` trực tiếp, nhưng phải bảo toàn semantics |
| Cùng logic cho `.call()` và `.stream()` | `BaseAdvisor` hoặc implements cả `CallAdvisor` và `StreamAdvisor` |
| Nhận bản phản hồi đã gom trong streaming nhưng vẫn phát chunk ngay | `ChatClientMessageAggregator` |
| Đọc response hoàn chỉnh chỉ sau khi model kết thúc | `BaseAdvisor.after` hoặc aggregator, tùy nhu cầu và loại stream |

Với `BaseAdvisor` ở Spring AI 2.1.x:

- `before(...)` được chạy trên scheduler do `getScheduler()` quyết định; mặc định dùng bounded elastic.
- `after(...)` chỉ xử lý chunk chứa **finish reason**, thường là chunk cuối.
- Những chunk khác được chuyển tiếp không đổi.
- Khi nguồn lỗi hoặc bị cancel **trước khi xuất hiện finish reason**, không được giả định `after(...)` luôn chạy.

Nếu cần quan sát `onError` và `cancel`, `StreamAdvisor` trực tiếp với Reactor hooks dễ diễn đạt điều đó hơn.

## 7. Thứ tự Advisor ảnh hưởng bộ nhớ và RAG

Ví dụ một chain ở mức khái niệm:

~~~mermaid
flowchart LR
    Q["ChatClient request"] --> O["Metrics StreamAdvisor<br/>order thấp"]
    O --> M["Memory Advisor"]
    M --> T["ToolCallingAdvisor<br/>vòng lặp tool"]
    T --> R["RAG/Guardrail Advisor"]
    R --> L["ChatModel stream"]
    L --> R
    R --> T
    T --> M
    M --> O
    O --> S["ChatClient response"]
~~~

**Số `getOrder()` nhỏ hơn chạy trước khi request đi vào**, nhưng chạy sau khi response đi ra. Đặt số bằng nhau cho hai Advisor không bảo đảm thứ tự ổn định.

Trong Spring AI 2.1:

- `MessageChatMemoryAdvisor` mặc định ở ngoài tool loop, thường chỉ thấy user message đầu và assistant final.
- `ToolCallingAdvisor` có thể chạy nhiều vòng model → tool → model.
- Một Advisor đặt sau tool loop có thể được gọi lại ở từng vòng.
- RAG Advisor đặt bên trong tool loop có thể truy xuất lại tài liệu nhiều lần nếu không được kiểm soát.
- Advisor quan sát nằm trước tất cả vòng lặp phù hợp hơn để đếm **một attempt phía người dùng**.

Tránh thay `order` chỉ vì muốn log đẹp: thay đổi vị trí Memory Advisor có thể làm khác loại message được lưu vào `ChatMemoryRepository`. Nếu lưu cả tool calls và tool responses, cần repository hỗ trợ các loại message đó, đồng thời xét ngân sách ngữ cảnh, quyền riêng tư và chi phí.

## 8. Advisor context: truyền trạng thái đúng phạm vi

`ChatClientRequest.context()` chứa tham số request và dữ liệu mà Advisor khác truyền tới. Ví dụ một service gọi ChatClient:

~~~java
client.prompt()
    .user("Giải thích Advisor")
    .advisors(a -> a
        .param("app.stream.category", "education")
        .param(ChatMemory.CONVERSATION_ID, conversationId))
    .stream()
    .content();
~~~

Một Advisor có thể đọc:

~~~java
Object category = request.context().get("app.stream.category");
Object id = request.context().get(ChatMemory.CONVERSATION_ID);
~~~

**Advisor context không phải prompt template.** Giá trị ở `.advisors(a -> a.param(...))` không tự lấp placeholder `{category}` trong user/system prompt.

### 8.1. Không để trạng thái mỗi cuộc trò chuyện trong field

Sai:

~~~java
public final class UnsafeAdvisor implements StreamAdvisor {

    // SAI: một instance Advisor có thể phục vụ nhiều user song song.
    private String currentConversationId;
    private int chunks;

    // getName/getOrder/adviseStream bị lược bỏ để minh họa.
}
~~~

Nếu hai request A và B cùng chạy, field có thể bị ghi đè và log, quota, thống kê hoặc dữ liệu lưu tạm bị gắn nhầm conversation ID.

Đúng hơn:

- Dữ liệu **chỉ cần cho một subscription** để trong biến cục bộ tạo bởi `Flux.defer`.
- Dữ liệu cần chia sẻ **giữa các Advisor trong một request** để trong `ChatClientRequest.context()` bằng builder `request.mutate()`.
- Dữ liệu cần tồn tại **qua nhiều request** để ở một nơi lưu bền vững được phân quyền, không dựa vào context/field trong Advisor.

### 8.2. Muốn bổ sung context, tạo request mới qua builder

~~~java
String tag = "stream-observation";

ChatClientRequest enriched = request.mutate()
    .context("app.stream.tag", tag)
    .build();

return chain.nextStream(enriched);
~~~

Cách này giữ nguyên `Prompt` và các key context hiện có, thêm key có tên rõ ràng. Không tự tạo map mới chỉ chứa `app.stream.tag` rồi làm mất `MemoryAdvisor.CONVERSATION_ID` hoặc dữ liệu RAG do những Advisor khác đã gắn.

**Tránh nhét cả raw transcript hoặc token vào advisor context** chỉ để log; đó là dữ liệu nhạy cảm và có thể tồn tại trong nhiều điểm quan sát.

## 9. Biến đổi request trước stream nhưng không chặn event loop

Một Advisor tùy biến đôi khi cần truy vấn database để kiểm tra metadata, đọc chính sách hoặc lấy số liệu trước khi gọi model.

Nếu công việc đó **blocking**, không thực hiện trực tiếp trên luồng Netty/Reactor phát chunk. Spring AI đưa ra mẫu chuyển sang scheduler chuyên cho tác vụ chặn:

~~~java
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

// Trong adviseStream(...):
return Mono.fromCallable(() -> {
        // Hàm nghiệp vụ blocking; chạy trên boundedElastic.
        policyService.validateRequest(request);
        return request; // Không đổi prompt hoặc context.
    })
    .subscribeOn(Schedulers.boundedElastic())
    .flatMapMany(chain::nextStream);
~~~

`policyService.validateRequest` là **hàm do ứng dụng tự triển khai**, không phải API của Spring AI. Nếu cần kiểm tra quyền sở hữu conversation, hàm đó phải dựa vào **danh tính đã xác thực từ server** và trạng thái quyền hiện tại, không tin một `userId` tự khai trong prompt.

Điểm cần phân biệt:

- `Mono.fromCallable(...)` trì hoãn tác vụ tới lúc subscription.
- `subscribeOn(Schedulers.boundedElastic())` di chuyển quá trình thực thi blocking tới scheduler phù hợp.
- `flatMapMany(chain::nextStream)` chuyển nguyên request đã qua kiểm tra cho phần còn lại.
- Nếu kiểm tra lỗi, lỗi đi xuống `onError` và **không gọi model**.
- Nếu việc kiểm tra đã có API reactive, hãy dùng publisher reactive thay vì bọc JDBC blocking không cần thiết.

**Không gọi `.block()` bên trong `adviseStream`**. Việc chặn event loop làm tất cả kết nối streaming dùng chung tài nguyên đó chậm hoặc treo, và còn tăng nguy cơ deadlock khi code reactive phụ thuộc cùng scheduler.

## 10. Biến đổi response: giữ nguyên dữ liệu và metadata

Để đo chunk hoặc đọc thông tin response, dùng `doOnNext(...)`: nó **không thay thế** phần tử đang chảy.

~~~java
return chain.nextStream(request)
    .doOnNext(response -> {
        if (response.chatResponse() != null) {
            // Quan sát metadata an toàn, không ghi raw message.
            recordChunkObserved();
        }
    });
~~~

`recordChunkObserved()` là hàm metrics do ứng dụng cung cấp; callback phải ngắn, không blocking và không ném ngoại lệ do thiếu trường metadata.

Nếu thật sự cần gắn một dấu vào **advisor context**, có thể tạo `ChatClientResponse` mới dựa trên bản cũ:

~~~java
return chain.nextStream(request)
    .map(response -> response.mutate()
        .context("app.stream.observed", Boolean.TRUE)
        .build());
~~~

Ví dụ này dùng phương thức `mutate()` của `ChatClientResponse` để **giữ `chatResponse()` và những key context sẵn có**. Hãy cân nhắc tác động chi phí tạo object cho mỗi chunk và tránh cập nhật context trùng lặp nếu không cần.

### Tại sao không nên thao tác mù quáng trên nội dung chunk?

`ChatClientResponse` có thể mang:

- Các delta text của assistant.
- Metadata token, finish reason hoặc công cụ.
- Các thông điệp/định dạng đặc biệt phụ thuộc nhà cung cấp.
- Advisor context cần cho Memory/RAG/observability.

Một phép `map` tạo `ChatClientResponse` mới nhưng bỏ `chatResponse`, hoặc chỉ giữ chuỗi văn bản và bỏ phần còn lại, có thể làm ChatClient không biết khi nào luồng thực sự kết thúc, phá logic ghi memory hoặc mất metadata của tool calls.

Nếu yêu cầu chỉ là **quan sát**, đừng dùng `map` hoặc `flatMap` để làm biến đổi phức tạp. Chọn `doOnNext` và giữ nguyên phần tử.

## 11. Quan sát phản hồi hoàn chỉnh mà vẫn phát chunk ngay

Thỉnh thoảng bạn cần biết kết quả đã ghép xong, ví dụ ghi metric tổng số token hoặc đánh giá chất lượng cuối lượt. **Không dùng `collectList().block()` trong Advisor**; nó chặn streaming và giữ toàn bộ output trong RAM tới khi nguồn kết thúc.

Spring AI cung cấp `ChatClientMessageAggregator`:

~~~java
import org.springframework.ai.chat.client.ChatClientMessageAggregator;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;

import reactor.core.publisher.Flux;

// Trong adviseStream(...):
Flux<ChatClientResponse> upstream = chain.nextStream(request);

return new ChatClientMessageAggregator()
    .aggregateChatClientResponse(
        upstream,
        aggregated -> observeAggregatedResult(aggregated)
    );
~~~

`observeAggregatedResult` là một callback **do ứng dụng định nghĩa**. Aggregator nhận các chunk để tạo bản phản hồi tổng hợp cho callback, đồng thời **chuyển tiếp stream gốc** để caller vẫn nhận các chunk bình thường.

**Giới hạn và rủi ro:**

- Aggregation cần bộ nhớ tỷ lệ với nội dung được gom; phải xét kích thước reply và chính sách lưu.
- Không tự ý log nguyên bản phản hồi đã gom: có thể chứa dữ liệu riêng tư hoặc thông tin nội bộ.
- Callback chỉ **quan sát**; không dùng nó làm cách thay thế mọi chunk đã phát.
- Không giả định callback chạy khi luồng bị `cancel` hoặc `onError` trước kết thúc bình thường.
- Nếu cần bảo toàn tool events hoặc trạng thái full-fidelity, hãy chọn cách lưu event riêng với quyền và kích thước được kiểm soát.

Trong các bản Spring AI 2.x, lớp trên có package `org.springframework.ai.chat.client.ChatClientMessageAggregator`. Ví dụ cũ dùng `MessageAggregator.aggregateChatClientResponse(...)` thuộc API trước đó cần được cập nhật.

## 12. Các thao tác dễ phá vỡ streaming

| Thao tác | Rủi ro | Thay thế/cách dùng đúng |
|---|---|---|
| `collectList()` trước khi forward | Chờ toàn bộ response mới phát chunk | Dùng `doOnNext`; cần tổng hợp thì dùng aggregator của Spring AI |
| `block()` trong `adviseStream` | Chặn event loop và mất reactive behavior | `Mono.fromCallable(...).subscribeOn(boundedElastic)` cho việc blocking |
| `subscribe()` thủ công rồi trả cùng Flux | Tạo hai subscription và nhân đôi model calls/memory | Chỉ **return publisher**; để ChatClient/WebFlux subscribe |
| `flatMap(...)` với tác vụ async trên từng chunk | Có thể đảo thứ tự chunk | Dùng `concatMap` khi thật sự cần giữ thứ tự, hoặc tốt nhất tránh async per-chunk |
| `filter(...)` vô tình bỏ chunk | Có thể làm mất token, finish reason hoặc tool metadata | Chỉ lọc nếu hợp đồng cụ thể yêu cầu và đã kiểm thử |
| `onErrorResume(...)` trả `Flux.empty()` | Biến failure thành completion giả | Giữ `onError` hoặc tạo event lỗi có state riêng |
| `retry(...)` trên cả ChatClient stream | Có thể phát lại prompt, tool calls và ghi bộ nhớ nhiều lần | Retry có điều kiện, attempt ID và idempotency |
| `take(n)` để “giới hạn output” | Downstream hoàn tất nhưng upstream bị cancel giữa chừng | Giới hạn token ở model/config hoặc thiết kế partial output rõ trạng thái |
| `bufferTimeout(...)` không kiểm soát | Gộp chunk, tăng latency và RAM | Giới hạn buffer có mục đích, kiểm chứng SSE UX |
| `cache()/replay()` trên stream chứa dữ liệu riêng | Giữ content trong bộ nhớ, thay đổi cancel/resubscribe | Chỉ dùng khi có chiến lược retention/phân quyền |
| Ghi DB blocking trong `doOnNext` | Độ trễ tăng theo số chunk và gây nghẽn | Metrics nhẹ, batch hoặc queue có backpressure |
| Dùng field mutable chung làm accumulator | Request khác ghi đè nhau | Biến cục bộ theo subscription/request |

### 12.1. Hai subscription có phải hai lần gọi model không?

Một `Flux` được tạo bởi ChatClient thường là nguồn có hoạt động thật khi subscribe. Nếu downstream subscribe lại, việc tạo lời gọi model và các side effects ở Advisor có thể lặp lại.

Ví dụ không an toàn:

~~~java
Flux<String> chunks = client.prompt()
    .user("Hãy giải thích Reactor")
    .stream()
    .content();

chunks.subscribe(System.out::println); // Subscription 1
return chunks;                           // WebFlux có thể subscribe lần 2
~~~

Bên cạnh tăng chi phí, hai phản hồi sinh độc lập có thể không giống nhau và khiến ChatMemory chứa lịch sử không mong muốn. Với một HTTP request, hãy để WebFlux quản lý subscription; dùng Reactor hooks ngay trong publisher để đo số liệu.

## 13. Lỗi giữa luồng, cancel và hoàn tất phải được phân biệt

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Streaming: subscribe / onNext
    Created --> Failed: onError
    Created --> Cancelled: cancel
    Streaming --> Streaming: onNext
    Streaming --> Completed: onComplete
    Streaming --> Failed: onError
    Streaming --> Cancelled: cancel
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
~~~

| Tín hiệu | Nghĩa tại publisher đang quan sát | Hành vi phù hợp |
|---|---|---|
| `SignalType.ON_COMPLETE` | Luồng này đã hoàn tất bình thường | Đếm thành công **nếu** đây là luồng nguồn/model và chính sách commit đã đạt |
| `SignalType.ON_ERROR` | Luồng này thất bại | Ghi nhận lỗi, không xem partial reply là đầy đủ |
| `SignalType.CANCEL` | Subscriber không còn muốn tiếp tục | Dọn tài nguyên, kiểm soát partial response, không tự retry |
| Lỗi I/O HTTP sau vài chunk | Có thể biểu hiện cancel hoặc error tùy tầng mạng | Theo dõi tín hiệu thực tế; không đoán một loại duy nhất |

`doFinally` nhìn thấy cả ba tín hiệu nhưng chạy **sau khi tín hiệu terminal được đẩy về downstream**. Trong unit test, assertion ngay sau khi `verifyComplete()` có thể xảy ra trước side-effect của `doFinally`; dùng latch hoặc kiểm tra với cơ chế đồng bộ phù hợp.

### 13.1. Tránh “nuốt lỗi” và trả lời thành công giả

Không nên:

~~~java
return chain.nextStream(request)
    .onErrorResume(error -> Flux.empty());
~~~

Nếu model trả vài chunk rồi lỗi, dòng này khiến downstream thấy **completion bình thường**, khó phân biệt output dở dang với một câu trả lời hoàn chỉnh.

Nếu tầng HTTP cần sự kiện `error` thay vì đóng stream đột ngột, hãy thực hiện việc ánh xạ này **ở biên giao thức SSE** với trạng thái attempt độc lập. Không để `MessageChatMemoryAdvisor` hoặc một logging Advisor tự suy luận rằng tất cả chunk đã đến đủ.

### 13.2. Stop hoặc disconnect không phải rollback

Khi người dùng bấm Stop hoặc ngắt mạng, các token đã phát, tool calls đã chạy và dữ liệu từng ghi có thể vẫn tồn tại. Cancel không bảo đảm provider dừng ngay tức thì, càng không bảo đảm hoàn lại chi phí.

**Không đặt `chatMemory.clear(conversationId)` vào `doFinally`**. `doFinally` cũng chạy khi stream thành công; xóa cả hội thoại khi request kết thúc là sai ngữ nghĩa và có thể tạo race condition.

## 14. Tránh phá vỡ trạng thái ChatMemory và Session Memory

Một Memory Advisor có thể đọc lịch sử **trước** lần gọi model và cập nhật bộ nhớ khi phản hồi hoàn tất theo quy tắc nội bộ của nó. Với streaming, chi tiết “lưu user trước hay sau”, “lưu assistant khi có finish reason” và “làm gì khi cancel” phụ thuộc phiên bản và implementation.

Vì vậy, một StreamAdvisor tùy biến không nên tự giả định:

- “Có chunk đầu tiên” = `AssistantMessage` hoàn chỉnh.
- “Có một onComplete sau `take(n)`” = model đã sinh xong.
- “Lỗi” = mọi ghi vào repository tự rollback.
- “Cancel” = chắc chắn không còn bất kỳ chi phí hoặc side effect nào.
- “Có conversation ID” = user đã được phân quyền truy cập.

### 14.1. Tách generation attempt khỏi lịch sử model nhìn thấy

Đối với production, có thể dùng một bảng trạng thái nghiệp vụ:

~~~text
generation_attempt
    attempt_id         UUID
    conversation_id    UUID / String
    status             CREATED | STREAMING
                       | COMPLETED | FAILED | CANCELLED
    started_at         Timestamp
    finished_at        Timestamp nullable
    last_error_code    String nullable
    partial_ref        String nullable
    version            Number
~~~

`generation_attempt` là **thiết kế của ứng dụng**, không phải schema Spring AI tự tạo. Một request bị cancel có thể lưu bản nháp riêng với TTL và quyền phù hợp, trong khi ChatMemory/Session view cho model chỉ bao gồm nội dung đã được chính sách cho phép.

Không để logging Advisor ghi từng `ChatClientResponse` thành nhiều `AssistantMessage` độc lập: điều này dễ nhân đôi nội dung khi Memory Advisor cũng tự ghi, làm méo ranh giới lượt và đẩy `maxMessages` tới eviction sớm.

### 14.2. Cùng conversationId có nhiều luồng đồng thời

Hai request streaming chung conversation ID có thể cùng đọc history cũ rồi ghi kết quả theo thứ tự bất ngờ. Trong repository truyền thống, `saveAll(...)` thường là thao tác ghi thay thế danh sách; không bảo đảm atomic merge cho hai writer.

Cần chọn chiến lược phù hợp:

- Tuần tự hóa các request cùng ID.
- Dùng lease/lock hoặc version check có TTL trên nơi lưu bền vững.
- Chặn request mới khi conversation đã `DELETING`.
- Xác định chính sách hủy khi người dùng tiếp tục hỏi hoặc bắt đầu hội thoại mới.
- Không xem Advisor context là kho lưu trạng thái điều phối xuyên nhiều request.

Với Spring AI 2.1+, **Session Memory** cho phép xây context view từ event log, nhưng không tự loại bỏ mọi vấn đề concurrency/cancel hoặc phân quyền.

## 15. SSE và WebFlux: giữ biên truyền tải đơn giản

Một endpoint WebFlux có thể trả các đoạn text từ ChatClient:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.bind.annotation.*;
import reactor.core.publisher.Flux;

@RestController
@RequestMapping("/api/lessons")
class LessonStreamController {

    private final ChatClient client;

    LessonStreamController(ChatClient client) {
        this.client = client;
    }

    @GetMapping(path = "/stream",
                produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<ServerSentEvent<String>> stream(
            @RequestParam String conversationId,
            @RequestParam String question) {

        // DEMO: production phải xác thực và kiểm tra quyền
        // conversationId TRƯỚC khi subscribe tới Memory/RAG Advisor.
        return client.prompt()
            .user(question)
            .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
            .stream()
            .content()
            .map(chunk -> ServerSentEvent.<String>builder()
                .event("delta")
                .data(chunk)
                .build());
    }
}
~~~

Ví dụ GET chỉ dùng cho **demo không chứa dữ liệu nhạy cảm**. Trong production, nên dùng POST với JSON body để tránh để câu hỏi và conversation ID trong URL, browser history và nhiều loại access log. Dù dùng POST hay GET, server cần xác thực actor và kiểm tra quyền trước khi cho phép Advice chain đọc lịch sử.

Một `StreamAdvisor` không cần tự viết SSE framing. Nó nên trả `Flux<ChatClientResponse>` nguyên vẹn và để **HTTP layer** chuyển các chunk thành event `delta`. Các event `error/done`, cơ chế resume, idempotency và retry phải được thiết kế rõ ở tầng giao thức.

Khi SSE đã gửi header/chunk, không thể đơn giản đổi HTTP status từ 200 sang 500 nếu nguồn phát lỗi. Client phải phân biệt phần trả lời tạm thời với phản hồi đã hoàn tất.

## 16. Kiểm thử StreamAdvisor bằng StepVerifier

Nên kiểm thử **bất biến của publisher** trước khi dùng LLM thật. Các test dưới đây dùng `Mockito` để giả `StreamAdvisorChain` và `reactor-test` để kiểm tra tín hiệu.

Ví dụ dependency Maven phạm vi test:

~~~xml
<dependency>
    <groupId>io.projectreactor</groupId>
    <artifactId>reactor-test</artifactId>
    <scope>test</scope>
</dependency>

<dependency>
    <groupId>org.mockito</groupId>
    <artifactId>mockito-core</artifactId>
    <scope>test</scope>
</dependency>
~~~

### 16.1. Phải giữ nguyên số lượng và thứ tự phần tử

~~~java
import static org.mockito.Mockito.*;
import static org.junit.jupiter.api.Assertions.*;

import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.ai.chat.prompt.Prompt;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamMetricsAdvisorTest {

    @Test
    void preservesEveryChunkAndCompletes() {
        ChatClientRequest request = ChatClientRequest.builder()
            .prompt(new Prompt("test"))
            .build();

        ChatClientResponse first = ChatClientResponse.builder()
            .context(Map.of("index", 1))
            .build();

        ChatClientResponse second = ChatClientResponse.builder()
            .context(Map.of("index", 2))
            .build();

        StreamAdvisorChain chain = mock(StreamAdvisorChain.class);
        when(chain.nextStream(request))
            .thenReturn(Flux.just(first, second));

        var advisor = new StreamMetricsAdvisor(0);

        StepVerifier.create(advisor.adviseStream(request, chain))
            .assertNext(chunk -> assertSame(first, chunk))
            .assertNext(chunk -> assertSame(second, chunk))
            .verifyComplete();

        verify(chain, times(1)).nextStream(request);
    }
}
~~~

Test dùng `ChatClientResponse` với `chatResponse == null` để kiểm tra hành vi **pass-through**, không kiểm tra việc dựng delta text thực. Đây là tình huống hợp lệ cho kiểm thử lớp chuyển tiếp vì response API cho phép nullable chat response; nếu muốn thử nội dung text, hãy dựng `ChatResponse`/`Generation` tương thích phiên bản.

### 16.2. Lỗi phải đi tới Subscriber

~~~java
@Test
void propagatesErrorAfterPartialOutput() {
    ChatClientRequest request = ChatClientRequest.builder()
        .prompt(new Prompt("test"))
        .build();

    ChatClientResponse partial = ChatClientResponse.builder()
        .context("index", 1)
        .build();

    IllegalStateException failure =
        new IllegalStateException("provider unavailable");

    StreamAdvisorChain chain = mock(StreamAdvisorChain.class);
    when(chain.nextStream(request))
        .thenReturn(Flux.concat(
            Flux.just(partial),
            Flux.error(failure)
        ));

    StepVerifier.create(
            new StreamMetricsAdvisor(0).adviseStream(request, chain))
        .expectNext(partial)
        .expectErrorSatisfies(error -> assertSame(failure, error))
        .verify();
}
~~~

Nếu Advisor vô ý dùng `onErrorResume(error -> Flux.empty())`, test sẽ thất bại vì luồng hoàn tất thay vì phát lỗi.

### 16.3. Cancel không được biến thành lỗi hoặc completion giả

~~~java
@Test
void supportsCancellationAfterFirstChunk() {
    ChatClientRequest request = ChatClientRequest.builder()
        .prompt(new Prompt("test"))
        .build();

    ChatClientResponse partial = ChatClientResponse.builder()
        .context("index", 1)
        .build();

    StreamAdvisorChain chain = mock(StreamAdvisorChain.class);
    when(chain.nextStream(request))
        .thenReturn(Flux.concat(
            Flux.just(partial),
            Flux.<ChatClientResponse>never()
        ));

    StepVerifier.create(
            new StreamMetricsAdvisor(0).adviseStream(request, chain))
        .expectNext(partial)
        .thenCancel()
        .verify();
}
~~~

Để kiểm tra chính xác số callback `doFinally(SignalType.CANCEL)`, có thể thêm `CountDownLatch` hoặc observer test-only. Lưu ý callback `doFinally` có thể chạy **sau** khi downstream đã quan sát tín hiệu terminal, nên cần đồng bộ thay vì assert thời điểm thiếu chắc chắn.

### 16.4. Kiểm thử tích hợp với ChatClient và memory

Các test publisher thuần túy chưa chứng minh chuỗi ChatClient hoạt động đúng. Hãy bổ sung test dùng fake streaming `ChatModel` và repository RAM:

1. Stream thành công qua `MessageChatMemoryAdvisor`, kiểm tra số message còn lưu.
2. Stream lỗi sau hai chunk; đọc `ChatMemory.get(conversationId)` và so với quy tắc của phiên bản đang dùng.
3. Cancel giữa chừng; xác minh không có reply dở bị xem như assistant final nếu nghiệp vụ cấm.
4. Gắn một `ToolCallingAdvisor` rồi kiểm tra số lần StreamMetricsAdvisor được gọi khi thay order.
5. Thêm RAG Advisor và kiểm tra nguồn tài liệu truy xuất không bị nhân đôi.
6. Gửi hai conversation ID khác nhau; bảo đảm log/counters riêng và không đọc chéo lịch sử.
7. Đổi `stream().content()` sang `stream().chatClientResponse()` để xác nhận context/metadata được chuyển tiếp.

**Không cần gọi model trả phí để kiểm chứng Reactor logic**; dùng publisher giả lập giúp tái tạo ổn định tín hiệu completion, error và cancel.

## 17. Bảo mật, token, chi phí và khả năng quan sát

### 17.1. Quyền riêng tư

Mỗi `ChatClientResponse` có thể chứa thông tin từ hội thoại, bộ nhớ và RAG. Không log nguyên `request`/`response` hoặc tất cả chunk trong production chỉ vì ví dụ debug đơn giản. Một Advisor quan sát thường chỉ cần:

- Tên Advisor và order.
- Mã attempt/trace đã được xử lý an toàn.
- Số chunk và thời gian phản hồi.
- Loại kết thúc `ON_COMPLETE/ON_ERROR/CANCEL`.
- Loại lỗi đã chuẩn hóa, không lấy exception message có secret.

**Conversation ID không phải bằng chứng phân quyền.** Trước khi StreamAdvisor/Memory Advisor chạy, tầng server phải kiểm tra actor có quyền đọc/ghi đúng conversation ID và tenant. Với Vector Store, filter tài liệu cũng phải được tạo từ danh tính đã xác thực thay vì tin vào prompt hoặc tham số người dùng.

### 17.2. Chi phí và context budget

StreamAdvisor không tự làm prompt ngắn hơn. Nếu Memory Advisor lấy nhiều message, RAG truy xuất nhiều Document hoặc tool trả JSON dài, số token input vẫn tăng. Quan sát chunk count giúp giám sát trải nghiệm streaming, nhưng **chunk count không phải token count**.

Nếu provider cung cấp metadata usage, nên dùng `ChatResponse`/metrics chính thức để đo token đầu vào/đầu ra. Khi cancel, usage có thể chưa đầy đủ; đừng suy ra chi phí bằng số chunk đã gửi. `ChatClientMessageAggregator` có thể hỗ trợ quan sát phản hồi đầy đủ, nhưng không nên gom mọi stream chỉ để thống kê nếu không có nhu cầu tương xứng.

### 17.3. Tính nhất quán và idempotency

`doOnNext` được gọi mỗi khi upstream phát phần tử; nếu có retry hoặc nhiều subscription, side effect có thể thực hiện nhiều lần. Không gửi email, ghi giao dịch hoặc append memory trong callback của Advisor quan sát mà không có idempotency key và chính sách rollback/compensation.

Một `StreamAdvisor` tốt nên mặc định **không làm thay đổi trạng thái nghiệp vụ**. Khi bắt buộc ghi, tách actor, attempt ID, điều kiện commit và concurrency control khỏi bộ mã xử lý token.

## 18. Những lỗi thường gặp và cách chẩn đoán

| Dấu hiệu | Nguyên nhân có thể | Cách sửa |
|---|---|---|
| Người dùng chỉ thấy output khi model đã xong | Có `collectList()`/`reduce()` trước khi forward | Dùng pass-through hoặc aggregator phù hợp |
| Streaming bị treo hoặc chậm bất thường | `block()`/JDBC blocking ở event-loop | Di chuyển công việc blocking sang bounded elastic |
| Token hiển thị sai thứ tự | `flatMap` async trên từng chunk | Không async per-chunk hoặc dùng `concatMap` có kiểm soát |
| Mất chunk cuối / không lưu được memory | Có `filter`/`take` làm mất finish reason | Giữ stream nguyên vẹn, kiểm tra metadata và tín hiệu |
| Model được gọi hai lần | Advisor/caller tự `subscribe()` hai lần | Chỉ trả một publisher cho framework |
| Lỗi model biến thành success | `onErrorResume(error -> Flux.empty())` | Cho lỗi lan truyền hoặc xử lý ở SSE layer có trạng thái |
| Không phân biệt Stop với lỗi provider | Chỉ theo dõi `doOnError` | Dùng thêm `doOnCancel`/`doFinally` |
| Số attempt metric bị đếm nhiều | Advisor nằm trong tool/retry loop | Đặt order trước recursive Advisor hoặc dùng idempotency |
| Đếm chunk lẫn giữa user | Mutable field trong singleton Advisor | Đặt state trong `Flux.defer` hoặc request context |
| Memory sai conversation | Dùng sai ID hoặc xóa/mất key trong context | Dùng `request.mutate().context(...)` và kiểm tra quyền |
| JSON tool/RAG context bị ghi lặp | Advisor order hoặc callback tự ghi lại dữ liệu | Kiểm tra memory view, loại raw tool/RAG output |
| Dữ liệu đã xóa xuất hiện lại | Stream đang chạy ghi sau DELETE | Serialize theo ID, state `DELETING`, version/lease |
| Không có metadata khi stream lỗi | Provider không phát chunk kết thúc | Xử lý failure độc lập, không chờ aggregator callback |
| Log lộ hội thoại | Log raw request/response | Redact và ghi số liệu thay nội dung |

## 19. Bài thực hành

### Bài A — StreamAdvisor pass-through

Tạo `StreamMetricsAdvisor` ở mục 4 và gắn vào `ChatClient`. Gửi một câu hỏi `.stream().content()`, quan sát chunk đến từng phần. Đặt Advisor ở order trước tool loop rồi so sánh khi đặt sau.

**Tiêu chí đạt:** câu trả lời vẫn stream liên tục; không có chunk bị mất/đảo; metrics không lưu nội dung nhạy cảm.

### Bài B — Chứng minh lỗi do collectList

Thêm một lớp thử nghiệm dùng `collectList().flatMapMany(Flux::fromIterable)`. Dùng nguồn giả lập phát ba chunk cách nhau một khoảng thời gian; so sánh thời điểm chunk đầu tới downstream với Advisor an toàn.

**Tiêu chí đạt:** chỉ ra vì sao hoàn thành sau cùng không phải trải nghiệm streaming, dù method vẫn trả `Flux`.

### Bài C — Error, cancel và retry

Dùng `StepVerifier` và nguồn `Flux.concat(Flux.just(...), Flux.error(...))`, sau đó nguồn `Flux.never()` để hủy. Thêm thử nghiệm `onErrorResume` và `retry(1)` để quan sát khác biệt.

**Tiêu chí đạt:** giải thích tại sao completion của fallback không phải model success và retry có thể tạo thêm subscription/side effect.

### Bài D — Blocking authorization

Viết Advisor kiểm tra quyền theo user/tenant qua database trước model. So sánh tác vụ chạy trực tiếp trên event loop với mẫu `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic()).flatMapMany(...)`. Không cho model nhận bất kỳ dữ liệu memory nào nếu caller không có quyền.

**Tiêu chí đạt:** kiểm tra quyền chạy trước chain, không block event loop, lỗi quyền không bị biến thành trả lời thành công.

### Bài E — Memory và trạng thái cuối

Tạo ChatClient với MessageChatMemoryAdvisor và `StreamMetricsAdvisor`. Dùng fake ChatModel trả lời bình thường rồi mô phỏng lỗi/cancel sau hai chunk. Đọc repository và so với dữ liệu mà ứng dụng cho phép lưu.

**Tiêu chí đạt:** không có code `doFinally` tự xóa lịch sử, không ghi partial assistant như final và không có message trùng do observer.

### Bài F — Quan sát aggregate mà không phá stream

Thêm `ChatClientMessageAggregator` vào một Advisor thử nghiệm. So sánh số chunk/tốc độ phía caller trước và sau thay đổi. Đảm bảo callback tổng hợp không sửa chunk, không lưu full reply vào log và kiểm tra hành vi khi cancel.

**Tiêu chí đạt:** aggregator cung cấp thông tin tổng hợp khi nguồn hoàn tất mà không làm mất trải nghiệm nhận các chunk sớm.

### Câu hỏi tự kiểm tra

1. `StreamAdvisor.adviseStream` nhận và trả những kiểu dữ liệu nào?
2. Vì sao cần gọi `StreamAdvisorChain.nextStream(request)` khi muốn request đi tiếp?
3. Vì sao `doOnNext` phù hợp với logging hơn `collectList()`?
4. `doFinally` chạy với những tín hiệu nào? Có nên xóa ChatMemory ở đó không?
5. Đặt Advisor sau ToolCallingAdvisor tác động thế nào tới số lần gọi của Advisor?
6. Vì sao một instance Advisor không nên giữ `currentConversationId` trong field?
7. Tại sao `Flux.defer` không làm việc retry toàn bộ ChatClient trở nên vô hại?
8. Khi nào nên dùng `BaseAdvisor` thay `StreamAdvisor`?
9. `ChatClientMessageAggregator` có thay thế quyền truy cập hoặc event log không?
10. Tại sao `onErrorResume` cần một quy tắc nghiệp vụ riêng nếu biến lỗi thành fallback?
11. Chạy JDBC blocking ở Netty event loop có nguy cơ gì?
12. Một stream HTTP hoàn tất có bảo đảm reply đã được commit trong memory chưa?
13. Làm gì khi một request streaming vẫn chạy đúng lúc conversation bị xóa?
14. Vì sao trả `Flux<String>` từ Advisor trực tiếp là sai hợp đồng, dù ChatClient có `stream().content()`?

## 20. Tổng kết

Để triển khai **`StreamAdvisor` mà không phá vỡ luồng phản hồi**, trước tiên phải tuân thủ hợp đồng: nhận `ChatClientRequest`, gọi `StreamAdvisorChain.nextStream(request)` và trả lại `Flux<ChatClientResponse>`. Với Advisor quan sát, ưu tiên `doOnNext`/`doOnError`/`doOnCancel`/`doFinally` vì chúng không tự gom, bỏ hoặc đảo các chunk.

Không `block()` hay tự `subscribe()` bên trong Advisor; nếu có tác vụ blocking, dùng Scheduler phù hợp. Không dùng `flatMap` async làm đảo thứ tự, `collectList` trì hoãn streaming, `onErrorResume` che lỗi, hoặc `retry` không idempotency. Nếu cần phản hồi tổng hợp, cân nhắc `ChatClientMessageAggregator` nhưng vẫn chuyển tiếp chunk và xử lý trường hợp fail/cancel.

Trong ứng dụng **SPRING_AI_MEMORY_ADVISORS**, còn phải giữ nguyên conversation ID và context, đặt order có chủ đích so với Memory/RAG/ToolCallingAdvisor, bảo vệ quyền user/tenant và tránh ghi memory trùng. Streaming hiệu quả không chỉ là phát token nhanh: nó phải **giữ đúng thứ tự, đúng trạng thái kết thúc, đúng quyền và nhất quán với bộ nhớ hội thoại**.

### Tài liệu tham khảo

- [Spring AI Reference — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `StreamAdvisor`, `StreamAdvisorChain`, getOrder và streaming/non-streaming.
- [Spring AI Reference — Writing an Advisor](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/advisors/custom.html): triển khai `BaseAdvisor`, `StreamAdvisor`, context và `ChatClientMessageAggregator`.
- [Spring AI Java API — StreamAdvisor](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/client/advisor/api/StreamAdvisor.html): contract `adviseStream`.
- [Spring AI Java API — StreamAdvisorChain](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/client/advisor/api/StreamAdvisorChain.html): `nextStream`, `copy` và danh sách chain.
- [Spring AI Java API — ChatClientMessageAggregator](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/ChatClientMessageAggregator.html): phương thức tổng hợp phản hồi streaming.
- [Spring AI Reference — Chat Client](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `stream().content()`, `stream().chatResponse()` và `stream().chatClientResponse()`.
- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `MessageChatMemoryAdvisor` và lộ trình Session Memory.
- [Project Reactor — Flux Javadoc](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html): các toán tử quan sát, xử lý lỗi, Scheduler và lifecycle.
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): `StepVerifier`, test completion/error/cancellation.

