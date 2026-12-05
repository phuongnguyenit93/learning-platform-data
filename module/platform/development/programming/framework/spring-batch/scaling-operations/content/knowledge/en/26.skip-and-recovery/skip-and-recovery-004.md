# Skip Listener for Recording Items in Spring Batch

> **Chapter:** Skip and Recovery
> **Module:** SPRING_BATCH_SCALING_OPERATIONS — Scaling Spring Batch for large data workloads with multi-threaded steps, parallel steps, partitioning, and distributed models; measuring bottlenecks, ensuring thread safety, retry/restart, and operating within real resource constraints.

In a job processing millions of records, **allowing skips does not mean losing track of skipped records**. `SkipListener` helps record the cause and identity of an item skipped during the read, process, or write phase. To use it safely, you must also understand callback lifecycles, transaction boundaries, the risk of repeated callbacks upon restart, and how to audit the final dataset.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish `onSkipInRead`, `onSkipInProcess`, and `onSkipInWrite`, especially read failures where **an item has not yet been created**.
2. Configure `SkipListener` with a Spring Batch 5.x fault-tolerant chunk step, exception allowlist, and `skipLimit`.
3. Design an audit/quarantine record with a durable item identifier, error code, and replay status.
4. Understand how listener invocations relate to commits, rollbacks, retries, restarts, `ExecutionContext`, and writers with external non-transactional side effects.
5. Test listeners across multiple partitions/workers without cross-polluting data, creating duplicate error records, or masking incidents.

## 1. Problem: The Job Continues, Where Do Faulty Records Go?

Suppose a system imports 500,000 orders from a CSV file. During execution, three cases arise:

| Phase | Error Example | Information Available When Error Occurs |
| --- | --- | --- |
| **Read** | Line 127 has an unparseable transaction date | Exception, file name, and line number; **`InputOrder` may not exist yet** |
| **Process** | `InputOrder` has a negative amount | Original `InputOrder` and exception |
| **Write** | Writer rejects `OutputOrder` due to a destination business rule | Intended `OutputOrder` and exception |

If the exception is configured as *skippable*, `skipLimit` still has budget, and fault-tolerant processing determines the item can be skipped, Spring Batch continues processing the remaining data.

However, without a traceable error log, the operations team will not know:

- Which source records were excluded from the output?
- At which step did they fail, and due to which rule?
- Which file/snapshot/tenant/partition did they belong to?
- After fixing the data, which records need to be replayed?
- Was the same item recorded multiple times after a rollback or restart?

`SkipListener` solves the **observing skipped items** part; skip policies, audit durability, replay capability, and reconciliation must be designed on top of it.

~~~mermaid
flowchart TD
    A["CSV / Database source"] --> R["ItemReader"]
    R --> P["ItemProcessor"]
    P --> W["ItemWriter"]
    R -- "Skippable error" --> S["Chunk skip / retry mechanism"]
    P -- "Skippable error" --> S
    W -- "Skippable error" --> S
    S --> L["SkipListener<br/>read / process / write"]
    L --> Q[("Quarantine / Audit")]
    W --> D[("Business output")]
    Q --> X["Fix data → controlled replay"]
~~~

This diagram shows the business flow and does not depict all rollbacks and retries the framework may perform before confirming a skip.

## 2. The `SkipListener` Contract

In Spring Batch, the `SkipListener<I, O>` interface has three callbacks:

~~~java
public interface SkipListener<I, O> {
    void onSkipInRead(Throwable t);
    void onSkipInProcess(I item, Throwable t);
    void onSkipInWrite(O item, Throwable t);
}
~~~

In modern Spring Batch versions, these methods have default implementations; an implementing class only needs to override the relevant callbacks.

| Callback | Item Received? | When to Record? | Notes |
| --- | --- | --- | --- |
| `onSkipInRead(Throwable)` | **No** item parameter | Reader cannot return a valid item from input | Extract file/line or source position from the exception or reader metadata |
| `onSkipInProcess(I, Throwable)` | Has **input item** | Processor fails and item is skipped | Use a stable business/source ID from the input |
| `onSkipInWrite(O, Throwable)` | Has **output item** | Writer fails and item is skipped | Preserve correlation from output back to source ID |

