# Tiếp nhận webhook qua inbound adapter và xác minh tính hợp lệ tại biên

## 1. Webhook là một inbound adapter từ hệ thống bên ngoài

Một cổng thanh toán gửi webhook khi giao dịch chuyển sang trạng thái thành công hoặc thất bại. Ứng dụng nhận HTTP request, nhưng không thể coi request là đáng tin chỉ vì nó đến đúng URL.

Webhook phải đi qua **inbound adapter** chịu trách nhiệm xác minh nguồn gửi và tính toàn vẹn của thông điệp, kiểm tra cấu trúc payload, ánh xạ dữ liệu provider sang command của application rồi gọi input port. Use case áp dụng quy tắc thanh toán và xử lý sự kiện trùng; persistence adapter lưu kết quả.

```mermaid
flowchart TB
    PROVIDER["Payment provider"]
    EDGE["HTTPS endpoint / size limit"]
    VERIFY["Webhook inbound adapter<br/>verify signature + timestamp"]
    PARSE["Parse and validate payload"]
    PORT["ProcessPaymentWebhook input port"]
    UC["Use case<br/>tenant + business rules + idempotency"]
    TX["Transaction / inbox / payment store"]
    DB[("Database")]
    PROVIDER --> EDGE --> VERIFY --> PARSE --> PORT --> UC --> TX --> DB
```

**Xác minh chữ ký trên raw request body trước khi parse JSON.** Nếu parse rồi serialize lại, khoảng trắng, thứ tự field, escape sequence hoặc encoding có thể thay đổi; chữ ký trên bytes gốc sẽ không còn khớp.

Bài thuộc chương **Tích hợp bên ngoài** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Module hướng tới việc tách chính sách nghiệp vụ khỏi giao diện, database và framework theo Dependency Rule; thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc để hệ thống dễ thay đổi.

Sau bài này, bạn có thể thiết kế webhook endpoint an toàn, xác minh HMAC/timestamp, kiểm tra payload ở biên, ánh xạ provider event vào input port, xử lý duplicate/retry và kiểm thử chữ ký sai, payload lỗi hoặc sự kiện được gửi lặp.

## 2. Trách nhiệm tại từng ranh giới

| Thành phần | Trách nhiệm | Không nên làm |
| --- | --- | --- |
| Reverse proxy/HTTP server | TLS, giới hạn body, timeout, rate limit | Coi IP nguồn là bằng chứng duy nhất |
| Webhook inbound adapter | Xác minh chữ ký/timestamp, parse/schema validation, map provider DTO | Chứa quy tắc chuyển trạng thái thanh toán |
| Application input port/use case | Tenant binding, idempotency, điều phối và quy tắc nghiệp vụ | Import HTTP, JSON library hoặc provider SDK |
| Output ports | Tra cứu provider account, inbox, payment store, transaction boundary | Lộ SQL/JPA type vào application |
| Outbound adapters | JDBC/ORM và transaction manager | Tự quyết định chính sách thanh toán |

Chữ ký hợp lệ chỉ chứng minh request được tạo bởi bên nắm secret theo giao thức đã thỏa thuận. Nó **không chứng minh** payload đúng nghiệp vụ, payment tồn tại, tenant hợp lệ, event chưa xử lý hoặc event đến đúng thứ tự. Vì vậy, xác minh chữ ký là điều kiện ở biên; use case vẫn phải kiểm tra dữ liệu và quyền tác động.

## 3. Xác minh chữ ký trên raw body

Mỗi provider có định dạng header, cách ghép timestamp/body và thuật toán riêng. Ví dụ dưới đây **định nghĩa một giao thức minh họa**:

- Header `X-Webhook-Timestamp` chứa Unix epoch seconds dạng chữ số.
- Header `X-Webhook-Signature` chứa 64 ký tự hex của HMAC-SHA256.
- Bytes được ký là `timestampHeader + "." + rawBody`.
- Timestamp chỉ hợp lệ trong cửa sổ thời gian cấu hình.

Trong production phải thay đúng công thức/header theo tài liệu provider; không áp dụng công thức minh họa cho provider khác.

### 3.1. HMAC verifier

