# Hủy yêu cầu, ngắt kết nối và giải phóng tài nguyên

Streaming trong Spring AI cho phép ứng dụng nhận nội dung model sinh ra theo từng phần thay vì chờ toàn bộ câu trả lời. Khi người dùng đóng trang, trình duyệt hủy request, mạng bị ngắt hoặc server áp dụng timeout, luồng không còn người nhận kết quả. Nếu ứng dụng tiếp tục giữ kết nối tới provider, giữ buffer hoặc giữ tài nguyên dành riêng cho request, hệ thống có thể tốn chi phí và tài nguyên cho một tác vụ không còn hữu ích.

Trong Spring WebFlux và Reactor, việc hủy subscription được biểu diễn bằng tín hiệu cancellation. Tín hiệu này có thể lan ngược qua chuỗi reactive tới publisher nguồn. Spring AI adapter và HTTP client quyết định mức độ cancellation có thể dừng request đang gửi tới provider. Vì vậy, ứng dụng cần thiết kế luồng để xử lý cancellation, giải phóng tài nguyên, phân biệt kết quả hoàn tất với kết quả dở dang và kiểm thử hành vi khi subscriber hủy.

Bài học này tập trung vào vòng đời của một stream, cách xử lý khi client disconnect, cách dùng `doOnCancel`, `doFinally` và `usingWhen`, cùng các lưu ý về timeout, backpressure, persistence và quan sát vận hành.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô tả vòng đời subscription của một luồng streaming trong Reactor.
- Phân biệt complete, error và cancel.
- Giải thích cancellation khi client ngắt kết nối trong Spring WebFlux.
- Dùng `doOnCancel` và `doFinally` để quan sát vòng đời request.
- Giải phóng tài nguyên đồng bộ và bất đồng bộ đúng cách.
- Kết hợp timeout, cancellation và xử lý lỗi mà không giữ tài nguyên thừa.
- Tránh lưu kết quả stream chưa hoàn tất như một câu trả lời hoàn chỉnh.
- Kiểm thử cancellation, cleanup, disconnect và nhiều request đồng thời.

## 1. Vòng đời của một stream

### Từ request đến subscription

Với `ChatClient`, có thể yêu cầu nội dung theo luồng bằng `.stream().content()`. Với `ChatModel`, có thể dùng `chatModel.stream(prompt)` để nhận các `ChatResponse` theo từng phần, tùy adapter và phiên bản hỗ trợ.

Một luồng đơn giản:

```mermaid
sequenceDiagram
    participant Browser as Trình duyệt
    participant Server as Spring WebFlux
    participant Reactor as Flux pipeline
    participant AI as Spring AI adapter
    participant Provider as Model provider
    Browser->>Server: HTTP request
    Server->>Reactor: Subscribe
    Reactor->>AI: Yêu cầu stream
    AI->>Provider: Gửi prompt
    Provider-->>AI: Chunk 1, chunk 2, ...
    AI-->>Reactor: onNext(chunk)
    Reactor-->>Server: Phát nội dung
    Server-->>Browser: Stream response
    Browser-->>Server: Disconnect / cancel
    Server->>Reactor: Cancel subscription
    Reactor->>AI: Lan truyền cancellation
    AI->>Provider: Hủy request nếu transport hỗ trợ
```

`Flux` mô tả một chuỗi phần tử bất đồng bộ. Khi có subscriber, pipeline bắt đầu xử lý theo cơ chế của publisher. Subscriber có thể nhận dữ liệu, nhận lỗi, nhận tín hiệu hoàn tất hoặc hủy subscription trước khi hoàn tất.

### Ba tín hiệu kết thúc cần phân biệt

