# Giới hạn thời gian và xử lý luồng bị gián đoạn

Trong module **SPRING_AI_CORE**, ứng dụng Spring Boot có thể dùng `ChatClient` hoặc `StreamingChatModel` để nhận nội dung AI theo từng phần thay vì chờ toàn bộ câu trả lời. Streaming giúp giao diện hiển thị sớm, nhưng một luồng có thể kéo dài, tạm ngừng giữa chừng, gặp lỗi mạng hoặc bị hủy khi người dùng rời trang. Vì vậy, ứng dụng cần đặt giới hạn thời gian phù hợp và phân biệt rõ luồng hoàn tất, luồng thất bại với luồng bị hủy.

Một phản hồi streaming đã phát ra vài chunk chưa phải là câu trả lời hoàn chỉnh. Nếu kết nối bị ngắt, phần nội dung đã gửi có thể chỉ là một đoạn. Ứng dụng phải thông báo đúng trạng thái, giải phóng tài nguyên, ghi nhận nguyên nhân và tránh lưu hoặc thực thi nội dung chưa hoàn tất như kết quả thành công.

Sau bài học, người học có thể:

- Phân biệt connect timeout, response/read timeout, idle timeout và overall deadline.
- Áp dụng timeout cho luồng `Flux` từ `ChatClient.stream()`.
- Nhận diện tín hiệu hoàn tất, lỗi và cancellation trong Reactor.
- Xử lý client disconnect, provider failure và luồng bị ngắt giữa chừng.
- Thiết kế sự kiện streaming thể hiện rõ trạng thái `chunk`, `complete` và `error`.
- Retry có giới hạn mà không nối nhầm nội dung của hai lần sinh khác nhau.
- Kiểm thử timeout, cancellation và observability cho streaming.

## 1. Vòng đời của một luồng streaming

Với `ChatClient`, ứng dụng bắt đầu streaming bằng `.stream()` và chọn dữ liệu muốn nhận, ví dụ `.content()` để nhận các phần văn bản:

```java
Flux<String> chunks = chatClient.prompt()
    .user("Giải thích cách Spring quản lý bean theo từng bước.")
    .stream()
    .content();
```

`Flux<String>` phát ra không hoặc nhiều chunk, sau đó có thể kết thúc theo một trong ba trạng thái quan trọng:

| Trạng thái | Ý nghĩa | Hành vi của ứng dụng |
|---|---|---|
| Complete | Publisher kết thúc bình thường sau khi phát hết dữ liệu. | Có thể đánh dấu stream hoàn tất; vẫn cần kiểm tra nội dung và quy tắc nghiệp vụ. |
| Error | Publisher kết thúc bằng lỗi, ví dụ timeout hoặc lỗi provider. | Ghi nhận lỗi, đánh dấu kết quả chưa hoàn tất và gửi trạng thái lỗi phù hợp nếu kết nối còn hoạt động. |
| Cancel | Subscriber hủy đăng ký, thường do client ngắt kết nối hoặc tác vụ không còn cần kết quả. | Dừng công việc phía upstream nếu có thể, giải phóng tài nguyên và ghi nhận cancellation. |

```mermaid
stateDiagram-v2
    [*] --> Waiting
    Waiting --> Streaming: Nhận chunk đầu tiên
    Waiting --> Failed: Lỗi trước chunk đầu
    Streaming --> Streaming: Nhận thêm chunk
    Streaming --> Completed: Luồng kết thúc bình thường
    Streaming --> Failed: Timeout / provider error
    Streaming --> Cancelled: Client disconnect / cancel
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
```

Không đồng nhất `Cancelled` với `Completed`. Khi client hủy, ứng dụng không có bằng chứng rằng mô hình đã tạo xong câu trả lời. Tương tự, một stream phát được nhiều chunk rồi báo lỗi vẫn là kết quả chưa hoàn tất.

## 2. Phân biệt các loại giới hạn thời gian

Một lần gọi mô hình đi qua nhiều lớp mạng và xử lý. Mỗi lớp có thể cần một timeout riêng:

| Loại timeout | Giới hạn điều gì? | Ví dụ tình huống |
|---|---|---|
| Connect timeout | Thời gian thiết lập kết nối đến provider. | Không thể mở kết nối TCP/TLS trong thời gian cho phép. |
| Response/first-byte timeout | Thời gian chờ provider bắt đầu phản hồi sau khi gửi request. | Request đã gửi nhưng provider chưa phát dữ liệu đầu tiên. |
| Read/idle timeout | Khoảng thời gian tối đa không nhận thêm dữ liệu. | Luồng đang chạy nhưng provider hoặc mạng ngừng phát chunk quá lâu. |
| Overall deadline | Tổng thời gian cho toàn bộ lần gọi hoặc tác vụ nghiệp vụ. | Một stream vẫn phát chunk đều nhưng kéo dài quá giới hạn sản phẩm. |

