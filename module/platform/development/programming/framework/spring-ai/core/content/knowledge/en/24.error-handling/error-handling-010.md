# Thiết kế thông báo lỗi hữu ích và che thông tin nhạy cảm

Khi một tính năng Spring AI gặp lỗi, người dùng cần biết điều gì đã xảy ra và có thể làm gì tiếp theo. Đội vận hành lại cần đủ thông tin để tìm nguyên nhân ở ứng dụng, provider hoặc workflow. Hai nhu cầu này khác nhau: thông báo gửi cho người dùng phải ngắn gọn, ổn định và an toàn; dữ liệu chẩn đoán nội bộ cần chi tiết hơn nhưng vẫn phải được lọc, giới hạn quyền truy cập và thời gian lưu.

Nếu trả nguyên exception của provider, ứng dụng có thể làm lộ API endpoint nội bộ, model deployment, request ID, prompt fragment, URL có token hoặc chi tiết tài khoản. Nếu chỉ trả “Đã xảy ra lỗi”, người dùng không biết nên sửa input, thử lại hay liên hệ hỗ trợ. Cách thiết kế tốt là ánh xạ lỗi kỹ thuật sang mã lỗi nghiệp vụ ổn định, tạo thông báo có thể hành động, gắn correlation ID và chỉ đưa dữ liệu đã được cho phép vào response/log.

Bài học này hướng dẫn thiết kế hợp đồng lỗi cho ứng dụng Spring AI, phân loại lỗi provider/model, xây dựng response bằng Spring Boot, che dữ liệu nhạy cảm, liên kết request để hỗ trợ điều tra và kiểm thử để ngăn rò rỉ thông tin.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt thông tin lỗi dành cho người dùng với thông tin chẩn đoán nội bộ.
- Thiết kế mã lỗi ổn định và thông báo có thể hành động.
- Chọn HTTP status phù hợp với lỗi validation, quota, provider và hệ thống.
- Ánh xạ exception Spring AI/provider sang lỗi ứng dụng.
- Dùng `ProblemDetail` và `@RestControllerAdvice` để chuẩn hóa error response.
- Tạo correlation ID để người dùng và support có thể tham chiếu cùng một sự cố.
- Nhận diện và che API key, token, prompt, PII, URL và provider metadata nhạy cảm.
- Tránh trả exception message hoặc stack trace trực tiếp cho client.
- Thiết kế redaction theo allowlist và kiểm thử log/response không rò rỉ dữ liệu.

## 1. Hai đối tượng nhận thông tin lỗi

Một lỗi AI thường cần hai dạng thông tin khác nhau.

| Nội dung | Người dùng/API client | Đội phát triển/vận hành |
|---|---|---|
| Mục tiêu | Hiểu trạng thái và bước tiếp theo | Tìm nguyên nhân và khắc phục |
| Mã lỗi | Mã ổn định, có tài liệu | Error category và exception type nội bộ |
| Thông báo | Ngắn, dễ hiểu, không chứa chi tiết hạ tầng | Ngữ cảnh kỹ thuật đã lọc |
| Provider/model | Thường chỉ hiển thị profile thân thiện nếu cần | Provider, model profile, attempt, status an toàn |
| Correlation ID | Có thể hiển thị để liên hệ hỗ trợ | Dùng để tìm log/trace |
| Prompt/response | Không trả lại ngoài hợp đồng tính năng | Chỉ lưu nếu được phép và đã bảo vệ |
| Stack trace | Không | Chỉ trong hệ thống nội bộ có kiểm soát, tránh cause message nhạy cảm |

Ví dụ, provider trả 429 do rate limit. Người dùng có thể nhận:

```json
{
  "code": "AI_PROVIDER_BUSY",
  "message": "Dịch vụ AI đang bận. Vui lòng thử lại sau ít phút.",
  "correlationId": "op-7f31",
  "retryable": true
}
```

Đội vận hành có thể tra cứu correlation ID để xem provider profile, HTTP status, attempt count, thời gian và error category. Response không cần tiết lộ tên endpoint, quota nội bộ hoặc nội dung exception gốc.

## 2. Thiết kế hợp đồng lỗi ổn định

