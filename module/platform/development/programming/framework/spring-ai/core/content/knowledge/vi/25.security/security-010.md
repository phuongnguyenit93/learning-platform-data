# Bảo mật

## Giới hạn yêu cầu, token và chi phí để chống lạm dụng

Một endpoint gọi mô hình AI có thể tiêu tốn tiền cho mỗi request, input token, output token, ảnh, audio hoặc thao tác tool. Chỉ cần một tài khoản gửi prompt rất dài, yêu cầu model sinh hàng chục nghìn token, mở nhiều stream đồng thời hoặc kích hoạt vòng tool call lặp lại, chi phí và tải hệ thống có thể tăng nhanh. Vì vậy, ứng dụng Spring AI cần kiểm soát đồng thời tần suất gọi, lượng token, ngân sách chi phí và số tác vụ đang chạy.

Không có một giới hạn đơn lẻ nào giải quyết được mọi dạng lạm dụng. Rate limit theo request ngăn một client gọi quá thường xuyên nhưng không ngăn một request duy nhất tiêu thụ quá nhiều token. Token limit giới hạn kích thước một lần gọi nhưng không ngăn hàng nghìn request nhỏ. Budget kiểm soát chi phí theo kỳ nhưng không bảo đảm hệ thống còn đủ năng lực xử lý burst. Cần kết hợp các lớp kiểm soát ở gateway, application service, provider client và tài khoản billing.

```mermaid
flowchart TD
    A[HTTP request] --> B[Authenticate + identify tenant]
    B --> C[Edge rate limit]
    C --> D[Validate payload and operation]
    D --> E[Estimate input tokens and maximum cost]
    E --> F[Check request/token rate limits]
    F --> G[Reserve user, tenant and global budget]
    G --> H[Acquire concurrency slot]
    H --> I[ChatClient / ChatModel]
    I --> J[Read Usage and provider metadata]
    J --> K[Reconcile reservation with actual usage]
    K --> L[Release concurrency slot]
    L --> M[Return response]
    C -->|Rejected| N[HTTP 429]
    F -->|Rejected| N
    G -->|Budget exhausted| O[Quota response]
    H -->|At capacity| P[Queue or 429/503]
```

### 1. Phân biệt request rate, token rate, quota và concurrency

Các giới hạn sau bảo vệ những tài nguyên khác nhau:

| Giới hạn | Đơn vị | Mục đích | Ví dụ |
| --- | --- | --- | --- |
| Request rate limit | Request/giây hoặc request/phút | Ngăn gọi API quá thường xuyên | Tối đa 10 request/phút/user |
| Token rate limit | Input/output token/phút | Giới hạn tốc độ tiêu thụ token | Tối đa 40.000 token/phút/tenant |
| Per-request token cap | Token/request | Chặn prompt hoặc output quá lớn | Input tối đa 8.000 token, output tối đa 1.000 token |
| Usage quota | Token/ngày hoặc tháng | Giới hạn lượng sử dụng trong một kỳ | 2 triệu token/tháng/tenant |
| Spend budget | Tiền/kỳ | Ngăn chi phí vượt ngân sách | 50 USD/ngày/tenant |
| Concurrency limit | Tác vụ đồng thời | Bảo vệ thread, connection, GPU/provider quota và bộ nhớ | Tối đa 5 request model đồng thời/user |
| Payload limit | Byte, ảnh, trang, thời lượng | Ngăn request chứa dữ liệu quá lớn | Tối đa 5 ảnh hoặc 20 MB/request |

Một request có thể hợp lệ theo rate limit nhưng vượt token cap hoặc budget. Ngược lại, người dùng còn budget nhưng có thể bị từ chối tạm thời vì đang gửi quá nhiều request đồng thời. Hãy trả lý do phù hợp để client biết nên giảm payload, chờ thêm hay liên hệ quản trị viên.

### 2. Xác định danh tính dùng làm khóa giới hạn

Rate limit cần gắn với danh tính mà server đã xác thực, chẳng hạn:

- User ID nội bộ.
- Tenant hoặc organization ID.
- API key ID đã được xác thực.
- Subscription/plan ID.
- Provider/model hoặc nhóm endpoint.
- IP nguồn ở lớp edge như một lớp bổ sung.

