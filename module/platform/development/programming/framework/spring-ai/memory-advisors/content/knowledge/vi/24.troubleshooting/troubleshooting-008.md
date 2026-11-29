# Phản hồi streaming hiển thị nhưng không được lưu đầy đủ trong Spring AI

## 1. Dấu hiệu sự cố: giao diện thấy câu trả lời, cuộc trò chuyện sau lại “quên”

Một ứng dụng dùng `ChatClient`, `MessageChatMemoryAdvisor` và `ChatMemoryRepository` hiển thị câu trả lời theo thời gian thực qua Server-Sent Events (SSE):

```text
Người dùng:
  "Giải thích cách dùng MessageWindowChatMemory."

UI nhận lần lượt:
  "Message"
  "Window"
  "ChatMemory"
  " giúp giới hạn"
  " lịch sử hội thoại..."

UI hiển thị: "MessageWindowChatMemory giúp giới hạn lịch sử hội thoại..."

Người dùng hỏi tiếp:
  "Bạn vừa giải thích gì?"

Chatbot:
  "Tôi chưa có thông tin về câu trả lời trước."
```

Kiểm tra `chatMemory.get(conversationId)` có thể thấy **chỉ có `UserMessage`, không có `AssistantMessage`**, hoặc có một phản hồi ngắn hơn nội dung đã xuất hiện trên giao diện. Điều này khác với lỗi “model không sinh câu trả lời”: **một số chunk đã đến trình duyệt nhưng đường lưu memory không hoàn tất hoặc không giữ đúng dữ liệu**.

Đây là bài **“Phản hồi streaming hiển thị nhưng không được lưu đầy đủ”**, thuộc chương **Chẩn đoán lỗi** của module **SPRING_AI_MEMORY_ADVISORS**. Module hướng dẫn quản lý ngữ cảnh trong Spring AI bằng `ChatMemory`, `ChatMemoryRepository` và các Advisor gắn với `ChatClient`; thực hành lưu/truy xuất message, giới hạn cửa sổ, kết hợp Vector Store cho trí nhớ ngữ nghĩa và bảo vệ quyền riêng tư, chi phí, tính nhất quán.

**Mục tiêu chẩn đoán:** xác định phản hồi đã đi được đến mốc nào — **model tạo chunk, server phát chunk, client nhận chunk, publisher kết thúc, Advisor tổng hợp response, repository ghi, lần đọc tiếp theo thấy dữ liệu** — trước khi sửa mã hoặc tăng timeout một cách cảm tính.

### Sau bài này, bạn có thể

1. Giải thích vì sao `onNext` hoặc SSE hiển thị token **không đồng nghĩa** `onComplete` và commit memory thành công.
2. Phân biệt cancel, onError, stream hết sớm, short-circuit Advisor, lỗi tổng hợp và lỗi repository.
3. Đọc đúng đường streaming của `MessageChatMemoryAdvisor` và `ChatClientMessageAggregator` theo phiên bản Spring AI đang dùng.
4. Quan sát tín hiệu Reactor `doOnNext`, `doOnComplete`, `doOnError`, `doFinally` một cách an toàn.
5. Chẩn đoán việc dùng sai conversation ID, nhiều replica, repository in-memory, TTL và cửa sổ evict.
6. Không ghi từng chunk thành từng `AssistantMessage`, không tự `subscribe()` để lưu nền một cách thiếu kiểm soát.
7. Thiết kế giao thức “delta / commit acknowledged” nếu nghiệp vụ cần xác nhận đã lưu trước khi kết thúc lượt.
8. Viết test Reactor `StepVerifier` cho complete, error và upstream cancellation; test tích hợp với spy `ChatMemory`.
9. Phân biệt memory ngắn hạn, transcript lưu đầy đủ, Vector Store và Session Memory.
10. Lập runbook để xử lý, đối chiếu và ngăn lỗi tái diễn mà không làm lộ dữ liệu người dùng.

## 2. Đừng đồng nhất năm mốc “đã trả lời”

| Mốc | Bằng chứng | **Chưa chứng minh** |
| --- | --- | --- |
| **Model phát chunk** | `Flux<ChatResponse>` phát một `onNext` | Model đã hoàn tất câu trả lời |
| **Server chuyển chunk** | Controller/WebFlux phát một SSE frame | Browser đã nhận hoặc lưu câu trả lời |
| **Browser hiển thị text** | UI render một delta | Flux đã `onComplete` hoặc persistence đã commit |
| **Memory Advisor xử lý kết thúc** | Callback tổng hợp/hậu xử lý chạy | Repository đã ghi thành công trong mọi backend |
| **Repository readback đúng** | `chatMemory.get(id)` thấy `AssistantMessage` mong đợi | Full transcript, Vector Store hoặc backup đồng bộ |

Một dòng text hiện lên trên màn hình chỉ chứng minh **một đoạn dữ liệu đã đi qua đường hiển thị**. Trạng thái assistant message cuối còn phụ thuộc **tín hiệu kết thúc** và **đường ghi dữ liệu**.

Ví dụ, trình duyệt có thể hiển thị 100% text do model sinh nhưng ngắt kết nối ngay trước khi server xử lý thành công bước commit. Ngược lại, repository có thể ghi đủ response trong khi browser mất kết nối và chỉ nhận 60% các chunk.

## 3. Luồng streaming và đường lưu memory

```mermaid
sequenceDiagram
    autonumber
    participant U as Browser
    participant H as WebFlux/SSE
    participant A as MessageChatMemoryAdvisor
    participant M as ChatMemory + Repository
    participant L as ChatModel
    U->>H: POST/GET request, conversationId
    H->>A: ChatClient.prompt().stream()
    A->>M: get(id), add UserMessage
    M-->>A: history/ack
    A->>L: stream prompt
    L-->>A: onNext chunk 1
    A-->>H: chunk 1
    H-->>U: SSE delta 1
    L-->>A: onNext chunk 2
    A-->>H: chunk 2
    H-->>U: SSE delta 2
    alt Nguồn hoàn tất và callback lưu chạy thành công
        L-->>A: onComplete
        A->>M: add(id, aggregated AssistantMessage)
        M-->>A: write completed
        A-->>H: stream termination
        H-->>U: Hoàn tất theo hợp đồng giao thức
    else Error hoặc cancel trước mốc tổng hợp
        L--xA: onError / upstream cancel
        Note over A,M: Không được mặc định AssistantMessage đã lưu
        H--xU: lỗi / kết nối đóng
    end
```

Sơ đồ là **đường đi khái niệm của Memory Advisor legacy khi streaming**. Thứ tự callback cụ thể, khả năng tổng hợp và chính sách ghi khi exception/cancel phải được xác nhận với **JAR của phiên bản chạy thực tế**. Không dùng sơ đồ như cam kết rằng mọi response được lưu ngay sau khi browser thấy chunk cuối.

### Ba đường khác nhau phải quan sát

1. **Đường phát:** `ChatModel.stream` → `StreamAdvisorChain` → `ChatClient.stream().content()` → controller → SSE → UI.
2. **Đường lưu:** callback/aggregation của Memory Advisor → `ChatMemory.add(...)` → `ChatMemoryRepository.saveAll(...)`.
3. **Đường đọc lượt sau:** conversation ID đã phân quyền → `ChatMemory.get(...)` → prompt mới.

Sự cố có thể nằm ở một đường **mà hai đường khác vẫn bình thường**.

## 4. Spring AI lưu phản hồi stream như thế nào?

Theo mã nguồn `MessageChatMemoryAdvisor` legacy hiện hành, đường streaming sử dụng `StreamAdvisor`:

```java
@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request,
        StreamAdvisorChain chain) {

    Scheduler scheduler = this.getScheduler();

    return Mono.just(request)
            .publishOn(scheduler)
            .map(current -> this.before(current, chain))
            .flatMapMany(chain::nextStream)
            .transform(flux ->
                    new ChatClientMessageAggregator()
                            .aggregateChatClientResponse(
                                    flux,
                                    aggregated -> this.after(aggregated, chain)
                            ));
}
```

Đoạn này **diễn giải rút gọn các bước chính** của mã nguồn ở nhánh hiện hành, không sao chép mọi import/comment/version guard. Ý nghĩa:

- `before` đọc memory, chuẩn bị prompt và có thể ghi `UserMessage` **trước** khi model trả lời.
- `nextStream` chuyển sang phần tiếp theo của chuỗi streaming.
- `ChatClientMessageAggregator` tổng hợp các response chunk để callback `after` có dữ liệu assistant đầy đủ hơn một delta.
- `after` gọi `chatMemory.add(...)` với các assistant messages theo response đã tổng hợp.
- Nếu không đi tới nhánh callback cần thiết, hoặc callback/write ném lỗi, UI **vẫn có thể đã thấy những chunk trước đó**.

Điểm cần tra cứu là **source của đúng bản Spring AI đã khóa trong BOM**, không chỉ nhánh `main` của GitHub. Cách xử lý `onError`, `cancel`, phần tool calls và event aggregation có thể thay đổi giữa release.

### Phân biệt với `.call()`

