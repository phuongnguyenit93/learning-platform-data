# Remote Partitioning with Services in Spring Batch

## 1. When One JVM Is No Longer Enough for Batch Processing

Suppose a system must process 12 million transactions within a two-hour operational window. The data can be split into independent ranges, yet adding more threads inside a single JVM no longer improves speed: the process's CPU and heap are nearly saturated, while additional machines are available. In this case, **remote partitioning** allows a **manager** process to split the work and assign each partition to **worker services** running on other processes, containers, or machines.

This lesson covers **"Remote Partitioning with Services"** in the **Partitioning** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The goal is to scale Spring Batch for high-volume data workloads using multi-threaded steps, parallel steps, partitioning, and distributed processing while knowing how to measure bottlenecks, maintain thread safety, handle retry/restart, operate jobs, and choose architectures based on real resources.

After this lesson, you will be able to:

- Explain how the manager, message broker, worker services, and `JobRepository` coordinate.
- Design a `Partitioner`, `ExecutionContext`, and dedicated reader per partition.
- Wire the manager step and worker step using Spring Batch Integration with a request/reply pattern.
- Distinguish remote partitioning from local partitioning, multi-threaded steps, and remote chunking.
- Handle worker crashes, duplicate requests, lost replies, checkpoints, and restarts without corrupting data.
- Choose partition counts, service instance counts, connection limits, and timeouts based on measurements.

The examples use **Spring Batch 5.x, Java 17+, Spring Batch Integration, and RabbitMQ**. The transport configuration is an integration blueprint that requires adding adapters, credentials, and queue declarations in a real application. No distributed mechanism automatically guarantees that every business side effect occurs exactly once.

## 2. Architecture and Responsibility Boundaries

**Remote partitioning** is the distributed counterpart of a partitioned step. The manager decides **which slice of work to run**; the worker decides **how to read, process, and write that slice**. Workers do not need the manager to ship every item over the wire, because each worker can use its partition boundaries to read directly from the source.

~~~mermaid
flowchart TD
    S[Scheduler or JobLauncher] --> M[Manager service<br/>Job + partition manager step]
    M --> P[Partitioner<br/>Generates names and ExecutionContext]
    P --> JR[(Shared JobRepository)]
    M --> RQ[(Request queue)]
    RQ --> W1[Worker service A<br/>worker step]
    RQ --> W2[Worker service B<br/>worker step]
    RQ --> W3[Worker service C<br/>worker step]
    W1 --> D[(Data source and target)]
    W2 --> D
    W3 --> D
    W1 <--> JR
    W2 <--> JR
    W3 <--> JR
    W1 --> AQ[(Reply queue)]
    W2 --> AQ
    W3 --> AQ
    AQ --> M
    M <--> JR
~~~

| Component | Role | State to Persist |
|---|---|---|
| **Manager service** | Launch job, invoke `Partitioner`, send requests, and aggregate results | `JobExecution`, manager `StepExecution`, list of partitions |
| **Partitioner** | Split data into deterministic, independent ranges | Partition names and parameters in `ExecutionContext` |
| **Request/reply middleware** | Distribute requests to workers and deliver results back to manager | Durable messages, correlation, ACK/redelivery |
| **Worker service** | Receive requests and execute the worker step on the assigned data slice | Checkpoints, commits/rollbacks, `StepExecution` status |
| **Shared JobRepository** | Source of truth for Spring Batch execution metadata | `JobInstance`, `JobExecution`, `StepExecution`, `ExecutionContext` |
| **Business source/target** | Read items, store results, or emit events | Business keys, transactions, idempotency mechanisms |

A worker service can handle multiple partitions **sequentially** or **concurrently** depending on its listener concurrency and executor. Having the manager create 20 partitions does not mean you need 20 pods or 20 TCP connections.

### Differences from Other Scaling Models

