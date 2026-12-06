# Assessing Capacity Limits and Resource Headroom

A database can feel blazing fast under a handful of requests, then suddenly suffer spiking latency, timeouts, or lock waits once traffic crosses a threshold. That tipping point is often spotted too late: CPU is already pinned, the connection pool has zero idle slots, WAL grows rapidly, or replica reads lag behind. Watching **average CPU** or configured connection counts alone never tells you how much additional load a system can safely absorb.

**Capacity limit** is the amount of work a system can sustain **under defined quality guarantees**—such as p95 latency below 150 ms, error rate below 0.1%, replica lag under 2 seconds, and zero unbounded backlog growth. **Resource headroom** is the spare capacity remaining above actual or projected demand, reserved for growth, traffic swings, background tasks, maintenance, and failures.

This lesson belongs to the **Performance** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module spans durable storage, data models, schemas, queries, indexes, transactions, isolation, and concurrency control; learners design Java persistence boundaries, handle connection failures, schema evolution, security, backups, and performance optimization. Here the goal is learning to **budget resources and measure sustainable capacity**, not merely chasing a single peak requests/second benchmark.

Examples draw on PostgreSQL, JDBC, and HikariCP/Spring; real scaling conclusions must be measured on your target DB version, configuration, hardware, dataset, and query skew. Reserve percentages in this lesson are **illustrative examples**, not mandatory universal thresholds.

## 1. Distinguishing Load, Throughput, Capacity, and Headroom

| Concept | Meaning | Example |
|---|---|---|
| **Offered load** | Work submitted to the system, including requests later rejected | 800 requests/s arriving at API |
| **Completed throughput** | Work finished within a time interval | 760 successful requests/s |
| **Concurrency** | Work items currently executing or waiting at an instant | 30 transactions holding connections, 20 waiting on pool |
| **Latency** | How long a request waits for its result; inspect percentiles | End-to-end p95 = 140 ms |
| **Sustainable capacity** | Load keeping SLOs and resources stable over a long enough test | 900 requests/s on a fixed query mix |
| **Headroom** | Margin between SLO-compliant capacity and demand served | Capacity 900, demand 630 → 270 requests/s spare (30% of capacity) |
| **Saturation** | Demand exceeds a resource's serving rate or queues grow steadily | Pool has zero idle connections; wait times climb |

**Capacity is never workload-independent.** A database serving 5,000 primary-key reads/second cannot automatically handle 5,000 multi-row write transactions, 5,000 large `JOIN` queries, or 5,000 requests making external calls. Document **work units, read/write ratios, record sizes, hot keys, concurrency, transaction duration, and SLOs** alongside every capacity figure.

Never call a **10-second throughput burst** sustainable capacity if heap climbs, disk queues stack up, replica lag widens, or timeouts rise afterward. Systems can answer many requests briefly by deferring work into queues; that is not proof of sustained load tolerance.

### 1.1. Capacity Is Bounded by the First Bottlenecked Resource

A persistence request traverses multiple layers:

```mermaid
flowchart LR
    A[API requests] --> B[Java threads / work queue]
    B --> C[Connection pool]
    C --> D[DB sessions / transactions]
    D --> E[CPU + query execution]
    D --> F[Buffer cache + RAM]
    D --> G[Storage IOPS / throughput]
    D --> H[WAL + commit / fsync]
    D --> I[Locks + contention]
    H --> J[Replication / backup]
```

Adding CPU cannot fix random I/O or row-lock bottlenecks; enlarging a connection pool cannot fix an unindexed query; adding read replicas does not scale single-primary writes. **End-to-end path capacity is limited by whichever resource or stage falls behind load first.**

## 2. Mapping Resources Across the Persistence Layer

| Resource / component | Metrics to watch | Near-limit symptoms | Common misconceptions |
|---|---|---|---|
| DB CPU | CPU utilization, run queues, per-query CPU time | Sustained high CPU, rising latency, flattening throughput | Low CPU does not mean idle if waiting on I/O or locks |
| RAM & buffer cache | RSS, cache hits, memory grants/temp usage, swap | Memory pressure, swap, temp spills, OOM | High cache hits do not rule out slow queries or writes |
| Storage | IOPS, read/write latency, throughput, queue depth, disk util | High I/O waits, slow checkpoints/commits, growing queues | Brochure burst IOPS rarely match sustained capacity |
| WAL / transaction log | WAL bytes/s, fsync latency, backlog, archive lag | Slow commits, slots pinning WAL, filling volumes | Current free disk does not guarantee surviving prolonged failures |
| Java connection pool | Active/idle/pending, acquire time, hold time | Requests waiting on pool, connection timeouts | Raising `maximumPoolSize` adds zero DB CPU or IOPS |
| DB connections | Session counts, active vs. idle-in-transaction | Too many backends, memory/context-switch overhead, hung transactions | Connection count is not executing query count |
| Locks / MVCC | Lock waits, deadlocks, transaction age, vacuum lag | Write contention, lock queues, table bloat | Low CPU while blocked on locks is not spare headroom |
| Replication | Lag bytes/time, replay position, apply rate, failover readiness | Replicas serving stale reads, WAL retention, risky failovers | A healthy replica does not guarantee zero lag |
| Network | RTT, bandwidth, retransmits, round trips | Tiny queries showing high latency, network timeouts | Excessive round trips can dwarf SQL execution time |
| Background tasks | Autovacuum, backups, PITR archiving, index builds, migrations | Scheduled load bumps, latency spikes | Benchmarks skipping maintenance look overly rosy |

