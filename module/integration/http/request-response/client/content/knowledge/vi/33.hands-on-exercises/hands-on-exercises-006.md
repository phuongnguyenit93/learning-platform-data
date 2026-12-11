# Thực hành retry thao tác ghi có idempotency key

## 1. Mục tiêu lab: mất response sau khi provider đã commit

Bạn đang xây dựng Order Service tích hợp với Billing API. Khi người dùng xác nhận đơn hàng, Order Service gửi một lệnh tạo payment:

```http
POST /v1/payments HTTP/1.1
Host: billing.example
Content-Type: application/json
Idempotency-Key: 5d7b1d9d-1e8a-4e2b-9e4d-9c1e9b1f7a21

{
  "orderId": "ORD-2026-0042",
  "amountMinor": 259900,
  "currency": "VND"
}
```

Billing đã ghi nhận payment thành công, nhưng response bị mất trên đường về do connection reset hoặc timeout. Order Service chỉ thấy lỗi I/O và không biết payment đã được tạo hay chưa.

Nếu client gửi lại POST với một operation identity mới, Billing có thể tạo payment thứ hai. Nếu client retry cùng operation bằng một **idempotency key ổn định**, provider có thể nhận ra đây là lần thử lại và trả lại kết quả đã lưu.

Lab này thực hành toàn bộ luồng:

1. Tạo một logical write operation và sinh idempotency key đúng một lần.
2. Giữ key cùng payload qua mọi HTTP attempts.
3. Cấu hình Spring `RestClient` để gọi provider.
4. Tạo fake provider ghi nhận side effect rồi cố ý ngắt connection trước response đầu tiên.
5. Retry có giới hạn, backoff và overall deadline.
6. Xác minh provider chỉ tạo một payment dù nhận nhiều HTTP attempts.
7. Kiểm thử key trùng payload khác, concurrent duplicate, deadline và lỗi không retry.
8. Xây metrics, log và runbook để vận hành.

**Đầu ra mong đợi**

Với một logical payment:

```text
HTTP attempt 1:
  Provider nhận POST
  Provider lưu payment + idempotency result
  Provider đóng connection trước khi gửi response
  Client nhận transport error

HTTP attempt 2:
  Client gửi lại cùng Idempotency-Key + cùng payload
  Provider tìm thấy kết quả đã lưu
  Provider trả lại payment receipt cũ

Kết quả:
  HTTP attempts             = 2
  Logical payment           = 1
  Provider side effects     = 1
  Client receives receipt   = yes
```

Đây là mục tiêu của **effectively-once business effect trong phạm vi idempotency contract**, không phải bảo đảm exactly-once delivery của mạng.

**Phạm vi module:** Bài thuộc chương **Bài tập tổng hợp** của `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, module thiết kế HTTP client tin cậy cho tích hợp dịch vụ: URI, headers, methods, responses, authentication, timeouts, retries, connection management; thực hành JDK HttpClient, Spring RestClient/WebClient, xử lý lỗi, quan sát và kiểm thử mạng bất thường.

## 2. Chuẩn bị môi trường và cấu trúc bài thực hành

### 2.1. Yêu cầu

- Java 17 trở lên.
- Spring Boot 3.x / Spring Framework 6.1 trở lên để dùng `RestClient`.
- Maven hoặc Gradle.
- JUnit 5.
- MockWebServer 4.x để mô phỏng response bị ngắt.
- Hiểu cơ bản HTTP POST, JSON, exception handling và UUID.

Lab dùng `RestClient` đồng bộ để nhìn rõ retry loop. Cùng nguyên tắc có thể triển khai với JDK `HttpClient` hoặc WebClient; phần mở rộng cuối bài yêu cầu chuyển sang reactive flow.

### 2.2. Dependencies minh họa

Với Maven, dependencies chính:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>com.squareup.okhttp3</groupId>
        <artifactId>mockwebserver</artifactId>
        <version>4.12.0</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Nếu project đã quản lý version bằng Spring Boot dependency management, giữ version Spring Boot của project. Dùng cùng major/minor compatibility của OkHttp/MockWebServer trong test dependencies.

### 2.3. Cấu trúc package gợi ý

```text
src/main/java/com/example/billing/
  BillingApplication.java
  client/
    PaymentClient.java
    PaymentCommand.java
    PaymentReceipt.java
    RetryPolicy.java
    Deadline.java
    RetryableTransportFailure.java

src/test/java/com/example/billing/
  client/
    PaymentClientIdempotencyTest.java
    FakeBillingDispatcher.java
```

Các đoạn code bên dưới là các file/snippet theo package minh họa. Bổ sung import, constructor, bean wiring và exception types còn thiếu theo project của bạn; không copy tất cả snippets vào một file duy nhất.

## 3. Bước 1 — Xác định logical operation trước khi gửi request

Idempotency key thuộc về **một logical business operation**, không thuộc về một HTTP attempt.

Ví dụ người dùng nhấn “Thanh toán” một lần:

```text
User action
   |
   v
Create PaymentCommand
   |
   +-- operationId = 5d7b...7a21
   +-- orderId = ORD-2026-0042
   +-- amount = 259900 VND
   |
   v
Persist pending payment operation
   |
   v
Call Billing API (attempt 1, 2, ...)
```

Tạo key một lần:

```java
import java.util.UUID;

public record PaymentCommand(
        UUID operationId,
        String orderId,
        long amountMinor,
        String currency) {

    public static PaymentCommand newPayment(
            String orderId,
            long amountMinor,
            String currency) {
        return new PaymentCommand(
                UUID.randomUUID(),
                orderId,
                amountMinor,
                currency);
    }
}
```

Khi command được tạo, persist `operationId` cùng business operation trước khi gọi provider. Nếu process restart sau khi Billing commit nhưng trước khi client nhận response, worker/recovery job phải đọc lại cùng operation record và dùng lại cùng `operationId`.

**Không tạo UUID mới trong vòng retry.** Nếu tạo key mới cho mỗi lần thử, provider xem đó là các payment độc lập.

### 3.1. Phân biệt operation ID, request ID và idempotency key

| Identifier | Vòng đời | Dùng để |
| --- | --- | --- |
| Logical operation ID | Một business command | Nhận diện nghiệp vụ và recovery |
| Idempotency key | Một logical write operation trong provider scope | Chống side effect trùng |
| HTTP attempt ID | Mỗi lần gửi request | Đếm, trace và chẩn đoán transport |
| Trace/correlation ID | Một trace hoặc request flow | Ghép logs/spans qua các services |

Một operation có thể có 3 HTTP attempt IDs nhưng vẫn chỉ một idempotency key. Trace ID có thể khác khi retry qua job khác; key phải lấy từ persisted operation.

### 3.2. Key cần đủ duy nhất và không mang dữ liệu bí mật

- UUID ngẫu nhiên hoặc identifier có entropy đủ cao thường phù hợp.
- Scope key theo merchant/account và operation/endpoint tại provider.
- Không dùng số thứ tự dễ đoán nếu endpoint công khai và key có thể bị đoán để truy xuất kết quả.
- Idempotency key không thay thế authentication/authorization.
- Không đưa key hoặc payload nhạy cảm vào metric labels; log có thể dùng hash/truncated reference theo policy.

## 4. Bước 2 — Thiết kế contract idempotency ở provider

Client chỉ có thể dựa vào idempotency khi **provider thực thi contract đó**. Gửi header `Idempotency-Key` đến một API không hỗ trợ deduplication không làm POST tự nhiên an toàn.

Tên header, phạm vi key, status khi duplicate, response replay và retention là **contract của provider**. Không giả định mọi API đều dùng cùng tên header hoặc cùng semantics; xác nhận tài liệu/API agreement trước khi triển khai. Idempotency key cũng không phải một HTTP guarantee tự động từ TCP hay POST.

### 4.1. Contract tối thiểu

| Tình huống | Hành vi provider |
| --- | --- |
| Key chưa tồn tại | Tạo operation và lưu kết quả |
| Cùng key, cùng request fingerprint, đã hoàn tất | Trả lại kết quả cũ |
| Cùng key, cùng fingerprint, đang xử lý | Chờ có giới hạn hoặc trả `202/409` kèm hướng tra cứu/retry |
| Cùng key, payload khác | Trả `409 Conflict`; không tạo side effect |
| Retry sau response bị mất | Trả receipt đã lưu |
| Key hết retention | Hành vi phải được định nghĩa rõ; client không được giả định key tồn tại mãi |

### 4.2. Fingerprint phải bao gồm ý nghĩa request

Provider nên xác định fingerprint từ:

- Merchant/tenant/account scope.
- Operation/HTTP method và endpoint semantics.
- Canonical payload hoặc payload hash.
- Các field ảnh hưởng side effect.

Không chỉ so sánh order ID nếu amount/currency/beneficiary cũng ảnh hưởng payment. Cùng key nhưng thay amount từ 259900 thành 2599000 phải bị conflict.

### 4.3. Bảng idempotency gợi ý

```sql
CREATE TABLE idempotency_record (
    merchant_id       VARCHAR(80)  NOT NULL,
    operation_name    VARCHAR(80)  NOT NULL,
    idempotency_key   VARCHAR(160) NOT NULL,
    request_hash      VARCHAR(128) NOT NULL,
    state             VARCHAR(20)  NOT NULL,
    response_status   INTEGER,
    response_body     TEXT,
    resource_id       VARCHAR(100),
    created_at        TIMESTAMP    NOT NULL,
    expires_at        TIMESTAMP    NOT NULL,
    PRIMARY KEY (
        merchant_id,
        operation_name,
        idempotency_key
    )
);
```

Unique key phải được enforce trong database, không chỉ bằng `SELECT` rồi `INSERT` ở application. Hai requests đồng thời có thể cùng đọc “chưa tồn tại”; unique constraint là lớp bảo vệ cuối cùng.

### 4.4. Side effect và idempotency record phải commit nhất quán

Nếu provider lưu idempotency record nhưng payment transaction rollback, record không được đánh dấu `COMPLETED`. Nếu payment commit nhưng idempotency record không commit, retry có thể tạo payment thứ hai.

Với side effect trong cùng database:

```text
BEGIN TRANSACTION
  INSERT idempotency_record (unique scoped key, IN_PROGRESS)
  INSERT payment
  UPDATE idempotency_record
    SET state = COMPLETED,
        response_status = 201,
        response_body = saved receipt
