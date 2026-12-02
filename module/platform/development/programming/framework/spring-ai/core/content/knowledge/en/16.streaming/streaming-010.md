# Giới hạn bộ đệm và tránh block trên luồng xử lý phản ứng

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích backpressure và lý do cần giới hạn bộ đệm trong pipeline reactive.
- Nhận biết những toán tử có thể tích lũy dữ liệu hoặc làm tăng mức sử dụng bộ nhớ.
- Chọn chiến lược buffer, drop hoặc latest theo ý nghĩa của dữ liệu.
- Tránh gọi API blocking trên event-loop hoặc luồng không blocking.
- Chuyển tác vụ blocking sang scheduler phù hợp khi chưa thể thay bằng API reactive.
- Thiết kế pipeline streaming Spring AI có giới hạn concurrency, timeout và xử lý cancellation.
- Kiểm thử backpressure, cancellation và hành vi khi vượt giới hạn tài nguyên.

## Vì sao phải giới hạn bộ đệm và tránh blocking?

Streaming với Spring AI thường trả về `Flux<String>` hoặc `Flux<ChatResponse>`. Dữ liệu được phát ra khi model đang sinh câu trả lời và có thể được chuyển tiếp qua service, controller, HTTP server rồi đến trình duyệt. Nếu một tầng nhận dữ liệu nhanh hơn tầng tiếp theo có thể xử lý, dữ liệu có thể tích lũy trong hàng đợi hoặc bộ đệm.

Nếu bộ đệm không có giới hạn, một client chậm hoặc một luồng sinh quá dài có thể giữ nhiều dữ liệu trong bộ nhớ. Khi có nhiều request đồng thời, tổng bộ nhớ tăng theo số luồng đang hoạt động. Trong trường hợp xấu, ứng dụng có thể gặp áp lực GC, độ trễ tăng hoặc hết heap.

Blocking trên luồng xử lý reactive cũng tạo ra vấn đề tương tự. Trong ứng dụng Spring WebFlux, event-loop thường phục vụ nhiều kết nối. Nếu một handler gọi JDBC đồng bộ, `Thread.sleep()` hoặc `.block()`, event-loop phải chờ và không thể xử lý các tín hiệu khác trong thời gian đó. Một thao tác blocking có thể làm chậm nhiều request không liên quan.

Vì vậy, pipeline cần hai nguyên tắc: kiểm soát lượng dữ liệu có thể chờ trong bộ nhớ và bảo đảm tác vụ blocking không chiếm luồng dành cho xử lý non-blocking.

## Backpressure là gì?

Reactive Streams có cơ chế backpressure để subscriber báo cho publisher biết nó sẵn sàng nhận bao nhiêu phần tử. Subscriber gửi yêu cầu thông qua demand; publisher chỉ nên phát số phần tử tương ứng với nhu cầu đã được yêu cầu.

Trong Reactor, `Flux` và `Mono` triển khai mô hình này. Một subscriber có thể yêu cầu từng phần tử, một nhóm phần tử hoặc số lượng không giới hạn. Toán tử trung gian có thể điều chỉnh demand và dùng queue nội bộ để tách tốc độ giữa upstream và downstream.

```mermaid
flowchart LR
    A[Chat model / provider] --> B[Spring AI Flux]
    B --> C[Service operators]
    C --> D[HTTP response]
    D --> E[Client]
    E -. demand / tốc độ tiêu thụ .-> D
    D -. điều tiết demand .-> C
    C -. điều tiết demand .-> B
```

Backpressure không đồng nghĩa mọi tầng đều dừng sinh ngay khi client chậm. Provider có thể có buffer nội bộ; adapter có thể nhận event từ socket rồi đưa vào queue; HTTP server hoặc proxy cũng có thể buffer dữ liệu. Cần kiểm tra cách adapter và transport thực tế xử lý demand.

