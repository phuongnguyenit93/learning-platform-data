# Tránh dùng conversationId làm nhãn metrics có số lượng giá trị quá lớn

> **Chương:** Hiệu năng và giám sát  
> **Phạm vi:** Spring AI Memory Advisors — quan sát hiệu năng, lỗi, chi phí và chất lượng lưu/truy xuất hội thoại khi sử dụng `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor`, `ChatClient`, streaming và `VectorStore`. Bài học tập trung vào **cardinality của metric labels/tags**, đặc biệt vì sao **không dùng `conversationId` làm tag của meter** trong hệ thống nhiều người dùng.

## Mục tiêu học tập

Một ứng dụng trợ lý học Spring AI có thể chỉ có vài chục loại thao tác: đọc history, ghi history, gọi model, tìm ký ức vector, phát stream, xóa hội thoại. Nhưng ứng dụng đó có thể có **hàng trăm nghìn `conversationId` khác nhau** trong ngày. Nếu mỗi ID được đưa vào tag của Micrometer Timer hoặc Counter, hệ thống giám sát phải tạo và quản lý một chuỗi thời gian riêng cho **mỗi tổ hợp tag**.

Chẳng hạn, một lần gọi:

```java
registry.timer(
    "ai.memory.repository.duration",
    "operation", "find",
    "conversationId", conversationId
).record(duration);
```

có vẻ hữu ích vì tìm được “hội thoại nào chậm”. Nhưng ở quy mô lớn, nó tạo ra bài toán giám sát **nhiều chuỗi thời gian hơn giá trị quan sát cần thiết**. Kết quả có thể là RAM lớn, chi phí lưu trữ/remote write tăng, query chậm và dashboard lỗi đúng khi sản phẩm đang quá tải.

Học xong bài này, bạn có thể:

1. Giải thích *time series*, *label set*, *cardinality* và *churn* bằng ví dụ từ Spring AI.
2. Phân biệt tag **ít giá trị** như `operation`, `outcome`, `backend` với định danh **nhiều giá trị** như `conversationId`, `turnId`, `userId`.
3. Thiết kế métrics cho memory, Advisor, model, streaming và Vector Store **không đưa định danh người dùng vào nhãn**.
4. Dùng trace/log hoặc kho audit có quyền truy cập để điều tra một hội thoại cụ thể mà không làm nổ số chuỗi metric.
5. Viết wrapper `ChatMemoryRepository` đo độ trễ/lỗi bằng Micrometer với tập tag hữu hạn.
6. Đặt guardrail bằng `MeterFilter`, test cardinality và theo dõi tổng số series trước/sau khi triển khai.
7. Đo p95/p99, throughput, token/cost, backpressure và tính nhất quán mà không đánh đổi privacy hoặc độ ổn định observability.

**Bối cảnh API:** ví dụ dùng Micrometer, Spring Boot Actuator và các interface Spring AI có `ChatMemoryRepository`, `MessageWindowChatMemory`, `MessageChatMemoryAdvisor`. Tên/semantics của metric được Spring AI hoặc provider phát tự động phụ thuộc **phiên bản và cấu hình instrumentation**; các metric có tiền tố `ai.memory.*` trong bài là **metric tự định nghĩa để thực hành**, không phải tên mặc định được Spring AI cam kết.

## 1. Cardinality là gì trong hệ thống metrics?

Thông thường, một metric có:

- **Tên đo lường**, ví dụ `ai.memory.repository.duration`.
- **Loại đo**, như Counter, Timer, Gauge hoặc DistributionSummary.
- **Bộ tag (label)**, ví dụ `operation=find`, `outcome=success`.
- **Các sample theo thời gian** của cùng một chuỗi.

Trong hệ thống kiểu Prometheus, mỗi tổ hợp **tên metric + tất cả giá trị label** xác định một time series. Hai bản ghi chỉ khác một label value đã là hai time series khác nhau.

```text
ai_memory_repository_duration_seconds_count{
  operation="find",
  outcome="success",
  backend="jdbc"
}

ai_memory_repository_duration_seconds_count{
  operation="find",
  outcome="error",
  backend="jdbc"
}

=> Hai chuỗi khác nhau vì outcome khác nhau.
```

Nếu thêm `conversationId`:

```text
...{operation="find", outcome="success", conversationId="conv-001"}
...{operation="find", outcome="success", conversationId="conv-002"}
...{operation="find", outcome="success", conversationId="conv-003"}
...
...{operation="find", outcome="success", conversationId="conv-500000"}
```

thì mỗi conversation mới có thể tạo **một loạt series mới** ngay cả khi nó chỉ có một lượt hỏi.

### 1.1. Một tag nhiều giá trị có thể nhân tất cả chiều khác

Một ước lượng **trần lý thuyết** cho một họ metric:

```text
series ≲ operationValues
       × outcomeValues
       × backendValues
       × regionValues
       × instanceValues
       × conversationIdValues
       × số-series-mỗi-tổ-hợp (nếu có histogram)
```

Giả sử một Timer có:

| Chiều | Số giá trị minh họa |
| --- | ---: |
| Operation | 4 |
| Outcome | 3 |
| Backend | 2 |
| Region | 2 |
| Instance/pod | 5 |
| **Conversation ID khác nhau trong cửa sổ quan sát** | **25.000** |

Nếu **không có conversation ID**, trần tổ hợp là:

```text
4 × 3 × 2 × 2 × 5 = 240 tổ hợp
```

Nếu mỗi tổ hợp có một histogram gồm **12 bucket + _sum + _count = 14 series**, ước lượng thành:

```text
240 × 14 = 3.360 time series
```

Nếu gắn thêm **25.000** conversation ID:

```text
240 × 25.000 × 14 = 84.000.000 time series
```

Đây là ví dụ cực đại để nhìn thấy **tốc độ nhân tổ hợp**, **không phải dự báo thực tế**: không phải mọi conversation đều chạy mọi operation/outcome trên mọi instance; số bucket thực tế tùy Micrometer/Prometheus, còn scrape labels có thể có nhiều chiều khác. Nhưng ngay cả một phần nhỏ của mức ấy cũng có thể vượt ngân sách giám sát.

### 1.2. Đừng quên churn

**Cardinality đang hoạt động** và **series churn** khác nhau:

- *Active cardinality:* số series tồn tại/đang được theo dõi ở một thời điểm.
- *Churn:* tốc độ có thêm các label set mới rồi biến mất, ví dụ mỗi ngày nhiều ID ngắn hạn mới.

Một hệ thống mỗi ngày có 50.000 hội thoại ngắn có thể làm registry trong tiến trình, scraper và storage backend liên tục đối mặt với series mới dù chỉ có vài nghìn người dùng hoạt động đồng thời.

Việc giảm retention của Prometheus có thể giảm dữ liệu cũ, nhưng **không sửa được thiết kế nhãn gây phát sinh series**.

## 2. Vì sao conversationId là label đặc biệt nguy hiểm?

`conversationId` là khóa để `ChatMemory` chọn history. Nó phải **ổn định trong một hội thoại** và **khác nhau giữa những hội thoại độc lập**; vì vậy số giá trị của nó tăng theo sản phẩm.

### 2.1. Kịch bản quen thuộc trong Spring AI

```mermaid
flowchart TD
    U["User gửi request với conversationId"] --> A["ChatClient + Memory Advisor"]
    A --> R["ChatMemoryRepository.findByConversationId(id)"]
    R --> M["Meter: ai.memory.repository.duration"]
    M --> Q{"Có gắn conversationId làm tag?"}
    Q -->|Có| E["Mỗi ID × operation × outcome × pod tạo nhiều series"]
    Q -->|Không| S["Tổng hợp theo operation, outcome, backend"]
    E --> P[("TSDB: cardinality/churn và chi phí tăng")]
    S --> P2[("TSDB: series hữu hạn, query/alert ổn định")]
```

