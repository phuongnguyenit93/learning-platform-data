# Isolating Reporting Workloads to Protect Transaction Latency

Online Transaction Processing (OLTP) and Online Analytical Processing (OLAP) systems often share data while having vastly different access patterns. Transactions typically read or update a small number of rows and require fast, consistent responses. Reports typically scan many rows, join multiple tables, aggregate data, and can run for seconds or minutes. When both workloads run on the same resources, a heavy report can consume CPU, memory, I/O, workers, buffer cache, or locks, pushing transaction p95 and p99 latencies upward even when transactional SQL has not changed.

In DATABASE_PERFORMANCE, isolating reporting workloads means designing execution paths, resource limits, and scheduling policies so analytical queries do not degrade transaction SLOs. Isolation can be achieved through read replicas, separate data warehouses, in-database resource governance, dedicated connection pools, admission control, report scheduling, and pre-aggregated data. No single mechanism solves every form of contention: read replicas offload most I/O and CPU yet introduce synchronization lag; resource groups cap certain resources yet do not necessarily govern all I/O; queues cap concurrency yet do not make individual queries faster.

The goal is protecting transactional latency and throughput while delivering reports within agreed data freshness and completion time targets. Design should start from workloads and SLOs, then select appropriate isolation layers, measure impact, and test under increasing load.

## 1. Differences Between Transactional and Analytical Workloads

### 1.1. OLTP transactional workloads

OLTP serves frequent operational actions such as creating orders, updating inventory, recording payments, logging in, or changing status. Typical characteristics:

- Accessing a small number of rows by primary key or highly selective index.
- Short transactions, typically consisting of a few reads/writes.
- High request concurrency and high frequency.
- Low latency requirements, especially at p95 and p99.
- Strict consistency and clear integrity rules.
- Certain rows or keys can become hotspots when many requests update them concurrently.

For OLTP, an extra 100 ms per query can slow an entire API processing chain, hold connections longer, and build queues at the application tier.

### 1.2. OLAP analytical workloads

OLAP serves reports, dashboards, trend analysis, reconciliations, forecasting, and exploratory queries. Typical characteristics:

- Reading many rows or multiple partitions.
- Joining multiple tables and aggregating by groups.
- Using sorts, hash joins, hash aggregates, or window functions.
- Potentially requiring large workspace memory and spilling to temporary storage.
- Long runtimes and large result sets.
- Many users running similar reports simultaneously at start-of-day or end-of-day.

A monthly revenue report might read tens of millions of rows while an order-creation API needs to read one customer and insert one order. Both queries sharing a database can contend for CPU, I/O, and buffer cache even when they never touch the same row.

### 1.3. Same data, different goals

OLTP is tuned for small operations, short transactions, and predictable latency. OLAP is tuned for wide data scans, sequential scans, compression, and aggregation. An index design or storage layout optimal for OLTP is rarely optimal for reporting.

For example:

| Characteristic | OLTP | OLAP |
|---|---|---|
| Access pattern | Point lookups, small ranges | Large scans, multi-dimensional |
| Writes | Frequent, short transactions | Usually batch loads or summary updates |
| Latency | Milliseconds to hundreds of ms per SLO | Seconds to minutes depending on report |
| Indexes | Selective keys, fast lookups and updates | Scans, partition pruning, columnar or analytical indexes |
| Concurrency | Many short transactions | Lower count, yet each query consumes heavy resources |
| Primary goal | Transaction p95/p99 and throughput | Completion time, freshness, and report accuracy |

Do not apply the same time budget or priority level to both workload types when business requirements differ.

## 2. Why Do Reports Slow Down Transactions?

### 2.1. CPU contention

Reporting queries can consume heavy CPU for joins, sorts, aggregates, expressions, decompression, and data processing. When the database is near CPU saturation, reports force short transactions to wait for scheduling.

Common symptoms:

- Database CPU spikes when reports start.
- High CPU time on analytical queries.
- Transaction throughput drops or p95 rises at the same time.
- Wait events tied to CPU scheduling or runnable queues increase depending on the DBMS.

### 2.2. I/O contention

Full scans or large range scans generate heavy read volume. When storage hits IOPS or throughput limits, even a transactional query reading a few pages waits longer.

A report can cause zero lock contention and still slow down OLTP by competing for reads on the same volume, storage pool, or device. Checking only lock waits misses this major cause.

