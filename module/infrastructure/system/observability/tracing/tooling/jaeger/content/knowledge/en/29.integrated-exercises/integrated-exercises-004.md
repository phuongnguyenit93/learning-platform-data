# Reproducing Slow Queries, Repeated Calls, and Parallel Tasks

A trace can show that a request is slow, but finding the exact cause requires reproducing the workload and generating sufficiently detailed spans. This hands-on exercise builds a checkout flow with three scenarios: a slow database query, repeated dependency calls per item, and multiple independent tasks running in parallel. Each scenario produces a distinct trace shape. When sent via OpenTelemetry/OTLP to Jaeger v2, learners will inspect the span tree, waterfall, wait times, parent-child relationships, and critical path to determine each factor's contribution to latency.

The lab uses synthetic data and a development/staging environment. Intentionally delayed queries must only run against the exercise database; never introduce artificial slowness into production. The goal is to understand how to observe and explain behavior, not to optimize by looking at a single duration number.

This lesson belongs to module **OBSERVABILITY_TRACING_TOOLING_JAEGER**. Learners will instrument requests and dependencies with OpenTelemetry, send traces via OTLP, build workloads reproducing the three latency patterns, compare traces in Jaeger v2, identify the critical path, verify context propagation in async tasks, and document findings using a repeatable procedure.

## 1. Lab Objectives and Architecture

After completing this exercise, you can:

- Create a trace with a root span representing a business request.
- Identify database client spans and HTTP client spans.
- Reproduce a slow query and determine whether time is spent in the database or the application.
- Reproduce N+1/repeated calls and measure the cumulative cost of the calls.
- Run multiple independent tasks in parallel and distinguish wall-clock latency from total span duration.
- Propagate trace context across threads/executors so async spans remain in the same trace.
- Use Jaeger v2 to find traces, read waterfalls, and compare span durations and attributes.
- Distinguish missing spans caused by sampling, instrumentation, or context propagation.
- Propose fixes backed by observed evidence.

Logical architecture:

~~~mermaid
flowchart LR
    U["Load generator"] --> A["Checkout API"]
    A --> B["OpenTelemetry SDK"]
    B --> C["OTLP"]
    C --> D["Jaeger v2 receiver/pipeline"]
    D --> E[("Trace storage")]
    E --> F["Jaeger Query/UI"]
    A --> G["Product service"]
    A --> H["Inventory service"]
    A --> I[("Development database")]
    G --> B
    H --> B
    I --> B
~~~

In an actual deployment, applications may send OTLP directly to Jaeger v2 or through an OpenTelemetry Collector gateway. Receiver, exporter, storage, and query configurations depend on your Jaeger v2 release and backend. This lab assumes an OTLP endpoint is already running and Jaeger Query/UI is accessible.

## 2. Preparing the Environment and Data

### 2.1. Required Components

- A Java application or demo service exposing an HTTP endpoint.
- OpenTelemetry SDK or Java agent compatible with the application.
- OTLP exporter using gRPC or HTTP/protobuf.
- Jaeger v2 configured with an OTLP receiver and storage.
- A development database capable of running test queries.
- Two mock dependencies for product and inventory, or two test endpoints.
- A load/request tool such as `curl`, `k6`, `JMeter`, or a test harness.

Not all components need to run in the same pod. What matters is that the application can send OTLP to the right endpoint, dependencies are instrumented, and Jaeger can query traces.

### 2.2. Verifying the OTLP Endpoint

Example environment variables for OTLP/gRPC:

~~~bash
OTEL_SERVICE_NAME=checkout-lab
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-gateway.observability.svc.cluster.local:4317
OTEL_TRACES_SAMPLER=always_on
~~~

If sending directly to Jaeger v2, replace the hostname with your deployment's Service and receiver port. For OTLP/HTTP, configure the protocol and endpoint to match the HTTP receiver; do not point an HTTP client at a gRPC endpoint.

In this lab, use always-on sampling so missing traces are not mistaken for instrumentation failures. When moving to a real environment, sampling policies must be chosen based on throughput, cost, and investigation needs.

### 2.3. Checking Jaeger Before Running Workloads

1. Verify the Jaeger v2 pod is Ready.
2. Check that the OTLP receiver is bound to the expected protocol/port.
3. Confirm the Service has Ready endpoints.
4. Check that the Collector/Jaeger pipeline wires the receiver and exporter properly.
5. Verify the storage backend is healthy.
6. Open Jaeger UI/Query and verify a test trace can be queried.
7. Check internal telemetry or logs for receiver refusals or exporter failures.