Backpressure giúp các thành phần reactive phối hợp về tốc độ, nhưng ứng dụng vẫn cần giới hạn bộ nhớ, concurrency và thời gian sống của mỗi stream.

## Những nơi dữ liệu có thể bị tích lũy

Không phải mọi bộ đệm đều nằm trong một toán tử `onBackpressureBuffer`. Trong ứng dụng Spring AI, dữ liệu có thể được giữ ở nhiều lớp:

| Lớp | Ví dụ | Rủi ro |
|---|---|---|
| Provider/model | Event hoặc chunk đang chờ truyền qua kết nối. | Provider có thể giữ dữ liệu trước khi adapter đọc được. |
| Adapter và HTTP client | Queue nhận event, buffer byte hoặc response decoder. | Bộ đệm phụ thuộc thư viện và cấu hình. |
| Reactor operator | `publishOn`, `onBackpressureBuffer`, `buffer`, `collectList`. | Queue hoặc collection tăng theo lượng phần tử. |
| Ứng dụng | `StringBuilder`, cache, danh sách message, hàng đợi ghi log. | Tích lũy nội dung không giới hạn theo thời gian. |
| Web server và proxy | Buffer ghi response, gateway hoặc reverse proxy. | Dữ liệu có thể bị gom trước khi đến trình duyệt. |
| Client | JavaScript giữ toàn bộ nội dung đã nhận. | Tab có thể tiêu thụ nhiều bộ nhớ khi stream rất dài. |

Giới hạn một tầng không tự giới hạn tất cả tầng khác. Ví dụ, `spring.codec.max-in-memory-size` điều chỉnh giới hạn dữ liệu mà một số codec WebFlux có thể gom trong bộ nhớ; nó không phải giới hạn chung cho mọi queue Reactor, bộ đệm provider hay toàn bộ câu trả lời model.

## Những toán tử dễ làm tăng bộ nhớ

Một số toán tử hữu ích nhưng cần cân nhắc khi làm việc với stream dài:

| Toán tử/cách làm | Hành vi | Điều cần lưu ý |
|---|---|---|
| `collectList()` | Gom tất cả phần tử thành một `List` rồi phát một lần. | Bộ nhớ tăng theo tổng số phần tử. |
| `buffer()` | Gom phần tử thành các collection theo kích thước hoặc thời gian. | Mỗi collection chiếm bộ nhớ; phải xác định giới hạn. |
| `onBackpressureBuffer()` | Giữ phần tử khi downstream không tiêu thụ kịp. | Không tham số giới hạn có thể tạo buffer không phù hợp cho stream dài. |
| `publishOn(...)` | Tạo ranh giới scheduler và queue cho downstream. | Prefetch và tốc độ downstream ảnh hưởng queue nội bộ. |
| `cache()` / `replay()` | Giữ dữ liệu đã phát để subscriber sau có thể nhận lại. | Có thể giữ toàn bộ stream trong thời gian dài. |
| `StringBuilder` tích lũy chunk | Ghép toàn bộ câu trả lời thành một chuỗi. | Cần giới hạn độ dài và chỉ giữ khi nghiệp vụ thực sự cần. |

Ví dụ sau gom toàn bộ chunk trước khi trả kết quả:

```java
Mono<List<String>> allChunks = chatClient.prompt()
    .user(question)
    .stream()
    .content()
    .collectList();
```

Cách này phù hợp khi số phần tử nhỏ và nghiệp vụ thực sự cần danh sách. Với câu trả lời dài, nó làm mất lợi ích chuyển tiếp tăng dần và giữ toàn bộ chunk trong bộ nhớ. Nếu chỉ cần chuyển nội dung đến client, hãy trả `Flux<String>` trực tiếp.

## Chọn chiến lược backpressure

Reactor cung cấp một số chiến lược khi downstream không theo kịp. Lựa chọn phụ thuộc ý nghĩa của phần tử, không chỉ phụ thuộc hiệu năng.

### Buffer có giới hạn

