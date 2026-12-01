# Managing SQL, Index, and Configuration Changes with Rollback Plans

A change to SQL, an index, or a configuration parameter can speed up one query while simultaneously increasing write costs, holding locks longer, consuming more storage, or causing other workloads to pick worse execution plans. In production, performance changes can also affect multiple applications at once, generate heavy I/O load during index builds, increase transaction logs, or disrupt connections when a database restart is required.

Therefore, performance changes must be managed as a controlled operational activity. Before rollout, define the objective, evidence, scope, risks, prerequisites, rollout method, monitoring metrics, and stop thresholds. A rollback plan must be prepared before the change begins, including cases where rollback cannot be performed with a single simple statement.

Within DATABASE_PERFORMANCE, this lesson focuses on the process for changing SQL, indexes, and database configuration; evaluating reversibility; phased rollouts; handling backward-compatible migrations; controlling locks, logs, and replication; setting rollback triggers; and post-deployment verification. The goal is to improve performance while protecting data correctness, availability, and workload SLOs.

## 1. Why Do Performance Changes Need a Rollback Plan?

An optimization can help from one perspective while creating side effects across the broader system:

- Adding an index speeds up SELECTs but forces INSERT/UPDATE/DELETE operations to maintain another structure.
- Rewriting SQL reduces rows read but alters semantics with NULLs, collations, or result ordering.
- Increasing memory grants reduces sort/hash spills but can cause concurrent queries to contend for memory.
- Raising connection limits reduces application pool waits but floods the DB with too many sessions and increases contention.
- Increasing batch size boosts import throughput but causes transaction log bursts and replica lag.
- Enabling parallelism finishes one query faster but steals CPU from interactive workloads.
- Creating an online index reduces DML blocking time yet still consumes I/O, CPU, logs, and may wait on metadata locks.

No change should be evaluated solely on "how fast before vs. after." Evaluate correctness, high-percentile latency, throughput, error rate, resources, replication, and recoverability.

### Rollback Is Part of Change Design

Rollback is not an afterthought after a deployment fails. Before starting, operators must know:

- Which changes can be reversed via a command or reverse migration.
- Which changes require restoring a snapshot/backup or running a compensating procedure.
- Whether new data written during rollout remains compatible with the old version.
- Whether rolling back to the previous application version can still read/write the new schema.
- How long rollback takes and who has authority to decide.
- Which conditions require halting the rollout immediately.

A rollback plan that merely says "revert code" or "drop index if slow" is insufficient if data impact, locks, execution duration, and dependencies have not been assessed.

## 2. Classifying Changes by Scope and Risk

Before planning, classify the change:

| Change Type | Examples | Primary Risks |
|---|---|---|
| SQL/application query | Adding predicates, changing joins, batching queries | Semantic bugs, plan regression |
| Index | Create/drop/alter index, filtered/partial index | Locks, I/O, storage, write amplification |
| Schema | Adding columns, changing types, constraints, partitioning | Locks, data rewrites, application compatibility |
| Database configuration | Memory, parallelism, timeouts, connection limits | Affects multiple workloads, may require restart |
| Runtime/pool | Pool size, timeouts, routing | Connection storms, queues, failover |
| Statistics/plan management | Analyze, histograms, plan baselines/forcing | Optimizer chooses different plans |
| Data migration | Backfills, deduplication, re-keying | Logs, replication, correctness |

### Classifying by Reversibility

- **Easily reversible:** query changes in a release that can be reverted; dynamic parameters whose previous values were recorded; newly added indexes that can be dropped once unreferenced.
- **Conditionally reversible:** additive schema changes; large indexes that take time to drop; configurations taking effect only after restart; routing changes requiring traffic shifts back.
- **Hard to reverse:** lossy data type changes; dropping columns or deleting data; merging/changing keys; backfills overwriting values; incompatible format changes.

Do not equate "has an inverse command" with "safe rollback." `DROP INDEX` can block or consume resources; restoring dropped columns requires backups; reverting application code may fail to read newly written data. Evaluate duration, locks, and post-rollback data state.

### Classifying Impact Level

Assess risk level based on:

- Number of affected tables, indexes, tenants, and services.
- Access frequency of the modified objects.
- Volume of data to scan/rewrite.
- Lock hold duration and write-blocking potential.
- Expected log/redo/WAL generation.
- Number of replicas and apply rate.
- Rollback feasibility and recovery time.
- Early detectability via metrics.

Changes with broad scope or low reversibility require deeper review and rehearsal. Do not use a single composite score to obscure critical risks like data loss or schema incompatibility.

## 3. Starting from Evidence and Measurable Targets

A change proposal must quantify the current problem:

- Which query fingerprint or transaction is slow?
- What are current p50/p95/p99 latencies and throughput?
- How much total DB time, CPU, logical reads, or I/O does the query consume?
- Does the execution plan show large scans, bad estimates, sort/hash spills, or unsuitable joins?
- Are there lock waits, deadlocks, pool waits, or replication lag?
- Does the issue occur across all tenants or only skewed data subsets?

### Example Index Change Hypothesis

Query:

```sql
SELECT order_id, status, created_at
FROM orders
WHERE tenant_id = :tenant_id
  AND created_at >= :from_time
  AND created_at < :to_time
ORDER BY created_at DESC
LIMIT 100;
```

