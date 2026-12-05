# Scaling Workers by Replicas in Spring Batch

> **Chapter:** Deployment
>
> **Module:** SPRING_BATCH_SCALING_OPERATIONS — Scaling Spring Batch for large data workloads through multi-threaded steps, parallel steps, partitioning, and appropriate distributed processing models. Learn to measure bottlenecks, ensure thread safety, handle retry/restart, operate jobs, and choose architectures based on real resource limits.

Once Spring Batch has been split into a **manager** and multiple **remote workers**, the most obvious way to boost capacity is raising the worker Deployment's replicas from 4 to 12, or letting HPA/KEDA adjust it automatically. However, **12 replicas does not mean 12 partitions**, does not guarantee 12 requests run concurrently, and certainly does not guarantee triple throughput.

**Scaling workers by replicas** means changing the number of processes/pods available to consume work. To do this correctly and effectively, you must understand **work ownership**, the number of partitions or chunks to process, broker request/reply/ACK mechanics, `JobRepository`, uncertain states when a worker is killed, connection pools, resource quotas, and data cleanup after retry/restart.

## Learning objectives

After this lesson, you will be able to:

1. Distinguish **replica count**, worker concurrency, partitions, `gridSize`, chunk size, and JobInstance count.
2. Explain when adding remote workers increases throughput versus when it only increases contention, queue depth, DB sessions, or retries.
3. Deploy workers as a Kubernetes Deployment, configuring resource requests/limits, probes, graceful termination, and security.
4. Choose between **remote partitioning** and **remote chunking**, identifying shared metadata/transport and task ownership.
5. Design HPA/KEDA around CPU/queue lag with minimum/maximum replicas, admission/backpressure, and downstream connection limits.
6. Scale down without losing or duplicating data, reconcile in-flight work, and handle late replies, ACK loss, and lingering old workers.
7. Test scale up/down, crashes, pod eviction, broker redelivery, job restarts, and business idempotency in a multi-JVM environment.
8. Measure scaling effectiveness using **unique successful business operations**, latency, worker utilization, backlog age, and SLA.

## 1. From one JVM to multiple worker pods

In the simple model:

~~~text
Spring Batch JVM
  JobLauncher
  JobRepository
  Step
    ItemReader -> ItemProcessor -> ItemWriter
~~~

When one node runs out of resources, you can move to remote partitioning:

~~~mermaid
flowchart TB
    S["Scheduler / JobLauncher"] --> M["Manager JobExecution"]
    M --> P["Partitioner & manager Step"]
    P --> B[("Broker requests")]
    B --> W1["Worker pod 1"]
    B --> W2["Worker pod 2"]
    B --> W3["Worker pod N"]
    W1 --> DB[("Business DB / object storage")]
    W2 --> DB
    W3 --> DB
    W1 --> JR[("Shared JobRepository")]
    W2 --> JR
    W3 --> JR
    JR --> M
~~~

Each worker pod is **an application process capable of executing the worker step**. When adding replicas, Kubernetes spins up more pods with the same image/configuration; Spring Batch **does not automatically split a single `StepExecution` into smaller pieces just because more pods exist**.

### Distinguishing key concepts

| Concept | What does it determine? | Not synonymous with |
| --- | --- | --- |
| **Worker replica** | Number of deployed worker JVMs/pods | JobInstance or partition |
| **Consumer concurrency/pod** | Number of message deliveries one pod can process concurrently | Every thread having its own dedicated JDBC connection |
| **Active workers** | Number of workers actually busy | Number of replicas in Ready state |
| **Logical partitions** | Number of source slices defined by `Partitioner` | `gridSize` in every implementation |
| **`gridSize`** | Parameter passed to partitioner/handler when creating or coordinating work | Number of pods currently running |
| **Chunk size** | Target items per chunk transaction | Number of outstanding chunk requests |
| **JobInstance** | A job name + identifying parameters | A worker pod or a broker delivery |
| **JobExecution / StepExecution** | Execution attempts recorded by JobRepository | Immutable business operation ID |

For example, with 80 partitions and 8 replicas, each pod having one consumer:

~~~text
logical partitions       = 80
worker replicas          = 8
consumer concurrency/pod = 1
max nominal consumers    = 8

80 partitions are not running simultaneously.
~~~

If scaled up to 16 replicas, nominal maximum consumers increase, **but 80 logical partitions remain 80** once created from a fixed input manifest. Actual concurrency also depends on the message broker, handler, CPU, DB pool, and work ownership.

## 2. Choose the right model before scaling replicas

Spring Batch offers several parallelization patterns, but only some naturally leverage pod replicas:

| Architecture | Unit of work | Where it runs | Does adding replicas help? |
| --- | --- | --- | --- |
| **Multi-threaded Step** | Chunk tasks | Multiple threads in the **same JVM** | Does not directly increase throughput if extra pods don't join the step |
| **Parallel Steps** | Steps/flows | Usually in one JobExecution/JVM | Does not auto-distribute across pods |
| **Local partitioning** | Worker StepExecutions | Local `TaskExecutor` | Scaling deployment replicas does not scale the local handler |
| **Remote partitioning** | Partition/worker StepExecution requests | Remote worker JVMs via middleware | More consumers/pods can process more partitions concurrently |
| **Remote chunking** | Chunk requests containing items | Manager reads; workers process/write | More consumers/pods can increase chunk throughput |
| **Custom work queue** | Application-managed Work IDs | Claim/lease on workers | More pods add claimers if state machine and fencing are sound |

**Do not reuse a Kubernetes config assuming every architecture scales the same way.** Pick the worker app matching the role:

- With **remote partitioning**, each worker runs the worker step using the `StepExecution`/`ExecutionContext` assigned by the manager.
- With **remote chunking**, workers receive `ChunkRequest` via Spring Batch Integration adapters, process/write chunks, and reply; the manager typically keeps the reader.
- With a **custom queue**, workers claim an existing work ID; idempotency, leasing, and checkpoint management must be defined by the application architecture.

### Remote partitioning or remote chunking?

| Question | Remote partitioning | Remote chunking |
| --- | --- | --- |
| Do workers need to read files/objects/ranges directly? | Usually fits well | Manager typically reads input |
| Does the broker transport every item? | Mostly partition request metadata | Can transport full chunk payloads |
| Does each worker have its own `StepExecution`/checkpoint? | Yes, per partition model | Different state/request-reply model |
| Need per-partition restart? | Clean fit via `StepExecution` and `ExecutionContext` | Must account for manager checkpoint/request durability |
| Can the manager become a reader bottleneck? | Usually reduced if input splits across workers | Yes, possible |
| Key backlog unit | Partition requests/active StepExecutions | Chunk requests/ready/unacked/replies |

**Conditional conclusion:** Data already sharded into multiple files/ranges usually suits remote partitioning; a centralized reader with heavy processing/writing can suit remote chunking. Benchmark and run fault tests instead of picking an architecture solely on pod count scalability.

## 3. From manager StepExecution to worker replica

Each logical partition should have a **stable identity**:

~~~text
jobName       = settleOrders
businessDate  = 2026-11-25
manifestId    = settle-orders-2026-11-25-v1
managerStep   = partitionManager
partitionName = tenant-001-range-0007
sourceRange   = [000700000, 000799999]
~~~

The manager builds an `ExecutionContext` for the partition with source range/object metadata, dispatches it to workers via the framework/adapter mechanism, and workers execute using the matching worker step bean. If a pod loses network connectivity and the worker `StepExecution` must restart, **`partitionName` must still map to the exact same input**.

~~~mermaid
sequenceDiagram
    participant M as Manager Step
    participant Q as Broker
    participant A as Worker replica A
    participant B as Worker replica B
    participant R as JobRepository
    M->>R: Create/track worker StepExecution
    M->>Q: Dispatch partition P-007
    Q->>A: Deliver request P-007
    A->>R: Read context; update checkpoint/status
    A--xM: Worker crashes / reply lost
    Note over M,R: Outcome must be reconciled
    M->>R: Inspect state before restart
    M->>Q: Redispatch/restart if policy allows
    Q->>B: Worker replica B handles P-007
    B->>R: Resume eligible execution safely
