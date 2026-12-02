# Kiểm thử giới hạn thời gian, thử lại và dự phòng

Một ứng dụng Spring Boot dùng Spring AI có thể chạy tốt khi provider phản hồi bình thường nhưng thất bại khi mạng chậm, model quá tải, rate limit xuất hiện hoặc một lần gọi kéo dài quá deadline. Các cơ chế timeout, retry và fallback giúp ứng dụng chịu lỗi tốt hơn, nhưng chỉ khi chúng được cấu hình có chủ đích và được kiểm thử ở đúng ranh giới.

Bài này tập trung vào kiểm thử ba hành vi:

- **Timeout:** ứng dụng dừng chờ khi lời gọi hoặc toàn bộ use case vượt thời gian cho phép.
- **Retry:** ứng dụng thử lại lỗi tạm thời theo số lần và khoảng chờ đã giới hạn.
- **Fallback:** ứng dụng chuyển sang phương án dự phòng khi provider chính không khả dụng và use case cho phép.

Các ví dụ sử dụng Spring AI 2.1.0, Java, JUnit 5 và Mockito. Một số provider dùng retry của Spring AI; provider khác dùng retry của SDK riêng. Phải xác định đúng integration trước khi viết test cho cấu hình.

## 1. Vì sao phải kiểm thử resilience?

Một lời gọi model là lời gọi mạng tới dịch vụ bên ngoài. Kết quả có thể bị ảnh hưởng bởi:

- Thời gian thiết lập kết nối hoặc nhận response.
- Provider quá tải, rate limit hoặc bảo trì.
- API key, project hoặc model không có quyền.
- Prompt/context quá lớn hoặc options không hợp lệ.
- SDK tự retry trong khi ứng dụng cũng retry.
- Client hủy stream sau khi provider đã bắt đầu xử lý.
- Provider đã hoàn thành request nhưng response bị mất trên đường về.

Nếu không kiểm thử các tình huống này, hệ thống có thể giữ HTTP connection quá lâu, retry vô hạn, tăng chi phí, gửi trùng thao tác hoặc trả lỗi không nhất quán.

## 2. Phân biệt các loại timeout

Không có một timeout duy nhất bao phủ mọi giai đoạn của request:

| Loại timeout | Phạm vi | Ví dụ tình huống |
|---|---|---|
| Connection timeout | Thời gian thiết lập kết nối tới provider | DNS, TCP hoặc TLS không hoàn tất |
| Response/read timeout | Thời gian chờ response hoặc dữ liệu tiếp theo | Provider nhận request nhưng phản hồi quá chậm |
| Request timeout | Thời gian tối đa cho một lần gọi theo client/provider SDK | Một lần generate vượt giới hạn cấu hình |
| Queue/admission timeout | Thời gian chờ lấy slot hoặc vào hàng đợi | Hệ thống đã hết concurrency permit |
| Overall deadline | Tổng thời gian cho toàn use case, gồm queue, các lần thử và backoff | Retry nhiều lần khiến request kéo dài quá lâu |
| Stream idle timeout | Khoảng thời gian tối đa không nhận chunk mới | Stream bị treo giữa hai chunk |

Timeout của provider client thường chỉ giới hạn một request ở tầng HTTP/SDK. Nó không nhất thiết bao gồm thời gian chờ queue, retry và backoff. Ứng dụng cần một deadline tổng thể phù hợp với SLA của API.

Ví dụ, nếu API có deadline 20 giây, không thể cấu hình ba lần gọi provider mỗi lần 15 giây rồi kỳ vọng request luôn hoàn tất trong 20 giây. Tổng ngân sách thời gian phải tính cả các lần gọi và thời gian chờ giữa chúng.

## 3. Cấu hình timeout và retry theo provider

Các integration Spring AI không dùng cùng một cơ chế retry. Một số dùng `RetryTemplate` của Spring AI; một số dùng retry tích hợp trong SDK chính thức của provider.

