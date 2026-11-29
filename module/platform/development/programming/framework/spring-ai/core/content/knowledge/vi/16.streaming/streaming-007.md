# Lan truyền lỗi xảy ra trước và sau khi bắt đầu gửi phản hồi

Trong một endpoint streaming, lỗi có thể xuất hiện khi xây dựng prompt, khi gọi provider, sau khi model đã phát một vài chunk hoặc khi client ngắt kết nối. Cách xử lý phụ thuộc vào thời điểm lỗi xảy ra trong vòng đời HTTP response.

Điểm phân chia quan trọng là thời điểm response được **commit**. Trước khi commit, server còn có thể chọn HTTP status và trả một error response thông thường. Sau khi response đã commit, status và header đã được gửi; server không thể đổi chúng thành `4xx` hoặc `5xx`. Nếu dùng Server-Sent Events (SSE), ứng dụng có thể phát một event lỗi theo giao thức rồi kết thúc luồng. Nếu kết nối đã hỏng hoặc client đã ngắt, server có thể không gửi được event đó.

Spring AI trả kết quả streaming qua Reactor `Flux`. Lỗi từ provider thường được truyền thành tín hiệu `onError` trong luồng. Vì lời gọi có thể chỉ thực thi khi có subscription, `try/catch` quanh câu lệnh tạo `Flux` thường không bắt được lỗi bất đồng bộ. Cần xử lý bằng các toán tử Reactor và phối hợp với vòng đời response của Spring WebFlux.

Sau bài học, bạn có thể:

- Phân biệt lỗi trước khi response commit, lỗi sau khi commit và lỗi do client disconnect.
- Hiểu cách lỗi được truyền qua `Flux` của Spring AI.
- Ánh xạ lỗi trước commit thành HTTP status phù hợp.
- Gửi terminal error event qua SSE khi response đã commit.
- Phân biệt lỗi upstream với cancellation.
- Thiết kế retry, timeout, logging và trạng thái kết quả an toàn.
- Kiểm thử cả lỗi trước chunk đầu tiên và lỗi sau khi đã phát dữ liệu.

## 1. Vòng đời của một response streaming

Một request streaming thường trải qua các giai đoạn:

1. Server nhận request và xác thực đầu vào.
2. Ứng dụng tạo prompt và cấu hình lời gọi Spring AI.
3. Khi có subscription, Spring AI gọi provider.
4. Server bắt đầu gửi HTTP response và các chunk/event.
5. Luồng hoàn tất, phát lỗi hoặc bị hủy.

Các giai đoạn này không nhất thiết diễn ra đồng bộ. Với Reactor, lời gọi provider thường được thực hiện theo subscription. Vì vậy, đoạn code trả về `Flux` có thể chạy xong trước khi request đến provider thực sự bắt đầu.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant W as WebFlux
    participant A as Application
    participant S as Spring AI
    participant P as Provider
    C->>W: HTTP request
    W->>A: Invoke controller
    A->>A: Validate and build prompt
    A->>S: Create Flux
    W->>S: Subscribe
    S->>P: Send model request
    alt Error before response commit
        P-->>S: Error
        S-->>W: onError
        W-->>C: HTTP error status/body
    else Response is committed
        P-->>S: Chunk 1
        S-->>W: onNext
        W-->>C: HTTP headers + chunk
        P-->>S: Later error
        S-->>W: onError
        W-->>C: SSE stream-error event, then close
    end
~~~

Sơ đồ mô tả hai nhánh điển hình. Trong thực tế, server có thể commit header trước khi chunk đầu tiên được ghi, chẳng hạn khi transport bắt đầu flush response. Do đó, “chưa thấy chunk đầu tiên” không đồng nghĩa “response chưa commit”.

## 2. Phân biệt lỗi trước commit và sau commit

`ServerHttpResponse.isCommitted()` cho biết response đã được commit hay chưa. Đây là ranh giới phù hợp để quyết định cách ánh xạ lỗi.

