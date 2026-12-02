# Đặt ngân sách, hạn mức và ngưỡng cảnh báo cho ứng dụng

Một ứng dụng Spring AI có thể tạo chi phí và tải hệ thống qua nhiều loại hoạt động: gọi chat model, tạo embedding, truy xuất dữ liệu, moderation, sinh ảnh, tool calling và retry. Nếu chỉ theo dõi hóa đơn cuối tháng hoặc đặt một giới hạn request chung, nhóm vận hành khó biết tenant nào đang tiêu thụ nhiều tài nguyên, tính năng nào vượt ngân sách hoặc khi nào cần giảm tải trước khi provider trả lỗi.

Ngân sách và hạn mức cần được thiết kế từ cấp request tới tenant và toàn hệ thống. Ứng dụng phải quyết định trước khi gọi model: request có đủ quota, token budget, thời gian và concurrency hay không; sau khi gọi xong phải ghi nhận usage thực tế hoặc trạng thái ước lượng. Metrics và alert thresholds giúp phát hiện xu hướng vượt ngân sách, latency xấu đi, quota cạn hoặc provider bị quá tải.

Bài học này trình bày cách đặt latency/cost/token budget, giới hạn số request và tài nguyên, quản lý quota theo tenant/provider, kiểm soát concurrency và queue, áp dụng admission control, đo usage bằng Micrometer và xây cảnh báo dựa trên SLO, error budget cùng mức sử dụng thực tế.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt budget, quota, rate limit, concurrency limit và timeout.
- Xác định giới hạn ở cấp request, user/tenant, provider/model và toàn hệ thống.
- Đặt token, cost, latency, context, media và workflow budget.
- Reservation quota trước request và đối soát usage sau response.
- Ngăn request đồng thời vượt quota hoặc ngân sách.
- Thiết kế admission control, queue bound và degraded mode.
- Ghi usage, latency, error và quota metrics bằng Micrometer.
- Đặt cảnh báo theo ngưỡng sử dụng, SLO và error-budget burn rate.
- Tránh metric cardinality cao và cảnh báo gây nhiễu.

## 1. Phân biệt budget và limit

Các khái niệm thường được dùng cùng nhau nhưng có mục đích khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Budget | Phần tài nguyên/chi phí được phép tiêu thụ trong một phạm vi | Tối đa 5 USD cho một workflow hoặc 500 USD mỗi ngày |
| Quota | Lượng sử dụng được cấp cho một chủ thể trong một kỳ | 1.000 request/ngày cho tenant |
| Rate limit | Giới hạn tốc độ request trong một cửa sổ thời gian | 20 request/giây |
| Concurrency limit | Giới hạn số tác vụ đang chạy cùng lúc | Tối đa 8 generation đồng thời |
| Timeout/deadline | Giới hạn thời gian chờ | Một request tối đa 30 giây |
| Resource limit | Giới hạn kích thước hoặc khối lượng đầu vào/đầu ra | 20.000 input tokens, 2 ảnh/request |
| Alert threshold | Ngưỡng kích hoạt cảnh báo hoặc hành động | Báo động khi quota ngày đã dùng 85% |

Một tenant có thể còn quota tháng nhưng vẫn bị rate limit trong một phút. Một request có thể còn token budget nhưng bị từ chối vì concurrency đã đầy. Một tác vụ có thể hoàn tất trong timeout nhưng vượt cost budget. Vì vậy, không thay thế các giới hạn này bằng một con số duy nhất.

### Hard limit và soft limit

- **Hard limit**: request vượt giới hạn sẽ bị từ chối hoặc dừng theo policy.
- **Soft limit**: request vẫn được xử lý nhưng tạo cảnh báo, yêu cầu xác nhận hoặc áp dụng chế độ giảm chất lượng.

Ví dụ, ngưỡng 80% ngân sách tháng có thể là cảnh báo soft; 100% là hard limit. Với tác vụ quan trọng, có thể cho phép vượt nhẹ theo cơ chế approval hoặc emergency budget, nhưng phải ghi nhận người/luồng đã cho phép và thời gian hiệu lực.

## 2. Xác định phạm vi ngân sách

Một ứng dụng AI thường cần nhiều cấp budget cùng tồn tại.

| Phạm vi | Mục đích | Ví dụ giới hạn |
|---|---|---|
| Per request | Không để một request tiêu thụ quá nhiều | Max input/output token, cost cap, deadline |
| Per user | Ngăn một người dùng chiếm dụng tài nguyên | Request/ngày, generation đồng thời |
| Per tenant | Phân bổ công bằng theo khách hàng/gói dịch vụ | Cost/tháng, token/ngày, media storage |
| Per feature | Kiểm soát tính năng có chi phí khác nhau | Image generation quota, RAG context budget |
| Per provider/model | Tôn trọng quota và capacity của upstream | Requests/minute, token/minute, concurrency |
| Global application | Bảo vệ tổng ngân sách và hạ tầng | Tổng cost/ngày, queue size, active calls |

