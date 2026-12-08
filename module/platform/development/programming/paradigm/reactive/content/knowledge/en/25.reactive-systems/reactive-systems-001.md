# Reactive Systems

## Four characteristics: responsive, resilient, elastic, and message-driven

In the **REACTIVE_PROGRAMMING** module, we learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and the backpressure mechanism of Reactive Streams. We practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. Those techniques are a useful foundation for building an asynchronous processing component. At the architectural level, a **Reactive System** sets broader requirements: the entire system must respond quickly and reliably, continue providing service when failures occur, adapt to changing load, and communicate via asynchronous messages.

These four characteristics are commonly called **Responsive, Resilient, Elastic, and Message-Driven**. They are interconnected: being message-driven decouples components and controls workflow; that decoupling supports fault isolation and scaling; resilience and elasticity help the system maintain responsiveness during incidents or load spikes. An application using `Mono` and `Flux` does not automatically become a Reactive System. We must also design service boundaries, communication, load management, recovery, and operations.

### Learning Objectives

After this lesson, you will be able to:

- Explain the four characteristics: Responsive, Resilient, Elastic, and Message-Driven.
- Distinguish responsiveness from average processing speed or peak throughput.
- Design fault isolation and controlled recovery at the component, service, and system levels.
- Explain why elasticity requires bounded queues, load throttling, and scale-up/scale-down capacity.
- Choose a message-based communication pattern appropriate for service boundaries.
- Relate Reactive Streams backpressure to system-level data flow management.
- Identify anti-patterns such as unbounded retries, unbounded queues, and shared mutable state.
- Propose ways to measure and test the four characteristics in a Java application.

## 1. What is a Reactive System?

A Reactive System is a system designed to maintain predictable behavior when load changes, components fail, or services communicate over a network. The goal is not merely asynchronous processing. The system must sustain a meaningful experience for users and dependent systems under real-world operating conditions.

The four characteristics can be summarized as follows:

| Characteristic | Meaning | Design Question |
|---|---|---|
| **Responsive** | Responds in a timely, predictable manner and detects issues | Within what time budget does the user receive a response? |
| **Resilient** | Maintains service when components fail and recovers after incidents | Does a broken dependency bring down the entire system? |
| **Elastic** | Adapts processing capacity as load increases or decreases | How does the system scale out and scale in without losing control? |
| **Message-Driven** | Components communicate via asynchronous messages across clear boundaries | Can components progress independently and control workflow? |

~~~mermaid
flowchart TB
    M[Message-Driven\nAsynchronous communication] --> R[Resilient\nFault isolation and recovery]
    M --> E[Elastic\nLoad throttling and distribution]
    R --> P[Responsive\nPredictable responses]
    E --> P
    P --> F[Stable experience and service]
~~~

The diagram illustrates the supporting relationships among the characteristics, not a mandatory implementation order. A system can start from responsiveness goals, then define message boundaries, recovery strategies, and appropriate scaling mechanisms.

### Reactive Systems vs. Reactive Programming

The two concepts are related but have different scopes:

- **Reactive Programming** is a programming style that describes values or events changing over time, typically via Publisher, Subscriber, and composable operators.
- **Reactive Systems** is an architectural approach to designing an entire system to achieve responsiveness, resilience, elasticity, and message-driven communication.

Project Reactor provides `Mono`, `Flux`, backpressure, and operators for building reactive components. Spring WebFlux provides an asynchronous web model. However, those tools do not automatically create multi-instance deployment strategies, fault isolation between services, durable message storage, or automatic capacity scaling. Those decisions belong to system design and operations.

## 2. Responsive

A responsive system returns a response within a timeframe appropriate to user needs and the service contract. Responses must be predictable: when load rises or a component slows down, the system must detect that condition and exhibit pre-designed behavior.

Responsiveness is not synonymous with high throughput. A system can process millions of tasks per minute and still keep a specific request waiting too long. Conversely, a system with moderate throughput that maintains stable latency within committed bounds can deliver a better experience.

### Setting a Time Budget for a Request

