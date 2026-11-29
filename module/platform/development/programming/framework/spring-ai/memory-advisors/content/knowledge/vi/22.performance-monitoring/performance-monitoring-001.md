# Đo độ trễ đọc, ghi bộ nhớ tách khỏi độ trễ mô hình

## 1. Tình huống: người dùng thấy chậm nhưng nguyên nhân nằm ở đâu?

Một ứng dụng **Spring AI** làm trợ giảng Java có `ChatClient`, `MessageChatMemoryAdvisor`, `MessageWindowChatMemory` và `JdbcChatMemoryRepository`. Mỗi lần người học hỏi, ứng dụng lấy lại tin nhắn cũ, dựng prompt, gọi model rồi ghi câu hỏi/câu trả lời vào repository. Khi bật thêm Vector Store hoặc tool, một request còn có những bước truy hồi ngữ nghĩa, tạo embedding và thao tác bên ngoài.

Đội vận hành quan sát thấy P95 HTTP response tăng từ 2,4 giây lên 5,1 giây. Nếu chỉ có chỉ số “`ChatClient` mất 5,1 giây”, không ai biết nguyên nhân là:

- **Đọc message cũ** chậm do DB connection pool hoặc cache miss.
- **Ghi user message** chậm vì `saveAll` thay thế một snapshot lớn.
- **Model** chậm do thời gian hàng đợi/provider hoặc prompt tăng token.
- **Ghi assistant message** chậm sau khi model đã trả lời.
- **Vector Store** tìm kiếm hoặc ghi embedding lâu.
- **Tool calling**, guardrail, summary/compaction hoặc queue của ứng dụng chiếm thời gian.

Vì vậy bài này hướng dẫn **đo các giai đoạn có ranh giới rõ ràng**, không gọi tất cả là “latency AI”.

Bài **“Đo độ trễ đọc, ghi bộ nhớ tách khỏi độ trễ mô hình”** thuộc chương **Hiệu năng và giám sát** của module **SPRING_AI_MEMORY_ADVISORS**. Mục tiêu module là học quản lý ngữ cảnh hội thoại bằng `ChatMemory`, `ChatMemoryRepository` và các Advisor của `ChatClient`; thực hành lưu/truy xuất thông điệp, quản lý cửa sổ ngữ cảnh, truy hồi ngữ nghĩa qua Vector Store, đồng thời kiểm soát quyền riêng tư, chi phí và tính nhất quán.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt `end-to-end latency`, `ChatClient latency`, `Advisor inclusive latency`, `model latency`, `repository read/write latency` và `TTFT` của streaming.
2. Đọc các observation/metric có sẵn của **Spring AI 2.1** mà không nhầm Advisor duration với thời gian riêng của Advisor.
3. Dùng **Micrometer `Timer`** viết decorator đo riêng `ChatMemoryRepository.findByConversationId`, `saveAll`, `deleteByConversationId` và `findConversationIds`.
4. Bổ sung đo tại tầng `ChatMemory.get/add/clear` để biết thời gian xử lý window ngoài repository; tránh cộng lặp hai metric lồng nhau.
5. Cấu hình Spring Boot Actuator + Prometheus và PromQL xem trung bình, P95/P99, error rate, throughput, cache hit/miss.
6. So sánh sync/stream và đo **time to first token** khác **time to last token**, kể cả trường hợp bị hủy.
7. Tách thêm chi phí của embedding, Vector Store và tool calling; hiểu giới hạn của Session Memory 2.1.
8. Thiết kế trace, tag và log không rò `conversationId`, prompt, thông tin nhạy cảm.
9. Kiểm thử instrument bằng đồng hồ giả, không dựa vào `Thread.sleep` và không cần gọi LLM thật.

> **Phạm vi API:** Tài liệu dựa trên **Spring AI 2.1.0** và Micrometer/Spring Boot Actuator tương ứng. `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory` và `MessageChatMemoryAdvisor` đã được đánh dấu *deprecated* từ 2.1.0 để chuyển sang **Session Memory**. Ví dụ repository decorator áp dụng cho hệ cũ/đang chuyển đổi; mục sau giải thích cách đo Session Service/Repository mà không lẫn các loại storage. **`VectorStoreChatMemoryAdvisor` không bị deprecated**.

## 2. Phân rã một lượt ChatClient đồng bộ

Một request văn bản đơn giản có thể được mô hình hóa như sau:

```mermaid
sequenceDiagram
    autonumber
    participant API as HTTP/API
    participant CLIENT as ChatClient
    participant MEM as MessageChatMemoryAdvisor
    participant CM as MessageWindowChatMemory
    participant REPO as ChatMemoryRepository
    participant MODEL as ChatModel/provider
    API->>CLIENT: user question + conversationId
    CLIENT->>MEM: before(request)
    MEM->>CM: get(id)
    CM->>REPO: findByConversationId(id)
    REPO-->>CM: list cũ
    CM-->>MEM: history
    MEM->>CM: add(id, UserMessage)
    CM->>REPO: findByConversationId(id)
    REPO-->>CM: snapshot
    CM->>REPO: saveAll(id, snapshot + USER)
    MEM->>MODEL: prompt + history + current question
    MODEL-->>MEM: assistant response
    MEM->>CM: add(id, AssistantMessage)
    CM->>REPO: findByConversationId(id)
    REPO-->>CM: snapshot
    CM->>REPO: saveAll(id, snapshot + ASSISTANT)
    MEM-->>CLIENT: response
    CLIENT-->>API: response
```

Trong hình, **cùng một request có thể gọi repository nhiều lần**. Ví dụ `MessageWindowChatMemory.add` đọc snapshot rồi xử lý và gọi `saveAll`; Advisor có thể đã gọi `get` trước đó. Việc đọc sau assistant, đồng bộ/transaction, số thao tác chính xác cần đối chiếu implementation/phiên bản và cấu hình Advisor; sơ đồ là **mô hình logic thông thường**, không hứa số query SQL cố định cho mọi backend.

Một nhầm lẫn phổ biến: `MessageChatMemoryAdvisor` ghi user **trước model**, rồi assistant **sau model**. Nếu tổng thời gian request tăng do ghi assistant sau khi model hoàn tất thì người dùng vẫn phải chờ, dù `ChatModel` đã trả response nhanh.

### 2.1. Những khoảng thời gian cần đặt tên

| Ký hiệu | Mốc đo | Thực chất đo được |
| --- | --- | --- |
| `T_http` | HTTP request nhận → HTTP response hoàn tất | Auth, queue, controller, ChatClient, serialization, network server; thường là end-to-end ở phía server. |
| `T_client` | `ChatClient.call()` bắt đầu → hoàn tất | Toàn bộ Advisor chain, model, tool, memory, augmentation và mã quanh chúng. |
| `T_memory_get` | `ChatMemory.get(id)` | Tạo danh sách memory từ repository, có thể gồm xử lý nội bộ. |
| `T_memory_add` | `ChatMemory.add(id, messages)` | Read–process–save snapshot; có thể gồm **cả đọc và ghi**. |
| `T_repo_find` | `repository.findByConversationId(id)` | Thời gian một lần truy cập API repository; có thể chỉ là cache hit nếu được bọc ở tầng cao. |
| `T_repo_save` | `repository.saveAll(id, messages)` | Thời gian một lần lưu **thay thế snapshot**; bao gồm serialization/driver/transaction tùy lớp instrument. |
| `T_model_call` | Mỗi `ChatModel.call` hoặc model round | Model adapter, client SDK, mạng và provider theo instrumentation; không mặc nhiên chỉ là thời gian sinh token trong GPU. |
| `T_vector_query` | `VectorStore.similaritySearch` | Có thể gồm tạo embedding và thao tác DB vector tùy provider. |
| `T_tool` | Tool execution | Tool I/O/side effects, ngoài phần model inference. |
| `T_compaction` | Summary/compaction sau lượt | Có thể đồng bộ hoặc async, có hoặc không tác động latency response. |

Các dấu mốc phải cùng quy ước đơn vị, sampling và cửa sổ thời gian. Trong Java, dùng **`System.nanoTime()`** hoặc đồng hồ monotonic của Micrometer cho duration; `System.currentTimeMillis()`/timestamp hệ thống phù hợp cho timestamp nghiệp vụ, không lý tưởng để tính khoảng thời gian vì wall clock có thể bị điều chỉnh.

### 2.2. Công thức nào hợp lệ?

Nếu một request là **chuỗi tuần tự không chồng lấp** và ta instrument các **đoạn độc quyền**, có thể xem gần đúng:

\[
T_{\text{client}} \approx T_{\text{memory-exclusive}} + T_{\text{RAG-exclusive}} + T_{\text{model}} + T_{\text{tool-exclusive}} + T_{\text{other}}
\]

Nhưng trong triển khai thật:
- `T_memory_add` **bao gồm** `T_repo_find` và `T_repo_save`.
- `T_client` **bao gồm** duration của các Advisor/model nằm trong nó.
- `T_vector_query` có thể **bao gồm** một `EmbeddingModel` call.
- Với streaming và các tác vụ async, hai bước có thể overlap hoặc chạy sau khi response đã được trả.
- Một request có thể gọi model **nhiều vòng** do tool calling hoặc summary.
- Timer metrics tổng hợp nhiều request; không thể lấy hiệu hai histogram P95 rồi coi là P95 của phần còn lại.

**Vì vậy không được suy `T_memory = T_client - T_model` một cách máy móc.** Hiệu số đó còn có RAG, tool, queue, prompt assembly, network/serialization, phần trước/sau của Advisor và sai lệch do nhiều model rounds.

## 3. Spring AI 2.1 đã tự ghi nhận những metric nào?

Spring AI tích hợp Micrometer Observation với `ChatClient`, Advisor, `ChatModel`, `EmbeddingModel` và `VectorStore`. **Quan sát chuẩn không tự thay thế một Timer chi tiết cho `ChatMemoryRepository.findByConversationId` hay `saveAll`**; muốn tách các thao tác memory phải instrument chúng ở đúng ranh giới.

