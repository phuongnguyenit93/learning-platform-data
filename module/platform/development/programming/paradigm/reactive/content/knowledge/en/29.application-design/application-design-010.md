# Incremental Migration and Criteria for Evaluating Suitability

In the **Application Design** chapter, this lesson explains how to migrate an existing system to a reactive architecture incrementally and how to decide which parts actually warrant migration. A system does not need a full rewrite all at once. You can start with one business flow that offers clear benefits, establish boundaries with the rest of the system, and expand only when operational metrics confirm the gains.

This lesson belongs to the **REACTIVE_PROGRAMMING** module. The module's guidance states: "Learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and the backpressure mechanism of Reactive Streams. Practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem." Therefore, migration decisions must examine the Publisher–Subscriber model, backpressure, schedulers, errors, transactions, and testability across the entire data path.

## 1. Migrating to reactive means changing the execution model

In an imperative application, a request typically calls a function, waits for it to return, and proceeds to the next step. When a synchronous I/O call waits on a database or HTTP service, the thread executing the call is held for the entire wait.

In a reactive application, steps are represented as publishers. When I/O is supported asynchronously from driver to adapter, threads do not have to sit idle waiting for results. Subscribers receive signals when data is ready; demand and cancellation can travel through the pipeline.

The key point is that the execution model changes across the entire path. Simply changing a signature from `Order` to `Mono<Order>` does not turn a JDBC call or synchronous SDK into non-blocking I/O.

The following still runs synchronous I/O during publisher assembly:

```java
Mono<Order> order =
    Mono.just(jdbcRepository.findById(orderId));
```

If `findById` blocks, the call already holds the thread before `Mono.just` is even created. The way to isolate legacy operations is to defer the call and schedule it on a scheduler meant for blocking work:

```java
Mono<Order> order =
    Mono.fromCallable(() -> jdbcRepository.findById(orderId))
        .subscribeOn(Schedulers.boundedElastic());
```

This protects the event loop from directly waiting on JDBC, yet JDBC itself remains blocking. During migration, document this boundary clearly so the team knows which parts are genuinely reactive and which are merely isolated.

## 2. When is reactive a good fit?

Reactive tends to pay off when an application must hold many concurrent I/O operations, process continuous data streams, or coordinate asynchronous sources with backpressure. It can also help control resources when downstream slows down, provided every connector and pipeline respects demand or applies an explicit buffering policy.

Favorable signs:

- Many concurrent requests spend most of their time waiting on databases, HTTP services, message brokers, or object storage.
- Long-lived data flows exist, such as event streams, SSE, or message processing.
- Concurrent tasks and prefetched data quantities need tight bounds.
- Key drivers and libraries offer genuine reactive or asynchronous APIs.
- The team can operate, debug, and test publishers, schedulers, cancellation, and Context.

Reactive may not deliver proportional value if:

- The application is small, lightly loaded, and mostly CPU-bound.
- The ecosystem depends heavily on blocking libraries that cannot be replaced or safely isolated.
- Business flows are simple with low I/O concurrency, and the imperative model already meets SLOs.
- The team lacks observability for event loops, schedulers, backpressure, and asynchronous errors.
- The cost of maintaining two programming models outweighs measurable benefits.

Do not adopt reactive merely because it uses fewer threads or because an endpoint can return a `Flux`. Identify concrete bottlenecks first, such as threads blocked waiting on I/O, unbounded buffer growth, or low-latency streaming requirements.

## 3. Evaluate the entire path, not a single layer in isolation

A request usually traverses several components:

```mermaid
flowchart LR
    A["HTTP endpoint"] --> B["Application service"]
    B --> C["Repository / HTTP client"]
    C --> D["Driver or adapter"]
    D --> E["Database / external service"]
    E --> D --> C --> B --> A
```

To assess suitability, check every hop along the path:

| Hop | Question to Answer |
|---|---|
| HTTP server | Does the server support the needed non-blocking and streaming model? |
| Service | Can publishers be composed with operators without calling `subscribe` internally? |
| Database | Is the driver R2DBC/reactive or blocking JDBC? |
| HTTP client | Does the client use genuine async I/O or merely wrap a synchronous API? |
| Message broker | Does the connector support demand, pause/resume, or prefetch bounds? |
| Files and SDKs | Are asynchronous APIs available or must blocking be isolated? |
| Serialization | Do codecs stream and apply appropriate buffer limits? |
| Operations | Are metrics in place for queues, pools, event loops, cancellation, and latency? |

A single blocking hop in a flow can negate most benefits if it runs on the event loop or creates unbounded queues. Conversely, a hybrid application can still be effective if blocking segments are clearly isolated, bounded, and monitored.

## 4. Start with one vertical slice

Pick one complete business flow with measurable inputs and outcomes. For example, an endpoint that reads order status and calls a customer service can serve as the first slice.

The slice should include the parts needed to validate benefits:

1. Endpoint or handler receiving the request.
2. Service combining data.
3. Database or HTTP client used in that flow.
4. Error mapping, timeouts, and cancellation.
5. Metrics and tests across real boundaries.

Do not convert one small helper to return `Mono` and conclude the architecture improved. Benefits can only be evaluated when a real flow runs through the adapters and resources that requests actually use.

A good slice is small enough to roll back or compare easily, yet complete enough to measure latency, throughput, thread counts, connection usage, and error rates.

## 5. Keep clear boundaries between imperative and reactive

During transition, an imperative service may call a reactive adapter, or a reactive endpoint may have to use a legacy adapter. Establish explicit boundaries so each side knows who owns subscriptions and how errors propagate.

A reactive interface can return a publisher:

```java
public interface CustomerLookup {
    Mono<Customer> findById(String customerId);
}
```

Adapter using a reactive client:

```java
@Component
final class ReactiveCustomerLookup implements CustomerLookup {

    private final WebClient webClient;

    ReactiveCustomerLookup(WebClient webClient) {
        this.webClient = webClient;
    }

    @Override
    public Mono<Customer> findById(String customerId) {
        return webClient.get()
            .uri("/customers/{id}", customerId)
            .retrieve()
            .bodyToMono(Customer.class);
    }
}
```

The service chains publishers with `flatMap`:

```java
Mono<OrderView> loadOrder(String orderId) {
    return orderRepository.findById(orderId)
        .flatMap(order ->
            customerLookup.findById(order.customerId())
                .map(customer -> OrderView.from(order, customer))
        );
}
```

Do not call `subscribe()` inside an adapter or service to "trigger" work and return another publisher. Return the publisher to the caller so one subscription manages results, errors, and cancellation end to end.

If an imperative API must be exposed to legacy callers, build an adapter at the edge and define clearly where waiting is permitted. Never let `block()` calls leak into reactive services or event loops.

## 6. Isolate blocking parts during transition

Not every library has a reactive version. Blocking components can remain during migration if isolated at the right spot:

```java
Mono<LegacyCustomer> findLegacyCustomer(String id) {
    return Mono.fromCallable(() ->
        legacyCustomerClient.fetch(id)
    )
    .subscribeOn(Schedulers.boundedElastic());
}
```

Key principles:

- Use `fromCallable` or `defer` so calls occur only upon subscription.
- Offload only the necessary blocking portion to an appropriate scheduler.
- Do not push the entire pipeline onto bounded elastic if only one legacy call needs isolation.
- Bound concurrency and monitor queues, wait times, and timeouts.
- Plan to replace the adapter once benefits and technical conditions permit.

`boundedElastic` prevents blocking operations from holding the event loop, but it does not make them non-blocking. If load exceeds the scheduler's thread and queue capacity, requests can still wait or be rejected. Configure client timeouts and appropriate overload policies.

## 7. Sequence migration by dependency risk

A practical roadmap can proceed as follows:

| Phase | Work | Criteria to Expand |
|---|---|---|
| 1. Baseline | Measure load, latency, threads, pools, and errors of the current system | Pre-migration metrics recorded |
| 2. Choose slice | Select an endpoint or flow with clear benefits and controlled scope | Success and rollback criteria defined |
| 3. Reactive at the edge | Migrate endpoints/clients or independent adapters | HTTP and error contracts tested |
| 4. Address dependencies | Adopt reactive drivers or isolate blocking calls | No unexpected blocking on event loops |
| 5. Expand transactions | Redesign persistence and transaction boundaries if needed | Commit/rollback and consistency verified |
| 6. Trial operation | Run under load, observe, and compare against baseline | SLOs met without rising errors or abnormal resource use |
| 7. Expand | Migrate the next slice and remove temporary adapters when feasible | Dual-model overhead remains manageable |

You do not have to migrate strictly from HTTP down to the database in a fixed order. Choose starting points based on bottlenecks and dependency replaceability. A streaming endpoint can be a strong candidate if both client and server support streams; a write flow with complex transactions may need deeper design before migrating.

## 8. Watch transactions when mixing JDBC and R2DBC

Imperative and reactive transactions are usually managed by different transaction managers and resources. A JDBC transaction bound to a thread or imperative transaction context does not automatically span an R2DBC operation inside a reactive pipeline.

For example, never assume a method annotated with JDBC `@Transactional` turns an R2DBC write and a JDBC write into a single atomic transaction just because both are called from the same service.

When migrating persistence:

- Identify the actual transaction manager for each repository.
- Verify propagation and rollback behavior.
- Avoid holding transactions open while waiting on unrelated HTTP services.
- If multiple independent systems must change, consider outbox, saga, or compensation workflows instead of assuming automatic distributed transactions.
- Write integration tests against real databases and drivers to confirm commit/rollback.

Replacing JDBC with R2DBC is more than swapping a dependency or return type. Verify SQL, mappings, connection pools, migrations, transactions, locking, and cancellation behavior.

## 9. Backpressure and resource limits at integration boundaries

A reactive publisher can propagate demand upstream. However, brokers, callback APIs, or push SDKs may emit data regardless of how many elements the subscriber requests.

When a source does not support backpressure, the adapter needs an explicit policy:

- Bounded buffering when waiting within limits is acceptable.
- Dropping when business rules allow losing some data.
- Rejecting or pausing the source if the connector supports it.
- Writing to a durable queue if data must survive restarts.
- Bounding concurrency to protect databases and dependent services.

Example bounding concurrent inner operations:

```java
Flux<Result> results =
    incomingEvents.flatMap(
        this::process,
        12,
        24
    );
```

Concurrency `12` caps active inner publishers; prefetch `24` controls how many items are requested ahead according to operator semantics. Tune values based on dependency capacity and load metrics. This is not a per-second rate limit.

When migrating a push source, check whether the adapter maintains an internal buffer and how it behaves when full. Downstream backpressure cannot protect an unbounded queue sitting upstream of the adapter.

## 10. Keep API contracts stable during migration

Changing implementation does not require changing external contracts right away. You can keep HTTP paths, request/response schemas, and status codes unchanged while altering how the service executes internally.

This lets you compare old and new implementations using the same contract test suite. Changing from a JSON array to NDJSON or SSE is an API contract change: verify which clients support it, reconnection behavior, mid-stream error handling, and version compatibility.

A safe strategy:

1. Keep the current contract intact when changing only implementation.
2. Add a separate streaming endpoint if time-based streaming is needed.
3. Measure client and server behavior before shifting traffic.
4. Use feature flags or routing to shift a slice of traffic where architecture allows.
5. Maintain a fallback path to the old implementation if SLOs or error rates breach thresholds.

Do not use a feature flag to run two business write operations concurrently without deduplication. Shadow traffic is better suited for read requests or safely replayable flows.

## 11. Test before expanding

Every slice should have multiple layers of testing:

| Test Type | What to Prove |
|---|---|
| Unit tests | Operators, mappings, error branches, and pure logic are correct |
| `StepVerifier` | Values, order, complete/error, demand, and cancellation work properly |
| Contract tests | HTTP schemas, statuses, headers, and media types do not change unintentionally |
| Integration tests | Drivers, repositories, transactions, and codecs work with real infrastructure |
| BlockHound tests | Unwanted blocking does not occur on non-blocking schedulers |
| Load tests | Throughput, latency, queues, and resource usage meet targets |
| Failure tests | Timeouts, slow dependencies, retries, and cancellation behave deterministically |

In particular, test cancellation. When a client disconnects, the pipeline should stop unnecessary queries or tasks as far as the driver allows. If a legacy adapter cannot cancel a blocking call, document that limitation and configure appropriate timeouts.

## 12. Evaluation criteria before and after migration

Do not use a subjective feeling that "the code looks more reactive" as a success metric. Compare metrics on the same workload and equivalent environments.

| Criteria Group | Metrics or Questions |
|---|---|
| Performance | Throughput, p50/p95/p99 latency, time to first element |
| Resources | CPU, heap, thread count, connections, buffers |
| Load capacity | Concurrent requests, queue growth, burst behavior |
| Reliability | Error rate, timeouts, retries, cancellation, and recovery |
| Dependencies | Are genuine non-blocking drivers/clients available? |
| Correctness | Are transactions, event order, idempotency, and data accurate? |
| Operations | Are traces, metrics, thread dumps, and alerts sufficient? |
| Development cost | Code complexity, debugging time, skill requirements, and dual-model maintenance cost |

A migration might reduce thread counts while increasing p99 latency, waiting connections, or operational complexity. In that case, it is not yet a success. Conversely, maintaining SLOs with fewer resources or handling concurrency/streaming that strained the legacy system is concrete evidence of value.

Define acceptance thresholds before trial runs, such as p95 staying within SLO, no increase in error rates, no continuous heap growth during soak tests, and zero unexpected blocking on event loops. Concrete thresholds must reflect product requirements.

## 13. Signs to pause or adjust the plan

During migration, reconsider the scope if:

- Critical drivers or SDKs lack non-blocking APIs and blocking isolation creates large queues.
- Performance gains do not materialize under realistic workloads.
- Required transactions cannot be preserved under the current integration model.
- The team lacks tooling or skills to diagnose asynchronous failures.
- Maintaining both imperative and reactive models creates excessive adapters and duplicated logic.
- Latency, error rates, or resource consumption worsen compared to the baseline.
- Contract changes force too many clients to upgrade simultaneously.

Pausing expansion does not mean discarding everything already migrated. You can keep reactive for streaming or I/O-concurrent flows where it excels, while keeping simple CRUD flows imperative. A hybrid architecture is a valid choice when boundaries are clean and operational costs are acceptable.

## 14. Practice Exercise

An order management system currently runs Spring MVC, JDBC, and a synchronous HTTP client. Under rising load, web threads stall waiting on the database and customer service. The team wants to migrate the entire system to WebFlux in one pass.

Propose an incremental migration plan:

1. Collect a baseline including arrival rate, throughput, p95/p99 latency, threads, CPU, heap, JDBC pool, and customer service response times.
2. Pick one I/O-concurrent read endpoint as the first vertical slice.
3. Identify which parts can use `WebClient` and reactive drivers, and which must be isolated with `fromCallable` and bounded elastic.
4. Keep the current HTTP contract unchanged and write contract tests before swapping the implementation.
5. Design transaction verification if an endpoint involves both JDBC and R2DBC.
6. Set concurrency, timeout, buffer, and overload policies for dependencies.
7. Write unit tests, `StepVerifier` tests, integration tests, BlockHound tests, and load tests.
8. Compare results against the baseline on the same workload, then set thresholds to expand or roll back.
9. Identify modules that should remain imperative if reactive gains do not justify migration costs.

Finally, build a table for each slice assigning one of four decisions: **migrate now**, **migrate after replacing dependencies**, **keep imperative**, or **need more metrics**. Each decision must include a technical rationale and the metrics used to validate it.

A sound roadmap migrates by measurable value, maintains clear boundaries with legacy components, and expands only when the entire path satisfies correctness, performance, and operability requirements.
