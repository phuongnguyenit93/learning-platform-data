# Luồng xử lý stream từ ChatClient tới StreamAdvisor

> **Chương:** Streaming  
> **Module:** `SPRING_AI_MEMORY_ADVISORS` — quản lý ngữ cảnh hội thoại trong Spring AI bằng `ChatMemory`, `ChatMemoryRepository` và các Advisor gắn với `ChatClient`; thực hành lưu/truy xuất message, giới hạn cửa sổ, bộ nhớ ngữ nghĩa qua Vector Store và kiểm soát quyền riêng tư, chi phí, tính nhất quán.

## 1. Mục tiêu bài học

Sau bài này, bạn có thể:

1. Vẽ được đường đi của một lần gọi `ChatClient.prompt().stream()` từ ứng dụng đến `StreamAdvisorChain`, `ChatModelStreamAdvisor`, `ChatModel.stream(Prompt)` và ngược về người nhận.
2. Phân biệt `Flux<String>`, `Flux<ChatResponse>` và `Flux<ChatClientResponse>`, biết tầng nào cung cấp văn bản, metadata và advisor context.
3. Viết một `StreamAdvisor` có `adviseStream(ChatClientRequest, StreamAdvisorChain)`, gọi `chain.nextStream(request)` và gắn toán tử Reactor theo đúng vòng đời.
4. Giải thích thứ tự `getOrder()` ở hai chiều request/response; dự đoán vị trí của Memory Advisor, RAG Advisor và ToolCallingAdvisor.
5. Hiểu khi nào `BaseAdvisor.before` và `BaseAdvisor.after` được gọi trong streaming; phân biệt tổng hợp phản hồi với xử lý từng chunk.
6. Xử lý trạng thái hoàn tất, lỗi, timeout, cancellation, backpressure và cách tránh block luồng phát phản hồi.
7. Thiết kế phép thử bảo đảm bộ nhớ không bị ghi trùng/ghi thiếu khi stream bị ngắt, và không rò rỉ dữ liệu giữa các `conversationId`.

**Ý chính:** `.stream()` tạo đường xử lý **reactive nhiều phần tử**. `StreamAdvisor` can thiệp vào dòng các `ChatClientResponse`; `ChatClient` có thể chuyển dòng này thành text chunks cho ứng dụng. Việc hoàn tất một đoạn text ở UI **không đồng nghĩa** bộ nhớ JDBC đã lưu xong hoặc mọi bước xử lý đã thành công.

**Giới hạn phiên bản:** Các chữ ký code chính dùng Spring AI 2.0.x và 2.1.x, có đối chiếu với API từ 1.0.0. Tài liệu 2.1 có Session Memory và vòng tool trong advisor chain; các API memory cũ được đánh dấu deprecated. Hãy biên dịch, thử nghiệm theo đúng dependency của dự án; những ví dụ bên dưới không tự yêu cầu một nhà cung cấp LLM cụ thể.

---

## 2. Trải nghiệm của người dùng và luồng thực tế

Một người học Java hỏi:

> “Giải thích `MessageWindowChatMemory` theo từng bước.”

Với lời gọi đồng bộ `call().content()`, client thường nhận một `String` sau khi phần xử lý hoàn tất. Với `stream().content()`, ứng dụng có thể nhận nhiều đoạn văn bản nối tiếp và hiển thị dần.

~~~java
// Đồng bộ: một kết quả khi gọi hoàn tất.
String answer = chatClient.prompt()
        .user("Giải thích MessageWindowChatMemory.")
        .call()
        .content();

// Streaming: một Publisher các đoạn nội dung.
Flux<String> pieces = chatClient.prompt()
        .user("Giải thích MessageWindowChatMemory.")
        .stream()
        .content();
~~~

Ở phía `Flux<String>`, **mỗi phần tử là một đoạn text (chunk)**. Chunk không bắt buộc bằng một token, một từ hay một câu; ranh giới phụ thuộc provider, bộ chuyển đổi và cách ChatClient xử lý response.

### 2.1. Sơ đồ từ API đến provider

~~~mermaid
flowchart TD
    U["Controller / Service tạo prompt"] --> C["ChatClient.prompt().stream()"]
    C --> S["StreamResponseSpec: content() / chatResponse() / chatClientResponse()"]
    S --> A1["StreamAdvisor A, order thấp"]
    A1 --> A2["StreamAdvisor B: memory / retrieval"]
    A2 --> T["ToolCallingAdvisor nếu có"]
    T --> M["ChatModelStreamAdvisor"]
    M --> L["ChatModel.stream(Prompt)"]
    L --> PR["Model provider: phát các phần response"]
    PR --> L
    L --> M
    M --> T
    T --> A2
    A2 --> A1
    A1 --> S
    S --> O["Flux cho SSE/WebFlux/UI"]
~~~

Sơ đồ chỉ diễn tả đường **logic**, không khẳng định tất cả các bước chạy trên cùng thread. Nếu ToolCallingAdvisor gọi mô hình nhiều vòng, phần chain bên trong có thể được đi qua nhiều lần. Một Advisor có thể dừng request hoặc trả dữ liệu mà không gọi model, vì vậy không phải mọi invocation đều đi đến provider.

### 2.2. Đường request và đường response

Khi có ba StreamAdvisor với order 10, 20, 30:

~~~text
Request:
  Advisor A (10) -> Advisor B (20) -> Advisor C (30)
                 -> ChatModelStreamAdvisor -> ChatModel

Response Flux:
  ChatModel -> C -> B -> A -> ứng dụng
~~~

**Order nhỏ hơn xử lý request sớm hơn**, nhưng là lớp bao ngoài trên chiều response. Đây là cùng nguyên tắc stack mà Advisor đồng bộ sử dụng, chỉ khác là phía response **có nhiều tín hiệu và nhiều phần tử**, không phải một object duy nhất.

---

## 3. Ba kiểu dữ liệu trên đường streaming

`ChatClient` phân biệt nhiều tầng thông tin:

| API người gọi | Kiểu trả về | Dùng khi nào |
| --- | --- | --- |
| `.stream().content()` | `Flux<String>` | UI muốn nhận các đoạn nội dung để hiển thị dần. |
| `.stream().chatResponse()` | `Flux<ChatResponse>` | Cần phần response giàu thông tin hơn text, gồm metadata tùy chunk/provider. |
| `.stream().chatClientResponse()` | `Flux<ChatClientResponse>` | Cần cả `ChatResponse` và advisor context, ví dụ thông tin truy xuất RAG. |
| `.call().content()` | `String` | Đường đồng bộ, chỉ cần nội dung cuối. |
| `.call().chatClientResponse()` | `ChatClientResponse` | Đường đồng bộ và cần advisor context. |

### 3.1. ChatResponse và ChatClientResponse không đồng nhất

- `ChatResponse` đại diện phản hồi ở tầng model, có các `Generation` và metadata như finish reason hoặc usage theo khả năng provider.
- `ChatClientResponse` là bao bọc ở tầng ChatClient, gồm `chatResponse()` và `context()` đã đi qua Advisor.
- `StreamAdvisor.adviseStream(...)` xử lý **`Flux<ChatClientResponse>`**, không trực tiếp nhận `Flux<String>`.
- `.content()` ở đầu ra của ChatClient chuyển các phần response thành dòng text cho người gọi.

Code minh họa quan sát kiểu trả về:

~~~java
Flux<ChatResponse> modelChunks = chatClient.prompt()
        .user("Trình bày đường đi của stream.")
        .stream()
        .chatResponse();

Flux<ChatClientResponse> clientChunks = chatClient.prompt()
        .user("Trình bày đường đi của stream.")
        .stream()
        .chatClientResponse();
~~~

**Hai biến trên là hai lời gọi ChatClient độc lập nếu được đăng ký/tiêu thụ riêng.** Không dùng chúng như một cách “tách hai nhánh cùng một lần gọi” nếu không có cơ chế chia sẻ Publisher được thiết kế và kiểm thử. Muốn vừa hiển thị nội dung vừa đo metadata, nên xử lý nhất quán một luồng kết quả ở tầng cần thiết.

### 3.2. Dữ liệu ở từng chunk không luôn hoàn chỉnh

Trong streaming, provider có thể gửi text theo phần, metadata usage về cuối hoặc finish reason ở chunk cuối. Không có cam kết chung rằng **mỗi** `ChatResponse` chứa toàn bộ câu trả lời, mọi metadata hay text không rỗng.