| Thời điểm | HTTP status/header | Cách phản hồi phù hợp |
|---|---|---|
| Lỗi trước khi tạo response | Chưa commit | Trả status và error body thông thường. |
| Lỗi trong lúc gọi provider nhưng response chưa commit | Chưa commit | Chuyển lỗi thành exception/status phù hợp để WebFlux xử lý. |
| Lỗi sau khi response đã commit | Đã gửi | Không thể đổi status; dùng event lỗi trong giao thức streaming hoặc đóng kết nối. |
| Client disconnect/cancel | Kết nối phía client đã đóng | Dừng xử lý và giải phóng tài nguyên; thường không thể gửi error event. |

Ví dụ: nếu xác thực API key của ứng dụng thất bại trước khi trả response, server có thể trả `401`. Nếu provider trả lỗi quota trước khi response commit, server có thể ánh xạ thành `429` hoặc lỗi gateway theo chính sách API. Nhưng nếu response SSE đã commit với status `200` và đã gửi vài event, server không thể đổi status thành `502`; nó cần phát một event báo lỗi nếu kết nối còn hoạt động.

Không dùng việc đã phát chunk đầu tiên làm điều kiện duy nhất. Có thể response đã commit do header/flush dù chưa có nội dung model; ngược lại, framework có thể buffer dữ liệu trước khi ghi ra mạng. Hãy dựa vào trạng thái commit của response.

## 3. Lỗi được truyền qua Reactor Flux

Spring AI `stream().content()` trả về `Flux<String>`; `stream().chatResponse()` trả về `Flux<ChatResponse>`. Khi upstream gặp lỗi, Reactor phát tín hiệu `onError` và kết thúc luồng, trừ khi ứng dụng thay thế lỗi bằng một luồng khác.

Các toán tử thường dùng:

| Toán tử | Vai trò | Lưu ý |
|---|---|---|
| `doOnError(...)` | Quan sát/ghi log lỗi. | Không xử lý hoặc thay thế lỗi. |
| `onErrorMap(...)` | Chuyển lỗi sang exception miền ứng dụng. | Lỗi vẫn tiếp tục truyền xuống. |
| `onErrorResume(...)` | Chuyển sang publisher dự phòng khi lỗi. | Có thể thay lỗi bằng dữ liệu hoặc một lỗi khác. |
| `timeout(...)` | Phát lỗi nếu luồng vượt thời gian cho phép. | Cần phân biệt timeout với provider trả lỗi. |
| `doFinally(...)` | Quan sát complete, error hoặc cancel. | Phù hợp để ghi nhận vòng đời subscription và giải phóng tài nguyên. |

Ví dụ chuyển lỗi provider thành exception của ứng dụng:

~~~java
public Flux<String> streamAnswer(String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .doOnError(error ->
            log.warn("AI stream failed", error)
        )
        .onErrorMap(error ->
            new ChatUpstreamException("AI provider request failed", error)
        );
}
~~~

`doOnError` chỉ quan sát lỗi; `onErrorMap` giữ nguyên tín hiệu lỗi nhưng thay kiểu exception. Controller hoặc exception handler ở tầng HTTP sẽ quyết định cách chuyển exception đó thành phản hồi phù hợp.

### 3.1. Vì sao try/catch thường không đủ?

Đoạn code sau không bắt được lỗi phát sinh sau khi subscription bắt đầu:

~~~java
try {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content();
} catch (Exception ex) {
    // Chỉ bắt lỗi xảy ra đồng bộ trong lúc tạo pipeline.
    throw ex;
}
~~~

Lệnh `stream().content()` thường chỉ tạo pipeline. Lỗi mạng hoặc lỗi provider xuất hiện sau đó được truyền bằng `onError`, không ném trực tiếp tại dòng tạo `Flux`. Dùng `onErrorMap`, `onErrorResume` hoặc exception handler để xử lý tín hiệu bất đồng bộ.