### 3.1. Ví dụ cấu hình OpenAI

OpenAI integration sử dụng OpenAI Java SDK. Có thể cấu hình request timeout và số lần retry:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      timeout: 10s
      max-retries: 1
```

`spring.ai.openai.timeout` giới hạn thời gian request theo OpenAI client; `spring.ai.openai.max-retries` điều khiển retry của SDK. Theo tài liệu Spring AI 2.1.0, giá trị mặc định được công bố cho OpenAI là timeout 60 giây và tối đa 3 lần retry. Các model-specific properties có thể ghi đè cấu hình chung nếu integration hỗ trợ.

Không giả định `spring.ai.retry.*` điều khiển retry của mọi provider. Tài liệu Retry của Spring AI phân biệt OpenAI/Anthropic/Amazon Bedrock dùng retry của SDK với các integration dùng retry support của Spring AI.

### 3.2. Ví dụ cấu hình integration dùng Spring AI RetryTemplate

Với các integration được tài liệu liệt kê là dùng `spring.ai.retry`, có thể đặt retry budget nhỏ hơn mặc định trong môi trường kiểm thử:

```yaml
spring:
  ai:
    retry:
      max-attempts: 2
      backoff:
        initial-interval: 100ms
        multiplier: 2
        max-interval: 500ms
      on-client-errors: false
```

`max-attempts` trong retry support này là số lần retry sau lần gọi đầu tiên. Giá trị `2` có thể tạo tối đa ba lần gọi. Mặc định trong tài liệu Spring AI 2.1.x là 10 lần retry, tức tối đa 11 lần gọi; không nên để mặc định dài như vậy trong test nhanh.

Retry support của Spring AI thử lại `TransientAiException` và `ResourceAccessException`. `NonTransientAiException` không được retry bởi cơ chế này. Danh sách integration hỗ trợ và cách ánh xạ HTTP status thay đổi theo provider; kiểm tra trang provider tương ứng trước khi áp dụng cấu hình.

### 3.3. Ghi lại cấu hình đang được kiểm thử

Một test resilience cần biết:

- Provider/model nào được gọi.
- Timeout ở tầng SDK/client là bao lâu.
- Retry do Spring AI hay SDK thực hiện.
- Số lần retry tối đa và backoff.
- Deadline tổng thể của use case.
- Circuit breaker hoặc fallback có đang hoạt động không.

Nếu không biết tầng nào đang retry, số lần request thực tế có thể cao hơn cấu hình mà test đang kiểm tra.

## 4. Tách provider khỏi logic nghiệp vụ để dễ kiểm thử

Application service nên phụ thuộc vào một interface nhỏ do ứng dụng định nghĩa. Ví dụ:

```java
public interface AnswerProvider {
    String generate(String prompt);
}
```

Adapter Spring AI hiện thực interface bằng `ChatClient`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Component;

@Component
public class SpringAiAnswerProvider implements AnswerProvider {

    private final ChatClient chatClient;

    public SpringAiAnswerProvider(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    @Override
    public String generate(String prompt) {
        return chatClient.prompt()
            .user(prompt)
            .call()
            .content();
    }
}
```

Các unit test cho retry/fallback có thể dùng fake `AnswerProvider` mà không khởi tạo Spring context hoặc gọi model thật. Adapter vẫn cần integration test riêng để xác minh timeout, HTTP mapping và cấu hình SDK.

## 5. Kiểm thử timeout ở application boundary