Một `MessageWindowChatMemory` giới hạn 10 hoặc 20 message không giới hạn **số conversation** từng đi qua hệ thống. Việc giảm `maxMessages` giúp quản lý context/token và một phần chi phí lưu trữ memory, **không làm tag conversation ID trở thành ít giá trị**.

### 2.2. Những định danh không nên thành metric labels

| Tag định đưa vào metric | Vì sao rủi ro | Cách thay thế |
| --- | --- | --- |
| `conversationId` | Mỗi hội thoại một giá trị mới | Tổng hợp theo operation/outcome; điều tra riêng bằng trace |
| `turnId` | Mỗi lượt là một giá trị mới | Counter/timer theo mode và outcome, correlation trong log/traces |
| `userId` hoặc email | Nhiều giá trị, dữ liệu cá nhân | Phân nhóm gói/tier được duyệt; audit store có ACL |
| `sessionId` | Tăng liên tục qua login/logout | Gauge số session hiện hoạt, không dùng ID làm tag |
| `requestId`, `traceId` | Hầu như mỗi request là duy nhất | Dùng ID trong tracing/logging, không trong metrics |
| `toolCallId` | Mỗi lần gọi tool khác nhau | Tag loại tool theo danh mục hữu hạn |
| `documentId` hoặc vector row ID | Nhiều bản ghi và có thể chứa thông tin nguồn | Tag loại truy vấn/index có danh mục giới hạn |
| Prompt/user text | Gần như vô hạn, chứa PII/bí mật | Chỉ đo độ dài/token và lỗi theo loại |
| Raw URL có path ID | Mỗi URL động có thể là một series | Dùng route template, ví dụ `/conversations/{id}/messages` |
| Exception message | Biến thiên theo input/host/ID và có thể lộ dữ liệu | Dùng nhóm lỗi hữu hạn, ví dụ `timeout`/`db_unavailable` |

**Hash ID không giải quyết cardinality.** `hash(conversationId)` vẫn cho gần một giá trị riêng trên mỗi hội thoại, chỉ đổi cách biểu diễn. Việc cắt một vài ký tự từ hash có thể tạo xung đột hoặc mang rủi ro riêng tư; không dùng làm “cách sửa” cho label design.

## 3. Hậu quả khi tag có quá nhiều giá trị

| Hệ quả | Biểu hiện | Sai lầm dễ mắc |
| --- | --- | --- |
| Nhiều meter trong JVM | Bộ nhớ tăng, GC và thời gian đăng ký meter tăng | Nghĩ việc meter nhanh lúc test nhỏ nghĩa là an toàn production |
| Scrape payload lớn | Prometheus scrape chậm, timeout hoặc vượt giới hạn sample | Tăng scrape timeout mà không sửa labels |
| TSDB index/head lớn | RAM/CPU, lưu trữ tăng | Chỉ giảm retention lịch sử |
| Remote write quá tải | Queue tăng, ghi chậm, tốn phí SaaS | Tăng quota vô hạn |
| Query/dashboard chậm | Grafana query timeout, cảnh báo mất độ tin cậy | Dùng nhiều phép `group by (conversationId)` hơn |
| Churn lớn | Chuỗi mới liên tục, cache/index không ổn định | Chỉ kiểm số active conversation |
| Lộ định danh | ID/PII xuất hiện trong nhãn và endpoint metrics | Nghĩ metrics mặc định chỉ quản trị viên nhìn thấy |
| Incident khó điều tra | Metrics backend nghẽn đúng lúc app nghẽn | Tiếp tục gắn ID để “có thêm chi tiết” |

**Observability phải có chi phí và sức chứa riêng.** Nếu cứ thêm label cho mọi đối tượng, hệ giám sát có thể trở thành một dependency gây sự cố, thay vì công cụ giúp phát hiện sự cố.

## 4. Quy tắc chọn label: một tập từ vựng có giới hạn

Thay vì hỏi “mình muốn lọc dashboard theo những gì?”, hãy hỏi:

1. Giá trị có đến từ **một enum/config được kiểm soát** không?
2. Có bao nhiêu giá trị hiện tại và sau một năm?
3. Giá trị có thể do **người dùng điều khiển** hoặc tự tạo mới vô hạn không?
4. Nó có cần thiết để đặt alert/đánh giá SLO tổng thể không?
5. Kết hợp với các nhãn khác sẽ tạo bao nhiêu series?
6. Có dữ liệu cá nhân hoặc business secret trong label không?

### 4.1. Ví dụ tập tag được kiểm soát

| Tag đề xuất | Các giá trị có thể duyệt trước | Ý nghĩa |
| --- | --- | --- |
| `operation` | `find`, `save`, `delete`, `list` | Loại thao tác repository |
| `outcome` | `success`, `error` | Thành công/lỗi |
| `backend` | `jdbc`, `redis`, `mongo` | Loại adapter đã cấu hình |
| `memory_kind` | `message_window`, `vector`, `none` | Cơ chế memory |
| `mode` | `call`, `stream` | Lời gọi ChatClient |
| `stage` | `read_memory`, `model`, `write_memory` | Phần pipeline đang đo |
| `error_kind` | `timeout`, `auth`, `unavailable`, `other` | Phân loại lỗi |
| `tenant_tier` | `free`, `team`, `enterprise` | Phân nhóm sản phẩm đã phê duyệt |
| `result` | `complete`, `cancel`, `error` | Kết thúc stream |

Những giá trị này chỉ là **danh mục minh họa**; ứng dụng phải chủ động giới hạn và thay đổi có quy trình. Ví dụ `backend=custom-store-{user-supplied-name}` hoặc `error_kind=exception.getMessage()` lại biến một tag tưởng an toàn thành high-cardinality.

### 4.2. “tenantId có ít hơn conversationId” vẫn có thể là quá nhiều

Sản phẩm B2B nhỏ với 20 tenant có thể thấy tag `tenantId` chưa gây áp lực lớn. Nhưng khi lên hàng chục nghìn tenant, nhãn đó trở thành high-cardinality và có nguy cơ lộ định danh khách hàng.

**Ưu tiên `tenant_tier` hoặc nhóm cấu hình có số giá trị hữu hạn.** Nếu sản phẩm thật sự cần billing/SLO theo từng tenant, dùng pipeline thống kê nghiệp vụ có quyền kiểm soát, tổng hợp ở nguồn hoặc kho phân tích chuyên biệt; không mặc định mọi tenant phải thành label trên **mọi** Counter/Timer của hệ thống.

### 4.3. Model name, version và error class cũng cần whitelist

Các thuộc tính tưởng “có ít giá trị” vẫn có thể tăng không giới hạn:

- Tên model tự tạo chứa request ID hoặc bản triển khai theo phiên bản độc nhất.
- Tên exception chứa chi tiết hay dynamic proxy.
- Tên endpoint lấy từ raw URI thay vì route template.
- Mã HTTP được xây từ chuỗi tùy ý thay vì nhóm mã chuẩn.

Một allowlist hoặc bước chuẩn hóa theo danh mục rõ ràng là biện pháp thiết kế, không chỉ là một bộ lọc ở Prometheus.

## 5. Metrics, tracing, logs và audit không dùng chung nhiệm vụ

Đây là ranh giới quan trọng nhất khi muốn điều tra một `conversationId` cụ thể.