Không lấy `userId`, `tenantId`, `plan` hoặc `apiKey` từ query parameter/body để làm khóa chính. Client có thể thay giá trị đó nhằm dùng bucket của người khác hoặc tạo vô hạn bucket mới. Hãy lấy principal từ Spring Security, ánh xạ sang ID nội bộ và kiểm tra membership/tenant ở server.

IP limit hữu ích trước khi xác thực để giảm bot và traffic bất thường, nhưng không nên là giới hạn duy nhất: nhiều người dùng có thể dùng chung NAT, còn kẻ tấn công có thể đổi IP. Nếu ứng dụng chạy sau proxy, chỉ tin `Forwarded`/`X-Forwarded-For` khi request đến từ proxy nằm trong allowlist; không tin header do client trực tiếp gửi.

### 3. Đặt giới hạn ở nhiều tầng

| Tầng | Kiểm soát nên đặt | Vì sao cần tầng này? |
| --- | --- | --- |
| CDN / WAF / API Gateway | Request rate, IP reputation, payload byte limit, burst limit | Chặn traffic trước khi vào application |
| Spring Security / Controller | Authentication, authorization, request validation, per-user limit | Gắn giới hạn với danh tính và endpoint thật |
| Application service | Token estimate, model allowlist, cost reservation, quota và concurrency | Biết request này thực sự sẽ tiêu tốn bao nhiêu tài nguyên |
| Spring AI / Provider adapter | Output token cap, timeout, retry, provider rate limit | Giảm chi phí và kiểm soát giới hạn của provider |
| Billing / Operations | Spending cap, alert, kill switch, usage reconciliation | Phát hiện vượt ngân sách và xử lý sự cố |

Gateway không biết chính xác số token của prompt sau khi ứng dụng thêm system message, lịch sử chat, RAG context và tool schema. Application service cần kiểm soát token/cost sau khi xây dựng request plan. Provider limit cũng không thay thế quota theo user hoặc tenant của sản phẩm.

### 4. Giới hạn tần suất bằng Token Bucket

Token Bucket là thuật toán phổ biến cho rate limiting. Bucket có sức chứa tối đa `capacity` token và được nạp thêm `refillRate` token mỗi giây. Mỗi request tiêu thụ một số token. Nếu bucket không đủ token, request bị từ chối hoặc phải chờ.

Giả sử:

- `capacity = 20`: cho phép burst tối đa 20 request.
- `refillRate = 5`: bucket được nạp 5 token mỗi giây.
- `requestedTokens = 1`: mỗi request tiêu thụ 1 token.

Khi bucket đầy, người dùng có thể gửi 20 request nhanh; sau đó tốc độ ổn định là khoảng 5 request/giây. Nếu muốn tính chi phí khác nhau theo loại operation, có thể đặt `requestedTokens` lớn hơn cho operation đắt hơn, nhưng vẫn cần token/cost quota ở tầng ứng dụng.

Thuật ngữ Token Bucket ở đây là token của thuật toán rate limiting, không phải token văn bản của LLM. Hai khái niệm độc lập.

### 5. Rate limit ở Spring Cloud Gateway

Spring Cloud Gateway có `RequestRateLimiter` filter và Redis RateLimiter dựa trên Token Bucket. Ví dụ cấu hình route AI với burst 10 và tốc độ nạp 5 request/giây:

```yaml
spring:
  cloud:
    gateway:
      server:
        webflux:
          routes:
            - id: ai-chat
              uri: http://ai-service:8080
              predicates:
                - Path=/api/ai/**
              filters:
                - name: RequestRateLimiter
                  args:
                    key-resolver: "#{@authenticatedUserKeyResolver}"
                    redis-rate-limiter.replenishRate: 5
                    redis-rate-limiter.burstCapacity: 10
                    redis-rate-limiter.requestedTokens: 1
```

Redis RateLimiter của Gateway cần Redis reactive starter. Nếu bucket không đủ token, filter mặc định trả HTTP `429 Too Many Requests`. Tên property route ở ví dụ trên thuộc Spring Cloud Gateway Server WebFlux 5.x; nếu dự án dùng release train khác, kiểm tra cấu trúc property tương ứng.

