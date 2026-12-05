# Retrying in the Same Transaction vs. a New Transaction in Spring Batch

> **Chapter:** Retry  
> **Goal:** Understand when a retry can still execute **in the same transaction** vs. when it must **roll back and retry in a new transaction**, distinguish *stateless retry* from *stateful retry* in chunk processing, and avoid misusing `REQUIRES_NEW` when running Spring Batch multi-threaded or distributed. Examples use **Spring Batch 5.2.x**, **Spring Retry 2.x**, Java 17, Spring JDBC, and PostgreSQL.

## 1. The Problem: Retrying the Right Number of Times Yet Still Failing

A job imports millions of transactions in `chunk(100)`. A chunk holds 100 items, and the writer uses JDBC to write to PostgreSQL. The first write hits a deadlock; code catches the exception and re-runs the SQL statement immediately:

```java
// ANTI-PATTERN — do not use inside a chunk transaction writer.
for (int attempt = 0; attempt < 3; attempt++) {
    try {
        jdbcTemplate.update(sql, args);
        break;
    } catch (DataAccessException ex) {
        // Hoping the deadlock disappears next try.
    }
}
```

The problem: **The current transaction may no longer be usable**. After an SQL error, PostgreSQL normally puts the transaction into an *aborted* state, and Spring transaction management may have marked it *rollback-only*. The next SQL call inside that same transaction will fail immediately, even if the original deadlock is gone.

Another developer solves it by putting `@Transactional(propagation = REQUIRES_NEW)` on each write call. The new try gets its own transaction, yet introduces a different risk: **written rows can commit separately before the chunk/`JobRepository` metadata commits**, causing retries/restarts after a crash to replay already-written items.

Thus there are two **distinct** questions:

1. **Should we retry?** Decided by error classification, retry budget, and idempotency.
2. **Within which transaction should we retry?** Decided by rollback boundaries, resource state, and retry/transaction structure.

**Default rule for JDBC writer errors that roll back:** Let Spring Batch roll back the chunk and retry in a **fresh valid transaction on the next attempt**, rather than clinging to a broken transaction or wrapping every item in child transactions.

## 2. What Are Transaction Boundaries and Retry Boundaries?

A **transaction** is an atomic unit of changes sharing a resource/transaction: all commit or roll back together per contract. In a standard chunk-oriented step:

```text
BEGIN chunk transaction
    ItemReader.read() / ItemProcessor.process(...)
    ItemWriter.write(Chunk<...>)
    update reader/StepExecution state as appropriate
COMMIT chunk transaction

If an error requires rollback:
    ROLLBACK chunk transaction
    apply retry/recovery per policy
```

This diagram simplifies internal ordering. Spring Batch has details such as buffering, stream updates, skip scanning, and stateful retry; **never assume every `ItemReader` call always occurs inside the same transaction across all readers**.

A **retry boundary** defines which operation is re-invoked and what retry state must be retained between attempts.

- **Retry inside the transaction:** One outer transaction wraps multiple attempts. Safe only when errors can recover **without breaking the outer transaction**, without marking it rollback-only, and without creating duplicate side effects.
- **Retry outside the transaction:** Each attempt opens a separate transaction, rolls back on failure, and returns control to the retry loop. The next attempt uses a fresh transaction; suits JDBC errors that force rollbacks.
- **Retry across chunk transactions:** Spring Batch uses stateful retry/recovery to resume item processing after a chunk rolls back. This process must respect checkpoints and `StepExecution`.

### Do Not Confuse Scopes

| Scope | Protects or Controls | Does Not Mean |
| --- | --- | --- |
| One chunk transaction | Writes participating in that transaction | The entire job is one transaction |
| One retry context | Failures/attempts of an operation or item | A single DB connection |
| One `StepExecution` | Metadata of one step execution run | One worker thread, one transaction |
| One `JobInstance` | Logical identity of the job | A single run only; can be restarted |
| Broker delivery | One delivery of a `ChunkRequest` | Whether the chunk transaction committed |

**Retrying in a new transaction** does not mean a **new `JobExecution`** is always required; multiple retries can occur inside the same step run before a `JobExecution` fails.

## 3. Two Nesting Orders Yield Different Behaviors

You can visualize combining `RETRY` and `TX` in two ways:

```text
A. One TX wrapping all retry attempts:

TX {
    RETRY {
        businessOperation();
    }
}

B. Retry wrapping independent TXs:

RETRY {
    TX {
        businessOperation();
    }
}
```

### Pattern A — Retrying Inside the Same Outer Transaction

```mermaid
sequenceDiagram
    participant C as Caller
    participant TX as One transaction
    participant DB as Database
    C->>TX: BEGIN
    TX->>DB: Attempt 1
    DB-->>TX: SQL error
    Note over TX,DB: TX may already be aborted/rollback-only
    TX->>DB: Attempt 2 on same TX
    DB-->>TX: Fails due to invalid TX
    TX->>DB: Attempt 3
    DB-->>TX: Keeps failing / cannot commit
    TX->>TX: ROLLBACK
    TX-->>C: Failure
```

**Why this is unsafe:** Even if the final attempt returns normally, if the outer transaction is marked `rollback-only`, `commit()` still cannot succeed as expected; Spring may throw `UnexpectedRollbackException`.

### Pattern B — Rollback Then Retry with a New Transaction

```mermaid
sequenceDiagram
    participant C as Retry controller
    participant TM as Transaction manager
    participant DB as Database
    C->>TM: Attempt 1: BEGIN TX1
    TM->>DB: businessOperation()
    DB-->>TM: Retryable SQL exception
    TM->>TM: ROLLBACK TX1
    TM-->>C: Throw exception
    C->>C: Check retry budget + backoff
    C->>TM: Attempt 2: BEGIN TX2
    TM->>DB: businessOperation()
    DB-->>TM: OK
    TM->>TM: COMMIT TX2
    TM-->>C: Success
```

In Pattern B, `TX1`'s failure does not mark `TX2` as rollback-only. However, if the first attempt had a **side effect outside TX** that already succeeded, retrying in `TX2` can still duplicate that side effect; a new transaction does not replace idempotency.

## 4. Why Does PostgreSQL Forbid Retrying SQL Inside a Failed Transaction?

Standalone example to understand PostgreSQL semantics:

