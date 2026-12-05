# Database Connection Usage When Scaling Spring Batch

## Learning Objectives

After this lesson, you will be able to:

- Understand **database connection usage** in a Spring Batch job and distinguish physical connections, pooled checkouts, transaction sessions, active queries, and connection wait queues.
- Explain the meaning of HikariCP's **active, idle, pending, total, max, and timeout** metrics, along with their limits when reasoning about performance.
- Calculate **cluster-wide connection budgets** for managers, multi-threaded steps, parallel steps, local/remote partitioning, `JobRepository`, read sources, and write sinks.
- Explain why `JdbcCursorItemReader`, chunk transactions, JDBC writers, retries, and long-running transactions hold connections longer than expected.
- Measure pool health with **Micrometer / Spring Boot Actuator / Prometheus** and correlate with `pg_stat_activity`, lock waits, and PostgreSQL stats.
- Tune HikariCP settings purposefully—including `maximumPoolSize`, `minimumIdle`, `connectionTimeout`, `maxLifetime`, and `leakDetectionThreshold`—and recognize which settings **cannot fix a DB bottleneck**.
- Use **Java 17 / Spring Batch 5.x** examples to design `@StepScope` readers, writers, bounded worker executors, and connection-pressure observation points.
- Run sustained scaling/load tests, diagnose timeouts, connection leaks, and pool starvation, and recommend verified concurrency limits.
- Ensure retries/restarts, stable snapshots, thread safety, and business correctness even under database overload.

## 1. Scenario: CPU Has Headroom Yet Adding Workers Slows the Job

The **SPRING_BATCH_SCALING_OPERATIONS** module targets scaling Spring Batch on large workloads via multi-threaded steps, parallel steps, partitioning, and distributed architectures; doing so safely requires measuring bottlenecks, thread safety, retries/restarts, and real resource usage.

Suppose an application ingests **24 million orders** from PostgreSQL into an output table. With four workers, throughput reaches `5,000 items/s`. After scaling up to 16 workers, average CPU stays under 50%, yet:

- Throughput drops to `3,100 items/s`.
- JDBC connection acquisition wait spikes.
- HikariCP reports `active` pinned near `maximumPoolSize` and `pending > 0`.
- PostgreSQL shows many `idle in transaction` or lock-waiting sessions.
- Several chunks time out and retry, driving attempted writes above actually committed records.

The problem is not necessarily CPU scarcity; **connection acquisition, transaction latency, or database contention** has likely become the bottleneck.

~~~mermaid
flowchart LR
    M["Manager / Parallel Steps"] --> E["TaskExecutor: bounded threads"]
    E --> W1["Worker 1"]
    E --> W2["Worker 2"]
    E --> WN["Worker N"]
    W1 --> P["HikariCP: active / idle / pending"]
    W2 --> P
    WN --> P
    P --> DB["PostgreSQL: sessions / locks / IO"]
    M --> JR["JobRepository"]
    JR --> DB
    DB --> O["Business output commits"]
~~~

**Key point:** adding threads or pods does not magically give the database more capacity. When the DB is already saturated, adding connections increases contention, stretches transactions, and lowers **goodput**.

## 2. Core Concepts: A Connection Is Not Just "One Query"

A JDBC application with a connection pool involves several distinct concepts:

| Concept | Meaning | What you CANNOT infer directly |
| --- | --- | --- |
| **Physical connection** | Actual connection from pool to DB/server/proxy | Not a JVM thread or a single query |
| **Logical connection handle** | `Connection` object borrowed by code from `DataSource` | Does not necessarily open a new physical socket |
| **Pool active** | Connections borrowed from the pool and not yet returned | Does not mean DB CPU is running queries for all of them |
| **Pool idle** | Physical connections in the pool ready to be borrowed | Does not mean the database incurs zero session resources |
| **Pool pending** | Threads waiting for the pool to hand out a connection | Does not automatically mean slow SQL—only that demand > immediate supply |
| **Pool total** | Physical connections currently held in the pool per gauge | May be below max during ramp-up, DB failures, or resizing |
| **Pool maximum** | Connection cap for **that single pool** | Not a cluster-wide or PostgreSQL-wide cap |
| **DB session** | Client session visible from the database | Proxies may break 1:1 mapping with app pools |
| **DB active query** | PostgreSQL backend currently executing work | Not equal to Hikari `active` |
| **Transaction open** | Uncommitted/unrolled-back transaction | May run zero SQL while holding locks/snapshots |

Normally one physical Hikari connection maps to one PostgreSQL backend session, though PgBouncer in **transaction pooling** or other proxies can break that 1:1 mapping.

### Why Does `active` Not Equal Running Queries?

When code borrows a connection and calls an external HTTP API before returning it, Hikari reports `active=1` for the entire network wait even while PostgreSQL executes zero SQL. If a transaction remains open, the session may sit `idle in transaction`, holding locks or snapshots that block other transactions.

Conversely, one slow SQL statement can pin an active connection for a long time, pushing `pending` upward while `active` hits the pool cap—distinguish **query latency** from **how long code holds a connection**.

## 3. Connection Lifecycle Within a Spring Batch Chunk

In chunk-oriented processing, a Step reads → processes → writes → updates state → commits. Involved connections can come from **multiple `DataSource`s**.

~~~mermaid
sequenceDiagram
    participant W as Worker Step
    participant R as ItemReader
    participant X as Chunk Tx Manager
    participant P as Hikari Pool
    participant DB as Database
    participant J as JobRepository
    W->>R: open(ExecutionContext)
    R->>P: Open connection/cursor if needed
    P->>DB: Create or reuse DB session
    loop Each chunk
      X->>P: Borrow transaction connection
      W->>R: read items
      W->>W: process items
      W->>DB: writer uses tx-bound connection
      W->>R: ItemStream.update(context)
      W->>J: Persist StepExecution/context
      X->>DB: Commit or rollback
      X->>P: Return transaction connection
    end
    W->>R: close()
    R->>P: Close cursor, return connection as appropriate
~~~

This diagram is a **logical model**; exact connection ordering and scope depend on the reader, writer, transaction manager, `JobRepository` configuration, and whether reads and writes share a `DataSource`.

### Readers Differ in Connection Lifetime

- `JdbcCursorItemReader` can open a connection/cursor during `ItemStream.open` and hold it until `close` across the entire Step, depending on `useSharedExtendedConnection` and `DataSource` setup. Thus **one reader can hold a connection across many chunks**.
- `JdbcPagingItemReader` issues paged queries; connection checkout lifetimes follow DAO/JDBC/transaction boundaries rather than holding a single long-lived cursor.
- File readers need zero DB connections for input, yet the writer or `JobRepository` still uses JDBC.
- HTTP/broker readers have different resource lifetimes and backpressure than JDBC; never budget a source JDBC connection if the source does not use JDBC.

### Chunk Transactions and JobRepository

When the writer shares a `DataSource` and transaction manager with the chunk, it can reuse the thread-bound transaction connection. If `JobRepository` uses a separate `DataSource`, metadata writes require **connections from a different pool**; if they share a DB with different transaction propagation, measure the actual configuration.

**Never apply a blanket rule "one connection per worker."** A worker may hold a cursor reader connection **plus** a transactional write connection while metadata uses another. Some checkouts happen sequentially and others overlap. Observe real high-water marks.

### Risks with Remote Workers

When each JVM owns a `HikariDataSource`, connection pools are **per process**. Manager, worker-A, and worker-B each hold separate pools. Setting `maximumPoolSize=20` per pod does not cap the whole system at 20 connections.

## 4. Cluster-Wide Connection Budget Formulas

With `m` application instances, each having `p` pools, the **potential** connection ceiling is:

~~~text
configured_pool_connection_ceiling
    = SUM(all process instances, all applicable pools, maxPoolSize)

total_possible_DB_client_sessions
    ≈ configured_pool_connection_ceiling
      + admin / reporting / migration / other apps
~~~

Only sum pools connecting to the same target database/server/quota; budget separate DB servers separately. With PgBouncer or DB proxies, distinguish **client pool limit**, **proxy connection limit**, and **backend server connection limit**.

### Numerical Example

Assume PostgreSQL `max_connections=200`; DBAs reserve 40 connections for admins, other apps, monitoring, and contingency. Maximum budget remaining for batch:

~~~text
C_DB_configured       = 200
C_reserved_by_policy  = 40
C_available_for_batch = 160
~~~

Topology:

| Component | Instances | Max pool/instance | Connection ceiling |
| --- | ---: | ---: | ---: |
| Manager | 2 | 12 | 24 |
| Worker | 12 | 10 | 120 |
| Admin/utility batch | 1 | 8 | 8 |
| **Total batch ceiling** | | | **152** |

`152 < 160`, yet **this is only a preliminary budget check**. It does not mean the DB performs well when 152 connections query the same table simultaneously. Also budget for failover/rollouts: if a rolling deploy temporarily overlaps 4 extra workers, the ceiling jumps by 40 and breaches the budget.

### Do Not Treat `max_connections` as a Performance Target

`max_connections` is a session limit; PostgreSQL also consumes memory and manages locks/snapshots per concurrent session. More connections can degrade throughput via CPU scheduling, I/O, lock waits, or buffer contention.

A good target is **enough connections for sustained goodput under acceptable contention**, with headroom for failover and ops—not maximizing session count.

## 5. Budgeting by Role: Reader, Writer, Repository

An approximate planning model:

~~~text
C_source ≈ live_cursor_readers
           + noncursor_source_operations_in_flight
           + source_admin / audit

C_target ≈ simultaneous_writer_transactions
           + other_target_operations_in_flight

C_repository ≈ concurrent_metadata_operations
               + launcher / explorer / management overhead
~~~

This represents **concurrent checkout demand**, not physical connections permanently held. `C_source` and `C_target` may share a pool or reuse a transaction connection. **Never add rows mechanically if they share transactions or pools.**

### Illustrative Estimation Table

Suppose local partitioning runs 8 concurrent workers in one JVM:

- Each worker uses `JdbcCursorItemReader` holding up to one input connection.
- Each worker runs a concurrent business chunk transaction that may need another connection if the cursor uses its own.
- `JobRepository` uses a dedicated pool and updates metadata at chunk boundaries.
- Manager/validation steps may borrow connections to check status.

A **conservative budget across two separate pools** sizes the source pool for ~8 long-lived cursors, the target pool for ~8 concurrent writer transactions plus headroom, and the repository pool for metadata traffic. If source and target share one pool, peak checkouts can approach `8 + 8` under separate-cursor wiring—**do not assume 8**.

Exact numbers depend on lifecycle and transaction wiring. Measure `active`/`pending` and PostgreSQL sessions while **8 concurrent workers run** instead of relying rigidly on theory.

### Multi-Threaded Steps

One `StepExecution` running multiple chunk threads can open multiple concurrent transaction connections. Shared readers/writers may not be thread-safe; connection usage cannot be separated from **thread safety** and checkpoint semantics.

### Parallel Steps

Multiple distinct steps may read the same source or write the same DB concurrently. Pool budgets must cover the **sum of concurrency across overlapping steps**, not just the slowest step or each step in isolation.

## 6. HikariCP: Understanding Six Foundational Metrics

In Spring Boot using HikariCP and Micrometer, typical metrics follow these patterns depending on registry/naming conventions:

| Meaning | Common Prometheus name | How to read |
| --- | --- | --- |
| Active connections | `hikaricp_connections_active` | Currently borrowed from pool |
| Idle connections | `hikaricp_connections_idle` | Ready in pool, not borrowed |
| Total connections | `hikaricp_connections` | Total physical connections managed |
| Pending threads | `hikaricp_connections_pending` | Threads waiting on `getConnection()` |
| Max configured connections | `hikaricp_connections_max` | Pool capacity ceiling |
| Min configured idle | `hikaricp_connections_min` | Configured `minimumIdle` |
| Connection acquisition time | `hikaricp_connections_acquire_seconds` or timer | Time spent waiting to borrow a connection |
| Connection usage time | `hikaricp_connections_usage_seconds` or timer | Time from borrow until return |
| Connection timeout count | `hikaricp_connections_timeout_total` | Times a connection was not acquired before deadline |

**Verify exact metric names on `/actuator/prometheus`** for your application and registry version. Timers export `_seconds_count`, `_seconds_sum`, or `_seconds_bucket` if histograms are enabled; exact suffixes depend on exporter config.

### Relationship Between Active, Idle, and Total

At a steady moment in the pool:

~~~text
total_connections ≈ active_connections + idle_connections

0 <= active_connections <= configured_max
0 <= idle_connections <= configured_max

pending_threads can be > 0 even when
total_connections < configured_max (pool creating connections,
DB refusing connections, slow network, or transient state)
~~~

Gauges are asynchronous snapshots, so `active + idle = total` is not guaranteed identically in every scrape. Never alert on a 1-connection mismatch in a single scrape.

### Sample Interpretation

~~~text
Pool=source: active=8, idle=0, pending=12, max=8
Pool=target: active=3, idle=5, pending=0, max=8
~~~

The source pool is under heavy checkout pressure while the target pool has headroom. Enlarging the target pool will not fix source connection waits. Yet before raising source max, determine whether connections are held by **long-lived cursors, transactions/locks, slow queries, or leaks**.

### When `active=max` Yet `pending=0`

A pool running at full capacity is **not automatically an incident** if there is zero waiting, acquisition P95 is low, and throughput/latency meet SLAs. Conversely, rising `pending`, rising timeouts, or dropping throughput strongly signals capacity shortage or overly long checkouts.

## 7. Spring Boot + Hikari: Bounded and Named Pool Configuration

Example application YAML for **one `DataSource`** (illustrative values; must benchmark):

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://db.internal:5432/orders
    username: batch_app
    password: change-me-via-secret-manager
    hikari:
      pool-name: batch-orders
      maximum-pool-size: 12
      minimum-idle: 4
      connection-timeout: 10000
      validation-timeout: 3000
      idle-timeout: 600000
      max-lifetime: 1740000
      keepalive-time: 300000
      leak-detection-threshold: 30000

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  metrics:
    tags:
      application: spring-batch-orders
~~~

**Never commit real passwords to Git**; the example uses an illustrative placeholder. In production, inject credentials via secure secret management and restrict access to metrics endpoints—`/actuator/prometheus` can expose operational details.

### Meaning of Each Setting

- `maximumPoolSize=12`: Hikari will not hand out more than 12 connections at once for this pool; not a cluster-wide limit.
- `minimumIdle=4`: target idle count; `minimumIdle` defaults to `maximumPoolSize` if unset, creating a fixed-size pool in many setups.
- `connectionTimeout=10000` (ms): max wait to acquire a connection from the pool before throwing; **not** SQL execution or commit timeout.
- `validationTimeout=3000` (ms): connection validation timeout; must be less than `connectionTimeout` per HikariCP validation rules.
- `idleTimeout=600000`: idle connections above `minimumIdle` may be retired by the housekeeper, not guaranteed on the exact millisecond.
- `maxLifetime=1740000`: max physical connection lifetime in the pool. Hikari never forcefully closes a connection **currently borrowed** mid-transaction; once returned, expired connections are retired.
- `keepaliveTime=300000`: keeps **idle** connections alive so network devices do not drop idle sockets; must be shorter than `maxLifetime` and meet version constraints.
- `leakDetectionThreshold=30000`: logs a warning when a connection is held past the threshold; **never closes the connection** or fixes leaks.

These values are starting points, not universal recommendations. Align them with DB/network idle timeouts, transaction timeouts, and long-lived cursor needs. Keep `maxLifetime` aligned with infrastructure limits without setting it so low that it causes connection churn.

### Leak Detection: False Positives from Long Cursors

A `JdbcCursorItemReader` may hold a connection for minutes if a step runs long. `leakDetectionThreshold=30s` can log "apparent connection leak" warnings even though the connection closes cleanly at step end. Do not treat every leak warning as a real leak; inspect the stack trace, borrow duration, step lifecycle, and whether `close()` happens on failure paths.

### Distinguishing Different Timeouts

- JDBC checkout timeout: waiting for the pool to hand out a connection.
- SQL statement/query timeout: driver/DB limit on query execution time.
- Transaction timeout: limit enforced by transaction manager/framework.
- Network/socket timeout: TCP read/write timeouts.
- Database lock timeout: DB policy cap on lock waiting.
- Application-level chunk timeout: application-defined rule.

Raising `connectionTimeout` only makes threads wait longer when the pool is choked—it never increases throughput.

## 8. Observing Both Ends: Pool Metrics and PostgreSQL Sessions

Hikari metrics show **JVM-side checkouts**; `pg_stat_activity` shows **live backend sessions** in PostgreSQL. Comparing both tells you whether connections are held by app code or the DB.

PostgreSQL query example:

~~~sql
SELECT
    application_name,
    usename,
    state,
    wait_event_type,
    wait_event,
    COUNT(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY application_name, usename, state, wait_event_type, wait_event
ORDER BY sessions DESC;
~~~

A session with `state='active'` may still be waiting on locks or I/O—"active" does not automatically mean burning CPU. Always check `wait_event_type` and `wait_event`.

### Finding Long-Held Transactions

~~~sql
SELECT
    pid,
    application_name,
    usename,
    state,
    wait_event_type,
    wait_event,
    now() - xact_start AS transaction_age,
    now() - query_start AS current_query_age,
    left(query, 180) AS query_sample
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start ASC
LIMIT 30;
~~~

Permissions on `pg_stat_activity` may restrict viewing queries from other sessions; use an appropriately privileged monitoring role. Never paste queries containing PII, raw SQL parameters, or credentials into unprotected logs or tickets.

### Watch Out for `idle in transaction`

When a connection opens a transaction and stops sending SQL without committing or rolling back, PostgreSQL reports `idle in transaction`. It can hold snapshots or locks and interfere with autovacuum and concurrent transactions.

Do not confuse `state='idle'` (no open transaction) with `idle in transaction`. Idle pooled connections are normal and **not automatically leaks**.

### Checking `max_connections` and Reserved Slots

~~~sql
SHOW max_connections;
SHOW superuser_reserved_connections;
SHOW reserved_connections;
~~~

`reserved_connections` exists on PostgreSQL versions that support it; older versions may lack it. Shown values are configuration caps—subtract budgets for other roles/apps and real server limits. In managed databases, providers may impose extra limits or proxies; verify against your exact infrastructure.

## 9. Checking DB Locks When Connection Count Rises

Pool `pending` can climb because workers hold connections while waiting on locks. Slow lock waits prolong checkouts, forcing more threads to wait on the pool.

~~~mermaid
flowchart LR
    A["Many concurrent writers"] --> L["Row/table lock contention"]
    L --> T["Transaction duration rises"]
    T --> C["Connection usage duration rises"]
    C --> P["Hikari active=max, pending rises"]
    P --> R["Timeout / retry"]
    R --> A
~~~

This feedback loop becomes especially dangerous when retries happen immediately without backoff.

### PostgreSQL: Sessions Waiting on Events

~~~sql
SELECT
    pid, application_name, state,
    wait_event_type, wait_event,
    now() - query_start AS query_age,
    left(query, 200) AS query_sample
FROM pg_stat_activity
WHERE datname = current_database()
  AND wait_event_type IS NOT NULL
ORDER BY query_start NULLS LAST;
~~~

### Finding Who Is Blocking Whom

~~~sql
SELECT
    blocked.pid AS blocked_pid,
    blocked.application_name AS blocked_app,
    pg_blocking_pids(blocked.pid) AS blocking_pids,
    now() - blocked.query_start AS blocked_query_age,
    left(blocked.query, 160) AS blocked_query
FROM pg_stat_activity blocked
WHERE blocked.datname = current_database()
  AND cardinality(pg_blocking_pids(blocked.pid)) > 0
ORDER BY blocked.query_start NULLS LAST;
~~~

Run on PostgreSQL versions supporting `pg_blocking_pids`, with proper monitoring privileges and care under high session counts. Even with zero blockers, DB I/O saturation can lengthen active checkouts and push `pending` up.

**Never treat the symptom by merely raising `maximumPoolSize`** when transaction locks are the root cause. Identify hot keys, transaction scope, isolation, indexes, batch writes, and per-partition concurrency.

## 10. Prometheus/PromQL: Tracking Saturation, Waiting, and Timeouts

Examples assume HikariCP metrics are exported via Spring Boot Actuator and Micrometer. **Verify exact names on your live endpoint** as versions and naming conventions differ.

### Active Pool Ratio vs. Max

~~~promql
hikaricp_connections_active
/
clamp_min(hikaricp_connections_max, 1)
~~~

Preserve `pool`/`application`/`instance` labels so numerator and denominator match **the same pool on the same process**. Never sum `active` across all pods and divide by one pod's `max`.

### Total Pending Threads

~~~promql
sum by (pool) (hikaricp_connections_pending)
~~~

When grouping by `pool`, also inspect per-instance breakdowns; one hot instance with high `pending` can hide behind cluster averages.

### 5-Minute Connection Timeout Rate

~~~promql
sum by (pool) (
  rate(hikaricp_connections_timeout_total[5m])
)
~~~

### Connection Acquisition Wait Time

If the registry exports the Hikari acquisition timer as `hikaricp_connections_acquire_seconds_sum` and `_count`:

~~~promql
sum by (pool) (
  rate(hikaricp_connections_acquire_seconds_sum[5m])
)
/
clamp_min(
  sum by (pool) (
    rate(hikaricp_connections_acquire_seconds_count[5m])
  ), 0.000001
)
~~~

If histogram buckets are enabled, compute the percentile:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, pool) (
    rate(hikaricp_connections_acquire_seconds_bucket[5m])
  )
)
~~~

Without histogram distributions enabled, `_bucket` series may not exist. In that case, never call `sum/count` a P95 percentile—it is the **mean**, not P95.

### Charts to Place Side by Side

- Hikari `active`/`idle`/`pending`/`max` per pool/instance.
- Acquisition P95, usage duration, and timeout rate.
- PostgreSQL `active query`, `idle in transaction`, lock waits, I/O waits.
- Step `readCount`/`writeCount`/`commitCount`/`rollbackCount` and business goodput.
- Worker active threads, executor queues, heap/GC, CPU throttling.
- Chunk duration, DB transaction duration, retries/backoff, DLQ if using a broker.

An `active/max=100%` spike for 20 seconds does not by itself prove the pool needs resizing; **`pending` + acquisition latency + timeouts + throughput trends** tell the real story.

## 11. Java 17 / Spring Batch 5.x: Stateful Cursor Readers Isolated per Partition

Example job reading orders captured into an immutable snapshot. Each partition gets its own `StepExecution` covering `[startInclusive, endExclusive)`, allowing the reader to reopen at the exact checkpoint on restart.

### 11.1. Source and Result Schemas

~~~sql
CREATE TABLE batch_order_snapshot (
    snapshot_id VARCHAR(100) NOT NULL,
    order_id BIGINT NOT NULL,
    source_version BIGINT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (snapshot_id, order_id)
);

CREATE TABLE batch_order_result (
    snapshot_id VARCHAR(100) NOT NULL,
    order_id BIGINT NOT NULL,
    source_version BIGINT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (snapshot_id, order_id)
);
~~~

In production, add a capture protocol ensuring the snapshot stays immutable once `READY`, retention for restarts, and output management per business contracts. Both tables share one DB here for illustration; if source and target live on separate DBs, pool, transaction, and consistency designs must reflect that.

### 11.2. `@StepScope` Reader

~~~java
import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

record OrderRow(
        String snapshotId,
        long orderId,
        long sourceVersion,
        String payload) {}

@Configuration
class ConnectionAwareReaderConfig {

    @Bean("orderCursorReader")
    @StepScope
    JdbcCursorItemReader<OrderRow> orderCursorReader(
            DataSource dataSource,
            @Value("#{stepExecutionContext['snapshotId']}")
                String snapshotId,
            @Value("#{stepExecutionContext['startInclusive']}")
                Long startInclusive,
            @Value("#{stepExecutionContext['endExclusive']}")
                Long endExclusive) {

        if (snapshotId == null || snapshotId.isBlank()
                || startInclusive == null || endExclusive == null
                || startInclusive >= endExclusive) {
            throw new IllegalArgumentException(
                    "Invalid partition ExecutionContext");
        }

        return new JdbcCursorItemReaderBuilder<OrderRow>()
                .name("orderCursorReader")
                .dataSource(dataSource)
                .sql("""
                    SELECT order_id, source_version, payload
                    FROM batch_order_snapshot
                    WHERE snapshot_id = ?
                      AND order_id >= ?
                      AND order_id < ?
                    ORDER BY order_id
                    """)
                .preparedStatementSetter(ps -> {
                    ps.setString(1, snapshotId);
                    ps.setLong(2, startInclusive);
                    ps.setLong(3, endExclusive);
                })
                .rowMapper((rs, rowNum) -> new OrderRow(
                    snapshotId,
                    rs.getLong("order_id"),
                    rs.getLong("source_version"),
                    rs.getString("payload")))
                .fetchSize(500)
                .saveState(true)
                .build();
    }
}
~~~

