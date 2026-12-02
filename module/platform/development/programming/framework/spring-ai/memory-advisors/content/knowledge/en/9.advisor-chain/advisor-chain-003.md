# StreamAdvisor và StreamAdvisorChain cho lời gọi streaming

## 1. Mục tiêu và bối cảnh

Trong Spring AI, `ChatClient` có thể trả lời một lần bằng `.call()` hoặc phát dần kết quả bằng `.stream()`. Với streaming, người dùng thấy những phần câu trả lời đầu tiên khi mô hình vẫn đang sinh phần tiếp theo. Vì vậy, các thao tác bổ sung như nạp lịch sử hội thoại, truy xuất thông tin từ Vector Store, kiểm tra dữ liệu, đo độ trễ và ghi memory phải tham gia **luồng phản ứng** thay vì giả định luôn có một câu trả lời hoàn chỉnh ngay lập tức.

Trong module **SPRING_AI_MEMORY_ADVISORS**, bài học thuộc chương **Chuỗi Advisor** này giải thích vai trò của hai giao diện `StreamAdvisor` và `StreamAdvisorChain`. Sau bài học, bạn có thể:

- Phân biệt `CallAdvisor`/`CallAdvisorChain` với `StreamAdvisor`/`StreamAdvisorChain`.
- Giải thích vì sao `adviseStream(...)` trả về `Flux<ChatClientResponse>` và `nextStream(...)` tiếp tục chuỗi advisor.
- Hiểu thứ tự advisor ở chiều request và chiều response, gồm cách xử lý từng phần dữ liệu và tín hiệu hoàn tất/lỗi/hủy.
- Tự viết một advisor đo số phần tử và thời gian của luồng, sau đó gắn vào `ChatClient.Builder`.
- Kết hợp streaming với `MessageChatMemoryAdvisor`, `ChatMemoryRepository` và `conversationId`.
- Tránh các lỗi phổ biến liên quan đến blocking, mất dữ liệu do hủy stream, ghi log nhạy cảm, tool calling và cập nhật đồng thời.

**Lưu ý phiên bản:** Các giao diện `StreamAdvisor` và `StreamAdvisorChain` có mặt trong API Advisor ổn định từ Spring AI 1.0.0 và tiếp tục được dùng ở Spring AI 2.x. Từ **Spring AI 2.1.0**, nhóm `ChatMemory`/`ChatMemoryRepository` và `MessageChatMemoryAdvisor` đã bị đánh dấu *deprecated*, dự kiến bỏ ở 3.0.0; dự án mới nên xem **Session Memory**. Việc chuyển memory sang API mới **không làm thay đổi ý nghĩa nền tảng của chuỗi streaming advisor** được trình bày trong bài.

## 2. Streaming là gì trong `ChatClient`?

Một lời gọi đồng bộ trả lại dữ liệu khi request đã hoàn tất:

```java
String answer = chatClient.prompt()
        .user("Giải thích StreamAdvisor trong Spring AI.")
        .call()
        .content();
```

Với streaming:

```java
import reactor.core.publisher.Flux;

Flux<String> chunks = chatClient.prompt()
        .user("Giải thích StreamAdvisor trong Spring AI.")
        .stream()
        .content();
```

`Flux<String>` mô tả luồng các phần nội dung được phát ra theo thời gian. Nó **không phải** một `String` đã sinh xong và cũng không phải bảo đảm mỗi phần tử tương ứng một từ hoặc một token. Nhà cung cấp có thể phát các delta rất ngắn, các mảnh dài hơn hoặc nhiều sự kiện đặc thù.

`ChatClient` cung cấp một số mức kết quả:

| Cách gọi | Kiểu kết quả | Khi nào sử dụng |
| --- | --- | --- |
| `.call().content()` | `String` | Cần nội dung hoàn chỉnh cho xử lý đồng bộ. |
| `.stream().content()` | `Flux<String>` | Cần phát dần text cho giao diện hoặc SSE. |
| `.stream().chatResponse()` | `Flux<ChatResponse>` | Cần các sự kiện mô hình có metadata; dữ liệu có thể là những phần phản hồi. |
| `.stream().chatClientResponse()` | `Flux<ChatClientResponse>` | Cần cả `ChatResponse` và ngữ cảnh advisor của `ChatClient`. |