`ChatClient.prompt().call()` thường nhận một `ChatResponse` hoàn chỉnh. `.stream()` phát nhiều sự kiện trước khi có kết quả cuối. Đừng lấy test `.call()` thành công rồi kết luận callback lưu streaming chắc chắn hoạt động.

## 5. Bốn tín hiệu Reactor: onNext, onComplete, onError và cancel

```text
Stream thành công:
  onSubscribe -> onNext(A) -> onNext(B) -> onComplete

Stream lỗi:
  onSubscribe -> onNext(A) -> onError(ex)

Stream bị hủy:
  onSubscribe -> onNext(A) -> cancel

Stream không được subscribe:
  Chưa chạy request/repository/model trong pipeline lạnh
```

| Tín hiệu | Ý nghĩa | Có nên coi là assistant hoàn chỉnh? |
| --- | --- | --- |
| `onNext` | Có một dữ liệu mới từ publisher | **Không** |
| `onComplete` | Publisher đã kết thúc bình thường | Có thể đủ điều kiện xét commit sau khi validate response |
| `onError` | Publisher kết thúc lỗi | Không mặc định; có thể giữ partial ở kho riêng |
| `cancel` | Subscriber từ chối nhận tiếp | Không; phần model/transport có thể đã xử lý ngoài ý muốn |
| Không subscribe | `Flux` là mô tả, chưa có lượt thực thi | Không |

Quan trọng: **cancel là tín hiệu điều khiển từ downstream lên upstream**, không phải một sự kiện assistant response. Nó không đảm bảo đã dừng mọi công việc ở nhà cung cấp LLM; có thể provider đã xử lý xong nhưng server không còn nhận các chunk.

## 6. Hiểu đúng doOnComplete và doFinally

Trong Reactor:

- `doOnNext` chạy khi có item.
- `doOnComplete` chạy khi **publisher tại vị trí đặt hook** nhận hoàn tất bình thường.
- `doOnError` chạy khi lỗi đi qua vị trí đặt hook.
- `doOnCancel` chạy khi subscription ở vị trí đó nhận cancel.
- `doFinally(signalType)` chạy khi complete, error **hoặc** cancel, phân biệt qua `SignalType`.

**Không được viết `doFinally(ignored -> saveAssistant())`** rồi coi đó là cách lưu phản hồi cuối, vì callback này còn chạy khi cancel hoặc error. Nó thích hợp để đo **termination reason**, giải phóng tài nguyên và cleanup theo chính sách.

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

Flux<String> observed = contentFlux
        .doOnNext(chunk -> metrics.countChunk())
        .doOnComplete(() -> metrics.countComplete())
        .doOnError(error -> metrics.countError(
                error.getClass().getSimpleName()))
        .doFinally(signal -> {
            if (signal == SignalType.CANCEL) {
                metrics.countCancel();
            }
        });
```

`metrics` là abstraction quan sát **do ứng dụng viết**. Mã chỉ minh họa vị trí hook, không phải API meter mặc định.

### Hook nằm sau take(1) có thể đánh lừa

```java
Flux<String> upstream = modelFlux
        .doFinally(signal -> logUpstreamTermination(signal));

Flux<String> downstream = upstream
        .take(1)
        .doOnComplete(() -> logDownstreamComplete());
```

Downstream của `take(1)` có thể **onComplete** trong khi upstream nhận **CANCEL**. Nếu Memory Advisor nằm trước `take(1)`, nó có thể bị hủy trước khi tổng hợp.

Do đó luôn ghi rõ **hook đang quan sát đoạn nào của pipeline**.

## 7. Triệu chứng → giả thuyết cần kiểm chứng

| Triệu chứng thực tế | Nguyên nhân cần xét đầu tiên | Bằng chứng nên tìm |
| --- | --- | --- |
| UI có vài chữ rồi dừng, memory chỉ còn user | Stream error/cancel/timeout | `doOnError`, `doFinally(CANCEL)`, gateway trace |
| UI có đủ chữ nhưng thiếu assistant trong DB | Cancel rất muộn, callback không chạy hoặc write lỗi | Terminal signal, spy `add(A)`, repo error |
| UI có đủ chữ, `get` thấy assistant nhưng thiếu phần cuối | Response aggregation, tool chunks, truncation/serialization | So sánh delta vs assistant getText/metadata |
| `get` có U/A đủ, lượt sau không nhớ | Sai conversation ID, bean/repository khác, window eviction | Log ID đã mask, bean/instance, window |
| Chỉ gặp lỗi khi streaming, `.call()` tốt | Đường `StreamAdvisor` hoặc aggregation khác | Compare call/stream với cùng fixture |
| Chỉ xảy ra khi đóng tab / bấm Stop | Subscriber cancellation | `SignalType.CANCEL` tại upstream |
| Chỉ xảy ra ở production sau deploy | Pod khác dùng in-memory repository, distributed race | Pod ID, storage backing, sticky-session giả |
| Chỉ xảy ra với tool calls | Multi-round stream, tool-result filtering, repo không hỗ trợ | Message roles/tool IDs, Advisor order |
| Phản hồi lưu được nhưng không còn sau ít phút | TTL/eviction/clear/cleanup | Config retention, timestamps, delete traces |
| Mỗi lần retry lại có thêm UserMessage | Retry không có turn ID/idempotency | Request IDs, `add(U)` counts |
| SSE bị lỗi 200 OK nhưng còn text | Headers đã gửi trước khi lỗi backend | onError sau onNext, HTTP trace |
| Lượt A bị ghi đè khi B gửi song song | Read–modify–write race | Concurrent requests cùng conversation |

Không sửa mọi hiện tượng bằng cách tăng `maxMessages` hoặc kéo dài timeout. Các nguyên nhân khác nhau đòi hỏi các phép thử khác nhau.

## 8. Quy trình chẩn đoán nhanh trong một lượt tái hiện

Hãy dùng **một conversation test mới** và một response model giả có 3 chunk. Thu thập sáu dấu hiệu:

```text
A. requestId, conversationId (opaque/masked), podId
B. Số chunks ChatClient tạo
C. Số SSE chunks controller gửi
D. Termination: COMPLETE, ERROR hoặc CANCEL
E. Memory Advisor có gọi add(assistant) không, thành công không?
F. Sau khi publisher kết thúc: chatMemory.get(id) chứa gì?
```

Diễn giải:

- **B có, C không** → controller/map/filter/gateway hoặc client transport.
- **C có, D=CANCEL** → subscriber hủy; không tự kết luận model hoặc memory “bị mất”.
- **D=COMPLETE, E không** → kiểm tra Memory Advisor có được gắn trong stream chain, aggregator hoặc short-circuit.
- **E có exception** → vấn đề persistence, serializer hoặc backend.
- **E thành công, F thiếu** → khác ID/repository instance, eviction, TTL, race hoặc read replica.
- **F đủ nhưng lượt sau quên** → request sau dùng khác conversation ID, memory không được nạp vào prompt hoặc bị Advisor khác thay.

Bảng này giúp cô lập lớp lỗi **trước khi mở log raw prompt**, giảm rủi ro dữ liệu riêng tư.

## 9. Bước 1 — xác minh đang gọi đúng đường streaming

Một controller bình thường dùng `ChatClient.stream().content()`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import reactor.core.publisher.Flux;

final class StudyChatService {

    private final ChatClient chatClient;

    StudyChatService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    Flux<String> streamAnswer(
            String authorizedConversationId, String question) {

        return chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID,
                        authorizedConversationId))
                .stream()
                .content();
    }
}
```

Đoạn trên giả định:

- `chatClient` đã gắn `MessageChatMemoryAdvisor` ở builder nếu muốn tự lưu memory.
- `authorizedConversationId` đã được server xác thực quyền truy cập.
- Dự án dùng API `ChatMemory` legacy tương thích; các bản mới có thể dùng `MemoryAdvisor.CONVERSATION_ID`/Session Memory.
- Controller hoặc framework sẽ **subscribe** vào Flux trả về.

**Không tự gọi `chatMemory.add(...)` cho cùng lượt** nếu Advisor đã đảm nhiệm việc lưu. Dual-write có thể tạo U/A trùng hoặc các lượt lệch thứ tự.

### Kiểm tra mã thực của bạn

Nhiều ứng dụng có hai `ChatClient`: client bình thường gắn Memory Advisor và client streaming xây riêng **quên `defaultAdvisors(...)`**. Kết quả: `.call()` nhớ, `.stream()` không nhớ. Hãy kiểm tra đúng bean/instance và danh sách Advisor trong cả hai đường.

## 10. Bước 2 — đừng tự subscribe trong controller

Phản mẫu:

```java
@GetMapping("/stream")
Flux<String> stream(String question) {
    Flux<String> flux = chatService.streamAnswer(id, question);

    flux.subscribe(chunk -> log.debug("chunk={} ", chunk));

    return flux;
}
```

Với một `Flux` lạnh, mỗi `subscribe()` có thể khởi động **một lượt model độc lập**. Controller tự subscribe một lần để log, framework lại subscribe khi trả response, làm hai lượt:

