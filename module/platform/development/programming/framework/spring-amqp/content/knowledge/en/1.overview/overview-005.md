# Distinguishing Messaging from Synchronous HTTP Calls

In a multi-service system, a single user action often triggers multiple tasks: creating an order, reserving inventory, sending an email, and updating reports. Those tasks can be triggered via **synchronous HTTP calls** or by **sending messages through RabbitMQ**. Both allow services to exchange data, yet they differ in when results are received, how tightly coupled the parties are, and how failures are handled.

This lesson lays the foundation for integrating RabbitMQ with **Spring AMQP**: using `RabbitTemplate` to emit messages, `@RabbitListener` to receive and process them, and `exchange`–`queue`–`binding` for routing. Topics such as publisher confirms, retries, dead-lettering, transactions, and observability are introduced at the level needed to understand differences in reliability; they must be designed explicitly in real implementations.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the **request–response** flow of synchronous HTTP and the **producer–broker–consumer** flow of RabbitMQ.
- Distinguish an HTTP response, a broker confirmation, and a consumer processing acknowledgement.
- Identify timing, failure, latency, data, and scaling dependencies of each approach.
- Choose HTTP, messaging, or a combination of both based on business requirements.
- Read a simple Spring AMQP example and recognize the additional safeguards needed to process messages safely.

## 2. Same Business Use Case, Two Communication Approaches

Suppose a retail system consists of `Order Service` (order management), `Inventory Service` (stock), and `Notification Service` (notifications). When a user creates an order, the system must record the order and request inventory reservation.

### 2.1. Synchronous HTTP Calls: Ask and Wait for an Answer

`Order Service` calls `Inventory Service`'s `POST /reservations` endpoint. In a typical synchronous flow, the caller's code **waits** for the response or a timeout before continuing.

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant O as Order Service
    participant I as Inventory Service
    U->>O: POST /orders
    O->>I: POST /reservations
    Note over O: Wait for response from Inventory
    I-->>O: 200 OK / error / timeout
    O-->>U: Order creation result
```

Notable characteristics:

- The caller can use the **immediate result** from the callee, such as `reserved = true` or `outOfStock`.
- `Inventory Service` must be able to accept requests within the configured timeout. If it is slow or unreachable, `Order Service`'s execution path is affected as well.
- HTTP `2xx` reflects the outcome the endpoint **commits to under its API contract**; it does not automatically prove every downstream task has finished. For instance, `202 Accepted` may simply mean the system accepted the request for later processing.
- The caller must account for timeouts, network errors, HTTP error codes, and the possibility that a request was already processed even though the response was lost. Thus, HTTP retries can also create duplicate operations if the API is not idempotent.

Synchronous HTTP fits when the next decision **depends immediately** on the answer—such as checking permissions or retrieving a quote before confirming an order.

### 2.2. Sending Messages: Handing Off Work for Later Processing

Instead of calling the inventory service directly, `Order Service` emits an `order.created` event to an **exchange** on RabbitMQ. The exchange applies **bindings** to route the message to one or more **queues**. `Inventory Service` receives the message from the queue through a consumer, such as a `@RabbitListener` method.

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant O as Order Service (producer)
    participant B as RabbitMQ (exchange + queue)
    participant I as Inventory Service (consumer)
    U->>O: POST /orders
    O->>O: Record order (PENDING)
    O->>B: Publish order.created
    O-->>U: Order accepted (PENDING)
    Note over B,I: Processing can happen after responding to the user
    B->>I: Deliver message
    I->>I: Process inventory reservation
    I-->>B: Consumer acknowledgment (ack)
```

The diagram illustrates an **asynchronous business flow**, which does not mean the publish call takes zero time. Opening a connection, sending data, and waiting for a **publisher confirm** (if enabled and awaited by the application) still incur latency. The key difference is that the producer **does not need to wait for the consumer to finish business processing** before continuing.

Three moments must be distinguished:

1. **`RabbitTemplate.convertAndSend(...)` call finishes:** the producer application executed the send operation through the client; the method returning **does not prove** the message was safely stored by the broker, routed, or processed by a consumer.
2. **Publisher confirm:** when configured, the broker can confirm it received/handled the publication per the confirm mechanism. A successful confirm **does not mean** the message reached the intended queue or that business logic finished; unroutable messages must be detected separately, for example using `mandatory` and publisher returns.
3. **Consumer acknowledgment (`ack`):** the consumer/container acknowledges message delivery to the broker according to configuration. With Spring AMQP listener container's `AUTO` mode, the container normally acks after the listener executes successfully. An ack **does not automatically** guarantee correctness of all business side effects or transactions in external systems.

