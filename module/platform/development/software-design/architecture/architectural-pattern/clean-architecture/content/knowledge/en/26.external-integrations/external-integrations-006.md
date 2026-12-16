# Receiving Webhooks via Inbound Adapters and Validating at the Boundary

## 1. A webhook is an inbound adapter from an external system

A payment gateway sends a webhook when a transaction transitions to succeeded or failed. The application receives an HTTP request, but it cannot treat the request as trustworthy merely because it arrives at the right URL.

Webhooks must pass through an **inbound adapter** responsible for verifying the sender and message integrity, checking payload structure, mapping provider data into an application command, and invoking an input port. The use case applies payment rules and handles duplicate events; the persistence adapter saves the outcome.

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

**Verify the signature on the raw request body before parsing JSON.** If you parse and re-serialize, whitespace, field order, escape sequences, or encoding may change; the signature over the original bytes will no longer match.

This lesson belongs to the **External Integrations** chapter of module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. The module aims to separate business policies from UI, databases, and frameworks under the Dependency Rule; designing entities, use cases, boundaries, adapters, composition roots, and dependency tests so the system remains easy to change.

After this lesson, you will be able to design a secure webhook endpoint, verify HMAC/timestamps, validate payloads at the boundary, map provider events into input ports, handle duplicates/retries, and test invalid signatures, malformed payloads, or redelivered events.

## 2. Responsibilities at each boundary

| Component | Responsibilities | Must not do |
| --- | --- | --- |
| Reverse proxy/HTTP server | TLS, body size limits, timeouts, rate limits | Rely on source IP as sole proof |
| Webhook inbound adapter | Verify signature/timestamp, parse/schema validation, map provider DTO | Contain payment state transition rules |
| Application input port/use case | Tenant binding, idempotency, orchestration, and business rules | Import HTTP, JSON libraries, or provider SDKs |
| Output ports | Provider account lookup, inbox, payment store, transaction boundary | Leak SQL/JPA types into application |
| Outbound adapters | JDBC/ORM and transaction manager | Decide payment policies itself |

A valid signature proves only that the request was created by a party holding the secret under the agreed protocol. It **does not prove** that the payload is valid business-wise, the payment exists, the tenant is valid, the event has not been processed, or events arrived in order. Therefore, signature verification is a boundary check; the use case must still validate data and authorization scope.

## 3. Verifying signatures on the raw body

Each provider has its own header format, timestamp/body concatenation scheme, and algorithm. The example below **defines an illustrative protocol**:

- Header `X-Webhook-Timestamp` contains Unix epoch seconds in digits.
- Header `X-Webhook-Signature` contains 64 hex characters of HMAC-SHA256.
- Signed bytes are `timestampHeader + "." + rawBody`.
- Timestamp is valid only within a configured time window.

In production, substitute the exact formula and headers from the provider's documentation; do not apply this illustrative formula to another provider.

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
            throw new IllegalArgumentException("Webhook secret is too short");
        }
        this.secret = secret.clone();
        this.clock = Objects.requireNonNull(clock, "clock");
        this.tolerance = Objects.requireNonNull(tolerance, "tolerance");
        if (tolerance.isNegative() || tolerance.isZero()) {
            throw new IllegalArgumentException("Tolerance must be positive");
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
                    "Unable to initialize HMAC verifier", ex);
        }
    }
}
```

Create a new `Mac` per verification because `Mac` is not thread-safe. Use `MessageDigest.isEqual` to compare signatures; keep the timestamp inside the signed payload and check freshness separately. Fetch secrets from a secure secret manager/configuration; never hardcode or log them. The time window should accommodate reasonable clock skew without being overly wide; synchronize clocks across nodes.

The verifier validates signature format and length before decoding. If a provider supports multiple secrets during rotation, check active secrets under a clear policy and bound the overlap period.

### 3.2. Testing valid signatures, tampered bodies, and expired timestamps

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

Tests use fixed secrets/timestamps for deterministic results. They verify the verifier against the illustrative protocol, not real provider compatibility; add fixtures from provider documentation/sandbox and test secret rotation if applicable.

## 4. Verify before parsing and mapping the payload

The controller receives raw bytes. Do not declare `@RequestBody ProviderPayload` if the framework would deserialize JSON before your signature verification code runs.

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

        // Event was processed synchronously or recognized as a duplicate.
        return ResponseEntity.ok().build();
    }

    private PaymentStatus mapStatus(String providerStatus) {
        return switch (providerStatus) {
            case "processing" -> PaymentStatus.PENDING;
            case "succeeded" -> PaymentStatus.PAID;
            case "failed" -> PaymentStatus.FAILED;
            default -> throw new IllegalArgumentException(
                    "Unsupported provider status");
        };
    }
}
```