```text
Subscription #1: log/debug -> model #1 -> memory write #1
Subscription #2: HTTP/SSE  -> model #2 -> memory write #2
```

Từ đó có thể phát sinh:

- Hai phản hồi khác nhau.
- ChatMemory có những message bị ghi trùng hoặc đè.
- Một subscription hoàn tất còn subscription kia bị cancel.
- Trace hiển thị “đã lưu” cho model #1, trong khi UI xem nội dung model #2.

Cách đúng là **gắn các Reactor operators vào cùng pipeline rồi trả publisher**:

```java
@GetMapping(value = "/stream", produces = "text/event-stream")
Flux<String> stream(String question) {
    return chatService.streamAnswer(id, question)
            .doOnNext(chunk -> metrics.countChunk());
}
```

`id` và `metrics` ở hai đoạn là biến minh họa; endpoint production phải lấy conversation ID qua authorization service.

### Hot/shared flux không tự giải quyết mọi thứ

`share()` hoặc `cache()` có thể thay đổi hành vi subscription, nhưng cũng tạo vấn đề lifecycle, replay, memory và phạm vi user. Không thêm chúng chỉ để che triệu chứng double subscription nếu chưa định nghĩa chính xác ai sở hữu stream.

## 11. Bước 3 — xác định client có hủy subscription hay không

Một số nguyên nhân downstream hủy stream:

- Người dùng nhấn Stop, đóng tab hoặc chuyển màn hình.
- JavaScript `AbortController.abort()` hủy `fetch`.
- Mobile app chuyển mạng/đi vào background.
- SSE connection bị đóng bởi proxy/load balancer.
- Timeout ở server hoặc gateway.
- Reactor `take(n)`, `takeUntil(...)`, `timeout(...)` hoặc `switchMap(...)` khiến nguồn bị cancel.
- UI tạo lại request trước khi request cũ hoàn tất.
- Một hàm chuyển đổi tạo phản hồi UI rồi kết thúc sớm.

Ví dụ:

```java
Flux<String> truncated = chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .take(5);
```

`take(5)` **không có nghĩa “lấy năm chunk rồi model tự hoàn tất đúng cách”**. Sau khi nhận đủ năm item, downstream hoàn tất và cancel upstream. Nếu Memory Advisor cần toàn bộ stream để tổng hợp, phản hồi có thể không được lưu như một câu hoàn chỉnh.

### Client đã nhận chunk cuối nhưng vẫn cancel được

UI nhận chunk chứa ký tự cuối không đủ chứng minh upstream `onComplete`. Chunk cuối cùng và completion là **hai tín hiệu khác nhau**. Nếu mạng đóng đúng giữa hai tín hiệu, UI trông hoàn chỉnh nhưng repository chưa đạt điều kiện commit.

## 12. Bước 4 — dùng bộ quan sát tín hiệu nhưng không log dữ liệu nhạy cảm

Một wrapper có thể thêm đếm chunk, số lần hoàn tất/lỗi/hủy:

```java
import java.util.concurrent.atomic.AtomicLong;

import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

final class StreamSignalProbe {

    static Flux<String> observe(
            Flux<String> source,
            String opaqueRequestId,
            StreamProbeSink sink) {

        return Flux.defer(() -> {
            AtomicLong chunks = new AtomicLong();

            return source
                    .doOnSubscribe(subscription ->
                            sink.started(opaqueRequestId))
                    .doOnNext(chunk -> chunks.incrementAndGet())
                    .doOnError(error ->
                            sink.failed(
                                    opaqueRequestId,
                                    error.getClass().getSimpleName()))
                    .doOnComplete(() ->
                            sink.completed(opaqueRequestId))
                    .doFinally(signal ->
                            sink.terminated(
                                    opaqueRequestId,
                                    signal.name(),
                                    chunks.get()));
        });
    }
}

interface StreamProbeSink {
    void started(String requestId);
    void failed(String requestId, String errorClass);
    void completed(String requestId);
    void terminated(String requestId,
                    String signalType, long chunks);
}
```

Đây là helper **tự xây**, không phải API Spring AI có sẵn. Để giữ kết quả/lỗi model nguyên trạng, `StreamProbeSink` phải có triển khai telemetry **best-effort, không ném exception**. Nếu sink ném lỗi trong `doOnNext` hoặc `doFinally`, instrumentation có thể làm thay đổi hành vi pipeline.

### Nên đặt probe ở đâu?

- Ngay sau `ChatClient.stream().content()`: đo những chunk/text mà client adapter cung cấp.
- Ngay trước SSE mapper/controller: đo phần truyền ra client.
- Trong test Advisor/ChatModel: đo những `ChatClientResponse` hoặc `ChatResponse` đầu vào aggregator.
- Trước/ở repository: đo lệnh `add(U)`/`add(A)` và lỗi.

**Một probe đặt sau `.take(5)` không nhìn thấy cancel tại upstream đúng cách.** Nên so sánh probe ở các vị trí khác nhau nếu nghi nguồn bị cắt.

## 13. Bước 5 — tách chuyện gửi SSE với chuyện hoàn tất hội thoại

Một endpoint Spring WebFlux dùng `ServerSentEvent`:

```java
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import reactor.core.publisher.Flux;

@RestController
final class ChatStreamController {

    private final StudyChatService service;

    ChatStreamController(StudyChatService service) {
        this.service = service;
    }

    @GetMapping(
            value = "/api/chat/stream",
            produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    Flux<ServerSentEvent<String>> stream(
            @RequestParam String question) {

        // Trong production, resolve conversation ID từ principal
        // và kiểm tra ownership trước khi đọc/ghi ChatMemory.
        String authorizedId = resolveAuthorizedConversationId();

        return service.streamAnswer(authorizedId, question)
                .map(delta -> ServerSentEvent.<String>builder()
                        .event("delta")
                        .data(delta)
                        .build());
    }

    private String resolveAuthorizedConversationId() {
        throw new UnsupportedOperationException(
                "Implement authenticated conversation resolver");
    }
}
```

**Dòng resolve ID cố ý fail closed**, không phải implementation mẫu hoàn chỉnh. Không triển khai endpoint production trước khi có authorization.

### Đọc được SSE delta không có nghĩa đã có DONE

Một frontend có thể gắn `event=delta` vào UI từng chunk. Nếu thiết kế giao thức có sự kiện `event=committed`, chỉ nên phát sự kiện đó **sau khi cơ chế lưu chuẩn được xác nhận**. Không gửi `committed` ngay trong `doOnComplete` của một đoạn pipeline khi DB write vẫn chạy tách rời.

Ví dụ hợp đồng phản hồi:

```text
event: delta
data: MessageWindow

event: delta
data: ChatMemory

event: committed
data: turn-9821
```

Các event trên là **giao thức ứng dụng tự thiết kế**, không phải event chuẩn mà `ChatClient.stream().content()` tự phát.

## 14. Bước 6 — kiểm tra Memory Advisor được gắn đúng

Với Spring AI `ChatMemory` legacy:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;

ChatClient memoryClient(
        ChatClient.Builder builder, ChatMemory memory) {

    return builder
            .defaultAdvisors(
                    MessageChatMemoryAdvisor.builder(memory).build())
            .build();
}
```

Lưu ý:

- `ChatClient.Builder` phải đúng bean được dùng cho request streaming.
- Không tạo ChatClient riêng cho stream mà bỏ Memory Advisor.
- Không vô tình gắn Memory Advisor hai lần qua `defaultAdvisors` và `.advisors(...)`.
- Đảm bảo `ChatMemory.CONVERSATION_ID` được truyền ở mỗi request; không dùng ID mặc định chung.
- Nếu dùng custom Advisor, kiểm tra nó triển khai `StreamAdvisor`, không chỉ `CallAdvisor`.

**`CallAdvisor` chỉ tham gia đường `.call()`**, `StreamAdvisor` phục vụ đường `.stream()`. Một custom observer hoặc memory writer chỉ có `adviseCall` sẽ không có hành vi tương ứng cho streaming nếu không bổ sung `adviseStream`.

## 15. Advisor order, short-circuit và nhánh phản hồi sớm

Một chuỗi minh họa:

```text
AuthorizationGuard
   -> MessageChatMemoryAdvisor
      -> CacheAdvisor
         -> ChatModel
