# Thời điểm đăng ký Flux và tác động của nhiều lần đăng ký

Trong Spring AI, gọi `chatClient.prompt().stream().content()` thường trả về một **`Flux<String>`** để ứng dụng nhận các phần phản hồi của mô hình theo thời gian. Việc nhận được đối tượng `Flux` **không đồng nghĩa** toàn bộ cuộc hội thoại đã chạy xong, thậm chí không nhất thiết có nghĩa yêu cầu mạng đã được gửi đi. Phần lớn pipeline Reactor cho nguồn I/O được tổ chức để công việc thực tế bắt đầu khi có **subscriber**.

Điều này tạo ra một vấn đề quan trọng đối với **ChatMemory** và các **Advisor**: nếu cùng một luồng lạnh (*cold Flux*) bị đăng ký hai lần, phần xử lý phía sau có thể chạy hai lần — từ truy xuất lịch sử, gọi ChatModel, lấy ngữ cảnh từ Vector Store đến lưu thông điệp mới. Tùy triển khai và thời điểm thất bại, kết quả có thể là **hai lượt sinh văn bản, hai lần tính phí, lịch sử ghi lặp hoặc bị cập nhật sai thứ tự**.

Bài thuộc chương **Streaming** của module **SPRING_AI_MEMORY_ADVISORS**. Module hướng dẫn quản lý ngữ cảnh bằng `ChatMemory`, `ChatMemoryRepository`, các Advisor của `ChatClient`, giới hạn cửa sổ thông điệp, kết hợp bộ nhớ ngữ nghĩa với Vector Store và kiểm soát quyền riêng tư, chi phí, tính nhất quán. Riêng bài này tập trung vào **thời điểm subscribe một Flux** và **hệ quả khi subscribe nhiều lần**, đồng thời đưa ra cách tổ chức pipeline an toàn hơn.

> **Nguyên tắc chủ đạo:** với một Flux lạnh có nguồn là lời gọi AI, **mỗi subscription có thể là một lần thực thi mới**. Đừng tự `subscribe()` để ghi log/kiểm tra kết quả rồi lại trả nguyên Flux đó cho WebFlux hoặc một subscriber khác. Nếu cần quan sát, hãy gắn các Reactor operator vào cùng luồng mà subscriber thực sự sử dụng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **assembly** (khai báo pipeline), **subscription** (đăng ký) và **signal** (`onNext`, `onError`, `onComplete`, `cancel`).
2. Giải thích **cold publisher** và **hot publisher** mà không mặc định mọi Flux có cùng hành vi.
3. Dự đoán khi nào một ChatClient streaming request có thể gọi lại ChatModel vì được subscribe nhiều lần.
4. Phát hiện lỗi `subscribe()` thủ công ở service, controller, logger hoặc nhánh kiểm thử.
5. Sử dụng `doOnSubscribe`, `doOnNext`, `doOnError`, `doFinally` để quan sát mà không tạo subscriber phụ.
6. Phân biệt tác động của `retry`, `repeat`, `share`, `cache` và `Flux.defer` lên số lần thực thi.
7. Phân tích lúc nào MessageChatMemoryAdvisor/VectorStore Advisor có thể ghi lịch sử hoặc dữ liệu trùng.
8. Viết test Reactor xác minh số lần subscription, hoàn tất, lỗi và hủy stream.
9. Thiết kế ứng dụng HTTP/SSE có quyền truy cập, correlation ID, giới hạn chi phí và idempotency.

Kiến thức nền: Java, ChatClient, ChatMemory và căn bản về Reactor `Flux`/`Mono`.

## 2. Ba thời điểm khác nhau: assembly, subscription và termination

Một pipeline streaming trải qua các giai đoạn:

~~~mermaid
flowchart LR
    A["1. Assembly\nTạo Flux và gắn operator"] --> B["2. Subscription\nSubscriber đăng ký, phát request"]
    B --> C["3. Signals\nonNext(chunk), onError hoặc onComplete"]
    C --> D["4. Termination\nHoàn tất, lỗi hoặc cancel"]
~~~

### 2.1. Assembly — tạo công thức xử lý

~~~java
Flux<String> response = chatClient.prompt()
        .user("Giải thích Spring AI Memory.")
        .stream()
        .content();
~~~

Tại đây biến `response` giữ một **Publisher**. Tùy triển khai ChatClient và từng Advisor, một số công việc khởi tạo hay kiểm tra tham số có thể đã diễn ra trong lúc xây pipeline. **Không được phát biểu tuyệt đối rằng mọi side effect đều đợi subscribe**. Tuy nhiên, với luồng streaming lạnh thông thường, chính việc **subscribe** mới kích hoạt việc lấy dữ liệu từ upstream.

### 2.2. Subscription — khởi động hoặc nối vào nguồn

~~~java
response.subscribe(chunk -> {
    // Xử lý một phần nội dung.
});
~~~

`subscribe()` là một **thao tác thực sự**. Nó tạo subscriber, đăng ký với upstream, dẫn đến việc Publisher phát dữ liệu khi có demand và có thể kích hoạt request tới nhà cung cấp mô hình. Với cold source, một lần `subscribe()` khác có thể thực hiện lại công việc.

Trong ứng dụng **Spring WebFlux**, bạn thường **không gọi subscribe thủ công** ở controller. Controller trả `Flux`; WebFlux là thành phần đăng ký để ghi dữ liệu ra HTTP response.

### 2.3. Signals — dữ liệu, lỗi và kết thúc

| Tín hiệu | Ý nghĩa | Cần lưu ý với AI streaming |
|---|---|---|
| `onSubscribe` | Subscriber nhận Subscription | Có thể quan sát bắt đầu của **một lần đăng ký** |
| `request(n)` | Downstream yêu cầu thêm tối đa n item | Phản ánh cơ chế backpressure, không nhất thiết tương ứng n token |
| `onNext` | Một phần phản hồi được phát ra | Một item không nhất thiết là một token hoặc một câu hoàn chỉnh |
| `onComplete` | Stream hoàn tất bình thường | Có thể thực hiện xử lý hậu kỳ khi đã có đủ dữ liệu |
| `onError` | Stream kết thúc vì lỗi | Dữ liệu đã gửi trước đó không tự bị thu hồi |
| `cancel` | Subscriber ngừng nhận, không phải tín hiệu `onComplete` | Có thể khiến phản hồi dở dang và ảnh hưởng logic lưu memory |

**Termination** là lúc quan sát một trong các kết quả **complete/error/cancel**. `doFinally` hữu ích vì có thể quan sát cả ba; `doOnComplete` chỉ chạy trên đường hoàn tất bình thường.

## 3. Ví dụ Reactor thuần: subscribe hai lần chạy hai lần

Đoạn code dưới đây không cần mô hình AI, dễ dùng để hiểu chính xác khái niệm:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

import reactor.core.publisher.Flux;

public class ColdFluxDemo {

