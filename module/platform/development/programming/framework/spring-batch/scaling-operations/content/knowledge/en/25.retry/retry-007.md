# Distinguishing Retryable vs. Non-Retryable Errors in Spring Batch

> **Chapter:** Retry  
> **Goal:** Determine **which errors can be retried** (*retryable*) and which **should not be retried** (*non-retryable*) when processing large datasets; configure `retry/noRetry`, `skip/noSkip`, rollbacks, backoff, and retry budgets in **Spring Batch 5.2.x**; and verify correctness under multi-threaded, partitioned, or distributed workers. Examples use Java 17, Spring JDBC, and PostgreSQL.

## 1. Real-World Problem: Not Every Error Should Be Retried

Suppose a job imports 10 million invoices from CSV, split across partitions and written to a database. A worker processing a 200-record chunk hits one of these errors:

- The DB reports a deadlock because another transaction holds a lock.
- The CSV file is missing a delimiter, failing to parse the amount.
- An invoice has a negative amount, violating a business rule.
- An HTTP enrichment service returns 503 because it is restarting.
- An invoice has a duplicate business key, yet the new payload **differs** from the stored record.
- The DB connection drops **right after the `COMMIT` command**, leaving it unknown whether the transaction succeeded.

If the application retries everything with `retry(Exception.class)`, it can repeatedly re-read malformed CSV rows, trigger a retry storm against the DB, or resend payment requests that already succeeded.

If the application **never retries any error**, even a fleeting deadlock causes the step to fail and forces restarting the entire job.

Therefore, error classification must answer at least **three questions**:

1. **Recoverability:** Does retrying the same operation have a chance of succeeding **without changing data or code**?
2. **Safety:** If the previous try produced side effects, will calling it again duplicate data, overwrite state, or cause damage?
3. **Operational bounds:** How many times can we retry, how long should we wait, and when must we fail or quarantine?

Question 1 concerns *retryability*, Question 2 concerns *idempotency/transactions*, and Question 3 concerns *retry policy, backoff, deadlines, and operations*.

**There is no rule of "if a `RuntimeException` is thrown, retry it."** An exception is retryable only when its **cause, failure phase, and operation semantics** all allow it.

## 2. Defining Retryable and Non-Retryable

**Retryable:** An error with a transient cause or dependent on shifting conditions, so a subsequent attempt has a chance to succeed. Examples: deadlocks, lock timeouts, an HTTP service temporarily returning 503. Retries must be **bounded**, use appropriate backoff, and be safe to repeat.

**Non-retryable:** An error guaranteed or nearly guaranteed to recur with the same data and configuration, making retries pointless. Examples: deterministic CSV formatting errors, missing required fields, business rule violations, SQL syntax errors, database permission denied.

There is also an **outcome uncertain** category: whether the previous operation **committed or not** is unknown—for example, TCP dropping right after sending a payment request or losing a JDBC connection during `COMMIT`. These cannot be deemed safe to retry merely because the error originated in the network.

| Property | Retryable | Non-Retryable | Outcome Uncertain |
| --- | --- | --- | --- |
| Cause | Transient, resource contention | Fixed data/configuration/rule error | Lost response, unclear commit state |
| Repeating as-is | May succeed | Usually keeps failing | May trigger side effects a second time |
| Primary action | Bounded retry + backoff | Skip/quarantine or fail | Query status, dedup/idempotency, reconcile |
| Examples | DB deadlock, brief 503 | Negative amount, bad SQL grammar | Lost response after payment/DB `COMMIT` |
| Completion condition | Succeeds/commits after retry | Data handled per policy | Final result verified without duplication |

**Non-retryable does not mean skippable.** A negative-amount record might be permitted to skip with quarantine, whereas a missing DB table from a bad migration must fail the job. Conversely, a transient error that exhausted its retry budget is not automatically skippable either.

## 3. Decision Flowchart for Each Exception

```mermaid
flowchart TD
    E["Exception in read / process / write"] --> C{"Deterministic data or<br/>logic error?"}
    C -->|Yes| DATA{"Business rules allow skipping item?"}
    DATA -->|Yes| SK["Quota-bounded skip + quarantine/audit"]
    DATA -->|No| FAIL["Fail Step + investigate"]
    C -->|No| U{"Did previous outcome<br/>commit?"}
    U -->|Unclear| RECON["Reconcile outcome / idempotency key"]
    RECON --> SAFE{"Evidence that retry is safe?"}
    SAFE -->|No| FAIL
    SAFE -->|Yes| TEMP{"Can self-recover<br/>quickly?"}
    U -->|Rolled back / no side effect| TEMP
    TEMP -->|No| FAIL
    TEMP -->|Yes| B{"Retry budget and deadline left?"}
    B -->|Yes| RETRY["Backoff, retry in valid transaction"]
    B -->|No| FAIL
    RETRY --> E
```

In code, this decision is realized through **exception classification** combined with transaction, retry, skip, and recovery policies. Never wrap all business logic in a blanket `catch (Exception)`.

A helpful breakdown:

- **Retry policy:** "Is this exception **allowed** to retry?"
- **Retry limit:** "Are any attempts left?"
- **Backoff policy:** "How long before trying again?"
- **Skip policy:** "If the item cannot be processed, may it be bypassed?"
- **Rollback rules:** "Does the current transaction need to roll back?"
- **Idempotency:** "If retried, will side effects apply exactly once?"

These settings interact, yet **none are interchangeable**.

## 4. Practical Exception Classification Table

