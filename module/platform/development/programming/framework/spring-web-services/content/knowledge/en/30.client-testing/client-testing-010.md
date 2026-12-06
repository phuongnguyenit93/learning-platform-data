# Testing Retry Logic and Preventing Duplicate Business Side Effects

## 1. Why Does a SOAP Client Need Controlled Retries?

In enterprise SOAP integration, a request can reach the server and complete its business work while the client still fails to receive a response. For example, `CreateShipment` writes a shipment to the database, the server sends the SOAP response, and the connection resets before the response reaches the client. The client observes a timeout and does not know whether the command committed.

If the client resends the request as a brand-new command, the system can create **two shipments**, send two emails, charge a card twice, or issue two documents. Retrying only addresses communication errors; it does not by itself guarantee that the business effect happens only once.

The **SPRING_WEB_SERVICES** module teaches **contract-first** SOAP service development: designing XSD/WSDL, JAXB/OXM, building endpoints and SOAP clients, handling SOAP Faults, interceptors, XML security, WS-Security, certificates, and testing enterprise interoperability. This lesson belongs to the **Client Testing** chapter, focusing on how to design and test retries so a SOAP client recovers from transient errors without duplicating side effects.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish transport-layer retries from retrying a business operation.
2. Recognize the **unknown outcome** state when a timeout happens after the server may have committed.
3. Classify retryable vs. non-retryable errors from HTTP statuses, SOAP Faults, and exceptions.
4. Design a stable idempotency key for a business intent.
5. Protect the server using unique constraints, transactions, and storing processed request results.
6. Handle the same key with a different payload, concurrent retries, and duplicates arriving from multiple client instances.
7. Apply exponential backoff, jitter, retry budgets, and deadlines.
8. Test with a real SOAP endpoint/client or a test transport capable of simulating timeouts, resets, and duplicates.
9. Distinguish idempotency, deduplication, exactly-once delivery, and at-least-once delivery.
10. Build observability to track retries, duplicate requests, and uncertain outcomes.

## 2. A SOAP Request Can Succeed Even When the Client Reports an Error

Suppose the client sends:

~~~text
CreateShipment(requestId=REQ-1042, account=ACCT-A, order=ORD-55)
~~~

The server performs:

1. Receives the SOAP Envelope.
2. Authenticates HTTP/TLS/WS-Security.
3. Validates XSD and caller permissions.
4. Inserts the shipment record in a transaction.
5. Commits the transaction.
6. Serializes the SOAP response.
7. Sends the response over HTTP.

If the network drops at step 6 or 7, the client may receive `SocketTimeoutException`, a connection reset, or a response-read error. Yet the database already committed at step 5.

~~~mermaid
sequenceDiagram
    participant C as SOAP Client
    participant S as SOAP Service
    participant DB as Database
    C->>S: CreateShipment(requestId=REQ-1042)
    S->>DB: INSERT shipment
    DB-->>S: COMMIT
    S--xC: Response lost / timeout
    Note over C: Client does not know whether the request committed
    C->>S: Retry CreateShipment(requestId=REQ-1042)
    S->>DB: Lookup idempotency key
    DB-->>S: Existing result
    S-->>C: Return original outcome
~~~

This is why **server-side idempotency** must be designed before enabling retries on side-effecting operations.

### 2.1. Unknown Outcome Differs from Failure

| Client-Side Outcome | What May Have Happened on Server | How to Handle |
| --- | --- | --- |
| DNS lookup failed before connecting | Request generally never reached endpoint | May retry if error is transient |
| TCP connect timeout | Unclear whether request was sent depending on transport/proxy | Classify by phase; for commands, keep the same idempotency key |
| Timeout while writing request | Server may have received part or all of it | Uncertain outcome |
| Timeout while reading response | Server may have already committed | Uncertain outcome; do not generate a new key |
| SOAP Sender/Client Fault | Invalid request or unauthorized caller | Generally do not retry |
| SOAP Receiver/Server Fault | Server error; could be before or after side effect | Retry only per fault contract and idempotency |
| HTTP 503 | Service temporarily unavailable, though an intermediary may have partially processed it | Bounded retry with the same key |
| HTTP 401/403 | Authentication/authorization failure | Do not retry as a network error |
| HTTP 413 | Payload too large | Do not retry the same payload |

**A timeout does not prove the server did nothing.** A safe client must treat a post-send timeout as an unknown outcome until it queries status or retries with the same idempotency key against a deduplication-capable server.

## 3. Retry, Idempotency, and Deduplication Are Three Distinct Concepts

- **Retry**: resending an execution attempt because the client has not received the expected result.
- **Idempotency**: repeating the same intent does not change the business outcome after the first execution.
- **Deduplication**: detecting and handling a request that was already received/processed to avoid executing side effects again.

HTTP `PUT` is conventionally idempotent per HTTP semantics, whereas SOAP operations are described by WSDL operations and custom business contracts. Operation names like `Get...`, `Create...`, or `SOAPAction` **do not automatically dictate** retry semantics.

### 3.1. Idempotent Does Not Mean Byte-for-Byte Identical Responses

A status lookup request might return `PENDING` on the first call and `SHIPPED` later because business state progressed. The operation still causes no side effects from being invoked multiple times.

For a shipment-creation command, retrying with the same idempotency key can return the same `shipmentId` and stored outcome, even if the HTTP timestamp or current exchange's correlation ID differs.

### 3.2. Exactly-Once Is Usually Too Strong a Claim

Networks can drop messages or responses, clients can crash, servers can restart, and brokers can redeliver. Real systems typically combine:

- **At-least-once attempts**: requests may be sent multiple times.
- **Idempotency/deduplication**: the server ensures one business intent produces one defined effect.
- **Atomic persistence**: business outcomes and idempotency records commit consistently.
- **Recovery/status queries**: clients have a way to determine outcomes when responses are lost.

Saying "exactly once" without specifying the boundary, storage, transactions, and external side effects invites misunderstanding. The practical goal is **one controlled business effect within a protected boundary**, not a single physical network transmission.

## 4. Classifying SOAP Operations by Retry Semantics

Before configuring retries, inventory every operation:

| Operation | Side Effect | Default Retry | Safety Condition |
| --- | --- | --- | --- |
| `GetShipmentStatus` | None if pure read | Bounded | Stable query, no hidden side effects |
| `ListShipmentHistory` | None if pure read | Bounded | Clear pagination/cursor semantics |
| `CreateShipment` | Creates record/reservation | Never blind retry | Idempotency key and server-side dedupe |
| `CancelShipment` | Transitions state | Conditional | Stable key, guarded state transitions |
| `ChargePayment` | Debits/records payment | Absolutely never blind retry | Provider idempotency/reference and reconciliation |
| `SendNotification` | Sends email/SMS | Can send duplicates | Outbox/deduplication at notification boundary |
| `UploadDocument` | Stores file/metadata | Conditional | Document key, checksum, storage idempotency |
| `ApproveAdjustment` | Decision/approval | Never blind retry | Unique decision ID, approver/state checks |

