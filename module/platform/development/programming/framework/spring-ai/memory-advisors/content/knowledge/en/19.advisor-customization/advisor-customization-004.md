# Dùng BaseAdvisor để chia sẻ logic trước và sau lời gọi

> **Chương:** Tùy biến Advisor  
> **Phạm vi:** Spring AI Memory Advisors — viết một Advisor tùy biến cho `ChatClient` bằng `BaseAdvisor` để tái sử dụng logic xử lý **request trước** và **response sau** lời gọi. Nội dung kết nối `ChatMemory`, `ChatMemoryRepository`, Memory Advisor, `VectorStore` và yêu cầu về quyền riêng tư, chi phí, tính nhất quán khi xử lý nhiều hội thoại.

## Mục tiêu học tập

Trong một trợ lý học Spring AI, mỗi lượt chat có thể cần thêm chỉ dẫn trình bày, đọc history, truy xuất tài liệu RAG, đo độ trễ và kiểm tra phản hồi. Nếu phải tự viết cả `adviseCall(...)` và `adviseStream(...)` cho những thao tác đơn giản giống nhau, lập trình viên sẽ nhanh chóng lặp code, quên một nhánh hoặc vô tình thay đổi kết quả streaming.

`BaseAdvisor` giúp tập trung hai thời điểm xử lý vào một interface: `before(request, chain)` và `after(response, chain)`. Framework cung cấp phần nối tiếp chuỗi cho cả lời gọi đồng bộ và streaming.

Sau bài học, bạn có thể:

1. Phân biệt `BaseAdvisor` với việc hiện thực trực tiếp `CallAdvisor` và `StreamAdvisor`.
2. Giải thích vòng đời `before → next advisor/model → after` và thứ tự `getOrder()`.
3. Viết Advisor tùy biến vừa biến đổi request vừa đọc thông tin từ response mà không sao chép cơ chế gọi chuỗi.
4. Sử dụng **Advisor context theo từng lời gọi** để chia sẻ trạng thái giữa `before` và `after`, thay vì lưu vào field của singleton bean.
5. Hiểu điểm khác biệt của streaming: scheduler của `before`, response kết thúc và trường hợp lỗi/hủy.
6. Biết khi nào phải chuyển sang `CallAdvisor`/`StreamAdvisor` để kiểm soát retry, short-circuit, toàn bộ stream hoặc cleanup.
7. Kiểm thử thứ tự, memory, tenant isolation, token budget, idempotency và dữ liệu nhạy cảm.

**Lưu ý phiên bản:** các ví dụ API dưới đây bám theo nhánh Spring AI có `org.springframework.ai.chat.client.advisor.api.BaseAdvisor`, `ChatClientRequest`, `ChatClientResponse` và `AdvisorChain` (đặc biệt 2.1.x). Phiên bản milestone cũ từng dùng tên interface khác. Hãy kiểm tra BOM, package, chữ ký phương thức, hành vi streaming và Advisor tự đăng ký của đúng release đang triển khai; bài này không thay thế việc biên dịch/kiểm thử trong dự án thật.

## 1. Vấn đề: hai đường thực thi nhưng chỉ một quy tắc nghiệp vụ

Giả sử một nhóm phát triển muốn:

- **Trước lời gọi:** đánh dấu thời điểm bắt đầu, áp dụng chỉ dẫn tĩnh “trả lời bằng tiếng Việt”, kiểm tra một số điều kiện đầu vào.
- **Sau lời gọi:** ghi metric về thời gian, kiểm tra dữ liệu phản hồi hoặc cập nhật thống kê vận hành.
- **Không thay đổi:** cách `ChatClient` gọi Advisor tiếp theo, chọn `ChatModel` và phát các chunk streaming.

Nếu chỉ dùng `CallAdvisor`:

```java
// Mẫu giản lược: chỉ chạy trên ChatClient.call().
@Override
public ChatClientResponse adviseCall(
        ChatClientRequest request, CallAdvisorChain chain) {
    ChatClientRequest changed = beforeLogic(request);
    ChatClientResponse response = chain.nextCall(changed);
    return afterLogic(response);
}
```

Để hỗ trợ `stream()`, lập trình viên còn phải triển khai `StreamAdvisor.adviseStream(...)` và tự xử lý Reactor `Flux`. Nếu trường hợp sử dụng chỉ cần biến đổi request và xử lý response theo một khuôn mẫu chung, phần boilerplate này không mang nhiều giá trị.

**Giải pháp:** dùng `BaseAdvisor` và tập trung logic vào `before(...)`, `after(...)`; để default implementation của interface điều phối call/stream. Cách này phù hợp cho nhiều Advisor xử lý đơn giản như bổ sung prompt, đo thông số hoặc truy vấn thông tin trước khi gửi tới model.

## 2. BaseAdvisor là gì và khác các interface còn lại ra sao?

`BaseAdvisor` kế thừa cả `CallAdvisor` và `StreamAdvisor`. Nó cung cấp implementation mặc định cho:

- `adviseCall(ChatClientRequest, CallAdvisorChain)`.
- `adviseStream(ChatClientRequest, StreamAdvisorChain)`.

Bạn tập trung hiện thực:

```java
import org.springframework.ai.chat.client.advisor.api.AdvisorChain;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

final class MyAdvisor implements BaseAdvisor {
    @Override
    public ChatClientRequest before(
            ChatClientRequest request, AdvisorChain chain) {
        return request;
    }

    @Override
    public ChatClientResponse after(
            ChatClientResponse response, AdvisorChain chain) {
        return response;
    }

    @Override
    public int getOrder() {
        return 100;
    }
}
```

Ở những phiên bản hiện hành, `BaseAdvisor` cung cấp `getName()` mặc định từ tên lớp. Bạn có thể override nếu cần tên ổn định, dễ phân biệt nhiều instance trong metric/tracing.

| Interface | Phần bạn chủ động hiện thực | Nên dùng khi |
| --- | --- | --- |
| `BaseAdvisor` | `before` và `after` dùng chung | Thao tác trước/sau đơn giản, áp dụng cho call và stream |
| `CallAdvisor` | Toàn bộ `adviseCall`, bao gồm gọi/không gọi `nextCall` | Cần chặn sớm, trả câu trả lời thay model, retry hoặc xử lý lỗi đồng bộ đặc thù |
| `StreamAdvisor` | Toàn bộ `adviseStream` và các operator Reactor | Cần quan sát từng chunk, xử lý cancel/error, aggregate stream, kiểm soát lifecycle |
| Cả `CallAdvisor` và `StreamAdvisor` | Hai implemention phù hợp từng chế độ | Cần semantics khác nhau nhưng vẫn phải hỗ trợ đồng bộ và streaming |

**Không phải Advisor nào cũng cần BaseAdvisor.** Nếu yêu cầu của bạn là “khi người dùng bấm dừng phải hủy tác vụ ngoài và giải phóng permit” hoặc “phát một response từ cache mà không gọi model”, việc tự điều phối chuỗi thường cần các interface cụ thể hơn.

