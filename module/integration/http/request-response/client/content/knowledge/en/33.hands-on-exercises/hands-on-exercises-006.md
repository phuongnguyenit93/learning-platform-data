# Hands-On Retry of Write Operations with an Idempotency Key

## 1. Lab Objective: Response Lost After the Provider Commits

You are building an Order Service that integrates with a Billing API. When a user confirms an order, the Order Service sends a create-payment command:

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

Billing records the payment successfully, but the response is lost in transit due to a connection reset or timeout. Order Service sees only an I/O error and has no idea whether the payment was created.

If the client resends the POST with a new operation identity, Billing may create a second payment. If the client retries the same operation with a **stable idempotency key**, the provider can recognize the retry and return the stored result.

This lab practices the complete flow:

1. Create a logical write operation and generate an idempotency key once.
2. Keep the key and payload identical across all HTTP attempts.
3. Configure Spring `RestClient` to call the provider.
4. Build a fake provider that records the side effect and then intentionally drops the connection before sending the first response.
5. Retry with bounded attempts, backoff, and an overall deadline.
6. Verify the provider creates only one payment despite receiving multiple HTTP attempts.
7. Test same-key different-payload conflicts, concurrent duplicates, deadlines, and non-retryable errors.
8. Build metrics, logs, and a runbook for operations.

**Expected Output**

For one logical payment:

```text
HTTP attempt 1:
  Provider receives POST
  Provider saves payment + idempotency result
  Provider closes connection before sending response
  Client receives transport error

HTTP attempt 2:
  Client resends same Idempotency-Key + same payload
  Provider finds stored result
  Provider returns original payment receipt

Result:
  HTTP attempts             = 2
  Logical payment           = 1
  Provider side effects     = 1
  Client receives receipt   = yes
```

This achieves an **effectively-once business effect within the idempotency contract**, not a guarantee of network-level exactly-once delivery.

