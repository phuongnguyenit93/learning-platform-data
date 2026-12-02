# Xử lý lỗi giữa luồng, hủy đăng ký và mất kết nối

## 1. Mục tiêu và bối cảnh

Một trợ lý học Spring AI sử dụng `ChatClient` để phát phản hồi từng phần cho trình duyệt. Người dùng thấy:

~~~text
[00:00] "Để cấu hình ChatMemory,"
[00:01] " trước hết hãy tạo..."
[00:02] Kết nối mạng bị mất.
~~~

Trình duyệt đã hiển thị hai đoạn, nhưng mô hình chưa tạo xong câu trả lời. Trong tình huống này, ứng dụng phải xử lý đúng **ba vấn đề khác nhau**:

1. **Luồng dữ liệu:** HTTP/SSE đã gửi những gì; client có còn nhận tiếp được không?
2. **Luồng phản ứng:** `Flux` kết thúc thành công, thất bại hay bị hủy đăng ký (`cancel`)?
3. **Bộ nhớ hội thoại:** `ChatMemory`, `ChatMemoryRepository` hoặc Vector Store đã ghi gì; có an toàn để tiếp tục ở lượt sau không?

Không được đánh đồng “đã phát vài token”, “đã gửi xong câu trả lời”, “đã ghi bộ nhớ” và “client đã nhận đầy đủ”. Chúng là các mốc khác nhau.

Bài thuộc chương **Streaming** của module **SPRING_AI_MEMORY_ADVISORS**: sử dụng `ChatMemory`, `ChatMemoryRepository` và Advisor với `ChatClient` để quản lý ngữ cảnh, đồng thời cân nhắc chi phí, quyền riêng tư, giới hạn cửa sổ, bộ nhớ ngữ nghĩa và tính nhất quán.

Sau bài học, bạn có thể:

- Phân biệt tín hiệu `onComplete`, `onError` và `cancel` trong Reactor.
- Trả `Flux<String>` từ `ChatClient.stream().content()` qua HTTP streaming hoặc SSE.
- Quan sát lỗi, hủy đăng ký và việc mất kết nối bằng `doOnError`, `doOnCancel`, `doFinally`.
- Xác định chính sách đối với thông điệp assistant **chưa hoàn tất**, tránh lưu nhầm như câu trả lời đầy đủ.
- Xử lý lỗi **trước khi** và **sau khi** HTTP response bắt đầu được gửi.
- Thiết kế retry, reconnect, idempotency và đồng bộ theo `conversationId` mà không tạo lượt chat trùng.
- Kiểm thử bằng nguồn `Flux` giả lập, không cần gọi LLM hoặc chờ mất mạng thật.

> **Phạm vi phiên bản:** Ví dụ chính sử dụng `ChatClient`, `MessageChatMemoryAdvisor` và `MessageWindowChatMemory` ở Spring AI 1.x/2.1.x; với Spring AI **2.1.0**, nhóm API Chat Memory truyền thống đã được đánh dấu *deprecated*, hướng thay thế là **Session Memory**. Quy tắc Reactor/SSE và kiểm soát quyền truy cập vẫn áp dụng cho hai kiến trúc. **Không giả định cách lưu khi stream lỗi/hủy là giống nhau ở mọi phiên bản hoặc Advisor.**

## 2. Một lần stream có các trạng thái nào?

Với Reactor, luồng không phải một phương thức trả về cả chuỗi hoàn chỉnh. `Flux<T>` phát một chuỗi các tín hiệu theo thời gian:

~~~mermaid
stateDiagram-v2
    [*] --> Prepared: Tạo publisher
    Prepared --> Subscribed: subscribe
    Subscribed --> Streaming: onNext
    Subscribed --> Completed: onComplete
    Subscribed --> Failed: onError
    Subscribed --> Cancelled: cancel
    Streaming --> Streaming: onNext
    Streaming --> Completed: onComplete
    Streaming --> Failed: onError
    Streaming --> Cancelled: cancel
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
~~~

`onNext` có thể xảy ra nhiều lần; sau `onComplete` hoặc `onError`, luồng không phát thêm phần tử. **Hủy đăng ký (`cancel`) là tín hiệu từ phía Subscriber tới nguồn, không phải một `onError` thông thường.**

| Trường hợp | Dấu hiệu Reactor | Ý nghĩa đối với người dùng | Điều cần làm |
|---|---|---|---|
| **Hoàn tất** | `onComplete` | Nguồn đã kết thúc bình thường | Xác nhận chính sách lưu, báo hoàn thành, giải phóng tài nguyên |
| **Lỗi** | `onError(Throwable)` | Nguồn không tạo hết câu trả lời | Ghi trạng thái lỗi, không coi output dở dang là câu trả lời hoàn chỉnh |
| **Client hủy** | `cancel`, có thể quan sát qua `doOnCancel`/`doFinally` | Người dùng bấm dừng, chuyển trang, hoặc downstream ngừng nhận | Ngừng công việc không còn cần thiết nếu hỗ trợ, cập nhật trạng thái cancel |
| **Mất kết nối** | Có thể được HTTP framework chuyển thành `cancel` hoặc I/O error | Client không còn nhận được stream | Theo dõi tín hiệu thực tế; không khẳng định mọi disconnect đều hiện thành một loại duy nhất |

Quan trọng: `Flux` là luồng **lười thực thi** trong cách dùng phổ biến của Reactor. Việc tạo một đối tượng `Flux` chưa bảo đảm mô hình đã được gọi; công việc bắt đầu khi có **subscription**. Một lần **subscribe lại** có thể tạo một lượt gọi mô hình mới và tác động lại vào memory.

### 2.1. Sự khác nhau giữa cancel, error và timeout

- Người dùng chủ động bấm “Dừng”: downstream thường gửi `cancel`.
- Provider/model trả lỗi sau hai chunk: nguồn phát `onError`.
- Áp dụng `timeout(Duration)` trong pipeline: ở phía sau timeout thường thấy `TimeoutException`; phần nguồn ở phía trước có thể được **cancel**. Vì vậy hai điểm quan sát trong cùng pipeline có thể ghi hai tín hiệu khác nhau.
- Gọi `take(3)` để lấy ba chunk: downstream có thể **hoàn tất bình thường** sau chunk thứ ba trong khi nguồn bị **cancel**. Do đó **`doOnComplete` của một luồng đã bị `take` rút ngắn không chứng minh mô hình đã hoàn tất**.

## 3. ChatClient streaming và mối liên hệ với Memory Advisor

Spring AI cung cấp hai đường gọi khác nhau:

~~~java
// Một kết quả hoàn chỉnh (non-streaming).
String answer = chatClient.prompt()
    .user("Giải thích ChatMemory")
    .call()
    .content();

