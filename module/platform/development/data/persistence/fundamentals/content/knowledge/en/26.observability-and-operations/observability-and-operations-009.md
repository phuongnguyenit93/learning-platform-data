# Writing Runbooks for Connection Exhaustion, Disk Full, and Data Drift

## 1. Why Runbooks Matter Beyond Raw Alerts

A Java application may be running normally when errors suddenly cascade: requests time out waiting for PostgreSQL connections, the database fails to write WAL due to no disk space, or customers see order totals mismatching line items. All three are **persistence incidents**, yet their root causes and safe mitigations differ sharply.

If an operator reacts to a generic "database error" by blindly enlarging connection pools, deleting files to reclaim disk, or patching rows on instinct, they can worsen the outage:

- Enlarging pools when PostgreSQL is already out of connections increases DB process overhead and contention.
- Deleting files in `pg_wal` to free space can render the database unrecoverable.
- Running bulk `UPDATE` fixes before identifying the authoritative data source can erase evidence or overwrite valid transactions.
- Unplanned restarts wipe traces, abort active transactions, and trigger cluster-wide reconnect storms.

A **runbook** is an actionable, verifiable incident guide covering detection, triage, safety containment, diagnosis, mitigation, recovery, verification, and handoff. It specifies **decision criteria**, not just a list of commands.

This lesson belongs to the **Observability and Operations** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**, connecting Java persistence boundaries, connection failures, transactions and isolation, indexes, durability/WAL, distributed data, security, backups, and performance. Examples focus on PostgreSQL, JDBC, Spring Boot, and HikariCP; exact procedures vary by DBMS, version, and operator privileges.

> **Goal:** When facing **connection exhaustion**, **disk exhaustion**, or **data drift/corruption**, you will establish trustworthy system state, choose conditional mitigations, avoid destructive shortcuts, and know what proves full recovery.

## 2. Mandatory Structure of a Persistence Runbook

Effective runbooks are written before incidents and rehearsed in authorized environments:

| Section | Question answered | Example |
| --- | --- | --- |
| **Symptoms & triggers** | Which alert or error opens the incident? | Pool pending climbing, SQLSTATE `53300`, disk critically low |
| **Scope** | Which APIs, tenants, nodes, or regions are affected? | Read replicas only vs. primary writes |
| **Initial evidence** | Which metrics, logs, and traces must be preserved first? | Pool active, `pg_stat_activity`, WAL lag |
| **Safety & authorization** | Who is authorized to run high-impact actions? | DBA/on-call approval for session kill, storage resize, data repair |
| **Branching criteria** | What evidence selects Option A vs. Option B? | Pool full while DB has free slots vs. DB out of slots |
| **Mitigation** | How to reduce impact quickly without losing data? | Shed concurrency, pause jobs, execute valid failover routing |
| **Root-cause remediation** | How to stop recurrence? | Fix connection leaks, bound queries, resolve WAL retention |
| **Verification criteria** | What proves stability returned? | Connections succeed, reads/writes accurate, backlogs draining |
| **Rollback & escalation** | What if mitigation fails? | Revert config, escalate to Incident Commander / DBA |
| **Post-incident follow-up** | Who owns follow-up actions and deadlines? | Query tuning, new alerts, recovery drills |

Never leave responders guessing "what to delete", "which service to restart", or "which store is authoritative". Read-only queries below are **diagnostic aids**; any action altering data or availability requires proper authorization and tested runbooks—never run them impulsively on production.

## 3. The First 5 Minutes: Safety First, Optimization Second

```mermaid
flowchart TD
    A["Alert or customer error report"] --> B["Confirm environment, node, scope"]
    B --> C["Record timestamp, incident ID, metrics/logs"]
    C --> D{"Primary symptom?"}
    D --> E["Connection timeout / too many clients"]
    D --> F["No space / WAL / temp / volume"]
    D --> G["Mismatched / missing / stale data"]
    E --> H["Connection runbook"]
    F --> I["Storage runbook"]
    G --> J["Data-drift runbook"]
    H --> K["Mitigate impact + protect data"]
    I --> K
    J --> K
    K --> L["Verify DB, API, postconditions"]
    L --> M["Monitor stability, postmortem"]
```

Immediately upon confirming an incident:

1. **Assign an incident ID and explicit timezone timestamps**; record application versions, recent deploys/migrations, and active primary/replicas.
2. **Identify the authoritative layer:** Are failures at the Java pool, proxy/pooler, or PostgreSQL itself? Are wrong reads coming from cache, replica, or primary?
3. **Preserve evidence:** snapshot dashboards over time, sanitized logs, error codes, query fingerprints, transaction/operation IDs, and replication/backup/WAL states. Never destroy evidence before archiving safely.
4. **Contain blast radius:** Is it one API, one tenant, all writes, or read views only? One disk volume or the entire cluster?
5. **Shed harmful load reversibly:** cap retries, pause imports/background workers, or switch UIs to read-only if approved so failing writes stop piling up.
6. **Act only on evidence:** never raise `max_connections`, delete WAL, reset clusters, or run data repairs based on rumors.

If there are signs of **data loss, physical corruption, or inconsistent writes**, prioritize preserving evidence and recovery sources before wide interventions. In urgent disk-full incidents, also remember the DB may need temporary space just to run recovery or checkpoints.

## 4. Separating the Three Incident Classes by Symptoms

| Symptom | Example signals | Preliminary diagnosis | Do not jump to conclusion |
| --- | --- | --- | --- |
| **Connection exhaustion** | Hikari borrow timeouts, SQLSTATE `53300` | Pool saturated, DB out of slots, proxy cap, network issue | Enlarging the pool will fix it |
| **Disk exhaustion** | "No space left on device", SQLSTATE `53100`, growing WAL/archive | Volume/inode/quota full, WAL retention, temp files, data growth | Deleting `pg_wal` is safe |
| **Data drift / mismatch** | Missing orders, wrong totals, cache diverges from DB | Replica lag, stale cache, uncommitted writes, migration/dual-write bug, source corruption | Simply retry `SELECT` or patch DB rows immediately |

Error codes are **contextual clues**, not complete diagnoses:

- PostgreSQL `53300` (`too_many_connections`) confirms the server rejected a connection due to slot limits at that moment.
- `53100` (`disk_full`) flags insufficient space during an operation; quota or filesystem errors may also arise.
- Class `08` SQLSTATEs denote general connection failures—they do not prove DB slots are full.
- HikariCP borrow timeouts happen whenever the pool's existing connections are all busy, even when PostgreSQL has plenty of free slots.
- `40001` (`serialization_failure`) or `40P01` (`deadlock_detected`) are not connection exhaustion errors; they call for full-transaction retry policies.

## 5. Three-Layer Observability: Java, Database, and Infrastructure

Effective persistence alerting connects **request ↔ pool ↔ DB session ↔ storage**.

| Layer | Metrics / traces to observe | Purpose |
| --- | --- | --- |
| Java API | Per-endpoint error rate, p50/p95/p99, retries, request concurrency | Identify impacted users and paths |
| HikariCP | Active, idle, total, pending, acquire time, timeout count | Separate busy pools, leaks, and DB/network faults |
| PostgreSQL sessions | `numbackends`, `pg_stat_activity`, state, wait events, transaction age | Spot long sessions, slow queries, and slot consumers |
| PostgreSQL locks | Blocked sessions, blockers, lock waits | Spot connections held behind locks |
| PostgreSQL storage | Volume space, inodes, WAL, temp usage, growth rate | Find what consumes space instead of deleting blindly |
| PostgreSQL replication | Send/write/flush/replay LSNs, slot retention, archive failures | Separate lag from WAL retention |
| Data correctness | Invariant mismatches, cache versions, outbox backlogs, batch errors | Catch wrong data and sync lag |
| Recovery | Backup/restore drills, RPO/RTO, WAL accessibility | Gauge risk before destructive fixes |

Hikari/Micrometer metric names vary by registry, version, and exporter conventions (e.g., `hikaricp.connections.active`, `hikaricp.connections.pending`, or Prometheus underscore variants). Verify exact exported names in your application rather than alerting on guessed names.

**Never use `userId`, `orderId`, or full SQL text as metric labels**—they explode cardinality and leak data. Stick to service, pool, role, normalized endpoints/query shapes, SQLSTATE classes, and zones; store specific IDs in access-controlled traces and logs.

## 6. Runbook A — Connection Exhaustion: Pool or PostgreSQL?

### A1. Identify and Classify

Java-side symptoms may include:

```text
SQLTransientConnectionException:
  HikariPool - Connection is not available,
  request timed out after ... ms.

PostgreSQL server log:
  FATAL: sorry, too many clients already
```

Both messages can appear together, or **only one**. Start by checking:

1. Borrowed, idle, and pending connection counts on **each Java instance**.
2. Whether timeouts are pool acquisition timeouts, SQL execution timeouts, or TCP connect timeouts.
3. Whether PostgreSQL still has configured slots or hit limits for that role.
4. Whether slow queries, long open transactions, leaks, or traffic bursts are present.
5. Whether errors coincide with deploys, scale-outs, migrations, or batch jobs.

### A2. Check Server Limits and Session Activity (Read-Only)

```sql
SHOW max_connections;
SHOW superuser_reserved_connections;

SELECT COUNT(*) AS all_backends,
       COUNT(*) FILTER (WHERE backend_type = 'client backend')
           AS client_backends
FROM pg_stat_activity;

SELECT application_name,
       usename,
       state,
       COUNT(*) AS sessions
FROM pg_stat_activity
WHERE backend_type = 'client backend'
GROUP BY application_name, usename, state
ORDER BY sessions DESC;
```

Applications cannot safely consume all of `max_connections`; PostgreSQL reserves slots for superusers/admin recovery and newer versions add `reserved_connections`. Internal backgrounds and proxy/provider caps also apply. **Never subtract fixed numbers blindly across versions** without reading actual server settings.

While `pg_stat_activity` lists sessions and states, visibility into other roles' queries may be restricted. Use an appropriately scoped monitoring role—never grant broad superuser just for dashboards.

### A3. Locate Long Transactions and Waiting Queries

```sql
SELECT pid,
       application_name,
       usename,
       state,
       wait_event_type,
       wait_event,
       now() - xact_start AS transaction_age,
       now() - query_start AS query_age,
       pg_blocking_pids(pid) AS blocking_pids
FROM pg_stat_activity
WHERE backend_type = 'client backend'
  AND (state = 'active' OR state LIKE 'idle in transaction%')
ORDER BY xact_start NULLS LAST, query_start NULLS LAST
LIMIT 50;
```

An `idle in transaction` session holds snapshots and possibly locks, impeding VACUUM and tying up pool connections. Conversely, `idle` alone is not a bug: Hikari keeps idle connections warm for reuse. **Never kill all `idle` sessions** while the pool works normally.

Remember `query_age` on non-active sessions reflects time since the last query started, not an actively running slow query. To find slow running SQL, filter `state = 'active'` and inspect `wait_event`, query fingerprints, CPU/I/O, and lock graphs.

### A4. Branch by Root Cause

| Evidence | Likely cause | Appropriate mitigation |
| --- | --- | --- |
| Hikari `active ≈ maximumPoolSize`, `pending > 0`; DB has free slots | Queries/transactions held too long or pool undersized for concurrency | Shed request/job concurrency, find long SQL spans, fix unclosed connections; tune pool within budget |
| Hikari `total` below max while connection creation fails; DB reports `53300` | DB out of slots or proxy cap hit | Trim pool sizes/instances, pause low-priority jobs, find rogue client spikes |
| Many `idle in transaction` sessions from one app | Code leaving transactions open or broken lifecycle | Trace request/batch paths, fix transaction scope; terminate individual sessions only with approval |
| Many active queries waiting on locks with shared blocker | Lock contention, DDL waiting on locks, long transactions | Inspect blocker, abort/roll back root blocker if safe; do not just enlarge pool |
| Connections jump after deploy/scale-out | Every new pod opens a pool; total climbs with instances | Calculate pools × instances + workers + headroom |
| Pool pending rises while DB shows no matching sessions | Network, proxy, auth, TLS, DNS, failover, DB refusing connections | Inspect logs and connectivity rather than assuming slot exhaustion |

**Evaluate the full connection budget:** 6 API instances at max 20 connections can consume **120 connections from the API alone**, before schedulers, consumers, migrations, DBAs, and monitoring. Never push total configured capacity right up against `max_connections` with zero admin headroom.

