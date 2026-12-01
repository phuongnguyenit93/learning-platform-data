# Detecting Duplicate or Infrequently Used Indexes and Making Evidence-Based Drop Decisions

Indexes help databases find and sort data efficiently, but every index also consumes storage and must be maintained when data changes. A table with too many near-identical indexes can slow down `INSERT`, `UPDATE`, and `DELETE`, increase I/O, occupy buffer cache, and prolong maintenance windows. Conversely, dropping an apparently unused index can cause a critical query to suddenly slow down or break a data integrity constraint.

In the **Index Design** chapter of the **DATABASE_PERFORMANCE** module, this lesson guides you through detecting duplicate indexes, spotting rarely used indexes, and making evidence-based drop decisions. The module instills a database performance optimization methodology grounded in workload measurement, execution plans, statistics, and data access mechanics. Therefore, index cleanup must combine metadata, usage statistics, business-cycle workloads, query plans, and write costs; a zero counter over a short observation window is never enough to declare an index useless.

## 1. Why Audit Indexes?

Every index is a separate data structure stored and updated alongside its table. When a row is inserted, updated, or deleted, the DBMS may need to update multiple related indexes. The greater the number and width of indexes, the higher maintenance costs can climb.

An unmanaged index set can cause:

- **Write amplification:** one logical write must update multiple index structures.
- **Increased storage footprint:** indexes can occupy substantial space compared to table data.
- **Buffer cache pressure:** index pages compete for cache memory with table pages and critical indexes.
- **Higher I/O and maintenance duration:** backups, replication, vacuum, rebuilds, or maintenance tasks consume extra resources.
- **Harder plan analysis:** many similar indexes make analyzing optimizer choices more complex.
- **Deployment overhead:** creating, altering, and synchronizing indexes across environments can take longer.

Index auditing pursues two goals simultaneously: finding redundant structures to cut maintenance costs while protecting critical access paths. Optimizing index count does not mean reducing the count at all costs. A rarely used index can still be essential if it serves a month-end report, incident investigation, or an integrity constraint.

## 2. Distinguishing Exact Duplicates, Overlapping Indexes, and Infrequently Used Indexes

These three concepts must be kept distinct because their evaluation and remediation decisions differ.

### 2.1. Exact Duplicate Indexes

Two indexes can be considered duplicates when they target the same table, share the same structure type, have identical key column order, and share all attributes affecting semantics or access behavior. However, comparing names or column lists alone is insufficient.

When identifying duplicates, compare:

- Key columns and column order.
- Sort directions (`ASC`/`DESC`).
- Uniqueness (`UNIQUE`) and primary-key role.
- Filter predicates of partial/filtered indexes.
- `INCLUDE` or covering columns.
- Collations, operator classes, or comparison rules.
- Indexed expressions.
- Index type, partitioning, and DBMS-specific attributes.

For example, two B-trees with key `(tenant_id, created_at)` may be nearly identical if all remaining attributes match. Yet a `UNIQUE` index and a non-unique index carry different semantics: the unique index also enforces a data rule. An index with `WHERE status = 'OPEN'` is likewise not equivalent to a full-table index.

### 2.2. Overlapping or Potentially Redundant Indexes

One index may be a prefix of another index. Example:

~~~sql
CREATE INDEX idx_orders_tenant
ON orders (tenant_id);

CREATE INDEX idx_orders_tenant_status_created
ON orders (tenant_id, status, created_at);
~~~

The second index has prefix `tenant_id`, so it can serve many queries supported by the first index. That makes the single-column index a candidate for review, though it does not automatically prove the single-column index is redundant.

The narrower single-column index may be smaller, span fewer pages, and be cheaper when queries need only `tenant_id`. It may also differ in `UNIQUE`, `INCLUDE`, filter predicate, collation, or sort direction. In some DBMSs, the optimizer can leverage the longer index for the prefix; in other DBMSs or workloads, the shorter index still provides meaningful benefits.

Therefore, classify this as **overlapping** or a **redundancy candidate** until you have checked the workload and execution plans.

### 2.3. Infrequently Used or Unobserved Indexes

An infrequently used index is one with a low access count relative to the observation window, or zero recorded accesses in current statistics. This metric depends on how the DBMS counts accesses, when counters were last reset, and which workloads have actually executed.

An index unused during normal business hours may serve:

- Weekly or month-end reports.
- Scheduled batch or ETL jobs.
- Period-close, reconciliation, or archival processes.
- Rare lookups with strict latency SLAs.
- Diagnostic queries executed only during incidents.
- `UNIQUE`, `PRIMARY KEY`, or foreign-key referential validation paths.

