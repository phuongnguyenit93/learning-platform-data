# Circuit breaker, giới hạn đồng thời và cơ chế dự phòng ở lớp ứng dụng

Một ứng dụng Spring Boot tích hợp mô hình AI thường gọi dịch vụ bên ngoài qua mạng. Provider có thể chậm, giới hạn tốc độ, tạm ngừng hoặc trả lỗi trong lúc ứng dụng đang có nhiều request đồng thời. Nếu mọi request tiếp tục gọi một dịch vụ đang lỗi, thread, connection, bộ nhớ và ngân sách token của ứng dụng có thể bị tiêu hao nhanh chóng.

Ở lớp ứng dụng, có thể kết hợp ba cơ chế để kiểm soát tình huống này: **circuit breaker** ngừng gọi tạm thời một provider có dấu hiệu lỗi; **bulkhead** giới hạn số request được phép chạy đồng thời; **fallback** chọn kết quả dự phòng phù hợp khi đường gọi chính không thể phục vụ. Với Spring AI, các cơ chế này thường được áp dụng quanh service gọi `ChatClient` hoặc `ChatModel`, bằng Resilience4j và cấu hình Spring Boot.

Các cơ chế cần phối hợp với timeout, retry, rate limit, phân loại lỗi và kiểm soát side effect. Một fallback không được che giấu lỗi bảo mật hoặc làm suy yếu quy tắc nghiệp vụ chỉ để trả về một chuỗi thành công.

## 1. Vì sao cần bảo vệ lời gọi mô hình AI?

Một request AI có thể tồn tại lâu hơn một request CRUD thông thường. Thời gian xử lý gồm truyền prompt, chờ provider, suy luận, gọi tool, truy xuất tài liệu và truyền nội dung trả về. Nếu provider chậm, request của người dùng có thể giữ thread và connection trong thời gian dài.

Ví dụ, API hỗ trợ khách hàng nhận 100 request mỗi giây. Provider chính bắt đầu phản hồi chậm từ 2 giây lên 20 giây. Nếu ứng dụng tiếp tục nhận tất cả request, số request đang chờ tăng lên, thread pool bị chiếm, hàng đợi phình to và các API khác trong cùng service cũng có thể bị ảnh hưởng.

Các tình huống thường gặp:

- Provider trả `429 Too Many Requests` vì vượt giới hạn RPM hoặc TPM.
- Provider trả `5xx`, timeout hoặc lỗi kết nối.
- Một model cụ thể chậm bất thường dù provider vẫn hoạt động.
- Nhiều người dùng cùng gửi yêu cầu dài, làm cạn connection hoặc thread.
- Model chính gặp sự cố nhưng có model dự phòng đáp ứng cùng hợp đồng nghiệp vụ.
- Một số tác vụ không thể trả lời ngay và cần dùng cache, hàng đợi hoặc người xử lý.

Nếu không có cơ chế bảo vệ, một lỗi bên ngoài có thể lan thành lỗi toàn ứng dụng. Circuit breaker, bulkhead và fallback giúp giới hạn phạm vi ảnh hưởng, nhưng mỗi cơ chế giải quyết một vấn đề riêng.

## 2. Phân biệt các cơ chế bảo vệ

| Cơ chế | Câu hỏi nó trả lời | Hành vi chính |
|---|---|---|
| Timeout | Một request được phép chờ bao lâu? | Hủy hoặc kết thúc chờ khi vượt thời gian cho phép |
| Retry | Có nên thử lại một lỗi tạm thời? | Gọi lại có giới hạn, thường kèm backoff |
| Circuit breaker | Provider có đang lỗi đủ nhiều để tạm ngừng gọi? | Mở mạch và từ chối các lời gọi mới trong một khoảng thời gian |
| Bulkhead | Bao nhiêu request được chạy đồng thời? | Giới hạn concurrency và từ chối hoặc chờ khi hết permit |
| Rate limiter | Bao nhiêu request được gửi trong một khoảng thời gian? | Cấp permit theo chu kỳ hoặc quota |
| Fallback | Nếu đường chính không phục vụ được thì ứng dụng trả gì? | Chọn provider phụ, cache, kết quả suy giảm an toàn hoặc trạng thái chờ |

Không dùng một cơ chế để thay thế cơ chế khác. Circuit breaker không giới hạn số request đang chạy đồng thời. Bulkhead không tự phát hiện provider lỗi. Rate limiter giới hạn tốc độ theo thời gian, không nhất thiết giới hạn số lời gọi đang chạy. Fallback cũng không sửa được nguyên nhân khiến provider gặp sự cố.

## 3. Circuit breaker hoạt động như thế nào?

Circuit breaker của Resilience4j có ba trạng thái hoạt động chính:

| Trạng thái | Ý nghĩa | Hành vi |
|---|---|---|
| `CLOSED` | Provider đang được xem là hoạt động bình thường | Cho phép request đi qua và ghi nhận kết quả |
| `OPEN` | Tỷ lệ lỗi hoặc lời gọi chậm vượt ngưỡng | Từ chối lời gọi mới ngay, thường ném `CallNotPermittedException` |
| `HALF_OPEN` | Đã hết thời gian chờ sau khi mở mạch | Chỉ cho một số ít request thăm dò đi qua để kiểm tra phục hồi |

Nếu các request thăm dò trong `HALF_OPEN` đạt yêu cầu, circuit breaker trở lại `CLOSED`. Nếu lỗi hoặc chậm tiếp tục vượt ngưỡng, nó trở lại `OPEN`.

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Tỷ lệ lỗi hoặc lời gọi chậm vượt ngưỡng
    OPEN --> HALF_OPEN: Hết thời gian chờ
    HALF_OPEN --> CLOSED: Các request thăm dò thành công
    HALF_OPEN --> OPEN: Request thăm dò tiếp tục lỗi
```

Resilience4j có thêm các trạng thái đặc biệt như `METRICS_ONLY`, `DISABLED` và `FORCED_OPEN`, hữu ích cho quan sát hoặc vận hành có chủ đích.

### 3.1. Sliding window và ngưỡng mở mạch

Circuit breaker ghi nhận kết quả theo cửa sổ trượt:

- **Count-based:** xem xét N lời gọi gần nhất.
- **Time-based:** xem xét kết quả trong N giây gần nhất.

Chỉ khi có đủ `minimumNumberOfCalls`, circuit breaker mới tính tỷ lệ lỗi hoặc tỷ lệ lời gọi chậm. Ví dụ, với `minimumNumberOfCalls: 10`, chín lỗi đầu tiên chưa đủ để tính tỷ lệ và mở mạch.

Các tham số thường dùng:

| Thuộc tính | Tác dụng |
|---|---|
| `slidingWindowType` | Chọn cửa sổ theo số lượng hoặc thời gian |
| `slidingWindowSize` | Số lời gọi hoặc số giây được xem xét |
| `minimumNumberOfCalls` | Số lời gọi tối thiểu trước khi đánh giá tỷ lệ |
| `failureRateThreshold` | Ngưỡng phần trăm lỗi để mở mạch |
| `slowCallRateThreshold` | Ngưỡng phần trăm lời gọi chậm để mở mạch |
| `slowCallDurationThreshold` | Thời gian từ đó một lời gọi được xem là chậm |
| `waitDurationInOpenState` | Thời gian giữ mạch ở trạng thái `OPEN` |
| `permittedNumberOfCallsInHalfOpenState` | Số request thăm dò được phép ở `HALF_OPEN` |

Circuit breaker có thể mở vì tỷ lệ lỗi cao hoặc vì tỷ lệ lời gọi chậm cao. Điều này hữu ích khi provider chưa trả lỗi nhưng đã phản hồi chậm đến mức làm ảnh hưởng trải nghiệm và tài nguyên ứng dụng.

### 3.2. Lỗi nào nên được tính vào circuit breaker?

Mặc định, Resilience4j xem exception là lỗi. Ứng dụng cần phân biệt lỗi provider với lỗi nghiệp vụ:

- Có thể tính là lỗi provider: timeout mạng, lỗi kết nối, `5xx`, hoặc lỗi tạm thời đã được adapter chuyển thành exception riêng.
- Thường không nên tính là lỗi provider: dữ liệu đầu vào không hợp lệ, người dùng không có quyền, policy từ chối hoặc lỗi validation nghiệp vụ.
- `BulkheadFullException` là tín hiệu ứng dụng đang chủ động từ chối tải vì hết permit; thường không nên tính nó như một lần provider thất bại.

Có thể cấu hình `ignoreExceptions` để các exception không ảnh hưởng đến tỷ lệ thành công/thất bại. Nếu dùng `recordExceptions`, lưu ý rằng các exception không nằm trong danh sách có thể được tính là thành công trừ khi được ignore. Vì vậy, chỉ dùng whitelist khi đã xác định đầy đủ các loại exception của adapter.

## 4. Bulkhead: giới hạn số request đồng thời

Bulkhead chia tài nguyên thành các vùng độc lập để một nhóm request không chiếm hết tài nguyên của nhóm khác. Với AI provider, bulkhead giới hạn số lời gọi đang chạy đồng thời tới một model hoặc endpoint.

Resilience4j cung cấp hai loại chính:

| Loại | Cách hoạt động | Phù hợp với |
|---|---|---|
| Semaphore bulkhead | Cấp một số permit cố định; lời gọi vượt giới hạn bị từ chối hoặc chờ tối đa `maxWaitDuration` | Lời gọi đồng bộ hoặc luồng đã được quản lý bởi runtime |
| Thread-pool bulkhead | Chạy tác vụ trên thread pool riêng với hàng đợi có giới hạn | Tách biệt tác vụ blocking/async khỏi thread xử lý request chính |

Ví dụ, `maxConcurrentCalls: 8` nghĩa là tối đa tám lời gọi đồng thời trong một instance bulkhead của tiến trình. Khi không còn permit, lời gọi mới có thể nhận `BulkheadFullException` nếu `maxWaitDuration` bằng 0.

Bulkhead là giới hạn theo instance trong bộ nhớ của mỗi JVM. Nếu ứng dụng chạy bốn pod và mỗi pod có tám permit, tổng số lời gọi có thể đồng thời lên đến khoảng 32. Nếu cần giới hạn toàn bộ hệ thống theo quota của một tài khoản provider, cần thêm rate limit hoặc cơ chế điều phối phân tán.

Không đặt `maxConcurrentCalls` chỉ dựa trên số thread có sẵn. Cần xem giới hạn đồng thời của provider, connection pool, thời gian phản hồi, kích thước prompt, chi phí và mức tải của các endpoint khác.

## 5. Rate limiter, timeout và retry phối hợp với circuit breaker

### 5.1. Rate limiter không phải bulkhead

Rate limiter kiểm soát số lần gọi được phép trong một khoảng thời gian. Ví dụ, `limitForPeriod: 20` và `limitRefreshPeriod: 1s` cho phép tối đa 20 permit mỗi giây theo chu kỳ cấu hình. Nó không bảo đảm chỉ có 20 request đang chạy cùng lúc; nếu mỗi request mất nhiều giây, số request đồng thời vẫn có thể cao.

Dùng rate limiter khi provider công bố quota RPM/TPM hoặc ứng dụng cần chia quota giữa người dùng/tenant. Đặt thêm bulkhead để giới hạn concurrency.

### 5.2. Timeout phải đặt ở HTTP client hoặc tầng async phù hợp

Circuit breaker có thể ghi nhận một lời gọi chậm, nhưng bản thân nó không tự dừng lời gọi đang chạy. Cần cấu hình connect timeout và response/read timeout ở HTTP client dùng bởi Spring AI provider.

`TimeLimiter` của Resilience4j phù hợp với `CompletionStage`/`CompletableFuture` và các luồng bất đồng bộ được hỗ trợ. Với Reactor, có thể dùng timeout operator. Không giả định bọc một lời gọi đồng bộ đang block bằng `TimeLimiter` sẽ tự dừng được thao tác mạng bên dưới.

Timeout cần tương thích với thời gian xử lý hợp lệ của tác vụ. Một request phân tích dài có thể cần thời gian khác một tác vụ phân loại ngắn. Nên đặt timeout theo profile tác vụ và giới hạn tổng thời gian request.

### 5.3. Retry chỉ dành cho lỗi tạm thời

Retry có thể hữu ích khi gặp timeout ngắn, lỗi mạng hoặc `5xx` tạm thời. Không retry vô hạn và không retry lỗi không thể tự hết như `400`, `401`, `403`, lỗi schema cố định hoặc policy từ chối.

Với `429`, kiểm tra `Retry-After` hoặc quota reset của provider nếu có. Thử lại ngay lập tức có thể làm tình hình tệ hơn. Dùng exponential backoff, jitter và giới hạn số lần thử.

`maxAttempts: 2` của Resilience4j bao gồm lần gọi ban đầu và một lần thử lại. Nếu mỗi tầng trong hệ thống đều tự retry, số request thực tế có thể nhân lên; cần tính tổng retry budget giữa gateway, SDK, HTTP client và service.

### 5.4. Thứ tự các resilience aspects

Khi dùng annotation Resilience4j, thứ tự mặc định của các aspect là:

```text
Retry(
  CircuitBreaker(
    RateLimiter(
      TimeLimiter(
        Bulkhead(function)
      )
    )
  )
)
```

Với thứ tự này, retry nằm ngoài circuit breaker nên mỗi lần thử đi qua circuit breaker. Nếu cần thứ tự khác, có thể cấu hình aspect order hoặc dùng functional composition. Khi nhiều annotation cùng áp dụng lên một method, cần hiểu rõ aspect nào nhìn thấy exception hoặc fallback của aspect nào.

## 6. Thêm Resilience4j vào Spring Boot

Với ứng dụng Spring Boot 3, starter Resilience4j cung cấp annotation và AOP aspect cho `@CircuitBreaker`, `@Bulkhead`, `@Retry`, `@RateLimiter` và `@TimeLimiter`.

Maven:

```xml
<dependency>
    <groupId>io.github.resilience4j</groupId>
    <artifactId>resilience4j-spring-boot3</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-aop</artifactId>