### 4.1. Even Read-Only Operations Can Have Side Effects

A `Get...` operation might still:

- Write an audit event.
- Update `lastAccessedAt`.
- Generate a per-read billing record.
- Send a notification or trigger a workflow.
- Consume a one-time token.

Therefore classify by **actual side effects**, not just operation names.

### 4.2. Never Retry Validation or Authentication Failures

The following errors are usually deterministic:

- SOAP Sender/Client Fault from invalid XSD or business input.
- HTTP 400/401/403/404/413.
- Invalid WS-Security signature, UsernameToken, timestamp, or certificate.
- Denied permission.
- Reused idempotency key with a different payload.
- Business state conflict such as canceling an already-delivered shipment.

Continuous retries cannot turn an invalid request into a valid one; they only amplify load and hurt operability.

## 5. What Is an Idempotency Key?

An **idempotency key** is a stable identifier for a single business intent. The client generates the key when initiating the command and keeps that exact key across every retry of that command.

Example:

~~~xml
<sh:CreateShipmentRequest
    xmlns:sh="urn:example:shipment:v1">
  <sh:requestId>01JCR9QW9P0M6M6K2YFQ5GJ7NX</sh:requestId>
  <sh:accountId>ACCT-A</sh:accountId>
  <sh:orderReference>ORD-55</sh:orderReference>
  <sh:destinationCode>HCM-01</sh:destinationCode>
</sh:CreateShipmentRequest>
~~~

`requestId` in this example serves as the idempotency key under an assumed contract. Not every `requestId` field inherently carries those semantics; WSDL/XSD and API documentation must define it explicitly.

### 5.1. Keys Must Be Generated on the Client per Business Intent

Suppose a client receives a command for order `ORD-55`:

- When first initiating shipment creation, the client generates key `K-123`.
- The first attempt times out.
- Client retry still sends `K-123`.
- If the user clicks retry in the UI for that same intent, it still uses `K-123`.
- If the user genuinely requests a second independent shipment, a new key is generated.

Never generate a new UUID inside each retry method call; doing so makes the server treat every retry as a separate command.

### 5.2. Correlation IDs Do Not Replace Idempotency Keys

| Identifier | Purpose | Preserved Across Retries? |
| --- | --- | --- |
| Idempotency key | Deduplicate business command | **Yes** |
| Correlation ID | Link logs/traces of a business flow | Usually yes |
| Attempt ID | Identify a specific transmission attempt | No, new per attempt |
| SOAP Message ID | Identify a SOAP message per WS-Addressing if used | May differ per attempt |
| Order reference | Partner business reference | Per contract |
| Trace/span ID | Observability | Span is usually new per attempt; trace may span the flow |

Some systems set correlation ID equal to idempotency key, which is an explicit contract/design choice rather than an automatic default. When tracking individual attempts, you still need an attempt ID or span ID.

## 6. Choosing the Uniqueness Scope for Idempotency Keys

The server must know the scope within which a key is unique. A key can be scoped by:

~~~text
(tenant_id, authenticated_partner_id, operation_name, idempotency_key)
~~~

For instance, `K-123` for `partner-a/CreateShipment` is distinct from `K-123` for `partner-b/CreateShipment` if policy permits.

Do not use a global idempotency key alone when multiple tenants might pick the same value. Nor should you trust a self-declared `partnerId` in the SOAP Body without mapping it to a verified principal.

### 6.1. Keys Need Appropriate Unpredictability

Use random UUIDs, UUIDv7/ULIDs, or sufficiently high-entropy tokens per internal standards. Avoid global auto-incrementing integers if keys could be guessed to probe another caller's request status.

A key is not a bearer credential. Every lookup or replay must still enforce authorization by principal, tenant, and operation.

### 6.2. Length and XSD Validation

The contract may enforce:

- `minLength`/`maxLength`.
- Allowed character patterns if genuinely needed.
- Mandatory `requestId` for side-effecting commands.
- Rules disallowing key reuse within the retention window.

Prevent oversized keys from inflating index/database costs. Enforce limits in the service layer too, since client-side validation can be bypassed.

## 7. Payload Fingerprinting: Same Key with a Different Command Must Be Rejected

The server should store a fingerprint/hash of **all business-significant command fields** alongside the idempotency key.

For example:

\[
fingerprint = SHA256(canonicalBusinessPayload)
\]

`canonicalBusinessPayload` should be a canonical representation built by the server from validated DTOs—never hash raw SOAP XML arbitrarily, because namespace prefixes, whitespace, timestamps, or WS-Security headers can vary without changing business meaning.

With key `K-123`:

- First payload: account A, order ORD-55, destination HCM-01.
- Retry: identical values → return stored outcome.
- Different request reusing `K-123` with destination HN-02 → **idempotency conflict**; never execute a second command.

### 7.1. Why Not Simply Compare Request XML Strings?

SOAP messages can legitimately differ in:

- Namespace prefixes with equivalent QNames.
- Element formatting/whitespace.
- Timestamp/security headers.
- WS-Addressing `MessageID`.
- Correlation/attempt metadata.

Canonicalize parsed business fields, normalize per contract, and serialize deterministically. For sensitive data, store a keyed HMAC instead of a plain hash when payloads have low entropy and could be guessed.

### 7.2. Do Not Blindly Fingerprint Secrets

Exclude UsernameToken passwords, certificate private material, `Authorization` headers, or secret fields from the business fingerprint. The fingerprint should cover the fields that determine the business effect.

## 8. Storing Idempotency Records Atomically with Business Results

Illustrative schema:

~~~sql
CREATE TABLE idempotency_record (
    tenant_id          VARCHAR(64) NOT NULL,
    partner_id         VARCHAR(128) NOT NULL,
    operation_name     VARCHAR(128) NOT NULL,
    idempotency_key    VARCHAR(128) NOT NULL,
    payload_hash       CHAR(64) NOT NULL,
    state              VARCHAR(24) NOT NULL,
    resource_id        VARCHAR(128),
    response_payload   TEXT,
    created_at         TIMESTAMP NOT NULL,
    completed_at       TIMESTAMP,
    expires_at         TIMESTAMP,
    PRIMARY KEY (
      tenant_id, partner_id, operation_name, idempotency_key
    )
);
~~~

