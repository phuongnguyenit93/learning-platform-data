# Phân biệt log kỹ thuật cơ bản với chuyên đề Observability và Evaluation

Khi tích hợp Spring AI, log giúp đội phát triển biết một tác vụ AI đã bắt đầu, gọi provider nào, kết thúc ra sao và lỗi thuộc nhóm nào. Log hữu ích khi điều tra một request cụ thể, nhưng nếu ghi toàn bộ prompt, response hoặc header để “dễ debug”, ứng dụng có thể làm lộ dữ liệu người dùng, bí mật và nội dung tài liệu nội bộ.

Logging kỹ thuật cơ bản tập trung vào các sự kiện có ý nghĩa trong vòng đời request: tiếp nhận, chuẩn bị prompt, gọi model, retry/fallback, parse kết quả và hoàn tất. Mỗi sự kiện cần có định danh để liên kết các dòng log, thông tin vừa đủ để chẩn đoán và chính sách loại bỏ dữ liệu nhạy cảm. Đây là nền tảng hỗ trợ vận hành; nó không tự thay thế metrics/tracing trong Observability hoặc phương pháp đo chất lượng đầu ra trong Evaluation.

Bài học này hướng dẫn thiết kế log cho ứng dụng Spring AI, chọn log level, ghi event có cấu trúc, liên kết request, xử lý log trong ứng dụng reactive, bảo vệ dữ liệu và phân biệt rõ phạm vi logging cơ bản với hai chuyên đề Observability và Evaluation.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò của log trong chẩn đoán ứng dụng Spring AI.
- Chọn log level phù hợp với từng sự kiện và lỗi.
- Thiết kế log event có operation ID, task, provider/model và outcome.
- Ghi log vòng đời ChatClient/ChatModel mà không làm lộ prompt hoặc response.
- Liên kết các bước RAG, moderation, tool calling và streaming với một operation.
- Hiểu giới hạn của MDC trong luồng reactive và cách truyền correlation context.
- Chuẩn hóa exception logging và tránh log trùng lặp.
- Phân biệt log kỹ thuật với metrics/traces và đánh giá chất lượng model.
- Thiết lập redaction, retention và quyền truy cập log phù hợp.

## 1. Logging giải quyết vấn đề gì?

Khi người dùng báo “trợ lý không trả lời”, đội phát triển cần biết request đã đi đến đâu. Một số câu hỏi thường gặp:

- Request đã qua xác thực và policy chưa?
- Tác vụ sử dụng model profile nào?
- Có gọi RAG, moderation hoặc tool không?
- Provider call thành công, timeout hay bị rate limit?
- Có retry hoặc fallback không?
- Response có được parse và validate thành công không?
- Workflow kết thúc, bị hủy hay vượt deadline?

Log kỹ thuật ghi lại các sự kiện này theo thời gian. Một log event tốt trả lời được “điều gì đã xảy ra, với operation nào, ở bước nào và kết quả ra sao” mà không cần lưu toàn bộ nội dung hội thoại.

### Ví dụ một chuỗi log hữu ích

```text
INFO  ai.request.started operationId=op-7f31 task=answer modelProfile=chat-standard
INFO  ai.prompt.prepared operationId=op-7f31 messageCount=3 inputBytes=1840 templateVersion=answer-v4
INFO  ai.provider.completed operationId=op-7f31 provider=provider-a model=chat-model-x durationMs=1280 outcome=success
INFO  ai.response.validated operationId=op-7f31 schema=Answer valid=true
INFO  ai.request.completed operationId=op-7f31 durationMs=1462 outcome=success
```

Các dòng trên minh họa dạng log có cấu trúc. Giá trị ID, model và thời gian chỉ là ví dụ. Log cho biết request đã qua những bước nào nhưng không lưu prompt hoặc câu trả lời.

## 2. Chọn log level

Log level giúp phân biệt thông tin vận hành bình thường với tình huống cần điều tra.

