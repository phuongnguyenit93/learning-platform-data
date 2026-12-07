# Detecting and Investigating a Slow API Caused by SQL Queries

This hands-on lab moves from a high-latency API to evidence of an underlying SQL query, then tests an improvement on a lab PostgreSQL instance. You use Datadog to identify the scope of impact, select representative traces, correlate logs, and inspect database evidence if Database Monitoring is available.

The conclusion must be a verifiable causal chain: which operation made the request slow, which SQL statement was involved, what work the database performed, and which change reduced that work while preserving exact query results. Do not conclude "the database is slow" simply because you see a span named SQL.

The SQL portion applies only to a test database containing synthetic data. The table and index creation commands are lab exercises; applying schema or index changes to real systems requires a separate change plan under your team's process.

## 1. Required outcomes

You need to complete:

- An order-listing API with clear telemetry identity.
- A lab PostgreSQL dataset and a measurable query.
- A chart or monitor detecting latency within scope.
- Slow traces along with execution-path analysis.
- Related logs and database-side evidence.
- Before/after execution plans.
- A change backed by an explicit hypothesis.
- Comparison results under identical load and identical query semantics.
- A report containing root cause, evidence, and limits.

If DBM is available, include query metrics/samples evidence and APM correlation. Without DBM, use SQL spans and execution plans directly on the lab database and state the corresponding scope of conclusions.

## 2. Reference architecture

```text
Load generator
    → orders-api
        → connection pool
        → JDBC/driver
        → lab PostgreSQL

orders-api → SDK/Agent → APM, logs, metrics
PostgreSQL → DBM Agent if configured → query metrics/samples
```

Illustrative identity:

```text
env:lab
service:orders-api
version:0.9.0
team:commerce
Lab database: dedicated source identifiable in observability
Route: GET /customers/{id}/orders
```

The route must be normalized by the framework rather than creating a distinct resource per customer ID. Never put customer IDs into metric tags or service names.

Keep the application `version` tied to actual code. If you only add an index without changing code, do not change the app `version` just to make charts look like a new deploy; record the schema/index change timestamp separately.

## 3. Prerequisites

You need a lab PostgreSQL instance, an application instrumented for HTTP and the SQL driver, logs with correlation IDs, and permissions to view the relevant Datadog views.

Record the database, SDK, Agent, driver, and connection pool versions. Verify that a small request produces both an HTTP span and a SQL span before starting performance investigation.