~~~

This is a **logical diagram**, not a guarantee that Spring Batch adapters automatically redispatch and restart as an atomic transaction. Request/reply handling, correlation, timeouts, status, and broker redelivery depend on **Spring Batch Integration, Spring Integration transport, and concrete configuration**.

### Why shouldn't every worker launch the job?

Anti-pattern:

~~~java
// Do not place on all worker pods:
@Scheduled(cron = "0 0 1 * * *")
void runJob() {
    jobLauncher.run(job, new JobParametersBuilder()
            .addLong("run.id", System.currentTimeMillis())
            .toJobParameters());
}
~~~

If 12 replicas execute this simultaneously, each pod can create **its own `JobInstance`** over the same data. Instead of workers processing partitions for one manager, you get 12 manager jobs competing over data and side effects.

**Manager launcher/scheduler and worker consumer are two distinct roles.** You can use the same image with different profiles/entrypoints, but only the manager gets permission to launch scheduled jobs; workers must never generate identifying parameters on their own.

## 4. Deployment architecture separating manager and worker

~~~text
Kubernetes namespace: batch-prod

CronJob/Job or coordinator Deployment:
  profile = manager
  responsibilities:
    - receive trigger by businessDate/manifestId
    - JobLauncher.run(...)
    - JobRepository/Partitioner/manager step
    - track JobExecution and worker StepExecutions

Worker Deployment:
  profile = worker
  replicas = 4..N
  responsibilities:
    - connect to broker request channel
    - execute worker step or chunk handler
    - write idempotent business output
    - ACK/reply per transport contract

Shared services:
  JobRepository JDBC database
  message broker
  business DB/object storage
  metrics/log/tracing
~~~

### Isolating configuration by role

- Use `spring.profiles.active=manager` and `worker`, or separate entrypoints.
- Workers should not run an `ApplicationRunner` that calls `JobLauncher`.
- The manager does not need worker consumers enabled unless intentionally running hybrid.
- If Spring Boot auto-launches jobs at startup, configure **no auto-run in workers** (e.g., `spring.batch.job.enabled=false` on supported Boot versions).
- Ensure broker destinations, serializers, correlation IDs, repository database, and worker step names match exactly.
- Workers must have direct access to business inputs (DB/object storage), without relying on a local path on the manager.

### A shared JobRepository is not shared JVM state

`JobRepository` is a metadata store for Spring Batch to manage `JobInstance`/`JobExecution`/`StepExecution`; it **does not** transfer file contents or sync `ThreadLocal`/MDC state across pods. Remote partitioning requires workers to pull the matching execution/context from metadata via the adapter.

Never put an isolated in-memory H2 DB on each pod and call it restartable remote partitioning. Repository/transaction semantics must be verified against the shared database for your version.

## 5. Kubernetes Deployment for remote workers

An **illustrative** manifest intentionally using a placeholder image and environment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: batch-partition-worker
  namespace: batch-prod
  labels:
    app: batch-partition-worker
spec:
  replicas: 4
  selector:
    matchLabels:
      app: batch-partition-worker
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: batch-partition-worker
    spec:
      serviceAccountName: batch-worker
      terminationGracePeriodSeconds: 120
      containers:
        - name: worker
          image: registry.example.internal/batch-worker:1.0.0
          imagePullPolicy: IfNotPresent
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: worker
            - name: SPRING_BATCH_JOB_ENABLED
              value: "false"
            - name: JAVA_TOOL_OPTIONS
              value: "-XX:MaxRAMPercentage=65"
          ports:
            - containerPort: 8080
              name: http
          resources:
            requests:
              cpu: "500m"
              memory: "1Gi"
            limits:
              cpu: "2"
              memory: "2Gi"
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 6
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 3
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 10"]
~~~

**Real deployment requirements:**

1. The image must package the Spring Batch worker service with the appropriate Spring Integration/broker adapters; the image name above is only a placeholder.
2. Spring Boot Actuator health endpoints must be enabled/configured. If actuator runs on a separate management port, point probes to the right port/path.
3. `SPRING_BATCH_JOB_ENABLED=false` prevents Spring Boot from auto-launching jobs at startup where supported; it does **not** disable worker message listeners. Verify your version and profile.
4. `serviceAccountName` should grant least-privilege access to object storage/broker secrets per platform. Never embed plain-text passwords in manifests.
5. `preStop: sleep 10` **is only a buffer delay**—it does not stop message consumption or finish chunks. Production must actively **drain** listeners/consumers before `terminationGracePeriodSeconds` expires.
6. CPU/memory requests/limits and the 120-second grace period are illustrative; benchmark against P95/P99 work-unit duration and transaction commit times.
7. `maxUnavailable: 0` helps rolling updates preserve pod count, but **does not** protect in-flight transactions or guarantee no duplicate business effects.

### A Ready pod may still lack capacity

A worker may pass readiness checks while:

- Processing a long chunk.
- Exhausting its Hikari pool.
- Experiencing CPU throttling.
- Holding many prefetched broker messages.
- Waiting on idempotency/lock operations.

**Ready** only reflects the implemented readiness check. For accurate autoscaling or coordination, measure **active consumers, in-flight requests, worker busyness, and downstream headroom**.

## 6. Worker pods should be stateless across restart boundaries

Kubernetes can delete/recreate pods at any time during rollouts, node failures, evictions, OOMs, or autoscaling. Workers must survive node replacement without losing logical work.

### Which state must be durable?

| State | Where to store it | Why |
| --- | --- | --- |
| Job/StepExecution/checkpoint | Shared JobRepository | Restartable when another worker pod picks up the work |
| Input file identity, version/checksum | Immutable manifest / `ExecutionContext` | Prevents reading wrong bytes after restart |
| Broker request and reply correlation | Durable middleware + adapter-managed state | Resolves redeliveries and lost replies |
| Unique business operation ID | Business ledger/DB | Prevents duplicate external side effects |
| Output stage artifact | Object storage/shared durable output | Prevents losing reports when ephemeral disk is wiped |
| Local staged file/cache | Pod ephemeral storage | Re-downloadable/recreatable; never the sole checkpoint source |
| Structured trace/span context | Log/trace backend | Cross-process investigation |

### Local disk anti-pattern

~~~text
Manager path: /data/input.csv
Worker pod A: /tmp/import-123.csv
Worker pod B: file does not exist
~~~

With object storage inputs, workers receive bucket/key/version/checksum, read via SDK or stage locally, and re-fetch **the exact version** on restart. Never store `/tmp/import-123.csv` as a durable source pointer in `ExecutionContext`.

### Do not use global mutable variables for partition identity

~~~java
// Wrong if multiple worker StepExecutions share one JVM:
static String currentPartitionName;
~~~

In Spring Batch, stateful readers/processors/writers should receive partition-specific metadata via `@StepScope`/late binding rather than mutating singleton state across executions. `@StepScope` **does not automatically make** every stateful component thread-safe inside a multi-threaded step.

## 7. Relationship between replicas, consumer concurrency, and pools

A preliminary sizing model:

~~~text
R = number of Ready worker replicas
C = concurrent consumers / pod

Nominal concurrent handlers ≈ R × C
~~~

Suppose:

~~~text
R = 12 replicas
C = 2 consumers/pod
Nominal handlers = 24
Hikari maxPoolSize = 8 / pod
~~~

You cannot conclude that 24 SQL statements always run concurrently, or that the DB uses exactly 96 connections. A handler may hold a connection, do CPU work before touching the DB, call multiple datasources, and a pool size of 8 is **a per-pod ceiling**, not guaranteed active connections.

### Cluster-wide connection budget

If:

~~~text
Business DB available connection budget for Batch = 160
Maximum replicas = 16
Per-replica Hikari maxPoolSize = 8
Nominal max business DB connections = 128
~~~