</dependency>
```

Gradle:

```groovy
dependencies {
    implementation 'io.github.resilience4j:resilience4j-spring-boot3'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'org.springframework.boot:spring-boot-starter-aop'
}
```

Ví dụ dùng Spring Boot 3. Với phiên bản Spring Boot khác, chọn starter Resilience4j tương thích và quản lý version bằng BOM hoặc dependency management của dự án; không trộn các dòng starter khác major.

## 7. Cấu hình circuit breaker và bulkhead

Ví dụ `application.yml`:

```yaml
resilience4j:
  circuitbreaker:
    instances:
      aiPrimary:
        registerHealthIndicator: true
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        slowCallRateThreshold: 60
        slowCallDurationThreshold: 8s
        waitDurationInOpenState: 20s
        permittedNumberOfCallsInHalfOpenState: 3
        ignoreExceptions:
          - com.example.ai.InvalidAiRequestException
          - com.example.ai.AiPolicyRejectedException
          - io.github.resilience4j.bulkhead.BulkheadFullException

  bulkhead:
    instances:
      aiPrimary:
        maxConcurrentCalls: 8
        maxWaitDuration: 0

  retry:
    instances:
      aiPrimary:
        maxAttempts: 2
        waitDuration: 250ms
        enableExponentialBackoff: true
        exponentialBackoffMultiplier: 2
        retryExceptions:
          - com.example.ai.TransientAiProviderException
        ignoreExceptions:
          - com.example.ai.InvalidAiRequestException
          - com.example.ai.AiPolicyRejectedException

  ratelimiter:
    instances:
      aiPrimary:
        limitForPeriod: 20
        limitRefreshPeriod: 1s
        timeoutDuration: 0