| Level | Dùng khi | Ví dụ trong Spring AI |
|---|---|---|
| `ERROR` | Tác vụ không thể hoàn tất và cần xử lý | Workflow bắt buộc thất bại sau khi hết retry; cấu hình provider không hợp lệ làm application không hoạt động |
| `WARN` | Có bất thường hoặc suy giảm nhưng hệ thống còn xử lý được | Một attempt bị 429 rồi retry; fallback được kích hoạt; một nhánh tùy chọn không có kết quả |
| `INFO` | Sự kiện vòng đời quan trọng, có ích khi vận hành | Request AI bắt đầu/kết thúc, provider/model profile được chọn, kết quả thành công/thất bại |
| `DEBUG` | Chi tiết phục vụ phát triển và điều tra có kiểm soát | Tên bước orchestration, số chunk RAG, lựa chọn prompt template, trạng thái mapping |
| `TRACE` | Chi tiết rất sâu, thường chỉ bật tạm thời | Dòng xử lý nội bộ hoặc thông tin giao thức đã được lọc |

Không ghi mọi provider call ở `ERROR` chỉ vì model trả lời từ chối theo policy. Một refusal hợp lệ có thể là kết quả nghiệp vụ bình thường. Tương tự, retry thành công sau một lỗi tạm thời thường có thể ghi `WARN` cho attempt lỗi và `INFO` cho logical request hoàn tất.

### Tránh log quá nhiều

- Không ghi một log `INFO` cho từng token/chunk trong streaming.
- Không ghi stack trace cho mọi lỗi đầu vào do người dùng gửi sai.
- Không ghi toàn bộ request/response ở `DEBUG` trong production.
- Không log cùng một exception ở mọi tầng rồi tiếp tục ném lại; chọn nơi ghi log có ngữ cảnh đầy đủ.
- Dùng `DEBUG` hoặc `TRACE` tạm thời với thời gian bật và phạm vi rõ ràng.

## 3. Thiết kế log event có cấu trúc

Log event nên dùng tên sự kiện ổn định và trường có ý nghĩa. Tránh chỉ ghi một câu tự do như “AI call failed”.

### Trường nên có

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| `event` | Tên sự kiện | `ai.provider.completed` |
| `operationId` | Định danh một tác vụ nghiệp vụ | `op-7f31` |
| `requestId` | Định danh HTTP request nếu khác operation | `req-a91c` |
| `task` | Loại tác vụ | `answer`, `summarize`, `classify` |
| `stage` | Bước đang ghi nhận | `prompt`, `provider`, `validation` |
| `provider` | Nhà cung cấp đã chọn | `provider-a` |
| `modelProfile` | Profile do ứng dụng quản lý | `chat-standard` |
| `model` | Model/deployment nếu được phép ghi | `chat-model-x` |
| `outcome` | Kết quả | `success`, `failed`, `cancelled` |
| `durationMs` | Thời lượng bước hoặc operation | `1280` |
| `attempt` | Số lần gọi nếu có retry | `2` |
| `errorType` | Nhóm lỗi đã chuẩn hóa | `RATE_LIMITED` |
| `templateVersion` | Phiên bản prompt template | `answer-v4` |

Không phải sự kiện nào cũng cần tất cả trường. Giữ schema nhất quán nhưng chỉ ghi field có ý nghĩa cho event đó.

### Log dạng key-value với SLF4J

Ví dụ cơ bản:

```java
private static final Logger log =
    LoggerFactory.getLogger(AiAnswerService.class);

public void recordProviderSuccess(
        String operationId,
        String provider,
        String modelProfile,
        long durationMs) {

    log.info(
        "ai.provider.completed operationId={} provider={} modelProfile={} durationMs={} outcome={}",
        operationId,
        provider,
        modelProfile,
        durationMs,
        "success"
    );
}
```

Đây là log dạng key-value trong message. Nếu hệ thống log dùng JSON encoder, các field nên được xuất thành thuộc tính JSON riêng để dễ truy vấn. Không cần tự nối JSON bằng chuỗi vì dễ sai escaping và kiểu dữ liệu.

### Không dùng ID không ổn định làm metric tag

Operation ID và request ID hữu ích trong log để tìm một tác vụ. Chúng không phù hợp làm nhãn metric vì tạo cardinality rất cao. Log và metrics có mục đích lưu trữ/truy vấn khác nhau; không sao chép nguyên toàn bộ field log sang metrics.

## 4. Liên kết các sự kiện bằng operation ID

Một request AI có thể đi qua controller, service, RAG, moderation, nhiều model và tool. Cần một định danh ổn định để nối các sự kiện thuộc cùng một tác vụ.

### Phân biệt request ID và operation ID