The example uses `LIMIT` syntax common in PostgreSQL/MySQL; SQL Server and Oracle use their own row-limiting syntax. When comparing plans, use the exact dialect and DBMS version in production.

Hypothesis: a composite index on `(tenant_id, created_at)` can reduce rows read because `tenant_id` uses an equality predicate and `created_at` uses a range predicate. Before rollout, check selectivity, sort direction, existing indexes, index size, write cost, and plans across both large and small tenants.

### Example SQL Change Hypothesis

If the application performs N+1 queries, queries can be consolidated into a single read by ID list. The goal is not only fewer queries, but preserving:

- Tenant/user access permissions.
- Result ordering and completeness.
- Behavior when the list is empty or contains duplicate IDs.
- Isolation and snapshot semantics.
- Handling of NULLs and missing records.

### Defining Success Criteria Upfront

Example:

| Metric | Baseline | Post-Change Target |
|---|---:|---:|
| p95 query latency | 240 ms | under 140 ms |
| p99 API latency | 900 ms | no increase over 5% |
| Successful throughput | 180 requests/s | at least 220 requests/s |
| Error rate | 0.05% | not exceeding 0.1% |
| DB CPU | 72% | under 80% at target load |
| Replica lag | 1.5 s | under 5 s |

These numbers are examples. Actual thresholds must come from SLOs, capacity budgets, and business requirements. Do not set targets solely for the optimized query; set guardrails for the rest of the workload.

## 4. Change Record

Every production change should have a standardized record for review and traceability:

| Field | Contents |
|---|---|
| Change ID | Unique identifier for the change |
| Objective | Problem statement and target outcome |
| Scope | DB, schema, table, query, service, tenant |
| Evidence | Baseline, plans, metrics, traces, and benchmarks |
| Change details | SQL, DDL, config, or application version |
| Dependencies | Drivers, app releases, replicas, jobs, consumers |
| Risks | Locks, logs, I/O, compatibility, data correctness |
| Prerequisites | Backups, disk headroom, replication health |
| Rollout plan | Sequence, batching, canary, executor |
| Rollback plan | Triggers, actions, duration, verification |
| Monitoring | Dashboards, alerts, query fingerprints |
| Outcome | PASS/FAIL, post-change metrics, notes |

### Recording Pre-Change State

Before making changes, record:

- Current DDL/schema and index definitions.
- Current configuration values, scope, and dynamic/static status.
- Key query text/fingerprints and execution plans.
- Latency, throughput, error, CPU, memory, I/O, and lock metrics.
- Replication topology/lag and backup status.
- Application version and migration version.

Previous configuration values must be recorded accurately, never relied on from memory. If changing multiple parameters at once, know the old value of each parameter and the restoration order.

## 5. Pre-Deployment Preparation

Before running DDL or changing configuration, verify:

1. **Backups and recovery:** latest backup is valid and restore capability has been verified as required.
2. **Capacity:** sufficient disk for new indexes, temporary files, transaction logs/WAL/redo, and growth during the build.
3. **Replication:** replicas are healthy, lag is low, apply capacity has headroom, and log retention is sufficient.
4. **Locks:** identify the lock mode DDL requires, wait duration, and any long-running transactions.
5. **Workload:** avoid overlapping with backups, batches, vacuuming, ETL, or peak hours if risk is high.
6. **Permissions:** deployment account has exact required privileges and auditing enabled.
7. **Timeouts:** lock timeout, statement timeout, and job timeout are configured.
8. **Monitoring:** dashboards/alerts are ready before starting.
9. **Rollback:** rollback commands or procedures have been reviewed and duration estimated.
10. **Operational communications:** decision-maker for stop/go and incident responder are clear.

### Checking Long-Running Transactions

DDL may need to wait on metadata locks or strong locks. A long idle transaction can cause DDL to wait, or the DDL itself can block new queries behind its lock wait. Before making changes, inspect transaction age, blockers, and idle-in-transaction sessions.

Do not resolve this by arbitrarily killing sessions. Identify the owner, rollback impact, undo duration, and application policy before terminating a transaction.

## 6. Safe Rollout of SQL Changes

SQL changes should be verified on two dimensions: correctness and performance.

### Correctness Before Performance

Compare old vs. new results on representative datasets:

- Returned row counts.
- Per-column values or key-based checksums.
- Handling of NULLs, duplicates, and collations.
- Timestamp, timezone, and range boundaries.
- Tenant/security predicates.
- Transaction isolation and consistency.
- Behavior on empty, large, or outlier datasets.

If a new query replaces a subquery with a JOIN, verify it does not duplicate rows on one-to-many relationships. If using aggregations, check GROUP BY and NULL handling. If changing pagination, ensure a deterministic order and tie-breaker.

### Testing Plans Across Parameter Classes

A query may run fine for a small tenant yet crawl for a large tenant. Test:

- Common and rare values.
- Large vs. small tenants.
- Short vs. long ranges.
- Small vs. large ID lists.
- Recent vs. historical data.
- NULLs and boundary values.

Parameter sniffing/plan caching can cause one plan to be reused for unsuitable values. Reports should list the parameter classes tested and how the DBMS manages plans.

### Rolling Out via Application Releases

If the new SQL lives in application code:

1. Ship the new query behind a feature flag where appropriate.
2. Run shadow/read-only comparisons when feasible, avoiding uncontrolled load doubling.
3. Enable for a small percentage of requests or a subset of tenants.
4. Monitor latency, errors, row counts, and DB resources.
5. Gradually ramp traffic if thresholds hold.
6. Keep the ability to switch back to the old query during the canary period.

Shadow queries must avoid side effects and limit concurrency. Never run two DML versions concurrently just to compare outputs.

### SQL Hints and Plan Forcing

Hints or plan forcing can help when the optimizer picks an unsuitable plan, but they introduce coupling to data, version, and configuration. Before applying:

- Identify the root cause of the plan regression.
- Inspect statistics and cardinality estimates.
- Confirm the plan performs well across key parameter classes.
- Document conditions for removing the hint/forcing.
- Monitor as data distributions evolve.

Do not use hints to mask a missing index or stale statistics without documenting the trade-offs. Plan forcing can also pin an outdated plan after data shifts significantly.

## 7. Index Rollout: Pre-Creation Evaluation

A new index can reduce reads at a cost:

- Increased storage and backup footprint.
- INSERTs must add entries.
- UPDATEs to indexed columns may modify index entries.
- DELETEs must remove entries.
- Caches must retain additional index pages.
- Index builds read data and write new structures.
- Replication or log volume may increase depending on DBMS/implementation.

Before creating an index, check:

- Whether an existing index already has a matching prefix or equivalent structure.
- Query predicates, joins, sorts, and selectivity.
- Column order in composite indexes.
- Whether covering/included columns are needed.
- Whether a partial/filtered index can be used.
- Whether frequently updated columns cause heavy write amplification.
- Whether the index replaces another index or creates redundancy.

### Do Not Create Indexes Based on a Single Query Plan

An index that helps one query can cause other queries to switch plans or raise write overhead. Evaluate the overall workload, index usage, query frequency, and write mix.

### Estimating Size

Index size depends on data types, key width, duplication, page fill factor, compression, included columns, and DBMS. Test on a data copy or use appropriate statistics to estimate; reserve headroom for the build and temporary space.

## 8. Creating Online/Concurrent Indexes by DBMS

DBMSs provide mechanisms to minimize blocking during index creation, though "online" does not mean lock-free or zero performance impact. Syntax, limitations, and support depend on version, edition, storage engine, and index type.

### PostgreSQL

PostgreSQL supports `CREATE INDEX CONCURRENTLY`:

```sql
CREATE INDEX CONCURRENTLY ix_orders_tenant_created
ON orders (tenant_id, created_at DESC);
```

Key considerations:

- `CREATE INDEX CONCURRENTLY` cannot run inside a normal transaction block.
- The process runs in multiple phases and may wait for older transactions/snapshots.
- It reduces blocking on INSERT/UPDATE/DELETE compared to standard `CREATE INDEX`, yet still consumes CPU/I/O and can impact workloads.
- If it fails, it may leave an `INVALID` index behind; check status before retrying or dropping.
- Concurrent index builds can generate additional I/O and WAL.

For unique indexes, uniqueness checks during the build have specific semantics; duplicate errors can abort the build. Clean duplicate data and validate constraints beforehand.

You can check status via catalog/index validity or version-appropriate progress views. Do not merely check that the command exited; verify the index is valid and used in plans where expected.

### MySQL/InnoDB

MySQL supports varying levels of online DDL via `ALGORITHM` and `LOCK`, for example:

```sql
ALTER TABLE orders
    ADD INDEX ix_orders_tenant_created (tenant_id, created_at),
    ALGORITHM=INPLACE,
    LOCK=NONE;
```

This syntax illustrates versions/engines supporting that operation. Not every index change or `ALTER TABLE` supports `ALGORITHM=INPLACE` and `LOCK=NONE`. Some operations may require a table rebuild or acquire metadata locks at the start/end. If the requested algorithm/lock is unsupported, the statement may error rather than silently falling back depending on the specification.

Before deployment, check documentation for your exact version, `EXPLAIN ALTER` if supported, disk headroom, online DDL logs, and metadata locks. Even online DDL can wait behind older transactions when acquiring metadata locks.

### SQL Server

SQL Server supports the `ONLINE` option for certain index create/rebuild operations depending on version, edition, index type, and features:

```sql
CREATE INDEX IX_Orders_Tenant_Created
ON dbo.Orders (TenantId, CreatedAt)
WITH (ONLINE = ON);
```

Not every index or edition supports `ONLINE`. Online operations still take brief locks at start/completion phases, consume extra resources, and can be blocked by long-running transactions. Some versions support resumable index operations for eligible cases; verify exact syntax and constraints before use.

Monitor blocking, `tempdb`, transaction logs, CPU/I/O, and index operation progress. If using low-priority wait options, set explicit `MAX_DURATION` and expiration action policies.

### Oracle

Oracle supports `CREATE INDEX ... ONLINE` in eligible cases:

```sql
CREATE INDEX ix_orders_tenant_created
ON orders (tenant_id, created_at)
ONLINE;
```

`ONLINE` reduces certain forms of DML blocking yet still requires locks during phases and has restrictions by object/operation type. Monitor DDL locks, redo/undo, I/O, and space. For global/local indexes or partitioned tables, verify index scope and maintenance behavior.

### General Rules