| Observation/Meter | Ranh giới đo | Điều không thể kết luận chỉ từ nó |
| --- | --- | --- |
| `spring.ai.chat.client` | Toàn bộ `ChatClient.call/stream`. | Không biết bao nhiêu thời gian là memory write. |
| `spring.ai.advisor` | Một Advisor, **bao gồm các Advisor bên trong**. | Không thể lấy toàn bộ duration Advisor làm overhead riêng. |
| `gen_ai.client.operation` | `ChatModel` và những model operation được instrument. | Không phải toàn bộ HTTP response, không phân biệt memory read/write. |
| `gen_ai.client.token.usage` | Token input/output của model có hỗ trợ reporting. | Không biểu thị số DB reads, không phải cost chính xác nếu pricing/cache provider khác. |
| `db.vector.client.operation` | `VectorStore` `query/add/upsert/delete`. | Không phải `ChatMemoryRepository` JDBC/NoSQL, không tự mô tả time của cả request. |
| `spring.ai.tool` | Thao tác tool trong vòng gọi model. | Không thể gộp chung với model inference. |
| **Custom** `app.chat.memory.repository.operation` | Từng lời gọi `find/save/delete/list`. | Không bao gồm model; không biểu thị `ChatMemory.add` hoàn chỉnh nếu chỉ bọc repository. |
| **Custom** `app.chat.memory.operation` | `get/add/clear` tại tầng ChatMemory. | Lồng với repository metrics, phải tách khi báo cáo. |

**Tên thứ nhất** trong bảng là observation name của Spring AI; khi xuất Prometheus, tên series được **chuẩn hóa** và có suffix. Các tên bắt đầu `app.` là **đề xuất custom trong bài**, không phải metric mặc định có sẵn.

### 3.1. Các chuỗi Prometheus đã được Spring AI tài liệu hóa

| Meter | Một số series thường được export | Ý nghĩa |
| --- | --- | --- |
| ChatClient | `gen_ai_chat_client_operation_seconds_count`, `..._sum`, `..._max` | Số lượt và tổng thời gian của ChatClient đã hoàn tất. |
| ChatModel | `gen_ai_client_operation_seconds_count`, `..._sum` | Số model operations và thời gian model layer. |
| Token usage | `gen_ai_client_token_usage_total` | Tổng token, có nhãn `gen_ai_token_type`. |
| Vector Store | `db_vector_client_operation_seconds_count`, `..._sum` | Thời gian thao tác `query/add/upsert/delete`. |

Một số registry hỗ trợ series `..._active_count` cho số phép đo đang chạy. **`_seconds_sum / _seconds_count`** cho trung bình đã hoàn tất, **không phải P95**; `_seconds_max` không thay thế được percentile. Muốn P95 có thể gộp theo service/pod cần histogram buckets thích hợp.

**Nhớ phân biệt source:** `gen_ai.client.operation` có thể được instrument cho cả embedding model và chat model. Khi phân tích thời gian ChatModel, lọc `gen_ai.operation.name` và model/provider phù hợp, không cộng bừa mọi `gen_ai_client_operation`.

### 3.2. Advisor duration là inclusive

`spring.ai.advisor` đo thời gian thực hiện một Advisor **kể cả inner advisors**. Ví dụ `MessageChatMemoryAdvisor` chạy ngoài `ToolCallingAdvisor` và `QuestionAnswerAdvisor`. Trace có thể có dạng:

```text
ChatClient                                  2.800 ms
└── MessageChatMemoryAdvisor               2.770 ms (inclusive)
    └── ToolCallingAdvisor                 2.660 ms (inclusive)
        └── QuestionAnswerAdvisor          2.600 ms (inclusive)
            └── ChatModel                  2.200 ms
```

**Không đọc “MessageChatMemoryAdvisor mất 2.770 ms” thành “memory read/write mất 2.770 ms”.** Nó bao cả model và RAG. Muốn biết memory riêng, thêm span/timer vào `ChatMemory.get/add` và `ChatMemoryRepository.find/save`; khi phân tích trace, dùng self-time/exclusive duration đúng semantics của tracer thay vì cộng các parent span.

## 4. Mô hình đo ba lớp để không cộng lặp

Nên instrument ở **ba lớp ranh giới** thay vì chỉ một stopwatch:

```mermaid
flowchart TD
    HTTP["T_http: toàn HTTP request"] --> CLIENT["T_client: ChatClient + Advisor chain"]
    CLIENT --> MEM["T_memory: ChatMemory.get/add/clear"]
    MEM --> REPO["T_repo: ChatMemoryRepository.find/save/delete"]
    CLIENT --> VECTOR["T_vector: vector query/add"]
    CLIENT --> MODEL["T_model: ChatModel model rounds"]
    CLIENT --> TOOL["T_tool: tool execution"]
    CLIENT --> OTHER["Prompt/template, authz, app code"]
```

Ở đây các mũi tên thể hiện **quan hệ chứa/đóng góp**, không nhất thiết thứ tự thời gian. Nếu dùng Session Memory, thay nhánh `ChatMemory`/`ChatMemoryRepository` bằng `SessionService`/`SessionRepository` nhưng giữ cách phân lớp.

**Một request tương đương nhiều sample.** Chẳng hạn một lượt có ba lần `find` và hai lần `saveAll` sẽ tạo **năm observation repository** trong khi `ChatClient` chỉ có một call và `ChatModel` một hoặc nhiều operations. Tỷ lệ số sample/một call là dữ liệu chẩn đoán hữu ích.

### 4.1. Metric định nghĩa rõ tầng

| Custom meter | Unit | Tags **cho phép** | Câu hỏi |
| --- | --- | --- | --- |
| `app.chat.memory.repository.operation` | seconds (Timer) | `operation=find/save/delete/list`, `outcome=success/error`, `backend=jdbc/redis/mongo/inmemory` | Mỗi thao tác repository mất bao lâu? |
| `app.chat.memory.operation` | seconds (Timer) | `operation=get/add/clear`, `outcome` | Window processing + repository I/O mất bao lâu? |
| `app.chat.memory.messages` | messages (DistributionSummary) | `stage=read/after_write`, `backend` | Số message trong snapshot đang tăng? |
| `app.chat.memory.cache.calls` | calls (Counter) | `tier=l1/l2`, `result=hit/miss` | Cache có giảm lượt đọc backend không? |
| `app.chat.stream.ttft` | seconds (Timer) | `mode`, `outcome` tùy thiết kế | Sau subscribe bao lâu có chunk đầu? |
| `app.chat.stream.total` | seconds (Timer) | `terminal=complete/error/cancel` | Một stream sống bao lâu? |
| `app.chat.turn.queue.wait` | seconds (Timer) | `policy=serial/none` | Trễ do đợi quyền theo session bao lâu? |

**Cấm nhãn có số lượng giá trị tùy ý**: `conversationId`, `userId`, raw query, requestId, document ID, exception message, đường dẫn tùy biến hoặc full model prompt. Chúng gây high-cardinality và rủi ro lộ dữ liệu. Với trace cần định danh từng request, dùng correlation ID có phân quyền/che giấu, không đưa vào metric labels.

## 5. Chọn chính xác điểm đặt instrumentation

Có ba vị trí hữu ích, đo mục đích khác nhau:

1. **Bọc `ChatMemoryRepository`**: biết thời gian thao tác read/write/delete mà Spring AI gọi; nếu decorator cache nằm giữa, phải đặt wrapper **bên dưới cache** khi muốn đo DB thật.
2. **Bọc `ChatMemory`**: biết chi phí toàn `get/add/clear`, bao gồm deserialize, window processing và repository read/write; không cộng trực tiếp với timer repo vì có overlap.
3. **Dùng observation sẵn có ở `ChatClient`/`ChatModel`**: thấy chi phí downstream model, tool và toàn request; đo một thời gian rộng hơn, không thay cách đo storage.

### 5.1. Ranh giới của cache

```text
MessageWindowChatMemory
   |
   +--> TimedChatMemoryRepository(outer)
          |
          +--> L1 Cache
                 +--> L2 Cache (optional)
                        +--> TimedChatMemoryRepository(inner)
                               +--> Durable JDBC/NoSQL repository
```

- **Outer timer** đo trải nghiệm đọc tại cổng repo mà memory gọi: hit L1 nhanh, miss tới DB chậm.
- **Inner timer** chỉ chạy khi cache thực sự phải hỏi backend; nó đo DB round trip/serialization. Nếu không có cache thì chỉ cần một timer.
- **Cache hit/miss counter** giúp phân biệt vì sao outer nhanh hơn inner.
- **Chú ý:** cùng metric name nhưng khác tag `layer=logical/backend` nếu thật sự cần hai wrapper; không gộp chúng rồi hiểu là một tầng. Ví dụ code chính dưới đây chỉ dùng **một wrapper**, nên không sinh hai bản đo trùng nếu không được cấu hình thêm.

### 5.2. Xác định các loại chậm

| Hiện tượng | Metric gợi ý kiểm tra | Nghi vấn |
| --- | --- | --- |
| `T_repo_find P95` tăng | `app.chat.memory.repository.operation{operation=find}` | DB/index/network, cache miss, connection pool. |
| `T_repo_save P95` tăng | `operation=save` | Transaction lock, snapshot size, serialization, DB writes. |
| `T_memory_add` tăng nhưng `T_repo_save` không tăng | `app.chat.memory.operation{operation=add}` | Read và xử lý window, metadata/serialization. |
| `T_model` tăng nhưng repo ổn | `gen_ai.client.operation` và token usage | Provider/network, input dài, output dài, rate limit/retry. |
| `T_client` tăng nhưng model & repo ổn | Advisor, RAG, tool, queue, application code | Những bước khác hoặc async/round overlap. |
| `T_vector_query` tăng | `db.vector.client.operation{db.operation.name=query}` | Embedding, vector index, filter, DB/query. |
| `TTFT` tăng nhưng throughput ổn | Custom streaming TTFT | Cold start, queue, network, prompt prefill hoặc memory before stream. |

**Nhớ:** “model chậm” trong metric của framework chỉ xác định **tầng model API**; để quy trách nhiệm cho provider inference, mạng hay rate limit, cần log/telemetry của provider và HTTP client ở tầng thấp hơn.

