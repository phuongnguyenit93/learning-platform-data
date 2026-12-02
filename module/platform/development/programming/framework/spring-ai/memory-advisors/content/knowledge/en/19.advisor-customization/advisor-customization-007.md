# Quản lý trạng thái theo yêu cầu thay vì trường có thể thay đổi dùng chung

## 1. Bài toán: hai người cùng hỏi, một Advisor vô tình trộn dữ liệu

Giả sử ứng dụng có một `ChatClient` phục vụ nhiều người học Spring AI. Người dùng A hỏi về `ChatMemory` trong conversation A; gần như đồng thời, người dùng B hỏi về Vector Store trong conversation B. Ứng dụng đăng ký một custom Advisor để đo độ trễ, truy xuất tài liệu và gắn mã hội thoại vào kết quả.

Nếu Advisor giữ `currentConversationId`, `startTime` hoặc `lastRetrievedDocuments` trong **trường có thể thay đổi của đối tượng dùng chung**, hai lượt gọi có thể ghi đè trạng thái của nhau. Lượt A có thể nhận số liệu của B; nghiêm trọng hơn, tài liệu thuộc B có thể bị đưa vào prompt của A. Lỗi này khó tái hiện khi test tuần tự nhưng xuất hiện khi ứng dụng phục vụ nhiều request, chạy `Flux` trên các luồng khác nhau hoặc sử dụng tool calling.

Bài thuộc chương **Tùy biến Advisor** của module **SPRING_AI_MEMORY_ADVISORS**. Module học quản lý ngữ cảnh hội thoại bằng `ChatMemory`, `ChatMemoryRepository` và Advisor của `ChatClient`; kết hợp cửa sổ thông điệp, Vector Store; đồng thời kiểm soát riêng tư, chi phí và tính nhất quán. Chủ đề trực tiếp ở đây là **trạng thái thuộc về một lần gọi phải đi theo lần gọi đó**, không nằm trong biến được mọi lượt gọi dùng chung.

### Sau bài học, bạn có thể

1. Phân loại trạng thái **cấu hình**, **mỗi lần gọi**, **mỗi subscription**, **mỗi vòng tool** và **nhiều lượt hội thoại**.
2. Giải thích vì sao custom Advisor thường phải **stateless** và an toàn khi một instance được gọi đồng thời.
3. Sử dụng `ChatClientRequest.context()`, `ChatClientResponse.context()` và `mutate().context(...).build()` theo Spring AI 2.1.
4. Chuyển metadata qua Advisor chain mà không ghi dữ liệu từng request vào trường mutable.
5. Viết Advisor đồng bộ và streaming có trạng thái tách biệt, kể cả khi `Flux` có nhiều subscription.
6. Hiểu ranh giới của context với `ToolCallingAdvisor`, Session Memory và các retry.
7. Thiết kế kiểm thử đồng thời, cô lập tenant, vòng đời trạng thái và observability.

## 2. Phân loại trạng thái theo vòng đời

Không phải mọi loại trạng thái đều cần giữ ở cùng một chỗ. Trước khi thêm một biến vào Advisor, hãy hỏi: “Biến này **thuộc về cái gì, được tạo khi nào và kết thúc khi nào**?”

| Loại trạng thái | Ví dụ | Nơi lưu phù hợp | Thời gian sống |
| --- | --- | --- | --- |
| **Cấu hình Advisor** | `order`, template an toàn, tên metric | `private final` field, immutable bean config | Vòng đời Advisor |
| **Mỗi lần gọi ChatClient** | Mốc bắt đầu, trace ID, kết quả retrieval của lượt hiện tại | Biến cục bộ + `ChatClientRequest.context()` | Một lần `.call()` |
| **Mỗi subscription streaming** | Thời điểm subscribe, bộ đếm chunk, trạng thái cancel | Biến cục bộ **bên trong `Flux.defer(...)`** | Một subscription |
| **Mỗi vòng tool/recursive Advisor** | Số thứ tự round, context của một lần model call | Context của round / biến cục bộ trong orchestrator | Một vòng downstream |
| **Một turn nhiều model rounds** | Tool-call IDs đang chờ, tổng usage, kết quả đã chạy | Orchestrator/Session event log có ranh giới rõ | Một turn |
| **Nhiều turn của một conversation** | Lịch sử, summary, memory window | `ChatMemory` / `SessionRepository` / transcript DB | Nhiều request |
| **Hồ sơ người dùng xuyên hội thoại** | Sở thích đã xác minh, quyền, retention | Kho nghiệp vụ/profile có kiểm soát | Theo chính sách sản phẩm |
| **Trạng thái nghiệp vụ bền vững** | Đơn hàng, quyền truy cập, idempotency key | Database/hệ thống có thẩm quyền | Theo nghiệp vụ |

**Phân biệt quan trọng:** “mỗi HTTP request” không nhất thiết là “mỗi ChatClient call”. Một HTTP request có thể gọi model nhiều lần; một `Flux` có thể được subscribe nhiều lần; một `ChatClient.call()` có thể kích hoạt nhiều **model rounds** do tool calling. Hãy chọn phạm vi dựa trên **đơn vị thực thi** cần tách, không chỉ dựa vào tên class.

### 2.1. Một nguyên tắc thiết kế ngắn

> **State của lần gọi nằm trong biến cục bộ hoặc context của lần gọi; state cần tồn tại qua các lượt phải ở kho được quản lý và phân quyền; cấu hình Advisor dùng chung chỉ nên bất biến.**

`ChatClient` và Advisor đăng ký ở `defaultAdvisors(...)` thường được tái sử dụng trên nhiều request, nên giữ metadata của user A trong field của Advisor là không an toàn.

## 3. Phản ví dụ: field mutable biến Advisor thành kho dữ liệu chung

Code dưới đây **cố ý sai**:

```java
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;

public final class UnsafeAuditAdvisor implements CallAdvisor {

    // SAI: một instance có thể phục vụ hàng trăm request đồng thời.
    private String currentConversationId;
    private long startedNanos;

    @Override
    public String getName() {
        return "UnsafeAuditAdvisor";
    }

    @Override
    public int getOrder() {
        return 100;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request, CallAdvisorChain chain) {

        currentConversationId =
            (String) request.context().get("conversationId");
        startedNanos = System.nanoTime();

        ChatClientResponse response = chain.nextCall(request);

        long elapsed = System.nanoTime() - startedNanos;
        System.out.printf("conversation=%s elapsed=%d%n",
            currentConversationId, elapsed);

        return response;
    }
}
```

### 3.1. Race condition có thể xảy ra

```text
Thời điểm       Thread A / conversation A          Thread B / conversation B
----------------------------------------------------------------------------
t1              currentConversationId = A
t2              startedNanos = 1.000
t3              nextCall(A) chờ model
t4                                                    currentConversationId = B
t5                                                    startedNanos = 2.000
t6                                                    nextCall(B) chờ model
t7              response A về
t8              đọc currentConversationId = B
t9              elapsed A tính từ startedNanos = 2.000
t10             log sai: conversation B + thời gian của A
```

Với truy xuất RAG, nếu field chứa `lastDocuments` thay vì mốc thời gian, hậu quả có thể là **lộ tài liệu B vào prompt của A**, không chỉ sai metrics.

