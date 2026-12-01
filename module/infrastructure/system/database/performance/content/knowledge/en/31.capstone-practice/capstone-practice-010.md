# Writing an Optimization Report Covering Correctness, Before/After Metrics, and Trade-Offs

A database optimization change can only be fully evaluated when a report proves three things: business results remain correct, how performance changed under comparable measurement conditions, and what costs the system pays to achieve that improvement. A statement like "the query is 40% faster" is insufficient to approve a rollout without knowing whether returned data is equivalent, whether write workloads slowed down, how much storage grew, or whether p99 of other requests was affected.

In the DATABASE_PERFORMANCE module, optimization relies on load measurements, execution plans, statistics, and data access mechanisms. An optimization report must connect this evidence into a verifiable engineering narrative: initial problem, hypothesis, change, correctness verification method, before/after metrics, root cause of results, trade-offs, limitations, and next decision.

This lesson guides how to write a report for an SQL or index change—extending to configuration and workload changes—structuring before/after measurements, verifying data correctness, interpreting metrics, documenting trade-offs, and making a release decision. Numbers in the examples are illustrative data for practicing analysis, not measurements from a live system.

## 1. Objectives of an Optimization Report

An optimization report is an engineering record describing a verified change. The report must help readers answer:

1. Which problem needed solving and which workloads did it affect?
2. What evidence backed the optimization hypothesis?
3. What was the exact change and its scope of impact?
4. Are before/after data outputs equivalent under business rules?
5. How did latency, throughput, errors, and resource usage change?
6. How did execution plans, cardinality estimates, statistics, or data access paths change?
7. What extra costs did the system pay in writes, memory, I/O, storage, logs, or replication?
8. Under what conditions do the results apply and what limitations remain?
9. Should we roll out, roll out conditionally, iterate further, or roll back?

A good report does not try to prove every change succeeded. If performance did not improve, measurements were unstable, or correctness failed, the report must record that clearly and explain missing evidence.

### Three layers of evidence

| Layer | Question | Typical Evidence |
|---|---|---|
| Correctness | Do behavior and data still meet requirements? | Output comparisons, invariants, constraints, transaction behavior |
| Performance | Does the workload run faster and more stably? | p50/p95/p99, throughput, error rates, queueing |
| Costs/trade-offs | What resources or risks paid for the gain? | CPU, memory, I/O, locks, logs, storage, replication, write latency |

One layer must never substitute for another. A faster query missing rows is a failure. A faster query pushing writes past SLOs can also be a failure. An index increasing storage yet bringing a critical workload inside SLO can be a sound choice if the cost is accepted.

## 2. Selecting a Verifiable Problem

Start from an observed workload or query fingerprint. Avoid picking an SQL statement merely because it looks complex.

Evidence sources can include:

- Total DB time or CPU time by query fingerprint.
- p95/p99 latency by endpoint, transaction, or SQL query.
- Logical reads, physical reads, and rows read/returned.
- Execution plans with wide scans, poor joins, or sort/hash spills.
- Estimated rows diverging sharply from actual rows.
- Lock waits, deadlocks, transaction durations, or hot keys.
- Connection pool waits and round-trip counts.
- I/O latency, queue depth, log flushes, and replication lag.

### Defining scope

Specify the exact target of optimization:

- A single query or a query family sharing a fingerprint.
- A multi-statement transaction.
- An end-to-end API spanning application, pool, network, and DB.
- A read, write, or mixed workload.
- A table, partition, tenant, or entire database.

If measuring SQL directly, do not label it API latency. If measuring an API, state whether latency includes queueing, connection acquisition, network, and serialization.

### Assessing criticality

Do not rank solely by average latency. A 2-second query running once a day may matter far less than an 80 ms query running thousands of times per second.

Evaluate concurrently:

- Total time consumed: calls × mean duration.
- p95/p99 and requests breaching SLO.
- Call frequency and business criticality.
- CPU/I/O time and rows read.
- Impact on other workloads.

## 3. Writing an Optimization Hypothesis Before Making Changes

A hypothesis describes the expected mechanism driving performance change. It must tie back to execution plans, statistics, or data access patterns.

Example:

"The order history query filters by tenant with equality and by time with a range, yet the current plan reads many rows before filtering and sorting. A composite index `(tenant_id, created_at)` should cut logical reads and sort work. Expected costs are larger storage and extra index maintenance on INSERT/UPDATE."

This hypothesis can be verified using:

- Rows and pages read before/after.
- Access paths before/after.
- Sort operators and spills.
- p95/p99 latency under the same workload.
- Insert/update latency and index size.

### Examples of other hypotheses

| Observation | Hypothesis | Metrics to Verify |
|---|---|---|
| Estimated rows far below actual rows | Statistics/histograms fail to reflect distribution | Estimation error, plans, statistics freshness |
| N+1 queries cause excessive round trips | Batching queries cuts DB call count | Calls/request, total DB time, payload size |
| Lock waits concentrate on one hot key | Shortening transaction hold time or sharding writes reduces contention | Lock waits, blocker duration, throughput |
| Sort/hash spills to disk | Cardinality or memory grant is mis-sized | Spill bytes, memory, actual rows |
| Large write batches cause replica lag | Throttling batch/concurrency reduces log bursts | Rows/s, log rate, commit time, apply lag |
| High pool waits while DB has headroom | Pool size or connection hold time is throttling | Pool waits, active sessions, connection hold time |

