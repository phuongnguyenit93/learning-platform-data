# Retrying After Network Timeouts in Spring Batch

> **Chapter:** Retry  
> **Goal:** Distinguish connection timeouts, send/response timeouts, and commit-boundary timeouts; decide when Spring Batch may retry vs. when status must be reconciled; and combine `retryLimit`, backoff, timeouts, idempotency, transactions, and restarts when workloads run across multi-threaded steps, partitioning, or remote workers. Examples target **Spring Batch 5.2.x**, Java 17, Spring Retry 2.x, and PostgreSQL.

## 1. The Problem: A Timeout Does Not Prove the Operation Failed

A job processes 5 million invoices. In `ItemProcessor`, it calls an exchange-rate service over HTTP; in `ItemWriter`, the worker writes data to the database. Some workers encounter `HttpTimeoutException`, `SocketTimeoutException`, or JDBC connection drops.

The HTTP call timed out. The client received no response, yet what happened on the server?

- The request may **never have reached** the server.
- The request arrived, yet **the server has not finished processing**.
- The server **succeeded**, and only the response was lost.
- The server wrote partial side effects outside a transaction unknown to the client.
- The database operation may have **committed successfully**, yet the connection dropped before the client received acknowledgment.

That is the gap between **request outcome** and **client observation**. A timeout proves only that **the client did not receive a result in time**, not that the business outcome failed.

```text
Client sees:         network timeout
Actual server state: never received / still processing / succeeded / rolled back
Safe conclusion:     outcome may be indeterminate
Next action:         classify operation + verify side effects + decide retry
```

**Core message:** **Never blindly set `retry(SocketTimeoutException.class)` for all operations.** Retrying after a network timeout is safe only when the operation is **idempotent**, or when an idempotency key, transaction, or reconciliation handles the indeterminate outcome.

## 2. There Are Many Types of Timeouts, Not One Single Failure

| Timeout / Disconnect Type | Where It Occurs | What Can Be Concluded | Handling Approach |
| --- | --- | --- | --- |
| **Connect timeout** | Establishing TCP/TLS/proxy connection | Client failed to connect in time; normally no application request was sent over that socket | May retry within limits if source/endpoint suits |
| **Connection refused** | Cannot open TCP session | Endpoint is refusing connections at that instant | Retry with backoff if outage is expected to be brief |
| **Write/send timeout** | Transmitting headers/body | Uncertain whether server received partial or full request | Evaluate idempotency before retrying |
| **Read/response timeout** | Waiting for status/body from server | Server **may already have finished processing** | For side-effecting calls: lookup/dedup before resending |
| **Request deadline** | Total duration of an HTTP call | Call exceeded local time budget | Does not mean server canceled work |
| **JDBC query timeout** | Waiting on a query | SQL may have executed; transaction state depends on driver/DB | Evaluate transaction state and rollback |
| **JDBC COMMIT timeout / connection lost** | Right at commit | **May not know whether DB committed** | Reconcile by business key; never retry blindly |
| **Broker ACK / reply timeout** | Worker/manager with middleware | Message/DB effect may be done even if reply never arrived | At-least-once + idempotent worker and correlation |

### Connect Timeouts Differ from Response Timeouts

```mermaid
sequenceDiagram
    participant C as Batch worker
    participant N as Network/proxy
    participant S as Remote server
    C->>N: Establish connection
    alt Connection unavailable
        N--xC: Connect timeout/refused
        Note over C: Normally no app request sent yet
    else Connected
        C->>S: POST /payments (body)
        S->>S: Commit payment
        S--xC: Response lost / read timeout
        Note over C,S: Client sees timeout; server may have committed
    end
```

These boundaries are **reasoning models**, not guarantees that every proxy, load balancer, TLS handshake, or HTTP client surfaces errors with the exact same exception class. When client/proxy auto-retries exist, real requests hitting the server can exceed application method calls.

## 3. Idempotent Operations Determine Retry Safety

An **idempotent** operation for a given identifier and intent can be repeated without changing the final outcome beyond the first valid application.

| Operation | Retryable on Timeout? | Crucial Condition |
| --- | --- | --- |
| HTTP `GET` looking up immutable exchange rate at a snapshot/date | Usually yes | Read-only endpoint, fixed data version, limits/backoff |
| HTTP `HEAD` checking source metadata | Usually yes | Causes no business side effects |
| HTTP `PUT` setting absolute state by resource ID | Yes if API is genuinely idempotent | Same payload, ETag/version, no server-side effect counting |
| HTTP `DELETE` on a resource | Usually idempotent in **intended effect** | May return 404 on repeat; handle per contract |
| HTTP `POST` creating invoice with server-generated ID each call | **Never retry blindly** | Needs stable idempotency key / server dedup |
| HTTP `POST` charging payment | **Never retry blindly** | Provider supports idempotency key, status lookup/reconciliation |
| SQL `INSERT` with auto-generated ID per attempt | Can create duplicate rows | Unique business key or ledger |
| SQL `UPDATE balance = balance + amount` | Not idempotent | Unique event ID + effect in same transaction |
| SQL `UPSERT` by business ID/version | Possible | Compare payload/version, enforce ordering |
| Sending email/SMS | Can double-send | Delivery ID, outbox, and provider semantics |

**Never infer solely from the HTTP method.** A poorly implemented `GET` endpoint can still cause side effects. Conversely, a `POST` with a durably persisted server idempotency key can be retried safely under control. **The API's real contract** matters more than the method verb.

### The Idempotency Key Must Persist Across All Attempts

Suppose a payment event has `tenantId=acme` and `paymentRequestId=PAY-00042`. Use:

```text
Idempotency-Key = acme:PAY-00042
```

Every attempt, retry, broker redelivery, and job restart for **that same payment request** must carry that exact key. **Never generate a fresh UUID per attempt.**

The server must:

1. Scope key uniqueness by tenant/operation.
2. Store status and payload fingerprint alongside the key.
3. On duplicate key, return the known outcome or in-progress status.
4. On duplicate key **with differing payload**, raise a controlled conflict.
5. Retain the key longer than the real retry/replay window.

Merely sending a header from the client **does not guarantee** the server enforces deduplication; verify the provider's contract and key-retention SLA.

## 4. Three Outcome States to Distinguish

When an attempt hits a network error, classify outcomes into three groups:

