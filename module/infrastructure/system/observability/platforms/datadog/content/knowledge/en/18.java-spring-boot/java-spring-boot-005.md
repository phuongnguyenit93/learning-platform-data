# Observing JDBC, Connection Pools, Redis, and Kafka

A Spring Boot request may read Redis, acquire a JDBC connection, run queries, and then publish a Kafka event. Looking only at the handler duration tells you the request was slow, not whether it waited on the pool, database, cache, or producer send completion.

The Datadog Java tracer can generate spans for supported libraries, while integrations and application metrics add pool, database, Redis, or Kafka health. These two sources must be combined: **a client span describes an operation from the application's side; it does not automatically supply the full health of the backing system**.

This lesson builds a way to observe these four component groups and an end-to-end investigation flow. Operation names, span counts, and measured boundaries depend on the driver, client, framework, and tracer version; they must be verified on your actual combination.

## 1. Learning Objectives

After this lesson, you can:

- Separate the JDBC API, driver, data access framework, and connection pool.
- Distinguish connection acquisition time from query execution time.
- Read Redis spans alongside client and Redis server state.
- Distinguish Kafka send, broker acknowledgement, poll, processing, and offset commit.
- Explain how consumer lag differs from wait time or processing time.
- Verify context across synchronous, async, and messaging boundaries.
- Combine traces, metrics, and logs to test hypotheses.
- Keep query data, keys, and messages within permitted scope.

Prepare a Java/Spring Boot lab application with a compatible tracer and isolated dependencies. The lesson does not require connecting to production data or enabling every database/messaging add-on feature.

## 2. A Sample Workflow and Its Boundaries

```mermaid
flowchart LR
    H[HTTP handler creates order] --> R[Read Redis]
    R --> P[Acquire connection from pool]
    P --> Q[JDBC operation]
    Q --> K[Kafka producer sends event]
    K --> B[Broker]
    B --> C[Consumer receives and processes]
    C --> D[Worker downstream operation]
```

This diagram is a hypothetical logical flow. Real applications may use cache misses, transactions, batching, parallel execution, or an outbox instead of this sequence.

Record the handler's completion milestone. If the handler returns as soon as Kafka accepts an asynchronous send request, that duration does not automatically include broker acknowledgement or consumer completion.

### Three Complementary Data Layers

| Layer | Examples | Question |
| --- | --- | --- |
| Client tracing | Supported JDBC, Redis, Kafka spans | What operation did the app run, how long did it take, and were errors recorded? |
| Application/client metrics | Active/pending pool, producer buffer, consumer processing | Are resources or capacity on the application side constrained? |
| Backing-system telemetry | Database, Redis server, Kafka broker/consumer group | What state is the backend system in? |

Having a span does not guarantee the other two layers are being collected. Having server metrics also does not prove the trace for the request under investigation is linked properly.

## 3. Check Support Against Actually Running Libraries

Build an inventory:

```text
JDK, Spring Boot, and Java tracer.
Spring JDBC/JPA or data access framework.
JDBC driver and version.
Connection pool, such as HikariCP if used in practice.
Redis client, e.g., Lettuce or Jedis, plus sync/async/reactive usage.
Kafka client and Spring Kafka if present.
Executors, reactive framework, and any other Java agents/SDKs.
```

Cross-check official integrations and limitations for the exact versions. A library existing in the application does not mean the tracer instruments every invocation pattern of it.

A wrapper, specialized driver, batch API, or reactive style can have different boundaries. Create a lab scenario exercising the exact production path to observe, using synthetic data and isolated resources.

### Baseline Setup Before Testing

Confirm the tracer is loaded into the right JVM, `env`/`service`/`version` are correct, and the Java→Agent→Datadog path works.

Do not swap drivers or enlarge the pool just because a trace search query filtered on the wrong environment. Separate observability data issues from application execution issues.

## 4. JDBC: Know Which Layer Is Measured

A call path can look like:

```text
Repository or service method.
→ ORM/Spring JDBC.
→ acquire connection from pool.
→ JDBC statement or prepared statement.
→ driver sends to database.
→ receive and process results.
→ return connection per lifecycle.
```

JDBC instrumentation typically focuses on supported operations along that path. Exact boundaries must be confirmed for your driver and tracer.

A span can help show:

- Data operation type.
- Normalized resource or query pattern.
- Duration and recorded errors.
- Permitted dependency identification info.

Do not assume it contains database CPU time, execution plans, or all server wait events. Those needs require database-side telemetry or deeper observability features configured separately.

### Client-Observed Query Time Is Not Automatically Server Execution Time

