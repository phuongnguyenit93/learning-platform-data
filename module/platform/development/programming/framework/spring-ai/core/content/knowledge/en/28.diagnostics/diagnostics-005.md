# Chẩn đoán streaming bị dồn dữ liệu hoặc ngắt giữa chừng

Khi dùng Spring AI để phát câu trả lời theo luồng, người dùng kỳ vọng nội dung xuất hiện dần khi mô hình sinh ra. Nhưng đôi khi toàn bộ câu trả lời chỉ hiện sau vài giây, stream dừng giữa câu, hoặc kết nối đóng sau một khoảng thời gian cố định. Những hiện tượng này có thể đến từ model provider, Reactor pipeline, Spring MVC/WebFlux, reverse proxy, load balancer hoặc cách trình duyệt đọc HTTP response.

Để chẩn đoán chính xác, cần kiểm tra từng chặng của luồng dữ liệu. Trước hết xác nhận `ChatClient.stream()` thực sự phát nhiều phần tử; tiếp theo xác nhận controller ghi từng phần tử ra response; sau đó kiểm tra proxy có buffering hay timeout; cuối cùng kiểm tra client có đọc và giải mã stream đúng cách không. Một `Flux` trong Java chưa đủ để bảo đảm người dùng nhìn thấy dữ liệu theo thời gian thực.

## 1. Streaming trong Spring AI diễn ra như thế nào?

`ChatClient` hỗ trợ hai kiểu thực thi chính:

- `.call()` chọn chế độ đồng bộ; lời gọi model thực sự được thực hiện khi lấy `.content()`, `.chatResponse()` hoặc một dạng response khác.
- `.stream()` chọn chế độ reactive và cung cấp luồng như `Flux<String>`, `Flux<ChatResponse>` hoặc `Flux<ChatClientResponse>`.

Ví dụ đơn giản:

```java
Flux<String> chunks = chatClient.prompt()
        .user("Giải thích Spring AI trong ba đoạn.")
        .stream()
        .content();
```

`stream().content()` phát các đoạn văn bản khi adapter nhận được từ model. Một phần tử `String` không nhất thiết tương ứng với một token của tokenizer; nó có thể chứa một hoặc nhiều token, một từ, một phần từ hoặc một đoạn nội dung tùy provider và cách adapter chia chunk.

Luồng tổng thể:

```mermaid
flowchart LR
    A[ChatClient.stream] --> B[Provider streaming API]
    B --> C[Flux từ Spring AI]
    C --> D[Controller / HTTP writer]
    D --> E[Reverse proxy / gateway]
    E --> F[Network]
    F --> G[Browser fetch / EventSource]
    G --> H[Parser và UI]
```

Nếu bất kỳ chặng nào gom dữ liệu lại rồi mới gửi, trải nghiệm streaming sẽ biến thành phản hồi kiểu chờ toàn bộ kết quả. Nếu một chặng không nhận dữ liệu trong thời gian timeout, kết nối có thể bị đóng dù model vẫn đang xử lý.

### 1.1. Streaming là lazy và phụ thuộc subscription

Reactor `Flux` là publisher. Việc tạo `Flux` chưa chắc đã khởi chạy request ngay; quá trình thực thi bắt đầu khi có subscriber tiêu thụ stream. Nếu code chỉ tạo Flux nhưng không trả nó cho framework, không subscribe hoặc vô tình chuyển thành một pipeline không được tiêu thụ, provider có thể không được gọi.

Trong controller, trả trực tiếp `Flux` cho Spring để framework quản lý subscription và ghi response. Không tự gọi `.subscribe()` trong controller rồi trả một response rỗng; cách đó tách lifecycle của stream khỏi HTTP request, khiến khó xử lý lỗi, cancellation và backpressure.

## 2. Phân biệt buffering, timeout, lỗi và cancellation

Các hiện tượng có thể giống nhau ở giao diện nhưng nguyên nhân khác nhau:

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra đầu tiên |
|---|---|---|
| Chỉ hiện toàn bộ câu trả lời ở cuối | `collectList()`, `block()`, buffer ở controller, proxy buffering hoặc client chờ hết body | Đo thời điểm chunk đến ở service, controller và client; thử gọi thẳng ứng dụng |
| Có vài chunk rồi đứng im, sau đó kết nối đóng | Idle timeout ở proxy/load balancer, upstream ngừng phát hoặc provider bị treo | So sánh khoảng cách giữa hai chunk cuối với timeout từng tầng |
| Luôn dừng gần một mốc thời gian cố định | HTTP client timeout, gateway timeout, ingress timeout hoặc giới hạn provider | Kiểm tra log và cấu hình timeout ở mọi hop |
| Stream kết thúc bình thường nhưng câu trả lời thiếu | Model chạm output token limit, stop sequence hoặc finish reason báo truncation | Đọc metadata của chunk cuối và giới hạn token |
| Server ghi log vẫn phát nhưng browser không cập nhật | Proxy, compression, buffering trong JavaScript hoặc parser SSE sai | Dùng `curl -N`, thử bỏ proxy và kiểm tra `ReadableStream` |
| Client đóng tab hoặc bấm Stop, server vẫn tiếp tục gọi model | Cancellation không truyền xuống publisher/upstream | Theo dõi `doFinally(CANCEL)` và tài nguyên provider |
| HTTP status là 200 nhưng giữa stream xuất hiện lỗi | Header đã được commit trước khi lỗi xảy ra | Gửi event lỗi có kiểm soát, ghi log correlation ID; không cố đổi status sau đó |

