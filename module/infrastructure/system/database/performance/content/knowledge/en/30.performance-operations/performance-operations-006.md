# Upgrading the DBMS or Driver and Testing for Plan Regressions

Upgrading a database management system (DBMS) or JDBC driver can deliver security patches, bug fixes, new features, and performance improvements. However, the exact same SQL statement can be planned differently by the optimizer after an upgrade. A new driver can also alter data type binding, server-side prepare usage, batching, ResultSet fetching, or timeout management. A change considered compatible at the connection level can still raise latency, increase CPU usage, or cause queries to pick worse access paths.

Within **DATABASE_PERFORMANCE**, performance operations must rely on load measurement, execution plans, statistics, and data access mechanics. Therefore, DBMS or driver upgrades require a pre-change baseline, a representative query suite, plan regression testing, and post-rollout monitoring. The objective is to confirm the new version behaves correctly under real workloads, sustains SLOs, and avoids regressions in CPU, I/O, locks, memory, or throughput.

This lesson covers the differences between DBMS and JDBC driver upgrades, why execution plans change, how to capture baselines, plan and runtime validation, driver testing, phased rollouts, regression triage, and rollback preparation for PostgreSQL, MySQL InnoDB, and SQL Server.

## 1. Distinguishing DBMS Upgrades from JDBC Driver Upgrades

The DBMS and the JDBC driver sit at two distinct layers of the data access path.

~~~text
Java application
      |
      v
JDBC driver
      |
      | protocol, bind, prepare, fetch, timeout
      v
Database server
      |
      | parse, optimize, execute, lock, buffer, storage
      v
Data files / transaction log
~~~

### DBMS Upgrade

A server upgrade can alter:

- Parser, optimizer, and cost model.
- Cardinality estimation, histograms, and statistics.
- Access paths, join ordering, join algorithms, and parallel execution.
- Plan cache and prepared statement management.
- Transactions, locking, MVCC, and concurrency control.
- Buffers/caches, memory grants, sorting/hashing, and temp I/O.
- WAL/redo/logs, checkpoints, and recovery.
- System catalogs, data types, collations, and SQL behavior.
- Protocol, authentication, TLS, replication, and monitoring views.

A major upgrade typically has broader impact than a minor/patch upgrade, yet never assume a patch upgrade cannot change behavior. Read the release notes, upgrade notes, and compatibility notes for the exact version.

### JDBC Driver Upgrade

The driver bridges the Java application and the database protocol. A new driver can change:

- Java-to-SQL type mappings.
- Binding of NULL, date/time, decimal, UUID, JSON, or binary values.
- Server-side prepares and thresholds for switching from client-side to server-side prepare.
- Statement caches, parameter metadata, and plan reuse.
- Batch execution or rewriting batches into multi-row statements.
- Fetch size, cursors, and streaming ResultSets.
- Query cancellation, socket timeouts, and network timeouts.
- Connection establishment, TLS, authentication, and failover.
- Handling of warnings, exceptions, generated keys, and update counts.

A driver upgrade does not alter the database optimizer directly, yet it can send different parameter types, SQL shapes, or protocol messages to the server. That can result in a different plan or cause the application to make extra round trips.

### Both Upgrades Can Interact

If you upgrade the DBMS and JDBC driver simultaneously, attributing a performance change becomes difficult. When possible, test each change independently:

1. New DBMS with the existing supported driver.
2. New driver with the existing DBMS.
3. The target production DBMS + driver combination.

Some driver versions do not support older servers, or newer servers require a minimum driver version. Check the vendor compatibility matrix before splitting tests.

## 2. Why Can Execution Plans Change After an Upgrade?

The optimizer selects plans based on SQL, schema, indexes, statistics, configuration, parameters, and engine version. When any of these inputs shifts, the plan can change.

### Optimizer or Cost Model Changes

A new version may:

- Estimate cardinality differently.
- Choose a different join order.
- Choose Nested Loop over Hash Join or vice versa.
- Choose an index scan over a table scan.
- Change parallelism decisions.
- Alter memory grants or sort/hash strategies.
- Apply new query transformations or rewrites.

A new plan may perform better for one data subset and worse for another set of parameters. Do not evaluate solely by whether the plan tree changed; inspect runtime on a representative workload.

### Statistics Changes

An upgrade can trigger or create an opportunity to refresh statistics. After a restore, migration, or bulk load, statistics may differ in recency, sampling, histograms, or metadata. The optimizer relies on statistics to estimate row counts and pick access paths.

If statistics are missing or unrepresentative, the new plan may pick more expensive scans, joins, or sorts. Conversely, fresher and more accurate statistics can markedly improve plans.

### Plan Cache Rebuilding

