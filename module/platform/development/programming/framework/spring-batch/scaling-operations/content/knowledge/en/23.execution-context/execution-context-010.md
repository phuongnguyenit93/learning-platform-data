# Inspecting Context After Restart in Spring Batch

A Spring Batch job processing 10 million records often runs for hours. Suppose the job commits 20,000 items before a worker loses connectivity, transitioning the Step to `FAILED`. When restarting the same `JobInstance`, the application reports `COMPLETED`. **How do you prove the job recovered the exact checkpoint, neither skipped 20,001–20,100 nor duplicated 1–20,000, and didn't accidentally pick up state from another execution?**

The answer is not simply printing `ExecutionContext` once and seeing a `position` key present. You must verify across three independent layers: **the persisted state from the previous run**, **the state actually restored by the reader/worker upon restart**, and **the resulting business data after the restart**. When a job uses multi-threaded steps, parallel steps, partitioning, or remote chunking, verification must also account for multiple `StepExecution`s, cross-resource transactions, message redelivery, and commit ordering.

This lesson belongs to the **ExecutionContext** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module focuses on scaling Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed processing models—learning to measure bottlenecks, ensure thread safety, handle retries/restarts, operate jobs, and select architectures suited to real resources.

**After this lesson, you will be able to:**

- Distinguish `JobInstance`, `JobExecution`, `StepExecution`, and their corresponding contexts before and after restart.
- Use `JobExplorer`, `JobRepository`, `ItemStream.open/update`, and read-only metadata queries to verify checkpoints.
- Identify **when** to capture context values so you avoid invalid comparisons between initial checkpoints and final job outcomes.
- Verify the first record processed after restart, committed item counts, source snapshots, and business outputs.
- Investigate missing keys, type mismatches, serializer issues, renamed readers, partition mapping shifts, and remote message redeliveries.
- Write unit/integration tests with controlled fault injection, same-`JobInstance` restarts, and data reconciliation.
- Build checklists, metrics, and runbooks to operationalize restart verification in production.

## 1. What Does Inspecting Context After Restart Actually Mean?

`ExecutionContext` is a Spring Batch-managed state map, typically persisted in `JobRepository` to support restarts. A reader may store item counts, seek keys, or file offsets; a `Partitioner` may assign ID ranges to workers. However, **a key being present in context does not by itself prove the corresponding progress was committed**.

Separate three distinct questions:

| Question | Evidence to Collect | Common Mistake |
| --- | --- | --- |
| **A. Before restart, where did persisted checkpoints reach?** | `JobExplorer`/`JobRepository` reading the failed run's `StepExecutionContext` | Grabbing a `lastSeenId` variable from logs and treating it as a checkpoint |
| **B. Which state did the restart actually read?** | Logged/captured at `ItemStream.open(context)` or an appropriate listener **before reading items**, for the new `StepExecution` | Inspecting context only after the job finishes and guessing the starting point |
| **C. Is the post-restart result accurate?** | Business key sets, counts, totals/checksums, committed outputs, and external side effects | Checking only `BatchStatus.COMPLETED` |

**Passing A and B is not enough to satisfy C.** A reader might open the right checkpoint while the input source changed, or the writer might have committed before metadata persisted, causing the same items to execute twice.

**Passing C also does not prove checkpointing worked efficiently.** An idempotent writer can keep outputs accurate even if the reader re-read everything from the beginning; throughput and restart recovery cost would still suffer. Distinguish **correctness** from **recovery efficiency**.

## 2. The JobInstance Model and Two JobExecutions

Spring Batch uses `JobInstance` to represent a logical job defined by job name and **identifying `JobParameters`**. Each run/restart gets its own `JobExecution`; each Step executed within a run gets a `StepExecution` and associated context.

```mermaid
flowchart TD
    JI["JobInstance #41\nimportOrders + batchId=B2026-11"] --> JE1["JobExecution #1501\nFAILED"]
    JI --> JE2["JobExecution #1510\nCOMPLETED after restart"]
    JE1 --> S1["StepExecution #7001\nordersStep FAILED"]
    JE2 --> S2["StepExecution #7050\nordersStep COMPLETED"]
    S1 --> C1["StepExecutionContext\nfinal checkpoint of run 1"]
    S2 --> C2["StepExecutionContext\nrestored and updated state"]
    C1 -. "Restored by framework per restart contract" .-> C2
```

ID numbers are illustrative examples, not sequences mandated by Spring Batch.

| Attribute | Before Failure | After Restart of Same `JobInstance` | Used to Verify |
| --- | --- | --- | --- |
| `JobInstanceId` | 41 | **41** | Same logical job |
| `JobExecutionId` | 1501 | **1510** | Two distinct execution attempts |
| `StepExecutionId` of re-run Step | 7001 | **7050** | Step metadata for the new attempt |
| `StepName` | `ordersStep` | `ordersStep` | Stable logical name |
| Identifying `JobParameters` | `batchId=B2026-11` | **Unchanged** | No accidental new `JobInstance` |
| Business checkpoint | `resumeAfterId=20000` | Restored by reader and then incremented | Didn't start at the wrong point |
| Input snapshot | `B2026-11-v3` | **Same snapshot** | Checkpoint not applied to a new source |

**Note on completed Steps:** on restart, a `COMPLETED` Step is normally **skipped**, unless configured to re-run via `allowStartIfComplete(true)`. Therefore, **not every prior Step must have a new `StepExecution`** in a restarted `JobExecution`. Compare `StepExecution` pairs only for Steps that actually re-executed.

### JobExecutionContext Has Its Own Lifecycle Too

The restarted run's `JobExecutionContext` may hold shared state restored by the repository, while `StepExecutionContext` supports Step checkpoints. **Never see a `position` key in `JobExecutionContext` and assume the Step's reader is using it.** Built-in readers generally persist state in **`StepExecutionContext`**; verify the right context level and instance.

## 3. Crucial Point: When You Capture the Context Matters

Values inside a `StepExecutionContext` differ across points in time:

```mermaid
sequenceDiagram
    participant P as JobExplorer / Operator
    participant S as Restarted Step
    participant R as ItemStreamReader
    participant JR as JobRepository
    participant DB as Output DB
    P->>JR: Read persisted checkpoint from prior FAILED run
    JR-->>P: resumeAfterId=20000
    P->>S: Restart same JobInstance
    S->>R: open(context)
    Note over R: Record STARTING position from context
    R-->>S: First item after checkpoint
    loop Post-restart chunks
        S->>DB: read / process / write / commit
        S->>R: update(context)
        S->>JR: Update checkpoint per lifecycle
    end
    S-->>P: New JobExecution COMPLETED
    P->>JR: Read final context
    JR-->>P: resumeAfterId has advanced
```

If before restart the context held `resumeAfterId=20000`, and after the job finishes it holds `resumeAfterId=100000`, **that can be completely valid**. Never assert those two values equal when comparing **the ends of two `JobExecution`s**.

To prove the reader **received the right starting checkpoint**, capture it inside `ItemStream.open(...)` or right before the first `read()` in the new Step. Verify final state and business outputs separately.

### Three Milestones to Record

1. **Persisted-before-restart:** context of the prior `StepExecution` after transactions/metadata settled.
2. **Restored-at-open:** keys the reader actually received inside `open(context)` in the new `StepExecution`.
3. **Persisted-after-restart:** final context and Step status after the restart completes or fails.

These are three distinct pieces of evidence; never lump them into a single timestamp-less `context={}` log line.