Suppose an endpoint building an order detail page needs to call three services:

- Read order information: at most 150 ms.
- Read customer: at most 200 ms.
- Read delivery status: at most 250 ms.
- Assemble data and write response: remaining budget.

If the total request deadline is 700 ms, the steps must share the same budget. Each dependency should not retry or time out independently to the point where total time exceeds the request deadline.

Example with Reactor:

~~~java
Mono<OrderDetail> loadDetail(String orderId) {
    return orderClient.find(orderId)
        .flatMap(order ->
            Mono.zip(
                customerClient.find(order.customerId()),
                deliveryClient.status(orderId)
            )
            .map(tuple ->
                new OrderDetail(order, tuple.getT1(), tuple.getT2())
            )
        )
        .timeout(Duration.ofMillis(700));
}
~~~

Independent reactive calls can proceed concurrently in `zip`. The outermost timeout bounds the duration of the Mono chain. In a real system, each dependency can have its own shorter timeout to identify slow sources and select an appropriate fallback; the overall deadline must still be preserved.

### Measuring Latency by Percentiles

Average response time can hide very slow requests. Percentiles such as p50, p95, and p99 should be tracked alongside error rate and throughput.

| Metric | Meaning |
|---|---|
| p50 | Half of requests complete within this time or faster |
| p95 | 95% of requests complete within this time or faster |
| p99 | Detects tail latency, where a subset of requests suffers severe impact |
| Error rate | Proportion of requests failing according to the contract |
| Throughput | Number of requests or events completed per unit of time |
| Saturation | Saturation level of CPU, threads, connection pools, queues, or other resources |

A system with a low p50 but a sharply rising p99 may be experiencing long queues, lock contention, a retry storm, or an unstable dependency.

### Returning Meaningful Feedback When Immediate Completion Is Not Possible

Not every request must finish within a single HTTP request. For long-running work such as exporting a report or processing large datasets, you can return a job ID and acceptance status:

~~~java
Mono<JobAccepted> submit(ExportCommand command) {
    return jobRepository.create(command)
        .flatMap(job ->
            outboxRepository.append(ExportRequested.from(job))
                .thenReturn(new JobAccepted(job.id(), "ACCEPTED"))
        );
}
~~~

The caller receives a fast response confirming the request has been recorded. Work continues in an independent worker, and the client queries status using the job ID. This approach is more responsive than holding an HTTP connection open indefinitely, provided the product contract accepts asynchronous processing.

## 3. Resilient

A resilient system can continue providing essential parts of its service when a component fails. It is also capable of recovering from failures without forcing the entire system to stop.

Resilience does not mean failures never happen. Networks can drop connections, nodes can restart, dependent services can become overloaded, and input data can be invalid. The design must assume these scenarios will occur.

### Fault Isolation

If a dependent service hangs and holds all threads or connections, the failure can cascade to unrelated requests. Fault isolation limits the blast radius.

Common mechanisms include:

- **Timeout:** do not wait indefinitely for a dependency.
- **Circuit breaker:** temporarily stop calling a dependency that repeatedly fails, giving it time to recover.
- **Bulkhead:** limit resources allocated to each group of work so one group cannot exhaust capacity for others.
- **Fallback:** provide an alternative result when business rules allow.
- **Bounded retry:** retry transient errors with backoff and jitter.
- **Health check and readiness:** distinguish a live instance from an instance capable of receiving traffic.

Example using timeout and conditional fallback:

~~~java
Mono<ProductView> product =
    catalogClient.find(productId)
        .timeout(Duration.ofMillis(300))
        .onErrorResume(TimeoutException.class, error ->
            productCache.findRecent(productId)
        );
~~~

Fallback is only appropriate if cached data is fresh enough for the intended use. Stale values should not be used to decide sensitive operations such as payment or reserving the last item in stock.

### Retries Must Be Bounded

Retries can overcome transient network glitches, but unbounded retries increase load on an already struggling service. When many instances retry on the same schedule, they can trigger a retry storm.