```sql
BEGIN;

CREATE TEMP TABLE demo_tx(id BIGINT PRIMARY KEY);

INSERT INTO demo_tx(id) VALUES (1);
INSERT INTO demo_tx(id) VALUES (1); -- duplicate key, SQLSTATE 23505

-- If still inside the same failed transaction:
INSERT INTO demo_tx(id) VALUES (2);
-- PostgreSQL reports: current transaction is aborted,
-- commands ignored until end of transaction block.

ROLLBACK;

-- After rollback, another transaction can be opened.
BEGIN;
CREATE TEMP TABLE demo_tx(id BIGINT PRIMARY KEY);
INSERT INTO demo_tx(id) VALUES (2);
COMMIT;
```

**This SQL is solely an experiment on aborted transactions**, not a recommendation to retry `duplicate key`: duplicate keys from duplicate data should not be retried merely by switching transactions. This scenario illustrates why *a broken transaction* and *a retryable error* are two separate properties.

On a deadlock, PostgreSQL can pick a transaction as victim and abort it (SQLSTATE `40P01`). To retry the work of an aborted transaction, you must open a fresh valid transaction.

| PostgreSQL Error | Retry Level to Consider | Current Transaction |
| --- | --- | --- |
| Deadlock `40P01` | Bounded retry; prioritize fixing lock order | Transaction aborted; use a new TX |
| Serialization failure `40001` | Retry **entire transaction** with fresh snapshot | Transaction failed |
| Unique violation `23505` | Usually **non-retryable** or explicit conflict handling | Transaction may abort unless using savepoint/`ON CONFLICT` |
| Bad SQL syntax `42601` | Do not retry | Transaction likely aborted |
| Connection lost near `COMMIT` | Outcome **uncertain** | Must verify commit status before replay |
| Query finds no item | Depends on business semantics | Not necessarily a transaction error |

**Retry decisions must depend on root cause and operation contract**, not merely on whether you can open a new transaction.

## 5. When Can You Retry Inside the Same Transaction?

There are cases where retrying does not necessarily require rolling back the entire outer transaction:

1. **Operation does not participate in the open transaction**, e.g., pure in-memory computation with no side effects.
2. **Temporary failure in a pure read service** outside the DB transaction, if the operation is safe to repeat and the open transaction does not hold resources too long.
3. **Operation guarded by a savepoint/nested transaction**, supported by the driver and transaction manager, where the failure rolls back to the savepoint and the outer transaction remains valid.
4. **Business error that does not taint the transaction**, handled locally per designed semantics; still inspect Spring's rollback rules.

However, "possible" does not mean "advisable." Making HTTP calls while holding a DB transaction open for several seconds extends lock/connection hold times and hurts throughput as workers scale.

### Pure Computation Example

```java
// Pseudocode for an idempotent computation touching no resources.
String normalized = retryTemplate.execute(ctx ->
        normalizeDeterministically(input));
```

If `normalizeDeterministically` only reads immutable data and fails due to a transient auxiliary source, retry can repeat safely. Here, wrapping the computation in a transaction is unnecessary; keeping it outside the transaction is usually cleaner.

### Savepoints Are Not as Simple as Catching Exceptions

With JDBC, a savepoint can roll back **a portion of work inside the same outer transaction**:

```sql
BEGIN;

INSERT INTO business_table(id) VALUES (10);

SAVEPOINT attempt_point;
INSERT INTO business_table(id) VALUES (10); -- duplicate error
ROLLBACK TO SAVEPOINT attempt_point;

-- Transaction can continue after rolling back to the savepoint.
INSERT INTO business_table(id) VALUES (11);
COMMIT;
```

This **does not make duplicates retryable**; it only shows savepoints isolating an error. In Spring, using `PROPAGATION_NESTED` requires savepoint support from both the transaction manager and JDBC driver; it is not universally available across all JPA/JTA setups. Nor does a Spring Batch fault-tolerant chunk step **automatically choose `NESTED` savepoints for every writer error**.

## 6. Spring Batch Chunk Retry: Why Stateful Retry Matters

In a chunk-oriented `TaskletStep`, transactions wrap chunk processing, and the framework must remember **which item failed** even when the transaction rolls back.

Concept of **stateful retry**:

```text
Pass A:
  BEGIN chunk TX1
  process item E-42 → transient failure
  save retry info for E-42 in retry context
  ROLLBACK TX1

Pass B:
  BEGIN valid chunk TX2
  re-identify item E-42 / retry context
  if budget remains, retry
  COMMIT TX2 on success

If budget exhausted:
  follow recovery/skip/fail policy
```

Spring Batch uses stateful retry for appropriate `process`/`write` cases; the infrastructure preserves context across transaction rollbacks while the step runs. Exact behavior also depends on reader buffering, failure phase, and how `FaultTolerantChunkProcessor` executes.

**Takeaway:** When a database rollback is required, never trap SQL errors inside a broken transaction just to squeeze in attempts; **retry state must survive across transaction boundaries**, while the old transaction's resources are released.

### How Does Stateless Retry Differ?

- **Stateless retry:** Retries within a single retry call; context does not need to re-identify the item after a rollback. Suitable for operations that do not affect transactions.
- **Stateful retry:** Carries item identity/retry key and remembers attempts across thrown exceptions that roll back transactions; essential in chunk processing.
- **Never assume:** Stateless always means "one transaction," or stateful always means "multiple `JobExecution`s." The transaction manager and retry boundary placement determine real boundaries.

For instance, a reader calling `read()` again after a brief glitch differs from a writer rolling back an entire chunk. Never force one pattern across all of read/process/write.

### Relevant Extension Points

| Extension Point in Batch 5.2 | Purpose | Pitfall |
| --- | --- | --- |
| `retry(Class)` | Selects retryable exceptions | Too broad retries data errors too |
| `retryLimit(int)` | Caps item attempts per policy | Does not cap job-wide total retries |
| `backOffPolicy(BackOffPolicy)` | Waits between tries | Cannot heal an aborted transaction |
| `keyGenerator(KeyGenerator)` | Stable item key to look up retry context | Mutable items break identification |
| `retryContextCache(RetryContextCache)` | Holds stateful retry context | Not a durable restart ledger by default |
| `retryPolicy(RetryPolicy)` | Custom policy | Can override builder's limit/backoff settings |

**Important:** `RetryContextCache` normally lives in worker memory during the step run; after a JVM crash or job restart, never treat it as a durable store of attempt counts. For multi-day per-event quotas, build a dedicated business attempt ledger.

## 7. Spring Batch 5.2 Config: Retrying the Writer Properly

Assume inputs have an immutable `eventId`. The target database expects one row per event, and the writer must be idempotent when chunks reprocess.

