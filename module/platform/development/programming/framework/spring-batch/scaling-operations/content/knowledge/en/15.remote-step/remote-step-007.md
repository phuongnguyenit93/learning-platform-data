# Remote Step vs. Partitioning in Spring Batch

## 1. Both Run Remotely, but Serve Different Purposes

A data processing platform needs to perform two tasks:

- The `generateMonthlyReport` step must run on a machine with document-processing libraries and high RAM, separate from the job coordinator machine.
- The `normalizeTransactions` step must process 24 million transactions; data can be split into dozens of ID ranges, each processed in parallel by a worker.

Both requirements can involve **workers in another process**, yet they should not use the same architecture:

- **Remote step** moves **one logical step** to a remote worker. Its main goal is **executing the step elsewhere**, not splitting the step into multiple partitions.
- **Partitioning** splits **one logical step** into multiple **independent `StepExecution`s**, each owning a slice of data. It can run across threads in one JVM (**local partitioning**) or across multiple worker services (**remote partitioning**).

That is the subject of **"Remote Step vs. Partitioning"**, in the **Remote Step** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The module aims to scale Spring Batch for large data workloads through multi-threaded steps, parallel steps, partitioning, and distributed processing; covering bottleneck measurement, ensuring thread safety, retry/restart, job operations, and choosing architectures suited to real resources.

After this lesson, you will be able to:

1. Distinguish **moving where a step runs** from **splitting a step to run in parallel**.
2. Describe the flow of metadata, `StepExecutionRequest`, worker step, and `JobRepository`.
3. Choose among remote step, local/remote partitioning, remote chunking, and parallel flows.
4. Design safe data boundaries, concurrency, checkpoints, and idempotency.
5. Forecast broker/DB/connection costs and analyze why adding workers is not always faster.
6. Plan failure tests for manager, worker, broker, and restart scenarios.

**Version Scope:** `RemoteStep` is an API introduced in **Spring Batch 6.0**. Local/remote partitioning has existed in earlier Spring Batch versions, including **5.x**. When using 5.x, do not drop 6.x `RemoteStep` API examples directly into your project; use partitioning or flow mechanisms compatible with your project version.

## 2. Quick Comparison of Differences

| Criterion | Remote step | Local partitioning | Remote partitioning |
|---|---|---|---|
| Primary goal | Move a step to another process/machine | Split a step into parts inside one JVM | Split a step into parts and distribute across processes/machines |
| Unit of delegation | **One execution of the worker step** | Multiple worker `StepExecution`s | Multiple worker `StepExecution`s |
| Who splits the data? | **Not split automatically**; reader/step resolves input itself | `Partitioner` creates per-partition `ExecutionContext` | `Partitioner` creates per-partition `ExecutionContext` |
| Number of working executions | Typically one per logical remote step | One per partition | One per partition |
| Worker location | Remote service/process | Threads inside manager JVM | Remote service/process |
| Sent over broker | Request to run the step | Not required | Request to run each partition |
| Metadata | Execution coordinated via shared repository | Repository holds partition executions | Shared repository tracks partition executions |
| Scaling by data slices | Not automatic | By partition count and executor | By partition count and worker/concurrency count |
| Restart | Based on metadata and lifecycle of delegated step | Based on per-partition status/checkpoint | Based on per-partition status/checkpoint |
| Operational cost | Dedicated worker, middleware, timeout/polling | Multi-thread sync/lifecycle inside one JVM | Broker, multiple workers, aggregation, distributed failures |

**Preliminary conclusion:** if you want to "run a heavy PDF generation step on another service", look at **remote step**; if you want to "split 24 million records into 48 slices to process faster", look at **partitioning**. If both requirements appear together, you can design layered architectures within framework and operational constraints, but never assume one remote step turns itself into 48 workers.

## 3. Remote Step Architecture: Shifting Execution Location

In **Spring Batch 6.x**, the manager job contains a `RemoteStep` acting as a proxy for the remote execution step. It sends a request to the worker over a message channel; the worker receives the request and invokes the registered step. Execution tracking metadata is stored in `JobRepository` so the manager knows when the step finishes.