### 2.3. Memory pressure and spills

Hash joins, sorts, and aggregates require workspace memory. If queries receive large memory grants or exceed allocated memory, the engine spills data to tempdb, temporary tablespaces, or temp files. Spills generate extra I/O and lengthen runtimes.

When multiple reports run concurrently, combined workspace memory can grow large even if each individual query looks reasonable. The database may have to shrink memory grants for other queries, increase spilling, or suffer memory pressure.

### 2.4. Cache pollution

A large scan can bring many rarely reused pages into the buffer cache, evicting hot transactional pages. After the report finishes, OLTP queries must re-read those pages from storage.

The impact can linger after the report completes. Measure physical reads and cache behavior before, during, and after reports to identify cache pollution.

### 2.5. Locks and long-running transactions

A long-running report can hold snapshots or locks depending on isolation level and engine. If a report uses locking reads or runs inside a long transaction, it can block updates or delay row-version cleanup.

Under MVCC, read queries usually reduce blocking with writers, yet are not free: long snapshots pin old versions, raising vacuum/undo pressure or causing apply conflicts on replicas. Understand your DBMS's isolation and read-consistency semantics.

### 2.6. Connections and workers

A long-running report holds a connection and worker thread far longer than a typical transaction. If reports share a connection pool with APIs, a few reports can exhaust available connections, forcing OLTP requests to wait at the application even when the database still has spare capacity.

Separate pools enforce per-workload connection caps. However, separate pools alone do not isolate CPU or I/O if both pools hit the same database instance.

## 3. Defining SLOs and Budgets per Workload

Before picking an architecture, define clearly what must be protected:

- Transaction API p50, p95, and p99 latency.
- Transaction throughput and error rate.
- Maximum transaction duration.
- Acceptable timeout and lock-wait rates.
- Report completion time.
- Report data freshness, such as max 1 minute, 5 minutes, or 1 hour lag.
- Allowed reporting time windows.
- Reporting user concurrency.

For example, an e-commerce system might define:

| Target | Transactional path | Reporting |
|---|---|---|
| Latency target | p95 under 200 ms | Most reports under 30 seconds |
| Concurrency | Many short requests | Max 4 heavy queries concurrently |
| Data freshness | Current primary data | Max 2 minutes lag |
| Priority | High | Medium |
| Timeout | Per API deadline | Per report category |

Numbers are illustrative only. SLOs must be agreed upon with business stakeholders and validated under real load. If financial close reports require up-to-the-moment committed data, freshness may outweigh running on a lagging replica.

### 3.1. Classifying reporting queries

Not every read query is OLAP. Categorize them:

- Point/small lookups serving operational UI screens.
- Small interactive reports with selective filters and short runtimes.
- Aggregate reports reading multiple partitions or months.
- Large exports generating files with millions of rows.
- Ad hoc queries authored by users.

Each category needs different concurrency caps, timeouts, priorities, and data sources. A lookup on a replica may still demand low latency; a long export should run asynchronously and deliver results via file/object storage.

## 4. Workload Isolation Layers

Isolation can be layered from minimal changes to major architectural separation:

1. Cap concurrency, timeouts, and queuing in the application.
2. Separate connection pools and workload identities.
3. Use database resource groups or workload management.
4. Offload reads using read replicas.
5. Offload analytics using a separate data warehouse or analytical engine.
6. Use summary tables, materialized views, or data marts to reduce queries against transactional data.

Layers can be combined. For instance, interactive reports read from a replica, large exports run on a warehouse, while resource groups cap ad hoc queries on the replica.

## 5. Offloading Reads with Read Replicas

A read replica is a copy of data updated from the primary via replication. Applications route read queries to replicas, reducing read CPU and I/O on the primary.

High-level architecture:

~~~mermaid
flowchart LR
    API[Transactional API] --> P[Primary database]
    P -->|WAL / binlog / redo| R[Read replica]
    P -->|CDC or ETL| W[Data warehouse]
    Report[Dashboards and reports] --> R
    Export[Large exports and deep analytics] --> W
~~~

The primary continues processing transactions and emitting change logs. Replicas apply logs to update readable data. The warehouse receives data via CDC/ETL and can reorganize schemas for analytical queries.

### 5.1. Benefits

- Offloads most read CPU and I/O from the primary.
- Supports creating multiple replicas for different workload groups.
- Allows tuning configurations and read indexes for reporting queries if supported by the architecture.
- Reduces risk of a large report scan directly impacting primary transactions.
- Enables dedicated reporting pools and independent concurrency caps.