After a restart, upgrade, or config change, the plan cache may be empty or contain newly compiled plans. Performance right after cutover may differ while the cache is cold. Never compare a cold-cache run against a warm-cache baseline and conclude an optimizer regression occurred.

Plan caches can also be invalidated or recompiled due to schema, statistics, compatibility setting, or metadata changes.

### Parameter Type and Prepare Behavior Changes

A new driver might bind integers as BIGINT instead of INTEGER, send strings with different lengths/collations, or change how prepared statements are sent. Implicit conversions can disqualify an index seek.

Prepared statements may also switch between custom plans and generic plans depending on the engine. If parameter distributions are skewed, a single shared generic plan may not fit all values.

### Configuration and Environment Differences

Plans can diverge due to:

- Compatibility level or optimizer feature settings.
- Parallelism settings.
- Memory limits or resource groups.
- Collation, timezone, or SQL mode.
- Missing, altered, or unbuilt indexes.
- Different hardware, storage latency, or CPU quotas.
- Changes in partition count, schema, or data distribution.

When testing for regressions, document these differences so you do not blame the DBMS version when the environment changed.

## 3. Understanding Plan Regressions

A plan regression happens when a change in environment, version, statistics, or execution mechanism causes a query to adopt a less efficient plan under real workloads.

Common symptoms:

- Query p95/p99 latency increases after cutover.
- CPU or logical reads rise despite a similar query mix.
- A query fingerprint shows markedly higher elapsed/worker time.
- Estimated rows diverge farther from actual rows than before.
- Index seeks turn into unjustified scans.
- Nested Loops show sharply higher loop counts.
- Sort/hash spills appear or increase.
- Parallel plans allocate many workers without throughput gains.
- Planning/compile time increases.
- Certain parameter values run much slower than others.

### A Different Plan Does Not Equal a Regression

A new plan may use different operators yet run faster. For example, the optimizer picking a sequential scan over an index lookup when most of the table must be read can be the right choice.

Classify something as a regression only when runtime evidence shows performance goals worsened under comparable conditions: latency, CPU, I/O, memory, locks, or throughput.

### Regressions Can Affect Only a Subset of Parameters

A query for a small tenant may become faster while a large tenant becomes slower; rare statuses may improve while common statuses degrade. Test across multiple parameter cohorts and skewed data, not just a single sample value.

## 4. Building a Pre-Upgrade Baseline

A baseline is the reference dataset for before/after comparisons. Without a baseline, operations teams struggle to determine which change caused a regression and its severity.

### System-Level Baseline

Record:

- DBMS product, edition, version, build, and patch level.
- JDBC driver name, version, and relevant URL properties.
- Java runtime, framework, ORM, and connection pool versions.
- CPU quota/cores, RAM, storage class, and network topology.
- Connection pool size, active/idle/pending counts, and timeouts.
- Key database configuration settings.
- Schema, indexes, partitions, and compatibility settings.
- Statistics collection timestamps and plan cache state.

Never log passwords, tokens, or credentials in baseline reports. Connection URLs can contain sensitive details; mask them before saving.

### Workload Baseline

Select a workload representing:

- Short transactional reads.
- Transactional writes and commits.
- Multi-table joins.
- Reporting/aggregations.
- Queries with rare and common parameter values.
- Batch inserts/updates.
- Large result-set and streaming queries.
- Queries experiencing transaction/lock contention.

Record request rate, QPS/TPS, concurrency, read/write ratio, data sizes, batch schedules, and background jobs.

### Performance Baseline

Metrics to capture:

| Category | Metrics |
|---|---|
| Application | p50/p95/p99, error rate, timeouts, throughput |
| JDBC | connection acquisition, execute, fetch, batch duration |
| Database | CPU, active sessions, query count, worker/CPU time |
| Query | calls, total/average time, rows, logical reads/buffers |
| Plan | plan shape/hash if available, estimated/actual rows, loops, spills |
| I/O | physical reads/writes, latency, IOPS, throughput |
| Transaction | commit latency, lock waits, deadlocks, rollbacks |
| Memory | buffer/cache hits, memory grants, temp usage |
| Operations | replication lag, checkpoints, backups, maintenance activity |

Sample over a window long enough to cover load cycles. Record counter reset timestamps and delta calculation methods; cumulative counters cannot be compared directly across different uptimes or durations.

## 5. Selecting Representative Queries and a Regression Test Suite

You do not need to test every SQL statement with equal priority. Select queries with high SLO impact that represent all access patterns.

### Selecting by Contribution

Prioritize:

- Queries with high total CPU or worker time.
- Queries with high total elapsed time.
- Very frequently called queries.
- Queries with high p95/p99 latency.
- Queries with high logical reads or rows examined.
- Queries serving critical business transactions.
- Parameter-sensitive queries or queries whose plans change frequently.

An infrequently executed payment confirmation query may matter more than a scheduled reporting query. Combine resource cost with business criticality.

### Saving SQL Shapes and Parameter Sets

For each query, store:

- SQL fingerprint or digest.
- SQL text with sensitive data masked.
- Data type of each bind parameter.
- Representative parameter groups: small/large, rare/common, small/large tenant.
- Expected outputs or business invariants.
- Pre-upgrade execution plan.
- Runtime metrics and cache conditions.
- Relevant transaction isolation and session settings.

Avoid storing unnecessary sensitive values. Synthetic or anonymized test datasets can be used.

### Ensuring Test Data Is Representative

Too small a dataset can cause the optimizer to choose different plans than production. A dataset without skew misses parameter-sensitive plans. Preserve data distributions, NULL ratios, cardinalities, string lengths, and indexes as needed.

## 6. Comparing Execution Plans Properly

Plans contain many version- and environment-dependent fields. Focus comparisons on structural shape and actual cost.

### Components to Compare

- Access paths: table scan, index scan, seek, bitmap, or partition scan.
- Join order and join algorithms.
- Estimated rows vs. actual rows.
- Loop counts per operator.
- Sorts/hashes and spills.
- Memory grants or work memory.
- Parallel workers and exchanges.
- Predicate pushdown and partition pruning.
- Logical reads/buffers and physical reads.
- CPU/worker time and elapsed time.

### Do Not Compare Cost Estimates Across Versions as Absolute Measurements

Optimizer cost is an internal estimate used to pick a plan. Cost units and formulas can change across versions or configurations. Never conclude a new plan is slower solely because its cost estimate is higher.

Use actual runtime, CPU, I/O, and latency under identical workloads. Estimated cost remains useful for understanding optimizer choices within a specific environment.

### Plan Hash and Plan Shape

Some engines expose a plan hash or query plan identifier. A changed hash signals a different plan, not whether the new plan is better or worse. Conversely, an identical plan hash does not guarantee identical runtime if data, cache, storage, or concurrency changed.

Use plan hashes to detect changes, then inspect plan details and runtime metrics.

## 7. Checking Common Regression Root Causes

### Changed Cardinality Estimation

Compare estimated rows vs. actual rows at key operators. Large discrepancies can stem from statistics, data skew, column correlations, or parameter values. Update statistics only when evidence shows stats are unrepresentative; running analyze can also cause the optimizer to pick new plans, so re-benchmark afterward.

### Indexes Not Used as Before

Check:

- Do bind types match column types?
- Are there implicit conversions on indexed columns?
- Did collation or case sensitivity change?
- Are predicates still SARGable?
- Does the index exist, remain valid, and get considered by the optimizer?
- Are index statistics up to date?
- Is the parameter value selective enough to favor an index?

Never force the optimizer to use an index just because the old plan did. A scan can be superior when a high percentage of rows matches.

### Changed Join Order or Join Algorithm

A new join order can inflate intermediate results dramatically. Inspect actual rows between operators, loop counts, memory, and spills. A bad cardinality estimate early in the tree can cascade through the entire plan.

### Changed Parallelism

New versions may alter thresholds for parallel plans or worker counts. Measure total CPU, elapsed time, throughput, and side effects on concurrent queries. One query sped up by parallelism can starve OLTP of CPU.

### Plan Cache or Parameter Sensitivity

Inspect which parameters compiled the cached plan, how it is reused, and whether multiple plan variants exist. Never test with only a single parameter set post-upgrade. Check custom/generic plan behavior, parameter sniffing, or parameter-sensitive plan features per engine.

### Increased Parse/Compile Overhead

If distinct SQL texts or prepare counts climb, planning CPU can increase even when individual query plans stay identical. Check query fingerprints, `PreparedStatement` lifecycle, driver statement caches, and SQL generators.

## 8. Checking the JDBC Driver Post-Upgrade

Driver regressions can occur even with an unchanged DBMS. Inspect behaviors at the JDBC layer.

### Driver and Server Information

The application can log version details at startup:

~~~java
try (Connection connection = dataSource.getConnection()) {
    DatabaseMetaData meta = connection.getMetaData();

    logger.info("DB product: {} {}",
        meta.getDatabaseProductName(),
        meta.getDatabaseProductVersion());

    logger.info("JDBC driver: {} {}",
        meta.getDriverName(),
        meta.getDriverVersion());
}
~~~

Do not log URLs with credentials or secret connection properties. Log versions once at startup or during diagnostics—not on every request.

### Bind Parameters and Data Types

