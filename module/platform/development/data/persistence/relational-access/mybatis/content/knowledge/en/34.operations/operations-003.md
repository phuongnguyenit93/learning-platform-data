# Tracking Slow Queries, Errors, and Wait Times

A "database slow" alert does not tell whether a task is waiting for a connection, waiting on a lock, waiting for data over the network, or spending time mapping in Java. If SQL is only logged at DEBUG, the operations team often gets many log lines without a clear enough picture to decide the next step.

This lesson belongs to the **Operations** chapter of the **MYBATIS** module. The goal is to build observability for slow queries, data-access errors, and wait times, connecting them to the entire Java/Spring Boot request. Areas requiring attention include Mappers, `SqlSession`, dynamic SQL, TypeHandlers, transactions, cursors, and batches because they change when work actually happens.

## 1. Tracking Three Signal Groups Together

| Group | Core Question | Example Signals |
| --- | --- | --- |
| Slow | How long did the operation take and where is it slow? | Latency distributions, traces, queries exceeding thresholds |
| Errors | Why did the operation fail? | Error rate, SQLState, vendor code, failure phase |
| Waits | Which resource is holding back progress? | Pool pending, borrow wait, lock wait, I/O wait |

The three groups are related but do not replace one another. A query without errors may be waiting on a lock for a long time. A connection acquisition timeout may never send any SQL to the database. A mapping error can occur after the database has already returned results successfully.

Effective operations require identifying user impact first, then narrowing down to the specific mechanism.

## 2. Clearly Defining "Query Time"

A simplified execution path:

```text
Request
  -> wait for connection
  -> build/prepare SQL and bind parameters
  -> execute via JDBC
  -> fetch and map results
  -> build DTO/serialize
  -> complete response
```

In practice, SQL generation may happen before acquiring a connection; fetch and server processing may interleave; nested selects may run during mapping. The diagram highlights observation points rather than enforcing an absolute order for every implementation.

The intervals should be named distinctly:

- `request duration`: the chosen boundary for the entire request.
- `mapper/executor duration`: calls intercepted at the MyBatis layer.
- `connection acquisition duration`: time spent acquiring a connection.
- `JDBC execute duration`: the JDBC execution call window per measurement point.
- `result handling duration`: reading and mapping the result set.
- `transaction duration`: transaction scope according to the framework.
- `commit/flush duration`: work in the corresponding phase.

Do not label a timer that encompasses both pool wait and mapping as "database server execution time." Accurate metric names prevent readers from over-inferring from a single number.

## 3. Understanding Nested Intervals

An illustrative trace has:

| Interval | Hypothetical Duration |
| --- | ---: |
| Total request | 460 ms |
| Data-access span | 350 ms |
| Connection wait inside span | 120 ms |
| Initial execution | 70 ms |
| Subsequent fetch and mapping | 145 ms |
| Other work inside span | 15 ms |

The sub-segments in the example are assumed disjoint for ease of explanation. They are already included within the 350 ms. Do not add them all again onto 460 ms.

The 110 ms difference outside the span is not automatically serialization. Inspect other spans and unmeasured intervals.

If a MyBatis timer includes result handling, those two timers overlap. With parallel tasks, the sum of span durations can even exceed the request duration. You must read the trace tree and the execution path governing completion, rather than summing every timing line.

In the JVM, use a monotonic clock such as `System.nanoTime()` for intervals. Timestamps are for time-based lookup and correlation; do not take clocks from two uncontrolled machines to measure a very short interval.

## 4. Aggregated Metrics for Trends

A starting set of metrics may include:

| Conceptual Metric | Reasonable Grouping |
| --- | --- |
| Data-access operation count | Operation type, datasource, outcome |
| Operation duration histogram | Controlled statement ID, datasource, success/failure |
| Error rate | Error category, SQLState class if available |
| Connection acquisition time | Pool/datasource |
| Active, idle, pending connections | Pool/datasource |
| Connection acquisition timeouts | Pool/datasource |
| Transaction/commit/flush duration | Relevant use case or pool |