### 5.2. Limitations of replicas

Replicas do not always hold the latest committed data. Under asynchronous replication, there is a delay between primary commit and replica apply. Reports may read slightly older data than the primary.

Replicas also consume CPU and I/O applying logs. If heavy reports saturate replica resources, replication apply slows down and lag climbs. On some engines, long-running reads can also conflict with applying changes or pin old row versions.

Do not route every SELECT blindly to replicas. Read-your-writes flows, payment status checks, or inventory checks requiring freshly committed state may need the primary or a mechanism waiting for the replica to catch up.

### 5.3. Read-after-write policies

A workflow might:

1. Write an order on the primary.
2. Receive commit confirmation.
3. Immediately read the order to display its status.

If step 3 hits a lagging replica, the user may not see the newly created record. Options:

- Read from the primary for a short window after writing.
- Attach a session consistency token or commit position and wait for the replica to apply up to that point if supported by the engine.
- Route only reports with compatible freshness requirements to replicas.
- Return the written state directly from the transaction result instead of re-reading immediately.

Policies must live explicitly in the data access layer rather than letting each endpoint guess.

### 5.4. Monitoring replication lag

Track:

- Apply delay duration.
- Gap between received logs and applied logs.
- Replication throughput.
- Log queue or backlog.
- Replica health and apply errors.
- Reporting query latency.

Set routing thresholds: if lag exceeds acceptable freshness, stop sending freshness-sensitive reports to that replica or route to an appropriate source. Do not dump all reports back onto the primary uncontrollably during replica lag; that can overload the primary right when the system is already stressed.

## 6. Offloading to an Analytical Data Warehouse

When reports need massive scans, ad hoc queries, or multi-year history, read replicas may still fall short. A separate data warehouse or analytical database establishes strict resource boundaries and an OLAP-friendly data model.

### 6.1. CDC/ETL pipeline

- CDC captures changes from transaction logs or equivalent mechanisms.
- ETL/ELT transforms, cleanses, normalizes, and loads data into the warehouse.
- Data marts or fact/dimension tables support analytical dimensions.
- Dashboards and BI tools query the warehouse instead of the primary.

### 6.2. Benefits

- Separates CPU, memory, I/O, and storage from the transactional database.
- Enables columnar storage, partitioning, compression, and clustering tailored for scans.
- Retains long history without bloating OLTP tables.
- Runs ad hoc queries and large exports without tying up API connections.
- Shapes data into cleaner analytical models.

### 6.3. Costs and limitations

- Requires operating CDC/ETL pipelines and monitoring ingestion failures.
- Data usually lags behind the primary.
- Requires managing schema evolution, backfills, and late-arriving data.
- Incurs separate storage, compute, and administration costs.
- Requires defining deletion, security, masking, and retention rules in the warehouse.

A warehouse makes sense when analytical volume and complexity justify a dedicated platform. You do not need to build a warehouse just to run one small report a day.

## 7. Resource Governance on a Shared Database

When replicas or a warehouse are not yet feasible, resources can be bounded by user, role, workload group, or service class. The goal is ensuring transactional queries retain priority and reporting queries cannot monopolize all resources.

### 7.1. PostgreSQL

PostgreSQL provides per-role/database/session settings such as statement_timeout, idle_in_transaction_session_timeout, work_mem, and connection limits. You can create a dedicated reporting role:

~~~sql
CREATE ROLE report_reader LOGIN;
GRANT CONNECT ON DATABASE appdb TO report_reader;
GRANT USAGE ON SCHEMA reporting TO report_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA reporting TO report_reader;

ALTER ROLE report_reader SET default_transaction_read_only = on;
ALTER ROLE report_reader SET statement_timeout = '30s';
ALTER ROLE report_reader SET idle_in_transaction_session_timeout = '30s';
~~~

SELECT privileges apply only to the reporting schema in this example; grant access to future tables via appropriate policies. default_transaction_read_only is a session default, not a substitute for permissions: never grant write privileges to a role intended to be read-only.

work_mem caps each sort/hash operation rather than acting as a server-wide total budget. A query with multiple sort/hash nodes, parallel workers, or multiple concurrent sessions can consume many multiples of work_mem. Never raise work_mem globally to speed up one report without accounting for concurrency.

