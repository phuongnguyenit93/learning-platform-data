# Tích hợp HTTP theo luồng và hợp đồng sự kiện

Khi ứng dụng Spring Boot cần trả kết quả AI dần dần, HTTP streaming giúp server gửi từng phần nội dung về client mà không phải đợi mô hình sinh xong toàn bộ câu trả lời. Tuy nhiên, truyền dữ liệu theo luồng chỉ giải quyết cách vận chuyển. Ứng dụng vẫn cần một **hợp đồng sự kiện** để client biết phần nào là nội dung, phần nào báo bắt đầu, hoàn tất hoặc lỗi, và làm thế nào để xử lý thứ tự, hủy kết nối hay kết nối lại.

Trong Spring AI, API streaming của ChatClient thường trả về Reactor Flux. Ứng dụng có thể chuyển các phần nội dung thành Server-Sent Events (SSE), NDJSON hoặc luồng văn bản thuần. Bài này tập trung vào SSE cho luồng một chiều từ server đến client, đồng thời so sánh các định dạng khác và trình bày những quyết định cần có để API hoạt động ổn định trong môi trường thực tế.

## 1. HTTP streaming khác gì response thông thường?

Với response thông thường, server đợi xử lý xong rồi trả một body hoàn chỉnh. Với streaming, server bắt đầu gửi body khi vẫn còn dữ liệu đang được tạo hoặc xử lý.

| Response thông thường | HTTP streaming |
|---|---|
| Trả một JSON object hoàn chỉnh | Trả nhiều phần dữ liệu theo thời gian |
| Client thường parse sau khi body hoàn tất | Client xử lý từng event/chunk khi nhận được |
| Đơn giản cho request/response ngắn | Phù hợp AI generation dài, log hoặc tiến trình |
| Không thể hiển thị phần đầu trước khi hoàn tất | Có thể hiển thị nội dung ngay khi chunk đầu đến |

Streaming không có nghĩa mỗi chunk tương ứng một token. Adapter, HTTP server, proxy hoặc mạng có thể gom nhiều token thành một chunk hoặc chia một phần nội dung thành nhiều chunk. Vì vậy, hợp đồng nên mô tả chunk là một **đoạn nội dung**, không hứa hẹn đó là một token.

## 2. Chọn định dạng truyền theo luồng

Ba lựa chọn thường gặp:

| Định dạng | Content-Type | Đặc điểm | Khi phù hợp |
|---|---|---|---|
| Server-Sent Events | text/event-stream | Có event name, ID, data và cơ chế reconnect phía client | Server đẩy nội dung một chiều tới trình duyệt |
| NDJSON | application/x-ndjson | Mỗi dòng là một JSON object độc lập | Client cần parse event JSON trên nhiều loại ứng dụng |
| Raw text stream | text/plain hoặc text/plain;charset=UTF-8 | Chỉ truyền các đoạn văn bản nối tiếp | Giao diện chỉ cần hiển thị text và không cần event lifecycle |

SSE phù hợp với nhiều ứng dụng chat vì trình duyệt có sẵn EventSource và định dạng có các trường điều khiển. NDJSON linh hoạt với client native hoặc service-to-service. Raw text đơn giản nhất nhưng khó biểu diễn rõ trạng thái bắt đầu, lỗi, kết thúc hoặc metadata.

Không nên chọn định dạng chỉ vì nó dễ serialize. Hãy chọn theo khả năng client, nhu cầu reconnect, event lifecycle và cách xử lý lỗi.

## 3. Thiết kế hợp đồng sự kiện trước khi viết controller

Một stream AI thường cần ít nhất bốn loại sự kiện:

- **start:** server chấp nhận request và bắt đầu stream; có thể chứa request ID và metadata không nhạy cảm.
- **delta:** một đoạn nội dung mới; client nối đoạn này vào phần hiển thị.
- **done:** model stream hoàn tất bình thường; đây là trạng thái kết thúc thành công.
- **failure:** stream thất bại sau khi HTTP response đã bắt đầu; payload có type là failure, chứa mã lỗi ổn định và thông điệp an toàn. Tên event failure tránh nhầm với event error dành cho lỗi kết nối của EventSource.