```

Nếu CacheAdvisor trả sớm một response mà không chuyển tiếp stream, Memory Advisor phía trước có thể thấy một đường kết thúc khác với model stream chuẩn.

Nếu `AuthorizationGuard` trả sớm **trước** Memory Advisor, memory phía sau không được chạy. Đây có thể là hành vi đúng cho yêu cầu trái quyền, không phải “mất dữ liệu”.

| Thứ tự | Hành vi | Cần kiểm tra |
| --- | --- | --- |
| Guard → Memory → Model | Guard từ chối | Memory không nên đọc/ghi |
| Memory → Guard → Model | Guard từ chối | UserMessage có thể đã được ghi trước khi chặn |
| Cache → Memory → Model | Cache hit | Memory phía sau có thể không được gọi |
| Memory → Cache → Model | Cache hit | Memory đã vào, hậu xử lý phụ thuộc response |
| Custom StreamAdvisor → Memory | Advisor gọi `nextStream` | Memory vẫn có cơ hội hoàn tất |
| Custom StreamAdvisor → Memory | Advisor bỏ `nextStream` | Memory không thấy lượt mới |
| Memory → Custom StreamAdvisor | Advisor rút ngắn/take stream | Memory có thể nhận cancel/thiếu tổng hợp |

Thứ tự chính xác phụ thuộc `getOrder()`, không chỉ vị trí tham số trong `defaultAdvisors(...)`. Hãy đo thứ tự thực tế khi điều tra.

## 16. Bước 7 — so sánh raw stream và nội dung đã aggregate

Dòng `.stream().content()` là một projection của response sang text. Với tool calls, media hoặc metadata, không nên cho rằng phép nối text bằng tay là một `AssistantMessage` hợp lệ.

```text
Model emits:
  chunk #1 -> "Tôi"
  chunk #2 -> " đề xuất"
  chunk #3 -> " PostgreSQL"
  stream end -> onComplete

Browser displays:
  "Tôi đề xuất PostgreSQL"

Memory expects:
  Một AssistantMessage đầy đủ theo contract Advisor.
```

Nhưng với tool calling:

```text
Model round 1 -> Assistant(tool call)
Tool result   -> ToolResponseMessage
Model round 2 -> Assistant(final text)
```

Nếu custom aggregator gộp mọi chunk và tool metadata thành một message không đúng cấu trúc, lần gọi sau có thể bị provider từ chối do orphan tool call hoặc thiếu tool response. Đừng “sửa mất memory” bằng `StringBuilder` rồi tạo `AssistantMessage` bỏ qua toàn bộ tool sequence.

### Sự khác nhau của số lượng chunk

Model có thể phát chunk rỗng, chunk chỉ chứa tool metadata hoặc usage. Do đó:

- Số `onNext` không bằng số ký tự.
- Số `ChatResponse` chunks không bằng số `content()` deltas.
- Kết quả cuối có thể có finish reason, tool calls hoặc nhiều generation khác text đơn giản.
- Một `AssistantMessage.getText()` có thể rỗng nhưng tool metadata vẫn quan trọng.

**Test phải so sánh dữ liệu theo định dạng thực dùng**, không chỉ cộng length của text.

## 17. Bước 8 — kiểm tra lệnh add(assistant) đã thực hiện và kết quả ghi

Dùng spy/wrapper của `ChatMemory` để đếm:

```text
conversationId=test-C
  get(C)           -> existing history
  add(C, User)     -> invoked/success
  stream chunks    -> 7 emitted
  add(C, Assistant)-> invoked/success/exception
  get(C)           -> persisted history
```

Bốn trạng thái cần phân biệt:

| Trạng thái | Kết luận |
| --- | --- |
| **Không có `add(A)`** | Kiểm tra cancel/error, aggregator, Advisor chain |
| **`add(A)` có nhưng danh sách rỗng** | Kiểm tra response aggregation, empty assistant, message filtering |
| **`add(A)` ném exception** | Lỗi repository/serialization/transaction; không mặc định rollback |
| **`add(A)` trả thành công nhưng readback thiếu** | ID/repo khác, eviction, TTL, race, replica hoặc backend bug |

Đừng chỉ dựa vào log “Model completed”. Log đó có thể được ghi **trước** khi repository xác nhận lưu.

### Ghi chú về nguồn sự kiện

Chỉ đánh dấu “write committed” khi storage adapter có xác nhận đủ theo contract. Với database/network, một timeout sau commit có thể khiến trạng thái thực tế **không xác định**, cần đối chiếu theo turn ID thay vì retry mù.

## 18. Bước 9 — kiểm tra đúng conversation ID ở mọi lớp

Một lỗi thường gặp:

```text
Request streaming:
  conversationId = "chat-123"

User hỏi lượt sau:
  conversationId = "session-123"

Repository:
  ["chat-123"] có phản hồi, ["session-123"] rỗng.
```

Hoặc frontend tạo một UUID mới mỗi lần render, mỗi reconnect hoặc mỗi tab. Khi đó memory không thật sự bị mất: **lượt mới đọc nhầm khóa**.

Cần đo (đã mask/hash) ở các mốc:

1. Controller nhận ID đã xác thực.
2. `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))`.
3. Memory Advisor gọi `get/add` với ID.
4. Repository ghi với key vật lý/namespace tương ứng.
5. Lượt tiếp theo gọi cùng ID được phép.

ID phải được phân quyền theo owner/tenant; không coi biết ID là được đọc. Với ứng dụng đa tenant, tránh raw ID trùng dẫn đến memory bị trộn dữ liệu.

## 19. Bước 10 — tránh đọc ở repository/pod khác

Trong môi trường nhiều instance:

```text
Request A -> pod-1 -> InMemoryChatMemoryRepository #1 -> lưu A
Request B -> pod-2 -> InMemoryChatMemoryRepository #2 -> không thấy A
```

UI stream hoàn chỉnh nhưng lượt sau quên, dù `add(A)` đã chạy thành công tại pod-1. Không phải lỗi Reactor.

| Cấu hình | Điều cần kiểm tra |
| --- | --- |
| `InMemoryChatMemoryRepository` | Dữ liệu chỉ ở JVM/instance |
| JDBC repository | Cùng datasource, schema, DB, transaction visibility |
| Redis/Mongo/Cassandra | Namespace/keyspace/collection/TTL, replication và consistency |
| Cache layer | Cache stale hoặc đọc từ địa chỉ khác |
| Kubernetes | Pod ID, restart, rollout, session affinity |
| Multiple ChatMemory beans | Advisor dùng bean nào, service đọc bean nào |
| Environment | Dev/staging/prod URL có nhầm không |

**Sticky session không phải giải pháp bền vững cho conversation memory** nếu yêu cầu dữ liệu sống qua restart hoặc worker di chuyển. Hãy dùng backend bền vững được hỗ trợ và kiểm thử đúng topology.

## 20. Bước 11 — phân biệt thiếu dữ liệu do window eviction

`MessageWindowChatMemory` giữ số message hữu hạn, mặc định 20 theo tài liệu hiện hành. Khi vượt `maxMessages`, các message cũ bị loại; các phiên bản hiện hành dùng ranh giới lượt để không giữ một phần tool turn.

```java
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(6)
        .build();
```

Giả sử mỗi lượt có user + assistant và các tool messages:

```text
U1 A1
U2 Assistant(toolCall) ToolResponse A2
U3 A3

maxMessages=6
```

Số message thực có thể vượt giới hạn và một hoặc nhiều **lượt cũ** bị loại toàn bộ. Do đó người dùng có thể đã thấy A1 hoặc A2 trên UI, nhưng `chatMemory.get` sau nhiều lượt không còn chúng. Đây là **policy eviction**, không nhất thiết là lỗi ghi stream.

### Test để tách nguyên nhân

- Tạo mới conversation với window lớn và một lượt thật ngắn.
- Readback **ngay khi stream complete**.
- Kiểm tra có assistant đúng hay không.
- Sau đó thêm các lượt đến khi window evict và đối chiếu hành vi.
- Phân biệt **“chưa bao giờ được lưu”** với **“đã lưu rồi bị loại”**.

Không dùng `MessageWindowChatMemory` làm bản transcript đầy đủ phục vụ lịch sử UI hoặc audit nếu policy cho phép eviction.

## 21. Bước 12 — kiểm tra repository serializer, đặc biệt với tool calls

Một số repository legacy của Spring AI **không lưu đầy đủ tool-call messages**. Tài liệu hiện hành nêu JDBC, MongoDB và Cassandra có các giới hạn tương ứng với `AssistantMessage` chứa tool calls và `ToolResponseMessage`.

Với một lượt streaming có tool:

```text
UI:
  "Đang tra cứu..."
  "Tìm thấy 3 lớp học."
  "Bạn có thể đăng ký lớp B."

Repo readback:
  U1, A(final)            <- có thể chỉ là phản hồi cuối
```

Không nhất thiết có lỗi: `MessageChatMemoryAdvisor` mặc định ở **ngoài tool loop** và thường chỉ lưu user cùng assistant cuối, không phải transcript mọi tool calls/outputs.

Nhưng nếu:

- Memory ghi một `AssistantMessage` còn tool-call IDs mà không có tool results,
- Backend lọc các tool messages khi lưu,
- Lượt tiếp theo provider từ chối với HTTP 400,

thì đó là **lỗi tính hợp lệ của history**, không chỉ “thiếu text”. Với các cấu hình cho phép stream tool-call responses, cần regression test đúng phiên bản. Đã có issue công khai Spring AI mô tả trường hợp gộp tool-call chunks với final text gây orphan tool calls trong một cấu hình cụ thể.

**Không khuyên tự đưa mọi tool event vào history khi backend chưa hỗ trợ.** Nếu cần lưu toàn bộ tool loop, hãy đánh giá Session Memory với repository hỗ trợ tool messages, hoặc event store nghiệp vụ riêng.

## 22. Bước 13 — client reconnect có thể làm thay đổi ý nghĩa của một lượt

Với `EventSource`, trình duyệt có thể tự reconnect theo protocol. Với `fetch` + custom SSE, frontend có thể tự gọi lại endpoint khi network lỗi.

Nếu mỗi reconnect khởi động **một model stream mới**:

```text
Attempt 1:
  requestId = r1
  stream đã hiện 40 chunks, mạng mất

