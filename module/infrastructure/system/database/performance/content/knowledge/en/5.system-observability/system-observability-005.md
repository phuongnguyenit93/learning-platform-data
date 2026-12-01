# Measuring Query Duration with Application Metrics and Distributed Tracing

To optimize a database query, you first need to know how long it takes in real workloads, how frequently it runs, which execution path triggers it, and which segment of time slows the request down. A duration number in an SQL log can be useful, yet it is often insufficient to explain end-to-end user experience. An application may wait on a connection pool, issue multiple sequential statements, read a large result set, or process data after the database has finished.

In the **System Observability** chapter of the **DATABASE_PERFORMANCE** module, this lesson explains how to measure query duration from the application side using metrics and distributed tracing. This module teaches an optimization methodology grounded in workload measurement, execution plans, statistics, and data access mechanisms; thus, measurements must reflect the workload, correlate back to queries, and be reliable enough for before/after comparisons. You will learn how to select metrics, place spans, propagate trace context, attach metadata safely, analyze percentiles, and combine application telemetry with database server data.

## 1. Two Complementary Tools: Metrics and Traces

Metrics and traces answer two different types of questions.

**Metrics** tell you how the system is performing over a time interval. For example:

- How many database calls occur per minute?
- What are the p50, p95, and p99 query durations?
- Are error and timeout rates increasing?
- How many connections in the pool are active, idle, or waiting?
- How much total time does a group of operations consume?

Metrics are suited for tracking trends, comparing across time, building dashboards, and alerting. Because they are aggregated across many calls, they do not preserve full details of individual requests.

**Distributed tracing** describes the journey of a single request across multiple components. A trace may contain spans for the gateway, application service, repository, database driver, and external services. Each span carries start time, duration, parent/child relationships, attributes, and events. Traces help answer:

- Which components did a specific request pass through?
- Which span consumed the majority of the time?
- Which queries were executed and how many times within the request?
- Did database calls run sequentially or in parallel?
- In which stage did errors or waits occur?

Both tools should be used together. Metrics detect that p99 for reading orders increased over a time window; traces let you pick representative requests to locate the slow span. Traces can also be linked back from metric data points if your observability backend supports exemplars or an equivalent mechanism.

Do not use a handful of sampled traces as a substitute for full workload statistics. Metrics are normally collected continuously and aggregated periodically; tracing is often sampled to control storage and processing costs.

## 2. Precisely Defining the Time Interval Being Measured

Before creating a metric or span, define the operation being measured. "Query duration" can refer to several distinct intervals:

| Interval Name | Start Boundary | End Boundary | Meaning |
|---|---|---|---|
| Connection acquisition wait | Connection pool request starts | Connection acquired or failed | Time the application waited for a connection |
| Statement invocation | Driver call starts | Initial result received | Includes driver/network round-trip and initial processing |
| Result consumption | Iterating `ResultSet` starts | Finished reading or stopped | Includes additional fetches and row processing in the app |
| App-level DB operation | Repository/DAO method starts | Full operation completes | May encompass acquisition, statement, and result reading |
| Transaction | Transaction begins | Commit or rollback | Includes statements and work performed inside the transaction |
| End-to-end request | Request received | Response completed per chosen milestone | Latency observed by the application |

A span named **SELECT orders** does not automatically represent database server CPU time. A span created by the application around a JDBC call typically measures elapsed wall-clock time from the application's perspective, including sending the request, waiting for the response, transferring data, and driver buffering behavior. To know server execution time, cross-check DBMS logs, query statistics, sessions, or wait events.

Name metrics and spans to match their exact measurement scope. If you measure connection acquisition and `ResultSet` iteration together, label it as the application-level DB operation duration. If you only measure the `execute` call, avoid naming it in a way that misleads readers into thinking it represents the entire query or server CPU time.

## 3. Selecting Metrics for Database Operations

An initial metric set can include:

| Metric | Data Type | Purpose |
|---|---|---|
| DB call count | Counter | Track operation frequency |
| DB error count | Counter | Track errors and failure rate |
| DB operation duration | Histogram | Analyze duration distributions and percentiles |
| Connection pool wait time | Histogram | Detect pool exhaustion or connections held too long |
| Rows read/returned | Appropriate histogram or counter | Identify queries fetching excessive data |
| Transaction duration | Histogram | Spot prolonged transactions |
| Active/idle/waiting connections | Gauge or observable gauge | Monitor pool health |
| Timeouts or retries | Counter | Identify deadline failures and retry behavior |

You do not need to create every metric upfront. Choose metrics that answer critical operational questions and lead to concrete action. A duration histogram paired with call count and error-status counters is usually a useful starting point.

### 3.1. Histograms and Percentiles

Query durations typically follow a skewed distribution: many fast calls and a small tail of very slow ones. Averages mask this tail. Histograms record how many observations fall into value buckets, allowing the monitoring system to compute or approximate p50, p95, and p99.

For example, if most operations finish in 15 ms while a few requests wait 1.5 seconds on locks, p95 or p99 exposes the issue far better than the mean. Choose bucket boundaries aligned with your objectives and actual latency profile; if buckets are too wide, percentiles in the region of interest become inaccurate. If you create too many buckets, storage and processing costs grow.

In Prometheus, histograms are typically represented as cumulative buckets and percentiles can be calculated using appropriate query functions. In systems supporting native or exponential histograms, storage and querying differ. Leverage your observability backend's native capabilities rather than assuming every system computes percentiles the same way.

Never average per-instance p95 values to represent a system-wide p95. Percentiles are not additive like sums or averages. Aggregate histograms or distribution data using the method supported by your backend.

### 3.2. Choosing Low-Cardinality Labels

Each label or attribute used to slice a metric can spawn an additional time series. Putting continuously changing values into labels causes series counts to explode, consuming memory and slowing monitoring queries.

Generally appropriate labels:

- Stable operation names such as **orders.find_by_id** or **orders.list**.
- Statement categories such as **SELECT**, **INSERT**, **UPDATE**, **DELETE**.
- Controlled pool or datasource names.
- Service name and database role.
- Bounded outcome values such as **success**, **error**, **timeout**.

Avoid high-cardinality values or sensitive data:

- Raw SQL containing literals or parameters.
- User IDs, tenant IDs, order IDs, or session IDs.
- Trace IDs, request IDs, and span IDs.
- Dynamically generated table names or statements with unbounded variants.
- Error messages containing input data.

If per-query breakdown is needed, normalize SQL into a stable query fingerprint or operation name. Fingerprinting must preserve meaningful distinctions between operation groups while stripping literals and sensitive data. Add attributes only when there is a clear analytical purpose.

## 4. Application-Layer Instrumentation

Instrumentation means placing measurement hooks in application code or using automatic agents/libraries to collect telemetry. Two common approaches exist:

**Automatic instrumentation** uses a Java agent or integrated library to trace HTTP servers, JDBC, connection pools, and standard components. Its advantage is rapid collection with minimal code changes. However, span names, attributes, and measurement boundaries depend on the agent, version, and configuration. Inspect actual generated spans before building dashboards.

**Manual instrumentation** places metrics or spans at business boundaries that an agent cannot understand—such as a repository operation spanning multiple statements or an important transaction. This provides richer context, though you must avoid creating spans that duplicate automatic instrumentation.

A practical design combines automatic instrumentation for technical layers and manual instrumentation for meaningful business operations. Before adding a manual span around JDBC, check whether the agent already emits a span for JDBC calls. If both measure the same activity, dashboards can double-count or display two nearly identical intervals.

## 5. Measuring Duration with a Monotonic Clock in Java

To measure duration within a Java process, use **System.nanoTime()** instead of subtracting two wall-clock timestamps from **System.currentTimeMillis()**. A monotonic clock is suited for elapsed intervals because it is unaffected by system clock adjustments. Only subtract `nanoTime` readings within the same process; never compare `nanoTime` values across different machines.

