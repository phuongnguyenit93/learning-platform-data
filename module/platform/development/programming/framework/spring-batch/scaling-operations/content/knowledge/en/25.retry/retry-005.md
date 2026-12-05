# Chunk Retry Limits in Spring Batch

> **Chapter:** Retry  
> **Goal:** Accurately understand what `retryLimit` means in a chunk-oriented step, how attempts are counted, why retrying one item can cause **the entire chunk to roll back and re-run**, and how to combine retry limits with exception classification, backoff, skip, restart, idempotency, and multi-worker scaling. Examples use **Spring Batch 5.2.x**, Java 17, and Spring Retry.

## 1. The Problem: A Transient Error Fails the Whole Chunk

A batch job imports 10 million transactions, with 100 items per chunk. A worker reads data, processes it, and writes to PostgreSQL. When two transactions contend for the same lock, the database may pick one transaction as a *deadlock victim*. The first write fails, yet trying again afterward can succeed.

If the job **does not configure retry**, an exception from the writer causes the chunk transaction to roll back by default and the step may transition to `FAILED`. With large datasets, halting the entire job over a fleeting deadlock is expensive.

If **unbounded** retry is configured, a prolonged system outage can keep the job spinning forever, pressuring the database and causing hundreds of workers to fire requests simultaneously.

The solution: **bounded retry**, scoped to **recoverable error types** and **item context**; when unrecoverable, transition to skip if business rules allow, or fail for investigation.

A typical configuration:

```java
.faultTolerant()
.retry(TransientDataAccessException.class)
.retryLimit(3)
```

These three lines do not mean "re-run the entire chunk exactly three times" nor do they mean "retry every exception." To understand accurately, separate the concepts of *chunk transaction*, *retryable item*, and *attempt count*.

## 2. What Does retryLimit Actually Count?

Per `FaultTolerantStepBuilder` in Spring Batch 5.2, `retryLimit(int)` sets the **maximum number of attempts for a failing item** when using the retry policy configured through the builder.

**The initial attempt counts toward the limit.** Thus, for a given item and a deterministic sequence of retryable errors:

| Configuration | Max Total Attempts for That Item | Retries After Initial Attempt | Meaning |
| --- | ---: | ---: | --- |
| `retryLimit(0)` | 1 | 0 | No retry |
| `retryLimit(1)` | 1 | 0 | No retry |
| `retryLimit(2)` | 2 | 1 | One retry opportunity |
| `retryLimit(3)` | 3 | 2 | Up to two retries |
| `retryLimit(5)` | 5 | 4 | Must weigh cost and backoff |

`retryLimit(0)` and `retryLimit(1)` both equate to "try once only" per the 5.2 builder API. Without an enabled retry policy, setting a high limit **does not automatically make an exception retryable**.

Distinguish clearly:

- **Attempt:** One framework try to process an operation inside a retry context.
- **Retry:** An additional try **after** the initial attempt.
- **Writer invocation:** One call to `ItemWriter.write(chunk)` — may hold multiple items and can occur outside a simple retry path due to rollbacks or write scanning.
- **Chunk transaction:** The commit/rollback unit. When the writer throws an exception, the **entire chunk transaction** normally rolls back.
- **`StepExecution`:** Metadata for the whole step run; not synonymous with a single retry context for all items.

**Counting caveat:** The limit applies per *retry context/item*; never use it to assert that calls to `write()` on a chunk, total SQL statements, `rollbackCount`, or message redeliveries always equal a fixed constant.

### Is retryLimit a Job-Wide Quota?

**No.** Suppose a job has 100,000 items and every single item hits two transient errors before succeeding. `retryLimit(3)` does not mean the whole job only gets three retries; it allows the retry policy to apply to eligible items during processing.

With partitioning, each worker step/`StepExecution` has its own execution and state; likewise, there is **no automatic job-wide retry quota** derived from `retryLimit`. If you want to halt the entire job when a retry storm crosses an operational threshold, add monitoring, a circuit breaker, or an orchestration policy.

## 3. Chunks, Transactions, and Rollbacks During Retries

Normal chunk processing follows this sequence:

```mermaid
flowchart TD
    R["Read up to N items"] --> P["Process each item"]
    P --> W["ItemWriter.write(chunk)"]
    W -->|Success| COMMIT["COMMIT chunk"]
    W -->|Error| ROLLBACK["ROLLBACK chunk transaction"]
    ROLLBACK --> RETRY{"Retryable exception<br/>and attempts left?"}
    RETRY -->|Yes| AGAIN["Retry per retry context<br/>may reprocess/rewrite chunk"]
    AGAIN --> W
    RETRY -->|No| SKIP{"Skippable<br/>and skip quota left?"}
    SKIP -->|Yes| RECOVER["Recovery/scan to isolate faulty item"]
    SKIP -->|No| FAIL["Step FAILED"]
    RECOVER --> COMMIT
```

The diagram explains the core principle. Spring Batch takes different paths for errors in `read`, `process`, and `write`; not every exception follows the exact same loop.

In a chunk example `[A, B, C, D]`:

1. The framework reads/processes four items.
2. The writer executes writes for A and B; on C, the database reports a deadlock.
3. The chunk transaction rolls back. If those JDBC commands participate in the same transaction, A and B are rolled back too.
4. The framework applies the retry policy for the error. The retry may cause operations for A/B to be **invoked again**, even though A/B did not cause the error.
5. Once the error recovers, a valid transaction commits the items to be written.
6. If the limit is exhausted, the step evaluates skip/fail options per configuration.