PostgreSQL schema:

```sql
CREATE TABLE imported_invoice (
    source_event_id VARCHAR(128) PRIMARY KEY,
    invoice_id VARCHAR(128) NOT NULL,
    amount NUMERIC(18,2) NOT NULL
);
```

Writer:

```java
package com.example.batch.retrytx;

import java.math.BigDecimal;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration(proxyBeanMethods = false)
public class InvoiceWriterConfig {

    public record Invoice(
            String eventId, String invoiceId, BigDecimal amount) {}

    @Bean
    public ItemWriter<Invoice> invoiceWriter(JdbcTemplate jdbc) {
        return chunk -> {
            for (Invoice item : chunk) {
                jdbc.update("""
                    INSERT INTO imported_invoice
                        (source_event_id, invoice_id, amount)
                    VALUES (?, ?, ?)
                    ON CONFLICT (source_event_id) DO NOTHING
                    """,
                    item.eventId(), item.invoiceId(), item.amount());
            }
        };
    }
}
```

Worker step with retry:

```java
package com.example.batch.retrytx;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.dao.CannotAcquireLockException;
import org.springframework.dao.TransientDataAccessResourceException;
import org.springframework.retry.backoff.FixedBackOffPolicy;
import org.springframework.transaction.PlatformTransactionManager;

import com.example.batch.retrytx.InvoiceWriterConfig.Invoice;

@Configuration(proxyBeanMethods = false)
public class InvoiceStepConfig {

    @Bean
    public Step invoiceImportStep(
            JobRepository repository,
            PlatformTransactionManager transactionManager,
            @Qualifier("invoiceReader") ItemReader<Invoice> reader,
            @Qualifier("invoiceWriter") ItemWriter<Invoice> writer) {

        FixedBackOffPolicy backoff = new FixedBackOffPolicy();
        backoff.setBackOffPeriod(200L);

        return new StepBuilder("invoiceImportStep", repository)
                .<Invoice, Invoice>chunk(100, transactionManager)
                .reader(reader)
                .writer(writer)
                .faultTolerant()
                .retry(CannotAcquireLockException.class)
                .retry(TransientDataAccessResourceException.class)
                .retryLimit(3)
                .backOffPolicy(backoff)
                .build();
    }
}
```

Points to remember:

1. `chunk(100, transactionManager)` lets Spring Batch manage the chunk transaction; **never invoke `TransactionTemplate` manually inside the writer** just to retry one SQL statement.
2. `retry(...)` whitelists recoverable exceptions. Do not include `BadSqlGrammarException`, deterministic data errors, or business conflicts merely because they can roll back.
3. `retryLimit(3)` grants **three total attempts, including the first attempt**, per retry context/item; not three extra retries.
4. `backOffPolicy(backoff)` lowers retry storm risk when multiple workers hit contention.
5. `JdbcTemplate` must share the chunk's datasource/transaction manager so database writes roll back as expected.
6. `ON CONFLICT DO NOTHING` prevents inserting two rows for the same event ID, yet **does not check payload conflicts**. Production needs fingerprints/versions to catch matching IDs with differing values.
7. Code is a **configuration fragment**; `invoiceReader`, `Job` bean, datasource, schema init, and `JobLauncher` are omitted. Do not copy into another project without checking Spring Batch version compatibility.

Notice there is no `@Transactional(REQUIRES_NEW)` in the writer. That is **intentional**: the step and Spring Batch own the chunk transaction boundary.

## 8. Standalone Java Illustration: Wrapping TransactionTemplate Inside RetryTemplate

To clearly see the difference between retry boundaries and transaction boundaries, use Spring Retry `RetryTemplate` and Spring `TransactionTemplate` in a **standalone** example, **never embedded directly inside an `ItemWriter` already running under a chunk transaction**.

```java
package com.example.batch.retrytx;

import java.util.Map;
import org.springframework.dao.CannotAcquireLockException;
import org.springframework.retry.support.RetryTemplate;
import org.springframework.retry.policy.SimpleRetryPolicy;
import org.springframework.retry.backoff.FixedBackOffPolicy;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

public final class StandaloneRetriedOperation {

    private final TransactionTemplate tx;
    private final RetryTemplate retry;

    public StandaloneRetriedOperation(
            PlatformTransactionManager transactionManager) {

        this.tx = new TransactionTemplate(transactionManager);

        this.retry = new RetryTemplate();
        this.retry.setRetryPolicy(new SimpleRetryPolicy(
                3,
                Map.of(CannotAcquireLockException.class, true)));

        FixedBackOffPolicy backoff = new FixedBackOffPolicy();
        backoff.setBackOffPeriod(200L);
        this.retry.setBackOffPolicy(backoff);
    }

    public void execute() {
        // No outer transaction exists when execute() is called.
        retry.execute(retryContext ->
                tx.execute(status -> {
                    // DB work; exception must escape callback
                    // so TX rolls back and RetryTemplate sees it.
                    writeBusinessData();
                    return null;
                }));
    }

    private void writeBusinessData() {
        // Real JDBC integration goes here.
    }
}
```

Call model:

```text
RetryTemplate.execute
  ├─ TransactionTemplate.execute  → TX1 → ROLLBACK on exception
  ├─ Backoff
  ├─ TransactionTemplate.execute  → TX2 → ROLLBACK on exception
  ├─ Backoff
  └─ TransactionTemplate.execute  → TX3 → COMMIT on success
```

**Crucial precondition:** `TransactionTemplate` defaults to `PROPAGATION_REQUIRED`. In this example, **there is no outer transaction**, so each `tx.execute(...)` call opens a new transaction. If called from a method that already has an outer `@Transactional`, `REQUIRED` **joins the existing transaction**; in that case, **each attempt is no longer guaranteed an independent TX**.

Additionally, retry in this example is **stateless within a single `RetryTemplate` call**. Inside a Spring Batch chunk step, the framework manages retry/recovery; never drop this template loop straight into an `ItemWriter` without understanding step transactions.

### Why Not Nest in Reverse Order?

```java
// FOR COMPARISON ONLY — do not use for JDBC deadlocks.
tx.execute(status ->
        retry.execute(retryContext -> {
            writeBusinessData();
            return null;
        }));
```

This way, all attempts share **the same outer transaction**. If the first attempt aborts the transaction or marks it rollback-only, the next attempt has no clean transaction. Extra retries are futile or raise `UnexpectedRollbackException` at the end.