| Mechanism | Unit Executed in Parallel | Consequence |
|---|---|---|
| **Multi-threaded step** | Chunks belonging to a single `StepExecution` | Requires checking shared components and processing order |
| **Parallel steps** | Independent steps/flows | Suitable when the workflow has distinct processing branches |
| **Local partitioning** | Multiple `StepExecution`s within one JVM | No message broker tier or separate worker processes |
| **Remote partitioning** | Multiple `StepExecution`s across worker services | Each worker reads its own partition's data; requires consistent metadata and transport |
| **Remote chunking** | Chunks read by the manager and sent via broker | Manager is typically a centralized reader; workers process incoming chunks |

Choose **remote partitioning** when data can be split independently and each worker can access its source/target directly. If items must be read and distributed by a single manager, evaluate remote chunking; that is a different execution contract.

## 3. Lifecycle of a Remote Partition

Suppose the manager must process IDs `1..1,200,000` and creates 12 partitions. The system has 4 worker service instances, each processing one partition at a time.

1. **Manager launches the job.** `JobRepository` creates a `JobExecution` from identifying `JobParameters`, such as `businessDate=2026-11-26`.
2. **Partitioner creates 12 slices.** Each stable name like `partition0`, `partition1` has an `ExecutionContext` containing `minId`/`maxId`. Spring Batch persists metadata for the worker `StepExecution`s.
3. **Manager sends requests.** With Spring Batch Integration, a request is typically a `StepExecutionRequest` carrying the worker step name, `jobExecutionId`, and `stepExecutionId`. The worker retrieves partition values from persisted metadata instead of relying on a copy of boundaries carried in the message itself.
4. **A worker receives a request.** It resolves the corresponding `StepExecution`, initializes step-scoped beans, and runs the worker step in chunks.
5. **Worker checkpoints.** Each successful chunk commits its transaction; read state, metrics, and `ExecutionContext` are saved under that `StepExecution`.
6. **Worker finishes and replies.** Results are written to the repository and sent back to the manager via the configured reply flow.
7. **Manager aggregates.** The manager step only completes via aggregation when the required partitions reach an appropriate status; on failures or timeouts, the job must be operated and restarted per clear policy.

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant R as JobRepository
    participant Q as Message broker
    participant W as Worker service
    participant D as Business DB
    M->>R: Create JobExecution and partition StepExecutions
    M->>Q: Send StepExecutionRequest(stepExecutionId)
    Q->>W: Deliver request
    W->>R: Load StepExecution and ExecutionContext
    loop Per chunk
        W->>D: Read / process / write assigned range
        W->>R: Save checkpoint after commit
    end
    W->>R: Update StepExecution status
    W->>Q: Send reply to manager
    Q->>M: Deliver reply / result
    M->>R: Aggregate manager step status
~~~

> **Core point:** the broker delivers **execution commands**, while `JobRepository` holds **execution state**. An ACKed message does not guarantee the business data is valid; a lost reply does not prove the worker failed to finish.

## 4. Designing a Stable, Non-Overlapping Partitioner

### Partitioning Rules

With an increasing primary key column `id`, each worker can read a closed interval `[minId, maxId]`. A sound partition plan should satisfy:

1. **No overlap:** no two partitions own the same ID.
2. **No gaps:** the union of intervals covers the expected domain; gaps in table IDs do not drop records.
3. **Reproducible:** the same job instance and cutoff must produce stable partition names, order, and boundaries on restart.
4. **Pod-count independent:** scaling worker services must not alter an in-flight partition plan.
5. **Reasonable load distribution:** equal ID-range widths do not guarantee equal record counts or processing costs.

