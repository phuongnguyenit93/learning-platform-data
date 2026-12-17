# Risk of Business Duplication on Timeout After Server Processing

## 1. The problem: the client not seeing success does not mean the server did nothing

This lesson belongs to the **Safe Retries** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. When designing reliable HTTP clients for integration applications, timeouts, retries, and connection cancellations can cause an error far worse than a failed request: **executing the same business operation multiple times**.

Suppose Checkout sends `POST /payments` to collect **500,000 VND**. The payment server records the transaction successfully in its database, but the `201 Created` response is lost on the network. The client exceeds its wait limit, receives a timeout, and automatically resends `POST`. If the server does not recognize this as **the same business intent**, two calls can create two charges.

```mermaid
sequenceDiagram
    participant C as Checkout / HTTP client
    participant S as Payment API
    participant D as Database
    C->>S: POST /payments (order=O-42, 500000)
    S->>D: Create transaction P-1
    D-->>S: COMMIT succeeded
    S--xC: Response 201 lost / connection reset
    Note over C: Timeout: unaware P-1 was created
    C->>S: Retry POST /payments (same order)
    S->>D: Create transaction P-2
    D-->>S: COMMIT succeeded
    S-->>C: 201 Created (P-2)
    Note over C,D: Client sees one successful response; server created two transactions
```

**Most important takeaway:** A timeout reflects **the client's observation time limit**, not the server's commit state. The outcome after a timeout is usually **ambiguous (ambiguous outcome)** and must be verified rather than automatically treated as an unprocessed failure.

After this lesson, you will know how to:

- Distinguish timeouts during connection, request sending, waiting for headers, and reading the body; understand when the server may have already processed the request.
- Explain the differences between **retry**, **idempotency**, **deduplication**, **reconciliation**, and execution guarantee levels.
- Design an idempotency key with scope, lifecycle, same-content checks, and **storage-level unique constraints**.
- Handle concurrent requests, post-commit timeouts, side effects outside the database, and lost responses.
- Apply budgeted retries with JDK HttpClient, Spring RestClient, or WebClient without duplicating business actions.
- Run fault-injection tests where the server processes successfully and then intentionally drops the response.

**Scope:** Java 17+, HTTP clients covered in the module (JDK, Spring RestClient, WebClient, Feign), and server models with transactional databases. Code below consists of design-illustration examples. Before deploying to production, adapt API contracts, libraries, transaction boundaries, and security to your actual system.

## 2. Why can't you infer the outcome from a timeout?

There are many points where a request can fail from the client's perspective:

```mermaid
flowchart TD
    A[Client starts HTTP operation] --> B{Connection established?}
    B -->|No| C[DNS / connect / TLS error]
    B -->|Yes| D{Server received full request?}
    D -->|Unknown| E[Ambiguous outcome]
    D -->|Yes| F{Business effect committed?}
    F -->|Unknown| E
    F -->|Committed| G{Response reached client?}
    G -->|Yes| H[Received 2xx / 4xx / 5xx]
    G -->|Response lost| E
    C --> I[Evaluate error and retry per contract]
    E --> J[Query/reconcile using operation ID]
```

| Failure phase | Client observation | Can we infer the server caused no side effect? |
|---|---|---|
| DNS fails to resolve hostname before opening connection | Name resolution error | Usually no new request crossed that connection; still check prior attempts and internal retries. |
| Failed to establish TCP connection | Connect timeout/refused | A request on this new connection usually did not reach the application; **do not infer the whole operation was unprocessed** if prior attempts existed. |
| TLS handshake failed | `SSLHandshakeException` or transport error | A new HTTP request usually was not sent successfully; do not treat this error as HTTP 500. |
| Error writing request body | `IOException`, connection reset | Part or all of the body may have reached the server; outcome depends on protocol/business logic. |
| Request sent, waiting for response headers | Read/response timeout | **The server may have committed** and the response was delayed/lost. |
| 201 headers received, dropped mid-response body | Body read error | The server may have committed; the client lacks a complete response to process. |
| Caller cancels after sending POST | Future/subscription cancellation or disconnect | **Does not** roll back what the server already did. |

In multi-hop systems, a reverse proxy can receive the full request, forward it to the backend, and time out before returning a response. From the client, seeing HTTP `504 Gateway Timeout` also **does not prove the backend failed to process it**.

**Conclusion:** A transport failure result, an HTTP error status, and an unexecuted business action are **three distinct statements**. Only conclude business state using evidence from the server's protocol/contract.

### 2.1. States that must be modeled

Instead of only `SUCCESS/FAILED`, a side-effecting operation typically needs states:

| State | Meaning | Appropriate action |
|---|---|---|
| `NOT_STARTED` | No request sent yet or verified reliably that server never received it | Can send for the first time. |
| `IN_PROGRESS` | Server received intent and is processing | Query/wait; do not create a new intent. |
| `SUCCEEDED` | Server confirms operation completed | Use recorded outcome. |
| `FAILED_FINAL` | Server confirms definitive failure, no side effect requiring handling | Report error per contract. |
| `UNKNOWN` | Timeout/lost response/insufficient evidence | Query status or coordinate reconciliation; do not assume definitive failure. |

Sometimes upstream returns 500 after already executing a partial external side effect beforehand. **HTTP 500 is not automatic proof of rollback.** If downstream has a local transaction, clarify commit boundaries and which side effects sit outside the transaction.

## 3. How does retry differ from idempotency?

- **Retry:** the client **resends** a request after the previous attempt failed, timed out, or returned a temporarily unacceptable outcome.
- **Idempotency:** executing the same operation with a stable identifier multiple times without **changing the final business outcome** after the first accepted execution.
- **Deduplication:** the server detects a request with the same intent/key and avoids re-creating side effects.
- **Reconciliation:** using an operation ID, idempotency key, or business reference to determine **what actually happened** when the client's outcome is unclear.

HTTP defines methods with varying semantics, yet **the HTTP method does not replace business idempotency**:

| Method | Common semantics | Watch out for |
|---|---|---|
| `GET`/`HEAD` | Safe and idempotent per HTTP, not intended to cause business side effects | Misimplemented backends may still increment counters, place orders, etc.; technical monitoring/logging do not count as business side effects. |
| `PUT` | Idempotent per HTTP semantics | Resending the same representation may be safe per contract, but does not prevent duplicate email/charge callbacks if implementation is buggy. |
| `DELETE` | Idempotent per HTTP semantics | Second call may return 404; a different status does not necessarily mean a different side effect. |
| `POST` | Not idempotent by default | Creating payments, reservations, orders, or sending emails typically requires an idempotency key or operation identifier. |
| `PATCH` | Not idempotent by default | `increment counter` differs from `set value`; must inspect specific patch semantics. |

**Same payload does not mean same operation.** Two customers can order the exact same item and quantity; if the server deduplicates globally by body hash, it will accidentally merge two valid orders. You need an **intent identifier** kept stable by the caller for one operation, yet **distinct across independent operations**.

### 3.1. Why is a retry policy still needed even with idempotency?

Idempotency protects against duplicate side effects when enforced properly by the server, but it does not:

- Guarantee upstream is healthy or will always respond;
- Guarantee every retry succeeds before the deadline;
- Permit unlimited retries without overloading the system;
- Resolve two different payment events carrying the same business meaning when the caller used two different keys;
- Guarantee uniqueness across **two systems not sharing a transaction** if external side effects lack deduplication.

Therefore, idempotency and retry complement each other: **idempotency handles the effect, retry handles the chance of getting a response under transient failures**, and reconciliation handles indeterminate states.

## 4. Idempotency key: generated once per intent

A common protocol has the client send an `Idempotency-Key` header with a high-entropy random value, keeping it unchanged across all attempts of **the same intent**.

Example:

```http
POST /payments HTTP/1.1
Host: payments.example.com
Content-Type: application/json
Idempotency-Key: 98bdfb70-35d3-4694-ab21-b88fbead2b91
Authorization: Bearer <token>

{"orderId":"O-42","amountMinor":500000,"currency":"VND"}
```

**Note:** `Idempotency-Key` only works when **the server genuinely supports and enforces it**. A client adding a header that upstream ignores will not prevent double charges. Header name, key format, scope, and retention duration must be confirmed in the partner API contract; `Idempotency-Key` is a widely used convention, not built-in "magic" on every HTTP server.

### 4.1. Where must the key be generated and stored?

For Checkout:

1. When creating intent `payment-for-order-O-42`, generate **one key** (e.g., a random UUID).
2. Store the key alongside the **business operation ID** in Checkout's durable state.
3. Send that key with the POST request.
4. On timeout, retry, or recovery after a process restart, **reuse the stored key**.
5. When the customer deliberately initiates a **new** payment intent, generate a new key per business workflow.

**Wrong:** putting `UUID.randomUUID()` inside the retry function, because each attempt will carry a different key. The server then treats each request as a new operation.

```java
// WRONG: generating a new key for each retry.
for (int attempt = 0; attempt < 3; attempt++) {
    String key = java.util.UUID.randomUUID().toString();
    sendPayment(key, request);
}

// RIGHT conceptually: key is tied to the operation, not the attempt.
String key = persistedPaymentIntent.idempotencyKey();
for (int attempt = 0; attempt < 3; attempt++) {
    sendPayment(key, request);
}
```

Errors in `sendPayment` must be classified and able to break the loop; the loop above only illustrates **where the key is created**, not a production retry loop.

### 4.2. Key scope and consistency

The server should scope keys by at least:

```text
tenant/account identifier
+ operation kind (POST /payments)
+ idempotency key
```

Alongside this, store a **fingerprint of the normalized request** (e.g., operation type, order ID, amount, currency, beneficiary) to detect a key reused with different content.

| Case | How the server should handle it |
|---|---|
| Unseen key | Atomically register the intent and process. |
| Duplicate key, matching fingerprint, result exists | Return the prior state/result; **do not re-invoke side effects**. |
| Duplicate key, different fingerprint | Explicitly reject (typically 409/422 per contract); do not silently modify the previous operation. |
| Duplicate key, intent still `IN_PROGRESS` | Return in-progress/202/409 or bounded wait per contract; do not run two instances concurrently. |
| Different tenant with identical key string | Do not allow tenant A to read tenant B's result; scope lookup/authz by tenant. |
| Key past retention window | Do not assume dedup is still active; require a retention policy and lookup/reconciliation via business operation ID if needed. |

**Do not log sensitive raw request bodies.** A fingerprint can be a hash of normalized fields, but do not treat the hash as cryptographic proof of secrecy or tamper resistance unless the security mechanism meets those requirements. Authn/authz must execute before disclosing operation state.

### 4.3. Key retention duration and business requirements

Suppose an API states keys are stored for **24 hours**. If after 25 hours the client retries using the old key, the server may treat it as a new intent, leading to duplicates. Retention duration should not be picked arbitrarily just to save DB space; it must reflect:

- Client retry windows and reprocessing jobs;
- Maximum duration an operation can remain `IN_PROGRESS`;
- How late networks/queues can deliver delayed messages;
- Investigation/reconciliation needs for financial transactions;
- Security and data retention policies.

For payments/orders, you sometimes need a **longer-lived business uniqueness constraint** than the key cache, such as `UNIQUE (merchant_id, business_payment_reference)`, to prevent duplicates after idempotency records are purged. A key only protects within the scope and retention window guaranteed by the server.

## 5. The server must enforce deduplication atomically

Typical wrong implementation:

```java
// WRONG: check-then-insert is not atomic.
if (!repository.existsByIdempotencyKey(key)) {
    chargeCard();
    repository.saveResult(key, result);
}
```

If two requests with the same key arrive **concurrently**, both threads/pods can observe "not present" and both call `chargeCard()`. Using `synchronized` inside one JVM protects only one instance, not multiple pods or restarts.