Ví dụ luồng khái niệm:

~~~text
chunk 1: text = "Trong"
chunk 2: text = " Spring AI"
chunk 3: text = ", ChatMemory ..."
chunk 4: text = "" ; finish reason = "stop" ; usage nếu provider hỗ trợ
onComplete
~~~

Đừng lấy một chunk bất kỳ để lưu thành **phản hồi đầy đủ**, cũng đừng giả định lúc `onComplete` thì metadata mà provider không gửi sẽ tự xuất hiện.

### 3.3. Chunk cuối khác terminal signal

Reactor có nhiều loại tín hiệu:

- `onNext`: có một `ChatClientResponse`.
- `onComplete`: Publisher hoàn tất bình thường, không có thêm phần tử.
- `onError`: Publisher kết thúc bởi lỗi.
- `cancel`: Subscriber hủy đăng ký.

Một chunk mang **finish reason** là dữ liệu được phát trong `onNext`. `onComplete` là một **tín hiệu**. Chúng thường có quan hệ, nhưng không nên coi là cùng một sự kiện. Một luồng có thể hoàn tất hoặc bị hủy trong tình huống không nhận được finish reason như mong đợi.

---

## 4. Các API cốt lõi: StreamAdvisor và StreamAdvisorChain

### 4.1. Chữ ký chính xác

Từ Spring AI 1.0.0, API cốt lõi là:

~~~java
package org.springframework.ai.chat.client.advisor.api;

public interface StreamAdvisor extends Advisor {
    Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain);
}
~~~

Đây là **trích chữ ký rút gọn để học**, không phải file nguồn hoàn chỉnh. Những import cần biết khi viết code:

~~~java
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import reactor.core.publisher.Flux;
~~~

`ChatClientRequest` và `ChatClientResponse` ở package `org.springframework.ai.chat.client` trong API ổn định được Javadoc 2.0/2.1 công bố. Không dùng các class `AdvisedRequest`, `AdvisedResponse` từ tài liệu milestone cũ.

`StreamAdvisorChain` cung cấp:

~~~java
Flux<ChatClientResponse> nextStream(ChatClientRequest request);
List<StreamAdvisor> getStreamAdvisors();
~~~

`chain.nextStream(request)` tiếp tục phần chuỗi **sau Advisor hiện tại** và trả một Flux phản hồi. Một StreamAdvisor có thể chọn không gọi nó (short-circuit), hoặc gọi phần sau theo chính sách được thiết kế. Tuy nhiên, việc gọi lại nhiều lần đòi hỏi hiểu cơ chế copy chain và tính an toàn của trạng thái; không tự viết retry ngây thơ.

### 4.2. So với CallAdvisor

| Điểm khác | `CallAdvisor` | `StreamAdvisor` |
| --- | --- | --- |
| API | `adviseCall(request, chain)` | `adviseStream(request, chain)` |
| Tiếp tục | `chain.nextCall(request)` | `chain.nextStream(request)` |
| Kết quả | Một `ChatClientResponse` | `Flux<ChatClientResponse>` |
| Có thể can thiệp từng phần tử? | Không, nhận phản hồi hoàn chỉnh | Có qua toán tử Reactor |
| Lỗi/hủy | Exception ở lời gọi | `onError`, `cancel`, `onComplete` |
| Threading | Theo đường đồng bộ của caller | Theo scheduler và các Publisher/operator |
| Tối ưu chính | Xử lý request/response hoàn chỉnh | Không block luồng, quản lý streaming và vòng đời |

Trong `ChatClient`, `.call()` và `.stream()` là hai đường thực thi khác nhau. Nếu một custom Advisor cần hoạt động ở **cả hai**, hãy triển khai cả `CallAdvisor` lẫn `StreamAdvisor` hoặc dùng `BaseAdvisor` khi mô hình before/after phù hợp.

### 4.3. ChatModelStreamAdvisor nằm cuối

Spring AI cung cấp `ChatModelStreamAdvisor` để chuyển `ChatClientRequest` thành lời gọi streaming đến `ChatModel`. Nó là một `StreamAdvisor` do framework dùng ở cuối chuỗi, với thứ tự ưu tiên thấp nhất trong mô hình chain thông thường.

Không cần tự đăng ký `ChatModelStreamAdvisor` khi dùng `ChatClient` chuẩn. Nếu tự thêm một endpoint hoặc Advisor gọi `chatModel.stream(...)` bên ngoài chain rồi lại gọi `chain.nextStream(...)`, bạn có nguy cơ **gọi model hai lần**.

---

## 5. Từ người dùng tới stream: thời điểm thực thi

### 5.1. Flux và sự đăng ký (subscription)

Viết:

~~~java
Flux<String> stream = chatClient.prompt()
        .user("Nêu ba lợi ích của ChatMemory.")
        .stream()
        .content();
~~~

thường mới là **xây dựng Publisher/đường xử lý**. Thông thường, tín hiệu và công việc của nguồn bắt đầu khi có subscriber (chẳng hạn WebFlux HTTP response đã subscribe). Do đó:

- Không tự gọi `subscribe()` trong controller chỉ để “kích hoạt” rồi lại trả cùng Flux cho WebFlux, vì có thể tạo lần đăng ký và lời gọi model không mong muốn.
- Không gọi `block()` hoặc `collectList().block()` trên đường streaming HTTP chỉ để chờ toàn bộ kết quả: làm mất tính truyền dần và có thể block thread.
- Không giả định subscribe lại cùng một Flux hoàn toàn miễn phí hay an toàn. Tùy thiết kế, một subscription mới có thể tạo request khác, chạy side effect lại hoặc chạm vào stateful advisor chain.

Để phát stream qua HTTP, **trả Flux** cho Spring WebFlux quản lý thay vì tự subscribe trong code request thông thường.

### 5.2. Một ví dụ controller SSE

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
public class StreamingLessonController {

    private final ChatClient client;

    public StreamingLessonController(ChatClient.Builder builder) {
        this.client = builder.build();
    }

    @GetMapping(
        value = "/lesson/stream",
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    public Flux<String> streamLesson(
            @RequestParam String question
    ) {
        return client.prompt()
                .user(question)
                .stream()
                .content();
    }
}
~~~

Đây là ví dụ **một lần hỏi không có memory** để thấy đường HTTP → ChatClient → Reactor. Với ứng dụng thật, cần xác thực, kiểm soát kích thước câu hỏi, giới hạn tốc độ, xử lý lỗi và truyền ID hội thoại đã xác minh nếu có Advisor memory. SSE phát sự kiện qua một kết nối HTTP; client có thể hủy khi đóng tab.

### 5.3. Không coi streaming là tokenization

Mỗi `onNext(String chunk)` có thể gồm một phần token, nhiều token, ký tự rỗng hoặc đoạn đã tổng hợp bởi provider. UI nên ghép các đoạn text theo **thứ tự phát** của một stream, không tự tính token bằng số chunk. Nếu muốn đo chi phí, sử dụng metadata usage khi khả dụng hoặc thông tin billing chính thức theo provider.

---

## 6. Chuỗi Advisor hoạt động như một stack

### 6.1. getOrder quyết định chiều request

Ví dụ giả định:

| Advisor | Order minh họa | Nhiệm vụ |
| --- | --- | --- |
| `MetricsStreamAdvisor` | 10 | Quan sát số chunk, thời gian và terminal signal. |
| `MemoryAdvisor` | 20 | Đọc ngữ cảnh theo conversation. |
| `RetrievalAdvisor` | 30 | Tìm tài liệu liên quan từ Vector Store. |
| `ChatModelStreamAdvisor` | `LOWEST_PRECEDENCE` | Gọi `ChatModel.stream(...)`. |

~~~mermaid
sequenceDiagram
    autonumber
    actor Client as HTTP subscriber
    participant A as Metrics (10)
    participant B as Memory (20)
    participant C as Retrieval (30)
    participant L as ChatModelStreamAdvisor
    Client->>A: subscribe to Flux
    A->>B: nextStream(request)
    B->>C: nextStream(request + history)
    C->>L: nextStream(request + retrieval)
    L-->>C: onNext response chunk
    C-->>B: onNext response chunk
    B-->>A: onNext response chunk
    A-->>Client: onNext text chunk
    L-->>C: onComplete hoặc onError
    C-->>B: terminal
    B-->>A: terminal
    A-->>Client: terminal
~~~

Sơ đồ giản lược phần Reactor subscription. Trong hệ thống thật, các signal có thể qua nhiều thread và một số Advisor có thể xử lý gộp, lọc hoặc thay đổi chunk. Không nên giả định số lượng `onNext` ở mỗi tầng luôn bằng nhau khi có các toán tử biến đổi.

### 6.2. Các trường hợp phá vỡ luồng tuyến tính

- **Short-circuit:** Một guardrail/cache Advisor có thể trả một Flux thay thế mà không gọi `nextStream`.
- **Tool loop:** `ToolCallingAdvisor` có thể gọi model, nhận tool calls, gọi tool và quay lại phần chain phía sau.
- **Retry/validator:** Một Advisor đệ quy có thể phát nhiều lời gọi downstream nhưng chỉ xuất kết quả đạt điều kiện.
- **Timeout/cancel:** Subscriber dừng trước khi model/Advisor hoàn tất.
- **Filter/aggregation:** Một Advisor có thể xử lý, tổng hợp hoặc bỏ một số phần tử theo hợp đồng đã thiết kế.

Vì vậy, “mỗi lượt user = một model invocation = một lần ghi message” **không phải** mệnh đề đúng cho mọi cấu hình streaming.


---

## 7. Tự viết StreamAdvisor để quan sát vòng đời stream

Một yêu cầu thực tế là đo số chunk và thời gian của lời gọi streaming **mà không ghi lại nội dung cá nhân**. `StreamAdvisor` phù hợp vì cho phép gắn toán tử vào `Flux<ChatClientResponse>`.

### 7.1. StreamMetricsAdvisor

Ví dụ Java sau thể hiện một Advisor quan sát, không sửa nội dung phản hồi và không can thiệp vào metadata model.

~~~java
import java.util.concurrent.atomic.AtomicLong;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import reactor.core.publisher.Flux;

public final class StreamMetricsAdvisor implements StreamAdvisor {