Unit test có thể dùng provider giả có thời gian phản hồi được kiểm soát để kiểm tra deadline của application service. Ví dụ dưới đây kiểm tra một wrapper dùng `Future.get(timeout, unit)`; nó không thay thế kiểm thử timeout ở HTTP client:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class DeadlineAnswerService implements AutoCloseable {

    private final AnswerProvider provider;
    private final ExecutorService executor = Executors.newCachedThreadPool();

    public DeadlineAnswerService(AnswerProvider provider) {
        this.provider = provider;
    }

    public String generate(String prompt, long timeoutMillis) {
        Future<String> future = executor.submit(
            () -> provider.generate(prompt));
        try {
            return future.get(timeoutMillis, TimeUnit.MILLISECONDS);
        }
        catch (TimeoutException ex) {
            future.cancel(true);
            throw new AiDeadlineExceededException(
                "AI request vượt quá deadline", ex);
        }
        catch (InterruptedException ex) {
            future.cancel(true);
            Thread.currentThread().interrupt();
            throw new AiRequestInterruptedException(
                "AI request bị gián đoạn", ex);
        }
        catch (java.util.concurrent.ExecutionException ex) {
            throw new AiProviderCallException(
                "AI provider call thất bại", ex.getCause());
        }
    }

    @Override
    public void close() {
        executor.shutdownNow();
    }
}
```

`AiDeadlineExceededException`, `AiRequestInterruptedException` và `AiProviderCallException` là exception do ứng dụng định nghĩa. Ví dụ này minh họa deadline ở tầng ứng dụng; việc `cancel(true)` chỉ gửi interrupt tới thread. Nó không bảo đảm SDK hoặc request HTTP đã dừng nếu implementation không hỗ trợ cancellation. Trong production, ưu tiên timeout của HTTP client/provider SDK và quản lý executor có vòng đời rõ ràng; không tạo executor mới cho từng request.

### 5.1. Unit test deadline với fake provider

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.util.concurrent.CountDownLatch;
import org.junit.jupiter.api.Test;

class DeadlineAnswerServiceTest {

    @Test
    void timesOutWhenProviderDoesNotReturnInTime() {
        AnswerProvider slowProvider = prompt -> {
            try {
                new CountDownLatch(1).await();
                return "never reached";
            }
            catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException("Fake provider interrupted", ex);
            }
        };

        try (DeadlineAnswerService service =
                new DeadlineAnswerService(slowProvider)) {
            assertThrows(AiDeadlineExceededException.class,
                () -> service.generate("test", 100));
        }
    }
}
```

Trong test hoàn chỉnh, hãy đóng executor sau test hoặc inject một executor do Spring quản lý để tránh giữ thread nền. Fake trên chờ interrupt nên `future.cancel(true)` có thể kết thúc tác vụ. Một fake không phản hồi interrupt có thể tiếp tục chạy sau khi test đã timeout; đó là một lý do cần test riêng hành vi cancellation.

## 6. Kiểm thử timeout ở HTTP/provider client

Test ở application boundary không chứng minh timeout của provider SDK được cấu hình đúng. Cần một test tích hợp adapter với HTTP server giả có thể trả response chậm.

Có thể dùng `MockWebServer` hoặc WireMock:

1. Khởi động mock server trên cổng động.
2. Cấu hình provider base URL trỏ vào mock server.
3. Đặt request timeout ngắn trong test profile.
4. Cho mock server trì hoãn response lâu hơn timeout.
5. Gọi adapter Spring AI thật.
6. Xác minh call thất bại do timeout trong thời gian dự kiến.
7. Kiểm tra số request thực tế để xác định SDK có retry hay không.

Ví dụ response chậm với OkHttp MockWebServer:

```java
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;

server.enqueue(new MockResponse()
    .setResponseCode(200)
    .setBody("{}")
    .setBodyDelay(2, TimeUnit.SECONDS));
```

Trong Spring test, có thể override provider base URL bằng `@DynamicPropertySource` hoặc một `ConnectionDetails` bean. Spring AI 2.1.0 OpenAI integration hỗ trợ cung cấp `OpenAiConnectionDetails` riêng; cách này hữu ích khi test với mock server hoặc OpenAI-compatible model server.

Không chỉ assert rằng một exception đã xảy ra. Hãy xác minh:

- Exception được ánh xạ thành timeout/retryable failure đúng cách.
- Tổng thời gian không vượt deadline test quá nhiều.
- Số request HTTP đúng với retry policy.
- Không có fallback ngoài dự kiến.
- Không ghi secret hoặc prompt nhạy cảm vào log.