- `requestId`: định danh một lần HTTP request.
- `operationId`: định danh tác vụ nghiệp vụ có thể kéo dài qua nhiều bước hoặc job nền.
- `traceId`: định danh distributed trace nếu ứng dụng có tracing.

Một HTTP request có thể khởi tạo một operation; một operation nền có thể tiếp tục sau khi HTTP request kết thúc. Không nhất thiết ba ID này phải giống nhau.

### Tạo ID ở backend

Nếu client gửi correlation ID, không nên tin nó như định danh nội bộ duy nhất. Có thể lưu giá trị client gửi ở field riêng sau khi giới hạn độ dài/ký tự, đồng thời tạo operation ID nội bộ ở backend. Tránh đưa chuỗi tùy ý của client trực tiếp vào log mà không validate vì có thể gây log injection hoặc tạo giá trị rất dài.

Ví dụ servlet filter:

```java
@Component
public class OperationIdFilter extends OncePerRequestFilter {
    private static final String HEADER = "X-Operation-Id";

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain)
            throws ServletException, IOException {

        String operationId = UUID.randomUUID().toString();
        MDC.put("operationId", operationId);
        response.setHeader(HEADER, operationId);

        try {
            filterChain.doFilter(request, response);
        } finally {
            MDC.remove("operationId");
        }
    }
}
```

Ví dụ này dành cho Spring MVC/Servlet. Nếu ứng dụng đã có filter hoặc tracing instrumentation tạo correlation ID, hãy tái sử dụng cơ chế hiện có thay vì tạo thêm ID chồng chéo. `MDC.remove` trong `finally` giúp tránh dữ liệu của request trước rò sang request khác khi thread được tái sử dụng.

### MDC và ứng dụng reactive

MDC dựa trên thread-local. Trong WebFlux/Reactor, một request có thể chuyển qua nhiều thread; vì vậy không nên giả định giá trị MDC tự đi theo publisher.

Có thể lưu ID trong Reactor Context:

```java
public Mono<Void> filter(
        ServerWebExchange exchange,
        WebFilterChain chain) {

    String operationId = UUID.randomUUID().toString();
    exchange.getResponse().getHeaders()
        .set("X-Operation-Id", operationId);

    return chain.filter(exchange)
        .contextWrite(context -> context.put("operationId", operationId));
}
```

Ở service reactive, đọc context trong publisher:

```java
return Mono.deferContextual(context -> {
    String operationId = context.getOrDefault("operationId", "unknown");
    log.info("ai.request.started operationId={} task={}",
        operationId, "answer");
    return performAiCall();
});
```

Reactor Context không tự biến thành MDC. Nếu cần MDC cho logging pattern, dùng cơ chế context propagation tương thích với stack Spring/Reactor đang dùng hoặc thiết lập MDC trong scope ngắn và xóa trong `finally`. Truyền operation ID như một tham số tường minh thường dễ hiểu và dễ kiểm thử hơn.

## 5. Ghi log vòng đời một lời gọi Spring AI

Một lời gọi chat có thể có các sự kiện sau:

```mermaid
flowchart TD
    A[Request accepted] --> B[Input validated]
    B --> C[Prompt prepared]
    C --> D[Provider call started]
    D --> E{Provider outcome}
    E -->|Success| F[Response parsed]
    E -->|Retryable failure| G[Retry / fallback]
    G --> D
    E -->|Final failure| H[Request failed]
    F --> I[Output validated]
    I --> J[Request completed]
```

Ở mỗi điểm, ghi event vừa đủ:

- `ai.request.started`: operation ID, task và model profile đã chọn.
- `ai.input.validated`: loại input, kích thước và outcome; không ghi raw content.
- `ai.prompt.prepared`: số message, byte/token estimate và template version.
- `ai.provider.started`: provider/model profile và attempt number.
- `ai.provider.completed`: duration, status và usage metadata nếu có.
- `ai.provider.failed`: error type đã chuẩn hóa, status code an toàn và attempt.
- `ai.response.validated`: output schema/version và validation outcome.
- `ai.request.completed`: tổng duration và outcome cuối.

Không bắt buộc tạo một log cho mọi bước nhỏ. Chọn các mốc đủ để xác định request dừng ở đâu và giữ số log hợp lý.

### Ví dụ service dùng ChatClient