- Confirm syntax against the exact DBMS version.
- Confirm the operation actually runs online/concurrently.
- Identify locks taken in each phase.
- Measure resource usage during the build.
- Set lock wait timeouts and an abort plan.
- Verify index validity after completion.
- Check plans and write overhead post-deployment.

## 9. Phased Addition, Replacement, and Removal of Indexes

When replacing an old index with a new one, you do not necessarily have to drop the old index first. A safer workflow is:

1. Create the new index using an appropriate low-blocking method.
2. Verify the index is valid.
3. Check execution plans for the target workload and related workloads.
4. Monitor write latency, storage, and cache.
5. Confirm the old index is no longer needed using usage evidence over a representative period.
6. Drop the old index during a chosen maintenance window.
7. Monitor after dropping and recreate if needed.

Keeping both indexes temporarily increases storage and write costs during the transition. Account for this cost in your plan.

### Redundant or Rarely Used Indexes

Do not drop an index solely because usage stats look low over a short window. The index might only be used monthly, in period-end reports, or for an emergency task. Check:

- Query logs/fingerprints across full business cycles.
- Constraints backed by the index.
- Whether the index enforces a unique/primary key.
- Whether the index is used by foreign keys or maintenance jobs.
- Statistics collection duration and counter resets.

An index backing a constraint cannot be dropped like an ordinary secondary index if the constraint is still needed. Handle constraints according to DBMS and business rules.

## 10. Database Configuration Changes

Configuration changes require specifying the applicable scope:

- Session: affects only the current connection.
- Transaction: effective only within the transaction.
- Database: applies to one database.
- Instance/server: affects multiple databases and sessions.
- Cluster: requires consistency across nodes or deliberate differentiation.

Beyond scope, know whether a parameter is dynamic or requires a restart, its current value, default value, min/max bounds, and interactions with other parameters.

### Dynamic Parameters vs. Restart-Required Parameters

Dynamic parameters can change while the DB is running, though they may immediately affect new queries or sessions. Restart-required parameters introduce disruption risk and need a failover/maintenance window plan.

Do not assume a parameter changed via an admin command persists across restarts. Some DBMSs separate runtime values from persistent configuration files/parameter stores.

### Changing Small Groups at a Time

Do not change 10 parameters simultaneously and try to guess which one helped. Change one variable or tightly coupled group at a time, re-measure, and document. For interdependent parameters, design a test matrix and keep configurations consistent.

### Example: Limiting Statement Timeout in PostgreSQL

You can set a transaction-scoped timeout:

```sql
BEGIN;
SET LOCAL statement_timeout = '2s';

SELECT *
FROM orders
WHERE tenant_id = :tenant_id;
COMMIT;
```

`SET LOCAL` applies only to the current transaction and automatically expires when the transaction ends. This lowers the risk of lingering session-state changes for a specific operation. However, the timeout must fit SLAs and actual query runtime; setting it too low can increase errors and retries.

### Example: Changing Instance Parameters

In PostgreSQL, some parameters can be changed via `ALTER SYSTEM` or server configuration, though effect depends on the parameter and reload/restart. In MySQL, `SET GLOBAL` and persistence options vary by version. SQL Server uses `sp_configure`/`RECONFIGURE` for many parameters, some requiring restarts. Oracle uses `ALTER SYSTEM` and `SPFILE`/`PFILE` depending on parameter scope.

These admin commands are not interchangeable. The change record must log the exact DBMS command, runtime value, persistent value, scope, and restoration procedure.

## 11. Evaluating Configuration Impact on Workloads

### Memory

Increasing memory for sorts/hashes or buffer caches can reduce I/O, yet total memory must be calculated against concurrency and concurrent allocations. A per-query parameter like PostgreSQL's `work_mem` is not a fixed instance-wide budget; multiple sort/hash nodes and multiple sessions can allocate it simultaneously.

Evaluate:

- Resident and peak memory.
- Swap/page faults.
- Sort/hash spills.
- Buffer hits and evictions.
- Memory grant waits or pressure.
- Concurrent query count.

### Parallelism

Increasing parallelism can shorten a heavy query while consuming more workers and CPU. Evaluate mixed-workload throughput, worker queues, CPU saturation, and p99 of small requests.

### Connection Limits

Increasing `max_connections` does not increase DB capacity. More sessions can increase memory usage, context switching, lock contention, and concurrent queries. Inspect connection pools, queues, and active DB sessions before changing it.

### Timeouts

Overly long timeouts hold connections and workers during DB congestion. Overly short timeouts trigger errors and retries. Configure layered timeouts: acquire, statement, transaction, and request; propagate deadlines to the DB and ensure retries stay within the overall deadline.

### Durability and Commits

Changing synchronous commit, flush policies, or log durability can alter latency while also changing crash-recovery data protection. Never relax durability solely to boost benchmarks without explicit approval on RPO and acceptable data loss.

## 12. Schema Migrations Compatible with Multiple Application Versions

Schema changes are often deployed while multiple application versions run concurrently during rolling deployments. The expand-contract strategy reduces the risk of old application code breaking on new schemas.

### Expand

Add new structures compatibly:

- Add nullable columns or columns with appropriate defaults.
- Create new tables/indexes.
- Add constraints in a deferred-validation mode if supported by the DBMS.
- Keep old columns and read paths intact.