**An error on item C can force work for A and B to be redone.** This is why retry limits tie directly to chunk cost and writer idempotency.

### Why Not Keep a Deadlocked Transaction to Retry SQL?

When a transaction is marked rollback-only by the database or is no longer valid, you cannot simply catch the exception and continue on that same transaction as if nothing happened. For write errors that roll back, Spring Batch runs retry/recovery aligned with step transaction boundaries.

Avoid `try/catch` in a writer that "swallows" every exception: doing so can trick the framework into thinking the chunk succeeded, silently drop data, and hide real retries/rollbacks from tracking.

## 4. Attempt-by-Attempt Example with retryLimit(3)

Suppose item `INV-42` is processed and the writer hits a retryable error on the first two attempts:

| Attempt | Outcome | Can the Framework Continue? |
| ---: | --- | --- |
| 1 | Deadlock/transient exception | Retries remain |
| 2 | Transient exception again | Retries remain |
| 3 | Write succeeds | Commits when transaction/chunk is valid |
| 4 | Not needed | Item already succeeded |

If attempt 3 also fails, the retry policy grants no 4th attempt **for that same retry context**. The system then takes the recovery/skip/fail branch per other policies.

```text
retryLimit(3):
    Attempt #1 : FAIL (retryable)
    Attempt #2 : FAIL (retryable)
    Attempt #3 : SUCCESS
    Result     : Item can be written/committed in the chunk
```

Second example:

```text
retryLimit(3):
    Attempt #1 : FAIL (retryable)
    Attempt #2 : FAIL (retryable)
    Attempt #3 : FAIL (retryable)
    Retry exhausted
    → Skip only if a valid skip policy exists and quota remains
    → Otherwise step FAILED
```

This describes the **logical retry limit for one item**, not a trace promising exact SQL call counts. In a fault-tolerant writer with batch scanning and transaction rollbacks, valid items can also be re-invoked; test and measure actual invocations if business workflows have sensitive side effects.

### When a Retryable Error Turns Into a Non-Retryable Error

If attempt 1 throws `TransientDataAccessException` but a later attempt throws `IllegalArgumentException` due to bad data, the policy normally **does not keep retrying simply because limit remains**. Exception type and include/exclude rules decide whether another attempt is permitted.

Nor should you assume an exception wrapped through multiple layers will automatically match the retry classifier as expected. Inspect actual exceptions from the JDBC driver, Spring DAO, or ORM and test the policy accordingly.

## 5. Java 17 / Spring Batch 5.2 Configuration

Example importing invoices from an existing reader, validating via a processor, and writing to PostgreSQL. Only transient database errors are retried; data errors are skipped under a low quota; business conflicts are never swallowed.

Illustrative target table:

```sql
CREATE TABLE invoice_import (
    event_id VARCHAR(128) PRIMARY KEY,
    invoice_id VARCHAR(128) NOT NULL,
    amount NUMERIC(18, 2) NOT NULL
);
```

Worker step configuration:

```java
package com.example.batch.retry;

import java.math.BigDecimal;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.retry.backoff.FixedBackOffPolicy;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration(proxyBeanMethods = false)
public class InvoiceRetryStepConfig {

    public record Invoice(
            String eventId,
            String invoiceId,
            BigDecimal amount) {
    }

    public static class InvalidInvoiceException
            extends RuntimeException {
        public InvalidInvoiceException(String eventId) {
            super("Invalid invoice event: " + eventId);
        }
    }

    @Bean
    public ItemProcessor<Invoice, Invoice> validateInvoiceProcessor() {
        return invoice -> {
            if (invoice.eventId() == null
                    || invoice.eventId().isBlank()
                    || invoice.invoiceId() == null
                    || invoice.invoiceId().isBlank()
                    || invoice.amount() == null
                    || invoice.amount().signum() < 0) {
                throw new InvalidInvoiceException(
                        invoice.eventId());
            }
            return invoice;
        };
    }

    @Bean
    public ItemWriter<Invoice> invoiceWriter(JdbcTemplate jdbc) {
        return chunk -> {
            for (Invoice item : chunk) {
                jdbc.update("""
                    INSERT INTO invoice_import
                        (event_id, invoice_id, amount)
                    VALUES (?, ?, ?)
                    ON CONFLICT (event_id) DO NOTHING
                    """,
                    item.eventId(),
                    item.invoiceId(),
                    item.amount());
            }
        };
    }

    @Bean
    public Step invoiceImportStep(
            JobRepository repository,
            PlatformTransactionManager transactionManager,
            @Qualifier("invoiceReader") ItemReader<Invoice> reader,
            @Qualifier("validateInvoiceProcessor")
                    ItemProcessor<Invoice, Invoice> processor,
            @Qualifier("invoiceWriter") ItemWriter<Invoice> writer) {

        FixedBackOffPolicy backOff = new FixedBackOffPolicy();
        backOff.setBackOffPeriod(300L); // 300 ms between retries

        return new StepBuilder("invoiceImportStep", repository)
                .<Invoice, Invoice>chunk(100, transactionManager)
                .reader(reader)
                .processor(processor)
                .writer(writer)
                .faultTolerant()
                .retry(TransientDataAccessException.class)
                .retryLimit(3)
                .backOffPolicy(backOff)
                .skip(InvalidInvoiceException.class)
                .skipLimit(5)
                .build();
    }
}
```