```java
@Service
public class AiAnswerService {
    private static final Logger log =
        LoggerFactory.getLogger(AiAnswerService.class);

    private final ChatClient chatClient;

    public AiAnswerService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String answer(String question, String operationId) {
        long startedAt = System.nanoTime();
        log.info("ai.request.started operationId={} task={}",
            operationId, "answer");

        try {
            ChatResponse response = chatClient.prompt()
                .user(question)
                .call()
                .chatResponse();

            long durationMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - startedAt);

            log.info(
                "ai.provider.completed operationId={} durationMs={} outcome={}",
                operationId, durationMs, "success");

            String content = response.getResult().getOutput().getText();
            log.info("ai.request.completed operationId={} durationMs={} outcome={}",
                operationId, durationMs, "success");
            return content;
        } catch (RuntimeException error) {
            long durationMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - startedAt);
            log.warn(
                "ai.request.failed operationId={} durationMs={} errorType={}",
                operationId,
                durationMs,
                error.getClass().getSimpleName());
            throw error;
        }
    }
}
```

Ví dụ minh họa một lời gọi đồng bộ. Cần thêm import và xử lý null/validation theo response contract của ứng dụng. `ChatResponse`/output accessor có thể thay đổi theo API version; hãy dùng accessor tương ứng dependency đang cài. Đoạn code không log nội dung câu hỏi, response hoặc exception message vì các giá trị đó có thể chứa dữ liệu nhạy cảm.

Trong ứng dụng thực tế, tránh ghi hai event thành công trùng ý nghĩa nếu không cần. Có thể chỉ ghi `ai.provider.completed` ở tầng gọi model và `ai.request.completed` ở tầng use case để phân biệt provider với nghiệp vụ.

## 6. Ghi log lỗi provider có ích

Khi provider call thất bại, log cần đủ thông tin để phân loại lỗi mà không làm lộ request.

Các trường thường hữu ích:

- Provider/model profile.
- Attempt number và có fallback hay không.
- HTTP status hoặc error code đã chuẩn hóa nếu có.
- Error category như `RATE_LIMITED`, `TIMEOUT`, `AUTHENTICATION`, `INVALID_REQUEST`.
- Duration và deadline còn lại nếu ứng dụng theo dõi.
- Provider request ID nếu response có cung cấp và được phép lưu.

### Ví dụ phân biệt lỗi

```java
log.warn(
    "ai.provider.failed operationId={} provider={} attempt={} errorType={} status={}",
    operationId,
    provider,
    attempt,
    failureKind,
    statusCode
);
```

Với lỗi không phục hồi được khiến operation thất bại, application boundary có thể ghi `ERROR` một lần với operation ID và error category. Các tầng thấp có thể ném exception lên mà không log lặp lại cùng stack trace.

### Không log exception message một cách mặc định

Exception message có thể chứa URL query string, request body, model input, response fragment hoặc header. Cần xem xét trước khi ghi `error.getMessage()` hay toàn bộ exception. Nếu cần stack trace, dùng log có quyền truy cập hạn chế, redaction phù hợp và chỉ ở nơi có đủ ngữ cảnh.

## 7. Logging cho RAG, moderation và tool calling

Một tác vụ Spring AI có thể đi qua nhiều thành phần. Ghi log theo stage giúp xác định bước nào đã chạy mà không lưu toàn bộ nội dung.

### RAG

Có thể ghi:

- Số query retrieval.
- Số chunk/document được trả về.
- Vector store profile và duration.
- Có áp dụng metadata filter hay không.
- Số token context estimate.
- Outcome khi không tìm thấy tài liệu.

Tránh ghi raw document text, nội dung private hoặc danh sách source ID nhạy cảm. Nếu cần source reference để điều tra, dùng ID nội bộ có quyền truy cập và retention phù hợp.

### Moderation

Có thể ghi:

- Input/output moderation stage.
- Provider/model profile.
- Outcome tổng quát như `allowed`, `flagged`, `unavailable`.
- Category code nếu policy cho phép lưu.
- Duration và error type.

Không log raw content hoặc suy diễn thuộc tính nhạy cảm của người dùng từ moderation result. Giữ log ở mức trạng thái xử lý cần thiết.

### Tool calling

Có thể ghi tên tool đã allowlist, operation ID, duration, success/failure và loại lỗi. Không ghi tool arguments hoặc kết quả chứa thông tin tài khoản, token hay dữ liệu khách hàng. Tool execution là ranh giới nghiệp vụ; log model đề xuất tool không đồng nghĩa tool đã được backend cho phép thực thi.

