# Connection Pool for Metadata in Spring Batch JobRepository

When a Spring Batch job processes millions of items, many developers focus on `ItemReader`, `ItemProcessor`, `ItemWriter`, and worker count while forgetting that **JobRepository must also access the database frequently**. Every `JobExecution` creation, `StepExecution` update, `ExecutionContext` write, or status lookup can require a connection to the metadata database. If the repository's connection pool is exhausted, the entire job can slow down, time out, or fail to persist checkpoints **even when the business database and workers still have plenty of capacity**.

This lesson belongs to the **JobRepository** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. We will design and size the metadata connection pool in Spring Batch 5.x/Spring Boot 3.x, distinguish the metadata pool from the business pool, analyze behavior as multi-threaded steps, parallel steps, local/remote partitioning, and retry/restart scale up, and establish observability and load testing based on realistic workloads.

**Key point:** A metadata pool does not need to be "the bigger, the better"; it needs **enough connections for actual concurrent usage**, within the database's connection budget and with consistent transactions/checkpoints. All numbers in examples are illustrative assumptions for calculation and must be measured before production.

## 1. Which operations does the metadata connection pool serve?

`JobRepository` persists execution state and checkpoint data. With a JDBC repository, these operations read/write Spring Batch's standard metadata tables.

| Operation group | Examples | Impact on pool |
| --- | --- | --- |
| Job launch | Look up/create `JobInstance`, create `JobExecution`, save parameters | Connection burst when schedulers trigger many jobs |
| Step creation | Create `StepExecution` and initial context | Scales with number of flows/partitions |
| Chunk execution | Update counters/status and `ExecutionContext` near commit boundaries | Scales with processed chunk count and state-saving settings |
| Step/job completion | Update `BatchStatus`, `ExitStatus`, timestamps | Can stall if connections are exhausted |
| Restart | Look up prior execution, read checkpoint, create next valid execution | Requires durable, complete metadata |
| Progress monitoring | `JobExplorer`, dashboards, job inspection APIs | Generates read load, may contend for the same pool |
| Remote partitioning | Multiple workers read/update `StepExecution` and `ExecutionContext` | Aggregate connection demand across **multiple JVMs** |

Common tables:

- `BATCH_JOB_INSTANCE` — identity of job name + identifying JobParameters.
- `BATCH_JOB_EXECUTION` and `BATCH_JOB_EXECUTION_PARAMS` — run attempts and parameters.
- `BATCH_STEP_EXECUTION` — counters, status, timestamps of steps/partitions.
- `BATCH_JOB_EXECUTION_CONTEXT` and `BATCH_STEP_EXECUTION_CONTEXT` — checkpoints/state for restarts.

**Do not equate one chunk with one new connection.** Pools reuse connections; actual borrow/release frequency depends on the transaction manager, transaction scope, JDBC driver, and how Spring Batch updates metadata. Measure *connection checkout duration* and *acquisition latency*, rather than just counting table rows.

## 2. Distinguishing database, DataSource, pool, and transaction manager

Four related but distinct concepts:

| Concept | Responsibility |
| --- | --- |
| **Database** | Server/cluster storing the metadata schema, constrained by connections, CPU, IOPS, locks, and transactions |
| **DataSource** | Abstraction supplying JDBC Connections to the repository/application |
| **Connection pool** (e.g., HikariCP) | Maintains and lends a bounded number of connections, managing timeouts/lifetimes |
| **PlatformTransactionManager** | Begins/commits/rolls back transactions and binds connections to the appropriate execution context/thread |

In Spring Batch 5.x, `JobRepository` uses the configured infrastructure DataSource/transaction manager. Meanwhile, `chunk(size, transactionManager)` selects the transaction manager for chunk processing; the two configurations **can point to the same or different DataSources**.

```mermaid
flowchart TD
    L["JobLauncher / JobExplorer"] --> JR["JobRepository"]
    JR --> MDS["Metadata DataSource + Hikari pool"]
    MDS --> MDB[("BATCH_* tables")]
    S["Chunk Step"] --> TM["Chunk transaction manager"]
    TM --> BDS["Business DataSource + pool"]
    BDS --> BDB[("Business tables")]
    S --> JR
```

This diagram illustrates the **separate-pool** setup. In simpler systems, `MDS` and `BDS` can be the exact same DataSource/pool. Verify bean names, transaction manager types, and whether the same physical DB is shared at runtime rather than guessing from repository names.

One pitfall to avoid: if you think you created a separate metadata pool while the repository actually still injects the default DataSource, all sizing and metrics on the "dedicated" pool will lead to false conclusions.

## 3. How a JDBC pool behaves with multiple steps

Suppose HikariCP has `maximumPoolSize=8`:

1. When an operation needs a JDBC connection, the thread requests one from Hikari.
2. If an idle connection is available, the thread borrows it and runs the query/transaction.
3. If all 8 connections are currently in use, subsequent threads **wait for a connection to be returned**.
4. If waiting exceeds `connectionTimeout`, the pool throws a connection acquisition error (commonly messages like "Connection is not available, request timed out").
5. If a connection returns before timeout, the thread proceeds; physical connections are not opened/closed on every borrow.

This introduces two concepts:

- **Active connections**: connections currently checked out from the pool; not necessarily executing SQL. A connection sitting "idle in transaction" still occupies a slot.
- **Pending threads**: threads waiting for the pool to grant a connection. Sustained pending threads show demand exceeds pool supply during that window, though that alone is not enough to conclude you should enlarge the pool.