    public static void main(String[] args) {
        AtomicInteger executions = new AtomicInteger();

        Flux<String> source = Flux.defer(() -> {
            int attempt = executions.incrementAndGet();
            System.out.println("Tao nguon lan " + attempt);
            return Flux.just(
                    "lan-" + attempt + ":A",
                    "lan-" + attempt + ":B");
        });

        System.out.println("Sau assembly: " + executions.get());

        source.collectList().block();
        System.out.println("Sau subscription 1: " + executions.get());

        source.collectList().block();
        System.out.println("Sau subscription 2: " + executions.get());
    }
}
~~~

Kết quả logic mong đợi:

~~~text
Sau assembly: 0
Tao nguon lan 1
Sau subscription 1: 1
Tao nguon lan 2
Sau subscription 2: 2
~~~

Lý do: `Flux.defer(...)` chỉ chạy **factory** khi có subscription; mỗi lần đăng ký lại tạo một Publisher nguồn mới. `collectList().block()` trong ví dụ chạy console này là cách đồng bộ hóa **chỉ để minh họa**; trong ứng dụng WebFlux xử lý request thực tế, không nên dùng `block()` để đợi phản hồi AI trên event-loop.

**Chi tiết quan trọng:** không phải tất cả `Flux` đều hoãn việc **tạo ra giá trị**. Ví dụ:

~~~java
String value = expensiveOperation(); // Thực thi ngay.
Flux<String> eager = Flux.just(value);
~~~

`Flux.just(value)` phát dữ liệu khi subscribe, nhưng `expensiveOperation()` đã chạy trong bước **assembly**. Nếu cần trì hoãn luôn phép tính, dùng:

~~~java
Flux<String> lazy =
        Flux.defer(() -> Flux.just(expensiveOperation()));
~~~

Vì vậy, khi phân tích code, hãy kiểm tra **side effect đặt ở đâu**, không chỉ nhìn thấy chữ `Flux`.

## 4. Cold và hot publisher: cùng Flux nhưng semantics khác nhau

### 4.1. Cold publisher

Một **cold publisher** thường tạo hoặc phát lại dữ liệu **riêng cho từng subscriber**. Với nguồn là HTTP request hoặc gọi ChatModel, lần đăng ký mới có thể khiến tài nguyên bên ngoài được truy cập lần nữa.

~~~text
Flux lạnh
  ├── Subscriber A → thực thi nguồn lần A → chunk A1, A2, ...
  └── Subscriber B → thực thi nguồn lần B → chunk B1, B2, ...
~~~

Điều này **không có nghĩa** hai lần đăng ký luôn cho cùng văn bản: mô hình có thể trả đầu ra khác nhau do sampling, trạng thái ngoài hoặc thứ tự truy cập memory.

### 4.2. Hot publisher

Một **hot publisher** chia sẻ một luồng phát đang diễn ra giữa các subscriber. Subscriber tới muộn có thể bỏ lỡ các chunk đã phát, tùy cơ chế phát lại.

~~~text
Nguồn nóng
   request → chunk1 → chunk2 → chunk3 → complete
                    │           │
   subscriber A ────┴───────────┴── nhận phần đang phát
                         │
   subscriber B ──────────┴─────── nhận từ lúc tham gia
~~~

Các operator như `share()`, `publish()` và một số cấu hình `replay`/`cache` có thể chia sẻ hoặc phát lại nguồn. Chúng **thay đổi hợp đồng lifecycle** và không nên được thêm tùy tiện chỉ để giảm số request.

### 4.3. Bảng so sánh

| Câu hỏi | Cold Flux thông thường | Shared/hot Flux |
|---|---|---|
| Hai subscriber có kích hoạt hai upstream khác nhau? | **Có thể**, thường là có với nguồn lạnh | Có thể cùng dùng một upstream khi cùng tham gia |
| Subscriber đến muộn có nhận chunk đầu? | Thường nhận chuỗi riêng từ đầu | Không bảo đảm; phụ thuộc share/replay/cache |
| Có phù hợp để chia một câu trả lời AI cho nhiều HTTP client? | Mỗi client có thể làm phát sinh call riêng | Cần thiết kế fan-out, cô lập quyền và xử lý client tới muộn |
| Có tự chống ghi lặp vào ChatMemory? | Không | Không; còn tùy lifecycle, retry và vị trí side effect |
| Có tự bảo toàn toàn bộ transcript? | Không | Không |

**Kết luận:** “Một Flux” là một **đối tượng Publisher**, không phải lời hứa rằng nó đại diện chính xác **một lần gọi mô hình** hoặc **một lượt ghi memory**.

## 5. ChatClient streaming: ai là subscriber?

Một service đơn giản:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import reactor.core.publisher.Flux;

public final class StreamingChatService {

    private final ChatClient chatClient;

    public StreamingChatService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public Flux<String> answer(String conversationId, String question) {
        return chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID,
                        conversationId))
                .stream()
                .content();
    }
}
~~~

Đoạn trên giả định **ChatClient đã gắn đúng một Memory Advisor mặc định** và `conversationId` đã được phía máy chủ kiểm tra quyền. Việc truyền ID qua `.advisors(...param(...))` chỉ là thêm tham số cho Advisor đang được gắn, **không phải đăng ký Advisor lần hai**.

Với một caller:

~~~java
Flux<String> answer = service.answer(
        "conv-lab-01", "Tóm tắt nội dung Java record.");

// Ở đây mới có Publisher, chưa cần tự gọi subscribe.
return answer;
~~~

Trong WebFlux, lớp HTTP framework thường là **subscriber thật sự**. Nếu code phía ngoài **subscribe trước để log** rồi lại trả `answer`, sẽ có một subscriber từ logger và một subscriber từ HTTP.

### 5.1. Lỗi kinh điển: subscribe để ghi log rồi trả cùng Flux

~~~java
// ANTI-PATTERN: có thể làm hai lần thực thi upstream.
Flux<String> answer = service.answer(conversationId, question);

answer.subscribe(chunk ->
        log.debug("received chunk length={}", chunk.length()));

return answer; // WebFlux có thể subscribe thêm lần nữa!
~~~

Hệ quả có thể gồm:

- hai lời gọi tới ChatModel thay vì một;
- hai lần retrieval từ ChatMemory hoặc VectorStore;
- hai đường xử lý ghi USER/ASSISTANT cho cùng conversation ID;
- kết quả subscriber logger khác kết quả subscriber HTTP;
- response HTTP bị trễ vì cạnh tranh tài nguyên;
- sử dụng token hoặc phí API cao hơn mức dự tính.

`subscribe()` thường **không đợi stream hoàn tất**; nó có thể khởi động một tác vụ bất đồng bộ rồi trả về. Vì thế log và phản hồi HTTP có thể chạy xen kẽ, khiến thứ tự message càng khó dự đoán.

### 5.2. Cách đúng: quan sát ngay trên luồng trả về

~~~java
Flux<String> answer = service.answer(conversationId, question);

return answer
        .doOnSubscribe(subscription ->
                log.debug("subscriber attached"))
        .doOnNext(chunk ->
                metrics.incrementChunkCount())
        .doOnError(error ->
                log.warn("stream failed: {}",
                        error.getClass().getSimpleName()))
        .doFinally(signal ->
                log.debug("stream terminated: {}", signal));
~~~