`provider-x` is the integration identifier configured at the adapter. In a multi-provider system, never take an arbitrary provider name from the payload to look up a secret without an allowlist.

### 4.1. Request size and format limits

`@RequestBody byte[]` reads the entire body into memory. Therefore, size limits must be configured on the reverse proxy and HTTP server before the request is handled, not merely checked after reading. Also ensure:

- Accept only the content type committed by the provider, typically `application/json`.
- Set a body limit appropriate to realistic event sizes.
- Set request read timeouts and concurrency/rate limits.
- Never log raw bodies or signatures when payloads contain sensitive data.
- If a proxy compresses/decompresses or alters the body, confirm the adapter receives the exact bytes the provider signed.

An IP allowlist can serve as an additional defense layer, but it never replaces signatures. Provider IPs can change; NAT/proxies and misconfigured networks can also make allowlists unreliable.

### 4.2. Schema validation does not replace business validation

`hasRequiredFields()` checks only the payload shape. The use case must still verify that the provider account is registered and belongs to which tenant, the payment reference exists under that tenant, the amount/currency match, the new status is valid, and the event ID has not yet been processed.

Never take `tenantId` from the payload as a source of authority. The tenant must be derived from a **registered provider account mapping** or trusted configuration.

## 5. Application processes events via an input port

The application does not receive HTTP requests, `ObjectMapper`, or provider DTOs. It receives a command already verified and mapped by the adapter:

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
            throw new IllegalArgumentException("Invalid webhook command");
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
    // Call only after the inbound adapter verifies signature and normalizes payload.
    WebhookResult process(ProcessPaymentWebhookCommand command);
}
```

### 5.1. Output ports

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
    // Queries must be scoped to the passed tenantId.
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

`WebhookInbox.recordIfAbsent` must execute atomically using a unique key, such as `(provider, provider_account_reference, event_id)`. `WebhookUnitOfWork` ensures the inbox insert and payment update execute within the same transaction. If the inbox commits first and the payment update fails, subsequent retries will be treated as duplicates and the payment will never be updated.

### 5.2. Domain validates state transitions

```java
// example/domain/TenantId.java
package example.domain;