PostgreSQL lacks a built-in resource governor comparable to SQL Server for enforcing hard per-role CPU/I/O quotas across all configurations. Combine roles, connection limits, statement timeouts, dedicated pools, application concurrency caps, cgroups/containers, and replicas.

### 7.2. SQL Server

SQL Server Resource Governor classifies sessions into workload groups and resource pools, then sets caps or priorities for CPU, memory grants, and certain resources depending on version/edition. Classifiers can inspect login, application name, or session context.

A typical setup includes:

- A dedicated workload group for reporting.
- A resource pool capping allocated resource shares.
- A classifier routing reporting sessions to the proper group.
- Policies controlling memory grants and concurrency per workload.

Resource Governor does not turn an inefficient query into an efficient one; it limits blast radius and allocates resources. Verify edition, version, connection classification logic, and fallback behavior when classifiers do not match.

### 7.3. Oracle Database

Oracle Database Resource Manager supports consumer groups, plans, and directives to allocate CPU, cap concurrency, or manage sessions by policy. Reporting users can map to a separate consumer group while transactions retain priority.

Common configuration elements:

- Consumer groups for OLTP and reporting.
- Resource plans activated for the appropriate windows.
- Directives capping CPU or active concurrent sessions per target.
- Mapping rules from user/service/module to consumer groups.
- Monitoring queued, group-switched, or throttled sessions.

Resource Manager must be designed and tested for your workload, administrative privileges, and version. Never assume a single directive simultaneously caps CPU, I/O, memory, and every wait class.

### 7.4. MySQL

MySQL provides Resource Groups to bind threads to CPU sets with priority and affinity on supported versions/platforms. Resource Groups mainly govern CPU scheduling; do not treat them as global quotas for I/O, memory, or concurrent queries.

Combine:

- A dedicated read-only user for reporting.
- A dedicated connection pool and session limit.
- max_execution_time for SELECTs per supported version.
- Scheduling and admission control at the application tier.
- Read replicas or a dedicated warehouse once workloads grow large enough.

### 7.5. General principles

Resource governance requires a stable workload identity. If every application uses the same database user without setting application name or session context, the database cannot easily distinguish OLTP from reporting.

Dedicated users/roles, dedicated pools, and separated metrics enable clear routing, monitoring, and policy enforcement. Never grant write privileges to reporting roles when only reads are needed.

## 8. Admission Control and Reporting Concurrency Limits

Admission control decides whether a new query starts immediately or must wait/be rejected. Instead of letting 100 heavy reports run simultaneously, allow perhaps 4 to execute and place the rest in a bounded queue.

### 8.1. Why does limiting concurrency help?

Suppose a report consumes 2 CPU cores and 8 GB of workspace memory at peak. Allowing 10 reports simultaneously far exceeds available resources. A small queue holds pending reports, protects OLTP, and prevents memory pressure.

Base limits on benchmarks. Lightweight lookup queries can allow higher concurrency than massive scan reports. Classify queries by report type, estimated cost, historical duration, or result size.

### 8.2. Bounded queues

A reporting queue should define:

- Maximum queued jobs.
- Maximum concurrently executing jobs.
- Maximum wait time before rejection or expiration.
- Deadlines per report category.
- Priority or fairness policies across users.
- Cancellation handling when users no longer need results.
- Bounded retries when replicas or warehouses are temporarily unavailable.

Never allow unbounded queues. If report submission persistently exceeds completion rate, backlogs will grow indefinitely.

### 8.3. Backpressure

When queues near capacity, applications can:

- Reject new requests with a retry-later message.
- Rate-limit by user or tenant.
- Offload exports to background processing.
- Serve cached or most recent snapshots if business rules permit.
- Prompt users to narrow date ranges or filters.

Backpressure protects the system from overload. Never hold synchronous HTTP threads waiting for minutes when a task belongs in a background job.

## 9. Optimizing Reporting Queries Before Adding Resources

Isolation does not replace SQL tuning. Even on a replica, a bad query can cause harm if it reads excessive data or triggers massive spills.

### 9.1. Limit data scope

Include explicit time and tenant filters in queries:

~~~sql
SELECT
    customer_id,
    SUM(total_amount) AS revenue
FROM orders
WHERE created_at >= :from_time
  AND created_at < :to_time
  AND tenant_id = :tenant_id
GROUP BY customer_id;
~~~

