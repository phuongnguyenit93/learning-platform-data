# Index Management and Impact During Migrations

Adding an *index* is often described simply as a `CREATE INDEX` statement. Yet on a table holding tens of millions of records and continuously serving transactions, that command is **an operational change**: the database must read existing data, build a new structure, write logs, and potentially wait on or hold specific locks. Meanwhile, Java requests still need to read, write, and commit on time.

Conversely, dropping an index that appears unused can suddenly slow critical queries, spike CPU/I/O, lengthen connection wait queues, and trigger application-wide timeouts. Index management must therefore be part of **planned schema migration**, not just editing a SQL file until it runs.

In the **Data Evolution** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**, this lesson focuses on planning, executing, observing, and recovering when adding, modifying, or dropping indexes in Java systems backed by relational databases. Detailed examples use **PostgreSQL**; syntax and *online* capabilities must be verified if using MySQL/InnoDB, SQL Server, Oracle, or other DBMSs.

## 1. What Do Indexes Solve, and Why Are Migrations Risky?

Indexes are auxiliary structures helping the database locate, sort, or check data under certain conditions. A B-tree index typically supports equality predicates, range predicates, and specific sort orders well, depending on column order, operator classes, and query expressions.

However, indexes **are not free**:

| Impact | When Adding an Index | When Dropping an Index |
| --- | --- | --- |
| Read queries | May reduce scanned rows and avoid sort steps | Queries previously using it may fall back to costly scans/sorts |
| `INSERT/UPDATE/DELETE` writes | Must maintain an extra structure; increases write amplification | Can reduce index maintenance overhead |
| Storage | Consumes extra disk, page cache, and backup space | Frees index space after successful removal |
| I/O and logs | Index build scans table, sorts/writes data; can cause WAL/replication lag | DDL and shifted query plans can still have impact |
| Locks and concurrency | Depending on creation method, can block writes or wait on existing transactions | Depending on `DROP` command, can require locks and affect active queries |
| Data rules | Unique index can enforce uniqueness | Dropping a constraint-backing index may break invariant protection if permitted |

An index change might not alter **a single byte of business data**, yet still cause downtime via lock waits or breach latency SLOs (*latency SLO*). Migration goals must encompass **correctness, performance, availability, and reversibility**.

### Indexes Are Not Business Constraints Replacing All Checks

A **unique index/unique constraint** can reject two rows with duplicate keys even when Java requests arrive concurrently. This enforces data protection at the DB layer. Conversely, a regular query-speeding index **does not** enforce valid values or commit ordering.

For example, a unique index on `(tenant_id, external_id)` fits when each external ID appears at most once **per tenant**. A unique index on `external_id` alone enforces a different rule and can reject valid records from other tenants. Migrations must specify the invariant to protect before choosing index keys.

## 2. Running Example: Optimizing the Orders List

Suppose a Java SaaS application has an active orders table:

```sql
CREATE TABLE orders (
    order_id     BIGINT PRIMARY KEY,
    tenant_id    BIGINT NOT NULL,
    status       VARCHAR(20) NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL,
    total_amount NUMERIC(18, 2) NOT NULL,
    version      BIGINT NOT NULL DEFAULT 0
);
```

A frequently called API fetches a tenant's 50 most recent paid orders:

```sql
SELECT order_id, created_at, total_amount, version
FROM orders
WHERE tenant_id = ?
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

Without a matching index, the database may have to read many rows and sort them. A PostgreSQL index candidate:

```sql
CREATE INDEX CONCURRENTLY idx_orders_tenant_status_recent
ON orders (tenant_id, status, created_at DESC, order_id DESC)
INCLUDE (total_amount, version);
```

Key order matches the query: two equality-filtered columns first, followed by two sort columns. `INCLUDE` adds payload data to the index for **a chance** to read all needed columns without fetching every heap tuple. It does not place `INCLUDE` columns into search ordering, and **does not guarantee** index-only scans: the visibility map, statistics, selectivity, and actual cost influence the plan.

If the index grows too wide, write cost and storage overhead may outweigh benefits from avoiding heap access. Remove `INCLUDE` or pick fewer columns after measuring on representative workloads.

**Never assume indexing every column is better.** The query planner may choose a sequential scan on small tables, unselective predicates, or queries reading most of the table. Evaluate using actual plans and costs rather than merely seeing the index name in the schema.

## 3. Measure State Before Writing the Migration

An index migration should begin with **query evidence** and an **impact plan**:

1. Record the actual SQL (including `WHERE`, `ORDER BY`, row counts, sample bind values) and call frequency.
2. Measure p50/p95/p99 for the use case, rows read, SQL time, I/O, lock waits, CPU, WAL rate, and replication lag.
3. Inspect `EXPLAIN (ANALYZE, BUFFERS)` for the `SELECT` in a controlled environment with production-like data/distributions.
4. List existing indexes to avoid near-duplicates increasing maintenance burden.
5. Estimate index size, free disk for sorting/building, IOPS, WAL, replica pressure, and expected duration.
6. Check whether the chosen DDL blocks `INSERT/UPDATE/DELETE`; set `lock_timeout` and safe abort thresholds.

In PostgreSQL, inspect declared indexes and their validity states:

```sql
SELECT indexrelid::regclass AS index_name,
       indisunique,
       indisvalid,
       indisready
FROM pg_index
WHERE indrelid = 'public.orders'::regclass
ORDER BY indexrelid::regclass::text;
```

`indisvalid=false` signals the index **is not used by the planner as a valid index**; investigate the cause and cleanup procedure, especially after a failed concurrent build. `indisready` relates to whether the index receives updates. Never conclude an index is complete solely because its name exists in the catalog.

Inspect sizes and usage stats (these are cumulative counters, not full logs of every query):

```sql
SELECT indexrelname,
       idx_scan,
       pg_size_pretty(pg_relation_size(indexrelid)) AS index_size
FROM pg_stat_user_indexes
WHERE schemaname = 'public' AND relname = 'orders'
ORDER BY pg_relation_size(indexrelid) DESC;
```

`idx_scan=0` **does not prove an index is useless**: stats may have just reset, an important query may run infrequently, or the index backs a unique/constraint rule. Before dropping, cross-check constraints, query plans, and daily/weekly/monthly workload cycles.

Measure the sample `SELECT` query:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at, total_amount, version
FROM orders
WHERE tenant_id = 123 AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

`EXPLAIN ANALYZE` **actually executes the statement**; above it is a `SELECT`, making it suitable for testing in a test environment. Never casually run `EXPLAIN ANALYZE` on production `UPDATE/DELETE`: it modifies data; if forced to test, wrap in a safe transaction and rollback per statement characteristics. Runtime, warm/cold cache, tenant size, and bind parameters can shift results.

## 4. Regular `CREATE INDEX` vs. `CREATE INDEX CONCURRENTLY`

In PostgreSQL, creation mode governs disruption level:

```sql
-- Traditional approach:
CREATE INDEX idx_orders_tenant_status_recent
ON orders (tenant_id, status, created_at DESC, order_id DESC);

-- Concurrent index build for tables serving live writes:
CREATE INDEX CONCURRENTLY idx_orders_tenant_status_recent
ON orders (tenant_id, status, created_at DESC, order_id DESC);
```

These are **two mutually exclusive alternatives**, not two statements to run sequentially on the same index name.

| Property | `CREATE INDEX` | `CREATE INDEX CONCURRENTLY` |
| --- | --- | --- |
| Concurrent writes | Regular build can block table writes during build | Designed so `INSERT/UPDATE/DELETE` continue through most of the build |
| Duration and I/O | Usually builds faster under comparable conditions | Usually performs more work/scans and may wait on old transactions/snapshots |
| Inside transaction block | Can run in a transaction per PostgreSQL DDL rules | **Cannot** run inside an explicit transaction block |
| Mid-run failure | Transaction can roll back the entire DDL change | May leave an **INVALID** index requiring cleanup |
| Lock level | Acquires schema-modifying locks | Not "zero-lock": phases still need appropriate locks and may wait |

`CREATE INDEX CONCURRENTLY` typically executes multiple phases/scans and waits on relevant transactions. It **does not guarantee absolute non-blocking**: a long transaction, another DDL command, or topology changes can still stall or block the migration. Control execution timing, lock timeouts, statement timeouts, and concurrent build count.

Operational example on **a single PostgreSQL session**:

```sql
-- Timeout policy is illustrative only; tune per system.
SET lock_timeout = '5s';
SET statement_timeout = '30min';

