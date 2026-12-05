# Connection Pools with Multiple Workers in Spring Batch

## 1. Why Does Adding Workers Make a Job Slower?

Suppose a Spring Batch job processes 20 million orders per day. Running with a single worker takes 90 minutes. Operations scales out to **8 worker pods**, each with **8 threads**, expecting a dramatic drop in runtime. After scaling, however:

- Worker CPU stays at only 25–40%, even though many threads are running.
- HikariCP throws `Connection is not available, request timed out`.
- PostgreSQL accumulates sessions, increasing lock waits and transaction duration.
- `JobRepository` updates checkpoints slowly; retries/restarts cause reprocessing.
- Total processing time increases from 90 to 110 minutes instead of dropping.

**Worker concurrency is not free database concurrency.** Each pod may own one or more connection pools; when scaling horizontally, the ceiling of **openable** connections grows with pod count. Reader cursors, writer transactions, and the metadata repository acquire and release connections differently.

This lesson, **"Connection Pools with Multiple Workers,"** sits in the **Database scaling** chapter of `SPRING_BATCH_SCALING_OPERATIONS`. The module focuses on scaling Spring Batch for large data workloads via multi-threaded steps, parallel steps, partitioning, and distributed models while diagnosing bottlenecks, ensuring thread safety, handling retries/restarts, and matching architecture to physical resources.

After this lesson, you will be able to:

1. Distinguish **worker threads**, **`StepExecution`**, **JDBC connections**, and **connection pools**.
2. Compute connection budgets **per process** and **cluster-wide**, including managers, workers, and `JobRepository`.
3. Configure bounded HikariCP pools; understand `maximumPoolSize`, `minimumIdle`, `connectionTimeout`, `maxLifetime`, and metrics.
4. Identify **pool starvation**, long-running transactions, connection-holding reader cursors, and nested transactions.
5. Choose appropriate concurrency and chunk sizes rather than blindly enlarging pools.
6. Build benchmarks and runbooks measuring CPU, I/O, lock waits, connection pending counts, retries/restarts, and data correctness.

The primary examples use **Java 17+, Spring Batch 5.2.x, Spring Boot 3.x, HikariCP, and PostgreSQL**. For Spring Batch 6.x / Spring Boot 4.x, check APIs, imports, and repository configuration for your version.

## 2. Mental Model: One Thread Does Not Necessarily Hold One Connection

A `DataSource` supplies JDBC connections. HikariCP manages a **bounded pool** and lends/returns connections via `getConnection()`/`close()`. With pooling, calling `close()` at the application layer typically **returns the connection to the pool** rather than immediately closing the physical socket.

~~~mermaid
flowchart LR
    subgraph Worker["Single worker process"]
        T1["Chunk thread A"] --> P[Business Hikari pool]
        T2["Chunk thread B"] --> P
        T3["Chunk thread C"] --> P
        RD["Reader / writer"] --> P
        T1 --> M[Metadata Hikari pool]
    end
    P --> DB[(Business database)]
    M --> META[(Batch metadata database)]
~~~

**There is no fixed one-to-one mapping between threads and connections:**

- A thread doing pure CPU work may **hold zero JDBC connections**.
- A transaction can hold a connection from its first SQL statement until commit or rollback.
- `JdbcCursorItemReader` may hold a cursor/connection across multiple chunks, **separate** from the writer's transaction connection depending on configuration.
- Calling a `@Transactional(propagation = REQUIRES_NEW)` service while an outer transaction already holds a connection may require **an additional connection**.
- A worker may connect to both the business DB and metadata DB via **two distinct `DataSource`s/pools**.
- `StepExecution` and thread are distinct concepts; partitioning creates multiple executions, whereas a multi-threaded step can run multiple threads inside one execution.

A connection pool is a **resource throttle**—it does not create extra CPU or IOPS. Too small a pool stalls threads; too large a pool inflates DB sessions, server memory, lock contention, and context switching. Increasing `maximumPoolSize` does not automatically speed up SQL execution.

### Commonly Confused Numbers

| Parameter / metric | Unit | Meaning |
|---|---|---|
| `gridSize` | Partition count hint during planning | Does not spawn that many threads or pods |
| Worker replicas | Processes / containers | Each replica typically maintains its own pools |
| Executor `maxPoolSize` | Max threads in an executor | Not equal to active DB connections |
| Hikari `maximumPoolSize` | Max connections in **one pool instance** | Not the cluster-wide connection cap |
| Hikari `minimumIdle` | Idle connections the pool tries to maintain | Not the number of connections running SQL |
| `active connections` | Connections currently borrowed | DB may still be idle if clients hold them long |
| `idle connections` | Connections ready to borrow | Does not imply worker logic is finished |
| `pending/awaiting` | Threads waiting for a connection | Sustained pending signals pool contention |
| `connection timeout` | Wait limit to borrow a connection from pool | Distinct from query/transaction/network timeouts |
| `max_connections` | Session ceiling at the database | Shared across all applications, not just batch |

## 3. Connection Analysis by Spring Batch Execution Model

| Architecture | Unit of concurrency | Connection pool impact |
|---|---|---|
| **Sequential step** | Single execution, sequential | Minimal concurrency, though cursor reader may hold connection long |
| **Multi-threaded step** | Multiple chunk threads in one `StepExecution` | Concurrent transactions on one pool; reader must be thread-safe |
| **Parallel steps/flows** | Multiple `StepExecution`s in one JVM | Steps share pools and compete for connections |
| **Local partitioning** | Multiple worker `StepExecution`s in one JVM | Concurrent reader cursors + writer transactions on one process pool |
| **Remote partitioning** | Partitions across multiple processes | Pool ceiling **multiplies by pod count**; metadata traffic also increases |
| **Remote chunking** | Manager reads; workers process/write chunks | Manager has reader pool; workers have writer pools; budget cluster-wide |
| **Remote step (Spring Batch 6.x)** | One logical step executed remotely | Shifts where connections are opened; does not split a step into N partitions |