### A5. Safe Mitigation Order

Preferred sequence:

1. **Shed harmful load:** cap concurrency, pause heavy imports/reports, enforce retry budgets with jittered backoff, and avoid synchronized reconnect storms.
2. **Restore routing safely:** verify routers target the true primary post-failover, drain/recycle stale dead connections cleanly per tested procedures without restarting every pod simultaneously.
3. **Handle specific stuck transactions by PID:** confirm owner, age, query, locks, and rollback cost. Use query cancel or session termination only with approval, noting it **rolls back the transaction, aborts work, and impacts callers**.
4. **Fix code root causes:** connection leaks, DB calls in loops, HTTP calls inside transactions, oversized pools, missing timeouts, or unclosed transactions.
5. **Adjust limits only with evidence:** enlarging pools or `max_connections` is not a cure-all; account for per-backend RAM, CPU, lock contention, and total budget (and note DB restarts may be required).

**Prohibited blind actions:** never bulk-run `pg_terminate_backend` on "idle" sessions or raise `max_connections` arbitrarily. Whenever intervening on a blocking query, log PID, `application_name`, owner, expected impact, approver, and post-action verification.

### A6. Recovery Verification

- Connection borrow timeouts return to acceptable levels across a **sustained observation window**, not a single successful call.
- `pending` stabilizes, active/idle pools look healthy, and no unbounded upward trend remains.
- DB client connection counts leave admin headroom; no new `53300` errors occur.
- Test valid read/write calls with synthetic probe operation IDs, confirming clean commits and no duplicate retries.
- Query latency and lock waits normalize; paused jobs resume gradually.

## 7. Java Example: Keeping Connection Leases Short

A frequent cause of pool exhaustion is holding a connection during HTTP calls, file I/O, or queue waits. **Anti-pattern:**

```java
// BUG ILLUSTRATION: holding connection across an external call.
try (java.sql.Connection c = dataSource.getConnection()) {
    c.setAutoCommit(false);
    updateOrder(c, orderId);
    paymentClient.callRemoteProvider(orderId); // Can stall for seconds.
    c.commit();
}
```

If the remote provider slows down, the transaction holds the connection and any acquired locks, exhausting the pool under concurrent traffic. Moreover, DB `commit` is not atomic with the external side effect.

A cleaner design decouples DB transactions from external side effects via an **outbox**:

```mermaid
sequenceDiagram
    participant A as API
    participant D as Database
    participant W as Outbox worker
    participant P as External service
    A->>D: BEGIN; write order + outbox
    A->>D: COMMIT; release connection
    D-->>A: Commit result
    W->>D: Fetch committed event
    W->>P: Send with idempotency key
    P-->>W: Acknowledged
    W->>D: Mark processed / retry if needed
```

Outboxes still require retries, idempotency, and duplicate handling—they do not deliver magic exactly-once semantics across DB and network. Still, they keep request connection hold times short and make external side-effect handling explicit.

Safe JDBC resource lifecycle example:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

public final class OrderStatusRepository {
    private final DataSource dataSource;

    public OrderStatusRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public int changeStatus(UUID tenantId, UUID orderId, String nextStatus)
            throws SQLException {
        if (tenantId == null || orderId == null || nextStatus == null) {
            throw new IllegalArgumentException("Invalid command");
        }
        String sql = """
            UPDATE ops_orders
            SET status = ?, version = version + 1
            WHERE tenant_id = ? AND id = ?
            """;
        try (Connection c = dataSource.getConnection();
             PreparedStatement st = c.prepareStatement(sql)) {
            st.setString(1, nextStatus);
            st.setObject(2, tenantId);
            st.setObject(3, orderId);
            return st.executeUpdate();
        }
    }
}
```

This demonstrates **`try-with-resources`** returning the connection right after execution. Under default JDBC auto-commit, one `UPDATE` commits immediately; real multi-table or outbox use cases need explicit transaction boundaries. Never treat this snippet as a full transactional service.

## 8. HikariCP Configuration: Timeouts Are Not the Only Health Metric

Illustrative Spring Boot configuration:

```properties
spring.datasource.hikari.maximum-pool-size=12
spring.datasource.hikari.minimum-idle=4
spring.datasource.hikari.connection-timeout=3000
spring.datasource.hikari.validation-timeout=1000
spring.datasource.hikari.max-lifetime=1800000
```

Do not copy these numbers directly to production without measurement. Account for total instances, DB/proxy limits, workload, and resources. `max-lifetime` must stay shorter than network/proxy/DB idle connection drops; `connection-timeout` caps waiting **to borrow a connection from the pool**, not SQL runtime.

Timeouts to keep distinct:

| Timeout / limit | Scope | Consequence |
| --- | --- | --- |
| Pool acquisition timeout | Waiting for a `Connection` | Request failed to borrow a connection; SQL may not have run |
| Connect / socket timeout | Establishing connection / reading response | Appears on DB/network/failover issues |
| PostgreSQL `statement_timeout` | Statement execution limit | Statement canceled; transaction may require rollback |
| PostgreSQL `lock_timeout` | Lock wait limit | Prevents DDL/queries from blocking forever on locks |
| `idle_in_transaction_session_timeout` | Session idle with open transaction | Server terminates session and rolls back open transaction |
| Overall request deadline | End-to-end API budget | Must align across layers so DB doesn't keep mutating long after caller gave up |

Timeouts never replace cleanup: close resources, bound retries, and handle **unknown commit outcomes** whenever responses drop after `COMMIT`.

## 9. Runbook B — Disk Exhaustion: Separate Data, WAL, Temp, and Backups

### B1. Identify What Actually Filled

"Disk full" can mean any of several things:

- The volume hosting tables/indexes (`PGDATA` or a tablespace) is out of blocks.
- The volume hosting `pg_wal` filled from WAL spikes or retention.
- The log/temp volume filled from huge sorts or hashes.
- The WAL archive or backup destination is full or unwritable, backing up recovery queues.
- **Inodes exhausted** despite free bytes remaining.
- A managed DB service quota or storage cap was hit even if local filesystems aren't literally 100%.

Record **which device/volume/quota**, current usage, growth rate, time to full, recent jobs, and whether the DB still accepts writes.

On self-managed Linux hosts, **read-only** checks:

```bash
# Check only on authorized hosts/namespaces; paths vary by setup.
df -h
df -i

