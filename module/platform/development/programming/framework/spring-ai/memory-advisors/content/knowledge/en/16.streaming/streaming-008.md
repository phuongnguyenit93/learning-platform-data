# Lựa chọn scheduler và kiểm soát tải khi nhiều hội thoại streaming

> **Chương:** Streaming  
> **Phạm vi:** Spring AI Memory Advisors — phối hợp luồng phản hồi của `ChatClient.stream()`, Reactive Streams/Reactor, `ChatMemory`, `ChatMemoryRepository` và Advisor trong môi trường có nhiều hội thoại hoạt động đồng thời. Trọng tâm là **đặt công việc đúng scheduler**, **giới hạn tài nguyên trước khi chấp nhận stream**, **xử lý backpressure và hủy kết nối** cùng các yêu cầu về quyền riêng tư, chi phí và tính nhất quán.

## Mục tiêu học tập

Streaming cho phép người dùng thấy nội dung phản hồi khi mô hình đang sinh token thay vì đợi toàn bộ câu trả lời. Nhưng nếu hàng trăm hội thoại cùng mở stream, hệ thống phải phục vụ nhiều kết nối lâu dài, truy cập memory, nhận dữ liệu từ nhà cung cấp mô hình, ghi history và xử lý người dùng có tốc độ đọc khác nhau.

Kết thúc bài, bạn sẽ:

1. Phân biệt **scheduler**, **concurrency limit**, **rate limit**, **queue** và **backpressure**; biết cơ chế nào giải quyết loại tải nào.
2. Chọn `Schedulers.boundedElastic()` cho tác vụ đồng bộ có thể chặn, giữ I/O reactive trên cơ chế non-blocking và dùng `Schedulers.parallel()` đúng mục đích.
3. Giải thích khác biệt `subscribeOn(...)` và `publishOn(...)` khi xử lý `Flux` từ `ChatClient.stream().content()`.
4. Xây giới hạn số stream đồng thời trên toàn hệ thống, theo tenant và theo conversation; từ chối sớm khi quá tải.
5. Thiết kế vòng đời subscription, cancellation, timeout và phát hành SSE mà không tự làm mất dữ liệu hoặc chiếm tài nguyên vô hạn.
6. Hiểu điểm cần kiểm chứng khi Memory Advisor lưu user/assistant trong luồng hoàn thành, lỗi hoặc bị hủy.
7. Đánh giá bằng phép thử tải, chỉ số p95/p99, time-to-first-token, chi phí model và ranh giới bảo mật.

**Tình huống xuyên suốt:** ứng dụng trợ lý học lập trình dùng Spring AI. Mỗi lời gọi gửi một câu hỏi theo `conversationId`, truy xuất history qua Advisor và trả câu trả lời từng phần. Khi 300 người dùng cùng hỏi, dịch vụ không được để truy vấn JDBC chặn event-loop, không được giữ hàng nghìn stream trong queue không giới hạn và không được trộn lịch sử giữa các hội thoại.

## 1. Streaming là một vòng đời dài, không chỉ một API trả về Flux

Một lời gọi thường gặp:

```java
Flux<String> content = chatClient.prompt()
    .user("Giải thích cách dùng ChatMemory trong Spring AI.")
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .stream()
    .content();
```

`content` là một publisher kiểu Reactor `Flux<String>`. Nó biểu diễn các phần nội dung khi mô hình phát sinh kết quả; không phải một `String` đã hoàn tất. Trong WebFlux, framework thường **subscribe và chuyển dữ liệu tới HTTP response**. Service không nên tự gọi `subscribe()` rồi đồng thời trả Flux ra controller, vì điều đó có thể khởi động **hai subscription** hoặc khiến vòng đời lỗi/hủy khó quản lý.

Vòng đời logic:

```mermaid
sequenceDiagram
    participant Browser as Client SSE
    participant Web as WebFlux/HTTP
    participant Advisor as Memory Advisor
    participant Repo as ChatMemoryRepository
    participant LLM as ChatModel/Provider

    Browser->>Web: Mở request streaming
    Web->>Web: Kiểm tra quyền + admission control
    Web->>Advisor: Subscribe Flux
    Advisor->>Repo: Đọc history nếu cần
    Advisor->>LLM: Yêu cầu chat có context
    loop Khi có chunk
        LLM-->>Advisor: Chunk nội dung
        Advisor-->>Web: Chunk
        Web-->>Browser: SSE data
    end
    LLM-->>Advisor: Hoàn thành hoặc lỗi/hủy
    Advisor->>Repo: Cập nhật memory theo hành vi Advisor
    Web->>Web: Giải phóng permit và resource
```

Sơ đồ là khái niệm. Một Advisor có thể ghi message ở thời điểm khác, ghi sau khi gom hết stream hoặc xử lý hủy theo cách riêng. **Không kết luận memory chắc chắn đã commit chỉ vì trình duyệt nhận được chunk cuối.** Phải kiểm tra trên phiên bản Spring AI, Advisor và repository thực tế.

### 1.1. Ba mức “đã hoàn tất”

| Mức | Dấu hiệu | Chưa bảo đảm |
| --- | --- | --- |
| Model đã sinh một số chunk | Người dùng nhìn thấy văn bản đang chạy | Response hoàn chỉnh, memory đã lưu |
| Publisher `Flux` hoàn thành | Luồng báo tín hiệu complete | Transaction lưu history, log nghiệp vụ hoặc bước downstream đều thành công |
| Lượt nghiệp vụ đã commit | Có trạng thái hoàn tất và dữ liệu đọc lại đúng | Các hệ thống ngoài khác (tool, vector, media) cũng nhất quán nếu không kiểm tra |

Ứng dụng cần định nghĩa rõ trạng thái **đã gửi cho client**, **đã có assistant response hoàn chỉnh**, **đã ghi bộ nhớ** và **đã commit nghiệp vụ**. Chúng có thể xảy ra tại những thời điểm khác nhau.

## 2. Scheduler không phải giới hạn tải

Trong Reactor, scheduler quyết định **nơi** các đoạn xử lý được thực thi. Nó không tự trả lời câu hỏi **có bao nhiêu request được phép chạy cùng lúc**.

| Khái niệm | Giải quyết câu hỏi | Ví dụ |
| --- | --- | --- |
| **Scheduler** | Tác vụ này chạy trên thread/pool nào? | `boundedElastic()` cho lời gọi JDBC đồng bộ |
| **Concurrency limit / bulkhead** | Có bao nhiêu stream cùng sử dụng tài nguyên? | Tối đa 150 stream đang hoạt động trên instance |
| **Rate limit** | Có bao nhiêu yêu cầu mới được chấp nhận theo thời gian? | 10 lượt/phút/người dùng |
| **Queue** | Khi hết chỗ, request được chờ ở đâu và tối đa bao lâu? | Hàng đợi tối đa 30 request, hết hạn sau 5 giây |
| **Backpressure** | Bên tiêu thụ yêu cầu/bộ đệm nhận dữ liệu ở tốc độ nào? | Subscriber yêu cầu thêm phần tử qua Reactive Streams |
| **Timeout/deadline** | Một tác vụ có thể giữ resource bao lâu? | Deadline cho toàn bộ lượt, idle timeout giữa các chunk |
| **Idempotency** | Retry có tạo thêm cùng lượt hoặc gọi tool hai lần không? | `turnId` và trạng thái đã xử lý |