Đừng vội tăng timeout nếu dữ liệu thực ra đang bị buffering. Tăng timeout không làm chunk được chuyển tiếp sớm hơn; nó chỉ khiến kết nối chờ lâu hơn.

## 3. Kiểm tra luồng ở tầng ChatClient

Đầu tiên, bỏ controller và proxy ra khỏi phép thử. Gọi service trực tiếp trong một test hoặc một endpoint nội bộ và quan sát thời điểm từng phần tử `Flux` được phát.

Ví dụ thêm log thời gian và trạng thái kết thúc:

```java
import java.time.Duration;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;

@Service
public class StreamingAnswerService {

    private static final Logger log =
            LoggerFactory.getLogger(StreamingAnswerService.class);

    private final ChatClient chatClient;

    public StreamingAnswerService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public Flux<String> stream(String question, String requestId) {
        long startedAt = System.nanoTime();

        return chatClient.prompt()
                .user(question)
                .stream()
                .content()
                .index()
                .doOnNext(tuple -> {
                    long elapsedMs =
                            Duration.ofNanos(System.nanoTime() - startedAt).toMillis();
                    log.debug("requestId={} chunk={} elapsedMs={} chars={}",
                            requestId, tuple.getT1(), elapsedMs,
                            tuple.getT2() == null ? 0 : tuple.getT2().length());
                })
                .map(tuple -> tuple.getT2())
                .doOnError(error -> log.warn(
                        "requestId={} stream failed: {}",
                        requestId, error.getClass().getSimpleName()))
                .doFinally(signal -> log.debug(
                        "requestId={} stream finished signal={}", requestId, signal));
    }
}
```

Log chỉ ghi số thứ tự, thời gian, kích thước chunk và loại lỗi. Tránh ghi nội dung prompt hoặc response vì chúng có thể chứa dữ liệu cá nhân hoặc bí mật. `doFinally` giúp phân biệt `ON_COMPLETE`, `ON_ERROR` và `CANCEL`.

Các dấu hiệu:

- Nếu log chunk xuất hiện đều nhưng browser không hiển thị, vấn đề nằm sau service.
- Nếu log chỉ xuất hiện ở cuối, xem adapter/provider hoặc operator trong pipeline.
- Nếu log dừng bằng `ON_ERROR`, tìm exception gốc và timeout.
- Nếu log kết thúc bằng `CANCEL`, client hoặc một tầng phía trước đã hủy subscription.
- Nếu log kết thúc `ON_COMPLETE` nhưng nội dung thiếu, kiểm tra finish reason, token limit và stop sequence.

### 3.1. Không gom Flux thành một kết quả duy nhất

Các thao tác sau biến stream thành kết quả chỉ có sau khi hoàn tất:

```java
// Không phù hợp nếu endpoint cần phát dần dữ liệu
Mono<List<String>> buffered = chunks.collectList();

// Block cho tới khi publisher hoàn tất
String completeAnswer = chunks.collectList()
        .map(parts -> String.join("", parts))
        .block();
```

Không dùng `collectList()`, `reduce()`, `join()` hoặc `.block()` trước khi trả response streaming, trừ khi mục tiêu thật sự là tổng hợp nội dung rồi mới gửi. Cũng cần kiểm tra các hàm tự viết trong service/advisor có buffer, cache hoặc đợi `onComplete` hay không.

### 3.2. Kiểm tra provider adapter và reactive stack

Không phải mọi Spring AI provider dùng cùng HTTP client:

- Một số adapter dựa trên Spring `RestClient` cho lời gọi đồng bộ và `WebClient` cho streaming, ví dụ các provider có implementation theo hướng này. Streaming cần reactive stack, chẳng hạn `spring-boot-starter-webflux`, ngay cả khi ứng dụng chủ yếu dùng Spring MVC.
- Một số provider dựa trên vendor SDK riêng, ví dụ OpenAI, Anthropic hoặc Google GenAI; chúng dùng HTTP client của SDK cho cả call và stream, không nhất thiết cần `RestClient`/`WebClient`.

Hãy xem implementation notes của đúng Spring AI version và provider starter đang dùng. Không thêm WebFlux một cách máy móc nếu adapter không yêu cầu; ngược lại, nếu adapter dùng WebClient cho streaming mà reactive runtime thiếu, cần bổ sung dependency tương thích.