For instance, `Order Service` may report `PENDING` immediately after accepting the order; sometime later, `Inventory Service` records whether reservation succeeded or failed. If the UI needs the final outcome, the system must provide status polling, result notifications, or an appropriate orchestration flow.

## 3. Comparison Across Design Criteria

| Criterion | Synchronous HTTP | Messaging via RabbitMQ |
|---|---|---|
| Model | Caller invokes an API directly and typically waits for the result | Producer sends to broker; consumer receives and processes independently in time |
| Immediate feedback | Status code/body per API contract | Publish/confirm result if configured; **not** consumer processing outcome |
| Temporal coupling | Caller generally needs receiver available during the timeout window | Consumer can be temporarily down; queue can hold messages if configured properly |
| When downstream is slow | Increases caller latency, timeouts, and connection load | Messages accumulate in queue; requires monitoring backlog and consumer capacity |
| Error handling | Caller receives errors/timeouts and decides whether to retry or fail | Consumer can retry, nack/requeue, or move to a dead-letter queue per policy |
| Routing | Calls a specific endpoint address | Exchange combines routing key and bindings to reach queues |
| Scaling | Scale API and manage concurrent requests | Scale consumers, tune concurrency/prefetch; queue absorbs traffic bursts within resource limits |
| Ordering and duplicates | Must handle HTTP retries and duplicate requests as needed | Redelivery is possible; processing order may vary with multiple consumers or retries |
| Observability | HTTP status, latency, timeouts, tracing | Publish confirms/returns, queue depth, message age, consumer lag, retries, DLQ, tracing |
| Best suited for | Needing an immediate response to make a decision | Tasks acceptable to finish later, event fan-out, background work, and decoupling load rates |

**Do not equate protocol with flow structure.** HTTP can accept a request and return `202 Accepted` for asynchronous processing; RabbitMQ can also implement request–reply/RPC when waiting for a response is needed. The comparison here is between **calling HTTP and waiting for a business outcome** versus **sending a message for later processing**, not a claim that all HTTP is synchronous or that messaging never waits.

## 4. Code Example: Same Inventory Reservation Requirement

### 4.1. HTTP: Calling Inventory Service's API

Example using Spring Framework 6.1+'s `RestClient`:

```java
@Service
public class InventoryHttpClient {
    private final RestClient client;

    public InventoryHttpClient(RestClient.Builder builder) {
        this.client = builder
                .baseUrl("http://inventory-service")
                .build();
    }

    public void reserve(String orderId) {
        client.post()
                .uri("/reservations")
                .body(Map.of("orderId", orderId))
                .retrieve()
                .toBodilessEntity();
        // Execution reaches here only after receiving/parsing the response.
    }
}
```

Here, `reserve` waits for the HTTP call to complete. Proper timeouts must be configured, errors classified, and retry conditions defined. The example uses an illustrative service address; real environments require appropriate endpoint configuration and service discovery/routing. If inventory returns `409 Conflict` when out of stock, `Order Service` can immediately turn that result into a business decision.

### 4.2. RabbitMQ: Routing an Event with Spring AMQP

The following example uses a **direct exchange**. A message with routing key `order.created` is routed to queue `inventory.order-created` because a matching binding exists.

```java
@Configuration
public class OrderMessagingConfig {
    @Bean
    DirectExchange orderEventsExchange() {
        return new DirectExchange("orders.events", true, false);
    }

    @Bean
    Queue inventoryQueue() {
        return QueueBuilder.durable("inventory.order-created").build();
    }

    @Bean
    Binding inventoryBinding(Queue inventoryQueue,
                             DirectExchange orderEventsExchange) {
        return BindingBuilder.bind(inventoryQueue)
                .to(orderEventsExchange)
                .with("order.created");
    }
}
```

The producer sends a **JSON string** via `RabbitTemplate`. Using a string keeps the example independent of whether a JSON `MessageConverter` is configured for Java DTOs.