### 3.2. Các cách chữa lỗi không đúng bản chất

- Thêm `volatile` cho field: chỉ làm một số thao tác đọc/ghi có khả năng quan sát giá trị mới; **không cô lập theo request** và không giữ bộ trạng thái nhiều trường nhất quán.
- Dùng `AtomicReference<String>`: phép gán nguyên tử nhưng **vẫn chỉ có một ô nhớ chung** cho mọi người dùng.
- Đặt `synchronized` cho toàn bộ `adviseCall`: có thể ngăn ghi đè nhưng **tuần tự hóa mọi request**, giữ lock trong lúc chờ LLM, giảm throughput và dễ gây nghẽn.
- Khai báo Advisor ở scope `@RequestScope`: có thể đổi vòng đời bean theo HTTP nhưng **không giải quyết mọi dạng gọi nền, multi-round, stream hay subscription**; tăng phức tạp không cần thiết.
- Chỉ dùng `ThreadLocal`: với Reactor, `publishOn`, `subscribeOn` hoặc async callbacks, xử lý có thể chuyển thread; thread của pool còn được tái sử dụng cho user khác.

**Giải pháp đúng:** làm Advisor không giữ state riêng của lần gọi trong field. Sử dụng biến cục bộ, context đi theo request/response, hoặc kho bền vững khi state phải sống lâu hơn một lần gọi.

## 4. Spring AI 2.1: request và response đều có context riêng

Các API chính:

| Kiểu | Package | Dữ liệu chính |
| --- | --- | --- |
| `CallAdvisor`, `CallAdvisorChain` | `org.springframework.ai.chat.client.advisor.api` | Chuỗi Advisor đồng bộ |
| `StreamAdvisor`, `StreamAdvisorChain` | `org.springframework.ai.chat.client.advisor.api` | Chuỗi Advisor streaming |
| `ChatClientRequest` | `org.springframework.ai.chat.client` | `Prompt` và `Map<String, Object> context` |
| `ChatClientResponse` | `org.springframework.ai.chat.client` | `ChatResponse` và context |
| `BaseAdvisor` | `org.springframework.ai.chat.client.advisor.api` | Mẫu `before(...)`/`after(...)` cho cả call/stream |

**Lưu ý import:** `ChatClientRequest` và `ChatClientResponse` nằm ở package `org.springframework.ai.chat.client`, không nằm trong `...advisor.api`. Interface Advisor mới nằm ở `...advisor.api`.

Hai record được giản lược:

```java
public record ChatClientRequest(
    Prompt prompt,
    Map<String, Object> context) {}

public record ChatClientResponse(
    ChatResponse chatResponse,
    Map<String, Object> context) {}
```

Đây là **mẫu chữ ký diễn giải**, không phải mã nguồn định nghĩa lại class; API thật có chú thích nullability và các builder. Hai accessor có thể sử dụng là:

```java
request.prompt();
request.context();

response.chatResponse();
response.context();
```

Context là **advisor context**, không phải nội dung message mô hình tự động nhìn thấy. Một Advisor có thể đưa dữ liệu từ context vào prompt khi được thiết kế như vậy, nhưng gọi `request.context().get(...)` tự nó không làm dữ liệu này xuất hiện trong `SystemMessage`.

### 4.1. Context được tạo khi nào?

Khi bạn gọi:

```java
ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(new ScopedDurationAdvisor())
    .build();

String answer = client.prompt()
    .user("Giải thích ChatMemory.")
    .advisors(a -> a.param(
        ScopedDurationAdvisor.TRACE_TAG,
        "lesson-request-123"))
    .call()
    .content();
```

`.advisors(a -> a.param(key, value))` đưa **tham số cho lượt gọi đó** vào context. Một request khác dùng client này **không mặc nhiên kế thừa trace tag của lượt trước**.

### 4.2. Context là bản đồ không đổi ở cấp cấu trúc

Không nên cập nhật như sau:

```java
// SAI: không được giả định map do API trả cho phép put trực tiếp.
request.context().put("com.example.started", System.nanoTime());
```

Spring AI cung cấp builder để tạo bản request đã thay đổi:

```java
ChatClientRequest changed = request.mutate()
    .context("com.example.started", System.nanoTime())
    .build();

return chain.nextCall(changed);
```

Tương tự với response:

```java
ChatClientResponse changedResponse = response.mutate()
    .context("com.example.elapsedMs", 250L)
    .build();
```

**Bất biến ở cấp map không đồng nghĩa bất biến sâu.** Nếu đặt `ArrayList<Document>` có thể thay đổi vào context, một Advisor khác vẫn có thể sửa chính danh sách đó. Hãy ưu tiên `String`, `Long`, `record` bất biến hoặc `List.copyOf(...)` của phần metadata an toàn; không chuyền reference tới đối tượng request/session có thể bị mutate tùy tiện.

## 5. Ví dụ chuẩn: Advisor đồng bộ dùng biến cục bộ và context

Ví dụ sau đo duration của phần downstream và trả `elapsedMs` trong `ChatClientResponse.context()`. Nó không lưu bất kỳ thông tin nào của từng user vào field của Advisor.

```java
import java.util.concurrent.TimeUnit;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.core.Ordered;

public final class ScopedDurationAdvisor implements CallAdvisor {

    private static final Logger log =
        LoggerFactory.getLogger(ScopedDurationAdvisor.class);

    // Key cố định, có namespace để tránh đụng với Advisor khác.
    public static final String TRACE_TAG =
        ScopedDurationAdvisor.class.getName() + ".traceTag";
    public static final String ELAPSED_MS =
        ScopedDurationAdvisor.class.getName() + ".elapsedMs";

    private static final String START_NANOS =
        ScopedDurationAdvisor.class.getName() + ".startedNanos";

    @Override
    public String getName() {
        return "ScopedDurationAdvisor";
    }

    @Override
    public int getOrder() {
        // Đặt trước vòng tool để đo cả lượt ChatClient call.
        return Ordered.HIGHEST_PRECEDENCE + 100;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        long started = System.nanoTime();

        ChatClientRequest scoped = request.mutate()
            .context(START_NANOS, started)
            .build();

        try {
            ChatClientResponse result = chain.nextCall(scoped);

            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - started);

            // Xem giá trị request-scoped trong context.
            Object traceTag = result.context().get(TRACE_TAG);

            log.info("advisor={} hasTraceTag={} elapsedMs={}",
                getName(), traceTag != null, elapsedMs);

            // Đính kèm số liệu, không ghi lại vào field của Advisor.
            return result.mutate()
                .context(ELAPSED_MS, elapsedMs)
                .build();
        }
        catch (RuntimeException ex) {
            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - started);
            log.warn("advisor={} failed elapsedMs={}",
                getName(), elapsedMs);
            throw ex;
        }
    }
}
```

### 5.1. Cách gọi và cách đọc kết quả

```java
import org.springframework.ai.chat.client.ChatClientResponse;

ChatClientResponse full = client.prompt()
    .user("Nhắc lại bài học về Advisor chain.")
    .advisors(a -> a.param(
        ScopedDurationAdvisor.TRACE_TAG, "trace-abc"))
    .call()
    .chatClientResponse();

Object duration = full.context()
    .get(ScopedDurationAdvisor.ELAPSED_MS);

if (duration instanceof Long millis) {
    System.out.println("Thời gian downstream (ms): " + millis);
}
```