```java
// example/adapter/webhook/HmacWebhookVerifier.java
package example.adapter.webhook;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.DateTimeException;
import java.time.Duration;
import java.time.Instant;
import java.util.HexFormat;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacWebhookVerifier {
    private final byte[] secret;
    private final Clock clock;
    private final Duration tolerance;

    public HmacWebhookVerifier(
            byte[] secret, Clock clock, Duration tolerance) {
        Objects.requireNonNull(secret, "secret");
        if (secret.length < 32) {
            throw new IllegalArgumentException("Webhook secret quá ngắn");
        }
        this.secret = secret.clone();
        this.clock = Objects.requireNonNull(clock, "clock");
        this.tolerance = Objects.requireNonNull(tolerance, "tolerance");
        if (tolerance.isNegative() || tolerance.isZero()) {
            throw new IllegalArgumentException("Tolerance phải dương");
        }
    }

    public boolean verify(
            byte[] rawBody, String timestampHeader, String signatureHex) {
        if (rawBody == null || timestampHeader == null
                || !timestampHeader.matches("[0-9]{1,12}")
                || signatureHex == null
                || !signatureHex.matches("[0-9a-fA-F]{64}")) {
            return false;
        }

        final Instant signedAt;
        try {
            signedAt = Instant.ofEpochSecond(
                    Long.parseLong(timestampHeader));
        } catch (NumberFormatException | DateTimeException ex) {
            return false;
        }

        Instant now = clock.instant();
        if (signedAt.isBefore(now.minus(tolerance))
                || signedAt.isAfter(now.plus(tolerance))) {
            return false;
        }

        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            mac.update(timestampHeader.getBytes(StandardCharsets.US_ASCII));
            mac.update((byte) '.');
            byte[] expected = mac.doFinal(rawBody);
            byte[] supplied = HexFormat.of().parseHex(signatureHex);
            return MessageDigest.isEqual(expected, supplied);
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException(
                    "Không thể khởi tạo HMAC verifier", ex);
        }
    }
}
```

Tạo `Mac` mới cho mỗi lần xác minh vì `Mac` không an toàn khi dùng chung đồng thời. Dùng `MessageDigest.isEqual` để so sánh chữ ký; giữ timestamp trong phần dữ liệu được ký và kiểm tra freshness riêng. Secret lấy từ secret manager/configuration an toàn, không hard-code hoặc ghi log. Cửa sổ thời gian phải đủ cho clock skew hợp lý nhưng không quá rộng; đồng bộ clock giữa các node.

Verifier kiểm tra định dạng và độ dài chữ ký trước khi decode. Nếu provider hỗ trợ nhiều secret trong giai đoạn rotate, thử các secret active theo chính sách rõ ràng và giới hạn thời gian overlap.

### 3.2. Test chữ ký hợp lệ, body bị sửa và timestamp cũ

```java
// example/adapter/webhook/HmacWebhookVerifierTest.java — JUnit 5
package example.adapter.webhook;

import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class HmacWebhookVerifierTest {
    private static final byte[] SECRET =
            "0123456789abcdef0123456789abcdef"
                    .getBytes(StandardCharsets.UTF_8);
    private static final Instant NOW =
            Instant.parse("2026-12-10T10:00:00Z");

    private String sign(String timestamp, byte[] body) throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(SECRET, "HmacSHA256"));
        mac.update(timestamp.getBytes(StandardCharsets.US_ASCII));
        mac.update((byte) '.');
        return HexFormat.of().formatHex(mac.doFinal(body));
    }

    @Test
    void acceptsValidSignatureForOriginalBytes() throws Exception {
        byte[] body = "{\"id\":\"evt-1\"}".getBytes(StandardCharsets.UTF_8);
        String timestamp = Long.toString(NOW.getEpochSecond());
        var verifier = new HmacWebhookVerifier(
                SECRET, Clock.fixed(NOW, ZoneOffset.UTC),
                Duration.ofMinutes(5));
        assertTrue(verifier.verify(body, timestamp, sign(timestamp, body)));
    }

    @Test
    void rejectsBodyChangedAfterSigning() throws Exception {
        byte[] original =
                "{\"id\":\"evt-1\"}".getBytes(StandardCharsets.UTF_8);
        byte[] changed =
                "{\"id\": \"evt-1\"}".getBytes(StandardCharsets.UTF_8);
        String timestamp = Long.toString(NOW.getEpochSecond());
        var verifier = new HmacWebhookVerifier(
                SECRET, Clock.fixed(NOW, ZoneOffset.UTC),
                Duration.ofMinutes(5));
        assertFalse(verifier.verify(
                changed, timestamp, sign(timestamp, original)));
    }

    @Test
    void rejectsExpiredTimestamp() throws Exception {
        byte[] body = "{}".getBytes(StandardCharsets.UTF_8);
        String oldTimestamp = Long.toString(
                NOW.minus(Duration.ofMinutes(20)).getEpochSecond());
        var verifier = new HmacWebhookVerifier(
                SECRET, Clock.fixed(NOW, ZoneOffset.UTC),
                Duration.ofMinutes(5));
        assertFalse(verifier.verify(
                body, oldTimestamp, sign(oldTimestamp, body)));
    }
}
```