It may include connection setup, network, or result-reading segments depending on integration boundaries. Slow result return can also relate to payload size or how the application consumes rows.

Do not take a single client span duration and assert the query ran on the database for that exact amount of time without matching server evidence.

## 5. Connection Pool: Acquire Wait Can Sit Outside the Query Span

A pool holds a finite set of connections for reuse. When all connections are busy, a request may wait to acquire one before any statement executes.

Example:

```text
0–600 ms: waiting to acquire connection.
600–680 ms: JDBC operation measured by span.
680–700 ms: processing and returning result.
```

If the JDBC span only wraps the 600–680 ms segment, you see an ~80 ms query inside a 700 ms handler. That 600 ms wait does not magically become handler CPU time.

### Metrics to Watch per Pool Capabilities

| Metric group | Question |
| --- | --- |
| Active/in-use | How many connections are currently in use? |
| Idle/available | Are idle connections available to hand out? |
| Pending/waiting | How many requests are waiting to acquire? |
| Max/configured limit | What is the pool limit in that process? |
| Acquire duration | How long does it take to get a connection? |
| Acquire timeout | Are waits exceeding the budget? |
| Usage/hold duration if available | How long is a connection held? |

Metric names, units, and export paths depend on the pool and pipeline. A pool having metrics inside Micrometer or a registry does not automatically mean they reach Datadog.

You must configure a supported bridge, exporter, integration, or metrics path and verify actual data. Do not assume the Java tracer automatically emits all pool metrics.

## 6. A Full Pool Does Not Prove the Pool Needs to Be Enlarged

Possible hypotheses include:

- Queries or transactions hold connections too long.
- Traffic exceeded current capacity.
- Code holds a connection while waiting on HTTP/Redis or unrelated work.
- Connections are not returned cleanly per lifecycle.
- The database can only sustain limited concurrency.
- Multiple application instances collectively open too many total connections.

Raising max pool size can reduce waiting under some conditions, yet can also increase database pressure and make every query slower.

### Look at the Total Across Instances

Suppose there are 10 instances with max pool 20 each. Configured capacity could allow up to roughly 200 connections under a simple model, excluding other callers.

If raised to 40 and scaled to 20 instances:

```text
20 × 40 = 800 potential connections.
```

This is a hypothetical configuration ceiling, not a guaranteed number of open or active connections. Still, it shows how a local change can impact the shared backing system.

Evaluate demand, concurrency, and backend capacity before choosing an action.

## 7. Read SQL and Call Counts in Context of Work

Multiple JDBC spans in one request can reflect:

- Multiple intentional queries.
- N+1 calls or loops.
- Retries.
- Batches instrumented in a specific way.
- Duplicate spans from multiple instrumentation layers.

Do not simply sum every query duration to estimate request time when nesting or parallelism exists. Read the timeline and relationships.

### Query Resources Should Be Normalized

Stable SQL patterns help group executions. Per-user or per-order literals can inflate cardinality and leak sensitive data.

Obfuscation or normalization depends on the integration. Do not assume all passwords, SQL comments, parameter values, or JDBC URLs are stripped from every copy automatically.

Test queries with synthetic data to verify output before broad rollout. Do not turn on full bind-value capture just to make a trace easier to read.

## 8. Redis: Client, Command, and Result Have Different Meanings

Redis may serve as a cache, state store, or another data structure. Java clients like Lettuce and Jedis have different connection models and APIs.

A command span can show the operation and duration from the client side per the integration. It does not automatically tell you:

- Cache hit vs. miss in your defined business semantics.
- Whether the Redis server is constrained on CPU or memory.
- Whether every command in a pipeline gets its own span.
- How pool waiting or async execution is bracketed.

Inspect the exact client version and sync, async, reactive, pipeline, or transaction usage.

### A Cache Miss Is Not Automatically a Redis Error

A `GET` returning no value can be a valid miss. The application reading the database after a miss is a business branch, not by default a system exception.

If you want to track hit/miss, emit a clearly defined signal. Do not use APM error count as a stand-in for cache miss rate.

### Command Count Does Not Equal Request Count

One HTTP request can read multiple keys, use multi-get, or pipeline commands. Tracer command count is not automatically customer count or logical task count.

Name metrics according to real units when generating metrics from spans.

## 9. Combine Redis Spans with Client-Side and Server-Side Metrics

| Layer | Examples to inspect |
| --- | --- |
| Client | Command queue, pool if applicable, timeouts, reconnects, and event-loop per supported features |
| Redis server | Command rate, connections, memory, evictions, and latency via source mechanism |
| Application | Business hit/miss, fallbacks, Redis calls per request |
| Tracing | Resource, duration, errors, and relationship to database or HTTP handlers |