**Chọn `.chatClientResponse()` nếu caller cần context.** `.call().content()` chỉ lấy văn bản; đừng gọi tiếp `.chatResponse()` hoặc `.chatClientResponse()` trên cùng response spec chỉ để đọc thêm metadata vì mỗi terminal method có thể kích hoạt một lần thực thi khác.

### 5.2. Tại sao ví dụ an toàn hơn?

- Các field là `static final` hoặc không tồn tại; không có `currentRequest`, `currentUser` hay `lastElapsed` dùng chung.
- `started` là biến cục bộ: mỗi invocation có bản riêng, kể cả khi cùng một Advisor instance đang chạy trên nhiều thread.
- `request.mutate().context(...)` tạo bản request mới mang state tương ứng lượt gọi.
- `result.mutate().context(...)` đưa kết quả đo về đúng response của lượt đó.
- `try/catch` ghi nhận lỗi rồi **ném tiếp**; không nuốt exception của Memory Advisor/Vector Store.
- Log chỉ chứa metadata an toàn, không in nguyên prompt, khóa API hay nội dung truy xuất.

Lưu ý rằng số đo bao gồm những gì **nằm phía sau Advisor theo order**: nếu tool loop và Memory Advisor ở downstream thì độ trễ có thể bao gồm cả các vòng model/tool, đọc/ghi memory. Không gọi nó là “thời gian thuần của Chat Model” khi phạm vi thực tế rộng hơn.

## 6. Chia sẻ state giữa hai Advisor qua context

Không phải lúc nào logic tạo và logic đọc metadata nằm trong cùng Advisor. Có thể dùng một Advisor đặt sớm ở đường request, Advisor khác đặt gần model để ghi các quan sát kỹ thuật, rồi để kết quả đi lên.

```text
ChatClientRequest (traceTag=abc)
   │
   ▼
Advisor A (order=100): thêm startedNanos vào request.context
   │
   ▼
Advisor B (order=200): đọc startedNanos, gắn retrieval metadata
   │
   ▼
Chat Model
   │
   ▼
Advisor B (response): bổ sung metadata của lượt
   │
   ▼
Advisor A (response): đọc context + tính duration
   │
   ▼
ChatClientResponse
```

### 6.1. Ghi key với namespace

```java
public final class AdvisorKeys {
    private AdvisorKeys() {}

    public static final String RETRIEVED_SOURCE_IDS =
        "com.example.ai.advisor.retrieval.sourceIds";

    public static final String REQUEST_KIND =
        "com.example.ai.advisor.requestKind";
}
```

Đừng dùng key quá chung như `"id"`, `"docs"` hoặc `"started"` vì một Advisor khác có thể dùng cùng key. Key cố định nên có namespace theo class hoặc tổ chức. Khi phối hợp plugin/Advisor bên thứ ba, đọc hợp đồng key mà thư viện định nghĩa thay vì tự bịa key giống tên và mong được hỗ trợ.

### 6.2. Chỉ truyền thông tin phù hợp

Ví dụ một Advisor đã truy hồi ba document từ Vector Store có thể gửi **danh sách ID nguồn** xuống chain:

```java
import java.util.List;

List<String> sourceIds = documents.stream()
    .map(Document::getId)
    .filter(java.util.Objects::nonNull)
    .toList();

ChatClientRequest nextRequest = request.mutate()
    .context(AdvisorKeys.RETRIEVED_SOURCE_IDS,
        List.copyOf(sourceIds))
    .build();

return chain.nextCall(nextRequest);
```

Đoạn này là **một phần bên trong custom Advisor**, giả định `documents` đã được truy hồi **sau khi kiểm tra quyền theo tenant**. Nó không có ý nghĩa rằng `Document` tự động được phép hiển thị ra ngoài.

Khi caller cần nguồn RAG, hãy ánh xạ sang DTO chứa những field cho phép công khai. Không trả nguyên `response.context()` vì map có thể chứa tham số nội bộ hoặc đối tượng chứa dữ liệu nhạy cảm.

### 6.3. Đường response cũng có thể bổ sung context

```java
ChatClientResponse downstream = chain.nextCall(request);

ChatClientResponse enriched = downstream.mutate()
    .context("com.example.ai.advisor.qualityChecked", true)
    .build();

return enriched;
```

Trong code này, `qualityChecked=true` chỉ nên được gắn khi **ứng dụng thật sự đã chạy bước kiểm tra**. Không gắn cờ “verified” vì model tự khẳng định câu trả lời đúng. Trạng thái an toàn/ủy quyền phải được xác nhận bởi hệ thống có thẩm quyền.

## 7. Context không phải `ChatMemory` và không tồn tại qua các lượt

Một lỗi hay gặp là hiểu rằng vì context được truyền dọc Advisor chain nên nó sẽ trở thành memory dài hạn.

```mermaid
flowchart LR
    A["Call 1: request.context"] --> B["Advisor chain 1"]
    B --> C["response.context của call 1"]
    D["Call 2: request.context mới"] --> E["Advisor chain 2"]
    C -. "Không tự sao chép" .-> D
    F[("ChatMemory / SessionRepository")] <--> B
    F <--> E
```

**Context của một lần gọi** phù hợp với thời gian, trace metadata, lựa chọn retrieval hoặc state tạm. Khi `.call()` kết thúc, context đó không tự được lưu cho lần `.call()` tiếp theo.

| Cần nhớ gì? | Dùng gì? |
| --- | --- |
| Đã bắt đầu lượt hiện tại lúc nào? | Biến cục bộ/context |
| Lượt này đang dùng `traceTag` nào? | Context, correlation ID |
| Tin nhắn user/assistant từ hôm qua | `ChatMemoryRepository`/Session event log |
| Những message được chọn vào cửa sổ prompt | `ChatMemory`/Session active view |
| Sở thích dài hạn đã được xác minh | Profile memory có quyền và vòng đời rõ |
| Đoạn ký ức tương đồng từ hội thoại | Vector Store với lọc nguồn/tenant |
| Idempotency khi HTTP retry hoặc chạy tool lại | Kho bền vững ngoài context |
| Trạng thái phê duyệt tool sau khi server restart | Workflow/session/event store bền vững |

### 7.1. Với `MessageChatMemoryAdvisor`

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(
        new ScopedDurationAdvisor(),
        MessageChatMemoryAdvisor.builder(chatMemory).build())
    .build();

String answer = chatClient.prompt()
    .user("Tôi đang học chủ đề nào?")
    .advisors(a -> a
        .param(ChatMemory.CONVERSATION_ID, verifiedConversationId)
        .param(ScopedDurationAdvisor.TRACE_TAG, safeTraceTag))
    .call()
    .content();
