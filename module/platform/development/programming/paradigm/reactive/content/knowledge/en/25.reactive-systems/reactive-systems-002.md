# Distinguishing Reactive Library Usage from Whole-System Design

An application using `Mono`, `Flux`, `Publisher`, or a non-blocking framework is not necessarily a **reactive system**. These libraries help developers express asynchronous data streams, coordinate tasks, and regulate demand within a single process. Designing a complete reactive system is a broader problem: components must exchange messages across clear boundaries, isolate faults, control load, scale on demand, and remain responsive when part of the infrastructure fails.

This distinction matters greatly in the Java ecosystem. You can write a REST controller with Spring WebFlux while still calling a blocking database, maintaining an unbounded queue, and relying on a single service. The source code looks reactive, yet the system can still bottleneck or stop responding when load increases or a dependency slows down. Conversely, a system with a message-driven architecture, resource bounds, and fault isolation can exhibit reactive characteristics even if some internal components use synchronous APIs.

This topic belongs to the **Reactive Systems** chapter of `REACTIVE_PROGRAMMING`. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and the backpressure mechanism of Reactive Streams; it also covers hands-on practice with `Mono`, `Flux`, operator composition, schedulers, error handling, and pipeline testing in the Java ecosystem. This lesson distinguishes the scope of a programming library from the architectural decisions needed for the whole system to respond well to load, failures, and environmental changes.

## Two Different Scopes: Reactive Programming and Reactive Systems

**Reactive programming** is a way of expressing and composing values or event streams that change over time. In Java, Reactor, RxJava, and Reactive Streams provide APIs to describe Publishers, Subscribers, operators, demand, schedulers, and error handling. Its scope is typically a module, a service, or a single process.

**Reactive systems** is an approach to designing a multi-component system so that it remains responsive under normal conditions, fluctuating load, and partial component failures. This mindset is expressed through four interrelated characteristics:

- **Responsive:** the system responds in a reasonable, predictable timeframe; when it cannot fulfill a request, it still returns a meaningful error or status rather than hanging indefinitely.
- **Resilient:** failures are isolated and handled; one failing component does not necessarily bring down the entire system.
- **Elastic:** resources and processing capacity can be adjusted according to load, avoiding both under-provisioning at peak load and waste at low load.
- **Message-driven:** components communicate via asynchronous messages with clear boundaries and protocols, thereby reducing temporal and location coupling between components.

The four characteristics reinforce one another. Message-based communication decouples components; that separation enables fault isolation and independent scaling; isolation and elasticity help maintain response times as the environment changes.

| Aspect | Using a Reactive Library | Designing a Reactive System |
|---|---|---|
| Scope | A pipeline, API, or single process | Multiple components, services, and operational infrastructure |
| Primary concerns | Publishers, operators, schedulers, demand, cancellation | Communication, fault boundaries, load, distribution, consistency, and operations |
| Asynchrony | Non-blocking threads in the appropriate processing flow | Components communicate via messages and do not depend simultaneously on each other's lifetimes |
| Backpressure | Regulating demand between compatible Publishers and Subscribers | Controlling load from ingress to physical resources, including brokers, queues, and external services |
| Failures | `onError`, retry, fallback inside a pipeline | Timeouts, circuit breakers, bulkheads, retry policies, failover, dead-lettering, and operational recovery |
| Scaling | Schedulers, concurrency within a single process | Scaling instances, partitions, consumer groups, quotas, and capacity planning |
| Outcome | More composable asynchronous code | The entire system stays responsive, resilient, and elastic |

These two scopes should not be conflated. A reactive library is a useful tool for building components; it does not automatically make architectural and operational decisions for the development team.

## A WebFlux Controller Alone Does Not Make a Reactive System

The following example uses a reactive return type:

```java
@GetMapping("/orders/{id}")
Mono<OrderView> getOrder(@PathVariable String id) {
    return orderRepository.findById(id)
        .map(OrderView::from);
}
```

This expresses an API with `Mono`. If the repository uses a non-blocking driver, the request can be handled without holding a thread waiting on I/O for the duration of the query. However, the code snippet does not tell us:

- Does the database have enough connections and capacity when request volume rises?
- Does the request time out if the database stops responding?
- Does the system cap active queries and queued requests?
- If the database loses connectivity, does the API fail fast or hold requests until resources are exhausted?
- When multiple instances run concurrently, how are data and load distributed?
- Can operators observe growing queues, rising latency, and per-dependency errors?