then 32 connections remain as headroom **under the assumption** that manager, `JobRepository`, health checks, metrics, admin operations, and other workloads are not yet counted. Setting `maxReplicas=40` with pool 8 gives a potential peak of 320—easily blowing the budget.

**Scaling replicas multiplies total connection pools**, metrics exporters, broker consumers, and JVM heaps. Calculate capacity **cluster-wide**, not per single pod.

### When does adding replicas backfire?

- Database writers contend on the same hot row/index.
- Pool waits/DB locks climb and throughput plateaus.
- Too many DB connections increase context switches/I/O contention.
- Large broker prefetch leaves thousands of in-flight messages hard to drain.
- Higher concurrency triggers HTTP 429/503 from downstream APIs.
- `JobRepository` suffers thousands of concurrent `StepExecution` updates.

Worker autoscaling must check these constraints before scaling from 8 to 32 pods.

## 8. Partition count limits and skew

Suppose `Partitioner` creates 16 partitions for a `JobInstance` and 20 worker replicas exist. Even with 20 pods in the cluster, **at most 16 distinct logical partitions** can execute concurrently (and possibly fewer depending on handler/broker).

~~~text
partition count = 16
worker replicas = 20
consumer/pod = 1

At most 16 useful active partition executions.
4 pods may sit idle.
~~~

Conversely, 4 partitions with 50 million rows each and 100 partitions with 1,000 rows each represent severe workload skew. Scaling replicas does not split an already-assigned large partition.

### Design the partition plan before scaling pods

1. Define immutable source ranges/files/object versions.
2. Estimate cost by bytes, expected item count, or hot keys.
3. Pick a partition count **large enough to distribute evenly** without flooding `StepExecution` metadata.
4. Keep `partitionName → input range` stable across restarts.
5. When changing the partitioning strategy, do so on a **new managed logical input/job instance**, never silently remapping checkpointed partitions.

### What does gridSize mean?

In Spring Batch, `partitioner.partition(gridSize)` receives a sizing hint; implementations may use or ignore it. `gridSize` also shapes how partition handlers operate per builder/adapter, but **it is not a Kubernetes replica-scaling directive**.

If a remote manager creates exactly 8 partitions, scaling HPA from 8 to 40 pods will not invent 32 extra partitions.

## 9. Remote partition workers do not need a new JobLauncher

In remote partitioning, the manager owns the `JobExecution`, partition requests, and worker `StepExecution` records. A worker must receive a request tied to an existing repository `StepExecution` per the integration adapter's contract.

~~~text
Manager:
    JobInstance + JobExecution
    manager Step / partition plan
    StepExecution for worker partition
    send request (step execution identity)

Worker:
    receive request
    load metadata / execution context
    run configured worker step
    update StepExecution status/checkpoint
    report result/correlation
~~~

**Do not** create a new `JobInstance` per worker replica or call `jobLauncher.run(job, randomParameters)` per partition. Partition assignment belongs to the manager/handler; request/reply transport must match Spring Batch Integration.

### Illustrative local partitioning, not remote

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.core.task.TaskExecutor;

@Bean
Step localPartitionManager(
        JobRepository jobRepository,
        Partitioner stablePartitioner,
        Step workerStep,
        TaskExecutor partitionTaskExecutor) {
    return new StepBuilder("localPartitionManager", jobRepository)
            .partitioner(workerStep.getName(), stablePartitioner)
            .step(workerStep)
            .gridSize(16)
            .taskExecutor(partitionTaskExecutor)
            .build();
}
~~~

This is **local partitioning**, shown only to contrast parameters. It does not spawn remote worker consumers. When moving to remote partitioning, use version-appropriate Spring Batch Integration components/channels/`PartitionHandler`, broker serialization, and explicit manager/worker configs.

## 10. Remote chunking: scaling consumer pods can shift bottlenecks

~~~mermaid
flowchart LR
    R["Manager ItemReader"] --> M["Chunk requests"]
    M --> Q[("Request queue")]
    Q --> W1["Worker 1"]
    Q --> W2["Worker 2"]
    Q --> WN["Worker N"]
    W1 --> D[("Business DB")]
    W2 --> D
    WN --> D
    W1 --> REP[("Reply queue")]
    W2 --> REP
    WN --> REP
    REP --> M
~~~

Adding replicas increases **worker processing capacity**, yet the manager reader, message serialization, broker throughput, or reply aggregation can become the new bottleneck.

### Separate the metrics

| Signal | Why it matters |
| --- | --- |
| Ready chunk requests | Requests still waiting for workers |
| Unacked/in-flight requests | Delivered but not yet ACKed/committed per contract |
| Chunk completion throughput | Whether workers are actually finishing faster |
| Reply latency/correlation | Whether the manager receives results on time |
| Outstanding unresolved requests | Work may have committed while reply was lost |
| DB active connections/lock waits | Whether more pods are congesting the DB |
| Business unique operation count | True non-duplicated throughput |

**Broker queue depth = 0 does not prove the job finished.** All chunks might be in flight, some workers may have committed without replies arriving yet, or outputs may still sit in reconciliation.

### Prefetch and consumer concurrency

If each worker prefetches 100 messages while processing 1 at a time, scaling down can leave thousands of messages **reserved/unacked**, delaying delivery to new workers. Tune prefetch to match real concurrency, chunk duration, and broker semantics.

Do not rely on `prefetch=1` to guarantee total ordering or exactly-once effects across multiple replicas; commits and retries can still reorder and overlap.

## 11. Scale manually before enabling autoscaling

Before letting HPA/KEDA make decisions, verify a manual scale step works cleanly:

~~~text
Initial:
  worker replicas = 4
  logical partitions = 80
  max consumer concurrency = 1/pod

Scale to:
  worker replicas = 8

Expected:
  new pods become Ready and subscribe to the right request destination;
  more pending partitions can run concurrently;
  no new JobInstance is created;
  no change to partitionName -> source mapping;
  business unique operations remain correct;
  DB pool/lock latency still within budget.
~~~

Example Kubernetes CLI commands:

~~~bash
kubectl -n batch-prod scale deployment/batch-partition-worker \
  --replicas=8

kubectl -n batch-prod rollout status \
  deployment/batch-partition-worker
~~~

These are **illustrative commands**, not executed while authoring this lesson. Before running against a real system, operators need cluster permissions and a change plan. `rollout status` reflects deployment rollout/readiness; **it does not confirm the Batch job finished or business output is accurate**.

### Checks after scaling up

1. Desired/current/ready replicas of the worker Deployment.
2. Broker consumer count and active/idle consumers.
3. Active `StepExecution` count or unresolved chunk requests.
4. Pending/backlog age, completion throughput, and request/reply latency.
5. Hikari active/pending connections, SQL latency/lock waits.
6. Unique committed business operations and reconciliation.

If pod count rises without broker consumer count rising, check **profiles/listener config/broker credentials** rather than assuming insufficient replicas.

### Difference between Ready pods and active handlers

~~~text
replicas Ready   = 8
broker consumers = 8
active handlers  = 3
pending work     = 0

Adding replicas won't raise throughput because no work remains.
~~~

Conversely:

~~~text
replicas Ready    = 8
active handlers   = 8
pending work      = 1.000
DB lock wait P95  = 900ms

Adding replicas may worsen DB contention;
analyze the bottleneck first.
~~~

## 12. CPU-based Horizontal Pod Autoscaler

Kubernetes HPA can adjust replicas from resource utilization such as CPU. Sample manifest:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: batch-worker-cpu-hpa
  namespace: batch-prod
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: batch-partition-worker
  minReplicas: 2
  maxReplicas: 16
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Pods
          value: 4
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Pods
          value: 2
          periodSeconds: 60
~~~

### Prerequisites for HPA

- Metrics Server/resource metrics are running with proper permissions.
- CPU `requests` are set on the worker container; utilization is usually computed relative to CPU requests.
- Resource limits are realistic; heavy CPU throttling means adding replicas may not fix the true bottleneck.
- HPA scaling behavior matches work-unit duration to prevent thrashing.
- Cluster controllers support `autoscaling/v2` and the manifest schema.