Một hệ thống có thể dùng `Schedulers.boundedElastic()` đúng cách mà vẫn sập vì mở quá nhiều kết nối, gọi model vượt quota, hoặc để queue request phình ra. Ngược lại, giới hạn 100 stream không sửa được việc một đoạn code gọi JDBC blocking trên event-loop.

**Nguyên tắc:** scheduler là **cơ chế thực thi**; admission control và quota là **chính sách sức chứa**; backpressure là **cơ chế điều tiết luồng dữ liệu**. Cần phối hợp, không thay thế lẫn nhau.

## 3. Chọn Reactor Scheduler theo tính chất công việc

| Nơi thực thi | Phù hợp | Tránh sử dụng để |
| --- | --- | --- |
| Event-loop do WebFlux/Reactor Netty quản lý | I/O reactive không chặn, điều phối callback nhanh | Chạy JDBC/JPA đồng bộ, `Thread.sleep`, đọc file chặn lâu, tính toán CPU nặng |
| `Schedulers.boundedElastic()` | Bao các tác vụ blocking không có API reactive: JDBC, JPA, file I/O đồng bộ, SDK blocking | Coi như hàng đợi vô hạn hoặc nâng không giới hạn số stream được chấp nhận |
| `Schedulers.parallel()` | Xử lý CPU-bound ngắn có thể chạy song song; biến đổi dữ liệu không blocking | Đưa truy vấn database đồng bộ, network blocking hoặc công việc chờ dài |
| `Schedulers.single()` | Công việc rất nhỏ cần một luồng tuần tự trong phạm vi xác định | Tuần tự hóa mọi hội thoại toàn hệ thống hoặc làm nơi chạy I/O blocking |
| Scheduler chuyên biệt từ executor | Phân lập một nhóm tác vụ blocking có quota/metric riêng | Tạo thread pool mới cho từng request rồi bỏ quên shutdown |

`boundedElastic()` có giới hạn tài nguyên và hàng đợi theo cấu hình Reactor, **không phải vô hạn**. Khi tốc độ tác vụ blocking vào cao hơn tốc độ hoàn thành, vẫn có thể tích tụ hàng đợi và tăng độ trễ. Một số phiên bản Reactor/JDK hỗ trợ thực thi bounded-elastic trên virtual threads khi cấu hình phù hợp, nhưng virtual thread không loại bỏ giới hạn connection pool, quota model hay tải database.

### 3.1. Đọc/ghi ChatMemoryRepository có thể là blocking

Một `ChatMemoryRepository` dùng JDBC/JPA thường làm I/O đồng bộ. Nếu một Advisor gọi repository trong quá trình dựng streaming request, đoạn code ấy **có thể chặn thread đang subscribe**.

Với backend khác, thao tác cũng có thể đồng bộ hoặc reactive tùy adapter. Không suy từ tên “NoSQL” hay “VectorStore” rằng tất cả lời gọi là non-blocking.

Cần xác định **điểm blocking thực sự** bằng tracing/test và đặt scheduler đúng ranh giới. Chỉ offload một bước xác thực ở controller không tự bảo đảm logic đọc/ghi repository nằm bên trong Advisor cũng đã được offload.

### 3.2. Không đưa mọi thứ vào parallel()

Một bước tạo embedding, mã hóa hoặc tính toán nặng có thể tiêu thụ CPU. Tuy nhiên, `Schedulers.parallel()` không phù hợp khi công việc chủ yếu **chờ** JDBC hoặc một SDK HTTP blocking. Chặn các thread parallel có thể khiến các pipeline reactive khác đói tài nguyên.

Đồng thời, phản hồi streaming của model provider thường là I/O bất đồng bộ. Nếu không có tác vụ blocking/CPU-bound bổ sung, đừng thay scheduler theo thói quen: thêm chuyển thread có thể chỉ tăng overhead mà không cải thiện throughput.

## 4. subscribeOn và publishOn: vị trí tác động khác nhau

Hai operator thường gặp:

```java
Mono.fromCallable(() -> legacyRepository.load(conversationId))
    .subscribeOn(Schedulers.boundedElastic());
```

`subscribeOn(...)` tác động đến **subscription và phần nguồn phía upstream** của chuỗi phản ứng; mẫu trên hữu ích để chạy một lời gọi blocking trong pool phù hợp thay vì trên event-loop.

Ngược lại:

```java
chatClient.prompt()
    .user(question)
    .stream()
    .content()
    .publishOn(Schedulers.parallel())
    .map(this::cheapCpuTransform);
```

`publishOn(...)` chuyển **các tín hiệu xử lý phía downstream** sau vị trí operator sang scheduler được chọn. Nó không mặc nhiên chuyển lời gọi chặn mà Advisor/repository đã thực hiện **upstream** sang pool đó.

### 4.1. Sơ đồ dòng thực thi

```mermaid
flowchart LR
    A["Publisher nguồn / subscribe"] --> B["Memory / model upstream"]
    B --> P["publishOn(parallel)"]
    P --> C["map: CPU transform"]
    C --> D["Subscriber SSE"]
    E["subscribeOn(boundedElastic)"] -. "Đổi ngữ cảnh subscribe nguồn" .-> A
```

**Đừng dùng `publishOn(boundedElastic())` ở cuối stream để “chữa” một truy vấn JDBC đã xảy ra trước đó.** Cần xác định nơi thư viện thực sự gọi repository, có thể là khi subscribe hoặc trong callback xử lý ở các bước khác.

### 4.2. Thói quen nguy hiểm: block() trong xử lý reactive

```java
// SAI: có thể chặn event-loop và gây lỗi/giảm throughput.
String answer = chatClient.prompt()
    .user(question)
    .stream()
    .content()
    .collectList()
    .block()
    .toString();
```

Đoạn này không còn streaming về phía client và có thể chiếm thread lâu. Trong WebFlux, để framework subscribe vào `Flux`; nếu phải tích hợp SDK blocking, đóng gói phần đó thành một tác vụ trên scheduler chuyên dụng và có quota thay vì gọi `block()` trong reactive chain.

**Lưu ý:** thay `block()` bằng `subscribe()` thủ công trong controller cũng không phải cách sửa. Nó làm vòng đời HTTP bị tách khỏi công việc thực và có thể tạo subscription không được hủy khi client ngắt kết nối.

## 5. Ví dụ Spring AI + WebFlux với bộ nhớ hội thoại