This is illustrative DDL; timestamp types, indexes, collations, and lengths must be adapted to your actual database. `response_payload` can be replaced by a business result reference or a safe response snapshot. Never store raw SOAP envelopes containing tokens or passwords.

### 8.1. Simple Transaction Flow

~~~mermaid
flowchart TD
    A[Receive command] --> B[Authenticate + authorize]
    B --> C[Validate command + compute fingerprint]
    C --> D[Insert idempotency key]
    D --> E{Unique key acquired?}
    E -->|No, existing same hash| F[Return stored outcome]
    E -->|No, different hash| G[Idempotency conflict]
    E -->|Yes| H[Execute business operation]
    H --> I[Store resource/result]
    I --> J[Mark record COMPLETED]
    J --> K[Commit transaction]
    K --> L[Return SOAP response]
~~~

If the idempotency record and business update share the same transactional database, you can insert, perform the business update, and mark the record complete within **a single transaction**. Retries only see the committed state once both commit together.

### 8.2. Races Between Two Requests with the Same Key

A unique constraint is a vital safeguard. If two server instances receive the same key simultaneously:

- Only one transaction wins the insert/unique key.
- The losing transaction must handle the unique conflict and read the committed record, or wait/retry the lookup per DB semantics.
- Never allow both to execute the business operation before deduplication picks a winner.

A `SELECT` followed by `INSERT` without a unique constraint or locking is insufficient; two threads can both observe "not found."

### 8.3. Never Store COMPLETED Before Business Commit

If the server writes state `COMPLETED` and the business transaction subsequently rolls back, retries would receive a success result for work that never happened. Business results and dedupe state must either be atomic or use a state machine/recovery protocol with provable consistency.

## 9. Handling PROCESSING State and Concurrent Requests

Some long-running workflows cannot hold a single database transaction open throughout execution. A state machine can be used:

| State | Meaning | Retry Behavior |
| --- | --- | --- |
| `PROCESSING` | Request accepted, work in progress | Return in-progress status or direct client to query |
| `COMPLETED` | Stored result available | Replay result |
| `FAILED_FINAL` | Deterministic failure, do not retry with same payload | Return same business error |
| `RETRYABLE_FAILURE` | Can resume per workflow | Continue same operation/key under control |
| `UNKNOWN` | Downstream outcome undetermined | Reconcile before deciding |
| `EXPIRED` | Retention window ended | Per contract; do not allow re-execution by default |

State transitions must use transactions, compare-and-set, or leases so multiple workers cannot claim the same request.

### 9.1. Avoid Holding Locks Forever

If a worker crashes in state `PROCESSING`, a lease/heartbeat or timeout is needed for recovery. However, do not simply see an expired lease and re-execute the side effect blindly; first determine whether the prior attempt may already have completed downstream.

### 9.2. Provide a Queryable Status Endpoint

The contract can expose `GetOperationStatus(requestId)` or `GetCommandResult(idempotencyKey)` so clients can check outcomes. This endpoint must still enforce authorization and scope keys to the authenticated principal; never allow key holders to probe another tenant's results.

## 10. External Side Effects Outside the Database: Outbox and Downstream Idempotency

A database transaction cannot atomically commit an SMTP send, payment provider call, or message broker publish without an appropriate distributed protocol.

For example, `CreateShipment` inserts a row and sends an event:

1. Insert shipment.
2. Insert outbox event in the same transaction.
3. Commit.
4. Outbox dispatcher publishes event.
5. Consumer deduplicates by event ID/operation key.
6. Notification/payment provider receives external idempotency key if supported.

If the server sends an email before committing and the transaction rolls back, an email goes out for a nonexistent shipment. If it commits and the dispatcher crashes after publishing but before marking sent, the event may be republished.

**An outbox typically provides at-least-once delivery; consumers still need idempotency/deduplication.**

### 10.1. Idempotency Must Span the Full Chain

If the SOAP server records an idempotency entry while a downstream payment provider lacks an idempotent reference, duplicates can still happen at the payment boundary. Every side effect needs a matching strategy:

- Database writes: unique constraints/transactions.
- Outbox: stable event IDs and consumer inbox/deduplication.
- Payments: provider idempotency keys/references and status reconciliation.
- Emails: notification job IDs and provider-specific dedupe when available.
- File storage: deterministic object keys/checksums or conditional creates.

Never claim an entire workflow is "exactly once" merely because an idempotency table has a unique index.

## 11. Client Retry Policy: Classify Before Resending

Clients should base retry decisions on:

- **Operation semantics** (read vs. command).
- **Presence of an idempotency key** and server support for it.
- Exception type and HTTP status.
- SOAP Fault code/detail and agreed contract policy.
- Attempt count, total deadline, and retry budget.
- `Retry-After` or partner-specific throttling.
- Whether the request body can be replayed safely.
- Whether credentials/certificates remain valid.

### 11.1. Classification Table

| Scenario | Default | Notes |
| --- | --- | --- |
| Connect timeout before request | May retry | Only if transient and within deadline |
| Connection reset during write/read | Unknown outcome | Commands require a stable key |
| Read timeout after sending | Unknown outcome | Do not generate a new key |
| HTTP 429 | Conditional | Respect `Retry-After` and budget |
| HTTP 502/503/504 | Conditional | Gateway may not know whether backend committed |
| HTTP 400/401/403/404/413 | No | Fix request/credentials/authorization |
| SOAP Sender/Client Fault | Usually no | Request/contract/security error |
| SOAP Receiver/Server Fault | By fault code | Retry only if contract marks it transient and idempotent |
| Invalid signature/certificate | No | Do not retry invalid credentials |
| Business state conflict | No | Requires business handling |
| Idempotency conflict | No | Same key with different payload is a client bug |

Do not classify retries by HTTP status alone: SOAP Faults are often returned with HTTP 500; the Fault body and detail usually dictate semantics. Conversely, a reverse proxy might return an HTML 502 that is not a SOAP Fault.

### 11.2. Retry Policies Must Be Published

Partners need to know:

- Which Fault codes are transient.
- Maximum retry window.
- Whether idempotency keys are supported.
- Key retention period.
- When to query status.
- What constitutes the same business intent.
- Whether changing payload under the same key is allowed.
- How `PROCESSING` requests are handled.

Never leave clients guessing semantics from free-form message text.

## 12. Exponential Backoff and Jitter

Immediate consecutive retries can amplify outages. Exponential backoff increases intervals between attempts:

\[
d_n = \min(d_{max}, d_0 \times 2^n)
\]

Where `d0` is initial delay, `dmax` is the cap, and `n` is the 0-based retry index.

**Full jitter** chooses a random delay in:

\[
wait_n \sim U(0, d_n)
\]

This spreads out clients instead of causing synchronized retry spikes.