## 4. Checkpoints Must Represent Commit Boundaries

Suppose chunk size is 100 and the reader processes IDs 1–1,000:

| Event | Reader Saw Up To | Committed Data | Valid Restart Checkpoint in Sequential Model |
| --- | ---: | --- | --- |
| Start | 0 | None | 0 |
| Commit chunk 1 | 100 | 1–100 | 100 |
| Commit chunk 2 | 200 | 1–200 | 200 |
| Read chunk 3, writer fails at item 270 | 300 (possibly) | Chunk 3 rolls back | **200** |
| Restart | Open reader from persisted context | Process remainder | Start after 200 |

This table assumes **a reader with accurate position recovery, immutable inputs, sequential Step execution, and properly configured transactions**. Some readers track offsets, last processed counts, or seek keys with their own semantics; inspect the exact contract rather than substituting `readCount` for reader position.

**`ItemStream.update(...)` does not mean the DB committed.** The framework invokes update to put state into context at an appropriate commit point, while metadata durability depends on `JobRepository` and transactions. In-RAM state can run ahead of persisted state when failures hit.

When `JobRepository` and the output writer participate in **two separate local transactions**, output can commit before the checkpoint persists. On restart, already-written outputs may be re-read; idempotent writers and reconciliation remain mandatory.

## 5. Before Restart: Capture the Minimal Identity Set

For accurate verification, record:

- Job name, `JobInstanceId`, and **identifying `JobParameters`** (non-secret fields only).
- Pre-restart `JobExecutionId`, `BatchStatus`, and `ExitStatus`.
- Step name, `StepExecutionId`, status, and key counts.
- Persisted `StepExecutionContext` of the failed Step: **approved checkpoint keys** only.
- `snapshotId`, manifest version/checksum, and range/bucket plan.
- Committed output DB state by business key, if measuring replay scope.
- Application version, reader name, serializer, and relevant `JobRepository` schema.

**Never dump raw contexts if they might contain credentials or sensitive information.** Select only classified-safe keys for structured logs or test assertions; `JobParameters` can also hold sensitive fields.

### Controlled Capture Template

```text
event=batch_checkpoint_before_restart
jobName=importOrders
jobInstanceId=41
jobExecutionId=1501
stepName=ordersStep
stepExecutionId=7001
batchStatus=FAILED
snapshotId=B2026-11-v3
checkpointSchemaVersion=1
resumeAfterId=20000
outputCommittedKeys=20000
secretValues=<NOT_LOGGED>
```

`outputCommittedKeys` comes from a business query, **not from Spring Batch auto-verifying context**. If the Step filters/skips or one input fans out to multiple outputs, adapt the reconciliation accordingly.

## 6. Reading Old JobExecution Metadata with JobExplorer

`JobExplorer` provides a **read-only** API to query `JobInstance`/`JobExecution`/`StepExecution` records persisted by `JobRepository`. Its advantage is avoiding manual deserialization of `SHORT_CONTEXT`/`SERIALIZED_CONTEXT` via SQL.

Java Spring Batch 5.x example:

```java
import java.util.Comparator;

import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.explore.JobExplorer;
import org.springframework.batch.item.ExecutionContext;

public final class PersistedCheckpointInspector {
    private final JobExplorer explorer;

    public PersistedCheckpointInspector(JobExplorer explorer) {
        this.explorer = explorer;
    }

    public void inspect(long jobExecutionId, String stepName) {
        JobExecution jobExecution =
                explorer.getJobExecution(jobExecutionId);
        if (jobExecution == null) {
            throw new IllegalArgumentException(
                    "Unknown JobExecutionId");
        }

        StepExecution step = jobExecution.getStepExecutions()
                .stream()
                .filter(s -> s.getStepName().equals(stepName))
                .max(Comparator.comparing(StepExecution::getId))
                .orElseThrow(() -> new IllegalStateException(
                        "Step was not executed in this JobExecution"));

        ExecutionContext ctx = step.getExecutionContext();

        // Read only approved application keys; never log the entire context.
        if (!ctx.containsKey("orders.reader.resumeAfterId")
                || !ctx.containsKey("orders.reader.snapshotId")) {
            throw new IllegalStateException(
                    "Missing expected checkpoint keys");
        }

        long resumeAfterId =
                ctx.getLong("orders.reader.resumeAfterId");
        String snapshotId =
                ctx.getString("orders.reader.snapshotId");

        if (resumeAfterId < 0
                || snapshotId == null || snapshotId.isBlank()) {
            throw new IllegalStateException(
                    "Invalid persisted checkpoint");
        }

        System.out.printf(
            "jobExecutionId=%d stepExecutionId=%d "
            + "step=%s status=%s resumeAfterId=%d snapshotId=%s%n",
            jobExecution.getId(), step.getId(),
            step.getStepName(), step.getStatus(),
            resumeAfterId, snapshotId);
    }
}
```

**Limitations of this example:**

- Keys `orders.reader.resumeAfterId` and `orders.reader.snapshotId` are a **custom contract**, not default keys for every Spring Batch reader.
- `getLong/getString` must match the persisted types; if serializers or schemas changed, validate or migrate.
- `System.out` illustrates printing **non-secret** fields; production should use structured loggers and ACLs.
- If a Step already reached `COMPLETED` and was skipped on restart, searching for its `StepExecution` in the new `JobExecution` will find nothing. Never fabricate fake `StepExecution`s to “make checks match”.
- Re-query with `JobExplorer` after metadata transactions settle; never treat a stale in-RAM `StepExecution` object as the latest DB snapshot.

`JobExplorer` is not for mutating statuses or clearing contexts; metadata changes must follow Spring Batch APIs/lifecycles, never mutating objects returned by the explorer.

## 7. Inspecting Context Right Inside ItemStream.open

Querying `JobExplorer` after restart completes reveals only the **final** checkpoint. To verify where the reader resumed from, add a probe inside `ItemStream.open(...)` in test or diagnostic environments.

The decorator below **logs no passwords, alters no checkpoints, and alters no payloads**:

```java
import java.util.Objects;
import java.util.function.LongConsumer;

import org.springframework.batch.item.ExecutionContext;
import org.springframework.batch.item.ItemStreamReader;

public final class CheckpointProbeReader<T>
        implements ItemStreamReader<T> {

    private final ItemStreamReader<T> delegate;
    private final LongConsumer onRestoredPosition;
    private final String key;

    public CheckpointProbeReader(
            ItemStreamReader<T> delegate,
            String checkpointKey,
            LongConsumer onRestoredPosition) {

        this.delegate = Objects.requireNonNull(delegate);
        this.key = Objects.requireNonNull(checkpointKey);
        this.onRestoredPosition =
                Objects.requireNonNull(onRestoredPosition);
    }

    @Override
    public void open(ExecutionContext context) {
        if (context.containsKey(key)) {
            onRestoredPosition.accept(context.getLong(key));
        } else {
            // Treat a missing key as a fresh start only if the contract confirms it.
            onRestoredPosition.accept(-1L);
        }
        delegate.open(context);
    }

    @Override
    public T read() throws Exception {
        return delegate.read();
    }

    @Override
    public void update(ExecutionContext context) {
        delegate.update(context);
    }

    @Override
    public void close() {
        delegate.close();
    }
}
```

**Explanation:**