Check whether the new driver alters:

- `setObject` mappings.
- `setNull` type inference.
- `BigDecimal` precision/scale.
- Timestamp/timezone conversions.
- UUID, JSON, array, and binary mappings.
- String lengths, national characters, and collation behavior.

A change in bind type can trigger implicit conversions or skew selectivity estimates. Inspect parameter metadata types and server-side plans.

### Server-Side Prepares and Statement Caches

Some drivers switch to server-side prepares after an execution threshold, cache statements per physical connection, or change statement closing behavior. Review driver documentation and settings.

Check:

- Server-side prepared statement counts.
- Plan reuse and plan variants.
- Parse/prepare counts.
- Statement cache hit/miss ratios if exposed.
- Open cursors and resource usage.
- State after connections return to the pool.

Do not blindly enable an oversized statement cache. Overly large caches can increase server memory, open cursors, and churn when SQL shapes vary widely.

### Batch Execution

Drivers may support rewriting batches into multi-row inserts or using wire batch protocols. Check:

- Network round trips.
- Rows per batch.
- Update counts.
- Generated keys.
- `BatchUpdateException` handling.
- Transaction boundaries and rollback semantics.
- Packet sizes and bind parameter limits.

Never assume batches share identical behavior or atomicity across driver versions.

### Fetch Size and Streaming

Check whether the driver altered how `setFetchSize`, cursor modes, or buffering are interpreted. Measure heap allocation, GC activity, network round trips, and ResultSet consumption time.

A new driver may buffer more rows for higher throughput at the cost of heap pressure, or use server cursors that hold transactions/connections open longer.

### Timeouts, Cancellation, and Failover

Test query timeouts, socket timeouts, network timeouts, statement cancellation, connection validation, and failover. When a timeout fires, verify the server cancels the statement and rolls back the transaction. Dropping a connection during commit can leave uncertain outcomes; applications need idempotency or status reconciliation.

## 9. Pre-Upgrade Compatibility Matrix

Before rollout, build a component matrix:

| Component | Must Confirm |
|---|---|
| DBMS version/build | Supported upgrade path, release notes, breaking changes |
| JDBC driver | Server version support, JDK, protocol, and authentication |
| Java runtime | JDK version supported by driver/framework |
| ORM/framework | Dialect, SQL generation, type mapping, and transaction behavior |
| Connection pool | Driver integration, state reset, timeouts, and statement cache |
| Migration tool | Support for new version metadata/catalog and DDL |
| Monitoring/backup | Supported drivers/APIs, catalog views, and formats |
| Replication/HA | Version compatibility, failover, and upgrade topology |

Consult vendor support matrices and specific release notes. Never infer compatibility simply because the app compiles or a connection test succeeds.

### Distinguishing Compatibility Types from Performance Compatibility

- **Functional compatibility:** connections, queries, and transactions still execute correctly.
- **Protocol compatibility:** driver and server communicate properly.
- **Performance compatibility:** latency, throughput, CPU, I/O, and plans stay within targets.
- **Operational compatibility:** backups, monitoring, failover, migrations, and rollback work.

A smoke test only demonstrates partial functional compatibility. It is insufficient to prove performance compatibility.

## 10. PostgreSQL: Post-Major/Minor Upgrade Checks

PostgreSQL has distinct upgrade procedures for major vs. minor versions. Minor upgrades generally preserve on-disk data compatibility within the same major line per release policy; major upgrades may require dedicated procedures like `pg_upgrade` or logical replication. Follow exact version documentation and verify extension compatibility.

### Post-Upgrade

- Check extensions and versions.
- Check catalogs, collation versions, and related warnings.
- Run `ANALYZE` when needed so the optimizer has representative statistics.
- Check partitioned tables and parent/partition statistics.
- Test prepared statements in fresh sessions.
- Monitor `pg_stat_statements` and wait events.
- Compare `EXPLAIN (ANALYZE, BUFFERS)` for representative queries.

### pg_stat_statements

This extension tracks metrics by query identity such as calls, execution time, rows, and buffer counters. By default, it is not a repository of per-execution plans. Use it to spot queries with changed calls/time/buffers, then capture plans separately via `EXPLAIN` or configured tooling.

Views and columns may change across versions. When upgrading extensions, follow PostgreSQL's extension upgrade workflow.

### Prepared Statements and Generic/Custom Plans

PostgreSQL may choose a custom plan or generic plan for prepared statements per version rules and configuration. When regressions appear only for certain parameter cohorts, inspect the actual session plan and how the driver uses named/unnamed prepared statements. Never assume every JDBC `PreparedStatement` shares the same server-side lifecycle.

## 11. MySQL InnoDB: Post-Upgrade Checks