In remote partitioning, if the manager creates 64 partitions across 4 worker pods, and each pod runs at most 2 concurrent executions:

\[
C_{\mathrm{active}}\le \min(64,4\times 2)=8
\]

This bounds **concurrently running executions**, not a guarantee that the DB only needs 8 connections. Each execution may hold a cursor and open writer transactions at overlapping times, while the metadata pool carries its own traffic.

~~~mermaid
flowchart TB
    M[Partition manager] --> Q[(Request broker)]
    Q --> W1["Worker pod 1: pool max 12"]
    Q --> W2["Worker pod 2: pool max 12"]
    Q --> W3["Worker pod 3: pool max 12"]
    Q --> W4["Worker pod 4: pool max 12"]
    W1 --> D[(Business DB)]
    W2 --> D
    W3 --> D
    W4 --> D
    M --> R[(JobRepository)]
    W1 --> R
    W2 --> R
    W3 --> R
    W4 --> R
~~~

Four pools with `max=12` create a configured ceiling of **48 connections** to the business DB, not 12. Scaling to 16 pods with the same pool max pushes the ceiling to 192, even if each pod only has a few active threads.

## 4. Cluster-Wide Connection Budgeting

Treat each **database instance** as a finite budget. A conservative configuration ceiling is:

\[
C_{\mathrm{configured}}=
\sum_{r \in \mathrm{roles}}
N_r\times P_r + C_{\mathrm{other}}
\]

Here `N_r` is the maximum co-existing pods of role `r`, `P_r` is each pod's pool max to that DB instance, and `C_{\mathrm{other}}` is the allocation for other applications. It must satisfy:

\[
C_{\mathrm{configured}}\le C_{\mathrm{usable}}
\]

`C_{\mathrm{usable}}` is the connection capacity DBAs actually allocate to workloads **after reserving headroom** for administration, monitoring, failover, and bursts. This is **upper-bound budgeting**, not active connection count or permanently open pool sessions.

### Business DB Example

Suppose PostgreSQL allows 250 connections; reserving 50 for ops and bursts leaves a budget of **200**.

| Connection source | Instances | Pool max per instance | Ceiling |
|---|---:|---:|---:|
| Web/API and other apps | — | — | 50 |
| Manager with business queries | 2 | 6 | 12 |
| Workers | 8 | 14 | 112 |
| **Total** | | | **174** |

Remaining headroom is `200 - 174 = 26`. If workers scale from 8 to 12 pods while keeping `max=14`, workers alone can open 168 connections; total becomes `50 + 12 + 168 = 230`, **exceeding the 200 budget**. Resist blindly raising `max_connections`: if DB CPU, I/O, or locks are already saturated, adding sessions usually worsens contention.

### Separate Metadata DB Example

Assume the metadata database has its own 100-connection budget:

| Source | Instances | Pool max | Ceiling |
|---|---:|---:|---:|
| Manager | 2 | 5 | 10 |
| Workers | 8 | 3 | 24 |
| Monitoring/ops/other | — | — | 20 |
| **Total** | | | **54** |

The metadata DB retains 46 headroom. **Do not add** the 54 metadata connections to the 174 business connections against a single `max_connections` if they are two independent DB instances. Conversely, if business and metadata are just two schemas/databases on **the same PostgreSQL instance**, all pools targeting that instance share one combined limit.

### Scenarios Requiring Extra Safety Margin

- **HPA / autoscaling:** budget using `maxReplicas`, not current pod count.
- **Rolling deployments:** old and new pods briefly coexist; account for `maxSurge`.
- **Manager HA:** two manager instances may maintain pools even if only one launches jobs.
- **Multiple `DataSource`s:** one pod might open business, metadata, and read-replica pools.
- **Multiple application contexts/tenants:** risk of accidentally instantiating extra `HikariDataSource`s.
- **Migrations / monitoring:** require connections even during peak batch load.
- **Database proxies / PgBouncer:** change server-session math depending on pooling mode; they do not eliminate locks, contention, or checkpoint semantics.

## 5. Sizing Worker Concurrency Around Real Connection Usage

A rough **per-pod** estimate:

\[
T_{\mathrm{active}}\times K_{\mathrm{conn/exec}}
\lesssim P_{\mathrm{businessPool}}
\]

`T_{\mathrm{active}}` is concurrent executions needing DB access; `K_{\mathrm{conn/exec}}` is the number of connections **held concurrently based on measured behavior**, not a constant guaranteed by Spring Batch. If each partition holds a cursor connection while its writer borrows an additional transaction connection, `K` can exceed 1. If a reader reads files, the processor is CPU-bound, and the writer only touches the DB briefly, usage looks very different.

### Avoid Applying "Two Connections per Worker" Blindly to Every Job

For example, suppose a pod runs 6 active partitions where each reader holds a cursor connection for the entire step and 6 writer transactions can run concurrently. A pool max of 6 may block writers waiting on connections even though readers are operating normally. Conversely, a file reader uses zero business DB connections during reads.

Instead of a rigid formula:

1. Measure **connection hold times** for readers, writers, and transactions.
2. Measure `active/idle/pending` during peak bursts, not just averages.
3. Compute the cluster-wide budget and DB limits.
4. Lower concurrency or fix transactions if the DB is overloaded.
5. Increase pool size only when DB headroom exists **and** metrics prove pool waiting is the bottleneck.

## 6. Basic HikariCP Configuration with Spring Boot

For **a single `DataSource`** auto-configured by Spring Boot using HikariCP:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://db.internal:5432/business
    username: ${DB_USER}
    password: ${DB_PASSWORD}
    hikari:
      pool-name: business-batch-pool
      maximum-pool-size: 12
      minimum-idle: 2
      connection-timeout: 30000
      validation-timeout: 5000
      idle-timeout: 600000
      max-lifetime: 1800000
      keepalive-time: 120000
~~~

These are **illustrative values**, not universal defaults for every workload. Hikari duration properties here use milliseconds. Align them with database, network, and proxy timeouts and test at realistic pod counts. Never commit real credentials to source control; reference environment variables instead.

| Property | Role | Common misconfiguration |
|---|---|---|
| `maximumPoolSize` | Total connection cap for **one pool** | Too low causes waits; too high overloads the DB |
| `minimumIdle` | Target idle count maintained by pool | Many replicas holding idle connections wastes slots |
| `connectionTimeout` | Wait limit before failing a borrow | Too long masks stalls; too short trips transient timeouts |
| `validationTimeout` | Timeout for validating a connection | Should not exceed acquisition timeout |
| `idleTimeout` | How long an idle connection stays before eviction | Does not bound transaction duration |
| `maxLifetime` | Max physical connection age (does not kill active use immediately) | Longer than network idle lifetime causes stale connections |
| `keepaliveTime` | Periodic liveness probe on idle connections | Must coordinate with `maxLifetime` and network infra |
| `leakDetectionThreshold` | Warns on long-held connections | Valid long cursors/transactions may trigger false positives |
| `poolName` | Pool identifier in logs and metrics | Duplicate names obscure business vs. metadata metrics |

HikariCP has its own defaults; never assume `minimumIdle` is small unless explicitly configured. Many pods holding high idle counts consume DB sessions even while doing nothing.

### Pool Timeout Is Not SQL Timeout

~~~text
Hikari connectionTimeout:
    Can a connection be borrowed from the pool in time?

JDBC queryTimeout / PostgreSQL statement_timeout:
    How long can a single SQL statement execute?

Spring transaction timeout:
    What is the time limit for a business transaction?

Driver socket/network timeout:
    How long to wait for database I/O?
~~~

When seeing `Connection is not available, request timed out`, investigate acquisition and pool starvation first; raising `statement_timeout` does not create more connections.

## 7. Separating the Business Pool and the `JobRepository` Pool

Business workloads can hold connections for long periods via cursors and writers, while `JobRepository` needs timely access for status and chunk checkpoint updates. Sharing one small pool allows heavy business SQL to stall metadata writes. One pattern is **two Hikari pools** with isolated budgets:

~~~mermaid
flowchart TB
    J[Manager / Worker Spring Batch] --> BP[Business Hikari pool]
    J --> MP[Metadata Hikari pool]
    BP --> DB[(Business DB)]
    MP --> META[(JobRepository metadata DB)]
    T[TaskExecutor / StepExecution] --> BP
    T --> MP
~~~

**Separating pools does not automatically separate database instances**: if both pools point to the same PostgreSQL instance, they still share its `max_connections` ceiling. The benefit is budget allocation and preventing one workload type from exhausting all slots of the other **inside a single JVM**.

### Java Config for Two `HikariDataSource` Beans

~~~java
import com.zaxxer.hikari.HikariDataSource;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BatchDataSourcesConfiguration {

    @Bean(name = "businessDataSource", destroyMethod = "close")
    @ConfigurationProperties(prefix = "app.datasource.business")
    public HikariDataSource businessDataSource() {
        return new HikariDataSource();
    }

    @Bean(name = "batchMetadataDataSource", destroyMethod = "close")
    @ConfigurationProperties(prefix = "app.datasource.metadata")
    public HikariDataSource batchMetadataDataSource() {
        return new HikariDataSource();
    }
}
~~~

Example custom properties:

~~~yaml
app:
  datasource:
    business:
      jdbc-url: jdbc:postgresql://business-db:5432/app
      username: ${BUSINESS_DB_USER}
      password: ${BUSINESS_DB_PASSWORD}
      pool-name: business-pool
      maximum-pool-size: 12
      minimum-idle: 2
      connection-timeout: 30000
    metadata:
      jdbc-url: jdbc:postgresql://metadata-db:5432/batch
      username: ${BATCH_DB_USER}
      password: ${BATCH_DB_PASSWORD}
      pool-name: metadata-pool
      maximum-pool-size: 4
      minimum-idle: 1
      connection-timeout: 30000
~~~

**Note:** this snippet **only creates two pools**—it does not yet wire `JobRepository`. You must explicitly bind the metadata datasource and transaction manager according to your Spring Batch/Boot version, and ensure business steps use the business datasource and transaction manager. Never scatter `@Primary` randomly and assume the repository picked the right pool.

An integration test should verify:

1. Manager and remote workers reach the same **metadata DB/schema**, with `BATCH_*` tables in the expected place.
2. Readers and writers use **`businessDataSource`**, not inadvertently bound to the metadata datasource.
3. Even when the business pool is fully occupied, the metadata pool retains headroom.
4. Spring Boot does not silently create **a third pool** from overlapping auto-configuration.