COMMIT
```

Các thao tác cần được bảo vệ bởi transaction/locking/unique constraint. Nếu payment thực hiện ở external processor, database transaction local không thể tự atomic với remote charge; dùng provider idempotency key ở processor, transactional outbox/saga và reconciliation.

### 4.5. Trạng thái IN_PROGRESS và duplicate đồng thời

Khi hai requests cùng key đến gần như đồng thời:

1. Một request thắng quyền tạo idempotency record.
2. Request còn lại gặp unique conflict/lock và đọc trạng thái hiện tại.
3. Nếu `COMPLETED`, trả response đã lưu.
4. Nếu `IN_PROGRESS`, trả response theo contract hoặc đợi có giới hạn.
5. Nếu request đầu chết giữa chừng, recovery policy xác định record có thể được tiếp tục hay cần đánh dấu retryable.

Không để `IN_PROGRESS` tồn tại vĩnh viễn. Cần lease/owner token, timeout, recovery job và state transition có kiểm soát.

## 5. Bước 3 — Tạo response ổn định để replay

Ví dụ receipt:

```json
{
  "paymentId": "PAY-900042",
  "orderId": "ORD-2026-0042",
  "status": "AUTHORIZED",
  "amountMinor": 259900,
  "currency": "VND"
}
```

Provider nên lưu status/body hoặc đủ dữ liệu để tái tạo response tương đương. Khi retry cùng key:

- Trả lại cùng resource/payment ID.
- Không gọi processor tạo charge mới.
- Không tăng side effect counter.
- Response có thể thêm header như `Idempotency-Replayed: true` nếu contract quy định.

Không nhất thiết byte-for-byte response phải giống nhau nếu headers như Date/request ID khác; **business result** phải ổn định theo contract.

## 6. Bước 4 — Tạo DTO và payload có thể replay

Client cần gửi cùng semantics ở mỗi attempt. Đừng serialize từ mutable object đã bị thay đổi giữa retries.

### 6.1. DTO

```java
import java.util.UUID;

public record PaymentReceipt(
        String paymentId,
        String orderId,
        String status,
        long amountMinor,
        String currency) {
}
```

### 6.2. Serialize một lần thành byte array

```java
byte[] requestBody = objectMapper.writeValueAsBytes(command);
String idempotencyKey = command.operationId().toString();
```

Giữ nguyên `requestBody` và `idempotencyKey` bên ngoài retry loop. `byte[]` có thể được gửi lại nhiều lần; `InputStream` hoặc publisher one-shot thường không replay được.

Nếu provider fingerprint dựa trên raw bytes, serialize một lần giúp payload bytes ổn định. Nếu provider canonicalize JSON, contract cần nói rõ các field/number/string semantics được hash như thế nào.

### 6.3. Không tái tạo payload từ trạng thái thay đổi

Tránh:

```java
for (int attempt = 1; attempt <= 3; attempt++) {
    command = command.withUpdatedTimestamp(Instant.now());
    byte[] body = objectMapper.writeValueAsBytes(command);
    send(body);
}
```

Payload khác nhau qua attempts có thể khiến provider trả `409` hoặc áp dụng một operation khác. Nếu business data thực sự thay đổi, tạo logical operation mới với key mới theo domain rules.

## 7. Bước 5 — Cấu hình RestClient cho Billing

Tạo một client được reuse theo lifecycle ứng dụng. Không khởi tạo `RestClient` mới trong mỗi attempt.

### 7.1. Cấu hình base URL và request factory

```java
import java.net.http.HttpClient;
import java.time.Duration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
class BillingClientConfiguration {

    @Bean
    HttpClient billingJdkHttpClient() {
        return HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(1))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }

    @Bean
    RestClient billingRestClient(
            RestClient.Builder builder,
            HttpClient billingJdkHttpClient) {
        JdkClientHttpRequestFactory requestFactory =
                new JdkClientHttpRequestFactory(
                        billingJdkHttpClient);
        requestFactory.setReadTimeout(Duration.ofSeconds(2));

        return builder
                .baseUrl("https://billing.example")
                .requestFactory(requestFactory)
                .defaultHeader("Accept", "application/json")
                .build();
    }
}
```

Đây là cấu hình ví dụ cho Spring Framework 6.1+. Trong project thật, lấy base URL từ externalized configuration và credentials từ secret/token provider. Không hardcode production host/secret trong source.

`connectTimeout` chỉ áp dụng khi phải thiết lập connection mới. `readTimeout` của request factory giới hạn chờ dữ liệu theo implementation; nó không thay thế overall deadline của logical operation. Kiểm tra semantics đúng với Spring/JDK version đang dùng.

### 7.2. Đặt deadline theo monotonic clock

Không dùng `Instant.now()` để đo elapsed timeout vì wall clock có thể nhảy. Dùng `System.nanoTime()`:

```java
import java.time.Duration;

public final class Deadline {
    private final long expiresAtNanos;

    private Deadline(Duration budget) {
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException(
                    "Deadline budget must be positive");
        }
        this.expiresAtNanos =
                System.nanoTime() + budget.toNanos();
    }

    public static Deadline after(Duration budget) {
        return new Deadline(budget);
    }

    public Duration remaining() {
        long nanos = expiresAtNanos - System.nanoTime();
        return Duration.ofNanos(Math.max(0, nanos));
    }

    public boolean expired() {
        return remaining().isZero();
    }
}
```

Với budget cực lớn, cần validate overflow khi cộng nanoseconds. Trong lab, deadline chỉ vài giây. Production nên tạo deadline một lần ở boundary của operation và truyền remaining budget xuyên các layers; không reset timeout cho mỗi retry.

### 7.3. Retry policy có giới hạn

```java
import java.time.Duration;

public record RetryPolicy(
        int maxAttempts,
        Duration initialBackoff,
        Duration maxBackoff) {

    public RetryPolicy {
        if (maxAttempts < 1) {
            throw new IllegalArgumentException(
                    "maxAttempts must be >= 1");
        }
        if (initialBackoff.isNegative()
                || initialBackoff.isZero()
                || maxBackoff.compareTo(initialBackoff) < 0) {
            throw new IllegalArgumentException(
                    "Invalid backoff range");
        }
    }
}
```

Giá trị lab:

```java
RetryPolicy policy = new RetryPolicy(
        3,
        Duration.ofMillis(50),
        Duration.ofMillis(500));