After a MySQL upgrade, review version-specific upgrade notes, data dictionary, plugins/components, authentication, SQL mode, and optimizer behavior.

### Statistics and Optimizer

- Verify persistent statistics and histograms if used.
- Run `ANALYZE TABLE` when data or statistics need updating.
- Check `EXPLAIN` and `EXPLAIN ANALYZE` where supported.
- Compare join order, access type, estimated rows, and actual rows.
- Inspect optimizer switches and SQL mode.
- Review Performance Schema statement digests and wait/file I/O metrics.

`ANALYZE TABLE` can cause the optimizer to choose different plans. Run it on staging first, capture a baseline, and compare workloads afterward.

### Prepared Statements and Driver

Inspect server-side prepared statement counts, parameter types, cursor/fetch behavior, and batch execution. Behavior depends on Connector/J version and connection properties. Verify with metrics and tests rather than relying on old driver property names.

### Partitions and Indexes

Check partition pruning, index statistics, online DDL behavior, and partitioning limits in the new version. Query plans may shift after optimizer or statistics changes.

## 12. SQL Server: Query Store and Compatibility Level

SQL Server can alter optimizer behavior based on database compatibility level. After upgrading the engine, the compatibility level may remain unchanged or be raised per the upgrade plan. Record before/after values and understand the impact of changing them.

### Query Store

Query Store records queries, plans, and runtime statistics over time. It is a key tool for detecting query/plan regressions post-upgrade.

Compare:

- Query runtime and CPU by time interval.
- Plan IDs and plan changes.
- Logical reads, duration, and execution count.
- Wait statistics if enabled.
- Plan regressions on critical queries.

Query Store can support plan forcing in certain scenarios. Use it only after verifying the old plan remains sound and data/indexes have not changed in ways that make it suboptimal. Plan forcing is a targeted temporary control, not a substitute for root-cause investigation.

### Compatibility Level and Optimizer Features

Raising compatibility level can enable new optimizer behaviors. Test on a database copy with representative workloads before changing production. Use Query Store to compare before/after plans and runtimes.

### Driver and Parameter Behavior

Check whether the new JDBC driver changes parameter metadata, prepared execution, `SET` options, or session settings. Certain `SET` options affect plan cache keys or optimizer behavior. Record actual session settings from application connections.

## 13. Designing a Pre-Cutover Test Matrix

A solid test matrix spans multiple dimensions, not a single query run once.

| Test Dimension | Examples |
|---|---|
| Query class | OLTP read, write, join, report, batch |
| Parameter distribution | Rare/common, small/large tenant, NULL/non-NULL |
| Cache state | Warm cache, controlled cold cache |
| Concurrency | Single session, normal peak, peak + burst |
| Transaction | Autocommit, multi-statement, rollback, long transaction |
| Result size | 1 row, page-sized, large streaming result |
| Driver behavior | Prepared, batch, fetch size, timeout/cancel |
| Failure | Network reset, failover, server restart per test plan |
| Background load | Backup, checkpoint, vacuum/analyze, replication |

Never run destructive tests on production. Test data must be restored or reset cleanly so every comparison runs under equivalent conditions.

### Warm Cache vs. Cold Cache

- Warm cache reflects steady state once the working set is loaded.
- Cold/controlled cache helps expose cache and storage dependencies.

You cannot flush production caches just to benchmark. Cold-cache tests should run in an isolated environment or under controlled procedures.

## 14. Phased Upgrade Process

A safe rollout process can include:

1. **Inventory:** record DBMS, driver, JDK, ORM, pool, extension, and config versions.
2. **Compatibility review:** read release notes, breaking changes, and support matrices.
3. **Baseline:** save workloads, plans, runtime metrics, connection behavior, and SLOs.
4. **Restore staging:** provision a test environment with production-like data shape and statistics.
5. **Upgrade one component:** test DBMS or driver changes independently when feasible.
6. **Functional test:** verify queries, transactions, type mappings, and error handling.
7. **Plan regression test:** compare plans/runtimes across critical queries and parameter cohorts.
8. **Load test:** run representative query mixes with concurrency and bursts.
9. **Operational test:** backups/restores, monitoring, failover, and rollback.
10. **Canary:** route a slice of traffic or subset of instances to the new version.
11. **Observe:** compare metrics against the baseline group over the same timeframe.
12. **Expand:** gradually increase traffic share while metrics stay within thresholds.
13. **Post-cutover:** monitor cache warm-up, plan changes, errors, lag, and background maintenance.
14. **Close:** document outcomes, versions, configs, and accepted exceptions.

### Canaries Need a Control Group