## 4. Kiểm tra controller có ghi dữ liệu ngay không

Với Spring WebFlux, có thể trả `Flux<ServerSentEvent<String>>` từ controller. Mỗi event được đóng khung theo giao thức SSE và ghi ra response khi publisher phát dữ liệu.

```java
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api/assistant")
public class StreamingAnswerController {

    private final StreamingAnswerService answerService;

    public StreamingAnswerController(StreamingAnswerService answerService) {
        this.answerService = answerService;
    }

    @PostMapping(value = "/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public ResponseEntity<Flux<ServerSentEvent<String>>> stream(
            @RequestBody StreamRequest request) {

        Flux<ServerSentEvent<String>> events = answerService
                .stream(request.question(), request.requestId())
                .map(text -> ServerSentEvent.builder(text)
                        .event("token")
                        .build())
                .concatWith(Mono.just(ServerSentEvent.<String>builder()
                        .event("done")
                        .data("completed")
                        .build()))
                .doOnCancel(() -> {
                    // Ghi nhận client đã hủy stream bằng requestId.
                })
                .onErrorResume(error -> Flux.just(
                        ServerSentEvent.<String>builder()
                                .event("error")
                                .data("Không thể hoàn tất câu trả lời. Mã yêu cầu: "
                                        + request.requestId())
                                .build()));

        return ResponseEntity.ok()
                .contentType(MediaType.TEXT_EVENT_STREAM)
                .cacheControl(CacheControl.noCache())
                .header("X-Accel-Buffering", "no")
                .body(events);
    }

    public record StreamRequest(String question, String requestId) {
    }
}
```

Đoạn mã giả định ứng dụng dùng Spring WebFlux và đã xác thực/kiểm tra request trước khi gọi service. Trong production, `requestId` nên do backend tạo hoặc xác minh; không dùng ID do client gửi để truy cập dữ liệu của người khác. Event `error` không chứa exception hoặc thông tin provider nội bộ.

`X-Accel-Buffering: no` là header đặc thù được Nginx hiểu để tắt response buffering nếu cấu hình cho phép. Header này không có tác dụng với mọi proxy hoặc CDN. Có thể bỏ nếu hạ tầng không dùng Nginx.

### 4.1. Không thay HTTP status sau khi đã gửi chunk đầu tiên

Khi response streaming bắt đầu ghi body, status và headers thường đã được commit. Nếu model lỗi sau vài chunk, controller không thể đổi response thành HTTP 500 một cách đáng tin cậy. Với SSE, có thể gửi một event `error` cuối cùng rồi kết thúc stream; client phải hiểu event này là lỗi ứng dụng dù HTTP status vẫn là 200.

Nếu lỗi xảy ra trước khi response được commit, có thể trả HTTP status thích hợp. Nếu lỗi xảy ra sau khi đã gửi một phần nội dung, ghi log với correlation ID và dùng giao thức event để báo trạng thái. Không gửi stack trace, raw provider error hoặc credential đến client.

### 4.2. Nếu ứng dụng dùng Spring MVC

Spring MVC cũng hỗ trợ streaming bằng `SseEmitter`, `ResponseBodyEmitter`, `StreamingResponseBody` hoặc reactive return type với streaming media type. Tuy nhiên, việc ghi response trên Servlet stack vẫn có phần blocking và dùng async task executor; cần cấu hình executor phù hợp với tải.

Ví dụ với `SseEmitter`:

```java
import java.io.IOException;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;
import java.util.concurrent.Executor;

import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;
import reactor.core.Disposable;

@RestController
public class MvcStreamingController {

    private final StreamingAnswerService answerService;
    private final Executor streamingExecutor;

    public MvcStreamingController(
            StreamingAnswerService answerService,
            Executor streamingExecutor) {
        this.answerService = answerService;
        this.streamingExecutor = streamingExecutor;
    }

    @GetMapping(value = "/api/assistant/events", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public SseEmitter stream() {
        SseEmitter emitter = new SseEmitter(120_000L);
        AtomicReference<Disposable> subscriptionRef = new AtomicReference<>();
        AtomicBoolean cancelled = new AtomicBoolean();

        Runnable cancelSubscription = () -> {
            cancelled.set(true);
            Disposable subscription = subscriptionRef.get();
            if (subscription != null) {
                subscription.dispose();
            }
        };

        emitter.onCompletion(cancelSubscription);
        emitter.onTimeout(() -> {
            cancelSubscription.run();
            emitter.complete();
        });
        emitter.onError(error -> cancelSubscription.run());

        streamingExecutor.execute(() -> {
            if (cancelled.get()) {
                return;
            }

            Disposable subscription = answerService
                .stream("Giải thích streaming trong Spring AI", "mvc-demo")
                .subscribe(
                        text -> {
                            try {
                                emitter.send(SseEmitter.event()
                                        .name("token")
                                        .data(text));
                            }
                            catch (IOException ex) {
                                emitter.completeWithError(ex);
                            }
                        },
                        emitter::completeWithError,
                        emitter::complete);

            subscriptionRef.set(subscription);
            if (cancelled.get()) {
                subscription.dispose();
            }
        });

        return emitter;
    }
}
```