**CPU HPA can misfire when workers spend most of their time waiting on the database.** Pod CPU stays low while backlog grows and the DB pool is saturated: HPA may fail to scale despite rising lag. Conversely, if CPU spikes due to useless retries/serialization without business progress, CPU scaling makes things worse.

### Never attach two controllers managing the same replicas

If you create both the CPU HPA above and a KEDA ScaledObject generating its own HPA for **the same Deployment**, both controllers will fight over `replicas`. Pick a single **autoscaling owner** or a supported multi-metric setup—never attach two independent controllers to the same target without explicit design.

## 13. KEDA scaling on queue backlog

For worker Deployments consuming from a broker, KEDA can scale on queue/lag metrics representing unprocessed work. Illustrative `ScaledObject` for RabbitMQ:

~~~yaml
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: partition-worker-queue-scaler
  namespace: batch-prod
spec:
  scaleTargetRef:
    name: batch-partition-worker
  pollingInterval: 30
  cooldownPeriod: 300
  minReplicaCount: 2
  maxReplicaCount: 16
  triggers:
    - type: rabbitmq
      metadata:
        hostFromEnv: RABBITMQ_HOST
        queueName: batch-partition-requests
        mode: QueueLength
        value: "20"
~~~

This is an **educational configuration**; install a compatible KEDA version, supply `RABBITMQ_HOST` properly, configure authentication (`TriggerAuthentication`/secrets/workload identity as appropriate), network access, and the exact adapter request queue. Verify the KEDA scaler schema/version before deploying; the queue name here is an example, not a Spring Batch default.

### Value does not mean replica count

`value: "20"` sets a target queue length per the specific KEDA scaler's semantics—it does **not** instruct KEDA to create 20 worker pods. KEDA/HPA computes desired replicas from the metric, min/max bounds, polling, and policies. When queue ready=800, do not assume every consumer gets 20 partitions or desired replicas is always 40, because max replicas, in-flight lag, and controller behavior all apply.

### When queue metrics misrepresent real work

- **Remote partitioning:** the manager may dispatch a bounded batch of partition requests; broker ready count stays small even while queued/unscheduled partitions or long-running `StepExecution` tasks remain.
- **Remote chunking:** the request queue can look empty while **unacked chunks** or pending replies pile up.
- **Custom work queue:** database ready rows may be high while KEDA scales on an unrelated broker queue.
- **Kafka lag:** offset lag tracks committed offsets, which do not automatically equal unapplied unique business operations.

Combine queue backlog with **active workers, in-flight age, DB health, and deadlines**. KEDA is a **capacity control tool**, not a business correctness engine.

## 14. Computing maxReplicas from shared resources

A useful sizing formula:

~~~text
Wmax = max replicas permitted by cluster/DB/API
Cpod = concurrent consumers / pod
Ppod = max JDBC connections / pod

Nominal handlers = Wmax × Cpod
Potential DB connections = Wmax × Ppod
~~~

Example:

~~~text
Max Database connections allocated to Batch: 100 connections
Manager/metadata reserve:                     12
Safety headroom:                              16
Worker budget:                                72

Max worker pool/pod:                           6
Theoretical maxReplicas:                      12
~~~

**12 replicas is only a connection-budget ceiling**; it does not prove DB CPU/locks/I/O can handle 72 active connections or that the cluster has enough CPU, memory, and network. If **two Batch jobs** share the deployment/pool, compute **total concurrency across jobs**.

### Multi-layer throttling

| Layer | Limit | Risk if overlooked |
| --- | --- | --- |
| Scheduler/launcher | Active JobExecutions | Multiple jobs compete for the DB |
| Partition manager | In-flight partitions | Broker/repository overloaded |
| Worker Deployment | Max replicas | Excessive JVMs/resource usage |
| Worker consumer | Concurrency/prefetch | Too many unacked messages |
| JDBC pool | Connections/pod | Cluster-wide session explosion |
| HTTP client | In-flight calls/rate limit | API 429/timeouts |
| Broker | Queue/partition quotas | Latency/rejections/broker overload |
| Business DB | CPU/I/O/locks/connection budget | Throughput plateaus or drops |

Tuning one layer without measuring the others usually misses the real bottleneck.

## 15. Benchmarking the scaling curve before production

A baseline test matrix:

| Scenario | Replicas | Consumer/pod | Chunk/partition plan | Goal |
| --- | ---: | ---: | --- | --- |
| R1 | 1 | 1 | Fixed | Baseline |
| R2 | 2 | 1 | Fixed | Initial scaling |
| R4 | 4 | 1 | Fixed | Work distribution |
| R8 | 8 | 1 | Fixed | Find plateau |
| R16 | 16 | 1 | Fixed | Check DB/pool contention |
| C2 | 4 | 2 | Fixed | Compare replicas vs consumer concurrency |
| C4 | 4 | 4 | Fixed | Check per-pod resource saturation |
| S1 | 8 → 2 | 1 | Fixed | Graceful scale-down |
| S2 | 2 → 8 | 1 | Fixed | Backlog catch-up |
| F1 | 8, kill 1 | 1 | Fixed | Restart/redelivery correctness |

**Change one variable at a time:** keep input manifest, schema, indexes, DB instance, chunk size, worker image, and OLTP load fixed. Increasing replicas/pods also increases **total CPU/RAM budget**—record that explicitly for fair comparison.

### How is throughput measured?

~~~text
uniqueBusinessItemsPerSecond =
  newly committed valid business operation IDs
  / measurement window
~~~

Never treat `ItemWriter.write(...)` callback counts, `readCount`, or broker ACKs as business throughput. Those inflate on retries, rollbacks, or redeliveries.

### Scaling efficiency

~~~text
Speedup(R) = Throughput(R) / Throughput(1)
Efficiency(R) = Speedup(R) / R
~~~

Hypothetical example:

| Replicas | Unique items/s | Speedup vs 1 | Efficiency |
| ---: | ---: | ---: | ---: |
| 1 | 1,500 | 1.00× | 100% |
| 2 | 2,900 | 1.93× | 97% |
| 4 | 5,100 | 3.40× | 85% |
| 8 | 6,300 | 4.20× | 53% |
| 16 | 5,800 | 3.87× | 24% |

This is **illustrative synthetic data**, not a real benchmark. It shows diminishing returns and throughput degradation once replicas exceed optimal limits. If concurrency is capped by 10 partitions or the DB, 16 pods are rarely justified.

### Don't ignore tail latency

If a job has 80 partitions where 79 finish in 20 minutes and one heavy partition takes 3 hours, a 10,000 items/s peak throughput will still miss the deadline. Measure:

- End-to-end runtime and P95/P99 partition duration.
- Per-worker utilization and idle time.
- P95 DB lock/pool wait times.
- Ready vs. in-flight vs. failed/unknown backlog.
- Business output reconciliation and publish duration.

## 16. Safe scale-down: more than sleeping before SIGTERM

Kubernetes scale-down/rollouts can select a pod actively processing a chunk or partition. If a pod is killed mid-transaction:

~~~text
Worker:
  receives work W
  commits business DB write
  loses connection before ACK/reply
  pod terminated

Manager/broker:
  has not seen reply
  may redeliver W or time out
~~~

**There is no automatic atomic transaction spanning the business DB, broker, and `JobRepository`** merely because a worker executes inside a `@Transactional` method.

### Controlled drain workflow

1. Pod receives shutdown signal and is marked **not accepting new work**.
2. Stop consumer listeners/disable new claims via the adapter's API.
3. Keep **already-received** requests until a safe transaction/chunk boundary, or roll back if forced.
4. ACK/reply/update `StepExecution` per transport/framework contract once outcome is confirmed.
5. Close readers and cleanly flush/clean local temp resources.
6. Once active handlers reach 0 or a bounded grace period ends, exit the process.
7. If the grace period expires and `SIGKILL` lands, treat in-flight work as **uncertain**; inspect prior ownership/DB output before replaying.

