# Số đo (metrics) và dấu vết (trace) của Advisor trong Spring AI

Một chatbot có thể **trả lời đúng nhưng chậm**, có thể **nhớ được lịch sử nhưng tốn nhiều token**, hoặc **truy xuất bộ nhớ ngữ nghĩa thành công nhưng bộ lọc quyền sai**. Nếu chỉ xem text trả về từ `ChatClient`, ta rất khó biết thời gian đã được dùng ở đâu: đọc `ChatMemoryRepository`, thực thi `MessageChatMemoryAdvisor`, gọi `VectorStore`, gọi công cụ hay đợi `ChatModel`.

Spring AI hỗ trợ **observability** dựa trên **Micrometer Observation**, tạo **metrics** (số đo tổng hợp) và **distributed traces** (dấu vết của một request qua nhiều thành phần). Bài học thuộc chương **Hiệu năng và giám sát** của module **SPRING_AI_MEMORY_ADVISORS**. Nội dung tập trung vào các Advisor gắn với `ChatClient`, kết hợp bộ nhớ hội thoại, RAG, công cụ và streaming; đồng thời kiểm soát thông tin nhạy cảm, chi phí và tính nhất quán.

Sau bài học, bạn có thể:

- Phân biệt **metric**, **trace/span**, **log** và **usage** của provider.
- Nhận diện các observation `spring.ai.chat.client`, `spring.ai.advisor`, `gen_ai.client.operation`, `db.vector.client.operation` và `spring.ai.tool`.
- Đọc đúng **thời gian bao trùm (inclusive duration)** của một Advisor, không nhầm với thời gian tự xử lý của chính nó.
- Bật Spring Boot Actuator, Prometheus và tracing; đọc các metric timer, lỗi, token và số lời gọi đang hoạt động.
- Tạo metric tùy chỉnh cho `ChatMemory.get/add/clear` và **time-to-first-token** mà không ghi nội dung hội thoại.
- Thiết kế dashboard/SLO, điều tra sự cố chậm, token tăng, tool loop và truy xuất vector bất thường.
- Hiểu giới hạn của sampling, trace propagation, streaming cancellation, high-cardinality tags và quyền riêng tư.

> **Phạm vi phiên bản:** tên observation và các thuộc tính trong bài đối chiếu với tài liệu chính thức Spring AI **2.1.0**. Phần ví dụ về tên chuỗi Prometheus được kiểm tra thêm qua **Metrics Reference 2.1-SNAPSHOT**; đó là tài liệu phát triển, nên khi triển khai hãy đọc đầu ra thật từ `/actuator/prometheus` của phiên bản đang chạy. Spring AI 2.1.0 đánh dấu `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` là *deprecated*, định hướng chuyển sang **Session Memory**; `VectorStoreChatMemoryAdvisor` không thuộc nhóm deprecated. Bài vẫn trình bày cả hai kiểu vì nhiều ứng dụng đang chuyển đổi.

## 1. Bốn tín hiệu quan sát và câu hỏi chúng trả lời

| Tín hiệu | Nó cung cấp gì? | Ví dụ câu hỏi | Giới hạn |
| --- | --- | --- | --- |
| **Metrics** | Các đại lượng tổng hợp theo thời gian: số lời gọi, latency, lỗi, token, concurrency. | “P95 latency của ChatClient trong 5 phút qua tăng bao nhiêu?” | Không tái hiện đầy đủ một request cụ thể. |
| **Trace** | Quan hệ cha–con giữa các **span/observation** của một request hoặc một chuỗi xử lý. | “Lượt chat này chậm vì Advisor, vector query, tool hay model?” | Có thể bị sampling; một số span không nối đúng nếu mất context. |
| **Log** | Sự kiện có thông điệp theo thời gian, thường gắn trace ID để tra cứu. | “Repository trả lỗi timeout lúc nào?” | Có thể gây rò PII, prompt hoặc secret; không dùng làm bản sao transcript tùy tiện. |
| **Usage metadata** | Token/chi tiết tiêu thụ mà model provider báo, thông qua `ChatResponse` hoặc telemetry. | “Request dùng bao nhiêu input/output tokens?” | Không phải provider nào cũng cung cấp đầy đủ; có thể là tổng qua nhiều model calls. |

**Metrics không phải trace**, **trace không phải transcript**, và **token của provider không phải số token do client ước lượng**. Một dashboard vận hành tốt kết hợp các tín hiệu nhưng vẫn biết chúng khác nhau ở phạm vi và độ tin cậy.

### Ví dụ cùng một request

Một câu hỏi có thể kích hoạt `MessageChatMemoryAdvisor`, `QuestionAnswerAdvisor`, `ToolCallingAdvisor` và `ChatModel`:

```text
POST /api/chat
  -> ChatClient
     -> MessageChatMemoryAdvisor: đọc history, thêm prompt
     -> QuestionAnswerAdvisor: vector similarity search
     -> ToolCallingAdvisor: có thể gọi công cụ
     -> ChatModel: model call #1
        -> tool execution
        -> ChatModel: model call #2
     -> memory lưu assistant

Metrics: tổng số request, latency, token, lỗi theo thành phần
Trace: đường đi từng span của request này
Log: lỗi/trạng thái hệ thống đã loại bỏ thông tin nhạy cảm
Usage: số token provider tính cho từng model call / tổng có sẵn
```

Chỉ báo “ChatClient mất 2,4 giây” không cho biết toàn bộ 2,4 giây do model; cần nhìn các span con và số lần gọi công cụ.

## 2. Observation và span: mô hình nền tảng của Spring AI

Spring AI dựa vào hệ sinh thái Micrometer:

- **Observation** mô tả một thao tác đang được quan sát, mang tên và các key/value. Với cấu hình thích hợp, nó được ghi thành metric và span.
- **MeterRegistry** lưu/đẩy metrics cho Prometheus hoặc backend khác.
- **ObservationRegistry** quản lý cơ chế quan sát. Trong ứng dụng Spring Boot đã cấu hình Micrometer, Spring AI sử dụng registry được cung cấp qua auto-configuration.
- **Tracer** tạo và liên kết span; exporter (OTLP, Zipkin...) đưa trace đến backend.
- **Trace ID** liên hệ các span thuộc cùng một hành trình; **span ID** chỉ một thao tác. Chúng không phải `conversationId` hay `requestId` nghiệp vụ.

```mermaid
flowchart TD
    HTTP["HTTP server observation"] --> CC["spring.ai.chat.client"]
    CC --> A1["spring.ai.advisor — memory"]
    A1 --> A2["spring.ai.advisor — RAG"]
    A2 --> TC["spring.ai.advisor — tool orchestration"]
    TC --> LLM["gen_ai.client.operation — model call"]
    A2 --> VS["db.vector.client.operation — query"]
    TC --> TOOL["spring.ai.tool — tool execution"]
    LLM --> T["gen_ai.client.token.usage — tokens"]
    TOOL --> LLM2["gen_ai.client.operation — next model call"]
```

Đây là **trace lý tưởng minh họa**, không phải cam kết mọi request luôn có đúng cấu trúc này. Số thứ tự và mức lồng nhau phụ thuộc `getOrder()` của Advisor, phiên bản, tool loop, streaming và backend nào được instrument. Một số bước có thể không tạo span nếu không có tracing handler hoặc bị sampling.

### Low cardinality và high cardinality

Spring AI phân biệt:

- **Low-cardinality keys**: số giá trị có giới hạn (tên Advisor, model, loại operation...). Chúng được đưa vào **metrics và traces**.
- **High-cardinality keys**: có thể có rất nhiều giá trị (conversation ID, danh sách Advisor, order...). Theo tài liệu Spring AI, chúng được đưa vào **traces**, không đưa vào metrics mặc định.