**Module scope:** This lesson belongs to the **Hands-on Exercises** chapter of `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, the module on designing reliable HTTP clients for service integrations: URIs, headers, methods, responses, authentication, timeouts, retries, connection management; practicing JDK `HttpClient`, Spring `RestClient`/`WebClient`, error handling, observability, and abnormal network testing.

## 2. Environment Setup and Lab Structure

### 2.1. Requirements

- Java 17 or newer.
- Spring Boot 3.x / Spring Framework 6.1 or newer for `RestClient`.
- Maven or Gradle.
- JUnit 5.
- MockWebServer 4.x to simulate dropped responses.
- Basic familiarity with HTTP POST, JSON, exception handling, and UUIDs.

The lab uses synchronous `RestClient` so the retry loop is transparent. The same principles apply to JDK `HttpClient` or `WebClient`; an extension near the end converts the flow to reactive.

### 2.2. Illustrative Dependencies

With Maven, core dependencies:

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

If your project manages versions via Spring Boot dependency management, keep the project's Spring Boot version. Use matching major/minor compatibility for OkHttp/MockWebServer in test dependencies.

### 2.3. Suggested Package Structure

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

The snippets below represent illustrative files/fragments by package. Add any missing imports, constructors, bean wiring, and exception types for your project; do not copy all snippets into one single file.

## 3. Step 1 — Define the Logical Operation Before Sending Any Request

An idempotency key belongs to **one logical business operation**, not to an individual HTTP attempt.

For example, the user clicks "Pay" once:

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

Generate the key once:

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

When the command is created, persist `operationId` with the business operation before calling the provider. If the process restarts after Billing commits but before the client receives the response, a recovery worker must read back the same operation record and reuse the exact same `operationId`.

**Never generate a new UUID inside a retry loop.** Generating a new key on each attempt causes the provider to treat each retry as an independent payment.

### 3.1. Distinguishing Operation ID, Request ID, and Idempotency Key

| Identifier | Lifecycle | Used for |
| --- | --- | --- |
| Logical operation ID | One business command | Business identification and recovery |
| Idempotency key | One logical write operation within provider scope | Preventing duplicate side effects |
| HTTP attempt ID | Per send attempt | Counting, tracing, and transport diagnostics |
| Trace/correlation ID | One trace or request flow | Correlating logs/spans across services |

One operation may have 3 HTTP attempt IDs while keeping a single idempotency key. Trace IDs may differ when a background job retries later; the key must come from the persisted operation.

### 3.2. Keys Must Be Sufficiently Unique and Carry No Secrets

- A random UUID or identifier with sufficient entropy is typically suitable.
- Scope keys per merchant/account and operation/endpoint at the provider.
- Avoid predictable sequential integers on public endpoints where guessing a key could retrieve someone else's result.
- An idempotency key does not replace authentication or authorization.
- Never place keys or sensitive payloads in metric labels; logs may record hashed or truncated references per policy.

## 4. Step 2 — Design the Idempotency Contract on the Provider

A client can rely on idempotency only when **the provider enforces that contract**. Sending an `Idempotency-Key` header to an API without deduplication does not make POST safe.

Header names, key scoping, duplicate status codes, response replay behavior, and retention windows are part of the **provider contract**. Never assume all APIs share the same header name or semantics; verify API documentation before implementing. Nor is an idempotency key an automatic HTTP guarantee provided by TCP or POST.

### 4.1. Minimum Contract

| Scenario | Provider behavior |
| --- | --- |
| Key does not exist | Execute operation and store result |
| Same key, same request fingerprint, completed | Return stored result |
| Same key, same fingerprint, in progress | Wait boundedly or return `202/409` with status/retry guidance |
| Same key, different payload | Return `409 Conflict`; create no side effect |
| Retry after lost response | Return stored receipt |
| Key past retention | Behavior must be explicitly defined; client must not assume keys live forever |

### 4.2. Fingerprints Must Capture Request Meaning

The provider should compute the fingerprint from:

- Merchant/tenant/account scope.
- Operation/HTTP method and endpoint semantics.
- Canonical payload or payload hash.
- Every field that affects the side effect.

Do not compare only order ID if amount, currency, or beneficiary also affect the payment. Reusing a key while changing amount from 259900 to 2599000 must trigger a conflict.

### 4.3. Suggested Idempotency Table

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

Uniqueness must be enforced in the database, not only via `SELECT` then `INSERT` in application code. Two concurrent requests can both read "not found"; a unique constraint is the final safeguard.

### 4.4. Side Effects and Idempotency Records Must Commit Consistently

If the provider saves the idempotency record while the payment transaction rolls back, the record must not be marked `COMPLETED`. If the payment commits while the idempotency record fails to commit, a retry can create a second payment.

When side effects live in the same database:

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

Operations must be guarded by transactions, locking, and unique constraints. If payments execute against an external processor, a local DB transaction cannot be atomic with the remote charge; pass a provider idempotency key to the processor, use a transactional outbox/saga, and reconcile.

### 4.5. IN_PROGRESS State and Concurrent Duplicates

When two requests with the same key arrive nearly simultaneously:

1. One request wins the right to create the idempotency record.
2. The other hits a unique conflict/lock and reads the current state.
3. If `COMPLETED`, return the stored response.
4. If `IN_PROGRESS`, return the contract-defined response or wait boundedly.
5. If the first request crashes mid-flight, recovery policy determines whether the record can continue or be marked retryable.

Never leave `IN_PROGRESS` stuck forever. Enforce lease/owner tokens, timeouts, recovery jobs, and controlled state transitions.

## 5. Step 3 — Produce a Stable Replayable Response

Sample receipt:

```json
{
  "paymentId": "PAY-900042",
  "orderId": "ORD-2026-0042",
  "status": "AUTHORIZED",
  "amountMinor": 259900,
  "currency": "VND"
}
```

The provider should store status/body or enough data to reconstruct an equivalent response. On a same-key retry:

- Return the same resource/payment ID.
- Do not call the processor to create a new charge.
- Do not increment side-effect counters.
- Optionally add a header like `Idempotency-Replayed: true` if specified by contract.

Responses need not be byte-for-byte identical if headers such as `Date` or request ID differ; the **business result** must remain stable per contract.

## 6. Step 4 — Create Replayable DTOs and Payloads

The client must send identical semantics on every attempt. Never serialize from a mutable object that changes between retries.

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

### 6.2. Serialize Once into a Byte Array

```java
byte[] requestBody = objectMapper.writeValueAsBytes(command);
String idempotencyKey = command.operationId().toString();
```

Keep `requestBody` and `idempotencyKey` fixed outside the retry loop. A `byte[]` can be re-sent multiple times; a one-shot `InputStream` or single-use publisher usually cannot be replayed.

If the provider hashes raw bytes for its fingerprint, serializing once keeps payload bytes identical. If the provider canonicalizes JSON, the contract must specify field/number/string normalization rules.

### 6.3. Never Rebuild the Payload from Mutating State

Avoid:

```java
for (int attempt = 1; attempt <= 3; attempt++) {
    command = command.withUpdatedTimestamp(Instant.now());
    byte[] body = objectMapper.writeValueAsBytes(command);
    send(body);
}
```

Changing payloads across attempts causes the provider to return `409` or execute a different operation. If business data genuinely changes, create a new logical operation with a new key per domain rules.

## 7. Step 5 — Configure RestClient for Billing

Create a single client reused across the application lifecycle. Never instantiate a new `RestClient` per attempt.

### 7.1. Base URL and Request Factory Configuration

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

This is an example configuration for Spring Framework 6.1+. In real projects, load the base URL from externalized configuration and credentials from a secret/token provider. Never hardcode production hosts or secrets in source code.

`connectTimeout` applies only when opening a new connection. The request factory's `readTimeout` bounds waiting for data per implementation; it does not replace the logical operation's overall deadline. Verify exact timeout semantics for your Spring/JDK version.

### 7.2. Set Deadlines Using a Monotonic Clock

Do not use `Instant.now()` to measure elapsed timeouts, as wall clocks can jump. Use `System.nanoTime()`:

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

For very large budgets, check for nanosecond addition overflow. In this lab, deadlines are only a few seconds. Production should create the deadline once at the operation boundary and pass remaining budgets across layers—never reset the timeout on each retry.

### 7.3. Bounded Retry Policy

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

Lab values:

```java
RetryPolicy policy = new RetryPolicy(
        3,
        Duration.ofMillis(50),
        Duration.ofMillis(500));