Half-open intervals avoid boundary errors on timestamps and support partition pruning when partitioned by created_at. Verify data types, timezones, and actual indexes.

### 9.2. Fetch only required columns

Avoid SELECT * when reports need only a few columns. Narrow projections reduce data read, network transfer, memory grants, and intermediate result sizes.

### 9.3. Aggregate before joining when semantically valid

For large fact tables, aggregate at the needed grain before joining dimensions. However, rewrites must preserve cardinality, NULLs, duplicates, and filters. Compare actual plans and outputs before and after.

### 9.4. Partitioning and pruning

Partitioning by time or business key lets reports read only relevant data slices. Query predicates must align with the partition key and the optimizer must perform pruning. Partitioning alone does not speed up queries that still scan every partition.

### 9.5. Materialized views and summary tables

If the same report runs frequently over large data, precomputing results by hour/day/tenant reduces repeated scans and aggregations. Define:

- Refresh frequency.
- Acceptable data staleness.
- Incremental update strategy.
- Handling of late-arriving data or reversed transactions.
- Synchronization and reconciliation against source data.

Materialized views can add write or refresh overhead; measure total workload rather than just reporting SELECT time.

## 10. Consistency and Freshness of Reporting Data

Moving reports to replicas or a warehouse raises the question of how fresh the data is and whether a report observes a consistent snapshot.

### 10.1. Data freshness

Freshness is the lag between a change committed on the source and when that change becomes visible where reports read.

Examples:

- Operational dashboards may tolerate 30-second lag.
- Daily management reports may tolerate 15-minute lag.
- End-of-day payment reconciliation may require an explicit finalized cutoff point.

Never assume a replica always lags by only a few milliseconds. Lag can spike during heavy primary writes, replica resource shortages, or contention between reports and apply threads.

### 10.2. Consistent snapshots

A report joining multiple tables must read from a consistent point of view. If underlying tables change while the report runs and each statement sees a different snapshot, outputs may mix different points in time depending on isolation level.

Choose appropriate isolation:

- Snapshot/consistent reads when supported by the engine and a unified view is needed.
- Short transactions or time-bounded snapshot exports for long reports.
- Fixed data cutoffs or batch IDs in a warehouse.

Long-running snapshot transactions carry costs: pinning old row versions, raising undo/vacuum pressure, or causing standby conflicts depending on engine. Avoid holding transactions open on the primary for minutes just to paginate a report if alternatives exist.

### 10.3. Reproducible reports

For financial or audit reports, record the data cutoff, parameters, report definition version, and execution timestamp. Warehouses can use batch watermarks or snapshot identifiers to reproduce outputs. An aggregated figure without a known source snapshot is hard to reconcile later.

## 11. Separating Connection Pools and Routing Paths

Applications should separate datasources or pools for OLTP and reporting:

- OLTP pools have limits sized for transactional SLOs.
- Reporting pools have smaller limits and explicit acquire timeouts.
- Reporting connections use read-only roles.
- Reporting queries route to replicas or the warehouse per freshness policy.
- Long exports run via background workers instead of holding HTTP requests.

Dedicated pools do not achieve full resource isolation if they still point to the primary. They only govern connection counts and application queuing. Separating CPU/I/O requires resource governance, replicas, or a dedicated analytical system.

### 11.1. Routing by query type

A routing layer can classify queries:

| Query type | Recommended read source | Notes |
|---|---|---|
| Read-after-write needing fresh state | Primary | Guarantees read-your-writes |
| Operational lookup needing high freshness | Primary or replica with consistency token | Monitor lag |
| Dashboards tolerating short delay | Read replica | Enforce timeouts and concurrency limits |
| Large historical reports | Warehouse | Optimized for scans and aggregates |
| Very large exports | Background job on warehouse | Write outputs to object/file storage |
| Ad hoc queries | Sandbox/warehouse or low-priority resource group | Apply quotas and queues |

Never route solely by checking whether SQL starts with SELECT. A SELECT can invoke functions with side effects, use locking clauses, or depend on session state. Classify by query contract, permissions, and workload.

## 12. Protecting OLTP with Priority Policies

When resources are scarce, critical business transactions must be protected. Policies can include:

- Higher priority for OLTP roles or workload groups.
- CPU/memory/concurrency caps for reporting.
- Bounding synchronous report execution time.
- Disallowing write transactions from reporting roles.
- Limiting query row counts or time windows.
- Blocking queries missing mandatory filters.
- Pausing reports when lag, I/O, or OLTP p99 crosses thresholds.