KeyResolver nên đọc principal đã xác thực, không đọc user ID từ request parameter:

```java
import java.security.Principal;

import org.springframework.cloud.gateway.filter.ratelimit.KeyResolver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class GatewayRateLimitConfiguration {

    @Bean
    KeyResolver authenticatedUserKeyResolver() {
        return exchange -> exchange.getPrincipal()
            .map(Principal::getName)
            .filter(name -> !name.isBlank());
    }
}
```

Trong môi trường production, nên ánh xạ principal sang user/tenant ID nội bộ ổn định. Nếu không có principal, mặc định nên từ chối hoặc áp dụng bucket anonymous rất chặt; không để mọi request thiếu danh tính dùng chung một khóa dễ bị chiếm hết quota.

Gateway rate limiter bảo vệ tần suất request. Nó không tự kiểm tra prompt token, output token hay chi phí model. Cần thêm kiểm soát ở application service.

### 6. Giới hạn theo endpoint và loại tác vụ

Không nên áp dụng một mức giới hạn giống nhau cho mọi endpoint AI:

| Endpoint / tác vụ | Chính sách gợi ý |
| --- | --- |
| Chat ngắn | Request rate vừa phải, input/output token cap thấp |
| Phân tích tài liệu | Request rate thấp hơn, giới hạn trang/byte và token context |
| Sinh nhiều candidate | Giới hạn số candidate và ngân sách riêng |
| Tạo ảnh/audio/video | Giới hạn số tác vụ, kích thước và chi phí theo modality |
| Tool calling / agent loop | Giới hạn số vòng lặp, số tool call và thời gian toàn tác vụ |
| Streaming | Giới hạn số stream đồng thời, thời lượng tối đa và tổng output token |
| Embedding / batch | Giới hạn số phần tử trong batch và tổng token đầu vào |

Một batch chứa 100 câu hỏi không nên được tính như một request đơn giá rẻ. Tính số operation và token tổng trước khi xử lý; giới hạn cả batch size lẫn tần suất gọi endpoint.

### 7. Giới hạn kích thước input trước khi tạo prompt

Input token bao gồm nhiều thành phần hơn phần text người dùng nhập:

- System và developer instructions.
- User message và lịch sử hội thoại được đưa vào context.
- Tài liệu RAG, nội dung trích xuất từ PDF hoặc web.
- Tool definitions, JSON Schema và metadata liên quan.
- Ảnh, audio, video hoặc các modality khác theo cách provider tính usage.

Ứng dụng cần giới hạn từng thành phần và tổng context. Ví dụ: giới hạn ký tự của câu hỏi, số message lịch sử, số chunk RAG, số trang PDF, số ảnh, tổng byte media và độ dài tool description. Đừng chỉ giới hạn chuỗi `question` rồi bỏ qua phần context do server thêm vào.

Token estimation trước request thường là ước tính. Dùng tokenizer phù hợp model khi có thể; nếu không có tokenizer tương thích, dùng ước lượng bảo thủ và giữ khoảng dự phòng. Sau response, dùng usage metadata của provider để đối soát thực tế.

### 8. Giới hạn output token ở request

Output thường là phần dễ kiểm soát nhất bằng model options. Đặt `maxTokens` hoặc option tương đương theo provider, dựa trên nhu cầu của use-case:

```java
import org.springframework.ai.openai.OpenAiChatOptions;

OpenAiChatOptions options = OpenAiChatOptions.builder()
    .model("gpt-4.1-mini")
    .maxTokens(800)
    .temperature(0.2)
    .build();

String answer = chatClient.prompt()
    .options(options)
    .user(question)
    .call()
    .content();
```

Đây là ví dụ OpenAI-specific; tên option và giới hạn phụ thuộc model/API. Một số model/provider dùng tên trường khác hoặc có giới hạn token output riêng. Không nhận `maxTokens` từ client rồi truyền thẳng vào provider. Server phải clamp giá trị theo policy và không cho phép vượt hard cap của ứng dụng.

Output cap giúp kiểm soát lượng sinh, nhưng không thay thế input cap, request rate limit hoặc budget. Một request với 50.000 input token và 800 output token vẫn có thể đắt.

### 9. Giới hạn số lần gọi model trong một tác vụ