### Migrate

- Deploy application code capable of reading/writing the new structure.
- Backfill data in checkpointed batches.
- Optionally dual-write temporarily if consistency and idempotency are guaranteed.
- Reconcile old and new data.
- Monitor lag and errors.

### Switch

- Shift the read path to the new structure via feature flag or canary.
- Compare results and metrics.
- Gradually ramp traffic.
- Retain the ability to switch back to the old read path during validation.

### Contract

Only after all application versions and jobs have stopped using the old structure:

- Stop writing to old columns/tables.
- Confirm no queries still depend on them.
- Drop old columns/indexes/tables in a separate change.
- Retain backups/retention per policy.

Do not bundle expand, backfill, switch, and drop into a single hard-to-rollback deployment. Separating steps keeps each phase observable and stoppable.

### Column Rename Example

Instead of renaming a column immediately while old application instances are running:

1. Add the new column.
2. Deploy code that writes both columns or uses a compatibility layer.
3. Backfill the new column from the old column in batches.
4. Reconcile data.
5. Switch the read path to the new column.
6. Stop writing to the old column.
7. Confirm no legacy clients remain.
8. Drop the old column in a separate change.

Dual-writing can drift if one column succeeds and the other fails. Use a single DB transaction or an outbox/reconciliation process if writing across systems.

## 13. Controlled Data Backfills and Migrations

Backfills can read/write millions of records. Never run a massive `UPDATE` without evaluating logs, locks, and replicas:

```sql
UPDATE orders
SET normalized_code = LOWER(TRIM(external_code))
WHERE normalized_code IS NULL;
```

For large tables, batch by a stable key:

```sql
UPDATE orders
SET normalized_code = LOWER(TRIM(external_code))
WHERE order_id > :last_id
  AND order_id <= :next_id
  AND normalized_code IS NULL;
```

Examples must be adapted to your DBMS, keys, and data. If records are updated concurrently, `AND normalized_code IS NULL` helps avoid overwriting values written by the new application. Verify idempotency and checkpointing.

### Throttling Backfills

- Start with small batch sizes.
- Limit workers/concurrency.
- Commit per batch.
- Monitor WAL/redo/transaction logs and replica lag.
- Throttle down if online workloads degrade.
- Avoid overlapping with backups, index builds, or heavy maintenance.
- Save checkpoints with each batch or maintain resumable state.

### Verifying Backfills

Check:

- Remaining missing rows.
- Counts by partition/tenant.
- NULLs and duplicates.
- Checksums or key-based reconciliation.
- Business invariants.
- Whether new queries return equivalent results.

Do not mark a migration complete merely because the job exited with code 0. Verify both data and metrics.

## 14. Rollback Plans by Change Type

A rollback plan must be concrete and executable.

| Change | Rollback Path | Checks Required |
|---|---|---|
| SQL in application | Revert release/feature flag to old query | Schema and data remain compatible |
| New index | Drop index if safe | Locks, drop duration, dependent constraints and queries |
| Dropped old index | Recreate or restore from DDL | Build duration and I/O load |
| Dynamic parameter | Restore saved previous value | Runtime/persistent values and session impact |
| Restart-required parameter | Restore config and restart/failover | Downtime, cluster consistency |
| Additive column/table | App reverts to old path; keep new schema temporarily | Old code compatible with expanded schema |
| Additive backfill | Stop job, keep backfilled data | Idempotent resumability or cleanup of written rows |
| Lossy/data rewrite | Restore/point-in-time recovery or compensating migration | RPO/RTO, log retention, and post-point data |
| Routing/pool | Shift traffic back to old pool/route | Session affinity and connection draining |

### Rollback vs. Roll-Forward

Rollback returns the system to a prior state. Roll-forward fixes an issue with a new change while preserving current data. For large data migrations or additive schemas, roll-forward is often safer when rolling back would discard newly written data.

For example, if a new column has already received valid data, do not immediately drop the column just to revert the application. Switch the application read path back to the old column, keep both synchronized, investigate, and fix forward.

### Distinguishing Code Rollback from Data Rollback

Reverting application code does not automatically undo DDL or written data. A release can be rolled back while the schema remains at the new version. This is why migrations must remain backward-compatible during rolling deployments.

### Never Run Down Migrations Blindly

Down migrations can:

- Drop newly written data.
- Truncate precision when reverting types.
- Cause heavy locks/rewrites.
- Fail to restore overwritten previous values.
- Violate foreign keys or uniqueness.

Review a down migration as an independent change. If safe reversal is not possible, state that explicitly and prepare a roll-forward/restore plan.

## 15. Defining Rollback Triggers Before Rollout

A rollback trigger is an observable condition requiring the rollout to pause or revert. Examples:

- p95/p99 breaching SLO for a defined duration.
- Error rate exceeding threshold.
- Deadlocks/lock timeouts exceeding baseline.
- CPU, I/O latency, or memory pressure exceeding budget.
- Continuously rising connection pool waits.
- Replica lag exceeding threshold or failing to catch up.
- Transaction log/WAL/redo nearing capacity or surging abnormally.
- Query plan regression significantly increasing DB time.
- Incorrect query results, missing rows, or invariant violations.
- Legacy application incompatibility with the schema.

### Triggers Must Specify Duration and Scope