```

`maxAttempts = 3` nghĩa tổng cộng tối đa 3 HTTP attempts, gồm attempt đầu; không phải một attempt cộng thêm 3 retries.

## 8. Bước 6 — Phân loại lỗi được phép retry

Không retry mọi `ResourceAccessException`. Lỗi I/O có thể là connect refused/reset/timeout, nhưng cũng có thể là TLS trust error, DNS sai hoặc lỗi cấu hình.

### 8.1. Exception taxonomy tối thiểu

```java
import java.io.EOFException;
import java.net.ConnectException;
import java.net.SocketException;
import java.net.SocketTimeoutException;
import java.net.UnknownHostException;
import javax.net.ssl.SSLException;

final class TransportFailures {
    static boolean isRetryableTransportFailure(Throwable error) {
        for (Throwable cause = error;
             cause != null;
             cause = cause.getCause()) {
            if (cause instanceof UnknownHostException
                    || cause instanceof SSLException) {
                return false;
            }
            if (cause instanceof ConnectException
                    || cause instanceof SocketTimeoutException
                    || cause instanceof SocketException
                    || cause instanceof EOFException) {
                return true;
            }
        }
        return false;
    }
}
```

Đây là allowlist minh họa, không phải classifier portable hoàn hảo:

- `ConnectException` thường biểu thị TCP connect failure, gồm refused trên nhiều OS.
- `SocketTimeoutException` cần xem timeout xảy ra ở connect/read và overall deadline còn hay không.
- `SocketException` có thể là reset/broken pipe nhưng cũng chứa nhiều lỗi socket khác. Production nên kết hợp phase telemetry và transport-specific cause.
- `UnknownHostException` thường cần sửa DNS/hostname; retry nhanh không giải quyết hostname sai.
- `SSLException` như certificate trust/hostname mismatch không được retry như transient network failure.

Không parse exception message để quyết định business replay. Nếu transport không phân loại được, ghi outcome `UNKNOWN` và chỉ retry khi provider idempotency contract đủ mạnh, deadline còn và policy cho phép.

### 8.2. Retry HTTP status theo policy riêng

Một HTTP status nghĩa là client đã nhận được response từ hop hiện tại:

| Status | Hành động lab |
| --- | --- |
| 400/401/403/404/409/422 | Không retry tự động; sửa request/auth hoặc xử lý conflict |
| 429 | Chỉ retry nếu policy cho phép, tôn trọng `Retry-After` và deadline |
| 500 | Mặc định không retry trong lab; cần contract riêng |
| 502/503/504 | Candidate retry cho cùng idempotency key |
| 2xx | Thành công; trả receipt |

Một 503 từ proxy có thể là transient, nhưng một 503 từ provider cũng có thể xuất hiện sau side effect. Idempotency key bảo vệ duplicate effect; nó không tự bảo đảm retry hữu ích hay provider khỏe lại.

## 9. Bước 7 — Viết PaymentClient giữ nguyên key và payload

Đây là trung tâm của lab. `PaymentClient` serialize payload một lần, sinh header từ operation ID đã persist, rồi lặp attempts với cùng bytes/key.

### 9.1. Exception types của ứng dụng

```java
public class PaymentTransportException extends RuntimeException {
    public PaymentTransportException(String message, Throwable cause) {
        super(message, cause);
    }
}

public class PaymentDeadlineExceededException
        extends RuntimeException {
    public PaymentDeadlineExceededException(Throwable cause) {
        super("Payment operation deadline exceeded", cause);
    }
}
```

### 9.2. PaymentClient

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

import org.springframework.http.MediaType;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

public final class PaymentClient {
    private final RestClient restClient;
    private final ObjectMapper objectMapper;
    private final RetryPolicy retryPolicy;

    public PaymentClient(
            RestClient restClient,
            ObjectMapper objectMapper,
            RetryPolicy retryPolicy) {
        this.restClient = restClient;
        this.objectMapper = objectMapper;
        this.retryPolicy = retryPolicy;
    }

    public PaymentReceipt create(
            PaymentCommand command,
            Duration overallBudget) {
        final byte[] body = serializeOnce(command);
        final String key = command.operationId().toString();
        final Deadline deadline = Deadline.after(overallBudget);
        RuntimeException lastFailure = null;

        for (int attempt = 1;
             attempt <= retryPolicy.maxAttempts();
             attempt++) {
            if (deadline.expired()) {
                throw new PaymentDeadlineExceededException(
                        lastFailure);
            }

            try {
                return restClient.post()
                        .uri("/v1/payments")
                        .contentType(MediaType.APPLICATION_JSON)
                        .header("Idempotency-Key", key)
                        .body(body)
                        .retrieve()
                        .body(PaymentReceipt.class);
            } catch (ResourceAccessException error) {
                if (!TransportFailures
                        .isRetryableTransportFailure(error)) {
                    throw new PaymentTransportException(
                            "Non-retryable payment transport failure",
                            error);
                }
                lastFailure = error;
            } catch (RestClientResponseException error) {
                if (!isRetryableStatus(error.getStatusCode().value())) {
                    throw error;
                }
                lastFailure = error;
            }

            if (attempt == retryPolicy.maxAttempts()) {
                throw new PaymentTransportException(
                        "Payment attempts exhausted; outcome may be unknown",
                        lastFailure);
            }

            Duration delay = backoffWithJitter(attempt);
            if (deadline.remaining().compareTo(delay) <= 0) {
                throw new PaymentDeadlineExceededException(lastFailure);
            }
            sleepInterruptibly(delay, lastFailure);
        }

        throw new IllegalStateException("Unreachable retry state");
    }

    private byte[] serializeOnce(PaymentCommand command) {
        try {
            return objectMapper.writeValueAsBytes(command);
        } catch (JsonProcessingException error) {
            throw new IllegalArgumentException(
                    "Cannot serialize payment command", error);
        }
    }

    private boolean isRetryableStatus(int status) {
        return status == 502 || status == 503 || status == 504;
    }

    private Duration backoffWithJitter(int completedAttempt) {
        long multiplier = 1L << Math.min(completedAttempt - 1, 20);
        long cap = Math.min(
                retryPolicy.maxBackoff().toMillis(),
                retryPolicy.initialBackoff().toMillis() * multiplier);
        return Duration.ofMillis(
                ThreadLocalRandom.current().nextLong(cap + 1));
    }

    private static void sleepInterruptibly(
            Duration delay, Throwable previousFailure) {
        try {
            Thread.sleep(delay.toMillis(), delay.toNanosPart() % 1_000_000);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new PaymentTransportException(
                    "Payment retry interrupted", previousFailure);
        }
    }
}
```

`PaymentClient` gọi helper `TransportFailures.isRetryableTransportFailure` ở mục 8.1. Trong project lớn, có thể inject một `TransportFailureClassifier` để dễ unit test và thay policy theo connector.

### 9.3. Những điều cần chú ý trong code

- `body` và `key` được tạo **trước** vòng lặp và không thay đổi.
- Cùng một `PaymentCommand.operationId()` phải tồn tại qua restart; không sinh key mới trong `create()` khi recovery.
- `RestClient` và connection pool được reuse.
- Retry chỉ áp dụng với transport failure đã allowlist hoặc status 502/503/504.
- 4xx như 409/422 không bị retry mù.
- Deadline là budget cho toàn logical operation; backoff phải nằm trong budget.
- Khi attempts hết mà có transport error sau khi gửi body, exception nêu rõ outcome có thể unknown.

`RestClient` là blocking. `Thread.sleep` ở ví dụ này chặn caller thread; không dùng cách này trên Reactor event-loop. Production có thể dùng scheduler/job executor có concurrency limit, hoặc Resilience4j retry với cùng các semantics về key, body và deadline.

### 9.4. Điểm cần hoàn thiện cho production