Attempt 2:
  requestId = r2  <-- bị tạo mới
  model chạy lại từ đầu, output khác
```

UI đôi khi nối phần text attempt 1 và attempt 2 thành một đoạn, còn ChatMemory chỉ lưu kết quả attempt 2. Người dùng cảm giác “đã nhìn thấy nhiều hơn những gì memory nhớ”.

### Cách xử lý

- Có `turnId`/`requestId` duy nhất cho **ý định gửi**, không phải riêng TCP connection.
- Có `attemptId` cho từng lần thực thi.
- Không tự nối output hai attempt thành một assistant response mà không có boundary.
- Nếu cần resume, server phải có **stream replay/log** phù hợp. `Last-Event-ID` không tự khiến ChatModel tiếp tục từ token cũ.
- Retry sau timeout cần kiểm tra turn status/idempotency và side effects, đặc biệt khi có tool calls.
- Nếu đã có kết quả COMMITTED, trả lại kết quả đã lưu thay vì gọi model lần hai.

## 23. Bước 14 — dùng turn ledger để biết “đã tạo” khác “đã lưu”

Một bảng trạng thái do ứng dụng thiết kế:

```text
turn_id, conversation_id, request_id, status
  RECEIVED
  STREAMING
  MODEL_COMPLETED
  PERSISTING
  COMMITTED
  CANCELLED
  FAILED
  UNKNOWN
```

Đây **không phải enum có sẵn của Spring AI**. Chúng giúp phân biệt:

| Status | Ý nghĩa |
| --- | --- |
| `STREAMING` | Có một lượt đang phát chunks |
| `MODEL_COMPLETED` | Đã nhận completion phù hợp từ model |
| `PERSISTING` | Đang ghi transcript/response |
| `COMMITTED` | Đã nhận xác nhận lưu theo policy |
| `CANCELLED` | Subscriber hủy; không mặc định có assistant đầy đủ |
| `FAILED` | Lỗi xác định theo taxonomy |
| `UNKNOWN` | Timeout/crash khiến kết quả thực tế chưa chắc |

### Khi nào cần ledger?

- Phải đảm bảo UI thể hiện “đã lưu” và “đang chờ lưu” khác nhau.
- Muốn retry/poll status an toàn sau disconnect.
- Có tool calls hoặc tác vụ ngoài với side effects.
- Cần full transcript không bị cắt bởi window.
- Có nhiều replica và yêu cầu thứ tự lượt nghiêm ngặt.

Ledger và canonical transcript thường nên **tách** khỏi `MessageWindowChatMemory` làm việc. Memory window có thể bị evict và không đủ để xác nhận trạng thái giao dịch.

## 24. Bước 15 — tại sao ghi từng chunk vào ChatMemory là phản mẫu?

Một cách sửa tưởng nhanh:

```java
// PHẢN MẪU: không dùng để lưu câu trả lời cuối.
return chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .doOnNext(chunk ->
                chatMemory.add(
                        conversationId,
                        new AssistantMessage(chunk)));
```

Hậu quả:

1. Một lượt có hàng chục/hàng trăm `AssistantMessage` nhỏ.
2. Cửa sổ `maxMessages` evict rất nhanh và có thể làm mất lượt.
3. Lỗi/cancel để lại response partial, không có status.
4. Repository đồng bộ được gọi theo từng chunk, gây nghẽn event loop.
5. Nếu Memory Advisor cũng ghi assistant khi hoàn tất, **ghi hai lần**.
6. Các chunk có thể chỉ là text mà mất tool calls, media và finish reason.
7. Retry/model duplicated khiến dữ liệu phình to và sai chronology.

**Đừng sửa một missing commit bằng cách biến mọi delta thành một record hội thoại độc lập.** Khi cần hiển thị từng chunk, hãy stream cho UI; khi cần lưu kết quả cuối, dùng aggregation/turn writer có policy rõ.

## 25. Bước 16 — không dùng collectList để rồi mới trả kết quả nếu còn muốn streaming

`collectList()` đợi publisher hoàn tất mới tạo danh sách:

```java
Mono<List<String>> all = tokenFlux.collectList();
```

Nếu viết:

```java
return tokenFlux
        .collectList()
        .flatMapMany(chunks -> {
            saveAll(chunks);
            return Flux.fromIterable(chunks);
        });
```

thì browser **không nhận chunk ngay khi model tạo**, vì phải đợi toàn bộ trước `collectList`. Đây là **buffer-to-completion**, không phải UX streaming.

Một kiến trúc có thể chọn cách này nếu cần **chỉ phát response sau commit**, nhưng phải nói rõ đã đổi latency/UX; không quảng bá nó là streaming theo nghĩa phát chunk thời gian thực.

## 26. Hướng khắc phục A — dùng Memory Advisor tích hợp và sửa vòng đời stream

Nếu yêu cầu chỉ là chat memory thông thường, ưu tiên **giữ một owner ghi**:

1. `ChatClient` gắn `MessageChatMemoryAdvisor` đúng phiên bản.
2. Dùng `.stream()` đúng đường.
3. Trả `Flux` cho WebFlux, không tự `subscribe()`.
4. Không `take(n)` hoặc `onErrorComplete` mù trước mốc tổng hợp.
5. Duy trì cùng `conversationId` đã xác thực.
6. Cho publisher có cơ hội `onComplete` bình thường.
7. Readback sau completion trong test.
8. Nếu callback/save lỗi, sửa repository/memory backend, không ghép save chồng lên Advisor.

### OnErrorResume có thể che nguyên nhân

Phản mẫu:

```java
return source.onErrorResume(error ->
        Flux.just("Đã có lỗi, vui lòng thử lại."));
```

Nếu đặt sai vị trí, downstream thấy **onComplete bình thường** sau khi fallback phát text, còn Memory Advisor phía trước nhận `onError`. Một hệ thống có thể hiển thị thông báo lỗi như một assistant response thành công nhưng memory không có nó.

Chỉ dùng fallback khi **định nghĩa rõ** đó là error event, không phải một câu trả lời model đã commit. Đánh dấu trạng thái ở turn ledger nếu cần.

## 27. Hướng khắc phục B — tự điều phối completed turn, nhưng không chạy song song Memory Advisor

Nếu nghiệp vụ bắt buộc **UI chỉ được báo "lượt hoàn tất" sau khi lưu thành công**, có thể xây một pipeline riêng:

```text
User message + authorized conversation
          |
          v
Read committed history
          |
          v
Model.stream() -> delta -> browser (hiển thị theo thời gian thực)
          |
          v
Upstream onComplete
          |
          v
Validate final assistant content/tool state
          |
          v
Commit U/A (transaction, idempotency theo turnId)
          |
          v
Emit "committed" event -> UI kết thúc lượt
```

Đây là mô hình **custom turn persistence**, không phải bật một cờ có sẵn của `MessageChatMemoryAdvisor`.

### Ví dụ minh họa text-only: phát delta trước, commit rồi phát ACK

```java
import org.springframework.http.codec.ServerSentEvent;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

interface CompletedTurnWriter {
    // Phải thực thi transactional/idempotent, có kiểm tra quyền.
    void commit(String conversationId, String turnId,
                String userQuestion, String assistantText);
}

final class CommitAcknowledgedSse {

    private final CompletedTurnWriter writer;

    CommitAcknowledgedSse(CompletedTurnWriter writer) {
        this.writer = writer;
    }

