# Tích hợp HTTP đồng bộ khi phù hợp với nhu cầu ứng dụng

Trong module **SPRING_AI_CORE**, ứng dụng Spring Boot có thể cung cấp một HTTP endpoint nhận yêu cầu từ client, gọi mô hình qua `ChatClient` rồi trả kết quả trong cùng một HTTP response. Đây là cách tích hợp đồng bộ: client chờ cho đến khi ứng dụng nhận được kết quả cuối hoặc lỗi. Với một câu hỏi ngắn, bản tóm tắt nhỏ hoặc tác vụ phân loại có thời gian xử lý dự đoán được, mô hình này đơn giản và dễ tích hợp với REST API hiện có.

Một lời gọi `ChatClient.call()` là thao tác đồng bộ và có thể giữ request thread trong suốt thời gian chờ provider. Vì vậy, cần lựa chọn endpoint đồng bộ dựa trên độ trễ, thời lượng, giới hạn concurrency và khả năng chịu tải. Tác vụ dài, cần cập nhật tiến độ, streaming hoặc có thể vượt timeout HTTP thường phù hợp hơn với một giao thức khác như streaming hoặc xử lý nền.

Sau bài học, người học có thể:

- Mô tả luồng HTTP request/response đồng bộ qua Spring MVC và `ChatClient`.
- Thiết kế request/response DTO và endpoint phù hợp cho một tác vụ AI ngắn.
- Tổ chức controller, service và cấu hình `ChatClient` bằng dependency injection.
- Đặt timeout và deadline nhất quán giữa provider, ứng dụng, gateway và client.
- Kiểm soát concurrency, rate limit, retry và chi phí của request đồng bộ.
- Ánh xạ lỗi provider thành HTTP status an toàn và dễ xử lý.
- Phân biệt Spring MVC đồng bộ với WebFlux reactive khi lời gọi model có tính blocking.
- Kiểm thử và quan sát endpoint mà không phụ thuộc vào một câu trả lời model cố định.

## 1. Khi nào nên dùng HTTP đồng bộ?

Trong mô hình đồng bộ, client gửi một request và giữ kết nối chờ kết quả. Ứng dụng gọi mô hình, nhận phản hồi hoàn chỉnh, thực hiện kiểm tra cần thiết rồi trả một HTTP response.

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant W as Spring MVC controller
    participant S as Application service
    participant M as ChatClient / provider
    C->>W: POST /api/assistant/answers
    W->>W: Validate request and authorize
    W->>S: answer(question)
    S->>M: prompt().call()
    M-->>S: ChatResponse
    S->>S: Validate and map result
    S-->>W: Answer DTO
    W-->>C: 200 OK + JSON