Một cấu hình đơn giản về mặt ý tưởng:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class StreamingMemoryConfig {
    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(12)
            .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build()
            )
            .build();
    }
}
```

Đoạn mã trên giả định dự án đã cấu hình `ChatModel` và một bean `ChatMemoryRepository` đúng phiên bản. Một số phiên bản Spring AI có cách tổ chức API Advisor khác; không giả định một ví dụ từ bản này tương thích mọi bản. Cũng cần kiểm tra Advisor đã chọn **có hỗ trợ streaming** và cơ chế lưu history khi stream hoàn tất hoặc bị hủy.

### 5.1. Service: offload riêng bước xác thực đồng bộ

Ví dụ ứng dụng sử dụng một registry dựa trên JDBC/JPA đồng bộ để xác minh quyền hội thoại:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

@Service
class StreamingChatService {
    private final ChatClient client;
    private final ConversationAccess access;

    StreamingChatService(ChatClient client, ConversationAccess access) {
        this.client = client;
        this.access = access;
    }

    Flux<String> stream(String authenticatedUserId,
                        String conversationId,
                        String question) {
        return Mono.fromCallable(() -> {
                // Giả định implementation này gọi JDBC/JPA blocking.
                access.requireWritableByOwner(
                    authenticatedUserId, conversationId);
                return conversationId;
            })
            .subscribeOn(Schedulers.boundedElastic())
            .flatMapMany(verifiedId ->
                client.prompt()
                    .user(question)
                    .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, verifiedId))
                    .stream()
                    .content()
            );
    }
}

// Contract nghiệp vụ do ứng dụng định nghĩa, không thuộc Spring AI.
interface ConversationAccess {
    void requireWritableByOwner(String userId, String conversationId);
}
```

Ở đây, `Mono.fromCallable(...)` là nơi chứa thao tác kiểm tra quyền đồng bộ. `subscribeOn(boundedElastic)` offload phần đó. Phần `flatMapMany(...)` tiếp tục với Flux streaming.

**Giới hạn của ví dụ:** nó **không tự offload mọi I/O blocking nằm trong Advisor hoặc ChatMemoryRepository**. Phải kiểm tra đoạn memory read/write thực tế theo version. Nếu repository dùng JDBC đồng bộ ở một điểm bên trong pipeline streaming, thiết kế adapter/Advisor hoặc ranh giới scheduling phù hợp để thao tác đó không chặn event-loop.

`authenticatedUserId` phải đến từ danh tính đã xác thực tại backend, không phải user ID tùy chọn do client gửi. `conversationId` cần thuộc một hội thoại đang hoạt động và được quyền truy cập.

### 5.2. Controller phát Server-Sent Events

```java
import java.security.Principal;
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

record ChatStreamRequest(String conversationId, String question) {}

@RestController
class StreamingChatController {
    private final StreamingChatService service;

    StreamingChatController(StreamingChatService service) {
        this.service = service;
    }

    @PostMapping(path = "/api/chat/stream",
                 produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    Flux<ServerSentEvent<String>> stream(
            @RequestBody ChatStreamRequest request,
            Principal principal) {
        return service.stream(
                principal.getName(),
                request.conversationId(),
                request.question())
            .map(chunk -> ServerSentEvent.<String>builder()
                .event("token")
                .data(chunk)
                .build());
    }
}
```

Đây là ví dụ WebFlux/POST streaming. `EventSource` thuần của trình duyệt thường dùng GET; để gửi POST có body và đọc stream, frontend có thể dùng `fetch` với reader phù hợp. Không cần tự gọi `subscribe()` trong controller: WebFlux chịu trách nhiệm.

Trong dự án thực tế phải bổ sung xác thực/authorization, validate request, chính sách CSRF/CORS phù hợp, giới hạn kích thước đầu vào và xử lý lỗi. Khi HTTP response đã bắt đầu stream, có thể **không đổi được status code** nữa; lỗi sau khi phát chunk cần được xử lý bằng kết thúc stream hoặc event lỗi phù hợp với giao thức client.

## 6. Tính sức chứa: stream kéo dài khiến số request đang chạy tăng

Giả sử trung bình mỗi giây đến 12 yêu cầu và một stream tồn tại 25 giây. Theo trực giác của định luật Little trong điều kiện tương đối ổn định:

```text
concurrentStreams ≈ arrivalRate × averageStreamDuration
                  ≈ 12 × 25
                  ≈ 300 stream đang hoạt động
```

Đây là **ước lượng**, không phải số đo năng lực của máy chủ. Nếu thời gian tạo phản hồi tăng gấp đôi trong lúc quá tải, lượng stream đồng thời có thể tăng theo, gây vòng phản hồi xấu.

Mỗi stream có thể giữ:

- Một kết nối HTTP hoặc tài nguyên giao thức streaming tương đương.
- Trạng thái request, context, buffer và metadata quan sát.
- Lượt gọi đến model/provider đang tính phí hoặc chiếm quota.
- Các tác vụ truy xuất memory, Vector Store hoặc tool ở nhiều bước.
- Permit/quota nội bộ cho tới khi hoàn thành, hủy hoặc lỗi.

### 6.1. Đặt SLO có thể đo

Ví dụ chính sách ở mức ứng dụng:

| Chỉ số | Ví dụ mục tiêu để thử tải | Ý nghĩa |
| --- | --- | --- |
| Stream đang hoạt động trên instance | Tối đa 150 | Bulkhead tại ứng dụng |
| Stream hoạt động trên tenant | Tối đa 30 | Ngăn một tenant chiếm hết năng lực |
| Stream đồng thời cùng conversation | Tối đa 1 | Tránh hai lượt cùng đọc một history cũ |
| Yêu cầu mới/người dùng | 10 yêu cầu/phút | Rate limit khác concurrency |
| Thời gian tối đa chờ admission | 0–3 giây | Trả lỗi nhanh hoặc hàng đợi nhỏ |
| Thời gian từ request tới token đầu | Theo p95 được định nghĩa | Đo tốc độ cảm nhận của người dùng |
| Stream idle timeout | Theo timeout/heartbeat provider | Phát hiện upstream đứng |

Các giá trị **chỉ minh họa**, cần benchmark thực tế. Một instance có thể phục vụ số kết nối lớn nhưng quota provider hoặc database pool mới là nút thắt.

### 6.2. Không coi số thread là số stream

Một event-loop có thể phục vụ nhiều I/O request non-blocking trong khi stream còn sống. Vì vậy, **150 stream không nhất thiết cần 150 thread**. Ngược lại, nếu mỗi stream gọi một SDK blocking lâu dài, một thread có thể bị chiếm trong nhiều giây; đó là lý do phải xem code có thật sự non-blocking hay không.

Quy tắc đáng tin hơn là đo **stream in-flight**, **độ trễ các bước**, **connection pool**, **CPU/memory**, **provider quota** và **chi phí**, thay vì lấy số thread làm chỉ số duy nhất.

## 7. Admission control: từ chối sớm thay vì xếp hàng vô hạn

Khi hết chỗ, thường có ba lựa chọn:

1. **Từ chối nhanh:** trả 429 Too Many Requests hoặc 503 Service Unavailable theo nguyên nhân/quy ước API, có thể kèm Retry-After khi phù hợp.
2. **Xếp hàng có giới hạn:** chỉ nhận một số yêu cầu chờ và deadline cụ thể.
3. **Giảm chất lượng có kiểm soát:** rút số nguồn RAG, chuyển model phù hợp hoặc giảm token output **nếu sản phẩm cho phép**, nhưng không bỏ kiểm tra quyền/bảo mật.

Không chọn phương án “đưa mọi yêu cầu vào `boundedElastic()` nên chắc chắn an toàn”: pool cũng có hàng đợi/giới hạn, còn tải model/provider vẫn tăng.

### 7.1. Ví dụ Java: giới hạn số stream đồng thời

Ví dụ dưới đây sử dụng một `Semaphore` cho **một instance**. Điểm quan trọng là permit tồn tại **trong toàn bộ vòng đời subscription**, được trả khi stream complete, error hoặc cancel. `Flux.usingWhen(...)` giúp quản lý cả ba đường cleanup.

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.Supplier;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

final class StreamCapacity {
    private final Semaphore globalPermits;

    StreamCapacity(int maxConcurrent) {
        this.globalPermits = new Semaphore(maxConcurrent, true);
    }

    <T> Flux<T> guard(Supplier<Flux<T>> source) {
        return Flux.usingWhen(
            Mono.fromCallable(() -> {
                if (!globalPermits.tryAcquire()) {
                    throw new StreamCapacityExceededException();
                }
                return new Permit(globalPermits);
            }),
            ignored -> Flux.defer(source::get),
            permit -> Mono.fromRunnable(permit::releaseOnce),
            (permit, error) -> Mono.fromRunnable(permit::releaseOnce),
            permit -> Mono.fromRunnable(permit::releaseOnce)
        );
    }

    private static final class Permit {
        private final Semaphore semaphore;
        private final AtomicBoolean released = new AtomicBoolean();

        private Permit(Semaphore semaphore) {
            this.semaphore = semaphore;
        }

        void releaseOnce() {
            if (released.compareAndSet(false, true)) {
                semaphore.release();
            }
        }
    }
}

final class StreamCapacityExceededException
        extends RuntimeException {}
```

Sử dụng ở tầng service đã xác minh quyền:

```java
Flux<String> limited = capacity.guard(() ->
    chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
            ChatMemory.CONVERSATION_ID, conversationId))
        .stream()
        .content()
);
```

Đây là **mẫu minh họa admission control**, chưa phải hệ thống quota đa tenant hoàn chỉnh. Đặc tính:

- Không khởi tạo model stream trước khi nhận permit nhờ `Flux.defer(...)`.
- Nếu không còn permit, kết thúc bằng lỗi riêng để tầng HTTP ánh xạ theo chính sách quá tải.
- Nếu đã nhận permit, quyền sử dụng được giải phóng khi publisher hoàn thành, báo lỗi hoặc bị hủy.
- `AtomicBoolean` giúp không nhả một permit hai lần nếu code cleanup bị gọi lặp trong những tình huống mở rộng.

Nếu yêu cầu bị từ chối **trước khi response SSE bắt đầu**, API có thể trả HTTP 429/503 phù hợp. Nếu response đã bắt đầu, không thể hứa đổi mã HTTP được; cần giao thức event lỗi và kết thúc stream rõ ràng.

### 7.2. Không thể chỉ giới hạn toàn cục

Một tenant có thể mở 149/150 stream, khiến tenant khác không còn chỗ. Sản phẩm nhiều tenant cần phối hợp:

- **Global limit:** bảo vệ tài nguyên chung.
- **Tenant/user limit:** công bằng và chống lạm dụng.
- **Per-conversation limit:** bảo vệ thứ tự logic của các lượt.
- **Provider quota:** số request/token theo model và key dịch vụ.
- **Database/Vector Store pool:** tránh dồn quá nhiều yêu cầu chờ ở mỗi dependency.

Khi lấy nhiều permit, thiết kế một thứ tự lấy/nhả nhất quán, cleanup mọi phần khi một bước acquire thất bại. Với nhiều instance, `Semaphore` trong JVM chỉ giới hạn **mỗi instance**, không phải toàn bộ cụm.

### 7.3. Queue: nhỏ, có deadline, quan sát được

Hàng đợi vô hạn khiến request vẫn có vẻ được chấp nhận nhưng phải đợi đến mức người dùng tưởng hệ thống treo. Nếu cần queue, quy định:

| Thuộc tính | Vì sao quan trọng |
| --- | --- |
| Giới hạn độ dài | Không để memory tăng không kiểm soát |
| Thời gian chờ tối đa | Người dùng không chờ vô hạn |
| Thứ tự công bằng | Tránh một tenant/user chiếm hàng đợi |
| Hủy yêu cầu chờ | Client đóng trang phải giải phóng slot/queue entry |
| Quota theo chi phí | Request tạo video hoặc tool đắt có thể không tương đương request text |
| Trạng thái có thể quan sát | Biết request đã chờ hay model đã thực sự bắt đầu |

Một queue dài trước model có thể làm **conversation state trở nên lỗi thời**: request đứng chờ đã được tạo từ history cũ. Trước khi bắt đầu xử lý, cần xác minh lại quyền, trạng thái và thứ tự hội thoại nếu sản phẩm yêu cầu.

## 8. Nhiều request vào cùng conversation: chọn tuần tự hóa hay từ chối

Giả sử hai lượt của cùng một hội thoại đến gần như đồng thời:

```text
T1: đọc memory = [U1, A1], gửi U2 đến model
T2: đọc memory = [U1, A1], gửi U3 đến model
T2: hoàn thành trước, ghi U3/A3
T1: hoàn thành sau, ghi U2/A2
```

Khi đó A3 được sinh mà không biết U2/A2. Tùy implementation repository, các thao tác ghi còn có nguy cơ ghi đè hoặc làm sai thứ tự. Streaming khiến thời gian in-flight dài nên khả năng chồng lấn càng rõ.

### 8.1. Ba chiến lược

| Chiến lược | Cách làm | Đánh đổi |
| --- | --- | --- |
| **Một stream/conversation** | Từ chối lượt mới khi cùng ID đang chạy | Đơn giản, rõ thứ tự; UX cần hiển thị “đang trả lời” |
| **Hàng đợi theo conversation** | Lượt mới chờ lượt trước hoàn thành/commit | Duy trì thứ tự, nhưng phải quản lý queue, timeout và hủy |
| **Nhiều nhánh độc lập** | Mỗi request có branch/version riêng, sau đó hợp nhất theo quy tắc nghiệp vụ | Phức tạp; không phải history tuyến tính thông thường |

Một global `Schedulers.single()` không phải giải pháp phù hợp để tuần tự hóa các conversation: nó khiến **mọi hội thoại** tranh nhau một thread, không xử lý rõ ranh giới business và không có tác dụng xuyên nhiều instance.

Nếu dùng `groupBy(conversationId)` trong Reactor để tuần tự hóa, hãy cảnh giác với số nhóm rất lớn, vòng đời group và queue không giới hạn. Các hệ thống có nhiều ID thường cần một cơ chế keyed gate/queue có cleanup, sharding hoặc coordinator thích hợp.

### 8.2. Chặn lượt mới ở cả đầu và điểm commit

Backend cần:

1. Xác minh người gọi sở hữu ID và conversation còn `ACTIVE`.
2. Bảo đảm không có lượt in-flight xung đột theo chính sách.
3. Cấp `turnId`/version để theo dõi retry và thứ tự.
4. Trước khi commit history, xác minh conversation chưa bị xóa/đóng và version có hiệu lực.
5. Giải phóng trạng thái in-flight khi complete, error hoặc cancel.

Đặc biệt, khi hội thoại chuyển sang `DELETING`, một stream đã bắt đầu không được ghi lại history sau khi `ChatMemory.clear(id)` hoàn tất. Đó là vấn đề phối hợp **vòng đời dữ liệu**, không thể sửa chỉ bằng cách đổi scheduler.

## 9. Backpressure: hữu ích nhưng không phải bảo đảm model chậm lại

Reactive Streams cho subscriber cơ chế yêu cầu số lượng phần tử, giúp các operator phối hợp tốc độ tiêu thụ. Nhưng trong một pipeline AI:

- Nhà cung cấp model có thể đang sinh token ở hạ tầng ngoài; tín hiệu request của Reactor **không bảo đảm** model dừng sinh token khi browser đọc chậm.
- SDK/provider có thể có buffering hoặc cơ chế stream framing riêng.
- WebFlux/Netty có cơ chế quản lý ghi network, nhưng bộ nhớ ở các operator hoặc thư viện ngoài vẫn cần giám sát.
- Dùng `onBackpressureBuffer()` không giới hạn có thể khiến RAM tăng mạnh khi client chậm.

### 9.1. Tránh bộ đệm không giới hạn

```java
// RỦI RO nếu dùng buffer không giới hạn:
Flux<String> risky = upstream.onBackpressureBuffer();
```

Nếu buộc phải buffer, hãy chọn giới hạn và chính sách khi vượt ngưỡng, đồng thời bảo đảm không im lặng làm mất dữ liệu quan trọng.

```java
// Minh họa: phát lỗi khi buffer vượt giới hạn.
Flux<String> bounded = upstream
    .onBackpressureBuffer(128);