Prioritization should not starve reports indefinitely. Set minimum quotas or dedicated schedules so reports still complete within committed windows.

### 12.1. Timeouts by workload type

Do not share one statement timeout across APIs and reports. Examples:

- API lookups: hundreds of milliseconds to a few seconds per SLO.
- Interactive reports: tens of seconds.
- Background exports: longer deadlines with resource limits and resumability.

These are classification examples, not universal defaults. Timeouts must align with query type, data freshness, and client deadlines.

### 12.2. Cancelling queries no longer needed

If a user closes a dashboard or cancels an export, the application should send a cancellation to the driver/server and release the connection cleanly. Confirm transactions are rolled back or clean before returning connections to the pool.

Do not leave reporting queries consuming resources after the request has expired if results will never be used. Conversely, do not kill background jobs just because an HTTP client disconnected if business logic expects completion.

## 13. Monitoring Impact on Transactions and Reports

Measure both workload groups separately and correlate over the same timestamps:

| Group | Metrics |
|---|---|
| OLTP | p50/p95/p99, throughput, error rate, transaction duration, lock waits |
| Reporting | runtime, rows scanned, bytes read, queue wait, timeouts, concurrency |
| Database | CPU, memory, IOPS, read/write latency, temp spills, worker utilization |
| Connections | active/idle/pending per pool, acquire latency, checkout duration |
| Replica/CDC | replication lag, apply throughput, backlog, freshness |
| Warehouse | query slots/concurrency, scan bytes, queue time, storage/compute cost |

### 13.1. Capturing a baseline

Before making changes, measure OLTP during peak hours with and without reports running. Record p95/p99, throughput, physical reads, CPU, I/O latency, and lock waits.

If possible, run test reports against an equivalent dataset copy. Never generate heavy scan load on production solely for measurement without an approved window and safeguards.

### 13.2. Comparing under identical conditions

After isolating workloads, keep queries, parameters, data, and concurrency identical. Verify:

- Did OLTP p95/p99 return to target?
- Did transaction throughput stabilize?
- Do reports still complete within SLA?
- Do replica lag and warehouse freshness stay within bounds?
- Did total CPU/I/O and compute cost grow reasonably?
- Did queues or timeouts emerge at a new tier?

A change that simply moves an unbounded queue from primary to replica without capping load may fail to solve the systemic issue.

## 14. Architecture Example for an Order System

Requirements:

- Order creation/update APIs require p95 under 200 ms.
- Operational dashboards require data staleness under 2 minutes.
- Quarterly revenue reports read multi-year history.
- Detail exports can generate millions of rows.

Design:

1. Write and read-after-write APIs go to the primary.
2. Dashboards read from a read replica using a bounded reporting pool and tighter timeouts than exports.
3. Replica lag is monitored; above 2 minutes, dashboards show a stale-data indicator or switch per defined policy.
4. Multi-year revenue reports read from a warehouse with daily fact tables and customer/product dimensions.
5. Large exports run as background jobs with queues and concurrency caps, writing outputs to object storage.
6. Reporting roles hold SELECT privileges only on approved schemas.
7. OLTP and reporting emit separate metrics tracked side by side on the same operational dashboard.

### 14.1. Example scoped reporting query

~~~sql
SELECT
    product_id,
    SUM(quantity) AS units_sold,
    SUM(net_amount) AS net_revenue
FROM fact_order_items
WHERE order_date >= :from_date
  AND order_date < :to_date
  AND tenant_id = :tenant_id
GROUP BY product_id;
~~~

The query bounds the date range and tenant, projects only needed columns, and aggregates on the fact table. The warehouse may partition by order_date and cluster/index by tenant_id depending on technology. Inspect plans and scanned bytes/rows; simply using a warehouse does not guarantee query efficiency.

### 14.2. Readiness checks before scaling load

Before raising dashboard user counts or export volume, verify:

- OLTP p95/p99 has not degraded.
- Replica lag stays below freshness thresholds.
- Reporting queues remain within limits.
- Replica CPU/I/O retains headroom.
- Warehouse concurrency and cost fit budgets.
- Exports have explicit timeouts, retries, and cancellation handling.

## 15. Reporting Workload Isolation Rollout Process