Test dùng secret/timestamp cố định để kết quả lặp lại được. Nó kiểm tra verifier theo giao thức minh họa, chưa chứng minh tương thích provider thật; cần thêm fixture từ tài liệu/provider sandbox và kiểm thử secret rotation nếu có.

## 4. Xác minh trước khi parse và map payload

Controller nhận raw bytes. Đừng khai báo `@RequestBody ProviderPayload` nếu framework sẽ deserialize JSON trước khi code xác minh chữ ký.

```java
// example/adapter/webhook/ProviderPaymentPayload.java
package example.adapter.webhook;

import com.fasterxml.jackson.annotation.JsonProperty;

public record ProviderPaymentPayload(
        @JsonProperty("id") String id,
        @JsonProperty("type") String type,
        @JsonProperty("account") String accountReference,
        @JsonProperty("payment_reference") String paymentReference,
        @JsonProperty("amount_minor") Long amountMinor,
        @JsonProperty("currency") String currency,
        @JsonProperty("status") String status) {

    public boolean hasRequiredFields() {
        return id != null && !id.isBlank()
                && type != null && !type.isBlank()
                && accountReference != null && !accountReference.isBlank()
                && paymentReference != null && !paymentReference.isBlank()
                && amountMinor != null && amountMinor >= 0
                && currency != null && currency.matches("[A-Z]{3}")
                && status != null && !status.isBlank();
    }
}
```

```java
// example/adapter/webhook/PaymentWebhookController.java
package example.adapter.webhook;

import com.fasterxml.jackson.databind.ObjectMapper;
import example.application.ProcessPaymentWebhookInputPort;
import example.application.ProcessPaymentWebhookCommand;
import example.domain.PaymentStatus;
import java.io.IOException;
import java.util.Objects;
import org.springframework.http.MediaType;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/webhooks/payments")
public final class PaymentWebhookController {
    private final HmacWebhookVerifier verifier;
    private final ObjectMapper json;
    private final ProcessPaymentWebhookInputPort processWebhook;

    public PaymentWebhookController(
            HmacWebhookVerifier verifier,
            ObjectMapper json,
            ProcessPaymentWebhookInputPort processWebhook) {
        this.verifier = Objects.requireNonNull(verifier);
        this.json = Objects.requireNonNull(json);
        this.processWebhook = Objects.requireNonNull(processWebhook);
    }

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<Void> receive(
            @RequestHeader(
                    name = "X-Webhook-Timestamp", required = false)
                    String timestamp,
            @RequestHeader(
                    name = "X-Webhook-Signature", required = false)
                    String signature,
            @RequestBody byte[] rawBody) {

        if (!verifier.verify(rawBody, timestamp, signature)) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED).build();
        }

        final ProviderPaymentPayload payload;
        try {
            payload = json.readValue(rawBody, ProviderPaymentPayload.class);
        } catch (IOException ex) {
            return ResponseEntity.badRequest().build();
        }

        if (!payload.hasRequiredFields()
                || !"payment.updated".equals(payload.type())) {
            return ResponseEntity.badRequest().build();
        }

        final PaymentStatus status;
        try {
            status = mapStatus(payload.status());
        } catch (IllegalArgumentException ex) {
            return ResponseEntity.badRequest().build();
        }

        processWebhook.process(new ProcessPaymentWebhookCommand(
                "provider-x",
                payload.id(),
                payload.accountReference(),
                payload.paymentReference(),
                payload.amountMinor(),
                payload.currency(),
                status));

        // Event đã được xử lý đồng bộ hoặc được nhận diện là duplicate.
        return ResponseEntity.ok().build();
    }

    private PaymentStatus mapStatus(String providerStatus) {
        return switch (providerStatus) {
            case "processing" -> PaymentStatus.PENDING;
            case "succeeded" -> PaymentStatus.PAID;
            case "failed" -> PaymentStatus.FAILED;
            default -> throw new IllegalArgumentException(
                    "Trạng thái provider chưa được hỗ trợ");
        };
    }
}
```

`provider-x` là định danh integration được cấu hình ở adapter. Trong hệ thống nhiều provider, không lấy tên provider tùy ý từ payload rồi chọn secret theo giá trị đó mà không có allowlist.

### 4.1. Giới hạn kích thước và định dạng request