Không để API contract phụ thuộc vào exception class của provider. Nếu đổi provider hoặc nâng phiên bản SDK, exception type/message có thể thay đổi. Hãy ánh xạ chúng sang một tập mã lỗi do ứng dụng quản lý.

### Mã lỗi nên ổn định

Ví dụ:

| Mã lỗi | Ý nghĩa | Hành động gợi ý |
|---|---|---|
| `AI_INVALID_INPUT` | Input không hợp lệ hoặc vượt giới hạn | Sửa nội dung/độ dài đầu vào |
| `AI_OUTPUT_INVALID` | Model output không đáp ứng schema hoặc validation | Thử lại với input rõ hơn hoặc gửi yêu cầu khác |
| `AI_PROVIDER_BUSY` | Provider đang bận hoặc rate limited | Thử lại sau thời gian được hướng dẫn |
| `AI_PROVIDER_UNAVAILABLE` | Provider tạm thời không khả dụng | Thử lại sau hoặc dùng tính năng khác |
| `AI_REQUEST_TIMEOUT` | Tác vụ vượt thời gian cho phép | Rút gọn yêu cầu hoặc kiểm tra trạng thái operation |
| `AI_QUOTA_EXCEEDED` | User/tenant đã hết quota | Kiểm tra gói sử dụng hoặc thời điểm reset |
| `AI_CONTENT_REJECTED` | Nội dung không được policy chấp nhận | Điều chỉnh nội dung theo quy định |
| `AI_FEATURE_UNAVAILABLE` | Tính năng/model capability hiện không sẵn sàng | Chọn tác vụ khác hoặc thử lại sau |
| `AI_INTERNAL_ERROR` | Lỗi nội bộ không phân loại được | Liên hệ hỗ trợ với correlation ID |

Mã lỗi cần được version hóa và ghi trong tài liệu API. Không tái sử dụng một mã cũ cho ý nghĩa khác vì client có thể dựa vào mã để hiển thị hướng dẫn hoặc quyết định retry.

### Mã lỗi và HTTP status có vai trò khác nhau

HTTP status mô tả kết quả ở tầng giao thức; `code` mô tả lỗi cụ thể của ứng dụng. Một số mapping thường dùng:

| HTTP status | Trường hợp thường gặp |
|---|---|
| `400 Bad Request` | Request body sai định dạng hoặc tham số không hợp lệ |
| `401 Unauthorized` | Thiếu hoặc không hợp lệ thông tin xác thực của người gọi API |
| `403 Forbidden` | Người gọi không có quyền sử dụng tính năng/tài nguyên |
| `404 Not Found` | Resource/operation không tồn tại hoặc không được phép tiết lộ |
| `409 Conflict` | Trạng thái operation không cho phép thao tác hiện tại |
| `413 Content Too Large` | Input/media vượt giới hạn kích thước |
| `422 Unprocessable Content` | Cấu trúc hợp lệ nhưng không đáp ứng quy tắc nghiệp vụ, nếu API dùng status này |
| `429 Too Many Requests` | Rate limit hoặc quota của người gọi bị vượt |
| `502 Bad Gateway` | Ứng dụng nhận phản hồi upstream không hợp lệ hoặc lỗi gateway phù hợp |
| `503 Service Unavailable` | Tính năng/provider tạm thời không khả dụng |
| `504 Gateway Timeout` | Upstream không phản hồi trong thời hạn gateway |
| `500 Internal Server Error` | Lỗi nội bộ không dự kiến |

Không ánh xạ mọi lỗi provider thành cùng một status mà bỏ qua ngữ nghĩa. Ví dụ, provider 429 có thể có nghĩa quota upstream của ứng dụng đã hết, không phải quota của end user; khi đó response client cần thể hiện dịch vụ tạm thời bận và không khẳng định người dùng đã vượt quota cá nhân.

## 3. Viết thông báo lỗi có thể hành động

Thông báo hữu ích trả lời ba câu hỏi:

1. Điều gì đã xảy ra ở mức người dùng có thể hiểu?
2. Người dùng có thể làm gì tiếp theo?
3. Nếu cần hỗ trợ, họ cung cấp mã tham chiếu nào?

### Ví dụ thông báo tốt