Optimization often **shifts** the bottleneck. Adding an index cuts read I/O yet increases write cost and WAL; enlarging a pool adds concurrency yet increases lock contention; partitioning aids retention yet does not double single-node I/O. Re-measure the entire path after every change.

## 3. Define SLOs and Load Scenarios Before Measuring

Capacity numbers mean nothing without explicit success criteria. An illustrative SLO for an order API might look like:

```text
Work unit: 1 POST /orders request = 1 order creation business action
Workload mix: 70% reads by ID, 20% inventory updates, 10% small reports
Steady state: stepped load held long enough to stabilize
Interactive transaction SLO: p95 < 150 ms, p99 < 400 ms
Error rate: < 0.1% (specify whether business 4xx counts)
Replication lag for eventual reads: p95 lag < 2 s
Durability: zero loss of acknowledged commits per DB policy
Auxiliary bounds: pool waits and queues do not grow unbounded
```

**Numbers are illustrative only.** Banking, analytics, search, and batch ingestion carry vastly different requirements. Every measurement must publish its exact environment: vCPUs, RAM, disk tier, network, DB version, table/index sizes, warm/cold cache states, isolation level, pool sizes, connection caps, request mix, and client counts.

### 3.1. Average Load Is Not Design Load

Distinguish:

- **Average load:** hourly/daily averages useful for cost modeling yet hiding peaks.
- **Peak sustained load:** sustained peak across critical windows like 15 minutes or 1 hour, governing sustainable capacity requirements.
- **Burst load:** brief spikes from promotions, crons, retry storms, or cache misses, requiring queues/admission control and separate surge budgets.
- **Growth forecast:** 3–12 month demand projections with uncertainty bands.
- **Degraded mode:** demand served when a node, replica, availability zone, or storage tier degrades or fails.

When extrapolating from history, compute **peaks per workload class** rather than lumping every request together. An off-peak backfill can burn more I/O and WAL than heavy GET traffic; maintenance windows must budget background resource usage alongside normal traffic.

## 4. Headroom Formulas and a Capacity Calculation Example

Given a defined workload, let (C_{\mathrm{SLO}}) be **maximum measured throughput sustaining SLOs under test**, and (D) be required demand. Absolute throughput headroom is:

\[
H_{\mathrm{abs}} = C_{\mathrm{SLO}} - D
\]

Headroom ratio relative to capacity:

\[
H_{\mathrm{ratio}} = \frac{C_{\mathrm{SLO}}-D}{C_{\mathrm{SLO}}}
                  = 1 - \frac{D}{C_{\mathrm{SLO}}}
\]

Suppose a system sustains SLOs at **1,000 transactions/second** across a representative long test, with a planned peak of **650 transactions/second**:

```text
Sustainable capacity at SLO: 1,000 transactions/s
Planned peak demand:           650 transactions/s
Absolute headroom:             350 transactions/s
Headroom ratio:                35% of measured capacity
Capacity utilization:          65%
```

Here **35% does not mean 35% idle CPU**. Capacity is expressed in transactions/second, whereas CPU, disk, or locks saturate at varying load levels. Never convert throughput headroom percentages blindly into headroom for individual hardware resources.

To preserve a minimum headroom fraction `h` of capacity, design demand must satisfy:

\[
D_{\mathrm{design}} \le (1-h)\,C_{\mathrm{SLO}}
\]

With a **hypothetical internal rule** `h = 0.2`, a 1,000-tps system should serve at most 800 transactions/second on that same mix. 20% is not a universal industry mandate; volatile workloads or strict failover guarantees demand larger buffers, whereas some systems allow graceful degradation.

### 4.1. Calculate Headroom Separately per Resource

A DB sitting at 65% transaction capacity might have only **10 GiB free on its WAL volume**, filling at 2 GiB/hour during a replica outage—leaving roughly 5 hours before disk exhaustion regardless of spare CPU. Track separately:

- **CPU margin:** current CPU vs. empirically measured limit still meeting p95/p99 SLOs.
- **I/O margin:** IOPS, throughput, read/write latency, and queue depth vs. volume limits on matching workloads.
- **Connection margin:** connections genuinely needed under normal load and post-failover vs. DB and pool caps.
- **Disk/WAL time-to-full:** usable free space divided by **worst-case net growth rate** (in matching units).
- **Lock/contention margin:** as concurrent writers grow, contention can spike non-linearly despite ample CPU and RAM.

The most actionable headroom is **what remains on the first-limiting resource**, verified via testing—never blindly taking the minimum of unrelated percentages without interpretation.

## 5. Using Little's Law to Estimate Active Connections

In steady state, Little's Law states:

\[
L = \lambda W
\]

Where `λ` is completed **DB transactions per second**, `W` is **average connection hold time per transaction** (seconds), and `L` is **average borrowed connections serving those transactions**. This links time-averaged quantities—it is **not a pool-sizing formula driven directly by p95**.