State both metrics expected to improve and metrics that may worsen. Listing only benefits leaves the report without a basis for evaluating trade-offs.

## 4. Recording the Baseline Before Changes

The baseline is the reference state before optimization. Without a trustworthy baseline, proving a candidate is better becomes very difficult.

### Information to record

| Group | Contents |
|---|---|
| DBMS | Product, version, edition, patch level |
| Infrastructure | CPU, RAM, storage, IOPS, network |
| Topology | Primary/replica, cluster, shards, proxies |
| Schema | DDL, constraints, partitions, triggers |
| Indexes | Definitions, sizes, usage if available |
| Statistics | Last updated timestamp, key histograms/sampling |
| Data | Row counts, volume, skew, tenant distribution |
| Configuration | Memory, parallelism, isolation, connections, durability |
| Application | Version, driver, ORM, pool settings |
| Workload | Read/write mix, concurrency, arrival rate, parameter mix |
| Cache | Cold/warm, buffer/cache hit ratio, plan cache |
| Timing | Date/time, measurement window, background tasks |

Not every setting belongs in the executive summary. However, anything capable of altering execution plans, memory, I/O, locks, or results must be archived.

### Baseline metrics

At minimum include:

- p50, p95, and p99 latencies.
- Successful throughput.
- Error/timeout/retry rates.
- Request counts and sample sizes.
- CPU and memory.
- Logical/physical reads, write bytes, and I/O latency.
- Lock waits/deadlocks if any.
- Connection/pool waits.
- Log generation/flushes and replication lag for write workloads.

Document measurement boundaries, units, and data sources explicitly. SQL server-side execution p95 is not equivalent to API p95.

### Keeping measurement conditions comparable

Keep constant before and after:

- Dataset snapshot and parameter distributions.
- DBMS version and configuration.
- Workload mix, concurrency, and arrival model.
- Warm-up and cache state.
- Steady-state duration.
- Background load and topology.
- Metric definitions and measurement tools.

If a condition cannot be held constant, document the discrepancy explicitly and treat the comparison as conditional. Never linearly extrapolate measurements from a differently configured environment to predict production outcomes.

## 5. Verifying Correctness Before Comparing Performance

This step is mandatory when rewriting SQL or altering joins, predicates, pagination, filtered indexes, partitions, or data structures.

### Defining the result contract

Before comparing, define:

- Which rows must appear.
- Which rows must be excluded.
- Whether row count and ordering are significant.
- How NULLs, duplicates, and default values are handled.
- Time boundaries, timezones, and collations.
- Tenant/user access permissions.
- Isolation level and snapshot semantics.
- Behavior when data mutates concurrently.

If result ordering is part of the API contract, `ORDER BY` must include a stable tie-breaker. Sorting by timestamp alone leaves ordering non-deterministic among rows with identical timestamps.

### Comparing on the same snapshot

Whenever possible, run old and new queries against the exact same data snapshot or consistent copy. If data changes between runs, output differences may stem from real inserts/updates rather than SQL logic.

For read-only queries, you can:

1. Extract the primary key set from the old query.
2. Extract the primary key set from the new query.
3. Compare row counts and key sets bidirectionally.
4. Compare key column values per primary key.
5. Check row order if ordering is required.

Never compare `COUNT(*)` alone. Two differing result sets can still have identical row counts.

### Bidirectional comparison

Logically, check for:

- Rows present in the old output but missing in the new output.
- New rows appearing in the new output that were absent in the old output.
- Rows sharing keys yet differing in column values.

Some DBMSs support set operators like `EXCEPT`/`MINUS`; exact syntax, NULL handling, and multi-column support depend on the DBMS. You can use a full outer join on keys or a dedicated reconciliation tool. When comparing nullable values, use appropriate null-safe comparisons.

Conceptual example:

```text
missing = old_result MINUS new_result
extra   = new_result MINUS old_result
changed = same_key_but_different_values
```

Output is correct when all three diff sets are empty across the tested data scope and conditions.

### Checking business invariants

Beyond query output comparison, verify invariants:

- Total amounts per order/customer.
- Detail quantities matching header totals.
- No duplicate keys outside permitted rules.
- Foreign keys and referential integrity remain valid.
- No records belonging to other tenants.
- Row counts by status do not shift unexpectedly.
- Aggregate values and per-group checksums.

For example, if a new query returns the exact 100 order IDs yet `total_amount` is wrong due to a JOIN multiplying detail rows, comparing IDs alone is insufficient.

### Checking DML and transactions

For INSERT/UPDATE/DELETE or batches:

- Verify affected row counts.
- Compare before/after values by key.
- Check triggers, cascades, audits, and outbox rows.
- Verify commit/rollback behavior.
- Check whether retries cause duplicate writes.
- Verify idempotency and unique constraints.
- Evaluate isolation and lost updates.

Never rerun side-effecting DML on production solely for comparison. Use data copies, verified rollbackable transactions, or controlled test pipelines.

### Concurrency and isolation

Two SQL statements returning identical outputs when run serially are not guaranteed equivalent under concurrency. Changing transaction boundaries, read/write order, or statement counts can alter:

- Observed snapshots.
- Lost-update risk.
- Deadlock ordering.
- Lock-hold durations.
- Serialization-failure retries.
- Event/outbox emission order.

If an optimization alters transactions, test under concurrent transactions and verify invariants afterward.

## 6. Capstone Example: Optimizing an Order History Query

### Business context