| Error Encountered in Batch | Example Exception/Signal | Initial Decision | Notes |
| --- | --- | --- | --- |
| DB deadlock | `CannotAcquireLockException`, PostgreSQL SQLSTATE 40P01 | **Retryable** | Roll back old transaction, bounded backoff |
| Temporary lock timeout | `CannotAcquireLockException` or driver-translated subtype | **Conditionally retryable** | Check for prolonged contention |
| Connection pool or DB temporarily unavailable | `TransientDataAccessResourceException` | **May retry** | Needs fresh connection/transaction; do not retain broken cursor |
| Temporary HTTP 503/502 | Client-mapped domain exception | **Conditionally retryable** | Client timeouts + idempotency + backoff |
| HTTP 429 | Rate-limit exception | **Conditionally retryable** | Honor `Retry-After` and quota |
| HTTP 400/422 | Invalid payload/validation | **Non-retryable** | Quarantine or fail per business contract |
| Malformed CSV | `FlatFileParseException` | **Non-retryable** | Skip per policy if faulty item can be isolated |
| Negative amount / missing field | `InvalidInvoiceException` | **Non-retryable** | Do not retry; bounded skip or fail |
| Duplicate key with identical committed payload | Unique constraint + comparison policy | **No retry needed** | Idempotent no-op if genuinely equivalent |
| Duplicate key with differing payload | `BusinessConflictException` | **Non-retryable** | Fail/quarantine; never mask with `DO NOTHING` |
| Invalid SQL syntax | `BadSqlGrammarException` | **Non-retryable** | Fix migration/code |
| Missing privileges or table | SQL permission/schema error | **Non-retryable** | Fix infrastructure first, then restart job |
| Unclear transaction outcome | Network drop at `COMMIT` or lost reply | **Do not retry blindly** | Reconcile, then replay with business key |
| `JobRepository` optimistic locking error | `OptimisticLockingFailureException` | **Do not retry blindly** | Find two updaters sharing the same `StepExecution` |
| OOM or severe JVM error | `OutOfMemoryError` | **Do not retry item** | Stop/recover process, reduce load |

This table is a **starting recommendation**, not an automatic classifier for every JDBC driver or HTTP client. An idempotent HTTP GET timeout differs fundamentally from a money-transfer POST timeout; the exact same "connection reset" message may demand opposite decisions.

### Why Transient Does Not Mean Safe to Retry

A "DB connection lost" error during **reading** can leave a `JdbcCursorItemReader` without a valid cursor. Retrying `read()` on **the same cursor** will not necessarily restore the data position; whether retry helps depends on the reader implementation.

Conversely, a "connection reset" when calling **POST charge payment** might happen after the server already charged the card, requiring an idempotency key and status lookup before resending.

**Classify based on both the exception and the operation**: `exception class + processing phase + side-effect/commit semantics`.

## 5. Retry, Skip, Fail, and Rollback Are Distinct Concepts

`FaultTolerantStepBuilder` APIs in Spring Batch 5.2:

| API | Intended Behavior | What the API Does **Not** Do |
| --- | --- | --- |
| `retry(T.class)` | Adds exception `T` and subtypes to retryable group | Does not grant unlimited attempts or guarantee idempotency |
| `noRetry(T.class)` | Excludes exception `T` and subtypes from retry group | Does not imply permission to skip |
| `retryLimit(n)` | Max `n` attempts under default policy | Not a retry quota for the whole chunk/job |
| `backOffPolicy(policy)` | Waits between builder-managed retries | Does not classify errors or abort hung attempts |
| `skip(T.class)` | Permits skipping items throwing `T` | Does not guarantee skipped records satisfy SLA |
| `noSkip(T.class)` | Forbids skipping `T` and subtypes | Does not necessarily forbid retry |
| `skipLimit(n)` | Caps total skips per `StepExecution` | Not the retry attempt count |
| `noRollback(T.class)` | Adjusts rollback within supported scope | Does not make exceptions retryable/skippable |
| `retryPolicy(custom)` | Uses a custom retry policy | Can nullify builder-level retry settings |

### An Error Can Pass Through Multiple Stages

For example, a worker hits a deadlock:

1. The classifier identifies the exception as **retryable**.
2. The framework rolls back the failed chunk transaction.
3. If retry budget remains, it backs off and re-attempts per retry context.
4. If it succeeds, the chunk commits once transaction conditions are valid.
5. If retry budget exhausts, the framework checks for a matching recovery/skip rule.
6. Without a skip policy for that error, the step ends **`FAILED`**.

There is no rule stating "any retryable error gets skipped once limit exhausts." Skipping must be **explicitly configured** and allowed by business rules.

## 6. Java Step Config: Retry Transient, Skip Bad Data, Fail Conflicts

A job imports invoices from CSV, with occasional user data errors and PostgreSQL deadlocks. We want:

- Retry **only** recoverable JDBC errors.
- Never retry parsing/validation/business conflict errors.
- Allow skipping a few malformed parse lines if business rules permit.
- Never allow skipping payload conflicts on the same event ID.
- Accept **equivalent** duplicates, yet reject duplicates sharing a key with differing content.

Illustrative schema definition:

```sql
CREATE TABLE invoice_import (
    source_event_id VARCHAR(120) PRIMARY KEY,
    invoice_id VARCHAR(120) NOT NULL,
    amount NUMERIC(18, 2) NOT NULL,
    payload_hash CHAR(64) NOT NULL
);
```

Item, exception, and processor definitions:

```java
package com.example.batch.retry;

import java.math.BigDecimal;

import org.springframework.batch.item.ItemProcessor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class InvoiceProcessingConfig {

    public record Invoice(
            String sourceEventId,
            String invoiceId,
            BigDecimal amount,
            String payloadHash) {}

    public static final class InvalidInvoiceException
            extends RuntimeException {
        public InvalidInvoiceException(String id) {
            super("Invalid invoice event: " + id);
        }
    }

    public static final class BusinessConflictException
            extends RuntimeException {
        public BusinessConflictException(String id) {
            super("Same source event ID has different payload: " + id);
        }
    }

    @Bean
    public ItemProcessor<Invoice, Invoice> invoiceProcessor() {
        return invoice -> {
            if (invoice.sourceEventId() == null
                    || invoice.sourceEventId().isBlank()
                    || invoice.invoiceId() == null
                    || invoice.invoiceId().isBlank()
                    || invoice.amount() == null
                    || invoice.amount().signum() < 0
                    || invoice.payloadHash() == null
                    || !invoice.payloadHash().matches("[0-9a-f]{64}")) {
                throw new InvalidInvoiceException(
                        invoice.sourceEventId());
            }
            return invoice;
        };
    }
}
```

Writer using the business key and comparing hashes on duplicates:

```java
package com.example.batch.retry;

import java.util.Objects;

import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;

import com.example.batch.retry.InvoiceProcessingConfig.Invoice;
import com.example.batch.retry.InvoiceProcessingConfig.BusinessConflictException;

@Configuration(proxyBeanMethods = false)
public class InvoiceWriterConfig {

    @Bean
    public ItemWriter<Invoice> invoiceWriter(JdbcTemplate jdbc) {
        return chunk -> {
            for (Invoice item : chunk) {
                int inserted = jdbc.update("""
                    INSERT INTO invoice_import (
                        source_event_id, invoice_id, amount, payload_hash
                    ) VALUES (?, ?, ?, ?)
                    ON CONFLICT (source_event_id) DO NOTHING
                    """,
                    item.sourceEventId(), item.invoiceId(),
                    item.amount(), item.payloadHash());

                if (inserted == 1) {
                    continue;
                }
                if (inserted != 0) {
                    throw new IllegalStateException(
                            "Unexpected JDBC update count: " + inserted);
                }

                String storedHash = jdbc.queryForObject("""
                    SELECT payload_hash
                    FROM invoice_import
                    WHERE source_event_id = ?
                    """,
                    String.class, item.sourceEventId());

                if (!Objects.equals(storedHash, item.payloadHash())) {
                    throw new BusinessConflictException(
                            item.sourceEventId());
                }
            }
        };
    }
}
```

Worker `Step` fault-tolerance configuration:

```java
package com.example.batch.retry;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.item.file.FlatFileParseException;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.dao.CannotAcquireLockException;
import org.springframework.dao.TransientDataAccessResourceException;
import org.springframework.retry.backoff.ExponentialBackOffPolicy;
import org.springframework.transaction.PlatformTransactionManager;

import com.example.batch.retry.InvoiceProcessingConfig.Invoice;
import com.example.batch.retry.InvoiceProcessingConfig.InvalidInvoiceException;
import com.example.batch.retry.InvoiceProcessingConfig.BusinessConflictException;

@Configuration(proxyBeanMethods = false)
public class InvoiceRetryStepConfig {

    @Bean
    public Step invoiceImportStep(
            JobRepository repository,
            PlatformTransactionManager transactionManager,
            @Qualifier("invoiceReader") ItemReader<Invoice> reader,
            @Qualifier("invoiceProcessor") ItemProcessor<Invoice, Invoice> processor,
            @Qualifier("invoiceWriter") ItemWriter<Invoice> writer) {

        ExponentialBackOffPolicy backoff =
                new ExponentialBackOffPolicy();
        backoff.setInitialInterval(200L);
        backoff.setMultiplier(2.0);
        backoff.setMaxInterval(2_000L);

        return new StepBuilder("invoiceImportStep", repository)
                .<Invoice, Invoice>chunk(200, transactionManager)
                .reader(reader)
                .processor(processor)
                .writer(writer)
                .faultTolerant()
                // Whitelist only recoverable DB exceptions.
                .retry(CannotAcquireLockException.class)
                .retry(TransientDataAccessResourceException.class)
                .retryLimit(3)
                .backOffPolicy(backoff)
                // Business conflict errors must never be retried or skipped.
                .noRetry(BusinessConflictException.class)
                .noSkip(BusinessConflictException.class)
                // Data errors are quarantined under a controlled quota.
                .skip(InvalidInvoiceException.class)
                .skip(FlatFileParseException.class)
                .skipLimit(10)
                .build();
    }
}
```

**Key points to understand about the code:**

1. `invoiceReader`, `Job`, `DataSource`, `JobRepository`, and the PostgreSQL schema must be supplied by the application. These beans are **configuration templates**, not a complete runnable project.
2. `retry(CannotAcquireLockException.class)` and `retry(TransientDataAccessResourceException.class)` illustrate a **narrow whitelist**. Some connection failures can leave a reader cursor unrecoverable; test the `read()` phase and actual resources before whitelisting entire classes.
3. `noRetry(BusinessConflictException.class)` and `noSkip(...)` act as **guardrails expressing business policy**. With the current narrow retry whitelist, `noRetry` does not change runtime classification for this exception, yet documents the policy clearly and guards against future broad edits.
4. `skip(InvalidInvoiceException.class)` and `skip(FlatFileParseException.class)` are valid only when business rules tolerate dropping those items with quarantine/auditing. If financial invoice imports demand zero dropped records, **fail** rather than skip.
5. `skipLimit(10)` caps total skipped items in the `StepExecution`, combining read/process/write skips per Spring Batch's contract.
6. `retryLimit(3)` allows at most **three attempts per item**, including the initial attempt; not three extra retries or three writer calls for the entire chunk.
7. The writer treats identical-hash duplicates as no-ops; differing-hash duplicates throw a non-retryable exception so **conflicting data is never masked**.
8. `JdbcTemplate` must use the datasource managed by the chunk's transaction manager. If the writer runs autocommit outside the transaction, retry/rollback behavior will diverge from expectations.
9. The example uses PostgreSQL `ON CONFLICT`. Other databases require compatible syntax and transaction/error semantics.

## 7. Why Is Broad Retry Configuration an Anti-Pattern?

Easy to write, painful to operate:

```java
// ANTI-PATTERN — never copy into production.
.faultTolerant()
.retry(Exception.class)
.retryLimit(100)
```

Consequences:

- A row that fails parsing 100 times still fails; it only slows the job down.
- Business conflicts get retried even though source data never changes.
- Network errors with unclear commit status can duplicate side effects.
- Workers tie up threads/memory while the DB has not recovered.
- Each chunk/item gets its own retry budget, so the job can fire massive extra request volume.
- Metadata `OptimisticLockingFailureException` can be retried even when the root cause is **two updaters owning the same `StepExecution`**.

### When Does `noRetry` Make Sense?

Suppose a legacy codebase contains:

```java
// LEGACY EXAMPLE: overly broad, shown only to illustrate exclusion.
.retry(org.springframework.dao.DataAccessException.class)
.noRetry(org.springframework.dao.NonTransientDataAccessException.class)
.retryLimit(3)
```

`noRetry(NonTransientDataAccessException.class)` excludes Spring DAO's non-transient exception and subclasses even though its parent class was marked retryable. However, **this is still not a safe default policy**: other `DataAccessException` subclasses may be inappropriate to retry even if outside `NonTransientDataAccessException`.

**Better approach:** Pick a tight whitelist based on **specific SQLSTATEs/exceptions** observed in your system, then add `noRetry` for mandatory fail-fast cases that could arise through wrapping or config changes.

### Superclass vs. Subclass Classification