## 6. Ví dụ Java: decorator đo đúng ChatMemoryRepository

Cách đo đáng tin nhất ở đường persistence cũ là tạo **decorator** triển khai đúng bốn phương thức `ChatMemoryRepository`, chuyển tiếp thao tác và chỉ ghi thời gian. Decorator **không sửa message**, không đổi chính sách `MessageWindowChatMemory` và không tự thêm cache. Quan trọng là ghi nhận **cả success và error**.

### 6.1. Mã hoàn chỉnh

```java
import java.util.List;
import java.util.function.Supplier;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;
import org.springframework.util.Assert;

public final class TimedChatMemoryRepository
        implements ChatMemoryRepository {

    private static final String METER_NAME =
            "app.chat.memory.repository.operation";

    private final ChatMemoryRepository delegate;
    private final MeterRegistry registry;
    private final String backend;

    public TimedChatMemoryRepository(
            ChatMemoryRepository delegate,
            MeterRegistry registry,
            String backend) {

        Assert.notNull(delegate, "delegate must not be null");
        Assert.notNull(registry, "MeterRegistry must not be null");
        Assert.hasText(backend, "backend is required");

        this.delegate = delegate;
        this.registry = registry;

        // backend must be a FIXED value selected by the application,
        // e.g. jdbc, redis, mongodb; never a raw connection string.
        this.backend = backend;
    }

    @Override
    public List<String> findConversationIds() {
        return measure("list", delegate::findConversationIds);
    }

    @Override
    public List<Message> findByConversationId(String conversationId) {
        return measure("find",
                () -> delegate.findByConversationId(conversationId));
    }

    @Override
    public void saveAll(
            String conversationId, List<Message> messages) {

        measure("save", () -> {
            delegate.saveAll(conversationId, messages);
            return null;
        });
    }

    @Override
    public void deleteByConversationId(String conversationId) {
        measure("delete", () -> {
            delegate.deleteByConversationId(conversationId);
            return null;
        });
    }

    private <T> T measure(String operation, Supplier<T> action) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            return action.get();
        }
        catch (RuntimeException | Error ex) {
            outcome = "error";
            throw ex;
        }
        finally {
            Timer timer = Timer.builder(METER_NAME)
                    .description("Latency of one chat memory repository call")
                    .tag("operation", operation)
                    .tag("backend", backend)
                    .tag("outcome", outcome)
                    .publishPercentileHistogram()
                    .register(registry);

            sample.stop(timer);
        }
    }
}
```

**Điểm thiết kế quan trọng:**

- `Timer.Sample.start(registry)` dùng đồng hồ **monotonic của registry** cho duration; không lấy chênh lệch wall clock.
- `try/finally` bảo đảm ghi sample khi thao tác thành công hoặc ném exception; exception **được ném lại**, không bị biến thành response thành công.
- `operation` chỉ có bốn giá trị cố định: `find`, `save`, `delete`, `list`.
- `backend` là một tập giá trị giới hạn do cấu hình tin cậy kiểm soát, không phải JDBC URL hay tenant ID.
- `outcome` có hai giá trị `success/error`. Cần đếm cả lỗi thay vì chỉ tính request thành công.
- `publishPercentileHistogram()` giúp xây histogram buckets có thể tổng hợp P95/P99 trên Prometheus; việc bật histogram cho **quá nhiều series** sẽ tăng bộ nhớ/chi phí metrics, nên giới hạn tags và bucket range/SLO.
- Code **không log** `conversationId`, `Message.getText()`, SQL parameters hay kết quả query. Đây là an toàn mặc định.
- `saveAll` được đo như **một thao tác replace snapshot**, không phải một phép append. Việc ghi bao nhiêu row phụ thuộc backend, dialect và trạng thái conversation.

**Ranh giới chính xác:** nếu `delegate` là một repository có cache bên trong, Timer đo **cache + backend**, không riêng SQL. Để đo DB thật, decorator phải được đặt ở phía **sát backend** hoặc bổ sung JDBC/driver/pool observations tương ứng.

### 6.2. Tại sao không chỉ dùng @Timed trên ChatClient?

`@Timed` đặt lên controller hoặc service gọi `ChatClient` (khi đã bật cơ chế instrumentation/AOP tương ứng) thường đo **toàn bộ lời gọi**: model, advisor, repository, RAG và tool. Nó hữu ích cho SLA phía người dùng, nhưng **không thể trả lời thao tác `saveAll` chậm bao nhiêu**.

Một `@Timed` đặt lên `MessageChatMemoryAdvisor` cũng không tách memory vì Advisor đo theo **inclusive scope**. Decorator đo ranh giới repository có mức chính xác cần thiết mà không phụ thuộc thứ tự Advisor.

### 6.3. Ghi thêm kích thước snapshot mà không lộ nội dung

Nếu muốn tương quan latency với số message được ghi, thêm `DistributionSummary` vào decorator:

```java
import io.micrometer.core.instrument.DistributionSummary;

// Sau khi delegate.saveAll(...) thành công:
DistributionSummary.builder("app.chat.memory.snapshot.messages")
        .description("Number of messages in saved snapshot")
        .baseUnit("messages")
        .tag("backend", backend)
        .register(registry)
        .record(messages.size());
```

Đây là **đoạn tích hợp mở rộng**, không phải phần sẵn có trong class ở mục 6.1. Nếu thêm, hãy đặt nó ở đường **ghi thành công**; một snapshot được save với 20 message cần ghi giá trị **20**, không phải “20 messages added” (vì `saveAll` là replace). Nếu muốn đo size theo bytes, chỉ tính số bytes sau khi serialize một cách an toàn và cân nhắc chi phí của chính thao tác đếm.

Không đặt `messages.size()` hay `conversationId` làm tag. Số lượng message được ghi vào **measurement**; chỉ các chiều phân nhóm hữu hạn mới nên ở tags.

## 7. Đo lớp ChatMemory.get/add/clear để biết tổng chi phí xử lý

`MessageWindowChatMemory` có trách nhiệm kết hợp tin nhắn, xử lý `SystemMessage`, cắt cửa sổ và gọi repository. Do đó `ChatMemory.add` có thể mất thời gian vì **read + processing + save**.

Một decorator `ChatMemory` riêng giúp trả lời câu hỏi: “Mỗi lần Advisor gọi `memory.add` mất bao nhiêu”, trong khi decorator repository cho biết từng thao tác lưu trữ bên trong.

### 7.1. Ví dụ TimedChatMemory

```java
import java.util.List;
import java.util.function.Supplier;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;

public final class TimedChatMemory implements ChatMemory {

    private final ChatMemory delegate;
    private final MeterRegistry registry;

    public TimedChatMemory(ChatMemory delegate, MeterRegistry registry) {
        this.delegate = delegate;
        this.registry = registry;
    }

    @Override
    public List<Message> get(String conversationId) {
        return timed("get", () -> delegate.get(conversationId));
    }

    @Override
    public void add(String conversationId, List<Message> messages) {
        timed("add", () -> {
            delegate.add(conversationId, messages);
            return null;
        });
    }

    @Override
    public void clear(String conversationId) {
        timed("clear", () -> {
            delegate.clear(conversationId);
            return null;
        });
    }

    private <T> T timed(String operation, Supplier<T> work) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";
        try {
            return work.get();
        }
        catch (RuntimeException | Error ex) {
            outcome = "error";
            throw ex;
        }
        finally {
            sample.stop(Timer.builder("app.chat.memory.operation")
                    .tag("operation", operation)
                    .tag("outcome", outcome)
                    .publishPercentileHistogram()
                    .register(registry));
        }
    }
}
```

`ChatMemory` có `add(String, Message)` là **default method** chuyển về `add(String, List<Message>)`; vì vậy implementation trên chỉ cần override bản nhận danh sách, `get` và `clear`.

### 7.2. Đọc các lớp số liệu cùng lúc

Giả sử một lần `memory.add(C1, U1)` có các mốc:

```text
ChatMemory.add(C1)                     25 ms  (parent)
├── ChatMemoryRepository.find(C1)       8 ms  (child)
├── xử lý merge/window                  2 ms  (self work)
└── ChatMemoryRepository.save(C1)      15 ms  (child)
```

Ở đây:

\[
25 \text{ ms (add)} = 8 \text{ ms (find)} + 2 \text{ ms (processing)} + 15 \text{ ms (save)}
\]

Nhưng **không** báo 25 + 8 + 15 = 48 ms là thời gian thực, vì 8 và 15 nằm **bên trong** 25. Nếu muốn báo `T_processing` riêng, có thể đo các mốc độc quyền trong implementation window do ứng dụng kiểm soát; **không lấy hiệu giữa P95 của các meter** để tính P95 processing.

### 7.3. Khi kết quả không như mong đợi

Nếu timer `ChatMemory.add` = 100 ms, nhưng repository `find` = 20 ms, `save` = 30 ms, phần 50 ms còn lại có thể là:
- chờ lock ở tầng memory/cache;
- serialize/copy metadata nằm ngoài wrapper repository;
- queue hoặc scheduling mà code custom đang sử dụng;
- khoảng overhead khác.

Chỉ khi các duration thuộc **cùng một call, không overlap, cùng clock/range** mới có thể trừ để ước lượng self-time. Không thể trừ các giá trị **trung bình đã tổng hợp trên những mẫu khác nhau** và suy ra nguyên nhân cho một request cụ thể.

## 8. Ghép instrumentation vào Spring Boot và ChatClient

Ví dụ sau giả định dự án đã có **một bean `ChatMemoryRepository` bền vững** (JDBC/Redis/MongoDB hoặc custom) và một `ChatModel`. Tạo bean `ChatMemory` tự bọc repository; không tạo thêm một repository cùng type bằng `@Bean` vì dễ gây nhiều candidate khi auto-wiring.