`metrics` là đối tượng ghi metric do ứng dụng tự cung cấp, không phải API Spring AI mặc định. Quan trọng nhất là code **không tạo subscriber phụ**. Các operator được thực thi khi **subscriber chính** của HTTP route đăng ký và nhận tín hiệu.

**Không log nguyên prompt, chunks hoặc token bí mật.** Khi nhiều người dùng chia sẻ hạ tầng, nên dùng correlation ID được sinh phía máy chủ để liên kết các metric mà không ghi lộ message.

## 6. Vai trò của StreamAdvisor và nextStream

Ở tầng Spring AI, một **StreamAdvisor** nhận request và `StreamAdvisorChain`, sau đó dùng:

~~~java
Flux<ChatClientResponse> downstream = chain.nextStream(request);
~~~

Kết quả ở tầng Advisor là **`Flux<ChatClientResponse>`**, trong khi code gọi `chatClient.prompt().stream().content()` thường nhận **`Flux<String>`**. Hai luồng liên quan nhưng **khác kiểu dữ liệu**.

Một Advisor chỉ ghi nhận lifecycle:

~~~java
import java.util.concurrent.atomic.AtomicLong;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import reactor.core.publisher.Flux;

public final class StreamLifecycleAdvisor implements StreamAdvisor {

    private static final Logger log =
            LoggerFactory.getLogger(StreamLifecycleAdvisor.class);

    @Override
    public String getName() {
        return "stream-lifecycle";
    }

    @Override
    public int getOrder() {
        return 50;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain) {

        // Chỉ gọi phần tử tiếp theo một lần ở tầng cấu trúc chain.
        Flux<ChatClientResponse> source = chain.nextStream(request);

        // Đồng hồ và counter riêng cho từng subscription.
        return Flux.defer(() -> {
            long startedAt = System.nanoTime();
            AtomicLong chunks = new AtomicLong();

            return source
                    .doOnSubscribe(s ->
                            log.debug("AI stream subscribed"))
                    .doOnNext(response ->
                            chunks.incrementAndGet())
                    .doOnError(error ->
                            log.warn("AI stream error: {}",
                                    error.getClass().getSimpleName()))
                    .doFinally(signal ->
                            log.debug(
                                    "AI stream signal={}, chunks={}, elapsedNs={}",
                                    signal,
                                    chunks.get(),
                                    System.nanoTime() - startedAt));
        });
    }
}
~~~

**Giải thích thiết kế:**

1. `nextStream(request)` được gọi **một lần trong một lần thực thi `adviseStream`**, tránh việc tự lặp chain ở mã của Advisor.
2. `Flux.defer` cung cấp **thời điểm bắt đầu và bộ đếm riêng cho từng subscription** khi Publisher ở phía dưới được đăng ký.
3. `doOnNext` đếm các **ChatClientResponse item**, không phải số token chính xác.
4. `doFinally` quan sát complete/error/cancel mà không phải subscribe riêng.
5. Nếu cùng Publisher được đăng ký hai lần, các nhánh `defer` và metric có thể chạy hai lần. **Advisor này chỉ quan sát, không biến nguồn lạnh thành nguồn dùng chung.**

**Giới hạn:** các phiên bản Spring AI có thể xây dựng phần chain và các bước chuẩn bị ở các thời điểm khác nhau. Nếu downstream có side effect ngay trong `nextStream` khi assembly, code đo thời gian phía trên sẽ không bao phủ bước ấy. Muốn đánh giá chính xác độ trễ end-to-end, hãy dùng observability ở tầng request/client và kiểm thử theo phiên bản thực tế.

## 7. Khi Memory Advisor tham gia streaming

Trong một yêu cầu hội thoại có memory, pipeline điển hình là:

~~~mermaid
sequenceDiagram
    participant H as HTTP Subscriber
    participant A as Memory Advisor
    participant R as ChatMemoryRepository
    participant L as ChatModel
    H->>A: subscribe()
    A->>R: Đọc lịch sử theo conversationId
    R-->>A: Messages
    A->>L: ChatModel.stream(prompt)
    L-->>A: onNext(chunk 1)
    A-->>H: onNext(chunk 1)
    L-->>A: onNext(chunk 2), ...
    A-->>H: onNext(chunk 2), ...
    L-->>A: onComplete
    Note over A,R: Xử lý lưu thông điệp theo chính sách/version
    A-->>H: onComplete
~~~

Đây là **mô hình khái niệm**, không phải cam kết Spring AI luôn ghi đúng lúc `onComplete`. Có Advisor ghi USER trước khi gọi mô hình, có bước tập hợp ASSISTANT text hoặc cập nhật lịch sử khi hoàn tất; đường lỗi/hủy có thể tạo trạng thái khác. Điều quyết định là **mỗi lần thực thi lại pipeline có thể làm lặp các side effect**.

### 7.1. Cùng conversation ID, hai subscription

Giả sử:

~~~java
Flux<String> answer = service.answer("conv-01", "Giải thích Java record.");

// Hai subscriber độc lập:
answer.subscribe(chunk -> consumeForAudit(chunk));
answer.subscribe(chunk -> sendToClient(chunk));
~~~

Với nguồn lạnh, bạn có thể có hai lần đọc lịch sử và hai lần sinh câu trả lời. Nếu Memory Advisor ghi USER/ASSISTANT trên mỗi lần thực thi, repository có thể chứa thông điệp lặp hoặc thay đổi thứ tự. **Không khẳng định chắc chắn rằng mọi implementation luôn ghi đúng bốn message**: phụ thuộc Advisor, backend, cửa sổ, lỗi và đồng thời.

Điểm nguy hiểm hơn là **hai lần xử lý cùng một ID diễn ra song song**. Cả hai có thể đọc cùng lịch sử ban đầu rồi ghi kết quả vào cùng repository; thứ tự câu trả lời, số message và thao tác cập nhật có thể không còn phản ánh đúng một lượt do người dùng tạo ra.

### 7.2. MessageWindowChatMemory không chống subscribe lặp

`MessageWindowChatMemory.maxMessages(20)` giới hạn cửa sổ theo số message và chính sách giữ nguyên lượt, **không phải bộ lọc dedup theo request ID**. Nếu lịch sử có bản sao, cửa sổ có thể chứa ít thông tin hữu ích hơn. Việc giảm maxMessages để giảm token không sửa được nguyên nhân gọi upstream nhiều lần.

### 7.3. Vector Store cũng có thể bị đọc hoặc ghi nhiều lần

Khi ứng dụng dùng `VectorStoreChatMemoryAdvisor` hoặc pipeline semantic memory riêng, một lượt thực thi lại có thể:

- gọi EmbeddingModel lại cho câu hỏi hoặc nội dung mới;
- thực hiện thêm một lần similarity search;
- tạo Document mới hoặc ghi lại Document có ID khác;
- tăng chi phí index và có thể đưa các bản ghi trùng vào kết quả truy xuất.

Nếu chức năng tạo semantic memory từ lượt chat được tách thành service có idempotency theo `turnId`, việc thực thi lại có thể được xử lý an toàn hơn. **Đừng dùng `Flux.cache()` như giải pháp duy nhất để chống trùng lâu dài**; cache là cơ chế phân phối tín hiệu trong một vòng đời Publisher, không phải sổ cái giao dịch.

