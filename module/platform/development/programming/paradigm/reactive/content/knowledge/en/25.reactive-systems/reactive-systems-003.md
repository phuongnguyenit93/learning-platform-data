# Asynchronous Boundaries Between Components and Services

In **REACTIVE_PROGRAMMING**, `Mono` and `Flux` describe asynchronous data streams under the `Publisher–Subscriber` contract. Within a single application, operators can propagate demand and cancellation across multiple processing steps. However, when a stream crosses boundaries between components or services—for example, from a service to an HTTP client, a message broker, or a consumer in another process—the semantics are no longer just an in-JVM pipeline.

Asynchronous boundaries allow components to operate independently in terms of time and scalability. In return, they introduce challenges around protocols, queues, acknowledgements, ordering, network failures, duplicates, and distributed observability. Good design must clearly define who owns data at each point in time, when an operation is considered complete, and how the system responds when the receiver is slow or temporarily unavailable.

## 1. What Is an Asynchronous Boundary?

An asynchronous boundary arises when the sender does not need to wait for the receiver to finish all work on the same calling thread. Instead of calling a function directly and receiving a result immediately, the sender dispatches a message, creates a task, or subscribes to a Publisher to receive the result later.

There are two common types of boundaries:

- **In-process:** a Publisher is handed off across schedulers or internal queues. Components still share memory and can coordinate via Reactive Streams.
- **Across networks or processes:** data is serialized into an HTTP message, broker record, or RPC protocol. Both sides have separate memory, lifecycles, and failure modes.

```text
In-process boundary

Publisher -> operator -> queue/scheduler -> Subscriber
              request(n) and cancel can propagate through the chain

Cross-service boundary

Service A -> HTTP / broker / RPC -> Service B
     |                                |
     +---- protocol and state --------+
           managed over the network
```

A `Mono` or `Flux` can wrap a network operation, but `request(n)` does not automatically become a Reactive Streams message sent to a remote service. Over the network, both sides must rely on protocol semantics or application-level contracts to throttle data.

## 2. Choosing Request-Response vs. Message/Event

Not every interaction between services needs the same kind of asynchrony.

| Interaction Type | What Does the Sender Wait For? | Appropriate When | Key Considerations |
|---|---|---|---|
| HTTP request-response | The response for that specific request | A result is needed to continue the current decision | Timeouts, retries, connection pools, and deadlines |
| Asynchronous RPC | The remote call result via a Publisher | Typed APIs and explicit errors are needed | Cancellation does not guarantee rolling back already executed work |
| Fire-and-forget | May wait only for receipt acknowledgement or not wait at all | Auxiliary tasks where immediate results are unnecessary | Must define where work is persisted and how failures are observed |
| Message queue | Broker confirms receipt/storage of the message | Decoupling send time from processing time | Consumer lag, retention, ack, and retries |
| Event stream | Consumers read events by offset/sequence | Event history and multiple independent consumers are needed | Partitioning, ordering, replay, and schema evolution |

HTTP request-response is generally suitable when service A needs a result to answer its caller. Message/event communication is suitable when service A only needs to publish an event that has occurred and consumers can process it later. Using messages does not automatically make the system faster; it shifts part of the waiting time into queues and consumers.

For example, when creating an order:

- `ReserveInventory` is a command requesting a service to perform an action and typically requires an accept/reject result.
- `OrderCreated` is an event notifying that the order has been created successfully; consumers such as email, analytics, or fulfillment can process it independently.

A command describes what the sender wants the receiver to do. An event describes what has happened. `OrderCreated` should not be emitted before the order state has actually been persisted successfully.

## 3. Wrapping a Remote HTTP Call in a Mono

With Spring WebFlux, `WebClient` returns `Mono` or `Flux`, allowing HTTP calls to participate in a pipeline without blocking request-handling threads:

```java
Mono<Reservation> reservation = webClient.post()
    .uri("/reservations")
    .bodyValue(command)
    .retrieve()
    .bodyToMono(Reservation.class)
    .timeout(Duration.ofSeconds(2));
```

This code describes an asynchronous request-response. Upon subscription, WebClient executes the request and emits a result or error. `timeout` sets an application-side deadline for the Publisher; when expired, the pipeline emits a timeout error and cancels the upstream subscription according to Reactor mechanics.

Remote calls can be composed with other steps:

```java
Mono<OrderView> createOrder(CreateOrder command) {
    return orderRepository.createPending(command)
        .flatMap(order -> inventoryClient.reserve(
                new ReserveCommand(order.id(), order.items())
            )
            .timeout(Duration.ofSeconds(2))
            .flatMap(reservation ->
                orderRepository.confirm(order.id(), reservation.id())
                    .thenReturn(OrderView.confirmed(order, reservation))
            )
        );
}
```