1. The probe observes the context **before `delegate.open(...)` restores and mutates internal state**.
2. `-1L` is a **diagnostic-record sentinel**, never a checkpoint to persist into the DB.
3. It reflects only the configured key; when built-in readers use internal keys (scoped by `name`), verify the exact contract first.
4. Never invoke `delegate.open` twice or call `context.put` just for logging; that can corrupt the lifecycle.
5. If the reader is wrapped in multiple layers (composites/decorators/proxies), ensure `ItemStream` is properly registered with the Step so `open/update/close` run.
6. Record probe results keyed by `StepExecutionId` rather than overwriting a mutable singleton field across concurrent partitions or threads.

To inspect **the very first item returned after open**, add a probe in `read()`, distinguishing *just-read items* from *committed items*. Log only an approved business key, never raw objects or PII.

### A Note on Built-In Spring Batch Readers

`FlatFileItemReader` or `JdbcPagingItemReader` store state under keys and formats **different from `resumeAfterId`**. Never blindly slap the probe above onto those readers and declare a missing key to be a failure. Verify `ItemStream.open` receives the framework-persisted context via tests, or wrap with an application-owned checkpoint adapter.

## 8. Validation Must Check Types, Semantics, and Snapshots

Knowing a key exists in context is not enough. Verify:

- **Schema version:** does the new reader understand the legacy state schema?
- **Data type:** `Long` vs. `Integer`/`String`? Can `getLong` read it cleanly?
- **Semantics:** is `resumeAfterId` the last committed ID or the first unread ID?
- **Boundary:** does the query use `id > checkpoint` or `id >= checkpoint`? Any off-by-one bug?
- **Snapshot:** did the input source keep the exact version and sort order from the prior run?
- **Range:** does the key fall within the assigned partition without exceeding `endId`?
- **Transaction:** does the checkpoint reflect committed outputs?
- **Identity:** does the context belong to the exact `StepExecution`, `JobInstance`, and partition name?

### Validator Example for an Ascending-ID Reader

```java
import org.springframework.batch.item.ExecutionContext;

public final class CheckpointContractValidator {
    private static final String VERSION =
            "orders.checkpoint.schemaVersion";
    private static final String AFTER =
            "orders.reader.resumeAfterId";
    private static final String SNAPSHOT =
            "orders.reader.snapshotId";

    public long verify(
            ExecutionContext ctx,
            String expectedSnapshot,
            long lowerInclusive,
            long upperExclusive) {

        if (ctx == null
                || expectedSnapshot == null
                || expectedSnapshot.isBlank()
                || lowerInclusive >= upperExclusive) {
            throw new IllegalArgumentException(
                    "Invalid expected checkpoint contract");
        }

        if (!ctx.containsKey(VERSION)
                || !ctx.containsKey(AFTER)
                || !ctx.containsKey(SNAPSHOT)) {
            throw new IllegalStateException(
                    "Missing required checkpoint fields");
        }

        if (ctx.getInt(VERSION) != 1) {
            throw new IllegalStateException(
                    "Unsupported checkpoint version");
        }

        if (!expectedSnapshot.equals(ctx.getString(SNAPSHOT))) {
            throw new IllegalStateException(
                    "Input snapshot changed since previous execution");
        }

        long lastCommittedId = ctx.getLong(AFTER);

        // Here lowerInclusive-1 is the initial sentinel
        // and valid IDs are positive. Adjust if the domain allows IDs <= 0.
        if (lowerInclusive <= 0
                || lastCommittedId < lowerInclusive - 1
                || lastCommittedId >= upperExclusive) {
            throw new IllegalStateException(
                    "Checkpoint outside assigned partition");
        }

        return lastCommittedId;
    }
}
```

This example uses a **half-open range** `[lowerInclusive, upperExclusive)` and **“last completed ID” semantics**; the reader resumes with `WHERE id > :lastCommittedId AND id < :upperExclusive`. Even with ID gaps, seeking with `id > lastCommittedId` remains accurate as long as ordering is stable. However, if multiple items can share an ID, use a composite sort key and store tie-breakers in context.

**Never run this validator on an empty `StepExecutionContext` of a brand-new Job** without an explicit initialization branch. A context missing keys could mean “fresh job”, yet it could also mean “reader was renamed” or “serializer dropped state”. Distinguish these via `JobInstance`/`StepExecution` metadata and schema contracts rather than defaulting silently to starting from zero.

## 9. Did the Restart Actually Create a New JobExecution?

A true restart re-runs **the same `JobInstance`** after `FAILED` or `STOPPED`, creating a new `JobExecution`. Simply changing `run.id` and launching with different `JobParameters` creates a **brand-new `JobInstance`**, not a recovery of the old context.

### Assertion Template for Two JobExecutions

```java
import static org.junit.jupiter.api.Assertions.*;

import org.springframework.batch.core.JobExecution;

public final class RestartIdentityAssertions {
    public static void verifySameJobInstance(
            JobExecution first,
            JobExecution restarted) {

        assertNotNull(first.getJobInstance());
        assertNotNull(restarted.getJobInstance());

        assertEquals(
                first.getJobInstance().getInstanceId(),
                restarted.getJobInstance().getInstanceId(),
                "Restart must preserve JobInstance");

        assertNotEquals(
                first.getId(),
                restarted.getId(),
                "Restart requires a separate JobExecution");

        assertEquals(
                first.getJobInstance().getJobName(),
                restarted.getJobInstance().getJobName());
    }
}
```

This snippet uses JUnit assertions in a test helper; it is not a production validation utility. Nor does it prove `StepExecutionContext` restored accurately—that requires separate assertions.

### Avoid Overlapping Runs While an Old JobExecution Is Still STARTED

If the prior execution remains `STARTED` due to an unhandled state or a still-running worker, launching another run over the same data causes overlapping writes. Restart only through supported Spring Batch APIs and runbooks after resolving the stale execution's status, in-flight broker requests, and pending side effects.

## 10. Comparing Old and New StepExecutions Properly

For a Step that genuinely re-executed, compare:

| Field | Before Failure | After Restart | Meaning |
| --- | --- | --- | --- |
| `StepName` | `ordersStep` | Identical name | Framework matched the same logical Step |
| `StepExecutionId` | Old ID | **New ID** | This is a new execution attempt |
| `BatchStatus` | `FAILED`/`STOPPED` | `COMPLETED` or actual outcome | Execution outcome |
| `ExitStatus` | Error code | New code | Diagnostic hint, not DB proof |
| Context at `open` | Old persisted checkpoint | **Must match old checkpoint** | Reader started in the right place |
| Final context | Old position | New position after commits | Actual progress |
| `readCount`, `writeCount` | Old execution counts | New execution counts | Reference only; never replaces reconciliation |
| Partition range/snapshot | Locked slice & snapshot | **Unchanged** | Prevents gaps or overlaps |

`readCount` and `writeCount` are Batch-managed counters; initialization and accumulation rules across restarts and fault-tolerant processing depend on the lifecycle. **Never subtract counts across two executions as sole proof** that exactly 100 additional items were processed. Verify committed business key sets and outputs.

### When Old Step Was COMPLETED and No New StepExecution Exists

This is normal behavior: the restart skipped an already-completed Step. The proper evidence is:

- The prior Step recorded `COMPLETED` in the repository.
- The job's restart policy permits skipping it.
- The Step's output data still exists and is valid.
- There is no expectation that `ItemStream.open` ran a second time for that Step.

If the Step enables `allowStartIfComplete(true)`, pay special attention to writer idempotency and full Step re-execution, because “previously `COMPLETED`” no longer shields outputs from duplicate runs.

