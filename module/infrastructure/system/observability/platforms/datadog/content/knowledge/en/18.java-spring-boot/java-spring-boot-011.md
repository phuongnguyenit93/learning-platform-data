# Analyzing a Slow Request from HTTP to SQL Queries

When a Spring Boot endpoint responds slowly, seeing a long database span is the starting point of an investigation, not the root-cause conclusion. A request may wait on a connection, run an expensive SQL statement, trigger many small SQL queries, wait on locks, process a huge result set, or serialize data after the query has already finished.

This lesson walks from an HTTP symptom in Datadog APM to evidence in JDBC and the database, then verifies a change. The running example is an order-listing endpoint `GET /orders` on `orders-api`. All durations, data tables, and queries in this lesson are illustrative and must be cross-checked against your actual instrumentation and database.

## 1. Rewrite the Symptom into an Investigation Scope

Before opening any trace, define:

| Detail | Example question |
| --- | --- |
| Service and environment | Is it definitely `orders-api` in production? |
| Resource/route | Is only `GET /orders` slow or every endpoint? |
| Time window | When did it start; does it align with a release or config change? |
| Latency distribution | Did the median shift or only the p95/p99 tail? |
| Traffic and errors | Did traffic, timeouts, retries, or error rate climb? |
| Affected cohort | A single version, instance, region, or result-size group? |

Example testable statement:

> Between 10:00 and 10:20, p95 of GET /orders increased while request rate stayed near baseline; requests returning many rows are more visibly affected, concentrated on the new version.

This statement guides selecting traces and baselines. "The database is slow" is already a hypothesis about cause and should not replace the initial symptom description.

Do not infer traffic-wide distributions solely from retained traces, because retention can favor errors and slow requests. Use scoped APM/traffic metrics with clear denominators to confirm impact, and use traces to investigate individual executions.

## 2. Verify Sufficient Data to Walk from HTTP to SQL

An expected path in Spring Boot might look like:

```text
HTTP entry span
└─ Controller / Service or custom business span
   └─ Repository / ORM
      ├─ JDBC query
      ├─ JDBC query
      └─ Transaction commit or related operation when instrumented
```

Span names and nesting depth are not fixed. The Java agent automatically instruments supported integrations; not every controller/service/repository class automatically gets its own span. When a business boundary is missing, add a targeted custom span rather than assuming traces capture every method.

Checks to verify:

- The JVM loaded the tracer and HTTP/JDBC integrations compatible with the libraries in use.
- Requests carry continuous trace context across the steps to analyze.
- Needed spans were ingested and can be opened in the investigative scope.
- Timestamp, service, environment, and version/instance identifiers are sufficient to correlate.
- If using DBM, the database and correlation feature are configured properly.

Missing SQL spans can mean the request hit a cache or another branch, yet can also mean an uninstrumented driver/integration or incomplete telemetry. Distinguish these possibilities before concluding the request did not query the database.

## 3. Find Slow Traces and Baseline Traces

An initial query in Trace Explorer might be:

```text
service:orders-api env:prod resource_name:"GET /orders"
```

Adjust `resource_name` to match the actual route value in your data. Apply time, duration, and version/instance filters in the UI. Do not treat raw URLs containing dynamic IDs as canonical resources if the application normalizes routes.

Pick a small comparable set:

| Sample | Purpose |
| --- | --- |
| Typical slow trace during the incident window | Understand the common abnormal call path |
| Slowest trace with complete context | Spot an extreme pattern needing separate triage |
| Normal trace on same endpoint and version | Compare structure and where time sits |
| Pre-release trace or older version trace | Check behavior shifts with other factors comparable |

Baselines should be business-comparable: similar query filters, page size, row counts, or cache state when those factors matter significantly. A request returning 5 rows is a poor baseline for a request processing 5,000 rows merely because they share a route.

Save permalinks or trace IDs per investigation procedure. Record the timeframe and search filters so others can verify the same evidence.

## 4. Read the Timeline Before Reading Method Names

Datadog Trace View provides views such as flame graph, span list, and waterfall for reading spans and metadata over time. Pick the view that clarifies when spans start, end, nest, or run in parallel. [Trace View documentation](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/).

Example 1,200 ms request:

| Observed span | Relative start | End | Duration |
| --- | --- | --- | --- |
| HTTP GET /orders | 0 ms | 1,200 ms | 1,200 ms |
| Custom `orders.list` | 90 ms | 1,050 ms | 960 ms |
| Cache lookup | 100 ms | 120 ms | 20 ms |
| JDBC query | 300 ms | 900 ms | 600 ms |

Assume the custom and cache spans in this table already have suitable instrumentation. From this table alone, you can say:

- The JDBC call takes a large block inside `orders.list`.
- An unexplained gap exists before the JDBC call, from after cache lookup until 300 ms.
- Time remains after the JDBC call before the business step and HTTP request end.

You cannot yet say the gap before JDBC is connection wait, or the time after JDBC is JSON serialization. Those labels require extra evidence.

Do not sum 1,200 + 960 + 600 ms and call that request time. Parent spans encompass child span durations, so summing double-counts.

## 5. Distinguish Duration, Time Outside Child Spans, and CPU

In a synchronous execution segment with complete child spans, time outside child spans can be pictured as:

```text
Parent duration
minus timeline intervals covered by the union of matching child spans
```

This is a timeline reading model, not an assertion about the exact formula of every UI metric. When child spans overlap, consider the covered time span rather than summing durations directly.

Example with two parallel dependencies:

```text
Dependency A: 100–500 ms → 400 ms
Dependency B: 100–600 ms → 500 ms
```

The interval from 100 to 600 ms is 500 ms, not 900 ms. Identifying which path keeps the request waiting establishes the critical path, alongside sequential steps before and after it.

Time outside child spans can include:

- CPU spent in application logic.
- Waiting on connections, locks, or schedulers lacking their own spans.
- Data mapping/hydration.
- Serialization and response writing per actual instrumentation boundaries.
- An unobserved integration.
- Runtime or resource interference.

Thus, "high self/exclusive time" does not equal high CPU. Use profiling, thread stacks, pool metrics, or JFR to verify unexplained intervals when needed.

## 6. Identify Which Database Calls Stand Out

Open the database span and record what metadata is actually present:

| Metadata group | How to use |
| --- | --- |
| Database type and operation | Distinguish PostgreSQL/MySQL/SQL Server and SELECT/UPDATE/... |
| Resource or normalized SQL | Identify the query pattern |
| Duration and timestamp | Place the query on the request's wait path |
| Peer/database instance | Identify the actual database; avoid confusing primary/replica |
| Errors | Timeouts, connection errors, or SQL errors per recorded data |
| Occurrence count | Spot retries, loops, or N+1 |

Do not assume a database span always carries `service:postgres` or a fixed name. Naming depends on integrations and configuration; inspect actual spans.

Normalized SQL might look like:

```sql
SELECT id, customer_id, status, created_at
FROM orders
WHERE tenant_id = ?
  AND status = ?
ORDER BY created_at DESC
LIMIT ?;
```

This is an illustrative JDBC query shape, not a statement run directly with bind values on every database. The goal is recognizing predicates, sorting, limits, and selected columns.

You do not need customer data or raw bind values to begin investigating. If a system requires inspecting specific values, use mechanisms and data policies designed for that purpose rather than turning on full parameterized SQL logging across all instances.

## 7. One Long JDBC Span Does Not Separate All Database Time Components

Duration observed on the JDBC side reflects operation time within integration boundaries. It is not automatically a pure measure of database CPU.

Segments potentially involved along the path from app to data:

```text
Request connection from pool
    ↓
Prepare / send JDBC operation
    ↓
Network and database-side handling
    ↓
Database waiting on locks, I/O, or execution
    ↓
Transfer / read results per driver mechanism
    ↓
ORM mapping / data handling inside the application
```

Which parts a single span covers must be verified for your driver, method, and instrumentation. Do not assume connection acquisition sits inside the query span; nor assume all result-set rows and hydration finish when that span ends.

Three distinct hypotheses:

| Observation | Hypothesis | Additional data needed |
| --- | --- | --- |
| App waits long before first query; query itself is short | Connection wait or uninstrumented work | Pool pending/acquisition time, stacks, narrow custom span |
| JDBC call is long; database also shows matching long query | Query execution or waits inside database | Query samples, wait events, plan, and host metrics |
| JDBC call is long yet matching server sample is short | Network/driver/result reading or mismatched correlation | Same execution, result size, network, and profiling |

Do not compare a fast query sample from a different moment with a slow JDBC span and declare the database innocent. Both sources must match in scope and execution whenever possible.