A Ready pod or open port is only a prerequisite. Send a canary trace with a known `TraceId` and confirm it is queryable before running the lab.

### 2.4. Naming Conventions

Use stable names for easy filtering:

| Component | Example name |
|---|---|
| Service | `checkout-lab` |
| Root operation | `POST /checkout` |
| Database operation | `SELECT products` |
| Repeated dependency | `GET /products/{productId}` |
| Parallel operation | `checkout.enrich.parallel` |
| Test scenario | `scenario=slow-query, repeated-call, parallel` |
| Build/version | `lab.version` |

Do not include emails, tokens, session IDs, or real customer data in span attributes. Use synthetic order IDs or random canary markers only if policy permits; ideally use scenario names and controlled test data.

## 3. Designing Spans for a Checkout Request

Each request should have a root span and child spans representing dependency calls. Span names must be stable—avoid embedding dynamic values such as user IDs or full URLs in span names.

Example target span tree:

~~~text
POST /checkout                         [root]
  ├── checkout.load-cart
  ├── SELECT products                  [db client]
  ├── GET /products/{productId}        [http client]
  ├── GET /inventory/{sku}             [http client]
  ├── checkout.enrich.parallel
  │     ├── catalog.lookup             [async child]
  │     └── inventory.check            [async child]
  └── checkout.persist
~~~

This is an illustrative tree for a request with multiple branches. Span names and creation behavior depend on instrumentation. If database or HTTP clients are auto-instrumented, avoid adding redundant custom spans around the exact same operation without a clear purpose.

### 3.1. Root Span

The root span should describe the operation at the service boundary, such as the HTTP server span created by framework instrumentation. If the framework already creates a server span, do not create a second root span for the same request. Instead, add custom child spans for business steps that are not auto-instrumented.

Useful attributes:

- `http.request.method`
- `http.route` as a route template
- `http.response.status_code`
- `service.name` on Resource
- `deployment.environment.name`
- `lab.scenario`
- standardized `error.type` or outcome

Do not attach raw request bodies, `Authorization` headers, cookies, or personal data.

### 3.2. Database Spans

Database client instrumentation typically creates spans containing database system, operation, and metadata. In this lab, distinguish between:

- Time spent by the application preparing the query.
- Time waiting for the connection pool.
- Time sending the request and waiting on the database.
- Time spent by the database executing.
- Time spent by the application reading and mapping results.

Not all instrumentation separates these phases. If only a single client span exists, its duration covers the instrumented client operation; distinguishing pool wait from server execution requires additional metrics or database telemetry.

### 3.3. HTTP Client Spans

Each dependency call should produce a client span. If the target service is also instrumented and receives trace context, it creates a server span with the same `TraceId`. This lets you compare client and server durations to determine how much time belongs to network/proxy versus target service processing.

If you see only a client span with no server span, check context propagation, target service instrumentation, and sampling. Do not automatically assume a network failure.

### 3.4. Async Child Spans

Tasks executing on an executor or thread pool must carry OpenTelemetry context from the calling thread to the worker thread. Otherwise, spans created in the worker may become new root traces or lack the expected parent relationship.

Use the SDK/instrumentation's context propagation API or supported executor wrappers. Do not store `TraceId` in a global variable to link spans; that fails under concurrency.

## 4. Scenario A: Reproducing a Slow Database Query

The objective is to generate a database operation with higher latency than baseline, then locate where it sits in the trace.

### 4.1. Baseline

Before introducing intentional delay, run the same query against small data with an appropriately indexed filter. Record:

- Root span duration.
- Database client span duration.
- Number of rows returned.
- Query plan or execution statistics on the database.
- Connection pool wait/usage.
- Database CPU and I/O.
- Time spent in other business steps.

Save a baseline trace for comparison. Run multiple times to avoid drawing conclusions from a single sample.

### 4.2. Creating Delay in the Development Database

With a PostgreSQL development database, you can run a query with an intentional delay:

~~~sql
SELECT pg_sleep(0.8);
~~~

This command pauses the session for about 0.8 seconds. Run it only on the lab database, with bounded duration and call count. Never deploy this query to production or an endpoint open to arbitrary user calls.

If using another database, choose a delay mechanism supported in test environments. Do not generate heavy load or lock real tables to simulate slowness.