## 11. Inspecting Context Directly in JobRepository

With a JDBC `JobRepository`, use **read-only** queries to inspect executions and their statuses:

```sql
SELECT
    je.JOB_INSTANCE_ID,
    je.JOB_EXECUTION_ID,
    je.STATUS AS JOB_STATUS,
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS AS STEP_STATUS,
    se.READ_COUNT,
    se.WRITE_COUNT,
    se.COMMIT_COUNT,
    se.ROLLBACK_COUNT
FROM BATCH_JOB_EXECUTION je
JOIN BATCH_STEP_EXECUTION se
  ON se.JOB_EXECUTION_ID = je.JOB_EXECUTION_ID
WHERE je.JOB_INSTANCE_ID = :jobInstanceId
ORDER BY je.JOB_EXECUTION_ID, se.STEP_EXECUTION_ID;
```

Typical context tables:

```sql
-- Shows only whether context rows exist and the size of the short representation.
-- Do not SELECT raw serialized state into general logs.
SELECT
    se.STEP_EXECUTION_ID,
    se.JOB_EXECUTION_ID,
    se.STEP_NAME,
    LENGTH(ctx.SHORT_CONTEXT) AS short_context_length
FROM BATCH_STEP_EXECUTION se
JOIN BATCH_STEP_EXECUTION_CONTEXT ctx
  ON ctx.STEP_EXECUTION_ID = se.STEP_EXECUTION_ID
WHERE se.JOB_EXECUTION_ID IN (
    :previousJobExecutionId,
    :restartedJobExecutionId
)
ORDER BY se.JOB_EXECUTION_ID, se.STEP_EXECUTION_ID;
```

**Limitations:**

- Table names, prefixes, column types, and string-length functions vary by schema and database vendor.
- `SHORT_CONTEXT` does not necessarily hold the entire context; longer state may live in `SERIALIZED_CONTEXT`.
- Never attempt ad-hoc parsing of Base64/JSON assumptions if the repository uses another serializer; `JobExplorer` or dedicated tooling is safer.
- Avoid `SELECT *` and pasting `SERIALIZED_CONTEXT` into logs or issue trackers as it may contain sensitive details.
- **Never manually `UPDATE BATCH_STEP_EXECUTION_CONTEXT`** to “adjust positions” without a tested migration plan; doing so can corrupt serialization and break restarts.

### If a Step's Context Is Missing

Possible causes: the Step never started, the Step was skipped, `ItemStream` wasn't registered, `saveState(false)`, key name changed, metadata never committed, queried wrong `JobExecution`/`StepExecution`, or `JobRepository` points to a different datasource. **Never jump to concluding the framework lost your checkpoint.**

## 12. Verifying the ItemStream Lifecycle

Stateful Spring Batch Readers/Writers should implement `ItemStream`:

```java
void open(ExecutionContext executionContext);
void update(ExecutionContext executionContext);
void close();
```

`open` restores state from the framework-supplied context; `update` writes checkpoint state into context at proper lifecycle points; `close` releases resources. If a custom reader implements only `ItemReader` without `ItemStream`, the framework has no way to know its `currentIndex` field needs persisting.

### Practical Verification Checklist

1. Does the reader implement `ItemStreamReader<T>` or wrap it preserving that contract?
2. Does the Step builder receive the real reader bean, or did a proxy/decorator strip the `ItemStream` interface?
3. If the reader/writer is a delegate inside a composite, is it registered via `.stream(...)` when needed?
4. Is `open(context)` invoked **before the first `read()`**?
5. Is `update(context)` invoked at checkpoints, and are keys properly namespaced?
6. Is `saveState(true)` configured if a built-in reader needs progress saving?
7. Did the reader name in `name("...")` change between runs?
8. Does `close()` release resources cleanly without overwriting checkpoints erroneously?

### Classic Error When Renaming a Reader

```text
First run:
  JdbcPagingItemReader.name = "ordersReader"
  Context keys created by reader use namespace ordersReader

After restart:
  JdbcPagingItemReader.name = "ordersPagingReader"
  New reader finds no state under the old namespace

Outcome:
  May re-read from the beginning or fail depending on contract/config
```

Keeping the same reader name **is not enough** if you simultaneously change the paging/cursor algorithm, query, sort order, or checkpoint semantics. During upgrades, test compatibility between legacy serialized contexts and the new reader's `open`.

## 13. Example Reader with ID Ranges and Immutable Snapshot

Using business IDs with a unique sort key, a fixed snapshot, and half-open partition intervals makes reconciliation straightforward.

```java
import java.util.Map;
import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcPagingItemReader;
import org.springframework.batch.item.database.Order;
import org.springframework.batch.item.database.builder.JdbcPagingItemReaderBuilder;
import org.springframework.batch.item.database.support.PostgresPagingQueryProvider;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean
@StepScope
public JdbcPagingItemReader<OrderRow> ordersReader(
        DataSource dataSource,
        @Value("#{jobParameters['batchId']}") String batchId,
        @Value("#{stepExecutionContext['range.startId']}") Long startId,
        @Value("#{stepExecutionContext['range.endId']}") Long endId) {

    if (batchId == null || batchId.isBlank()
            || startId == null || endId == null
            || startId >= endId) {
        throw new IllegalArgumentException("Invalid range/batch");
    }

    var query = new PostgresPagingQueryProvider();
    query.setSelectClause("SELECT id, amount");
    query.setFromClause("FROM staging_orders");
    query.setWhereClause(
            "WHERE batch_id = :batchId AND id >= :startId AND id < :endId");
    query.setSortKeys(Map.of("id", Order.ASCENDING));

    return new JdbcPagingItemReaderBuilder<OrderRow>()
            .name("ordersReader")
            .dataSource(dataSource)
            .queryProvider(query)
            .parameterValues(Map.of(
                    "batchId", batchId,
                    "startId", startId,
                    "endId", endId))
            .pageSize(100)
            .rowMapper((rs, rowNum) -> new OrderRow(
                    rs.getLong("id"), rs.getBigDecimal("amount")))
            .saveState(true)
            .build();
}
```

`OrderRow` is an application-defined DTO/record. This snippet assumes `batchId` pins an immutable dataset and `id` provides a unique sort key within it. If the staging table holds multiple versions per batch, filter by the true `snapshotId`; if inputs mutate before restart, even an accurate row-count checkpoint can point to the wrong records.

**Note:** `JdbcPagingItemReader` uses the framework's internal state mechanism; **do not blindly assume it writes the `orders.reader.resumeAfterId` key from our validator example**. For built-in readers, check their state contract or use a probe that inspects restored positions per the running implementation and version.

### Distinguishing Chunk Size from Page Size

`chunk(100)` determines how many items participate in a Step chunk transaction. `pageSize(100)` determines how many SQL rows are fetched per page. The two numbers can match, yet **do not have to**, and page size does not mean “checkpoint every page”. Checkpointing follows `ItemStream.update` and the transaction lifecycle.

## 14. Source Snapshots Make Checkpoints Meaningful

Suppose context stores `rowIndex=1000` on a CSV file. If 10 lines are prepended to the file before restart, `rowIndex=1000` points to **different records**. Likewise, SQL paging on a non-unique `ORDER BY` or a mutating source can skip or duplicate items.