**Important distinction:** Callbacks apply only to items **definitively decided to be skipped**, not every thrown exception. A transient error that succeeds on retry must not appear as a skipped item. Items filtered by the processor returning `null` also **do not** trigger `SkipListener`.

### Why Does `onSkipInRead` Have No Item?

If the reader is parsing `"2026-99-55;ORDER-123"` and the tokenizer/mapper fails, it may not have constructed an `InputOrder` yet. Therefore, the API only passes `Throwable`. With `FlatFileItemReader`, `FlatFileParseException` usually provides the **line number** and source line details; do not assume every reader or exception provides a line number.

Do not generate a dummy business key like `"UNKNOWN"` for all read errors: that merges distinct failures into one item and destroys replayability.

### How Does a Listener Differ from General Exception Handling?

| Mechanism | Purpose |
| --- | --- |
| `skip(...)` / `noSkip(...)` | Classify which exceptions are allowed to be skipped |
| `skipLimit(...)` | Cap total accepted skips in a `StepExecution` |
| `retry(...)` / `retryLimit(...)` | Retry potentially transient errors |
| `SkipPolicy` | Customize the skip decision given an exception and current count |
| **`SkipListener`** | **Observe and record items actually skipped** |
| `ItemReadListener` / `ItemProcessListener` / `ItemWriteListener` | Observe read/process/write operations, not just skips |
| `StepExecutionListener` | Observe overall step lifecycle and outcome |

Do not put "should this be skipped?" decision logic into `SkipListener`. Having a listener throw an exception can fail the step, but it is no substitute for a testable policy on `faultTolerant()`.

## 3. Callback Timing and Transaction Boundaries

In fault-tolerant chunk processing, Spring Batch designs skip callbacks to fire once a skip has been processed within the chunk cycle; in the standard flow, they are invoked **near commit time** to support persisting audit trails in the same transaction. Do not misinterpret this as a guarantee that "every external audit call is committed exactly once."

~~~mermaid
sequenceDiagram
    participant R as Reader / Processor / Writer
    participant B as Fault-tolerant chunk step
    participant L as SkipListener
    participant A as Transactional audit store
    participant D as Business database
    R->>B: Encounters skippable exception
    B->>B: Retry / rollback / isolate item if needed
    B->>L: Corresponding skip callback
    L->>A: Write idempotent audit
    B->>D: Commit chunk results accordingly
    Note over A,D: Same transaction only if genuinely configured together
~~~

Points to keep in mind:

1. **A retry attempt is not a skip event.** Do not insert a new quarantine row on every exception before knowing the item was skipped.
2. A callback may run inside a transaction that subsequently **rolls back**. If the audit store participates in that transaction, uncommitted audit writes roll back with it.
3. If the listener directly sends HTTP requests, emails, Kafka messages, or writes to a separate database, those side effects **may already happen before the main transaction commits**.
4. Across multiple runs/restarts, the same item may appear again. Callback mechanics within **a single run** do not replace idempotency **across runs**.
5. If audit records are legally/business mandatory, audit write failures must be handled under an appropriate fail-closed policy; never swallow exceptions just to keep the job "green."

### A Realistic Failure Scenario

~~~text
Worker processes ORDER-882
  ↓
Validation detects bad data, decides to skip
  ↓
SkipListener sends "ORDER-882 skipped" event to audit API
  ↓
API returns success
  ↓
Chunk transaction rolls back due to another error
  ↓
Worker retries / job restarts
  ↓
Audit API may receive the event a second time
~~~

To prevent duplicate records, the audit store must understand the **identity of the faulty record** rather than relying on how many times the callback fired.

## 4. Configuring a Fault-Tolerant Step and Listener

Spring Batch 5.x example importing orders with chunk size 200:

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
import org.springframework.transaction.PlatformTransactionManager;