**Explanation of each key configuration:**

- `chunk(100, transactionManager)`: each chunk processes up to roughly 100 input items under chunk mechanics, with transactions managed by the transaction manager.
- `faultTolerant()`: enables the fault-tolerant builder; **does not automatically make every error retryable/skippable**.
- `retry(TransientDataAccessException.class)`: exceptions in Spring DAO's transient data access family are included in the retry policy. You may need to **narrow this further** depending on error sources.
- `retryLimit(3)`: maximum of three attempts per item per policy, including the initial attempt.
- `backOffPolicy(backOff)`: adds delay before the next attempt; by default the builder provides no useful backoff for prolonged system glitches.
- `skip(InvalidInvoiceException.class)`: allows discarding **business-invalid** items; it does not mean retrying those items.
- `skipLimit(5)`: caps total read/process/write skips for the `StepExecution`; needing to skip past this cap fails the step.
- If an exception falls outside allowed retry/skip groups, the step takes the default failure path.

**Sample code limitations:** `invoiceReader`, `Job`, `JobRepository`, PostgreSQL datasource, and infrastructure beans are not implemented here. You need compatible Spring Batch 5.2 / Spring Retry dependencies and integration tests against a real DB.

**Idempotency limitation:** `ON CONFLICT DO NOTHING` only prevents re-inserting the same `event_id`; it can mask a scenario where the same event ID arrives with a different amount. In production, use business versions/payload hashes to detect conflicts rather than treating every duplicate as valid.

## 6. Not Every Exception Should Be Retried

Retry is valuable when errors are **non-deterministic**: a subsequent try can succeed without changing data or code.

| Error Type | Example | Retry? | Why? |
| --- | --- | --- | --- |
| Transient database contention | Deadlock, lock timeout | Bounded | A fresh transaction can run once locks release |
| Brief connection drop | Fleeting connection timeout | Depends on resource state | Recoverable, but check client/cursor |
| Downstream rate limiting | HTTP 429 with `Retry-After` | Conditionally | Only if request is idempotent; honor backoff |
| Invalid CSV data | Bad number format, missing column | Usually no | Re-reading will not fix malformed data |
| Business rule violation | Negative amount, unsupported currency | No | Must skip/quarantine or fail |
| Non-equivalent duplicate business key | Same ID, two differing payloads | No | Conflict; requires investigation |
| Bad schema / missing DB privileges | SQL syntax error, permission denied | No | Retrying does not alter configuration |
| Transaction already rollback-only | Broken DB transaction | Never reuse same TX | Needs a valid transaction via framework |
| `OutOfMemoryError`, severe JVM errors | Heap or stack exhausted | No | Never handle as a retryable business exception |
| Metadata optimistic locking error | Two updaters writing stale `StepExecution` | Do not retry blindly | Fix ownership and execution coordination |

Avoid:

```java
// ANTI-PATTERN: masks programming/data/infrastructure bugs.
.faultTolerant()
.retry(Exception.class)
.retryLimit(1000)
```

Overly broad configuration can trigger a **retry storm**, keeping DB and CPU busy while the underlying root cause cannot self-heal. If rules for multiple error types are needed, use explicit whitelists with `retry(...)`/`noRetry(...)` or a tested `retryPolicy(...)`.

### Errors Coming from ItemProcessor

If the processor throws a retryable exception (e.g., temporary cache/service read failure), the framework may call `process(item)` again. The processor must ensure deterministic results or that repeated calls cause no dangerous side effects.

If the processor deterministically throws `InvalidInvoiceException`, `skip(InvalidInvoiceException.class)` fits better than repeated retries. Returning `null` from `ItemProcessor` is **filtering**, not an exception-driven retry or skip.

## 7. Retry Differs Across Reader, Processor, and Writer

The three failure locations carry different contracts:

| Phase | Does the Framework Know the Specific Item? | What to Check |
| --- | --- | --- |
| `ItemReader.read()` | Not necessarily: read call failed before returning an item | Does the reader preserve position when throwing? |
| `ItemProcessor.process(item)` | Yes, item was passed in | Is the processor safe to invoke again? |
| `ItemWriter.write(chunk)` | Receives **multiple items**; error may not pinpoint one | Rollbacks, writer re-calls, scan/skip, side effects, idempotency |

### Retry in ItemReader: Does Not Automatically Re-Read the Same Row

A custom reader written like this:

```java
// ANTI-PATTERN: cursor already advanced before validation.
@Override
public Invoice read() {
    Invoice item = underlyingReader.read(); // already consumed source
    validateOrThrow(item);                   // throws exception
    return item;
}
```

Retrying `read()` may fetch the **next item**, dropping the faulty item without entering skip handling as intended. When reading from a transactional queue, rollback can redeliver the message; from a plain file or cursor, semantics differ.

For transient read errors, design readers to update checkpoints/cursors only after a successful read or support reliable repositioning. Never retry a deterministic parsing error hoping the line fixes itself.

### Retry in ItemProcessor

Input `item` is already read; re-invoking the processor does not re-read from the source at the API level. However, on transaction rollback, **other items in the chunk** may be reprocessed. If the processor makes HTTP calls or writes caches, those side effects can repeat too.

### Retry in ItemWriter

