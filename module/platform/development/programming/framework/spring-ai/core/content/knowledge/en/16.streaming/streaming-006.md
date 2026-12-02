# Streaming

## Chuyển luồng kết quả thành Server-Sent Events

Streaming cho phép ứng dụng gửi nội dung đến trình duyệt ngay khi mô hình đang sinh câu trả lời. Với Spring AI, `ChatClient.stream().content()` trả về một `Flux<String>` chứa các phần văn bản được phát ra theo thời gian. Controller có thể trả luồng này qua HTTP với kiểu nội dung `text/event-stream`; Spring WebFlux hoặc cơ chế streaming của Spring MVC sẽ chuyển các phần tử thành các sự kiện Server-Sent Events (SSE).

SSE phù hợp khi dữ liệu chỉ cần đi một chiều từ server đến client: server đẩy từng phần câu trả lời, trạng thái hoàn tất hoặc thông báo lỗi. Trình duyệt có thể nhận từng event mà không phải liên tục polling. Mỗi phần phát ra không nhất thiết là một token, một từ hay một câu hoàn chỉnh; client nên nối các phần theo đúng thứ tự.

```mermaid
sequenceDiagram
    participant B as Browser
    participant C as Spring Controller
    participant A as ChatClient
    participant P as Provider API
    participant M as Model

    B->>C: GET /api/chat/stream
    C->>A: prompt().stream().content()
    A->>P: Streaming request
    P->>M: Gửi prompt
    M-->>P: Delta / content chunk
    P-->>A: Stream event
    A-->>C: Flux<String>
    C-->>B: SSE event: delta
    M-->>P: Hoàn tất
    P-->>A: Kết thúc stream
    A-->>C: Flux complete
    C-->>B: SSE event: complete
```

### 1. SSE là gì và khi nào nên dùng?

Server-Sent Events là cơ chế chuẩn của trình duyệt để nhận một luồng sự kiện qua HTTP. Server mở response với `Content-Type: text/event-stream`, sau đó gửi các event liên tiếp. Kết nối được giữ mở cho đến khi server hoàn tất hoặc client đóng kết nối.

SSE phù hợp với các trường hợp như:

- Hiển thị câu trả lời AI từng phần trong giao diện chat.
- Gửi trạng thái đang xử lý, hoàn tất hoặc lỗi của một tác vụ dài.
- Đẩy thông báo một chiều từ server đến trình duyệt.
- Cập nhật tiến độ xử lý tài liệu hoặc tác vụ nền.

SSE không phải kênh hai chiều. Client gửi request ban đầu qua HTTP; server đẩy event trên response. Nếu cần trao đổi hai chiều liên tục, có thể cân nhắc WebSocket. Nếu client chỉ cần lấy kết quả cuối, request/response HTTP thông thường đơn giản hơn.

### 2. Định dạng một SSE event

Một event SSE là các dòng UTF-8 kết thúc bằng một dòng trống. Các trường phổ biến:

| Trường | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `data` | Nội dung event; có thể có nhiều dòng `data` | `data: Xin chào` |
| `event` | Tên loại event để client đăng ký handler riêng | `event: delta` |
| `id` | ID event, được trình duyệt lưu để gửi lại qua `Last-Event-ID` khi reconnect | `id: 12` |
| `retry` | Khoảng thời gian reconnect gợi ý, tính bằng mili giây | `retry: 3000` |
| `:` | Comment, thường dùng làm heartbeat và không phát thành message event | `: keep-alive` |

Ví dụ một response stream:

```text
event: delta
data: Xin chào

event: delta
data: , tôi có thể giúp gì?

event: complete
data: done

```

Hai dòng trống phân cách các event. Nếu nội dung `data` có nhiều dòng, mỗi dòng cần được biểu diễn bằng một trường `data:` riêng. Khi dùng `ServerSentEvent` của Spring, framework đảm nhiệm việc encode các trường và delimiter; không tự nối chuỗi SSE bằng tay nếu không có lý do đặc biệt.

### 3. Chuẩn bị ChatClient cho streaming