### 4.3. Creating a Test Endpoint

Example endpoint calling a repository method:

~~~java
@GetMapping("/lab/slow-query")
public CheckoutResult slowQuery() {
    return checkoutService.runSlowQueryScenario();
}
~~~

The service can open a custom span around the business step while database client instrumentation creates the query span:

~~~java
public CheckoutResult runSlowQueryScenario() {
    Span span = tracer.spanBuilder("checkout.database.lookup").startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("lab.scenario", "slow-query");
        ProductRecord product = repository.runControlledDelayQuery();
        span.setAttribute("result.count", 1);
        return new CheckoutResult(product.id());
    } catch (RuntimeException error) {
        span.setAttribute("error.type", error.getClass().getSimpleName());
        span.setStatus(StatusCode.ERROR, "Database lookup failed");
        throw error;
    } finally {
        span.end();
    }
}
~~~

This is an illustrative example. If the repository call is already auto-instrumented, wrapping it in a custom span separates the business step from the database client span. Do not write SQL containing literals or sensitive data into attributes.

### 4.4. Sending Workload

Call the endpoint a controlled number of times:

~~~bash
for i in 1 2 3 4 5; do
  curl -sS http://localhost:8080/lab/slow-query
done
~~~

Record timestamps and `TraceId` values if the test harness exposes them via response headers or safe log correlation. Wait for the exporter batch and Jaeger Query to update.

### 4.5. Analyzing the Trace in Jaeger

Search for service `checkout-lab`, operation `POST /lab/slow-query` or scenario `slow-query`. Open a trace and inspect:

1. When the root span starts and ends.
2. Whether the database client span sits inside the root span.
3. Whether the database span duration is unusually large.
4. Whether connection pool waits or retries are instrumented.
5. Whether other child spans run sequentially after the query.
6. Whether status/error attributes indicate a query failure or timeout.
7. Whether the trace is truncated due to sampling or missing instrumentation.

If the database span accounts for nearly the entire root duration, the database operation is the primary candidate. If the database span is short while the root span is long, look for uninstrumented code gaps, application locks, thread scheduling delays, or another dependency.

### 4.6. Reading Durations Correctly

Example:

| Span | Duration |
|---|---:|
| `POST /lab/slow-query` | 920 ms |
| `checkout.database.lookup` | 890 ms |
| `SELECT products` | 820 ms |
| `checkout.map-result` | 12 ms |

The database query takes most of the request time. However, do not mechanically sum all span durations: nested spans already include the duration of their child spans. Adding root + child double-counts time.

When a client span and a server/database span represent two sides of the same operation, they can overlap. Identify span boundaries before summing.

### 4.7. Confirming the Root Cause with Additional Data

A trace shows which operation is slow, but does not always prove the root cause. Cross-check:

- Query plan.
- Index usage.
- Database wait events.
- Connection pool saturation.
- Lock waits.
- Database CPU/I/O.
- Network latency.
- Retry/timeout logs.

Then rerun the baseline to confirm improvements. Do not conclude "missing index" merely because a database span is long; delay can come from locks, pool waits, server overload, or the network.

## 5. Scenario B: Reproducing Repeated / N+1 Calls

N+1 happens when an application fetches a list with one query, then issues an extra query or HTTP request for each element. With N elements, total calls can reach 1 + N. Each individual call may be fast, but repeated overhead inflates total latency and dependency load.

### 5.1. Sample Workload

Suppose an endpoint loads an order and a list of 10 products:

1. Query the list of line items.
2. For each item, call the product service to fetch name/metadata.
3. For each item, call the inventory service to check stock.
4. Combine results and return the response.

If each item triggers a separate HTTP call, the trace contains many similar client spans.

~~~mermaid
flowchart TD
    A["GET /lab/repeated-calls"] --> B["Load 10 line items"]
    B --> C1["GET product/1"]
    B --> C2["GET product/2"]
    B --> C3["GET product/3"]
    B --> CN["... product/N"]
    C1 --> D["Assemble response"]
    C2 --> D
    C3 --> D
    CN --> D
~~~

### 5.2. Illustrative N+1 Code

~~~java
public List<ProductView> loadProductsOneByOne(List<Long> productIds) {
    List<ProductView> result = new ArrayList<>();

    for (Long productId : productIds) {
        ProductView product = productClient.getProduct(productId);
        result.add(product);
    }

    return result;
}
~~~

