# Translating Provider Models and Errors into Internal Contracts

## 1. Why is a translation layer needed?

A learning platform may use one payment provider today and switch to another later. Each SDK has its own models, enums, exceptions, and rules. If use cases import those types directly, switching vendors will ripple into the application layer and potentially the domain.

For example, an SDK returns `CAPTURED`, `DECLINED`, `PROCESSING`; throws `RateLimitException` or `SocketTimeoutException`; or represents money in the currency's smallest unit. The application only needs to know whether the payment operation was approved, declined, pending, or has an unknown outcome.

**The outbound adapter acts as an Anti-Corruption Layer (ACL):** it translates provider models and errors into the language, data types, and semantics owned by the application. The source code dependency direction still points inward: the application defines the port; the adapter imports both the port and the SDK to implement it.

This lesson belongs to the **External Integrations** chapter of module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. The module applies Clean Architecture to separate business policies from UI, databases, and frameworks according to the **Dependency Rule**, while designing entities, use cases, boundaries, adapters, the composition root, and dependency testing.

After this lesson, you will be able to:

- Define internal contracts that do not depend on an SDK.
- Map vendor requests, responses, statuses, and error codes.
- Distinguish declines, transient failures, and unknown payment outcomes.
- Preserve causes without letting vendor exceptions escape the adapter.
- Handle currencies, idempotency, and webhooks safely.
- Test mappings and error translation using a fake provider client.

## 2. Placing the port on the application side

A use case needs a capability: capturing a payment. It does not need to know HTTP endpoints, SDK class names, or vendor schemas.

Example internal contract:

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

In Java, each public top-level type should be placed in its own corresponding file. The snippets above are grouped to present the contract; a real project separates `CapturePaymentCommand`, `DeclineReason`, `CapturePaymentResult`, and `PaymentGateway`.

The application also owns the stable technical failures that the port may raise. For example, using a namespace with nested exceptions:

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

`PaymentId` and `Money` also belong to the internal domain/application. Do not put `ProviderPayment`, `ProviderStatus`, `ProviderException`, or `ResponseEntity` into the port.

## 3. Provider models exist only inside the adapter

Suppose a vendor SDK provides types similar to:

```java
package com.acme.learning.billing.adapter.out.payment;

// Illustrative namespace for a vendor SDK's models, client, and exceptions.
// In a real project, replace these nested types with imports from the SDK.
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

These nested types are solely for readability and standalone compilation; in a real project they are imported from the SDK. They remain in the adapter package and must not be referenced by the application.

### 3.1. Translating requests and responses

Adapter mapping has two independent responsibilities:

1. Translate the internal contract into a provider request.
2. Translate the provider response into an internal result.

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

Never map unknown statuses to `Approved`. When the SDK changes its enum, a compile-time failure or protocol error will force the adapter to be reviewed. If a provider returns an unrecognized status at runtime, convert it into `ProtocolViolation` or a state requiring reconciliation; do not guess the outcome.

### 3.2. Money must be converted accurately across units

Providers typically accept integers in minor units: 12.34 USD is sent as 1234 cents. Never use `double` for money.

The domain `Money` type must guard the amount and currency before the adapter converts them:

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

`setScale(fractionDigits, RoundingMode.UNNECESSARY)` rejects fractional digits exceeding precision rather than silently rounding. Currency metadata and actual rounding rules must match the provider's contract; not every currency has two decimal places. `longValueExact()` also rejects amounts exceeding the range of `long`; the adapter should additionally check provider-specific maximum limits before sending the request.

## 4. Translating provider errors into internal errors

Not all provider failures are alike.

| Provider error | Internal meaning | Behavior |
| --- | --- | --- |
| Declined response | `CapturePaymentResult.Declined` | Business outcome; do not auto-retry |
| Processing response | `CapturePaymentResult.Pending` | Track/reconcile status |
| Rate limit or connection unavailable | `PaymentGatewayFailures.Unavailable` | Can perform bounded retries per policy |
| Timeout after the request may have reached the provider | `PaymentGatewayFailures.OutcomeUnknown` | Reconcile or retry with the same idempotency key |
| Invalid API key / misconfigured account | `PaymentGatewayFailures.Misconfigured` | Alert operations; do not retry blindly |
| Response violates contract | `PaymentGatewayFailures.ProtocolViolation` | Halt processing and investigate |

The most critical point is that **a timeout does not mean the payment failed**. The provider may have captured successfully while the response was lost. Generating a new idempotency key and resending risks charging the customer twice.

### 4.1. Adapter catches and translates exceptions

The exceptions `ProviderTimeoutException`, `ProviderRateLimitedException`, `ProviderConnectionException`, and `ProviderAuthenticationException` below are illustrative names for SDK exceptions.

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

The adapter preserves `cause` and does not let SDK exceptions cross the port. In a real implementation, check the SDK's exception hierarchy so subtypes are caught before supertypes. Classify rate limits as retryable only when the provider guarantees the request was not processed or the contract/idempotency allows retrying.

Configuration errors must not be turned into a generic `Unavailable` if doing so causes the system to retry continuously. Preserve the distinction for accurate alerting and operations.

## 5. The application processes only internal contracts

The port for persisting results is also owned by the application:

```java
package com.acme.learning.billing.application.port.out;

import com.acme.learning.billing.domain.PaymentId;