```

HTTP đồng bộ thường phù hợp khi:

- Tác vụ có đầu vào nhỏ và đầu ra tương đối ngắn.
- Thời gian xử lý thường nằm trong giới hạn timeout của client và hạ tầng.
- Người dùng cần một kết quả cuối ngay trong tương tác hiện tại.
- Không cần gửi tiến độ hoặc từng chunk trong lúc model sinh nội dung.
- Backend có thể giới hạn số request đồng thời và ngân sách token.

Ví dụ phù hợp là giải thích một khái niệm, phân loại một câu hỏi, tóm tắt đoạn văn ngắn hoặc tạo câu trả lời FAQ. Một request phải đọc hàng trăm tài liệu, xử lý file dài, gọi nhiều tool hoặc chờ con người phê duyệt có thể kéo dài khó dự đoán; nên cân nhắc chuyển sang job nền hoặc giao thức streaming.

## 2. Phân biệt ba kiểu tích hợp HTTP

| Kiểu | Cách client nhận kết quả | Khi nên cân nhắc |
|---|---|---|
| Đồng bộ request/response | Chờ một response cuối, ví dụ `200 OK` kèm JSON. | Tác vụ ngắn, giới hạn thời gian rõ ràng. |
| Streaming | Nhận chunk hoặc event liên tục qua SSE/streaming response. | Nội dung dài, cần hiển thị sớm hoặc tiến độ theo thời gian. |
| Xử lý nền | Nhận `202 Accepted` cùng job ID, sau đó truy vấn trạng thái/kết quả. | Tác vụ dài, có nhiều bước, retry hoặc cần xử lý bền vững. |

Không nên biến một endpoint đồng bộ thành hàng đợi ngầm bằng cách giữ kết nối HTTP mở trong thời gian dài. Nếu người dùng có thể chờ vài phút hoặc tác vụ cần retry độc lập với kết nối client, hãy thiết kế job lifecycle rõ ràng.

## 3. Thiết kế hợp đồng HTTP

Endpoint đồng bộ nên có request và response DTO rõ ràng. Không nhận toàn bộ đối tượng nội bộ hoặc cho client điều khiển trực tiếp provider/model, system prompt hay các tùy chọn chi phí.

Ví dụ request:

```json
{
  "question": "Giải thích dependency injection trong Spring bằng ví dụ ngắn."
}
```

Ví dụ response:

```json
{
  "requestId": "req-7f91a2",
  "answer": "Dependency injection là cách Spring cung cấp dependency cho một đối tượng..."
}
```

Request DTO có thể dùng Jakarta Bean Validation để giới hạn dữ liệu trước khi gọi model:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record AskRequest(
    @NotBlank
    @Size(max = 4000)
    String question
) {}
```

Để các annotation được thực thi trong Spring Boot, dự án cần có Bean Validation implementation, thường được thêm qua `spring-boot-starter-validation`. `@Size(max = 4000)` giới hạn số ký tự của chuỗi theo validation; nó không tương đương 4.000 token. Nếu cần kiểm soát context window hoặc chi phí, hãy áp dụng thêm ngân sách token phù hợp với tokenizer/model đang dùng.

Response DTO chỉ chứa thông tin mà client cần. Có thể bổ sung `requestId`, `status` hoặc metadata công khai được chọn lọc. Không trả API key, raw provider response, stack trace, system prompt hoặc metadata nội bộ không cần thiết.

## 4. Cấu hình ChatClient và tổ chức lớp ứng dụng

Tạo `ChatClient` từ `ChatModel` trong cấu hình Spring, sau đó inject vào service. Ví dụ:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AssistantConfiguration {

    @Bean
    ChatClient assistantChatClient(ChatModel chatModel) {
        return ChatClient.builder(chatModel)
            .defaultSystem("""
                Bạn là trợ lý kỹ thuật.
                Trả lời bằng tiếng Việt, ngắn gọn và chính xác.
                Nếu không đủ thông tin, hãy nói rõ giới hạn.
                """)
            .build();
    }
}
```

System instruction mặc định do backend quản lý. Nếu ứng dụng có nhiều model hoặc nhiều chính sách, tạo các bean riêng và inject bằng `@Qualifier`. Không để request HTTP tùy ý chọn một model bất kỳ hoặc thay đổi system instruction của ứng dụng.

Tách trách nhiệm theo lớp:

- **Controller:** nhận HTTP request, kích hoạt validation, gọi service và trả response DTO.
- **Application service:** xây dựng prompt, gọi `ChatClient`, xác thực kết quả và điều phối nghiệp vụ.
- **Provider configuration:** cấu hình model, credential, timeout và options.
- **Exception handler:** chuyển lỗi nội bộ thành HTTP response an toàn.

Controller không nên tự ghép prompt phức tạp, đọc secret hoặc hiểu schema riêng của provider. Service cũng không nên phụ thuộc vào `HttpServletRequest` nếu logic nghiệp vụ không cần biết giao thức HTTP.

## 5. Viết service gọi model đồng bộ

`ChatClient.call()` thực hiện lời gọi đồng bộ và response spec cho phép đọc nội dung. Một service tối giản:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class AssistantService {

    private final ChatClient chatClient;

    public AssistantService(
            @Qualifier("assistantChatClient") ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String answer(String question) {
        return chatClient.prompt()
            .user(user -> user.text("""
                Trả lời câu hỏi sau bằng tiếng Việt.
                Nếu câu hỏi thiếu ngữ cảnh, hãy nêu rõ giả định.

                Câu hỏi: {question}
                """)
                .param("question", question))
            .call()
            .content();
    }
}
```