`retry(T.class)` and `noRetry(T.class)` apply to exception `T` **and its subclasses** per the Spring Batch 5.2 Javadoc. Consequently, a rule on a superclass can sweep wider than intended.

Never assume chaining `.retry(...).noRetry(...)` always guarantees "last rule wins" across every configuration or custom `retryPolicy`. For overlapping hierarchies, use an explicit classifier and **test with real exception subtypes**.

## 8. Exception Wrapping: Inspecting Only the Outermost Class Is Not Enough

In production apps, the same root cause can be wrapped across several layers:

```text
MessageHandlingException
└── ExternalServiceException
    └── SocketTimeoutException

CompletionException
└── CannotAcquireLockException

BusinessValidationException
└── IllegalArgumentException
```

If you only retry the root class yet the exception escaping the processor/writer is a wrapper, the retry policy may not recognize the cause as expected.

**Key insight:** Whether to traverse `getCause()` for classification is an **intentional design decision**. Sometimes the wrapper carries vital business context (e.g., "payment outcome unknown"), and blindly unwrapping to retry `SocketTimeoutException` would be wrong.

### Example Custom RetryPolicy Traversing the Cause Chain

Spring Retry 2.x supports `SimpleRetryPolicy` with an exception map and `traverseCauses`:

```java
import java.util.Map;

import org.springframework.dao.TransientDataAccessException;
import org.springframework.dao.NonTransientDataAccessException;
import org.springframework.retry.RetryPolicy;
import org.springframework.retry.policy.SimpleRetryPolicy;

Map<Class<? extends Throwable>, Boolean> allowList = Map.of(
        TransientDataAccessException.class, true,
        NonTransientDataAccessException.class, false);

RetryPolicy customPolicy = new SimpleRetryPolicy(
        3,      // maxAttempts, including the initial attempt
        allowList,
        true,   // traverseCauses
        false   // unmatched exceptions => do not retry
);
```

Applying the policy to a step:

```java
.faultTolerant()
.retryPolicy(customPolicy)
```

**Warning:** When choosing `retryPolicy(customPolicy)`, the Spring Batch 5.2 `FaultTolerantStepBuilder` Javadoc notes that `retryLimit(...)` and builder-level `backOffPolicy(...)` are **ignored**. If backoff is needed with a custom policy, design and test proper integration rather than adding both on the builder and assuming retry budget + delay work as before.

In addition:

- Traversing the cause chain is helpful only when the **cause chain accurately reflects business semantics**. Never retry an operation with an uncertain outcome simply because the root cause is a network timeout.
- Verify behavior when multiple classes in a hierarchy match. Test with real exceptions rather than guessing from a map.
- Avoid retrying wrapped errors purely to "preserve type" while losing commit/operation context.
- When using `RetryListener` or metrics, log the **outer exception**, **root cause**, and **phase**, without logging sensitive payloads.

### Where Should Exceptions Be Translated?

At the integration boundary (JDBC/HTTP/queue), translate technical failures into **meaningful domain exceptions**:

```java
// Intentional pseudocode, not a complete REST client.
try {
    paymentGateway.charge(requestWithIdempotencyKey);
} catch (Http429Exception e) {
    throw new RetryableRateLimitException(e.retryAfter(), e);
} catch (Http422Exception e) {
    throw new NonRetryablePaymentDataException(e);
} catch (TransportTimeoutException e) {
    throw new PaymentOutcomeUnknownException(e);
}
```

This prevents a "retry all `IOException`" rule from accidentally retrying already-processed payments. `PaymentOutcomeUnknownException` should route to reconciliation, **not** into an automatic retry whitelist.

## 9. Error Classification in ItemReader: Beware of Dropped Rows

`ItemReader.read()` has a special contract: when throwing an exception, the framework **does not necessarily have a concrete item** to identify. Whether retrying is safe depends on whether the reader preserves source position.

Anti-pattern:

```java
// ANTI-PATTERN — cursor/source already advanced before throwing.
@Override
public Invoice read() {
    Invoice item = delegate.read();
    validate(item); // throws RuntimeException
    return item;
}
```

If `delegate.read()` already consumed the record, retrying `read()` can read the **next record**, silently dropping the failing item without the framework noticing.

**Design guidance:**

- Deterministic file parse errors should be **non-retryable**; consider `skip(FlatFileParseException.class)` with a quota if the reader can advance cleanly past bad records and business rules permit.
- Retry temporary DB network errors during reads only when the reader can recover its connection/cursor or re-run the query **at the exact position**.
- Prefer paging readers or stable key-based reading when restart/retry is needed; still preserve snapshots, ordering, and checkpoints.
- Never confuse returning `null` with a non-retryable error: in `ItemReader`, `null` signals **end of input**, causing the job to complete with missing data if code swallows exceptions.
- Shared readers in a multi-threaded step require dedicated thread-safety verification; a retry classifier cannot fix cursor races.

### "File Not Found" Read Errors Should Usually Not Be Item-Retried

If an input file is deleted after a job starts, retrying `FileNotFoundException` 50 times just stalls the job. Usually you should fail with clear source/manifest info, fix infrastructure, and restart once the file/snapshot is restored. If files reside on eventually consistent storage with its own contract, implement a tested reader/launcher-level wait policy rather than retrying blindly.

## 10. Error Classification in ItemProcessor: Separate Business Validation from Remote Calls

`ItemProcessor.process(item)` receives an identified item; at the API level, re-invoking a pure processor is usually easier to reason about than retrying a reader.

Example:

```java
public Invoice process(Invoice input) {
    if (input.amount().signum() < 0) {
        throw new InvalidInvoiceException(input.sourceEventId());
    }
    return normalize(input);
}
```

`InvalidInvoiceException` is deterministic for the same input: retrying will not make a negative amount positive. If complete financial accuracy is required, **fail/quarantine** rather than silently skipping.

Conversely:

```java
public Invoice process(Invoice input) {
    ExchangeRate rate = rateClient.lookup(input.currency());
    return applyRate(input, rate);
}
```

If the rate service returns HTTP 503, retrying is acceptable **provided** the lookup causes no side effects. Still, enforce:

- per-attempt timeouts;
- retry limit + backoff/jitter;
- caching/circuit breakers during mass downstream outages;
- a consistent rate snapshot if business rules require identical results across restarts;
- no re-invoking side effects in the processor without idempotency.