With 10 product IDs, the method makes 10 calls. With HTTP client instrumentation, each call can appear as a client span. If the target service is also instrumented, each client span links to a corresponding server span.

### 5.3. Running Tests with Fixed Item Counts

Test with 5, 10, and 20 items in separate runs. Record:

- Item count.
- Client span count.
- Server span count if downstream is instrumented.
- Total root duration.
- Total dependency span duration.
- Actual request count from access logs/metrics.
- Error rate and retry count.

Keep response sizes and data consistent for fair comparisons. Do not use production dependencies; use a mock server or rate-limited staging service.

### 5.4. Spotting N+1 Signs in Jaeger

In the trace, look for many spans with the same operation name and same peer/service, differing mainly in timing or non-sensitive attributes. Indicators:

- Many identical `GET` requests under the same root trace.
- Client span count scaling nearly linearly with item count.
- Sequential calls stretching root duration by the sum of individual call latencies.
- Repeated calls to the same dependency with different keys.
- Many similar database `SELECT` queries per row.

Group by `service.name`, span name, `peer.service`, and operation attributes. Avoid putting real product IDs into span names or metric labels.

### 5.5. Distinguishing Necessary Loops from N+1

Multiple calls are not automatically a bug. A request may genuinely need several distinct dependency calls. N+1 refers to a repetitive pattern replaceable by batching, fetching/joining, caching, or a bulk endpoint.

Inspect business logic and request counts. A single trace showing many spans is insufficient to diagnose N+1 without knowing the item count and expected behavior.

### 5.6. Fixing with a Batch API

Instead of calling per product, call a bulk endpoint:

~~~java
public List<ProductView> loadProductsInBatch(List<Long> productIds) {
    return productClient.getProducts(productIds);
}
~~~

Or use an appropriate database query to fetch all required data at once. After the change, dependency span count should drop significantly while preserving response semantics and consistency.

### 5.7. Before and After Comparison

| Metric | N+1 | Batch |
|---|---:|---:|
| Product item count | 10 | 10 |
| HTTP client calls | 10 | 1 |
| Client span count | About 10 | About 1 |
| Root duration | Depends on sum/overlap of calls | Usually lower |
| Dependency request rate | Higher | Lower |
| Payload per request | Small | Larger |

These are illustrative expected outcomes, not guaranteed measurements. Batching can increase payload size or single-request processing time; measure actual behavior.

## 6. Scenario C: Reproducing Parallel Tasks

A request can launch multiple independent tasks, such as checking inventory, fetching promotions, and loading shipping info. Tasks can run concurrently using thread pools, `CompletableFuture`, or reactive runtimes.

What matters is observing the request's actual wall-clock duration and span relationships. Under parallel execution, the sum of child span durations can exceed the root span duration because their intervals overlap.

### 6.1. Timeline Diagram

Suppose a request runs two tasks in parallel:

~~~text
Request root:       |---------------------- 500 ms ----------------------|
Catalog task:       |------------------ 380 ms ----------------|
Inventory task:    |--------------------- 430 ms -------------------|
Finalize:                                                   |-- 50 ms --|
~~~

Root duration roughly equals the longest branch plus sequential steps, not 380 + 430 + 50 when the first two branches execute concurrently.

### 6.2. CompletableFuture Code

~~~java
public CheckoutEnrichment enrichInParallel(Order order) {
    CompletableFuture<CatalogData> catalogFuture =
        CompletableFuture.supplyAsync(
            () -> catalogClient.lookup(order.productIds()),
            executor
        );

    CompletableFuture<InventoryData> inventoryFuture =
        CompletableFuture.supplyAsync(
            () -> inventoryClient.check(order.productIds()),
            executor
        );

    CatalogData catalog = catalogFuture.join();
    InventoryData inventory = inventoryFuture.join();

    return new CheckoutEnrichment(catalog, inventory);
}
~~~

This illustrates a parallel flow. Ensure OpenTelemetry context propagates across `executor`. Frameworks or instrumentation may propagate context automatically; if using a custom executor, check wrapper/context propagation support for your SDK.

### 6.3. Context Propagation Across Executors

If context is not propagated, spans inside async tasks may lack the proper parent. The general pattern is to capture context before submitting and activate it inside the worker:

~~~java
Context parentContext = Context.current();

