# Chẩn đoán

## Ghi log có chọn lọc và che nội dung nhạy cảm

Khi tích hợp Spring AI, log giúp điều tra lỗi provider, độ trễ, mức sử dụng token, tool calling và hành vi của advisor. Tuy nhiên, prompt, lịch sử hội thoại, tài liệu RAG, kết quả tool và câu trả lời có thể chứa thông tin cá nhân, dữ liệu kinh doanh, mã truy cập hoặc bí mật hệ thống. Ghi toàn bộ request/response để debug có thể biến hệ thống log thành một nơi lưu trữ dữ liệu nhạy cảm ngoài dự kiến.

Một chiến lược phù hợp là ghi **sự kiện và metadata cần cho vận hành**, đồng thời loại bỏ nội dung trước khi nó đi vào logger. Khi cần kiểm tra nội dung để tái hiện lỗi, hãy dùng một quy trình chẩn đoán có phê duyệt, phạm vi hẹp, thời hạn ngắn và dữ liệu đã được làm sạch. Spring AI đã mặc định không export prompt/completion và nhiều loại nội dung đa phương thức; ứng dụng cần giữ chính sách đó nhất quán ở advisor, service, provider SDK và hạ tầng log.

~~~mermaid
flowchart TD
    A[ChatClient / ChatModel request] --> B[Application diagnostics]
    B --> C[Classify fields]
    C --> D[Allowlist operational metadata]
    C --> E[Exclude or redact sensitive content]
    D --> F[Structured log event]
    E --> F
    F --> G[Restricted log pipeline]
    G --> H[Retention, access audit and alerting]
    A --> I[Micrometer observations]
    I --> J[Metrics and traces without prompt bodies]
    J --> H
~~~

### 1. Mục tiêu của logging trong ứng dụng AI

Không phải mọi log đều phục vụ cùng một mục đích. Nên phân biệt ba nhóm:

| Nhóm | Câu hỏi cần trả lời | Dữ liệu phù hợp |
| --- | --- | --- |
| Operational log | Request chạy thành công không? Chậm ở đâu? Provider nào được gọi? | Interaction ID, operation, provider/model, duration, status, token usage, error code |
| Security log | Ai đã thực hiện hành động nào? Có dấu hiệu truy cập hoặc lạm dụng bất thường không? | User/tenant reference đã giả danh, authorization result, tool/action name, event time, outcome |
| Diagnostic content | Prompt hoặc response cụ thể nào làm phát sinh lỗi? | Chỉ dùng trong quy trình chẩn đoán được kiểm soát; phải có phân loại, redaction, giới hạn truy cập và retention riêng |

Operational và security log thường có thể đáp ứng phần lớn nhu cầu mà không cần lưu nội dung prompt hoặc completion. Diagnostic content là trường hợp đặc biệt vì có thể chứa dữ liệu người dùng và bí mật của ứng dụng.

### 2. Xác định nội dung nhạy cảm trong luồng Spring AI

Một request AI có thể mang nhiều loại dữ liệu hơn phần câu hỏi người dùng:

| Nguồn | Ví dụ dữ liệu | Cách xử lý mặc định |
| --- | --- | --- |
| System/developer prompt | Quy tắc nội bộ, chính sách, cấu trúc hệ thống | Không ghi nội dung; ghi prompt version hoặc template ID |
| User message | Tên, email, số điện thoại, yêu cầu hỗ trợ, thông tin đơn hàng | Không ghi raw text; ghi độ dài và loại tác vụ |
| Chat history | Các lượt trước, session context | Không ghi nội dung; chỉ ghi session reference đã giả danh nếu thực sự cần |
| RAG context | Đoạn trích tài liệu nội bộ, hồ sơ khách hàng, hợp đồng | Không ghi đoạn trích; có thể ghi số tài liệu và loại nguồn |
| Tool arguments | ID khách hàng, thông tin thanh toán, truy vấn nội bộ | Không ghi arguments; ghi tool name, duration và outcome |
| Tool result | Hồ sơ, số dư, dữ liệu truy xuất | Không ghi raw result; ghi trạng thái hoặc số lượng bản ghi |
| Model completion | Câu trả lời có thể lặp lại dữ liệu từ prompt hoặc tài liệu | Không ghi raw text; ghi output length, finish reason và validation status |
| Ảnh/PDF/audio/video | Giấy tờ, khuôn mặt, chữ ký, giọng nói, nội dung cuộc gọi | Không ghi bytes, base64, filename/path hoặc transcript |
| Provider credentials | API key, bearer token, signed URL | Tuyệt đối không ghi; loại bỏ khỏi log và exception context |