An e-commerce application exposes a per-tenant order history API. Users select a time range and receive up to 100 recent orders. As order volume grows, the endpoint slows noticeably for large tenants.

Current query:

```sql
SELECT order_id, status, total_amount, created_at
FROM orders
WHERE tenant_id = :tenant_id
  AND created_at >= :from_time
  AND created_at < :to_time
ORDER BY created_at DESC
LIMIT 100;
```

The `LIMIT` syntax here illustrates PostgreSQL/MySQL. SQL Server and Oracle use their own row-limiting syntax; real reports must preserve the exact SQL dialect.

### Scope

- Optimize only the order history endpoint.
- Read-only query; order write transactions remain unchanged.
- Data spans multiple tenants of uneven sizes.
- Workload combines history reads with order status updates.
- Objective is cutting read latency while keeping write latency within SLO.

### Illustrative baseline

Suppose baseline measurements yield:

| Metric | Baseline |
|---|---:|
| p50 query latency | 72 ms |
| p95 query latency | 310 ms |
| p99 query latency | 780 ms |
| Successful throughput | 190 requests/s |
| Logical reads/query | 31,500 |
| Avg physical reads/query | 420 |
| DB CPU | 69% |
| Error rate | 0.04% |
| p95 order update latency | 48 ms |
| Index storage on `orders` | 6.2 GB |

These numbers are hypothetical to illustrate report writing. In practice, replace them with real collected metrics and archive sample counts, durations, workload mix, and cache state.

### Execution plan analysis

The baseline plan shows:

- The database reads a large region from an existing index or table scan.
- Tenant/time predicates discard most rows after reading.
- A sort processes many rows before returning the top 100.
- Actual rows read are far higher than returned rows.

Hypothesis: a composite index `(tenant_id, created_at DESC)` locates the tenant slice first, then traverses the required time range and order. Actual plans must still be verified because the optimizer may choose a different access path depending on selectivity and statistics.

### Candidate change

Create the appropriate index:

```sql
CREATE INDEX ix_orders_tenant_created
ON orders (tenant_id, created_at DESC);
```

This is conceptual DDL; online/concurrent syntax and support depend on DBMS/version. In production, select an appropriate index build method and document expected locks, I/O, logs, and storage.

Do not automatically add `total_amount` and `status` just to make a covering index. Included columns can reduce table lookups, yet enlarge the index and amplify writes. Only consider them after measuring remaining lookups and storage/write costs.

### Correctness verification

Before comparing latency:

1. Use the exact same data snapshot.
2. Run old and new queries across small, large, and skewed tenants.
3. Compare `order_id` sets bidirectionally.
4. Compare `status`, `total_amount`, and `created_at` per `order_id`.
5. Check boundary timestamps falling right on `from_time` and `to_time`.
6. Verify tenant predicates are never bypassed.
7. Check ordering when multiple orders share the same `created_at`.

If the API requires deterministic ordering, add a tie-breaker like `order_id` to `ORDER BY` and evaluate matching index structure. That is a result-contract change that must be assessed explicitly—never silently add or drop ordering in a report without stating it.

### Measuring the candidate

Run the exact same workload mix, concurrency, arrival rate, dataset, and cache state. Save the new plan, actual rows, logical reads, physical reads, sort metrics, and system metrics.

Illustrative results:

| Metric | Baseline | Candidate | Change |
|---|---:|---:|---:|
| p50 query latency | 72 ms | 34 ms | -52.8% |
| p95 query latency | 310 ms | 118 ms | -61.9% |
| p99 query latency | 780 ms | 420 ms | -46.2% |
| Successful throughput | 190 requests/s | 255 requests/s | +34.2% |
| Logical reads/query | 31,500 | 4,600 | -85.4% |
| Avg physical reads/query | 420 | 85 | -79.8% |
| DB CPU | 69% | 73% | +4 pct pts |
| Error rate | 0.04% | 0.04% | Unchanged |
| p95 order update latency | 48 ms | 55 ms | +14.6% |
| Index storage on `orders` | 6.2 GB | 8.0 GB | +1.8 GB |

All numbers above are purely illustrative. Percentage changes are calculated from values in identical units and measurement methods. For CPU, distinguish a +4 percentage-point increase from a +4% relative increase.

### Post-change plan analysis

The candidate plan may show:

- Index range scan/seek by tenant and time.
- Fewer rows read than before.
- Sort eliminated or operating on a smaller set if index order aligns.
- Sharp drop in logical reads.
- Table lookups remain if the index does not cover all returned columns.

If the optimizer still chooses a scan, inspect selectivity and table size. A scan can be justified when the query retrieves most of the data. Do not declare an index a failure just because a plan skips it for one parameter class.

## 7. Analyzing Before and After Metrics

### Latency

Always report p50, p95, and p99 when sample sizes suffice. p50 shows typical requests; p95/p99 reveal tail latency. A change can lower p50 while raising p99 due to locks or queueing.

In the capstone example:

- p50 dropped from 72 ms to 34 ms.
- p95 dropped from 310 ms to 118 ms.
- p99 dropped from 780 ms to 420 ms.

This indicates improvement across both typical requests and tail latency. However, p99 remains 420 ms; if the SLO requires under 300 ms, the candidate has not fully met the target yet.

### Throughput

Throughput must count successful requests/transactions under a clear definition. Report failed requests, retries, and timeouts too. Never treat requests offered by the generator as requests successfully processed by the DB.