    Flux<ServerSentEvent<String>> stream(
            String authorizedConversationId,
            String turnId,
            String question,
            Flux<String> modelTextTokens) {

        return Flux.defer(() -> {
            StringBuilder collected = new StringBuilder();

            Flux<ServerSentEvent<String>> deltas = modelTextTokens
                    .doOnNext(collected::append)
                    .map(token -> ServerSentEvent.<String>builder()
                            .event("delta")
                            .data(token)
                            .build());

            Mono<ServerSentEvent<String>> committed =
                    Mono.fromCallable(() -> {
                        if (collected.isEmpty()) {
                            throw new IllegalStateException(
                                    "Model returned no text");
                        }

                        writer.commit(authorizedConversationId,
                                turnId, question, collected.toString());

                        return ServerSentEvent.<String>builder()
                                .event("committed")
                                .data(turnId)
                                .build();
                    }).subscribeOn(Schedulers.boundedElastic());

            // Bắt đầu commit CHỈ KHI token stream hoàn tất.
            return deltas.concatWith(committed);
        });
    }
}
```

### Điều gì đã được bảo đảm — và điều gì chưa?

- `deltas` phát cho UI khi có token; không phải `collectList()` chờ hoàn tất.
- `concatWith(committed)` chỉ chạy sau khi `modelTextTokens` **hoàn tất bình thường**.
- Khi commit ném lỗi, stream phát `onError` thay vì sự kiện `committed` giả.
- `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())` tách I/O blocking khỏi Reactor event loop.
- `Flux.defer(...)` tạo buffer riêng theo subscription, tránh dùng chung `StringBuilder` giữa các lượt.

**Giới hạn:** đây là **ví dụ text-only dành cho custom pipeline**, không xử lý tool calls/media, không tự cấp permission, không tự thực thi transaction, không đảm bảo browser nhận ACK, và không có persistence cho phần đã phát nếu subscriber cancel trước completion. `CompletedTurnWriter` bắt buộc phải có implementation thực với unique turn ID, transaction và trạng thái retry. `modelTextTokens` không được đồng thời do Memory Advisor khác ghi lại vào cùng canonical transcript.

### Trường hợp commit thành công nhưng ACK bị mất

Nếu server đã commit rồi mất kết nối khi gửi `committed`, client **không biết chắc** đã lưu. Lúc retry, phải truy vấn trạng thái theo `turnId` và trả kết quả đã commit; không gọi lại model một cách tự động.

## 28. Hướng khắc phục C — ghi partial response có trạng thái riêng

Một số ứng dụng muốn khôi phục phần text đã phát khi stream bị ngắt. Khi đó có thể lưu **partial chunks** vào một kho sự kiện/turn ledger có retention riêng:

```text
turnId=r-5
status=STREAMING
chunks=[1,2,3]
lastSequence=3

Client cancel
status=CANCELLED
chunks=[1,2,3]
assistantFinal=false
```

Các nguyên tắc:

- Không biến partial thành `AssistantMessage` hoàn chỉnh mà không đánh dấu.
- Gắn sequence numbers/idempotency cho chunk, tránh nhân đôi khi reconnect.
- Có giới hạn dung lượng và thời hạn lưu dữ liệu partial.
- Khi model có tool calls, phải lưu các sự kiện có cấu trúc, không chỉ plain text.
- Chỉ đưa partial vào prompt lượt sau nếu nghiệp vụ có chính sách rõ ràng.
- Không dùng kết quả chưa hoàn tất để khẳng định một giao dịch/tool đã thành công.

Đây là **chiến lược khác với ChatMemory window**, phù hợp khi yêu cầu audit hoặc resume cao hơn.

## 29. Tránh chặn event loop khi ghi repository

`ChatMemoryRepository` JDBC hoặc các driver đồng bộ có thể chặn thread. Một pipeline như:

```java
Flux<String> bad = modelTokens
        .doOnComplete(() ->
                chatMemory.add(conversationId,
                        new AssistantMessage(completedText)));
```

gây rủi ro:

- Gọi DB đồng bộ trên thread phát tín hiệu.
- Lưu response trong hook side-effect không có giao thức ACK.
- `completedText` có thể chưa được tổng hợp hợp lệ.
- Nếu Memory Advisor cũng lưu, vẫn có double-write.

**Giải pháp:** dùng scheduler/adapter của Advisor tích hợp theo phiên bản, hoặc nếu custom turn pipeline thì nối một `Mono.fromCallable`/`fromRunnable` được offload vào sequence như mục 27. Không tự `subscribe()` để đẩy persistence sang nền rồi báo thành công ngay.

### Scheduler không giải quyết race condition

`boundedElastic` giúp tránh blocking event loop, nhưng không tự tạo transaction, không sắp thứ tự hai lượt cùng conversation và không biến hai lần `saveAll` thành atomic update. Cần serialize/concurrency control ở tầng phù hợp.

## 30. Lỗi không thường xuyên: nhiều request cùng conversation ID

Giả sử hai câu hỏi U1, U2 gửi trước khi stream U1 hoàn thành:

```text
t0: Request U1 -> ChatMemory.get(C) -> H
t1: Request U2 -> ChatMemory.get(C) -> H hoặc H+U1
t2: Stream U2 hoàn tất -> save U2/A2
t3: Stream U1 hoàn tất -> save U1/A1
```

Với repository có `findByConversationId + saveAll`, có thể xảy ra **lost update**; với một pipeline khác, các response vẫn có thể ở thứ tự trái với ý định UI.

Khuyến nghị:

1. Định nghĩa **mỗi conversation có cho phép nhiều lượt đang chạy không**.
2. Nếu phải tuần tự, dùng queue/actor/lock theo conversation và có hiệu lực trong môi trường nhiều replica.
3. Dùng turn sequence/request ID để nhận diện lượt.
4. Không chỉ `synchronized` trên một object local khi pod có nhiều instance.
5. Kiểm thử tình huống hai stream hoàn thành ngược thứ tự bằng latch/test harness xác định.
6. Nếu người dùng dừng stream U1 rồi gửi U2, chuyển trạng thái U1 sang CANCELLED/UNKNOWN trước khi xử lý tùy policy.

Đừng suy luận `ConcurrentHashMap` của in-memory repository đảm bảo atomic transaction cho toàn bộ lượt.

## 31. Phân biệt memory ngắn hạn, transcript và vector memory

| Nơi lưu | Khi stream hoàn tất, điều gì có thể được ghi? | Khi dữ liệu thiếu, kiểm tra gì? |
| --- | --- | --- |
| `ChatMemory` / `MessageChatMemoryAdvisor` | User và assistant theo vòng đời Advisor | Callback aggregate, `add(A)`, window |
| Canonical transcript (tự xây) | Toàn bộ lượt/turn status theo policy | Commit, event log, idempotency |
| `VectorStoreChatMemoryAdvisor` | Document semantic memory của user/assistant | Embedding/write, filter, retrieval lag |
| Session Memory | Session events/message với view/compaction | Write filter, event IDs, turn lifecycle |
| UI cache/history | Deltas và các message đã render | Reconnect, persist local, dedup |
| Provider | Response của model | External retention/usage, không đồng nghĩa app memory |

**Sự khác biệt quan trọng:** `MessageChatMemoryAdvisor` ghi message theo conversation, còn `VectorStoreChatMemoryAdvisor` có thể thêm document với embedding, rồi truy hồi dựa trên similarity. Một câu trả lời không được thấy ở Vector Store có thể do filter hoặc similarity, **không nhất thiết do chưa được ghi**.

Ngược lại, `chatMemory.get(id)` có câu trả lời đầy đủ không chứng minh semantic memory đã có document tương ứng. Hai kho và hai chính sách khác nhau.

## 32. Nếu đang dùng VectorStoreChatMemoryAdvisor

Chẩn đoán theo chuỗi riêng:

```text
ChatClient.stream()
  -> VectorStoreChatMemoryAdvisor
  -> embedding/retrieval trước model
  -> model delta chunks tới UI
  -> aggregation response
  -> embedding + vector write cho assistant
  -> query similarity lượt sau
```

Khi UI thấy câu trả lời nhưng retrieval lượt sau không tìm thấy:

- Có tài liệu `AssistantMessage` được tạo sau stream completion không?
- Embedding service có timeout/429 sau khi model đã trả text không?
- Vector Store `add` có bị lỗi/index chưa sẵn sàng không?
- Metadata `conversationId` có đúng và filter truy hồi dùng ID đó không?
- `topK`/threshold có lọc mất document dù nó đã được ghi không?
- Replica/index mới có độ trễ consistency không?
- Document có bị retention/TTL xóa hoặc write trùng ID ghi đè không?

Không sửa bằng cách bỏ metadata filter. Đó có thể làm lộ ký ức của người dùng khác.

## 33. Khi dùng Session Memory của Spring AI 2.1+

Tài liệu Spring AI 2.1 đánh dấu `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` deprecated (định hướng bỏ ở 3.0) và đưa ra **Session Memory** với session events.

Session Memory tách:

- **Append-only event log**: sự kiện đã ghi.
- **Active view**: phần history được đưa vào prompt.
- **Write filter**: message nào được phép lưu.
- **View/compaction**: phần nào còn nhìn thấy trong prompt.
- **Turn management**: phân biệt các vòng tool và trạng thái lượt tùy cấu hình.

Nếu stream hiển thị đủ nhưng lần sau không thấy, không nên mặc định lỗi viết. Có thể:

1. Session event đã có nhưng bị `EventFilter`/active view che.
2. `MessageFilter` loại message theo policy (ví dụ empty assistant).
3. Stream bị cancel/error trước mốc lưu response.
4. Session ID mới hoặc khác giữa request.
5. Session repository khác instance hoặc backend chưa đồng bộ.
6. Tool round chưa hoàn tất; view loại message không hợp lệ.

Trong Session Memory, advisor tích hợp có scheduler cho các thao tác session trong đường call/stream; nhưng **sử dụng Session Memory không tự tạo exactly-once end-to-end** qua ChatModel, tool, UI và database.

## 34. Kiểm thử tín hiệu Reactor bằng StepVerifier

Mục tiêu ở tầng này là chứng minh **điểm nào hoàn tất, điểm nào bị cancel** mà không cần ChatModel thật.

### Test A: complete bình thường

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;
import reactor.test.StepVerifier;

class StreamSignalTest {

    @Test
    void allChunksAndOnCompleteAreObserved() {
        AtomicBoolean completed = new AtomicBoolean();
        AtomicReference<SignalType> terminal =
                new AtomicReference<>();

        Flux<String> source = Flux.just("Xin", " chào", "!")
                .doOnComplete(() -> completed.set(true))
                .doFinally(terminal::set);

        StepVerifier.create(source)
                .expectNext("Xin", " chào", "!")
                .verifyComplete();

        assertTrue(completed.get());
        assertEquals(SignalType.ON_COMPLETE, terminal.get());
    }
}
```