-- This statement must not be wrapped by the migration tool in BEGIN ... COMMIT.
CREATE INDEX CONCURRENTLY idx_orders_tenant_status_recent
ON orders (tenant_id, status, created_at DESC, order_id DESC)
INCLUDE (total_amount, version);
```

`lock_timeout` bounds waiting for a single lock, not total build duration. `statement_timeout` caps statement runtime and can cancel an ongoing build if exceeded, leaving cleanup work. Settings must apply to the exact connection/session running DDL; if a runner opens a different connection per statement, those `SET` commands may not take effect as expected.

### Migration Tools and Default Transactions

Flyway, Liquibase, or internal tools may wrap each migration in a transaction by default. For PostgreSQL `CREATE INDEX CONCURRENTLY`, **configure that migration to run outside a transaction** per the exact tool's version capabilities. Do not bypass errors by running a regular index build on a hot table without assessing locks.

A controllable organization:

1. Dedicated migration/version for concurrent indexing with explicit non-transactional configuration.
2. Execution timing control and **a single orchestrator owning rollout**.
3. Checking existence and valid status upon completion.
4. Marking the app rollout ready to rely on the index only once real query plans/latencies are verified.

Never let multiple app instances independently run index DDL at startup without coordination; schema lock contention can stall startup or the DB.

## 5. `INVALID` Indexes and Handling Failed Migrations

If concurrent index creation is canceled, disconnects, or errors mid-build, PostgreSQL may leave an **index entry marked invalid**. Consequences include wasted space and write maintenance cost, even though the planner does not use the index for queries.

Safe remediation workflow:

1. **Halt auto-retries:** record error code, index name, timestamp, migration version, and root cause.
2. **Read catalog:** check `indisvalid` and `indisready`; also check if any build/reindex task is still running.
3. **Check index type:** a failed concurrent unique index can in some cases still affect uniqueness checks; do not assume it is "harmless".
4. **Pick fix path:** for a non-constraint invalid regular index, remove the invalid index cleanly and recreate it; some situations use `REINDEX INDEX CONCURRENTLY` per PostgreSQL version support.
5. **Declare success only after readback:** index must be valid, query plans checked, and no unexpected impacts remaining.

For example, once verified that the invalid index is **not** backing a required constraint and no build is still active:

```sql
-- Do not run inside an explicit transaction block.
DROP INDEX CONCURRENTLY IF EXISTS idx_orders_tenant_status_recent;