Giới hạn theo tenant phải được áp dụng ở backend dựa trên identity đã xác thực. Không nhận tenant ID, gói dịch vụ hoặc quota từ request body rồi tin trực tiếp.

### Tách budget nghiệp vụ và budget kỹ thuật

Budget nghiệp vụ biểu diễn số tiền hoặc mức sử dụng được cấp cho khách hàng. Budget kỹ thuật biểu diễn capacity của ứng dụng/provider như connection, concurrency, queue và timeout. Hai loại này liên quan nhưng không đồng nhất.

Ví dụ, tenant có thể còn ngân sách tiền nhưng provider đang rate limit toàn vùng. Ngược lại, provider còn capacity nhưng tenant đã hết quota tháng. Ứng dụng cần kiểm tra cả hai trước khi nhận request.

## 3. Lập danh mục tài nguyên cần kiểm soát

Không phải mọi model đều tính phí hoặc tiêu thụ tài nguyên theo cùng cách. Hãy lập danh mục theo abstraction và provider.

| Tác vụ | Tài nguyên cần theo dõi |
|---|---|
| `ChatModel` | Input/output tokens, request count, latency, output length, retry attempts |
| `EmbeddingModel` | Số input tokens hoặc số item, batch size, vector count, latency |
| `ImageModel` | Số ảnh, kích thước, quality/model tier, byte size, generation latency |
| `ModerationModel` | Số item/characters/tokens hoặc đơn vị provider tính phí, latency, outcome |
| RAG/`VectorStore` | Số query, topK, số chunks, embedding calls, storage và retrieval latency |
| Tool calling | Số tool calls, thời gian tool, side effects, external API quota |
| Streaming | Active streams, duration, chunks/bytes, cancellation và buffer size |
| Media storage | Byte lưu trữ, request GET/PUT, egress, retention và số object |

Đơn vị tính phí phải lấy từ hợp đồng và usage metadata của provider hiện hành. Không suy ra giá hoặc usage từ số ký tự, số chunk hay số lần gọi nếu provider tính theo một đơn vị khác.

### Đặt resource cap trước khi gọi model

Các giới hạn thường cần có:

- Độ dài văn bản đầu vào và số message trong history.
- Input token estimate và output token tối đa.
- Context/RAG token budget, `topK` và số query mở rộng.
- Số ảnh, kích thước ảnh, tổng byte media và định dạng được phép.
- Số tool calls và số vòng lặp model-tool.
- Số attempt/retry và tổng deadline.
- Concurrency, queue depth và thời gian chờ queue.

Các giá trị cụ thể cần được chọn theo model, provider, tính năng và workload. Một giới hạn hợp lý cho phân loại ticket có thể quá thấp với tóm tắt tài liệu dài.

## 4. Đặt latency budget cho request và workflow

Latency budget chia tổng thời gian cho các giai đoạn trước, trong và sau model call. Ví dụ một endpoint có mục tiêu hoàn tất trong 5 giây:

| Giai đoạn | Budget minh họa |
|---|---:|
| Admission, xác thực và đọc session | 150 ms |
| RAG, moderation và chuẩn bị prompt | 700 ms |
| Kết nối và gửi request | 250 ms |
| Provider/model response | 3.300 ms |
| Validation và response | 300 ms |
| Dự phòng | 300 ms |
| **Tổng** | **5.000 ms** |

Đây là ví dụ phân bổ, không phải SLA mặc định của Spring AI. Hãy đo p50/p95/p99 và xây budget từ dữ liệu thực tế.

### Per-stage timeout và overall deadline

- Connection timeout giới hạn thời gian thiết lập kết nối.
- Per-attempt timeout giới hạn một lần gọi provider.
- Stage timeout giới hạn retrieval, moderation hoặc một bước workflow.
- Overall deadline giới hạn toàn bộ request, bao gồm queue, retry và backoff.

Các timeout phải tương thích với deadline còn lại. Không cho mỗi stage một timeout đầy đủ độc lập nếu tổng workflow cần tuân thủ SLA ngắn hơn.

### Budget cho streaming

Với streaming, một con số completion time không phản ánh toàn bộ trải nghiệm. Có thể đặt:

- TTFT target: thời gian tối đa tới chunk đầu tiên.
- Idle timeout: thời gian tối đa giữa các chunk.
- Maximum stream duration: thời gian stream tồn tại tối đa.
- Maximum output tokens/chunks/bytes: giới hạn lượng dữ liệu.
- Maximum concurrent streams: số stream active đồng thời.

Client disconnect phải hủy subscription và giải phóng resource. Không giữ stream vô hạn chỉ vì chưa có tín hiệu hoàn tất từ provider.