```mermaid
flowchart TD
    E["Timeout / connection loss"] --> O{"Is previous outcome<br/>known?"}
    O -->|Not sent / no effect with reliable proof| NONE["No effect established"]
    O -->|Server/DB confirmed commit| DONE["Effect committed"]
    O -->|Cannot verify| UNKNOWN["Outcome uncertain"]
    NONE --> SAFE{"Operation permitted to retry?"}
    DONE --> EXIT["Do not reapply effect; return result/reconcile"]
    UNKNOWN --> IDEM{"Real idempotency key and<br/>dedup/status lookup available?"}
    IDEM -->|Yes| LOOKUP["Query result / retry same key per contract"]
    IDEM -->|No| STOP["Fail/pending reconciliation; never resend blindly"]
    LOOKUP --> SAFE
    SAFE -->|Yes, budget left| WAIT["Backoff + retry"]
    SAFE -->|No| STOP
```

Specifically, **"no response received" does not equal "not committed."** For a pure read, uncertainty carries low side-effect risk. For money transfers, emails, or DB writes, uncertainty can cause harm if a retry applies effects a second time.

Without status lookup or idempotency, the safe state may be **`PENDING_RECONCILIATION` at the workflow layer** with a controlled job stop. Never force `BatchStatus.COMPLETED` or mark an item successful just because the client timed out.

## 5. Which Phase Does Spring Batch Retry Operate In?

In a chunk-oriented step:

```text
ItemReader.read() → ItemProcessor.process(item) → ItemWriter.write(Chunk)
                                  ↑                       ↑
                         read-only HTTP GET          DB/remote side effect
```

A network timeout can occur in:

- **Reader:** Reading HTTP/pages/files over the network; cursor/offset can be lost.
- **Processor:** Enriching items via read APIs; usually easier to retry if side-effect-free.
- **Writer:** Writing to APIs/DB; prone to **effect committed yet response lost**.
- **Middleware:** Manager/worker exchanging chunk requests/replies; separate retry context from the step.
- **Job control:** Remote job launch or status polling; not necessarily inside `ItemProcessor`/`ItemWriter` retry policy.

**First decision:** Who owns retry—HTTP client, Spring Batch step, broker, or job scheduler? Stacking retry policies across layers can multiply requests exponentially.

### In a Chunk, a Writer Failure Can Roll Back the Entire Transaction

If chunk `[A, B, C, D]` writes to DB and C hits a network timeout:

1. The writer may already have run SQL for A and B.
2. The chunk transaction can roll back if the DB/driver confirms it did not commit.
3. Spring Batch applies retry/recovery per policy.
4. A and B may be passed to the writer again, even though neither caused the error.
5. If the DB committed yet the response was lost or metadata sits in a separate transaction, a restart can replay already-written data.

Thus `retryLimit(3)` does not mean the whole chunk gets at most three `write()` calls, and `rollbackCount` is not the exact attempt count.

## 6. Exception Class Alone Is Not Enough to Decide Retry

Java 17 has network-related exceptions such as:

- `java.net.http.HttpTimeoutException` and `HttpConnectTimeoutException` from `HttpClient`.
- `java.net.ConnectException` when connections cannot be established.
- `java.net.SocketTimeoutException` in many other HTTP/JDBC clients.
- `java.net.SocketException` for socket failures.
- `java.net.UnknownHostException` on name resolution failures.
- `javax.net.ssl.SSLHandshakeException` for TLS/certificate failures.
- `java.io.IOException` covering vastly different failures.
- `InterruptedException` when a task is asked to stop.

**Never retry all `IOException`s** if the path involves payments, non-idempotent requests, TLS validation errors, or serialization bugs. A `SocketTimeoutException` during **response reading** carries very different risk from a timeout **before sending the request**.

### Use Domain Exceptions at the HTTP Boundary

A clean strategy is defining exceptions expressing **operational semantics**:

| Domain Exception | Meaning | Policy |
| --- | --- | --- |
| `RetryableReadTimeoutException` | Timeout on a GET/read-only call verified safe to repeat | Bounded retry |
| `RetryableServiceUnavailableException` | GET 503/429 or API signaling temporary outage per contract | Retry + backoff, with deadline |
| `PermanentRemoteDataException` | 400/422/bad schema; unusable data | Fail/quarantine; no retry |
| `OutcomeUnknownException` | Side effect may have committed yet response lost | Reconcile/idempotency; never retry like a read |
| `DownstreamConfigurationException` | Persistent DNS/TLS/auth misconfiguration | Fail fast, alert infrastructure |

Do not assume these are built-in Spring Batch classes; **they are application-defined exceptions**. Your mapper must consider HTTP method, endpoint, idempotency contract, and runtime context.

### Do Not Always Treat 404 as Non-Retryable

If a file/object was just published on eventually consistent storage, a transient 404 may occur under a specific contract. Yet a 404 on `GET /invoice/{id}` from an authoritative store normally means the record does not exist. Policies must reflect the source and business domain rather than one rigid HTTP status table across all systems.

## 7. Java 17 Example: HTTP GET with Timeouts and Domain Exceptions

A safer starting example is **looking up exchange rates from an immutable snapshot**, since it is read-only. The demo API returns a single decimal body like `1.2345`, not JSON.