When feasible, run part of the workload on the old group and part on the new group with an equivalent query mix. Compare over the same time window, on equivalent data, and with matching traffic profiles.

If the new group receives large tenants while the old group receives small tenants, results are meaningless. Balance or stratify by workload/parameter distribution.

## 15. Setting Regression Thresholds and Stop Conditions

Thresholds must be defined before rollout based on SLOs and baselines. Illustrative examples:

- Critical query p95 increases over 15% across three consecutive windows.
- CPU/request increases over 20% at equal throughput.
- Logical reads double for a key query fingerprint.
- Errors/timeouts exceed error budget.
- Replication lag exceeds operational limits.
- Deadlocks or lock waits increase significantly.
- A critical query switches to a plan with sharply higher actual rows/loops.

Replace numbers with system-appropriate thresholds. Do not apply one flat percentage to every query; naturally variable queries require evaluation across larger sample sizes and percentiles.

### Stop Conditions

Halt rollout expansion when:

- An SLO is breached.
- A critical transaction regresses.
- Data correctness or transaction semantics fail.
- Connection pool, memory, or worker saturation rises.
- Backups/replication/recovery fail to keep up.
- Root cause of a high-impact regression cannot be identified.

Do not wait for full rollout completion if the canary already shows clear warning signs.

## 16. Analyzing a Plan Regression

Suppose after an upgrade, a query fetching the 20 latest orders per tenant slows from 40 ms to 900 ms.

### Old Baseline

- Index seek on `(tenant_id, created_at)`.
- Actual rows around 20.
- Low logical reads.
- No sort spills.
- Stable p95.

### Post-Upgrade

- Plan chooses a scan over a large partition.
- Very low estimated rows vs. millions of actual rows.
- Sort processes huge row volumes.
- CPU and logical reads climb.
- Certain large tenants are dramatically slower.

### Investigation

1. Compare SQL text and parameter types.
2. Check indexes and index validity.
3. Compare statistics, histograms, and row counts.
4. Check collation/implicit conversions.
5. Run plans for both small and large tenants.
6. Identify which parameter values compiled the new plan.
7. Check changed optimizer/compatibility settings.
8. Measure queries under equivalent cache conditions.

### Verified Remediation

Depending on root cause, you can:

- Update statistics if unrepresentative.
- Fix bind types or predicates.
- Create/adjust indexes with evidence.
- Use appropriate parameter-sensitive plan features.
- Temporarily force a verified good plan if supported by the engine with a removal plan.
- Adjust compatibility/optimizer settings per test findings.

After each change, rerun the test matrix. Never force an old plan solely because it used to be fast; data distribution and workloads may have evolved.

## 17. Analyzing a Driver Regression

Suppose the DBMS did not change, yet after updating the JDBC driver, query p95 rises and server-side prepared statements drop.

Hypotheses:

- The driver changed its server-side prepare threshold.
- The application creates fresh statements per call without leveraging cache.
- A different bind type prevented index usage.
- Fetch behavior switched from cursor to buffering or vice versa.
- Batch rewriting was disabled or no longer applies.
- The connection pool resets session/statement state differently.
- Network timeouts or socket behavior changed.

### How to Investigate

1. Record driver name/version and connection properties.
2. Compare SQL fingerprints and parameter metadata.
3. Measure prepare/execute counts, server-side prepared statements, and round trips.
4. Measure connection acquisition, execution, and fetch times separately.
5. Inspect batch sizes, update counts, and generated keys.
6. Check heap, GC, and ResultSet buffering.
7. Run the same query suite on old vs. new drivers against the same DBMS.
8. Test errors, timeouts, cancellation, and failover.

If a new driver reduces round trips at the cost of higher heap and GC, weigh end-to-end latency against memory budgets. If plans changed due to bind types, prioritize fixing type mapping or binding.

## 18. Plan Forcing, Hints, and Optimizer Settings

When a regression impacts production, rapid mitigation may be necessary. However, hints or plan forcing carry long-term risks.

### When to Consider?

- An old plan is verified optimal on current data.
- The regression has major impact and SLO restoration is urgent.
- The root cause cannot be fixed immediately.
- The engine provides a monitorable, removable plan management mechanism.

### Risks

- The old plan may degrade as data distribution evolves.
- Hints may be ignored or incompatible across versions.
- Plan forcing can mask underlying statistics/index issues.
- Different parameter cohorts may need different plans.
- Subsequent upgrades may break hints or forced plans.

### Usage Process

1. Save both the old and new plans.
2. Verify actual runtime across representative parameter cohorts.
3. Apply within a narrow scope.
4. Monitor latency, CPU, I/O, and errors.
5. Set an expiration or review condition.
6. Document an owner and removal plan.
7. Re-test after fixing the root cause.