Those questions belong to system design. Changing the return type from `OrderView` to `Mono<OrderView>` does not solve them automatically.

Another example shows that reactive code can still block threads:

```java
import reactor.core.publisher.Mono;

@GetMapping("/reports/{id}")
Mono<Report> getReport(@PathVariable String id) {
    return Mono.just(reportClient.loadBlocking(id));
}
```

`loadBlocking` is invoked immediately when the controller method runs, before `Mono.just` is created. If the call is slow, the request-handling thread is blocked. You can isolate a blocking call using `fromCallable` and `subscribeOn(boundedElastic())`:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

@GetMapping("/reports/{id}")
Mono<Report> getReport(@PathVariable String id) {
    return Mono.fromCallable(() -> reportClient.loadBlocking(id))
        .subscribeOn(Schedulers.boundedElastic());
}
```

This is an execution-scope improvement within a single process. It still requires timeouts, concurrency caps, bounded pools, and a policy when the reporting service is unavailable. If all requests pile onto one slow dependency, the scheduler only changes where tasks wait; it does not add processing capacity to that dependency.

## Message-Driven Is a Communication Boundary, Not Just Using `Flux`

A reactive system typically decouples components using asynchronous message communication. The sender does not hold a thread waiting for the receiver to finish processing; it sends a message under a contract and receives acknowledgements, events, or results through a defined mechanism.

Example order processing workflow:

```mermaid
flowchart LR
    C[Client] --> A[Order API]
    A -->|OrderAccepted| B[(Message Broker)]
    B --> I[Inventory Service]
    B --> P[Payment Service]
    I -->|InventoryReserved / Rejected| B
    P -->|PaymentAuthorized / Failed| B
    B --> O[Order Coordinator]
    O --> N[Notification Service]
```

The Order API can acknowledge receipt after persisting state and the outgoing message. Inventory and Payment process independently, emitting results according to event contracts. The Coordinator updates order progress and Notification sends updates to the user.

This architecture can improve load tolerance and fault isolation, but only when boundaries are properly designed. You must define message schemas, versioning, partition keys, acknowledgements, retries, processing deadlines, idempotency, and where state is stored. Simply putting Kafka, RabbitMQ, or another broker into a diagram does not create a reactive system.

### Separating Commands and Events

A command expresses a request to perform an action, such as `PlaceOrder`. An event expresses something that has happened, such as `OrderPlaced` or `PaymentAuthorized`. A command usually has one party responsible for handling it; an event can be consumed by many interested consumers.

The contract should clearly specify:

- Unique message ID and workflow correlation ID.
- Message type, schema version, and timestamp of emission.
- Partition key or aggregate ID if per-entity ordering must be preserved.
- Retry, acknowledgement, expiration, and dead-letter rules.
- How consumers handle duplicate and late-arriving messages.

Asynchronous messaging does not guarantee global ordering. If changes to an order must follow a strict order, use an appropriate partition key and check version/sequence at the consumer. Do not rely on ordering across partitions or across different broker consumer groups.

## In-Library Backpressure and System-Wide Load Control

Reactive Streams defines demand: a Subscriber requests a number of elements via `request(n)`, and a compliant Publisher must not emit more `onNext` signals than the demand received. Reactor uses this contract to coordinate operators within a pipeline.

However, demand within a pipeline does not automatically propagate across all system boundaries. A browser, HTTP client, broker, database driver, or external API may have a different flow-control mechanism or not support Reactive Streams demand at all. When data crosses networks, brokers, and multiple services, load must be controlled at each boundary.

Mechanisms commonly combined together:

| Mechanism | Role | Example |
|---|---|---|
| Internal backpressure | Caps elements requested between compatible Publisher and Subscriber | `limitRate`, `BaseSubscriber`, operators with prefetch |
| Admission control | Rejects or delays new requests when the system nears threshold | Limiting concurrent requests per tenant or endpoint |
| Bounded queue | Caps queued messages and defines full-queue behavior | Max 5,000 messages in queue, then pause, reject, or dead-letter |
| Concurrency limit | Caps in-flight tasks calling a dependency | `flatMap(mapper, 32)` or connection pool limits |
| Rate limit | Caps request rate over a time window | 100 requests/second per client |
| Load shedding | Drops or rejects work that cannot be processed in time to preserve capacity for the rest | Returning `429` or `503` early when overloaded |
| Consumer lag monitoring | Tracks the gap between produced and processed messages | Broker lag, oldest message age |

An unbounded queue can turn a bursty load spike into rising latency and eventual out-of-memory failure. A finite queue forces the system to define an explicit policy when it can no longer accept work. Depending on business rules, you can pause consumers, return a retryable error, reject requests, write to durable storage, or drop older data if only the latest state matters.

Not all data may be dropped. Telemetry events may allow sampling; payment transactions do not. Overflow policies must be grounded in data semantics, not merely technical configuration.

## Resilience: Failures Must Be Contained Within Controllable Bounds

A reactive system does not assume every dependency is always available. It is designed so failures occur without propagating indefinitely.

### Timeout

Every network call needs an appropriate deadline or timeout. If service A waits indefinitely on service B, threads, connections, and request contexts can remain held. Timeouts bound waiting time and allow A to return a meaningful result or switch to an alternative.

```java
import java.time.Duration;
import reactor.core.publisher.Mono;

