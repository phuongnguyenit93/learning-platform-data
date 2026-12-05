# Never Arbitrarily Skip Infrastructure Errors in Spring Batch

> **Chapter:** Skip and Recovery
>
> **Module:** SPRING_BATCH_SCALING_OPERATIONS — Scaling Spring Batch for large data workloads via multi-threaded steps, parallel steps, partitioning, and distributed processing. This lesson focuses on error classification, retry/rollback/restart, incident monitoring, and **preventing system failures from turning into unauthorized item loss** as worker counts grow.

In chunk-oriented processing, `skip` lets a job continue when encountering **a faulty record that is acceptable to drop from the flow**. Yet if a database disconnects, a partner API times out, or a broker drops a response, skipping items simply because "we retried a few times" can cause missing data while the job still reports `COMPLETED`. Infrastructure errors usually do not prove a business item is invalid; on the contrary, they indicate **the system lacks conditions to process it or its outcome is uncertain**.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **skippable data errors** from **transient infrastructure errors**, **prolonged system errors**, and **uncertain side effects whose commit state is unknown**.
2. Configure `faultTolerant()` to skip only intentional exceptions, retry eligible errors with bounds, and **fail the step when infrastructure does not recover**.
3. Explain why `skipLimit` does not protect data if `skip(Exception.class)` is used, especially across multiple partitions and restarts.
4. Design transactions, checkpoints, idempotency, and reconciliation for errors occurring in readers, processors, writers, and remote workers.
5. Test the system under DB outages, timeouts, rollbacks, retry exhaustion, concurrent worker failures, and broker message redelivery.
6. Build guardrails, alerts, and runbooks to halt jobs safely and recover from `JobRepository`, instead of "skipping until the job is green."

## 1. Scenario: 20 Bad Records Differ from 20,000 Unwritable Records

Suppose a system imports **2 million orders** split into 8 partitions. During one run:

- 12 CSV lines have malformed dates or missing order codes.
- The target database loses connectivity for 3 minutes while workers are writing.
- An enrichment API times out, leaving it unclear whether requests were processed.

These three situations **cannot share the same skip policy**:

| Incident | Nature | Priority Action | Why |
| --- | --- | --- | --- |
| A clearly malformed CSV line | Error of a **specific record** | Controlled skip and quarantine, if business permits | Only one item is invalid; needs fix/replay |
| Database unreachable | Infrastructure error potentially affecting **every item** | Bounded retry, then **fail/stop** if unrecovered | Items may be completely valid |
| API times out after sending command | **Uncertain outcome state** | Reconcile by business operation ID; fail/defer with durable state | Skipping can hide side effects that already happened |
| Unexpected DB schema change | System/configuration error | **Fail fast**, investigate deploy/migration | Retrying/skipping item by item will not fix root cause |
| Disk full or queue full | Shared resource failure | Backpressure, alert, stop/recover | Skipping will lose valid data |

If `skip(Exception.class)` is configured, every item hitting a connection error can turn into a fake "bad item." The job may keep running until hitting `skipLimit`, wasting resources, hiding the root cause, and skewing business error rates.

**Foundational principle:** *"Unable to process right now" differs from "this record is invalid to process."* Only the latter may be considered for skipping.

## 2. Skip, Retry, Fail, Filter, and Defer Do Not Replace One Another

~~~mermaid
flowchart TD
    A["Exception in reader / processor / writer"] --> B{"Item error or system error?"}
    B -- "Explicit invalid data" --> C{"Business permits skip?"}
    C -- "Yes and skip budget left" --> Q["Skip item + write quarantine"]
    C -- "No / limit exceeded" --> F["FAILED: do not drop item"]
    B -- "Transient infrastructure" --> R["Retry with timeout and backoff"]
    R --> T{"Recovered within budget?"}
    T -- "Yes" --> S["Commit valid result"]
    T -- "No" --> F
    B -- "Uncertain external outcome" --> U["UNKNOWN + reconciliation / safe stop"]
    B -- "Bug / schema / config" --> F
~~~

This diagram depicts a **recommended policy**, not a fixed callback order for every reader/writer in the framework. In a fault-tolerant chunk step, rollbacks, retries, and item-isolation logic may interleave between branches; test against your actual configuration.

| Mechanism | When to Use? | Impact on Data |
| --- | --- | --- |
| `skip(...)` | A **specific item-level error** allowed to be omitted | Item is not applied; requires an audit trail |
| `retry(...)` | An operation likely to succeed if re-attempted | Attempts may repeat; must address transactions and idempotency |
| `filter` via processor returning `null` | Item is **valid** yet outside the output scope | Increments `filterCount`, not a skip |
| Fail step/job | Cannot guarantee valid results at runtime | Preserves metadata for investigation and restart |
| Defer/recovery | Business contract allows deferring work for later | Must persist `PENDING/UNKNOWN` durably; never silently drop items |
| Rollback | Reverts changes **inside an uncommitted transaction** | Does not auto-undo HTTP, email, or off-transaction datasources |

Transient infrastructure errors should usually **retry then fail**, never switch to filter or skip just to keep the step moving. For workloads that do not require immediate completion, work can move to a durable deferred queue—but that is a **deliberately designed workflow contract**, not catching an exception and returning `null`.

