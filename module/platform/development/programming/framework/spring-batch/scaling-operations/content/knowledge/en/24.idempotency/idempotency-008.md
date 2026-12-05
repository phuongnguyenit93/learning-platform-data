# Retrying Operations Without Creating Duplicate Side Effects in Spring Batch

> **Chapter:** Idempotency
>
> **Module:** SPRING_BATCH_SCALING_OPERATIONS — Scaling Spring Batch for high-volume workloads via multi-threaded steps, parallel steps, partitioning, and distributed models; while measuring bottlenecks, ensuring thread safety, retry/restart behavior, and selecting resource-fit architectures. This lesson focuses on **how to retry the same operation without executing its business effect twice**.

When processing high-volume data, **a failed attempt does not mean an operation caused no side effects**. A worker may have already written to a ledger, sent a payment command, or published a message successfully, yet lost the response before saving its checkpoint. Simply retrying with a fresh request risks double-charging, generating two invoices, or sending duplicate notifications. The goal is to make retries **verifiable and recoverable**, not to eliminate retries altogether.

## Learning objectives

After this lesson, you will be able to:

1. Distinguish **operation**, **attempt**, **side effect**, **acknowledgement**, and **final outcome**; explain why timeouts produce an **unknown** state.
2. Choose an **idempotency key** grounded in business meaning that stays stable across retries, rollbacks, restarts, and message redeliveries.
3. Design safe database operations with **unique constraints, transactions, and payload validation**, avoiding in-memory check-then-act races.
4. Build a **durable operation intent → dispatcher → target system → reconciliation** flow for APIs outside Spring Batch transactions.
5. Configure selective retries, backoff, and concurrency bounds while avoiding nested retries that multiply side effects.
6. Test **crash windows**, two workers handling the same operation, payload mutations, uncertain outcomes, and post-restart replays.

## 1. One operation, potentially many attempts

Suppose a customer requests transferring 250,000 VND from wallet A to wallet B. Business rules define one operation:

~~~text
operationId  = "TRANSFER-2026-000123"
tenantId     = "tenant-A"
fromWallet   = "wallet-01"
toWallet     = "wallet-02"
amountMinor  = 250000
currency     = "VND"
~~~

A worker calls a money-transfer service. The service receives the request and completes the transfer, yet the response is lost:

~~~mermaid
sequenceDiagram
    participant W as Batch worker
    participant G as Transfer API
    participant D as Gateway ledger
    W->>G: Transfer(operationId=TRANSFER-000123)
    G->>D: Record transfer
    D-->>G: COMMIT succeeded
    G--xW: Response lost
    Note over W: Worker sees only a timeout
    W->>G: Retry with SAME operationId / idempotency key
    G->>D: Look up stored operation state
    D-->>G: Already completed; do not transfer twice
    G-->>W: Return existing result
~~~

If a retry generates a fresh `operationId`, the gateway treats it as a **second transfer request**. Conversely, if the gateway stores state by key and validates payloads, multiple deliveries return the same result without triggering another transfer.

### Vocabulary to distinguish

| Concept | Meaning | Example |
| --- | --- | --- |
| **Business operation** | A domain action with a defined identity | Transfer `TRANSFER-000123` |
| **Attempt** | One execution/invocation of the target system | HTTP call #1, #2, #3 |
| **Side effect** | State mutation outside the current function | Deduct balance, write ledger, create invoice, send email |
| **Commit** | Durable boundary taking effect within a transaction | Gateway posts ledger entry |
| **ACK/response** | Signal observed by caller or broker | HTTP 200 or broker ACK |
| **Retry** | Repeating an attempt after failure | Calling again with the same key |
| **Restart** | Spring Batch creating a new execution of a failed/stopped `JobInstance` | `JobOperator.restart(...)` |
| **Reconciliation** | Querying/verifying actual target state | Querying transaction by operation ID |

**Never equate "caller received an exception" with "side effect failed".** Network exceptions can happen after the target commits. That is why idempotency must reside in **the system authoritative for executing the effect**, or be proven via an atomic transaction shared with it.

## 2. Defining "no duplicate side effects" as an invariant

For transfers, an invariant might state:

~~~text
For each (tenantId, operationId):
  accepted transfer-effect writes <= 1

If the same operationId reappears with the same payload:
  return the existing outcome or continue tracking in-flight state;
  DO NOT create a new transfer.

If the same operationId appears with a different payload:
  raise a conflict; DO NOT arbitrarily pick the latest version.
~~~

In models supporting cancellations/refunds, *refunding* is **a separate operation with its own identity**, referencing the original operation. Never use offsetting entries as an excuse to treat two duplicate captures as harmless.

### Idempotency is more than "one row in the DB"

- You might have **one order row** while two confirmation emails went out.
- You might have **one invoice row** while two payment requests hit the PSP.
- A broker might deliver twice while the ledger records one entry: **duplicate delivery, single effect**.
- A writer might run `ON CONFLICT DO NOTHING` when the same key carries a differing amount: no second row appears, yet **data corruption is masked**.

Design must account for **every side effect** of an operation, not merely the table written directly by Spring Batch.

## 3. Gaps that make retries dangerous

Suppose a worker both writes to a database and calls an API:

| Failure point | Batch database | Target system | What does caller know? | Risk on retry |
| --- | --- | --- | --- | --- |
| Before sending request | Checkpoint unchanged | No effect yet | Connection error pre-send | Safe to retry |
| Request sent, no response received | Possibly uncommitted | **Unknown** whether processed | Timeout | **Double effect** if sent as a fresh unkeyed request |
| Target committed, response lost | Checkpoint may be stale | Effect already occurred | Sees timeout only | Replay triggers a second effect if target is not idempotent |
| DB writer writes in tx then rolls back | Metadata usually rolls back in matching tx | DB row uncommitted | Writer failed | Safe to retry if all effects share the tx |
| Checkpoint advanced, external effect not durable | Moved past item | Effect missing | Job believes item finished | **Lost operation** without durable pending state |
| Business DB commits before broker ACK | Result recorded | Effect occurred | Broker unaware | Broker redelivers request; dedup required |

### Transaction lesson

`@Transactional` does not magically create a distributed transaction spanning **HTTP APIs, SMTP, message brokers, and independent datasources**. In a chunk-oriented step, the transaction manager guards only enlisted resources; out-of-scope effects still require idempotency and reconciliation.

~~~mermaid
flowchart TD
    A["Batch reads item and determines operation"] --> B["Write durable intent in DB transaction"]
    B --> C["Commit intent"]
    C --> D["Dispatcher sends same idempotency key"]
    D --> E{"Gateway returns outcome?"}
    E -- "Success" --> F["Save CONFIRMED"]
    E -- "Timeout / uncertain" --> G["Save UNKNOWN / pending reconciliation"]
    E -- "Explicit permanent error" --> H["Save FAILED_FINAL per rules"]
    G --> I["Query gateway state by operation key"]
    I --> F
    I --> G
~~~

**Never mark an operation `CONFIRMED` merely because the client finished sending a request.** Confirmed state must rest on target evidence or a trustworthy idempotency contract.

## 4. Choosing a domain-aligned idempotency key

The key must **be generated before the first attempt** and preserved across every replay path of that operation. Derive keys from business identity, not current worker timestamps.

| Candidate | Suitable? | Reason |
| --- | --- | --- |
| `(tenantId, transferId)` | Usually **yes** | Uniquely identifies a transfer operation |
| `(tenantId, invoiceId, captureType)` | Yes, if each invoice allows at most one capture of that type | Understand partial-capture rules |
| `UUID.randomUUID()` per attempt | **No** | Retries generate distinct identities |
| `StepExecutionId` | **No** as a business key | Worker receives a new ID on restart |
| `JobExecutionId` | **No** as a business key | `JobExecution` changes on restart |
| `chunkIndex` | **Insufficient** | Chunks span multiple operations; index shifts if input shifts |
| Message delivery tag | **No** | Broker may assign new tags on redelivery |
| Full payload hash | Auxiliary only | Two legitimate operations can share identical payloads |

### Deduplication scope must be explicit

A key `ORDER-42` could collide across two tenants. Example:

~~~text
namespace       = "billing"
tenantId        = "tenant-A"
operationType   = "capture"
businessId      = "PAY-42"
idempotencyKey  = "billing:tenant-A:capture:PAY-42"
~~~

If an order allows multiple valid captures (partial captures), the key needs a **dedicated capture operation ID**, not just order ID. Conversely, never embed `JobExecutionId` or timestamps into the key when re-running the same operation, as new keys open the door to duplicate side effects.

### Payloads must stay stable or conflicts must be caught

An idempotency key must accompany semantically unchanged payloads, for example:

~~~text
Key: tenant-A:CAPTURE:PAY-42
Payload v1: amount=250000 VND, beneficiary=wallet-01
Payload v2: amount=750000 VND, beneficiary=wallet-01
~~~

Never treat v2 as a "retry" of v1. The receiver must verify immutable fields (or a canonical payload fingerprint) and return a conflict. If business rules allow updating amounts, define a separate **modification operation** with an explicit version and identity.

## 5. Simplest approach: one database transaction and a unique operation key

When all critical side effects live within **a single database transaction**, enforce idempotency with a unique constraint:

~~~sql
-- PostgreSQL illustrative schema.
CREATE TABLE transfer_ledger (
    tenant_id      VARCHAR(80) NOT NULL,
    operation_id   VARCHAR(160) NOT NULL,
    source_id      VARCHAR(160) NOT NULL,
    amount_minor   BIGINT NOT NULL,
    currency       VARCHAR(3) NOT NULL,
    payload_hash   VARCHAR(128) NOT NULL,
    applied_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (tenant_id, operation_id)
);
~~~

Scenario:

1. Worker A inserts operation `PAY-42`.
2. Worker B also inserts `PAY-42` due to retry, broker redelivery, or partition overlap.
3. The database **unique constraint** allows only one row with that key to commit.
4. A worker encountering a duplicate inspects immutable fields; if identical, no-op cleanly; if different, raise a conflict.

Do NOT do:

~~~java
if (!repository.existsByOperationId(operationId)) {
    repository.insert(operation);
}
~~~

This is a **check-then-act race**: two workers can both read `false` before either inserts. In-JVM `synchronized` also cannot protect workers running in separate JVMs.

### Java example: atomic insert then duplicate verification

~~~java
import java.util.Objects;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

public record TransferOperation(
        String tenantId,
        String operationId,
        String sourceId,
        long amountMinor,
        String currency,
        String payloadHash) {}

@Service
public class TransferLedgerService {

    private final JdbcTemplate jdbc;

