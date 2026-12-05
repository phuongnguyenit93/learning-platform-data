# Separate Manager and Worker Deployments in Spring Batch

## 1. The problem: one job, multiple deployment processes

A system has to process tens of millions of records every night. When running on a single JVM, increasing the thread count eventually hits CPU, heap, database connection, or network bandwidth limits. Operations wants the **manager** to coordinate the job in one place and run multiple **workers** on other machines or containers to increase throughput, isolate failures, and scale resources flexibly.

That is the context of **"Separate Manager and Worker Deployments"**, in the **Deployment** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The module aims to scale Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed processing, while teaching how to measure bottlenecks, ensure thread safety, handle retry/restart, and operate within real resource limits.

By the end of this lesson, you will be able to:

- Distinguish **separate deployments** from merely separating classes or spawning multiple threads inside one JVM.
- Describe the **remote partitioning** lifecycle: manager plans partitions, workers receive requests, execute steps, and report outcomes.
- Design `JobRepository` access, message broker setup, job configuration, and data boundaries to run multiple instances safely.
- Plan deployments with Kubernetes Jobs/Deployments, resources, secrets, health checks, and release workflows.
- Handle mid-run worker crashes, redelivered messages, lost replies, retries/restarts, and idempotency needs.
- Recognize when to use remote partitioning, remote chunking, or stick with local partitioning.

**Example scope:** Spring Batch 5.x on Java 17+, Spring Batch Integration/Spring Integration, and a message broker such as RabbitMQ. The Kubernetes manifests illustrate topology; depending on your project and library versions, channel/adapter wiring and application properties must be completed before running.

## 2. What does separating deployments mean?

In **local partitioning**, the manager step and worker steps run in the same JVM, typically via a `TaskExecutor`. In **remote partitioning**, the manager and workers run in **independent processes**, potentially on different nodes. They communicate via middleware; coordination state and checkpoints tie back to Spring Batch metadata.

| Component | Role when deployed separately | Access required? |
|---|---|---|
| **Manager service/process** | Launches the job, defines partition list, dispatches execution requests, and aggregates results | `JobRepository`, request/reply broker, partitioning data source |
| **Worker service/process** | Consumes requests, loads `StepExecution`, runs the matching worker step, updates status, and emits replies | `JobRepository`, broker, source/target data stores for the step |
| **Message broker** | Routes requests to workers and replies back to manager; decouples processing speeds across processes | Queues/topics, publish/consume permissions, durability and redelivery policies |
| **JobRepository** | Persists `JobInstance`, `JobExecution`, `StepExecution`, and `ExecutionContext` | Reliable metadata database, consistently accessible by manager and workers |
| **Data sources and sinks** | Holds partitioned business data | Job-scoped connections/authorization, transactions, and idempotency |
| **Scheduler/orchestrator** | Decides when to launch the manager, scale workers, and reclaim instances | Kubernetes, enterprise scheduler, or equivalent mechanism |

~~~mermaid
flowchart TB
    Scheduler[Scheduler / Kubernetes Job] --> Manager[Manager process<br/>Job + partition manager step]
    Manager -->|StepExecutionRequest| RequestQ[(Durable request queue)]
    RequestQ --> WorkerA[Worker pod A]
    RequestQ --> WorkerB[Worker pod B]
    RequestQ --> WorkerC[Worker pod C]
    WorkerA -->|StepExecution status / reply| ReplyQ[(Reply channel / queue)]
    WorkerB -->|StepExecution status / reply| ReplyQ
    WorkerC -->|StepExecution status / reply| ReplyQ
    ReplyQ --> Manager
    Manager <-->|Job/Step metadata| Repo[(Shared JobRepository DB)]
    WorkerA <-->|StepExecution, checkpoint| Repo
    WorkerB <-->|StepExecution, checkpoint| Repo
    WorkerC <-->|StepExecution, checkpoint| Repo
    WorkerA --> Data[(Business data)]
    WorkerB --> Data
    WorkerC --> Data
~~~

The diagram illustrates **remote partitioning with middleware replies**. There is a variant where the manager tracks worker status by polling metadata instead of an equivalent reply channel. Choose one complete mechanism and test its timeouts, terminal states, connection errors, and recoverability; never assume a lost reply means the worker did not process data.

### Distinguishing parallelization models

