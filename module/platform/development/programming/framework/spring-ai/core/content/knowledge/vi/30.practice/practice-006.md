# Trả kết quả theo Server-Sent Events và xử lý hủy yêu cầu

Khi tích hợp Spring AI, một câu trả lời dài có thể mất vài giây hoặc lâu hơn để hoàn tất. Nếu ứng dụng chỉ trả nội dung sau khi model sinh xong, người dùng phải chờ toàn bộ request. Server-Sent Events (SSE) cho phép server gửi từng phần dữ liệu qua một HTTP response đang mở để giao diện hiển thị dần nội dung. Người dùng cũng cần có cách dừng một yêu cầu khi không còn cần kết quả.

Bài thực hành này xây dựng luồng từ Spring AI đến trình duyệt: ChatClient stream nội dung thành Flux, controller chuyển từng phần thành SSE event, trình duyệt đọc event và có thể hủy bằng AbortController. Khi client đóng kết nối, server cần nhận cancellation, dừng subscription, giải phóng tài nguyên và cập nhật trạng thái phù hợp. Việc hủy ở ứng dụng không bảo đảm provider luôn dừng tính toán hoặc ngừng tính phí ngay lập tức; điều đó còn phụ thuộc HTTP client, provider và thời điểm request được xử lý.

## 1. SSE hoạt động như thế nào?

SSE là cách truyền dữ liệu một chiều từ server đến client qua HTTP. Response thường có content type text/event-stream. Server ghi các event nối tiếp nhau; mỗi event được phân tách bằng một dòng trống.

Một event có thể gồm:

```text
id: request-123-1
event: token
data: Xin chào

id: request-123-2
event: token
data: bạn!

event: complete
data: done

```

Các field thường dùng:

- data: payload của event. Nếu có nhiều dòng data, client ghép chúng bằng ký tự xuống dòng.
- event: tên event để client phân biệt token, complete hoặc error.
- id: định danh event, có thể dùng cho cơ chế replay/resume nếu server triển khai.
- retry: gợi ý thời gian chờ trước khi EventSource kết nối lại.
- comment: dòng bắt đầu bằng dấu hai chấm, thường dùng làm heartbeat.

SSE không phải WebSocket. Kết nối SSE truyền dữ liệu từ server xuống client; client gửi yêu cầu mới hoặc lệnh hủy qua HTTP request riêng hoặc đóng kết nối hiện tại.

## 2. Luồng xử lý tổng thể

Một luồng streaming có thể được tổ chức như sau:

```mermaid
sequenceDiagram
    participant B as Browser
    participant C as Spring Controller
    participant S as AI Service
    participant M as Spring AI / Provider

    B->>C: POST /api/assistant/stream
    C->>S: stream(question)
    S->>M: ChatClient stream request
    M-->>S: Flux token
    S-->>C: Flux<String>
    C-->>B: SSE event: token
    M-->>S: token tiếp theo
    S-->>C: Flux<String>
    C-->>B: SSE event: token
    B--xC: AbortController.abort()
    C--xS: Subscription cancel
    S--xM: Cancellation truyền lên upstream nếu được hỗ trợ
    C->>C: Cleanup và ghi nhận CANCELLED
```

Các bước chính:

1. Client gửi request chứa nội dung cần xử lý.
2. Controller xác thực request và tạo request ID.
3. AI service gọi ChatClient ở chế độ stream.
4. Mỗi phần nội dung được chuyển thành một SSE event.
5. Browser đọc event và cập nhật giao diện.
6. Nếu người dùng hủy, browser abort HTTP request.
7. Server nhận tín hiệu disconnect/cancel và kết thúc subscription.
8. Ứng dụng ghi nhận trạng thái hoàn tất, lỗi hoặc bị hủy.

## 3. Chọn stack WebFlux hay Spring MVC

Spring AI streaming API thường trả về Reactor Flux. Nếu ứng dụng dùng Spring WebFlux, controller có thể trả Flux trực tiếp và để runtime quản lý subscription cùng response lifecycle.

Nếu ứng dụng hiện dùng Spring MVC, có thể dùng SseEmitter hoặc reactive return type mà Spring MVC hỗ trợ. SseEmitter cho phép điều khiển việc gửi event và nối callback completion/timeout/error với thao tác dispose subscription. Cần quản lý race condition giữa lúc stream kết thúc rất nhanh và lúc đăng ký callback.

