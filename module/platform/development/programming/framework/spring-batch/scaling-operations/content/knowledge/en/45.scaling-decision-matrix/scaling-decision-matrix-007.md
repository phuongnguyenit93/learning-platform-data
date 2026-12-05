# When to Use RemoteStep? Spring Batch Architecture Decision Matrix

## 1. A Decision Problem, Not Just Picking an API

The **SPRING_BATCH_SCALING_OPERATIONS** module focuses on scaling Spring Batch for high-volume workloads via **multi-threaded steps**, **parallel steps**, **partitioning**, and distributed models; it also teaches how to measure bottlenecks, ensure thread safety, handle retries/restarts, operate jobs reliably, and choose architectures matched to real resource budgets.

In the **Scaling Decision Matrix** chapter, the question **"When to use RemoteStep?"** has a pragmatic meaning: *when should a remote worker process execute a unit of work at the Step/`StepExecution` level instead of keeping everything inside the manager's JVM?*

The term **RemoteStep** in this lesson is used as an architectural label for a **remotely executed step**. Do not assume every Spring Batch version provides an API or bean literally named `RemoteStep`, or that this label equates to every broker-based pattern. The concrete implementation depends on your Spring Batch / Spring Batch Integration version and messaging system. The standard model for delegating **a worker `StepExecution`** to another process is **remote partitioning**; some systems build custom step-delegation mechanisms in an external orchestration layer.

**Core rule:** choose remote execution when the gains from **resource isolation, independent deployment, and multi-process/multi-node concurrency** outweigh the **costs of distribution, coordination, networking, metadata, retries, monitoring, and operations**. Never use RemoteStep merely because a job runs slowly.

After this lesson, you will be able to:

- Distinguish remote step execution from multi-threaded steps, parallel steps, local partitioning, and remote chunking.
- Read the decision matrix by data size, bottleneck type, isolation needs, and restart requirements.
- Budget threads, JDBC connections, broker queues, `JobRepository` load, and dispatch overhead.
- Design experiments proving real benefit instead of extrapolating from worker count.
- Recognize scenarios where you should **not** distribute and propose simpler optimizations.

## 2. RemoteStep in the Spring Batch Context

In a Spring Batch job, a **Job** comprises one or more **Step**s. A Step can read, process, and write in chunks or execute a tasklet. When moving a step's work to a worker process:

1. The **Manager** determines which step or partition needs to run and persists/queries progress through `JobRepository`.
2. A **coordination channel** sends requests to workers—commonly a message broker when using remote partitioning with Spring Batch Integration.
3. A **Worker** receives the request, initializes the matching worker step using the required identifiers/`ExecutionContext`, executes it, and records status and sends replies per the protocol.
4. The **Manager** aggregates outcomes and decides the Job's next step.

~~~mermaid
flowchart LR
    J[Job / manager step] --> P[Partitioner / dispatcher]
    P --> Q[(Request channel / broker)]
    Q --> WA[Worker A: StepExecution]
    Q --> WB[Worker B: StepExecution]
    Q --> WC[Worker C: StepExecution]
    WA --> R[(Reply channel)]
    WB --> R
    WC --> R
    R --> J
    J --- B[(Shared JobRepository)]
    WA --- B
    WB --- B
    WC --- B
~~~

The diagram illustrates **remote partitioning**: the manager splits work into partitions, each worker runs its corresponding `StepExecution`, and in the standard model both manager and workers access a **logically shared `JobRepository`**. Request/reply messages handle coordination, while durable state lives in the metadata repository.

**Do not confuse with remote chunking:** In remote chunking, the manager typically **reads and builds chunks** itself, ships items to workers to process/write, and collects chunk responses. That distributes work at the **chunk and item-payload level**, rather than delegating an entire `StepExecution` to a worker. Confusing the two models causes misjudgments around data locality, bandwidth, transaction semantics, and restart ownership.

**Do not confuse with launching an independent Job on another host:** Calling a REST API to launch a separate Job on a worker creates a different orchestration and `JobInstance` identity model. That is not automatically remote partitioning or a unified `JobRepository`; you must design an explicit contract if taking that route.

## 3. Comparing Alternatives Before Choosing RemoteStep