```

Các con số chỉ là điểm bắt đầu minh họa. Cần điều chỉnh theo latency thực tế, quota provider, thời gian xử lý từng tác vụ và tải của ứng dụng. `ignoreExceptions` dùng các exception nghiệp vụ do ứng dụng định nghĩa; adapter cần chuyển lỗi provider sang kiểu exception rõ ràng để chính sách retry và circuit breaker có thể phân loại đúng.

Nếu không cần rate limiting tại method này, có thể bỏ hẳn cấu hình `ratelimiter`. Không thêm `@RateLimiter` chỉ vì đã có block cấu hình.

## 8. Áp dụng annotation cho lời gọi ChatClient

Nên đặt resilience ở gateway chịu trách nhiệm gọi provider. Ví dụ:

```java
import io.github.resilience4j.bulkhead.annotation.Bulkhead;
import io.github.resilience4j.circuitbreaker.annotation.CircuitBreaker;
import io.github.resilience4j.retry.annotation.Retry;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;
import org.springframework.web.client.ResourceAccessException;

@Component
public class PrimaryAiGateway {

    private final ChatClient primaryChatClient;

    public PrimaryAiGateway(
            @Qualifier("primaryChatClient") ChatClient primaryChatClient) {
        this.primaryChatClient = primaryChatClient;
    }

    @Retry(name = "aiPrimary")
    @CircuitBreaker(name = "aiPrimary")
    @Bulkhead(name = "aiPrimary", type = Bulkhead.Type.SEMAPHORE)
    public String generate(String question) {
        try {
            return primaryChatClient.prompt()
                    .user(question)
                    .call()
                    .content();
        }
        catch (ResourceAccessException ex) {
            throw new TransientAiProviderException(
                    "Không thể kết nối provider AI chính", ex);
        }
    }
}
```

`TransientAiProviderException`, `InvalidAiRequestException` và `AiPolicyRejectedException` là các exception do ứng dụng định nghĩa. Trong dự án dùng WebClient, cần chuyển các lỗi kết nối tương ứng của WebClient sang nhóm exception nội bộ phù hợp. Không chuyển mọi exception thành lỗi tạm thời; lỗi xác thực, request hoặc policy phải giữ nguyên loại để không bị retry nhầm.

`@Retry` chỉ thử lại `TransientAiProviderException` theo cấu hình trên. `@CircuitBreaker` ghi nhận lỗi và lời gọi chậm; `@Bulkhead` giới hạn số lời gọi đồng thời. Để annotation có hiệu lực, method phải được gọi qua Spring proxy, thường là từ một bean khác. Gọi method được annotate từ method khác trong cùng instance (self-invocation) sẽ bỏ qua proxy AOP.

Các exception ứng dụng trong ví dụ có thể khai báo như sau:

```java
public class TransientAiProviderException extends RuntimeException {
    public TransientAiProviderException(String message) {
        super(message);
    }

    public TransientAiProviderException(String message, Throwable cause) {
        super(message, cause);
    }
}

public class InvalidAiRequestException extends RuntimeException {
    public InvalidAiRequestException(String message) {
        super(message);
    }
}