Đây là ví dụ minh họa cách bridge reactive stream sang `SseEmitter`; các callback `onCompletion`, `onTimeout` và `onError` đánh dấu trạng thái hủy rồi dispose subscription để giải phóng upstream. `streamingExecutor` cần là executor có giới hạn và được cấu hình trong ứng dụng. Trong ứng dụng WebFlux thuần, ưu tiên trả `Flux` trực tiếp để framework quản lý backpressure và lifecycle.

## 5. Kiểm tra giao thức HTTP và định dạng event

### 5.1. SSE phải có event framing hợp lệ

Server-Sent Events sử dụng `Content-Type: text/event-stream`. Mỗi event được kết thúc bằng một dòng trống. Ví dụ:

```text
event: token
data: Xin

event: token
data: chào

event: done
data: completed

```

Nếu server tự nối chuỗi mà quên dòng trống, client có thể chờ thêm dữ liệu để xác định event kết thúc. Nếu một chunk chứa newline, parser phải xử lý theo quy tắc SSE; không giả định một HTTP chunk tương ứng với một event.

### 5.2. Network chunk không trùng ranh giới event hoặc token

HTTP có thể chia một event thành nhiều lần đọc ở client hoặc gộp nhiều event vào cùng một lần đọc. Điều này bình thường. Ở tầng JavaScript, một lần `reader.read()` có thể trả về nửa dòng `data:`, nhiều event cùng lúc hoặc phần cuối của một event trước đó.

Client cần giữ phần dữ liệu chưa hoàn chỉnh trong buffer và chỉ xử lý event khi gặp delimiter `\n\n` hoặc `\r\n\r\n`. Không hiển thị từng byte hoặc coi mỗi lần `read()` là một token hoàn chỉnh.

### 5.3. Không tự đặt Content-Length cho response streaming

Server không biết tổng kích thước body trước khi model hoàn tất. Để framework và server container quản lý framing; không đặt `Content-Length` giả định. HTTP/1.1 có thể dùng chunked transfer encoding; HTTP/2 dùng DATA frames và không dùng header `Transfer-Encoding: chunked`. Ứng dụng không cần tự tạo các chunk HTTP.

Với SSE, giữ `Cache-Control: no-cache` hoặc `no-store` theo yêu cầu riêng tư và tránh cache response theo cách làm gom nội dung. Không đặt `Content-Type: application/json` nếu body thực tế là SSE.

## 6. Đọc stream từ trình duyệt đúng cách

Nếu endpoint dùng `POST` để nhận prompt trong request body, dùng `fetch()` và `ReadableStream`. `EventSource` của trình duyệt chủ yếu dùng GET và không cho tùy ý gửi JSON body hoặc header Authorization theo cách thông thường; với POST, `fetch()` thường phù hợp hơn.

Ví dụ đọc response byte stream và giữ buffer cho các event SSE chưa hoàn chỉnh:

```javascript
async function streamAnswer(question, requestId, accessToken, signal) {
  const response = await fetch("/api/assistant/stream", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "Accept": "text/event-stream",
      "Authorization": `Bearer ${accessToken}`
    },
    body: JSON.stringify({ question, requestId }),
    signal
  });

  if (!response.ok || !response.body) {
    throw new Error(`Streaming request failed: HTTP ${response.status}`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const events = buffer.split(/\r?\n\r?\n/);
    buffer = events.pop() ?? "";

    for (const eventBlock of events) {
      let eventName = "message";
      const dataLines = [];

      for (const line of eventBlock.split(/\r?\n/)) {
        if (line.startsWith("event:")) {
          eventName = line.slice(6).trim();
        }
        else if (line.startsWith("data:")) {
          dataLines.push(line.slice(5).replace(/^ /, ""));
        }
      }

      const data = dataLines.join("\n");
      if (eventName === "token") appendToAnswer(data);
      if (eventName === "done") markAnswerComplete();
      if (eventName === "error") showStreamError(data);
    }
  }

  buffer += decoder.decode();
  // Nếu giao thức cho phép event cuối không có delimiter, xử lý phần còn lại
  // bằng cùng một parser SSE đã kiểm thử.
}
```

Đây là parser tối giản để minh họa. Production nên dùng một parser SSE đã được kiểm thử đầy đủ hoặc hoàn thiện việc xử lý comment, `id`, `retry`, nhiều dòng `data`, delimiter CRLF và event cuối. Luôn kiểm tra `response.ok`, xử lý `reader.read()` bị reject và cho phép người dùng hủy request bằng `AbortController`.