| Model | Parallel unit | Where does it run? | Suitable when | Watch out for |
|---|---|---|---|---|
| **Single-thread step** | One sequential Step | One JVM | Small data, simple logic, baseline | Throughput capped by one thread |
| **Multi-threaded step** | Multiple tasks/chunks in one Step | One JVM | Parallelizable data, concurrency-safe reader/writer | Stateful readers, item ordering, single-`StepExecution` contention |
| **Parallel steps** | Multiple independent Steps/flows | One JVM (typically) | Loosely coupled job branches | Total CPU/JDBC budget, branch failures, result merging |
| **Local partitioning** | Multiple worker `StepExecution`s | One JVM | Clearly partitionable data without needing multiple processes | Shared heap, CPU, and resource limits of one process |
| **Remote partitioning / remote worker step** | One `StepExecution` per partition | Multiple JVMs/nodes | Need horizontal scale, data locality, or worker-level fault isolation | Broker, shared metadata, idempotency, deployment compatibility |
| **Remote chunking** | Chunks/items | Manager and workers | Manager centralizes reading; workers focus on processing/writing | Large network payloads, deserialization, per-chunk retries |
| **Scheduler-orchestrated independent Jobs** | Separate `JobInstance`s | Multiple services/nodes | Jobs with independent lifecycles and business boundaries | Do not confuse with a `StepExecution` inside one shared Job |

The typical evaluation order is **measure baseline → optimize queries/I/O/chunks → test local concurrency → partition data → evaluate remote execution**. This is a risk-reduction sequence, **not a rigid rule**: environments with pre-existing remote worker pools or strict isolation mandates may need remote execution from the start.

## 4. Signals That RemoteStep Is Worth Considering

### 4.1. One JVM Lacks Resources While Multiple Nodes Have Headroom

The job has been benchmarked and proven to have substantial parallelizable work; a single JVM hits **CPU quota**, heap, or process limits, while other workers have independent compute. Distributing partitions across workers expands total capacity.

Prerequisite: data slices are sufficiently independent; no single shared lock or database query forces everything into a single queue. **More workers cannot fix a locked database, an API capped at 100 RPS, or a single sequential reader.**

### 4.2. Data Partitions Cleanly

Data can be sliced by key range, hash, tenant, date, file, or bucket such that each partition:

- Has **non-overlapping** scope, or has duplicate-write protection.
- Carries roughly balanced work or has a plan to handle **skew**.
- Uses an independent reader/writer per `StepExecution` with well-defined checkpoint/restart behavior.
- Can retry independently without causing unintended side effects on other partitions.

If partitions contend on the same data rows, all remote gains can turn into lock contention and deadlocks.

### 4.3. Need to Isolate Lifecycle, Dependencies, or Blast Radius

Workers may require heavy image/file libraries, native dependencies, or CPU-intensive workloads while the manager focuses on orchestration. Running workers in a separate pod/container pool allows tailored **CPU/RAM limits, autoscaling, releases, and alerts**.

Process separation can reduce the impact of a worker OOM on the manager, yet it **does not automatically isolate the entire system**: workers can still fill up the broker, exhaust JDBC connections, or overload the shared `JobRepository`.

### 4.4. Need Controlled Worker Scaling by Backlog

When work arrives in bursts and processing lasts long enough, remote workers can scale out within resource bounds and scale down once drained. Measure **worker startup time**, handshakes, warm-up, dispatch latency, and drain capability; never assume autoscaling reacts fast enough for a job lasting only a few seconds.

### 4.5. Need Processing Close to Where Data Lives

If each worker reads from a nearby shard, storage zone, or file set, remote partitioning avoids funneling raw data through the manager. Conversely, if every worker still pulls the same data across the network from one central database, data locality may offer no benefit.

## 5. Signals to Avoid RemoteStep

| Scenario | Why remote is usually unsuitable yet | Try first |
|---|---|---|
| Short job, lasting seconds or a few hundred items | Broker, startup, scheduling, and metadata costs can outweigh the work | Single-thread, batch I/O, chunk tuning |
| CPU is idle while DB hits max connections/lock waits | Adding workers increases pressure on the bottleneck | Indexes/queries/transactions, connection budgeting |
| Writer must update a single shared record/lock | Scaling raises contention and deadlock risk | Partition write targets, reduce locks, serialize mandatory sections |
| Reader depends on a single unsplittable cursor/state | Partitions are not independent, restarts get messy | Design partitioner and restartable reader first |
| Task requires strict global ordering across all records | Independent workers can reorder execution | Design per-key/bucket ordering or keep serial |
| Lacks idempotency or reliable checkpoints | Retries/redeliveries risk lost or duplicate data | Fix transaction boundaries and writer first |
| Requires ACID transactions across multiple workers/DBs | No default distributed transaction spans the broker | Review business/saga boundaries; avoid arbitrary distribution |
| Cannot operate brokers, certs, DLQs, and tracing | Hard to debug stuck jobs or bad replays | Strengthen ops foundation or prefer local partitioning |
| Only need distinct processing branches in one JVM | Independent steps fit parallel steps better | Parallel flows/steps |
| Need to ship items over the network from one central reader | Remote chunking may match the problem closer | Compare remote chunking and partitioning via PoC |