Suppose an API completes **250 transactions/s** with an average connection hold time of **40 ms = 0.040 s**:

\[
L = 250\times 0.040=10\ \text{connections}
\]

On average, 10 connections are held by these transactions. That does not mean a 10-connection pool suffices at every instant: bursts, longer-than-average transactions, scheduler jitter, slow queries, and lock waits push instantaneous demand well above 10. Measure **hold-time distributions, acquire waits, and pending queues** under live load.

If one service runs 8 instances with a 20-connection pool each, that single service **can** open up to 160 DB connections. Add 4 other services, workers, dashboards, and migrations, and the budget must be managed on the **DB server**, never per pool in isolation.

```text
DB connection budget
  = service A: 8 instances x 20 = 160
  + service B: 4 instances x 10 =  40
  + background jobs / admin       =  20
  + database-reserved capacity    =  remainder
```

Never raise `maximumPoolSize` across services past `max_connections`. PostgreSQL reserves slots for administration and needs memory/process capacity per backend; extra connections rarely boost throughput. Remember that **autoscaling service instances scales the total connection budget**, even if cluster RPS hasn't risen proportionally.

### 5.1. Why Shortening Transaction Duration Creates Capacity

From \(L=\lambda W\), holding λ fixed while cutting connection hold time from 40 ms to 20 ms halves average borrowed connections from 10 to 5—a major win when pools bottleneck. Cut `W` by eliminating N+1 queries, adding proper indexes, batching statements, bounding lock waits, and **keeping slow HTTP calls out of DB transactions**. If the DB is CPU- or I/O-bound, shortening connection holds without cutting total DB work merely shifts the bottleneck, so verify via measurement.

## 6. Planning for Failures: Healthy Capacity vs. Degraded Capacity

**Normal-day headroom** asks how much traffic fits when everything is healthy. **Failure headroom** asks which SLOs still hold after losing a node, running backups, failing over, or hitting degraded hardware.

Suppose three independent read replicas serve a query type, each sustaining **400 requests/s** within SLO and caught up. Theoretical combined read capacity assuming balanced routing is 1,200 requests/s. With 700 requests/s peak read demand:

```text
3 healthy replicas:     3 x 400 = 1,200 read requests/s
Peak demand:                        700 read requests/s
Normal headroom:      (1200-700)/1200 = 41.7%

Lose 1 replica:         2 x 400 =   800 read requests/s
Degraded headroom:    (800-700)/800   = 12.5%
```

Arithmetic throughput passes, yet only 12.5% margin remains during an outage before accounting for failover churn, cold caches, or imbalanced routing. If policy demands **keeping 20% headroom even after losing one replica**, design load must not exceed \(800\times 0.8=640\) requests/s. A 700 requests/s peak **fails** that resiliency target despite looking comfortable at 41.7% normal headroom.

### 6.1. N-1 Capacity Formula

Given `N` **genuinely interchangeable** nodes each sustaining capacity \(c\) on **the same workload**, assuming balanced routing and negligible failover overhead:

\[
C_{\mathrm{degraded}}=(N-1)c
\]

To retain degraded reserve \(h_{\mathrm{degraded}}\) after losing one node:

\[
D_{\mathrm{peak}}\le (1-h_{\mathrm{degraded}})\,(N-1)c
\]

This is only an **approximation**. In practice, nodes differ in specs or cache warmth, queries route by tenant/shard, replicas need WAL replay catch-up, and pools may linger on dead endpoints. Always **verify degraded capacity via controlled failover drills**, never solely by node multiplication.

### 6.2. Never Apply That Multiplication Blindly to Write Primaries

In typical single-primary PostgreSQL replication with physical read replicas, **only the primary accepts business writes**. Adding two read replicas does not triple write throughput. When the primary fails, a standby promotes, bringing brief downtime, cold/different caches, replication lag, and routing transitions. Evaluate:

- Write capacity of the **new primary** post-promotion under real load.
- RPO/RTO, WAL state, and standby catch-up readiness.
- App failover detection, pool refresh, safe retries, and split-brain prevention.
- Read capacity loss when a replica becomes primary and one fewer read replica remains.

With sharding, N-1 does not automatically apply either: if each tenant lives on one shard owner, losing a shard does not let sibling shards take over its data unless per-shard replication/failover or rebalancing exists.

### 6.3. Reserve Capacity for Maintenance and Mandatory Tasks

Beyond node outages, reserve headroom for autovacuum, backups, WAL archiving, index builds, schema migrations, and post-failover replay. Clean-slate benchmarks running zero maintenance overstate real operational limits.

During maintenance windows, either throttle traffic proactively or reserve explicit job capacity. Model **plausible worst-case combinations**: peak traffic + active backup + replica lag; you needn't assume every catastrophe hits simultaneously, nor assume faults are always independent.

## 7. Measuring Sustainable Capacity Instead of a Single Peak QPS

A structured capacity-testing cycle:

1. **Lock targets:** SLOs, request mix, dataset sizes, read/write ratio, concurrency, hot keys, and test duration.
2. **Capture baseline:** normal traffic, p50/p95/p99, errors, CPU, RAM, I/O, WAL, pools, locks, replica lag, and disk growth.
3. **Step up load:** e.g., 100 → 200 → 400 → 600 → 800 tps, holding each step long enough for queues, caches, checkpoints, and background work to stabilize.
4. **Find the knee:** locate the step where latency/errors breach SLOs, throughput plateaus, queues climb, or resources cross safe thresholds.
5. **Refine near the limit:** take finer steps around the threshold over longer runs to confirm **sustainable** \(C_{\mathrm{SLO}}\).
6. **Test bursts, soaks, and failovers:** verify short spikes, multi-hour runs, replica loss, backups, connection storms, retry storms, and cold caches.
7. **Establish headroom:** compare projected demand against healthy and degraded capacity, recording environment conditions and confidence bounds.
8. **Set alerts and re-test triggers:** whenever query mixes, schemas, indexes, instance counts, drivers, or DB tiers change, stale capacity baselines must be refreshed.

### 7.1. Avoid Coordinated Omission in Benchmarks

In **closed-loop** generators, clients wait for responses before sending the next request. When the backend slows, clients **automatically slow down**, hiding queues that build under real open arrivals—known as *coordinated omission*.

To test SLOs against fixed arrival rates, use **open-loop load generation** issuing requests on schedule independent of completion, bounded safely and counting rejections and timeouts. Separate **offered load**, **accepted load**, **completed throughput**, and queued requests. If the generator machine saturates, discard results as unreliable.

### 7.2. Test Types Serving Different Questions

| Test type | Execution | What it reveals |
|---|---|---|
| Baseline | Normal load over steady window | Healthy latency and resource reference |
| Step/ramp | Stepped increases held steady | Saturation knee and first limiting resource |
| Stress | Controlled overload past limits | Failure modes, timeouts, admission control, recovery |
| Soak/endurance | Hours near design load | Memory leaks, bloat, WAL growth, pool leaks, queue drift |
| Burst/spike | Sudden surge then drop | Burst absorption and queue drain time |
| Degraded/failover | Drop replica or switch DB primary in test | Outage capacity, RTO, lag, connection recovery |
| Maintenance overlap | Run backups/migrations/analyze under load | Real maintenance reserve needed |

Never run destructive stress tests against live production databases. When near-production testing is authorized, enforce hard caps on request rates, durations, synthetic/anonymized test data, and kill switches.

## 8. PostgreSQL Metrics for Pinpointing Resource Bottlenecks

No single SQL query returns "23% DB capacity left." Combine **database views, OS/cloud metrics, pool metrics, and app tracing**. PostgreSQL views expose internal waits yet never replace host/storage CPU, IOPS, or network telemetry.

### 8.1. Sessions, Long Transactions, and Lock Waits

```sql
SELECT state,
       wait_event_type,
       wait_event,
       count(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state, wait_event_type, wait_event
ORDER BY sessions DESC;
```

`idle in transaction` sessions pin snapshots and resources; `active` sessions with `wait_event_type = 'Lock'` are waiting on locks rather than burning SQL CPU. Account for permissions, `NULL` wait categories, and internal processes. Check long-open transactions:

```sql
SELECT pid, application_name, state,
       now() - xact_start AS transaction_age,
       wait_event_type, wait_event
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start
LIMIT 20;
```

Never automatically run `pg_terminate_backend` by age without checking whether it is a backup, migration, or valid committing workflow. Use clear timeout policies, permissions, and runbooks; killing the wrong backend triggers painful rollbacks or outages.

### 8.2. Database-Level Throughput, Deadlocks, and Cache Stats

```sql
SELECT datname,
       xact_commit,
       xact_rollback,
       deadlocks,
       blks_read,
       blks_hit,
       temp_files,
       temp_bytes,
       stats_reset
FROM pg_stat_database
WHERE datname = current_database();
```

`xact_commit`, `xact_rollback`, `blks_read`, and `blks_hit` are **cumulative counters since `stats_reset`**; compute TPS or I/O rates from **deltas between two timed samples**. Never call raw `xact_commit` TPS, nor treat cache-hit ratios alone as proof storage is healthy. Rapidly rising `temp_bytes` points to sort/hash spills; check plans and query memory.

### 8.3. Query Fingerprints and Execution Time

When `pg_stat_statements` is **installed, preloaded, and authorized**:

```sql
SELECT queryid,
       calls,
       total_exec_time,
       mean_exec_time,
       rows,
       query
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

Available columns and privileges vary by PostgreSQL/extension version. **Total execution time** flags heavy query groups, yet reflects I/O, locks, and other waits—not purely CPU. Pair with `EXPLAIN (ANALYZE, BUFFERS)` in safe environments with representative data and host stats. Remember `EXPLAIN ANALYZE` **executes the SQL**, requiring extreme care on writes or heavy queries in production.

### 8.4. Replication, WAL, and Storage Limits

On primaries with physical replication, inspect connected replicas:

```sql
SELECT application_name, state, sync_state,
       sent_lsn, write_lsn, flush_lsn, replay_lsn,
       write_lag, flush_lag, replay_lag