### Test B: take(1) hoàn tất downstream nhưng cancel upstream

```java
@Test
void takeOneCancelsUpstreamBeforeItCompletes() {
    AtomicBoolean upstreamCompleted = new AtomicBoolean();
    AtomicReference<SignalType> upstreamTerminal =
            new AtomicReference<>();

    Flux<String> upstream = Flux.just("Xin", " chào", "!")
            .doOnComplete(() -> upstreamCompleted.set(true))
            .doFinally(upstreamTerminal::set);

    StepVerifier.create(upstream.take(1))
            .expectNext("Xin")
            .verifyComplete();

    assertFalse(upstreamCompleted.get());
    assertEquals(SignalType.CANCEL, upstreamTerminal.get());
}
```

**Đây là bài test quan trọng nhất cho triệu chứng:** một lớp downstream có thể thấy kết thúc bình thường, còn upstream Memory Advisor đang chờ model stream lại nhận `CANCEL`.

### Test C: onError sau khi đã phát chunk

```java
@Test
void chunksCanBeVisibleBeforeFailure() {
    AtomicBoolean completed = new AtomicBoolean();
    AtomicReference<SignalType> terminal =
            new AtomicReference<>();

    Flux<String> source = Flux.concat(
            Flux.just("Một", " phần"),
            Flux.error(new IllegalStateException("provider failed"))
    )
    .doOnComplete(() -> completed.set(true))
    .doFinally(terminal::set);

    StepVerifier.create(source)
            .expectNext("Một", " phần")
            .expectError(IllegalStateException.class)
            .verify();

    assertFalse(completed.get());
    assertEquals(SignalType.ON_ERROR, terminal.get());
}
```

Các test B/C **không kiểm chứng bản thân Spring AI đã lưu gì**, mà kiểm tra đúng semantics Reactor khiến một màn hình có chữ nhưng callback “chỉ sau completion” không chạy.

## 35. Integration test Memory Advisor với fake ChatModel

Một bài test có tính quyết định nên dùng:

- `InMemoryChatMemoryRepository` được khởi tạo mới cho từng test.
- `MessageWindowChatMemory` với cửa sổ đủ lớn.
- `MessageChatMemoryAdvisor` gắn đúng `ChatClient`.
- `ChatModel` fake có `stream(...)` phát chunk có kiểm soát (không gọi provider).
- `conversationId` và `requestId` tách biệt, không dùng dữ liệu production.
- Spy `ChatMemory` hoặc recording repository để đo số lần/timing write.

### Ma trận trường hợp

| Test | Model stream | Client subscription | Kỳ vọng cần kiểm tra |
| --- | --- | --- | --- |
| I1 | 3 chunks + complete | Nhận hết | Assistant được lưu đúng theo release khi write thành công |
| I2 | 2 chunks + error | Đã nhận một phần | Không tự khẳng định assistant hoàn chỉnh |
| I3 | 3 chunks | `take(1)` | Upstream cancel, không có cam kết completed assistant |
| I4 | 3 chunks + complete | Repository ném ở `add(A)` | Error được truyền/quan sát, không “đã lưu” giả |
| I5 | 3 chunks + complete | Khác conversation ID ở readback | Phát hiện key mismatch |
| I6 | 3 chunks + complete | Hai ChatMemory beans | Phát hiện read/write qua instance khác |
| I7 | 3 chunks + complete | Window rất nhỏ | Phân biệt evict với chưa lưu |
| I8 | Có tool-call chunks | Phát cả tool metadata | Kiểm tra role/tool-ID history và provider next-turn |
| I9 | Hai stream song song | Complete đảo thứ tự | Phát hiện lost update/interleaving |
| I10 | 3 chunks + complete | SSE disconnect | Quan sát `CANCEL`, trạng thái turn |
| I11 | 3 chunks + complete | JDBC/backend có lỗi | Phân biệt serializer/write/callback |
| I12 | Stream cache hit/short-circuit | Không gọi model | Kiểm tra Memory Advisor có tham gia không |

### Cách assert đúng

```text
Given:
  memory(id)=[]

When:
  fakeModel stream("A", "B", "C") -> onComplete
  subscribe đến khi hoàn tất

Then:
  memory.get(id):
    Có UserMessage hợp lệ.
    Có AssistantMessage final text "ABC"
    Role và chronology đúng.
    Không có ba AssistantMessage "A", "B", "C" riêng.
    Conversation khác không thay đổi.
```

**Kỳ vọng phải khớp đúng phiên bản và cấu hình**: nếu implementation filtering response rỗng hoặc tool-call loop xử lý khác, cần điều chỉnh test có giải thích thay vì “ép pass”. Với stream lỗi/cancel, assert **chính sách của sản phẩm** trước khi suy về framework.

## 36. Test để phát hiện lỗi do double subscription

Một publisher đơn giản có thể đếm subscriptions:

```java
import java.util.concurrent.atomic.AtomicInteger;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

AtomicInteger subscriptions = new AtomicInteger();

Flux<String> cold = Flux.defer(() -> {
    subscriptions.incrementAndGet();
    return Flux.just("A", "B", "C");
});

StepVerifier.create(cold)
        .expectNext("A", "B", "C")
        .verifyComplete();

assertEquals(1, subscriptions.get());

// Mọi subscription bổ sung có thể tạo thêm execution.
StepVerifier.create(cold)
        .expectNext("A", "B", "C")
        .verifyComplete();

assertEquals(2, subscriptions.get());
```

Test trên chứng minh tính **cold publisher**, không chứa Spring AI. Trong integration test, đặt counter ở fake ChatModel và xác nhận một HTTP/SSE request thực **không vô tình gọi model hai lần** vì `subscribe()` debug, logging helper hay retry không kiểm soát.

## 37. Test custom completed-turn ACK để không báo thành công trước commit

Với `CommitAcknowledgedSse` ở mục 27 và một `CompletedTurnWriter` fake:

```text
Case A: stream "A","B","C" onComplete, writer success
  UI thấy delta A,B,C.
  Writer.commit(id, turnId, question, "ABC") đúng một lần.
  UI thấy event committed sau commit.

Case B: stream "A","B" rồi onError
  UI có thể đã thấy A,B.
  Writer.commit không được gọi.
  UI không thấy committed.

Case C: client cancel sau delta A
  Writer.commit không được gọi.
  UI không thấy committed.

Case D: model onComplete nhưng writer ném exception
  UI đã thấy các deltas.
  Publisher onError, không phát committed.

Case E: writer thành công nhưng ACK không tới browser
  Query status theo turnId trả COMMITTED.
  Retry không gọi model thêm.
```

**Đây là contract ứng dụng, không phải mặc định Spring AI.** Test cần kiểm tra status/repository, không chỉ kiểm tra `Flux` có bao nhiêu event.

## 38. Ma trận kiểm tra backend và môi trường thực

| Lớp | Kiểm tra |
| --- | --- |
| Spring AI BOM | `MessageChatMemoryAdvisor`, `ChatClientMessageAggregator` và lifecycle đúng release |
| ChatClient bean | Stream route có đúng Advisor |
| Reactor pipeline | onNext/onComplete/onError/cancel ở nhiều vị trí |
| Frontend | Stop/AbortController/reconnect có hủy nguồn không |
| SSE/HTTP | Proxy timeout, buffering, HTTP connection close |
| Model provider | Finish reason, tool metadata, stream errors |
| Memory policy | `maxMessages`, turn-boundary eviction, system preservation |
| Repository | Cùng instance/DS/namespace, write latency, exception |
| Serialization | Assistant text, tool calls, tool result support |
| Transaction | Write được ACK hay timeout sau commit |
| Concurrency | Hai lượt cùng ID, lost update, ordering |
| Scheduler | Blocking I/O có chạy trên event loop không |
| Security | Authorization trước memory, không log raw prompt |
| Vector memory | Embedding, filter, index lag và TTL |
| Deployment | Rolling restart, replica routing, stale cache |
| Session Memory | Session ID, event filter, message filter, active view |

Không thay đổi đồng thời model, repository, Advisor order và timeout khi debug: làm vậy mất khả năng quy nguyên nhân.

## 39. Một runbook xử lý sự cố tại production

### Pha A — xác định phạm vi mà không làm lộ nội dung

1. Nhận một `requestId` và `conversationId` đã mask từ phía hỗ trợ.
2. Xác minh môi trường, pod và đúng permission.
3. Lấy metrics số chunk, duration, Reactor terminal signal.
4. Đối chiếu có callback/`add(A)` và DB ACK hay không.
5. Không yêu cầu người dùng gửi toàn bộ prompt hoặc secrets vào log debug.