`@RequestBody byte[]` đọc toàn bộ body vào bộ nhớ. Vì vậy, giới hạn kích thước phải được cấu hình ở reverse proxy và HTTP server trước khi request được xử lý; không chỉ kiểm tra sau khi đã đọc xong. Cũng cần:

- Chỉ chấp nhận content type provider cam kết, thường là `application/json`.
- Đặt giới hạn body phù hợp với kích thước event thực tế.
- Đặt timeout đọc request và giới hạn concurrency/rate.
- Không ghi raw body hoặc signature vào log nếu payload có dữ liệu nhạy cảm.
- Nếu proxy nén/giải nén hoặc biến đổi body, xác nhận adapter nhận đúng bytes provider đã ký.

IP allowlist có thể là lớp phòng vệ bổ sung, nhưng không thay thế chữ ký. IP provider có thể thay đổi; NAT/proxy và cấu hình mạng sai cũng có thể làm allowlist không đủ tin cậy.

### 4.2. Schema validation không thay thế nghiệp vụ

`hasRequiredFields()` chỉ kiểm tra hình dạng payload. Use case vẫn cần xác minh provider account đã đăng ký và thuộc tenant nào, payment reference có tồn tại trong tenant đó, amount/currency có khớp, trạng thái mới có hợp lệ và event ID chưa được xử lý.

Không nhận `tenantId` từ payload như một nguồn quyền. Tenant phải được suy ra từ **mapping provider account đã đăng ký** hoặc cấu hình tin cậy.

## 5. Application xử lý event bằng input port

Application không nhận HTTP request, ObjectMapper hoặc provider DTO. Nó nhận command đã được adapter xác minh và ánh xạ:

```java
// example/domain/PaymentStatus.java
package example.domain;

public enum PaymentStatus {
    PENDING, PAID, FAILED
}
```

```java
// example/application/ProcessPaymentWebhookCommand.java
package example.application;

import example.domain.PaymentStatus;

public record ProcessPaymentWebhookCommand(
        String provider,
        String eventId,
        String providerAccountReference,
        String paymentReference,
        long amountMinor,
        String currency,
        PaymentStatus status) {

    public ProcessPaymentWebhookCommand {
        if (provider == null || provider.isBlank()
                || eventId == null || eventId.isBlank()
                || providerAccountReference == null
                || providerAccountReference.isBlank()
                || paymentReference == null || paymentReference.isBlank()
                || amountMinor < 0
                || currency == null || currency.isBlank()
                || status == null) {
            throw new IllegalArgumentException("Webhook command không hợp lệ");
        }
    }
}
```

```java
// example/application/WebhookResult.java
package example.application;

public enum WebhookResult {
    APPLIED, DUPLICATE
}
```

```java
// example/application/ProcessPaymentWebhookInputPort.java
package example.application;

public interface ProcessPaymentWebhookInputPort {
    // Chỉ gọi sau khi inbound adapter xác minh chữ ký và chuẩn hóa payload.
    WebhookResult process(ProcessPaymentWebhookCommand command);
}
```

### 5.1. Các output ports

```java
// example/application/ProviderAccountDirectory.java
package example.application;

import example.domain.TenantId;
import java.util.Optional;

public interface ProviderAccountDirectory {
    Optional<TenantId> tenantFor(
            String provider, String providerAccountReference);
}
```

```java
// example/application/WebhookInbox.java
package example.application;

import java.time.Instant;

public interface WebhookInbox {
    /** Atomically records an unseen event; false means duplicate. */
    boolean recordIfAbsent(
            String provider,
            String providerAccountReference,
            String eventId,
            Instant receivedAt);
}
```

```java
// example/application/PaymentStore.java
package example.application;

import example.domain.Payment;
import example.domain.TenantId;
import java.util.Optional;

public interface PaymentStore {
    // Truy vấn phải giới hạn trong tenantId được truyền vào.
    Optional<Payment> findByProviderReference(
            TenantId tenantId, String provider, String paymentReference);
    void save(Payment payment);
}
```

```java
// example/application/WebhookUnitOfWork.java
package example.application;

import java.util.function.Supplier;

public interface WebhookUnitOfWork {
    WebhookResult inTransaction(Supplier<WebhookResult> work);
}
```

`WebhookInbox.recordIfAbsent` phải được thực thi atomically bằng unique key, ví dụ `(provider, provider_account_reference, event_id)`. `WebhookUnitOfWork` bảo đảm ghi inbox và cập nhật payment cùng nằm trong một transaction. Nếu inbox được commit trước rồi cập nhật payment thất bại, lần retry sau sẽ bị coi là duplicate và payment không bao giờ được cập nhật.