| Tình huống | Thông báo phù hợp |
|---|---|
| Input quá dài | “Nội dung vượt giới hạn cho phép. Hãy rút ngắn văn bản hoặc chia thành các phần nhỏ hơn.” |
| File không hỗ trợ | “Định dạng tệp này chưa được hỗ trợ. Hãy tải lên PDF hoặc văn bản.” |
| Provider bận | “Dịch vụ AI đang bận. Vui lòng thử lại sau ít phút.” |
| Timeout | “Yêu cầu mất quá nhiều thời gian và chưa có kết quả. Hãy kiểm tra trạng thái tác vụ trước khi gửi lại.” |
| Output không hợp lệ | “Chưa thể tạo kết quả theo định dạng yêu cầu. Hãy thử diễn đạt lại hoặc gửi yêu cầu khác.” |
| Hết quota | “Bạn đã sử dụng hết hạn mức AI của kỳ hiện tại. Hãy kiểm tra hạn mức hoặc thời điểm làm mới.” |
| Lỗi không xác định | “Không thể hoàn tất yêu cầu lúc này. Hãy liên hệ hỗ trợ và cung cấp mã tham chiếu.” |

### Những thông báo nên tránh

- “OpenAI error 429: insufficient_quota for org ...” — tiết lộ chi tiết provider/account và gây nhầm lẫn về quota của ai.
- “NullPointerException at AiService.java:87” — lộ chi tiết triển khai, không hướng dẫn người dùng.
- “Invalid API key sk-...” — có thể làm lộ credential.
- “Prompt rejected: [toàn bộ prompt]” — lặp lại nội dung người dùng có thể nhạy cảm.
- “Something went wrong” — không có bước tiếp theo hoặc mã tham chiếu.

Thông báo không cần nói dối hoặc che giấu trạng thái. Hãy mô tả đúng ở mức phù hợp, ví dụ “dịch vụ tạm thời không khả dụng” thay vì khẳng định “bạn đã gửi sai yêu cầu” khi lỗi đến từ provider.

### Không khuyến khích retry một cách máy móc

Chỉ hiển thị `retryable: true` khi retry có ý nghĩa và an toàn theo policy. Với lỗi validation, authentication, moderation refusal hoặc output contract sai do input, gửi lại nguyên request thường không giúp ích. Với timeout, kết quả phía provider có thể chưa rõ; client nên kiểm tra operation status hoặc dùng idempotency key trước khi gửi lại.

## 4. Chuẩn hóa response bằng `ProblemDetail`

Spring Framework hỗ trợ `ProblemDetail` để biểu diễn lỗi HTTP theo định dạng Problem Details. Ứng dụng có thể dùng `@RestControllerAdvice` để ánh xạ exception sang response thống nhất.

Ví dụ một factory tạo problem response:

```java
public record ApiError(
    String code,
    String message,
    String correlationId,
    boolean retryable
) {}

@Component
public class ApiProblemFactory {

    public ProblemDetail create(
            HttpStatusCode status,
            ApiError error) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            status,
            error.message()
        );
        problem.setTitle("AI request error");
        problem.setProperty("code", error.code());
        problem.setProperty("correlationId", error.correlationId());
        problem.setProperty("retryable", error.retryable());
        return problem;
    }
}
```

Các property mở rộng như `code`, `correlationId` và `retryable` thuộc hợp đồng API của ứng dụng. Không đưa exception object, provider response body hoặc prompt vào `ProblemDetail`.

### Xử lý lỗi tập trung