`StreamAdvisor` hoạt động ở mức **`ChatClientResponse`**, ngay cả khi phía người dùng cuối chỉ gọi `.stream().content()`. Framework sẽ chuyển các phản hồi đó thành dữ liệu phù hợp với terminal operation của `ChatClient`.

## 3. Bốn giao diện quan trọng trong Advisor API

Hai cơ chế đồng bộ và streaming có giao diện khác nhau:

```java
// Rút gọn chữ ký chuẩn của Spring AI Advisor API.

public interface CallAdvisor extends Advisor {
    ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain);
}

public interface CallAdvisorChain extends AdvisorChain {
    ChatClientResponse nextCall(ChatClientRequest request);
    List<CallAdvisor> getCallAdvisors();
}

public interface StreamAdvisor extends Advisor {
    Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain);
}

public interface StreamAdvisorChain extends AdvisorChain {
    Flux<ChatClientResponse> nextStream(ChatClientRequest request);
    List<StreamAdvisor> getStreamAdvisors();
}
```

Đây là **chữ ký minh họa**, không phải một tệp Java để biên dịch riêng: các giao diện thực tế còn có quan hệ kế thừa và các phương thức khác theo phiên bản. `Advisor` yêu cầu `getName()` và `getOrder()`; `ChatClientRequest` chứa prompt chưa được niêm phong và ngữ cảnh advisor, còn `ChatClientResponse` giữ phản hồi và ngữ cảnh dùng chung.

| Đặc điểm | `CallAdvisor` | `StreamAdvisor` |
| --- | --- | --- |
| Phương thức chính | `adviseCall(request, chain)` | `adviseStream(request, chain)` |
| Chuyển đến advisor kế tiếp | `chain.nextCall(request)` | `chain.nextStream(request)` |
| Kiểu trả về | Một `ChatClientResponse` | `Flux<ChatClientResponse>` |
| Xử lý kết quả | Một phản hồi sau khi hoàn tất | Nhiều sự kiện `onNext`, rồi `onComplete` hoặc `onError`; có thể bị `cancel`. |
| Dùng cho | `.call()` | `.stream()` |
| Nguy cơ thường gặp | Blocking và xử lý response quá chậm | Chặn event loop, gom toàn bộ stream, bỏ qua cancellation hoặc đọc nhầm chunk là kết quả cuối. |

**Một advisor chỉ triển khai `StreamAdvisor` sẽ không tự chạy trong đường đi `.call()`.** Nếu muốn một chức năng như logging hoặc kiểm tra policy dùng được ở cả hai đường đi, hãy triển khai cả `CallAdvisor` và `StreamAdvisor`, hoặc dùng một abstraction của framework có hỗ trợ hai chế độ.

## 4. `StreamAdvisorChain` điều phối lời gọi ra sao?

Spring AI tạo advisor chain theo các advisor đã đăng ký trên builder và trên request. Mỗi advisor có `getOrder()`: **số nhỏ hơn thực thi trước ở chiều request**. Framework tự bổ sung advisor cuối để gọi `ChatModel`.

```mermaid
sequenceDiagram
    participant U as Người gọi
    participant A as Advisor A (order 0)
    participant B as Advisor B (order 10)
    participant C as Advisor C (order 20)
    participant M as ChatModel
    U->>A: subscribe vào Flux
    A->>B: nextStream(request)
    B->>C: nextStream(request)
    C->>M: gửi prompt streaming
    M-->>C: onNext(chunk 1)
    C-->>B: onNext(chunk 1)
    B-->>A: onNext(chunk 1)
    A-->>U: onNext(chunk 1)
    M-->>C: onNext(chunk 2 ...)
    C-->>B: chuyển chunk
    B-->>A: chuyển chunk
    A-->>U: chuyển chunk
    M-->>C: onComplete
    C-->>B: onComplete
    B-->>A: onComplete
    A-->>U: onComplete
```

Điểm cần hiểu trong sơ đồ:

1. `getOrder()` quyết định **thứ tự logic trong chain**. A chuẩn bị request trước B và C; ở chiều phản hồi, các bước xử lý kết quả của C thực hiện trước B và A.
2. `nextStream(request)` trả về `Flux<ChatClientResponse>` của phần chain còn lại. Advisor có thể gắn thêm operator Reactive như `map`, `doOnNext`, `doOnError`, `doFinally` rồi **trả Flux đó lên trên**.
3. Việc **dựng chain** có thể xảy ra trước subscription, nhưng phần thực thi luồng/model thường bắt đầu khi có **subscription**. Không dùng biểu thức tạo `Flux` để suy ra chắc chắn model đã được gọi; điều đó còn phụ thuộc bên nào subscribe và thời điểm subscription.
4. `getStreamAdvisors()` dùng để xem danh sách advisor thuộc chain; không cần tự duyệt danh sách này để gọi từng advisor. Framework đã đảm nhiệm việc đó.
5. Nếu nhiều advisor cùng `getOrder()`, thứ tự tương đối giữa chúng **không được bảo đảm**. Dành các giá trị khác nhau cho những bước mà thứ tự làm thay đổi kết quả.

Đôi khi advisor cần ngăn một request (ví dụ kiểm tra đầu vào không hợp lệ). Nó có thể không gọi `nextStream` và phải tự quyết định trả luồng gì hoặc báo lỗi. Đây là hành động có chủ đích; **quên gọi `nextStream`** trong advisor bình thường sẽ khiến mô hình không bao giờ được gọi.

## 5. Tự viết `StreamAdvisor`: đo số chunk và thời gian kết thúc

Ví dụ dưới đây đo số `ChatClientResponse` được phát ra và thời gian từ lúc luồng được subscribe đến khi kết thúc, lỗi hoặc bị hủy. Nó không ghi nội dung tin nhắn hay token cá nhân vào log. Phần đo được khởi tạo lại cho **mỗi subscription**.

Tạo `StreamMetricsAdvisor.java`:

```java
package com.example.springai.advisor;

import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.core.Ordered;

import reactor.core.publisher.Flux;

public final class StreamMetricsAdvisor implements StreamAdvisor {

    private static final Logger log =
            LoggerFactory.getLogger(StreamMetricsAdvisor.class);

    @Override
    public String getName() {
        return "StreamMetricsAdvisor";
    }

    @Override
    public int getOrder() {
        // Chạy trước nhiều advisor thông thường ở chiều request.
        return Ordered.HIGHEST_PRECEDENCE + 100;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain) {

        // Chỉ tiếp tục chain một lần cho lời gọi advisor này.
        Flux<ChatClientResponse> downstream = chain.nextStream(request);

        return Flux.defer(() -> {
            long startedNanos = System.nanoTime();
            AtomicInteger chunkCount = new AtomicInteger();

            return downstream
                    .doOnNext(chunk -> chunkCount.incrementAndGet())
                    .doOnError(error ->
                            log.warn("Streaming thất bại: advisor={}, type={}",
                                    getName(), error.getClass().getSimpleName()))
                    .doFinally(signalType -> {
                        long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                                System.nanoTime() - startedNanos);
                        log.info(
                                "advisor={}, signal={}, chunks={}, elapsedMs={}",
                                getName(), signalType,
                                chunkCount.get(), elapsedMs);
                    });
        });
    }
}
```

Giải thích từng phần:

- **`chain.nextStream(request)`:** chuyển yêu cầu cho các advisor phía sau và cuối cùng là model; không gọi `chatModel.stream(...)` trực tiếp trong custom advisor trừ khi thực sự đang thay thế cơ chế chain.
- **`Flux.defer(...)`:** tạo bộ đếm và mốc thời gian mới tại mỗi subscription, tránh chia sẻ bộ đếm giữa các subscriber. Flux downstream được dựng ở mức lời gọi advisor, còn mã đo bên trong defer chỉ chạy khi subscribe.
- **`doOnNext`:** ghi nhận từng phần tử đi qua advisor, không giả định mỗi phần tử là một token hay một message hoàn chỉnh.
- **`doOnError`:** quan sát lỗi mà không tự che giấu hoặc đổi thành phản hồi thành công.
- **`doFinally`:** chạy khi luồng `ON_COMPLETE`, `ON_ERROR` hoặc `CANCEL` theo tín hiệu của Reactor. Chỉ số `elapsedMs` là thời gian quan sát ở tầng subscriber, có thể gồm thời gian chờ tiêu thụ, không phải chính xác riêng thời gian suy luận của model.

`Flux.defer` không khiến một luồng vốn có side effect trở thành tự động idempotent. Nếu người dùng subscribe nhiều lần vào một nguồn cold, yêu cầu model có thể được thực thi nhiều lần, tốn thêm chi phí hoặc ghi memory trùng; quản lý subscription và retry ở tầng API.

