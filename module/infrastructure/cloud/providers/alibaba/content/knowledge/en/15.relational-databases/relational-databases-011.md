# Slow queries, execution plans, and index optimization on Alibaba Cloud RDS

In the **CLOUD_PROVIDERS_ALIBABA** module, learners explore how to build and operate Alibaba Cloud applications spanning accounts, RAM, VPC/ECS/OSS, and databases through containers, serverless, event integration, monitoring, security, and cost optimization. This lesson in the **Relational Databases** chapter focuses on an operational skill that directly affects API latency and database billing: **detecting slow queries, reading execution plans, and designing indexes backed by empirical measurements**.

Suppose an online learning platform runs **Spring Boot on ECS/ACK**, using **ApsaraDB RDS for MySQL** to store course enrollments, learners, and transactions. The “My Orders” page used to return in 60 ms, but after growing to several million orders, API p95 climbed to 1.8 seconds, RDS CPU spiked, and users repeatedly clicked refresh. Adding vCPUs might temporarily mask symptoms, yet if the query performs a full table scan and sorts millions of rows, the sustainable solution is usually **identifying the offending SQL template, reading the execution plan, choosing the right index column order, and fixing pagination**.

The main examples use **MySQL 8.0/8.4 InnoDB on RDS**, noting differences when using **RDS PostgreSQL, SQL Server, and MariaDB**. Steps can be practiced in an isolated lab database without requiring RDS OS root access.

> **Principle:** A query “having an index” can still be slow, and a clean `EXPLAIN` output alone does not prove production is faster. You must measure **frequency × latency × rows examined × CPU/I/O/lock impact**, then test **before and after** on representative data and load.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **slow query logs, SQL templates/fingerprints, SQL Explorer and Audit, execution plans, optimizer estimates, and actual execution**.
2. Use the **RDS Console, DAS**, and metrics to locate slow SQL by **total time consumed**, p95/p99, frequency, rows examined, and error rate.
3. Read MySQL `EXPLAIN` output: `type`, `possible_keys`, `key`, `key_len`, `rows`, `filtered`, `Extra`, and warning signs such as `ALL`, `Using temporary`, and `Using filesort`.
4. Interpret **`EXPLAIN FORMAT=JSON`, `EXPLAIN FORMAT=TREE`, and `EXPLAIN ANALYZE`**, as well as safety constraints when running them on heavy or side-effecting SQL.
5. Distinguish primary keys, secondary B-tree indexes, index selectivity/cardinality, clustered indexes, **composite indexes, leftmost prefixes, range conditions, and covering indexes**.
6. Design indexes for `WHERE + JOIN + ORDER BY + LIMIT`, know when to use keyset pagination, and avoid non-SARGable expressions.
7. Understand index overhead: **INSERT/UPDATE/DELETE cost, storage, buffer pool pressure, replication/DDL, and locking**, instead of indexing every column.
8. Practice optimizing an order-listing query with sample SQL, comparing plans, rows examined, and before/after latency in an RDS lab.
9. Deploy index changes safely on RDS: canary rollouts, maintenance windows, supported Online DDL, backups, query plans, metrics, and rollbacks.
10. Apply equivalent tooling on RDS PostgreSQL/SQL Server/MariaDB without copying MySQL syntax blindly to other engines.

## 2. Concepts: from user-facing latency to query cost

A slow API request can consist of multiple segments:

\[
T_{\text{API}} \approx T_{\text{network}} + T_{\text{pool wait}}
+ T_{\text{SQL service}} + T_{\text{serialization}} + T_{\text{downstream}}.
\]

**`T_SQL service`** breaks down further into lock waits, acquiring/holding connections, parsing/optimizing, reading from buffer cache or disk, joining, sorting, and returning results. Index optimization addresses only a subset of these causes.

| Term | Interpretation | Why it matters |
| --- | --- | --- |
| **Slow query** | A single SQL execution exceeding a configured threshold | Highlights slow query patterns, but can miss fast queries called excessively |
| **SQL fingerprint/template** | Grouping SQL differing only in literals/parameters, e.g., `WHERE tenant_id=?` | Aggregates total frequency and cost rather than isolated statements |
| **Query latency** | Duration of a single execution | p95/p99 capture tail latency better than an average |
| **Execution count** | Number of times the SQL was invoked | 20 ms × 50,000 calls can cost more than 1.5 s × 5 calls |
| **Rows examined** | Number of rows the engine inspects/reads during execution per metrics | Signals excessive scanning relative to rows returned |
| **Rows returned/sent** | Number of rows sent back to the client | Returning too much data slows network and serialization |
| **Execution plan** | Operations chosen by the optimizer to execute the query | Shows access paths, join order, index usage, and sorting |
| **Estimated rows/cost** | Optimizer estimates derived from statistics | Can be wrong due to stale stats, data skew, or column correlation |
| **Actual rows/time/loops** | Measured runtime values from profiling tools | Compares estimates against reality to spot expensive operators |
| **SARGable predicate** | Condition capable of leveraging index seeks efficiently | Avoids wrapping indexed columns in unnecessary functions |
| **Selectivity/cardinality** | Distinctness of column values and filter narrowness | Guides index column ordering and usefulness |
| **Lock wait** | Waiting for another transaction to release a lock | Adding indexes will not always help if long transactions are the root cause |

Example:

| SQL template | Calls/hour | Avg latency | Cumulative execution time/hour (estimated) |
| --- | ---: | ---: | ---: |
| Query A: course lookup | 100,000 | 15 ms | 1,500 seconds |
| Query B: report | 30 | 1,800 ms | 54 seconds |
| Query C: enrollment update | 20,000 | 90 ms | 1,800 seconds |

Total **cumulative SQL execution time** can exceed **1 wall-clock hour** because many queries execute concurrently. This table illustrates **prioritizing Query C/A by total resource load**, while still fixing **Query B** if it blocks a critical API with a tight SLA.

### 2.1. Bottlenecks may lie outside MySQL

~~~mermaid
flowchart TD
  API["API p95 increases"] --> BREAK["Decompose latency: network, pool, SQL, serialization"]
  BREAK --> POOL{"Pool wait high?"}
  POOL -->|"Yes"| CONN["Check leaks, pool size, DB connections"]
  POOL -->|"No"| SQL["Cross-check RDS QPS/TPS, CPU, IOPS, locks"]
  SQL --> LOCK{"Lock waits/deadlocks high?"}
  LOCK -->|"Yes"| TX["Find long transactions and contention"]
  LOCK -->|"No"| PLAN{"High rows examined / bad plan?"}
  PLAN -->|"Yes"| FIX["EXPLAIN + index/query rewrite + benchmark"]
  PLAN -->|"No"| OTHER["Check network/IO saturation, cache, downstream"]
  FIX --> VERIFY["Verify latency + throughput + write cost before/after"]
  TX --> VERIFY
  CONN --> VERIFY
  OTHER --> VERIFY
~~~

**Never conclude “RDS is slow” solely from frontend observations.** Trace the request from Spring Boot through JDBC, measuring connection acquisition time, SQL execution time, and JSON serialization duration.

## 3. Detecting slow queries on Alibaba Cloud RDS and DAS

### 3.1. Appropriate observability sources

| Source | What it shows | Scope and caveats |
| --- | --- | --- |
| **RDS Monitoring and Alerts** | CPU, memory, active connections, QPS/TPS, IOPS, disk usage, cache metrics | Correlates resource saturation over time |
| **RDS Logs → Slow Log Details/Statistics** | SQL exceeding threshold, duration, counts, rows per supported fields | Slow logs have retention, size, and collection lag limits |
| **Autonomy Services → Slow Query Logs (DAS)** | Trends, SQL templates, samples, optimization suggestions | Features depend on edition/engine/Region |
| **SQL Explorer and Audit** | SQL execution history, accounts, source IPs, frequency, durations | Requires DAS Enterprise Edition/eligibility; incurs fees and stores sensitive SQL |
| **DMS SQL Diagnostics / DAS SQL optimization** | Execution plans, index and rewrite recommendations | Automated suggestions are **not guaranteed always optimal** |
| **Performance Schema / engine views** | Statement digests, waits, locks depending on privileges | May require enabling collectors and permissions; varies by engine |
| **Application metrics/APM** | Endpoint-to-SQL traces, Hikari pool, retries, p95 latency | Requires instrumentation and sampling without logging secrets |

Per Alibaba Cloud documentation updated in **2026**:

- For **RDS for MySQL**, **Autonomy Services → Slow Query Logs** lets you filter time windows and inspect **Slow Log Analysis / Statistics / Details**. **Basic Edition** can view/export slow logs, though **full SQL diagnostics/optimization features are unavailable** on corresponding pages.
- **RDS Logs** lists queries exceeding `long_query_time`; one log management doc mentions a **default of 1 second on RDS MySQL**, yet **never assume that applies to every upstream MySQL version or Region**. Always verify the live parameter.
- RDS MySQL collects `mysql.slow_log` periodically via **logagent (roughly every minute)** and may clear the system table after syncing. **Do not treat an empty `SELECT * FROM mysql.slow_log` as proof of zero slow SQL**; check the Console/DAS or API.
- Very long log entries may be **truncated around 16 KiB** in analysis views; retrieve exact SQL source from application code if needed.
- **SQL Explorer and Audit** records even statements under the threshold, helping identify **high-frequency SQL** and historical patterns; it requires DAS Enterprise Edition where applicable, RAM permissions, and **log storage fees**. Logs may capture SQL literals/PII, requiring strict retention and export controls.

**Permission and privacy principle:** read-only diagnostic accounts should receive scoped RAM permissions rather than `AliyunRDSFullAccess`. Before turning on full SQL audit/collection, evaluate costs, data residency, and exposure of personal data in SQL statements.