If the two `DataSource`s point to separate databases/resource managers, business commits and metadata commits do not automatically participate in **a single distributed transaction**. Retries, restarts, outboxes, and idempotency must account for this boundary.

## 8. JDBC Cursor Readers Can Hold Connections Across Chunks

`JdbcCursorItemReader` is stateful: it holds a JDBC cursor, connection, and checkpoint position. With multiple partitions, each reader instance may hold a connection **from `open()` until `close()`**, while writer transactions concurrently borrow another connection.

~~~mermaid
sequenceDiagram
    participant R as JdbcCursorItemReader
    participant P as Business HikariCP
    participant D as PostgreSQL
    participant W as Chunk Writer
    R->>P: open(), acquire cursor connection
    P->>D: Open cursor/query
    loop Across multiple chunks
        R->>D: read() from cursor
        W->>P: Borrow transaction connection
        P->>D: INSERT/UPDATE batch
        W->>P: Commit, return transaction connection
    end
    R->>P: close(), return cursor connection
~~~

This diagram illustrates **one possible resource lifecycle**, not a guarantee that every driver/setup holds exactly two connections. `JdbcCursorItemReader` offers `useSharedExtendedConnection` and `ExtendedConnectionDataSourceProxy` options; do not enable them merely to save slots without understanding JDBC driver holdability and transaction semantics.

### Essential Measurements

- How long does each reader hold a connection between `open` and `close`?
- How many concurrent `StepExecution`s hold open cursors?
- Is the driver streaming by `fetchSize` or buffering the full result set?
- Does `JdbcCursorItemReader` use a connection separate from writer transactions?
- Is pool `active` near max despite low CPU because cursors hold connections?
- Are readers properly closed on exceptions, stops, and restarts?

### Cursor, Paging, and Keyset

| Reader | Strengths | Risks |
|---|---|---|
| `JdbcCursorItemReader` | Sequential streaming, keeps read position | Long-held connections; check driver streaming, fetch size, and checkpoints |
| `JdbcPagingItemReader` | Reads page by page, can release connections sooner | Requires unique/stable sort key and dataset snapshot |
| Custom keyset reader | `WHERE id > :lastId ORDER BY id` | Must implement committed-key checkpointing manually |
| File / object reader | Eliminates DB reader connections | Writers and metadata still hit DB; object storage can bottleneck |

Never swap reader types solely to shrink active connections at the expense of restartability. Paging/offset over mutating tables can skip or duplicate rows; keyset reading requires cutoffs/snapshots and explicit checkpoints.

## 9. Chunk Size and Connection Hold Duration

A chunk-oriented step typically processes a batch of items and commits:

~~~text
begin transaction
  read chunk items (per reader semantics)
  process items
  write batch
commit transaction + checkpoint
~~~

This is a simplified model; read-ahead, buffering, retries, skips, and cursor lifecycles affect exact timing. **`chunk(200)` does not open 200 JDBC connections.** Chunk size governs how long transactions hold connections, locks, memory, and rollback scope.

| Chunk size | Potential benefits | Risks |
|---|---|---|
| 10 | Short transactions, minimal re-reads on rollback | Frequent commits and metadata writes |
| 100 | Solid baseline for benchmarking | Depends on row size, SQL, and processor cost |
| 1000 | Lower commit overhead, efficient batch writes | Larger buffers/transactions, longer locks |
| 10000 | Efficient for cheap ops with ample memory | Heavy rollback/retry scope and long pool hold time |

If a processor performs HTTP calls inside an open transaction after SQL has executed, the connection stays pinned across the entire network wait—a classic reason Hikari `active` stays high while PostgreSQL CPU sits idle.

~~~java
// Illustrative anti-pattern: slow network call inside a DB transaction.
@Transactional
public void saveAndNotify(Order order) {
    repository.save(order);        // Transaction may already hold a connection.
    externalApi.send(order);       // Waiting on network; connection not yet returned.
}
~~~

This snippet illustrates a service method with application dependencies, not a complete Java class. Depending on the transaction manager, the connection may be acquired at the first SQL execution rather than method entry. The fix is typically **shortening transactions**, using an outbox/async event delivery with idempotency, and enforcing downstream timeouts/backpressure.

## 10. Nested Transactions and Pool Starvation

A dangerous failure mode occurs when every worker thread holds an outer transaction connection A and simultaneously calls a service requiring a new connection via `PROPAGATION_REQUIRES_NEW`:

~~~text
Business pool max = 8
8 threads hold 8 transaction connections
Each thread calls @Transactional(REQUIRES_NEW)
Each call must borrow a second connection
Pool has 0 idle -> 8 threads wait
Outer transactions cannot finish to return connections
=> acquisition timeout / pool starvation
~~~

Mitigations:

1. Lower concurrent outer transactions.
2. Redesign transaction boundaries if `REQUIRES_NEW` is unnecessary.
3. When nested transactions are unavoidable, **reserve extra connection headroom** assuming all threads enter that branch simultaneously.
4. Do not spawn untracked `CompletableFuture` / `@Async` DB tasks outside `TaskExecutor`/partition handler bounds.
5. Inspect Hikari `pending`, acquire p95, thread dumps, and DB waits before resizing pools.

An **unbounded** executor queue can also accumulate huge heaps of in-flight items even while active threads are blocked. Bound threads, queues, and dispatches to enforce **backpressure**.

## 11. Configuring a Bounded `TaskExecutor`