```java
@RestControllerAdvice
public class AiExceptionHandler {
    private static final Logger log =
        LoggerFactory.getLogger(AiExceptionHandler.class);

    private final ApiProblemFactory problemFactory;
    private final CorrelationIdProvider correlationIds;

    public AiExceptionHandler(
            ApiProblemFactory problemFactory,
            CorrelationIdProvider correlationIds) {
        this.problemFactory = problemFactory;
        this.correlationIds = correlationIds;
    }

    @ExceptionHandler(AiQuotaExceededException.class)
    public ResponseEntity<ProblemDetail> handleQuota(
            AiQuotaExceededException error) {
        String id = correlationIds.current();
        ApiError apiError = new ApiError(
            "AI_QUOTA_EXCEEDED",
            "Bạn đã sử dụng hết hạn mức AI của kỳ hiện tại.",
            id,
            false
        );
        return ResponseEntity.status(HttpStatus.TOO_MANY_REQUESTS)
            .body(problemFactory.create(HttpStatus.TOO_MANY_REQUESTS, apiError));
    }

    @ExceptionHandler(AiProviderUnavailableException.class)
    public ResponseEntity<ProblemDetail> handleProviderUnavailable(
            AiProviderUnavailableException error) {
        String id = correlationIds.current();
        log.warn("ai.request.failed correlationId={} errorType={}",
            id, error.getClass().getSimpleName());

        ApiError apiError = new ApiError(
            "AI_PROVIDER_UNAVAILABLE",
            "Dịch vụ AI tạm thời không khả dụng. Vui lòng thử lại sau.",
            id,
            true
        );
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
            .body(problemFactory.create(HttpStatus.SERVICE_UNAVAILABLE, apiError));
    }

    @ExceptionHandler(Exception.class)
    public ResponseEntity<ProblemDetail> handleUnexpected(Exception error) {
        String id = correlationIds.current();
        log.error("ai.request.unexpected correlationId={} errorType={}",
            id, error.getClass().getSimpleName());

        ApiError apiError = new ApiError(
            "AI_INTERNAL_ERROR",
            "Không thể hoàn tất yêu cầu lúc này. Hãy liên hệ hỗ trợ và cung cấp mã tham chiếu.",
            id,
            false
        );
        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body(problemFactory.create(HttpStatus.INTERNAL_SERVER_ERROR, apiError));
    }
}
```

Đây là ví dụ khung; các exception ứng dụng, `CorrelationIdProvider` và constructor cần được định nghĩa trong dự án. Trong handler tổng quát, code mẫu chỉ ghi exception class, không truyền throwable vào logger vì cause/message có thể chứa dữ liệu nhạy cảm. Nếu cần stack trace để điều tra, dùng kênh nội bộ được bảo vệ và redaction đã kiểm thử. Không để handler tổng quát nuốt các lỗi framework cần được xử lý theo hợp đồng riêng.

### Không trả `error.getMessage()` trực tiếp

Đoạn sau không an toàn:

```java
// Không nên
return ResponseEntity.internalServerError()
    .body(Map.of("message", error.getMessage()));
```

Message có thể chứa endpoint, header, input fragment hoặc response body. Hãy ánh xạ exception sang message do ứng dụng định nghĩa, như trong `ApiProblemFactory`.

## 5. Phân loại lỗi Spring AI và provider

Lỗi từ Spring AI/provider adapter nên được phân loại thành nhóm nội bộ trước khi tạo response.

| Nhóm lỗi | Ví dụ nguyên nhân | Mã lỗi/API behavior gợi ý |
|---|---|---|
| Input validation | Prompt rỗng, media quá lớn, vượt context budget | `AI_INVALID_INPUT`, 400/413 |
| Authentication upstream | API key của ứng dụng sai/hết hạn | `AI_PROVIDER_UNAVAILABLE` hoặc mã cấu hình nội bộ; 503/500 tùy semantics |
| Permission/configuration | Model deployment không được cấp quyền hoặc không tồn tại | `AI_FEATURE_UNAVAILABLE`, 503; cảnh báo vận hành |
| Rate limit upstream | Provider 429 | `AI_PROVIDER_BUSY`, 503 hoặc 429 theo hợp đồng API |
| Provider server error | 5xx/upstream unavailable | `AI_PROVIDER_UNAVAILABLE`, 503/502 |
| Timeout | Provider không trả kết quả trong deadline | `AI_REQUEST_TIMEOUT`, 504 hoặc status API đã quy định |
| Output conversion | JSON/structured output không parse được | `AI_OUTPUT_INVALID`, 502/422 tùy lỗi thuộc upstream hay nghiệp vụ |
| Content refusal | Model từ chối theo safety policy | Trả trạng thái từ chối theo contract, không giả làm lỗi hạ tầng |
| Internal bug | Null state, invariant violation | `AI_INTERNAL_ERROR`, 500 |

Mapping chính xác phụ thuộc provider và loại endpoint. Không dùng một `catch (Exception)` duy nhất để trả 503 cho mọi lỗi: input sai, quyền bị từ chối, model refusal và provider outage cần hành vi khác nhau.