### 3.2. Prioritizing slow SQL

When opening slow query views in RDS/DAS:

1. Select the **exact Instance ID + Region + time window** matching the API p95 spike.
2. Group by **SQL template/fingerprint**, not just source IP or individual literals.
3. Sort by **total execution time**, execution count, avg/p95 latency, rows examined, and business criticality.
4. Separate **`SELECT`** statements from **`UPDATE`/`DELETE`/`INSERT`** and multi-statement transactions; lock-blocked DML behaves differently from full-scanning `SELECT` queries.
5. Capture a query sample with **representative binding values, tenant, and data distribution**; small vs large tenants can receive different plans.
6. Correlate metrics for the exact same window: CPU/IOPS/connections/lock waits; avoid blaming the optimizer for every symptom.
7. Establish a baseline to compare after SQL/index changes.

**A query averaging 20 ms executed 10,000 times/second** can be a bigger bottleneck than a 2-second report run once per hour. Equally, never ignore a rare slow query sitting on payment, enrollment, or online exam hot paths.

### 3.3. The slow query log is not a complete view of all traffic

Illustrative model:

~~~text
Configured slow query threshold: 1.0 s

SQL A: 0.95 s × 1,000 calls → DOES NOT appear in slow log under this threshold
SQL B: 1.50 s × 3 calls     → May appear as 3 entries
SQL C: 0.010 s × 100,000 calls → DOES NOT appear, yet consumes 1,000 cumulative seconds

Must also inspect SQL Explorer/APM/statement digests/QPS to catch A and C.
~~~

Lowering the threshold increases log volume, collector overhead, and analysis cost; avoid permanently setting `long_query_time=0` in production just to “catch everything”. For deep investigation, enable temporarily in controlled environments or use SQL Explorer/Audit appropriately while safeguarding sensitive data.

### 3.4. DAS Automatic SQL Optimization and Query Governance

**Database Autonomy Service (DAS)** offers **automatic SQL optimization**, **query governance**, and **automatic throttling** in supported editions/Regions. Per **October 2026** documentation, DAS can recommend or create indexes using engine online DDL.

However:

- **Not every edition/Region of MySQL 8.4/8.0/5.7** supports all features.
- Certain RDS pages list narrower version/edition matrices than general DAS docs; verify in the **Console for the live instance**.
- **Automatically adding indexes can slow down overall workloads**, consume extra disk, amplify writes, and shift optimizer plans for other queries.
- Auto SQL optimization requires eligible DAS editions and may incur **separate O&M charges**.
- **Query governance** may classify slow SQL templates on a daily cycle rather than strictly real time.

Enable auto-apply only in approved environments with change control, baselines, rollbacks, and monitoring; in sensitive production environments, prefer **suggestion-only mode with DBA review**.

## 4. Evidence-driven diagnostics instead of random tuning

### 4.1. Standard workflow

~~~mermaid
flowchart TB
  S["SLO breach or slow SQL alert"] --> T["Select time window + SQL template + sample input"]
  T --> B["Baseline: latency, count, rows examined, CPU/IOPS/locks"]
  B --> H{"Primary symptom?"}
  H -->|"Large scan/sort"| E["EXPLAIN and inspect indexes/statistics"]
  H -->|"Lock waits"| L["Transaction timeline, blockers, deadlocks"]
  H -->|"I/O/CPU capacity"| R["Query mix, buffer pool, storage/instance class"]
  H -->|"Pool wait"| C["Pool size, leaks, max connections"]
  E --> FIX["Hypothesis: one index or query rewrite change"]
  FIX --> STAGE["PoC on production-like data"]
  STAGE --> REL["Canary / conditional Online DDL"]
  REL --> CMP{"p95 + CPU + IOPS + writes improved?"}
  CMP -->|"Yes"| DONE["Document plan and proceed with rollout"]
  CMP -->|"No"| REV["Rollback / investigate alternative cause"]
  L --> STAGE
  R --> STAGE
  C --> STAGE
~~~

A good optimization starts with a **concrete hypothesis**: “The query `WHERE tenant_id=? AND status=? ORDER BY created_at DESC LIMIT 20` is reading too many rows, so `(tenant_id, status, created_at DESC, id DESC)` should cut scanning and sorting”. Then run experiments to confirm.

### 4.2. Baseline metrics to capture

| Metric | Before change | After change |
| --- | --- | --- |
| SQL fingerprint & params | Test query/tenant | Must match or be equivalent |
| Table row count | `COUNT(*)` on snapshot/stats | Same dataset or note differences |
| Query plan | `EXPLAIN`, index used, estimated rows | Compare plan and cost |
| Actual rows/time | `EXPLAIN ANALYZE` or safe APM/metrics | Compare real execution |
| Avg / p95 / p99 latency | From APM/DAS/load test | Re-measure after warm-up |
| Rows examined / rows sent | Slow log / SQL Explorer if available | Aim to reduce read amplification |
| CPU, IOPS, disk latency | RDS Monitoring | Ensure bottleneck didn't shift |
| Write TPS / commit latency | RDS metrics | Prevent excessive write penalty from new indexes |
| Lock waits, deadlocks | DAS/engine views | Prevent DDL transaction contention |
| Index storage growth | Metadata/instance capacity | Confirm storage cost |
| API impact | Error rate/timeouts/p95 | Meets actual SLO |

**Never compare a cold-cache baseline run against a single warm-cache post-change run.** Repeat trials on comparable datasets and concurrency levels, recording percentiles and variance.

## 5. Reading MySQL execution plans: traditional table, TREE, and JSON

### 5.1. `EXPLAIN` returns an estimated plan without executing SELECT data

Example:

~~~sql
EXPLAIN
SELECT id, created_at
FROM lab_orders
WHERE tenant_id = 42 AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

In **MySQL 8.0/8.4**, supported output formats include:

~~~sql
EXPLAIN FORMAT=TRADITIONAL
SELECT id, created_at
FROM lab_orders
WHERE tenant_id = 42 AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;

EXPLAIN FORMAT=JSON
SELECT id, created_at
FROM lab_orders
WHERE tenant_id = 42 AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;

EXPLAIN FORMAT=TREE
SELECT id, created_at
FROM lab_orders
WHERE tenant_id = 42 AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

Available formats and detailed fields depend on the **major/minor MySQL/AliSQL kernel**. Standard `EXPLAIN` primarily describes the optimizer's **estimated plan**; **`EXPLAIN ANALYZE` actually executes the query and measures real metrics**—do not confuse the two.

### 5.2. Key columns in traditional EXPLAIN

| Column | How to read it | Warning signs to verify |
| --- | --- | --- |
| `id` | Query block / relative nesting depth | Subqueries/materialization complicate plans |
| `select_type` | `SIMPLE`, `PRIMARY`, `SUBQUERY`, `DERIVED`, etc. | Large derived tables / unpushed predicates |
| `table` | Table or derived table being accessed | Pinpoints the node causing heavy reads |
| `type` | Row access method | `ALL` means full table scan; `range`/`ref`/`eq_ref` are typically narrower |
| `possible_keys` | Candidate indexes | Having a candidate not chosen is not automatically a bug |
| `key` | Index **actually chosen by the optimizer** | `NULL` means table scan or index deemed unhelpful |
| `key_len` | Estimated prefix key bytes used | Not the actual SQL byte count sent/returned |
| `ref` | Columns/constants used for index lookup | Verify JOIN equality predicates |
| `rows` | **Estimated** rows scanned at this node | Not actual measured rows examined |
| `filtered` | Estimated % of rows passing filter | Statistical guess, can be inaccurate |
| `Extra` | Indicators like `Using where`/`index`/`filesort`/`temporary` | Interpret within overall plan context |

**`type=ALL` is not automatically an error.** On tiny tables or queries reading most rows, a sequential scan can outperform random index lookups. Conversely, `type=index` can be a **full index scan**, not necessarily selective filtering. Inspect **actual rows and return ratio**.

### 5.3. `Extra` indicators and avoiding false assumptions

| Extra | Common meaning | Correct interpretation |
| --- | --- | --- |
| `Using where` | Row filtering applied | Does not imply an index is missing or used |
| `Using index` | Columns can be served from the index, **covering access** per plan | Does not guarantee every predicate is an efficient index seek |
| `Using index condition` | Index Condition Pushdown (ICP), filtering inside the index before fetching rows | May still require full row lookups |
| `Using filesort` | Needs a sort step outside current index order | Does not necessarily write a physical disk file; check row count/sort size |
| `Using temporary` | Uses a temporary table during processing | Not always harmful, though check size and I/O |
| `Backward index scan` | Traverses index in reverse order | Helpful for `ORDER BY DESC` |
| `Using join buffer` | Join may use block nested loop / hash / BKA depending on engine/version | Check join predicates, indexes, and row counts |

**A larger `key_len` is not inherently “better”**; it merely indicates which portion of an index key may be used for access. Predicate ordering, data types, collations, NULLability, and cost estimation govern actual efficiency.

### 5.4. `EXPLAIN ANALYZE` executes the SQL statement

In MySQL 8.0.18+ and MySQL 8.4, `EXPLAIN ANALYZE` outputs a TREE plan with **actual timing, rows, and loops** per iterator:

~~~sql
-- ONLY run bounded SELECT statements on a lab database.
EXPLAIN ANALYZE
SELECT id, created_at
FROM lab_orders
WHERE tenant_id = 42 AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

Illustrative TREE output (**synthetic numbers, not measured results**):