Không thêm WebFlux starter một cách máy móc vào ứng dụng MVC mà chưa hiểu Spring Boot chọn web application type nào. Chọn một mô hình web rõ ràng theo kiến trúc hiện tại. Ví dụ chính trong bài dùng WebFlux controller với Flux<ServerSentEvent<String>>.

## 4. Khai báo request và AI streaming service

Request nên có giới hạn kích thước và được xác thực trước khi gọi model:

```java
public record ChatRequest(
        @NotBlank
        @Size(max = 4000)
        String message) {
}
```

Service dùng ChatClient để stream nội dung:

```java
@Service
public class AssistantStreamingService {

    private final ChatClient chatClient;

    public AssistantStreamingService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public Flux<String> stream(String question) {
        return chatClient.prompt()
                .system("""
                        Trả lời trực tiếp bằng tiếng Việt.
                        Nếu thiếu dữ liệu, hãy nêu rõ điều chưa biết.
                        """)
                .user(question)
                .stream()
                .content();
    }
}
```

Phương thức stream().content() trả về Flux<String> trong API ChatClient streaming của Spring AI. Hãy xác minh kiểu trả về và dependency của đúng phiên bản Spring AI trong dự án. Một số tác vụ cần ChatResponse thay vì chỉ content để đọc metadata hoặc finish reason; khi đó chọn phương thức streaming tương ứng.

Service không tự subscribe vào Flux. Controller hoặc tầng gọi phía trên sở hữu subscription. Nếu service tự subscribe rồi trả về một đối tượng khác, cancellation từ HTTP client có thể không truyền đến publisher đã bị tách khỏi response lifecycle.

## 5. Đóng gói Flux thành SSE event

Controller chuyển từng token thành ServerSentEvent:

```java
@RestController
@RequestMapping("/api/assistant")
public class AssistantStreamController {

    private static final Logger log =
            LoggerFactory.getLogger(AssistantStreamController.class);

    private final AssistantStreamingService assistant;

    public AssistantStreamController(AssistantStreamingService assistant) {
        this.assistant = assistant;
    }

    @PostMapping(
            value = "/stream",
            produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public ResponseEntity<Flux<ServerSentEvent<String>>> stream(
            @Valid @RequestBody ChatRequest request) {

        String requestId = UUID.randomUUID().toString();

        Flux<ServerSentEvent<String>> body = Flux.defer(() -> {
            AtomicLong sequence = new AtomicLong();
            AtomicBoolean failed = new AtomicBoolean(false);

            ServerSentEvent<String> start = event(
                    requestId, 0, "start", requestId);

            Flux<ServerSentEvent<String>> generated = assistant
                    .stream(request.message())
                    .map(token -> event(
                            requestId,
                            sequence.incrementAndGet(),
                            "token",
                            token))
                    .concatWith(Mono.defer(() -> Mono.just(event(
                            requestId,
                            sequence.incrementAndGet(),
                            "complete",
                            "done"))));

            return Flux.concat(Mono.just(start), generated)
                    .doOnError(error -> {
                        failed.set(true);
                        log.warn(
                                "AI stream failed requestId={} errorType={}",
                                requestId,
                                error.getClass().getSimpleName());
                    })
                    .onErrorResume(error -> Flux.just(event(
                            requestId,
                            sequence.incrementAndGet(),
                            "error",
                            "AI_UNAVAILABLE")))
                    .doFinally(signal -> {
                        if (signal == SignalType.CANCEL) {
                            log.info("AI stream cancelled requestId={}", requestId);
                        } else if (failed.get()) {
                            log.info("AI stream ended with error requestId={}", requestId);
                        } else if (signal == SignalType.ON_COMPLETE) {
                            log.info("AI stream completed requestId={}", requestId);
                        }
                    });
        });

        return ResponseEntity.ok()
                .contentType(MediaType.TEXT_EVENT_STREAM)
                .cacheControl(CacheControl.noCache())
                .body(body);
    }

    private ServerSentEvent<String> event(
            String requestId,
            long sequence,
            String name,
            String data) {
        return ServerSentEvent.<String>builder(data)
                .id(requestId + "-" + sequence)
                .event(name)
                .build();
    }
}
```

Các import chính gồm Flux, Mono, SignalType, ServerSentEvent, MediaType, ResponseEntity, CacheControl, AtomicLong, AtomicBoolean, UUID, Logger và các annotation validation/Spring MVC hoặc WebFlux tương ứng.