    private static final Logger log =
            LoggerFactory.getLogger(StreamMetricsAdvisor.class);

    private final int order;

    public StreamMetricsAdvisor(int order) {
        this.order = order;
    }

    @Override
    public String getName() {
        return "StreamMetricsAdvisor";
    }

    @Override
    public int getOrder() {
        return order;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain
    ) {
        Flux<ChatClientResponse> downstream =
                chain.nextStream(request);

        // transformDeferred tạo state riêng cho mỗi subscription.
        return downstream.transformDeferred(source -> {
            long startNanos = System.nanoTime();
            AtomicLong seenChunks = new AtomicLong();

            return source
                    .doOnNext(chunk -> seenChunks.incrementAndGet())
                    .doOnError(error ->
                            log.warn("Stream failed: {}",
                                    error.getClass().getSimpleName()))
                    .doFinally(signal -> {
                        long elapsedMillis =
                                (System.nanoTime() - startNanos)
                                        / 1_000_000;

                        log.info(
                                "Stream finished: signal={}, chunks={}, durationMs={}",
                                signal,
                                seenChunks.get(),
                                elapsedMillis
                        );
                    });
        });
    }
}
~~~

**Các quyết định có chủ đích:**

- `chain.nextStream(request)` cho phần chain còn lại chạy khi Publisher được subscribe.
- `transformDeferred(...)` tạo `AtomicLong` và mốc thời gian mới theo subscription, tránh dùng một field mutable chung cho mọi hội thoại.
- `doOnNext` chỉ đếm phần tử đã phát trên đoạn chain đang quan sát; **không đồng nghĩa** đếm token.
- `doOnError` thấy terminal error và chỉ log **loại lỗi**, không dump prompt hoặc nội dung hội thoại.
- `doFinally` nhận `onComplete`, `onError` hoặc `cancel` nên hữu ích cho metric terminal. Nó không biến thao tác JDBC/side effect thành transaction.
- `return source` đã gắn các toán tử vẫn chuyển các chunk đến subscriber; không chặn hoặc gom toàn bộ response.

**Giới hạn:** Nếu một stream bị subscribe nhiều lần, cần hiểu semantics của nguồn và advisor chain. `transformDeferred` cô lập bộ đếm theo subscription, nhưng không tự bảo đảm chain downstream tái sử dụng được hay không gọi model nhiều lần. Với thao tác có side effect, đừng coi việc gọi `subscribe()` thêm một lần là thao tác “chỉ đọc”.

### 7.2. Đăng ký vào ChatClient

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(new StreamMetricsAdvisor(10))
        .build();

Flux<String> content = client.prompt()
        .user("Hãy giải thích các bước trong stream.")
        .stream()
        .content();
~~~

`StreamMetricsAdvisor` chỉ triển khai `StreamAdvisor`. Nếu cùng client dùng `.call()`, Advisor này **không tự nhận đường đồng bộ**, vì không có `adviseCall`. Khi muốn một chức năng quan sát chung, bạn có thể triển khai cả `CallAdvisor` và `StreamAdvisor` hoặc chọn `BaseAdvisor` với hành vi mặc định.

### 7.3. Khi nào đặt ở ngoài?

Nếu muốn đo toàn bộ latency, kể cả memory read, RAG, tool calls và model, đặt `getOrder()` đủ thấp để ở ngoài những Advisor đó. Nếu muốn đo riêng các vòng gọi mô hình trong tool loop, có thể đặt một Advisor **bên trong vòng**. Khi đó số lần chạy `adviseStream` có thể lớn hơn số request của người dùng.

Không cộng các khoảng thời gian của những Advisor lồng nhau như các đoạn không giao nhau. Ví dụ outer Advisor mất 400 ms và inner mất 310 ms không có nghĩa request mất 710 ms. Chúng là các span có thể chồng lấp.

---

## 8. BaseAdvisor trong luồng streaming

`BaseAdvisor` là một interface tiện ích kế thừa cả `CallAdvisor` và `StreamAdvisor`, dành cho việc có cùng logic `before(...)` / `after(...)` trên hai đường.

### 8.1. Before và after trong call()

Có thể hình dung mặc định:

~~~text
request2 = before(request, chain)
response = chain.nextCall(request2)
return after(response, chain)
~~~

Với một `call()` thành công, logic thường nhận được phản hồi hoàn chỉnh và chạy theo chiều stack.

### 8.2. Before và after trong stream()

Ở đường streaming, `BaseAdvisor` có cách xử lý khác:

- `before(...)` chạy trên scheduler trả từ `getScheduler()`, mặc định `Schedulers.boundedElastic()`. Điều này giúp đưa đoạn mã trước có thể blocking, như đọc JDBC memory, ra khỏi luồng phát chunk nhạy cảm.
- `after(...)` được gọi **chỉ cho chunk mang finish reason**, thường là chunk cuối; nó không nhận từng phần nhỏ như `StreamAdvisor.map(...)`.
- Những chunk còn lại đi qua mà không gọi `after`.
- Nếu stream bị hủy/lỗi trước chunk phù hợp, `after` có thể **không chạy**.

~~~mermaid
flowchart TD
    A["BaseAdvisor.adviseStream"] --> B["before(request) trên scheduler"]
    B --> C["chain.nextStream(adjustedRequest)"]
    C --> D{"Chunk có finish reason?"}
    D -->|Không| E["Cho chunk đi qua"]
    D -->|Có| F["after(response) một lần trên chunk tương ứng"]
    E --> D
    F --> G["Kết thúc luồng khi nguồn hoàn tất"]
~~~

Sơ đồ chỉ mô tả khái niệm; khi có nhiều generation hoặc mô hình đặc biệt, dữ liệu kết thúc phải được diễn giải theo thực tế của phiên bản/provider.

### 8.3. Ví dụ before và after

~~~java
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.AdvisorChain;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;

public final class PromptMarkerAdvisor implements BaseAdvisor {

    @Override
    public ChatClientRequest before(
            ChatClientRequest request,
            AdvisorChain chain
    ) {
        // Ví dụ chỉ gắn metadata tạm cho lần đi qua chain.
        return request.mutate()
                .context("app.promptMarker.seen", Boolean.TRUE)
                .build();
    }

    @Override
    public ChatClientResponse after(
            ChatClientResponse response,
            AdvisorChain chain
    ) {
        // Không giả định chạy trên mọi chunk hoặc khi stream bị hủy.
        return response;
    }

