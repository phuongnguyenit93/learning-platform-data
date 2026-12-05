# Recoverer After Retry Exhaustion in Spring Batch

> **Chapter:** Skip and Recovery
>
> **Module:** SPRING_BATCH_SCALING_OPERATIONS — Scaling Spring Batch for large data workloads with multi-threaded steps, parallel steps, partitioning, and distributed processing; measuring bottlenecks, ensuring thread safety, retry/restart, and selecting architecture based on real resource constraints. This lesson dives into the **endpoint of retries**, **controlled recovery patterns**, and how to avoid data loss or duplicate side effects across multiple workers.

## Learning Objectives

After this lesson, you will be able to:

1. Explain what **retry exhausted** means and distinguish recovery from skip, filter, rollback, and restart.
2. Distinguish **Spring Batch's fault-tolerant step** from **Spring Retry's `RetryTemplate` and `RecoveryCallback`**; avoid mistaking recovery for a default `StepBuilder` method.
3. Configure bounded retries, backoff, and post-exhaustion handling along three paths: **fail**, **audited skip**, or **defer/fallback with an explicit business outcome**.
4. Design a recoverer with an idempotency key, transaction/outbox, and replay workflow, avoiding false success when external systems have not processed the request.
5. Test retry thresholds, non-retryable exceptions, concurrent worker partitions, crash/restart, and output reconciliation.

## 1. When Retries Are Exhausted, What Must the System Decide?

Suppose a job imports 2 million orders. Inside `ItemProcessor`, a worker calls a customer-segment lookup service. Occasionally the service times out:

~~~text
ORDER-1001
   |
   +-- Call #1: timeout
   +-- Call #2: timeout
   +-- Call #3: timeout
   |
   +-- Retry budget exhausted: what next?
          A. Fail the worker/step so operations can fix it?
          B. Skip the item if the business permits dropping it?
          C. Persist a DEFERRED status for compensating processing?
          D. Return a fallback approved by the business contract?
~~~

**Retry** answers the question "should we re-attempt the failed operation?" **Recovery** answers a different question: "when retrying is no longer appropriate or attempts are exhausted, what state should the work transition into?"

A good recoverer **does not turn failure into success by default**. It must produce an outcome that is explainable, auditable, recoverable, and reconcilable.

### Four Outcomes to Distinguish

| Outcome | Meaning | Can Job Reach `COMPLETED`? | Safety Conditions |
| --- | --- | --- | --- |
| **Fail** | Do not continue because requirements are unmet | No, if the error fails the step/job | Save checkpoint and maintain a restart runbook |
| **Skip** | Accept removing the specific item from the normal flow | Possible, if within `skipLimit` | Exception is allowlisted; item is quarantined/replayed |
| **Defer** | Move work to a queue/waiting table with explicit state | Possible, per business contract | `DEFERRED` record persisted durably, idempotent, with a compensating worker |
| **Fallback** | Use an alternative result meeting business rules | Possible | Fallback is genuinely valid, monitored, and bounded |

For example, you cannot declare a payment successful just because a recoverer returned `true` after three timeouts. The API may have **already charged the card and lost the response**, or done nothing; you must query status via an idempotency key before deciding the next step.

## 2. Distinguishing Mechanisms in the Spring Ecosystem

The term "recoverer" can cause confusion because Spring applications have several error-handling mechanisms:

| Mechanism | Where It Runs | Behavior When Retries Are Exhausted |
| --- | --- | --- |
| `FaultTolerantStepBuilder` with `retry(...)` | Inside a **Spring Batch** fault-tolerant chunk step | Evaluates skip/fail config; does not automatically invoke an unregistered `RecoveryCallback` |
| `SkipPolicy` / `skip(...)` | Inside a Batch step | If exception is skippable and budget remains, skips item; fails if budget exhausted |
| `RetryTemplate` + `RecoveryCallback<T>` | **Spring Retry** invoked explicitly by application code | Invokes recovery callback when retries cannot continue, per template contract |
| `RetryTemplate` without recovery callback | Spring Retry | Propagates the error per template mechanics when retries fail |
| `JobOperator.restart(...)` | Spring Batch job operations | Creates a new execution for a restartable `JobInstance` |
| Quarantine/replay workflow | Application-designed | Compensates items after data/infrastructure issues are resolved |

**Note:** Spring Batch leverages retry concepts/mechanisms in fault-tolerant processing, but `RetryTemplate.execute(retryCallback, recoveryCallback)` is a **Spring Retry** API, not a built-in `.recover(...)` method on `FaultTolerantStepBuilder` in standard Batch 5.x configurations.

Do not add a `RetryTemplate` inside a processor **and** enable step-level retry for the same exception without accounting for total attempts: two stacked retry layers can multiply external service calls, increase load, and exhaust resources while the system is already degraded.