If pending is high **and** database CPU/IO has ample headroom, the pool may be too small or connections are held too long. If pending is high **and** the database is already saturated, increasing the pool can send more competing queries to the DB and worsen latency.

**Pool timeout differs from query timeout:** `connectionTimeout` bounds the wait to **borrow a connection**. It does not cap total SQL execution time, lock waits, HTTP calls, or how long a transaction holds a connection.

## 4. Should metadata share a pool with business logic or use a separate pool?

Both approaches are valid depending on resources and consistency needs.

| Criterion | Single shared pool | Dedicated metadata pool |
| --- | --- | --- |
| Complexity | Fewer beans, simpler setup | Must manage two DataSources/transaction managers |
| Connection budget | One shared cap | Separate quotas for metadata vs. business |
| Overload isolation | Writers can monopolize the pool and starve metadata | Reduces impact of writer saturation on metadata |
| Transaction consistency | When sharing DB/TM, updates can participate in one transaction scope | Metadata and business run in separate transactions if using two DS/TMs |
| Observability | Hard to separate metadata vs. business acquisition latency | Distinct pool names and metrics |
| Small deployments | Usually simple and sufficient | May add unnecessary complexity |
| Multi-partition/worker deployments | Must control cross-workload concurrency impact | Can partition pool budgets by workload type |

**Benefit of separating pools:** Keeps a dedicated reservation so JobRepository can still obtain connections when the writer pool is busy. For example, a metadata pool of 8 and a business pool of 24 make dashboard bottleneck diagnosis clear.

**Limit of separating pools:** If both DataSources still point to **the same PostgreSQL server**, they still share CPU, IOPS, locks, WAL, and `max_connections`. Splitting pools does not "create" extra database capacity.

**Transaction trade-off:** When metadata and business data go through two independent connections/transaction managers, data commits and checkpoint commits **are not automatically atomic**. A chunk may write target data before metadata updates; a restart can reprocess it. Therefore, separating pools must be paired with idempotent writers and recovery testing.

## 5. When should a dedicated pool for JobRepository be preferred?

Consider a dedicated pool when:

- Workers execute slow business SQL, holding many connections in transactions and starving metadata.
- JobRepository update rates differ sharply from reader/writer patterns, or read-only dashboards poll frequently.
- Multiple JobExecutions/StepExecutions run concurrently and must avoid "noisy neighbor" effects on the application pool.
- Multiple DataSources already exist and the architecture standardizes a separate transaction manager for metadata.
- You want separate limits and alerting for the repository independent of target systems.
- Remote partitioning shares one metadata DB while workers read/write different source/target databases.

Conversely, for a single-threaded, single-database job with a reasonable commit interval and zero pending/timeout waits, **there is no mandatory reason** to split pools.

Separating pools also **does not fix** multiple threads improperly updating the same StepExecution row; that is an optimistic locking/thread safety issue. Never treat a dedicated pool as a guarantee of exactly-once execution.

## 6. Most relevant HikariCP parameters

With HikariCP, understand each parameter before tuning:

| Parameter | Meaning | Practical note |
| --- | --- | --- |
| `maximumPoolSize` | Maximum connections managed by the pool **per JVM/pool instance** | Caps concurrency, not a throughput guarantee |
| `minimumIdle` | Minimum idle connections the pool tries to maintain | When unset, Hikari typically behaves like a fixed-size pool; adjust per workload profile |
| `connectionTimeout` | Max wait time to acquire a connection from the pool | Do not confuse with SQL/query/transaction timeouts |
| `validationTimeout` | Timeout for validating whether a connection is alive | Normally must be lower than `connectionTimeout` |
| `idleTimeout` | Idle duration before excess connections may be retired | Relevant only when `minimumIdle < maximumPoolSize` |
| `maxLifetime` | Max connection age before lifecycle replacement | Should be shorter than DB/proxy idle/max cutoffs with headroom |
| `keepaliveTime` | Periodic check/keepalive for idle connections per Hikari rules | Does not replace network timeout tuning |
| `poolName` | Pool name distinguishing logs/metrics | Name metadata and business pools distinctly |
| `leakDetectionThreshold` | Logs warning when a connection is held beyond threshold | Useful for diagnostics; can trigger false alarms on long transactions |

**Do not set arbitrarily large numbers.** `maximumPoolSize=200` across 10 pods creates a ceiling of 2,000 database connections even if individual pods rarely use them all. PostgreSQL also reserves connections for other apps, replication/maintenance, admins, and system tasks.

**Do not set `maxLifetime` too short**, causing constant connection churn, TLS/auth handshakes, and CPU overhead. Conversely, a lifetime longer than DB/proxy timeouts lets the server drop connections mid-use. Match real infrastructure and monitor connection creation/eviction and errors.

## 7. Preliminary sizing using concurrency and Little's Law

Let:

- `λ_meta`: rate of operations checking out a metadata connection, in transactions/sec.
- `t_hold`: average time a connection is held per operation, in seconds.
- `U_target`: target pool utilization leaving headroom (e.g., 0.7).
- `P`: maximum metadata pool connections in **one JVM**.

For a relatively steady workload, the average number of concurrently active connections is roughly:

\[
L_{\mathrm{active}}\approx\lambda_{\mathrm{meta}}\times t_{\mathrm{hold}}
\]

A starting baseline for benchmarking:

\[
P_{\mathrm{baseline}}\gtrsim
\left\lceil \frac{\lambda_{\mathrm{meta}}\times t_{\mathrm{hold}}}
{U_{\mathrm{target}}} \right\rceil
\]