## 5. Đặt token budget và context budget

### Input và output budget

Một request chat có thể đặt:

- Input token ceiling để giới hạn prompt, history và context.
- Output token ceiling để giới hạn generation.
- Total token budget theo user/tenant trong một kỳ.
- Token budget cho từng bước trong workflow nhiều model.

Input token estimate cần dùng tokenizer phù hợp với model nếu có. Nếu chỉ ước lượng từ ký tự, ghi rõ đó là estimate thô. Sau response, ưu tiên usage metadata provider trả về để đối soát.

### Phân bổ context budget

Với RAG, context window cần chia cho system instruction, lịch sử hội thoại, câu hỏi, retrieved documents, tool definitions và output budget. Có thể đặt một bảng ngân sách:

| Thành phần | Token budget ví dụ |
|---|---:|
| System/developer instructions | 1.000 |
| History | 2.000 |
| User input | 1.000 |
| Retrieved context | 5.000 |
| Tool/schema overhead | 1.000 |
| Output reserve | 2.000 |
| **Tổng** | **12.000** |

Tổng budget phải thấp hơn context limit thực tế của model, dành chỗ cho format overhead và sai số tokenizer. Không dùng hết context window chỉ vì model cho phép; context quá dài có thể làm tăng latency và giảm chất lượng retrieval.

### Khi vượt token budget

Ứng dụng có thể:

1. Từ chối input quá lớn với thông báo rõ ràng.
2. Tóm tắt history cũ theo policy.
3. Giảm số chunk RAG hoặc rerank để chọn đoạn liên quan hơn.
4. Rút gọn dữ liệu đầu vào theo schema, không xóa trường bắt buộc.
5. Chọn model có context lớn hơn nếu capability, privacy và cost cho phép.
6. Chuyển tác vụ dài sang job bất đồng bộ.

Không âm thầm cắt chuỗi ở giữa dữ liệu cấu trúc hoặc bằng chứng quan trọng. Nếu phải rút gọn, nên lưu trạng thái và metadata để biết phần nào đã bị loại.

## 6. Đặt cost budget và ước lượng chi phí

### Ước lượng chi phí chat

Nếu provider tính theo input/output token, ước lượng đơn giản:

\[
C_{chat} = \frac{T_{in}}{10^6}P_{in} +
           \frac{T_{out}}{10^6}P_{out}
\]

Trong đó `T_in`, `T_out` là token được tính phí và `P_in`, `P_out` là giá cho một triệu token theo bảng giá provider tại thời điểm sử dụng. Có thể có thêm cached tokens, reasoning tokens, media, tool hoặc request charges.

Không hard-code giá vào logic nghiệp vụ nếu có thể quản lý bảng giá có version và ngày hiệu lực. Giá provider có thể thay đổi theo model, region, tier và loại token.

### Chi phí nhiều bước

Với workflow nhiều lời gọi:

\[
C_{workflow} = \sum_{i=1}^{n} C_{attempt_i} +
               C_{embedding} + C_{moderation} +
               C_{media} + C_{storage} + C_{tools}
\]

Chỉ đưa các thành phần thực sự có trong workflow vào phép tính. Mỗi retry/fallback có thể phát sinh chi phí mới; không chỉ tính attempt cuối cùng thành công.

### Per-request cost cap

Trước khi gọi model, backend có thể ước lượng chi phí từ input size, output token limit, model profile và số bước dự kiến. Nếu estimate vượt cap, có thể:

- Giảm output budget hoặc context nếu vẫn đáp ứng yêu cầu.
- Chọn model rẻ hơn nhưng đủ capability và quality threshold.
- Yêu cầu xác nhận hoặc nâng gói.
- Từ chối request với lý do quota/budget.

Sau khi provider trả usage, tính actual cost theo bảng giá đang có hiệu lực. Nếu provider không trả đủ usage, đánh dấu estimate và đối soát với dữ liệu hóa đơn; không ghi estimate thành actual.

### Không dùng một đơn vị chi phí cho mọi model

Embedding, image generation, moderation, vector storage và egress có thể tính theo token, ảnh, request, byte, thời gian hoặc tier. Tạo bộ cost adapter theo provider/service để quy đổi về đơn vị nội bộ, đồng thời giữ lại raw usage và currency/source để kiểm toán.

## 7. Quota và reservation trước khi gọi model

Nếu chỉ kiểm tra quota sau khi response về, request đã tiêu thụ tài nguyên trước khi biết tenant có vượt hạn mức hay không. Với request tốn kém, nên reserve một phần quota trước khi gọi provider.

Một quy trình tổng quát:

1. Xác thực tenant và xác định plan/quota từ backend.
2. Ước lượng mức sử dụng tối đa có thể phát sinh.
3. Reserve request slot, token/cost allowance hoặc concurrency permit một cách nguyên tử.
4. Nếu reservation thất bại, từ chối hoặc đưa request vào queue theo policy.
5. Gọi model/provider.
6. Ghi actual usage và tính phần chênh lệch so với reservation.
7. Commit phần đã dùng và release phần dư.
8. Nếu request lỗi trước khi phát sinh usage, release reservation; nếu usage không rõ do timeout, giữ trạng thái pending để đối soát.

### Vì sao cần reservation nguyên tử?

Giả sử tenant còn quota 100 đơn vị. Hai request đồng thời cùng đọc số dư 100 và mỗi request reserve 70. Nếu không có transaction/atomic update, cả hai có thể được chấp nhận và tổng reservation thành 140.

Giải pháp có thể là:

- Transaction database với điều kiện cập nhật `used + reserved + requested <= limit`.
- Atomic counter hoặc script transaction tại quota store.
- Reservation record có trạng thái và expiration.
- Idempotency key để cùng request không reserve nhiều lần.

Với nhiều application instance, counter trong memory của một JVM không đủ để enforce quota toàn tenant.

### Trạng thái reservation

Có thể mô hình hóa:

| Trạng thái | Ý nghĩa |
|---|---|
| `RESERVED` | Đã giữ quota, chưa có kết quả usage cuối |
| `COMMITTED` | Actual usage đã được đối soát |
| `RELEASED` | Reservation được giải phóng |
| `PENDING_RECONCILIATION` | Kết quả không rõ, cần đối soát provider |
| `EXPIRED` | Reservation quá hạn và được xử lý theo policy |

Reservation cần TTL và tác vụ reconciliation để request bị crash không giữ quota vĩnh viễn.

## 8. Rate limit, concurrency và queue bound

Ba cơ chế này bảo vệ hệ thống theo những chiều khác nhau.

### Rate limit

Rate limit giới hạn tốc độ request trong một cửa sổ thời gian. Có thể dùng token bucket hoặc leaky bucket để cho phép burst có kiểm soát và duy trì tốc độ trung bình.

Giới hạn nên đặt theo:

- Tenant/user: bảo đảm công bằng.
- Provider/model: tuân thủ quota upstream.
- Feature: bảo vệ tác vụ đắt tiền.
- Global: giữ tải tổng trong capacity.

### Concurrency limit

Concurrency limit giới hạn số tác vụ active cùng lúc. Dùng semaphore/bulkhead hoặc concurrency control trong reactive pipeline. Ví dụ `flatMap(..., 4)` giới hạn bốn inner publisher trong một pipeline; nó không tự giới hạn tổng request trên nhiều HTTP request hoặc nhiều instance.

### Queue bound

Queue cho phép hấp thụ burst ngắn, nhưng queue không giới hạn sẽ làm latency tăng liên tục và giữ nhiều request/resource. Đặt:

- Queue capacity tối đa.
- Queue wait timeout.
- Deadline tổng tính cả thời gian chờ.
- Chính sách reject hoặc chuyển job bất đồng bộ khi queue đầy.
- Metric cho queue depth và oldest item age.

### Ước lượng concurrency ban đầu

Định luật Little cho hệ thống ổn định:

\[
L = \lambda W
\]

Trong đó `L` là số request trung bình đang hoạt động, `λ` là arrival rate (request/giây) và `W` là thời gian xử lý trung bình (giây). Ví dụ 5 request/giây với thời gian xử lý trung bình 2 giây tạo khoảng 10 request active trung bình.

Đây là ước lượng tải trung bình, không phải concurrency limit tối ưu. Cần tính tail latency, burst, provider quota, memory, connection pool và headroom trước khi đặt giới hạn production.

## 9. Admission control và degraded mode

Admission control quyết định request nào được nhận vào xử lý khi capacity hoặc quota có giới hạn. Có thể kiểm tra lần lượt:

1. Request hợp lệ và user có quyền sử dụng tính năng không?
2. Tenant còn quota và budget không?
3. Provider/model còn rate/concurrency capacity không?
4. Queue còn chỗ và deadline đủ dài không?
5. Request có đáp ứng input/media/context limit không?

Nếu không đủ điều kiện, ứng dụng có thể trả lỗi 429/503 hoặc mã nghiệp vụ phù hợp, kèm thông tin retry khi biết chắc thời điểm có thể thử lại. Không giữ request trong queue vô hạn.

### Degraded mode

Khi gần chạm ngưỡng, có thể áp dụng chế độ giảm tải đã được thiết kế:

- Chọn model nhanh/rẻ hơn nếu vẫn đáp ứng capability và quality threshold.
- Giảm số bước phân tích tùy chọn.
- Giảm `topK` hoặc giới hạn context RAG sau khi kiểm tra chất lượng.
- Tắt tính năng không thiết yếu như tạo nhiều biến thể ảnh.
- Chuyển tác vụ batch sang queue.
- Trả trạng thái tạm thời unavailable cho tính năng không thể giảm chất lượng an toàn.