## 3. Classify Exceptions by Root Cause, Not Annoyance

### 3.1. Skippable Data Errors

Suitable examples:

- `FlatFileParseException` for an unparseable CSV line with file/line info for fixing.
- `InvalidOrderRecordException` explicitly thrown by a validator when an item lacks required fields.
- A **dedicated business exception** describing a clearly defined record rejection with source identity and replay path.

Conditions for responsible skipping:

1. Data rules are explicit and the error **does not impair processing other items**.
2. The business tolerates temporarily omitting the item.
3. Both `skipLimit` and a **job-wide / snapshot-wide** limit exist.
4. `SkipListener` records the source key, error type, and quarantine status.
5. A workflow exists for repair, replay, or permanent rejection.

### 3.2. Transient Infrastructure Errors

Examples:

- `TransientDataAccessException` and subclasses accurately translated by Spring JDBC/DAO from temporary DB faults.
- Brief network blips, dropped broker connections, or rate limits with retry mechanisms.
- Deadlocks/lock contention if the operation can retry in a fresh transaction without off-DB side effects.

**Transient does not automatically mean safe to retry.** A network failure after sending a request **does not prove** the receiver did not commit. A DB commit timeout can also leave an unknown outcome if the caller cannot tell whether the transaction completed. Base retry decisions on **operation semantics**, not exception class names alone.

### 3.3. System Errors Unsolvable by Item Retries

Examples:

- Invalid credentials/permissions; incompatible schema, migration, or SQL.
- Out of disk space, unrecoverable quota exhaustion, misconfigured Kafka topic/broker.
- Programming bugs: broken invariants, unexpected `NullPointerException`.
- Missing shared reference data, such as a mandatory FX rate table empty because an upstream pipeline failed.

These errors must **fail fast, alert, and fix the root cause**. Repeating attempts with identical inputs and unchanged system conditions will not make the error disappear.

### 3.4. Data Errors Manifesting as DB Errors

This is a subtle case. For example, a unique constraint fails because a source record is duplicated by business key. Depending on contract:

- It may be a **valid duplicate replay**: an idempotent writer confirms equivalent payload and no-ops.
- It may be a **serious data conflict**: same operation ID with a different amount, requiring fail/quarantine per workflow.
- It may be an **implementation bug**: partition overlap or wrong writer key.

**Do not** handle the entire group with `skip(DataIntegrityViolationException.class)`. One SQL exception class covers many causes, and skipping all of them can hide missing data or duplicate side effects.

## 4. Configuration Preventing Infrastructure Skips in Spring Batch 5.x

The example below assumes a chunk step reading orders, validating data, and writing to a database. Only **defined** parse/validation errors are skippable; transient DB errors get a bounded number of retries, then fail if unrecovered.