When throughput rises, check whether latency stays within limits. A system can achieve higher throughput by queueing requests longer; that is not an improvement if latency SLOs break.

### Error rates and correctness

Error rates do not substitute for correctness checks. A query can return missing rows without raising an SQL error. Reports must track separately:

- Technical errors.
- Timeouts/retries.
- Output discrepancies.
- Invariant violations.
- Incorrect access permissions or tenant data leaks.

If unexpected correctness discrepancies appear, never mark PASS regardless of great latency.

### Logical reads and physical reads

Logical reads reflect pages accessed in the DBMS buffer/cache. Physical reads reflect data read from storage per the DBMS and tool definitions. Lower logical reads generally indicate less page-access work; physical reads also depend on cache state and background load.

Do not compare physical reads from a cold-cache run against a warm-cache run as if only the index changed. Explicitly state cache state and warm-up procedures.

### CPU

CPU may tick up slightly even as latency drops because throughput increased. What matters is CPU per successful request, remaining headroom, and ability to hold SLOs at peak load. Report both CPU utilization and CPU time/query or CPU/request where captured.

### Reads and writes

Indexes typically accelerate reads while raising write costs:

- Inserts add entries.
- Updates to indexed columns may modify B-trees.
- Deletes must remove or mark entries.
- Page splits, WAL/redo, and cache pressure can rise.

Hence you must measure write latency, write throughput, log generation, and replication. Measuring SELECTs alone fails to reflect index costs in mixed workloads.

## 8. Documenting Trade-Offs Transparently

A trade-off is the cost a system accepts to achieve a benefit. Reports must quantify trade-offs wherever possible and note operational impacts.

### Common trade-off categories

| Benefit | Potential Cost | Metrics to Monitor |
|---|---|---|
| Faster SELECTs via index | Write amplification, storage | Insert/update latency, index size |
| Fewer round trips via batched queries | Larger payloads, app/DB memory | Rows/response, memory, p99 |
| Larger write batches raise rows/s | Long transactions, log bursts, replica lag | Commit duration, log rate, lag |
| More memory cuts spills | Memory pressure under high concurrency | Peak memory, swap, spills, grant waits |
| Parallel queries speed up one query | CPU/worker contention | CPU, worker queues, latency of other workloads |
| Higher connection limits | More sessions and contention | Active sessions, pool waits, lock waits |
| Shorter timeouts free resources | Higher errors/retries | Timeout rate, retry amplification |
| Caching raises hit ratios | Stale data, invalidation complexity | Freshness, hit ratio, invalidation lag |

### Trade-offs in the capstone

The candidate cut logical reads by 85.4% and read p95 by 61.9%, yet:

- Index storage grew by 1.8 GB.
- Update p95 rose by 7 ms, or 14.6%.
- CPU rose by 4 percentage points from higher throughput and index maintenance.

To decide, weigh these costs against write SLOs, storage headroom, backup duration, and replication. If update p95 stays well below business limits and capacity remains ample, the trade-off may be acceptable. If disk is nearly full or write workloads sit near SLO limits, evaluate a narrower index, selective covering, partitioning, or alternative query tuning.

### Absolute vs. relative costs

Report both:

- Absolute increase: index adds 1.8 GB.
- Relative increase: index storage grew roughly 29% from the 6.2 GB baseline.
- Per-operation impact: write p95 rose 7 ms.
- Aggregate impact: how much write throughput or total DB time shifted.

A huge percentage on a tiny base may be inconsequential; a large absolute cost can create capacity risk even at a small percentage.

### Long-term costs

Short tests can overlook:

- Index/table bloat.
- Longer vacuum/purge or maintenance runs.
- Slower backups and restores.
- Reduced cache residency from larger indexes.
- Gradually slowing replication apply as write volume climbs.
- Statistics drifting with data distribution.
- Query plan regressions as data volume grows.

When changes carry long-term effects, monitor post-deployment and specify an initial observation window.

## 9. Separating Real Improvements from Measurement Noise

### Repetition count

Never pick the single best run. Execute multiple runs under equivalent conditions, reporting the median and range or distribution across runs. When outliers appear, investigate checkpoints, backups, failovers, cache misses, locks, or load generator bottlenecks.

### Warm-up and caching

Document:

- How long warm-up lasted.
- Warm-up completion criteria.
- Whether caches were reset between runs.
- Whether plan caches were preserved.
- Whether the candidate ran after the baseline on a warmer cache.

Alternate baseline/candidate runs to reduce order bias, or restore snapshots/cache state between runs if the environment permits.

### Sample sizes and percentiles

Record both successful and failed request counts. p99 from tiny samples fluctuates heavily. Never exclude timed-out requests from latency stats without reporting them; doing so hides the worst tail behavior.

If using histograms, record bucket widths and aggregation methods. Never average p95s across small batches as a substitute for the true overall p95.

### Load generator

Verify the generator achieved the requested arrival rate. Monitor generator CPU, network, workers, dropped requests, and internal queues. If the generator bottlenecks, observed throughput does not reflect database limits.

## 10. Linking Metrics to Execution Plans and Statistics

Metric tables show what changed; execution plans explain why.

The report should archive:

- Normalized SQL text and query fingerprints.
- Parameter classes or tested value distributions.
- Before/after execution plans in native DBMS format.
- Access paths and join strategies.
- Estimated rows and actual rows.
- Loops, rows removed by filters, and rows returned.
- Logical/physical reads.
- Sort/hash memory and spills.
- Parallel workers / degree of parallelism.
- Statistics/histograms and update timestamps.

