# Worker Executions in Spring Batch's JobRepository

> **Chapter:** Partitioning
>
> **Module:** SPRING_BATCH_SCALING_OPERATIONS — Scaling Spring Batch for large data workloads through multi-threaded steps, parallel steps, partitioning, and distributed processing models. This lesson focuses on how **worker StepExecution** metadata is stored, queried, and used in `JobRepository` for monitoring, retry/restart, and safe job operations.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish `JobInstance`, `JobExecution`, manager `StepExecution`, and worker `StepExecution` in a partitioned job.
2. Explain what worker information is persisted in `BATCH_STEP_EXECUTION` and `BATCH_STEP_EXECUTION_CONTEXT`, along with the role of `JobRepository`.
3. Trace the worker lifecycle from when the splitter creates the execution until the handler runs it and the repository records status/checkpoints.
4. Use `JobExplorer` or metadata queries to locate failed, incomplete, slow, or restart-pending partitions.
5. Recognize metadata limitations under concurrency, message brokers, out-of-transaction side effects, changing inputs, and multiple runs over the same data.

## 1. What Is a Worker Execution?

In **partitioning**, a manager step splits work into multiple partitions and assigns each slice to a **worker step**. Each slice is represented by the framework as a **separate `StepExecution`**, even though workers can share a single Java `Step` definition.

Suppose an order-import job divides data into four ranges:

| Partition key | Worker ID Range | Typical Worker `StepExecution` Name |
| --- | --- | --- |
| `range-0000` | `[1, 25001)` | `ordersWorkerStep:range-0000` |
| `range-0001` | `[25001, 50001)` | `ordersWorkerStep:range-0001` |
| `range-0002` | `[50001, 75001)` | `ordersWorkerStep:range-0002` |
| `range-0003` | `[75001, 100001)` | `ordersWorkerStep:range-0003` |

Each worker execution has its own metadata: ID, status, start/end times, counters, and `ExecutionContext`. `JobRepository` stores that metadata so the manager and workers know **how far processing progressed**, **which partitions finished**, and **which partitions may need rerunning**.

### Identity Levels to Distinguish

| Entity | Meaning | Changes on Restart? |
| --- | --- | --- |
| `JobInstance` | A logical job identified by job name and identifying `JobParameters` | Remains the same when restarting the exact instance |
| `JobExecution` | A single execution attempt of a `JobInstance` | Gets a new execution when the job is restarted |
| Manager `StepExecution` | One execution of the partition coordination step | May get a new execution in the restart run |
| Worker `StepExecution` | One step execution for a specific partition | May get a new ID when the partition reruns |
| Partition key | Logical work slice name, e.g., `range-0002` | **Must stay stable** per the restartable partition plan |
| Business key | Record/event identifier, e.g., `order_id` | Must stay stable for data reconciliation and duplicate prevention |

**Key point:** `StepExecutionId` is the ID of an **execution attempt**, not a business key and not a substitute for the partition key. One logical partition can accumulate multiple `StepExecution`s across restarts; conversely, each execution carries its own status and checkpoint for that attempt.

## 2. Where JobRepository Sits in the Manager–Worker Architecture

~~~mermaid
flowchart TB
    J["JobExecution"] --> M["Manager PartitionStep"]
    M --> H["PartitionHandler"]
    H --> S["StepExecutionSplitter"]
    S --> P["Partitioner: partition key + input context"]
    S <--> R[("JobRepository<br/>StepExecution and ExecutionContext")]
    S --> H
    H --> A["Worker A<br/>StepExecution range-0000"]
    H --> B["Worker B<br/>StepExecution range-0001"]
    H --> C["Worker C<br/>StepExecution range-0002"]
    A <--> R
    B <--> R
    C <--> R
    A --> D[("Business database / output")]
    B --> D
    C --> D
~~~

Conceptual sequence:

1. **`Partitioner`** defines partitions via `Map<String, ExecutionContext>`. Context values hold input bounds, such as `minId`, `maxIdExclusive`, or a file ID.
2. **`StepExecutionSplitter`** uses the partition plan and `JobRepository` history to create/select the worker `StepExecution`s that need to run.
3. **`PartitionHandler`** takes those worker executions and passes them to a local executor or dispatches requests to remote workers.
4. **Worker step** reads/processes/writes data according to its `ExecutionContext` and executes chunk transactions.
5. **`JobRepository`** persists worker status, counters, and checkpoints; the manager gathers results to determine the partitioning step's outcome.