The following `Partitioner` example also distributes the remainder when the ID count is not divisible by `gridSize`:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class OrderIdPartitioner implements Partitioner {
    private final long firstId;
    private final long lastId;

    public OrderIdPartitioner(long firstId, long lastId) {
        if (firstId > lastId) {
            throw new IllegalArgumentException("ID range must not be empty");
        }
        this.firstId = firstId;
        this.lastId = lastId;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be positive");
        }

        long total = Math.addExact(Math.subtractExact(lastId, firstId), 1);
        int count = (int) Math.min((long) gridSize, total);
        long base = total / count;
        long remainder = total % count;

        Map<String, ExecutionContext> plan = new LinkedHashMap<>();
        long start = firstId;
        for (int i = 0; i < count; i++) {
            long size = base + (i < remainder ? 1 : 0);
            long end = Math.addExact(start, size - 1);

            ExecutionContext ctx = new ExecutionContext();
            ctx.putLong("minId", start);
            ctx.putLong("maxId", end);
            plan.put("partition" + i, ctx);

            if (i + 1 < count) {
                start = Math.addExact(end, 1);
            }
        }
        return plan;
    }
}
~~~

If `firstId=1`, `lastId=11`, and `gridSize=3`, the result is `1..4`, `5..8`, `9..11`. Every ID belongs to one slice; the method only calculates boundaries and **does not create threads or services**. Empty sources must be handled explicitly via skip/no-op; this example assumes a non-empty ID range and checks for `long` overflow using `Math.addExact`.

In practice, `firstId`/`lastId` or key lists should be **locked per job instance** from a snapshot, cutoff, or manifest table. Do not run a fresh `MAX(id)` query on restart if data may have changed in the meantime.

### Choosing a Strategy Based on Data Shape

| Splitting Strategy | Advantage | Risk / Mitigation |
|---|---|---|
| ID ranges | Easy to verify disjointness; index-friendly queries | Uneven ID distribution can cause worker skew |
| Time ranges | Convenient for timestamped data and partition pruning | Late-arriving events, timezone boundaries, duplicate timestamps |
| Key hashing `hash(key) % N` | Can distribute evenly with a good hash | Hard for queries to leverage range indexes; `N` must stay fixed on restart |
| Manifest of ID/file groups | Locks workset clearly; handles sparse/skewed data | Extra planning cost and manifest storage |
| Tenant-based partitioning | Tenant isolation, convenient observability | Large tenants overwhelm small tenants |

If 80% of records fall inside a single ID range, adding more service instances will not speed up the slowest partition. Re-split by record count, key distribution, or estimated cost before increasing concurrency.

## 5. Configuring Spring Batch Integration: Manager and Worker Services

This is a **Spring Batch 5.x integration skeleton** showing responsibility boundaries clearly. A production app needs `JobRepository`, transaction managers, message channels, inbound/outbound adapters, queues, credentials, and reader/writer beans. Depending on the Spring Batch Integration version, builder APIs and adapter configurations may vary; compile and test against your project's pinned versions.

### Required Dependencies and Services

Typically you use Spring Batch core, `spring-batch-integration`, Spring Integration with your broker adapter, JDBC/driver libraries, and matching Spring Boot starters. To prevent version conflicts, manage Spring Batch/Spring Integration dependencies through your Spring Boot version's BOM or dependency management. Both services must use **compatible Spring Batch metadata schemas**.

Separate into two logical applications:

~~~text
manager-service
  Job / JobLauncher
  Partitioner + RemotePartitioningManagerStepBuilder
  outboundRequests -> broker request queue
  broker reply queue -> inboundReplies
  JobRepository

worker-service
  broker request queue -> inboundRequests
  RemotePartitioningWorkerStepBuilder
  step-scoped reader + processor + writer
  outboundReplies -> broker reply queue
  JobRepository (same metadata DB)
~~~

The `workerStep` name on the manager side must match the actual worker step name on the worker service side. Do not launch a new job per request; workers execute the `StepExecution` created by the manager.

### Manager: Creating Remote Partition Requests

Example building the manager step from provided beans (channel/broker initialization is shown separately):

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.integration.partition.RemotePartitioningManagerStepBuilder;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.messaging.MessageChannel;