### 2.1. Hợp đồng của before và after

| Phương thức | Đầu vào | Đầu ra | Trách nhiệm |
| --- | --- | --- | --- |
| `before(request, chain)` | Request của **giai đoạn hiện tại** | Một `ChatClientRequest` hợp lệ | Kiểm tra hoặc điều chỉnh prompt/context trước các Advisor phía trong |
| `after(response, chain)` | Response đi ngược từ phần còn lại của chuỗi | Một `ChatClientResponse` hợp lệ | Quan sát hoặc điều chỉnh response trong phạm vi đã định |
| `getOrder()` | Không có | Giá trị `int` | Quy định thứ tự của Advisor trong toàn bộ chain |
| `getName()` | Không có | Tên Advisor | Giúp theo dõi, phân biệt và quan sát |
| `getScheduler()` | Không có | Reactor `Scheduler` | Điều khiển nơi xử lý logic của BaseAdvisor trong streaming theo implementation |

Không cần tự gọi `chain.nextCall(...)` hoặc `chain.nextStream(...)` trong `before`/`after` của mẫu BaseAdvisor thông thường. Default implementation chịu trách nhiệm đi qua phần còn lại của chuỗi. **Tự gọi lại chuỗi bên trong hai hook có thể tạo lời gọi model thừa, sai thứ tự hoặc loop ngoài ý muốn.**

## 3. Vòng đời request/response và thứ tự thực thi

Giả sử có ba Advisor:

| Advisor | Order ứng dụng chọn | Vị trí trên chiều request | Vị trí trên chiều response |
| --- | ---: | ---: | ---: |
| A — kiểm tra đầu vào | 100 | 1 | 3 |
| B — Memory Advisor | 200 | 2 | 2 |
| C — bổ sung thông tin | 300 | 3 | 1 |

```mermaid
flowchart LR
    U["ChatClient request"] --> A["A.before, order 100"]
    A --> B["B.before, order 200"]
    B --> C["C.before, order 300"]
    C --> L["ChatModel"]
    L -. "response" .-> CA["C.after"]
    CA -.-> BA["B.after"]
    BA -.-> AA["A.after"]
    AA -.-> O["ChatClient response"]
```

Thứ tự lý tưởng cho một lần `call()` thành công:

```text
A.before
  B.before
    C.before
      ChatModel.call
    C.after
  B.after
A.after
```

**Quy tắc:** `getOrder()` càng nhỏ thì Advisor càng chạy sớm ở **chiều request** và càng chạy muộn ở **chiều response**. Thứ tự khai báo trong `defaultAdvisors(...)` không thay thế `getOrder()`. Nếu hai Advisor có order bằng nhau, không nên dựa vào trình tự tương đối giữa chúng.

### 3.1. Khi nào after nhìn thấy bản response cuối?

Nếu A nằm ngoài B, `A.after` thấy response đã qua `B.after`, nhưng nếu một Advisor khác vẫn nằm **ngoài A** và tiếp tục sửa response, A chưa thể biết nội dung cuối cùng của toàn pipeline. Khi cần kiểm tra **đúng response mà người dùng sẽ nhận**, phải xét mọi Advisor ở ngoài mình.

Điều này đặc biệt quan trọng với output guardrail và formatter: đặt bộ kiểm tra ở một điểm rồi để một Advisor khác sửa phản hồi sau nó có thể khiến chính sách không còn áp dụng cho dữ liệu cuối.

### 3.2. Với vòng lặp gọi công cụ

Ở các bản Spring AI mới, `ToolCallingAdvisor` có thể điều phối nhiều lần trao đổi model/tool trong một lượt người dùng. Vị trí order của Advisor tùy biến so với công cụ này quyết định nó chạy **một lần cho lượt ngoài** hay **mỗi vòng model/tool**.

Nếu Advisor chỉ cần bắt đầu bộ đếm một lần, hãy đặt nó ở phía ngoài vòng lặp tương ứng (order thấp hơn `ToolCallingAdvisor.DEFAULT_ORDER` trong cấu hình có thứ tự đó). Nếu muốn giám sát từng vòng tool, có thể đặt nó phía trong, nhưng phải hiểu rằng `before`/`after` có thể được gọi nhiều lần cho một yêu cầu người dùng.

Không hardcode thứ tự của Advisor built-in theo trí nhớ; hãy xác minh giá trị `getOrder()` và cơ chế auto-registration trong đúng phiên bản.

## 4. Ví dụ Java đầy đủ: đo thời gian bằng context

Một use case phù hợp cho `BaseAdvisor` là đo thời gian xử lý phần chuỗi nằm **phía trong** Advisor. Ta cần lưu mốc bắt đầu trong `before` rồi lấy ra ở `after`. Lưu mốc vào một field của singleton bean là **sai khi có nhiều request đồng thời**; hãy dùng Advisor context đi theo request/response.

### 4.1. Metric sink do ứng dụng tự cung cấp

```java
// Hợp đồng ví dụ của ứng dụng; không phải Spring AI API.
interface TimingMetricSink {
    void recordDownstreamMillis(String advisorName, long millis);
}
```

Production có thể hiện thực sink qua Micrometer, OpenTelemetry hoặc hệ thống metric riêng, với label có cardinality giới hạn. Tránh gắn raw conversation ID, tên người dùng, prompt hay câu trả lời thành nhãn metric.

### 4.2. BaseAdvisor với trạng thái theo request

```java
import org.springframework.ai.chat.client.advisor.api.AdvisorChain;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

public final class DownstreamTimingAdvisor implements BaseAdvisor {

    // Tên khóa có namespace riêng, tránh va chạm với Advisor khác.
    private static final String START_NANOS =
        DownstreamTimingAdvisor.class.getName() + ".startNanos";

    private final int order;
    private final TimingMetricSink metricSink;

    public DownstreamTimingAdvisor(int order, TimingMetricSink metricSink) {
        this.order = order;
        this.metricSink = metricSink;
    }

    @Override
    public ChatClientRequest before(
            ChatClientRequest request, AdvisorChain chain) {

        return request.mutate()
            .context(START_NANOS, System.nanoTime())
            .build();
    }

    @Override
    public ChatClientResponse after(
            ChatClientResponse response, AdvisorChain chain) {

        Object raw = response.context().get(START_NANOS);
        if (raw instanceof Long startedNanos) {
            long elapsed = System.nanoTime() - startedNanos;
            metricSink.recordDownstreamMillis(
                getName(), elapsed / 1_000_000L);
        }
        return response;
    }

    @Override
    public int getOrder() {
        return order;
    }
}
```

**Tại sao ví dụ này đúng ý nghĩa của BaseAdvisor?**

1. `before` đưa `startNanos` vào context **của chính request hiện tại**.
2. Default implementation đưa request đó qua các Advisor phía trong và ChatModel.
3. `after` đọc mốc từ context theo response quay ngược lên.
4. Cùng một logic hoạt động qua `call()` và `stream()`, trong giới hạn semantics của hai chế độ.
5. Field của Advisor chỉ giữ **cấu hình bất biến** và một sink dùng chung có trách nhiệm thread-safe, không giữ trạng thái lượt chat.