~~~mermaid
flowchart LR
    S[Scheduler / JobLauncher] --> J[Manager Job]
    J --> R[RemoteStep proxy]
    R -->|One step execution request| Q[(Request queue)]
    Q --> H[Worker service<br/>StepExecutionRequestHandler]
    H --> W[Worker Step<br/>reportGenerator]
    W --> D[(Business source/target)]
    R <-->|Monitor status| DB[(Shared JobRepository)]
    H <-->|Fetch execution| DB
    W <-->|Checkpoint/metadata| DB
~~~

### What Does Remote Step Do?

A typical cycle:

1. Manager launches the job with specific `JobParameters`.
2. Reaching `RemoteStep`, manager prepares/references the step execution metadata and sends a `StepExecutionRequest` to the worker.
3. Worker uses `StepExecutionRequestHandler` to look up metadata and the `Step` matching the name (via `StepLocator`), then runs the step.
4. Worker-side reader/processor/writer run business logic and save status/checkpoints via the repository.
5. Manager monitors step status in `JobRepository` via remote step **polling**; when the step ends or fails, manager handles the result per the job flow.

The handler **does not split data** and does not create a new `JobInstance` per message. The step it invokes can still be a chunk-oriented step or a tasklet, with its own transactions and lifecycle.

### Why Use Remote Step?

Valid reasons usually relate to **placement**:

- A report-rendering step requires fonts/engines or more memory than the manager has.
- An ETL step must run inside an internal network accessible only to workers.
- A data processing step should be isolated from the orchestrator service to protect uptime.
- A flow has diverse steps, each suited to a different node/role type.
- You want to deploy worker logic independently and dedicate resources to a CPU/I/O-heavy step.

These are **isolation and orchestration** benefits, not proof that a remote step is faster than a local step. Adding networking, startup, message broker, polling, and multi-service operations can even increase latency for small tasks.

### Key Limitation

One remote step **does not automatically spawn multiple worker executions for the same dataset**. If the worker step reads all 24 million records with a sequential cursor, moving it to another machine still leaves one logical read/write stream unless the worker step itself applies another concurrency mechanism. To split data into N parts with independent checkpoints, partitioning usually models the problem better.

## 4. Partitioning Architecture: Splitting One Step into Multiple Parts

In partitioning, the manager performs **planning**: invoking a `Partitioner` to produce dedicated `ExecutionContext`s per partition. Spring Batch attaches them to stably named worker `StepExecution`s. The worker step reads data according to its assigned context.

~~~mermaid
flowchart TB
    J[Job] --> M[Partition manager step]
    M --> P[Partitioner]
    P --> A[partition0<br/>id 1..100000]
    P --> B[partition1<br/>id 100001..200000]
    P --> C[partition2<br/>id 200001..300000]
    A --> E1[Worker StepExecution 0]
    B --> E2[Worker StepExecution 1]
    C --> E3[Worker StepExecution 2]
    E1 --> D[(Business data)]
    E2 --> D
    E3 --> D
    M <-->|Manager + worker metadata| R[(JobRepository)]
    E1 --> R
    E2 --> R
    E3 --> R
~~~

The diagram shows **partitioning logic**, without deciding where workers run:

- With **local partitioning**, `TaskExecutorPartitionHandler` or an equivalent mechanism runs the `StepExecution`s in the same JVM.
- With **remote partitioning**, the manager sends `StepExecutionRequest`s over middleware; worker services execute steps and update metadata.

Unlike remote step, partitioning lets the manager know **smaller work units** and track progress/failures per slice.

### Identifiers and Data Boundaries

An execution context might contain:

~~~yaml
# Logical values in StepExecutionContext, not a mandatory broker payload format
partitionName: partition03
minId: 300001
maxId: 400000
snapshotKey: orders-2026-11-26-v1
~~~

In standard remote partitioning, messages usually carry **step name and execution IDs**, while `ExecutionContext` resides in `JobRepository` metadata. Workers retrieve that context; do not assume all business data must travel in the message.

A reliable partition plan must be **non-overlapping**, **cover the intended dataset completely**, **remain stable across restarts**, and not depend on how many workers are currently running. With heavy data skew, equal-width ID ranges can yield vastly different processing times.

