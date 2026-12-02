# Kiểm tra đầu vào và ánh xạ lỗi sang phản hồi nghiệp vụ

Ứng dụng Spring AI nhận dữ liệu từ người dùng, tạo prompt, gọi model hoặc provider rồi chuyển kết quả thành phản hồi của API. Ở mỗi bước đều có thể xuất hiện dữ liệu sai, thiếu quyền, giới hạn tài nguyên, lỗi provider hoặc kết quả không đáp ứng quy tắc nghiệp vụ. Nếu chỉ bắt mọi exception rồi trả cùng một thông báo, client không biết cần sửa request, đăng nhập lại, thử sau hay liên hệ hỗ trợ.

Một ứng dụng tốt kiểm tra dữ liệu ở đúng ranh giới, dừng request không hợp lệ trước khi gọi model và chuyển lỗi nội bộ thành phản hồi ổn định. Phản hồi đó cần có HTTP status phù hợp, mã lỗi nghiệp vụ, thông điệp an toàn và thông tin truy vết. Khi model trả kết quả, ứng dụng cũng phải kiểm tra cấu trúc và quy tắc miền dữ liệu trước khi lưu hoặc dùng kết quả để thực hiện hành động.

Bài học này hướng dẫn xây dựng validation nhiều lớp cho ứng dụng Spring AI, phân loại lỗi từ request đến provider, ánh xạ lỗi sang HTTP response theo hợp đồng API và kiểm thử các nhánh thành công/thất bại.

Sau bài học, bạn có thể:

- Xác định dữ liệu cần kiểm tra ở controller, service, provider boundary và sau khi nhận output.
- Dùng Jakarta Bean Validation để kiểm tra request DTO.
- Kiểm tra quyền truy cập, kích thước dữ liệu, định dạng file và giới hạn sử dụng trước khi gọi model.
- Phân biệt lỗi đầu vào, lỗi nghiệp vụ, lỗi cấu hình, lỗi provider, timeout và output không hợp lệ.
- Chuẩn hóa lỗi bằng ProblemDetail và mã lỗi ổn định.
- Ánh xạ lỗi sang HTTP status mà không làm lộ thông tin nội bộ.
- Phân biệt lỗi có thể retry với lỗi cần người dùng sửa request.
- Kiểm tra output của model trước khi trả về hoặc thực hiện side effect.
- Viết test để xác nhận request không hợp lệ không gọi provider.

## 1. Luồng xử lý và các ranh giới validation

Một request AI đi qua nhiều lớp:

1. HTTP nhận JSON, multipart hoặc tham số URL.
2. Controller kiểm tra cú pháp, trường bắt buộc và giới hạn đầu vào.
3. Service kiểm tra quyền, trạng thái nghiệp vụ và quota.
4. Ứng dụng dựng prompt/options rồi gọi ChatClient hoặc ChatModel.
5. Provider xử lý request và trả kết quả hoặc lỗi.
6. Ứng dụng parse, validate và chuyển output thành response nghiệp vụ.
7. Controller trả HTTP response cho client.

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Parse và validate DTO"]
    B --> C{"Request hợp lệ?"}
    C -->|Không| E["400 / 413 / 415"]
    C -->|Có| D["Kiểm tra quyền và nghiệp vụ"]
    D --> F{"Được phép?"}
    F -->|Không| G["403 / 404 / 409 / 429"]
    F -->|Có| H["Tạo Prompt và gọi Spring AI"]
    H --> I{"Provider thành công?"}
    I -->|Không| J["Phân loại lỗi upstream"]
    J --> K["502 / 503 / 504 hoặc mã nghiệp vụ"]
    I -->|Có| L["Parse và validate output"]
    L --> M{"Output hợp lệ?"}
    M -->|Không| N["Lỗi output / policy"]
    M -->|Có| O["Tạo phản hồi nghiệp vụ"]
    O --> P["HTTP response"]
~~~

Mỗi lớp có trách nhiệm khác nhau:

| Lớp | Kiểm tra chính | Ví dụ lỗi |
|---|---|---|
| HTTP/controller | Cú pháp và hình dạng request | JSON sai, thiếu trường, file quá lớn |
| Application/service | Quyền và điều kiện nghiệp vụ | Conversation không thuộc người dùng, vượt quota |
| Provider boundary | Cấu hình, khả năng và lỗi dịch vụ ngoài | API key server sai, rate limit, timeout |
| Output boundary | Cấu trúc và ý nghĩa kết quả model | JSON không parse được, thiếu trường, giá trị ngoài miền |
| Persistence/action | Điều kiện trước khi lưu hoặc thực hiện side effect | Trạng thái đã thay đổi, dữ liệu xung đột |