**Core solution:** use a unique constraint in shared storage (DB unique constraint/conditional write), transactions, or appropriate distributed coordination; explicitly define the operation state machine.

### 5.1. Illustrative schema in PostgreSQL

```sql
CREATE TABLE payment_idempotency (
    tenant_id          VARCHAR(100) NOT NULL,
    operation_type     VARCHAR(100) NOT NULL,
    idempotency_key    VARCHAR(150) NOT NULL,
    request_fingerprint VARCHAR(128) NOT NULL,
    operation_id       UUID NOT NULL,
    status             VARCHAR(30) NOT NULL,
    response_code      INTEGER,
    response_body      JSONB,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (tenant_id, operation_type, idempotency_key),
    UNIQUE (tenant_id, operation_id)
);
```

```sql
-- Example of an atomic "claim" step.
INSERT INTO payment_idempotency (
    tenant_id, operation_type, idempotency_key,
    request_fingerprint, operation_id, status
) VALUES (
    :tenantId, 'CREATE_PAYMENT', :idempotencyKey,
    :fingerprint, :operationId, 'IN_PROGRESS'
)
ON CONFLICT (tenant_id, operation_type, idempotency_key)
DO NOTHING;
```

Branch on the **number of inserted rows**:

- **1 row**: this request claimed the key.
- **0 rows**: the key was already claimed or processed in another transaction. Read the record by tenant+key, check fingerprint, status, and result; do not execute the side effect a second time.

This is an **illustrative skeleton, not a complete algorithm for external payments**. Production must handle uncommitted transactions, lock contention, stale `IN_PROGRESS`, mid-step crashes, and off-DB side effects. PostgreSQL `ON CONFLICT` guarantees row uniqueness per constraint, but **does not guarantee calling an external payment system happens only once** without additional coordination.

### 5.2. Same DB: operation and result can be made atomic

If the **side effect resides entirely within the same transactional database**, everything can run inside a single transaction:

1. Claim the idempotency key/lock the appropriate record.
2. Check fingerprint and state, preventing concurrent execution.
3. Write the payment ledger or reservation business row.
4. Write the replayable result (`SUCCEEDED`, response code/body, or resource ID).
5. Commit everything in **the same transaction**.

When the transaction commits, retries with the same key simply read the result; when the transaction rolls back, both the business write and state record roll back per policy, preventing a record claiming "done" while the business write never occurred.

```mermaid
flowchart TD
    A[POST + key + request fingerprint] --> B{Atomically claim key}
    B -->|New key| C[Execute side effect in DB transaction]
    C --> D[Save result + COMMIT]
    D --> E[Return response]
    B -->|Existing key| F{Fingerprint matches?}
    F -->|No| G[Reject conflict]
    F -->|Yes| H{Status}
    H -->|SUCCEEDED / FAILED_FINAL| I[Replay result]
    H -->|IN_PROGRESS| J[Return pending / retry-later]
```

Do not hold database row locks for a long time while waiting on external providers or network responses: that increases contention and deadlocks. If side effects leave the DB, use an outbox/state machine as shown next.

### 5.3. Side effects in external systems require a dedicated protocol

If the Payment API inserts an `IN_PROGRESS` row and then calls an **external payment provider**:

```text
Step 1: Save intent in DB
Step 2: Call external payment processor
Step 3: Update intent to SUCCEEDED
```

There are three crash-prone points:

- Crash after step 1: intent exists, but unknown whether it was sent to the provider.
- Crash after the provider **charged the card** but before step 3: DB still says `IN_PROGRESS`.
- Timeout from provider in step 2: also uncertain whether the provider committed.

Hence `UNIQUE(idempotency_key)` in the local DB is **not enough** to prevent calling the external processor twice after a restart. You also need:

- A stable **provider-side idempotency key** (which can be derived from the persisted operation ID) if supported by the provider;
- A stateful transactional outbox/worker, so the send request is durably recorded alongside the intent; the worker can re-run while the provider deduplicates by key;
- A transaction lookup API by merchant reference/provider transaction ID and **reconciliation**;
- Handling for still-indeterminate cases (human review, dead-letter queue, compensation per contract).

**Do not claim "exactly once" just because you used a local DB transaction plus HTTP.** Over unreliable networks, applications generally aim for **at-least-once delivery + idempotent effect** or an "effectively-once business outcome" within guaranteed bounds—not a promise that every packet travels only once.

## 6. HTTP contract when requests duplicate or are still running

A safe API must tell callers clearly what to do on retries:

| Case | Possible status | Payload/behavior to document |
|---|---|---|
| First successful payment creation | `201 Created` or `200 OK` | Includes `paymentId` and stable business status. |
| Duplicate key retry after success | May replay original 201/200 response or return 200 resource per contract | No second payment created; same `paymentId`. |
| Request accepted but unfinished | `202 Accepted` + status URL, or `409 Conflict` if processing | Return operation ID/status so caller can poll or retry after wait. |
| Same key with different content | `409 Conflict` / `422 Unprocessable Content` per contract | Do not execute side effect; report conflict without leaking other tenants' data. |
| Validation error before key claim | `400`/`422` | State clearly whether validation outcome is stored for that key. |
| Rate limiting/temporary overload | `429`/`503`, optionally with `Retry-After` | Retry only within limits, preserving key and deadline. |
| Outcome currently unverifiable | May return `UNKNOWN` state via status endpoint | Do not falsely report "payment failed" if server may have charged. |

**There is no single set of status codes mandatory across all payment providers.** Some APIs replay the exact original status/body, while others return an operation resource. Contract documentation must specify what clients can receive and whether retrying is safe.

### 6.1. Status endpoint reduces ambiguity

A useful design:

```http
POST /payments
Idempotency-Key: <stable-key>
Content-Type: application/json

{"orderId":"O-42","amountMinor":500000,"currency":"VND"}
```

If the client times out, instead of resending POST infinitely:

```http
GET /payment-operations/by-key/<stable-key>
Authorization: Bearer <token>
```

Illustrative response:

```json
{
  "operationId": "f4477bcc-9058-4c4f-bcf7-c86f6cdd960f",
  "state": "SUCCEEDED",
  "paymentId": "P-1"
}
```

Verify the caller is authorized to view the corresponding operation. Keys in URLs may leak via access logs/proxy history; production should consider an **opaque operation ID** or a lookup endpoint via path/header/body aligned with security policies. If placing keys in URLs, evaluate secret/log leakage, limit retention, and never treat the key as a bearer credential.

**Absence of an operation on the status endpoint also does not guarantee it was not processed:** the system may not be synchronized yet, retention may have expired, or the lookup upstream may be inconsistent. The contract must define consistency levels and policies for unclear states.

## 7. Concurrent attempts: concurrency and timeout scenarios

Two retries of the same key can arrive **overlapping**:

```mermaid
sequenceDiagram
    participant A as Caller attempt A
    participant B as Caller attempt B
    participant S as Payment service
    participant D as Shared DB
    A->>S: POST key=K
    S->>D: Claim K -> IN_PROGRESS
    Note over S: Slow processing...
    B->>S: POST key=K
    S->>D: Claim K -> conflict
    D-->>S: K exists, fingerprint matches
    S-->>B: 202 Pending / 409 In progress
    S->>D: Finalize K -> SUCCEEDED, P-1
    S-->>A: 201 P-1 (may be lost on network)
    B->>S: GET status of K
    S-->>B: SUCCEEDED, P-1
```

If the server only saves the key **after** calling the provider, both A and B can charge before the key is recorded—dedup happens too late. **Claim must occur before the side effect**, via an atomic mechanism visible across all server replicas.

However, resources must not remain locked indefinitely:

- `IN_PROGRESS` has a lease/heartbeat/processing timeout with clear recovery logic.
- Do not let another worker blindly re-run the external side effect when the lease expires; it must **reconcile first** or rely on provider-side idempotency.
- All replicas must share a sufficiently consistent result store; per-pod in-memory caches are inadequate.
- Retries with the same key and a different fingerprint must be rejected, even while the first request is still running.
- Callers must bound attempts and deadlines, avoiding millisecond-tight polling or amplifying load due to overly short timeouts.


## 8. HTTP client design: `UNKNOWN` outcome is a valid state

A client calling a side-effecting operation must not turn every `IOException` into "payment failed." It can return a strongly typed outcome to the business layer.

```java
public enum PaymentAttemptOutcome {
    CONFIRMED_SUCCESS,   // Upstream confirmed result per contract.
    ACCEPTED_PENDING,    // Upstream accepted, processing not yet finished.
    REJECTED_FINAL,      // Upstream confirmed rejection, no side effect to reconcile.
    UNKNOWN              // Cannot assert whether server processed the request.
}
```

Not every HTTP 4xx is `REJECTED_FINAL`; for instance, `409` may mean "idempotency key is currently processing" and `429` may mean rate limiting. HTTP 5xx can occur **after** recording a side effect, so do not automatically mark business state `FAILED`.

### 8.1. JDK HttpClient: using a stable key, not auto-re-POSTing after timeout

Example illustrating sending **one attempt** via JDK HttpClient. When no response arrives, return `UNKNOWN` and let the orchestration layer query the operation or apply safe retries **only when the server contract permits**.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class PaymentTransport {

    public enum Outcome {
        CONFIRMED_SUCCESS, ACCEPTED_PENDING, REJECTED_FINAL, UNKNOWN
    }

    public record AttemptResult(
            Outcome outcome, Integer status, String body) {}

    private final HttpClient client;

    public PaymentTransport(HttpClient client) {
        this.client = client;
    }

    public AttemptResult postOnce(
            URI endpoint,
            String jsonBody,
            String persistedIdempotencyKey,
            Duration remainingBudget
    ) throws InterruptedException {

        if (remainingBudget.isZero() || remainingBudget.isNegative()) {
            return new AttemptResult(Outcome.UNKNOWN, null, "");
        }

        HttpRequest request = HttpRequest.newBuilder(endpoint)
                .timeout(remainingBudget)
                .header("Content-Type", "application/json")
                .header("Idempotency-Key", persistedIdempotencyKey)
                .POST(HttpRequest.BodyPublishers.ofString(jsonBody))
                .build();

        try {
            HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

            int code = response.statusCode();
            if (code == 200 || code == 201) {
                return new AttemptResult(
                        Outcome.CONFIRMED_SUCCESS, code, response.body());
            }
            if (code == 202) {
                return new AttemptResult(
                        Outcome.ACCEPTED_PENDING, code, response.body());
            }
            if (code == 400 || code == 422) {
                // Only final if the payment API specifies this.
                return new AttemptResult(
                        Outcome.REJECTED_FINAL, code, response.body());
            }

            // 409 may be processing; 429/5xx may be ambiguous.
            return new AttemptResult(
                    Outcome.UNKNOWN, code, response.body());
        } catch (IOException error) {
            // Body write error, reset, timeout, or lost response:
            // server may have processed it. Do not POST-retry here.
            return new AttemptResult(Outcome.UNKNOWN, null, "");
        }
    }
}
```

**Additions needed for a real implementation:**

- `persistedIdempotencyKey` must come from an operation record durably saved before calling, **never generated randomly inside `postOnce()`**.
- `remainingBudget` must be recomputed from the operation's deadline and capped by local limits. Never grant the full budget anew on each call.
- `response.body()` here only illustrates small JSON. For large/untrusted error responses, **limit byte counts** and do not log raw bodies, which may contain secrets/PII.
- Rules for 200/201/202/400/422 must be verified against the **actual payment API**; some APIs use 200 for `PENDING`, or a content error does not prove rollback occurred.
- `InterruptedException` is propagated so the caller stops the operation/cancellation; do not swallow interrupts and retry.
- For `IOException`, preserve the exception/cause in redacted metadata/traces rather than turning it into business `FAILED`. The example returns a concise `UNKNOWN` to illustrate the interface.
- The JDK client/transport, proxies, or lower layers may have recovery/retransmission logic in certain situations. **Count requests actually received by the server** to determine real attempt counts instead of counting only `postOnce()`.

### 8.2. Spring RestClient: preserving the nature of HTTP errors and transport errors

`RestClient.retrieve()` normally throws `RestClientResponseException` on 4xx/5xx statuses, while I/O errors are typically wrapped in `ResourceAccessException`. Do not catch broadly and equate all exceptions with "server did not pay."

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

public final class PaymentGateway {

    public record PaymentRequest(
            String orderId, long amountMinor, String currency) {}

    public record PaymentReceipt(String paymentId, String state) {}

    private final RestClient client;

    public PaymentGateway(RestClient client) {
        this.client = client;
    }

    public PaymentReceipt sendWithKnownKey(
            PaymentRequest request, String stableKey) {

        try {
            return client.post()
                    .uri("/payments")
                    .header("Idempotency-Key", stableKey)
                    .contentType(MediaType.APPLICATION_JSON)
                    .body(request)
                    .retrieve()
                    .body(PaymentReceipt.class);
        } catch (RestClientResponseException responseError) {
            // HTTP status is present. Classify per dedicated contract.
            throw new PaymentOutcomeUncertainException(
                    "Payment response status: "
                    + responseError.getStatusCode().value(),
                    responseError);
        } catch (ResourceAccessException transportError) {
            // Complete response not seen: may have committed.
            throw new PaymentOutcomeUncertainException(
                    "Payment transport outcome unknown", transportError);
        }
    }

    public static final class PaymentOutcomeUncertainException
            extends RuntimeException {
        PaymentOutcomeUncertainException(
                String message, Throwable cause) {
            super(message, cause);
        }
    }
}
```