~~~mermaid
flowchart TD
    SIG["SIGTERM / scale-down signal"] --> PAUSE["Stop receiving new work"]
    PAUSE --> DRAIN["Drain in-flight tasks within grace"]
    DRAIN --> DONE{"All tasks settled?"}
    DONE -- "Yes" --> ACK["Persist status + ACK/reply safely"]
    ACK --> EXIT["Close resources & exit"]
    DONE -- "No" --> UNC["Unresolved / timed out"]
    UNC --> REC["Manager reconciliation, idempotent retry/restart"]
~~~

**Use real API/lifecycle hooks** of the message listener container or custom queue dispatcher. `preStop: sleep 10` and `readiness=false` **do not automatically close broker consumers**; workers can still receive messages while Kubernetes begins termination.

### Why terminationGracePeriodSeconds must be measured

Suppose a partition takes 20 minutes. A 120-second grace period cannot let that partition finish without checkpoints/stop boundaries within that window. Options:

- Design worker chunks/partitions with **safe checkpoints** and cooperative stopping.
- Use smaller work units where appropriate.
- Set a reasonable grace period if the cluster and SLO allow it.
- Maintain idempotent recovery after hard termination; never promise every pod always drains cleanly.

### RollingUpdate differs from scale-to-zero

RollingUpdate with `maxUnavailable: 0` tries to preserve available pod count during image updates, but **does not** prevent an old pod holding a message from being killed when grace expires. Scale-to-zero intentionally stops all consumers and can leave a remote chunking manager waiting for replies; never enable it without durable requests and a tested restart procedure.

## 17. What can Kubernetes PodDisruptionBudget help with?

Example:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: batch-worker-pdb
  namespace: batch-prod
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: batch-partition-worker
~~~

A PDB helps regulate **certain voluntary evictions via the Eviction API**, such as PDB-respecting node drains. It **does not** protect against all failures/terminations (node loss, OOM, forced deletion, app crashes), and **does not replace** graceful shutdown or idempotent writers.

A PDB does not prevent legitimate HPA/KEDA scale-downs per policy; verify how your controllers/cluster handle evictions and scale-downs in practice. Never treat a PDB as a transaction coordinator.

## 18. Crash windows, redelivery, and idempotency

A work unit can be executed more than once under either remote model.

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant B as Broker
    participant W as Worker
    participant D as Business DB
    M->>B: Send work W-17
    B->>W: Deliver W-17
    W->>D: Write operation OP-17
    D-->>W: COMMIT
    W--xM: Reply/ACK lost
    Note over M: Cannot infer DB rollback
    B->>W: Redelivery or controlled retry
    W->>D: Replay OP-17 same stable key
    D-->>W: Same payload -> idempotent outcome
    W-->>M: Correlated reply
~~~

This diagram **illustrates just one recovery path**: broker redelivery is not automatically safe across every middleware/adapter, and timeouts do not prove a rollback occurred. Test with real transport.

### Business operation ID vs. attempt ID

| ID | Example | Stable across retries? |
| --- | --- | --- |
| JobInstance identity | `settleOrders + businessDate + manifestId` | Yes |
| Logical partition | `tenant-001-range-0007` | Yes |
| Business operation | `(tenantId, transactionId)` | **Must be** |
| JobExecutionId | `501` then `502` | Not necessarily |
| StepExecutionId | `701` then `743` | Not necessarily |
| Pod name | `worker-7d6bf...` | No |
| Broker delivery tag/message attempt | Transport-dependent | No |

If you generate `UUID.randomUUID()` when retrying a payment, the same source transaction can trigger duplicate side effects. **Stable business IDs + unique constraints/recipient idempotency** form the real protection.

### PostgreSQL uniqueness as a guardrail

~~~sql
CREATE TABLE settled_operation (
    tenant_id      VARCHAR(80) NOT NULL,
    operation_id   VARCHAR(160) NOT NULL,
    payload_hash   VARCHAR(128) NOT NULL,
    amount_minor   BIGINT NOT NULL,
    result_status  VARCHAR(32) NOT NULL,
    PRIMARY KEY (tenant_id, operation_id)
);
~~~

On replay:

1. Same key + same business payload → no-op or return stored outcome.
2. Same key + different payload → **conflict**; never silently overwrite.
3. Not yet committed → retry within a proper transaction.
4. Unknown provider API outcome → query/reconcile before resending, reusing the **same idempotency key** when supported.

### Outbox

If a worker must write to a database and publish a message/call an API:

- Write business state and the **outbox intent** in the **same DB transaction** whenever possible.
- The dispatcher sends idempotently using the stable operation ID.
- Consumers can deduplicate; the outbox may still redeliver after crashes.
- Never assume `@Transactional` in a worker gives atomic commits across object storage, Kafka, or external HTTP.

## 19. A new worker replica can overlap with an old worker

An old worker is not guaranteed to be dead when the manager times out or a lease expires.

~~~text
02:00 Worker A receives partition P-7
02:05 A hits a network partition, stops sending heartbeats/replies
02:06 Worker B is reassigned P-7
02:07 A reconnects and resumes writing
~~~

If both A and B process the same source range, unique operation constraints may guard DB writes, yet:

- Both may overwrite the same output object key.
- Non-deduplicating external APIs may be called twice.
- `StepExecution` metadata may race if ownership isn't controlled by the adapter/queue.
- Stale results may be published if outputs aren't reconciled.

### Fencing when using a custom work queue

If the application manages its own queue/leases, store a `claim_generation` incremented on every ownership transfer:

~~~sql
UPDATE batch_work_queue
SET worker_id = :newWorkerId,
    claim_generation = claim_generation + 1,
    lease_until = NOW() + INTERVAL '5 minutes'
WHERE work_id = :workId
  AND state = 'RETRYABLE';
~~~

Workers must carry the current generation, and **the write target** checks generation/ownership at the transaction boundary. Checking only before calling an external API before the lease expires mid-call does **not prevent** an in-flight request; provider-side idempotency/outbox is still needed.

**Warning:** `batch_work_queue` is an example for a **custom queue**, not Spring Batch's `BATCH_*` tables. Do not layer a custom lease over remote partitioning `StepExecution` records without clearly defining ownership across manager, handler, broker, and repository.

## 20. Restarts must keep logical inputs fixed

Suppose scale-down causes several `StepExecution` instances to fail mid-chunk. On restart:

~~~text
JobInstance:
  jobName = settleOrders
  businessDate = 2026-11-25  (identifying)
  manifestId = settle-v1      (identifying)

Run 1:
  JobExecutionId = 501 FAILED
  P-007 StepExecutionId = 701

Restart:
  JobExecutionId = 502
  P-007 StepExecutionId = 743 (possibly)
  P-007 input range/checksum stays identical
~~~

- Do not change identifying `run.id` just to relaunch over the same data.
- Do not change `partitionName` → source mapping when replica counts change.
- `@StepScope` readers need stable checkpoint keys/names.
- Each partition source/worker state needs an explicit restart contract—never use local pod paths as durable checkpoints.
- Writers must be idempotent to replay work around rollbacks/ACK loss.
- If a source object was deleted or mismatched in version, **fail explicitly** or restore exact bytes; never substitute `latest`.

### Kubernetes pod restart is not a Spring Batch job restart

Kubernetes can replace a pod, but **does not automatically initiate a valid Spring Batch `JobExecution` restart**. Spring Batch restarts require `JobRepository` state and manager/`JobOperator` orchestration under framework rules. Do not assume a Deployment with `restartPolicy: Always` automatically returns failed worker `StepExecution` instances to their exact checkpoints.

## 21. Rolling deployment of workers: request and checkpoint compatibility

A Deployment rollout is not just swapping an image and raising replica count. While transitioning from `worker:1.0.0` to `worker:1.1.0`, **both versions may run simultaneously**, consuming from the same queue.

### Contracts that must remain compatible