// Inside manager @Configuration:
@Bean
Step partitionManagerStep(
        JobRepository jobRepository,
        Partitioner orderIdPartitioner,
        @Qualifier("outboundRequests") MessageChannel requests,
        @Qualifier("inboundReplies") MessageChannel replies) {

    return new RemotePartitioningManagerStepBuilder(
            "partitionManagerStep", jobRepository)
        .partitioner("processOrdersWorkerStep", orderIdPartitioner)
        .gridSize(12)
        .outputChannel(requests)
        .inputChannel(replies)
        .build();
}
~~~

A `Job` bean starts with `partitionManagerStep`. `gridSize(12)` suggests splitting into 12 parts, while the `Partitioner` determines the actual number of entries in the `Map`. Pod and listener thread counts are governed by deployment/listener settings, not by `gridSize`.

Besides receiving replies over a channel, some remote partitioning setups configure the manager to poll results from the repository. Either way, control how aggregation finishes, polling/timeouts, late replies, and state consistency.

### Worker: Creating the Proper Reader per StepExecution

Assume a simple business table:

~~~sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    processed BOOLEAN NOT NULL DEFAULT FALSE
);
~~~

The reader pulls boundaries from `stepExecutionContext`. The `@StepScope` annotation instantiates a bean per worker `StepExecution` rather than sharing one cursor across partitions. SQL sorts by a unique key for stable checkpoints.

~~~java
import javax.sql.DataSource;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean
@StepScope
JdbcCursorItemReader<Long> ordersReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['minId']}") Long minId,
        @Value("#{stepExecutionContext['maxId']}") Long maxId) {

    return new JdbcCursorItemReaderBuilder<Long>()
        .name("ordersRangeReader")
        .dataSource(dataSource)
        .sql("SELECT id FROM orders "
           + "WHERE id >= ? AND id <= ? ORDER BY id")
        .preparedStatementSetter(ps -> {
            ps.setLong(1, minId);
            ps.setLong(2, maxId);
        })
        .rowMapper((rs, n) -> rs.getLong("id"))
        .build();
}
~~~

Example writer setting a fixed value so **repeating the same ID causes no new effect**:

~~~java
import javax.sql.DataSource;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;

@Bean
JdbcBatchItemWriter<Long> ordersWriter(DataSource dataSource) {
    return new JdbcBatchItemWriterBuilder<Long>()
        .dataSource(dataSource)
        .sql("UPDATE orders SET processed = TRUE WHERE id = :id")
        .itemSqlParameterSourceProvider(
            id -> new MapSqlParameterSource("id", id))
        .build();
}
~~~

The reader SQL intentionally **omits `processed = FALSE`**, because the writer mutates that column while reading proceeds. Filtering on a mutated status can shift the result set, especially with paging readers or positional checkpoints, causing skips or duplicates on restart. Production systems also need snapshot/cutoff controls so new records do not appear mid-job-instance.

Worker step configured on the request channel:

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.integration.partition.RemotePartitioningWorkerStepBuilder;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.messaging.MessageChannel;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
Step processOrdersWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        @Qualifier("inboundRequests") MessageChannel requests,
        @Qualifier("outboundReplies") MessageChannel replies,
        JdbcCursorItemReader<Long> ordersReader,
        JdbcBatchItemWriter<Long> ordersWriter) {

    return new RemotePartitioningWorkerStepBuilder(
            "processOrdersWorkerStep", jobRepository)
        .inputChannel(requests)
        .outputChannel(replies)
        .<Long, Long>chunk(250, transactionManager)
        .reader(ordersReader)
        .writer(ordersWriter)
        .build();
}
~~~

In this example, each partition processes chunks of up to 250 items. `chunk size` governs items per transaction; it **does not dictate** the number of worker services. Both manager and workers share the `JobRepository`, while each worker needs its own process-local beans and connection pool.

### Connecting Channels to the Message Broker

In Spring Integration, a common wiring pattern is:

~~~text
MANAGER:
  outboundRequests --(AMQP outbound adapter)--> queue batch.partition.requests
  inboundReplies  <--(AMQP inbound adapter)--- queue batch.partition.replies