This is **not a zero-timeout guarantee formula**. It does not capture bursts, P95/P99 tails, varying transaction types, long-held connections, or threads borrowing more than one connection. Validate with realistic load distributions and pool metrics.

### Single-pod example

Suppose we measure 240 metadata checkouts/sec, each holding a connection for an average of 25 ms:

\[
L_{\mathrm{active}}=240\times0.025=6
\]

If we target average utilization no higher than 75%:

\[
P_{\mathrm{baseline}}\approx\lceil 6/0.75\rceil=8
\]

You can start testing with `maximumPoolSize=8`, then benchmark 8, 10, and 12 under identical job concurrency while tracking `pending`, acquisition P95, transaction duration, and DB CPU/IO.

**Verify first:** `λ_meta` must be measured on **that specific pool**, not by taking cluster-wide chunks/sec and applying it to one JVM. And `t_hold` must measure full connection checkout duration, not just a single SQL statement duration.

## 8. Cluster-wide connection budget matters more than one pod's number

When multiple instances share the metadata DB, the total connection ceiling from the application tier is:

\[
P_{\mathrm{cluster,max}}=
\sum_{i=1}^{n}N_i\times P_i
\]

where `N_i` is the number of instances in group `i` and `P_i` is `maximumPoolSize` of the metadata pool per instance.

Example:

| Application group | Instances | Metadata pool/instance | Total ceiling |
| --- | ---: | ---: | ---: |
| Manager pods | 4 | 6 | 24 |
| Remote partition worker pods | 8 | 4 | 32 |
| **Total** | **12** | | **56** |

Suppose PostgreSQL has `max_connections=100`, with **30 connections** reserved for other apps and **10** for admin/ops/headroom: the batch metadata budget is **60**. A ceiling of **56** fits under 60, yet leaves very little margin for canary rollouts or worker autoscaling.

If workers autoscale from 8 to 12 with pool size 4 each:

\[
P_{\mathrm{cluster,max}}=4\times6+12\times4=72
\]

**72 exceeds the budget of 60**, even though each worker uses at most four connections. You must cap replicas/pools, scale DB capacity cleanly, or redesign connectivity; per-pod pool settings cannot be tuned in isolation.

**Topology note:** Remote chunking workers that only consume messages and write to target storage may **not need a metadata pool** like remote partition workers do. Do not add pools that do not exist; inventory each JVM role and its DataSources explicitly.

### Multiple pools on the same server

If metadata and business share the same PostgreSQL instance, the total budget must satisfy:

\[
P_{\mathrm{DB,max}} \ge
P_{\mathrm{metadata,total}}+
P_{\mathrm{business,total}}+
P_{\mathrm{other}}+
P_{\mathrm{reserve}}
\]

If DataSources use two separate database servers, budget **independently per server**. With connection proxies (such as PgBouncer), understand pooling modes and transaction/session state semantics before changing budgets.

## 9. Configuring one shared DataSource in Spring Boot 3.x

In simple Spring Boot 3.x systems, `spring.datasource.hikari.*` configures the default pool shared by Spring Batch and business code (provided both genuinely wire to the same bean).

```yaml
spring:
  datasource:
    url: jdbc:postgresql://db.internal:5432/appdb
    username: ${APP_DB_USER}
    password: ${APP_DB_PASSWORD}
    hikari:
      pool-name: app-shared-pool
      maximum-pool-size: 16
      connection-timeout: 3000
      validation-timeout: 1000
      max-lifetime: 1500000

  batch:
    jdbc:
      initialize-schema: never
```

Explanation:

- `maximum-pool-size: 16` is the limit **per application instance**, not 16 for the whole cluster.
- `connection-timeout: 3000` is **3 seconds waiting to borrow**, not a query timeout.
- `max-lifetime: 1500000` is 25 minutes, illustrative only; align with DB, proxy, and network timeout policies.
- `initialize-schema: never` assumes the metadata schema is managed via separate migrations; if the schema is missing, the job will fail. This is not mandatory for every environment.
- Never hardcode credentials in shared files; use a secret manager or environment variables.
- With a shared DataSource, a single explicit pool name suffices; **do not assume two pools exist** merely because you have both JobRepository and business repositories.

If the application also uses JPA, async tasks, scheduled jobs, or API controllers, all of them compete for the same pool. Account for **application-wide** concurrency.

**Spring Boot warning:** Customizing `@EnableBatchProcessing`/`DefaultBatchConfiguration` can cause Boot's Batch auto-configuration to back off. Before assuming YAML properties take effect, verify the actual DataSource, JobRepository, and transaction manager beans at runtime.

## 10. Configuring a separate metadata pool: DataSource + transaction manager

Spring Batch 5.x lets you specify the DataSource and transaction manager for batch infrastructure. The example below uses `@EnableBatchProcessing` and a dedicated Hikari bean:

```java
import javax.sql.DataSource;

import com.zaxxer.hikari.HikariDataSource;
import org.springframework.batch.core.configuration.annotation.EnableBatchProcessing;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.support.JdbcTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration(proxyBeanMethods = false)
@EnableBatchProcessing(
    dataSourceRef = "batchMetadataDataSource",
    transactionManagerRef = "batchMetadataTransactionManager")
public class BatchMetadataInfrastructure {

    @Bean(name = "batchMetadataDataSource")
    @ConfigurationProperties(prefix = "app.batch.metadata.datasource")
    public HikariDataSource batchMetadataDataSource() {
        return new HikariDataSource();
    }

    @Bean(name = "batchMetadataTransactionManager")
    public PlatformTransactionManager batchMetadataTransactionManager(
            @Qualifier("batchMetadataDataSource") DataSource dataSource) {
        return new JdbcTransactionManager(dataSource);
    }
}
```

