# Chuyển model và lỗi của nhà cung cấp thành hợp đồng nội bộ

## 1. Vì sao cần một lớp chuyển đổi?

Ứng dụng học tập có thể dùng một nhà cung cấp thanh toán hôm nay và thay bằng nhà cung cấp khác sau này. Mỗi SDK có model, enum, exception và quy tắc riêng. Nếu use case import trực tiếp các kiểu đó, thay vendor sẽ lan vào application và có thể cả domain.

Ví dụ, SDK trả `CAPTURED`, `DECLINED`, `PROCESSING`; ném `RateLimitException` hoặc `SocketTimeoutException`; hoặc biểu diễn số tiền bằng đơn vị nhỏ nhất của currency. Application chỉ cần biết thao tác thanh toán đã được chấp nhận, bị từ chối, đang xử lý hay có kết quả chưa xác định.

**Outbound adapter đóng vai trò Anti-Corruption Layer (ACL):** chuyển model và lỗi của nhà cung cấp thành ngôn ngữ, kiểu dữ liệu và semantics mà ứng dụng sở hữu. Chiều phụ thuộc mã nguồn vẫn hướng vào trong: application định nghĩa port; adapter import port và SDK để hiện thực port.

Bài thuộc chương **Tích hợp bên ngoài** của module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. Module áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**, đồng thời thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc.

Sau bài này, bạn có thể:

- Định nghĩa hợp đồng nội bộ không phụ thuộc SDK.
- Map request, response, status và error code của vendor.
- Phân biệt decline, lỗi tạm thời và kết quả thanh toán chưa xác định.
- Bảo toàn cause mà không để exception vendor thoát khỏi adapter.
- Xử lý tiền tệ, idempotency và webhook an toàn.
- Kiểm thử mapping và error translation bằng fake provider client.

## 2. Đặt port ở phía application

Use case cần một khả năng: capture payment. Nó không cần biết HTTP endpoint, tên SDK class hay schema của vendor.

Ví dụ hợp đồng nội bộ:

```java
package com.acme.learning.billing.domain;

import java.util.Objects;

public record PaymentId(String value) {
    public PaymentId {
        Objects.requireNonNull(value);
        if (value.isBlank()) throw new IllegalArgumentException("INVALID_PAYMENT_ID");
    }
}
```

```java
package com.acme.learning.billing.application.port.out;

import com.acme.learning.billing.domain.Money;
import com.acme.learning.billing.domain.PaymentId;

public record CapturePaymentCommand(
    PaymentId paymentId,
    Money amount,
    String idempotencyKey
) {
    public CapturePaymentCommand {
        java.util.Objects.requireNonNull(paymentId);
        java.util.Objects.requireNonNull(amount);
        if (idempotencyKey == null || idempotencyKey.isBlank()) {
            throw new IllegalArgumentException("IDEMPOTENCY_KEY_REQUIRED");
        }
    }
}

public enum DeclineReason {
    INSUFFICIENT_FUNDS,
    CARD_EXPIRED,
    DO_NOT_HONOR,
    OTHER
}

public sealed interface CapturePaymentResult {
    record Approved(PaymentId paymentId)
        implements CapturePaymentResult {}

    record Declined(PaymentId paymentId, DeclineReason reason)
        implements CapturePaymentResult {}

    record Pending(PaymentId paymentId)
        implements CapturePaymentResult {}
}

public interface PaymentGateway {
    CapturePaymentResult capture(CapturePaymentCommand command);
}
```

Trong Java, mỗi public top-level type nên được đặt trong file riêng tương ứng. Các đoạn trên được nhóm để trình bày contract; dự án thực tế tách `CapturePaymentCommand`, `DeclineReason`, `CapturePaymentResult` và `PaymentGateway`.

Application sở hữu cả những lỗi kỹ thuật ổn định mà port có thể phát ra. Ví dụ dùng một namespace với các nested exception:

```java
package com.acme.learning.billing.application.port.out;

import com.acme.learning.billing.domain.PaymentId;

public final class PaymentGatewayFailures {
    private PaymentGatewayFailures() {}

    public static final class Unavailable extends RuntimeException {
        public Unavailable(String message, Throwable cause) {
            super(message, cause);
        }
    }

    public static final class OutcomeUnknown extends RuntimeException {
        private final PaymentId paymentId;
        private final String idempotencyKey;

        public OutcomeUnknown(
                PaymentId paymentId,
                String idempotencyKey,
                Throwable cause) {
            super("Payment outcome is unknown", cause);
            this.paymentId = paymentId;
            this.idempotencyKey = idempotencyKey;
        }

        public PaymentId paymentId() { return paymentId; }
        public String idempotencyKey() { return idempotencyKey; }
    }

    public static final class Misconfigured extends RuntimeException {
        public Misconfigured(String message, Throwable cause) {
            super(message, cause);
        }
    }

    public static final class ProtocolViolation extends RuntimeException {
        public ProtocolViolation(String message, Throwable cause) {
            super(message, cause);
        }
    }
}
```

`PaymentId` và `Money` cũng thuộc domain/application nội bộ. Không đưa `ProviderPayment`, `ProviderStatus`, `ProviderException` hay `ResponseEntity` vào port.

## 3. Model của nhà cung cấp chỉ tồn tại trong adapter

Giả sử SDK của vendor cung cấp các kiểu tương tự:

```java
package com.acme.learning.billing.adapter.out.payment;

// Namespace minh họa cho model/client/exception của một SDK vendor.
// Trong dự án thật, thay các nested type này bằng import từ SDK.
public final class ProviderSdk {
    private ProviderSdk() {}

    public enum ProviderStatus { CAPTURED, DECLINED, PROCESSING }
    public enum ProviderDeclineCode {
        INSUFFICIENT_FUNDS, EXPIRED_CARD, DO_NOT_HONOR, UNKNOWN
    }

    public record ProviderCaptureRequest(
        long amountMinor,
        String currency,
        String merchantReference,
        String idempotencyKey
    ) {}

    public record ProviderCaptureResponse(
        ProviderStatus status,
        ProviderDeclineCode declineCode
    ) {}

    public interface ProviderClient {
        ProviderCaptureResponse capture(ProviderCaptureRequest request);
    }

    public static class ProviderTimeoutException extends RuntimeException {
        public ProviderTimeoutException(String message) { super(message); }
    }
    public static class ProviderRateLimitedException extends RuntimeException {
        public ProviderRateLimitedException(String message) { super(message); }
    }
    public static class ProviderConnectionException extends RuntimeException {
        public ProviderConnectionException(String message) { super(message); }
    }
    public static class ProviderAuthenticationException extends RuntimeException {
        public ProviderAuthenticationException(String message) { super(message); }
    }
}
```

Các nested type này chỉ làm ví dụ dễ đọc và compile độc lập; trong dự án thật chúng được import từ SDK. Chúng vẫn nằm trong package adapter, không được application tham chiếu.

### 3.1. Chuyển request và response

Adapter mapping có hai nhiệm vụ độc lập:

1. Chuyển hợp đồng nội bộ thành request của provider.
2. Chuyển response provider thành result nội bộ.