WORKER:
  inboundRequests <--(AMQP inbound adapter)--- queue batch.partition.requests
  outboundReplies --(AMQP outbound adapter)--> queue batch.partition.replies
~~~

This is a **routing diagram**, not code that automatically declares queues. You must configure adapters/integration flows with `ConnectionFactory`, serialization converters, delivery modes, consumer concurrency, acknowledgments, error channels, and dead-letter/error policies. Request queues require appropriate durability; replies need execution correlation and must reach the right manager when multiple runs happen concurrently.

**A common pitfall:** by default Spring Batch Integration sends `StepExecutionRequest` (containing metadata IDs); do not invent a custom JSON payload carrying business data and assume it is standard remote partitioning. If you build a custom service-to-service protocol over HTTP/gRPC, you must implement equivalent correlation, leasing, duplicate dispatch prevention, restart handling, and metadata updates yourself. Brokers provide redelivery, not protection against running two copies of the same partition when ACKs are mishandled.

## 6. Operating Workers as Real Services

### Packaging and Deployment

You can use **a single image with manager/worker profiles**, or split into two separate images. Separate images allow independent permissions and releases; a single image simplifies version compatibility. In either case, workers **must not automatically launch the entire job** at startup:

~~~yaml
# application-worker.yml: illustrative configuration
spring:
  batch:
    job:
      enabled: false

app:
  batch:
    request-queue: batch.partition.requests
    reply-queue: batch.partition.replies
    consumer-concurrency: 2
~~~

The `app.batch.*` keys are **custom application properties** that must be bound to Integration adapters. They do not automatically create queues, listeners, or channels. `spring.batch.job.enabled=false` disables Spring Boot's automatic job launch at startup, fitting a worker service that only waits for messages.

On Kubernetes, a practical topology is:

- **Manager** runs as a `Job` triggered by schedule, workflow, or operator command. It stays alive long enough to collect final results.
- **Workers** run in a `Deployment` always ready to consume requests; replicas can scale based on queue depth or schedule.
- **Broker and JobRepository** have independent lifecycles with durable storage instead of living inside a short-lived job container.
- Resource `requests/limits`, `readiness`, `terminationGracePeriodSeconds`, log correlation, secrets, and network policies are configured per role.

~~~mermaid
flowchart LR
    CJ[CronJob or orchestration] --> MJ[Kubernetes Job<br/>Manager]
    MJ --> Q[(Durable request queue)]
    Q --> DP[Worker Deployment]
    DP --> A[Pod A]
    DP --> B[Pod B]
    DP --> C[Pod C]
    MJ --> Repo[(Metadata DB)]
    A --> Repo
    B --> Repo
    C --> Repo
~~~

Autoscaling workers does not make the manager rebuild its partition plan. As worker counts change, queued partitions are distributed according to available capacity, provided message transport is durable, shutdown/draining works properly, and already-running partitions do not overlap.

### Calculating Concurrency and Connection Budgets

Suppose:

- The manager creates `P = 24` partitions.
- The system has `N = 4` active worker pods.
- Each pod allows `L = 2` concurrent partitions.
- Each partition may use one JDBC connection for transactions and one reader cursor connection depending on reader/transaction configuration.

The theoretical ceiling of concurrently executing partitions is:

\[
C_{\mathrm{max}} = \min(P, N \times L) = \min(24, 4 \times 2) = 8
\]

Scaling up to 8 pods while keeping `L=2` raises the ceiling to 16, provided the database, pool, IOPS, and lock waits can sustain it. This example highlights that **partition count is work granularity, while worker count is serving capacity**; never use one number for both purposes.

Connection budgets should cover the entire cluster:

\[
C_{\mathrm{DB,total}} \approx
N_{\mathrm{pods}}\times C_{\mathrm{perPod}} +
C_{\mathrm{manager}} + C_{\mathrm{otherServices}}
\]