-- Then rerun CREATE INDEX CONCURRENTLY via the corrected migration.
```

Never use `CREATE INDEX CONCURRENTLY IF NOT EXISTS` as proof "the migration finished": if an index of **the same name** exists yet is **INVALID**, `IF NOT EXISTS` skips creation without making the index usable for queries. Likewise, matching names do not prove matching definitions, `INCLUDE` columns, or predicates.

**Rollback note:** PostgreSQL's `DROP INDEX CONCURRENTLY` cannot run inside a transaction block, does not support `CASCADE`, and must not be run casually on an index backing a DB-managed constraint. Those constraints require dedicated constraint-modification procedures, not "test drops" in production.

## 6. Unique Indexes: Migration Is Also a Data-Cleaning Problem

Adding a unique index fails if **existing data violates the rule**. For example, requiring each tenant to have only one email address (case-normalized):

```sql
-- Assuming customers has tenant_id, email.
SELECT tenant_id, lower(email) AS normalized_email, COUNT(*) AS duplicates
FROM customers
WHERE email IS NOT NULL
GROUP BY tenant_id, lower(email)
HAVING COUNT(*) > 1;
```

Before creating a unique index:

- Define **null rules**, email normalization, collation/case sensitivity, and legacy rows needing cleanup. Many DBs allow multiple `NULL`s in a default unique index; requiring "every tenant has an email" needs a separate constraint.
- Clean bad data via an audited process; avoid deleting accounts automatically just to make index builds succeed.
- Deploy or prepare new Java write paths so **no new duplicates are created** during cleanup/build; application-only `SELECT`-then-insert checks still race.
- Expect concurrent index builds to fail if duplicates already exist or arrive mid-build.

A PostgreSQL expression index can support normalization:

```sql
CREATE UNIQUE INDEX CONCURRENTLY ux_customers_tenant_email_ci
ON customers (tenant_id, lower(email))
WHERE email IS NOT NULL;
```

This example uses a **partial unique expression index** to enforce the rule on non-null emails. It is a *unique index* protecting data, yet not every index can convert directly into a table constraint via `ALTER TABLE ... ADD CONSTRAINT ... USING INDEX`; PostgreSQL has restrictions on expression/partial indexes. Do not assume the two syntaxes are interchangeable in all cases.

**Notable hazard:** during `CREATE UNIQUE INDEX CONCURRENTLY`, PostgreSQL may begin enforcing uniqueness before the index becomes valid. If the build fails and leaves an invalid index, it can still impact writes in certain scenarios. Prepare recovery paths and coordinate with operations rather than treating this purely as a performance error.

## 7. Partial Indexes, Expression Indexes, and Java Query Plans

On `orders`, if most queries specifically target `status='PAID'`, consider a smaller index:

```sql
CREATE INDEX CONCURRENTLY idx_orders_paid_by_tenant
ON orders (tenant_id, created_at DESC, order_id DESC)
INCLUDE (total_amount, version)
WHERE status = 'PAID';
```

This index stores only rows matching the predicate. It saves space when `PAID` is a small fraction of the table and queries consistently filter for that status. However:

- PostgreSQL uses a partial index only when the planner can prove the query condition **implies the index predicate**.
- A query using `WHERE status = ?` may miss a partial index in a **generic prepared plan** because the planner lacks the bind value when building the generic plan; custom vs. generic plans can behave differently.
- If use cases need `PENDING` or other statuses, a partial index on `PAID` does not directly help.
- When status transitions occur, rows may have to be inserted into or deleted from the partial index, still incurring write costs.

Never hardcode statuses or concatenate SQL from HTTP inputs arbitrarily just to force planner index usage. Query shapes must reflect proper access control and clear business semantics. During migrations, test the **exact Java `PreparedStatement` and parameter distributions**, not only constant-literal SQL.

Example JDBC reader fetching paid orders, with a query shape suitable for both general and partial indexes:

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.List;

public final class PaidOrderReader {
    public record PaidOrder(
            long orderId, OffsetDateTime createdAt,
            BigDecimal amount, long version) {}

    private final DataSource dataSource;

    public PaidOrderReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<PaidOrder> latest(long tenantId, int limit)
            throws SQLException {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be within 1..100");
        }

        String sql = """
            SELECT order_id, created_at, total_amount, version
            FROM orders
            WHERE tenant_id = ? AND status = 'PAID'
            ORDER BY created_at DESC, order_id DESC
            LIMIT ?
            """;
        List<PaidOrder> result = new ArrayList<>();

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, tenantId);
            ps.setInt(2, limit);
            ps.setQueryTimeout(5); // seconds; cancellation behavior depends on JDBC driver

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    result.add(new PaidOrder(
                            rs.getLong("order_id"),
                            rs.getObject("created_at", OffsetDateTime.class),
                            rs.getBigDecimal("total_amount"),
                            rs.getLong("version")));
                }
            }
        }
        return result;
    }
}
```

The service returns complete DTOs and returns the connection to the pool when exiting `try-with-resources`. It must not **blindly assume an index exists to guarantee runtime**: query timeouts only bound execution wait as supported by the driver and do not automatically provide safe fallbacks or prevent pool exhaustion. When migrating indexes, track query latency and timeouts on **the same code path** before/after the change.