FROM pg_stat_replication;
```

Time-based lag metrics **depend on commit timing and write activity**, rather than measuring absolute staleness during idle periods. Compare LSNs using version-appropriate functions to track byte lag, alongside WAL retention, replication slots, and apply rates. `pg_stat_replication` alone omits backup status, archived WAL, and network health.

PostgreSQL also offers `pg_stat_wal`, `pg_stat_bgwriter`, `pg_stat_checkpointer`, and `pg_stat_io` depending on version. **Never query a view absent from your running version and mistake that error for a system fault**; confirm supported views and combine with host/cloud disk and network telemetry.

### 8.5. Computing Rates from Two Samples, Not One Raw Counter

Suppose `xact_commit` climbs from 10,000,000 to 10,018,000 over **60 seconds** with no stats reset or restart. Average commit rate is:

\[
\frac{10,018,000 - 10,000,000}{60} = 300\ \text{commits/s}
\]

This is **database transaction commit rate**, not necessarily business requests/second: one request can open multiple transactions or one transaction can batch multiple items. If stats reset between samples, discard or adjust the pair rather than reporting negative rates. Keep sensitive parameters out of shared query dashboards.

## 9. Java Connection Pools: Cluster-Wide Budgets and Backpressure

Java apps typically pool connections via HikariCP, reusing connections and capping open sessions per instance—yet pools cannot make the DB handle more connections than its capacity allows.

Illustrative Spring Boot config (**values are examples only**; tune from measurements):

```yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 16
      minimum-idle: 4
      connection-timeout: 2000
      validation-timeout: 1000
      max-lifetime: 1800000
```

In HikariCP, `connection-timeout` caps **milliseconds waiting to borrow a connection**, not total SQL transaction duration. `max-lifetime` manages physical connection recycling aligned with DB/network timeouts. `minimum-idle` and `maximum-pool-size` govern idle vs. peak capacity. Never copy numbers blindly to production without measuring latency, stability, hold times, and cluster-wide DB limits.

### 9.1. Summing Connections Under Autoscaling

Example:

| Connection source | Instances | Max pool/instance | Max potential usage |
|---|---:|---:|---:|
| API service | 10 | 16 | 160 |
| Background worker | 4 | 8 | 32 |
| Report service | 2 | 8 | 16 |
| Migrations, monitoring, admin | Reserved | — | 12 |
| **Total budgeted** | | | **220** |

If PostgreSQL has `max_connections = 220`, this layout is **unsafe**: it leaves zero margin for PostgreSQL superuser reserves, rolling deployment overlaps, or reconnect storms—and 220 active backends may already exceed DB performance limits. Reserve admin/recovery slots and **budget total connections below measured sustainable DB capacity**, not merely below a config ceiling.

Options include shrinking per-instance pool sizes, capping max autoscaled instances, introducing a pooler like PgBouncer (accounting carefully for transaction vs. session pooling impacts on prepared statements, temp tables, session settings, and advisory locks), or scaling DB capacity based on evidence.

### 9.2. A Smaller Pool Can Outperform a Larger One

If a primary efficiently executes around 24 heavy concurrent queries, letting 300 queries run simultaneously degrades CPU scheduling, lock contention, and I/O queues. Excess work **should wait in bounded queues** or fail fast in the application instead of opening more DB sessions.

When tuning pool sizes, track **completed throughput, p95/p99 latency, and timeout rates**, not just active sessions. Raising a pool from 16 to 32 helps when the pool bottlenecks an underutilized DB; if the DB is already saturated, a bigger pool slows things down. When pools stall, inspect **connection hold time** and long transactions before blaming pool size.

## 10. Concurrency Caps and Timeouts in Application Services

For heavy reporting reads, a **`Semaphore`** can cap concurrent DB reports per instance, failing fast or waiting briefly when permits run out instead of exhausting pools—providing **admission control/backpressure** at the persistence boundary.

Assume table `orders(id BIGINT, customer_id BIGINT, status TEXT)` and index:

```sql
CREATE INDEX idx_orders_customer_id_desc
ON orders (customer_id, id DESC);
```

JDBC example capping reads at 200 rows and holding no connections over external calls:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import javax.sql.DataSource;

record OrderSummary(long id, String status) {}

public final class BoundedOrderReader {
    private final DataSource dataSource;
    private final Semaphore permits = new Semaphore(8); // Per instance.

    public BoundedOrderReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<OrderSummary> recentOrders(long customerId, int limit)
            throws SQLException, InterruptedException {
        if (limit < 1 || limit > 200) {
            throw new IllegalArgumentException("limit must be 1..200");
        }

        // 150 ms is illustrative; derive from end-to-end deadline budgets.
        if (!permits.tryAcquire(150, TimeUnit.MILLISECONDS)) {
            throw new RejectedExecutionException("Database read capacity reached");
        }

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement("""
                     SELECT id, status
                     FROM orders
                     WHERE customer_id = ?
                     ORDER BY id DESC
                     LIMIT ?
                     """)) {
            statement.setLong(1, customerId);
            statement.setInt(2, limit);
            statement.setQueryTimeout(3); // Seconds; JDBC driver dependent.

            try (ResultSet rows = statement.executeQuery()) {
                List<OrderSummary> answer = new ArrayList<>(limit);
                while (rows.next()) {
                    answer.add(new OrderSummary(
                            rows.getLong("id"), rows.getString("status")));
                }
                return answer;
            }
        } finally {
            permits.release();
        }
    }
}
```