Never apply global optimizer switches or broad hints for a single query without measuring impact across other workloads.

## 19. DBMS and Driver Rollback

Rollback must be designed before upgrading. Reversibility depends on upgrade type, on-disk formats, migrations, and protocol changes.

### Driver Rollback

Driver rollback is typically easier than DBMS rollback if:

- The older driver remains compatible with the newer server.
- The application can redeploy the older dependency.
- Connection pools are restarted/reset cleanly.
- No application code depends exclusively on the new driver.

Retain artifacts, checksums, dependency locks, and connection property configs of the old version. Test rollback in staging, including pool restarts and statement cleanup.

### DBMS Rollback

Major DBMS upgrades can alter data files or catalogs so older binaries cannot open the database. Never assume you can simply reinstall the old binary.

Possible strategies include:

- Verified backup/restore.
- Database-consistent snapshots/clones.
- Blue-green deployments with replication or migration plans.
- Logical migrations capable of shifting traffic back under controlled conditions.
- Vendor-supported downgrade paths if available and verified.

Account for post-cutover write divergence. Once the new system accepts writes, shifting traffic back to the old system can lose recent transactions without reverse synchronization.

### Rollback Is More Than Restoring Binaries

Verify:

- Data compatibility.
- Schema migrations.
- Replication topology.
- Connection strings and drivers.
- Application versions.
- Backup chains and recovery points.
- Session/transaction state.
- Monitoring and alerting.

If safe rollback is impossible, have a rehearsed forward-fix or failover plan ready.

## 20. Post-Cutover Monitoring

Early after an upgrade, monitor more closely than usual because caches, plan caches, and background tasks may not yet have stabilized.

### Monitoring by Query Fingerprint

Compare:

- Calls and total/average duration.
- CPU/worker time if available.
- Logical reads/buffers and rows examined.
- Plan hash/plan ID and count of plan variants.
- p95/p99 for critical queries.
- Affected parameter groups.

### System Monitoring

- CPU and throttling.
- Active sessions and connection pool pending.
- Lock waits/deadlocks.
- I/O latency and throughput.
- Memory/cache pressure and temp spills.
- Commit/log flush latency.
- Replication lag.
- Backup duration and checkpoints/vacuuming.
- Errors, timeouts, and cancellations.

### Distinguishing Warm-Up from Regressions

After a restart, cold caches can temporarily elevate physical reads and latency. New plan caches populate gradually. Track trends across multiple windows, but never use warm-up as an excuse to ignore prolonged regressions or SLO breaches.

## 21. Plan Observation Tools by Engine

### PostgreSQL

- `pg_stat_statements`: query fingerprints, calls, elapsed execution time, rows, and buffer counters.
- `EXPLAIN (ANALYZE, BUFFERS)`: plans and runtimes for sample queries.
- `pg_stat_activity`: sessions, queries, and wait events.
- `pg_stat_io` or version-appropriate I/O views.
- `auto_explain` if configured to log slow query plans.
- Specialized plan-history extensions if deployed by the organization.

`pg_stat_statements` is not a complete plan history store. Capture plans separately at baseline and post-upgrade. `auto_explain` carries overhead and may log sensitive SQL/plans; configure carefully.

### MySQL InnoDB

- Performance Schema statement digests: calls, timing, rows examined/sent.
- `EXPLAIN` and `EXPLAIN ANALYZE` depending on version.
- Optimizer trace when diagnosing optimizer choices.
- Slow query log with appropriate thresholds and masking policies.
- `sys` schema and status counters.
- Performance Schema file I/O, waits, and prepared statement metrics.

Digest summaries help rank queries but do not replace saving execution plans of representative queries. Account for counter resets and instrumentation timing.

### SQL Server

- Query Store: queries, plans, and runtime history.
- Actual execution plans.
- Query Store wait statistics if enabled.
- DMVs for query stats, waits, and file I/O.
- Extended Events for compilation, timeout, deadlock, and plan diagnostics.

Query Store is a strong source for pre/post-upgrade plan comparisons. Verify capture mode, retention, storage quota, and Query Store status before relying on it as evidence.

## 22. Checking Correctness and Functional Compatibility

Performance tests are meaningless if results are wrong.

Test:

- NULL handling and type conversions.
- Decimal precision/scale.
- Date/time and timezone handling.
- Unicode/collation/case sensitivity.
- Generated keys and batch update counts.
- Transaction commits/rollbacks.
- Isolation levels and locking.
- Stored procedures, functions, and triggers.
- Pagination/ordering stability.
- Error codes, SQLState, and exception mappings.
- Query cancellation and timeouts.
- Failover and reconnects.