| Hệ quan sát | Câu hỏi nó trả lời tốt | Độ chi tiết nên lưu | Cardinality |
| --- | --- | --- | --- |
| **Metrics** | Tỉ lệ lỗi, p95 latency, throughput, active streams toàn dịch vụ | Số đo tổng hợp theo danh mục nhỏ | **Thấp, hữu hạn** |
| **Distributed traces** | Lượt này chậm ở bước memory, RAG hay model? | Span của một request/turn; correlation IDs nếu được phép | Có thể cao; cần sampling/retention và hạn chế dữ liệu |
| **Structured logs** | Lỗi nào xảy ra trong lần xử lý cụ thể? | Event và correlation fields có access control | Có thể cao; cần quota, masking và thời hạn lưu |
| **Audit/analytics store** | User/tenant/conversation cụ thể đã thao tác gì? | Bản ghi nghiệp vụ có định danh rõ, ACL và retention | Là dữ liệu truy vấn, không phải metric labels |

```mermaid
flowchart TD
    Q["Cần quan sát hệ thống"] --> A{"Muốn biết tổng quan hay một hội thoại?"}
    A -->|"Tổng quan/SLO"| M["Metrics: operation, outcome, mode, backend"]
    A -->|"Một request cụ thể"| T["Trace qua traceId, spanId"]
    A -->|"Sự kiện/lỗi"| L["Structured logs có kiểm soát"]
    A -->|"Lịch sử nghiệp vụ theo conversationId"| H["Audit/analytics store có ACL"]
    T --> CORR["Correlation theo traceId / turnId được bảo vệ"]
    L --> CORR
    H --> CORR
```

**Không chuyển `conversationId` sang trace/log một cách vô điều kiện.** Trace và log cũng có chi phí, độ nhạy dữ liệu và vấn đề quyền truy cập. Khi cần liên kết với hội thoại, cân nhắc dùng mã tham chiếu không chứa PII, chỉ thu thập theo chính sách cho phép, áp dụng masking/sampling, ACL và retention.

### 5.1. Correlation ID khác metric label

`traceId` và `turnId` có thể giúp ghép log với trace khi điều tra, nhưng mỗi request có ID mới. Phù hợp hơn là:

```text
Metric:
  ai.memory.repository.duration{
    operation="find",
    outcome="error",
    backend="jdbc"
  }

Trace/log có quyền:
  traceId = <id được sinh cho request>
  turnRef = <mã tham chiếu nội bộ có chính sách>
  event = "memory_read_failed"
  errorKind = "timeout"
```

Dashboard dùng metric để báo lỗi tăng; người điều tra lấy một trace mẫu hoặc request log phù hợp để đi sâu, không bắt metric store tự làm kho tra cứu từng conversation.

## 6. Micrometer: ví dụ sai và cách sửa ngay từ nguồn

### 6.1. Mẫu sai: đặt conversationId vào Timer tag

```java
// KHÔNG NÊN DÙNG trong hệ thống nhiều hội thoại:
Timer timer = registry.timer(
    "ai.memory.repository.duration",
    "operation", "find",
    "conversationId", conversationId
);

timer.record(() -> repository.findByConversationId(conversationId));
```

Mỗi ID mới tạo một biến thể của meter cùng tên. Nếu ứng dụng có năm loại operation và hàng chục nghìn ID, việc tạo meter có thể liên tục tăng.

### 6.2. Mẫu đúng: đo theo operation và outcome

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

Timer.Sample sample = Timer.start(registry);
String outcome = "success";

try {
    repository.findByConversationId(conversationId);
} catch (RuntimeException failure) {
    outcome = "error";
    throw failure;
} finally {
    sample.stop(registry.timer(
        "ai.memory.repository.duration",
        "operation", "find",
        "outcome", outcome,
        "backend", "jdbc"
    ));
}
```

Kết quả: nhiều ID khác nhau cộng vào **cùng một Timer** nếu các tag còn lại giống nhau. Dữ liệu vẫn đủ để tính độ trễ trung bình, p95/p99 (nếu xuất histogram phù hợp), tổng lượt gọi và lỗi theo loại thao tác.

**Không ghi text/conversation ID vào tên meter** như `"ai.memory." + conversationId + ".duration"`. Đưa ID vào metric name cũng có tác động gần tương đương đưa vào label: tạo nhiều time series khác nhau.

## 7. Ví dụ Java: wrapper ChatMemoryRepository có cardinality cố định

Thay vì sửa nhiều nơi gọi memory, có thể bọc một implementation của `ChatMemoryRepository` bằng một lớp ghi metric. Đây là ví dụ tập trung vào **bốn method của repository**, không đo trực tiếp thời gian model hoặc streaming.

```java
import java.util.List;
import java.util.Objects;
import java.util.function.Supplier;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;

public final class MeteredChatMemoryRepository
        implements ChatMemoryRepository {

    private final ChatMemoryRepository delegate;
    private final MeterRegistry registry;
    private final String backendTag;

    public MeteredChatMemoryRepository(
            ChatMemoryRepository delegate,
            MeterRegistry registry,
            String backendTag) {
        this.delegate = Objects.requireNonNull(delegate);
        this.registry = Objects.requireNonNull(registry);
        // Đây phải là giá trị config từ danh mục cho phép;
        // không nhận giá trị tùy ý từ request/user/tenant.
        this.backendTag = requireKnownBackend(backendTag);
    }

    @Override
    public List<String> findConversationIds() {
        return timed("list", delegate::findConversationIds);
    }

    @Override
    public List<Message> findByConversationId(String conversationId) {
        return timed("find",
            () -> delegate.findByConversationId(conversationId));
    }

    @Override
    public void saveAll(String conversationId, List<Message> messages) {
        timed("save", () -> {
            delegate.saveAll(conversationId, messages);
            return null;
        });
    }

    @Override
    public void deleteByConversationId(String conversationId) {
        timed("delete", () -> {
            delegate.deleteByConversationId(conversationId);
            return null;
        });
    }

    private <T> T timed(String operation, Supplier<T> action) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            return action.get();
        } catch (RuntimeException failure) {
            outcome = "error";
            throw failure;
        } finally {
            sample.stop(registry.timer(
                "ai.memory.repository.duration",
                "operation", operation,
                "outcome", outcome,
                "backend", backendTag
            ));
        }
    }

    private static String requireKnownBackend(String backend) {
        if (!List.of("jdbc", "redis", "mongo", "other")
                .contains(backend)) {
            throw new IllegalArgumentException(
                "Backend metric tag không nằm trong allowlist");
        }
        return backend;
    }
}
```

**Chú ý:**

- `conversationId` chỉ dùng làm **tham số truy xuất dữ liệu**, không đưa vào một tag nào.
- `operation` chỉ nhận bốn chuỗi cố định trong source, không do người dùng đặt.
- `backend` đi qua allowlist cố định, không được định danh theo instance/customer.
- `Timer.Sample` ghi nhận thời gian bất kể success/error. Các nhánh exception của repository cần được bảo toàn, không bị chuyển thành “không có lịch sử”.
- Vì đây là wrapper cho interface đồng bộ, thời gian đo là **thời gian method trả/throw**, không bao gồm các thao tác bất đồng bộ tiếp tục ngoài method.
- Nếu có `Error` nghiêm trọng không phải `RuntimeException`, nhánh `finally` vẫn ghi sample nhưng `outcome` có thể giữ giá trị `success`. Với production, có thể phân loại thêm lỗi/hủy một cách phù hợp chính sách; đừng coi mẫu này là hệ quan sát mọi JVM failure.

### 7.1. Đăng ký wrapper và tránh bọc hai lần

Một cấu hình minh họa:

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;

ChatMemoryRepository rawRepository = createJdbcRepository();
ChatMemoryRepository meteredRepository =
    new MeteredChatMemoryRepository(
        rawRepository, meterRegistry, "jdbc");

ChatMemory memory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(meteredRepository)
    .maxMessages(12)
    .build();
```