In Spring Batch 5.2.x, a multi-threaded step can use a `TaskExecutor`. Example configuring 4 chunk threads with a bounded queue:

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class BoundedChunkConcurrencyConfiguration {

    @Bean("chunkTaskExecutor")
    public ThreadPoolTaskExecutor chunkTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(16);
        executor.setThreadNamePrefix("batch-chunk-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(60);
        return executor;
    }

    @Bean
    public Step transformStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ItemReader<InputRow> reader,
            ItemProcessor<InputRow, OutputRow> processor,
            ItemWriter<OutputRow> writer,
            TaskExecutor chunkTaskExecutor) {

        return new StepBuilder("transformStep", jobRepository)
                .<InputRow, OutputRow>chunk(200, transactionManager)
                .reader(reader)
                .processor(processor)
                .writer(writer)
                .taskExecutor(chunkTaskExecutor)
                .build();
    }
}
~~~

`InputRow` and `OutputRow` are application DTO types, and reader/processor/writer/transaction manager must be valid beans. This snippet demonstrates executor wiring, **not a complete copy-paste runnable job**.

**Warning:** `taskExecutor(...)` runs multiple chunk threads inside **a single `StepExecution`**. With non-thread-safe readers such as `FlatFileItemReader` or `JdbcCursorItemReader`, adding threads causes duplicate/skipped items and corrupted checkpoints. `@StepScope` scopes instances per **`StepExecution`**, not per chunk thread.

When data can be sliced by ID, file, or time range, **partitioning** with separate `StepExecution`s and `@StepScope` readers is generally much easier to manage for cursors and checkpoints. In local partitioning, the executor caps concurrent partitions; in remote partitioning, cap consumer/process concurrency and per-pod pool budgets.

### Executor and Pool Sizes Need Not Match 1:1

Having 4 executor chunk threads and a Hikari pool max of 12 does not mean you should bump the executor to 12. If CPU, DB locks, or I/O are saturated, more threads hurt performance. Conversely, if 4 active partitions each hold a cursor while running writer transactions, a business pool max of 4 can starve. **Size both from measured connection hold times.**

## 12. Observing HikariCP and Spring Batch Together

HikariCP exposes active, idle, total, and waiting metrics; with Spring Boot Actuator/Micrometer, metrics typically carry the `hikaricp.connections.*` prefix depending on binder/version. Metrics are only actionable when tagged by **pool name and worker role**.

| Metric | Primary question | Interpretation |
|---|---|---|
| Hikari active | How many connections are borrowed? | Compare against max and duration; ignore brief single spikes |
| Hikari idle | Are connections available? | Always evaluate alongside `pending` |
| Hikari pending | How many threads are waiting for a connection? | Sustained pending warrants investigation |
| Hikari total/max | How many connections are open/allowed? | Multiply by pod count across the cluster |
| Connection acquire time | How long does borrowing take? | Compare p95/p99 before and after scaling |
| Connection usage time | How long is each connection held? | Separates long cursors from slow transactions |
| Acquire timeout errors | How often did borrows time out? | Should not rise as concurrency scales |
| Batch read/write/commit/rollback | Are partitions making forward progress? | Reconcile output counts and retry rates |
| JDBC query latency | Is the DB slow, or is the app holding idle connections? | Inspect SQL plans, wait events, and CPU/I/O |

**Never treat `active == max` alone as an error.** When `active == max` with `pending ≈ 0` and steady throughput, the pool is efficiently utilized. Sustained `pending`, rising acquire p95, and timeouts confirm pool pressure.

### Reading Hikari MXBean for Diagnostics

~~~java
import com.zaxxer.hikari.HikariDataSource;
import com.zaxxer.hikari.HikariPoolMXBean;

record PoolSnapshot(
        int active, int idle, int total, int waiting) {}

public final class PoolInspector {
    public static PoolSnapshot snapshot(HikariDataSource ds) {
        HikariPoolMXBean bean = ds.getHikariPoolMXBean();
        return new PoolSnapshot(
                bean.getActiveConnections(),
                bean.getIdleConnections(),
                bean.getTotalConnections(),
                bean.getThreadsAwaitingConnection());
    }
}
~~~

This is **diagnostic read logic**, not code to dynamically resize the pool per request. `getHikariPoolMXBean()` requires the datasource to be initialized; in Spring Boot, prefer Micrometer/Actuator over custom tight polling loops. Keep `businessDataSource` and `batchMetadataDataSource` metrics strictly separate.

### Avoiding High Metric Cardinality

~~~text
jobName, stepName, poolName, workerRole
  -> time series metrics: throughput, active, pending, latency

jobExecutionId, stepExecutionId, partitionName, workerInstanceId
  -> structured logs / traces for incident correlation
~~~

Execution IDs grow monotonically; attaching them as long-lived metric labels causes time-series cardinality explosions. Use low-cardinality tags to compare pools and job types, and place specific execution IDs into logs and traces.

### Same Active Count, Different Root Causes

- **A:** Hikari `active == max`, high PostgreSQL CPU, many active queries. Bottleneck is likely SQL, indexes, I/O, or DB CPU; adding connections usually does not help.
- **B:** Hikari `active == max`, low PostgreSQL CPU, threads waiting on network or sessions `idle in transaction`. Bottleneck is likely application code holding connections too long; inspect transaction boundaries.
- **C:** Hikari `active` low, `pending == 0`, job slow. Bottleneck is elsewhere—processor CPU, broker queue, file/object storage, or upstream APIs, not the pool.

## 13. Diagnosing with PostgreSQL

A **read-only** query summarizing sessions and wait events (assuming appropriate monitoring privileges):

~~~sql
SELECT state,
       wait_event_type,
       wait_event,
       count(*) AS connection_count
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state, wait_event_type, wait_event
ORDER BY connection_count DESC;
~~~