**Interpretation rule:** Wrapper order decides who "wraps" whom. Merely having both `RetryTemplate` and `TransactionTemplate` does not guarantee a fresh transaction per attempt.

## 9. PROPAGATION_REQUIRED, REQUIRES_NEW, and NESTED Are Not Equivalent

Spring provides several propagation behaviors; these names are often misused to "fix retries," yet carry very different semantics:

| Propagation | When an Outer Transaction Exists | Impact on Retry |
| --- | --- | --- |
| `REQUIRED` | Joins outer transaction | Failure can mark outer TX rollback-only; does **not** create a new TX per attempt |
| `REQUIRES_NEW` | Suspends outer and opens independent TX | Gets a new TX, but can **commit separately from the chunk** |
| `NESTED` | Uses savepoint inside one physical TX if supported | Can roll back nested work while outer TX stays alive; requires real support |
| `SUPPORTS` | Joins TX if present, else runs non-transactionally | Not a solution for retry/atomicity |
| `NOT_SUPPORTED` | Runs without a transaction | Unsuitable for atomic DB writes |

### Why REQUIRES_NEW Is Not the Default Answer?

Anti-pattern inside a writer:

```java
// ANTI-PATTERN — never use just to dodge deadlock/retry rollbacks.
@Transactional(propagation = Propagation.REQUIRES_NEW)
public void insertOneInvoice(Invoice item) {
    jdbc.update(...);
}
```

When invoked properly through a Spring proxy, the inner transaction can **commit immediately** while the outer chunk transaction has not yet committed. When a writer processes 100 items:

```text
Outer chunk TX:
    insert item 1  → REQUIRES_NEW commits
    insert item 2  → REQUIRES_NEW commits
    ...
    item 70 → error rolls back outer chunk
    Step checkpoint not committed

Restart or chunk retry:
    items 1..69 may be replayed even though already committed
```

With an idempotent writer, data corruption may be mitigated, yet **chunk atomicity is broken**, while transaction/connection counts and scaling costs climb.

Another trap: `@Transactional` on a method called **internally within the same bean (self-invocation)** can bypass the Spring proxy, so propagation settings appear configured yet never actually apply.

### When Can REQUIRES_NEW Make Sense?

- Writing independent audit logs **with an explicit requirement that audit records survive even if the business transaction rolls back**.
- Persisting notification/attempt metadata under its own protocol with idempotency and reconciliation.
- An independent workflow not part of the chunk's atomic commit.

Even for audits, distinguish "attempt failed" from "item processed successfully." Never commit a `SUCCESS` marker via `REQUIRES_NEW` before the chunk's effects commit.

### Can NESTED/Savepoints Replace Stateful Retry?

Not automatically. Savepoints can isolate an error when the outer TX is not wholly broken, yet:

- not every driver/transaction manager supports nested propagation;
- JPA flush/persistence contexts may not recover cleanly across savepoints;
- deadlocks or serialization failures may require **retrying the entire transaction**, not just one SQL statement;
- Spring Batch chunk skip/retry/checkpoints follow their own semantics.

Treat `NESTED` as an intentional choice for a tested architecture, never the default for fault-tolerant steps.

## 10. Spring Transaction rollback-only: Never Swallow Exceptions

When an inner `@Transactional(REQUIRED)` method marks the outer transaction rollback-only, catching the exception in the caller **does not clear the rollback-only flag**:

```java
@Transactional
public void importChunkManually() {
    try {
        anotherTransactionalService.write(); // joins outer TX
    } catch (DataAccessException ex) {
        // Catching the error does not mean the transaction recovered.
    }

    // Outer COMMIT can still fail due to rollback-only.
}
```

In Spring, this surfaces as `UnexpectedRollbackException` on commit. In PostgreSQL, an SQL error can also abort the whole transaction even if Java caught the exception.

**Correct path:** Let the exception escape to the transaction-management layer to roll back, then retry from outside the transaction at a valid retry boundary. In `TaskletStep`, configure `faultTolerant()` rather than manually orchestrating transactions in the writer.

### Timeout During COMMIT: You Cannot Simply "ROLLBACK and Retry"

If the network drops after the client sends `COMMIT`, the client may **not know whether the DB committed**. Opening a new transaction to retry does not prove the first try failed to write.

Additional safeguards required:

- stable business key and unique constraint;
- outcome query/reconciliation by event ID;
- idempotent writer (same payload no-op, differing payload conflict);
- or outbox/transactional ledger when external side effects exist.

**A new transaction solves a broken TX; idempotency solves not knowing whether the prior TX actually produced effects.**

## 11. Read, Process, and Write: Failure Phase Dictates How to Retry

A chunk step has three critical phases:

| Phase | Possible Error | Retry in Same TX? | Recommendation |
| --- | --- | --- | --- |
| `ItemReader.read()` | Deterministic file parse error | Pointless | Skip/quarantine/fail per business rules |
| `ItemReader.read()` | Network/cursor lost | Depends on reader state | Design reader with proper checkpoints/reopen; avoid dropped rows |
| `ItemProcessor.process(item)` | Pure computation, transient external lookup error | Possible, if safe and TX untainted | Backoff/timeouts; do not hold DB locks needlessly |
| `ItemProcessor.process(item)` | Business validation failure | No | Fail or quota-bounded skip |
| `ItemWriter.write(chunk)` | DB deadlock / serialization failure | **No** on aborted TX | Roll back chunk and retry in a valid TX |
| `ItemWriter.write(chunk)` | Unique conflict with identical payload | No retry needed | Verified idempotent no-op |
| `ItemWriter.write(chunk)` | Unique conflict with differing payload | No | Business conflict; fail/quarantine |
| `ItemWriter.write(chunk)` | HTTP payment timeout | Outcome unknown | Reconcile and use idempotency key |

### Reader May Already Advance Before Throwing

```java
// ANTI-PATTERN — reader already consumed item before validating.
Invoice item = delegate.read();
validateMayThrow(item);
return item;
```

Calling `read()` again can pull the next item, losing the previous item if the cursor is not restored. "Retrying in a new transaction" also does not rewind a non-transactional input cursor.

Readers need:

1. Immutable input snapshot;
2. deterministic ordering;
3. proper checkpoints and `ItemStream` lifecycle;
4. explicit policy for read exceptions and unidentified items;
5. rollback/restart tests.

### Be Careful with Side Effects in Processors