// Phát từng mảnh văn bản (streaming).
Flux<String> chunks = chatClient.prompt()
    .user("Giải thích ChatMemory")
    .stream()
    .content();
~~~

Với streaming:

- `stream().content()` trả `Flux<String>`, phù hợp gửi dần đến client.
- `stream().chatResponse()` trả `Flux<ChatResponse>` khi cần metadata model.
- `stream().chatClientResponse()` trả `Flux<ChatClientResponse>` khi cần thêm Advisor context.
- Các chunk **không nhất thiết là từ hoàn chỉnh**, một câu hoàn chỉnh, hoặc một message đã được lưu.
- Thực thi thực tế bắt đầu khi luồng được subscribe, ví dụ do WebFlux ghi HTTP response.

### 3.1. Cấu hình MessageChatMemoryAdvisor

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryStreamConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(20)
            .build();
    }

    @Bean
    ChatClient memoryChatClient(ChatModel model, ChatMemory chatMemory) {
        return ChatClient.builder(model)
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build()
            )
            .build();
    }
}
~~~

`repository` là bean đã cấu hình từ Spring AI/Spring Boot, chẳng hạn RAM cho demo hoặc JDBC cho lưu bền vững. Đăng ký Advisor vào ChatClient **một lần**, không tạo một bộ nhớ RAM mới cho từng HTTP request.

### 3.2. Stream theo conversation ID

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import reactor.core.publisher.Flux;

String conversationId = "student-17:lesson-005";

Flux<String> chunks = chatClient.prompt()
    .user("Giải thích MessageWindowChatMemory")
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId
    ))
    .stream()
    .content();
~~~

`ChatMemory.CONVERSATION_ID` được đặt trong **Advisor context**, không phải biến trong user prompt. Một request mới cần truyền lại đúng ID để truy xuất cùng hội thoại. Ở Spring AI 2.1.x, có thể dùng `MemoryAdvisor.CONVERSATION_ID` (cùng giá trị key); cách đặt ID vào builder theo các ví dụ cũ không còn là hướng sử dụng hiện hành.

**ID chỉ định nơi lưu; nó không phải quyền truy cập.** Phải kiểm tra người dùng/tenant có quyền tiếp tục cuộc trò chuyện trước khi subscription được phép đi qua Advisor.

## 4. Lỗi giữa luồng làm thay đổi dữ liệu ChatMemory ra sao?

Trong luồng trả lời bình thường, Memory Advisor đọc lịch sử rồi xử lý cập nhật thông điệp user/assistant. Nhưng **một luồng stream kết thúc không bình thường có thể đi qua những phần logic khác với một lần gọi `call()` hoàn chỉnh**.

Với `BaseAdvisor` ở Spring AI 2.1.x, tài liệu mô tả:

- `before(...)` chạy trước khi gọi phần tiếp theo trong Advisor chain.
- Với streaming, `after(...)` được chạy trên chunk mang **finish reason**, thường là chunk cuối.
- Các chunk khác đi qua chain mà không gọi `after(...)`.

Bởi vậy, nếu không có chunk hoàn tất vì lỗi/cancel, **không được giả định** rằng bước ghi assistant cuối cùng đã chạy như trường hợp thành công. Mặt khác, việc ghi **user message** hoặc dữ liệu trung gian có thể đã xảy ra trước thời điểm stream hỏng; bạn cũng **không được giả định** toàn bộ lần gọi tự rollback.

| Kịch bản | Memory có thể ở trạng thái nào? | Cách kiểm chứng |
|---|---|---|
| Luồng thành công | Thông thường có user và assistant cuối | Đọc `chatMemory.get(id)` hoặc repository |
| Lỗi trước chunk đầu | Có thể chưa có output, nhưng logic trước model có thể đã chạy | Kiểm tra dữ liệu sau lỗi và mã Advisor phiên bản dùng |
| Lỗi sau một số chunk | Có thể lưu user nhưng chưa có assistant hoàn chỉnh; các chi tiết phụ thuộc implementation | Đọc lại memory, kiểm tra finish reason và log |
| Cancel ngay sau subscription | Có thể chưa gọi model, hoặc đã có ghi trước model | Kiểm tra thời điểm onSubscribe/cancel và memory |
| Cancel sau khi provider đã hoàn tất nhưng client chưa nhận hết | Provider, Advisor, HTTP có thể có trạng thái hoàn tất khác nhau | Dùng event/turn ID và trạng thái riêng để đối chiếu |

**Quy tắc thiết kế:** nên có trạng thái nghiệp vụ **riêng** cho lượt sinh câu trả lời, thay vì suy ra rằng tồn tại `AssistantMessage` đồng nghĩa người dùng đã xem đầy đủ nó.

### 4.1. Không tự ghi từng chunk thành AssistantMessage hoàn chỉnh

Một mẫu nguy hiểm:

~~~java
// KHÔNG NÊN: mỗi chunk bị xem như một câu trả lời assistant riêng.
return chatClient.prompt()
    .user(question)
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
    .stream()
    .content()
    .doOnNext(chunk ->
        chatMemory.add(id, List.of(new AssistantMessage(chunk)))
    );
~~~

Mẫu này tạo nhiều message nhỏ, làm méo ranh giới lượt, có thể đẩy `MessageWindowChatMemory` tới eviction sớm và tạo nội dung dở dang được coi như lịch sử hợp lệ. Nó còn có thể **ghi trùng** với Memory Advisor vốn đã ghi reply theo cơ chế riêng.

Hãy chọn **một chủ thể chịu trách nhiệm ghi lịch sử**. Nếu dùng built-in Memory Advisor, đừng ghi lại assistant vào cùng repository một lần nữa chỉ để “chắc ăn”.

## 5. Xác định chính sách đối với phản hồi chưa hoàn tất

Trước khi viết code xử lý lỗi, ứng dụng cần quy định dữ liệu nào là nguồn sự thật.

Một phương án có kiểm soát: lưu trạng thái **mỗi lượt sinh** trong một kho nghiệp vụ riêng, độc lập với cách ChatMemory giữ context.

~~~text
generation_attempt
  attempt_id        UUID / idempotency key
  conversation_id   String
  owner_user_id     String
  status            CREATED | STREAMING | COMPLETED
                    | FAILED | CANCELLED
  started_at        Timestamp
  finished_at       Timestamp nullable
  error_code        String nullable
  partial_text      Text nullable (nếu chính sách cho phép)
  final_text        Text nullable
  model_request_id  String nullable
  version           Number
~~~

Ý nghĩa các trạng thái:

- `CREATED`: server tiếp nhận lần sinh, chưa phát token.
- `STREAMING`: nguồn bắt đầu trả chunk.
- `COMPLETED`: ứng dụng có bằng chứng luồng sinh hoàn tất theo định nghĩa của nó và đã thực hiện chính sách commit; không chỉ dựa vào UI còn mở.
- `FAILED`: lỗi model, mạng hoặc xử lý khiến không có câu trả lời hoàn chỉnh.
- `CANCELLED`: người dùng hoặc downstream yêu cầu ngừng trước khi hoàn tất.

Bảng trên là **mô hình dữ liệu do ứng dụng thiết kế**, không phải bảng được Spring AI tạo sẵn.

### Ba chính sách lưu assistant phổ biến

| Chính sách | Khi stream lỗi/cancel | Ưu điểm | Hạn chế |
|---|---|---|---|
| **Chỉ commit reply hoàn chỉnh** | Không đưa partial reply thành `AssistantMessage` bình thường | Bộ nhớ của model không chứa câu trả lời dở dang bị xem như kết luận | Cần kho riêng nếu UI muốn hiển thị phần đã nhận |
| **Lưu partial có cờ trạng thái** | Lưu nháp với `FAILED/CANCELLED`, không mặc định đưa lại vào prompt | Có thể phục hồi giao diện, hỗ trợ điều tra lỗi | Phải lọc rõ partial và có chính sách retention |
| **Lưu sự kiện theo luồng** | Ghi các event/chunk có ID và trạng thái turn | Kiểm toán và tái tạo trạng thái chi tiết | Phức tạp hơn; cần kiểm soát thứ tự/idempotency và dung lượng |

Bài học này **khuyến nghị cho demo**: giao diện có thể giữ bản nháp trong một nơi riêng, còn bộ nhớ đưa lại cho LLM chỉ dùng thông điệp đã được đánh dấu phù hợp. Nếu yêu cầu lưu đầy đủ mọi tool event và trạng thái lượt, cân nhắc kiến trúc Session Memory hoặc event log phù hợp.

### Trạng thái nghiệp vụ khác tín hiệu Reactor

`SignalType.ON_COMPLETE` ở một `Flux` chỉ chứng minh **publisher đó** hoàn tất. Nếu bạn dùng `take(n)`, `onErrorResume`, `switchIfEmpty` hoặc nối nhiều publisher, “hoàn tất” ở **bên ngoài** có thể không chứng minh rằng nguồn model đã gửi chunk cuối.

Phải định nghĩa “hoàn thành” dựa trên **luồng nguồn và điều kiện nghiệp vụ**: có reply kết thúc hợp lệ, lưu dữ liệu thành công và không có lỗi chưa xử lý. Với kiến trúc nhiều kho, việc ghi trạng thái phải có tính idempotent.

## 6. Reactor: doOnError, doOnCancel và doFinally

Các toán tử cơ bản:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

Flux<String> observed = source
    .doOnNext(chunk -> metricsCountChunk())          // quan sát onNext
    .doOnError(error -> metricsCountError())         // quan sát onError
    .doOnCancel(() -> metricsCountCancel())           // quan sát cancel
    .doFinally(signal -> metricsCountTerminal(signal)); // complete/error/cancel
~~~

`metricsCountChunk`, `metricsCountError`, `metricsCountCancel` và `metricsCountTerminal` là **các hàm minh họa do ứng dụng tự xây**; không phải API Spring AI. Chúng phải không chặn luồng phát dữ liệu nếu chạy trong callback.

Bảng đối chiếu:

| Reactor operator | Khi được gọi | Có dùng thay chính sách lưu dữ liệu không? |
|---|---|---|
| `doOnNext` | Khi có chunk | Không; không biết câu trả lời đã đủ |
| `doOnComplete` | Publisher hoàn tất bình thường | Không tự bảo đảm model/source hoàn tất nếu pipeline đã biến đổi termination |
| `doOnError` | Publisher phát lỗi | Phù hợp log/counter và chuyển trạng thái lỗi có kiểm soát |
| `doOnCancel` | Subscription bị hủy | Phù hợp quan sát yêu cầu hủy |
| `doFinally` | Sau complete, error **hoặc** cancel | Phù hợp cleanup/counter cho cả ba tình huống |
| `onErrorResume` | Biến lỗi thành publisher dự phòng | Phải cẩn thận: phía sau có thể thấy hoàn tất bình thường |
| `timeout` | Giới hạn thời gian chờ | Có thể phát lỗi timeout và cancel upstream |

**`doFinally` không phải một transaction manager.** Callback có thể chạy sau khi tín hiệu đã đi xuống downstream; không nên thực thi ghi database chặn lâu trong callback hoặc coi nó là sự bảo đảm dữ liệu đã commit.

### 6.1. Tách quan sát luồng model và luồng HTTP

~~~java
Flux<String> modelChunks = chatClient.prompt()
    .user("Giải thích Reactor")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
    .stream()
    .content()
    .doFinally(signal -> log.info("model flux end={}", signal));

Flux<String> delivered = modelChunks
    .doFinally(signal -> log.info("http-facing flux end={}", signal));
~~~

Ở đây `log` là logger SLF4J của ứng dụng. Hai điểm quan sát tách biệt về mặt **vị trí**, nên nếu bạn thêm các toán tử như `take`, `timeout` hoặc `onErrorResume` vào giữa, chúng có thể ghi các tín hiệu khác nhau.

Đừng log raw token, prompt, conversation ID hoặc exception message có dữ liệu nhạy cảm. Log tối thiểu: loại tín hiệu, mã lỗi nội bộ, thời gian, số chunk và attempt ID đã được xử lý an toàn.

## 7. Truyền streaming qua Spring WebFlux và SSE

Ví dụ HTTP endpoint dưới đây cho phép ứng dụng client nhận các đoạn văn bản theo định dạng **Server-Sent Events (SSE)**. Nó dùng `POST` để tránh đặt văn bản chat vào URL, khác với API `EventSource` của trình duyệt vốn mặc định dùng GET; với POST, client có thể dùng `fetch`/WebClient hoặc thư viện có hỗ trợ SSE qua POST.

### 7.1. Chuẩn bị dependency

Đối với ứng dụng Spring Boot có Maven dependency management tương thích:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-webflux</artifactId>
</dependency>
~~~

Ngoài phần reactive web, bạn còn cần Spring AI starter của **ChatModel có hỗ trợ streaming** và các dependency ChatMemory/Advisor đã cấu hình. Nếu sử dụng repository bền vững, cấu hình JDBC/MongoDB/Redis phù hợp thay vì cho rằng WebFlux tự cung cấp lưu trữ.

### 7.2. Controller quan sát ba loại termination

Các interface `ConversationPermission`, `StreamInput` dưới đây thuộc **ứng dụng**, không phải lớp Spring AI:

~~~java
public record StreamInput(String message) {}

public interface ConversationPermission {
    // Ném lỗi nếu Jwt không có quyền WRITE đối với conversationId.
    void requireWrite(Jwt jwt, String conversationId);
}
~~~