```

`verifiedConversationId` phải do backend kiểm tra quyền sở hữu. Việc đặt `ChatMemory.CONVERSATION_ID` vào Advisor context **không tự cấp quyền** truy cập history. `ScopedDurationAdvisor` đọc trace tag cho lượt hiện tại; `MessageChatMemoryAdvisor` đọc conversation ID để tải/lưu hội thoại. Hai key có mục đích riêng.

**Lưu ý phiên bản:** `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` được đánh dấu deprecated từ Spring AI 2.1.0, hướng thay thế là Session Memory; ví dụ này vẫn hữu ích khi bảo trì mã hiện hữu.

### 7.2. Với `SessionAdvisors` của Spring AI 2.1

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.advisor.SessionAdvisors;

ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(new ScopedDurationAdvisor())
    .defaultAdvisors(
        SessionAdvisors.builder(sessionService).build())
    .build();

String answer = client.prompt()
    .user("Ở lượt trước tôi đã hỏi điều gì?")
    .advisors(SessionAdvisors.session(verifiedSessionId))
    .advisors(a -> a.param(
        ScopedDurationAdvisor.TRACE_TAG, safeTraceTag))
    .call()
    .content();
```

Session Memory lưu sự kiện hội thoại ở `SessionRepository` và xây active view; context request chỉ truyền session ID và metadata của **lượt thực thi hiện tại**. Không nên gắn event log/`SessionService` vào một static mutable field của Advisor rồi cho mọi user dùng chung khóa truy cập mà không kiểm tra quyền.

## 8. Streaming: trạng thái phải thuộc từng subscription

Trong Reactor, `.stream()` trả `Flux<ChatClientResponse>` tại mức `StreamAdvisor`. Một `Flux` thường là **cold publisher**: tạo được object `Flux` chưa chứng minh đã gọi model; mỗi subscription có thể kích hoạt một lần thực thi mới.

Nếu một custom StreamAdvisor khai báo:

```java
// PHẢN VÍ DỤ: bộ đếm là field dùng chung cho mọi subscriber.
private final java.util.concurrent.atomic.AtomicLong chunkCount =
    new java.util.concurrent.atomic.AtomicLong();

@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request, StreamAdvisorChain chain) {
    return chain.nextStream(request)
        .doOnNext(chunk -> chunkCount.incrementAndGet());
}
```

thì dù `AtomicLong` thread-safe, số đếm là **tổng chung nhiều request/subscription**, không phải số chunk của một lần gọi. Không thể sửa bằng cách reset `chunkCount.set(0)` lúc subscribe: subscriber khác có thể đang chạy.

### 8.1. Ví dụ StreamAdvisor dùng `Flux.defer(...)`

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.core.Ordered;

import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

public final class ScopedStreamStatsAdvisor implements StreamAdvisor {

    private static final Logger log =
        LoggerFactory.getLogger(ScopedStreamStatsAdvisor.class);

    private static final String START_KEY =
        ScopedStreamStatsAdvisor.class.getName() + ".startedNanos";

    @Override
    public String getName() {
        return "ScopedStreamStatsAdvisor";
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 100;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain) {

        // Mỗi subscription được cấp thời gian và bộ đếm mới.
        return Flux.defer(() -> {
            long started = System.nanoTime();
            AtomicLong chunks = new AtomicLong();

            ChatClientRequest scoped = request.mutate()
                .context(START_KEY, started)
                .build();

            return chain.nextStream(scoped)
                .doOnNext(chunk -> chunks.incrementAndGet())
                .doFinally(signal -> {
                    long ms = TimeUnit.NANOSECONDS.toMillis(
                        System.nanoTime() - started);

                    // Không in chunks, prompt hay dữ liệu từ context.
                    log.info("advisor={} endSignal={} chunks={} elapsedMs={}",
                        getName(), signal, chunks.get(), ms);
                });
        });
    }
}
```

**Đặc điểm an toàn:** `started` và `chunks` được tạo **bên trong `Flux.defer(...)`**, nên mỗi subscription nhận đối tượng riêng. Advisor chỉ giữ logger và key hằng số; cùng một instance có thể phục vụ nhiều luồng.

### 8.2. Không đánh đồng tín hiệu hoàn tất

- `SignalType.ON_COMPLETE`: publisher đang được quan sát hoàn tất bình thường.
- `SignalType.ON_ERROR`: publisher có lỗi.
- `SignalType.CANCEL`: subscriber ngừng nhận, chẳng hạn client SSE đóng kết nối hoặc dùng `take(n)`.
- `doFinally` chạy trong cả ba trường hợp, nên **không** được coi mọi lần callback này chạy là “trả lời đầy đủ”.
- Chỉ có chunk `onNext` không chứng minh đã lưu assistant message hoàn chỉnh trong Memory Advisor.

`ScopedStreamStatsAdvisor` chỉ đo vòng đời **publisher tại vị trí nó quan sát**. Muốn xác minh memory đã commit, cần đọc repository/session log sau normal completion theo hợp đồng của Memory Advisor; không dùng duration log làm chứng từ persistence.

### 8.3. Tại sao không chỉ dùng `ThreadLocal`?

Một pipeline có thể chuyển thread:

```java
return chain.nextStream(request)
    .publishOn(reactor.core.scheduler.Schedulers.boundedElastic())
    .map(response -> {
        // Không tự giả định ThreadLocal ở HTTP thread còn tồn tại.
        return response;
    });
```

`ThreadLocal` ràng buộc dữ liệu với **thread**, không với subscription. Khi Reactor hoặc scheduler chuyển thread, nó có thể bị mất; trên thread pool, dữ liệu không được cleanup còn có nguy cơ lẫn request. Dùng context của Spring AI cho metadata Advisor; khi cần Reactor `Context`, phải truyền/đọc nó theo API Reactor và kiểm tra bridge của từng thư viện, không mặc định hai loại context là một.

### 8.4. `BaseAdvisor` và streamed chunks

`BaseAdvisor` cung cấp `before(...)`/`after(...)` dùng được cho `call()` và `stream()`, phù hợp khi logic chỉ kiểm tra/đổi request/response đơn giản. Nhưng trong streaming, các response có thể đến theo **nhiều chunks**. Nếu mục đích là “đo **một lần** khi toàn bộ stream kết thúc”, không nên trông chờ `after(...)` luôn chỉ chạy đúng một lần: hãy dùng `StreamAdvisor` với lifecycle signal hoặc bộ tổng hợp response được thiết kế cho streaming.

Nếu cần phản hồi assistant hoàn chỉnh, `ChatClientMessageAggregator` có thể tổng hợp stream để quan sát một response cuối, nhưng không nên ép `Flux` thành `block()` trong reactive pipeline. Lưu ý aggregator không phải nơi thích hợp để tùy tiện chỉnh response đang được phát theo từng chunk.

## 9. Nhiều vòng tool: mỗi round có thể có context riêng

Một `ChatClient.call()` có thể dẫn đến nhiều lời gọi model nếu `ToolCallingAdvisor` thực thi công cụ và tiếp tục hội thoại. Trong Spring AI 2.1, một số Advisor nằm **bên trong** vòng tool và có thể chạy cho từng model round.

```text
Custom Advisor (order nhỏ, chạy ngoài loop)
  ├─ Khởi tạo trace cho lượt ChatClient
  │
  └─ ToolCallingAdvisor
       ├─ Round 1: Advisor bên trong + Model → tool call
       ├─ Round 2: Advisor bên trong + Model → tool call
       └─ Round 3: Advisor bên trong + Model → final
  │
  └─ Kết thúc trace ở tầng ngoài