Timeout test nên có tolerance hợp lý vì CI runner có độ trễ khác máy phát triển. Không đặt timeout test quá sát như 5 ms nếu mục tiêu là xác minh hành vi ở mức hàng trăm mili giây hoặc vài giây.

## 7. Kiểm thử retry bằng fake provider

Retry logic nên được kiểm thử bằng kết quả xác định, không phụ thuộc model sinh nội dung ngẫu nhiên. Một fake provider có thể thất bại một số lần rồi thành công:

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.ai.retry.TransientAiException;

class FlakyAnswerProvider implements AnswerProvider {

    private final AtomicInteger calls = new AtomicInteger();
    private final int failuresBeforeSuccess;

    FlakyAnswerProvider(int failuresBeforeSuccess) {
        this.failuresBeforeSuccess = failuresBeforeSuccess;
    }

    @Override
    public String generate(String prompt) {
        int attempt = calls.incrementAndGet();
        if (attempt <= failuresBeforeSuccess) {
            throw new TransientAiException("Provider tạm thời lỗi");
        }
        return "generated answer";
    }

    int callCount() {
        return calls.get();
    }
}
```

Test có thể xác minh số lần gọi:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.ai.retry.TransientAiException;
import org.springframework.core.retry.RetryPolicy;
import org.springframework.core.retry.RetryTemplate;

class RetryBehaviorTest {

    @Test
    void succeedsAfterTwoTransientFailures() {
        FlakyAnswerProvider provider = new FlakyAnswerProvider(2);

        RetryPolicy policy = RetryPolicy.builder()
            .maxRetries(2)
            .includes(TransientAiException.class)
            .delay(Duration.ofMillis(10))
            .multiplier(1)
            .maxDelay(Duration.ofMillis(10))
            .build();
        RetryTemplate retryTemplate = new RetryTemplate(policy);

        String result = retryTemplate.invoke(() -> provider.generate("hello"));

        assertEquals("generated answer", result);
        assertEquals(3, provider.callCount());
    }
}
```

Test dùng `RetryTemplate` với delay ngắn để chạy nhanh và xác minh số lần gọi. Trong test adapter, vẫn cần xác minh model integration đang sử dụng đúng retry mechanism và property tương ứng.

### 7.1. Kiểm thử RetryTemplate của Spring Framework

Các integration dùng retry support của Spring AI dựa trên `org.springframework.core.retry.RetryTemplate`. Có thể kiểm tra policy bằng một template có delay rất ngắn:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.ai.retry.TransientAiException;
import org.springframework.core.retry.RetryPolicy;
import org.springframework.core.retry.RetryTemplate;

AtomicInteger calls = new AtomicInteger();

RetryPolicy policy = RetryPolicy.builder()
    .maxRetries(2)
    .includes(TransientAiException.class)
    .delay(Duration.ofMillis(10))
    .multiplier(1)
    .maxDelay(Duration.ofMillis(10))
    .build();

RetryTemplate retryTemplate = new RetryTemplate(policy);

String value = retryTemplate.invoke(() -> {
    if (calls.incrementAndGet() < 3) {
        throw new TransientAiException("temporary failure");
    }
    return "ok";
});
```

Đoạn code xác minh policy có hai retry sau lần gọi đầu và thành công ở lần thứ ba. Nó kiểm thử `RetryTemplate` trực tiếp; test adapter riêng vẫn cần chứng minh integration đang dùng đúng template này.

### 7.2. Xác minh lỗi không được retry

Lỗi không thể khắc phục bằng cách gửi lại nguyên request không nên làm tăng số lần gọi:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;
import org.springframework.ai.retry.NonTransientAiException;

AtomicInteger calls = new AtomicInteger();

assertThrows(NonTransientAiException.class, () ->
    retryTemplate.invoke(() -> {
        calls.incrementAndGet();
        throw new NonTransientAiException("invalid request");
    })
);

assertEquals(1, calls.get());
```