This is an **estimate of potentially opened connections**, not a claim that all are continuously active. Reader cursors may hold connections outside transactions depending on reader type; measure active/idle/pending connections directly on the JDBC pool and DB server. Likewise, the broker has its own connection/channel limits, consumer prefetch, in-flight messages, and throughput limits. Do not increase parallelism merely because worker CPUs have headroom.

### Backpressure Instead of Unbounded In-Flight Work

When the broker queues messages faster than workers process them, enforce practical limits:

- Set `gridSize` large enough that workers do not starve, without creating excessive `StepExecution`s and metadata.
- Bound listener concurrency; avoid unbounded executors or infinitely growing internal queues.
- Cap pending messages, prefetch, pool connections, and concurrent retries within budget.
- If downstream imposes quotas, apply appropriate rate limiters, circuit breakers, or throttling on workers.
- When queues grow, diagnose the root cause: insufficient workers, partition skew, slow SQL, DB locks, or broker bottlenecks.

## 7. Retry, Restart, and Distributed Failure Modes

Remote partitioning introduces failure boundaries across **broker, worker, repository, and business data**. Those operations typically do not participate in a single distributed transaction.

| Scenario | Symptom | Safe Response |
|---|---|---|
| Worker dies before receiving request | Request stays queued | Another healthy consumer picks it up per broker semantics |
| Worker dies mid-chunk | Uncommitted chunk rolls back; earlier chunks may have committed | Restart from checkpoint; verify idempotent writer |
| Worker commits data before ACKing request | Broker may redeliver message | Prevent concurrent duplicate execution of the `StepExecution`; repeated writes must be safe |
| Reply to manager is lost | Metadata may be `COMPLETED` while manager waits for timeout | Check `JobRepository` and correlation; avoid blindly re-dispatching duplicates |
| Manager service stops mid-job | Workers may still be running | Ensure no two managers coordinate the same execution; recover and reconcile status |
| Broker disconnects | Delayed requests/replies, some messages redelivered | Use finite timeouts, backoff retries, and monitor queues and DLQ |
| Input changes on restart | ID ranges/dataset shift | Lock plan/cutoff to `JobInstance` and keep naming consistent |
| Mixed worker versions | A worker cannot parse new metadata/schema | Use rolling-upgrade compatibility or versioned queues/protocols |

### StepExecution and Duplicate-Execution Prevention

Each partition has its own `StepExecution`, yet broker redelivery **does not guarantee safety on its own**. If an old worker is still processing after a network glitch while the broker hands the same partition to a new worker, business side effects can happen twice. You need to:

1. Enforce that only one worker executes the same `StepExecution` at a time via consumer design, state checks, and recovery policy.
2. Enforce business constraints at the target: unique keys, upserts, compare-and-set, deduplication tables, or idempotency keys.
3. On worker stop/redeploy, stop accepting new work and drain in-flight tasks within a finite deadline.
4. Only requeue or manually reset state after confirming no old worker is still active.

For side effects such as sending emails, calling payment APIs, or publishing messages, `JobRepository` cannot guarantee exactly-once across multiple systems. Use a **transactional outbox**, immutable request IDs, downstream idempotency, and result reconciliation when needed.

### Restarting the Right JobInstance

Spring Batch identifies a `JobInstance` by job name and identifying `JobParameters`. If a job uses `businessDate=2026-11-26` and fails on 2 of 12 partitions, restarting requires **the same identifying parameters** to reuse prior metadata. Adding a fresh `run.id` usually creates a new job instance and can re-run already-completed slices.

With a restartable `ItemStream` reader, stable stream name, deterministic SQL ordering, and unchanged partition plan, workers can resume from the checkpoint stored in `ExecutionContext` per step policy. Partitions already `COMPLETED` do not normally rerun on a standard restart. Never assume all external side effects are guaranteed once-only simply because checkpoints exist.

### Impact of Retry Storms