Phương thức chỉ trả về khi lời gọi model đã hoàn tất hoặc phát sinh lỗi. Nếu cần metadata như model, usage hoặc finish reason, dùng `.chatResponse()` thay vì chỉ lấy `.content()`, rồi ánh xạ các trường cần thiết sang DTO nội bộ. Đừng giữ toàn bộ raw response xuyên qua mọi tầng nếu controller chỉ cần nội dung cuối.

Trong ví dụ, câu hỏi được truyền như một tham số user message. Không nối dữ liệu người dùng vào system instruction. Nội dung do người dùng gửi vẫn không đáng tin cậy; cần giới hạn độ dài, áp dụng chính sách nội dung và không cấp quyền truy cập hệ thống chỉ dựa trên chỉ dẫn trong prompt.

## 6. Tạo REST controller Spring MVC

Controller có thể trả `ResponseEntity` chứa response DTO:

```java
import java.util.UUID;

import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/assistant")
public class AssistantController {

    private final AssistantService assistantService;

    public AssistantController(AssistantService assistantService) {
        this.assistantService = assistantService;
    }

    @PostMapping("/answers")
    public ResponseEntity<AnswerResponse> answer(
            @Valid @RequestBody AskRequest request) {

        String answer = assistantService.answer(request.question());
        AnswerResponse response = new AnswerResponse(
            UUID.randomUUID().toString(), answer
        );
        return ResponseEntity.ok(response);
    }
}

public record AnswerResponse(String requestId, String answer) {}
```

Ví dụ dùng Spring MVC và `ChatClient.call()` đồng bộ. Trong ứng dụng thực tế, nên tạo request/correlation ID ở một filter hoặc interceptor trước khi gọi service để cùng ID xuất hiện trong log, trace và response. UUID trong ví dụ chỉ minh họa hợp đồng response.

Với HTTP API, `POST` phù hợp vì câu hỏi nằm trong request body, có thể dài và không nên xuất hiện trong URL/access log. Endpoint cần xác thực người dùng và áp dụng quyền truy cập trước khi gọi model.

## 7. Luồng xử lý từ HTTP đến provider

Một request đồng bộ thường đi qua các bước sau:

1. **Nhận request:** kiểm tra kích thước body, content type, authentication và rate limit.
2. **Validate đầu vào:** kiểm tra trường bắt buộc, độ dài, kiểu dữ liệu và quota của người dùng.
3. **Authorize:** xác định người dùng có quyền dùng tính năng và dữ liệu được đưa vào context hay không.
4. **Tạo prompt:** dùng system instruction do backend quản lý, user message và context đã được lọc.
5. **Gọi model:** `ChatClient.call()` chờ provider trả kết quả.
6. **Kiểm tra đầu ra:** xử lý nội dung rỗng, finish reason, moderation hoặc structured output validation nếu tác vụ yêu cầu.
7. **Ánh xạ response:** chỉ trả trường được phép qua API.
8. **Ghi nhận vận hành:** thời gian, model/provider, usage và trạng thái theo correlation ID.

Không bỏ qua bước kiểm tra đầu ra chỉ vì provider trả HTTP 200. HTTP 200 từ provider chỉ cho biết request API được xử lý theo giao thức; nội dung vẫn có thể bị cắt, không đúng schema hoặc không đáp ứng quy tắc nghiệp vụ.

## 8. Timeout và deadline xuyên các lớp

Một request đồng bộ có thể bị giới hạn thời gian ở nhiều nơi:

| Lớp | Giới hạn | Điều cần kiểm tra |
|---|---|---|
| HTTP client của ứng dụng gọi provider | Connect, response/read hoặc timeout riêng của client. | Tên property/API tùy provider starter và HTTP client. |
| Application service | Overall deadline cho toàn tác vụ, kể cả validation và các vòng gọi tool. | Không để tổng thời gian vượt SLA của endpoint. |
| Reverse proxy/API gateway | Thời gian chờ upstream response. | Gateway không nên cắt request trước deadline ứng dụng. |
| HTTP client của người dùng | Thời gian chờ response cuối. | Phải đủ lớn cho giới hạn ứng dụng và thời gian truyền response. |

Một cấu hình thời gian có thể được thiết kế theo nguyên tắc:

```text
Provider operation deadline
        <= Application request deadline
        < Gateway upstream timeout
        < Caller timeout
```

Đây là quan hệ tham khảo, không phải công thức cứng cho mọi hạ tầng. Cần chừa thời gian cho validation, ánh xạ response và truyền dữ liệu. Nếu ứng dụng có nhiều tool call hoặc retry, deadline tổng phải bao trùm toàn bộ vòng lặp chứ không chỉ một lần gọi model.

Timeout cụ thể của provider không có một property chung áp dụng cho mọi starter. Hãy kiểm tra tài liệu của đúng phiên bản Spring AI, provider integration và HTTP client đang dùng. Đừng sao chép một property `spring.ai.*.timeout` không được xác nhận trong phiên bản dự án.

Nếu ứng dụng đặt timeout thấp hơn thời gian xử lý thực tế của provider, client có thể nhận lỗi dù provider vẫn tiếp tục xử lý. Với lời gọi blocking, khả năng hủy request phía provider còn phụ thuộc HTTP client và implementation; timeout ở controller không tự bảo đảm generation đã dừng hoặc không phát sinh chi phí.

## 9. Tài nguyên thread và concurrency

Trong Spring MVC, request đồng bộ thường chiếm một servlet thread trong lúc service chờ `ChatClient.call()`. Nếu mỗi lời gọi model mất nhiều giây, số request đồng thời cao có thể chiếm hết thread pool và làm chậm cả endpoint không liên quan.

Nên kiểm soát:

- Số request AI đồng thời trên toàn hệ thống và theo người dùng.
- Kích thước servlet thread pool và giới hạn kết nối đến provider.
- Rate limit, token budget và giới hạn kích thước prompt.
- Bulkhead hoặc semaphore để cô lập tải AI khỏi các luồng nghiệp vụ khác.
- Queue/rejection policy khi hệ thống đã đạt concurrency limit.
- Circuit breaker hoặc cơ chế ngắt tạm thời khi provider lỗi kéo dài.

Không tăng thread pool vô hạn để bù cho provider chậm. Mỗi request vẫn tiêu thụ socket, bộ nhớ, context và có thể phát sinh chi phí. Khi quá tải, trả `429 Too Many Requests` hoặc `503 Service Unavailable` với thông tin retry phù hợp sẽ dễ kiểm soát hơn giữ hàng nghìn request chờ.

## 10. Spring MVC và WebFlux: lưu ý blocking

`ChatClient.call()` là API đồng bộ. Dùng trong Spring MVC là lựa chọn tự nhiên khi endpoint và service đều được thiết kế blocking, miễn là có giới hạn thời gian và concurrency.

Nếu ứng dụng dùng Spring WebFlux, không gọi `.call()` trực tiếp trên event-loop thread. Việc chờ blocking có thể làm nghẽn event loop và ảnh hưởng nhiều request khác. Có thể:

- Dùng API reactive/streaming được integration hỗ trợ nếu phù hợp với tác vụ.
- Offload lời gọi blocking sang scheduler/thread pool chuyên dụng có giới hạn, ví dụ `Schedulers.boundedElastic()` trong một pipeline Reactor.
- Tách tác vụ thành job nền nếu thời gian xử lý dài.

Ví dụ offload một lời gọi blocking:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<String> answer = Mono.fromCallable(
        () -> assistantService.answer(question))
    .subscribeOn(Schedulers.boundedElastic());