A writer exception can occur after earlier items in the chunk were already written within the transaction. Upon rollback, uncommitted changes in that chunk are undone **provided they participate in the same transaction**.

During retries or when scanning to isolate a skippable item, the writer may be called again for one or multiple items. Thus, never interpret `retryLimit(3)` as "writer runs exactly three times" for all chunks, and never use writer invocation count as the committed transaction count.

## 8. Stateful Retry and Item Identity Across Rollbacks

In transactional chunk processing, retrying `process`/`write` typically requires preserving **an item's failure state across rollbacks**. This is known as *stateful retry*.

```text
Attempt 1 of item K
    PROCESS/WRITE fails
    ROLLBACK chunk
    store retry state for K

Next time item K enters processing
    look up retry context for K
    if budget remains → next attempt
    if budget exhausted → recovery/skip/fail
```

Spring Batch 5.2 provides extension points such as:

- `keyGenerator(KeyGenerator)`: defines item identity for looking up retry context across rollbacks.
- `retryContextCache(RetryContextCache)`: context cache supporting stateful retry across transactions.
- `retryPolicy(RetryPolicy)`: defines custom retry rules instead of basic limit + classifier.
- `backOffPolicy(BackOffPolicy)`: controls wait intervals before retries when the builder uses a compatible policy.

A common design flaw: mutable item types lacking stable identity; fields mutate during processing and `equals`/`hashCode` change too. When the framework looks up the item after a rollback, the cache may miss the prior context.

**Recommendation:** Use immutable items (`record` with stable business identity) or configure a reliable key generator if needed; verify your reader, processor, and actual retry mechanism in the project.

### Does Retry Context Survive a JVM Crash?

Do not treat the default stateful retry cache as a **durable recovery store**. When a worker JVM dies and the job restarts, `JobRepository` and checkpoints govern which data gets re-read; in-memory retry attempts are typically **not preserved as a cross-restart quota**.

If you need a rule like *"an event may be attempted at most 5 times across multiple days and multiple JVMs,"* design a **durable attempt ledger** or message/workflow-level policy while keeping writers idempotent.

## 9. retryLimit, retryPolicy, and noRetry: Avoid Conflicting Config

In Spring Batch 5.2:

```java
.faultTolerant()
.retry(TransientDataAccessException.class)
.retryLimit(3)
```

is the simple way to configure classifier + limit. However, when an application supplies `retryPolicy(customPolicy)`, the custom policy is used **instead of** the builder's basic retry limit and retryable exception settings.

```java
// Illustrating the principle: customPolicy must be defined by the app.
.faultTolerant()
.retryPolicy(customPolicy)
```

Avoid writing:

```java
// MISLEADING: retryLimit(3) no longer controls the limit
// once retryPolicy(customPolicy) is supplied.
.faultTolerant()
.retry(TransientDataAccessException.class)
.retryLimit(3)
.retryPolicy(customPolicy)
```

If different limits per exception are required, a custom `RetryPolicy` may fit better than one global number. However, when introducing a custom policy, you must verify exception classification, attempt counts, wait timing, and compatibility with the step's stateful retry yourself.

`noRetry(SomeException.class)` explicitly excludes a group of exceptions from the retry classifier. This means **disallow retry**, not `skip(...)`; excluded exceptions can still fail the step unless a valid recovery/skip rule applies.

## 10. Backoff: Retry Limits Without Waiting Can Overload Systems

Attempt limits control **how many times**, whereas backoff controls **when to try again**.

If 20 workers hit lock contention simultaneously and retry immediately, requests collide again and fail further. Waiting briefly helps contention subside.

| Policy | Example | Pros | Things to Watch |
| --- | --- | --- | --- |
| No backoff | Retry immediately | Low latency on ultra-brief blips | Increases retry storm risk |
| Fixed backoff | 300 ms between attempts | Simple to configure and measure | Workers may stay synchronized |
| Exponential backoff | 200 → 400 → 800 ms | Eases pressure during prolonged outages | Needs max delay and deadline |
| Backoff with jitter | Varied delays across workers | Curbs "thundering herd" | Needs library/policy support and testing |
| Server-hint driven | HTTP `Retry-After` | Honors service quotas | Valid only if operation is safe to retry |

Assume `retryLimit(3)` and fixed 300 ms backoff. In an ideal sequential retry path, there are **at most two wait intervals** before the two extra attempts (≈ 600 ms delay), **excluding** DB latency, rollbacks, reprocessing, or queuing time. This is purely an arithmetic example, not an exact full-chunk SLA.

An executor with four worker threads blocked in backoff sleep reduces useful parallel throughput. During prolonged outages, a circuit breaker or intentional job stop is better than spinning up more workers to compensate.

## 11. Retry Exhausted and skipLimit: Two Independent Limits

`retryLimit` and `skipLimit` answer **two different questions**:

- **Retry limit:** Can an item hitting a retryable error be tried again?
- **Skip limit:** When processing fails, may that item be **skipped** under business policy and quota?

Example:

```java
.faultTolerant()
.retry(TransientDataAccessException.class)
.retryLimit(3)
.skip(InvalidInvoiceException.class)
.skipLimit(5)
```