~~~text
-> Limit: 20 row(s)  (cost=... rows=20)
   (actual time=0.05..0.08 rows=20 loops=1)
   -> Index lookup on lab_orders using idx_tenant_status_created_id
      (tenant_id=42, status='PAID')
      (cost=... rows=400)
      (actual time=0.04..0.07 rows=20 loops=1)
~~~

| TREE field | Meaning |
| --- | --- |
| `cost=...` | Optimizer cost-model estimate, **not milliseconds** |
| `rows=N` (estimate) | Predicted row count for the iterator |
| `actual time=a..b` | Measured iterator time, typically in ms; averaged per loop when looped |
| `rows=N loops=M` (actual) | Actual rows per execution and number of iterator loops |
| Parent/child iterators | Execution flow of joins, scans, filters, sorts, limits |

**Caution:** `EXPLAIN ANALYZE` **actually runs the query**, consuming CPU/I/O, holding locks, or causing DML side effects depending on engine/version. **In this lab, run it strictly on safe `SELECT` queries with `LIMIT` against test data.** In production, verify version, permissions, query cost, and maintenance windows beforehand—never run it on `UPDATE`/`DELETE` just to “peek at the plan” without knowing side effects.

### 5.5. Estimated rows vs actual rows

Suppose the optimizer estimates 5,000 rows while actual execution sees 500,000 rows. Likely causes:

- Table/index statistics are stale or unrepresentative.
- Skewed tenant distribution (one tenant owns 70% of records).
- Correlated columns where the optimizer assumes statistical independence.
- Functions or implicit type conversions hiding distribution metadata from the estimator.
- Plan forced via inappropriate hints or parameters.

In MySQL, after **verifying DB load and privileges**, you may consider:

~~~sql
-- Run on a lab database or within an approved change window.
ANALYZE TABLE lab_orders;

-- Re-run EXPLAIN afterward to see whether the optimizer changes choices.
EXPLAIN SELECT id
FROM lab_orders
WHERE tenant_id = 42 AND status = 'PAID';
~~~

`ANALYZE TABLE` refreshes statistics and carries cost/metadata lock implications depending on version/storage; avoid running it blindly in bulk on production. If estimates stay off, inspect histograms/statistics and schema/SQL design rather than forcing index hints immediately.

## 6. B-tree indexes in MySQL InnoDB: benefits and costs

### 6.1. Primary keys, secondary indexes, and covering indexes

In **InnoDB**, row data is typically organized as a **clustered primary key**. A **secondary index** stores indexed keys along with a pointer to the row's primary key. A well-chosen index reduces pages read, yet queries may still need secondary lookups for full rows.

~~~mermaid
flowchart LR
  QUERY["WHERE tenant_id=42"] --> SEC["Secondary B-tree index"]
  SEC --> LEAF["Leaf: tenant_id, status, created_at, PK"]
  LEAF --> FULL{"Does the index cover all SELECT columns?"}
  FULL -->|"Yes"| COVER["Covering access, avoids extra lookup"]
  FULL -->|"No"| PK["Lookup clustered PRIMARY KEY"]
  PK --> ROW["Read full row"]
~~~

| Index type | Role | Costs / Limits |
| --- | --- | --- |
| **Primary key** | Unique identifier organizing clustered table data | Wide PKs bloat every secondary index |
| **Unique index** | Enforces uniqueness and speeds lookups | Inserts/updates must validate constraints |
| **Single-column index** | Filters on one column | Often insufficient for multi-column filters + sorting |
| **Composite index** | Indexes multiple columns in a defined order | Leading column order is critical |
| **Covering index** | Serves the entire projection from index leaves | Increases index footprint if too many columns are added |
| **Functional/generated index** | Optimizes expressions where supported by version | Syntax and write-maintenance overhead vary |
| **Full-text/spatial index** | Text search or geospatial queries | Not a drop-in replacement for general B-tree queries |

**Indexes do not speed up all SQL automatically.** Every `INSERT`/`DELETE` updates all affected indexes, and `UPDATE` statements touching indexed columns incur extra I/O. Indexes consume disk, buffer pool memory, backups, DDL time, and can contribute to replication lag.

### 6.2. Selectivity, cardinality, and column order

Suppose `lab_orders` holds one million rows:

- `status` only has `NEW`, `PAID`, and `CANCELLED`.
- `tenant_id` spans hundreds of unevenly distributed tenants.
- `created_at` changes continuously.

A standalone `(status)` index helps little if `PAID` accounts for most rows. Conversely, `(tenant_id, status, created_at DESC)` fits when the application **consistently filters by tenant + status and fetches recent orders**.

However, **“put the highest-selectivity column first” is not a universal law**. With multiple equality predicates, column ordering also depends on which queries reuse leading prefixes, range/sort columns, and skew. **Verify against actual plans.**

### 6.3. Leftmost prefix rule and exceptions

Composite B-tree index:

~~~sql
CREATE INDEX idx_orders_tenant_status_created
ON lab_orders (tenant_id, status, created_at DESC);
~~~

| Query pattern | Can seek the index cleanly? | Why |
| --- | --- | --- |
| `WHERE tenant_id=42` | Yes | Leading column |
| `WHERE tenant_id=42 AND status='PAID'` | Yes | First two leading columns |
| `WHERE tenant_id=42 AND status='PAID' AND created_at>=...` | Yes | Equality prefix + range |
| `WHERE status='PAID'` | Usually suboptimal | Missing leading `tenant_id` |
| `WHERE created_at>=...` | Usually suboptimal | Missing two leading columns |
| `WHERE tenant_id=42 AND created_at>=...` | Partially usable | Missing `status`, preventing a single contiguous `created_at` range |
| `ORDER BY created_at DESC` across all tenants | Usually cannot preserve global order | Two columns precede it |

The MySQL optimizer can still employ **skip scans, index merges, or full index scans** even without a leading equality predicate; never declare an index is “never used”. Its **effectiveness** must still be judged by rows examined, actual duration, and cost. Skip scan capabilities also vary by version and engine.

### 6.4. Range conditions and index ordering

Given `(tenant_id, created_at, status)`:

~~~sql
SELECT id, created_at
FROM lab_orders
WHERE tenant_id=42 AND created_at >= '2026-10-01'
  AND status='PAID'
ORDER BY created_at DESC
LIMIT 20;
~~~

`tenant_id` is equality and `created_at` is a range; `status` after the range can be filtered via Index Condition Pushdown, though it usually **cannot narrow the B-tree seek range** the way putting equality `status` ahead of the range would. If nearly all queries filter by `status`, `(tenant_id, status, created_at DESC)` is a strong candidate; if many queries omit `status`, reconsider.

### 6.5. Covering indexes, `SELECT *`, and read amplification

~~~sql
CREATE INDEX idx_tenant_status_created_id
ON lab_orders (tenant_id, status, created_at DESC, id DESC);

-- Can fetch SELECT columns from the index alone if the plan supports covering.
SELECT id, created_at
FROM lab_orders
WHERE tenant_id=42 AND status='PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

In InnoDB, secondary indexes implicitly carry primary key columns in their leaf storage; adding `id DESC` here makes pagination sort order explicit. When selecting only `id, created_at`, covering access avoids full-row lookups. With `SELECT *`, the engine must fetch full rows for `amount`, `note`, and `payload`.

**Do not stuff every column into an index just to “cover” all projections**: wide indexes create severe write and memory overhead. Optimize **hot queries**, keeping rare full-row fetches separate.

## 7. Composite indexes for WHERE, ORDER BY, LIMIT, and consistency

### 7.1. Translating business SQL to an access path

Example: “Latest 20 PAID orders for tenant 42”:

~~~sql
SELECT id, created_at, amount
FROM lab_orders
WHERE tenant_id=42 AND status='PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

A strong **candidate**:

~~~sql
CREATE INDEX idx_tenant_status_created_id
ON lab_orders (tenant_id, status, created_at DESC, id DESC);
~~~

- `tenant_id=42`: narrows down to the tenant.
- `status='PAID'`: narrows within the tenant.
- `created_at DESC, id DESC`: returns newest orders in deterministic tie-broken order.
- `LIMIT 20`: can stop immediately after matching 20 rows.
- `amount`: not in the index, requiring clustered PK lookups only for the small 20-row result set.

**Never assume this single index optimizes every query.** Lookups by `id` already use the PK, whereas cross-tenant daily reports have an entirely different access pattern. Measure the whole workload.

### 7.2. When can ORDER BY leverage an index?

Index order can eliminate sorting when **equality prefix + `ORDER BY`** align. Otherwise, the optimizer still needs to sort when:

- `ORDER BY` applies an expression, such as `DATE(created_at)`.
- Ordered columns use mixed directions or do not match index sequence.
- `WHERE` uses ranges/`IN` on leading columns, breaking contiguous global order.
- Joins or derived tables reorder rows, or the optimizer picks another access path.
- Few rows qualify, making filesort cheaper than an index scan.

**`Using filesort` does not automatically mean disk spills**, nor does it prove a query is slow. Measure actual rows, duration, memory/temp usage, and I/O before prioritizing changes.

### 7.3. Read-after-write and read replicas

If you offload `SELECT` queries to an **RDS read-only replica** to protect primary load, **replication lag** can cause learners who just bought a course not to see their order. That is a **read-after-write consistency** issue, not an indexing problem. Route fresh reads back to the primary or adopt architecture-appropriate consistency controls.

Under continuous inserts/deletes, offset pagination also causes duplicate or skipped rows across pages. Pair deterministic sort keys with snapshot or cursor pagination where appropriate.

## 8. Rewriting SQL to leverage indexes effectively

### 8.1. Avoid wrapping indexed columns in functions

~~~sql
-- Hard to use a B-tree range seek on created_at:
SELECT COUNT(*) FROM lab_orders
WHERE DATE(created_at) = '2026-10-01';