```java
package com.example.batch.networkretry;

import java.io.IOException;
import java.math.BigDecimal;
import java.net.URI;
import java.net.SocketException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;

import org.springframework.batch.item.ItemProcessor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RateLookupConfig {

    public record Invoice(
            String eventId,
            String currency,
            BigDecimal amount,
            String rateSnapshotId) {}

    public record EnrichedInvoice(
            String eventId,
            BigDecimal originalAmount,
            BigDecimal rate,
            String rateSnapshotId) {}

    public static class RetryableRateLookupException
            extends RuntimeException {
        public RetryableRateLookupException(
                String message, Throwable cause) {
            super(message, cause);
        }
        public RetryableRateLookupException(String message) {
            super(message);
        }
    }

    public static class PermanentRateLookupException
            extends RuntimeException {
        public PermanentRateLookupException(
                String message, Throwable cause) {
            super(message, cause);
        }
        public PermanentRateLookupException(String message) {
            super(message);
        }
    }

    @Bean
    HttpClient rateHttpClient() {
        return HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();
    }

    @Bean
    ItemProcessor<Invoice, EnrichedInvoice> rateProcessor(
            HttpClient rateHttpClient) {

        return invoice -> {
            // Demo API: versioned and already URL-safe path.
            // Production must encode/validate all path components.
            URI uri = URI.create(
                    "https://rates.example.invalid/v1/snapshots/"
                    + invoice.rateSnapshotId()
                    + "/currencies/" + invoice.currency());

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(3))
                    .GET()
                    .build();

            HttpResponse<String> response;
            try {
                response = rateHttpClient.send(
                        request, HttpResponse.BodyHandlers.ofString());
            } catch (HttpTimeoutException | SocketException ex) {
                // ONLY because this endpoint is read-only + immutable snapshot.
                throw new RetryableRateLookupException(
                        "Temporary timeout during rate GET", ex);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new PermanentRateLookupException(
                        "Worker interrupted; stop processing", ex);
            } catch (IOException ex) {
                // DNS/TLS and many IOExceptions need investigation.
                // Do not retry broadly just for sharing superclass IOException.
                throw new PermanentRateLookupException(
                        "Unexpected I/O failure during rate GET", ex);
            }

            int status = response.statusCode();
            if (status == 429 || status == 502
                    || status == 503 || status == 504) {
                throw new RetryableRateLookupException(
                        "Rate service temporary response: " + status);
            }
            if (status != 200) {
                throw new PermanentRateLookupException(
                        "Rate service rejected/changed contract: " + status,
                        null);
            }

            try {
                BigDecimal rate = new BigDecimal(response.body().trim());
                return new EnrichedInvoice(
                        invoice.eventId(), invoice.amount(),
                        rate, invoice.rateSnapshotId());
            } catch (NumberFormatException ex) {
                throw new PermanentRateLookupException(
                        "Unexpected numeric response format", ex);
            }
        };
    }
}
```

**Limitations of the example:**

1. `rates.example.invalid` is an **unreachable placeholder address**. Replace it with a real API and verified response contract.
2. Snapshot ID/currency must be validated and URL-encoded properly; never concatenate raw input strings into URLs in production.
3. `HttpClient.connectTimeout` bounds connection establishment; `HttpRequest.timeout` bounds the client's request call. Neither timeout **replaces** the step's total retry deadline.
4. The endpoint is assumed **read-only and version-immutable**. If rates can change between attempts, retries can produce non-reproducible results even without duplicate writes.
5. HTTP 429 may include `Retry-After`. Standard step backoff policies **do not read and honor that header automatically**; build a policy/orchestrator aligned with the server contract.
6. `InterruptedException` must restore the interrupt flag; **never retry** indefinitely on a worker asked to stop.
7. All remaining `IOException`s are not auto-retried. Real apps can add verified transient network errors to the whitelist.
8. Never drop payment-sending logic into this processor while keeping the GET classifier; side-effecting POSTs need a different contract.
9. `EnrichedInvoice` preserves a stable `eventId` so the downstream writer can deduplicate by business key.

## 8. Spring Batch 5.2 Config: Bounded Retry for Read-Only Timeouts

`StepBuilder` template using the processor above and a JDBC writer. Retries only the **safe-semantics domain exception** instead of every `SocketTimeoutException` across all phases.

```java
package com.example.batch.networkretry;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.retry.backoff.ExponentialRandomBackOffPolicy;
import org.springframework.transaction.PlatformTransactionManager;

import com.example.batch.networkretry.RateLookupConfig.Invoice;
import com.example.batch.networkretry.RateLookupConfig.EnrichedInvoice;
import com.example.batch.networkretry.RateLookupConfig.RetryableRateLookupException;

@Configuration(proxyBeanMethods = false)
public class RateEnrichmentStepConfig {

    @Bean
    Step rateEnrichmentStep(
            JobRepository repository,
            PlatformTransactionManager transactionManager,
            @Qualifier("invoiceReader") ItemReader<Invoice> reader,
            @Qualifier("rateProcessor")
                    ItemProcessor<Invoice, EnrichedInvoice> processor,
            @Qualifier("invoiceWriter")
                    ItemWriter<EnrichedInvoice> writer) {

        ExponentialRandomBackOffPolicy backoff =
                new ExponentialRandomBackOffPolicy();
        backoff.setInitialInterval(200L);
        backoff.setMultiplier(2.0);
        backoff.setMaxInterval(2_000L);

        return new StepBuilder("rateEnrichmentStep", repository)
                .<Invoice, EnrichedInvoice>chunk(100, transactionManager)
                .reader(reader)
                .processor(processor)
                .writer(writer)
                .faultTolerant()
                .retry(RetryableRateLookupException.class)
                .retryLimit(3)
                .backOffPolicy(backoff)
                .build();
    }
}
```

Explanation:

- `retry(RetryableRateLookupException.class)` activates only for errors mapped as safe to retry.
- `retryLimit(3)` means **at most three attempts per retry context/item, including the first attempt**; not three additional retries.
- `backOffPolicy(backoff)` introduces jittered delays reducing synchronized bursts from workers.
- When processor errors fall outside the retry list, the step follows default failure behavior unless a matching skip exists.
- `chunk(100, transactionManager)` manages chunk transactions; there is no unified transaction spanning HTTP and DB. GET calls can occur while the chunk transaction is open, holding worker threads.
- `writer` must be idempotent because chunks can roll back/retry and jobs can restart.

**Advanced configuration note:** Per the Spring Batch 5.2 `FaultTolerantStepBuilder` Javadoc, supplying an explicit `retryPolicy(customPolicy)` can cause builder-level `retryLimit(...)` and `backOffPolicy(...)` to be **ignored**. Never combine them assuming all options merge automatically.

### A DB Writer with a Business Key

```java
@Bean
ItemWriter<RateLookupConfig.EnrichedInvoice> invoiceWriter(
        JdbcTemplate jdbc) {

    return chunk -> {
        for (RateLookupConfig.EnrichedInvoice item : chunk) {
            int inserted = jdbc.update("""
                INSERT INTO imported_invoice_rate (
                    source_event_id, original_amount,
                    applied_rate, rate_snapshot_id
                ) VALUES (?, ?, ?, ?)
                ON CONFLICT (source_event_id) DO NOTHING
                """,
                item.eventId(), item.originalAmount(),
                item.rate(), item.rateSnapshotId());

            if (inserted == 0) {
                // Production: re-verify stored payload/hash/version
                // so differences between replays are never masked.
            }
        }
    };
}
```

Corresponding table (PostgreSQL):