The diagram depicts logical relationships. In standard execution paths, `PartitionStep` calls `PartitionHandler.handle(...)`; the handler invokes the splitter to obtain worker executions, rather than the manager necessarily calling `split()` directly.

### JobRepository Is Not a Business Table

`JobRepository` stores **Batch operational metadata**, not the imported orders table or a deduplication ledger. A metadata row saying a worker is `COMPLETED` cannot by itself prove an external system received an email once or charged a card once. Out-of-transaction side effects must be guarded by idempotency keys, outbox/inbox tables, or separate confirmation mechanisms.

## 3. Which Metadata Tables Store Workers?

With Spring Batch's **default** metadata schema on a relational database:

| Table | Relevant Contents |
| --- | --- |
| `BATCH_JOB_INSTANCE` | Logical job identity and identifying parameter key |
| `BATCH_JOB_EXECUTION` | A single run/restart of a job; overall status, timestamps |
| `BATCH_STEP_EXECUTION` | **Each manager or worker step execution**: ID, name, status, read/write/skip/rollback counts |
| `BATCH_STEP_EXECUTION_CONTEXT` | **ExecutionContext of each StepExecution**: partition parameters and worker checkpoints |
| `BATCH_JOB_EXECUTION_CONTEXT` | Job-level context; not synonymous with per-partition context |

Table names can differ if the application configures a custom metadata table prefix. Across versions/deployments, column lengths, data types, ID generation, and serializers may vary; never edit default tables directly to work around business bugs.

### 3.1. BATCH_STEP_EXECUTION Stores Worker Status

A common query to inspect all step executions of **one JobExecution**:

~~~sql
SELECT
    STEP_EXECUTION_ID,
    JOB_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    EXIT_CODE,
    READ_COUNT,
    WRITE_COUNT,
    FILTER_COUNT,
    READ_SKIP_COUNT,
    PROCESS_SKIP_COUNT,
    WRITE_SKIP_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    START_TIME,
    END_TIME,
    LAST_UPDATED
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
~~~

Results include both the **manager step** and **worker steps** if they belong to the queried `JobExecution`. Do not blindly sum every row: the manager may carry its own counters with different semantics than workers.

Worker step names during partitioning typically follow `workerStepName:partitionName`. For example, `ordersWorkerStep:range-0000` and `ordersWorkerStep:range-0001` are **two StepExecutions**, even though both run the same `ordersWorkerStep` definition.

### 3.2. What Does BATCH_STEP_EXECUTION_CONTEXT Store?

Each worker has an `ExecutionContext`, which may contain:

- **Initial partitioning parameters:** `minIdInclusive`, `maxIdExclusive`, `fileId`, `inputVersion`.
- **Reader or writer state/checkpoint:** read position, page index, state needed to resume on restart (depending on component type and `saveState`).
- **Additional progress data:** store only values genuinely needed for operations/restart.

A **logical illustrative example**, not raw JSON guaranteed to be persisted verbatim:

~~~json
{
  "minIdInclusive": 25001,
  "maxIdExclusive": 50001,
  "inputVersion": "snapshot-2026-11-26",
  "ordersReader.read.count": 12400
}
~~~

Exact checkpoint key names depend on the component and version; the JSON snippet simply illustrates the difference between **partition bounds** and **read progress**. Spring Batch persists `ExecutionContext` using the configured **serialization** mechanism; columns such as `SHORT_CONTEXT` and `SERIALIZED_CONTEXT` are not necessarily human-readable JSON.

Join workers and contexts via `STEP_EXECUTION_ID`:

~~~sql
SELECT
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS,
    se.READ_COUNT,
    se.WRITE_COUNT,
    ec.SHORT_CONTEXT
FROM BATCH_STEP_EXECUTION se
JOIN BATCH_STEP_EXECUTION_CONTEXT ec
  ON ec.STEP_EXECUTION_ID = se.STEP_EXECUTION_ID
WHERE se.JOB_EXECUTION_ID = :jobExecutionId
ORDER BY se.STEP_EXECUTION_ID;
~~~

**Do not dump entire contexts into public logs**: contexts may contain file paths, internal details, and applications may accidentally place sensitive data there. Persist only small, necessary, serializer-compatible values; avoid putting millions of records or connection objects into the context.

### 3.3. When Is Metadata Updated?

Metadata is not a log line written after **every item**. In a chunk-oriented step, the framework writes state/counters and checkpoints at step-lifecycle milestones, typically tied to **chunk commit boundaries**. While a chunk is in flight, repository counts may **not yet reflect uncommitted items**. If a transaction rolls back, uncommitted updates cannot be treated as final outcomes.