public interface PaymentRepository {
    void recordAttempt(PaymentId paymentId, String idempotencyKey);
    void recordGatewayResult(CapturePaymentResult result);
    void markOutcomeUnknown(PaymentId paymentId, String idempotencyKey);
}
```

The use case knows nothing about provider models:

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

`PaymentRepository` is an illustrative internal output port for recording attempts and results. The idempotency key is persisted before the network call; if a timeout leaves the outcome unknown, the use case marks the state as needing reconciliation and rethrows the exception. If the provider succeeded but persisting the internal result fails, the attempt record still enables reconciliation to look up the status; do not resend with a new key. The application only receives `Approved`, `Declined`, or `Pending`; it does not need to know that the provider uses `CAPTURED` or `PROCESSING`.

Do not include vendor names in use case names like `CaptureStripePayment`. Use case names express business goals; adapter names express concrete vendors.

## 6. Inbound integration: webhooks also need protection against model leakage

A provider may send a webhook when a payment completes. A webhook is an inbound adapter:

1. Receive the raw request body and signature.
2. Verify the signature using a securely configured secret **before trusting the payload**.
3. Parse the payload using SDK/provider models.
4. Translate into an internal event/command.
5. Deduplicate by provider event ID.
6. Call the input port and acknowledge according to the contract.

Example internal contract:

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

The webhook mapper translates `CAPTURED` to `SUCCEEDED`, `PROCESSING` to `PENDING`, and `DECLINED` to `DECLINED`; these are internal business states, not reused vendor enums.

Public top-level types in the webhook contract are also placed in separate files (`PaymentStatusNotification.java`, `PaymentState.java`, `ApplyPaymentNotification.java`).

The webhook adapter is responsible for signature verification and mapping provider events. The application receives `PaymentStatusNotification`, not `ProviderWebhookEvent`. Duplicate events must be handled idempotently; invalid signatures must be rejected before the event enters the application.

Do not treat a webhook as trustworthy simply because the request comes from a provider's internet address. Signature, timestamp/replay window, and deduplication are all essential.

## 7. Composition Root selects the concrete adapter

Only the outer layer knows which provider is used:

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

The example assumes `ProviderClient` is created and injected by SDK configuration; the application's composition root merely selects the adapter using that client.

Dependency diagram:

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

The use case depends on `PaymentGateway`; the adapter depends on the port and the SDK. The Composition Root connects both sides. When switching vendors, replace the adapter and mapping in the outer layer; the application contract changes only if business semantics genuinely change.

## 8. Testing mapping and error translation

Adapter unit tests do not require network calls. A fake `ProviderClient` allows exact verification of requests and mapping outputs.

The tests use JUnit 5; each test class has its own package/imports. `ProviderSdk` in the examples is an illustrative test double for a vendor SDK.

### 8.1. Testing amount conversion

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

### 8.2. Testing provider status mapping

```java
// Add this method to ProviderPaymentMapperTest.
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

### 8.3. Testing timeout preserves cause and idempotency key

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

### 8.4. Testing rate limit translation

```java
// Add this method to AcmePaymentGatewayTest.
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

These tests use JUnit 5; `testCommand`, `ProviderClient`, and provider exceptions are adapter test fixtures/SDK doubles. Add tests for null responses/invalid statuses and amounts that cannot be represented exactly in minor units. Separate integration tests verify credentials, TLS, the provider sandbox, webhook signatures, and real idempotency.

## 9. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Use case imports SDK models | Vendor changes leak into core | Port uses internal contracts |
| Returning raw provider responses | Vendor schema becomes internal API | Mapper translates to result/domain types |
| Throwing raw SDK exceptions across port | Application depends on vendor | Translate at adapter, preserve cause |
| Merging decline and outage | Wrong retries or wrong user message | Decline is a result; outage is a technical failure |
| Treating timeout as decline | May miss captured transactions | Unknown outcome and reconciliation |
| Retrying timeout with a new key | Risk of double charging | Preserve the operation's idempotency key |
| Using `double` for money | Precision errors when converting minor units | `BigDecimal` and exact conversion |
| Mapping unknown status to `Approved` | Corrupted payment state | Protocol violation/reconciliation |
| Trusting unverified webhooks | Spoofed payment statuses | Verify signature, replay protection, dedup |
| Retrying every exception | Amplifies failures and side effects | Classify transients, bound retries |

## 10. Implementation checklist

- [ ] Port is owned by the application and does not import SDKs/frameworks.
- [ ] Vendor requests/responses appear only inside the adapter.
- [ ] Status/error code mapping has an explicit conversion table.
- [ ] Unrecognized statuses do not default to success.
- [ ] Currencies convert to minor units accurately without floating point.
- [ ] Provider exceptions are translated while preserving the cause.
- [ ] Timeouts after sending a request are treated as unknown outcomes.
- [ ] Retries use the same idempotency key and have limits/deadlines.
- [ ] Webhooks verify signatures and deduplicate events.
- [ ] Unit tests cover mappings and errors; integration tests cover sandbox/contract behavior.

## 11. Practice exercises

1. **Swapping providers:** Create `SecondPaymentGateway` using different models while implementing the same `PaymentGateway`. Demonstrate that the use case requires no modification.
2. **Decline mapping:** A second provider uses codes `51`, `54`, `05`. Design mappings to `INSUFFICIENT_FUNDS`, `CARD_EXPIRED`, `DO_NOT_HONOR`; map unknown codes to `OTHER`.
3. **Timeout:** Write a test proving `OutcomeUnknown` preserves `paymentId`, `idempotencyKey`, and cause; describe the reconciliation workflow.
4. **Webhook:** Design an adapter that verifies signatures, prevents replay, and translates provider events into `PaymentStatusNotification`.
5. **Precision:** Test currencies with 0, 2, and 3 fraction digits; define the policy when an amount cannot be represented exactly.

**Conclusion:** Let the application define the contract it needs and let the adapter translate provider models and errors into that contract. Mapping must preserve semantics: a decline is a business result, an outage is a technical failure, and a timeout can be an unknown outcome. Preserving causes, idempotency, and webhook boundaries keeps integrations safe; the Dependency Rule holds because the SDK is known only to the adapter and the Composition Root.