A very useful sanity check: **"If we add two more workers, which system limit actually expands?"** If the answer is merely "more threads" while the DB, broker, or data source is already saturated, RemoteStep may slow things down.

## 6. Decision Matrix: Mandatory Gates and Scoring Criteria

First verify the **elimination gates**; only then compare relative benefits.

| Gate | What must be proven? | If unmet |
|---|---|---|
| **G1 — Partition correctness** | Crisp partition bounds, zero overlaps/gaps, verifiable reconciliation | Do not deploy remote partitioning |
| **G2 — Restart & idempotency** | Rerunning a partition/chunk neither drops nor duplicates side effects | Redesign error handling first |
| **G3 — Shared state contract** | `JobRepository`, step names, `ExecutionContext`, and manager/worker versions are compatible | Block deploy / add contract tests |
| **G4 — Resource budget** | CPU/RAM, total JDBC connections, broker, and DB support target concurrency | Lower concurrency / resize infrastructure |
| **G5 — Observability** | End-to-end tracing across job/step/partition/messages, alerts, recovery runbooks | Not ready for production scale |
| **G6 — Security & ops** | Worker identity, transport TLS/mTLS, broker ACLs, secret rotation, runbooks | Mature platform or keep simpler topology |

**Passing every gate does not automatically mean you must adopt RemoteStep.** Once the system is safe to test remote execution, your team can score selection criteria on a **team-defined 0–2 scale**:

| Criterion | 0 points | 1 point | 2 points |
|---|---|---|---|
| Single-JVM resources | Ample headroom | Near limit | Measured hitting limit |
| Partition independence | Hard to split | Splittable with high skew | Crisp split, minimal coupling |
| Downstream scalability | Saturated | Limited headroom | Clear resource budget |
| Fault isolation value | Unnecessary | Helpful | Critical operational requirement |
| Deployment isolation value | None | Some distinct dependencies | Workers need separate lifecycle/resources |
| Work duration | Very short | Moderate | Long enough to amortize overhead |

A total score from 0 to 12 is **not a Spring Batch standard** and should never act as a rigid automated threshold. Use scoring to make trade-offs explicit, then let a **PoC and benchmark** decide: failing a single gate vetoes the option even with a high total score.

## 7. Quantifying Speedup: Do Not Count Workers as Throughput

A simple timing model for a job with `N` partitions and `k` workers is:

~~~text
T_remote ≈ T_dispatch + T_queue_wait
           + T_slowest_wave_of_partitions
           + T_aggregate + T_recovery_overhead

T_local  ≈ T_processing_local + T_local_scheduling

Speedup = T_local / T_remote
~~~

**`T_slowest_wave_of_partitions`** cannot always be simplified to total work divided by `k` because tasks vary in duration. Partition skew, retries, or one lagging worker often dictate the critical path. Dispatch, queueing, and aggregation overhead depend on your specific broker, `JobRepository`, and code; they must be measured.

Apply **Amdahl's Law** as a theoretical upper-bound check: if `p` is the parallelizable fraction, scaling to `k` processing units gives:

~~~text
Speedup_max ≈ 1 / ((1 - p) + p / k)
~~~

Suppose 80% of runtime is parallelizable while 20% goes to reading metadata, preparing/writing final outputs, or sequential stages. With 8 workers, the ideal ceiling is roughly **3.33x**, before network and coordination overhead. You cannot claim "8 workers = 8x faster."

### 7.1. Database Budget

Suppose there are 1 manager and 10 workers; each worker sets JDBC max pool size = 8 and the manager sets 6. **Potential** connections total `10 × 8 + 6 = 86`. You must also reserve capacity for other applications, the metadata repository, monitoring, and actual DB limits. If the database permits only 70 connections for this workload, revisit the sizing before scaling out; queueing or retries do not expand quotas.

Maximum pool size **does not equal active connections at every instant**. Measure `active`, `idle`, `pending`, connection acquisition latency, and lock waits to see whether worker CPU, network, or the database is actually limiting throughput.

### 7.2. Messaging and JobRepository Budget

- **Broker throughput:** messages/sec, request/reply latency, consumer lag, unacked/prefetch, DLQ rates.
- **Metadata write rate:** `StepExecution`/`JobExecution` update frequency, lock waits, optimistic locking conflicts.
- **Executor backlog:** active tasks, queue depth, queue wait; avoid unbounded queues that "hold every request."
- **Recovery cost:** restart time, retry/replay frequency, and post-commit reconciliation duration.