`ChatClient` được tạo từ `ChatClient.Builder` do provider starter và Spring Boot auto-configuration cung cấp:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder.build();
    }
}
```

Client này dùng model mặc định được cấu hình cho provider. Nếu ứng dụng có nhiều model hoặc provider, hãy inject client tương ứng bằng qualifier để request streaming đi đúng model. Việc model hỗ trợ chat không đồng nghĩa nó hỗ trợ streaming; cần xác minh capability của provider và model đang triển khai.

### 4. Tạo endpoint SSE từ ChatClient

Trong Spring WebFlux, controller có thể trả `Flux<ServerSentEvent<String>>`. Ví dụ dưới đây phát ba loại event: `delta` cho từng phần nội dung, `complete` khi hoàn tất và `error` nếu stream gặp lỗi sau khi response đã bắt đầu.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
@RequestMapping("/api/chat")
public class ChatStreamController {

    private final ChatClient chatClient;

    public ChatStreamController(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    @GetMapping(value = "/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<ServerSentEvent<String>> stream(@RequestParam String question) {
        Flux<ServerSentEvent<String>> deltas = chatClient.prompt()
            .system("Trả lời bằng tiếng Việt. Nếu thiếu dữ liệu, hãy nói rõ.")
            .user(question)
            .stream()
            .content()
            .map(chunk -> ServerSentEvent.<String>builder()
                .event("delta")
                .data(chunk)
                .build());

        return deltas
            .concatWithValues(ServerSentEvent.<String>builder()
                .event("complete")
                .data("done")
                .build())
            .onErrorResume(error -> Flux.just(
                ServerSentEvent.<String>builder()
                    .event("error")
                    .data("Không thể hoàn tất yêu cầu AI. Vui lòng thử lại.")
                    .build()
            ));
    }
}
```

`MediaType.TEXT_EVENT_STREAM_VALUE` khiến Spring trả response dưới dạng SSE. `.stream().content()` tạo luồng văn bản; mỗi phần được ánh xạ thành event `delta`. Khi upstream hoàn tất, `concatWithValues(...)` thêm event `complete`. Nếu provider phát lỗi sau khi response đã gửi header hoặc event đầu tiên, controller không thể đổi status HTTP thành lỗi mới; ví dụ chuyển lỗi thành event `error` với thông báo an toàn cho client.

Trong ứng dụng thật, hãy log lỗi ở server kèm correlation ID và thông tin provider/model cần thiết, nhưng không ghi prompt, dữ liệu cá nhân hoặc credential. Thông báo gửi cho client nên ngắn gọn và không để lộ stack trace hay thông tin nội bộ.

### 5. Dùng Flux<String> khi không cần tên event

Nếu giao diện chỉ cần nối các phần văn bản, có thể trả trực tiếp `Flux<String>`:

```java
@GetMapping(value = "/text-stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
public Flux<String> streamText(@RequestParam String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content();
}
```

Spring chuyển từng phần tử thành dữ liệu của SSE event. Cách này đơn giản và phù hợp khi client chỉ quan tâm nội dung. Dùng `ServerSentEvent<T>` khi cần phân loại event, gắn ID, retry hoặc metadata riêng.

Không nên dùng `.call().content()` cho endpoint streaming vì `.call()` chờ phản hồi hoàn tất rồi mới trả nội dung. Để đẩy từng phần, phải dùng `.stream()` và giữ kiểu trả về reactive xuyên suốt controller.

### 6. Dùng ServerSentEvent để phân loại event

`ServerSentEvent<T>` cho phép đặt tên event và dữ liệu. Client có thể xử lý `delta`, `complete` và `error` riêng:

```java
import java.time.Duration;

ServerSentEvent<String> event = ServerSentEvent.<String>builder()
    .id("12")
    .event("delta")
    .data("Nội dung vừa được sinh")
    .retry(Duration.ofSeconds(3))
    .build();
```

Trong một stream thật, ID phải có ý nghĩa và ổn định theo chính sách của ứng dụng. ID tăng dần trong một kết nối chỉ giúp tham chiếu event ở kết nối đó; nó không tự tạo khả năng khôi phục quá trình sinh của model. Trình duyệt có thể gửi `Last-Event-ID` khi reconnect, nhưng server chỉ có thể tiếp tục từ event cũ nếu ứng dụng lưu và có cơ chế phát lại stream. Một lần sinh LLM thường không thể tiếp tục chính xác từ giữa nếu provider không hỗ trợ resume.