```sql
CREATE TABLE imported_invoice_rate (
    source_event_id VARCHAR(128) PRIMARY KEY,
    original_amount NUMERIC(18, 2) NOT NULL,
    applied_rate NUMERIC(20, 8) NOT NULL,
    rate_snapshot_id VARCHAR(128) NOT NULL
);
```

`ON CONFLICT DO NOTHING` only prevents **duplicate event ID inserts**; it does not prove equivalent output. For financial workflows, compare fingerprints/versions or use a ledger and raise conflict errors when matching IDs carry differing payloads. Code is an integration example requiring reader/job wiring, DB tests, and validation—not an app ready to run as-is.

## 9. Why Does retryLimit Not Bound All Network Requests?

A Spring Batch retry policy applies only to **the step's retry context where it is configured**. Other retry layers can exist:

```text
HTTP client SDK retries up to 2 attempts
    × Spring Batch retryLimit(3)
    × Broker redelivery up to 4 deliveries
    × Job restart if FAILED
```

Along a prolonged failure path, one operation can be called **more than** `3` times, or even more than `2×3×4` depending on items/chunks, skip scans, and restarts. `retryLimit(3)` is not a job-wide, cluster-wide, or cross-restart durable quota.

Assign **the retry-owning layer**:

| Layer | What It Can Control | What It Does Not Automatically Control |
| --- | --- | --- |
| Java `HttpClient` / HTTP client SDK | Socket/request timeouts, SDK retries if enabled | Spring Batch checkpoints |
| Spring Batch `FaultTolerantStepBuilder` | Per-item/exception retries inside the step | Broker delivery and job restarts |
| JMS/AMQP broker | Consumer redelivery/TTL/DLQ per broker | Business idempotency |
| Scheduler/`JobOperator` | Restarting/launching executions | Atomic commits across external non-DB systems |
| Remote API | Server idempotency keys and status lookup | Client retry budget |

**A sound operational plan** bounds total attempts, queue depths, worker concurrency, and job duration rather than tweaking one knob.

## 10. Network Timeouts in ItemReader: Beware of Dropped Rows and Cursors

HTTP read failures can occur in `ItemReader.read()`. Unlike processors, readers must preserve source position when reads fail.

Anti-pattern:

```java
// ANTI-PATTERN: item already consumed before request fails.
Invoice item = delegate.read();       // already advanced source
validateOrFetchRemoteData(item);       // network timeout
return item;
```

If `read()` retries immediately, the next call may fetch **the next item**, silently dropping the consumed item. This is especially hazardous for file streams, cursors, paging without deterministic sorting, or offset-based remote feeds.

Necessary conditions:

1. Data sources or snapshots must remain sufficiently immutable for restarts.
2. Readers must implement `ItemStream` checkpoints or reliable seek/replay positioning.
3. When paging an API, use deterministic sorting / continuation tokens and verify token durability; pages can shift as upstream updates.
4. If a reader throws after advancing, design buffering or position rollback rather than expecting retries to fix it.
5. Shared readers in multi-threaded steps must be thread-safe; network retries never fix cursor races.
6. Dropped JDBC cursor connections may require reopening the reader/transaction, not merely calling `read()` on a broken handle.

**Never catch a timeout and return `null` from `ItemReader`.** In Spring Batch, `null` signals end of input, causing the step to finish early with missing data.

## 11. Timeouts in ItemProcessor: Read-Only vs. Mutating Source Data

Processors calling HTTP GET are usually easier to retry than writers calling POST, yet one issue remains: **result reproducibility**.

Suppose a rate lookup service does:

```text
Attempt #1: GET /rate/USD → server fetches rate 1.1000
Response timeout
Attempt #2: GET /rate/USD → new rate 1.1200
Step finishes with rate 1.1200
```

No duplicate effect occurred on the HTTP server, yet batch results depend on retry timing. If the job restarts hours later, the same invoice can receive a different rate.

Solutions:

- Call endpoints **keyed by snapshot/date/version** instead of "latest rate."
- Record `rateSnapshotId` in `JobParameters`/`ExecutionContext` or an immutable manifest.
- Cache results cleanly by business key/snapshot.
- Validate response integrity before writing.
- If the snapshot is missing, fail/quarantine rather than silently falling back to newer data.

For HTTP GET returning snapshot-consistent data, timeouts can retry via `RetryableRateLookupException`. For non-snapshot GETs where business rules require exact reproducibility, fix source architecture before scaling workers.

## 12. Timeouts in ItemWriter: When to Reconcile Instead of Retry?

The writer is usually where the largest **side effects** live: DB inserts, balance updates, order-creation APIs, or event publishing.

### Case A — JDBC Update Failed and Transaction Definitely Rolled Back

If the driver/transaction manager confirms the chunk transaction rolled back, retrying in a **fresh valid transaction** can be considered for transient errors with an idempotent writer. Never keep issuing SQL on an aborted PostgreSQL transaction.

### Case B — Lost Response Right After DB COMMIT

```mermaid
sequenceDiagram
    participant B as Batch worker
    participant D as PostgreSQL
    participant R as JobRepository
    B->>D: Business writes in chunk
    B->>D: COMMIT
    D->>D: Commit succeeded
    D--xB: Commit ACK lost due to network timeout
    Note over B: Unknown whether commit succeeded
    B->>R: Step reports error / metadata may be un-updated
    Note over B,R: Restart may re-read the same event
```

This illustrates **where two systems/commit boundaries can differ**, not a single universal transaction sequence for all `JobRepository` and DB configs. When business DB and `JobRepository` share a resource, failure semantics differ; always verify with integration tests.

With uncertain outcomes, retries should **look up the business event ID / unique key** and behave idempotently:

- If the effect already committed with the same payload: treat the write as applied; do not run twice.
- If no effect exists: execute per business contract.
- If the key exists with a different payload: raise a conflict; never silently insert or overwrite.
- If consistent lookup is impossible: stop / move to reconciliation state without guessing.

### Case C — Side-Effecting HTTP POST

A `POST /payments` request may already have debited funds on the server. If the client times out before receiving the response, **retrying POST with a new request ID can charge twice**.

You need a durable idempotency key and status lookup or provider-verified same-key retry protocol. If the provider lacks support, the workflow must persist an unknown state and reconcile manually or via a dedicated API.

### Never Wrap Every Write in REQUIRES_NEW

`@Transactional(propagation = REQUIRES_NEW)` per write can commit business data before the chunk transaction/reader checkpoint commits. After a crash, Batch replays items and duplicates side effects. Use independent transactions only under explicit contracts—never as a "cure" for network timeouts.