CompletableFuture<CatalogData> catalogFuture =
    CompletableFuture.supplyAsync(
        () -> {
            try (Scope scope = parentContext.makeCurrent()) {
                Span span = tracer.spanBuilder("catalog.lookup").startSpan();
                try (Scope childScope = span.makeCurrent()) {
                    return catalogClient.lookup(order.productIds());
                } catch (RuntimeException error) {
                    span.setStatus(StatusCode.ERROR, "Catalog lookup failed");
                    throw error;
                } finally {
                    span.end();
                }
            }
        },
        executor
    );
~~~

This snippet demonstrates activating context in a worker. In real applications, use appropriate executor instrumentation/wrappers to avoid boilerplate and guarantee scopes are closed properly. Never share a single static `Context` across multiple requests.

### 6.4. Reading Parallel Traces in Jaeger

Check:

1. Do both child spans share the root's `TraceId`?
2. Is the parent span the operation that launched the branches?
3. Do the start/end times of the two branches overlap?
4. Does the root span wait for both futures to complete?
5. Which branch finishes later and holds the critical path?
6. Is there thread pool queue delay or worker starvation?
7. Did one branch retry or time out, delaying the root?

If async spans appear as separate traces, inspect context propagation before concluding a dependency broke the trace.

### 6.5. Do Not Sum Parallel Branch Durations

Suppose:

| Span | Duration |
|---|---:|
| Root request | 500 ms |
| Catalog task | 380 ms |
| Inventory task | 430 ms |
| Finalize | 50 ms |

The first two child spans may overlap by 350 ms. The sum 380 + 430 + 50 = 860 ms is not the request's wall-clock latency. The critical path is roughly the longest branch plus sequential work after joining, along with any wait gaps.

The waterfall helps identify overlap. However, calculating the exact critical path requires understanding actual dependencies and uninstrumented wait gaps. Do not assume the longest span duration is always on the critical path if that operation does not block root completion.

## 7. Creating a Combined Endpoint for All Three Scenarios

You can expose separate test endpoints per scenario or one endpoint selecting the scenario via a bounded query parameter. Example:

~~~java
@GetMapping("/lab/checkout")
public CheckoutResponse checkout(
    @RequestParam String scenario,
    @RequestParam(defaultValue = "5") int items
) {
    return switch (scenario) {
        case "slow-query" -> service.runSlowQuery();
        case "repeated-call" -> service.runRepeatedCalls(items);
        case "parallel" -> service.runParallelTasks();
        default -> throw new IllegalArgumentException("Unsupported lab scenario");
    };
}
~~~

In real environments, validate `scenario` and cap `items`. Do not allow callers to pick arbitrary delays, query counts, or unbounded concurrency. This endpoint should only be enabled in lab/test or staging profiles.

### 7.1. Attributes per Scenario

Add low-cardinality attributes:

| Attribute | Example value | Purpose |
|---|---|---|
| `lab.scenario` | `slow-query` | Filter traces by scenario |
| `lab.item_count` | `10` | Measure workload scale |
| `checkout.outcome` | `success`/`error` | Classify result |
| `dependency.kind` | `database`/`http` | Group dependency type |
| `async.mode` | `parallel` | Identify execution mode |
| `lab.version` | `v1` | Compare runs |

Add only attributes needed for the exercise. Avoid recording order payloads, customer data, or real IDs.

## 8. Running Controlled Workloads

### 8.1. Running Each Scenario Separately

Example:

~~~bash
curl -sS "http://localhost:8080/lab/checkout?scenario=slow-query"
curl -sS "http://localhost:8080/lab/checkout?scenario=repeated-call&items=10"
curl -sS "http://localhost:8080/lab/checkout?scenario=parallel"
~~~

Each request generates a trace. Save the `TraceId` if the test system returns it via a response header or safe log correlation. Do not use sensitive business IDs as correlation fields.

### 8.2. Repeating for a Baseline

Run each scenario multiple times with small, steady counts. Record median, p95, and duration distribution rather than relying on one trace. Avoid running all scenarios concurrently at the start since they can compete for CPU, database connections, and thread pools, making results harder to interpret.

### 8.3. Adding Concurrent Load After Establishing a Baseline

After understanding each scenario's behavior, run a low-concurrency workload in staging. Monitor:

- Request rate and error rate.
- Root span duration p50/p95.
- Database span duration.
- HTTP client span count per request.
- Thread pool active/queue/rejected counts.
- Connection pool active/pending counts.
- Receiver accepted/refused spans.
- Exporter sent/failed spans and queue.
- Jaeger storage write/query health.