Ví dụ hủy từ UI:

```javascript
const controller = new AbortController();
const task = streamAnswer(question, requestId, accessToken, controller.signal);

// Khi người dùng bấm Stop hoặc rời màn hình:
controller.abort();
```

Nếu dùng `EventSource` với GET, không đưa prompt dài, dữ liệu cá nhân hoặc access token vào query string. Một mẫu khác là POST tạo stream job, trả về ID ngẫu nhiên có thời hạn rồi mở GET EventSource trên ID đó; endpoint phải kiểm tra quyền truy cập ID và không để ID trở thành bearer secret có thời hạn vô hạn.

## 7. Chẩn đoán buffering ở reverse proxy và gateway

Một `Flux` có thể phát đúng nhưng proxy vẫn giữ response trong buffer. Nginx mặc định bật `proxy_buffering`. Khi bật, Nginx đọc response upstream vào buffer và có thể chỉ gửi tiếp khi có đủ dữ liệu hoặc response kết thúc. Khi tắt, dữ liệu được chuyển đến client ngay khi Nginx nhận được.

Ví dụ cấu hình Nginx cho endpoint stream:

```nginx
location /api/assistant/stream {
    proxy_pass http://spring_app;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;

    proxy_buffering off;
    proxy_cache off;
    proxy_read_timeout 300s;
    proxy_send_timeout 300s;
}
```

Các giá trị timeout là ví dụ, cần chọn theo SLA của tác vụ. `proxy_read_timeout` là thời gian tối đa giữa hai lần đọc liên tiếp từ upstream; nó không phải giới hạn tổng thời gian của toàn bộ response. Nếu upstream không gửi dữ liệu trong khoảng này, Nginx đóng kết nối.

Nginx cũng có thể tôn trọng header `X-Accel-Buffering: no` do upstream gửi, trừ khi cấu hình vô hiệu hóa hành vi đó. Nếu có nhiều lớp proxy, cần kiểm tra từng lớp: ingress controller, API gateway, service mesh, CDN và load balancer. Tắt buffering ở Nginx không tắt buffering ở CDN.

### 7.1. Kiểm tra compression và response transformation

Compression có thể thay đổi thời điểm dữ liệu được đẩy ra tùy middleware, kích thước buffer và cách flush. Nếu stream hoạt động trực tiếp nhưng chậm khi qua gateway, thử tắt compression cho endpoint stream để cô lập nguyên nhân. Nếu cần compression, kiểm tra implementation có flush theo event/chunk và không gom response trước khi nén.

Các middleware khác cũng có thể buffer hoặc thay đổi body: response logging, body caching, ETag filter, API gateway transformation hoặc security inspection. Tạm vô hiệu hóa từng thành phần trên môi trường test để xác định tầng gây chậm.

### 7.2. Timeout của load balancer và service mesh

Ngoài Nginx, cần xem:

- Idle timeout của cloud load balancer.
- Request/response timeout của API gateway.
- Stream idle timeout của ingress controller.
- Timeout của service mesh sidecar.
- Maximum connection duration hoặc drain timeout khi rollout pod.
- Timeout của HTTP client phía provider.

Một tầng có thể đặt timeout 60 giây trong khi các tầng khác đặt 5 phút. Kết nối sẽ bị tầng ngắn nhất đóng trước. Khi rollout, pod có thể nhận SIGTERM và ngừng phục vụ stream đang mở nếu grace period không đủ dài.

## 8. Chẩn đoán stream bị ngắt giữa chừng

### 8.1. Ngắt sau một khoảng thời gian cố định

Nếu mọi request dừng gần cùng một mốc, ví dụ khoảng 30, 60 hoặc 120 giây, kiểm tra cấu hình timeout thay vì prompt trước tiên:

1. Provider SDK/HTTP client timeout.
2. Spring AI provider timeout và timeout per-call.
3. Servlet async timeout nếu dùng Spring MVC/SseEmitter.
4. Nginx `proxy_read_timeout` hoặc timeout tương ứng của gateway.
5. Load balancer idle/request timeout.
6. Browser, mobile network hoặc client-side `AbortController`.

Nếu stream có khoảng im lặng dài giữa hai chunk, timeout kiểu idle có thể đóng kết nối dù tổng thời gian chưa vượt giới hạn. Với tác vụ có thể im lặng lâu, cân nhắc heartbeat SSE hoặc thiết kế job polling.

### 8.2. Phân biệt lỗi model với finish reason bình thường

Kết thúc `Flux` không đồng nghĩa model đã hoàn thành câu trả lời theo ý muốn. Model có thể dừng vì:

- Đã sinh xong (`stop` hoặc finish reason tương đương).
- Chạm giới hạn output token (`length`, `max_tokens` hoặc giá trị provider tương ứng).
- Gặp stop sequence.
- Safety filter hoặc refusal.
- Tool call cần một vòng xử lý khác.

