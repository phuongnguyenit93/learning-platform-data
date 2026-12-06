# Distributed Tracing Across Application, Adapter, and Client Layers

## 1. Why Is Distributed Tracing Needed for NoSQL Access?

In a Java service, the time taken to handle a request is not just the time MongoDB, Redis, Cassandra, or Neo4j spends running a query. A request also passes through controllers, the business layer, data adapters, connection pools, serialization, retries, the network, and potentially other services. When an API is slow or times out, a log entry saying `"database slow"` is not enough to identify which segment actually consumed the time.

**Distributed tracing** records the causal execution path of a unit of work across multiple components as a **trace** composed of multiple **spans**. Traces help answer:

- Which services, use cases, adapters, and database clients did the request traverse?
- When did each step start and end, and which step accounted for most of the latency?
- Were there cache misses, retries, fan-out, N+1 repeated queries, or pool wait times?
- When transitioning from HTTP to a message queue or asynchronous executor, was the relationship between operations preserved?
- Did an error originate inside the service or at the database endpoint, and did it coincide with a topology or deployment change?

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, the Java application practices connecting to and reading/writing NoSQL models: document via MongoDB, key-value via Redis, wide-column via Cassandra, and graph via Neo4j. Therefore, tracing must span **application layer → adapter → driver/client → datastore**, while respecting observability data limits and operational overhead.

**Learning objective:** learners can design a span tree sufficient to pinpoint root causes of slowdowns/failures, propagate trace context across necessary boundaries, understand when to use auto-instrumentation vs. manual instrumentation, and read traces accurately without leaking sensitive data.

## 2. Core Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Trace** | The complete execution path of a related unit of work; identified by `trace_id`. | An HTTP request fetching an order, then updating cache. |
| **Span** | An operation with a start time, end time, name, attributes, events, and status. | `GET /orders/{id}`, `orders.load`, `MongoDB find`. |
| **Parent/child** | Causal relationship when a child operation occurs within a parent operation's context. | `orders.load` contains `redis.get` and `mongodb.find`. |
| **Span context** | Trace/span identifiers, sampling flags, and propagated state. | W3C `traceparent` containing trace ID and parent span ID. |
| **Span event** | A timestamped occurrence inside a span, not necessarily a long-lived operation. | `cache.miss`, `retry.scheduled`. |
| **Span link** | A link to another span context, useful when work originates from multiple messages or a batch. | A consumer processing a batch of events from multiple producers. |
| **Attribute** | A descriptive key/value label on a span; should use non-sensitive keys/values following conventions. | `app.operation=orders.get`, `app.cache.outcome=miss`. |
| **Propagation** | Passing trace context across HTTP headers, message metadata, or executors. | Gateway → API → worker. |
| **Sampling** | Deciding which traces/spans are recorded and exported. | Sampling a fraction of successful requests; increasing sampling for errors. |

**A Trace ID is not a session ID, user ID, authorization key, or proof of authentication.** Trace context received from external callers only serves to link traces; never grant permissions based on it.

### 2.1. Reading a Span Tree

Example of querying an order on a Redis cache miss:

```text
Trace 1 — GET /api/orders/{id}                         248 ms
└── HTTP SERVER: GET /api/orders/{id}                   248 ms
    └── INTERNAL: orders.get                            235 ms
        ├── CLIENT: Redis GET                             8 ms
        ├── INTERNAL: orders.load                         198 ms
        │   └── CLIENT: MongoDB find                      184 ms
        └── CLIENT: Redis SET                             12 ms
```

The numbers are illustrative only. **Do not mechanically sum all child span durations**: spans can be nested or run concurrently. A 235 ms parent span may include application code, pool waiting, network time, and gaps between spans. A 184 ms MongoDB client span does not prove the MongoDB engine itself spent 184 ms running the query; you also need to correlate driver metrics, server profiler data, and queue/connection pool metrics.

On a cache hit, the trace tree might contain only the server span, service span, and Redis GET. If every request triggers a MongoDB span despite a Redis hit, that is a clue to inspect the control flow.

## 3. Span Boundaries: Application, Adapter, and Client

A good design has **clear start/end points**, avoiding both missing information and duplicate overlapping spans.