Test này bảo đảm lỗi non-transient không bị retry bởi policy đã cấu hình. Cũng nên kiểm thử API key sai, model không tồn tại, request không hợp lệ và policy refusal theo mapping cụ thể của provider.

## 8. Kiểm thử HTTP 429, 5xx và Retry-After

Dùng mock HTTP server để điều khiển chuỗi response. Ví dụ:

| Lần gọi | Response | Kết quả mong đợi |
|---:|---|---|
| 1 | 503 Service Unavailable | Được retry nếu provider mapping coi đây là transient |
| 2 | 503 Service Unavailable | Được retry trong budget |
| 3 | 200 với response hợp lệ | Trả kết quả thành công |
| 1 | 401 Unauthorized | Dừng, không retry |
| 1 | 400 Invalid Request | Dừng, yêu cầu sửa request |
| 1 | 429 + `Retry-After` | Chờ theo chính sách nếu rate limit có thể phục hồi |
| 1 | 429 quota exhausted | Không retry liên tục; chuyển trạng thái quota |

Provider có thể dùng cùng HTTP status cho nhiều nguyên nhân. Test cần đặt đúng error body/provider code, không chỉ status code.

Nếu test `Retry-After`, ghi nhận thời điểm request tiếp theo và kiểm tra ứng dụng không gửi sớm hơn thời điểm provider yêu cầu. Không dùng `Thread.sleep` dài trong unit test; dùng clock/scheduler giả hoặc mock server cùng một khoảng chờ ngắn.

## 9. Kiểm thử fallback

Fallback là một provider hoặc kết quả dự phòng được dùng khi provider chính không thể phục vụ. Một policy an toàn thường chỉ fallback cho lỗi transient đã xác định, không fallback cho mọi exception.

Ví dụ application service với hai provider:

```java
import org.springframework.stereotype.Service;

@Service
public class FallbackAnswerService {

    private final AnswerProvider primary;
    private final AnswerProvider secondary;

    public FallbackAnswerService(
            @org.springframework.beans.factory.annotation.Qualifier("primaryAnswerProvider")
            AnswerProvider primary,
            @org.springframework.beans.factory.annotation.Qualifier("secondaryAnswerProvider")
            AnswerProvider secondary) {
        this.primary = primary;
        this.secondary = secondary;
    }

    public String answer(String prompt) {
        try {
            return primary.generate(prompt);
        }
        catch (AiProviderUnavailableException ex) {
            return secondary.generate(prompt);
        }
    }
}
```

`AiProviderUnavailableException` là exception domain do ứng dụng định nghĩa. Adapter chuyển `TransientAiException` hoặc lỗi transient tương ứng của SDK thành exception này; lỗi permanent được ánh xạ sang exception khác. Ví dụ:

```java
public class AiProviderUnavailableException extends RuntimeException {
    public AiProviderUnavailableException(String message) {
        super(message);
    }

    public AiProviderUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

```java
public class AiRequestRejectedException extends RuntimeException {
    public AiRequestRejectedException(String message) {
        super(message);
    }
}
```

Hai qualifier `primaryAnswerProvider` và `secondaryAnswerProvider` phải khớp với tên bean đã đăng ký trong ứng dụng. Có thể dùng `@Bean("primaryAnswerProvider")` và `@Bean("secondaryAnswerProvider")`, hoặc đổi giá trị `@Qualifier` theo tên bean thực tế.

Không fallback tự động cho:

- `NonTransientAiException` do request sai hoặc model không hỗ trợ.
- API key sai, thiếu quyền hoặc model không được bật.
- Moderation/content refusal.
- Structured output sai schema hoặc business validation thất bại.
- Lỗi lập trình không xác định.

Nếu provider chính đã nhận request nhưng response bị timeout, fallback có thể tạo thêm một lần sinh ảnh/text và phát sinh chi phí. Với thao tác có side effect, không fallback nếu chưa biết trạng thái thực thi hoặc chưa có idempotency.

### 9.1. Unit test fallback thành công

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import org.junit.jupiter.api.Test;
class FallbackAnswerServiceTest {

    @Test
    void usesSecondaryProviderAfterTransientPrimaryFailure() {
        AnswerProvider primary = mock(AnswerProvider.class);
        AnswerProvider secondary = mock(AnswerProvider.class);

        when(primary.generate("hello"))
            .thenThrow(new AiProviderUnavailableException("temporary outage", null));
        when(secondary.generate("hello"))
            .thenReturn("answer from secondary");

        var service = new FallbackAnswerService(primary, secondary);

        assertEquals("answer from secondary", service.answer("hello"));
        verify(primary).generate("hello");
        verify(secondary).generate("hello");
    }
}
```