```

Semantics overflow và toán tử cụ thể cần được đối chiếu phiên bản Reactor. Khi không còn đủ buffer để giữ tính toàn vẹn của câu trả lời, **kết thúc stream có thông báo lỗi rõ ràng** thường tốt hơn việc âm thầm bỏ token khiến người dùng hiểu sai câu trả lời.

### 9.2. limitRate và delayElements không phải rate limit request

`limitRate(...)` điều chỉnh cách downstream yêu cầu phần tử từ upstream; nó không hạn chế số conversation được mở. `delayElements(...)` cố tình làm chậm từng chunk nhưng có thể khiến nội dung tích tụ phía nguồn. Cả hai không thay thế bộ giới hạn số stream đang hoạt động.

Nếu một client quá chậm, ứng dụng có thể đặt giới hạn thời gian/độ trễ, kết thúc stream và hướng dẫn tạo lượt mới theo chính sách. Cần quan sát CPU, heap, queue size và số connection, không chỉ số token/giây từ model.

## 10. Cancellation và timeout: phải giải phóng tài nguyên

Người dùng đóng tab, nhấn “Dừng tạo”, mất mạng hoặc hủy request. Trong Reactor, một stream có thể nhận tín hiệu `CANCEL` thay vì `COMPLETE`.

Một chuỗi quan sát đơn giản:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

Flux<String> observed = upstream
    .doOnCancel(() -> metrics.recordClientCancel())
    .doFinally(signal -> {
        if (signal == SignalType.ON_COMPLETE) {
            metrics.recordComplete();
        } else if (signal == SignalType.ON_ERROR) {
            metrics.recordFailure();
        } else if (signal == SignalType.CANCEL) {
            metrics.recordCancel();
        }
    });
```

Đây là mã minh họa với `metrics` do ứng dụng cung cấp. Không log nguyên văn prompt/chunk của người dùng khi ghi chỉ số.

### 10.1. Phân biệt các timeout

| Loại timeout | Mục đích | Điều cần chú ý |
| --- | --- | --- |
| Chờ admission | Không đợi permit quá lâu | Hết thời gian thì không gọi model |
| Kết nối provider | Không treo khi chưa mở được kết nối | Tùy cấu hình HTTP client/SDK |
| Chờ token đầu tiên | Bảo vệ trải nghiệm time-to-first-token | Có thể khác timeout toàn lượt |
| Idle giữa các chunk | Phát hiện stream không phát tín hiệu quá lâu | `Flux.timeout(Duration)` thường là timeout theo khoảng không có tín hiệu, **không phải** deadline tổng |
| Deadline toàn lượt | Giới hạn thời gian/chi phí resource | Cần cơ chế deadline riêng nếu stream liên tục vẫn phát token |
| Heartbeat SSE/proxy | Giữ kết nối qua proxy/load balancer | Heartbeat không nên bị xem là nội dung assistant để lưu memory |

`timeout(Duration.ofSeconds(30))` trên Flux sẽ phát lỗi khi không có tín hiệu trong khoảng quy định; một stream phát chunk đều có thể tiếp tục lâu hơn 30 giây. Muốn giới hạn tổng thời gian, cần chính sách deadline tường minh và đảm bảo cleanup phù hợp. Không chỉ tăng mọi timeout lên vô hạn khi proxy đóng kết nối.

### 10.2. Hủy downstream không bảo đảm upstream ngừng tính phí tức thì

Cancellation trong Reactor có thể truyền lên publisher và giải phóng resource cục bộ, nhưng nhà cung cấp model có thể đã tính chi phí cho những token xử lý, hoặc một tool bên ngoài đã bắt đầu hành động. Không tự nhận định client hủy là toàn bộ chi phí và tác dụng phụ đã được hoàn tác.

Đối với tool có tác dụng phụ, cần idempotency key và trạng thái nghiệp vụ. Đối với memory, phải có chính sách rõ có lưu hay không lưu phản hồi chưa hoàn chỉnh.

## 11. Memory Advisor và trạng thái trả lời chưa hoàn tất

Streaming làm nổi bật câu hỏi: **một câu trả lời mới sinh được một nửa có nên trở thành history cho lượt sau không?**

Ví dụ:

```text
USER: Hãy giải thích cách cấu hình JDBC memory bằng 5 bước.
ASSISTANT đã stream: "Bước 1. Thêm dependency; Bước 2. Cấu hình..."
Client CANCEL.
```