```

`maxAttempts = 3` means at most 3 total HTTP attempts including the initial attempt—not 1 initial attempt plus 3 extra retries.

## 8. Step 6 — Classify Retryable Failures

Never retry every `ResourceAccessException`. I/O exceptions include connect refused/reset/timeout, yet also TLS trust errors, bad DNS, or configuration bugs.

### 8.1. Minimal Exception Taxonomy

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

This is an illustrative allowlist, not a perfect portable classifier:

- `ConnectException` typically indicates TCP connection failure, including refused on many OSes.
- `SocketTimeoutException` requires distinguishing connect vs. read timeout and checking remaining overall deadline.
- `SocketException` can represent reset/broken pipe, yet covers other socket errors too. Production should pair phase telemetry with transport-specific causes.
- `UnknownHostException` usually requires fixing DNS/hostnames; fast retries will not fix a bad hostname.
- `SSLException` such as certificate trust or hostname mismatch must never be retried as a transient network error.

Never parse exception message strings to drive business replay decisions. If a transport error cannot be classified, record outcome `UNKNOWN` and retry only when the provider idempotency contract is strong, deadline remains, and policy permits.

### 8.2. Retry HTTP Statuses Under a Separate Policy

Receiving an HTTP status means the client received a response from the current hop:

| Status | Lab action |
| --- | --- |
| 400/401/403/404/409/422 | Do not auto-retry; fix request/auth or handle conflict |
| 429 | Retry only if policy allows, honoring `Retry-After` and deadline |
| 500 | Do not retry by default in lab; requires explicit contract |
| 502/503/504 | Retry candidate using the same idempotency key |
| 2xx | Success; return receipt |

A 503 from a proxy can be transient, while a 503 from the provider might also occur after a side effect. The idempotency key guards against duplicate effects; it does not guarantee a retry will help or that the provider has recovered.

## 9. Step 7 — Implement PaymentClient Preserving Key and Payload

This is the core of the lab. `PaymentClient` serializes the payload once, derives the header from the persisted operation ID, and loops attempts with identical bytes and key.

### 9.1. Application Exception Types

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

`PaymentClient` calls `TransportFailures.isRetryableTransportFailure` from section 8.1. In larger projects, inject a `TransportFailureClassifier` to unit-test and vary policies by connector easily.

### 9.3. Important Code Notes

- `body` and `key` are built **before** the loop and stay immutable.
- The same `PaymentCommand.operationId()` must survive restarts; never generate a new key inside `create()` during recovery.
- `RestClient` and connection pools are reused.
- Retries apply only to allowlisted transport failures or 502/503/504 statuses.
- 4xx codes like 409/422 are never blindly retried.
- `deadline` bounds the entire logical operation; backoff waits fit within the remaining budget.
- When attempts exhaust after a transport error post-send, the exception explicitly notes the outcome may be unknown.

`RestClient` is blocking. `Thread.sleep` here blocks the caller thread; never run this on a Reactor event loop. Production can use a concurrency-bounded scheduler/job executor, or Resilience4j retries preserving the same key, body, and deadline semantics.

### 9.4. Production Hardening Checklist

1. Parse `Retry-After` on 429/503 per provider contract, bounded by overall deadline.
2. Configure per-attempt connect/response timeouts smaller than remaining overall budget.
3. Record attempt numbers and error categories in metrics and traces.
4. Persist operation states `PENDING/UNKNOWN/CONFIRMED` for restart recovery.
5. Enforce concurrency and rate limits matching provider quotas.
6. Confirm the provider's idempotency-key retention exceeds your retry/recovery window.
7. Never log raw payment bodies, access tokens, or keys.

## 10. Step 8 — Fake Provider Commits the Side Effect and Drops the Response

This is the central lab test. MockWebServer will:

1. Receive the first POST.
2. Store the idempotency key and payload fingerprint.
3. Increment the side-effect counter once (simulating committed payment).
4. Close the socket after reading the request but before sending a response.
5. Receive the retry with the same key/payload and return the stored receipt.

### 10.1. Dispatcher Simulating Provider Idempotency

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

This is a test-only fake provider using a synchronized map to demonstrate atomic deduplication within a single JVM. Production requires durable database unique constraints/transactions; an in-memory `HashMap` does not replace a persistent idempotency store.

### 10.2. Why DISCONNECT_AFTER_REQUEST Matters

`DISCONNECT_AFTER_REQUEST` instructs MockWebServer to read the full request and then close the connection instead of sending a response. The dispatcher already persisted the payment before returning that policy, reproducing the exact dangerous window:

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

Disconnecting before the server reads the request only tests a connect/write failure—it does not test a side effect that already committed.

### 10.3. Fixed Receipt Data in the Fake

The fake uses a fixed receipt so the test focuses on identity and deduplication. In a real system, the response is built from the newly committed payment record and saved alongside the idempotency record in the same transaction.

To test multiple commands, extend the fake to parse the JSON request and generate receipts from the payload; fingerprints should canonicalize per contract rather than comparing raw text when JSON field ordering/whitespace is insignificant.

## 11. Step 9 — Integration Test for Lost Response After Commit

This test proves three things:

- The client genuinely retries the request after a transport failure.
- Both attempts carry the exact same key and body.
- The provider produces only one side effect while the client receives the receipt.

### 11.1. Main Test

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

If the client fails to retry the exception returned by your connector in this test, inspect the exception cause chain and adjust the allowlist for that transport. Never widen it to retry every `RuntimeException`. Also check whether the connector performs hidden retries: requests received at the fake provider must match actual attempts.

### 11.2. Expected Assertions

```text
assert receipt.paymentId == PAY-900042
assert requestCount == 2
assert paymentEffects == 1
assert storedOperations == 1
assert key[0] == key[1]
assert body[0] == body[1]
```

If `requestCount == 1`, either the client did not retry or the transport did not raise the expected failure. If `paymentEffects == 2`, the provider's idempotency logic is broken. If keys differ, the client generated keys per attempt instead of per logical operation. If bodies differ, serialization or payload state is unstable.

## 12. Step 10 — Testing Conflicts and Concurrent Duplicates

### 12.1. Same Key With Different Payload Must Conflict

Verify against the fake dispatcher:

```text
POST key=K, body=amount 259900
  -> create PAY-900042