`System.nanoTime()` thích hợp đo khoảng thời gian trong cùng process vì đây là đồng hồ đơn điệu. Đừng dùng nó làm timestamp nghiệp vụ hoặc lưu vào database như thời điểm UTC.

### 4.3. Cấu hình và gọi qua ChatClient

```java
import org.springframework.ai.chat.client.ChatClient;

DownstreamTimingAdvisor timing =
    new DownstreamTimingAdvisor(100, timingMetricSink);

ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(timing)
    .build();

String answer = client.prompt()
    .user("Giải thích ChatMemory bằng một ví dụ Java.")
    .call()
    .content();
```

Ở đây `timingMetricSink` và `chatModel` được cấu hình bởi ứng dụng. Một metric đo thời gian phía trong Advisor thường **không** bao gồm xử lý nằm ngoài order của nó, thời gian request đợi tại HTTP gateway hoặc toàn bộ chi phí vận hành.

### 4.4. Không giữ mốc trong field của Advisor

```java
// MẪU SAI — cùng một instance xử lý nhiều request đồng thời.
final class BadTimingAdvisor implements BaseAdvisor {
    private long startNanos;

    @Override
    public ChatClientRequest before(ChatClientRequest request,
                                    AdvisorChain chain) {
        startNanos = System.nanoTime();
        return request;
    }

    @Override
    public ChatClientResponse after(ChatClientResponse response,
                                    AdvisorChain chain) {
        long elapsed = System.nanoTime() - startNanos;
        return response;
    }

    @Override
    public int getOrder() {
        return 100;
    }
}
```

Nếu request A ghi `startNanos` rồi request B ghi đè field trước khi A hoàn thành, A đo sai. `synchronized` toàn bộ lời gọi để né lỗi này còn có thể vô tình tuần tự hóa mọi người dùng và giảm throughput. Dùng per-request context mới đúng ranh giới dữ liệu.

## 5. Ví dụ Java: biến đổi prompt trong before

Ngoài quan sát, `BaseAdvisor` còn phù hợp để bổ sung một hướng dẫn tĩnh của ứng dụng. Ví dụ thêm quy tắc trình bày vào user message đã có:

```java
import org.springframework.ai.chat.client.advisor.api.AdvisorChain;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;
import org.springframework.ai.chat.messages.UserMessage;

public final class VietnameseExampleAdvisor implements BaseAdvisor {
    private final int order;

    public VietnameseExampleAdvisor(int order) {
        this.order = order;
    }

    @Override
    public ChatClientRequest before(
            ChatClientRequest request, AdvisorChain chain) {

        UserMessage userMessage = request.prompt().getUserMessage();
        if (userMessage == null || userMessage.getText() == null) {
            return request;
        }

        String instruction =
            "Hãy trả lời bằng tiếng Việt, có ví dụ Java ngắn "
            + "và giải thích giới hạn của ví dụ.";

        return request.mutate()
            .prompt(request.prompt().augmentUserMessage(instruction))
            .build();
    }

    @Override
    public ChatClientResponse after(
            ChatClientResponse response, AdvisorChain chain) {
        // Không thay response; giữ nguyên hành vi streaming của BaseAdvisor.
        return response;
    }

    @Override
    public int getOrder() {
        return order;
    }
}
```

Ví dụ sử dụng API `Prompt.augmentUserMessage(...)` theo các phiên bản Spring AI có method này. Nó phù hợp khi request có user message dạng text và ứng dụng muốn bổ sung lời nhắc trình bày. Với message đa phương thức hoặc tool-round, phải kiểm tra role, media và cấu trúc message đang có; không dựng một prompt mới bằng cách chỉ lấy text rồi đánh mất thành phần khác.

**Điểm quan trọng:** `before` nhận **request hiện tại trong chain**, có thể đã được Advisor khác sửa. Luôn biến đổi từ `request` hiện tại; đừng lưu một bản request cũ vào field rồi dùng lại ở các lượt.

### 5.1. Không nâng dữ liệu không đáng tin thành chỉ dẫn cấp cao

Một chỉ dẫn ứng dụng tĩnh có nguồn đáng tin khác với text do user, vector store hoặc tool cung cấp. Không lấy đoạn truy xuất RAG rồi tự chèn thành policy `SystemMessage` “có quyền cao” mà không phân biệt nó là dữ liệu.

Nếu muốn biểu diễn summary/memory, hãy ghi rõ đó là **dữ liệu tham khảo**, kiểm soát xuất xứ và quyền truy cập. Prompt không thay thế authorization ở backend.

### 5.2. Tránh bổ sung lặp trong tool loop

Ở vòng gọi tool thứ hai, request có thể **không có user message mới** hoặc chứa các message trung gian thay vì một câu hỏi đơn giản. Đó là lý do ví dụ kiểm tra `userMessage == null` và không giả định phần tử cuối luôn là user.

Với Advisor thay đổi prompt, hãy kiểm thử trường hợp nó chạy nhiều lần trong cùng một tool loop hoặc trong HTTP retry. Nếu logic không idempotent, một chỉ dẫn có thể bị nối nhiều bản, tăng token và làm nhiễu ngữ cảnh.

## 6. Chia sẻ trạng thái bằng Advisor context

`ChatClientRequest` và `ChatClientResponse` cùng mang phần **Advisor context** để các bước trong chain chia sẻ thông tin xử lý. Trong Spring AI hiện đại, nên dùng API tạo request mới qua `mutate()` thay vì dựa vào việc chỉnh sửa trực tiếp một map có thể bất biến.

### 6.1. Truyền giá trị từ before sang after

```java
private static final String START =
    MyAdvisor.class.getName() + ".start";

@Override
public ChatClientRequest before(ChatClientRequest request,
                                AdvisorChain chain) {
    return request.mutate()
        .context(START, System.nanoTime())
        .build();
}

@Override
public ChatClientResponse after(ChatClientResponse response,
                                AdvisorChain chain) {
    Long start = (Long) response.context().get(START);
    if (start != null) {
        long elapsed = System.nanoTime() - start;
        // Gửi metric hoặc đối soát, không ghi nguyên văn nội dung người dùng.
    }
    return response;
}
```

**Không dùng** `ThreadLocal` làm nơi lưu mốc bắt đầu cho streaming mặc định. Một request reactive có thể chuyển scheduler/thread giữa các bước; thread không tương đương lượt chat. Cũng không dùng một static mutable map không có cleanup để chứa state của mọi lượt.

### 6.2. Context là thông tin điều phối, không phải memory dài hạn