| Key mẫu | Loại | Lưu ý |
| --- | --- | --- |
| `spring.ai.advisor.name` | Low | Phân nhóm latency theo tên Advisor. |
| `spring.ai.kind` | Low | Ví dụ `advisor`, `chat_client`, `vector_store`. |
| `gen_ai.request.model` | Low ở ChatModel | Model được gọi, cần kiểm soát số lượng model labels. |
| `spring.ai.chat.client.conversation.id` | High | Có thể là thông tin cá nhân/liên kết người dùng; không biến thành tag Prometheus. |
| `spring.ai.chat.client.advisors` | High | Danh sách Advisor cấu hình cho request. |
| `spring.ai.advisor.order` | High | Xem thứ tự thực tế khi debug chain. |

**High cardinality không có nghĩa an toàn để xuất ra ngoài.** Trace ID hoặc conversation ID trong spans vẫn cần chính sách quyền truy cập, retention, sampling và redaction. Không thêm `userId`, nguyên văn câu hỏi hoặc document ID làm label của timer/counter.

## 3. Năm observation quan trọng nhất đối với ChatClient + Advisor

Tài liệu Spring AI 2.1 mô tả các tên observation sau:

| Observation name | Khi tạo | Cần nhìn gì? |
| --- | --- | --- |
| `spring.ai.chat.client` | Khi `ChatClient.call()` hoặc `stream()` được thực thi. | End-to-end latency trong ChatClient, mode streaming, lỗi. |
| `spring.ai.advisor` | Khi từng Advisor trong chain chạy. | Advisor name, order, khoảng thời gian bao trùm chain phía trong. |
| `gen_ai.client.operation` | Khi `ChatModel.call/stream` (và một số model operation khác) chạy. | Latency model, provider, model name, token usage. |
| `spring.ai.tool` | Khi một tool được thực thi trong vòng gọi công cụ. | Tên tool, latency, exception. |
| `db.vector.client.operation` | Khi `VectorStore` thực hiện query/add/upsert/delete theo implementation. | Backend vector, loại thao tác, độ trễ truy vấn/ghi. |

**Không phải mỗi phương thức repository đều tự có một observation chuẩn.** Đặc biệt, đừng giả định mọi backend `ChatMemoryRepository.get/saveAll` hoặc JDBC/Redis client đều xuất trực tiếp metric `spring.ai.chat.memory.get`. Nếu không có metric chi tiết cho storage, hãy quan sát backend JDBC/Redis riêng hoặc đo bằng Observation tùy chỉnh ở tầng service/repository.

### Nhớ điểm quan trọng: Advisor latency là inclusive

Một observation `spring.ai.advisor` đo **cả thời gian xử lý của Advisor và các Advisor phía sau nó**. Giả sử:

```text
A = Memory Advisor — 1.80 s (gồm RAG + Model)
  B = RAG Advisor — 1.55 s (gồm Model)
    C = Model call — 1.20 s
```

Không được nói “Memory Advisor tự tốn 1,80 giây, RAG tự tốn 1,55 giây, model tốn 1,20 giây” rồi cộng thành 4,55 giây. Đó là **đếm trùng thời gian lồng nhau**.

Trong ví dụ lý tưởng không có nhánh song song, có thể phỏng đoán chênh lệch inclusive để tìm nơi cần kiểm tra, nhưng **không dùng phép trừ đơn giản làm metric self-time chuẩn** khi có tool calls lặp, chạy song song, cancellation, RAG nhiều truy vấn hoặc các span không lồng hoàn toàn.

Nếu muốn biết “chỉ thao tác đọc ChatMemory mất bao lâu”, hãy tạo **observation trực tiếp quanh lời gọi `memory.get`**, tách khỏi toàn bộ khoảng thời gian memory Advisor bao bọc.

## 4. Cấu hình Spring Boot Actuator và Prometheus

Spring AI có instrumentation, nhưng để sử dụng metrics cần hạ tầng thu thập. Với ứng dụng Spring Boot dùng BOM tương thích, ví dụ Gradle (Groovy DSL):

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'

    // Micrometer registry xuất Prometheus scrape:
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'

    // Các starter ChatModel / VectorStore / Session Memory
    // đã được chọn và quản lý bởi BOM dự án.
}
```

Không hardcode version tùy ý cho starter Micrometer khác với Spring Boot BOM. Spring AI/BOM, Spring Boot và backend cụ thể phải **đúng ma trận tương thích**.

Cấu hình thử nghiệm:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,prometheus"

  metrics:
    tags:
      application: spring-ai-memory-lab

  tracing:
    sampling:
      probability: 0.10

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
        include-error-logging: false
    tools:
      observations:
        include-content: false
    vectorstore:
      observations:
        log-query-response: false
```

Chính sách trong đoạn YAML cố ý giữ **prompt/completion/tool content/vector results không xuất ra telemetry**. Một số thuộc tính chỉ có hiệu lực khi tương ứng có component observation được hỗ trợ; kiểm tra version và cấu hình cuối ở runtime.

Khi ứng dụng chạy trong môi trường lab:

```text
GET http://localhost:8080/actuator/health
GET http://localhost:8080/actuator/metrics
GET http://localhost:8080/actuator/metrics/spring.ai.advisor
GET http://localhost:8080/actuator/prometheus
```

Nếu chưa có lời gọi `ChatClient`, có thể chưa thấy tên meter liên quan: nhiều timer chỉ được đăng ký sau lần đầu ghi dữ liệu. Với Spring Boot, endpoint Prometheus **không tự được expose qua HTTP** nếu chưa cấu hình. Hãy bảo vệ management endpoint bằng network/Spring Security và chỉ cho phép monitoring system truy cập.

### Chọn thư viện tracing theo dòng Spring Boot

Spring Boot tích hợp **Micrometer Tracing** và có các cách exporter khác nhau tùy major version:

- **Spring Boot 4.x**: tài liệu hiện hành hỗ trợ `org.springframework.boot:spring-boot-starter-opentelemetry` cho OTLP hoặc `spring-boot-starter-zipkin` cho Zipkin/Brave. Cấu hình endpoint exporter theo nhóm thuộc tính tương ứng.
- **Spring Boot 3.x**: thông thường dùng `io.micrometer:micrometer-tracing-bridge-otel` kèm `io.opentelemetry:opentelemetry-exporter-otlp`, hoặc bridge Brave + reporter Zipkin. Cách cấu hình endpoint có thể khác Boot 4.
- **Ứng dụng không dùng Boot**: cần chủ động tạo `ObservationRegistry`, handler, `MeterRegistry`/Tracer và truyền registry vào các component được hỗ trợ.

Không trộn nguyên một ví dụ dependency/config của Boot 4 vào dự án Boot 3. Hãy kiểm tra trang tracing **đúng phiên bản Spring Boot** và dependency tree thực tế.

## 5. Metrics timer: count, sum, max, active

Micrometer Timer cung cấp số lần thực hiện và phân bố thời gian. Spring AI dùng tên observation có dấu chấm; ở **Prometheus**, tên được đổi dấu chấm thành gạch dưới và thêm hậu tố.

Ví dụ trong tài liệu Metrics Reference 2.1-SNAPSHOT:

| Observation | Prometheus series điển hình | Diễn giải |
| --- | --- | --- |
| `spring.ai.chat.client` | `spring_ai_chat_client_seconds_count`, `_sum`, `_max` | Số `ChatClient` operations hoàn tất và tổng thời gian. |
| `spring.ai.advisor` | `spring_ai_advisor_seconds_count`, `_sum`, `_max` | Thời gian bao trùm mỗi Advisor. |
| `gen_ai.client.operation` | `gen_ai_client_operation_seconds_count`, `_sum`, `_max` | Thời gian model operations. |
| `spring.ai.tool` | `spring_ai_tool_seconds_count`, `_sum`, `_max` | Thời gian thực thi tool. |
| `db.vector.client.operation` | `db_vector_client_operation_seconds_count`, `_sum`, `_max` | Thời gian thao tác với Vector Store. |
| `*.active` | Ví dụ `gen_ai_client_operation_active_seconds_count` | Số operation đang hoạt động theo cách registry export. |