`finally` guarantees permit release; `try-with-resources` closes connection, statement, and result set even on query errors. Map `RejectedExecutionException` to proper overload responses (`503` or `429`), never silently returning empty order lists.

**Code limitations:** the 8-permit semaphore is **per JVM**, so 10 instances allow up to 80 concurrent reads. It is not a cluster-wide cap; coordinate globally or size instances/pools together if needed. `setQueryTimeout(3)` excludes semaphore and pool acquisition waits; meeting a 150 ms SLO requires tighter end-to-end deadline budgets. Always authorize `customerId` access separately; the SQL query does not verify caller permissions.

### 10.1. Keep Transactions Short to Preserve Headroom

A **DB read → slow HTTP call → DB write** flow wrapped in `@Transactional` holds connections far too long. At 100 req/s, holding connections 1 second consumes ~100 connections on average; cutting DB work to 50 ms needs ~5 connections under Little's Law assumptions. Still, splitting transactions requires consistent design: intermediate states, outboxes, idempotency, and reconciliation when DB steps coordinate with external services.

Shortening transaction duration creates capacity, **not an excuse to drop multi-step invariants**. Never split critical writes into independent autocommits solely to shave connection hold times without safe data-preservation designs.

## 11. Storage Headroom: Disk, WAL, Backups, and Growth Rate

Storage capacity needs two metrics: **free space** and **data/log growth rate**. A spacious volume can fill fast when a lagging replication slot pins WAL or an import spikes. A nearly full static volume also needs planning, though with different urgency and response windows.

Simple time-to-full estimate:

\[
T_{\mathrm{full}} \approx
\frac{\text{usable free bytes}}{\text{net growth bytes/second}}
\]

Suppose a volume has **120 GiB free** while WAL grows **8 GiB/hour** during a replica stall. Using all 120 GiB gives 15 hours theoretically, yet keeping a **30% safety reserve** leaves 84 GiB usable—roughly **10.5 hours** until hitting the safety threshold. Treat this as a rough guide; growth rates fluctuate alongside data files, temp files, backups, and logs.

Never manually delete files inside `pg_wal` to free space: it breaks recovery and replication. When WAL retention threatens disk space, locate the cause (stuck replication slots, failing archiving, lagging standbys, retention settings), remediate safely per DB docs, and verify RPO/RTO. Throttle/halt heavy writes or expand storage per runbook if growth outpaces remediation.

### 11.1. Three Distinct Storage Reserves

- **Data and index storage:** grows with records, retention, bloat, new indexes, and partitions—spiking during backfills or bulk `UPDATE`s.
- **WAL/redo and temp files:** driven by write rate, checkpoints, replication lag, sorting/hashing queries, and schema migrations.
- **Backups/PITR:** separate space and bandwidth to run backups, retain WAL archives, and **test restores**; never treat a live replica as a substitute for backups against accidental deletes.

Plan for **burst disk usage**: concurrent index builds allocate new index copies, table-rewriting migrations duplicate space, replication slots pin WAL, test restores need volumes, and backups read heavily under live traffic. Never size disks purely from current main-table byte counts.

### 11.2. Autovacuum, Bloat, and Long Read Transactions

Under PostgreSQL MVCC, updates/deletes leave dead tuples reclaimed by VACUUM once no active snapshot needs them. Long-running exports or `idle in transaction` sessions block cleanup, fueling bloat and rising I/O. Benchmarks ignoring long read transactions may look healthy for one hour yet degrade severely over days.

Never disable autovacuum to inflate benchmark scores. It is vital for table health and preventing transaction ID wraparound. Capacity tests should include **representative maintenance cycles** while monitoring vacuum progress, dead tuples, and long-lived transactions.

## 12. Forecasting Demand and Deciding When to Expand Capacity

A minimal growth model assuming current peak demand (D_0) compounds at rate (g) over (n) periods:

\[
D_n = D_0(1+g)^n
\]

If current peak demand is **650 transactions/s** growing **8% monthly**, after 6 months:

\[
D_6 = 650(1.08)^6\approx 1,031.5\ \text{transactions/s}
\]

Against a measured sustainable capacity of 1,000 transactions/s, capacity **falls short** by month 6—before even reserving mandatory headroom. Requiring a 20% reserve caps design load at 800 transactions/s, meaning trigger thresholds arrive even sooner.

In reality, growth varies, read/write ratios shift, whale customers create hotspots, and marketing events spike above trend lines. Model **low/base/high** scenarios, track forecast error, and define concrete **action triggers** (adding hardware, tuning SQL, partitioning, adjusting pools) with sufficient lead time for safe rollout—never just a pretty trend chart.

### 12.1. Alert Thresholds That Drive Timely Action

If policy requires keeping at least 20% reserve even after losing one replica, alert on **degraded capacity utilization**, p95 latency, pool pending, disk time-to-full, and replication lag. Never apply a blanket "80% CPU" rule without knowing where bottlenecks sit. Require sustained breach windows so 2-second spikes don't page needlessly.