public class AiPolicyRejectedException extends RuntimeException {
    public AiPolicyRejectedException(String message) {
        super(message);
    }
}
```

Đặt mỗi class `public` trong file riêng theo quy tắc Java. Adapter provider cần chuyển các lỗi kết nối tạm thời sang `TransientAiProviderException`; lỗi request và policy phải được ánh xạ sang loại riêng hoặc giữ nguyên để không bị retry.

## 9. Cơ chế dự phòng ở lớp ứng dụng

Fallback là quyết định nghiệp vụ: khi provider chính không thể phục vụ, ứng dụng sẽ dùng nguồn nào hoặc trả trạng thái gì? Các lựa chọn phổ biến:

1. **Provider phụ:** gọi model khác đã được kiểm thử và được phép xử lý cùng loại dữ liệu.
2. **Cache:** trả kết quả cũ còn hiệu lực nếu cache key bao gồm tenant, dữ liệu nguồn, phiên bản prompt/model và thời hạn.
3. **Kết quả suy giảm an toàn:** trả thông báo trạng thái hoặc nội dung xác định, không giả vờ đã có kết quả AI.
4. **Hàng đợi/xử lý sau:** nhận yêu cầu, trả mã theo dõi và xử lý khi provider phục hồi.
5. **Chuyển người xử lý:** dùng khi tác vụ ảnh hưởng đến quyền lợi, tiền, tuân thủ hoặc dữ liệu quan trọng.

Không phải mọi lỗi đều nên kích hoạt fallback:

| Lỗi | Có nên fallback? | Lý do |
|---|---|---|
| Circuit breaker đang `OPEN` | Có thể | Provider chính đã bị tạm ngừng theo ngưỡng lỗi/chậm |
| Bulkhead hết permit | Có thể | Hệ thống đang chủ động giới hạn tải; có thể dùng queue hoặc provider khác nếu còn capacity |
| Timeout/5xx sau retry budget | Có thể | Lỗi tạm thời có thể được phục vụ bởi provider phụ |
| 429 | Tùy policy | Có thể chờ `Retry-After`, xếp hàng hoặc dùng provider khác nếu quota/dữ liệu cho phép |
| 400 hoặc options không hợp lệ | Không | Provider phụ có thể gặp cùng lỗi request |
| 401/403 | Thường không | Cần sửa credential hoặc quyền; fallback có thể che lỗi cấu hình hoặc vượt kiểm soát |
| Policy refusal/filtered | Không | Không chuyển provider để né quyết định an toàn |
| Người dùng không có quyền | Không | Đây là quyết định authorization của backend |
| Structured output không hợp lệ | Dùng repair có giới hạn hoặc xử lý nghiệp vụ riêng | Không nên coi đây là lỗi mạng và chuyển model liên tục |

### 9.1. Orchestrator gọi provider chính và dự phòng

Đặt gateway chính ở bean riêng để resilience annotation chạy qua proxy. Orchestrator ở bean khác sẽ phân loại exception và quyết định fallback:

```java
import io.github.resilience4j.bulkhead.BulkheadFullException;
import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class AiAnswerService {

    private final PrimaryAiGateway primaryGateway;
    private final ChatClient secondaryChatClient;

    public AiAnswerService(
            PrimaryAiGateway primaryGateway,
            @Qualifier("secondaryChatClient") ChatClient secondaryChatClient) {
        this.primaryGateway = primaryGateway;
        this.secondaryChatClient = secondaryChatClient;
    }

    public String answer(String question) {
        try {
            return primaryGateway.generate(question);
        }
        catch (CallNotPermittedException
                | BulkheadFullException
                | TransientAiProviderException ex) {

            return secondaryChatClient.prompt()
                    .system("""
                            Trả lời theo cùng chính sách nghiệp vụ của hệ thống.
                            Nếu không đủ dữ liệu, hãy nêu rõ phần chưa xác định.
                            """)
                    .user(question)
                    .call()
                    .content();
        }
    }
}
```

Đoạn mã minh họa fallback sang một `ChatClient` phụ đã được cấu hình trong Spring. Trong ứng dụng thực tế, client phụ cũng cần circuit breaker, bulkhead, timeout và giới hạn riêng; không để fallback gọi ngược về provider chính hoặc tạo vòng fallback vô hạn. Nếu provider phụ lỗi, hãy để lỗi được chuyển thành trạng thái `503 Service Unavailable`, thông báo chờ hoặc workflow xử lý sau.

Ví dụ chỉ fallback cho ba nhóm exception đã liệt kê. Không bắt `Exception` chung vì như vậy có thể fallback cả lỗi validation, authorization hoặc policy. Nếu ứng dụng dùng cache hoặc queue, hãy đặt chúng trong `FallbackService` riêng để có thể kiểm thử và quan sát độc lập.

### 9.2. Fallback không được làm mất hợp đồng nghiệp vụ

Provider phụ cần đáp ứng các điều kiện tối thiểu:

- Hỗ trợ capability cần thiết của tác vụ, chẳng hạn JSON schema, tool calling hoặc image input.
- Nhận cùng schema đầu ra hoặc có adapter chuyển đổi sang DTO chung.
- Áp dụng cùng system policy, validation và kiểm soát dữ liệu.
- Được phép xử lý dữ liệu theo region, retention và hợp đồng đã chọn.
- Có capacity riêng để không bị quá tải khi provider chính gặp sự cố.

Không dùng provider phụ có mức bảo vệ thấp hơn chỉ để tăng tỷ lệ trả lời thành công. Không coi kết quả model phụ là đã xác minh; vẫn phải parse, validate và kiểm tra nghiệp vụ như kết quả từ model chính.

### 9.3. Không retry side effect

Một lần gọi model có thể kích hoạt tool hoặc quy trình phía sau. Nếu retry toàn bộ workflow, tool có thể được thực thi nhiều lần, ví dụ tạo đơn, gửi email, hoàn tiền hoặc cập nhật trạng thái.

Tách bước sinh đề xuất khỏi bước thực hiện hành động. Dùng idempotency key, transaction và kiểm tra quyền ở backend. Chỉ thực hiện side effect sau khi kết quả đã qua validation và bước xác nhận cần thiết. Circuit breaker và retry không thay thế idempotency.

## 10. Dùng Bulkhead và CircuitBreaker với streaming/reactive

Với `ChatClient.stream()` hoặc `StreamingChatModel`, request trả về `Flux`. Nếu ứng dụng dùng WebFlux, có thể thêm dependency `resilience4j-reactor` để dùng operator reactive thay cho việc block luồng.

Gradle:

```groovy
dependencies {
    implementation 'io.github.resilience4j:resilience4j-reactor'
}
```

Ví dụ dùng operator:

```java
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.reactor.bulkhead.operator.BulkheadOperator;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.reactor.circuitbreaker.operator.CircuitBreakerOperator;
import reactor.core.publisher.Flux;