## 13. Pattern for POST with Idempotency Keys: Never Retry Blindly

Java 17 example illustrating a **side-effecting request**, completely distinct from the read-only GET in section 7.

```java
package com.example.batch.networkretry;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;

// HTTP client boundary example only; not a complete ItemWriter.
public final class PaymentApiClient {

    public static class PaymentOutcomeUnknownException
            extends RuntimeException {
        public PaymentOutcomeUnknownException(
                String paymentKey, Throwable cause) {
            super("Payment outcome unknown; reconcile key=" + paymentKey,
                    cause);
        }
    }

    private final HttpClient client;

    public PaymentApiClient(HttpClient client) {
        this.client = client;
    }

    public String submitOnce(
            String stablePaymentKey,
            String canonicalJsonBody) {

        HttpRequest request = HttpRequest.newBuilder(
                        URI.create("https://payments.example.invalid/v1/payments"))
                .timeout(Duration.ofSeconds(5))
                .header("Content-Type", "application/json")
                .header("Idempotency-Key", stablePaymentKey)
                .POST(HttpRequest.BodyPublishers.ofString(
                        canonicalJsonBody))
                .build();

        try {
            HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

            // API-dependent: 200/201/202 carry distinct contracts.
            if (response.statusCode() == 200
                    || response.statusCode() == 201) {
                return response.body();
            }
            if (response.statusCode() == 202) {
                // Accepted, not necessarily finished processing.
                throw new PaymentOutcomeUnknownException(
                        stablePaymentKey, null);
            }
            // 409 or 5xx also requires checking API contract before resending.
            throw new IllegalStateException(
                    "Payment response requires explicit handling: "
                    + response.statusCode());
        } catch (HttpTimeoutException ex) {
            // Do not resend POST inside this catch block.
            throw new PaymentOutcomeUnknownException(
                    stablePaymentKey, ex);
        } catch (IOException ex) {
            // Request may already have been sent; fail to unknown state.
            throw new PaymentOutcomeUnknownException(
                    stablePaymentKey, ex);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new PaymentOutcomeUnknownException(
                    stablePaymentKey, ex);
        }
    }
}
```

**This snippet illustrates risk boundaries, not a production payment client:**

1. `payments.example.invalid` is merely a placeholder; a real API must have a verified idempotency contract.
2. Never log raw payment keys if they contain PII/secrets; the example puts the key in the exception for clarity, while production should log hashed/correlated IDs with access controls.
3. Status 202 `Accepted` **is not final success**; you must track async job/payment completion.
4. For `409`/`5xx`, do not assume failure; consult the provider contract to know whether to look up or retry with the same key.
5. Catching `IOException` here **does not retry**, because even a socket reset can happen after the server commits.
6. On timeout, **query status by key** (e.g., provider-supported GET status endpoint) or route the request to a durable reconciliation workflow.
7. Idempotency keys must persist long-term and be reused when `JobExecution` changes.
8. Providers must deduplicate by key **and** payload; if the same key carries a different payload, never accept the prior result as an equivalent retry.
9. Never configure `.retry(PaymentOutcomeUnknownException.class)` in a Batch Step unless a valid reconciliation/idempotent replay policy is already in place.
10. Payment side effects should avoid living directly inside a chunk writer when an outbox + dedicated worker can isolate them.

## 14. Transactional Outbox: Avoiding Lost or Duplicate Side Effects Between DB and HTTP

If a business transaction must both save an invoice and trigger a payment or notification, the DB transaction **does not span** the HTTP server. The *transactional outbox* pattern durably records the intent to send:

```mermaid
flowchart TD
    B["Spring Batch chunk TX"] --> T["Single business DB transaction"]
    T --> D[("invoice_import")]
    T --> O[("outbox_payment_request<br/>UNIQUE(paymentKey)")]
    O --> P["Outbox publisher / payment worker"]
    P --> API["External payment API<br/>Fixed Idempotency-Key"]
    API --> ACK{"Response received?"}
    ACK -->|Final success| DONE["Persist status APPLIED"]
    ACK -->|Timeout/202| RECON["Lookup status / reconciliation"]
    ACK -->|Permanent failure| FAIL["FAILED + alert / compensation"]
```

- Invoice data and the outbox event commit in **the same DB transaction**.
- A publisher reads the outbox post-commit and calls the API with a **stable idempotency key**.
- If the publisher crashes after the API succeeds yet before marking the outbox done, the publisher can resend **the same key**; the provider must genuinely deduplicate.
- When an API offers no idempotency, maintain `PENDING_RECONCILIATION` state plus reconciliation/compensation; an outbox alone does not create exactly-once semantics on an external server.
- Never turn remote chunking `ChunkResponse` into an ad-hoc outbox without preserving Spring Batch Integration correlation and step contribution aggregation.

An outbox decouples prolonged network outages from chunk transactions holding locks/connections. It is an **architectural choice**, not a feature enabled automatically by `.faultTolerant()`.

## 15. Backoff, Timeouts, and Deadlines: Budgeting Together

Retries determine not only **how many attempts**, but also total duration workers hold resources.

Suppose:

- Each HTTP request has a 3-second timeout.
- `retryLimit(3)`: max three attempts including the first.
- Exponential backoff has **planned** delays of 200 ms, 400 ms (no jitter).
- Processing/rollback/chunk overhead is roughly 300 ms total.

If all three attempts time out:

```text
Request timeouts = 3 × 3,000 ms = 9,000 ms
Backoff          = 200 + 400 ms =   600 ms
Overhead         =                 300 ms (assumed)
--------------------------------------------------
Estimated total  =               9,900 ms
```

**This is not a hard upper bound**: scheduling, connection acquisition, queue waits, reader reprocessing, and server behavior can make wall-clock duration differ.

### Table of Distinct Limits

| Parameter | Controls | Does Not Control |
| --- | --- | --- |
| Connect timeout | Connection establishment time | Server processing after connect |
| Request/read timeout | Request/response wait in HTTP client | Total attempts across the job |
| `retryLimit` | Attempts in Step's retry context/item | Total attempts across client/broker/restarts |
| `backOffPolicy` | Delay before Step retries | A hung in-flight request timeout |
| Chunk transaction timeout | Transaction duration per transaction manager | Responses/commits in external remote APIs |
| Overall deadline | Business time budget for whole operation | Side effects without cancellation/idempotency |
| Broker redelivery delay | Message redelivery delay | Retries inside Batch processor |