### 12.1. Example

Suppose `d0 = 200 ms`, `dmax = 5 s`:

| Retry index | Backoff cap | Full jitter range |
| ---: | ---: | --- |
| 0 | 200 ms | 0–200 ms |
| 1 | 400 ms | 0–400 ms |
| 2 | 800 ms | 0–800 ms |
| 3 | 1,600 ms | 0–1,600 ms |
| 4 | 3,200 ms | 0–3,200 ms |
| 5 | 5,000 ms | 0–5,000 ms |

These are illustrative numbers, not Spring-WS defaults. Budget total delay and timeouts against SLAs/business deadlines rather than attempt counts alone.

### 12.2. Retry-After

If HTTP 429/503 returns `Retry-After`, clients should honor it within their deadline/budget. The header can be seconds or an HTTP date per HTTP semantics. Validate the value, cap wait duration, and never let an untrusted response put the client to sleep indefinitely.

## 13. Retry Budgets, Deadlines, and Timeouts

A safe retry policy needs:

- Per-attempt connection timeout.
- Per-attempt response/read timeout.
- **Total operation deadline** covering queueing, serialization, and backoff.
- Maximum attempts.
- Per-dependency/client/partner retry budget.
- Circuit breakers or load shedding when downstream stays unhealthy.
- Cancellation when the caller is no longer waiting.

For example, with an 8-second total deadline, 3 attempts, 2-second per-attempt timeouts, and 200/400 ms backoffs, you still must account for request construction, DNS, connect, response parsing, and scheduling overhead. Individual timeouts must align with the overall deadline.

### 13.1. Do Not Stack Overlapping Retry Layers

If a `WebServiceTemplate` wrapper retries 3 times, the HTTP client retries 3 times, a proxy retries 2 times, and the caller retries 3 times, total requests can multiply into dozens.

Assign one layer as the primary owner of retry policy. Lower layers should only retry transport failures known to be safe, sharing a unified budget/counted against total attempts. Audit default retry behavior in HTTP clients, gateways, and brokers rather than assuming only one retry happens.

## 14. Using WebServiceTemplate at the Retry Boundary

Spring-WS `WebServiceTemplate` sends requests, receives responses, and performs marshalling/unmarshalling. Retries normally live in an application wrapper around **a single operation**, rather than unconditionally retrying an entire business workflow.

Example façade:

~~~java
public final class ShipmentSoapClient {
    private final WebServiceTemplate template;
    private final RetryPolicy retryPolicy;

    public ShipmentSoapClient(
            WebServiceTemplate template,
            RetryPolicy retryPolicy) {
        this.template = template;
        this.retryPolicy = retryPolicy;
    }

    public CreateShipmentResponse create(
            CreateShipmentRequest request) {
        String key = request.getRequestId();

        return retryPolicy.execute(
            () -> template.marshalSendAndReceive(
                request,
                message -> addAttemptHeaders(message, key)
            ),
            failure -> isRetryableCreateFailure(failure)
        );
    }
}
~~~

This is **pseudo-integration**: `RetryPolicy`, `addAttemptHeaders`, and `isRetryableCreateFailure` are application code to implement; exact `marshalSendAndReceive` overloads and message callbacks depend on your Spring-WS version. The key takeaway is that `requestId` is created before the retry loop and remains constant across all attempts.

### 14.1. Do Not Mutate the JAXB Request per Attempt

Never change `requestId`, account, order reference, or destination on retry. Fields such as attempt number, transmission timestamp, or trace headers may vary if permitted by the contract, provided they are excluded from the business fingerprint.

### 14.2. Requests Must Be Replayable

- JAXB objects can be re-marshalled if left unmutated.
- File-backed attachments should be re-readable; one-shot streams need bounded buffering/spooling or reopening a fresh stream.
- Do not retry if the request body was consumed and cannot be reconstructed.
- SOAP message interceptors must not alter the business payload differently across attempts.

## 15. Example of a Bounded Retry Wrapper

A pure-Java illustration (without tying to a specific retry library):

~~~java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;
import java.util.function.Predicate;

public final class SimpleRetryExecutor {

    public <T> T execute(
            CheckedSupplier<T> action,
            Predicate<Exception> retryable,
            int maxAttempts,
            Duration initialDelay,
            Duration maxDelay) throws Exception {

        Exception last = null;

        for (int attempt = 0; attempt < maxAttempts; attempt++) {
            try {
                return action.get();
            } catch (Exception failure) {
                last = failure;

                boolean canRetry =
                    attempt + 1 < maxAttempts
                    && retryable.test(failure);

                if (!canRetry) {
                    throw failure;
                }

                long capMillis = Math.min(
                    maxDelay.toMillis(),
                    initialDelay.toMillis() * (1L << attempt));

                long delayMillis =
                    ThreadLocalRandom.current()
                        .nextLong(Math.max(1, capMillis + 1));

                Thread.sleep(delayMillis);
            }
        }

        throw last;
    }

    @FunctionalInterface
    public interface CheckedSupplier<T> {
        T get() throws Exception;
    }
}
~~~

This is an educational example, **not production-ready**:

- `1L << attempt` must cap `attempt` to avoid overflow.
- Total deadline and cancellation are not accounted for.
- `Retry-After` is not parsed.
- `Thread.sleep` blocks threads and interruption must be handled/propagated.
- SOAP Fault/HTTP exceptions are not classified here.
- Metrics, retry budgets, and circuit breakers are missing.
- `maxAttempts` must be validated `> 0`; `maxDelay`/`initialDelay` non-negative.
- For reactive/async apps, use an appropriate scheduler/non-blocking delay.

Libraries like Spring Retry or Resilience4j help orchestrate policy, yet **do not solve server-side idempotency by themselves**. Verify version compatibility and semantics before choosing one.

## 16. Do Not Retry Every WebServiceTransportException

Spring-WS exposes transport- and SOAP-layer exceptions. Exact class names and wrapping vary by sender, but classification logic must be clear:

- Transient I/O/connection errors may retry per operation semantics.
- HTTP status exceptions require inspecting status and headers.
- SOAP Faults require parsing fault code/detail per contract.
- Security failures, invalid requests, and business errors are not transient.
- Unexpected runtime exceptions may be bugs; never retry indefinitely.

Example classification using an application error enum:

~~~java
boolean isRetryable(Result result) {
    return switch (result.category()) {
        case CONNECT_TIMEOUT,
             CONNECTION_RESET,
             HTTP_429,
             HTTP_502,
             HTTP_503,
             HTTP_504,
             SOAP_TRANSIENT_RECEIVER_FAULT -> true;
        case SOAP_SENDER_FAULT,
             AUTHENTICATION_FAILED,
             AUTHORIZATION_DENIED,
             VALIDATION_FAILED,
             IDEMPOTENCY_CONFLICT,
             BUSINESS_STATE_CONFLICT,
             CERTIFICATE_INVALID -> false;
        default -> false;
    };
}
~~~