If a processor calls an API to send emails, generates UUIDs, or charges payments, DB rollback **does not roll back external APIs**. Move side effects to an outbox or use idempotency keys, even when retries use a new TX.

### Writer Most Often Needs a Fresh TX

For JDBC writers, rolling back the chunk and retrying in a valid transaction is far safer than repeatedly running SQL on an aborted TX. Even so, **not every JDBC error is retryable**: SQL syntax, permissions, invalid data, and business conflicts must be classified separately.

## 12. Does the Entire Chunk Reprocess When One Item Fails?

In chunk-oriented processing, transactions commit per chunk. If the writer wrote A/B and failed on C:

```text
Chunk [A, B, C, D], transaction TX1
    write A → provisionally succeeded
    write B → provisionally succeeded
    write C → deadlock
    ROLLBACK TX1
```

On the next attempt, A/B may be reprocessed/rewritten alongside C or via the framework's write scan/recovery mechanics. Consequently:

- `retryLimit(3)` does **not** prove `ItemWriter.write()` for the chunk runs at most three times.
- `StepExecution.writeCount` does not equal executed SQL statement count.
- `rollbackCount` is not the exact attempt count.
- Processors/writers with non-transactional side effects risk duplication.
- Reader checkpoints must reflect **committed data**, not items merely passed into the writer.

**Never write your own "retry only item C" loop by committing A/B separately** in another transaction if chunk atomicity is required.

### Skipping After Exhaustion Is Not Arbitrary Committing

If error C exhausts retries and has a valid `skip(...)` rule, Spring Batch can isolate the bad item to continue. This still obeys skip quotas and requires the writer to be safe when re-invoked. Never blindly mark systemic database errors skippable just to finish reading a file.

## 13. RetryLimit, Backoff, and Deadlines When Transactions Must Reopen

Example:

```java
.faultTolerant()
.retry(CannotAcquireLockException.class)
.retryLimit(3)
.backOffPolicy(backoff)
```

Meaning in Spring Batch 5.2: **at most three attempts, including the initial attempt**, not three extra retries. For errors forcing rollbacks, actual cost includes transaction rollback, opening a new transaction, reprocessing items/chunks, backoff waits, and re-executing SQL.

Estimation model:

\[
T_{\mathrm{total}} \approx
\sum_{i=1}^{N}T_{\mathrm{attempt},i}
+\sum_{i=1}^{N-1}d_i
+T_{\mathrm{rollback/recovery/queue}}
\]

Where `N` is total attempts under the policy and `d_i` is the delay before the next attempt.

Hypothetical example:

```text
retryLimit            = 3 attempts
Time per attempt      = 500 ms
Backoff               = 200 ms, 400 ms
Rollback/recovery     = 2 × 100 ms

Estimated max = 3×500 + 200+400 + 2×100 = 2,300 ms
```

This is an illustrative calculation, not a hard bound if an attempt hangs on network I/O. Enforce proper transaction/JDBC/HTTP timeouts and a job-wide deadline.

### Does Backoff Hold the Transaction Open?

**Depends on the execution path.** Do not assume every backoff automatically frees connections/locks. Retrying inside the same outer TX can hold locks while sleeping; under rollback-then-retry, the old transaction rolled back before the next try, though resource behavior still depends on framework/driver.

Measure `db_pool_pending`, lock waits, and active threads; do not look solely at `backOffPeriod`.

### Do Not Let a Custom retryPolicy Disable Config

In Spring Batch 5.2, supplying `retryPolicy(customPolicy)` may cause builder-level settings like `retryLimit(...)` and `backOffPolicy(...)` to be ignored per Javadoc. If a custom policy is needed, check how it owns backoff/quotas and test the real execution path instead of combining settings unverified.

## 14. Chunk Transactions and JobRepository Metadata: Not Always the Same DB

Spring Batch stores `JobExecution`, `StepExecution`, and `ExecutionContext` via `JobRepository`. Business writers may write to **the same DB** or a **different DB**.

| Setup | When Writer Fails Before Commit | Restart Risk |
| --- | --- | --- |
| `JobRepository` and business writes share `DataSource`/TX | Can roll back metadata and business changes together when wired properly | Still check readers and external non-DB side effects |
| Business DB and `JobRepository` use separate `DataSource`/TM | Business effects and checkpoints can commit out of sync | Replay already-written items or metadata advances ahead of output |
| Writer calls API/email/Kafka outside TX | DB rollback does not undo external effect | Duplicate or lost side effects without outbox |
| Writer uses `REQUIRES_NEW` internally | Effects can commit ahead of chunk | Replays already-written items on chunk rollback |
| Remote worker in separate JVM | Worker DB TX is independent of manager metadata TX | Lost replies, duplicate delivery, fencing |

**Never assume every `JobRepository.update(...)` runs directly inside the business writer's transaction.** TX scope depends on Step infrastructure, datasources, transaction managers, and actual listeners/writers.

To guarantee safe restarts:

1. Use stable business keys across all `JobExecution`s.
2. Use idempotent writers with unique constraints/fingerprints.
3. Freeze input snapshots/manifests.
4. Let the framework manage `ItemStream`, `ExecutionContext`, and step state checkpoints.
5. Run integration tests killing processes before/after commit.
6. Reconcile target data; never treat `BatchStatus.COMPLETED` as full proof of all side effects.

### Never Edit Metadata on Optimistic Locking Errors

`OptimisticLockingFailureException` in `JobRepository` can signal two updaters writing a stale `StepExecution`. This is not a business deadlock to cure by blindly raising retry limits, and never "fix" it with SQL bumping `VERSION` or forcing `COMPLETED`.

## 15. Local Multi-Threaded Step: Retries and Transactions Across Threads

Suppose a step uses a pool of four worker threads. Each chunk transaction normally binds to **the thread processing that chunk**; imperative Spring transaction context is thread-bound.

```mermaid
flowchart LR
    EX["TaskExecutor: 4 threads"] --> T1["Thread A<br/>Chunk A / TX-A"]
    EX --> T2["Thread B<br/>Chunk B / TX-B"]
    EX --> T3["Thread C<br/>Chunk C / TX-C"]
    EX --> T4["Thread D<br/>Chunk D / TX-D"]
    T1 --> DB[("PostgreSQL")]
    T2 --> DB
    T3 --> DB
    T4 --> DB
    DB -. "deadlock" .-> T2
    T2 --> RB["Rollback TX-B"]
    RB --> NEW["Valid retry / TX-B2"]
```

Key distinctions:

- **Rolling back TX-B does not automatically roll back TX-A/C/D.** Other chunks may already have committed.
- Retries can alter commit order relative to read order.
- Shared readers/processors/writers must be thread-safe or properly scoped.
- `@StepScope` does not create a separate `StepExecution` per chunk in a **multi-threaded step**. When isolated metadata/checkpoints per slice are needed, consider partitioning.
- The DB pool needs enough connections for concurrent transactions and metadata. Adding workers can raise lock contention and retry rates.
- `ThreadLocal` or `TransactionSynchronizationManager` state does not automatically propagate across threads/executors.

**An anti-pattern:** Catching an exception in worker A and launching `CompletableFuture.supplyAsync(...)` to run follow-up SQL on thread B assuming it shares A's transaction. Transaction context does not automatically follow async tasks; the SQL may run autocommit or in an unrelated transaction.

## 16. Partitioning: Each Partition Has Its Own StepExecution and Transactions

In local or remote partitioning:

- The manager splits data into partitions with dedicated `ExecutionContext`s.
- Each worker partition runs one `StepExecution` and its own chunk transactions.
- One partition failing/retrying does not undo committed output from other partitions.
- Restarts must keep partition name ↔ data mappings deterministic.

```text
partition00000: StepExecution 101, chunk TX 1..N
partition00001: StepExecution 102, chunk TX 1..M
partition00002: StepExecution 103, chunk TX 1..K
partition00003: StepExecution 104, chunk TX 1..J
```

When `partition00002` hits a deadlock:

1. Its chunk transaction rolls back.
2. The worker applies its retry policy; the next attempt uses a valid transaction.
3. Other partitions keep running or commit independently.
4. If partition 2 exhausts its retry budget, that partition can go `FAILED` and the manager aggregates status.
5. Restarts must safely handle already-committed portions via idempotency/reader checkpoints.

**Never use `REQUIRES_NEW` trying to make each partition "safe"**; each worker partition already has a step-scoped transaction lifecycle. Fix deadlock causes, pick sensible chunk sizes/concurrency, and apply backoff.

## 17. Remote Chunking: Worker Transactions Are Not Manager Transactions

Conceptual flow for remote chunking:

```mermaid
sequenceDiagram
    participant M as Manager JVM
    participant Q as Broker
    participant W as Worker JVM
    participant DB as Business DB
    M->>Q: ChunkRequest #42
    Q->>W: Deliver #42
    W->>DB: BEGIN worker transaction
    W->>DB: Business write
    DB-->>W: COMMIT OK
    Note over W: Crash before reply / ACK
    Q->>W: Redeliver #42 (or another worker)
    W->>DB: Idempotent write with same business key
    DB-->>W: No-op / confirm already committed
    W-->>Q: Reply / ACK per transport protocol
    Q-->>M: ChunkResponse
```

**This is a conceptual model, not the default ACK ordering of every JMS/AMQP adapter.** Manager TX, worker DB TX, and broker boundaries typically differ.

Crucially:

- A worker can commit to the DB and lose its reply.
- The broker can redeliver a request even after the prior business write committed.
- Internal Spring Retry **differs from** broker redelivery and from `JobInstance` restart.
- `retryLimit(3)` on a step does not cap broker message deliveries.
- Writers/workers must be idempotent by **business item key**, not just `chunkSequence`.
- If workers process requests inside an `IntegrationFlow` rather than a standard local chunk step, **do not assume Spring Batch opened a chunk transaction like `TaskletStep`**. Verify actual transaction boundaries on the worker processor/writer and listener config.

Putting `@Transactional(REQUIRES_NEW)` on each worker write cannot create a cross-JVM transaction spanning manager + broker + database. Reliable delivery/recovery requires ACK/reply protocols, dedup/ledgers, outboxes, and observability.

## 18. Decision Table by Error Type and Transaction

| Error / Scenario | Retry in Same TX? | Retry in New TX? | Additional Conditions |
| --- | --- | --- | --- |
| PostgreSQL deadlock / serialization | **Never** on aborted TX | **Yes**, retry valid TX | Bounded, backoff, reduce contention |
| SQL syntax / permission error | No | Not useful before fixing | Fail and fix code/infrastructure |
| Unique key with same committed event | Not needed | No need to rewrite | Verify payload; idempotent no-op |
| Unique key with differing payload | No | No | Report business conflict/quarantine |
| Pure HTTP GET brief 503 | Possible if TX unaffected and no locks held | Yes | Timeouts, rate-limit, cache/snapshot |
| HTTP charge timeout, commit unknown | **Never retry blindly** | **Never retry blindly** | Idempotency key, lookup/reconcile |
| Reader cursor lost | Not by default | Only if reopened/seeked to exact offset | Checkpoints + immutable source |
| Pure processor transient external lookup | Possible | Yes | Processor safe to repeat |
| Writer with side effects outside chunk TX | Same DB TX won't undo external effects | New TX still risks duplicates | Idempotency/outbox |
| `JobRepository` optimistic lock failure | Never retry blindly | Never retry blindly | Resolve duplicate updater/ownership |
| Chunk TX rolled back on timeout | Never continue that TX | Possible, if retryable error | Overall deadline, resources, checkpoints |

**Never collapse this table into "any exception mentioning transient gets retried with `REQUIRES_NEW`."** Transaction state, item identity, and commit outcome matter just as much as exception class.

## 19. Fault Injection: Proving Transactions Actually Switched

Run these tests in an isolated/test environment—never inject intentional deadlocks on a production database.

### Test A — PostgreSQL Transaction Aborted

Attempt two SQL statements inside one transaction after triggering a duplicate key. Observe the second statement rejected due to aborted transaction. Roll back, open a fresh transaction, and verify valid statements succeed.

**Goal:** Prove catching an exception in Java does not heal a broken transaction.

### Test B — Wrapper Nesting Structure

Wrap `TransactionTemplate` inside `RetryTemplate` **with no outer transaction**. Inject `CannotAcquireLockException` twice then succeed, logging the DB transaction ID on every attempt:

```sql
SELECT txid_current();
```

On PostgreSQL, transaction ID values can show attempts running in distinct transactions when logged properly. Never rely solely on this metric to confirm commit/rollback success; verify via data and counters.

### Test C — Same-Outer-Transaction Anti-Pattern

Invert the call order to `TransactionTemplate.execute(... RetryTemplate.execute(...))`. Inject an SQL error that aborts the transaction and verify the next try cannot proceed as on a clean transaction.

### Test D — Spring Batch Chunk Rollback