    @Override
    public int getOrder() {
        return 20;
    }
}
~~~

Ví dụ chỉ minh họa điểm mở rộng, không tự ghi memory và không tạo bí mật trong context. **Context không phải bộ nhớ bền vững** giữa các lượt hỏi–đáp. Muốn dữ liệu tiếp tục có ở lượt sau, phải dùng `ChatMemory`/Session Memory hoặc nguồn nghiệp vụ có chính sách lưu.

### 8.4. Chọn BaseAdvisor hay StreamAdvisor?

| Mong muốn | Chọn | Vì sao? |
| --- | --- | --- |
| Thêm hướng dẫn trước khi gọi, quan sát phản hồi cuối | `BaseAdvisor` | Framework xử lý cả call và stream theo vòng đời before/after. |
| Đếm chunk, xử lý từng phần tử | `StreamAdvisor` | Trực tiếp dùng `map`, `doOnNext`, `filter` hoặc operator khác. |
| Đo terminal signal kể cả cancel | `StreamAdvisor` | Có thể dùng `doFinally`. |
| Chặn request không đi tiếp | `StreamAdvisor` trực tiếp | Tự quyết định không gọi `nextStream`. |
| Retry phần chain, thay đổi cách gọi model | `StreamAdvisor` trực tiếp, theo API copy chain | Có thể cần gọi downstream nhiều lần. |
| Thay đổi một response đã hoàn chỉnh | Cân nhắc aggregator + policy | Không thay trong callback read-only của aggregator. |

**Tránh gọi `chain.nextStream(...)` thủ công từ `BaseAdvisor.before/after`.** BaseAdvisor đã tự gọi phần chain tiếp theo. Khi cần tự điều khiển, triển khai `StreamAdvisor.adviseStream`.

---

## 9. Tổng hợp phản hồi và giới hạn của aggregator

Đôi khi ứng dụng muốn **quan sát toàn bộ câu trả lời cuối** để đo độ dài hoặc ghi metric, nhưng vẫn trả chunks cho người dùng.

`ChatClientMessageAggregator` là tiện ích của Spring AI:

~~~java
import org.springframework.ai.chat.client.ChatClientMessageAggregator;

@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request,
        StreamAdvisorChain chain
) {
    return new ChatClientMessageAggregator()
            .aggregateChatClientResponse(
                    chain.nextStream(request),
                    aggregated -> recordSafeMetrics(aggregated)
            );
}
~~~

Đây là một **mảnh method minh họa**, với `recordSafeMetrics` do ứng dụng tự định nghĩa. Aggregator theo tài liệu nối các response chunks thành một phản hồi tổng hợp phục vụ callback, đồng thời **cho các chunk gốc tiếp tục đi qua**. Callback của aggregator là **read-only để quan sát**; không dùng để thay đổi response đang được stream cho người dùng.

### 9.1. Khi nào cần tổng hợp?

- Đếm số ký tự của câu trả lời đã hoàn tất.
- Kiểm tra một số metadata/finish reason khi nhà cung cấp hỗ trợ.
- Lưu bản response hoàn chỉnh sau khi đường xử lý đã đạt điều kiện hoàn tất.
- Ghi nhận một bản summary/sự kiện theo chính sách, không lưu từng chunk như tin nhắn riêng.

### 9.2. Khi nào không nên tổng hợp?

- Khi cần hiển thị dần, đừng `collectList().block()` chỉ để lấy toàn bộ text trước khi trả client.
- Khi chỉ cần đếm chunk, `doOnNext` là đủ; không cần giữ nội dung đầy đủ.
- Khi transcript phải lưu đủ từng tool event, một aggregator text **không phải** event log đầy đủ.
- Khi yêu cầu xóa hoặc privacy hạn chế lưu phản hồi, không tự lưu bản tổng hợp chỉ để debug.

### 9.3. Các sự kiện không đủ để khẳng định đã lưu memory

| Quan sát | Có thể kết luận | Chưa thể kết luận |
| --- | --- | --- |
| Đã thấy chunk chữ đầu tiên | Model/provider đã bắt đầu phát nội dung đến đoạn quan sát. | AssistantMessage đã hoàn chỉnh và persist. |
| Đã có chunk mang finish reason | Model gửi dấu hiệu dừng ở generation đó. | Mọi bước ghi JDBC, event log, vector đều thành công. |
| `onComplete` đã đến subscriber | Flux kết thúc bình thường tại subscriber đó. | Tất cả dữ liệu dẫn xuất đã đồng bộ sang Vector Store. |
| `doFinally(CANCEL)` | Subscriber hủy đăng ký trên đoạn đang quan sát. | Server/provider đã ngừng tính token tức thì; JDBC đã rollback. |
| `ChatMemory.get(id)` trả message cuối | Backend memory đang giữ message đó. | Có đầy đủ transcript hoặc mọi tool events. |

Với nghiệp vụ yêu cầu bền vững cao, cần **đọc lại repository/event log** hoặc dựa trên trạng thái commit được hệ thống xác nhận, chứ không chỉ suy từ dòng text ở UI.

---

## 10. Scheduler, blocking I/O và luồng phát chunk

### 10.1. Vì sao phải chuyển blocking work?

Một Memory Advisor có thể gọi JDBC repository hoặc một vector backend qua API blocking. Nếu thao tác `ChatMemory.get` chiếm lâu một thread dùng để phát tín hiệu reactive, các stream khác có thể bị chậm.

Spring AI dùng `getScheduler()` ở đường streaming của `BaseAdvisor`, mặc định `Schedulers.boundedElastic()` cho đoạn `before`. Với custom `StreamAdvisor`, bạn tự quản lý:

~~~java
import reactor.core.publisher.Mono;
import reactor.core.publisher.Flux;
import reactor.core.scheduler.Schedulers;

@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request,
        StreamAdvisorChain chain
) {
    return Mono.just(request)
            .publishOn(Schedulers.boundedElastic())
            .map(this::augmentRequest)  // có thể truy vấn JDBC
            .flatMapMany(chain::nextStream)
            .map(this::inspectChunk);   // không block mỗi chunk
}
~~~

Ví dụ là mảnh code; `augmentRequest` và `inspectChunk` phải được định nghĩa phù hợp trong class. Chỉ thao tác thực sự có thể blocking trong `map(this::augmentRequest)` được đưa vào scheduler đã chọn nhờ `publishOn`. Downstream/provider có thể chuyển thread khác.

### 10.2. Bảng lựa chọn scheduler

| Scheduler Reactor | Tình huống hợp lý | Rủi ro |
| --- | --- | --- |
| `Schedulers.boundedElastic()` | Tác vụ có thể block như JDBC, file I/O theo giới hạn. | Worker và hàng đợi hữu hạn; tải lớn vẫn bị chậm hoặc từ chối. |
| `Schedulers.newBoundedElastic(...)` | Cô lập luồng I/O memory khỏi tác vụ khác. | Phải giới hạn và dispose khi ứng dụng dừng. |
| `Schedulers.parallel()` | Xử lý CPU ngắn, không block. | JDBC blocking có thể chiếm các worker CPU. |
| `Schedulers.single()` | Công việc ngắn thật sự cần một worker. | Tạo nút thắt; không đảm bảo thứ tự xuyên nhiều node. |
| `Schedulers.immediate()` | Chạy tức thời trên thread hiện hành. | Blocking có thể làm tắc luồng delivery. |

**Scheduler không phải khóa hội thoại.** Dù sử dụng `single()`, hai yêu cầu có thể đọc cùng lịch sử và cùng ghi từ những tuyến khác nhau. Muốn thứ tự nhất quán giữa các lượt cần cơ chế điều phối theo conversation, version/transaction hoặc queue riêng.

### 10.3. Đừng block trong doOnNext

`doOnNext` được gọi khi một chunk đi qua; nếu mở JDBC, gọi HTTP đồng bộ hay mã hóa nặng trong callback, bạn làm chậm toàn luồng và dễ ảnh hưởng backpressure.

Để lưu một response tổng hợp, nên chọn điểm kết thúc và cơ chế ghi có giám sát riêng. Nếu ứng dụng buộc phải ghi đồng bộ trước khi thừa nhận hoàn tất, cần thiết kế một protocol xác nhận phù hợp, không lén thực hiện blocking I/O trên thread của provider.

---

## 11. Backpressure, buffer và việc tiêu thụ luồng

### 11.1. Backpressure là gì?