Ví dụ minh họa các event start, token, complete và error. Trong production, có thể dùng DTO JSON thay vì String để gửi metadata như requestId, token index hoặc finish reason. Không gửi exception message, stack trace, API key hay nội dung nhạy cảm trong event error.

Flux.defer tạo publisher theo từng subscription và khởi tạo sequence/failure state riêng. concatWith chỉ phát event complete khi stream token kết thúc bình thường. Nếu upstream lỗi, event complete không được phát; onErrorResume gửi một event error an toàn. Nếu client hủy, chuỗi bị cancel và không cố gửi event complete.

## 6. Vì sao phải để HTTP response sở hữu subscription?

Reactor truyền tín hiệu cancellation từ subscriber xuống upstream. Khi browser đóng kết nối, WebFlux có thể cancel publisher đang ghi response. Nếu publisher đó chính là Flux do ChatClient trả về, cancellation có cơ hội truyền tiếp đến HTTP client gọi provider.

Tránh mẫu xử lý sau:

```java
// Không nên: subscription bị tách khỏi vòng đời HTTP response.
chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .subscribe(System.out::println);

return Flux.just("Request đã bắt đầu");
```

Ở ví dụ sai, server tự subscribe để đọc token nhưng response HTTP trả về một Flux khác. Khi client ngắt kết nối, subscription của model vẫn có thể tiếp tục chạy.

Hãy trả publisher cho framework và tránh gọi subscribe() thủ công trong controller/service của request stream. Chỉ tầng sở hữu lifecycle mới quyết định subscribe, cancel và dispose.

## 7. Hủy request từ trình duyệt bằng AbortController

Native EventSource phù hợp với GET stream và tự reconnect khi kết nối bị ngắt. Tuy nhiên, EventSource không hỗ trợ POST body tùy ý hoặc cấu hình Authorization header tùy ý. Với API cần gửi câu hỏi qua POST, dùng fetch kết hợp AbortController.

Ví dụ client đọc SSE từ response stream:

```javascript
function startAssistantStream(message, onToken, onStatus) {
    const controller = new AbortController();

    const done = (async () => {
        const response = await fetch("/api/assistant/stream", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "Accept": "text/event-stream"
            },
            body: JSON.stringify({ message }),
            signal: controller.signal
        });

        if (!response.ok || !response.body) {
            throw new Error("Không thể mở luồng trả lời");
        }

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";

        try {
            while (true) {
                const result = await reader.read();
                if (result.done) break;

                buffer += decoder.decode(result.value, { stream: true });
                buffer = buffer.replace(/\r\n/g, "\n");

                let boundary;
                while ((boundary = buffer.indexOf("\n\n")) >= 0) {
                    const frame = buffer.slice(0, boundary);
                    buffer = buffer.slice(boundary + 2);

                    let eventName = "message";
                    const dataLines = [];

                    for (const line of frame.split("\n")) {
                        if (line.startsWith("event:")) {
                            eventName = line.slice(6).trim();
                        } else if (line.startsWith("data:")) {
                            dataLines.push(line.slice(5).replace(/^ /, ""));
                        }
                    }

                    const data = dataLines.join("\n");
                    if (eventName === "token") onToken(data);
                    if (eventName === "start") onStatus("started");
                    if (eventName === "complete") onStatus("completed");
                    if (eventName === "error") {
                        onStatus("failed");
                        throw new Error(data);
                    }
                    if (eventName === "complete" || eventName === "error") {
                        return;
                    }
                }
            }
        } finally {
            reader.releaseLock();
        }
    })();

    return {
        cancel: () => controller.abort(),
        done
    };
}
```

Gắn hàm cancel vào nút Dừng:

```javascript
let activeStream;

function sendQuestion(question) {
    activeStream = startAssistantStream(
        question,
        token => appendToAnswer(token),
        status => showStreamStatus(status)
    );

    activeStream.done.catch(error => {
        if (error.name === "AbortError") {
            showStreamStatus("cancelled");
        } else {
            showStreamStatus("failed");
        }
    });
}

function stopAnswer() {
    activeStream?.cancel();
}
```

Đây là parser minh họa cho event đơn giản trong bài. Client production cần xử lý thêm comment/heartbeat, field retry, event frame cuối, UTF-8 chunk bị chia giữa byte, CRLF, reconnect và payload JSON theo đúng SSE specification. Không giả định mỗi lần reader.read() tương ứng một event; một chunk có thể chứa một phần event hoặc nhiều event.