### Estimated rows vs. actual rows

When estimates diverge sharply, the optimizer may pick unsuitable join orders, indexes, or memory grants. The report should pinpoint which node diverged, by how much, and how it cascaded upward.

Illustrative example:

| Node | Estimated Rows | Actual Rows | Meaning |
|---|---:|---:|---|
| Index scan | 500 | 45,000 | Underestimated by 90x |
| Join output | 1,000 | 38,000 | Error propagated into join |
| Sort input | 1,200 | 37,500 | Likely raises sort cost/spills |

Do not blame statistics solely because estimates are off. Check skew, column correlations, histograms, sampling, and parameter values.

### Before/after statistics

If a candidate included updating statistics, record that as part of the change. Never bundle "added index + updated stats + rewrote SQL + raised memory" and credit the entire gain to the index.

If causal attribution is the goal, change one primary factor per round or design a controlled experiment matrix. When changes must ship together, document the combined change bundle and refrain from splitting credit without evidence.

### Do not save screenshots of plans alone

Save plan text/JSON/XML from the DBMS along with timestamps, parameter classes, query fingerprints, and versions. A single screenshot does not prove every execution uses that plan.

When using tools that execute queries to capture actual plans, weigh side effects and measurement overhead. Never run data-mutating DML solely to gather execution statistics on production.

## 11. Reporting on SQL Changes

When rewriting SQL, report three result groups:

### Semantics

- Are outputs equivalent?
- Did NULLs, duplicates, ordering, collation, or timezones change?
- Did isolation or transaction boundaries change?
- Were security/tenant predicates preserved?

### Plans and costs

- Calls and DB time.
- Rows read/returned.
- Logical/physical reads.
- CPU and elapsed time.
- Join/sort/hash operators.
- Memory spills.
- Round trips and payloads.

### Broader workload

- Were other queries sharing those tables/indexes affected?
- Did write latency increase?
- Did connection pools and concurrency shift?
- Did API p99 remain stable?

### Example: eliminating N+1 queries

Before optimization, the application fetched 50 orders and fired one extra query per order for details—roughly 51 round trips total.

After optimization, the application batches IDs and queries details in bulk. The report must compare:

- Queries/request dropping from ~51 to 2.
- Total DB time and end-to-end latency.
- Payload sizes and returned row counts.
- Application and database memory.
- Whether detail results preserve order without duplicates.
- Behavior on empty/large lists and non-existent IDs.

An `IN` clause with thousands of IDs may hit bind parameter limits or produce poor plans. Batch sizes and list-passing mechanisms must be measured per DBMS/driver.

## 12. Reporting on Index Changes

For indexes, the report should cover:

- DDL and index type.
- Key column order, included columns, and filter predicates.
- Before/after sizes.
- Build duration and build method.
- Lock modes and impact during build.
- Before/after plans and access paths.
- Logical/physical reads.
- Write latency and write throughput.
- WAL/redo/log generation.
- Cache pressure and replication.

### Was the index actually used?

Inspect plans across representative parameter classes. The optimizer may skip an index if:

- The query returns most of the table.
- Statistics indicate a scan is cheaper.
- Predicates do not match column ordering.
- Predicates are non-SARGable.
- Data types/conversions prevent seeking.
- The query requires sorting incompatible with index order.

An index existing does not mean it is always used. Never force plans just to produce nice-looking numbers in a report.

### Evaluating low-usage indexes

Never declare an index redundant based solely on usage counters over a short window. Counters can reset on restarts or miss monthly/quarterly workloads. Check constraints, unique keys, foreign keys, batches, and periodic reports before proposing to drop an index.

## 13. Reporting on Transaction and Write-Path Changes

When optimizing writes, measure:

- Transactions/s and rows/s.
- Commit latency and transaction duration.
- Lock waits, deadlocks, and retries.
- Log bytes/s, flush latency, and log queues.
- Replica send/receive/apply lag.
- Batch size and concurrency.
- Error and idempotency behavior.

### Batch size example

An import job tests batch sizes of 200, 1,000, and 5,000 rows:

| Batch Size | Rows/s | Transaction p95 | Peak Replica Lag |
|---:|---:|---:|---:|
| 200 | 18,000 | 90 ms | 1.2 s |
| 1,000 | 27,000 | 310 ms | 4.8 s |
| 5,000 | 29,000 | 1,650 ms | 22 s |

Illustrative numbers show batch 5,000 gains only ~7.4% throughput over batch 1,000 while spiking transaction p95 and replica lag dramatically. If the replica lag SLO is under 5 seconds, batch 5,000 fails despite having the highest rows/s.

The report should also note:

- Are business ordering and atomicity preserved?
- If a batch fails mid-way, where is the checkpoint?
- Can retries cause duplicate writes?
- Does the transaction log have sufficient capacity?
- Does online traffic experience lock or I/O contention?

## 14. Reporting on Configuration Changes

For memory, parallelism, connections, timeouts, or durability, record:

- Parameter names and old/new values.
- Scope: session, database, instance, or cluster.
- Runtime vs. persistent behavior.
- Whether reload/restart is required.
- Workloads and parameter classes tested.
- Target metrics and guardrails.
- Effects on other workloads.

### Memory