## 8. Logging cho streaming

Streaming có vòng đời khác request-response. Không ghi một log cho mỗi chunk vì sẽ tạo lượng log lớn và làm tăng chi phí ingestion.

Nên ghi các mốc:

- `ai.stream.started`.
- `ai.stream.first_chunk` hoặc first-byte event nếu cần.
- `ai.stream.completed`.
- `ai.stream.failed`.
- `ai.stream.cancelled` khi client ngắt kết nối.

Có thể ghi duration, tổng chunk count, byte count hoặc token usage nếu có thể xác định. Không ghi chunk text. Nếu cần debug stream, dùng một test fixture tổng hợp hoặc sampling có thời hạn và redaction.

### Phân biệt lỗi stream và cancellation

Client disconnect có thể dẫn tới cancellation nhưng không nhất thiết là provider error. Ghi `cancelled` riêng giúp tránh tính nhầm thành lỗi model. Nếu provider stream bị lỗi sau khi đã phát chunk, ghi số chunk đã phát và outcome; không log nội dung chunk.

## 9. Structured logging và định dạng JSON

Log dạng text dễ đọc khi phát triển, nhưng log JSON có ích khi gửi tới hệ thống tập trung vì mỗi field có thể được lọc và truy vấn riêng.

Ví dụ JSON minh họa:

```json
{
  "timestamp": "2026-11-28T10:15:30Z",
  "level": "INFO",
  "logger": "AiAnswerService",
  "event": "ai.provider.completed",
  "operationId": "op-7f31",
  "task": "answer",
  "provider": "provider-a",
  "modelProfile": "chat-standard",
  "durationMs": 1280,
  "outcome": "success"
}
```

JSON encoder thường được cấu hình trong logging backend như Logback thông qua dependency và appender phù hợp. Không tự tạo JSON bằng cách nối chuỗi trong từng lệnh log. Giữ field name ổn định để dashboard/query không phải xử lý nhiều schema khác nhau.

### Trường bắt buộc và trường tùy chọn

Có thể thống nhất một schema nội bộ:

- Bắt buộc: timestamp, level, event, operation ID hoặc request ID, outcome.
- Theo provider: provider, model profile, attempt, status/error type.
- Theo tác vụ: task, stage, template version.
- Theo usage: input/output token nếu provider trả metadata.
- Theo latency: durationMs.

Không cần điền chuỗi rỗng cho trường không áp dụng; bỏ trường hoặc dùng giá trị enum rõ ràng như `unknown` nếu có ý nghĩa.

## 10. Bảo vệ dữ liệu và chống log injection

Prompt, completion, RAG context, tool arguments và provider metadata có thể chứa dữ liệu nhạy cảm. Mặc định nên log metadata chẩn đoán, không log nội dung.

### Không ghi các dữ liệu sau

- API key, bearer token, cookie hoặc Authorization header.
- Raw prompt, completion hoặc conversation history.
- Dữ liệu cá nhân, tài khoản, hồ sơ khách hàng hoặc bí mật nghiệp vụ.
- Toàn bộ retrieved documents và tool arguments.
- URL có query parameter chứa token/signed URL.
- Exception message chưa được kiểm tra.

### Redaction theo schema

Nếu một số trường nội dung thật sự cần thiết cho điều tra, hãy:

1. Xác định trường được phép lưu và mục đích.
2. Loại bỏ secret và dữ liệu không cần thiết trước khi log.
3. Mask hoặc hash định danh theo policy; hash không tự động biến dữ liệu thành vô danh.
4. Giới hạn quyền truy cập và thời hạn lưu.
5. Không dùng log redaction làm lý do để ghi toàn bộ payload.

### Chống log injection

Không nối raw input người dùng vào cấu trúc log không được escape. Dùng parameterized logging, giới hạn độ dài và chuẩn hóa ký tự điều khiển nếu field đến từ bên ngoài. Với JSON encoder, bảo đảm encoder escape đúng ký tự; không tự ghép JSON.

## 11. Retention và quyền truy cập log

Log có thể chứa thông tin vận hành nhạy cảm dù không có prompt/response. Hãy xác định:

- Nhóm nào được đọc log production.
- Ai được truy cập log provider/security.
- Retention theo loại log và yêu cầu pháp lý/nghiệp vụ.
- Quy trình export log cho incident và xóa bản sao.
- Cách audit truy cập và bảo vệ log khỏi sửa đổi trái phép.
- Môi trường dev/test có dùng dữ liệu production hay không.

Không nên giữ debug log vô thời hạn. Có thể giữ log vận hành tổng quát lâu hơn log chi tiết có nguy cơ chứa dữ liệu nhạy cảm. Quy tắc retention cần phù hợp với chính sách dữ liệu của tổ chức và provider.

## 12. Phân biệt logging với Observability

Logging là một tín hiệu quan trọng trong Observability, nhưng không đồng nghĩa toàn bộ Observability.

| Khía cạnh | Logging cơ bản | Observability chuyên sâu |
|---|---|---|
| Dữ liệu | Event record theo thời gian | Kết hợp logs, metrics, traces và context |
| Câu hỏi | Request này đã xảy ra điều gì? | Vì sao hệ thống có hành vi hoặc hiệu năng như hiện tại? |
| Ví dụ | Provider call timeout ở attempt 2 | p99 tăng do pool wait, retry và provider latency trên critical path |
| Phân tích | Tìm operation ID và đọc event | Correlate trace, metrics, dependency và phân phối latency |
| Công cụ | SLF4J/Logback và log collector | Micrometer, tracing/OpenTelemetry, dashboards, alerting |

Logging cơ bản có thể ghi `durationMs` của một call để hỗ trợ điều tra. Observability chuyên sâu còn cần timer/histogram theo thời gian, percentile, trace spans, context propagation, service maps, SLO và cảnh báo. Một dòng log không thể thay thế histogram hoặc distributed trace.

### Log và metrics khác nhau

- Log ghi từng sự kiện riêng lẻ, có thể chứa operation ID.
- Metric tổng hợp số lượng/thời lượng theo chiều có giới hạn, ví dụ task, provider và outcome.
- Không tạo metric tag từ operation ID, prompt hoặc user ID.
- Dùng log để điều tra một operation; dùng metric để nhận biết xu hướng và phạm vi ảnh hưởng.

### Log và trace khác nhau

Log cho biết event xảy ra. Trace biểu diễn quan hệ cha/con giữa các bước và thời gian của từng span trên nhiều service. Operation ID có thể giúp tìm trace nếu được liên kết đúng, nhưng chỉ ghi ID không tự tạo ra distributed tracing.

## 13. Phân biệt logging với Evaluation

Evaluation đánh giá chất lượng hoặc hành vi của model theo tiêu chí xác định. Nó không chỉ hỏi request thành công hay thất bại.

| Logging | Evaluation |
|---|---|
| Ghi `ai.request.completed outcome=success` | Đánh giá câu trả lời có đúng theo rubric không |
| Ghi output parse được | Đánh giá nội dung có đầy đủ và có căn cứ không |
| Ghi moderation outcome | Đánh giá policy coverage và false positive/false negative trên tập kiểm thử |
| Ghi model profile/version | So sánh chất lượng giữa model/profile trên cùng dataset |
| Ghi tool call thành công | Đánh giá model có chọn đúng tool và arguments không |

Một response HTTP 200 và một log `success` không chứng minh câu trả lời đúng, an toàn hoặc grounded. Evaluation cần dataset, rubric, evaluator, human review hoặc phương pháp đánh giá phù hợp. Không dùng log thành công làm nhãn chất lượng tự động.

### Logging có thể hỗ trợ Evaluation như thế nào?

Log có thể ghi model profile, prompt template version, task type và outcome để giúp tái tạo điều kiện đánh giá. Nếu cần lưu input/output làm evaluation dataset, đó là quyết định quản trị dữ liệu riêng: phải có quyền, mục đích, redaction, retention và quy trình chọn mẫu. Không tự động chuyển toàn bộ production logs thành dataset huấn luyện/evaluation.

## 14. Những lỗi logging thường gặp trong ứng dụng AI