**Đơn vị timer là giây** trong Prometheus. Một series `_seconds_count` có thể dùng để tính số lần hoàn tất, nhưng không phải toàn bộ request đang xử lý.

Không mặc định rằng `_max` là cực đại của toàn bộ lịch sử; cách lưu max phụ thuộc registry và cửa sổ đo. Các tên `active` cũng thay đổi ở một số nhánh Spring AI/registry; hãy nhìn trực tiếp dữ liệu `/actuator/prometheus` và version trước khi viết alert.

### Tính latency trung bình

Với PromQL:

```promql
sum(rate(spring_ai_chat_client_seconds_sum[5m]))
/
clamp_min(
  sum(rate(spring_ai_chat_client_seconds_count[5m])),
  1e-9
)
```

Đây là **average latency của những operation hoàn tất trong khoảng 5 phút**, không phải p95. Nếu cần phân nhóm theo streaming mode:

```promql
sum by (spring_ai_chat_client_stream) (
  rate(spring_ai_chat_client_seconds_sum[5m])
)
/
clamp_min(
  sum by (spring_ai_chat_client_stream) (
    rate(spring_ai_chat_client_seconds_count[5m])
  ),
  1e-9
)
```

Các label cụ thể tùy exporter/phiên bản; nếu series không có `spring_ai_chat_client_stream`, trước tiên kiểm tra tag xuất ra thay vì tự tạo tên khác.

## 6. Đo p95/p99: cần histogram, không lấy average thay thế

Tính chất độ trễ của LLM thường có **đuôi dài**. Hai hệ thống có cùng latency trung bình 1,5 giây có thể có trải nghiệm rất khác nếu một hệ thống p95 lên đến 12 giây.

Prometheus `histogram_quantile` cần series `_bucket`. Micrometer/Spring Boot **không nhất thiết bật histogram buckets mặc định cho mọi timer**. Trong lab có thể bật:

```properties
management.metrics.distribution.percentiles-histogram.gen_ai.client.operation=true
management.metrics.distribution.percentiles-histogram.spring.ai.chat.client=true
management.metrics.distribution.percentiles-histogram.spring.ai.advisor=true
```

Sau đó tra `/actuator/prometheus` để xác nhận có `_bucket{le="..."}`.

Ví dụ p95 theo model provider:

```promql
histogram_quantile(
  0.95,
  sum by (le, gen_ai_system) (
    rate(gen_ai_client_operation_seconds_bucket{
      gen_ai_operation_name="chat"
    }[5m])
  )
)
```

Với Advisor:

```promql
histogram_quantile(
  0.95,
  sum by (le, spring_ai_advisor_name) (
    rate(spring_ai_advisor_seconds_bucket[5m])
  )
)
```

**P95 Advisor vẫn là inclusive duration.** Muốn so sánh hiệu năng bản thân phần memory load, hãy đo thêm một timer `app.ai.memory.get` độc lập. Khi tăng số buckets, số lượng chuỗi thời gian và chi phí storage cũng tăng; đừng bật hàng trăm buckets cho hàng nghìn labels.

## 7. Đọc một distributed trace thực tế

Giả sử người dùng hỏi: “Trong lượt trước tôi chọn lưu bộ nhớ bằng gì? Hãy so với tài liệu triển khai của công ty.”

Một trace có thể gồm:

```text
traceId = a1b2...                 (minh họa)
HTTP POST /api/chat                2.70 s
└─ spring.ai.chat.client           2.58 s
   └─ spring.ai.advisor: Memory    2.55 s   inclusive
      └─ spring.ai.advisor: RAG    2.35 s   inclusive
         ├─ db.vector.client.operation query    0.18 s
         └─ gen_ai.client.operation chat         2.02 s
            └─ spring.ai.tool execute_tool      0.12 s
```

Không phải trace thực nào cũng có đúng cấu trúc này; nếu tool call yêu cầu một model call khác, có thể xuất hiện **nhiều** `gen_ai.client.operation`, và các span HTTP của provider có thể không là con như sơ đồ dự đoán.

Một quy trình điều tra:

1. Tìm trace theo thời gian/HTTP route/trace ID đã được cấp quyền.
2. Xem `spring.ai.chat.client` để đo toàn bộ thời gian trong client.
3. Xem số lượng và order `spring.ai.advisor`; xác nhận có memory/RAG Advisor đúng cấu hình.
4. Xem `db.vector.client.operation`: có bao nhiêu query, query chậm không, backend nào?
5. Xem `gen_ai.client.operation`: bao nhiêu model calls, latency và model name.
6. Xem `spring.ai.tool`: công cụ nào chạy, có nhiều vòng tool bất thường không?
7. Nếu mọi span con nhanh mà Advisor còn dư thời gian, kiểm tra thao tác DB ở `ChatMemoryRepository` chưa instrument, compaction, serialization hoặc scheduling.
8. Kiểm tra error/cancellation, sampling và propagations trước khi kết luận “span bị mất” có nghĩa operation không chạy.

### Cảnh báo đặc biệt về OpenAI streaming

Tài liệu Spring AI 2.1.0 ghi nhận một hạn chế cụ thể: với **OpenAI streaming**, observation ở lớp HTTP (`okhttp.requests`) có thể được ghi nhưng **không được gắn làm child của span model** do thread/context switching trong SDK; dù `traceparent` vẫn có thể được truyền ra ngoài.

Vì vậy một HTTP span đứng riêng lẻ trong trace UI **không nhất thiết** chứng minh request đã thiếu ChatModel instrumentation. Đối chiếu model provider, streaming mode và version; ưu tiên kiểm chứng bằng số model operations, log correlation và tài liệu của backend trước khi sửa hệ thống tracing.

## 8. Quan sát Advisor khác với quan sát riêng thao tác memory

`MessageChatMemoryAdvisor` có các việc như lấy message cũ, ghép prompt và lưu user/assistant. `VectorStoreChatMemoryAdvisor` còn phải dùng embedding và vector query; `SessionAdvisors` trong 2.1 có event reads/writes/compaction.

Spring AI tạo `spring.ai.advisor` để bao phủ hoạt động Advisor nhưng **không hứa tạo sẵn một metric cho mọi lần `ChatMemory.get`, `add` hoặc `clear`**. Nếu performance issue cần tách riêng storage, có thể instrument ở tầng service hoặc decorator repository:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;

public final class ObservedMemoryReader {

    private final ChatMemory memory;
    private final ObservationRegistry observations;

    public ObservedMemoryReader(ChatMemory memory,
                                ObservationRegistry observations) {
        this.memory = memory;
        this.observations = observations;
    }