`readCount` and `writeCount` are **per-`StepExecution` item counts**, not always equal to database rows actually inserted. For instance, a writer using `INSERT ... ON CONFLICT DO NOTHING` can process items successfully without inserting new rows. Operational dashboards must reconcile against target data and filter/skip rules.

## 4. Lifecycle of a Worker StepExecution

~~~mermaid
sequenceDiagram
    participant M as Manager / PartitionHandler
    participant S as StepExecutionSplitter
    participant R as JobRepository
    participant W as Worker step
    participant D as Data target
    M->>S: Get worker executions to run
    S->>R: Consult history, create/prepare StepExecution
    R-->>S: ID, status, ExecutionContext
    S-->>M: Worker StepExecutions per partition
    M->>W: Execute worker
    W->>R: Update start status
    loop Per chunk
        W->>W: Read / Process
        W->>D: Write
        W->>R: Write context/counters on commit
    end
    W->>R: Write final status, ExitStatus, timestamps
    W-->>M: Worker result
~~~

A successful worker typically ends with `BatchStatus.COMPLETED`. A failing worker may end `FAILED`; upon receiving a valid stop request, it may end `STOPPED`. `ExitStatus` communicates the Batch-level completion outcome/meaning, while exceptions or detailed logs pinpoint the root cause.

**Worker status and manager status are separate objects.** The manager may fail if one worker fails; however, that does not automatically roll back chunks already committed by other workers. Each worker can have its own transactions and checkpoints.

### Example Metadata After a Run

*Illustrative example (hypothetical IDs and counts):*

| STEP_EXECUTION_ID | STEP_NAME | STATUS | READ_COUNT | WRITE_COUNT |
| ---: | --- | --- | ---: | ---: |
| 210 | `ordersManagerStep` | FAILED | 0 | 0 |
| 211 | `ordersWorkerStep:range-0000` | COMPLETED | 25,000 | 25,000 |
| 212 | `ordersWorkerStep:range-0001` | FAILED | 12,400 | 12,400 |
| 213 | `ordersWorkerStep:range-0002` | COMPLETED | 25,000 | 25,000 |
| 214 | `ordersWorkerStep:range-0003` | STOPPED | 8,000 | 8,000 |

This is **one JobExecution**. You cannot conclude 70,400 unique orders were completed simply by adding counters: workers may filter/skip, retry, or perform SQL no-ops. To verify whether the full scope was processed, reconcile by business key at source and target.

## 5. Restart: Same Partition, StepExecution May Differ

Suppose the first `JobInstance` has four partitions as shown above. The job fails, and an operator restarts it with **the same identifying JobParameters**. Spring Batch can create a **new JobExecution** for the same `JobInstance`, in which the splitter uses worker history to choose which partitions to run next.

| Partition | Prior Run Result | Typical Restart Decision |
| --- | --- | --- |
| `range-0000` | COMPLETED | Not rerun under default policy |
| `range-0001` | FAILED | Creates a new execution to rerun/resume |
| `range-0002` | COMPLETED | Not rerun under default policy |
| `range-0003` | STOPPED | Considered for continuation per restart policy |

Note: this is a **typical illustrative case**; exact decisions depend on metadata status, `allowStartIfComplete`, restart policies, and configuration limits.

When `range-0001` re-executes, it keeps that **logical partition name** while potentially receiving a **new `StepExecutionId`**. The framework uses the partition's appropriate context/checkpoint per restart mechanics; a restartable `ItemStream` reader saving state can resume from its saved point instead of rereading everything by default.

### Conditions for Reliable Restarts

1. **Keep partition keys stable:** Do not generate fresh UUIDs/timestamps each time `partition()` is invoked.
2. **Keep key → input mapping intact:** `range-0001` must keep representing the exact ID range/file assigned before the failure.
3. **Keep the data source consistent:** If data mutates between runs, use an appropriate snapshot, watermark, or manifest. Keeping `minId`/`maxId` alone does not guarantee a snapshot.
4. **Persist checkpoints properly:** Stateful readers/writers must implement or use `ItemStream`, configure stable names, and update `ExecutionContext` cleanly across the lifecycle.
5. **Protect the target on replay:** Use idempotent writers, unique business keys, transactions, or outbox/inbox when non-database effects exist.