**Connection usage implications:**

- A `JdbcCursorItemReader` normally opens a JDBC connection/cursor in `open()` and closes it in `close()`. If a partition runs for 30 minutes, the reader can hold a pooled connection for that long duration depending on shared/extended connection config.
- `fetchSize(500)` is a **driver hint**, not a guarantee of server-side cursors or 500 records/connection. In PostgreSQL JDBC, streaming also depends on auto-commit and driver/transaction conditions; test on your exact version.
- `ORDER BY order_id` aligned with the primary key guarantees deterministic ordering within the snapshot, required for state-based restarts.
- `saveState(true)` lets `ItemStream` persist progress, **not** survive a JVM crash on the old connection: the new node opens a fresh connection/cursor and resumes from the checkpoint.
- `@StepScope` resolves a bean per partition `StepExecution`; it does **not** make a shared singleton reader thread-safe inside a multi-threaded step.

### Never Enlarge Thread Pools While Ignoring Cursor Connections

If 24 local/remote partitions run concurrently and each cursor holds a source connection, the source pool needs ~24 long-lived checkouts **if they share one pool**. Across multiple JVMs, each process holds its own connections. If the target writer also pulls from the same pool, `maximumPoolSize=24` may starve 24 cursors and 24 writer transactions trying to proceed together.

This is a **sizing scenario you must measure**: some reader setups use shared extended connections and some transactions/repositories reuse connections, yet never assume "24 workers only need 24 JDBC connections."

## 12. Chunk-Oriented JDBC Writers and Pool Interaction

In Spring Batch, the writer runs inside the chunk transaction (when configured appropriately). This example uses `JdbcTemplate.batchUpdate` to avoid a SQL round-trip per item.

~~~java
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration
class ConnectionAwareWriterConfig {

    @Bean("orderResultWriter")
    ItemWriter<OrderRow> orderResultWriter(
            JdbcTemplate jdbcTemplate) {

        return chunk -> {
            var items = chunk.getItems();
            if (items.isEmpty()) {
                return;
            }

            jdbcTemplate.batchUpdate("""
                INSERT INTO batch_order_result(
                    snapshot_id, order_id, source_version, payload
                )
                VALUES (?, ?, ?, ?)
                ON CONFLICT (snapshot_id, order_id)
                DO UPDATE SET
                    source_version = EXCLUDED.source_version,
                    payload = EXCLUDED.payload
                WHERE (
                    batch_order_result.source_version,
                    batch_order_result.payload
                ) IS DISTINCT FROM (
                    EXCLUDED.source_version,
                    EXCLUDED.payload
                )
                """,
                items,
                200,
                (ps, row) -> {
                    ps.setString(1, row.snapshotId());
                    ps.setLong(2, row.orderId());
                    ps.setLong(3, row.sourceVersion());
                    ps.setString(4, row.payload());
                });
        };
    }
}
~~~

**Explanation:**

- `JdbcTemplate` borrows a connection from the Spring-managed transaction context when wired to the right `DataSource`/`PlatformTransactionManager`.
- Batch updates cut round-trips, yet do **not** automatically make transactions short: large chunk sizes or lock contention still hold connections long.
- `ON CONFLICT` keeps replays on the same snapshot from corrupting final row state, while external side effects like emails, payments, audit triggers, or event publishing still need their own idempotency.
- `batchUpdate` returns JDBC driver update counts; with `ON CONFLICT DO UPDATE ... WHERE`, you cannot assume `writeCount == new unique business rows`. Use separate business goodput/audits.
- `.batchUpdate(...,200,...)` is an illustrative JDBC batch size; step chunk size may differ. Tune by testing P95 transaction latency, memory, and DB contention.

**Pool wiring warning:** if reader and writer point to two different `DataSource`s while the Step uses a single transaction manager, they **do not automatically share an atomic transaction**. With a third DB for `JobRepository`, mind the commit–checkpoint failure window and ensure writer idempotency.

## 13. Local Partition Manager/Workers and Executor Caps

With local partitioning, cap concurrent workers using a `ThreadPoolTaskExecutor`. Spring Batch 5.x example:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.beans.factory.annotation.Bean;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
class ConnectionBudgetJobConfig {

    @Bean("demoPartitioner")
    Partitioner demoPartitioner() {
        return gridSize -> {
            // Example: finalized manifest with 4 deterministic ranges.
            long[] bounds = {1L, 1001L, 2001L, 3001L, 4001L};
            var result = new LinkedHashMap<
                    String, ExecutionContext>();

            for (int i = 0; i < bounds.length - 1; i++) {
                var context = new ExecutionContext();
                context.putString("snapshotId", "orders-demo-snapshot");
                context.putLong("startInclusive", bounds[i]);
                context.putLong("endExclusive", bounds[i + 1]);
                result.put(
                        String.format("partition%04d", i),
                        context);
            }

            return result;
        };
    }

    @Bean("budgetedWorker")
    Step budgetedWorker(
            JobRepository repository,
            PlatformTransactionManager transactionManager,
            @Qualifier("orderCursorReader")
                JdbcCursorItemReader<OrderRow> reader,
            @Qualifier("orderResultWriter")
                ItemWriter<OrderRow> writer) {

        return new StepBuilder("budgetedWorker", repository)
                .<OrderRow, OrderRow>chunk(200, transactionManager)
                .reader(reader)
                .writer(writer)
                .build();
    }

    @Bean("budgetedExecutor")
    ThreadPoolTaskExecutor budgetedExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(4);
        executor.setThreadNamePrefix("budgeted-batch-");
        executor.initialize();
        return executor;
    }

    @Bean("budgetedManager")
    Step budgetedManager(
            JobRepository repository,
            @Qualifier("budgetedWorker") Step worker,
            @Qualifier("demoPartitioner") Partitioner partitioner,
            @Qualifier("budgetedExecutor")
                ThreadPoolTaskExecutor executor) {

        return new StepBuilder("budgetedManager", repository)
                .partitioner("budgetedWorker", partitioner)
                .step(worker)
                .gridSize(4)
                .taskExecutor(executor)
                .build();
    }

    @Bean("budgetedJob")
    Job budgetedJob(
            JobRepository repository,
            @Qualifier("budgetedManager") Step manager) {

        return new JobBuilder("budgetedJob", repository)
                .start(manager)
                .build();
    }
}
~~~

### Limitations of This Example

- `demoPartitioner` produces **four fixed ranges for an illustrative snapshot**, without querying a live source or acting as a general partitioning algorithm. In production, generate and validate a manifest upfront and keep it immutable across restarts.
- `gridSize=4` is only a hint under partitioner/handler semantics; the four-thread executor enforces the **concurrency cap** in this local JVM example.
- Real inputs require capturing exact IDs and versions upfront; never generate a fresh random `snapshotId` on every restart.
- `JobRepository`, `DataSource`, transaction manager, JDBC schema, and connection pool are supplied externally by the application.
- Within one JVM, if a shared pool has only four connections and four cursor readers hold all four across the Step, writers will suffer **starvation** when borrowing transaction connections.
- With remote partitioning, each worker JVM has its own executor and pool; never use the manager's executor limit to infer total DB connection ceiling.

### Budget Table for the Example

| Component | Illustrative concurrency | What to account for |
| --- | ---: | --- |
| Cursor readers | Up to 4 | Long-held connections while cursors remain open |
| Writer transactions | Up to 4 | Connections borrowed to commit chunks |
| `JobRepository` operations | Depends on metadata TX | Dedicated or shared DB pool and peak checkouts |
| Manager validation | May run pre-/during dispatch | Short-lived checkouts; do not assume 0 |
| Monitoring/admin | Concurrent with job | Operational headroom |

Never set `maximumPoolSize=4` just because `gridSize=4`. Measure how readers, writers, and the repository actually use connections while ensuring the DB is not overloaded when scaling.

## 14. Separating Source, Target, and JobRepository Pools

For large workloads, separating `DataSource`s helps:

- Prevent read cursors from exhausting writer connections.
- Expose distinct named Hikari metrics for source, target, and repository.
- Enforce separate credentials/quotas or even separate physical databases.
- Monitor metadata bottlenecks independently of business queries.

~~~mermaid
flowchart LR
    W["Worker Step"] --> S["Source Hikari Pool"]
    W --> T["Target Hikari Pool"]
    W --> R["Repository Hikari Pool"]
    S --> SD["Source PostgreSQL"]
    T --> TD["Target PostgreSQL"]
    R --> RD["JobRepository PostgreSQL"]