`onBackpressureBuffer(maxSize)` giữ phần tử trong một buffer tối đa đã định. Khi vượt giới hạn, luồng báo lỗi overflow thay vì tiếp tục giữ vô hạn.

```java
Flux<String> boundedChunks = chatClient.prompt()
    .user(question)
    .stream()
    .content()
    .onBackpressureBuffer(128);
```

Số `128` là ví dụ, cần chọn dựa trên kích thước chunk, tốc độ tiêu thụ và ngân sách bộ nhớ. Khi buffer đầy, ứng dụng cần xử lý lỗi và thông báo luồng chưa hoàn tất. Không nên âm thầm coi phần nội dung đã nhận là câu trả lời hoàn chỉnh.

Có thể dùng overload có callback overflow hoặc chiến lược overflow nếu phiên bản Reactor đang dùng hỗ trợ:

```java
Flux<String> boundedChunks = source.onBackpressureBuffer(
    128,
    dropped -> log.warn("Stream buffer overflow"),
    BufferOverflowStrategy.DROP_OLDEST
);
```

Ví dụ này chỉ minh họa API của Reactor; cần xác minh overload và import `BufferOverflowStrategy` theo phiên bản. Với nội dung văn bản do model sinh, drop chunk thường làm câu trả lời bị mất đoạn. Chỉ dùng drop khi phần tử là dữ liệu có thể bỏ mà không làm hỏng ý nghĩa, hoặc giao thức có cơ chế phục hồi rõ ràng.

### Drop phần tử mới

`onBackpressureDrop()` bỏ những phần tử đến khi downstream chưa sẵn sàng nhận:

```java
Flux<MetricEvent> metrics = metricSource
    .onBackpressureDrop(event -> recordDroppedMetric(event));
```

Chiến lược này có thể phù hợp với metric hoặc sự kiện cập nhật mà phần tử mới hơn không nhất thiết phải chờ phần tử cũ. Không phù hợp để drop tùy tiện các chunk text của câu trả lời AI vì nội dung có thể trở nên thiếu hoặc sai nghĩa.

### Giữ phần tử mới nhất

`onBackpressureLatest()` giữ phần tử gần nhất khi downstream chưa tiêu thụ kịp:

```java
Flux<DashboardState> latestState = stateSource.onBackpressureLatest();
```

Chiến lược này hữu ích cho trạng thái dashboard hoặc số đo mà giá trị mới nhất quan trọng hơn toàn bộ lịch sử. Không phù hợp với chuỗi token/chunk của model vì bỏ phần tử ở giữa sẽ làm hỏng câu trả lời.

### Điều tiết demand bằng `limitRate`

`limitRate(n)` điều tiết cách subscriber yêu cầu dữ liệu từ upstream theo các nhóm nhỏ hơn:

```java
Flux<String> chunks = chatClient.prompt()
    .user(question)
    .stream()
    .content()
    .limitRate(32);
```

`limitRate` có thể giúp điều tiết demand và prefetch trong pipeline Reactor. Nó không phải giới hạn tổng kích thước câu trả lời, không phải giới hạn concurrency toàn hệ thống và không bảo đảm provider dừng sinh khi client chậm. Hãy kết hợp với giới hạn token, timeout và giới hạn số stream đang hoạt động.

## Giới hạn bộ nhớ khi tích lũy câu trả lời

Đôi khi ứng dụng cần lưu câu trả lời hoàn chỉnh sau khi đã gửi các chunk đến client. Có thể dùng `StringBuilder`, nhưng phải đặt giới hạn độ dài.