```

**Điểm quan trọng:** context mà một Advisor bên trong tool loop tạo ở **round 1** chỉ nên được xem là dữ liệu của round đó. Recursive Advisor tạo request cho những vòng sau; **không bảo đảm key mới của round 1 được mang sang round 2**.

### 9.1. Chọn order theo mục tiêu

| Mục tiêu | Đặt Advisor ở đâu? | Điều cần kiểm tra |
| --- | --- | --- |
| Đo một lần cho **toàn bộ ChatClient call** | Trước `ToolCallingAdvisor`, order nhỏ hơn | Có bao gồm các vòng tool và các Advisor downstream |
| Quan sát **mỗi model round** | Sau `ToolCallingAdvisor`, order lớn hơn | Có thể nhận prompt kết thúc bằng tool results, không phải user text |
| Áp dụng giới hạn cho **toàn turn** | Outside loop + state trong orchestrator có scope phù hợp | Không lặp side effect |
| Kiểm tra/biến đổi từng response của model | Inside loop | Phân biệt intermediate tool-call response và final assistant |
| Ghi event durable | Session repository/workflow DB | Không trùng khi retry, restart hoặc callback lặp |

`ToolCallingAdvisor.DEFAULT_ORDER` trong 2.1 có mức tương đối `Ordered.HIGHEST_PRECEDENCE + 300`. Khi có nhiều recursive advisors, một Advisor càng ở sâu có thể chạy nhiều lần hơn nữa.

### 9.2. Vì sao `getLastUserMessage()` có thể đánh lừa?

Ở round đầu, request có thể chứa câu hỏi của user. Nhưng ở round tiếp theo, request có thể kết thúc bằng `ToolResponseMessage` và không có user message mới. Một custom Advisor luôn đọc `request.prompt().getUserMessage().getText()` rồi giả định đó là yêu cầu hiện tại có thể xử lý sai.

Hãy xác định rõ khi nào cần xử lý **câu hỏi gốc của turn**. Nếu phải biết nó qua nhiều rounds, dùng state do orchestrator ngoài loop cung cấp có hợp đồng rõ ràng hoặc lấy message có nguồn đã được lưu ở session; không gán lại trường mutable `lastUserQuestion` trong Advisor.

### 9.3. Retry và các side effect

Context của một lần gọi không bền qua HTTP retry, server restart hay nhiều model rounds trừ khi ứng dụng truyền lại có chủ đích. Vì vậy:

- Dùng `requestId`/idempotency key trong **kho bền vững** nếu có gửi email, thanh toán, đặt hàng, xóa dữ liệu.
- Không dùng `context.put("alreadySent", true)` như cơ chế duy nhất ngăn thực thi tool hai lần.
- Khi custom recursive Advisor dùng `CallAdvisorChain.copy(this)`, đặt giới hạn vòng, tổng hợp usage và xác định rõ state nào thuộc vòng hay toàn lượt.
- Với Session Memory 2.1, event log giúp quản lý tool call/result và active view; context không thay thế event log.

## 10. Context mutable ở bên trong vẫn có thể gây race

Một map không cho `put` trực tiếp không đồng nghĩa các **giá trị** an toàn khi chia sẻ. Xét ví dụ:

```java
// PHẢN VÍ DỤ: object được gắn vào context vẫn là mutable.
List<String> sharedSourceIds = new ArrayList<>();

ChatClientRequest scoped = request.mutate()
    .context("com.example.sourceIds", sharedSourceIds)
    .build();

// Một nơi khác:
sharedSourceIds.add("document-owned-by-another-request");
```

Nếu giá trị này được lưu ở trường singleton hoặc được tái dùng giữa các request, dữ liệu vẫn lẫn nhau. `Map<String,Object>` không tự deep-copy mọi object.

### 10.1. Ưu tiên snapshot bất biến

```java
List<String> stableSourceIds = List.copyOf(sourceIds);

ChatClientRequest scoped = request.mutate()
    .context(AdvisorKeys.RETRIEVED_SOURCE_IDS, stableSourceIds)
    .build();
```

Với metadata nhiều thuộc tính, có thể dùng `record`:

```java
public record RetrievalAudit(
    String verifiedTenantId,
    String queryCategory,
    List<String> sourceIds
) {
    public RetrievalAudit {
        sourceIds = List.copyOf(sourceIds);
    }
}
```

`record` giúp đối tượng không bị đổi bằng setter, nhưng nếu một thành phần vẫn trỏ tới list mutable thì cần copy như trên. Đừng nhét `DataSource`, `HttpServletRequest`, user credential, access token, connection hoặc đối tượng có vòng đời riêng vào context chỉ để tiện gọi lại ở một Advisor khác.

### 10.2. Khi nào dùng `ConcurrentHashMap`?

Chỉ khi bạn **thực sự cần một registry lâu hơn một request** như tác vụ nền đang chờ hủy, và bạn có cơ chế giới hạn kích thước, TTL, cleanup, phân quyền và ID ổn định. Khi đó nó đã là một **subsystem** riêng, không phải giải pháp mặc định cho state của Advisor. Trên nhiều JVM/pod, `ConcurrentHashMap` không chia sẻ trạng thái giữa instance; dùng kho bền vững/phân tán theo yêu cầu sản phẩm.

## 11. Bảo vệ quyền riêng tư và metadata theo request

Context có thể giữ `tenantId`, `conversationId`, `sessionId`, trace ID và thông tin về retrieval. Nhưng **đặt một giá trị vào context không đồng nghĩa đã xác thực giá trị đó**.

### 11.1. Quy trình an toàn

```mermaid
sequenceDiagram
    participant U as Client
    participant B as Backend service
    participant A as ChatClient + Advisors
    participant R as Memory/Vector Store
    participant M as Chat Model
    U->>B: question + appConversationId
    B->>B: Xác thực principal / kiểm tra quyền conversation
    B->>A: question + verifiedConversationId + safeTraceTag
    A->>R: Truy cập theo tenant và conversation đã xác thực
    R-->>A: Đúng phạm vi dữ liệu
    A->>M: Prompt đã chọn ngữ cảnh có quyền
    M-->>A: ChatResponse
    A-->>B: Content + context metadata nội bộ
    B-->>U: DTO chỉ chứa field được phép hiển thị