### 5.2. Domain kiểm tra chuyển trạng thái

```java
// example/domain/TenantId.java
package example.domain;

public record TenantId(String value) {
    public TenantId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Tenant ID không hợp lệ");
        }
    }
}
```

```java
// example/domain/Payment.java
package example.domain;

import java.util.Objects;

public record Payment(
        String id,
        TenantId tenantId,
        String providerReference,
        long expectedAmountMinor,
        String currency,
        PaymentStatus status) {

    public Payment {
        if (id == null || id.isBlank()
                || providerReference == null || providerReference.isBlank()
                || expectedAmountMinor < 0
                || currency == null || currency.isBlank()) {
            throw new IllegalArgumentException("Payment không hợp lệ");
        }
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(status, "status");
    }

    public Payment applyProviderStatus(
            PaymentStatus next, long amountMinor, String eventCurrency) {
        if (amountMinor != expectedAmountMinor
                || !currency.equals(eventCurrency)) {
            throw new PaymentMismatch();
        }
        if (status != PaymentStatus.PENDING && status != next) {
            throw new InvalidPaymentTransition();
        }
        return new Payment(
                id, tenantId, providerReference,
                expectedAmountMinor, currency, next);
    }

    public static final class PaymentMismatch extends RuntimeException {}
    public static final class InvalidPaymentTransition
            extends RuntimeException {}
}
```

Ví dụ đặt hai exception domain lồng trong `Payment` để giữ code ngắn; dự án lớn có thể tách thành class riêng với message và mã lỗi rõ ràng.

### 5.3. Use case xử lý idempotency trong transaction

```java
// example/application/ProcessPaymentWebhookInteractor.java
package example.application;

import example.domain.Payment;
import example.domain.TenantId;
import java.time.Clock;
import java.util.Objects;

public final class ProcessPaymentWebhookInteractor
        implements ProcessPaymentWebhookInputPort {
    private final ProviderAccountDirectory providerAccounts;
    private final WebhookInbox inbox;
    private final PaymentStore payments;
    private final WebhookUnitOfWork unitOfWork;
    private final Clock clock;

    public ProcessPaymentWebhookInteractor(
            ProviderAccountDirectory providerAccounts,
            WebhookInbox inbox,
            PaymentStore payments,
            WebhookUnitOfWork unitOfWork,
            Clock clock) {
        this.providerAccounts = Objects.requireNonNull(providerAccounts);
        this.inbox = Objects.requireNonNull(inbox);
        this.payments = Objects.requireNonNull(payments);
        this.unitOfWork = Objects.requireNonNull(unitOfWork);
        this.clock = Objects.requireNonNull(clock);
    }

    @Override
    public WebhookResult process(ProcessPaymentWebhookCommand command) {
        Objects.requireNonNull(command, "command");
        TenantId tenant = providerAccounts.tenantFor(
                        command.provider(),
                        command.providerAccountReference())
                .orElseThrow(UnknownProviderAccount::new);

        return unitOfWork.inTransaction(() -> {
            boolean firstDelivery = inbox.recordIfAbsent(
                    command.provider(),
                    command.providerAccountReference(),
                    command.eventId(),
                    clock.instant());
            if (!firstDelivery) {
                return WebhookResult.DUPLICATE;
            }

            Payment payment = payments.findByProviderReference(
                            tenant, command.provider(),
                            command.paymentReference())
                    .orElseThrow(PaymentNotFound::new);
            if (!payment.tenantId().equals(tenant)) {
                throw new TenantScopeViolation();
            }

            Payment updated = payment.applyProviderStatus(
                    command.status(),
                    command.amountMinor(),
                    command.currency());
            payments.save(updated);
            return WebhookResult.APPLIED;
        });
    }

    public static final class UnknownProviderAccount
            extends RuntimeException {}
    public static final class PaymentNotFound extends RuntimeException {}
    public static final class TenantScopeViolation extends RuntimeException {}
}
```

`UnknownProviderAccount`, `PaymentNotFound` và `TenantScopeViolation` là application exceptions. Nếu payment không tồn tại hoặc dữ liệu mismatch, transaction phải rollback cả inbox marker để event có thể được xử lý lại sau khi nguyên nhân được khắc phục hoặc đưa vào luồng xử lý thủ công. Không trả tenant từ payload trực tiếp vào `PaymentStore`.

## 6. Idempotency, transaction và phản hồi cho provider