### Không tiết lộ lỗi cấu hình nội bộ cho người dùng

API key của server sai là lỗi vận hành, không phải lỗi xác thực của người dùng API. Không trả 401 cho client nếu client đã đăng nhập hợp lệ nhưng credential upstream của ứng dụng bị lỗi. Ghi error category nội bộ, cảnh báo người vận hành và trả thông báo dịch vụ không khả dụng phù hợp.

## 6. Correlation ID để hỗ trợ điều tra

Correlation ID giúp người dùng gửi một mã tham chiếu mà support có thể dùng để tìm sự kiện nội bộ. ID nên được tạo hoặc xác thực ở backend, không dùng raw input tùy ý làm ID nội bộ.

Một response lỗi có thể gồm:

```json
{
  "type": "about:blank",
  "title": "AI service unavailable",
  "status": 503,
  "detail": "Dịch vụ AI tạm thời không khả dụng. Vui lòng thử lại sau.",
  "code": "AI_PROVIDER_UNAVAILABLE",
  "correlationId": "op-7f31",
  "retryable": true
}
```

Client có thể hiển thị correlation ID trong phần chi tiết lỗi hoặc gửi kèm khi liên hệ hỗ trợ. Log nội bộ dùng cùng ID để liên kết request, provider attempt và các bước workflow.

### Không biến correlation ID thành quyền truy cập

Correlation ID chỉ là mã tham chiếu, không phải bearer token và không được dùng để cho phép người gọi đọc log hoặc truy cập operation của người khác. Endpoint tra cứu trạng thái operation vẫn phải kiểm tra quyền của caller và tenant.

## 7. Che thông tin nhạy cảm trong response

Thiết kế response theo nguyên tắc allowlist: chỉ thêm các trường đã xác định là an toàn. Đừng sao chép nguyên provider error object rồi cố gắng xóa vài field nguy hiểm bằng blacklist.

### Dữ liệu không nên xuất hiện trong error response

- API key, bearer token, refresh token, cookie và Authorization header.
- Prompt, system instruction, conversation history và model completion thô.
- Retrieved documents, private source text và tool arguments.
- PII như email, số điện thoại, địa chỉ, mã khách hàng hoặc thông tin tài khoản nếu không cần cho thông báo.
- Internal hostname, IP, filesystem path, class name và stack trace.
- Provider request/response body thô.
- URL có query parameter hoặc signed URL chứa token.
- Secret trong environment/configuration.

### Thông tin có thể trả nếu được kiểm soát

- Mã lỗi ứng dụng ổn định.
- Thông báo thân thiện, không chứa dữ liệu nguồn.
- HTTP status.
- Correlation ID do backend tạo.
- `retryable` hoặc `retryAfterSeconds` nếu policy xác định được.
- Field validation đã được chuẩn hóa, không echo nguyên input nhạy cảm.

### Không echo input trong validation error

Thay vì trả:

```json
{
  "field": "prompt",
  "rejectedValue": "Nội dung riêng tư của người dùng ..."
}
```

Hãy trả:

```json
{
  "code": "AI_INVALID_INPUT",
  "message": "Nội dung vượt giới hạn cho phép.",
  "field": "prompt",
  "constraint": "MAX_LENGTH"
}
```

Chỉ trả tên field và loại constraint khi không tiết lộ cấu trúc nội bộ hoặc dữ liệu người dùng. Không đưa `rejectedValue` vào response.

## 8. Che thông tin nhạy cảm trong log

Log nội bộ có thể chi tiết hơn response, nhưng vẫn phải áp dụng data minimization. Đừng giả định “log nội bộ” đồng nghĩa an toàn tuyệt đối: log thường được chuyển qua agent, collector, dashboard, archive và hệ thống cảnh báo.

### Log metadata thay vì payload

Thay vì ghi:

```java
// Không nên
log.error("Provider request failed: prompt={}, response={}",
    promptText, providerResponse);
```

Ghi:

```java
log.warn(
    "ai.provider.failed correlationId={} providerProfile={} attempt={} errorType={}",
    correlationId,
    providerProfile,
    attempt,
    errorCategory
);
```