```

`.advisors(a -> a.param(...))` là cách truyền tham số, **không tự kiểm tra principal**, không ngăn người dùng tự khai ID và không bảo đảm Vector Store có filter tenant.

### 11.2. Những điều không nên ghi vào context/log

| Loại dữ liệu | Vấn đề | Hướng xử lý |
| --- | --- | --- |
| API key/access token | Có thể lộ qua debug/log/exception | Giữ trong secret manager và service bảo vệ |
| Nguyên văn prompt/hội thoại | Dễ chứa PII và nội dung nhạy cảm | Ghi metric tối thiểu; nếu cần log phải kiểm soát quyền/retention |
| Toàn bộ `List<Document>` | Có thể chứa nội dung nội bộ không được phép hiển thị | Chỉ giữ các ID đã kiểm tra, tối thiểu hóa |
| `tenantId` lấy từ model output | Model có thể bị prompt injection | Lấy từ principal đã xác thực |
| Trace tag không kiểm soát | Tăng cardinality và vô tình lộ định danh | Tạo correlation ID ở server, đặt quy tắc format |
| Kết quả tool có side effect | Không phải state tạm vô hại | Lưu event/transaction có idempotency |

Không dùng `request.toString()` hay `response.toString()` để log nguyên record ở production: các biểu diễn này có thể chứa prompt, context và dữ liệu liên quan.

### 11.3. Xóa hội thoại khi một lượt còn đang chạy

Nếu user xóa conversation A đúng lúc một Advisor đang truy hồi/đợi model, **context của lượt A vẫn còn trong RAM**. Khi response muộn về, ứng dụng không được tự động ghi memory và “hồi sinh” dữ liệu đã xóa.

Hãy dùng trạng thái bền vững `ACTIVE/DELETING/DELETED`, kiểm tra trước khi append vào Session/ChatMemory/Vector Store, điều phối tối đa một active turn theo chính sách và đối soát các tác vụ đang chạy. Một boolean trong context không đủ để thực thi quyết định xóa xuyên nhiều instance.

## 12. Quan sát/metrics: tránh nhầm tổng số lần với trạng thái của từng lượt

Một Advisor đo lường nên trả lời rõ:

- **Gọi nào?** correlation/request ID đã được kiểm soát.
- **Đo phần nào?** toàn `ChatClient.call()` hay từng model round.
- **Kết thúc thế nào?** success, error, cancel.
- **Số token và số model rounds?** lấy từ usage/observability đúng phạm vi.
- **Có lưu memory không?** xác minh từ repository/session event, không suy ra từ `doFinally`.
- **Lỗi gì?** model/provider, vector search, DB, timeout hay quyền truy cập.

### 12.1. Bảng phân biệt

| Bộ đếm/số liệu | Scope | Cách diễn giải |
| --- | --- | --- |
| `requestDurationMs` | Một ChatClient call | Gồm các Advisor phía sau và tool rounds nếu được bao quanh |
| `roundDurationMs` | Một model round | Có thể có nhiều lần trong một ChatClient call |
| `streamChunkCount` | Một subscription | Không tương đương token hoặc số lần model gọi |
| `memoryMessagesWritten` | Một repository/session write | Chịu ảnh hưởng filter, window eviction, lỗi ghi |
| `retrievedDocumentCount` | Một truy vấn Vector Store | Không bảo đảm mọi document đều đúng hoặc được phép hiển thị |
| `tokenUsage` | Phản hồi theo hợp đồng provider/Spring AI | Cần xét usage qua nhiều rounds, caching, output |
| `errorCount` | Một nhánh cụ thể | Phải nói rõ có bắt/chuyển đổi error hay không |

Một số métric có thể được framework cung cấp qua Micrometer Observation. Không nhất thiết viết custom Advisor chỉ để tự tạo lại những span/timer đã có; khi viết hãy đối chiếu trước để tránh cộng dồn duration của các span lồng nhau.

### 12.2. Không dùng `getName()` làm nhãn ID của request

`getName()` nên là tên Advisor **cố định, phân biệt được lớp**. Nếu đặt `getName()` trả cả user ID hoặc trace ID, tên span/metric trở nên nhiều giá trị (high cardinality), khó quan sát và có thể lộ thông tin. Dùng thuộc tính observability an toàn ở đúng kênh; không coi context có thể đưa thẳng hết vào telemetry.

## 13. Kiểm thử unit: xác nhận context và không có field ghi đè

Ví dụ dùng Mockito và JUnit 5, **không gọi Chat Model thật**. `CallAdvisorChain` giả trả `ChatClientResponse` có context của request nó nhận, giúp kiểm tra context được chuyển tiếp và response có thêm duration.

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.prompt.Prompt;

class ScopedDurationAdvisorTest {

    @Test
    void contextIsPerInvocationAndForwarded() {
        ScopedDurationAdvisor advisor = new ScopedDurationAdvisor();
        CallAdvisorChain chain = mock(CallAdvisorChain.class);

        when(chain.nextCall(any(ChatClientRequest.class)))
            .thenAnswer(invocation -> {
                ChatClientRequest received = invocation.getArgument(0);
                return new ChatClientResponse(null, received.context());
            });

        ChatClientRequest request = new ChatClientRequest(
            new Prompt("Giải thích bộ nhớ."),
            Map.of(ScopedDurationAdvisor.TRACE_TAG, "trace-A")
        );

        ChatClientResponse response =
            advisor.adviseCall(request, chain);

        assertEquals("trace-A",
            response.context().get(ScopedDurationAdvisor.TRACE_TAG));
        assertTrue(response.context()
            .get(ScopedDurationAdvisor.ELAPSED_MS) instanceof Long);

        // Context ban đầu của caller không bị thêm key timing.
        assertFalse(request.context()
            .containsKey(ScopedDurationAdvisor.ELAPSED_MS));

        verify(chain, times(1)).nextCall(any(ChatClientRequest.class));
    }
}
```

Kỳ vọng test: callback downstream nhận request có thêm `startedNanos`, response trả về giữ `traceTag` và có `elapsedMs`; input `request` ban đầu không bị sửa tại chỗ.

### 13.1. Kiểm thử lỗi phải đi ra ngoài

```java
@Test
void rethrowsDownstreamFailure() {
    ScopedDurationAdvisor advisor = new ScopedDurationAdvisor();
    CallAdvisorChain chain = mock(CallAdvisorChain.class);

    when(chain.nextCall(any(ChatClientRequest.class)))
        .thenThrow(new IllegalStateException("DB unavailable"));

    ChatClientRequest request = new ChatClientRequest(
        new Prompt("Hello"), Map.of());

    assertThrows(IllegalStateException.class,
        () -> advisor.adviseCall(request, chain));
}
```

Đây là ví dụ phương thức test nằm trong class kiểm thử có các import Mockito/JUnit ở trên. Không nuốt exception rồi tự trả câu “thành công” khi bước ghi memory hay kiểm tra quyền bị lỗi.

## 14. Kiểm thử đồng thời: cố tình xen kẽ hai cuộc gọi

Unit test chỉ gọi lần lượt A rồi B chưa phát hiện lỗi field mutable. Cần mô phỏng **overlap** khi cả hai invocation đang ở `chain.nextCall(...)`.

### 14.1. Kịch bản dùng CountDownLatch

```text
1. Dùng cùng MỘT instance ScopedDurationAdvisor.
2. Tạo request A với traceTag=A, request B với traceTag=B.
3. Hai thread bắt đầu adviseCall gần như cùng lúc.
4. Fake chain chặn tới khi cả hai request đã đi vào nextCall.
5. Cho hai thread chạy tiếp rồi trả response với context riêng.
6. Xác nhận result A giữ tag A, result B giữ tag B.
7. Lặp với UnsafeAuditAdvisor để thấy field dùng chung bị ghi đè.
```

### 14.2. Ví dụ kiểm thử đồng thời có kết quả xác định

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.Map;
import java.util.concurrent.*;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.prompt.Prompt;

class ScopedDurationConcurrencyTest {