```java
import io.micrometer.core.instrument.MeterRegistry;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatMemoryMonitoringConfiguration {

    @Bean
    ChatMemory monitoredChatMemory(
            ChatMemoryRepository durableRepository,
            MeterRegistry meterRegistry) {

        ChatMemoryRepository repositoryWithTimers =
                new TimedChatMemoryRepository(
                        durableRepository, meterRegistry, "jdbc");

        ChatMemory windowMemory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repositoryWithTimers)
                .maxMessages(12)
                .build();

        return new TimedChatMemory(windowMemory, meterRegistry);
    }

    @Bean
    ChatClient monitoredChatClient(
            ChatModel chatModel,
            ChatMemory monitoredChatMemory) {

        return ChatClient.builder(chatModel)
                .defaultSystem(
                        "Bạn là trợ giảng Java. Trả lời bằng tiếng Việt.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor
                                .builder(monitoredChatMemory)
                                .build())
                .build();
    }
}
```

**Điều kiện:** thay `"jdbc"` bằng một giá trị backend đã khai báo đúng thực tế; đoạn mã **không tự cấu hình DataSource hoặc model provider**. Nếu đã có bean `ChatMemory` hoặc `ChatClient` khác, cần kiểm tra auto-configuration và định danh bean. Không chạy hai memory Advisor cùng ghi một hội thoại mà không thiết kế tránh trùng.

### 8.1. Gọi hai lượt để quan sát

```java
String conversationId = java.util.UUID.randomUUID().toString();

String a1 = monitoredChatClient.prompt()
        .user("Dự án của tôi sử dụng Java 21.")
        .advisors(a -> a.param(
                MemoryAdvisor.CONVERSATION_ID, conversationId))
        .call()
        .content();

String a2 = monitoredChatClient.prompt()
        .user("Tôi đã chọn Java phiên bản nào?")
        .advisors(a -> a.param(
                MemoryAdvisor.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

`monitoredChatClient` ở đây là biến được inject từ Spring, không phải API tĩnh. Hai lượt dùng cùng ID **đã được server cấp**. Khi triển khai nhiều người dùng, luôn kiểm tra ID thuộc user/tenant hiện tại; không dùng một ID mặc định chung.

Quan sát kết quả:
- `app.chat.memory.operation{operation=get}` cho thời gian tải history.
- `app.chat.memory.operation{operation=add}` cho thời gian thêm USER/ASSISTANT.
- `app.chat.memory.repository.operation{operation=find/save}` cho thời gian từng thao tác backend.
- `gen_ai.client.operation` cho hoạt động model.
- Observation `spring.ai.chat.client` cho thời gian ChatClient end-to-end (trong Prometheus: `gen_ai_chat_client_operation_seconds_*`).

**Lưu ý:** số lần `get`/`add` trong một lượt phụ thuộc implementation/Advisor; không viết alert mặc định “mỗi ChatClient call phải có đúng 2 `find`, 2 `save`” khi chưa kiểm tra.

## 9. JUnit 5: kiểm thử Timer bằng MockClock, không ngủ thật

Instrumentation nên được kiểm tra **độc lập** với provider model. Micrometer có `MockClock`; ta có thể tăng thời gian giả mỗi khi delegate chạy, rồi kiểm tra Timer thu đúng sample. Test không gọi LLM, không tạo file log và không dùng `Thread.sleep`.

### 9.1. Fake repository có độ trễ xác định

```java
import java.time.Duration;
import java.util.List;
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

import static org.junit.jupiter.api.Assertions.*;

class TimedChatMemoryRepositoryTest {

    @Test
    void distinguishesFindAndSaveLatency() {
        MockClock clock = new MockClock();
        try (SimpleMeterRegistry registry =
                new SimpleMeterRegistry(SimpleConfig.DEFAULT, clock)) {

            ChatMemoryRepository storage =
                    new InMemoryChatMemoryRepository();

            ChatMemoryRepository delegate = new ChatMemoryRepository() {
                @Override
                public List<Message> findByConversationId(String id) {
                    clock.add(Duration.ofMillis(7));
                    return storage.findByConversationId(id);
                }

                @Override
                public void saveAll(String id, List<Message> messages) {
                    clock.add(Duration.ofMillis(13));
                    storage.saveAll(id, messages);
                }

                @Override
                public void deleteByConversationId(String id) {
                    storage.deleteByConversationId(id);
                }

                @Override
                public List<String> findConversationIds() {
                    return storage.findConversationIds();
                }
            };

            var timed = new TimedChatMemoryRepository(
                    delegate, registry, "fake");

            assertTrue(timed.findByConversationId("c1").isEmpty());
            timed.saveAll("c1", List.of(new UserMessage("Hello")));

            Timer read = registry.find(
                    "app.chat.memory.repository.operation")
                    .tags("operation", "find",
                            "backend", "fake", "outcome", "success")
                    .timer();

            Timer write = registry.find(
                    "app.chat.memory.repository.operation")
                    .tags("operation", "save",
                            "backend", "fake", "outcome", "success")
                    .timer();

            assertNotNull(read);
            assertNotNull(write);
            assertEquals(1L, read.count());
            assertEquals(1L, write.count());
            assertEquals(7.0,
                    read.totalTime(TimeUnit.MILLISECONDS), 0.0001);
            assertEquals(13.0,
                    write.totalTime(TimeUnit.MILLISECONDS), 0.0001);
        }
    }
}
```

Đây là kiểm thử **metric contract** ở một JVM, không phải benchmark về database. Nó chứng minh Timer phân tách đúng `find` và `save`, không chứng minh PostgreSQL thực sự mất 7 hay 13 ms.

### 9.2. Kiểm tra lỗi cũng được ghi nhận

Mở rộng fake `saveAll` để ném `IllegalStateException`, rồi kiểm tra:
- caller **nhận lại exception**, không bị decorator nuốt;
- `Timer` với `operation=save`, `outcome=error` tăng count;
- không có sample `outcome=success` của lần ghi lỗi;
- timer được dừng trong `finally` kể cả khi backend trả lỗi;
- nếu dùng tracing, span có error outcome nhưng **không chứa exception message bí mật** trong tag.

**Đừng tạo một tag tên là `exceptionMessage` với nội dung exception thực**: SQL error có thể bao gồm input/user data hoặc SQL literal. Nếu cần phân loại, dùng tập hữu hạn như `error_kind=timeout/constraint/unavailable/other` do ứng dụng phân loại.

### 9.3. Test bốn lớp thời gian độc lập

Một chiến lược kiểm thử hoàn chỉnh:
- fake `ChatMemoryRepository` tăng `MockClock` trong `find/save`;
- custom `ChatMemory` bọc repository và thêm `MockClock` cho bước xử lý window;
- fake `ChatModel` điều khiển latency riêng, không gọi HTTP;
- `ChatClient` có Memory Advisor như production;
- khẳng định model Timer không đổi khi chỉ tăng độ trễ `saveAll`; repository Timer không đổi khi chỉ tăng độ trễ model;
- chạy **theo từng request**, dùng correlation/trace trong test để xác minh quan hệ parent-child, không suy từ histogram tổng.

Nếu không dùng fake `ChatModel` qua SPI vì có thêm yêu cầu của provider, có thể kiểm tra tầng repository riêng và dùng integration test với fake model hỗ trợ từ thư viện test tương ứng. Không tạo network calls trong unit tests.

## 10. Bật Spring Boot Actuator và Prometheus

Để xuất các metric, dự án cần Micrometer/Actuator và một registry phù hợp. Nếu ứng dụng sử dụng Spring Boot đã được Spring AI/BOM quản lý, thêm dependency như sau:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>

<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

Không pin phiên bản tùy ý khác BOM của Spring Boot/Spring AI, đặc biệt khi nâng cấp giữa các dòng major. Không cần một database/model provider thật để kiểm tra **custom timers**; nhưng muốn thấy các observation model, Vector Store thật, phải có lời gọi đến các component tương ứng.

### 10.1. Cấu hình an toàn ban đầu

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  endpoint:
    health:
      show-details: never

spring:
  ai:
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
      observations:
        log-prompt: false
        log-completion: false
    vectorstore:
      observations:
        log-query-response: false
    tools:
      observations:
        include-content: false
```

Đây là một cấu hình Spring Boot **minh họa**; phải đối chiếu các property tương ứng với phiên bản thư viện trong ứng dụng. Theo tài liệu Spring AI 2.1, việc log prompt/completion/Vector Store response hoặc nội dung tool **tắt theo mặc định**, vì có thể lộ thông tin người dùng. Trong môi trường thực, endpoint `/actuator/prometheus` và `/actuator/metrics` cần được **bảo vệ truy cập** bằng network policy/authorization, không public ra Internet chỉ vì đã bật expose.

### 10.2. Kiểm tra metric được sinh

Sau khi chạy một lượt ChatClient, ví dụ truy cập nội bộ:

```text
GET /actuator/metrics
GET /actuator/metrics/app.chat.memory.repository.operation
GET /actuator/metrics/app.chat.memory.repository.operation?tag=operation:find
GET /actuator/prometheus
```

`/actuator/metrics` dùng **tên Micrometer gốc có dấu chấm**, còn Prometheus xuất series đã đổi sang tên có dấu gạch dưới. Những meter custom không xuất hiện trước khi có operation/timer được đăng ký; một phép đo lỗi chưa xảy ra sẽ không có series `outcome=error`.

### 10.3. Các series custom trong Prometheus

Với `Timer.builder("app.chat.memory.repository.operation")` và histogram, có thể thấy:

```text
app_chat_memory_repository_operation_seconds_count{operation="find",backend="jdbc",outcome="success"} 540
app_chat_memory_repository_operation_seconds_sum{operation="find",backend="jdbc",outcome="success"} 2.16
app_chat_memory_repository_operation_seconds_bucket{operation="find",backend="jdbc",outcome="success",le="0.05"} 530
```

**Các số là ví dụ**, không phải đo từ dự án thực tế. Unit duration là **seconds** trong Prometheus, dù trong Java bạn có thể đọc `Timer.totalTime(TimeUnit.MILLISECONDS)`. Histogram label `le` biểu thị bucket upper bound. Bucket thực tế phụ thuộc Micrometer registry, `publishPercentileHistogram` và cấu hình distribution/SLO.