Đừng coi output của model là dữ liệu an toàn chỉ vì model đã tạo ra nó. Model có thể nhắc lại email, số tài khoản, địa chỉ hoặc nội dung tài liệu mà ứng dụng đã gửi vào prompt.

### 3. Ưu tiên không thu thập nội dung

Biện pháp tốt nhất là không đưa dữ liệu nhạy cảm vào log ngay từ đầu. Hãy thiết kế event theo allowlist:

- Thời điểm, tên service và phiên bản ứng dụng.
- Interaction ID hoặc trace ID được tạo/kiểm soát ở server.
- Operation name và loại tác vụ, ví dụ support-answer hoặc document-summary.
- Provider, model ID và chế độ call/stream.
- Thời gian thực thi, trạng thái hoàn tất và error code đã chuẩn hóa.
- Input/output token usage khi provider trả metadata.
- Số message, số tài liệu truy xuất, số tool call hoặc độ dài nội dung.
- Kết quả validation, guardrail hoặc authorization.

Không serialize toàn bộ ChatClientRequest, Prompt, ChatResponse, UserMessage, AssistantMessage, ToolResponseMessage hoặc object DTO nghiệp vụ rồi gửi thẳng vào logger. Việc gọi toString() trên object lớn có thể vô tình đưa nội dung nhạy cảm vào log.

### 4. Giữ prompt và completion logging ở trạng thái tắt

Spring AI 2.1.0 mặc định không export nội dung prompt/completion vì chúng thường lớn và có thể chứa thông tin riêng tư. Có thể khai báo tường minh trong cấu hình để chính sách dễ kiểm tra khi review:

~~~yaml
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
    image:
      observations:
        log-prompt: false
    audio:
      speech:
        observations:
          log-text: false
      transcription:
        observations:
          log-transcript: false
~~~

Các thuộc tính quan trọng:

| Property | Mặc định | Nội dung được kiểm soát |
| --- | --- | --- |
| spring.ai.chat.client.observations.log-prompt | false | Prompt ở tầng ChatClient |
| spring.ai.chat.client.observations.log-completion | false | Completion ở tầng ChatClient |
| spring.ai.chat.observations.log-prompt | false | Prompt ở tầng ChatModel |
| spring.ai.chat.observations.log-completion | false | Completion ở tầng ChatModel |
| spring.ai.chat.observations.include-error-logging | false | Nội dung error trong chat observations |
| spring.ai.tools.observations.include-content | false | Tool arguments và tool results |
| spring.ai.image.observations.log-prompt | false | Nội dung prompt của image model |
| spring.ai.audio.speech.observations.log-text | false | Văn bản gửi đến TTS |
| spring.ai.audio.transcription.observations.log-transcript | false | Transcript do STT trả về |

Các cờ này điều khiển nội dung trong Spring AI observations. Chúng không kiểm soát mọi logger khác trong ứng dụng. Ví dụ, một advisor tự ghi request/response, HTTP wire logger của SDK hoặc code gọi logger trong service vẫn có thể làm lộ dữ liệu. Hãy kiểm tra toàn bộ đường logging, không chỉ các property trên.

### 5. Phân biệt Observability với log nội dung

Spring AI tích hợp Micrometer Observation để cung cấp metrics và tracing cho ChatClient, advisor, ChatModel, embedding, image và vector store ở các phạm vi được hỗ trợ. Phần lớn câu hỏi vận hành có thể trả lời bằng metadata:

- Model/provider nào được gọi?
- Request dùng call hay stream?
- Lời gọi mất bao lâu?
- Có bao nhiêu input/output token?
- Advisor nào chạy và mất bao lâu?
- Tool nào được sử dụng?
- Provider trả lỗi hoặc finish reason nào?