Các tên gọi và cách cấu hình chính xác phụ thuộc HTTP client, provider starter, phiên bản Spring AI và nền tảng triển khai. Không nên dùng một giá trị timeout duy nhất cho tất cả lớp.

Ví dụ, connect timeout 3 giây không có nghĩa câu trả lời phải hoàn tất trong 3 giây. Nó chỉ giới hạn giai đoạn thiết lập kết nối. Tương tự, idle timeout 20 giây cho phép một stream kéo dài nhiều phút nếu cứ mỗi khoảng dưới 20 giây lại có chunk mới.

## 3. Cấu hình timeout ở tầng HTTP/provider

Timeout ở tầng HTTP client giúp giới hạn thời gian chờ kết nối và phản hồi từ provider. Tùy starter và phiên bản Spring AI, ứng dụng có thể cấu hình các thuộc tính provider hoặc cung cấp HTTP client được tùy chỉnh cho implementation tương ứng.

Khi thiết kế cấu hình, cần xác định ít nhất:

- Thời gian tối đa để thiết lập kết nối.
- Thời gian tối đa chờ phản hồi đầu tiên.
- Thời gian chờ đọc giữa các lần nhận dữ liệu, nếu HTTP client hỗ trợ.
- Giới hạn tổng thời gian request nếu client/provider hỗ trợ.
- Timeout của reverse proxy, API gateway và load balancer ở giữa client với ứng dụng.

Không sao chép tên property timeout từ một provider sang provider khác. Hãy kiểm tra tài liệu đúng starter đang sử dụng và xác nhận timeout áp dụng cho streaming response chứ không chỉ cho request không streaming. Một số cấu hình `responseTimeout` của HTTP client có thể có ý nghĩa khác nhau tùy implementation.

Ví dụ cấu hình minh họa trong `application.yml` cho các giới hạn do ứng dụng quản lý:

```yaml
app:
  ai:
    streaming:
      idle-timeout: 25s
      overall-deadline: 2m
      max-retry-attempts: 1
```

Các thuộc tính `app.ai.streaming.*` ở trên là cấu hình do ứng dụng tự định nghĩa, không phải property chuẩn của Spring AI. Chúng giúp gom chính sách thời gian của tính năng tại một nơi. Phần cấu hình provider HTTP cần được thực hiện riêng theo API và HTTP client thực tế.

## 4. Đặt idle timeout cho Flux bằng Reactor

Reactor cung cấp toán tử `timeout(Duration)` để phát lỗi `TimeoutException` nếu publisher không phát tín hiệu tiếp theo trong khoảng thời gian được chỉ định. Với `Flux`, khoảng thời gian này được áp dụng trước tín hiệu đầu tiên và giữa các tín hiệu tiếp theo. Vì vậy, nó phù hợp để phát hiện stream bị im lặng quá lâu.

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import reactor.core.publisher.Flux;

public Flux<String> streamAnswer(String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .timeout(Duration.ofSeconds(25));
}
```

Trong ví dụ, nếu không nhận chunk đầu tiên trong 25 giây hoặc giữa hai chunk có khoảng trống vượt 25 giây, publisher phát lỗi timeout. Giá trị 25 giây chỉ là minh họa; cần chọn dựa trên độ trễ provider, thời gian sinh dự kiến và yêu cầu trải nghiệm người dùng.

**Lưu ý:** `Flux.timeout(Duration)` là timeout theo khoảng im lặng, không phải tổng thời lượng tối đa. Nếu mô hình phát một chunk mỗi 10 giây, stream có thể chạy lâu hơn 25 giây mà không kích hoạt toán tử này. Muốn giới hạn tổng thời gian, cần thêm overall deadline ở tầng orchestration/HTTP client hoặc một cơ chế hủy subscription riêng có thể kiểm soát và kiểm thử.

## 5. Theo dõi complete, error và cancel

`doOnError(...)` cho phép quan sát lỗi, `doOnCancel(...)` quan sát việc subscriber hủy, còn `doFinally(...)` được gọi khi luồng kết thúc bằng complete, error hoặc cancel. Có thể dùng chúng để cập nhật metric và giải phóng tài nguyên:

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

public Flux<String> streamAnswer(String requestId, String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .timeout(Duration.ofSeconds(25))
        .doOnError(TimeoutException.class,
            error -> streamMetrics.markTimeout(requestId))
        .doOnCancel(() -> streamMetrics.markCancelled(requestId))
        .doFinally(signal -> {
            if (signal == SignalType.ON_COMPLETE) {
                streamMetrics.markCompleted(requestId);
            }
            else if (signal == SignalType.ON_ERROR) {
                streamMetrics.markFailed(requestId);
            }
            else if (signal == SignalType.CANCEL) {
                streamMetrics.markCancelled(requestId);
            }
        });
}
```