## 3. Decision Flow After Retries Fail

~~~mermaid
flowchart TD
    A["Read / Process / Write"] --> B{"Exception thrown?"}
    B -- "No" --> S["Normal result"]
    B -- "Yes" --> C{"Is exception retryable?"}
    C -- "Yes, attempts left" --> R["Backoff then retry"]
    R --> A
    C -- "No or exhausted" --> D{"Valid recovery policy?"}
    D -- "No" --> F["Propagate error / Step FAILED"]
    D -- "Skippable & budget left" --> K["Skip item + SkipListener<br/>quarantine"]
    D -- "Defer/fallback allowed" --> E["Explicit stateful result<br/>persisted durably"]
    K --> N["Continue chunk per policy"]
    E --> N
~~~

This diagram depicts **design choices**, meaning not every branch is governed by a single API. In Spring Batch, retry/skip can trigger rollbacks and chunk re-execution before classifying an item. With a manually invoked `RetryTemplate`, the recovery callback returns a value or throws an exception per application logic.

### Distinguishing Retry from Restart

- **Retry:** re-attempting an operation/item/chunk per policy within a single execution; usually bounded by attempt count and backoff.
- **Restart:** creating a new `JobExecution` for the **same `JobInstance`** after failure/stop; uses `JobRepository` and `ExecutionContext` to resume.
- **Recovery:** deciding an alternative outcome, deferring processing, or failing when retry is no longer effective.
- **Replay/reprocess:** reprocessing skipped/deferred data or fixed business records, often via a **separate workflow** rather than restarting the old job.

A worker may retry three times and fail; after operations restarts the job, the worker processes that work again. Hence **a single-execution retry limit is not an attempt budget across the entire `JobInstance` history**.

## 4. Scenario A — Exhaust Retries and Fail the Step

For serious infrastructure errors or steps requiring **no missing items**, failing is the conservative choice and is usually safer than fabricating a fallback result.