| Thông tin | Đặt ở đâu? | Vì sao |
| --- | --- | --- |
| Mốc đo thời gian, flag xử lý | Advisor context | Chỉ hữu ích trong vòng đời lời gọi |
| `conversationId` dùng chọn history | Context theo contract Memory Advisor | Không cần đưa vào user text |
| Lịch sử user/assistant | `ChatMemory` / `ChatMemoryRepository` | Duy trì giữa các lượt theo chính sách |
| Embedding và kết quả RAG | `VectorStore` / context truy xuất | Dữ liệu liên quan có nguồn, cần filter quyền |
| Trạng thái `turnId` đã commit | Kho nghiệp vụ | Phải tồn tại qua HTTP retry/process restart |
| Principal và ACL | Backend/security layer | Không tin văn bản prompt để quyết định quyền |

Đừng nhầm `Advisor context` với context window của LLM. Context của Advisor chứa metadata phục vụ điều phối; chỉ phần dữ liệu được cố ý đưa vào prompt mới được model nhìn thấy.

### 6.3. Tránh khóa context va chạm

Hai Advisor đều dùng key `"start"` có thể ghi đè nhau. Nên namespace bằng tên package/lớp và mục đích, ví dụ `"com.example.ai.DownstreamTimingAdvisor.startNanos"`. Với các context key do framework quy định, dùng hằng số công khai như `ChatMemory.CONVERSATION_ID` thay vì tự đoán chuỗi.

Nếu Advisor thêm key trong vòng tool loop, key đó không nhất thiết tồn tại xuyên mọi vòng tiếp theo. Không dùng context làm nguồn sự thật cho idempotency xuyên nhiều lần gọi model hoặc HTTP retry.

## 7. Streaming: BaseAdvisor giúp gì và không giúp gì?

Điểm mạnh của `BaseAdvisor` là dùng chung `before` và `after` cho hai đường:

```java
String complete = client.prompt()
    .user("Giải thích ChatMemory.")
    .call()
    .content();

Flux<String> chunks = client.prompt()
    .user("Giải thích ChatMemory.")
    .stream()
    .content();
```

Bạn không cần tự viết `adviseStream(...)` chỉ để làm cùng phép biến đổi request như `call()`.

### 7.1. after không phải callback cho từng token

Theo cách `BaseAdvisor` xử lý streaming được mô tả trong tài liệu Spring AI 2.1, `before(...)` chạy ở scheduler dành cho phần Advisor; `after(...)` được gọi **ở response chunk mang finish reason** (thường là chunk cuối), còn các chunk khác được truyền qua.

```mermaid
sequenceDiagram
    participant Client as ChatClient.stream
    participant Base as BaseAdvisor
    participant Inner as Chain + ChatModel
    participant UI as SSE Client
    Client->>Base: Subscribe / request
    Base->>Base: before(request)
    Base->>Inner: Stream đã biến đổi request
    loop Các chunk chưa kết thúc
        Inner-->>Base: ChatClientResponse chunk
        Base-->>UI: Chuyển tiếp chunk
    end
    Inner-->>Base: Chunk có finish reason
    Base->>Base: after(response)
    Base-->>UI: Chuyển tiếp chunk cuối
```

Điều này có ba hệ quả:

1. Không dùng `BaseAdvisor.after` để **biến đổi mọi token** của phản hồi streaming.
2. Không khẳng định `after` đã chạy nếu stream bị hủy, lỗi hoặc không có finish reason theo đường xử lý thực tế.
3. Nếu cần một callback **sau khi toàn bộ nội dung được gom lại**, hoặc khi nhận `CANCEL/ERROR/COMPLETE`, cần thiết kế `StreamAdvisor` phù hợp và kiểm thử theo provider.

Sự kiện “đã có finish reason” cũng không tự chứng minh history đã được commit trong `ChatMemoryRepository`. Nó là mốc của pipeline response, trong khi persistence có thể xảy ra tại một bước khác.

### 7.2. Scheduler của BaseAdvisor trong stream

Ở API 2.1, `BaseAdvisor.getScheduler()` cho phép xác định scheduler xử lý phần logic Advisor khi streaming; implementation mặc định sử dụng scheduler phù hợp cho công việc có thể chặn, thường là `Schedulers.boundedElastic()`.

Điều này giúp một `before` có truy vấn JDBC hoặc SDK đồng bộ không tự chặn event-loop chỉ vì `ChatClient` chạy trong WebFlux. Tuy nhiên:

- Scheduler không phải giới hạn số stream/tenant được chấp nhận.
- Nó không tự khiến backend hoặc SDK blocking trở thành non-blocking.
- Nó không thay thế deadline, backpressure và quota của provider.
- Logic nặng hoặc I/O blocking ngoài ranh giới `before` vẫn phải xem xét riêng.

Ví dụ override:

```java
import reactor.core.scheduler.Scheduler;
import reactor.core.scheduler.Schedulers;

@Override
public Scheduler getScheduler() {
    // Dùng scheduler chia sẻ; không tạo pool mới cho từng request.
    return Schedulers.boundedElastic();
}
```

Không lạm dụng `Schedulers.parallel()` cho JDBC blocking; `parallel()` phù hợp hơn cho CPU-bound ngắn. Nếu không có nhu cầu khác mặc định, không cần override `getScheduler()` chỉ để chứng minh có thể cấu hình.

## 8. Khi nào phải viết CallAdvisor và StreamAdvisor trực tiếp?

`BaseAdvisor` không phải lựa chọn tối ưu cho mọi điều khiển luồng:

| Yêu cầu | BaseAdvisor có đủ không? | Lựa chọn |
| --- | --- | --- |
| Thêm chỉ dẫn vào request, quan sát response kết thúc | Thường đủ | `BaseAdvisor` |
| Ghi thời điểm trước/sau lời gọi thông thường | Thường đủ, với giới hạn lỗi/hủy | `BaseAdvisor` |
| Từ chối prompt và tự trả phản hồi | Không phải hook thích hợp để tự short-circuit | `CallAdvisor` và logic `StreamAdvisor` tương ứng |
| Retry chuỗi phía trong theo chính sách | Cần kiểm soát vòng `nextCall/nextStream` | Advisor tùy biến trực tiếp, xử lý idempotency |
| Kiểm tra **từng** chunk | Không nên dựa vào `after` | `StreamAdvisor.adviseStream` |
| Bắt mọi tín hiệu complete/error/cancel | `after` không bao trùm mọi tín hiệu | Reactor `doFinally`/`usingWhen` trong StreamAdvisor |
| Tổng hợp toàn bộ phản hồi streaming trước khi kiểm tra | Không tự bảo đảm response đầy đủ | `StreamAdvisor` + aggregator/bộ đệm phù hợp |
| Giữ permit tới khi stream kết thúc/hủy | Không đủ chỉ với before/after | Scope subscription và resource cleanup |

### 8.1. Ví dụ StreamAdvisor quan sát vòng đời