## 5. Remote Step and Remote Partitioning: Same Transport, Different Contracts

Both models can use Spring Batch Integration, `StepExecutionRequestHandler`, and a message broker, yet manager requirements differ:

~~~mermaid
flowchart TB
    subgraph RS[Remote step]
      R1[Manager: RemoteStep] -->|One worker step request| Q1[(Broker)]
      Q1 --> W1[Worker: one logical step]
      W1 --> Repo1[(JobRepository)]
      Repo1 -. Manager polling .-> R1
    end
    subgraph RP[Remote partitioning]
      R2[Manager: Partitioner] --> R3[N partition executions]
      R3 -->|N execution requests| Q2[(Broker)]
      Q2 --> W2[Worker A]
      Q2 --> W3[Worker B]
      W2 --> Repo2[(JobRepository)]
      W3 --> Repo2
      Repo2 -. Aggregation / status .-> R2
    end
~~~

### On the Manager

**Remote step:** declares a remote step in the job flow. Decisions center on **which worker step**, where to route, polling/timeout, and completion conditions for that step.

**Remote partitioning:** declares a **manager step** bound to a `Partitioner` and a worker step name. Manager creates multiple partition executions, distributes requests, and **aggregates** success/failure across the partition set.

### On the Worker

**Remote step:** the worker has a `Step` bean with the requested name and dependencies needed to run; the handler loads/retrieves the execution and runs the step.

**Remote partitioning:** workers share a common worker step **code definition**, invoked with distinct `StepExecution`s and `ExecutionContext`s. Readers usually require `@StepScope` to receive their own range/file/tenant.

### In `JobRepository`

**Remote step** and **remote partitioning** both rely on metadata to distinguish job instances, step statuses, checkpoints, and retry/restart state. However, partitioning has **multiple child step executions** corresponding to partitions; remote step does not generate a partition list just because it runs over a broker.

**Version note:** `StepExecutionRequest`/handler APIs in Spring Batch 5.x and 6.x are not identical. When building separate services, manager and workers must run **compatible versions** (including metadata schema, step names, and serialization). Never send requests serialized from one major version expecting a handler on another major version to read them.

## 6. Example: Same Problem, Two Different Designs

### Scenario A — Running a Report-Rendering Step on a Dedicated Worker

A job has these steps:

~~~text
validateInputStep
       |
       v
renderReportRemoteStep  ---> renderReportWorker (high-RAM service)
       |
       v
publishReportStep
~~~

All inputs for one report run form an immutable package, such as a snapshot ID. Rendering needs native libraries and 8 GiB of RAM; the manager only needs to keep the flow, retry/restart, and result recording.

Here **remote step** is a natural fit because we need to **change where a step runs**, without needing to split the step into multiple executions. You can pass `reportSnapshotKey` via `JobParameters` or a pre-populated context so the worker fetches data itself. Workers should not receive large raw report inputs inside messages.

In a real application, the manager must configure `RemoteStep`'s transport to send requests via the broker and pick a timeout matching report rendering duration; the worker registers the exact step name, handles errors, and writes status to the shared repository.

### Scenario B — Normalizing Tens of Millions of Transactions

The same `normalizeTransaction` logic applies to all transactions. Data has an `id` key divisible into 48 non-overlapping ranges; each range is read, processed, and written independently. The system wants to scale from 4 to 12 worker pods.

**Remote partitioning** fits better because:

- Each range has its own `StepExecution` and checkpoint.
- Multiple pods can process different slices concurrently.
- If a pod dies, only unfinished partitions need recovery under the restart policy.
- Manager sees duration and error distributions per partition.
- Worker count can change without altering the partition plan of a given run.

Moving all logic into **one remote step** still leaves one logical work region. Although the worker might use stronger CPUs, that architecture **does not automatically create 48 partitions**.

### Scenario C — 300 Files of Varying Sizes

If each file can be processed independently, use a manifest containing file IDs and versions to create one partition per file or file group. The worker step uses `stepExecutionContext['fileKey']` to open the right file. Estimate each file's size to avoid one partition being 50x larger than others.

In this case, distributing by **partition/file** beats a single sequential remote step over 300 files. Conversely, if only one privileged worker has file access to move an indivisible dataset, a remote step can be simpler.