| Source | Commonly Saved State | What to Verify Before Restart |
| --- | --- | --- |
| CSV | Line number/offset, reader state | File path, checksum/version, encoding, parser |
| JDBC cursor | Logical cursor position in results | Query, input snapshot, ordering |
| JDBC paging | Implementation-specific offset/page/sort key | Unique sort key, predicate, immutable dataset |
| Object storage | URI and stream position | Object version/ETag/checksum, retention |
| Work table | Work key/status/lease | Claim/dedupe transaction and item status |
| Partition hash | `bucketId`/`bucketCount`/`hashVersion` | Same data-splitting rules within `JobInstance` |

A context entry `resumeAfterId=20000` is trustworthy only when you know **which item `20000` identifies, in which snapshot, under which comparison rules**.

When inputs cannot remain immutable, design at the business level: reproducible watermarks, durable work tables, business-key deduplication, or reconciliation. **Never treat restarts as trivial when SQL queries a continuously mutating dataset.**

## 15. Commit Timing and JobRepository Can Create Skew

`JobRepository` stores metadata, while the writer may write target data to another resource. Two cases exist:

### Same Database Transaction

If writer and metadata genuinely participate in one transaction managed by an aligned transaction manager, outputs and checkpoints commit/roll back consistently at chunk boundaries.

### Separate Resources / Transactions

```mermaid
flowchart TD
    C["Chunk #201"] --> W["Writer commits data to DB-B"]
    C --> M["JobRepository saves ExecutionContext in DB-A"]
    W --> B["DB-B commit succeeds"]
    M --> A["DB-A commit has not succeeded"]
    B --> R["Process crash"]
    A --> R
    R --> RESTART["Restart from old checkpoint\nand possibly re-read written items"]
    RESTART --> D["Idempotent writer + reconciliation"]
```

No standard local JDBC transaction spans both DB-A and DB-B. Network failures right at commit boundaries also leave uncertain states. Thus:

- If output commits yet the checkpoint fails to persist, items can be **reprocessed**.
- If a custom design persists checkpoints before output is durable, items can be **skipped**.
- An idempotent writer prevents duplicate data side effects, yet you must still verify actual values, not just row counts.
- External HTTP/email/event calls never roll back with JDBC chunks; use idempotency keys, outboxes, or sagas per domain needs.

**Inspecting context after restart must pair with reconciling committed data** to catch these failure windows.

## 16. Multi-Threaded Step: One Pointer Cannot Represent Every Chunk

Within a single `StepExecution` running multiple chunk threads, threads can share a stateful reader and `StepExecutionContext`. Even if `ExecutionContext` serializes exact bytes, **commit order can diverge from read order**.

```text
Worker A reads items 1..100, processes slowly, not yet committed.
Worker B reads items 101..200, processes fast, and commits.
Single-pointer checkpoint saves 200.
Worker A rolls back; JVM crashes.
Restart from 201 -> items 1..100 may be skipped.
```

This is the classic counterexample. `synchronized read()` protects item retrieval, yet does not force two chunks to **commit in read order**. `@StepScope` binds to `StepExecution`, not per thread.

### When Verifying Multi-Threaded Step Restarts

1. Log **chunk identity/correlation** by thread and `StepExecutionId` for diagnostics without logging sensitive raw items.
2. Inject one slow chunk and one fast chunk to force **out-of-order commits**.
3. Kill the process after the later chunk commits while the earlier chunk remains uncommitted.
4. Restart the same `JobInstance`.
5. Reconcile **item key sets**, not merely `position` or counts.
6. If a cursor checkpoint cannot be proven safe, switch to range/hash partitioning or a work table instead of scaling a shared stateful reader.

**Setting `saveState(false)`** can fit certain reread/idempotent architectures, yet it **eliminates positional reader checkpointing** and does not solve restarts on its own.

## 17. Partitioning: Reconciling Each StepExecutionContext Individually

With `PartitionStep`, the manager creates contexts holding `startId/endId/bucketId` for workers. Each worker is typically a separate `StepExecution` with its own reader/writer and checkpoint.

```mermaid
flowchart TB
    M["Manager PartitionStep"] --> P["Partitioner"]
    P --> A["workerStep:range-000\n[1,2501)"]
    P --> B["workerStep:range-001\n[2501,5001)"]
    P --> C["workerStep:range-002\n[5001,7501)"]
    A --> A1["Context A\nreader state"]
    B --> B1["Context B\nreader state"]
    C --> C1["Context C\nreader state"]
    A1 --> JR[("JobRepository")]
    B1 --> JR
    C1 --> JR
```

On restart, do not just check whether the manager Step reached `COMPLETED` or `FAILED`; inspect every worker partition:

| Partition | First Run | After Restart | Must Verify |
| --- | --- | --- | --- |
| `range-000` | `COMPLETED` | May be skipped | Slice 000 output accurate; not re-written |
| `range-001` | `FAILED` | `COMPLETED` after rerun | Old context/range preserved; checkpoint accurate |
| `range-002` | `COMPLETED` | May be skipped | Not reassigned to another slice |
| `range-003` | Incomplete/absent previously | Depends on plan | Never creates overlapping ranges |

**Partition names must stay bound to the exact same logical data subset.** Never change hash functions, `bucketCount`, or partition-name → ID-range mappings when restarting the same `JobInstance`. Keeping a name while shifting its data range tricks the framework into skipping an old `COMPLETED` partition while leaving newly assigned data unprocessed.

### Reconciling Range and Checkpoint

For a worker context:

```text
stepName = workerStep:range-001
range.startId = 2501
range.endId = 5001
input.snapshotId = B2026-11-v3
reader checkpoint = <per reader contract>
```

Verify the range holds identical bounds **before and after restart**, the reader checkpoint falls inside the valid range, and outputs for that range neither miss records nor overlap adjacent partitions.

Never merge all worker contexts into one shared mutable `JobExecutionContext` under identical keys; that destroys state isolation and makes restart verification nearly impossible.

## 18. Remote Partitioning: Context Reader Need Not Be the Manager

In **remote partitioning**, workers run **worker `StepExecution`s** in separate JVMs. Workers may access `JobRepository` directly and deserialize the `StepExecutionContext` created/persisted on the manager side.

```mermaid
sequenceDiagram
    participant M as Manager PartitionStep
    participant Q as Broker
    participant W as Remote worker
    participant JR as JobRepository
    M->>JR: Create worker StepExecution/context
    M->>Q: StepExecutionRequest
    Q->>W: Deliver request
    W->>JR: Load StepExecution/context
    JR-->>W: Context + range/checkpoint
    W->>W: ItemStream.open(context)
    W->>JR: Update checkpoint across chunks
    W->>Q: Response/result
    Q->>M: Collect results
```

When remote workers restart, verify additionally:

- Workers point to **the same `JobRepository`/schema and compatible serializer** as the manager, not a separate local repository.
- `StepExecutionId` in requests/payloads maps to the right existing worker `StepExecution`; headers are purely auxiliary metadata.
- Workers have access permissions to the input snapshot from their hosts/namespaces.
- Job/Step/partition names, ranges, and states match cleanly.
- If an old message is redelivered, it never spawns conflicting parallel runs on the same `StepExecution` or duplicate outputs; enforce broker/lease/worker idempotency policies.
- A worker unable to deserialize a custom class from context must fail loudly, never invent an empty context and read from scratch.

**Never use host addresses or thread names as partition identity.** A fresh worker may resume the same work slice on a completely different JVM.

## 19. Remote Chunking: Reader Checkpoint Lives on the Manager