```

Ví dụ này chỉ chuyển thao tác blocking khỏi event loop; nó không biến lời gọi provider thành non-blocking và không thay thế giới hạn concurrency, timeout hoặc deadline. Trong hệ thống tải cao, cân nhắc scheduler riêng được cấu hình giới hạn và giám sát phù hợp thay vì dùng chung không kiểm soát.

## 11. Ánh xạ lỗi provider thành HTTP response

Không trả nguyên exception provider về client. Hãy phân loại lỗi và chuyển thành status/mã lỗi của API:

| Tình huống | HTTP status thường phù hợp | Ý nghĩa với client |
|---|---:|---|
| Request thiếu hoặc không hợp lệ | `400 Bad Request` | Sửa dữ liệu đầu vào. |
| Chưa xác thực/không có quyền | `401` / `403` | Đăng nhập hoặc kiểm tra quyền. |
| Vượt quota/rate limit của ứng dụng | `429 Too Many Requests` | Thử lại sau theo hướng dẫn. |
| Provider tạm không khả dụng | `502 Bad Gateway` hoặc `503 Service Unavailable` | Dịch vụ phụ thuộc đang lỗi. |
| Provider/app vượt deadline | `504 Gateway Timeout` | Request không hoàn tất trong thời gian cho phép. |
| Đầu ra không đạt schema/quy tắc | `502 Bad Gateway` hoặc lỗi domain phù hợp | Ứng dụng không thể cung cấp kết quả hợp lệ. |

Status cụ thể phụ thuộc hợp đồng API của ứng dụng. Ví dụ, lỗi moderation có thể trả mã lỗi nghiệp vụ riêng; không nhất thiết dùng `400` vì người dùng có thể đã gửi một request đúng cấu trúc nhưng nội dung bị chính sách từ chối.

Có thể dùng `@RestControllerAdvice` để chuẩn hóa lỗi:

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(AiProviderTimeoutException.class)
    ProblemDetail handleProviderTimeout(AiProviderTimeoutException exception) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.GATEWAY_TIMEOUT,
            "Mô hình AI chưa phản hồi trong thời gian cho phép."
        );
        problem.setTitle("AI request timed out");
        problem.setProperty("code", "AI_PROVIDER_TIMEOUT");
        return problem;
    }
}
```

`AiProviderTimeoutException` là exception nội bộ do ứng dụng định nghĩa hoặc được bọc từ lỗi provider. Handler chỉ trả thông báo an toàn; chi tiết kỹ thuật, provider response body và stack trace được ghi trong log nội bộ đã lọc dữ liệu nhạy cảm.

## 12. Retry và idempotency

Retry có thể giúp vượt qua lỗi mạng tạm thời hoặc rate limit, nhưng trong HTTP đồng bộ cần giới hạn bởi deadline và chi phí. Một lần gọi lại model có thể tạo nội dung khác và phát sinh chi phí mới.

| Lỗi | Cách xử lý thường phù hợp |
|---|---|
| `400` do request không hợp lệ | Không retry nguyên request. |
| `401`/`403` | Không retry cùng credential/quyền. |
| `429` | Có thể retry sau `Retry-After` nếu còn deadline và số lần thử. |
| `5xx` hoặc lỗi mạng tạm thời | Có thể retry có giới hạn với backoff và jitter. |
| Timeout | Chỉ retry khi còn deadline và có kiểm soát chi phí. |
| Nội dung không đạt policy hoặc model từ chối | Không retry tự động chỉ để tìm một câu trả lời khác. |

Nếu client gửi lại cùng HTTP request vì mất kết nối, ứng dụng có thể vô tình gọi model lần nữa. Với tác vụ tốn kém hoặc có lưu kết quả, cân nhắc `Idempotency-Key` hoặc request ID do client gửi để nhận diện request lặp. Lưu trạng thái và kết quả theo user/tenant, không dùng key của người khác hoặc cho phép truy cập chéo.

Nếu service có tool tạo side effect, idempotency càng quan trọng. Không retry một thao tác thanh toán, gửi thông báo hoặc cập nhật dữ liệu nếu chưa có cơ chế chống thực thi lặp ở tầng nghiệp vụ.