1. Parse `Retry-After` cho 429/503 theo provider contract, giới hạn bởi overall deadline.
2. Cấu hình per-attempt connect/response timeout nhỏ hơn remaining overall budget.
3. Ghi attempt number và error category vào metrics/traces.
4. Lưu operation state `PENDING/UNKNOWN/CONFIRMED` để recovery sau restart.
5. Giới hạn concurrency và rate theo provider quota.
6. Xác nhận provider retention của idempotency key dài hơn retry/recovery window.
7. Không log raw payment body, access token hoặc key.

## 10. Bước 8 — Fake provider ghi side effect rồi làm mất response

Đây là test cốt lõi của lab. MockWebServer sẽ:

1. Nhận POST đầu tiên.
2. Lưu idempotency key và payload fingerprint.
3. Tăng side effect counter một lần (mô phỏng payment được commit).
4. Ngắt socket sau khi đã đọc request nhưng trước response.
5. Nhận retry với cùng key/payload và trả receipt đã lưu.

### 10.1. Dispatcher mô phỏng provider idempotency

```java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.RecordedRequest;
import okhttp3.mockwebserver.SocketPolicy;

final class FakeBillingDispatcher extends Dispatcher {
    private record StoredPayment(
            String requestBody,
            String responseBody,
            int responseStatus) {}

    private final Map<String, StoredPayment> records =
            new HashMap<>();
    private final AtomicInteger requestCount = new AtomicInteger();
    private final AtomicInteger paymentEffects = new AtomicInteger();
    private final AtomicBoolean dropFirstResponse;
    private final CopyOnWriteArrayList<String> seenKeys =
            new CopyOnWriteArrayList<>();
    private final CopyOnWriteArrayList<String> seenBodies =
            new CopyOnWriteArrayList<>();

    FakeBillingDispatcher(boolean loseFirstResponse) {
        this.dropFirstResponse =
                new AtomicBoolean(loseFirstResponse);
    }

    @Override
    public MockResponse dispatch(RecordedRequest request) {
        requestCount.incrementAndGet();
        String key = request.getHeader("Idempotency-Key");
        String body = request.getBody().readUtf8();
        seenKeys.add(key == null ? "<missing>" : key);
        seenBodies.add(body);

        if (key == null || key.isBlank()) {
            return json(400, "{\"error\":\"missing_idempotency_key\"}");
        }

        synchronized (records) {
            StoredPayment existing = records.get(key);
            if (existing != null) {
                if (!existing.requestBody().equals(body)) {
                    return json(409,
                            "{\"error\":\"idempotency_key_reused\"}");
                }
                return json(
                        existing.responseStatus(),
                        existing.responseBody())
                        .addHeader("Idempotency-Replayed", "true");
            }

            String receipt = """
                    {
                      "paymentId": "PAY-900042",
                      "orderId": "ORD-2026-0042",
                      "status": "AUTHORIZED",
                      "amountMinor": 259900,
                      "currency": "VND"
                    }
                    """;
            StoredPayment created =
                    new StoredPayment(body, receipt, 201);
            records.put(key, created);
            paymentEffects.incrementAndGet();

            if (dropFirstResponse.compareAndSet(true, false)) {
                return new MockResponse()
                        .setSocketPolicy(
                                SocketPolicy.DISCONNECT_AFTER_REQUEST);
            }
            return json(201, receipt);
        }
    }

    private static MockResponse json(int status, String body) {
        return new MockResponse()
                .setResponseCode(status)
                .setHeader("Content-Type", "application/json")
                .setBody(body);
    }

    int requestCount() {
        return requestCount.get();
    }

    int paymentEffects() {
        return paymentEffects.get();
    }

    int storedOperations() {
        synchronized (records) {
            return records.size();
        }
    }

    java.util.List<String> seenKeys() {
        return java.util.List.copyOf(seenKeys);
    }

    java.util.List<String> seenBodies() {
        return java.util.List.copyOf(seenBodies);
    }
}
```

Đây là fake provider cho test, dùng synchronized map để thể hiện atomic dedup trong phạm vi một JVM. Production phải dùng unique constraint/transaction bền vững; `HashMap` trong test không thay thế database idempotency store.

### 10.2. Vì sao DISCONNECT_AFTER_REQUEST quan trọng?

`DISCONNECT_AFTER_REQUEST` yêu cầu MockWebServer đọc xong request rồi đóng connection thay vì gửi response. Dispatcher đã lưu payment trước khi trả policy này, do đó test tái hiện đúng cửa sổ nguy hiểm:

```text
Provider commit succeeded
        |
        v
Response never reaches client
        |
        v
Client cannot know whether commit happened
        |
        v
Retry same key -> replay stored result
```

Nếu ngắt connection trước khi server đọc request, test chỉ chứng minh connect/write failure. Nó không kiểm tra trường hợp side effect đã commit.

### 10.3. Dữ liệu receipt cố định trong fake

Fake dùng receipt cố định để test tập trung vào identity/dedup. Trong hệ thống thật, response được tạo từ record payment vừa commit và lưu cùng idempotency record trong transaction.

Nếu muốn test nhiều commands, mở rộng fake để parse JSON request và tạo receipt từ payload; fingerprint cần canonicalize theo contract thay vì so sánh raw body khi JSON field order/whitespace không có ý nghĩa.

## 11. Bước 9 — Integration test cho response bị mất sau commit

Test này khẳng định ba điều:

- Client thực sự gửi lại request sau transport failure.
- Cả hai attempts dùng cùng key và cùng body.
- Provider chỉ tạo một side effect và client nhận được receipt.

### 11.1. Test chính

```java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.UUID;

import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

class PaymentClientIdempotencyTest {

    @Test
    void replaysSameOperationAfterProviderCommitAndLostResponse()
            throws Exception {
        FakeBillingDispatcher dispatcher =
                new FakeBillingDispatcher(true);
        try (MockWebServer server = new MockWebServer()) {
            server.setDispatcher(dispatcher);
            server.start();

            JdkClientHttpRequestFactory requestFactory =
                    new JdkClientHttpRequestFactory(
                            HttpClient.newBuilder()
                                    .connectTimeout(Duration.ofSeconds(1))
                                    .build());
            requestFactory.setReadTimeout(Duration.ofSeconds(2));

            RestClient restClient = RestClient.builder()
                    .baseUrl(server.url("/").toString())
                    .requestFactory(requestFactory)
                    .build();

            PaymentClient client = new PaymentClient(
                    restClient,
                    new ObjectMapper(),
                    new RetryPolicy(
                            3,
                            Duration.ofMillis(10),
                            Duration.ofMillis(50)));

            PaymentCommand command = new PaymentCommand(
                    UUID.fromString(
                            "5d7b1d9d-1e8a-4e2b-9e4d-9c1e9b1f7a21"),
                    "ORD-2026-0042",
                    259900,
                    "VND");

            PaymentReceipt receipt = client.create(
                    command, Duration.ofSeconds(3));

            assertEquals("PAY-900042", receipt.paymentId());
            assertEquals("AUTHORIZED", receipt.status());
            assertEquals(2, dispatcher.requestCount());
            assertEquals(1, dispatcher.paymentEffects());
            assertEquals(1, dispatcher.storedOperations());
            assertEquals(
                    dispatcher.seenKeys().get(0),
                    dispatcher.seenKeys().get(1));
            assertEquals(
                    dispatcher.seenBodies().get(0),
                    dispatcher.seenBodies().get(1));
        }
    }
}
```

Nếu client không retry được lỗi do connector trả về trong test của bạn, inspect exception cause chain và cập nhật allowlist cho đúng transport. Không mở rộng thành retry mọi `RuntimeException`. Cũng kiểm tra connector có hidden retry hay không: số request nhận tại fake provider phải phản ánh attempts thật.

### 11.2. Kết quả mong đợi

```text
assert receipt.paymentId == PAY-900042
assert requestCount == 2
assert paymentEffects == 1
assert storedOperations == 1
assert key[0] == key[1]
assert body[0] == body[1]
```

Nếu `requestCount == 1`, có thể client chưa retry hoặc test transport không tạo đúng failure. Nếu `paymentEffects == 2`, idempotency logic provider sai. Nếu key khác nhau, client tạo key theo attempt thay vì logical operation. Nếu body khác nhau, serialization/payload mutation không ổn định.

## 12. Bước 10 — Kiểm thử conflict và duplicate đồng thời