Nếu cần chẩn đoán sâu, dùng `.stream().chatResponse()` thay cho `.content()` để quan sát metadata trong các chunk. Kiểm tra chunk cuối và finish reason category/raw finish reason nếu adapter cung cấp. Không kết luận mạng bị ngắt chỉ vì câu trả lời ngắn hơn mong đợi.

### 8.3. Lỗi xuất hiện sau khi đã phát một phần nội dung

Trong Reactor, lỗi sau khi subscription bắt đầu được gửi như terminal `onError`. Nếu HTTP response đã commit, client có thể chỉ thấy kết nối bị đóng hoặc nhận event lỗi nếu ứng dụng chủ động chuyển lỗi thành SSE event.

Không dùng `onErrorReturn("")` để che lỗi thành kết quả thành công. Ghi loại lỗi, request ID, thời điểm, số chunk đã gửi và tầng phát sinh. Chỉ gửi thông báo chung cho client; giữ exception gốc trong log có kiểm soát.

### 8.4. Client cancellation

Khi người dùng đóng tab, đổi trang hoặc bấm Stop, client có thể hủy fetch. Cancellation nên truyền ngược qua controller tới `Flux` và provider request nếu adapter hỗ trợ. Dùng `doFinally` hoặc `doOnCancel` để quan sát, và không tiếp tục chạy công việc tốn phí sau khi không còn subscriber nếu nghiệp vụ không cần.

Nếu stream cần tiếp tục sau khi client rời đi, chuyển nó thành background job có ID và trạng thái rõ ràng. Không giữ một subscription gắn với request HTTP đã kết thúc rồi mong client kết nối lại vào cùng stream.

## 9. Heartbeat cho stream có khoảng im lặng dài

SSE hỗ trợ comment line bắt đầu bằng dấu `:`. Comment có thể dùng làm heartbeat để giữ kết nối qua một số proxy idle timeout; browser bỏ qua comment như một event dữ liệu. Tuy nhiên, heartbeat chỉ giúp khi ứng dụng vẫn có thể phát dữ liệu và mọi tầng trung gian chuyển tiếp nó.

Không gửi heartbeat quá dày. Chọn chu kỳ ngắn hơn idle timeout thấp nhất trong hạ tầng, có dự phòng, nhưng không tạo tải hoặc log quá lớn. Nếu model provider chưa trả token đầu tiên trong thời gian dài, heartbeat từ ứng dụng có thể giữ HTTP connection nhưng không làm provider sinh nhanh hơn.

Với luồng có thể kéo dài nhiều phút, cân nhắc trả job ID và cho client đọc trạng thái/partial output qua endpoint riêng. Điều này giúp phục hồi khi mạng di động mất kết nối hoặc pod được triển khai lại.

## 10. Backpressure, buffer và giới hạn tài nguyên

Backpressure cho phép subscriber điều tiết tốc độ nhận dữ liệu từ publisher. Trong ứng dụng streaming, không nên thêm unbounded buffer chỉ để tránh lỗi khi client đọc chậm.

Các nguyên tắc:

- Tránh `onBackpressureBuffer()` không giới hạn.
- Đặt giới hạn queue nếu cần buffer và quyết định rõ hành vi khi đầy.
- Không gom toàn bộ output vào RAM nếu chỉ cần chuyển tiếp.
- Không chạy thao tác blocking như truy vấn database hoặc ghi file chậm trên event loop.
- Giới hạn số stream đồng thời và tổng token/độ dài output.
- Khi client cancel, hủy upstream và giải phóng tài nguyên.
- Theo dõi số stream đang mở, queue depth, chunk rate và thời gian chờ.

Nếu client đọc chậm, backpressure có thể làm chậm downstream. Tùy adapter, provider có thể giữ connection hoặc tiếp tục sinh nội dung trong khi downstream chưa tiêu thụ hết. Cần thử tải thực tế để xác định bộ đệm nằm ở đâu và có giới hạn nào.

## 11. Quan sát streaming bằng thời gian và correlation ID

Để biết dữ liệu bị chậm ở đâu, ghi nhận các mốc thời gian sau:

| Mốc | Ý nghĩa |
|---|---|
| `requestAcceptedAt` | Server nhận request |
| `providerCallStartedAt` | Bắt đầu gọi model |
| `firstModelChunkAt` | Nhận chunk đầu từ Spring AI |
| `firstHttpWriteAt` | Ghi chunk đầu vào response |
| `lastHttpWriteAt` | Ghi chunk gần nhất |
| `clientFirstByteAt` | Client nhận byte đầu tiên |
| `clientFirstEventAt` | Client parse được event đầu tiên |
| `streamCompletedAt` | Stream hoàn tất bình thường |
| `streamCancelledAt` / `streamFailedAt` | Client hủy hoặc stream lỗi |

Các chỉ số hữu ích:

- **Time to first token/chunk:** từ lúc nhận request đến chunk đầu tiên.
- **Inter-chunk gap:** khoảng thời gian giữa hai chunk liên tiếp.
- **Total generation duration:** tổng thời gian sinh nội dung.
- **Client delivery lag:** chênh lệch giữa thời điểm server ghi và client nhận.
- **Completion/cancellation/error rate:** tỷ lệ kết thúc bình thường, hủy và lỗi.
- **Concurrent streams:** số stream đồng thời.

Nếu server ghi chunk đều nhưng client nhận dồn ở cuối, nghi ngờ proxy, network hoặc client parser. Nếu model chunk đầu tiên đã chậm, kiểm tra provider latency, prompt length, queue và model load. Nếu chunk đầu đến nhanh rồi gap lớn, xem provider generation, tool call, advisor blocking và timeout idle.

Không ghi nội dung chunk vào metric label hoặc log mặc định. Dùng request ID, provider/model ID và số liệu kích thước/thời gian để quan sát.

## 12. Kiểm thử streaming mà không gọi provider thật

Unit test nên dùng `ChatModel` hoặc service giả phát các chunk theo lịch xác định. Có thể kiểm tra thứ tự và số phần tử bằng Reactor `StepVerifier`:

```java
import java.time.Duration;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamPipelineTest {

    @Test
    void forwardsChunksInOrderAndCompletes() {
        Flux<String> source = Flux.just("Xin ", "chào ", "bạn")
                .delayElements(Duration.ofMillis(20));

        StepVerifier.create(source)
                .expectNext("Xin ")
                .expectNext("chào ")
                .expectNext("bạn")
                .verifyComplete();
    }
}
```

Test trên kiểm tra pipeline reactive phát từng phần tử theo thứ tự; nó không kiểm tra proxy, HTTP flush hoặc browser. Cần thêm integration test cho controller bằng `WebTestClient` hoặc `MockMvc` tùy stack, và test end-to-end qua ingress/proxy thực tế.

### 12.1. Kiểm tra cancellation

Tạo publisher giả có `doOnCancel` hoặc dùng `Flux.create` để xác nhận subscription bị hủy khi client hủy response. Kiểm tra cả controller và provider adapter để đảm bảo không còn công việc tốn tài nguyên sau khi client rời đi.

### 12.2. Kiểm tra lỗi giữa stream

Cho publisher phát hai chunk rồi phát exception. Xác nhận:

- Hai chunk đầu vẫn được gửi theo thứ tự.
- Client nhận event `error` hoặc nhận trạng thái kết thúc lỗi theo giao thức đã thiết kế.
- Server ghi correlation ID và loại lỗi.
- Không gửi stack trace hoặc thông tin nhạy cảm.
- Không có retry tự động làm lặp các chunk đã gửi.

### 12.3. Kiểm tra qua proxy và browser

Chạy một endpoint test phát chunk theo chu kỳ có thể dự đoán, ví dụ mỗi 500 ms. Gọi trực tiếp app và qua ingress. Nếu trực tiếp nhận đều nhưng qua ingress nhận dồn, kiểm tra buffering/timeout tại ingress. Sau đó kiểm tra bằng trình duyệt để loại trừ parser hoặc UI batching.

## 13. Bộ lệnh chẩn đoán nhanh

### 13.1. Dùng curl để quan sát dữ liệu đến theo thời gian

```bash
curl -N -i \
  -X POST http://localhost:8080/api/assistant/stream \
  -H 'Content-Type: application/json' \
  -H 'Accept: text/event-stream' \
  --data '{"question":"Giải thích streaming","requestId":"diag-001"}'
```

`-N` tắt buffering của curl để hiển thị dữ liệu khi nhận được. Chạy lần lượt:

1. Gọi thẳng `localhost` của ứng dụng.
2. Gọi qua reverse proxy nội bộ.
3. Gọi qua ingress/gateway.
4. Gọi từ môi trường client thực tế.

So sánh thời điểm event xuất hiện. Nếu chỉ môi trường cuối bị dồn, vấn đề nằm ở tầng mạng/proxy hoặc client.

### 13.2. Kiểm tra header response

Đảm bảo response có:

```http
Content-Type: text/event-stream
Cache-Control: no-cache
```

Nếu dùng Nginx, kiểm tra `X-Accel-Buffering: no` hoặc cấu hình `proxy_buffering off`. Không đặt `Content-Length` cố định cho body chưa biết kích thước.

### 13.3. Kiểm tra log theo request ID

Tìm cùng một request ID ở:

- Controller: thời điểm nhận và kết thúc.
- Service: chunk đầu, số chunk và khoảng cách giữa chunk.
- HTTP access log: status, duration, bytes sent.
- Reverse proxy: upstream response time, request time và trạng thái upstream.
- Provider adapter: timeout hoặc lỗi transport nếu có thể quan sát mà không log payload.
- Client: thời điểm nhận byte đầu, event đầu và lý do abort.