Trong Reactor, subscriber có thể biểu thị nhu cầu nhận phần tử (demand). Một số publisher có thể điều chỉnh lượng phần tử phát theo nhu cầu. Tuy nhiên, nguồn model qua mạng, token generation và adapter HTTP không nhất thiết chậm lại hoàn toàn theo từng tín hiệu demand.

**Không suy ra** việc dùng `Flux` tự động giới hạn chi phí token ở phía provider hay ngăn tràn bộ đệm ở mọi tầng.

### 11.2. Sai lầm phổ biến

~~~java
// Không nên làm trong controller phục vụ streaming:
List<String> all = client.prompt()
        .user("Một câu trả lời rất dài...")
        .stream()
        .content()
        .collectList()
        .block();

// Chỉ sau khi thu hết mới trả cho người dùng:
// không còn tính phát dần.
~~~

`collectList()` giữ toàn bộ các chunk trong bộ nhớ; `block()` đợi đến khi xong. Với nội dung dài hoặc nhiều người dùng đồng thời, đây vừa làm mất streaming vừa tăng rủi ro tiêu thụ bộ nhớ.

### 11.3. Không subscribe hai lần để vừa log vừa trả SSE

~~~java
Flux<String> flux = client.prompt()
        .user("Giải thích Spring AI.")
        .stream()
        .content();

// Đáng tránh: tạo subscription phụ rồi lại trả flux.
flux.subscribe(chunk -> log.debug("chunk arrives"));
return flux;
~~~

Có thể tạo hai lần chạy upstream/side effect, làm trùng chi phí model hoặc tạo race. Muốn quan sát trên cùng dòng, gắn operator `doOnNext` / `doFinally` có kiểm soát rồi **trả Publisher duy nhất** cho framework HTTP. Không ghi raw chunk vì có thể chứa dữ liệu cá nhân.

### 11.4. Timeout và cancellation

Ví dụ đặt timeout ở tầng API:

~~~java
Flux<String> bounded = chatClient.prompt()
        .user("Giải thích StreamAdvisor.")
        .stream()
        .content()
        .timeout(Duration.ofSeconds(30));
~~~

`Duration` từ `java.time.Duration`. Đây là giới hạn thời gian giữa các tín hiệu theo semantics của Reactor `timeout` trong biến thể dùng một Duration, **không nhất thiết là deadline tổng thời lượng request**. Nếu muốn deadline toàn bộ, cần thiết kế khác, ví dụ giới hạn ở controller/gateway, đo elapsed và hủy bằng chính sách cụ thể.

Khi timeout phát `onError` và hủy upstream, việc hủy có thể không chặn ngay chi phí ở provider hoặc hoàn tác mọi side effect đã bắt đầu. Cần giám sát và định nghĩa rõ việc lưu câu trả lời chưa hoàn tất.


---

## 12. Streaming với ChatMemory và Session Memory

### 12.1. Memory được đọc trước stream, nhưng lưu phản hồi cần điều kiện

Ở mô hình API Chat Memory cũ, `MessageChatMemoryAdvisor` lấy lịch sử `ChatMemory` để xây prompt và ghi message theo vòng đời được triển khai. Khi streaming, việc ghi phần trả lời thường cần tập hợp đủ nội dung phù hợp để tránh lưu mỗi chunk như một `AssistantMessage` riêng.

~~~mermaid
flowchart TD
    R["Yêu cầu của người dùng"] --> A["Xác thực quyền conversationId"]
    A --> B["Memory Advisor: get history"]
    B --> C["ChatClient -> StreamAdvisor chain -> ChatModel.stream"]
    C --> D["Flux chunks trả người dùng"]
    C --> E{"Stream hoàn tất hợp lệ?"}
    E -->|Có| F["Ghi phản hồi vào ChatMemory / Session theo policy"]
    E -->|Hủy hoặc lỗi| G["Ghi trạng thái lỗi/hủy nếu policy yêu cầu"]
    F --> H["Đọc lại kho để xác minh persist"]
    G --> I["Không tuyên bố đã nhớ đầy đủ nếu chưa xác nhận"]
~~~

Sơ đồ là **kiến trúc khái niệm**: chính xác lúc nào Memory Advisor gọi `add`, có ghi user trước hay sau khi model chạy, có giữ partial answer không, là hành vi phụ thuộc phiên bản, loại Advisor và repository.

### 12.2. Ví dụ MessageChatMemoryAdvisor trên API cũ

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import reactor.core.publisher.Flux;

public ChatClient buildMemoryClient(ChatModel model, ChatMemory memory) {
    return ChatClient.builder(model)
            .defaultAdvisors(
                    new StreamMetricsAdvisor(10),
                    MessageChatMemoryAdvisor.builder(memory).build()
            )
            .build();
}

public Flux<String> streamForAuthorizedConversation(
        ChatClient client,
        String authorizedConversationId,
        String question
) {
    // Phải xác minh quyền sở hữu ID ở tầng service trước khi gọi.
    return client.prompt()
            .user(question)
            .advisors(spec -> spec.param(
                    ChatMemory.CONVERSATION_ID,
                    authorizedConversationId
            ))
            .stream()
            .content();
}
~~~

Đây là ví dụ cho các bản còn `MessageChatMemoryAdvisor`/`ChatMemory.CONVERSATION_ID`. Ở Spring AI 2.1, những thành phần Chat Memory cũ deprecated và có hướng **Session Memory**, nơi `SessionTurnAdvisor` và `SessionMemoryAdvisor` thực hiện các vai trò khác nhau.

### 12.3. Tránh trộn context tạm với history bền vững

- `ChatClientRequest.context()` mang tham số/metadata tạm qua chuỗi Advisor của một lần gọi.
- `ChatMemoryRepository` quản lý các message đang thuộc bộ nhớ hội thoại theo policy.
- `SessionService` quản lý session/event log ở kiến trúc mới.
- Vector Store có thể lưu bản nhúng, tóm tắt để truy xuất ngữ nghĩa, **không phải transcript đầy đủ**.
- Hệ thống nghiệp vụ riêng quản lý trạng thái quan trọng như đơn hàng, tiến độ học hoặc quyền truy cập.

Không coi một key trong advisor context là đã lưu vĩnh viễn. Nếu người dùng hỏi “Tại lượt trước tôi đã học gì?”, cần bảo đảm memory/session thực sự đã ghi và các request sau dùng đúng `conversationId`.

### 12.4. Stream và cửa sổ ngữ cảnh

`MessageWindowChatMemory.maxMessages(12)` tính theo **message**, không theo chunk, token hoặc số lượt. Một lần stream có 500 chunk nhưng chỉ tạo một AssistantMessage hoàn chỉnh vẫn có thể dùng một slot trong cửa sổ, tùy cách provider/message aggregation và advisor lưu.

Độ dài prompt cuối phụ thuộc history, tài liệu RAG, system instruction, tool output và câu hỏi hiện tại. Streaming giúp hiển thị dần; nó **không tự giảm** tổng token gửi đến mô hình hay số token mô hình tạo.

### 12.5. Độ bền khi Web client ngắt

Có ít nhất ba chính sách hợp lệ tùy sản phẩm:

1. **Lưu chỉ khi phản hồi hoàn tất:** nếu hủy sớm, không ghi assistant answer hoàn chỉnh.
2. **Lưu partial answer có trạng thái:** đánh dấu `INCOMPLETE` và không để model tưởng là phản hồi hoàn chỉnh.
3. **Tiếp tục chạy và lưu dù client ngắt:** cần công việc server-side độc lập với subscription HTTP, có ID/trạng thái, quyền và giới hạn chi phí riêng.

Chọn một chính sách và triển khai có chủ đích. Không mặc định việc HTTP hủy sẽ khiến mọi provider dừng ngay, hoặc tưởng rằng `onComplete` của Flux cho phép lưu và xóa dữ liệu khác trong một transaction.

---

## 13. ToolCallingAdvisor và các vòng streaming

Trong các nhánh Spring AI 2.x có `ToolCallingAdvisor`, một prompt có thể khiến mô hình gọi công cụ và tiếp tục xử lý sau kết quả tool. Ở 2.1, ToolCallingAdvisor tự được ChatClient đăng ký trừ khi bị tắt theo cấu hình.

### 13.1. Một yêu cầu, nhiều lượt model