Consequently, low usage counts are a signal to investigate, not an order to drop.

## 3. Reading Metadata to Understand Index Structure

Before comparing usage, build an inventory of indexes and their attributes. A thorough inventory should capture:

| Information | Question to Answer |
|---|---|
| Table and schema | Which object does the index belong to? |
| Index name and type | B-tree, hash, bitmap, full-text, or another type? |
| Key columns | Which columns are ordered, and in what sequence? |
| Covering columns | Are there `INCLUDE` or payload columns? |
| Uniqueness | Does it enforce `UNIQUE` or `PRIMARY KEY`? |
| Filter predicate | Is this a partial/filtered index? |
| Expressions and collations | Are keys computed from expressions or custom comparison rules? |
| Size | How many pages or bytes does the index occupy? |
| Dependencies | Is the index used by constraints or other database objects? |

Never infer index structure from its name. A name like `idx_orders_status` can be misleading if the index actually contains multiple columns, `INCLUDE` columns, or a filter predicate. Always query the official system catalogs or metadata views of the DBMS.

For partitioned indexes, distinguish the logical index on the parent table from the physical index structures on individual partitions. An index may show different usage levels across partitions. Auditing at the wrong level can cause you to miss where an index is actively used.

## 4. Measuring Index Usage

Access counts are only part of the evidence. Also examine rows or pages read, wait times, write overhead, and the duration over which statistics have accumulated.

Useful metrics include:

- Number of seeks or lookups locating a key range.
- Number of index scans.
- Rows read and rows returned.
- Associated wait times or I/O timings if exposed by the DBMS.
- Index updates caused by `INSERT`/`UPDATE`/`DELETE`.
- Index size and page count.
- Statistics start timestamp or last reset time.

Never compare counters with different definitions directly across DBMSs. A single scan may represent a massive sweep, whereas thousands of seeks may serve tiny lookups. Access counts cannot substitute for total time consumed and user impact.

### 4.1. PostgreSQL Example

PostgreSQL exposes statistics views such as `pg_stat_user_indexes` and `pg_stat_all_indexes`. Example query for index usage and size:

~~~sql
SELECT
    schemaname,
    relname AS table_name,
    indexrelname AS index_name,
    idx_scan,
    idx_tup_read,
    idx_tup_fetch,
    pg_size_pretty(pg_relation_size(indexrelid)) AS index_size
FROM pg_stat_user_indexes
ORDER BY pg_relation_size(indexrelid) DESC;
~~~

Commonly examined columns:

- `idx_scan`: number of index scans initiated as recorded by the DBMS.
- `idx_tup_read`: number of index entries read.
- `idx_tup_fetch`: number of table rows fetched via index scans where counted.

These are cumulative statistics over the interval tracked by the system. Verify the reset time, operational cycle, and which jobs ran during that interval. An `idx_scan` of 0 means only that no scans were recorded within the current statistics window; it does not prove the index is unnecessary.

You can check index size with `pg_relation_size` or related size functions. Large size alone is not a reason to drop: a large index may serve a critical query and save far more I/O than its storage cost.

### 4.2. MySQL Example

MySQL can expose per-index I/O statistics through Performance Schema, such as `table_io_waits_summary_by_index_usage`. Reference query:

~~~sql
SELECT
    OBJECT_SCHEMA,
    OBJECT_NAME,
    INDEX_NAME,
    COUNT_STAR,
    COUNT_READ,
    COUNT_WRITE,
    SUM_TIMER_WAIT
FROM performance_schema.table_io_waits_summary_by_index_usage
WHERE OBJECT_SCHEMA = DATABASE()
ORDER BY SUM_TIMER_WAIT DESC;
~~~

Verify that Performance Schema is enabled and that the statistics table is available in your running version. `INDEX_NAME` may be `NULL` for operations not tied to a specific index, such as full-table access as tracked by the engine. Counters and wait timers are aggregated metrics and do not necessarily correspond one-to-one with SQL statement invocations.

Some MySQL distributions provide the `sys.schema_unused_indexes` view to help spot unused candidates. Read the view definition and statistics scope for your running version before relying on its output.

### 4.3. SQL Server Example

SQL Server provides `sys.dm_db_index_usage_stats` with counters `user_seeks`, `user_scans`, `user_lookups`, and `user_updates`. These counters help compare read activity against index maintenance updates.

Note that usage statistics can be cleared or restarted after lifecycle events such as service restarts or database state changes. Therefore, zero seeks shortly after a restart is not sufficient evidence to drop an index. Record server uptime, reset timestamps, and workload cycles.