## 8. Expand–Migrate–Contract for Indexes

A safe rollout on large tables usually splits into phases. For adding `idx_orders_tenant_status_recent`:

```text
Phase 0: Measure baseline + identify queries/DDL
   |
   v
Phase 1: Expand
        CREATE INDEX CONCURRENTLY (outside transaction block)
        Verify VALID index and size/lag
   |
   v
Phase 2: Application rollout
        New queries use old/new compatible schema
        Measure plans, p95/p99, write overhead, lock waits
   |
   v
Phase 3: Contract
        Only once old index is proven unneeded:
        DROP INDEX CONCURRENTLY old_index
   |
   v
Phase 4: Monitor and close migration
        Check errors, document rollback/runbook
```

Why split phases? During rolling deployments, old and new application versions run concurrently. A new index **does not require** changing the Java API, so it can be built first, its write overhead measured, and queries switched afterward. Conversely, if an old index serves SQL from a still-running app version, dropping it prematurely causes performance degradation without even throwing schema errors.

### Backward Compatibility and Rollback

For performance indexes, **application rollback** is usually simpler than **full DDL rollback**: old code can still run while the new index exists. Avoid rushing to drop a new index right when rolling back code if dropping increases operational risk; schedule cleanup after stabilizing the incident.

For **unique indexes** or new constraints, rollback may **not just mean dropping the index**: data rules may have been enforced, data may differ from before, and writers may depend on the new rule. Treat it as a business-invariant migration requiring its own approved reverse-change scenario.

A migration creating an index concurrently lacks atomic DDL rollback like a transactional SQL migration. Maintain a separate **rollback/repair runbook**: how to identify invalid indexes, criteria to drop/rebuild, which metrics to check, and who decides cutover.

## 9. Dropping Old Indexes: Only After Proving Safe

Before dropping an index, check:

1. Does it back **`PRIMARY KEY`, `UNIQUE`, `EXCLUDE`**, or another essential constraint? Constraint-owned indexes cannot be dropped arbitrarily.
2. Does any code, batch, job, or rare monthly/quarterly query need the index?
3. Will the new query plan use a replacement index or fall back to an expensive scan/sort?
4. Do write amplification, disk space, and migration times genuinely improve after removal?
5. Is there a recovery plan if queries degrade, including an index-recreation procedure suited to live write traffic?

For a regular non-constraint index in PostgreSQL:

```sql
-- Run only after evaluating safety conditions.
-- Must not be inside an explicit transaction block.
DROP INDEX CONCURRENTLY IF EXISTS public.idx_orders_status_legacy;
```

The name `idx_orders_status_legacy` is a **hypothetical example**, not an index created earlier. Do not execute it if that index is outside approved scope. `IF EXISTS` only avoids errors if the name is missing; it does not confirm the index is the right type or safe to drop.

Once dropped, the planner can switch plans immediately. Monitor post-migration and keep a **concurrent recreate** plan ready; never assume rebuilding a massive index is instant or free.

## 10. Locks, I/O, WAL, and Replication Lag: Runtime Monitoring

PostgreSQL exposes index-build progress:

```sql
SELECT pid, datname, relid::regclass AS table_name,
       index_relid::regclass AS index_name,
       command, phase, blocks_total, blocks_done
FROM pg_stat_progress_create_index;
```

`phase` shows whether it is building or waiting on other transactions/snapshots. Progress counters reflect the **current phase**, not an absolute completion forecast. Do not treat `blocks_done / blocks_total` as overall migration percentage across multiple differently counted phases.

Inspect sessions waiting on locks:

```sql
SELECT pid, state, wait_event_type, wait_event,
       pg_blocking_pids(pid) AS blocking_pids,
       left(query, 160) AS query_preview
FROM pg_stat_activity
WHERE wait_event_type = 'Lock';
```

Viewing queries from other sessions depends on DB privileges; the SQL above can also expose sensitive data if apps inline literals into queries—restrict permissions and handle logged/copied output carefully.

During builds, monitor:

| Signal | Potential Risk | Action |
| --- | --- | --- |
| DDL waiting long on locks | Another transaction holds locks, or conflicting migration | Identify blocker; never blindly kill business transactions |
| Primary CPU/I/O spikes | Index build competes with app queries | Lower concurrency, pick off-peak window, or pause per plan |
| WAL rate and replica lag rise | Replicas fall behind build/write changes | Watch disk limits, bandwidth, RPO/read freshness |
| Query p95/p99 climbs | Planner changed plan or system lacks I/O | Compare plans before/after and inspect load/locks |
| Free disk shrinks rapidly | Index build/sort/WAL consumes space | Define stop thresholds and safe expansion/cleanup plans |
| Slow writes or more deadlocks | Extra index raises DML cost/lock contention | Compare rates and analyze transactions rather than blaming index alone |
| Build aborts mid-way, index `INVALID` | Concurrent DDL error/cancellation | Inspect catalog and repair; never mark complete |

**There is no universal "building an index is safe under X seconds" rule for all tables.** Size, IOPS, long transactions, checkpoints, statistics, replication, and workloads dictate duration and risk windows. Benchmark on representative data copies and set realistic SLOs/stop thresholds.

## 11. Differences Across DBs and Java Application Responsibilities

| DBMS | Details to Verify Before Index Migration |
| --- | --- |
| **PostgreSQL** | `CREATE/DROP INDEX CONCURRENTLY` cannot run in transaction blocks; failed builds can leave invalid indexes; inspect progress and catalogs |
| **MySQL/InnoDB** | `ALTER TABLE ... ADD INDEX` offers `ALGORITHM`/`LOCK` options depending on version and DDL type; "online DDL" still uses metadata locks and has limits |
| **SQL Server** | Depending on version/edition/index type, supports online create/rebuild, resumable operations, and limits; verify exact support |
| **Oracle** | Provides online index build/rebuild mechanisms depending on type and version; verify lock waiting and syntax support |
| **SQLite** | Schema/index changes tie into locking and journal/WAL modes; do not extrapolate from PostgreSQL `CONCURRENTLY` |

In Java:

- **JDBC/JdbcTemplate:** SQL written explicitly in code can change independently of indexes; use `PreparedStatement` and test query plans with real bind distributions.
- **MyBatis/jOOQ:** SQL mappers or generated schemas must align with migrations; do not deploy an index while mappers emit queries with different column orders or predicates.
- **JPA/Hibernate:** JPQL queries, `@Index`, `@Table`, and auto schema generation are separate mechanisms. Index annotations do not ensure safe online builds in production. Manage DDL intentionally via Flyway/Liquibase or approved workflows instead of uncontrolled schema auto-updates.
- **Connection pools/transactions:** migration DDL can stall queries; requests holding connections while waiting on DB easily cause pool exhaustion. Bound transaction durations and configure timeouts explicitly.
- **Rolling deployments:** maintain compatibility across app versions during expand/contract, avoiding dependencies on an unfinished index.

An index is a **physical database detail** and should not leak into assumptions like "this endpoint always has index X so pagination isn't needed". Application boundaries must still enforce row limits, authorization, and timeout handling if query plans shift.

## 12. Sample Runbook for Migrating an Active Table

| Stage | Tasks | Pass Criteria |
| --- | --- | --- |
| **Pre-rollout** | Gather baseline, check duplicate/constraint indexes, estimate disk/IO, test in staging | Query plans, stop thresholds, and owner established |
| **Preparation** | Confirm backups/restore, migration tool version, non-transactional DDL, timeouts | Dedicated recovery path ready for invalid indexes |
| **Build** | Run `CREATE INDEX CONCURRENTLY` with a single coordinator, watch locks/progress | No SLO breaches or resource guardrail violations |
| **Verify** | Inspect `indisvalid`, size, plans, latency, WAL/replica lag | Index exists **and** is valid; query behavior matches |
| **App rollout** | Deploy new queries/versions via canary/rolling, watch read/write workloads | p95/p99, error rates, and write overhead within limits |
| **Contract** | Audit all consumers then drop old index if safe | Zero remaining paths needing the old index |
| **Post-check** | Monitor an extra operational cycle, document decisions and costs | Metrics, fix/rollback docs, and operational owner recorded |