Provider có thể gửi lại event khi timeout, nhận response không thành công hoặc retry theo lịch. Webhook handler phải **idempotent**: cùng event được giao nhiều lần không làm side effect lặp lại.

Một triển khai database có thể dùng unique constraint:

```sql
CREATE TABLE webhook_inbox (
    provider VARCHAR(80) NOT NULL,
    provider_account_reference VARCHAR(160) NOT NULL,
    event_id VARCHAR(200) NOT NULL,
    received_at TIMESTAMP NOT NULL,
    PRIMARY KEY (provider, provider_account_reference, event_id)
);
```

Ví dụ PostgreSQL để insert atomically:

```sql
INSERT INTO webhook_inbox (
    provider, provider_account_reference, event_id, received_at
)
VALUES (?, ?, ?, ?)
ON CONFLICT (provider, provider_account_reference, event_id)
DO NOTHING;
```

Nếu số row insert là 1, event mới; nếu 0, event đã được nhận. Câu SQL này đặc thù PostgreSQL; database khác cần cú pháp/transaction bảo đảm atomicity tương đương. Không dùng HashSet trong memory làm cơ chế idempotency production vì nhiều instance và restart sẽ làm mất bảo đảm.

**Inbox insert và payment update phải cùng transaction.** `WebhookUnitOfWork` có thể được hiện thực bằng transaction manager/`TransactionTemplate` ở adapter; application không cần import `@Transactional` hoặc Spring:

```java
// example/adapter/jdbc/SpringWebhookUnitOfWork.java
package example.adapter.jdbc;

import example.application.WebhookUnitOfWork;
import example.application.WebhookResult;
import java.util.function.Supplier;
import org.springframework.transaction.support.TransactionTemplate;

public final class SpringWebhookUnitOfWork implements WebhookUnitOfWork {
    private final TransactionTemplate transactions;

    public SpringWebhookUnitOfWork(TransactionTemplate transactions) {
        this.transactions = transactions;
    }

    @Override
    public WebhookResult inTransaction(Supplier<WebhookResult> work) {
        return transactions.execute(status -> work.get());
    }
}
```

`WebhookInbox` và `PaymentStore` phải dùng cùng transaction manager/transaction resource để rollback cùng nhau. Nếu payment update gọi một dịch vụ ngoài database, transaction local không thể rollback side effect từ dịch vụ đó; cần outbox, saga hoặc giao thức idempotent phù hợp.

### 6.1. Chọn response theo trạng thái xử lý

| Tình huống | Phản hồi thường dùng | Lý do |
| --- | --- | --- |
| Chữ ký thiếu/sai hoặc timestamp hết hạn | 401/403 | Không chấp nhận request không xác thực |
| Body không parse được hoặc schema sai | 400 | Request không hợp lệ; kiểm tra provider có retry lỗi 4xx không |
| Event đã xử lý | 200 | Acknowledge duplicate để provider ngừng retry |
| Event xử lý thành công đồng bộ | 200 | Đã commit kết quả |
| Lỗi hạ tầng tạm thời trước khi commit | 5xx/503 | Cho provider cơ hội retry theo contract |
| Đưa event vào queue bền vững rồi xử lý async | 202 | Chỉ trả sau khi đã lưu bền vững vào queue/inbox |

Provider có chính sách retry khác nhau. Một số retry khi timeout/5xx; một số có giới hạn hoặc xử lý 4xx đặc biệt. Hãy đọc hợp đồng provider và cấu hình response tương ứng. **Không trả 200 trước khi event được xử lý hoặc lưu bền vững**, nếu không event có thể mất mà provider không gửi lại.

### 6.2. Replay protection khác idempotency

- **Timestamp/signature freshness** giới hạn thời gian một request đã ký có thể được phát lại.
- **Event ID idempotency** ngăn cùng một sự kiện tạo side effect nhiều lần.

Cần cả hai. Một event mới có timestamp hợp lệ vẫn có thể là duplicate; một event cũ đã được xử lý có thể bị provider gửi lại sau cửa sổ freshness. Chính sách retry muộn phải dựa trên provider contract, ví dụ provider tạo signature/timestamp mới cho mỗi lần giao hoặc có cơ chế xác minh retry chính thức.

### 6.3. Event đến sai thứ tự

Event `payment.failed` có thể đến sau `payment.succeeded` do retry hoặc xử lý bất đồng bộ. Domain state machine phải từ chối chuyển trạng thái bất hợp lệ hoặc dùng version/sequence do provider cung cấp để xác định event mới hơn. Không lấy thời điểm nhận webhook làm thứ tự nghiệp vụ tuyệt đối.