If using DBM, follow the setup guide matching your hosting model and supported PostgreSQL version. DBM requires specific database and Agent configuration/permissions; it does not appear automatically just because APM is enabled. [Setting up Postgres](https://docs.datadoghq.com/database_monitoring/setup_postgres/)

Never alter production database configurations to complete this lab. Use synthetic data, lab credentials, and clear time/load limits.

Ensure clock synchronization is sufficient for correlation. Record the UTC window for each run and ground-truth output from the load generator.

## 4. Creating scoped synthetic data

Use a fresh lab database or a dedicated namespace confirmed to hold no data that must be preserved. Example creating a new schema and table:

```sql
CREATE SCHEMA dd_sql_lab;

CREATE TABLE dd_sql_lab.orders (
    id bigint PRIMARY KEY,
    customer_id integer NOT NULL,
    status text NOT NULL,
    created_at timestamptz NOT NULL,
    total_cents integer NOT NULL,
    payload text NOT NULL
);

INSERT INTO dd_sql_lab.orders (
    id, customer_id, status, created_at, total_cents, payload
)
SELECT
    g::bigint,
    1 + (g % 10000),
    CASE WHEN g % 10 = 0 THEN 'pending' ELSE 'completed' END,
    TIMESTAMPTZ '2026-01-01 00:00:00+00' + g * INTERVAL '1 second',
    1000 + (g % 90000),
    repeat('x', 200)
FROM generate_series(1, 500000) AS s(g);

ANALYZE dd_sql_lab.orders;
```

If the schema already exists, stop to inspect its contents and pick another test namespace; do not drop it or re-run `INSERT` blindly.

500,000 rows is an illustrative scale. Adjust to lab resources and record the actual row count and size. This synthetic dataset follows a uniform pattern and does not represent production customer distributions.

Initially, only the primary key on `id` exists. It does not efficiently serve queries filtering by customer/status and fetching the newest rows.

## 5. Building an endpoint with clear query and output

Endpoint contract:

```text
GET /customers/42/orders

Return up to 20 of the newest completed orders for customer 42,
ordered by created_at DESC, then id DESC for deterministic ordering.
```

Application query using bind parameters:

```sql
SELECT id, customer_id, status, created_at, total_cents
FROM dd_sql_lab.orders
WHERE customer_id = ?
  AND status = ?
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

The `?` placeholders illustrate a JDBC `PreparedStatement`. Use the driver's parameter binding rather than concatenating `customer_id` directly into a SQL string.

Pseudocode:

```text
handle_orders(customer_id):
    validate_customer_id()
    start_or_use_request_span()

    connection = acquire_connection()
    rows = execute_prepared_query(
        customer_id,
        "completed"
    )
    result = map_rows_to_response(rows)

    log_structured(
        event="orders.list.completed",
        returned_rows=count(rows)
    )
    return result
```

If you need to measure connection wait time separately, use appropriately scoped instrumentation or spans. Do not label the entire handler—including pool wait, mapping, and JSON serialization—as "SQL time".

Save before/after responses to verify the optimization does not drop filter conditions or alter row ordering.

## 6. Establishing measurement baselines before optimizing

Hold constant:

- Query semantics and test parameter set.
- Dataset size.
- App/database versions and compute resources.
- Pool size, timeouts, and driver configuration.
- Request rate/concurrency and request count.
- Warm-up and measurement windows.
- Sampling/indexing sufficient to observe the lab scope.

Measurement checklist:

| Layer | Metrics/quantities |
| --- | --- |
| Client | Offered rate, achieved throughput, errors, timeouts, latency |
| API | Request volume, latency distribution, error rate |
| Trace | SQL duration, SQL call count, wait or other processing gaps |
| Pool | Active/idle/pending counts and acquisition time if available |
| Database | Query duration, executions, waits, CPU/I/O, rows/buffers |
| Telemetry | Freshness, sample coverage, and submission errors |

Do not change pool size while adding an index if the goal is measuring the index's effect. If you change multiple factors, record it as a separate variant rather than attributing the entire change to SQL.

## 7. Generating bounded lab traffic

Start with low concurrency and a bounded iteration count. After warm-up, run a window long enough to observe repeatable behavior.

Example single request using `curl` from the shell:

```shell
curl --max-time 10 "http://localhost:8080/customers/42/orders"
```

The URL is valid only if the lab API exposes it there. A real load generator should log timestamps, HTTP status, and latency; it must have enough capacity not to become the bottleneck itself.

An illustrative load can start at one request per second and step up within resource limits. Do not open thousands of connections just to force the database to slow down.

Include several other customer IDs with matching data. Record the parameter set for post-change comparison. An ID with zero rows may behave very differently from an ID with many rows.

If the query is already faster than your target on a small lab dataset, record the actual measurement. You can still analyze the execution plan and resources or scale the test dataset in a controlled manner; never fabricate an alert trigger.

## 8. Detecting the slow API in Datadog

Confirm the scope `env:lab`, `service:orders-api`, and the actual framework-generated route/resource. Inspect volume, errors, and latency over the same window.

An APM monitor can track latency such as average or p99 scoped by service/resource over a configured window. Choose the metric type and unit from actual ingested data rather than typing a guessed metric name. [APM Monitors](https://docs.datadoghq.com/monitors/types/apm/)

Intended configuration in plain terms:

```text
Scope: env lab, service orders-api, order-list route
Indicator: selected and verified latency metric
Window: suited to the test traffic cadence
Threshold: agreed lab target or baseline
Missing data: explicit handling; do not treat missing data as zero latency
Owner: commerce
Notification: test channel or lab status log
Runbook: pick slow trace and inspect SQL/queue/wait
```

Specific thresholds depend on baseline and targets. An illustrative figure like 200 ms is not a universal recommendation for every API.

With low traffic, p99 has few samples and fluctuates easily. Report request count, average, and an appropriate distribution; do not draw conclusions from an under-sampled percentile.

## 9. Selecting representative traces instead of only the slowest one

Collect several traces from the same run:

- One trace near typical duration.
- One typically slow trace.
- One very slow or timed-out trace if one actually occurred.

Keep route, version, and comparable parameters consistent when comparing.

Trace Explorer distinguishes Live Search over newly ingested data from searching indexed data. When a trace cannot be found, check the search mode, time window, and sampling before blaming SQL. [Trace Explorer](https://docs.datadoghq.com/tracing/trace_explorer/)

Within a trace, record:

```text
Trace ID:
Service/version and route:
Request duration:
HTTP status:
Related SQL spans:
SQL call count:
Per-span durations:
Parallel or nested spans:
Unexplained gaps:
```

A single representative trace forms a hypothesis; multiple traces and aggregate figures tell you whether the issue repeats and has broad impact.

## 10. Reading slow execution paths properly

Suppose a trace totals 800 ms, with a SQL span taking about 720 ms and non-SQL work on the synchronous path taking about 80 ms.

This indicates SQL sits on most of the sample request's execution path. It does not prove all 720 ms were database CPU: driver overhead, network, server-side waits, or related work may be inside that span.

Do not sum durations of nested spans. If a parent wraps a child, adding both double-counts time. With parallel spans, summed durations can also exceed request wall time.

Ask:

- Does the request wait for SQL to finish, or is other work running in parallel?
- Is there one long query or many short queries?
- Does the SQL span start after a significant pool-wait gap?
- Is row mapping or response serialization large?
- Are retries or timeouts causing repeated calls?

What matters as evidence is the relationship and ordering on the critical path, not a percentage computed from poorly understood durations.

## 11. Distinguishing similar-looking causes

| Issue pattern | Clues to look for | Verification path |
| --- | --- | --- |
| Heavy scan/sort query | One or a few long SQL spans | Execution plan, rows, buffers, workload |
| N+1 | Many SQL spans with the same pattern in one request | Queries/request count and ORM logic |
| Connection pool wait | Acquire/pending gaps growing | Pool telemetry and acquire spans if present |
| Lock contention | Query waiting, database shows wait/blocker | DB sessions/waits |
| I/O or CPU saturation | Many queries affected, resource usage elevated | Database/node metrics in the same window |
| Network/driver | Long client span while DB execution differs | Compare same query/instance and network |
| Mapping/serialization | Short SQL, long app processing outside SQL | Spans/profiles and response size |

Do not automatically blame trace gaps on the pool without acquire measurements. Do not attribute every wait to a missing index.

The primary lab tests a hypothesis about access/sort paths for a specific query. The other branches serve as controls to avoid fixing the wrong layer.

## 12. Correlating logs with the request and target query

From a slow trace, open the related logs and check:

- Timestamp, `service`, `env`, `version`.
- Correlation IDs.
- Handler start/completion events.
- Returned row count.
- Driver timeouts or errors if any.
- Related schema/deploy markers.

Never log credentials, full user payloads, or sensitive SQL parameter values. A normalized query and an operation identifier are usually enough to scope an investigation.

A small number of rows returned by the API does not mean the database read only that many rows. A query may scan or sort many rows just to return the latest 20. That is why an execution plan is needed.

A "query finished" log with an app-measured duration also requires knowing what the timer wraps: acquire, execute, fetch, or map. Name the field clearly so it can be compared fairly against SQL spans and database-side metrics.

## 13. Using DBM when available

DBM Query Metrics show trends for normalized queries and indicators like requests, average latency, and total time. Track queries by database/host/scope and query signature rather than relying solely on a SQL string snippet that may be truncated. [Exploring Query Metrics](https://docs.datadoghq.com/database_monitoring/query_metrics/)

Check:

1. Does the target query appear in the monitored set?
2. How did execution counts and average latency change?
3. Is total time high due to high frequency or slow individual runs?
4. Do the instance and database match the API's target?
5. Were there concurrent waits or other DB load at the same time?

Query Samples are snapshots, not every execution. A single run lacking a sample does not prove it did not execute; samples are useful for inspecting concrete cases alongside trends. [Exploring Query Samples](https://docs.datadoghq.com/database_monitoring/query_samples/)

Do not compare API p99 directly to average query latency and expect them to match. Those two metrics have different scopes, distributions, and data sources.

If DBM is unavailable, note the missing evidence and perform checks directly on the lab database. Never fabricate DBM screenshots or numbers to complete a report.

## 14. Correlating APM with DBM when supported

DBM–APM correlation requires both products to be configured along with supported SDK/driver versions. `full` propagation mode links specific traces; `service` mode mainly provides service-level attribution. For Java prepared statements, verify current version support. [Correlate Database Monitoring and Traces](https://docs.datadoghq.com/database_monitoring/connect_dbm_and_apm/)

In a suitable lab you can set:

```text
DD_DBM_PROPAGATION_MODE=full
```

This configures a supported integration; it does not guarantee every query appears in samples or every runtime behaves identically.

Verify with fresh data and the APM link/badge on a query sample when one appears. Cross-check service, database, and query rather than treating an icon alone as proof.

SQL comment propagation passes metadata to the database. Enable it only within agreed scope, and never put user content or secrets into comments to identify requests.

If direct linking is unavailable, you can still correlate by signature, instance, and timestamp, while noting it is scope-level correlation rather than claiming proof of the exact same execution.

## 15. Capturing the lab query execution plan

On the lab database, using representative parameters:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, customer_id, status, created_at, total_cents
FROM dd_sql_lab.orders
WHERE customer_id = 42
  AND status = 'completed'
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

`EXPLAIN ANALYZE` actually executes the statement to gather runtime numbers; it does not merely estimate a plan. Run this here only on the known lab `SELECT` with appropriate timeouts/scope—never apply this blindly to write statements on real data. [PostgreSQL EXPLAIN](https://www.postgresql.org/docs/current/sql-explain.html)

Save the full output and timestamp. Record execution count, cache state effects, and relevant resources.

The literal query above is illustrative. When the app uses a `PreparedStatement`, actual plans also depend on parameter binding and plan-caching modes. Do not assert that a literal plan is always identical to the application's plan; verify actual executions when needed.

Do not expect fixed numbers in the plan. The planner may choose sequential/parallel scans and different sorts depending on data, statistics, configuration, and PostgreSQL version.

## 16. Reading the plan by question

Focus on:

| Item | Question |
| --- | --- |
| Scan | Which part of the table or index is read? |
| Filter | How much data is discarded to find matching rows? |
| Sort | Must it sort separately just to take 20 rows? |
| Rows | Is there a large gap between estimated and actual rows? |
| Loops | How many times did a node execute? |
| Buffers | Where do buffer hits and reads appear? |
| Execution time | What was the measured time in the lab run? |

PostgreSQL displays plans as trees; estimated cost is not milliseconds. Read the tree structure, actual rows/loops, and execution times instead of staring at a single cost number. [Using EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html)

Do not add parent and child node times as independent costs. Do not treat `shared hit` as physical disk reads. A query running faster on the second try may simply be warm in cache without any plan change.

A sequential scan is not automatically a bug. It can be optimal for small tables or wide result sets. You must show it performs unnecessary work for a selective query relative to the lab goal.

## 17. Writing a hypothesis before adding an index

Example hypothesis:

```text
The query filters on customer_id/status and fetches the 20 newest rows.
Initially only the primary key on id exists.
Plans and measurements show excessive reading/filtering/sorting
relative to the small returned result set.

A B-tree matching the equality filters and sort order can
narrow the scan range and avoid or reduce the sort step.
```

Proposed index for the lab:

```sql
CREATE INDEX orders_customer_status_created_id_idx
ON dd_sql_lab.orders (
    customer_id,
    status,
    created_at DESC,
    id DESC
);
```

A multi-column B-tree can leverage leading columns matching conditions; column choice should fit queries and data rather than following a "index every column" rule. [Multicolumn Indexes](https://www.postgresql.org/docs/current/indexes-multicolumn.html)

An index matching `ORDER BY` combined with `LIMIT` can retrieve the first rows without sorting the entire matching set as before. The planner still chooses based on estimated cost. [Indexes and ORDER BY](https://www.postgresql.org/docs/current/indexes-ordering.html)

This index creation command is strictly for the isolated lab table. In production, building indexes impacts resources, locking, writes, and storage; do not treat a lab snippet as a complete rollout plan.

## 18. Verifying the plan and results after the change

Re-run the exact same `EXPLAIN (ANALYZE, BUFFERS)` and `SELECT` over the same scope.

Check:

- Does the plan use the expected access path?
- How did read/filter/sort work change?
- Are actual rows and result ordering still exact?
- Did execution time improve across comparable runs?
- Does the improvement hold across multiple customer IDs?

Never force the planner by disabling sequential scans just to get an `Index Scan` line in your report. If the planner ignores the index, investigate selectivity, statistics, query mismatch, or table size.

Seeing an index used does not automatically prove the whole API is fast. It is one piece of evidence; return to the request path and measure from the client.

Because index creation and initial queries warm caches, record warm-up explicitly and compare using a consistent protocol. Never compare a cold run before the change against a warm run after and credit the entire drop to the index.

## 19. Repeating the API workload under identical conditions

Keep app version and code constant if only an index was added. Run the same parameter set, concurrency, pacing, and window length.

Before/after comparison table:

| Metric | Before | After | Window/scope |
| --- | --- | --- | --- |
| Offered/achieved requests | Actual recorded | Actual recorded | Identical mix |
| Errors/timeouts | Actual recorded | Actual recorded | Identical definition |
| Client latency | Distribution | Distribution | Explicit sample count |
| API latency | Selected indicator | Same indicator | Same resource |
| SQL calls/request | Count | Count | Matching sample traces/metrics |
| SQL duration | Distribution/samples | Matching | Do not mix sources |
| DB execution/buffers | Plan output | Plan output | Same query |
| CPU/I/O/pool | Observed | Observed | Clear scope |
| API output | IDs/order/count | Verified match | Same parameters |

Run multiple iterations to gauge variance. If the shift is smaller than noise, report it as inconclusive rather than cherry-picking the best run.

Check whether monitors recover with fresh data and valid conditions. A green monitor caused by zero traffic or missing data does not prove latency improved.

## 20. Example conditional interpretation of results

Suppose a synchronous trace before the change showed:

```text
Request: 800 ms
SQL on execution path: ~720 ms
Outside SQL: ~80 ms
```

After the change under equivalent load:

```text
Request: 110 ms
SQL on execution path: ~30 ms
Outside SQL: ~80 ms
```

At the same time, the plan shows reduced read/sort work and API output stays identical. This chain of evidence supports the hypothesis that optimizing the query path reduced latency.

These numbers are illustrative, not expected fixture defaults. Report your actual lab measurements.

If SQL drops while the request remains 800 ms, investigate the remainder: pool wait, another service, mapping, network, or load differences. If the plan changes while latency stays flat, check whether the query wasn't dominant or the measurement lacked resolution.

Do not take the drop in one sample trace as the percentage improvement of system-wide p99. Aggregate metrics must be re-measured over an appropriate request set.

## 21. Extended branches: N+1, locks, and pool

### N+1

If a request shows many short SQL spans with the same pattern, count queries per request and inspect ORM logic. The fix may be batching, joining, or an appropriate fetch strategy—not necessarily an index.

After fixing, verify both correctness and query count per request. A wide join query can transfer more data, so you still need to measure.

### Lock

If duration is mostly wait/blocking, check blocking sessions and transactions in the lab or available observability views. Never terminate a real session just because it appears in a snapshot; determine its impact and owner first.

An index might not solve lock contention or long-running transactions. You need evidence that the wait segment decreased after an appropriate change.

### Pool

If many requests wait for connections, inspect active/idle/pending counts, acquisition time, and database capacity. Increasing pool size blindly can shift bottlenecks down into the database.

Fixing a slow query can reduce connection hold time, though you must measure to confirm. Do not label every pool timeout an "SQL execution timeout".

## 22. Preserving privacy, scope, and collection cost

Use synthetic data. Never log sensitive bind values or payloads just to make queries easier to read. Keep route/resource names normalized and tags bounded.

Choose time-bounded sampling/retention sufficient for the lab. Never keep 100% of production traffic just to catch one test request.

DBM samples and traces cover different datasets. Do not add customer IDs to metric tags to join them. Use supported correlation or align by query signature, database, and timestamp, stating your confidence level clearly.

Watch span volume, log volume, and database resources during tests. Shut down load generators and temporary debug settings when done.

Indexes benefit specific read queries while adding storage and write-maintenance overhead. In the lab report, explicitly list untested aspects like write-heavy workloads rather than claiming a solution optimizes every scenario.

## 23. Verifiable investigation report

```text
Objective and scope:
API/route, env, service, version:
Database/driver/pool and versions:
Lab dataset: row count, distribution, size:
Parameter set and workload:
UTC window, warm-up, iteration count:

Detection:
  latency, volume, errors, monitor
Trace:
  ID, execution path, SQL calls, unexplained gaps
Logs:
  correlation and relevant events
Database:
  query/signature, instance, metrics/samples if available
Plan before:
  scan/filter/sort, rows/loops, buffers, time

Hypothesis:
Change:
  index/schema change or code change
Plan after:
Before/after API results:
Performance under identical load:
Consumer/monitor post-fix:
Costs and trade-offs:
Data/sampling/DBM limits:
Follow-up work:
```

Distinguish observations, inferences, and verified facts. "Long SQL span" is an observation; "missing access path caused most latency" requires plans, a tested change, and controlled comparison results.

Do not store credentials or unrelated data in the report artifact. Query links must specify scope and time range so others can reopen the exact view.

## 24. Acceptance criteria

| Criterion | Met when |
| --- | --- |
| Detection | Scoped latency evidence exists, not just intuition |
| Query identity | Actual SQL/operation and database involved are identified |
| Breakdown | Distinguishes one slow query, N+1, pool, and waits using evidence |
| Plan | Actual before/after plan outputs are present and accurately explained |
| Hypothesis | States which database work the index/query change expects to reduce |
| Correctness | Response filtering, ordering, and row counts remain identical |
| Controlled test | Identical workload, core settings, and units |
| Effectiveness | Client/API/SQL re-measured, not just looking at `Index Scan` |
| Limits | Mentions cache, sampling, sample size, and DBM availability |
| Operations | Tests stopped; schema change and follow-ups documented |

If no alert fired because the lab workload was already faster than the threshold, state that clearly and use measured numbers to evaluate. Never fake an alert state.

If the query turned out not to dominate latency, proving the initial hypothesis wrong and picking the next evidence-based branch is a successful outcome.

## 25. Self-check questions

1. Why does a long SQL span not by itself prove the database spent that time on CPU?
2. Why does returning 20 rows not mean only 20 rows were read?
3. Why should you not sum durations of every span in a trace?
4. How can a fast but frequently run query dominate total database time?
5. Does Query Samples lacking an execution prove the query never ran?
6. Why is estimated plan cost not milliseconds?
7. When a prepared statement's plan differs from a literal plan, what limitation must be noted?
8. Why should app `version` not be changed if only an index is added?
9. When can increasing pool size worsen a database problem?
10. Which evidence links a SQL change to an API latency improvement?

The lab is complete when you can explain the path from symptom to query, from query to database work, and from change to measured result. Datadog gives you the views to choose where to investigate; execution plans and controlled measurements verify the cause instead of optimizing by guesswork.
