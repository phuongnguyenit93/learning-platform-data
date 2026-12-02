# Theo dõi mã yêu cầu, thời gian xử lý và mức sử dụng token

Khi một ứng dụng Spring AI gọi mô hình, một request có thể đi qua nhiều thành phần: xác thực, kiểm duyệt, truy xuất tài liệu, dựng prompt, gọi provider, xử lý tool, kiểm tra response và lưu kết quả. Nếu chỉ ghi một dòng log “AI request failed” hoặc chỉ đo tổng thời gian, đội vận hành khó biết bước nào chậm, request nào gây lỗi và chi phí token phát sinh ở đâu.

Observability cần liên kết được log, trace và metric của cùng một request. Mã request giúp tìm đúng luồng xử lý; trace cho thấy thời gian và quan hệ giữa các bước; token usage giúp phân tích mức tiêu thụ và ước lượng chi phí. Các dữ liệu này cần được ghi nhận có cấu trúc, có giới hạn cardinality và không làm lộ prompt, nội dung nhạy cảm hoặc credential.

## 1. Ba nhóm dữ liệu observability

Ba nhóm dữ liệu bổ sung cho nhau:

| Nhóm | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| Logs | Điều gì đã xảy ra trong một request cụ thể? | Request bị timeout ở bước gọi chat model; provider trả HTTP 429 |
| Traces | Request đi qua những bước nào và bước nào chiếm thời gian? | HTTP request → moderation → retrieval → chat model → post-processing |
| Metrics | Hiện tượng xảy ra thường xuyên đến mức nào và xu hướng ra sao? | p95 latency, tỷ lệ lỗi, token input/output, request đang chạy |

Log thường chứa sự kiện chi tiết; trace liên kết các bước qua correlation/trace context; metric tổng hợp thành chuỗi thời gian để dashboard và cảnh báo. Không nên dùng log thay cho metric hoặc đưa mọi giá trị định danh vào label của metric.

## 2. Phân biệt Request ID, Correlation ID và Trace ID

Các mã định danh có mục đích gần nhau nhưng không hoàn toàn giống nhau:

| Mã | Phạm vi | Công dụng |
| --- | --- | --- |
| Request ID | Một request đến ứng dụng hoặc một lần xử lý nghiệp vụ | Tra cứu log và phản hồi lỗi của request đó |
| Correlation ID | Một luồng nghiệp vụ có thể đi qua nhiều request hoặc dịch vụ | Liên kết các bước, callback hoặc tác vụ bất đồng bộ cùng một công việc |
| Trace ID | Một distributed trace gồm nhiều span | Liên kết thời gian xử lý giữa các service và dependency |
| Span ID | Một operation bên trong trace | Xác định bước cụ thể như retrieval hoặc gọi model |
| Provider request ID | Một lần gọi API đến nhà cung cấp | Hỗ trợ đối chiếu lỗi với log/hỗ trợ của provider |

Một HTTP request có thể tạo một trace, nhưng một luồng nghiệp vụ dài có thể gồm nhiều request và nhiều trace được liên kết bằng correlation ID. Một request cũng có thể tạo nhiều provider request ID nếu có retry, tool call hoặc gọi nhiều model.

Không dùng các mã này thay thế cho nhau. Ghi riêng từng trường khi có sẵn để tránh mất khả năng truy vết.

## 3. Tạo hoặc tiếp nhận mã request an toàn

Ứng dụng có thể nhận `X-Request-Id` từ gateway hoặc tạo mã mới nếu request chưa có. Giá trị từ client là dữ liệu không tin cậy; cần kiểm tra định dạng và độ dài trước khi đưa vào log hoặc response header.

Ví dụ dùng Spring MVC `OncePerRequestFilter`:

```java
import java.io.IOException;
import java.util.UUID;
import java.util.regex.Pattern;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.MDC;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
class RequestIdFilter extends OncePerRequestFilter {

    private static final Pattern SAFE_ID =
            Pattern.compile("[A-Za-z0-9._-]{1,64}");

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain) throws ServletException, IOException {

        String supplied = request.getHeader("X-Request-Id");
        String requestId = supplied != null && SAFE_ID.matcher(supplied).matches()
                ? supplied
                : UUID.randomUUID().toString();

        response.setHeader("X-Request-Id", requestId);
        try (MDC.MDCCloseable ignored = MDC.putCloseable("requestId", requestId)) {
            filterChain.doFilter(request, response);
        }
    }
}
```