**Vì sao tránh `collectList().block()` trong advisor?** Cách đó buộc chờ toàn bộ phản hồi, làm mất lợi ích trả từng chunk và có thể gây deadlock hoặc nghẽn luồng xử lý WebFlux. Khi cần quan sát một phản hồi đã ghép, dùng aggregator chuyên dụng ở mục 8.

## 6. Đăng ký advisor trên `ChatClient.Builder`

Khi có `ChatClient.Builder` do Spring Boot cấu hình, bạn có thể đăng ký advisor mặc định cho các lượt gọi stream.

```java
package com.example.springai.config;

import com.example.springai.advisor.StreamMetricsAdvisor;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class StreamingChatConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder
                .defaultSystem(
                        "Bạn là trợ lý học Spring AI. Giải thích ngắn gọn.")
                .defaultAdvisors(new StreamMetricsAdvisor())
                .build();
    }
}
```

Bean `ChatClient.Builder` thường được tự cấu hình khi có starter `ChatModel` và provider tương ứng. Ví dụ muốn dùng OpenAI ở nhánh Spring AI tương thích có thể khai báo starter `org.springframework.ai:spring-ai-starter-model-openai` và biến môi trường `OPENAI_API_KEY`. Khi chỉ học về chain, có thể dùng `ChatModel` giả trong test và không cần gọi provider.

Trong service, dùng:

```java
import reactor.core.publisher.Flux;

public Flux<String> explain(ChatClient chatClient, String question) {
    return chatClient.prompt()
            .user(question)
            .stream()
            .content();
}
```

Đối với yêu cầu stream, custom advisor sẽ đếm các `ChatClientResponse` xuất hiện trong chuỗi. Nếu đổi sang `.call().content()`, advisor trên **không chạy** vì nó chỉ triển khai `StreamAdvisor`. Đây là khác biệt thường gây hiểu nhầm khi thử một advisor bằng API đồng bộ.

## 7. Kết hợp streaming với `MessageChatMemoryAdvisor`

Trong nhánh Spring AI còn dùng `ChatMemory`, một ứng dụng hội thoại nhiều lượt cần bộ nhớ và advisor để mỗi request biết lịch sử theo `conversationId`. Ví dụ:

```java
package com.example.springai.config;

import com.example.springai.advisor.StreamMetricsAdvisor;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MemoryStreamingConfiguration {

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
                        new StreamMetricsAdvisor(),
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

**Hai cấu hình `StreamingChatConfiguration` và `MemoryStreamingConfiguration` là hai phương án thay thế.** Trong bài thực hành, chỉ dùng cấu hình thứ hai khi muốn bật memory; không copy đồng thời để tạo hai bean `ChatClient` trùng mục đích.

`MessageChatMemoryAdvisor` có trách nhiệm:

1. Từ `ChatMemory.CONVERSATION_ID`, lấy lịch sử của cuộc hội thoại từ `ChatMemory`.
2. Bổ sung các message lịch sử phù hợp vào prompt trước khi gửi tới model.
3. Sau khi phản hồi đã có dữ liệu cần thiết, cập nhật memory qua `ChatMemoryRepository`.

Với **streaming**, các chunk đi dần qua chuỗi advisor, nhưng việc lưu câu trả lời đầy đủ thường cần ghép các mảnh hoặc đợi luồng kết thúc. Hành vi lưu chính xác khi luồng **bị hủy sớm**, khi model trả lỗi hoặc có nhiều lượt tool calling phụ thuộc vào phiên bản và cách triển khai advisor. Không được giả định rằng một stream bị hủy đã được ghi nguyên vẹn. Hãy kiểm tra lại `chatMemory.get(conversationId)` sau khi thử hủy.

### Streaming không làm `conversationId` trở nên tùy chọn

Ở các bản Spring AI hiện đại dùng `MessageChatMemoryAdvisor`, mỗi request vẫn cần:

```java
import org.springframework.ai.chat.memory.ChatMemory;