Nếu cần debug payload, dùng dữ liệu tổng hợp trong môi trường test hoặc một cơ chế capture riêng đã được phê duyệt, có redaction, access control và retention ngắn. Không bật dump payload toàn cục trong production.

### Redaction theo loại dữ liệu

Một số trường cần xử lý đặc biệt:

| Dữ liệu | Cách xử lý |
|---|---|
| API key/token | Không log; nếu vô tình lộ, thu hồi/rotate ngay |
| Email/phone | Loại bỏ hoặc mask theo policy |
| Account/customer ID | Dùng surrogate/pseudonymous ID khi cần liên kết |
| Prompt/response | Không log mặc định; chỉ capture có mục đích và quyền |
| URL | Loại query string và credential; cân nhắc chỉ log host/path đã allowlist |
| Provider request ID | Chỉ lưu nếu không chứa secret và được phép dùng cho support |
| Exception message | Chuẩn hóa thành error category; không ghi raw message mặc định |

Masking không tự động làm dữ liệu vô danh. Ví dụ email chỉ che một phần vẫn có thể nhận diện được người dùng trong tập dữ liệu nhỏ.

## 9. Thiết kế error message cho các luồng AI cụ thể

### Structured output không hợp lệ

Nếu model trả JSON sai schema, không gửi parser exception hoặc response text thô cho client. Có thể trả:

```json
{
  "code": "AI_OUTPUT_INVALID",
  "message": "Chưa thể tạo kết quả theo định dạng yêu cầu. Hãy thử lại với yêu cầu rõ ràng hơn.",
  "correlationId": "op-7f31",
  "retryable": false
}
```

Log nội bộ có thể ghi schema version, model profile, lỗi validation category và attempt. Không log toàn bộ completion nếu chưa được phép.

### RAG không tìm thấy tài liệu

Không phải lúc nào retrieval rỗng cũng là lỗi hệ thống. Có thể trả kết quả nghiệp vụ bình thường như “Không tìm thấy tài liệu phù hợp trong nguồn dữ liệu bạn được phép truy cập”. Tránh tiết lộ rằng tài liệu tồn tại ở tenant khác hoặc tiết lộ tên file riêng tư.

### Moderation từ chối nội dung

Thông báo nên nêu nội dung không thể xử lý theo policy và hướng dẫn người dùng điều chỉnh. Không trả raw category detail nếu nó có thể tiết lộ policy nội bộ hoặc suy diễn thông tin nhạy cảm. Phân biệt refusal hợp lệ với moderation provider unavailable.

### Tool call thất bại

Nếu model đề xuất tool nhưng backend không cho phép, trả thông báo theo quyền nghiệp vụ, không lộ tên tool nội bộ hoặc arguments. Nếu external tool timeout, trả trạng thái chưa hoàn tất và operation reference nếu có; tránh tuyên bố hành động đã thất bại hoàn toàn khi trạng thái phía hệ thống ngoài chưa rõ.

### Streaming bị lỗi giữa chừng

Nếu stream đã gửi một phần nội dung rồi provider lỗi, protocol của ứng dụng cần phát một error event có mã ổn định và correlation ID. Không gửi stack trace hoặc provider body trong SSE. Client cần biết stream kết thúc do lỗi/cancel, không nên ghép phần output lỗi với generation mới mà không đánh dấu ranh giới.

## 10. Hướng dẫn retry và `Retry-After` trong error response

Nếu request có thể retry, response có thể thêm `retryable` và `retryAfterSeconds`. Chỉ gửi thời gian retry khi backend có cơ sở từ provider `Retry-After` hoặc policy backoff đã tính; không đưa raw header hoặc provider message.

Ví dụ:

```json
{
  "code": "AI_PROVIDER_BUSY",
  "message": "Dịch vụ AI đang bận. Vui lòng thử lại sau.",
  "correlationId": "op-7f31",
  "retryable": true,
  "retryAfterSeconds": 12
}
```

Không khuyến khích client retry vô hạn. Có thể dùng HTTP `Retry-After` header nếu phù hợp với hợp đồng API, đồng thời giữ số lần retry và deadline tổng ở backend. Với timeout có kết quả không rõ, client nên kiểm tra operation status hoặc dùng idempotency key trước khi gửi lại.

## 11. Ngăn rò rỉ qua exception chain và framework