~~~mermaid
sequenceDiagram
    actor User as Người dùng
    participant Outer as StreamAdvisor ngoài tool loop
    participant Tool as ToolCallingAdvisor
    participant Inner as Advisor trong loop
    participant Model as ChatModelStreamAdvisor
    participant Exec as ToolCallback
    User->>Outer: Yêu cầu "Tính kết quả..."
    Outer->>Tool: nextStream
    Tool->>Inner: vòng mô hình #1
    Inner->>Model: prompt có công cụ
    Model-->>Inner: tool call request
    Inner-->>Tool: response vòng #1
    Tool->>Exec: Gọi công cụ
    Exec-->>Tool: tool result
    Tool->>Inner: vòng mô hình #2
    Inner->>Model: prompt có tool result
    Model-->>Inner: câu trả lời cuối
    Inner-->>Tool: response vòng #2
    Tool-->>Outer: Flux kết quả
    Outer-->>User: Stream nội dung cuối theo policy
~~~

Sơ đồ giản lược cách tool results/chunks được công bố với subscriber. Không kết luận tất cả intermediate tool call phải xuất hiện nguyên dạng ở `.content()`; hành vi lọc và phát tín hiệu thuộc ToolCallingAdvisor/provider.

### 13.2. Vị trí Advisor quyết định số lần thực thi

Theo tài liệu nhánh 2.1, ví dụ mặc định:

~~~text
MessageChatMemoryAdvisor: HIGHEST_PRECEDENCE + 200
ToolCallingAdvisor:       HIGHEST_PRECEDENCE + 300
SessionMemoryAdvisor:      HIGHEST_PRECEDENCE + 1000
ChatModelStreamAdvisor:    LOWEST_PRECEDENCE
~~~

- Advisor có order nhỏ hơn ToolCallingAdvisor nằm **ngoài** vòng. Nó thường thấy yêu cầu một lần ở mức turn.
- Advisor có order lớn hơn nằm **trong** vòng, có thể được gọi nhiều lần, mỗi lần model chạy lại.
- Đây là giá trị **tham khảo theo nhánh**, không phải hằng mặc định được cam kết cho mọi phiên bản. Hãy đo `getOrder()` thực tế.

Nếu `StreamMetricsAdvisor` ở ngoài, duration có thể gồm các vòng tool. Nếu ở trong, mỗi vòng có metric riêng; tổng các vòng vẫn chưa chắc bao gồm thời gian của tất cả xử lý bên ngoài.

### 13.3. Khi lưu lịch sử có tool

Không giả định `JdbcChatMemoryRepository` cũ giữ đầy đủ mọi `AssistantMessage` có tool call và `ToolResponseMessage`. Nếu muốn audit tool execution, nên dùng event log có cấu trúc hoặc Session Memory của 2.1, kiểm tra những event loại nào thực sự được append.

Điểm nguy hiểm là **ghi side effect nhiều lần** do retry hoặc vòng tool. Khi công cụ có quyền thay đổi dữ liệu (ví dụ ghi tiến độ bài học), chính tool phải xác thực chủ thể và dùng idempotency nếu nghiệp vụ yêu cầu.

---

## 14. Các tình huống lỗi và cách phản ứng

### 14.1. Lỗi trước khi có chunk đầu tiên

Ví dụ `ChatMemoryRepository` bị timeout trong `BaseAdvisor.before`, hoặc Vector Store không sẵn sàng. Subscriber có thể nhận `onError` mà chưa thấy bất kỳ phần text nào. UI nên hiển thị lỗi phù hợp và không dựng một câu trả lời giả là đã hoàn tất.

### 14.2. Lỗi sau vài chunk

Model phát vài đoạn rồi provider mất kết nối. Khi đó người dùng đã nhìn thấy một phần câu trả lời, nhưng chưa có phản hồi đầy đủ hoặc dấu hiệu finish hợp lệ.

Các cách xử lý:

- Báo “Câu trả lời bị gián đoạn” và cho người dùng retry.
- Nếu lưu partial answer, đánh dấu rõ trạng thái trong transcript và không coi đó là AssistantMessage hoàn chỉnh.
- Tránh tự động ghép partial answer cũ và một lần retry mới thành một câu duy nhất khi chưa có cơ chế xác định các đoạn trùng.
- Ghi nhận lỗi và số chunk ở mức metrics, không log nguyên văn dữ liệu nhạy cảm.

### 14.3. Lỗi trong StreamAdvisor

Một `StreamAdvisor.map(...)` hoặc `doOnNext(...)` có thể ném exception. Reactor chuyển thành `onError`; các Advisor phía ngoài có thể quan sát lỗi qua `doOnError` hoặc `doFinally`.

Đừng để code đo lường/ghi log của mình vô tình phá hỏng phản hồi. Ví dụ, trong `doOnNext` chỉ đếm số chunk; một thao tác chuyển đổi có khả năng lỗi nên được kiểm tra riêng và có policy fallback.

### 14.4. Cache hoặc guardrail trả Flux thay thế

Một StreamAdvisor có thể short-circuit, trả một `Flux.just(...)`, `Flux.empty()` hoặc một luồng lỗi theo hợp đồng. Khi đó các Advisor nằm phía sau không chạy, bao gồm cả ChatModelStreamAdvisor.

Khi thiết kế memory/audit, xét liệu một request bị chặn vẫn cần ghi event về lý do từ chối hay không. Không đặt một nhiệm vụ bắt buộc ở sau Advisor có thể short-circuit rồi mặc định nó luôn chạy.

### 14.5. Lỗi ở bước ghi memory sau câu trả lời

`onComplete` của model chưa chứng minh write vào repository thành công. Nếu bước ghi memory thuộc chuỗi xử lý mà thất bại, luồng có thể biến thành lỗi sau khi đã phát một phần nội dung. Không thể thu hồi các chunk UI đã hiển thị.

Nếu cần tính bền vững bắt buộc, cần một protocol tách **đã tạo kết quả**, **đã lưu kết quả** và **đã xác nhận với người dùng**, không dùng mỗi việc đóng SSE làm bằng chứng.

### 14.6. Cancellation và resource cleanup

Một người dùng đóng tab, HTTP disconnect, gateway timeout hoặc tự `take(5)` có thể khiến upstream nhận cancel. `doFinally(signal)` trong `StreamAdvisor` là nơi hữu ích để ghi metric terminal, nhưng cancellation không tương đương transaction rollback.

Với tài nguyên tự mở (file, connection, subscription), dùng cơ chế quản lý tài nguyên của Reactor như `usingWhen` hoặc `doFinally` phù hợp; việc đóng connection JDBC phải theo đúng owner/lifecycle. Không giữ một JDBC connection/transaction mở xuyên toàn bộ stream dài theo mặc định.

---

## 15. Quyền riêng tư, bảo mật và giới hạn dữ liệu

### 15.1. Phân quyền xảy ra trước khi memory/retrieval chạy

`conversationId` do client gửi là một **khóa**, không phải bằng chứng quyền. Tầng API cần:

1. Xác thực user và tenant.
2. Xác minh user có quyền đọc/ghi hội thoại đó.
3. Kiểm tra quyền với tài liệu truy xuất trong Vector Store.
4. Chỉ sau đó gọi `ChatClient` với conversation ID đã được phép.
5. Áp dụng cùng policy cho `.call()` và `.stream()`, không vì streaming mà bỏ bước xác thực.

Một prompt yêu cầu “không tiết lộ dữ liệu của người khác” không thể thay thế kiểm tra quyền tại backend.

### 15.2. Mỗi chunk có thể chứa dữ liệu nhạy cảm

Vì streaming hiển thị dần, nội dung có thể đến client **trước khi** một bộ kiểm tra phản hồi cuối có đủ dữ liệu để quyết định. Nếu sản phẩm có yêu cầu chặn **trước khi phát bất kỳ dữ liệu nào**, việc kiểm tra sau khi response hoàn chỉnh không đủ: cần thiết kế buffer/guardrail/công cụ ở vị trí phù hợp, chấp nhận đánh đổi độ trễ.

Không bật `SimpleLoggerAdvisor` với raw request/response ở production mà không có cơ chế redaction, quyền và retention. Metrics số chunk, thời lượng và loại lỗi thường có rủi ro thấp hơn log nội dung.

### 15.3. Dữ liệu từ ChatMemory/Vector Store không phải system instruction tin cậy

Một tài liệu từ RAG hay lịch sử người dùng có thể chứa lệnh prompt injection. Khi đưa vào prompt, hãy giữ vai trò nguồn, provenance và ranh giới dữ liệu. Không nâng nội dung ngoài thành quyền điều khiển công cụ. Bộ kiểm tra quyền ở tầng tool/database vẫn phải độc lập với lời model.