| Scenario | Retry? | Skip? | Typical Outcome |
| --- | --- | --- | --- |
| Transient DB fails twice then succeeds | Yes | Not needed | Item processed successfully |
| Transient DB fails continuously, not in skip policy | Yes up to limit | No | Step `FAILED` after retries exhaust |
| Negative invoice amount, `InvalidInvoiceException` | No | Yes, if quota remains | Item skipped and step continues |
| 6th invalid invoice when quota is 5 | Per classifier | Quota exhausted | Step `FAILED` |
| Duplicate event with conflicting payload (fatal) | Not by default | Not by default | Step `FAILED`/quarantined per design |

If an exception matches **both retry and skip classifiers**, the framework can retry first and then evaluate recovery/skip once retries exhaust. However, never configure skipping systemic database errors just to make a job report `COMPLETED`; doing so can drop thousands of completely valid invoices while the DB is down.

**Skip quotas normally apply per `StepExecution`**, not automatically summed across the whole job when partitioning. With 10 partitions each having `skipLimit(5)`, job-wide skipped items can exceed 5; add a quality gate to block publishing if total skips violate SLA.

### Exhausting Retries Does Not Automatically Skip

Without a matching `skip(...)`, exhausting retries leads to an error/failure. `retryLimit(3)` alone never means "try three times and then drop the item."

### Distinguishing noRollback

Writer exceptions roll back the chunk by default, even when retry/skip logic is present. `noRollback(...)` is a specialized rollback setting for well-understood exceptions/resources; it does not make items retryable/skippable and **must never be used to force continuing on a database transaction already marked failed**.

## 12. Idempotency: Prerequisite for Safe Retries

At scale, an item can be re-invoked due to:

- processor or writer retries;
- chunk rollback and reprocessing;
- scanning to isolate a writer-failing item;
- restart after worker crash;
- remote chunking broker redelivery;
- duplicate or timed-out remote partition dispatches.

When every side effect stays inside the **chunk's single DB transaction**, rollback undoes uncommitted changes. Yet external non-transactional targets—HTTP, email, file output, Kafka/JMS, or a `REQUIRES_NEW` transaction—may already have committed.

| Writer/Effect | Risk on Retry | Mitigation |
| --- | --- | --- |
| `INSERT` each time with auto-generated ID | Duplicate rows | Unique business key, upsert/ledger |
| `UPDATE balance=balance+amount` | Double-crediting | Unique event/transfer ID and effect in same transaction |
| `ON CONFLICT DO NOTHING` | Can hide differing payloads for same ID | Compare hash/version or stored values |
| HTTP payment charge | Double charging | Provider-supported idempotency key |
| Send Kafka after SQL | DB/messaging not atomic | Transactional outbox + consumer dedup |
| Write to a single shared file | File double-appended/corrupted | Per-partition output, checkpoints, and publish protocol |
| Processor generates random UUID each time | Retries lose business identity | Stable source ID, immutable result |

### Business Key Example Surviving Restarts

```sql
CREATE TABLE imported_event (
    source_system VARCHAR(64) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    payload_sha256 CHAR(64) NOT NULL,
    amount NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (source_system, event_id)
);
```

The key `(source_system, event_id)` is independent of `JobExecution` ID, thread, or chunk sequence. Thus retries/restarts still recognize the same event.

**A database unique constraint does not replace idempotency on external services.** If an item calls a payment API, it must carry the same idempotency key end-to-end, including across Spring Batch or broker retries.

## 13. Scaling Threads/Partitions: Per-Item Retry Limit Is Not a System Load Limit

A local multi-threaded step can run four chunks concurrently across four threads. Each chunk hits separate transient errors and holds its own retry context. When scaling the pool from 4 to 16, `retryLimit(3)` stays identical, yet **contending DB transactions and request bursts during retries** can jump dramatically.

```mermaid
flowchart LR
    S["Single manager / Step"] --> P["TaskExecutor<br/>4 worker threads"]
    P --> A["Chunk A<br/>own retry context"]
    P --> B["Chunk B<br/>own retry context"]
    P --> C["Chunk C<br/>own retry context"]
    P --> D["Chunk D<br/>own retry context"]
    A --> DB[("DB / downstream service")]
    B --> DB
    C --> DB
    D --> DB
    DB -. "lock wait / timeout" .-> B
    DB -. "lock wait / timeout" .-> C
```

**What retryLimit does NOT cap:**

- Total items allowed to retry across the entire job.
- Concurrent chunks retrying at the same instant.
- Total requests to a database or HTTP endpoint across all workers.
- Maximum job runtime.
- Broker redelivery counts over JMS/AMQP.
- Number of job restarts after failures.

### Partitioning

Each partition has its own `StepExecution`, and the worker step runs its fault tolerance. One partition exhausting retries can fail while another partition already committed. Upon restart, completed partitions may be skipped under normal rules, yet writers still need idempotency for re-dispatched items.

### Remote Chunking and Remote Partitioning

- **Remote chunking:** The manager sends `ChunkRequest` over middleware; the broker can redeliver. `retryLimit` on the manager's fault-tolerant chunk step **does not automatically limit broker redeliveries** or worker request processing counts. Configure retries right where processing/writing actually happens, matching your Spring Batch Integration contract.
- **Remote partitioning:** Workers execute a dedicated step per partition; `retryLimit` can be configured **inside the worker step**. However, duplicate dispatch/transport, reply timeouts, and job/step restarts are separate layers.
- **Multiple JVMs:** Each process keeps its own in-memory retry context; never treat them as a shared quota or cluster-wide durable counter.