    public List<Message> getForAuthorizedConversation(String conversationId) {

        // Caller phải xác nhận owner/tenant trước khi gọi method này.
        Observation observation =
                Observation.createNotStarted("app.ai.memory.get", observations)
                        .lowCardinalityKeyValue("backend", "jdbc")
                        .lowCardinalityKeyValue("operation", "get")
                        .start();

        try (Observation.Scope scope = observation.openScope()) {
            return memory.get(conversationId);
        }
        catch (RuntimeException failure) {
            observation.error(failure);
            throw failure;
        }
        finally {
            observation.stop();
        }
    }
}
```

**Đây là class do ứng dụng tự tạo**, không phải API `ObservedMemoryReader` của Spring AI. Nhãn `backend=jdbc` là giả định ví dụ, phải dựa vào implementation thật. Không thêm `conversationId` làm `lowCardinalityKeyValue`: một user có thể tạo hàng nghìn ID, gây **cardinality explosion** ở Prometheus.

**Giới hạn scope:** helper chỉ ghi nhận những lần `get` **đi qua nó**. Nếu `MessageChatMemoryAdvisor` đang giữ một bean `ChatMemory` khác và tự gọi `get` trực tiếp, metrics trên helper sẽ **không bao gồm** các lần đọc bên trong Advisor. Muốn instrument toàn bộ, dùng một **decorator `ChatMemory`/`ChatMemoryRepository`** dùng chung ở điểm được Advisor inject, hoặc instrumentation ngay tại datasource/backend có quyền truy cập phù hợp.

### Tự tạo span quá nhiều có thể làm hại hiệu năng

Một Advisor có thể truy xuất 10 document và ghi 20 entry. Nếu mở 30 span nhỏ cho mỗi message, chi phí telemetry và độ phức tạp trace tăng. Chỉ tạo span ở **ranh giới có ý nghĩa vận hành**: `memory.load`, `memory.save`, `rag.search`, `session.compact`; dùng count/size metric tổng hợp cho các item thay vì span từng token hay từng chunk.

## 9. Phân biệt self-time của Advisor và storage latency

Một lớp quan sát hữu ích là tách các thao tác cụ thể:

```mermaid
flowchart LR
    A["spring.ai.advisor: Message memory (inclusive)"] --> B["app.ai.memory.get (custom)"]
    A --> C["prompt assembly"]
    A --> D["inner advisor / ChatModel"]
    A --> E["app.ai.memory.add (custom)"]
    X["spring.ai.advisor: semantic memory"] --> V["db.vector.client.operation"]
    X --> EM["gen_ai.client.operation: embedding"]
    X --> XM["ChatModel + other advisors"]
```

Phân tích:

- Nếu `spring_ai_advisor` tăng nhưng `app_ai_memory_get` ổn định và `gen_ai_client_operation` tăng: nghi vấn nằm ở model/provider, không chỉ ở memory.
- Nếu `app_ai_memory_get` tăng còn model latency ổn: nghi backend JDBC/Redis/NoSQL, khóa, pool hoặc query.
- Nếu `db_vector_client_operation{db_operation_name="query"}` tăng: nghi vector index, metadata filter, vector DB hoặc lưu lượng query.
- Nếu số lần `gen_ai_client_operation` tăng **nhiều hơn số HTTP requests**: kiểm tra tool loop, retry, multiple subscribers hoặc fallback gọi model nhiều lần.
- Nếu `app_ai_memory_add` tăng sau streaming nhưng user thấy lỗi: kiểm tra persistence state riêng; metric duration không phải bằng chứng user đã nhận đủ response.

Đừng suy ra “memory lag” chỉ bằng cách lấy `Advisor elapsed - model elapsed` rồi gọi phần dư là database time: các bước khác, model calls lặp và thực thi song song có thể khiến phép trừ vô nghĩa.

## 10. Metrics token và chi phí mô hình

Spring AI quan sát `ChatModel`, kèm metric `gen_ai.client.token.usage` khi provider có usage. Trong Prometheus, counter điển hình là:

```text
gen_ai_client_token_usage_total{
  gen_ai_token_type="input" | "output" | "total",
  gen_ai_request_model="...",
  gen_ai_system="..."
}
```

**Không được cộng cả `input`, `output` và `total`**, vì `total` đã bao gồm input/output. Chọn một trong hai cách: sum `total` **hoặc** sum `input` + `output`. Không phải mọi provider trả usage cho mọi kiểu call/stream. Nếu một request không có usage, **đừng tự ghi bằng 0 rồi kết luận không tốn token**.

PromQL token/giây theo model:

```promql
sum by (gen_ai_request_model, gen_ai_token_type) (
  rate(gen_ai_client_token_usage_total{
    gen_ai_token_type!="total"
  }[5m])
)
```

Token mỗi phút (để thấy tốc độ tiêu thụ):

```promql
sum by (gen_ai_request_model, gen_ai_token_type) (
  rate(gen_ai_client_token_usage_total{
    gen_ai_token_type!="total"
  }[5m])
) * 60
```

Với tính phí, cần biết giá theo model, loại input/output, cached tokens, embedding model và nơi provider thu phí. **Token count không tự bằng tiền**. Bộ nhớ dài có thể tăng input tokens qua `MessageChatMemoryAdvisor`; RAG và semantic memory tăng số đoạn text gửi model và có thể phát sinh embedding/vector search chi phí riêng.

### Đọc usage qua Java

```java
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.metadata.Usage;

ChatResponse response = chatClient.prompt()
        .user("Giải thích MessageWindowChatMemory.")
        .call()
        .chatResponse();

if (response != null && response.getMetadata() != null) {
    Usage usage = response.getMetadata().getUsage();
    if (usage != null) {
        System.out.println("Input: " + usage.getPromptTokens());
        System.out.println("Output: " + usage.getCompletionTokens());
        System.out.println("Total: " + usage.getTotalTokens());
    }
}
```

Code dành cho lab với request giả, không log raw prompt hoặc key. `ChatResponse.getMetadata().getUsage()` có thể tổng hợp usage qua các vòng `ToolCallingAdvisor` ở cấp ChatClient; metric model-level lại đo **mỗi model call**. Vì vậy phải so sánh các chỉ số **cùng phạm vi**, tránh coi số tổng của một lượt chat là số một model call.

## 11. Tool calling: vì sao request có thể có nhiều model spans?

`ToolCallingAdvisor` có thể vận hành:

```text
ChatClient call #1
  ChatModel call #1 → model yêu cầu tool
  spring.ai.tool    → chạy tool
  ChatModel call #2 → model dùng kết quả tool
  ChatClient response cuối