## 8. Check the Connection Pool Before Increasing Pool Size

With HikariCP, connection acquisition calls can wait when the pool has reached its limit and no idle connections remain, until one frees up or a timeout expires. [HikariCP documentation](https://github.com/brettwooldridge/HikariCP).

Signals to compare within the same timeframe and instance:

- Active, idle, and max pool connections.
- Tasks waiting for a connection, if provided by metrics sources.
- Acquire duration and timeouts.
- Connection hold time and transaction length.
- Application traffic, instance count, and total connections to the database.

JVM runtime metrics do not automatically provide all pool metrics. You may need Micrometer, JMX, or a configured integration; confirm names and units against your actual source.

Pool saturation has multiple causes: long queries, transactions holding connections during external HTTP calls, leaked connections not returned per lifecycle, or concurrency exceeding database capacity. Enlarging the pool can shift queuing onto the database and worsen contention.

Total potential connections opened by an application also depend on instance count:

```text
20 instances × max 30 connections/instance
→ potential for up to ~600 connections from this group
```

This is an illustrative configuration ceiling, not the number of connections currently open. When scaling services or resizing pools, evaluate the database's connection budget alongside other client applications.

## 9. Pivot to Database Monitoring When Correlation Exists

APM answers "how did this request call the database." Database Monitoring adds query metrics, samples, waits, or explain plans depending on engine and configuration.

For correlation to work, check database, driver, tracer, Agent, and propagation mode requirements. Context-attaching mechanisms vary by engine; some modes modify SQL metadata or session state. Do not enable a mode from an example on every database without checking compatibility. [Correlate Database Monitoring and Traces documentation](https://docs.datadoghq.com/database_monitoring/connect_dbm_and_apm/).

Once the feature is verified:

1. Select the database span on the request under investigation.
2. Follow the link to DBM if provided in the UI.
3. Cross-check the query sample, database instance, and timestamp.
4. Inspect related query metrics, waits/locks, or explain plans.
5. Return to the trace to assess impact on the whole request.

Absence of a DBM link does not prove the query never ran. Configuration may be missing, support prerequisites unmet, no matching sample captured, or APM/DBM retention mismatched. You can still investigate using normalized queries, timing, and database metrics, while noting lower certainty than direct correlation.

## 10. Read Plans and Waits to Distinguish Causes of Slow SQL

A long query can stem from:

| Cause group | Typical evidence to look for |
| --- | --- |
| Reading too much data | Rows scanned/returned and scan strategy per engine |
| Expensive joins or sorts | Plan nodes, intermediate size, spills, or I/O |
| Bad estimates | Estimated rows diverging from actual rows where actual stats exist |
| Lock waits | Wait/lock chains and lock-holding transactions |
| Saturated database resources | CPU, I/O, memory, connections in the same window |
| Parameter/data-dependent plan | Compare plans and comparable workload shapes |

Absence of an index scan is not automatically bad: for certain queries, datasets, or row selectivity, another scan can make sense. Conversely, using an index does not prove a query is efficient if it still touches many rows or performs heavy follow-up work.

Datadog DBM provides query metrics, query samples, and explain plans where supported. Use them to select hypotheses, then confirm with schema and workload knowledge. [Getting Started with Database Monitoring](https://docs.datadoghq.com/getting_started/database_monitoring/).

In PostgreSQL, distinguish estimated cost in a plan from actual milliseconds. `EXPLAIN ANALYZE` actually executes the statement to gather execution statistics; it does not just inspect metadata. Run it only in permitted environments and scopes with appropriate load, especially when statements modify data or invoke functions with side effects. [PostgreSQL EXPLAIN documentation](https://www.postgresql.org/docs/current/using-explain.html).

This lesson does not require re-running heavy queries in production. Prefer captured evidence, reproducible test environments, or database procedures approved by operations.

## 11. Spot N+1 Queries from Trace Shape

Requests are not always slowed down by one single query. A trace can show one list query followed by many nearly identical queries fetching relationships per item.

Example:

```text
orders.list
├─ SELECT ... FROM orders ...               30 ms
├─ SELECT ... FROM order_items WHERE ...    12 ms
├─ SELECT ... FROM order_items WHERE ...    11 ms
├─ SELECT ... FROM order_items WHERE ...    13 ms
└─ ... repeated per order
```

If 50 related queries run sequentially at ~12 ms each, that group alone can add around 600 ms. That sum only holds when queries run strictly sequentially without double-counting an enclosing span.

Check:

- How many times the same normalized query repeats within one request.
- Whether the count scales with the number of returned items.
- Whether queries originate in the service layer, mapping, or serialization.
- Which fetch strategy, entity graph, projection, or batch fetching is in use.

Hibernate offers fetching strategies to control how associations are loaded; picking an appropriate fetch plan can avoid unintended secondary selects. Do not blindly flip every association to eager as a universal fix, as that can pull unneeded data and spawn other queries. [HQL Association Fetching guide](https://docs.hibernate.org/orm/6.6/querylanguage/pdf/Hibernate_Query_Language.pdf).

A solid solution preserves result correctness, size limits, and pagination behavior. Reducing query count via a massive join can inflate intermediate row counts, memory, and network transfer; measure both sides.

## 12. Watch for Late SQL Triggered by Transactions and Serialization

In JPA, when a repository method is called does not always align with when all SQL executes. Flushes can fire per transaction/provider lifecycle; lazy loading can trigger when properties are accessed later.

Example trace tree:

```text
HTTP GET /orders
├─ orders.list
│  └─ SELECT orders
└─ response rendering step
   ├─ SELECT customer
   └─ SELECT order_items
```

If SQL appears after the custom service span has already closed, first check whether it is lazy loading during mapping/serialization or truly another step. Do not simply stretch the custom span to hide where it fired.

Questions to answer:

| Question | Significance |
| --- | --- |
| Does the response return entities or DTOs/projections? | Are associations accessed unintentionally during JSON serialization? |
| Where do transactions start and end? | Over what interval are connections/locks held? |
| Are external network calls made inside an open transaction? | Do external waits prolong database resource holds? |
| When do flush/commit happen? | Do write SQL or errors fire after the code block under focus? |
| What is the request-scoped persistence context setting? | Do conditions for late lazy loading exist in that environment? |

Do not alter transaction boundaries or disable a Spring mechanism based solely on a trace picture. Verify consistency, lazy-access behavior, and business contracts after any change.

## 13. When the Remaining Time Sits in the JVM or Response Rendering

If queries are already short yet the HTTP request stays long, return to the unexplained timeline segments. A large result set can prolong mapping, DTO creation, serialization, or increase allocation.

Cross-check on the same instance and timeframe:

- Container CPU and throttling.
- Heap, GC, and pause events if a suitable source exists.
- Thread/worker states, queues, and pool limits.
- Row counts/response size measured without capturing real payloads.
- Profiling/JFR for hot code paths or allocations when collectible safely.

A gap without child spans is not by default GC. A long JDBC span also does not rule out CPU or throttling affecting the client side. Use supplemental sources to differentiate rather than guessing labels for unknown segments.

If responses are too large, bounding page size, using projections, or adjusting the API model may help more than tuning an already fast query. Preserve data ordering, pagination, and client contracts.

## 14. Walk Through an Illustrative Case from Hypothesis to Conclusion

Returning to the 1,200 ms request from earlier. The team records:

| Initial evidence | What can be stated |
| --- | --- |
| HTTP 1,200 ms, `orders.list` 960 ms | The business step accounts for most request latency |
| JDBC query 600 ms | There is a notable database call to inspect |
| Gap from cache lookup end to JDBC start lacks clear spans | An unexplained segment remains |
| Time remains in HTTP after `orders.list` | Work at the service boundary is not fully measured |

Gathering further evidence, suppose the team verifies:

1. The matching query sample shows long server time and a plan scanning excessive data for a filter/sort query.
2. Pool metrics in the same window show pending waits; a controlled acquisition measurement confirms the request waited for a connection before the query.
3. Profiling or narrower measurement boundaries show part of the post-query time is mapping and the end of the request is response rendering.

The conclusion then has multiple parts: slow queries held connections longer and pressured the pool; post-query result processing added extra cost. Avoid declaring the entire 1,200 ms as "SQL execution."

Suppose a query/fetch-plan fix is tested by database and app teams, and the new sample request numbers are:

| Timing | Before | After |
| --- | --- | --- |
| Sample HTTP request | 1,200 ms | 570 ms |
| Target JDBC call | 600 ms | 120 ms |
| Measured acquire wait in test case | 180 ms | 30 ms |

The sample HTTP drop is 630 ms, consistent with a 480 ms reduction in JDBC plus 150 ms in acquire wait in the measured scenario. That is one test-case result, not a fleet-wide p95 drop. Verify representative traffic and distributions before generalizing.

## 15. Validate Changes with Both Correctness and Performance

A faster query returning wrong data is not an acceptable result. For every change, verify:

| Area | What to compare |
| --- | --- |
| Business results | Returned rows, filter conditions, tenant isolation, and error handling |
| Pagination | Stable ordering, page size, and boundary behavior |
| Transactions | Consistency, locking, write timing, and rollbacks |
| Request performance | p50/p95/p99, errors/timeouts, and throughput via appropriate sources |
| Database | Query time, queries per request, load, and waits |
| Application | Pool wait, CPU, memory, GC, and response size |
| Observability | Traces still link properly; investigative metadata and queries remain usable |

Compare under the same traffic mix and data conditions. Warm caches, smaller datasets, or lower concurrency can make queries faster even with unchanged code.

If rolling out to a subset of instances, verify test and control groups receive comparable request mixes. Record deployment and active times to avoid mixing pre/post requests in one analysis.

Once metrics and tests pass, continue watching across peak load windows. Maintain a rollback plan suited to the change type; a schema/index change has a different lifecycle and cost than a mapping code fix.

## 16. Write Investigation Reports Others Can Verify

A concise record should contain:

```text
Symptom:
  Endpoint, service/env/version, timeframe, latency/errors/traffic

Evidence:
  Slow trace and baseline trace
  SQL span/normalized query and database instance
  Relevant pool, DBM, or runtime data

Conclusion:
  What is confirmed
  What remains hypothesis and what data is missing

Change:
  Which query/fetch plan/pool/code changed and why

Verification:
  Correctness, performance, volume, and rollout scope
```

Distinguish three statement levels:

- Observation: "This trace's JDBC call lasted 600 ms."
- Hypothesis: "It may be waiting on locks or scanning too much data."
- Confirmation: "The matching query sample for that execution shows a specific wait/plan consistent with the measured impact."

If server-side data is unavailable, accurately state that you isolated the database call from the application side. Do not promote a plausible hypothesis into a certainty just to close an investigation early.

## 17. Mistakes to Avoid

| Mistake | Correction |
| --- | --- |
| Picking the slowest trace and generalizing to all requests | Use multiple samples and scope-wide metrics |
| Summing parent and child durations | Read timeline, nesting, and overlaps |
| Equating JDBC duration with database CPU | Combine server data and check integration boundaries |
| Labeling any span-free gap as CPU | Use profiling, stacks, or targeted measurement |
| Assuming short queries mean database is unrelated | Check query counts, pool wait, and transactions |
| Dismissing many small SQL calls as negligible | Compute sequential group impact and N+1 shape |
| Enlarging pool immediately on seeing pending | Find why connections are held and check DB capacity |
| Assuming an index scan means no problem | Inspect rows, joins, sorts, waits, and workload |
| Running `EXPLAIN ANALYZE` as metadata-only | Remember it executes the statement and carries cost |
| Enabling raw SQL parameters to simplify every lookup | Use normalized queries and safe data first |
| Assuming faster SQL guarantees equally faster HTTP | Measure the full request and remaining parts |
| Treating one faster sample request as p95 improvement | Verify distributions across representative traffic |

## 18. Lab Exercise

Use a test Spring Boot service with an HTTP endpoint, ORM/JDBC, and a suitably observed database. Generate synthetic data; do not reproduce using uncontrolled production load.

Perform the following:

1. Pick an endpoint and document symptoms and baseline.
2. Capture one normal trace and one slow trace with full context.
3. Sketch the timeline of major spans, marking nested, parallel, and unexplained segments.
4. Identify a single long query or repeated query group; record normalized SQL and call count.
5. Cross-check pool metrics to see if wait occurred before JDBC.
6. If DBM is available, link query samples and inspect database evidence; if unavailable, state the limitation explicitly.
7. Check post-query work: mapping, lazy loading, and response rendering.
8. Select one supported hypothesis, make a change in test scope, and remeasure.
9. Verify data correctness alongside performance, not only SQL span duration.
10. Write a report stating what was confirmed, what is missing, and the rationale for next steps.

The lab succeeds when you can go from "HTTP is slow" to a segment-by-segment timeline explanation, knowing what was measured on the application side, what evidence comes from the database side, and verifying the change's impact on real requests.