## 7. Kiểm thử inbound adapter và use case

### 7.1. Test duplicate không cập nhật payment lần nữa

Test dưới đây dùng fake ports để xác nhận orchestration. Fake transaction chạy trực tiếp; nó **không kiểm tra rollback/atomicity của database thật**.

```java
// example/application/ProcessPaymentWebhookInteractorTest.java — JUnit 5
package example.application;

import example.domain.Payment;
import example.domain.PaymentStatus;
import example.domain.TenantId;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.HashSet;
import java.util.Optional;
import java.util.Set;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ProcessPaymentWebhookInteractorTest {
    @Test
    void duplicateEventDoesNotApplyPaymentTwice() {
        Set<String> seen = new HashSet<>();
        int[] saves = {0};
        TenantId tenant = new TenantId("T-9");
        Payment payment = new Payment(
                "P-1", tenant, "pay-42", 25_000L,
                "VND", PaymentStatus.PENDING);

        ProviderAccountDirectory directory =
                (provider, account) -> Optional.of(tenant);
        WebhookInbox inbox = (provider, account, event, at) ->
                seen.add(provider + ":" + account + ":" + event);
        PaymentStore store = new PaymentStore() {
            public Optional<Payment> findByProviderReference(
                    TenantId t, String provider, String reference) {
                return Optional.of(payment);
            }
            public void save(Payment updated) {
                saves[0]++;
                assertEquals(PaymentStatus.PAID, updated.status());
            }
        };
        WebhookUnitOfWork transaction = work -> work.get();
        var useCase = new ProcessPaymentWebhookInteractor(
                directory, inbox, store, transaction,
                Clock.fixed(Instant.parse("2026-12-10T10:00:00Z"),
                        ZoneOffset.UTC));
        var command = new ProcessPaymentWebhookCommand(
                "provider-x", "evt-1", "acct-9", "pay-42",
                25_000L, "VND", PaymentStatus.PAID);

        assertEquals(WebhookResult.APPLIED, useCase.process(command));
        assertEquals(WebhookResult.DUPLICATE, useCase.process(command));
        assertEquals(1, saves[0]);
    }
}
```

### 7.2. Test controller từ chối chữ ký sai trước khi gọi application

```java
// example/adapter/webhook/PaymentWebhookControllerTest.java — JUnit 5
package example.adapter.webhook;

import com.fasterxml.jackson.databind.ObjectMapper;
import example.application.ProcessPaymentWebhookInputPort;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class PaymentWebhookControllerTest {
    @Test
    void invalidSignatureIsRejectedBeforeJsonParsing() {
        byte[] secret =
                "0123456789abcdef0123456789abcdef"
                        .getBytes(StandardCharsets.UTF_8);
        var verifier = new HmacWebhookVerifier(
                secret,
                Clock.fixed(Instant.parse("2026-12-10T10:00:00Z"),
                        ZoneOffset.UTC),
                Duration.ofMinutes(5));
        ProcessPaymentWebhookInputPort input =
                mock(ProcessPaymentWebhookInputPort.class);
        var controller = new PaymentWebhookController(
                verifier, new ObjectMapper(), input);

        // Body cố ý không phải JSON: signature phải bị từ chối trước parse.
        var response = controller.receive(
                "1796896800", "0".repeat(64),
                "{".getBytes(StandardCharsets.UTF_8));

        assertEquals(401, response.getStatusCode().value());
        verifyNoInteractions(input);
    }
}
```

Test gọi trực tiếp controller để xác nhận adapter không parse JSON/use input port khi signature sai. Integration test với MockMvc/WebTestClient cần bổ sung để kiểm tra HTTP binding, content type, body size limit, security configuration và response thực tế.

### 7.3. Integration test cần có trước production

- Dùng fixture signature từ provider sandbox; xác nhận raw bytes đúng định dạng.
- Secret cũ/mới trong giai đoạn rotation; secret hết hạn bị từ chối.
- Timestamp thiếu, quá cũ, quá xa tương lai và chữ ký không đúng độ dài.
- JSON hợp lệ nhưng event type/status không hỗ trợ.
- Provider account không được đăng ký; tenant mapping không lấy từ payload.
- Hai request cùng event đến đồng thời; chỉ một transaction được apply.
- Payment update thất bại sau inbox insert; transaction rollback để retry có thể xử lý.
- Tenant/payment reference không khớp, amount/currency sai và event sai thứ tự.
- Response timeout sau commit; provider retry và nhận duplicate 200.