Không tự động bỏ qua moderation bắt buộc, kiểm tra quyền hoặc validation chỉ để giảm latency/chi phí. Degraded mode cần có tên, điều kiện kích hoạt, hành vi cụ thể và metric theo dõi.

## 10. Cấu hình giới hạn trong Spring Boot

Có thể gom giới hạn ứng dụng vào một nhóm configuration properties để tránh hard-code rải rác.

```java
@ConfigurationProperties(prefix = "app.ai.limits")
@Validated
public record AiLimitsProperties(
    @Min(1) int maxInputCharacters,
    @Min(1) int maxOutputTokens,
    @Min(1) int maxConcurrentRequests,
    @Min(1) int maxRequestsPerMinute,
    @NotNull Duration requestDeadline,
    @NotNull BigDecimal maxEstimatedCost
) {}
```

Ví dụ YAML:

```yaml
app:
  ai:
    limits:
      max-input-characters: 20000
      max-output-tokens: 1500
      max-concurrent-requests: 12
      max-requests-per-minute: 60
      request-deadline: 30s
      max-estimated-cost: 0.25
```

Các con số chỉ minh họa cho một ứng dụng giả định. Hãy chọn giá trị theo provider quota, model, loại tác vụ, tenant plan và load test. Dùng validation để fail-fast nếu cấu hình âm, bằng 0 hoặc không hợp lệ; với cấu hình phức tạp, bổ sung kiểm tra quan hệ như `requestDeadline` phải lớn hơn timeout từng stage.

### Kiểm tra trước khi gọi

```java
public void validateRequest(AiRequest request, TenantQuota quota) {
    if (request.text().length() > limits.maxInputCharacters()) {
        throw new AiRequestTooLargeException();
    }

    if (request.maxOutputTokens() > limits.maxOutputTokens()) {
        throw new AiBudgetExceededException("output-token-limit");
    }

    if (!quota.hasAvailableBudget()) {
        throw new AiQuotaExceededException();
    }
}
```

Đây là ví dụ validation ở mức ứng dụng. `quota.hasAvailableBudget()` cần dựa trên reservation nguyên tử ở quota store, không chỉ đọc một giá trị cache có thể stale. Không nhận `maxOutputTokens` hoặc quota từ client làm quyền vượt giới hạn; backend phải clamp hoặc từ chối theo policy.

## 11. Ghi usage và quota metrics bằng Micrometer

Metrics giúp trả lời các câu hỏi:

- Bao nhiêu request được nhận, từ chối hoặc chuyển queue?
- Token và chi phí đang tăng nhanh tới đâu?
- Tenant/provider nào gần quota?
- Concurrency và queue có chạm giới hạn không?
- p95/p99 latency và error rate có vượt SLO không?

Một bộ metric có thể gồm:

| Metric | Loại dữ liệu | Mục đích |
|---|---|---|
| `ai.requests` | Counter | Số logical request theo outcome/task |
| `ai.provider.attempts` | Counter | Số attempt tới provider, bao gồm retry |
| `ai.tokens.input` / `ai.tokens.output` | Counter | Usage token tích lũy nếu có |
| `ai.cost.estimated` / `ai.cost.actual` | Counter | Chi phí estimate và actual |
| `ai.request.duration` | Timer | Latency end-to-end |
| `ai.provider.duration` | Timer | Thời gian mỗi provider attempt |
| `ai.request.active` | Gauge | Số request active |
| `ai.queue.depth` | Gauge | Số tác vụ đang chờ |
| `ai.quota.remaining` | Gauge | Quota còn lại theo bucket được chọn |
| `ai.request.rejected` | Counter | Số request bị từ chối do limit |

Tên metric cần tuân theo convention của hệ thống metrics hiện tại. Với token/cost counters, ghi rõ đơn vị và currency; không cộng các đơn vị khác nhau vào cùng một metric mà không có nhãn/chuẩn hóa phù hợp.

### Ví dụ ghi counter và timer

```java
public class AiUsageMetrics {
    private final MeterRegistry registry;

    public AiUsageMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordRequest(String task, String outcome) {
        Counter.builder("ai.requests")
            .tag("task", task)
            .tag("outcome", outcome)
            .register(registry)
            .increment();
    }

    public void recordTokens(String modelProfile, long input, long output) {
        registry.counter("ai.tokens.input", "model", modelProfile)
            .increment(input);
        registry.counter("ai.tokens.output", "model", modelProfile)
            .increment(output);
    }
}
```

Đoạn code minh họa Micrometer Counter; trong production có thể đăng ký meter một lần hoặc dùng helper/Observation convention của ứng dụng. `task`, `outcome` và `modelProfile` phải lấy từ tập giá trị giới hạn, không lấy prompt, request ID hoặc user ID.