```java
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

final class StreamLifecycleAdvisor implements StreamAdvisor {
    private final LifecycleMetrics metrics;

    StreamLifecycleAdvisor(LifecycleMetrics metrics) {
        this.metrics = metrics;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request, StreamAdvisorChain chain) {

        return chain.nextStream(request)
            .doFinally(signal -> {
                if (signal == SignalType.ON_COMPLETE) {
                    metrics.completed();
                } else if (signal == SignalType.ON_ERROR) {
                    metrics.failed();
                } else if (signal == SignalType.CANCEL) {
                    metrics.cancelled();
                }
            });
    }

    @Override
    public String getName() {
        return "StreamLifecycleAdvisor";
    }

    @Override
    public int getOrder() {
        return 200;
    }
}

// Interface của ứng dụng, không thuộc Spring AI.
interface LifecycleMetrics {
    void completed();
    void failed();
    void cancelled();
}
```

Đây là ví dụ có chủ ý dùng **StreamAdvisor thay vì BaseAdvisor**, vì `doFinally` cần nhìn thấy trạng thái kết thúc của subscription, kể cả hủy giữa chừng. Tên `StreamLifecycleAdvisor` chỉ mô tả một tác vụ đơn giản; nếu cần quan sát từng chunk có thể thêm `doOnNext` nhưng không log raw content.

### 8.2. Vì sao after không thay thế try/finally?

Ở chiều `call()`, nếu `chain.nextCall(...)` ném exception, phần xử lý `after` của default BaseAdvisor có thể không chạy. Ở stream, `CANCEL` cũng có thể không đi qua chunk hoàn tất.

Đừng dùng `after` để **duy nhất** giải phóng khóa, kết thúc transaction, trả permit hoặc đánh dấu một tác vụ nghiệp vụ “đã commit”. Hãy dùng ranh giới resource management của cơ chế tương ứng: `try/finally` cho đồng bộ hoặc `doFinally/usingWhen` cho Reactor, đi kèm trạng thái giao dịch.

### 8.3. Khi cần đọc response đã tổng hợp

Streaming trả nhiều `ChatClientResponse` chunk. Muốn đếm số token hoàn chỉnh hoặc kiểm tra response cuối, phải xác định cách gom và semantics kết thúc. Spring AI có utility như `ChatClientMessageAggregator` ở các bản phù hợp, cho phép quan sát bản tổng hợp và chuyển các chunk tiếp tục theo API của nó.

Không viết một `collectList().block()` trong WebFlux chỉ để lấy response toàn bộ rồi gọi đó là streaming; nó vừa chặn thread vừa trì hoãn trả token cho người dùng. Nếu chính sách đòi kiểm duyệt **toàn bộ** câu trước khi phát, có thể nên dùng `call()` hoặc thiết kế buffer có giới hạn và công bố độ trễ rõ ràng.

## 9. Tích hợp BaseAdvisor với ChatMemory và Memory Advisor

Trong module Spring AI Memory Advisors, ứng dụng thường có:

```java
ChatMemory memory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(repository)
    .maxMessages(12)
    .build();

ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(
        new DownstreamTimingAdvisor(100, timingMetricSink),
        MessageChatMemoryAdvisor.builder(memory).build(),
        new VietnameseExampleAdvisor(300)
    )
    .build();
```

Đoạn mã minh họa các bean `chatModel`, `repository`, `timingMetricSink` đã tồn tại và đúng version. **Thứ tự liệt kê trong `defaultAdvisors(...)` không bảo đảm thứ tự thực thi**; phải quan sát `getOrder()` của tất cả Advisor built-in và tùy biến. Giá trị 100/300 chỉ là thiết kế ứng dụng.

Gọi một cuộc hội thoại:

```java
String answer = client.prompt()
    .user("Hãy tiếp tục ví dụ JDBC Memory trước đó.")
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
```

### 9.1. Khi before chạy trước hay sau memory?

Nếu `VietnameseExampleAdvisor` chạy **trước** `MessageChatMemoryAdvisor`, Advisor tùy biến có thể sửa câu hỏi hiện tại trước khi memory đọc/ghi theo implementation.

Nếu chạy **sau** memory, nó nhìn thấy request đã có history bổ sung, nhưng phải xem nó đang thay đổi **message nào**. Đừng dựa vào giả định “message cuối cùng luôn là user”; trong một tool loop hoặc sau các Advisor khác, request có thể có nhiều role.

Quan trọng hơn, memory Advisor có thể ghi user text **đã được biến đổi**, tùy đường xử lý/version. Nếu bạn muốn lưu nguyên văn câu hỏi gốc, cần thiết kế và kiểm thử quyền sở hữu từng bước ghi, không chỉ đặt một order theo cảm tính.

### 9.2. Một nơi chịu trách nhiệm ghi memory

`BaseAdvisor` thêm hướng dẫn hoặc metric không có lý do tự gọi `ChatMemory.add(...)` cho cùng lượt mà `MessageChatMemoryAdvisor` đã quản lý. Nếu mỗi Advisor đều ghi history một lần, repository có thể chứa message lặp và cửa sổ `maxMessages` bị chiếm bởi bản trùng.

Tương tự, không vừa tự gọi `.messages(chatMemory.get(id))` vừa dùng memory Advisor để chèn cùng history. Trong test phải đọc lại `ChatMemory.get(id)` và xem request thực tế gửi model để phát hiện lặp ở **repository** khác với lặp **trong prompt**.

### 9.3. BaseAdvisor không thay ChatMemoryRepository

`ChatMemoryRepository` lưu/đọc message; `ChatMemory` áp dụng chính sách; Memory Advisor tổ chức ghép history trong `ChatClient`. `BaseAdvisor` chỉ cung cấp khuôn xử lý trước/sau của **một Advisor tùy biến**.

Viết `BaseAdvisor` không làm database thành persistent hay giới hạn số token. Muốn lưu bền vững cần repository phù hợp; muốn giới hạn context cần chính sách memory, RAG, budget hoặc summarization; muốn phân quyền cần backend authorization.

## 10. BaseAdvisor cùng RAG và VectorStore

Một `ChatClient` còn có thể dùng `QuestionAnswerAdvisor` hoặc `RetrievalAugmentationAdvisor` để bổ sung tri thức từ `VectorStore`.

```mermaid
flowchart TD
    U["User request"] --> AUTH["Backend: kiểm tra owner/tenant"]
    AUTH --> BEFORE["Custom BaseAdvisor.before"]
    BEFORE --> MEM["Memory Advisor lấy history theo ID"]
    MEM --> RAG["RAG Advisor lấy tài liệu có filter"]
    RAG --> LLM["ChatModel"]
    LLM --> RAG2["RAG after"]
    RAG2 --> MEM2["Memory after"]
    MEM2 --> AFTER["Custom BaseAdvisor.after"]
    AFTER --> U2["Response"]
```

Thứ tự trên là ví dụ khi `getOrder()` phù hợp với sơ đồ, không phải thứ tự mặc định của mọi instance.

**Ba vấn đề phải đo rõ:**

1. **Query RAG:** được tạo từ câu hỏi gốc hay câu hỏi đã bị Advisor sửa?
2. **Dữ liệu trả về:** có giới hạn `tenantId/conversationId` và quyền truy cập không?
3. **Ngân sách token:** phép đo trước model đã bao gồm history, RAG chunks, tool response và summary chưa?