Mono<Customer> customer = customerClient.fetch(customerId)
    .timeout(Duration.ofSeconds(2));
```

Reactor's timeout bounds waiting for signals per subscription. It must be coordinated with timeouts at the HTTP client, gateway, and target service. If only the outer layer times out while underlying requests keep running uncanceled, resources can still be consumed.

### Circuit Breaker

A circuit breaker monitors dependency call outcomes and pauses calls when the error rate or timeout rate exceeds a threshold. When the circuit is open, the system returns a fallback or fails fast instead of continuing to send requests to a struggling dependency. After a wait period, the circuit allows a limited number of probe requests to determine whether the dependency has recovered.

A circuit breaker does not fix a failing dependency and does not replace timeouts. It prevents a failing dependency from exhausting all of the caller's resources. Fallbacks must be honest: stale cached data should be marked stale, and write operations must not report success if they have not actually been persisted.

### Bulkhead and Concurrency Limits

A bulkhead partitions resources into isolated compartments. For example, calls to a search service can use a separate pool and concurrency limit from payment calls. When search slows down, it does not consume all connections or workers reserved for payment.

Limiting concurrency in `flatMap` is useful at the pipeline level:

```java
import reactor.core.publisher.Flux;

Flux<Result> results = requests
    .flatMap(this::callRemoteService, 16);
```

The number `16` limits the number of concurrently subscribed inner Publishers in this pipeline segment. It does not replace a system-wide bulkhead if multiple requests or multiple instances call the service concurrently. Limits must be enforced at the corresponding client pool, service, gateway, and broker consumer tiers.

### Controlled Retry

Retries are only appropriate when failures are likely transient and the operation can be safely repeated. Unbounded retries can overload an already stressed dependency even further. Use finite attempts, backoff, jitter, an overall deadline, and retryable/non-retryable error classification.

For commands with side effects, use an idempotency key or deduplication so a redelivered message does not create duplicate transactions. Do not retry validation errors or permission errors as if they were transient network failures.

## Elasticity: Scaling Based on Load Signals

`Schedulers.parallel()` and `boundedElastic()` are schedulers inside a single JVM. They do not add service instances, expand broker partitions, or increase database capacity. System-wide elasticity requires coordinating multiple layers:

- Measure throughput, latency, queue depth, and consumer lag.
- Define scaling thresholds based on signals reflecting actual load, not CPU alone.
- Scale instances/consumers up or down based on processing capacity and dependency limits.
- Partition work or topics so multiple consumers can process independently.
- Maintain connection, thread, and memory bounds so scale-out does not overload downstream databases or services.
- Handle startup time, warm-up, rebalancing, and safe scale-in.

For example, adding consumers can reduce broker lag, but if all consumers hit a single database with a small connection pool, the database becomes the bottleneck. Elasticity must consider the entire request path and the capacity limit of the weakest dependency.

Elasticity also does not mean scale-out only. When load decreases, the system should scale in resources to reduce cost while retaining enough capacity for expected peaks and restart times.

## Consistency and Failure Handling in Asynchronous Workflows

A message-driven architecture typically does not hold a single ACID transaction across multiple services. An order may be saved in Order Service, inventory reserved in Inventory Service, and payment processed in Payment Service. Changes happen over time, so intermediate states are an inherent part of the workflow.

One design pattern is the Saga: a workflow composed of local steps, where each step has a compensating action if a subsequent step fails. For instance, if inventory is reserved but payment fails, the system emits a command to release inventory. A compensating action is not a cross-service database rollback; it is a separate business operation that can itself fail and requires retries and observability.

To avoid committing to the database without publishing the message, use a Transactional Outbox: write business state and an outbox record in the same database transaction, then have a publisher read the outbox and send the message to the broker. Consumers still need idempotency because a message can be republished if the publisher is unsure whether the broker received it before a connection drop.

Key concepts to distinguish:

- **At-least-once:** a message may be delivered multiple times; consumers must handle duplicates safely.
- **At-most-once:** a message is not redelivered, but may be lost if a failure occurs at an inopportune time.
- **Exactly-once:** understand the exact guarantee boundary of the platform; do not infer that every side effect outside the broker/database executes strictly once merely because the broker offers an exactly-once feature.
- **Eventual consistency:** replicas or services may temporarily diverge, then converge once messages are processed successfully.

APIs and UIs should represent asynchronous states honestly—such as `ACCEPTED`, `PROCESSING`, `COMPLETED`, or `FAILED`—rather than returning `COMPLETED` immediately upon receiving a command.

## Example Design of an Order Processing Flow

An API can receive a command, validate input, and save the initial state. Subsequent processing happens via messages:

```mermaid
sequenceDiagram
    participant Client
    participant API as Order API
    participant DB as Order DB + Outbox
    participant Broker
    participant Worker as Order Worker
    participant Payment
    Client->>API: POST /orders
    API->>DB: Save PENDING + Outbox event
    DB-->>API: Commit
    API-->>Client: 202 Accepted + orderId
    DB->>Broker: Publish OrderPlaced
    Broker->>Worker: Deliver event
    Worker->>Payment: Authorize payment
    Payment-->>Worker: Authorized / Failed
    Worker->>DB: Update status
    Worker-->>Broker: Acknowledge