These are conceptual names. Concrete metric names depend on the observability library, pool, and project configuration; inspect the actual emitted metrics instead of assuming all systems share the same names.

Use appropriate histograms/distributions to view p50, p95, or p99. Tracking only averages easily misses a subset of slow requests. Sample counts, throughput, and error rates are also needed to interpret percentiles meaningfully.

### Controlling Cardinality

Statement IDs typically form a stable set of names from mappers. Trace IDs, user IDs, order IDs, and SQL containing literals can have unbounded values.

Do not use such high-variance values as metric labels. Keep them in traces or controlled logs. For dynamic SQL, you can use designed shape classifications, but do not use the entire customized SQL string as a label.

A stable metric is more useful than a metric system whose time-series count grows until it becomes hard to operate.

## 5. Traces to Explain a Specific Slow Occurrence

A trace should connect:

```text
HTTP/task
  -> service/use case
  -> mapper or MyBatis operation
  -> connection acquisition / JDBC where observed
  -> fetch, mapping, or related work if measured
```

Useful fields:

- Correlation/trace ID.
- Statement ID and SQL type.
- Datasource or database role.
- Success, error, or timeout status.
- Row/element counts when reliable measurements exist.
- Batch, cursor, or cache context when needed for interpretation.

There is no need to embed all parameters in a span. Input shapes such as "status filter present," "ID count in collection," or "page size" may suffice to explain why SQL changed structure.

If the tracing mechanism does not sample every request, aggregated metrics still need to reflect the corresponding workload. You can retain extra error or slow traces per policy, while keeping in mind that sampling prevents trace counts from representing total request volume.

Do not arbitrarily inject trace IDs into every SQL string as a default solution. Changing SQL text can impact statement reuse, query fingerprinting, and how database tools group statistics. Prefer correlation mechanisms appropriately supported by the system/driver.

## 6. Recording Structured Slow Events

An illustrative event:

```json
{
  "event": "database.operation.slow",
  "traceId": "trace-example",
  "statementId": "com.example.order.OrderMapper.findPage",
  "datasource": "primary",
  "operation": "SELECT",
  "measurement": "mapper-call",
  "durationMs": 350,
  "thresholdMs": 200,
  "success": true,
  "inputShape": {
    "pageSize": 50,
    "statusFilterPresent": true
  }
}
```

The numbers are illustrative only, not general recommended thresholds. The `measurement` field clarifies which interval the 350 ms represents.

If sub-durations have not been measured, do not populate estimated numbers into fields like `databaseTimeMs` or `mappingTimeMs`. An event that is honest about measurement limits is better than a seemingly complete report that attributes the wrong cause.

Slow events should link to traces or diagnostic details without necessarily containing full SQL and parameters. Data-logging policies must also apply to exception messages because drivers can include values or SQL in them.

Do not log every result row to infer data volume. This adds significant overhead and is usually unnecessary for detecting slow queries.

## 7. Choosing Thresholds by Use Case and Latency Budget

A 200 ms query may be too slow for an endpoint requiring very fast responses, yet normal for a background reporting job. Classify workloads rather than setting a single threshold for all statements.

How to determine thresholds:

1. Start from the use case's latency and error-rate targets.
2. Determine the portion of the budget allocated to data access and other dependencies.
3. Observe baselines and distributions by input size.
4. Set detection thresholds early enough to remain actionable.
5. Adjust when data/workloads change, not merely to silence alerts.

For example, an API with a 500 ms total budget cannot allocate 490 ms to each of three synchronous queries and still expect to meet its target consistently. However, do not sum the p95 of individual queries to derive the API p95: percentiles can come from different requests.

Alerts should be tied to impact, duration, and sufficient traffic volume for evaluation. A single slow sample might warrant keeping a trace; a rising p95 trend alongside pending/timeouts is a different operational signal.

Avoid alerting on every individual slow log, which floods notifications when the system is overloaded. You can aggregate by statement/use case over an appropriate time window.