`createJdbcRepository()` ở đây là hàm **giả định** do ứng dụng cung cấp, không phải factory chuẩn của Spring AI. Trong Spring Boot thật, nên cấu hình bean để chọn repository chính xác, không gây dependency cycle hoặc vô tình có hai bean cùng type được inject nhầm.

Nếu cả một wrapper custom và instrumentation tự động đều đo cùng phương thức, có thể bị **đếm hai lần** hoặc có hai metric mang ý nghĩa tương tự. Kiểm kê nguồn metric và đặt tên rõ phạm vi trước khi thêm.

### 7.2. Phân biệt số lượng message với số lượng conversation

Có thể đo tổng số message trả về mỗi lần `find` qua `DistributionSummary`:

```java
List<Message> history = repository.findByConversationId(id);

DistributionSummary.builder("ai.memory.history.message_count")
    .description("Số message đọc về ở mỗi lần lấy history")
    .tag("memory_kind", "message_window")
    .register(registry)
    .record(history.size());
```

Đây là ví dụ đo **phân phối kích thước history**, không cần tag ID. Trong production, nên đăng ký summary một lần ở lúc khởi tạo để tránh thao tác lookup/builder không cần thiết trong hot path. Số message cũng **không tương đương số token**; muốn đo token phải dùng tokenizer/usage đúng model.

## 8. Streaming metrics mà không gắn conversationId

Streaming giữ nhiều request đang hoạt động trong thời gian dài. Những số đo hữu ích:

- Số stream đang hoạt động **trên instance** hoặc toàn cụm (sau khi cộng đúng chiều).
- Thời gian từ request tới chunk nội dung đầu tiên.
- Tổng thời gian của stream, theo `complete/error/cancel`.
- Tốc độ chunk/token theo nhóm model/mode hữu hạn.
- Lượng stream bị admission control từ chối.
- Số timeout, memory read/write failures, provider 429 và cancelled subscriptions.

Không cần một Gauge riêng cho từng `conversationId`. Một Gauge của **tổng active streams** có ích hơn và không làm tăng series theo từng người dùng.

### 8.1. Mẫu Java: đo stream lifecycle

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import reactor.core.publisher.Flux;

final class ChatStreamMetrics {
    private final MeterRegistry registry;
    private final AtomicInteger active = new AtomicInteger();

    ChatStreamMetrics(MeterRegistry registry) {
        this.registry = registry;
        Gauge.builder("ai.chat.stream.active", active, AtomicInteger::get)
            .description("Số subscription stream hiện hoạt trên instance")
            .register(registry);
    }

    Flux<String> instrument(Flux<String> source) {
        return Flux.defer(() -> {
            long start = System.nanoTime();
            AtomicBoolean counted = new AtomicBoolean();
            AtomicBoolean firstContent = new AtomicBoolean();

            return source
                .doOnSubscribe(s -> {
                    active.incrementAndGet();
                    counted.set(true);
                })
                .doOnNext(chunk -> {
                    if (!chunk.isEmpty()
                            && firstContent.compareAndSet(false, true)) {
                        registry.timer("ai.chat.stream.first_content")
                            .record(Duration.ofNanos(
                                System.nanoTime() - start));
                    }
                })
                .doFinally(signal -> {
                    if (counted.get()) {
                        active.decrementAndGet();
                    }
                    registry.timer(
                        "ai.chat.stream.duration",
                        "signal", signal.name().toLowerCase()
                    ).record(Duration.ofNanos(
                        System.nanoTime() - start));
                });
        });
    }
}
```

`Flux.defer(...)` tạo trạng thái riêng cho mỗi subscription. `doFinally` thấy `ON_COMPLETE`, `ON_ERROR` hoặc `CANCEL` để ghi duration và trả bộ đếm hoạt động.

**Giới hạn ví dụ:**

1. Giá trị `signal` đến từ tập enum Reactor có giới hạn; có thể chuẩn hóa về `complete/error/cancel/other` theo metric contract.
2. `first_content` đo chunk content đầu tiên **được quan sát trong Flux này**, không nhất thiết trùng “token đầu tiên do provider sinh”, bởi có thể có thời gian ACL/memory ở upstream trước khi source được tạo.
3. Nếu stream bị hủy mà chưa có chunk, Timer first-content không ghi sample; phải có metric khác cho tỷ lệ không nhận chunk.
4. Nếu một lỗi xảy ra trước khi chuỗi có thể nhận `onSubscribe`, cần kiểm thử cleanup và metric; không dùng ví dụ như bảo đảm tất cả kiểu failure đều được xử lý.
5. `active` đo trên **instance**, cần cộng qua instance nếu muốn tổng cluster. Không tạo một `AtomicInteger` mới trong mỗi request cho cùng tên Gauge.
6. Không gọi `subscribe()` thủ công chỉ để “đo metrics”: giữ subscription dưới quyền WebFlux hoặc caller.

### 8.2. Số stream không bằng số thread

Một hệ thống WebFlux có thể phục vụ nhiều streaming connections trên ít event-loop thread nếu I/O non-blocking. Ngược lại, đọc JDBC trong Memory Advisor có thể chặn thread không phù hợp nếu scheduling sai.

Các chỉ số cần kết hợp:

| Chỉ số | Nói lên điều gì? |
| --- | --- |
| `activeStreams` | Số subscription còn sống |
| `admissionRejected` | Hệ thống bảo vệ sức chứa trước khi gọi provider |
| `repository.duration` | Độ trễ đọc/ghi memory |
| Time-to-first-content | Tổng thời gian chờ trước khi UI thấy nội dung |
| Connection pool pending | Database thiếu connection hay không |
| Provider 429/timeout | Hạn mức hoặc lỗi nhà cung cấp model |
| In-flight theo **nhóm tenant tier** | Phân bố tài nguyên theo gói dịch vụ đã duyệt |

Không dùng tag từng ID để đo concurrency theo conversation. Nếu chính sách chỉ cho **một stream/conversation**, một keyed gate có thể theo dõi state nội bộ; metric chỉ cần đếm số lượt bị từ chối do `reason=conversation_busy`.

## 9. Quan sát VectorStore và memory ngữ nghĩa

`VectorStoreChatMemoryAdvisor` tìm theo ngữ nghĩa, có thể áp dụng filter theo `conversationId`. Để giám sát hiệu năng, có thể đo:

| Metric minh họa | Tag thích hợp | Điều cần tránh |
| --- | --- | --- |
| `ai.vector.search.duration` | `store=pgvector/redis/other`, `outcome` | `conversationId` hoặc raw query text |
| `ai.vector.search.results` | `memory_kind=semantic` | `documentId` trên mỗi kết quả |
| `ai.vector.embedding.duration` | `model_group` theo allowlist | Payload, user ID |
| `ai.vector.filter.failures` | `error_kind=unsupported/invalid/other` | Metadata filter expression có ID nguyên văn |
| `ai.vector.documents.write_count` | `operation=upsert/delete` | Document ID hoặc source URL nguyên văn |

**Quan trọng:** chỉ số `filter.failures` không thay kiểm tra phân quyền. Một backend có thể trả kết quả mà không áp dụng filter; lúc đó không nhất thiết có exception. Phải có test integration đối chiếu metadata từng document, đặc biệt với hai conversation khác nhau có text rất giống nhau.

Với một yêu cầu bị từ chối do owner ACL, nên có Counter `reason=forbidden` với nhãn hữu hạn, nhưng **không** ghi `conversationId` bị truy cập trái phép vào metric. Thông tin chi tiết có thể nằm trong audit event bảo mật được truy cập theo quyền.

## 10. Observations và traces: high-cardinality không phải “miễn phí”

Micrometer Observation phân biệt *low-cardinality key values* và *high-cardinality key values* cho các handler như metrics/tracing. Ý định phổ biến là:

- Low-cardinality keys được dùng cho metric tags khi Observation đi qua meter handler.
- High-cardinality keys có thể được trình bày trong tracing/span context tùy handler/cấu hình, **không nên được đưa vào metric tags**.

Ví dụ **không chứa định danh cá nhân**:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

String result = Observation
    .createNotStarted("ai.chat.turn", observationRegistry)
    .lowCardinalityKeyValue("mode", "call")
    .lowCardinalityKeyValue("memory_kind", "message_window")
    .observe(() -> chatService.handleAuthorizedTurn());
```