Trong project thực tế, đặt các public type trên trong tệp cùng tên và triển khai `ConversationPermission` bằng dữ liệu sở hữu/quyền của tenant.

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

@RestController
@RequestMapping("/api/conversations")
public class StreamController {

    private static final Logger log =
        LoggerFactory.getLogger(StreamController.class);

    private final ChatClient chatClient;
    private final ConversationPermission permission;

    public StreamController(ChatClient chatClient,
                            ConversationPermission permission) {
        this.chatClient = chatClient;
        this.permission = permission;
    }

    @PostMapping(path = "/{id}/stream",
                 produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<ServerSentEvent<String>> stream(
            @PathVariable String id,
            @RequestBody StreamInput input,
            @AuthenticationPrincipal Jwt jwt) {

        // Kiểm tra quyền trước khi subscribe vào chuỗi Advisor/model.
        // Nếu kho permission dùng JDBC blocking, chuyển việc kiểm tra
        // sang boundedElastic thay vì chặn Netty event-loop.
        return Mono.fromRunnable(() -> permission.requireWrite(jwt, id))
            .subscribeOn(Schedulers.boundedElastic())
            .thenMany(Flux.defer(() ->
                chatClient.prompt()
                    .user(input.message())
                    .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, id))
                    .stream()
                    .content()
                    .doFinally(signal ->
                        log.info("upstream stream end={}", signal))
            ))
            .map(chunk -> ServerSentEvent.<String>builder()
                .event("delta")
                .data(chunk)
                .build())
            .doOnError(error ->
                log.warn("stream failed, errorType={}",
                    error.getClass().getSimpleName()))
            .doFinally(signal ->
                log.info("response stream end={}", signal));
    }
}
~~~

**Giới hạn minh họa:** controller này cho thấy cách liên kết reactive stream và kiểm tra quyền, **không phải** hệ thống transaction/idempotency hoàn chỉnh. Khi cần bảo đảm quyền không bị thay đổi trong một lượt kéo dài, hoặc request và DELETE chạy đồng thời, phải thiết kế state/locking riêng.

Lưu ý:

- `Mono.fromRunnable(...).subscribeOn(...)` giúp đưa phép kiểm tra quyền đồng bộ sang scheduler; nếu đã có reactive repository, nên dùng API reactive thay cho JDBC blocking.
- `Flux.defer(...)` giúp mỗi lần subscribe xây luồng riêng, tránh dùng nhầm state chia sẻ.
- `doFinally(...)` quan sát cả kết thúc và cancel; nên dùng callback **nhẹ**, không ghi DB chặn luồng.
- Controller **không gọi `subscribe()` hoặc `block()`**; Spring WebFlux quản lý subscription của HTTP response.
- Với Spring Security, `@AuthenticationPrincipal Jwt` chỉ có giá trị khi ứng dụng đã cấu hình xác thực token đúng (chữ ký/issuer/audience theo yêu cầu). Client không được tự gửi userId để thay danh tính xác thực.

### 7.3. Phần client nhận dữ liệu

Một client có thể xử lý theo giao thức:

~~~text
POST /api/conversations/{id}/stream
Authorization: Bearer <access_token>
Content-Type: application/json
Accept: text/event-stream

{"message":"Tạo ví dụ Java dùng ChatMemory"}

--- SSE stream ---
event: delta
data: Để bắt đầu,

event: delta
data:  bạn cần tạo một ChatMemory...
~~~

Trong sản phẩm, nên phát thêm event **`done`** chỉ sau khi chính sách hoàn tất đã được xác minh. Trong controller tối giản phía trên, `onComplete` của HTTP flux được WebFlux đóng stream; chưa có custom `done` event hay cơ chế chứng thực đã commit.

## 8. Lỗi trước và sau khi HTTP response bắt đầu

HTTP có một giới hạn quan trọng: **sau khi response headers đã được gửi, server không thể đơn giản đổi mã trạng thái từ `200` thành `500` như khi chưa gửi byte nào**.

| Thời điểm lỗi | HTTP/SSE có thể làm gì? | Client cần hiểu gì? |
|---|---|---|
| Trước khi gửi headers/chunk đầu | Thường có thể trả HTTP 4xx/5xx qua exception handler | Request chưa bắt đầu thành công |
| Sau khi đã gửi một số event `delta` | Stream có thể kết thúc bởi lỗi/kết nối đóng; HTTP status đã gửi thường không đổi | Phản hồi chỉ là bản nháp, chưa hoàn tất |
| Sau khi source hoàn tất nhưng bước commit app thất bại | Phải có trạng thái nghiệp vụ riêng hoặc event lỗi có kiểm soát | Không suy luận từ số token đã thấy rằng đã lưu |
| Khi client đã ngắt kết nối | Không thể gửi event `error`/`done` tới client đã rời đi | Lưu trạng thái ở server để lần kết nối mới hỏi lại |

### 8.1. Khi muốn gửi một SSE error event

Nếu định nghĩa giao thức SSE của ứng dụng, có thể chuyển lỗi thành event được kiểm soát:

~~~java
Flux<ServerSentEvent<String>> events = modelChunks
    .map(chunk -> ServerSentEvent.<String>builder()
        .event("delta")
        .data(chunk)
        .build())
    .doOnError(error -> recordFailureForAttempt(error))
    .onErrorResume(error -> Flux.just(
        ServerSentEvent.<String>builder()
            .event("error")
            .data("GENERATION_FAILED")
            .build()
    ));
~~~

`recordFailureForAttempt` là hàm nghiệp vụ do ứng dụng tự định nghĩa; **không được ghi lỗi gốc hoặc stack trace lên SSE**. Event mã hóa lỗi để client biết rằng các chunk trước đó **không phải kết quả hoàn chỉnh**.

**Cảnh báo:** `onErrorResume` biến luồng thành một publisher có thể `onComplete` bình thường. Vì vậy, không được đặt code đánh dấu `COMPLETED` chỉ ở `doOnComplete` **sau** nhánh fallback. Trạng thái `FAILED` cần được ghi trước khi thay thế lỗi và phải có quy tắc không bị ghi đè bởi `onComplete` của fallback.

Một luồng **đã bị cancel** không nhất thiết chạy `onErrorResume` và client đã mất kết nối sẽ không thể nhận event error.

## 9. Hủy đăng ký khi người dùng bấm Stop

Khi UI cho phép “Dừng sinh”, client có thể hủy kết nối hoặc hủy subscription tương ứng. Trong Reactor, hủy đăng ký cho biết downstream **không còn yêu cầu tiếp tục phát dữ liệu**.

### 9.1. Không nên hiểu cancel là đã rollback