~~~java
Mono<Inventory> inventory =
    Mono.defer(() -> inventoryClient.find(productId))
        .retryWhen(
            Retry.backoff(2, Duration.ofMillis(100))
                .maxBackoff(Duration.ofSeconds(1))
                .jitter(0.5)
                .filter(this::isTransientFailure)
        )
        .timeout(Duration.ofSeconds(2));
~~~

The example allows at most two retries after the initial call, using backoff, jitter, and an overall deadline. `isTransientFailure` must classify errors according to the dependency contract. Do not retry data errors or business errors that cannot be resolved by re-sending the same request.

For write operations, a timeout does not prove the server did not commit. Use an idempotency key or query state before resending to avoid creating duplicate transactions.

### Recovering Rather Than Merely Masking Errors

Fallback should not turn every error into a false success. If the system cannot provide accurate data, an explicit error response can be better than a misleading default value.

Distinguish among:

- **Recoverable errors:** temporary connection reset, node just restarted.
- **Business errors:** insufficient balance, order state does not allow the operation.
- **Data errors:** payload violates schema or invariant.
- **Configuration errors:** wrong endpoint, expired credentials, invalid certificate.

Each category requires a different policy. Retries suit certain transient infrastructure errors; business errors usually require returning a rejection; data errors require fixing or quarantine.

## 4. Elastic

An elastic system can adjust processing capacity according to load. When request or event volume increases, the system can add workers, instances, or partitions to process it. When load drops, it can shrink resources to avoid waste.

Elasticity is not just adding CPUs or pods. If all instances depend on a single database with a fixed connection pool, increasing the instance count can overload the database before throughput improves.

### Vertical and Horizontal Scaling

- **Vertical scaling:** increasing CPU, RAM, or capacity of a single node.
- **Horizontal scaling:** adding multiple instances/workers that jointly process distributed portions of work.

Horizontal scaling generally fits stateless workers and tasks that can be partitioned by key. However, the system must address work distribution, per-aggregate ordering, duplicate processing prevention, and shared resource limits.

~~~mermaid
flowchart LR
    Q[Message queue / partitioned stream] --> W1[Worker 1]
    Q --> W2[Worker 2]
    Q --> W3[Worker 3]
    W1 --> DB[(Shared data store)]
    W2 --> DB
    W3 --> DB
~~~

Adding workers increases consumption capacity when the queue has enough independent work. However, if all messages for the same aggregate must be processed sequentially, they must be partitioned or coordinated so ordering is not broken.

### Bounded Queues and Backpressure

Unbounded queues often turn brief overload into prolonged incidents. When producers emit faster than consumers process, queued messages grow, memory is consumed, and latency steadily increases.

An elastic system must define:

- Queue or buffer limits.
- Policy when the queue is full: backpressure, rejection, durable storage, or semantic dropping.
- Maximum worker count and concurrency.
- Capacity of databases, brokers, and dependent services.
- Maximum time a message is allowed to stay in the queue.
- How workers scale up/down based on actual load.

In Reactor, Reactive Streams backpressure allows a Subscriber to signal demand and a Publisher to honor the requested amount when the source supports the protocol:

~~~java
Flux<Event> processed =
    eventSource.events()
        .limitRate(128)
        .flatMap(this::processAsync, 16);
~~~

This example illustrates throttling upstream requests and limiting active inner Publishers to 16. `limitRate` is not a cap on the total capacity of all queues in the system, and it cannot force a source outside the Reactive Streams protocol to obey demand if an adapter already buffers unboundedly.

For message brokers, prefetch, consumer concurrency, partition assignment, acknowledgement, and buffer limits must be configured according to broker capabilities. In-process backpressure and message throttling across a broker are related but represent two separate layers of management.

### Elasticity Requires the Right Metrics

Autoscaling based solely on CPU may be unsuitable for I/O-bound workloads. A worker might use little CPU while queue lag grows rapidly because a dependent database or API is slow.

Signals that can be used to evaluate capacity:

- Queue depth and consumer lag.
- Age of the oldest message.
- Completion throughput per worker.
- Processing time per message.
- Active connections and connection wait time.
- CPU, heap, GC, and thread utilization.
- Retry, timeout, and rejection rates.

Workers should not scale indefinitely when downstream dependencies are already saturated. When the database reaches its connection limit, adding consumers only increases contention and latency. The system needs global concurrency limits or per-service quota allocation.

## 5. Message-Driven

In a message-driven system, components communicate by sending and receiving asynchronous messages across explicit boundaries. The sender does not need to invoke a method directly on the receiver and hold a thread waiting for the receiver to finish.

Messages can be:

- **Command:** requests a component to perform an action, e.g., `ReserveInventory`.
- **Event:** notifies that something has happened, e.g., `OrderCreated`.
- **Request/Reply:** sends a request and receives a corresponding response via an asynchronous mechanism.
- **Stream item:** an element in a continuous data stream, e.g., `PriceTick`.

Being message-driven reduces temporal and location coupling between components. A sender can send a message to a logical address or broker; a receiver can run in another instance, another process, or another node.

### Loose Coupling via Message Contracts

Example of an order service emitting an event:

~~~java
record OrderCreated(
    String eventId,
    String orderId,
    Instant occurredAt,
    long version
) {}

Mono<Void> createOrder(Order order) {
    return orderRepository.save(order)
        .flatMap(saved ->
            outboxRepository.append(
                new OrderCreated(
                    UUID.randomUUID().toString(),
                    saved.id(),
                    Instant.now(),
                    saved.version()
                )
            )
        )
        .then();
}
~~~

In a production design, saving the order and the outbox entry should be in the same transaction if they share a transactional resource. An outbox worker publishes the message after commit. Consumers such as inventory, notification, or analytics subscribe and process according to their own contracts.

A message contract needs an explicit schema and version. Internal service objects should not be sent directly if doing so couples consumers to implementation structures or uncontrolled class changes.

### Delivery Semantics and Idempotency

A broker may redeliver a message when a consumer finishes processing but the acknowledgement is lost. Therefore, consumers must typically accept at-least-once delivery and process idempotently.

~~~java
Mono<Void> handle(OrderCreated event) {
    return inboxRepository.tryRegister(event.eventId())
        .flatMap(firstDelivery -> {
            if (!firstDelivery) {
                return Mono.empty();
            }

            return inventoryService.reserveFor(event.orderId());
        });
}
~~~

This illustrates the inbox/deduplication concept. Registering the event ID and applying the side effect must be protected by an appropriate transaction or atomic mechanism; if only the ID is saved and the process crashes before processing, the consumer could miss the work. If the side effect lives in another system, an idempotency key in that system or a reconcilable workflow is needed.

Do not assume a message broker guarantees exactly-once across the entire business workflow. Delivery guarantees, acknowledgement boundaries, retries, and duplicate handling must be explicitly defined.

## 6. How the Four Characteristics Support Each Other

The four characteristics are not four separate features. A single architectural decision can support multiple characteristics at once.

For example, using a broker and independent workers:

1. **Message-Driven:** the API writes a command or event to a broker/outbox instead of keeping the request open to call every service sequentially.
2. **Elastic:** workers can scale up or down based on queue lag and processing capacity.
3. **Resilient:** the broker stores messages durably; failed workers can restart and continue if consumers are idempotent.
4. **Responsive:** the API can acknowledge receipt quickly; job status is queried separately, while critical read endpoints have clear deadlines.

However, a message queue does not automatically create the four characteristics. If the queue is unbounded, it can increase latency. If consumers are not idempotent, redelivery can cause duplicate side effects. If the broker is a single point of failure with no recovery plan, the system remains vulnerable to outages.

### Example Order Processing Flow

~~~mermaid
sequenceDiagram
    participant C as Client
    participant API as Order API
    participant DB as Order DB + Outbox
    participant B as Message broker
    participant I as Inventory worker
    participant P as Payment worker
    C->>API: POST /orders
    API->>DB: Save order + outbox in transaction
    DB-->>API: Commit
    API-->>C: 202 Accepted + orderId
    DB->>B: Outbox publisher sends OrderCreated
    B->>I: Deliver event
    B->>P: Deliver event
    I-->>B: Ack after processing
    P-->>B: Ack after processing