`observationRegistry`, `chatService` ở đây là thành phần đã có của ứng dụng. Ví dụ thể hiện **low-cardinality metric dimensions**, không giả định framework tự động bảo vệ mọi thuộc tính được các instrumentation khác ghi.

### 10.1. Nếu cần liên hệ tới một hội thoại cụ thể

Một hệ tracing có thể lưu **mã tham chiếu nội bộ** làm span attribute nếu chính sách cho phép, với mức sampling và thời hạn phù hợp:

```text
Span:
  name = "ai.chat.turn"
  attributes:
    mode = "stream"
    memory.kind = "message_window"
    conversation.ref = "<opaque reference; restricted access>"

Metrics:
  name = "ai.chat.turn"
  labels:
    mode = "stream"
    memory_kind = "message_window"
  // KHÔNG có conversation.ref
```

Một trace chứa correlation ID vẫn có thể bị truy xuất hoặc export; không ghi raw conversation ID, email, prompt và tool payload chỉ vì nó là “high-cardinality trace attribute”. Dùng audit store có ACL nếu cần tra cứu nghiệp vụ chính xác, thay vì tận dụng trace làm kho lưu vô hạn.

**Traces cũng có chi phí và cardinality riêng.** Sampling, span limit, attribute limit, storage retention và quản lý quyền vẫn cần được cấu hình theo mục đích.

## 11. Guardrail: chặn high-cardinality tag bằng MeterFilter

**Biện pháp tốt nhất vẫn là sửa code sinh meter.** Nhưng một lớp phòng thủ nữa có thể ngăn vô tình export những metric bị gắn ID.

Ví dụ một bean Micrometer `MeterFilter` từ chối meter có tag key thuộc danh sách cấm:

```java
import java.util.Locale;
import java.util.Set;

import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.config.MeterFilterReply;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MetricCardinalityPolicy {
    private static final Set<String> FORBIDDEN = Set.of(
        "conversationid", "conversation_id", "conversation.id",
        "userid", "user_id", "user.id",
        "turnid", "turn_id", "turn.id",
        "sessionid", "session_id", "session.id",
        "requestid", "request_id", "request.id",
        "traceid", "trace_id", "trace.id"
    );

    @Bean
    MeterFilter denyUnboundedIdentityTags() {
        return new MeterFilter() {
            @Override
            public MeterFilterReply accept(Meter.Id id) {
                boolean forbidden = id.getTags().stream()
                    .map(tag -> tag.getKey()
                        .toLowerCase(Locale.ROOT))
                    .anyMatch(FORBIDDEN::contains);

                return forbidden
                    ? MeterFilterReply.DENY
                    : MeterFilterReply.NEUTRAL;
            }
        };
    }
}
```

**Giới hạn của filter:**

1. Nó bảo vệ một số **tên tag** đã biết, không nhận diện mọi biến thể như `conv` hoặc ID bị nhét vào tag khác/tên metric.
2. Các meter bị từ chối có thể **biến mất** khỏi dashboard; phải cảnh báo và sửa nguồn đăng ký meter, không âm thầm coi “metric không có lỗi”.
3. Không thay thế allowlist tag và giới hạn giá trị ở cấp instrumentation.
4. Không thay thế cardinality limit/sampling ở collector/TSDB và các chính sách về PII.
5. Phải kiểm thử việc filter được áp dụng ở registry/bean thực sự được exporter sử dụng; môi trường có nhiều `MeterRegistry` có thể khác nhau.

### 11.1. Giới hạn số giá trị của một tag

Micrometer còn có một số cơ chế `MeterFilter` hỗ trợ giới hạn số giá trị tag, như `maximumAllowableTags(...)` ở các phiên bản phù hợp. Có thể dùng làm **cầu chì an toàn** cho một metric family và tag được giám sát, ví dụ một tag `model_group` đột nhiên tăng ngoài danh mục.

Nhưng “cho phép tối đa 100 conversation IDs đầu tiên rồi từ chối phần còn lại” **không** là thiết kế quan sát tốt: kết quả metric sẽ thiên lệch, khó giải thích và có thể bỏ lỡ traffic thật. Hãy **loại bỏ ID khỏi labels ngay từ nguồn**.

### 11.2. Guardrail ở collector/exporter

Tùy stack, có thể bổ sung:

- Giới hạn samples/series cho mỗi scrape hoặc mỗi tenant observability.
- Allowlist các metric family quan trọng.
- Drop/relabel những labels nguy hiểm trước khi remote write (nếu chắc chắn không làm gộp/đếm sai series).
- Alert khi scrape size, số series mới, rejected samples hoặc remote-write backlog tăng bất thường.

**Cẩn trọng:** xóa một label high-cardinality **sau khi** ứng dụng đã phát nhiều series giống nhau có thể tạo ra va chạm label set ở collector. Cần hiểu semantics của relabeling/aggregation và exporter; ưu tiên sửa instrumentation để tạo **một meter tổng hợp đúng ngay từ đầu**.

## 12. Dự toán cardinality trước khi triển khai

Một bảng ngân sách đủ đơn giản cho review:

| Metric family | Tập tags định dùng | Trần tổ hợp ước tính | Owner duyệt |
| --- | --- | ---: | --- |
| `ai.memory.repository.duration` | operation(4) × outcome(2) × backend(3) | 24 / instance | Nhóm backend |
| `ai.chat.stream.duration` | signal(4) × mode(2) | 8 / instance | Nhóm API |
| `ai.vector.search.duration` | store(3) × outcome(2) | 6 / instance | Nhóm AI platform |
| `ai.model.calls` | model_group(4) × outcome(3) | 12 / instance | Nhóm AI platform |
| `ai.chat.stream.active` | Không có custom tags | 1 / instance | Nhóm API |

Các con số là **kịch bản minh họa**, chưa kể `job`, `instance`, cluster labels hoặc các chuỗi phụ của Timer/histogram. Khi publish histogram, phải tính **bucket count + sum + count** cho mỗi tổ hợp.

### 12.1. Ngân sách theo tầng

Đặt trần ở ba tầng:

1. **Tại code:** danh mục tag cho từng meter, kiểm tra không có ID tùy ý.
2. **Tại registry/exporter:** metric allowlist, meter filter, giới hạn thời gian/chi phí scraping.
3. **Tại TSDB:** dự báo số active series và churn, quota ingestion, retention, remote-write budget.

Một giới hạn tổng số series vẫn hữu ích để phát hiện sự cố, nhưng nếu vượt quota và hệ thống drop metrics thì observability suy giảm. Tốt hơn là phát hiện cardinality mới ngay trong test/CI trước khi ảnh hưởng production.

## 13. Prometheus/PromQL: điều tra bằng chiều ít giá trị

Các truy vấn sau giả định Timer `ai.memory.repository.duration` được export qua Prometheus với tên mẫu `ai_memory_repository_duration_seconds_count`, `_sum` và, **nếu đã bật histogram**, `_bucket`. Tên export cuối cùng phụ thuộc registry/naming convention và cấu hình; luôn xem endpoint metrics của ứng dụng thực tế.