## 13. Bảo mật và quyền truy cập

Trước khi gọi model, backend phải xác thực người dùng và quyền sử dụng tính năng. Nếu prompt có dữ liệu từ database, tài liệu hoặc hệ thống nội bộ, cần lọc theo tenant và quyền của người dùng hiện tại trước khi đưa vào context.

Các nguyên tắc quan trọng:

- API key/provider credential chỉ được giữ ở server-side secret/configuration.
- Không cho client tự chọn provider, model hoặc system prompt nếu không có allowlist rõ ràng.
- Giới hạn độ dài câu hỏi, context, số token và số lần gọi.
- Xem user input, tài liệu truy xuất và tool arguments là dữ liệu không tin cậy.
- Không đưa secret hoặc dữ liệu không cần thiết vào prompt.
- Kiểm tra structured output và tool arguments trước khi dùng.
- Xác thực quyền lại tại thời điểm thực hiện side effect.
- Che PII và nội dung nhạy cảm trong log/trace.

System instruction không phải ranh giới bảo mật duy nhất. Prompt injection có thể xuất hiện trong câu hỏi hoặc tài liệu; quyền truy cập phải được áp dụng trong code backend, không dựa vào việc model được dặn “không tiết lộ”.

## 14. Quan sát một request đồng bộ

Nên gắn correlation ID từ lúc nhận HTTP request và ghi nhận các trường vận hành:

- Request ID, tenant key hoặc loại tính năng ở dạng phù hợp chính sách log.
- Provider/model và phiên bản cấu hình.
- Thời gian toàn request và thời gian gọi provider.
- Kết quả: success, timeout, provider error, validation failure hoặc rejected.
- Số lần retry và loại lỗi gây retry.
- Prompt token, generation token và total token nếu provider cung cấp.
- Response ID, finish reason và usage metadata khi có.
- Kết quả kiểm tra đầu ra, ví dụ schema validation hoặc moderation decision.

Không ghi toàn bộ câu hỏi, system prompt, câu trả lời, Authorization header hoặc API key vào log mặc định. Metric tag nên có cardinality thấp; không dùng email, user ID, request ID hoặc văn bản prompt làm tag. Định danh chi tiết có thể nằm trong log/trace được bảo vệ với thời hạn lưu phù hợp.

Với endpoint đồng bộ, theo dõi cả thời gian chờ provider và thời gian tổng request. Nếu thời gian provider tăng nhưng thời gian controller chưa tăng tương ứng, có thể có thời gian chờ ở validation, queue, database hoặc mapping. Phân tách các span giúp tìm đúng nút thắt.

## 15. Kiểm thử endpoint đồng bộ

Nên chia kiểm thử thành nhiều lớp:

| Loại test | Nội dung |
|---|---|
| Unit test service | Mock `ChatClient` hoặc abstraction bao quanh model; kiểm tra prompt/response mapping và xử lý lỗi. |
| MVC slice test | Kiểm tra route, JSON request/response, Bean Validation và HTTP status. |
| Integration test | Kiểm tra cấu hình provider, credential test, timeout và metadata thực tế. |
| Load/concurrency test | Đo latency percentile, số request đồng thời, thread pool và tỷ lệ timeout. |
| Security test | Xác minh authentication, tenant isolation, rate limit và log không lộ dữ liệu. |

Không nên kiểm tra model bằng cách yêu cầu câu trả lời phải khớp từng ký tự. Đầu ra có tính không tất định và có thể thay đổi theo model/version. Thay vào đó, kiểm tra cấu trúc, điều kiện bắt buộc, mã phân loại, nguồn tham chiếu, validator và hành vi khi thiếu dữ liệu.

Ví dụ kiểm thử MVC có thể giả lập service:

```java
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(AssistantController.class)
class AssistantControllerTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    AssistantService assistantService;

    @Test
    void returnsAnswerForValidQuestion() throws Exception {
        when(assistantService.answer("Spring bean là gì?"))
            .thenReturn("Bean là đối tượng do Spring quản lý.");

        mockMvc.perform(post("/api/assistant/answers")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"question":"Spring bean là gì?"}
                    """))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.answer")
                .value("Bean là đối tượng do Spring quản lý."));
    }
}
```