~~~java
import org.springframework.batch.core.SkipListener;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.item.file.FlatFileParseException;
import org.springframework.context.annotation.Bean;
import org.springframework.dao.DataAccessException;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.retry.backoff.ExponentialBackOffPolicy;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
Step importOrdersStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<InputOrder> reader,
        ItemProcessor<InputOrder, OutputOrder> processor,
        ItemWriter<OutputOrder> writer,
        SkipListener<InputOrder, OutputOrder> skipListener) {

    ExponentialBackOffPolicy backoff = new ExponentialBackOffPolicy();
    backoff.setInitialInterval(200L);
    backoff.setMultiplier(2.0);
    backoff.setMaxInterval(2_000L);

    return new StepBuilder("importOrdersStep", jobRepository)
            .<InputOrder, OutputOrder>chunk(200, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .faultTolerant()
            // Only DB errors classified as transient are retried.
            .retry(TransientDataAccessException.class)
            .retryLimit(3)
            .backOffPolicy(backoff)
            // Skip single-record errors, never infrastructure errors.
            .skip(FlatFileParseException.class)
            .skip(InvalidOrderRecordException.class)
            .skipLimit(10)
            // Explicit guardrail: DB access errors are not skippable.
            .noSkip(DataAccessException.class)
            .listener(skipListener)
            .build();
}
~~~

`InputOrder`, `OutputOrder`, and `InvalidOrderRecordException` are application-defined types. The snippet illustrates **Spring Batch 5.x** with compatible Spring Retry/Spring DAO and matching reader/processor/writer beans. Configure a transaction manager that actually manages the business write resource.

### Understanding Each Setting Precisely

| Setting | Function |
| --- | --- |
| `.faultTolerant()` | Enables builder supporting retry/skip for chunk processing |
| `.retry(TransientDataAccessException.class)` | Enables retrying classified transient DB error types |
| `.retryLimit(3)` | Sets attempt limit per framework retry policy; verify actual call counts in tests |
| `.backOffPolicy(backoff)` | Spaces out retries; prevents tight retry loops |
| `.skip(FlatFileParseException.class)` | Allows skipping malformed parse lines if budget remains |
| `.skip(InvalidOrderRecordException.class)` | Allows skipping validation-error records |
| `.skipLimit(10)` | At most 10 accepted skips **in one `StepExecution`**, combined across read/process/write |
| `.noSkip(DataAccessException.class)` | Explicitly forbids skipping DB error hierarchy, even if another rule broadens |
| `.listener(skipListener)` | Records **items actually skipped**, not every exception ever thrown |

**Two things to verify at runtime:**

1. Spring may wrap exceptions across layers or use varying exception translators. If code only retries `TransientDataAccessException` yet receives an untranslated `SQLTransientException`, the operation may fail immediately. Inspect **actual runtime exceptions** and add only proven-safe retryable types.
2. Read/process/write mechanics, retries, transactions, and callbacks behave differently across phases. For instance, a writer can be re-invoked after rollback to isolate a faulty item. Do not infer every item gets exactly three HTTP/SQL calls solely from `retryLimit(3)`.

### Why Must These Configurations Never Be Used?

~~~java
// Dangerous: allows skipping system errors too.
.faultTolerant()
.skip(Exception.class)
.skipLimit(100_000)
~~~

~~~java
// Equally dangerous: treats database disconnects as item errors.
.faultTolerant()
.skip(DataAccessException.class)
.skipLimit(10_000)
~~~

These two examples **are not recovery solutions**. They turn unhandleable outages into "bad source data," risking widespread loss of valid records. Use a narrow exception allowlist and explicit fail policies.

## 5. Separating Validation Errors from System Errors in the Processor

A processor should classify errors at a **well-understood** boundary:

~~~java
public final class InvalidOrderRecordException
        extends RuntimeException {
    public InvalidOrderRecordException(String message) {
        super(message);
    }
}

public final class OrderValidator
        implements ItemProcessor<InputOrder, OutputOrder> {

    @Override
    public OutputOrder process(InputOrder input) {
        if (input.orderCode() == null
                || input.orderCode().isBlank()) {
            throw new InvalidOrderRecordException(
                    "Missing orderCode, sourceId=" + input.sourceId());
        }

        if (input.amountMinor() <= 0) {
            throw new InvalidOrderRecordException(
                    "Invalid amount, sourceId=" + input.sourceId());
        }

        return new OutputOrder(
                input.sourceId(),
                input.orderCode(),
                input.amountMinor());
    }
}
~~~

`InputOrder` and `OutputOrder` are project-defined records/POJOs; the example uses `sourceId()`, `orderCode()`, and `amountMinor()`. Add the `ItemProcessor` import; in real Java code, place each `public` top-level class in its own file. Exception messages should include only safe source IDs—never log card numbers, usernames, or sensitive data.

**Do not write:**

~~~java
try {
    return enrichFromDatabase(input);
} catch (Exception ignored) {
    return null; // Silently filters even when the DB disconnects!
}
~~~

`ItemProcessor.process(...)` returning `null` increments `filterCount`, **does not increment `skipCount`**, and does not invoke `SkipListener`. This is an especially dangerous way to hide infrastructure outages: the job may report success while all data that should have been written was "filtered."

A safer design: throw `InvalidOrderRecordException` only when the **record** itself violates rules; for DB or API failures, propagate typed errors to be handled by retry/fail/reconcile—never return `null`.

## 6. When Retries Exhaust: Fail, Never Auto-Skip

With the configuration in Section 4:

~~~text
Worker writes a chunk:
  Attempt #1 -> TransientDataAccessException
  Attempt #2 -> TransientDataAccessException
  Attempt #3 -> TransientDataAccessException

Once retry policy disallows further attempts:
  - DataAccessException is not skippable
  - Worker step becomes FAILED
  - Metadata/checkpoint preserved for restart
  - The 200 items in the chunk are not treated as "bad data"
~~~

Attempt counts here are **illustrations of the tested policy**, not a guarantee of absolute writer invocation counts under all conditions. When a chunk rolls back, the framework may issue additional calls depending on reader/writer, retry/skip, transactions, and restarts.

### Warning on Unsafe Retries

Even `TransientDataAccessException` requires examining **side effects**:

- Retrying a rolled-back database transaction is usually safe if the writer is pure DB and protected by the transaction.
- If the processor/writer already sent emails, messages, or HTTP requests before the DB failed, replaying may resend them.
- If the DB commit succeeded yet the caller timed out with an unknown result, check an idempotency key / business ledger before retrying.

**Retry and fail are not enough for exactly-once side effects.** They are only one piece of recovery; targets must enforce unique business keys/idempotent operations or reconciliation.

## 7. Transactions: Distinguishing True Rollback from Uncertain Outcomes

### 7.1. Writer and Metadata in the Same Matching Transaction

When the business database and `JobRepository` checkpoints genuinely participate in the same atomic transaction, rollback reverts both uncommitted data and step progress to the prior state. This supports restarting from the checkpoint.

~~~mermaid
sequenceDiagram
    participant S as Worker chunk
    participant D as Business DB
    participant R as JobRepository
    S->>D: Write 200 items in transaction
    S->>R: Save checkpoint/metadata per lifecycle
    Note over D,R: Atomic only when coordinated in the same transaction
    S--xD: Failure before commit
    D-->>S: Rollback
    Note over S: Retry or restart from prior checkpoint
~~~

**Do not infer atomicity merely from the name `transactionManager` or `@Transactional`.** If a job uses separate business and repository DBs, a single local transaction manager usually does not span both. Know which resources are enlisted and test crash windows.

### 7.2. Writer Calling HTTP or a Message Broker

~~~text
Item A -> Writer calls HTTP API -> API commits successfully
                                 |
                                 +-- response is lost
                                 |
                                 +-- worker throws timeout
                                 |
                                 +-- chunk transaction rolls back
                                 |
                                 +-- item A is reprocessed
~~~

At this point:

- Batch rollback **does not** undo the committed HTTP transaction at the target.
- A timeout does not prove the API failed to execute.
- Skipping item A after a timeout also does not prove no side effect occurred.
- Retrying with a new key can trigger the side effect a **second time**.

**Safe approach:** generate a stable business operation ID; have the receiver handle it idempotently; for uncertain outcomes, query status by operation ID and persist `UNKNOWN/PENDING_CONFIRMATION` until verified. If the API supports neither idempotency nor status lookup, never promise "exactly once" from Spring Batch alone.

### 7.3. Use a Transactional Outbox When Emitting Events

If a chunk writes to the database and emits an `OrderImported` event:

1. Writer inserts the business row and an **outbox row** in the same matching transaction.
2. Post-commit, a dispatcher reads the outbox and publishes.
3. The dispatcher may re-publish after timeouts; the event ID must remain **stable** across retries.
4. Downstream consumers use an inbox/dedupe or operation ID to block duplicate effects.

An outbox makes send intent durable—**it does not turn broker delivery into exactly-once across every system by itself**. Conversely, "skipping when publish fails" without an outbox can lose valid events.

## 8. `SkipListener` Is Not Where DB Errors Get Logged as Bad Items

`SkipListener<I,O>` has three callbacks:

~~~java
public interface SkipListener<I, O> {
    void onSkipInRead(Throwable t);
    void onSkipInProcess(I item, Throwable t);
    void onSkipInWrite(O item, Throwable t);
}
~~~

Callbacks should record **items actually skipped** once the framework decides skipping applies. A transient retry that succeeds is **not** a skipped item. A non-skippable infrastructure failure fails the step and belongs in **incident logs/metrics/alerts** or a `StepExecutionListener`, not dumping every DB-failed item into quarantine as a "bad record."

### Example Listener Recording Data Errors

~~~java
import org.springframework.batch.core.SkipListener;
import org.springframework.batch.item.file.FlatFileParseException;

public final class OrderDataSkipListener
        implements SkipListener<InputOrder, OutputOrder> {

    private final DataQuarantineSink sink;
    private final String sourceVersion;
    private final String fileId;

    public OrderDataSkipListener(
            DataQuarantineSink sink,
            String sourceVersion,
            String fileId) {
        this.sink = sink;
        this.sourceVersion = sourceVersion;
        this.fileId = fileId;
    }

    @Override
    public void onSkipInRead(Throwable error) {
        if (!(error instanceof FlatFileParseException parsed)) {
            throw new IllegalStateException(
                    "Read skip lacks reliable source position", error);
        }
        String key = fileId + ":" + parsed.getLineNumber();
        sink.record(sourceVersion, key, "READ", "PARSE_ERROR");
    }

    @Override
    public void onSkipInProcess(InputOrder item, Throwable error) {
        sink.record(sourceVersion, item.sourceId(),
                "PROCESS", "INVALID_ORDER");
    }

    @Override
    public void onSkipInWrite(OutputOrder item, Throwable error) {
        sink.record(sourceVersion, item.sourceId(),
                "WRITE", "REJECTED_ITEM");
    }
}
~~~

`DataQuarantineSink` is an application-defined contract that must persist durably and idempotently. In real projects, reason-code mapping must inspect exact exceptions; never tag every write exception as `REJECTED_ITEM`. The example assumes **only dedicated data exceptions** ever pass through the listener.

### Read Errors Need Physical Identification

If a CSV reader fails parsing before creating `InputOrder`, you cannot use the business ID of a nonexistent object. Use `sourceVersion + fileId + logicalRecordPosition`, verifying record/line semantics on the actual parser. Using a shared `UNKNOWN` key for all read skips is wrong because multiple faulty lines collapse together.

### Never Let Listeners Leak Data Across Workers

In local partitioning, if a singleton listener holds a mutable `currentFileId` field mutated in `beforeStep`, worker B can overwrite the filename worker A is using. Use `@StepScope` to bind metadata per `StepExecution` or write a completely stateless listener. The quarantine sink must be thread-safe and enforce database unique keys; bean scope does not replace transactions.

## 9. Why `skipLimit` Alone Cannot Protect the Whole Job at Scale

In a partitioned job, each worker has its own `StepExecution` with `readSkipCount`, `processSkipCount`, `writeSkipCount`, and `skipLimit`.

For example, a manager spawns **16 workers**, each configured with `skipLimit(10)`:

~~~text
Per-worker threshold = max 10 accepted skips
Worker count         = 16

If all 16 workers exhaust their budgets:
  Total accepted skips across those executions
  can reach 160, not 10.
~~~

If `DataAccessException` is made skippable, a shared outage can cause **many workers to burn through budgets simultaneously**, rapidly inflating dropped items. Once other workers have committed, rolling back one failed worker **does not** undo data committed by completed workers.

### Two Layers of Guardrails

| Layer | Goal | Design |
| --- | --- | --- |
| **Worker `StepExecution`** | Stop a partition with too many bad records | Exception allowlist + low `skipLimit`, alerts |
| **`JobInstance`/snapshot** | Block unacceptable overall data quality | Count unique faulty items, per-tenant/file rates, publish gate |
| **Cluster-wide infrastructure** | Halt the workload when shared DB/API/broker fails | Circuit breaker / health gate / incident coordinator; worker failure propagation |
| **Downstream workflow** | Prevent publishing missing/duplicate data | Staging, reconciliation, controlled publish |

**Never use a `static AtomicInteger` as a job-wide budget**: it vanishes on restart and is not shared across JVMs. If the business needs an exact global quota, use an atomic durable store accounting for rollbacks/replays and item identity—or validate upfront and publish after reconciliation.

## 10. Multi-Threaded Steps and Parallel Steps: Amplified Infrastructure Errors

### Multi-Threaded Step

A `TaskExecutor` on a single step runs multiple chunks concurrently. When the DB errors, multiple threads may retry at once:

- Every retry occupies a thread and system resources.
- Exhausting connection pool slots triggers cascading timeouts, spreading failures.
- Stateful readers/writers are not automatically thread-safe; `@StepScope` is **per `StepExecution`**, not per chunk thread.
- Updating a shared `lastProcessedId` variable from multiple threads can produce out-of-order checkpoints.

**Do not raise `retryLimit` to compensate for thread starvation.** Measure queue depths, connection pools, lock waits, and transaction latency, and pick appropriate concurrency limits.

### Parallel Steps

Two parallel flow steps may share a database; one outage hits both. One step failing can pull the job into an incomplete state depending on flow transitions, while the sibling step may have already committed many chunks.

Avoid skipping broad exceptions just to force independent steps onward: clearly separate **which step must stop**, which can recover safely, and job-completion aggregation conditions.

### Partitioning

~~~mermaid
flowchart TB
    M["Partition manager"] --> A["Worker A: DB write OK<br/>COMPLETED"]
    M --> B["Worker B: DB timeout<br/>Retry → FAILED"]
    M --> C["Worker C: DB timeout<br/>Retry → FAILED"]
    M --> D["Worker D: committed some chunks"]
    A --> R[("JobRepository / metadata")]
    B --> R
    C --> R
    D --> R
    R --> S["Operator: investigate & restart<br/>same JobInstance"]
~~~

One `FAILED` worker does not mean other workers wrote nothing. During recovery, use `JobRepository`, checkpoints, and business identity to determine which slices need rerunning; avoid rerunning all inputs under a **new `JobInstance`** without an idempotency plan.

## 11. Remote Chunking/Partitioning: When Timeouts Do Not Mean Worker Failure

### Remote Chunking

The manager sends chunk requests via a broker; workers process and return replies. A manager timeout can mean:

1. The broker never delivered the message.
2. The worker received it but has not processed it yet.
3. The worker wrote data and committed, and **the reply/ACK was lost**.
4. The reply reached the broker, yet the manager has not consumed it or updated progress.

**Never skip an entire chunk because the manager missed a timely reply.** This is fundamentally a communication/uncertain-state issue, not 200 invalid items in the chunk.

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Broker
    participant W as Worker
    participant D as Business DB
    M->>Q: ChunkRequest C-17
    Q->>W: Deliver C-17
    W->>D: Process/write
    D-->>W: Commit
    W--xM: Reply lost
    M->>M: Timeout
    Note over M: Must not infer items are bad
    Q->>W: Redelivery if transport requests
    W->>D: Dedupe by business operation key
    W-->>M: Valid reply/correlation
~~~

Redelivery, ACK, and reply correlation behaviors depend on your actual broker and adapters, not a universal guarantee across all Spring Batch Integration setups.

### Remote Partitioning

A worker `StepExecution` running in another JVM may still be executing when the manager assumes it timed out. Launching a new worker risks **two owners** working the same partition.

Safeguards:

- Inspect `StepExecution`/`JobRepository` and heartbeats/claims per architecture.
- Use leases/fencing when needed to stop an old worker from writing after failover.
- Protect target business effects with unique business operation keys / idempotency.
- Restart only the same `JobInstance` per policy, keeping partition key → input range stable.
- Reconcile data before advancing downstream/publish states.

**Never treat a metadata failure/timeout as proof external side effects did not happen.** If a worker called an off-transaction API, query actual status at the target.

## 12. Backoff, Timeouts, Circuit Breakers, and Fail-Fast

A sound infrastructure error policy is not "retry endlessly," but **bounded, measurable retry**.

### Bounded Backoff

Suppose attempts wait `200 ms → 400 ms` between retries under `ExponentialBackOffPolicy`. These values are **illustrative only**, not default recommendations. A multi-minute outage will not resolve in a few hundred milliseconds.

When many workers retry simultaneously, add **jitter** or appropriate throttling so pods do not wake up and strike at once. Basic `ExponentialBackOffPolicy` illustrates exponential backoff only and **does not promise jitter by default**.

### Deadlines per Request

Each operation has:

- Connect timeout;
- Read/response timeout;
- Overall deadline;
- Retry budget and backoff duration;
- Concurrency limit.

Without timeouts, threads hang indefinitely and pin connection slots. Without budgets, items retry continuously during an outage.

### Circuit Breakers and Health Gates

When error rates breach a shared threshold:

1. Stop dispatching new work to workers dependent on the failing service.
2. Let in-flight chunks complete/roll back along safe boundaries.
3. Alert clearly on which backend failed, since when, and how many partitions are impacted.
4. Probe recovery with low traffic once the dependency heals.
5. Restart/resume from trustworthy checkpoints and reconcile business effects.

**A circuit breaker does not replace `JobRepository` or transactions**; it prevents outage amplification and request storms.

### Nested Retries

~~~text
Spring Batch faultTolerant retryLimit(3)
  × HTTP client retry(2)
    × broker redelivery / job restart

Actual total calls can vastly exceed the attempt count
an operator reads from any single layer's config.
~~~

Assign **one primary retry layer** and measure real request counts. Never retry a non-idempotent payment command merely because an exception contains the word "Timeout."

## 13. Use Metadata to Investigate Instead of Converting Failures into Skips

In the default schema, `BATCH_STEP_EXECUTION` stores statuses and counters for each step/worker execution.

~~~sql
SELECT
    STEP_EXECUTION_ID,
    JOB_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    READ_COUNT,
    WRITE_COUNT,
    FILTER_COUNT,
    READ_SKIP_COUNT,
    PROCESS_SKIP_COUNT,
    WRITE_SKIP_COUNT,
    ROLLBACK_COUNT,
    COMMIT_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
~~~

Note that table prefixes may differ from `BATCH_`; use `JobExplorer` to read metadata via API. Managers and workers have distinct executions; **never sum manager and worker counters** and treat that as unique items.

### What Else to Inspect?

| Signal | Interpretation |
| --- | --- |
| `readSkipCount` / `processSkipCount` / `writeSkipCount` | Recorded skips in execution; reserved for data errors |
| Spiking `rollbackCount` | Writer/transaction likely failing; inspect exceptions |
| `BatchStatus.FAILED` | Step/job did not complete; inspect and follow restart policy |
| `ExitStatus`, failure exceptions | Describes exit reason/rule; does not replace transaction verification |
| Exhausted DB connections | Too many workers retrying or slow downstream |
| Queue lag, broker redelivery | Messaging layer may be redelivering work units |
| `UNKNOWN` / pending-reconcile items | Unconfirmed external effects; do not publish |
| Unique input/output business keys | Proof of data completeness and zero duplicates |

A job with `BatchStatus.COMPLETED` and `readSkipCount=500` **does not self-prove** all 500 bad records were handled properly. Audit source keys against approved quality policies.

### Alerting Rules for Infrastructure

Do not wait until `skipLimit` runs out to detect an outage. Alert on:

- Rate of `DataAccessException`/connection timeouts across **multiple workers**;
- P95/P99 transaction latency, pool waits, lock waits;
- Rollback/retry rate and count of `FAILED`/`STOPPED` partitions;
- 5xx/429 error rates, broker redeliveries, DLQ depth;
- Unconfirmed business operations and post-reconciliation mismatches.

Metrics must separate **attempt counts** from **unique source/business IDs**. Never put individual `sourceId` values into time-series labels due to high cardinality; use controlled logs/audits for lookups.

## 14. Testing: Proving DB Failures Are Not Skipped

An apparently sound configuration can still misclassify exceptions due to adapters, wrapper exceptions, or code that did `catch (Exception)` and returned `null`. Test both **framework behavior** and **target data**.

### 14.1. Unit Test for Exception Classification

Suppose the application maintains a pure classifier for monitoring/guardrails; a unit test can verify the error lists:

~~~java
import org.springframework.dao.DataAccessException;
import org.springframework.dao.TransientDataAccessResourceException;
import org.springframework.batch.item.file.FlatFileParseException;

public final class FailureClassifier {

    public boolean isDataErrorAllowedToSkip(Throwable error) {
        return error instanceof InvalidOrderRecordException
                || error instanceof FlatFileParseException;
    }

    public boolean isTransientInfrastructure(Throwable error) {
        return error instanceof TransientDataAccessResourceException;
    }
}
~~~

`FailureClassifier` is **illustrative code** and **does not replace Spring Batch's exception classifiers**. Identifying all transient infrastructure errors in a real project depends on your driver, exception translation, and target APIs. In the test below, a transient DB subclass keeps the example clear:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.dao.TransientDataAccessResourceException;

class FailureClassifierTest {

    private final FailureClassifier classifier =
            new FailureClassifier();

    @Test
    void dbErrorMustNotBeTreatedAsSkippableItemError() {
        RuntimeException dbOutage =
                new TransientDataAccessResourceException("Temporary DB error");

        assertFalse(classifier.isDataErrorAllowedToSkip(dbOutage));
        assertTrue(classifier.isTransientInfrastructure(dbOutage));
    }

    @Test
    void validationErrorCanBeSkipped() {
        RuntimeException badRecord =
                new InvalidOrderRecordException("sourceId=ORD-17");

        assertTrue(classifier.isDataErrorAllowedToSkip(badRecord));
        assertFalse(classifier.isTransientInfrastructure(badRecord));
    }
}
~~~

If a DB error is wrapped inside another exception, both the `instanceof` check above and the step policy must be verified against **the actual thrown exception**. Never write a `getCause()` walker that automatically turns wrapped errors into skippable; unwrapping must preserve root cause and business policy.

### 14.2. Integration Test: DB Outage Exceeding Retry Budget

With `spring-batch-test`, `@SpringBatchTest`, and `JobLauncherTestUtils`, a test skeleton:

~~~java
@SpringBatchTest
@SpringJUnitConfig(classes = InfrastructureFailureJobConfig.class)
class InfrastructureFailureIntegrationTest {

    @Autowired
    private JobLauncherTestUtils jobLauncherTestUtils;

    @Test
    void dbOutageMustNotBeSkipped() throws Exception {
        // Test config uses a mock processor/DAO injecting controlled transient faults
        // or Testcontainers/proxy simulating an outage after several items.
        // Reader/writer/transaction manager and JobRepository must remain available
        // so the job itself can persist FAILED status.
        JobParameters parameters = new JobParametersBuilder()
                .addString("testRunId", "infra-outage-001")
                .toJobParameters();

        JobExecution execution =
                jobLauncherTestUtils.launchJob(parameters);

        assertEquals(BatchStatus.FAILED, execution.getStatus());

        // Complete assertions for the worker step:
        // - failure exception belongs to the expected infrastructure group;
        // - processSkipCount/writeSkipCount did not increase due to DB outage;
        // - output/quarantine contain no bogus skipped items;
        // - no off-transaction business side effects were duplicated.
    }
}
~~~

This is an **integration test skeleton**, not a standalone Java class: it needs JUnit 5 and Spring Batch Test imports, configuration/fixture beans, and a fault injector or test database. When testing an outage on the **`JobRepository` database itself**, the framework may be unable to persist final metadata immediately; separate **business DB failures** from **repository DB failures** and verify recovery once the repository returns.

### 14.3. Fault Injection Matrix

| Scenario | What to Prove |
| --- | --- |
| One malformed CSV line | Skipped with audit if allowlist/limit permits |
| Record missing mandatory code | `InvalidOrderRecordException` and quarantined with exact source key |
| DB timeout 1–2 attempts then recovers | Retries succeed; **does not increment `skipCount`** |
| Prolonged DB outage exceeding retry limit | Step `FAILED`; items not mass-skipped |
| Wrong schema/credentials | Fails fast or cleanly, no endless retry/skip |
| Driver returns wrapped exception | Classifier still refuses to skip infrastructure error |
| Processor catches exception and returns `null` | Test detects inflated `filterCount` and missing input |
| Writer error rolls back chunk | Uncommitted items not marked applied |
| DB commits yet response lost | Replay uses unique operation key; effect not written twice |
| HTTP timeout after provider processes | Keeps same idempotency key; reconciles `UNKNOWN` |
| One worker fails, other partitions complete | Metadata and outputs reconciled prior to restart |
| Multiple workers hit DB outage together | Bounded retries; no request storm exceeding quota |
| Remote chunk reply lost | Chunk not treated as "bad data"; redelivery handled safely |
| Old worker still running, new worker starts | Fencing/claims and target idempotency protect effects |
| Skip limit right at threshold for data errors | Accepted skips stay within limit |
| DB error occurs while skip budget remains | **Still fails after retries**, never consumes skip budget |
| Quarantine/audit store down | Never silently skips items if auditing is mandatory |
| Restart from checkpoint | No missing/duplicated business keys; partition plan unchanged |

### 14.4. Do Not Assert Only `BatchStatus`

A trustworthy test must also verify:

1. The set of source business keys is pinned by snapshot/manifest.
2. Outputs are unique per business operation key with accurate values.
3. `QUARANTINED` items are **skippable data errors**, never DB/network outages.
4. Uncommitted items are never marked `APPLIED`.
5. `FAILED` partitions retain a restart path, and `COMPLETED` partitions are not needlessly rerun.
6. Off-transaction side effects are not sent repeatedly without control.

Checking only `writeCount` can miss writers that performed upserts/no-ops or fired multiple HTTP calls. Reconciling at the **business store/receiver** is the proof of real effects.

## 15. Operations Runbook: Stopping and Recovering from Infrastructure Failures

When bursts of `DataAccessException` or timeouts occur in a batch:

1. **Scope the incident:** Record `JobInstance`, `JobExecution`, step/partition names, input snapshot, and outage window.
2. **Classify the root cause:** Connection pool, DB restart, lock waits, disk, credentials, schema migration, broker/API, or network failure? Inspect actual exception causes.
3. **Halt new work dispatch if needed:** Curb retry storms; ensure in-flight chunks have clean rollback/commit paths.
4. **Inspect worker states:** `FAILED`, `STOPPED`, `COMPLETED`, checkpoints, and committed chunks; never assume all workers failed identically.
5. **Check target systems:** Were business effects committed without Batch recording them? Do external APIs hold `UNKNOWN` states needing reconciliation?
6. **Never raise `skipLimit` as a knee-jerk reaction:** Infrastructure errors do not become item errors merely because item counts are high.
7. **Repair dependencies:** Restore database/broker/API, tune pools/timeouts/rate limits, or roll back faulty deploys.
8. **Verify recovery at low load:** Confirm health, transactions, SQL queries, and idempotency before scaling concurrency back up.
9. **Restart properly:** Keep the same `JobInstance` and partition key → input range when resuming; use supported operational APIs instead of editing DB metadata.
10. **Reconcile before publishing:** Source key sets, outputs, valid filters, quarantine, and unconfirmed operations must satisfy the data contract.

### When Must Publishing Be Blocked?

Block publication if:

- Infrastructure failures leave uncertainty about which items committed;
- Business outputs are missing/duplicated or `APPLIED` lacks target confirmation;
- Any worker remains `FAILED/STOPPED` in a pipeline requiring completeness;
- Transfers/payments/emails sit in **unknown execution state**;
- Quarantine holds excessive items or non-allowlisted failure causes;
- Partition plan/snapshot may have changed, invalidating checkpoints.

If the pipeline already streamed results downstream, a final publish gate **cannot auto-recall side effects**; therefore build staging, outboxes, or compensation/reconciliation from the start.

## 16. Pre-Production Design Checklist

| Check | Passing Criterion |
| --- | --- |
| Exception allowlist | Only approved data errors are skippable |
| No broad skips | No careless `skip(Exception.class)` / `skip(DataAccessException.class)` |
| Retry classifier | Realistic transient error list and safe conditions for retry |
| Retry budget | Limits, timeouts, backoff configured without accidental stacked retries |
| Transactions | Clear which resources (business DB, `JobRepository`, broker/API) share transactions |
| Checkpoints | `ItemStream` reader, immutable snapshot, stable sort key/partition plan |
| Idempotency | Business operation key stable across retry/restart/redelivery |
| Auditing | `SkipListener` logs source key/reason of genuinely skipped items; never tags system failures as bad records |
| Partitioning | Independent worker state; shared outages detected at job/cluster level |
| Remote delivery | Reply/ACK loss neither skips chunks nor duplicates effects |
| Observability | Rollback/retry/infrastructure error metrics and quality reconciliation in place |
| Recovery | Fail/restart/reconcile runbook documented; no manual metadata edits |
| Validation | Fault injection covers DB outages, post-commit timeouts, and worker concurrency |

## 17. Case Study Exercise

A batch imports **4 million records** from 16 CSV files across 8 partitions. The worker step configures:

~~~java
.faultTolerant()
.skip(Exception.class)
.skipLimit(5_000)
.retry(TransientDataAccessException.class)
.retryLimit(3)
~~~

After 10 minutes, the target database disconnects. Workers keep retrying writes, rolling back, and then skipping many items. Dashboards still show some partitions `COMPLETED`, while `writeCount`/`skipCount` spike abnormally. Ops suggests **raising `skipLimit` to 50,000** so the job finishes before market open.

**Questions:**

1. Why is `skip(Exception.class)` more dangerous than a specific validation allowlist?
2. After three DB failure attempts, what is the right thing to happen to the worker?
3. Can items skipped due to DB failures be considered "data quality errors"?
4. If the DB already committed a chunk yet the worker lost its reply, what can a retry cause?
5. When 8 workers retry the DB simultaneously, which resources can bottleneck?
6. How should configuration and operations be changed to prevent losing or duplicating data?
7. What must be reconciled before permitting publication?

**Answer Guidance:** DB errors affect completely valid items, so broad skipping converts infrastructure failures into data loss. Allowlist `InvalidOrderRecordException`/`FlatFileParseException` for skip, apply bounded retry to transient DB exceptions, fail the step if dependencies do not recover, and inspect `JobRepository` and commits. Business writers need idempotency to survive replay, especially when DB/outbox/HTTP sit in separate transactions. Concurrency caps and backoff prevent retry storms. After fixing the outage, restart the exact `JobInstance`, keep the partition plan/snapshot unchanged, and reconcile source business keys against outputs, filters, quarantine, and unconfirmed outcomes.

## References

- [Spring Batch Reference — Configuring Skip Logic](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/configuring-skip.html): exception classification, `skipLimit`, and examples.
- [Spring Batch Reference — Configuring Retry Logic](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/retry-logic.html): retries in fault-tolerant chunk steps.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): checkpoints, `ItemStream`, and restarts.
- [Spring Batch Reference — Chunk-Oriented Processing](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html): read/process/write/transactions.
- [Spring Batch Reference — Intercepting Step Execution](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/intercepting-execution.html): listeners and lifecycle observation.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel steps, partitioning.
- [Spring Batch Reference — Spring Batch Integration](https://docs.spring.io/spring-batch/reference/spring-batch-integration.html): remote chunking/partitioning via middleware.
- [Spring Framework Reference — Data Access Exception Hierarchy](https://docs.spring.io/spring-framework/reference/data-access/dao.html): `DataAccessException` hierarchy and transient classification.
- [Spring Framework Reference — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): transaction boundaries and rollbacks.
- [Spring Batch Reference — Metadata Schema](https://docs.spring.io/spring-batch/reference/schema-appendix.html): statuses/counters in `BATCH_STEP_EXECUTION`.

> **Key Takeaway:** **Infrastructure errors are not item errors.** With Spring Batch, **selectively skip** invalid data records approved for isolation; apply **bounded retries** for transient errors where re-attempting is safe; **fail and restart in a controlled manner** when infrastructure does not recover. Whenever off-transaction APIs, brokers, or databases are involved, add **idempotency, `UNKNOWN` states, and reconciliation**, especially in parallel or distributed jobs. Never raise `skipLimit` to mask disconnects, timeouts, or system failures.