`cancel` không phải transaction rollback. Một số công việc có thể đã xảy ra:

- Request tới model/provider đã được gửi và có thể đã tiêu tốn token.
- Tool đã thực thi, email đã gửi hoặc dữ liệu đã được ghi.
- Memory Advisor đã ghi user message hoặc một phần state.
- Một số chunk đã tới client và được hiển thị.
- Một repository hoặc queue khác đã ghi log/metadata.

Vì vậy, việc UI dừng hiển thị không có nghĩa provider ngừng ngay lập tức, không tính phí hoặc có thể tự thu hồi tác động của các tool.

### 9.2. Quan sát cancel tại nguồn

~~~java
Flux<String> source = chatClient.prompt()
    .user("Giải thích Reactive Streams")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
    .stream()
    .content()
    .doOnCancel(() -> log.info("upstream cancelled"))
    .doFinally(signal ->
        log.info("upstream terminal={}", signal));
~~~

Nếu client hủy, mục tiêu là tín hiệu `cancel` được truyền lên các nguồn còn hỗ trợ hủy. Nhưng **không đảm bảo mọi provider đã hủy tác vụ từ xa ngay lập tức**; quan sát và đo thời gian giải phóng kết nối thực tế.

### 9.3. Không gọi subscribe() hai lần

~~~java
// SAI: subscription nền và subscription HTTP có thể tạo hai lần gọi model.
Flux<String> flux = chatClient.prompt()
    .user(question)
    .stream()
    .content();

flux.subscribe(token -> writeToAuditLog(token));
return flux;
~~~

Nếu vừa `subscribe()` thủ công, vừa return `Flux` cho WebFlux, bạn có thể tạo **hai subscription độc lập**: tốn phí hai lần, ghi memory hai lần, phản hồi khác nhau và khó kiểm soát cancel.

Nếu cần audit hoặc metrics, thêm toán tử vào **cùng pipeline**, hoặc đưa event vào hệ thống có idempotency rõ ràng. Tránh dùng `cache()` như một bản sửa nhanh vì nó có thể giữ toàn bộ token nhạy cảm trong RAM, làm thay đổi hành vi cancel và bộ nhớ.

## 10. Mất kết nối SSE, reconnect và giới hạn resume

Trong HTTP streaming, browser có thể mất Wi-Fi, đóng tab, refresh trang hoặc proxy cắt kết nối. Server có thể nhận được cancellation, I/O error hoặc chỉ phát hiện chậm khi gửi chunk tiếp theo.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant W as WebFlux SSE
    participant A as ChatClient + Advisor
    participant L as LLM Provider
    U->>W: POST /stream (conversationId, message)
    W->>A: Subscribe Flux
    A->>L: Streaming model request
    L-->>A: Chunk 1
    A-->>W: Delta 1
    W-->>U: Delta 1
    L-->>A: Chunk 2
    A-->>W: Delta 2
    W-->>U: Delta 2
    U-xW: Mất mạng / đóng kết nối
    W--xA: cancel hoặc lỗi I/O (tùy thời điểm)
    Note over A,L: Provider có thể chưa kịp hủy; quan sát thực tế
    U->>W: Kết nối mới + attemptId
    W-->>U: Trả trạng thái attempt, không tự chạy lại vô điều kiện
~~~

### 10.1. Reconnect không đương nhiên tiếp tục từ token cuối

`ChatClient.stream().content()` không cung cấp một giao thức chung bảo đảm **resume chính xác ở offset N** sau mất kết nối. Gửi lại cùng prompt bằng một lời gọi model khác có thể tạo câu trả lời **khác**, không thể ghép tùy ý với prefix cũ.

Nên tách hai hành động:

- **Reconnect để đọc trạng thái/bản nháp đã lưu:** client hỏi `attemptId`, server trả `STREAMING`, `COMPLETED`, `FAILED` hoặc `CANCELLED` và dữ liệu được phép truy xuất.
- **Yêu cầu sinh mới:** tạo attempt mới có idempotency key/quan hệ với request trước; áp dụng lại quyền truy cập, chống gửi trùng và chính sách memory.

Nếu muốn hỗ trợ phát lại SSE thật sự, ứng dụng phải **chủ động lưu event có thứ tự và event ID**, xác định semantics của `Last-Event-ID`, bảo đảm mỗi event chỉ được tiếp nhận một lần và xử lý việc event cũ đã bị dọn. Tính năng này không tự xuất hiện chỉ vì endpoint có `text/event-stream`.

### 10.2. Timeout, keepalive và proxy

Một stream có thể bị hủy bởi timeout của client, reverse proxy, load balancer hoặc gateway. Đối với các model sinh chậm, có thể cần **SSE heartbeat** và timeout phù hợp. Nhưng heartbeat chỉ giữ kênh truyền, không thay thế timeout cho model đang treo và cũng không xác nhận một câu trả lời hoàn chỉnh.

Quan sát riêng thời gian:

- Từ request tới chunk đầu tiên.
- Giữa hai chunk.
- Toàn bộ thời lượng model.
- Từ lúc client cancel tới lúc kết nối phía provider được giải phóng.

## 11. Retry: dễ tạo câu trả lời trùng và bộ nhớ sai

Một thói quen Reactor nguy hiểm là thêm `retry(...)` vào toàn bộ stream:

~~~java
// NGUY HIỂM: có thể subscribe lại cả chuỗi ChatClient/Advisor.
Flux<String> result = chatClient.prompt()
    .user(question)
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
    .stream()
    .content()
    .retry(1);
~~~

`retry(1)` có thể **gửi lại lời gọi model** khi stream đang phát dở, làm:

- Sinh ra một câu trả lời mới, có thể khác prefix đã gửi cho client.
- Lặp thao tác đọc/ghi `ChatMemory` và tác dụng phụ của Advisor.
- Lặp tool calls đã thực thi.
- Tăng chi phí token và khiến UI nối nhầm hai đáp án.

### Chính sách retry thực tế

| Tình huống | Khuyến nghị |
|---|---|
| Kết nối provider thất bại **trước token đầu** | Có thể cân nhắc retry có giới hạn, nếu thao tác không có side effect và có idempotency |
| Đã phát một phần `delta` tới client | Không retry “âm thầm” trong cùng stream; chuyển sang trạng thái failed/partial và cho client lựa chọn |
| Tool đã thực hiện hành động ghi dữ liệu | Không replay tùy ý; cần idempotency key của tool và kiểm tra kết quả |
| Client đã hủy | Không coi là lỗi cần tự động retry |
| Timeout không rõ model đã hoàn thành chưa | Kiểm tra trạng thái attempt và backend trước khi quyết định sinh lại |
| Retry cùng conversation ID | Serialize hoặc kiểm soát phiên bản/attempt để tránh ghi trùng lịch sử |