@Bean
Step importOrdersStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<InputOrder> reader,
        ItemProcessor<InputOrder, OutputOrder> processor,
        ItemWriter<OutputOrder> writer,
        SkipListener<InputOrder, OutputOrder> skipListener) {

    return new StepBuilder("importOrdersStep", jobRepository)
            .<InputOrder, OutputOrder>chunk(200, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .faultTolerant()
            .skip(FlatFileParseException.class)
            .skip(InvalidOrderRecordException.class)
            .skipLimit(10)
            .listener(skipListener)
            .build();
}
~~~

`InputOrder`, `OutputOrder`, and `InvalidOrderRecordException` are application-defined types; the example omits reader/writer configuration, `@Configuration`, and database dependencies.

Here:

- `skip(FlatFileParseException.class)` allows skipping controlled parse-error records.
- `skip(InvalidOrderRecordException.class)` allows skipping items violating defined data rules.
- `skipLimit(10)` is **one combined limit** for read/process/write skips in the `StepExecution`, not ten skips per callback.
- `listener(skipListener)` registers the callback that records skipped items.
- Broad `skip(Exception.class)` is not declared because it could mask database errors, programming bugs, connection failures, or business invariants.

**Write skip case:** If you want to skip an error detected by the writer, classify a **specific, intentional** exception and design the writer to be safe under rollback/re-execution. For example, `DestinationRecordRejectedException` represents only an item failing a target rule, not an arbitrary `DataAccessException`. Never assume database write errors are skippable by default.

### Objects Used in the Example

~~~java
import java.math.BigDecimal;

public record InputOrder(
        String sourceId,
        String orderCode,
        BigDecimal amount) {}

public record OutputOrder(
        String sourceId,
        String orderCode,
        BigDecimal normalizedAmount) {}

public final class InvalidOrderRecordException
        extends RuntimeException {
    public InvalidOrderRecordException(String message) {
        super(message);
    }
}
~~~

`sourceId` is the record identifier within the **input snapshot** and is preserved when mapping from input to output. If the source lacks an ID, design a stable identity such as `sourceVersion + fileId + lineNumber`; do not generate `UUID.randomUUID()` every time the listener runs.

## 5. Writing a `SkipListener` Without Mixing Up Items

A good listener does more than call `log.warn(...)`. It should produce **structured audit events** with clear identity, error details, and partition context.

### 5.1. Audit Event Model

~~~java
public record SkipAuditEvent(
        String sourceVersion,
        String partitionName,
        String sourceKey,
        String phase,          // READ / PROCESS / WRITE
        String reasonCode,
        String exceptionType) {}

public interface SkipAuditSink {
    // Implementations must be designed to be idempotent and transactional
    // when used in production listeners.
    void record(SkipAuditEvent event);
}
~~~

This is a **sample contract**, not a complete database persistence implementation. Separate public-safe audit fields from raw payloads that may contain PII. If raw records must be stored for fixing, place them in a secured quarantine store with access control and retention policies.

### 5.2. Implementing the Three Callbacks

~~~java
import org.springframework.batch.core.SkipListener;
import org.springframework.batch.item.file.FlatFileParseException;

public final class OrderSkipAuditListener
        implements SkipListener<InputOrder, OutputOrder> {

    private final SkipAuditSink sink;
    private final String sourceVersion;
    private final String partitionName;
    private final String fileId;

    public OrderSkipAuditListener(
            SkipAuditSink sink,
            String sourceVersion,
            String partitionName,
            String fileId) {
        this.sink = sink;
        this.sourceVersion = sourceVersion;
        this.partitionName = partitionName;
        this.fileId = fileId;
    }

    @Override
    public void onSkipInRead(Throwable error) {
        if (!(error instanceof FlatFileParseException parse)) {
            // Do not merge unidentifiable read errors into UNKNOWN.
            throw new IllegalStateException(
                    "Cannot identify source record for read skip",
                    error);
        }

        String sourceKey = fileId + ":" + parse.getLineNumber();
        sink.record(event(sourceKey, "READ",
                "INVALID_CSV_RECORD", error));
    }

    @Override
    public void onSkipInProcess(InputOrder item, Throwable error) {
        sink.record(event(item.sourceId(), "PROCESS",
                "INVALID_ORDER", error));
    }

    @Override
    public void onSkipInWrite(OutputOrder item, Throwable error) {
        sink.record(event(item.sourceId(), "WRITE",
                "DESTINATION_REJECTED", error));
    }

    private SkipAuditEvent event(
            String key, String phase, String reason, Throwable error) {
        if (key == null || key.isBlank()) {
            throw new IllegalArgumentException(
                    "No stable source key for skipped item");
        }
        return new SkipAuditEvent(
                sourceVersion, partitionName, key,
                phase, reason, error.getClass().getSimpleName());
    }
}
~~~

The `reasonCode` values above are example codes. In production systems, exception-to-error-code mapping should be **comprehensive and versioned**; do not label all writer errors `DESTINATION_REJECTED` if distinct error types exist.

**Note on `onSkipInRead`:** In this example, read skips are designed exclusively for `FlatFileParseException`. Throwing an error when no identity can be determined is an intentional **fail-closed** choice. For JDBC, JSON streaming, or message readers, you need an appropriate way to extract a record ID/offset; you cannot assume every source has a `lineNumber`.

### 5.3. Registering the Listener Per Worker `StepExecution`

A listener holding per-worker `partitionName`/`fileId` fields must not be a shared mutable singleton when partitioning:

~~~java
import org.springframework.batch.core.SkipListener;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean
@StepScope
SkipListener<InputOrder, OutputOrder> ordersSkipListener(
        SkipAuditSink sink,
        @Value("#{jobParameters['sourceVersion']}")
        String sourceVersion,
        @Value("#{stepExecution.stepName}")
        String partitionName,
        @Value("#{stepExecutionContext['fileId']}")
        String fileId) {
    return new OrderSkipAuditListener(
            sink, sourceVersion, partitionName, fileId);
}
~~~

`@StepScope` lets the target listener hold **immutable metadata per `StepExecution`**; do not use a `currentPartition` field updated by multiple workers on the same singleton. The example assumes the manager/partitioner supplies `fileId`, the job has a `sourceVersion` parameter, and the step-scoped proxy is registered via `.listener(skipListener)`.

Not every listener requires `@StepScope`. A completely **stateless, thread-safe** listener that derives identity from the item/error and delegates to a safe sink can be a singleton. However, never use `@JobScope` to isolate per-partition state.

## 6. Quarantine Must Have Durable Identity and Deduplication

A warning log is only an **investigation signal**; it is not necessarily a reliable error store. For critical pipelines, build a quarantine table/store that supports search, remediation, replay, and reconciliation.

Example logical schema:

| Field | Example | Meaning |
| --- | --- | --- |
| `source_version` | `import-2026-11-26-v2` | Input snapshot or manifest |
| `source_key` | `orders.csv:127` or `ORD-885` | Stable record identifier |
| `phase` | `READ`, `PROCESS`, `WRITE` | Phase where skipped |
| `reason_code` | `INVALID_DATE` | Explicit, classifiable error code |
| `exception_type` | `FlatFileParseException` | Minimal technical detail |
| `partition_name` | `worker:range-0001` | Detection scope |
| `first_seen_at` / `last_seen_at` | UTC timestamp | Auditing and retry |
| `status` | `NEW`, `TRIAGED`, `FIXED`, `REPLAYED` | Remediation workflow |

Example database constraint:

~~~sql
CREATE TABLE skipped_records (
    source_version VARCHAR(120) NOT NULL,
    source_key     VARCHAR(220) NOT NULL,
    phase          VARCHAR(20)  NOT NULL,
    reason_code    VARCHAR(80)  NOT NULL,
    partition_name VARCHAR(180) NOT NULL,
    status         VARCHAR(20)  NOT NULL,
    first_seen_at  TIMESTAMP    NOT NULL,
    last_seen_at   TIMESTAMP    NOT NULL,
    PRIMARY KEY (source_version, source_key, phase)
);
~~~

This is an **illustrative schema**: timestamp generation, indexing, and upsert syntax depend on your database. The key `(source_version, source_key, phase)` ensures an item/stage has a single current quarantine entry within a snapshot. If you need to keep **multiple failure reasons for the same item in one stage**, use a separate **attempt/reason history** table or a different key design; do not silently overwrite earlier causes.

### Choosing an Idempotency Key by Source

| Source | Usable Identity | Considerations |
| --- | --- | --- |
| Immutable CSV | `snapshotId + fileId + lineNumber` | File and line order must stay fixed across restarts |
| Database | `snapshotId + primaryKey` | Rows changing between runs require versioning/cutoffs |
| Kafka/message | `topic + partition + offset` | Track stream version and retention/replay policy |
| API pagination | `sourceVersion + businessId` | Page offsets drift if the source adds/deletes records |
| Multi-tenant | `tenantId + sourceVersion + recordId` | Identity must include tenant namespace |

Do not use `StepExecutionId` as the **unique item key**: on restart, the same partition can get a new `StepExecution`. Store `StepExecutionId` for tracing attempts, while deduplication must rely on data identity that **remains constant across runs**.

## 7. Write Quarantine in the Same Transaction or Send to Another System?

### Option A — Same Database and Same Matching Transaction

If the sink writes to the quarantine table using the same connection/transaction boundary as the chunk, when the transaction rolls back, uncommitted audit rows also roll back. This reduces "audit exists without committed chunk" inconsistencies.

**However:** Merely sharing a `PlatformTransactionManager` does not prove different datasources are coordinated in a single atomic transaction. Verify that reader/writer/audit truly share resources and properly coordinated transactions.

### Option B — Writing to an External System

Sending skip audits directly over HTTP/queue/Kafka from a listener can be useful, but it is not automatically transactional with the job:

~~~text
Listener sends event to audit API
  ↳ API reports success
Chunk in business DB rolls back
  ↳ emitted audit event may not be retracted
Retry / restart
  ↳ the same item may be emitted again
~~~

If downstream must reliably receive events, consider a **transactional outbox**: write the event to an outbox table in the same transaction, then have a dispatcher publish externally with idempotency. Audit consumers should also deduplicate.

### Option C — Log Only for Monitoring, Reconcile in the Final Step

For experimental pipelines or reproducible data, logs may suffice for debugging; however, they should **not** be called a reliable replay-capable quarantine mechanism. Define acceptable log loss, retention, access permissions, and missing-item detection strategies explicitly.

| Requirement | Approach |
| --- | --- |
| Need item-by-item compensation after the job runs | Durable quarantine + source key + status |
| Need atomicity with chunk transaction | Audit/outbox in the matching transaction |
| Send events remotely | Outbox or delivery with dedupe/reconciliation |
| Short-term debugging only | Structured, rate-limited logs without PII |
| Zero audit data loss allowed | Listener or audit step must **fail** if audit cannot be persisted properly |

## 8. Why Does Write Skip Need Closer Testing?

`ItemWriter` typically receives an **entire chunk**, not just a single item. When the writer throws an exception, the framework may need to roll back the chunk and retry in a mode that pinpoints the offending item. Consequently, the writer or processor being called **multiple times** does not mean multiple items were skipped.

Example:

~~~text
Chunk has 5 items: A, B, C, D, E
Batch writer detects C violates a rule
      ↓
Transaction rolls back
      ↓
Framework retries/isolates items via fault-tolerant handling
      ↓
Only C is classified as skippable
      ↓
onSkipInWrite(C, error) records C
      ↓
Remaining items commit per step policy
~~~

This is a conceptual model. Actual behavior depends on the writer, transaction manager, exception classifier, `skipLimit`, and retry/no-rollback policies. For writers with external non-transactional side effects, retrying a whole chunk may replay requests; per-business-item idempotency is required.

**Do not configure `skip(DataAccessException.class)` or `skip(Exception.class)` just so the listener "catches more bad items."** Deadlocks, connection drops, or schema violations require separate retry/fail strategies and investigation.

## 9. `SkipListener` in Partitioning and Remote Workers

When scaling with partitioning, the manager splits work across multiple `StepExecution` instances; a listener registered on the **worker step** records errors **on the worker processing that item**.

~~~mermaid
flowchart TB
    M["Manager PartitionStep"] --> A["Worker A / StepExecution A"]
    M --> B["Worker B / StepExecution B"]
    M --> C["Worker C / StepExecution C"]
    A --> LA["SkipListener A"]
    B --> LB["SkipListener B"]
    C --> LC["SkipListener C"]
    LA --> Q[("Shared quarantine store")]
    LB --> Q
    LC --> Q
    A --> R[("JobRepository")]
    B --> R
    C --> R
~~~

### Three Risks When Multiple Workers Run Concurrently

**1. Cross-talk from mutable singleton beans.** A listener holding a `currentFileId` field assigned in `beforeStep` by multiple workers can log the wrong filename. Use `@StepScope` or a stateless design with explicit context/identity.

**2. Contention when writing audits.** Two workers may encounter the same source key due to overlapping data, retries, or message redelivery. The quarantine store must enforce unique constraints/upserts and business-appropriate conflict handling.

**3. Skip limit is not a job-wide budget.** With 8 workers and `skipLimit(10)` per worker, theoretically up to 80 skipped items could be accepted in one run if every worker exhausts its budget. The listener does not automatically impose a job-wide error cap.

### How Do Local and Remote Differ?

| Factor | Local Partitioning | Remote Partitioning |
| --- | --- | --- |
| Where is the listener? | In worker threads within the same JVM | In remote worker JVMs/containers |
| Can mutable singletons be shared directly? | Yes, across partitions in the same context | Within each worker JVM if it runs multiple partitions; **not** shared Java heap across JVMs |
| Shared quarantine | Can be the same application database | Needs a shared store/transport and appropriate permissions |
| Redelivery of work | Mainly via failures/restarts | Also includes broker retries, redelivery, lost replies |
| Durable identity | `sourceVersion + recordId` | Same, while also accounting for message identity and partition ID |

In remote partitioning, never assume messages are delivered **exactly once**. The system must reconcile `JobRepository`, worker state, and the audit store before deciding to replay.

## 10. Monitoring `SkipListener` with Metrics and Logs

In `StepExecution`, Spring Batch stores these counters:

- `readSkipCount`: skips from the reader;
- `processSkipCount`: skips from the processor;
- `writeSkipCount`: skips from the writer;
- `skipCount`: total skips for the execution.

The listener captures **item identities**, while counters show **how many skips occurred** per execution. These two data sources can diverge if audits roll back, duplicates are deduplicated, or audit writes fail. Never mechanically equate new quarantine rows with raw callback counts.

### Recommended Reconciliations

| What to Compare | Why |
| --- | --- |
| `readSkipCount` ↔ read-error records with source position | Read skips may not have a business object |
| `processSkipCount` ↔ source items failing validation | Verify item ID and reason code |
| `writeSkipCount` ↔ output items rejected by destination | Ensure correlation back to source ID remains intact |
| `skipCount` per worker and job total | Detect anomalous partitions |
| Quarantine **unique item IDs** per snapshot | Distinguish true faulty items from multiple attempts |
| Business output + valid filters + quarantine | Detect missing/duplicate items when inputs are reconcilable |

For simple one-input-one-output dataset reconciliation, you can verify using business key sets:

~~~text
Expected Input IDs
  = Succeeded Output IDs
    ∪ Validly Filtered IDs
    ∪ Quarantined IDs

Sets must be disjoint if business rules require
each input to end in exactly one terminal state.
~~~

Do not blindly apply this identity to one-to-many, aggregating, deduplicating, multi-line record pipelines, or mutating sources; define tailored invariants instead.

### Structured Logging

Log: `JobInstance`, `JobExecutionId`, `StepExecutionId`, partition, source version, source key, phase, reason code. Do not log raw CSV lines or exceptions containing PII. At high volume, avoid logging stack traces for every validation item; aggregate by error code and store necessary details in the quarantine store.

When exporting time-series metrics, do not attach `sourceKey`/`StepExecutionId` to long-lived Prometheus labels: cardinality can explode. Use aggregated counts by job, partition group, and reason code; investigate specific items through audits/logs.

## 11. Listeners and Retry/Restart: Common Misconceptions

| Situation | What Can Happen | Safety Principle |
| --- | --- | --- |
| Validation exception skipped in committed chunk | Listener records the item | Verify audit and business output states match |
| Transient error retried and succeeds | **Not a skipped item** | Do not create a quarantine entry just because an exception occurred |
| Chunk rolls back after callback | Same-transaction audit rolls back; external audit does not | Design transaction/outbox and dedupe carefully |
| Worker fails after committing prior chunks | Earlier skips remain in history | Retain audits, use proper checkpoints |
| Restart same `JobInstance` | Rerun worker gets a new `StepExecution` | Do not base item identity on `StepExecutionId` |
| `COMPLETED` partition had skipped items | Restart usually does not rerun that partition | Replay quarantined items via a separate workflow |
| Broker redelivers remote partition request | Same item may be encountered again | Unique constraints and idempotency at sink/target |
| Input snapshot changes | Line/offset source key may point to a different item | Pin snapshot or include source version |

**Distinguish "replaying skipped items" from "restarting the job."** If a partition completes after skipping 5 items and the job later fails in another partition, restarting usually only processes incomplete partitions. The five faulty items from the completed partition will not automatically be reprocessed. Quarantine must support **a separate data-fix and replay flow**.

## 12. Testing `SkipListener`

### 12.1. Unit Testing Callbacks and Payloads

A small test can invoke the listener directly with a fake sink to verify record ID, phase, reason code, and source key formatting. Example:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class OrderSkipAuditListenerTest {

    @Test
    void processSkipRecordsCorrectItem() {
        List<SkipAuditEvent> saved = new ArrayList<>();
        SkipAuditSink sink = saved::add;

        OrderSkipAuditListener listener =
                new OrderSkipAuditListener(
                        sink, "snapshot-01", "worker:tenant-A", "orders.csv");

        InputOrder bad = new InputOrder(
                "ORDER-882", "ORD-882", null);
        listener.onSkipInProcess(
                bad, new InvalidOrderRecordException("Invalid data"));

        assertEquals(1, saved.size());
        SkipAuditEvent audit = saved.get(0);
        assertEquals("snapshot-01", audit.sourceVersion());
        assertEquals("worker:tenant-A", audit.partitionName());
        assertEquals("ORDER-882", audit.sourceKey());
        assertEquals("PROCESS", audit.phase());
    }
}
~~~

This test only verifies **callback → audit event mapping**. It does not verify whether the framework invokes the callback at the right time, nor does it test rollbacks or database audit durability.

### 12.2. Integration Testing with `SkipLimit` and a Real Writer

Use `spring-batch-test`, `@SpringBatchTest`, and `JobLauncherTestUtils` or an equivalent job launcher:

1. Prepare an input snapshot with **one CSV parse error line**, **one validation error item**, and valid items.
2. Configure skip allowlist, `skipLimit`, transaction manager, and test listener/quarantine sink.
3. Launch the job with explicit `JobParameters`; assert `BatchStatus.COMPLETED` when skips are within the threshold.
4. Read `StepExecution` and verify expected `readSkipCount`, `processSkipCount`, and `writeSkipCount`.
5. Query the quarantine store and confirm **accurate source key, phase, and reason**; verify **no** audit record exists for items that only retried and succeeded.
6. Compare sets of business IDs across output, filters, and quarantine rather than only checking written item counts.

To test `onSkipInWrite`, use a test writer capable of throwing a **dedicated exception for a specific item**, with transactions properly configured and `skip(...)` allowlisting that exception. Do not rely on unstable database errors to expect deterministic callback order.

### 12.3. Boundary, Concurrency, and Restart Testing

| Scenario | What to Prove |
| --- | --- |
| `skipLimit(3)`, exactly 3 faulty items | Items skipped and audited completely; step can complete |
| `skipLimit(3)`, 4th faulty item | Step fails due to exhausted budget; 4th item is not counted as an accepted skip |
| Exception not in allowlist | Step fails; no skip quarantine record created |
| Processor returns `null` | Filtered, **does not** invoke skip listener |
| Transient error retried and succeeds | No bogus quarantine record written |
| Chunk rollback causes item retry | Sink does not produce uncontrolled duplicate rows |
| Two partitions processing different tenants | Listeners do not leak each other's partition/file/source IDs |
| Thread pool reuses threads | Metadata from prior worker does not bleed into the next worker |
| Worker fails and restarts | Unique audit item count does not inflate due to new attempts |
| Worker completes after skipping items | Dedicated replay runbook exists to remediate those items |
| Remote broker redelivers request | Quarantine and business output enforce idempotency |
| Audit store fails to write | Step handles per mandatory policy: fail-closed or reliable compensation |

### 12.4. Do Not Test by Counting Writer Invocations

In a fault-tolerant step, the writer can be re-invoked after rollback to isolate faulty items. Thus, "writer invoked three times" does not mean "three items were skipped." Assert **skip counters**, **unique quarantine records**, **business output**, and transaction states.

## 13. Operations Runbook When Skips Spike

1. **Identify scope:** `JobInstance`, `JobExecution`, `StepExecution`, partition key, input snapshot, read/process/write skip counts.
2. **Check error type:** Is there a new schema/parser error code, or are all workers failing identically?
3. **Inspect audit/quarantine:** Are source keys and phases populated, or are there many unidentifiable `UNKNOWN` errors?
4. **Check transaction behavior:** Does the listener write in the same transaction or send to an external system? Were there rollbacks/retries near the failure?
5. **Verify source state:** Was the file/manifest modified after the job started?
6. **Review budget:** `skipLimit` is per worker `StepExecution`, not an automatic global job limit.
7. **Block publish if needed:** For critical pipelines, write to staging and run quality audits before releasing downstream.
8. **Fix the root cause:** Fix data, parser, validation, or writer; do not reflexively increase the skip threshold.
9. **Controlled recovery:** Restart incomplete work per metadata; skipped items in completed partitions require separate replay.
10. **Post-recovery reconciliation:** Confirm no missing/duplicate business keys; quarantine statuses update accurately; alerts return to normal levels.

### What Should Be Monitored?

| Metric/Observation | Goal |
| --- | --- |
| `readSkipCount` / `processSkipCount` / `writeSkipCount` | Distinguish which skip category is rising |
| **Unique** faulty items per snapshot and reason code | Avoid confusing items with attempts/callbacks |
| `NEW` quarantine rows and time waiting for fix | Track remediation backlog |
| `rollbackCount`, transaction latency | Detect writer failures/loops caused by transactions |
| Throughput, CPU, log volume | Measure overhead when exceptions spike |
| Error rate by tenant/file/partition | Catch localized failures masked by totals |
| Items replayed successfully vs. still failing | Evaluate recovery effectiveness |

## 14. Case Study Exercise

A job uses 6 worker partitions to import customer data from CSV files, each worker having `skipLimit(10)`. The listener is written as a singleton holding two mutable fields, `currentFile` and `currentPartition`, set in `beforeStep()`. The `onSkipInRead` callback always writes `sourceKey = currentFile + ":" + lineNumber` to an audit database **in a different transaction** from the writer.

During execution, two workers report the same file in the audit log; after a retry, three audit rows appear for the same source line. One worker completes despite skipping 8 lines. The next day, operations restarts the job expecting those eight lines to automatically reprocess.

**Questions:**

1. Why can the listener log the wrong filename across workers?
2. Why can an audit in a separate database transaction produce duplicates on rollback/retry?
3. What key should be designed to prevent recording the same CSV line multiple times?
4. Can `StepExecutionId` be used as the primary deduplication key?
5. Why does restarting the job fail to automatically fix the eight skipped lines from the `COMPLETED` worker?
6. What tests would you add before returning this job to production?

**Answer Guidance:** A mutable singleton causes **cross-talk**; use a stateless listener or `@StepScope` binding file/partition per worker. Off-transaction audits require idempotency/upserts and can use an outbox to guarantee event delivery. A durable identity should be `sourceVersion + fileId + lineNumber (+ phase)`; `StepExecutionId` changes across attempts so it is only for tracing. A completed partition typically does not rerun on restart; you must fix the input and replay from quarantine via an approved workflow. Minimum tests: concurrent two-file execution, rollback, retry, restart, audit failure, duplicate source keys, and output reconciliation.

## References

- [Spring Batch Reference — Intercepting Step Execution](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/intercepting-execution.html): listeners in chunk-oriented steps and callback semantics.
- [Spring Batch Reference — Configuring Skip Logic](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/configuring-skip.html): skip policy, skip limit, and exception classification.
- [Spring Batch API — SkipListener](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/SkipListener.html): signatures of `onSkipInRead`, `onSkipInProcess`, and `onSkipInWrite`.
- [Spring Batch Reference — Configuring Retry Logic](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/retry-logic.html): retries and transient errors.
- [Spring Batch Reference — Late Binding of Job and Step Attributes](https://docs.spring.io/spring-batch/reference/step/late-binding.html): `@StepScope` and passing per-worker metadata.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): partitioning, multi-threaded steps, and remote processing.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): checkpoints, restarts, and item replay.

> **Key Takeaway:** `SkipListener` is where you identify **items actually skipped** and their reasons—not where you decide whether to skip or replace idempotency. To use it safely at scale, record audits with a **durable source key, phase, and reason**, ensure proper transaction/deduplication handling, isolate state per worker, test rollbacks/restarts, and establish a replay workflow from quarantine.