Filter này minh họa cho ứng dụng Spring MVC. Với WebFlux, cần dùng `WebFilter` và Reactor context; không dựa vào MDC ThreadLocal theo cách đồng bộ vì request có thể chuyển thread. Nếu gateway đã tạo request ID, cần thống nhất quy tắc xác thực và chuyển tiếp giữa các service.

Không đưa ký tự xuống dòng, tab hoặc chuỗi quá dài vào MDC. Không dùng request ID do người dùng chọn làm metric label vì mỗi request có thể tạo một giá trị mới, làm cardinality tăng không giới hạn.

## 4. Dùng Trace Context cho distributed tracing

Trace ID giúp liên kết các span trong cùng một trace. Trong hệ sinh thái Spring Boot, Micrometer Observation và Micrometer Tracing có thể tích hợp với hệ thống tracing như OpenTelemetry. Khi cấu hình đúng, trace context có thể được truyền qua HTTP bằng chuẩn W3C Trace Context (`traceparent`, và `tracestate` nếu có).

Các thành phần thường gặp:

- `ObservationRegistry`: registry quản lý observation trong ứng dụng.
- Micrometer Observation: API tạo observation cho operation.
- Micrometer Tracing: tạo và truyền trace/span context.
- OpenTelemetry hoặc bridge tương ứng: xuất trace đến collector/backend.
- Spring Boot Actuator: cung cấp các cơ chế quan sát và endpoint vận hành theo cấu hình.

Spring AI có tích hợp observability cho các thao tác chat/model ở những phiên bản hỗ trợ. Khi dùng Spring Boot và Micrometer đúng cách, các observation của Spring AI có thể tham gia trace cùng với observation của ứng dụng. Tên observation, tag, property và mức độ chi tiết phụ thuộc phiên bản Spring AI/provider; cần kiểm tra tài liệu của phiên bản đang triển khai.

Không tự tạo một trace ID ngẫu nhiên rồi gắn vào mọi log nếu hệ thống tracing đã quản lý trace context. Hãy dùng trace/span hiện hành để giữ đúng quan hệ cha-con giữa các operation.

## 5. Đo từng bước trong pipeline AI

Một request có thể bao gồm nhiều bước. Hãy tạo observation hoặc timer riêng cho những bước có ý nghĩa vận hành:

```mermaid
flowchart LR
    A[HTTP request] --> B[Validation / moderation]
    B --> C[Retrieval]
    C --> D[Prompt construction]
    D --> E[ChatModel / provider]
    E --> F[Tool calls nếu có]
    F --> G[Output validation]
    G --> H[Persist / response]
```

Với mỗi bước, nên đo thời gian, trạng thái kết thúc và số lần thử. Nếu model được gọi nhiều lần trong cùng request, tạo span riêng cho từng lần gọi và ghi model/provider thực tế.

Một ví dụ tạo observation cho toàn bộ pipeline:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
class AiPipelineService {

    private final ObservationRegistry observationRegistry;