| Tín hiệu | Ý nghĩa | Hành động thường phù hợp |
|---|---|---|
| `ON_COMPLETE` | Publisher kết thúc bình thường | Đánh dấu stream hoàn tất, chốt kết quả nếu hợp lệ |
| `ON_ERROR` | Publisher kết thúc do lỗi | Ghi nhận lỗi, giải phóng tài nguyên, đánh dấu thất bại |
| `CANCEL` | Subscriber không muốn nhận tiếp dữ liệu | Dừng công việc có thể dừng, giải phóng tài nguyên, không coi kết quả là hoàn chỉnh |

Cancellation không nhất thiết là một exception được gửi xuống subscriber. Nó là tín hiệu điều khiển từ phía downstream về upstream. Vì vậy, không thể chỉ dựa vào `onError` hoặc `onComplete` để phát hiện mọi trường hợp người dùng rời đi.

### Cancellation có thể đến từ đâu?

- Người dùng đóng tab hoặc điều hướng sang trang khác.
- Frontend chủ động abort `fetch` hoặc hủy subscription.
- Trình duyệt mất mạng hoặc thiết bị chuyển mạng.
- Reverse proxy hoặc load balancer đóng kết nối.
- Một operator như `timeout`, `take` hoặc `switchMap` hủy upstream.
- Code phía server gọi `Disposable.dispose()` trên subscription do chính nó quản lý.
- Ứng dụng đóng hoặc hủy tác vụ theo chính sách vận hành.

Không phải mọi cancellation đều có nghĩa người dùng chủ động bấm nút dừng. Khi quan sát, nên ghi nhận loại tín hiệu và request ID; nếu cần biết nguyên nhân cụ thể, ứng dụng phải có metadata riêng từ tầng HTTP hoặc use case.

## 2. Client disconnect trong Spring WebFlux

Khi controller WebFlux trả về `Flux`, framework đăng ký và quản lý subscription để ghi dữ liệu ra HTTP response. Nếu kết nối client bị đóng và server phát hiện được, subscription gắn với response có thể bị hủy. Cancellation sau đó được lan truyền qua reactive pipeline.

Ví dụ controller trả stream:

```java
@RestController
@RequestMapping("/api/assistant")
public class AssistantController {
    private final AssistantStreamingService streamingService;

    public AssistantController(AssistantStreamingService streamingService) {
        this.streamingService = streamingService;
    }

    @GetMapping(value = "/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<String> stream(@RequestParam String question) {
        return streamingService.streamAnswer(question);
    }
}
```

Controller chỉ trả về publisher. Không gọi `subscribe()` thủ công và không dùng `block()` để chờ kết quả. Khi tự subscribe bên trong controller, ứng dụng tách công việc khỏi vòng đời HTTP request; framework không còn quản lý subscription đó theo cùng cách và client disconnect có thể không hủy tác vụ nền.

### Không phải disconnect nào cũng được phát hiện tức thì

Server có thể chỉ biết client đã rời đi khi lần ghi tiếp theo thất bại hoặc TCP/proxy phát hiện kết nối đóng. Mạng trung gian có thể giữ kết nối thêm một khoảng thời gian. Vì vậy:

- Không dựa vào disconnect làm cơ chế timeout duy nhất.
- Cấu hình timeout và idle timeout ở các tầng phù hợp.
- Kiểm tra timeout của reverse proxy/load balancer và server.
- Theo dõi thời gian từ lúc client rời đi tới lúc cancellation được ghi nhận.
- Kiểm thử qua đúng kiểu deployment nếu ứng dụng đi qua proxy hoặc gateway.

### MVC và WebFlux có vòng đời khác nhau

Ví dụ trong bài sử dụng Spring WebFlux và Reactor `Flux`. Nếu ứng dụng dùng Spring MVC với `SseEmitter` hoặc cơ chế streaming servlet, callback đóng kết nối và cách cleanup sẽ khác. Không sao chép trực tiếp operator Reactor vào luồng servlet mà không kiểm tra API lifecycle của cơ chế streaming đang dùng.

## 3. Cancellation lan tới provider đến đâu?