Spring Batch 5.x fault-tolerant chunk step example:

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
Step criticalImportStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<InputOrder> reader,
        ItemProcessor<InputOrder, OutputOrder> processor,
        ItemWriter<OutputOrder> writer) {

    return new StepBuilder("criticalImportStep", jobRepository)
            .<InputOrder, OutputOrder>chunk(200, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .faultTolerant()
            .retry(TransientDataAccessException.class)
            .retryLimit(3)
            .build();
}
~~~

`InputOrder` and `OutputOrder` are application-defined types. The example omits `@Configuration` and bean imports. `retryLimit(3)` expresses the retry limit in the step policy; test actual invocation counts by error type, chunk phase, and version used rather than assuming every reader/writer sees the exact same call count.

Notice `TransientDataAccessException` is **not configured for skip** here. When DB errors persist beyond retries, the step can transition to `FAILED` instead of swallowing errors. Operators diagnose the root cause, fix connectivity/resources, and restart the job if eligible.

**Avoid** configuring `skip(TransientDataAccessException.class)` just to make the job complete: a database error does not mean a business item is invalid; skipping can drop huge numbers of valid records.

### When Is Failing Better Than Fallback?

| Activity | Why Failing Is Right When Outcome Is Unknown |
| --- | --- |
| Writing financial ledgers | Never treat a transaction as recorded without confirmed commit |
| API payments | Timeouts may leave state *unknown*; must reconcile via idempotency key |
| Mandatory data updates | Missing items violate output invariants |
| DB schema/permission changes | Retrying repeatedly or skipping will not fix the root error |
| Widespread corrupt source data | Must halt and verify input quality |

## 5. Scenario B — After Retry, Skip the Item When Allowed

Some errors are initially retryable, yet once attempts are exhausted, the business permits **dropping a single item**. In that case, the exception can be configured in both retry and skip policies:

~~~java
.faultTolerant()
.retry(PartnerTemporaryException.class)
.retryLimit(3)
.skip(PartnerTemporaryException.class)
.skipLimit(5)
.listener(skipListener)
~~~

This is an **additional builder snippet within a step builder**, not a standalone bean. `PartnerTemporaryException` is an application exception; `skipListener` implements the corresponding `SkipListener<I,O>`.

In supported execution paths, once retries can no longer continue, the error can be **skipped** if the classifier allows it and `skipLimit` is not exhausted. If the error is not skippable or the threshold is exceeded, the step fails. Exact behavior across read/process/write and transactions must be tested, especially since a writer may roll back chunks multiple times.

### Why Shouldn't Every Retry-Exhausted Error Be Skipped?

Suppose an enrichment service loses connectivity for 30 minutes. If every worker skips tens of thousands of orders due to timeouts, the job may report `COMPLETED` while downstream data lacks nearly all enrichment. A small limit **per worker `StepExecution`** is only one guardrail, not a job-wide quality guarantee.

When choosing skip, ensure:

- The exception represents an error **eligible to drop an item**, not just a generic system failure.
- `skipLimit` matches worker item volume and job-wide tolerance.
- `SkipListener` writes accurate source ID, phase, and reason to quarantine.
- There is a way to fix/replay skipped items, including from `COMPLETED` partitions.
- Eligible business keys are reconciled against actually processed items.

### Skip and Filter Are Different

If `ItemProcessor.process(item)` returns `null`, Spring Batch treats the item as **filtered**, not skipped. `filterCount` increments, and **`SkipListener` is not invoked** because no exception was skipped.

Do not convert every failed result into `null` after retries are exhausted. That turns an unhandled failure into a "valid" filter and can silently lose dropped data.

## 6. Scenario C — Using Spring Retry's `RecoveryCallback`

When an application genuinely wants to **return an explicit stateful fallback result**, it can use `RetryTemplate` with Spring Retry's `RecoveryCallback<T>`.

For example, a processor looks up customer segments from a read-only service. If the service remains unavailable after attempts, the system is permitted to **persist a `DEFERRED` record** rather than guessing a segment. An independent process will reprocess `DEFERRED` records once the service recovers.

### 6.1. Configuring `RetryTemplate` with Limits and Backoff

~~~java
import java.util.Map;

import org.springframework.context.annotation.Bean;
import org.springframework.retry.backoff.ExponentialBackOffPolicy;
import org.springframework.retry.policy.SimpleRetryPolicy;
import org.springframework.retry.support.RetryTemplate;

@Bean
RetryTemplate partnerRetryTemplate() {
    RetryTemplate template = new RetryTemplate();

    // Only retry exceptions identified as transient errors.
    SimpleRetryPolicy retryPolicy = new SimpleRetryPolicy(
            3,
            Map.of(PartnerTemporaryException.class, true));
    template.setRetryPolicy(retryPolicy);

    ExponentialBackOffPolicy backoff = new ExponentialBackOffPolicy();
    backoff.setInitialInterval(200L);
    backoff.setMultiplier(2.0);
    backoff.setMaxInterval(2_000L);
    template.setBackOffPolicy(backoff);

    return template;
}
~~~

Values like **3 attempts, 200 ms, and 2 seconds** are illustrative only. Spring Retry's `SimpleRetryPolicy` counts `maxAttempts` as **maximum attempts including the initial call**, though you should measure real invocation counts if combined with other retry layers. Avoid overly long backoffs across thousands of workers that tie up threads; consider timeouts, circuit breakers, and deferred work orchestration.

In Gradle, the application needs a compatible Spring Retry library:

~~~groovy
dependencies {
    implementation 'org.springframework.retry:spring-retry'
}
~~~

If the application already inherits Spring Retry via managed dependencies, do not manually declare a conflicting version. Examples target Spring Batch 5.x / compatible Spring Retry; package configurations may vary across major versions.

### 6.2. Defining Output Without Hiding Failures

~~~java
public record InputOrder(String sourceId, String customerId) {}

public enum EnrichmentState {
    READY,
    DEFERRED
}

public record EnrichmentDecision(
        String sourceId,
        String customerId,
        EnrichmentState state,
        String customerSegment) {

    public static EnrichmentDecision ready(
            InputOrder input, String segment) {
        return new EnrichmentDecision(
                input.sourceId(), input.customerId(),
                EnrichmentState.READY, segment);
    }

    public static EnrichmentDecision deferred(InputOrder input) {
        return new EnrichmentDecision(
                input.sourceId(), input.customerId(),
                EnrichmentState.DEFERRED, null);
    }
}
~~~

`DEFERRED` is an **explicit business state**, not equivalent to `COMPLETED` for an output record. Any downstream system accepting only `READY` must gate deferred records until they are successfully compensated.

### 6.3. Processor with `RecoveryCallback`

~~~java
import org.springframework.batch.item.ItemProcessor;
import org.springframework.retry.support.RetryTemplate;

public final class PartnerEnrichmentProcessor
        implements ItemProcessor<InputOrder, EnrichmentDecision> {

    private final RetryTemplate retryTemplate;
    private final PartnerClient partnerClient;

    public PartnerEnrichmentProcessor(
            RetryTemplate retryTemplate,
            PartnerClient partnerClient) {
        this.retryTemplate = retryTemplate;
        this.partnerClient = partnerClient;
    }

    @Override
    public EnrichmentDecision process(InputOrder input) {
        return retryTemplate.execute(
                context -> {
                    // Only call read-only lookup API. Timeouts are classified
                    // as PartnerTemporaryException by the client.
                    String segment =
                            partnerClient.lookupSegment(input.customerId());
                    return EnrichmentDecision.ready(input, segment);
                },
                context -> {
                    Throwable last = context.getLastThrowable();
                    if (!(last instanceof PartnerTemporaryException)) {
                        // Do not turn data errors, bugs, or security errors
                        // into DEFERRED.
                        throw new IllegalStateException(
                                "Recovery not permitted for this error type", last);
                    }
                    // Do not write external API/quarantine outside transaction here.
                    // The writer will persist DEFERRED durably by sourceId.
                    return EnrichmentDecision.deferred(input);
                });
    }
}
~~~

`PartnerClient` and `PartnerTemporaryException` are illustrative application-defined contracts/exceptions. `RetryTemplate.execute(retryCallback, recoveryCallback)` is an **explicit call made by the processor**; when retries exhaust under policy and transition to recovery, the callback returns an `EnrichmentDecision` or throws an exception.

**Non-retryable errors:** Do not route every exception through the same recovery path. The code checks `last` so programming/authorization/schema bugs are never turned into a deferred state. You can also design exception-specific recovery policies, but test the behavior when the template disallows retries.

### 6.4. The Writer Must Actually Persist `DEFERRED`

~~~text
InputOrder ORDER-1001
       |
       v
PartnerEnrichmentProcessor
       |
       +-- READY ----------> Writer: persist valid enrichment result
       |
       +-- DEFERRED -------> Writer: persist pending recovery state
                                      + stable sourceId
                                      + reason/nextRetryAt if needed
                                      + unique business key
                                      + transactional outbox if publishing messages
~~~

Suppose the writer uses an `enrichment_results` table with unique key `(source_version, source_id)`. Upon receiving `DEFERRED`, it must perform a **controlled upsert** of the pending state; upon receiving `READY`, it stores the enrichment result. Transitions `DEFERRED → READY` should be guarded by transactions/optimistic locking if multiple workers or replays update concurrently.

**Do not** simply `return EnrichmentDecision.deferred(...)` without a writer that handles that state. If the writer silently drops `DEFERRED`, the job may finish with no trace of remaining work. Nor does a recovery callback guarantee the chunk transaction will commit: if the writer rolls back, the processor may be called again and the recovery path re-triggered.

### `DEFERRED` Is Not a Batch Skip

In the example above, the processor **returns an output item** rather than throwing a final exception to the fault-tolerant step. Therefore:

- `processSkipCount` does not automatically increment.
- `SkipListener.onSkipInProcess` is not automatically invoked.
- The output may count toward processed/written metrics depending on writer behavior.
- To know how many items lack enrichment, track a business-level **`deferredCount` metric or count of `DEFERRED` rows**.

This is a key difference between **recovery returning a business-meaningful value** and **skipping an item** in Spring Batch.

## 7. `RecoveryCallback` Does Not Replace Transactions and Idempotency

A callback only knows the outcomes of calls the application **observed**. In distributed systems, a timeout does not prove an external command failed to execute.

### If an API Has Side Effects

Suppose a worker calls a payment API:

~~~text
Send charge(orderId=123, idempotencyKey=PAY-123)
       |
       +-- Receiving system processed it successfully
       |
       +-- Response lost due to timeout
       |
       +-- Retry or recovery does not know true status
~~~

It is a mistake for a recoverer to mark `FAILED` and issue a new payment request with a **different idempotency key**, risking double-charging. You must query status using the **same idempotency key**, reconcile, or transition to `UNKNOWN/PENDING_CONFIRMATION` rather than asserting success/failure without proof.

### Comparing Two Types of External Calls

| Operation Type | Suitable Recovery | Warning |
| --- | --- | --- |
| Read-only lookup API | Can defer or use approved fallback | Know how long cached/fallback results remain valid |
| Ledger write or payment | Fail or set **unknown** state to reconcile | Do not arbitrarily issue a new write after timeout |
| Sending email/notification | Outbox with dedupe key, pending delivery status | "Sent" can differ from "received" |
| Reading immutable files/inputs | Retry transient I/O, then fail/quarantine per rule | Never silently omit critical data ranges |
| Temporary database disconnect | Bounded retry, then fail step | Do not skip valid items due to infrastructure errors |

### Three Layers of Protection Often Needed Together

1. **Identity:** `jobInstance + sourceVersion + businessId + operation` or an appropriate business key, stable across retries/restarts.
2. **Durability:** `DEFERRED`/outbox/quarantine state must commit in the matching transaction alongside business outcomes.
3. **Replay safety:** Consumers and writers enforce unique constraints, idempotency, and state-transition rules in case two workers see the same item.

An in-JVM `AtomicInteger` or `ConcurrentHashMap` cannot replace durable keys when workers run across multiple processes/containers.

## 8. Recovery When Errors Occur in `ItemReader`, `ItemProcessor`, or `ItemWriter`

| Phase | Characteristics | Usually Suitable Choice |
| --- | --- | --- |
| **Read** | Item may not be constructed yet; reader holds cursor/offset | Retry transient I/O errors, fail if checkpoint is unreliable; skip isolated parse errors if business permits |
| **Process** | Input item exists to preserve correlation ID | Retry transient lookups; after exhaustion, defer output or skip validation per policy |
| **Write** | Writer handles entire chunk, with transactions or side effects | Retry with idempotency, proper rollback; fail/reconcile if external outcome is unclear |

### What Does Read Recovery Need to Identify?

If a `FlatFileItemReader` fails to parse line 421, `FlatFileParseException` can help identify the file and line number. If a JDBC reader loses its connection, the exception usually **does not** mean a specific business item is bad. Do not build a "read recovery" that arbitrarily drops the last record and continues when source/offset state is uncertain.

### Process Recovery Can Hide Missing Data

If a recoverer returns `null` from `ItemProcessor`, Batch treats it as a **filter**. That may be right when business rules intentionally exclude an item, but wrong when you need to report "enrichment service failed, will reprocess."

Instead, return a **`DEFERRED` object with explicit identity**, or throw an error for Batch to skip/fail per designed policy.

### Write Recovery Can Repeat Side Effects

In a chunk-oriented step, `ItemWriter` may be re-invoked after rollback to isolate a faulty item. Writer-level recovery must not assume a request succeeded without confirmation. External non-transactional side effects such as APIs/S3/Kafka must be designed idempotently; do not equate one `write(...)` call with one durable commit.

## 9. Retry Exhaustion from the `StepExecution` and `JobRepository` Perspective

`JobRepository` tracks `JobInstance`, `JobExecution`, `StepExecution`, statuses, counters, and checkpoints. For a fault-tolerant worker:

~~~text
Worker StepExecution: ordersWorker:range-0003
  readCount          = ...
  writeCount         = ...
  processSkipCount   = ...
  rollbackCount      = ...
  status             = FAILED / COMPLETED / STOPPED ...
  ExecutionContext   = checkpoint + input range
~~~

**There is no single default counter that always represents "items successfully handled by an application recovery callback"** across all recovery styles. If using `RetryTemplate` in a processor, define dedicated metrics:

| Metric | Meaning |
| --- | --- |
| `partner_retry_attempts_total` | Service call attempts; avoid attaching business IDs as metric labels |
| `partner_retry_exhausted_total` | Times a call reached a state where retries stopped |
| `enrichment_deferred_total` | Recorded `DEFERRED` decisions; distinguish attempts vs. unique items |
| `enrichment_deferred_pending` | Pending records remaining in durable store |
| `enrichment_recovered_total` | `DEFERRED` records resolved to `READY` |
| `batch_step_rollback_count` | Batch worker rollback indicator; not identical to retry counts |

Separate **attempt counts** from **unique business items**. An item retried three times in the first run and processed again on restart can push attempt metrics much higher than the actual item count.

### Restarting After Retries Were Exhausted

Suppose partition A is `COMPLETED`, partition B is `FAILED` due to retry exhaustion, and partition C is `COMPLETED`:

~~~mermaid
sequenceDiagram
    participant O as Operator
    participant J as JobRepository
    participant S as StepExecutionSplitter
    participant W as Worker B
    O->>J: Restart same JobInstance
    S->>J: Check partition statuses and contexts
    J-->>S: A,C COMPLETED; B FAILED
    S-->>W: Rerun partition B if selected
    W->>W: Read checkpoint / re-execute
    W->>J: Persist new counters, context, status
~~~

During restart, a new `JobExecution` and `StepExecutionId` may be created, but **partition key → input** must remain stable. An in-memory `RetryContext` from a `RetryTemplate` call is not a durable attempt log across process crashes. If you need to cap **total external transactions** across all restarts, store the budget in a durable ledger rather than relying solely on single-run `retryLimit`.

## 10. Partitioning: How Can One Remote Failure Amplify?

In local/remote partitioning, multiple workers encounter the same failing service simultaneously:

~~~text
8 concurrent workers
  × 3 attempts per item
  × 200 items needing enrichment
  = up to 4,800 calls in this hypothetical example
    if all exhaust every attempt within the observation window
~~~

This is a **pressure illustration**, not a throughput formula. If **step-level retry** also wraps the processor's `RetryTemplate`, call volume can multiply further; chunk rollbacks causing reprocessing can also repeat calls. Coordinating solely via `gridSize` does not rate-limit external APIs.

### Recommended Guardrails

- **Explicit timeouts:** HTTP/database clients must enforce connect/read timeouts. Never let an attempt hang indefinitely.
- **Bounded backoff:** Avoid thundering-herd retries. With multiple workers, consider jitter so they do not wake up simultaneously.
- **Circuit breaker or quota:** When downstream is genuinely down, shed new requests and transition cleanly to controlled defer/fail states.
- **Concurrency bounds:** Cap workers calling the same service; use thread pools, semaphores, or rate limiters scoped appropriately for the infrastructure.
- **Multi-pod retry budget:** For strict business or downstream quotas, use a distributed mechanism; an in-JVM `AtomicInteger` is insufficient.
- **Layered metrics:** Track attempts, exhausted calls, deferred counts, failures, queue depth, and latency; distinguish unique items from retries.

### Local vs. Remote

| Risk | Local Partitioning | Remote Partitioning |
| --- | --- | --- |
| Multiple workers calling API simultaneously | Threads in same JVM; can share an in-process limiter | Multiple JVMs/pods; a process-local limiter does not govern the cluster |
| Recovery state leaking across partitions | Mutable singleton fields or `ThreadLocal` | Same within each worker JVM; plus shared external state |
| Repeated requests on failure | Chunk rollback/restart | Adds broker redelivery and lingering old workers |
| Deduplication | Unique keys in database/target | Same requirement, must hold across JVMs |
| Observability | Threads, StepExecution, DB pool | Plus message ID, consumer, broker lag/acks |

`@StepScope` gives each worker `StepExecution` its own stateful bean, but it does **not** make a stateful reader thread-safe inside a multi-threaded chunk step, nor does it provide distributed locking for remote worker recovery.

## 11. What Tables/States Does a Practical `DEFERRED` Design Need?

If the business allows asynchronous enrichment later, you can use a results table and a pending-work table (or one combined table with sufficient columns), for example:

~~~sql
-- Illustrative schema; upsert/locking syntax depends on your RDBMS.
CREATE TABLE enrichment_results (
    source_version VARCHAR(120) NOT NULL,
    source_id      VARCHAR(160) NOT NULL,
    state          VARCHAR(20) NOT NULL,
    segment        VARCHAR(120),
    updated_at     TIMESTAMP NOT NULL,
    PRIMARY KEY (source_version, source_id)
);

CREATE TABLE enrichment_recovery_queue (
    source_version VARCHAR(120) NOT NULL,
    source_id      VARCHAR(160) NOT NULL,
    state          VARCHAR(24) NOT NULL,
    attempt_count  INTEGER NOT NULL,
    next_retry_at  TIMESTAMP,
    last_reason    VARCHAR(100),
    PRIMARY KEY (source_version, source_id)
);
~~~

A controlled flow:

1. Writer persists `DEFERRED` and the pending-work row keyed by `sourceVersion + sourceId` in the matching transaction.
2. Recovery worker reads due pending rows, **claiming** them atomically so two workers never process the same row.
3. Recovery worker calls the partner API with its own timeout, retry, and backoff.
4. On success, update results to `READY` and mark the queue row `DONE` in an appropriate transaction.
5. On continued failure, durably increment attempt count, set `next_retry_at`, or route to dead-letter/manual review after a threshold.
6. Dashboard tracks incomplete `DEFERRED` rows before publishing to downstream consumers requiring complete data.

A read-only lookup API by identity does not itself create duplicate effects, but updating to `READY` and emitting messages can repeat if a worker crashes between commit and acknowledgement. Enforce unique keys, state-transition rules, and outbox/inbox patterns when publishing to other systems.

**Avoid conflicting sources of truth:** When both `enrichment_results` and `enrichment_recovery_queue` exist, state writes must be coordinated transactionally or designed with eventual consistency plus reconciliation. If the writer creates `DEFERRED` without enqueueing, items can be forgotten.

## 12. `RecoveryCallback` Must Handle Recovery's Own Failures

The recovery path itself can fail: quarantine database out of space, transaction rollback, payload serialization failure, or invalid queue permissions.

If persisting the pending work is **mandatory**, never swallow the error and return a fallback `READY`. Let the writer/recovery exception mark the step `FAILED` so operators can repair infrastructure. Ensure no "orphans" are created—where business output says deferred yet the durable queue lacks the item.

### Cases That Must Never Be Treated as Successful Recovery

| Case | How to Handle |
| --- | --- |
| Recovery callback returns null when processor has no filter policy | Treat as a design bug; never silently drop the item |
| Unable to durably persist `DEFERRED` | Fail step or use an equivalent durable write mechanism |
| Unknown whether payment succeeded | Reconcile; do not issue a new non-idempotent command |
| Unidentified source version | Do not replay by unstable file/offset |
| Writer has external non-transactional side effects | Idempotency + outbox/reconciliation |
| Cross-JobInstance business retry quota exhausted | Escalate/manual review; do not reset on restart |

### Choosing a Clean Exception Hierarchy

Do not treat every `Exception` as retryable. Create layered exceptions:

~~~java
public class PartnerTemporaryException extends RuntimeException {
    public PartnerTemporaryException(String message, Throwable cause) {
        super(message, cause);
    }
}

public class PartnerPermanentException extends RuntimeException {
    public PartnerPermanentException(String message) {
        super(message);
    }
}
~~~

Only `PartnerTemporaryException` belongs to the retry policy in this example. `PartnerPermanentException` must be classified explicitly: fail the step, skip under a separate policy if an individual record is genuinely invalid, or handle manually. Never return `DEFERRED` indefinitely for permanent errors caused by bad data or invalid credentials.

## 13. Testing Retry Exhaustion and Recoverers

### 13.1. Unit Test: Exhaust Three Attempts Then Receive `DEFERRED`

Suppose a read-only service always throws `PartnerTemporaryException`. You can test `RetryTemplate` in isolation without launching a full batch job:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.retry.policy.SimpleRetryPolicy;
import org.springframework.retry.support.RetryTemplate;

class PartnerRecoveryTest {

    @Test
    void exhaustedRetriesReturnDeferredNotFakeSuccess() {
        RetryTemplate template = new RetryTemplate();
        template.setRetryPolicy(new SimpleRetryPolicy(3));

        AtomicInteger attempts = new AtomicInteger();
        InputOrder input = new InputOrder("ORDER-01", "C-01");

        EnrichmentDecision decision = template.execute(
                context -> {
                    attempts.incrementAndGet();
                    throw new PartnerTemporaryException(
                            "Partner timeout", null);
                },
                context -> {
                    assertInstanceOf(
                            PartnerTemporaryException.class,
                            context.getLastThrowable());
                    return EnrichmentDecision.deferred(input);
                });

        assertEquals(3, attempts.get());
        assertEquals(EnrichmentState.DEFERRED, decision.state());
        assertEquals("ORDER-01", decision.sourceId());
    }
}
~~~

`SimpleRetryPolicy(3)` in this test configures a simple policy for **three maximum attempts**. `assertInstanceOf` is available in compatible JUnit 5 versions; replace with `assertTrue(... instanceof ...)` if needed. This test does not prove the `DEFERRED` record is persisted durably—that belongs in a **writer integration test**.

### 13.2. Testing Success on the Second Attempt

~~~text
Attempt #1: PartnerTemporaryException
Attempt #2: returns "GOLD"
Expected:
  - Result is READY, segment = GOLD
  - RecoveryCallback does not run
  - Call count is 2
  - No DEFERRED record persisted
~~~

This test catches bugs where the recoverer is invoked prematurely or code drops the item on the first error.

### 13.3. Required Test Matrix

| Scenario | What to Prove |
| --- | --- |
| Succeeds on first attempt | Recovery not called, no retry triggered |
| Times out then succeeds within budget | Exact attempts, not deferred/skipped |
| Transient error exceeds max attempts | Recovery runs per policy; `DEFERRED` state if approved |
| Non-retryable error | No pointless retries, not "converted" into a fake success fallback |
| Recovery callback itself fails | Step/transaction handles error; no lost work |
| Writer rolls back after processor returns `DEFERRED` | Reprocessing does not duplicate queue/output rows |
| Processor unintentionally returns null | Test catches silent filtering |
| Combined retries in template and Batch step | Measure **total actual calls** to avoid request amplification |
| Multiple partitions call same partner | Downstream not overloaded; metrics and limiters work |
| Job restarts after worker `FAILED` | Partition key/input/checkpoint preserved; no assumed cross-run budget |
| Remote broker redelivery | Duplicate requests produce no double side effects |
| `DEFERRED` is replayed | Transitions to `READY` exactly once per business key |
| API times out after committing | Reconcile via idempotency key; no unsafe duplicate command sent |
| Prolonged partner outage | Rate limits, circuit breakers, queue backlog, and alerts stay bounded |

### 13.4. Integration Tests Must Assert Data, Not Just `BatchStatus`

A `JobExecution` can reach `COMPLETED` with many `DEFERRED` items because that is an expected contract outcome. Tests must verify:

- `READY`: successful items contain valid enrichment data.
- `DEFERRED`: unhandled items have corresponding **durable records and source keys**.
- `FAILED`/`SKIPPED`: distinguish framework error states from business states.
- No input item "disappears" if the contract requires every input to have an outcome.
- When replay succeeds, `DEFERRED_PENDING` decreases and `READY` increases accurately.
- Writer/queue enforce unique keys and transactions strong enough for rollback/restart.

Do not take `StepExecution.writeCount` as the count of new database rows if the writer uses upserts/no-ops. Do not treat attempt counts as unique faulty item counts.

## 14. Runbook When Retry Exhaustion Spikes

1. **Identify scope:** `JobInstance`, `JobExecution`, `StepExecution`, partition name, input snapshot, and time of failure.
2. **Classify exceptions:** Truly transient or permanent? Any recent schema, credential, rate-limit, or policy changes?
3. **Inspect downstream:** Latency, error rate, throttling, quotas, timeouts, and connection counts.
4. **Count actual attempts:** Are retries nested across Spring Batch, `RetryTemplate`, HTTP clients, message brokers, or a service mesh?
5. **Check pending data:** Count of `DEFERRED` items, oldest age, retry counts, dead-letter items, and any items missing from the queue.
6. **Verify transactional safety:** Did `DEFERRED`/`READY` states and audits/queues commit consistently?
7. **Check concurrency:** Worker slots, executor queues, remote consumers, database pools, limiters, and circuit breakers.
8. **Choose recovery action:** Fail/restart after fixing infrastructure, process `DEFERRED` backlog, or replay quarantine if needed.
9. **Business reconciliation:** Source business keys equal the union of contract-accepted outcomes, with zero duplicate side effects.
10. **Tune policy from measurements:** Set max attempts, timeouts, backoff, rate limits, and alert thresholds per SLOs; never raise retries infinitely to hide failures.

### Dashboard Suggestions

| Group | Metrics |
| --- | --- |
| Batch Framework | `BatchStatus`, per-worker read/write/skip/rollback counts |
| Retry | attempts, exhausted, retryable/non-retryable counts, and latency |
| Recovery | unique `DEFERRED`, pending backlog, aging, recovery success/failure |
| Infrastructure | CPU, heap, DB pool, HTTP connection pool, broker lag, and request timeouts |
| Data | Unique business keys, missing, duplicate/no-op, reconciliation failures |
| Operations | Restart counts, recovery duration, items requiring manual review |

When exporting metrics, do not put individual `sourceId` values into long-lived labels because cardinality will explode. Put item identifiers into controlled audit stores/logs, while aggregating metrics by error type, job, environment, and partition group.

## 15. Case Study Exercise

A job enriches 4 million customers split across **8 partitions**. Each worker has its own `TaskExecutor`, and the processor uses a `RetryTemplate` with up to 3 attempts. When the enrichment service times out, a recoverer returns `null` so the job keeps running. Operators observe:

- `BatchStatus=COMPLETED` for many workers;
- `filterCount` spikes sharply while `processSkipCount=0`;
- no rows exist in the quarantine table;
- some HTTP client retries occur **inside** the three `RetryTemplate` attempts;
- restarting the job does not recreate the items filtered out in `COMPLETED` workers.

**Questions:**

1. Why did `filterCount` increase while `processSkipCount` stayed zero?
2. Was a reliable recovery actually achieved?
3. Can total HTTP attempts be capped solely by the step's `retryLimit(3)`?
4. If using `DEFERRED`, which components must persist state durably for replay?
5. What should be tested when two workers process the same business key due to overlapping partition data?

**Answer Guidance:** Returning `null` from a processor is a **filter**, not a skip; thus `SkipListener` does not run and data is silently dropped from the normal flow. A reliable recoverer should fail/skip with auditing or return **`DEFERRED` durably persisted by a writer**, never silently discard items. Nested retries across layers can multiply HTTP calls; count actual attempts and align timeouts/backoff/quotas. `DEFERRED` requires source key, input version, status, next retry, reason, and an idempotent writer/queue; tests must catch overlaps, duplicates, and update races.

## References

- [Spring Batch Reference — Configuring Retry Logic](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/retry-logic.html): retries in fault-tolerant chunk steps.
- [Spring Batch Reference — Configuring Skip Logic](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/configuring-skip.html): skip decisions and `skipLimit`.
- [Spring Retry API — RetryTemplate](https://docs.spring.io/spring-retry/docs/current/apidocs/org/springframework/retry/support/RetryTemplate.html): executing retry callbacks and recovery callbacks.
- [Spring Retry API — RecoveryCallback](https://docs.spring.io/spring-retry/docs/current/apidocs/org/springframework/retry/RecoveryCallback.html): recovery contract when retries cannot continue.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): checkpoints and restarts.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): partitioning, concurrency, and remote processing.
- [Spring Batch API — SkipListener](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/SkipListener.html): observing actually skipped items.

> **Key Takeaway:** After retries are exhausted, **recovery must be a verifiable business decision**, not merely catching an exception and returning `null` or "success." In Spring Batch, retry exhaustion can lead to **skip or fail** per policy; to use `RecoveryCallback`, explicitly invoke Spring Retry's `RetryTemplate`. If deferring or falling back is accepted, persist state durably, reconcile outputs, and ensure idempotency across worker rollbacks, restarts, and distributed execution.