Do not assume Lettuce and Jedis share the same pooling model or metric semantics. Pick only signals matching the model actually in use.

### A Feedback Loop That Can Occur

```text
Cache hit rate drops
→ more requests read the database
→ JDBC pool comes under pressure
→ handlers wait for connections
→ total request duration rises.
```

This is a hypothesis to test. You need hit/miss evidence, database load, pool wait, and timelines; seeing Redis next to database spans on a trace does not prove that loop on its own.

High Redis memory also needs configuration, eviction, and workload context. Do not conclude there is a leak from one elevated number alone.

## 10. Kafka Has Multiple Success Milestones

An event flow can have:

```text
t0: application calls producer send.
t1: client accepts into buffer per its mechanism.
t2: broker acknowledges per producer configuration.
t3: consumer receives or polls the record.
t4: business processing completes.
t5: offset is committed per strategy.
```

Milestones can have different ordering and interactions depending on design; for example, committing before processing differs from committing after processing.

A producer span may measure up to a milestone defined by the integration. Do not interpret its duration without knowing whether it ends at enqueue, callback, or a specific send state.

### Broker Acknowledgement Is Not Business Completion

A producer receiving an appropriate result does not prove an email was sent, an order was fulfilled, or the consumer committed.

Conversely, the HTTP handler may already return success before `t2`. If the user goal requires `t4`, you need separate outcome data and end-to-end timing.

### Kafka Guarantees Differ from Telemetry Guarantees

Kafka idempotence or transactions do not automatically give every span, log, and metric in the observability pipeline exactly-once delivery. Each system has its own guarantee scope that must be verified.

## 11. Producer: Distinguish Buffer, Send, and Response

When a producer is slow or failing, inspect client-supported telemetry:

- Time spent waiting to append to the buffer or fetch metadata.
- Buffer utilization.
- Record/request send rate.
- Retries, errors, and request latency.
- Connection state or broker-side throttling.
- Callback/future completion and application-handled errors.

Metric names and units must follow your client and version. Do not invent a Datadog metric name by guessing from a conceptual table.

### Do Not Block Handlers Just to Make Spans Look Synchronous

Blocking on a future changes application latency and behavior. If the product is designed for async sending, instrumentation should reflect that milestone accurately rather than forcing `get()` or `join()` to get a prettier trace tree.

When you need to measure time until broker acknowledgement, use supported mechanisms and appropriate callback/future lifecycles, and test error paths.

### Payloads and Keys Should Not Be Recorded by Default

Message values or keys can carry business data, tokens, or sensitive identifiers. Headers also require their own policy.

Tracing context should use supported propagation mechanisms rather than dumping full payloads onto spans. Check actual configuration before enabling detailed field capture.

## 12. Consumer: Poll Does Not Equal Processing Complete

A client can poll a batch, process records one by one, hand off to an executor, and commit under various strategies.

Determine what spans represent:

```text
A poll operation.
A received batch.
A single processed message.
A listener invocation.
Background work after the listener returns.
```

Do not assume every span always corresponds to one completed message.

### Commit Boundaries Must Be Documented

An offset commit lets a consumer group track progress per Kafka semantics. It does not prove all business side effects succeeded under every commit strategy.

If a listener returns before async work finishes, a span ending on return may miss the actual processing. If exceptions are caught by retry or error handlers, final status must also be read per framework behavior.

### Rebalances and Redeliveries

Work can be reprocessed after errors or consumer group changes by design. Two similar spans are not automatically duplicate instrumentation.

Use appropriate topic/partition/offset metadata where permitted, alongside the processing contract, to distinguish them. Do not make per-record offsets a tag on every metric.

## 13. Consumer Lag Is Not Wait Time in Seconds

Lag typically relates to an offset delta as measured by tooling for a consumer group and partition. It is a progress metric, not automatically the elapsed duration of a message.

Identify:

- Which group?
- Which topic and partition?
- Which high-water/source offset is used as the reference?
- Committed offset or another consumer position?
- When was the data collected?

An aggregate sum speaks to total backlog units per the model. Max helps find a slow partition. Avg can hide a stuck partition.

### Same Lag Can Mean Different Wait Times

A lag of 10,000 at high processing rate means something different from a lag of 10,000 on a nearly stalled partition.

Simple backlog drain model:

```text
Backlog: 10,000 units per chosen definition.
Incoming rate: 400 units/sec.
Completion rate: 500 units/sec.

Approximate drain time = 10,000 / (500 - 400) = 100 seconds.
```

The model requires consistent units, steady capacity, and matching scope. Partition skew, batching, retries, and other conditions can alter reality.