~~~

The API responds quickly after the request has been durably recorded. Inventory and payment can process independently with their own retries and state. If inventory rejects, the workflow must record the outcome and coordinate order state rather than assuming all services share a single database transaction.

## 7. Designing Fault-Tolerant Boundaries

When splitting a system into multiple services, every network boundary is a place where timeouts, connection errors, or indeterminate outcomes can occur. Policies must be designed per dependency.

A service call boundary typically needs:

- A timeout shorter than the calling request's deadline.
- A circuit breaker to avoid continuing to call a failing dependency.
- A bulkhead or concurrency limit to isolate resources.
- Retries only for transient errors and operations safe to repeat.
- A fallback if valid alternative data exists.
- Per-dependency metrics to identify sources of slowness.
- A correlation ID or trace context to trace across multiple services.

Do not apply the same retry/timeout configuration to every dependency. A read cache may have a fallback; a payment service cannot return stale data; a write command may require idempotency and reconciliation rather than immediate retry.

### Bulkhead for Work Groups

Requests to a dependency can be bounded using finite concurrency:

~~~java
Flux<CustomerView> views =
    customerIds.flatMap(
        id -> customerClient.findById(id)
            .map(this::toView),
        24
    );
~~~

A limit of 24 prevents creating an unbounded number of inner Publishers on this branch. However, if many HTTP requests run concurrently, each request can open up to 24 inners; total application-wide concurrency can still be large. Additional limits at the connection pool, rate limiter, or dependency-level bulkhead are required.

A dedicated scheduler can also isolate blocking tasks, but it does not replace resource limits on the database or remote service.

## 8. A Reactive System Does Not Mean Everything Is Non-Blocking

An application using Reactor can still stall if it calls blocking JDBC on the event loop, uses `block()` inside a pipeline, or spawns threads without control.

Key principles:

- Use reactive drivers or non-blocking clients when possible.
- Isolate blocking libraries on `Schedulers.boundedElastic()`.
- Use `Schedulers.parallel()` for non-blocking CPU-bound computations.
- Do not call `block()` on the event loop or between reactive steps.
- Limit `flatMap` concurrency according to dependency capacity.
- Set timeouts and manage cancellation.
- Monitor queues and pools instead of monitoring CPU alone.

Example wrapping a legacy blocking API:

~~~java
Mono<Customer> customer =
    Mono.fromCallable(() -> legacyCustomerDao.load(customerId))
        .subscribeOn(Schedulers.boundedElastic())
        .timeout(Duration.ofSeconds(1));
~~~

`fromCallable` defers the invocation until subscription time; `subscribeOn` moves blocking work onto bounded elastic. Timeout bounds how long the pipeline waits, but a blocking API only stops physically if the driver or library supports interruption/cancellation. A timeout should not be treated as proof that the database query has stopped.

## 9. State Management and Consistency

A distributed system has multiple components updating data at different times. Not every update can reside in a single ACID transaction. Choose a consistency model aligned with business requirements.

### Strong Consistency Within a Transaction Boundary

If the order, projection, and outbox live in the same database, they can be updated in a single transaction. A successful commit makes all changes take effect together; a pre-commit failure rolls back according to the transaction manager.

### Eventual Consistency Across Services

When inventory and payment are separate services, they update state via messages with latency. During that interval, views may temporarily be out of sync. APIs should represent intermediate states such as `PENDING`, `RESERVING`, or `PAYMENT_AUTHORIZING`, rather than pretending every step has already completed.

### Sagas and Compensating Actions

A saga models a multi-step workflow and compensating actions when a step fails. For example, if inventory was reserved but payment is declined, the workflow can issue a command to release inventory. This is a new business action, not a database rollback in the inventory service.

Eventual consistency requires:

- Event IDs and aggregate versions.
- Idempotent consumers.
- Durable workflow state.
- Bounded retries and dead-letter handling.
- Predefined compensating actions.
- Reconciliation tools for incomplete states.

## 10. Backpressure at Component and System Levels

Reactive Streams defines a demand protocol between Publisher and Subscriber. The Subscriber requests the number of elements it can receive; the Publisher must honor demand under the contract. This is how data flow is controlled within a pipeline.

However, backpressure does not automatically propagate across all system boundaries. When a Publisher reads from a broker, the adapter must map demand to the broker's prefetch, pull, acknowledgement, or buffer mechanisms. If an external source does not support throttling, the adapter needs an explicit bounded buffer, drop, or rejection policy.

For example, a Reactor consumer processing messages with bounded concurrency:

~~~java
Flux<InventoryCommand> commands =
    receiver.receive();

Flux<Void> processing =
    commands.flatMap(
        message -> inventoryService.apply(message.getPayload())
            .then(message.acknowledge()),
        32
    );
~~~

This example illustrates a consumer running at most 32 concurrent inner Publishers and acknowledging after processing completes. Production code must handle errors, nack/requeue, duplicate delivery, cancellation, and broker prefetch limits. If `apply` fails, the message must not be acknowledged as if it succeeded.

Backpressure is useful when components can coordinate demand. For durable messages, a broker queue can also absorb load for a period, but the queue needs capacity limits and an overload policy. Do not turn queues into an unbounded holding area for work.

## 11. Anti-Patterns That Undermine the Four Characteristics

| Anti-pattern | Consequence | Mitigation |
|---|---|---|
| Unbounded queues | Latency and heap grow until the system eventually overloads | Bound queues, throttle producers, store durably, or reject |
| Unbounded retries | Retry storms further overload dependencies | Backoff, jitter, deadlines, and retry limits |
| Shared mutable state across threads | Race conditions and inconsistent state | State ownership, immutable data, and versioning |
| Sharing all threads/connections across dependencies | One failing group stalls others | Bulkheads, dedicated pools, and isolated concurrency |
| Calling `block()` on the event loop | One request blocks many other requests | Non-blocking clients or isolated blocking |
| Subscribing internally inside services | Loses error, demand, and cancellation propagation | Return Publishers and compose with operators |
| Scaling workers without limits | Databases/brokers become overloaded | Quotas, capped autoscaling, and saturation metrics |
| Assuming exactly-once | Redelivered messages cause duplicate side effects | Idempotency, inbox/outbox, and reconciliation |
| Measuring CPU only | Misses queue lag and I/O saturation | Measure latency, queues, connections, and error rates |
| Stale fallback for sensitive decisions | Incorrect business decisions | Define freshness rules and reject when insufficiently reliable |

## 12. Measuring and Operating a Reactive System

A reactive system must be observable end-to-end. Metrics should reflect both external user experience and internal state.

### Responsiveness Metrics

- p50, p95, p99 of HTTP requests.
- Rate of requests exceeding deadlines.
- Error rate per endpoint and per dependency.
- Completed throughput, not only received request count.

### Resilience Metrics

- Circuit breaker open/half-open/closed states.
- Retry counts and retry outcomes.
- Timeouts per dependency.
- Number of requests served via fallback.
- Rate of jobs or sagas in incomplete states.
- Number of messages in dead-letter queues.

### Elasticity Metrics

- Queue depth and consumer lag.
- Age of the oldest message.
- Worker count and utilization.
- Scheduler queues, thread counts, and rejections.
- Database connection pool usage.
- Scale-up/scale-down speed and instance startup time.

### Message-Driven Metrics

- Number of messages published, consumed, and acknowledged.
- Redelivery and duplicate rates.
- Latency from publish to consume.
- Number of messages nacked, retried, or moved to DLQ.
- Schema error or version incompatibility rates.

Use correlation IDs or trace contexts to follow a request across services. Do not put user IDs, request IDs, or variable payloads into metric labels if that creates unbounded cardinality. Sensitive data must be scrubbed before logging.