**If the processor calls an API that creates a payment transaction**, it is no longer a pure processor. Chunk retries/rollbacks can trigger duplicate payments; move to an idempotent API or an outbox/workflow pattern.

## 11. Error Classification in ItemWriter: Rollbacks and Repeated Effects

`ItemWriter.write(Chunk)` receives **multiple items**. When one statement in a chunk fails, the writer may already have executed several SQL statements before the failure.

Example chunk `[A, B, C, D]`:

```text
BEGIN transaction
  INSERT A
  INSERT B
  INSERT C → deadlock
ROLLBACK transaction
BACKOFF / RETRY if policy allows
  A, B, and C may be passed to the writer again
COMMIT on success
```

With JDBC in the same transaction, rollback protects uncommitted inserts. However, if the writer calls HTTP, writes files, publishes to Kafka, or uses `REQUIRES_NEW`, those side effects **do not roll back** with the chunk.

### Duplicate Unique Key Errors Are Not Automatically Retryable

If `source_event_id=E-7` was already written:

- **Equivalent payload:** The writer can no-op per idempotency contract.
- **Differing payload:** Must throw `BusinessConflictException` for investigation/quarantine.
- **Updating to a newer state version:** Use an upsert with `WHERE existing.version < excluded.version` rather than treating stale records as retryable errors.

Catching `DuplicateKeyException` and retrying endlessly **never** turns a conflicting record into a valid one. In PostgreSQL, an unhandled unique violation (without `ON CONFLICT`) also aborts the current transaction; never catch it and keep issuing SQL in that same transaction.

### Retryable Writer Exceptions Still Require an Idempotent Writer

Even for network/transient errors, the previous attempt might have committed downstream while the response was lost. Unique business keys, payload hashes, outboxes, or target idempotency keys must protect replays. **"Retryable" does not mean "no need for duplicate protection."**

## 12. RetryLimit, Backoff, and Retry Exhaustion

An exception classified as **retryable** still must never retry indefinitely.

Example:

```java
.retry(CannotAcquireLockException.class)
.retryLimit(3)
.backOffPolicy(backoff)
```

For an item failing continuously:

| Attempt | Outcome | Next Action |
| ---: | --- | --- |
| 1 | Deadlock | Backoff, then attempt 2 |
| 2 | Deadlock | Backoff, then attempt 3 |
| 3 | Deadlock | Retries exhausted → recovery/skip/fail per policy |
| 4 | None | No fourth attempt allowed for the same retry context |

**`retryLimit(3)` includes the initial attempt** in Spring Batch 5.2. Effectively, `retryLimit(0)` and `retryLimit(1)` both try only once (no retries) in the 5.2 builder.

### Backoff Is Part of the Retry Decision

| Policy | Benefit | When Appropriate |
| --- | --- | --- |
| Fixed delay | Predictable and easy to test | Brief deadlocks, few workers |
| Exponential | Eases frequency during prolonged outages | DB/API recovering gradually |
| Exponential + jitter | Spreads retry timing across workers | Large clusters, 429/503, thundering herd |
| Honor `Retry-After` | Aligns with server quota | APIs with explicit retry contracts |
| No retry | Fails early | Bad data, schema errors, unrecoverable conflicts |

If 50 workers retry a DB error with a fixed 100 ms delay, they wake up together and recreate contention. Jitter desynchronizes phases; lowering concurrency or tripping a circuit breaker can matter even more than lengthening delays.

**Never use backoff to "wait for data to fix itself"** when a CSV holds a bad amount: retry classification must reject non-retryable errors before computing delays.

## 13. Skip Policy: Non-Retryable Errors Can Still Continue or Stop

Three outcomes on deterministic errors:

1. **Fail step:** Data must be 100% accurate or cannot be safely isolated.
2. **Quota-bounded item skip:** Business rules allow dropping a few bad items into quarantine/audit.
3. **Intentional filtering:** Processor returns `null` when an item is out of scope. This is **not an exception-driven skip**.

Example:

```java
.faultTolerant()
.retry(CannotAcquireLockException.class)
.retryLimit(3)
.skip(FlatFileParseException.class)
.skip(InvalidInvoiceException.class)
.skipLimit(10)
.noSkip(BusinessConflictException.class)
```

`skipLimit(10)` counts total read/process/write skips **per `StepExecution`**, not 10 across the whole `JobInstance` when using multiple partitions.

### Why Never Skip SQL/System Errors?

If the database goes down for two hours and the job permits `skip(DataAccessException.class)`, the job can drop thousands of valid records and still report `COMPLETED` with severely incomplete output. That is **data corruption, not good fault tolerance**.

Enforce a **post-manager/partitioning quality gate**: total skips, rejected-record ratio, checksum/record counts, and quarantine lists must pass checks before publishing.

### Custom SkipPolicy Can Override skipLimit

When supplying `skipPolicy(custom)`, Spring Batch 5.2 does not automatically enforce `skipLimit(...)` as it does with standard classifiers. The custom policy must enforce limit logic itself if required. Likewise, a custom `retryPolicy(...)` replaces basic builder retry config; see the following sections.

## 14. noRollback Is Not a Way to Mark Non-Retryable Errors

A dangerous misconception: "This exception is non-retryable so we don't need rollback."

**False.** Retryability and rollback are two independent axes. A business conflict error needs no retry, yet the transaction that already wrote two earlier rows must still roll back if the chunk cannot commit validly.

Spring Batch 5.2 provides `noRollback(Class<? extends Throwable>)` with a **limited** contract; its Javadoc states it applies to exceptions that can be ignored during read/process phases. For errors inside **`ItemWriter`**, this setting is ignored per Javadoc because skip/retry cannot be guaranteed safely without rolling back.

| Phase | Non-Retryable Error | Rollback / Handling |
| --- | --- | --- |
| Read | Skippable parse error | Follows step read/skip rules; not necessarily rolled back |
| Process | Business validation failure | Skip or fail; rollback depends on lifecycle/policy |
| Write | Constraint/business conflict | Normally rolls back chunk to prevent partial writes |
| External API | Timeout with unclear outcome | DB rollback does not undo API side effects |
| `JobRepository` | Metadata optimistic conflict | Never use `noRollback` to mask corrupted state |