    public TransferLedgerService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(transactionManager = "businessTransactionManager")
    public void applyOnce(TransferOperation op) {
        int inserted = jdbc.update(
                """
                INSERT INTO transfer_ledger
                  (tenant_id, operation_id, source_id,
                   amount_minor, currency, payload_hash)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT (tenant_id, operation_id) DO NOTHING
                """,
                op.tenantId(), op.operationId(), op.sourceId(),
                op.amountMinor(), op.currency(), op.payloadHash());

        if (inserted == 1) {
            return; // First execution inside this transaction.
        }

        Boolean same = jdbc.queryForObject(
                """
                SELECT (source_id = ? AND amount_minor = ?
                        AND currency = ? AND payload_hash = ?)
                FROM transfer_ledger
                WHERE tenant_id = ? AND operation_id = ?
                """,
                Boolean.class,
                op.sourceId(), op.amountMinor(),
                op.currency(), op.payloadHash(),
                op.tenantId(), op.operationId());

        if (!Boolean.TRUE.equals(same)) {
            throw new IllegalStateException(
                    "Operation ID already exists with a different payload");
        }
        // Valid duplicate; do not apply side effect again.
    }
}
~~~

**Limitations of this example:** `TransferOperation` and `TransferLedgerService` should live in **separate `.java` files**. PostgreSQL `ON CONFLICT`, Java 17 text blocks, and `JdbcTemplate` are shown for illustration. `businessTransactionManager` must manage **the same datasource** as the ledger table, and `applyOnce` must be invoked through a Spring transaction proxy. If a service calls its own method via `this`, review proxy/self-invocation rules.

Under standard `READ COMMITTED` isolation, the duplicate-check query after `INSERT ... ON CONFLICT DO NOTHING` sees the committed row. When changing isolation levels or using distributed transactions, test concurrency and visibility on your target DBMS rather than assuming identical behavior everywhere.

**This example protects only the ledger write.** If code subsequently calls a debit API or sends an email, a unique DB row alone does not make the API or email idempotent. Never treat the snippet above as a complete payment solution.

## 6. Multiple side effects within one operation

An "order confirmation" operation might entail:

- Updating order status;
- Writing a ledger record;
- Publishing `OrderConfirmed`;
- Sending a confirmation email;
- Calling a partner service.

Deduplicating only the order update leaves the remaining steps exposed to duplication on retry.

~~~mermaid
flowchart TB
    O["Operation ORD-CONFIRM-42"] --> T["Single DB transaction"]
    T --> D1["Update order"]
    T --> D2["Insert ledger / audit"]
    T --> D3["Insert outbox event"]
    D3 --> P["Outbox dispatcher"]
    P --> B["Message broker"]
    B --> C["Consumer with inbox / dedup"]
    C --> E["Email/API with separate key if supported"]
~~~

### What does a transactional outbox protect?

An outbox writes the **intent to publish an event** inside the same database transaction as business mutations. When the chunk commits, the order, ledger, and outbox row become durable together. The dispatcher publishes events post-commit.

However, the dispatcher can crash **after publishing successfully, right before marking the row sent**. Thus an event may still be published twice; downstream systems need inboxes/idempotency or duplicate-safe handlers.

### When an external service lacks idempotency

For an out-of-transaction system **offering no status-lookup API**, you cannot guarantee exactly-once effects merely by adding a flag in your local database. Crashing after sending before receiving a response leaves the real effect uncertain.

Mitigation options include:

1. Negotiating idempotency keys and status-query APIs with the partner.
2. Persisting durable intent and routing uncertain cases to **manual review/reconciliation**.
3. Adopting bounded at-least-once or at-most-once semantics and **explicitly documenting the risk**, if business rules allow.
4. Designing compensating actions with separate identities without assuming compensation always succeeds instantaneously.

Never claim "exactly-once" end-to-end merely because Spring Batch committed a chunk or a broker advertises an exactly-once delivery mode.

## 7. Durable operation intent: never call APIs directly from a processor

In chunk-oriented processing, `ItemProcessor` can be re-invoked after rollbacks. Issuing **real money transfers, real emails, or live event publishes** inside a processor invites duplicate side effects.

A sounder architecture:

1. The processor builds a **pure data command** carrying a stable operation ID.
2. The writer saves the command into an **operation intent table** within the chunk transaction.
3. An independent worker dispatcher reads pending intents and calls external APIs with **the same idempotency key**.
4. Outcomes are recorded by confirmed status; timeouts trigger reconciliation.

### Architecture diagram

~~~mermaid
flowchart LR
    S["Spring Batch Reader"] --> P["Pure Processor<br/>builds command"]
    P --> W["Batch Writer"]
    W --> I[("Operation intent DB<br/>unique operation key")]
    I --> X["Dispatcher / claim"]
    X --> A["External API<br/>idempotency key"]
    A --> X
    X --> R[("Result / status ledger")]
    R --> Q["Reconciler / replay"]
    Q --> A
~~~

**Core principle:** The Batch commit guarantees **"intent to perform this operation will not be lost"**. The dispatcher ensures delivery attempts, while the target system and reconciliation determine **"whether the operation truly completed once"**.

## 8. Designing state transitions for external operations

An `operation_intent` table can track these states:

| Status | Meaning | Should it auto-retry? |
| --- | --- | --- |
| `PENDING` | Intent committed, not yet claimed | Yes |
| `IN_FLIGHT` | Claimed by a worker and actively calling | Do not blindly resend; check lease/fencing and provider idempotency |
| `CONFIRMED` | Reliable success confirmation from target | No |
| `UNKNOWN` | Request may have executed without certain response | **Query status first**, then retry with same key if contract allows |
| `RETRYABLE_FAILURE` | Confirmed transient failure | Yes, after backoff/`next_retry_at` |
| `FAILED_FINAL` | Clear terminal failure, unretriable | No auto-retry; route to review or remediation |

Never overload a single `processed` boolean across all situations. `processed=false` cannot distinguish "never sent" from "sent with lost reply".

### Illustrative PostgreSQL schema