The repository and client methods in the example are assumed to return reactive Publishers. If internally they invoke blocking JDBC or a blocking HTTP client, wrapping the result in `Mono` does not automatically make the blocking operation non-blocking; a reactive driver must be used or the blocking call isolated on an appropriate scheduler.

## 4. What Does a Timeout at a Remote Boundary Mean?

A timeout indicates the caller did not receive a result within the configured limit. It does not prove the remote service has not executed the operation.

For example, service B might have persisted the reservation successfully while the response was lost on the network. Service A times out and does not know whether the operation committed. If A resends the command, B could create a second reservation unless the API implements idempotency.

For requests with side effects, use a stable idempotency key:

```java
Mono<Reservation> reserve(ReserveCommand command) {
    return webClient.post()
        .uri("/reservations")
        .header("Idempotency-Key", command.commandId().toString())
        .bodyValue(command)
        .retrieve()
        .bodyToMono(Reservation.class)
        .timeout(Duration.ofSeconds(2));
}
```

The receiving service must store the key along with the result or processing status so a retry does not produce a second side effect. The key must represent the same business intent; do not generate a new UUID on every retry, because each attempt would then become a different command.

## 5. Cancellation Is Not Equivalent to Remote Rollback

Within an in-process pipeline, `cancel()` asks upstream to stop emitting and release work if possible. Over HTTP or a message broker, cancellation can only map to closing the response, aborting the request, or stopping consumption. It does not automatically undo a transaction already committed in another service.

Distinguish among:

- **Stop waiting:** the caller no longer waits for a response.
- **Stop transmitting:** the client closes or stops reading the connection/stream.
- **Stop processing:** the service detects the cancel request and may halt unfinished work.
- **Business compensation:** the service executes a compensating action or transaction rollback under its own rules.

These steps are not synonymous. An already committed operation cannot be undone simply by canceling the subscription at the caller. For multi-service workflows, a state model and compensating actions are required if business rules call for undoing work.

## 6. Message Brokers Create Storage and Time Boundaries

A message broker allows producers to send records that consumers can read later. The broker can store messages durably, distribute them to multiple consumer groups, and retain data for replay depending on configuration.

```text
Service A
   |
   | publish OrderCreated
   v
Message broker / topic
   |
   +------> Consumer email
   |
   +------> Consumer analytics
   |
   +------> Consumer fulfillment
```

Producers and consumers do not need to be active at the same time. However, data must reside somewhere during the wait: in the broker log, queue, producer buffer, or another store. If consumers remain slow for a long period, consumer lag increases and data may approach broker retention or capacity limits.

A publish acknowledgement typically indicates only that the broker received or persisted the record under the configured guarantee level. It does not mean all consumers have finished processing the event. If business logic needs to know consumers finished, a separate response/acknowledgement, workflow state, or result event is required.

## 7. Designing a Message Envelope

Messages crossing service boundaries should carry sufficient metadata for identification, ordering, tracing, and schema evolution. An envelope can include:

```java
record EventEnvelope<T>(
    UUID eventId,
    String eventType,
    int schemaVersion,
    String aggregateId,
    long sequence,
    Instant occurredAt,
    String correlationId,
    String causationId,
    T payload
) {}
```

Field purposes:

| Field | Purpose |
|---|---|
| `eventId` | Unique identifier to detect duplicate messages |
| `eventType` | Identifies the type of event |
| `schemaVersion` | Selects a compatible schema/decoder |
| `aggregateId` | Groups events belonging to the same business entity |
| `sequence` | Detects missing, duplicate, or out-of-order events within an aggregate |
| `occurredAt` | Timestamp when the event occurred according to the business source |
| `correlationId` | Links multiple operations belonging to the same workflow |
| `causationId` | Points to the command/event that caused this event |
| `payload` | Business data of the event |

Timestamps should not be used as a strict total order across multiple producers because clocks can drift and multiple events can share the same timestamp. A source-owned sequence within an aggregate or partition is generally more reliable for local ordering.

## 8. Delivery Guarantees and Duplicate Handling

Distributed systems typically choose among delivery semantics:

| Semantics | Characteristics | Trade-offs |
|---|---|---|
| At-most-once | Messages may be lost but are not redelivered under this policy | Suits data that can tolerate loss; unsuitable for critical business events |
| At-least-once | Messages are redelivered until acknowledged as configured | Can cause duplicate processing; consumers require idempotency |
| Narrowly scoped exactly-once | Certain brokers/transactions can guarantee once-only processing within a supported scope | Does not automatically provide exactly-once for all side effects across services and databases |

With at-least-once delivery, a consumer may receive the same event multiple times—for instance, after writing data but before committing the offset or when an ack is lost. Consumers should use `eventId` to deduplicate or design idempotent operations.

A common pattern records an inbox/deduplication entry and updates business data in the same database transaction:

```text
BEGIN TRANSACTION
  INSERT inbox(event_id) if not exists
  if event_id is new:
      update business state
COMMIT
ACK message
```

If the event was already processed, the consumer skips the side effect and still acknowledges the message per policy. Recording the inbox entry and applying the business change must share a consistent transaction boundary; if the two steps reside in separate stores without a shared transaction, a different coordination design is needed.

## 9. Avoiding Dual-Write with Transactional Outbox

A common mistake is updating the database and publishing an event in two separate operations:

1. The database transaction commits successfully.
2. The application crashes before publishing the event.

In that case, state has changed yet consumers never receive the event. Reversing the order can also emit an event for an uncommitted database change.

Transactional Outbox closes this gap by writing business data and an outbox record in the same transaction:

```text
BEGIN DATABASE TRANSACTION
  UPDATE orders SET status = 'CONFIRMED'
  INSERT INTO outbox(event_id, event_type, payload, created_at)
COMMIT

Outbox relay reads unsent records
   -> publishes to broker
   -> marks sent / saves checkpoint
```

The relay may republish if it fails after the broker receives the record but before marking the outbox entry sent. Therefore, consumers still need idempotency. The outbox guarantees business state and publishing intent are saved atomically in the database; it does not by itself guarantee consumers receive the event strictly once.

## 10. Event Ordering and Partitions

Brokers typically guarantee ordering only within a specific scope, such as a partition or queue. If events for the same aggregate must be processed in order, route them using the same key—usually `aggregateId`.

```text
Topic: orders

Partition 0: order-A seq 1 -> seq 2 -> seq 3
Partition 1: order-B seq 1 -> seq 2
Partition 2: order-C seq 1 -> seq 2
```

Consumers can process different partitions in parallel, while preserving order within each partition if business rules require it. If a consumer feeds records into an unbounded `flatMap`, tasks may finish out of order even though the broker delivered records in order.

Example preserving processing order within a partition using Reactor:

```java
Flux<Void> processing = records
    .concatMap(record -> handle(record));
```

To parallelize across keys, group by partition or aggregate and process each group sequentially. Do not use `concatMap` across an entire topic if that unnecessarily degrades throughput; identify the exact scope requiring ordering.

A sequence number in the payload helps consumers detect gaps or duplicates. If sequence 12 arrives while the current state is 10, the consumer can wait for sequence 11, request replay, or route the event to an exception handler instead of applying it out of order.

## 11. Backpressure Across a Broker Needs Dedicated Mechanisms

Reactive Streams `request(n)` does not automatically propagate across broker protocols to remote producers. Broker consumers typically throttle read volume via fetch size, prefetch, outstanding record counts, partition pause/resume, or commit/ack timing.

When consumers are slow, you can apply:

- Reduce fetch size or prefetch counts.
- Cap record-processing concurrency inside the application.
- Pause partitions when internal queues reach a threshold and resume when backlog shrinks.
- Cap the number of in-flight messages awaiting ack/commit.
- Use bounded internal queues and define full-queue behavior.
- Scale consumers if partitions remain available and downstream dependencies have capacity.
- Reject or route to a dead-letter queue when an event cannot be processed after the retry policy.

Do not pull the entire backlog from the broker into an unbounded queue in the JVM. That merely moves backlog from the broker into application heap, forfeiting durable storage benefits and risking `OutOfMemoryError`.

## 12. Failures, Retries, and Dead Letter Queues

Consumers can encounter transient errors such as database timeouts or connection failures. Other errors cannot be resolved by retrying, such as malformed schema payloads or data violating business rules.

A handling policy should distinguish:

1. **Bounded retry:** for transient errors, with backoff and jitter.
2. **No retry:** for invalid input or business errors that cannot self-heal.
3. **Dead Letter Queue (DLQ):** route unprocessable messages to a dedicated store for investigation or manual handling.
4. **Quarantine:** isolate message types or producers causing widespread failures.
5. **Alerting:** alert when retry counts, consumer lag, or DLQ volume spike abnormally.

Retrying a poisoned message infinitely can block a partition and prevent valid subsequent messages from being processed if partition order must be preserved. Retries need time and count limits, followed by an explicit decision on DLQ, controlled skip, or pausing the consumer.

In a Reactor pipeline, `retryWhen` can handle errors from the message-processing Publisher. However, ack/commit decisions must coordinate with the broker connector. Do not ack a message before business side effects are durably saved when semantics require at-least-once delivery.

## 13. Propagating Correlation and Trace Context Across Service Boundaries

Logs inside individual services are insufficient to reconstruct an asynchronous workflow spanning multiple processes. Each request/event should carry a correlation ID and appropriate trace context.

- HTTP can propagate trace context via standard headers such as `traceparent` and baggage per observability policy.
- Message brokers can store trace context in record headers.
- `correlationId` links business steps even after a technical trace ends or when a new trace starts at a consumer.
- `eventId` uniquely identifies a message for deduplication and lookup.
- `causationId` traces back to the command or event that produced the current message.