A system can scale CPU cleanly yet fail to scale **`JobRepository`** if tiny partitions generate excessive metadata updates. Conversely, huge partitions cause skew and slow failure recovery.

## 8. Designing the Contract for a Remotely Executed Step

Before writing code, define **who owns state, who dispatches work, and which step workers execute**. In typical remote partitioning:

| Component | Responsibility | Contract to verify |
|---|---|---|
| Manager partitioner | Splits data into partitions | No gaps/overlaps, stable `ExecutionContext` keys |
| Manager step | Creates/coordinates worker `StepExecution`s | Job/step names, correlation, matching `JobRepository` |
| Request transport | Ships requests to workers | Destinations, serializers, retries, TLS/ACLs, overload |
| Worker step | Reads partition context, executes, updates metadata | Step name, reader/writer, transactions, idempotency |
| Reply transport | Sends status back to manager | Correlation, timeouts, redeliveries, recovery rules |
| Shared `JobRepository` | Stores `JobInstance`, `JobExecution`, `StepExecution`, `ExecutionContext` | Schema/serializers, isolation, DB privileges, restart compatibility |

Example **application-defined partition contract**:

~~~yaml
topology: remote-partitioning
workerStepName: importWorkerStep
partitionContract: import-by-id-range-v1
contextKeys:
  lowerInclusive: minId
  upperExclusive: endIdExclusive
requestChannel: import.partition.request
replyChannel: import.partition.reply
metadataStore: shared-job-repository
~~~

The YAML above is **contract documentation**, not properties read natively by Spring Batch. In application code, manager and workers must agree that `minId` is inclusive and `endIdExclusive` is exclusive. If a release alters keys or semantics, older workers can misprocess partitions already sitting on the broker.

### 8.1. Worker Step Implementation Example (Spring Batch 5.x Style)

Inside the worker JVM, a chunk-processing **Step bean** can look like:

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
class ImportWorkerStepConfiguration {

    @Bean
    Step importWorkerStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ItemReader<Long> partitionReader,
            ItemProcessor<Long, Long> processor,
            ItemWriter<Long> writer) {
        return new StepBuilder("importWorkerStep", jobRepository)
            .<Long, Long>chunk(200, transactionManager)
            .reader(partitionReader)
            .processor(processor)
            .writer(writer)
            .build();
    }
}
~~~

This snippet is a **worker Step skeleton**—it does **not** configure the manager, broker, request/reply flows, or partition-aware reader; copying it alone does not produce remote partitioning. The application must supply a `partitionReader` reading each `StepExecution`'s `ExecutionContext` (typically step-scoped), `processor`, `writer`, and version-appropriate remote partitioning wiring. Never turn a stateful `ItemReader` into a singleton shared across `StepExecution`s without an explicit safety strategy.

### 8.2. Where Does the Data Flow?

In **remote partitioning**, the manager can dispatch only *partition identifiers* while workers read the data source directly. If you must push millions of items through the manager to workers, data locality benefits vanish; compare against **remote chunking** instead.

Note: **partition context is not necessarily the raw message payload in every setup.** A standard model persists `ExecutionContext` in `JobRepository` and sends a `StepExecutionRequest` containing identity keys; workers load the corresponding state from metadata.

## 9. Picking a Partitioning Strategy That Makes Remote Effective

| Splitting method | Pros | Key risks |
|---|---|---|
| **ID range** | Index-friendly queries, simple checkpoints | Sparse IDs, skew, inclusive/exclusive mistakes |
| **Hash bucket** | Better balance for wide key distributions | Hash predicates may miss expected indexes |
| **By tenant** | Isolates workload/ACLs, easy reconciliation | Huge tenants dominate runtime |
| **By file** | Artifact-level slicing and retries | Uneven file sizes, atomic output, storage permissions |
| **By date/hour** | Matches event/log data and partitioned storage | Timezones, boundaries, peak-day skew |
| **By shard** | Exploits locality, cuts data movement | Uneven shard capacity, connection caps |

Example non-overlapping range query (assuming compatible column types and indexes):

~~~sql
SELECT id, amount, status
FROM payment_event
WHERE id >= :minId
  AND id < :endIdExclusive
ORDER BY id;
~~~

Intervals `[0, 1000)`, `[1000, 2000)`, and `[2000, 3000)` never overlap when the reader respects the bounds. Still, uneven ID density can make one partition read millions of rows while another finds only a few hundred. Measure **per-partition item counts and durations**, not just total job time.