`Result` and this enum are application abstractions. With real exceptions, unwrap `cause` deliberately rather than matching substrings like `"timeout"` or `"temporary"` in messages.

### 16.1. Server Faults Are Not Always Retryable

SOAP 1.1 uses `Client`/`Server`; SOAP 1.2 uses `Sender`/`Receiver`. `Server`/`Receiver` denotes server-side faults, which could still be permanent configuration, schema, code, or dependency failures. Prefer contracts that publish stable fault detail codes such as `DEPENDENCY_TEMPORARILY_UNAVAILABLE`, and classify based on those codes.

## 17. Status Queries and Recovery After Unknown Outcomes

For a command carrying an idempotency key, the contract may provide:

~~~xml
<sh:GetCommandStatusRequest>
  <sh:requestId>REQ-1042</sh:requestId>
</sh:GetCommandStatusRequest>
~~~

Example response:

~~~xml
<sh:GetCommandStatusResponse>
  <sh:requestId>REQ-1042</sh:requestId>
  <sh:state>COMPLETED</sh:state>
  <sh:resourceId>SHP-5001</sh:resourceId>
</sh:GetCommandStatusResponse>
~~~

The contract should define states like `NOT_FOUND`, `PROCESSING`, `COMPLETED`, `FAILED_FINAL`, and `UNKNOWN`. `NOT_FOUND` does not necessarily prove the request never reached the server: the record might be uncommitted, awaiting replication, expired past retention, or read from an eventually consistent store.

### 17.1. Do Not Immediately Generate a New Key on NOT_FOUND

If a status query does not yet find the key, you can:

1. Wait for the contract-defined propagation window.
2. Resend the same key to an idempotent endpoint.
3. Query an authoritative store or status endpoint.
4. Escalate to manual reconciliation if the downstream outcome remains unclear.

Never initiate a new business intent until confirming the prior intent has finished or been canceled per protocol.

## 18. Idempotency for Payments and Irreversible Side Effects

Payments, fund transfers, ticket issuance, or commands to physical devices carry high risk. For these operations:

- Use an idempotency key/reference generated once by the business flow.
- Forward the same key to the payment provider if supported.
- Store the provider transaction ID and status.
- On an unknown-outcome timeout, query the provider before retrying a charge.
- Never compensate by charging again hoping reconciliation will sort it out.
- Design compensation/sagas for multi-system workflows.
- Escalate `UNKNOWN` states lasting too long to manual review.

**An idempotency table at the SOAP façade cannot prevent duplicate payments if the façade calls a provider lacking idempotency or reconciliation.**

## 19. Authentication, Signatures, and Timestamps on Retry

SOAP messages may use WS-Security UsernameToken, XML Signature, Timestamp, or encryption. Retrying the same business intent does **not** mean **the SOAP bytes must be identical**:

- Timestamps may need regeneration so they do not expire.
- Nonces must be fresh for every UsernameToken PasswordDigest per policy.
- WS-Addressing `MessageID` may be fresh per SOAP message.
- Signatures must be recomputed if headers or body change.
- The business idempotency key must stay identical.
- HTTP authorization/certificates must still be valid.

Never replay the exact same signed SOAP envelope with a stale timestamp across long intervals if security policy requires freshness. Conversely, never change `requestId` to build a fresh message; these are two distinct identifier layers.

### 19.1. Security Replay Caches Differ from Business Idempotency Stores

WSS4J replay protection can block a reused nonce/timestamp/message per security profile. It does not replace business-key deduplication:

- Security replay caches stop message/token replays at the security layer.
- Idempotency stores allow clients to retry the same business command within a policy window and receive the stored outcome.
- Using the same `requestId` with a fresh UsernameToken nonce creates a valid new security message for the same business intent.
- Reusing raw signed bytes may be blocked by WSS4J even when the business idempotency key is valid.

Design both layers without treating one as a replacement for the other.

## 20. Retention: How Long Should Idempotency Records Be Kept?

The retention window must exceed any plausible retry/recovery span:

- Client timeout/retry window.
- Queue redelivery/recovery window.
- Partner outage duration.
- Batch/job restart window.
- Settlement/reconciliation processes if needed.
- Clock skew and replication lag.

Deleting records too early allows a retry hours later to re-execute the business side effect. Keeping them forever bloats tables and retains sensitive data longer than necessary.

### 20.1. TTL Alone Does Not Solve Key Reuse

Once a record expires, the server needs a clear policy:

- Reject old keys permanently using compact tombstones.
- Allow key reuse only after an explicit window.
- Enforce a separate business uniqueness constraint (e.g., order ID) to prevent long-term duplicates.
- Archive prior results in an audit/event store.

For certain financial commands, **business uniqueness constraints** may need to outlive the idempotency cache. Never rely on TTL as the sole defense against duplicates.

## 21. Testing Retries: Also Test Lost Responses After Commit

A test that only simulates HTTP 503 before server processing misses the highest-risk failure mode. Simulate the server committing while the client never receives the response.

### 21.1. Test Scenario

~~~text
Given:
  requestId = REQ-1042
  business order = ORD-55
  server idempotency store is empty

When:
  first SOAP request reaches service
  service commits shipment SHP-5001
  test transport drops the response
  client retries with the same requestId

Then:
  server returns SHP-5001 again
  shipment row count for REQ-1042 is 1
  outbox event count for the command is 1
  no second notification/payment is created
~~~

Tests must observe **database and downstream side effects**, not merely assert that the client received a response.

### 21.2. Injecting Faults at the Right Moment

Use a test server, interceptor, or fake transport to:

- Delay responses past the read timeout after handler commit.
- Drop the response body after transaction commit.
- Reset the connection while writing the response.
- Return HTTP 503 before the request reaches the application.
- Return HTTP 503 after upstream already processed (simulating a gateway).
- Crash a worker after publishing an outbox event but before marking it sent.

These cover distinct failure windows; a mock client that simply throws before calling the server cannot simulate unknown outcomes.

## 22. Unit Testing the Retry Classifier and Backoff

Items to test separately:

- Which errors are retryable vs. non-retryable.
- Exact maximum attempts.
- No retries past total deadline.
- Jitter stays within range.
- `Retry-After` is parsed, validated, and capped.
- SOAP Sender/Client Faults do not retry.
- Idempotency conflicts do not retry.
- Thread interruption halts retries.
- Each retry attempt gets a new attempt ID while keeping the key stable.
- Request objects/bodies reconstruct the exact same business payload.