For example, with degraded capacity `C_degraded = 800 requests/s` and reserve `h = 0.2`, the design cap is **640 requests/s**. If near-term peak forecasts approach 640, **act early**: tune reads, add interchangeable replicas, scale nodes, or shape demand—never wait until an outage hits 800.

## 13. Fix the Real Bottleneck Before Buying More Hardware

Match fixes to measured limits:

| Dominant bottleneck | First action | When scaling infrastructure helps |
|---|---|---|
| High DB CPU | Inspect plans, indexes, N+1, projections, repeated queries, batching | Valid code/queries still exhaust CPU capacity |
| Random I/O or wide scans | Selective indexes, stats, query rewrites, slim rows, partition pruning | Higher storage IOPS/throughput and cache RAM fit workload |
| Lock waits / deadlocks | Shorten transactions, canonical lock order, conditional updates, backoff retries | Adding CPU/nodes won't fix one hot lock; redesign contention |
| Slow pool acquires | Check hold times, query latency, leaks, async tasks pinning connections | Controlled pool tuning only if DB has concurrency headroom |
| Long read transactions | Keyset paging, lifecycle-bounded streaming, async exports | Dedicated read replicas/workers when freshness permits |
| WAL/disk filling on lag | Restore replication/archiving, smooth write bursts, check retention/backups | Expand storage for valid growth within maintenance plans |
| Heavy read QPS, light writes | Cached projections with invalidation, query tuning, read replicas | Extra replicas scale reads within lag SLOs |
| Write QPS exceeds primary | Cut round trips, batch writes, ease hotspots, prune indexes | Vertical scaling or sharding where boundaries/routing fit |

### 13.1. Indexes Aren't Free and Partitioning Doesn't Multiply Hardware

Adding an index speeds `SELECT`s while slowing `INSERT/UPDATE/DELETE` and inflating WAL, backups, vacuum, and disk. Measure using **`EXPLAIN` and mixed read/write stats** on the true workload mix—a read-only benchmark flatters extra indexes that degrade a 40%-write system.

Partitioning aids pruning and retention, yet keeping all partitions on one server **does not increase total server CPU or I/O**. Sharding spreads writes across primaries while complicating routing, uniqueness, and multi-shard transactions—creating new operational overhead to budget. Replication scales reads and HA without raising a single primary's write ceiling.

### 13.2. Protect Backends via Bounded Admission Control

When requests arrive faster than backends sustain, **unbounded queues** merely move the crash into memory and timeouts. Implement:

1. Bounded concurrent work at APIs/workers, bounded queues, max queue wait times, and capped borrowed connections.
2. Layered timeouts (pool acquisition, query, HTTP, transaction) nested inside overall request deadlines.
3. Safe retries only on retryable operations/errors with jittered backoff, max attempts, and retry budgets.
4. Circuit breakers / admission control failing fast when dependencies saturate instead of piling onto clogged queues.
5. Business-appropriate **graceful degradation**: pausing heavy reports, relaxing dashboard freshness, shifting exports async—never dropping balance checks or safety constraints.

Never return `200 OK` with empty results to mask overload. Return explicit error codes, `Retry-After` where fitting, operation IDs to reconcile ambiguous writes, and metrics separating rejected vs. completed requests.

## 14. End-to-End Case Study: Order API Peak Hour

Consider a Java/Spring app with 10 API instances, one PostgreSQL primary, three read replicas, and outbox event workers. Normal-hour telemetry shows:

| Metric | Illustrative value |
|---|---:|
| Projected order write peak | 650 transactions/s |
| Primary capacity at SLO from soak tests | 1,000 transactions/s |
| Average connection hold time at peak | 40 ms |
| Average connections for 650 tps via Little's Law | 26 connections across workload |
| API pools | 10 instances × 16 = max 160 connections |
| Per-replica read capacity at SLO | 400 read requests/s |
| Peak reads across replicas | 700 read requests/s |
| Free space on WAL volume in hypothetical incident | 120 GiB |
| Net WAL growth when one replica/slot pins logs | 8 GiB/hour |

Assessment:

**Step 1 — Check primary write headroom.** `H = (1000 - 650) / 1000 = 35%`. This clears a 20% healthy-state target, yet primary failover must still be tested since read replicas do not scale total write capacity. Little's Law (`650 × 0.040 = 26`) reflects **mean concurrency**, proving neither that 26 pool slots survive bursts nor that all 160 slots are helpful.

**Step 2 — Check degraded read reserve.** Three replicas × 400 = 1,200 req/s healthy. Losing one leaves 800 req/s; against 700 req/s demand, **degraded headroom is only 12.5%**, below a 20% resiliency goal. Factor in cold caches or failover delays and the risk sharpens. Add replicas only after verifying routing, lag, and failover behavior.

**Step 3 — Audit the connection budget.** Ten API pools can claim 160 connections alongside workers, migrations, admin, and overlapping rollout pods. Verify DB connection caps, pool waits, and required throughput—never bump pools to 32/instance if p99 stems from lock contention.

**Step 4 — Check disk headroom and response time.** 120 GiB free at 8 GiB/hour yields ~15 hours to absolute exhaustion, or **~10.5 hours** to a 30% free-space threshold. Alert early, check WAL archiving/slots, verify restore/failover plans, and never delete WAL manually.