```java
private static final int MAX_CHARS = 100_000;

public Flux<String> streamAndStore(String conversationId, String question) {
    return Flux.defer(() -> {
        StringBuilder completeText = new StringBuilder();

        return chatClient.prompt()
            .user(question)
            .stream()
            .content()
            .handle((chunk, sink) -> {
                if (completeText.length() + chunk.length() > MAX_CHARS) {
                    sink.error(new IllegalStateException("AI response exceeded limit"));
                    return;
                }
                completeText.append(chunk);
                sink.next(chunk);
            })
            .concatWith(Flux.defer(() ->
                conversationRepository
                    .saveAssistantMessage(conversationId, completeText.toString())
                    .thenMany(Flux.<String>empty())
            ));
    });
}
```

Ví dụ giả định repository trả về `Mono<Void>`. `Flux.defer(...)` tạo bộ đệm riêng cho mỗi subscription; giới hạn ký tự bảo vệ ứng dụng trước response quá dài. Khi vượt giới hạn, luồng kết thúc bằng lỗi và không lưu phần text như một kết quả hoàn chỉnh.

Giới hạn ký tự là một hàng rào ứng dụng, không tương đương token limit của model. Nên đồng thời cấu hình giới hạn token đầu ra ở provider nếu được hỗ trợ. Nếu phải giữ nội dung lớn, cân nhắc ghi theo từng phần vào kho lưu trữ có giới hạn thay vì giữ toàn bộ trong heap.

## Blocking là gì trong ứng dụng reactive?

Một thao tác blocking giữ thread hiện tại cho đến khi công việc hoàn tất. Ví dụ:

- `Thread.sleep(...)`.
- Gọi JDBC hoặc JPA đồng bộ.
- Dùng `RestTemplate` hoặc HTTP client blocking.
- Đọc file đồng bộ hoặc truy cập filesystem chậm.
- Gọi `block()`, `blockFirst()` hoặc `blockLast()` trên một `Mono`/`Flux`.
- Chờ `Future.get()` hoặc `CompletableFuture.join()`.

Trong Spring WebFlux, Netty event-loop thường xử lý nhiều kết nối trên số lượng thread nhỏ. Nếu một handler blocking, event-loop không thể tiếp tục xử lý các kết nối khác được gán cho thread đó. Hậu quả có thể là latency tăng, throughput giảm và timeout dây chuyền.

Không phải mọi đoạn code dùng `Flux` đều tự động chạy trên event-loop. Reactor không tạo thread mới cho từng toán tử; tín hiệu thường chạy trên thread phát tín hiệu cho đến khi có ranh giới scheduler. Khi làm việc với WebFlux, cần biết thread nào đang thực thi từng đoạn code.

## Không gọi `block()` để lấy kết quả streaming

Ví dụ không nên dùng trong controller WebFlux:

```java
@GetMapping("/answer")
public String answer(String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .collectList()
        .block()
        .toString();
}
```

Đoạn code này chặn thread để chờ stream hoàn tất, đồng thời gom toàn bộ chunk. Nó làm mất lợi ích streaming và có thể gây lỗi khi gọi từ thread không cho phép blocking.

Hãy trả reactive type cho WebFlux:

```java
@GetMapping(value = "/answer", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
public Flux<String> answer(@RequestParam String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content();
}
```

Framework sẽ subscribe và ghi dữ liệu theo cơ chế reactive. Service/controller không cần tự gọi `subscribe()` hoặc `block()`.

## Ưu tiên API non-blocking từ đầu đến cuối

Nếu toàn bộ đường đi có API reactive, hãy giữ pipeline reactive:

- Dùng WebClient thay cho HTTP client blocking.
- Dùng R2DBC hoặc repository reactive thay cho JDBC/JPA blocking khi kiến trúc yêu cầu non-blocking.
- Dùng `Flux`/`Mono` xuyên suốt controller và service.
- Trả publisher về framework thay vì gọi `subscribe()` thủ công.
- Tránh chuyển reactive type sang `Future` rồi chờ đồng bộ.

Ví dụ kết hợp một lời gọi streaming AI với service reactive:

```java
public Flux<String> streamAnswer(String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .filter(chunk -> !chunk.isEmpty())
        .timeout(Duration.ofMinutes(2));
}
```