### 12.1. Cùng key nhưng payload khác phải conflict

Fake dispatcher có thể kiểm tra:

```text
POST key=K, body=amount 259900
  -> create PAY-900042

POST key=K, body=amount 999900
  -> 409 idempotency_key_reused
  -> paymentEffects vẫn bằng 1
```

Viết test riêng gọi dispatcher/client hai lần với cùng key nhưng command có amount khác. Assert HTTP 409 không bị retry và side effect counter không tăng.

### 12.2. Cùng key và payload đồng thời

Chạy hai logical callers cùng `operationId` và payload:

```java
var executor = java.util.concurrent.Executors
        .newFixedThreadPool(2);
try {
    var first = executor.submit(() ->
            client.create(command, Duration.ofSeconds(3)));
    var second = executor.submit(() ->
            client.create(command, Duration.ofSeconds(3)));

    PaymentReceipt a = first.get(5, java.util.concurrent.TimeUnit.SECONDS);
    PaymentReceipt b = second.get(5, java.util.concurrent.TimeUnit.SECONDS);

    assertEquals(a.paymentId(), b.paymentId());
    assertEquals(1, dispatcher.paymentEffects());
} finally {
    executor.shutdownNow();
}
```

Hai client calls có thể tạo 2 hoặc 3 HTTP attempts tùy request nào bị disconnect và timing; assertion quan trọng là cùng payment ID và đúng một side effect. Fake dispatcher serialize việc truy cập map; database production cần unique constraint/transaction để đạt điều tương tự giữa nhiều application instances.

### 12.3. Hai operation khác nhau phải có hai keys

Tạo hai `PaymentCommand` có `operationId` khác nhau. Cả hai phải tạo hai payments nếu business policy cho phép:

```text
operation A -> key KA -> payment PA
operation B -> key KB -> payment PB

KA != KB
PA != PB
side effects = 2
```

Idempotency không phải deduplication theo order ID vô thời hạn. Hai khoản thanh toán hợp lệ cho cùng order (ví dụ capture/installment theo contract) có thể là hai logical operations khác nhau.

## 13. Bước 11 — Lưu operation ID để recovery sau restart

Retry loop trong một method chỉ xử lý lỗi khi process còn sống. Production còn có tình huống:

1. Client gửi POST.
2. Provider commit payment.
3. Response bị mất.
4. Order Service process restart hoặc pod bị terminate.
5. Worker khác tiếp tục xử lý payment pending.

Nếu `operationId` chỉ tồn tại trong memory, worker mới có thể sinh key mới và tạo duplicate. Vì vậy operation identity phải được persist trước outbound call.

### 13.1. Bảng operation phía caller

```sql
CREATE TABLE outbound_payment_operation (
    operation_id       UUID PRIMARY KEY,
    order_id           VARCHAR(80) NOT NULL,
    amount_minor       BIGINT NOT NULL,
    currency           CHAR(3) NOT NULL,
    state              VARCHAR(20) NOT NULL,
    provider_payment_id VARCHAR(100),
    attempt_count      INTEGER NOT NULL DEFAULT 0,
    last_error_code    VARCHAR(80),
    created_at         TIMESTAMP NOT NULL,
    updated_at         TIMESTAMP NOT NULL
);
```

States gợi ý:

| State | Ý nghĩa |
| --- | --- |
| `PENDING` | Operation đã lưu, chưa xác nhận provider result |
| `IN_FLIGHT` | Một worker đang xử lý; cần lease/lock để tránh hai workers cùng gửi ngoài policy |
| `UNKNOWN` | Transport outcome không xác định; có thể provider đã commit |
| `CONFIRMED` | Đã có receipt/provider reference |
| `REJECTED` | Provider trả business rejection cuối cùng |
| `RECONCILIATION_REQUIRED` | Không thể tự xác định kết quả; cần tra cứu/manual workflow |

### 13.2. Persist trước khi gọi mạng

```java
PaymentOperation operation = operationRepository
        .createPendingIfAbsent(
                orderId,
                amountMinor,
                currency);

PaymentCommand command = new PaymentCommand(
        operation.operationId(),
        operation.orderId(),
        operation.amountMinor(),
        operation.currency());

try {
    PaymentReceipt receipt = paymentClient.create(
            command, Duration.ofSeconds(10));
    operationRepository.markConfirmed(
            operation.operationId(), receipt.paymentId());
} catch (PaymentTransportException
         | PaymentDeadlineExceededException unknown) {
    operationRepository.markUnknown(
            operation.operationId(), classifyForStorage(unknown));
    throw unknown;
}
```

`createPendingIfAbsent` là domain/repository operation minh họa. Không giữ một database transaction mở trong suốt network call; commit operation record trước, gọi provider, rồi cập nhật kết quả bằng transaction riêng. Dùng optimistic locking/lease để điều phối recovery workers.

### 13.3. Recovery job dùng lại cùng key

```java
for (PaymentOperation operation
        : operationRepository.findRecoverableBatch()) {
    PaymentCommand command = new PaymentCommand(
            operation.operationId(),
            operation.orderId(),
            operation.amountMinor(),
            operation.currency());

    // Same operationId means same Idempotency-Key.
    reconcileOrRetry(command, operation);
}
```

Với `UNKNOWN`, ưu tiên provider status lookup bằng idempotency key/payment reference nếu có. Nếu provider hỗ trợ retry trực tiếp cùng key và contract bảo đảm replay, client có thể gửi lại cùng request. Không sinh operation ID mới chỉ vì worker hoặc trace ID mới.

### 13.4. Retention của provider phải dài hơn recovery window

Nếu provider xóa idempotency record sau 24 giờ nhưng caller có thể retry/recover sau 7 ngày, một retry trễ có thể tạo side effect mới. Hai bên cần thống nhất:

- Idempotency retention window.
- Caller retry/reconciliation window.
- Key expiry behavior.
- Cách tra cứu kết quả sau expiry.
- Business rule khi operation quá cũ nhưng vẫn `UNKNOWN`.

Không tự retry operation đã vượt retention window nếu không có status lookup hoặc cơ chế deduplication khác.

## 14. Bước 12 — Kiểm thử các nhánh không được retry

Một retry policy tốt phải chứng minh cả hai mặt: lỗi transient được retry và lỗi permanent **không** bị retry.

### 14.1. HTTP 409 payload mismatch

Sử dụng dispatcher ở mục 10 với `loseFirstResponse = false`:

```java
PaymentCommand original = new PaymentCommand(
        operationId, "ORD-2026-0042", 259900, "VND");
PaymentCommand changed = new PaymentCommand(
        operationId, "ORD-2026-0042", 999900, "VND");

PaymentReceipt first = client.create(
        original, Duration.ofSeconds(3));

assertThrows(RestClientResponseException.class,
        () -> client.create(changed, Duration.ofSeconds(3)));
assertEquals(1, dispatcher.paymentEffects());
```

Fake dispatcher trả `409` khi cùng key nhưng body khác. Client không retry status này; side effect counter vẫn là 1.

Lưu ý test trên gọi client lần hai với cùng operation ID và payload đã đổi. Trong production, repository/domain layer phải ngăn sửa immutable command sau khi operation đã được persist.

### 14.2. Invalid hostname/TLS trust không retry

Test classifier trực tiếp:

```java
assertFalse(TransportFailures.isRetryableTransportFailure(
        new java.net.UnknownHostException("bad-host")));

assertFalse(TransportFailures.isRetryableTransportFailure(
        new javax.net.ssl.SSLHandshakeException(
                "certificate validation failed")));
```

Đây là unit test cho allowlist. Không cần tạo network request thật để kiểm tra một hostname sai hay certificate trust error không được retry.

### 14.3. HTTP 400/401/403/409/422

Fake provider trả các status permanent và tăng request counter. Assert:

- Client ném status exception.
- Request count đúng 1.
- Không có retry attempt.
- Operation state được map theo business policy, không bị đánh dấu `CONFIRMED`.

Không retry auth/configuration errors vì retry có thể tạo load và che lỗi credential/permission.

### 14.4. Attempts hết nhưng provider có thể đã commit

Biến thể test: fake provider làm mất response ở mọi attempt nhưng chỉ tạo side effect ở lần đầu. Client hết max attempts và ném `PaymentTransportException` với outcome unknown.