A 5-second spike may be noise; p99 elevated continuously for 10 minutes is likely an issue. Specify:

- Metric and measurement source.
- Threshold.
- Evaluation window.
- Consecutive breaches required.
- Blast radius (system-wide, tenant, query class).
- Authorized decision-maker.
- Automated vs. manual action.

Do not use a single CPU threshold to roll back every change. CPU may tick up slightly while latency and errors remain healthy; conversely, lock waits can cause an outage while CPU is low.

### Correctness Triggers Always Take Priority

If data corruption, tenant isolation violations, unwanted duplicates, or lost transactions are detected, halt the rollout immediately per incident procedure. Do not wait out a latency evaluation window.

## 16. Canaries and Phased Rollouts

Canaries limit initial blast radius so you can observe behavior before expanding.

A rollout can be phased:

1. Development/test: verify syntax, correctness, and plans.
2. Staging: run production-like workloads, check locks and logs.
3. One replica or a suitable shard/tenant: test in an isolated scope.
4. Small traffic percentage: e.g., 1–5%, if architecture supports it.
5. Gradual ramp: 10%, 25%, 50%, 100% across observation windows.
6. Post-rollout monitoring: confirm stability across a full workload cycle.

Percentages and timings are examples. Database-wide DDL changes may not support per-request canaries; in that case, canary via a shard, tenant, replica, or representative environment.

### Do Not Ramp Traffic Without Sufficient Data

Each stage needs enough requests to evaluate latency percentiles and errors. For hourly/daily workloads, canary windows must span relevant cycles. Do not jump to 100% simply because the first 100 requests succeeded.

### Feature Flags for SQL Paths

Feature flags can toggle between old/new queries by tenant or traffic share. Ensure:

- Safe default flag value.
- Rapid toggle-back capability.
- Identical semantics across both query paths.
- No duplicate writes.
- Metrics split by flag/version.
- Flags are cleaned up once rollout completes.

## 17. Monitoring During and After Changes

Dashboards must be ready before deployment. Monitor both target query metrics and system-wide guardrails.

### Query Metrics

- Calls and total DB time.
- Mean/p50/p95/p99 latency.
- Rows returned/affected.
- Logical/physical reads.
- Plan ID/fingerprint and plan changes.
- Sort/hash spills.
- Errors, timeouts, and retries.

### Database and Host Metrics

- CPU, memory, swap, and I/O latency.
- Buffer cache hits/evictions.
- Lock waits, deadlocks, and transaction age.
- Active/idle sessions and pool waits.
- WAL/redo/undo/log generation and flush latency.
- Checkpoints, vacuum/purge, and statistics.
- Replica send/receive/apply lag.
- Free disk and temporary space.

### Application Metrics

- Request rate and success rate.
- End-to-end p50/p95/p99.
- Queue depth and worker saturation.
- Connection acquisition/hold time.
- Timeout and retry counts.
- Canary cohort vs. control cohort.

### Comparing Against Baseline

Use the same time window and workload classification. If post-change traffic doubles, do not compare raw query counts without normalizing per request or transaction. Record both ratios and absolute totals to avoid misleading conclusions.

## 18. Post-Deployment Verification

After a change, verify across three layers:

### 1. Technical State

- Migration completed.
- Index is valid/visible/usable per the DBMS.
- Runtime and persistent configs match target values.
- Replicas have applied changes or caught up.
- No stalled DDL or background jobs remain.

### 2. Correctness

- New queries return expected results per business rules.
- Counts/checksums or invariants match expectations.
- Unique/FK/check constraints remain intact.
- Tenant/security filters still apply.
- Transactions commit/roll back properly.

### 3. Performance

- Target metrics improved per hypothesis.
- Guardrails remain within thresholds.
- Other workloads show no regression.
- Index write overhead and storage usage are acceptable.
- No sustained replication backlog.
- Results remain stable across the observation window.

### Verifying Index Usage

An index existing does not mean the optimizer will choose it. Check plans using representative parameters. If the optimizer still chooses a scan, that may be rational due to selectivity or table size; do not force index usage just to prove DDL had an effect.

### Verifying Configuration Took Effect

Read back both runtime and persistent values per DBMS. Some parameters apply only to new sessions; some require reload/restart; some can be overwritten by configuration management. Verify across all relevant nodes.

## 19. Handling a Change That Causes Regression

When metrics breach thresholds:

1. Halt further rollout and close feature flags if applicable.
2. Identify the affected cohort/tenant/query scope.
3. Compare metrics against baseline at equivalent load.
4. Check plans, statistics, locks, I/O, memory, logs, and pools.
5. Decide between rollback and roll-forward based on data compatibility.
6. Execute the prepared action; do not improvise unreviewed down migrations.
7. Verify system stability and data correctness.
8. Record the timeline, metrics, and confirmed root cause.

### Example: Index Build Increasing Latency

If an online index build drives up I/O and API p99 breaches thresholds:

- Pause any subsequent index builds.
- Check build progress, disk, I/O queues, and query latency.
- If the build can be safely canceled per the DBMS, evaluate impact and post-cancel index state.
- If the build already finished, decide whether to keep or drop based on write/read trade-offs; dropping can also consume resources/locks.
- Wait for I/O and replication to stabilize before proceeding.