Timeout giúp kết thúc luồng nếu không có tín hiệu trong khoảng thời gian được cấu hình theo semantics của operator. Với stream dài, cần phân biệt timeout giữa các tín hiệu với deadline tổng của toàn request; chọn operator và chính sách phù hợp với yêu cầu nghiệp vụ.

## Khi phải gọi API blocking: dùng `boundedElastic`

Không phải thư viện nào cũng có API reactive. Nếu phải gọi một API blocking, hãy cô lập lời gọi đó trên scheduler dành cho blocking I/O, thường là `Schedulers.boundedElastic()`.

Ví dụ bọc một lời gọi `ChatModel.call(...)` đồng bộ:

```java
public Mono<String> askWithBlockingModel(String question) {
    return Mono.fromCallable(() -> {
        Prompt prompt = new Prompt(new UserMessage(question));
        ChatResponse response = chatModel.call(prompt);
        return response.getResult().getOutput().getText();
    }).subscribeOn(Schedulers.boundedElastic());
}
```

`fromCallable(...)` trì hoãn việc gọi cho đến khi có subscription. `subscribeOn(boundedElastic())` chuyển việc thực thi callable sang scheduler có giới hạn thread dành cho tác vụ blocking. Điều này tránh chiếm event-loop, nhưng lời gọi vẫn blocking trên một thread của bounded elastic và vẫn tiêu tốn tài nguyên.

Không dùng `boundedElastic` như cách che giấu mọi thao tác chậm. Cần giới hạn số công việc, đặt timeout, xử lý lỗi và theo dõi queue/thread. Khi có API non-blocking chính thức, ưu tiên dùng API đó.

## Phân biệt `subscribeOn` và `publishOn`

Hai toán tử thường dùng để thay đổi scheduler có phạm vi khác nhau:

| Toán tử | Tác động chính | Cách dùng thường gặp |
|---|---|---|
| `subscribeOn(scheduler)` | Ảnh hưởng nơi source được subscribe và bắt đầu thực thi. | Bọc nguồn blocking như `fromCallable(...)`. |
| `publishOn(scheduler)` | Chuyển các toán tử downstream sau vị trí đặt nó sang scheduler khác. | Cô lập một đoạn xử lý blocking hoặc CPU nặng ở giữa pipeline. |

Ví dụ `publishOn` cho một đoạn xử lý blocking:

```java
public Flux<String> streamWithLegacyLookup(String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .publishOn(Schedulers.boundedElastic())
        .map(chunk -> legacyAuditService.writeAndReturn(chunk));
}
```

Trong ví dụ, các toán tử downstream sau `publishOn` chạy trên bounded elastic. Tuy nhiên, gọi hàm blocking cho từng chunk có thể tạo nhiều tác vụ và tăng tải. Trong thực tế, nên gom hoặc ghi bất đồng bộ theo batch khi phù hợp; không chuyển cả pipeline sang scheduler khác nếu chỉ một thao tác cần cô lập.

Nếu cần giữ thứ tự trong khi xử lý từng chunk bất đồng bộ, cân nhắc `concatMap` hoặc một cơ chế tuần tự. `flatMap` có thể cho phép nhiều tác vụ chạy đồng thời và phát kết quả theo thứ tự hoàn tất, không nhất thiết theo thứ tự đầu vào.

## Không dùng `parallel()` cho blocking I/O

`Schedulers.parallel()` được thiết kế cho công việc CPU-bound, chẳng hạn phép tính thuần túy hoặc biến đổi dữ liệu tốn CPU. Không dùng nó để chạy JDBC, HTTP blocking hoặc đọc file chậm.

```java
Flux<Result> results = source
    .publishOn(Schedulers.parallel())
    .map(this::cpuIntensiveTransform);
```

Với blocking I/O, dùng bounded elastic hoặc API reactive. Với CPU-bound, có thể dùng parallel nhưng cần kiểm soát số worker và không tạo quá nhiều công việc nặng cùng lúc.