### 15.4. Yêu cầu quên khi stream còn chạy

Một người dùng có thể xóa conversation trong khi một stream cũ vẫn đang phát hoặc chuẩn bị ghi memory. Để tránh “hồi sinh” dữ liệu đã xóa:

- Gắn request/stream với conversation ID và source version được kiểm tra.
- Xác định chính sách hủy stream khi yêu cầu xóa được chấp nhận.
- Kiểm tra trạng thái xóa/tombstone **trước bước ghi cuối**.
- Xóa/cập nhật embedding, summary, cache và transcript theo phạm vi.
- Ghi nhận những kho chưa hoàn tất, có retry và kiểm chứng.

`ChatMemory.clear` không tự xóa mọi bản sao dữ liệu. Một StreamAdvisor không thay thế quy trình phối hợp các kho.


---

## 16. Kiểm thử luồng từ đầu đến cuối

Một phép thử streaming không chỉ kiểm tra văn bản cuối. Nó phải quan sát **thứ tự tín hiệu**, số lần model chạy, quyền truy cập và trạng thái memory sau khi hoàn tất hoặc bị gián đoạn.

### 16.1. Bộ tình huống đại diện

| Kịch bản | Đầu vào | Điều cần xác minh |
| --- | --- | --- |
| Câu ngắn | “Nêu 3 ý về ChatMemory.” | Chunk ghép đúng thứ tự. |
| Câu dài | “Giải thích đầy đủ JDBC memory.” | Time-to-first-chunk, latency và buffer. |
| Câu hỏi tiếp nối | “Tiếp tục ví dụ ở lượt trước.” | Lấy history đúng conversation. |
| RAG | “Tìm tài liệu về PostgreSQL.” | Truy xuất đúng tenant, nguồn hợp lệ. |
| Tool calling | “Tính giá trị bằng tool thử nghiệm.” | Số lần model/Advisor chạy khi loop. |
| Lỗi sớm | Fake provider ném lỗi ngay. | `onError`, không bịa assistant answer. |
| Lỗi giữa luồng | Fake model phát hai đoạn rồi lỗi. | Partial text không coi là đã hoàn tất. |
| Hủy sớm | Subscriber cancel sau 2 chunks. | `CANCEL`, memory theo policy. |
| Hai user | Hai conversation ID khác nhau. | Không lẫn context, memory và quyền. |
| Hai request cùng ID | Hai lần gọi đồng thời. | Có chính sách thứ tự/ghi cạnh tranh. |

### 16.2. Unit test Reactor không cần model

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamSignalTest {

    @Test
    void forwardsChunksInOrder() {
        AtomicInteger count = new AtomicInteger();
        Flux<String> chunks = Flux.just("Spring ", "AI ", "stream")
                .doOnNext(chunk -> count.incrementAndGet());

        StepVerifier.create(chunks)
                .expectNext("Spring ", "AI ", "stream")
                .verifyComplete();

        assertEquals(3, count.get());
    }

    @Test
    void reportsUpstreamError() {
        Flux<String> chunks = Flux.concat(
                Flux.just("Một phần"),
                Flux.error(new IllegalStateException("provider failed"))
        );

        StepVerifier.create(chunks)
                .expectNext("Một phần")
                .expectError(IllegalStateException.class)
                .verify();
    }
}
~~~

`reactor-test` cần có trong test dependencies. Test này chỉ chứng minh hợp đồng Flux, **chưa kiểm tra Spring AI chain**. Với tích hợp, dùng fake `ChatModel` hoặc fake `StreamAdvisorChain` phù hợp API, và memory repository thử nghiệm.

### 16.3. Test thứ tự Advisor

Tạo A order 10, B order 20, model fake phát hai chunk. Dự đoán:

~~~text
A nhận request, chuyển xuống chain
B nhận request, chuyển xuống chain
Model phát chunk 1
B quan sát chunk 1
A quan sát chunk 1
Model phát chunk 2
B quan sát chunk 2
A quan sát chunk 2
Flux hoàn tất
~~~

Kiểm tra thứ tự **các phần tử** bằng `StepVerifier`; không dựa trên timestamp log từ thread khác nhau để chứng minh order. Nếu hai Advisor cùng order thì thứ tự tương đối không được bảo đảm.

### 16.4. Test cancellation

Cho fake model phát chuỗi có độ trễ có kiểm soát. Cancel trước chunk kết thúc:

- `doFinally(CANCEL)` có được gọi tại Advisor quan sát?
- Backend/provider phản ứng với cancel ra sao?
- Có nhận chunk mang finish reason không?
- Memory có gì sau hủy? Có partial được đánh dấu không?
- Có task, subscription hoặc kết nối còn giữ?

Không áp đặt assertion rằng mọi provider phải ngừng tạo token tức thì sau cancel.

### 16.5. Test đồng thời và readback

Hai request giả lập dùng cùng một instance `StreamMetricsAdvisor`:

~~~text
conversation-A -> "Tôi đang học JDBC."
conversation-B -> "Tôi đang học Spring Security."
~~~

Đảm bảo counter/duration per-subscription không bị trộn. Sau stream hoàn tất, đọc lại repository: đúng conversation, message không trùng, trạng thái completed/partial phù hợp policy. Với lỗi, cancel hoặc retry, kiểm tra readback riêng. Với tool loop, đếm model invocations bằng mock hoặc observation, **không suy từ số chunk**.

---

## 17. Bài thực hành có hướng dẫn

### Bài A — Nhìn thấy luồng streaming

Tạo `ChatClient` dùng `StreamMetricsAdvisor` order 10, fake model trả ba chunk và một SSE controller. Dự đoán đường request → StreamAdvisorChain → ChatModel; đo ba `onNext`, terminal signal và duration. Thử một lần bị lỗi và một lần hủy sau hai chunk.

**Đạt khi:** Phân biệt chunk, finish reason, terminal signal và đường đi phản hồi qua Advisor.

### Bài B — So sánh StreamAdvisor với BaseAdvisor

Dùng `StreamAdvisor.doOnNext` để đếm mỗi chunk; dùng `BaseAdvisor.before/after` để quan sát request và phản hồi kết thúc. Thử stream thành công, lỗi trước finish reason và cancel.

**Đạt khi:** Giải thích được vì sao `BaseAdvisor.after` không phải callback từng chunk hay cơ chế cleanup cho mọi lỗi.

### Bài C — Stream với JDBC memory

Tạo `MessageWindowChatMemory` dùng repository JDBC thử nghiệm, gửi lượt đầu, sau đó stream lượt hai hỏi về lượt trước. Kiểm tra history trước và sau. Thử JDBC chậm/lỗi ở bước ghi; đo time-to-first-chunk và token sử dụng.

**Đạt khi:** Phân biệt output đã hiện trên UI với message đã persist; không coi `maxMessages` là giới hạn token.

### Bài D — RAG và ToolCallingAdvisor

Gắn RAG Advisor có metadata filter theo tenant và một tool giả lập trên Spring AI 2.x. Đo metrics ngoài và trong vòng tool, kiểm tra số model calls, tài liệu có quyền và event tool được lưu ở kho nào nếu cần audit.

**Đạt khi:** Hiểu rằng một yêu cầu có thể có nhiều vòng model nhưng không mặc định mọi tool event xuất hiện trong chat memory cũ.

### Bài E — Lỗi, hủy và timeout

Dùng fake model phát một chunk rồi lỗi, hoặc subscriber cancel, hoặc gateway timeout. Đọc lại memory/transcript sau mỗi tình huống. Thiết kế trạng thái `INCOMPLETE` hoặc `FAILED` theo chính sách.

**Đạt khi:** Không coi partial answer là phản hồi hoàn chỉnh khi chưa được xác nhận.

### Bài F — Quyền và xóa khi stream đang chạy

Tạo hội thoại A/B thuộc hai user khác nhau. Thử truy cập sai ID để xác minh bị từ chối; stream hợp lệ cho A, rồi yêu cầu xóa A khi stream còn chạy. Kiểm tra tombstone, write trễ và các bản sao trong memory/transcript/Vector Store.

**Đạt khi:** Không rò rỉ chéo tenant hoặc hồi sinh dữ liệu đã xóa vì callback đến muộn.


---

## 18. Ma trận các sai lầm cần tránh