~~~sql
CREATE TABLE operation_intent (
    tenant_id       VARCHAR(80)  NOT NULL,
    operation_id    VARCHAR(160) NOT NULL,
    operation_type  VARCHAR(80)  NOT NULL,
    source_version  VARCHAR(120) NOT NULL,
    source_id       VARCHAR(160) NOT NULL,
    payload_hash    VARCHAR(128) NOT NULL,
    amount_minor    BIGINT NOT NULL,
    currency        VARCHAR(3) NOT NULL,
    status          VARCHAR(30) NOT NULL,
    attempt_count   INTEGER NOT NULL DEFAULT 0,
    next_retry_at   TIMESTAMPTZ,
    lease_until     TIMESTAMPTZ,
    owner_token     VARCHAR(160),
    provider_ref    VARCHAR(200),
    last_error_code VARCHAR(100),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (tenant_id, operation_id),
    CONSTRAINT ck_intent_status CHECK (
        status IN ('PENDING','IN_FLIGHT','CONFIRMED',
                   'UNKNOWN','RETRYABLE_FAILURE','FAILED_FINAL')
    )
);

CREATE INDEX idx_intent_pending
    ON operation_intent (status, next_retry_at);
~~~

This is a learning schema omitting encryption, tenant access policies, payload storage, attempt history, housekeeping, and production-specific indexes. You can extract an `attempts` table to audit every dispatch without overwriting prior rows.

### Critical data invariants

For a given `(tenant_id, operation_id)`, check `operation_type`, `amount_minor`, `currency`, and `payload_hash` whenever receiving a command again. If an already-`CONFIRMED` operation reappears with the same key and a differing amount, raise an **identity conflict** instead of overwriting it as a new request.

A legitimate new business action must get a fresh operation ID per domain rules. Never mint a new key simply because a retry timed out.

## 9. Spring Batch writer persists only durable intent

Spring Batch 5.x example: `ItemProcessor` converts input to a command, and the writer stores the intent in the business transaction.

### 9.1. Input and command

~~~java
public record PaymentInput(
        String sourceId,
        String paymentId,
        String tenantId,
        long amountMinor,
        String currency,
        String sourceVersion) {}

public record PaymentCommand(
        String sourceId,
        String sourceVersion,
        String tenantId,
        String operationId,
        long amountMinor,
        String currency,
        String payloadHash) {}
~~~

These records are application-defined Java types placed in appropriate files. For payments, derive `operationId` from the **domain-defined payment/capture operation**, never generating a new `UUID` inside `process`.

~~~java
import org.springframework.batch.item.ItemProcessor;

public final class PaymentCommandProcessor
        implements ItemProcessor<PaymentInput, PaymentCommand> {

    @Override
    public PaymentCommand process(PaymentInput input) {
        if (input.amountMinor() <= 0) {
            throw new IllegalArgumentException(
                    "Amount must be positive");
        }

        String operationId = "CAPTURE:" + input.paymentId();
        String canonicalPayload = input.tenantId() + "|"
                + operationId + "|"
                + input.amountMinor() + "|"
                + input.currency();

        // Illustrative: fingerprinting must be implemented consistently,
        // versioned, and avoid ambiguous string concatenation in production.
        String payloadHash = PayloadFingerprint.sha256(
                canonicalPayload);

        return new PaymentCommand(
                input.sourceId(), input.sourceVersion(),
                input.tenantId(), operationId,
                input.amountMinor(), input.currency(), payloadHash);
    }
}
~~~

`PayloadFingerprint` is an **illustrative helper not implemented in this snippet**. In production, use a versioned canonical format with proper escaping covering all critical immutable fields—never rely on naive concatenation as a security standard. Never use a hash as the **sole business key**, since two distinct legitimate operations can share identical payloads.

### 9.2. Atomic command insert; verify duplicates

~~~java
import java.util.Objects;

import org.springframework.batch.item.Chunk;
import org.springframework.batch.item.ItemWriter;
import org.springframework.jdbc.core.JdbcTemplate;

public final class PaymentIntentWriter
        implements ItemWriter<PaymentCommand> {

    private final JdbcTemplate jdbc;

    public PaymentIntentWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public void write(Chunk<? extends PaymentCommand> chunk) {
        for (PaymentCommand cmd : chunk) {
            int inserted = jdbc.update(
                    """
                    INSERT INTO operation_intent
                        (tenant_id, operation_id, operation_type,
                         source_version, source_id, payload_hash,
                         amount_minor, currency, status)
                    VALUES (?, ?, 'CAPTURE', ?, ?, ?, ?, ?, 'PENDING')
                    ON CONFLICT (tenant_id, operation_id) DO NOTHING
                    """,
                    cmd.tenantId(), cmd.operationId(),
                    cmd.sourceVersion(), cmd.sourceId(),
                    cmd.payloadHash(), cmd.amountMinor(),
                    cmd.currency());

            if (inserted == 1) {
                continue; // New intent staged for commit.
            }

            Boolean same = jdbc.queryForObject(
                    """
                    SELECT operation_type = 'CAPTURE'
                       AND source_version = ?
                       AND source_id = ?
                       AND payload_hash = ?
                       AND amount_minor = ?
                       AND currency = ?
                    FROM operation_intent
                    WHERE tenant_id = ? AND operation_id = ?
                    """,
                    Boolean.class,
                    cmd.sourceVersion(), cmd.sourceId(),
                    cmd.payloadHash(), cmd.amountMinor(),
                    cmd.currency(), cmd.tenantId(), cmd.operationId());

            if (!Boolean.TRUE.equals(same)) {
                throw new IllegalStateException(
                        "Duplicate operation ID with different input");
            }
            // Do not reset CONFIRMED/IN_FLIGHT/UNKNOWN status back to PENDING.
        }
    }
}
~~~