If under the same `range-0001` key you change `[25001, 50001)` to `[40001, 80001)` on restart, old history and checkpoints will refer to a **non-equivalent** work slice. The splitter cannot infer the business meaning of the new range from the same name.

### A New JobInstance Is Not a Restart

If you launch the job with different identifying parameters creating a new `JobInstance`, worker executions from the old instance do not become checkpoints for the new instance. `JobRepository` stores history, yet does not replace business deduplication across distinct runs. Re-running the same file under a new instance still needs an idempotency policy to prevent duplicate writes.

## 6. Inspecting Workers with JobExplorer

For Spring Batch applications, `JobExplorer` is the **read-only** API for querying job/step metadata. It suits operational dashboards or diagnostic tasks without touching metadata tables directly.

Spring Batch 5.x Java example taking a specific `jobExecutionId`:

~~~java
import java.util.Comparator;

import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.explore.JobExplorer;
import org.springframework.stereotype.Service;

@Service
public class WorkerExecutionInspector {

    private final JobExplorer jobExplorer;

    public WorkerExecutionInspector(JobExplorer jobExplorer) {
        this.jobExplorer = jobExplorer;
    }

    public void printWorkerStatus(long jobExecutionId) {
        JobExecution job = jobExplorer.getJobExecution(jobExecutionId);
        if (job == null) {
            throw new IllegalArgumentException(
                    "JobExecution not found: " + jobExecutionId);
        }

        job.getStepExecutions().stream()
                .filter(step -> step.getStepName()
                        .startsWith("ordersWorkerStep:"))
                .sorted(Comparator.comparing(StepExecution::getStepName))
                .forEach(step -> System.out.printf(
                        "id=%d step=%s status=%s read=%d write=%d "
                        + "rollback=%d%n",
                        step.getId(),
                        step.getStepName(),
                        step.getStatus(),
                        step.getReadCount(),
                        step.getWriteCount(),
                        step.getRollbackCount()));
    }
}
~~~

Here `startsWith("ordersWorkerStep:")` matches **this example's worker naming convention**, not a universal filter for every job. In systems with multiple step types or customized manager names, choose filtering aligned with your application architecture.

When inspecting **restart history**, do not fetch only the latest `JobExecution`; read all related `JobExecution`s belonging to the same `JobInstance`. Past failed executions remain valuable for incident analysis, **but never sum raw counters across runs** to claim unique successful business writes.

### Why Avoid Editing Metadata with Manual SQL?

Directly updating `STATUS`, `VERSION`, or context in `BATCH_STEP_EXECUTION` to "force" a partition to `COMPLETED` can break optimistic locking, restart logic, and audit history. Use appropriate Batch management APIs, inspect transactions, fix the root cause, and restart under supported policies.

If context serialization changes across upgrades, test readability of metadata for jobs awaiting restart. Never manually edit serialized data using string manipulation or SQL tools unaware of the serialization format.

## 7. Worker Execution in Local vs. Remote Partitioning

### Local: Multiple Threads, One Application

With `TaskExecutorPartitionHandler`, worker `StepExecution`s run on an executor inside the same JVM. Typically:

- Each partition has its own context, which can bind a `@StepScope` reader.
- Workers still share process resources: CPU, heap, thread pool, and database connection pool.
- `JobRepository` persists worker metadata regardless of which thread executes them.
- If the executor has four slots while the partitioner creates 12 slices, at most roughly four workers run concurrently; `gridSize` does not directly equal thread count.

### Remote: Multiple JVMs/Containers

In remote partitioning, the manager creates/selects worker `StepExecution`s, and the handler dispatches requests to workers over messaging. Workers in other JVMs need access to **the same consistent metadata store** to load execution/context and record outcomes, depending on the integration mechanism.

~~~mermaid
flowchart LR
    M["Manager JVM<br/>splitter + handler"] --> Q["Broker / request channel"]
    Q --> W1["Worker JVM 1"]
    Q --> W2["Worker JVM 2"]
    Q --> W3["Worker JVM 3"]
    M <--> R[("Shared JobRepository")]
    W1 <--> R
    W2 <--> R
    W3 <--> R
    W1 --> D[("Business target")]
    W2 --> D
    W3 --> D
~~~

**Risk to control:** If the broker redelivers a request after a timeout or a worker committed before its reply was lost, duplicate execution requests for the same partition can occur. `JobRepository` helps reconcile state, yet does not automatically guarantee prevention of concurrent overlap or duplicate side effects. Design timeouts, dedup/claiming, idempotent writers, and proper recovery rules.