```java
package com.acme.learning.billing.adapter.out.payment;

import com.acme.learning.billing.application.port.out.*;
import com.acme.learning.billing.domain.PaymentId;
import com.acme.learning.billing.adapter.out.payment.ProviderSdk.*;

public final class ProviderPaymentMapper {
    public ProviderCaptureRequest toProviderRequest(
            CapturePaymentCommand command) {
        var money = command.amount();
        int fractionDigits = money.currency().getDefaultFractionDigits();

        if (fractionDigits < 0) {
            throw new IllegalArgumentException(
                "Unsupported currency precision"
            );
        }

        long amountMinor = money.amount()
            .movePointRight(fractionDigits)
            .longValueExact();

        return new ProviderCaptureRequest(
            amountMinor,
            money.currency().getCurrencyCode(),
            command.paymentId().value(),
            command.idempotencyKey()
        );
    }

    public CapturePaymentResult toInternalResult(
            PaymentId paymentId,
            ProviderCaptureResponse response) {
        if (response == null || response.status() == null) {
            throw new IllegalArgumentException(
                "Provider response has no status"
            );
        }

        return switch (response.status()) {
            case CAPTURED ->
                new CapturePaymentResult.Approved(paymentId);
            case PROCESSING ->
                new CapturePaymentResult.Pending(paymentId);
            case DECLINED ->
                new CapturePaymentResult.Declined(
                    paymentId,
                    mapDeclineReason(response.declineCode())
                );
        };
    }

    private DeclineReason mapDeclineReason(
            ProviderDeclineCode code) {
        if (code == null) return DeclineReason.OTHER;

        return switch (code) {
            case INSUFFICIENT_FUNDS -> DeclineReason.INSUFFICIENT_FUNDS;
            case EXPIRED_CARD -> DeclineReason.CARD_EXPIRED;
            case DO_NOT_HONOR -> DeclineReason.DO_NOT_HONOR;
            case UNKNOWN -> DeclineReason.OTHER;
        };
    }
}
```

Không map mọi status lạ thành Approved. Khi SDK thay đổi enum, compile-time failure hoặc protocol error sẽ buộc adapter được xem xét. Nếu provider trả status không nhận diện được ở runtime, hãy chuyển thành `ProtocolViolation`/trạng thái cần đối soát; không đoán kết quả.

### 3.2. Tiền phải được đổi đơn vị chính xác

Provider thường nhận số nguyên theo minor unit: 12,34 USD được gửi là 1234 cents. Không dùng `double` cho tiền.

Domain `Money` cần bảo vệ amount và currency trước khi adapter chuyển đổi:

```java
package com.acme.learning.billing.domain;

import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;
import java.math.RoundingMode;

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);

        int digits = currency.getDefaultFractionDigits();
        if (digits < 0 || amount.signum() <= 0) {
            throw new IllegalArgumentException("INVALID_MONEY");
        }
        amount = amount.setScale(digits, RoundingMode.UNNECESSARY);
    }
}
```

`setScale(fractionDigits, RoundingMode.UNNECESSARY)` từ chối phần lẻ vượt precision thay vì âm thầm làm tròn. Currency metadata và quy tắc làm tròn thực tế cần khớp hợp đồng của provider; không phải currency nào cũng có hai chữ số thập phân. `longValueExact()` cũng từ chối số tiền vượt phạm vi `long`; adapter cần kiểm tra thêm giới hạn tối đa riêng của provider trước khi gửi request.

## 4. Dịch lỗi provider thành lỗi nội bộ

Không phải mọi provider failure đều giống nhau.

| Lỗi phía provider | Ý nghĩa nội bộ | Hành vi |
| --- | --- | --- |
| Declined response | `CapturePaymentResult.Declined` | Kết quả nghiệp vụ; không retry tự động |
| Processing response | `CapturePaymentResult.Pending` | Theo dõi/đối soát trạng thái |
| Rate limit hoặc connection unavailable | `PaymentGatewayFailures.Unavailable` | Có thể retry có giới hạn theo policy |
| Timeout sau khi request có thể đã tới provider | `PaymentGatewayFailures.OutcomeUnknown` | Đối soát hoặc retry cùng idempotency key |
| API key sai / account bị cấu hình sai | `PaymentGatewayFailures.Misconfigured` | Alert vận hành; không retry mù |
| Response không đúng contract | `PaymentGatewayFailures.ProtocolViolation` | Dừng xử lý và điều tra |

Điểm quan trọng nhất là **timeout không đồng nghĩa thanh toán thất bại**. Provider có thể đã capture thành công nhưng response bị mất. Nếu tạo idempotency key mới rồi gửi lại, khách hàng có nguy cơ bị trừ tiền hai lần.

### 4.1. Adapter bắt và translate exception

Các exception `ProviderTimeoutException`, `ProviderRateLimitedException`, `ProviderConnectionException` và `ProviderAuthenticationException` dưới đây là tên minh họa cho exception của SDK.