Matching properties:

```yaml
app:
  batch:
    metadata:
      datasource:
        jdbc-url: jdbc:postgresql://metadata-db.internal:5432/batchmeta
        username: ${BATCH_META_DB_USER}
        password: ${BATCH_META_DB_PASSWORD}
        driver-class-name: org.postgresql.Driver
        pool-name: batch-metadata-pool
        maximum-pool-size: 10
        connection-timeout: 3000
        validation-timeout: 1000
        max-lifetime: 1500000
```

Items to verify:

1. `batchMetadataDataSource` must be the DataSource the repository actually uses; verify the wired bean at runtime.
2. `batchMetadataTransactionManager` must manage **that same DataSource**, not accidentally point to the business DataSource.
3. The business DataSource and transaction manager must be configured explicitly with `@Qualifier`/`@Primary` in the right places to avoid mis-injection.
4. `BATCH_*` tables must exist on the metadata DB, migrated for the matching Spring Batch version.
5. `@EnableBatchProcessing` is one **infrastructure configuration style**; do not accidentally mix it with subclassing `DefaultBatchConfiguration` or Boot auto-configuration.
6. For non-JDBC repositories or custom schemas/prefixes, verify the corresponding API/dialect settings.
7. `minimum-idle` is omitted in the example: Hikari behaves like a fixed-size pool by default; evaluate memory/connection budgets and startup time before choosing an idle strategy.

This is a **configuration skeleton**, excluding business DataSource/transaction manager, Job/Step beans, migrations, real credentials, monitoring, and deployment setup. Spring Batch 6.x or other Spring Boot versions may change APIs or auto-config behavior; consult version-matched docs.

## 11. Separating the step's transaction manager for clear boundaries

Using a dedicated repository DataSource does not mean the step must use that transaction manager to write business data.

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
public Step importOrdersStep(
        JobRepository jobRepository,
        @Qualifier("businessTransactionManager")
        PlatformTransactionManager businessTransactionManager,
        ItemReader<OrderInput> orderReader,
        ItemWriter<OrderInput> orderWriter) {

    return new StepBuilder("importOrdersStep", jobRepository)
            .<OrderInput, OrderInput>chunk(
                    200, businessTransactionManager)
            .reader(orderReader)
            .writer(orderWriter)
            .build();
}
```

**Keep these distinctions clear:**

- `JobRepository` metadata uses `batchMetadataDataSource` per section 10.
- `businessTransactionManager` drives the step's read/write transactions against the business database.
- There is no default 2PC transaction spanning the metadata DB and business DB. You need idempotency, proper checkpoints, and recovery handling when only one side commits.
- Even if business data and metadata reside on **the same database** but use two distinct pools/TMs, they still run two independent JDBC transactions and are not automatically atomic.
- `ItemReader` and `ItemWriter` must inject the right DataSource; with multiple DataSources, unqualified injection can hit the wrong DB.

A simple startup check can safely log the **pool name and redacted JDBC URL** to verify the repository targets the intended metadata schema. Never log full JDBC URLs containing credentials.

## 12. How pool demand changes as concurrency scales

Different Spring Batch scaling topologies have different metadata demands:

| Model | Typical metadata concurrency | What to measure |
| --- | --- | --- |
| Single sequential chunk step | One step updating state/commits | Commits/sec, transaction hold time |
| Multi-threaded step | Multiple chunks running concurrently under one StepExecution | Metadata synchronization, optimistic locking, pool acquisition |
| Parallel steps | Multiple StepExecutions active across flows | Total concurrent metadata/update transactions |
| Local partitioning | Multiple StepExecutions inside one JVM | Grid size, shared JVM pool, JobRepository update bursts |
| Remote partitioning | Multiple worker JVMs sharing one metadata DB | Aggregate pool ceiling, active partitions, DB connections, schema lock contention |
| Remote chunking | Manager holds step/read metadata; workers process chunk requests | Manager repository pool, replies/in-flight; workers may not need metadata repository |
| Multiple schedulers/launchers | Bursts creating JobInstance/JobExecution | Create transaction isolation, pool waits, duplicate launches |

**Do not assume** `gridSize=32` needs a 32-connection metadata pool in every JVM. Pool sizing depends on **genuinely concurrent** metadata requests and checkout hold times; a thread spending seconds on CPU or HTTP calls is not necessarily holding a metadata connection the whole time.

**Likewise, do not assume** one worker needs exactly one metadata connection. If a worker runs multiple steps or nested transactions, actual wiring and checkouts may differ. Use metrics and tracing to observe real usage.

## 13. Remote partitioning: metadata pools on each worker

In remote partitioning, the manager creates partitions and `StepExecution` records, while workers execute the actual steps, typically accessing a **shared JDBC JobRepository** to read/update partition metadata.

```mermaid
flowchart LR
    JM["Manager JVM"] --> MJP["Manager metadata pool"]
    MJP --> DB[("Shared JobRepository DB")]
    JM --> MQ["Request/reply broker"]
    MQ --> W1["Worker 1"]
    MQ --> W2["Worker 2"]
    MQ --> W3["Worker N"]
    W1 --> P1["Metadata pool 1"]
    W2 --> P2["Metadata pool 2"]
    W3 --> P3["Metadata pool N"]
    P1 --> DB
    P2 --> DB
    P3 --> DB
    W1 --> B["Business source / target"]
    W2 --> B
    W3 --> B