Một lời gọi `ChatClient` có thể dẫn đến nhiều lần gọi model do tool calling, structured output correction, retry hoặc workflow agent. Vì vậy, cần giới hạn:

- Số vòng tool calling tối đa.
- Số tool call trong một vòng và tổng số tool call.
- Số candidate sinh ra cho một prompt.
- Số lần sửa structured output.
- Số lần retry provider.
- Số model được gọi trong một workflow.
- Thời gian tối đa và số bước của agent.

Nếu không giới hạn, một tool có thể trả về chỉ dẫn khiến model tiếp tục gọi tool vô hạn hoặc workflow có thể lặp lại cùng một bước. Giới hạn số vòng lặp phải được áp dụng ở orchestration layer, không dựa hoàn toàn vào prompt instruction “đừng gọi quá nhiều”.

### 10. Giới hạn số request đồng thời

Rate limit kiểm soát tốc độ theo thời gian; concurrency limit kiểm soát số request đang chạy cùng lúc. Một tenant có thể gửi 5 request/phút nhưng nếu mỗi request giữ connection và bộ nhớ trong 3 phút, số tác vụ đồng thời vẫn có thể tích tụ.

Nên đặt giới hạn đồng thời theo:

- Toàn hệ thống và từng instance.
- Tenant/user.
- Provider/model.
- Loại tác vụ, đặc biệt là media hoặc tác vụ dài.
- Số stream đang mở.

Trong một instance, semaphore hoặc bulkhead có thể giới hạn số lời gọi đồng thời. Với nhiều pod, cần limiter phân tán hoặc queue có quota chung; semaphore trong JVM chỉ bảo vệ một process. Nếu hết slot, ứng dụng có thể trả `429`/`503` hoặc đưa tác vụ vào queue có giới hạn và trả job ID.

Không tạo queue vô hạn. Queue cần có giới hạn độ dài, thời gian chờ tối đa và chính sách loại bỏ tác vụ cũ. Hủy slot khi request hoàn tất, lỗi hoặc bị client hủy.

### 11. Tính chi phí ước tính trước khi gọi model

Với model tính giá theo input/output token, có thể ước tính:

\[
\text{cost} = \frac{I \times P_i + O \times P_o}{1{,}000{,}000}
\]

Trong đó:

- `I`: input token ước tính.
- `O`: output token tối đa được phép.
- `P_i`: giá input trên một triệu token.
- `P_o`: giá output trên một triệu token.

Đây là ước lượng cho model có bảng giá token như ví dụ; không phải công thức chung cho mọi modality. Ảnh, audio, video, cache, reasoning token hoặc tool/service bên ngoài có thể được tính theo đơn vị khác. Dùng bảng giá có phiên bản và đơn vị rõ ràng cho từng provider/model, cập nhật khi provider thay đổi giá.

Nếu giá input/output được lưu theo USD trên một triệu token, hãy dùng decimal/fixed-point khi tính tiền để tránh sai số số thực. Không dùng số tiền ước tính từ frontend làm căn cứ trừ quota.

### 12. Reserve budget trước, reconcile sau

Chỉ trừ ngân sách sau khi response trả về có thể bị race condition: nhiều request đồng thời cùng thấy budget còn đủ và cùng bắt đầu gọi model. Một cách an toàn hơn:

1. Ước tính chi phí tối đa của request từ input và output cap.
2. Atomically reserve khoản ngân sách đó cho user, tenant và hệ thống.
3. Nếu không đủ ngân sách, từ chối trước khi gọi provider.
4. Khi có response, đọc usage thực tế và tính chi phí theo bảng giá áp dụng.
5. Reconcile: ghi nhận actual cost và hoàn lại phần reservation dư.
6. Nếu request lỗi hoặc bị hủy, xử lý khoản reserve theo chính sách billing; không mặc định mọi lỗi đều không phát sinh chi phí.

Reservation phải có ID/idempotency key và trạng thái như `RESERVED`, `SETTLED`, `RELEASED`, `EXPIRED`. Thao tác reserve/reconcile cần atomic ở database hoặc Redis script/transaction để hai request không cùng tiêu vượt budget. Nếu provider có thể đã xử lý request trước khi timeout, cần đối soát usage hoặc billing trước khi hoàn lại toàn bộ reservation.