Set `application_name` in JDBC connection properties to group by service/role:

~~~sql
SELECT application_name,
       state,
       count(*) AS connections
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY application_name, state
ORDER BY connections DESC;
~~~

Key states and wait events to distinguish:

| PostgreSQL signal | Interpretation |
|---|---|
| `state = 'active'` | Session is actively executing a query or operation |
| `state = 'idle'` | Connection is open and awaiting commands; not inherently an error |
| `state = 'idle in transaction'` | Transaction is open but paused, potentially holding locks/snapshots |
| `wait_event_type = 'Lock'` | Waiting on a lock; enlarging pools often worsens contention |
| `wait_event_type = 'IO'` | Waiting on I/O; inspect query plans, storage, and caching |
| Many sessions with low DB CPU | Correlate transaction hold times and client thread activity |

If Hikari `active` is high while PostgreSQL reports `state = 'idle'`, the app likely borrowed connections without executing SQL at the instant sampled. Base conclusions on **thread dumps, transaction/connection hold times, and query traces**, never a single snapshot.

Avoid exposing raw `pg_stat_activity.query` text if SQL may contain sensitive literals; apply least-privilege DB roles and minimal logging.

## 14. Distinguishing Leaks, Long Transactions, and Retry Storms

| Anti-pattern | Symptoms | Fix |
|---|---|---|
| Creating `new HikariDataSource()` per item | Exploding pools/sockets, zero budget control | One pool per process/role, closed via Spring lifecycle |
| Scaling pods without updating budget | DB hits `max_connections` | Budget `replicas × pool max`, including HPA and surge |
| Slow HTTP calls inside DB transactions | High Hikari active, low DB CPU | Outbox/async delivery, shorten transactions |
| `REQUIRES_NEW` nested on every thread | Threads stall waiting for a second connection | Lower concurrency or remove nested transactions |
| Too many cursor readers | Active connections near max at step start | Reduce active partitions; evaluate paging and drivers |
| Large pool with writers hitting hot rows | Rising DB lock waits | Lower concurrency, optimize SQL/transactions |
| Immediate retries on pool timeout | Retry storm saturating the pool further | Apply backoff/jitter, rate limits, and circuit breakers |
| Metadata sharing business pool | Checkpointing stalls under business load | Split pools/budgets; verify transaction semantics |
| Unbounded executor queue | Heap growth, slow shutdowns | Use bounded queues and backpressure |
| Leak threshold set too low | Flood of "possible leak" warnings | Audit legitimate cursor/transaction durations first |

### Real Leaks vs. Intentionally Long-Held Connections

**A true leak** occurs when code fails to return a borrowed connection via lifecycle cleanup—for instance, forgetting `close()` after manual `getConnection()`, or storing a connection in a singleton field. By contrast, `JdbcCursorItemReader` intentionally holds its cursor until step completion, which can trigger `leakDetectionThreshold` even though `close()` runs properly at the end.

In manual JDBC code, always use `try-with-resources`:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import javax.sql.DataSource;

public long countRows(DataSource ds) throws Exception {
    try (Connection connection = ds.getConnection();
         PreparedStatement ps = connection.prepareStatement(
                 "SELECT count(*) FROM business_events");
         ResultSet rs = ps.executeQuery()) {
        rs.next();
        return rs.getLong(1);
    }
}
~~~

This snippet shows **a standalone helper method inside a Java class**. Inside Spring-managed transactions, prefer `JdbcTemplate` or transaction-aware APIs; never manually close a connection controlled by the transaction manager, and never cache a pooled connection in a shared singleton field across threads.

### When Increasing `maximumPoolSize` Hurts

If all transactions contend for the same row lock, raising pool size from 10 to 40 simply creates 30 more waiting transactions and higher latency with zero throughput gain. If DB storage is IOPS-bound, more cursor readers just thrash disk reads. If worker CPU is the bottleneck, enlarging DB pools achieves nothing.

## 15. Pool Timeouts, Retries, and Spring Batch Restarts

When a JDBC connection cannot be borrowed before `connectionTimeout`, a chunk may roll back, a partition may become `FAILED`, or a step may retry depending on fault-tolerance configuration. Connection pools impact both **throughput and recoverability**.

~~~mermaid
flowchart TD
    A[Concurrent StepExecutions] --> B{Borrow DB connection}
    B -->|Success| C[Read/write + commit]
    B -->|Exceeds connectionTimeout| D[Acquisition exception]
    D --> E[Rollback / FAILED / retry per policy]
    E --> F{DB/pool still saturated?}
    F -->|Yes| G[Retry storm, pending rises]
    F -->|No| H[Restart exact JobInstance]
    H --> I[Checkpoint + idempotent writer]
    I --> C
~~~

When restarting a failed job:

1. Preserve the **exact identifying `JobParameters`** of the failed `JobInstance` to resume from metadata.
2. Keep the partition plan, input snapshot/cutoff, step names, and `ItemStream` names stable.
3. Verify writer idempotency; a chunk may have produced side effects before metadata persisted.
4. Never treat a pool timeout as proof that all business transactions rolled back or wrote nothing.
5. With remote workers, confirm the old execution has stopped before re-dispatching to avoid parallel duplicate execution.

### Preventing Retry Storms

If 100 workers time out together and retry immediately, incoming demand outpaces DB recovery. Configure **bounded retries**, exponential backoff with jitter, and concurrency throttling when downstream saturates. Starvation caused by `REQUIRES_NEW` cannot be cured by endless retries.