Create a 4-item chunk whose writer shares a `DataSource` with the transaction manager, and trigger a deadlock after writing the first two rows. After rollback, confirm zero partial effects from that transaction remain; retry in a valid transaction and verify final output has no gaps or duplicates.

### Test E — Writer REQUIRES_NEW

In a test sandbox, build a genuine inner `REQUIRES_NEW` service through a Spring proxy, write initial rows, then throw at the end of the chunk. Observe that committed inner rows persist despite chunk rollback. Then **remove inner `REQUIRES_NEW`**, re-run, and confirm chunk atomicity.

### Test F — Commit Outcome Unknown

Simulate a connection drop right after `COMMIT`. Replay an event with the same business key through an idempotent writer and verify only one effect occurs. Repeat with a differing payload on the same ID and verify a conflict is raised.

### Test G — Multi-Threaded

Run 1/4/8 pools against the same input snapshot. Measure DB lock waits, retry attempts, `rollbackCount`, successful throughput, and final unique row counts. Test reader thread safety separately.

### Test H — Partitioning and Restarts

Split input into four partitions and inject an error in one partition. Other partitions can commit independently. Restart the same `JobInstance` and partition mapping, reconciling accurate results by business key.

### Test I — Remote Chunking Redelivery

Have a worker commit to the DB and crash before ACK/reply. Broker redelivers the chunk; verify idempotency and manager reply recovery without relying solely on `retryLimit`.

### Test J — Retry Context Identity

Use a mutable item and mutate fields used in `equals`/`hashCode` between attempts. Observe unstable stateful retry behavior; switch to immutable business keys or a proper `keyGenerator(...)`.

### Test K — Transaction Timeout/SLA

Set per-attempt timeout to 1 second, `retryLimit(3)`, and 200/400 ms backoff. Compare against overall operation deadline; verify workers do not sleep past operational windows while continuing retries.

## 20. Observability: Distinguishing Retry Attempts from Fresh Transactions

An operational system needs to know:

1. **Exception type and phase:** what failed during read/process/write?
2. **Retry attempt:** which attempt number is this for the item/request?
3. **Transaction outcome:** did the previous transaction roll back, commit, or end uncertain?
4. **`StepExecution`:** which step/partition does the worker belong to?
5. **Business effect:** new row, duplicate no-op, or payload conflict?
6. **Resources:** DB pool waits, lock waits, active threads, queue depth?
7. **Restart:** which `JobInstance`/`JobExecution` holds committed data?

Illustrative application structured log:

```text
INFO  job=invoiceImport step=invoiceWorker
      jobExecutionId=401 stepExecutionId=9021
      partition=partition00003 eventKeyHash=...
      attempt=1 txOutcome=ROLLED_BACK
      exception=CannotAcquireLockException

INFO  job=invoiceImport step=invoiceWorker
      jobExecutionId=401 stepExecutionId=9021
      partition=partition00003 eventKeyHash=...
      attempt=2 txOutcome=COMMITTED result=APPLIED_NEW
```

These are **illustrative logs**, not fields automatically generated by Spring Batch. Use properly instrumented `RetryListener`, `ChunkListener`, `StepExecutionListener`, Micrometer, and tracing.

Never infer retry counts solely from `rollbackCount`. A rollback may stem from retries, skip scans, or other transaction errors; conversely, a retry invocation may not produce a dedicated rollback in every phase.

**Recommended metrics:**

| Metric | Meaning |
| --- | --- |
| `retry_attempt_total` by exception family | How many retries occurred |
| `retry_exhausted_total` | Exhausted policy attempts |
| `chunk_rollback_total` | Chunk rollbacks |
| `transaction_start_to_commit_seconds` | Transaction cost |
| `db_lock_wait_seconds` | Contention level |
| `db_pool_pending_connections` | Connection wait depth/duration |
| `duplicate_business_event_total` | Replays absorbed by idempotency |
| `uncertain_commit_reconcile_total` | Unclear outcomes requiring verification |
| `worker_active_threads` | Effective parallelism |
| `job_restart_total` | Job recovery frequency |

Never put `jobExecutionId`, `stepExecutionId`, `eventId`, or SQL transaction IDs into Prometheus labels; cardinality explodes. Keep IDs inside access-controlled structured logs/traces.

## 21. Common Implementation Pitfalls

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| JDBC retry always gets "transaction aborted" | Tried re-running SQL inside the same failed TX | Roll back TX and retry in a fresh valid transaction |
| `UnexpectedRollbackException` when method returns normally | Inner operation marked outer TX rollback-only, caller swallowed error | Let exception escape TX boundary; retry outside transaction |
| `RetryTemplate` + `TransactionTemplate` never opens new TX | `PROPAGATION_REQUIRED` joined outer `@Transactional` | Fix wrapper nesting and ambient transaction |
| Using `REQUIRES_NEW` in writer commits rows ahead of chunk | Writer TX detached from step TX | Remove inner `REQUIRES_NEW`; let Step manage chunks |
| Partial business rows remain after step rollback | Autocommit / wrong transaction manager / HTTP side effects | Check `DataSource`, TM, outbox, and idempotency |
| Deadlock retry causes duplicate business key errors | Non-idempotent writer or uncertain commit outcome | Stable business keys + conflict handling |
| Retries exhausted yet step still fails | No skip policy for that exception | Expected behavior; never blindly skip system errors |
| `retryLimit(3)` yet writer called more than three times | Chunk rollback / reprocessing / skip scan | Track per-item retry context and invocations separately |
| Multi-threaded step has corrupt checkpoints | Unsafe shared mutable reader/context | Step scope/partitioning, snapshots, restart tests |
| Committed remote chunk gets redelivered | Lost reply/ACK after commit | At-least-once + idempotent writer |
| Retry state vanishes after JVM crash | In-RAM `RetryContextCache` | `JobRepository` restart + durable attempt ledger if needed |
| `backOffPolicy` ignored | Explicit `retryPolicy` replaced builder settings | Check 5.2 Javadoc and integration tests |
| Metadata optimistic locks spike after scaling | Two updaters/workers touching stale `StepExecution` | Fix ownership/dedup; never manually edit `VERSION` |
| Adding workers slows the job down | DB pool exhausted, lock contention and rollbacks climb | Measure bottleneck, lower concurrency, or change partitioning |
| Using `noRollback(Exception.class)` to keep partial writes | Transaction may already be aborted by DB | Ban anti-pattern; preserve chunk atomicity |