```mermaid
flowchart TD
    A[HTTP request / incoming message] --> B[Controller: server span]
    B --> C[Service / use case: business span]
    C --> D[Repository port / adapter]
    D --> E[MongoDB / Cassandra / Neo4j / Redis client spans]
    E --> F[(NoSQL server or cluster)]
    C --> G[Async worker / outbound HTTP or message]
    G --> H[Another service: context propagation]
```

| Layer | Recommended Span or Signal | Diagnostic Value | Avoid |
| --- | --- | --- | --- |
| **HTTP/controller** | Server span with normalized route, response code, exception per conventions. | Identifies incoming request and total latency. | Span names containing raw IDs like `/orders/983732`. |
| **Service/use case** | Internal span for meaningful business operations: `orders.get`, `shipment.reconcile`. | Measures orchestration time, compares cache hit/miss and execution branches. | Creating spans for every getter or line of code. |
| **Adapter/repository** | Manual span when the adapter performs substantial transformation, batching, or retry policy logic. | Separates adapter processing latency from the DB call. | Creating a manual "MongoDB find" span when the driver already emits one. |
| **Client/driver** | DB/client spans for Redis commands, MongoDB operations, Cassandra queries, Neo4j queries based on instrumentation capability. | Shows call counts, targets, errors, client latency. | Recording full queries containing sensitive data. |
| **Remote service/broker** | Producer/client span and consumer/server span or appropriate links. | Connects work across processes/networks. | Assuming a `ThreadLocal` automatically crosses every queue/executor. |

**Separation rule:** let framework/driver instrumentation record spans for network operations, while application code records spans for business meaning that the driver does not know. If an adapter layer simply delegates to a single client method without significant logic, wrapping it in another span is usually unnecessary.

### 3.1. When Is an Adapter Span Needed?

For example, `CustomerTimelineAdapter` concurrently runs three Cassandra bucket queries, merges, and sorts the results. A `timeline.mergeBuckets` span is useful because no driver knows the overall business operation. The underlying Cassandra spans reveal the duration and call count per partition; the adapter span reveals the aggregation, fan-out, and outcome.

Conversely, an adapter `findByIdAndTenantId` that merely calls a single `MongoCollection.find` and returns a DTO almost verbatim does not benefit from an extra span just to mirror the method name if driver and service spans already exist—it would only lengthen the trace without improving diagnostics.

## 4. Observability Architecture with OpenTelemetry in Java

**OpenTelemetry (OTel)** provides the API/SDK, telemetry conventions, context propagation mechanisms, instrumentation, and export pipelines via Collector/backends. In Spring Boot, **Micrometer Observation/Tracing** is often used at the application layer and bridged to OpenTelemetry; in other Java applications, the OTel SDK and Java agent can be used directly.

A conceptual pipeline:

```text
Java service
  ├── HTTP/framework instrumentation
  ├── OTel/Micrometer business spans
  ├── Driver instrumentation (if client version supported)
  └── SDK / exporter
         |
         v
OpenTelemetry Collector (OTLP receiver)
  ├── data scrubbing, batching, policy-based filtering/sampling
  └── exporter to tracing backend
         |
         v
Trace UI: search traces by service, operation, error, and timestamp
```

Environment, service name, and version should be attached as **resource attributes** or equivalent configuration, such as `service.name=order-api`, `service.version=2.4.0`, `deployment.environment.name=production`. Attribute names and semantic conventions can vary across OpenTelemetry versions; verify them against your SDK/instrumentation/backend and keep them consistent across the system.

### 4.1. How Auto and Manual Instrumentation Differ

- **Auto-instrumentation:** a Java agent or instrumentation library attaches to HTTP frameworks, JDBC/NoSQL clients, messaging, and runtime depending on actual support. The advantage is easy coverage of foundational operations without extensive code changes.
- **Manual instrumentation:** developers add spans for business workflows, retry loops, merges, cache hit/miss decisions, or batches that frameworks do not understand.
- **Framework-based instrumentation:** for example, Micrometer `ObservationRegistry` in Spring Boot; if the application already uses Observation, keep a single integrated mechanism consistently.