## 8. Classifying Errors to See the Real Problem

An error may be wrapped through MyBatis and Spring. Read the cause, JDBC next exceptions, and batch information when relevant.

| Error Group | Possible Symptoms | Investigation Direction |
| --- | --- | --- |
| Connection acquisition | Pool timeout, connection creation failure | Pending, active, network, authentication, server |
| Binding/dynamic SQL | Missing parameter/property, expression error | Mapper signature, `@Param`, dynamic branches |
| SQL/schema | Syntax, missing table/column, access permissions | Final SQL, migrations, role/schema |
| Data constraints | Unique, foreign key, NOT NULL violations | Specific error code and constraint |
| Transaction contention | Deadlock, rollback, lock wait | Transactions, lock ordering, workload |
| Mapping/TypeHandler | Unable to convert value, setter/constructor error | ResultMap, data types, and values |
| Commit/batch | Error during flush/commit | Batch groups, update counts, transaction outcome |

If an `SQLException` is present, extract `SQLState`, vendor error code, and appropriately sanitized details. `SQLState` may be null or insufficiently granular; do not force every error into one group based solely on the outermost wrapper name.

Tracking error rates by group helps distinguish infrastructure incidents from business data errors. A unique violation already handled by the application per contract may not carry the same severity as widespread connection drops, even though both are JDBC exceptions.

Do not turn all constraint errors into the same "already exists" message. The specific constraint determines the real meaning.

## 9. Distinguishing Wait Times

### 9.1. Waiting for a Connection

The task has not been granted a connection. If it times out here, that operation's SQL may never have reached the database.

Cross-check pool active/pending, connection hold time, and server state. Increasing the pool is appropriate only when there is evidence the database has spare capacity and the total connection budget allows it.

### 9.2. Waiting on a Lock

The task has a connection but is blocked by another transaction. Database CPU may be low while latency is very high.

Identify the blocked task, the lock holder, transaction age, and related SQL. Checking CPU utilization alone will miss this class of incident.

### 9.3. Waiting on I/O or Network

The query may have to read a large amount of data or wait to transfer results. Cross-check the execution plan, buffers/I/O, result volume, and relevant network/driver metrics.

The time inside `executeQuery()` does not always cover the entire fetch. A driver that returns initial results quickly and then reads in chunks can place most latency in ResultSet iteration.

### 9.4. Waiting Because the Application Holds Resources

A transaction that acquires a connection and then calls an external service, waits on a Java lock, or processes rows slowly holds the connection without necessarily running SQL continuously.

Compare the full transaction trace against database activity. Shorten the resource-holding scope or adjust the design per business requirements, rather than changing only the query timeout.

## 10. Placing Proper Observation Points for Cursors, Lazy Loading, and Batches

### Cursor

The timer on a method returning a cursor typically does not include the full row-reading duration. Also track time to first row, consumption duration, rows read, and close time.

If the application processes each row with slow operations outside the database, loop time cannot be attributed entirely to mapping. Maintain a clear observation boundary between fetching rows and processing rows.

### Lazy Loading

Getters or serializers may trigger SQL after the service returns. Request traces need to be long enough to capture that portion, and should provide a way to spot repeated queries across relations.

A lazy query succeeding outside the initial scope does not prove it ran in the same transaction. Observing load timing also helps verify data consistency, not just performance.

### Batch

`update` calls may only queue data into the batch. Track flushes and commits, number of batch groups, and which phase errors occur in.

Do not report full business success just because all mapper calls before flush returned normally. Likewise, a commit error may leave an undetermined outcome from the client's perspective in certain connection failures; proper reconciliation/idempotency procedures are needed when retrying.

## 11. Timeouts Are Signals That Require Explanation

| Timeout | What It Usually Limits |
| --- | --- |
| Borrow/connection acquisition | Waiting to borrow a connection from the pool |
| Statement/query | JDBC execution as supported by the driver |
| Transaction | Transaction scope per the framework |
| Socket/network | I/O wait per driver and configuration |
| Request deadline | Entire request at the application/infrastructure layer |