| Contract | Example failure on incompatible change |
| --- | --- |
| **Message serialization** | New worker fails to deserialize old requests |
| **Worker step name** | Request targets a renamed step |
| **ExecutionContext keys** | New reader looks for `rangeStart` while old context only has `startId` |
| **Input schema** | New writer parses a new format while manager still emits old payloads |
| **Business DB schema** | New worker writes a missing column; old worker misreads data |
| **Checkpoint structure** | New `ItemStream` cannot restore previously saved state |
| **Reply/correlation protocol** | Manager cannot correlate replies from another worker version |
| **Idempotency semantics** | Two versions generate different operation IDs for the same event |

### Expand → deploy → contract rule

1. **Expand schema** so both old and new workers can run side by side.
2. Deploy the new worker version as a **canary** with low concurrency and monitor errors.
3. Once all manager/worker paths are compatible, widen the rollout.
4. Only after no requests/checkpoints use the old schema should you **contract** obsolete columns/fields.

If a change is not backward-compatible, **halt new work intake cleanly, drain old requests, complete/reconcile**, and then upgrade in lockstep; never assume rolling updates are always safe.

### Canary vs. simultaneous production scaling

A canary worker may connect to **the same broker queue** as old workers. Nothing guarantees it gets exactly 5% of requests without explicit routing/weighting. To enforce a deterministic canary share, use **dedicated routing keys/destinations**, an allowlisted partition subset, or broker/test queues; always prevent double-processing the same work ID.

## 22. Scheduling managers and scaling workers by load

A manager job typically runs as a Kubernetes CronJob/Job, while workers run as an always-ready or autoscaled Deployment:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: settle-orders-manager
  namespace: batch-prod
spec:
  schedule: "0 1 * * *"
  timeZone: "Asia/Ho_Chi_Minh"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 900
  jobTemplate:
    spec:
      backoffLimit: 1
      template:
        spec:
          restartPolicy: Never
          serviceAccountName: batch-manager
          containers:
            - name: manager
              image: registry.example.internal/batch-manager:1.0.0
              args:
                - "--app.batch.run-once=true"
~~~

**Conditions:** `app.batch.run-once` is an **application-defined argument** requiring a runner that reads `businessDate`/manifest, calls `JobLauncher`, monitors the execution to a terminal state, and sets the exit code. `spec.timeZone` requires Kubernetes version/controller support. `concurrencyPolicy: Forbid` only governs Jobs under **the same CronJob resource**; it does not lock manual or external triggers of the same Spring Batch `JobInstance`.

### Avoiding duplicate launches on CronJob retries

~~~text
JobInstance:
  jobName = settleOrders
  businessDate = 2026-11-25 (identifying)
  manifestId = settle-orders-v1 (identifying)

CronJob retry / manager pod restart:
  must still pass the same identifying parameters.
~~~

Never generate an identifying `run.id=System.currentTimeMillis()` when Kubernetes retries a manager container, as that creates a **new `JobInstance`** over the same input. Rely on `JobRepository`, a business run registry/lock, and idempotency.

### Don't abruptly shut down all workers on a cron

If a manager is still running partitions past peak hours, scaling workers to 0 immediately can stall the job or leave many unresolved requests. Orchestration needs an **admission window**, stepped concurrency wind-down, and drain/restart policies—not just a cron patching the Deployment.

## 23. Worker health checks must not trigger retry storms

Kubernetes has three common probe types:

- **Startup:** gives the app time to initialize before liveness/readiness checks start.
- **Liveness:** decides when to restart a container because the app is no longer functioning.
- **Readiness:** decides whether a pod is ready for routing/traffic; for broker consumers, the app must actively pause/stop listeners if readiness should stop claiming work.

### Avoid heavy liveness checks

Anti-pattern: a liveness probe querying the business DB with high-lock/high-latency SQL. During a DB outage, all workers fail liveness simultaneously and restart in a loop, worsening broker redeliveries, connection churn, and `JobRepository` pressure.

Distinguish clearly:

~~~text
Liveness:
  Is the JVM/event loop/application process still running?

Readiness:
  Has the app initialized and is it eligible for new work?

Dependency health:
  Are broker, DB, object storage, and provider APIs healthy?

Worker admission:
  Is it within a safe window with available capacity?
~~~

Readiness and liveness must be cleanly separated at the application level. A node that lost its DB connection may still be **alive** to log, back off/recover, and drain. Terminate/restart decisions should reflect recoverability and failure mode, not treat every external dependency blip as a dead JVM.

### Readiness false does not automatically stop broker deliveries

Kubernetes does not automatically deregister a RabbitMQ consumer just because an HTTP readiness endpoint returns 503. When pods hold direct broker connections, the application must **stop/pause listener containers** using the Spring Integration/Spring AMQP/Kafka APIs. Test this in a multi-pod setup, not just one JVM.

## 24. Security when scaling workers

Adding replicas multiplies workload identities, connections, secret mounts, and data access points. Principles:

1. Workers use environment-appropriate **ServiceAccount/Workload Identity**, never hardcoded broker/DB passwords.
2. Grant workers only **read** access to input snapshots/objects and **write** access to required output prefixes/DB tables.
3. Grant the manager only required launch/metadata permissions; it does not necessarily need direct write access to business output.
4. NetworkPolicy restricts workers solely to the broker, `JobRepository`, target DB/object store, and observability backends.
5. Enforce TLS and secret rotation, knowing how worker connections/sessions handle credential updates.
6. Never place access tokens/presigned URLs in long-lived `ExecutionContext`/logs.
7. Sanitize logged correlation IDs/`partitionName`; never log raw business payloads or personal identifiers.
8. Separate namespaces, data, queues, and permissions across environments (dev/staging/prod).

### Secret rotation can cause restarts

Some apps do not reload secrets dynamically; rotation may require a rollout. Treat **secret rotation as a worker drain/recovery scenario**, not merely a security step. Test rotation while chunks/partitions are active and verify old/new workers never cause duplicate side effects.

## 25. Observability when scaling replicas up or down

Dashboards must display both **desired capacity** and **actual business progress**.

| Metric/signal | Question to answer |
| --- | --- |
| `kube_deployment_spec_replicas` | How many pods are desired? |
| `kube_deployment_status_replicas_available` | How many pods are available per Deployment? |
| Broker consumer count | How many workers are actually consuming work? |
| Active/in-flight worker requests | How many work units are currently executing? |
| Pending ready backlog + age | Is real throughput keeping up? |
| `StepExecution` completed/failed/restarted | Are partitions reaching terminal states? |
| Unique business commits/s | True business progress, not retry attempts |
| Hikari active/pending/acquire latency | Is the DB pool bottlenecking as pods grow? |
| DB lock waits/deadlocks/SQL P95 | Can the shared DB sustain this concurrency? |
| JVM CPU/GC/heap/CPU throttling | Are pod resources adequate? |
| Broker redelivery/reply timeouts | Did scale-down create unresolved work? |
| Reconciliation mismatch/UNKNOWN | Is it safe to publish? |

`kube_*` metrics generally come from **kube-state-metrics** per cluster exporter/version, not Spring Batch itself. Verify metric names, labels, and availability on your actual cluster.

### Do not use unbounded worker replica names as metric labels

If a job has thousands of `StepExecution` records, never attach `StepExecutionId`, `operationId`, full `objectKey`, or per-pod UUIDs as labels on **long-lived business metrics**. Use structured logs/audits/tracing for per-partition lookup; aggregate metrics by environment, pipeline, status, dependency, and worker role.

### Structured log example

~~~json
{
  "event": "worker_partition_completed",
  "jobName": "settleOrders",
  "jobExecutionId": 502,
  "stepExecutionId": 743,
  "partitionName": "tenant-001-range-0007",
  "manifestId": "settle-orders-2026-11-25-v1",
  "workerPod": "batch-worker-abc123",
  "workerVersion": "1.1.0",
  "durationMs": 121045,
  "readCount": 100000,
  "writeCount": 100000,
  "rollbackCount": 0
}
~~~