**Đặc biệt:** nếu sử dụng mô hình tạo nội dung không quyết định hoàn toàn, dù cùng prompt, “retry” có thể trả token khác. Không giả định kết quả là phần tiếp nối của câu đã phát trước đó.

## 12. Cạnh tranh giữa streaming, tiếp tục hội thoại và DELETE

Một cuộc trò chuyện có thể có:

- Luồng A đang sinh rất dài.
- Người dùng gửi câu hỏi B trước khi A xong.
- Người dùng đồng thời bấm xóa conversation.

Nếu A và B cùng đọc một lịch sử cũ rồi cả hai ghi qua `ChatMemoryRepository`, thứ tự message có thể đảo hoặc một cập nhật bị ghi đè. Với API truyền thống, `ChatMemoryRepository.saveAll(...)` thay thế danh sách message, nên việc ghi cùng ID từ nhiều luồng cần đặc biệt thận trọng.

Thiết kế phù hợp cho ứng dụng có nhiều instance:

1. **Serialize một lượt sinh trên một conversation ID** hoặc dùng cơ chế khóa/lease/versioning được xác minh.
2. Lưu attempt ID và trạng thái, chỉ một attempt được phép `STREAMING` nếu chính sách nghiệp vụ yêu cầu.
3. Khi bắt đầu DELETE, chuyển trạng thái hội thoại sang `DELETING` và chặn yêu cầu mới.
4. Kiểm soát các lượt đã được cấp quyền từ trước để chúng không ghi **sau** khi xóa xong.
5. Cập nhật final state bằng thao tác có điều kiện, ví dụ chỉ chuyển `STREAMING → COMPLETED` khi attempt chưa bị `CANCELLED/FAILED`.
6. Phân quyền user/tenant trước khi đọc lịch sử hoặc phát chunk; một conversation ID ngẫu nhiên không thay thế quyền sở hữu.

### Không để doFinally tự ý xóa hội thoại

~~~java
// SAI: cancel stream không có nghĩa người dùng yêu cầu xóa toàn bộ lịch sử.
.doFinally(signal -> chatMemory.clear(conversationId))
~~~

`doFinally` chạy cả khi request hoàn tất bình thường. Dùng nó để **clear memory** có thể xóa lịch sử hợp lệ và tạo race condition. Hủy generation và xóa conversation là hai hành động nghiệp vụ riêng, cần quyền và chính sách khác nhau.

## 13. Quan sát và làm sạch tài nguyên

### 13.1. Những gì nên đo

| Chỉ số | Vì sao có ích |
|---|---|
| `attempt_started` | Lượng request thực sự được subscribe |
| `first_chunk_latency` | Phát hiện model/proxy chậm |
| `chunks_emitted` và tổng số ký tự | Thấy stream bị cắt sau bao nhiêu dữ liệu, không cần log nội dung |
| `terminal_signal=ON_COMPLETE/ON_ERROR/CANCEL` | Phân biệt ba tình huống |
| `stream_duration` | Nhận biết stream treo hoặc kết thúc quá nhanh |
| `provider_error_type` | Phân loại timeout, quota, xác thực, network |
| `memory_commit_status` | Phát hiện stream hoàn tất nhưng lưu lịch sử thất bại |
| `attempt_status` | Phục vụ reconnect và báo lỗi UI |
| `prompt_tokens` / `completion_tokens` (nếu provider có) | Phân tích chi phí, kể cả request lỗi nếu có dữ liệu |
| `cancel_to_resource_release_latency` | Xem cancel có giải phóng provider connection thực tế không |

Không ghi nguyên prompt, token, nội dung tool response, bí mật hoặc toàn bộ `conversationId` vào log tập trung. Dùng mã attempt đã được bảo vệ và cách che định danh phù hợp.

### 13.2. Dọn tài nguyên khi luồng kết thúc

Với tài nguyên tạo theo mỗi subscription, các lựa chọn:

- `doFinally` cho counters, metrics hoặc cleanup nhanh, không blocking.
- `Flux.using(...)` nếu cần quản lý tài nguyên đồng bộ kiểu `AutoCloseable`.
- `Flux.usingWhen(...)` cho tài nguyên reactive cần cleanup khi complete, error và cancel bằng các nhánh thích hợp.
- Nếu phải ghi trạng thái vào database blocking, chuyển sang tác vụ có scheduler/queue riêng và kiểm soát idempotency; **không gọi JDBC blocking trên Netty event-loop**.

Đừng làm `doOnNext` mỗi token ghi DB đồng bộ. Nó có thể phá backpressure, tăng độ trễ, lộ dữ liệu và khiến việc hủy stream rất chậm.

### 13.3. Lưu partial text có giới hạn

Nếu UI cần giữ bản nháp để phục hồi, đừng dùng `StringBuilder` dùng chung cho mọi user/stream. Mỗi subscription phải có state riêng, giới hạn kích thước và thời gian lưu. Với dữ liệu dài, dùng cơ chế event storage có batch hoặc buffer giới hạn; tránh `collectList()`/`reduce()` vô giới hạn chỉ để quan sát vì có thể mất tính streaming và làm tăng RAM.

## 14. Kiểm thử không cần LLM thật

Hãy bắt đầu bằng `Flux` giả lập để phát chính xác các kết cục rồi kiểm tra trạng thái mà ứng dụng quan sát.

### 14.1. Hoàn tất bình thường

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;
import reactor.test.StepVerifier;

import java.util.concurrent.atomic.AtomicReference;

AtomicReference<SignalType> terminal = new AtomicReference<>();

Flux<String> success = Flux.just("Xin", " chào")
    .doFinally(terminal::set);

StepVerifier.create(success)
    .expectNext("Xin", " chào")
    .verifyComplete();

// terminal được đặt bởi doFinally sau khi kết thúc;
// nếu kiểm tra bất đồng bộ, chờ tín hiệu quan sát hoàn tất.
~~~

`StepVerifier` thuộc `reactor-test` (dependency dành cho test):

~~~xml
<dependency>
    <groupId>io.projectreactor</groupId>
    <artifactId>reactor-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

### 14.2. Lỗi sau khi đã có token

~~~java
Flux<String> failed = Flux.concat(
    Flux.just("Bước 1", " / Bước 2"),
    Flux.error(new IllegalStateException("provider unavailable"))
);

StepVerifier.create(failed)
    .expectNext("Bước 1", " / Bước 2")
    .expectError(IllegalStateException.class)
    .verify();
~~~

Bài kiểm thử không nên mong đợi event `done` hoặc đánh dấu attempt `COMPLETED` khi nguồn phát lỗi. Nếu adapter chuyển lỗi thành SSE event `error`, kiểm tra **mã event** và trạng thái nghiệp vụ `FAILED`, thay vì chỉ thấy HTTP 200 rồi cho là thành công.