Ví dụ dùng `@MockBean` theo các phiên bản Spring Boot cung cấp annotation này; ở phiên bản mới hơn, có thể dùng cơ chế bean override tương ứng. Bổ sung test cho câu hỏi rỗng, vượt giới hạn, lỗi provider, timeout và người dùng không có quyền. Không cần gọi model thật để kiểm tra controller mapping.

## 16. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| HTTP request chờ quá lâu | Model/provider xử lý lâu hoặc thiếu deadline. | Đặt timeout ở từng lớp và cân nhắc streaming/job nền. |
| Hết servlet thread khi tải tăng | Nhiều request blocking chờ model. | Giới hạn concurrency, bulkhead, rate limit và capacity. |
| WebFlux bị nghẽn | Gọi `ChatClient.call()` trên event-loop. | Offload sang scheduler có giới hạn hoặc dùng API reactive phù hợp. |
| Client timeout nhưng provider vẫn xử lý | Hủy request chưa truyền đến provider hoặc timeout ở các lớp không đồng nhất. | Kiểm tra cancellation, HTTP client và deadline. |
| Retry làm tăng chi phí | Gọi lại model nhiều lần sau timeout/5xx. | Giới hạn retry, backoff, deadline và idempotency. |
| Client nhận stack trace/provider payload | Exception được trả trực tiếp qua controller. | Dùng exception mapping và thông báo an toàn. |
| Prompt injection làm lộ context | Backend tin prompt là cơ chế phân quyền. | Lọc dữ liệu theo quyền và kiểm soát tool ở backend. |
| Response 200 nhưng nội dung không dùng được | Không kiểm tra finish reason, schema hoặc moderation. | Validate kết quả trước khi trả response. |

## 17. Checklist trước khi đưa endpoint đồng bộ vào vận hành

- [ ] Tác vụ đủ ngắn và có thời gian xử lý dự đoán được.
- [ ] Request/response DTO có giới hạn kích thước và validation.
- [ ] Controller chỉ điều phối; logic gọi model nằm trong service.
- [ ] `ChatClient` được cấu hình server-side và inject qua Spring.
- [ ] Có authentication, authorization và tenant filtering trước khi gọi model.
- [ ] Provider timeout và application deadline đã được xác định.
- [ ] Gateway/client timeout có thứ tự và khoảng dự phòng phù hợp.
- [ ] Concurrency, rate limit, token budget và queue limit được kiểm soát.
- [ ] `ChatClient.call()` không chạy trên WebFlux event-loop thread.
- [ ] Retry chỉ áp dụng cho lỗi phù hợp và bị giới hạn bởi deadline.
- [ ] Có idempotency khi client có thể gửi lại request hoặc tác vụ có side effect.
- [ ] Exception được ánh xạ thành HTTP status và mã lỗi an toàn.
- [ ] Đầu ra được kiểm tra trước khi trả hoặc thực hiện nghiệp vụ.
- [ ] Log/trace có correlation ID nhưng không chứa secret hoặc nội dung nhạy cảm.
- [ ] Có unit test, MVC test, integration test và load/concurrency test phù hợp.
- [ ] Có phương án streaming hoặc job nền cho tác vụ dài.

HTTP đồng bộ là cách tích hợp AI đơn giản khi tác vụ ngắn, có giới hạn thời gian rõ ràng và người dùng cần kết quả cuối ngay trong một request. Với Spring MVC, `ChatClient.call()` có thể được tổ chức tự nhiên trong service; để vận hành ổn định, ứng dụng cần quản lý timeout, thread, concurrency, retry, lỗi và bảo mật xuyên suốt từ client đến provider. Khi tác vụ dài hoặc cần phản hồi từng phần, hãy chuyển sang streaming hoặc xử lý nền với hợp đồng API riêng.