A 5-second SLA requirement **will not fit** a configuration that can spend nearly 10 seconds on HTTP and backoff alone. Reduce attempts/timeouts or move to durable async/reconciliation instead of keeping workers waiting.

### Backoff with Jitter

`ExponentialRandomBackOffPolicy` (Spring Retry 2.x) spreads delays across workers. When many partitions hit 503 simultaneously, jitter reduces *thundering herds*. However, jitter is neither a deadline nor an automatic `Retry-After` parser; exact rate-limit compliance requires integrating a server-hint policy.

### Avoid Holding DB Transactions Open Too Long

If `ItemProcessor` calls an API with a 30-second timeout **inside a chunk transaction**, workers may hold connections/transactions far longer than expected depending on wiring. For large workloads, consider batch prefetching/enrichment, source snapshots, or splitting stages to eliminate needless transaction hold times.

## 16. Retrying After Timeouts in Multi-Threaded Steps

When `TaskExecutor` runs multiple chunks in parallel:

```mermaid
flowchart LR
    T["Multi-threaded Step"] --> A["worker-1<br/>chunk A"]
    T --> B["worker-2<br/>chunk B"]
    T --> C["worker-3<br/>chunk C"]
    T --> D["worker-4<br/>chunk D"]
    A --> API[("Rate API")]
    B --> API
    C --> API
    D --> API
    API -. "HTTP timeout 503" .-> B
    API -. "Read timeout" .-> C
    B --> RET1["Backoff + retry context B"]
    C --> RET2["Backoff + retry context C"]
```

- One chunk retrying does not roll back other chunks.
- If all 20 workers time out together during an API outage, combined retries can **overload the recovering API a second time**.
- `RetryContextCache` inside worker JVM memory is not a durable attempt counter across restarts.
- Java's `HttpClient` can be shared to leverage connection pooling if configured safely, while per-request state and idempotency keys remain independent.
- Shared readers must be thread-safe to avoid checkpoint races; network retries cannot fix reader bugs.
- Worker threads stay occupied during backoff or HTTP waits, reducing useful throughput.
- Cap concurrency before raising timeouts/retry budgets; monitor DB pools, executor queues, and downstream P95 latency.

### Why Adding Workers Does Not Guarantee Improvement?

If an API caps traffic at 50 requests/second, scaling from 10 to 100 workers increases rate limits and timeouts. Each worker then retries, generating even more traffic. The fix is normally **cluster-wide rate limiting**, queues/backpressure, fixed snapshots/caches, and circuit breakers—not widening the thread pool.

## 17. Partitioning and Retry: Separating Worker Failures from Job State

With partitioning, each partition gets its own `StepExecution`. When partition 3 times out:

- Partition 3 retries per its worker step policy.
- Partitions 1/2/4 may already have committed and completed.
- The manager aggregates statuses; one failed partition can fail the step/job per configured flow.
- Restarts rely on stable partition names and `ExecutionContext`; outputs must be idempotent if a partition re-runs.
- If a timeout occurs after business commit yet before partition metadata updates, reconciliation may be needed before replay.

**Never use `stepExecutionId` as an event idempotency key**: a new execution after restart changes the ID. Use `sourceSystem + sourceEventId + businessVersion` matching your contract.

### Remote Partitioning

The manager can time out waiting for an old worker's result. If the manager re-dispatches the partition while the old worker **is still running**, two workers can race on the same data, metadata, and side effects. Enforce proper ownership/leases/fencing or dispatcher contracts alongside idempotent writers.

An `OptimisticLockingFailureException` in `JobRepository` is never fixed by HTTP retries or raising `retryLimit`. It can signal two processes updating the same `StepExecution`; trace the orchestration root cause.

## 18. Remote Chunking: Network Timeout Does Not Prove Unwritten Chunks

The manager sends `ChunkRequest`s via a broker. Workers receive requests, process and write to the database, then emit `ChunkResponse`/ACK per transport.

```mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Broker
    participant W1 as Worker A
    participant D as Business DB
    participant W2 as Worker B
    M->>Q: ChunkRequest #42
    Q->>W1: Deliver #42
    W1->>D: Write and COMMIT
    D-->>W1: Commit OK
    Note over W1: Crash / lost network before reply
    Q->>W2: Redeliver #42 if broker policy permits
    W2->>D: Same business item keys
    D-->>W2: Idempotent no-op / verified effects
    W2-->>Q: ChunkResponse / ACK per transport contract
    Q-->>M: Correlated result
```

Three distinct types of "retries":

1. **Item retry:** Spring Batch/Spring Retry inside worker/step processing when configured.
2. **Broker redelivery:** Middleware redelivering unacknowledged messages per ACK/transaction policy.
3. **Job restart:** `JobRepository` launching a new `JobExecution` for a restartable `JobInstance`.

`retryLimit(3)` inside a worker **does not limit** broker redeliveries or job restarts. Bound each layer and monitor aggregate load.

### Never ACK Early

If a broker request is ACKed before the business write commits and reply delivery is ensured, a worker crash can prevent redelivery and **drop the chunk**. Conversely, late ACK after DB commit can duplicate work on worker crash. This is why standard designs rely on **at-least-once delivery + idempotent effects**, rather than assuming messaging and database commit atomically together.

### DLQ Does Not Make the Job Succeed

Poison chunks with permanent errors need max delivery attempts and DLQ/quarantine. However, when a request lands in a DLQ, the manager still needs failure/recovery signaling; never silently treat the chunk as completed. Verify reply correlation, transactions, and `StepExecution` status for your Spring Batch Integration version.

## 19. Uncertain Database Commit Outcomes: The Most Severe Scenario

A transaction can pass through these timestamps:

```text
t0  BEGIN
t1  Business INSERT/UPDATE
t2  COMMIT sent from client
t3  Database may commit
t4  Connection drops before client receives acknowledgment
t5  Batch logs an error, yet DB outcome may already be COMMITTED
```

In this case, **retrying SQL in a new transaction is not enough** because a commit may already have happened.

### Database Design Protecting Replays

```sql
CREATE TABLE applied_payment_event (
    source_system VARCHAR(64) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    payload_sha256 CHAR(64) NOT NULL,
    committed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (source_system, event_id)
);
```

The business transaction must tie a **marker/event unique key** to its effect in the exact same transaction:

```text
BEGIN;
  INSERT applied_payment_event(key, hash)
    ON CONFLICT DO NOTHING

  IF key newly inserted:
      perform business write inside SAME transaction
  ELSE:
      compare stored hash
      if same hash → no-op / return previous outcome
      if different hash → FAIL conflict
COMMIT;
```

This is **pseudocode**, not runnable PL/pgSQL syntax. Handle unique-key races, transaction isolation, and hash equivalence; if the marker commits separately before the business effect, replays can drop the effect.

If writing across multiple databases/APIs, use outboxes, sagas, or endpoint idempotency. A unique key in one database cannot make commits atomic across external systems.

## 20. Classifying Network Timeouts by Side-Effect Risk

| Error Signal | Read-Only GET / Snapshot | DB Business Write | HTTP POST Payment |
| --- | --- | --- | --- |
| Connect timeout before request per client proof | Bounded retry | Retry only after verifying transaction/resource | May retry same key per provider contract |
| Read timeout after sending | Retry GET if data is consistent | Outcome may be unclear | **Outcome uncertain**, lookup/dedup |
| HTTP 429 | Retry after `Retry-After`/quota | Depends on business service | Only if idempotent and provider allows |
| HTTP 503/504 | Retry GET if read-only | Does not prove rollback by default | Check key/status before resending |
| HTTP 400/422 | Usually non-retryable | Fix payload/schema | Usually non-retryable |
| TLS certificate/hostname error | Fail configuration | Fail configuration | Fail configuration |
| Prolonged DNS failure | Investigate infra; avoid storm | Investigate infra | Never retry POST blindly |
| Thread interrupted / job STOP | Controlled stop | Transaction rolls back if applicable | Reconcile in-flight requests |
| Lost DB COMMIT ACK | N/A | **Lookup by business ID** | Same if payment API confirmation is ambiguous |
| Lost remote worker reply | N/A | Idempotent effect + correlated reply recovery | Do not equate with Step retry |

**Important:** `503` does not guarantee the server skipped the request; it is merely an HTTP signal. For side effects, rely on API contracts/idempotency, not isolated status codes.

## 21. Observability: Log Enough to Know Whether to Retry or Reconcile

Useful logs for network timeouts should include:

- `jobName`, `stepName`, `jobExecutionId`, `stepExecutionId`.
- `phase=READ/PROCESS/WRITE/MESSAGING`.
- `operation=RATE_LOOKUP/PAYMENT/DB_COMMIT`.
- `eventKeyHash` or idempotency correlation instead of raw PII.
- `requestAttempt` and `retryLayer` (http-client, batch-step, broker, scheduler).
- `exceptionFamily`, HTTP status/SQLSTATE if available.
- `connectTimeoutMs`, `requestTimeoutMs`, `elapsedMs`.
- `outcome=NO_EFFECT/COMMITTED/UNKNOWN` **only when supported by evidence**.
- `decision=RETRY/NO_RETRY/RECONCILE/FAIL/DLQ`.
- `workerId`/host/partition, plus `correlationId` for remote chunking.

Example application structured logs:

```text
WARN job=invoiceImport step=rateEnrichment phase=PROCESS
     operation=RATE_GET eventKeyHash=...
     attempt=2 elapsedMs=3000 exception=HttpTimeoutException
     outcome=UNKNOWN_REMOTE_READ decision=BACKOFF_RETRY

ERROR job=paymentStep phase=WRITE operation=PAYMENT_POST
      eventKeyHash=... attempt=1 exception=HttpTimeoutException
      outcome=UNCERTAIN decision=RECONCILE

INFO job=paymentStep phase=WRITE operation=PAYMENT_RECONCILE
     eventKeyHash=... outcome=ALREADY_APPLIED decision=NOOP
```

These fields are **instrumentation examples**, not formats emitted automatically by Spring Batch.

### Valuable Metrics

| Metric | Explanation |
| --- | --- |
| `network_timeout_total` by operation/phase | Separates read APIs from write APIs |
| `retry_attempt_total` by layer | Detects retry amplification |
| `retry_exhausted_total` | Retry budget exhausted |
| `outcome_uncertain_total` | Cases needing reconciliation |
| `reconcile_success_total` / backlog | Ability to resolve indeterminate states |
| `http_client_latency_p95/p99` | Tunes timeouts and deadlines |
| `chunk_duration_p95` | Impact of retries/backoff on transactions |
| `db_pool_pending`, `db_lock_wait` | DB bottlenecks under scale |
| `broker_redelivery_total`, `dlq_depth` | Messaging failures, kept separate from Step retries |
| `duplicate_effect_conflict_total` | Detects improper reuse of idempotency keys |

Never attach `eventId`, `jobExecutionId`, `stepExecutionId`, or per-request idempotency keys as Prometheus metric labels due to extreme cardinality. Store them in access-controlled structured logs/traces.

**Never treat `rollbackCount` as equal to network retries.** Rollbacks can come from retries, skip scans, or other errors; HTTP clients/brokers also have independent retries.

## 22. Runbook for Handling Network Timeouts in a Running Job

Recommended operational procedure:

1. **Identify the operation:** Read-only GET, DB writer, payment POST, or broker ACK/reply?
2. **Pinpoint failure timing:** Connect, send, response, DB COMMIT, or message reply?
3. **Gather evidence:** Stack trace, root cause, HTTP status/SQLSTATE, correlation key, DB/API state, and server logs if available.
4. **Determine side-effect status:** Definitely did not occur, definitely committed, or **indeterminate**?
5. **Classify:** Retryable idempotent, permanent failure, or uncertain outcome requiring reconciliation.
6. **Inspect quotas:** `retryLimit`, backoff, HTTP client retries, broker redeliveries, concurrency, overall deadline.
7. **Verify idempotency:** Are business keys stable across restarts, and does the server durably enforce keys?
8. **Decide action:** Retry in a valid transaction, reuse already-applied result, quarantine/fail, or enter a durable reconciliation workflow.
9. **Reconcile:** Source snapshot vs. business DB rows, external non-DB side effects, `StepExecution` metadata, and pending messages.
10. **Prevent recurrence:** Tune timeouts, rate limits, concurrency, circuit breakers, alerts, and fault-injection tests.

Never **delete `JobRepository` metadata**, alter `VERSION`, or force `COMPLETED` to bypass indeterminate states. Never purge pending messages before reconciling DB effects.

### An Illustrative Scenario