This code uses Spring Batch 5.x `Chunk` and PostgreSQL `ON CONFLICT`. Ensure `JdbcTemplate` uses the datasource bound to **the chunk step's transaction manager**. If a record already exists with `status=CONFIRMED`, replaying the chunk merely confirms identical input without **re-opening API dispatch**.

This is not yet an optimized bulk writer: checking item by item adds database round trips. Optimize via batch inserts or staging merges only after preserving invariants around **unique keys, payload conflicts, and non-resetting status**.

### 9.3. Wiring into the worker step

~~~java
@Bean
Step paymentIntentStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<PaymentInput> reader,
        ItemProcessor<PaymentInput, PaymentCommand> processor,
        ItemWriter<PaymentCommand> intentWriter) {

    return new StepBuilder("paymentIntentStep", jobRepository)
            .<PaymentInput, PaymentCommand>chunk(200, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(intentWriter)
            .build();
}
~~~

This is a configuration snippet requiring `@Bean`, imports, and actual reader/processor/writer beans in the application. **This Batch step only guarantees commands are persisted durably**, not that payments have been captured at the provider. `BatchStatus.COMPLETED` on this step must **not** be presented as "all payments succeeded" while intents remain pending.

## 10. Dispatcher calls APIs with the same key and self-reconciles

When forwarding intents to external APIs, build a **dispatcher** using durable claims and target-side idempotency.

~~~text
DB operation_intent (PENDING)
    |
    +-- Claim atomically (IN_FLIGHT + owner_token + lease_until)
    |
    +-- Gateway.capture(
            idempotencyKey = tenantId + ":" + operationId,
            exact payload = amount/currency/recipient)
    |
    +-- Response CONFIRMED:
    |       record provider_ref + status CONFIRMED
    |
    +-- Timeout/connection lost:
    |       record UNKNOWN or let lease expire for reconciler lookup
    |
    +-- Retryable explicit failure:
    |       record RETRYABLE_FAILURE + next_retry_at
    |
    +-- Permanent explicit rejection:
            record FAILED_FINAL + reason
~~~

### Choosing the right state after a timeout

| Signal | What NOT to do | What to do |
| --- | --- | --- |
| Connection failed before request could be sent | Generate a new key next time | Retry with same key; apply timeout/backoff policy |
| Read timeout after request was sent | Mark "definitely failed" | Set `UNKNOWN` or state requiring reconciliation |
| Provider confirms `CONFIRMED` | Resend payment with another key | Save reference; send nothing more |
| Provider confirms permanent business error | Retry infinitely | Set `FAILED_FINAL` with reason/audit |
| Provider returns rate limit / temporarily unavailable | Immediately hammer retries across all workers | Backoff, jitter, global throughput cap |
| Same key, different payload | Overwrite data at provider | Flag conflict; investigate source |

### Worker claims and fencing

A `lease_until` column alone does not stop an old worker from continuing after its lease expires. If Dispatcher A sends a request, pauses, and Dispatcher B reclaims and sends too, both can hit the provider.

Therefore:

- Claim/renew leases **atomically** in the DB, never via separate `SELECT` then `UPDATE`.
- Check `owner_token`/generation on state updates so stale workers cannot overwrite a newer owner's outcome.
- **Most importantly:** the provider must safely handle concurrent requests with the same idempotency key if A and B overlap. Leases cannot recall a request that already left the process.
- If the provider cannot deduplicate, enforce reconciliation/manual review rather than promising exactly-once from leases.

A worker pulling batches can use `SELECT ... FOR UPDATE SKIP LOCKED` in a **short claim** transaction and commit immediately, rather than holding a DB lock across a slow HTTP call. Design lease durations, heartbeats, and recovery separately; `SKIP LOCKED` is not API idempotency.

## 11. Retry policy: when to retry and how many times?

Never retry every exception. Classify explicitly:

| Exception / situation | Retry? | Reason |
| --- | --- | --- |
| Transient connection drop, provider 503 | Yes, within budget | Recoverable infrastructure error |
| Provider 429 / throttling | Yes, honoring backoff/quota | Tight retries worsen outages |
| Gateway timeout after sending | Conditionally, **same key**; prefer status lookup | Prior request may have committed |
| Malformed payload, missing required fields | Do not auto-retry | Same input will keep failing |
| Unauthorized, bad credentials | Usually fail/escalate | Retries do not fix permissions |
| Same key, differing amount | No | Serious identity conflict |
| Unique conflict proven same payload | No need to rewrite | Valid replay |
| Unique conflict with differing payload | Fail/quarantine | Never pick a winner arbitrarily |

### Avoiding nested retries

Suppose:

~~~text
Spring Batch retryLimit = 3
  × Spring Retry maxAttempts = 3
    × HTTP client retries = 2

One item can trigger up to 18 HTTP calls
along the illustrated failure path, before even counting restarts.
~~~

This is a **budget multiplication hazard** when each layer retries up to its configured max; actual calls depend on exception types, transaction rollbacks, and execution order. An overloaded endpoint degrades faster when 20 partitions retry simultaneously.

Assign **one primary layer** responsibility for external operation retries, while other layers propagate, fail, or defer cleanly. Whenever layered retries exist, measure **actual outbound requests** rather than inspecting `retryLimit` alone.

### Backoff, jitter, and timeouts

- Give every network call explicit **connect/read/overall deadlines**.
- Backoff eases pressure; jitter stops workers from retrying in lockstep.
- Cap total elapsed time and attempt counts per operation; persist `attempt_count` durably when limits span workers/restarts.
- Apply **cluster-wide** circuit breakers, rate limiters, or quotas when downstream demands it—not merely an `AtomicInteger` inside one JVM.
- Once budget is exhausted, transition to `UNKNOWN` / `FAILED_FINAL` / manual review per contract rather than minting a new operation key to "try again".

## 12. Retry, rollback, and restart in Spring Batch

A `StepExecution` can roll back chunks on DB errors and re-invoke readers, processors, or writers. When a worker fails, operators can restart **the same `JobInstance`** to resume from a valid checkpoint.

~~~mermaid
sequenceDiagram
    participant S as StepExecution #1
    participant B as Business intent DB
    participant O as JobOperator
    participant N as StepExecution #2
    S->>B: Insert intent OP-42
    B-->>S: COMMIT
    Note over S: Fails before certain checkpoint/reply
    O->>N: Restart same JobInstance
    N->>B: Replay intent OP-42, same key
    B-->>N: Duplicate same payload -> no-op
    Note over N: Do not reset operation status
~~~

**Keep the two protection layers distinct:**

- `ExecutionContext` / checkpoints answer **"where does the reader resume?"**.
- Business keys and durable intents/ledgers answer **"if the same operation is re-read, will its side effect be duplicated?"**.

Checkpoints do not guarantee immutable inputs. If sort keys, partitions, or snapshots shift across restarts, replays may read different items; persist `sourceVersion` and stable key → input-range mappings.

### @StepScope does not replace idempotency

`@StepScope` isolates reader/processor state per `StepExecution`. However:

- Two partitions can still overlap if the `Partitioner` splits ranges incorrectly.
- Two workers across two JVMs can still emit the same operation.
- One worker can still send the same request repeatedly across retries/restarts.
- Multi-threaded chunks within one `StepExecution` can still share stateful readers.

Business effects still require unique keys/transactions or provider-side idempotency.

## 13. Local vs. remote: where must side effects tolerate duplicates?

### Local partitioning

`TaskExecutorPartitionHandler` runs multiple workers inside one JVM. Raising `gridSize` and thread pools on a shared singleton processor holding a mutable `currentOperationId` causes **cross-talk**. Proper bean scoping stops variable collisions, yet does not eliminate duplicates from brokers, restarts, or SQL overlaps.

### Remote partitioning

A manager dispatches worker steps via messages. After a timeout, an old worker keeps running while the manager starts a new one. Two processes can send the same operation concurrently:

~~~text
Worker A: POST capture(OP-42) → timeout
Worker B: POST capture(OP-42) → re-dispatched

Both send the SAME idempotency key
→ provider must arbitrate atomically so only one business effect occurs.
~~~

Differing `StepExecutionId`s do **not** make two captures of the same payment two separate operations. Carry the business operation ID across attempts, paired with claims/leases/fencing to cut redundant work.

### Remote chunking

In remote chunking, the manager sends chunk requests over a broker; workers process/write and reply. If a worker commits and loses its reply/ACK, the request may be redelivered. Deduplicating by chunk request ID helps yet is **insufficient** if 120 of 200 external calls succeeded before a crash. You need **per-operation** idempotency or a reconcilable out-of-transaction workflow.

| Model | Replay risk | Guardrail |
| --- | --- | --- |
| Single-threaded chunk step | Rollback/restart | Business unique key / transactional writer |
| Multi-threaded chunk step | Retries and concurrent calls in same `StepExecution` | Thread-safe reader/writer, DB uniqueness |
| Local partitioning | Worker overlap or restart | Stable partition plan, business key |
| Remote partitioning | Old and new workers run simultaneously | Coordination/claims + target-side idempotency |
| Remote chunking | Request redelivery, lost reply | Request correlation + per-item operation ID |
| Message-driven external worker | At-least-once broker delivery | Transactional inbox/outbox, post-commit ACK |

## 14. Common mistakes

### 14.1. Generating a UUID on each processor invocation

~~~java
// Wrong if this is the same operation being retried:
String operationId = UUID.randomUUID().toString();
gateway.capture(operationId, amount);
~~~

After rollback, `process(...)` can re-run and mint a new ID. Generate operation IDs **at the source or in a durable intent before the first attempt**, reusing them across all replays.

### 14.2. Saving boolean `processed=true` before executing the effect

~~~text
Mark processed=true -> COMMIT
                     |
                     +-- crash before HTTP call
                     |
                     +-- retry sees processed=true and skips
                     |
                     +-- business effect never happened
~~~

That is **false-positive deduplication**. Use `PENDING/IN_FLIGHT/CONFIRMED/UNKNOWN` states with proper transactions and reconciliation.

### 14.3. Writing the ledger only after calling the external API

~~~text
API call succeeds
   ↓
Worker crashes before writing ledger
   ↓
Retry sees no ledger row → calls API again
~~~

If the provider lacks idempotency, determining whether the effect occurred becomes hard. Durable intent **before** calling and **receiver-side** idempotency keys are critical safeguards.

### 14.4. Using `ConcurrentHashMap` for deduplication

In-JVM caches vanish on pod restarts and are unshared across remote workers. They can assist short-lived optimizations but are **not** the source of truth for an operation ledger.

### 14.5. ACKing the broker before commit

The broker considers the message done, then the database rolls back; work can be **lost**, not duplicated. ACKing after commit means the broker may redeliver; an **idempotent consumer** handles redeliveries safely.

### 14.6. Using `ON CONFLICT DO NOTHING` everywhere

A row with the same key and a different payload is a serious conflict. Never silently ignore it and declare the job successful. Compare immutable fields and raise alerts.

## 15. Testing for zero duplicate side effects

### 15.1. Unit test: key preserved across retries

A pure Java test verifies that mapping `PaymentInput` to `PaymentCommand` does not depend on time, threads, or `JobExecutionId`:

~~~java
@Test
void sameInputProducesSameOperationIdentity() throws Exception {
    PaymentInput input = new PaymentInput(
            "row-001", "PAY-42", "tenant-A",
            250000L, "VND", "snapshot-v1");

    PaymentCommandProcessor processor =
            new PaymentCommandProcessor();

    PaymentCommand first = processor.process(input);
    PaymentCommand replay = processor.process(input);

    assertEquals(first.operationId(), replay.operationId());
    assertEquals(first.payloadHash(), replay.payloadHash());
    assertEquals("CAPTURE:PAY-42", first.operationId());
}
~~~

This test assumes `PayloadFingerprint.sha256(...)` is properly implemented in the project. It verifies **command stability** only, not provider-side idempotency.

### 15.2. Integration test: intent writer re-run after commit

~~~java
@Test
void replayIntentKhongMoLaiConfirmedOperation() {
    PaymentCommand command = new PaymentCommand(
            "row-001", "snapshot-v1",
            "tenant-A", "CAPTURE:PAY-42",
            250000L, "VND", "hash-v1");

    Chunk<PaymentCommand> chunk = new Chunk<>(List.of(command));

    transactionTemplate.executeWithoutResult(
            status -> intentWriter.write(chunk));

    // Simulate dispatcher receiving provider confirmation.
    jdbc.update(
            "UPDATE operation_intent SET status='CONFIRMED' "
            + "WHERE tenant_id=? AND operation_id=?",
            "tenant-A", "CAPTURE:PAY-42");

    transactionTemplate.executeWithoutResult(
            status -> intentWriter.write(chunk)); // Replay same input.

    String state = jdbc.queryForObject(
            "SELECT status FROM operation_intent "
            + "WHERE tenant_id=? AND operation_id=?",
            String.class, "tenant-A", "CAPTURE:PAY-42");

    assertEquals("CONFIRMED", state); // Never resets to PENDING.
}
~~~

This snippet requires a Spring Test context, PostgreSQL schema, `JdbcTemplate`, `TransactionTemplate`, JUnit 5, and injected writer; it is not a standalone class. It executes **two separate committed transactions**. Wrapping the whole test in a single rollback transaction can accidentally hide crash-window bugs.

### 15.3. Testing same key, differing payload

~~~text
Write intent:
  operationId=CAPTURE:PAY-42
  amountMinor=250000
  currency=VND

Replay:
  operationId=CAPTURE:PAY-42
  amountMinor=350000

Expectations:
  - conflict detected
  - existing status not reset
  - no new request sent to provider
  - logged/audited with incident resolution path
~~~

### 15.4. Fault-injection matrix

| Scenario | What must be proven |
| --- | --- |
| First send succeeds | Operation `CONFIRMED`; single effect at provider |
| Timeout **before sending** | Retry with same key; no duplicate operation created |
| Timeout **after provider commit** | Reconciliation or same-key retry returns identical outcome |
| Crash after creating intent, before sending | Dispatcher picks up `PENDING`; nothing dropped |
| Crash after sending, before updating status | `UNKNOWN`/lease recovery; effect not multiplied |
| Crash after updating `CONFIRMED`, before ACK | Replay no-ops; never resent under new key |
| Two workers claim same intent | DB claim/fencing works; provider still executes once |
| Stale worker continues past lease expiry | Stale owner cannot overwrite newer status; provider deduplicates |
| Three nested retry layers triggered together | Total attempts stay bounded and measurable; no request storm |
| Non-retryable/permanent error | No infinite retry; status records reason |
| Same key, different amount/currency | Conflict raised; no silent "first or last wins" |
| `JobExecutionId` changes on restart | Business key unchanged; replay safe |
| Partition ranges overlap | Same operation may be seen twice, yet effect happens once |
| Broker redelivers remote chunk | Accurate request correlation; per-item side effects never duplicate |
| Provider lacks idempotency | Test exposes `UNKNOWN` state; runbook requires reconciliation |
| Outbox republishes | Downstream deduplicates stable event ID |
| Idempotency retention expires before replay | Long-lived business ledger guardrail still protects effect |

### 15.5. Testing concurrency with a real database

Have two threads/JVMs call `applyOnce` or `PaymentIntentWriter` with **the same operation ID**:

1. Use two independent connections/transactions.
2. Start nearly simultaneously using a bounded latch/barrier.
3. Verify the unique constraint arbitrates atomically.
4. If one transaction rolls back, the other can still execute cleanly.
5. After both attempts complete, only **one business operation** is persisted; valid duplicates do not multiply effects.
6. Verify differing payloads raise conflicts rather than being ignored.

Mock `HashMap` tests or `synchronized` singletons **do not prove** multi-JVM safety. Prefer Testcontainers running your production database engine for transaction and unique-key tests.

## 16. Operational metrics and monitoring

Watching only `BatchStatus.COMPLETED` or `StepExecution.writeCount` can miss unexecuted `UNKNOWN`/`PENDING` operations.

| Metric / indicator | Meaning |
| --- | --- |
| `operation_intents_created_total` | New intents committed |
| `operation_duplicate_noop_total` | Valid replays producing no new effect |
| `operation_payload_conflict_total` | Existing keys reappearing with differing payloads |
| `gateway_attempts_total` | Actual outbound calls to provider |
| `gateway_timeout_total` | Uncertain outcomes due to timeouts |
| `operation_unknown_count` | Backlog awaiting reconciliation |
| `operation_pending_age_seconds` | Age of unfinished work |
| `operation_confirmed_total` | Durably confirmed operations |
| `operation_recovery_attempt_total` | Dispatcher/reconciler recovery tries |
| `batch_rollback_count` / `commit_count` | Batch step rollbacks/commits |
| `reconciliation_mismatch_total` | Mismatches across intents, provider, and business outputs |

**Separate attempts from unique operations.** One operation might trigger five attempts yet produce one effect. Spring Batch's `writeCount` does not necessarily equal newly inserted rows when writers no-op on duplicates.

### Spotting bottlenecks when scaling concurrency

- Many partitions calling the same provider drive up 429/503 responses and timeouts.
- Unique indexes on operation tables can increase lock contention when multiple workers hit the same keys.
- Monitor DB connection pools, HTTP client pools, dispatcher leases, and `JobRepository`.
- Instead of increasing `gridSize` endlessly, apply backpressure and rate limits matched to **real resource capacity**.
- Never use per-`operationId` values as long-lived Prometheus labels: extreme cardinality; rely on audits/logs/traces for per-operation investigation.

## 17. Runbook when suspecting duplicate side effects

1. **Capture identity:** `tenantId`, operation ID, source version, input record, `JobInstance`, partition key, and attempt.
2. **Inspect the destination:** How many real effects exist at the API/provider/ledger for this operation ID, and with what provider references?
3. **Check durable intent:** Is it `PENDING`, `IN_FLIGHT`, `UNKNOWN`, `CONFIRMED`, or `FAILED_FINAL`? Is a lease/owner still active?
4. **Trace retry paths:** Did retries mint a fresh idempotency key after timeouts? Are HTTP client, Spring Retry, and Batch retries compounding?
5. **Inspect transactions:** Did the intent commit before dispatch? Were any out-of-transaction side effects skipped or duplicated?
6. **Check identity conflicts:** Did the same operation ID carry differing payloads across attempts or snapshots?
7. **Isolate workers:** Did two remote workers process one partition, or did the broker redeliver chunk requests?
8. **Pause dispatch if uncertain:** For critical payments/ledgers, never initiate a fresh capture while prior outcome is unknown.
9. **Reconcile before recovering:** Query the provider using the same key; update durable state or execute compensation with its own operation ID.
10. **Harden tests:** Add the real crash window, post-commit timeout, and concurrency scenario to the test suite to prevent recurrence.

### Deciding when to restart a job

A Spring Batch restart **does not** mean all unfinished business effects automatically recover properly. A job may finish `COMPLETED` right after writing intents while thousands remain `PENDING` in the dispatcher. Maintain a **dedicated dispatcher/reconciliation runbook**; if business rules require a job to succeed only once downstream effects are confirmed, add an explicit verification/publish gate.

Conversely, if a Batch worker `FAILED` after many intents committed, restarting replays inputs; the writer must recognize same-key intents and **never reset their status**.

## 18. Scenario exercise

A Spring Batch job processes 4 million transactions across 10 partitions. Each worker uses `chunk(200)`, reading database A and calling payment API B inside `ItemProcessor`. Each processor invocation generates `UUID.randomUUID()` as its idempotency key. When the provider times out, Spring Retry retries three times, and the HTTP client also retries twice on its own. Later the worker fails (`FAILED`) and the job is restarted. Several transactions are captured multiple times even though `BATCH_STEP_EXECUTION` shows only a single restart.

**Questions:**

1. Why does generating a fresh UUID per attempt fail to prevent double charges?
2. What risk does two-layer nested retry pose to an already overloaded provider?
3. Why can `ExecutionContext` checkpoints not roll back a transaction already committed on provider B?
4. What design should replace processor side effects so batch restarts stay safe?
5. After an HTTP timeout, should you record `FAILED_FINAL` or `UNKNOWN`? What evidence is required to conclude?
6. If Worker A and Worker B both claim payment `PAY-42`, what guardrails are required?
7. Which tests prove customers are never double-charged?

**Answer guidance:** Operation keys must be generated deterministically from payment/capture identity before the first attempt and kept identical across retries and restarts; fresh keys make the provider treat every call as a distinct operation. Nested retries amplify request storms. Batch transactions do not span external HTTP side effects. Persist **durable intents** in the writer inside the chunk transaction, dispatch same-key calls from a dispatcher, store outcomes by key on the provider, and reconcile `UNKNOWN` states. DB claims/leases reduce contention, yet **provider-side idempotency** protects the external effect during concurrent requests. Test post-commit timeouts, crashes before/after status updates, concurrent workers, key conflicts, and reconciliation.

## References

- [Spring Batch Reference — Chunk-Oriented Processing](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html): read/process/write/commit boundaries.
- [Spring Batch Reference — Configuring Retry Logic](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/retry-logic.html): retry policies in fault-tolerant steps.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): checkpoints, `ItemStream`, and restarts.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel steps, and partitioning.
- [Spring Batch Reference — Remote Chunking](https://docs.spring.io/spring-batch/reference/spring-batch-integration/remote-chunking.html): message-driven chunk request/reply.
- [Spring Batch Reference — Remote Partitioning](https://docs.spring.io/spring-batch/reference/spring-batch-integration/remote-partitioning.html): distributed worker steps.
- [Spring Framework Reference — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): transaction boundaries and `@Transactional`.
- [PostgreSQL Documentation — INSERT and ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): atomic inserts, unique constraints, and conflict handling.

> **Takeaway:** **Retrying an operation safely does not mean sending a request only once.** It means retries **never create extra business effects beyond the defined operation**. Rely on **durable business operation IDs, payload validation, appropriate transactions/unique constraints, durable intents, provider-side idempotency, and timeout reconciliation**. In parallel or distributed Spring Batch jobs, always test crash windows, restarts, and two workers executing the same operation.