Ví dụ, metric gen_ai.client.token.usage giúp theo dõi mức sử dụng token; các observation có thể chứa model name, stream flag, response ID, finish reason và usage. Không cần thêm raw prompt vào trace để đo latency hoặc chi phí.

### 6. Không đưa dữ liệu có cardinality cao vào metric tags

Micrometer phân biệt low-cardinality và high-cardinality key:

- Low-cardinality có tập giá trị hữu hạn, ổn định; có thể dùng trong metrics và traces. Ví dụ operation, provider, model family hoặc stream=true/false.
- High-cardinality có thể tạo ra rất nhiều giá trị khác nhau; thường chỉ nên đưa vào trace. Ví dụ request ID, conversation ID hoặc URL đầy đủ.

Không đưa email, số điện thoại, user ID, tenant ID, session ID, prompt hash hoặc nội dung tool vào metric tags. Chúng làm tăng số time series, chi phí backend và nguy cơ lộ dữ liệu. Với trace, chỉ thêm định danh nếu thực sự cần điều tra và đã được giả danh/giảm thiểu.

Spring AI có các high-cardinality attributes như conversation ID, tool names, response ID và một số request options. Một số thuộc tính có thể tiết lộ cách hệ thống vận hành hoặc mối liên hệ với người dùng. Hãy xem lại convention và exporter trước khi gửi trace đến hệ thống bên ngoài.

### 7. Ghi event có cấu trúc thay vì ghi raw object

Tạo một DTO chỉ chứa trường được phép ghi:

~~~java
public record AiCallSummary(
    String interactionId,
    String operation,
    String provider,
    String model,
    String outcome,
    long durationMs,
    Integer inputTokens,
    Integer outputTokens,
    String errorCode
) {}
~~~

Logger chỉ ghi các trường đã được phê duyệt:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

@Component
public class AiDiagnosticLogger {

    private static final Logger log =
        LoggerFactory.getLogger(AiDiagnosticLogger.class);

    public void completed(AiCallSummary event) {
        log.info(
            "ai.call.completed interactionId={} operation={} provider={} model={} outcome={} durationMs={} inputTokens={} outputTokens={}",
            event.interactionId(),
            event.operation(),
            event.provider(),
            event.model(),
            event.outcome(),
            event.durationMs(),
            event.inputTokens(),
            event.outputTokens()
        );
    }

    public void failed(
            AiCallSummary event,
            String safeErrorCode,
            Throwable failure) {
        log.warn(
            "ai.call.failed interactionId={} operation={} provider={} model={} errorCode={} exceptionType={}",
            event.interactionId(),
            event.operation(),
            event.provider(),
            event.model(),
            safeErrorCode,
            failure.getClass().getSimpleName()
        );
    }
}
~~~

DTO này không có field prompt, completion, tool arguments, authorization header hoặc exception message. Với lỗi, ghi error code đã chuẩn hóa và loại exception. Không truyền Throwable làm tham số cuối cho logger một cách tự động nếu message/stack trace có thể chứa request body, URL có token hoặc dữ liệu provider.

Nếu cần stack trace để điều tra lỗi kỹ thuật, hãy gửi nó tới diagnostic sink có quyền đọc hạn chế, kiểm soát redaction và retention riêng. Không dùng stack trace như cách thay thế cho event có cấu trúc.

### 8. Dùng SimpleLoggerAdvisor có chọn lọc

SimpleLoggerAdvisor có thể ghi request và response của ChatClient. Đây là công cụ tiện lợi khi phát triển, nhưng cấu hình mặc định có thể ghi nội dung message. Không nên thêm advisor này với formatter mặc định vào production nếu prompt có dữ liệu người dùng.

Spring AI cho phép tùy chỉnh hàm chuyển request/response thành chuỗi. Có thể chỉ ghi số lượng message và trạng thái response:

~~~java
import org.springframework.ai.chat.client.advisor.SimpleLoggerAdvisor;

SimpleLoggerAdvisor safeLoggerAdvisor = SimpleLoggerAdvisor.builder()
    .requestToString(request ->
        "messageCount=" + request.prompt().getInstructions().size())
    .responseToString(response ->
        "responsePresent=" + (response != null))
    .order(0)
    .build();