When the source mutates while the job runs, define **snapshots/cutoffs**, transactional consistency, and handling of new rows. Mathematically disjoint partitions do not guarantee consistent scans across workers running at different times.

## 10. Retry, Restart, and Correctness Determine RemoteStep Viability

In distributed architectures, failures can occur **between two partially completed steps**:

1. Manager creates `StepExecution`, yet the request is not published to the broker.
2. Broker holds the request, yet no worker receives or acks it.
3. Worker processes and **commits business data**, then fails before updating `StepExecution` or sending the reply.
4. Worker updates metadata, yet the reply is lost or the manager crashes.
5. A worker re-receives an old request after a deploy, reconnect, or retry.

No single built-in ACID transaction spans **broker + `JobRepository` + business DB + external APIs**. Therefore, the crux of RemoteStep is not merely retrying, but **retrying while keeping data accurate**.

| Failure case | What to analyze | Safe action |
|---|---|---|
| Worker dies before commit | Did the transaction roll back? Will the message redeliver? | Recover via `StepExecution`/checkpoint and broker policy |
| Worker commits, reply is lost | Side effects already exist even though manager missed `COMPLETED` | Reconcile state, idempotent writer, no blind replays |
| `JobRepository` temporarily unavailable | How far did the worker get? Which phase failed metadata update? | Restore DB, classify state before restarting |
| `ExecutionContext` serializer mismatch | Can new workers read old checkpoints? | Contract tests / controlled migrations |
| Overlapping partitions | Are there unique business keys or deduplication rules? | Fix partitioner and reconcile; never just add workers |
| Retry storm during broker/DB outage | Are requests/redeliveries spiking load? | Backoff, jitter, capped attempts, admission control |
| Manager shows `STARTED` after crash | Are workers actually still running or messages in-flight? | Inspect processes, metadata, and broker before recovering |

**Restart** must rely on the **exact `JobInstance` via identifying `JobParameters`**, `JobExecution`/`StepExecution` state, `ExecutionContext`, and reader/writer behavior. Creating new `JobParameters` just to rerun creates a **new `JobInstance`**, not a restart of the failed run. Never manually run `UPDATE BATCH_STEP_EXECUTION SET STATUS='COMPLETED'` or bypass metadata versions to "unstick" a job.

### 10.1. Minimum Idempotency Policy

- Use **stable business keys** on outputs to prevent duplicate rows if a partition reruns.
- Prefer repeatable writes like **UPSERT**, or deduplication/outbox tables when side effects are asynchronous.
- Separate **transient retryable errors** (timeouts) from incompatible schema/protocol errors (poison messages).
- Define one owner for retries—broker, manager, worker, or job restart—to avoid stacked retries multiplying execution attempts.
- Implement **data reconciliation** instead of relying solely on `JobExecution` reporting `COMPLETED`.

## 11. Thread Safety When Offloading Steps to Workers

Moving to remote execution does not automatically fix reader/processor/writer thread-safety bugs. In remote partitioning, each partition typically gets its own `StepExecution`, isolating per-partition reader state; however, if **a single worker JVM** also uses a `TaskExecutor` for concurrent chunks or shares singleton beans across partitions, concurrency hazards still apply.

Items to verify:

- Are reader cursors, buffers, and checkpoints owned per **`StepExecution`** and restart-safe?
- How many partitions run inside one worker process? Do they accidentally share mutable singleton state?
- Does the writer require write ordering, shared locks/counters, or the manager's transaction?
- Does the processor hold non-thread-safe caches or mutable fields?
- Are components reading partition parameters properly `@StepScope`d? `@StepScope` does **not** create a separate instance per thread within the same `StepExecution`.

If business rules demand global ordering or cross-item transactions, remote fan-out creates consistency challenges. Partitioning by key can preserve **per-key** ordering, provided you explicitly document that ordering **across keys** is not guaranteed.

## 12. Compatibility, Security, and Multi-Version Deployments

When manager and workers run separate artifacts, simultaneous deploys or rolling upgrades create a **cross-process protocol**. Before allowing old and new versions on the same queue, verify:

| Layer | Requirement |
|---|---|
| Spring Batch / Integration | Dependency versions and message types tested for compatibility |
| Step & partition contract | Step names and `ExecutionContext` keys/types/semantics match |
| `JobRepository` | Shared schema, serializers, transactions, and metadata versions align |
| Messaging | Request/reply destinations, correlation IDs, serializers, and retry/ack rules are clear |
| Security | Per-transport TLS/mTLS, broker account/ACLs, secret handling |
| Deployment | Drain, canary, rollback, and backlog handling plans exist |