A simple example measuring an entire repository operation:

~~~java
long started = System.nanoTime();
boolean success = false;

try {
    List<Order> orders = orderRepository.findRecentOrders(tenantId);
    success = true;
    return orders;
} finally {
    long elapsedNanos = System.nanoTime() - started;

    double elapsedMillis = elapsedNanos / 1_000_000.0;
    databaseOperationDuration.record(
        elapsedMillis,
        Attributes.of(
            AttributeKey.stringKey("db.operation.name"), "orders.find_recent",
            AttributeKey.stringKey("outcome"), success ? "success" : "error"
        )
    );
}
~~~

This example illustrates measurement placement, not complete OpenTelemetry initialization. **databaseOperationDuration** is a `Histogram` created beforehand via the Meter API. **Attributes** must use a stable, low-cardinality value set. If you need to distinguish timeouts from other errors, use a finite set of outcomes and never put exception messages into labels.

The interval above covers the entire repository call. If the repository acquires a connection, executes SQL, reads a `ResultSet`, and maps objects, all of that is included in the duration. This is useful for tracking application-perceived latency, though child spans or sub-metrics are needed to break down individual stages.

### 5.1. Example Creating a Histogram with the OpenTelemetry Metrics API

~~~java
Meter meter = openTelemetry.getMeter("com.example.database");

DoubleHistogram databaseOperationDuration =
    meter.histogramBuilder("app.db.operation.duration")
        .setDescription("Database operation duration measured at the application")
        .setUnit("ms")
        .build();
~~~

Metric names and units must stay consistent across the system. If your organization has naming standards or semantic conventions, follow them. Do not create multiple metrics that differ only in name while measuring the exact same interval.

Metrics can be recorded in a **finally** block so both successful and failed calls are counted. On error, record the appropriate outcome and rethrow the exception so existing control flow remains intact. Never swallow exceptions just to record a metric.

## 6. Creating Spans for Database Calls

In OpenTelemetry, a trace consists of interrelated spans. A span should represent an operation with clear boundaries, such as a repository call or a DB client call. A span can have:

- A stable descriptive operation name.
- An appropriate span kind, typically **CLIENT** for calls from an application to a database.
- Start and end timestamps.
- Attributes describing the DBMS, operation type, and role.
- Events marking significant milestones.
- Success or error status.
- Parent/child relationship with the request span or business span.

Illustrative example creating a manual span around a repository operation:

~~~java
Tracer tracer = openTelemetry.getTracer("com.example.database");

Span span = tracer.spanBuilder("orders.find_recent")
    .setSpanKind(SpanKind.CLIENT)
    .startSpan();

long started = System.nanoTime();

try (Scope scope = span.makeCurrent()) {
    span.setAttribute("db.system.name", "postgresql");
    span.setAttribute("db.operation.name", "SELECT");

    List<Order> orders = orderRepository.findRecentOrders(tenantId);

    span.setAttribute("app.db.result.count", orders.size());
    span.setStatus(StatusCode.OK);
    return orders;
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();

    double elapsedMillis =
        (System.nanoTime() - started) / 1_000_000.0;

    databaseOperationDuration.record(
        elapsedMillis,
        Attributes.of(
            AttributeKey.stringKey("db.operation.name"), "orders.find_recent"
        )
    );
}
~~~

This demonstrates usage structure for the OpenTelemetry API. In production code, consider placing duration recording in a single instrumentation layer to avoid double-measuring alongside automatic metrics. If the repository method can throw checked exceptions, adjust the catch type to match the actual signature. Never put exception messages or SQL containing sensitive data into span attributes.

If automatic JDBC instrumentation is already active, manual spans should represent higher-level business operations—for example **orders.load_dashboard**—while agent-created JDBC spans represent individual DB commands. The parent/child hierarchy reveals which statements a business operation triggers and how much time each statement takes.

### 6.1. Useful Span Attributes

Attributes should help answer investigative questions. Commonly valuable attributes include:

| Category | Example | Purpose |
|---|---|---|
| DBMS | **db.system.name** | Distinguish database engine |
| Operation | **db.operation.name** | Distinguish SELECT/INSERT/UPDATE |
| Role | **db.namespace**, controlled datasource name | Identify database or logical namespace |
| Business | **app.operation** | Correlate with application functionality |
| Result | **app.db.result.count** | Understand result size |
| Error | **error.type** or status | Categorize errors by group |
| Server | **server.address**, **server.port** if permitted | Distinguish database endpoints |

OpenTelemetry Semantic Convention attribute names can evolve across library versions. Check which convention version your agent and exporter use to avoid mixing two naming schemes. For custom attributes, use a dedicated namespace such as **app.db.***.

Do not place passwords, tokens, bind parameter values, emails, user identifiers, or full SQL statements into spans. When statement tracing is required, prefer normalized query fingerprints or operation names. Collecting statement text must comply with system security and data governance policies.

## 7. Propagating Trace Context Across a Request

Distributed tracing is only useful when components link spans into the same trace. As a request moves from gateway to service, service to repository, and then to the database client, context must be propagated across boundaries.

For HTTP, W3C Trace Context defines common headers such as **traceparent** and **tracestate**. Tracing libraries typically inject context automatically into outbound requests and extract it from inbound requests. For message queues or background jobs, context must be passed in message metadata or the corresponding propagation mechanism.

Points to verify:

- Do inbound requests create or extract trace context properly?
- Do HTTP clients inject context when calling downstream services?
- Do executors or async tasks propagate context across thread boundaries?
- Do message consumers extract context from message metadata?
- Do JDBC spans appear under repository and request spans as expected?
- On retries, is each attempt clearly represented in the trace?

A common bug is creating a span on the current thread while the actual work runs in another executor without context propagation. When that happens, the new span starts an isolated root trace or loses its link to the original request. Use official framework instrumentation or context propagation utilities rather than storing trace IDs in global variables.

Trace IDs are for linking records; do not put them into metric labels because each request has a unique ID, causing cardinality to explode. You can include trace IDs and span IDs in structured logs to jump to related traces, if logging systems and data policies allow.

## 8. Designing Traces for a Data Access Flow

A simple flow can be structured as follows:

~~~text
HTTP request
└── orders.get_recent                 (business span)
    ├── authorization.check           (application span)
    ├── orders.find_recent             (repository span)
    │   ├── connection.acquire         (span or event if needed)
    │   └── SELECT orders              (DB client span)
    └── response.serialize             (application span)
~~~

You do not need a span for every function. If a function takes a few microseconds and does not explain behavior, an extra span just clutters the trace. Prioritize I/O boundaries, service calls, transactions, and operations with meaningful duration.

If a request calls the database multiple times, traces show whether those spans run sequentially or in parallel. Many short sequential DB spans can indicate N+1 queries or excessive round trips. A single long DB span should be cross-checked against execution plans, wait events, and server metrics. A long repository span containing a short JDBC span suggests time was spent in application processing, pool waiting, or other work inside the repository.

Do not compute stage durations by subtracting two timestamps taken from different machines if their clocks are unsynchronized. Use the duration recorded directly inside the span by the process that created it. For nested spans, examine parent/child relationships and exclusive vs. inclusive times in your tracing UI.

## 9. Trace Sampling and Keeping Observability Costs Bounded

In high-traffic systems, storing every trace consumes storage, bandwidth, and processing capacity. Sampling decides which traces are retained.

**Head sampling** decides at the start of a trace, typically based on probability or attributes known upfront. It controls costs well, though it may drop requests that become slow or fail near the end.

**Tail sampling** decides after observing the full trace, allowing you to prioritize error traces, traces exceeding latency thresholds, or traces with important attributes. This is valuable for latency investigations, though it requires infrastructure to buffer and evaluate traces before deciding.

Whichever strategy you choose:

- Keep a representative baseline fraction of traces to understand normal behavior.
- Consider retaining error traces and latency-threshold breaches if policy allows.
- Keep sampling consistent across services to prevent broken traces.
- Monitor dropped trace counts, retained trace counts, and exporter capacity.
- Never use sampled traces to compute total call counts or exact p99 without proper statistical adjustment.

Metrics should continue capturing the entire workload per collection settings even when tracing retains only a subset of requests. When you need example traces from a histogram, some systems support exemplars that link a metric observation to a trace ID. This provides a clean bridge from aggregated metrics to specific requests without adding trace IDs to metric labels.

## 10. Combining Metrics, Traces, and Database Server Telemetry

Application-side metrics and traces show where users wait and how long DB client operations take. They do not always explain how the server spent CPU, waited on locks, or read data during that window.

Combine them with database-side sources:

- Statistics by query fingerprint or statement group.
- Elapsed and CPU time if provided by the DBMS.
- Wait events, lock waits, and session states.
- Rows read, pages accessed, buffer hits/reads, and I/O.
- Execution plans with estimated and actual metrics.
- Associated timestamps, transactions, or sessions.

To correlate them, use query fingerprints, operation names, trace IDs passed via session metadata if supported by the DBMS, connection/session IDs, and time windows. Not every DBMS can link an application span directly to a server statement in the same way. Without a direct correlation ID, match by query group, session, and timestamp while noting uncertainty margins.

Illustrative scenarios:

| Application Symptom | Server-Side Evidence | Investigation Direction |
|---|---|---|
| Long DB span, high CPU | High CPU time, many rows processed | Execution plan, filter predicates, joins, data read |
| Long DB span, low CPU | Heavy lock waits or I/O waits | Lock-holding transactions, working set, I/O |
| Short DB span, long repository span | Server finishes quickly | Pool wait, mapping, loops, application work |
| Many short DB spans in one request | Repeated calls with same fingerprint | N+1, round trips, query batching |
| p99 rises while p50 stays flat | One session or parameter group waits heavily | Slice traces, representative parameters, contention |
| Call count spikes abnormally | Query count stats increase | New code path, retries, loops, or cache misses |

## 11. From Metrics to Dashboards and Alerts

Dashboards should help operators quickly answer three questions: which workload is slow, in which stage did latency increase, and whether the shift impacts users.

A foundational dashboard can include:

1. Request rate, error rate, and p50/p95/p99 for critical endpoints.
2. DB call counts by operation name and statement type.
3. DB client duration histograms by operation.
4. Connection pool wait time and active/idle/pending connection counts.
5. Rows returned or result size by operation group.
6. Timeout, retry, and DB error rates.
7. Server metrics such as CPU, I/O, lock waits, and active sessions.

Alerts should be grounded in service objectives and user impact rather than arbitrary static values. For example, trigger when a critical read operation's p95 breaches a threshold over multiple consecutive windows alongside rising request error or timeout rates. Choose evaluation windows long enough to avoid noise from brief jitter, yet short enough to detect incidents before severe user impact.

For low-traffic operations, percentiles can be unstable due to small sample sizes. Pair observation counts with latency, or use appropriate duration thresholds and error alerts. Never create a p99 alert on an operation occurring only a few times per hour and treat it as reliable statistics.

## 12. Example: Instrumenting an Order Lookup Operation

Suppose endpoint **GET /orders/recent** calls a repository to fetch the latest orders for a tenant. The goal is to track DB operation latency, rows returned, error rate, and request execution path.

A sensible design:

- HTTP server instrumentation creates the request span.
- Business span **orders.get_recent** captures endpoint logic.
- Repository span **orders.find_recent** wraps the data access operation.
- Automatic JDBC instrumentation emits DB client spans for actual statements.
- Histograms record repository and DB client durations keyed by stable operation names.
- Counters record call counts and error counts.
- Connection pool metrics track active, idle, and pending connections.
- Structured logs include trace ID/span ID to correlate application events with traces.