Unlike remote chunking, remote partitioning sends **requests to execute a worker step/partition**, not pre-read item chunks sent from the manager.

## 8. Transactions, Checkpoints, and Data Correctness

Metadata is valuable when transactions and checkpoints are properly configured.

### 8.1. When Workers Write to the Same Database in the Same Transaction

A typical chunk reads/processes/writes and then commits. If the writer and metadata checkpoint participate in the appropriate transaction, when a failure triggers rollback, uncommitted changes are not treated as completed. This enables restarting from a valid checkpoint.

However, **never assume** every system shares a single transaction: `JobRepository` and business data may reside on separate datasources, or an external API may not participate in transactions. Explicitly verify `PlatformTransactionManager`, the writer's datasource, and rollback boundaries.

### 8.2. When Workers Call APIs or Publish Messages

Classic failure scenario:

~~~text
Worker sends payment request successfully
          ↓
Network drops before worker saves state/receives response
          ↓
Job restarts and re-executes the item
          ↓
If the API does not deduplicate, the customer may be charged twice
~~~

In that scenario, `StepExecution` and checkpoints only reflect what Batch **knows or persisted**, not necessarily every external side effect that occurred. Appropriate safeguards include durable idempotency keys on the receiving API, transactional outbox/inbox, or a business deduplication ledger.

### 8.3. Corrupted Metadata or Overloaded Repository

Each partition has at least one worker execution and associated context; many tiny partitions add metadata rows, transactions, checkpoints, and coordination time. With tens of thousands of partitions, the metadata DB itself can become a bottleneck.

Metrics to watch include `JobRepository` read/write latency, metadata connection counts, lock waits/optimistic locking exceptions, handler queue depth, active worker count, and restart duration. Never raise `gridSize` solely because CPU count increased without measuring execution creation overhead.

## 9. Useful Diagnostic Queries

### 9.1. Which Workers Failed in a Run?

~~~sql
SELECT
    STEP_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    EXIT_CODE,
    EXIT_MESSAGE,
    ROLLBACK_COUNT,
    LAST_UPDATED
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
  AND STATUS IN ('FAILED', 'STOPPED', 'UNKNOWN')
ORDER BY STEP_EXECUTION_ID;
~~~

The query above may return either the **manager step** or workers; filter by your application's step naming before deciding on a restart. `EXIT_MESSAGE` can be lengthy or contain internal error details; scrub sensitive details before displaying on dashboards.

### 9.2. Which Partitions Look Slow?

~~~sql
SELECT
    STEP_NAME,
    STATUS,
    READ_COUNT,
    WRITE_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    START_TIME,
    END_TIME
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY START_TIME, STEP_EXECUTION_ID;
~~~

To compute throughput, compare counter deltas over time or use the duration of **completed** executions (avoiding division by zero). A partition with a low `writeCount` is not necessarily broken if it had fewer rows or many filtered items. Also inspect CPU, I/O, transaction latency, and business keys.

### 9.3. Finding History for the Same Partition Name

~~~sql
SELECT
    ji.JOB_INSTANCE_ID,
    je.JOB_EXECUTION_ID,
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS,
    se.READ_COUNT,
    se.WRITE_COUNT,
    se.LAST_UPDATED
FROM BATCH_STEP_EXECUTION se
JOIN BATCH_JOB_EXECUTION je
  ON je.JOB_EXECUTION_ID = se.JOB_EXECUTION_ID
JOIN BATCH_JOB_INSTANCE ji
  ON ji.JOB_INSTANCE_ID = je.JOB_INSTANCE_ID
WHERE ji.JOB_INSTANCE_ID = :jobInstanceId
  AND se.STEP_NAME = :workerPartitionStepName
ORDER BY je.JOB_EXECUTION_ID, se.STEP_EXECUTION_ID;
~~~

This query reveals how many executions one logical partition—for example `ordersWorkerStep:range-0001`—has had within **the same JobInstance**. Distinguish the final successful execution from prior attempts; never treat the sum of `WRITE_COUNT` as the unique item count.

## 10. Case Study: Investigating a Partition After an Incident

**Context:** A job imports 1 million orders across 8 partitions. At 01:40, a worker on the second host loses its database connection; the manager reports `FAILED`. The target system already contains multiple chunks committed by that worker.

A sound investigation procedure:

1. **Identify JobInstance and JobExecution:** Record identifying parameters, run timestamp, input version, and metadata IDs.
2. **List StepExecutions:** Locate the manager and eight workers; inspect `STATUS`, `EXIT_CODE`, `ROLLBACK_COUNT`, and per-partition counters.
3. **Inspect ExecutionContext:** Confirm the failed worker had the right ID range/file; check its saved checkpoint and whether the input scope remains immutable.
4. **Inspect transactions and errors:** Find the root exception, DB pool health, timeouts, deadlocks, transaction rollbacks, and infrastructure events.
5. **Reconcile data:** Compare source/target business keys, actual inserted rows, and skipped or deduplicated records. Do not equate `writeCount` with newly created rows.
6. **Restart per plan:** Keep the `JobInstance`'s partition key→input plan unchanged. Use Batch's restart mechanism rather than manually editing `STATUS` in the DB.
7. **Verify post-restart:** Ensure all partitions complete cleanly, business totals match, zero duplicate side effects occurred, and throughput returns to normal.

### Symptom Discrimination Table

| Observation | Jump-to-Conclusion Mistake | What to Check |
| --- | --- | --- |
| Worker `FAILED` with `readCount = 20,000` | "20,000 records written" | `writeCount`, chunk commits, target data |
| Manager `FAILED` | "All job data rolled back" | Other partitions may have already committed |
| Restart creates a new `STEP_EXECUTION_ID` | "It's a brand-new partition" | Compare partition key and `JobInstance` |
| Job `COMPLETED` but target lacks rows | "JobRepository miscounted" | Filters, skips, SQL no-ops, mutating source, writer |
| Multiple executions with same partition name | "Spring Batch definitely ran duplicates" | Restart history and status/attempt counts |
| Remote worker does not respond | "It hasn't written anything yet" | DB commits, JobRepository, broker ACKs, idempotency |

## 11. Design and Testing Checklist

Before promoting a partitioned job to production, verify:

- **Identity:** Every partition key is unique within the plan and stable on restart; worker `STEP_NAME` and `JobInstance` are logged for investigation.
- **ExecutionContext:** Holds small input parameters and checkpoints, uses a compatible serializer, and excludes sensitive data or unnecessary objects.
- **Reader/writer:** Each worker reads only non-overlapping inputs; stateful readers use the right scope; writers are idempotent under replay.
- **Metadata:** `JobRepository` uses a durable backend suited to concurrency with transaction/connection monitoring.
- **Remote workers:** Share a consistent metadata repository, resolve the exact step/context, and guard against retries and duplicate requests.
- **Restart:** Fault-tested after partial chunk commits while keeping the old partition plan, verifying completed workers do not rerun against policy.
- **Reconciliation:** Metrics and source/target business-key checks distinguish item counts from actually mutated rows.
- **Resource tuning:** Measure partition creation/execution times, worker slots, DB I/O, lock waits, and metadata overhead before raising `gridSize`.

### Self-Check Question

On the initial run, `ordersWorkerStep:range-0001` failed after writing several chunks. The job was restarted and a new `StepExecutionId` appeared for the exact name `ordersWorkerStep:range-0001`, while `range-0000` did not appear in this pass. An operator suspects the repository lost history because the two executions have different IDs.

**Answer guidance:** This is likely **normal restart behavior**: the same logical partition receives a new execution, while already-completed partitions do not rerun under the default policy. History still belongs to the same `JobInstance` and should be viewed across that instance's `JobExecution`s. Only conclude a defect after comparing partition keys/contexts, statuses, checkpoints, and target data.

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): partitioning model and worker steps.
- [Spring Batch Reference — Metadata Schema](https://docs.spring.io/spring-batch/reference/schema-appendix.html): `BATCH_STEP_EXECUTION`, `BATCH_STEP_EXECUTION_CONTEXT`, and job/step relationships.
- [Spring Batch API — JobRepository](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/repository/JobRepository.html): execution metadata management operations.
- [Spring Batch API — JobExplorer](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/explore/JobExplorer.html): reading job and step history.
- [Spring Batch API — StepExecution](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/StepExecution.html): counters, status, and execution context.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): step recovery and checkpoints.
- [Spring Batch Integration — Remote Partitioning](https://docs.spring.io/spring-batch/reference/spring-batch-integration/remote-partitioning.html): remote workers and metadata.

> **Takeaway:** Each worker partition has its own **`StepExecution` and `ExecutionContext` in `JobRepository`**. Metadata enables orchestration, monitoring, and restarts, yet does not replace **stable partition keys, exact input boundaries, proper transactions, and target-side reconciliation/idempotency**.