## Giới hạn concurrency khi có nhiều stream

Một request streaming có thể nhẹ, nhưng hàng trăm request cùng lúc sẽ tạo nhiều kết nối provider, subscription và buffer. Cần giới hạn số luồng đồng thời.

Với nhiều câu hỏi được xử lý trong một pipeline, `flatMap` có tham số concurrency:

```java
Flux<AnswerChunk> answers = Flux.fromIterable(questions)
    .flatMap(question ->
        chatClient.prompt()
            .user(question)
            .stream()
            .content()
            .map(chunk -> new AnswerChunk(question.id(), chunk)),
        4
    );
```

Tham số `4` giới hạn số inner publisher được subscribe đồng thời trong pipeline này. Nó không phải giới hạn toàn cục cho mọi HTTP request của ứng dụng. Muốn có giới hạn toàn hệ thống hoặc theo tenant, cần thêm bulkhead, semaphore, rate limiter hoặc giới hạn ở gateway.

Nếu phải giữ thứ tự câu hỏi, dùng `concatMap` hoặc thiết kế luồng theo conversation. `flatMap` cho phép xen kẽ chunk từ nhiều câu hỏi; vì vậy cần gắn ID để phân biệt luồng.

## Tránh tự subscribe trong service

Một anti-pattern phổ biến là gọi `subscribe()` bên trong service rồi trả về `void`:

```java
public void startAnswer(String question) {
    chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .subscribe(this::sendToClient);
}
```

Cách này khiến framework không còn quản lý trực tiếp subscription của request. Cancellation từ client có thể không truyền đến luồng model; lỗi cũng khó được chuyển về HTTP response và lifecycle khó kiểm thử.

Hãy trả `Flux` cho controller hoặc thành phần điều phối:

```java
public Flux<String> streamAnswer(String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content();
}
```

Chỉ gọi `subscribe()` ở những nơi thực sự là điểm khởi tạo một tác vụ nền độc lập và đã có cơ chế quản lý lifecycle, lỗi, retry, shutdown và quan sát phù hợp.

## Hủy subscription và giải phóng tài nguyên

Khi client đóng kết nối, subscription có thể bị cancel. Dùng `doFinally(...)` để ghi nhận tín hiệu kết thúc hoặc giải phóng tài nguyên:

```java
public Flux<String> streamAnswer(String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .doFinally(signal -> log.debug("AI stream finished: {}", signal));
}
```

`doFinally` có thể nhận các tín hiệu như hoàn tất, lỗi hoặc cancel. Không thực hiện công việc blocking nặng bên trong callback này. Nếu cần ghi trạng thái vào database blocking, hãy chuyển nó sang cơ chế phù hợp và bảo đảm không làm chậm việc giải phóng luồng.

Cancellation của Reactor không bảo đảm provider dừng sinh hoặc ngừng tính phí tức thì. Hành vi phụ thuộc adapter và provider. Cần quan sát request bị hủy và xác minh khả năng hủy upstream trong môi trường thực tế.

## Timeout và giới hạn tổng tài nguyên

Một pipeline streaming nên có các giới hạn phù hợp:

- **Prompt size:** giới hạn dữ liệu đầu vào và lịch sử hội thoại.
- **Output size:** giới hạn token đầu ra ở provider và giới hạn ký tự ở ứng dụng nếu cần.
- **Idle timeout:** giới hạn thời gian không nhận được chunk.
- **Total deadline:** giới hạn tổng thời gian của một lượt sinh.
- **Concurrency:** giới hạn số stream đồng thời.
- **Buffer size:** giới hạn queue và bộ đệm do ứng dụng tạo.
- **Rate limit:** giới hạn tần suất request theo người dùng/tenant.

Không có một giá trị timeout hoặc buffer phù hợp cho mọi ứng dụng. Hãy dựa trên kích thước chunk, độ trễ provider, tốc độ client và ngân sách tài nguyên, sau đó quan sát để điều chỉnh.