Reactor có thể hủy subscription upstream, nhưng điều đó không tự động bảo đảm model provider đã dừng tính toán hoặc ngừng tính phí ngay lập tức. Khả năng dừng request phụ thuộc vào:

- Spring AI provider adapter đang sử dụng.
- HTTP client và transport hỗ trợ cancel request như thế nào.
- Request đã được gửi tới provider ở giai đoạn nào.
- Provider có hỗ trợ hủy generation hoặc đóng stream ở phía server hay không.
- Proxy/gateway có chuyển tiếp việc đóng kết nối hay tiếp tục xử lý request.

Nếu adapter phản ánh cancellation xuống HTTP transport, kết nối có thể được đóng hoặc request bị hủy. Nếu transport/provider không hỗ trợ hủy generation đã bắt đầu, model có thể tiếp tục xử lý ở phía server dù ứng dụng không còn nhận chunk. Cần kiểm tra tài liệu và hành vi thực tế của adapter/model đang triển khai.

Do đó, nên phân biệt hai mục tiêu:

1. **Giải phóng tài nguyên phía ứng dụng**: dừng subscription, ngừng xử lý chunk, đóng tài nguyên và không giữ buffer vô ích.
2. **Dừng generation phía provider**: phụ thuộc khả năng cancellation của adapter, transport và provider.

Ứng dụng có thể bảo đảm mục tiêu thứ nhất trong pipeline của mình; không nên hứa chắc mục tiêu thứ hai nếu chưa xác minh được.

## 4. Dùng `doOnCancel` và `doFinally`

### `doOnCancel`

`doOnCancel(...)` chạy khi subscription bị hủy. Nó phù hợp cho hành động quan sát hoặc cleanup đơn giản, không blocking:

```java
public Flux<String> streamAnswer(String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .doOnCancel(() -> log.info("AI stream subscription cancelled"));
}
```

Trong ứng dụng thực tế, nên ghi request ID, task type và thời gian xử lý thay vì chỉ ghi một dòng log chung. Không ghi câu hỏi hoặc nội dung prompt nếu có thể chứa dữ liệu nhạy cảm.

`doOnCancel` không được gọi khi publisher hoàn tất bình thường hoặc kết thúc bằng lỗi. Vì vậy, nó không thay thế cleanup cần chạy trong mọi đường kết thúc.

### `doFinally`

`doFinally(...)` nhận `SignalType` khi pipeline kết thúc bằng complete, error hoặc cancel. Nó phù hợp để ghi nhận kết quả cuối cùng và thực hiện cleanup đồng bộ, ngắn gọn:

```java
public Flux<String> streamAnswer(String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .doFinally(signal -> {
            switch (signal) {
                case ON_COMPLETE -> metrics.recordCompleted();
                case ON_ERROR -> metrics.recordFailed();
                case CANCEL -> metrics.recordCancelled();
                default -> metrics.recordOtherTermination();
            }
        });
}
```

`doFinally` có thể chạy cho cả ba trạng thái kết thúc. Callback của nó chạy đồng bộ trên thread đang phát tín hiệu; không thực hiện thao tác blocking hoặc gọi dịch vụ mạng chậm bên trong callback. Nếu cần ghi dữ liệu bất đồng bộ, hãy chuyển event sang cơ chế phù hợp hoặc dùng resource lifecycle operator.

### Vị trí operator ảnh hưởng tín hiệu được quan sát

Các operator có thể thay đổi tín hiệu nhìn thấy ở phía trước và phía sau chúng. Ví dụ, `timeout` có thể hủy upstream rồi phát `TimeoutException` downstream. Một `doFinally` đặt trước `timeout` có thể quan sát `CANCEL`; một `doFinally` đặt sau `timeout` có thể quan sát `ON_ERROR`.

Ví dụ:

```java
Flux<String> providerStream = chatClient.prompt()
    .user(question)
    .stream()
    .content()
    .doFinally(upstreamSignal ->
        metrics.recordProviderStreamTermination(upstreamSignal));

return providerStream
    .timeout(Duration.ofSeconds(45))
    .doOnError(TimeoutException.class,
        error -> metrics.recordRequestTimeout());
```

Khi timeout, upstream stream bị hủy; phía downstream nhận timeout error. Đặt metric ở đúng vị trí giúp phân biệt provider stream bị cancel bởi operator với request kết thúc lỗi ở phía caller.

## 5. Giải phóng tài nguyên đúng vòng đời

Một request streaming có thể giữ nhiều tài nguyên:

- Kết nối HTTP tới provider.
- Slot concurrency hoặc semaphore permit.
- Buffer chứa chunk hoặc nội dung đang ghép.
- Tài nguyên tạm như file, stream đọc dữ liệu hoặc handle.
- Transaction hoặc session do ứng dụng tự mở.
- Subscription tới một publisher khác.

Tài nguyên cần được giải phóng khi hoàn tất, lỗi hoặc cancellation. Chỉ dùng `doOnCancel` để đóng tài nguyên sẽ bỏ sót complete và error. Chỉ dùng `doFinally` cũng không phù hợp nếu cleanup cần thao tác bất đồng bộ hoặc phải chờ hoàn tất.

### Cleanup đồng bộ đơn giản

Nếu tài nguyên có thao tác đóng đồng bộ, có thể dùng `doFinally`:

```java
return source
    .doFinally(signal -> localHandle.close());
```

Đảm bảo `close()` nhanh, an toàn khi gọi và không ném lỗi làm che mất kết quả gốc. Nếu cleanup có thể block, không chạy trực tiếp trên event loop.

### Cleanup bất đồng bộ bằng `usingWhen`

Với tài nguyên cần acquire/release bất đồng bộ, Reactor cung cấp `usingWhen`. Operator này cho phép định nghĩa cách giải phóng khi complete, error và cancel:

```java
public Flux<String> streamWithPermit(String question) {
    return Flux.usingWhen(
        permitService.acquire(),
        permit -> chatClient.prompt()
            .user(question)
            .stream()
            .content(),
        permit -> permit.release(),
        (permit, error) -> permit.release(),
        permit -> permit.release()
    );
}
```

Ví dụ giả định `acquire()` trả về `Publisher<Permit>` và `release()` trả về `Publisher<?>` phù hợp. `usingWhen` gọi nhánh cleanup tương ứng với complete, error hoặc cancel, giúp tránh giữ permit khi client ngắt kết nối. Trong production, cần bảo đảm `release()` idempotent hoặc được thiết kế để chỉ giải phóng một lần.

Không acquire permit trước khi tạo publisher rồi quên release nếu publisher chưa được subscribe. Hãy gắn việc acquire với subscription bằng `usingWhen` hoặc một cơ chế quản lý resource reactive tương đương.

### Không blocking trong cleanup

Trong WebFlux, event loop xử lý nhiều kết nối. Gọi `block()`, chờ lock lâu hoặc thực hiện I/O đồng bộ trong `doFinally` có thể làm chậm các request khác. Nếu buộc phải gọi API cleanup blocking, hãy chuyển sang scheduler phù hợp và cân nhắc liệu resource đó có thể được quản lý bất đồng bộ tốt hơn hay không.

## 6. Xây dựng service streaming có cancellation hook

Một service có thể dùng `Flux.defer` để tạo prompt và stream riêng khi có subscription. Điều này giúp dữ liệu request và metric state được tạo trong phạm vi từng lần subscribe:

```java
@Service
public class AssistantStreamingService {
    private final ChatClient chatClient;
    private final StreamMetrics metrics;

    public AssistantStreamingService(
            ChatClient chatClient,
            StreamMetrics metrics) {
        this.chatClient = chatClient;
        this.metrics = metrics;
    }

    public Flux<String> streamAnswer(String question) {
        String validatedQuestion = validate(question);

        return Flux.defer(() -> {
            long startedAt = System.nanoTime();

            return chatClient.prompt()
                .system("Trả lời bằng tiếng Việt, rõ ràng và đúng trọng tâm.")
                .user(validatedQuestion)
                .stream()
                .content()
                .doFinally(signal -> metrics.recordTermination(
                    signal,
                    System.nanoTime() - startedAt
                ));
        });
    }

    private String validate(String question) {
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("question must not be blank");
        }
        if (question.length() > 10_000) {
            throw new IllegalArgumentException("question is too long");
        }
        return question.trim();
    }
}
```

`Flux.defer` tạo pipeline khi có subscription; biến `startedAt` được giữ riêng cho subscription đó. Mỗi subscription mới có thể tạo một lần gọi model mới và phát sinh chi phí mới, tùy cách adapter thực hiện request. Vì vậy, không phát lại cùng publisher cho nhiều subscriber nếu chưa chủ đích thiết kế multicast/cache và hiểu rõ tác động dữ liệu, cancellation và billing.

Trong ví dụ, validation xảy ra trước khi trả publisher. Nếu cần validation cũng diễn ra trong subscription, có thể chuyển nó vào trong `Flux.defer` và dùng `Flux.error(...)` cho lỗi. Hãy chọn cách nhất quán với hợp đồng API và cách controller xử lý lỗi.

## 7. Timeout và hủy tác vụ dài

Cancellation có thể được kích hoạt bởi timeout ở tầng ứng dụng:

```java
return chatClient.prompt()
    .user(question)
    .stream()
    .content()
    .timeout(Duration.ofSeconds(45));
```

Nếu không có phần tử mới trong thời gian timeout, operator có thể phát `TimeoutException` và hủy upstream. Với streaming, cần phân biệt timeout tổng của request và timeout giữa hai chunk (idle timeout). `timeout(Duration)` áp dụng theo tín hiệu upstream; nếu stream có chunk đều đặn nhưng tổng thời gian quá dài, timeout kiểu idle có thể không giới hạn tổng thời lượng.

Có thể đặt timeout tổng riêng bằng cách theo dõi thời gian từ lúc bắt đầu subscription hoặc dùng cơ chế timeout phù hợp. Chọn giá trị dựa trên tác vụ, provider, proxy và yêu cầu trải nghiệm người dùng.

### Khi timeout xảy ra sau khi đã phát một phần nội dung

Người dùng có thể đã nhận một số chunk trước khi timeout. Phần nội dung đó là output dở dang, không mặc nhiên là câu trả lời hoàn chỉnh. API nên có cách biểu diễn lỗi hoặc trạng thái kết thúc để frontend biết stream bị dừng.

Không bắt timeout rồi phát thêm một chuỗi như “Hoàn tất” nếu model chưa hoàn tất. Nếu cần fallback, hãy biểu diễn rõ đó là kết quả dự phòng và giữ trạng thái ban đầu của lần gọi.

### Timeout ở nhiều tầng

Ứng dụng có thể có timeout tại:

- HTTP client gọi provider.
- Provider adapter hoặc SDK.
- Reactive pipeline của service.
- Web server và reverse proxy.
- Gateway hoặc load balancer.
- Client/browser.

Các timeout cần tương thích. Nếu proxy đóng kết nối sau 30 giây nhưng service timeout sau 90 giây, ứng dụng có thể tiếp tục làm việc trong 60 giây sau khi client đã rời đi. Hãy xác định tầng nào là giới hạn tổng, tầng nào là idle timeout và cách cancellation lan giữa chúng.

## 8. Backpressure và buffer khi client nhận chậm

Backpressure là cơ chế subscriber báo cho publisher lượng phần tử mà nó sẵn sàng nhận. Reactor hỗ trợ truyền nhu cầu qua pipeline, nhưng HTTP transport và provider có thể có buffer riêng. Vì vậy, backpressure trong pipeline không tự động bảo đảm provider chỉ sinh đúng tốc độ client đang đọc.