A driver might return correct results for simple SELECTs while changing behavior on batches, cursors, or transactions. Test complete real application flows.

### Comparing Results

For read queries, compare row counts, key sets, and values against test data. For write queries, verify post-commit/rollback state and idempotency. For queries without `ORDER BY`, never assume row order matches across two plans.

## 23. Post-Upgrade Plan Regression Runbook

When a critical query slows down:

1. Confirm regression start time and recently changed version.
2. Identify query fingerprint, tenant, and parameter cohort.
3. Compare baseline/canary at comparable load.
4. Capture old and new execution plans.
5. Compare actual rows, loops, access paths, joins, sorts/hashes, and spills.
6. Check statistics, indexes, type binding, and session settings.
7. Separate CPU, I/O, lock, memory, and network waits.
8. Inspect plan cache, prepare mode, and parameter sensitivity.
9. Identify a narrowly scoped mitigation.
10. Test the change in staging/canary.
11. Re-measure the target query and overall workload.
12. Roll out the fix if thresholds pass; roll back if stop conditions trigger.
13. Document root cause, versions, plan IDs, and reproduction conditions.

Never flush the entire plan cache or restart the database as a reflex. Doing so forces system-wide recompilation and triggers a fresh CPU spike. Manipulate caches only per engine guidance and with a clear hypothesis.

## 24. Common Mistakes

- **Upgrading DBMS and driver together:** obscures the source of regressions.
- **Testing connectivity only:** does not prove plan and runtime compatibility.
- **Skipping baselines:** removes the reference point for comparison.
- **Testing only one sample query:** misses parameter skew and workload mix.
- **Comparing optimizer costs across versions as wall-clock time:** cost units can change.
- **Treating any different plan hash as a regression:** new plans can be faster.
- **Treating an identical plan hash as zero regression:** runtime still shifts with data/cache/resources.
- **Running full analyze immediately post-upgrade without testing:** fresh stats can trigger widespread plan shifts.
- **Flushing plan cache to cure slowness:** can cause a compile storm.
- **Forcing old plans indefinitely:** plans can go stale as data evolves.
- **Ignoring parameter types:** implicit conversions can defeat index access.
- **Skipping driver batch/fetch checks:** round trips, heap usage, and transaction behavior can change.
- **Comparing warm cache to cold cache:** conditions are not equivalent.
- **Not testing backup/restore and failover:** upgrades can pass smoke tests yet fail operationally.
- **Failing to prepare rollback:** major upgrades may not allow direct downgrades.
- **Skipping data correctness verification:** faster execution with wrong semantics is still a failure.
- **Stopping monitoring too soon after cutover:** regressions may appear only once caches, batches, or traffic reach real volume.

## 25. Pre-, During-, and Post-Upgrade Checklist

### Pre-Upgrade

- Record exact DBMS, driver, JDK, ORM, pool, and extension versions.
- Review support matrices and release notes.
- Save configuration, schema, indexes, statistics, and compatibility settings.
- Capture baseline query fingerprints, execution plans, and runtimes.
- Select representative queries and parameter cohorts.
- Prepare datasets with realistic skew and scale.
- Test functional, performance, and operational compatibility.
- Prepare and test backups/restores and rollback plans.
- Define SLOs, regression thresholds, and stop conditions.

### During Upgrade

- Execute one component and one phase at a time.
- Log exact timestamps and versions.
- Verify connections, authentication, TLS, and session settings.
- Test prepare/bind, batching, fetching, timeouts, and cancellation.
- Monitor CPU, query latency, plan changes, pools, and replication.
- Halt rollout if canary breaches thresholds.

### Post-Upgrade

- Re-capture plans and metrics under baseline-equivalent conditions.
- Test queries across parameter cohorts.
- Verify statistics and plan cache behavior.
- Monitor warm-up, background maintenance, and replication.
- Test backups/restores/failover.
- Verify data correctness and transaction semantics.
- Document regressions, mitigations, any plan forcing, and review dates.
- Update runbooks, dashboards, and inventories.

## Conclusion

Upgrading a DBMS or JDBC driver can affect the optimizer, execution plans, bind types, prepares, batching, fetching, and transaction behavior. A successful connection or simple smoke test is insufficient to guarantee preserved performance. You need baselines, representative query suites, parameter cohorts, plan comparisons, and load tests under equivalent conditions.

When a regression is detected, isolate whether it stems from execution, planning, statistics, parameter sensitivity, driver behavior, or environment differences. Use plans and runtime metrics to prove the cause, apply narrowly scoped mitigations, roll out via canary, and maintain tested rollbacks. Good upgrade operations measure changes, catch impacts early, and protect both SLOs and data correctness throughout the process.