### 10.4. Cẩn thận quyền truy cập dashboard

Metrics có thể tiết lộ tên backend, phiên bản model, dạng workload, tần suất dùng tool hoặc trạng thái hệ thống. Đặt bảo vệ `/actuator/prometheus`, giới hạn retention của hệ thống giám sát và không xuất raw ID/request payload. Nếu dùng trace cho một conversation cụ thể, áp dụng phân quyền, sampling, che dấu trường nhạy cảm và thời hạn lưu phù hợp.

## 11. PromQL: trung bình, P95, error rate và throughput

### 11.1. Trung bình độ trễ của repository theo operation

```promql
sum by (operation) (
  rate(app_chat_memory_repository_operation_seconds_sum{
    backend="jdbc",outcome="success"
  }[5m])
)
/
sum by (operation) (
  rate(app_chat_memory_repository_operation_seconds_count{
    backend="jdbc",outcome="success"
  }[5m])
)
```

Kết quả theo **seconds/operation**. Số này tính từ những thao tác **đã kết thúc** trong cửa sổ gần 5 phút; không phải độ trễ của một request đang bị treo.

### 11.2. P95 độ trễ repository theo operation

```promql
histogram_quantile(
  0.95,
  sum by (le, operation) (
    rate(app_chat_memory_repository_operation_seconds_bucket{
      backend="jdbc",outcome="success"
    }[5m])
  )
)
```

Điều kiện: histogram buckets thực sự được export (ví dụ code đã gọi `publishPercentileHistogram()`), và service/scope dùng bucket layout tương thích. Không tổng hợp bucket có nhiều service hoàn toàn khác semantics dưới một tên rồi hiểu đó là một P95 thống nhất.

**P95 = 0,080s** nghĩa là khoảng 95% thao tác thuộc phân phối quan sát (theo ước lượng histogram) hoàn tất trong ≤ 80ms. Nó **không** nói rằng 95% chat requests có memory tổng ≤ 80ms nếu mỗi request có nhiều thao tác find/save.

### 11.3. Tỷ lệ lỗi theo operation

```promql
sum by (operation) (
  rate(app_chat_memory_repository_operation_seconds_count{
    outcome="error"
  }[5m])
)
/
sum by (operation) (
  rate(app_chat_memory_repository_operation_seconds_count[5m])
)
```

Khi không có lỗi, có thể không có series error trước đó; dashboard cần xử lý kết quả rỗng và không hiển thị `NaN` như lỗi hệ thống. Lỗi timeout/connection có thể kéo dài hơn và làm giảm throughput hoàn thành, vì vậy theo dõi thêm **in-flight operations** và connection pool.

### 11.4. Throughput ghi memory

```promql
sum by (backend) (
  rate(app_chat_memory_repository_operation_seconds_count{
    operation="save",outcome="success"
  }[5m])
)
```

Đây là **số lời gọi `saveAll` hoàn tất/giây**, không phải số token, số message mới, số lượt người dùng hoặc số row SQL được ghi. Một `saveAll` có thể thay thế toàn bộ snapshot gồm nhiều message.

### 11.5. So sánh ChatClient và model layer

Thời gian trung bình ChatClient:

```promql
sum(rate(gen_ai_chat_client_operation_seconds_sum[5m]))
/
sum(rate(gen_ai_chat_client_operation_seconds_count[5m]))
```

Thời gian trung bình **model operation** (lọc provider/model/operation name theo nhãn có trong dữ liệu thực):

```promql
sum(rate(gen_ai_client_operation_seconds_sum[5m]))
/
sum(rate(gen_ai_client_operation_seconds_count[5m]))
```

**Không trừ hai dòng này để suy thời gian memory.** Chúng có thể có **số mẫu khác nhau**, do một ChatClient call có thể tạo nhiều model operations, embedding operations hoặc cache/summarization khác. Nếu chưa lọc model đúng, metric `gen_ai_client_operation` còn có thể chứa embedding.

### 11.6. Điều kiện đúng để đọc P95/P99

- Mỗi latency histogram phải có **ngữ nghĩa riêng**, ví dụ một `repository.find`.
- Có **đủ sample** trong khoảng thống kê; P99 khi 20 request là con số rất nhiễu.
- Theo dõi lỗi, timeout và **in-flight hangs** cùng percentile thành công; chỉ đo success có thể bỏ sót các thao tác thất bại lâu.
- Dùng cùng aggregation window, environment, backend, version khi so sánh.
- Khi đánh giá thay đổi, đo trước/sau với **cùng workload** và mức concurrency gần nhau.
- Không dùng `avg(P95 instance A, P95 instance B)` như P95 của cả cụm; cần histogram aggregate trước, rồi `histogram_quantile`.

## 12. Streaming: đo TTFT, total stream và hậu xử lý memory

Với `ChatClient.stream()`, có ít nhất ba mốc quan trọng:

1. **Subscription start**: luồng reactive thực sự bắt đầu, khác với lúc chỉ tạo đối tượng `Flux`.
2. **First non-empty content chunk**: người dùng lần đầu nhìn thấy output — thường dùng để ước lượng `TTFT`.
3. **Terminal signal**: stream hoàn tất, lỗi hoặc bị hủy (`complete/error/cancel`).

`TTFT` **không phải model latency**: nó còn bao thời gian memory read, retrieval, xây prompt, chờ model prefill và mạng đến chunk đầu. Tổng thời gian stream **không phải thời gian người dùng thấy từ lúc bấm gửi** nếu ứng dụng còn queue trước khi subscribe.

### 12.1. Code Reactor đo từ lúc subscribe

Đoạn dưới tạo timer **mỗi subscription** nhờ `Flux.defer`, tránh dùng biến thời gian được chia sẻ giữa các request:

```java
import java.util.Locale;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;
import reactor.core.publisher.Flux;

public final class StreamingLatencyService {

    private final ChatClient chatClient;
    private final MeterRegistry registry;

    public StreamingLatencyService(
            ChatClient chatClient, MeterRegistry registry) {
        this.chatClient = chatClient;
        this.registry = registry;
    }

    public Flux<String> stream(
            String authorizedConversationId, String question) {

        // Authorization occurs in the caller before this method.
        return Flux.defer(() -> {
            long start = System.nanoTime();
            AtomicBoolean sawFirstContent = new AtomicBoolean();

            return chatClient.prompt()
                    .user(question)
                    .advisors(a -> a.param(
                            MemoryAdvisor.CONVERSATION_ID,
                            authorizedConversationId))
                    .stream()
                    .content()
                    .doOnNext(chunk -> {
                        if (chunk != null
                                && !chunk.isEmpty()
                                && sawFirstContent.compareAndSet(false, true)) {
                            registry.timer("app.chat.stream.ttft")
                                    .record(
                                            System.nanoTime() - start,
                                            TimeUnit.NANOSECONDS);
                        }
                    })
                    .doFinally(signal -> {
                        String terminal =
                                signal.name().toLowerCase(Locale.ROOT);

                        registry.timer(
                                "app.chat.stream.total",
                                "terminal", terminal)
                                .record(
                                        System.nanoTime() - start,
                                        TimeUnit.NANOSECONDS);
                    });
        });
    }
}
```

`terminal` lấy từ tập hữu hạn của Reactor `SignalType`, không phải raw user input. Trong production có thể chuẩn hóa chỉ còn `complete/error/cancel` nếu cần cardinality thấp tuyệt đối.

**Ý nghĩa và giới hạn:**

- `Flux.defer` được gọi khi subscribe; nếu client tạo Flux rồi không subscribe, **không có model call và không có Timer** ở ví dụ này.
- `doOnNext` ghi TTFT **một lần** ở chunk content không rỗng đầu tiên.
- Nếu luồng lỗi hoặc hủy **trước chunk đầu**, không có sample TTFT; timer tổng vẫn được ghi qua `doFinally`. Dashboard nên phân biệt “không ra token” với “TTFT nhanh”.
- `doFinally` trên `content()` phản ánh vòng đời subscription của luồng content ở vị trí đo; không mặc nhiên là xác nhận database đã commit mọi thao tác cleanup/assistant write ở stage khác.
- Callback `doOnNext/doFinally` phải nhẹ; gửi log đồng bộ nặng trong callback có thể chính nó tăng độ trễ.
- Một provider có thể gộp nhiều token trong một chunk hoặc trả chunk rỗng trước; **first chunk ≠ first token kỹ thuật của provider** một cách tuyệt đối.

### 12.2. Tách memory read/write khi stream

Với `SessionAdvisors` và các Memory Advisors:
- **Đọc view/history** thường xảy ra trên đường xử lý request trước khi model bắt đầu emit nội dung.
- **Ghi user/tool events** có thể xảy ra trước model round.
- **Ghi assistant** phụ thuộc quá trình response aggregation/finalization; stream bị hủy có thể không tạo được assistant message hoàn chỉnh.
- **Compaction async** có thể chạy sau khi response đã trả, do đó không nằm trong TTFT và có thể không nằm trong total stream timer ở vị trí đo trên.

Tài liệu Spring AI 2.1 cho biết Session Advisors dùng `Scheduler` để chạy session reads/writes cho `call()` và `stream()`; một số đoạn reactive chuyển thread. Nếu tự tạo Observation/trace, cần chú ý **propagate Reactor context**, không lưu `startTime` hay `conversationId` vào mutable singleton field.

### 12.3. Thống kê streaming không nên trộn với sync

`ChatClient` observation có nhãn `spring.ai.chat.client.stream=true/false`. Truy vấn/dashboard nên tách:
- Sync end-to-end latency.
- Stream TTFT.
- Stream total duration (complete/error/cancel).
- Model `call` duration so với model `stream` duration.
- Memory read/write per operation.
- Session compaction synchronous/async.

Một luồng 45 giây nhưng TTFT 500ms có UX khác hoàn toàn một `call()` đồng bộ 45 giây. Không so sánh hai giá trị total time như cùng một SLO.

## 13. Tool calling, RAG và memory vector: mỗi tầng có thể có nhiều lời gọi

Khi thêm `QuestionAnswerAdvisor` hoặc `VectorStoreChatMemoryAdvisor` và các tool:

```mermaid
flowchart TD
    C["ChatClient"] --> M["Memory load/write"]
    M --> V["VectorStore similaritySearch / embed query"]
    V --> ROUND["ToolCallingAdvisor"]
    ROUND --> MODEL1["ChatModel round 1"]
    MODEL1 --> TOOL["Tool execution"]
    TOOL --> MODEL2["ChatModel round 2"]
    MODEL2 --> ANSWER["Assistant cuối"]
    ANSWER --> MW["Memory assistant write"]
```

Sơ đồ chỉ thể hiện **các hạng mục cần đo**; thứ tự và số vòng thực tế còn phụ thuộc `Advisor.getOrder()` và cấu hình. Với Spring AI 2.1, `MessageChatMemoryAdvisor` mặc định nằm ngoài `ToolCallingAdvisor`, còn `SessionMemoryAdvisor` nằm trong vòng tool; một lượt có thể có **nhiều lần session read/write và nhiều model calls**.

### 13.1. Khi nào Vector Store tự đo được?

Spring AI có observation `db.vector.client.operation` cho `query`, `add`, `upsert`, `delete` và nhãn loại DB. Với `VectorStoreChatMemoryAdvisor`, cả việc tìm memory tương đồng **và ghi memory mới** có thể tạo Vector Store operations, thường kéo theo embedding.

Không gọi thời gian Vector Store là “`ChatMemoryRepository read/write`”:
- `VectorStoreChatMemoryAdvisor` **không sử dụng `ChatMemoryRepository`**.
- `VectorStore` có thể bao gồm embedding/query/index/network.
- Nếu một lần truy hồi cần embedding câu hỏi, embedding model cũng có metric `gen_ai.client.operation`. Không cộng phần nested này hai lần.
- `TOP_K` là số document retrieved, không phải số message trong `MessageWindowChatMemory` hay token limit.
- Vector search dùng metadata filter theo conversation; phải kiểm tra quyền và tag/trace không ghi raw filter chứa ID người dùng.

### 13.2. Count của model khác count của ChatClient

Một lượt có tool calling:

```text
ChatClient call count             = 1
Model operation count             = 3
Tool execution count              = 2
Memory get/add count              = phụ thuộc Advisor
VectorStore query count           = phụ thuộc order RAG và model rounds
Session compaction model calls    = có thể thêm 0/1+ ngoài response
```

Đây là **ví dụ một lượt**, không phải quy tắc bắt buộc. Khi alert, theo dõi `model_calls_per_chat_turn` do ứng dụng tổng hợp từ trace/counters; tỷ lệ tăng có thể do tool loop thêm rounds, không phải provider chậm hơn.

### 13.3. Biết chi phí model nhưng không đánh đồng token với thời gian

Spring AI xuất `gen_ai.client.token.usage` (Prometheus `gen_ai_client_token_usage_total`), phân loại `gen_ai_token_type=input/output/total` khi provider hỗ trợ. Theo dõi:
- input tokens mỗi lần model gọi;
- output tokens;
- các model rounds cho một lượt;
- output length vs latency;
- provider/model/version;
- retry/rate limit;
- vector embedding requests.

Tăng memory window, RAG topK hoặc summary text làm **input tokens tăng**, thường có tác động đến chi phí và thời gian xử lý, nhưng quan hệ không phải luôn tuyến tính. **Token count không phải DB latency**; đo từng tầng rồi đối chiếu mới chỉ ra nguyên nhân.

## 14. Session Memory 2.1: điểm đo mới là Service và Repository

Nếu hệ sử dụng `SessionAdvisors.builder(sessionService)` thay Chat Memory cũ, đừng cố gắn `TimedChatMemoryRepository`: Session Memory không gọi SPI đó. Nó sử dụng `SessionService` và `SessionRepository` lưu **append-only event log**, với active view và compaction.

### 14.1. Bảng đo cho Session Memory

| Phép đo đề xuất | Đặt ở đâu? | Ý nghĩa |
| --- | --- | --- |
| `session.find_or_create` | `SessionService.findOrCreate` | Metadata/session creation và repository round trip. |
| `session.read_active` | `SessionService.getActiveMessages` / filtered view | Thời gian chọn **active view**, không phải full log. |
| `session.get_event_version` | `SessionRepository.getEventVersion` | Overhead/version check và cache consistency. |
| `session.append_event` | `SessionRepository.appendEvent` | Ghi một sự kiện, có thể idempotent theo event ID. |
| `session.append_events` | `SessionRepository.appendEvents` | Batch append có expectedVersion; cả conflict và latency. |
| `session.read_events` | `SessionRepository.findEvents`/`SessionService.getEvents` | Full/filtered event queries; phân biệt SQL vs view processing. |
| `session.compact` | `SessionService.compact` / compaction trigger/strategy | Tóm tắt, ghi boundary và version check. |
| `session.delete` | `SessionService.delete` | Xóa session/event, không thay tất cả cache/vector retention. |

Các operation/tag bắt đầu `session.` là **đề xuất instrument**, không phải danh sách các meter tự có của Spring AI. Chọn **một điểm đặt** phù hợp ở `SessionService` hoặc `SessionRepository` và đảm bảo không tính lặp khi xuất báo cáo.

### 14.2. Service decorator của Spring AI 2.1

Tài liệu Session Extension Points có điểm mở rộng `SessionServiceDecorator` cho service auto-configured. Bạn có thể dùng nó để thêm instrumentation:

```java
// PSEUDOCODE — không phải implementation biên dịch độc lập.
@Bean
SessionServiceDecorator metricsForSession(MeterRegistry registry) {
    return delegate -> new InstrumentedSessionService(delegate, registry);
}
```

`InstrumentedSessionService` là class **ứng dụng phải tự hiện thực**, phải delegate đầy đủ các phương thức của `SessionService`. `SessionServiceDecorator` chỉ được áp dụng tự động với service do Spring AI auto-configure; một `SessionService` bean custom cần được bọc thủ công. **Không** thay `SessionService` chỉ để thêm một metric mà làm mất logic session lifecycle hoặc compaction.

### 14.3. Session Memory có thêm những kiểu latency nào?

```text
SessionTurnAdvisor — toàn lượt (inclusive)
  -> SessionMemoryAdvisor — mỗi model round (inclusive)
     -> SessionService.getActiveMessages (read active view)
     -> SessionService.appendEvent (USER/TOOL)
     -> ChatModel (round)
     -> SessionService.appendEvent(s) (ASSISTANT)
  -> SessionTurnAdvisor.compaction
     -> Trigger/WindowCompactionStrategy
     -> ChatModelSummarizer (nếu có)
     -> appendEvents(expectedVersion) boundary/summary
```

Với `asyncCompaction(true)`, compaction được lập lịch **sau response**, nên latency tóm tắt có thể **không nằm trong latency người dùng** nhưng vẫn ảnh hưởng CPU/DB/model quota của hệ thống và độ mới của active view. Theo dõi riêng:
- `compaction.duration`, `compaction.error`, `compaction.conflict`;
- `compaction.queue_delay` và pending;
- số event covered, số token ước tính đã tiết kiệm;
- thời gian từ lượt kết thúc tới summary có hiệu lực.

**Không kết luận “compaction miễn phí” vì response không chờ.** Nó tiêu thụ tài nguyên và có thể gây cạnh tranh với các request khác.

### 14.4. Đọc session active view khác read raw log

Nếu đo `SessionRepository.getEvents`, kết quả có thể có **nhiều event hơn** active view. Nếu đo `SessionService.getActiveMessages`, có thêm chi phí áp dụng compaction boundary, filter/window và dựng typed messages. Hai đường đọc **không cùng semantics**; dashboard nên tách thay vì trộn một nhóm “session.read”.

Tài liệu Session JDBC nêu `AI_SESSION_EVENT` có các index theo `session_id`/`seq`, boundary và event type. Một active view thường có thể yêu cầu tìm boundary và load các events liên quan; số query không phải một hằng số cho mọi filter/window. Nên phân tích SQL pool/index **bên cạnh** Timer API để định vị latency.

## 15. Tracing đúng: đo từng span mà không nhân đôi độ trễ

Metrics trả lời “hệ thống đang chậm đến mức nào?”; trace trả lời “**request cụ thể** chậm ở đâu?”. Khi một conversation trả lời chậm bất thường, một trace hợp lệ nên phân biệt nhiều đoạn:

```text
trace: HTTP POST /api/chat                         3.200 ms
└── ChatClient                                      3.120 ms
    └── MessageChatMemoryAdvisor                   3.100 ms  [inclusive]
        ├── ChatMemory.get                            18 ms
        │   └── repository.find                       16 ms
        ├── ChatMemory.add(USER)                       31 ms
        │   ├── repository.find                        10 ms
        │   └── repository.save                        18 ms
        ├── RAG / VectorStore query                   180 ms
        ├── ChatModel call                          2.810 ms
        └── ChatMemory.add(ASSISTANT)                  36 ms
            ├── repository.find                        9 ms
            └── repository.save                       24 ms
```

Đây là **trace minh họa**, không phải dữ liệu lấy từ hệ thống thật. Những số liệu ở các dòng con chỉ có ý nghĩa nếu chúng được đo **cùng request**, có clock/trace scope phù hợp; chúng có thể không cộng đúng từng mili giây do overhead, mã khác và scheduling. `MessageChatMemoryAdvisor` là span inclusive, chứa cả model, nên không được gọi toàn bộ 3.100ms là “bộ nhớ”.

### 15.1. ObservationRegistry khi cần trace custom

Nếu dự án bật Micrometer Tracing/Observation, có thể dùng `ObservationRegistry` để tạo **span/metric cho một thao tác cụ thể**. Mã ví dụ độc lập với các decorator `Timer` ở trên:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

final class ObservedMemoryRead {

    private final ObservationRegistry observations;

    ObservedMemoryRead(ObservationRegistry observations) {
        this.observations = observations;
    }