`try/catch` vẫn có ích cho lỗi đồng bộ khi validate tham số, dựng prompt hoặc tạo cấu hình. Cần phân biệt hai nhóm thay vì bỏ hoàn toàn `try/catch`.

## 4. Xử lý lỗi trước khi response được commit

Nếu lỗi xuất hiện khi response chưa commit, hãy để lỗi được ánh xạ thành HTTP status và error body thông thường. Có thể chuyển exception provider thành `ResponseStatusException` hoặc exception miền riêng rồi xử lý ở `@RestControllerAdvice`/WebFlux exception handler.

Ví dụ:

~~~java
@RestController
@RequestMapping("/api/chat")
public class ChatController {

    private final ChatClient chatClient;

    public ChatController(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    @GetMapping(
        value = "/stream",
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    public Flux<String> stream(@RequestParam String message) {
        return chatClient.prompt()
            .user(message)
            .stream()
            .content()
            .onErrorMap(ProviderRateLimitException.class, error ->
                new ResponseStatusException(
                    HttpStatus.TOO_MANY_REQUESTS,
                    "AI service is temporarily rate limited",
                    error
                )
            );
    }
}
~~~

Ví dụ giả định ứng dụng có thể nhận diện `ProviderRateLimitException`; tên exception thực tế phụ thuộc provider integration. Nếu lỗi xảy ra trước commit, WebFlux có thể chuyển `ResponseStatusException` thành HTTP `429`. Nếu response đã commit, exception handler không thể đổi status đã gửi; lỗi sẽ kết thúc response hiện tại trừ khi controller đã chuyển nó thành event streaming.

Với API không streaming, cách ánh xạ exception sang status thường đơn giản hơn vì response chỉ được gửi sau khi có kết quả hoàn chỉnh. Với streaming, phải tính đến khả năng lỗi xảy ra sau khi một phần response đã được gửi.

### 4.1. Ánh xạ lỗi bằng exception handler

Có thể chuẩn hóa lỗi trước commit thành error body:

~~~java
public record ApiError(
    String code,
    String message,
    String requestId
) {}

@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(ResponseStatusException.class)
    public ResponseEntity<ApiError> handleStatus(
            ResponseStatusException ex) {

        HttpStatusCode status = ex.getStatusCode();
        ApiError body = new ApiError(
            "AI_REQUEST_FAILED",
            "Không thể xử lý yêu cầu AI lúc này.",
            currentRequestId()
        );
        return ResponseEntity.status(status).body(body);
    }
}
~~~

Đây là ví dụ về response lỗi HTTP trước commit. Cần điều chỉnh kiểu status và cách lấy request ID theo phiên bản Spring Boot/WebFlux của dự án. Không trả nguyên thông điệp exception provider cho client vì có thể lộ endpoint, thông tin tài khoản hoặc chi tiết nội bộ.

## 5. Xử lý lỗi sau khi response đã commit

Sau commit, HTTP status và header không thể thay đổi. Nếu endpoint dùng SSE, có thể định nghĩa event riêng để báo lỗi:

- `chunk`: một phần nội dung model.
- `complete`: model stream kết thúc bình thường và ứng dụng xác nhận hoàn tất.
- `stream-error`: luồng thất bại sau khi response đã commit.

Payload nên có schema ổn định, ví dụ:

~~~json
{
  "code": "AI_UPSTREAM_FAILURE",
  "message": "Không thể hoàn tất câu trả lời.",
  "requestId": "req-123"
}
~~~

Không gửi stack trace, raw provider message, API key hoặc prompt nhạy cảm. Client cần biết nội dung đã nhận chỉ là partial nếu event `stream-error` xuất hiện.

### 5.1. Ví dụ endpoint SSE kiểm tra trạng thái commit

~~~java
public record ChatStreamEvent(
    String type,
    String content,
    String code,
    String requestId
) {}

@RestController
@RequestMapping("/api/chat")
public class ChatStreamController {