## 13. Testing the Four Characteristics

Unit tests for reducers and operators are necessary but insufficient. A Reactive System must be tested at integration and operational levels.

| Characteristic | Required Tests | What to Verify |
|---|---|---|
| Responsive | Load tests, latency tests, deadline tests | p95/p99 and error rates under target load |
| Resilient | Fault injection, dependency timeouts, node restarts | Fault blast radius is isolated and workflows recover |
| Elastic | Load ramp-up/down, worker scaling, queue backlog | Capacity adapts without letting queues or dependencies lose control |
| Message-Driven | Duplicates, redelivery, ordering, broker outages | Consumers are idempotent, messages are not lost outside contract, and recovery works |

### Testing Dependency Failures

Use a mock server returning slow responses or 503s to verify timeouts, retries, and fallbacks:

~~~java
StepVerifier.withVirtualTime(() ->
        Mono.<String>never()
            .timeout(Duration.ofSeconds(2), Mono.just("cached"))
    )
    .thenAwait(Duration.ofSeconds(2))
    .expectNext("cached")
    .verifyComplete();
~~~

This is a Publisher-level test. Integration tests must verify that the HTTP client actually cancels the request, timeout metrics are recorded, and the fallback is not invoked when the primary source succeeds.

### Testing Idempotency

Send the same event ID twice and verify the consumer applies the side effect only once. Tests should include scenarios where the consumer commits processing but loses the acknowledgement, after which the broker redelivers the message.

### Overload Testing

Increase producer rate beyond consumer capacity and observe:

- Are queues bounded?
- Do producers receive backpressure or rejection errors?
- Does heap grow unboundedly?
- Do p95/p99 latencies exceed SLOs?
- Does the system recover after load subsides?

### Recovery Testing

Stop a worker or broker during processing, restart it, and verify unacknowledged messages are redelivered as configured. Verify the consumer can resume from durable state without producing duplicate side effects.

## 14. Practice Exercise

An ordering platform has the following components: Order API, Inventory Service, Payment Service, Notification Service, and Dashboard. Order volume can increase tenfold during a promotional event. The payment service sometimes responds slowly; the broker can redeliver messages after a consumer restarts.

Propose a design:

1. **Responsive:** Should the API return a synchronous response or an asynchronous job acknowledgement? What deadlines and intermediate states are needed?
2. **Resilient:** At which boundaries should timeouts, circuit breakers, retries, and fallbacks be placed? How should payment errors with indeterminate outcomes be reconciled?
3. **Elastic:** Based on which signals should inventory and notification workers scale? Why might CPU alone be insufficient?
4. **Message-Driven:** What event contract is emitted when an order is created? How do you decouple the sender from consumers?
5. How do you ensure redelivered messages do not reserve inventory or send notifications twice?
6. If the dashboard updates slowly, what states should the API expose so users are not misled?
7. How are backpressure and queue limits applied at the Reactor consumer and the broker?
8. What metrics and fault-injection tests are needed before launching the promotional event?

**Hint:** save the order and outbox in a single transaction; return `202 Accepted` with the order ID if the workflow is long. Workers consume events with bounded concurrency, partition by order ID if ordering is required, and use an inbox/idempotency key for deduplication. Set per-dependency deadlines, bounded retries, and circuit breakers for transient errors. Track queue lag, message age, connection pools, and p95/p99; test stopping workers, slowing down payment, and ramping up producer load to verify recovery.

## Conclusion

A Reactive System aims for four mutually reinforcing characteristics: **Responsive** for timely and predictable responses, **Resilient** for fault isolation and recovery, **Elastic** for adapting to load, and **Message-Driven** for asynchronous communication across clear boundaries. Project Reactor and Reactive Streams help build non-blocking pipelines and coordinate demand and cancellation within each component; system architecture also requires timeouts, bulkheads, bounded retries, finite queues, idempotency, durable storage, and cross-service observability. Design the four characteristics as a set of measurable, testable operational goals rather than treating them as automatic side effects of using `Mono` or `Flux`.