### 7.4. Lưu ý phiên bản Spring AI

Các ví dụ `ChatMemory.CONVERSATION_ID` và `MessageChatMemoryAdvisor` minh họa API ChatMemory của Spring AI 1.x/2.0. **Từ Spring AI 2.1, ChatMemory và MessageChatMemoryAdvisor được đánh dấu deprecated**, hướng chuyển đổi là **Session Memory** với `SessionService` và Session Advisor. Hãy dùng đúng API của phiên bản dự án; không trộn mã ví dụ 1.x và 2.1 mà không đối chiếu migration guide. **Dù đổi backend memory, quy tắc Reactive Streams vẫn giữ nguyên:** một publisher lạnh được resubscribe vẫn có thể thực hiện lại upstream và các side effect.

## 8. Retry và repeat cũng có thể làm tăng số subscription

### 8.1. retry resubscribe khi gặp lỗi

~~~java
Flux<String> stream = service.answer(conversationId, question)
        .retry(1);
~~~

`retry(1)` cho phép **một lần thử lại khi upstream báo lỗi**, tức có thể tạo **tối đa hai lượt subscription vào nguồn** nếu lần đầu thất bại. Với ChatModel, nó có thể dẫn đến hai yêu cầu mạng và hai vòng xử lý memory. Khi lần đầu đã phát một số chunk trước khi lỗi, retry có thể phát lại dữ liệu từ đầu, tạo **nội dung nối ghép không tự nhiên** trên HTTP nếu không xử lý thiết kế giao thức.

Ví dụ:

~~~text
Subscription 1:
  "Java record la..." -> lỗi mạng

Subscription 2:
  "Record trong Java..." -> hoàn tất

Subscriber có thể thấy:
  "Java record la...Record trong Java..."
~~~

Đó là **hình minh họa rủi ro** của retry sau partial output, không phải kết quả mà model luôn tạo ra.

**Không đặt retry tràn lan quanh `stream().content()`**. Trước khi retry, phải kiểm tra:

1. Lỗi có thực sự tạm thời và có khả năng retry không?
2. Đã có chunk được gửi cho người dùng chưa?
3. Provider có idempotency hoặc request ID cho phép đối chiếu không?
4. Bộ nhớ/VectorStore có thể đã được cập nhật chưa?
5. Tổng deadline, giới hạn lượt thử và chi phí tối đa là bao nhiêu?

Khi cần retry có backoff, Reactor có `retryWhen(Retry.backoff(...))`; **backoff không tự bảo đảm idempotency**.

### 8.2. repeat resubscribe sau khi hoàn tất

~~~java
Flux<String> repeated = service.answer(conversationId, question)
        .repeat(1);
~~~

Với nguồn lạnh, `repeat(1)` có thể **chạy lại một lượt sau khi hoàn tất bình thường**. Nó không chỉ phát lại dữ liệu đã có trong bộ nhớ. Khi source là gọi ChatModel, bạn có thể vô tình phát sinh thêm một request mới cùng câu hỏi.

### 8.3. timeout và cancellation

~~~java
Flux<String> bounded = service.answer(conversationId, question)
        .timeout(java.time.Duration.ofSeconds(45));
~~~

Nếu không có tín hiệu trong khoảng thời gian timeout theo cách operator áp dụng, pipeline có thể báo lỗi và hủy upstream. Tuy vậy, **hủy subscription không cam kết nhà cung cấp đã ngừng tính phí hoặc mọi side effect đã được hoàn tác**. Một số thao tác đã gửi đi hoặc đã lưu có thể không thể đảo ngược.

Vì vậy, phải có **trạng thái lượt** như `STARTED`, `STREAMING`, `COMPLETED`, `FAILED`, `CANCELLED` nếu nghiệp vụ cần đối chiếu chính xác.

## 9. share() và cache() có giải quyết được không?

### 9.1. share() — dùng chung khi nguồn đang phát

~~~java
Flux<String> shared = service.answer(conversationId, question)
        .share();
~~~

Khi nhiều subscriber cùng tham gia **một nguồn đang hoạt động**, `share()` có thể khiến họ nhận chung dữ liệu từ một upstream. Nhưng:

- subscriber đến muộn có thể **bỏ lỡ các chunk đầu**;
- sau khi tất cả subscriber rời đi, có thể hủy upstream;
- sau khi stream kết thúc hoặc bị hủy hết, một subscriber mới có thể **kích hoạt nguồn mới**, tùy lifecycle;
- chia sẻ phản hồi AI cho nhiều người dùng đặt ra câu hỏi **ai có quyền nhận các chunk ấy**.

`share()` hữu ích cho bài toán fan-out chủ động, **không phải thay thế mặc định cho việc trả một HTTP response cho một người dùng**.

### 9.2. cache() — phát lại kết quả đã nhận

~~~java
Flux<String> cached = service.answer(conversationId, question)
        .cache();
~~~

Sau khi bắt đầu tiêu thụ nguồn, `cache()` có thể giữ các item và tín hiệu hoàn tất/lỗi để phát lại cho subscriber đến sau. Nó có thể giúp **không gọi lại upstream** trong vòng đời của đúng **instance Flux** đó.

Tuy nhiên:

- `cache()` **lưu nội dung response trong bộ nhớ**; với stream dài hoặc lượng người dùng lớn có nguy cơ tăng RAM.
- Cache có thể giữ cả **error signal**; một kết quả lỗi đã cache không tự được thử lại.
- Cache sai phạm vi có thể khiến người dùng hoặc tenant khác **nhìn thấy nội dung không thuộc quyền**.
- Nếu mỗi HTTP request tạo một `Flux` mới thì mỗi request vẫn có cache riêng, không có chống trùng xuyên request.
- Cache không thay thế chính sách **idempotency** cho việc lưu ChatMemory, gửi công cụ hoặc ghi Vector Store.

Muốn đặt giới hạn lưu trữ, hãy tìm hiểu overload `cache` với history/TTL và các quy tắc eviction, nhưng cần xác định mục tiêu của sản phẩm và đánh giá tác động lên streaming real-time.

### 9.3. So sánh nhanh các operator

| Operator | Ảnh hưởng thường gặp | Có tự bảo đảm một lượt chat duy nhất không? |
|---|---|---|
| `defer(...)` | Hoãn tạo nguồn tới lúc subscribe, chạy factory cho mỗi subscriber | Không |
| `doOnSubscribe(...)` | Quan sát subscription | Không; không tạo subscriber mới |
| `doOnNext(...)` | Quan sát hoặc biến đổi side-effect trên item | Không; cần tránh I/O nặng |
| `doFinally(...)` | Quan sát complete/error/cancel | Không |
| `retry(n)` | Đăng ký lại khi lỗi | **Không**; có thể gọi model nhiều lần |
| `repeat(n)` | Đăng ký lại sau completion | **Không**; có thể gọi model nhiều lần |
| `share()` | Chia sẻ upstream đang hoạt động | Không; không bảo toàn mọi chunk cho subscriber muộn |
| `cache()` | Giữ và phát lại item/signal trên cùng instance | Không; chỉ giải quyết một số trường hợp phát lại trong vòng đời Publisher |