### 14.3. Hủy sau một chunk

~~~java
Flux<String> neverEnding = Flux.concat(
    Flux.just("Đã bắt đầu"),
    Flux.never()
);

StepVerifier.create(neverEnding)
    .expectNext("Đã bắt đầu")
    .thenCancel()
    .verify();
~~~

Với nguồn có `doFinally(signal -> ...)` ở **đúng vị trí**, kỳ vọng quan sát `SignalType.CANCEL`. Khi viết test tự động, cần xử lý thời điểm callback `doFinally` có thể chạy sau khi tín hiệu được chuyển xuống downstream; đừng viết assertion có race condition.

### 14.4. Tình huống cần kiểm thử ở tầng ứng dụng

| Test | Hành vi cần xác minh |
|---|---|
| Error trước chunk đầu | Không phát `done`; trạng thái `FAILED`; không ghi nhầm assistant đầy đủ |
| Error sau hai chunk | UI đánh dấu partial; memory không coi partial là kết luận nếu dùng chính sách commit-complete |
| Hủy ngay sau subscribe | Nguồn nhận cancel nếu hỗ trợ; cleanup không chặn; không tự retry |
| Hủy sau vài chunk | Không phát thêm dữ liệu; attempt `CANCELLED` theo chính sách |
| Disconnect do proxy | Phân biệt lỗi I/O và cancel, trạng thái server có thể tra cứu |
| `take(2)` ở downstream | Upstream thấy cancel, đừng gán hoàn tất model từ completion ở downstream |
| `timeout` | Downstream báo timeout, upstream có thể nhận cancel |
| `onErrorResume` | Lỗi đã được ghi nhận trước fallback; completion của fallback không ghi đè `FAILED` |
| Hai subscriber cùng một Flux | Không tạo hai model call ngoài ý muốn |
| Retry sau partial output | Không lặp tool hoặc ghi assistant trùng |
| Hai request cùng conversationId | Thứ tự message được bảo toàn/được serialize |
| Delete khi stream đang chạy | Không có message cũ được ghi lại sau `DELETING/DELETED` |
| Đọc memory sau fail/cancel | Xác nhận chính xác những `UserMessage`/`AssistantMessage` mà phiên bản đang sử dụng lưu |
| Mất mạng và reconnect | Không tự coi request mới là “resume tại token cuối” |

### 14.5. Kiểm tra Memory Advisor bằng fake ChatModel

Trong vòng kiểm thử tích hợp, có thể dùng một `ChatModel` giả hỗ trợ streaming và repository trong RAM để tạo một publisher cố định có `onNext`, `onError` hoặc `cancel`. Gắn `MessageChatMemoryAdvisor` như production và đọc `chatMemory.get(conversationId)` sau các kịch bản.

Quan trọng là **kiểm thử hành vi thực của chính phiên bản Spring AI đang dùng**, bởi việc Advisor ghi user trước hay sau, ghi assistant khi có finish reason, cùng thứ tự Scheduler có thể thay đổi. Không tự suy ra kết quả từ ví dụ `Flux.just(...)` không có Advisor.

## 15. Chi phí, riêng tư và bộ nhớ dài hạn

**Quyền riêng tư.** Người dùng không còn xem được stream không có nghĩa nội dung đã được xóa khỏi server, provider hoặc cache. Khi lưu partial text, phải có quyền truy cập, TTL, encryption và chính sách xóa. Dữ liệu từ conversation khác không bao giờ được phép xuất hiện trong stream chỉ vì caller biết `conversationId`; kiểm tra quyền **trước subscription**.

**Chi phí.** Cancel không bảo đảm nhà cung cấp mô hình hoàn tiền hoặc lập tức dừng tạo token. Retry âm thầm sau partial output có thể nhân đôi chi phí. Nếu bổ sung RAG/Vector Store, chi phí embedding, truy vấn và lưu ký ức có thể đã phát sinh trước khi stream lỗi.

**Tính nhất quán.** Một conversation nên có quy tắc rõ khi assistant trả lời dở: có lưu user message không, có đánh dấu attempt `FAILED/CANCELLED` không, lượt sau thấy những message nào? Nếu bộ nhớ có cửa sổ `maxMessages`, các bản ghi bị eviction cũng không tự khôi phục khi retry.

**Bộ nhớ ngữ nghĩa.** Nếu dùng `VectorStoreChatMemoryAdvisor`, việc thêm Document vào Vector Store có thể diễn ra theo nhịp riêng. Cần kiểm tra nó đã lưu gì khi stream bị hủy và có chiến lược xóa/loại những mảnh partial không hợp lệ. `ChatMemory.clear(id)` của một repository **không tự xóa** Document trong Vector Store.

**Lưu trữ lâu dài.** Khi yêu cầu lịch sử đầy đủ và chính sách xử lý lượt lỗi phức tạp, **Session Memory** lưu event theo session là hướng thay thế cho ChatMemory truyền thống trên Spring AI 2.1+. Tuy nhiên, không nên coi Session Memory mặc định giải quyết mọi tình huống cancel/reconnect hay cung cấp transaction xuyên model, tool, DB và HTTP. Vẫn cần test các nhánh không hoàn tất.

## 16. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Mất mạng nhưng log chỉ ghi `onComplete` | `onErrorResume` hoặc `take` làm completion downstream khác upstream | Đặt hooks tại đúng vị trí, quan sát source termination |
| Không thấy `doOnError` khi người dùng bấm Stop | Cancel không phải onError | Dùng `doOnCancel` hoặc `doFinally` |
| SSE trả HTTP 200 dù model hỏng giữa chừng | Headers đã được gửi | Dùng error event/trạng thái attempt; không suy luận từ status 200 |
| Lượt sau thấy assistant trả lời bị cụt | Lưu partial như message hoàn chỉnh hoặc Advisor có behavior riêng | Chọn chính sách commit-complete và kiểm thử actual repository |
| Lượt sau không thấy tin nhắn user | Request bị hủy trước khi Advisor ghi; phiên bản khác | Kiểm tra lifecycle thực và lưu transcript nghiệp vụ riêng nếu cần |
| Token/chunks phát trùng | Có hai subscription, `retry` hoặc client reconnect tự gọi lại | Dùng attempt ID, cấm subscribe thủ công, idempotency |
| Cancel không ngừng tính phí ngay | Provider không giải phóng ngay hoặc request đã chạy | Giám sát latency hủy và accounting từ provider |
| Không nhận được event lỗi | Client đã disconnect hoặc upstream bị cancel | Lưu trạng thái phía server để client kiểm tra lại |
| Memory bị xóa khi stream thành công | Có `chatMemory.clear` trong `doFinally` | Chỉ xóa khi thao tác delete được cho phép |
| Netty chậm / stream đứng | JDBC blocking trong `doOnNext` hay event-loop | Dùng reactive API, scheduler hoặc hàng đợi phù hợp |
| Hai stream làm đảo thứ tự hội thoại | Cùng `conversationId` được ghi đồng thời | Serialize theo ID hoặc version check |
| Reconnect nối thêm text khác lên prefix cũ | Tưởng model tự hỗ trợ resume theo token | Phân biệt replay event và sinh mới, không ghép tùy ý |