Nếu memory lưu đoạn này như assistant response hoàn chỉnh, lượt sau có thể tưởng 5 bước đã được trình bày xong. Nếu bỏ cả lượt, người dùng có thể hỏi “tiếp tục bước 3” nhưng model không có thông tin đoạn đã hiển thị.

### 11.1. Chính sách đề xuất ở tầng nghiệp vụ

| Kết quả stream | Cách lưu có thể lựa chọn | Hệ quả |
| --- | --- | --- |
| `COMPLETED` và ghi thành công | Lưu user + assistant hoàn chỉnh | Lượt sau có lịch sử rõ ràng |
| `CANCELLED` sau khi phát một phần | Không lưu assistant như hoàn chỉnh; hoặc lưu bản partial có trạng thái riêng | Cần quy tắc resume/hiển thị phần đã phát |
| `FAILED` giữa chừng | Ghi trạng thái thất bại; quyết định giữ hay bỏ phần sinh dở | Tránh nhận nhầm là câu trả lời đầy đủ |
| Provider hoàn tất nhưng repository ghi lỗi | Lưu dấu vết chưa đồng bộ và retry có kiểm soát | Không tuyên bố “memory đã lưu” khi thực tế chưa |
| HTTP client timeout sau khi model đã xong | Tránh tự động chạy lại toàn bộ lượt khi chưa kiểm tra `turnId` | Ngăn duplicate memory và tool call |

Đây là **chính sách ứng dụng**, không phải cam kết mặc định của mọi `MessageChatMemoryAdvisor`. Phải xem cách Advisor ở phiên bản thực tế tích lũy chunks và cập nhật `ChatMemory` khi complete, error hoặc cancel.

### 11.2. Không tự ghi trùng nếu Advisor đã quản lý memory

Một lỗi phổ biến:

```java
// MẪU CẦN TRÁNH nếu advisedClient đã tự ghi lượt.
chatMemory.add(id, List.of(new UserMessage(question)));

Flux<String> tokens = advisedClient.prompt()
    .user(question)
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
    .stream()
    .content();

// Tự collect và add thêm assistant ở nơi khác có thể gây duplicate.
```

Nếu muốn kiểm soát trạng thái PARTIAL/COMPLETED, cần thiết kế nơi chịu trách nhiệm ghi history — hoặc dùng Advisor theo contract của version và kho trạng thái lượt riêng, hoặc tự điều phối với client không có memory Advisor. Không trộn hai cơ chế ghi cùng lượt.

### 11.3. Retry/resume stream

Kết nối SSE bị ngắt không có nghĩa provider hỗ trợ tiếp tục sinh đúng từ token bị mất. Muốn resume một stream đúng nghĩa, ứng dụng cần lưu chunks có thứ tự, offset/sequence và trạng thái đang chạy, đồng thời có cơ chế phát lại các phần còn thiếu cho người dùng có quyền.

Nếu không hỗ trợ resume, client cần hiểu đây là **lượt đã bị ngắt**, và việc “thử lại” có thể là một lượt xử lý mới. Dùng `turnId` để phát hiện request trùng, tránh phát sinh hai câu trả lời hoặc hai lần tool có tác dụng phụ cho cùng một hành động.

## 12. Mở rộng nhiều instance: quota cục bộ không đủ

Với 5 instance, nếu mỗi instance cho tối đa 100 stream thì tổng cụm **có thể** có khoảng 500 stream, nhưng phân phối request, failover và quota provider có thể khiến một số instance quá tải sớm hơn.

Các vấn đề cần thiết kế:

- **Global concurrency:** quota trên toàn cụm hoặc theo key model/provider.
- **Per-tenant fairness:** tránh một tenant mở hàng trăm stream qua nhiều instance.
- **Per-conversation serialization:** cùng ID không chạy song song trên hai instance.
- **State ownership:** `conversationId` có thể được xử lý ở instance khác, nên in-memory lock không đủ.
- **Resilience:** coordinator/Redis/DB dùng cho quota phải có timeout, fencing/lease và cleanup khi worker chết.
- **Idempotency:** retry qua load balancer không được tạo lượt logic mới ngoài chủ đích.

Một semaphore JVM là công cụ tốt để bảo vệ một instance, nhưng không tự giải quyết distributed locking. Có thể dùng hàng đợi phân vùng theo conversation ID, khóa có hạn thuê hoặc một bảng trạng thái/version với thao tác cập nhật có điều kiện. Mỗi lựa chọn có failure mode riêng, nên cần thử process crash, mạng chập chờn và lease hết hạn.

### 12.1. Virtual threads và scale

Virtual threads có thể giúp xử lý nhiều tác vụ blocking ở một số stack Java phù hợp, nhưng chúng **không** làm API model/provider hoặc JDBC connection pool trở nên vô hạn. Đổi scheduler hoặc bật virtual threads chỉ giải quyết một phần chi phí quản lý thread; admission control, quota, deadline và memory lifecycle vẫn bắt buộc.

## 13. Bảo vệ quyền riêng tư trong streaming

Luồng trả lời có thể làm lộ thông tin trước khi toàn bộ kết quả được kiểm tra. Khi có `ChatMemory` hoặc `VectorStore`, cần ưu tiên:

1. Xác thực danh tính và kiểm tra owner/tenant của `conversationId` **trước khi đọc history**.
2. Chỉ dùng dữ liệu từ memory/RAG đã lọc quyền; không đưa tài liệu người khác vào prompt rồi mong model tự giữ bí mật.
3. Quyết định có cần output moderation trước khi phát token hay không. Bộ lọc chỉ chạy sau khi stream xong **không thể thu hồi chunk đã gửi**.
4. Tránh log raw token, history, tool response hoặc media trong telemetry; ưu tiên thời gian và số lượng.
5. Khi người dùng xóa conversation, chặn request mới và xử lý in-flight để không ghi lại history sau khi xóa.
6. Nếu frontend giữ lại các chunk đã hiển thị, làm rõ vòng đời lưu cache/chunk phía client theo sản phẩm.
7. Truyền dữ liệu bằng kết nối bảo mật và áp dụng chính sách timeout, CORS/CSRF cùng kiểm soát truy cập theo API.

### 13.1. Streaming và guardrail

Nếu một chính sách bắt buộc kiểm duyệt **toàn bộ** câu trả lời trước khi người dùng thấy nội dung, phát token ngay lập tức có thể không đáp ứng yêu cầu đó. Hãy cân nhắc:

- Dùng `call()` không streaming cho loại yêu cầu rủi ro cao.
- Kiểm duyệt theo chunk/cửa sổ với vùng đệm có giới hạn; chấp nhận độ trễ và giới hạn của việc chỉ thấy một phần câu.
- Kiểm duyệt đầu vào/truy xuất/tool permissions trước khi gọi model.
- Chọn mức kiểm soát theo dữ liệu và nghiệp vụ, không quảng bá “đã kiểm duyệt” nếu chỉ kiểm tra sau khi phát.

Lựa chọn đúng cần dựa trên mức độ rủi ro và khả năng giải thích hành vi cho người dùng.