```java
package com.acme.learning.billing.adapter.out.payment;

import com.acme.learning.billing.application.port.out.*;
import com.acme.learning.billing.application.port.out.PaymentGatewayFailures.*;
import com.acme.learning.billing.domain.PaymentId;
import com.acme.learning.billing.adapter.out.payment.ProviderSdk.*;

public final class AcmePaymentGateway implements PaymentGateway {
    private final ProviderClient client;
    private final ProviderPaymentMapper mapper;

    public AcmePaymentGateway(
            ProviderClient client,
            ProviderPaymentMapper mapper) {
        this.client = client;
        this.mapper = mapper;
    }

    @Override
    public CapturePaymentResult capture(CapturePaymentCommand command) {
        var request = mapper.toProviderRequest(command);

        final ProviderCaptureResponse response;
        try {
            response = client.capture(request);
        } catch (ProviderTimeoutException ex) {
            throw new OutcomeUnknown(
                command.paymentId(),
                command.idempotencyKey(),
                ex
            );
        } catch (ProviderAuthenticationException ex) {
            throw new Misconfigured("Payment provider credentials rejected", ex);
        } catch (ProviderRateLimitedException
                 | ProviderConnectionException ex) {
            throw new Unavailable("Payment provider unavailable", ex);
        }

        try {
            return mapper.toInternalResult(command.paymentId(), response);
        } catch (IllegalArgumentException ex) {
            throw new ProtocolViolation(
                "Payment provider returned an invalid response", ex
            );
        }
    }
}
```

Adapter giữ `cause`, không để exception SDK đi qua port. Trong implementation thật, hãy kiểm tra thứ bậc exception của SDK để catch subtype trước supertype. Chỉ phân loại rate limit là retryable khi provider xác nhận request chưa được xử lý hoặc contract/idempotency cho phép thử lại.

Lỗi cấu hình không nên bị đổi thành `Unavailable` chung nếu điều đó khiến hệ thống retry liên tục. Cần giữ khác biệt để alert và vận hành đúng.

## 5. Application chỉ xử lý hợp đồng nội bộ

Port lưu kết quả cũng do application sở hữu:

```java
package com.acme.learning.billing.application.port.out;

import com.acme.learning.billing.domain.PaymentId;

public interface PaymentRepository {
    void recordAttempt(PaymentId paymentId, String idempotencyKey);
    void recordGatewayResult(CapturePaymentResult result);
    void markOutcomeUnknown(PaymentId paymentId, String idempotencyKey);
}
```

Use case không biết provider model:

```java
package com.acme.learning.billing.application;

import com.acme.learning.billing.application.port.out.*;
import com.acme.learning.billing.application.port.out.PaymentGatewayFailures.OutcomeUnknown;

public final class CapturePayment {
    private final PaymentGateway gateway;
    private final PaymentRepository payments;

    public CapturePayment(
            PaymentGateway gateway,
            PaymentRepository payments) {
        this.gateway = gateway;
        this.payments = payments;
    }

    public CapturePaymentResult execute(CapturePaymentCommand command) {
        // Persist the stable key before calling the remote provider.
        payments.recordAttempt(command.paymentId(), command.idempotencyKey());
        try {
            var result = gateway.capture(command);
            payments.recordGatewayResult(result);
            return result;
        } catch (OutcomeUnknown ex) {
            try {
                payments.markOutcomeUnknown(
                    command.paymentId(), command.idempotencyKey()
                );
            } catch (RuntimeException persistenceFailure) {
                ex.addSuppressed(persistenceFailure);
            }
            throw ex;
        }
    }
}
```

`PaymentRepository` là output port nội bộ minh họa để lưu attempt và kết quả. Idempotency key được lưu trước lời gọi mạng; nếu timeout làm outcome chưa rõ, use case đánh dấu trạng thái cần đối soát rồi giữ nguyên lỗi. Nếu provider đã thành công nhưng việc lưu kết quả nội bộ thất bại, bản ghi attempt vẫn giúp reconciliation tìm trạng thái; không gửi lại với key mới. Application chỉ nhận `Approved`, `Declined` hoặc `Pending`; nó không cần biết provider dùng `CAPTURED` hay `PROCESSING`.