## 17. Bài tập thực hành

### Bài A — Phân biệt ba tín hiệu

Tạo ba publisher giả lập bằng Reactor: (1) `Flux.just(...)` hoàn tất; (2) `Flux.concat(..., Flux.error(...))` lỗi sau hai chunk; (3) `Flux.concat(..., Flux.never())` rồi cancel. Đặt `doOnError`, `doOnCancel` và `doFinally`, ghi lại các callback được gọi.

**Tiêu chí đạt:** giải thích vì sao `doFinally` bao quát cả ba tình huống, còn `doOnError` không chạy cho cancel.

### Bài B — SSE với MessageChatMemoryAdvisor

Tạo `ChatClient` có `MessageWindowChatMemory` (repository RAM), gắn `MessageChatMemoryAdvisor` và endpoint `POST /api/conversations/{id}/stream`. Gửi cùng conversation ID qua hai lượt, rồi kiểm tra `chatMemory.get(id)` khi lượt đầu hoàn tất.

**Tiêu chí đạt:** client nhận được nhiều `delta`, câu hỏi tiếp theo dùng cùng ID, không có hai subscription không chủ ý.

### Bài C — Ngắt sau hai token

Thay provider bằng fake streaming model phát hai chunk rồi lỗi. Đọc memory và trạng thái attempt sau khi kết thúc. Thực hiện biến thể cancel sau hai chunk. So sánh dữ liệu còn lại trên từng phiên bản Spring AI được kiểm thử.

**Tiêu chí đạt:** không khẳng định partial text là assistant reply hoàn chỉnh; chỉ ra lúc nào cần bản nháp và trạng thái riêng.

### Bài D — Retry và idempotency

Mô phỏng mất mạng sau chunk thứ hai. Dùng `retry(1)` trên nguồn giả và đếm số subscription. Bỏ retry tự động, thay bằng quy trình tạo attempt ID, hỏi trạng thái attempt trước khi người dùng muốn sinh lại.

**Tiêu chí đạt:** giải thích tại sao retry sau partial không phải resume, và tại sao phải phòng duplicate side effect.

### Bài E — Ngắt kết nối và xóa hội thoại đồng thời

Mở stream cho conversation A, giữ stream đang chạy rồi gửi yêu cầu DELETE A. Thiết kế trạng thái `DELETING`, chặn request mới, hủy hoặc hoàn tất attempt theo chính sách, bảo đảm không ghi lại dữ liệu sau khi đã đánh dấu xóa.

**Tiêu chí đạt:** phân biệt “dừng generation” với “xóa conversation”, không dùng `doFinally` để xóa memory.

### Câu hỏi tự kiểm tra

1. Khác nhau giữa `onError` và `cancel` là gì?
2. Vì sao `doOnComplete` của một publisher sau `take(3)` không bảo đảm nguồn model hoàn tất?
3. Khi SSE đã gửi chunk đầu, vì sao không thể đơn giản đổi HTTP 200 thành HTTP 500?
4. Hủy HTTP streaming có bảo đảm provider lập tức ngừng tính token không?
5. Vì sao không ghi mỗi chunk thành một `AssistantMessage` riêng trong cùng ChatMemory?
6. `onErrorResume` có thể làm méo trạng thái `COMPLETED/FAILED` như thế nào?
7. Vì sao không nên gọi `flux.subscribe()` rồi trả `flux` cho WebFlux?
8. Gửi lại request sau disconnect có phải “resume tại token cuối” không?
9. Khi nào cần kiểm tra `ChatMemoryRepository` thực tế sau lỗi/cancel?
10. Những điểm gì phải xử lý khi DELETE xảy ra đồng thời với một stream?
11. Vì sao conversation ID không tự tạo quyền truy cập lịch sử?
12. Cần theo dõi gì để biết stream đã kết thúc bình thường và memory đã commit?

## 18. Tổng kết

Trong Spring AI streaming, **`onComplete`, `onError` và `cancel` là ba kết quả khác nhau**. Lỗi giữa luồng và mất kết nối có thể xảy ra sau khi client đã nhận một phần văn bản; do đó **phản hồi đã hiển thị không đồng nghĩa một câu trả lời hoàn chỉnh, càng không bảo đảm ChatMemory đã lưu trọn nó**.

Sử dụng `ChatClient.stream().content()`, các Reactor hooks phù hợp và SSE để phát dữ liệu; quan sát tín hiệu ở **đúng ranh giới nguồn**. Phân tách trạng thái generation attempt khỏi ChatMemory, xác định chính sách lưu partial, xử lý retry và reconnect có idempotency, serialize các lượt theo conversation ID và không ghi DB blocking trên event-loop.

Cuối cùng, kiểm tra quyền người dùng/tenant **trước khi Advisor truy xuất lịch sử**, quản lý chi phí của các request bị hủy và đánh giá nhất quán giữa ChatMemoryRepository, transcript và Vector Store. Với dự án nâng cấp lên Spring AI 2.1+, hiểu thêm **Session Memory**, nhưng vẫn phải kiểm thử từng nhánh complete/error/cancel thay vì mặc định chúng giống nhau.

### Tài liệu tham khảo

- [Spring AI 2.1.0 — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `stream().content()`, `stream().chatResponse()` và `stream().chatClientResponse()`.
- [Spring AI 2.1.0 — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `CallAdvisor`, `StreamAdvisor`, cơ chế chuỗi Advisor.
- [Spring AI — Writing an Advisor](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/advisors/custom.html): `BaseAdvisor` streaming, finish reason, Scheduler và `ChatClientMessageAggregator`.
- [Spring AI 2.1.0 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageChatMemoryAdvisor`, `ChatMemoryRepository` và hướng Session Memory.
- [Spring AI 2.1.0 — Session Memory/ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): streaming và scheduler, ghi sự kiện và giới hạn lượt.
- [Project Reactor — Flux API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html): `doOnError`, `doOnCancel`, `doFinally`, `onErrorResume` và `timeout`.
- [Reactor 3 Reference Guide](https://projectreactor.io/docs/core/release/reference/): lifecycle, cancellation, error handling và kiểm thử bằng `StepVerifier`.
- [Spring Framework — WebFlux Reference](https://docs.spring.io/spring-framework/reference/web/webflux.html): Reactive HTTP streaming và SSE.