## 22. Architecture Decision Exercises

**Exercise 1 — Transaction map.** Given `RETRY{TX{work}}` and `TX{RETRY{work}}`. Trace `BEGIN`/`ROLLBACK`/`COMMIT` when the first attempt deadlocks, then explain why PostgreSQL refuses further SQL inside an aborted TX.

**Exercise 2 — Build a fault-tolerant Step.** Use Spring Batch 5.2 with `chunk(100)`, `retry(CannotAcquireLockException.class)`, `retryLimit(3)`, and fixed 200 ms backoff. Count attempts and rollbacks when the DB deadlocks twice.

**Exercise 3 — Error classification.** Given SQLSTATE `40P01`, `40001`, `23505`, `42601`, and a network timeout during `COMMIT`, identify which should retry in a new TX, which must fail, and which require reconciliation.

**Exercise 4 — Test `REQUIRES_NEW`.** Write three items to DB via inner `REQUIRES_NEW`, fail the chunk on the last item, and inspect output. Refactor back to a single chunk transaction and compare results.

**Exercise 5 — Savepoint/`NESTED`.** On a supporting test DB, use a savepoint to roll back a failing piece inside an outer TX. Explain why this does not automatically replace chunk writer stateful retry.

**Exercise 6 — `RetryTemplate` and outer TX.** Use the Section 8 example. Wrap `execute()` in an outer `@Transactional` and observe why `PROPAGATION_REQUIRED` fails to open a separate TX. Propose a design preventing boundary confusion.

**Exercise 7 — Crash after commit.** Worker commits to DB and crashes before replying. Resend the same event with a unique key. Verify only one business effect occurs regardless of what exception the client saw earlier.

**Exercise 8 — Multi-threaded step.** Have four threads concurrently update two hot keys. Compare retry rates before and after stabilizing lock order / reducing contention. Never substitute retries for concurrency tuning.

**Exercise 9 — Partition/restart.** Four partitions each have a `StepExecution`; one partition ends `FAILED`. Restart with immutable input snapshot/mapping and verify zero missing or duplicate records in already-committed partitions.

**Exercise 10 — Remote chunking.** Distinguish worker TX, manager metadata TX, and broker ACK. Propose an idempotency + reply recovery design for a lost ACK after DB commit.

**Exercise 11 — Deadline.** Calculate cost with `retryLimit(3)`, 1 s attempt timeout, 200/400 ms backoff, and 100 ms rollback each. If the job's SLA is shorter than projected max time, propose capping retries or failing/requeuing with delay.

**Exercise 12 — Incident runbook.** Logs report `UnexpectedRollbackException` and DB "current transaction is aborted." Draft an investigation procedure: first exception, TX boundaries, metadata ownership, side effects, checkpoints, rollback tests, and restart.

### Production Acceptance Checklist

- [ ] Explicitly mapped **retry boundaries** and **transaction boundaries** across read/process/write.
- [ ] DB errors that abort transactions are never retried inside the same broken TX.
- [ ] New retry transactions are not created by blindly slapping `REQUIRES_NEW` onto the writer.
- [ ] `@Transactional` propagation and self-invocation are tested, not inferred from annotations.
- [ ] Explicit retry whitelist, attempt caps, backoff, and deadlines are configured.
- [ ] Reader/restart checkpoints are safe; input snapshots are immutable.
- [ ] Writer is idempotent and never masks payload conflicts sharing the same business key.
- [ ] Non-DB side effects have outboxes/idempotency or reconciliation mechanisms.
- [ ] Multi-thread/partition/remote workers do not improperly share transaction state.
- [ ] Retry, message redelivery, and job restart are clearly separated.
- [ ] Logs capture transaction outcomes, and metrics track retries/rollbacks/DB waits independently.
- [ ] Tested crashes before/after commit, exhausted retries, and optimistic metadata conflicts.

## 23. Official References

- [Spring Batch 5.2 — Batch Processing and Transactions](https://docs.spring.io/spring-batch/reference/5.2/transaction-appendix.html)
- [Spring Batch 5.2 — Configuring Retry Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/retry-logic.html)
- [Spring Batch 5.2 — Controlling Rollback](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/controlling-rollback.html)
- [Spring Batch 5.2 — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html)
- [Spring Batch 5.2 — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html)
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html)
- [Spring Batch 5.2.6 — FaultTolerantStepBuilder Javadoc](https://docs.spring.io/spring-batch/docs/5.2.6/api/org/springframework/batch/core/step/builder/FaultTolerantStepBuilder.html)
- [Spring Retry 2.x — RetryTemplate Javadoc](https://docs.spring.io/spring-retry/docs/2.0.x/apidocs/spring.retry/org/springframework/retry/support/RetryTemplate.html)
- [Spring Retry 2.x — SimpleRetryPolicy Javadoc](https://docs.spring.io/spring-retry/docs/2.0.x/apidocs/spring.retry/org/springframework/retry/policy/SimpleRetryPolicy.html)
- [Spring Framework — Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html)
- [Spring Framework — Programmatic Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html)
- [PostgreSQL — Transaction Isolation / Serialization Failure](https://www.postgresql.org/docs/current/transaction-iso.html)
- [PostgreSQL — Error Codes](https://www.postgresql.org/docs/current/errcodes-appendix.html)
- [PostgreSQL — SAVEPOINT](https://www.postgresql.org/docs/current/sql-savepoint.html)

> **Version Scope:** Code targets **Spring Batch 5.2.x**, Spring Retry 2.x, Spring JDBC, and PostgreSQL. APIs, transaction semantics, or retry settings may change in Spring Batch 6 or other JPA/JTA/driver stacks. TX diagrams and timing calculations are instructional models; always test against your exact `JobRepository`, `DataSource`, transaction manager, and middleware. The `RetryTemplate` + `TransactionTemplate` example is used **outside a chunk step** to illustrate wrapper ordering, not as a recommendation to replace Spring Batch's retry engine.

**Remember:** For errors that leave a **transaction aborted or rollback-only**, you cannot make retries safe by catching the exception and re-running SQL inside **the same transaction**. You must roll back, open a valid transaction, and retry under policy. In a chunk step, let Spring Batch manage rollbacks, retries, and checkpoints; **never add `REQUIRES_NEW` to the writer** to dodge errors, because doing so breaks chunk atomicity. Even when retrying in a fresh transaction, business idempotency remains mandatory for cases where the prior attempt **committed yet lost its response**, especially when scaling across threads, partitions, or remote workers.