Here HTTP errors are propagated up so the business layer **classifies them explicitly**; this does not mean all HTTP 4xx errors have unknown outcomes. In practice, use distinct exceptions/outcomes for `REJECTED_FINAL`, `IN_PROGRESS`, and `UNKNOWN`. Side-effecting code must not be wrapped in a generic `@Retryable` without an idempotency contract.

When using Spring Boot, build `RestClient` from the injected `RestClient.Builder`, attaching appropriate request factory, pool, and connect/read timeouts. Share the client per upstream and manage shutdown; **do not create a new transport per retry**. Do not set a static global access token if tokens vary by tenant; apply auth headers per request.

### 8.3. With WebClient, resubscribing can resend the POST

In Reactor, `retryWhen` can resubscribe to the source publisher, causing WebClient to execute **another HTTP exchange**.

```java
// Dangerous if the server does not support idempotency.
Mono<PaymentReceipt> unsafe = webClient.post()
        .uri("/payments")
        .bodyValue(request)
        .retrieve()
        .bodyToMono(PaymentReceipt.class)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(200)));
```

The snippet above illustrates an **anti-pattern**; running it is discouraged. For side-effecting POSTs, the safe default is a single attempt, using `timeout`/cancellation to release client-side work when the deadline expires, and moving the operation to **UNKNOWN** for status lookup. If the contract supports an idempotency key, you can create an allowlisted retry policy with the same key, overall deadline, and backoff.

**Cancellation in Reactor is not rollback:** `timeout` may cancel the upstream subscription while the server is still processing. An `onErrorResume(TimeoutException.class, e -> Mono.empty())` can mask an unknown outcome as "no payment occurred," causing severe business bugs.

## 9. Safe retry is a budgeted and conditional decision

Even when upstream guarantees idempotency, retries must be bounded in count and duration. An operation with a **2-second** overall deadline must not run three 2-second attempts plus backoff.

```mermaid
flowchart TD
    A[Operation ID + durable key] --> B[HTTP attempt]
    B --> C{Clear outcome received?}
    C -->|Success| D[SUCCEEDED]
    C -->|Final rejection| E[FAILED_FINAL]
    C -->|Pending/ambiguous| F{Status lookup available?}
    F -->|Yes| G[Query operation]
    G --> H{Status confirmed?}
    H -->|Yes| I[Return true state]
    H -->|No| J{Retry safe per contract and budget remains?}
    F -->|No| J
    J -->|No| K[UNKNOWN + reconciliation]
    J -->|Yes| L[Retry same key, same fingerprint]
    L --> B
```

A policy should satisfy all conditions:

1. **Server guarantees idempotency by key/operation ID**, or the request is confirmed safe to replay. Otherwise, prefer status query/reconciliation over retry.
2. **Request body is replayable** (immutable file, recreatable small JSON, not a single-read input stream).
3. **Errors are classified**: e.g., 429/503, specific transport errors, or pending states where the server directs retrying; do not retry all exceptions.
4. **Finite `maxAttempts`**, including the initial call; be aware of other retry layers.
5. **Same key and same fingerprint** across every attempt; never alter amount/beneficiary on retry.
6. **Deadline remains** sufficient for backoff and a useful attempt; otherwise stop.
7. **`Retry-After`** is parsed per contract if present; never wait past remaining deadline.
8. **Limit concurrent retries and use backoff jitter** to avoid retry storms when upstream is overloaded.
9. **On caller cancel**, cancel client-side work via transport; never spawn detached subscriptions/threads that keep POSTing.

### 9.1. Timeline comparing right and wrong retries

Suppose overall deadline is 1,200 ms, reserve 100 ms, per-attempt cap 400 ms.

| Timestamp | State | Decision |
|---|---|---|
| `t=0` | Send POST key K, operation O-42 | Only one intent. |
| `t=300 ms` | Transport timeout after server committed | Mark `UNKNOWN`, do not create new key. |
| `t=350 ms` | Call status API by operation O-42 | If `SUCCEEDED`, finish without retrying. |
| `t=520 ms` | Status returns `IN_PROGRESS` | Per contract, may continue bounded polling. |
| `t=850 ms` | 350 ms left before deadline, 100 ms reserve | Issue another call only if useful time suffices. |
| `t=1,100 ms` | Only reserve remains | Send no new retry; move state to reconciliation. |