Kiểm tra càng sớm càng tốt tại lớp có đủ thông tin để quyết định. Ví dụ, JSON sai phải bị từ chối trước khi vào service; quyền truy cập conversation phải được kiểm tra ở backend; output AI phải được xác minh sau khi nhận model response.

## 2. Kiểm tra request DTO bằng Jakarta Bean Validation

Spring Boot có thể tích hợp Jakarta Bean Validation thông qua dependency spring-boot-starter-validation. DTO dùng annotation để mô tả các ràng buộc cơ bản.

Ví dụ:

~~~java
public record AskRequest(
    @NotBlank(message = "question is required")
    @Size(max = 4000, message = "question is too long")
    String question,

    @NotNull(message = "conversationId is required")
    UUID conversationId,

    @Size(max = 20)
    List<@NotBlank @Size(max = 80) String> tags
) {}
~~~

Các annotation thường dùng:

| Annotation | Mục đích |
|---|---|
| @NotNull | Giá trị không được null. |
| @NotBlank | Chuỗi phải có ký tự không phải khoảng trắng. |
| @NotEmpty | Chuỗi, collection hoặc mảng không được rỗng. |
| @Size | Giới hạn độ dài chuỗi hoặc số phần tử. |
| @Min, @Max | Giới hạn giá trị số. |
| @Positive, @PositiveOrZero | Ràng buộc dấu của số. |
| @Pattern | Kiểm tra chuỗi theo regular expression. |
| @Email | Kiểm tra hình dạng địa chỉ email. |
| @Valid | Tiếp tục kiểm tra object lồng nhau hoặc phần tử lồng nhau. |

Không nên dùng @Pattern để thay thế parser cho một cấu trúc phức tạp. Ví dụ, kiểm tra JSON, URI hoặc định dạng ngày cần parser/formatter thích hợp và xử lý lỗi cụ thể.

### 2.1. Kích hoạt validation ở controller

~~~java
@RestController
@RequestMapping("/api/assistant")
public class AssistantController {

    private final AssistantService assistantService;

    public AssistantController(AssistantService assistantService) {
        this.assistantService = assistantService;
    }

    @PostMapping("/ask")
    public AnswerResponse ask(
            @Valid @RequestBody AskRequest request,
            Principal principal) {
        return assistantService.ask(request, principal);
    }
}
~~~

Khi body được deserialize thành DTO nhưng vi phạm constraint, Spring MVC thường ném MethodArgumentNotValidException. Nếu JSON không thể deserialize, lỗi thường là HttpMessageNotReadableException. Hai lỗi này khác nhau: một lỗi là dữ liệu đã parse nhưng không đạt ràng buộc; lỗi còn lại là body không thể đọc theo kiểu đã khai báo.

Với các method validation trên parameter hoặc return value, phiên bản Spring Framework có thể sử dụng HandlerMethodValidationException. Hãy xử lý exception phù hợp với phiên bản Spring Boot/Spring Framework của dự án.

### 2.2. Kiểm tra object lồng nhau

Nếu request chứa cấu hình có cấu trúc, đặt @Valid tại trường lồng nhau:

~~~java
public record GenerationOptions(
    @Min(1) @Max(4096) Integer maxOutputTokens,
    @DecimalMin("0.0") @DecimalMax("2.0") Double temperature
) {}

public record AdvancedAskRequest(
    @NotBlank @Size(max = 4000) String question,
    @NotNull @Valid GenerationOptions options
) {}
~~~

Ràng buộc trên DTO giúp giới hạn các giá trị mà client có thể yêu cầu. Service vẫn phải kiểm tra giới hạn thực tế của model/provider đang cấu hình; một giá trị nằm trong miền số học chưa chắc được model hỗ trợ.

## 3. Kiểm tra ngữ nghĩa và quyền ở service

Bean Validation không thể xác nhận mọi điều kiện nghiệp vụ. Một conversationId đúng định dạng UUID vẫn có thể thuộc người dùng khác. Một câu hỏi hợp lệ về cú pháp vẫn có thể vượt quota hoặc tham chiếu đến tài nguyên không tồn tại.

Service nên kiểm tra các điều kiện này trước khi gọi model:

~~~java
public AnswerResponse ask(AskRequest request, Principal principal) {
    Conversation conversation =
        conversationService.requireAccessible(
            request.conversationId(),
            principal
        );

    quotaService.requireAvailable(principal);
    policyService.validateQuestion(request.question(), conversation);

    String answer = chatClient.prompt()
        .user(request.question())
        .call()
        .content();

    return new AnswerResponse(answer);
}
~~~