Ngay cả khi controller trả message an toàn, dữ liệu vẫn có thể lộ ở nơi khác:

- Default error handler của framework trả exception detail trong môi trường cấu hình sai.
- Validation framework echo `rejectedValue`.
- Logback ghi toàn bộ throwable/cause message.
- HTTP client wire logging in request/response headers.
- APM agent capture body hoặc exception attributes.
- Error tracking SDK gửi local variables hoặc request payload.
- Test report ghi assertion expected/actual chứa prompt.

Hãy kiểm tra toàn bộ đường đi của exception và cấu hình logging/APM. Trong production, tắt hiển thị stack trace/message nội bộ cho client; bật cấu hình chi tiết chỉ trong môi trường phát triển có dữ liệu giả.

### Error tracking có kiểm soát

Nếu dùng hệ thống error tracking, cấu hình:

- Scrub Authorization, cookie, API key và signed URL.
- Không capture prompt/completion hoặc request body mặc định.
- Giới hạn breadcrumb và local variable capture.
- Dùng allowlist cho metadata cần chẩn đoán.
- Giới hạn quyền truy cập, retention và export.
- Kiểm thử payload thực tế được gửi tới hệ thống tracking.

## 12. Correlation giữa response, log và trace

Một response lỗi an toàn vẫn cần đủ khả năng điều tra. Correlation ID nên xuất hiện trong:

- Error response body hoặc response header.
- Application log event.
- Provider attempt log đã lọc.
- Distributed trace nếu hệ thống tracing được bật.
- Operation record nếu workflow chạy nền.

Không nhất thiết dùng cùng một field name trong mọi hệ thống, nhưng cần mapping rõ. Correlation ID không được dùng làm metric label có cardinality cao.

Ví dụ log nội bộ:

```text
WARN ai.provider.failed correlationId=op-7f31 providerProfile=chat-primary attempt=2 errorType=RATE_LIMITED status=429
ERROR ai.request.failed correlationId=op-7f31 errorCode=AI_PROVIDER_BUSY outcome=failed
```

Log cho biết provider bị rate limit và request cuối cùng thất bại. Người dùng chỉ thấy mã lỗi, thông báo và correlation ID.

## 13. Kiểm thử error response và redaction

Thiết kế thông báo lỗi và che dữ liệu phải được kiểm thử tự động. Không chỉ kiểm tra HTTP status; hãy kiểm tra toàn bộ response body và log capture.

### Kiểm thử mapping exception

- Input validation trả đúng status và `AI_INVALID_INPUT`.
- Provider 429 ánh xạ đúng mã lỗi theo contract.
- Provider 5xx/timeout trả message an toàn.
- Authentication upstream không bị trả nhầm thành 401 của người dùng.
- Moderation refusal được phân biệt với provider outage.
- Structured output parse error không làm lộ raw completion.
- Unexpected exception trả `AI_INTERNAL_ERROR` và correlation ID.

### Kiểm thử không rò rỉ dữ liệu

Dùng dữ liệu sentinel tổng hợp như:

```text
TEST_API_KEY_DO_NOT_LEAK
TEST_EMAIL_PRIVATE@example.invalid
TEST_PROMPT_PRIVATE_CONTENT
TEST_SIGNED_URL_TOKEN
```

Đưa sentinel vào exception message, prompt fixture và provider stub response. Sau đó xác nhận:

- Response body không chứa sentinel.
- Response header không chứa credential.
- Log capture không chứa raw secret/prompt/PII.
- Test report không echo giá trị nhạy cảm.
- Correlation ID vẫn có mặt để hỗ trợ điều tra.

Không dùng secret thật làm sentinel. Test nên kiểm tra cả log message lẫn throwable/cause nếu logger hoặc appender lưu stack trace.

### Ví dụ kiểm thử controller advice

```java
@WebMvcTest(AiExceptionHandler.class)
class AiExceptionHandlerTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void providerFailureReturnsSafeProblem() throws Exception {
        // Arrange một endpoint test ném AiProviderUnavailableException.
        // Act gọi endpoint và kiểm tra status/body.
        mockMvc.perform(get("/test/provider-error"))
            .andExpect(status().isServiceUnavailable())
            .andExpect(jsonPath("$.code")
                .value("AI_PROVIDER_UNAVAILABLE"))
            .andExpect(jsonPath("$.correlationId").exists())
            .andExpect(jsonPath("$.detail")
                .value("Dịch vụ AI tạm thời không khả dụng. Vui lòng thử lại sau."))
            .andExpect(content().string(not(containsString("TEST_API_KEY_DO_NOT_LEAK"))));
    }
}
```