Các nguyên tắc:

- Không gom toàn bộ stream vào `collectList()` nếu mục tiêu là phát từng chunk.
- Tránh `cache()` hoặc `replay()` trên stream chứa dữ liệu người dùng nếu không có yêu cầu rõ ràng.
- Không dùng `onBackpressureBuffer()` không giới hạn cho luồng có thể kéo dài.
- Giới hạn kích thước buffer nếu cần buffering.
- Xử lý chunk nhanh và tránh blocking event loop.
- Theo dõi số chunk, buffer, thời gian chờ và tốc độ tiêu thụ.
- Xem xét hủy request nếu downstream không còn khả năng tiêu thụ trong thời gian cho phép.

Nếu dùng `publishOn` hoặc `subscribeOn`, hãy hiểu scheduler và queue được tạo ra. Việc chuyển scheduler không tự sửa được buffer không giới hạn hoặc một tác vụ blocking kéo dài.

## 9. Xử lý dữ liệu dở dang và lưu kết quả

Một stream có thể kết thúc theo ba cách: complete, error hoặc cancel. Nếu ứng dụng lưu câu trả lời vào database, cần phân biệt trạng thái:

| Trạng thái | Ý nghĩa | Cách lưu phù hợp |
|---|---|---|
| `COMPLETED` | Model stream kết thúc bình thường và output đã được xác thực | Có thể lưu kết quả hoàn chỉnh |
| `FAILED` | Stream lỗi hoặc response không hợp lệ | Lưu trạng thái lỗi và mã chẩn đoán đã lọc |
| `CANCELLED` | Subscriber hủy trước khi hoàn tất | Đánh dấu dở dang hoặc không lưu nội dung tùy chính sách |
| `TIMED_OUT` | Hết thời gian cho phép | Đánh dấu timeout; không coi chunk đã nhận là kết quả cuối |

Nếu cần giữ nội dung đã phát để hỗ trợ tiếp tục hoặc kiểm toán, hãy lưu dưới dạng bản nháp/partial với trạng thái rõ ràng. Không đưa partial output vào quy trình nghiệp vụ như thể model đã hoàn tất.

### Ghi trạng thái hoàn tất

Không nên ghi trạng thái `COMPLETED` trong `doOnNext`, vì mỗi chunk chỉ là một phần nội dung. Hãy ghi hoàn tất khi publisher kết thúc bình thường và các bước parse/validation đã thành công. Với luồng có side effect, đảm bảo chỉ thực hiện commit một lần.

Nếu cleanup hoặc ghi audit cần bất đồng bộ, hãy nối thao tác đó vào pipeline bằng operator phù hợp thay vì khởi chạy một tác vụ fire-and-forget trong `doFinally` rồi giả định nó đã hoàn tất trước khi request kết thúc.

## 10. Tránh subscription và công việc nền ngoài ý muốn

Một lỗi thường gặp là gọi `subscribe()` bên trong service:

```java
// Không nên cho HTTP streaming: service tự tạo subscription tách rời.
public void start(String question) {
    chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .subscribe(this::processChunk);
}
```

Trong cách này, caller không nhận được publisher để gắn vòng đời công việc với HTTP response. Client disconnect không tự động hủy subscription mà service đã tạo riêng. Nếu thật sự cần một tác vụ nền độc lập với client, hãy thiết kế job có ID, trạng thái, timeout, cancellation endpoint, persistence và quản lý tài nguyên riêng. Đừng vô tình biến một endpoint streaming thành job nền.

Với controller WebFlux, trả `Flux` để framework subscribe. Với service, trả publisher để caller quyết định cách compose và quản lý lifecycle.

## 11. Quan sát cancellation và cleanup

Nên ghi nhận các số liệu:

- Số stream bắt đầu, hoàn tất, lỗi, bị hủy và timeout.
- Thời gian từ lúc bắt đầu tới lúc kết thúc.
- Thời gian phát chunk đầu tiên (time to first token/chunk).
- Số chunk hoặc lượng dữ liệu đã phát trước khi hủy.
- Số request provider còn hoạt động sau khi HTTP response kết thúc.
- Số permit/connection đang sử dụng và số cleanup thất bại.
- Provider, model, task type và prompt version đã được lọc.

Gắn request ID hoặc trace ID để liên kết controller, service, adapter và provider call. Không ghi prompt đầy đủ, API key, Authorization header hoặc dữ liệu cá nhân chỉ để chẩn đoán disconnect.

### Phân biệt cancel và timeout trong metric

Một timeout operator có thể hủy upstream nhưng phát lỗi ở downstream. Nếu chỉ đếm `CANCEL` ở một vị trí, có thể không biết timeout đã xảy ra. Hãy ghi nhận timeout ở operator tạo timeout và ghi nhận termination của provider stream ở vị trí upstream. Dùng cùng request ID để liên kết hai sự kiện.

### Cảnh báo về metric cardinality

Không dùng question text, user ID, conversation ID hoặc request ID làm nhãn metric. Những giá trị này có thể có số lượng rất lớn và làm hệ thống metrics phình to. Đưa định danh vào log/trace có kiểm soát; metric chỉ nên dùng nhãn có tập giá trị giới hạn như provider, model family, task type và outcome.

## 12. Kiểm thử cancellation và cleanup

### Unit test bằng `StepVerifier`

Reactor Test cung cấp `StepVerifier` để kiểm tra publisher phát dữ liệu và phản ứng khi subscriber hủy.

```java
StepVerifier.create(service.streamAnswer("Giải thích Spring AI"))
    .expectNextCount(1)
    .thenCancel()
    .verify();
```

Ví dụ yêu cầu stream phát ít nhất một phần tử trước khi hủy. Trong test thực tế, dùng fake hoặc mock provider stream có thể điều khiển được để tránh gọi model thật và tránh phụ thuộc vào tốc độ mạng.

### Xác nhận cancellation lan upstream

Có thể tạo publisher test ghi nhận callback khi bị hủy:

```java
AtomicBoolean upstreamCancelled = new AtomicBoolean();

Flux<String> source = Flux.<String>create(sink -> {
    sink.onCancel(() -> upstreamCancelled.set(true));
});

StepVerifier.create(source)
    .thenCancel()
    .verify();

assertThat(upstreamCancelled).isTrue();
```

Test này xác nhận hành vi Reactor của publisher giả lập. Nó không chứng minh provider thật đã dừng generation; việc đó cần integration test với adapter/transport đang dùng và quan sát phía provider nếu có thể.

### Kiểm thử cleanup ở cả ba đường kết thúc

Với resource quản lý bằng `usingWhen`, viết test cho:

- Publisher complete: release được gọi.
- Publisher error: nhánh cleanup error được gọi.
- Subscriber cancel: nhánh cleanup cancel được gọi.

Kiểm tra permit hoặc handle được trả lại đúng một lần và lỗi cleanup không che mất nguyên nhân gốc nếu publisher đã thất bại.

### Kiểm thử HTTP disconnect

Ở mức integration, dùng WebFlux test client hoặc môi trường test gần production để mở stream rồi hủy subscription/đóng kết nối. Xác nhận controller không giữ tác vụ vô thời hạn, cancellation được ghi nhận và resource count trở về mức bình thường.

Disconnect qua proxy có thể khác disconnect trực tiếp tới server. Nếu production dùng gateway/load balancer, cần có test hoặc kiểm tra vận hành qua chính đường mạng đó.

### Kiểm thử timeout và partial output