If the server has no status API, resending the **same key** is only safe when upstream enforces the key correctly. If neither idempotency nor status lookup exists, for sensitive side effects the solution may be **never auto-retry** and perform reconciliation/manual handling per business process.

### 9.2. Do not multiply attempts across layers

There can be multiple retry layers invisible from the gateway:

```text
Order Service (Resilience4j / Spring Retry)
    -> Spring RestClient / Feign
    -> Apache / OkHttp / JDK HTTP client internals
    -> Service mesh / gateway / reverse proxy
    -> Payment API
```

If layer A retries 3 times and layer B also allows 3 attempts, upstream can receive **up to 9 attempts** for a single call at layer A, not counting other hops. Some proxies only retry methods considered safe by default, yet you must never guess deployment policies.

Choose **one place to own business retries**, disable or explicitly configure transport/proxy retries that could affect POST, and verify total HTTP requests actually received via integration tests. From a financial standpoint, even if the server deduplicates, 9 requests still generate load and can hold locks/threads.

## 10. Operation ID, idempotency key, and durable state

A practical architecture has two IDs:

- **Business operation ID**: `paymentIntentId`, owned by the system, used for long-term lookup/reconciliation.
- **Idempotency key**: the key of an HTTP operation per upstream contract, reused across attempts within the retention window.

They may share the same value if design/cross-system policy allows, but their roles must be clear. If one operation calls multiple partners, each upstream can have **its own key** derived/stored in relation to the operation ID.

```text
payment_intent
  intent_id
  merchant_id
  order_id
  amount_minor
  currency
  upstream_idempotency_key
  state: NEW | SUBMITTING | UNKNOWN | SUCCEEDED | FAILED_FINAL
  provider_payment_id
  last_attempt_at
  last_observed_status
  next_reconciliation_at
```

**An important rule:** When the application restarts, a durable intent record lets it retrieve the same key. If the key only lives in request-handler memory, a process restart loses duplicate protection and a subsequent retry job might generate a new key.

### 10.1. Transactional outbox and worker

When processing payments or calling external gateways, an outbox can be used:

```mermaid
flowchart LR
    A[HTTP order request] --> B[DB transaction]
    B --> C[Save payment intent]
    B --> D[Save outbox event]
    D --> E[Worker picks up event]
    E --> F[Payment provider with stable key]
    F --> G[Status/reconciliation]
    G --> H[Finalize intent]
```

A single transaction writes **intent + outbox event** together. A worker reads the event, calls the provider, and updates status; if the worker crashes, the event is reprocessed. Therefore **worker delivery can be at-least-once**, and **provider idempotency/reconciliation** prevents duplicate charges.

Do not equate "outbox guarantees the event is not lost inside a local transaction" with "the provider receives strictly one HTTP request." The outbox guarantees durable task dispatch, while cross-system effects require an independent dedup protocol.

### 10.2. Recovering stuck `IN_PROGRESS` records

Do not let `IN_PROGRESS` linger forever. You can use bounded leases and a reaper/reconciliation worker, ensuring:

- When a lease expires, **never assume the side effect did not occur**;
- Look up the provider payment via provider reference/merchant operation ID/idempotency key if the API supports it;
- If the provider confirms success, finalize the record **without charging again**;
- If confirmed final failure, update to `FAILED_FINAL`;
- If still unknown, keep `UNKNOWN`, schedule further lookup, and alert if thresholds are exceeded;
- Only retry creation when the idempotency contract is still valid and policy permits.

For financial transactions, end-of-day/settlement reconciliation may also be required per organizational procedures.

## 11. Timeouts and cancellation do not erase side effects that already happened

Whether using blocking JDK, RestClient, Feign, or WebClient, client-side mechanisms like:

- `connectTimeout` and `read/responseTimeout`;
- End-to-end deadlines;
- `CompletableFuture.cancel(true)`;
- `Subscription.cancel()` or Reactor `timeout`;

...only control **waiting/sending/reading on the client side**, not transaction rollbacks on the payment server. Across multiple hops, sending a TCP RST or HTTP/2 stream reset can happen **after** the server commits.

Therefore, when the caller cancels:

1. Stop **new attempts** and background retries associated with the request.
2. Release connection/response streams per actual client semantics; cancellation does not mean the socket closes immediately in every transport.
3. Record the intent and `UNKNOWN` state if the request may have reached upstream.
4. Hand off verification to a durable job/reconciliation if the business needs the result even after the user leaves the page.
5. Once the true state is known, expose it via GET status, webhook/event, or an appropriate notification mechanism.

**Do not run business-critical reconciliation as a fire-and-forget `subscribe()` inside a WebFlux handler.** When the client disconnects, the request subscription may be cancelled, and non-durable jobs are lost on process restarts. Use queues/outboxes, DB-persisted state, and managed workers.

## 12. Security and authorization boundaries with idempotency

Idempotency records are not merely an optimization. They can store payment outcomes, orders, and sensitive metadata, so they must be protected:

- **Scope keys by tenant/merchant and operation type.** Never let tenant B guess A's key and read `paymentId` or old responses.
- **Authorize before replaying** results from a dedup record; possessing a key does not grant access.
- **Fingerprints do not replace auth.** A payload hash does not verify the caller owns the operation.
- **Keys must be hard to guess and have sufficient length/entropy** per contract; bound header length to prevent abuse.
- **Do not log tokens**, private data, or full bodies/headers; hashed/truncated keys may be logged after security review.
- **Rate limits and quotas** on duplicate-key/polling requests; prevent attackers from holding too many `IN_PROGRESS` rows.
- **Status query paths** must not disclose another tenant's operations; specifically avoid placing sensitive raw keys in URLs if access logs are unredacted.
- **Retention** and deletion must meet compliance requirements without losing reconciliation/anti-duplication coverage inside the needed window.