Before enabling the Java agent, Micrometer bridge, and driver-specific instrumentation together, **check for duplicate spans**. Do not turn on multiple mechanisms that generate the same HTTP/client span just because each library includes tracing support.

Do not assume a given agent version automatically covers all four drivers. Instrumentation support, operation names, and attributes depend on the Java agent version and the MongoDB/Redis (Lettuce/Jedis), Cassandra, and Neo4j driver versions. When a client lacks automatic spans, you can use suitable official instrumentation or manual spans at the client boundary, while verifying behavior and avoiding duplication.

## 5. Java Example: Creating a Use-Case Span

Suppose `OrderLookupService` receives an order ID and a tenant ID already resolved by the authentication/authorization layer. `OrderReader` is an application port whose implementation may use MongoDB. The SDK/Tracer is already initialized via bootstrap or dependency injection.

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

import java.util.Optional;

record OrderView(String id, String status) {}

interface OrderReader {
    Optional<OrderView> findForTenant(String orderId, String tenantId);
}

final class OrderLookupService {
    private final Tracer tracer;
    private final OrderReader orders;

    OrderLookupService(Tracer tracer, OrderReader orders) {
        this.tracer = tracer;
        this.orders = orders;
    }

    Optional<OrderView> get(String orderId, String trustedTenantId) {
        Span span = tracer.spanBuilder("orders.get")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        span.setAttribute("app.operation", "orders.get");
        span.setAttribute("app.storage.model", "document");

        try (Scope ignored = span.makeCurrent()) {
            Optional<OrderView> result =
                orders.findForTenant(orderId, trustedTenantId);

            span.setAttribute(
                "app.result", result.isPresent() ? "found" : "not_found");

            return result;
        } catch (RuntimeException ex) {
            span.recordException(ex);
            span.setStatus(StatusCode.ERROR);
            throw ex;
        } finally {
            span.end();
        }
    }
}
```

Key points in the example:

1. `SpanKind.INTERNAL` denotes an internal use case. HTTP server and NoSQL client spans have their appropriate kinds created by instrumentation at those layers.
2. `span.makeCurrent()` binds the current span context to the executing thread's scope so driver instrumentation can pick it up as a parent. `Scope` must be closed properly even on errors.
3. `span.end()` runs in `finally`; never leave a span open indefinitely when an exception occurs.
4. `recordException` and `StatusCode.ERROR` are for processing failures. An expected not-found case is recorded with `app.result=not_found`; do not automatically treat every `404` business outcome as a system failure.
5. Do not attach `orderId`, `trustedTenantId`, passwords, cache keys, access tokens, or full queries to the span. The illustrated attributes use bounded values.
6. This example covers only the use case; authentication, tenant authorization, retry policy, tracing SDK setup, and the actual MongoDB adapter must be implemented per environment. Trace context **does not replace authorization**.

When using Micrometer Observation, you can wrap the business operation with `Observation.createNotStarted("orders.get", observationRegistry)` and record low-cardinality key values; the same principles for span lifecycle, context, and sensitive data apply. Pick one primary integration mechanism per call path.

## 6. Observing Cache Hit/Miss, Retries, and Batches at the Adapter

### 6.1. Cache: Explaining Branches the Driver Cannot See

Redis client instrumentation can emit `GET`/`SET` spans, but it **does not know what a `GET` hit or miss means** to the business logic. Inside an adapter or service with an active span, record an attribute or event:

```java
String cached = redisTemplate.opsForValue().get(cacheKey);

Span active = Span.current();
if (cached != null) {
    active.setAttribute("app.cache.outcome", "hit");
    return decodeCacheValue(cached);
}