    AiPipelineService(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    String run(String question) {
        return Observation.createNotStarted("app.ai.pipeline", observationRegistry)
                .lowCardinalityKeyValue("ai.task", "question-answering")
                .observe(() -> executePipeline(question));
    }

    private String executePipeline(String question) {
        // Validation, retrieval, ChatClient call và output validation.
        return "Kết quả đã được xử lý";
    }
}
```

Tên observation và giá trị low-cardinality trong ví dụ do ứng dụng định nghĩa. Có thể tạo observation con cho retrieval, moderation và post-processing để xác định bước chậm. Không đưa prompt, request ID, user ID hoặc document ID vào low-cardinality key-value.

## 6. Đo latency đúng cách

Ít nhất nên phân biệt các mốc sau:

| Chỉ số | Bắt đầu và kết thúc | Ý nghĩa |
| --- | --- | --- |
| Request latency | Từ lúc server nhận HTTP request đến khi trả response | Thời gian người dùng chờ toàn bộ ứng dụng |
| Queue wait | Từ lúc request vào hàng đợi đến lúc được xử lý | Phát hiện thiếu concurrency hoặc quá tải |
| Retrieval latency | Thời gian truy xuất và xếp hạng dữ liệu | Đánh giá vector store, database và reranker |
| Model latency | Từ lúc gửi request provider đến khi nhận response hoàn chỉnh | Đo thời gian xử lý model/provider |
| Time to first token/chunk | Từ lúc gửi request streaming đến chunk đầu tiên | Đo thời điểm người dùng bắt đầu thấy nội dung |
| Generation duration | Từ chunk đầu đến chunk cuối | Đo thời gian sinh phần còn lại |
| Post-processing latency | Thời gian parse, validation, moderation và lưu | Phát hiện chi phí xử lý sau model |

Đo p50, p95 và p99 thay vì chỉ đo trung bình. p95 tăng có thể phản ánh request dài, provider queue hoặc retry dù p50 vẫn tốt. Với streaming, ghi riêng TTFT và tổng thời gian hoàn tất; không dùng TTFT thay cho SLA hoàn chỉnh.

## 7. Đọc token usage từ ChatResponse

Khi provider trả usage và integration ánh xạ metadata, `ChatResponse` có thể cung cấp số token input, token output và tổng token qua metadata usage.

```java
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.metadata.Usage;

void recordUsage(ChatResponse response) {
    if (response == null || response.getMetadata() == null) {
        return;
    }

    Usage usage = response.getMetadata().getUsage();
    if (usage == null) {
        return;
    }

    Long promptTokens = usage.getPromptTokens();
    Long completionTokens = usage.getCompletionTokens();
    Long totalTokens = usage.getTotalTokens();

    // Ghi nhận các giá trị có sẵn bằng metric hoặc log có cấu trúc.
}
```

API usage có thể khác theo phiên bản Spring AI; một số provider không trả đủ trường hoặc integration không ánh xạ được tất cả. Kiểm tra null và không tự suy ra usage bằng số ký tự nếu provider không trả dữ liệu. Nếu cần ước lượng trước request, dùng tokenizer phù hợp với model và đánh dấu rõ đó là estimate.

Một request có thể gồm nhiều lần gọi model, chẳng hạn model phân loại rồi model trả lời, hoặc nhiều vòng tool calling. Hãy ghi usage theo từng lần gọi và tổng hợp theo request/correlation ID ở tầng nghiệp vụ. Không chỉ ghi usage của response cuối nếu những lần gọi trước cũng tiêu thụ token.

## 8. Phân biệt token input, output và token đa phương thức

Token usage không chỉ là số token trong câu hỏi và câu trả lời nhìn thấy:

- Input có thể bao gồm system message, lịch sử, retrieval, tool definitions và metadata.
- Output có thể bao gồm nội dung assistant, structured output hoặc phần sinh phục vụ tool call tùy cách provider báo cáo.
- Ảnh có thể được tính theo độ phân giải, crop/patch hoặc quy tắc riêng.
- Audio/video có thể được tính theo thời lượng, token modality hoặc đơn vị riêng của provider.
- Cached input tokens hoặc reasoning tokens có thể được báo cáo tách biệt ở một số API.

Không cộng các trường usage một cách tùy ý nếu chúng là trường con hoặc đã được tính trong tổng. Cần hiểu hợp đồng usage của provider và cách Spring AI ánh xạ nó. Khi so sánh hai model, dùng cùng định nghĩa và ghi rõ những loại token nào có sẵn.

## 9. Ước lượng chi phí từ usage

Nếu provider công bố giá theo một triệu token input/output, có thể ước lượng chi phí cơ bản:

\[
C = \frac{T_{in} \times P_{in} + T_{out} \times P_{out}}{1,000,000}
\]

Trong đó:

- `T_in`: token input được tính phí.
- `T_out`: token output được tính phí.
- `P_in`: giá trên một triệu token input.
- `P_out`: giá trên một triệu token output.

Đây chỉ là mô hình tính đơn giản. Bảng giá thực tế có thể tách cached tokens, reasoning, ảnh, audio, video, batch, vùng xử lý hoặc mức giá theo model/deployment. Giá cũng có thể thay đổi theo thời gian và hợp đồng. Hãy lưu version bảng giá và đối soát với dữ liệu billing chính thức.

Trong code, dùng `BigDecimal` để tính tiền:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal estimateCost(
        long inputTokens,
        long outputTokens,
        BigDecimal inputPricePerMillion,
        BigDecimal outputPricePerMillion) {

    BigDecimal million = new BigDecimal("1000000");
    BigDecimal inputCost = BigDecimal.valueOf(inputTokens)
            .multiply(inputPricePerMillion)
            .divide(million, 8, RoundingMode.HALF_UP);
    BigDecimal outputCost = BigDecimal.valueOf(outputTokens)
            .multiply(outputPricePerMillion)
            .divide(million, 8, RoundingMode.HALF_UP);

    return inputCost.add(outputCost);
}
```

Giá truyền vào phải thuộc đúng model, currency, thời điểm và loại token. Không dùng một mức giá chung cho mọi provider. Với media hoặc cached tokens, mở rộng hàm theo bảng giá tương ứng thay vì gộp vào input text.

## 10. Đặt tên metric và kiểm soát cardinality

Metric nên dùng tên và tag ổn định. Ví dụ các metric ứng dụng có thể gồm:

| Metric | Loại dữ liệu | Tag phù hợp |
| --- | --- | --- |
| `app.ai.requests` | Counter | `task`, `provider`, `model_tier`, `status` |
| `app.ai.duration` | Timer | `stage`, `task`, `provider`, `status` |
| `app.ai.tokens` | Counter | `direction`, `provider`, `model_tier` |
| `app.ai.retries` | Counter | `stage`, `reason` |
| `app.ai.inflight` | Gauge | `provider`, `model_tier` |
| `app.ai.cost.estimated` | Counter hoặc distribution phù hợp | `provider`, `model_tier`, `currency` |

Tag phải có số lượng giá trị hữu hạn và được kiểm soát. Tránh các giá trị sau làm metric tag:

- Request ID, correlation ID, trace ID hoặc span ID.
- User ID, email, tenant ID hoặc session ID.
- Prompt, response, document ID, URL hoặc tool arguments.
- Model name tùy ý do request gửi lên.

Các giá trị định danh cần cho điều tra nên nằm trong log/trace đã kiểm soát. Nếu số model được hỗ trợ hữu hạn, có thể dùng model tier hoặc tên model chuẩn hóa trong allowlist.

## 11. Log có cấu trúc và MDC

Log theo key-value giúp truy vấn theo request ID, task, provider và trạng thái mà không phải parse chuỗi tự do. Ví dụ:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;

class AiRequestLogger {