Similar names do not mean identical semantics. Drivers and frameworks can differ in query cancellation, rollback, and when resources are released.

A request hitting its deadline does not automatically guarantee the SQL server has stopped. Check cancellation propagation, queries still running after timeout, and the state of connections returned to the pool.

Do not retry every timeout immediately. If the cause is overload, retries can worsen queues; if a write operation took effect without the client receiving the result, retrying can duplicate side effects. Retry policies must account for error type, transactions, idempotency, and remaining time budget.

## 12. An Initial Investigation Matrix

| Combined Observation | Next Step |
| --- | --- |
| Slow request, high pool wait, spare server capacity | Inspect pool limits and hold times; test controlled adjustments |
| Slow request, high pool pending, busy server | Find overloading queries/workloads; limit concurrency |
| Low SQL CPU but high lock wait | Identify the blocker and long-held transactions |
| Short execute, long result handling | Inspect row/column volume, fetch, TypeHandlers, and Java CPU |
| Many queries with same ID scaling with page size | Check for N+1 and consolidated queries |
| Fast service, slow HTTP, SQL appears during serialization | Check lazy relations and DTOs |
| Fast mapper writes, slow flush/commit | Check batching, transaction logs, locks, and storage |
| Schema errors spike right after deploy | Compare migrations, SQL, and environment configuration |

The table is for forming hypotheses, not automatically choosing remediations. Every conclusion requires evidence from the same incident window.

## 13. Dashboards and Alerts Should Serve Action

A starting dashboard can display together:

- Traffic, latency, and error rates by use case.
- Statements contributing heavily to latency or execution count.
- Pool active/idle/pending, borrow wait, and timeouts.
- Long transactions, commits/flushes, and queries waiting on the server.
- Database CPU/I/O/lock health.
- Deploy markers, migrations, or significant configuration changes.

"Statements with many slow events" and "statements with large total time contribution" are two different views. A very slow but rare query and a moderately slow query running millions of times carry different priorities based on impact.

Alerts need an owner, context, and investigation guidance. A notification saying only "DB > 200 ms" without a time window, datasource, impact, or dashboard link is hard to act on.

Use an observation window wide enough to distinguish brief spikes from sustained incidents; combine rates with minimum sample counts when needed. Avoid tuning thresholds just to stop alerts without understanding the root cause.

## 14. Testing the Observability Mechanism Itself

Observability must be tested before relying on it during an incident:

1. Run a representative query with controlled slowness in a test environment.
2. Confirm metrics, traces, and slow events use the exact boundaries described.
3. Trigger binding errors, JDBC errors, and pool timeouts appropriately to verify classification.
4. Check trace IDs across synchronous calls and asynchronous tasks.
5. Verify no out-of-policy data is logged and no unbounded metric labels are created.
6. Measure overhead with expected observability levels toggled on and off.
7. Verify cursors/batches are not reported successful before required work completes.

In instrumentation code, emitting metrics/logs must not mask the original exception or alter transactions. If the collector fails, the system needs an appropriate separate handling path rather than throwing an observability error in place of the original database error.

## 15. Short Response Workflow

1. Confirm impact: use case, traffic, latency, and error rate.
2. Identify where time is waiting: pool, server, network/fetch, or application.
3. Pick representative traces and statements; read causes and JDBC codes if present.
4. Correlate against recent changes around onset and actual workload.
5. Choose an evidence-backed action: shed load, fix SQL, shorten transactions, or adjust resources within budget.
6. Monitor both recovery and side effects, then confirm with the same baseline measurements.
7. Record findings and add needed tests/observability for next time.

Good monitoring does not stop at catching a query exceeding a threshold. It must explain where work is waiting, by what mechanism it failed, and how it affects the request. With MyBatis, keeping clear boundaries across mapper, JDBC, mapping, and transactions is the foundation for measurements that lead to the right action.