With broker-based remote partitioning, **mTLS between manager and broker** and **mTLS between worker and broker** are two separate connections. They do not authenticate manager and worker directly to each other or govern `JobRepository` access. The DB also requires independent TLS, identity, secrets, and least-privilege permissions.

A **mixed-version rollout** is only safe when contract tests cover both A-manager/B-worker and B-manager/A-worker, or when routing isolates version cohorts. Without that proof, quiesce/drain older workloads before upgrading workers or manager.

## 13. Monitoring RemoteStep with Actionable Metrics

Watching **READY pod counts** or **online workers** alone cannot tell whether distribution is helping. Collect metrics across manager, broker, workers, `JobRepository`, and downstream:

| Layer | Metrics | Operational question |
|---|---|---|
| Job/manager | Job duration, step duration, partition count, failed/restarted runs | Is the job finishing accurately and faster end-to-end? |
| Partition | Duration p50/p95/p99, items/partition, skew ratio | Which worker lags, and is data balanced? |
| Broker | Request/reply latency, queue depth, consumer lag, unacked, DLQ | Are workers scarce or is traffic stuck in messaging? |
| Worker | Active executor threads, CPU, heap/GC, task throughput | Do workers have headroom, or are queues unbounded? |
| JDBC pool | Active, idle, pending, acquisition latency | Are we starving connections while scaling? |
| Database | Query p95, lock waits, transaction duration, I/O/CPU | Is a shared bottleneck making extra workers useless? |
| Reliability | Retries/redeliveries, idempotency conflicts, restart duration | Is speed coming at the expense of duplicates or downtime? |

Logs and traces should carry `jobExecutionId`, `stepExecutionId`, `partitionName`, worker instance/release, and `messageId`/correlation when available. In broker-based remote partitioning, a **reply timeout** can mean an idle backlog, a worker waiting on DB locks, a broker outage, or a message-contract mismatch; never reflexively diagnose it as a CPU problem.

### Three Decision Metrics After Benchmarking

1. **End-to-end duration:** time from job launch until both status and business outputs are verified.
2. **Cost per completed record/job:** total CPU, RAM, DB, broker, and operational overhead relative to real throughput.
3. **Recovery objective:** time to detect failures, recover, and reconcile after a worker/manager crash.

A "20% faster" result may not be worth adopting if it doubles DB connections, spikes operational cost, or fails recovery objectives.

## 14. Typical Selection Scenarios

### Scenario A — Importing 20 Million Records, CPU-Bound

The source splits cleanly by ID range, the processor is CPU-heavy, and a single JVM hits its CPU quota; the database still has IOPS and connection headroom; the writer supports idempotent UPSERTs. With 16 partitions and horizontally scaled workers, **remote partitioning is a strong candidate**.

Verify: partition skew, total connections, throughput scaling per worker count, actual worker CPU utilization, metadata write rates, and per-partition restartability. Never assume 16 partitions require 16 workers.

### Scenario B — 2,000-Item Job Calling a Partner API Capped at 50 req/s

API latency is the bottleneck and the partner enforces a global rate limit. Adding remote workers only increases `429` errors and timeouts. **Prioritize rate limiting, batching if the API supports it, retry/backoff, and concurrency caps**, instead of adding RemoteStep.

Remote workers might still be warranted to isolate credentials, networks, or security domains, but evaluate that separately—it will not make the API faster.

### Scenario C — Four Independent Processing Branches

A job has independent data normalization, report export, reconciliation, and index-building steps, each fitting within one JVM's resources. **Parallel steps** are likely simpler than remote partitioning because they avoid running a broker for each `StepExecution`.

If each branch needs different containers, resources, and independent release cycles, consider dedicated job orchestration or explicit remote execution rather than forcing every step into a partitioner.

### Scenario D — 500 Large Files Already on Storage Shards

Each file processes independently, workers sit close to storage shards, and outputs are uniquely keyed per file. **Remote partitioning by file/shard** scales horizontally while reducing network transfer through the manager.

Before committing, verify file-size skew, storage permissions per worker, atomic outputs, failed-file handling, and duplicate-free retries.

### Scenario E — Shared Table Row Locks When Adding Workers

All partitions update one shared summary row; scaling from 4 to 24 workers raises lock waits and cuts throughput. **Do not try to solve this by adding RemoteStep workers.** Redesign aggregation, reduce transaction contention, or move aggregation to a dedicated downstream step.

### Scenario F — Manager Reads Data, Workers Only Process Content

A single reader must run on the manager due to source connectivity constraints, and items serialize safely. Workers handle heavy CPU work and write idempotently. **Remote chunking** may fit better than remote partitioning, provided you measure payload size, bandwidth, serialization cost, and transaction boundaries.