Never assume immediate cancellation has zero impact. An aborted build may leave an invalid index or require cleanup.

### Example: Memory Parameter Causing Pressure

If increasing memory grants causes concurrent queries to consume too much RAM:

- Halt config rollout or reduce concurrency.
- Restore the saved value if the parameter is dynamic.
- If a restart is required, follow the approved restart/failover procedure.
- Monitor swap, memory grants, spills, and p99 post-recovery.
- Confirm configuration management does not overwrite back to the new value.

### Example: New SQL Returning Wrong Results

If a new query omits a tenant predicate or duplicates rows via a join:

- Disable the new query path immediately.
- Revert to the old query if schema-compatible.
- Identify which data was written under the faulty logic.
- Reconcile and run a controlled corrective migration.
- Add correctness tests before re-enabling.

Fast performance never compensates for corrupted data or broken access control.

## 20. DBMS-Specific DDL and Config Rollback Nuances

### PostgreSQL

Many PostgreSQL DDL statements can run inside a transaction, but not all. `CREATE INDEX CONCURRENTLY` and `DROP INDEX CONCURRENTLY` cannot run inside a standard transaction block. Thus, you cannot always wrap DDL and application state changes in a single transaction.

Rolling back a new index usually means dropping it, but choose the right drop mode and check locks. If a concurrent build fails, check index validity before retrying. For schema migrations modifying data, transaction rollback only undoes changes inside that transaction; external side effects and non-transactional operations require separate handling.

### MySQL

Many DDL operations trigger an implicit commit; never assume `ROLLBACK` will undo `ALTER TABLE` or `CREATE INDEX`. Online DDL has limits by operation/engine/version and may still acquire metadata locks. Rollback usually requires a reverse DDL statement, consuming time and resources.

If using `gh-ost` or `pt-online-schema-change`, the rollback plan must account for shadow tables, triggers, replication, cutover, and cleanup per tool/version. Never run concurrent schema migrations on the same table without evaluating metadata locks and replicas.

### SQL Server

Some DDL can execute inside a transaction, though rollback capability and log cost depend on the operation. Online/resumable index operations have their own states and syntax. When aborting or pausing, inspect operation state and cleanup; never assume canceling immediately frees all resources.

Config changes via `sp_configure` have distinct runtime/persistent behavior. Record previous values, run `RECONFIGURE` properly, and check which parameters require a restart.

### Oracle

Oracle DDL typically issues implicit commits before and after execution per Oracle semantics. Do not rely on `ROLLBACK` to undo `CREATE`/`ALTER`/`DROP`. DDL rollback usually involves compensating DDL, restore, or flashback/point-in-time recovery depending on change type and configuration.

For online indexes, check index state and DDL locks. Parameter changes may target memory, `SPFILE`, or `PFILE`; know the scope and persistence across restarts.

## 21. Complete Change Plan Example: Adding an Index for a Hot Query

### Context

The per-tenant order lookup API has a p95 of 280 ms at peak hours. The current plan reads many rows, then filters and sorts. Hypothesis: a composite index on `(tenant_id, created_at DESC)` reduces logical reads and sort work.

### Pre-Change

- Record query fingerprint, p50/p95/p99, and throughput.
- Save execution plan, actual rows, logical reads, and sort spills.
- Check existing indexes and constraints.
- Measure insert/update latency on `orders`.
- Estimate index size and disk headroom.
- Check replica lag, backup windows, and DDL locks.
- Prepare DBMS-appropriate concurrent/online DDL.
- Prepare the `DROP INDEX` statement and failure handling steps.

### Rollout

1. Pick a low-traffic window or a period with ample headroom.
2. Run the verified online DDL mechanism.
3. Monitor build progress, CPU, I/O, logs, disk, and locks.
4. Verify the index is valid.
5. Test queries across multiple tenants/parameter classes.
6. Enable the target query path or workload in canary.
7. Monitor read latency, write latency, errors, and replicas.
8. Gradually expand scope as thresholds hold.

### Rollback Triggers

- API p99 increases more than 15% over baseline for 10 minutes at comparable load.
- Error rate exceeds 0.1%.
- Replica lag exceeds 5 seconds and does not recover.
- Disk headroom drops below operational threshold.
- Write latency rises above SLO.
- Incorrect query results or plan regressions impacting other workloads.

Thresholds are examples to be replaced with actual SLOs.

### Rollback

- If the new query path is the cause, disable the feature flag and revert to the old SQL.
- If the index build is still running, abort using the DBMS mechanism and verify status.
- If the index finished building but causes unacceptable write/storage regression, drop it via the reviewed procedure.
- If dropping carries lock/load risk, schedule a safe window and avoid running alongside another incident.

### Post-Deployment

- Compare plans and metrics at equivalent workload.
- Confirm target p95 improved.
- Confirm p99, write latency, errors, CPU/I/O, and replication stay within guardrails.
- Monitor across a full business cycle.
- Update the change record with results, decision to keep the index, and rationale.

## 22. Change Plan Example: Modifying Memory Configuration

### Context

A reporting workload exhibits sort/hash spills to disk. The team wants to increase per-operation memory to reduce spills.

### Pre-Analysis