public Flux<String> streamAnswer(
        String question,
        CircuitBreaker circuitBreaker,
        Bulkhead bulkhead) {

    return chatClient.prompt()
            .user(question)
            .stream()
            .content()
            .transformDeferred(BulkheadOperator.of(bulkhead))
            .transformDeferred(CircuitBreakerOperator.of(circuitBreaker));
}
```

`chatClient`, `circuitBreaker` và `bulkhead` được inject hoặc lấy từ registry đã cấu hình. Thứ tự operator có ý nghĩa: trong ví dụ, circuit breaker bao quanh publisher đã áp dụng bulkhead. Hãy chọn thứ tự theo cách muốn ghi nhận lỗi và giới hạn tài nguyên. Khi dùng reactive operator, lỗi có thể xuất hiện khi subscriber tiêu thụ stream; cần đặt fallback bằng các operator reactive như `onErrorResume` và chỉ xử lý đúng loại exception.

Không gọi `.block()` trong WebFlux request path chỉ để áp dụng annotation đồng bộ. Với stream, cần kiểm thử cancel khi client ngắt kết nối, backpressure, timeout và trường hợp provider phát một phần nội dung rồi lỗi. Nếu đã gửi một số chunk cho client, fallback không thể âm thầm thay toàn bộ stream bằng câu trả lời khác mà không tạo nội dung lặp hoặc thay đổi thứ tự.

## 11. Circuit breaker không phải là timeout

Circuit breaker ghi nhận duration và có thể mở mạch khi tỷ lệ lời gọi chậm vượt ngưỡng. Nó không hủy một lời gọi đang chờ provider. Hãy cấu hình timeout ở tầng HTTP client mà starter Spring AI đang sử dụng.

Với tác vụ bất đồng bộ dùng `CompletableFuture`, có thể cân nhắc `TimeLimiter` cùng thread-pool bulkhead. Với Reactor, dùng timeout operator:

```java
import java.time.Duration;

return chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .timeout(Duration.ofSeconds(30));
```

Ví dụ 30 giây chỉ minh họa. Tác vụ dài cần timeout lớn hơn và có thể cần trả job ID để client theo dõi thay vì giữ kết nối HTTP mở quá lâu.

Đặt timeout ở nhiều tầng sao cho hợp lý: connect timeout, response timeout, tổng deadline của ứng dụng và timeout phía client. Tổng thời gian retry cùng backoff phải nằm trong deadline mà người dùng chấp nhận.

## 12. Cô lập theo provider và loại tác vụ

Không nên dùng một circuit breaker và bulkhead chung cho mọi model. Một provider chậm không nên làm ngừng một provider khác đang hoạt động bình thường.

Có thể tạo instance riêng:

| Instance | Dùng cho |
|---|---|
| `aiPrimary` | Model chính cho hội thoại |
| `aiSecondary` | Provider phụ |
| `aiEmbedding` | API embedding |
| `aiSpeech` | Text-to-Speech hoặc Speech-to-Text |
| `aiBatchAnalysis` | Tác vụ phân tích dài, không tương tác trực tiếp |

Ngoài provider, có thể tách bulkhead theo nhóm tác vụ nếu chúng có đặc tính tài nguyên khác nhau. Ví dụ, phân loại ngắn có thể có concurrency cao; phân tích tài liệu dài nên có concurrency thấp và hàng đợi riêng.

Tên instance phải có số lượng hữu hạn và được quản lý bởi cấu hình. Không tạo circuit breaker động cho từng user ID hoặc từng request vì sẽ tạo quá nhiều instance, tăng bộ nhớ và làm metric khó kiểm soát.

## 13. Observability và vận hành

Khi dùng Resilience4j với Spring Boot Actuator, có thể quan sát health indicator và metric của circuit breaker, bulkhead, retry và rate limiter. Các metric hữu ích gồm:

- Trạng thái circuit breaker: `CLOSED`, `OPEN`, `HALF_OPEN`.
- Số lời gọi thành công, thất bại, chậm và bị từ chối.
- Tỷ lệ lỗi và slow-call rate theo cửa sổ.
- Số permit bulkhead đang dùng, còn trống và số lần bị từ chối.
- Số lần retry, số lần fallback và provider được chọn.
- Latency p50/p95, timeout, 429/5xx và chi phí token.

Ví dụ bật health indicator và chỉ expose endpoint cần thiết:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics
```

Không expose toàn bộ Actuator endpoint ra Internet. Bảo vệ endpoint quản trị bằng authentication và network policy. Cũng không dùng circuit breaker health indicator làm liveness probe duy nhất: khi provider ngoài bị lỗi, ứng dụng vẫn có thể đang sống và phục vụ các chức năng không phụ thuộc provider đó. Phân biệt readiness, liveness và trạng thái phụ thuộc bên ngoài.

Log nên có correlation ID, provider ID, model ID, tên resilience instance, trạng thái circuit breaker và loại exception. Không ghi API key, toàn bộ prompt, response hoặc dữ liệu cá nhân nếu không có mục đích và quyền lưu rõ ràng.

## 14. Kiểm thử circuit breaker, bulkhead và fallback

Không nên chỉ kiểm thử đường thành công. Dùng model giả hoặc HTTP stub để mô phỏng các trạng thái lỗi.

### 14.1. Kiểm thử trạng thái circuit breaker

Có thể tạo circuit breaker riêng trong unit test:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;

import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import org.junit.jupiter.api.Test;

class AiCircuitBreakerTest {