Do not arbitrarily divide lag by throughput and call it the exact wait time of each message.

### You May Need Message Age or Business Outcome

If you need time from creation to completion, use designed timestamps and boundaries while understanding clock skew and relevant Kafka timestamps.

Low consumer lag alone does not prove external side effects completed or users saw the outcome.

## 14. Context Across Kafka Must Be Verified Separately

Supported producer/consumer instrumentation can inject and extract context via message metadata using tracer mechanisms.

Verify:

- The producer actually injects context on the send path in use.
- Serialization layers, middleware, or forwarding keep the needed metadata.
- The consumer extracts using a compatible format.
- Batching, retries, and async preserve proper relationships.
- Services still maintain their own `env`, `service`, and `version`.

A producer→consumer pattern may use parent relationships or links supported by the integration. Do not force one single representation onto every batch consumer and workflow.

If the producer trace finishes before the consumer starts, that is not automatically an error: background processing has different timing and lifecycles from synchronous requests.

Do not manually overwrite trace IDs to stitch two trees together. Check context and supported propagation APIs instead.

## 15. The Same Slowness Symptom Can Come from Different Hops

| Observation | Hypothesis to test |
| --- | --- |
| Handler long, query span short | Pool wait, uninstrumented work, async, or other resources |
| Query client span long | Database, network, result reading, or driver boundary |
| Redis span long while server load looks normal | Client queue/pool, network path, event loop, or missing source telemetry |
| Producer send slow | Buffer, metadata, broker, connectivity, or waiting on futures |
| Consumer lag rising, processing spans slow | Processing capacity, downstream dependencies, or retries |
| Lag rising yet processing spans fast | Too few consumers, partition skew, poll/commit, or coverage gaps |
| All client latencies rise together | JVM resources, shared network, runtime pauses, or common factor |

This table does not map shapes deterministically to single root causes. Select data that distinguishes competing hypotheses.

Do not open a dependency map and stop at the first red/errored node. That node may simply be experiencing downstream effects from behind it.

## 16. An End-to-End Investigation Scenario

Suppose after a rollout, checkout P95 rises. Redis calls increase, database spans in sample traces stay relatively short, pool pending rises, and the downstream Kafka consumer accumulates lag.

A grounded sequence:

1. Confirm production, service, resource, and time window.
2. Check whether the new version receives the same traffic mix as the old version.
3. Compare hit/miss and Redis call counts per request type.
4. Check pool acquire and connection hold times, not only query duration.
5. Check whether transactions hold connections while waiting on another operation.
6. Inspect producer results to see at which milestone events are sent.
7. Analyze consumer lag by group/partition alongside processing rate and commits.
8. Open sample traces/logs to tie findings together with real context.

Multiple problems or a shared factor may exist simultaneously. Kafka lag is not automatically a direct consequence of pool pressure without workflow and timing evidence.

### After Mitigation

Verify:

- Checkout request rate, errors, and duration look right.
- Pool pending and acquire wait drop per defined criteria.
- Redis or the database is not taking unexpected new load.
- Producer and consumer continue processing properly.
- Backlog drains and business outcomes finish.

A handler returning to normal speed while the consumer still holds old backlog is not enough to conclude the entire journey recovered.

## 17. Design a Lab with Known Answers

Use isolated dependencies, synthetic data, and small operation sets:

| Scenario | What to observe |
| --- | --- |
| Cache hit | Redis operation and branch skipping database by design |
| Cache miss | Redis followed by corresponding database read |
| Successful query | Appropriate span and attributes without leaking data |
| Pool wait in lab | Acquire wait distinct from query time, clear pool state |
| Controlled Redis failure | Client error and application fallback |
| Kafka send and broker response | Completion milestone via callback/future and producer spans |
| Slow consumer processing | Processing time, lag, and completion time differ |
| Consumer retry | Attempts, exceptions, and final outcome distinguishable |
| Concurrent async | No context leakage across independent requests |

Do not fill a shared database or stop a shared broker to test. Induce controlled failures on lab resources with bounded record counts and stop conditions.

If you need to induce pool contention, design a small explainable scenario. Do not hold connections indefinitely or generate unbounded load just to make charts spike.

## 18. Verify from Code to Datadog

For each scenario:

1. Record the lab request/message and UTC timestamp.
2. Confirm the code actually took the expected branch.
3. Verify the tracer and integrations on the exact JVM.
4. Check export errors, the Agent, and the ingestion path if data is missing.
5. Search traces with matching `env`/`service`/`version`/time.
6. Read operation, resource, parent, and duration of each relevant span.
7. Cross-check client/pool/server metrics in the same scope.
8. Check logs carrying matching context if configured.
9. Note uninstrumented segments or items absent due to sampling/retention.