### 9.2. Xác minh fallback không chạy với lỗi permanent

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import org.junit.jupiter.api.Test;

class FallbackAnswerServicePermanentFailureTest {

@Test
void doesNotFallbackForInvalidRequest() {
    AnswerProvider primary = mock(AnswerProvider.class);
    AnswerProvider secondary = mock(AnswerProvider.class);
    var service = new FallbackAnswerService(primary, secondary);

    when(primary.generate("bad prompt"))
        .thenThrow(new AiRequestRejectedException("invalid request"));

    assertThrows(AiRequestRejectedException.class,
        () -> service.answer("bad prompt"));

    verify(secondary, never()).generate("bad prompt");
}
}
```

Bộ test cũng cần xác minh điều gì xảy ra nếu secondary provider tiếp tục lỗi: exception phải được ánh xạ thành lỗi ứng dụng phù hợp, nguyên nhân primary có thể được lưu làm suppressed/cause hoặc trong trace, và hệ thống không tạo vòng fallback đệ quy.

## 10. Fallback phải tương thích về capability và dữ liệu

Hai provider không nhất thiết tạo kết quả tương đương. Trước khi chuyển sang provider dự phòng, hãy kiểm tra:

- Model dự phòng có hỗ trợ modality, context window và output format không.
- Structured output schema, tool definitions và options có được ánh xạ đúng không.
- Dữ liệu có được phép gửi sang provider dự phòng theo chính sách bảo mật không.
- Chi phí, latency và quota của provider dự phòng có nằm trong ngân sách không.
- Kết quả có cần ghi rõ provider/model đã sử dụng không.

Không dùng fallback để né moderation refusal hoặc safety policy. Nếu provider chính từ chối nội dung, ứng dụng phải xử lý refusal theo policy; không tự động gửi prompt sang provider khác để tìm một kết quả ít bị kiểm soát hơn.

## 11. Circuit breaker và fallback là hai cơ chế khác nhau

Circuit breaker theo dõi lỗi trong một khoảng thời gian và tạm ngừng gọi provider khi tỷ lệ lỗi vượt ngưỡng. Fallback chọn hành động thay thế khi provider chính không thể phục vụ.

| Cơ chế | Mục tiêu | Điều cần kiểm thử |
|---|---|---|
| Timeout | Giới hạn thời gian chờ | Request chậm bị dừng/đánh dấu đúng deadline |
| Retry | Thử lại lỗi có khả năng phục hồi | Attempt count, backoff và loại exception |
| Circuit breaker | Ngăn gọi provider đang lỗi liên tục | Chuyển OPEN, HALF_OPEN và CLOSED theo policy |
| Fallback | Dùng provider hoặc kết quả dự phòng | Chỉ chạy với lỗi đủ điều kiện và không lặp vô hạn |

Không nên đặt retry dài bên trong một circuit breaker mà không tính tổng thời gian. Circuit breaker cũng không tự bảo đảm fallback an toàn; ứng dụng phải quyết định loại lỗi nào được phép chuyển provider.

## 12. Kiểm thử streaming timeout và cancellation

Streaming có vòng đời dài hơn một response đồng bộ. Cần kiểm tra:

- Không có chunk đầu tiên trước thời hạn cho phép.
- Khoảng im lặng giữa hai chunk vượt stream idle timeout.
- Provider đóng kết nối giữa chừng.
- Client hủy subscription.
- Retry không phát lại nội dung đã gửi.
- Permit/connection được giải phóng khi complete, error hoặc cancel.

Nếu stream đã phát một phần nội dung rồi lỗi, không tự động retry và nối output mới vào stream cũ. Client có thể nhận nội dung trùng hoặc hai câu trả lời khác nhau. Kết thúc stream bằng error event có mã ổn định; nếu người dùng muốn thử lại, tạo request mới với request ID mới.

Một test Reactor có thể dùng `StepVerifier` để kiểm tra event, error và cancellation. Dùng `VirtualTimeScheduler` khi test operator timeout/backoff của Reactor để tránh chờ thời gian thật; tuy nhiên, timeout của HTTP SDK vẫn cần mock server hoặc integration test.

## 13. Kiểm thử idempotency và chi phí trùng

Timeout không chứng minh provider chưa xử lý request. Có thể provider đã tạo response nhưng client không nhận được. Khi retry hoặc fallback, hệ thống có thể tạo thêm output và chi phí.

Với tác vụ có side effect hoặc job tốn kém, hãy kiểm thử:

- Một `requestId` lặp lại có được nhận diện không.
- Một job đã hoàn tất có bị gửi lại khi worker restart không.
- Tool call hoặc giao dịch có được thực hiện hai lần không.
- Fallback có tạo thêm output sau khi provider chính đã hoàn tất không.
- Trạng thái job có phản ánh `PENDING`, `COMPLETED`, `FAILED` hoặc `UNKNOWN` khi response bị mất không.

Dùng idempotency key hoặc bảng trạng thái job có khóa duy nhất. Không chỉ dựa vào việc client gửi lại cùng prompt; hai request có nội dung giống nhau vẫn có thể là hai yêu cầu độc lập.

## 14. Ma trận kiểm thử tối thiểu

| Kịch bản | Hành vi mong đợi |
|---|---|
| Provider trả nhanh | Trả kết quả trong deadline |
| Provider phản hồi chậm hơn request timeout | Call thất bại theo timeout đã cấu hình |
| Provider phản hồi chậm nhưng trong deadline | Call hoàn tất bình thường |
| Lỗi transient rồi thành công | Retry đúng số lần, trả kết quả |
| Lỗi transient hết retry budget | Dừng và trả lỗi provider unavailable |
| Lỗi non-transient | Không retry |
| HTTP 429 có Retry-After | Chờ đúng policy hoặc trả throttled nếu deadline không đủ |
| HTTP 401/403 | Không retry và không fallback như outage |
| Provider chính timeout | Fallback chỉ khi policy cho phép |
| Provider chính refusal | Không fallback để né policy |
| Provider dự phòng cũng lỗi | Trả lỗi cuối cùng có cause/trace rõ |
| Circuit breaker OPEN | Không gọi provider chính; áp dụng fallback hoặc từ chối theo policy |
| Stream bị cancel | Giải phóng tài nguyên và không tự retry |
| Timeout sau khi provider đã xử lý | Không tạo side effect/job trùng |
| Retry và SDK retry cùng bật | Tổng số HTTP request không vượt budget dự kiến |

## 15. Phân biệt resilience test và chất lượng nội dung

Test timeout/retry/fallback kiểm tra hành vi vận hành: số lần gọi, thời gian chờ, trạng thái lỗi và provider được chọn. Chúng không chứng minh câu trả lời của model chính xác hoặc hữu ích.

Để đánh giá nội dung, Spring AI cung cấp `Evaluator`, `RelevancyEvaluator` và `FactCheckingEvaluator`. Có thể dùng chúng trong integration test cho RAG hoặc câu trả lời dựa trên tài liệu. Evaluator cũng là một model call và có thể không tất định; không dùng nó để thay thế test xác định cho timeout hoặc retry.

Một bộ test hoàn chỉnh nên tách:

- Unit test với fake provider cho policy và luồng điều khiển.
- Adapter test với mock HTTP server cho timeout, status code và retry thực tế.
- Integration test với provider thật ở môi trường có quota riêng.
- Evaluation test cho chất lượng câu trả lời và grounding.

## 16. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Test timeout nhưng request vẫn chạy nền | Hủy Future không dừng được SDK/client | Kiểm tra cancellation và cấu hình HTTP timeout thực tế |
| Test retry chờ quá lâu | Dùng backoff production trong unit test | Inject policy ngắn hoặc fake clock/scheduler |
| Số request nhiều hơn mong đợi | SDK và tầng ứng dụng cùng retry | Kiểm tra attempt budget ở mọi tầng |
| Fallback chạy với request sai | Bắt mọi `RuntimeException` | Chỉ fallback trên exception transient đã phân loại |
| Fallback gửi dữ liệu sang provider ngoài policy | Chưa kiểm tra data residency/consent | Kiểm tra provider capability và chính sách dữ liệu trước khi failover |
| Test qua nhưng production vẫn timeout | Chỉ mock provider, không test HTTP client | Bổ sung test slow-response với mock server |
| Client nhận câu trả lời lặp trong stream | Retry sau khi đã phát chunk | Kết thúc stream lỗi và tạo request mới |
| Chi phí tăng sau timeout | Provider đã xử lý request trước khi client timeout | Dùng idempotency/job state và theo dõi request ID |
| Test model yêu cầu exact text | Đầu ra không tất định | Kiểm tra cấu trúc, tiêu chí và trạng thái thay vì exact match |

## 17. Tự kiểm tra kiến thức

1. Phân biệt connection timeout, response timeout và overall deadline.
2. Vì sao timeout ở provider SDK không nhất thiết bao gồm thời gian retry và queue?
3. `spring.ai.retry.max-attempts` được tính như thế nào trong retry support của Spring AI?
4. Những provider integration nào có retry riêng của SDK?
5. Vì sao nên dùng fake provider để test số lần retry?
6. Khi nào cần mock HTTP server thay vì mock `ChatModel`?
7. Vì sao không fallback khi request sai hoặc bị moderation từ chối?
8. Circuit breaker khác retry và fallback như thế nào?
9. Vì sao timeout có thể dẫn tới tạo output hoặc side effect trùng?
10. Làm thế nào kiểm thử stream cancellation mà không chờ thời gian thật?
11. Resilience test khác evaluation test về chất lượng nội dung ra sao?

## Kết luận

Timeout, retry và fallback cần được kiểm thử ở cả tầng ứng dụng lẫn tầng provider client. Dùng fake provider để xác minh policy và số lần gọi; dùng mock HTTP server để kiểm tra timeout, status code và retry của adapter thật; dùng integration test có quota riêng để xác minh cấu hình provider. Retry chỉ áp dụng cho lỗi tạm thời, fallback chỉ áp dụng khi provider chính không khả dụng và provider dự phòng đáp ứng capability cùng chính sách dữ liệu. Hãy đặt deadline tổng thể, tránh retry chồng tầng, kiểm tra idempotency và không nối lại stream sau khi đã phát một phần nội dung.

## Tài liệu tham khảo

- [Spring AI 2.1.x – Retry](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/resilience/retry.html)
- [Spring AI 2.1.0 – OpenAI Chat Properties](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html)
- [Spring AI 2.1.0 – Anthropic Chat Properties](https://docs.spring.io/spring-ai/reference/api/chat/anthropic-chat.html)
- [Spring AI 2.1.0 – Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html)
- [Spring Framework 7 – Resilience Features](https://docs.spring.io/spring-framework/reference/core/resilience.html)
- [OkHttp MockWebServer](https://square.github.io/okhttp/5.x/mockwebserver/okhttp3.mockwebserver/)