Có thể bổ sung event như usage, citation, tool_status hoặc heartbeat khi use case cần. Không nên tạo nhiều loại event trùng ý nghĩa.

Ví dụ cấu trúc dữ liệu chung:

~~~java
public record AiStreamEvent(
    String requestId,
    long sequence,
    String type,
    String delta,
    String code,
    String message
) {
}
~~~

Các trường có ý nghĩa:

| Trường | Quy tắc |
|---|---|
| requestId | ID do server tạo cho một lần stream |
| sequence | Số thứ tự tăng dần trong cùng stream, bắt đầu từ 1 |
| type | start, delta, done hoặc failure |
| delta | Có giá trị với event delta; là phần text mới, không phải toàn bộ câu trả lời |
| code | Mã lỗi ổn định với event failure |
| message | Thông báo an toàn, không chứa stack trace hoặc dữ liệu nội bộ |

Không phải event nào cũng cần tất cả trường. Có thể dùng DTO riêng cho từng loại nếu hợp đồng lớn hơn. Điều quan trọng là client biết rõ trường nào bắt buộc, trường nào chỉ xuất hiện trong một loại event và cách xử lý khi một trường vắng mặt.

## 4. Quy tắc thứ tự và trạng thái kết thúc

Một luồng thành công có thứ tự điển hình:

~~~text
start → delta → delta → delta → done
~~~

Một luồng thất bại sau khi đã bắt đầu:

~~~text
start → delta → failure
~~~

Quy tắc đề xuất:

1. Mỗi stream chỉ có một event start.
2. sequence tăng đơn điệu và không lặp trong một stream.
3. delta chỉ chứa phần nội dung mới; client nối theo thứ tự nhận.
4. done chỉ phát khi nguồn dữ liệu hoàn tất bình thường.
5. failure là event kết thúc thay thế done; không phát done sau failure.
6. Sau event kết thúc, server đóng stream.
7. Client phải chấp nhận stream kết thúc bất ngờ do mất mạng hoặc người dùng đóng trang.

HTTP status code chỉ có thể thay đổi trước khi response được commit. Nếu lỗi xác thực hoặc request không hợp lệ xảy ra trước event đầu tiên, hãy trả HTTP 4xx/5xx phù hợp. Nếu server đã gửi event start hoặc delta, không thể đổi response thành HTTP 500 một cách đáng tin cậy; khi đó hãy gửi event failure rồi đóng stream.

## 5. SSE được đóng khung như thế nào?

SSE là định dạng văn bản UTF-8. Một event có thể gồm các dòng id, event và data, sau đó là một dòng trống để kết thúc event:

~~~text
id: req-81:1
event: start
data: {"requestId":"req-81","sequence":1,"type":"start"}

id: req-81:2
event: delta
data: {"requestId":"req-81","sequence":2,"type":"delta","delta":"Xin chào"}

id: req-81:3
event: done
data: {"requestId":"req-81","sequence":3,"type":"done"}

~~~

Mỗi event được đóng bằng dòng trống. Nội dung JSON trong data được serialize thành một dòng; nếu payload có newline, serializer sẽ escape theo JSON. Không tự ghép SSE bằng chuỗi tùy ý nếu framework đã có kiểu ServerSentEvent, vì việc escape và đóng khung rất dễ sai.

SSE hỗ trợ các trường:

- id: định danh event, được browser gửi lại qua Last-Event-ID khi tự reconnect.
- event: tên loại event.
- data: payload.
- retry: thời gian chờ reconnect tính bằng milliseconds.
- comment: dòng chú thích, thường dùng làm heartbeat.

Event ID không tự động giúp khôi phục nội dung đã mất. Muốn replay, server phải lưu event hoặc có thể tái tạo stream từ một cursor đáng tin cậy.

## 6. Tạo stream từ ChatClient

Spring AI cung cấp API fluent để nhận nội dung sinh theo luồng. Ví dụ sau lấy các đoạn text từ ChatClient:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;

@Service
public class AiTextStreamService {

    private final ChatClient chatClient;

    public AiTextStreamService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public Flux<String> streamText(String question) {
        return chatClient.prompt()
            .system("Trả lời bằng tiếng Việt, rõ ràng và ngắn gọn.")
            .user(question)
            .stream()
            .content();
    }
}
~~~