public record TenantId(String value) {
    public TenantId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Invalid tenant ID");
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
            throw new IllegalArgumentException("Invalid payment");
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

This example nests both domain exceptions inside `Payment` to keep code concise; larger projects can extract separate classes with clear messages and error codes.

### 5.3. Use case handles idempotency within a transaction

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

`UnknownProviderAccount`, `PaymentNotFound`, and `TenantScopeViolation` are application exceptions. If the payment does not exist or data mismatches, the transaction must roll back the inbox marker too so the event can be reprocessed once the root cause is resolved or routed to manual handling. Never pass a tenant from the payload directly into `PaymentStore`.

## 6. Idempotency, transactions, and responses to the provider

Providers may resend events on timeouts, unsuccessful responses, or scheduled retries. Webhook handlers must be **idempotent**: delivering the same event multiple times must not repeat side effects.

A database implementation can use a unique constraint:

```sql
CREATE TABLE webhook_inbox (
    provider VARCHAR(80) NOT NULL,
    provider_account_reference VARCHAR(160) NOT NULL,
    event_id VARCHAR(200) NOT NULL,
    received_at TIMESTAMP NOT NULL,
    PRIMARY KEY (provider, provider_account_reference, event_id)
);
```

PostgreSQL example for atomic insertion:

```sql
INSERT INTO webhook_inbox (
    provider, provider_account_reference, event_id, received_at
)
VALUES (?, ?, ?, ?)
ON CONFLICT (provider, provider_account_reference, event_id)
DO NOTHING;
```

If the inserted row count is 1, the event is new; if 0, the event was already received. This SQL syntax is PostgreSQL-specific; other databases require equivalent atomic syntax/transactions. Never use an in-memory `HashSet` for production idempotency because multiple instances and restarts lose guarantees.

**Inbox insert and payment update must share the same transaction.** `WebhookUnitOfWork` can be implemented using a transaction manager/`TransactionTemplate` in the adapter; the application does not need to import `@Transactional` or Spring:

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

`WebhookInbox` and `PaymentStore` must use the same transaction manager/resource so they roll back together. If the payment update calls an external service outside the database, a local transaction cannot roll back that external side effect; use an outbox, saga, or appropriate idempotent protocol.

### 6.1. Choosing the response by processing status

| Situation | Typical response | Reason |
| --- | --- | --- |
| Missing/invalid signature or expired timestamp | 401/403 | Reject unauthenticated requests |
| Unparseable body or invalid schema | 400 | Invalid request; check whether the provider retries 4xx errors |
| Event already processed | 200 | Acknowledge duplicate so provider stops retrying |
| Event processed synchronously with success | 200 | Outcome committed |
| Transient infrastructure failure before commit | 5xx/503 | Give provider an opportunity to retry per contract |
| Event persisted to durable queue for async processing | 202 | Return only after durable persistence to queue/inbox |

Providers have varying retry policies. Some retry on timeouts/5xx; some have limits or special 4xx handling. Read the provider's contract and configure responses accordingly. **Never return 200 before the event is processed or durably persisted**, otherwise events can be lost without provider retries.

### 6.2. Replay protection differs from idempotency

- **Timestamp/signature freshness** bounds how long a signed request can be replayed.
- **Event ID idempotency** prevents the same event from producing side effects multiple times.

Both are required. A fresh event with a valid timestamp can still be a duplicate; an old already-processed event might be resent by the provider after the freshness window. Late-retry policies must align with the provider contract—for instance, whether the provider generates a fresh signature/timestamp per delivery or offers an official retry verification mechanism.

### 6.3. Out-of-order events

A `payment.failed` event may arrive after `payment.succeeded` due to retries or asynchronous processing. The domain state machine must reject invalid transitions or use a provider-supplied version/sequence to determine which event is newer. Never treat webhook arrival time as an absolute business ordering.

## 7. Testing the inbound adapter and use case

### 7.1. Testing that duplicates do not update payment twice

The test below uses fake ports to verify orchestration. The fake transaction runs directly; it **does not test real database rollback/atomicity**.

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

### 7.2. Testing that the controller rejects bad signatures before calling the application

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

        // Intentionally invalid JSON body: signature must fail before parsing.
        var response = controller.receive(
                "1796896800", "0".repeat(64),
                "{".getBytes(StandardCharsets.UTF_8));