This is an **application-designed log**, not a built-in Spring Batch event. `writeCount` does not equal net-new business rows when the writer is idempotent; reconcile unique business IDs separately.

## 26. Alerting on bad scaling or idle workers

Useful alerts:

- Desired replicas > available replicas beyond threshold and `for` window.
- Worker pods Ready while broker consumer count is 0 during an active window.
- Ready backlog growing steadily while unique commit throughput drops.
- In-flight/unacked request age exceeds safe limit.
- Reply timeouts/redeliveries spike after scale-down or rollout.
- DB pool waits and lock contention rise alongside replica count.
- `StepExecution` `FAILED`/`UNKNOWN` without recovery.
- Publisher blocked by missing/duplicate operations.

### Do not react one-dimensionally to queue depth

~~~text
Backlog rising
    ↘
     Check completion rate, DB health, HTTP 429, worker idle
       ↘
        if workers saturated and DB has headroom: scale up gradually
        if DB saturated: reduce dispatch/concurrency
        if consumers dead: fix connectivity/deployment
        if UNKNOWN: reconcile, never blindly requeue
~~~

When backlog builds because a downstream publisher/ordered projector behind workers is slow, adding ingestion workers only inflates downstream backlog. Measure **the full pipeline through business outcome**, not just the queue right behind the manager.

### Worker utilization can be misleading

A pod at just 10% CPU could be:

- Waiting on a database lock.
- Waiting on an HTTP response.
- Waiting on a slow partition.
- Waiting for broker requests due to excess capacity.

Only by also measuring **pending/active work, connection waits, and DB/HTTP latency** can you tell whether low CPU means idle capacity or blocked threads.

## 27. Testing replica scaling step by step

### 27.1. Baseline test

Fixture:

~~~text
Input manifest: 64 immutable partitions
Expected unique business operations: 6,400,000
Worker replicas: 1
Consumer concurrency: 1
DB resources: fixed
Broker config: fixed
Chunk size: 200
~~~

Run the job and measure:

- Unique committed operations/s.
- End-to-end duration, P95/P99 partition durations.
- Active JDBC connections and pool acquisition waits.
- Input–output reconciliation.
- `Job`/`StepExecution` statuses and restartability.

### 27.2. Scaling 1 → 4 → 8 → 16

With the same input fixture/DB budget, measure over the same metric window using a warm-up/repetition protocol. Never alter the partition plan while restarting the same `JobInstance`. When running fresh tests against the same data, use **a separate `datasetId`/output namespace** or restore DB state so idempotent no-ops do not artificially skew throughput.

Expectations:

1. Ready pods/consumers scale with Deployment.
2. Active work rises while pending tasks exist and DB has headroom.
3. Throughput rises to a plateau and may then decline.
4. Zero lost or duplicated operation IDs.
5. Tail latency, DB locks/connection pool, and broker retries stay within guardrails.

### 27.3. Testing scale-down mid-commit

~~~text
Given:
  8 workers, 64 partitions, 6 in-flight worker steps

When:
  scale deployment to 2 replicas

Then:
  new work admission stopped on terminating pods
  in-flight work drains/rolls back/reconciles per policy
  no unique business operation applied twice
  no partition silently marked COMPLETED without output
  manager can resume/restart appropriately
  output manifest not published while unresolved
~~~

Do not assert only `Deployment.status.availableReplicas==2`. That only confirms **pod availability**, not Spring Batch correctness.

## 28. Fault-injection matrix: windows you must test

| Scenario | Outcome to prove |
| --- | --- |
| Scale replicas up with no pending work | Pods sit idle without creating new `JobInstance`s |
| Scale replicas past partition count | No extra logical partitions created beyond plan |
| CPU HPA scales when workers wait on DB | Do not equate scaling with success from CPU; measure throughput |
| KEDA queue scales on high broker lag | Replicas grow within max while DB retains headroom |
| Scale down while worker holds active chunk | Drains/rolls back and work recovers cleanly |
| Pod receives SIGKILL before draining | Recovery via metadata/replay with no double effects |
| Worker commits DB then loses reply | Reconcile output before redelivery |
| Broker redelivers same message | Stable operation ID guarantees idempotent outcome |
| Old worker runs past timeout/lease | Fencing/ownership and business idempotency hold |
| Rollout 1.0.0 → 1.1.0 with pending requests | Message/context schemas stay compatible |
| Incompatible step rename during rollout | Fails/halts with alerts; never silently drops work |
| Source object changes version | Worker reads pinned version or fails explicitly |
| Worker pod loses local cache | Restart re-stages source; checkpoint stays valid |
| DB connection pool saturated | Scaling further does not corrupt data or loop infinitely |
| HTTP 429/503 | Bounded backoff; no blind scale-up |
| Manager crashes while workers run | Reconcile `JobRepository`/outcomes without duplicate launches |
| Duplicate CronJob trigger | Reuses identifying parameters and `JobInstance` |
| HPA scales to 0 via external policy | Pending work not lost; wake/restart mechanism exists |
| Metrics exporter dies | Alerts on stale/missing metrics; never reports false backlog=0 |
| Job COMPLETED but output incomplete | Business reconciliation fails the test |
| Worker returns after node outage | Does not apply business side effects twice |

### Real multi-JVM/container testing

Single-JVM unit tests can miss:

- Broker redelivery/ACKs and request/reply correlation.
- JVMs with independent clocks/MDC/thread state.
- Pod termination grace expiring before transactions finish.
- Network partitions between broker/`JobRepository`/business DB.
- Secret rotation, service accounts, and network policies.

At minimum, one integration test suite needs **an independent manager process and multiple worker processes**, a matching real broker, a shared `JobRepository`, and a business DB enforcing real unique constraints. Run in an authorized test/lab cluster with resource quotas so shared environments stay protected.

## 29. Testing restart by business identity

Suppose worker A writes the first 200 items of partition P-7 and gets killed right after commit:

~~~text
Run 501:
  P-7 stepExecution=701, chunk A committed
  pod A killed before reply

Run 502 (restart same JobInstance):
  P-7 stepExecution=743 (possibly)
  worker B resumes/replays from checkpoint
~~~

Verify:

1. Identifying `businessDate`/`manifestId` remain unchanged.
2. `partitionName` still points to the same source range/object version.
3. Reader checkpoints remain valid when moving to a new worker pod.
4. Writers use stable business keys so replays cause no double effects.
5. Broker deliveries/manager replies correlate properly.
6. Business output matches the exact expected ID set after reconciliation.
7. Zero unresolved `UNKNOWN` states exist at publish time.

Never use the new `JobExecutionId` as an idempotency key, as that turns a replay into a distinct operation.

## 30. Runbook when scaling workers fails to increase throughput

Operators scale 8 → 24 replicas, yet throughput drops from 11,000 to 8,000 items/s:

1. **Lock JobInstance/manifest:** same data, source version, output dataset, and metric semantics?
2. **Inspect Deployment:** desired/ready pods, failures, OOMs, CPU throttling, crash loops.
3. **Inspect broker:** consumer count, ready/unacked counts, lag, redeliveries, reply timeouts.
4. **Inspect active work:** are enough partitions/chunks in flight to utilize 24 workers?
5. **Inspect cluster-wide pool:** Hikari `maxPoolSize` × replicas, pending/active connections, timeouts.
6. **Inspect DB:** lock waits, slow SQL, WAL/I/O, CPU, and OLTP SLOs.
7. **Inspect JobRepository:** `StepExecution` update latency, contention, failed/restarted executions.
8. **Inspect worker JVM:** heap/GC/CPU, processor duration, local disk/object GETs.
9. **Measure business throughput:** unique committed operations/s; separate attempted writes from retries.
10. **Locate plateau:** step down concurrency/prefetch/pool/replicas one notch at a time, holding other variables fixed.
11. **Check lingering workers:** any pods still in-flight after scale-down, `UNKNOWN` requests, or double claims?
12. **Protect correctness:** never raise `skipLimit` to falsely clear backlog, and never purge queued messages.
13. **Reconcile output:** expected IDs, duplicates/conflicts, unknowns/reconciliation, and publish gate.
14. **Record tuned config:** throughput, latency, resource budget, retry rate, deadline margin.