```java
@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishOrderCreated(String eventJson) {
        rabbitTemplate.convertAndSend(
                "orders.events", "order.created", eventJson);
    }
}
```

Sample payload (real data should include a unique identifier for the event):

```json
{
  "eventId": "b0c6e46b-3115-4f91-99fa-31ed238cc14e",
  "eventType": "order.created",
  "orderId": "ORD-1001",
  "occurredAt": "2026-11-26T01:00:00Z"
}
```

The consumer in `Inventory Service` listens on the queue:

```java
@Component
public class InventoryOrderListener {
    @RabbitListener(queues = "inventory.order-created")
    public void onOrderCreated(String eventJson) {
        // 1. Parse and validate schema/eventId/orderId.
        // 2. Check whether eventId has already been processed (idempotency).
        // 3. Execute inventory reservation logic within an appropriate transaction.
        // Upon successful execution, the container in AUTO mode will ack.
    }
}
```

These snippets illustrate communication boundaries and do not yet implement inventory business logic or reliability safeguards. Exchange, queue, and binding beans are typically declared to the broker by the Spring AMQP application on startup; in real systems, align on infrastructure ownership and RabbitMQ permission configuration. If multiple services need `order.created`, **each consumer group needing its own event copy** can use its own queue bound to the exchange. Multiple consumers sharing **one queue** generally split work among themselves rather than each receiving a copy.

### 4.3. Why `reserve` and `publishOrderCreated` Are Not Equivalent

```text
HTTP:
Order -> Inventory.reserve(...) -> Inventory processes -> HTTP response
                                  ^ Order waits for result

Message:
Order -> RabbitTemplate -> exchange -> queue ... -> @RabbitListener
         ^ Order only emits message        ^ business logic runs later
```

If Order code publishes an event and immediately assumes **inventory has been reserved successfully**, the application is making an unverified assertion. A sensible state before the consumer confirms the result is `PENDING` or equivalent. To transition to `RESERVED`, Inventory can emit a result event, or Order can query status per the chosen design.

## 5. How Failures Differ

| Scenario | Synchronous HTTP | RabbitMQ / Spring AMQP |
|---|---|---|
| Inventory Service temporarily down | Caller typically sees connection errors or timeouts | Messages accepted by the broker and stored in the matching queue can wait for the consumer to recover |
| Inventory processes too slowly | Caller waits long or times out | Backlog grows; sender can continue until broker/resource limits apply backpressure |
| Business error, e.g., out of stock | API can return a business error/value immediately | Consumer must record failure state and/or emit an outcome event to interested services |
| Consumer crashes mid-processing | Not directly applicable to HTTP client | Unacked message may be redelivered; processing must tolerate duplicates |
| Message matches no binding | Not applicable | Message may not enter any queue; use `mandatory`/returns and monitoring to detect |
| Poison message repeatedly throws exception | Caller can observe per-request errors | Uncontrolled requeue config can loop infinitely; bound retries and configure dead-lettering |

Guarantees in a messaging system depend on **configuration and processing design**:

- **Durable queues** preserve queue definitions across broker restarts; messages also need appropriate persistence (such as persistent delivery mode), broker confirmations, and a broker architecture meeting availability requirements. `durable` alone does not guarantee zero message loss.
- **Publisher confirms** let the producer know the broker confirmed the publication. If a message is routed to no queue, handle **publisher returns** with `mandatory` or an equivalent monitoring mechanism.
- **Consumer ack** marks consumer-side delivery completion; when errors occur, requeue/reject behavior depends on listener configuration and application exception handling. Never ack before critical work is durably recorded.
- **Bounded retries and dead-letter exchange/queue (DLX/DLQ)** separate transient errors from permanently failing messages. Without limits, failing messages can loop and consume resources.
- **Idempotency** lets a consumer handle redelivered messages safely. For example, use `eventId` as a deduplication key and guard state transitions within the same data-persistence transaction.

### 5.1. Pitfall: Database Write Succeeds but Message Fails to Publish

Consider this sequence:

```text
1. Order Service COMMITs the order to the database.
2. Order Service publishes order.created to RabbitMQ.
```

If the process dies between steps 1 and 2, the order exists without an event for Inventory to process. Reversing the order has its own risk: the event is sent and then the order transaction fails. **Sending a message through a broker does not automatically form a single atomic transaction with the database.**