Allocating more memory to sorts/hashes can cut spills, yet many concurrent queries can draw memory simultaneously. Record peak memory, swap, spills, memory grant waits, and concurrency. Never judge from a single query running alone.

### Parallelism

Record heavy query duration, CPU, worker queues, and small-request p99. Making one query faster can reduce overall system throughput.

### Connection limits

Record pool waits, active sessions, memory, context switching, lock waits, and throughput. More connections do not mean the database can process more useful queries.

### Durability

When altering flush policies or synchronous commit, explicitly document the impact on RPO and crash data-loss risk. Never label lower latency a success if durability requirements are violated.

## 15. Root-Cause Analysis Without Overstating Conclusions

A report must distinguish:

- **Observation:** p95 dropped from 310 ms to 118 ms.
- **Mechanism evidence:** logical reads dropped; plan switched to index range scan.
- **Explanation:** the index locates the tenant and time window directly.
- **Limitation:** tested only on tenants and data within the current snapshot.
- **Unverified hypothesis:** long-term write overhead may grow further as data scales.

Never write "the index is definitely the sole cause" if statistics were updated or cache state changed at the same time.

### Breaking down by workload class

Aggregating all requests can hide regressions in a small subgroup. Break down by:

- Large vs. small tenants.
- Parameter selectivity.
- Read/write/report/batch.
- Cold vs. warm cache.
- Peak vs. off-peak.
- Query plan/fingerprint.

If large tenants improve while small tenants slow down, the report must highlight it and weight each group's traffic share.

### Correlation vs. causation

CPU falling alongside latency does not prove CPU was the sole bottleneck. Tie together plans, reads, waits, and timing windows. When multiple variables change at once, draw conclusions only at the level of the change bundle.

## 16. Optimization Report Structure

A practical report can use the following structure:

### 16.1. General information

- Change name and Change ID.
- Module/database/service.
- Author and reviewer.
- Date/time, timezone, and measurement window.
- DBMS/version, application commit, and schema version.
- Status: PASS, FAIL, INCONCLUSIVE, or PASS WITH CONDITIONS.

### 16.2. Executive summary

In a few paragraphs, state:

- Problem and impact.
- Change implemented.
- Correctness results.
- Two or three key performance metrics.
- Primary trade-offs.
- Decision and deployment conditions.

### 16.3. Baseline and hypothesis

- Problem evidence.
- Query fingerprints/workloads.
- Execution plans and statistics.
- Targets/SLOs.
- Hypothesis and anticipated risks.

### 16.4. Changes

- Before and after SQL/DDL/configs.
- Object scope.
- Dependencies.
- Deployment method and timing.
- Modified settings or data.

### 16.5. Correctness verification

- Dataset/snapshot.
- Comparison method.
- Differing row counts, keys, and values.
- Invariants and constraints.
- Transaction/concurrency behavior.
- Results and exceptions.

### 16.6. Measurement methodology

- Workload mix.
- Arrival rate and concurrency.
- Warm-up and steady-state.
- Duration, repetitions, and sample counts.
- Tools/versions and metric sources.
- Latency boundaries.
- Outlier/run exclusion criteria.

### 16.7. Before/after results

Metrics table with baseline, candidate, delta, units, and thresholds, accompanied by plans, resources, errors, and trade-offs.

### 16.8. Analysis

Explain why plans/metrics shifted. Separate observations from hypotheses. Highlight improved or degraded workload classes.

### 16.9. Trade-offs and limitations

Document storage, write overhead, CPU, memory, I/O, locks, logs, replication, backup/maintenance, and untested conditions.

### 16.10. Decision

State PASS/FAIL/INCONCLUSIVE, rollout scope, rollback triggers, post-deployment monitoring, and follow-up measurements.

### 16.11. Appendix

Archive query fingerprints, execution plans, DDL, configs, workload scripts, raw metrics, dashboards, and commits. Scrub passwords, tokens, connection secrets, and unnecessary personal data.

## 17. Reusable Report Template

Copy the skeleton below and fill in real measurements:

```markdown
# Database Optimization Report: <change name>

## Status
- Conclusion: PASS / FAIL / INCONCLUSIVE / PASS WITH CONDITIONS
- Change ID:
- Date/time:
- Author/reviewer:
- DBMS/version:
- Application commit/schema version:

## 1. Problem and Scope
- Workload/query fingerprint:
- Impact severity:
- Baseline/SLO:
- Tested scope:

## 2. Hypothesis
- Evidence:
- Expected mechanism:
- Metrics expected to improve:
- Expected trade-offs:

## 3. Measurement Conditions
- Infrastructure/topology:
- Dataset and distribution:
- Statistics:
- Workload mix:
- Arrival rate/concurrency:
- Cache state/warm-up:
- Duration/repetitions/sample count:
- Tools and measurement boundaries:

## 4. Changes
- SQL/DDL/config before:
- SQL/DDL/config after:
- Scope:
- Deployment timing:
- Dependencies:

## 5. Correctness Verification
- Snapshot/dataset:
- Bidirectional key set comparison:
- Value comparison:
- Invariants/constraints:
- Concurrency/transactions:
- Discrepancies and resolution:
- Result: PASS / FAIL

## 6. Performance Results
| Metric | Baseline | Candidate | Delta | SLO/Guardrail |
|---|---:|---:|---:|---:|
| p50 latency | | | | |
| p95 latency | | | | |
| p99 latency | | | | |
| Throughput | | | | |
| Error rate | | | | |
| CPU | | | | |
| Memory | | | | |
| Logical reads | | | | |
| Physical reads/I/O | | | | |
| Lock wait | | | | |
| Write latency | | | | |
| Log/replica lag | | | | |
| Storage | | | | |

## 7. Execution Plans/Statistics
- Plan before:
- Plan after:
- Estimated/actual rows:
- Access path/join/sort:
- Spills/buffers/I/O:
- Statistics changes:

## 8. Trade-Offs
- Benefits:
- Added costs:
- Affected workloads:
- Capacity/maintenance:
- Residual risks:

## 9. Limitations
- Unmodeled workloads:
- Untested parameter classes:
- Environment differences from production:
- Observation duration:
- Missing metrics:

## 10. Decision and Plan
- Conclusion:
- Rollout scope:
- Rollback triggers:
- Post-deployment monitoring:
- Owner:
- Follow-up measurements:

## Appendix
- Query fingerprints/plans:
- DDL/configs:
- Workload scripts:
- Raw results/dashboards:
- Commits/artifacts:
```

