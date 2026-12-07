# Reading explain plans and finding slow queries

A slow query may read too many rows, pick a poor join order, sort a large volume of data, or wait on another transaction. Sometimes SQL runs quickly in the database, yet the application spends a lot of time waiting on a connection pool or transferring results. Explain plans reveal the database's execution path; place them alongside metrics, activity, query samples, and APM to find the real root cause.

This lesson belongs to the **Databases** chapter, using Datadog Database Monitoring (DBM) to choose candidate queries to investigate, read PostgreSQL/MySQL plans, and validate a change. The queries, plans, and numbers below are synthetic examples for a test environment, not measurements from the learner's database. Field names, plan types, and collection support also depend on engine, version, and DBM configuration.

## 1. Choose the right question before opening a plan

"Slow query" has at least three distinct operational meanings:

| Question | Data to inspect | Priority focus |
| --- | --- | --- |
| Which users are waiting long? | Traces, end-to-end latency, related queries | Impact on specific requests |
| Which query consumes the most database time? | Call counts, time per call, total time | Reducing overall load |
| Why did a query group just get slower? | Timeline, plan, workload, and deployment changes | Finding regression root cause |

A query taking 20 ms that runs hundreds of thousands of times can contribute huge total time. A reporting query taking several seconds that runs once may have little impact on overall load, though it still matters to that report's users.

Define the goal: reduce response time, reduce database load, reduce timeouts, or ensure a job completes. Pick queries by that impact, not merely by the line with the largest cost or longest sample duration.

## 2. From Query Metrics to an investigation candidate