    private final ChatClient chatClient;

    public ChatStreamController(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    @GetMapping(
        value = "/events",
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    public Flux<ServerSentEvent<ChatStreamEvent>> stream(
            @RequestParam String message,
            ServerHttpResponse response) {

        Flux<ServerSentEvent<ChatStreamEvent>> chunks =
            chatClient.prompt()
                .user(message)
                .stream()
                .content()
                .map(chunk -> event(
                    "chunk",
                    new ChatStreamEvent("chunk", chunk, null, requestId())
                ));

        return chunks
            .concatWith(Mono.just(event(
                "complete",
                new ChatStreamEvent("complete", null, null, requestId())
            )))
            .onErrorResume(error -> {
                if (!response.isCommitted()) {
                    return Flux.error(mapToHttpException(error));
                }

                log.warn("Committed chat stream failed", error);
                return Flux.just(event(
                    "stream-error",
                    new ChatStreamEvent(
                        "error",
                        null,
                        safeErrorCode(error),
                        requestId()
                    )
                ));
            });
    }

    private ServerSentEvent<ChatStreamEvent> event(
            String name, ChatStreamEvent data) {
        return ServerSentEvent.<ChatStreamEvent>builder(data)
            .event(name)
            .build();
    }
}
~~~

`mapToHttpException`, `safeErrorCode` và `requestId` là các hàm/service do ứng dụng định nghĩa. Ví dụ thể hiện nguyên tắc: lỗi khi response chưa commit được chuyển thành HTTP exception; lỗi sau commit được chuyển thành event `stream-error`. Endpoint cần chạy trên Spring WebFlux và dùng kiểu response SSE phù hợp với phiên bản Spring Framework.

Kiểm tra `response.isCommitted()` tại thời điểm xử lý lỗi giúp chọn nhánh phù hợp. Tuy nhiên, nếu kết nối mạng đã hỏng hoặc client đã disconnect, việc phát thêm event có thể tiếp tục thất bại; không thể bảo đảm client nhận được thông báo lỗi.

### 5.2. Vì sao không trả lỗi dưới dạng chunk văn bản?

Nếu `Flux<String>` dùng `onErrorResume(error -> Flux.just("Có lỗi"))`, client không thể phân biệt chắc chắn câu trả lời của model với thông báo lỗi do server tạo. Nội dung đó có thể bị nối vào câu trả lời dở dang và được lưu như kết quả bình thường.

SSE named event hoặc một protocol có kiểu dữ liệu rõ ràng giúp client phân biệt:

- Nội dung model.
- Hoàn tất bình thường.
- Lỗi sau commit.
- Trạng thái khác như cảnh báo hoặc cần xác nhận.

Với endpoint chỉ trả plain text stream, nếu lỗi xảy ra sau commit thì thường phải đóng kết nối. Nếu cần truyền trạng thái lỗi rõ ràng, hãy thiết kế protocol có event type ngay từ đầu.

## 6. Client xử lý terminal event

Client SSE nên xử lý event `chunk`, `complete` và `stream-error` riêng. Không đặt tên event nghiệp vụ là `error`, vì `EventSource` đã có sự kiện `error` riêng cho trạng thái kết nối.

Ví dụ:

~~~javascript
const source = new EventSource("/api/chat/events?message=" +
  encodeURIComponent("Giải thích Spring AI"));

source.addEventListener("chunk", (event) => {
  appendTextSafely(event.data);
});

source.addEventListener("complete", () => {
  markAnswerComplete();
  source.close();
});

source.addEventListener("stream-error", (event) => {
  markAnswerIncomplete();
  showStreamError(event.data);
  source.close();
});

source.onerror = () => {
  // Lỗi kết nối/transport; có thể không nhận được terminal event.
  markConnectionInterrupted();
  source.close();
};
~~~

`appendTextSafely` cần hiển thị text đã escape, không đưa trực tiếp dữ liệu model vào `innerHTML`. Nếu kết nối bị ngắt mà không nhận `complete`, client nên coi nội dung là chưa xác nhận hoàn tất.

Trong ứng dụng cần POST body hoặc header xác thực tùy chỉnh, `EventSource` mặc định có giới hạn về method và header. Có thể dùng `fetch()` đọc response stream hoặc thư viện SSE hỗ trợ cấu hình request.

## 7. Phân loại lỗi trước khi quyết định cách phản hồi

Không phải mọi lỗi đều nên trở thành cùng một status hoặc event:

| Nhóm lỗi | Ví dụ | Cách xử lý thường dùng |
|---|---|---|
| Validation đầu vào | Thiếu câu hỏi, tham số sai định dạng. | HTTP `400` trước commit. |
| Authentication/authorization | Người dùng chưa đăng nhập hoặc không có quyền. | HTTP `401`/`403` trước commit. |
| Rate limit/quota | Provider hoặc ứng dụng giới hạn request. | HTTP `429` nếu chưa commit; event lỗi nếu đã commit. |
| Provider unavailable | Provider lỗi hoặc không khả dụng. | HTTP `502`/`503` trước commit; event lỗi nếu đã commit. |
| Timeout | Provider không phản hồi đúng hạn. | HTTP `504` trước commit; event lỗi nếu đã commit. |
| Lỗi nội bộ | Bug trong mapping hoặc xử lý stream. | HTTP `500` trước commit; event lỗi chung sau commit. |
| Cancellation | Client đóng kết nối hoặc hủy request. | Dừng pipeline và giải phóng tài nguyên; không cố gửi event. |

Status cụ thể cần theo contract API của ứng dụng. Không để lộ raw exception message; dùng error code ổn định và request ID để client hoặc đội vận hành tra cứu.

## 8. Cancellation khác với onError

Khi client disconnect hoặc người dùng bấm dừng, Reactor có thể nhận tín hiệu `CANCEL`. Đây không phải lỗi upstream thông thường và không nhất thiết kích hoạt `onErrorResume`.

Có thể quan sát vòng đời subscription bằng `doFinally`:

~~~java
return chatClient.prompt()
    .user(message)
    .stream()
    .content()
    .doFinally(signal -> {
        switch (signal) {
            case ON_COMPLETE ->
                log.debug("Chat stream completed");
            case ON_ERROR ->
                log.warn("Chat stream failed");
            case CANCEL ->
                log.info("Chat stream cancelled by subscriber");
            default ->
                log.debug("Chat stream terminated: {}", signal);
        }
    });
~~~

Khi nhận cancellation:

- Không cố gửi terminal event trên kết nối đã đóng.
- Dừng tác vụ downstream và giải phóng tài nguyên của request.
- Ghi nhận trạng thái `CANCELLED` riêng với `FAILED`.
- Kiểm tra integration có truyền cancellation tới provider hay chỉ dừng việc tiêu thụ response.

Khả năng hủy request ở phía provider phụ thuộc HTTP client và integration. Việc subscription đã cancel không chứng minh provider đã ngừng tính phí hoặc ngừng sinh ngay lập tức.

## 9. Retry và phục hồi khi stream lỗi

Retry cần xem xét dữ liệu đã gửi cho client:

| Tình huống | Chính sách retry |
|---|---|
| Lỗi trước commit, chưa phát nội dung | Có thể retry có giới hạn với backoff nếu lỗi tạm thời và request an toàn để lặp. |
| Response đã commit nhưng chưa phát chunk | Không thể đổi status; nếu protocol cho phép, có thể phát event retryable hoặc lỗi. |
| Đã phát một phần câu trả lời | Không retry rồi nối output mới vào output cũ một cách mù quáng. |
| Client cancellation | Không tự retry; người dùng đã dừng hoặc mất kết nối. |
| Validation/policy error | Không retry lặp lại cùng request nếu nguyên nhân không thể khắc phục bằng retry. |

Nếu cần retry sau khi đã phát một phần, protocol cần có `attemptId` hoặc sequence để client thay thế attempt cũ, hoặc ứng dụng cần tiếp tục sinh từ checkpoint có kiểm soát. Với nhiều tác vụ, cách an toàn hơn là đánh dấu nội dung partial và yêu cầu client khởi tạo request mới.

Không đặt `.retryWhen(...)` một cách tổng quát trên mọi stream mà không xác định đã phát dữ liệu hay chưa. Retry có thể gọi model lần nữa, phát nội dung trùng, tăng chi phí và tạo hai kết quả khác nhau.

## 10. Timeout và lỗi phát sinh theo thời gian

Có thể đặt timeout cho luồng:

~~~java
return chatClient.prompt()
    .user(message)
    .stream()
    .content()
    .timeout(Duration.ofSeconds(60))
    .onErrorMap(TimeoutException.class, error ->
        new ChatStreamTimeoutException(
            "AI stream exceeded the allowed duration", error
        )
    );
~~~

Timeout là lỗi do ứng dụng chủ động phát khi vượt ngưỡng đã chọn. Cần phân biệt:

- Timeout thiết lập kết nối đến provider.
- Timeout chờ response đầu tiên.
- Timeout giữa hai chunk (idle timeout).
- Timeout tổng của toàn bộ stream.
- Timeout ở proxy/load balancer hoặc client.

Một timeout tổng 60 giây có thể không phù hợp với tác vụ dài, trong khi idle timeout có thể phát hiện provider bị treo dù tổng thời gian chưa hết. Chọn ngưỡng theo SLA và trải nghiệm người dùng; tránh đặt timeout ngắn hơn thời gian hợp lệ của tác vụ.

Nếu timeout xảy ra trước commit, có thể ánh xạ thành HTTP `504`. Nếu sau commit, phát event `stream-error` nếu kết nối còn hoạt động hoặc đóng luồng.

## 11. Không nuốt lỗi và không biến lỗi thành thành công

Một số mẫu xử lý dễ gây lỗi ngữ nghĩa:

~~~java
// Không nên: biến lỗi thành một chuỗi giống nội dung assistant.
return stream.onErrorResume(error ->
    Flux.just("Đã xảy ra lỗi, nhưng đây là câu trả lời.")
);
~~~

~~~java
// Không nên: bỏ qua lỗi rồi báo hoàn tất bình thường.
return stream.onErrorComplete();
~~~

Các cách này khiến tầng gọi khó biết câu trả lời có hoàn chỉnh hay không. Thay vào đó:

- Dùng `doOnError` để quan sát.
- Dùng `onErrorMap` để chuẩn hóa exception.
- Chỉ dùng `onErrorResume` khi có protocol fallback rõ ràng.
- Với SSE, phát event `stream-error` riêng và không phát event `complete`.
- Lưu trạng thái `FAILED` hoặc `PARTIAL`, không đánh dấu `COMPLETED`.

Không dùng `onErrorContinue` để xử lý lỗi toàn stream nếu không hiểu rõ toán tử downstream và semantics của pipeline; nó có thể khiến lỗi dữ liệu bị bỏ qua mà luồng tiếp tục theo cách khó dự đoán.

## 12. Lưu trạng thái stream và kết quả một cách nhất quán

Nếu ứng dụng lưu hội thoại, nên quản lý trạng thái cho mỗi lượt sinh:

| Trạng thái | Ý nghĩa |
|---|---|
| `PENDING` | Đã nhận request, chưa bắt đầu sinh. |
| `STREAMING` | Đang nhận chunk. |
| `COMPLETED` | Luồng kết thúc bình thường và nội dung đã vượt qua kiểm tra cần thiết. |
| `FAILED` | Lỗi xảy ra trước khi có kết quả dùng được. |
| `PARTIAL` | Đã nhận một phần nội dung nhưng kết thúc do lỗi. |
| `CANCELLED` | Subscription bị hủy hoặc client dừng. |

Chỉ ghi nhận `COMPLETED` khi luồng hoàn tất và các kiểm tra nghiệp vụ cần thiết đã đạt. Nếu lỗi xảy ra sau một số chunk, lưu nội dung partial kèm trạng thái để lượt hội thoại sau không coi nó là câu trả lời hoàn chỉnh.

Khi client retry request, dùng request ID/idempotency key để tránh ghi cùng một assistant message hai lần. Việc lưu từng chunk cũng cần sequence hoặc cơ chế nối có thứ tự.

## 13. Kiểm thử lỗi trước và sau commit

Nên kiểm thử riêng các thời điểm:

| Trường hợp | Kết quả cần xác nhận |
|---|---|
| Validation lỗi trước khi gọi model | HTTP `400`, không tạo subscription provider. |
| Provider lỗi trước response commit | HTTP status/error body theo mapping. |
| Provider lỗi sau khi đã phát chunk | Status giữ nguyên; SSE phát `stream-error` nếu kết nối còn. |
| Client disconnect | Cancellation được ghi nhận; không cố gửi event. |
| Stream hoàn tất | Có event `complete` và trạng thái `COMPLETED`. |
| Timeout | Được phân loại đúng theo thời điểm commit. |
| Retry sau partial output | Không nối lặp nội dung và không đánh dấu attempt cũ hoàn tất. |

Ví dụ unit test với `StepVerifier`:

~~~java
StepVerifier.create(service.streamAnswer("Câu hỏi"))
    .expectNext("Phần đầu ")
    .expectError(ChatUpstreamException.class)
    .verify();
~~~

Test này xác minh luồng phát một chunk rồi lỗi. Để kiểm tra HTTP commit và SSE, dùng `WebTestClient` với service giả có thể phát chunk rồi phát lỗi. Xác nhận response đã commit với status ban đầu, event `chunk` xuất hiện trước `stream-error`, và không có event `complete`.

Đối với lỗi trước commit, kiểm tra endpoint trả status mong đợi và error body theo contract. Đối với cancellation, dùng subscriber hủy sau một chunk và xác minh pipeline nhận tín hiệu cancel, tài nguyên được giải phóng.

Không phụ thuộc model thật để kiểm thử chính xác thời điểm phát lỗi. Dùng fake `Flux` cho unit test; integration test với provider thật chỉ kiểm tra cấu hình, transport và hành vi thực tế có thể quan sát.

## 14. Quan sát và vận hành

Để chẩn đoán, ghi nhận các thuộc tính:

- Request ID, conversation ID đã được bảo vệ và model/provider.
- Thời điểm response commit nếu có thể quan sát.
- Thời điểm chunk đầu tiên và số chunk đã gửi.
- Finish state: complete, error hoặc cancel.
- Loại exception nội bộ và error code công khai.
- HTTP status ban đầu.
- Số lần retry và attempt ID.
- Thời gian đến chunk đầu, tổng thời gian và idle duration.

Không ghi API key, access token, raw prompt hoặc nội dung nhạy cảm mặc định. Log lỗi provider ở server với request ID để đội vận hành tra cứu; client chỉ nhận mã lỗi và thông báo an toàn.

Các chỉ số nên theo dõi:

| Metric | Ý nghĩa |
|---|---|
| Stream completion rate | Tỷ lệ stream hoàn tất bình thường. |
| Pre-commit error rate | Tỷ lệ lỗi có thể ánh xạ thành HTTP error status. |
| Post-commit error rate | Tỷ lệ stream phát lỗi sau khi response đã commit. |
| Cancellation rate | Tỷ lệ stream bị hủy. |
| Time to first chunk | Thời gian đến phần nội dung đầu tiên. |
| Partial response rate | Tỷ lệ kết quả kết thúc với nội dung partial. |
| Retry rate | Tỷ lệ request cần retry. |

Nếu post-commit error rate cao, cần xem provider, mạng, timeout và giới hạn stream. Nếu cancellation rate cao, có thể trải nghiệm chờ quá lâu hoặc người dùng thường xuyên rời trang; hãy phân tích cùng time to first chunk và thời gian giữa các chunk.

## 15. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Exception handler không đổi được status thành `5xx` | Response đã commit. | Dùng terminal SSE event hoặc đóng kết nối. |
| `try/catch` không bắt được lỗi provider | Lỗi phát sinh sau subscription. | Dùng toán tử Reactor và exception handler. |
| Client thấy lỗi như một phần câu trả lời | Server phát fallback dưới dạng chunk text thường. | Dùng event type riêng như `stream-error`. |
| Client không nhận event lỗi | Kết nối đã disconnect hoặc transport lỗi. | Ghi nhận cancellation/transport failure; client coi stream thiếu `complete` là partial. |
| Retry làm nội dung lặp | Retry toàn bộ stream sau khi đã phát chunk. | Chỉ retry trước khi gửi dữ liệu hoặc dùng attempt/checkpoint rõ ràng. |
| Hủy stream nhưng provider vẫn chạy | Integration không truyền cancellation tới upstream hoặc provider xử lý bất đồng bộ. | Kiểm tra cancellation support và giới hạn request. |
| Stream lỗi nhưng DB đánh dấu hoàn tất | Trạng thái lưu không phân biệt complete với error. | Dùng trạng thái `PARTIAL`, `FAILED`, `CANCELLED` và chỉ complete sau validation. |

## 16. Bài tập thực hành

Xây dựng endpoint SSE sử dụng Spring AI:

1. Tạo service trả `Flux<String>` từ `ChatClient.stream().content()`.
2. Tạo endpoint SSE trả event `chunk` cho mỗi phần văn bản.
3. Ánh xạ lỗi validation và lỗi provider xảy ra trước commit thành HTTP status phù hợp.
4. Khi lỗi xảy ra sau commit, phát event `stream-error` với error code an toàn.
5. Chỉ phát event `complete` khi stream hoàn tất bình thường.
6. Thêm `doFinally` để ghi nhận complete, error và cancel.
7. Thử timeout trước chunk đầu và sau một vài chunk.
8. Thử client disconnect và xác minh trạng thái cancellation.
9. Dùng `StepVerifier` và `WebTestClient` kiểm thử cả hai phía của ranh giới commit.
10. Lưu trạng thái `COMPLETED`, `PARTIAL`, `FAILED` hoặc `CANCELLED` theo đúng tín hiệu.

Kết quả cần có là client phân biệt được câu trả lời hoàn chỉnh với câu trả lời dở dang, đồng thời server trả đúng HTTP status khi còn có thể và dùng event protocol sau khi response đã commit.

## 17. Những điểm cần nhớ

- Lỗi streaming được truyền qua `onError` của Reactor; lời gọi provider có thể chỉ bắt đầu khi có subscription.
- Ranh giới quyết định khả năng đổi HTTP status là response **committed**, không phải đơn thuần đã thấy chunk đầu tiên hay chưa.
- Trước commit, ánh xạ exception thành HTTP status/error body theo contract API.
- Sau commit, không thể đổi status/header; SSE có thể phát event `stream-error` nếu kết nối còn hoạt động.
- Client disconnect tạo cancellation, không nhất thiết là `onError`, và thường không thể gửi thêm event.
- Không biến lỗi thành chunk văn bản thông thường hoặc nuốt lỗi rồi báo complete.
- Retry sau partial output có thể tạo nội dung trùng; cần attempt ID hoặc checkpoint rõ ràng.
- Chỉ đánh dấu `COMPLETED` khi stream kết thúc bình thường và nội dung vượt qua kiểm tra cần thiết.
- Kiểm thử lỗi trước commit, sau commit, timeout và cancellation bằng fake stream cùng WebTestClient.