## 18. Calculating and Presenting Changes

### Percentage reduction in latency

For metrics where lower is better:

Reduction (%) = (Baseline - Candidate) / Baseline × 100

Example where p95 drops from 310 ms to 118 ms:

(310 - 118) / 310 × 100 ≈ 61.9%

### Percentage increase in throughput

For metrics where higher is better:

Increase (%) = (Candidate - Baseline) / Baseline × 100

Example where throughput rises from 190 to 255 requests/s:

(255 - 190) / 190 × 100 ≈ 34.2%

### Percentage points vs. relative percentage

CPU rising from 69% to 73% is a 4 percentage-point increase. The relative increase is roughly 5.8%. Reports must use exact phrasing so readers do not misinterpret figures.

### Units and definitions

State explicitly:

- ms vs. seconds.
- Requests/s, transactions/s, or rows/s.
- Bytes, MiB, or GiB.
- Average, median, or percentiles.
- Per request, per transaction, or window total.

Never label a metric "TPS" without defining what a transaction is. Never call logical reads physical I/O.

## 19. Decisions: PASS, FAIL, and INCONCLUSIVE

### PASS

Declare PASS only when:

- Correctness passes.
- Target metrics meet thresholds.
- Error rates and mandatory guardrails pass.
- No related workload regresses beyond limits.
- Trade-offs are accepted.
- Measurement conditions are sufficiently trustworthy.

### PASS WITH CONDITIONS

Use when results meet goals within a specific scope, yet require rollout constraints or closer monitoring. Examples:

- Passes only for tenants up to a certain size threshold.
- p95 meets target while p99 needs further observation.
- Write overhead is acceptable while storage headroom lasts.
- Requires canary validation before routing 100% traffic.

Document exact conditions, expiration dates, and owners.

### FAIL

Use when:

- Correctness fails.
- Mandatory metrics miss targets.
- Errors/locks/replication breach guardrails.
- Trade-offs push critical workloads past SLO.
- Rollback or operations are unsafe.

### INCONCLUSIVE

Use when:

- Sample sizes are too small.
- The workload generator missed target arrival rates.
- Baseline and candidate had differing cache states or background loads.
- Other concurrent changes occurred simultaneously.
- Required execution plans or metrics are missing.
- Run-to-run variance remains unexplained.

INCONCLUSIVE does not mean the candidate is good or bad. Specify the additional measurements needed to reach a verdict.

## 20. Post-Optimization Rollout and Monitoring Plan

Staging benchmarks do not guarantee identical production behavior. Live traffic brings different skew, cache states, background jobs, and contention.

A rollout might proceed as:

1. Deploy on staging with production-like dataset/workload.
2. Canary on a specific shard, tenant, or traffic slice.
3. Compare canary against a control cohort.
4. Expand in steps once sample sizes and guardrails hold.
5. Monitor across a full business cycle.
6. Verify plans, correctness, and replication.
7. Close the change record after metrics stabilize.

### Rollback triggers

Define beforehand:

- p95/p99 breaches SLO across an evaluation window.
- Errors/timeouts/retries cross thresholds.
- Write latency or write throughput misses targets.
- Lock waits/deadlocks spike abnormally.
- CPU/memory/I/O exceeds capacity budgets.
- Replica lag climbs continuously.
- Data discrepancies or invariant violations appear.

Correctness triggers must fire immediately. Never wait out a latency observation window upon detecting wrong data or tenant isolation breaches.

### Post-rollout

Verify:

- New plans stay stable across live parameter classes.
- Statistics remain maintained.
- Index sizes and usage stay reasonable.
- Write overhead does not grow faster than expected over time.
- Backups/restores and maintenance fit within windows.
- Replica apply builds no backlog.
- p99 and error rates hold steady across peak traffic.

## 21. Report Limitations and Honest Disclosure

Every measurement has a scope. Stating limitations prevents overgeneralizing conclusions.

### Non-representative datasets

Uniform synthetic data may fail to model giant tenants, hot keys, or temporal distributions. Document how the dataset was built and how it differs from production.

### Incomplete workloads

Omitting batch jobs, reports, backups, replication, or background tasks can make a candidate look better than reality. List untested workload groups.

### Differing cache states

Warm-cache and cold-cache answer two different questions. Separate those results in the report instead of mixing them.

### Short test durations

Brief tests can miss bloat, memory leaks, vacuum/purge overhead, checkpoints, log retention, and replica backlogs. State observation duration and recommend soak tests if needed.