```

Notable points:

1. The API returns `202 Accepted` because the command has been accepted, without claiming the entire workflow has finished.
2. The outbox ensures the `PENDING` state and the event to be published are committed together.
3. The worker processes messages by ID and may receive the same message again after failures; update operations must be idempotent.
4. Payment has timeouts, a circuit breaker, and a concurrency limit.
5. If payment fails, the workflow updates status to `FAILED` or triggers the corresponding compensating step.
6. The client can read status via REST polling or receive updates via SSE/WebSocket; an update channel needs cursors/reconnect support if state updates must not be missed.

Here, Reactor can be used in the API, worker, and broker adapter to handle individual asynchronous streams. Yet the reactive qualities of the overall system come from combining message contracts, persistence, timeouts, retries, idempotency, load limits, and observability.

## Observing the Whole System, Not Just Pipelines

Logs inside a `map` or `doOnError` help understand a single pipeline, but operating a reactive system requires observing workflows across multiple components.

Important signals include:

| Group | Metrics or Data to Track | Question to Answer |
|---|---|---|
| Responsiveness | p50/p95/p99 latency, timeout rate, request rejections | How long are users waiting? |
| Resilience | Per-dependency error rate, circuit state, retry count, failover | Which component is failing and how far does the impact spread? |
| Elasticity | Throughput, CPU, memory, connection pools, instance/consumer count | Does the system have enough capacity and is it scaling in the right direction? |
| Message flow | Queue depth, oldest message age, consumer lag, redelivery, DLQ | Where are messages getting backed up? |
| Data consistency | Event version, duplicate count, outbox age, saga state | Which workflows have not converged or are stuck? |
| User outcome | Order completion rate, end-to-end processing time, failure states | Are users achieving the final outcome? |

A correlation ID or trace ID should be propagated across HTTP requests, message headers, and logs to link workflow steps. Avoid using high-cardinality IDs as metric labels; use controlled tracing/logging to query details.

A system with high throughput but rising p99 latency, growing DLQs, and many incomplete workflows still cannot be considered truly responsive. Measurement must tie back to user outcomes and business state, not just raw message counts processed.

## Common Misconceptions

**Using WebFlux means the system is already reactive.** WebFlux helps handle requests asynchronously and non-blockingly when the entire stack supports it. It does not automatically design communication, resilience, elasticity, or consistency across services.

**Using `Flux` means a message-driven architecture.** `Flux` is an in-process Publisher abstraction. Messaging across a broker or network requires dedicated protocols, durability, acknowledgements, and failure management.

**Reactive Streams backpressure solves all overload.** Demand only regulates compatible Publishers and Subscribers within the protocol's scope. Broker queues, databases, browsers, and external APIs require their own load control mechanisms.

**Adding a broker provides resilience.** A broker requires persistence, replication, quotas, retry policies, monitoring, and operational procedures. A single broker without HA configuration can become a central point of failure.

**More retries mean higher reliability.** Unbounded retries can amplify incidents. Use timeouts, backoff, jitter, deadlines, and idempotency.

**Scaling consumers always makes the system faster.** Downstream dependencies can become overloaded. Scaling must account for the capacity of the entire path.

**Eventual consistency means wrong data.** It is a consistency model with latency; APIs should expose intermediate states and workflows must handle failures in order to converge.

**Broker exactly-once guarantees side effects happen once.** The guarantee scope is usually limited to the broker or integrated transactions. Databases, emails, payments, and external APIs still require idempotency and reconciliation.

## Roadmap from a Reactive-Library App to a Reactive System

You do not need to rewrite the entire application into microservices or put a broker in every flow. You can iterate step by step based on real problems:

1. **Measure current state:** identify slow endpoints, failing dependencies, growing queues, blocked threads, and stuck business workflows.
2. **Clarify boundaries:** distinguish synchronous processing requiring immediate responses from work that can complete asynchronously; define commands/events and business states.
3. **Eliminate unnecessary blocking:** use non-blocking drivers where suitable; isolate blocking APIs with schedulers and concurrency caps when they cannot yet be replaced.
4. **Enforce load bounds:** timeouts, connection pools, bounded queues, rate limits, admission control, and load shedding.
5. **Isolate faults:** circuit breakers, bulkheads, backoff retries, honest fallbacks, and dead-letter paths.
6. **Ensure message safety:** idempotency, outbox/inbox, versioning, ordering keys, and replay policies.
7. **Test failures:** simulate slow dependencies, broker disconnects, consumer restarts, duplicate messages, full queues, and load spikes.
8. **Observe and scale:** link traces across services, monitor lag/latency, and scale according to actual capacity.

Split services only when business boundaries, data ownership, or independent scaling needs are sufficiently clear. A modular monolith with internal messaging, resource bounds, and strong resilience can still meet many goals without paying distributed-operations overhead prematurely.

## Testing at Two Levels

Reactive library testing and reactive system testing answer two different sets of questions.

**At the pipeline level**, use `StepVerifier` to verify signal ordering, demand, cancellation, errors, and retries:

```java
import reactor.test.StepVerifier;