`streamMetrics` là thành phần do ứng dụng định nghĩa để ghi nhận trạng thái. Ví dụ minh họa cả `doOnCancel` và `doFinally`; trong triển khai thật nên bảo đảm thao tác ghi nhận idempotent để một lần cancel không bị đếm hai lần. Không ghi câu hỏi hoặc toàn bộ nội dung chunk vào log chỉ để đánh dấu trạng thái.

Nếu cần đổi lỗi Reactor thành exception của ứng dụng, có thể dùng `onErrorMap(...)`. Nếu dùng `onErrorResume(...)`, hãy chỉ chuyển sang phản hồi dự phòng khi sản phẩm có định nghĩa trạng thái đó. Không biến timeout thành một chuỗi trả lời bình thường như “Đã xử lý xong”.

## 6. Client disconnect và cancellation

Trong ứng dụng Spring WebFlux, khi client ngắt kết nối hoặc subscriber hủy subscription, cancellation thường được truyền ngược qua chuỗi reactive đến upstream. Điều này cho phép ứng dụng dừng việc tiêu thụ kết quả và yêu cầu nguồn dữ liệu dừng nếu implementation hỗ trợ hủy.

Ví dụ controller trả streaming response:

```java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
public class AssistantStreamController {

    private final AssistantStreamService service;

    public AssistantStreamController(AssistantStreamService service) {
        this.service = service;
    }

    @PostMapping(
        value = "/api/assistant/stream",
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    public Flux<String> stream(@RequestBody AskRequest request) {
        return service.streamAnswer(request.question());
    }
}

record AskRequest(String question) {}
```

Ví dụ dùng `POST` để không đưa câu hỏi vào query string, nơi URL có thể xuất hiện trong access log hoặc lịch sử trình duyệt. Tùy giao thức và client, có thể trả `Flux<ServerSentEvent<...>>` để biểu diễn loại sự kiện rõ ràng. Nếu dùng browser `EventSource`, cần lưu ý API này thường mở kết nối GET; client dùng `fetch` có thể đọc response stream của POST.

Khi client disconnect:

- Không tiếp tục ghi chunk vào một response đã đóng.
- Ghi nhận trạng thái cancellation và thời gian đã chạy.
- Để cancellation truyền đến provider nếu HTTP client/provider hỗ trợ.
- Giải phóng subscription, buffer và tài nguyên liên quan.
- Không ghi nhận câu trả lời là hoàn tất.

Cancellation ở tầng ứng dụng không bảo đảm provider ngừng tính phí ngay lập tức. Việc dừng generation phía nhà cung cấp phụ thuộc khả năng hủy request và trạng thái mạng. Cần quan sát usage thực tế và hành vi của provider đang dùng.

## 7. Gửi trạng thái rõ ràng cho giao diện

Nếu giao diện chỉ nhận một chuỗi chunk mà không có tín hiệu kết thúc, nó khó phân biệt câu trả lời hoàn chỉnh với nội dung bị ngắt. Một giao thức sự kiện có thể định nghĩa ba loại:

| Event | Nội dung | Ý nghĩa ở giao diện |
|---|---|---|
| `chunk` | Phần văn bản mới. | Nối vào phần đang hiển thị với trạng thái “đang tạo”. |
| `complete` | Tín hiệu kết thúc bình thường. | Đóng trạng thái đang tạo và cho phép lưu kết quả hoàn chỉnh sau kiểm tra. |
| `error` | Mã lỗi và thông báo an toàn. | Đánh dấu kết quả chưa hoàn tất, hiển thị khả năng thử lại. |

Ví dụ định nghĩa event:

```java
record AiStreamEvent(String requestId, String type, String content) {}
```

Với Server-Sent Events, có thể phát từng loại event bằng `ServerSentEvent`:

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import org.springframework.http.codec.ServerSentEvent;
import reactor.core.publisher.Flux;