### Scenario D — A Downstream API Rate-Limited to 100 Requests/Second

If every worker calls the same quota-limited API, scaling from 4 to 40 concurrent partitions can trigger HTTP 429s, retry storms, and **worse** wall-clock time. Before picking remote partitioning, check quotas/rate limits, backpressure, and cluster-wide concurrency caps. A single remote step may suffice if parallelism brings no benefit.

## 7. Code Sample: A `Partitioner` and Late-Binding Reader

This **Spring Batch 5.x** example illustrates the key part making partitioning differ from remote step: each execution owns its own data boundary. It works with local or remote partitioning; full Job/Step, DataSource, and message adapter beans are omitted.

### 7.1. `Partitioner` Splitting Non-Overlapping Ranges

~~~java
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class IdRangePartitioner implements Partitioner {
    private final long firstId;
    private final long lastId;

    public IdRangePartitioner(long firstId, long lastId) {
        if (firstId > lastId) {
            throw new IllegalArgumentException("Empty input range");
        }
        this.firstId = firstId;
        this.lastId = lastId;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be positive");
        }

        long total = Math.addExact(
                Math.subtractExact(lastId, firstId), 1L);
        int count = (int) Math.min((long) gridSize, total);
        long base = total / count;
        long extra = total % count;
        long start = firstId;

        Map<String, ExecutionContext> plan = new LinkedHashMap<>();
        for (int i = 0; i < count; i++) {
            long size = base + (i < extra ? 1L : 0L);
            long end = Math.addExact(start, size - 1L);

            ExecutionContext context = new ExecutionContext();
            context.putLong("minId", start);
            context.putLong("maxId", end);
            plan.put("partition" + i, context);

            if (i + 1 < count) {
                start = Math.addExact(end, 1L);
            }
        }
        return plan;
    }
}
~~~

With `firstId=1`, `lastId=11`, `gridSize=3`, the function returns `partition0=1..4`, `partition1=5..8`, `partition2=9..11`. Every ID belongs to exactly one range; sparse IDs still preserve non-overlap, though record counts per range can vary widely.

`gridSize` is a hint for **the number of work slices**, not automatic pod/consumer creation. With custom `Partitioner`s, actual returned partitions may differ from `gridSize`.

### 7.2. Worker Reader Taking Range from `StepExecutionContext`

~~~java
import javax.sql.DataSource;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean
@StepScope
public JdbcCursorItemReader<Long> transactionReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['minId']}") Long minId,
        @Value("#{stepExecutionContext['maxId']}") Long maxId) {

    if (minId == null || maxId == null || minId > maxId) {
        throw new IllegalArgumentException("Invalid partition context");
    }

    return new JdbcCursorItemReaderBuilder<Long>()
            .name("transactionRangeReader")
            .dataSource(dataSource)
            .sql("SELECT id FROM transactions "
               + "WHERE id >= ? AND id <= ? ORDER BY id")
            .preparedStatementSetter(ps -> {
                ps.setLong(1, minId);
                ps.setLong(2, maxId);
            })
            .rowMapper((rs, rowNum) -> rs.getLong("id"))
            .saveState(true)
            .build();
}
~~~

Each partition gets **its own reader target** because `@StepScope` instantiates beans per `StepExecution`. Stable `ORDER BY id` makes checkpoints meaningful. Pin a snapshot/cutoff and prevent writers from modifying the reader's filter criteria mid-run.

This example also highlights scope limits: if multiple threads process **the same `StepExecution`** in a multi-threaded step, `@StepScope` creates only one reader target for that execution; it does not automatically make a cursor thread-safe. Local/remote partitioning with separate `StepExecution`s typically isolates state more cleanly.

### 7.3. Configuration Pseudocode for Both Architectures

To avoid mixing APIs across major versions, the outline below shows **wiring order**, not copy-paste runnable Java:

~~~text
REMOTE STEP (Spring Batch 6.x):
  manager Job
    -> RemoteStep (logical step name, worker step name)
    -> MessagingTemplate / outbound request adapter
    -> broker
  worker service
    -> inbound message adapter
    -> StepExecutionRequestHandler + StepLocator
    -> worker Step execution
    -> shared JobRepository
  manager RemoteStep -> poll JobRepository -> result