active.setAttribute("app.cache.outcome", "miss");
OrderView value = mongoOrderReader.load(trustedTenantId, orderId);
redisTemplate.opsForValue().set(cacheKey, encode(value), ttl);
return value;
```

This is an illustrative fragment: `cacheKey` must be built from validated data, `decodeCacheValue` must verify schema and permissions per policy, and helper variables/functions are supplied by the application.

Do not attach the full `cacheKey` or cached value to the span. A cache miss is normal, **not an error**. When empty/null values can be validly cached, mark hit/miss according to the actual cache contract.

### 6.2. Retries: Measuring Attempt Count and Reasons

If the adapter performs retries, maintain **one use-case/adapter span** wrapping the entire retry loop, individual client spans per attempt if instrumentation emits them, and record:

- `app.retry.count`: number of retries executed.
- A `retry.scheduled` event, classifying the reason from a bounded set such as `timeout` or `unavailable`.
- Timeout budget, backoff/jitter, and maximum attempts per business policy.

Do not log raw exception messages if they might contain endpoints, queries, IDs, or secrets; record a normalized error type after evaluation. Tracing should reveal whether retries are amplifying latency rather than showing only the final successful attempt.

### 6.3. Batches and Fan-Out

For a timeline query reading multiple Cassandra buckets or an adapter fetching multiple Neo4j nodes, use a business span `timeline.load` and add bounded attributes such as `app.fanout.bucket_count=8` or `app.batch.item_count=50`. Each actual query executed by the driver can appear as a client span. If multiple calls run in parallel, they may appear as overlapping child spans in time.

Do not attach lists of hundreds of IDs, bucket IDs, or full graph paths to spans. If fan-out is large, configure sampling and span limits to avoid overloading the telemetry pipeline.

## 7. Propagating Trace Context Across Async Boundaries and Other Services

### 7.1. HTTP and Message Brokers

Over HTTP, components supporting W3C Trace Context typically propagate `traceparent` and `tracestate`. With message queues/brokers, trace context can be placed in message headers/metadata so consumers can restore the trace relationship.

```mermaid
sequenceDiagram
    participant U as Client
    participant A as Order API
    participant Q as Message broker
    participant W as Worker
    participant D as Cassandra
    U->>A: HTTP request + traceparent (if present)
    Note over A: Server span + use case span
    A->>Q: Publish order.updated + trace metadata
    Q-->>A: Ack
    Q->>W: Deliver message + trace metadata
    Note over W: Extract context; consumer/process span
    W->>D: Write event
    D-->>W: Result
```

A trace can connect producer and consumer when exporter, sampling, and context propagation are configured compatibly. However, not every message suits a direct parent-child relationship: for instance, a batch consuming messages from multiple different traces is often better modeled with **span links** to represent multiple sources instead of arbitrarily picking one wrong parent.

Messages stored for long periods, replayed, or retried hours later also need an appropriate linking policy. The fact that a producer span ended does not guarantee the consumer trace appears in the same tracing backend screen; it also depends on sampling, retention, and async handling.

### 7.2. CompletableFuture and Executor

OTel context is typically bound to the current execution thread. When offloading work to a thread pool, do not assume `ThreadLocal` is automatically transferred to another thread. If instrumentation/frameworks do not already handle context propagation, capture context before scheduling and activate it inside the task:

```java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

Context parentContext = Context.current();

CompletableFuture<OrderView> future =
    CompletableFuture.supplyAsync(() -> {
        try (Scope ignored = parentContext.makeCurrent()) {
            return mongoOrderReader.load(trustedTenantId, orderId);
        }
    }, executor);