A **technical success signal** is the migration tool reporting completion. An **operational success signal** is: queries meet requirements, data is uncorrupted, write throughput remains within budget, replicas keep up, and app timeouts do not rise. Both are required.

## 13. Exercises and Scenarios

### Exercise 1: Choosing How to Build an Index

A table has 80 million rows and continuous writes. A developer plans `CREATE INDEX idx_x ON orders(tenant_id, created_at);` in a default transactional PostgreSQL migration.

**Question:** What is the main risk and a better approach?

**Answer:** Regular creation can block writes for the entire build duration; on hot tables evaluate `CREATE INDEX CONCURRENTLY`, move the migration outside a transaction block, budget I/O/WAL/disk, and monitor locks/progress. `CONCURRENTLY` does not mean zero wait time.

### Exercise 2: Index Name Exists Yet Queries Stay Slow

A migration ran `CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_orders_tenant_status_recent ...` and logged `"OK"`. Yet the catalog shows `indisvalid=false`.

**Question:** Can this be considered complete?

**Answer:** No. Name existence does not guarantee validity; `IF NOT EXISTS` can skip an existing invalid index. Investigate the prior build, clean up/reindex properly, rerun cleanly, and verify both catalog and query plans.

### Exercise 3: Partial Index Not Used

An index `WHERE status='PAID'` exists, yet a Java `PreparedStatement` using `WHERE status=?` bound to `PAID` chooses a sequential scan in some runs.

**Question:** Is this definitely a DB bug?

**Answer:** Not necessarily. Generic plans cannot prove the partial index predicate from a placeholder; statistics, row selectivity, and costs also drive plans. Measure real queries, inspect custom vs. generic plans, and consider dedicated use-case SQL or a general index when appropriate.

### Exercise 4: Adding Uniqueness on Legacy Data

The system wants uniqueness on `(tenant_id, lower(email))`, yet check queries reveal duplicate emails within the same tenant.

**Question:** Should you just run `CREATE UNIQUE INDEX CONCURRENTLY` and let the DB handle it?

**Answer:** No. Clean data under business policy and prevent writers from creating new duplicates first, then build and verify the index. A failed concurrent unique build can also leave an invalid index affecting writes; prepare a remediation runbook.

### Exercise 5: Dropping an Old Index

After adding a composite index, `pg_stat_user_indexes.idx_scan` for the old index reads 0 for one day. Can it be dropped immediately?

**Question:** Can it be dropped immediately?

**Answer:** Not yet. It might back a constraint, serve weekly jobs, or stats might have been reset; inspect query plans, app dependencies, and observe over an adequate window. Drop only with a recovery plan and post-drop monitoring.

### Checklist Before Marking the Migration Successful

- Does the new index serve **actual queries** rather than guesses? Were `EXPLAIN` and latencies measured?
- Are DDL lock behavior, transaction boundaries, timeouts, disk/WAL size, and replication lag accounted for?
- If using `CONCURRENTLY`, did the migration tool truly run **outside a transaction block**?
- Was the index verified **VALID**, matching its exact definition, and not skipped by `IF NOT EXISTS` over an invalid index?
- For unique/partial/expression indexes, were legacy data, predicates, writer states, and concurrency verified?
- Were write amplification, maintenance, backups/restores, and canary/rollback plans considered in case planner choices shift?
- Was the old index retained until dependent application versions and workloads were audited?
- Is there a runbook for aborted builds, invalid indexes, prolonged lock waits, and drop/recreate?

**Conclusion:** Index migration is more than a `CREATE INDEX` or `DROP INDEX` statement. It changes how the DB uses CPU, I/O, WAL, locks, and storage while applications keep running; for unique indexes, it also changes **data acceptance rules**. The safe approach is **measure first, build with the right mode, observe execution, verify index validity, roll out gradually, and drop old structures only when proven unnecessary**.