```

In this model:

1. Each worker JVM has **its own pool**; all pools combine into aggregate load on the shared metadata DB.
2. Many partitions do not necessarily mean many continuously *active connections*, though checkouts spike during commits/updates.
3. Workers must be configured with **the same logical repository schema/namespace** as required by the remote partitioning protocol to avoid updating the wrong metadata.
4. Adding workers can boost processing throughput while also increasing update rates to `BATCH_STEP_EXECUTION`/`ExecutionContext`.
5. If a worker's metadata pool runs out of connections, its partition can stall or fail even while the business writer is healthy.

**Remote chunking differs:** workers consume `ChunkRequest`, process/write, and return `ChunkResponse`; in the standard model, workers **do not necessarily need the shared JobRepository** the way remote partition workers do. Do not add metadata pools to remote chunking workers unless an architectural/business requirement demands it.

## 14. How does commit interval affect metadata load?

Chunk size/commit interval affects commit frequency and checkpoint updates. With `N` items and commit interval `C`:

\[
M_{\mathrm{chunks}}\approx
\left\lceil\frac{N}{C}\right\rceil
\]

Example for a step with 2,400,000 items:

| Chunk size | Approx. chunks | Expected impact |
| ---: | ---: | --- |
| 10 | 240,000 | Many more commits/checkpoints and pool borrows |
| 100 | 24,000 | Fewer metadata operations |
| 1,000 | 2,400 | Lower commit overhead, longer transactions |
| 10,000 | 240 | Higher transaction/rollback, heap, and lock risk |

**Do not assert that one chunk equals exactly one metadata transaction** across all topologies: when metadata and business share a transaction manager, operations may join an existing transaction; with separate DataSources, metadata commits independently.

Increasing chunk size **can reduce repository update rate**, yet increases risks:

- Transactions hold locks and connections longer.
- A rollback must reprocess more items.
- Coarser reader checkpoints can reprocess more data on restart.
- Memory usage, serialization, and tail latency grow.
- In remote chunking, per-chunk message payloads grow larger.

When tuning, measure **job duration and data correctness** alongside metadata write rates and pool checkouts—never look solely at row update counts in `BATCH_STEP_EXECUTION`.

## 15. Distinguishing metadata pool exhaustion from database bottlenecks

Two incidents can look similar in Spring Batch logs yet require opposite fixes:

| Signal | Suspect pool lacks slots | Suspect slow database / transactions |
| --- | --- | --- |
| `hikaricp.connections.active` near max | Often yes | Can also happen |
| `hikaricp.connections.pending` sustained | Yes | Yes |
| `hikaricp.connections.timeout` rising | Yes | Yes |
| DB CPU/IO low, metadata SQL fast | Consistent with undersized pool / connection leak | Less likely |
| DB CPU/IO/lock waits high | Increasing pool can make it worse | Strong DB bottleneck hypothesis |
| Connection usage P95 very long | Long-held connection or leak | Query/transaction contention |
| JobRepo create/update query P95 rising | Could be waiting for pool before SQL | SQL itself may genuinely be slow |
| Many idle connections yet high pending | Inspect metric tags/snapshots; rarely stable on one pool | Likely observing wrong pool or timing |

**Three-layer diagnosis:**

1. **Checkout:** how long does it take to borrow a connection?
2. **Execution/transaction:** once borrowed, how long do SQL/transactions take? Are there lock waits, serialization failures, or deadlocks?
3. **Repository lifecycle:** are `createJobExecution`, `updateStepExecution`, context saves, or dashboard polling the true load driver?

A larger connection pool will not speed up an `UPDATE BATCH_STEP_EXECUTION ...` query blocked by a long lock. Conversely, scaling DB CPU while ignoring threads holding connections during external I/O blames the wrong layer.

## 16. HikariCP metrics to put on your dashboard

With Micrometer/Actuator and Hikari metrics enabled, track:

| Hikari/Micrometer metric | Interpretation |
| --- | --- |
| `hikaricp.connections.active` | Currently checked-out connections |
| `hikaricp.connections.idle` | Idle connections |
| `hikaricp.connections.pending` | Threads waiting for a connection |
| `hikaricp.connections.max` | Pool ceiling |
| `hikaricp.connections.min` | Configured minimum idle |
| `hikaricp.connections.acquire` | Distribution of connection acquisition wait time |
| `hikaricp.connections.usage` | Time connections are held after checkout |
| `hikaricp.connections.creation` | Time to establish physical connections |
| `hikaricp.connections.timeout` | Count of checkout timeouts |

Exact metric names, tags, and histograms/SLOs depend on Micrometer version, Prometheus exporter formatting, and app configuration; Prometheus often converts dots to underscores with suffixes.

**Recommended dashboard:** Place the metadata pool chart next to the business pool, worker concurrency, chunk commits/sec, DB CPU/lock waits, and job SLAs. When metrics carry a `pool` tag, filter explicitly by Hikari `pool-name` so DataSources are never mixed.

Illustrative alerts to calibrate against your baseline:

- `pending > 0` sustained across multiple intervals with rising acquisition P95.
- Checkout timeouts occurring while the DB still has capacity headroom.
- `active / max` pinned near 1 during peak windows while job throughput drops.
- Unusual spikes in `usage P95`, prompting checks for long-held transactions.
- `creation latency/errors` rising alongside DB/proxy connection failures.
- Metadata errors spiking during `JobExplorer` polling or remote partitioning autoscale.

Never enforce a rigid universal threshold like "80% pool usage is an error." A fixed pool can run at high utilization with zero pending/timeouts and meet SLAs; conversely, a pool with low average usage can still suffer brief bursts that trigger timeouts.

## 17. PostgreSQL queries for server-side observation

Hikari only sees **the client side**. DBAs must inspect the actual database to avoid enlarging pools on an already overloaded server.

### 17.1. Connection limits

```sql
SHOW max_connections;