## 15. PoC Process Before Choosing RemoteStep

A meaningful PoC does not merely prove "workers run"—it answers **is it faster and more reliable at an acceptable cost?**

1. **Pick a representative dataset:** include large/small records, uneven key distributions, bad records, retry paths, and reconciliation checks.
2. **Measure the baseline:** single-thread or sensible local partitioning under the same resource limits; record p95 chunk latency, DB latency, CPU/heap, and job duration.
3. **Lock down the partition contract:** keys, inclusive/exclusive semantics, checkpoints, idempotency, step names, `JobRepository`, and message protocol.
4. **Test remote across levels:** e.g., 2, 4, 8, and 16 workers while keeping dataset, DB quotas, and broker config constant for fair comparison.
5. **Measure every layer:** job duration, partition skew, broker lag, DB locks, total JDBC pending, and aggregate CPU/heap.
6. **Inject controlled failures:** kill a worker mid-transaction, drop replies, restart the manager, induce brief DB/broker blips. Verify recovery.
7. **Reconcile:** record counts, unique keys, business totals, file/message side effects, and commit/restart counts.
8. **Synthesize:** speedup, backlog drain time, cost/capacity, failure recovery, and release/observability complexity.

### Hypothetical PoC Results Table

The figures below are **illustrative only**, not an actual Spring Batch benchmark:

| Architecture | Concurrent workers | Job duration | Peak DB connections | Errors/retries | Notes |
|---|---:|---:|---:|---|---|
| Single-thread | 1 | 120 min | 4 | 0 | Baseline |
| Local partitioning | 4 | 42 min | 12 | 0 | Clear speedup, minimal components |
| Remote partitioning | 4 | 44 min | 16 | 0 | Overhead not yet amortized |
| Remote partitioning | 8 | 26 min | 30 | 1 safe retry | Strong candidate |
| Remote partitioning | 16 | 24 min | 58 | Lock waits rising | Low marginal gain, DB strained |

In this example, **8 remote workers** may be worth considering because it significantly beats local partitioning; 16 workers add little speedup while consuming far more connections and triggering lock waits. If the business does not strictly need completion under 30 minutes, local partitioning remains the more economical choice.

### Minimum PASS Criteria

- Job completes faster than baseline by an **agreed target margin**, consistently rather than in one lucky run.
- Output data matches baseline with zero missing or duplicate records across worker crashes and restarts.
- Broker, `JobRepository`, and database stay within CPU, connection, lock-wait, and backlog thresholds.
- Team can operate rollouts, rollbacks, draining, and end-to-end failure troubleshooting.
- Implementation, monitoring, and recovery costs align with SLA and team capacity.

## 16. Safe RemoteStep Rollout Plan

If the PoC passes, roll out in structured stages:

1. **Split artifacts clearly:** manager and workers have distinct images, runtime/dependencies, resource limits, and service identities.
2. **Verify compatibility:** matching `StepExecution`/`ExecutionContext` contracts, `JobRepository` schema, request/reply payloads, and serializers; pin versions if rolling upgrades are unsupported.
3. **Set guardrails:** cap concurrent jobs, worker concurrency, consumer prefetch, queue capacity, JDBC pools, and retry attempts.
4. **Configure security:** per-hop TLS/mTLS, broker read/write ACLs, least-privilege DB roles, and secret rotation.
5. **Canary with small partitions:** verify end-to-end dispatch → worker → reply → metadata and output reconciliation.
6. **Scale workers by thresholds:** monitor throughput alongside p95/p99 partition duration, DB contention, broker lag, and resource draw.
7. **Prepare rollback:** handle in-flight jobs and queued messages, backward-readability of contexts, and draining queues rather than deleting them.
8. **Run periodic operations:** refine alerts, ownership, restart drills, and periodic cost/throughput reviews.

If manager and worker versions are incompatible, **never** let both releases consume the same request queue arbitrarily. Drain/quiesce first or isolate routing by version after contract testing. Rolling back a container image does not undo metadata or side effects already written by the newer release.

## 17. Anti-Patterns When Choosing RemoteStep