### 13.1. Tốc độ gọi repository theo thao tác

```promql
sum by (operation, outcome) (
  rate(ai_memory_repository_duration_seconds_count[5m])
)
```

Query trả tốc độ request/giây của các operation/outcome. Nó không cần conversation ID và đủ để biết `find`, `save` hay `delete` đang bị lỗi nhiều hơn.

### 13.2. Độ trễ trung bình

```promql
sum(rate(ai_memory_repository_duration_seconds_sum[5m]))
/
sum(rate(ai_memory_repository_duration_seconds_count[5m]))
```

Đây là **mean latency**, không phải p95. Cần chú ý mẫu số bằng 0 khi không có traffic; dashboard/alert nên xử lý tình huống no data.

### 13.3. P95 khi histogram được cấu hình

```promql
histogram_quantile(
  0.95,
  sum by (le, operation) (
    rate(ai_memory_repository_duration_seconds_bucket[5m])
  )
)
```

Đây là phép ước lượng p95 **theo operation** từ các bucket. Nó chỉ hoạt động nếu histogram đã thực sự được xuất; một Timer chỉ xuất count và sum thì không thể tính p95 toàn hệ thống bằng công thức trên.

Trong Spring Boot/Micrometer, bạn có thể cân nhắc cấu hình histogram cho **những timer SLO thực sự cần**:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        ai.memory.repository.duration: true
```

Property và naming theo bản Spring Boot đang dùng phải được đối chiếu. Bật histogram cho **mọi** timer với quá nhiều labels có thể tăng lượng series đáng kể; budget từ mục 12 càng quan trọng.

### 13.4. Nhìn số series đang có

Một số truy vấn khám phá:

```promql
count({__name__=~"ai_memory_.*"})
```

```promql
topk(
  10,
  count by (__name__) (
    {__name__=~"ai_.*"}
  )
)
```

Chúng giúp ước lượng số chuỗi thuộc các nhóm metric đang có trong Prometheus, nhưng không thay thế dashboard/metadata do hệ TSDB cung cấp về active series, churn và remote-write ingestion. Đừng chạy truy vấn regex quá rộng trên cụm rất lớn một cách liên tục.

### 13.5. Không dùng group by conversationId

```promql
# Tránh thiết kế metric buộc phải query như thế này:
sum by (conversationId) (
  rate(ai_memory_repository_duration_seconds_count[5m])
)
```

Không chỉ query có thể tốn chi phí: **vấn đề gốc đã xảy ra từ lúc label conversationId được đăng ký/export**. Việc bỏ `group by` trong dashboard không xóa những series đã tạo.

## 14. Đo cost và token mà không biến mỗi lượt thành một series

Một số số đo AI quan trọng nhưng dễ bị thiết kế sai:

| Chỉ số | Loại đo gợi ý | Tags an toàn hơn |
| --- | --- | --- |
| Số model calls | Counter | mode, model_group, outcome |
| Token input/output | DistributionSummary hoặc Counter theo loại token | model_group, token_type |
| Tổng chi phí ước tính | Counter/tổng hợp tài chính | model_group, environment |
| Time-to-first-content | Timer | mode, provider_group |
| Vector search latency | Timer | store, outcome |
| Số RAG chunks | DistributionSummary | memory_kind, retrieval_mode |
| Độ dài history | DistributionSummary | memory_kind |
| Số lượt retry | Counter | retry_reason, stage |
| Số lời gọi tool | Counter | tool_category, outcome |
| Lượt xử lý idempotency conflict | Counter | reason |

**Lưu ý:** nếu giá model thay đổi hoặc có nhiều hợp đồng tính phí, “estimated cost” là số liệu dự toán; billing chuẩn cần nguồn tính phí và đối soát riêng. Không gắn `turnId` vào Counter để tạo hóa đơn. Nếu cần chi phí **theo khách hàng**, tính ở service nghiệp vụ hoặc event/usage ledger có ACL và khả năng truy vấn theo tenant; metric tổng hợp phục vụ SLO và capacity.

### 14.1. Tool name có chắc ít giá trị?

Với ứng dụng có 8 tool được đăng ký cứng, tag `tool_name` có thể quản lý được. Nhưng nếu cho tenant định nghĩa hàng nghìn tool với tên tùy ý, tên tool trở thành high-cardinality. Khi đó dùng `tool_category` theo phân loại cố định và giữ tên chi tiết trong hệ truy vấn sự kiện có quyền.

### 14.2. Đếm token cũng có sai số

Số message của `MessageWindowChatMemory` không tương đương số token; memory vector có thể đưa vào prompt nhiều đoạn dài. Một chỉ số token nên dựa trên usage của model/provider hoặc tokenizer phù hợp, và phải phân biệt input, output, prompt bổ sung, tool/media khi API tính phí.

Không đưa nguyên văn prompt hoặc retrieved documents vào metrics. Đo độ dài, số lượng và thời gian giúp đánh giá chi phí mà không cần lưu nội dung nhạy cảm.

## 15. Giám sát tính nhất quán và an toàn dữ liệu

Trong Spring AI Memory Advisors, hiệu năng chỉ là một phần. Hệ thống còn cần nhận biết:

- Lượt user/assistant bị ghi trùng sau retry.
- Hai lượt đồng thời cùng `conversationId` gây lost update.
- Stream bị cancel nhưng history bị coi là đã hoàn tất.
- Conversation đã xóa bị request cũ ghi lại.
- Vector memory tìm nhầm tài liệu khác tenant do filter/ACL sai.
- Repository lỗi giải mã/timeout nhưng app trả lời như không có memory.

Những sự kiện này có thể đo bằng **Counter theo loại vi phạm** và báo cáo chi tiết vào audit log/traces đã kiểm soát:

| Counter minh họa | Tags hữu hạn | Dữ liệu cần ở nơi khác |
| --- | --- | --- |
| `ai.memory.consistency.violations` | kind=duplicate/lost_update/other | Turn ID, bằng chứng snapshot trong audit |
| `ai.memory.write.rejected` | reason=deleting/conflict/unauthorized | Conversation/owner liên quan trong hệ được phân quyền |
| `ai.chat.turn.retries` | stage=ingress/model/tool | Correlation và source request |
| `ai.vector.filter.validation_failure` | reason=wrong_scope/no_filter | Document metadata giả/test fixture |
| `ai.chat.stream.terminated` | result=complete/cancel/error | State của từng turn trong ledger |

**Không dùng metrics như bằng chứng duy nhất** rằng không còn dữ liệu nhạy cảm: cần test/đối soát với repository, Vector Store, media, cache và bản sao theo chính sách. Counter chỉ cho biết hệ thống **đã phát hiện** điều gì, không bảo đảm mọi lỗi đã được phát hiện.

### 15.1. Một lỗi bảo mật có nên gắn conversationId để điều tra nhanh?

Không. Tạo label per conversation cho lỗi bảo mật vẫn tạo cardinality và có thể lộ ID bị tấn công. Ghi một metric `reason=unauthorized` để cảnh báo tổng thể; chi tiết có thể nằm trong một **security audit event** với ACL, tenant scope, masking và thời hạn lưu phù hợp.

Một kẻ tấn công có thể gửi vô số conversation ID giả. Nếu mỗi ID trở thành một nhãn, chính hệ giám sát có thể bị gây quá tải thông qua input không đáng tin — một dạng **cardinality attack**.

## 16. Kiểm thử tự động: 10.000 conversation nhưng số meter vẫn ổn định

Điều quan trọng là test theo **số lượng ID duy nhất**, không chỉ chạy lại một hội thoại nhiều lần.

### 16.1. JUnit với SimpleMeterRegistry

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;

class MemoryMetricCardinalityTest {

    @Test
    void distinctConversationsMustNotCreateMoreMeterIds() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            ChatMemoryRepository delegate =
                new InMemoryChatMemoryRepository();
            ChatMemoryRepository observed =
                new MeteredChatMemoryRepository(delegate, registry, "jdbc");

            for (int i = 0; i < 10_000; i++) {
                observed.findByConversationId("conv-" + i);
            }

            long matching = registry.getMeters().stream()
                .filter(meter -> meter.getId().getName()
                    .equals("ai.memory.repository.duration"))
                .count();

            assertThat(matching).isEqualTo(1);
            assertThat(registry.getMeters().stream()
                .flatMap(meter -> meter.getId().getTags().stream())
                .noneMatch(tag -> tag.getKey()
                    .equalsIgnoreCase("conversationId")))
                .isTrue();
        }
    }
}
```