REMOTE PARTITIONING (Spring Batch 5.x or 6.x):
  manager Job
    -> partition manager step
    -> Partitioner (N ExecutionContexts)
    -> RemotePartitioningManagerStepBuilder / partition handler
    -> broker: N StepExecutionRequests
  worker service
    -> inbound request adapter
    -> remote partition worker configuration / handler
    -> worker Step + @StepScope reader
    -> shared JobRepository
  manager -> aggregate status of N worker StepExecutions
~~~

In remote partitioning, the manager can receive a **reply channel** or monitor results via the metadata repository depending on configuration. With `RemoteStep` 6.x, the manager is designed to **poll status in `JobRepository`**, so do not blindly copy a mandatory reply queue from a remote partitioning example.

## 8. Comparing Lifecycle, Retry, and Restart

A distributed job faces at least two failure categories:

1. **Business failures:** SQL, file, API, validation, and transaction errors in the worker.
2. **Orchestration failures:** requests failing to reach workers, worker kills, broker reconnects, lost replies, or manager crashes.

### Remote Step

A remote step has **one logical step delegated to execute on a worker**. When the worker fails, Spring Batch uses metadata to detect execution state and decide restarts per the job/step lifecycle. Recovery details depend on how the worker saves checkpoints, `ItemStream`, transactions, and remote step timeouts.

If the worker committed data but the manager disconnected, **a manager timeout does not mean the worker failed to process**. Inspect `JobRepository`, worker logs, and side effects. Never dispatch a fresh request while the old execution may still be running.

### Partitioning

Each partition has its own `StepExecution`. When one partition fails, the manager identifies **which partitions** are incomplete; `COMPLETED` partitions are normally skipped on a normal restart when step configuration and metadata permit.

Checkpoints belong to each partition's context—for example, a reader reading `1..100000` has its own position independent of the reader for `100001..200000`. This reduces rework **when work is genuinely divisible**.

### Failure Scenario Table

| Incident | Remote step | Remote partitioning |
|---|---|---|
| Worker dies before starting | Check single-step status, delivery/timeout before redelivery | Identify unprocessed partition requests so another consumer can pick them up |
| Worker dies mid-chunk | Recover from the step's checkpoint if reader is restartable | Recover from that partition's checkpoint |
| Manager dies | Worker may still be running; prevent two managers from orchestrating together | Multiple partitions may be running; reconcile all executions before restart |
| Broker redelivers request | Risk of duplicate execution of logical step | Risk of two workers picking up the same partition |
| Worker commits data but ACK/reply is lost | Metadata may be complete even though manager hasn't seen it | Partition metadata may be complete even though aggregation missed the reply |
| One work unit is very slow | Single logical step is the bottleneck if internally sequential | Slowest partition dictates end time |
| Input changes on restart | Checkpoints may lose meaning | Partition ranges/manifests/cutoffs may no longer hold |

### Invariants to Preserve in Both Models

- Restart with the **same identifying `JobParameters`** for the failed `JobInstance`; generating a new `run.id` can turn it into a different job instance.
- Prevent two workers from causing side effects for the same execution on request redelivery or split-brain scenarios.
- Use `ItemStream` checkpoints with stable names; never rely on singleton fields in RAM to recover from JVM death.
- Source data/snapshots/cutoffs must support re-reading without skips or order shifts.
- Use idempotency keys, unique constraints, upserts, or transactional outboxes when side effects cross outside a single shared transaction.
- Use bounded retries with backoff; avoid all workers retrying simultaneously when DB/API is overloaded.

**Never promise exactly-once merely because Spring Batch has `JobRepository`.** Broker acknowledgments, metadata DB, business DB, and external APIs are usually not in a single atomic transaction. The system must be designed for safe re-execution.

## 9. Thread Safety: A Remote Step Is Not Automatically Safer

With remote step, the worker still runs reader/processor/writer inside the Spring Batch lifecycle. If the worker uses singletons with mutable state shared across executions or threads, race conditions remain a risk.