~~~

**This is a logical diagram, not a requirement for three physical DBs.** Many Spring Batch apps share one `DataSource`/transaction manager for business data and metadata. When splitting into three `DataSource`s, explicitly wire routing, `JobRepository`, transaction managers, `JdbcTemplate`, and `@Qualifier`s; Spring Boot will not guess which pool belongs to which component.

### Transaction Rules When Splitting Pools

With a source reader pool and target writer pool:

- The source reader opens a connection/cursor with its own lifecycle, potentially spanning many chunks.
- The writer's target transaction commits outputs.
- `JobRepository` writes checkpoints through the repository pool.
- A successful target commit followed by a failed repository commit can trigger **replay**.

Achieving business-level exactly-once semantics takes more than three small pools: you need an **idempotent writer**, stable snapshots/partitions, business keys/operation IDs, and reconciliation. If cross-DB atomicity is required, design an explicit distributed transaction protocol rather than assuming Spring Batch magically guarantees atomicity across three pools.

### Avoid Multiplying Connections Accidentally

If **each** worker JVM configures three pools, each with `maximumPoolSize=10`, across 10 JVMs:

~~~text
10 JVMs * 3 pools/JVM * 10 max/pool
= 300 possible physical connections
~~~

If all three pools hit the same PostgreSQL instance, the potential ceiling is 300 (excluding managers and other services). Logical pool separation does not create extra DB quota. If the three pools point to three separate DB hosts, budget each host independently.

## 15. When to Use Cursor, Paging, or File Readers?

No single reader fits every workload. Connection usage is a major decision factor:

| Reader | Connection pattern | Advantage | Risk |
| --- | --- | --- | --- |
| `JdbcCursorItemReader` | Can hold cursor/connection across Step | Sequential reads, low memory if driver streams properly | Long occupancy, snapshot/transaction lifetime, failover/reopen |
| `JdbcPagingItemReader` | Queries page by page; JDBC/tx checkout | Avoids one long-lived cursor in many setups | Needs unique sort key; deep offsets can get costly |
| File reader | Uses no JDBC for input | Saves source pool connections | I/O/storage throughput, checkpoint path/versioning |
| API reader | Uses HTTP client instead of JDBC | Uses zero source DB connections | API quotas, timeouts, retries, idempotency |
| Broker reader | Uses consumer/broker session | Fits streaming/chunked messages | ACKs, redelivery, ordering, backlogs |

### Cursors and Spring Transactions

`JdbcCursorItemReader` defaults to its own cursor connection depending on Spring Batch configuration. If you want the cursor to share an **extended connection** with the chunk transaction, configure `ExtendedConnectionDataSourceProxy` with a driver supporting required holdability; changing this alters **connection ownership, cursor lifetime, and restart behavior**, so test it thoroughly against the real DB and driver.

**Never enable a "share connection" option just to shrink `active` counts** without testing rollbacks, restarts, and writer interaction in the same transaction.

### Paging Is Not Free Either

A paging reader with `pageSize=1000` across dozens of workers still fires many source queries. If the database runs heavy scans/sorts on every page, read latency and checkout duration rise. Add indexes on `(snapshotId, partitionKey, stableSortKey)` and enforce deterministic ordering. With either cursor or paging, an immutable snapshot is essential for clean restarts.

### Do Not Use Hibernate/JPA Casually in Large Batches

When readers/processors hold entity graphs, lazy loading triggers N+1 queries and extra JDBC checkouts per item, inflating both connection usage and memory. For simple workloads, JDBC row mapping and explicit batch writes are far easier to measure. When using JPA, manage persistence-context flush/clear cycles and isolation explicitly rather than expecting Hibernate caches to solve DB limits.

## 16. Sizing with Little's Law — Use the Right Units

One technique to estimate checkout demand is Little's Law in steady state:

~~~text
L ≈ λ * W

L = average borrowed connections
λ = completed checkout rate, in borrows/second
W = average duration of one borrow, in seconds
~~~

**Important:** here `λ` is **connection borrows/s**, not necessarily business items/s. One chunk borrows one connection to write 200 items, or a cursor reader borrows once for an entire 30-minute Step. Substituting items/s for `λ` without knowing checkouts-per-item yields wrong sizing.

### Example

Suppose 500 checkouts/s complete in steady state, each held for an average of 0.020 seconds:

~~~text
L = 500 borrows/s * 0.020 s/borrow
  = 10 average active connections
~~~

A pool max of 10 is **not necessarily enough** because this is a mean. Bursts, P95/P99 usage, GC pauses, and lock contention will push active demand past 10; measure pending/acquisition timeouts and size headroom from actual distributions.

### Cursor Reader Example

A cursor reader borrows a connection **once for 20 minutes**, so `borrows/s` is tiny while `W` is huge. Average active connections still roughly equals concurrent open readers. That is why sizing from queries/s or borrows/s alone is insufficient.

### Rollout Budget Problem

Suppose PostgreSQL allocates `C_budget=160` connections to batch:

~~~text
2 managers * 10 maximumPoolSize = 20
12 workers * 10 maximumPoolSize = 120

Steady-state possible ceiling = 140
Remaining budget = 20
~~~

If a rolling deploy temporarily overlaps 4 extra workers:

~~~text
4 new workers * 10 max = 40
Temporary ceiling = 140 + 40 = 180
Budget = 160
Excess = 20
~~~

Even if old pods are draining, an overlap window can breach the quota. Cap `maxSurge`/rollout replicas, pool sizes, worker scale, or reserve headroom—do not wait for `too many connections` errors in production.

### JUnit 5 Check for Connection Budgets

Pure Java 17 math catches misconfigurations before deployment:

~~~java
import java.util.List;

record PoolAllocation(
        String role, int instances, int maxPerInstance) {

    long ceiling() {
        if (instances < 0 || maxPerInstance < 0) {
            throw new IllegalArgumentException(
                    "Pool allocations must be non-negative");
        }
        return Math.multiplyExact(
                (long) instances, (long) maxPerInstance);
    }
}

final class ConnectionBudget {

    static long totalCeiling(
            List<PoolAllocation> allocations) {
        return allocations.stream()
                .mapToLong(PoolAllocation::ceiling)
                .reduce(0L, Math::addExact);
    }

    static void requireWithinBudget(
            long allowedForBatch,
            List<PoolAllocation> allocations) {

        if (allowedForBatch < 0
                || totalCeiling(allocations) > allowedForBatch) {
            throw new IllegalStateException(
                    "Batch connection ceiling exceeds budget");
        }
    }
}
~~~

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class ConnectionBudgetTest {

    @Test
    void acceptsNormalTopology() {
        var pools = List.of(
                new PoolAllocation("manager", 2, 10),
                new PoolAllocation("worker", 12, 10));

        assertEquals(140L,
                ConnectionBudget.totalCeiling(pools));
        assertDoesNotThrow(() ->
                ConnectionBudget.requireWithinBudget(160, pools));
    }

    @Test
    void rejectsRollingSurge() {
        var pools = List.of(
                new PoolAllocation("manager", 2, 10),
                new PoolAllocation("workers-old", 12, 10),
                new PoolAllocation("workers-new", 4, 10));

        assertEquals(180L,
                ConnectionBudget.totalCeiling(pools));
        assertThrows(IllegalStateException.class,
                () -> ConnectionBudget.requireWithinBudget(
                        160, pools));
    }
}
~~~

This code computes the **worst-case ceiling**; it does not assert 100% of connections are open at once, nor replace database saturation and failure-recovery testing.

## 17. Why Is `pending` High? Diagnosing Along the Causal Chain

Place pool and DB metrics on the same time axis.

| Signal | Hypothesis | Follow-up verification |
| --- | --- | --- |
| `active=max`, `pending` rises, acquisition P95 rises | Pool starvation | Connection usage timer, cursor count, DB query/tx age |
| `active=max`, DB lock wait high | Transactions waiting on locks | `pg_blocking_pids`, hot keys, commit duration |
| `active=max`, DB CPU low, many `idle in transaction` | Transactions held open doing non-DB work | Query/tx age, code paths, HTTP calls inside TX |
| `total<max`, `pending` rises, connection errors | DB refusing sessions, network, or pool startup | Hikari exception logs, `max_connections`, network/TLS, proxy quota |
| High `idle`, low `active`, slow job | Bottleneck is elsewhere | CPU/GC, other source pool, broker, exhausted input |
| Timeouts spike right after rolling deploy | Total pool ceiling jumped suddenly | Pod surge/replicas and sessions by `application_name` |
| Source pool full, target pool idle | Reader cursors holding connections or slow source query | Step lifecycle, reader type, fetch size, source I/O |
| Target pool full, source pool idle | Writer/target DB transaction bottleneck | Batch SQL, indexes, locks, WAL/I/O |
| `JobRepository` pool full, business pools normal | Metadata contention / commit frequency | Chunk size, partition count, repository DB locks/I/O |
| Hikari leak warnings yet `active` drops after Step | Cursors intentionally held long | Borrow stacks, `open/close`, query latency |
| Hikari leak warnings never drop | Connections genuinely unclosed | Raw JDBC paths, exception cleanup, leak profiling |