Mã này giả định dependency Micrometer, JUnit 5, AssertJ và một repository in-memory phù hợp phiên bản Spring AI đã chọn. Trên một số version, tên implementation/package hoặc cách cung cấp repository test có thể khác. **Test dùng in-memory chỉ để xác nhận cardinality của instrumentation**, không kiểm tra durability hay concurrency của persistence backend.

**Kỳ vọng:** 10.000 IDs khác nhau nhưng tất cả lần đọc thành công đều đi vào **một Meter.Id** vì operation, outcome và backend không đổi. Nếu test thêm find/save/delete và success/error, số Meter.Id tăng theo **danh mục hữu hạn đã thiết kế**, không theo số IDs.

### 16.2. Test trường hợp error và filter cấm

Viết thêm các trường hợp:

1. Delegate ném một lỗi test; wrapper phải ghi `outcome=error` thay vì tạo label theo message của exception.
2. Một đoạn instrumentation cố tình đăng ký tag `conversationId`; `MeterFilter` phải từ chối meter đó.
3. Các tag `user_id`, `requestId`, `session_id` cũng bị chặn theo chính sách.
4. Đổi backendTag sang giá trị tùy ý như `"jdbc-user-42"` phải bị từ chối bởi allowlist.
5. Dù đọc 10.000 IDs, memory meter count không tăng tuyến tính theo IDs.
6. Trường hợp có nhiều MeterRegistry, filter phải gắn vào đúng registry exporter.

Đừng chỉ test tổng số metrics nếu framework còn tự tạo meter hệ thống trong background; lọc đúng **metric family** được giao và kiểm tra tag set thực tế.

### 16.3. Test từ một request thật

Sau unit test, tích hợp một `ChatClient` với `MessageChatMemoryAdvisor`, `MessageWindowChatMemory` và repository wrapper. Tạo N conversation riêng, gửi hai lượt mỗi ID bằng fake model để tránh phí thật:

- Kiểm tra history đúng conversation, không trộn memory.
- Kiểm tra số meter không tăng cùng N.
- Quan sát Timer count tăng theo số **thao tác repository**, không phải số conversation.
- Test một request bị timeout/error: outcome được phân loại, không log raw user text.
- Nếu có streaming, kiểm tra active Gauge trở về 0 sau complete/error/cancel.

Hai mục tiêu phải cùng đạt: **memory vẫn chính xác theo ID**, nhưng **metrics chỉ tổng hợp theo các loại thao tác hữu hạn**.

## 17. Runbook xử lý sự cố cardinality trong production

### 17.1. Dấu hiệu cảnh báo

Các biểu hiện có thể liên quan:

- Số active series/new series tăng đột ngột sau một deployment.
- Scrape size hoặc scrape duration tăng; một số target mất metric.
- Remote write backlog tăng, storage cost tăng.
- Query p95/SLO dashboard timeout.
- Heap của ứng dụng hoặc Micrometer registry tăng cùng số user/conversation mới.
- Một endpoint nhận input ID tùy ý tạo số meter mới bất thường.

### 17.2. Điều tra theo trình tự an toàn

1. Kiểm tra các **metric family mới** và thay đổi tag schema sau bản phát hành.
2. So sánh số unique tag values trên staging/production nếu tooling hỗ trợ, tránh xuất dữ liệu nhạy cảm ra ngoài.
3. Xác định tag nào tăng theo input: `conversationId`, `userId`, raw URI, exception message…
4. Tìm **điểm đăng ký meter** trong code hoặc auto-instrumentation; xác minh hệ thống không đang biến một trường high-cardinality thành tag.
5. Áp dụng biện pháp giảm tác động ở exporter/TSDB **có kiểm soát** nếu cần, đồng thời sửa instrumentation nguồn.
6. Triển khai bản sửa có thử nghiệm cardinality, kiểm tra đồ thị series mới và độ trễ giám sát.
7. Đánh giá lại dashboard/alert nếu có series bị drop hoặc tên tag thay đổi.

### 17.3. Vì sao “xóa tag ở Grafana” không sửa được?

Khi Grafana chỉ hiển thị tổng theo operation, Prometheus vẫn phải **lưu/index** các series có ID vì label đã được xuất từ nguồn. Một query `sum without(conversationId)(...)` có thể gộp kết quả hiển thị, nhưng không loại bỏ chi phí ingestion và storage đã phát sinh.

Sửa đúng là **ngừng tạo/đăng ký meter theo từng conversation**, kết hợp chính sách tags và cơ chế observability phù hợp.

### 17.4. Chuyển ID từ metric tag sang trace/log cần làm gì?

Đừng sao chép nguyên label sang mọi trace/log. Hãy xác định:

- Người dùng/điều tra viên nào có quyền xem?
- ID có lộ thông tin riêng tư hay có thể nối với PII không?
- Thời gian lưu bao lâu, có cơ chế xóa theo yêu cầu không?
- Cần lấy mẫu bao nhiêu phần trăm request?
- Có thể điều tra qua `traceId`, `turnId` mã hóa/pseudonymized hoặc audit reference không?
- Có cần truy vấn theo từng hội thoại thường xuyên đến mức nên làm một kho analytics riêng không?

**Quyền riêng tư vẫn là một phần của thiết kế observability**, không phải việc xử lý sau khi hệ giám sát đã được triển khai.

## 18. Năm bài thực hành

### Bài A — Tái hiện cardinality explosion

1. Dùng `SimpleMeterRegistry` trong một test độc lập.
2. Tạo 5.000 ID giả `conv-1…conv-5000`.
3. Đăng ký Timer với tag `conversationId` ở mỗi lượt rồi đếm `Meter.Id`.
4. Chạy phiên bản không có tag ID, chỉ có `operation=find` và `outcome=success`.
5. So số meter, thời gian tạo và dùng bộ nhớ theo môi trường test; không dùng dữ liệu người dùng thật.

**Đạt khi:** giải thích được vì sao một tag mới có thể tăng series gần tương ứng số ID khác nhau và vì sao hash ID không giải quyết bản chất.

### Bài B — Bọc ChatMemoryRepository bằng metrics ít nhãn

1. Tạo wrapper `MeteredChatMemoryRepository` như mục 7.
2. Cấu hình `MessageWindowChatMemory` với wrapper.
3. Gửi nhiều lượt trên ít nhất 100 conversation bằng fake model.
4. Kiểm tra `operation/find/save/delete` và `outcome/success/error` có giá trị hữu hạn.
5. So readback của từng history và Meter.Id count.

**Đạt khi:** history không trộn ID nhưng số meter không tỷ lệ với số conversation.

### Bài C — Xây guardrail không làm mất số đo quan trọng