If an idempotency key is supplied by the client, treat it as security-relevant metadata; validate structure, size, comparison rules, and logging.

## 13. Observability: separating HTTP attempts from business operations

A system can record "1 client action, 3 HTTP attempts, 1 payment" and still be successful. Counting only HTTP 201s can misrepresent side effects.

| Metric | Meaning |
|---|---|
| `business_operation_id` in traces/logs | Groups multiple HTTP attempts under one intent. |
| `idempotency_outcome`: NEW / REPLAY / IN_PROGRESS / CONFLICT | Shows whether server deduplicated and whether key-reuse issues exist. |
| `attempt_number` and `retry_reason` | Tracks retries due to timeout, 429/503, or socket reset. |
| `unknown_outcome_count` | How many operations currently have undetermined client outcomes. |
| `reconciliation_lag` and `reconciliation_success_rate` | Measures time to resolve UNKNOWN into confirmed state. |
| `duplicate_business_effect_count` | Most critical metric: whether any side effect was duplicated. |
| `http_status`, transport cause, connect/read timeout | Distinguishes HTTP responses from I/O errors. |
| `pool_pending`, `leased`, and remaining deadline | Detects connection wait failures driving up retries. |
| `payment_provider_reference` in controlled logs | Aids reconciling transactions with the provider. |

Metric labels should have low cardinality, e.g., upstream name, operation type, result category, HTTP status. **Do not attach every idempotency key or operation ID as a metric label**; these IDs belong in traces/logs with proper access control, retention, and redaction.

### 13.1. How to analyze a real incident

An incident might appear as: a user clicked "Pay" once, yet two charges occurred. Root-cause investigation steps:

1. Identify all business operations linked to `orderId` and their timestamps.
2. Correlate all HTTP attempts via trace/correlation ID and idempotency key.
3. Check whether the key **changed between attempts**, or two concurrent requests bypassed a missing unique constraint.
4. Check whether the payment provider supports idempotency and whether the key was forwarded to the provider.
5. Identify which hop dropped the 201 response and whether a proxy/client automatically retried POST.
6. Check whether storage records/transactions saved the outcome **before** returning the response.
7. Remediate the duplicate transaction via controlled business procedures; do not auto-refund/charge during investigation while state is uncertain.
8. Add regression tests: post-commit timeout, concurrent duplicate requests, and process restart.

**Do not merely increase read timeout to "fix duplicates."** Longer timeouts may reduce frequency but cannot eliminate dropped responses or future retries.

## 14. Fault-injection testing: server commits and returns no response

The most important test for this lesson must prove two **independent** things:

1. After a timeout/lost response, **the same idempotency key does not create a second side effect**.
2. The client **does not definitively report failure** merely because it received no response.

### 14.1. End-to-end test scenario

Use WireMock, MockWebServer, a socket-controlling HTTP test server, or a fault-injecting test proxy. For the payment problem, the server stub or real server app (against a test DB) executes this sequence:

```text
1. Client creates intent O-42 and stores idempotency key K in DB.
2. Client POST /payments, header K.
3. Server claims K and writes payment P-1 to test DB -> COMMIT.
4. After commit, test server closes connection / sends no HTTP response.
5. Client gets timeout or IOException -> UNKNOWN state.
6. Client queries status K or resends POST K per server contract.
7. Server returns saved result P-1, does not create P-2.
8. Assert business payment rows = 1, provider charge calls = 1
   (when provider idempotency is properly simulated).
```

**Technical note:** If a mock HTTP server "commits" merely by incrementing an in-memory counter, you have not proven unique constraints or restart recovery. Use a real DB in integration tests or Testcontainers when atomicity must be proven. For external providers, a fake provider must also simulate key-based deduplication, not just count raw requests.

### 14.2. Concurrency test with the same key

Send two concurrent requests:

```text
A: POST K, amount=500000, order=O-42
B: POST K, amount=500000, order=O-42
```

Assert:

- Only **one** operation record exists for key K within the tenant.
- Only **one** payment business effect occurs.
- The second response is a `SUCCEEDED` replay or `IN_PROGRESS` status per contract, not a new payment.
- If B uses **amount=800000** with the same key, the server returns a fingerprint conflict error and **does not alter the existing payment**.
- After restarting one or more server instances, querying the key still recognizes the stored operation.
- If the key is sent from a different tenant, no payment outcome/details are leaked.

Testing `synchronized` on a single instance does not prove multi-instance deduplication. Run two replicas sharing a test database and send concurrent requests, paying attention to transaction isolation, unique constraints, and lock contention.

### 14.3. Comprehensive test matrix

| Scenario | Outcome to guarantee |
|---|---|
| Normal 201 response | Client sees `SUCCEEDED` and payment is created once. |
| Server commits then response cut | Client `UNKNOWN`; lookup/retry same key yields only one payment. |
| Timeout before sending request | No new payment created for this attempt; if operation was tried earlier, still must check. |
| HTTP 504 from gateway after backend commit | Do not treat 504 as rollback; reconciliation finds the payment. |
| Two concurrent requests with same key | Unique constraint/atomic claim prevents dual execution. |
| Same key with different amount/currency | Fingerprint conflict; do not modify claimed operation. |
| Caller generates new key per retry | Test must **detect duplicate**; keep as a negative test. |
| Provider commits then service crashes before updating DB | Worker recovers and queries provider/dedup; does not charge again. |
| Retry worker after process restart | Reuses durably persisted key. |
| Key past retention | Do not auto-retry an old side effect; use business operation reference to reconcile. |
| HTTP 429/503 with `Retry-After` longer than deadline | Stop retrying and persist appropriate state. |
| HTTP library + application retries both enabled | Count actual received attempts, detect stacked retries. |
| Caller cancels mid-HTTP POST | Cancel local work cleanly; reconciliation job remains durable. |
| TLS truststore or hostname error | Do not retry blindly and do not disable TLS verification. |
| Single-read upload body | Do not replay an already-consumed InputStream. |
| Huge error body/truncated stream | Do not buffer unbounded body on heap; clean up resources. |