In DBM, select the engine and filter to the right environment, instance, database, and time window. Use Query Metrics to spot trends by normalized query: executions, duration, and time contribution within tracked data. Do not treat this list as an archive of every SQL statement ever executed. [Datadog: Exploring Query Metrics](https://docs.datadoghq.com/database_monitoring/query_metrics/).

A hypothetical ten-minute table:

| Query group | Calls | Average time/call | Illustrative total time |
| --- | --- | --- | --- |
| A: look up order | 100,000 | 20 ms | 2,000 seconds |
| B: monthly report | 20 | 5 seconds | 100 seconds |
| C: update cart | 2,000 | 150 ms | 300 seconds |

Multiplication helps visualize impact, not replace actual engine metric definitions. Total time can exceed wall-clock window time because many queries execute concurrently. It is also not synonymous with CPU seconds.

If A increases in calls while per-call duration stays flat, investigate call volume or N+1 first. If C keeps constant calls while per-call duration jumps sharply, prioritize plans, waits, and resources. If B misses a business deadline, there is still reason to prioritize B despite lower total load.

## 3. Lock scope to avoid comparing two different workloads

Record engine/version, instance, primary/replica, database/schema, query signature, time, and time zone. Append application version, user/role, and calling source if available. One normalized query can group many parameter values with vastly different behaviors.

For example, the same query fetching orders by tenant: a small tenant has a few hundred rows, a large tenant has millions. Their combined average can shift solely because the share of large tenants grew. A plan suited for the small group may be poor for the large group.

When comparing before/after, keep influential factors equivalent: parameter class, data volume, concurrency, cache, instance resources, and session settings. If you cannot hold them constant, record the differences and scope limits.

Do not paste query text containing real data into docs or shared channels. Use observability IDs, verified SQL structure, and synthetic data when reproducing. Request IDs and near-unique parameter values suit controlled lookups, not high-cardinality metric tags.

## 4. Query metrics, samples, and plans answer three different questions

```mermaid
flowchart LR
    A[Query Metrics: pick high-impact group] --> B[Activity and Samples: find context]
    B --> C[Explain Plan: read expected processing path]
    C --> D[Waits, resources, and APM: check root cause]
    D --> E[Test one change and re-measure]
```

Query metrics describe statistics over time. A sample is a point-in-time snapshot, not a full log of every execution. A plan describes how the engine expects to process the query; only `actual` fields collected via proper mechanisms are actual node execution figures. [Datadog: Exploring Query Samples](https://docs.datadoghq.com/database_monitoring/query_samples/).

A long query is more likely to show up in activity snapshots than a very brief one. Do not count samples and treat them as system-wide execution counts. If a query lacks a plan, check collection settings, permissions, query type, and support limits before dismissing it as unimportant.

When opening a sample, note timestamp, instance, and associated plan. Do not pair a plan from a replica yesterday with a timeout on the primary today just because the normalized SQL matches.

## 5. Distinguish estimated plans from actual execution

Plain `EXPLAIN` provides the optimizer's estimate. It shows scans, joins, sorts, and row/cost estimates, yet does not prove how long the query took under incident conditions.

`EXPLAIN ANALYZE` executes the statement and adds actual statistics per engine mechanics. In PostgreSQL, `ANALYZE` can execute data-modifying statements too; rolling back does not undo every external side effect or cost already incurred. Run it only within authorized scope and with full understanding of the query. [PostgreSQL 16: EXPLAIN](https://www.postgresql.org/docs/16/sql-explain.html).

Even a `SELECT` query can consume CPU/I/O, hold snapshots, or invoke functions with side effects. Use a test database, synthetic data, timeouts, and a stop plan. `EXPLAIN` without ANALYZE still needs privileges, planning, and metadata access; do not view it as a zero-cost operation.

Plans displayed in Datadog are not automatically `EXPLAIN ANALYZE` outputs. If only startup cost, total cost, plan rows, and plan width appear, read them as estimates. Do not relabel "cost" as milliseconds in reports.

## 6. How to read a plan tree

Start with the tree's shape: which tables/indexes provide data, where filtering happens, how joins occur, and where sorting/aggregation/limiting happen. In a typical tree plan, child nodes feed data to parent nodes; follow the path from data sources to the final result.

An illustrative structure:

```text
Limit
  Sort by created time descending
    Nested Loop
      Scan orders by tenant
      Lookup customers for each matching row
```

Engines do not always run every child node to completion. `LIMIT`, `EXISTS`, or other execution operators can stop early. Parallelism, unexecuted branches, and materialization also make reasoning differ from a simple sequential pipeline.

Look for where row counts remain large climbing up the tree, where work repeats many times, and where full buffering is required before returning rows. Do not pick the node "at the bottom of the page" as the culprit solely by visual position.

## 7. PostgreSQL: reading core fields

Abbreviated syntax example:

```text
Index Scan ... (cost=0.42..85.10 rows=20 width=48)
               (actual time=0.030..0.120 rows=18 loops=1)
```

`cost` uses the planner's estimated units; the pair represents expected startup and total cost. `rows` in the estimate is the number of rows the node expects to emit, not always rows read from the table. `width` is expected row width. Under actual, time is in milliseconds; when a node runs multiple times, time and rows are reported as per-loop averages alongside `loops`. [PostgreSQL 16: Using EXPLAIN](https://www.postgresql.org/docs/16/using-explain.html).

Two practical consequences:

- To understand repeated work, inspect both `rows` and `loops`; a tiny lookup can multiply into very many lookups.
- Cost and time on a parent node are inclusive of child work per plan reporting rules, so do not sum all nodes to get total time.

In parallel plans, workers and overlapping times also appear. Do not treat `parent time - child times` as a universally accurate self-time formula. Read engine annotations and actual plan structure before doing deep math.

## 8. Read rows, filters, and loops as workload

Consider a scan node emitting 60,000 rows after discarding another 1,740,000 rows via a filter. The query returns only 50 final rows, yet had to inspect a huge volume of data beforehand. The final 50 rows do not describe the true work done.

An inner lookup node with `actual rows=1`, `loops=80,000` shows it was called very many times. Even if each call takes around 0.01 ms, the repeated contribution can be substantial. This locates an area to analyze, not a reason to add this node's time a second time onto the parent's total.

A large gap between estimated and actual counts is a clue, yet verify reading conditions: are rows averaged per loop, was the node stopped early by `LIMIT`, and did the branch actually execute? Comparing a full-node estimate against a partially executed branch easily leads to false conclusions.

Focus where divergence begins and trace how it propagates into join choice, memory allocation, or processing order. A parent node with a bad estimate may simply inherit error from a child node.

## 9. Every scan needs context

| Observation | What it suggests | What to verify |
| --- | --- | --- |
| Sequential/table scan | Reading table range instead of selective lookup | Small table, returning many rows, or missing filter path? |
| Index scan/range scan | Bounded index use or ordered access | How many index entries and table rows read? |
| Bitmap scan in PostgreSQL | Collect matching locations then fetch heap | Selectivity, rechecks, and page count |
| Index-only/covering path | Capable of fetching columns from index | Engine conditions and remaining table visits |

Do not set a goal to eliminate every table scan. For small tables or queries fetching most rows, a sequential scan can be sensible. Conversely, seeing an index name does not prove a query is fast: it may traverse many entries or perform random table lookups.

Ask a concrete question: "How many rows need returning, how many were read, and can we narrow earlier via predicates or index order?" Then re-measure instead of forcing the optimizer to use an index just to make the plan look pretty.

## 10. Joins: examine both input sizes and iteration counts

A nested loop can be great when the outer side is small and the inner lookup is efficient. If the outer estimate is too low while actual rows are huge, the lookup side can repeat far beyond expectation. Trace outer selectivity, join predicates, and inner indexes.

Hash joins build a hash table and can spill when memory is insufficient. Merge joins require inputs in the needed order, potentially requiring prior sorts. Join names alone do not decide good/bad; data sizes, distribution, predicates, and resources explain the cost.

A join multiplying rows unexpectedly can also stem from a logic bug: a missing join condition, an unintended many-to-many relationship, or duplicate data. Verify correctness and semantics before adding an index to compute a wrong answer faster.

When considering join-order changes or hints, treat them as bounded experiments. A hint helpful for one parameter today can hurt on tomorrow's dataset. Prioritize understanding statistics and access paths before locking optimizer choices.

## 11. Sort, aggregate, LIMIT, and spill

Sorting may need to process many rows before returning the first ones. `LIMIT 50` does not guarantee the engine reads only 50 rows unless an ordered access path already exists. Aggregation may also read vast data to yield a small result.

Look for signs of sorts/hashes using off-memory resources, temporary data volumes, and corresponding durations. A top-N sort may use little memory yet still scan all candidate rows beforehand. Increasing memory will not shrink that oversized scan.

In PostgreSQL, `work_mem` applies per operation such as sort/hash, not as a single shared budget across all queries. Multiple operations and concurrent sessions can consume memory simultaneously. Do not increase it globally from a single spilled plan. [PostgreSQL 16: Resource Consumption](https://www.postgresql.org/docs/16/runtime-config-resource.html).

In MySQL, `Using filesort` indicates an extra sorting step, not proof of writing to disk. Read execution method, temporary data, and I/O before blaming slow storage. [MySQL 8.0: ORDER BY Optimization](https://dev.mysql.com/doc/refman/8.0/en/order-by-optimization.html).

## 12. Misestimates: statistics, skewed data, and correlation

Optimizers rely on statistics to choose plans. After large data changes, or with highly skewed data, estimates may no longer reflect the query subset under investigation. Correlated columns can also cause combined estimates to diverge sharply from reality.

For instance, a large tenant might have a completely different `status='pending'` ratio than the table overall. Estimating each column independently and multiplying can perform poorly for that tenant. Investigate statistics freshness and engine extended statistics rather than assuming one `ANALYZE` fixes every query. [PostgreSQL 16: Statistics Used by the Planner](https://www.postgresql.org/docs/16/planner-stats.html).

`ANALYZE` is a maintenance operation requiring privileges, resources, and proper scope. Do not repeatedly run it across all tables during an incident just hoping for a different plan. In the lab, make controlled changes and record both estimates and actuals before/after.

A large misestimate also does not prove slow runtime is caused by that error. If runtime is waiting on locks, refreshing statistics may not fix the active symptom. Combine plans with activity and waits.

## 13. MySQL: read output in the format being used

MySQL offers tabular, JSON, and TREE formats depending on version/command. Start with the fields of traditional output:

| Field | Brief interpretation |
| --- | --- |
| `type` | Table access/join method in the plan |
| `possible_keys` | Indexes considered, not necessarily used |
| `key` | Chosen index |
| `rows` | Estimated rows to examine |
| `filtered` | Estimated percentage surviving condition |
| `Extra` | Additional processing details |

`rows × filtered / 100` helps picture rows remaining for the next step, though it remains an estimate. `type=index` can mean a full index scan, unlike a lookup returning very few rows. [MySQL 8.0: EXPLAIN Output Format](https://dev.mysql.com/doc/refman/8.0/en/explain-output.html).

Do not read `Using index` and `Using index condition` as the same thing. One relates to covering queries from the index; the other relates to pushing conditions down into index access. Verify definitions and the actual columns selected, not just the index name.

MySQL's `EXPLAIN ANALYZE` executes the statement and outputs timing/rows/loops in supported formats. On MySQL 8.0, do not assume every `EXPLAIN` format works with `ANALYZE`. [MySQL 8.0: EXPLAIN Statement](https://dev.mysql.com/doc/refman/8.0/en/explain.html).

## 14. Example: fetching latest orders for a tenant

Hypothetical query:

```sql
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = 42
  AND status = 'pending'
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

Suppose the table is large, lacks a fitting index, and the lab captures the following **abbreviated illustrative** plan. Numbers exist to practice reading, not as benchmark measurements:

```text
Limit   (actual time=780.000..780.020 rows=50 loops=1)
  Sort  (actual time=779.990..780.000 rows=50 loops=1)
    Sort Key: created_at DESC, id DESC
    Sort Method: top-N heapsort  Memory: 32kB
    Seq Scan on orders
      (estimated rows=1200)
      (actual time=0.080..778.000 rows=60000 loops=1)
      Filter: tenant_id = 42 AND status = 'pending'
      Rows Removed by Filter: 1740000
```

Read along the chain of evidence:

1. Final output is 50 rows, yet the scan inspected roughly 1.8 million rows.
2. The scan emitted 60,000 matching rows before sorting to keep the top ones.
3. Top-N sort did not need to keep everything in memory, yet the input still read heavily.
4. Estimated 1,200 versus actual 60,000 is a clue about selectivity/statistics.
5. Most observed time sits on the scan path, so raising sort memory alone is not the first hypothesis.

One candidate to verify is an index matching the filter predicates and ordering. Another direction to check is statistics for tenant/status. Both can help, yet test them one at a time to know what caused the difference.

## 15. Propose an index as a hypothesis

In the PostgreSQL lab database, a candidate index for the query above is:

```sql
CREATE INDEX orders_tenant_status_created_id_idx
ON orders (tenant_id, status, created_at DESC, id DESC);
```

The idea is narrowing by tenant/status first and then walking in timestamp and id order to grab the leading rows. This is a hypothesis based on a specific query, needing validation against data distribution and remaining workloads. Multicolumn rules depend on index type and engine version. [PostgreSQL 16: Multicolumn Indexes](https://www.postgresql.org/docs/16/indexes-multicolumn.html).

A better plan can drop the separate sort step and reduce rows read. Do not promise a fixed speedup or assume it will always be chosen. Because the query selects `total_amount`, this index does not cover every selected column, so do not assume an index-only scan.

Also measure index size, write overhead, build time, and effects on other queries. Production DDL needs a rollout plan, locking strategy, and rollback path per engine; a `CREATE INDEX` statement in the lab is not an instruction to run directly on a live serving system.

If changing SQL, verify it still returns the exact same row set, order, and pagination behavior. Cutting latency by accidentally dropping rows or altering business semantics is not a successful optimization.

## 16. Buffers and I/O: read the right cache layer

In PostgreSQL, `BUFFERS` info helps separate sections reading many blocks from those hitting cache. Yet a shared block read does not prove every block came from physical storage: OS and storage caches also exist. A shared hit does not mean the query spent zero CPU either.

Cross-check buffer metrics, I/O timing when enabled, storage latency/throughput, and cache state. Do not add up buffers across all nodes as unique physical blocks, because reporting can include child work and repeated visits.

A second run being faster than the first can happen simply because the first run warmed the cache. Record run order, repeat trials, and compare equivalent conditions. Do not flush production caches to run a "fair" benchmark.

If runtime varies wildly with the exact same plan, examine I/O contention, CPU, concurrency, and maintenance activity. Plan metrics do not replace resource data in the same time window.

## 17. Plans do not explain all waiting time

A query using a good index can still wait on another transaction holding a lock. A long transaction, even while idle between statements, can hold resources that block other requests. Monitor activity, wait types/events, and blocking relationships provided by the engine. [PostgreSQL 16: Monitoring Statistics](https://www.postgresql.org/docs/16/monitoring-stats.html).

Map the timeline from the application:

```text
Receive request
  -> wait on connection pool
  -> send SQL
  -> database processes/waits
  -> transfer and read results
  -> serialize/transform data
  -> return response
```

If DBM shows low processing time while the application trace is long, inspect span boundaries and wait locations. A driver span may cover segments outside an engine metric. Additionally, a query returning huge row sets can be slow in transferring/reading results even when its scan path looks normal.

Do not blindly kill a blocker from a single sample. Verify the transaction, owner, hold duration, and rollback consequences before taking operational action. Reading a plan explains the processing path; intervening on a transaction is a separate decision needing business context.

## 18. Parameters and prepared statements can change plans

The same SQL structure with different parameter values may warrant different access paths. With prepared statements, engines also have mechanisms choosing parameter-dependent plans versus generic plans. In PostgreSQL, generic and custom plans are concepts to inspect when manual tests differ from application behavior. [PostgreSQL 16: PREPARE](https://www.postgresql.org/docs/16/sql-prepare.html).

Running `EXPLAIN` manually in an admin client with literals may not reproduce the mode the application uses. Role, `search_path`, session settings, parameter data types, and statistics at collection time also matter. Record them before claiming "running it by hand is fast, so the database has no problem."

Normalized data may omit the parameter values needed to reproduce an issue. Use synthetic data representing the distribution instead of embedding secrets in comments or turning on broad raw parameter capture. If parameter capture is needed, evaluate privileges and data policies separately.

Having multiple plans for one normalized query is not automatically an error. Compare plans alongside timing, sample counts, parameter class, and resources. A regression happens when the processing path shifts and worsens defined goals under comparable conditions.

## 19. Compare plans in Datadog without over-reading the data

In query details, open the plans section if collected. One query can have multiple plans and you can navigate from a plan to related samples. Not every query has a plan due to query type, configuration, or collection limits. [Datadog: Explain plans in Query Metrics](https://docs.datadoghq.com/database_monitoring/query_metrics/#explain-plans).

When a new plan appears alongside rising latency, note the correlation and verify: on which instance did the new plan run, for which parameter group, and after which data/index/config change? A deploy and a new plan occurring together do not prove the deploy caused it.

Cost is helpful for relative comparison within a matching optimizer context. Do not compare PostgreSQL cost against MySQL cost, or assume a percentage cost reduction guarantees an equal latency drop. Datadog also presents plan cost as a value to read relatively, not as absolute time. [Datadog: Explain plan cost](https://docs.datadoghq.com/database_monitoring/query_samples/#explain-plan-cost).

Save the query signature, plan identifier if available, timestamp, and internal link so others can reconstruct the investigation. When exporting JSON plans, check for sensitive metadata before attaching to reports or sharing outside permitted boundaries.

## 20. Rank hypotheses by evidence

| Observation | First hypothesis | Verification check |
| --- | --- | --- |
| Many rows discarded after scan | Filter path is not selective | Suitable query/index and actual rows |
| Large misestimate before join | Statistics or data distribution | Parameter groups, stats, before/after plans |
| Inner node runs too many loops | Large outer input or SQL N+1 | Outer row counts and join predicates |
| Sort/hash spill | Intermediate data or memory mismatch | Temp I/O, row width, concurrency |
| Stable plan, rising lock waits | Blocking transaction | Activity and blocker chain |
| Per-call stable, calls surged | Application call pattern changed | Traces and queries/request |
| Fast by hand, slow in app | Mode/parameter mismatch or non-SQL wait | Driver spans, pool, and statement prep |

Every hypothesis should state what observation would weaken it. If adding an index cuts rows read yet latency stays high due to locks, the accurate conclusion is that the read path improved while a waiting problem remains. Do not lump every change into "database optimized."

Change one primary variable per test. When forced to change multiple parts, explicitly state you cannot attribute the entire result to any single index, statistic, or configuration.

## 21. Hands-on practice in a lab database

Prepare an authorized PostgreSQL 16 or MySQL 8.0 lab, synthetic data, and DBM with query metrics. Viewing plans requires plan permissions and configuration for that engine. Do not generate heavy load or run `ANALYZE` on a real database just to get examples.

### Step 1: Pick workload and criteria

Use a synthetic orders table with tenant, status, created timestamp, and id. Seed small/large tenant groups with varying status ratios within lab resource limits. Record row counts, existing indexes, target query, and latency/total-load goals.

### Step 2: Observe in Datadog

Send a bounded number of query runs and note timestamps. Find the right normalized query and instance. Confirm what query metrics/samples show or omit; do not expect every single run to produce a sample.

### Step 3: Read the estimated plan first

PostgreSQL example:

```sql
EXPLAIN (FORMAT JSON)
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = 42 AND status = 'pending'
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

For MySQL, use `EXPLAIN FORMAT=JSON` with the corresponding `SELECT`. Inspect scans, rows, filters, joins/sorts, and limits. Record your prediction of where work is spent before measuring actuals.

### Step 4: Capture actuals within lab bounds

With PostgreSQL and an already-verified `SELECT`, you can run `EXPLAIN (ANALYZE, BUFFERS)` after setting a session statement timeout per the lab plan. With MySQL, pick the `EXPLAIN ANALYZE` syntax supported by your version. These commands execute the query, so keep run counts and stop conditions explicit.

Compare estimates with actuals, inspecting rows/loops and rows read/discarded. Note what you predicted correctly and what still lacks evidence. Do not treat a single actual run as representative of all workloads.

### Step 5: Test one change

Pick a justified index or query adjustment. Re-run with the same parameter groups and load level, verifying result correctness. Compare duration, rows/loops, I/O/temp, total load, and associated write overhead.

### Step 6: Check stability and wrap up

Repeat with small/large tenants and different cache states under controlled lab conditions. Record plans and before/after results, stop load generators, and tear down unneeded test config. Changes should only be proposed for rollout with evidence and an operational plan.

## 22. Before-and-after evidence table

| Indicator | Before | After | Comparison conditions |
| --- | --- | --- | --- |
| Query result | Row set / order | Must match contract | Same synthetic business data |
| Response time | Multiple observations | Multiple observations | Same parameter class and load |
| Total time / call count | Corresponding source values | Same source | Same window and instance |
| Rows read/emitted/loops | Per plan | Per plan | Estimated vs. actual clearly stated |
| Buffers/temp/I/O | If collected | If collected | Cache and settings recorded |
| Locks/waits | Context before | Context after | Do not ignore blocking |
| Change cost | Index/storage/writes | Incremental impact | Accounts for write workload |

Not every indicator is required on every engine. Record `not collected` or `not applicable` with a reason rather than entering zero. If only an estimated plan exists, limit conclusions to structure/estimates and add proper runtime measurements before claiming performance gains.

A change cutting 800 ms down to 100 ms in the lab is a result under those lab conditions. Before rolling out widely, verify whether production has the same data distribution, concurrency, and deployment constraints.

## 23. Common misreadings

- **The slowest query is always top priority:** ignores call volume and business impact.
- **Cost equals milliseconds:** mixes optimizer estimates with measured time.
- **Summing all node times:** double-counts inclusive work and ignores parallel execution.
- **Small row count means little read work:** can be output after discarding huge row counts.
- **Index scan guarantees speed:** can scan massive index ranges or do many table lookups.
- **Seq scan or nested loop is always bad:** ignores input sizes and selectivity.
- **Filesort always writes to disk:** without checking actual sort execution.
- **One plan sample proves every execution:** ignores sampling, timing, and parameters.
- **Rollback makes EXPLAIN ANALYZE harmless:** work and certain side effects may still happen.
- **Adding memory or indexes is a universal fix:** ignores locks, statistics, call patterns, and write costs.

## 24. Investigation conclusion template

```text
Scope and impact:
  Engine/version, instance, query signature, time range:
  Latency / timeouts / total load / affected users:

Evidence:
  Query metrics and call counts:
  Sample/plan, timestamp, and estimated vs. actual:
  Notable nodes, rows/loops, buffers/temp if available:
  Waits, resources, parameter class, and application traces:

Hypotheses:
  Cause with strongest evidence:
  Observations not yet explained:

Change and verification:
  SQL/index/stats/config tested:
  Correctness, performance, and cost before/after:
  Limits of the comparison:

Operational recommendation:
  Rollout scope, monitoring, and rollback path:
```

A thorough investigation connects real user or system impact to database work, clearly separating estimates from measurements. Explain plans help form and test hypotheses; business correctness, runtime, waits, and resources provide the deciding evidence on whether a change truly solves the problem.