Do not push concurrency past capacity just to produce dramatic charts. Set time limits and stop thresholds for tests.

## 9. Finding and Comparing Traces in Jaeger

### 9.1. Searching by Service and Operation

In the Jaeger UI, select service `checkout-lab`, the corresponding operation, and a time range covering the workload. If you already have a `TraceId`, query directly by ID to avoid confusion with other requests.

Use attribute `lab.scenario` if the Query API/UI supports filtering by it. Field names and search capabilities depend on the storage backend, index mappings, and Jaeger release.

### 9.2. Comparing the Three Waterfalls

**Slow query:** a single long database span dominates the root duration.

**Repeated calls:** many similar client spans, typically scaling with item count; when sequential, they form a chain extending the root.

**Parallel tasks:** child spans have overlapping intervals; the root waits for the slowest branch before continuing.

Inspect each span for:

- Service and operation.
- Start time and duration.
- Parent/child relationship.
- Span kind (`SERVER`, `CLIENT`, `INTERNAL`, `PRODUCER`, `CONSUMER` if present).
- Status and error attributes.
- Peer/service dependency.
- Events and links.
- Resource attributes.

Do not rely solely on UI colors; rely on `TraceId`, the span tree, and timestamps.

### 9.3. Comparing Metrics

Create a results table for each scenario:

| Scenario | Root p50 | Root p95 | Dependency spans/request | Notes |
|---|---:|---:|---:|---|
| `slow-query` | Measure actual | Measure actual | Count from trace | How much does the DB span account for? |
| `repeated-call` | Measure actual | Measure actual | Scales with item count? | Is N+1 present? |
| `parallel` | Measure actual | Measure actual | Number of parallel branches | Which branch does root wait on? |

Do not fill in assumed numbers as experimental results. Record measured values along with environment, version, sampling policy, dataset, and run timestamp.

## 10. Critical Path Analysis

The critical path is the chain of operations and waits that determines request completion time. In a sequential request, consecutive spans can contribute directly to root latency. In a parallel request, the slowest branch typically determines when the join completes.

### 10.1. Reading Rules

- Child spans nested inside a parent span do not add their duration on top of the root.
- Two sibling spans can overlap if executing in parallel.
- A client span and server span for the same RPC can represent two sides of the same activity.
- Gaps between spans may indicate uninstrumented code, queue waits, or scheduling delays.
- A long span is not necessarily the bottleneck if it does not sit on a dependency path blocking the response.
- Sampling can cause certain traces or spans not to be recorded, leaving waterfalls incomplete.

### 10.2. Sequential vs. Parallel Examples

Sequential:

~~~text
root  [---------------------------------------]
db       [----------]
http                 [-------------]
persist                            [------]
~~~

Parallel:

~~~text
root  [---------------------------------------]
catalog   [-------------------]
inventory [----------------------]
finalize                         [------]
~~~

In the parallel example, `finalize` starts only after both futures complete. The `inventory` branch is longer and likely sits on the critical path, though you must still verify in code that both branches are joined and no other blocking operation exists.

### 10.3. Pinpointing Where to Optimize

- If the database span is long: inspect query plans, indexes, locks, connection pool, and I/O.
- If there are many repeated HTTP calls: consider a batch endpoint, join, cache, or request coalescing.
- If a parallel task is slow: inspect the slowest branch, downstream latency, thread pool, and queues.
- If the root is long with no matching child spans: add instrumentation to unobserved code sections.
- If a client span is significantly longer than its server span: inspect network, proxy, queueing, connection setup, and client-side waits.

## 11. Distinguishing Instrumentation Bugs from System Faults

An incomplete trace does not automatically prove a service is failing. Use these checks:

| Symptom | Possibility | How to verify |
|---|---|---|
| No traces visible | SDK not exporting, sampling drop, or receiver not receiving | Check SDK logs, sampling, and receiver metrics |
| Root exists but DB span missing | DB client uninstrumented or instrumentation disabled | Check agent/SDK instrumentation and query path |
| Client span exists, server span missing | Target service uninstrumented or context not propagated | Check W3C `traceparent` and downstream SDK |
| Async spans become separate traces | Context not passed through executor | Check parent `SpanContext`/`TraceId` |
| Spans appear missing attributes | Attribute limits, sanitizer, or instrumentation schema | Inspect payload and processors |
| Trace cut off mid-flight | Sampling, exporter failure, or process shutdown | Check sampling and exporter/queue metrics |
| Unusual durations | Clock skew, instrumentation boundaries, or overlap | Check timestamps, clock sync, and span semantics |