Traces may reveal the repository executes three sequential `SELECT` queries. Even if each statement takes only 5 ms, calling them dozens of times per request adds up noticeably. Once identified as an N+1 pattern, the team can test batching the queries. Before and after the change, compare call counts, repository p95, DB client p95, rows returned, server CPU/I/O, and result correctness.

If traces show a 600 ms DB client span, locate the statement's fingerprint and cross-check server statistics. If the server reports a 550 ms lock wait, investigate transaction contention. If the server reports brief execution time while the DB client span remains long, inspect network, driver, fetching, and application result consumption. If the repository span is much longer than its child DB spans, examine other processing or waits inside the repository.

Do not declare a change successful simply because one sample trace looks faster. Use metrics to compare the entire workload under identical conditions, inspect percentiles and error rates, and then use traces to explain representative cases.

## 13. Instrumentation Rollout Workflow

When adding observability to a live system, roll out in this sequence:

1. **Select critical operations:** prioritize endpoints and queries with major user impact or high resource consumption.
2. **Define scope:** establish metric and span start/end boundaries; document whether pool waits, fetching, and mapping are included.
3. **Check existing instrumentation:** see what agents, drivers, and frameworks already emit to avoid double-counting.
4. **Pick few but useful metrics:** duration histograms, call/error counters, and pool metrics are standard starting points.
5. **Use stable names and attributes:** rely on operation names or query fingerprints; bound cardinality.
6. **Enable context propagation:** verify traces connect across HTTP, executors, message queues, and JDBC.
7. **Verify live telemetry:** inspect representative traces to confirm parent/child hierarchy, attributes, error statuses, and durations.
8. **Configure sampling and retention:** choose policies suited to traffic and investigation needs.
9. **Build dashboards and alerts:** monitor latency percentiles, errors, call rates, and pool health.
10. **Correlate with server data:** link query fingerprints or sessions to understand CPU, waits, I/O, and plans.
11. **Measure instrumentation overhead:** monitor application CPU, bandwidth, exporter queues, storage, and added latency.
12. **Document conventions:** specify metrics, units, measurement boundaries, attributes, and sampling rules so teams apply them consistently.

Instrumentation itself has a cost. Creating excessive spans, attaching huge attributes, or exporting telemetry synchronously on the request path can increase CPU, memory, and latency. Use batched exporters/processors, bound queues, handle exporter failures gracefully, and never let telemetry shipping disrupt core application functionality.

## 14. Telemetry Quality Assessment Checklist

- [ ] Every metric and span name accurately describes the measured time interval.
- [ ] Units and measurement boundaries are consistent across instances.
- [ ] Durations are measured with a monotonic clock within the same process.
- [ ] Histograms use buckets or resolution suited to operational thresholds.
- [ ] p50, p95, p99, and observation counts can be monitored together.
- [ ] Metric labels have low cardinality and exclude IDs or sensitive data.
- [ ] Trace context propagates across both synchronous and asynchronous boundaries.
- [ ] DB client spans link properly beneath request/repository spans.
- [ ] Automatic and manual instrumentation do not double-count the same operation.
- [ ] Trace sampling is not used as a substitute for full workload statistics.
- [ ] Logs can link to traces via IDs when needed and comply with data policies.
- [ ] Query fingerprints or sessions can be cross-checked against server statistics.
- [ ] Dashboards display latency, errors, call frequency, and connection pool status.
- [ ] Instrumentation overhead and exporter health are monitored.
- [ ] A before/after test confirms metrics accurately reflect real changes.

## 15. Key Principles to Remember

Metrics reveal workload trends and distributions; traces show the path of individual requests and the database operations inside them. Combining both sources with server-side query fingerprints, statistics, and wait events lets you pinpoint which operation is slow, where it slows down, and why.

Good observability begins with clear measurement definitions. Choose histograms and counters that answer operational questions, place spans at meaningful boundaries, propagate trace context end to end, control cardinality and sampling, and protect sensitive data. Once instrumentation is verified, use metrics to compare the full workload and traces to explain specific cases. Only when before-and-after measurements reflect identical scope and conditions do you have a reliable foundation for database performance tuning decisions.