Một interface ứng dụng có thể thể hiện rõ vòng đời đó:

```java
import java.math.BigDecimal;

public interface AiBudgetLedger {

    BudgetReservation reserve(
        String tenantId,
        String userId,
        BigDecimal maximumCost,
        String idempotencyKey
    );

    void settle(BudgetReservation reservation, BigDecimal actualCost);

    void markPendingReconciliation(
        BudgetReservation reservation,
        String reason
    );

    void release(BudgetReservation reservation);
}

public record BudgetReservation(String id, BigDecimal reservedCost) {}
```

Đây là interface do ứng dụng định nghĩa, không phải API Spring AI. `reserve(...)` phải kiểm tra và trừ khả năng chi tiêu trong một thao tác atomic; nếu không đủ budget, nó ném exception nghiệp vụ và service không gọi model. `idempotencyKey` ngăn cùng một request bị reserve nhiều lần khi client retry.

Ví dụ điều phối một lần gọi:

```java
BudgetReservation reservation = budgetLedger.reserve(
    tenantId,
    userId,
    estimatedMaximumCost,
    requestId
);

try {
    ChatResponse response = chatClient.prompt()
        .user(question)
        .call()
        .chatResponse();

    Usage usage = response.getMetadata().getUsage();
    if (usage == null
            || usage.getPromptTokens() == null
            || usage.getCompletionTokens() == null) {
        budgetLedger.markPendingReconciliation(
            reservation, "Provider không trả đủ usage metadata");
    }
    else {
        BigDecimal actualCost = pricingService.calculate(
            modelId,
            usage.getPromptTokens(),
            usage.getCompletionTokens()
        );
        budgetLedger.settle(reservation, actualCost);
    }

    return response;
}
catch (ProviderOutcomeUnknownException exception) {
    // Nếu không biết provider đã xử lý request hay chưa, giữ reservation
    // để đối soát thay vì hoàn tiền ngay.
    budgetLedger.markPendingReconciliation(reservation, "Kết quả provider chưa rõ");
    throw exception;
}
```

`pricingService`, `budgetLedger` và `ProviderOutcomeUnknownException` là thành phần của ứng dụng. Trong code production, phân loại lỗi để chỉ `release(...)` khi biết chắc request chưa được gửi/không bị tính phí. Với timeout sau khi gửi request, trạng thái có thể chưa rõ; giữ reservation tạm thời và đối chiếu provider billing để tránh cho phép tiêu vượt quota. Các lỗi xác định chắc chắn không phát sinh provider usage có thể giải phóng reservation theo chính sách.

### 13. Quota theo user, tenant và toàn hệ thống

Một sản phẩm thường cần nhiều lớp budget:

| Phạm vi | Mục đích | Ví dụ |
| --- | --- | --- |
| User | Tránh một tài khoản chiếm hết quota nhóm | 100.000 token/ngày/user |
| Tenant / organization | Giới hạn mức tiêu thụ của khách hàng | 5 triệu token/tháng/tenant |
| Plan / subscription | Áp dụng quyền lợi theo gói | 2.000 request/tháng/gói Basic |
| Provider/model | Kiểm soát ngân sách cho từng upstream | 100 USD/ngày cho model premium |
| Global | Bảo vệ chi phí và khả năng vận hành toàn hệ thống | 1.000 USD/ngày toàn sản phẩm |

Request chỉ được phép nếu tất cả lớp quota liên quan đều còn đủ. Khi một user chạm quota cá nhân, không nên trừ quota của tenant nếu request chưa được gửi đi. Khi request được chấp nhận, cần reserve ở các phạm vi theo một quy tắc atomic hoặc có cơ chế bù trừ nếu một bước reserve thất bại.

### 14. Đọc token usage từ ChatResponse

Spring AI cung cấp `ChatResponseMetadata` với `Usage` và `RateLimit`. Khi dùng `ChatClient`, lấy `ChatResponse` để đọc metadata:

```java
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.metadata.Usage;

ChatResponse response = chatClient.prompt()
    .user(question)
    .call()
    .chatResponse();

Usage usage = response.getMetadata().getUsage();
if (usage != null) {
    Integer promptTokens = usage.getPromptTokens();
    Integer completionTokens = usage.getCompletionTokens();
    Integer totalTokens = usage.getTotalTokens();
}
```