### Suggested Investigation Order

1. Identify the exact pool causing `pending`/timeouts rather than looking at an aggregate dashboard.
2. Check `active/idle/total/max` and connection acquisition P95.
3. Inspect usage duration and thread stacks: is the connection held by a cursor, transaction, or HTTP/network wait?
4. Cross-check `pg_stat_activity`/`pg_blocking_pids` for slow SQL, locks, or `idle in transaction`.
5. Measure source reads, writer commit duration, `JobRepository` metadata latency, and useful throughput.
6. Check for newly added workers, rollout overlaps, autoscalers, cron jobs, or other apps sharing the DB.
7. Only then adjust pool max, chunk size, reader strategy, indexes, or concurrency.

**Principle:** never raise `maximumPoolSize` as a knee-jerk reaction. When the DB is saturated, a bigger pool simply shifts the queue **from the application pool into database locks, CPU, or I/O**, making timeouts and tail latency worse.

## 18. Real Connection Leaks, Long-Held Connections, and Transaction Boundary Bugs

Two incidents both raise Hikari `active` yet require completely different fixes:

- **Connection leak:** code borrows a connection and fails to return it due to missing `close()`/cleanup, especially on exception paths. Even when the job stops, `active` stays elevated.
- **Long-held connection:** code holds a connection intentionally, yet longer than the pool budget tolerates—for example, a cursor reader open for an entire Step or a transaction wrapping a slow HTTP call. Not a leak, yet still causes starvation.

### Anti-Pattern: Borrowing a JDBC Connection Without Closing It

~~~java
import javax.sql.DataSource;
import java.sql.Connection;

final class BrokenDao {

    private final DataSource dataSource;

    BrokenDao(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    void process() throws Exception {
        Connection connection = dataSource.getConnection();
        // If query/mapper throws an exception:
        // connection.close() is never called.
        connection.prepareStatement("SELECT 1").execute();
        // Missing finally/try-with-resources.
    }
}
~~~

For raw JDBC outside a Spring-managed transaction, use try-with-resources for connections, statements, and result sets:

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

final class SafeRawJdbcDao {

    private final DataSource dataSource;