Đây là skeleton test; cần cung cấp endpoint fixture, mock `CorrelationIdProvider` và import matcher phù hợp. Nếu `ProblemDetail` serialize field mở rộng theo cấu hình Jackson, điều chỉnh JSON path theo response thực tế.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách điều chỉnh |
|---|---|---|
| Trả `exception.getMessage()` cho client | Lộ provider detail, URL, prompt hoặc secret | Ánh xạ sang mã và message ứng dụng |
| Trả stack trace trong response | Lộ cấu trúc code và thông tin nội bộ | Chỉ trả error code, safe detail và correlation ID |
| Dùng cùng một mã cho mọi lỗi | Client không biết sửa input hay thử lại | Mã lỗi ổn định theo nhóm nguyên nhân |
| Gọi lỗi upstream là lỗi xác thực user | Người dùng nhận hướng dẫn sai | Phân biệt credential của caller và credential provider |
| Echo rejected input | Lộ prompt/PII trong response | Chỉ trả field và constraint đã chuẩn hóa |
| Log toàn bộ provider response | Rò dữ liệu qua log collector | Log metadata và error category |
| Dùng blacklist redaction | Bỏ sót field nhạy cảm mới | Response/log theo allowlist |
| Hiển thị `retryable=true` cho mọi lỗi | Client retry vô ích hoặc lặp side effect | Chỉ đánh dấu khi retry an toàn và có ý nghĩa |
| Dùng correlation ID như token truy cập | Tạo lỗ hổng IDOR | Luôn kiểm tra authorization độc lập |
| Coi moderation refusal là provider failure | Retry/fallback sai policy | Tách policy outcome khỏi hạ tầng failure |

## 15. Quy trình triển khai error handling an toàn

Khi xây dựng error handling cho một tính năng Spring AI, có thể làm theo thứ tự:

1. Liệt kê lỗi có thể xuất hiện ở input, model, provider, RAG, moderation, tool và workflow.
2. Tạo error taxonomy và mã lỗi ứng dụng ổn định.
3. Quy định HTTP status, message, retryability và hành động client cho từng mã.
4. Tạo exception ứng dụng để tách business error khỏi provider exception.
5. Dùng `@RestControllerAdvice`/`ProblemDetail` để chuẩn hóa response.
6. Tạo correlation ID ở backend và liên kết với log/trace/operation.
7. Chỉ serialize field được allowlist; không trả exception, prompt hoặc provider body.
8. Redact log, APM và error tracking; giới hạn retention và quyền truy cập.
9. Phân biệt refusal, validation, quota, timeout, provider outage và internal bug.
10. Xác định retryability và `Retry-After` theo policy, không dựa vào message tự do.
11. Kiểm thử response, header, log, trace và test report bằng sentinel data.
12. Rà soát hợp đồng lỗi khi đổi provider, model profile hoặc API version.

## Kết luận

Thông báo lỗi tốt giúp người dùng hiểu trạng thái và bước tiếp theo, đồng thời cho đội vận hành một mã tham chiếu để điều tra. Trong Spring AI, hãy ánh xạ lỗi từ `ChatClient`, `ChatModel` và provider sang error code do ứng dụng quản lý; dùng HTTP status đúng ngữ nghĩa; chuẩn hóa response bằng `ProblemDetail` hoặc hợp đồng API tương đương; và tạo correlation ID để liên kết response với log/trace.

Che dữ liệu theo allowlist và data minimization: không trả hoặc log API key, raw prompt, completion, PII, provider body hay stack trace. Phân biệt lỗi đầu vào, quota, provider outage, model refusal và lỗi nội bộ để đưa ra hướng dẫn phù hợp. Cuối cùng, kiểm thử cả response lẫn log bằng dữ liệu sentinel để bảo đảm thông tin nhạy cảm không thoát ra ngoài khi hệ thống gặp lỗi.