## 8. Lỗi thiết kế thường gặp

| Phản mẫu | Rủi ro | Cách sửa |
| --- | --- | --- |
| Parse JSON rồi mới xác minh chữ ký | Chữ ký kiểm tra trên bytes đã biến đổi | Xác minh raw body trước deserialize |
| Chỉ kiểm tra IP nguồn | Request giả mạo có thể đi qua proxy/mạng cho phép | Xác minh chữ ký theo provider contract |
| Không kiểm tra timestamp | Request đã ký có thể replay lâu dài | Timestamp freshness + event ID deduplication |
| Tin tenant trong payload | Có thể ghi dữ liệu sang tenant khác | Resolve tenant từ provider account đã đăng ký |
| Dedupe bằng cache/in-memory set | Mất idempotency khi restart hoặc chạy nhiều instance | Unique constraint/inbox bền vững |
| Commit inbox trước payment update | Retry bị duplicate dù business update chưa thành công | Cùng transaction hoặc durable workflow |
| Trả 200 trước khi lưu bền vững | Provider ngừng retry, event bị mất | Chỉ acknowledge sau commit hoặc durable enqueue |
| Controller cập nhật payment trực tiếp | Quy tắc nghiệp vụ nằm ở adapter | Map command rồi gọi application input port |
| Log raw body/secret/signature | Lộ dữ liệu nhạy cảm | Log event ID/correlation ID và metadata đã lọc |

## 9. Checklist tiếp nhận webhook

1. Endpoint dùng HTTPS và có giới hạn body, timeout, rate/concurrency?
2. Signature được xác minh trên đúng raw bytes theo tài liệu provider?
3. Timestamp/freshness và constant-time signature comparison được thực hiện?
4. Secret được quản lý an toàn, có rotation và không xuất hiện trong log?
5. JSON/schema/event type được kiểm tra sau khi xác minh?
6. Provider account được map sang tenant từ nguồn đáng tin, không lấy tenant tùy ý từ payload?
7. Input port nhận application command, không nhận HTTP/provider framework type?
8. Event ID có unique constraint và xử lý duplicate atomically?
9. Inbox marker và business update cùng transaction hoặc có workflow bền vững tương đương?
10. Response code tuân theo retry contract của provider?
11. Test bao phủ chữ ký sai, body bị sửa, replay, duplicate concurrency, rollback và tenant mismatch?

## 10. Bài tập tự đánh giá

**Bài tập A — Raw body.** Vì sao không deserialize JSON rồi serialize lại để tính HMAC? Hãy nêu hai thay đổi byte có thể làm chữ ký khác dù JSON có cùng ý nghĩa.

*Gợi ý:* Khoảng trắng, thứ tự property, escape hoặc encoding có thể đổi bytes.

**Bài tập B — Replay và duplicate.** Một request có chữ ký hợp lệ nhưng event ID đã xử lý. Một request khác có event ID mới nhưng timestamp hết hạn. Hai request được xử lý thế nào?

*Gợi ý:* Request thứ nhất được xác minh rồi acknowledge duplicate; request thứ hai bị từ chối ở bước freshness.

**Bài tập C — Tenant binding.** Payload có trường `tenant_id` do provider gửi. Vì sao không nên dùng trường đó trực tiếp để chọn database tenant?

*Gợi ý:* Resolve provider account reference qua registry tin cậy; kiểm tra tenant/payment reference cùng phạm vi.

**Bài tập D — Transaction.** Inbox insert thành công nhưng payment update thất bại. Nếu hai thao tác ở hai transaction khác nhau, điều gì xảy ra khi provider retry?

*Gợi ý:* Inbox có thể khiến retry bị coi duplicate và payment bị bỏ sót. Cần atomic transaction hoặc durable workflow/outbox phù hợp.

## 11. Ghi nhớ

**Webhook là một inbound adapter không đáng tin cho tới khi được xác minh.** Xác minh chữ ký trên raw body và timestamp trước khi parse; kiểm tra schema rồi map provider event thành command của application. Use case xác minh provider account/tenant, áp dụng quy tắc domain và xử lý idempotency.

Đặt secret, HTTP, JSON, HMAC và provider-specific mapping ở adapter; đặt chính sách thanh toán và hợp đồng input/output port ở application/domain. Chỉ acknowledge sau khi xử lý hoặc lưu bền vững, bảo đảm deduplication và cập nhật nghiệp vụ có tính nguyên tử, rồi kiểm thử chữ ký, replay, duplicate, tenant mapping và transaction rollback.