**Never** add `noRollback(Exception.class)` to "preserve already-written rows" when the writer fails. In PostgreSQL, many SQL errors invalidate the transaction and require rollback; forcing execution forward can desynchronize checkpoints from data.

## 15. Stateful Retry and Item Identity Across Rollbacks

For process/write failures inside chunks, Spring Batch uses **stateful retry** to track an item's failures across rollbacks.

Example:

```text
item E-42 attempt #1: deadlock → rollback
item E-42 attempt #2: deadlock → rollback
item E-42 attempt #3: success → commit
```

Extension points on `FaultTolerantStepBuilder` 5.2:

- `keyGenerator(KeyGenerator)`: specifies stable identity for retry contexts.
- `retryContextCache(RetryContextCache)`: holds context across transactions.
- `retryPolicy(RetryPolicy)`: customizes classifier/quota.
- `backOffPolicy(BackOffPolicy)`: waits before next attempt on the builder's standard retry path.

If a mutable item alters fields used in `equals`/`hashCode` between attempts, the framework can lose track of the original item. Use immutable records with stable business keys or a tested key generator.

**Retry state does not automatically survive JVM crashes.** After a worker dies, `JobRepository`/`ExecutionContext` drives restart; in-memory retry counts may reset. If you need *"an event tried at most five times **across multiple `JobExecution`s and broker redeliveries**,"* maintain a dedicated attempt ledger or workflow.

### Non-Retryable After a Retryable Failure

If an item hits a deadlock on attempt 1 (retryable) but hits a source ID conflict on attempt 2 (non-retryable), the policy must stop retrying based on the **current** error. Never burn remaining retry budget just because the first error was transient.

## 16. Scaling: More Workers Make Error Classification Even More Critical

```mermaid
flowchart TD
    M["Manager / Job"] --> P["Parallel chunks / partitioned workers"]
    P --> A["Worker A"]
    P --> B["Worker B"]
    P --> C["Worker C"]
    A --> DB[("Database / remote API")]
    B --> DB
    C --> DB
    DB -. "transient deadlock" .-> A
    DB -. "permanent schema error" .-> B
    DB -. "lost response: outcome unknown" .-> C
    A --> RA["Bounded retry + jitter"]
    B --> FB["Fail / investigate migration"]
    C --> QC["Idempotency + reconciliation"]
```

With 100 partitions each hitting three retryable errors, extra aggregate workload can be huge. `retryLimit(3)` caps per **retry context/item**, not a cluster-wide shared quota.

### Multi-Threaded Step

Concurrent chunks share resources, raising deadlocks and lock timeouts. Errors may genuinely be transient, yet if every chunk collides on the same hot key, retries merely treat a **symptom**, not the root cause. Check reader/writer thread safety, lock order, and data partitioning.

### Parallel Steps

Two independent flows can update shared tables/rows. If DB errors stem from missing indexes or reversed lock ordering, raising retries only partially masks symptoms. When business rules fail, separate error handling per flow instead of sharing one broad classifier.

### Local Partitioning

Each partition gets its own `StepExecution`. One partition can fail on deterministic data errors while others commit. Retry budgets are scoped to each worker step, and restarts must keep partition identities/manifests stable.

### Remote Partitioning

The manager dispatches partitions to worker processes. Message delivery failures, timeouts, and worker crashes belong to the **orchestration layer**, not automatically the same exception family retried in `ItemWriter`. If an old worker stays alive when a partition is re-dispatched, duplicate executions and metadata optimistic locking conflicts can occur.

### Remote Chunking

Broker redelivery of `ChunkRequest` differs from Spring Batch's per-item retry. A chunk that already committed to the DB before losing ACK/reply can be redelivered. **Never** treat broker redelivery as a non-retryable error that drops messages; require idempotent writers and a valid reply/manager recovery protocol.

## 17. Separating Retries Across Three Layers to Avoid Call Multiplication

Suppose:

- The HTTP client has `@Retryable(maxAttempts=3)`;
- the worker step has `retryLimit(3)` for thrown exceptions;
- the broker can redeliver chunks 4 times per policy.

Along a continuous failure path, a single business request can be tried many times under a simple worst-case multiplicative model:

```text
3 HTTP attempts / step attempt
× 3 step attempts / broker delivery
× 4 broker deliveries
= up to 36 HTTP invocations (under the example's assumptions)
```

Spring Batch does not guarantee this exact count; chunk rollbacks/scans, concurrency, or early-stop policies can change real behavior.

**Assign retry ownership:**

| Layer | Errors to Handle | Cannot Replace |
| --- | --- | --- |
| HTTP/JDBC client | Brief timeouts / connection retries on safe operations | Item/chunk retry and transaction state |
| Spring Batch Step | Retryable process/write errors of items/chunks | Broker redelivery / job restarts |
| JMS/AMQP broker | Consumer disconnects, un-ACKed messages | Business retries and DB idempotency |
| Scheduler/JobOperator | `FAILED` steps/jobs, dead worker nodes | Exactly-once business effects |

Never enable broad retries at every layer assuming throughput will rise. Retry amplification usually creates **far more work** right when downstream is overloaded.

## 18. Monitoring: Catching Misconfigured Classifiers with Data

A solid retry classifier must be measured and tuned against real errors.

| Signal | Meaning |
| --- | --- |
| `retry_attempt_total` by exception family and processing phase | How many transient errors are being retried |
| `retry_success_after_attempt` | Percentage of errors recovering on attempt 2/3 |
| `retry_exhausted_total` | Retryable errors that still failed |
| `non_retryable_failure_total` | Deterministic errors failing immediately |
| `skipped_item_total` + quarantine count | Records bypassed per business policy |
| `rollbackCount`, `commitCount` | Transaction and recovery overhead |
| `chunk_duration_p95/p99` | Impact of backoff and rollbacks |
| DB lock wait / connection pending | Whether retries are adding contention |
| Broker redelivery / DLQ depth | Transport-layer retries, separate from Step retries |
| Business duplicate conflicts | Whether writer idempotency is catching mismatches |

**Never use `rollbackCount` as a proxy for retry count.** A rollback can have multiple causes; each attempt can trigger reprocessing or write scans.

Example structured log:

```text
INFO  job=invoiceImport step=invoiceImportStep
      phase=WRITE eventKeyHash=... retryable=true
      exception=CannotAcquireLockException attempt=2
      decision=BACKOFF_AND_RETRY

WARN  job=invoiceImport step=invoiceImportStep
      phase=PROCESS eventKeyHash=... retryable=false
      exception=InvalidInvoiceException decision=QUARANTINE

ERROR job=invoiceImport step=invoiceImportStep
      phase=WRITE eventKeyHash=... retryable=false
      exception=BusinessConflictException decision=FAIL
```

These fields are an **application log template**, not format generated automatically by Spring Batch. Use `RetryListener`, `SkipListener`, and `StepExecutionListener` to add observability at exact lifecycle points; avoid logging full payloads or PII.

Do not put `eventId`, `stepExecutionId`, or `jobExecutionId` into Prometheus labels to avoid high cardinality. Keep correlation IDs in access-controlled logs/traces; tag metrics only with low-cardinality fields like `jobName`, `stepName`, `exceptionFamily`, and `outcome`.

## 19. Testing Exception Classification Systematically

Tests must assert not only **whether the Step finished `COMPLETED` or `FAILED`**, but also that each exception takes the **exact retry/skip/fail path**, expected side-effect counts, and restartability.

### Required Test Matrix

| Case | Injected Error | Configuration | Expectation |
| --- | --- | --- | --- |
| T1 | `CannotAcquireLockException` twice, 3rd succeeds | Retry limit 3 | Recovers and commits, no duplicates |
| T2 | `CannotAcquireLockException` continuously | Retry limit 3 | Exhausted → fails when not skipped |
| T3 | `InvalidInvoiceException` | Skip validation only | Zero retries; skips if quota remains |
| T4 | `FlatFileParseException` | Skip parse error | Reader advances cleanly to next item, no other rows lost |
| T5 | `BusinessConflictException` | `noRetry + noSkip` | Fails fast, never silently ignored |
| T6 | `BadSqlGrammarException` | Not in whitelist | Fails fast, zero retries |
| T7 | `CompletionException(CannotAcquireLockException)` | Default/custom cause policy | Precisely observe whether policy traverses causes |
| T8 | Timeout after DB commit | Idempotent key + reconciliation | Zero duplicate side effects |
| T9 | Concurrent workers inserting same key | DB unique constraint | Single effect; conflicts classified properly |
| T10 | Custom `retryPolicy` | Custom policy | Builder-level `retryLimit`/backoff not misunderstood |
| T11 | Job restart after crash | Stable input snapshot | Zero missing/duplicate business events |
| T12 | Broker chunk redelivery | At-least-once transport | Dedup does not rely on Step `retryLimit` |

### Stub Writer for Testing Retry Classifiers

```java
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.batch.item.ItemWriter;
import org.springframework.dao.CannotAcquireLockException;

// Test only one item/chunk so attempts are easy to observe.
AtomicInteger attempts = new AtomicInteger();

ItemWriter<String> flakyWriter = chunk -> {
    int n = attempts.incrementAndGet();
    if (n <= 2) {
        throw new CannotAcquireLockException(
                "Synthetic transient lock contention");
    }
    // Execute test effect; with a real DB, participate in transaction.
};
```

Use `chunk(1)`, `retry(CannotAcquireLockException.class)`, and `retryLimit(3)` to verify two failures followed by success. For `InvalidInvoiceException`, use a stub processor throwing the deterministic exception and assert the writer never receives the skipped item.

**Warning:** `AtomicInteger` in tests only illustrates **a single item**. Never use a global counter to control per-item retries in a production multi-threaded step. For stateful retries, tests must keep item identity stable and observe behavior across rollbacks.

### Verifying Retry Counts with the Right Tools

- Use `RetryListener` to record exception types/attempts.
- Use `SkipListener` to confirm faulty items skip in the right phase.
- Query `JobExplorer` to inspect `StepExecution` status and skip/rollback counts.
- Count business rows/unique keys in the output DB and verify payloads.
- Run integration tests with real datasources, transaction managers, and connectors, not only mocked `ItemWriter`s.
- Test killing processes before/after commit and restarting the same `JobInstance` against immutable source data.

A unit test checking "retried once" does not prove safety when a remote worker dies after a DB commit.

## 20. Troubleshooting: When Errors Are Misclassified

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| Transient DB error not retried | Actual exception class misses whitelist | Log wrapper/root cause/SQLSTATE; update classifier with tests |
| Data error retried repeatedly | `retry(Exception.class)` too broad | Whitelist transient errors; skip/fail permanent ones |
| `noRetry` not working as expected | Using `retryPolicy(custom)` or different hierarchy | Check Javadoc/policy and test exception subtype |
| `retryLimit(3)` only retries twice | Initial attempt counts toward limit | Expected Batch 5.2 contract |
| Non-retryable exception gets skipped | `skip(...)` too broad or custom `skipPolicy` | Use `noSkip(...)`; fix policy per business rules |
| DB permission error retries endlessly | Classifier treats all `DataAccessException` as transient | Narrow whitelist; fail and fix privileges/schema |
| Retries drop records in reader | Reader advanced cursor before throwing | Build retry-safe reader with accurate snapshots/offsets |
| Writer retries create duplicates | Side effect outside chunk TX or missing business key | Add idempotency / unique constraint / outbox |
| Retries worsen DB pool exhaustion | Many workers + no backoff + lock hotspots | Add jitter, reduce concurrency, fix lock ordering |
| Seeing metadata optimistic locking | Two updaters using stale `StepExecution` / remote duplicate | Fix ownership; never skip metadata exceptions |
| Custom `retryPolicy` yet backoff does not run | Builder-level backoff ignored | Fix wiring per 5.2 API and test timing |
| Job `COMPLETED` with missing output | System errors configured as skippable | Tighten skip classifier / add quality gate |
| Broker retries exceed `retryLimit` | Middleware has separate redelivery policy | Design separate backoff/DLQ and idempotency |
| Job restart resets retry attempts | In-memory context is not persisted attempts | Use durable attempt ledger if cross-run quota needed |
| HTTP timeout causes double charge | Uncertain outcome retried like idempotent GET | Provider idempotency key, lookup/reconciliation |

### Short Runbook