Expected:

```text
attempts = maxAttempts
paymentEffects = 1
client result = UNKNOWN
operation state = UNKNOWN
next action = status lookup / reconciliation
```

Không chuyển operation thành `REJECTED` chỉ vì client không nhận response.

## 15. Bước 13 — Định nghĩa hành vi provider khi request đang IN_PROGRESS

Idempotency không chỉ là map `key -> response`. Production cần xử lý requests đồng thời, process crash và external side effects.

### 15.1. State machine

```mermaid
stateDiagram-v2
    [*] --> IN_PROGRESS: First request claims unique key
    IN_PROGRESS --> COMPLETED: Side effect and result commit
    IN_PROGRESS --> RETRYABLE_FAILURE: Known rollback / safe recovery
    IN_PROGRESS --> RECONCILIATION: External outcome unknown
    RETRYABLE_FAILURE --> IN_PROGRESS: Lease / retry claims operation
    RECONCILIATION --> COMPLETED: Provider confirms committed
    RECONCILIATION --> RETRYABLE_FAILURE: Provider confirms not committed
    COMPLETED --> [*]: Replay stored response
```

Không chuyển `IN_PROGRESS` sang `RETRYABLE_FAILURE` chỉ vì worker lease hết hạn nếu external processor có thể đã charge. Phải tra cứu external operation hoặc dùng cùng idempotency key ở processor.

### 15.2. Atomicity trong database

Với payment record và idempotency record trong cùng DB:

- Enforce unique scoped key.
- Tạo payment và hoàn tất idempotency response trong cùng transaction.
- Lưu response status/body hoặc reference đủ để tái tạo.
- Commit cả hai cùng nhau.
- Duplicate transaction đọc trạng thái đã commit và replay.

Nếu dùng `INSERT ... ON CONFLICT`, xử lý conflict cần đọc lại record và so fingerprint. Không coi mọi unique violation là replay hợp lệ; cùng key khác payload phải conflict.

### 15.3. External payment processor

Nếu Billing gọi một payment processor:

```text
Order Service
   |
   | Idempotency-Key = operation ID
   v
Billing API
   |
   | Provider key = stable processor operation ID
   v
External Payment Processor
```

Billing cần giữ mapping giữa client key và processor key. Khi Billing crash sau khi processor charge nhưng trước khi lưu kết quả, recovery phải tra cứu external operation hoặc retry cùng processor key. Local DB transaction không thể rollback một charge đã commit ở external system.

Transactional outbox giúp ghi ý định gọi processor cùng transaction với payment operation; worker gửi outbox event at-least-once, processor idempotency giúp chống charge trùng. Vẫn cần reconciliation khi kết quả remote unknown.

### 15.4. Retention và privacy

- Giữ record đủ lâu cho retry, reconciliation và dispute window đã thống nhất.
- Không lưu raw payment secrets trong idempotency table.
- Mã hóa/giới hạn access response body có dữ liệu nhạy cảm.
- Xóa/ẩn dữ liệu theo retention policy nhưng giữ tombstone/key hash nếu cần ngăn duplicate.
- Không cho tenant khác đọc lại response chỉ bằng cách đoán key; luôn scope theo authenticated merchant.

## 16. Bước 14 — Thêm observability cho logical operation và HTTP attempts

Một payment có thể tạo nhiều HTTP attempts. Metrics cần thể hiện cả hai cấp:

```text
Logical operation:
  payment_operations_total{provider, outcome}
  payment_operation_duration
  payment_operations_unknown

HTTP attempt:
  outbound_http_attempts_total{provider, outcome, attempt}
  outbound_http_attempt_duration
  outbound_http_retries_total{provider, reason}

Provider idempotency:
  idempotency_first_requests_total
  idempotency_replays_total
  idempotency_conflicts_total
  idempotency_in_progress
```

Tên metric minh họa; giữ labels bounded. Không đưa order ID, payment ID, idempotency key, raw URI, customer ID hoặc exception message vào metric labels.

### 16.1. Counter và timer ở client

Pseudo-code với Micrometer:

```java
Counter attempts = Counter.builder(
        "outbound.http.attempts")
    .tag("provider", "billing")
    .tag("operation", "create-payment")
    .register(registry);

Counter retries = Counter.builder(
        "outbound.http.retries")
    .tag("provider", "billing")
    .tag("reason", "transport-reset")
    .register(registry);

Timer attemptTimer = Timer.builder(
        "outbound.http.attempt.duration")
    .tag("provider", "billing")
    .tag("operation", "create-payment")
    .register(registry);
```

Đặt `attempts.increment()` và timer quanh **mỗi lần** gọi HTTP bên trong retry loop. Đặt logical operation timer ở ngoài vòng lặp. Không tăng attempt counter khi chỉ chờ backoff.

### 16.2. Phân biệt outcome

| Outcome | Ý nghĩa |
| --- | --- |
| `SUCCESS` | Client nhận được receipt hợp lệ |
| `HTTP_REJECTED` | Provider trả business rejection cuối cùng |
| `TRANSPORT_FAILURE` | Attempt không nhận response do I/O |
| `RETRYING` | Attempt trước thất bại transient, logical operation vẫn tiếp tục |
| `UNKNOWN` | Attempts hết/deadline, provider có thể đã commit |
| `RECONCILED` | Tra cứu provider xác định kết quả |

Không tính transport exception là business rejection. Không đánh dấu operation `FAILED` chỉ vì attempt không có response.

### 16.3. Log có cấu trúc, không log secret

```java
log.warn(
        "payment_attempt_failed provider={} operation={} "
        + "attempt={} category={} phase={} outcome={}",
        "billing",
        "create-payment",
        attempt,
        errorCategory,
        requestPhase,
        "UNKNOWN");
```

Log thêm correlation ID/operation reference đã được policy cho phép. Không log raw payment JSON, access token, Authorization, idempotency key nguyên vẹn hoặc response body có dữ liệu nhạy cảm.

### 16.4. PromQL gợi ý

Retry ratio:

```promql
sum by (provider) (rate(outbound_http_retries_total[5m]))
/
sum by (provider) (rate(outbound_http_attempts_total[5m]))
```

Unknown operation rate:

```promql
sum by (provider) (
  rate(payment_operations_total{outcome="UNKNOWN"}[5m])
)
```

Điều chỉnh tên series theo registry/naming convention thực tế. Truy vấn ratio cần xử lý denominator bằng 0 và nên hiển thị no-data thay vì coi là 0 khi không có attempts.

## 17. Bước 15 — Xử lý Retry-After và provider rate limit

Lab chính retry 502/503/504. Khi mở rộng cho 429:

- Chỉ retry nếu provider contract cho phép và operation vẫn có idempotency protection.
- Đọc `Retry-After` dạng số giây hoặc HTTP-date.
- Không ngủ lâu hơn remaining overall deadline.
- Có upper bound để server không buộc client giữ operation vô thời hạn.
- Kết hợp rate limiter để giảm traffic khi quota đã bị vượt.

Ví dụ parse dạng delta-seconds:

```java
static Duration retryAfterSeconds(String header) {
    if (header == null || header.isBlank()) {
        return Duration.ZERO;
    }
    try {
        long seconds = Long.parseLong(header.trim());
        return Duration.ofSeconds(Math.max(0, seconds));
    } catch (NumberFormatException ignored) {
        return Duration.ZERO; // Parse HTTP-date in a full implementation.
    }
}
```

Đây chỉ xử lý dạng delta-seconds; production cần parse HTTP-date theo RFC, kiểm tra clock skew và clamp giá trị. Nếu header không hợp lệ, dùng bounded jitter backoff theo policy. Không retry 429 liên tục ngay lập tức.

## 18. Bước 16 — Kiểm tra timeout và deadline một cách trung thực

`overallBudget` trong ví dụ `PaymentClient` được kiểm tra trước attempt và trước backoff. Nó không tự hủy một lệnh `RestClient` blocking đang chờ network. Vì vậy:

1. Cấu hình connect/read timeout cho transport.
2. Đảm bảo mỗi attempt có giới hạn nhỏ hơn remaining overall budget.
3. Chọn tổng budget đủ chứa số attempts tối đa, per-attempt timeout và backoff.
4. Với deadline cứng cần cancellation tức thời, cân nhắc WebClient/JDK async và propagate cancellation tới transport.
5. Sau deadline, ghi outcome `UNKNOWN` nếu request có thể đã tới provider.