| Model | Parallel boundary | When to use |
|---|---|---|
| **Multi-threaded step** | Multiple threads process chunks within one step/JVM | Want higher concurrency on one step; shared components must be thread-safe |
| **Parallel steps/flows** | Independent steps/flows run concurrently | Different workstreams have no ordering dependency |
| **Local partitioning** | Multiple `StepExecution` instances inside one JVM | Dataset is partitionable and one machine has enough resources |
| **Remote partitioning** | Multiple `StepExecution` instances running across worker processes | Need to scale across machines/pods; each worker reads/processes/writes its own data slice |
| **Remote chunking** | Manager reads and creates chunks; remote workers process chunks | Want to distribute chunk processing while manager retains reading/routing logic |

**Key distinction:** remote partitioning distributes *execution of a worker step for an assigned data slice*; remote chunking distributes *chunks produced by the manager*. The two models differ in broker usage, throughput limits, checkpointing, and data requirements. Do not treat them as two names for the same topology.

## 3. Lifecycle of a remote partitioning job

Suppose a job processes orders with IDs from `1` to `1,200,000`. The manager creates 12 partitions, each with stable boundaries and names; six worker pods consume the requests.

1. **Job launch:** the scheduler invokes one manager with `JobParameters` identifying the run, e.g., `businessDate=2026-11-26`. `JobRepository` allocates a `JobExecution`.
2. **Partition planning:** `Partitioner` produces `ExecutionContext` entries carrying `minId`/`maxId` ranges. The manager assigns consistent partition names such as `partition0` … `partition11` and creates corresponding `StepExecution` metadata.
3. **Dispatching requests:** the manager publishes execution identifiers to the request queue. In Spring Batch remote partitioning, the message typically carries a `StepExecutionRequest` (step name, `jobExecutionId`, `stepExecutionId`), while data boundaries live in the `ExecutionContext` saved in `JobRepository`.
4. **Claiming work:** a worker consumes the message, loads the matching `StepExecution`, and executes the worker step registered under that exact name. Each worker may process partitions sequentially or concurrently depending on listener/executor limits.
5. **Reading and writing:** a `@StepScope` reader fetches the partition range; chunks commit and checkpoint under their own `StepExecution`.
6. **Completion/reply:** the worker updates metadata and sends status back to the manager over the configured transport. The manager aggregates outcomes to determine whether the step/job completed or failed.
7. **Operations:** when a worker fails or connectivity drops, the manager detects incomplete states via reply/polling/timeout, records the outcome, and enables job restart per policy.

~~~mermaid
sequenceDiagram
    participant S as Scheduler
    participant M as Manager
    participant R as JobRepository
    participant Q as Broker
    participant W as Worker
    participant D as Business DB
    S->>M: Start JobParameters
    M->>R: Create JobExecution + partition StepExecutions
    M->>Q: Dispatch StepExecutionRequest
    Q->>W: Deliver request
    W->>R: Load StepExecution + ExecutionContext
    W->>D: Read/process/write assigned range
    loop Every committed chunk
        W->>R: Save checkpoint/metrics
    end
    W->>R: Set worker step status
    W->>Q: Send completion/failure reply
    Q->>M: Deliver reply
    M->>R: Aggregate manager/job status
    M-->>S: Final job outcome
~~~

When testing, ask: *If the worker committed data but the reply was lost, what will the manager know?* You must compare `JobRepository` metadata against the reply protocol; failure cannot be inferred solely from a missed reply deadline.

## 4. Designing the manager–worker contract

When manager and worker run separately, a message is not just a "Java execution command." It must map to a **deterministic execution** and a worker version that understands the work plan.

### Identifiers and boundaries

Key values in a remote partitioning flow:

| Value | Purpose |
|---|---|
| `jobExecutionId` | Identifies the managed job execution |
| `stepExecutionId` | Identifies the exact worker `StepExecution` and its checkpoint |
| `stepName` | Selects the matching worker step configuration in the worker process |
| `partitionName` | Stable identifier for the partition within the same manager step |
| `ExecutionContext` | Partition parameters, e.g., `minId`/`maxId`, cutoff, or filename |
| `JobParameters` | Identifies the job instance/run and immutable values required for restart |