~~~

Ví dụ này không đọc text hoặc metadata của message. Nếu cần thêm thông tin, hãy lấy từ allowlist như operation, model, số lượng message hoặc thời gian. Không nối request.prompt().getUserMessage().getText() hoặc response.getResult().getOutput().getText() vào log production.

SimpleLoggerAdvisor có thể chạy nhiều lần tùy vị trí trong advisor chain, đặc biệt khi có tool-calling loop. Chọn order có chủ đích và kiểm thử số event được tạo ra. Nếu chỉ cần metrics/tracing, hãy ưu tiên Spring AI observability thay vì logger advisor ghi nội dung.

### 9. Che dữ liệu theo trường, không chỉ bằng regex

Redaction nên dựa trên phân loại dữ liệu và schema:

1. Xác định field nào được phép ghi.
2. Loại bỏ toàn bộ field không nằm trong allowlist.
3. Với field cần giữ một phần, áp dụng masking hoặc pseudonymization.
4. Làm sạch ký tự điều khiển trước khi ghi.
5. Kiểm thử rằng giá trị gốc không xuất hiện trong log.

Ví dụ, nếu event cần tham chiếu user, hãy dùng một mã giả danh được tạo bằng HMAC thay vì email hoặc user ID trực tiếp. Hash không khóa của email hoặc số điện thoại có thể bị dò ngược bằng từ điển vì miền giá trị nhỏ.

~~~java
import java.nio.charset.StandardCharsets;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.util.HexFormat;

public final class PseudonymousId {

    private PseudonymousId() {}

    public static String hmacSha256(String value, byte[] secret) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            byte[] digest = mac.doFinal(value.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        }
        catch (Exception exception) {
            throw new IllegalStateException("Không thể tạo mã tham chiếu.", exception);
        }
    }
}
~~~

Secret HMAC phải được lưu trong secret manager, không ghi vào log hoặc repository. Dùng key rotation và versioning nếu cần duy trì khả năng liên kết sự kiện trong một khoảng thời gian. Mã giả danh vẫn là dữ liệu có thể liên kết; chỉ giữ khi mục đích vận hành cần thiết.

### 10. Làm sạch chuỗi và chống log injection

Nếu buộc phải ghi một giá trị text đã được phê duyệt, hãy loại bỏ hoặc encode CR, LF và các ký tự điều khiển để dữ liệu đầu vào không thể tạo thêm log line giả. Structured logging/JSON encoder giúp escape giá trị, nhưng vẫn cần kiểm tra field và giới hạn độ dài.

Một helper đơn giản cho dữ liệu đã được cho phép ghi:

~~~java
public final class LogTextSanitizer {

    private LogTextSanitizer() {}

    public static String singleLine(String value, int maxLength) {
        if (value == null) {
            return null;
        }

        String sanitized = value
            .replace('\r', ' ')
            .replace('\n', ' ')
            .replace('\u0000', ' ');

        if (sanitized.length() > maxLength) {
            return sanitized.substring(0, maxLength) + "[TRUNCATED]";
        }
        return sanitized;
    }
}
~~~

Sanitizer trên chỉ chống một số dạng log injection và giới hạn chiều dài. Nó không nhận diện đầy đủ PII, token hay bí mật. Không dùng nó để biến raw prompt thành dữ liệu an toàn rồi ghi toàn bộ.

### 11. Redaction regex chỉ là lớp phòng vệ bổ sung

Regex có thể phát hiện một số mẫu phổ biến như bearer token hoặc email, nhưng không thể xác định mọi dữ liệu nhạy cảm. Tên người, địa chỉ, số hồ sơ, nội dung sức khỏe và bí mật nghiệp vụ không có một định dạng duy nhất. Nếu có nhu cầu log một phần text đã được phê duyệt, có thể áp dụng bộ lọc bổ sung:

~~~java
import java.util.regex.Pattern;

public final class SensitiveTextRedactor {

    private static final Pattern BEARER = Pattern.compile(
        "(?i)(authorization\\s*[:=]\\s*bearer\\s+)[^\\s,;]+");
    private static final Pattern API_KEY = Pattern.compile(
        "(?i)(api[_-]?key\\s*[:=]\\s*)[^\\s,;]+");
    private static final Pattern EMAIL = Pattern.compile(
        "(?i)[A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}");