1. Cấu hình `MeterFilter` chặn các key `conversationId`, `user_id` và `request_id`.
2. Thêm test cố tình đăng ký metric sai.
3. Xác nhận meter sai bị từ chối, meter hợp lệ vẫn được thu thập.
4. Sửa source code để không sinh metric sai; không xem filter là giải pháp duy nhất.
5. Tạo checklist review tag schema áp dụng khi thêm metric mới.

**Đạt khi:** không chỉ drop series mà còn có quy trình phát hiện/sửa instrumentation vi phạm từ đầu.

### Bài D — Dựng dashboard memory và streaming

1. Đo thời gian `find/save/delete` qua Timer, bật histogram cho metric mục tiêu khi cần.
2. Dùng PromQL tính rate theo operation, error ratio và p95 theo operation.
3. Thêm Gauge active streams và Counter terminate/cancel hoặc metrics tương đương.
4. Tạo dashboard báo tăng error/latency/active, nhưng không hiện per-ID labels.
5. Dùng một trace hoặc log test có quyền để điều tra một yêu cầu cụ thể.

**Đạt khi:** dashboard trả lời được hệ thống chậm/lỗi ở giai đoạn nào mà không cần nhãn conversation ID.

### Bài E — Bảo mật, scale và ngân sách series

1. Mô phỏng 10.000 conversation và hai tenant tier khác nhau.
2. Tạo ngân sách cardinality cho từng metric family và tính thêm histogram buckets, pod labels.
3. Thử input ác ý gửi nhiều conversation ID ngẫu nhiên; số meter không được tăng theo input.
4. Bật tracing/logging theo chính sách, kiểm tra không lộ prompt, raw `conversationId`, token và tool payload ra hệ không được cấp quyền.
5. So active series, scrape duration, remote-write backlog và chi phí giám sát trước/sau sửa.

**Đạt khi:** có test bảo vệ trước cardinality attack và vẫn truy vết được sự cố theo cách an toàn.

## 19. Những sai lầm thường gặp

| Ngộ nhận hoặc lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| “Mỗi conversation có Timer riêng sẽ dễ debug hơn.” | Series tăng theo số conversation | Metric tổng hợp; trace/log/audit cho từng ID |
| “Hash conversationId rồi dùng làm tag là ổn.” | Số giá trị gần như không đổi | Bỏ ID khỏi metric labels |
| “Chỉ gắn ID vào error metric nên ít.” | Kẻ tấn công có thể tạo nhiều lỗi/ID | Tag error type hữu hạn |
| “Đã dùng `maxMessages=10` thì cardinality thấp.” | Window size khác số conversation | Kiểm soát tags độc lập với policy memory |
| “Tag `tenantId` luôn ít giá trị.” | Tenant count có thể tăng rất lớn | Dùng tier hoặc hệ analytics có ACL |
| “`requestId` chỉ xuất hiện một lần nên không đáng lo.” | Mỗi request tạo series mới | Correlation trong trace/log |
| “Metric name gắn ID khác tag gắn ID.” | Cả hai tạo nhiều time series | Giữ tên/tags cố định theo schema |
| “Bật histogram miễn phí.” | Nhân số series theo buckets | Chỉ bật cho SLO cần thiết và dự toán |
| “Group by ít nhãn ở Grafana là đủ.” | Ingestion vẫn chứa mọi chuỗi có ID | Sửa instrumentation từ nguồn |
| “MeterFilter deny xong là đã sửa.” | Có thể mất metric, chưa sửa code nguồn | Test/alert và giảm cardinality từ nguồn |
| “Có thể đưa mọi ID sang traces vô hạn.” | Trace cost và privacy tăng | Sampling, retention và ACL |
| “Counter metric cho biết sự cố an toàn đã hết.” | Counter chỉ ghi trường hợp phát hiện | Đối soát dữ liệu và kiểm thử scope |
| “Số message bằng số token.” | Context cost không được đo đúng | Tokenizer/provider usage |
| “Log nguyên prompt để điều tra nhanh.” | Lộ dữ liệu cá nhân/bí mật | Synthetic data, masking và access control |

## 20. Câu hỏi ôn tập

1. Một time series được xác định bởi những yếu tố nào trong mô hình metric có labels?
2. Vì sao `conversationId` thường có cardinality tăng theo quy mô sản phẩm?
3. Điều gì xảy ra khi nhân operation, outcome, backend, pod và conversation ID?
4. Churn khác active cardinality như thế nào?
5. Vì sao giới hạn `MessageWindowChatMemory.maxMessages` không giới hạn số meter?
6. Hash conversation ID rồi làm tag có giải quyết vấn đề cardinality không?
7. Vì sao `userId`, `turnId`, raw URI và exception message cũng có rủi ro?
8. Nêu năm tag hữu hạn phù hợp khi đo `ChatMemoryRepository`.
9. Cần đo những gì để biết memory repository chậm mà không cần biết từng ID?
10. Traces và logs hỗ trợ điều tra một cuộc hội thoại thế nào mà metrics không làm tốt?
11. Vì sao raw ID trong traces vẫn cần quy định privacy, sampling và retention?
12. Trong wrapper repository, phải đo `success/error` ở thời điểm nào?
13. Vì sao p95 qua PromQL histogram đòi có chuỗi `_bucket`?
14. Làm sao đo active streams mà không tạo một Gauge cho mỗi conversation?
15. Vì sao backpressure/provider latency cần metric riêng ngoài memory repository?
16. Tại sao label `conversationId` có thể bị khai thác thành cardinality attack?
17. `MeterFilter` có lợi ích và giới hạn gì trong bảo vệ tag schema?
18. Làm sao kiểm thử 10.000 ID mà số Meter.Id không tăng tuyến tính?
19. Vì sao bỏ `group by (conversationId)` trên dashboard không sửa được TSDB?
20. Khi có yêu cầu đo chi phí **theo tenant cụ thể**, vì sao không mặc định gắn mọi tenantId vào mọi metric?

**Ghi nhớ:** `conversationId` là một **khóa nghiệp vụ có rất nhiều giá trị**, cần giữ đúng trong `ChatMemory` và kiểm tra quyền ở backend, nhưng **không phù hợp làm nhãn metric**. Hãy đo repository, Advisor, streaming, model và `VectorStore` theo operation, outcome, mode và các chiều **ít giá trị được kiểm soát**; tính ngân sách series cả khi dùng histogram và nhiều instance. Khi phải điều tra một hội thoại, dùng trace/log hoặc audit có ACL và retention phù hợp. Kiểm thử Meter.Id count với hàng nghìn conversation giả, đặt guardrail ở source/registry/TSDB và bảo vệ luôn privacy để hệ giám sát vẫn đáng tin ngay khi ứng dụng tăng trưởng hoặc gặp sự cố.

## Tài liệu tham khảo

- [Micrometer — Meter Concepts](https://docs.micrometer.io/micrometer/reference/concepts/meters.html): identity, tag và các loại meter.
- [Micrometer — Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html): chấp nhận/từ chối, chuẩn hóa tag và giới hạn giá trị.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation/components.html): phân biệt low/high-cardinality key values và handler.
- [Spring Boot — Metrics (Actuator)](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): registry, histogram và cấu hình observation/metrics.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): vai trò `ChatMemory`, repository và Memory Advisor.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): quan sát model, ChatClient và các thành phần AI theo phiên bản.
- [Prometheus — Metric and Label Naming](https://prometheus.io/docs/practices/naming/): thiết kế tên/label có thể truy vấn và duy trì.
- [Prometheus — Histogram and Summary](https://prometheus.io/docs/practices/histograms/): bucket, quantile và chi phí/độ chính xác của histogram.