    private static final Logger log = LoggerFactory.getLogger(AiRequestLogger.class);

    void completed(String task, String provider, long elapsedMs, long totalTokens) {
        log.info("AI request completed task={} provider={} elapsedMs={} totalTokens={} requestId={}",
                task,
                provider,
                elapsedMs,
                totalTokens,
                MDC.get("requestId"));
    }
}
```

Trong môi trường có JSON logging, cấu hình encoder để phát các trường riêng thay vì chỉ một chuỗi message. Không log toàn bộ prompt hoặc response mặc định. Nếu cần debug nội dung, dùng chế độ có thời hạn, dữ liệu đã khử nhạy cảm và quyền truy cập giới hạn.

MDC dựa trên ThreadLocal trong nhiều logging backend. Với WebFlux, `CompletableFuture`, executor hoặc tác vụ bất đồng bộ, context có thể không tự truyền qua thread. Dùng Reactor Context, Micrometer Context Propagation hoặc cơ chế tracing tương thích để bảo toàn request/trace context.

## 12. Quan sát lỗi provider và retry

Ghi nhận lỗi theo stage và nhóm nguyên nhân, không chỉ ghi exception class:

| Nhóm lỗi | Trường nên ghi | Metric gợi ý |
| --- | --- | --- |
| Authentication/authorization | Provider, status code, error category | Số lỗi 401/403 |
| Rate limit/quota | Provider, retry-after nếu có, attempt | Tỷ lệ 429 và số retry |
| Timeout/network | Stage, timeout type, elapsed time | Timeout rate và latency percentile |
| Context/payload limit | Loại giới hạn, model tier, kích thước/ước lượng token | Tỷ lệ context overflow |
| Invalid request/model | Provider, model tier, mã lỗi chuẩn hóa | Request rejection rate |
| Output parse/validation | Output type, validation category | Parse failure và validation failure |
| Moderation/policy | Giai đoạn input/output, decision | Block/review rate |

Nếu có retry, mỗi attempt nên có span hoặc log event riêng, đồng thời giữ correlation ID của request nghiệp vụ. Ghi số lần thử và lý do retry. Không đưa raw provider message chứa dữ liệu nhạy cảm hoặc URL có token vào log.

Không retry vô hạn. Retry có thể làm latency và chi phí tăng; dashboard cần phân biệt request thành công ngay lần đầu với request thành công sau nhiều lần thử.

## 13. Dashboard và cảnh báo

Một dashboard vận hành cho Spring AI nên trả lời các câu hỏi:

- Bao nhiêu request đang chạy và request thành công/thất bại theo task/provider?
- p50/p95/p99 latency và TTFT thay đổi thế nào?
- Stage nào chiếm nhiều thời gian nhất?
- Token input/output trung bình và tổng theo model tier là bao nhiêu?
- Ước lượng chi phí theo giờ/ngày/tenant scope được phép là bao nhiêu?
- Tỷ lệ 429, timeout, context overflow, output validation failure và retry ra sao?
- Model/provider nào có chất lượng hoặc độ sẵn sàng giảm sau khi đổi version?

Ví dụ nhóm cảnh báo:

1. p95 end-to-end latency vượt SLA liên tục trong một khoảng thời gian.
2. Tỷ lệ lỗi provider hoặc timeout tăng đột biến.
3. Token usage hoặc chi phí ước lượng vượt ngân sách theo cửa sổ thời gian.
4. Tỷ lệ context overflow hoặc output bị cắt tăng sau thay đổi prompt.
5. Queue depth hoặc số request đang chạy vượt ngưỡng.
6. Một provider liên tục rate limit hoặc circuit breaker mở.

Đặt ngưỡng theo baseline và SLO của ứng dụng. Không cảnh báo chỉ dựa trên một request đơn lẻ; dùng cửa sổ thời gian và tỷ lệ lỗi để giảm cảnh báo nhiễu.

## 14. Quyền riêng tư và dữ liệu không nên ghi log

Observability không phải lý do để sao chép mọi dữ liệu qua hệ thống log/tracing. Prompt và response có thể chứa dữ liệu cá nhân, bí mật kinh doanh, thông tin thanh toán hoặc dữ liệu từ tài liệu nội bộ.

Không ghi mặc định:

- API key, bearer token, cookie hoặc Authorization header.
- Toàn bộ system prompt, user prompt, lịch sử hội thoại và tool arguments.
- Nội dung ảnh, audio, PDF hoặc transcript đầy đủ.
- Email, số điện thoại, địa chỉ, số tài khoản hoặc định danh nhạy cảm.
- Signed URL hoặc query string chứa credential.

Ưu tiên ghi độ dài, số lượng, loại dữ liệu, mã nguồn tham chiếu và kết quả kiểm tra. Nếu cần lưu payload để điều tra, phải có mục đích rõ ràng, cơ chế redaction, mã hóa, phân quyền, thời hạn lưu và audit truy cập.

## 15. Kiểm thử observability

Không chỉ kiểm tra model trả lời đúng. Cần xác minh telemetry thực sự được tạo và liên kết:

1. Request không có `X-Request-Id` được cấp ID mới.
2. Request ID hợp lệ được giữ theo chính sách; giá trị không hợp lệ bị thay thế.
3. Request ID xuất hiện trong log của các bước đồng bộ.
4. Trace context được truyền qua HTTP hoặc tác vụ bất đồng bộ theo cấu hình.
5. Một lần gọi model tạo observation/span phù hợp khi instrumentation được bật.
6. Token usage được ghi khi provider trả về và được xử lý an toàn khi thiếu.
7. Một request gọi nhiều model có usage riêng theo từng call và tổng hợp đúng.
8. Retry tạo sự kiện/attempt riêng mà vẫn liên kết cùng request nghiệp vụ.
9. Metric tags không chứa request ID, user ID, prompt hoặc dữ liệu cardinality cao.
10. Log không chứa secret hoặc payload nhạy cảm trong các nhánh lỗi.

Có thể dùng test observation registry hoặc meter registry để kiểm tra observation/metric trong unit test. Integration test có thể kiểm tra trace export bằng collector test hoặc exporter giả lập. Không cần gửi dữ liệu nhạy cảm thật để chứng minh correlation hoạt động.

## 16. Tự kiểm tra

1. Request ID, Correlation ID và Trace ID khác nhau như thế nào?
2. Logs, traces và metrics bổ sung cho nhau ra sao?
3. Vì sao cần đo riêng retrieval, model call và post-processing latency?
4. `ChatResponse` có thể cung cấp token usage qua metadata như thế nào?
5. Vì sao cần ghi usage theo từng model call khi một request có nhiều bước AI?
6. Vì sao request ID không nên là metric label?
7. MDC có hạn chế gì trong WebFlux và xử lý bất đồng bộ?
8. Những dữ liệu nào không nên ghi vào log hoặc trace mặc định?
9. Dashboard cần theo dõi những chỉ số nào để phát hiện chi phí hoặc độ trễ tăng?

Theo dõi hiệu quả một ứng dụng Spring AI cần liên kết request ID với trace, đo thời gian từng stage và ghi token usage theo từng lần gọi model. Kết hợp logs, traces và metrics với tag có cardinality thấp, dashboard theo SLO và chính sách redaction sẽ giúp đội vận hành tìm nguyên nhân lỗi, kiểm soát latency/chi phí và bảo vệ dữ liệu người dùng.