    private SensitiveTextRedactor() {}

    public static String redact(String value) {
        if (value == null) {
            return null;
        }

        String result = BEARER.matcher(value)
            .replaceAll("$1[REDACTED]");
        result = API_KEY.matcher(result)
            .replaceAll("$1[REDACTED]");
        result = EMAIL.matcher(result)
            .replaceAll("[EMAIL]");

        return LogTextSanitizer.singleLine(result, 500);
    }
}
~~~

Ví dụ chỉ nhận diện một số mẫu có cấu trúc. Nó có thể bỏ sót token có định dạng khác, dữ liệu được viết cách quãng hoặc thông tin nhạy cảm nằm trong ảnh/transcript. Dùng allowlist trước, redaction regex sau; không đảo thứ tự.

### 12. Không log exception message hoặc HTTP body một cách mù quáng

Thông báo lỗi từ provider, SDK, HTTP client hoặc tool có thể chứa:

- URL có query parameter hoặc signed token.
- Header xác thực.
- Request/response body.
- Tên file, đường dẫn nội bộ hoặc storage key.
- Một phần prompt hoặc dữ liệu provider trả lại.

Khi bắt lỗi, ánh xạ sang error code do ứng dụng kiểm soát. Ghi loại exception và operation; chỉ thêm thông tin đã làm sạch. Tránh ghi nguyên văn exception message, request headers, response body hoặc object có chứa prompt.

| Lỗi | Trường nên ghi | Trường nên loại bỏ |
| --- | --- | --- |
| Authentication provider | Provider, error code, status, interaction ID | API key, Authorization header, raw URL |
| Rate limit | Provider, model, status, retry-after nếu đã kiểm tra | Request body và user prompt |
| Timeout | Duration, timeout stage, provider/model | Request/response body |
| Output validation | Schema name/version, validation category | Raw completion nếu chứa dữ liệu |
| Tool failure | Tool name, duration, outcome, error code | Tool arguments/result |
| Authorization failure | Actor reference đã giả danh, resource type, decision | Token, raw document content |

### 13. Ghi log streaming mà không lưu từng chunk

Với streaming, không log nội dung mỗi chunk theo mặc định. Stream có thể chứa toàn bộ câu trả lời và tạo lượng log lớn. Thay vào đó, ghi:

- Interaction ID và stream ID.
- Thời điểm bắt đầu và kết thúc.
- Provider/model và operation.
- Time to first chunk và tổng duration.
- Số chunk hoặc tổng byte được gửi.
- Finish reason, trạng thái completed/failed/cancelled.
- Usage metadata nếu provider cung cấp.

Nếu stream bị hủy, ghi trạng thái cancellation và thời gian đã chạy. Không ghi chunk text, raw SSE payload hoặc transcript từng phần. Nếu phải debug nội dung, áp dụng quy trình chẩn đoán có phê duyệt và giới hạn số lượng request.

### 14. Ghi log cho tool calling và RAG

Tool arguments và tool result có thể chứa dữ liệu từ database, CRM, hệ thống thanh toán hoặc API nội bộ. Spring AI mặc định không export tool content trong observations; giữ cờ include-content ở false.

Có thể ghi:

- Tool name đã được allowlist.
- Số lần gọi tool và thời gian thực thi.
- Kết quả thành công/thất bại.
- Loại validation hoặc authorization decision.
- Số lượng tài liệu RAG được truy xuất và source category.
- Retrieval duration và trạng thái vector store.

Không ghi raw tool arguments, tool result, đoạn trích RAG hoặc metadata filter có thể tiết lộ tenant/user. Với hành động có side effect, tạo audit event riêng để ghi actor reference, action, resource type, authorization result và outcome; không sao chép toàn bộ payload vào audit log.

### 15. Logging cho ảnh, audio, video và tài liệu

Media có thể mang dữ liệu nhạy cảm dù tên file không thể hiện điều đó. Hãy ghi metadata kỹ thuật đã được phép:

| Loại | Metadata có thể ghi | Không ghi |
| --- | --- | --- |
| Ảnh | MIME đã xác minh, byte size, dimensions, processing duration | Ảnh, base64, EXIF, khuôn mặt, filename gốc |
| PDF | Số trang, MIME, byte size, parser status | Nội dung trang, attachment, đường dẫn storage |
| Audio | Duration, codec, sample rate, processing status | Audio bytes, transcript, giọng nói hoặc filename |
| Video | Duration, resolution, số frame đã lấy | Frame image, audio track, raw URL |
| TTS | Model, voice ID nếu được phép, duration, byte count | Văn bản được đọc hoặc audio bytes |

Transcript thường là dữ liệu cá nhân. Không bật transcription transcript logging chỉ để debug pipeline. Nếu cần xác minh chất lượng STT, dùng bộ audio thử nghiệm không nhạy cảm và lưu kết quả trong môi trường test riêng.

### 16. Correlation ID và trace context

Correlation ID giúp nối log của controller, application service, advisor, ChatModel và tool call. Ưu tiên trace/span ID do Micrometer Tracing tạo; nếu cần interaction ID riêng, tạo ở server hoặc xác thực định dạng trước khi chấp nhận từ client.

Không dùng email, số điện thoại, raw session ID hoặc prompt hash không khóa làm correlation ID. ID trong log nên ngẫu nhiên hoặc pseudonymous và không chứa ý nghĩa nghiệp vụ.

Với ứng dụng reactive/streaming, MDC theo thread không tự động đảm bảo được truyền qua mọi thread switch. Dùng context propagation phù hợp với Reactor/Micrometer và kiểm thử correlation ID ở cả luồng call lẫn stream.

### 17. Tách log vận hành và audit trail

Operational log trả lời câu hỏi kỹ thuật; audit trail ghi lại hành động cần truy vết. Không nên biến raw prompt log thành audit trail.

Ví dụ, khi model yêu cầu tool hoàn tiền:

- Operational log ghi tool name, duration, status và error code.
- Audit event ghi actor reference, order reference đã giả danh hoặc mã nội bộ phù hợp, action=refund, authorization decision, approval reference và outcome.
- Không ghi thông tin thẻ, token thanh toán, địa chỉ hoặc toàn bộ tool payload.

Audit log cần quyền ghi/đọc riêng, chống sửa/xóa trái phép và quy trình xem xét. Các sự kiện đăng nhập, authorization failure, thay đổi quyền, truy cập dữ liệu nhạy cảm và hành động quản trị cần được ghi theo chính sách an ninh của tổ chức.

### 18. Bảo vệ log sau khi ghi

Redaction ở ứng dụng không đủ nếu hệ thống log có quyền truy cập quá rộng hoặc giữ dữ liệu vô thời hạn. Cần xác định:

- Ai được xem log và ai được phép thay đổi cấu hình logging.
- Log được truyền qua TLS và mã hóa khi lưu hay chưa.
- Quyền truy cập log có được audit và rà soát định kỳ không.
- Retention theo mục đích, pháp luật và hợp đồng.
- Backup, archive và bản export có cùng chính sách xóa/retention không.
- Có phát hiện log bị sửa/xóa hoặc pipeline ngừng ghi không.
- Debug logging có tự động hết hạn và quay về cấu hình an toàn không.

Không gửi log chứa dữ liệu nhạy cảm đến SaaS hoặc hệ thống của bên thứ ba nếu chưa đánh giá điều khoản xử lý dữ liệu, vùng lưu trữ, quyền truy cập và retention.

### 19. Debug có kiểm soát theo môi trường

Có thể cần log chi tiết hơn khi tái hiện lỗi, nhưng không nên bật prompt/completion logging toàn hệ thống trong production. Một quy trình an toàn nên:

1. Chỉ bật cho một interaction hoặc nhóm request được phê duyệt.
2. Dùng dữ liệu test/synthetic hoặc đã khử định danh.
3. Giới hạn thời gian và số lượng request.
4. Giới hạn người được đọc log diagnostic.
5. Redact trước khi ghi và trước khi export.
6. Ghi audit về ai bật/tắt và lý do.
7. Tự động tắt khi hết thời hạn.