-- Typically SARGable with a half-open range:
SELECT COUNT(*) FROM lab_orders
WHERE created_at >= '2026-10-01 00:00:00'
  AND created_at <  '2026-10-02 00:00:00';
~~~

**Timezone caution:** applications may store UTC while users filter by local calendar dates. Convert day boundaries accurately for the target timezone and column type instead of naively dropping `DATE()`.

### 8.2. Prefix LIKE vs leading wildcard

~~~sql
-- B-tree can exploit prefix range seeks (depending on collation and optimizer).
SELECT * FROM learners WHERE email LIKE 'student%';

-- Standard B-tree cannot seek efficiently with a leading wildcard.
SELECT * FROM learners WHERE email LIKE '%@example.com';
~~~

For true substring matching, evaluate full-text/inverted indexes, normalized generated columns, or dedicated search engines. Never add a B-tree index expecting `LIKE '%abc%'` to turn into a fast index seek.

### 8.3. Avoid unintended implicit conversions

~~~sql
-- Bind a BIGINT JDBC parameter matching the id column type.
SELECT * FROM lab_orders WHERE id = 42;

-- String literals may still be cast by MySQL, but do not rely on it.
SELECT * FROM lab_orders WHERE id = '42';
~~~

MySQL **can** cast `'42'` to a number and still use the PK. Worse regressions happen when comparing a **`VARCHAR` column** against a **numeric parameter**, applying functions to columns, mismatching charsets/collations, or binding wrong driver types—degrading plans or producing wrong matches. Always use prepared statements with schema-aligned parameter types.

### 8.4. OR and UNION are not automatically equivalent

~~~sql
SELECT id FROM lab_orders
WHERE tenant_id = 42 OR status='CANCELLED';
~~~

The optimizer may pick index merge or a full scan. Never replace this with `UNION ALL` if a row can satisfy both predicates: it would appear **twice**. Use deduplicating `UNION` or verified mutually exclusive predicates and compare plans.

### 8.5. COALESCE and NULL semantics

~~~sql
-- Can block standard B-tree seeks on status.
SELECT id FROM lab_orders
WHERE COALESCE(status, 'NEW') = 'PAID';

-- Equivalent only when searching for PAID because NULL maps to NEW:
SELECT id FROM lab_orders WHERE status='PAID';
~~~

Do not rewrite `COALESCE` blindly without checking NULL semantics: when filtering for `'NEW'`, the two expressions are no longer equivalent.

### 8.6. Fetch only needed columns and rows

~~~sql
SELECT id, created_at, amount
FROM lab_orders
WHERE tenant_id=42
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

`SELECT *` pulls large columns unneeded by the UI, inflating network, memory, and serialization overhead. Similarly, never pull entire tables into the JVM to run `stream().filter(...)`: push filtering and pagination into SQL where semantics and indexes fit.

## 9. JOINs, aggregation, N+1 queries, and deep pagination

### 9.1. Indexes on both sides of a JOIN must match the access path

Suppose the application adds an order items table:

~~~sql
-- Create after lab_orders exists; lab database only.
CREATE TABLE lab_order_items (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INT NOT NULL,
    CONSTRAINT fk_lab_items_order
      FOREIGN KEY (order_id) REFERENCES lab_orders(id),
    INDEX idx_lab_items_order_id (order_id)
) ENGINE=InnoDB;
~~~

The following query **does not necessarily return 20 orders**:

~~~sql
SELECT o.id, o.created_at, i.product_id, i.quantity
FROM lab_orders AS o
JOIN lab_order_items AS i ON i.order_id=o.id
WHERE o.tenant_id=42 AND o.status='PAID'
ORDER BY o.created_at DESC, o.id DESC
LIMIT 20;
~~~

If each order has 10 items, 20 joined rows yield only 2 orders. To fetch **20 orders and then their items**, split into two stages:

~~~sql
WITH latest_orders AS (
  SELECT id, created_at
  FROM lab_orders
  WHERE tenant_id=42 AND status='PAID'
  ORDER BY created_at DESC, id DESC
  LIMIT 20
)
SELECT o.id, o.created_at, i.product_id, i.quantity
FROM latest_orders AS o
JOIN lab_order_items AS i ON i.order_id=o.id
ORDER BY o.created_at DESC, o.id DESC;
~~~

When orders **without items** must still appear, switch `JOIN` to `LEFT JOIN`, still watching cardinality. Maintain an index on `lab_order_items(order_id)` so each order avoids scanning the entire items table. In MySQL, CTEs may be materialized or merged depending on version and plan; confirm with `EXPLAIN`.

### 9.2. N+1 queries in Hibernate/JPA

Unoptimized pattern:

~~~text
1 query:   SELECT ... FROM orders WHERE tenant_id=42 LIMIT 20
20 queries: SELECT ... FROM order_items WHERE order_id=?
=> 21 SQL round trips, excluding any additional lazy lookups.
~~~

An index on `order_items(order_id)` speeds up each individual lookup, **yet does not eliminate the 20 extra round trips**. Solutions depend on the use case:

- DTO projections retrieving only required fields.
- Controlled batch fetching or entity graphs.
- Two queries: fetch 20 order IDs, then fetch items via `WHERE order_id IN (...)`.
- Use fetch joins only after verifying pagination and collection semantics; Hibernate may silently fall back to **in-memory pagination** with warnings when combining pagination and collection fetch joins.

**Diagnose N+1** by counting SQL statements per request in application tracing or SQL Explorer; never profile one query in isolation and declare the API fast.

### 9.3. OFFSET pagination vs keyset pagination

Deep offset:

~~~sql
SELECT id, created_at
FROM lab_orders
WHERE tenant_id=42 AND status='PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 50000;
~~~

Even with a matching ordered index, the engine typically must **walk past 50,000 index entries** only to discard them. For infinite scrolling or Next/Previous feeds, consider **keyset/cursor pagination**:

~~~sql
-- ? placeholders bound by JDBC PreparedStatement.
-- Cursor carries created_at and id from the last record of the prior page.
SELECT id, created_at
FROM lab_orders
WHERE tenant_id=?
  AND status='PAID'
  AND (
       created_at < ?
       OR (created_at = ? AND id < ?)
  )
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

Prerequisites:

- Sort keys must be **stable and form a strict total order**. Since `created_at` can tie, append `id`.
- Cursors must preserve full precision, timezone, and exact data types.
- Account for rows inserted/deleted between requests; cursors reduce offset drift but do not substitute for snapshot isolation when strict point-in-time consistency is required.
- `OR` predicates vs row-value constructor comparisons can generate different plans across versions; verify with `EXPLAIN` rather than assuming optimality.
- Features requiring “jump to page 2,500” may still need offsets, search engines, or precomputed page anchors.

### 9.4. Aggregations follow different access patterns than OLTP

~~~sql
SELECT tenant_id, status, COUNT(*) AS total
FROM lab_orders
WHERE created_at >= '2026-10-01'
GROUP BY tenant_id, status;
~~~

An index on `(tenant_id, status, created_at)` rarely fits a cross-tenant report filtering solely by date. An index leading with `created_at`, partition pruning, summary tables, or a **reporting replica/analytics engine** may serve better.

If maintaining summary tables via events, enforce **deduplication/idempotency** so revenue is never double-counted. Read replicas can lag; never rely on lagged reporting tables to confirm a just-completed payment.

## 10. Deploying index changes safely on RDS

### 10.1. Online DDL does not mean zero impact

Building indexes on large tables consumes CPU, I/O, temporary disk, redo/replication bandwidth, memory, and time. Even **online DDL** can acquire brief **metadata locks** at start/finish and increase latency for concurrent transactions.

Before applying changes:

1. Verify engine/version/edition/storage compatibility for your planned Online DDL syntax.
2. Estimate new table/index size, free storage, IOPS headroom, and write throughput.
3. Check for long-running transactions, concurrent `ALTER TABLE` jobs, backup/PITR windows, and maintenance schedules.
4. Capture baseline latency, QPS/TPS, CPU/IOPS, replica lag, and lock waits.
5. Run a PoC on a snapshot/staging environment with **production-like data distribution**.
6. Prepare SQL/app/index rollback plans and review unique/FK constraint implications.
7. Secure DBA/owner approval and roll out one observable change at a time.

### 10.2. MySQL DDL example

~~~sql
-- Run in a lab DB or an approved maintenance window.
ALTER TABLE lab_orders
  ADD INDEX idx_tenant_status_created_id
    (tenant_id, status, created_at DESC, id DESC),
  ALGORITHM=INPLACE,
  LOCK=NONE;
~~~

**`ALGORITHM=INPLACE, LOCK=NONE` is an explicit constraint request**: if unsupported by the version/engine/operation, MySQL errors out instead of silently falling back to a table-copying blocking rebuild in production. On tiny lab tables, standard `CREATE INDEX` suffices.

**`LOCK=NONE` can still block waiting on metadata locks** and contend with active workloads. Monitor progress and wait durations so a stalled DDL never queues up all subsequent queries for hours.

### 10.3. DAS recommendations still require DBA review

**DAS automatic SQL optimization** can propose or build indexes using online DDL in supported engines/editions/Regions. Per 2026 documentation, it carries **specific limits and DAS O&M fees**. Never turn on automatic production indexing without:

- Formal schema change approval.
- Testing across **reads + writes + reporting workloads**, not one slow `SELECT`.
- Adequate disk headroom, timeouts, and concurrency caps.
- Monitoring capable of catching elevated write latency caused by extra indexes.
- A rollback plan and records of created index names, SQL, and versions.

**Never treat the word “automatic” as proof of safety or global optimality.** One index can speed up Query A while degrading Query B's plan.