### When a rollout rollback is required

If a new worker version fails request deserialization, reader schemas, or SQL:

- Stop dispatching new requests to the faulty version.
- Preserve the durable queue; never purge old messages just to clear dashboards.
- Drain/reconcile in-flight tasks and verify the old version remains compatible with inputs/contexts.
- Roll back the image **per plan** and resume consumption.
- Never force `JobRepository` status to `COMPLETED` or invent a new identifying `JobInstance` to dodge errors.

### When the DB is overloaded

If P95 pool waits, lock contention, and rollbacks climb after scaling up:

- Reduce consumer concurrency/replicas and measure impact.
- Apply rate limiting/admission controls to protect OLTP.
- Optimize SQL/indexes/partitioning around hot keys based on evidence.
- Tune chunk size carefully; larger transactions are not always better.
- Only raise pool/DB capacity after evaluating connection/CPU/I/O budgets.

## 31. Case study: 40 worker replicas on 16 partitions

A system processes 20 million transactions nightly with remote partitioning. The manager creates **16 logical partitions**, each backed by a separate object-storage file. The Kubernetes Deployment starts with 8 worker replicas, each pod running 1 consumer and a Hikari pool capped at 16 connections.

To boost throughput, operations makes these changes:

1. Enables KEDA with `maxReplicaCount=40` based on request queue depth.
2. Simultaneously enables a CPU HPA on the exact same Deployment.
3. Increases `gridSize` to 64 while restarting the same `JobInstance`.
4. Sets `terminationGracePeriodSeconds=10` even though chunks typically take 45 seconds.
5. Has the manager inject an identifying `run.id=now()` whenever a reply times out.
6. Points new workers to `source latest` instead of a pinned object version.
7. Has workers call the payment API with `UUID.randomUUID()` per attempt.
8. Marks the report complete as soon as the broker ready queue hits 0.

After the changes:

~~~text
Ready worker replicas    = 40
Active partition workers = 16 (capped by current logical work)
Unique business rows/s   = unchanged
DB connection count      = surged
API 429                  = surged
Broker unacked           = surged
Worker restarts          = surged
Several business operations duplicated
~~~

**Questions:**

1. Why can't 40 replicas turn 16 logical partitions into 40 independent parallel workers?
2. Does `gridSize` guarantee 64 partitions are created? Why shouldn't old partition inputs be remapped on restart?
3. What risks arise from two autoscalers managing the same Deployment?
4. Estimate the rough JDBC budget for 40 pods × pool 16, and explain why potential peak differs from active connections.
5. Is `terminationGracePeriodSeconds=10` sufficient for 45-second chunks? What drain/correctness policy is needed?
6. Does a lost reply prove the worker never committed to the DB or API?
7. Why can `run.id` and `UUID.randomUUID()` apply the same input twice?
8. What input identity/checkpoint data must be preserved when a worker moves pods?
9. Which metrics distinguish insufficient workers from a saturated DB or API?
10. Design tests for scaling 8 → 16 → 40, worker crashes, and image rollbacks while preserving correctness.

**Answer guide:** Because the manager created only 16 logical partitions, adding 40 pods leaves workers idle; `gridSize` is neither replica count nor a guaranteed partition count. One controller must own autoscaling. Max potential DB connections are 40 × 16 = **640**, though actual usage depends on concurrency; a cluster-wide budget is required. On scale-down, stop admitting new requests and drain/roll back at safe boundaries; 10 seconds is likely too short. `JobInstance` and partition input manifests/versions must stay fixed, and business operation IDs must be durable. Lost replies require reconciliation rather than generating new identifying timestamps. Queue ready=0 does not prove business commits/publishes finished. Tests must verify unique operations, `StepExecution`/restart behavior, ACK/redelivery, pool/locks/429s, and quality gates.

## 32. Worker replica deployment checklist

| Item | Pass criteria |
| --- | --- |
| **Architecture** | Clear choice among remote partitioning, remote chunking, or custom queue |
| **Roles** | Manager launches jobs; workers never auto-launch `JobInstance`s |
| **Identity** | `JobParameters`/manifest, partition keys, and business operation IDs stay stable |
| **Repository** | Shared `JobRepository` and transaction managers properly configured |
| **Transport** | Broker request/reply/ACK/correlation verified |
| **Worker image** | Compatible message/`StepExecutionContext`/schema versions |
| **Replica control** | Single autoscaling controller owns the Deployment |
| **Concurrency** | Replicas, consumers/pod, partitions, and `gridSize` clearly distinguished |
| **DB budget** | Cluster-wide connection pools, OLTP headroom, lock/IO accounted for |
| **Resources** | CPU/memory/ephemeral disk requests/limits benchmarked |
| **Health** | Startup/liveness/readiness properly wired; broker listeners drain cleanly |
| **Scaling** | Reasonable HPA/KEDA triggers, min/max, cooldown, and stabilization |
| **Shutdown** | Graceful drain, ACK/reply, bounded grace, and hard-stop recovery |
| **Restart** | Kubernetes pod restart distinguished from Spring Batch `JobInstance` restart |
| **Idempotency** | Stable business keys, unique constraints/provider deduplication |
| **Fencing** | Custom queues enforce ownership/lease tokens where needed |
| **Security** | ServiceAccount, secrets, TLS, least privilege, network policies |
| **Observability** | Worker/pod/broker/DB/`JobRepository`/business throughput tracked |
| **Testing** | Scale up/down, rollouts, crashes, reply loss, restarts, fault injection |
| **Reconciliation** | Source–output expected set, `UNKNOWN` handling, and publish gate |
| **Runbook** | Procedures exist for stuck workers, DB overload, and schema mismatches |

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): distinguishing multi-threaded steps, parallel steps, and partitioning.
- [Spring Batch Reference — Spring Batch Integration](https://docs.spring.io/spring-batch/reference/spring-batch-integration.html): remote chunking and remote partitioning.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): `ItemStream`, `ExecutionContext`, and checkpoints.
- [Spring Batch Reference — JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): `JobInstance`, `JobExecution`, and metadata.
- [Spring Batch Reference — Metadata Schema](https://docs.spring.io/spring-batch/reference/schema-appendix.html): `StepExecution` statuses and counters.
- [Spring Batch Reference — Step Scope](https://docs.spring.io/spring-batch/reference/step/late-binding.html): late binding partition metadata.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): replicas, rollout strategies, and availability.
- [Kubernetes — Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/): HPA metrics and behavior.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): SIGTERM, graceful termination, and readiness.
- [Kubernetes — Pod Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/): voluntary evictions and `PodDisruptionBudget`.
- [Kubernetes — CronJob](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/): scheduling manager jobs and missed schedules.
- [Kubernetes — Resource Management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): CPU/memory requests and limits.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): isolating workload connectivity.
- [KEDA — Scalers](https://keda.sh/docs/latest/scalers/): event-driven scaling.
- [KEDA — RabbitMQ Queue Scaler](https://keda.sh/docs/latest/scalers/rabbitmq-queue/): scaling by queue length.
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer/JVM metrics and exporters.
- [Spring Integration Reference](https://docs.spring.io/spring-integration/reference/): message channels and adapters.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): transaction/row locks in concurrent writers.

> **Remember:** **Replicas represent worker execution capacity—not `JobInstance`s, partitions, or commit guarantees.** Scaling up only helps when parallel work remains **and** downstream systems have capacity. Safe scale-down/rollouts require **halting new intake, draining/reconciling in-flight tasks, preserving checkpoints, and ensuring business idempotency**; a Kubernetes pod restart does not automatically perform a Spring Batch restart. Base replica decisions on **business throughput, backlog age, DB/broker saturation, SLA, and data correctness**—not solely on Ready pod counts.