```

Vậy:

- Một `spring.ai.chat.client` không tương đương đúng một `gen_ai.client.operation`.
- Có thể có nhiều `spring.ai.tool` trong một lượt.
- Một custom Advisor đặt **bên trong** tool loop có thể chạy nhiều lần; nếu tạo metric `business_requests` ở đó, số “yêu cầu người dùng” bị đếm sai.
- Tool result dài có thể làm model call sau tốn nhiều token hơn; phải đo theo **model call** và tổng lượt.
- Một `spring.ai.tool` kết thúc thành công không chứng minh side effect tool đã được xác nhận đến người dùng hoặc đã rollback khi request sau đó lỗi.

Dùng tag `spring.ai.tool.definition.name` cho loại tool (tập giá trị nhỏ). Không đưa tool arguments/results vào metric labels. Tài liệu Spring AI cho phép bật nội dung tool trong observation, nhưng **mặc định tắt** vì nguy cơ lộ dữ liệu; nên giữ như vậy trong production.

### Theo dõi vòng tool bất thường

Một dashboard có thể so:

\[
\text{modelCallsPerChat} =
\frac{\text{rate(model call count)}}{\text{rate(ChatClient call count)}}
\]

Đây chỉ là **số trung bình sơ bộ**. Nếu hệ thống có embeddings, cần lọc `gen_ai_operation_name="chat"`. Cũng phải loại những request ChatModel trực tiếp không đi qua `ChatClient`, hoặc tách theo route/service, trước khi diễn giải tỷ lệ.

Khi tỷ lệ tăng đột ngột, kiểm tra tool retry, recursive advisor, streaming reconnect và validation/fallback model calls. Không mặc định đó là lỗi; một tác vụ hợp lệ có thể cần nhiều vòng tool.

## 12. VectorStore, semantic memory và RAG trong trace

Cả `VectorStoreChatMemoryAdvisor` và `QuestionAnswerAdvisor` có thể dùng `VectorStore`, nhưng phạm vi khác nhau:

| Luồng | Query | Điều kiện bảo mật | Metrics cần nhìn |
| --- | --- | --- | --- |
| Semantic memory | Tìm message liên quan trong cùng conversation. | `conversationId` đã qua kiểm tra owner và metadata filter đúng. | Số vector queries/adds, latency, kết quả truy xuất; token prompt. |
| RAG | Tìm `Document` trong corpus. | Tenant/ACL/status/source filters. | `db.vector.client.operation`, số document, topK, threshold, latency. |
| Session Memory | Lấy active view, append events, compaction. | Session ID/owner, giới hạn concurrency. | Custom session store timings, compaction, số event; model tokens. |
| Message memory | `get/add/clear` message theo ID. | Conversation ownership và store isolation. | Custom memory read/write, window occupancy và lỗi backend. |

Spring AI quan sát `db.vector.client.operation` cho các thao tác Vector Store. Các key điển hình gồm `db.operation.name` và `db.system`; một số thông tin như `db.vector.query.top_k` nằm trong trace, **không phải tag time-series mặc định**.

Không lấy `db.vector.query.top_k` trong trace rồi giả định Prometheus có label `top_k`. Muốn dashboard về topK do ứng dụng yêu cầu, có thể ghi một **distribution summary** riêng với tag loại pipeline `memory|rag`, không ghi query hay document IDs.

**Không ghi vector query text/response vào telemetry** trên production. `spring.ai.vectorstore.observations.log-query-response` mặc định là `false`, vì response có thể chứa dữ liệu của người dùng hoặc tài liệu riêng.

### Khi vector search chậm

1. Kiểm tra observation `db.vector.client.operation` có được tạo và trace không bị rơi.
2. Xem loại operation (query hay write).
3. Xem DB backend, index, metadata filter, kích thước corpus, network latency.
4. Xem embedding model latency riêng nếu query cần embed.
5. Xem tài liệu trả về có bị cắt ở `topK`/threshold không.
6. Xem volume theo tenant/route **qua hệ thống ứng dụng**, không biến tenant ID thành metric label có cardinality cao.
7. Khi không có kết quả, **không tắt ACL** chỉ để trả được tài liệu.

## 13. Streaming: đo TTFT, tổng thời gian và trạng thái kết thúc

Với `ChatClient.stream().content()`, người dùng quan tâm **time-to-first-token (TTFT)** hoặc thực tế hơn là **time-to-first-content-chunk**. Metrics của ChatClient/model có thể đo khoảng thời gian bao trùm stream; chúng **không tự cho biết frontend render ký tự đầu sau bao lâu**.

Ba mốc cần phân biệt:

| Mốc | Ai đo? | Ý nghĩa |
| --- | --- | --- |
| `subscribe` / start | Backend | Bắt đầu quan sát một stream tại server. |
| First `onNext` | Backend Reactor operator | Server nhìn thấy chunk đầu tiên ở vị trí đo. |
| Client first render | Browser/client telemetry | Người dùng có thể bắt đầu thấy nội dung. |

Backend TTFT ≠ network delivery latency ≠ thời điểm người dùng đọc màn hình.

### Java: đo first chunk và terminal signal mà không log nội dung

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;
import reactor.core.publisher.Flux;

public final class ObservedStreamService {

    private final ChatClient client;
    private final MeterRegistry meters;

    public ObservedStreamService(ChatClient client, MeterRegistry meters) {
        this.client = client;
        this.meters = meters;
    }

    public Flux<String> stream(String ownedConversationId, String question) {
        // Owner và trạng thái conversation phải được service kiểm tra trước.
        return Flux.defer(() -> {
            long started = System.nanoTime();
            AtomicBoolean firstChunk = new AtomicBoolean();

            Timer firstChunkTimer = Timer.builder("app.ai.stream.first_chunk")
                    .description("Time from subscription to first text chunk")
                    .register(meters);

            return client.prompt()
                    .user(question)
                    .advisors(a -> a.param(
                            MemoryAdvisor.CONVERSATION_ID,
                            ownedConversationId))
                    .stream()
                    .content()
                    .doOnNext(delta -> {
                        if (firstChunk.compareAndSet(false, true)) {
                            firstChunkTimer.record(
                                    System.nanoTime() - started,
                                    TimeUnit.NANOSECONDS);
                        }
                    })
                    .doFinally(signal ->
                            Counter.builder("app.ai.stream.terminated")
                                    .tag("signal", signal.name())
                                    .register(meters)
                                    .increment());
        });
    }
}
```

Giả định `client` có Advisor memory phù hợp và `ownedConversationId` được kiểm tra ở **trước subscribe**. Timer `app.ai.stream.first_chunk` và Counter `app.ai.stream.terminated` là **metrics do ứng dụng tự định nghĩa**, không phải tên Spring AI export mặc định.

Các lưu ý thực tế:

- `Flux.defer` tạo state cho **mỗi subscription**, tránh dùng `AtomicBoolean` singleton.
- Một source có thể hoàn tất mà không phát chunk text; timer first-chunk không được ghi mẫu, đó không có nghĩa TTFT bằng 0.
- `doFinally` nhìn thấy `ON_COMPLETE`, `ON_ERROR` hoặc `CANCEL` tại vị trí operator; **không** chứng minh repository đã commit hoặc browser nhận toàn bộ.
- Browser có thể ngắt kết nối nhưng upstream tiếp tục chạy một thời gian; cần so sánh telemetry client/server.
- Hai lần subscribe vào cold stream có thể gọi model hai lần và ghi memory trùng. Không chỉ xem nó là “hai mẫu metric”.
- Đo thêm event size/count nếu cần, nhưng **không ghi raw delta** hoặc `conversationId` làm tag.

## 14. Conversation ID, trace ID và request ID: ba vai trò khác nhau

| ID | Dùng để làm gì? | Được đưa vào đâu? |
| --- | --- | --- |
| `conversationId` / `sessionId` | Phân vùng bộ nhớ hội thoại và kiểm soát owner. | Advisor context và repository; có thể xuất hiện ở trace high-cardinality. |
| `traceId` | Liên hệ các spans của một hành trình hệ thống. | Tracing backend và MDC/log correlation. |
| `requestId` / `turnId` | Idempotency, retry và audit một lượt nghiệp vụ. | Backend registry, API response theo chính sách; có thể liên hệ trace an toàn. |

Một request có thể tạo **nhiều** model spans nhưng vẫn thuộc một trace; ngược lại một conversation kéo dài nhiều ngày có thể gồm **hàng trăm trace khác nhau**.

**Không dùng conversationId làm traceId và cũng không lấy traceId để truy xuất history.** ID của trace thường thay theo request; conversation ID ổn định qua các lượt. Với streaming reconnect hoặc job bất đồng bộ, liên kết nhân quả có thể là trace links hoặc metadata kiểm soát riêng, không nhất thiết là cùng trace root.

Spring Boot + Micrometer Tracing có thể thêm `traceId` và `spanId` vào MDC của log khi có scope phù hợp. Sử dụng correlation IDs để liên hệ lỗi nhưng không tự đổ full prompt/history vào log. Với Reactor async, kiểm tra cấu hình context propagation và client HTTP được auto-configured để không mất trace giữa thread/scheduler.

## 15. Quan sát lỗi, timeout, retry và cancellation

Trong metrics timer, tag `error` thường có tên loại exception hoặc `none`. Từ đó có thể tính tỉ lệ lỗi theo Advisor:

```promql
sum by (spring_ai_advisor_name) (
  rate(spring_ai_advisor_seconds_count{error!="none"}[5m])
)
/
clamp_min(
  sum by (spring_ai_advisor_name) (
    rate(spring_ai_advisor_seconds_count[5m])
  ),
  1e-9
)
```

Đây là **tỷ lệ operation bị ghi lỗi** theo observation, không phải tỉ lệ user thấy “câu trả lời tệ”. Nếu ứng dụng bắt exception và chuyển thành fallback thành công, timer ngoài có thể không có tag error dù phía trong đã lỗi. Ngược lại một lỗi từ inner Advisor có thể xuất hiện ở nhiều observation lồng nhau; **không cộng số lỗi của các Advisor thành “số request lỗi”**.