```

`executor`, `mongoOrderReader`, and the other variables are assumed dependencies. `Context.current()` must be captured **inside the parent span scope before scheduling**. `Scope` must be closed on the thread executing the task so context does not leak into subsequent tasks on that pool thread.

If the async task creates its own span, start/end the span inside the task and ensure it has the proper parent context. When using a Java agent or an executor wrapper that already propagates context automatically, verify first to avoid double-wrapping. Never pass parent relationships by storing a trace ID in a global variable.

### 7.3. Reactor and Reactive Drivers

In WebFlux/Reactor and asynchronous drivers, context can be propagated through Reactor Context or the framework's context propagation mechanism, rather than relying purely on `ThreadLocal` across scheduler hops. Avoid opening a `Scope` on the thread assembling the publisher and closing it when the pipeline runs on another thread.

Accurate instrumentation must bind span/observation lifecycle to **subscription and actual execution**, ensuring closure on success, error, or cancellation, including across retries/resubscribes. Prefer tested Reactor/Micrometer/OTel integrations compatible with your Spring/driver versions. Verify actual traces across `publishOn`, `subscribeOn`, `flatMap`, and asynchronous callbacks.

## 8. Driver-Specific Observations for Each NoSQL System

### 8.1. MongoDB: Document Queries and Connection Pools

For the MongoDB Java Driver, traces are useful for showing which operations a request performed (`find`, `aggregate`, `update`, or `insert`) and how long they took from the client's perspective. Use OpenTelemetry instrumentation matching your driver version; the MongoDB driver also exposes command monitoring and connection-pool monitoring listeners/metrics for correlation.

Questions to answer:

- Did one HTTP request trigger **N+1** MongoDB queries instead of a batched query?
- Was the query slow opening a connection, waiting in the pool, sending commands over the network, or executing on the server?
- Were there multiple attempts due to retryable writes/reads, failover, or timeouts?
- Did the query hit one shard or multiple shards? This requires MongoDB explain/diagnostic data and cannot be inferred from a generic trace if instrumentation does not provide shard details.

**Do not assume from a client span that MongoDB server execution time equals the span duration.** Correlate `explain("executionStats")`, profiler/server stats, and pool metrics whenever evidence warrants digging deeper. Add an adapter span for merging or building a read model when there is genuinely non-trivial logic.

### 8.2. Redis: Cache Latency, Command Volume, and Hit/Miss

Redis client spans help detect `GET`, `SET`, `MGET`, `EVAL`, or command sequences depending on instrumentation. However, hit/miss must be observed at the business layer, and queuing/pooling/networking can dominate client duration.

Check whether a trace issues too many sequential `GET` calls, repeatedly fetches the same data from Redis, or suffers a cache stampede when many requests miss simultaneously. Correlate with Redis `SLOWLOG`, `INFO commandstats`, and Lettuce/Jedis metrics. `SLOWLOG` does not measure round-trip time from Java, so when slowlog is empty while client spans are long, examine the network, pool, and event loop.

In Redis Cluster, a workflow may touch multiple slots/nodes; traces show command counts and round-trips, while identifying specific nodes/slots should use controlled telemetry. Do not add raw cache keys as span attributes to hunt hot keys; use a separate sampling approach governed by security policy.

### 8.3. Cassandra: Partitions, Coordinator, and Consistency

Java Driver traces can show CQL requests, retries, and client latency when supported by the instrumentation library. Points to cross-check:

- How many partitions/buckets did a use case touch, and did it issue requests concurrently?
- Did the driver choose a coordinator close to the partition (token-aware routing), and did it try another node due to timeouts?
- Did consistency level, timeouts, speculative execution, and retry policies increase the request count?
- Did a few large partitions or tombstone scans cause high tail latency?

To pinpoint exact coordinators, participating replicas, and Cassandra-side timings, Cassandra's own metrics/tracing and driver diagnostics may be required. **Do not equate Java OTel traces with Cassandra's internal distributed tracing**: they are two distinct data sources with different scopes and should be correlated by timestamp, operation, and appropriate diagnostic metadata.

If a timeline reads 8 buckets concurrently, note that multiple child spans may **overlap in time**; optimizing requires measuring fan-out, partition count, concurrency limits, and merge cost in the application span.

### 8.4. Neo4j: Sessions, Transactions, and Graph Queries

The Neo4j Java Driver handles routing, sessions, transactions, retries, and query execution. When observing, separate:

- Use-case spans such as `recommendation.build` or `graph.relationships.lookup`.
- Client spans for Cypher queries when version instrumentation supports them; or limited manual spans at the adapter when automatic instrumentation is unavailable.
- Client-side processing time and transaction re-execution counts when using retryable transaction APIs.

A Cypher query with a high-fan-out `MATCH` can take substantial time while the trace shows only the total client call duration. To identify which operator expanded millions of relationships, use `EXPLAIN`/`PROFILE` and Neo4j query metrics, paired with trace ID/operation to locate the query under analysis. Because `PROFILE` executes the query, never run it casually on write operations or under heavy load.

### 8.5. Diagnostic Path Summary Table

| NoSQL System | What Client Tracing Reveals | What Else to Combine |
| --- | --- | --- |
| MongoDB | Operation/attempt count, client duration, errors, request correlation. | Driver pool metrics, profiler, explain, shard/node info. |
| Redis | Command sequence, round-trips, service-annotated cache hit/miss. | `SLOWLOG`, latency metrics, hot-key sampling, pool/event-loop metrics. |
| Cassandra | Requests/buckets, latency, and retries when provided by instrumentation. | Driver metrics, Cassandra table/partition/replica metrics, and internal tracing if needed. |
| Neo4j | Query count, latency, retries, and transaction/client boundaries. | Cypher `EXPLAIN`/`PROFILE`, DB hits/row counts, driver routing/session metrics. |

## 9. Naming Spans and Attributes for Readable Traces

Name spans after operation semantics, **kept stable across requests**:

- Do: `orders.get`, `inventory.reserve`, `timeline.mergeBuckets`, `payment.persistStatus`.
- Do not: `getOrder-925873`, `tenant-A lookup 2026-11-29`, or names containing full cache keys or specific Cypher/JSON statements.
- HTTP server spans should follow route templates like `GET /orders/{id}`, typically populated automatically by framework instrumentation.
- Database client spans should follow the instrumentation version's semantic conventions, avoiding manual names that misrepresent the protocol or operation.

Useful, bounded attributes:

| Attribute Group | Low-Variance Examples | Avoid |
| --- | --- | --- |
| Service and environment | `service.name=order-api`, `deployment.environment.name=production`. | User email, customer name. |
| Use case | `app.operation=orders.get`. | Request paths with real IDs. |
| Business result | `app.result=found / not_found`. | Returned payload or personally identifiable information. |
| Cache | `app.cache.outcome=hit / miss`. | Full Redis keys/values. |
| Fan-out/batch | `app.fanout.bucket_count=8`, `app.batch.item_count=50`. | Lists of IDs per bucket. |
| Database | System name, operation, namespace at a policy-compliant level. | Passwords, credentials, tokens, queries containing sensitive data. |

OpenTelemetry semantic conventions define standard names such as `db.system.name`, `db.operation.name`, or query fields in certain versions. **Naming, stability status, and level of detail vary by version**; standardize on the deployed conventions before building dashboards or trace queries. Do not force every driver to emit the exact same attribute set when instrumentation capabilities differ.

When tenant or customer correlation is required for incident investigation, prefer access-controlled diagnostic sources, policy-compliant hashing/tokenization, and limited retention. Even hashed identifiers can remain linkable data; do not treat hashing as absolute anonymization by default.

## 10. Context Propagation, Security, and Privacy

Traces cross service boundaries, so metadata can travel farther than a single service's local logs. Designs need these constraints:

1. **Separate correlation from authentication:** `traceparent`/`tracestate` are observability metadata and do not prove caller authorization; never use a trace ID as a session key or basis for authorization.
2. **Restrict baggage:** W3C Baggage can propagate across many services. Accept only approved keys with a genuine need; never include JWTs, passwords, user IDs, emails, query contents, or payment details.
3. **Do not record raw queries by default:** MongoDB filters, Redis keys, CQL values, and Cypher parameters may contain sensitive data. Prefer normalized operations/statements or vetted fingerprints.
4. **Bound cardinality and payload size:** attributes, events, and links need budgets. Traces with excessive spans, error stacks, or payloads inflate collection and query costs.
5. **Secure the telemetry transport:** use TLS for OTLP per policy, authenticate exporters/collectors if required, enforce access control on the trace backend, and limit retention.
6. **Scrub errors before export:** stack traces and exception messages can contain queries or secrets. Configure appropriate scrubbing/filtering and avoid emitting events/logs with raw data.
7. **Validate external context sources:** callers can send forged or malformed trace headers; propagators/collectors should enforce size, format, quotas, and trust boundaries. Only link trace relationships; do not blindly trust baggage from the Internet.
8. **Evaluate instrumentation overhead:** enabling full query text, per-row spans, or environment-wide debug logging can cause overload and add latency itself.

Traces, metrics, and logs may operate under different data policies. Never assume that redacting a request body from logs automatically redacts it from span attributes or auto-instrumentation.

## 11. Sampling, Data Loss, and Interpreting Traces Correctly

Recording 100% of traces in high-traffic systems can exceed collection, transport, storage, and query budgets. **Head sampling** decides early, usually before knowing whether the request will succeed or fail; **tail sampling** selects traces after collecting an activity window—for example prioritizing errors or high latency—but requires suitable collector infrastructure and buffering cost.

| Strategy | Advantages | Limitations |
| --- | --- | --- |
| Parent-based + fixed rate | Simple, cuts volume at the source. | Can miss rare errors or very slow requests. |
| Tail sampling at Collector/backend | Retains more error or high-latency traces. | Increases memory cost, backend ingestion delay, and complexity when sharding collectors. |
| Use-case or environment-based sampling | Focuses telemetry on critical flows. | Prone to bias; comparing error rates from sampled sets requires caution. |
| Short-lived controlled debug stream | Targeted incident investigation. | Risk of extra load and data exposure if left enabled too broadly. |

**A trace missing a child span does not prove the code did not execute.** It can result from missing instrumentation, sampling, broken propagation, exporter failure, collector drops, retention limits, unexported spans, or asynchronous observability processing. Cross-check logs, metrics, and NoSQL-side data before concluding.

With probabilistic or biased sampling, do not divide stored error traces by total stored traces to claim an overall system error rate if sampling policies differ by request type. Use metrics over all requests for SLOs; traces primarily explain **why** sampled requests were slow or failed.

## 12. Correlating Metrics, Logs, and Traces During Incident Investigation

An effective diagnostic model combines all three signal types:

- **Metrics:** detect trends, p95/p99 shifts, request volume, error rates, pool saturation, cache hit ratio, read/write latency, and fan-out.
- **Traces:** inspect specific requests to view the cross-layer execution path and operation relationships.
- **Logs:** scrubbed error details and business progression, tagged with `trace_id`/`span_id` when supported by framework and MDC integration.

Example incident at 14:05:

1. Dashboards show `GET /orders/{id}` p99 rising sharply alongside MongoDB timeouts; Redis cache hit ratio drops.
2. Open a slow trace from that window: `redis.get` finishes quickly as a cache miss; `mongodb.find` drags on abnormally.
3. Use MongoDB client pool metrics, server metrics, and profiler/explain to distinguish queue wait, network, query plan, or shard fan-out.
4. Check logs correlated by trace ID to see whether retries or circuit breakers triggered; if logs carry a specific error type, match it to the child span with `ERROR`.
5. Verify improvement after remediation: p95/p99 and timeouts drop, traces no longer show the same slow pattern, and DB cost does not shift elsewhere.

Be careful when a span looks like "high MongoDB latency"—its duration includes multiple client-side factors. Only with driver/server evidence can you firmly identify whether the bottleneck is engine query execution, the pool, or connectivity.

## 13. Tracing Test and Verification Plan

Do not declare "tracing works" just because the exporter starts without errors. Run verifiable test flows.

| Scenario | Expected Trace |
| --- | --- |
| HTTP request reading from Redis **hit** | Server span → `orders.get` → Redis GET; `hit` outcome; no unnecessary MongoDB call. |
| Redis **miss**, MongoDB fallback then cache write | Single trace with service span, Redis GET, MongoDB find, Redis SET; `miss` outcome. |
| MongoDB query timeout | Child span marked failed per instrumentation; use case records appropriate exception/status; HTTP returns error per contract. |
| Cassandra timeline reading 8 buckets concurrently | Use-case span and concurrent client spans; fan-out attribute shows bucket count without raw IDs. |
| Neo4j transaction retry | Retry/attempt details shown when supported by instrumentation; reflects total workflow latency, not just the last attempt. |
| Message publish then consumer processing | Consumer restores trace context or uses appropriate span links; producer/consumer relationship is navigable. |
| `CompletableFuture` switching thread pools | Child span appears under the correct parent context; not split into an orphan root trace due to context loss. |
| Reactor `publishOn` or `flatMap` | Context remains intact across schedulers and span closes on terminal signal/cancellation. |
| Low sampling or temporary exporter failure | SLO metrics remain intact; application request handling does not depend on trace export succeeding. |
| Input with tokens, emails, sensitive query values | Spans, events, baggage, and logs exclude these values per policy. |

In integration testing, use a test collector/backend or suitable test exporter to verify **parent-child structure, client call counts, attributes, and status**. Include error, retry, async, cache hit/miss, and fan-out cases. Measure CPU/memory overhead and span volume with instrumentation enabled under a representative workload.

### 13.1. Useful Before-and-After Measurements

Example **illustrative numbers** from a slow request trace (not a benchmark):

| Work Segment | Observed Time | Next Thing to Verify |
| --- | ---: | --- |
| HTTP server span | 310 ms | Compare with total service duration and gaps. |
| Redis GET | 5 ms | Was the cache miss expected? |
| MongoDB client find | 230 ms | Pool wait, RTT, profiler, query plan, or shard fan-out? |
| DTO mapping and business processing | ~40 ms | Mapping too many fields or large data volume? |
| Remainder (approx.) | ~35 ms | Pool/serialization/network/other overhead; do not subtract when spans overlap. |

Only compute a "remainder" by subtraction when intervals share the same clock reference and do not overlap in a way that distorts interpretation. Actual trace timelines show which activities overlapped; the table above merely illustrates the investigation flow.

## 14. Common Tracing Design Mistakes

1. **Timing only at the controller:** a 500 ms request gives no clue whether Redis, MongoDB, the adapter, or the service caused it. Add spans at useful boundaries.
2. **Creating a span for every tiny method:** traces bloat, become unreadable, and overload exporters; prioritize meaningful use cases and client operations.
3. **Enabling duplicate auto and manual client instrumentation:** one DB call produces two similar spans; pick one mechanism per boundary.
4. **Failing to propagate context across async boundaries:** child spans become new root traces; verify propagation across executors, Reactor, and messaging.
5. **Using trace IDs for authorization:** callers can craft tracing headers; data access permissions must come from independent authentication/authorization.
6. **Storing raw queries, cache keys, payloads, or PII:** traces fan out widely, increasing leak risk; replace with normalized operation names.
7. **Interpreting a client span as server execution time:** ignores pool, network, retries, and serialization; correlate with DB diagnostics.
8. **Using sampled traces to calculate exact request counts or error rates:** sampling introduces bias; use appropriate metrics for SLOs.
9. **Concluding all requests behave like one trace:** inspect latency distributions and multiple samples across routes, times, and outcomes.
10. **Treating 404 or cache miss as ERROR:** classify according to the business contract and alerting policy.
11. **Not testing failover/reconnects:** instrumentation behavior may change when clients switch nodes or retry; test those paths.
12. **Ignoring exporter lifecycle:** oversized queues, collector overload, or slow exporters can raise operational cost; monitor the observability pipeline itself.

## 15. Module Hands-On Exercise

**Context:** a Java Spring Boot service uses MongoDB to store orders, Redis to cache recent order lists, Cassandra to record events, and Neo4j to look up customer relationships. The `GET /orders/{id}` endpoint occasionally exceeds its p99 budget; event recording runs asynchronously after returning the HTTP response.

Build a verifiable tracing flow:

1. Draw the span tree including the server span, `orders.get`, Redis GET, MongoDB find, Redis SET, and the Cassandra event write operation. Explain cache hit and miss branches; identify which boundaries auto-instrumentation can produce and which require business spans.
2. Use the OpenTelemetry API or Micrometer Observation to create a use-case span; ensure scope and span closure on both success and exceptions; never write raw order IDs or tenant IDs onto the span.
3. Configure Java instrumentation compatible with the application's actual Redis/MongoDB/Cassandra/Neo4j drivers. If automatic client spans are missing, add instrumentation at the appropriate boundary without creating duplicate spans.
4. Propagate trace context across an `Executor` or message queue to the Cassandra writer worker; verify parent-child or span link relationships appropriate to the workflow style.
5. Create test cases for cache hit, miss, MongoDB timeout, retry, async task, and a multi-bucket Cassandra timeline fan-out query. Correlate traces, pool metrics, and logs containing the trace ID.
6. Propose sampling rates, attribute/span quotas, sensitive-data filters, and trace backend access controls; measure added overhead with instrumentation enabled.

**Completion criteria:** a user request can be traced across application, adapter, and client layers; critical operations show clear causal relationships; errors and latencies correlate with metrics/logs and database diagnostics; telemetry remains accurate under caching, retries, async execution, and fan-out; and telemetry contains no sensitive data and never becomes a hard dependency for handling requests.