### Metadata DB and Business DB Do Not Share a Global Transaction Automatically

`JobRepository` writes checkpoint metadata, writers update the business DB, and message brokers handle ACKs independently. Never assume all three participate in one **distributed transaction**. Use unique constraints/upserts and reconciliation for DB writes, and transactional outboxes plus idempotency keys for external events/APIs.

## 16. Benchmarking to Find the Worker-Pool Balance

Benchmark against **the same immutable input snapshot**, schema/indexes, CPU/I/O capacity, and transaction settings. Change **one variable at a time** to isolate causes.

| Illustrative trial | Active worker executions | Pool max per worker | What to measure |
|---|---:|---:|---|
| A | 1 | 8 | Baseline throughput, query latency, connection usage |
| B | 2 | 8 | Speedup and DB lock/I/O |
| C | 4 | 8 | Acquire p95 and pending |
| D | 8 | 8 | Do reader cursors and writer connections contend for slots? |
| E | 16 | 8 | Do timeouts/locks/I/O outweigh concurrency gains? |

**These numbers are test configurations, not benchmark results.** If 16 executions all hold cursors while requesting writer transactions, a pool of 8 can starve immediately. If each execution rarely touches the DB, a pool of 8 may remain plenty.

### Criteria for Evaluating Results

A change counts as an improvement only when:

- Wall-clock drops or throughput rises on **the exact same input set**.
- Database CPU, IOPS, lock waits, and memory stay within safe thresholds.
- Hikari acquire p95/p99, pending, and timeouts do not spike abnormally.
- No retry storms, deadlocks, or fresh partition skew appear.
- Output business keys and chunk checkpoints remain exact and restart-safe.

If scaling from 8 to 16 workers only increases `pending` and lock waits without raising throughput, lowering concurrency is usually better than enlarging pools.

### Little's Law Is Only an Estimation Aid

In a relatively stable system:

\[
L\approx \lambda \times W
\]

Where `L` is average concurrent requests/transactions in the system, `\lambda` is throughput, and `W` is average residence time. When slow SQL lengthens connection hold time, the connections needed to sustain the same throughput also increase.

However, do not use this formula alone to **hard-set `maximumPoolSize`** when workloads are bursty, cursors hold long connections, nested transactions occur, or the DB is near saturation. Measure p95/p99, concurrency distributions, and headroom.

## 17. Runbook When Hikari Reports Connection Exhaustion

### Step 1 — Identify the Exact Pool and Worker

Collect `poolName`, pod/instance ID, `jobExecutionId`, `stepExecutionId`, worker replica count, and active executor threads. Determine whether the business pool or metadata pool is exhausted; often only one is starved.

### Step 2 — Correlate Client Metrics with the Database

Inspect Hikari active/idle/total/pending, acquire time, connection usage, and timeouts. Cross-check PostgreSQL `pg_stat_activity`, `wait_event`, lock waits, query latency, and DB CPU/I/O. Never diagnose from a single metric.

### Step 3 — Audit Connection Lifecycle

- Are cursor readers holding connections too long?
- Are open transactions making HTTP/gRPC calls or waiting on `Future.get()`?
- Are nested `REQUIRES_NEW` or async tasks borrowing a second connection?
- Is manual JDBC code missing `close()`?
- Did Spring Boot auto-configuration unintentionally create an extra `HikariDataSource`?

### Step 4 — Throttle Concurrency

Temporarily reduce worker count, chunk threads, or partition concurrency to protect the DB, then check whether throughput recovers. Never raise `max_connections` merely to mask an overload.

### Step 5 — Remediate by Root Cause

- Mis-sized pool budget: adjust `maximumPoolSize`, `minimumIdle`, and cluster-wide concurrency.
- Slow SQL: tune indexes, execution plans, partition pruning, and I/O.
- Long transactions: shrink boundaries, offload HTTP/events via an outbox.
- Long-held cursors: lower active partitions or evaluate checkpointed paging/keyset readers.
- Lock contention: reduce writer concurrency, optimize transactions and unique keys.
- Retry storms: add backoff, jitter, retry caps, and rate limiting.

### Step 6 — Restart and Reconcile

Once infrastructure stabilizes, restart failed executions via `JobRepository`; keep inputs, partition plans, and idempotent writers intact. **Reconcile the set of output keys**, not just aggregate `readCount` or `writeCount`, because one duplicate ID and one missing ID cancel each other out in raw counts.

### Step 7 — Prevent Recurrence

Include pool budgeting in HPA and rolling-update reviews. Alert on pending/timeout spikes and DB connection headroom, and benchmark safe concurrency ceilings. Every pool max change must be evaluated against **`maxReplicas`**, not current replicas.

## 18. Essential Test Matrix

| Test | How to trigger | Pass criteria |
|---|---|---|
| Pool smaller than executor | 8 chunk threads, business pool max 4 | Policy-driven backpressure/timeouts, zero silent data corruption |
| DB lock contention | Multiple writers updating identical rows | Lock waits surfaced cleanly, no blind pool expansion |
| Long-held cursors | Multiple `JdbcCursorItemReader`s on large dataset | Hold time measured; resources properly closed |
| Nested transactions | Every thread holds outer tx and calls `REQUIRES_NEW` | Starvation reproduced and mitigated by design |
| Dual datasources | Business pool max 12, metadata pool max 4 | `JobRepository` uses the intended DB/pool |
| HPA 4 → 12 pods | Fixed per-pod pool max | Total stays within cluster connection budget |
| Rolling deploy | Old and new pods coexist | Budget preserves sufficient headroom |
| JDBC resource leak | Deliberately omit `close` in a test | Leak/usage alert fires, fixed and cleanup verified |
| False leak warning | Long cursor closed cleanly at step end | Not misclassified; pool impact still measured |
| Worker crash | Kill mid-chunk | Clean checkpoint restart, zero duplicate side effects |
| Broker redelivery | Re-dispatch a partition | No duplicate data processing |
| DB outage | Temporarily sever DB | Bounded retries without retry storms |
| Multi-concurrency benchmark | 1/2/4/8/16 workers, identical snapshot | Compare throughput and verify output correctness |