### 11.1. Context Propagation

For HTTP, verify `traceparent` is injected into outbound requests and extracted at the receiving service. For async tasks within the same process, verify the current context is captured and activated inside the worker. For messaging, verify producer/consumer propagation per the corresponding instrumentation.

Do not generate a new `TraceId` per service if you want to preserve a distributed trace. Also never reuse a static `TraceId` across multiple requests; that breaks trace isolation.

### 11.2. Sampling

In the initial lab, keep sampling high or always-on for easy observation. When enabling ratio or tail sampling, document the policy alongside results. If a trace does not appear, check sampling decisions before blaming receiver/exporter data loss.

### 11.3. Clocks and Timestamps

Spans across multiple pods can suffer from clock skew. Synchronize node clocks using cluster time-sync mechanisms. When timestamps appear nonsensical or a child seems to start before its parent, check clock sync and propagation before interpreting the waterfall.

## 12. Monitoring the Jaeger v2 Pipeline During the Lab

While running workloads, monitor these boundaries:

- Receiver accepted/refused spans.
- Processor accepted/dropped/refused spans if the component emits metrics.
- Exporter sent/send_failed/enqueue_failed spans.
- Exporter queue size/capacity.
- Process memory/CPU/restarts.
- Storage write latency/errors.
- Query latency/errors.

Exact metric names depend on the Jaeger v2 release and Collector distribution. Verify the internal telemetry endpoint and actual metric names before building dashboards. Receiver `accepted` is not proof storage has written data; exporter `sent` also reflects only the immediate exporter destination.

Running the lab with always-on sampling and no filter processors makes span counts easier to reconcile across stages. Even then, batching, retries, queues, and multiple exporters keep counters from incrementing simultaneously. Wait for full scrape/export intervals and compare within the same pipeline and units.

## 13. Multi-Round Integrated Exercise

### Round 1: Baseline

1. Start the application and verify the OTLP connection.
2. Send a normal checkout request.
3. Locate the trace in Jaeger.
4. Record root duration, span count, and service dependencies.
5. Verify parent/child links and `TraceId`.

Expected result: a complete trace with a root server span and instrumented dependency spans.

### Round 2: Slow Query

1. Run the `slow-query` endpoint against the development database.
2. Send 5 separate requests.
3. Find each trace using the scenario attribute or operation.
4. Measure database span duration and root duration.
5. Cross-check query plan/DB metrics.
6. Disable the delay and rerun the baseline.

Expected result: the database span grows noticeably in the slow scenario and drops once the delay is removed. Do not use this result to conclude every slow query stems from database execution.

### Round 3: Repeated Calls

1. Call the endpoint with 5 items.
2. Count HTTP client spans.
3. Repeat with 10 and 20 items.
4. Compare call counts and root durations.
5. Replace the implementation with a batch call.
6. Rerun the same dataset and compare.

Expected result: call counts in the loop version scale with item count; batching reduces call counts. If duration does not drop, inspect payload size, server processing, and network.

### Round 4: Parallel Tasks

1. Call the `parallel` endpoint.
2. Verify child spans share the same `TraceId`.
3. Verify the two branches overlap in the waterfall.
4. Record each branch duration and root duration.
5. Intentionally slow down one branch in staging.
6. Observe root latency tracking the slow branch.
7. Restore normal latency.

Expected result: the root waits for required branches to complete; summed child durations may exceed root duration due to overlap.

### Round 5: Context Propagation Fault

1. Disable context propagation for the executor in an isolated test branch.
2. Run the `parallel` scenario.
3. Observe spans splitting into separate traces or losing their parent.
4. Re-enable context propagation.
5. Rerun and verify matching `TraceId`/parent relationships.

Perform this only in a test branch. Never ship a configuration that intentionally breaks propagation to production.

### Round 6: Pipeline Failure Observation

In staging, make the receiver or exporter temporarily unavailable in a bounded test scenario. Observe accepted/refused, `send_failed`, queue metrics, and pod events. Restore the endpoint and verify the backlog drains and canary traces become queryable.

Never inject faults into production just to complete an exercise. Document the metrics and logs proving which stage failed.