Không đưa tên vendor vào tên use case như `CaptureStripePayment`. Tên use case diễn đạt mục tiêu nghiệp vụ; tên adapter mới thể hiện vendor cụ thể.

## 6. Tích hợp inbound: webhook cũng cần được chống nhiễm model

Provider có thể gửi webhook khi thanh toán hoàn tất. Webhook là inbound adapter:

1. Nhận raw request body và signature.
2. Xác minh chữ ký bằng secret cấu hình an toàn **trước khi tin payload**.
3. Parse payload bằng model SDK/provider.
4. Chuyển thành event/command nội bộ.
5. Deduplicate theo provider event ID.
6. Gọi input port và ACK theo contract.

Ví dụ contract nội bộ:

```java
package com.acme.learning.billing.application.port.in;

import com.acme.learning.billing.domain.PaymentId;

public record PaymentStatusNotification(
    String eventId,
    PaymentId paymentId,
    PaymentState state
) {}

public enum PaymentState {
    SUCCEEDED, DECLINED, PENDING
}

public interface ApplyPaymentNotification {
    void execute(PaymentStatusNotification notification);
}
```

Mapper webhook chuyển `CAPTURED` thành `SUCCEEDED`, `PROCESSING` thành `PENDING` và `DECLINED` thành `DECLINED`; đây là trạng thái nội bộ theo nghĩa nghiệp vụ, không tái sử dụng enum của vendor.

Các public top-level type trong contract webhook cũng được tách thành file riêng (`PaymentStatusNotification.java`, `PaymentState.java`, `ApplyPaymentNotification.java`).

Webhook adapter chịu trách nhiệm xác minh chữ ký và mapping provider event. Application nhận `PaymentStatusNotification`, không nhận `ProviderWebhookEvent`. Event trùng phải được xử lý idempotently; chữ ký sai phải bị từ chối trước khi event vào application.

Không coi webhook là nguồn đáng tin chỉ vì request đến từ internet address của provider. Chữ ký, timestamp/replay window và deduplication đều quan trọng.

## 7. Composition Root chọn adapter cụ thể

Chỉ outer layer biết provider nào được dùng:

```java
package com.acme.learning.billing.adapter.out.payment;

import com.acme.learning.billing.application.port.out.PaymentGateway;
import com.acme.learning.billing.adapter.out.payment.ProviderSdk.ProviderClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PaymentIntegrationConfiguration {
    @Bean
    PaymentGateway paymentGateway(
            ProviderClient providerClient,
            ProviderPaymentMapper mapper) {
        return new AcmePaymentGateway(providerClient, mapper);
    }

    @Bean
    ProviderPaymentMapper providerPaymentMapper() {
        return new ProviderPaymentMapper();
    }
}
```

Ví dụ giả định `ProviderClient` được SDK configuration tạo và inject; composition root của ứng dụng chỉ chọn adapter dùng client đó.

Sơ đồ dependency:

```mermaid
flowchart TB
    UseCase["Application use case"]
    Port["PaymentGateway port"]
    Adapter["AcmePaymentGateway"]
    Mapper["ProviderPaymentMapper"]
    SDK["Provider SDK"]
    Root["Composition Root"]

    UseCase --> Port
    Adapter -. implements .-> Port
    Adapter --> Mapper
    Adapter --> SDK
    Root --> Adapter
```

Use case phụ thuộc `PaymentGateway`; adapter phụ thuộc port và SDK. Composition Root nối hai phía. Khi đổi vendor, thay adapter và mapping ở outer layer; application contract chỉ đổi nếu semantics nghiệp vụ thật sự thay đổi.

## 8. Kiểm thử mapping và error translation

Unit test adapter không cần gọi mạng. Fake `ProviderClient` cho phép kiểm tra chính xác request và kết quả mapping.