A common solution is the **transactional outbox**: write both the order and an outbox record within the **same database transaction**; a separate process reads the outbox, publishes, and marks or tracks sent records. Publisher confirms and retries help deliver the message to the broker, while consumers must remain idempotent because re-publishing/redelivery can still occur. This illustrates why choosing messaging requires designing reliability rather than simply swapping an HTTP call for `convertAndSend`.

## 6. Choosing the Right Approach for Each Need

| Business Need | Typically Reasonable Option | Reason |
|---|---|---|
| Must know whether an account has permission before returning | Synchronous HTTP | Needs an immediate answer to decide allow/deny |
| Must accurately report in-stock vs. out-of-stock upon purchase confirmation | Synchronous HTTP or an appropriate synchronous flow | Reservation result directly shapes the user response |
| Send confirmation email after an order has been accepted | Messaging | Slow email delivery or transient failures should not block the primary operation |
| Update analytics after an order event | Messaging | Can be consumed later and scaled independently |
| Multiple services need to know a new order was created | Event via exchange to separate queues | Decouples publisher from subscribers and supports fan-out via bindings |
| Long multi-step workflow that may fail midway | Messaging combined with state management / saga where appropriate | Needs state tracking and compensation when steps complete asynchronously |

An example of a common **hybrid** design:

1. The user calls HTTP `POST /orders` to initiate order creation.
2. `Order Service` saves the order in `PENDING` state and writes the event to the outbox in the same transaction.
3. The outbox publisher emits `order.created` via RabbitMQ; `Inventory Service` consumes it and processes reservation.
4. Inventory updates or emits the result; Order transitions state to `RESERVED` or `REJECTED`.
5. The user checks status via HTTP `GET /orders/{id}` or receives a notification once the result is ready.

Therefore, the key selection question is: **does the user or next step need the result right now, or can it accept an in-progress state and receive the result later?** Only after answering that should you evaluate throughput, fault tolerance, operational complexity, and consistency requirements.

## 7. Experimental Verification

When you have a Spring Boot and RabbitMQ environment, experiment in this order:

1. **HTTP:** call the inventory API while Inventory is running; then stop Inventory and observe timeouts/errors on the caller.
2. **Messaging:** publish an `order.created` message while the listener is running; observe the message being consumed and the queue returning to empty.
3. **Paused consumer:** stop the listener while keeping RabbitMQ running and send more messages; observe `ready` messages increasing in the queue and draining once the listener restarts.
4. **Consumer error:** intentionally throw an exception; observe whether the message is requeued, retried, or moved to a DLQ per your actual configuration. Do not assume all configurations behave the same.
5. **Duplicate delivery:** resend the same `eventId` and verify inventory reservation is applied only once when idempotency is implemented.

During observation, log at minimum **`eventId`, `orderId`, correlation/trace ID**, publish status, queue depth (ready/unacked), retry counts, DLQ message count, and listener processing time. For HTTP, compare status codes, error rates, timeouts, and caller-side latency.

## 8. Quick Check

**Question 1.** If `RabbitTemplate.convertAndSend(...)` returns without error, can we conclude that Inventory has successfully reserved the stock?

No. The producer only performed the send step; broker confirmation and business processing outcomes are separate signals.

**Question 2.** Why should a listener be idempotent even when queues and messages are configured as durable?

Because a consumer may complete processing and lose connectivity or crash before acking; the broker can redeliver the message. Durability settings do not eliminate duplicate processing.

**Question 3.** If `Order Service` must immediately return whether stock is available, should it simply emit `order.created` and assume reservation succeeded?

No. The system needs a way to obtain the result in time, such as calling synchronously to reserve stock or adopting a `PENDING` model and communicating the outcome afterward.

## 9. Takeaways

- **Synchronous HTTP:** preferred when the caller needs a direct response to decide the next step; timeouts, retries, and idempotency still matter greatly.
- **RabbitMQ + Spring AMQP:** producer sends messages with `RabbitTemplate`; exchanges/bindings route to queues; `@RabbitListener` handles them on the consumer. Publish success is **different** from business success.
- **Asynchrony carries design cost:** you must manage eventual state, duplicates, retries/DLQs, publish reliability, and observability. In return, the system decouples processing rates and reduces temporal dependencies between services.