Ví dụ lab dùng connect timeout 1 giây, read timeout 2 giây, tối đa 3 attempts và backoff ngắn; overall budget 10 giây là ngân sách minh họa đủ cho cấu hình đó trong điều kiện bình thường. Đây không phải phép bảo đảm hard deadline nếu DNS/TLS/connector có phase chưa được timeout đúng cách.

### 18.1. Phân biệt deadline và timeout

| Giới hạn | Phạm vi |
| --- | --- |
| Connect timeout | Một lần thiết lập TCP connection mới |
| Read/response timeout | Chờ dữ liệu/response theo request factory |
| Pool acquire timeout | Chờ slot trong connection pool |
| Per-attempt timeout | Một HTTP attempt |
| Overall operation deadline | Toàn bộ logical operation gồm queue, attempts và backoff |

Không reset overall deadline ở mỗi retry. Không dùng một timeout 10 giây cho từng attempt nếu caller chỉ còn 2 giây.

### 18.2. Hành vi khi hết deadline

- Nếu chưa gửi request nào: có thể đánh dấu `NOT_SENT` theo evidence.
- Nếu đã gửi request và chưa có kết quả: đánh dấu `UNKNOWN`.
- Nếu đã nhận business rejection rõ ràng: xử lý theo status/contract.
- Nếu provider status lookup xác nhận đã commit: chuyển `CONFIRMED`.
- Nếu provider xác nhận chưa commit: có thể tiếp tục retry theo policy và retention.

Không biến deadline exceeded thành `FAILED` một cách tự động nếu request đã được gửi.

## 19. Bước 17 — Chuyển nguyên tắc sang WebClient

WebClient dùng reactive publisher; retry phải tạo lại HTTP request publisher cho mỗi subscription, nhưng vẫn dùng cùng key và cùng body bytes. Không block event-loop bằng `Thread.sleep`.

### 19.1. Một attempt reactive

```java
Mono<PaymentReceipt> attempt(byte[] body, String key) {
    return billingWebClient.post()
            .uri("/v1/payments")
            .contentType(MediaType.APPLICATION_JSON)
            .header("Idempotency-Key", key)
            .bodyValue(body)
            .retrieve()
            .bodyToMono(PaymentReceipt.class);
}
```

`body` và `key` được tạo ngoài retry operator; `attempt()` tạo publisher mới nhưng dùng lại cùng dữ liệu. Không dùng publisher body một lần đã consumed.

### 19.2. Retry có filter và backoff

```java
Mono<PaymentReceipt> createReactive(
        PaymentCommand command,
        byte[] body,
        String key) {
    return Mono.defer(() -> attempt(body, key))
            .retryWhen(
                    Retry.backoff(2, Duration.ofMillis(50))
                            .maxBackoff(Duration.ofMillis(500))
                            .jitter(0.5)
                            .filter(this::isRetryableFailure));
}
```

Đây là ví dụ rút gọn: `Retry.backoff(2, ...)` thường nghĩa hai retries ngoài subscription đầu tiên; nếu muốn tổng tối đa 3 attempts thì hai retries là phù hợp. Production phải:

- Lọc đúng transport/status exceptions; không retry 4xx permanent.
- Kết hợp deadline và cancellation.
- Giữ key/body cố định.
- Đo từng subscription/attempt.
- Đảm bảo retry operator không nằm sau một publisher đã cache response/error sai cách.
- Xử lý 429/Retry-After theo policy riêng.

Không đặt `doOnSubscribe`/counter ngoài retry operator rồi gọi đó là attempt counter nếu operator resubscribe nhiều lần; đặt instrumentation trong `Mono.defer` cho mỗi attempt.

### 19.3. Cancellation

Nếu caller cancel trong lúc retry/backoff:

- Không bắt đầu attempt mới.
- Cancel pending timer/subscription.
- Hủy local HTTP exchange nếu connector hỗ trợ.
- Giải phóng body buffers.
- Giữ operation state `UNKNOWN` nếu attempt trước có thể đã commit.

Reactive cancellation không rollback remote side effect.

## 20. Bước 18 — Chạy lab theo thứ tự và ghi nhận kết quả

Thực hiện từng bước, không bật retry ngay từ đầu:

### 20.1. Baseline không retry

1. Tạo `PaymentCommand` với một operation ID cố định.
2. Gọi fake provider một lần với `loseFirstResponse = true`.
3. Quan sát transport exception ở client.
4. Kiểm tra fake provider đã tăng side effect count lên 1.
5. Kiểm tra client không có receipt dù provider đã lưu payment.

Kết quả baseline phải thể hiện rõ **unknown outcome**: một lần gửi không có response không đồng nghĩa không có side effect.

### 20.2. Bật idempotency và retry

1. Thêm header `Idempotency-Key` lấy từ persisted operation ID.
2. Thêm provider deduplication theo key và fingerprint.
3. Giữ payload bytes cố định.
4. Bật retry policy tối đa 3 attempts.
5. Chạy lại test mất response sau commit.
6. Xác nhận client nhận receipt ở attempt tiếp theo.
7. Xác nhận provider side effect count vẫn bằng 1.

### 20.3. Chạy negative tests

- Cùng key, body khác → 409, không side effect mới.
- Cùng key, body giống → replay receipt cũ.
- Hai calls cùng key đồng thời → một payment.
- Hai keys khác nhau → hai logical payments nếu business command hợp lệ.
- DNS/TLS configuration error → không retry.
- HTTP 400/401/403/409/422 → không retry.
- HTTP 503/504 → retry cùng key nếu deadline còn.
- Attempts exhausted sau possible commit → `UNKNOWN`, chuyển reconciliation.

### 20.4. Ghi kết quả

| Chỉ số | Baseline | Sau idempotency + retry |
| --- | ---: | ---: |
| HTTP attempts | 1 | 2 |
| Provider side effects | 1 | 1 |
| Client nhận receipt | Không | Có |
| Duplicate payment | Không xác định nếu caller retry key mới | 0 |
| Logical outcome | UNKNOWN | CONFIRMED |

Con số 2 attempts là kỳ vọng của kịch bản fake server chỉ làm mất response đầu tiên và không có retry ngầm trong connector. Nếu connector có hidden retries, quan sát `requestCount` thật và cấu hình một retry owner rõ ràng.

### 20.5. Chạy test

Với Maven Wrapper:

```bash
./mvnw -Dtest=PaymentClientIdempotencyTest test
```

Trên Windows:

```powershell
.\mvnw.cmd -Dtest=PaymentClientIdempotencyTest test
```

Nếu test fail, giữ lại request count, cause chain và provider side-effect count để phân biệt lỗi retry classifier, transport fault simulation hay provider deduplication. Không sửa test bằng cách giảm assertion `paymentEffects == 1`.

## 21. Bước 19 — Runbook khi payment outcome không xác định

**Triệu chứng:** Order Service timeout/reset khi gọi Billing, nhưng không biết payment đã được tạo hay chưa.

1. Tìm persisted operation theo order/payment workflow.
2. Đọc `operationId` và trạng thái hiện tại; không tạo operation mới.
3. Kiểm tra attempt count, provider alias, timestamp và exception phase.
4. Tra cứu Billing bằng idempotency key hoặc provider operation reference.
5. Nếu provider trả receipt đã commit, cập nhật caller operation thành `CONFIRMED`.
6. Nếu provider xác nhận chưa commit và key còn retention, retry cùng key/payload.
7. Nếu provider báo `IN_PROGRESS`, chờ/poll theo contract có deadline.
8. Nếu key hết retention hoặc provider không tra cứu được, chuyển `RECONCILIATION_REQUIRED`.
9. Không retry với key mới để “thử lại”.
10. Kiểm tra duplicate effects và retry amplification sau sự cố.

### 21.1. Quyết định theo evidence