Các test dùng JUnit 5; mỗi test class có package/import riêng. `ProviderSdk` trong ví dụ là test double minh họa cho SDK của vendor.

### 8.1. Test chuyển số tiền

```java
package com.acme.learning.billing.adapter.out.payment;

import com.acme.learning.billing.application.port.out.CapturePaymentCommand;
import com.acme.learning.billing.domain.Money;
import com.acme.learning.billing.domain.PaymentId;
import com.acme.learning.billing.application.port.out.CapturePaymentResult;
import com.acme.learning.billing.application.port.out.DeclineReason;
import com.acme.learning.billing.adapter.out.payment.ProviderSdk.ProviderCaptureResponse;
import com.acme.learning.billing.adapter.out.payment.ProviderSdk.ProviderDeclineCode;
import com.acme.learning.billing.adapter.out.payment.ProviderSdk.ProviderStatus;
import java.math.BigDecimal;
import java.util.Currency;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ProviderPaymentMapperTest {
@Test
void convertsUsdAmountToMinorUnitsExactly() {
    var mapper = new ProviderPaymentMapper();
    var command = new CapturePaymentCommand(
        new PaymentId("pay-100"),
        new Money(
            new BigDecimal("12.34"),
            Currency.getInstance("USD")
        ),
        "idem-100"
    );

    var request = mapper.toProviderRequest(command);

    assertEquals(1234L, request.amountMinor());
    assertEquals("USD", request.currency());
    assertEquals("idem-100", request.idempotencyKey());
}

@Test
void rejectsAmountWithUnsupportedFractionalPrecision() {
    assertThrows(
        ArithmeticException.class,
        () -> new Money(
            new BigDecimal("12.345"),
            Currency.getInstance("USD")
        )
    );
}
}
```

### 8.2. Test map provider status

```java
// Thêm method này vào ProviderPaymentMapperTest.
@Test
void mapsProviderDeclineToInternalReason() {
    var mapper = new ProviderPaymentMapper();
    var paymentId = new PaymentId("pay-100");

    var result = mapper.toInternalResult(
        paymentId,
        new ProviderCaptureResponse(
            ProviderStatus.DECLINED,
            ProviderDeclineCode.INSUFFICIENT_FUNDS
        )
    );

    assertEquals(
        new CapturePaymentResult.Declined(
            paymentId,
            DeclineReason.INSUFFICIENT_FUNDS
        ),
        result
    );
}
```

### 8.3. Test timeout giữ cause và idempotency key

```java
package com.acme.learning.billing.adapter.out.payment;

import com.acme.learning.billing.application.port.out.*;
import com.acme.learning.billing.domain.*;
import com.acme.learning.billing.adapter.out.payment.ProviderSdk.*;
import java.math.BigDecimal;
import java.util.Currency;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class AcmePaymentGatewayTest {
    private CapturePaymentCommand testCommand(String key) {
        return new CapturePaymentCommand(
            new PaymentId("pay-100"),
            new Money(new BigDecimal("12.34"), Currency.getInstance("USD")),
            key
        );
    }

@Test
void timeoutBecomesUnknownOutcomeAndPreservesRetryIdentity() {
    var timeout = new ProviderTimeoutException("read timed out");
    ProviderClient client = request -> {
        assertEquals("idem-100", request.idempotencyKey());
        throw timeout;
    };

    var gateway = new AcmePaymentGateway(
        client, new ProviderPaymentMapper()
    );
    var command = testCommand("idem-100");

    var thrown = assertThrows(
        PaymentGatewayFailures.OutcomeUnknown.class,
        () -> gateway.capture(command)
    );

    assertSame(timeout, thrown.getCause());
    assertEquals(command.paymentId(), thrown.paymentId());
    assertEquals("idem-100", thrown.idempotencyKey());
}
}
```

### 8.4. Test rate limit được translate