Giả lập publisher phát một số chunk rồi không phát tiếp. Xác nhận timeout được báo, upstream bị hủy, kết quả không được đánh dấu hoàn tất và cleanup vẫn chạy. Kiểm tra cả trường hợp timeout trước chunk đầu tiên và sau khi đã phát một phần nội dung.

## 13. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách điều chỉnh |
|---|---|---|
| Gọi `subscribe()` bên trong controller/service | Subscription tách khỏi vòng đời HTTP | Trả `Flux` cho WebFlux quản lý |
| Chỉ xử lý `onComplete` và `onError` | Bỏ sót cancellation | Dùng `doOnCancel` hoặc `doFinally` |
| Chỉ cleanup trong `doOnCancel` | Rò tài nguyên khi complete/error | Dùng lifecycle cleanup cho cả ba đường kết thúc |
| Giả định cancel Reactor chắc chắn dừng model phía provider | Có thể còn generation và chi phí ở provider | Xác minh adapter, HTTP client và provider |
| Gọi cleanup blocking trong `doFinally` | Chặn event loop | Dùng cleanup nhanh hoặc cơ chế bất đồng bộ |
| Lưu partial output như kết quả hoàn chỉnh | Dữ liệu dở dang đi vào nghiệp vụ | Theo dõi trạng thái complete/error/cancel |
| Dùng buffer không giới hạn | Tăng RAM khi client đọc chậm | Giới hạn buffer và xử lý backpressure |
| Dùng một publisher cho nhiều người nhận mà không chủ đích | Có thể lặp hoặc chia sẻ dữ liệu không đúng | Xác định rõ cold/hot, multicast và subscription lifecycle |
| Không test disconnect qua proxy | Tài nguyên có thể tồn tại lâu hơn dự kiến | Kiểm thử trên đường mạng gần production |

## 14. Quy trình triển khai stream có cancellation

Khi triển khai một tính năng Spring AI streaming, có thể thực hiện theo thứ tự:

1. Xác định ai sở hữu subscription: thường là Spring WebFlux khi controller trả `Flux`.
2. Tạo prompt và stream riêng cho request/subscription hiện tại.
3. Tránh lưu dữ liệu request hoặc conversation state trong field singleton.
4. Để cancellation lan qua pipeline tới provider adapter.
5. Dùng `doFinally` cho metric complete/error/cancel và `doOnCancel` cho xử lý cancel chuyên biệt.
6. Dùng `usingWhen` hoặc lifecycle operator tương ứng cho resource cần cleanup bất đồng bộ.
7. Đặt timeout tổng và idle timeout phù hợp với provider, server và proxy.
8. Giới hạn buffer, tránh blocking và kiểm soát concurrency.
9. Đánh dấu partial output rõ ràng; chỉ commit khi stream hoàn tất và output đã được xác thực.
10. Kiểm thử complete, error, cancel, timeout, disconnect, cleanup và concurrency.
11. Theo dõi request còn hoạt động, cancellation, thời gian cleanup và usage sau khi client rời đi.

## Kết luận

Trong Spring AI streaming, cancellation là một phần bình thường của vòng đời request. Khi client disconnect hoặc một operator hủy subscription, Reactor có thể lan truyền tín hiệu cancel ngược qua pipeline. `doOnCancel` giúp xử lý trường hợp hủy; `doFinally` quan sát complete, error và cancel; `usingWhen` quản lý tài nguyên cần acquire/release bất đồng bộ.

Hãy để WebFlux quản lý subscription bằng cách trả `Flux` từ controller, tránh tự `subscribe()` cho HTTP stream, không giữ trạng thái request trong bean singleton và không coi partial output là kết quả hoàn chỉnh. Cancellation ở tầng Reactor không bảo đảm provider đã dừng generation; cần xác minh hành vi adapter/transport thực tế. Kiểm thử cả ba đường kết thúc, timeout và disconnect qua proxy để bảo đảm tài nguyên được giải phóng và trạng thái tác vụ được ghi nhận chính xác.