## 14. Chỉ số quan sát khi có nhiều hội thoại streaming

| Nhóm metric | Ví dụ | Điều cần phát hiện |
| --- | --- | --- |
| Admission | `activeStreams`, rejected, queue depth, wait time | Đang từ chối đúng lúc hay xếp hàng quá dài? |
| Trải nghiệm | Time-to-first-token (TTFT), p95/p99 total duration | Model chậm hay service kẹt trước khi stream? |
| Tốc độ dòng | Chunk/giây, byte/giây, idle gap | Client/network chậm hoặc provider đứng? |
| Scheduler | Active tasks, queued tasks, saturation, thời gian blocking | Có chặn event-loop hoặc bão hòa boundedElastic không? |
| Memory | `get/add` latency, lỗi repository, số message, kích thước | Truy xuất history gây chậm hoặc lỗi ghi? |
| Model/provider | Request/token quota, 429, latency, số lượt gọi | Có phải nút thắt nằm ở provider? |
| Độ tin cậy | Cancel, timeout, error, completed, partial | Memory có commit đúng trạng thái không? |
| Phân tách | In-flight theo tenant/conversation, ACL denial | Tenant nào đang chiếm tài nguyên hoặc truy xuất sai? |
| Chi phí | Input/output tokens, model calls, tool calls, vector queries | Một request retry/loop có làm tăng chi phí không? |

Không dùng dữ liệu production nhạy cảm để log nguyên văn câu hỏi, kết quả RAG và chunk chỉ vì muốn debug. Có thể dùng `turnId`, số message, loại message, hash/ID có kiểm soát, độ dài và mã lỗi.

### 14.1. Phân rã thời gian

Một lượt có thể chậm ở nhiều nơi:

```text
Tổng thời gian tới token đầu tiên:
  chờ quota
  + kiểm tra owner
  + đọc memory / vector search
  + dựng prompt
  + thiết lập kết nối provider
  + model sinh token đầu

Tổng thời gian cả stream:
  thời gian tới token đầu
  + thời gian sinh và phát các chunk còn lại
  + cleanup/commit cần thiết
```

Nếu tất cả thời gian được gộp vào một `duration` duy nhất, bạn khó biết nên đổi scheduler, tăng pool DB, giảm số đoạn RAG hay xử lý quota provider.

## 15. Kiểm thử streaming theo tín hiệu, không chỉ nhìn giao diện

### 15.1. Test lifecycle Flux

Trong kiểm thử Reactor, `StepVerifier` có thể giúp xác minh các tín hiệu:

```java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

Flux<String> chunks = Flux.just("Xin ", "chào", "!");

StepVerifier.create(chunks)
    .expectNext("Xin ", "chào", "!")
    .verifyComplete();
```

Đoạn code là bài kiểm thử sơ cấp, chưa gọi LLM. Với code thật, dùng mock/fake model hoặc test double để tạo complete, error, cancel và đo permit/history sau mỗi trạng thái. Tránh phụ thuộc vào văn bản do model thật sinh ra khi assert vòng đời.

### 15.2. Những kịch bản bắt buộc

| Kịch bản | Quan sát | Kỳ vọng |
| --- | --- | --- |
| Stream hoàn thành bình thường | Permit, memory readback, status lượt | Nhả tài nguyên, history đúng theo chính sách |
| Client hủy sau chunk đầu | Tín hiệu cancel, provider/callback cleanup | Nhả permit, không cam kết đã lưu response hoàn chỉnh |
| Provider báo lỗi giữa chừng | Error, trạng thái lượt, logs đã che dữ liệu | Không rò tài nguyên; lỗi được xử lý |
| Repository chậm | Event-loop responsiveness, scheduler metrics | Không chặn event-loop; có giới hạn blocking work |
| 200 stream nhưng quota 50 | Accepted/rejected/queued | Không gọi provider cho request bị từ chối |
| Hai stream cùng conversation | Thứ tự, duplicate/missing messages | Tuân thủ chính sách 1 stream hoặc queue theo ID |
| Hai tenant với quota riêng | Tỷ lệ từ chối, phân bố active streams | Tenant A không chiếm hết năng lực B |
| Client đọc rất chậm | Heap/queue, timeout và cancellation | Bộ nhớ có giới hạn, không âm thầm mất dữ liệu |
| Retry cùng `turnId` | Số lần gọi model/tool, history | Idempotency theo chính sách |
| Xóa conversation giữa stream | In-flight, state `DELETING`, readback | Không tái tạo dữ liệu sau khi đã xóa |
| Nhiều instance, một ID | Lock/queue xuyên instance | Không chạy song song trái chính sách |
| Stream có RAG/tool | Quota provider và repository, thứ tự Advisor | Không ghi trùng history; quyền truy xuất đúng |

### 15.3. Đừng benchmark bằng chỉ tổng request/giây

Với streaming, throughput cần đo cùng **thời gian giữ stream**. Hai hệ thống đều xử lý 10 request/giây nhưng một hệ thống trả trong 5 giây và hệ kia trả trong 45 giây sẽ có số stream đang chạy và mức giữ kết nối khác biệt rất lớn.

Đánh giá p95/p99 TTFT, độ dài stream, concurrency tại thời điểm cao điểm, tốc độ cancel, bộ nhớ đệm, error rate, chi phí/token và tính đúng đắn của history. Thử cả hành vi mạng chậm, ngắt kết nối, proxy timeout và provider 429.

## 16. Năm bài thực hành

### Bài A — Phân biệt subscribeOn và publishOn

1. Tạo một `Mono.fromCallable(...)` mô phỏng truy vấn blocking bằng test double; đặt `subscribeOn(Schedulers.boundedElastic())` và ghi tên thread (không chứa dữ liệu người dùng).
2. Thêm một `map(...)` nhẹ phía sau `publishOn(Schedulers.parallel())`; quan sát nơi map chạy.
3. Đặt `publishOn` **sau** một nguồn blocking và giải thích vì sao điều đó không tự sửa nguồn đã bị chặn.
4. So thời gian chờ và thread usage khi có nhiều subscription.
5. Nêu lúc nào không nên đổi scheduler cho I/O model đã non-blocking.

**Tiêu chí đạt:** chỉ ra được ranh giới scheduler tác động và không nhầm đổi thread với giới hạn số request.

### Bài B — Bảo vệ service bằng bulkhead

1. Dùng `StreamCapacity(3)` từ ví dụ và một fake streaming source giữ mỗi subscription trong vài giây.
2. Mở bốn subscription cùng lúc; xác minh chỉ tối đa ba nguồn đang hoạt động.
3. Cho một stream hoàn thành rồi gửi request mới, kiểm tra permit được trả.
4. Hủy một stream và cho một stream báo lỗi; bảo đảm mỗi lần đều nhả permit đúng một lần.
5. Thử lại với nhiều request và theo dõi số active/denied.

**Tiêu chí đạt:** không có permit leak qua ba đường complete/error/cancel; request bị từ chối không gọi model.