```java
// Thêm method này vào AcmePaymentGatewayTest.
@Test
void rateLimitBecomesInternalUnavailableFailure() {
    var providerError = new ProviderRateLimitedException("too many requests");
    ProviderClient client = request -> { throw providerError; };

    var gateway = new AcmePaymentGateway(
        client, new ProviderPaymentMapper()
    );

    var thrown = assertThrows(
        PaymentGatewayFailures.Unavailable.class,
        () -> gateway.capture(testCommand("idem-101"))
    );

    assertSame(providerError, thrown.getCause());
}
```

Các test trên dùng JUnit 5; `testCommand`, `ProviderClient` và provider exception là fixture/SDK test doubles của adapter. Thêm test cho response null/status không hợp lệ và amount không biểu diễn chính xác theo minor unit. Integration test riêng mới xác minh credentials, TLS, provider sandbox, webhook signature và idempotency thực tế.

## 9. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| Use case import SDK model | Thay vendor lan vào core | Port dùng contract nội bộ |
| Trả nguyên provider response | Vendor schema trở thành API nội bộ | Mapper sang result/domain type |
| Ném nguyên SDK exception qua port | Application phụ thuộc vendor | Translate tại adapter, giữ cause |
| Gộp decline và outage | Retry sai hoặc báo sai cho người dùng | Decline là result; outage là technical failure |
| Timeout bị coi là decline | Có thể bỏ sót giao dịch đã capture | Outcome unknown và reconciliation |
| Timeout retry với key mới | Có nguy cơ charge trùng | Giữ idempotency key của operation |
| Dùng double cho tiền | Sai số khi đổi minor unit | BigDecimal và chuyển đổi exact |
| Map status lạ thành Approved | Sai lệch trạng thái thanh toán | Protocol violation/đối soát |
| Tin webhook chưa xác minh | Giả mạo trạng thái thanh toán | Verify signature, replay protection, dedup |
| Retry mọi exception | Khuếch đại lỗi và side effect | Phân loại transient, giới hạn retry |

## 10. Checklist triển khai

- [ ] Port được sở hữu bởi application và không import SDK/framework.
- [ ] Request/response của vendor chỉ xuất hiện trong adapter.
- [ ] Mapping status/error code có bảng quy đổi rõ ràng.
- [ ] Status không nhận diện được không bị mặc định thành success.
- [ ] Tiền tệ được đổi minor unit chính xác, không dùng floating point.
- [ ] Provider exceptions được translate và giữ cause.
- [ ] Timeout sau khi gửi request được coi là outcome chưa xác định.
- [ ] Retry dùng cùng idempotency key và có giới hạn/deadline.
- [ ] Webhook xác minh chữ ký và deduplicate event.
- [ ] Unit test bao phủ mapping và lỗi; integration test bao phủ sandbox/contract.

## 11. Bài tập thực hành

1. **Thay provider:** Tạo `SecondPaymentGateway` dùng model khác nhưng implement cùng `PaymentGateway`. Chứng minh use case không phải sửa.
2. **Mapping decline:** Provider thứ hai có mã `51`, `54`, `05`. Thiết kế mapping sang `INSUFFICIENT_FUNDS`, `CARD_EXPIRED`, `DO_NOT_HONOR`; mã lạ thành `OTHER`.
3. **Timeout:** Viết test chứng minh `OutcomeUnknown` giữ nguyên `paymentId`, `idempotencyKey` và cause; mô tả quy trình reconciliation.
4. **Webhook:** Thiết kế adapter xác minh signature, chống replay và chuyển provider event thành `PaymentStatusNotification`.
5. **Precision:** Test các currency có 0, 2 và 3 fraction digits; xác định policy khi amount không thể biểu diễn chính xác.

**Kết luận:** Hãy để application định nghĩa hợp đồng mà nó cần và để adapter dịch model/lỗi của nhà cung cấp thành hợp đồng đó. Mapping phải bảo toàn semantics: decline là kết quả nghiệp vụ, outage là lỗi kỹ thuật, timeout có thể là outcome chưa xác định. Giữ cause, idempotency và ranh giới webhook giúp tích hợp an toàn; Dependency Rule vẫn được giữ vì SDK chỉ được biết ở adapter và Composition Root.