Đoạn code trả về Flux<String>. Mỗi phần tử là một đoạn nội dung do adapter phát ra. Client không nên giả định mỗi phần tử là một từ hoặc token hoàn chỉnh. Nếu cần đọc metadata, finish reason hoặc tool call, hãy dùng API streaming ở mức response phù hợp với phiên bản Spring AI/provider thay vì chỉ lấy content.

## 7. Chuyển Flux thành SSE với event contract

Một lớp điều phối có thể thêm request ID, sequence và các event lifecycle xung quanh nội dung model:

~~~java
import java.util.UUID;
import java.util.concurrent.atomic.AtomicLong;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@Service
public class AiEventStreamService {

    private final ChatClient chatClient;

    public AiEventStreamService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public Flux<ServerSentEvent<AiStreamEvent>> stream(String question) {
        return Flux.defer(() -> {
            String requestId = UUID.randomUUID().toString();
            AtomicLong sequence = new AtomicLong();

            Flux<ServerSentEvent<AiStreamEvent>> start =
                Flux.just(event(requestId, sequence, "start", null, null, null));

            Flux<ServerSentEvent<AiStreamEvent>> body = chatClient.prompt()
                .system("Trả lời bằng tiếng Việt.")
                .user(question)
                .stream()
                .content()
                .filter(chunk -> chunk != null && !chunk.isEmpty())
                .map(chunk -> event(
                    requestId, sequence, "delta", chunk, null, null))
                .concatWith(Mono.fromSupplier(() ->
                    event(requestId, sequence, "done", null, null, null)))
                .onErrorResume(error -> Flux.just(event(
                    requestId,
                    sequence,
                    "failure",
                    null,
                    "AI_STREAM_FAILED",
                    "Không thể hoàn tất câu trả lời."
                )));

            return start.concatWith(body);
        });
    }

    public Flux<AiStreamEvent> streamEvents(String question) {
        return Flux.defer(() -> {
            String requestId = UUID.randomUUID().toString();
            AtomicLong sequence = new AtomicLong();

            Flux<AiStreamEvent> start = Flux.just(new AiStreamEvent(
                requestId, sequence.incrementAndGet(), "start", null, null, null));

            Flux<AiStreamEvent> body = chatClient.prompt()
                .system("Trả lời bằng tiếng Việt.")
                .user(question)
                .stream()
                .content()
                .filter(chunk -> chunk != null && !chunk.isEmpty())
                .map(chunk -> new AiStreamEvent(
                    requestId, sequence.incrementAndGet(), "delta", chunk, null, null))
                .concatWith(Mono.fromSupplier(() -> new AiStreamEvent(
                    requestId, sequence.incrementAndGet(), "done", null, null, null)))
                .onErrorResume(error -> Flux.just(new AiStreamEvent(
                    requestId,
                    sequence.incrementAndGet(),
                    "failure",
                    null,
                    "AI_STREAM_FAILED",
                    "Không thể hoàn tất câu trả lời."
                )));

            return start.concatWith(body);
        });
    }

    private ServerSentEvent<AiStreamEvent> event(
            String requestId,
            AtomicLong sequence,
            String type,
            String delta,
            String code,
            String message) {

        long next = sequence.incrementAndGet();
        AiStreamEvent data = new AiStreamEvent(
            requestId, next, type, delta, code, message);

        return ServerSentEvent.<AiStreamEvent>builder()
            .id(requestId + ":" + next)
            .event(type)
            .data(data)
            .build();
    }
}
~~~

Các điểm cần chú ý:

- Flux.defer tạo request ID và sequence riêng cho từng subscription. Không đặt AtomicLong ở field của service singleton vì nhiều người dùng sẽ làm lẫn sequence.
- start được gửi trước khi đăng ký nhận nội dung model.
- concatWith chỉ tạo done sau khi nguồn content hoàn tất bình thường.
- onErrorResume chuyển lỗi sau khi stream bắt đầu thành event failure. Thông điệp trả về không để lộ exception gốc.
- Nếu client hủy subscription, Reactor truyền tín hiệu cancel ngược về upstream; ứng dụng cần bảo đảm provider call và tài nguyên liên quan được hủy hoặc dọn theo khả năng adapter.