View names, permissions, and exact accounting can vary by SQL Server version. Consult version-specific documentation and inspect constraint metadata before drawing conclusions.

## 5. Do Not Confuse Access Counts with Index Value

An index with many seeks is not necessarily efficient. It might serve a query reading huge numbers of rows, or queries still performing per-row table lookups. Conversely, an index used only a few times might allow a critical reporting query to finish in seconds instead of tens of minutes.

To evaluate value, ask:

- Which query fingerprints does the index serve?
- How often do those queries run, and how much total time do they consume?
- How many rows or pages read does the index eliminate?
- Is the query on a business-critical path?
- If the index is removed, which access path will the plan switch to?
- Does the query run on a schedule or appear only during peak seasons?
- Does the index enforce a data rule or support referential operations?

A small index used millions of times is likely worth keeping. A large index with zero accesses over a long observation cycle is a candidate for review, yet still requires checking dependencies and rare workloads.

## 6. Weighing Write Costs and Read Benefits

To know whether an index is a net burden, examine both read and write activity.

An index can reduce pages read for `SELECT` while raising costs for `INSERT`, `UPDATE`, and `DELETE`. On a write-heavy table, each additional index can add B-tree maintenance work, trigger page splits, generate log volume, and add I/O.

You can classify indexes using a matrix:

| Read Benefit | Write Cost | Evaluation Direction |
|---|---|---|
| High | Low | Generally keep if serving critical queries |
| High | High | Measure net benefit and consider a narrower design |
| Low | High | Strong candidate to investigate for redundancy or removal |
| Low | Low | Check storage, dependencies, and rare workloads before deciding |
| Unknown | Unknown | Gather more metrics before changing |

Some DBMSs expose index update counters or write wait statistics. These counters do not always convert directly into the isolated cost of one specific index. Pair them with controlled benchmarks or representative workload tests when quantifying impact.

## 7. Indexes That Must Not Be Treated as Redundant Simply Due to Low Query Counts

Before dropping, check roles that are not fully captured by `SELECT` scan counters:

### 7.1. Constraint-Backing Indexes

`PRIMARY KEY` or `UNIQUE` indexes enforce uniqueness. Dropping one can break integrity constraints or be rejected by the DBMS. Some DBMSs implement constraints via indexes; others maintain separate metadata dependencies. Always check dependencies before making changes.

Foreign-key-supporting indexes must also be checked. Many DBMSs do not automatically create indexes on the referencing column of a foreign key. Even if rarely used by regular `SELECT` queries, the index can speed up checking, updating, or deleting parent rows and avoid child-table scans. Exact behavior depends on the DBMS.

### 7.2. Indexes Serving Periodic Jobs

Month-end reports, end-of-day reconciliations, archival jobs, or batch runs may not occur during a short monitoring window. Map out weekly, monthly, quarterly, and special business-event workloads.

### 7.3. Indexes Serving Incident Response and Rare Queries

An investigative query may run rarely yet be vital during a production outage. If dropping an index prevents diagnostic queries from finishing in an acceptable timeframe, minor write savings may not justify the operational risk.

### 7.4. Indexes Supporting Sorting, Pagination, and Specialized Access

An index may support `ORDER BY`, `GROUP BY`, pagination, expression searches, partial predicates, or specialized operators. Queries relying on these capabilities may be overlooked if you look only at simple `SELECT` predicates in logs.

## 8. Comparing Overlapping Indexes Accurately

When two indexes look similar, compare every attribute rather than just column counts.

Example:

~~~sql
CREATE INDEX idx_orders_tenant_status
ON orders (tenant_id, status);

CREATE INDEX idx_orders_tenant_status_created
ON orders (tenant_id, status, created_at DESC);
~~~

The second index has prefix `(tenant_id, status)`, so it can support queries filtering on the first two columns. However, the first index is narrower, may occupy fewer pages, and may incur lower write cost if the workload needs only those two columns. If the two indexes differ in uniqueness, filter predicate, or `INCLUDE` columns, they may not substitute for one another.

Key differences to check:

| Attribute | Why It Matters |
|---|---|
| Column order | Defines prefixes and seekable regions |
| `ASC`/`DESC` | Can affect multi-column `ORDER BY` |
| `UNIQUE` | Enforces data integrity rules |
| `INCLUDE` | Can avoid lookups while widening the index |
| Filter/predicate | Covers only a subset of rows |
| Expression | Keys may result from function evaluation |
| Collation/operator class | Changes comparison rules or supported operators |
| Partitioning | Data scope and physical layout differ |
| Index type | B-tree, full-text, spatial, and others serve distinct purposes |