- Identify query fingerprints causing spills and concurrent operation counts.
- Measure current memory grant/`work_mem`, peak memory, and swap.
- Check the number of sort/hash nodes per query.
- Estimate total memory under high-concurrency scenarios.
- Determine parameter scope (session/database/instance) and dynamic vs. restart behavior.
- Select a test group of reports or sessions if possible.

### Rollout

1. Test on staging with mixed workloads.
2. Apply at the narrowest scope that satisfies the goal.
3. Canary on one group of reports or connections.
4. Monitor spills, memory pressure, swap, CPU, and API p99.
5. Expand scope gradually if memory headroom stays safe.

### Rollback

- Restore the old value at the exact scope.
- If a restart is required, follow the approved restart/failover procedure.
- Verify both runtime and persistent configurations.
- Check whether existing sessions retain old or new values.

Do not raise memory for all queries if only one report needs extra resources. Broad configuration increases can reduce aggregate capacity when concurrency climbs.

## 23. Scheduled Change Management and Operational Coordination

Database changes can conflict with other activities:

- Backups/restores.
- Index rebuilds or statistics updates.
- Vacuum/purge and checkpoints.
- ETL, import/export, and retention jobs.
- Replication maintenance or failovers.
- Application deployments and schema migrations.

A change calendar helps prevent overlapping heavy operations. However, a low-traffic window does not automatically mean safe; backups or batch jobs may be saturating I/O.

### Change Freezes and Emergency Changes

During high-risk periods, non-essential changes may be restricted. Emergency changes follow an expedited process yet must still include:

- Objective and evidence.
- Blast radius.
- Accountable owner.
- Stop conditions.
- Recovery method.
- Post-change verification record.

Never skip a rollback plan simply because a change is labeled urgent.

### Role Separation

- Proposer: defines the problem, hypothesis, and metrics.
- DB reviewer: evaluates SQL, plans, DDL, locks, and logs.
- Operator: executes commands and monitors.
- Application owner: confirms correctness and compatibility.
- Decision-maker: decides go, stop, rollback, or roll-forward.

For small changes, one person may wear multiple hats, yet accountability must remain clear.

## 24. Common Mistakes

- **Having a rollout plan without a rollback plan:** forcing improvised decisions during an outage.
- **Assuming online DDL is lock-free:** metadata locks and start/end phases can still block.
- **Dropping the old index before validating the new one:** losing a stable access path if the new build fails.
- **Creating indexes without accounting for write overhead:** faster reads yet slower overall workloads.
- **Changing multiple parameters at once:** making it impossible to isolate which change helped or hurt.
- **Raising connection limits to fix pool waits:** worsening DB saturation.
- **Reverting code while ignoring schema/data:** old application versions may fail on new data.
- **Running unrehearsed down migrations:** risking data loss or severe locking.
- **Failing to record old configuration values:** rolling back to wrong values or wrong scopes.
- **Monitoring only CPU:** missing locks, I/O, memory, logs, and replication.
- **Ignoring parameter skew:** new queries work for small tenants but fail for large ones.
- **Missing quantitative rollback triggers:** delaying or creating inconsistent stop decisions.
- **Continuing rollout with missing telemetry:** lacking evidence to assess safety.
- **Skipping post-change verification:** leaving invalid indexes, unapplied configs, or lagging replicas unnoticed.
- **Assuming rollback is always safe:** drop/rebuild or restore operations can cause fresh load and downtime.

## 25. Change Management Checklist

| Item | Verification Question |
|---|---|
| Objective | Are the problem, hypothesis, and success thresholds quantified? |
| Scope | Are affected queries, tables, indexes, nodes, tenants, and apps identified? |
| Correctness | Have outputs and invariants been compared and verified? |
| Baseline | Are pre-change plans, latency, throughput, errors, and resource metrics recorded? |
| Compatibility | Are running application versions and jobs schema-compatible? |
| DDL | Is online/concurrent support verified for the exact DBMS version? |
| Locks | Are lock modes, metadata locks, timeouts, and blockers known? |
| Capacity | Is there disk, memory, I/O, log, and replica headroom? |
| Config | Are scope, dynamic/static, runtime/persistent behavior, and prior values known? |
| Rollout | Is there an appropriate canary, feature flag, shard, or tenant cohort? |
| Rollback | Are actions, duration, dependencies, and executors defined? |
| Triggers | Are p95/p99, error, lock, I/O, log, and lag thresholds set? |
| Monitoring | Are dashboards/alerts and query fingerprints ready? |
| Verification | Have DDL state, plans, data, and performance been verified? |
| Record | Are Change ID, timeline, outcomes, and final decisions logged? |

## 26. Decision-Making Principles

SQL, index, and database configuration changes must begin from a measurable problem and a testable hypothesis. Before rollout, evaluate correctness, execution plans, mixed workloads, locks, logs, memory, I/O, replication, and cross-version application compatibility.

Record pre-change state, verify operational prerequisites, roll out in phases, and define metric-based rollback triggers. For schema or data changes that are hard to reverse, use expand-migrate-switch-contract and consider roll-forward rather than forcing a rollback that loses new data. For online DDL, verify exact DBMS/version support and keep monitoring locks, I/O, logs, and disk space.

Post-deployment, verify technical state, correctness, and workload-wide performance. Close a change only when target metrics improve, guardrails hold steady, data is accurate, and the rollback plan is no longer needed. The change record must preserve evidence and outcomes so future tuning efforts learn from real data.