## 10. WebFlux controller: tránh subscribe thủ công

Một ví dụ controller phù hợp:

~~~java
import org.springframework.http.MediaType;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
@RequestMapping("/api/conversations")
public class ChatStreamController {

    private final StreamingChatService chat;
    private final ConversationAccessService access;

    public ChatStreamController(
            StreamingChatService chat,
            ConversationAccessService access) {
        this.chat = chat;
        this.access = access;
    }

    @GetMapping(
            value = "/{id}/stream",
            produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<String> stream(
            Authentication authentication,
            @PathVariable String id,
            @RequestParam String question) {

        access.requireWriteAccess(authentication, id);

        return chat.answer(id, question)
                .doOnSubscribe(s ->
                        access.recordStreamSubscribed(id))
                .doFinally(signal ->
                        access.recordStreamFinished(id, signal));
    }
}
~~~

`ConversationAccessService` là **dịch vụ ứng dụng tự thiết kế** để kiểm tra quyền và ghi metric, không phải Spring AI API:

~~~java
public interface ConversationAccessService {
    void requireWriteAccess(
            org.springframework.security.core.Authentication actor,
            String conversationId);
    void recordStreamSubscribed(String conversationId);
    void recordStreamFinished(
            String conversationId,
            reactor.core.publisher.SignalType signal);
}
~~~

**Giới hạn ví dụ:** kiểm tra quyền ở controller xảy ra trước khi trả Publisher; nếu quyền có thể thay đổi trong lúc stream chờ được subscribe hoặc đang phát, ứng dụng cần chính sách phiên/lease, kiểm tra lại tại thời điểm phù hợp và xử lý kết quả đến muộn. Nếu `requireWriteAccess` dùng JDBC hoặc I/O blocking trong một hệ WebFlux thuần reactive, phải chuyển tác vụ blocking sang **boundedElastic** hoặc xây API xác thực/DB reactive phù hợp; không được block event-loop.

Trong thực tế, **GET** có thể không phù hợp để tạo một lượt hội thoại có tác dụng ghi bộ nhớ. Sản phẩm có thể dùng **POST** streaming với request body, SSE hoặc một giao thức tương ứng; ví dụ GET nhằm làm rõ quyền sở hữu subscription, không phải hợp đồng REST bắt buộc.

### 10.1. Tại sao không gọi subscribe trong controller?

WebFlux là consumer cuối của `Flux`. Khi controller tự subscribe, nó tạo thêm một consumer **ngoài** pipeline do HTTP framework kiểm soát. Consumer này có thể tiếp tục chạy ngay cả khi kết nối HTTP bị hủy, làm tăng chi phí và gây lệch trạng thái.

Muốn thực hiện một tác vụ audit riêng, hãy dùng **event service/outbox** có hợp đồng rõ ràng hoặc operator tích hợp trên luồng chính, không âm thầm mở subscription thứ hai tới cùng một source AI.

### 10.2. Nếu cần trả nội dung cho UI và ghi transcript?

Không phải ghi transcript bằng:

~~~java
answer.subscribe(transcriptStore::appendChunk); // subscriber phụ
return answer;
~~~

Thay vào đó, nếu được phép và có chiến lược khôi phục khi lỗi, đưa logic ghi vào **một pipeline**:

~~~java
return answer
        .doOnNext(chunk -> transcriptBuffer.append(chunk))
        .doOnComplete(() -> transcriptStore.saveCompleted(
                conversationId, transcriptBuffer.toString()))
        .doOnError(error -> transcriptStore.markFailed(conversationId))
        .doOnCancel(() -> transcriptStore.markCancelled(conversationId));
~~~

`transcriptBuffer` và `transcriptStore` là thành phần ứng dụng minh họa. **Không sử dụng nguyên đoạn này cho production** nếu chưa có buffer độc lập từng subscription, giới hạn dung lượng, kiểm soát concurrent access, quyền lưu và xử lý các lệnh ghi blocking. Các operator `doOn...` chạy trên đường tín hiệu và tác vụ DB đồng bộ có thể chặn luồng; một thiết kế production thường cần **pipeline ghi bất đồng bộ có backpressure, outbox hoặc consumer sự kiện riêng**.

Điểm quan trọng là **không tạo thêm subscription tới chính lời gọi mô hình**. Nếu cần lưu từng chunk, thiết kế sự kiện có `turnId` và số thứ tự thay vì sử dụng một `StringBuilder` chung cho nhiều request.

## 11. Dùng Flux.defer để tách trạng thái từng lượt thực thi

Một lỗi khác là đặt biến mutable ở ngoài Publisher rồi dùng lại qua nhiều subscription:

~~~java
StringBuilder buffer = new StringBuilder();

Flux<String> answer = service.answer(conversationId, question)
        .doOnNext(buffer::append);
~~~

Nếu `answer` có hai subscriber, **cả hai cùng ghi một buffer**. Nội dung có thể lặp, xen kẽ hoặc sai thứ tự; `StringBuilder` cũng không an toàn cho ghi đồng thời.

Để có **buffer riêng mỗi subscription**, tạo nó bên trong `Flux.defer`:

~~~java
Flux<String> answer = Flux.defer(() -> {
    StringBuilder perSubscription = new StringBuilder();

    return service.answer(conversationId, question)
            .doOnNext(perSubscription::append)
            .doOnComplete(() ->
                    log.debug("Completed chars={}",
                            perSubscription.length()));
});
~~~

Điều này tạo **state riêng cho mỗi subscription**, nhưng cũng có nghĩa **mỗi subscriber gọi service.answer riêng**, vẫn có thể tạo nhiều lượt gọi mô hình. `defer` giải quyết vấn đề **state sharing**, không tự giải quyết vấn đề **duplicate execution**.

### 11.1. Thời điểm cấp turn ID

Một cách thiết kế hợp lý:

- **conversation ID** được sinh/quản lý cho toàn bộ cuộc hội thoại.
- **turn ID** được sinh một lần khi server tiếp nhận **lượt logic của người dùng**.
- **attempt ID** có thể sinh riêng cho mỗi lần thử thực thi mô hình.
- Mỗi lần retry/resubscribe cần được gắn lại với cùng turn ID nếu đó là thử lại của cùng một lượt.

Ví dụ metadata nghiệp vụ:

~~~text
conversationId = conv-714
turnId         = turn-b842
attemptId      = attempt-01
status         = STREAMING
~~~

Với idempotency key do client gửi, máy chủ phải xác thực ngữ cảnh sở hữu và ánh xạ key tới đúng user/tenant/turn. Đừng dùng riêng một mã ngẫu nhiên trong `Flux.defer` để suy ra rằng hai lần subscribe thuộc hai lượt khác nhau; nó chỉ định danh **execution attempt**.

## 12. Tính nhất quán khi nhiều lần subscribe

Giả sử memory repository ban đầu có:

~~~text
U1: Tôi đang học Spring AI.
A1: Tôi sẽ giúp bạn.
~~~

Người dùng thực hiện một lượt:

~~~text
U2: Giải thích streaming.
~~~

Nếu ứng dụng tạo **hai subscription** dùng cùng conversation ID, sơ đồ có thể:

~~~mermaid
sequenceDiagram
    participant S1 as Subscriber A
    participant S2 as Subscriber B
    participant M as Memory Repository
    participant L as ChatModel
    par Attempt A
        S1->>M: Đọc lịch sử
        M-->>S1: U1, A1
        S1->>L: U2 + history
    and Attempt B
        S2->>M: Đọc lịch sử
        M-->>S2: U1, A1
        S2->>L: U2 + history
    end
    L-->>S2: A2-B
    S2->>M: Cập nhật lịch sử
    L-->>S1: A2-A
    S1->>M: Cập nhật lịch sử
~~~

Kết quả cuối có thể phụ thuộc implementation: ghi nối thêm, ghi thay danh sách, cắt window theo lượt hoặc tranh chấp cập nhật. **Không thể suy ra chỉ từ `Flux` rằng lịch sử cuối sẽ là U2/A2-A và U2/A2-B theo thứ tự nào**.

### 12.1. Những bất biến nên bảo vệ

Trong ứng dụng có yêu cầu tính đúng đắn cao, nên xác định:

1. Một **turnId** chỉ có một phản hồi được công nhận là kết quả cuối chính thức.
2. Những lần thử lại không âm thầm làm nhân đôi cặp USER–ASSISTANT.
3. Các chunk thuộc cùng một attempt có số thứ tự nếu được lưu.
4. Khi stream lỗi/hủy, dữ liệu chỉ được đánh dấu completed sau khi đạt điều kiện hợp lệ.
5. Quyền với conversation ID được kiểm tra trước mọi thao tác đọc/ghi.
6. Trạng thái tool calls và kết quả bên ngoài có idempotency riêng nếu có hiệu ứng thực.

### 12.2. Không dùng ChatMemory làm sổ cái

`ChatMemory` và `MessageWindowChatMemory` được thiết kế cho **ngữ cảnh mô hình**, không phải nguồn duy nhất để chứng minh số lần gửi yêu cầu hoặc số lần tính phí. Nếu cần audit và chống trùng, dùng registry `turnId`/attempt với trạng thái rõ ràng, lưu transcript hoàn chỉnh theo chính sách và liên kết tới ChatMemory qua conversation ID.

### 12.3. Nhiều instance vẫn cần điều phối

Ngay cả khi dùng JDBC/Redis làm repository chung, hai HTTP request đồng thời có thể cùng đọc lịch sử rồi cùng cập nhật. Shared backend không tự tạo transaction nguyên tử bao trùm **đọc memory → gọi ChatModel → ghi response**. Nếu cần thứ tự tuyệt đối, hãy xét hàng đợi/khóa theo conversation ID, optimistic version hoặc cơ chế điều phối workflow có timeout và khôi phục.

## 13. Backpressure, cancel và chi phí

Reactor hỗ trợ **backpressure**, nhưng không nên giả định mọi provider LLM hoặc kết nối mạng có thể tạm dừng hoàn toàn quá trình sinh khi downstream giảm demand. Cơ chế của adapter/model/provider quyết định việc điều tiết thực tế.

Nếu người dùng đóng tab:

~~~text
Client disconnect
  → HTTP subscription bị cancel (khi framework truyền tín hiệu)
  → có thể hủy upstream
  → có thể không có AssistantMessage hoàn chỉnh
  → chi phí đã phát sinh không tự mất đi
~~~

`cancel` **không phải** `onComplete`. Nếu bạn chỉ lưu transcript hoàn chỉnh khi `doOnComplete`, kết nối bị hủy sẽ không có bản hoàn chỉnh. Nếu ghi từng chunk, bạn cần trạng thái **PARTIAL/CANCELLED** và chính sách có hiển thị nội dung dở dang cho người dùng hay không.

### 13.1. Metric khuyến nghị

| Metric | Giá trị cần hiểu |
|---|---|
| Số request logic | Bao nhiêu lượt người dùng thực sự yêu cầu |
| Số subscription | Bao nhiêu lần Publisher được đăng ký |
| Số attempt gọi model | Bao nhiêu lần thực sự gửi yêu cầu tới provider |
| Số lần memory read/write | Có side effect lặp ngoài thiết kế không |
| Số complete/error/cancel | Phân biệt kết quả từng attempt |
| Time to first chunk | Độ trễ đến dữ liệu đầu tiên |
| Tổng thời gian stream | Độ trễ toàn lượt |
| Token/cost từ provider | Chi phí thật nếu provider cung cấp usage đáng tin |
| Kết quả dedup theo turnId | Có loại được retry trùng hay không |

Đừng coi `onNext` count là token count: một chunk có thể gồm nhiều ký tự/token, một số chunk có thể chứa metadata hoặc phản hồi rỗng.

### 13.2. Quyền riêng tư khi log streaming

Log `conversationId`, `userId`, prompt và content có thể tiết lộ dữ liệu. Hãy dùng correlation ID không nhạy cảm, metric tổng hợp và chính sách truy cập log. Không log raw chunk chỉ để đếm lượt subscribe; `doOnSubscribe` và counter là đủ.

## 14. Kiểm thử đơn vị bằng StepVerifier

`reactor-test` cung cấp `StepVerifier`, cho phép kiểm tra Publisher bằng tín hiệu xác định mà không cần gọi mô hình có phí. Ví dụ JUnit 5 và AssertJ:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class FluxSubscriptionTest {

    @Test
    void eachSubscriptionInvokesColdFactory() {
        AtomicInteger executions = new AtomicInteger();

        Flux<String> cold = Flux.defer(() -> {
            executions.incrementAndGet();
            return Flux.just("chunk-A", "chunk-B");
        });

        assertThat(executions.get()).isZero();

        StepVerifier.create(cold)
                .expectNext("chunk-A", "chunk-B")
                .verifyComplete();

        assertThat(executions.get()).isEqualTo(1);

        StepVerifier.create(cold)
                .expectNext("chunk-A", "chunk-B")
                .verifyComplete();

        assertThat(executions.get()).isEqualTo(2);
    }
}
~~~

Test này chứng minh **hai subscription thực thi factory hai lần** đối với nguồn `Flux.defer`. Nó chưa chứng minh một ChatClient cụ thể gọi nhà cung cấp bao nhiêu lần; cần thêm integration test ở tầng ChatModel/Advisor để kiểm chứng hành vi đó.

### 14.1. Kiểm tra cache sau khi hoàn tất

~~~java
@Test
void cacheReplaysWithoutSecondSourceSubscription() {
    AtomicInteger executions = new AtomicInteger();

    Flux<String> cached = Flux.defer(() -> {
        executions.incrementAndGet();
        return Flux.just("A", "B");
    }).cache();

    StepVerifier.create(cached)
            .expectNext("A", "B")
            .verifyComplete();

    StepVerifier.create(cached)
            .expectNext("A", "B")
            .verifyComplete();

    assertThat(executions.get()).isEqualTo(1);
}
~~~

Đây là phép thử **cơ chế cache với dữ liệu ngắn, cố định**. Trong sản phẩm, cache toàn bộ nội dung AI có thể giữ dữ liệu nhạy cảm trong RAM và không tự bảo đảm chống trùng giữa các HTTP request khác nhau.

### 14.2. Kiểm tra cancellation

~~~java
import java.util.concurrent.atomic.AtomicReference;
import reactor.core.publisher.SignalType;

@Test
void doFinallyObservesCancellation() {
    AtomicReference<SignalType> lastSignal =
            new AtomicReference<>();

    Flux<String> source = Flux.<String>never()
            .doFinally(lastSignal::set);

    StepVerifier.create(source)
            .thenCancel()
            .verify();

    assertThat(lastSignal.get())
            .isEqualTo(SignalType.CANCEL);
}
~~~

`Flux.never()` không phát item hay hoàn tất, nên test quyết định hủy subscription một cách chủ động. **Không dùng timer để đoán khi nào model trả chunk** trong unit test của semantics cancel.

### 14.3. Test retry thực thi nguồn nhiều lần

~~~java
@Test
void retryResubscribesOnError() {
    AtomicInteger executions = new AtomicInteger();

    Flux<String> source = Flux.defer(() -> {
        if (executions.incrementAndGet() == 1) {
            return Flux.error(
                    new IllegalStateException("temporary"));
        }
        return Flux.just("recovered");
    });

    StepVerifier.create(source.retry(1))
            .expectNext("recovered")
            .verifyComplete();

    assertThat(executions.get()).isEqualTo(2);
}
~~~

Test cho thấy `retry(1)` có thể đăng ký lại upstream. Trong ứng dụng AI, hãy gắn **attemptId** và chỉ retry khi nghiệp vụ cho phép; không giả định hai lần gọi mô hình hoặc tool luôn an toàn.

**Ghi chú về dependency:** các đoạn test dùng JUnit Jupiter, AssertJ và `reactor-test`. Thêm dependency `reactor-test` ở scope test khi dự án chưa có. Các phép thử không cần gọi ChatModel.

## 15. Kiểm thử tích hợp với ChatClient và Memory Advisor

Sau unit test Reactor, tạo một **ChatModel giả lập** có thể đếm số lần thực thi stream và phát dữ liệu xác định. Đăng ký **MessageChatMemoryAdvisor** với `MessageWindowChatMemory` và repository test. Không gửi request thật tới provider nếu chỉ muốn kiểm tra lifecycle.

### 15.1. Các tình huống cần bao phủ

| Ca kiểm thử | Thao tác | Điều cần quan sát |
|---|---|---|
| Assembly | Chỉ tạo `Flux`, chưa subscribe | Số lần model execution, repository read/write thực tế |
| Một subscription | Một subscriber tiêu thụ hết | Số lần gọi model và trạng thái lưu |
| Hai subscription | Subscribe lần lượt cùng Flux lạnh | Có lần thực thi thứ hai hay không; không đoán từ tên class |
| Hai subscription đồng thời | Cùng conversation ID | Sự thay đổi thứ tự, side effect và race |
| Log đúng bằng operator | `doOnNext/doFinally` rồi trả Flux | Không có subscriber phụ |
| Controller tự subscribe | Một subscriber phụ + HTTP subscriber | Phát hiện lời gọi lặp và ngăn anti-pattern |
| Retry trên lỗi trước chunk | `retry(1)` | Có thêm attempt và chính sách dedup |
| Retry sau khi phát chunk | Phát partial rồi lỗi | Không gửi câu trả lời ghép sai ngoài chủ đích |
| Client cancel | Hủy ở chunk đầu | Không tuyên bố đã hoàn tất, xử lý partial |
| Cache một instance | Subscribe hai lần sau complete | Đánh giá phát lại, retention, bảo mật |
| Hai tenant khác nhau | Cố tình dùng ID không thuộc quyền | Bị từ chối trước memory retrieval |

**Không đặt kỳ vọng cứng** “một request luôn có chính xác một lệnh add”: Advisor, repository và phiên bản Spring AI có thể chia logic ghi thành nhiều thao tác. Hãy dùng **baseline với một subscription**, sau đó so sánh trước/sau khi thêm subscriber thứ hai.

### 15.2. Instrument repository hoặc model

Bạn có thể bọc ChatMemory hoặc một ChatModel fake để đếm `get/add/stream`. Nếu kiểm thử chỉ muốn đếm lệnh ở repository, hãy đảm bảo hành động **đọc lại kết quả để assert** không vô tình làm tăng biến đếm. Dùng bộ đếm theo **conversationId và turnId**, không dùng tổng số request chung khi các test chạy song song.

### 15.3. Kiểm tra StreamAdvisor thực sự chạy

Lưu ý Spring AI có hai nhánh:

- `CallAdvisor.adviseCall(..., CallAdvisorChain)` cho `call()`;
- `StreamAdvisor.adviseStream(..., StreamAdvisorChain)` cho `stream()`.

Một Advisor chỉ triển khai **CallAdvisor** không tự động quan sát mọi stream. Nếu muốn đo lifecycle streaming, hãy dùng **StreamAdvisor** hoặc observability phù hợp và gắn đúng vào ChatClient.

## 16. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Model bị gọi hai lần dù người dùng chỉ gửi một lượt | Có `subscribe()` thủ công và WebFlux lại subscribe | Trả một Flux duy nhất, chỉ quan sát bằng operator |
| Log và UI nhận văn bản khác nhau | Hai cold subscriptions độc lập | Không tạo subscriber phụ; gắn log trên luồng UI |
| Lịch sử USER/ASSISTANT xuất hiện hai lần | Retry/resubscribe, đăng ký Memory Advisor trùng hoặc ghi thủ công | Tách nguyên nhân, thêm turnId/idempotency |
| Prompt dài hơn bình thường | Lịch sử hoặc vector memory bị đọc/chèn lặp | Kiểm tra subscription và Advisor chain |
| Timeout nhưng provider vẫn tính phí | Hủy stream không đảo ngược công việc đã bắt đầu | Theo dõi usage thực tế, deadline và chính sách cancel |
| Không ghi AssistantMessage khi client disconnect | Luồng bị cancel trước khi hoàn tất | Thiết kế trạng thái partial/cancel; kiểm tra Advisor/version |
| `retry` tạo câu trả lời bị ghép nối | Partial output đã phát trước lỗi | Retry trước khi phát hoặc protocol có attempt/replace rõ ràng |
| `cache` gây tăng bộ nhớ | Giữ các chunk không giới hạn | Không cache tùy tiện, đặt scope và giới hạn |
| `share()` làm client mới thiếu đoạn đầu | Subscriber đến muộn trong hot stream | Dùng replay có chính sách nếu fan-out thực sự cần |
| Viết log nặng làm stream chậm | I/O blocking trong `doOnNext` | Dùng metric nhẹ, xử lý blocking trên scheduler/hệ sự kiện riêng |
| Count subscription không giống count token | Một chunk không phải một token | Dùng thông tin usage từ provider |
| Hai request ghi cùng ID mất thứ tự | Repository dùng chung không tự điều phối turn | Serial hóa theo conversation ID hoặc version/queue |
| Người dùng khác nhận content cache | Cache chia sẻ sai phạm vi | Cache theo actor/tenant, kiểm tra quyền, tránh chia sẻ bí mật |

## 17. Bài thực hành

### Bài 1 — Dự đoán số lần chạy

Cho:

~~~java
AtomicInteger counter = new AtomicInteger();
Flux<Integer> stream = Flux.defer(() ->
        Flux.just(counter.incrementAndGet()));

stream.subscribe(System.out::println);
stream.subscribe(System.out::println);
~~~

Hãy dự đoán các giá trị được in và số cuối của counter. Giải thích điều gì thay đổi nếu thay `Flux.defer` bằng `Flux.just(counter.incrementAndGet())`.

**Tiêu chí đạt:** phân biệt được tính toán **eager** ở assembly với thực thi **lazy** khi subscription.

### Bài 2 — Phát hiện subscription phụ

Cho controller:

~~~java
Flux<String> answer = service.answer(id, question);
answer.subscribe(log::info);
return answer;
~~~

Hãy sửa để vẫn có metric thời gian, số chunk và lỗi nhưng **không tạo subscriber thứ hai**. Không ghi nguyên nội dung người dùng vào log.

**Tiêu chí đạt:** dùng `doOnSubscribe`, `doOnNext`, `doOnError` và `doFinally`; một consumer HTTP duy nhất.

### Bài 3 — So sánh retry và cache

Viết test `StepVerifier` cho `Flux.defer` có đếm số lần chạy. Thử `retry(1)` khi lỗi lần đầu và `cache()` sau khi source hoàn tất, rồi so sánh counter.

**Tiêu chí đạt:** hiểu rằng retry có thể **thực thi lại nguồn**, còn cache phát lại trên **cùng instance** mà không đồng nghĩa chống trùng xuyên HTTP requests.

### Bài 4 — Cancellation

Dùng `Flux.never()` kết hợp `doFinally` và `StepVerifier.thenCancel()`. Sau đó thiết kế một stream test phát hai chunk rồi bị hủy, mô tả trạng thái transcript cần lưu.

**Tiêu chí đạt:** phân biệt `CANCELLED` với `COMPLETED`, không tự ghi một AssistantMessage hoàn chỉnh khi chưa có dữ liệu đầy đủ.

### Bài 5 — ChatMemory với hai subscription

Tạo ChatClient streaming bằng ChatModel giả lập, gắn **MessageChatMemoryAdvisor** với repository RAM. Gửi một lượt bằng một Flux và đăng ký hai lần; đếm số lần gọi model, `get/add` và message còn trong window.

**Tiêu chí đạt:** nêu được hành vi **quan sát được ở phiên bản đang chạy**, thay vì dự đoán cứng số message; xác định điểm nào gây lặp.

### Bài 6 — Thiết kế chống trùng xuyên request

Một người dùng nhấn “Gửi” hai lần vì mạng chậm. Thiết kế `turnId` và idempotency key để server không tự coi đây là hai lượt hợp lệ. Đề xuất cách ghi trạng thái `STARTED/COMPLETED/FAILED` và thời điểm cho phép retry.

**Tiêu chí đạt:** phân biệt một **logical turn** với một hay nhiều **execution attempt**, có kiểm tra tenant/user và kế hoạch phục hồi lỗi.

## 18. Câu hỏi tự kiểm tra

1. Tạo đối tượng `Flux` có đồng nghĩa đã gửi request tới ChatModel không?
2. Phân biệt `assembly` và `subscription` bằng một ví dụ có side effect.
3. Vì sao `Flux.defer` phù hợp để mô tả sự khác biệt đó?
4. Hai subscriber vào cold Flux thường tác động thế nào tới upstream?
5. Vì sao kết quả hai lần gọi cùng prompt có thể khác nhau?
6. Nếu controller tự gọi `subscribe()` rồi trả Flux, có thể có bao nhiêu subscriber?
7. `doOnNext` có tạo một subscriber khác không?
8. `doFinally` quan sát những tín hiệu kết thúc nào?
9. Vì sao `onComplete` khác `cancel` với memory và transcript?
10. `retry(1)` có thể dẫn đến bao nhiêu lần subscribe vào nguồn nếu lần đầu lỗi?
11. Vì sao retry sau partial output cần chính sách đặc biệt?
12. `share()` và `cache()` khác nhau về cách phục vụ subscriber đến muộn?
13. Vì sao cache trên một instance Flux không thay thế idempotency xuyên request?
14. Nếu hai subscription dùng cùng conversation ID, tại sao lịch sử có thể sai thứ tự?
15. MessageWindowChatMemory có tự khử trùng theo turnId không?
16. Chỉ đếm `onNext` có đo được token hay chi phí mô hình không?
17. Khi ChatClient có VectorStore Advisor, việc subscribe lặp ảnh hưởng gì tới embedding/search?
18. Một StreamAdvisor khác CallAdvisor ở interface và kiểu kết quả nào?
19. Cần bảo vệ user/tenant ra sao khi chia sẻ hoặc cache một stream AI?
20. Tại sao cần test cả complete, error, cancel và hai subscriptions?

## 19. Tổng kết

**Flux là một Publisher mô tả luồng dữ liệu, không phải một lần thực thi đã được “đóng gói” cố định.** Với **cold Flux**, công việc downstream thường bắt đầu khi có subscription; đăng ký lại có thể chạy lại lời gọi ChatModel và các Advisor. `retry` hoặc `repeat` cũng có thể tạo thêm subscription, còn `share` và `cache` thay đổi cách chia sẻ/phát lại nhưng không tự cung cấp tính đúng đắn nghiệp vụ.

Khi tích hợp **ChatClient streaming** với **ChatMemory** và **Vector Store**, hãy để **một subscriber chính** điều khiển pipeline, quan sát bằng `doOn...` thay vì tạo subscriber phụ, phân biệt `onComplete`/`onError`/`cancel`, và theo dõi **conversationId → turnId → attemptId** nếu cần chống trùng. Với dữ liệu nhạy cảm, phải kiểm tra quyền trước mọi lần truy xuất/lưu và tránh log nội dung hội thoại. Những quyết định này giúp kiểm soát chi phí, tránh ghi nhớ lặp và giữ lịch sử nhất quán khi dùng streaming.

### Tài liệu tham khảo

- [Project Reactor — Hot Versus Cold](https://projectreactor.io/docs/core/release/reference/advancedFeatures/reactor-hotCold.html): cold/hot Publisher, `defer`, `share` và cơ chế subscription.
- [Project Reactor — Reactor Core Features](https://projectreactor.io/docs/core/release/reference/coreFeatures.html): tín hiệu reactive, backpressure và vòng đời Publisher.
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `stream().content()`, Advisor và cấu hình streaming.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): StreamAdvisor, StreamAdvisorChain, `nextStream`, chuỗi xử lý.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): MessageChatMemoryAdvisor, giới hạn cửa sổ và phân biệt memory/history.
- [Reactor Test — StepVerifier](https://projectreactor.io/docs/test/release/api/reactor/test/StepVerifier.html): kiểm thử Publisher, lỗi, hoàn tất và hủy.