    @Test
    void opensAfterFailureThresholdIsReached() {
        CircuitBreakerConfig config = CircuitBreakerConfig.custom()
                .failureRateThreshold(50)
                .slidingWindowSize(4)
                .minimumNumberOfCalls(4)
                .waitDurationInOpenState(Duration.ofSeconds(2))
                .build();

        CircuitBreaker circuitBreaker = CircuitBreaker.of("testAi", config);

        for (int i = 0; i < 4; i++) {
            try {
                circuitBreaker.executeSupplier(() -> {
                    throw new TransientAiProviderException("Provider timeout");
                });
            }
            catch (TransientAiProviderException ignored) {
                // Test chủ động tạo lỗi provider.
            }
        }

        assertThat(circuitBreaker.getState())
                .isEqualTo(CircuitBreaker.State.OPEN);
    }
}
```

Với bốn lời gọi đều thất bại, failure rate là 100%, vượt ngưỡng 50% sau khi đủ bốn mẫu. Test này không gọi provider thật.

### 14.2. Kiểm thử bulkhead

Kiểm thử concurrency bằng một tác vụ giữ permit trong khi tác vụ thứ hai được gọi. Với `maxConcurrentCalls: 1` và `maxWaitDuration: 0`, lời gọi thứ hai phải bị từ chối bằng `BulkheadFullException`. Cần giải phóng latch trong `finally` để test không treo nếu assertion thất bại.

### 14.3. Kiểm thử fallback và phân loại lỗi

Các trường hợp tối thiểu:

- Provider chính thành công: không gọi provider phụ.
- Circuit breaker mở: không gọi provider chính, gọi fallback theo policy.
- Bulkhead hết permit: trả kết quả cache/queue hoặc provider phụ theo capacity.
- Timeout/5xx tạm thời: retry đúng số lần rồi mới fallback.
- 400, 401, 403 hoặc policy refusal: không tự động fallback sang model khác.
- Provider phụ cũng lỗi: trả trạng thái unavailable hoặc chuyển xử lý sau, không lặp vô hạn.
- Client hủy stream: subscription được cancel và tài nguyên được giải phóng.
- Tool hoặc side effect: retry không tạo giao dịch hay thông báo trùng.

Kiểm tra số lần gọi từng gateway, trạng thái circuit breaker, response HTTP và log/metric. Với integration test, dùng WireMock hoặc MockWebServer để giả lập latency, HTTP status và `Retry-After`.

## 15. Lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Nghĩ circuit breaker tự giới hạn concurrency | Nhiều request vẫn có thể chạy đồng thời khi mạch đóng | Dùng bulkhead riêng |
| Dùng bulkhead như rate limiter | Có thể vượt quota RPM/TPM dù concurrency thấp | Kết hợp rate limiter theo quota |
| Ghi mọi exception là lỗi provider | Request sai hoặc policy refusal làm circuit breaker mở oan | Phân loại exception và cấu hình ignore/record |
| Retry mọi lỗi | Tăng tải và lặp lại lỗi không thể tự hết | Chỉ retry lỗi tạm thời, số lần nhỏ |
| Fallback cho mọi exception | Có thể né policy hoặc che lỗi credential | Chỉ fallback với nhóm lỗi được phép |
| Dùng provider phụ không cùng capability | Output khác schema hoặc không xử lý được modality | Kiểm tra capability profile trước khi route |
| Một bulkhead chung cho mọi model | Một tác vụ dài chiếm hết permit của tác vụ ngắn | Cô lập theo provider và loại tác vụ |
| Quên self-invocation của AOP | Annotation không được áp dụng | Gọi method qua Spring bean proxy khác |
| Không tính tổng retry budget | Nhiều tầng retry nhân số lần gọi | Chỉ định một tầng sở hữu retry và đặt deadline tổng |
| Trả fallback giả như câu trả lời thật | Người dùng tin rằng kết quả đã được xác minh | Trả trạng thái suy giảm, cache có provenance hoặc yêu cầu người duyệt |
| Coi health indicator OPEN là ứng dụng chết | Orchestrator có thể restart service liên tục | Tách readiness/liveness khỏi trạng thái provider |

## 16. Checklist triển khai

- [ ] Đã xác định provider/model nào cần circuit breaker riêng.
- [ ] Đã chọn sliding window, minimum calls và failure/slow-call threshold theo dữ liệu thực tế.
- [ ] Đã phân loại exception provider, request, authorization và policy.
- [ ] Đã cấu hình timeout ở HTTP client hoặc reactive pipeline.
- [ ] Đã đặt bulkhead theo concurrency/quota và kiểm tra capacity toàn cụm.
- [ ] Đã tách rate limiter khỏi bulkhead.
- [ ] Đã giới hạn retry, backoff và tổng deadline.
- [ ] Đã kiểm tra thứ tự resilience aspects khi dùng nhiều annotation.
- [ ] Đã thiết kế fallback cho từng loại lỗi và không fallback để né policy.
- [ ] Đã kiểm tra provider phụ có cùng schema, capability và quyền xử lý dữ liệu.
- [ ] Đã dùng Spring proxy đúng cách, tránh self-invocation.
- [ ] Đã bảo vệ tool call và side effect bằng validation/idempotency.
- [ ] Đã kiểm thử trạng thái OPEN/HALF_OPEN, bulkhead full và provider phụ lỗi.
- [ ] Đã theo dõi metric, log, latency và chi phí mà không lộ dữ liệu nhạy cảm.
- [ ] Đã tách health, readiness và liveness cho dịch vụ phụ thuộc provider bên ngoài.

## Tài liệu tham khảo

- [Resilience4j – CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker)
- [Resilience4j – Getting Started with Spring Boot 3](https://resilience4j.readme.io/docs/getting-started-3)
- [Resilience4j – Bulkhead](https://resilience4j.readme.io/docs/bulkhead)
- [Resilience4j – Retry](https://resilience4j.readme.io/docs/retry)
- [Spring AI Reference – ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring Boot Reference – Actuator](https://docs.spring.io/spring-boot/reference/actuator/index.html)

## Kết luận

Trong ứng dụng Spring AI, hãy đặt circuit breaker, bulkhead và fallback quanh gateway gọi provider ở lớp ứng dụng. Circuit breaker ngừng gọi tạm thời khi tỷ lệ lỗi hoặc lời gọi chậm vượt ngưỡng; bulkhead giới hạn số lời gọi đồng thời; fallback chọn provider phụ, cache, queue hoặc trạng thái suy giảm an toàn. Kết hợp chúng với timeout, retry và rate limiter theo đúng vai trò, phân loại lỗi trước khi retry/fallback và chỉ thực hiện side effect sau khi kết quả đã được xác minh. Các giới hạn và chính sách phải được kiểm thử trên từng provider, model và loại tác vụ trước khi đưa vào production.