With partitioning, each `StepExecution` has its own context; `@StepScope` beans create per-partition reader targets. Yet singleton processors/writers or connection clients shared across partitions must still be audited for thread safety.

| Component | Risk | Recommended Design |
|---|---|---|
| `JdbcCursorItemReader`, `FlatFileItemReader` | Mutable cursor and read position | One instance per `StepExecution`, `@StepScope` in partitioning |
| `ItemProcessor` with a `currentItem` field | Field overwritten by another thread | Stateless processor, local variables, or proper bean scope |
| Writer with mutable `ArrayList` buffer | Concurrent add/clear, data loss | Stateless writer or per-execution buffer with clear transactions |
| `JobRepository` / connection pool | Locks, pending connections when many steps commit | Shared pool sized for concurrency; measure metadata bottlenecks |
| Raw JMS session / RabbitMQ channel | Unsafe if shared arbitrarily across threads | Use adapters/clients per contract and cap consumer concurrency |
| Singleton counter | One JVM may undercount; multiple JVMs do not share state | Count via `StepExecution`/metrics, aggregated per execution |

The goal is **splitting data cleanly and managing state**, not "adding as many threads as possible". Remote step isolates resources for one step; partitioning isolates and parallelizes data units, while both still depend on DB, broker, network, and downstream quotas.

## 10. Sizing: Partitions, Pods, and Throughput

Suppose there are `P=48` partitions, `N=6` worker pods, each handling up to `L=2` concurrent partitions. The maximum active partitions by scheduling is:

\[
C_{\mathrm{partition}} \le \min(P, N \times L) = \min(48,12)=12
\]

If each pod is restricted to **one** active execution at a time to avoid sharing a `Step` instance not designed for concurrency, the real ceiling drops to `6`. Increasing partition count does not create pods and does not guarantee higher throughput once the DB saturates.

For a single remote step, a high worker count **does not split one step into multiple executions**. Having many idle worker services waiting on requests only provides failover or serves **multiple independent jobs/steps**; it does not turn one run into 12 tasks.

### Simple Timing Models

For a step processing an entire dataset sequentially:

\[
T_{\mathrm{remoteStep}} \approx T_{\mathrm{dispatch}} +
T_{\mathrm{workerStep}} + T_{\mathrm{completion}}
\]

For partitioning with `P` slices and at most `C` running concurrently:

\[
T_{\mathrm{partition}} \gtrsim
T_{\mathrm{planning}} +
\max\left(
\frac{\sum_{i=1}^{P}T_i}{C},\;
\max_i T_i
\right)
\]

Both formulas are **illustrative estimates**: worker startup, network, DB contention, queue wait, skew, and aggregation can increase actual time. Never use them to commit SLAs without benchmarks.

Illustrative examples (not measurements from a real product):

| Model | Estimated Runtime | Conditions |
|---|---:|---|
| Sequential local step | 90 minutes | Data scanned sequentially on one worker |
| Single remote step | 91 minutes | Equivalent worker, plus dispatch/polling overhead |
| Remote step on stronger node | 50 minutes | Faster solely due to node resources/algorithm |
| 12 concurrent partitions | 16 minutes | Even input split, DB/I/O headroom, low overhead |
| 24 partitions with saturated DB | 20 minutes | DB contention rises, throughput drops vs. 12 |

### Cluster-Wide Connection Budget

If each worker pod has a JDBC pool max of `M` connections across `N` pods, maximum worker-to-DB connections approach `N × M`, excluding the manager, metadata DB, and other services. Monitor `active`, `idle`, `pending`, SQL latency, and lock wait. Never equate **pool max** with active connections, and never add pods just because worker CPU looks low.

## 11. Observability Matching the Work Unit Type

| Question | For remote step | For partitioning |
|---|---|---|
| Primary tracked unit | Logical remote step / worker execution | Each partition `StepExecution` plus manager step |
| Log correlation | `jobExecutionId`, `stepExecutionId`, worker instance, remote step name | Add `partitionName`, range/file/tenant, and consumer |
| Common bottlenecks | Slow single worker step, under-resourced node, dispatch/polling | Partition skew, queue wait, excessive connections, aggregation |
| Output checks | Step item counts and side effects | Per-partition aggregation and union/disjoint reconciliation |
| Alerts | Step timeout, lost worker heartbeat, or stagnant metadata | Abnormally slow partition, missing workers, DLQ, retry/rollback |