Nếu dùng EventSource với endpoint GET, gọi source.close() để đóng kết nối. EventSource tự reconnect mặc định; nếu không triển khai replay, reconnect có thể tạo request generation mới hoặc nhận nội dung lặp. Với thao tác tốn phí, cần thiết kế rõ cơ chế reconnect/idempotency.

## 8. Cancellation ở server và giới hạn thực tế

Khi client abort:

1. Browser dừng đọc và đóng request/response stream.
2. Network stack phát hiện disconnect.
3. WebFlux cancel subscription đang ghi response.
4. Reactor truyền cancellation xuống publisher upstream.
5. HTTP client/provider adapter có thể hủy request đang chạy nếu hỗ trợ.

Các bước 1–4 là lifecycle phía client/framework/reactive. Bước 5 phụ thuộc implementation. Provider có thể đã nhận request và tiếp tục xử lý dù kết nối client bị đóng. Vì vậy:

- Không hứa rằng cancel sẽ hoàn lại token hoặc chi phí.
- Ghi nhận cancel ở ứng dụng như trạng thái request.
- Nếu provider hỗ trợ cancellation API riêng, tích hợp theo tài liệu provider.
- Đặt deadline và output limit để giới hạn công việc.
- Không cho phép một request đã cancel tiếp tục ghi kết quả vào conversation như thể đã hoàn tất.

Cancellation là tín hiệu điều khiển, không phải cơ chế rollback một request đã được provider tiếp nhận.

## 9. Phân biệt complete, error, cancel và timeout

Các trạng thái kết thúc có ý nghĩa khác nhau:

| Trạng thái | Nguyên nhân | Hành vi ứng dụng |
|---|---|---|
| COMPLETED | Model stream kết thúc bình thường | Phát event complete, lưu kết quả đầy đủ |
| FAILED | Provider, parser hoặc ứng dụng gặp lỗi | Phát event error an toàn, lưu mã lỗi |
| CANCELLED | Client hoặc tầng gọi hủy subscription | Dừng stream, đánh dấu kết quả partial/cancelled theo policy |
| TIMED_OUT | Deadline ứng dụng hoặc network timeout hết hạn | Hủy upstream, báo lỗi timeout |
| DISCONNECTED | Kết nối mất ngoài ý muốn | Cleanup và quyết định trạng thái theo khả năng quan sát |

Không gộp timeout vào cancel nếu cần phân tích vận hành. Timeout do server đặt khác với người dùng chủ động bấm Dừng. Network disconnect cũng không chứng minh người dùng đã bấm nút hủy.

## 10. Dùng doFinally và cleanup đúng cách

Reactor có thể dùng doFinally để quan sát tín hiệu kết thúc:

```java
publisher.doFinally(signal -> {
    switch (signal) {
        case ON_COMPLETE -> metrics.completed();
        case ON_ERROR -> metrics.failed();
        case CANCEL -> metrics.cancelled();
    }
});
```

Trong ví dụ controller ở trên, lỗi được chuyển thành event error bằng onErrorResume, vì vậy doFinally có thể nhận ON_COMPLETE sau khi event error được gửi. Cờ failed được dùng để phân biệt kết thúc do lỗi đã được xử lý với hoàn tất bình thường. Nếu muốn giữ tín hiệu lỗi nguyên bản cho metric, có thể ghi nhận trong doOnError trước khi phục hồi.

doFinally phù hợp cho metric, log và cleanup đồng bộ, nhẹ, không blocking. Không gọi thao tác database blocking trong callback này. Nếu cần cập nhật trạng thái lưu trữ theo reactive API, thiết kế lifecycle chain rõ ràng hoặc phát domain event qua cơ chế phù hợp. Cleanup phải idempotent vì completion, timeout và disconnect có thể cạnh tranh trong các tình huống thực tế.

Với tài nguyên được tạo riêng cho mỗi subscription, cân nhắc using/usingWhen để gắn acquire và cleanup với lifecycle publisher. Không giữ connection, lock hoặc file handle lâu hơn thời gian stream cần.

## 11. Lưu kết quả partial khi người dùng hủy

Có ứng dụng muốn giữ phần nội dung đã sinh trước khi người dùng hủy; ứng dụng khác chỉ lưu kết quả hoàn chỉnh. Đây là quyết định nghiệp vụ cần được định nghĩa rõ.