**Step 5 — Make conditional decisions.** If read SLOs must hold with **20% headroom even after losing a replica**, the current topology falls short. If non-critical reports can degrade during incidents, gate heavy reports via admission control and track core endpoints separately. Write improvements focus on cutting transaction hold time, tuning queries, and watching WAL; read improvements evaluate extra replicas or caching after testing read-your-writes and lag. Re-measure every change under the full mix.

### 14.1. Runbook When Hitting Capacity Limits

```text
Signal: pool pending rises + p95 breaches SLO
  |
  +--> High DB CPU?      -> check top queries/plans and offered load
  +--> High lock waits?  -> find transaction/row hotspots and blockers
  +--> Slow storage?     -> check I/O latency, checkpoints, WAL, replica lag
  +--> Slow consumers?   -> check hold times / HTTP inside DB scope
  |
  +--> Shed load safely: throttle exports / queues / retry budgets
  +--> Protect data: never drop constraints or blindly retry unknown commits
  +--> Log incident markers, DB/pool metrics, and mitigations
  `--> On recovery: verify backlog drain and real remaining headroom
```

The runbook's priority is **preserving correctness and recoverability** while shedding load. Never disable locks, `fsync`, constraints, or backups merely to lower latency numbers—that trades a performance incident for data corruption.

## 15. Common Misconceptions in Capacity Planning

- **"50% CPU means 50% spare capacity."** False when I/O, locks, network, WAL, or one saturated core bottlenecks; p95 can suffer despite low average CPU.
- **"Raising `max_connections` increases throughput."** Not automatically: excessive backends bloat memory, context switches, and contention.
- **"Low active pool connections mean plenty of spare capacity."** False if upstream rejects traffic, threads stall elsewhere, DB locks block work, or you're inspecting only one instance.
- **"Just measure peak requests/second."** Misleading if throughput relied on growing queues, rising timeouts, widening replica lag, or backlogged memory/disk.
- **"Read replicas scale writes."** False on single-primary architectures; replicas serve reads and HA per configuration.
- **"Partitioning spreads load across multiple servers automatically."** False when all partitions reside on one node.
- **"Having one healthy replica guarantees N-1 capacity."** Insufficient if replicas lag, need promotion, start with cold caches, or leave capacity below demand.
- **"Backups use little CPU off-peak, so no reserve is needed."** False if backups, index builds, or WAL archiving overlap peaks or share storage bandwidth.
- **"`maxPoolSize = 16` means 16 total DB connections."** False: across 10 instances that's 160, before workers and autoscaling.
- **"120 GiB free means we don't need disk monitoring yet."** False when WAL spikes from lag or heavy jobs; monitor **time-to-full**.
- **"100 ms p95 guarantees every request finishes under 100 ms."** False: 5% can run slower; track p99, timeouts, and business limits.
- **"Infinite retries help use spare capacity."** False: during backend saturation, retries amplify load and prolong outages.

## 16. Pre-Production Capacity and Headroom Checklist

1. **Is the workload defined?** Read/write splits, tps, query mixes, row widths, hot keys, cache hit rates, and batch volumes?
2. **Which SLOs define capacity?** Matching p95/p99, error rates, replica freshness, and durability guarantees?
3. **Is measured capacity sustainable?** Tested long enough with checkpoints/vacuum/backups, bounded queues, and no coordinated omission?
4. **Which resource hits its limit first?** CPU, I/O, memory, WAL, pools, DB sessions, lock waits, disk, or network backed by metrics?
5. **What are healthy and degraded headroom?** Evaluated on degraded N-1 capacity, not solely full healthy totals?
6. **Is N-1 genuinely viable?** Replicas/shards carry matching data, warm caches, proper read/write routing, and tested failover?
7. **Does the connection budget sum every instance?** APIs, workers, rolling deployment overlaps, migrations, admin, read/write pools, and autoscaling?
8. **Are timeouts and backpressure aligned?** Bounded queues, request deadlines, acquire/query timeouts, retry budgets, and graceful degradation?
9. **Is storage time-to-full alerted?** Tracking WAL retention, archiving, temp files, index builds, autovacuum, bloat, and restore drills?
10. **Is growth forecasted?** Base/high scenarios and concrete action triggers ahead of headroom exhaustion?
11. **Do optimizations preserve invariants?** Indexes, caches, replicas, partitions/shards, and shorter transactions preserve freshness, uniqueness, and single-writer rules?
12. **Have outage playbooks been rehearsed?** Failover runbooks, load shedding, unknown-commit reconciliation, and backlog drain times tested?

**Conclusion:** Persistence capacity limits never boil down to a single CPU percentage, connection count, or marketing QPS number. Capacity is **the mixed workload a complete system sustains within explicit SLO, data-safety, and operational bounds**. Headroom must be evaluated across healthy operations, node failures, maintenance windows, and traffic bursts. With PostgreSQL and Java, the reliable discipline is **measuring real workloads, isolating bottlenecks, bounding concurrency and transaction duration, budgeting headroom per failure scenario, rehearsing failovers, and re-measuring after every change**.