## 14. Lỗi thường gặp và cách khắc phục

| Lỗi | Biểu hiện | Hướng khắc phục |
|---|---|---|
| Gọi `.call()` thay `.stream()` | Chỉ có kết quả hoàn chỉnh | Dùng `.stream()` và trả publisher đến tầng HTTP |
| `collectList()` hoặc `.block()` | Toàn bộ nội dung đến cuối | Bỏ bước aggregate trên đường phát stream |
| Controller tự `subscribe()` | HTTP lifecycle không gắn với publisher | Trả `Flux` trực tiếp hoặc bridge có quản lý cancellation |
| Sai `Content-Type` | Browser không nhận dạng SSE | Dùng `text/event-stream` và event framing đúng |
| Thiếu dòng trống giữa SSE event | Client chờ mãi chưa parse được event | Kết thúc event bằng blank line hoặc dùng `ServerSentEvent` |
| Proxy buffering | Server phát đều nhưng browser nhận dồn | Tắt buffering cho endpoint stream trên mọi proxy |
| Compression/middleware buffering | Dữ liệu bị trì hoãn theo block | Thử tắt từng filter và kiểm tra flush |
| Idle timeout | Stream ngắt khi không có chunk | Căn chỉnh timeout hoặc thêm heartbeat/job pattern |
| HTTP client timeout quá ngắn | Lỗi provider sau mốc cố định | Cấu hình timeout theo tác vụ và đúng adapter |
| Model output token limit | Stream hoàn tất nhưng nội dung bị cắt | Kiểm tra finish reason và tăng giới hạn phù hợp |
| Client parser coi read chunk là event | Mất chữ hoặc ghép sai nội dung | Buffer và parse theo SSE delimiter |
| Client không xử lý cancel | Model tiếp tục chạy sau khi người dùng dừng | Dùng AbortController và kiểm tra propagation của cancellation |
| Blocking trên event loop | Chunk đến chậm hoặc throughput giảm | Chuyển I/O blocking sang scheduler/executor phù hợp |
| Pod rollout đóng kết nối | Stream ngắt khi deploy | Cấu hình graceful shutdown/drain và cân nhắc job resume |
| Error sau khi headers commit | HTTP vẫn 200 nhưng stream bị dừng | Gửi SSE error event và log correlation ID |

## 15. Checklist trước khi đưa streaming vào production

- [ ] Đã dùng `ChatClient.stream()` hoặc API streaming tương ứng của provider.
- [ ] Đã trả `Flux` trực tiếp và không aggregate/block trên đường response.
- [ ] Đã xác nhận provider adapter có yêu cầu WebFlux/reactive stack hay không.
- [ ] Đã chọn WebFlux hoặc Spring MVC streaming theo kiến trúc ứng dụng.
- [ ] Đã đặt đúng `Content-Type` và event framing.
- [ ] Đã kiểm tra chunk đầu tiên xuất hiện sớm ở controller và client.
- [ ] Đã tắt response buffering ở reverse proxy/gateway cần thiết.
- [ ] Đã kiểm tra compression, cache và middleware có buffer body.
- [ ] Đã căn chỉnh provider, server, proxy, load balancer và client timeout.
- [ ] Đã xử lý idle period, heartbeat hoặc job-based streaming nếu cần.
- [ ] Đã phân biệt completion, truncation, provider error và client cancellation.
- [ ] Đã kiểm tra browser parser xử lý chunk split/merge đúng giao thức.
- [ ] Đã giới hạn stream concurrency, queue và buffer.
- [ ] Đã kiểm thử cancel, lỗi giữa stream và rollout.
- [ ] Đã theo dõi time-to-first-chunk, inter-chunk gap, completion và error rate.
- [ ] Đã bảo vệ prompt, response và provider error khỏi log không kiểm soát.

## Tài liệu tham khảo

- [Spring AI Reference – ChatClient Responses and Streaming](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI Reference – ChatClient Implementation Notes](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring Framework – WebFlux Controller Return Values](https://docs.spring.io/spring-framework/reference/web/webflux/controller/ann-methods/return-types.html)
- [Spring Framework – Spring MVC HTTP Streaming](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-async.html)
- [Nginx – Proxy Module: proxy_buffering and proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)

## Kết luận

Khi streaming Spring AI bị dồn dữ liệu hoặc ngắt giữa chừng, hãy đo thời điểm chunk ở từng chặng từ `ChatClient.stream()` đến trình duyệt. Xác nhận controller trả publisher trực tiếp, đúng `text/event-stream`, không aggregate hoặc block; sau đó kiểm tra buffering, compression và timeout ở mọi reverse proxy/gateway. Phân biệt stream hoàn tất, bị truncate, lỗi provider và client cancellation bằng log/metadata có correlation ID. Thiết kế SSE parser đúng framing, quản lý backpressure và cancellation, rồi kiểm thử cả đường trực tiếp lẫn qua hạ tầng production.