Flux<ServerSentEvent<AiStreamEvent>> events(String requestId, String question) {
    Flux<ServerSentEvent<AiStreamEvent>> chunks = chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .timeout(Duration.ofSeconds(25))
        .map(text -> ServerSentEvent.builder(
                new AiStreamEvent(requestId, "chunk", text))
            .event("chunk")
            .build());

    return chunks
        .concatWith(Flux.just(ServerSentEvent.builder(
            new AiStreamEvent(requestId, "complete", ""))
            .event("complete")
            .build()))
        .onErrorResume(TimeoutException.class, error -> Flux.just(
            ServerSentEvent.builder(
                new AiStreamEvent(requestId, "error", "Luồng đã vượt thời gian chờ."))
                .event("error")
                .build()));
}
```

Đoạn mã minh họa cách biến chunk thành event và chỉ phát `complete` khi upstream kết thúc bình thường. Nếu timeout, `concatWith(...)` không phát event hoàn tất; `onErrorResume(...)` phát event lỗi thay thế. Trong triển khai thực tế, cần xử lý thêm lỗi provider khác timeout và dùng thông báo chung, không đưa exception hoặc thông tin nội bộ ra client.

Nếu client disconnect, subscription bị cancel nên không thể bảo đảm gửi được event `error` hoặc `complete`. Giao diện phải coi việc mất kết nối mà không nhận event `complete` là trạng thái chưa xác định/chưa hoàn tất.

## 8. Phân biệt idle timeout và overall deadline

Hai giới hạn này giải quyết hai vấn đề khác nhau:

- **Idle timeout:** phát hiện provider ngừng phát dữ liệu quá lâu. Dùng `Flux.timeout(Duration)` để giới hạn khoảng im lặng giữa các tín hiệu.
- **Overall deadline:** giới hạn tổng thời gian của một lần sinh, kể cả khi chunk vẫn đều đặn. Cấu hình ở tầng HTTP/provider nếu được hỗ trợ hoặc dùng bộ điều phối request có khả năng hủy subscription tại deadline.

Ví dụ, một câu trả lời có thể phát chunk đầu sau 8 giây rồi phát chunk mới mỗi 5 giây. Idle timeout 20 giây sẽ không kích hoạt, nhưng overall deadline 60 giây vẫn cần kết thúc request nếu tổng thời gian vượt một phút.

Khi đặt nhiều timeout, hãy xác định thứ tự và mục đích:

1. Connect timeout phải đủ ngắn để phát hiện kết nối không thể thiết lập.
2. First-byte/response timeout phải đủ chỗ cho độ trễ xử lý ban đầu của model.
3. Idle timeout phải cho phép khoảng ngắt hợp lý giữa các chunk.
4. Overall deadline phải phù hợp với SLA của tính năng và timeout của gateway/client.

Đừng đặt timeout ở gateway ngắn hơn giới hạn của ứng dụng nếu không có chủ đích. Nếu gateway đóng kết nối trước, ứng dụng có thể chỉ thấy cancellation trong khi người dùng nhận được một phản hồi bị cắt.

## 9. Xử lý lỗi và retry có giới hạn

Không phải lỗi nào cũng nên retry. Hãy phân loại trước:

| Tình huống | Retry? | Lưu ý |
|---|---|---|
| Lỗi mạng tạm thời trước khi nhận chunk | Có thể, với số lần giới hạn và backoff. | Kiểm tra request có an toàn để gửi lại và còn trong deadline không. |
| Rate limit | Có thể sau thời gian chờ do provider chỉ định. | Tôn trọng `Retry-After` nếu có và giới hạn tổng số lần thử. |
| Authentication/permission error | Không retry cùng credential. | Sửa cấu hình hoặc quyền trước khi thử lại. |
| Invalid request/model không hỗ trợ | Không retry nguyên request. | Sửa payload, model hoặc options. |
| Safety refusal hoặc thiếu bằng chứng | Không tự động retry để tìm câu trả lời khác. | Giữ trạng thái từ chối/không đủ thông tin theo chính sách. |
| Client cancel | Thường không retry ở backend. | Người dùng đã dừng hoặc rời tác vụ; không tiếp tục tiêu tốn tài nguyên ngoài ý muốn. |
| Lỗi sau khi đã phát chunk | Chỉ retry như một lần sinh mới nếu người dùng hoặc sản phẩm yêu cầu. | Không nối nội dung mới vào phần cũ như thể cùng một câu trả lời liên tục. |

Một lần sinh lại có thể cho kết quả khác do mô hình không tất định. Nếu đã phát một phần câu trả lời, giao diện nên đánh dấu phần đó là chưa hoàn tất. Khi retry, tạo attempt mới và thay thế hoặc tách riêng nội dung cũ; không ghép hai lần sinh vào một câu trả lời không phân biệt.

Không giả định có thể resume từ token cuối cùng. Chỉ hỗ trợ resume nếu provider và API đang dùng có cơ chế tiếp tục stream được tài liệu hóa, cùng định danh và điều kiện tương ứng. Nếu không, retry là một lần sinh mới.

## 10. Giới hạn buffer, backpressure và tài nguyên

Một subscriber chậm có thể khiến dữ liệu chờ trong các buffer hoặc tạo áp lực lên hệ thống. Cần xem xét:

- Không gom toàn bộ nội dung vào bộ nhớ nếu tính năng chỉ cần chuyển chunk đến client.
- Nếu cần lưu kết quả hoàn chỉnh, giới hạn kích thước đầu ra và chỉ commit sau khi stream hoàn tất cùng các bước xác thực.
- Không dùng hàng đợi không giới hạn giữa provider và client.
- Kiểm soát số stream đồng thời theo người dùng và toàn hệ thống.
- Áp dụng rate limit, concurrency limit và ngân sách token phù hợp.
- Khi client chậm hoặc disconnect, hủy upstream khi có thể thay vì tiếp tục sinh vô ích.

Reactor hỗ trợ backpressure thông qua Reactive Streams, nhưng khả năng provider/HTTP client dừng sinh ngay khi downstream chậm còn tùy implementation. Hãy đo số stream đang hoạt động, buffer, thời gian xử lý và lượng dữ liệu đã gửi.

## 11. Không coi partial output là kết quả nghiệp vụ

Streaming thường thích hợp để hiển thị văn bản đang sinh. Tuy nhiên, một phần nội dung chưa được kiểm tra không nên được dùng cho hành động có tác động. Ví dụ:

- Không thực hiện hoàn tiền khi chunk đầu có câu “Yêu cầu đủ điều kiện”.
- Không lưu JSON chưa hoàn chỉnh vào bảng nghiệp vụ.
- Không thực thi tool call nếu payload còn thiếu hoặc chưa qua kiểm tra quyền.
- Không đánh dấu ticket đã phân loại nếu luồng chưa kết thúc và DTO chưa được validate.

Nếu cần structured output, có thể thu thập toàn bộ nội dung stream vào một bước xử lý có giới hạn, chờ complete, parse và xác thực schema/ràng buộc nghiệp vụ rồi mới chuyển cho domain service. Với dữ liệu nhạy cảm hoặc hành động rủi ro cao, nên dùng luồng đồng bộ hoặc quy trình phê duyệt phù hợp nếu việc hiển thị từng phần gây hiểu nhầm.

## 12. Kiểm thử timeout và cancellation

Có thể kiểm tra hành vi của Reactor mà không cần gọi provider thật. Ví dụ dùng `StepVerifier` và virtual time để xác minh idle timeout:

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamTimeoutTest {

    @Test
    void emitsTimeoutWhenNoChunkArrives() {
        StepVerifier.withVirtualTime(() ->
                Flux.<String>never().timeout(Duration.ofSeconds(5)))
            .thenAwait(Duration.ofSeconds(5))
            .expectError(TimeoutException.class)
            .verify();
    }
}
```