```text
Incident: POST /payments hits read timeout after 5 seconds
Log: paymentRequestId=PAY-42
Provider API: GET status by idempotency key → COMPLETED
Local database: outbox still PENDING
Action: Record provider outcome, mark outbox APPLIED
        in an internal transaction; do NOT POST a second time
```

If the provider only returns `PROCESSING`, the payment cannot yet be considered complete. Keep polling or alert per timeout/SLA—never resend under a new ID.

## 23. Controlled Failure Testing

**Lab A — Connect timeout.** Point to an intentionally unreachable test endpoint. Configure `HttpClient.connectTimeout` and `HttpRequest.timeout`, verifying actual exceptions thrown on your JDK/OS rather than assuming identical classes across all environments.

**Lab B — Read timeout for safe GET.** Use a mock HTTP server that accepts requests and sleeps past the request timeout without side effects. Set `retryLimit(3)` and fixed/exponential backoff; confirm at most three attempts per Step policy and the writer commits output only once.

**Lab C — RetryLimit and budget.** Use a 3-second request timeout, limit 3, and 200/400 ms backoff. Compute planned delay and measure actual step duration. Tune so SLAs are respected.

**Lab D — HTTP 429/503.** Have a test server return `429 Retry-After: 2` and `503` on schedule. Prove standard `backOffPolicy` does not read the header automatically; build a server-hint-aware policy or move retry to the proper client/workflow layer.

**Lab E — POST succeeds yet response is lost.** Mock a payment server writing the effect and closing the socket before responding. Do not blindly retry POST; use stable keys and status lookup to detect `ALREADY_APPLIED`.

**Lab F — POST same key with different payload.** Resend the same `Idempotency-Key` with a new amount. Server/mock must raise a conflict; client/Batch must never treat this as an equivalent retry.

**Lab G — Ambiguous JDBC COMMIT.** In an isolated test environment, simulate connection loss around commit time. After the client sees the failure, query DB by business event key to verify commit vs. rollback; the writer must handle replay safely.

**Lab H — Reader advancement.** Write a custom reader consuming an item then throwing a timeout. Observe the dropped item if `read()` retries without resetting the cursor. Fix with snapshots/offsets and test restarts.

**Lab I — Fixed source version.** Have GET return changing rates across retries. Observe inconsistent output; switch to a `snapshotId` endpoint and reconcile across restarts.

**Lab J — Parallel workers and rate limits.** Run 1/4/8/16 workers against a simulated API quota. Compare fixed vs. jitter; measure `429`s, timeouts, useful throughput, real request counts, and queue depth.

**Lab K — Remote chunking lost reply.** Worker commits DB and crashes before ACK/reply. Broker redelivers; outputs remain deduplicated via idempotent writer, and manager recovers replies per contract.

**Lab L — Stacked retry layers.** Enable 2 client retries, 3 Spring Batch attempts, and broker redelivery tests. Record real downstream request counts; designate one retry-owning layer and cap total load.

**Lab M — Restart after unclear outcome.** Force job `FAILED` after business outputs committed some items. Restart the same `JobInstance` on an immutable snapshot; reconcile event keys ensuring zero missing or duplicate data.

### Pre-Production Checklist

- [ ] Distinguished **connect**, **send**, **read/response**, and **commit/reply** timeouts.
- [ ] Never assumed "timeout = server did not commit."
- [ ] HTTP GET retried only when genuinely read-only and source data is sufficiently stable.
- [ ] Side-effecting POSTs carry stable idempotency keys with verified provider contracts.
- [ ] Reconciliation/status lookup exists for uncertain outcomes.
- [ ] Retry whitelist uses operation-specific domain exceptions rather than catching and retrying all `IOException`s.
- [ ] `retryLimit`, backoff, connect/request timeouts, and overall deadlines align.
- [ ] No uncontrolled retry stacking across client, Spring Batch, broker, and scheduler.
- [ ] Reader preserves position across failures and restarts; input snapshots are immutable.
- [ ] Writer enforces unique business keys/hashes without masking payload conflicts.
- [ ] DB transactions and external non-DB side effects are separated via outboxes/idempotency where needed.
- [ ] Worker concurrency caps and cluster-wide rate limits are enforced.
- [ ] Tested lost responses after commit, crash/restart, broker redelivery, and quality gates.
- [ ] Metrics/logs track timeouts, attempts, unknown outcomes, and reconciliation.

## 24. References

- [Spring Batch 5.2 — Configuring Retry Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/retry-logic.html)
- [Spring Batch 5.2 — Chunk-Oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html)
- [Spring Batch 5.2 — Batch Processing and Transactions](https://docs.spring.io/spring-batch/reference/5.2/transaction-appendix.html)
- [Spring Batch 5.2 — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html)
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html)
- [Spring Batch 5.2.6 — FaultTolerantStepBuilder API](https://docs.spring.io/spring-batch/docs/5.2.6/api/org/springframework/batch/core/step/builder/FaultTolerantStepBuilder.html)
- [Spring Batch 5.2 — Spring Batch Integration](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration.html)
- [Java 17 — java.net.http.HttpClient API](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java 17 — HttpRequest.Builder.timeout API](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html)
- [Java 17 — HttpTimeoutException API](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpTimeoutException.html)
- [Spring Retry 2.x — ExponentialRandomBackOffPolicy](https://docs.spring.io/spring-retry/docs/2.0.x/apidocs/spring.retry/org/springframework/retry/backoff/ExponentialRandomBackOffPolicy.html)
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
- [PostgreSQL — INSERT ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html)

> **Version & Scope Note:** Code uses **Spring Batch 5.2.x**, Spring Retry 2.x, and Java 17 `HttpClient`. HTTP examples use domain exceptions/placeholder URLs that must be replaced with real endpoint contracts, proper TLS/auth/serialization/URL encoding, and testing against version-matched datasources, transaction managers, brokers, and HTTP client libraries. Timeout/auto-retry mechanics vary across clients/proxies; never copy an exception mapping into a payment API without verifying provider semantics. Numerical/timing tables and failure scenarios illustrate design concepts, **not measured benchmarks**.

**Remember:** **A network timeout only means the client did not receive a result on time; it never proves the server did not process or commit.** For pure reads against immutable snapshots, bounded retries via `retryLimit` + backoff + deadline work well. For DB commits or side-effecting HTTP POSTs, verify the outcome and enforce **business idempotency keys/unique constraints, reconciliation, or outboxes** before replaying. When scaling Spring Batch across threads, partitions, and remote workers, bound **all stacked retry layers**, not just a single exception class.