Example *logical illustration* record for operational observability (not Spring Batch's mandatory JSON wire format):

~~~yaml
jobExecutionId: 901
stepExecutionId: 930
stepName: processOrdersWorkerStep
partitionName: partition03
executionContext:
  minId: 300001
  maxId: 400000
  cutoffTime: "2026-11-26T00:00:00Z"
~~~

With standard `StepExecutionRequest`-based implementations, the worker uses the IDs and step name to look up metadata; **never create a new `JobExecution` per message**. If you build a custom message transport, preserve identifiers and lifecycles aligned with Spring Batch's metadata model; avoid arbitrarily copying business data or secrets into message payloads.

### Contracts must stay stable across retries/restarts

- Keep the worker step name, partition identifiers, partitioning rules, and cutoff identical for the same `JobInstance`.
- Avoid using "current active worker count" to determine data boundaries if workers can autoscale mid-run.
- Distinguish **partition count** (work granularity) from **worker count** (execution capacity). 12 partitions can be processed by 3, 6, or 12 workers if the broker and listeners allow it.
- Account for version compatibility during rolling deploys: a request may be picked up by an old or new worker image; changes to step names, `ExecutionContext` types, or data schemas require compatibility planning.
- Design processing steps to be **idempotent**; the broker may redeliver a message, the manager may restart, or a worker may fail between committing data and sending its reply.

**Avoid splitting purely by a continuously shifting `MAX(id)`.** If input keeps receiving new rows, lock a cutoff/snapshot per run. When data is updated during scanning, ensure the reader does not skip/jump rows because the writer itself mutates the reader's filter condition.

## 5. Spring Batch components to configure

To separate processes, a common topology uses:

~~~text
Manager application:
  JobLauncher + Job + manager step
  Partitioner + partition handler / manager step builder
  Request output channel + optional reply input channel
  JobRepository + JobExplorer

Worker application:
  Worker step (reader, processor, writer)
  StepExecutionRequest handler / worker step integration
  Request input channel + optional reply output channel
  JobRepository + JobExplorer

Messaging infrastructure:
  outbound adapter -> durable request queue
  inbound adapter  <- durable request queue
  outbound reply / inbound reply or metadata polling
~~~

### Manager API outline

Spring Batch Integration provides `RemotePartitioningManagerStepBuilder` to construct a partition manager step. Below is a **condensed configuration skeleton**; `requestChannel`/`replyChannel` beans must connect to appropriate transport adapters, and APIs may vary across Spring Batch versions:

~~~java
// Illustrates wiring concept on Spring Batch 5.x.
// Requires declaring JobRepository, Partitioner,
// request/reply channels, and message adapters.
Step managerStep = new RemotePartitioningManagerStepBuilder(
        "dispatchOrdersStep", jobRepository)
    .partitioner("processOrdersWorkerStep", orderPartitioner)
    .gridSize(12)
    .outputChannel(requestChannel)
    .inputChannel(replyChannel)
    .build();
~~~

`orderPartitioner` must return a `Map<String, ExecutionContext>` with non-overlapping boundaries. `gridSize(12)` is the target partition count requested by the manager, not the number of pods to spawn; actual partitions depend on the `Partitioner` implementation.

### Worker API outline

The worker registers a step whose **name matches** `processOrdersWorkerStep` requested by the manager. Use Spring Batch Integration's worker builder, or a Spring Integration flow handling `StepExecutionRequest` via the corresponding handler; supporting components handle loading `StepExecution` from `JobRepository` and returning results over the transport.

~~~java
// Illustrates worker wiring, not a complete application config.
Step workerStep = new RemotePartitioningWorkerStepBuilder(
        "processOrdersWorkerStep", jobRepository)
    .inputChannel(requestChannel)
    .outputChannel(replyChannel)
    .<Order, Order>chunk(250, transactionManager)
    .reader(stepScopedReader)
    .processor(orderProcessor)
    .writer(orderWriter)
    .build();
~~~

In Spring Batch, stateful readers such as `JdbcPagingItemReader` or `FlatFileItemReader` must be instantiated per `StepExecution`. A singleton reader bean storing a shared cursor across partitions can cause duplicated/missed records or corrupted checkpoints. The standard approach uses `@StepScope` and late binding:

~~~java
@Bean
@StepScope
public ItemReader<Order> stepScopedReader(
        @Value("#{stepExecutionContext['minId']}") Long minId,
        @Value("#{stepExecutionContext['maxId']}") Long maxId) {
    // Create a new reader bound to id BETWEEN minId AND maxId.
    // With JdbcPagingItemReader, always ORDER BY a stable, unique key.
    return createReaderForRange(minId, maxId);
}
~~~

This snippet illustrates the contract only; `createReaderForRange(...)` must be implemented by the application. Notably, **separating deployments does not automatically make readers, processors, and writers thread-safe**. A worker may execute multiple partitions concurrently inside one pod; singletons unsafe for concurrent access still need proper handling.

### Choosing a transport mechanism

| Component | Minimum requirements |
|---|---|
| Request queue | Load distribution across multiple consumers, appropriate durability, ACK/redelivery handling, and in-flight message control |
| Reply queue/channel | Routes back to the right manager execution, preventing lost replies or consumption by unrelated managers |
| Correlation | Matches results back to the dispatched `StepExecution`, even with concurrent jobs |
| Serialization | Message versions and formats compatible across co-deployed managers/workers |
| Error channel / DLQ | Visibility into unprocessable requests, timeouts, or invalid payloads; never treat DLQ as job completion |
| Message security | TLS, authentication credentials, and least-privilege publish/consume permissions by role |

If the broker provides **at-least-once delivery** or redelivery, workers must handle redelivered requests safely. Message ACKs and data/`JobRepository` commits usually span **separate transaction systems**; never assume end-to-end exactly-once semantics.

## 6. Splitting roles into images and processes

There are two packaging strategies:

**One image, two profiles/roles.** The same codebase holds both manager and worker, using an `APP_ROLE` variable to select beans and startup mode. Advantage: minimizes version skew; drawback: image carries dependencies unneeded by one role. `@Profile("manager")` and `@Profile("worker")` can isolate role-specific beans.

**Two independent images.** Manager contains only orchestration code; worker contains data processing logic. Advantage: independent resource sizing, permissions, and release cadence; drawback: greater compatibility, build, and debugging coordination overhead.

With either approach, enforce this contract:

- Only the manager is allowed to **launch jobs**; workers only handle remote partitioning requests. Worker startup must never accidentally run the entire job due to `spring.batch.job.enabled=true`.
- Each worker has full access to `JobRepository`, broker, and required data sources; never store progress state solely in pod memory.
- Manager and worker use compatible Spring Batch metadata schema versions; schema migrations must be coordinated.
- Never place credentials/database passwords in source control, container images, or messages. Use a secret store, least-privilege access, and secret rotation.
- Configure logging with `jobExecutionId`, `stepExecutionId`, partition, attempt, and worker instance for traceability.

Example application profile config:

~~~yaml
# worker application.yml, illustrating role-based config
spring:
  batch:
    job:
      enabled: false       # worker must not auto-launch the full Job on startup

app:
  role: worker
  messaging:
    request-queue: batch.orders.requests
    reply-queue: batch.orders.replies
  worker:
    consumer-concurrency: 2
~~~

Keys under `app.*` are **custom application properties** that must be explicitly bound to message adapters/listeners. They do not automatically create Spring Integration flows or RabbitMQ queues. Infrastructure config such as JDBC URLs, credentials, and queue declarations must be added per deployment environment.

## 7. Kubernetes deployment pattern

A common setup:

- Run the **manager as a Kubernetes Job** triggered by a CronJob, workflow orchestrator, or operational task. The manager has a clear start and end.
- Run **workers as a Deployment** since they stay ready for requests and scale up/down with queue load.
- Use a durable `JobRepository` DB and message broker whose lifecycles are independent of processing pods.

~~~mermaid
flowchart LR
    CJ[CronJob / Workflow] --> MJ[Kubernetes Job: manager]
    MJ --> MQ[(Request queue)]
    MQ --> WD[Deployment: workers]
    WD --> WP1[Pod worker-1]
    WD --> WP2[Pod worker-2]
    WD --> WPN[Pod worker-N]
    WP1 --> SQL[(JobRepository DB)]
    WP2 --> SQL
    WPN --> SQL
    MJ --> SQL
~~~

The condensed YAML below illustrates **role separation and resource limits**; real secrets, service accounts, volumes, and environment configuration must be added:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: orders-batch-manager-demo
spec:
  backoffLimit: 1
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: manager
          image: registry.example.com/orders-batch:1.2.3
          args: ["--spring.profiles.active=manager"]
          resources:
            requests: {cpu: "250m", memory: "512Mi"}
            limits: {cpu: "1", memory: "1Gi"}
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-batch-worker
spec:
  replicas: 4
  selector:
    matchLabels: {app: orders-batch-worker}
  template:
    metadata:
      labels: {app: orders-batch-worker}
    spec:
      containers:
        - name: worker
          image: registry.example.com/orders-batch:1.2.3
          args: ["--spring.profiles.active=worker",
                 "--spring.batch.job.enabled=false"]
          resources:
            requests: {cpu: "500m", memory: "768Mi"}
            limits: {cpu: "2", memory: "2Gi"}
~~~

**Production considerations:**

1. `backoffLimit` lets Kubernetes create a new manager pod after failure, but **does not automatically ensure the right Spring Batch `JobInstance` restart**. Launch logic must pass deterministic `JobParameters` and check running/failed executions before relaunching.
2. Under a CronJob, `concurrencyPolicy: Forbid` prevents overlaps from **the same CronJob**; it does not replace system-wide locking/coordination if another person or service launches the same job instance.
3. The manager Job must not exit successfully while workers are still processing without a final result. Configure aggregation timeouts, transport error handling, cancellation, and clear exit codes.
4. The worker Deployment may scale while the manager is running. Keep the partition plan stable and ensure consumers remain available on the queue when scaling down.
5. Kubernetes rolling updates do not guarantee an active worker finishes its current chunk before termination. Configure readiness/draining, `terminationGracePeriodSeconds`, shutdown hooks, and test stop/restart.
6. With queue-depth HPA/KEDA, configure `minReplicaCount`, `maxReplicaCount`, cooldowns, and concurrency policies based on DB/broker capacity; autoscaling is not a substitute for load limits.

### Sizing: pod count does not equal partition count

Suppose the manager creates **40 partitions**; each pod handles at most **2 concurrent requests**, and **5 pods** are running. Theoretical concurrency is `5 × 2 = 10` worker steps, despite 40 partitions. The rest wait. Scaling to 8 pods raises the maximum to 16, adding load to the DB connection pool and broker.

To estimate initial capacity:

\[
C_{\mathrm{workers}} =
\min\left(P_{\mathrm{partitions}},
N_{\mathrm{pods}}\times L_{\mathrm{perPod}}\right)
\]

Where `P_partitions` is partition count, `N_pods` is healthy pods serving the queue, and `L_perPod` is concurrent task limit per listener/executor. This figure is a **theoretical ceiling**, not accounting for I/O, skew, broker limits, pod startup time, or actual hardware resources.

If each active partition can hold a JDBC connection during a chunk, budget at least enough capacity **for all tasks concurrently hitting the DB**, plus `JobRepository` metadata, health checks, and headroom. Application pool size is **per process/pod**; total DB pressure must be calculated across the entire cluster, including other services.

## 8. Retry, restart, and distributed failures

Separating deployments introduces failure modes rarely seen in local partitioning:

| Scenario | What can happen | Mitigation |
|---|---|---|
| Worker dies before receiving request | Request stays in durable queue and is picked up by another consumer, per broker policy | Verify redelivery/ACK and manager timeout; avoid losing partitions |
| Worker dies mid-chunk | Uncommitted chunk may roll back; committed chunks remain; metadata may lag | Use checkpoints, restartable readers, idempotent side effects |
| Worker commits data before ACKing request | Broker may redeliver the same request | Guard against duplicate execution via `StepExecution` state, lease/dedup tracking, and business keys |
| Worker completes but reply is lost | Manager receives no reply despite completed metadata | Reconcile `JobRepository`, reply correlation, appropriate timeout/polling |
| Manager dies while workers are running | Workers may continue running without a manager | Restart the same job instance, recover/reconcile status; prevent overlapping managers |
| Transient broker disconnect | Requests/replies stall, clients reconnect or error out | Bounded retries, backoff, queue monitoring, explicit failure policy |
| New worker version deployed mid-job | New worker may not understand old payloads or schemas | Rolling compatibility, versioned contracts, or version-isolated queues |

### "At least once" and idempotency

In a distributed network, no simple single transaction spans the broker, metadata DB, business database, and external APIs. A worker can succeed in processing and then fail to send its reply, triggering a retry.

Design steps around these principles:

- Use unique business keys and conditional updates/upserts so repeated execution causes no unintended side effects.
- When publishing events or calling APIs outside the data transaction, consider **transactional outbox**, idempotency keys, inbox/deduplication, and proper message confirmation.
- Use stable `ExecutionContext` and `ItemStream` names; with paging readers, sort by a unique key and lock the input set.
- Do not equate "broker ACKed the message" with correct business outcome; reconcile record counts, step states, and side effects.
- Do not blindly retry every error. Misconfigurations, corrupt data, or incompatible schemas usually require fixing the root cause followed by a controlled restart.

**Prevent two copies of the same `StepExecution` from running concurrently.** If the broker redelivers while an older worker is still running after missing a heartbeat/ACK, both processes could trigger side effects. Enforce execution guards, state/lease checks, and safe redelivery handling; for critical business mutations, target-side idempotency constraints serve as the final line of defense.

### Restarting the right job instance

Suppose a job runs with `businessDate=2026-11-26` and fails on 3/12 partitions. When restarting, pass the **exact same identifying JobParameters**, preserve boundaries/cutoff, and let Spring Batch use metadata to decide what must rerun. Changing `run.id` or business date to relaunch creates a new job instance and can reprocess already-completed partitions.

For `COMPLETED` partitions, Spring Batch can skip them on restart per step configuration and metadata state. For failed partitions, checkpoint continuation depends on the reader/writer, `ItemStream`, and transactions. Never promise "exactly-once processing per record" just by enabling restart.

## 9. Observability, health, and operational runbooks

### Metrics to watch together

| Layer | Metrics/logs to track | Diagnostic question |
|---|---|---|
| Manager | Job/step duration, planned/dispatched/COMPLETED/FAILED partitions, aggregation timeout | Are any partitions stuck or missing replies? |
| Worker | Active worker steps, throughput, `readCount`/`writeCount`, rollbacks, retries, skips, checkpoint age | Which partition is slow, skewed, or hitting repeated errors? |
| Broker | Request/reply queue depth, unacked, redeliveries, consumer count, DLQ, publish latency | Are consumers scarce or is the broker bottlenecked? |
| Metadata DB | Lock waits, connection pool, failed updates, `StepExecution` read/write latency | Is `JobRepository` becoming a bottleneck under concurrent checkpoints? |
| Business DB | SQL latency, row locks, deadlocks, IOPS, connection waits | Are additional pods causing table contention? |
| Kubernetes/JVM | Pod restarts, OOMKilled, CPU throttling, GC, readiness, terminations | Are workers dying due to infrastructure or data? |
| Business | Expected vs. completed records, duplicate keys/events, missing records | Is data accurate after restart? |

Attach correlation fields to structured logs to trace `jobName`, `jobExecutionId`, `stepName`, `stepExecutionId`, `partitionName`, and `podName`. With remote partitioning, manager logs alone are insufficient to diagnose SQL or API errors inside workers.

### Health and readiness

**Liveness:** indicates the process and core components remain healthy, but should never mark a worker "dead" simply because a single request takes a long time.

**Readiness:** accept new partitions only when the worker is connected to the broker, configured, and initialized. On shutdown, stop accepting new requests and let in-flight tasks finish or halt cleanly within the deadline.

**Startup probe:** useful when startup is slow due to JVM warmup, external migrations, or broker connections; prevents premature liveness kills before readiness. Never use probes to infer `COMPLETED` job status.

### Runbook for stalled jobs

1. From `jobExecutionId`, identify the manager step and list unfinished `StepExecution` records; do not look solely at queue counts.
2. Inspect the request queue: are messages pending, unacked, or in DLQ? How many healthy consumers exist?
3. Cross-check each `stepExecutionId` against worker logs, checkpoint timestamps, and DB transactions. Avoid manual requeuing before confirming whether the worker is still active.
4. If the worker is gone and metadata stays `STARTED`, follow your recovery runbook: verify no stale execution remains, update status/relaunch via controlled administrative tooling.
5. Measure DB/broker throughput and I/O waits before adding replicas; skewed partitions are often not solved by adding workers.
6. After restart, reconcile records and side effects to detect missing or duplicate items; document findings and root cause in operational logs.

## 10. Security and configuration management across deployments

Because workers connect directly to the broker, `JobRepository`, and business systems, each pod expands the access surface.

- Use dedicated service accounts for manager/worker with least privilege; if the broker supports ACLs, separate permissions for publishing requests, consuming requests, and publishing/consuming replies.
- Enforce TLS/mTLS for the broker and database, manage secrets via Kubernetes Secrets or a secret manager, and rotate credentials on schedule.
- Restrict NetworkPolicy/egress to only required services; never allow workers unrestricted network access by default.
- Enforce CPU/memory limits, max replicas, connection pool bounds, and retry caps; calculate resource budgets cluster-wide.
- Avoid sending sensitive data or full business payloads inside `StepExecutionRequest` when workers can securely read their assigned slice directly.
- Track schema/version compatibility for Spring Batch metadata and message serialization, especially when upgrading manager and workers independently.
- Tie job configuration (cutoff, partitioning strategy, algorithm version) to the job instance for operations and auditability.

## 11. When should you choose separate deployments?

| Condition | Recommendation |
|---|---|
| Single machine still has CPU/RAM headroom and DB is not bottlenecked | Start with **local partitioning**; fewer moving parts |
| Independently partitionable workload, large dataset, need pod/node scaling | **Remote partitioning** fits well |
| Manager must read centrally, distribute chunk processing, workers don't pick ranges | Consider **remote chunking** |
| Data source is naturally sharded/split into files readable directly by workers | Remote partitioning usually models the unit of work cleanly |
| Database or third-party API is already saturated | Optimize queries, cap concurrency or quotas before adding workers |
| Need partition-level recovery and per-slice failure tracking | Choose a design with explicit `StepExecution` and checkpoints |
| Infrastructure lacks a durable broker, shared `JobRepository`, and observability | Prefer a simpler model until operational prerequisites are met |

**The cost of separating deployments** includes networking, broker operations, release coordination, distributed state, and communication failures. The benefit is horizontal scaling across real hardware, worker isolation, heterogeneous compute options, and running large workloads beyond a single JVM's limits. Choose it only when measurements and operational requirements prove the benefits outweigh the costs.

## 12. Hands-on exercises

### Exercise 1 — Designing topology

Given a job processing 8 million records where the manager creates 64 partitions and each worker pod handles up to 2 partitions concurrently: sketch the topology with 6 pods and compute initial max concurrency. Explain why 64 partitions do not require 64 pods. List the minimum connections each role must maintain.

### Exercise 2 — Testing worker failure

Set up a demo job with a `@StepScope` reader, an idempotent writer, and a durable request queue. Once a worker commits several chunks, forcefully terminate that pod. Inspect `JobRepository`, queue unacked/redelivery state, and DB output; then restart the same job instance. Reconcile whether all data is present and whether any records or events were duplicated.

### Exercise 3 — Lost reply and manager restart

Let a worker finish processing while intentionally blocking its reply to the manager. Record how long the manager waits, what state `StepExecution` metadata holds, and how relaunch behaves. Design a way for the manager to inspect `JobRepository` to distinguish genuine worker failure from a lost reply.

### Exercise 4 — Scaling safely

Run 4, 8, and 12 concurrent workers on the same data snapshot. Measure wall-clock time, throughput, broker pending/unacked counts, DB connection waits, CPU, and slowest partition duration. Determine the optimal worker count from measurements rather than assuming the highest number is best.

### Self-check questions

1. Why do separately deployed managers and workers typically need shared access to a consistent `JobRepository`?
2. Why must a redelivered `StepExecutionRequest` not cause a worker to create a new `JobInstance`?
3. What is the most important difference between remote partitioning and remote chunking?
4. Why can autoscaling workers increase database timeouts or deadlocks instead of improving throughput?
5. When the manager dies while workers are still running, which states must be reconciled before restarting?
6. Why is reusing identifying `JobParameters` more important than generating a new `run.id` when recovering a failed job?

Separating manager and worker into independent deployments marks the shift from single-JVM concurrency to **coordinated distributed processing**. Success depends on a stable partition plan, a consistent `JobRepository`, clear broker delivery guarantees, idempotent processing steps, and tested measurement/recovery procedures.