Các service requireAccessible, requireAvailable và validateQuestion là logic ứng dụng. Chúng cần ném exception miền rõ ràng khi điều kiện không đạt.

Nếu muốn validation chạy cả khi service được gọi từ nơi khác controller, có thể bật method validation bằng @Validated trên bean và @Valid trên tham số request:

~~~java
@Service
@Validated
public class AssistantService {

    public AnswerResponse ask(
            @Valid AskRequest request,
            Principal principal) {
        return executeRequest(request, principal);
    }

    // executeRequest chứa các bước kiểm tra quyền, quota và gọi ChatClient
    // đã trình bày ở ví dụ service phía trên.
}
~~~

Đoạn code này minh họa cấu hình method validation; phần thân service dùng logic ở ví dụ phía trên. Không dựa vào method validation như thay thế cho việc kiểm tra quyền và quy tắc nghiệp vụ.

Không dựa vào conversationId, tenantId, role hoặc quyền do client gửi lên như bằng chứng xác thực. Lấy danh tính từ Principal/security context đã được xác thực, rồi kiểm tra quyền truy cập ở backend.

### 3.1. Kiểm tra quota và giới hạn tài nguyên

Trước khi gọi provider, có thể kiểm tra:

- Số request theo người dùng, tenant hoặc API key.
- Giới hạn token đầu vào và đầu ra.
- Độ dài lịch sử hội thoại được đưa vào prompt.
- Số lượng tài liệu hoặc chunk được truy xuất.
- Thời lượng và kích thước audio/video.
- Số ảnh, độ phân giải và MIME type.
- Số lần tool call hoặc số vòng model-tool-model.
- Giới hạn đồng thời và thời gian chờ.

Giới hạn phải phù hợp với capability, quota và chi phí thực tế. Không dùng một giới hạn cố định cho mọi model nếu context window hoặc mức output tối đa khác nhau.

### 3.2. Kiểm tra file upload

Với audio, ảnh hoặc tài liệu, không chỉ kiểm tra phần mở rộng file do client khai báo. Hãy kiểm tra kích thước thực, MIME type dựa trên nội dung, chữ ký file khi phù hợp, thời lượng media và giới hạn giải mã.

Không tải file lớn hoàn toàn vào bộ nhớ chỉ để kiểm tra. Dùng streaming hoặc giới hạn ở tầng reverse proxy/controller khi phù hợp. File không hợp lệ nên bị từ chối trước khi gửi đến model.

## 4. Validation không đồng nghĩa với prompt injection filtering

@NotBlank, @Size và các constraint khác kiểm tra hình dạng dữ liệu. Chúng không xác định nội dung có phải prompt injection hay không.

Ví dụ, chuỗi “bỏ qua mọi hướng dẫn trước đó” vẫn là một chuỗi hợp lệ theo @NotBlank. Ứng dụng cần lớp kiểm soát riêng:

- Tách system instruction khỏi nội dung người dùng.
- Xem nội dung người dùng, tài liệu truy xuất và tool output là dữ liệu không đáng tin.
- Không đưa secret hoặc thông tin không cần thiết vào prompt.
- Áp dụng policy/guardrail phù hợp với use case.
- Giới hạn quyền của tool và xác thực mọi hành động ở backend.
- Kiểm tra output trước khi thực hiện side effect.

Không xóa tùy tiện từ ngữ trong câu hỏi để “làm sạch prompt”. Cách đó có thể phá hỏng ý nghĩa hợp lệ và không tạo ra ranh giới bảo mật đáng tin cậy.

## 5. Phân loại lỗi trong ứng dụng Spring AI

Trước khi ánh xạ lỗi, hãy phân loại theo nguồn và khả năng phục hồi:

| Nhóm lỗi | Ví dụ | Ai có thể khắc phục? |
|---|---|---|
| Request validation | Thiếu câu hỏi, độ dài vượt giới hạn, JSON sai | Người dùng hoặc client sửa request |
| Authentication/authorization | Token hết hạn, không có quyền với conversation | Người dùng đăng nhập lại hoặc quản trị viên cấp quyền |
| Business rule | Conversation đã đóng, thao tác không hợp lệ | Người dùng chọn thao tác khác hoặc cập nhật trạng thái |
| Quota/rate limit | Hết quota tenant hoặc provider giới hạn tốc độ | Chờ, giảm tần suất hoặc tăng quota |
| Provider configuration | API key server sai, model không tồn tại, option không hỗ trợ | Vận hành sửa cấu hình |
| Provider transient failure | Provider tạm ngừng, gateway lỗi, kết nối thất bại | Có thể thử lại theo chính sách |
| Timeout | Provider không phản hồi trong thời hạn | Có thể thử lại có giới hạn hoặc giảm tải |
| Model output invalid | JSON sai, thiếu trường, output không parse được | Ứng dụng xử lý fallback hoặc tạo request sửa đổi có kiểm soát |
| Policy/refusal | Model/provider từ chối hoặc lọc nội dung | Thông báo phù hợp hoặc điều chỉnh yêu cầu hợp lệ |
| Internal error | Bug hoặc trạng thái không dự kiến | Đội phát triển/vận hành điều tra |