### Pha B — tái hiện trên dữ liệu vô hại

6. Tạo conversation test mới, một câu hỏi ngắn có output cố định.
7. Thử `.call()` và `.stream()` với cùng memory fixture.
8. Thử stream hoàn tất bình thường.
9. Thử cancel sau chunk đầu, rồi thử onError.
10. Thử chuyển request tiếp theo sang pod khác.

### Pha C — sửa đúng lớp lỗi

11. Nếu quên Advisor: cấu hình lại client stream.
12. Nếu double-subscribe: bỏ subscription không cần.
13. Nếu cancel: đổi UX/protocol hoặc bổ sung partial-turn policy.
14. Nếu repository lỗi: sửa connection/serialization, thêm status/reconcile.
15. Nếu window evict: tăng giới hạn đúng yêu cầu hoặc tách full transcript.
16. Nếu tool history sai: điều chỉnh Advisor/tool-loop/backend hoặc Session Memory.
17. Nếu concurrency: serialize lượt theo conversation hoặc dùng optimistic version.

### Pha D — xác nhận và ngăn tái diễn

18. Chạy lại completion/error/cancel tests.
19. Kiểm tra dữ liệu ghi và prompt của **lượt kế tiếp**.
20. Đặt metric/tracing an toàn, alert theo failure windows.
21. Viết mô tả contract: khi nào UI được đánh dấu “đã lưu”.
22. Giữ regression test cho đúng Spring AI version trước mỗi lần nâng BOM.

## 40. Checklist phát hành sau khi khắc phục

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Stream route dùng cùng ChatClient memory không? | Bean/Advisor trace |
| Đã truyền conversation ID đúng chưa? | Context và readback cùng key |
| Có unsubscribe/cancel sớm không? | `doFinally(CANCEL)` ở upstream |
| `onComplete` đã đến aggregator chưa? | Test/tracing đúng vị trí |
| `add(A)` có chạy không? | Spy/metrics repository |
| Write có thành công không? | Backend ACK/transaction log |
| Readback có đủ response không? | Role, text, tool metadata |
| Có eviction sau write không? | maxMessages/turn-boundary test |
| Có hai subscriber không? | Fake model call/subscription count |
| Có cache/short-circuit không? | Advisor chain order và outcome |
| Stream tool call có hợp lệ không? | Tool IDs/results, replay next turn |
| Có read/write khác pod/DS không? | Pod, schema, namespace |
| Có retry/resume đúng không? | turnId/idempotency/status |
| UI phân biệt “đang sinh” và “đã lưu” không? | Event/UX contract |
| DB blocking đã offload chưa? | Thread/latency trace |
| Có rủi ro dữ liệu nhạy cảm không? | Redaction/log retention |
| Session Memory view có che message không? | Event log vs active view |
| Đã chạy tests lỗi/cancel thực chưa? | Automated deterministic tests |

## 41. Câu hỏi tự đánh giá

1. Vì sao UI hiện ba chunk không chứng minh `MessageChatMemoryAdvisor` đã lưu assistant?
2. `onNext` và `onComplete` khác nhau thế nào?
3. Vì sao `doFinally` có thể chạy khi stream không thành công?
4. `SignalType.CANCEL` khác `SignalType.ON_COMPLETE` ra sao?
5. Nếu `take(1)` tạo downstream completion, upstream nhận tín hiệu nào?
6. Callback lưu assistant của `MessageChatMemoryAdvisor` nhận dữ liệu từ cơ chế nào ở đường stream?
7. Nếu `add(U)` thành công nhưng model lỗi, memory có thể ở trạng thái nào?
8. Nếu `add(A)` ném exception, có chắc dữ liệu chưa ghi DB không?
9. Vì sao một `Flux` lạnh có thể gọi model hai lần khi tự `subscribe()` trước khi trả WebFlux?
10. Khi client bấm Stop, có chắc provider chưa xử lý các token phía sau không?
11. Có phải `ChatMemory.get(id)` thiếu A nghĩa là A chưa bao giờ được lưu?
12. `MessageWindowChatMemory.maxMessages` khác full transcript như thế nào?
13. Vì sao hai pod in-memory có thể tạo cảm giác “memory mất”?
14. Khi dùng `VectorStoreChatMemoryAdvisor`, kết quả similarity rỗng có chứng minh document chưa được ghi không?
15. Memory Advisor mặc định có lưu mọi tool-call/result trung gian không?
16. Vì sao chỉ có `CallAdvisor` không bao phủ đường `.stream()`?
17. Tại sao ghi một `AssistantMessage` cho mỗi token stream là sai?
18. Tại sao `collectList()` trước khi trả SSE không giữ được UX streaming thực?
19. Làm sao thiết kế event `committed` không được phát trước khi database xác nhận?
20. Khi commit xong nhưng ACK mất, client retry nên làm gì?
21. Làm thế nào để test onError sau khi đã phát chunk?
22. Vì sao test with mock ChatModel cần thực hiện cùng test repository readback?
23. Những tác động nào cần kiểm tra khi hai stream cùng conversation chạy song song?
24. Nếu Session Memory có event nhưng active view không thấy, có chắc write lỗi không?
25. Những thông tin nào nên log để chẩn đoán mà không lưu nội dung riêng tư?

## 42. Kết luận

**Dấu hiệu “streaming hiển thị nhưng không được lưu đầy đủ” trước hết là bài toán về vòng đời dữ liệu, không phải câu hỏi vì sao model tạo ít token.** Một chunk `onNext` đã hiển thị không xác nhận stream `onComplete`; downstream kết thúc có thể tương ứng với upstream `CANCEL`; model hoàn tất không tự chứng minh `ChatMemory.add(AssistantMessage)` đã commit.

Với `MessageChatMemoryAdvisor` legacy, hãy kiểm tra **Advisor thật đang chạy, tín hiệu Reactor, callback tổng hợp bằng `ChatClientMessageAggregator`, thao tác `add` và readback theo cùng conversation ID**. Sau đó phân biệt các nguyên nhân khác: eviction, TTL, repository khác instance, nhiều replica, tool loop và serialization.

Nếu nghiệp vụ cần bảo đảm “đã lưu rồi mới báo xong”, hãy thiết kế **turn state/idempotency, completed-turn writer và event ACK sau commit**, không tự ghi mỗi delta vào ChatMemory hoặc phát DONE khi persistence chưa xác nhận. Với stream bị hủy, giữ partial response **như trạng thái riêng** nếu cần, không giả làm assistant response hoàn chỉnh. Với Spring AI 2.1 trở lên, đánh giá Session Memory nhưng vẫn kiểm thử completion, cancellation và khả năng khôi phục.

Một hệ thống streaming đáng tin không chỉ **phát câu trả lời nhanh**, mà còn nói đúng **phần nào đã sinh, phần nào đã gửi, phần nào đã lưu và phần nào đủ điều kiện xuất hiện trong ký ức của lượt kế tiếp**.

## Tài liệu tham khảo chính thức

- [Spring AI – Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `MessageWindowChatMemory`, `MessageChatMemoryAdvisor`, repository và sự khác biệt với transcript.
- [Spring AI – Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `CallAdvisor`/`StreamAdvisor`, `StreamAdvisorChain` và aggregation qua `ChatClientMessageAggregator`.
- [Spring AI – Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `.call()`, `.stream()`, `.content()`, truyền conversation ID.
- [Spring AI – MessageChatMemoryAdvisor source](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-client-chat/src/main/java/org/springframework/ai/chat/client/advisor/MessageChatMemoryAdvisor.java): `before/after` và `adviseStream` ở nhánh phát triển, cần đối chiếu release.
- [Spring AI – ChatClientMessageAggregator Javadoc](https://docs.spring.io/spring-ai/docs/current-SNAPSHOT/api/org/springframework/ai/chat/client/ChatClientMessageAggregator.html): utility tổng hợp response streaming.
- [Spring AI – Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): thứ tự Memory Advisor với tool loop, giới hạn repository/roles.
- [Spring AI – Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): scheduler, streaming, write filters và session events.
- [Spring AI – Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): append-only log, active view và compaction.
- [Project Reactor – Reference Guide](https://projectreactor.io/docs/core/release/reference/): signal lifecycle, `doOnComplete`, `doFinally` và cancellation.
- [Reactor Test / StepVerifier](https://projectreactor.io/docs/test/release/api/reactor/test/StepVerifier.html): test publisher complete, error và cancel.
- [Spring AI issue #6340](https://github.com/spring-projects/spring-ai/issues/6340): ví dụ sự cố được báo cáo về streaming và tool calls; không suy rộng thành lỗi của mọi phiên bản/cấu hình.

*Các đoạn code có đánh dấu abstraction ứng dụng và giả định về API legacy. Trước khi dùng trong production, kiểm tra Spring AI BOM, Reactor/Java version, ChatModel, memory repository và tuyến SSE cụ thể. Phần viết local thuộc STEP 4; kiểm thử biên dịch/tích hợp và vòng Content QA học thuật được thực hiện ở STEP 6 theo quy trình.*