## 14. Result Report Template

Use this template to record lab findings:

~~~text
Environment:
- Jaeger version:
- OpenTelemetry SDK/agent version:
- Collector version (if separate):
- Storage backend:
- OTLP protocol/endpoint:
- Sampling policy:
- Application build:

Scenario:
- slow-query / repeated-call / parallel

Workload:
- Request count:
- Item count:
- Concurrency:
- Test duration:

Trace evidence:
- TraceId:
- Root operation:
- Root duration:
- Child span count:
- Longest dependency span:
- Overlapping spans:
- Missing spans or context issues:

Pipeline evidence:
- Receiver accepted/refused:
- Processor outcomes:
- Exporter sent/failed:
- Queue high-water mark:
- Storage/query result:

Finding:
- Observed bottleneck:
- Evidence:
- Proposed change:
- Expected trade-off:

Retest:
- Before:
- After:
- Regression checks:
~~~

Do not put credentials, raw request payloads, or personal data in reports. Test `TraceId` values may be included if policy permits and the report is stored in an access-controlled internal system.

## 15. Post-Lab Analysis Questions

1. Why does a long database span not always prove the database engine is executing the query slowly?
2. If root duration is 500 ms and two parallel child spans take 380 ms and 430 ms respectively, why is total child duration greater than root duration?
3. How do you distinguish N+1 from a valid request that makes multiple dependency calls?
4. When only a client span exists without a server span, which layers need to be checked?
5. Why can async spans appear as separate traces even though the code ran within the same request?
6. How does always-on sampling help when establishing a lab baseline?
7. If receiver `accepted` increases but Jaeger Query finds no traces, what could be the causes?
8. Which metrics are needed to determine if the exporter queue is congested?
9. Why should raw URLs, user IDs, or SQL literals not be placed in span names/attributes?
10. After replacing N+1 with batching, what trade-offs besides latency should be checked?

## 16. Safe and Repeatable Practice Principles

- Run delay queries and fault injection only against test databases/services.
- Bound request count, item count, concurrency, and test duration.
- Use synthetic data; never put credentials or PII into spans.
- Use stable route templates and operation names.
- Define sampling policies explicitly and record them in results.
- Verify OTLP receiver, exporter, and storage before analyzing traces.
- Do not mechanically sum durations of nested or parallel spans.
- Use `TraceId` to correlate a single request across services.
- Verify context propagation across HTTP, executors, and messaging.
- Combine traces with database metrics, application metrics, and logs.
- Apply optimization changes one step at a time and rerun the same workload.
- Record baseline, p50/p95, call counts, and post-change results.
- Do not treat a single trace as proof for the entire system.
- Restore test configurations and clean up test data upon completion.

## 17. Completion Checklist

- [ ] Jaeger v2 receives OTLP and canary traces are queryable.
- [ ] The application has a root server span and appropriate service/resource attributes.
- [ ] Database client spans appear and operations can be identified.
- [ ] Slow query is reproduced in the test environment.
- [ ] The database span's contribution to root latency is identified.
- [ ] Repeated/N+1 calls are reproduced across item counts.
- [ ] Client spans are counted and compared before/after batching.
- [ ] Two tasks running in parallel are reproduced.
- [ ] Async spans are confirmed to share `TraceId` and parent relationships.
- [ ] Overlap is observed on the Jaeger waterfall.
- [ ] Wall-clock duration is distinguished from summed child span durations.
- [ ] Critical path and slowest branch are identified.
- [ ] Sampling, receiver/exporter, and storage are checked when traces are missing.
- [ ] Baseline and retest results are documented.
- [ ] Test configuration is restored and no workloads/fault injections remain running.

## References

- [Jaeger documentation](https://www.jaegertracing.io/docs/)
- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [OpenTelemetry — Trace API and SDK](https://opentelemetry.io/docs/specs/otel/trace/)
- [OpenTelemetry — Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [OpenTelemetry — Java instrumentation](https://opentelemetry.io/docs/languages/java/)
- [OpenTelemetry Protocol — OTLP](https://opentelemetry.io/docs/specs/otlp/)
- [OpenTelemetry — Trace semantic conventions](https://opentelemetry.io/docs/specs/semconv/general/trace/)
- [OpenTelemetry Collector — Internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)
- [PostgreSQL — pg_sleep](https://www.postgresql.org/docs/current/functions-datetime.html)