A sample trace helps verify specific mechanics; it does not automatically represent traffic-wide proportions. Aggregated metrics must also have their source and coverage confirmed rather than inferred from searchable trace counts.

If an integration lacks a needed boundary, consider targeted supplemental instrumentation or metrics and measure overhead. Avoid duplicating spans already provided automatically.

## 19. Manage Tags, Naming, and Sensitive Data

Keep stable:

```text
Service, env, and version per application.
HTTP resources by route template.
Dependency identity via supported mechanisms.
Finite operation names or work types.
Well-defined outcome groups.
```

Filter carefully:

- SQL literals, parameters, and JDBC URLs.
- Redis keys/values and command arguments.
- Kafka message values, keys, and headers.
- Request or user IDs inside attributes.

A detailed field allowed in traces is not automatically suitable as a custom metric tag. Topic, group, and partition also require cardinality and scope review before using them to group metrics.

Do not strip all target identities just to shrink node counts, or you can lose the ability to tell which database, cache, or cluster is failing. Choose a contracted mapping and verify objects that must stay distinct remain distinct.

## 20. Usage and Overhead of Multiple Integrations

A request performing many operations produces many spans. Call counts can multiply via loops, retries, batches, or cache hit shifts.

Evaluate:

```text
Spans per unit of work.
Attribute and error sizes.
Application and Agent CPU/RAM.
Queue/export behavior and unexpected drops.
Additional ingestion, indexing, and custom metrics.
Enabled server integrations or deeper features.
```

Enabling JDBC tracing does not automatically enable all database observability products. Collecting Kafka client spans does not automatically yield all broker metrics. Each piece requires clear usage scope and ownership.

Do not quote a universal overhead percentage or billing formula for all combinations. Measure representative workloads and confirm product choices in your organization.

## 21. Java Dependency Profile Template

```text
Application / env / version:
JDK, Spring Boot, and Java tracer:
Workload or resource to protect:

JDBC:
- Framework, driver, database, and version
- Pool, max size, acquire wait, and metrics source
- Verified query span boundaries

Redis:
- Client, version, sync/async/reactive
- Pool/queue per actual model
- Cache hit/miss and server telemetry if available

Kafka:
- Client/framework, group, lab-scoped topic
- Producer completion milestone
- Consumer span unit and processing/commit strategy
- Lag vs. completion time to distinguish
- Tested context propagation

Test scenarios and UTC timestamps:
Cross-checked traces / logs / metrics:
Sensitive data to exclude:
Tags and cardinality:
Coverage or sampling limits:
Resources and utilization:
Next verification steps:
```

This template is an operational note, not a tracer configuration schema. Do not place source credentials or real payloads into the record.

## 22. Critical-Thinking Exercise

A request has a 900 ms handler duration yet an 80 ms JDBC span. Pool pending rises. Redis misses increase and queries per request rise. The handler sends to Kafka asynchronously and returns 200; downstream consumer lag continues rising. An operator only increases max pool size and states Kafka definitely finished processing because the producer threw no exception.

Answer the following:

1. Which durations can sit outside the JDBC span?
2. Why might Redis misses relate to database load while still requiring evidence?
3. What must be checked before increasing max pool size?
4. If both replicas and max pool size increase, how do potential total connections change?
5. Which milestone does a producer call returning without an exception confirm per the API, and which milestones does it leave unconfirmed?
6. By which group/partition and offsets should consumer lag be read?
7. What data confirms that the business work actually completed?
8. After an action, what effects must be monitored beyond HTTP latency?

A satisfactory answer separates pool, query, cache, and Kafka milestones, and does not use a single span or HTTP 200 to conclude the entire journey is healthy.

## 23. Self-Check

1. How do the responsibilities of the JDBC framework, driver, and connection pool differ?
2. Why can acquire wait be long while the query span is short?
3. Is client duration automatically equal to server execution time?
4. How does a Redis cache miss differ from a command error?
5. At which boundaries must Lettuce, Jedis, pipelining, and reactive usage be checked separately?
6. How do Kafka enqueue, broker acknowledgement, processing, and offset commit differ in outcome?
7. Why is lag not automatically the number of seconds a user waits?
8. What evidence is needed to verify context links properly across messaging and async?
9. What data must be combined to verify impact and recovery while controlling sensitive data and usage?

Answer using a concrete workflow and the start/end milestones of each measurement. Dependency observability is valuable when traces pinpoint work, metrics explain resource state, and business outcomes confirm what users actually receive.