### 10.4. Rolling back when an index fails to improve performance

1. Check the actual query plan and verify functional correctness of any rewritten SQL.
2. If application code changed, roll back code cleanly while preserving backward schema compatibility.
3. If the new index regressed performance, evaluate dropping it along with metadata lock and replication impacts; avoid impulsively dropping indexes during peak traffic.
4. If optimizer estimates are skewed, refresh statistics per procedure rather than permanently pinning index hints.
5. Monitor post-rollback to confirm API p95, write latency, and locks return to baseline.
6. Write a postmortem and update the index-review checklist.

**Never `DROP` an index solely because one query didn't use it.** Other queries, uniqueness constraints, foreign keys, or different data distributions may depend on it.

### 10.5. Total cost of an index

| Benefits | Trade-offs to weigh |
| --- | --- |
| Cuts full scans, sorts, and rows examined | B-tree maintenance overhead on writes |
| Lowers CPU/I/O for hot `SELECT` queries | Higher storage, backup, and buffer pool usage |
| Reduces query/API p95/p99 latency | Longer DDL windows and potential replication lag |
| Delays costly instance scale-ups | Requires review, canary testing, and rollback plans |

In an 80%-`SELECT` workload, a targeted index usually pays off; yet **critical 20% writes with strict SLAs** must still be benchmarked. Optimize for **total workload cost**, not a single `SELECT`'s millisecond timing.

## 11. Hands-on RDS MySQL lab: measuring a query before and after adding an index

### 11.1. Objectives and safety guardrails

**Objective:** create a lab orders table, generate synthetic data, benchmark a listing query before and after adding a **composite index**, inspect `EXPLAIN` and `EXPLAIN ANALYZE`, and clean up resources.

| Component | Illustrative value |
| --- | --- |
| Cloud | Alibaba Cloud RDS for MySQL 8.0/8.4 with SQL access |
| Environment | **Dedicated lab DB**, zero production or real user data |
| Region | Near ECS/ACK lab, e.g., `ap-southeast-1` where SKUs exist |
| Table | `lab_orders`; ~100,000 synthetic rows |
| Query | Latest 20 `PAID` orders for one tenant |
| Baseline | No composite index on tenant/status/time |
| Candidate | `(tenant_id, status, created_at DESC, id DESC)` |
| Metrics | Execution plan, rows examined, actual duration, CPU/IOPS, write impact |
| Cleanup | Drop only tables/indexes created by this lab once approved |

**Never run labs on production tables.** Inserting 100,000 rows consumes CPU/I/O/disk and RDS resources; on tiny lab instances you may scale down to 10,000 rows while noting that optimizer plans differ at smaller scales. **Empty tables or 100-row fixtures** cannot validate large-scale index benefits.

Lab SQL credentials need privileges only to create/drop tables, create indexes, `INSERT`, and `SELECT` inside the dedicated lab database—never system schemas. Never open public endpoints or `0.0.0.0/0` whitelists just to run SQL.

### 11.2. Step 1 — Create schema strictly inside the lab database

Use an authorized SQL client (DMS or MySQL CLI on an ECS in the same VPC), confirming **correct instance, database, and user**. Standard MySQL charset/engine settings:

~~~sql
-- Run ONLY in an authorized lab database, NEVER production.
CREATE DATABASE IF NOT EXISTS slow_sql_lab
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE slow_sql_lab;