Các tình huống cần đo riêng:

| Tình huống | Số đo/trace gợi ý | Cảnh báo |
| --- | --- | --- |
| Chat provider timeout | Model error rate, timeout count, retry attempts. | Một attempt timeout không bảo đảm provider chưa xử lý token. |
| Vector Store timeout | Query latency/error theo backend. | Không fallback sang search toàn corpus khi filter thất bại. |
| Memory write thất bại | Custom memory save failure + trạng thái lượt chưa commit. | UI nhận text không đồng nghĩa memory đã lưu. |
| Tool failure | `spring.ai.tool` error, tool operation ID. | Không retry side effect mù quáng. |
| Stream cancel | `app.ai.stream.terminated{signal="cancel"}` hoặc tên enum tương ứng. | Hủy subscriber không nhất thiết hủy mọi work ngay lập tức. |
| Retry toàn pipeline | Attempts/requestId, model calls/ChatClient call ratio. | Có thể ghi trùng user/assistant và tăng chi phí. |
| Context overflow | Input estimates, provider error class, history size. | Không log full prompt để chẩn đoán trong production. |

**Không suy rằng “error=none” đồng nghĩa câu trả lời đúng, an toàn hay đã được lưu.** Observability đo hành vi kỹ thuật; cần các quality/consistency assertions riêng.

## 16. Kiểm soát cardinality và dữ liệu nhạy cảm

Trong LLM, prompt, response, memory, RAG documents và tool arguments có thể chứa dữ liệu rất riêng tư. Việc bật telemetry không có nghĩa được sao chép những dữ liệu đó sang monitoring backend.

### Những cấu hình Spring AI cần biết

| Thuộc tính | Mặc định | Dùng để làm gì? |
| --- | --- | --- |
| `spring.ai.chat.client.observations.log-prompt` | `false` | Log prompt ở tầng ChatClient. |
| `spring.ai.chat.client.observations.log-completion` | `false` | Log completion ở tầng ChatClient. |
| `spring.ai.chat.observations.log-prompt` | `false` | Log prompt ở tầng ChatModel. |
| `spring.ai.chat.observations.log-completion` | `false` | Log completion ở tầng ChatModel. |
| `spring.ai.chat.observations.include-error-logging` | `false` | Bổ sung logging lỗi trong observations. |
| `spring.ai.tools.observations.include-content` | `false` | Xuất tool arguments/results vào span attributes. |
| `spring.ai.vectorstore.observations.log-query-response` | `false` | Log nội dung kết quả vector search. |

Khi bật một trong các cờ trên, phải đánh giá ai có quyền đọc log/trace, thời gian retention, khả năng xóa theo yêu cầu và redaction. Chỉ bật trong môi trường lab với dữ liệu giả nếu thực sự cần xem payload.

### Những tag nên và không nên dùng

| Mục đích | Có thể dùng low-cardinality | Tránh trong metric labels |
| --- | --- | --- |
| Phân loại model | Tên model/provider trong tập được quản lý. | Raw prompt hoặc model URL chứa token. |
| Phân loại Advisor | `spring.ai.advisor.name`. | `conversationId`, `userId`, `sessionId`. |
| Phân loại backend | `backend=jdbc/redis/vector`. | Connection string, host chứa tenant ID. |
| Phân loại request | `mode=call/stream`, `status=success/error/cancel`. | Path thực có UUID, full query string, document title. |
| Phân loại tool | Tool name từ allowlist. | Tool arguments, results hoặc private entity IDs. |

**Cardinality explosion** có thể làm Prometheus tốn nhiều RAM/disk hoặc backend thu phí theo số series. Một tag có một triệu user IDs sẽ tạo lượng series rất lớn khi kết hợp với model/Advisor/status. Thay vào đó dùng low-card labels, hoặc hệ thống nghiệp vụ/trace có quyền riêng để tra vấn đề của từng request.

### Trace high-cardinality cũng có chính sách riêng

Spring AI có thể gắn `spring.ai.chat.client.conversation.id` vào trace. Nếu dữ liệu này được coi là định danh cá nhân theo chính sách tổ chức, cần giới hạn người xem trace, áp redaction/truncation ở exporter/collector hoặc kiểm soát việc thu thập. **“Nó không phải metric label” không có nghĩa được phép xuất ra mọi nơi.**

## 17. Session Memory 2.1 và khả năng giám sát khác ChatMemory

Session Memory dùng `SessionAdvisors`, `SessionService` và `SessionRepository`:

- `SessionTurnAdvisor` bao ngoài một lượt `ChatClient`, điều phối hoàn tất/compaction.
- `SessionMemoryAdvisor` nằm trong tool loop để quản lý active view và events.
- `SessionRepository` có thể là JDBC/implementation phù hợp, với truy vấn/số event khác hẳn `ChatMemoryRepository`.
- Việc compaction có thể thu nhỏ active view nhưng **không xóa event log gốc**.

Vì vậy khi chuyển API:

| Trước — ChatMemory | Sau — Session Memory 2.1 | Nên đo |
| --- | --- | --- |
| `memory.get(id)` | `sessionService.getActiveMessages(id)` / event reads. | Latency read, số message/event trong active view. |
| `memory.add(id, ...)` | `sessionService.appendMessage` và writes trong Session Advisor. | Write latency, failure, event count. |
| `MessageWindowChatMemory.maxMessages` | Window/compaction strategies. | Kích thước active view, số lần compaction, token tiết kiệm (nếu tính được). |
| `ChatMemory.clear(id)` | `sessionService.delete(id)` cho xóa cả session. | Erasure attempts/success và cleanup latency. |
| Legacy memory Advisor bên ngoài tool | `SessionMemoryAdvisor` trong tool loop. | Số model rounds, tool events, event-store latency. |

**Đừng tạo mọi metric Session bằng cách đếm mỗi vòng tool là một lượt người dùng.** Một session chỉ nên có một ChatClient call đang chạy tại một thời điểm theo hướng dẫn Spring AI 2.1, để tránh event interleaving. Cần giám sát số cuộc gọi đồng thời trên cùng session ở tầng ứng dụng nếu đây là rủi ro.

Khi instrument repository, **không ghi nội dung event log vào spans**. Với lỗi replay một tool call, trace về số event, version và trạng thái đủ giúp điều tra mà không cần dump toàn bộ output của công cụ.

## 18. Thiết kế dashboard điều hành và SLO

Một dashboard hữu ích không chỉ có một đồ thị latency. Nó nên giúp trả lời các câu hỏi: **nhanh không, ổn định không, có tốn tiền không, memory có thật sự lưu được không, và dữ liệu có đúng scope không?**

| Panel | Nguồn metrics | Cách diễn giải |
| --- | --- | --- |
| ChatClient throughput (RPS) | `spring_ai_chat_client_seconds_count` | Tốc độ requests hoàn tất. |
| ChatClient latency p50/p95 | Histogram `spring.ai.chat.client`. | Trải nghiệm end-to-end phía server trong ChatClient. |
| Advisor latency p95 theo tên | Histogram `spring.ai.advisor`. | Thời gian **inclusive** của mỗi Advisor. |
| Model latency p95 | `gen_ai_client_operation_seconds_bucket`. | Độ trễ model/provider. |
| Model/token usage per minute | `gen_ai_client_token_usage_total`. | Dự báo chi phí và context growth. |
| Tool call count/error | `spring_ai_tool_seconds_count`. | Số lần gọi, lỗi, bất thường trong tool loop. |
| Vector query p95/error | `db_vector_client_operation_seconds_bucket`. | Hiệu năng RAG và semantic memory. |
| Memory repository read/write p95 | `app.ai.memory.get/save` tùy chỉnh. | Độ trễ storage không bị lẫn model. |
| In-flight calls | `*_active...` tùy registry. | Concurrency, overload, pool pressure. |
| Streaming first chunk p95 | `app.ai.stream.first_chunk` tùy chỉnh. | Thời gian đến chunk đầu tiên ở backend. |
| Memory persistence failures | Custom counter + audit. | Lỗi mất history dù output đã đến UI. |