### Why Total Item Counts Are Insufficient

Suppose input contains 1,000 IDs; worker A writes ID 500 twice while worker B drops ID 700. Total `writeCount` still equals 1,000, yet the data is **corrupt**. Tests must assert unique business-key sets, checksums/aggregates, and post-retry/restart state rather than raw counts alone.

## 19. Production Checklist

- [ ] Maximum worker pod count known, including HPA and rolling-update surge.
- [ ] All Hikari pools listed across managers, workers, and co-located services sharing the DB instance.
- [ ] `replicas × maximumPoolSize` calculated with reserved headroom.
- [ ] Business DB and metadata DB clearly distinguished (shared vs. separate instances).
- [ ] `JobRepository` verified to use the intended metadata datasource/pool.
- [ ] `maximumPoolSize`, `minimumIdle`, `connectionTimeout`, and `maxLifetime` backed by measurements.
- [ ] No pools created per item, chunk, or request.
- [ ] Cursor readers closed properly via the `ItemStream` lifecycle.
- [ ] Executor/partition handler caps concurrency; `gridSize` not conflated with thread count.
- [ ] Audited `REQUIRES_NEW`, long transactions, and in-transaction network calls.
- [ ] Reader/processor/writer thread safety matches the execution model.
- [ ] Tracking active/idle/pending, connection usage/acquire p95, DB locks/I/O/CPU, and throughput.
- [ ] Retries/backoff bounded so exhausted pools do not trigger storms.
- [ ] `JobParameters`, partition plans, checkpoints, and input snapshots remain stable across restarts.
- [ ] Writers and side effects are idempotent with deduplication safeguards.
- [ ] Benchmarked across worker counts with business-key reconciliation.

## 20. Hands-On Exercises

### Exercise 1 — Cluster Budget Calculation

PostgreSQL allows 240 connections; reserve 40 for ops, 35 for APIs, and 15 for monitoring. Managers run 2 pods with pool max 5; workers run 6 pods with pool max 18. Compute the connection ceiling and headroom. If HPA scales workers to 10 pods, does it breach the limit? Redesign pool sizes and concurrency to restore headroom.

### Exercise 2 — Cursor + Writer

One pod runs 5 partitions concurrently. Each `JdbcCursorItemReader` holds a connection, while writer transactions may need another connection during commits. With a business pool max of 6, predict pending counts and timeouts. Measure via Hikari metrics and compare against switching to a stably checkpointed paging reader.

### Exercise 3 — `REQUIRES_NEW` Starvation

Configure 4 worker threads and a pool max of 4. Each thread opens a transaction, executes SQL, and calls `@Transactional(propagation = REQUIRES_NEW)` on the same datasource. Observe acquisition waits; test two fixes: lowering concurrency and refactoring transactions to eliminate the nested borrow.

### Exercise 4 — Business vs. Metadata Pools

Configure business pool max 12 and metadata pool max 4. Wire `JobRepository` to the metadata datasource per your Spring version. Write an integration test verifying `BATCH_STEP_EXECUTION` lands in the metadata DB while business output lands in the business DB. If both share one PostgreSQL instance, recalculate the combined limit.

### Exercise 5 — Benchmarking 1/2/4/8 Workers

Run against the same 2-million-row snapshot with unchanged SQL and indexes. Capture wall-clock time, throughput, Hikari pending/acquire p95, DB CPU/I/O, PostgreSQL wait events, commit/rollback counts, and unique output keys. Identify the optimal concurrency and pinpoint whether the bottleneck is the pool, SQL, I/O, or lock contention.

### Exercise 6 — Production Runbook

A job logs `HikariPool - Connection is not available, request timed out after 30000ms` after scaling from 5 to 15 replicas. Write a runbook covering pool identification, per-pod max connection math, transaction hold inspection, `pg_stat_activity` queries, concurrency throttling, safe failure restart, and data reconciliation.

**Self-check:** Why doesn't `maximumPoolSize=10` mean the cluster opens only 10 connections? Does a chunk thread always hold exactly one connection? How does `connectionTimeout` differ from `statement_timeout`? Why can cursor readers hold connections for a long time? When can enlarging a pool reduce throughput? Why does metadata need its own budget? Why can immediate retries after pool timeouts make outages worse? How do you prove adding workers didn't cause duplicate or missing data?

## 21. Summary

**Connection pools for multi-worker Spring Batch** must be designed **system-wide**, never tuned for a single pod in isolation. Connection ceilings scale with processes and pools; active usage depends on transaction/cursor lifecycles, chunk sizes, SQL latency, and concurrency. There is no universal **"one connection per worker"** rule for Spring Batch jobs.

Safe scaling requires **separate connection budgets for business DBs and `JobRepository`, bounded HikariCP pools, controlled concurrency and backpressure, proper reader/writer lifecycles, short transactions, restart/idempotency guarantees, and end-to-end metrics linking workers → pools → database → business outputs**. Only increase workers or `maximumPoolSize` after profiling real bottlenecks and verifying data accuracy.