`promptTokens` biểu diễn lượng token đầu vào, `completionTokens` biểu diễn token đầu ra, `totalTokens` là tổng theo metadata. Tên và độ chi tiết usage được chuẩn hóa, nhưng provider/model có thể không trả đủ mọi trường. Kiểm tra `response`, metadata và usage có sẵn trước khi ghi nhận; nếu không có dữ liệu, lưu trạng thái `UNKNOWN` hoặc chờ đối soát, không gán số 0.

Với tool-calling loop, Spring AI 2.1.0 mô tả usage trong response cuối có thể là usage cộng dồn qua các model call của cùng exchange. Tránh cộng thêm usage từng vòng lần nữa nếu response cuối đã chứa tổng cộng dồn, nếu không báo cáo sẽ bị đếm trùng.

### 15. Đọc rate limit metadata của provider

`ChatResponseMetadata.getRateLimit()` có thể cung cấp giới hạn và số dư do provider trả về:

```java
import java.time.Duration;

var rateLimit = response.getMetadata().getRateLimit();

Long requestsRemaining = rateLimit.getRequestsRemaining();
Long tokensRemaining = rateLimit.getTokensRemaining();
Duration requestsReset = rateLimit.getRequestsReset();
Duration tokensReset = rateLimit.getTokensReset();
```

Thông tin này phản ánh quota/rate limit của tài khoản provider, không phải quota của user trong sản phẩm. Spring AI chỉ expose các header/metadata mà implementation provider hỗ trợ. Nếu dữ liệu không có, `getRateLimit()` có thể trả `EmptyRateLimit` với accessor trả 0; cần kiểm tra `instanceof EmptyRateLimit` để phân biệt “provider không cung cấp dữ liệu” với “quota thực sự còn 0”.

Provider metadata hữu ích để cập nhật dashboard, cảnh báo hoặc điều chỉnh routing. Không dựa duy nhất vào giá trị sau response để admission control request hiện tại; ứng dụng vẫn cần rate limit và budget của riêng mình trước khi gọi provider.

### 16. Trả lỗi khi vượt giới hạn

Chọn HTTP status và thông điệp phù hợp với nguyên nhân:

| Trường hợp | HTTP status gợi ý | Hành vi client |
| --- | --- | --- |
| Request rate vượt giới hạn | `429 Too Many Requests` | Chờ theo `Retry-After`, giảm tốc độ |
| Token/input vượt hard cap | `413 Payload Too Large` hoặc `400 Bad Request` | Giảm input hoặc chia nhỏ dữ liệu |
| User/tenant hết quota | `429` hoặc mã nghiệp vụ riêng theo API contract | Chờ kỳ quota mới hoặc nâng gói |
| Global budget bị khóa | `503 Service Unavailable` hoặc mã trạng thái sản phẩm | Thử lại sau khi dịch vụ mở lại |
| Concurrency đầy | `429` hoặc `503` | Thử lại sau, có backoff |
| Provider rate limit | Ánh xạ sang `429`/`503` theo lỗi upstream | Tôn trọng `Retry-After` nếu có |

Nếu biết thời điểm được phép thử lại, trả header `Retry-After`. Không trả thông tin chi tiết về quota của tenant khác hoặc ngân sách toàn hệ thống cho người dùng không có quyền.

### 17. Chống bypass rate limit và quota

Các lỗi triển khai thường gặp:

- Chỉ giới hạn theo IP, bỏ qua user/tenant đã xác thực.
- Dùng user ID hoặc tenant ID do client tự gửi làm key.
- Chỉ giới hạn endpoint chat nhưng bỏ qua endpoint batch, regenerate, upload hoặc streaming.
- Mỗi pod dùng một counter trong memory khiến người dùng có thể vượt limit bằng cách phân tán request.
- Retry ở nhiều tầng làm số lần gọi provider tăng theo cấp số nhân.
- Không tính tool loop, multi-candidate hoặc RAG retrieval vào ngân sách.
- Chỉ kiểm tra budget sau response, không reserve trước.
- Cho phép client tự chọn model premium hoặc tăng `maxTokens` không giới hạn.
- Reconnect SSE tự động tạo lại request AI mới và phát sinh chi phí lần nữa.