Use injectable `Clock`, `Sleeper`, `RandomSource`, or schedulers for deterministic tests; avoid real `Thread.sleep` and long waits.

Example interfaces for testability:

~~~java
interface Sleeper {
    void sleep(Duration duration) throws InterruptedException;
}

interface DelayPolicy {
    Duration nextDelay(int retryIndex);
}
~~~

These are application-defined ports. Unit tests can supply a fake sleeper recording delays without waiting.

## 23. Testing Server Idempotency and Concurrent Duplicates

| Scenario | Key Assertion |
| --- | --- |
| Same key, same payload, sequential | One resource; retry returns same resource |
| Same key, different payload | Conflict; operation never runs a second time |
| Same key, concurrently on two pods | One business execution |
| Server crash before commit | Retry can execute once |
| Server crash after commit before response | Retry returns stored outcome |
| Outbox publish then crash before ack | Consumer creates no duplicate side effect |
| Key past retention | Behavior follows contract/tombstone policy |
| Different partner uses same key | Scope prevents unintended collisions |
| Principal lacks permission to query key | Does not expose another partner's result |
| Idempotency store unavailable | Fail closed for side-effecting commands |

### 23.1. Testing Real Concurrency

Use multiple threads/clients and a barrier to dispatch the same key near-simultaneously. Assert:

- Exactly one row/resource exists.
- Exact expected count of outbox records exists.
- No permanently orphaned `PROCESSING` state remains.
- Losing requests receive the contract-defined outcome or fault.
- Payload mismatch never alters the winner's data.
- Unique constraint is enforced in a real database, not only tested via a mock repository.

## 24. SOAP Client Integration Testing with Spring-WS

Tools can be applied by layer:

- `MockWebServiceServer`: tests SOAP client requests, response matching, and errors at the Spring-WS client testing layer.
- Test HTTP server (e.g., WireMock or server fixture): simulates statuses, delays, disconnects, and headers.
- SOAP endpoint integration test with real application context: tests WSS4J, endpoints, method authorization, transactions, and idempotency.
- Database integration test with real engine: tests unique constraints, isolation, and races.
- Consumer/provider contract tests: verify WSDL/XSD, fault details, namespaces, SOAP 1.1/1.2, and idempotency semantics.

### 24.1. Limitations of MockWebServiceServer

A mock transport verifies that the client constructs valid payloads and handles SOAP responses/Faults. However, it typically cannot fully reproduce:

- TCP connection resets mid-response.
- Server-side database commits followed by lost responses.
- Proxy/gateway retry behavior.
- TLS/mTLS handshakes and certificate expiry.
- Two server instances racing on the same unique key.

Combine mock tests with HTTP/TLS/database integration tests; never claim "end-to-end idempotency passed" based solely on a mock response.

## 25. Example Test for Lost Response After Commit (Conceptual Sketch)

Integration test pseudo-code:

~~~java
@Test
void retryAfterCommittedResponseWasLostReturnsSameShipment() {
    String key = "REQ-1042";

    transport.failAfterServerCommitOnce();

    assertThrows(
        ResourceAccessException.class,
        () -> client.create(createRequest(key, "ORD-55")));

    CreateShipmentResponse retry =
        client.create(createRequest(key, "ORD-55"));

    assertEquals("SHP-5001", retry.getShipmentId());
    assertEquals(1, shipmentRepository.countByRequestId(key));
    assertEquals(1, outboxRepository.countByRequestId(key));
}
~~~

`transport.failAfterServerCommitOnce()` is a **hypothetical test hook** that the test suite must implement, not a built-in Spring-WS method. The actual exception class depends on your sender/test server. What matters is that the first request **truly committed** before the transport simulated losing the response.

## 26. Testing SOAP Fault Mapping and Retry Decisions

Fault details should define stable codes in XSD/WSDL or contract docs:

| Fault code | Meaning | Retry? |
| --- | --- | --- |
| `INVALID_REQUEST` | Request violates contract | No |
| `AUTHENTICATION_FAILED` | Invalid credentials/token | No |
| `ACCESS_DENIED` | Unauthorized | No |
| `IDEMPOTENCY_CONFLICT` | Same key, different payload | No |
| `BUSINESS_STATE_CONFLICT` | State disallows operation | No |
| `DEPENDENCY_TEMPORARY_UNAVAILABLE` | Transient downstream failure | Conditional |
| `PROCESSING_IN_PROGRESS` | Key currently processing | Query/poll per policy |
| `OUTCOME_UNKNOWN` | Server hasn't determined downstream outcome | Reconcile/query; do not create new key |
| `INTERNAL_ERROR` | Unclassified server error | Do not retry indefinitely |

Never classify using free-form `faultstring`. Use contract-defined QNames/codes/details, keeping SOAP 1.1 and 1.2 mappings consistent.

### 26.1. Faults Can Accompany HTTP 500

Many SOAP stacks return SOAP Faults with HTTP 500. Clients must not ignore the body just because status is 500; parse the fault whenever transport permits. Conversely, an HTML 500 from a proxy is not a SOAP Fault and must be handled separately as a transport/gateway response.

## 27. Retries in Batch and Message-Driven Clients

A batch of 1,000 commands should not retry the entire batch if 998 succeeded and 2 failed. Maintain one idempotency key per business intent, per-item status/receipt, and bounded concurrency.

For message listeners:

- Acknowledge messages only after outcomes are durably persisted.
- Redeliveries reuse the same business key/event ID.
- Consumer inbox/deduplication protects side effects.
- Poison messages/validation errors move to a dead-letter queue or terminal state per policy.
- Retry delays and DLQs must preserve business correlation.

**Transport attempt IDs differ from event IDs/idempotency keys**; redelivery must never become a new business command.

## 28. Observability: Seeing Every Attempt and One Business Intent

Structured logs might record:

~~~json
{
  "operation": "CreateShipment",
  "partner": "partner-a",
  "idempotencyKeyHash": "sha256:example",
  "correlationId": "CORR-1042",
  "attempt": 2,
  "result": "REPLAYED_COMPLETED",
  "resourceId": "SHP-5001",
  "durationMs": 183
}
~~~

This example only illustrates metadata; never log raw credentials, SOAP UsernameTokens, `Authorization` headers, private data, or full SOAP Bodies. Even hashed keys must be evaluated for cardinality and privacy; never put raw idempotency keys in metric labels.

Metrics might include:

- `soap_client_attempts_total{operation,outcome}`
- `soap_client_retries_total{partner,reason}`
- `soap_idempotency_replays_total{operation}`
- `soap_idempotency_conflicts_total{operation}`
- `soap_unknown_outcomes_total{operation}`
- `soap_retry_exhausted_total{operation}`
- `soap_processing_in_progress_total{operation}`