    <T> T traceRead(java.util.function.Supplier<T> readOperation) {
        Observation observation = Observation
                .createNotStarted("app.chat.memory.repository.read",
                        observations)
                .lowCardinalityKeyValue("operation", "find")
                .lowCardinalityKeyValue("component", "chat_memory");

        observation.start();

        try (Observation.Scope ignored = observation.openScope()) {
            try {
                return readOperation.get();
            }
            catch (RuntimeException | Error ex) {
                observation.error(ex);
                throw ex;
            }
        }
        finally {
            observation.stop();
        }
    }
}
```

**Lựa chọn instrument:** nếu cùng một lời gọi được bọc **cả `Timer` và `Observation`**, cả hai có thể ghi hai meter cho cùng duration theo tên khác nhau; phải gắn nhãn rõ hoặc chọn **một hình thức** làm metric nguồn, còn tracing là bổ trợ. `Observation` tạo span khi tracing được cấu hình tương ứng, không tự bảo đảm span được export nếu không có exporter/tracer.

Mã trên không ghi ID hoặc text message trong tag. **Không** thêm `conversationId` như low-cardinality key: Spring AI phân biệt thông tin high-cardinality cho trace, và kể cả trace cũng phải được phép/ẩn danh khi chứa ID người dùng.

### 15.2. Sampling và correlation

Một kiến trúc giám sát có thể:
- Thu thập **metric tổng hợp** từ tất cả requests, ít tag.
- Lấy mẫu traces theo tỷ lệ phù hợp để debug latency; tăng sampling ngắn hạn có kiểm soát khi incident.
- Dùng `requestId` opaque/correlation ID trong log được phân quyền, không phải metric label.
- Dùng trace/span IDs để nối HTTP → Advisor → DB → model → Vector Store/tool nếu context propagation thành công.
- Không tự ghi nguyên văn prompt/completion hoặc SQL values để “đủ dữ liệu debug”.

**Giới hạn thực tế:** các provider SDK/streaming có thể chuyển thread khiến HTTP span không luôn lồng đúng như kỳ vọng. Spring AI 2.1 ghi nhận tình huống OpenAI streaming async có HTTP span không nằm dưới model span do thread context bị mất ở một ranh giới cụ thể. Nếu thấy một span “mồ côi”, đừng kết luận không có network call; xem cả native HTTP telemetry và correlation thích hợp.

## 16. Bộ chỉ số SLO, ngưỡng cảnh báo và cách điều tra

### 16.1. Ví dụ SLO theo tầng

Các giá trị dưới đây là **ví dụ minh họa**, không phải khuyến nghị chung cho mọi database/model:

| Thành phần | SLO giả định | Vì sao đo riêng? |
| --- | --- | --- |
| `repository.find` | P95 dưới **50 ms** | Đọc history không nên bị model latency che khuất. |
| `repository.save` | P95 dưới **80 ms** | Lưu message chậm ảnh hưởng cả trước và sau model. |
| `ChatMemory.add` | P95 dưới **120 ms** | Bao read, window processing và write. |
| `VectorStore query` | P95 dưới **200 ms** | RAG/semantic memory có thể là nút thắt riêng. |
| Streaming TTFT | P95 dưới **1,5 s** | Tập trung vào cảm giác phản hồi bắt đầu. |
| ChatClient sync | P95 dưới **5 s** | SLO về toàn bộ request AI. |
| Error rate memory write | Dưới **0,1%** | Mất memory có thể gây sai hội thoại lượt sau. |

Các SLO phải phù hợp workload, model/provider, số message và điều kiện tải thực tế. **P95 của `ChatMemory.add` không bằng P95(find) + P95(save)** do percentile không cộng tuyến tính; không dùng bảng như một phép phân rã toán học chính xác.

### 16.2. Alert dựa trên nhiều tín hiệu, không một chỉ số

Một cảnh báo có ích có thể kết hợp:
- P95 `repository.save` tăng liên tục trong 10 phút;
- error rate `save` vượt ngưỡng;
- DB connection pool active/idle/wait tăng hoặc lock contention bất thường;
- `ChatClient` P95 tăng cùng thời điểm, nhưng model latency ổn;
- thread pool/queue lengths tăng.

Nếu model latency tăng mà read/write ổn, kiểm tra input/output token, provider quota, network và tool rounds trước khi tối ưu database. Nếu memory latency tăng nhưng ChatClient ít thay đổi, có thể provider model vẫn chiếm ưu thế nhưng memory cần theo dõi riêng vì lỗi write có nguy cơ mất trạng thái.

### 16.3. Ma trận chẩn đoán

| Triệu chứng | Dữ liệu cần quan sát | Kết luận có thể kiểm chứng |
| --- | --- | --- |
| Lượt đầu nhanh, lượt thứ hai chậm | `find/save`, snapshot message count, cache miss | Snapshot/window hoặc repository đang lớn lên. |
| `save` chậm khi snapshot ~20 message | DB locks, serialization, transaction size | Có thể lưu nhiều row/JSON dù chỉ thêm một message. |
| Model call 3–5 giây nhưng repo dưới 30ms | `gen_ai.client.operation`, token usage | Độ trễ chủ yếu ngoài DB; cần điều tra model/provider. |
| Model P95 ổn, ChatClient P95 tăng | Memory, VectorStore, tool, queue | Một Advisor/tác vụ khác chiếm thời gian. |
| RAG bật lên khiến input tokens tăng | Vector Store topK, prompt size, token usage | Chi phí prompt tăng, có thể ảnh hưởng model latency. |
| Sync nhanh, stream bị chậm token đầu | TTFT, auth/queue, memory before stream | Phần trước first chunk chậm, không nhất thiết throughput model. |
| Streaming mất assistant memory | Terminal `cancel/error` và save timings | Hủy/ lỗi trước khi finalization, kiểm tra trạng thái lưu thực tế. |
| `SessionMemoryAdvisor` xuất hiện nhiều lần | Model rounds và tool calls | Advisor chạy mỗi model round, không phải một lần/turn. |
| Compaction async chậm nhưng HTTP nhanh | Compaction duration, backlog | Công việc nền chậm, rủi ro view cập nhật muộn. |
| `save` lỗi tăng cùng load | Pool/DB transaction, timeouts | Nguồn lưu quá tải hoặc contention. |
| Một node nhanh, node khác chậm | instance tag, JVM GC, DB routing, cache | Heterogeneous nodes, warm cache, read replica lag. |
| User báo mất lịch sử dù repo nhanh | Conversation ID, version, read consistency, eviction | Có thể là lỗi consistency chứ không phải latency. |

### 16.4. Một ví dụ phân tích sự cố

Giả định số đo **trên cùng nhóm request trong khoảng tải ổn định**:

```text
Trước:
  ChatClient P95            3.2 s
  Model operation P95       2.8 s
  repository.find P95        12 ms
  repository.save P95        25 ms

Sau:
  ChatClient P95            4.7 s
  Model operation P95       2.9 s
  repository.find P95       140 ms
  repository.save P95       580 ms
  DB pool wait P95          tăng mạnh