Ví dụ minh họa event contract. Trong ứng dụng thực tế, cần xác thực và giới hạn question trước khi gọi service, bổ sung timeout, metrics và chính sách retry phù hợp. Không retry tự động sau khi đã phát delta nếu việc gọi lại có thể tạo một câu trả lời khác hoặc lặp nội dung.

## 8. Expose SSE endpoint trong WebFlux

Controller WebFlux có thể trả trực tiếp Flux<ServerSentEvent<T>>:

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
@RequestMapping("/api/ai")
public class AiStreamingController {

    private final AiEventStreamService streamService;

    public AiStreamingController(AiEventStreamService streamService) {
        this.streamService = streamService;
    }

    @PostMapping(
        value = "/stream",
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    public ResponseEntity<Flux<ServerSentEvent<AiStreamEvent>>> stream(
            @RequestBody StreamRequest request) {

        Flux<ServerSentEvent<AiStreamEvent>> body =
            streamService.stream(request.question());

        return ResponseEntity.ok()
            .contentType(MediaType.TEXT_EVENT_STREAM)
            .cacheControl(CacheControl.noCache())
            .header("X-Accel-Buffering", "no")
            .body(body);
    }
}
~~~

Request DTO:

~~~java
public record StreamRequest(String question) {
}
~~~

Đây là ví dụ WebFlux. Nếu ứng dụng dùng Spring MVC, có thể dùng SseEmitter hoặc cơ chế streaming mà stack servlet hỗ trợ. Không trộn các kiểu reactive và blocking tùy tiện; đặc biệt tránh chạy tác vụ blocking dài trên event-loop của WebFlux.

Header X-Accel-Buffering là gợi ý dành cho một số cấu hình Nginx, không phải header bắt buộc của SSE. Hãy cấu hình reverse proxy, ingress và gateway để không buffer response ngoài ý muốn. Không tự đặt Content-Length cho response streaming. HTTP server sẽ chọn cách truyền phù hợp với HTTP version; không cần tự đặt Transfer-Encoding: chunked.

## 9. POST hay GET cho SSE?

Native EventSource của trình duyệt chỉ hỗ trợ GET và không cho tùy ý gửi request body hoặc header Authorization. Nhưng câu hỏi AI thường cần POST vì có body JSON và có thể chứa nội dung nhạy cảm.

Có ba cách thiết kế:

| Cách | Luồng | Đánh đổi |
|---|---|---|
| GET + EventSource | Tạo stream bằng ID đã được cấp trước | Reconnect thuận tiện; không đặt prompt nhạy cảm trong query string |
| POST + fetch streaming | Gửi body/header tùy ý, đọc ReadableStream | Client phải tự parse SSE hoặc NDJSON và quản lý reconnect |
| POST tạo job + GET stream | POST tạo conversation/job, GET stream bằng opaque ID | Tách xác thực request khỏi kết nối stream; cần quản lý vòng đời job |

Không đưa prompt, token hoặc dữ liệu cá nhân vào query parameter chỉ để dùng EventSource. URL có thể xuất hiện trong browser history, proxy log, analytics hoặc referrer. Với POST streaming, dùng fetch và parser phù hợp; nếu cần reconnect, thiết kế endpoint resume dựa trên stream ID và event cursor.

## 10. Client tiêu thụ SSE

Nếu dùng GET và EventSource, browser tự parse khung SSE và dispatch event theo tên:

~~~javascript
const source = new EventSource("/api/ai/streams/stream-81", {
  withCredentials: true
});

source.addEventListener("delta", (event) => {
  const payload = JSON.parse(event.data);
  appendText(payload.delta);
});

source.addEventListener("done", () => {
  source.close();
});

source.addEventListener("failure", (event) => {
  const payload = JSON.parse(event.data);
  showStreamError(payload.message);
  source.close();
});

source.addEventListener("error", () => {
  // Đây là lỗi kết nối/reconnect của EventSource, không phải event failure của API.
  showConnectionProblem();
});
~~~

Đoạn ví dụ giả định endpoint GET đã tạo sẵn stream theo ID. Với POST + fetch, client phải đọc ReadableStream theo byte, giải mã UTF-8 dạng streaming, tách event tại dòng trống, ghép các dòng data và xử lý event name/id. Không nên giả định mỗi lần reader.read() tương ứng với một event hoàn chỉnh: một event có thể bị chia qua nhiều lần đọc hoặc nhiều event có thể nằm trong cùng một chunk mạng.

Khi xử lý delta, client nối nội dung theo sequence và có thể phát hiện event bị thiếu hoặc lặp. Khi nhận done, đánh dấu thành công. Khi nhận failure, hiển thị thông báo phù hợp và giữ phần nội dung đã nhận nếu sản phẩm cho phép. Nếu kết nối đóng mà chưa có event kết thúc, hãy hiển thị trạng thái gián đoạn thay vì coi đó là hoàn tất.

## 11. NDJSON và raw text stream

Nếu client không cần tính năng reconnect của SSE, NDJSON là một hợp đồng đơn giản:

~~~java
@PostMapping(
    value = "/stream-ndjson",
    produces = "application/x-ndjson"
)
public Flux<AiStreamEvent> streamNdjson(@RequestBody StreamRequest request) {
    return streamService.streamEvents(request.question());
}
~~~

Mỗi event được serialize thành một JSON object trên một dòng. Client cần đọc theo newline, không theo ranh giới chunk TCP. Nếu chuỗi JSON chứa newline, JSON serializer sẽ escape newline bên trong string; newline vật lý ở cấp truyền tải dùng để kết thúc record.

Raw text stream có thể trả Flux<String> với Content-Type text/plain. Cách này phù hợp nếu client chỉ nối các đoạn text. Khi cần phân biệt start, delta, done, failure, citation hoặc tool status, raw text thiếu thông tin và phải tự định nghĩa một framing khác.

Không nên thay đổi định dạng giữa chừng trong cùng một endpoint. Hãy công bố Content-Type và event schema rõ ràng để client chọn parser đúng.

## 12. Reconnect, event ID và replay

EventSource tự reconnect khi kết nối bị gián đoạn và có thể gửi header Last-Event-ID chứa ID của event cuối đã nhận. Nhưng browser không thể tự khôi phục các event server chưa lưu.

Nếu cần replay:

1. Mỗi event có ID duy nhất và tăng theo thứ tự trong một stream.
2. Server lưu event hoặc lưu đủ dữ liệu để tái tạo event từ cursor.
3. Client reconnect bằng stream ID và Last-Event-ID.
4. Server chỉ gửi event sau cursor đã xác nhận.
5. Nếu cursor quá cũ hoặc dữ liệu đã hết retention, trả trạng thái stream expired và yêu cầu tạo stream mới.

Với AI generation, replay cần cân nhắc chi phí và tính không tất định. Gọi model lại có thể tạo nội dung khác, vì vậy không thể giả vờ đó là phần tiếp nối chính xác của stream cũ. Nếu sản phẩm cần resume, hãy lưu các delta đã phát và tiếp tục phát lại từ storage; không gọi model lại để dựng lịch sử.

Nếu không triển khai replay, hãy ghi rõ kết nối lại sẽ tạo request mới hoặc stream mới. Đừng phát event ID rồi để client kỳ vọng server có thể phục hồi khi chưa có event store.

## 13. Heartbeat, timeout và buffering

Một kết nối SSE có thể im lặng trong lúc provider đang xử lý prompt hoặc chờ token đầu tiên. Một số proxy đóng kết nối idle; heartbeat giúp giữ kết nối nếu hạ tầng hỗ trợ.

Các điểm cần cấu hình:

- Gửi comment heartbeat định kỳ nếu thời gian chờ có thể dài và proxy yêu cầu.
- Đặt timeout riêng cho upload, thời gian chờ token đầu tiên và toàn bộ stream.
- Tắt buffering ở reverse proxy theo cấu hình phù hợp.
- Kiểm tra gzip/compression vì một số lớp nén có thể buffer dữ liệu trước khi flush.
- Giới hạn số stream đồng thời và thời gian sống của kết nối.
- Dọn tài nguyên khi client disconnect hoặc request timeout.

Heartbeat không phải nội dung AI và không được tính là TTFT. Nó cũng không thay thế event delta. Với HTTP/2, không nên tự đặt các hop-by-hop header như Connection; để server và proxy quản lý giao thức.

## 14. Backpressure và giới hạn bộ đệm

Reactor Flux hỗ trợ backpressure giữa các publisher/subscriber, nhưng không có nghĩa mọi provider hoặc HTTP gateway đều xử lý nhu cầu chậm giống nhau. Nếu client đọc chậm, buffer có thể tăng hoặc upstream có thể bị chậm tùy adapter.

Hãy:

- Tránh collectList hoặc buffer toàn bộ câu trả lời trước khi trả về.
- Không dùng publishOn với queue không giới hạn.
- Đặt giới hạn buffer khi cần và xác định hành vi khi vượt giới hạn.
- Theo dõi số stream đang mở, tốc độ phát và số byte chưa được tiêu thụ.
- Hủy upstream khi client disconnect nếu provider adapter hỗ trợ cancel.
- Giới hạn độ dài đầu ra và thời gian stream.

Một client chậm không nên khiến server giữ tài nguyên vô hạn. Nếu không thể duy trì backpressure xuyên suốt provider, hãy đặt ngân sách bộ nhớ và chính sách hủy rõ ràng.

## 15. Xử lý lỗi trước và sau khi response bắt đầu

Lỗi cần được xử lý ở hai giai đoạn khác nhau:

| Thời điểm | Ví dụ | Cách phản hồi |
|---|---|---|
| Trước khi commit response | JSON sai, thiếu quyền, vượt quota | HTTP 400, 401, 403 hoặc 429 theo trường hợp |
| Sau khi đã gửi event | Provider timeout, model lỗi, tool thất bại | Gửi event failure với code ổn định rồi đóng stream |
| Client disconnect | Người dùng chuyển trang hoặc đóng tab | Hủy subscription và dọn tài nguyên |
| Stream kết thúc bất thường | Mạng mất trước done/failure | Client đánh dấu interrupted và cho phép thử lại theo chính sách |

Không gửi exception message nguyên văn cho client. Có thể log exception ở server với correlation ID và trả một mã như AI_PROVIDER_TIMEOUT hoặc AI_STREAM_FAILED. Nếu stream đã phát một phần nội dung, sản phẩm cần quyết định có giữ phần đã nhận hay xóa khỏi giao diện.

Retry cần cẩn trọng: nếu đã phát delta, gọi model lại có thể tạo câu trả lời khác và làm nội dung bị lặp. Chỉ retry tự động trước khi có nội dung hoặc khi có một cơ chế resume thực sự dựa trên output đã lưu.

## 16. Bảo mật API streaming

HTTP streaming không thay đổi các yêu cầu bảo mật của API:

- Xác thực và phân quyền trước khi bắt đầu stream.
- Kiểm tra quyền truy cập conversation/stream ID ở mỗi lần resume.
- Giới hạn kích thước prompt, số stream đồng thời, thời gian và quota.
- Không đặt prompt nhạy cảm hoặc token trong URL.
- Cấu hình CORS cụ thể; không dùng wildcard cùng credential.
- Với cookie authentication, áp dụng CSRF protection phù hợp cho POST.
- Không để event payload chứa secret, stack trace hoặc dữ liệu của tenant khác.
- Không ghi toàn bộ prompt và response vào log mặc định.
- Hủy stream khi session hết hạn hoặc người dùng mất quyền nếu use case yêu cầu.

SSE là kênh truyền dữ liệu, không phải cơ chế xác thực. Event ID cũng không phải credential; stream ID khó đoán vẫn cần kiểm tra quyền ở backend.

## 17. Kiểm thử hợp đồng sự kiện

Kiểm thử nên xác nhận cả nội dung lẫn thứ tự event:

1. Stream thành công phát start, một hoặc nhiều delta rồi done.
2. Không có delta rỗng.
3. Sequence tăng đơn điệu và không dùng chung giữa hai stream.
4. Lỗi provider sau start phát failure và không phát done.
5. Client cancel làm subscription kết thúc và giải phóng tài nguyên.
6. Response có Content-Type đúng và không bị buffer bởi cấu hình thử nghiệm.
7. Payload tuân theo schema và không lộ dữ liệu nội bộ.
8. Reconnect chỉ được kiểm thử như resume nếu server thực sự lưu và replay event.

Ví dụ kiểm tra thứ tự event bằng StepVerifier:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.http.codec.ServerSentEvent;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class AiStreamContractTest {

    @Test
    void shouldEmitEventsInOrder() {
        Flux<ServerSentEvent<AiStreamEvent>> events = Flux.just(
            ServerSentEvent.<AiStreamEvent>builder()
                .event("start")
                .data(new AiStreamEvent("req-1", 1, "start", null, null, null))
                .build(),
            ServerSentEvent.<AiStreamEvent>builder()
                .event("delta")
                .data(new AiStreamEvent("req-1", 2, "delta", "Xin", null, null))
                .build(),
            ServerSentEvent.<AiStreamEvent>builder()
                .event("done")
                .data(new AiStreamEvent("req-1", 3, "done", null, null, null))
                .build()
        );

        StepVerifier.create(events)
            .assertNext(event -> assertThat(event.event()).isEqualTo("start"))
            .assertNext(event -> {
                assertThat(event.event()).isEqualTo("delta");
                assertThat(event.data().delta()).isEqualTo("Xin");
            })
            .assertNext(event -> assertThat(event.event()).isEqualTo("done"))
            .verifyComplete();
    }
}
~~~

Test này kiểm tra hợp đồng event mẫu, không gọi provider thật. Nên có thêm test service với Flux giả lập thành công, lỗi và cancel; integration test riêng kiểm tra adapter Spring AI và proxy thực tế.

## 18. Những lỗi tích hợp thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Client chỉ nhận nội dung khi model hoàn tất | Controller đã gom Flux hoặc proxy buffer | Trả Flux trực tiếp, kiểm tra flush và proxy buffering |
| JSON parse lỗi ở client | Đọc theo ranh giới network chunk thay vì event/line | Dùng SSE parser hoặc NDJSON line parser đúng chuẩn |
| Có TTFB nhưng không có text | Server gửi header/heartbeat trước content | Đo event delta đầu tiên có nội dung |
| Event bị lặp sau reconnect | Server replay sai cursor hoặc client append lại event | Dùng event ID/sequence và xử lý duplicate |
| UI báo thành công dù stream lỗi | Client coi socket close là complete | Chỉ đánh dấu thành công khi nhận event done |
| Event failure không đổi HTTP status | Response đã commit trước khi lỗi xảy ra | Dùng event failure và mã lỗi trong payload |
| Nhiều stream dùng chung sequence | Trạng thái sequence đặt ở singleton | Tạo state bên trong Flux.defer cho từng subscription |
| Client đóng trang nhưng model vẫn chạy | Cancel không truyền đến upstream hoặc adapter | Kiểm tra cancellation và cleanup của provider |

## 19. Quy trình thiết kế endpoint streaming

1. Xác định client cần SSE, NDJSON hay raw text.
2. Định nghĩa event types, schema, sequence và terminal state.
3. Chọn ranh giới HTTP: request validation trước khi mở stream.
4. Dùng ChatClient streaming để tạo Flux nội dung.
5. Chuyển Flux thành event, phát start/delta/done hoặc failure đúng thứ tự.
6. Trả đúng Content-Type và cấu hình cache/proxy phù hợp.
7. Xử lý authentication, authorization, quota, timeout và cancellation.
8. Xác định chính sách reconnect/replay; không hứa resume nếu không lưu event.
9. Kiểm thử parser client, event ordering, error, cancel và buffering.
10. Theo dõi TTFT, total duration, stream failure, số kết nối và usage.

HTTP streaming đưa nội dung AI đến client sớm hơn, nhưng chất lượng tích hợp phụ thuộc vào hợp đồng sự kiện và cách vận hành kết nối. Khi event có schema, sequence và trạng thái kết thúc rõ ràng, client có thể xử lý từng phần một cách nhất quán; backend vẫn giữ quyền kiểm soát xác thực, lỗi, timeout, cancellation và dữ liệu. Đây là nền tảng để triển khai streaming với Spring AI ổn định qua nhiều loại client và môi trường triển khai.