1. **Classify workloads:** separate OLTP, dashboards, interactive reports, exports, and ad hoc queries.
2. **Define SLOs:** set targets for transaction latency, throughput, report duration, and freshness.
3. **Measure current contention:** CPU, I/O, memory grants, spills, cache, locks, connections, and queues.
4. **Identify culprits:** which queries, when they run, and which resources they consume.
5. **Choose isolation layers:** separate pools, admission control, resource groups, replicas, or a warehouse.
6. **Design routing:** specify which queries must read primary, replica, or warehouse.
7. **Define consistency:** read-after-write, replica lag, snapshots, and report cutoffs.
8. **Bound reports:** concurrency, queues, timeouts, scan ranges, result sizes, and read-only privileges.
9. **Tune SQL:** filters, projections, partition pruning, aggregates, indexes, or materialized views.
10. **Test mixed load:** run transactions and reports concurrently at representative load and bursts.
11. **Re-measure SLOs:** verify OLTP p95/p99, throughput, report runtimes, and freshness.
12. **Roll out in phases:** migrate a subset of reports, monitor, then expand.
13. **Prepare rollback:** define how to halt routing, reduce concurrency, or revert read sources on failure.
14. **Monitor continuously:** alert on lag, queue growth, spills, I/O saturation, and OLTP latency.

## 16. Common Pitfalls

- **Routing all SELECTs to replicas:** can break read-your-writes or consistency requirements.
- **Assuming replicas cannot be overloaded:** heavy reports still drive lag and I/O contention on replicas.
- **Using separate pools pointing to the same primary:** caps connections only, without isolating CPU/I/O.
- **Only scaling database hardware:** fails to fix overly wide scans or unbounded concurrency.
- **Running all reports simultaneously:** memory grants, spills, and I/O can slow the whole system.
- **Allowing unbounded queues:** backlogs grow indefinitely and requests miss deadlines.
- **Raising work_mem globally to speed up one report:** multiple sessions and plan nodes multiply memory consumption.
- **Holding snapshot transactions open too long on primary:** pins old row versions and increases cleanup pressure or blocking depending on engine.
- **Not monitoring replication lag:** reports silently display stale data.
- **Using a warehouse without pipeline monitoring:** data can be missing, delayed, or broken after schema changes.
- **Failing to restrict reporting privileges:** unexpected queries can mutate data or access sensitive tables.
- **Measuring only report runtime:** overlooks OLTP p95/p99 degradation during the same window.
- **Skipping mixed-load testing:** two workloads running well alone may contend heavily together.
- **Lacking query cancellation policies:** orphaned queries keep burning resources after users abandon results.

## 17. Analytical Workload Isolation Checklist

- [ ] Classified OLTP, dashboards, heavy reports, exports, and ad hoc queries.
- [ ] Defined p95/p99 SLOs for transactions and completion targets for reports.
- [ ] Defined acceptable data freshness per report.
- [ ] Measured CPU, I/O, memory grants, spills, cache, locks, and connections under mixed load.
- [ ] Determined whether each report runs on primary, replica, or warehouse.
- [ ] Configured explicit lag and read-after-write policies for read replicas.
- [ ] Separated reporting pools from OLTP pools with fleet-wide limits.
- [ ] Restricted reporting roles to minimum required read-only privileges.
- [ ] Implemented admission control, queue limits, timeouts, and backpressure.
- [ ] Configured resource governance by workload identity when sharing an instance.
- [ ] Enforced filters, narrow projections, and data range bounds in queries.
- [ ] Evaluated materialized views or summary tables for repeated reports.
- [ ] Bounded snapshot lifetimes and long transactions with cleanup policies.
- [ ] Offloaded large exports to resumable, cancellable background jobs.
- [ ] Tested OLTP and reporting concurrently under representative load.
- [ ] Verified OLTP p95/p99 remains within SLO.
- [ ] Verified report runtimes, freshness, replica lag, and queues meet targets.
- [ ] Prepared dashboards, alerts, and rollback procedures for isolation failures.

Reporting workload isolation protects transactions by separating execution paths, bounding resources, and controlling concurrency. Read replicas and warehouses establish stronger resource boundaries, while resource governance and admission control coordinate shared databases. Every option trades off freshness, cost, complexity, and report runtime. Measure mixed workloads, define freshness and SLOs before choosing an architecture, and verify that transactional p95/p99 stays protected while reports still meet commitments.