CREATE TABLE lab_orders (
  id BIGINT NOT NULL AUTO_INCREMENT,
  tenant_id INT NOT NULL,
  status VARCHAR(16) NOT NULL,
  created_at DATETIME(6) NOT NULL,
  amount DECIMAL(12,2) NOT NULL,
  note VARCHAR(255) NULL,
  PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

SHOW CREATE TABLE lab_orders;
SHOW INDEX FROM lab_orders;
~~~

If `lab_orders` already exists, **do not re-run `CREATE TABLE` or `DROP TABLE` without confirming it belongs strictly to your lab**. Table/DB names are examples; avoid colliding with shared resources.

### 11.3. Step 2 — Populate synthetic data with repeatable distribution

No external generators needed: create a 0–9 digit table and cross-join five digits to synthesize 100,000 rows with **zero PII**.

~~~sql
-- Temporary table scoped only to the current SQL session.
CREATE TEMPORARY TABLE lab_digits (
  d TINYINT NOT NULL PRIMARY KEY
) ENGINE=MEMORY;

INSERT INTO lab_digits(d)
VALUES (0),(1),(2),(3),(4),(5),(6),(7),(8),(9);

-- 10^5 = 100,000 combinations; unique seq from 0..99,999.
INSERT INTO lab_orders(tenant_id, status, created_at, amount, note)
SELECT
  1 + MOD(t.seq, 100) AS tenant_id,
  CASE
    WHEN MOD(t.seq DIV 100, 10) < 7 THEN 'PAID'
    WHEN MOD(t.seq DIV 100, 10) < 9 THEN 'NEW'
    ELSE 'CANCELLED'
  END AS status,
  DATE_ADD('2026-10-01 00:00:00', INTERVAL t.seq SECOND) AS created_at,
  10 + MOD(t.seq, 500) / 10.0 AS amount,
  CONCAT('lab-order-', t.seq) AS note
FROM (
  SELECT a.d + 10*b.d + 100*c.d + 1000*d.d + 10000*e.d AS seq
  FROM lab_digits AS a
  CROSS JOIN lab_digits AS b
  CROSS JOIN lab_digits AS c
  CROSS JOIN lab_digits AS d
  CROSS JOIN lab_digits AS e
) AS t
ORDER BY t.seq;

-- Verify sample size and distribution; contains zero real data.
SELECT COUNT(*) AS total_rows FROM lab_orders;
SELECT tenant_id, status, COUNT(*) AS total
FROM lab_orders WHERE tenant_id=42
GROUP BY tenant_id, status;
~~~

**Distribution breakdown:** roughly 100 tenants with 1,000 rows each; statuses rotate by `seq DIV 100` yielding approximately **70% PAID / 20% NEW / 10% CANCELLED** per tenant. Timestamps advance from Oct 1, 2026 across ~28 hours. `tenant_id=42` is synthetic and unrelated to any real learner.

On small lab instances, reduce to four cross joins for **10,000 rows** and note dataset size in your report since small tables may still trigger sequential scans. **Do not arbitrarily load 10 million rows** or repeat bulk inserts without checking budgets.

### 11.4. Step 3 — Measure before adding the composite index

Run SQL while the table has **only the primary key**:

~~~sql
USE slow_sql_lab;

SELECT COUNT(*) AS total_rows FROM lab_orders;
SHOW INDEX FROM lab_orders;

EXPLAIN
SELECT id, created_at, amount
FROM lab_orders
WHERE tenant_id=42 AND status='PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;

EXPLAIN FORMAT=TREE
SELECT id, created_at, amount
FROM lab_orders
WHERE tenant_id=42 AND status='PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;

-- Actually executes SELECT: use ONLY in the lab database.
EXPLAIN ANALYZE
SELECT id, created_at, amount
FROM lab_orders
WHERE tenant_id=42 AND status='PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

**Expectation (not measured output):** the optimizer will likely pick `type=ALL` (full table scan and sort), `key=NULL`, with `rows` near total table size. Because MySQL optimizers vary, always record **actual observed results**. Never write claims like “100x faster” into reports without measuring.

Record in a table:

| Indicator | Before index — fill with observed output |
| --- | --- |
| `EXPLAIN.type` | ... |
| `EXPLAIN.key` | ... |
| Estimated rows | ... |
| `Extra` / TREE operators | ... |
| Actual rows/loops | ... |
| Actual time (ms) | ... |
| API p95/p99 if available | ... |
| RDS CPU / IOPS / connections | ... |

Repeat the query several times with identical parameters to observe warm-cache variance; if a lab load generator is available, compare at identical concurrency.

### 11.5. Step 4 — Create the candidate index

~~~sql
-- Note: DDL modifies schema and consumes I/O; lab only.
CREATE INDEX idx_tenant_status_created_id
ON lab_orders (tenant_id, status, created_at DESC, id DESC);

SHOW INDEX FROM lab_orders;
~~~

On MySQL 8.0/8.4 RDS, **descending indexes** are supported in InnoDB per engine specs. On MariaDB, MySQL 5.7, or other versions, `DESC` index syntax and behavior may differ; verify syntax and `EXPLAIN` before applying.

If you created this index in a prior run, **do not re-run `CREATE INDEX` and mistake “duplicate index name” for an optimization error**; inspect `SHOW INDEX` and clean up properly.

### 11.6. Step 5 — Re-measure the exact same query

~~~sql
EXPLAIN
SELECT id, created_at, amount
FROM lab_orders
WHERE tenant_id=42 AND status='PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;

EXPLAIN FORMAT=TREE
SELECT id, created_at, amount
FROM lab_orders
WHERE tenant_id=42 AND status='PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;

-- Lab only:
EXPLAIN ANALYZE
SELECT id, created_at, amount
FROM lab_orders
WHERE tenant_id=42 AND status='PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

**Expectation:** `key=idx_tenant_status_created_id` (if chosen by optimizer), index lookup/range access on tenant/status, fewer rows scanned, and elimination of heavy sorting. Because `amount` is also selected, InnoDB still performs clustered PK lookups, though `LIMIT 20` keeps lookups small. If the index is skipped, **do not immediately force `FORCE INDEX`**; check table statistics, value distribution, index definition, and cost estimates.

Comparison matrix:

| Metric | Before | After | Notes |
| --- | ---: | ---: | --- |
| Chosen index | Fill from `EXPLAIN` | Fill from `EXPLAIN` | Did the plan change? |
| Rows examined / actual rows | Measure | Measure | Fewer rows scanned? |
| `Using filesort` / Sort operator | Yes/no | Yes/no | Was sorting reduced? |
| Actual duration p50/p95 | Measure | Measure | Run multiple iterations |
| CPU/IOPS | Measure | Measure | Did bottlenecks shift? |
| Write TPS / `INSERT` latency | Measure | Measure | Is write overhead acceptable? |
| Table/index storage | Measure | Measure | How much did ESSD/backup footprint grow? |

**Never fabricate benchmark numbers.** At 100k rows on capable hardware, queries may finish in single-digit milliseconds; this lab teaches **plan analysis**, not production-scale benchmarking.

### 11.7. Step 6 — Test queries poorly served by the index

~~~sql
-- Filtering by status without leading tenant_id.
EXPLAIN SELECT id FROM lab_orders WHERE status='PAID' LIMIT 20;

-- Filtering tenant by time without filtering status.
EXPLAIN SELECT id FROM lab_orders
WHERE tenant_id=42
ORDER BY created_at DESC
LIMIT 20;

-- Applying a function on indexed created_at (hard to range seek).
EXPLAIN SELECT COUNT(*) FROM lab_orders
WHERE DATE(created_at)='2026-10-01';

-- Date range query requiring a different access pattern.
EXPLAIN SELECT COUNT(*) FROM lab_orders
WHERE created_at >= '2026-10-01'
  AND created_at < '2026-10-02';
~~~

These queries demonstrate that **an index tailored for one template does not optimize every template**. On small row counts, the optimizer may still pick table scans. Resist adding four extra indexes right away unless slow logs/APM justify prioritizing them.

### 11.8. Step 7 — Test keyset pagination and covering access

~~~sql
-- Covering projection: selects only columns inside the index.
EXPLAIN SELECT id, created_at
FROM lab_orders
WHERE tenant_id=42 AND status='PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;

-- Non-covering projection: adds amount.
EXPLAIN SELECT id, created_at, amount
FROM lab_orders
WHERE tenant_id=42 AND status='PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

Compare `Extra` or TREE nodes to see whether full-row lookups occur. Then take a cursor from page 1:

~~~sql
-- Example: substitute real created_at/id from the last row of page 1.
SELECT id, created_at
FROM lab_orders
WHERE tenant_id=42 AND status='PAID'
  AND (
    created_at < '2026-10-02 02:00:00'
    OR (created_at = '2026-10-02 02:00:00' AND id < 50000)
  )
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

**The illustrative literal cursor may not match your populated dataset** and thus might not return 20 rows. In the lab, pull the **actual cursor** from page 1 rather than treating the literal example as a complete pagination test.

### 11.9. Step 8 — Clean up lab data

After saving results and confirming the database/tables **belong solely to this lab and are not shared**, run:

~~~sql
-- DESTRUCTIVE ACTION: DO NOT run outside the approved lab DB.
USE slow_sql_lab;
DROP TABLE IF EXISTS lab_order_items;
DROP TABLE IF EXISTS lab_orders;
-- lab_digits is TEMPORARY and disappears when the session closes.
-- Only authorized DBAs should consider DROP DATABASE slow_sql_lab
-- after verifying no shared resources remain.
~~~

**Do not habitually run `DROP DATABASE`** on shared instances. RDS instances and DAS SQL Explorer/Audit if enabled may keep accruing charges; inspect Billing and clean up lab resources properly.

## 12. PostgreSQL, SQL Server, and MariaDB: same principles, different tools

### 12.1. RDS PostgreSQL

PostgreSQL offers several plan modes:

~~~sql
-- PostgreSQL syntax; do not run in MySQL.
EXPLAIN
SELECT id, created_at
FROM orders
WHERE tenant_id=42
ORDER BY created_at DESC
LIMIT 20;

-- ANALYZE executes the SELECT; use safely in a lab DB.
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, created_at
FROM orders
WHERE tenant_id=42
ORDER BY created_at DESC
LIMIT 20;
~~~

Common plan nodes:

| PostgreSQL node | Meaning |
| --- | --- |
| `Seq Scan` | Sequential table scan; valid when tables are small or selectivity is low |
| `Index Scan` | Index lookup potentially followed by heap fetches |
| `Index Only Scan` | Reads from index alone; may still check heap depending on the visibility map |
| `Bitmap Index Scan` + `Bitmap Heap Scan` | Collects row pointers from index, reads heap pages sequentially |
| `Nested Loop` | Row-by-row join, suited to small outer sets with indexed inner lookups |
| `Hash Join` | Builds a hash table for larger multi-row joins |
| `Sort` / `Aggregate` | Sorting/grouping, potentially spilling from work_mem to disk |

**`EXPLAIN (ANALYZE)` executes the SQL**, not just planning. In PostgreSQL, even wrapping DML in `BEGIN; ... ROLLBACK;` may leave sequence increments or external side effects un-reverted, so this lesson **restricts lab guidance strictly to `SELECT`**.

PostgreSQL differs from MySQL in features like **partial indexes, expression indexes, `INCLUDE` columns, and GIN/GiST/BRIN indexes**. Multi-column B-trees excel on leading prefixes, while newer PostgreSQL versions support **skip scans** under specific conditions. Do not transpose MySQL claims about `Using index` or `type=ref` onto PostgreSQL `EXPLAIN`.

RDS PostgreSQL offers **DAS Slow Query Logs**, SQL Explorer and Audit, and conditional automatic SQL optimization depending on **High-availability Edition, DAS Enterprise, and Region**. Before enabling auditing, `pg_stat_statements`, or lowering `log_min_duration_statement`, check permissions, overhead, retention, and billing.

### 12.2. RDS SQL Server

In **SQL Server**, use:

- **Estimated Execution Plan** (`SHOWPLAN`) to inspect the operator tree without running statements under that mode.
- **Actual Execution Plan** and `SET STATISTICS IO/TIME` to observe logical reads and execution times when SQL actually runs.
- **Query Store** to track plan history and regressions where edition/permissions support it.
- **Missing-index hints** purely as review suggestions—not commands to blindly create every suggested index.

Example T-SQL reading an **estimated** plan in separate batches (client must support batch splitting):

~~~sql
-- T-SQL for SQL Server; do not run on MySQL/PostgreSQL.
SET SHOWPLAN_XML ON;
GO

SELECT TOP (20) id, created_at
FROM dbo.orders
WHERE tenant_id = 42 AND status = 'PAID'
ORDER BY created_at DESC, id DESC;
GO

SET SHOWPLAN_XML OFF;
GO
~~~

**`GO` is a client batch separator** (used by SSMS/sqlcmd), not T-SQL interpreted by the server engine. DMS or other SQL clients may require separate execution mechanisms. Actual plans and `SET STATISTICS IO/TIME` **actually execute the query**; avoid heavy runs outside maintenance windows.

RDS SQL Server supports **DAS Slow SQL** in documented Regions and storage editions; do not assume legacy SQL Server 2008 R2 or all Regions include identical features. For T-SQL and complex stored procedures, check operator spills, missing indexes, parameter sniffing/plan cache issues, and SQL Server lock waits.

### 12.3. RDS MariaDB

MariaDB provides `EXPLAIN`, with certain versions supporting `ANALYZE` or `EXPLAIN FORMAT=JSON` using MariaDB-specific syntax. **Do not copy MySQL 8.4 `EXPLAIN ANALYZE` syntax** directly to MariaDB without checking the version docs. Verify:

- Optimizer statistics and active storage engine (InnoDB/Aria/etc.).
- Support for descending indexes, expression/functional indexes, and online DDL.
- Slow query log thresholds and available RDS/DAS diagnostics.
- Plan output for filesort/temporary tables and index access interpreted per MariaDB manuals.

### 12.4. Cross-engine tool translation table

| Need | MySQL 8.0/8.4 | PostgreSQL | SQL Server | MariaDB |
| --- | --- | --- | --- | --- |
| Estimated plan | `EXPLAIN`, `TREE`/`JSON` | `EXPLAIN` | Estimated Execution Plan / `SHOWPLAN` | Version-specific `EXPLAIN` |
| Actual execution plan | `EXPLAIN ANALYZE` | `EXPLAIN (ANALYZE, BUFFERS)` | Actual Execution Plan | `ANALYZE` or supported equivalent |
| Key fields to inspect | `type`, `key`, `rows`, `Extra` | Scan nodes, actual rows, buffers | Seek/Scan, logical reads, spills | Type/key/rows and optimizer notes |
| Long-term statistics | DAS / Performance Schema / SQL Explorer | DAS / `pg_stat_statements` where supported | Query Store / DMVs / DAS | DAS / logs / engine views |
| Specialized indexes | Composite/functional/covering InnoDB | Partial/GIN/GiST/BRIN/`INCLUDE` | Included columns / filtered indexes | Verify version and storage engine |
| Online index DDL | `ALGORITHM`/`LOCK` per operation | `CREATE INDEX CONCURRENTLY` conditionally | `ONLINE=ON` per edition/operation | Per syntax/version |
| Caution | `EXPLAIN ANALYZE` executes SQL | `ANALYZE` executes SQL; `CONCURRENTLY` has transaction limits | Actual plan executes SQL | Do not blindly copy MySQL 8.4 syntax |

**Across all engines:** measure latency, rows, I/O, locks, and functional correctness before and after. Core concepts carry over, whereas **SQL syntax and index maintenance mechanics differ**.

## 13. Monitoring, SQL data security, and cost control

### 13.1. Essential slow SQL dashboard metrics

| Group | Metrics | Question answered |
| --- | --- | --- |
| **Application** | API p50/p95/p99, timeouts, error rate | Did users actually benefit after tuning? |
| **SQL templates** | Calls, avg/p95 time, cumulative time, rows examined | Which query drives the largest total load? |
| **Execution plans** | Chosen index, estimated vs actual rows, sorts/temp tables | Did the optimizer flip plans after a release? |
| **Database compute** | CPU, memory, cache/buffer hit rate, DB load | Did tuning relieve resource saturation? |
| **Storage** | IOPS, throughput, disk latency, free space | Did a new index increase write I/O or capacity usage? |
| **Connections** | Active/idle DB sessions, Hikari active/pending, errors | Are slow queries holding connections too long? |
| **Locking** | Lock waits, deadlocks, oldest active transaction | Is slowness caused by locks rather than missing indexes? |
| **Replication** | Read replica lag, HA health, switchover events | Did DDL/write overhead induce lag or HA risk? |
| **DAS/Logs** | Slow log volume, SQL Explorer size, retention, exports | Is diagnostic retention adequate and affordable? |
| **Cost** | RDS instance/storage, DAS, backups, data transfer | Did indexing avoid scaling up while meeting SLOs? |

A good query change reduces **total work performed**—showing up as **lower CPU/IOPS, fewer locks, and higher throughput**, not merely saving milliseconds in isolation. If API p95 stays high because of Hikari pool waits, DB tuning alone isn't enough.

### 13.2. Defining measurable SLOs

**Illustrative** target metrics (adjust per application):

| Component | Sample SLO | Measurement method |
| --- | --- | --- |
| “Recent orders” API | p95 < 200 ms at 200 RPS | APM/tracing, load tests |
| Order list SQL | p95 < 40 ms, no full scans as data grows | DAS/slow SQL/APM + `EXPLAIN` |
| RDS CPU | Below alert threshold during peak hours | RDS Monitoring |
| DB connections | Adequate headroom for failover/bursts | Active sessions + app pool metrics |
| Write throughput | No > 10% regression after adding index (assumed) | Compare TPS / commit latency |
| Zero regressions | No rise in deadlocks, timeouts, or replica lag | Before/after metrics |

Numbers like 200 ms, 40 ms, 200 RPS, and 10% are **illustrative lab criteria, not official Alibaba Cloud SLAs**. Payment flows during checkout may demand tighter targets, while background reports allow looser ones.

### 13.3. SQL auditing and security

Slow logs and SQL Explorer can record **literal parameters** like emails, student IDs, payment records, or tokens if concatenated into SQL strings. Therefore:

- **Use prepared statements** and never concatenate user input into SQL literals.
- Scope RAM/DAS/DMS access strictly to investigators on a least-privilege basis.
- Enforce retention, export, and storage controls; forbid pasting raw SQL containing PII into public tickets.
- Prefer **normalized SQL templates/fingerprints** and anonymized IDs in reports.
- Never leave the **general query log** enabled long-term just “to capture everything”; it spikes storage, I/O, and log volume.
- Before enabling SQL Explorer and Audit, review **DAS Enterprise/O&M charges**, Region availability, and cost alerts.
- Log all index/parameter changes with owner, timestamp, rationale, evidence, and rollback plans.

### 13.4. Cost trade-offs and sustainability

A targeted index can slash I/O and avoid upgrading RDS from 4 vCPUs to 8 vCPUs, yet adds storage and write costs. Weigh changes via this directional formula:

\[
\Delta C_{\text{total}} =
\Delta C_{\text{RDS compute/IO}}
+ \Delta C_{\text{storage/backup}}
+ \Delta C_{\text{DAS/logs}}
+ \Delta C_{\text{engineering/operations}}.
\]

There is no uniform price across Regions, editions, and storage tiers. **Never promise “adding an index cuts the bill by 50%”**; compare Billing before/after under the same workload and account for index build/maintenance overhead. Once SQL is optimized yet peak workloads still saturate CPU/IOPS, **scaling the instance or storage** may be the right next step.

## 14. Troubleshooting and slow SQL runbook on RDS

### 14.1. Symptom-to-cause reference matrix

| Symptom | Likely causes | Safe investigation steps |
| --- | --- | --- |
| High RDS CPU, large rows examined | Missing composite index, full table scan, N+1 queries | DAS slow logs/templates, `EXPLAIN`, APM |
| Query has index yet stays slow | Low selectivity, full index scan, excessive row lookups | `key`/`type`/`rows`/`Extra`, actual rows/loops |
| SQL degrades as table grows | Suboptimal index, stale stats, deep `OFFSET` | `EXPLAIN` on realistic data, keyset pagination |
| `Using filesort` appears | `ORDER BY` mismatches index or optimizer picks sort | Measure sort size/time; filesort is not always bad |
| `Using temporary` spikes | `GROUP BY`, `ORDER BY`, `DISTINCT`, derived tables | Inspect temp table spills and query structure |
| Slow SQL with low CPU | Lock waits, disk latency, network, or pool waits | Wait metrics, blockers, IOPS, Hikari |
| Write transactions hang | Long transactions, row locks, deadlocks/retries | Transaction timeline, lock graph, `UPDATE` filter index |
| `INSERT` slows after adding index | Write amplification, IOPS cap, overly wide index | Compare TPS, I/O, index size, rollback plan |
| DDL stalls for minutes | Metadata locks from long transactions | Inspect active sessions; never kill blindly |
| Different plans across tenants | Data skew/cardinality differences across parameters | `EXPLAIN` with representative bind values, statistics |
| API slow while SQL is fast | Network, serialization, N+1, or pool queuing | Distributed traces, SQL count per request |
| `EXPLAIN` shows `key=NULL` | Scan chosen, index incompatible with `WHERE` | Check schema, stats, predicate selectivity |
| `rows` estimate far off actual | Stale stats, correlation, missing histograms | Evaluate `ANALYZE TABLE`/stats per change process |
| Slow log appears empty | High threshold, collection lag, or logagent cleared table | Check Console/DAS/threshold beyond `mysql.slow_log` |
| SQL Explorer unavailable | DAS Enterprise off, unsupported engine/Region/edition | Check Console, permissions, and billing |
| Query regresses after engine upgrade | Optimizer, `sql_mode`, stats, or collation changes | Compare execution plans, upgrade logs, rollback |
| Wrong results after rewrite | Altered `NULL` semantics, `JOIN` fanout, missing `DISTINCT` | Compare row counts/outputs, integration tests |
| Read replica returns stale data | Replication lag | Route read-after-write to primary or consistency mode |
| RDS runs out of disk after index | Index/temp file/storage growth | Storage metrics, headroom, avoid hasty drops |
| SQL Server plan shows spills | Memory grant/estimate error, large sorts/hashes | Actual plan, Query Store, IO/TIME |
| PostgreSQL shows `Seq Scan` | Potentially optimal for small tables or broad filters | `EXPLAIN (ANALYZE, BUFFERS)`, stats |
| MariaDB `ANALYZE` syntax error | Version-specific syntax mismatch | Check MariaDB docs/version |
| Workload worsens after DAS auto-tune | Auto-created index harmed writes or other query plans | Change logs, controlled index rollback |

### 14.2. 15-step runbook for p95 query alerts

1. **Confirm scope:** which API, tenant, timeframe, Region, and Instance ID.
2. Assess impact: are payments/enrollments failing, and how long has the SLO been breached?
3. If an outage is live, prioritize **availability first**: rate-limit batch/reporting jobs, use valid caches, and dampen read storms per runbook—avoid running ad-hoc DDL immediately.
4. Use APM to separate DB execution time from **pool wait/network/serialization**.
5. Inspect RDS Monitoring: CPU, memory, IOPS, throughput, connections, lock waits, free space.
6. Open RDS Slow Query Logs/DAS for the **exact same window**, grouping by SQL template.
7. Rank by **cumulative execution time**, p95, rows examined, and business criticality.
8. Extract a representative query sample and parameters/tenant without exposing PII in logs/tickets.
9. Run estimated `EXPLAIN` first; where safe on `SELECT`, inspect `EXPLAIN ANALYZE` in lab/staging.
10. Formulate a hypothesis: missing index, wrong column order, N+1, deep offset, non-SARGable filter, locking, or I/O saturation.
11. Propose **one change**, document expected impact, and assess side effects on writes and constraints.
12. Test repeatedly on production-like data, comparing plans, latency, I/O, and locks.
13. Approve rollout inside a maintenance window using Online DDL, feature flags, or canary deploys.
14. Monitor API p95/p99, SQL rows examined, CPU/IOPS, write TPS, lag, and cost; roll back on regressions.
15. Document the postmortem and update dashboards/query reviews to prevent recurrence.

### 14.3. What NOT to do when SQL slows down

- **Never run `KILL QUERY` in production** without checking if it is a DML write, its rollback cost, and business consequences.
- **Never permanently set `long_query_time=0`** on RDS just to collect every SQL statement.
- **Never run `EXPLAIN ANALYZE` on `UPDATE`/`DELETE`** assuming zero side effects.
- **Never blindly apply `FORCE INDEX`** when `key=NULL` without testing realistic data distributions.
- **Never add heaps of overlapping indexes** solely because DAS recommended them or one benchmark looked good.
- **Never push read-after-write flows onto replicas** when business correctness requires strong consistency.
- **Never expose public RDS endpoints** or grant broad DBA admin rights just to run diagnostics.
- **Never ignore permissions and retention** on SQL audit logs containing personal information.

## 15. Case study, capstone exercises, and official resources

### 15.1. Scenario: Course registration API slows down at enrollment launch

An online learning platform on ACK uses **RDS MySQL 8.4 High-availability Edition** in a Region supporting this version. The `orders` table holds 8 million rows with columns `tenant_id, student_id, status, created_at, amount, note`. Order listing query:

~~~sql
SELECT *
FROM orders
WHERE tenant_id = ?
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 50 OFFSET 20000;
~~~

Assumed observations: API p95 is **1.7 seconds**, RDS CPU is high, and execution count is 3,000 calls/minute. The DBA discovers only separate single-column indexes `(tenant_id)`, `(status)`, and `(created_at)`. There are several small tenants, while the largest tenant holds nearly 40% of rows. The app uses Spring Data JPA with lazy items.

**Tasks:**

1. List potential bottlenecks **outside indexing**: pool waits, N+1, replica lag, networking, lock waits.
2. In RDS/DAS, which **SQL template** and metrics would you prioritize?
3. Compare **execution count × average latency** against p95 SQL latency and total API impact.
4. Write MySQL `EXPLAIN` and `EXPLAIN FORMAT=TREE` commands for the query.
5. Propose a composite index over **tenant/status/created_at/id**, explaining why `(status)` alone has weak selectivity.
6. Rewrite `SELECT *` into a targeted projection and dual-key sort `created_at, id`.
7. Convert deep offset pagination to keyset pagination if the UI permits; specify fields required in the cursor.
8. Why might the optimizer choose different plans for the largest vs smallest tenant?
9. Explain the difference between `EXPLAIN.rows` and actual rows/loops in `EXPLAIN ANALYZE`.
10. Plan Online DDL execution, free disk headroom, write TPS, replication lag, and maintenance window.
11. After creating the index, design a before/after benchmark matrix for `SELECT` and write paths—**do not invent percentage gains**.
12. Eliminate N+1 fetches for order items without breaking pagination counts via joined row multiplication.
13. If DAS automatic SQL optimization recommends adding a second index largely overlapping an existing one, how should you respond?
14. Design a rollback plan if the new index increases insert latency or regresses another query's plan.
15. Specify dashboards tracking p95 SQL/API, rows examined, CPU, IOPS, Hikari waits, and costs.
16. Define who gets access to audit logs, who can create indexes, and how to safeguard PII in SQL parameters.

### 15.2. Evaluation rubric

| Criterion | Required evidence |
| --- | --- |
| Accurate diagnosis | Separates CPU/IO scans, lock waits, pool waits, and ORM N+1 |
| Telemetry | Includes SQL fingerprints, call counts, latency, rows examined, resource baselines |
| Plan reading | Explains `type`/`key`/`rows`/`Extra` and estimated vs actual |
| Indexing | Proposes leading-equality + sort/range candidate without index sprawl |
| SQL rewrite | Preserves correctness, NULL semantics, projection, deterministic pagination |
| Safe DDL | Covers backups, engine-supported Online DDL, disk space, maintenance, approvals |
| Regression prevention | Measures reads and writes, QPS/TPS, lag, storage, and cost |
| Rollback readiness | Actionable rollback plan for harmful indexes/plans |
| Security | Zero PII/secrets in logs, least-privilege RAM/SQL permissions |
| End-to-end focus | Improves real API p95 rather than just polishing one `EXPLAIN` |
| Multi-engine awareness | Recognizes distinct tooling in PostgreSQL, SQL Server, and MariaDB |
| Lab execution | Synthetic data, before/after plans, and controlled cleanup |

### 15.3. Self-check questions

1. Does the slow query log capture every SQL statement consuming significant CPU?
2. Can a 10 ms query called 100,000 times be riskier than a 2-second query called twice?
3. When API p95 spikes while SQL execution time remains low, what should you check?
4. Why is `rows` in `EXPLAIN` not the actual number of rows read?
5. Does `EXPLAIN ANALYZE` execute the SQL query?
6. Does `type=ALL` in MySQL always prove a defect?
7. How does `Extra: Using index` differ from `Using index condition`?
8. Can an index on `created_at` always eliminate sorting?
9. Does composite index `(tenant_id, status, created_at)` serve queries filtering solely on `status` as well as leading-prefix queries?
10. Is “put the highest-cardinality column first in an index” always true?
11. Why does `DATE(created_at)=...` usually inhibit an index range seek?
12. Can `LIKE '%abc%'` leverage a standard B-tree prefix seek?
13. What covering-index benefit can be lost when using `SELECT *`?
14. Does a `JOIN` with `LIMIT 20` always return 20 distinct orders?
15. Can adding indexes alone solve Hibernate N+1 queries?
16. Why is `OFFSET 50000` still slow even with an ordered index?
17. During RDS HA failover, does a good query plan prevent connections from resetting?
18. Why does Online DDL not mean zero metadata locking?
19. Can adding an index make `INSERT`/`UPDATE`/`DELETE` heavier?
20. If DAS recommends an index automatically, are review and rollback plans still necessary?
21. Why does an empty `mysql.slow_log` table on RDS not prove zero slow queries exist?
22. Does RDS MySQL Basic include full DAS SQL diagnostics/optimization like HA Edition?
23. Does PostgreSQL `EXPLAIN (ANALYZE, BUFFERS)` share identical syntax with MySQL `EXPLAIN ANALYZE`?
24. How do SQL Server estimated/actual plans and Query Store differ from MySQL `Extra`?
25. Why must query tuning evaluate **API p95 + total workload cost** rather than single-SQL execution time?

**Answer guidance:** (1) no, depends on threshold, call count, and workload; (2) yes; (3) pool/network/serialization/APM; (4) optimizer estimate; (5) yes; (6) no, small tables or low selectivity can favor scans; (7) covering access vs index condition pushdown; (8) no; (9) usually not; (10) no; (11) function applied to column; (12) no for standard B-trees; (13) requires full-row lookups; (14) no, JOIN multiplies rows; (15) no, requires fixing query/fetch pattern; (16) must skip past many index entries; (17) no; (18) DDL phases still take metadata locks; (19) yes; (20) yes; (21) logagent collects/clears rows, plus threshold and pipeline behavior; (22) no; (23) different syntax, same actual-measurement concept; (24) distinct tools and plan operators; (25) system-wide impact determines real value.

### 15.4. Summary

Slow queries on RDS are rarely just an isolated `SELECT` crossing a threshold. They reflect **relationships among data distribution, query shape, engine execution plans, concurrency, lock/resource limits, and application behavior**. A sustainable workflow follows **observe → isolate SQL template → explain plan → test index/rewrite → compare before/after → deploy safely → monitor for regressions**.

Composite indexes shine when aligned with real access patterns; covering indexes cut row lookups; proper query rewrites unlock index seeks—yet DDL and indexes always introduce write, storage, and operational costs. On Alibaba Cloud, combining **RDS Monitoring, Slow Query Logs, DAS SQL Explorer and Audit, DMS**, and Spring Boot instrumentation helps pinpoint bottlenecks before paying for extra CPU/IOPS. For engines beyond MySQL, apply the **native tooling and syntax of PostgreSQL, SQL Server, or MariaDB**.

### 15.5. Official reference documentation (re-verify by Region, engine, and version)

**Alibaba Cloud RDS / DAS:**

- [RDS MySQL — Slow query log analysis](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-slow-query-analysis-feature-for-an-apsaradb-rds-for-mysql-instance)
- [RDS MySQL — View error logs and slow logs](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/view-error-logs-and-slow-logs)
- [RDS MySQL — Collection policy for slow query logs](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/rds-collection-policy-for-slow-logs-in-rds)
- [RDS MySQL — SQL Explorer and Audit](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-sql-explorer-and-audit-feature-on-an-apsaradb-rds-for-mysql-instance)
- [RDS MySQL — Troubleshoot slow SQL statements](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/troubleshoot-slow-sql-statements-on-an-apsaradb-rds-for-mysql-instance)
- [RDS MySQL — SQL performance optimization and diagnosis](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/performance-optimization-and-diagnosis)
- [RDS MySQL — Automatic SQL optimization](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-automatic-sql-optimization-feature-for-an-apsaradb-rds-for-mysql-instance)
- [RDS MySQL — Query governance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-query-governance-feature-for-an-apsaradb-rds-for-mysql-instance)
- [DAS — Global slow query log analysis](https://www.alibabacloud.com/help/en/das/user-guide/slow-log-legacy)
- [DAS — Automatic SQL optimization and conditions](https://www.alibabacloud.com/help/en/das/user-guide/automatic-sql-optimization)
- [RDS PostgreSQL — Slow SQL analysis](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/use-the-slow-query-log-analysis-feature-for-an-apsaradb-rds-for-postgresql-instance)
- [RDS PostgreSQL — SQL Explorer and Audit](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/sql-insight-and-audit)
- [RDS PostgreSQL — Automatic SQL optimization](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/use-the-automatic-sql-optimization-feature-for-an-apsaradb-rds-for-postgresql-instance)
- [RDS SQL Server — Slow SQL analysis](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-sql-server/use-the-slow-query-analysis-feature-for-an-apsaradb-rds-for-mysql-instance-1)

**Database engine references:**

- [MySQL 8.4 — EXPLAIN and EXPLAIN ANALYZE](https://dev.mysql.com/doc/refman/8.4/en/explain.html)
- [MySQL 8.4 — EXPLAIN output and Extra](https://dev.mysql.com/doc/refman/8.4/en/explain-output.html)
- [MySQL 8.4 — Multiple-column indexes](https://dev.mysql.com/doc/refman/8.4/en/multiple-column-indexes.html)
- [MySQL 8.4 — How MySQL uses indexes](https://dev.mysql.com/doc/refman/8.4/en/mysql-indexes.html)
- [PostgreSQL — EXPLAIN statement](https://www.postgresql.org/docs/current/sql-explain.html)
- [PostgreSQL — Multicolumn B-tree indexes](https://www.postgresql.org/docs/current/indexes-multicolumn.html)