If dozens of workers hit database timeouts simultaneously and retry immediately, the system piles extra load onto the exact bottleneck. Use bounded retries with backoff and jitter, distinguish transient errors from data errors, and record skips when permitted. Waiting too long on networks/pools inside a transaction holds database locks and connections; cap timeouts and consider separating outbox writes from event emission.

## 8. Monitoring and Bottleneck Diagnosis

Measure effectiveness by **wall-clock time, throughput, and data correctness**, not just pod count or messages/second. Key metrics:

| Layer | What to Observe | Action if Abnormal |
|---|---|---|
| Manager | Total partitions, `COMPLETED`/`FAILED`/`STARTED`, manager duration, timeouts, reply correlation | Identify incomplete partitions or lost replies |
| Worker | `readCount`, `writeCount`, commits/rollbacks, retries/skips, per-`StepExecution` duration | Locate slow partitions or broken reader checkpoints |
| Queue | Pending, unacked, redeliveries, DLQ, consumer count, oldest-message age | Distinguish missing consumers from broker congestion |
| Database | JDBC pool active/pending, SQL latency, lock waits, DB CPU/IOPS | Reduce concurrency or optimize SQL/indexes before adding workers |
| JVM/Kubernetes | CPU, heap, GC, pod restarts, OOMKilled, throttling, health checks | Diagnose per-service resource failures |
| Business | Expected/processed record counts, duplicate IDs, missing events, cutoff lag | Verify correctness after restarts and replays |

Include `jobExecutionId`, `stepExecutionId`, `partitionName`, `stepName`, and `workerInstanceId` in logs to trace any item back to its exact execution. A worker SQL error may not show full details in manager logs.

### Runbook: Manager Reports Partition Timeout

1. Locate the relevant `stepExecutionId` in `JobRepository` and inspect its status, checkpoint, and last commit time.
2. Check request/reply queues, unacked messages, and dead-letter queues; identify which worker actually received the request.
3. Correlate worker logs/health with metadata to determine whether the worker is still running or dead.
4. If the worker is still active, do not manually re-dispatch the same partition. If the worker is dead, check committed chunks and restart conditions.
5. Recover using the same job instance/partition plan per application procedure; do not alter ranges or create a new job instance just to bypass a timeout.
6. After completion, reconcile business data, especially side effects that might execute twice.

### Controlled Performance Testing

Run the same data snapshot at 1, 2, 4, and 8 concurrent workers. Record runtime `T_p`; speedup and efficiency:

\[
S(p) = \frac{T_1}{T_p},\qquad E(p) = \frac{S(p)}{p}
\]

For example, if one worker takes 100 minutes and four workers take 34 minutes, then `S(4) \approx 2.94` and `E(4) \approx 0.74`. If scaling from 4 to 8 barely changes runtime, investigate SQL locks, network, broker latency, partition skew, GC, or pool wait times before adding more replicas.

## 9. Security, Version Compatibility, and Service Operations

Splitting services enables scaling but expands operational surface area:

- **Least privilege:** the manager needs permissions to publish requests and receive replies; workers consume requests, publish replies, and access only the tables they process. Both need appropriate access to the `JobRepository` metadata schema.
- **Secure connections:** TLS to databases/brokers; store credentials in a secret manager or runtime secrets, never hardcoded in images, messages, or logs.
- **Network policy:** restrict traffic between workers and unrelated systems; protect the metadata DB as well.
- **Schema/protocol versioning:** manager and workers must agree on metadata schema, step names, serializers, and `ExecutionContext` types. During rolling upgrades, plan backward compatibility or versioned queues.
- **Graceful shutdown:** pause/close listeners before closing datasources/brokers; wait for in-flight tasks to finish within an operational deadline or cleanly leave state for safe restart.
- **Cluster-wide limits:** total DB pools, broker channels, worker concurrency, and retries must stay within system capacity; autoscaling does not automatically expand downstream quotas.
- **Observability:** dashboards for manager, workers, broker, database, and business outcomes, plus alerts for long-running partitions or stale messages.