To prevent retry storms, combine limits, backoff, worker-level circuit breakers/throttling, concurrency caps, proper timeouts, and DB/broker monitoring.

## 14. Impact on Checkpoints, Restarts, and JobRepository

When a writer triggers rollback, `JobRepository` and `ExecutionContext` must reflect the **committed** checkpoint, not merely the last position the reader read past.

Bug when checkpoints are persisted improperly in custom code:

```text
Chunk A: reads IDs 101..200
Writer fails at ID 190
DB transaction ROLLBACK
Custom code still writes lastProcessedId=200 to an external store

Restart: reads starting from ID 201
→ silently loses all uncommitted data 101..200
```

Let `ItemStream` readers/writers manage state through Batch's lifecycle, keep source snapshots immutable, and test crashes/restarts. Never write checkpoints to a shared key from multiple workers/partitions without clear ownership and coordination.

### Retry State Is Not Restart State

| State | Where Typically Managed | Lifecycle |
| --- | --- | --- |
| Attempt count for a retrying item | Retry context/cache | During current step run; can be lost on JVM crash |
| Reader position/checkpoint | `ExecutionContext` + `JobRepository` | Supports restarts |
| `readCount`/`writeCount`/`rollbackCount` | `StepExecution` metadata | Execution statistics |
| Total tries of an event across runs | Application attempt ledger | Exists only if explicitly designed durably |
| Marker that event effect committed | Business database | Supports dedup across multiple `JobExecution`s |

If `JobRepository` resides in a different database than output data, the two transactions can commit out of sync. An item may commit business data while metadata fails to update; retry/restart can re-read the item. This is why **unique keys/idempotent writers** remain essential even when retry limits are tiny.

### Metadata Optimistic Locking Is Not an Error to Skip

`OptimisticLockingFailureException` from `JobRepository` can signal two updaters racing to update the same `StepExecution`. Never wrap it in `skip(Exception.class)` or blindly bump retry limits. Track down duplicate updaters, duplicate remote executions, races, or metadata misuse.

## 15. Testing Retry Limits with Simulated Failures

The easiest test to observe uses **one item/chunk** and a stub writer simulating transient errors on initial tries. Avoid real DB timeouts in unit tests when deterministic timing is needed.

```java
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.batch.item.ItemWriter;
import org.springframework.dao.TransientDataAccessResourceException;

// Dedicated to testing 1 item / 1 chunk.
// Do not use this global AtomicInteger to count per-item retries
// in a multi-threaded job with multiple items.
AtomicInteger attempts = new AtomicInteger();

ItemWriter<String> flakyWriter = chunk -> {
    int attempt = attempts.incrementAndGet();
    if (attempt <= 2) {
        throw new TransientDataAccessResourceException(
                "test-only temporary outage");
    }
    // Perform write or record success in test.
};
```

Pair with a worker step using `chunk(1, transactionManager)`, `retry(TransientDataAccessResourceException.class)`, and `retryLimit(3)`. With a stable input item, expect the job to survive the first two errors and succeed on the third attempt; verify actual invocation counts and counters via a step integration test.

Test matrix to cover:

| Test Case | Retry Limit | Stub Writer | Expectation |
| --- | ---: | --- | --- |
| T1 | 1 | Transient error on first try | No retry; step fails without skip |
| T2 | 2 | Fails once then succeeds | Recovers cleanly |
| T3 | 3 | Fails twice then succeeds | Recovers cleanly |
| T4 | 3 | Fails continuously | Retries exhausted; fails if not skipped |
| T5 | 3 | Throws non-retryable exception | Fails/skips by error type; limit does not apply |
| T6 | 3 | Deterministic data error, separate `skip` | No retry needed; skips while quota remains |
| T7 | 3 | DB commits then reply is lost | Writer must be idempotent on replay |
| T8 | 3 | Multiple partitions fail concurrently | No shared job-wide retry quota |

### Processor Tests Must Also Keep Items Stable

Use a fake processor with `Map<BusinessKey, AtomicInteger>` keyed by **business key**, not by reconstructed object instances. If the reader returns items whose identity changes after rollback, retry context tracking can break and the test should catch that bug.

**Note:** A test using a reader that cannot reset after rollback, non-transactional side effects, or a custom listener mutating `StepExecution` can behave differently from the theoretical one-item/three-attempts model. Fix the test setup rather than bumping retry limits to make it "pass."

## 16. Measuring Retries, Rollbacks, and Throughput Accurately

Looking solely at `StepExecution.rollbackCount` is insufficient to know how many retries occurred:

- A rollback can stem from a retryable exception, skip scan, transaction failure, or another error.
- One retry attempt can trigger multiple invocations across different phases.
- An already-processed item can be reprocessed/rewritten because another item in the chunk failed.
- Batch `writeCount` does not necessarily match **newly inserted** DB rows if the writer uses idempotent upserts/no-ops.
- A step can end `FAILED` even after some chunks/partitions committed.

Signals to capture:

| Metric/Log | Purpose |
| --- | --- |
| `retry_attempt_total` by exception family | Know error types and retry intensity |
| `retry_exhausted_total` | Spot items/contexts exhausting budget |
| `rollbackCount` | See rollback overhead and transaction health |
| `commitCount` | Track completed transactions in step |
| `readCount`/`writeCount`/`skipCount` | Track output per Batch semantics |
| `chunk_duration_p95` | Measure retry and backoff impact |
| `db_lock_wait`, `db_pool_pending` | Locate database bottlenecks |
| `worker_active`, `executor_queue_depth` | Detect concurrency overload |
| `duplicate_effect_detected` | Verify idempotency during replays |
| `dead_letter_backlog` | Track unrecovered work |