### Runbook: Manager Waits Too Long

1. Identify the exact model: waiting on **one remote step** or **N worker partition executions**?
2. Query `JobRepository` by `jobExecutionId` for status/timestamps of related `StepExecution`s.
3. Inspect request queue: pending/unacked messages, redeliveries, DLQ, and active consumer count.
4. Check worker logs, `stepExecutionId`, and latest checkpoint; do not re-dispatch if an old worker may still be running.
5. For a single remote step, check whether polling and timeout fit step duration. For partitioning, look at **the slowest partition** and item count skew across partitions.
6. Measure DB connection wait, SQL locks, broker latency, and CPU/GC before deciding to add workers.
7. On restart, keep identifying parameters and snapshots; then reconcile **business keys**, not only total item counts.

## 12. Decision Tree: Which Architecture to Choose?

~~~mermaid
flowchart TD
    Start[Need to scale or isolate a step] --> D{Need to move step<br/>to another process/machine?}
    D -->|No| P{Data splits into<br/>independent slices?}
    P -->|Yes| LP[Local partitioning]
    P -->|No| SE[Standard step or controlled multi-threaded step]
    D -->|Yes| R{Only need to move<br/>one logical step?}
    R -->|Yes| RS[Remote step<br/>Spring Batch 6.x]
    R -->|No| C{Can workers read<br/>data slices themselves?}
    C -->|Yes| RP[Remote partitioning]
    C -->|No| RC[Consider remote chunking<br/>manager reads and sends chunks]
~~~

The decision tree is a **starting hint**, not a substitute for benchmarking. Key points to guide decisions:

- **Remote step** fits steps with special placement, dependency, or isolation needs without clear data-splitting demands.
- **Local partitioning** fits when a single machine still has headroom; less network/broker complexity.
- **Remote partitioning** fits when datasets partition naturally, workers read/write their own slices, and horizontal scaling is needed.
- **Remote chunking** fits when the manager should retain reading responsibility and distribute chunks rather than having workers select slices. Account for reader bottlenecks and message payload cost.
- **Parallel steps/flows** fit when multiple **distinct, independent steps** exist, rather than partitions of one step.
- **Multi-threaded steps** fit only when reader/processor/writer and checkpoints tolerate concurrency within one `StepExecution`. `@StepScope` alone does not solve that concurrency.

**Do not choose distributed mechanisms when the bottleneck is the DB or a quota-limited API.** Optimizing SQL/indexes, contention, transaction duration, pools, and rate limits can matter more than adding managers/workers.

## 13. Operating Separate Manager/Worker Deployments

### A Common Topology

~~~text
Kubernetes Job: manager
  - JobLauncher, job flow, RemoteStep or partition manager step
  - JobRepository access
  - Request publisher, result-tracking mechanism

Kubernetes Deployment: worker
  - StepExecutionRequestHandler / remote worker configuration
  - Worker Step, reader/processor/writer
  - JobRepository and business data access
  - Consumer concurrency and graceful shutdown

Shared infrastructure:
  - Broker request queue (and reply queue when required by pattern)
  - Metadata database for JobRepository
  - Business DB/object storage
  - Logging, metrics, secrets, network policies
~~~

For worker services, prevent Spring Boot from auto-running entire jobs on startup if its sole role is handling remote requests; configure `spring.batch.job.enabled=false` when using Spring Boot auto-launch. This **does not replace** wiring the inbound adapter and real worker step.

### Deployment Failures to Test

- Manager Job restarts while old workers are still running.
- Worker pod receives `SIGTERM` then `SIGKILL` mid-chunk; configure grace periods and listener draining.
- Broker briefly disconnects and redelivers messages.
- Rolling update of manager/worker with incompatible versions.
- Worker lacks permissions to metadata DB or snapshot/object storage.
- Multiple concurrent jobs send requests to a shared queue, requiring proper correlation and concurrency limits.