StepVerifier.create(orderService.findOrder("order-42"))
    .expectNextMatches(order -> order.id().equals("order-42"))
    .verifyComplete();
```

This test verifies a Publisher's contract within a single component. It does not prove a broker can replay or that the system survives a dependency outage.

**At the system level**, integration and fault-injection tests should verify:

- When Payment is slower than the deadline, the Order API/worker does not hold resources indefinitely.
- When the broker temporarily loses connectivity, the outbox retains unpublished messages and the publisher resumes after recovery.
- When a consumer receives the same event multiple times, business state is not applied twice.
- When a queue reaches its limit, the system rejects, pauses, or diverts according to the published policy.
- When an instance stops abruptly, unacknowledged messages are redelivered and another consumer continues.
- When load increases, latency and queues stay within SLOs or the system sheds load in a controlled manner.
- When a business branch fails, the Saga executes compensating steps or transitions the workflow to a state requiring intervention.

Load and chaos tests should measure latency, throughput, error rates, queue depth, and business outcomes. A test that only checks an HTTP `200` response does not prove the entire asynchronous workflow completed correctly.

## Self-Check

1. What problems do `Mono` and `Flux` solve within a single process? Which architectural problems do they not solve on their own?
2. How do the four characteristics—responsive, resilient, elastic, and message-driven—reinforce each other?
3. Why can a controller returning `Mono<T>` still block threads or cause the system to lose responsiveness?
4. Can Reactive Streams backpressure propagate through brokers, databases, and browsers? What additional load-control mechanisms are needed?
5. How do commands differ from events in purpose and consumption model?
6. Why does a message-driven architecture require idempotency, versioning, and ordering policies?
7. How do timeouts, circuit breakers, bulkheads, and retries differ in role?
8. Why can scaling up consumers overload the database instead of improving throughput?
9. What gap between a database commit and message publishing does the Transactional Outbox solve?
10. What does a `StepVerifier` test prove and what does it not prove about the overall system?

When you clearly distinguish reactive libraries from reactive system design, you can use Reactor within its proper scope in each service while designing message boundaries, load control, fault isolation, consistency management, and end-to-end observability so the system remains responsive as load and the environment change.