### Bài C — Hai request cùng conversation

1. Tạo conversation A với history ban đầu.
2. Gửi hai lượt cùng A gần như đồng thời qua fake model có thể điều khiển thứ tự hoàn thành.
3. Quan sát history và chỉ ra nguy cơ A2/A3 được sinh từ một history cũ.
4. Thêm per-conversation gate để từ chối hoặc xếp hàng lượt sau.
5. Lặp lại với hai ID khác nhau để bảo đảm chúng có thể chạy song song.

**Tiêu chí đạt:** giữ được thứ tự theo chính sách mà không tuần tự hóa toàn bộ hệ thống.

### Bài D — Hủy streaming và bảo toàn trạng thái memory

1. Bật một Memory Advisor phù hợp version, dùng `ChatMemoryRepository` thử nghiệm.
2. Tạo stream trả nhiều chunks, hủy sau chunk đầu.
3. Đọc `ChatMemory.get(id)` để biết implementation có ghi user/assistant/partial không.
4. Thử tình huống complete và error, so kết quả.
5. Định nghĩa chính sách lưu `COMPLETED/CANCELLED/FAILED` ở tầng nghiệp vụ và test lại.

**Tiêu chí đạt:** không tuyên bố response hoàn chỉnh nếu stream đã hủy; không ghi message hai lần khi kết hợp service và Advisor.

### Bài E — Tải nhiều tenant và khách đọc chậm

1. Tạo nhiều cuộc hội thoại và hai tenant có quota khác nhau.
2. Giả lập 50–100 stream bằng dữ liệu kiểm thử, có một nhóm client tiêu thụ chậm.
3. Đo activeStreams, TTFT, thời gian giữ permit, queue, heap và tỷ lệ hủy.
4. Bổ sung bounded buffer/timeout, quan sát điều gì xảy ra khi vượt giới hạn.
5. Giả lập một tenant mở nhiều stream hơn quota và kiểm tra tenant còn lại vẫn phục vụ được; lặp lại trên hai instance nếu có môi trường.

**Tiêu chí đạt:** có bằng chứng giới hạn theo global/tenant, xử lý overload rõ ràng và không bị trộn message/tenant.

## 17. Các ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Có Flux thì mọi bước đều non-blocking.” | Advisor, repository, SDK hoặc code tự viết vẫn có thể gọi blocking |
| “boundedElastic bảo đảm chịu tải vô hạn.” | Nó có giới hạn thread/queue; vẫn cần admission control |
| “parallel phù hợp cho JDBC vì có nhiều thread.” | Nó phục vụ CPU-bound; không nên chặn bằng I/O |
| “publishOn ở cuối sẽ chuyển truy vấn DB upstream.” | Nó tác động downstream, không sửa chỗ blocking đã chạy trước |
| “Một stream cần một thread riêng.” | I/O non-blocking có thể phục vụ nhiều stream trên ít event-loop thread |
| “onBackpressureBuffer không giới hạn sẽ an toàn hơn.” | Buffer có thể tăng RAM không kiểm soát |
| “limitRate giới hạn số người dùng stream.” | Nó điều chỉnh nhu cầu phần tử, không phải request admission |
| “timeout(30s) luôn giới hạn cả stream ở 30s.” | Timeout theo khoảng không có tín hiệu, không nhất thiết là tổng thời gian |
| “Client cancel thì LLM chưa tốn phí.” | Provider có thể đã sinh token hoặc chạy tool |
| “Đã hiển thị câu trả lời nghĩa là history đã commit.” | Phải kiểm tra thời điểm ghi memory và readback |
| “Semaphore trong một JVM giới hạn cả cluster.” | Chỉ giới hạn instance trừ khi có coordination xuyên node |
| “Hai stream cùng conversation không sao vì dùng database.” | Hai lượt có thể cùng đọc history cũ hoặc ghi đè |
| “Chỉ kiểm duyệt sau stream vẫn ngăn người dùng thấy nội dung xấu.” | Chunk đã phát không thu hồi được |
| “Đổi scheduler sẽ sửa mọi lỗi memory.” | Còn idempotency, thứ tự, TTL, quyền truy cập và trạng thái lượt |

## 18. Câu hỏi tự kiểm tra

1. Scheduler khác bulkhead và rate limit về trách nhiệm gì?
2. Vì sao dùng Reactor Netty event-loop cho JDBC/JPA blocking gây rủi ro?
3. Khi nào chọn `Schedulers.boundedElastic()`, khi nào chọn `Schedulers.parallel()`?
4. `subscribeOn(...)` và `publishOn(...)` khác nhau thế nào đối với upstream/downstream?
5. Tại sao đặt `publishOn(boundedElastic())` ở cuối stream chưa chắc giải quyết được Memory Advisor blocking?
6. Với 12 request/giây và thời gian stream trung bình 25 giây, có thể ước lượng số stream in-flight như thế nào?
7. Vì sao `onBackpressureBuffer()` không giới hạn có thể gây tràn RAM?
8. Vì sao tín hiệu backpressure của Reactor không nhất thiết điều khiển tốc độ sinh token của nhà cung cấp model?
9. Một permit nên được giữ trong khoảng thời gian nào và trả ở những tín hiệu nào?
10. Tại sao semaphore cục bộ không đủ để giới hạn stream trên nhiều instance?
11. Hai lượt streaming cùng `conversationId` có thể làm memory sai theo những cách nào?
12. Tại sao cần kiểm tra trạng thái conversation một lần nữa trước khi commit, nhất là lúc xóa?
13. Khác biệt giữa stream hoàn thành, model đã phát token và history được commit là gì?
14. Tại sao `Flux.timeout(Duration)` có thể không giới hạn tổng thời gian một stream phát đều?
15. Có nên lưu assistant response bị hủy ở giữa chừng như câu trả lời hoàn chỉnh không? Ai quyết định?
16. Vì sao frontend không nên tự retry một lượt có tool gây tác dụng phụ khi chưa có `turnId`/idempotency?
17. Khi dùng `VectorStore` cùng memory, cần giới hạn tải và bảo vệ dữ liệu ở những đường nào?
18. Bạn sẽ dùng những chỉ số nào để phân biệt scheduler nghẽn, database chậm và provider trả token đầu muộn?

**Ghi nhớ:** để vận hành nhiều hội thoại streaming trong Spring AI, trước tiên xác định **đoạn nào thực sự blocking** rồi chọn scheduler phù hợp; sau đó giới hạn **số stream đang hoạt động**, quota theo tenant và lượt đồng thời trong từng `conversationId`. Reactor giúp tổ chức publisher và cancellation nhưng không tự thay thế bulkhead, idempotency hay transaction của memory. Chỉ coi một lượt hoàn tất khi trạng thái nghiệp vụ và `ChatMemoryRepository` được xác minh theo chính sách; bảo vệ quyền truy xuất, kiểm soát chi phí model và xử lý đúng complete/error/cancel trong mọi thử nghiệm tải.