        assertEquals(401, response.getStatusCode().value());
        verifyNoInteractions(input);
    }
}
```

This test invokes the controller directly to verify the adapter does not parse JSON or call the input port on invalid signatures. Add integration tests with `MockMvc`/`WebTestClient` to verify HTTP binding, content type, body size limits, security configuration, and actual HTTP responses.

### 7.3. Integration tests required before production

- Use signature fixtures from the provider sandbox; verify exact raw byte formatting.
- Old/new secrets during rotation; expired secrets are rejected.
- Missing, too-old, far-future timestamps and wrong-length signatures.
- Valid JSON with unsupported event type/status.
- Unregistered provider account; tenant mapping never taken from payload.
- Two concurrent requests for the same event; only one transaction applies.
- Payment update fails after inbox insert; transaction rolls back so retries can process it.
- Tenant/payment reference mismatch, wrong amount/currency, and out-of-order events.
- Response timeout after commit; provider retries and receives 200 duplicate.

## 8. Common design mistakes

| Anti-pattern | Risk | Fix |
| --- | --- | --- |
| Parse JSON before verifying signature | Signature checked on altered bytes | Verify raw body before deserialization |
| Check only source IP | Spoofed requests can bypass via allowed proxy/network | Verify signature per provider contract |
| Skip timestamp checks | Signed requests can be replayed indefinitely | Timestamp freshness + event ID deduplication |
| Trust tenant in payload | Can write data into another tenant | Resolve tenant from registered provider account |
| Deduplicate using cache/in-memory set | Loses idempotency across restarts or multiple instances | Durable unique constraint/inbox |
| Commit inbox before payment update | Retries treated as duplicates despite failed business update | Same transaction or durable workflow |
| Return 200 before durable persistence | Provider stops retrying, event lost | Acknowledge only after commit or durable enqueue |
| Controller updates payment directly | Business rules live in the adapter | Map to command and invoke application input port |
| Log raw body/secret/signature | Exposes sensitive data | Log event ID/correlation ID and sanitized metadata |

## 9. Webhook intake checklist

1. Does the endpoint use HTTPS with body size limits, timeouts, and rate/concurrency limits?
2. Is the signature verified over the exact raw bytes per provider documentation?
3. Are timestamp freshness and constant-time signature comparison implemented?
4. Are secrets managed securely, rotated, and kept out of logs?
5. Are JSON/schema/event types validated after verification?
6. Is the provider account mapped to a tenant from a trusted source rather than taken arbitrarily from the payload?
7. Does the input port receive an application command rather than HTTP/provider framework types?
8. Does the event ID have a unique constraint with atomic duplicate handling?
9. Do the inbox marker and business update share a transaction or equivalent durable workflow?
10. Do response codes conform to the provider's retry contract?
11. Do tests cover invalid signatures, tampered bodies, replays, concurrent duplicates, rollbacks, and tenant mismatches?

## 10. Self-assessment exercises

**Exercise A — Raw body.** Why must we avoid deserializing JSON and re-serializing it to compute HMAC? Name two byte changes that can alter the signature even when the JSON has the same meaning.

*Hint:* Whitespace, property ordering, escaping, or encoding can alter bytes.

**Exercise B — Replay and duplicate.** One request has a valid signature, but its event ID was already processed. Another request has a new event ID, but its timestamp is expired. How is each handled?

*Hint:* The first is verified and acknowledged as a duplicate; the second is rejected at the freshness check.

**Exercise C — Tenant binding.** A payload includes a `tenant_id` field sent by the provider. Why should you not use that field directly to select the database tenant?

*Hint:* Resolve the provider account reference through a trusted registry; verify tenant/payment reference scope consistency.

**Exercise D — Transaction.** The inbox insert succeeds, but the payment update fails. If the two operations run in separate transactions, what happens when the provider retries?

*Hint:* The inbox may cause retries to be treated as duplicates, leaving the payment missed. An atomic transaction or appropriate durable workflow/outbox is required.

## 11. Key takeaways

**A webhook is an untrusted inbound adapter until verified.** Verify the signature over the raw body and the timestamp before parsing; validate the schema and map the provider event into an application command. The use case verifies the provider account/tenant, applies domain rules, and enforces idempotency.

Keep secrets, HTTP, JSON, HMAC, and provider-specific mapping in the adapter; keep payment policies and input/output port contracts in the application/domain. Acknowledge only after processing or durable persistence, guarantee atomicity between deduplication and business updates, and test signatures, replays, duplicates, tenant mapping, and transaction rollbacks.