A Kubernetes `backoffLimit` or CronJob `concurrencyPolicy` solves only part of orchestration. It **does not guarantee** `JobInstance` semantics, does not solve writer idempotency, and does not replace guards against two managers orchestrating the same execution.

## 14. Pre-Production Design Checklist

- [ ] Clarified whether the primary goal is **relocating a step** or **splitting data to run in parallel**.
- [ ] Selected APIs for Spring Batch 5.x/6.x; no 6.x `RemoteStep` calls in a 5.x project.
- [ ] If partitioning, partition plan is non-overlapping, has full coverage, and is restart-stable.
- [ ] If remote step, not expecting one request to create N partitions automatically.
- [ ] Manager/workers use compatible `JobRepository` and metadata schemas.
- [ ] `StepExecutionRequest`, worker step name, and transport/serializers are compatible.
- [ ] Message delivery, ACK/redelivery, reply/polling, and timeouts are explicitly designed.
- [ ] Stateful readers have proper `ItemStream` scope/lifecycle; mutable singleton state is removed or isolated.
- [ ] Writers/side effects are idempotent, including after crashes/retries/duplicate requests.
- [ ] Pools, CPU/RAM, IOPS, downstream quotas, and worker counts are bounded to budget.
- [ ] Execution-level logs/metrics/traces exist; for partitioning, per-partition ID/range/file is included.
- [ ] Tested worker crashes, lost replies, manager restarts, and mid-job worker upgrades.
- [ ] Reconciled counts **and business key sets** after recovery.

## 15. Hands-On Exercises

### Exercise 1 — Architecture Classification

For four requirements, pick an architecture and explain why: (a) rendering reports on a service with native libraries; (b) processing 12 million rows by ID range; (c) 200 independent files in object storage; (d) a downstream API capped at 100 requests/second. Name at least one risk and one metric to track for each choice.

### Exercise 2 — Calculating Concurrency Ceilings

The manager creates 36 partitions, with 5 worker pods, each allowing up to 2 concurrent executions. Calculate the ceiling of active partitions, how many partitions may wait, and compare with a single remote step. What happens if only one unsafe singleton `Step` is shared by multiple concurrent executions?

### Exercise 3 — Designing Restarts

A remote step wrote data before the manager timed out. In a second problem, 2 of 24 partitions `FAILED` and 22 `COMPLETED`. Write two separate runbooks specifying which metadata to inspect before re-dispatching and the conditions to preserve the `JobInstance`.

### Exercise 4 — Finding Partition Skew

Suppose four equal-width ID ranges contain 1 million, 1 million, 1 million, and 9 million records respectively. Why does total job time remain dominated by the last range? Redesign partitioning with a manifest or histogram so load balances evenly while boundaries stay stable across restarts.

### Exercise 5 — Controlled Benchmarking

Keep the snapshot fixed. Measure runtimes for a local step, a remote step on an equivalent machine, local partitioning, and remote partitioning at three worker levels. Collect `readCount`/`writeCount`, DB pool wait, CPU, queue age, partition durations, and business outcomes. Explain when distribution overhead outweighs benefits.

### Self-Check Questions

1. Why is a remote step not inherently remote partitioning?
2. When can a remote step be useful even without speeding up data processing?
3. What does a `Partitioner` produce, and why does worker count not dictate a partition's `ExecutionContext`?
4. Why does a manager timeout not prove the worker has not committed?
5. What changes when remote partitioning has 48 worker `StepExecution`s instead of one logical remote step?
6. Why does `@StepScope` isolate state across partitions yet fall short for a multi-threaded step sharing one `StepExecution`?
7. If the database is already out of connections, what happens if you add more workers?

## 16. Summary

**Remote step** and **partitioning** answer two distinct questions: **"Where should this step run?"** and **"Into how many independent slices can this step be divided?"**. Remote step in Spring Batch 6.x lets execution move to a worker process; partitioning splits data into worker `StepExecution`s running in one JVM or across middleware to multiple workers.

Choosing the right pattern requires examining **data shape, step dependencies, restartability, thread safety, actual bottlenecked resources, and distributed operational costs**. Regardless of pattern, a consistent `JobRepository`, stable inputs/cutoffs, idempotency, and per-execution observability form the foundation for safely scaling Spring Batch jobs.