1. Collect `jobExecutionId`/`stepExecutionId`, job name, read/process/write phase, stack trace, and incident timestamp.
2. Identify **outer/root-cause** exception, SQLSTATE, or HTTP code; never guess from message strings.
3. Check transaction outcome: could the DB/API have already committed?
4. Cross-check the error against your classifier table and deployed policy version.
5. Check retry/skip limits, backoff, worker count, DB lock waits, and input data.
6. Assess committed effects, dedup keys, checkpoints, and restartability.
7. Fix policy/source/infrastructure and test fault-injection scenarios in a staging-like environment.
8. Restart only through the valid lifecycle once data and metadata are reconciled.

Never resolve incidents by manually editing `BATCH_STEP_EXECUTION.VERSION` or forcing `BatchStatus.COMPLETED` to bypass a failed job.

## 21. Comprehensive Hands-On Exercises

**Exercise 1 — Build a classification table.** Given 20 errors across JDBC, parsers, processors, and HTTP. For each error, document cause, phase, side-effect state, decision (`retry/skip/fail/reconcile`), timeout/backoff, and rationale.

**Exercise 2 — Transient whitelist.** Build a step with `retry(CannotAcquireLockException.class)`, `retryLimit(3)`. Inject two failures followed by success; measure attempts and committed DB rows.

**Exercise 3 — Permanent validation.** Inject one negative-amount invoice and one malformed CSV line. Enable skip quota 2. Verify zero retries for these errors and proper quarantine; a third skippable item must fail the step.

**Exercise 4 — Payload conflict.** Write `eventId=E-5` with amount 100, then resend the same ID with amount 999. Verify the writer throws `BusinessConflictException` with `noRetry`/`noSkip` and the existing row stays untouched.

**Exercise 5 — Wrapped cause.** Throw `CompletionException` wrapping `CannotAcquireLockException`. Compare default builder policy with `SimpleRetryPolicy(..., traverseCauses=true, defaultValue=false)`; record actual test behavior.

**Exercise 6 — Retries exhausted.** Force constant DB deadlocks with `retryLimit(3)`. Confirm the step fails once budget exhausts without infinite retries or falling back to skip without policy.

**Exercise 7 — Read retry safety.** Write a custom reader that consumes an item then throws; observe the dropped item. Fix the reader to advance position only upon successful read, then test restart/rollback.

**Exercise 8 — Writer retry.** Build a 4-item chunk, inject an error on item C after the writer processed A/B in the same transaction. Confirm proper rollback and zero duplicates after retry.

**Exercise 9 — Parallel worker contention.** Compare pools of 1/4/8 and fixed/jitter backoff on the same snapshot; measure deadlocks, retries, successful throughput, P95 chunk duration, and DB pool waits.

**Exercise 10 — Remote chunking.** Have a worker commit then crash before reply/ACK. Broker redelivers; prove business keys preserve idempotency even though broker-layer retries are outside `retryLimit`.

**Exercise 11 — Job-wide quality gate.** Partition data into four `StepExecution`s, each permitted to skip two items. Build an aggregation step that rejects the run if total skips exceed three, preventing low-quality output publication.

**Exercise 12 — Uncertain outcome.** Simulate a successful HTTP charge whose client times out. Query the outcome using the same idempotency key; demonstrate why blind retries cause double charges when providers lack dedup.

### Pre-Production Checklist

- [ ] Every key exception has an explicit **retryable / non-retryable / outcome-uncertain** decision.
- [ ] Retry whitelist is tight; never using blanket `retry(Exception.class)`.
- [ ] Deterministic data errors are not retried; skips are quota-bounded and quarantined where permitted.
- [ ] Business conflicts, schema/permission errors, and metadata corruption are never silently skipped.
- [ ] Tested real exception wrappers/cause chains and class hierarchies.
- [ ] `retryLimit`, `backOffPolicy`, `retryPolicy`, and `skipLimit` are not wired with conflicting overrides.
- [ ] Reader is retry-safe, processor avoids unsafe side effects, writer is idempotent.
- [ ] Strategy exists for network timeouts / uncertain outcomes, with outboxes/idempotency keys where needed.
- [ ] Per-`StepExecution` retry/skip budgets do not breach job-wide/cluster SLAs.
- [ ] Tested rollbacks, crash/restart, duplicate remote deliveries, and multi-worker contention.
- [ ] Metrics/logs cover attempts, exhausted retries, skips, non-retryable failures, and quality gates.
- [ ] No manual SQL edits to `JobRepository` metadata during error handling.

## 22. Official References

- [Spring Batch 5.2 — Configuring Retry Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/retry-logic.html)
- [Spring Batch 5.2 — Configuring Skip Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/configuring-skip.html)
- [Spring Batch 5.2 — Controlling Rollback](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/controlling-rollback.html)
- [Spring Batch 5.2 — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html)
- [Spring Batch 5.2 — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html)
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html)
- [Spring Batch 5.2.6 — FaultTolerantStepBuilder Javadoc](https://docs.spring.io/spring-batch/docs/5.2.6/api/org/springframework/batch/core/step/builder/FaultTolerantStepBuilder.html)
- [Spring Retry 2.x — SimpleRetryPolicy Javadoc](https://docs.spring.io/spring-retry/docs/2.0.x/apidocs/spring.retry/org/springframework/retry/policy/SimpleRetryPolicy.html)
- [Spring Framework — DataAccessException hierarchy](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/DataAccessException.html)
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [PostgreSQL — INSERT ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html)
- [PostgreSQL — Error Codes / SQLSTATE](https://www.postgresql.org/docs/current/errcodes-appendix.html)

> **Version & Scope Note:** This article uses `FaultTolerantStepBuilder` from **Spring Batch 5.2.x** and `SimpleRetryPolicy` from Spring Retry 2.x. Some APIs change when upgrading to Spring Batch 6; check Javadoc for your exact application version. HTTP/JDBC classification examples represent **design policies** that must be validated against real datasource, driver, transaction manager, and downstream semantics. Code snippets are configuration fragments/beans, not replacements for integration tests.

**Remember:** **Retryable** errors can recover when tried again, **non-retryable** errors should skip/quarantine or fail rather than loop pointlessly, and **outcome-uncertain** errors require status verification before replay. Classify by **exception + processing phase + transaction/side-effect boundaries**, retry only approved errors, bound attempts/backoff, keep readers retry-safe, and make writers idempotent. When scaling Spring Batch, a well-tuned retry policy boosts resilience; an overly broad retry policy can **overload systems and corrupt data**.