```

**Giả thuyết ưu tiên:** repository/database hoặc connection pool có vấn đề, nhất là write path. Nhưng **không trừ P95 4.7 − 2.9 = 1.8s rồi nói memory chiếm 1.8s**. Cần một số trace chậm thực tế để xác định memory có bao nhiêu lời gọi, có chồng lấp không, thời gian queue/provider/serialization bao nhiêu.

Hành động chẩn đoán nên theo thứ tự:
1. Xác minh số samples và tỉ lệ error/timeout.
2. Lọc cùng model, backend, endpoint, version, instance.
3. Lấy traces chậm có spans repo read/save và model.
4. Kiểm tra snapshot size, transaction/lock, pool wait, index.
5. Điều chỉnh backend hoặc cửa sổ/summary khi phù hợp.
6. Đo lại cùng workload; theo dõi chất lượng nhớ đúng, không chỉ latency.

## 17. Tính đúng đắn trước hiệu năng: ghi nhanh nhưng mất dữ liệu là thất bại

Latency thấp không đủ để đánh giá memory system. Với `MessageWindowChatMemory`, `add` thường là **read–process–saveAll**; hai instance dùng repository chung có thể đọc cùng snapshot rồi ghi đè. Một cache L1 nhanh có thể trả **history cũ** sau khi App khác cập nhật.

Vì vậy dashboard hiệu năng cần ít nhất thêm những chỉ số correctness:

| Metric hoặc kiểm tra | Điều cần phát hiện |
| --- | --- |
| `chat.memory.write_error_rate` | User/assistant message không ghi được. |
| `chat.memory.read_stale` | Node đọc version thấp hơn nguồn chuẩn, nếu backend có version. |
| `conversation.turns_inflight` | Hai lượt cùng ID chạy đồng thời khi policy yêu cầu serialize. |
| `session.append_version_conflict` | `appendEvents(expectedVersion)` thất bại do cạnh tranh hợp lệ. |
| `session.compaction_conflict` | Compaction bị từ chối/điều chỉnh khi log đã thay đổi. |
| `conversation.deleted_write_attempt` | Worker cũ cố ghi lại conversation đã xóa. |
| `cache.hit_rate` cùng `cache.stale_detected` | Cache nhanh nhưng trả dữ liệu lỗi thời. |
| `memory.snapshot_size` | Cửa sổ quá lớn hoặc bị lưu nhầm tài liệu retrieval. |

Các meter ở bảng trên là **đề xuất của ứng dụng**, không phải tên chuẩn tự có của Spring AI. Khi chưa có version/last-write timestamp đáng tin từ backend, **không bịa ra stale metric chính xác** chỉ dựa trên việc có cache hit.

### 17.1. Timeout và kết quả ghi không rõ

Một `repository.saveAll` có thể đã commit nhưng driver trả timeout khi xác nhận, hoặc có thể thực sự chưa commit. Timer chỉ thấy operation **lỗi và kéo dài**, không thể kết luận trạng thái cuối của database. Cần reconciliation/idempotency ở tầng ứng dụng và kiểm tra history theo requestId; không retry ngây thơ bằng cách append thêm message mới nếu thao tác là replace snapshot.

### 17.2. Bảo mật của memory telemetry

- **Không đưa raw `conversationId` hoặc `userId` vào label metrics**. Dùng tên backend, operation, outcome, model/instance đã được chuẩn hóa.
- **Không ghi prompt, assistant response, RAG documents hoặc tool parameters** vào span/log thường trực; mặc định Spring AI tắt các tùy chọn log nội dung vì rủi ro riêng tư.
- Không để metrics/traces bypass authorization. Người dùng B không được thấy dấu vết của conversation A.
- Nếu cần phân tích một conversation riêng, dùng ID đã băm/opaque correlation ID trong hệ thống trace có phân quyền, tránh hash đơn giản có thể bị brute-force nếu ID có tập nhỏ.
- Hạn lưu traces/logs phải phù hợp retention của conversation và nghĩa vụ xóa dữ liệu; một cuộc hội thoại bị xóa không có nghĩa mọi trace tự biến mất.
- Chỉ ghi metadata tổng hợp cần thiết; không đưa nguyên exception message có dữ liệu SQL/PII vào tags.
- Cân nhắc data residency và exporter của observability; OpenTelemetry traces có thể đi tới một dịch vụ ngoài tổ chức.

## 18. Bài tập thực hành

### Bài tập A — Phân biệt các khoảng thời gian

Trong một request, `ChatMemory.add` mất 25ms, gồm `find` 8ms, xử lý window 2ms và `save` 15ms. `ChatModel` mất 2.300ms.

**Tiêu chí đạt:** giải thích không thể cộng 25+8+15 để tìm total; phần 8 và 15 đã nằm trong 25, còn `T_client` cần tính các stage khác.

### Bài tập B — Viết decorator repository

Tạo `TimedChatMemoryRepository` bọc `InMemoryChatMemoryRepository`, thực hiện `find/save/delete/list` và quan sát `Timer.count()` cho từng operation. Thêm case backend ném `IllegalStateException`.

**Tiêu chí đạt:** sample success/error đều được ghi, exception được ném lại và không log nội dung message.

### Bài tập C — Test bằng đồng hồ giả

Dùng `MockClock` để mô phỏng `find=7ms` và `save=13ms`; chạy test ở mục 9, không dùng `Thread.sleep`.

**Tiêu chí đạt:** `find` count=1, total=7ms; `save` count=1, total=13ms. Không cần provider thật.

### Bài tập D — Đo tầng ChatMemory

Dùng `TimedChatMemory` bọc `MessageWindowChatMemory`, và repository có Timer bên trong. Gửi ba lượt bằng cùng một conversation ID.

**Tiêu chí đạt:** phân biệt số `ChatMemory.add/get` với số repository `find/save`, không giả định chúng bằng nhau.

### Bài tập E — Prometheus P95

Bật `publishPercentileHistogram()` và chạy đủ số request thử nghiệm. Dùng `histogram_quantile(0.95, sum by (le,operation)(rate(..._bucket[5m])))`.

**Tiêu chí đạt:** đọc đúng seconds và hiểu P95 là ước lượng bucket, không phải trung bình hoặc maximum.

### Bài tập F — Tách model và memory

Trong fake/integration test, cố định model delay rồi tăng database save delay. Quan sát `app.chat.memory.repository.operation` và `gen_ai.client.operation`.

**Tiêu chí đạt:** biết model không chậm hơn nhưng ChatClient end-to-end có thể tăng; không quy toàn bộ cho LLM.

### Bài tập G — Streaming TTFT

Dùng `StreamingLatencyService` và hai trường hợp: stream hoàn tất bình thường, stream bị hủy trước chunk đầu. Quan sát `ttft` và `total{terminal=...}`.

**Tiêu chí đạt:** phân biệt không có sample TTFT với TTFT=0; đo từ subscribe, không từ lúc chỉ tạo Flux.

### Bài tập H — Tool loop

Cho một `ChatClient` với tool calling thực hiện hai model rounds; bật RAG Advisor và trace số model/vector operations.

**Tiêu chí đạt:** biết một ChatClient call có thể tạo nhiều model operations và nhiều retrieval, không suy count=1.

### Bài tập I — Session Memory

Dùng `SessionAdvisors` và instrument `SessionService.getActiveMessages`, `SessionRepository.appendEvent/appendEvents` hoặc service wrapper tương đương. Bật compaction async.

**Tiêu chí đạt:** đo được read/write của session, biết compaction có thể diễn ra sau response và tốn model quota riêng.

### Bài tập J — Quyền riêng tư

Lập bảng những field được phép làm metric tag, trace attribute và dữ liệu không được lưu. Bật/tắt các property log prompt/completion trên môi trường test chứa dữ liệu giả.

**Tiêu chí đạt:** không tạo label per-conversation/user, không public `/actuator/prometheus` và biết các raw contents nhạy cảm.

### Bài tập K — Chẩn đoán với snapshot lớn

Tạo 5, 20, 100 message (chỉ ở môi trường thử nghiệm có kiểm soát), đo `saveAll`, `find` và message count; so sánh JDBC và cache nếu có.

**Tiêu chí đạt:** xác định xu hướng độ trễ theo snapshot size nhưng không diễn giải số message thành token count chính xác.

### Bài tập L — Đánh giá correctness cùng latency

Mô phỏng hai request cùng conversation chạy trên hai instance và đo `saveAll` mỗi instance; kiểm tra dữ liệu sau đó có đủ message không.

**Tiêu chí đạt:** nhận ra cả hai write nhanh và thành công vẫn có thể bị **lost update**; cần serial processing/CAS ngoài instrumentation.

## 19. Checklist triển khai production

1. Chốt **mục tiêu đo**: độ trễ load history, save USER/ASSISTANT, tổng ChatClient, model operation, Vector Store, stream TTFT và session compaction.
2. Gắn **timer ở ranh giới thật**: repository read/write và ChatMemory get/add; không chỉ dùng inclusive Advisor spans.
3. Đặt **tên metric, đơn vị, tags có tập giá trị hữu hạn**. Không dùng conversation/user/request IDs làm labels.
4. Thu thập cả **success và error**, cũng như canceled/in-flight operations.
5. Bật Actuator/Prometheus trong phạm vi **có kiểm soát truy cập**; không bật prompt/completion logging theo mặc định.
6. Dùng **histogram** nếu cần P95 có thể tổng hợp qua nhiều instances; kiểm soát bucket range, cardinality và chi phí registry.
7. **Không cộng/trừ các P95** từ nhiều meter để tạo “memory-only P95” hoặc “self-time P95”.
8. Theo dõi **model call count**, token input/output, tool rounds, vector operations và cache hit/miss để giải thích biến động.
9. Với streaming, đo từ **subscription**, báo TTFT, total, complete/error/cancel; không xem `Flux` chưa subscribe là request đã chạy.
10. Với Session Memory 2.1, đo `SessionService`/`SessionRepository` và **compaction async** riêng, không dùng `ChatMemoryRepository` cũ.
11. Tự động hóa test `MockClock` và integration workload; so sánh trước/sau trong điều kiện tải tương đương.
12. Theo dõi cả **correctness, quyền riêng tư, retention và chi phí token**, không tối ưu latency bằng cách chấp nhận mất message.

## 20. Ghi nhớ trọng tâm

1. **`ChatClient` latency không phải model latency**, còn `Advisor duration` thường là **inclusive**, chứa cả những Advisor/model bên trong.
2. Muốn biết **độ trễ đọc/ghi memory**, đo trực tiếp tại `ChatMemoryRepository.findByConversationId` và `saveAll`; muốn biết thêm window processing, đo `ChatMemory.get/add`.
3. **Không tính trùng:** `ChatMemory.add` đã bao các thao tác repository bên trong; `VectorStore.query` có thể bao embedding; một ChatClient call có thể có nhiều model rounds.
4. Spring AI 2.1 có observability cho `ChatClient`, Advisor, model, tool và Vector Store; **memory repository latency cần custom instrumentation** ở ranh giới cụ thể.
5. Dùng **Micrometer Timer/Observation** với tags hữu hạn; Prometheus trung bình từ `_sum/_count`, còn P95/P99 cần histogram `_bucket`.
6. Với streaming, **TTFT** tính từ subscribe tới chunk đầu; tổng stream duration, model latency và thời gian ghi assistant phải xem **riêng**.
7. Với **Session Memory 2.1**, đo active-view read, event append, version check và compaction; event log/active view khác ChatMemoryRepository snapshot.
8. **Một hệ memory nhanh nhưng ghi mất dữ liệu hoặc rò conversation của tenant khác là không đạt.** Luôn đi cùng kiểm tra consistency, quyền truy cập, retention và an toàn telemetry.

### Tài liệu tham khảo chính thức

- [Spring AI 2.1 — Observability](https://docs.spring.io/spring-ai/reference/observability/): observation `spring.ai.chat.client`, `spring.ai.advisor`, `gen_ai.client.operation`, `db.vector.client.operation` và các Prometheus series.
- [Spring AI 2.1 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `MessageWindowChatMemory`, `MessageChatMemoryAdvisor`, conversation ID và trạng thái deprecated.
- [Spring AI 2.1 — ChatMemoryRepository Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html): các phương thức `find`, `saveAll`, `delete`, `list`; `saveAll` thay thế snapshot.
- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): vị trí mặc định của Memory Advisor, ToolCallingAdvisor và các model/tool rounds.
- [Spring AI 2.1 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event log và active view.
- [Spring AI 2.1 — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionTurnAdvisor`, `SessionMemoryAdvisor`, scheduler, streaming và compaction async.
- [Spring AI 2.1 — Session Extension Points](https://docs.spring.io/spring-ai/reference/api/session/extending.html): `SessionServiceDecorator`, version-checked writes và cách đặt custom Advisor.
- [Spring AI 2.1 — JDBC Session Repository](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html): bảng session/events, index, append-only log và active view query.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): `MeterRegistry`, `/actuator/metrics`, `/actuator/prometheus`, percentile/histogram, metric naming.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): `Timer`, `Timer.Sample` và đo duration.
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): histogram buckets, P95/P99 và tổng hợp percentile.
- [Micrometer Observation](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): `ObservationRegistry`, scope, metric và tracing.