Reactor Context can retain metadata per subscription within a pipeline, but Context does not automatically cross the network. When publishing HTTP requests or broker messages, the application must extract context into headers/envelopes; the receiving side must restore context when starting a new pipeline.

Do not place sensitive data such as tokens, credentials, or private payloads in correlation headers. Propagate only permitted identifiers and baggage.

## 14. Schema Evolution at Service Boundaries

Producers and consumers may be deployed at different times. Older consumers may read newer events, or newer producers may send events to un-upgraded consumers. Thus, a message schema is a longer-lived contract than an internal Java type.

Key guidelines:

- Adding optional fields with defaults is generally more backward-compatible than renaming or deleting fields.
- Do not change the meaning of a field while keeping the same schema version.
- Consumers should ignore unknown fields if the format and serializer permit.
- For breaking changes, introduce a new event type/version or use a transition period.
- Test contracts between producers and consumers with versioned payloads.
- Align old-schema retention duration with broker retention and replay capabilities.

Do not rely solely on Java class names as the message contract. Packages or internal structures can evolve independently of contracts stored long-term in a broker.

## 15. Testing Asynchronous Boundaries

Tests must cover both internal Publishers and cross-service protocols.

### Testing HTTP Pipelines

With WebClient, use a mock server to test requests, responses, timeouts, and errors. Use `StepVerifier` to verify `Mono`/`Flux` signals rather than only inspecting objects by blocking.

### Testing Message Contracts

- Verify events have valid `eventId`, type, version, aggregate key, and payload.
- Ensure consumers can deserialize payloads emitted by producers.
- Verify consumers handle the same event twice without duplicating side effects.
- Test missing sequences, duplicate sequences, and out-of-order events.

### Testing Failures and Load

- Broker temporarily unavailable during publish.
- Consumer crashes after writing to the database but before ack.
- Producer publishes successfully but the relay has not yet marked the outbox entry.
- Slow consumer causes lag growth and internal queues hit limits.
- Poison messages are routed to DLQ after finite retries.
- Cancellation or shutdown occurs mid-message processing.

### Testing Durability

Verify outbox records survive process restarts, relays resume publishing, and consumers deduplicate replayed events. These tests typically require database/broker test containers or an integration environment; mocking a Publisher cannot prove a broker's durable storage semantics.

## 16. Choosing Boundaries by Business Requirement

| Requirement | Suitable Boundary | What Must Be Designed |
|---|---|---|
| Immediate result needed to decide the next step | HTTP/RPC request-response | Deadlines, timeouts, safe retries, and fallbacks |
| Notify multiple consumers of an event | Event broker/topic | Event schema, retention, idempotency, and consumer lag |
| Long-running task continuing after caller disconnects | Queue/command processing | Task state, ack, retries, and result querying |
| History needed for replay | Event log/stream | Offsets, partitions, schema evolution, and retention |
| Multi-step workflow across services needing compensation | Saga or workflow | State machine, correlation, timeouts, and compensating actions |
| Consumer slower than producer | Broker with pull/pause and finite queues | Prefetch, concurrency, retention, and overload policy |

Do not convert every internal call into a message just to be "asynchronous." If the caller needs an immediate response, reactive request-response can be simpler and easier to observe. Conversely, do not keep an HTTP request open for long-running work the caller does not need to wait for; a durably persisted command with task status may be a better fit.

## 17. Asynchronous Boundary Design Checklist

Before implementation, determine:

1. Is this a command, query, or event? Does the sender need a business outcome or only acceptance confirmation?
2. Is the boundary within the JVM or across a network/process?
3. Where is data stored while consumers are slow or offline?
4. What are the delivery semantics; at which points can duplicates arise?
5. Do events/commands carry stable IDs, correlation, causation, and version?
6. At what scope is ordering required: system-wide, aggregate, or partition?
7. Is backpressure or flow control enforced via demand, fetch/prefetch, pause/resume, or rate limiting?
8. Are queues and retention bounded; what happens when full or expired?
9. Do timeouts, retries, DLQ, and idempotency work together coherently?
10. Does cancellation merely stop waiting or require compensating actions for committed side effects?
11. Is trace context propagated across HTTP/message headers and restored at consumers?
12. Are contract tests, duplicate tests, replay tests, and overload tests in place?

Asynchronous boundaries give components and services temporal independence, but they also create a distributed contract covering data, delivery, ordering, errors, and state. Reactive Streams manages demand within a pipeline; HTTP and brokers have their own flow control, acknowledgements, and buffering. When you pick the right interaction style, bound queues, design idempotency, manage schemas, and propagate trace context, the system can continue operating when a component slows down or temporarily disconnects while preserving business correctness.