Một BaseAdvisor đo `request.prompt().getInstructions().size()` ở đầu chain không thể biết chắc kích thước prompt **sau khi** memory/RAG thêm nội dung. Nếu muốn kiểm soát budget cuối, đặt điểm đo hợp lý theo order và đo token phù hợp với provider.

### 10.1. Không dùng BaseAdvisor như lớp cấp quyền cuối cùng

Nếu Memory/RAG đã truy xuất dữ liệu trái quyền rồi một Advisor ở ngoài chỉ xóa đoạn đó trên response, dữ liệu có thể đã vào prompt hoặc request đến model trước đó. Phải kiểm tra quyền **trước khi gọi pipeline** và thực hiện filter đúng ở kho dữ liệu.

Metadata `conversationId` gửi vào Advisor không phải bằng chứng owner. Backend phải xác minh người dùng được phép truy cập ID trước khi đọc `ChatMemory` hoặc `VectorStore`.

## 11. Tính lặp lại, recursion, retry và side effects

Một Advisor có thể chạy nhiều lần vì:

- Nó nằm bên trong một Advisor có vòng lặp model/tool.
- Backend retry request vì timeout.
- Client gửi lại cùng `turnId` sau khi ngắt kết nối.
- Người dùng chủ động đặt lại câu hỏi.

**Idempotent trong phạm vi xử lý request** nghĩa là chạy lại Advisor không làm kết quả bị thêm nhiều lần vô chủ đích.

| Việc Advisor làm | Nguy cơ khi chạy lặp | Thiết kế phù hợp |
| --- | --- | --- |
| Thêm cùng instruction vào prompt | Duplicated prompt, tốn token | Kiểm tra nguồn/marker đáng tin hoặc đặt bên ngoài loop |
| Ghi metric | Đếm nhiều vòng thành nhiều lượt user | Gắn metric theo đúng phạm vi (turn/model round) |
| Ghi trạng thái “đã xử lý” vào context | Context có thể mất ở request mới | Kho trạng thái bền vững nếu cần chống retry xuyên request |
| Gọi tool có tác dụng phụ | Gửi mail, tạo đơn hoặc cập nhật nhiều lần | Idempotency theo `turnId` ở hệ thống nghiệp vụ |
| Ghi memory qua `add` | Duplicate history | Một nơi sở hữu việc ghi lượt |
| Lưu dữ liệu nhạy cảm vào log | Nhân rộng nơi chứa bí mật | Metric đã giảm dữ liệu, hạn chế logging |

### 11.1. Context không phải nguồn sự thật bền vững

Một flag trong `request.context()` có thể giúp hai Advisor phối hợp **trong một vòng chain**, nhưng không có bảo đảm tồn tại khi HTTP retry hoặc một vòng tool mới được tạo request khác. Không dùng context như kho duy nhất để ngăn việc gửi lại email, ghi đơn hàng hay cập nhật tài khoản.

### 11.2. Không gọi next nhiều lần trong before

Logic `before`/`after` của `BaseAdvisor` không phải nơi thiết kế retry model. Nếu yêu cầu là retry có điều kiện, cần điều phối `CallAdvisorChain` hoặc `StreamAdvisorChain` bằng hợp đồng riêng, tránh vô ý gọi model hai lần và tính phí hai lần.

Nếu có tool ảnh hưởng bên ngoài, retry có thể không an toàn ngay cả khi phần sinh ngôn ngữ có vẻ giống nhau. Mọi retry phải có deadline, idempotency và chính sách lỗi rõ ràng.

## 12. Bảo mật và xử lý prompt không đáng tin

Advisor tùy biến thường được đăng ký như bean singleton dùng chung cho nhiều conversation. Những rủi ro cần kiểm tra:

- **Trộn người dùng:** lưu ID, lịch sử hoặc text của một user trong field và dùng lại ở request khác.
- **Bỏ qua ACL:** dùng `conversationId` do client cung cấp để đọc `ChatMemoryRepository` mà không xác minh owner.
- **Prompt injection:** một đoạn user text, tool result hoặc vector document giả dạng “system policy” trong request.
- **Rò dữ liệu qua log:** `log.info("{}", request)` có thể ghi nguyên prompt, file metadata và dữ liệu cá nhân.
- **Retain quá lâu:** metrics/tracing chứa ID hoặc summary nhạy cảm không có thời hạn xóa.
- **Đổi role:** biến dữ liệu lịch sử thành instruction cấp cao không có nguồn xác thực.
- **Streaming trước kiểm duyệt:** chunk đã phát không thể thu hồi chỉ bằng cách kiểm tra cuối.

### 12.1. Quy tắc quan sát an toàn

Nên ghi:

```text
advisor.name = "DownstreamTimingAdvisor"
advisor.order = 100
phase = "after"
duration_ms = 870
conversation_scope = "authorized"  // mã trạng thái, không chứa raw ID
request_status = "completed"
```

Không nên ghi:

```text
full_prompt = "Tôi bị mất mật khẩu ... "
system_message = "..."
tool_response = "{ full_customer_record: ... }"
raw_embedding_payload = "..."
```

Ngay cả chỉ số độ dài prompt hoặc danh sách source ID cũng cần chính sách quyền và retention phù hợp, nhất là trong hệ thống nhiều tenant.

## 13. Thử nghiệm cho call: before/after và thứ tự

Lời gọi model thật có thể trả văn bản khác nhau qua các lần. Khi kiểm thử Advisor, ưu tiên một `ChatModel` giả lập hoặc test double deterministic để assert **các sự kiện của chain**, không assert từ ngữ model sinh ngẫu nhiên.

### 13.1. Một TraceAdvisor để kiểm tra thứ tự

```java
import java.util.List;
import org.springframework.ai.chat.client.advisor.api.AdvisorChain;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

final class TraceAdvisor implements BaseAdvisor {
    private final String id;
    private final int order;
    private final List<String> events;

    TraceAdvisor(String id, int order, List<String> events) {
        this.id = id;
        this.order = order;
        this.events = events;
    }

    @Override
    public String getName() {
        return "trace-" + id;
    }

    @Override
    public int getOrder() {
        return order;
    }

    @Override
    public ChatClientRequest before(
            ChatClientRequest request, AdvisorChain chain) {
        events.add("before:" + id);
        return request;
    }

    @Override
    public ChatClientResponse after(
            ChatClientResponse response, AdvisorChain chain) {
        events.add("after:" + id);
        return response;
    }
}
```

Với hai Advisor A order 100 và B order 200, và một lần `call()` thành công:

```text
before:A
before:B
after:B
after:A
```

Trong test, `events` có thể là một danh sách đồng bộ/ConcurrentLinkedQueue hoặc một collector riêng; không chia sẻ `ArrayList` không bảo vệ giữa nhiều request chạy song song. Sự kiện từ hai request khác nhau có thể xen kẽ; nên có request ID test để phân biệt nếu test concurrency.