### DBMS/version differences

Online DDL, optimizer behavior, statistics, indexes, and configuration semantics vary by DBMS/version. Do not apply syntax or conclusions from one engine blindly to another.

### Instrumentation overhead

Query logging, tracing, plan capture, and metric polling add overhead. Document instrumentation levels and mitigation steps.

### Extrapolating capacity

Never assume doubling CPU doubles throughput. Locks, I/O, logs, memory bandwidth, and coordination can become the next bottlenecks.

## 22. Common Mistakes When Writing Optimization Reports

- **Reporting average latency only:** ignores p95/p99 and sample counts.
- **Comparing COUNT(*) only:** two differing result sets can have identical row counts.
- **Skipping data validation:** queries run faster while returning missing or duplicate rows.
- **Forgetting tenant predicates:** risks cross-tenant data leaks.
- **Not sharing the same snapshot:** discrepancies may stem from live data changes.
- **Measuring read queries only:** misses index write amplification.
- **Looking only at CPU:** ignores locks, I/O, memory, logs, and replication.
- **Bundling multiple changes:** makes causal attribution impossible.
- **Cherry-picking the best benchmark run:** conceals variance.
- **Dropping timed-out requests from stats:** makes tail latency look artificially good.
- **Omitting execution plans:** fails to explain why changes worked.
- **Omitting parameter classes:** misses skew-driven plan regressions.
- **Omitting storage/backup costs:** ignores long-term operational expenses.
- **Declaring PASS before verifying correctness:** elevates speed over accuracy.
- **Omitting limitations:** misleads readers into applying results out of scope.
- **Lacking rollback triggers:** leaves operators unsure when to halt a rollout.

## 23. Optimization Report Review Checklist

| Item | Review Question |
|---|---|
| Problem | Are target queries/workloads and impact clearly specified? |
| Hypothesis | Is there a mechanism tied to plans, statistics, or data access? |
| Baseline | Are environment, dataset, workload, cache, and metrics documented? |
| Comparability | Are before/after conditions sufficiently identical? |
| Correctness | Were key sets, values, and invariants compared? |
| Concurrency | Were transactions/isolation tested if changes touch concurrency? |
| Latency | Are p50/p95/p99, units, and sample counts reported? |
| Throughput | Are successful requests/transactions/rows clearly defined? |
| Errors | Are timeouts, retries, and data discrepancies reported? |
| Plans | Are before/after plans, actual rows, and query fingerprints archived? |
| Resources | Are CPU, memory, I/O, locks, and logs reported? |
| Trade-offs | Are write overhead, storage, replication, and maintenance covered? |
| Statistics | Are repetitions, outliers, and cache state documented? |
| Verdict | Is PASS/FAIL/INCONCLUSIVE grounded in all thresholds? |
| Rollout | Are canary, monitoring, and rollback triggers defined? |
| Artifacts | Are raw data, scripts, configs, and commits archived? |

## 24. Capstone Exercise

Perform an optimization exercise in a test environment or data copy:

**Scenario:** the order history query is slow for large tenants. The team proposes adding a composite index on tenant and time.

**Tasks:**

1. Identify the query fingerprint and record the baseline.
2. Save execution plans, estimated/actual rows, and logical reads.
3. State your hypothesis and trade-offs prior to making changes.
4. Build a dataset with large/small tenants and short/long time windows.
5. Run old and candidate queries against the same snapshot.
6. Compare key sets bidirectionally, column values, and ordering.
7. Build the index using a DBMS-appropriate method.
8. Measure p50/p95/p99, throughput, errors, CPU, I/O, and write latency.
9. Record index size, logs, and replication lag.
10. Analyze before/after plans and explain the improvement mechanism.
11. Build a cost/benefit table and conclude PASS/FAIL/INCONCLUSIVE.
12. Propose canary rollout, rollback triggers, and post-deployment metrics to monitor.

### Completion criteria

- No result discrepancies outside stated rules.
- Metrics include units, sample counts, and measurement conditions.
- Baseline and candidate are fairly comparable.
- Conclusions connect directly to execution plans/statistics.
- Trade-offs are quantified or explicitly marked unmeasured.
- Deployment decisions include guardrails and rollback triggers.

If evidence is insufficient to decide, mark INCONCLUSIVE and specify exactly what additional measurements are needed. That is a completely valid outcome in practice when limitations are accurately identified.

## 25. Principles for Trustworthy Optimization Reports

A database optimization report must begin with an evidence-backed problem, state a testable hypothesis, and record a baseline before changes. Before comparing performance, verify business results on the exact same snapshot via key sets, values, and invariants; for transaction changes, also verify concurrency and isolation behavior.

Before/after figures must share identical definitions, units, workloads, and measurement conditions. Report latency percentiles, throughput, error rates, and resource usage, linking them to execution plans, cardinality estimates, statistics, indexes, and read/write mechanics. Simultaneously quantify added costs across storage, write amplification, CPU, memory, I/O, logs, locks, replication, and maintenance.

Conclusions must reflect both gains and limitations. Mark PASS only when correctness, target metrics, and guardrails all pass; use PASS WITH CONDITIONS when constrained rollout is needed; mark FAIL when requirements break; and mark INCONCLUSIVE when measurements lack reliability. A reproducible report that is honest about trade-offs and paired with a rollout/rollback plan equips the team to make clear, post-deployment verifiable performance decisions.