### Ví dụ SLO để bắt đầu thảo luận

Các giá trị sau **chỉ là bài tập thiết kế**, không phải chuẩn của Spring AI:

- 99% chat requests thành công về mặt kỹ thuật trong một khoảng đo đã chọn.
- p95 ChatClient latency dưới ngưỡng do team đo bằng baseline (chẳng hạn 6 giây với một task đơn giản).
- p95 first-content-chunk dưới ngưỡng UX do sản phẩm xác nhận.
- Tỷ lệ lưu assistant thành công sau model completion vượt ngưỡng nghiệp vụ.
- Không có truy xuất tài liệu cross-tenant trong security tests.
- Ngân sách input/output/embedding nằm dưới quota được duyệt.

Quan trọng: **SLO latency không được “đạt” bằng cách bỏ qua xác minh owner hay giảm audit cần thiết**. Cần đánh giá trade-off chất lượng, token cost và quyền riêng tư.

### Alert nào có ích?

Nên ưu tiên alert có hành động rõ:

1. Model 5xx/timeout tăng, tool failure ratio vượt baseline.
2. Latency vector queries tăng cùng lúc `memory.get` hoặc RAG latency tăng.
3. In-flight operations kéo dài, dấu hiệu pool exhaustion/backpressure.
4. Token consumption tăng bất thường mà throughput không tăng.
5. Memory save error tăng, output UI có dấu hiệu không đồng bộ persistence.
6. Trace exporter/Prometheus scrape thất bại quá lâu (mất khả năng quan sát).
7. Authorization-denied spikes hoặc filter mismatch trong audit (không log plaintext).

Tránh alert trên **một** request AI chậm nếu sản phẩm có nhiều loại task dài ngắn; nên phân loại route/model/task bằng nhãn low-cardinality được kiểm soát.

## 19. Khi metric và trace “không khớp”

Đây là các trường hợp rất dễ gây hiểu nhầm:

| Hiện tượng | Giải thích có thể | Hướng kiểm tra |
| --- | --- | --- |
| `ChatClient` count=1, `ChatModel` count=3 | Một lượt có 3 model rounds do tool/validation/retry. | Tool spans, model operation names, retry policy. |
| Model timer tăng nhưng không thấy đủ spans | Trace sampling, propagation mất qua scheduler hoặc exporter lỗi. | Sampling setting, Reactor context, exporter/collector. |
| Advisor timer lớn hơn tổng model timer | Advisor còn history/RAG/tools; các spans có thể lồng nhau. | Chọn trace cụ thể; đo memory DB riêng. |
| Prometheus không có `_bucket` | Histogram chưa bật cho timer. | Cấu hình percentiles histogram và kiểm tra scrape. |
| Mọi request có 0 tokens | Provider không trả usage hoặc chọn nhầm series. | `ChatResponseMetadata.Usage`, provider support, label `total`. |
| Sau deploy không thấy `spring_ai_advisor` | Chưa có request, missing registry, Advisor không được đăng ký. | `/actuator/metrics`, bean wiring, endpoint exposure. |
| Trace không nối HTTP span vào model stream | Có thể là giới hạn propagation ở OpenAI streaming đã được document. | So version/provider, `traceparent`, known limitation. |
| Error ratio thấp nhưng UI báo lỗi nhiều | Lỗi bắt/chuyển thành fallback success hoặc nằm ngoài ChatClient. | HTTP 5xx, business failure counters, telemetry client. |
| `doFinally(CANCEL)` tăng nhưng provider bills vẫn cao | Cancel không nhất thiết dừng provider kịp. | Provider usage, gateway logs, retry behavior. |
| Vector search p95 tốt nhưng đáp án kém | Metric đo latency, không đo recall/relevance/ACL. | Retrieval quality eval, source/citation tests, security. |

Một lỗi thô khác: lấy một trace được lấy mẫu rồi suy ra toàn hệ thống có đúng một error. Trace sampling làm **mất một phần phân bố**; metrics tổng hợp ở backend giám sát thường phù hợp hơn để tính rate/latency.

## 20. Bài thực hành A: bật metrics và nhận diện Advisor

**Bối cảnh:** chatbot học Spring AI dùng `ChatClient` và `MessageChatMemoryAdvisor` hoặc `SessionAdvisors`. Ở lab có thể dùng fake ChatModel để tránh tốn phí; muốn thấy observation ChatModel thực từ provider, cần backend tương thích và config tương ứng.

1. Thêm `spring-boot-starter-actuator` và `micrometer-registry-prometheus`.
2. Expose `health,metrics,prometheus` trên localhost/nội bộ; không công khai toàn bộ Actuator.
3. Tạo `ChatClient` với một memory Advisor và một RAG Advisor đã cấu hình filter an toàn.
4. Gửi hai lượt cùng `conversationId`/`sessionId` đã xác thực.
5. Gọi `GET /actuator/metrics`, tìm `spring.ai.chat.client` và `spring.ai.advisor`.
6. Mở `GET /actuator/prometheus`, tìm `spring_ai_chat_client_seconds_count`, `spring_ai_advisor_seconds_count`.
7. So label `spring_ai_advisor_name` cho đúng Advisor; nếu không có, xem Advisor đã đăng ký vào client nào.
8. Kiểm tra riêng `gen_ai_client_operation_seconds_count`, `db_vector_client_operation_seconds_count` nếu model/vector store đang instrument.
9. Đo sau khi gửi RAG request; không tự giả định vector query sẽ xuất hiện nếu không có RAG/vector call.
10. Tắt mọi flag log prompt/content trước khi dùng dữ liệu người dùng thật.

Kết quả đạt khi phân biệt được **một ChatClient call** với **nhiều Advisor/model/vector/tool operations** và nhìn thấy các nhãn low-cardinality phù hợp.

## 21. Bài thực hành B: trace memory + RAG + tool

Giả lập hai loại request:

- **R1:** hỏi tiếp hội thoại cũ, có memory nhưng không cần RAG.
- **R2:** hỏi về tài liệu dự án, có RAG và một tool truy vấn dữ liệu test.

Quy trình:

1. Bật tracing exporter phù hợp Spring Boot major version.
2. Trong lab, đặt sampling probability `1.0` để dễ thấy mọi request; **không mặc định giữ 100% ở production**.
3. Chạy R1, R2; mở Zipkin/Jaeger/Tempo hoặc backend hỗ trợ OTLP.
4. Tìm trace theo HTTP request time/trace ID.
5. Với R1, xác định Advisor name, model span và thời gian response.
6. Với R2, xác định vector query và tool spans; đếm số model calls.
7. So thời gian ChatClient vs Advisor inclusive; không cộng những span lồng nhau.
8. Kiểm tra trace propagation sang service ngoài bằng `traceparent` khi HTTP client được instrument.
9. Đọc log có trace ID (đã khử dữ liệu nhạy cảm), xác nhận có thể liên hệ error message với trace.
10. Hủy stream giữa chừng và xem terminal signal; xác nhận không đánh dấu “PERSISTED” chỉ dựa vào chunk UI.
11. Chạy fake RAG backend chậm để xem latency có xuất hiện ở `db.vector.client.operation` hoặc observation tùy chỉnh hay không.
12. Lưu bản ghi quan sát gồm tên span, duration, số vòng tool, nguyên nhân lỗi — **không lưu prompt thật**.

### Bảng kết quả cho lab