### Actual usage và estimate

Trước khi gọi, ứng dụng thường chỉ có estimate. Sau response, provider có thể trả usage thực tế. Lưu hai loại riêng:

- `estimated`: dùng để admission/reservation và dự báo.
- `actual`: lấy từ usage metadata/hóa đơn provider nếu có.

Nếu actual chưa có, giữ trạng thái `UNKNOWN` hoặc `PENDING_RECONCILIATION`. Không thay bằng estimate rồi ghi nhãn actual.

## 12. Cardinality và dữ liệu nhạy cảm trong metrics

Không dùng các giá trị có số lượng gần như không giới hạn làm metric tags:

- User ID, tenant ID nếu có quá nhiều tenant.
- Request ID, conversation ID, operation ID.
- Prompt text, file name, document ID, URL.
- Exception message hoặc tool arguments.

Những giá trị này có thể được ghi trong log/trace có kiểm soát nếu cần điều tra. Metrics nên dùng nhãn có tập giá trị giới hạn như `task`, `provider`, `model_profile`, `outcome`, `region` hoặc `limit_type`.

Nếu cần xem quota theo từng tenant, dùng bảng quota/dashboard phân trang hoặc log analytics có kiểm soát thay vì tạo một time series metric cho mỗi tenant không giới hạn.

## 13. Đặt alert thresholds

Alert cần phản ánh tác động tới người dùng và khả năng cạn tài nguyên. Một số nhóm cảnh báo:

### Usage và cost alerts

| Điều kiện ví dụ | Mức độ | Hành động |
|---|---|---|
| 70% ngân sách kỳ đã dùng | Warning | Thông báo chủ sở hữu budget, xem xu hướng |
| 85% ngân sách kỳ đã dùng | High | Kiểm tra forecast, cân nhắc giảm tải tùy chọn |
| 95% ngân sách kỳ đã dùng | Critical | Chuẩn bị hard limit/approval theo policy |
| Forecast vượt 100% trước cuối kỳ | High | Điều chỉnh quota, capacity hoặc plan |
| Chi phí tăng nhanh bất thường so với baseline | Warning/High | Kiểm tra retry storm, prompt size và traffic |

Các tỷ lệ là ví dụ để minh họa. Chọn ngưỡng theo chu kỳ billing, thời gian cần phản ứng và mức dự phòng của sản phẩm.

### Latency và reliability alerts

- p95/p99 end-to-end latency vượt SLO liên tục.
- TTFT tăng vượt mục tiêu với endpoint streaming.
- Timeout hoặc provider error rate tăng.
- Retry attempts/request tăng bất thường.
- Connection pool pending, queue depth hoặc oldest queue age vượt ngưỡng.
- Circuit breaker mở hoặc bulkhead rejection tăng.

### Quota và capacity alerts

- Provider RPM/TPM/concurrency tiến gần quota.
- Tenant quota còn dưới mức cảnh báo.
- Active requests duy trì gần concurrency cap.
- Queue liên tục đầy hoặc queue wait vượt deadline budget.
- Storage/media byte tăng nhanh hoặc object cleanup backlog tăng.

### Cảnh báo theo mức sử dụng cần kết hợp tốc độ

Chỉ báo “đã dùng 80% ngân sách” có thể quá muộn nếu còn 2 ngày trong kỳ nhưng cũng có thể quá sớm nếu mới đầu tháng. Nên kết hợp:

- Tỷ lệ budget đã dùng.
- Thời gian còn lại của kỳ.
- Tốc độ tiêu thụ gần đây.
- Forecast cuối kỳ.
- Mức biến động so với baseline.

Ví dụ, tenant dùng 60% ngân sách tháng trong 20% thời gian đã trôi qua có nguy cơ vượt hạn mức dù chưa chạm ngưỡng 80%.

## 14. SLO, error budget và burn rate

SLO mô tả mục tiêu reliability/latency trong một cửa sổ thời gian. Error budget là phần lỗi còn được phép trước khi vi phạm SLO.

Ví dụ SLO availability 99,9% trong 30 ngày cho phép khoảng 0,1% request không đạt điều kiện thành công theo định nghĩa SLI. Nếu tỷ lệ lỗi hiện tại tiêu thụ phần error budget quá nhanh, cần cảnh báo trước khi hết kỳ.

### Burn rate

Burn rate so sánh tốc độ tiêu thụ error budget hiện tại với tốc độ cần thiết để giữ SLO trong cả kỳ. Nếu burn rate bằng 1, hệ thống đang tiêu thụ error budget đúng tốc độ cho phép; nếu bằng 5, đang tiêu thụ nhanh gấp năm lần tốc độ đó.

Có thể dùng nhiều cửa sổ thời gian:

- Cửa sổ ngắn để phát hiện sự cố nghiêm trọng đang diễn ra.
- Cửa sổ dài để tránh cảnh báo do spike rất ngắn.

Ngưỡng cụ thể phụ thuộc SLO, lượng traffic và khả năng phản ứng của đội vận hành. Không sao chép nguyên ngưỡng từ dịch vụ khác mà không đánh giá.

### Định nghĩa SLI đúng cho AI

Không chỉ đo HTTP 200. Một request có thể trả HTTP 200 nhưng nội dung không parse được hoặc không đáp ứng output contract. SLI có thể gồm:

- Request hoàn tất trong deadline.
- Output parse/validation thành công.
- Moderation/policy hoàn tất khi bắt buộc.
- RAG có nguồn phù hợp theo rubric nếu có thể đo.
- Không bị từ chối do lỗi nội bộ ngoài policy.

Chất lượng ngữ nghĩa khó quy về một metric online duy nhất. Có thể kết hợp reliability SLI với offline evaluation và human review.

## 15. Alert fatigue và hành động tự động

Quá nhiều cảnh báo hoặc cảnh báo không có hành động rõ ràng khiến đội vận hành bỏ qua chúng. Mỗi alert nên trả lời:

1. Điều gì đang xảy ra?
2. Tác động tới người dùng hoặc ngân sách là gì?
3. Ngưỡng đã vượt trong bao lâu?
4. Ai chịu trách nhiệm?
5. Dashboard/runbook nào cần mở?
6. Hành động nào an toàn để thực hiện?

Không tự động thay đổi model, giảm chất lượng hoặc khóa tenant chỉ dựa trên một spike metric ngắn. Dùng cửa sổ xác nhận, hysteresis hoặc nhiều điều kiện để tránh bật/tắt liên tục.

Các hành động tự động có thể gồm:

- Từ chối request mới khi hard concurrency cap đã đầy.
- Tạm dừng batch job khi provider quota gần cạn.
- Chuyển sang degraded mode đã phê duyệt.
- Mở circuit breaker khi lỗi provider kéo dài.
- Gửi cảnh báo khi forecast vượt budget.

Hành động thay đổi quota, billing hoặc quyền tenant nên có policy và audit rõ ràng.

## 16. Quy trình xử lý khi chạm ngưỡng

Khi request gần hoặc vượt giới hạn, cần phản hồi nhất quán:

| Tình huống | Hành vi gợi ý |
|---|---|
| Vượt input size | Trả lỗi validation với giới hạn cho phép |
| Hết quota tenant | Từ chối theo mã quota, cung cấp thời điểm reset nếu biết |
| Provider rate limit | Backoff theo `Retry-After`, queue hoặc trả 429 phù hợp |
| Hết concurrency slot | Chờ trong queue bounded hoặc từ chối nhanh |
| Vượt cost estimate | Giảm option an toàn, yêu cầu xác nhận hoặc từ chối |
| Deadline không đủ | Không bắt đầu thêm attempt; trả timeout/deadline result |
| Global budget gần cạn | Giảm tác vụ tùy chọn hoặc chuyển batch sang lịch xử lý |

Không retry một request đã bị từ chối vì hard quota như thể đó là lỗi mạng. Trả mã lỗi ổn định để client có thể hiển thị thông báo phù hợp.

## 17. Bảo mật và công bằng quota

Quota là một phần của kiểm soát truy cập và bảo vệ chi phí:

- Lấy tenant/user từ security context đã xác thực.
- Không cho client tự sửa plan, limit hoặc usage.
- Phân biệt quota giữa feature và model/provider.
- Ngăn một tenant chiếm toàn bộ concurrency bằng per-tenant bulkhead.
- Bảo vệ quota store bằng authorization và audit.
- Không để response lỗi tiết lộ quota hoặc usage của tenant khác.
- Có cơ chế override khẩn cấp với người phê duyệt, lý do và thời hạn.

Nếu quota dùng chung cho nhiều instance, storage/counter phải hỗ trợ cập nhật nguyên tử. Cần có chiến lược khi quota service không khả dụng: fail-closed cho tác vụ tốn kém hoặc dùng một local emergency budget nhỏ, có giới hạn và được phê duyệt.

## 18. Kiểm thử ngân sách, hạn mức và cảnh báo

### Unit test quota và reservation

- Request nằm trong quota được reserve.
- Request vượt quota bị từ chối.
- Hai request đồng thời không thể cùng chiếm vượt số dư.
- Actual usage thấp hơn reservation thì phần dư được release.
- Timeout với usage chưa rõ chuyển sang reconciliation.
- Retry cùng idempotency key không reserve trùng.

### Unit test limits

- Input/output token vượt ngưỡng.
- Context/RAG topK vượt giới hạn.
- Media count/byte size vượt giới hạn.
- Concurrency và rate limit.
- Queue đầy hoặc queue wait timeout.
- Deadline hết trước attempt tiếp theo.