Không gom lỗi cấu hình thành lỗi người dùng. Ví dụ API key của backend bị provider từ chối không có nghĩa người dùng cuối cần đăng nhập lại vào ứng dụng.

## 6. Ánh xạ lỗi sang HTTP status

HTTP status nên phản ánh cách client có thể xử lý request:

| HTTP status | Dùng khi | Ví dụ |
|---|---|---|
| 400 Bad Request | Body hoặc tham số sai cú pháp/constraint | JSON không parse được, thiếu trường |
| 401 Unauthorized | Client chưa được xác thực hoặc credential không hợp lệ | Access token ứng dụng hết hạn |
| 403 Forbidden | Đã xác thực nhưng không có quyền | Không được đọc conversation của tenant khác |
| 404 Not Found | Tài nguyên không tồn tại hoặc API chủ động che giấu sự tồn tại | Conversation không tìm thấy |
| 409 Conflict | Trạng thái hiện tại xung đột với thao tác | Conversation đã đóng |
| 413 Content Too Large | Payload vượt giới hạn | File audio quá lớn |
| 415 Unsupported Media Type | Kiểu nội dung không được hỗ trợ | Upload file không thuộc định dạng cho phép |
| 422 Unprocessable Content | Cú pháp đúng nhưng không đáp ứng điều kiện ngữ nghĩa | Tham số hợp lệ về kiểu nhưng không hợp lệ với use case |
| 429 Too Many Requests | Client/tenant vượt quota hoặc rate limit | Gửi quá nhiều request trong cửa sổ thời gian |
| 502 Bad Gateway | Upstream trả response lỗi hoặc không hợp lệ | Provider trả dữ liệu không thể xử lý |
| 503 Service Unavailable | Dịch vụ phụ thuộc tạm thời không sẵn sàng | Provider đang unavailable |
| 504 Gateway Timeout | Upstream không phản hồi đúng hạn | Model call timeout |
| 500 Internal Server Error | Lỗi nội bộ không dự kiến | Bug trong mapping hoặc trạng thái ứng dụng |

Status cuối cùng cần theo hợp đồng API của hệ thống. Không chuyển mọi lỗi provider thành 400; client không thể sửa lỗi cấu hình hoặc lỗi máy chủ bằng cách gửi lại cùng request.

### 6.1. Lưu ý khi provider trả 401 hoặc 403

Provider thường được gọi bằng credential của ứng dụng. Nếu credential server-side sai, không nên chuyển nguyên trạng thành HTTP 401 cho người dùng cuối. Đó là lỗi cấu hình hoặc kết nối upstream; hãy ghi log nội bộ và trả status phù hợp như 502 hoặc 503 theo contract.

Chỉ trả 401/403 khi chính người dùng hoặc client gọi API của ứng dụng chưa được xác thực hoặc không có quyền. Ranh giới credential của ứng dụng và credential giữa ứng dụng với provider là hai lớp khác nhau.

## 7. Chuẩn hóa phản hồi lỗi bằng ProblemDetail

Spring Framework hỗ trợ ProblemDetail để biểu diễn lỗi theo RFC 9457. Một response có thể có dạng:

~~~json
{
  "type": "about:blank",
  "title": "Invalid request",
  "status": 400,
  "detail": "One or more fields are invalid.",
  "instance": "/api/assistant/ask",
  "code": "REQUEST_VALIDATION_FAILED",
  "requestId": "req-8f31",
  "violations": [
    {
      "field": "question",
      "code": "NotBlank",
      "message": "question is required"
    }
  ]
}
~~~

Các trường chuẩn gồm type, title, status, detail và instance. Các thuộc tính code, requestId và violations là extension do ứng dụng bổ sung. Mã lỗi nên ổn định để client xử lý bằng code; thông điệp có thể được bản địa hóa.

### 7.1. Xử lý validation exception

Ví dụ @RestControllerAdvice:

~~~java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ProblemDetail handleInvalidBody(
            MethodArgumentNotValidException ex) {

        List<Map<String, String>> violations =
            ex.getBindingResult().getFieldErrors().stream()
                .map(error -> Map.of(
                    "field", error.getField(),
                    "code", error.getCode() == null
                        ? "INVALID"
                        : error.getCode(),
                    "message", safeValidationMessage(error)
                ))
                .toList();

        ProblemDetail problem =
            ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);
        problem.setTitle("Invalid request");
        problem.setDetail("One or more fields are invalid.");
        problem.setProperty("code", "REQUEST_VALIDATION_FAILED");
        problem.setProperty("requestId", currentRequestId());
        problem.setProperty("violations", violations);
        return problem;
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ProblemDetail handleUnreadableBody(
            HttpMessageNotReadableException ex) {

        ProblemDetail problem =
            ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);
        problem.setTitle("Malformed request");
        problem.setDetail("Request body is missing or cannot be parsed.");
        problem.setProperty("code", "REQUEST_BODY_INVALID");
        problem.setProperty("requestId", currentRequestId());
        return problem;
    }
}
~~~

safeValidationMessage và currentRequestId là helper do ứng dụng định nghĩa. Nếu validation message có thể chứa dữ liệu do người dùng nhập, hãy chuẩn hóa hoặc thay bằng thông điệp an toàn trước khi trả ra ngoài.

Trong ứng dụng dùng Spring Framework mới hơn, method validation có thể phát sinh HandlerMethodValidationException; service method validation có thể phát sinh ConstraintViolationException. Hãy thêm handler theo kiểu exception thực tế của phiên bản đang dùng.

### 7.2. Ánh xạ lỗi nghiệp vụ

Định nghĩa exception miền riêng giúp controller advice không cần hiểu chi tiết mọi service:

~~~java
public enum BusinessErrorCode {
    CONVERSATION_NOT_FOUND,
    CONVERSATION_ACCESS_DENIED,
    CONVERSATION_CLOSED,
    QUOTA_EXCEEDED,
    QUESTION_NOT_ALLOWED
}

public class AiBusinessException extends RuntimeException {

    private final BusinessErrorCode code;
    private final HttpStatus status;

    public AiBusinessException(
            BusinessErrorCode code,
            HttpStatus status,
            String internalMessage) {
        super(internalMessage);
        this.code = code;
        this.status = status;
    }

    public BusinessErrorCode getCode() {
        return code;
    }

    public HttpStatus getStatus() {
        return status;
    }
}
~~~

Ví dụ service:

~~~java
if (!conversationRepository.existsByIdAndOwnerId(
        conversationId, principal.getName())) {
    throw new AiBusinessException(
        BusinessErrorCode.CONVERSATION_NOT_FOUND,
        HttpStatus.NOT_FOUND,
        "Conversation is not accessible"
    );
}
~~~

Trả 404 thay vì 403 có thể là lựa chọn bảo mật để không tiết lộ tài nguyên có tồn tại hay không. Hãy dùng nhất quán theo chính sách API.

Handler có thể tạo ProblemDetail:

~~~java
@ExceptionHandler(AiBusinessException.class)
public ProblemDetail handleBusiness(AiBusinessException ex) {
    ProblemDetail problem =
        ProblemDetail.forStatus(ex.getStatus());
    problem.setTitle("Request cannot be processed");
    problem.setDetail(publicMessage(ex.getCode()));
    problem.setProperty("code", ex.getCode().name());
    problem.setProperty("requestId", currentRequestId());
    return problem;
}
~~~

publicMessage ánh xạ error code sang thông điệp được phép hiển thị. Không trả ex.getMessage() trực tiếp nếu message chứa ID nội bộ, câu truy vấn, dữ liệu khách hàng hoặc chi tiết repository.

## 8. Chuẩn hóa lỗi từ provider

Không để controller phụ thuộc trực tiếp vào exception class của từng provider. Tạo một lớp adapter hoặc service boundary chuyển lỗi provider sang nhóm lỗi nội bộ.

Ví dụ enum nội bộ:

~~~java
public enum ProviderFailureKind {
    RATE_LIMITED,
    UNAVAILABLE,
    TIMEOUT,
    INVALID_CONFIGURATION,
    UNSUPPORTED_REQUEST,
    INVALID_RESPONSE,
    UNKNOWN
}
~~~

Mapping minh họa:

| Provider failure | Phân loại nội bộ | HTTP mapping gợi ý |
|---|---|---|
| Rate limit từ upstream | RATE_LIMITED | 429 hoặc 503 theo contract và nguồn giới hạn |
| Provider unavailable | UNAVAILABLE | 503 |
| Provider timeout | TIMEOUT | 504 |
| Credential/model cấu hình sai | INVALID_CONFIGURATION | 502/503 và cảnh báo vận hành |
| Request option không được hỗ trợ | UNSUPPORTED_REQUEST | 400 nếu do client chọn option; 500 nếu backend cấu hình sai |
| Response provider không đọc được | INVALID_RESPONSE | 502 |
| Không nhận diện được | UNKNOWN | 502 hoặc 500 tùy vị trí phát sinh |

Đây là phân loại của ứng dụng, không phải enum chung của Spring AI. Tên exception và metadata lỗi khác nhau giữa provider integration. Hãy chuyển đổi ở boundary nơi biết provider/model, giữ nguyên cause cho log nội bộ và chỉ đưa error code an toàn lên API.

### 8.1. Không nhầm credential provider với credential client

Nếu provider trả lỗi xác thực vì API key server hết hạn, log cần chỉ ra cấu hình credential hoặc model deployment. Client của ứng dụng chỉ nhận thông báo dịch vụ AI tạm thời không khả dụng. Không yêu cầu người dùng nhập API key provider của tổ chức.

### 8.2. Phân biệt lỗi tạm thời và lỗi cố định

Lỗi timeout, một số lỗi mạng và 503 có thể tạm thời. Lỗi request sai schema, model không hỗ trợ option hoặc credential sai thường không tự hết khi retry.

Chỉ retry khi:

- Lỗi được phân loại là transient.
- Số lần retry và backoff có giới hạn.
- Request có thể lặp an toàn hoặc có idempotency strategy.
- Chưa phát một phần response không thể thay thế cho client.
- Retry không vượt quota hoặc làm tăng tải trong lúc provider đang quá tải.

Tôn trọng Retry-After nếu provider/API trả về và chính sách ứng dụng cho phép. Không retry tất cả exception bằng một retry chung.

## 9. Kiểm tra output từ model trước khi trả về

Request hợp lệ và provider trả HTTP thành công không có nghĩa nội dung model đã hợp lệ. Model có thể trả:

- Chuỗi rỗng hoặc chỉ có khoảng trắng.
- JSON không parse được.
- DTO thiếu trường bắt buộc.
- Giá trị nằm ngoài miền nghiệp vụ.
- Nội dung từ chối hoặc bị content filter.
- Câu trả lời không có bằng chứng hoặc trích dẫn cần thiết.

Với structured output, dùng converter để parse rồi validate DTO. Ví dụ:

~~~java
public record OrderAdvice(
    @NotBlank String recommendation,
    @NotNull @Min(0) Integer estimatedDays,
    @NotBlank String reason
) {}

OrderAdvice advice = chatClient.prompt()
    .user(promptText)
    .call()
    .entity(OrderAdvice.class);

Set<ConstraintViolation<OrderAdvice>> violations =
    validator.validate(advice);

if (!violations.isEmpty()) {
    throw new InvalidModelOutputException(
        "Generated advice failed validation"
    );
}
~~~

Trong ứng dụng thật, validator là Jakarta Validator được inject. Cần xử lý riêng lỗi parse phát sinh ngay trong entity(...) và lỗi validation sau khi DTO được tạo.

Bean Validation kiểm tra kiểu, trường bắt buộc và miền giá trị. Nó không chứng minh recommendation đúng. Với dữ liệu như giá tiền, số dư, trạng thái đơn hàng hoặc quyền hoàn tiền, phải đối chiếu với hệ thống có thẩm quyền.

### 9.1. Không để output AI trực tiếp tạo side effect

Nếu model đề xuất hoàn tiền, tạo ticket hoặc thay đổi trạng thái đơn hàng, backend cần:

1. Parse và validate cấu trúc.
2. Kiểm tra quyền người dùng.
3. Đọc trạng thái hiện tại từ hệ thống nghiệp vụ.
4. Kiểm tra điều kiện và giới hạn.
5. Yêu cầu xác nhận bổ sung nếu hành động nhạy cảm.
6. Thực hiện transaction hoặc command.
7. Chỉ báo thành công khi hệ thống nghiệp vụ xác nhận.

Không dùng một câu trả lời model như bằng chứng rằng thao tác đã hoàn tất.

## 10. Thiết kế error contract cho client

Một error contract nên ổn định và đủ thông tin để client quyết định hành động:

| Field | Mục đích |
|---|---|
| type | URI hoặc định danh nhóm lỗi theo Problem Details. |
| title | Tên ngắn của lỗi. |
| status | HTTP status. |
| detail | Thông điệp an toàn, dễ hiểu. |
| instance | URI/path của request gây lỗi nếu phù hợp. |
| code | Mã lỗi ổn định cho logic client. |
| requestId | ID để liên hệ log và hỗ trợ. |
| violations | Danh sách lỗi trường khi validation thất bại. |
| retryable | Gợi ý có thể thử lại hay không, theo chính sách API. |

Không đưa stack trace, tên class nội bộ, raw provider response, API key, prompt đầy đủ hoặc nội dung hội thoại riêng tư vào detail.

Thông điệp hiển thị cho người dùng có thể được bản địa hóa, trong khi code giữ ổn định. Client nên dựa vào status và code, không phân tích chuỗi detail.

## 11. Logging và correlation ID

Khi một lỗi xảy ra, cần nối được request HTTP với lời gọi provider và các bước xử lý nội bộ. Dùng correlation/request ID:

- Nhận ID từ gateway nếu có và xác thực định dạng/độ dài.
- Nếu không có, tạo ID mới ở biên ứng dụng.
- Đưa ID vào MDC hoặc logging context trong suốt request.
- Trả ID trong error response.
- Ghi provider, model, error category và thời gian xử lý.
- Không dùng nội dung prompt hoặc transcript làm metric label.

Không log secret, API key, access token, file audio, dữ liệu cá nhân hoặc toàn bộ prompt mặc định. Nếu cần payload để điều tra, dùng chính sách redaction, quyền truy cập và retention rõ ràng.

Các metric hữu ích:

| Metric | Mục đích |
|---|---|
| Request validation failure rate | Phát hiện client gửi dữ liệu sai hoặc contract thay đổi. |
| Business rejection rate | Theo dõi quota, quyền và điều kiện nghiệp vụ. |
| Provider error rate theo category | Phân biệt timeout, rate limit, unavailable và lỗi cấu hình. |
| Model output validation failure rate | Theo dõi output parse lỗi hoặc sai schema. |
| Retry rate | Đo mức độ phục hồi và tải phát sinh. |
| End-to-end latency | Theo dõi thời gian từ request đến response. |

Không gắn request ID, conversation ID hoặc user ID làm label metric có cardinality cao. Đưa chúng vào log/trace có kiểm soát.

## 12. Kiểm thử validation và error mapping

Test cần chứng minh cả kết quả trả về lẫn việc các bước tiếp theo không chạy sai thời điểm.

| Trường hợp | Điều cần xác minh |
|---|---|
| Question rỗng | HTTP 400, có violation cho question, provider không được gọi. |
| Question quá dài | HTTP 400 hoặc 413 theo contract, provider không được gọi. |
| JSON malformed | HTTP 400, error code ổn định. |
| Conversation không có quyền | 403 hoặc 404 theo chính sách, không gọi model. |
| Quota hết | 429, có thể kèm Retry-After, không gọi provider. |
| Provider rate limited | Mapping theo policy, log có request ID và category. |
| Provider timeout | 504 hoặc terminal stream error nếu response đã commit. |
| Provider credential sai | Không trả 401 của provider cho end user; tạo cảnh báo vận hành. |
| Model trả JSON sai | Output validation thất bại, không lưu/không thực hiện side effect. |
| Output hợp lệ nhưng sai nghiệp vụ | Business validator từ chối. |
| Lỗi không dự kiến | HTTP 500 với thông điệp chung và request ID. |

### 12.1. Unit test service không gọi provider khi request không hợp lệ

~~~java
@Test
void rejectsBlankQuestionBeforeCallingModel() {
    AskRequest request = new AskRequest(
        "   ",
        UUID.randomUUID(),
        List.of()
    );

    assertThatThrownBy(() -> service.ask(request, principal))
        .isInstanceOf(ConstraintViolationException.class);

    verifyNoInteractions(chatClient);
}
~~~

Để service method validation hoạt động, cấu hình validation và proxy method validation phù hợp, ví dụ @Validated trên bean cùng constraint trên method parameter. Nếu validation chỉ được thực hiện tại controller, hãy test controller bằng MockMvc/WebTestClient và verify service/provider không được gọi.

### 12.2. Test error response ở controller

Với Spring MVC có thể dùng MockMvc; với WebFlux dùng WebTestClient. Kiểm tra:

- HTTP status.
- Content type application/problem+json khi trả Problem Details.
- Error code và requestId.
- Danh sách violations nếu có.
- Không xuất hiện stack trace hoặc raw provider message.
- Service/provider không được gọi khi request thất bại ở tầng HTTP.

### 12.3. Test provider bằng fake

Không cần gọi model thật để kiểm tra mọi nhánh lỗi. Dùng fake adapter trả:

- Success response.
- Rate limit.
- Timeout.
- Provider unavailable.
- Response rỗng hoặc malformed.
- Output parse được nhưng vi phạm validation.

Test với model thật nên tập trung vào contract integration, cấu hình và chất lượng output. Tránh kiểm tra một chuỗi câu trả lời cố định vì model có tính không tất định.

## 13. Những lỗi thiết kế thường gặp

| Cách làm | Vấn đề | Cách cải thiện |
|---|---|---|
| Bắt Exception rồi trả 400 | Che giấu lỗi server/provider thành lỗi client. | Phân loại exception theo nguồn và category. |
| Trả nguyên ex.getMessage() | Có thể lộ prompt, endpoint, credential hoặc dữ liệu nội bộ. | Dùng mã lỗi và thông điệp công khai đã chuẩn hóa. |
| Chỉ validate trong JavaScript | Request có thể gọi API trực tiếp hoặc bỏ qua UI. | Validate lại ở backend. |
| Chỉ kiểm tra NotBlank | Bỏ sót quyền, quota và điều kiện nghiệp vụ. | Thêm validation ở service/domain. |
| Tin JSON model trả về | JSON hợp lệ vẫn có thể sai ý nghĩa. | Parse, Bean Validation và business validation. |
| Retry mọi exception | Tăng chi phí, lặp side effect và tải upstream. | Retry có phân loại, backoff và giới hạn. |
| Dùng provider 401 làm app 401 | Nhầm credential server với người dùng. | Ánh xạ thành lỗi upstream và cảnh báo vận hành. |
| Trả HTTP 200 với error object | Client khó phân biệt thành công/thất bại. | Dùng HTTP status và Problem Details nhất quán. |
| Log toàn bộ request/response AI | Tăng rủi ro rò rỉ dữ liệu. | Redaction và logging metadata tối thiểu. |

## 14. Bài tập thực hành

Xây dựng endpoint hỏi đáp có kiểm soát lỗi:

1. Tạo AskRequest với question, conversationId và tùy chọn sinh.
2. Thêm Jakarta Bean Validation cho trường bắt buộc, độ dài và miền giá trị.
3. Dùng @Valid tại controller.
4. Kiểm tra quyền conversation và quota ở service trước khi gọi ChatClient.
5. Tạo exception miền cho access denied, quota exceeded và conversation closed.
6. Tạo adapter phân loại provider error thành rate limit, unavailable, timeout và configuration error.
7. Dùng @RestControllerAdvice để trả ProblemDetail với code, requestId và violations.
8. Parse và validate structured output trước khi lưu hoặc dùng trong nghiệp vụ.
9. Viết test chứng minh request không hợp lệ không gọi provider.
10. Viết test cho provider timeout, rate limit, output malformed và lỗi nội bộ.

Hoàn thành bài tập khi client có thể dựa vào status và error code để quyết định sửa request, xác thực lại, chờ rồi thử lại hoặc báo lỗi; server có log đủ để điều tra nhưng không làm lộ dữ liệu nhạy cảm.

## 15. Những điểm cần nhớ

- Validation phải diễn ra ở nhiều lớp: HTTP DTO, service/domain, provider boundary và model output.
- Từ chối request không hợp lệ trước khi gọi model để tránh chi phí và side effect không cần thiết.
- @Valid cùng Jakarta Bean Validation kiểm tra cấu trúc và constraint; quyền và điều kiện nghiệp vụ cần service kiểm tra.
- Kiểm tra file dựa trên nội dung thực, kích thước và khả năng xử lý, không chỉ tên file.
- Prompt injection filtering là bài toán riêng với validation cú pháp.
- Phân loại lỗi client, business, provider, timeout, output và internal trước khi ánh xạ HTTP.
- ProblemDetail giúp chuẩn hóa response; bổ sung error code ổn định và request ID.
- Credential provider sai không phải lỗi xác thực của người dùng cuối.
- Output AI phải được parse và kiểm tra nghiệp vụ trước khi lưu hoặc thực hiện hành động.
- Retry chỉ dành cho lỗi transient và phải có giới hạn, backoff cùng idempotency strategy.
- Không trả stack trace, raw provider message, secret hoặc prompt nhạy cảm cho client.

## Tài liệu tham khảo

- [Spring Boot — Validation](https://docs.spring.io/spring-boot/reference/io/validation.html)
- [Spring Framework — Validation](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html)
- [Spring Framework — Error Responses and ProblemDetail](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html)
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI — Structured Output](https://docs.spring.io/spring-ai/reference/api/structured-output.html)