These are suggested metric names, not provided automatically by Spring-WS. Keep labels bounded; include partner IDs/operation names only when cardinality is controlled.

### 28.1. Do Not Log Bodies Inside Retry Loops

A request may be sent multiple times; logging raw XML on every attempt both inflates cost and multiplies sensitive data exposure. Log the operation, a safe key hash/reference, attempt number, result category, latency, and correlation ID. If payloads must be stored for investigation, enforce redaction, encryption, access control, and separate retention.

## 29. Retries and Circuit Breakers

Retries handle brief glitches. When downstream stays broken, retries amplify load and hold threads/resources too long. A circuit breaker pauses calls when failure rates exceed a threshold:

- `CLOSED`: lets requests pass through.
- `OPEN`: fails fast during a cool-down period.
- `HALF_OPEN`: allows a few probes to check recovery.

A circuit breaker does not guarantee idempotency; it only throttles traffic. When the breaker opens, a client command may never have been sent or an earlier outcome may still be unknown. Preserve the command's key and state for later recovery.

### 29.1. Bulkheads and Per-Partner Isolation

A slow partner SOAP endpoint must not exhaust threads/connections for other partners. Use bounded thread pools, connection pools, per-partner concurrency limits, and retry budgets. Never spawn unbounded threads per timeout.

## 30. Security and Authorization in Status/Retry Endpoints

An idempotency key alone is not a sufficient secret to read results. Every `GetCommandStatus` or replay must:

- Authenticate the caller via HTTP/TLS/WS-Security per policy.
- Map to a trusted principal/partner.
- Verify the key belongs to that principal/tenant/operation.
- Never return resource IDs or response payloads of another tenant.
- Prevent lookup endpoints from becoming request-ID enumeration oracles.
- Audit access and denial decisions.

If a client was authorized to create a command but later had permissions revoked, policy must specify whether it may still query old outcomes. Separate **submit**, **replay response**, and **read resource** permissions when necessary.

## 31. Common Anti-Patterns

### 31.1. Generating a New UUID Every Attempt

The server sees each retry as a new command. Generate the key once when starting the business intent and keep it unchanged.

### 31.2. Retrying Every Exception Three Times

Validation, auth, certificate, permission, and business conflicts do not self-heal. Classify faults/exceptions per contract.

### 31.3. Assuming Timeout Means Request Failed

The server may have committed. Treat the outcome as unknown and query or retry with the same key.

### 31.4. Deduplicating Only in Memory

Restarts or pod scaling wipe the map. Use shared persistence with unique constraints and clear retention.

### 31.5. SELECT Then INSERT Without a Unique Constraint

Concurrent requests can still duplicate. Enforce uniqueness in the database and handle conflicts.

### 31.6. Saving the Idempotency Result After the Side Effect in a Separate Transaction

A crash between steps leaves the side effect committed with no dedupe record. Use a single transaction, outbox, downstream idempotency, or a recovery protocol.

### 31.7. Returning the Old Result for the Same Key with a Different Payload

This hides client bugs or mixes distinct business intents. Compare fingerprints and return a conflict.

### 31.8. Using SOAP MessageID as a Business Key

`MessageID` can change per transmission; security/replay semantics differ from business idempotency. Define a dedicated field/contract or document exact semantics.

### 31.9. Retrying the Exact Same Signed SOAP Bytes Forever

Timestamps/nonces expire or get blocked by replay protection. Generate fresh message security per attempt while preserving the business idempotency key.

### 31.10. Unbounded Concurrent Retries

Causes retry storms and overload. Apply exponential backoff, jitter, budgets, deadlines, and circuit breakers.

### 31.11. Using Post-Filters/Response Caches as Idempotency

Caching responses does not protect server-side effects. Idempotency belongs at the command processing and persistence boundary.

### 31.12. Assuming HTTP 503 Guarantees the Server Never Processed It

A gateway may return 503 after upstream committed or the response was lost. Use idempotency whenever outcomes are uncertain.

## 32. Recommended Implementation Workflow

1. Inventory every SOAP operation and its real side effects.
2. Categorize read-only queries, idempotent commands, non-idempotent commands, and external side effects.
3. Design XSD/WSDL fields for idempotency keys, status queries, and Fault codes.
4. Scope keys by verified partner/tenant/operation.
5. Define a canonical business payload fingerprint.
6. Design the idempotency state machine, unique constraints, and retention.
7. Combine business writes and completed records into one transaction where possible.
8. Use outbox/inbox or downstream idempotency for side effects outside the DB.
9. Design the SOAP client retry classifier, total deadline, backoff+jitter, and retry budget.
10. Keep keys stable and safely reconstruct request messages per attempt.
11. Ensure WS-Security freshness/replay protection remains valid on every attempt.
12. Provide status queries/reconciliation for unknown outcomes.
13. Map SOAP Faults using stable codes; never retry deterministic errors.
14. Enforce principal/tenant authorization on status/replay endpoints.
15. Write unit tests for classifier/backoff and integration tests for server dedupe/concurrency.
16. Fault-inject response loss **after commit**, gateway errors, and crash windows.
17. Measure duplicates, unknown outcomes, retry exhaustion, and downstream availability.
18. Run interoperability tests with Java/.NET/ESB clients against real WSDL/security policies.
19. Rehearse restarts, rollouts, secret rotations, and recovery when the idempotency store is unavailable.

## 33. Hands-On Exercises

### Exercise 1 — Operation Classification

For `GetShipmentStatus`, `CreateShipment`, `CancelShipment`, `ChargePayment`, and `SendNotification`, list side effects and retry semantics. Explain which operations require an idempotency key and why.

### Exercise 2 — Simulating a Lost Response

Build a test SOAP service that persists a shipment successfully and then causes the transport to lose the first response. The client retries with the same `requestId`. Assert only one shipment exists and the retry returns the same `shipmentId`.

### Exercise 3 — Same Key, Different Payload

Send `CreateShipment(K-1, destination=HCM)` followed by `CreateShipment(K-1, destination=HAN)`. The server must return `IDEMPOTENCY_CONFLICT` without changing the destination or creating a second shipment.

### Exercise 4 — Concurrent Duplicates

Use 20–50 threads sending the same key and payload to two service instances. Enforce a database unique constraint. Assert only one business execution, one outbox event, and that callers receive the same logical outcome per contract.

### Exercise 5 — Fault Classifier

Create SOAP 1.1/1.2 Fault and HTTP 400/401/429/502/503/504 fixtures. Test the retry classifier, `Retry-After`, maximum attempts, and total deadline. Never use substrings in `faultstring` as policy.