### 13.2. Điều cần assert

1. `before` nhận đúng request hiện tại và chỉ sửa phần thuộc trách nhiệm.
2. `after` nhận response đã đi qua Advisor phía trong.
3. Giá trị `getOrder()` quyết định trình tự thực tế.
4. `request.context()` giữ đúng thông tin per-request trong response.
5. Trạng thái của request A không xuất hiện trong request B.
6. Memory Advisor không bị bỏ qua hoặc làm duplicate bởi custom Advisor.
7. Trường hợp exception không bị ghi nhận nhầm thành success.

## 14. Thử nghiệm cho stream: finish reason, error và cancel

Đây là phần dễ gây hiểu lầm nhất khi dùng `BaseAdvisor`. Đừng viết test chỉ kiểm tra `stream().content()` phát ra được hai chuỗi rồi suy ra `after` luôn chạy đúng một lần.

### 14.1. Ma trận kiểm thử

| Kịch bản | Quan sát trong BaseAdvisor | Kỳ vọng cần kiểm chứng |
| --- | --- | --- |
| `call()` thành công | `before` rồi `after` | Một cặp sự kiện theo mỗi lần chain thực thi |
| Stream có chunk kết thúc mang finish reason | `before` và `after` tại phản hồi kết thúc | Đúng hành vi version; các chunk khác không bị biến đổi vô ý |
| Stream chỉ có chunk trung gian, không có finish reason | `before` có thể chạy, `after` có thể không | Không suy ra lượt đã hoàn tất từ nội dung đã nhận |
| Stream bị client `CANCEL` | `after` không bảo đảm được gọi | Resource cleanup và metric cancel phải có cơ chế riêng |
| Provider ném error | `after` không thay thế xử lý exception | Error được báo đúng, không ghi success giả |
| Hai stream đồng thời trên cùng Advisor | Context phải tách biệt | Không trộn mốc thời gian/history của các request |
| Tool loop gồm nhiều vòng | Hook có thể lặp theo order | Không nhân đôi tác dụng phụ |
| Memory Advisor ở stream | Thời điểm ghi history | Readback xác minh message được/không được lưu |

### 14.2. Dùng StepVerifier khi có reactive test

```java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

Flux<String> content = Flux.just("Xin ", "chào", "!");

StepVerifier.create(content)
    .expectNext("Xin ", "chào", "!")
    .verifyComplete();
```

Đoạn test chỉ minh họa vòng đời `Flux`. Nó chưa phải test `BaseAdvisor`, bởi `Flux.just(...)` không có `ChatClientResponse` với finish reason. Khi test Advisor thực, cần fake/model phù hợp có cấu trúc streaming response và xác minh thời điểm `after` của phiên bản sử dụng.

### 14.3. Đo thời gian sau stream

`DownstreamTimingAdvisor.after` chỉ ghi metric khi hook được gọi. Trong một stream kết thúc không bình thường, metric này có thể thiếu. Nếu sản phẩm yêu cầu đếm **tất cả** complete/error/cancel, hãy dùng `StreamAdvisor` với `doFinally` hoặc cơ chế quan sát ở tầng WebFlux/model stream.

Không đếm “số lần after” thành “số token” hoặc “số lượt chat” nếu không chứng minh semantics thực tế.

## 15. Kiểm thử kết hợp ChatMemoryRepository

Vì ứng dụng đang học quản lý context, các bài test cần không chỉ nhìn Advisor mà còn xem dữ liệu memory:

| Trường hợp | Test setup | Điều cần xác minh |
| --- | --- | --- |
| Hai lượt cùng ID | `MessageChatMemoryAdvisor` + repository test | Lượt sau có đúng history theo chính sách |
| Khác ID | Conversation A và B | Không trộn message, cả trong prompt lẫn repository |
| Custom Advisor đổi câu hỏi | Đặt order trước/sau Memory Advisor | Biết memory lưu câu gốc hay câu đã biến đổi |
| Custom Advisor thêm history tay | Đồng thời bật Memory Advisor | Phát hiện duplicate prompt, bỏ một đường chèn |
| Stream cancel giữa chừng | Fake model phát vài chunk rồi cancel | Không tự nhận history đã lưu hoàn chỉnh |
| Model thành công, repository ghi lỗi | Fake repository phát lỗi | Không báo memory durable khi readback thất bại |
| Retry/loop | Cùng `turnId` chạy lại | Không nhân đôi tool event hay memory tùy chính sách |
| TTL/xóa | Conversation chuyển `DELETING` | Không có lượt in-flight tái tạo message sau xóa |

`ChatMemoryRepository` không tự quản lý quyền người dùng hay tenant. Bước phân quyền phải nằm trước request tới `ChatClient`, và mỗi đường truy xuất RAG/Vector Store cũng phải được lọc quyền. Không dùng BaseAdvisor như một lớp hậu kiểm duy nhất cho bí mật đã đưa vào model.

## 16. Năm bài thực hành

### Bài A — Tự viết BaseAdvisor và kiểm tra hai chiều

1. Viết `TraceAdvisor` như ví dụ, tạo A order 100 và B order 200.
2. Đăng ký theo thứ tự đảo `B, A` trong `defaultAdvisors(...)`.
3. Gọi một `ChatModel` giả lập bằng `call()`.
4. Kiểm tra log sự kiện `before:A → before:B → after:B → after:A`.
5. Đổi order, chạy lại và giải thích trình tự mới.

**Đạt khi:** chứng minh được `getOrder()` quyết định thứ tự, request đi vào và response đi ra theo hai chiều ngược nhau.

### Bài B — Chia sẻ state bằng context, không dùng field

1. Tạo `DownstreamTimingAdvisor` và metric sink thread-safe.
2. Gửi hai request song song, giả lập độ trễ khác nhau.
3. Kiểm tra mốc bắt đầu và duration thuộc đúng request.
4. Cố tình thử phiên bản lưu `startNanos` trong field để quan sát nguy cơ race.
5. Sửa bằng `request.mutate().context(...)` và chạy lại.

**Đạt khi:** không có trạng thái lượt A xuất hiện ở metric của B, và không cần `ThreadLocal` hoặc khóa toàn bộ Advisor.

### Bài C — Sửa prompt nhưng giữ đúng history

1. Cấu hình `MessageWindowChatMemory` với repository thử nghiệm.
2. Đăng ký `VietnameseExampleAdvisor` cùng `MessageChatMemoryAdvisor`.
3. Gửi ít nhất hai lượt cùng `conversationId`.
4. Quan sát request cuối trước ChatModel để biết vị trí của instruction và history.
5. Thử đổi order và xem text nào được lưu vào memory; xác minh không có message bị nhân đôi hoặc mất role.

**Đạt khi:** hiểu rõ ai sửa prompt, ai lưu history và tác động của order, không suy từ câu trả lời LLM đơn thuần.

### Bài D — Streaming khác call ở đâu?