For instance, a B-tree index on `email` does not automatically replace an index on `lower(email)` if queries search using `lower(email)`. An index filtered with `status = 'OPEN'` does not replace a full-table index for queries spanning all statuses. An index with `INCLUDE` can enable index-only access that a narrower index cannot satisfy.

## 9. Finding Unused Indexes Over a Sufficiently Long Observation Cycle

Choosing the observation window must be grounded in business cycles, not an arbitrary fixed number of days. Cover:

- Weekdays and weekends.
- Peak hours and off-peak hours.
- Batch jobs, ETL pipelines, and scheduled reports.
- Month-end or period-close events where applicable.
- Peak seasons, campaigns, or cyclical traffic surges.
- Maintenance and recovery procedures.

If the system recently restarted or counters were reset, restart the observation window or rely on externally archived telemetry. Never compare current counters with cumulative data from another period without normalizing timeframes.

A solid observation log records start date, end date, reset timestamps, workloads executed, and exceptions. When a major cycle has not yet been covered, keep the candidate index and continue gathering data.

## 10. Pre-Drop Evaluation Process

A drop decision should have supporting evidence and a recovery plan. Follow these steps:

1. **Build an inventory:** record table, index, key columns, `INCLUDE`, filter, uniqueness, type, and size.
2. **Check dependencies:** identify `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, constraints, partitions, and dependent objects.
3. **Collect usage:** measure seeks/scans/lookups, rows read, timings, and updates over a representative cycle.
4. **Link to workloads:** map index usage to query fingerprints, batch schedules, and business queries.
5. **Classify candidates:** exact duplicates, prefix overlaps, infrequently used, unused within observation window, or high write cost.
6. **Compare metadata:** inspect key order, sort direction, filters, `INCLUDE`, expressions, collations, and index type.
7. **Evaluate fallback plans:** check which access path dependent queries will switch to if the index becomes unavailable.
8. **Estimate costs:** weigh storage savings and reduced write overhead against read-latency regression risk.
9. **Run controlled tests:** use staging, a data clone, or DBMS-supported invisible/disable/hypothetical features.
10. **Define stop criteria:** establish thresholds for p95/p99 latency, report runtime, error rates, and write throughput.
11. **Prepare a rollback plan:** prepare the recreation DDL, parameters, estimated build time, and system impact.
12. **Execute the change:** pick an appropriate window and use online/concurrent DDL when supported by the DBMS.
13. **Monitor post-change:** observe the workload long enough, verify critical queries, and compare against baseline.
14. **Document the decision:** record rationale for keeping or dropping, metrics, scope, timestamp, and outcome.

## 11. Testing Before Dropping in Production

Some DBMSs let you hide an index from the optimizer while continuing to maintain its structure, allowing you to observe plans when the index is no longer selected. MySQL and Oracle provide invisible index features with platform-specific behavior. SQL Server supports disabling indexes in suitable situations, though disabling makes the index unavailable and can affect constraints. PostgreSQL lacks a built-in invisible index attribute in core; you can use a test environment or hypothetical index extensions to preview expected plans.

Every mechanism has limitations:

- Invisible indexes are usually still maintained on writes, so they do not fully simulate post-drop write-cost savings.
- Hypothetical indexes or simulated plans reveal what the optimizer might choose, not actual runtime performance.
- Disabling an index can affect constraints or cause queries to fail depending on index type and DBMS.
- Staging is trustworthy only when data, statistics, parameters, and load closely mirror production.

Never treat one DBMS's testing mechanism as having identical semantics on another platform. Read official documentation and be explicit about whether a test validates plans, read performance, or write cost.

## 12. Controlled Removal and Recovery

Before dropping, confirm:

- No dependent constraints or objects remain.
- The observation window covered all required workload cycles.
- Critical queries were verified against fallback plans.
- A recreation plan and sufficient disk space exist.
- Lock behavior, write blocking, and I/O load of the drop statement are understood.
- An owner is assigned for post-change monitoring and rollback criteria.

DBMSs differ in syntax and online drop support. For example, PostgreSQL supports `DROP INDEX CONCURRENTLY` in many cases, though it has specific restrictions and cannot run inside a regular transaction block. Other DBMSs have their own online options or mechanisms. Choose syntax matching your exact version and check restrictions beforehand.

After dropping, monitor:

- p50, p95, and p99 latency of queries that previously used the index.
- Rows read, pages read, and I/O.
- CPU, lock waits, and resource waits.
- `INSERT`/`UPDATE`/`DELETE` throughput.
- Scheduled reports and batch jobs.
- Timeouts, deadlocks, or queries exceeding thresholds.
- Execution plan changes after the optimizer selects alternative access paths.

If regressions breach defined criteria, restore the index or apply the pre-validated alternative. Rebuilding an index can take time and generate load; therefore, the recovery plan must be ready before dropping.

## 13. Example: Evaluating Two Indexes on the orders Table

Suppose the `orders` table has two indexes:

~~~sql
CREATE INDEX idx_orders_tenant
ON orders (tenant_id);

CREATE INDEX idx_orders_tenant_status_created
ON orders (tenant_id, status, created_at DESC);
~~~

30-day usage statistics show `idx_orders_tenant` has very few accesses while the composite index is used heavily. This is a signal to review, not sufficient proof to drop.

Evaluation steps:

**Step 1: Compare metadata.** Confirm both indexes are B-trees with no differences in `UNIQUE`, filter, `INCLUDE`, collation, or partitioning. If differences exist, document what purpose they serve.

**Step 2: Find workloads using only tenant_id.** Locate queries filtering by `tenant_id` without `status`. Check whether they run in batch jobs or reports outside the 30-day window.

**Step 3: Compare plans.** Use `EXPLAIN` to verify whether queries filtering solely on `tenant_id` can use the composite index's prefix. Inspect rows and pages read; the wider composite index may read more pages than the single-column index.

**Step 4: Check write cost.** Check whether the table has high `INSERT`/`UPDATE` rates and whether the single-column index measurably increases write amplification or storage.

**Step 5: Test.** If the DBMS supports invisible indexes, staging, or another safe method, test plans and workloads with the single-column index unavailable. Never assume a hypothetical plan proves real runtime behavior.

**Step 6: Decide.** If critical queries still meet targets using the composite index, no dependencies exist, and maintaining the single-column index carries meaningful cost, schedule it for removal. If `tenant_id`-only queries regress or rare workloads remain unobserved, keep it and investigate further.

**Step 7: Monitor.** After removal, compare metrics against the baseline across a full business cycle. If affected queries breach thresholds, restore the index or redesign using the new evidence.

## 14. Common Mistakes

- **Dropping an index because `idx_scan` or seeks equal 0.** Counters may have reset or missed periodic batches and reports.
- **Assuming a prefix-matching index always replaces a shorter index.** The shorter index may be smaller, carry different attributes, or serve specialized queries.
- **Comparing only names and columns.** Filters, `INCLUDE`, uniqueness, expressions, collations, and sort directions can make two indexes distinct.
- **Overlooking constraints and foreign keys.** An index may enforce uniqueness or accelerate referential checks.
- **Measuring only read workloads.** An index can still inflate write costs even when rarely used by `SELECT`s.
- **Ignoring business cycles.** One month may miss quarterly jobs or seasonal peaks.
- **Treating hypothetical plans as benchmarks.** Plans do not fully measure I/O, cache residency, contention, or wall-clock time.
- **Dropping multiple indexes at once.** When a regression happens, it becomes hard to pinpoint which index caused it.
- **Lacking a recovery plan.** Recreating an index can be slow and resource-intensive.
- **Stopping monitoring too early.** Regressions may surface only when a scheduled batch or report runs.

## 15. Pre-Drop Index Checklist

- [ ] Built a complete inventory of index metadata and sizes.
- [ ] Distinguished exact duplicates from prefix overlaps.
- [ ] Checked `UNIQUE`, `PRIMARY KEY`, `FOREIGN KEY`, and dependencies.
- [ ] Verified when usage counters were last reset.
- [ ] Observed across a full business cycle and periodic workloads.
- [ ] Linked the index to query fingerprints and execution plans.
- [ ] Evaluated both read benefits and write costs.
- [ ] Checked filters, `INCLUDE`, expressions, collations, sort directions, and partitioning.
- [ ] Tested fallback plans using a DBMS-appropriate method.
- [ ] Defined stop thresholds and rollback criteria.
- [ ] Prepared index recreation DDL and assessed operational impact.
- [ ] Executed controlled removal and monitored post-change behavior.
- [ ] Documented evidence and final decision.

## 16. Key Takeaways to Remember

Duplicate, overlapping, or infrequently used indexes can raise write, storage, and maintenance costs, yet low access counts do not automatically mean zero value. An index may serve periodic workloads, incident diagnostics, data integrity constraints, or critical access paths absent from a short measurement window.

Combine index metadata, usage counters, reset timestamps, query fingerprints, execution plans, and read/write costs. Before dropping, check dependencies, observe across a complete business cycle, test fallback plans, and prepare a rollback plan. After making the change, keep monitoring the entire workload to confirm benefits and catch regressions. A good decision is one you can justify with metrics and handle safely if actual outcomes differ from expectations.