POST key=K, body=amount 999900
  -> 409 idempotency_key_reused
  -> paymentEffects remains 1
```

Write a dedicated test calling the dispatcher/client twice with the same key and different amounts. Assert HTTP 409 is not retried and the side-effect counter does not increment.

### 12.2. Same Key and Payload Concurrently

Run two logical callers sharing `operationId` and payload:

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

The two client calls may produce 2 or 3 HTTP attempts depending on which request hits the disconnect and timing; the critical assertions are matching payment IDs and exactly one side effect. The fake dispatcher serializes map access; a production database achieves the same across multiple application instances via unique constraints and transactions.

### 12.3. Two Different Operations Must Have Two Keys

Create two `PaymentCommand`s with distinct `operationId`s. Both must create two payments if business policy allows:

```text
operation A -> key KA -> payment PA
operation B -> key KB -> payment PB

KA != KB
PA != PB
side effects = 2
```

Idempotency is not eternal deduplication by order ID. Two valid payments for the same order (e.g., separate captures or installments per contract) can be two distinct logical operations.

## 13. Step 11 — Persisting the Operation ID for Crash Recovery

An in-method retry loop only handles failures while the process stays alive. Production also faces:

1. Client sends POST.
2. Provider commits payment.
3. Response is lost.
4. Order Service process restarts or pod terminates.
5. Another worker resumes the pending payment.

If `operationId` lived only in memory, the new worker could generate a fresh key and create a duplicate. Persist the operation identity before making the outbound call.

### 13.1. Caller-Side Operations Table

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

Suggested states:

| State | Meaning |
| --- | --- |
| `PENDING` | Operation saved, provider result not yet confirmed |
| `IN_FLIGHT` | A worker is processing; requires lease/lock to prevent concurrent out-of-policy sends |
| `UNKNOWN` | Transport outcome undetermined; provider may have committed |
| `CONFIRMED` | Receipt / provider reference confirmed |
| `REJECTED` | Provider returned a terminal business rejection |
| `RECONCILIATION_REQUIRED` | Outcome cannot be determined automatically; requires lookup / manual workflow |

### 13.2. Persist Before Calling the Network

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

`createPendingIfAbsent` is an illustrative domain/repository operation. Never hold a database transaction open across a network call; commit the operation record first, call the provider, and then update the result in a separate transaction. Use optimistic locking/leases to coordinate recovery workers.

### 13.3. Recovery Job Reuses the Exact Same Key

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

For `UNKNOWN`, prefer provider status lookup by idempotency key or payment reference if available. If the provider supports direct retry with the same key and guarantees replay, the client can resend the exact request. Never mint a new operation ID just because a new worker or trace ID is handling it.

### 13.4. Provider Retention Must Exceed Your Recovery Window

If the provider deletes idempotency records after 24 hours while callers can retry/recover after 7 days, a late retry can create a new side effect. Both parties must agree on:

- Idempotency retention window.
- Caller retry/reconciliation window.
- Key expiry behavior.
- How to query outcomes after expiry.
- Business rules when an old operation remains `UNKNOWN`.

Never automatically retry an operation past the retention window without a status lookup or alternative deduplication mechanism.

## 14. Step 12 — Testing Branches That Must Not Retry

A sound retry policy proves both sides: transient errors retry and permanent errors **do not**.

### 14.1. HTTP 409 Payload Mismatch

Using the section 10 dispatcher with `loseFirstResponse = false`:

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

The fake dispatcher returns `409` when the same key arrives with a different body. The client does not retry this status; the side-effect counter stays 1.

Note that this test intentionally calls the client a second time with the same operation ID and an altered payload. In production, the repository/domain layer must prevent mutating an immutable command once persisted.

### 14.2. Invalid Hostname/TLS Trust Does Not Retry

Test the classifier directly:

```java
assertFalse(TransportFailures.isRetryableTransportFailure(
        new java.net.UnknownHostException("bad-host")));