| Anti-pattern | Harm | Replace with |
|---|---|---|
| "Job is slow, add remote workers" | DB/API bottleneck stays intact while connections and locks spike | Profile and benchmark first |
| Creating huge numbers of tiny partitions | Metadata overhead, broker traffic, and scheduling explode | Size partitions to match workload |
| One massive partition while others sit empty | Tail latency dominated by skew | Split by actual work volume; dynamic distribution if fit |
| Unbounded manager/worker queues | Backlog, memory, and queue wait bloat | Bounded queues, admission control, rate limits |
| Sharing a mutable reader across worker threads | Lost order, corrupted checkpoints, duplicates | Scoped readers, isolated partition state |
| Treating reply messages as the sole source of truth | Lost replies mislead manager state | Verify `JobRepository` and recovery policy |
| Assuming exactly-once just because Spring Batch is used | Redelivery after commit causes duplicate writes | Idempotent writes and reconciliation |
| Mixing untested manager/worker versions | Deserialization failures or unreadable contexts | Contract tests and versioned routing |
| Raising JDBC pool on every replica without summing | Exhausts DB connections and causes lock waits | Cluster-wide resource budgeting |
| Auto-restarting immediately when a worker drops contact | Old worker may still run and overlap | Check in-flight/metadata and use fencing/leases if needed |
| Using remote chunking with huge item payloads | Broker and network become the bottleneck | Consider remote partitioning so workers read near data |

## 18. Exercise: Building an Evidence-Based Architecture Decision

**Scenario:** An end-of-day job processes 12 million transactions and currently runs in 150 minutes. A single 8-vCPU JVM runs at ~90% CPU, while the database sits at 50–60% I/O with a 100-connection quota system-wide. Data splits by time window, though unevenly (one window holds 45% of transactions). Management wants runtime under 45 minutes and is eyeing 12 remote workers.

Build the decision table:

1. Identify the **sequential stages** and metrics needed to estimate speedup bounds.
2. Compare multi-threaded step, local partitioning, and remote partitioning; list at least three hypotheses to test.
3. Design partitions so the 45% window does not stall the entire job on one worker.
4. Calculate the **potential** JDBC budget with pool size 8 per worker and 6 on the manager; explain why `12 × 8 + 6 = 102` already exceeds the 100-connection quota before counting other apps.
5. Propose a PoC workload at 4/8/12 workers holding dataset and DB quotas fixed, measuring cost, throughput, and lock waits.
6. Simulate a worker crashing after writing 70% of a partition, losing its reply, and broker redelivery; detail safeguards against duplicate output.
7. Propose rollout, version compatibility, and rollback handling for `JobRepository`, `ExecutionContext`, and in-flight requests/replies.

### Self-Check Questions

- Through what mechanism in remote partitioning can a Step run on a different JVM while still belonging to the same `JobInstance`?
- What is the single most important difference between **remote partitioning** and **remote chunking**?
- Why doesn't 16 workers guarantee a 16x speedup?
- When manager CPU is low but worker JDBC pending is high, will adding workers help?
- Why can partition fan-out fail when global ordering is required?
- Under what conditions does **keeping local partitioning** make more sense even if a remote PoC runs just as fast?
- Why can't you claim a "safe rollback" if the older build cannot read an `ExecutionContext` written by the newer build?

## 19. Quick Decision Checklist

- [ ] Measured bottlenecks and identified which resource actually expands when moving the Step to remote workers.
- [ ] Data splits into partitions without overlaps or gaps, with skew handling and proper snapshots/cutoffs.
- [ ] Readers/writers are properly scoped, thread-safe for the execution model, and backed by checkpoints/idempotency.
- [ ] Compared single-thread, multi-thread/parallel/local partitioning, and remote partitioning/remote chunking.
- [ ] Cluster-wide CPU/RAM/JDBC connections fit within real broker/DB/API capacity.
- [ ] Shared `JobRepository` or orchestration contract exists, with manager/worker compatibility tested.
- [ ] Bounded queues, retry/backoff, DLQ/recovery policy, and deployment draining are in place.
- [ ] Per-transport TLS/mTLS/ACLs, secret management, and least-privilege worker/DB access are configured.
- [ ] End-to-end metrics, `JobExecution`/`StepExecution` correlation, and backlog/timeout alerts are active.
- [ ] PoC proves speedup, data correctness across failures, and acceptable operational cost.

## 20. Conclusion

**Use RemoteStep when you need to scale or isolate execution of a `StepExecution` across multiple processes and have proven the work can be distributed safely.** In Spring Batch, **remote partitioning** is the canonical pattern for delegating partition/worker steps across JVM boundaries; **remote chunking** fits a different problem where items/chunks are shipped to workers. If the bottleneck is a database, a rate-limited API, sequential logic, or inseparable transactions/ordering, going remote rarely helps and often makes operations harder. Sound decisions come from a **criteria matrix, end-to-end measurements, resource budgets, restart/idempotency guarantees, and operational readiness**—never from worker counts or an appealing architectural buzzword.