Reading a summary from `StepExecution` in `StepExecutionListener.afterStep`:

```java
@Override
public ExitStatus afterStep(StepExecution execution) {
    log.info(
        "stepExecutionId={} status={} commits={} rollbacks={} " +
        "read={} written={} skipped={}",
        execution.getId(),
        execution.getStatus(),
        execution.getCommitCount(),
        execution.getRollbackCount(),
        execution.getReadCount(),
        execution.getWriteCount(),
        execution.getSkipCount());
    return null;
}
```

This snippet assumes a `StepExecutionListener` and a declared logger. Reading counters at step completion helps summarize totals, yet **does not replace a `RetryListener`/metrics** when exact attempt counts are needed.

When emitting Prometheus metrics, avoid high-cardinality dynamic labels like `eventId`, `stepExecutionId`, or `jobExecutionId`. Use stable tags like `jobName`, `stepName`, exception family, and outcome; put IDs into structured logs/traces.

## 17. Tuning retryLimit by Real Cost

There is no single ideal retry limit for all workloads. Consider:

1. How likely is the transient error to clear within a given window?
2. How many connections, locks, and memory does each attempt hold?
3. Does backoff give the DB or API breathing room to recover?
4. How many chunks/partitions/workers run concurrently?
5. Do retries trigger non-transactional side effects?
6. Does the job have an SLA/deadline requiring stopping past an error threshold?
7. Is restarting from checkpoint cheaper than holding long retries?

### Illustrative Cost Model

Suppose an item needs 40 ms to process/write, and each failure adds 200 ms backoff. With `retryLimit(3)`, the worst-case path before exhaustion takes roughly:

```text
3 attempts × 40 ms + 2 backoffs × 200 ms = 520 ms
```

This is only an **estimate assuming one item and three attempts**. In practice, full-chunk rollbacks/reprocessing, SQL lock waits, listener overhead, read buffers, and concurrency can make actual costs much larger.

A hypothetical benchmark comparison:

| Config | Worker Threads | Retry Limit | Backoff | Job Duration | Observation |
| --- | ---: | ---: | --- | ---: | --- |
| A | 4 | 1 | None | 8 min, `FAILED` | Transient error halts step |
| B | 4 | 3 | 250 ms | 9 min, `COMPLETED` | Recovers with lower pressure |
| C | 8 | 3 | None | 14 min, many rollbacks | Contention and retry storm |
| D | 4 | 10 | 250 ms | 22 min, many requests | Risks blowing SLA on prolonged outages |

This table **only illustrates how to analyze trade-offs**, not a product benchmark. A job finishing `FAILED` in 8 minutes is never "better" than one finishing `COMPLETED` in 9 minutes simply for having shorter elapsed time.

### Tuning Approach

- Start with an explicit exception whitelist and a low limit, e.g., 2–3 attempts, informed by tests/SLIs.
- Measure recoveries at attempts 2, 3, and 4 in a production-like environment.
- Define a **circuit-breaking threshold** when consecutive items hit systemic failures; do not keep retrying across the entire affected dataset.
- Test raising/lowering worker counts while holding retry limit/backoff constant.
- Verify correctness after kill/restart and broker redelivery, not just throughput.
- Alert on retry exhaustion, P95 chunk duration, DB pool pending waits, and DLQ backlog.

## 18. Common Symptoms and Fixes

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Set `retryLimit(3)` yet no retries happen | Missing `retry(ExceptionType.class)` or exception mismatch | Check actual thrown exception and classifier |
| Expected 3 extra retries, got 3 total attempts | Initial attempt counts toward the limit | Interpret `retryLimit(3)` as 3 max attempts |
| `retryLimit(1)` never retries | Expected behavior | Set to at least 2 for one retry |
| Writer called more times than retry limit | Chunk rollback, reprocessing, write scan, or another item failed | Log per item/attempt; never treat invocation count as quota |
| DB retries keep failing despite sleep | DB is down or transaction/resource is broken | Fail and fix infrastructure; never retry forever |
| Batch retried cleanly yet target rows duplicated | Non-transactional writer, replay, or missing unique key | Fix transaction boundaries and idempotency |
| `skipLimit` exceeded across multiple partitions | Skip quota is per `StepExecution` | Add a job-wide data-quality gate |
| `retryPolicy(custom)` ignores `retryLimit` | Custom policy overrides builder settings | Inspect custom policy and its limits |
| Adding workers causes more rollbacks | DB lock contention/retry storm | Cap concurrency, apply proper backoff/jitter |
| File read retries skip rows | Reader advanced cursor before throwing | Make reader retry-safe with proper checkpoints |
| Retries fail to recognize the same item | Unstable business identity/`equals`/`hashCode` | Use immutable items or proper `KeyGenerator` |
| Attempts reset after restart | Default retry cache is not a durable ledger | Add persisted attempt tracking if business requires |
| Job runs endlessly despite small limit | Millions of items each have their own quota, or separate broker redelivery | Add SLA caps, circuit breaker, and global monitoring |
| `OptimisticLockingFailureException` appears | Metadata updated by multiple concurrent updaters | Fix execution ownership; do not blindly skip/retry |
| Message redelivered 20 times despite `retryLimit(3)` | Broker redelivery is separate from per-item retry | Configure listener/broker DLQ and independent dedup |