With brokers that redeliver messages, bind ACK policy to safe processing outcomes. ACKing too early can lose requests when a worker crashes; ACKing too late can cause redelivery after data has already committed. That is why idempotent design must exist even when retry/restart is configured.

## 10. Architectural Decisions Based on Real Resources

| Condition | Option to Consider |
|---|---|
| One JVM is not saturated and simply needs more threads | Local partitioning or multi-threaded step, after verifying thread safety |
| Data splits independently and workers can read/write directly from multiple machines | **Remote partitioning** |
| Manager reads data centrally and wants to distribute chunk processing | Remote chunking |
| Independent workflows/stages can run concurrently | Parallel steps/flows |
| Database is already the bottleneck with no spare IOPS/connections | Optimize queries/transactions first; adding workers may slow things down |
| No shared JobRepository, durable broker, or reconciliation yet | Consider simpler deployment until the operational foundation is ready |

Remote partitioning shines when each partition is a **sufficiently large, independent unit of work**, request transport cost is small compared to processing cost, and the system can recover accurately from checkpoints when workers fail.

## 11. Practice Checklist

- [ ] Partition plan has stable names, zero overlap, and an explicit cutoff/snapshot.
- [ ] Manager and workers use compatible `JobRepository` and metadata schemas.
- [ ] `StepExecutionRequest` carries the proper identifiers; workers read the `ExecutionContext` of that exact step.
- [ ] Request/reply queues have durability, correlation, timeouts, and DLQ configured.
- [ ] Stateful readers use `@StepScope`; writers and singleton beans are verified thread-safe.
- [ ] By design, only one worker executes a given partition at a time; duplicate requests remain safe for business data.
- [ ] Restarts reuse identifying `JobParameters` and checkpoints; side effects are idempotent.
- [ ] Pools, concurrency, prefetch, and retries are bounded by cluster-wide budgets.
- [ ] Metrics and logs carry `jobExecutionId`/`stepExecutionId`/partition/worker instance.
- [ ] Tested mid-chunk worker crash, lost replies, broker reconnect, manager restart, and rolling deployment.

## 12. Exercises and Self-Check Questions

### Exercise 1 — Splitting 1,001 Records

Given ID range `1..1001` and `gridSize=6`, compute the boundaries of each partition produced by `OrderIdPartitioner`. Write tests verifying no ID is duplicated or missed, and explain why six partitions can be executed by two worker services.

### Exercise 2 — Designing the Service Diagram

Model the manager running as a scheduled job and workers running as three service instances. Draw request/reply queues, the metadata DB, and the business data source. Mark which component needs read/write permissions where, plus where TLS/secrets and metrics are configured.

### Exercise 3 — Fault Injection Testing

While a worker is processing a partition, deliberately kill the process after several chunk commits. Observe metadata, queue redelivery, and business data; restart the same `JobInstance`. Design safeguards preventing two workers from executing the same partition concurrently and a reconciliation check for correctness.

### Exercise 4 — Measuring Bottlenecks

The manager creates 32 partitions. Each worker pod processes at most two partitions. Run with 2, 4, and 8 pods; measure duration, read/write counts, JDBC wait times, broker queue age, and the slowest partition's runtime. Explain why scaling to eight pods may fail to raise throughput if the source table suffers lock contention.

**Self-check questions:** Why is `gridSize` not the number of service instances? Why must the manager and workers agree on the same `stepName` and metadata? When a reply is lost, why should you not immediately re-send the request? What distinguishes restarting a job instance from launching a new job instance? When using HTTP/gRPC instead of a message broker, what coordination mechanisms must the system implement itself?

**Conclusion:** Remote partitioning with services lets Spring Batch scale from threads inside one JVM to independently scalable processes. A successful design must simultaneously ensure **clean partitioning, consistent metadata, reliable request/reply transport, recoverable checkpoints, and idempotent business effects**. Adding workers only pays off when the data, broker, database, and actual resource budget allow it.