Nếu không thể bảo đảm các điều kiện này, hãy thu metadata, trace, provider status và reproduction test thay vì ghi raw prompt/response.

### 20. Kiểm thử redaction và logging

Kiểm thử phải chứng minh dữ liệu nhạy cảm không xuất hiện trong log, kể cả khi request thất bại:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Prompt chứa email | Email không xuất hiện trong log |
| Request có bearer token | Token không xuất hiện trong log hoặc exception |
| Response nhắc lại thông tin cá nhân | Completion không được ghi raw |
| Tool arguments có account ID | Chỉ tool name/outcome được ghi |
| Transcript có địa chỉ | Transcript không xuất hiện |
| Input chứa CR/LF | Không thể tạo log entry giả |
| Provider trả lỗi kèm body | Log chỉ chứa error code/type đã làm sạch |
| Stream bị cancel | Có event cancelled nhưng không có chunk text |
| Log ở mức DEBUG | Không vô tình kích hoạt raw request logging |
| Observation exporter | Prompt/completion/tool content vẫn tắt |

Ví dụ unit test cho redactor:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class SensitiveTextRedactorTests {

    @Test
    void masksBearerTokenApiKeyAndEmail() {
        String input = "Authorization: Bearer abc.def.ghi "
            + "api_key=sk-secret-value user=person@example.com";

        String result = SensitiveTextRedactor.redact(input);

        assertThat(result)
            .contains("Bearer [REDACTED]")
            .contains("api_key=[REDACTED]")
            .contains("[EMAIL]")
            .doesNotContain("abc.def.ghi")
            .doesNotContain("sk-secret-value")
            .doesNotContain("person@example.com");
    }
}
~~~

Ngoài unit test redactor, hãy capture log event bằng appender trong test và xác minh logger chỉ nhận các field allowlist. Test cả nhánh success, exception, tool calling và streaming cancellation. Một redactor pass không chứng minh toàn bộ hệ thống logging an toàn nếu logger khác vẫn ghi object thô.

### 21. Checklist trước khi phát hành

- [ ] Có danh mục dữ liệu được phép ghi và dữ liệu bị cấm ghi.
- [ ] Prompt/completion logging giữ ở false trong production.
- [ ] Tool arguments/results, image prompt, TTS text và STT transcript không được export mặc định.
- [ ] Không ghi raw request/response, headers, provider body hoặc exception message.
- [ ] Log dùng DTO/event allowlist thay vì serialize object nghiệp vụ.
- [ ] PII và session reference được loại bỏ hoặc pseudonymize khi cần.
- [ ] Redaction chạy trước logger/appender/exporter.
- [ ] CR/LF và dữ liệu untrusted được sanitize/encode.
- [ ] Không đưa user/session/prompt data vào metric tags.
- [ ] Trace attributes chỉ chứa dữ liệu cần thiết và đã phân loại.
- [ ] Streaming log metadata, không log từng chunk.
- [ ] Tool/RAG log tên, trạng thái và số lượng; không log arguments/results/raw context.
- [ ] Audit trail tách khỏi operational log.
- [ ] Log storage có access control, encryption, retention và access audit.
- [ ] Debug logging có scope, thời hạn và người phê duyệt.
- [ ] Có test khẳng định secret/PII không xuất hiện trong log success và failure.

### Tài liệu tham khảo

- [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
- [Spring AI 2.1.0 — ChatClient API và SimpleLoggerAdvisor](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 2.1.0 — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html)
- [Spring Framework — Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html)
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)

### Tóm tắt

Ghi log có chọn lọc bắt đầu bằng việc quyết định trường nào được phép ghi, thay vì thu thập toàn bộ prompt và response rồi cố gắng che sau. Spring AI 2.1.0 mặc định không export prompt/completion, tool content, image prompt, TTS text và STT transcript; hãy giữ các cờ này tắt trong production. Dùng event có cấu trúc, correlation ID đã giả danh, metrics/traces không chứa nội dung, redaction trước logger và audit trail riêng. Kiểm thử cả success, error, tool calling và streaming để xác nhận dữ liệu nhạy cảm không xuất hiện trong bất kỳ log path nào.