assertFalse(TransportFailures.isRetryableTransportFailure(
        new javax.net.ssl.SSLHandshakeException(
                "certificate validation failed")));
```

This is a unit test for the allowlist. You do not need a real network request to prove a bad hostname or certificate trust failure will not be retried.

### 14.3. HTTP 400/401/403/409/422

Fake provider returns these permanent statuses and increments the request counter. Assert:

- Client throws the status exception.
- Request count equals 1.
- Zero retry attempts.
- Operation state updates per business policy, never marked `CONFIRMED`.

Never retry auth/configuration errors, which wastes capacity and masks credential/permission defects.

### 14.4. Exhausted Attempts When the Provider May Have Committed

Test variant: the fake provider drops the response on every attempt while creating the side effect on the first attempt only. The client exhausts `maxAttempts` and throws `PaymentTransportException` indicating an unknown outcome.

Expected:

```text
attempts = maxAttempts
paymentEffects = 1
client result = UNKNOWN
operation state = UNKNOWN
next action = status lookup / reconciliation
```

Never transition the operation to `REJECTED` simply because the client received no response.

## 15. Step 13 — Define Provider Behavior While a Request Is IN_PROGRESS

Idempotency is more than a `key -> response` map. Production must handle concurrent requests, process crashes, and external side effects.

### 15.1. State Machine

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

Never move `IN_PROGRESS` to `RETRYABLE_FAILURE` solely because a worker lease expired if an external processor may have charged already. Query the external operation or pass the same idempotency key to the processor.

### 15.2. Database Atomicity

When the payment record and idempotency record live in the same DB:

- Enforce a unique scoped key.
- Create the payment and finalize the idempotency response in the same transaction.
- Store status/body or a reference sufficient to reconstruct it.
- Commit both together.
- Duplicate transactions read the committed state and replay it.

When using `INSERT ... ON CONFLICT`, conflict handling must reload the record and compare fingerprints. Never treat every unique violation as a valid replay; same key with different payload must return a conflict.

### 15.3. External Payment Processor

If Billing calls an external payment processor:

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

Billing must persist the mapping between the client key and processor key. If Billing crashes after the processor charges but before saving the result, recovery must query the external operation or retry with the same processor key. A local DB transaction cannot roll back a charge committed in an external system.

A transactional outbox records the intent to call the processor inside the same transaction as the payment operation; a worker delivers the outbox event at-least-once while processor idempotency prevents double charges. Reconciliation is still required when remote outcomes are unknown.

### 15.4. Retention and Privacy

- Retain records long enough for agreed retry, reconciliation, and dispute windows.
- Never store raw payment secrets in the idempotency table.
- Encrypt/restrict access to response bodies containing sensitive data.
- Purge/mask data per retention policy while keeping tombstones/key hashes if needed to prevent late duplicates.
- Never allow another tenant to read a stored response simply by guessing a key; always scope by authenticated merchant.

## 16. Step 14 — Add Observability for Logical Operations and HTTP Attempts

One payment can trigger multiple HTTP attempts. Metrics should cover both levels:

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

Metric names are illustrative; keep labels bounded. Never put order IDs, payment IDs, idempotency keys, raw URIs, customer IDs, or exception messages into metric labels.

### 16.1. Client Counters and Timers

Micrometer pseudo-code:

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

Place `attempts.increment()` and the attempt timer around **each** HTTP call inside the retry loop. Place the logical operation timer outside the loop. Do not increment the attempt counter merely while sleeping for backoff.

### 16.2. Distinguishing Outcomes

| Outcome | Meaning |
| --- | --- |
| `SUCCESS` | Client received a valid receipt |
| `HTTP_REJECTED` | Provider returned a terminal business rejection |
| `TRANSPORT_FAILURE` | Attempt received no response due to I/O |
| `RETRYING` | Prior attempt hit a transient failure; logical operation continues |
| `UNKNOWN` | Attempts/deadline exhausted; provider may have committed |
| `RECONCILED` | Provider lookup determined the outcome |

Never count transport exceptions as business rejections. Never mark an operation `FAILED` solely because an attempt received no response.

### 16.3. Structured Logging Without Secrets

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

Include a policy-approved correlation ID or operation reference. Never log raw payment JSON, access tokens, `Authorization`, full idempotency keys, or response bodies containing sensitive data.

### 16.4. Suggested PromQL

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

Adjust series names to your actual registry/naming conventions. Ratio queries should handle zero denominators and surface no-data rather than reporting 0 when there are no attempts.

## 17. Step 15 — Handling Retry-After and Provider Rate Limits

The core lab retries 502/503/504. When extending to 429:

- Retry only if the provider contract permits and the operation retains idempotency protection.
- Parse `Retry-After` as delta-seconds or HTTP-date.
- Never sleep longer than the remaining overall deadline.
- Apply an upper bound so a server cannot force a client to hold an operation indefinitely.
- Pair with a rate limiter to shed load when quota is exhausted.

Delta-seconds parsing example:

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

This handles delta-seconds only; production must parse RFC HTTP-dates, account for clock skew, and clamp values. If the header is invalid, use bounded jittered backoff per policy. Never immediately loop retries on 429.

## 18. Step 16 — Testing Timeouts and Deadlines Honestly

`overallBudget` in the `PaymentClient` example is checked before each attempt and before backoff. It does not preemptively abort a blocking `RestClient` call stuck waiting on the network. Therefore:

1. Configure transport connect and read timeouts.
2. Ensure each attempt timeout is bounded below the remaining overall budget.
3. Choose a total budget large enough for max attempts, per-attempt timeouts, and backoff.
4. For hard deadlines requiring immediate cancellation, consider `WebClient`/JDK async and propagate cancellation to the transport.
5. Upon deadline expiry, record `UNKNOWN` if any request may have reached the provider.

The lab uses a 1 s connect timeout, 2 s read timeout, up to 3 attempts, and short backoff; a 10 s overall budget is an illustrative budget covering that configuration under normal conditions. It does not guarantee a hard wall-clock deadline if DNS/TLS/connector phases lack proper timeouts.

### 18.1. Deadline vs. Timeout

| Limit | Scope |
| --- | --- |
| Connect timeout | Establishing one new TCP connection |
| Read/response timeout | Waiting for data/response per request factory |
| Pool acquire timeout | Waiting for a slot in the connection pool |
| Per-attempt timeout | One HTTP attempt |
| Overall operation deadline | Entire logical operation including queues, attempts, and backoff |

Never reset the overall deadline on each retry. Never give an attempt a 10-second timeout when the caller has only 2 seconds left.

### 18.2. Behavior on Deadline Expiry

- If no request was sent: may be marked `NOT_SENT` given clear evidence.
- If a request was sent with no result: mark `UNKNOWN`.
- If a clear business rejection arrived: handle per status/contract.
- If provider status lookup confirms commit: transition to `CONFIRMED`.
- If provider confirms not committed: may resume retry per policy and retention.

Never automatically turn deadline exceeded into `FAILED` if a request was already dispatched.

## 19. Step 17 — Translating Principles to WebClient

`WebClient` uses reactive publishers; retries must recreate the HTTP request publisher on every subscription while keeping the exact same key and body bytes. Never block the event loop with `Thread.sleep`.

### 19.1. One Reactive Attempt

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

`body` and `key` are built outside the retry operator; `attempt()` creates a fresh publisher per retry while reusing identical data. Never pass a single-use consumed body publisher.

### 19.2. Retry With Filter and Backoff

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

This is an abbreviated example: `Retry.backoff(2, ...)` typically means two retries beyond the initial subscription, matching a 3-attempt total cap. Production must:

- Filter exact transport/status exceptions; never retry permanent 4xx errors.
- Combine with deadlines and cancellation.
- Keep key/body immutable.
- Instrument each subscription/attempt.
- Ensure the retry operator does not wrap a publisher that improperly cached responses/errors.
- Handle 429/`Retry-After` under a dedicated policy.

Never place `doOnSubscribe`/counters outside the retry operator and treat them as attempt counters when the operator resubscribes multiple times; put per-attempt instrumentation inside `Mono.defer`.

### 19.3. Cancellation

If the caller cancels during retry/backoff:

- Do not start another attempt.
- Cancel pending backoff timers/subscriptions.
- Abort the local HTTP exchange if supported by the connector.
- Release body buffers.
- Keep operation state `UNKNOWN` if an earlier attempt may have committed.

Reactive cancellation does not roll back remote side effects.

## 20. Step 18 — Run the Lab in Order and Record Results

Proceed step by step rather than enabling retries right away:

### 20.1. Baseline Without Retry

1. Create `PaymentCommand` with a fixed operation ID.
2. Call the fake provider once with `loseFirstResponse = true`.
3. Observe the transport exception on the client.
4. Verify the fake provider incremented side-effect count to 1.
5. Verify the client received no receipt even though the provider saved the payment.

The baseline must clearly exhibit **unknown outcome**: sending once without a response does not mean no side effect happened.

### 20.2. Enable Idempotency and Retry

1. Add the `Idempotency-Key` header from the persisted operation ID.
2. Enable provider deduplication by key and fingerprint.
3. Keep payload bytes constant.
4. Enable retry policy up to 3 attempts.
5. Re-run the lost-response-after-commit test.
6. Confirm the client receives the receipt on the next attempt.
7. Confirm the provider side-effect count remains 1.

### 20.3. Run Negative Tests

- Same key, different body → 409, no new side effect.
- Same key, same body → replays original receipt.
- Two concurrent calls with same key → one payment.
- Two distinct keys → two logical payments if business commands are valid.
- DNS/TLS config error → no retry.
- HTTP 400/401/403/409/422 → no retry.
- HTTP 503/504 → retry same key if deadline remains.
- Attempts exhausted after possible commit → `UNKNOWN`, transition to reconciliation.

### 20.4. Record Results

| Metric | Baseline | After idempotency + retry |
| --- | ---: | ---: |
| HTTP attempts | 1 | 2 |
| Provider side effects | 1 | 1 |
| Client received receipt | No | Yes |
| Duplicate payment | Unknown if caller retries with new key | 0 |
| Logical outcome | UNKNOWN | CONFIRMED |

The count of 2 attempts reflects the fake server dropping only the first response with no hidden retries in the connector. If a connector performs hidden retries, inspect real `requestCount` and enforce one clear retry owner.

### 20.5. Running the Test

With Maven Wrapper:

```bash
./mvnw -Dtest=PaymentClientIdempotencyTest test
```

On Windows:

```powershell
.\mvnw.cmd -Dtest=PaymentClientIdempotencyTest test
```

If a test fails, inspect request counts, cause chains, and provider side-effect counts to distinguish classifier bugs, transport fault simulation issues, or provider deduplication bugs. Never "fix" a failing test by relaxing `assertEquals(1, dispatcher.paymentEffects())`.

## 21. Step 19 — Runbook When Payment Outcome Is Unknown

**Symptom:** Order Service hits a timeout/reset calling Billing and does not know whether the payment was created.

1. Look up the persisted operation in the order/payment workflow.
2. Read its `operationId` and current state; do not create a new operation.
3. Check attempt count, provider alias, timestamps, and exception phase.
4. Query Billing by idempotency key or provider operation reference.
5. If the provider returns a committed receipt, update the caller operation to `CONFIRMED`.
6. If the provider confirms not committed and the key is within retention, retry with the exact same key and payload.
7. If the provider reports `IN_PROGRESS`, wait/poll per contract within deadline.
8. If retention expired or the provider offers no lookup, transition to `RECONCILIATION_REQUIRED`.
9. Never retry with a brand-new key to "try again".
10. Audit for duplicate effects and retry amplification after the incident.

### 21.1. Evidence-Based Decisions

| Evidence | Caller action |
| --- | --- |
| TCP connect refused before sending request | May retry boundedly if endpoint outage is transient and key stays stable |
| Reset after sending body | Outcome unknown; query/retry with same key per contract |
| HTTP 201 + valid receipt | Mark confirmed |
| HTTP 409 key/payload mismatch | Stop; investigate operation identity/payload mutation |
| HTTP 202 in progress | Poll/status lookup per contract |
| HTTP 429 | Honor `Retry-After`/rate policy and deadline |
| Attempts exhausted | Persist `UNKNOWN`, do not conclude business failure |
| Provider status lookup says committed | Persist provider receipt, never submit a new operation |
| Provider status lookup says not committed | Retry same key if within retention/deadline |

### 21.2. When Is Manual Reconciliation Required?

- Provider offers no idempotency lookup and the response was lost after a possible commit.
- Key retention expired while the operation remained unknown.
- Provider reports duplicate/conflict mismatching the local payload.
- External processor stays pending past SLA.
- Signs appear of two payment IDs for one logical operation.

Manual reconciliation requires an audit trail and proper authorization; never edit the DB directly to hide duplicates.

## 22. Implementation Bugs to Proactively Hunt For

| Bug | Impact | How to detect |
| --- | --- | --- |
| Generating key inside retry loop | Every attempt becomes a new operation | Assert identical key across all attempts |
| Regenerating key after restart | Recovery can create duplicates | Restart test with persisted operation ID |
| Reserializing mutable object per retry | Fingerprint mismatch or altered business request | Assert identical body bytes |
| Provider checking keys only in memory | Duplicates across instances/restarts | Multi-instance integration test / DB unique constraint |
| Non-atomic check-then-insert | Race creates two side effects | Concurrent test + unique constraint |
| Not scoping keys by tenant/operation | Cross-tenant collisions or response leaks | Merchant/operation namespace test |
| Key retention shorter than retry window | Late retry can create a new side effect | Expiry contract test |
| Saving payment and idempotency record in separate transactions | One commits while the other rolls back | Fault injection between commits |
| Retrying every `IOException` | Retries TLS/DNS/config errors, load storm | Classifier unit tests |
| Retrying 409/422 | Loops permanent errors | Assert attempt count equals 1 |
| Ignoring `Retry-After` | Overloads provider | 429 tests with delta-seconds and HTTP-date |
| Backoff outside deadline | Logical operation breaches SLA | Fake clock / deadline tests |
| Using `sleep` on event loop | Blocks other reactive requests | Thread diagnostics / load test |
| Not tracking unknown outcomes | Loses track of committed payments unknown to client | `UNKNOWN` outcome dashboard |
| Logging raw keys/bodies | Payment data leaks | Log redaction tests/reviews |

## 23. Lab Acceptance Criteria

The lab is complete when all criteria below are verified:

### 23.1. Client

- [ ] Logical operation ID is created once and persisted before the HTTP call.
- [ ] Idempotency key derives from the operation ID and is never regenerated on retry.
- [ ] Request body is serialized once and replayable.
- [ ] `RestClient` instance is reused across lifecycle.
- [ ] Retries enforce max attempts, jitter/backoff, and overall budget.
- [ ] Only policy-approved transport/status errors trigger retries.
- [ ] Permanent 4xx and TLS/DNS config errors are never blindly retried.
- [ ] Exhausted attempts after a possible commit record `UNKNOWN`.

### 23.2. Provider

- [ ] Idempotency key has a unique scope per merchant and operation.
- [ ] Provider persists request fingerprints.
- [ ] Same key + same payload replays the stored result.
- [ ] Same key + different payload returns conflict.
- [ ] Concurrent duplicates never produce two side effects.
- [ ] Payment effect and idempotency result commit consistently.
- [ ] `IN_PROGRESS` has a lease/recovery policy.
- [ ] Retention covers the caller's retry/reconciliation window.

### 23.3. Testing and Operations

- [ ] Test drops response **after provider commit**.
- [ ] Assert attempts > 1 while side effects = 1.
- [ ] Assert all attempts carry identical key and body.
- [ ] Test conflicts, concurrent duplicates, and distinct operation IDs.
- [ ] Test permanent errors never retry.
- [ ] Test deadline/attempt exhaustion and status lookup/reconciliation.
- [ ] Metrics separate logical operations from HTTP attempts.
- [ ] Logs/traces never leak payment bodies, `Authorization`, or secrets.
- [ ] Runbook resolves operations with `UNKNOWN` outcomes.

## 24. Self-Assessment Questions

1. Does an idempotency key represent an HTTP attempt or a logical business operation?
2. Why must the key be persisted before calling the provider?
3. Why serialize the payload once before the retry loop?
4. Which fields must the provider store to detect same-key different-payload conflicts?
5. Why must uniqueness be enforced in the database?
6. What happens if the payment commits while the idempotency record fails to commit?
7. Why does a TCP reset after POST not prove the payment failed?
8. Why is an idempotency key not an authentication token?
9. When the same key is `IN_PROGRESS`, how should the provider respond?
10. Which header must 429 retries honor?
11. Why should retry count include the initial attempt?
12. Why is `Thread.sleep` unsuitable on a `WebClient` event loop?
13. When attempts exhaust with no response, what state should the caller save?
14. Once idempotency retention expires, can the same key still be retried safely?
15. Why does a transactional outbox still need downstream idempotency?

### 24.1. Short Guiding Answers

1. A logical business operation.
2. So crash recovery reuses the exact same key.
3. Ensures payload semantics and bytes remain unchanged.
4. Scope, operation, method/endpoint, and payload fingerprint.
5. Because application-level check-then-insert races across instances.
6. A retry can create a second side effect.
7. The server may have committed before the response was lost.
8. Keys only deduplicate; authorization must still be enforced.
9. Wait boundedly, return in-progress, or point to status lookup per contract.
10. `Retry-After`.
11. So `maxAttempts` expresses the total number of sends.
12. It blocks a thread serving many concurrent I/O events.
13. `UNKNOWN` / reconciliation required.
14. No, unless an alternative lookup or deduplication guarantee exists.
15. Outbox provides at-least-once delivery; downstream must still prevent duplicate effects.

## 25. Summary

An HTTP write operation can succeed on the provider even when the client never receives the response. Therefore, retrying POST is safe only when the logical operation's identity stays stable and the provider enforces an idempotency contract.

- Generate **one idempotency key per logical write operation**, persist it before the network call, and reuse it across retries and restarts.
- Send the **exact same key and payload semantics** on every attempt; ensure the request body is replayable.
- Providers need uniquely scoped keys, request fingerprints, `IN_PROGRESS`/`COMPLETED` states, consistent transactions, and response replay.
- Retry with bounded attempts, backoff/jitter, timeouts/deadlines, and classifiers; never blindly retry 4xx, DNS/TLS config failures, or arbitrary exceptions.
- When a request may have reached the provider without a received result, record **`UNKNOWN`**, query/reconcile before creating a new business operation.
- The most critical test is **provider commit followed by lost response**; assert multiple HTTP attempts yet only one side effect.
- Track logical operations, attempts, retries, idempotency replays/conflicts, and unknown outcomes separately.

Within module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, this lab connects retry policies, HTTP request bodies, timeouts, transport failures, observability, and connection handling to a concrete business requirement: **never create duplicate payments when responses are lost**. Networks may deliver requests multiple times or drop responses; an idempotency contract keeps business effects safe within the boundaries agreed between client and provider.