## Kiểm thử backpressure và blocking

### Kiểm thử demand và cancellation

`StepVerifier` có thể điều khiển demand để kiểm tra publisher:

```java
StepVerifier.create(aiChatService.streamAnswer("Giải thích Spring AI."), 0)
    .thenRequest(1)
    .expectNextCount(1)
    .thenCancel()
    .verify();
```

Ví dụ này subscribe với demand ban đầu bằng 0, yêu cầu một phần tử rồi cancel. Dùng nguồn `Flux` giả có thể kiểm tra toán tử và lifecycle mà không gọi provider thật.

### Kiểm thử overflow

Với nguồn test được điều khiển, kiểm tra buffer có giới hạn báo overflow khi vượt sức chứa. Xác minh ứng dụng chuyển lỗi thành trạng thái phù hợp và không lưu nội dung dở dang như kết quả hoàn chỉnh.

### Phát hiện blocking

Có thể dùng BlockHound trong test hoặc môi trường phát triển để phát hiện một số lời gọi blocking trên thread được đánh dấu non-blocking. Công cụ này hỗ trợ tìm lỗi nhưng không thay thế việc review scheduler và đo tải thực tế.

### Kiểm thử tích hợp

Với provider thật, kiểm tra:

- Stream phát dữ liệu tăng dần.
- Client chậm hoặc cancel không làm queue tăng vô hạn.
- Timeout và giới hạn concurrency có hiệu lực.
- Lỗi provider không làm lộ thông tin nhạy cảm.
- Tác vụ blocking được cô lập và không làm nghẽn event-loop.
- Metric ghi nhận thời gian chunk đầu, thời gian hoàn tất, số stream đồng thời và lỗi overflow.

## Checklist trước khi triển khai

- [ ] Không gọi `.block()`, `blockFirst()`, `blockLast()` hoặc `Thread.sleep()` trên event-loop.
- [ ] Controller/service reactive trả `Flux` hoặc `Mono` thay vì tự subscribe.
- [ ] Không dùng `collectList()` hoặc buffer không giới hạn cho stream dài.
- [ ] Mọi buffer do ứng dụng tạo đều có giới hạn và chính sách overflow.
- [ ] Không drop chunk text nếu chưa có cách phát hiện/phục hồi dữ liệu bị thiếu.
- [ ] Blocking I/O được thay bằng API reactive hoặc cô lập trên `boundedElastic`.
- [ ] CPU-bound và blocking I/O dùng scheduler phù hợp.
- [ ] Có giới hạn concurrency, timeout, prompt size và output size.
- [ ] Cancellation được truyền và tài nguyên được giải phóng theo khả năng adapter.
- [ ] Có test cho backpressure, overflow, lỗi, cancel và tải đồng thời.

## Ghi nhớ

- Backpressure cho phép subscriber điều tiết demand; nó không bảo đảm mọi buffer của provider, adapter, server và client đều được kiểm soát tự động.
- Dùng buffer có giới hạn và chọn overflow policy theo ý nghĩa dữ liệu. Drop/latest phù hợp với một số trạng thái hoặc metric, thường không phù hợp với chunk văn bản cần giữ nguyên.
- `collectList()`, `buffer()`, `cache()` và bộ tích lũy chuỗi có thể làm bộ nhớ tăng theo kích thước stream.
- Tránh blocking trên event-loop; ưu tiên API non-blocking và trả publisher về framework.
- Khi phải gọi API blocking, bọc bằng `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())` hoặc cô lập đoạn downstream bằng scheduler phù hợp.
- `subscribeOn` điều khiển nơi source bắt đầu thực thi; `publishOn` chuyển scheduler cho các toán tử downstream.
- Giới hạn concurrency, timeout, kích thước đầu vào/đầu ra và bộ đệm; kiểm thử demand, overflow, cancellation và blocking.