`retry` là gợi ý thời gian reconnect cho client, không phải retry request đến model. Không dùng reconnect của trình duyệt để vô tình kích hoạt lại một tác vụ AI có chi phí mà không có request ID hoặc cơ chế idempotency.

### 7. Nhận SSE ở trình duyệt bằng EventSource

Với endpoint GET đơn giản, trình duyệt có thể sử dụng `EventSource`:

```javascript
const question = "Giải thích Spring AI ChatClient";
const url = `/api/chat/stream?question=${encodeURIComponent(question)}`;
const source = new EventSource(url);

source.addEventListener("delta", (event) => {
  appendText(event.data);
});

source.addEventListener("complete", () => {
  source.close();
});

source.addEventListener("error", (event) => {
  showStreamError(event.data || "Kết nối streaming bị gián đoạn.");
  source.close();
});
```

`EventSource` tự quản lý kết nối và có thể reconnect khi bị ngắt. Khi nhận `complete`, client gọi `close()` để kết thúc. `appendText` và `showStreamError` là hàm giao diện do ứng dụng định nghĩa.

EventSource native chỉ mở kết nối GET và không cho tùy ý thêm header như `Authorization`. Nếu cần gửi body JSON, dùng POST với `fetch()` và đọc `ReadableStream` hoặc thư viện SSE hỗ trợ POST. Khi dùng GET, tránh đưa nội dung nhạy cảm, token hoặc dữ liệu cá nhân vào query string vì URL có thể xuất hiện trong access log, lịch sử trình duyệt và hệ thống quan sát.

### 8. Chọn GET EventSource hay POST fetch

| Cách gọi | Phù hợp khi | Điểm cần lưu ý |
| --- | --- | --- |
| GET + `EventSource` | Câu hỏi ngắn, không nhạy cảm, có thể xác thực bằng cookie/session | Không gửi được JSON body hoặc custom Authorization header bằng API native |
| POST + `fetch()` | Request có body JSON, dữ liệu dài hoặc cần custom headers/token | Client phải đọc và phân tích stream; fetch không tự cung cấp API EventSource |
| POST + thư viện SSE hỗ trợ fetch | Cần event parsing cùng POST/header tùy chỉnh | Chọn thư viện được duy trì và cấu hình hủy request đúng cách |

SSE là định dạng response nên server vẫn có thể trả `text/event-stream` cho POST. Giới hạn GET ở trên thuộc API `EventSource` của trình duyệt, không phải giới hạn của giao thức SSE.

### 9. Phân biệt lỗi trước và sau khi stream bắt đầu

Lỗi xảy ra trước khi response được commit có thể được xử lý như HTTP error thông thường. Ví dụ: câu hỏi rỗng, người dùng chưa xác thực hoặc không có quyền truy cập tài nguyên. Khi response SSE đã bắt đầu, server thường không thể đổi status code hoặc content type; lúc này cần phát event lỗi theo một hợp đồng đã định nghĩa hoặc đóng kết nối.

| Thời điểm | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Trước khi subscribe | Request sai định dạng, không đủ quyền | Trả HTTP 400/401/403 phù hợp trước khi mở stream |
| Khi tạo stream | Thiếu cấu hình model hoặc lỗi tạo request | Ánh xạ lỗi an toàn; ghi log phía server |
| Sau khi đã gửi event | Timeout, provider ngắt kết nối, lỗi upstream | Gửi event `error` nếu stream còn hoạt động, sau đó kết thúc |
| Client ngắt kết nối | Người dùng đóng tab hoặc gọi `EventSource.close()` | Hủy subscription và dừng công việc khi upstream hỗ trợ cancellation |

Không gửi stack trace, API key, URL nội bộ hoặc thông báo lỗi nguyên bản của provider trong event. Nên trả mã lỗi ứng dụng hoặc thông điệp tổng quát, đồng thời ghi correlation ID để đội vận hành tra cứu.

### 10. Hủy kết nối và vòng đời subscription

Một luồng SSE có thể kết thúc theo nhiều cách: model hoàn tất, provider lỗi, client đóng kết nối hoặc timeout. Khi client ngắt kết nối, server cần hủy subscription Reactor để giải phóng tài nguyên. Có thể dùng `doFinally` để quan sát tín hiệu kết thúc:

```java
return chatClient.prompt()
    .user(question)
    .stream()
    .content()
    .doFinally(signal -> {
        // Ghi nhận COMPLETE, ERROR hoặc CANCEL bằng request ID.
    });
```

Không nên gọi `block()`, `collectList()` hoặc chuyển stream thành chuỗi hoàn chỉnh trước khi trả về controller; các thao tác đó làm mất lợi ích gửi từng phần và có thể giữ tài nguyên lâu hơn. Nếu có xử lý đồng bộ nặng, hãy đưa nó vào executor phù hợp thay vì chặn event loop của WebFlux.

Cancellation chỉ dừng được upstream nếu connector/provider hỗ trợ hủy request. Kiểm tra hành vi thực tế của starter và HTTP client; không giả định mọi nhà cung cấp ngừng sinh và ngừng tính phí ngay khi trình duyệt đóng kết nối.

### 11. Backpressure, timeout và giới hạn tài nguyên

Reactor hỗ trợ backpressure giữa các thành phần reactive, nhưng tốc độ đọc của trình duyệt, proxy và khả năng điều tiết của provider có thể khác nhau. Một số provider hoặc HTTP client có thể tiếp tục nhận dữ liệu và buffer trong khi client đọc chậm.

Ứng dụng nên:

- Giới hạn số stream đồng thời theo năng lực server và quota provider.
- Đặt timeout cho thời gian chờ kết nối, thời gian sinh và thời gian không có event.
- Giới hạn độ dài prompt và output token.
- Theo dõi thời gian đến event đầu tiên và thời gian hoàn tất.
- Hủy stream khi client rời đi nếu upstream hỗ trợ.
- Tránh buffer toàn bộ câu trả lời nếu giao diện cần hiển thị từng phần.
- Có chính sách rate limit theo user hoặc tenant.

Không đặt timeout quá ngắn khiến model bị hủy trước khi hoàn tất; cũng không giữ stream vô hạn khi provider không phát event. Cần thử với model, mạng và kích thước prompt thực tế.

### 12. Cấu hình mạng và proxy cho SSE

Một endpoint có thể hoạt động ở local nhưng bị buffer khi đi qua reverse proxy, ingress hoặc load balancer. Khi đó, client nhận nhiều event cùng lúc vào cuối request thay vì từng phần.

Kiểm tra các điểm sau:

- Response có `Content-Type: text/event-stream` và không bị nén/buffer theo cấu hình không phù hợp.
- Proxy có tắt response buffering cho endpoint SSE nếu nền tảng yêu cầu không.
- Idle timeout của proxy/load balancer đủ dài cho thời gian sinh dự kiến.
- Heartbeat được gửi khi cần để giữ kết nối qua proxy có idle timeout.
- CORS cho phép origin của frontend và credential theo chính sách.
- TLS được dùng khi truyền dữ liệu và cookie/token được bảo vệ.

Với Nginx, một số triển khai dùng header `X-Accel-Buffering: no` hoặc cấu hình `proxy_buffering off` cho location SSE. Đây là cấu hình của proxy, không phải bảo đảm do Spring tự áp dụng. Chỉ thêm khi môi trường thực sự dùng Nginx và xác minh qua kiểm thử end-to-end.

Heartbeat có thể được gửi dưới dạng comment SSE, ví dụ `: keep-alive` kết thúc bằng dòng trống. Comment không tạo message event cho JavaScript listener nhưng giúp một số proxy nhận biết kết nối còn hoạt động. Chọn chu kỳ heartbeat thấp hơn idle timeout của hạ tầng và tránh gửi quá thường xuyên.

### 13. Bảo mật endpoint streaming

Endpoint SSE vẫn là một API ứng dụng và phải áp dụng cùng quy tắc bảo mật:

- Xác thực người dùng trước khi bắt đầu stream.
- Phân quyền trước khi truy xuất lịch sử, tài liệu hoặc dữ liệu đưa vào prompt.
- Giới hạn tần suất và số kết nối theo người dùng/tenant.
- Không đặt API key của provider ở frontend; chỉ server gọi model.
- Không đưa token xác thực hoặc prompt nhạy cảm vào URL GET.
- Cấu hình CORS và cookie `SameSite`, `Secure`, `HttpOnly` phù hợp nếu dùng session.
- Không phát dữ liệu của tenant khác vào cùng stream.
- Không log toàn bộ nội dung event nếu có dữ liệu cá nhân hoặc bí mật nghiệp vụ.

Nếu EventSource dùng cookie cross-origin, cấu hình CORS phải cho phép origin cụ thể và credentials theo yêu cầu; không kết hợp wildcard origin với credentials. Với bearer token cần header tùy chỉnh, dùng fetch streaming hoặc một cơ chế xác thực phù hợp.

### 14. Kiểm thử endpoint SSE

Kiểm thử không chỉ xác nhận HTTP 200. Cần xác minh content type, event order, nội dung từng phần và hành vi khi kết thúc hoặc lỗi.

| Tình huống | Điều cần xác minh |
| --- | --- |
| Request hợp lệ | Response có `text/event-stream` và event `delta` được phát trước khi hoàn tất |
| Model hoàn tất | Có event `complete` hoặc stream kết thúc theo hợp đồng |
| Provider lỗi sau một phần output | Client nhận event `error` an toàn hoặc kết nối đóng có thể nhận diện |
| Request không hợp lệ | Lỗi HTTP xảy ra trước khi mở stream |
| Client hủy kết nối | Subscription được cancel và tài nguyên được giải phóng |
| Event chứa newline hoặc Unicode | Nội dung được encode và ghép lại chính xác |
| Proxy buffering | Event đến trình duyệt theo từng phần, không bị giữ đến cuối |
| Kết nối lâu | Timeout và heartbeat hoạt động theo cấu hình |

Với WebFlux, có thể dùng `WebTestClient` để kiểm tra endpoint và `StepVerifier` để xác minh luồng Reactor ở tầng service. Unit test nên mock `ChatClient` hoặc lớp cung cấp `Flux<String>` để kiểm tra mapping sang event mà không gọi provider thật. Integration test với model thật cần giới hạn prompt, thời gian và chi phí.

Không nên khẳng định mỗi event tương ứng với một token hoặc một từ. Hãy kiểm tra rằng thứ tự nội dung được giữ nguyên sau khi nối các phần và các event điều khiển xuất hiện đúng theo hợp đồng.

### 15. Checklist trước khi phát hành SSE

- [ ] Endpoint trả `MediaType.TEXT_EVENT_STREAM_VALUE`.
- [ ] Dùng `.stream()` thay vì `.call()` cho phản hồi từng phần.
- [ ] Đã quyết định dùng `Flux<String>` hay `Flux<ServerSentEvent<T>>`.
- [ ] Event `delta`, `complete` và `error` có hợp đồng rõ ràng.
- [ ] Request được validate và phân quyền trước khi mở stream.
- [ ] Client đóng stream sau khi hoàn tất và có thể hủy khi người dùng rời đi.
- [ ] Lỗi sau khi response bắt đầu được xử lý bằng event an toàn hoặc đóng kết nối.
- [ ] Có timeout, rate limit, giới hạn concurrency và output token.
- [ ] Proxy không buffer event ngoài ý muốn; heartbeat được cấu hình khi cần.
- [ ] CORS, cookie và authentication phù hợp với cách client kết nối.
- [ ] Đã kiểm thử hủy kết nối, Unicode, newline, lỗi và stream dài.

### Tóm tắt

Để chuyển kết quả Spring AI thành SSE, tạo request bằng `ChatClient.prompt()`, dùng `.stream().content()` để nhận các phần văn bản, rồi trả `Flux<String>` hoặc ánh xạ thành `Flux<ServerSentEvent<T>>` từ endpoint có `produces = MediaType.TEXT_EVENT_STREAM_VALUE`. SSE cho phép server đẩy event một chiều với tên và dữ liệu rõ ràng. Ứng dụng cần quản lý lỗi trước/sau khi response bắt đầu, hủy subscription khi client rời đi, kiểm soát timeout và concurrency, đồng thời cấu hình proxy, CORS và xác thực để stream hoạt động ổn định trong môi trường triển khai.