Kiểm thử cancellation:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamCancellationTest {

    @Test
    void propagatesCancellationToUpstream() {
        AtomicBoolean cancelled = new AtomicBoolean();
        Flux<String> source = Flux.<String>never()
            .doOnCancel(() -> cancelled.set(true));

        StepVerifier.create(source)
            .thenCancel()
            .verify();

        assertThat(cancelled).isTrue();
    }
}
```

Hai test này kiểm tra hành vi Reactor ở mức unit. Cần thêm integration test với HTTP client/provider giả lập hoặc môi trường thử nghiệm để kiểm tra connect timeout, first-byte timeout, read timeout, provider ngắt kết nối sau vài chunk và việc client disconnect được truyền đến upstream. Không cần dùng API key production cho unit test.

## 13. Quan sát streaming trong môi trường chạy

Mỗi lần streaming nên có một request ID và attempt ID để liên kết log, metric và trace. Những chỉ số hữu ích gồm:

- Thời gian từ lúc nhận request đến chunk đầu tiên (*time to first token/chunk*).
- Tổng thời gian đến khi complete.
- Khoảng im lặng dài nhất giữa các chunk.
- Số chunk và số byte đã phát.
- Tỷ lệ complete, timeout, provider error và cancellation.
- Số stream đồng thời và số stream bị giới hạn.
- Token usage và chi phí nếu provider trả metadata cuối.
- Số lần retry, lý do retry và attempt kết thúc cuối cùng.

Không dùng question, user ID hoặc nội dung chunk làm metric label vì cardinality cao và nguy cơ lộ dữ liệu. Ghi log mã trạng thái và metadata tối thiểu; che nội dung nhạy cảm và credential. Với stream bị cancel, usage cuối có thể không có, nên ghi nhận là chưa xác định thay vì mặc định bằng 0.

Khi điều tra sự cố, hãy đối chiếu log của ứng dụng với timeout ở gateway, HTTP client và provider. Một stream có thể bị cắt bởi proxy dù provider vẫn đang sinh, hoặc provider có thể đóng kết nối trước khi ứng dụng hết thời gian chờ. Correlation ID giúp nối các quan sát giữa các lớp.

## 14. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Stream không phát chunk đầu tiên | Provider xử lý lâu, mạng chậm hoặc response timeout quá ngắn. | Đo time to first chunk và cấu hình timeout đúng tầng. |
| Stream dừng giữa câu | Idle timeout, provider/network error hoặc client disconnect. | Phân biệt error với cancel, đánh dấu nội dung partial và ghi nhận trạng thái. |
| `timeout(Duration)` không giới hạn tổng thời gian | Publisher vẫn phát chunk trước khi hết mỗi khoảng timeout. | Đặt overall deadline riêng ở tầng orchestration/HTTP client. |
| Client đóng kết nối nhưng model tiếp tục chạy | Cancellation không truyền được đến provider hoặc upstream. | Kiểm tra hỗ trợ cancel của HTTP client/provider và theo dõi tài nguyên. |
| Giao diện hiển thị “hoàn tất” dù luồng bị lỗi | Ứng dụng không có event complete/error rõ ràng. | Phát trạng thái riêng và chỉ complete khi upstream hoàn tất bình thường. |
| Retry làm nội dung lặp hoặc mâu thuẫn | Nối stream mới vào phần partial của lần trước. | Tách attempt, xóa/đánh dấu nội dung cũ và bắt đầu câu trả lời mới. |
| Chi phí tăng sau khi người dùng rời trang | Upstream tiếp tục sinh sau khi downstream cancel. | Truyền cancellation và kiểm tra cơ chế hủy request provider. |
| Test timeout chạy chậm hoặc thiếu ổn định | Dùng thời gian thực thay vì virtual time cho logic Reactor. | Dùng `StepVerifier.withVirtualTime` cho unit test phù hợp. |

## 15. Checklist vận hành streaming

- [ ] Đã phân biệt connect, first-byte/response, idle và overall timeout.
- [ ] HTTP/provider timeout được cấu hình theo đúng starter và client đang dùng.
- [ ] `Flux.timeout(Duration)` được hiểu là giới hạn khoảng im lặng giữa các tín hiệu.
- [ ] Overall deadline được kiểm soát riêng và có thể hủy subscription.
- [ ] Complete, error và cancel được ghi nhận thành các trạng thái khác nhau.
- [ ] Client disconnect truyền cancellation đến upstream khi implementation hỗ trợ.
- [ ] Giao diện chỉ đánh dấu hoàn tất khi nhận trạng thái complete.
- [ ] Partial output không được lưu hoặc thực thi như kết quả đã xác thực.
- [ ] Retry có giới hạn và tạo attempt mới; không nối hai lần sinh khác nhau.
- [ ] Buffer, concurrency và rate limit được kiểm soát.
- [ ] Có unit test cho timeout/cancel và integration test cho provider/network failure.
- [ ] Log, metric và trace không làm lộ nội dung nhạy cảm.

Giới hạn thời gian và xử lý cancellation đúng cách giúp tính năng streaming của Spring AI phản hồi nhanh mà vẫn kiểm soát được tài nguyên và trạng thái kết quả. Khi ứng dụng phân biệt timeout theo từng tầng, theo dõi complete/error/cancel và chỉ công nhận nội dung sau khi luồng kết thúc hợp lệ, người dùng sẽ nhận được trạng thái rõ ràng hơn khi quá trình sinh bị gián đoạn.