### Kiểm thử metrics và alerts

- Counter tăng đúng theo logical request và provider attempt.
- Estimate và actual cost được ghi tách biệt.
- Tag không chứa user ID, request ID hoặc prompt.
- Alert kích hoạt đúng khi vượt threshold trong cửa sổ yêu cầu.
- Hysteresis tránh alert flapping.
- Burn-rate alert phản ánh error budget theo SLO.

### Load test

Tạo tải tăng dần và burst để kiểm tra:

- Admission control có giữ active concurrency trong giới hạn không.
- Queue có bounded và reject đúng khi đầy không.
- Provider RPM/TPM không vượt quota cấu hình.
- p95/p99 latency và error rate thay đổi thế nào.
- Một tenant không làm ảnh hưởng tenant khác ngoài mức thiết kế.
- Reservation/usage accounting không bị lệch dưới tải đồng thời.

Không cần gọi model thật cho mọi unit test. Dùng fake provider và controllable clock để kiểm thử quota, backoff, reset window và alert logic có tính xác định; dùng integration/load test có giới hạn chi phí cho provider thật.

## 19. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách điều chỉnh |
|---|---|---|
| Chỉ đặt quota request count | Request dài/đắt có thể tiêu thụ quá nhiều token hoặc tiền | Kết hợp request, token, cost và resource limits |
| Chỉ kiểm tra quota sau response | Đã tiêu thụ tài nguyên trước khi phát hiện vượt hạn mức | Reservation trước và reconcile sau |
| Dùng counter trong một JVM cho quota cluster | Nhiều instance cùng vượt quota | Dùng atomic/distributed quota store |
| Chỉ có concurrency limit | Vẫn có thể vượt RPM/TPM | Kết hợp rate limit và token budget |
| Queue không giới hạn | Latency tăng và giữ resource | Queue bound, wait timeout và admission control |
| Dùng estimate như actual billing | Báo cáo chi phí sai | Lưu estimate/actual với nguồn và trạng thái riêng |
| Cùng một alert threshold cho mọi tenant | Cảnh báo không phù hợp plan/workload | Threshold theo policy và baseline |
| Metric tag là tenant/request ID | Cardinality và chi phí monitoring tăng | Dùng tag hữu hạn, định danh ở log có kiểm soát |
| Chỉ cảnh báo theo % budget | Bỏ qua tốc độ tiêu thụ và forecast | Kết hợp usage ratio, time remaining và burn rate |
| Tự giảm chất lượng khi quá tải | Output có thể không còn đáp ứng nghiệp vụ | Degraded mode được đánh giá và phê duyệt |

## 20. Quy trình triển khai ngân sách và cảnh báo

Khi đưa kiểm soát usage vào ứng dụng Spring AI, có thể làm theo thứ tự:

1. Liệt kê abstraction, provider, feature và tài nguyên phát sinh.
2. Xác định hard/soft limits theo request, user/tenant, provider và global.
3. Đặt latency, token, cost, context, media, retry và concurrency budgets.
4. Tạo cấu hình có validation và version hóa; không hard-code rải rác.
5. Xây quota reservation nguyên tử trước provider call.
6. Ghi actual usage sau response; xử lý unknown usage bằng reconciliation.
7. Áp dụng rate limiter, bulkhead, bounded queue và admission control.
8. Định nghĩa degraded mode và hành vi khi từng loại limit bị chạm.
9. Instrument request/attempt/usage/latency/quota metrics với cardinality thấp.
10. Đặt cảnh báo theo budget usage, forecast, SLO và error-budget burn rate.
11. Kiểm thử concurrency, reservation, reset window, load và alert behavior.
12. Rà soát threshold theo workload, provider pricing và dữ liệu vận hành định kỳ.

## Kết luận

Ngân sách và hạn mức giúp ứng dụng Spring AI kiểm soát cả chi phí lẫn capacity. Hãy phân biệt budget, quota, rate limit, concurrency, timeout và resource limit; đặt chúng ở cấp request, tenant, provider và toàn hệ thống. Với tác vụ tốn kém, reserve quota trước khi gọi, ghi usage thực tế sau response và đối soát các trường hợp timeout không rõ kết quả.

Micrometer metrics và alert thresholds cần phản ánh usage, latency, reliability và tốc độ tiêu thụ ngân sách. Kết hợp ngưỡng phần trăm với forecast, SLO và error-budget burn rate; giữ metric labels có cardinality thấp; và xác định hành động an toàn khi chạm ngưỡng. Khi các giới hạn, accounting và cảnh báo được thiết kế cùng nhau, ứng dụng có thể bảo vệ provider capacity, phân bổ công bằng cho tenant và tránh chi phí AI vượt dự kiến.