Giới hạn phải được thực thi trên mọi đường gọi tạo chi phí. Dùng shared store cho các instance, idempotency key cho tác vụ có thể gửi lại và audit log để phát hiện pattern bất thường.

### 18. Chống lạm dụng với streaming và agent workflow

Streaming và agent có những dạng tiêu thụ riêng:

- Giới hạn số stream đang mở theo user, tenant và toàn hệ thống.
- Đặt maximum duration và maximum output token cho mỗi stream.
- Hủy upstream khi client disconnect nếu transport hỗ trợ.
- Không tự động gọi lại model khi browser reconnect nếu chưa xác định request/job ID.
- Giới hạn số bước, tool call và vòng lặp của agent.
- Giới hạn số request song song được tool phát ra.
- Đặt timeout và budget riêng cho từng tool có tính phí.
- Theo dõi usage tích lũy của toàn workflow, không chỉ model call cuối.

Một stream phát chậm vẫn giữ connection và tài nguyên. Vì vậy, concurrency và thời lượng tối đa quan trọng ngay cả khi token rate thấp.

### 19. Bảo vệ chi phí đa phương thức

Với ảnh, audio, video và PDF, byte size không tương đương chi phí model. Một ảnh nhỏ có thể được xử lý ở nhiều crop/patch; một PDF vài MB có thể có hàng trăm trang; audio dài có thể tính theo thời lượng hoặc audio token. Cần giới hạn:

- Số ảnh, tổng pixel và độ phân giải.
- Số trang PDF và số trang được render/gửi model.
- Audio duration, codec và sample rate.
- Video duration, frame rate và số frame được trích xuất.
- Tổng kích thước request và tổng số modality trong một lượt.
- Số lần chuyển đổi media và chi phí xử lý nội bộ.

Ước tính cost theo bảng giá của model/provider và modality cụ thể. Nếu chưa thể ước tính chính xác, dùng mức dự phòng bảo thủ hoặc từ chối loại request không có chính sách chi phí rõ ràng.

### 20. Cấu hình provider budget và cảnh báo billing

Quota của ứng dụng không giới hạn được khoản tiền mà provider có thể tính nếu API key bị lộ hoặc một đường gọi khác bỏ qua quota. Cần thêm biện pháp ở tài khoản provider:

- Dùng project, organization hoặc API key riêng cho từng môi trường.
- Tạo key có quyền tối thiểu và rotate khi nghi ngờ lộ.
- Thiết lập spending limit nếu provider hỗ trợ.
- Thiết lập billing alert ở các ngưỡng 50%, 75%, 90% và 100% ngân sách.
- Tách model đắt tiền khỏi key dùng cho tác vụ phổ thông nếu có thể.
- Theo dõi usage theo key/project/model để phát hiện tăng đột biến.
- Có kill switch để tạm ngừng tác vụ đắt hoặc model premium.

Billing alert thường không phải hard cap và có thể trễ so với usage thực tế. Đừng coi cảnh báo là cơ chế duy nhất để ngăn vượt chi phí.

### 21. Quan sát và phát hiện hành vi bất thường

Ghi nhận các chỉ số sau theo user/tenant/model/endpoint và khoảng thời gian:

| Metric | Dấu hiệu cần theo dõi |
| --- | --- |
| Request count | Tăng đột biến hoặc một user gọi liên tục |
| Input/output tokens | Prompt dài bất thường hoặc output luôn chạm cap |
| Estimated/actual cost | Chênh lệch lớn hoặc vượt ngân sách dự báo |
| 429 / 413 / quota rejection | Client liên tục thử vượt giới hạn |
| Concurrent requests/streams | Một tenant chiếm phần lớn capacity |
| Tool calls / agent steps | Vòng lặp hoặc fan-out bất thường |
| Retry count | Provider lỗi kéo dài hoặc retry storm |
| Provider rate limit remaining | Sắp chạm RPM/TPM của tài khoản upstream |