Nếu lưu partial:

- Ghi trạng thái PARTIAL hoặc CANCELLED, không đánh dấu COMPLETED.
- Lưu số token/chunk đã nhận và thời điểm dừng.
- Đánh dấu rõ nội dung chưa được model hoàn tất.
- Không đưa partial vào conversation memory như câu trả lời hoàn chỉnh.
- Không kích hoạt side effect dựa trên kết quả chưa hoàn tất.
- Áp dụng retention và quyền truy cập giống dữ liệu hội thoại.

Nếu không lưu partial, xóa buffer tạm và chỉ lưu trạng thái hủy/metadata cần thiết. Không ghi toàn bộ nội dung stream vào log để tiện debug.

## 12. Giới hạn bộ nhớ và backpressure

Không tích lũy toàn bộ output vào một String nếu tác vụ có thể sinh nội dung dài. Khi cần lưu, dùng buffer có giới hạn hoặc ghi từng phần theo cơ chế phù hợp. Cần đặt:

- Giới hạn input size.
- Giới hạn output token hoặc độ dài tối đa.
- Giới hạn thời gian stream.
- Giới hạn số stream đồng thời theo user/tenant.
- Giới hạn buffer và queue giữa provider, server và browser.
- Chính sách khi client đọc chậm.

Reactor hỗ trợ backpressure giữa các publisher/subscriber reactive, nhưng khả năng điều tiết thực tế còn phụ thuộc provider HTTP client, adapter và cách framework ghi response. Nếu một tầng buffer không giới hạn, backpressure ở tầng khác không bảo vệ được bộ nhớ.

Không dùng publish().autoConnect(), cache() hoặc share() một cách tùy tiện cho stream riêng của user. Những operator này có thể thay đổi số subscription, replay dữ liệu hoặc làm lifecycle cancellation khó dự đoán.

## 13. Giữ kết nối qua reverse proxy và load balancer

Proxy hoặc load balancer có thể buffer response, khiến token không đến browser ngay lập tức. Một số lớp còn đóng kết nối nếu không có dữ liệu trong thời gian idle timeout.

Kiểm tra:

- Response có content type text/event-stream.
- Proxy buffering được tắt hoặc cấu hình phù hợp cho route SSE.
- Compression không gom nhiều chunk trước khi gửi.
- Read/idle timeout đủ dài cho tác vụ.
- Load balancer và service mesh hỗ trợ response streaming.
- Heartbeat được gửi nếu môi trường cần giữ kết nối nhàn rỗi.
- Cache được tắt cho response stream.

Với Nginx, có thể cần cấu hình proxy_buffering off cho location SSE hoặc gửi header X-Accel-Buffering: no nếu hạ tầng cho phép. Đây là cấu hình phụ thuộc reverse proxy; không phải header phổ quát bắt buộc cho mọi nền tảng.

Heartbeat có thể dùng SSE comment, ví dụ một dòng bắt đầu bằng dấu hai chấm. Heartbeat không phải token model và không nên hiển thị thành nội dung trả lời.

## 14. Bảo mật endpoint streaming

SSE giữ HTTP connection mở lâu, nên cần bảo vệ như API thông thường và thêm kiểm soát tài nguyên:

- Xác thực người dùng trước khi mở stream.
- Kiểm tra quyền truy cập conversation/tenant ở backend.
- Giới hạn input, output, thời gian và số stream đồng thời.
- Áp dụng rate limit theo user/tenant và IP theo policy.
- Không tin conversation ID hoặc tenant ID do client gửi nếu chưa kiểm tra quyền.
- Không gửi API key, prompt nội bộ hoặc exception detail trong event.
- Chống CSRF nếu dùng cookie authentication với POST endpoint.
- Đặt CORS origin cụ thể; không bật wildcard tùy tiện khi dùng credential.
- Giới hạn thời gian giữ kết nối và dọn session khi disconnect.

Không để model tự quyết định người dùng có quyền hủy, tiếp tục hoặc đọc stream của conversation khác. Quyền được xác định ở server.

## 15. Event contract và versioning

Định nghĩa event contract rõ để frontend và backend không phụ thuộc vào chuỗi ngẫu nhiên:

| Event | Data | Ý nghĩa |
|---|---|---|
| start | requestId | Stream đã được chấp nhận |
| token | text chunk | Một phần nội dung |
| complete | finish metadata | Model stream kết thúc bình thường |
| error | error code an toàn | Stream kết thúc do lỗi |
| heartbeat | comment | Giữ kết nối, không phải nội dung |

Nếu event payload phức tạp, dùng JSON DTO và version schema. Giữ tên event và kiểu dữ liệu ổn định; khi thay đổi contract, cập nhật client và server tương thích.

Event id giúp định danh event. Nó không tự động lưu output hoặc khôi phục stream. Nếu cần resume, server phải lưu/replay event theo request ID và Last-Event-ID, xác minh quyền của client và đặt thời hạn dữ liệu. Nếu không hỗ trợ resume, hãy mô tả rõ client phải tạo yêu cầu mới sau disconnect.

## 16. Tránh tạo generation trùng khi reconnect

EventSource tự reconnect khi kết nối mất. Nếu endpoint khởi tạo generation mới mỗi lần GET, browser có thể vô tình tạo nhiều lần gọi model. Với endpoint POST dùng fetch, reconnect thường do client code tự triển khai nhưng vẫn có nguy cơ retry request.

Giải pháp:

- Tạo operation ID hoặc idempotency key do client/backend quản lý.
- Lưu trạng thái operation: ACCEPTED, RUNNING, COMPLETED, FAILED, CANCELLED.
- Nếu request cùng idempotency key đến lại, trả trạng thái hiện tại hoặc replay event đã lưu.
- Không tự động gọi model lần nữa chỉ vì browser reconnect.
- Đặt thời hạn lưu operation và event buffer.
- Kiểm tra user/tenant ownership trước khi đọc hoặc resume.

Không dùng event ID đơn lẻ thay cho idempotency. Event ID đánh dấu vị trí event; operation ID nhận diện một công việc generation.

## 17. Kiểm thử cancellation bằng StepVerifier

Unit test nên xác minh cancellation được truyền đến publisher upstream và cleanup được gọi:

```java
class StreamLifecycleTest {

    @Test
    void cancellationReachesUpstream() {
        AtomicBoolean cancelled = new AtomicBoolean(false);

        Flux<String> source = Flux.<String>create(sink -> {
            sink.onCancel(() -> cancelled.set(true));
            sink.next("first");
            sink.next("second");
        });

        StepVerifier.create(source)
                .expectNext("first")
                .thenCancel()
                .verify();

        assertTrue(cancelled.get());
    }
}
```

Test này kiểm tra Reactor cancellation với publisher giả lập. Nó không chứng minh provider thật đã dừng tính toán. Cần kiểm tra riêng adapter/HTTP client nếu muốn xác minh request network bị cancel.

Các case cần có:

- Client nhận token và hoàn tất bình thường.
- Client cancel sau một vài token.
- Provider trả lỗi giữa stream.
- Timeout kích hoạt cancellation.
- Browser disconnect khi server đang ghi event.
- Cleanup chỉ chạy một lần hoặc an toàn khi gọi lặp.
- Không phát event complete sau cancellation/error.

## 18. Integration test endpoint SSE

Dùng WebTestClient để kiểm tra endpoint ở mức HTTP:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class AssistantStreamControllerTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void returnsServerSentEvents() {
        webTestClient.post()
                .uri("/api/assistant/stream")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.TEXT_EVENT_STREAM)
                .bodyValue(new ChatRequest("Xin chào"))
                .exchange()
                .expectStatus().isOk()
                .expectHeader()
                .contentTypeCompatibleWith(MediaType.TEXT_EVENT_STREAM);
    }
}
```

Test minh họa xác minh status và content type. Để kiểm tra nội dung event, cấu hình fake streaming service trả Flux token xác định và đọc response body theo ServerSentEvent hoặc FluxExchangeResult tương ứng với phiên bản Spring Framework. Không gọi provider thật trong test này.

Để test disconnect/cancel ở mức HTTP, dùng client subscription có thể dispose hoặc cancel body consumer, sau đó xác minh service fake nhận cancellation. Kiểm tra behavior trên web server đang dùng vì timing disconnect có thể khác giữa Netty, Tomcat và proxy.

## 19. Kiểm tra thủ công bằng curl

Có thể xem event stream bằng curl:

```bash
curl -N \
  -H "Content-Type: application/json" \
  -H "Accept: text/event-stream" \
  -d '{"message":"Hãy giới thiệu Spring AI trong 3 ý."}' \
  http://localhost:8080/api/assistant/stream