1. Gọi `call()` để xác nhận `before` và `after`.
2. Dùng fake model tạo stream có chunk kết thúc và quan sát `after`.
3. Tạo stream bị hủy trước chunk kết thúc; kiểm tra BaseAdvisor có ghi metric không.
4. Dùng `StreamLifecycleAdvisor` với `doFinally` để ghi `CANCEL/COMPLETE/ERROR`.
5. So kết quả khi stream có lỗi và khi hoàn thành bình thường.

**Đạt khi:** không đồng nhất `BaseAdvisor.after` với một callback per-token hoặc callback cleanup chắc chắn của mọi stream.

### Bài E — Quyền riêng tư, tool loop và chi phí

1. Tạo conversation A/B thuộc hai chủ sở hữu khác nhau và xác minh ACL trước ChatClient.
2. Kiểm tra memory/RAG chỉ lấy dữ liệu thuộc scope được phép.
3. Thử Advisor đứng bên trong/ngoài một tool loop, quan sát số lần chạy trước/sau.
4. Đo token trước và sau khi Memory/RAG bổ sung context; không coi số message là số token.
5. Thêm retry cùng `turnId` cho một tác vụ giả có tác dụng phụ; chặn thực hiện lần hai theo trạng thái nghiệp vụ.

**Đạt khi:** Advisor không làm lộ dữ liệu, không nhân đôi side effects, có metric chi phí và kết quả test chứng minh thứ tự/khả năng lặp lại.

## 17. Những sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Hướng xử lý |
| --- | --- | --- |
| Cài cả `adviseCall` và `adviseStream` giống nhau dù chỉ cần before/after | Lặp mã và dễ lệch semantics | Ưu tiên `BaseAdvisor` |
| Dùng `after` để xử lý mọi chunk | Ở streaming, BaseAdvisor không bảo đảm callback từng chunk | Dùng `StreamAdvisor.doOnNext` khi cần |
| Coi `after` luôn chạy dù error/cancel | Không có response hoàn tất để gọi hook | Dùng `try/finally` hoặc `doFinally` phù hợp |
| Lưu per-request state trong field singleton | Race và rò thông tin giữa request | Advisor context hoặc trạng thái lượt có phạm vi rõ |
| Dùng `ThreadLocal` với Reactor | Reactive pipeline có thể chuyển thread | Dùng Advisor context/Reactor context theo hợp đồng |
| Sửa prompt từ bản request cũ | Làm mất thay đổi của Advisor trước | Biến đổi từ request hiện tại |
| Tự gọi `chain.nextCall` trong `before` | Model có thể chạy thừa hoặc sai thứ tự | Để default BaseAdvisor điều phối |
| Hai Advisor cùng order | Không có hợp đồng trình tự tương đối | Gán order rõ ràng và kiểm thử |
| Thêm memory thủ công khi Memory Advisor đã chèn | History lặp, tăng token | Một nơi chịu trách nhiệm chèn/ghi |
| Chỉ kiểm tra prompt sau RAG mới xác thực quyền | Dữ liệu trái quyền đã được truy xuất | ACL trước pipeline, filter ở backend |
| Ghi raw `request/response` vào log | Rò prompt, PII, tool data | Ghi metric giảm dữ liệu |
| Coi context flag chống được HTTP retry | Context không bền giữa request | Idempotency key và kho trạng thái nghiệp vụ |
| Dùng `maxMessages` làm token budget | Số message khác token/chi phí | Tokenizer/usage và budget sau ghép context |
| Suy luận stream hiển thị xong nghĩa là memory đã commit | Persistence có vòng đời khác | Readback repository và trạng thái lượt |

## 18. Câu hỏi tự kiểm tra

1. `BaseAdvisor` kế thừa hai interface nào và cung cấp những default method nào?
2. Vì sao dùng `BaseAdvisor` giúp tránh lặp code giữa `call()` và `stream()`?
3. `before(...)` và `after(...)` được gọi ở vị trí nào trong chuỗi?
4. Vì sao `getOrder()=100` chạy trước `getOrder()=200` trên request nhưng sau nó trên response?
5. Có nên tự gọi `nextCall(...)` trong `before(...)` không? Vì sao?
6. `request.mutate().context(KEY, value)` giúp giải quyết race condition gì?
7. Vì sao không lưu `startNanos` trong field của bean Advisor?
8. `response.context()` có thể mang trạng thái gì từ request sang response?
9. Nếu prompt không có UserMessage vì đang ở tool round, Advisor tự chỉnh user text nên làm gì?
10. `BaseAdvisor.after` có chạy cho **mọi** chunk streaming không?
11. Một stream bị `CANCEL` trước chunk kết thúc có thể bỏ qua bước nào của BaseAdvisor?
12. Khi nào cần `StreamAdvisor` với `doFinally` thay vì chỉ dùng `BaseAdvisor`?
13. Nếu Memory Advisor và BaseAdvisor đều ghi message của cùng lượt, điều gì có thể xảy ra?
14. Tại sao một Advisor đứng trước RAG không tự chứng minh nó đã đo đủ token input cuối?
15. Cần kiểm tra ACL của `conversationId` ở đâu nếu ứng dụng nhiều người dùng?
16. Vì sao context không phù hợp làm nơi lưu trạng thái idempotency xuyên HTTP retry?
17. Khi ToolCallingAdvisor tạo nhiều vòng, việc đếm số lần `before` cần chú ý gì?
18. Làm thế nào kiểm thử Advisor mà không phụ thuộc vào câu trả lời không xác định của model thật?

**Ghi nhớ:** `BaseAdvisor` giúp bạn tập trung logic **trước** và **sau** khi phần còn lại của Advisor Chain xử lý request, đồng thời tái sử dụng cho cả `call()` và `stream()`. Hãy dùng `getOrder()` để xác định vị trí, `request.mutate().context(...)` để chia sẻ trạng thái theo lượt, và luôn biến đổi từ request hiện tại. Không dùng `after` thay callback cho mọi chunk, lỗi hoặc cancellation; khi cần kiểm soát vòng đời sâu hơn, hãy hiện thực `CallAdvisor`/`StreamAdvisor` phù hợp. Trong ứng dụng Spring AI có Memory Advisors, giữ ranh giới phân quyền, việc ghi `ChatMemoryRepository`, ngân sách token, idempotency và truy xuất `VectorStore` rõ ràng để Advisor tùy biến vừa tái sử dụng được vừa an toàn khi chạy đồng thời.

## Tài liệu tham khảo

- [Spring AI — Writing an Advisor](https://docs.spring.io/spring-ai/reference/advisors/custom.html): hướng dẫn chọn `BaseAdvisor`, truyền state qua context, xử lý streaming và tool loops; đối chiếu release đang dùng.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): cấu trúc `ChatClientRequest`/`ChatClientResponse`, Advisor Chain, order và ví dụ implementation.
- [Spring AI — BaseAdvisor Javadoc 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/api/BaseAdvisor.html): các phương thức `before/after/adviseCall/adviseStream/getScheduler`.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): cách dùng memory Advisor và conversation ID theo version.