In **remote chunking**, the manager normally owns the `ItemReader` and sends item-carrying `ChunkRequest`s over a broker. Workers receive requests, execute processor/writer, and send `ChunkResponse`s; chunk handlers **do not inherently own a reader `StepExecutionContext`** like remote partitioning.

Therefore, when a remote chunking job restarts:

1. Inspect **manager `StepExecutionContext`** to see how far the reader checkpointed.
2. Inspect request/reply correlation and in-flight or redelivered chunks.
3. Inspect the worker output DB: requests may have committed before the manager received replies.
4. Never use `JobExecutionId`, `request.sequence`, or broker delivery tags as unique deduplication keys across restarts.
5. Rely on stable business keys, unique constraints/idempotent writers, and reconciliation.
6. Never expect secrets/credentials in contexts or messages to re-establish worker connections.

```mermaid
flowchart LR
    M["Manager reader +\nStepExecutionContext"] --> MQ[("Request broker")]
    MQ --> W["Worker ChunkHandler"]
    W --> DB[("Worker output DB")]
    W --> R[("Reply broker")]
    R --> M
    M --> JR[("JobRepository\nmanager checkpoint")]
```

**A reply timeout does not prove the worker failed to commit.** If the manager re-reads items after restart, that fits at-least-once delivery; final data must still remain idempotent.

## 20. Reader Recovers Accurately, Yet Writer May Reprocess Items

A checkpoint may load accurately in the new Step, yet if metadata and output span separate resources or brokers redeliver messages, already-written items can reappear.

Example output table:

```sql
CREATE TABLE processed_orders (
    batch_id varchar(80) NOT NULL,
    order_id bigint NOT NULL,
    normalized_amount numeric(18,2) NOT NULL,
    PRIMARY KEY (batch_id, order_id)
);
```

An idempotent **current-state** writer, assuming identical inputs always yield identical values:

```sql
INSERT INTO processed_orders
    (batch_id, order_id, normalized_amount)
VALUES (:batchId, :orderId, :amount)
ON CONFLICT (batch_id, order_id)
DO UPDATE SET normalized_amount = EXCLUDED.normalized_amount;
```

**Caution:** this is not a universal solution for append-only ledgers or additive balance updates; cumulative operations require operation IDs and deduplication. With the upsert above, two different input versions can overwrite each other; enforce snapshot/rule versioning and ordering controls.

Never run `COUNT(*)` alone and declare correctness. Verify **business key sets**, amounts/checksums, and external side effects.

## 21. SQL Reconciliation of Input and Output After Restart

Suppose every input in `staging_orders` must produce exactly one row in `processed_orders` for the same `batchId`:

```sql
-- Check for missing items after restart.
SELECT s.id
FROM staging_orders s
LEFT JOIN processed_orders p
  ON p.batch_id = s.batch_id
 AND p.order_id = s.id
WHERE s.batch_id = :batchId
  AND p.order_id IS NULL;

-- Check for outputs absent from the input snapshot.
SELECT p.order_id
FROM processed_orders p
LEFT JOIN staging_orders s
  ON s.batch_id = p.batch_id
 AND s.id = p.order_id
WHERE p.batch_id = :batchId
  AND s.id IS NULL;

-- Total count and committed business value.
SELECT COUNT(*) AS output_count,
       SUM(normalized_amount) AS output_sum
FROM processed_orders
WHERE batch_id = :batchId;
```

### When Must These Checks Be Extended?

- Processor **filters**: some valid inputs produce no output.
- Job **skips**: some items are omitted by policy and require auditing.
- One input produces multiple outputs: assert exact cardinality relationships rather than `1:1`.
- Append-only writer: verify operation IDs and event counts/dedup, not merely a current-state primary key.
- Multiple snapshots/versions in input: add explicit snapshot predicates.
- Downstream HTTP/email/event outputs: verify side effects in target systems or outboxes.
- Partitioning: reconcile both **globally** and **per range/bucket** to detect overlaps or skew.

A reconciliation query targeting **the exact input snapshot** matters far more than querying a live source table that may have changed since the first run.

## 22. Testing Inputs and Outputs Across Failure and Restart

An integration scenario should intentionally break the third chunk:

```text
Immutable input: orderId 1..1000
Chunk size:      100
Reader:          stateful + ItemStream + saveState(true)
Writer:          transactional DB writer, business key (batchId, orderId)

First run:
  chunk 1 commits -> outputs 1..100
  chunk 2 commits -> outputs 101..200
  chunk 3 reads 201..300, writer throws error
  Step FAILED

Capture via JobExplorer:
  JobInstanceId, JobExecutionId, StepExecutionId
  persisted context after FAILED (per reader keys)

Second run:
  Restart SAME JobInstance / identifying JobParameters
  Capture context at ItemStream.open
  Verify snapshot / source / reader name
  Run to COMPLETED
  Re-read metadata via JobExplorer
  Query output: all 1000 keys present, exact values, zero duplicate effects
```

**Key measurement note:** if a reader tracks `nextIndex`, the post-run-1 context under a sequential, properly transacted model normally reflects committed chunk 2. If a reader uses another state model, never assert the exact number `200` without verifying its schema and semantics first.

### Testing Restarts with JobLauncher

The template below shows how to keep **identifying `JobParameters`** unchanged. Beans `importOrdersJob` and `FailureSwitch` are application/test components defined separately; this is an integration test skeleton, not a standalone project.

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.batch.core.BatchStatus;
import org.springframework.batch.core.Job;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.JobParameters;
import org.springframework.batch.core.JobParametersBuilder;
import org.springframework.batch.core.launch.JobLauncher;

class OrdersRestartIntegrationTest {
    @Autowired
    JobLauncher jobLauncher;

    @Autowired
    Job importOrdersJob;

    @Autowired
    FailureSwitch failureSwitch;

    @Autowired
    OutputReconciler outputReconciler;