| Evidence | Caller action |
| --- | --- |
| TCP connect refused trước khi request được gửi | Có thể retry bounded nếu endpoint transient và key vẫn ổn định |
| Reset sau khi body đã gửi | Outcome unknown; tra cứu/retry cùng key theo contract |
| HTTP 201 + valid receipt | Mark confirmed |
| HTTP 409 key/payload mismatch | Stop; điều tra operation identity/payload mutation |
| HTTP 202 in progress | Poll/status lookup theo contract |
| HTTP 429 | Respect Retry-After/rate policy và deadline |
| Attempts exhausted | Persist UNKNOWN, không kết luận business failure |
| Provider status lookup says committed | Persist provider receipt, không gửi operation mới |
| Provider status lookup says not committed | Retry cùng key nếu trong retention/deadline |

### 21.2. Khi nào cần manual reconciliation?

- Provider không có idempotency lookup và response đã mất sau possible commit.
- Key retention đã hết nhưng operation vẫn unknown.
- Provider báo duplicate/conflict không khớp local payload.
- External processor có trạng thái pending lâu hơn SLA.
- Có dấu hiệu hai payment IDs cho cùng một logical operation.

Manual reconciliation cần audit trail và quyền truy cập phù hợp; không sửa DB trực tiếp để che duplicate.

## 22. Các lỗi triển khai cần chủ động tìm

| Lỗi | Tác động | Cách phát hiện |
| --- | --- | --- |
| Sinh key bên trong retry loop | Mỗi attempt thành operation mới | Assert key giống nhau ở mọi attempt |
| Sinh key lại sau restart | Recovery có thể tạo duplicate | Restart test với persisted operation ID |
| Serialize payload mỗi lần retry từ mutable object | Fingerprint mismatch hoặc business request khác | Assert body bytes bằng nhau |
| Provider chỉ check key trong memory | Duplicate giữa instances/restart | Integration test nhiều instances/DB unique constraint |
| Check-then-insert không atomic | Race tạo hai side effects | Concurrent test + unique constraint |
| Không scope key theo tenant/operation | Cross-tenant collision hoặc response leak | Test merchant/operation namespace |
| Key retention ngắn hơn retry window | Retry trễ có thể tạo side effect mới | Contract test expiry behavior |
| Lưu payment và idempotency record ở hai transaction độc lập | Một record commit, record kia mất | Fault test giữa các commits |
| Retry mọi IOException | Retry TLS/DNS/config errors, load storm | Unit tests cho classifier |
| Retry 409/422 | Lặp lỗi permanent | Assert attempt count bằng 1 |
| Không tôn trọng Retry-After | Quá tải provider | 429 test với delta-seconds và HTTP-date |
| Backoff nằm ngoài deadline | Logical operation kéo dài quá SLA | Fake clock/deadline tests |
| Dùng sleep trên event-loop | Block các request reactive khác | Thread diagnostics/load test |
| Không đo unknown outcome | Mất dấu payment đã commit nhưng client chưa biết | Dashboard outcome UNKNOWN |
| Log raw key/body | Rò rỉ payment data | Log redaction test/review |

## 23. Tiêu chí nghiệm thu bài thực hành

Hoàn thành lab khi tất cả điều kiện dưới đây được kiểm chứng:

### 23.1. Client

- [ ] Logical operation ID được tạo một lần và persist trước HTTP call.
- [ ] Idempotency key lấy từ operation ID, không sinh lại ở retry.
- [ ] Request body được serialize một lần và replay được.
- [ ] RestClient instance được reuse theo lifecycle.
- [ ] Retry có max attempts, jitter/backoff và overall budget.
- [ ] Chỉ transport/status errors được policy cho phép mới retry.
- [ ] 4xx permanent và TLS/DNS config errors không bị retry mù.
- [ ] Attempts exhausted sau possible commit được ghi `UNKNOWN`.

### 23.2. Provider

- [ ] Idempotency key có unique scope theo merchant và operation.
- [ ] Provider lưu request fingerprint.
- [ ] Cùng key/cùng payload trả kết quả đã lưu.
- [ ] Cùng key/khác payload trả conflict.
- [ ] Duplicate đồng thời không tạo hai side effects.
- [ ] Payment effect và idempotency result commit nhất quán.
- [ ] `IN_PROGRESS` có lease/recovery policy.
- [ ] Retention phù hợp caller retry/reconciliation window.

### 23.3. Kiểm thử và vận hành

- [ ] Test response bị mất **sau khi provider commit**.
- [ ] Assert attempts > 1 nhưng side effects = 1.
- [ ] Assert mọi attempts dùng cùng key/body.
- [ ] Test conflict, concurrent duplicate và operation IDs khác nhau.
- [ ] Test permanent errors không retry.
- [ ] Test deadline/attempt exhaustion và status lookup/reconciliation.
- [ ] Metrics phân biệt logical operations với HTTP attempts.
- [ ] Logs/traces không lộ payment body, Authorization hoặc secrets.
- [ ] Runbook xác định được operation outcome unknown.

## 24. Câu hỏi tự đánh giá

1. Idempotency key đại diện cho HTTP attempt hay logical business operation?
2. Vì sao key cần được persist trước khi gọi provider?
3. Tại sao serialize payload một lần trước retry loop?
4. Provider cần lưu những field nào để phát hiện cùng key nhưng payload khác?
5. Vì sao unique constraint cần nằm ở database?
6. Điều gì xảy ra nếu payment commit nhưng idempotency record không commit?
7. Vì sao TCP reset sau POST không chứng minh payment thất bại?
8. Vì sao idempotency key không phải authentication token?
9. Cùng key đang `IN_PROGRESS` thì provider nên trả hành vi nào?
10. Retry 429 cần xử lý header nào?
11. Vì sao retry count phải tính attempt đầu tiên?
12. Vì sao `Thread.sleep` không phù hợp với WebClient event-loop?
13. Khi attempts hết mà không có response, caller nên lưu state nào?
14. Khi idempotency retention hết, có thể retry cùng key an toàn không?
15. Vì sao transactional outbox vẫn cần downstream idempotency?

### 24.1. Gợi ý trả lời ngắn

1. Logical business operation.
2. Để recovery sau crash dùng lại cùng key.
3. Đảm bảo payload semantics/bytes không thay đổi.
4. Scope, operation, method/endpoint và payload fingerprint.
5. Vì check-then-insert ở application có race giữa instances.
6. Retry có thể tạo side effect thứ hai.
7. Server có thể đã commit trước khi response mất.
8. Key chỉ deduplicate; authorization vẫn phải kiểm tra.
9. Chờ có giới hạn, trả in-progress hoặc status lookup theo contract.
10. `Retry-After`.
11. Để `maxAttempts` biểu thị tổng số lần gửi.
12. Nó block thread đang phục vụ nhiều I/O events.
13. `UNKNOWN`/reconciliation required.
14. Không, trừ khi có lookup hoặc dedupe guarantee khác.
15. Outbox là at-least-once delivery; downstream vẫn phải chống duplicate effect.

## 25. Tổng kết

Một thao tác ghi qua HTTP có thể thành công ở provider dù client không nhận được response. Vì vậy retry POST chỉ an toàn khi identity của logical operation được giữ ổn định và provider thực thi idempotency contract.

- Sinh **một idempotency key cho một logical write operation**, persist trước network call và dùng lại qua retry/restart.
- Gửi **cùng key và cùng payload semantics** ở mọi attempt; request body phải replayable.
- Provider cần unique scoped key, request fingerprint, state `IN_PROGRESS/COMPLETED`, transaction nhất quán và response replay.
- Retry có bounded attempts, backoff/jitter, timeout/deadline và classifier; không retry mù 4xx, DNS/TLS configuration failures hoặc mọi exception.
- Khi request có thể đã tới provider nhưng client không nhận kết quả, ghi **UNKNOWN**, tra cứu/reconcile trước khi tạo business operation mới.
- Test quan trọng nhất là **provider commit rồi response bị mất**; assert nhiều HTTP attempts nhưng chỉ một side effect.
- Theo dõi logical operations, attempts, retries, idempotency replays/conflicts và unknown outcomes riêng biệt.

Trong module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, bài lab kết nối retry policy, HTTP request body, timeout, transport failure, observability và connection handling với một yêu cầu nghiệp vụ cụ thể: **không tạo payment trùng khi response bị mất**. Mạng có thể giao request nhiều lần hoặc làm mất response; idempotency contract giúp business effect được xử lý an toàn trong giới hạn đã thống nhất giữa client và provider.