Flux<String> response = chatClient.prompt()
        .user("Hãy nhớ rằng tôi đang học Spring AI.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .stream()
        .content();
```

`conversationId` phải thuộc về người dùng/tenant đã xác thực. Không dùng một giá trị cố định chung cho tất cả người dùng và không coi ID do phía client truyền là bằng chứng sở hữu hội thoại.

## 8. Khi cần biết toàn bộ câu trả lời: `ChatClientMessageAggregator`

Một advisor có thể cần đo metadata của phản hồi hoàn chỉnh, chẩn đoán finish reason hoặc ghi thống kê sau khi model kết thúc. Nếu chỉ xử lý riêng từng chunk, dữ liệu có thể thiếu hoặc bị chia thành nhiều mảnh. Spring AI có `ChatClientMessageAggregator` tại package `org.springframework.ai.chat.client` để tạo **bản tổng hợp phục vụ quan sát** trong lúc vẫn chuyển các chunk gốc cho subscriber.

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClientMessageAggregator;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import reactor.core.publisher.Flux;

public final class AggregateObservingAdvisor implements StreamAdvisor {

    private static final Logger log =
            LoggerFactory.getLogger(AggregateObservingAdvisor.class);

    @Override
    public String getName() {
        return "AggregateObservingAdvisor";
    }

    @Override
    public int getOrder() {
        return 0;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain) {

        Flux<ChatClientResponse> chunks = chain.nextStream(request);

        return new ChatClientMessageAggregator()
                .aggregateChatClientResponse(chunks, aggregated -> {
                    // Callback chỉ quan sát; không sửa câu trả lời từ đây.
                    log.info("Đã tổng hợp phản hồi streaming.");
                });
    }
}
```

Vì sao cách này phù hợp hơn `collectList()`? Aggregator **chuyển tiếp các phần tử gốc**, đồng thời tạo phản hồi tổng hợp cho callback; UI vẫn có thể nhận kết quả dần. Nếu cần thay đổi response thực sự, phải dùng các operator thích hợp trên `Flux<ChatClientResponse>`, không sửa object nhận trong callback chỉ đọc.

**Giới hạn:** Aggregator phục vụ ghép các mảnh của một luồng phản hồi; không biến mọi stream có nhiều vòng model/tool call thành bản ghi transcript nghiệp vụ chính xác. Khi stream lỗi hoặc bị cancel, không giả định callback đã chạy với phản hồi hoàn chỉnh. Tránh lưu dữ liệu khách hàng hoặc toàn bộ nội dung trả lời trong log. Muốn lưu đầy đủ chuỗi tool, cần chiến lược tool loop/session memory phù hợp và kiểm tra cụ thể.

## 9. Giao tiếp HTTP streaming: một ví dụ SSE

Với Spring WebFlux, controller có thể trả `Flux<String>` và khai báo `text/event-stream` để client nhận được dữ liệu theo thời gian.

```java
package com.example.springai.web;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;
import reactor.core.publisher.Flux;

@RestController
@RequestMapping("/api/chat")
public class StreamingController {

    private final ChatClient chatClient;

    public StreamingController(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public record StreamRequest(String conversationId, String message) {}

    @PostMapping(
            value = "/stream",
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    public Flux<String> stream(@RequestBody StreamRequest input) {
        if (input == null
                || input.conversationId() == null
                || input.conversationId().isBlank()
                || input.message() == null
                || input.message().isBlank()) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST,
                    "conversationId và message không được để trống");
        }

        // Trong hệ thống thật: xác thực và kiểm tra chủ sở hữu ID tại đây.
        return chatClient.prompt()
                .user(input.message())
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID,
                        input.conversationId()))
                .stream()
                .content();
    }
}
```

Thử bằng `curl`:

```bash
curl -N -X POST "http://localhost:8080/api/chat/stream" \
  -H "Content-Type: application/json" \
  -H "Accept: text/event-stream" \
  -d '{"conversationId":"demo-stream-01","message":"Tóm tắt Java Streams."}'
```

`-N` yêu cầu curl giảm buffering ở phía client để dễ quan sát các phần dữ liệu khi tới. Nên dùng **POST** cho câu hỏi có nội dung để tránh đưa prompt vào URL và access log; `EventSource` thuần trong trình duyệt chỉ mở GET, vì vậy client gửi POST có thể dùng `fetch` với streaming reader hoặc thư viện SSE phù hợp.

Không phải mọi proxy hoặc gateway đều chuyển tiếp từng event tức thì. Nếu local streaming bình thường nhưng production nhận kết quả một lần ở cuối, kiểm tra buffering, HTTP timeout, compression, keep-alive, khả năng streaming của provider và cài đặt reverse proxy.

## 10. Reactor: backpressure, lỗi, hủy và thread

`Flux` có vòng đời khác với một lệnh gọi trả về `String`:

```mermaid
flowchart TD
    A["subscribe"] --> B["onSubscribe / request(n)"]
    B --> C["onNext: nhận các chunk"]
    C --> D{"Tín hiệu nào xảy ra?"}
    D -->|Còn dữ liệu| C
    D -->|Hoàn tất| E["onComplete"]
    D -->|Lỗi| F["onError"]
    D -->|Client đóng kết nối| G["cancel"]
```

Một số nguyên tắc quan trọng:

- **Backpressure:** Reactor cho phép subscriber thể hiện nhu cầu dữ liệu bằng `request(n)`. Tuy nhiên, không phải nhà cung cấp AI và mọi đường truyền HTTP đều dừng sinh token đúng mức `n`; vẫn cần giới hạn timeout, bộ đệm và khả năng chịu tải.
- **Không block event loop:** Không gọi `.block()`, `.blockLast()` hoặc I/O JDBC đồng bộ ngay trong operator chạy trên Netty event loop. Nếu phải gọi repository hoặc vector store blocking trước lời gọi model, thực hiện ở scheduler phù hợp (ví dụ `Schedulers.boundedElastic()`) hoặc dùng adapter reactive được hỗ trợ.
- **Không gom luồng một cách vô tình:** `.collectList()`, `.reduce()` hoặc `.collect(Collectors.joining())` chỉ phát kết quả sau khi nhận toàn bộ; nếu dùng ở đường trả SSE, người dùng không còn trải nghiệm streaming.
- **Bảo toàn thứ tự:** `map` xử lý phần tử theo thứ tự đến. Dùng `flatMap` để chạy tác vụ bất đồng bộ có thể làm đảo thứ tự phần kết quả; khi cần giữ nguyên, cân nhắc `concatMap` hoặc `flatMapSequential`.
- **Lỗi:** `onErrorResume` nên dùng cho fallback có chủ đích. Không biến lỗi của provider thành luồng rỗng rồi báo thành công, vì client và hệ thống lưu memory có thể hiểu nhầm lượt chat đã hoàn tất.
- **Hủy:** Khi client ngắt kết nối hoặc chuyển trang, subscription có thể bị cancel. `doFinally` giúp quan sát `CANCEL` nhưng không bảo đảm provider ngừng xử lý hoặc tính phí ngay lập tức; không bảo đảm memory đã lưu toàn bộ câu trả lời.
- **Retry:** Subscribe lại một luồng có thể gọi model thêm lần nữa. Retry không điều kiện dễ tăng chi phí, tạo hai câu trả lời khác nhau hoặc ghi memory lặp; chỉ retry theo chính sách có idempotency và trạng thái request phù hợp.

### Khi nào cần đẩy công việc blocking sang scheduler khác?

Giả sử custom advisor phải truy vấn một database đồng bộ hoặc thực hiện tìm kiếm Vector Store dùng API blocking **trước** khi gọi `nextStream`. Khi đó, nên chuyển công việc blocking sang luồng phù hợp, ví dụ:

```java
// Ví dụ ý tưởng: loadContextBlocking phải được tự triển khai
// và trả về ChatClientRequest đã bổ sung ngữ cảnh.
return Mono.fromCallable(() -> loadContextBlocking(request))
        .subscribeOn(Schedulers.boundedElastic())
        .flatMapMany(enrichedRequest -> chain.nextStream(enrichedRequest));
```

Đoạn này minh họa cách bố trí operator, **không phải phương thức có sẵn tên `loadContextBlocking` trong Spring AI**. Việc tăng số thread không giải quyết mọi vấn đề: còn phải kiểm soát số truy vấn song song, timeout, tổng token và thứ tự cập nhật repository. Một API reactive không tự động biến mọi dependency blocking thành non-blocking.

## 11. Thứ tự advisor khi kết hợp memory, RAG và tool calling

Trong thực tế, chain có thể chứa nhiều thành phần:

```text
Request
  -> Telemetry / Authentication / Policy advisor
  -> Memory advisor (lấy lịch sử theo conversationId)
  -> RAG / QuestionAnswerAdvisor (nạp các đoạn liên quan)
  -> ToolCallingAdvisor (nếu model yêu cầu công cụ)
  -> ChatModel streaming

Response chunks
  <- Telemetry
  <- Memory
  <- RAG
  <- Tool loop
  <- ChatModel
```

Đây là sơ đồ khái niệm. **Thứ tự thực tế do `getOrder()` của từng advisor quyết định**, không phụ thuộc thứ tự dòng text ở trên. Ví dụ ở Spring AI 2.0, `MessageChatMemoryAdvisor` mặc định có order `Ordered.HIGHEST_PRECEDENCE + 200`, còn `ToolCallingAdvisor` là `+ 300`. Vì vậy memory nằm **ngoài** tool loop và thường chỉ ghi câu hỏi user cùng câu trả lời assistant cuối. Đặt memory advisor bên trong vòng tool có thể cho nó quan sát những message trung gian, nhưng cần backend hỗ trợ và cách cấu hình đúng phiên bản.

Với streaming, tool calling có thể tạo nhiều vòng model call và nhiều loại event. Không suy ra rằng mỗi `ChatClientResponse` phát ra đều là text người dùng nhìn thấy. Khi cần lưu transcript tool đầy đủ, hãy thử với tool-call ID, arguments và tool results thay vì chỉ kiểm tra `.stream().content()`.

**Dữ liệu được ghi trong memory chưa chắc tương đương những gì UI đã nhận:** người dùng có thể hủy giữa chừng, một tool có thể thất bại hoặc response có thể bị lọc. Ứng dụng nên định nghĩa rõ khi nào một lượt được coi là hoàn tất, ai có quyền retry, và trạng thái nào được phép đưa vào ngữ cảnh lượt sau.

Với dự án trên Spring AI **2.1.0+**, bộ `SessionAdvisors` sử dụng Session Memory, giữ event log và dựng ngữ cảnh từ view của phiên. Khi chuyển đổi, các ý tưởng về order, streaming, cancellation và quan sát response vẫn áp dụng; ví dụ `MessageChatMemoryAdvisor` ở mục 7 được thay theo hướng dẫn migration.

## 12. Bảo mật, chi phí và tính nhất quán của streaming advisor

| Vấn đề | Nguy cơ | Thiết kế nên thực hiện |
| --- | --- | --- |
| Log dữ liệu riêng tư | `doOnNext` ghi toàn bộ response hoặc user prompt vào log | Ghi metrics tổng hợp; lọc/ẩn nội dung nhạy cảm nếu thật sự cần ghi. |
| Conversation lẫn nhau | Hai user dùng chung `conversationId` | Ràng buộc ID với user/tenant và kiểm tra quyền server-side trên mọi request. |
| Cập nhật memory đồng thời | Hai stream cùng một ID hoàn tất lệch thứ tự | Điều phối lượt theo conversation hoặc dùng cơ chế version/transaction. |
| Giới hạn token | Streaming trông có vẻ ngắn nhưng prompt gồm lịch sử và RAG dài | Đo token từ provider; giới hạn lịch sử, RAG, tool output và dự phòng token. |
| Ngắt kết nối | Client cancel nhưng background vẫn dùng tài nguyên | Gắn timeout, metrics hủy, xác định rõ chính sách hoàn tất/lưu lượt. |
| Chi phí retry | Nhiều subscription hoặc retry lặp gọi model | Quản lý lifecycle một request, giới hạn retry và cân nhắc idempotency. |
| Blocking | Gọi database/vector store đồng bộ trên event loop | Chuyển tác vụ blocking sang scheduler thích hợp hoặc dùng API non-blocking. |
| Prompt injection từ lịch sử | Dữ liệu người dùng cũ hoặc tài liệu RAG chứa lệnh giả | Giữ ranh giới vai trò message, không nâng dữ liệu truy xuất thành chỉ dẫn hệ thống. |

Khi đo chất lượng streaming, hãy theo dõi **time-to-first-chunk**, thời gian kết thúc, số chunk, tỷ lệ lỗi, tỷ lệ cancel, model/provider, tổng token và tỷ lệ lưu memory thành công. Thời gian phản hồi đầu tiên và tổng thời gian hoàn tất là hai chỉ số khác nhau. Với `ChatClient` hiện đại, Micrometer Observability cũng có thể cung cấp metrics/traces; cân nhắc sử dụng stack đó trước khi tự ghi toàn bộ dữ liệu request.

## 13. Thực hành kiểm chứng và bài tập

### Bài 1 — Kiểm tra chain và số chunk

Đăng ký `StreamMetricsAdvisor` cùng `ChatClient`. Gửi yêu cầu tạo lời giải thích dài bằng `.stream().content()`. Quan sát các chunk được phát trước khi stream kết thúc. So sánh số chunk trong log với số chuỗi text phát đến UI; chúng có thể khác nhau do tầng chuyển đổi hoặc filter, nên chỉ xem mỗi số liệu trong đúng phạm vi thu thập.

### Bài 2 — Đổi thứ tự advisor

Viết thêm một `StreamAdvisor` có `getOrder() == 10`, ghi log khi bắt đầu xử lý request và khi nhận `doOnNext`. Đăng ký hai advisor; giải thích vì sao advisor có order nhỏ hơn là lớp ngoài ở chiều request và nhận kết quả sau lớp trong ở chiều response. Thử cho hai advisor cùng order rồi rút ra vì sao không nên phụ thuộc vào thứ tự ngẫu nhiên.

### Bài 3 — Streaming với memory

Dùng `MemoryStreamingConfiguration`, lưu câu “Tôi tên Minh và đang học Spring AI”, sau đó hỏi “Tôi tên gì?” bằng **cùng** `conversationId`. Đọc `ChatMemory.get(id)` sau khi stream hoàn tất để xác nhận lịch sử được lưu. Thử ID khác và kiểm tra dữ liệu không lẫn. Dừng client giữa luồng để quan sát tín hiệu `CANCEL` và xem memory có gì sau đó.

### Bài 4 — Thử lỗi và hủy luồng

Giả lập timeout hoặc provider trả lỗi rồi kiểm tra `onError`, `doFinally` và HTTP error. Bảo đảm hệ thống không báo một lượt đã hoàn tất khi thực tế bị hủy; không lưu câu trả lời rỗng như một kết quả hợp lệ nếu chính sách nghiệp vụ không cho phép.

### Bài 5 — RAG, token và độ trễ

Thêm truy xuất 1 đoạn tài liệu rồi 10 đoạn tài liệu trước khi model phát kết quả. So sánh time-to-first-chunk, token đầu vào và thời gian hoàn tất. Giải thích vì sao `maxMessages` chỉ giới hạn số message trong memory, không giới hạn token của system prompt, tài liệu RAG hay tool results.

### Checklist trước khi đưa vào môi trường thật

- Các advisor có `getName()` rõ ràng, `getOrder()` được chọn có chủ đích; không dựa vào thứ tự đăng ký khi order trùng.
- Custom `StreamAdvisor` truyền request qua `nextStream` đúng một lần trong luồng bình thường và trả về `Flux` cho người gọi.
- Không có `block()` hoặc phép gom toàn bộ stream trên đường trả kết quả sớm cho UI.
- Quan sát riêng `ON_COMPLETE`, `ON_ERROR`, `CANCEL`; hành vi lưu memory đối với từng trường hợp đã được kiểm chứng.
- Quyền truy cập `conversationId` được kiểm tra phía server, tránh ghi nội dung nhạy cảm vào log.
- Retry, tool loop và request song song có quy tắc rõ ràng để không tăng chi phí hoặc làm hỏng lịch sử.
- Khi dùng provider thực tế, có kiểm tra thời gian trả chunk đầu tiên, timeout qua proxy và dung lượng prompt/token.

## 14. Kết luận và tài liệu tham khảo

`StreamAdvisor` cho phép ứng dụng bổ sung logic vào đường đi streaming của `ChatClient` mà vẫn giữ các phần phản hồi đến người dùng theo thời gian. `StreamAdvisorChain` thực hiện việc nối tiếp các advisor theo thứ tự `getOrder()`; custom advisor thường chỉ cần biến đổi hoặc quan sát `Flux` do `chain.nextStream(request)` trả về. Khi kết hợp memory, RAG và công cụ, phải chú ý đặc biệt đến thứ tự xử lý, khả năng hủy, sự khác nhau giữa chunk và phản hồi hoàn chỉnh, cùng tính nhất quán của dữ liệu đã lưu.

- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `StreamAdvisor`, `StreamAdvisorChain`, `adviseStream`, `nextStream`, order và `ChatClientMessageAggregator`.
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `.call()`, `.stream()`, `content()`, `chatResponse()` và `chatClientResponse()`.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageChatMemoryAdvisor`, conversation ID, repository và hướng chuyển sang Session Memory.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): vòng tool calling và vị trí memory advisor.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): thay đổi API và vị trí `ChatClientMessageAggregator`.
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/): subscription, `Flux`, backpressure, error/cancel và scheduler.