    @Test
    void concurrentCallsKeepTheirOwnContext() throws Exception {
        var advisor = new ScopedDurationAdvisor();
        var bothInsideChain = new CountDownLatch(2);

        CallAdvisorChain fakeChain = mock(CallAdvisorChain.class);
        when(fakeChain.nextCall(any(ChatClientRequest.class)))
            .thenAnswer(invocation -> {
                ChatClientRequest received = invocation.getArgument(0);
                bothInsideChain.countDown();

                if (!bothInsideChain.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Test did not overlap");
                }

                return new ChatClientResponse(null, received.context());
            });

        ChatClientRequest a = new ChatClientRequest(
            new Prompt("Question A"),
            Map.of(ScopedDurationAdvisor.TRACE_TAG, "A"));
        ChatClientRequest b = new ChatClientRequest(
            new Prompt("Question B"),
            Map.of(ScopedDurationAdvisor.TRACE_TAG, "B"));

        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<ChatClientResponse> fA =
                CompletableFuture.supplyAsync(
                    () -> advisor.adviseCall(a, fakeChain), executor);
            CompletableFuture<ChatClientResponse> fB =
                CompletableFuture.supplyAsync(
                    () -> advisor.adviseCall(b, fakeChain), executor);

            ChatClientResponse rA = fA.get(8, TimeUnit.SECONDS);
            ChatClientResponse rB = fB.get(8, TimeUnit.SECONDS);

            assertEquals("A", rA.context()
                .get(ScopedDurationAdvisor.TRACE_TAG));
            assertEquals("B", rB.context()
                .get(ScopedDurationAdvisor.TRACE_TAG));

            assertTrue(rA.context()
                .get(ScopedDurationAdvisor.ELAPSED_MS) instanceof Long);
            assertTrue(rB.context()
                .get(ScopedDurationAdvisor.ELAPSED_MS) instanceof Long);
        }
        finally {
            executor.shutdownNow();
        }
    }
}
```

Mục đích phép thử là xác nhận **dữ liệu không lẫn dù các lời gọi chồng lên nhau**, không phải benchmark throughput. Trong môi trường CI rất chậm, điều chỉnh timeout cho phù hợp. Với kiểm thử tích hợp, cần thêm Chat Model giả và kiểm tra prompt từng request, vì một unit test context không chứng minh toàn bộ Memory Advisor/Vector Store đã được phân quyền.

### 14.3. Streaming test nên kiểm tra từng subscription

Một kịch bản tương tự có thể dùng `StepVerifier` với hai subscriber độc lập. Tạo cùng một `Flux` do Advisor xử lý rồi subscribe hai lần:
- Mỗi subscription phải có start time/chunk count riêng.
- Cả hai phải có event kết thúc riêng, kể cả một luồng cancel.
- Không khẳng định hai subscription này là **cùng một model execution**; nếu publisher cold, có thể gọi model hai lần.
- Nếu có tool có side effect, không được dựa trên double-subscription để “test” với hệ thống thật.

## 15. Ma trận kiểm thử hồi quy

| Tình huống | Cách tạo | Điều cần xác nhận |
| --- | --- | --- |
| Hai `.call()` đồng thời | Overlap ở `nextCall` | Trace và elapsed gắn đúng lượt |
| `request.context()` bất biến | Thử `put` trực tiếp | Không dùng được để mutate; chuyển sang builder |
| Mutable value trong map | Đặt `ArrayList` rồi sửa sau | Bộc lộ nhu cầu defensive copy |
| Hai Advisor dùng cùng key | Cố ý trùng `"started"` | Key bị ghi đè; dùng namespace |
| Một request không có key | Không truyền `traceTag` | Advisor xử lý được metadata tùy chọn |
| Call downstream ném lỗi | Fake chain `throw` | Không nuốt exception, log an toàn |
| `.call().content()` | Đọc response dạng String | Không kỳ vọng trả advisor context |
| `.call().chatClientResponse()` | Trả record đầy đủ | Có metadata custom nếu chain giữ key |
| Hai subscription | Subscribe cùng cold Flux hai lần | State riêng từng subscription; nhận biết hai executions |
| Streaming `cancel` | `StepVerifier.thenCancel()` | Không đánh dấu completion bình thường |
| Streaming `onError` | Fake model phát lỗi | Có error signal riêng, cleanup trạng thái |
| Tool loop nhiều rounds | Advisor trước/sau loop | Số lần chạy theo `getOrder()` |
| Context round 1 | Thêm key sau một recursive Advisor | Không giả định tự có ở round 2 |
| HTTP retry | Gọi lại cùng request ID | Side effect không lặp nhờ durable idempotency |
| Lượt mới cùng conversation ID | ChatMemory/Session thực | History vẫn đúng, context tạm không được tái sử dụng |
| Nhiều tenant | B cố dùng ID A | Backend chặn trước retrieval/memory |
| Xóa khi model còn chạy | Mark conversation DELETING | Không cho ghi lại dữ liệu đã xóa |
| Request quá dài / RAG quá rộng | Nhiều document | Context không chứa dữ liệu vượt quyền và token budget |
| Metrics cardinality | Nhiều trace ID | Không đưa ID tùy ý vào tên span/Advisor |

## 16. Các lỗi điển hình khi tùy biến Advisor

### Lỗi 1 — Giữ `currentConversationId` trong field

**Hậu quả:** hội thoại A/B có thể bị trộn khi gọi đồng thời. **Sửa:** đọc ID từ context đã được backend kiểm tra trong từng invocation; conversation history ở kho có quyền.

### Lỗi 2 — Tưởng `AtomicReference` biến state thành riêng cho từng request

**Hậu quả:** mỗi thao tác ghi an toàn ở mức primitive nhưng vẫn chia sẻ một giá trị. **Sửa:** dùng biến cục bộ hoặc context.

### Lỗi 3 — Dùng `synchronized` để giữ lock khi LLM gọi mạng

**Hậu quả:** mọi user bị xếp hàng sau một request chậm. **Sửa:** thiết kế stateless; nếu cần tuần tự hóa **một conversation**, dùng queue/lease theo conversation thay vì lock toàn Advisor.

### Lỗi 4 — Viết `request.context().put(...)`

**Hậu quả:** map không cho sửa trực tiếp hoặc làm sai hợp đồng biến đổi. **Sửa:** `request.mutate().context(key,value).build()`.

### Lỗi 5 — Đặt `ArrayList` mutable trong context

**Hậu quả:** code khác thay đổi dữ liệu khi request đang chạy. **Sửa:** defensive copy/snapshot, immutable record.

### Lỗi 6 — Dùng `ThreadLocal` để truyền ID qua streaming

**Hậu quả:** mất context khi đổi thread hoặc rò rỉ qua pool nếu quên cleanup. **Sửa:** Spring AI advisor context/Reactor Context theo đúng scope.

### Lỗi 7 — Lưu state per-request ở field của một `@Component` singleton

**Hậu quả:** test độc lập pass, production trộn dữ liệu. **Sửa:** final config + context, test overlap.

### Lỗi 8 — Hiểu context của round trước sẽ có ở mọi tool round

**Hậu quả:** thiếu state hoặc xử lý lặp giữa rounds. **Sửa:** xác định order, dùng state do orchestrator/Session nắm giữ theo hợp đồng.

### Lỗi 9 — Dùng context để ngăn tool chạy hai lần sau retry

**Hậu quả:** process restart hoặc retry mới mất flag, tool thực thi trùng. **Sửa:** idempotency bền vững và đối soát hệ thống đích.

### Lỗi 10 — Trả nguyên `ChatClientResponse.context()` cho client

**Hậu quả:** lộ metadata, document, conversation ID hoặc dữ liệu nội bộ. **Sửa:** ánh xạ thành DTO nhỏ, kiểm tra quyền nguồn.

### Lỗi 11 — Coi `BaseAdvisor.after(...)` luôn là callback một lần cuối stream

**Hậu quả:** đo duration/ghi event nhiều lần trên streamed chunks. **Sửa:** StreamAdvisor có `Flux.defer`/`doFinally` hoặc cơ chế aggregation đúng mục đích.

### Lỗi 12 — Tin rằng trace ID khó đoán đồng nghĩa quyền truy cập

**Hậu quả:** truy xuất sai tenant nếu backend không xác minh. **Sửa:** kiểm tra principal/tenant/owner trước khi vào Advisor, lọc Vector Store và kiểm soát tool.

## 17. Bài thực hành có đáp án kiểm chứng

### Bài tập A — Chuyển Advisor nguy hiểm sang stateless

Lấy `UnsafeAuditAdvisor` ở phần 3. Loại bỏ tất cả field có thể thay đổi. Dùng `System.nanoTime()` local và `request.mutate().context(...)` để ghi thời gian bắt đầu. Chạy hai thread cùng lúc, mô phỏng model A trả về chậm hơn B. Kiểm tra log và context của A/B không bị lẫn.

**Tiêu chí đạt:** cùng một instance Advisor chịu được gọi đồng thời; không phải `synchronized` toàn phương thức.

### Bài tập B — Chuyển metadata giữa hai Advisor

Tạo `RetrievalMetadataAdvisor` đưa một `List.copyOf(sourceIds)` vào context. Tạo `DisplaySourceAdvisor` đọc key đó để ghi số lượng nguồn được phép hiển thị. Thử đảo `getOrder()` và giải thích tại sao nếu Advisor đọc trước khi key được thêm thì không có dữ liệu.

**Tiêu chí đạt:** dùng key namespace, không lưu documents trong field, không làm lộ nội dung nguồn.

### Bài tập C — Subscription-local streaming

Dùng một `Flux` phát ba `ChatClientResponse` giả và một `ScopedStreamStatsAdvisor`. Subscribe hai lần; một lần hoàn tất, một lần cancel sau hai chunk. Ghi `chunkCount` và `SignalType` của mỗi subscription.

**Tiêu chí đạt:** hai bộ đếm độc lập, không coi cancel là complete, không cần `ThreadLocal`.

### Bài tập D — RAG và quyền nhiều tenant

Tạo hai nhóm document giả thuộc tenant A/B, viết Advisor truy vấn Vector Store bằng tenant ID do backend xác minh. Chạy hai yêu cầu cùng lúc với câu hỏi tương tự, capture prompt.

**Tiêu chí đạt:** không có document B trong request A và ngược lại; không dùng `lastDocuments` trên singleton Advisor.

### Bài tập E — Nhiều vòng tool và state bền vững

Đăng ký `ToolCallingAdvisor` với một tool chỉ đọc, đặt một custom Advisor ở trước và một ở sau vòng tool. Cho model sinh hai tool rounds, đếm số lần mỗi Advisor chạy. Sau đó mô phỏng một yêu cầu lặp sau timeout và thiết kế `requestId` bền vững để ngăn side effect trùng nếu đổi sang tool có tác động.

**Tiêu chí đạt:** phân biệt một `ChatClient.call()` với nhiều model calls; không dựa vào context một round để quyết định một thao tác đã chạy trên toàn hệ thống.

### Tự đánh giá

**1. Vì sao một singleton Advisor có field `currentUserId` là nguy hiểm?** Vì nhiều request dùng cùng instance và có thể ghi đè giá trị của nhau.

**2. `volatile` hoặc `AtomicReference` có giúp field trở thành state per-request không?** Không. Chúng không tạo bản state riêng cho từng invocation.

**3. Nên ghi dữ liệu một lượt qua API nào?** `ChatClientRequest.mutate().context(key,value).build()`, với giá trị có vòng đời phù hợp.

**4. `ChatClientResponse` cung cấp gì mà `content()` không có?** `ChatResponse` cùng advisor context của lượt thực thi, để đọc metadata do Advisor thêm.

**5. Vì sao `Flux.defer(...)` hữu ích với streaming?** Nó tạo state mới cho mỗi subscription, tránh dùng chung bộ đếm và thời điểm bắt đầu.

**6. `SignalType.CANCEL` có nghĩa assistant đã hoàn tất và lưu memory không?** Không. Hủy không phải kết thúc bình thường của upstream.

**7. Context ở model round thứ nhất có tự tồn tại ở round tiếp theo không?** Không được giả định; recursive Advisor có thể dựng request mới từng round.

**8. Nên giữ sở thích người dùng qua nhiều hội thoại ở context không?** Không. Dùng profile/kho nghiệp vụ có quyền và retention.

**9. Metadata tenant ID lấy từ câu trả lời của model có đáng tin không?** Không. Phải lấy từ danh tính và backend có thẩm quyền.

**10. Khi nào `ConcurrentHashMap` là lựa chọn có thể chấp nhận?** Khi cần registry được thiết kế với ID/cleanup/TTL và phạm vi một instance rõ ràng; không phải mặc định cho state mỗi request.

## 18. Tài liệu tham khảo

- [Spring AI 2.1 — Advisors API: `CallAdvisor`, `StreamAdvisor`, context và thứ tự](https://docs.spring.io/spring-ai/reference/api/advisors.html)
- [Spring AI 2.1 — `ChatClientRequest` Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/ChatClientRequest.html)
- [Spring AI 2.1 — `ChatClientRequest.Builder`: `context(...)`](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/ChatClientRequest.Builder.html)
- [Spring AI 2.1 — `ChatClientResponse` Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/ChatClientResponse.html)
- [Spring AI 2.1 — `BaseAdvisor` Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/api/BaseAdvisor.html)
- [Spring AI 2.1 — `ChatClient.AdvisorSpec` Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/ChatClient.AdvisorSpec.html)
- [Spring AI 2.1 — Recursive Advisors và `CallAdvisorChain.copy(this)`](https://docs.spring.io/spring-ai/reference/api/advisors-recursive.html)
- [Spring AI 2.1 — ToolCallingAdvisor, tool-loop ordering và state](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1 — Session Memory và Session Advisors](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Project Reactor — `Flux.defer`](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html#defer-java.util.function.Supplier-)
- [Project Reactor — `doFinally` và terminal signal](https://projectreactor.io/docs/core/release/reference/coreFeatures/side-effect.html)
- [Spring Framework — `Ordered` Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/Ordered.html)

> **Ghi nhớ:** **Một instance Advisor có thể phục vụ nhiều lượt gọi cùng lúc**, nên field mutable không phải nơi đặt `conversationId`, mốc thời gian, danh sách tài liệu hay trạng thái người dùng. Với `.call()`, sử dụng **biến cục bộ và context của request/response**. Với `.stream()`, khởi tạo state **bên trong mỗi subscription**. Với state phải sống qua nhiều lượt, tool rounds, retry hoặc restart, dùng **Session/ChatMemory, repository hoặc kho nghiệp vụ có phân quyền và idempotency**, không dùng một biến chung trong Advisor.