## 19. Hands-On Labs and Acceptance Criteria

**Lab A — Counting attempts accurately.** Create one item and a stub writer throwing `TransientDataAccessResourceException` on the first two calls. Configure `retryLimit(3)`, `chunk(1)`. Verify the item succeeds and confirm the limit includes the first attempt.

**Lab B — Exhausting the limit.** Stub writer always throws a transient error. Configure `retryLimit(2)` with no matching `skip`. Verify the step ends `FAILED` without infinite looping.

**Lab C — Exception classification.** Within one input source, inject one simulated deadlock, one deterministic parse error, and one business rule violation. Retry only the deadlock; route data errors through quota-bounded skip/quarantine or fail.

**Lab D — Retry and chunk rollback.** Build a 4-item chunk with a transactional DB writer, failing on the third item. Verify prior writes roll back and data after retry has no duplicates, even though the writer receives earlier items again.

**Lab E — Comparing backoff.** Compare no backoff, fixed 200 ms, and bounded exponential backoff under simulated DB contention. Record attempt counts, rollbacks, P95 chunk duration, and completion time.

**Lab F — Retry vs. skip.** Configure `retryLimit(3)` for transient errors and `skipLimit(2)` for data errors. Verify transient items retry, invalid items skip, and the third invalid item fails the step.

**Lab G — Multi-threaded step.** Run pools of 2/4/8 workers with a fixed input and idempotent writer. Measure DB lock waits, attempts, and throughput; observe that more workers can increase retries.

**Lab H — Partitioned restart.** Split data into four partitions with `@StepScope` readers and inject a failure in partition C. Restart the same `JobInstance`, verify `COMPLETED` partitions do not double-write, and unfinished partitions recover cleanly.

**Lab I — Remote redelivery.** Have a worker commit the business transaction and crash before broker ACK/reply. Confirm the message redelivers per broker config, the writer no-ops already-committed events, and broker redelivery counts are not bounded by the step's `retryLimit`.

**Lab J — Retry context identity.** Use a mutable item whose `equals`/`hashCode` depends on a field mutated by the processor. Observe unreliable retry tracking during rollbacks; fix with immutable identity or a key generator and re-verify.

**Lab K — Restart state and metadata.** Kill the process right after a committed chunk in a test environment. Inspect `StepExecution` via `JobExplorer`, compare target data before/after restart, and prove the idempotent writer protects replays.

### Pre-Production Acceptance Checklist

- [ ] Clearly distinguished **`retryLimit` = total attempts** from retries after the initial attempt.
- [ ] Retryable exceptions are whitelisted; data/fatal errors are not retried pointlessly.
- [ ] Appropriate backoff, total retry load caps, and timeouts/SLAs are configured.
- [ ] Chunk-level transaction rollbacks and processor/writer re-invocations are understood.
- [ ] Reader is retry-safe; processor is stateless; writer is idempotent.
- [ ] `skipLimit` is configured separately, with a job-wide data-quality gate if required.
- [ ] Custom `retryPolicy` is not used while assuming basic builder limits still apply.
- [ ] Item retries, broker redeliveries, and `JobInstance` restarts are clearly separated.
- [ ] Tested retry exhaustion, rollbacks, concurrency, and kill/restart.
- [ ] Logging/metrics cover attempts, retry exhaustion, rollbacks, DB waits, and duplicate effects.

## 20. Official References

- [Spring Batch 5.2 — Configuring Retry Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/retry-logic.html)
- [Spring Batch 5.2 — FaultTolerantStepBuilder API](https://docs.spring.io/spring-batch/docs/5.2.6/api/org/springframework/batch/core/step/builder/FaultTolerantStepBuilder.html)
- [Spring Batch 5.2 — Chunk-Oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html)
- [Spring Batch 5.2 — Batch Processing and Transactions](https://docs.spring.io/spring-batch/reference/5.2/transaction-appendix.html)
- [Spring Batch 5.2 — Controlling Rollback](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/controlling-rollback.html)
- [Spring Batch 5.2 — Configuring Skip Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/configuring-skip.html)
- [Spring Batch 5.2 — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html)
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html)
- [Spring Retry — Backoff Policies](https://github.com/spring-projects/spring-retry#backoff-policies)
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)

> **Version Scope:** Examples use the **Spring Batch 5.2.x** builder API, where `retryLimit(3)` caps **three attempts including the initial attempt** and `retryLimit(0/1)` performs no retries. Newer Spring Batch versions may change builders, types, and retry APIs; do not mix Spring Batch 5.2 code with Spring Batch 6 without checking Javadoc. Time/cost models and failure-injection scenarios are instructional examples, not benchmarks executed against this project.

**Remember:** `retryLimit` governs **an item's retry budget under a retry policy**, whereas the **chunk** is the transaction boundary that can roll back and re-run. `retryLimit(3)` grants up to three attempts—not three additional retries, not three `ItemWriter.write()` calls for the entire chunk, and not a job-wide/cluster-wide quota. Safe retries demand accurate exception classification, backoff, clear transactions, idempotent writers, and verified restarts when multiple workers run in parallel.