SELECT
    datname,
    application_name,
    state,
    COUNT(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY datname, application_name, state
ORDER BY sessions DESC;
```

Depending on the JDBC driver, set `application_name`/connection metadata to distinguish workers and managers in `pg_stat_activity`. This query inspects currently open sessions, not the maximum ceiling pools **could** open.

### 17.2. Who is holding connections in transactions?

```sql
SELECT
    pid,
    application_name,
    state,
    xact_start,
    query_start,
    wait_event_type,
    wait_event,
    NOW() - xact_start AS transaction_age
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start ASC;
```

If many sessions sit `idle in transaction` with high transaction age, investigate transaction scopes, code holding connections, and DB locks. This is a common cause of pool exhaustion from **held connections**, not simply an undersized pool.

### 17.3. Checking blocking sessions

```sql
SELECT
    a.pid,
    a.application_name,
    a.wait_event_type,
    a.wait_event,
    pg_blocking_pids(a.pid) AS blockers,
    a.query_start
FROM pg_stat_activity a
WHERE cardinality(pg_blocking_pids(a.pid)) > 0
ORDER BY a.query_start;
```

This is a **point-in-time snapshot**. Once the DB detects a deadlock and rolls back a victim, the wait cycle vanishes. Combine with DB logs, SQLSTATEs, and application traces to distinguish deadlocks, pool saturation, and slow queries.

Never log raw SQL containing sensitive data to dashboards; grant least-privilege access for metadata and DB admin views.

## 18. Transaction scope: what causes connections to be held too long?

Common causes:

- Calling HTTP APIs inside a transaction that already acquired a connection, holding it during network waits.
- Streaming large datasets over cursors inside long-lived transactions.
- Placing Spring `@Transactional` at a service layer wrapping job launch and other work.
- Transaction propagation settings causing inner methods to join an unintended outer transaction.
- Writers running multiple SQL statements/triggers lacking proper indexes.
- Callbacks/listeners holding transactions or resources longer than expected.
- Connections never closed/returned when using manual JDBC outside Spring management.
- Metadata operations experiencing serialization/lock contention that surfaces above as pool acquisition timeouts.

An anti-pattern:

```java
// ANTI-PATTERN: transaction holds a connection while waiting on external I/O.
@Transactional
public void processOrder(Order order) {
    repository.updateStatus(order.id(), "PROCESSING");
    remoteClient.callSlowService(order);   // Can block for several seconds.
    repository.updateStatus(order.id(), "DONE");
}
```

Once the first repository call checks out a connection, it can remain pinned throughout the HTTP call. Separate I/O, transaction boundaries, idempotency, and workflow stages when refactoring. Never naively split a transaction in two if business rules require atomicity; design an outbox or compensation pattern instead.

**Repository isolation vs. pool timeouts:** `isolationLevelForCreate` protects concurrent JobInstance/JobExecution creation; it does not add connections. Raising isolation can affect lock/serialization conflicts, while changing `maximumPoolSize` will not fix optimistic locking conflicts caused by two threads modifying the same StepExecution.

## 19. How dangerous is connection exhaustion during commit or restart?

Critical failure windows to verify:

| Failure timing | What can happen | Required action |
| --- | --- | --- |
| Before creating JobExecution | Launcher fails to create execution | Distinguish transient vs. config errors; bounded launch retry |
| After creating execution, caller misses response | Execution may exist even though caller timed out | Query JobRepository by original identity before retrying |
| While saving StepExecution/ExecutionContext | Metadata may lag or transaction fails | Reconcile checkpoints and business DB |
| After business commit, metadata commit fails | Target data written while restart state is stale | Idempotent writers, replay testing |
| Inside remote partition worker | Worker fails to update StepExecution | Prevent two workers from running the same partition concurrently |
| During cleanup/restart while DB is busy | `JobExplorer` view may lag | Wait for DB recovery; verify real execution state |
| DB refuses connections due to `max_connections` | Pool cannot open new connections | Reduce total pools/replicas or scale capacity cleanly |

**Never flip JobExecution from STARTED to COMPLETED via SQL** just to "free the pool." Doing so breaks lifecycle invariants and lets real jobs keep running while metadata claims they finished.

Likewise, never switch from a durable JDBC repository to per-pod in-memory repositories to avoid connection errors; you lose centralized coordination and restartability.

## 20. Benchmarking the metadata pool on representative workloads

A controlled tuning loop:

1. **Capture baseline:** manager/worker JVM counts, pool sizes, DB `max_connections`, chunk size, active partitions, job duration, committed item count.
2. **Measure acquisition and usage:** Hikari `pending`, `active`, `acquire P95`, `usage P95`, timeouts, and connection creations.
3. **Measure DB side:** CPU/IO/locks, active sessions, transaction age, query P95, and waits.
4. **Identify load profile:** launch bursts, post-chunk `StepExecution` updates, `JobExplorer` polling, or remote partition worker restarts.
5. **Change one variable at a time:** metadata pool size, worker concurrency, commit interval, or dashboard poll interval, holding everything else fixed.
6. **Chaos/load test failures:** test worker restarts, metadata DB disconnects, connection exhaustion, job restarts, and business output reconciliation.
7. **Compare results:** committed throughput, job completion, acquisition P95, timeouts, DB CPU, and total cluster connections.
8. **Lock in guardrails:** autoscale/replica caps, pool maximums, alerts, and recovery runbooks.

### Illustrative test matrix

| Run | Metadata pool per pod | Concurrent workers | What to compare |
| --- | ---: | ---: | --- |
| A | 4 | 8 | Baseline pending / acquisition timeouts |
| B | 8 | 8 | Does larger pool improve metadata latency and job duration? |
| C | 12 | 8 | Has DB hit saturation? Any additional gain? |
| D | 8 | 16 | When scaling workers, do metadata and DB hold up? |
| E | 8 | 8 | Reduce dashboard polling; inspect read load |
| F | 8 | 8 | Simulate metadata DB outage then restart |

These numbers are **test configurations**, not actual benchmark results. Keep the dataset and infrastructure identical across runs and track metrics over time; warm-cache numbers may not represent production.

## 21. Case study: adding workers causes JobRepository timeouts

A batch job processes **4,800,000 records** via remote partitioning. Initially there are 4 worker JVMs, each with a metadata pool of 6 connections; the manager pool has 8 connections.

After scaling workers from 4 to 16 to shrink the batch window, we observe:

| Metric | Before | After |
| --- | ---: | ---: |
| Worker JVMs | 4 | 16 |
| Metadata pool per worker | 6 | 6 |
| Manager metadata pool | 8 | 8 |
| Cluster metadata connection ceiling | 32 | 104 |
| Database `max_connections` | 120 | 120 |
| Connections for other systems / reserve | 40 | 40 |
| Available metadata budget | 80 | 80 |
| Hikari pending | Low | High across many workers |
| DB CPU/locks | Normal | High |
| Job duration | 58 minutes | 64 minutes |

### Question 1 — Why did the metadata connection ceiling jump from 32 to 104?

Initially:

\[
P_{\mathrm{before}}=4\times6+8=32
\]

After scaling:

\[
P_{\mathrm{after}}=16\times6+8=104
\]

The metadata budget is only 80. The system can hit database connection limits or starve other services. Still, **a ceiling of 104 does not mean 104 connections are always open**; check actual DB sessions and Hikari idle/active counts.

### Question 2 — Should we raise the worker pool from 6 to 12?

Not yet. When DB CPU/lock waits are already high and the cluster ceiling exceeds the budget, enlarging pools can push even more concurrency onto the database and worsen contention. Inspect slow metadata transactions, commit interval, worker count, pool usage, and DB capacity.

### Question 3 — What if we reduce each worker's pool to 4?

New ceiling:

\[
P_{\mathrm{new}}=16\times4+8=72
\]

72 fits within the 80 budget, yet **does not guarantee performance**: a pool of 4 can produce heavy pending waits if each worker needs >4 concurrent connections while the DB still suffers lock contention. Benchmark both pool waits and committed throughput rather than relying solely on ceiling arithmetic.

### Question 4 — How do we decide between reducing concurrency vs. scaling DB capacity?

If DB lock waits and CPU surge as workers increase while committed throughput **drops**, investigate metadata/business DB update contention and step/chunk volume; consider lowering active partitions, increasing commit interval safely, or splitting workloads. If the DB has ample headroom while pool acquisition P95 is high and DB responses are fast, enlarging the pool within budget is justified.

### Question 5 — A metadata commit timed out after the writer committed; how to handle it?

Do not assume the chunk was not written. Check business operation keys and `StepExecution`/`ExecutionContext`, rely on idempotent writes and JobRepository restarts, and avoid manual status edits. If the old worker might still be running, verify its real state before replaying the partition.

## 22. Runbook when the metadata pool is exhausted

**Step 1 — Confirm the right pool.** Check Hikari `poolName`, redacted datasource URL/schema, and metric tags; do not confuse the metadata pool with the business JDBC pool.

**Step 2 — Measure current state.** Collect `active/idle/pending/max`, checkout timeouts, acquisition/usage P95, and the error chain from Spring `JobRepository`/JDBC.

**Step 3 — Reconcile with the database.** Inspect `max_connections`, sessions by `application_name`, CPU, IO, lock waits, transaction ages, and SQLSTATE errors.

**Step 4 — Check total replicas.** Multiply `maximumPoolSize` by actual instance count, including canaries/HPA and other pools sharing the same DB server.

**Step 5 — Find long-held connections.** Inspect thread dumps, `idle in transaction` sessions, slow SQL, callbacks/HTTP inside transactions, and connection leaks. Enable leak detection carefully only for diagnostics.

**Step 6 — Relieve pressure deliberately.** Cap active workers/partitions, throttle dashboard polling, optimize metadata queries/serialization, or increase commit interval if safe. Avoid changing many variables at once.

**Step 7 — Tune pools with evidence.** Raise `maximumPoolSize` only when the DB has capacity headroom and checkout waits are the proven bottleneck; consider splitting pools if writers monopolize all slots in a shared pool.

**Step 8 — Recover cleanly.** Inspect jobs still in `STARTED`, verify live/dead workers, checkpoints, and target data; restart using proper Spring Batch mechanisms without manually editing metadata.

**Step 9 — Test after fixes.** Load test a representative job at production worker/concurrency levels; verify pool metrics, DB health, and SLAs.

**Step 10 — Update operational guardrails.** Adjust autoscale limits, pool budgets, dashboards, and alerts before the incident recurs.

## 23. Common mistakes

1. **Looking only at one pod's `maximumPoolSize`:** forgetting the aggregate across multiple managers/workers and canary rollouts.
2. **Enlarging the pool when the DB is saturated:** worsening lock/CPU/IO contention.
3. **Confusing `connectionTimeout` with query timeout:** increasing wait time to borrow a connection does not speed up slow SQL.
4. **Assuming every thread holds one metadata connection for the entire job:** oversizing pools without measuring real checkout duration.
5. **Treating chunk size as connection count:** commit interval drives transaction rate, not pool size directly.
6. **Sharing an undersized pool between writers and repository:** metadata updates starve while writers hold connections.
7. **Splitting pools while forgetting transaction boundaries:** business commits succeed while checkpoints fail, causing replays on restart.
8. **Creating a dedicated metadata pool while the repository still uses the default DataSource:** monitoring the wrong pool.
9. **Mixing Boot auto-config with `@EnableBatchProcessing` carelessly:** causing unexpected bean wiring or schema initialization.
10. **Omitting distinct pool names:** mixing metadata and business metrics.
11. **Setting oversized `minimumIdle`/`maximumPoolSize` across many JVMs:** exceeding DB connection budgets.
12. **Setting `maxLifetime` too low or too high relative to DB/proxy:** causing connection churn or broken connections.
13. **Holding transactions across HTTP calls:** pinning connections during non-DB I/O.
14. **Ignoring `JobExplorer` polling:** read load can spike with dashboard/management queries.
15. **Treating optimistic locking/deadlocks as mere pool errors:** misdiagnosing the root cause and applying ineffective fixes.
16. **Editing JobRepository statuses directly after timeouts:** breaking lifecycle/restart invariants and inviting duplicate processing.
17. **Using per-worker in-memory repositories in remote partitioning:** losing shared durable metadata.
18. **Monitoring only average active connections:** missing P95/P99 bursts, pending threads, and checkout timeouts.

## 24. Pre-production checklist

- [ ] Verified at runtime which DataSource/pool/transaction manager the JDBC repository actually uses.
- [ ] Decided between shared vs. dedicated metadata pool based on measurements, including consistency trade-offs.
- [ ] Accounted for `maximumPoolSize` being **per JVM**, not cluster-wide.
- [ ] Calculated DB server connection budget after subtracting other apps, admin/maintenance, and autoscale/rollout headroom.
- [ ] Measured connection checkout rate, usage P95, pending count, and timeouts per pool name.
- [ ] Checked DB CPU/IO/locks and query latency before increasing pool size.
- [ ] Aligned `connectionTimeout`, `validationTimeout`, and `maxLifetime` with DB/proxy/network timeouts.
- [ ] Understood the effect of `minimumIdle`/`idleTimeout` on baseline open connections and bursts.
- [ ] Configured Hikari/Micrometer metrics and baseline-calibrated alerts instead of relying solely on `active/max`.
- [ ] Accounted for `JobRepository` create/update/checkpoint traffic and `JobExplorer` polling.
- [ ] Verified readers/writers use the right transaction manager with no mis-wired metadata/business beans.
- [ ] If DataSources are separate, verified idempotency and tested data-committed / metadata-failed scenarios.
- [ ] Verified remote partition workers share the same logical metadata repository with pool budgets sized for max replicas.
- [ ] Avoided provisioning unnecessary metadata pools on remote chunking workers that only process chunk requests.
- [ ] Benchmarked with representative worker/partition counts, chunk sizes, and batch windows.
- [ ] Tested metadata outages, pool exhaustion, worker crashes, and restarts of the same JobInstance.
- [ ] Documented a runbook for inspecting `JobExecution`/`StepExecution` stuck in `STARTED` without manual status edits.
- [ ] Established `BATCH_*` schema migration/backup procedures, retention, secret management, and DB access control.

## 25. References

- [Spring Batch Reference — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): JobRepository, DataSource, and isolation configuration.
- [Spring Batch Reference — Meta-Data Schema](https://docs.spring.io/spring-batch/reference/schema-appendix.html): metadata schema and restart state.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, partitioning, and remote chunking.
- [Spring Batch Reference — Transaction Appendix](https://docs.spring.io/spring-batch/reference/transaction-appendix.html): transactions and retries in chunk processing.
- [Spring Batch 5.2 API — EnableBatchProcessing](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/configuration/annotation/EnableBatchProcessing.html): `dataSourceRef`, `transactionManagerRef`, and batch infrastructure.
- [Spring Batch 5.2 API — DefaultBatchConfiguration](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/configuration/support/DefaultBatchConfiguration.html): customizing DataSource/TM for JobRepository.
- [HikariCP — Configuration](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby): `maximumPoolSize`, `minimumIdle`, timeouts, lifetime, and metrics.
- [HikariCP — About Pool Sizing](https://github.com/brettwooldridge/HikariCP/wiki/About-Pool-Sizing): why oversized pools can make databases slower.
- [Spring Boot Reference — Working with SQL Databases](https://docs.spring.io/spring-boot/reference/data/sql.html): DataSource configuration and connection pooling.
- [Micrometer Reference — Instrumentation Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html): measuring latency, counters, and tags.
- [PostgreSQL — Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html): `pg_stat_activity` and lock/session diagnostics.
- [PostgreSQL — Connection Settings](https://www.postgresql.org/docs/current/runtime-config-connection.html): `max_connections` and session management.

> **Remember:** The metadata connection pool is **a bounded resource serving Spring Batch's lifecycle and checkpoints**, not an arbitrary speed dial. Size it using checkout hold times, real concurrency, and **cluster-wide** connection budgets; distinguish pool waits from slow database transactions; split metadata/business pools when measured evidence warrants it, while managing consistency when they commit independently. A well-scaled system succeeds only when **JobRepository preserves accurate state, jobs restart safely, and business throughput meets SLAs**.