    SafeRawJdbcDao(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    int readOne() throws SQLException {
        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps =
                     connection.prepareStatement("SELECT 1");
             ResultSet rs = ps.executeQuery()) {

            if (!rs.next()) {
                throw new SQLException("No result");
            }
            return rs.getInt(1);
        }
    }
}
~~~

**Critical boundary:** inside a Spring-managed `@Transactional` method, calling `dataSource.getConnection()` and `close()` manually does not always match the transaction-bound connection. Prefer `JdbcTemplate`, Spring Data, or `DataSourceUtils` per Spring's transaction contract rather than raw manual connection management inside transactions.

### Anti-Pattern: Performing HTTP I/O While Holding a JDBC Transaction

~~~java
// Dangerous pattern: holding a transaction open far too long.
// @Transactional
// void processOne(Order order) {
//     jdbc.update("UPDATE ...");
//     paymentClient.callRemoteApi(order);  // May wait 30 seconds.
//     jdbc.update("UPDATE ...");
// }
~~~

Once the transaction borrows a connection, the HTTP call stretches connection usage, holds locks, pins `active=max`, and drives `pending` up. Fix it by moving external calls out of the transaction, using an outbox, or designing an explicit idempotent state machine—preserving business consistency rather than naively dropping transactions.

### Distinguishing Them with Data

| Check | True leak | Valid long-held causing pressure |
| --- | --- | --- |
| Does `active` drop after job/step ends? | Usually stays high if unclosed | Usually drops when `ItemStream.close()`/TX ends |
| Hikari leak warning? | Likely | Also possible |
| Query/transaction age | May or may not be long | Usually shows long TX/cursor/lock |
| Reducing concurrency | Eases symptoms | Eases symptoms |
| Root fix | Close resources on all paths | Shorten TX, switch reader, or expand capacity with benchmarks |

`leakDetectionThreshold` aids investigation, yet **never** reclaims connections for the app. Never set it so low that legitimate cursor-reader logs flood out real leaks.

## 19. Pool Starvation from Nested Checkouts

A subtle deadlock/starvation occurs when threads **already hold connection A** and then each requests connection B from the **exact same pool** without releasing A.

Suppose a pool has max 4:

~~~text
Thread 1: holds Connection A1, waits for Connection B1
Thread 2: holds Connection A2, waits for Connection B2
Thread 3: holds Connection A3, waits for Connection B3
Thread 4: holds Connection A4, waits for Connection B4

Pool max = 4
Active = 4
Idle = 0
Pending = 4

No thread can finish to return A.
~~~

This happens when:

- Opening a cursor with its own connection and then needing a writer connection from the same pool.
- Nested transactions—especially `PROPAGATION_REQUIRES_NEW`—requesting a second connection while the outer transaction holds the first.
- DAO A calls DAO B using a different `DataSource` pointing to the same DB with misunderstood pool wiring.
- Application code holds a connection in a tasklet/request, spawns an async task that also needs a connection, and blocks waiting on that task.

### Design Guidelines

1. **Avoid nested checkouts** wherever possible; minimize connection hold times.
2. Separate source/target pools or change reader strategies when two roles contend.
3. Size pools by **maximum simultaneous connections per thread** under worst-case scheduling, not 1 connection/thread.
4. Never sprinkle `REQUIRES_NEW` on every item just to "force commits": it multiplies transaction/connection pressure and can break atomicity.
5. If a task holds a DB connection, never block waiting on another task needing the same pool without guaranteed headroom.
6. Always test high-load and crash/restart scenarios when multiple workers hold cursors and transactions simultaneously.

Pool starvation does not necessarily fill `pg_stat_activity` with active queries: most sessions may look idle or `idle in transaction` while Java threads block on the pool. Combine thread dumps, Hikari `pending`, and DB session states.

## 20. Retries, Restarts, Failover, and Connection Spikes

When scaling Spring Batch, a failure alters not only `StepExecution` but also DB connection demand.

### When a Worker Dies

- The dead node's physical connections are eventually closed by DB/OS/proxy timeouts; when the DB frees those sessions rarely aligns instantly with pod disappearance.
- A replacement pod may initialize its pool and open new connections before the DB cleans up old sessions.
- If the manager redelivers a partition/chunk after a lost reply, two workers may write concurrently, increasing connection demand and lock contention.
- `JobExecution` may stay `STARTED` after a crash; recover metadata via proper procedures rather than ad-hoc edits to `BATCH_*` tables.
- The new reader cursor must reopen from a **durable checkpoint** on the same snapshot/partition; the old connection never migrates to the new node.

### How a Retry Storm Exhausts the Pool

~~~mermaid
flowchart TD
    A["Slow DB transactions"] --> B["Active nears max"]
    B --> C["Pending / timeouts"]
    C --> D["Chunks FAIL or retry"]
    D --> E["More attempts / extra connections borrowed"]
    E --> B
    B --> F["Business goodput drops"]
~~~

Combine safeguards:

- Retries with **backoff and jitter** and bounded attempts; avoid immediate retries on the same hot row/locked resource.
- Bounded executors and rate limiters so demand never exceeds the DB budget.
- Never scale out pods merely because queue depth grows if the pool/DB is already saturated.
- Separate `connectionTimeout` from business SQL errors. Blindly retrying every `SQLException` masks bugs, constraint violations, or design deadlocks.
- Favor idempotent writers and immutable input snapshots so replays never corrupt outputs.

### Rolling Deploys Can Push Pool Ceilings Over Budget

Kubernetes/ASGs often spin up new instances before terminating old ones. If each worker pod uses `max=12`, surging temporarily from 8 to 12 pods lifts worker-only ceiling from 96 to 144—before counting managers, `JobRepository`, sidecars, migrations, and other workloads.

**Never bump DB `max_connections` as your sole firefighting move.** It increases memory/session overhead and shifts bottlenecks to CPU/I/O. Verify root cause, prepare rollback plans, and check reserved slots and real capacity.

## 21. Controlled Benchmarking and Fault Injection for Connection Usage

Measure connection usage on the same **snapshot/version** and representative workload rather than running tiny 30-second jobs and extrapolating peak pool needs.

### Experiment Plan

1. Lock a snapshot with production-like ID distribution, payload sizes, and processing cost.
2. Run a `1 worker` baseline measuring `goodput`, P95 chunk duration, Hikari `active/idle/pending`, and DB sessions/locks.
3. Step worker concurrency `1 → 2 → 4 → 8 → 12`; keep pool configs and DB quotas fixed unless they are the variable under test.
4. Hold steady state long enough at each step to observe locks, GC, connection lifetimes, and post-warmup retries.
5. Benchmark chunk sizes `100/200/500/1000` without changing worker count simultaneously if isolating cause.
6. Compare `JdbcCursorItemReader` vs. `JdbcPagingItemReader` on the same input, including restart tests.
7. Inspect `pg_stat_activity` and connection usage timers under steady load.
8. Inject transient PostgreSQL errors or artificial lock waits **in staging**; observe pool timeouts, retries, and recovery.
9. Kill a worker mid-chunk; restart with identical identifying parameters, preserve partition mapping, and reconcile outputs.
10. Simulate rolling-deploy surges to catch connection-budget breaches.
11. Reconcile source–target business keys/versions and side effects per contract.
12. Repeat trials multiple times, saving configs and time series rather than reporting a single peak throughput number.

### Expected Behavior Matrix

| Scenario | Observed symptoms | What to verify |
| --- | --- | --- |
| Pool too small for checkout demand | `pending`/acquisition wait climbs | Bottleneck is truly the pool while DB has headroom |
| DB saturated even with pool headroom | DB locks/I/O/CPU climb | Raising pool max does not improve goodput |
| Long-lived cursors | Source `active` stays high for long | Connections close cleanly on step end/failure |
| Deep-offset paging | Source query latency climbs near end | Indexes, keyset/order, and connection usage |
| Retry storm | Timeouts/rollbacks spike | Backoff/rate limits prevent attempt explosion |
| Pod rolling surge | DB sessions spike during pod overlap | Topology budget includes old + new |
| Worker crash after writer commit | Chunk may replay | Unique business keys, accurate output |
| Slow `JobRepository` | Metadata write/commit latency rises | Appropriate chunk size and repository pool |
| Slow external API inside TX | Pool `active` high while DB runs zero SQL | Shrink transactions and use outbox |
| True connection leak | `active` never drops after cleanup | Resources closed cleanly on exception paths |

### PASS Criteria

A configuration is considered healthy only when:

- Business goodput and end-to-end job SLAs are met—not just `readCount/s`.
- `pending`, acquisition latency, and timeouts stay within published operational bounds, including during recovery.
- DB connection budgets are respected in steady state, bursts, and rolling deploys.
- `idle in transaction` sessions and long-lived locks do not spike abnormally.
- Output after restarts/retries is complete, version-accurate, and free of double side effects.
- CPU/I/O and P95/P99 latency retain headroom for co-located workloads.

## 22. Alerts and Dashboards: Watching the Right Resource at the Right Level

A strong dashboard supports drill-downs along **pool → JVM/pod → database server → `StepExecution`/business output**.

| Signal | Granularity | When to alert |
| --- | --- | --- |
| `active/max` | Pool/instance | Sustained near max **and** queues/latencies rising |
| `pending` | Pool/instance | Continuously > 0 under real load across multiple windows |
| Acquisition P95 | Pool | Exceeds chunk budget, not just a single spike |
| Connection timeouts/min | Pool | Repeated timeouts over several minutes |
| Connection usage P95 | Pool | Grows disproportionately to workload or step lifecycle |
| `pg_stat_activity` sessions | DB/application | Approaching allocated budget, especially during rollouts |
| `idle in transaction` count/age | DB | Transactions stalled past agreed thresholds |
| DB lock waits/deadlocks | DB | Coinciding with dropping goodput and rising retries |
| `JobRepository` commit latency | Repository pool/DB | Metadata becoming a bottleneck |
| Writer unique commits/s | Business output | Sustained drop in useful throughput |
| Worker/pod count | Cluster | Autoscaler/rollout pushing connection ceiling upward |
| Retry/DLQ counts | Job/broker | Backlogs and failure amplification |

### Illustrative PromQL Alerts

Alerting on sustained pending checkouts (illustrative expression only; tune labels/thresholds):

~~~promql
max_over_time(
  hikaricp_connections_pending{pool="batch-orders"}[5m]
) > 0
~~~

This checks whether pending occurred **at any point within 5 minutes**, not whether it **persisted continuously**. To check sustained pending across the whole window:

~~~promql
min_over_time(
  hikaricp_connections_pending{pool="batch-orders"}[5m]
) > 0
~~~

Account for missing time series, scrape gaps, exporter label differences, and scrape intervals. Good operational alerts combine sustained `pending`, acquisition P95, and timeout rates—rather than spinning up 10 more pods the instant one pending thread appears.

### Avoid High-Cardinality Metrics

Never put `orderId`, `customerId`, `chunkId`, or `JobExecutionId` into Prometheus metric labels if every run generates unbounded new values. Keep low-cardinality labels such as `application`, `pool`, `workerRole`, and `environment`; put granular IDs in access-controlled logs and traces.

## 23. Runbook When Hikari Pending and JDBC Timeouts Climb

When operators see `SQLTransientConnectionException`, "Connection is not available", or sustained `pending > 0`:

1. **Identify the impacted pool:** source, target, repository, or another app pool? Check `pool` and `instance` labels.
2. **Confirm metrics and timeline:** `active/idle/total/max/pending`, acquisition latency, timeout rate, and onset time.
3. **Check actual concurrency:** pods/JVMs, worker threads, parallel steps, partition counts, rollout surges, and co-located DB jobs.
4. **Cross-check DB sessions:** `pg_stat_activity`, `state`, `wait_event_type`, `xact_start`, `pg_blocking_pids`; spot locks, long transactions, or slow source queries.
5. **Hunt for long-held connections:** `JdbcCursorItemReader`, transactions wrapping API calls, unclosed raw JDBC, nested `REQUIRES_NEW`, cursors/streams.
6. **Check DB headroom:** CPU, IOPS, WAL, lock waits, memory, server-side connection quota, and other apps.
7. **Inspect `JobRepository`:** overly frequent tiny chunk commits, metadata contention, missing `StepExecution` states, or retries.
8. **Relieve pressure safely if needed:** temporarily throttle dispatch, trim worker slots, curb retry storms, apply backoff; never kill DB sessions indiscriminately.
9. **Tune based on root cause:** fix leaks, shorten transactions, switch reader strategies, improve indexes, enlarge pools **only if the DB genuinely has headroom**, or rebalance connection budgets.
10. **Roll out under control:** test on a canary or representative staging load, tracking steady state and failure recovery.
11. **Reconcile outputs:** after failures/restarts, check missing/extra/version-mismatched records and business side effects.
12. **Document RTO, root cause, saturation point, and required changes** in runbooks and regression tests.

### Things You Should NOT Do

- Bump `maximumPoolSize` across every pod without multiplying by replica count.
- Enable backlog-driven worker autoscaling while the database is already saturated.
- Raise `connectionTimeout` from 10 seconds to 2 minutes and declare the incident solved.
- Automatically run `pg_terminate_backend` on every `idle in transaction` session without understanding business transactions and recovery.
- Close a singleton `DataSource` mid-Step to "free" connections.
- Edit `BATCH_*` tables or delete checkpoints to force restarts after a pool outage.
- Equate `Hikari active == PostgreSQL active query` and optimize the wrong layer.
- Keep slow HTTP calls inside JDBC transactions and merely enlarge the pool to mask the symptom.

## 24. Case Study Exercise: 12 Workers, Three Pools, and a Rolling Deploy

A local/remote partitioning Spring Batch system has this topology:

~~~text
PostgreSQL max_connections = 180
DBA reserved by policy for others/admin = 35
Batch connection budget = 145

Manager: 2 JVMs, each maxPoolSize = 10
Workers: 10 JVMs, each maxPoolSize = 10
Utilities: 1 JVM, maxPoolSize = 8

During deployment: 4 new worker JVMs start
before 4 old worker JVMs stop.
~~~

In a steady-state test, Hikari metrics on a typical worker show:

~~~text
Source pool:
  active = 10, idle = 0, pending = 7, max = 10

Target pool:
  active = 3, idle = 7, pending = 0, max = 10

PostgreSQL:
  many long-running reads and a few locks
  database CPU = 45%
  output goodput trending down
~~~

*Important note:* the top topology states "each JVM `maxPoolSize = 10`" as if **one shared pool**, whereas the worker metrics below show **separate source and target pools**. Those are two distinct assumptions that must be spotted and clarified when budgeting.

**Questions:**

1. If each instance has exactly **one pool**, what is the batch connection ceiling before rollout?
2. Under that same single-pool assumption, what is the ceiling when 4 temporary workers overlap? Does it exceed the 145 budget?
3. If each worker actually has **two separate pools** of max 10, while manager/utilities keep one pool as before, how must the steady-state ceiling be recalculated?
4. With worker source `active=10, pending=7` and target `active=3, pending=0`, should you immediately enlarge the source pool?
5. Does 45% DB CPU prove the DB has 55% free capacity for extra queries?
6. Can `JdbcCursorItemReader` keep source pool `active` high across the whole Step even when no SQL is actively running?
7. Why does raising `connectionTimeout` fail to fix the root cause of contention?
8. If a worker crashes and a replacement pod opens its pool before the DB clears old sessions, what can happen?
9. After a JDBC timeout causes a step to go `FAILED`, does restarting require a stable snapshot/partition and an idempotent writer?
10. Propose two Hikari metrics, two DB queries/metrics, and one business measurement to decide proper concurrency.
11. If `idle in transaction` spikes, which code patterns should you inspect first?
12. If workers switch from cursor to paging, what will you measure to prove the change is better?

### Suggested Answers

- **(1)** `2*10 + 10*10 + 1*8 = 128` connections ceiling.
- **(2)** `128 + 4*10 = 168`, exceeding the batch budget of `145` by **23**, even though it is under `max_connections=180`. Dedicated batch budgets still apply.
- **(3)** `2*10 + 10*(10+10) + 1*8 = 228`, exceeding the budget by **83** even before rollout. Never treat one `DataSource`'s pool max as a whole-JVM ceiling.
- **(4)** Insufficient evidence; inspect connection usage duration, cursor lifecycles, slow SQL, locks, and DB quotas—you may need to reduce concurrency or change readers instead of raising max.
- **(5)** No. The DB can be saturated on I/O, locks, connections, memory, or index hot spots despite modest CPU.
- **(6)** Yes—connections held by open reader cursors stay active without continuous query CPU consumption.
- **(7)** It only makes threads wait longer without increasing how many transactions/queries the DB can finish.
- **(8)** Connection ceiling/session counts spike temporarily, risking `too many connections` or timeouts.
- **(9)** Yes. Checkpoints rely on deterministic input/reader ordering; replays when business commits and metadata live in separate transactions require idempotency.
- **(10)** Hikari: `pending` and acquisition P95; DB: `pg_stat_activity` transaction age and `pg_blocking_pids`/lock waits; business: unique committed items/s and reconciliation.
- **(11)** Transactions spanning HTTP calls, unclosed raw connections, blocking operations while holding JDBC resources, or exception handlers missing rollbacks.
- **(12)** Measure peak/steady active+pending, acquisition duration, source query P95, DB read I/O, CPU, heap, goodput, correctness/restarts, and connection usage across worker counts.

## 25. Pre-Production Checklist

- [ ] Identified the names and roles of **all** JDBC pools: source, target, `JobRepository`, manager, worker, and utility.
- [ ] Computed connection ceilings via **instances × pools × `maxPoolSize`**, including rollout surges and failover.
- [ ] Reserved quotas/headroom for other apps, admins, monitoring, and DB limits; never treat `max_connections` as a performance target.
- [ ] Understood `active`, `idle`, `total`, `pending`, `max`, timeouts, acquisition/usage duration, and gauge limitations.
- [ ] Verified exact HikariCP/Micrometer metric names on secured endpoints.
- [ ] Dashboards break down by **pool and instance**, linked with `pg_stat_activity`, lock waits, DB I/O, `JobRepository`, and business goodput.
- [ ] Tested reader type, connection lifetimes, cursor/`fetchSize`, and `ItemStream` closing.
- [ ] Never assumed one worker uses exactly one connection; measured peak checkouts across concurrency levels.
- [ ] Verified thread safety for multi-threaded steps, and stable `@StepScope`/partition contexts for partitioning.
- [ ] Clearly understood wiring among writer transaction manager, JDBC `DataSource`, and metadata repository.
- [ ] With multiple `DataSource`s, writer idempotency covers the failure window between business commit and repository checkpoint.
- [ ] Configured `connectionTimeout`, `validationTimeout`, `maxLifetime`, `keepaliveTime`, and `minimumIdle` to match infrastructure.
- [ ] Distinguished leak warnings from valid long-lived connections.
- [ ] Eliminated raw JDBC leaks, transactions spanning HTTP calls, and capacity-exceeding nested checkouts.
- [ ] Benchmarked multiple worker counts, chunk sizes, cursor vs. paging, long soaks, and degraded DB/lock conditions.
- [ ] Enforced bounded concurrency and retry backoff—never unbounded autoscaling while DB is saturated.
- [ ] Tested worker crashes, manager restarts, rolling deploys, and double-side-effect prevention.
- [ ] Kept metric cardinality low and restricted access to DB queries/Actuator endpoints.
- [ ] Runbooks explicitly separate **pool starvation vs. DB saturation vs. connection leaks**.
- [ ] Reconciled business outcomes; `COMPLETED` and throughput charts never substitute for correctness.

## References

- [Spring Batch Reference – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel steps, and partitioning.
- [Spring Batch Reference – Domain Language](https://docs.spring.io/spring-batch/reference/domain.html): `JobExecution`, `StepExecution`, `ExecutionContext`, and restart state.
- [Spring Batch Reference – Chunk-Oriented Processing](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html): chunk transactions and commits.
- [Spring Batch Reference – JDBC Cursor Item Reader](https://docs.spring.io/spring-batch/reference/readers-and-writers/database.html): cursor vs. paging, driver hints, and reader lifecycle.
- [Spring Batch Reference – ItemStream](https://docs.spring.io/spring-batch/reference/readers-and-writers/item-stream.html): `open/update/close` and checkpoints.
- [Spring Batch Reference – Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/monitoring-and-metrics.html): Batch observability.
- [Spring Batch 5.2 Reference](https://docs.spring.io/spring-batch/reference/5.2/index.html): 5.x builder APIs and configuration.
- [HikariCP README](https://github.com/brettwooldridge/HikariCP): pool settings, lifecycle, timeouts, and sizing.
- [Spring Boot – Data Access](https://docs.spring.io/spring-boot/reference/data/sql.html): JDBC `DataSource`, HikariCP, and connection configuration.
- [Spring Boot – Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer, JDBC pool metrics, and endpoints.
- [Micrometer Reference](https://docs.micrometer.io/micrometer/reference/concepts.html): counters, timers, gauges, and tags.
- [Prometheus Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, and `histogram_quantile`.
- [PostgreSQL – Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html): `pg_stat_activity`, waits, and database statistics.
- [PostgreSQL – Resource Consumption](https://www.postgresql.org/docs/current/runtime-config-resource.html): `max_connections` and reservations.
- [PostgreSQL – Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): lock waits, deadlocks, and blockers.
- [Spring Framework – Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): transaction boundaries, resource management, and propagation.

## Key Takeaway

**Database connection usage must be measured on both the application and database sides, across the entire cluster rather than a single pool on a single pod.** When scaling Spring Batch, correlate Hikari **active/idle/pending/max/timeouts**, PostgreSQL **session/transaction/lock states**, and **business goodput**. Worker counts, multiple pools, long-lived cursor readers, chunk transactions, `JobRepository`, and rolling deploys all draw from the same budget. **Adding JDBC connections does not add DB capacity**; when locks, I/O, transaction lifetime, or leaks are the bottleneck, larger pools make systems less stable. Keep snapshots/partitions/checkpoints consistent for restarts, keep writers idempotent and concurrency bounded, size pools from benchmarks + headroom, and verify end-to-end outputs. **Successful scaling means sustainable throughput with controlled connection usage and accurate business data.**