| Nhận định sai | Tại sao sai? | Cách xử lý |
| --- | --- | --- |
| “`StreamAdvisor` nhận `Flux<String>`.” | `adviseStream` làm việc với `Flux<ChatClientResponse>`. | `.content()` là phép chiếu thành text ở phía ChatClient. |
| “Mỗi chunk là một token.” | Provider quyết định ranh giới chunk. | Đo token từ usage/metadata phù hợp. |
| “`BaseAdvisor.after` chạy mỗi chunk.” | Mặc định chỉ chạy ở chunk mang finish reason. | Dùng `StreamAdvisor` cho từng phần tử. |
| “`onComplete` là bằng chứng đã ghi JDBC.” | Commit memory là bước riêng, có thể lỗi. | Kiểm tra trạng thái persist hoặc readback. |
| “`doFinally` luôn báo complete.” | Có cả error và cancel. | Phân loại terminal signal. |
| “Subscribe hai lần để vừa log vừa gửi SSE.” | Có thể chạy upstream và side effect nhiều lần. | Dùng một Flux gắn operator quan sát. |
| “`collectList().block()` vẫn stream dần.” | Đợi/gom toàn bộ trước khi trả. | Trả Publisher trực tiếp. |
| “Scheduler biến JDBC thành non-blocking.” | JDBC vẫn giữ worker khi chờ I/O. | Cô lập tác vụ blocking và giới hạn tải. |
| “Cancel chắc chắn ngừng chi phí provider ngay.” | Nguồn/network có thể xử lý hủy trễ. | Đo behavior và đặt giới hạn provider. |
| “Một request chỉ gọi model một lần.” | ToolCallingAdvisor có thể lặp. | Theo dõi invocation count và idempotency. |
| “Có memory thì tool history luôn đầy đủ.” | Repository Chat Memory cũ có giới hạn tool messages. | Chọn event log/Session Memory thích hợp. |
| “ID conversation đủ để xác thực quyền.” | ID chỉ là khóa định tuyến. | Authorization và metadata filter server-side. |
| “Xóa khỏi cửa sổ nghĩa là quên ở mọi nơi.” | Vector, summary, transcript, cache độc lập. | Workflow xóa có xác minh từng kho. |

---

## 19. Checklist triển khai streaming an toàn

- [ ] Xác minh phiên bản Spring AI, Reactor và chữ ký `StreamAdvisor`/`ChatClient`.
- [ ] Hiểu `.stream().content()` khác `chatResponse()` và `chatClientResponse()`.
- [ ] Biết thứ tự Advisor bằng `getOrder()` và điểm terminal gọi ChatModel.
- [ ] Không gọi model thủ công lần thứ hai khi chain đã có terminal Advisor.
- [ ] Custom `StreamAdvisor` tiếp tục chuỗi đúng một lần trong trường hợp thông thường.
- [ ] Xử lý từng chunk bằng StreamAdvisor, không dùng `BaseAdvisor.after` cho mọi phần tử.
- [ ] Có quan sát riêng complete, error, cancel, latency tới chunk đầu và tổng duration.
- [ ] Có scheduler phù hợp cho blocking work, không block thread phát chunk.
- [ ] Controller SSE trả Flux, không tự subscribe rồi trả lại cùng Publisher.
- [ ] Không dùng `collectList().block()` nếu cần hiển thị dần.
- [ ] Có kiểm thử response dài, backpressure, timeout, buffering và lỗi provider.
- [ ] Phân biệt Memory window với transcript/event log và Vector Store.
- [ ] Có chính sách lưu partial/complete khi lỗi, retry hoặc client disconnect.
- [ ] Có idempotency khi tool loop và retry tạo side effect.
- [ ] Phân quyền user/tenant trước khi truy xuất memory hoặc RAG.
- [ ] Có chính sách quên và tránh ghi dữ liệu đã bị tombstone từ stream đang chạy.
- [ ] Không ghi raw prompt hoặc raw chunks vào log production vô kiểm soát.
- [ ] Có test fake model cho `onComplete`, `onError`, `CANCEL` và concurrency.

## 20. Câu hỏi tự đánh giá

1. Kết quả của `chatClient.prompt().stream().content()` có kiểu gì?
2. `StreamAdvisor.adviseStream` nhận và trả những kiểu dữ liệu nào?
3. Phương thức nào tiếp tục chuỗi Advisor streaming?
4. Vì sao `ChatModelStreamAdvisor` thường nằm cuối chain?
5. `ChatClientResponse` khác `ChatResponse` ở điểm nào?
6. Có thể coi chunk là token không?
7. Vì sao `BaseAdvisor.after` không phải callback cho mọi chunk?
8. `onNext`, `onComplete`, `onError` và cancel khác nhau ra sao?
9. `doFinally` giúp đo gì, và vì sao nó không chứng minh ghi memory thành công?
10. Tại sao `collectList().block()` không phù hợp cho HTTP streaming?
11. Khi một Flux bị subscribe lần thứ hai, nguy cơ gì có thể phát sinh?
12. Stream bị hủy sau hai chunks có đồng nghĩa đã lưu AssistantMessage hoàn chỉnh không?
13. ToolCallingAdvisor trong Spring AI 2.x ảnh hưởng số lần model được gọi thế nào?
14. Vì sao `maxMessages(12)` không giới hạn tuyệt đối chi phí token?
15. Nếu một document vector giống câu hỏi nhưng thuộc tenant khác, cần kiểm tra tại đâu?
16. Khi người dùng xóa conversation mà stream vẫn đang chạy, bước ghi cuối cần kiểm tra gì?

**Gợi ý:** (1) `Flux<String>`; (2) `ChatClientRequest` và `StreamAdvisorChain`, trả `Flux<ChatClientResponse>`; (3) `nextStream(request)`; (4) gọi `ChatModel.stream` sau các Advisor; (5) có advisor context; (6) không; (7) chỉ trên chunk mang finish reason; (8) phần tử/hoàn tất/lỗi/hủy; (9) terminal metric, không thay transaction; (10) chờ đủ dữ liệu mới trả; (11) có thể chạy nguồn và side effect lại; (12) không; (13) nhiều vòng model/tool; (14) mỗi message có độ dài khác nhau và prompt còn nguồn khác; (15) backend và quyền server; (16) trạng thái xóa/tombstone, phiên bản và policy.

---

## 21. Tài liệu tham khảo chính thức

Các tài liệu sau có thể thay đổi theo nhánh phát hành. Hãy đối chiếu với dependency ứng dụng sử dụng:

- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `StreamAdvisor`, `StreamAdvisorChain`, thứ tự và ví dụ Reactor.
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `stream().content()`, `chatResponse()`, `chatClientResponse()` và HTTP streaming.
- [Spring AI — Writing an Advisor (2.1)](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/advisors/custom.html): `BaseAdvisor`, `StreamAdvisor`, scheduler, aggregator và xử lý response.
- [Spring AI — StreamAdvisor Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/api/StreamAdvisor.html): chữ ký `adviseStream`.
- [Spring AI — ChatModelStreamAdvisor Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/ChatModelStreamAdvisor.html): Advisor gọi model streaming ở cuối.
- [Spring AI — ChatClientMessageAggregator Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/ChatClientMessageAggregator.html): tổng hợp response để quan sát.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): cửa sổ ngữ cảnh, repository và MessageChatMemoryAdvisor.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): session event log và active view.
- [Spring AI — Tool Calling Loop (2.1)](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/tools/loop.html): vòng tool và Advisor đệ quy.
- [Project Reactor — Reference](https://projectreactor.io/docs/core/release/reference/): Flux, subscription, terminal signals, scheduler và backpressure.
- [Project Reactor — Testing](https://projectreactor.io/docs/test/release/reference/): `StepVerifier` và test reactive.

### Ghi nhớ trọng tâm

**`ChatClient.stream()` tạo đường xử lý reactive qua `StreamAdvisorChain` tới `ChatModelStreamAdvisor`, rồi đưa `ChatClientResponse` chunks ngược về các Advisor và người nhận.** `StreamAdvisor` phù hợp để xử lý từng phần tử hoặc terminal signal; `BaseAdvisor` phù hợp logic trước/sau nhưng `after` không chạy ở mọi chunk. Hệ thống đáng tin phải quản lý đúng thứ tự, scheduler, streaming cancellation, tool loop, quyền truy xuất và trạng thái lưu memory — không suy từ những ký tự đã xuất hiện trên màn hình rằng mọi bước đã hoàn tất.