| Request | ChatClient latency | Model calls | Vector ops | Tool calls | Memory read/write | Status |
| --- | --- | ---: | ---: | ---: | --- | --- |
| R1 — Memory | Đo | Đếm | Đếm | Đếm | Từ custom metric/log an toàn | PASS/FAIL |
| R2 — RAG + tool | Đo | Đếm | Đếm | Đếm | Từ custom metric/log an toàn | PASS/FAIL |
| R3 — Stream cancel | Đo tới cancel | Đếm | Đếm | Đếm | Kiểm tra readback repository | CANCEL/ERROR |
| R4 — Retry | Đo từng attempt | Đếm | Đếm | Đếm | Kiểm tra duplicate writes | PASS/FAIL |

## 22. Bài thực hành C: metric tự tạo và kiểm thử không lộ dữ liệu

Thiết kế một `ObservedMemoryReader` và `ObservedStreamService` như ví dụ:

1. Tạo `SimpleMeterRegistry` hoặc `ObservationRegistry` thử nghiệm để không cần exporter ngoài.
2. Gọi `memory.get(id)` trên một conversation giả đã xác thực, đo observation `app.ai.memory.get`.
3. Tạo request ChatClient stream giả ra hai chunk rồi hoàn tất; xác minh first-chunk timer có một mẫu.
4. Cho stream giả phát `onError`; kiểm tra Counter `app.ai.stream.terminated` có status lỗi.
5. Cancel sau chunk đầu; kiểm tra `SignalType.CANCEL` được ghi nhận.
6. Chạy hai request song song có ID khác nhau; không có dữ liệu request trong field singleton metric helper.
7. Kiểm tra Prometheus text **không có `conversationId`, email, raw prompt, token xác thực**.
8. Thử khai báo `userId` làm tag tại lab để thấy số series tăng, sau đó loại bỏ hoàn toàn trước production.
9. Giả lập provider không trả usage; metric không tăng tương ứng, nhưng application đánh dấu `usage_unknown` ở nơi có trách nhiệm nếu cần.
10. Nếu đo `memory.get` ở service nhưng Advisor gọi một bean khác, xác định vì sao metric không hiện; chuyển instrumentation đến đúng nơi dùng chung.

**Tiêu chí đạt:** metric vận hành có thể dùng để xác định vị trí chậm, lỗi và chi phí, nhưng không trở thành kênh sao chép nội dung hội thoại.

## 23. Checklist production: nhanh, quan sát được và riêng tư

Trước khi vận hành với nhiều người dùng:

- **Tên metric chính xác:** đã xác minh Spring AI/Spring Boot version và series thật ở `/actuator/prometheus`.
- **Actuator exposure:** chỉ cho monitoring backend hoặc tài khoản vận hành được xem.
- **Trace exporter:** đã có endpoint backend, sampling, retry/queue và retention phù hợp.
- **PII protection:** prompt, completion, tool arguments/results và vector query responses không bị bật log ngoài ý muốn.
- **Low cardinality:** không dùng conversation/user/document ID hoặc raw text làm metric tags.
- **Trace high-card:** giới hạn quyền, lọc ID nhạy cảm và bảo vệ exporter/collector.
- **Memory details:** biết Advisor timer là inclusive và có metric riêng cho repository khi cần.
- **RAG isolation:** metrics không thay thế việc kiểm tra metadata ACL; không nới filter để tăng retrieval throughput.
- **Tool calls:** phân biệt số tool executions với số lượt user; có idempotency cho thao tác ghi.
- **Streaming:** đo first chunk, complete/error/cancel và persistence riêng; không đếm `onComplete` như “browser delivered”.
- **Cost:** quan sát token thực tế; nhận diện khoảng trống khi provider không có usage.
- **Concurrency:** tránh nhiều ChatClient calls trên cùng session nếu Session Memory yêu cầu serialize.
- **Dashboard/SLO:** định nghĩa mẫu số, khoảng thời gian, exclusions, model/provider và loại request.
- **Regression:** test thay đổi Advisor order, model/provider, vector backend và phiên bản Spring AI.
- **Incident response:** có thể từ trace ID tìm request đáng ngờ mà không cần xem nội dung riêng tư ngoài quyền.

## 24. Câu hỏi tự kiểm tra

1. Metric, span/trace, log và token usage khác nhau như thế nào?
2. `spring.ai.advisor` được tạo ở đâu và có bao gồm thời gian của các Advisor sau nó không?
3. Vì sao không cộng tất cả Advisor durations để tính latency ChatClient?
4. Tên observation cho `ChatModel` và `VectorStore` là gì?
5. Vì sao một ChatClient call có thể tạo nhiều model operation spans?
6. Các key high-cardinality trong Spring AI có được thêm vào metric labels mặc định không? Điều đó có nghĩa chúng không nhạy cảm không?
7. Khi nào cần đo thêm `app.ai.memory.get` ngoài `spring.ai.advisor`?
8. Vì sao `MessageWindowChatMemory.maxMessages` không cho biết token usage?
9. Trong Prometheus, sự khác biệt giữa `_seconds_count`, `_seconds_sum` và `_seconds_bucket`?
10. Muốn tính p95 latency của model, cần cấu hình điều gì?
11. Vì sao không cộng `gen_ai_token_type=total` với input và output?
12. Khi provider thiếu usage, hệ thống có được ghi nhận “0 token” không?
13. TTFT đo bởi `doOnNext` khác time-to-first-render ở browser ra sao?
14. Vì sao `doFinally(CANCEL)` không chứng minh model không còn hoạt động ở provider?
15. `conversationId`, `requestId` và `traceId` thuộc ba phạm vi nào?
16. Tại sao không dùng `conversationId` làm low-cardinality label?
17. Một RAG query thành công có chứng minh đã giữ đúng quyền tenant không?
18. Khi OpenAI streaming có `okhttp.requests` span không lồng dưới model, nguyên nhân nào cần kiểm tra?
19. Sau khi chuyển sang Session Memory 2.1, những thao tác nào cần thêm custom metrics?
20. Tại sao một request có status kỹ thuật thành công vẫn có thể gây memory consistency failure?
21. Có thể phát hiện prompt injection hoặc hallucination chỉ bằng latency/token metrics không?
22. Sampling 10% ảnh hưởng điều gì khi điều tra một request cụ thể?
23. Vì sao logger `SimpleLoggerAdvisor` cần cấu hình cẩn thận trong môi trường có dữ liệu thật?
24. Khi dashboard token tăng nhưng RPS giữ nguyên, bạn sẽ kiểm tra ba nguyên nhân nào đầu tiên?
25. Trong pipeline có tool loop, làm sao phân biệt lỗi model, tool, vector backend và memory write?

## Tài liệu tham khảo

- [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): tên observation, low/high cardinality, ChatClient/Advisor/ChatModel/Tool/VectorStore và các cờ log dữ liệu nhạy cảm.
- [Spring AI Metrics Reference — 2.1-SNAPSHOT](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/observability/metrics.html): tên time-series Prometheus, timer active, token usage, ví dụ PromQL và histogram; là trang nhánh phát triển nên kiểm tra lại qua exporter thực tế.
- [Spring AI 2.1 — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `CallAdvisor`, `StreamAdvisor`, order, memory và quan sát Advisor.
- [Spring AI 2.1 — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `call()`, `stream()`, `ChatResponse`, logger và advisor context.
- [Spring AI 2.1 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageChatMemoryAdvisor`, `MessageWindowChatMemory`, `ChatMemoryRepository` và trạng thái deprecated.
- [Spring AI 2.1 — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionMemoryAdvisor`, `SessionTurnAdvisor`, tool loop và scheduler.
- [Spring AI 2.1 — Vector Stores](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): metadata filtering và thao tác query/add.
- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): vòng gọi công cụ và quản trị side effects.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer, registry và Prometheus actuator.
- [Spring Boot — Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): exposure/security của `/actuator/prometheus` và các endpoint quản lý.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer Tracing, OTLP/Zipkin, sampling, MDC và context propagation.
- [Spring AI — OpenAI Chat Observability](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html): giới hạn trace parenting của HTTP span khi streaming.