Log chỉ nên chứa ID, model, số token, số tiền ước tính và mã lỗi đã lọc. Không ghi API key, prompt đầy đủ hoặc dữ liệu cá nhân vào log metrics. Với dashboard, phân biệt số liệu ước tính, số liệu provider xác nhận và dữ liệu billing đã đối soát.

### 22. Kiểm thử rate limit, token cap và budget

Kiểm thử phải xác minh cả trường hợp hợp lệ và cách vượt giới hạn:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Request trong giới hạn | Được chấp nhận và reserve budget |
| Gửi burst vượt bucket | Request dư bị từ chối với `429` |
| Thay user ID trong body | Không thay đổi bucket vì key lấy từ principal server |
| Prompt vượt input cap | Bị từ chối trước khi gọi provider |
| Client yêu cầu output token quá cao | Server clamp hoặc từ chối theo policy |
| Budget không đủ | Không gọi provider, không tạo khoản usage mới |
| Hai request đồng thời cùng reserve | Không thể cùng tiêu vượt quota nhờ thao tác atomic |
| Provider trả usage | Reservation được reconcile với usage thực tế |
| Provider không trả usage | Ghi nhận trạng thái thiếu dữ liệu và đối soát sau |
| Tool loop vượt giới hạn | Workflow dừng trước khi tạo thêm model call |
| Multi-instance deployment | Rate limit nhất quán giữa các pod |
| Client reconnect stream | Không tạo request tính phí mới ngoài ý muốn |

Unit test nên mock clock, quota store và provider response để kiểm tra token bucket, budget reservation và reconciliation. Integration test nên chạy nhiều request song song qua nhiều instance hoặc shared Redis để xác minh giới hạn phân tán. Không dùng API thật có tính phí để tạo tải lớn.

### 23. Checklist triển khai

- [ ] Rate limit theo user/tenant/API key đã xác thực.
- [ ] Có IP/WAF limit ở lớp edge và trust proxy header đúng cách.
- [ ] Có giới hạn riêng cho endpoint chat, batch, upload, stream và tool workflow.
- [ ] Giới hạn byte, số phần tử, media, input token và output token.
- [ ] Token estimate tính cả system prompt, history, RAG context và tool schema.
- [ ] Có concurrency limit và queue có giới hạn.
- [ ] Model và mức `maxTokens` được server allowlist/clamp.
- [ ] Có cost estimate theo model/provider/modality.
- [ ] Reserve budget atomically trước khi gọi model.
- [ ] Reconcile với usage metadata sau response và xử lý trường hợp thiếu usage.
- [ ] Theo dõi provider `RateLimit` metadata khi implementation hỗ trợ.
- [ ] Retry, tool calls, candidate và agent loop đều có giới hạn.
- [ ] Có provider spending limit, billing alert và kill switch.
- [ ] Trả `429`/`413`/`503` cùng `Retry-After` phù hợp.
- [ ] Đã kiểm thử bypass, concurrency, multi-instance và race condition budget.

### Tài liệu tham khảo

- [Spring AI 2.1.0 — Chat Response Metadata, Usage và RateLimit](https://docs.spring.io/spring-ai/reference/api/usage-handling.html)
- [Spring Cloud Gateway 5.0 — RequestRateLimiter và Redis Token Bucket](https://docs.spring.io/spring-cloud-gateway/reference/spring-cloud-gateway-server-webflux/gatewayfilter-factories/requestratelimiter-factory.html)
- [OWASP API Security Top 10 — API4:2023 Unrestricted Resource Consumption](https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/)
- [OWASP Web Security Testing Guide — API Rate Limiting and Resource Consumption](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/16-API_Testing/06-API_Rate_Limiting_and_Resource_Consumption/)

### Tóm tắt

Chống lạm dụng AI cần phối hợp request rate limit, token cap, quota theo kỳ, spend budget và concurrency limit. Gateway Token Bucket chặn burst request; application service ước tính input/output, reserve ngân sách trước khi gọi model và reconcile bằng usage thực tế từ `ChatResponseMetadata`. Server phải xác định user/tenant từ principal đã xác thực, giới hạn batch, streaming, tool loop và modality, đồng thời cấu hình spending alert ở provider. Kết hợp kiểm thử bypass, race condition và multi-instance giúp giảm nguy cơ DoS, cạn quota và phát sinh chi phí ngoài dự kiến.