### 14.4. Tests must assert business effect, not just HTTP status

A test saying "client retried and eventually received 201" **is not enough**. The server might have created two payments and simply returned the second call's response. You must assert DB ledger/charge count/resource uniqueness.

Similarly, a test saying "client timed out after 300 ms" does not prove the timeout happened **after commit**. You need synchronization in the test: backend writes the record, signals COMMITTED to the test harness, and only then does the harness deliberately drop the response.

For real-socket fault injection, avoid fragile timing like `Thread.sleep(300)` hoping for the right ordering; use latches/barriers/fake transports/controlled proxies to guarantee commit happens before disconnect.

## 15. Hands-on lab: Payment Gateway safe against post-commit timeouts

**Problem statement:** A Checkout Service calls a Payment API to create transactions. The client HTTP SLO is 2 seconds. The Payment API can commit successfully and then lose the response. Multiple instances run in parallel; the service uses PostgreSQL and has an external payment provider supporting idempotency keys and a transaction lookup API.

Requirements to design:

1. **Operation lifecycle** with `NEW`, `IN_PROGRESS`, `SUCCEEDED`, `FAILED_FINAL`, `UNKNOWN`, persisted durably alongside order ID, amount/currency, stable key, and provider reference.
2. **REST contract** `POST /payments` accepting `Idempotency-Key`, returning the prior result on duplicate matching fingerprint; returning an error when key matches with a different body; providing a status endpoint by operation ID.
3. **Storage schema** unique on tenant + operation type + key; atomic claim before side effect without check-then-insert; defined transaction boundaries.
4. **External provider** receives one stable idempotency key across all attempts/worker restarts; if the provider does not support keys, describe the reconciliation workflow and the limits of duplicate protection.
5. **HTTP client** using JDK HttpClient, Spring RestClient, or WebClient, with connect/response timeouts and a 2-second overall deadline. Do not generate UUIDs inside retry functions; do not reset the deadline across attempts.
6. **Retry policy** with `maxAttempts`, backoff+jitter, 429/503 and transport error classification, `Retry-After` compliance, stopping on deadline expiry. On ambiguous outcomes, prefer status queries and reconciliation.
7. **Recovery worker** processing `UNKNOWN` or expired `IN_PROGRESS` records by querying the provider before issuing any new command; ensure restarts do not lose keys.
8. **Testing**: commit then drop response, two concurrent POSTs with same key, fingerprint mismatch, provider commits then worker crashes, expired key retention, and backend HTTP 504.
9. **Observability**: operations vs. attempts vs. charges, dedup replays, unknown backlog, reconciliation latency, p95/p99, and no secret leaks.

**Pass criteria:** Even if the client times out after server commit or a retry job re-runs, **one business intent creates only one payment** in scenarios where server/provider support idempotency. Never treat UNKNOWN as FAILED. When the outcome cannot be determined, the system records the state and reconciles instead of creating another intent.

## 16. Mistakes that easily cause business duplication

- **"Timeout means the request never reached the server."** Wrong: the server may have committed and only the response was lost.
- **"HTTP 500/504 guarantees backend rollback."** Wrong: intermediate hops or external side effects may have executed.
- **"POST with an Idempotency-Key header is safe."** Wrong: the server must enforce the key atomically and with proper scoping.
- **"Identical JSON means identical payment intent."** Wrong: two independent operations can have identical bodies.
- **"A new UUID per retry avoids conflicts."** Wrong: it disables deduplication and creates multiple intents.
- **"`existsByKey()` then `save()` is enough against races."** Wrong: two replicas can both see it as absent.
- **"Saving the idempotency record after charging is enough."** Wrong: if a crash/timeout occurs before saving, retries can charge again.
- **"A local DB unique constraint guarantees calling an external provider once."** Wrong: a gap remains between provider commit and local DB update.
- **"Having an outbox means external HTTP is exactly once."** Wrong: delivery can repeat; provider-side dedup/reconciliation is still needed.
- **"Key retained for 24 hours means retrying days later is safe."** Wrong: past retention, the server may treat the key as new.
- **"Seeing 202/409 means no side effect."** Wrong: it may be in progress; read the status contract carefully.
- **"Increasing read timeout will completely eliminate duplicates."** Wrong: network errors and lost responses still occur.
- **"Retrying at multiple layers improves reliability."** Wrong: multiplies attempts, causes overload, and increases duplicate risk.
- **"Cancelling POST means the server stopped."** Wrong: cancellation is a client-side signal, not a server rollback.
- **"Asserting HTTP 201 in retry tests is enough."** Wrong: you must assert business effect count equals one and test lost-response behavior.

## 17. Summary and self-check questions

An HTTP retry may repeat a network request, but it must never duplicate a **business intent**. When a client times out after the server has processed the request, the outcome is **unknown** until proven otherwise. For side-effecting operations, the safe approach is:

1. Generate the operation ID and idempotency key **once**, and persist them durably.
2. Server **atomically claims the key** before side effects, verifies the fingerprint, and replays results on duplicates.
3. If effects reach external providers, propagate idempotent keys across systems or build **reconciliation**.
4. Enforce a retry budget, overall deadline, backoff, cancellation handling, and count all actual attempts.
5. Test with a **commit first, response lost later** scenario while verifying only one business effect occurs.

**Self-check:** Why does a socket timeout not allow concluding the server has not recorded a payment? If two POSTs with the same key arrive at two replicas in the same millisecond, which step must be atomic? Why is a unique key in a local database insufficient when an external payment provider is involved? When a key passes retention and the outcome is still UNKNOWN, should you retry? What must a test assert besides HTTP status to prove no duplicate transaction was created?