| Lỗi | Hậu quả | Cách điều chỉnh |
|---|---|---|
| Log toàn bộ prompt/response ở INFO | Lộ dữ liệu, log phình to | Log metadata, kích thước và template version |
| Ghi API key/header khi debug | Credential bị lộ | Redact và không dump request object |
| Mỗi tầng log lại cùng exception | Trùng stack trace, khó xác định nguồn | Chọn một boundary ghi lỗi cuối; tầng khác bổ sung context có chọn lọc |
| Dùng user/request ID làm metric tag | Cardinality cao | Giữ ID trong log/trace, dùng tag hữu hạn cho metrics |
| Dùng MDC trong reactive mà không propagate | Log thiếu hoặc sai operation ID | Reactor Context/context propagation hoặc truyền ID tường minh |
| Log mỗi token trong stream | Tăng chi phí và nhiễu | Ghi start, first chunk, complete/error/cancel và tổng count |
| Coi HTTP 200 là quality success | Bỏ qua output sai hoặc không grounded | Tách transport outcome và evaluation result |
| Ghi exception message thô | Có thể lộ URL, prompt hoặc header | Chuẩn hóa error type/status và redaction |
| Bật TRACE lâu dài trong production | Tăng chi phí và rủi ro dữ liệu | Bật tạm thời, giới hạn scope và retention |

## 15. Quy trình thiết kế logging cho một tính năng Spring AI

Khi thêm logging vào tính năng AI, có thể thực hiện theo thứ tự:

1. Xác định các mốc vòng đời có giá trị chẩn đoán: accepted, prepared, provider started/completed, validated và completed.
2. Tạo hoặc nhận operation ID ở backend và truyền qua các bước.
3. Chọn event name, log level và field schema ổn định.
4. Ghi provider/model profile, task, duration, attempt và outcome khi phù hợp.
5. Không ghi raw prompt, response, secret, header hoặc tool arguments.
6. Với RAG/moderation/tool/streaming, ghi trạng thái và số lượng cần thiết thay cho payload.
7. Với WebFlux, truyền correlation context đúng qua Reactor Context hoặc context propagation.
8. Chuẩn hóa exception thành error category và tránh log trùng lặp.
9. Cấu hình structured logging, retention và quyền truy cập.
10. Dùng metrics/traces cho câu hỏi về xu hướng/critical path và Evaluation cho câu hỏi về chất lượng.
11. Kiểm thử redaction, correlation ID, event outcome và cancellation.

## 16. Kiểm thử logging

Logging cũng cần được kiểm thử, đặc biệt với dữ liệu nhạy cảm và các nhánh lỗi.

### Những điều nên xác minh

- Operation ID có mặt trong các event liên quan.
- Provider/model profile được ghi đúng theo routing decision.
- Success, failure, retry, fallback và cancellation có outcome khác nhau.
- Không có prompt, completion, API key hoặc Authorization header trong log.
- Exception message không bị đưa vào log nếu chưa được lọc.
- Streaming không tạo log cho từng chunk.
- MDC được xóa sau request servlet.
- Reactive context không bị mất khi đổi scheduler.
- Structured log có field và kiểu dữ liệu nhất quán.

### Test redaction

Dùng input tổng hợp chứa chuỗi sentinel như `TEST_SECRET_DO_NOT_LOG` và xác nhận chuỗi đó không xuất hiện trong log capture. Không dùng secret thật làm dữ liệu test. Với JSON logging, parse output và kiểm tra các field nhạy cảm bị loại bỏ.

### Test lỗi và cancellation

Giả lập provider timeout, 429, 5xx, invalid request và stream cancellation. Xác nhận log có event/error category đúng, không ghi stack trace trùng lặp và không ghi payload.

## Kết luận

Logging kỹ thuật cơ bản trong Spring AI ghi lại những sự kiện quan trọng của request: input đã được kiểm tra, prompt đã chuẩn bị, provider/model đã được gọi, retry/fallback xảy ra, response được validate và operation kết thúc ra sao. Log cần có operation ID, event name, outcome và metadata đủ dùng; đồng thời tránh raw prompt, completion, credential và dữ liệu nhạy cảm.

Logging là một phần của bức tranh vận hành. Observability chuyên sâu dùng logs cùng metrics/traces để giải thích hành vi, latency và quan hệ giữa các thành phần. Evaluation dùng dataset và tiêu chí riêng để đánh giá chất lượng, groundedness, safety hoặc độ chính xác của model. Giữ rõ ba mục đích này giúp log dễ đọc, an toàn và hữu ích cho chẩn đoán mà không biến log thành kho dữ liệu hội thoại hay công cụ đánh giá chất lượng thiếu kiểm chứng.