    @Test
    void restartSameInstanceAndReconcile() throws Exception {
        JobParameters params = new JobParametersBuilder()
                .addString("batchId", "B2026-11", true)
                .toJobParameters();

        failureSwitch.failOnceDuringThirdChunk();

        // Assumes the test uses a synchronous JobLauncher.
        JobExecution first =
                jobLauncher.run(importOrdersJob, params);
        assertEquals(BatchStatus.FAILED, first.getStatus());

        failureSwitch.disableFailures();
        JobExecution restarted =
                jobLauncher.run(importOrdersJob, params);

        assertEquals(BatchStatus.COMPLETED,
                restarted.getStatus());
        assertEquals(
                first.getJobInstance().getInstanceId(),
                restarted.getJobInstance().getInstanceId());
        assertNotEquals(first.getId(), restarted.getId());

        // Verify key sets and values, not just BatchStatus.
        outputReconciler.assertCompleteAndIdempotent(
                "B2026-11");
    }
}
```

In a real setup, you need `@SpringBatchTest`/Spring test config, a dedicated JDBC `JobRepository`, reset fixture data, and job synchronization; `FailureSwitch`/`OutputReconciler` are custom test abstractions. If `JobLauncher` is asynchronous, **wait for execution completion via supported test utilities** before asserting—never infer status the moment `run` returns.

**Important:** the test above proves identity and overall outcome; to prove the context was actually used, add `CheckpointProbeReader` or record `ItemStream.open` alongside assertions on the persisted pre-failure checkpoint.

## 23. Unit Testing the Checkpoint Contract

Example testing a helper that validates contexts and snapshots:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.batch.item.ExecutionContext;

class CheckpointContractValidatorTest {
    private final CheckpointContractValidator validator =
            new CheckpointContractValidator();

    @Test
    void acceptsCheckpointInsideSameSnapshotAndRange() {
        var ctx = new ExecutionContext();
        ctx.putInt("orders.checkpoint.schemaVersion", 1);
        ctx.putLong("orders.reader.resumeAfterId", 2500L);
        ctx.putString("orders.reader.snapshotId", "B2026-11-v3");

        long restored = validator.verify(
                ctx, "B2026-11-v3", 2001L, 3001L);

        assertEquals(2500L, restored);
    }

    @Test
    void rejectsSnapshotMismatch() {
        var ctx = new ExecutionContext();
        ctx.putInt("orders.checkpoint.schemaVersion", 1);
        ctx.putLong("orders.reader.resumeAfterId", 2500L);
        ctx.putString("orders.reader.snapshotId", "B2026-11-v2");

        assertThrows(IllegalStateException.class,
                () -> validator.verify(
                        ctx, "B2026-11-v3", 2001L, 3001L));
    }

    @Test
    void rejectsCheckpointOutsidePartition() {
        var ctx = new ExecutionContext();
        ctx.putInt("orders.checkpoint.schemaVersion", 1);
        ctx.putLong("orders.reader.resumeAfterId", 3500L);
        ctx.putString("orders.reader.snapshotId", "B2026-11-v3");

        assertThrows(IllegalStateException.class,
                () -> validator.verify(
                        ctx, "B2026-11-v3", 2001L, 3001L));
    }

    @Test
    void rejectsMissingContextKeys() {
        var ctx = new ExecutionContext();
        assertThrows(IllegalStateException.class,
                () -> validator.verify(
                        ctx, "B2026-11-v3", 2001L, 3001L));
    }
}
```

This tests **in-RAM schema/semantics**, not persistence/restart. It will not catch an unregistered `ItemStream`, a broken `JobRepository` serializer, or output commits in another database. Run integration tests for those hazards.

## 24. Fault-Injection Matrix for Restart Verification

| Scenario | Injected Fault | What to Confirm |
| --- | --- | --- |
| Failure before first chunk | Reader/processor fails immediately | Context never marks undone work as finished |
| Writer fails mid-chunk | Throws after several DML statements | Proper resource rollback; checkpoint never passes committed work |
| JVM crash before commit | Kill mid-chunk | Restarts from durable metadata with zero skipped items |
| JVM crash right after commit | Kill right after commit | Context/output idempotent; uncertain state checked |
| Metadata DB timeout | Slow down/disconnect `JobRepository` | Never treats RAM state as persisted |
| Output DB differs from repo DB | Commit one side then crash | Safe replay and reconciliation |
| Reader renamed | Change `ordersReader` to a new name | Detects missing keys / compatibility issue |
| Source snapshot altered | Edit CSV/SQL source before restart | Fails fast or enforces version/replay policy |
| Deserialization error | Change serializer/class version | Never resets checkpoints automatically |
| Multi-threaded out-of-order commit | A uncommitted while B commits first | No items from A lost on restart |
| Partition mapping changed | Alter `hashVersion`/`bucketCount` | Never reuses stale `COMPLETED` status erroneously |
| Single partition worker fails | B fails while A/C complete | B restarts on exact range; A/C don't rerun outside policy |
| Remote partition request redelivered | Deliver duplicate worker message | Step identity, metadata, and idempotency hold |
| Remote chunk reply lost | Worker DB commits; manager times out | Manager checkpoint and worker output match after replay |
| Retry/skip | Inject transient/permanent errors | Counts and business outputs match policy |
| Worker restarts on another host | Kill worker A, boot worker B | State loads cleanly and new credentials/resources work |
| External event/API already sent | Crash after side effect | Outbox/idempotency prevents duplicate effects |
| `JobLauncher` alters identifying param | Add new `run.id` | Test catches this is a new `JobInstance`, not a restart |

**Never automatically declare “restart PASS” simply because the test created a new `JobExecution`.** Verify `StepExecutionContext` at `open`, commit boundaries, and business outputs.

## 25. Metrics to Monitor Restarts and Contexts

| Signal | Source | Meaning |
| --- | --- | --- |
| `BatchStatus` per `JobExecution` | `JobExplorer`/`JobRepository` | Overall success/failure |
| `StepExecutionId` and Step name | `JobRepository` | Correlate pre/post Steps accurately |
| `readCount/writeCount` | `StepExecution` | Framework progress; never replaces reconciliation |
| `commitCount/rollbackCount` | `StepExecution` | Transaction cadence and recurring errors |
| `readSkip/processSkip/writeSkipCount` | `StepExecution` | Audit skip policy enforcement |
| Context schema version | Allowlisted context key | Does reader understand legacy state? |
| Checkpoint age/gap | Context + input watermark | How much work is exposed to replay? |
| Context deserialize/open failures | Controlled logs | Serializer, class, or reader-name mismatches |
| `JobRepository` update latency | DB/DAO metrics | Checkpoint persistence bottleneck |
| Serialized context bytes | Diagnostics without payload leaks | Bloating state, slow restarts |
| Restarted first business key | Diagnostic test, redacted | Did the reader resume at the right spot? |
| Missing/extra business keys | SQL reconciliation | End-to-end correctness |
| Broker redeliveries/duplicate replies | Middleware metrics | Remote replay risk |

Avoid attaching `JobExecutionId`/`StepExecutionId`/individual item IDs as labels on every time-series metric due to high cardinality. Keep detailed IDs in access-controlled structured logs and traces; limit metric labels to job/step type, status, worker pool, or result class.

### Distinguishing Framework Metrics from Business Metrics

`readCount` may include filtered items; `writeCount` counts items handed to the writer per framework rules rather than proving external resources committed durably; retries can invoke callbacks twice. **Business reconciliation** is the independent source of truth.

## 26. Common Mistakes When Inspecting Context After Restart

| Mistake | Consequence | Proper Verification |
| --- | --- | --- |
| Comparing old context with final post-restart context and expecting equality | False failure after job makes progress | Compare old context with state **at `open`**; verify final state separately |
| Logging `ExecutionContext.toString()` | Leaks credentials/PII; doesn't prove persistence | Log allowlisted keys at explicit milestones |
| Reading an in-RAM `StepExecution` object as persisted data | Reads uncommitted state | Re-query `JobExplorer` after transactions settle |
| Mistaking a new `JobExecutionId` for a new `JobInstance` | Confuses restart semantics | Compare `JobInstanceId` and identifying params |
| Passing a different `run.id` to “restart” | Starts a new `JobInstance` | Use proper restart flow with identical params |
| Expecting every Step to get a new `StepExecution` | False alarm on legitimately skipped Steps | Check Step status and restart policy |
| Using `readCount` to deduce reader offset | Filters/retries/skips alter counts | Verify `ItemStream` and source snapshot |
| Defaulting missing keys to 0 | Can reprocess already-committed inputs | Distinguish fresh jobs from migration failures |
| Renaming/changing reader without testing | Fails to read legacy checkpoints | Versioned compatibility tests |
| Non-unique sort key | Paging skips or duplicates rows | Deterministic sort key + immutable snapshot |
| Assuming `synchronized read()` suffices | Out-of-order commits corrupt checkpoints | Concurrency fault injection |
| Merging all partition contexts into Job context | Workers overwrite each other's state | Dedicated `StepExecutionContext` per worker |
| Assuming reply timeout means worker rolled back | Worker may have already committed | Reconcile worker DB + idempotency |
| Checking only `COMPLETED` | Data can still be missing, duplicated, or corrupted | Missing/extra/checksum queries |
| Editing SQL metadata to match desired numbers | Corrupts restart invariants | Use APIs and verified migrations |
| Pasting raw serialized contexts into tickets | Exposes sensitive data | Minimal queries and strict ACLs |
| Testing first run without cross-version tests | Restarts after deploy fail deserialization | Metadata fixtures v1 → v2 |
| Skipping checks outside the DB | HTTP/events may duplicate | Outbox/idempotency/compensation |