# Inspect large directories once paths and permissions are verified:
du -sh /var/lib/postgresql/* 2>/dev/null
```

On managed PostgreSQL services, use provider storage dashboards and supported tools. **Never tamper directly with files inside a managed data directory.**

### B2. Inspect Database and Table Sizes (Read-Only SQL)

```sql
SELECT current_database() AS database_name,
       pg_size_pretty(pg_database_size(current_database()))
           AS database_size;

SELECT n.nspname AS schema_name,
       c.relname AS relation_name,
       pg_size_pretty(pg_total_relation_size(c.oid)) AS total_size,
       pg_size_pretty(pg_relation_size(c.oid)) AS table_bytes
FROM pg_class AS c
JOIN pg_namespace AS n ON n.oid = c.relnamespace
WHERE c.relkind IN ('r', 'm')
  AND n.nspname NOT IN ('pg_catalog', 'information_schema')
ORDER BY pg_total_relation_size(c.oid) DESC
LIMIT 20;
```

`pg_database_size` does not cover everything on the cluster/volume; WAL and system logs may live outside that database measurement. A small database size never guarantees `pg_wal` has space. Always pair SQL sizes with volume metrics.

### B3. Inspect WAL Archiving and Replication Slots

```sql
SELECT archived_count,
       last_archived_wal,
       last_archived_time,
       failed_count,
       last_failed_wal,
       last_failed_time,
       stats_reset
FROM pg_stat_archiver;

SELECT slot_name,
       slot_type,
       active,
       restart_lsn,
       CASE WHEN restart_lsn IS NOT NULL THEN
           pg_size_pretty(
               pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn)::bigint)
       END AS approximate_retained_wal
FROM pg_replication_slots;
```

`approximate_retained_wal` is an **indicative primary LSN delta**, not an exact disk-byte attribution per slot. Shared WAL segments, checkpoints, archiving, recycling, retention limits, and policies all affect actual disk usage. Never sum "retained" bytes across all slots to estimate WAL disk footprint.

Diagnostic questions:

1. Is `archive_command` failing repeatedly? Does the target have space and write permissions?
2. Are there **inactive** replication slots with very old `restart_lsn`?
3. Are replicas lagging due to network, I/O, replay, or downtime?
4. Did a bulk import, backfill, or index build spike WAL generation?
5. Has a logical replication or CDC subscriber stopped consuming, pinning WAL?

**Never drop slots impulsively:** slots protect followers and CDC pipelines; dropping one can leave consumers **unable to catch up**, requiring full resynchronization or breaking recovery plans. Likewise, never turn off archiving just to "free WAL quickly" without accepting the RPO/PITR consequences.

### B4. Separate Temp Files, Logs, and Data Bloat

```sql
SELECT datname,
       temp_files,
       pg_size_pretty(temp_bytes) AS total_temp_bytes_since_reset,
       deadlocks,
       stats_reset
FROM pg_stat_database
WHERE datname = current_database();

SHOW temp_file_limit;
SHOW work_mem;
SHOW maintenance_work_mem;
```

`temp_bytes` accumulates since `stats_reset`; it **is not live temp-file disk usage**. Catch live spikes via host/provider storage metrics, query plans, temp-file logging (if configured), and active queries.

Do not raise `work_mem` broadly because one sort spilled—it applies **per operator across concurrent queries**, risking OOM. Note also that `VACUUM FULL` or index rebuilds require **extra** free space and heavy locks, making them poor first moves when a volume is nearly 100% full.

### B5. Mitigating When Disk Approaches Exhaustion

Order by safety, authorization, and evidence:

1. **Halt non-essential growth:** pause bulk imports, heavy temp-spilling reports, backfills, or non-critical writers if safe and backlog impact is understood.
2. **Add storage via supported infrastructure workflows:** expand volume/quota or fail over via verified topology, confirming online resize support and I/O/cost implications.
3. **Fix retention root causes:** restore WAL archiving, reconnect replicas/CDC, and let subscribers catch up—never wipe logs needed for PITR/recovery.
4. **Clean verified safe non-DB files:** e.g., orphaned temp outputs outside `PGDATA` from finished jobs after verifying ownership and permissions.
5. **Execute approved retention/archive/partition drops:** only with backups and approvals, never dropping partitions holding active required data.
6. **Monitor continuously:** free bytes, WAL growth/drain, archive successes, replica lag, transaction failures, and recovery speed.

**Absolutely never manually delete files in `pg_wal`, data directories, control files, or active tablespaces.** Doing so can render PostgreSQL unstartable or unrecoverable. In critical disk-full events, escalate to DBA/storage on-call; proper recovery depends on volume layout and WAL/checkpoint state.

### B6. Verification Once Space Is Restored

- Volume headroom suffices for **expected peak bursts**, not just a few megabytes for a few seconds.
- WAL archiving runs cleanly and backlogs have drained/stabilized; retention is back under control.
- Replicas/CDC have caught up per contract with no orphaned slots left behind.
- Test write transactions succeed; DB checkpoints/flushes cleanly and passes restart/recovery expectations.
- Confirm backup/PITR still meets targets after any archive or slot changes.
- `53100` and write errors drop; paused jobs resume in controlled stages.

## 10. Runbook C — Data Drift: Find the Authoritative Source First

"Drift" or mismatch takes many forms:

| Type | Example | Underlying nature |
| --- | --- | --- |
| **Read replica lag** | `POST` order succeeds, `GET` from replica returns 404 | Read replica has not replayed the commit yet |
| **Stale cache** | DB holds new price, Redis still serves old price | Cache invalidation/refresh missed or delayed |
| **Projection / CDC lag** | Primary tables right, search index or outbox view misses rows | Async sync pipeline is behind |
| **Uncertain commit outcome** | Connection dropped after `COMMIT`; client retried with new ID | May have created two operations for one intent |
| **Committed business bug** | Order total mismatches lines, missing FK from broken write path | Source data actually violates invariants |
| **Failed migration / backfill** | Some tenants migrated to new schema, others didn't | Code, schema, and historical data mismatch |
| **Physical corruption** | Checksum/page read error, table unreadable | Storage/backup/recovery incident, not fixed by `UPDATE` |

Never apply the same fix to every type. **Reading from primary** explains replica lag, yet fixes nothing if a total was written wrong. **Invalidating Redis** clears stale cache, yet does not restore a deleted primary row.

### C1. Ask Questions in Order

1. **What is the data contract?** Which invariant is reportedly broken: missing row, wrong total, invalid state, or stale cache?
2. **Where is the authoritative source?** Primary DB, ledger, transaction log, object store, payment provider, backup/PITR, or signed inputs?
3. **Where was the mismatched read served from?** Primary, which replica, which cache key/version, or which search index?
4. **When did drift start?** After a deploy, migration, restore/failover, routing change, or stopped consumer?
5. **Are live transactions still mutating the same data?** If so, use snapshots, locks, or versioning so you don't diagnose from mixed timestamps.
6. **What is the blast radius?** One operation ID, one tenant, one partition, all requests, or one aggregate?

Until the authoritative source is confirmed, **never run bulk repair scripts**. First halt ongoing bad writes reversibly and preserve evidence.

### C2. Checking PostgreSQL Replica Lag

On primary:

```sql
SELECT application_name,
       state,
       sync_state,
       sent_lsn,
       write_lsn,
       flush_lsn,
       replay_lsn
FROM pg_stat_replication;
```

On standby:

```sql
SELECT pg_is_in_recovery(),
       pg_last_wal_receive_lsn(),
       pg_last_wal_replay_lsn(),
       pg_last_xact_replay_timestamp();
```

Distinguish **receive/write/flush/replay**: receiving WAL does not make rows visible to `SELECT` until replayed. `pg_last_xact_replay_timestamp()` reflects the last replayed transaction and looks old whenever primary has no new writes—never assume `now() - timestamp` always equals real lag.

For **read-your-writes**, route reads to the current primary or wait for a replica watermark/LSN if supported. Raising isolation level on a lagging replica will never make stale data fresher.

### C3. Inspecting Caches, Projections, and Outbox

For a mismatched record:

- Compare **business ID + tenant + version** between primary and cache, not just one field value.
- Check DB commit time, committed outbox event, delivery time, retry count, and dead-letter queues.
- Ensure invalidation/refreshes run only from committed data; late old events must never overwrite newer entries in cache-put flows.
- Check dependent cache keys: detail views, list views, negative caches, and search views—evicting one detail key may miss derived keys.
- When using version fences, ensure cache compare-and-set is **atomic** and cannot re-accept stale entries after eviction.

**Outboxes improve crash-safe propagation**, yet async processing still has delay. Do not declare source corruption simply because a read model lags within its contractual freshness window.

## 11. Example: Checking Source Data with SQL Invariant Queries

Suppose an order system uses two tables in a **test environment**:

```sql
CREATE TABLE ops_orders (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    status TEXT NOT NULL,
    total NUMERIC(18, 2) NOT NULL CHECK (total >= 0),
    version BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE ops_order_lines (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    order_id UUID NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(18, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, order_id)
      REFERENCES ops_orders(tenant_id, id)
);
```

**Example-specific business assumption:** `ops_orders.total` equals the sum of `quantity × unit_price` across lines, with no taxes, shipping, discounts, or refunds. Production invariant checks must capture the full business formula (discounts, taxes, rounding, currencies, and refunds) before declaring mismatches.

Read-only query to find mismatched orders:

```sql
WITH line_totals AS (
    SELECT tenant_id,
           order_id,
           SUM(quantity::numeric * unit_price) AS expected_total
    FROM ops_order_lines
    GROUP BY tenant_id, order_id
)
SELECT o.tenant_id,
       o.id AS order_id,
       o.total AS stored_total,
       COALESCE(l.expected_total, 0) AS calculated_total,
       o.version
FROM ops_orders AS o
LEFT JOIN line_totals AS l
       ON l.tenant_id = o.tenant_id
      AND l.order_id = o.id
WHERE o.total IS DISTINCT FROM COALESCE(l.expected_total, 0)
ORDER BY o.tenant_id, o.id
LIMIT 100;
```

**Query scope warning:** this scans and aggregates the entire child table; in large production tables, filter by tenant, time range, or IDs and check query plans to avoid inducing a performance incident. Also, comparisons across separate statements/sources can read inconsistent snapshots—use a single transaction snapshot and clear source routing when consistency matters.

Never blindly run `UPDATE total = calculated_total` on every row returned. The **line items might be wrong**, while `total` matches the confirmed payment ledger. Repairs must follow the authoritative source and business sign-off.

### Distinguishing Logic Bugs from Constraint Violations

A table with `CHECK (total >= 0)` can still hold `total = 100` while lines sum to `120`: every row passes its local constraint, yet the **cross-row invariant** fails. Single-row constraints cannot enforce arbitrary multi-table aggregates.

Where totals must stay strictly synchronized, maintain them inside a properly synchronized transaction, use conditional updates/locks, or compute from source records. Concurrency tests and periodic reconciliation catch invariants that schemas alone cannot express.

## 12. Data Repair Workflow: Freeze Narrowly, Reconcile, Then Write

Any **repair script** needs **evidence and a reversibility/recovery plan**:

1. **Stop ongoing drift:** pause the buggy worker, migration, or release, or disable the specific broken write path without taking down healthy services unnecessarily.
2. **Snapshot evidence:** operation IDs, tenants, before-images, WAL/logs, authoritative sources, and backups; record justification and approver.
3. **Compute expected state** from the authoritative business/ledger source—never from caches or lagging replicas.
4. **Dry-run:** `SELECT` exact target IDs, row counts, current versions, and related rows; validate in a test or restored lab environment first whenever possible.
5. **Transactional repair:** scope tightly by business key, tenant, and `version`; never overwrite rows modified by a concurrent writer.
6. **Verify postconditions:** confirm totals, invariants, row counts, read paths, and derived projections after commit.
7. **Monitor and audit:** log what changed, by whom, when, why, which backup exists, and outcomes, retaining a rollback or selective recovery path.

Illustrative **syntax example**—never use placeholder parameters to alter production blindly:

```sql
-- In an isolated rehearsal environment, after values are reconciled.
BEGIN;
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '10s';

SELECT tenant_id, id, total, version
FROM ops_orders
WHERE tenant_id = :approved_tenant_id
  AND id = :approved_order_id
FOR UPDATE;

UPDATE ops_orders
SET total = :verified_total,
    version = version + 1
WHERE tenant_id = :approved_tenant_id
  AND id = :approved_order_id
  AND version = :expected_version
RETURNING tenant_id, id, total, version;

-- COMMIT only if exactly 1 row matches, values are verified,
-- and downstream consistency is confirmed.
-- Otherwise: ROLLBACK.
COMMIT;
```

`:...` placeholders denote **named parameters** from client tools, not native `psql` syntax; in JDBC `PreparedStatement`, convert them to `?` and bind safely. The `COMMIT` above is **only for verified rehearsal** and never replaces engineering and business approval in real incidents.

If `UPDATE` affects 0 rows, another writer changed `version`; never remove the version check just to "make the script succeed". If the connection drops on `COMMIT`, treat the repair outcome as uncertain and verify via audit/operation ID before retrying side-effecting writes.

## 13. Data Incidents After Deploys, Migrations, or Failovers

Three frequently confused failure modes:

**Schema mismatch or unsynchronized migration.** New Java code queries a missing column or writes an unrecognized enum. SQLSTATE reports syntax, column, or constraint errors—not lost rows. Check actual migration versions, rolling deploy states, old writers, and expand–migrate–contract compatibility.

**Failover under asynchronous replication.** The old primary ACKed transactions that the promoted replica hadn't received yet. Records "vanishing" on the new leader aren't necessarily query bugs; reconcile ACKed operation IDs, WAL/LSN/timelines, and RPO policies. **Never bring the old primary back to accept writes** if its history may have diverged—follow strict fencing, rejoin, and reconciliation procedures.

**Caches or replicas serving older snapshots.** Primary holds current data while `GET` through a replica or cache returns older versions. Fix read routing to enforce freshness/read-your-writes rather than running repairs against an already-correct primary.

For **physical storage corruption**, such as page checksum errors, never try to fix corrupted files with `UPDATE` scripts. Open a DBA/storage incident, preserve logs and backups, and follow DBMS-supported recovery procedures; replicas can mirror logical mistakes and cannot replace historical backups.

## 14. Quick Decision Table by Impact Severity

| Observation | Highest risk | First action | Do NOT do |
| --- | --- | --- | --- |
| Pool pending rising, PostgreSQL has free slots | Request timeouts from long-held connections | Shed load, find long queries/transactions | Enlarge pool blindly |
| PostgreSQL `53300` cluster-wide | No slots left for new connections | Reduce clients/batches, protect admin slots | Restart all pods simultaneously |
| WAL volume near 100% | DB stops writes and checkpoints | Distinguish archive lag, slots, or write spikes; expand capacity safely | Delete `pg_wal` files |
| Backup/archive store full | PITR and RPO endangered | Restore archiving and clean only policy-verified items | Delete backups/logs with unknown dependencies |
| Replica serves stale data | Users see old state despite accurate primary | Route reads to primary or wait for watermark; fix lag | Overwrite primary from replica |
| Outbox consumer lagging | Stale projections, search, or caches | Inspect backlog, worker retries, poison messages | Replay all events without deduplication |
| Source totals genuinely wrong | Core business ledger inconsistent | Isolate broken write path, reconcile authoritative source | Patch all rows with hasty scripts |
| Signs of file corruption | Permanent durable data loss | Preserve evidence, evaluate backups/restore and node | Run unplanned deletes or rebuilds |

Systems often suffer **compounding failures**: full WAL breaks transactions, API retries exhaust connection pools, and stale caches mislead users. The Incident Commander must prioritize **root causes and data integrity** instead of treating alerts in isolation.

## 15. Incident Communication Template: Clear Scope, Confidence, and Impact

Incident updates must separate **verified facts** from **working hypotheses**. Internal template:

```text
Incident ID: DB-2026-11-22-001
Severity: [Process-defined SEV]
Start / detected: [timestamp + timezone]
Impact: [affected services/tenants/endpoints/reads/writes, error rate]
Data integrity status: [unknown / verified intact / confirmed drift]
Observations: [pool, disk, WAL/LSN, SQLSTATE, traces]
Active hypotheses: [supporting evidence and confidence]
Mitigations applied: [owner, timestamp, scope]
Next steps: [trigger conditions, owner]
Residual risks: [unknown ACKs, replication lag, backlog, RPO]
Next update: [per incident cadence]
```

**Never paste passwords, connection strings with secrets, customer data, full SQL payloads, or production dumps into broad incident channels.** Link to access-controlled telemetry instead.

For external users, never promise "zero data loss" until ACKed commits and failure boundaries are reconciled. When drift remains, state clearly which operations/timeframes are affected and what reconciliation is underway.

## 16. Recovery Verification: Beyond a Green Dashboard

After mitigation, verify **both availability and correctness**:

| Layer | Postconditions to verify |
| --- | --- |
| Java API | Error rate and latency stable over observation window; no retry storms |
| Pool | Active/idle/pending within budget; no leaks or runaway pool churn |
| PostgreSQL | Reads/writes, commits, checkpoints/WAL archiving, and locks normal |
| Storage | Enough headroom for peak load; WAL/data growth controlled |
| Replication | Replicas and CDC meet freshness contracts; no abandoned slots |
| Data | Invariants pass on samples and affected scope, operation IDs/versions intact, no committed losses past RPO |
| Downstream | Outbox queues, search/caches, audits, and side effects reconciled |
| Recovery | Backups, restores, and PITR remain operational on schedule |

**A single `SELECT 1` passing is never sufficient** to declare connection exhaustion, disk exhaustion, or data drift resolved. Run synthetic probes using dedicated test data (only on approved paths/environments) verifying read-after-write, rollback, or read-your-writes per contract.

Re-enable paused workers/jobs in throttled waves. Turning everything back on simultaneously can re-exhaust connections or spike WAL right back to disk full.

## 17. Safe Backup Recovery When In-Place Repair Isn't Possible

When source data is broadly corrupted or deleted, `UPDATE` repairs may not suffice. Evaluate:

1. **Is the backup isolated from serving replicas?** Replicas may have mirrored the bad delete.
2. **Which recovery point?** Are the base backup, WAL chain, and target timestamp complete?
3. **What about valid writes after the recovery point?** Rolling back the entire DB via PITR discards valid later writes too.
4. **Can you restore into an isolated instance and merge selectively?** For targeted rows, extracting from an isolated restore and applying transactionally beats wiping the whole DB.
5. **What did external partners already receive?** Payments, emails, object storage, and queues do not roll back with the DB.
6. **Do real timings meet RTO/RPO?** Rely on measured restore drills, not "backup job succeeded" statuses.

Never run `pg_restore --clean`, replica promotions, or WAL replays experimentally in production. High-risk recoveries require verified runbooks, owners, and fallback paths.

## 18. Rehearsing Runbooks in Isolated Environments

These drills target **sandbox PostgreSQL / Testcontainers** with synthetic data—never inject faults into production arbitrarily.

### Scenario 1 — Pool Exhaustion from Long Transactions

Configure a small pool and controlled long-holding requests. Observe Hikari `active/pending/acquire time`, `pg_stat_activity`, and lock waits. Confirm the runbook distinguishes pool exhaustion from server `max_connections`. Apply concurrency limits, shorten transactions, confirm returns, and time recovery.

### Scenario 2 — DB Connection Limit

Configure test PostgreSQL with a safe low `max_connections` and drive more clients than allowed. Verify SQLSTATEs, logs, admin headroom, and effect of lowering pool sizes. **Never stress-test connection limits on shared databases.**

### Scenario 3 — WAL Retained by Lagging Replica/Slot

In a disposable environment, generate controlled WAL and pause a consumer/replica. Watch `restart_lsn`, archive lag, and volume footprint. Resume the consumer and watch backlogs drain without touching `pg_wal`. Also rehearse resync procedures if a subscriber falls permanently behind.

### Scenario 4 — Abnormal Temp/Data Growth

Run a heavy bounded job on test data; observe temp metrics, DB size, p95 latency, and pools. Practice pausing the job, optimizing the query plan, throttling load, and resizing storage cleanly.

### Scenario 5 — Cache/Replica Stale While Primary Is Correct

Commit v8 on primary while holding replica/cache at v7 in sandbox. Call `GET` across both paths; verify the runbook distinguishes stale reads from data corruption, applies read-your-writes/fencing, and avoids corrupting the primary.

### Scenario 6 — Genuine Aggregate Drift

In a test `ops_orders` schema, introduce a deliberate formula mismatch in a controlled transaction. Run reconciliation queries, scope impact, test dry-run versioned repair, audit, and verify. Introduce a concurrent writer updating `version` mid-repair to confirm the script **refuses to overwrite**.

### Scenario 7 — Uncertain Commit Outcome During Failover

Simulate a connection drop at commit boundary in an isolated setup; ensure the client does not retry with a fresh operation ID. Reconcile state from the authoritative source, execute an idempotent retry only if safe, and verify counts and replica reads per contract.

After every drill, record **before-and-after metrics**, SQLSTATEs, detection time, actions, decision-makers, measured RPO/RTO, gaps, and runbook updates. A PASS counts only when postconditions are genuinely verified.

## 19. Prevention: From Isolated Fires to Proactive Controls

| Risk | Preventive control | Early warning signal |
| --- | --- | --- |
| Connection leaks | `try-with-resources`, transaction audits, bounded leak detection, load tests | Pool active trending up permanently, sustained pending > 0 |
| Post-failover retry storms | Exponential backoff + jitter, retry budgets/circuit breakers, idempotency keys | Spiking connection attempts and duplicate requests |
| Long queries / locks | Query timeouts, indexes/plans, short transactions, blocker tracking | Rising `xact_age`, lock waits, p99 |
| WAL retention | Archiver monitoring, replica/CDC lag alerts, slot ownership | Frozen `restart_lsn`, rapid WAL volume growth |
| Large temp files | Query plans/indexes, pagination, concurrency caps, monitoring | Rising temp bytes/rate, spills, disk pressure |
| Corrupted business data | Constraints, transactions, unique IDs, invariant tests, reconciliation | Aggregate mismatches and constraint errors |
| Stale caches / projections | Outbox, version fencing, bounded lag/TTL, read-your-writes | Version gaps, rising oldest-event age |
| Unusable backups | Off-domain backups, WAL retention, restore drills | Archive failures, missing backups, restore time > RTO |

Calibrate alert thresholds to **real load and SLOs** rather than universal percentages. A "20% disk free" alert fires too late when WAL grows tens of GB per minute, yet leaves plenty of time on a tiny slow-growing DB. Combine **headroom, rate of change, and time-to-threshold forecasts** rather than static percentages alone.

## 20. One-Page On-Call Operator Checklist

**Before touching anything:** Did you confirm the right node/role/region and save the incident ID, timestamps, deploy version, and evidence? Do you have proper permissions and escalation contacts?

**If connections are exhausted:** What are Hikari pending/active? Is PostgreSQL throwing `53300` or just pool timeouts? Which sessions hold transactions/locks? Does total pools across all instances plus jobs exceed budget? Can you shed concurrency first?

**If disk is full:** Which mount/volume is full? Blocks, inodes, or quota? Are WAL archives or replication slots lagging? Can you expand capacity or pause growth safely? Have you avoided deleting WAL/data files, dropping slots, or running `VACUUM FULL` blindly?

**If data is mismatched:** Are reads coming from primary, replica, or cache? Are there unknown commit outcomes? Is source data wrong or is a projection lagging? Which invariant failed, what is the scope, and do you have snapshots/backups and audits before repairing?

**Before declaring recovery:** Did synthetic read/write probes pass per contract? Have retry storms stopped, backlogs/lags drained, invariants passed, backups/PITR remained healthy, jobs resumed in waves, and dashboards stayed steady across an observation window?

**After the incident:** Who updates the runbook, fixes code/config, adds missing alerts, schedules the next drill, and tracks unresolved uncertain commits?

## 21. Common Mistakes

1. **"Hikari timeouts mean PostgreSQL `max_connections` is full."** Pools often exhaust locally due to slow queries or long transactions.
2. **"Raising `maximumPoolSize` always speeds up requests."** It can overload the DB or exceed total connection budgets.
3. **"Every `idle` session is a connection leak."** Healthy pools intentionally keep idle connections open for reuse.
4. **"Killing every long session is safe."** It can roll back vital transactions, erase evidence, and trigger retry storms.
5. **"When disk fills, delete `pg_wal` files."** This destroys crash recovery and data integrity.
6. **"Inactive slots are useless."** They may belong to CDC/followers needing WAL to catch up; assess impact first.
7. **"`pg_database_size` equals total disk used on the volume."** WAL, logs, temp files, and metadata can sit outside it.
8. **"`pg_stat_database.temp_bytes` is current temp disk usage."** It is a cumulative counter since stats reset.
9. **"Replica returned 404 so the record rolled back."** The replica may simply lag behind primary commit replay.
10. **"Cache is wrong, so update the price in the DB."** Always verify the authoritative source and version first.
11. **"No constraint errors means data is valid."** Cross-row and cross-table invariants can still break silently.
12. **"Run repairs without `WHERE`/version checks to ensure all rows update."** This overwrites concurrent valid changes and widens corruption.
13. **"Backup job succeeded means PITR works."** Missing WAL, keys, or untested restores can still break recovery.
14. **"App returned HTTP 200 once, so we're recovered."** Measure sustained stability, error rates, backlogs, and correctness.
15. **"Post-failover data consistency is purely the DBA's job."** Java code must handle unknown commits, idempotency, and read-your-writes.
16. **"Too many alerts means delete dashboards."** Group alerts around symptoms and causes without stripping essential telemetry.

## 22. Self-Check Questions

**Question 1.** Hikari shows `pending=30`, `active=12`, `maximumPoolSize=12`, while PostgreSQL still has plenty of free slots. Should you raise DB `max_connections` immediately? What should you check?

**Question 2.** Six Java instances each configure a max pool of 20, excluding jobs and admin sessions. Why check the cluster-wide budget before raising pool sizes?

**Question 3.** `pg_stat_activity` shows many `idle` sessions alongside several `idle in transaction` sessions sitting open for minutes. Why must these two groups be treated differently?

**Question 4.** Slow locked queries exhaust the pool, and the team proposes quadrupling pool size. What is likely the real problem?

**Question 5.** The `pg_wal` volume is full; an inactive replication slot has an old `restart_lsn`. Should you drop the slot immediately? Why or why not?

**Question 6.** `pg_stat_database.temp_bytes` reads 500 GB, while the temp volume shows plenty of free space. Do these facts contradict each other?

**Question 7.** `archive_command` has been failing persistently. Besides disk space, what commitment must you evaluate?

**Question 8.** The API just committed order O42 on primary, yet `GET` via a replica returns 404. What must you verify before modifying DB rows?

**Question 9.** Redis holds product price v7 while primary holds v8. Why is running `UPDATE price = value_in_redis` dangerous?

**Question 10.** An order shows `total=100` while line items sum to `120`. Why shouldn't an automated script overwrite every `total` with the line sum?

**Question 11.** A repair script with `WHERE version=8` updates 0 rows. A developer wants to drop the version predicate. Should you allow it?

**Question 12.** JDBC throws a connection error immediately after sending `COMMIT`. Can we conclude the transaction definitely rolled back?

**Question 13.** Disk exhaustion is fixed and `SELECT 1` succeeds, yet WAL archiving still fails and replica lag keeps climbing. Can the incident be closed?

**Question 14.** When primary dies, an async-promoted replica lacks several operation IDs already ACKed to clients. What failure mode is this, and what must be reconciled?

**Question 15.** A runbook instructs: "If disk fills, delete the largest file." Why is that unsafe?

**Question 16.** After mitigation, APIs look normal while outbox backlogs grow and search indexes miss records. Which postconditions remain unmet?

**Answer Hints:**

1. **No.** The pool is likely exhausted by slow queries, lock waits, or leaked/long-held connections; inspect spans, `pg_stat_activity`, and lifecycles before tuning pool size.
2. APIs alone can claim **120 connections**, plus jobs, workers, admin, and headroom. Enlarging pools together can exceed DB limits or compute capacity.
3. `idle` sessions are normal warm pool connections; `idle in transaction` can hold snapshots and locks—investigate owners, ages, and impact.
4. Lock contention or long transactions; adding connections only piles up more waiters without clearing the blocker.
5. **Do not drop blindly.** Identify the owner (CDC/replica) and WAL-loss consequences; prioritize restoring the consumer or planning a controlled resync.
6. **No.** `temp_bytes` is cumulative since stats reset, not current live disk occupancy.
7. WAL archive completeness, PITR/RPO commitments, retention, recoverability, and replica/slot backlogs.
8. Identify read source and replica lag, check primary/commit tokens, and never "repair" an already accurate primary row.
9. Redis may be stale; overwriting primary destroys newer state.
10. Formulas may omit taxes, fees, discounts, or refunds, or the line items themselves may be wrong; reconcile against authoritative sources and business rules.
11. **No.** A concurrent writer may have updated the row; re-read state, investigate changes, and issue a freshly verified repair.
12. **No.** The server may have committed while the ACK dropped; use stable operation IDs and verify against the authoritative source before retrying.
13. **Not yet.** Durability/PITR and read consistency remain at risk; verify archiving, replicas, and sustained stability.
14. Lost ACKed commits across async failover; reconcile operation IDs, logs/timelines, external side effects, and RPO.
15. The largest file could be WAL or active data needed for integrity and recovery; deleting it can destroy the database.
16. Downstream projections are out of sync and background workers may still be broken; drain backlogs and verify event/read-model contracts.

## Conclusion

Persistence incidents must be handled with **evidence and safety ordering**. **Connection exhaustion** separates local pool exhaustion from DB slot exhaustion, slow queries, and retry storms. **Disk exhaustion** isolates data, WAL, temp, archives, and quotas while protecting recovery files from reckless deletion. **Data drift** locates the authoritative source, distinguishes replica/cache lag from genuine source corruption, and executes reconciled, version-guarded transactional repairs.

In **DATA_PERSISTENCE_FUNDAMENTALS**, reliable runbooks tie together **Java connection lifecycles, transactions, PostgreSQL metrics, replication, constraints, caches/outboxes, backups/PITR, operational permissions, and explicit recovery criteria**. Success is not silencing an alert or watching one query pass—it is restoring the service to a **healthy, data-accurate state with capacity headroom, audit evidence, and safeguards against recurrence**.