### Exercise 6 — Replay Security

Generate a fresh UsernameToken/WS-Security header for each retry with a valid nonce/timestamp while keeping the idempotency key. Resend an old raw SOAP envelope and compare replay cache behavior vs. the business deduplication store.

### Exercise 7 — Outbox Crash Window

Publish an outbox event and simulate a worker crash before marking it delivered. Redelivery must not create duplicate notifications or charges. Use a consumer inbox/deduplication mechanism.

### Exercise 8 — Unknown Payment Outcome

Simulate a payment provider charging successfully while the response times out. The client must query the provider using a stable reference or retry with the same provider idempotency key; never charge with a new key.

### Exercise 9 — Retention and Recovery

Shorten retention in tests, send a retry after expiry, and verify contract-compliant behavior. Also test another partner using the same key, an unauthorized principal querying the key, and a lagging status replica.

### Exercise 10 — Retry Storm

Have downstream return 503 briefly while multiple clients run. Measure attempts, total latency, and recovery. Test jitter, budgets, circuit breakers, and bulkheads to verify limits hold.

## 34. Pre-Release Checklist

- [ ] Every WSDL operation is classified by side effects and retry semantics.
- [ ] Clients create an idempotency key **once per business intent**.
- [ ] The key remains unchanged across retries, timeouts, process restarts, and user retries for the same intent.
- [ ] Contract documents key scope, length, retention, conflict behavior, and status queries.
- [ ] Server scopes keys by trusted partner/tenant/operation.
- [ ] Request payload canonicalization/fingerprinting excludes per-attempt transport/security fields.
- [ ] Same key with a different payload is explicitly rejected.
- [ ] Database enforces unique constraints rather than relying solely on SELECT-then-INSERT.
- [ ] Idempotency records and business results maintain atomicity or a recovery protocol.
- [ ] `PROCESSING` uses leases/heartbeats and handles worker crashes.
- [ ] Outbox/inbox/downstream idempotency protects external side effects.
- [ ] Payment/email/storage providers receive appropriate references/dedupe keys.
- [ ] Retry classifier understands HTTP statuses, SOAP Fault codes/details, and exception phases.
- [ ] Validation/authentication/authorization/certificate/business conflicts are not auto-retried.
- [ ] Unknown outcomes never cause clients to invent new keys or trigger additional side effects.
- [ ] Backoff has a cap and jitter; max attempts, total deadline, and retry budget are enforced.
- [ ] `Retry-After` is respected and capped; no retry storms occur.
- [ ] HTTP client/gateway/proxy retries are inventoried to avoid retry amplification.
- [ ] Request bodies/attachments are replayable or safely reconstructed.
- [ ] WS-Security Timestamp/Nonce/Signature are generated freshly and validly per attempt.
- [ ] Security replay caches are not confused with business idempotency stores.
- [ ] Status/replay endpoints enforce authentication, tenant checks, and authorization.
- [ ] SOAP Fault details use stable QNames/codes rather than free-form `faultstring`.
- [ ] Lost responses **after commit** are fault-injected in tests.
- [ ] Concurrent duplicate tests run against real databases/instances.
- [ ] Tests cover payload mismatches, retention expiry, crash windows, outbox redelivery, and unknown provider outcomes.
- [ ] Metrics distinguish attempts/retries/replays/conflicts/unknown outcomes.
- [ ] Logs exclude raw credentials, sensitive SOAP bodies, and unnecessary private data.
- [ ] Java/.NET/ESB interoperability verifies idempotency and Fault semantics per contract.

## 35. References

- [Spring Web Services — Reference](https://docs.spring.io/spring-ws/reference/): `WebServiceTemplate`, client interceptors, SOAP fault handling, and client testing.
- [Spring Web Services — Client-side Testing](https://docs.spring.io/spring-ws/reference/testing.html): `MockWebServiceServer` and testing SOAP clients.
- [Spring Framework — WebServiceTemplate Javadoc](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/client/core/WebServiceTemplate.html): marshal/send/receive APIs and fault handling.
- [Spring Retry — Reference](https://github.com/spring-projects/spring-retry): retry policies, backoff, and retry context (verify status/version used by your project).
- [Resilience4j — Retry](https://resilience4j.readme.io/docs/retry): bounded retries, interval functions, and integration patterns.
- [AWS Builders' Library — Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/): timeouts, retry amplification, backoff, and jitter.
- [AWS — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/): idempotency tokens and handling duplicate requests.
- [IETF RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): semantics of safe/idempotent methods and retry implications.
- [IETF RFC 9333 — RateLimit Fields for HTTP](https://www.rfc-editor.org/rfc/rfc9333): rate-limit response metadata; combine with actual partner policies.
- [Microsoft — Idempotency patterns](https://learn.microsoft.com/en-us/azure/architecture/patterns/idempotency): duplicate prevention design and handling repeated message delivery.
- [Microservices.io — Idempotent Consumer](https://microservices.io/patterns/communication-style/idempotent-consumer.html): deduplication in message consumers.
- [Microservices.io — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox.html): atomic persistence and at-least-once delivery.
- [OASIS — WS-Security 1.1.1](https://docs.oasis-open.org/wss-m/wss/v1.1.1/os/wss-SOAPMessageSecurity-v1.1.1-os.html): message security, tokens/signatures, and freshness/replay considerations.

Examples use Spring-WS APIs and Java illustratively. Verify your exact Spring-WS version, HTTP sender, WSS4J, database engine, retry library, and partner SOAP contract before production use. Types such as `RetryPolicy`, `IdempotencyRecord`, `ShipmentRepository`, and test fault injection are abstractions to implement in your application.

## 36. Summary

**Retrying does not make a command safe unless the server prevents duplicate side effects.** When a client times out after the server commits, the outcome is unknown; the client must preserve its idempotency key, query status, or resend the same intent to a deduplication-capable server. Generating a new key per attempt turns a retry into a brand-new business command.

A resilient design combines operation semantics, key scoping by principal/tenant/operation, payload fingerprinting, unique constraints, transactions, outbox/inbox, and downstream idempotency. Clients classify errors using the HTTP/SOAP Fault contract, enforce bounded attempts/deadlines, exponential backoff with jitter, retry budgets, and circuit breakers. WS-Security replay protection must still operate independently from business idempotency.

In **SPRING_WEB_SERVICES**, test the real path from `WebServiceTemplate` through transport, WSS4J, and endpoints to the database and downstream systems. The most critical scenario is **the server commits, yet the response is lost**; a test that merely mocks HTTP 503 prior to processing is not enough. Only when duplicates, concurrency, crash windows, status recovery, and interoperability are verified can a SOAP client retry responsibly without duplicating business side effects.