```

Tùy chọn -N tắt buffering phía curl để hiển thị dữ liệu ngay khi nhận. Để thử hủy, nhấn Ctrl+C và quan sát log cancellation ở server. Kết quả này chỉ xác minh hành vi trong môi trường local; proxy/load balancer production cần được kiểm tra riêng.

Không đặt API key thật trong command line hoặc shell history. Nếu endpoint yêu cầu authentication, dùng cơ chế cấp credential an toàn của môi trường test.

## 20. Quan sát stream trong production

Ghi metric và log theo request ID, không ghi raw prompt/token:

- Số stream bắt đầu, hoàn tất, lỗi, timeout và bị hủy.
- Time to first token.
- Tổng thời gian stream và số token/chunk.
- Số stream đồng thời và thời gian giữ connection.
- Tỷ lệ disconnect/cancel theo client hoặc route ở mức tổng hợp.
- Provider request ID nếu có.
- Số lần retry và lỗi theo provider/model.

Không dùng request ID hoặc user ID làm metric label có cardinality cao. Không ghi token content vào log chỉ để đo tốc độ. Nếu cần lưu nội dung, áp dụng consent/policy, redaction, retention và quyền truy cập.

## 21. Bài thực hành hoàn chỉnh

Xây dựng endpoint SSE cho trợ lý Spring AI:

1. Tạo ChatRequest có validation và giới hạn input.
2. Tạo AssistantStreamingService trả Flux<String> từ ChatClient stream.
3. Tạo POST endpoint trả Flux<ServerSentEvent<String>>.
4. Định nghĩa event start, token, complete và error.
5. Dùng request ID và sequence để quan sát thứ tự event.
6. Tạo browser client dùng fetch, ReadableStream và AbortController.
7. Thêm nút Dừng để abort request.
8. Ghi nhận cancellation bằng doFinally và cleanup tài nguyên.
9. Xác định chính sách lưu partial output và trạng thái operation.
10. Kiểm tra proxy buffering, idle timeout và heartbeat nếu môi trường cần.
11. Viết unit test bằng StepVerifier và integration test bằng WebTestClient với fake stream.
12. Kiểm tra lỗi provider, timeout, client disconnect và reconnect để tránh generation trùng.

Bài thực hành hoàn thành khi người dùng nhận được token theo thời gian thực, có thể dừng stream, server kết thúc subscription và cleanup đúng, event error không lộ thông tin nội bộ, còn trạng thái partial/cancelled được xử lý theo quy tắc nghiệp vụ.

## 22. Checklist tự đánh giá

- [ ] Tôi hiểu SSE là HTTP stream một chiều và phân biệt với WebSocket.
- [ ] Tôi biết cấu trúc event data, event, id, retry và comment.
- [ ] Tôi dùng ChatClient stream API để nhận Flux nội dung.
- [ ] Tôi để HTTP response sở hữu subscription thay vì tự subscribe rời rạc.
- [ ] Tôi đóng gói token thành SSE event và phát complete chỉ khi thành công.
- [ ] Tôi dùng AbortController hoặc EventSource.close() để hủy ở browser.
- [ ] Tôi hiểu cancellation có thể truyền upstream nhưng không bảo đảm provider ngừng tính phí.
- [ ] Tôi phân biệt COMPLETED, FAILED, CANCELLED, TIMED_OUT và DISCONNECTED.
- [ ] Tôi cleanup tài nguyên an toàn và không blocking trong doFinally.
- [ ] Tôi giới hạn input, output, thời gian, concurrency và buffer.
- [ ] Tôi kiểm tra proxy buffering, idle timeout và heartbeat.
- [ ] Tôi bảo vệ authentication, tenant ownership, CORS và CSRF.
- [ ] Tôi thiết kế event contract, idempotency và reconnect rõ ràng.
- [ ] Tôi kiểm thử bằng StepVerifier, WebTestClient và curl.
- [ ] Tôi theo dõi stream lifecycle mà không log nội dung nhạy cảm.

Khi hoàn thành checklist, người học có thể triển khai endpoint SSE cho Spring AI, truyền nội dung theo từng phần đến trình duyệt, xử lý thao tác hủy đúng vòng đời reactive và kiểm thử các trạng thái hoàn tất, lỗi, timeout và disconnect.