## 27. Runbook When Restart Reads the Wrong Position or Loses Data

1. **Prevent uncontrolled replays:** never spawn new `JobInstance`s over the same snapshot, never edit `BATCH_*` metadata via SQL, and never wipe contexts.
2. **Capture identity:** job name, identifying `JobParameters`, `JobInstanceId`, old/new `JobExecutionId`, `StepExecutionId`, `StepName`, partition name.
3. **Check actual statuses:** `FAILED`, `STOPPED`, `COMPLETED`, whether Steps were skipped or re-run, and whether any workers/messages remain in flight.
4. **Read persisted context** of the old execution via `JobExplorer` (safe keys only). Verify `schemaVersion`, range, snapshot, and reader name.
5. **Check actual checkpoint received at `ItemStream.open`** in the new Step (if instrumented); separate open state from post-run final context.
6. **Verify the source contract:** input snapshot, file checksum/object version, sort key, predicate, range/hash version, and reader type.
7. **Audit transactions:** do `JobRepository` and output DB share a transaction or use separate resources? Are there uncertain DB commits, `REQUIRES_NEW`, or external side effects?
8. **Reconcile committed outputs:** missing/extra business keys, checksums/totals, external side effects, and DLQs/outboxes if present.
9. **Diagnose the point of failure:** context not persisted, key lost on reader rename, serializer/class failure, out-of-order commits, worker running wrong partition, or remote reply timeout.
10. **Pick the right recovery path:** fix config, retain old runtime, run tested migration, or perform an idempotent replay; test first on a copy of metadata/data.
11. **Restart via supported APIs**, monitoring the new `StepExecution` and brokers/workers if distributed.
12. **Run final reconciliation**, confirm completeness/accuracy, and update runbooks/tests to prevent recurrence.

**Never treat hand-editing a checkpoint to a “reasonable-looking number” as a fix.** State ties to transactions, committed outputs, input snapshots, and downstream consumers; manual edits can cause lasting data loss.

## 28. Production Checklist: Verifying ExecutionContext After Restart

- [ ] Compared old/new `JobInstanceId`; identifying `JobParameters` were not altered unintentionally.
- [ ] Identified exact `JobExecutionId` and `StepExecutionId` of the restarted attempt.
- [ ] Distinguished re-executed Steps from legitimately skipped `COMPLETED` Steps.
- [ ] Read **previous run's persisted context** via `JobExplorer`/`JobRepository`, not from RAM.
- [ ] Captured **context at `ItemStream.open`** (or equivalent) before the reader starts reading.
- [ ] Verified post-restart final context separately without expecting it to equal pre-restart values.
- [ ] State has explicit keys, types, `schemaVersion`, and checkpoint semantics.
- [ ] Reader/Step names and key namespaces stay stable across restarts.
- [ ] Source snapshots, checksums, sort keys, and query predicates remain invariant.
- [ ] Checkpoints never advance past committed outputs per contract.
- [ ] Framework actually invokes `ItemStream.open/update/close` with delegates registered properly.
- [ ] `saveState(true)` or a dedicated replay strategy is explicitly configured.
- [ ] `JobRepository` and writer transactions verified against real datasources/resources.
- [ ] Writers are idempotent or protected against duplicate side effects where needed.
- [ ] Tested rollbacks, crashes before/after commit, metadata timeouts, and same-`JobInstance` restarts.
- [ ] For multi-threaded Steps, tested out-of-order chunk commits.
- [ ] For partitioning, verified stable range/bucket mappings and isolated worker `StepExecutionContext`s.
- [ ] For remote partitioning, verified workers read the right `JobRepository` with compatible serializers/schemas.
- [ ] For remote chunking, reconciled manager reader checkpoints alongside worker DB commits/redeliveries.
- [ ] Zero secrets/PII in logs, `JobParameters`, context dumps, or message headers.
- [ ] Evaluated `readCount/writeCount/commitCount` alongside business reconciliation.
- [ ] Reconciliation SQL for missing/extra keys, checksums/totals, and side effects passed.
- [ ] Monitoring tracks `JobRepository` latency, context deserialize/open errors, and restart attempts.
- [ ] Runbook/migration path exists when legacy contexts are incompatible with new binaries.

## 29. Self-Assessment Questions and Exercises

1. Why do the context of a prior `FAILED` `JobExecution` and the final context of a restarted `COMPLETED` `JobExecution` not necessarily match?
2. How do `JobInstanceId`, `JobExecutionId`, and `StepExecutionId` lifecycles differ across a restart?
3. Why must you capture context **at `ItemStream.open`** to prove a reader received the right checkpoint?
4. Does calling `ExecutionContext.putLong(...)` guarantee state has been persisted to `JobRepository`?
5. If a Step reached `COMPLETED` on the previous run, why might a restart create no new `StepExecution` for it?
6. If `JdbcPagingItemReader` is renamed while keeping `saveState(true)`, what failure can happen?
7. A context has `position=2000`, yet 20 lines were prepended to the source file. Is the bug in serialization or input snapshots?
8. Why cannot `StepExecution.readCount` serve as sole proof that the writer committed all outputs?
9. If a chunk of 100 items rolls back after the reader read further ahead, which state should a restart use?
10. When output DB and `JobRepository` DB differ, what non-atomic commit windows require idempotency?
11. Why doesn't `synchronized read()` prove checkpoint safety when two chunks commit out of order?
12. How do remote chunking and remote partitioning differ in where reader context lives?
13. How do you distinguish a broker reply timeout from an uncommitted worker?
14. For partition `range-003`, which values confirm a restart won't process a different slice of data?
15. Write an integration test that injects an error in chunk 3, restarts the same `JobInstance`, captures state at `open`, and reconciles 1,000 business keys.
16. If a new version cannot deserialize an old context, why must you never blindly delete metadata and restart from scratch?
17. When an output query returns the exact expected `COUNT(*)`, what bugs can still lurk underneath?
18. Name three metrics to detect mis-positioned restarts and two independent pieces of business evidence to confirm correctness.

## Conclusion

**Inspecting `ExecutionContext` after restart means verifying the entire recovery contract, not simply printing a map.** You must verify **the last persisted checkpoint from the previous run**, **the state actually received by the reader at `ItemStream.open` in the new run**, and **the committed business data after restart**. Separate `JobInstance` from `JobExecution`/`StepExecution`, lock down source snapshots and partition mappings, and audit transactions, serialization, and worker concurrency.

In large and distributed Spring Batch workloads, a “valid-looking” checkpoint can still accompany missing or duplicate outputs when chunks commit out of order, repositories and writers use different transactions, or messages redeliver. Combine **`JobExplorer` + fault injection + business reconciliation**, log only allowlisted metadata instead of secrets, and let verification results determine whether a restart is truly safe.
