# Asynchronous Messaging and the Limits of Synchronous HTTP Calls

In a small system, calling HTTP from one service to another is often the easiest way to coordinate work. However, when a single request must traverse multiple services, or involves long-running tasks whose results the user does not need immediately, synchronous call chains start showing their limits. RabbitMQ helps separate the time **work is generated** from the time **work is processed**, through exchanges, queues, bindings, and consumers.

This lesson focuses on the architectural decision: **when to keep using synchronous HTTP calls, when to send asynchronous messages through RabbitMQ, and what must be added for the system to be genuinely reliable**.

## 1. Learning Objectives

After completing this lesson, learners can:

- Distinguish **synchronous/asynchronous communication** from **HTTP/AMQP protocols**; understand that HTTP can also be used for asynchronous workflows.
- Explain the limitations of synchronous HTTP chains regarding latency, availability coupling, resources, timeouts, and traffic spikes.
- Describe the publisher → exchange → binding → queue → consumer flow in RabbitMQ.
- Design an order-processing flow where the API returns an early response while post-processing tasks run separately.
- Recognize messaging risks: failed sends, misrouting, duplicate processing, slow processing, uncertain ordering, and persistent errors.
- Select fundamental safeguards such as publisher confirms, consumer acknowledgements, idempotency, transactional outbox, bounded retries, dead-letter queues, and queue monitoring.

## 2. How Do Synchronous HTTP Calls Work?

In **synchronous request–response** communication, the caller sends a request and waits for the callee to respond before continuing work that depends on that result.

For example, the order service must sequentially call the inventory service and the notification service before returning a result to the customer:

```mermaid
sequenceDiagram
    participant C as Customer
    participant O as Order API
    participant I as Inventory API
    participant N as Notification API

    C->>O: POST /orders
    O->>I: HTTP check/reserve stock
    I-->>O: Reservation result
    O->>N: HTTP send email
    N-->>O: Send result
    O-->>C: Order creation response
```

This is a reasonable approach if **the result of each step is truly necessary** to decide whether to accept the request. For instance, before confirming an instant payment transaction, an API may need to know immediately whether the payment provider accepted or declined the transaction.

The problem arises when tasks unnecessary for the initial response, such as sending emails or updating analytics, are also placed on the synchronous path.

### 2.1. Cumulative Latency

Suppose a request has three sequential steps with the following illustrative durations:

| Task | Assumed Duration |
|---|---:|
| Create order in the database | 80 ms |
| Call inventory service | 220 ms |
| Call email service | 500 ms |
| **Minimum total wait time (excluding network and other overhead)** | **800 ms** |

If the email service suddenly takes 5 seconds to respond, the customer may have to wait an extra 5 seconds even though the order record is already created. With parallel calls, latency typically depends on the slowest branch rather than the sum of all branches; however, the request still has to wait for the results the API deems mandatory.

More importantly, **high-percentile latency** (p95, p99) of dependent systems can make a small percentage of requests very slow, even when average duration looks good.

### 2.2. Failure Propagation Along Dependency Chains

When the Order API must call the Inventory API and Notification API to complete a request, an error or timeout in one service can cause the entire request to fail.

To visualize, if four mandatory components each have an independent 99% probability of succeeding for a request, the probability of all four succeeding together is only about:

```text
0.99 × 0.99 × 0.99 × 0.99 ≈ 96.06%
```

This is only an **illustrative model**, because real-world failure probabilities are often correlated, and retries, load balancing, and fallbacks also affect the outcome. The main point is: adding mandatory dependencies on the response path can reduce the overall success rate of the operation.

### 2.3. Resource Consumption While Waiting and Fragility Under Spikes

A waiting HTTP request can hold onto resources such as connections, memory, threads, or asynchronous processing slots, depending on the server model. When thousands of requests are slowed down simultaneously by a downstream service, the system risks exhausting connection pools, thread pools, or internal queues. If components keep retrying aggressively, overload can cascade.

Timeouts are necessary to bound waiting time, but they create a tricky situation:

> A client receiving a timeout **does not mean** the operation on the server definitely did not happen.

For example, the server may have created the order and committed the data, but the connection broke before sending the response. If the client resends `POST /orders` without an idempotency key, the system might create two identical orders.

### 2.4. HTTP Does Not Equal Synchronous Processing

HTTP is merely a protocol for transferring requests and responses. An HTTP API can certainly:

1. Accept a task, persist its state, and respond `202 Accepted`.
2. Process the task in a separate worker.
3. Let the client check via `GET /jobs/{id}`, send a webhook, or notify upon completion.

Therefore, the distinction to recognize is **whether the caller must wait for the business work to finish**, not assuming that using HTTP means synchronous and using RabbitMQ means asynchronous.

## 3. How Does RabbitMQ Change the Communication Flow?

RabbitMQ is a **message broker**: a publisher sends messages to an **exchange**; the exchange applies **bindings** to route messages to one or more **queues**; consumers receive messages from queues and process them.

A design for the `OrderCreated` event might look like this:

```mermaid
flowchart LR
    C["Customer"] -->|"POST /orders"| API["Order API"]
    API --> DB[("Orders + outbox")]
    DB --> P["Outbox publisher"]
    P -->|"order.created"| X{"Topic exchange<br/>orders.events"}
    X -->|"binding: order.created"| Q1[("inventory.reserve")]
    X -->|"binding: order.created"| Q2[("notification.email")]
    Q1 --> I["Inventory consumer"]
    Q2 --> N["Email consumer"]
```

Concepts in the diagram:

| Component | Role |
|---|---|
| **Publisher / producer** | Creates and sends messages describing events or processing requests. |
| **Exchange** | Receives messages from publishers and determines destination queues based on exchange type and bindings. |
| **Routing key** | Value attached by the publisher to a message, such as `order.created`, for the exchange to use when routing. |
| **Binding** | Rule connecting an exchange to a queue. With topic exchanges, bindings can use patterns like `order.*`. |
| **Queue** | Stores messages waiting for consumers to receive, within broker resource and policy limits. |
| **Consumer** | Receives messages, executes business logic, and confirms the processing outcome to the broker. |

In this example, two different queues are both bound with routing key `order.created`. A single order-created event can go to both the inventory consumer and the email consumer. Consumers operate independently: slow email delivery does not necessarily prolong the Order API's response time, nor does it block processing by the inventory consumer.

Two design patterns must be distinguished:

- **One queue, multiple consumers reading together:** normally each message is distributed to one consumer in the competing group. This pattern suits sharing load for **the same type of work**.
- **Multiple queues receiving copies from an exchange:** each queue receives messages routed to it, allowing **multiple independent business functions** to react to an event.

RabbitMQ has `direct`, `topic`, `fanout`, and `headers` exchange types. This lesson uses `topic` to clearly show the relationship between routing keys and bindings; the choice of specific exchange depends on the desired distribution pattern.

## 4. Asynchronous Order Processing Flow

Suppose the business requirement is: save the order immediately, then reserve stock in inventory and send an email. Completing email delivery is **not** a condition for the API to confirm the order record has been created.

A more reliable flow might proceed as follows:

1. Client sends `POST /orders`, along with an idempotency key if the operation risks being resent.
2. Order API validates the data, writes the order record and an **outbox event** record within the **same database transaction**.
3. Once the transaction commits successfully, the API returns the order creation result with an appropriate business status, such as `PENDING_INVENTORY`.
4. Outbox publisher reads unsent events and publishes them to the `orders.events` exchange with routing key `order.created`.
5. RabbitMQ routes the event to the inventory and email queues via bindings.
6. Each consumer handles its own task, persists the business outcome, and then acknowledges (`ack`) the message. If it fails, the system applies the configured retry or dead-letter policy.
7. The client can query order status when needed. Another event such as `InventoryReserved` or `InventoryRejected` can help the order service update the subsequent status.

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Order API
    participant D as Order DB
    participant P as Outbox publisher
    participant R as RabbitMQ
    participant I as Inventory consumer
    participant N as Email consumer

    C->>O: POST /orders
    O->>D: Transaction: save order and outbox
    D-->>O: Commit succeeded
    O-->>C: 201 Created, inventoryStatus=PENDING
    P->>D: Read unsent outbox
    P->>R: Publish OrderCreated
    R-->>P: Publisher confirm
    R->>I: Deliver message from inventory queue
    R->>N: Deliver message from email queue
    I->>I: Reserve stock, prevent duplicate processing
    I-->>R: Consumer ack
    N->>N: Send email, prevent duplicate processing
    N-->>R: Consumer ack
```

In the diagram, the sequence of the two consumers is illustrative only; actual processing may run in parallel or in a different order. The publisher receiving a confirm also **does not mean** consumers have finished the business work.

### 4.1. Which HTTP Status Code to Return?

If the order resource **has been created and durably persisted**, the API can respond:

```http
HTTP/1.1 201 Created
Location: /orders/123
Content-Type: application/json

{
  "orderId": 123,
  "inventoryStatus": "PENDING",
  "notificationStatus": "PENDING"
}
```

If the API **only accepts a request for later processing** and the final resource has not yet been created, `202 Accepted` is usually more appropriate, accompanied by a job ID or URL to check progress. Do not default to `202` for every system using RabbitMQ: the HTTP code must reflect **what has completed at the time of response**.

### 4.2. Designing Message Content

Messages should contain enough data for consumers to understand the event, while avoiding sensitive information or entire objects that may change significantly. For example:

```json
{
  "eventId": "31c57d68-4fbd-4b89-83d1-6243baea62df",
  "eventType": "OrderCreated",
  "version": 1,
  "orderId": 123,
  "occurredAt": "2026-11-28T03:00:00Z",
  "correlationId": "req-77b",
  "items": [
    { "sku": "BOOK-01", "quantity": 2 }
  ]
}
```

- `eventId`: unique identifier of the event to detect duplicate processing.
- `eventType` and `version`: identify the event type and message contract version.
- `orderId`: reference key to the business entity.
- `occurredAt`: timestamp when the event occurred; not a guarantee of when consumers will process it.
- `correlationId`: supports tracing across services.
- `items`: data needed by consumers; include only what is truly necessary.

An **event** like `OrderCreated` describes what happened. A **command** like `ReserveInventory` represents a request for a party to perform an action. Both can be transmitted via RabbitMQ, but naming, responsibilities, and failure handling must fit the business semantics.

## 5. Illustration with Java and Spring AMQP

The minimal example below uses Spring Boot with the `spring-boot-starter-amqp` dependency and a configured RabbitMQ server connection. The code shows how to declare exchanges, queues, bindings, a publisher, and a consumer; business logic, authentication, outbox, and retry policies are left to the application to add.

### 5.1. Declaring Topology

```java
import org.springframework.amqp.core.*;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderMessagingConfig {

    @Bean
    public TopicExchange orderEvents() {
        return ExchangeBuilder.topicExchange("orders.events")
                .durable(true)
                .build();
    }

    @Bean
    public Queue inventoryQueue() {
        return QueueBuilder.durable("inventory.reserve").build();
    }

    @Bean
    public Queue notificationQueue() {
        return QueueBuilder.durable("notification.email").build();
    }

    @Bean
    public Binding inventoryBinding(
            @Qualifier("inventoryQueue") Queue inventoryQueue,
            TopicExchange orderEvents) {
        return BindingBuilder.bind(inventoryQueue)
                .to(orderEvents)
                .with("order.created");
    }

    @Bean
    public Binding notificationBinding(
            @Qualifier("notificationQueue") Queue notificationQueue,
            TopicExchange orderEvents) {
        return BindingBuilder.bind(notificationQueue)
                .to(orderEvents)
                .with("order.created");
    }
}
```

Here, `TopicExchange` receives messages with routing key `order.created` and routes them to **two queues**. `durable(true)` and `QueueBuilder.durable(...)` make the exchange/queue declarations survive broker restarts within the system's storage capabilities; **they are not sufficient on their own to guarantee all messages are durably saved**. You must also consider message delivery mode, publisher confirms, and queue/broker configuration.

### 5.2. Publisher Sending the Event

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishOrderCreated(String eventJson) {
        rabbitTemplate.convertAndSend(
                "orders.events",
                "order.created",
                eventJson
        );
    }
}
```

`eventJson` here is a JSON string already constructed and validated against the message contract. Passing a string as in the example lets the consumer receive a `String` and parse it; if switching to sending/receiving Java objects, configure an appropriate message converter.

**Important note:** `convertAndSend(...)` does not automatically guarantee that a consumer's business task has finished processing. In production systems, the publisher needs mechanisms to track **publisher confirms**, detect **unrouted** messages via mandatory returns or an equivalent approach, and safely retry when publishing fails.

### 5.3. Consumer Receiving and Processing

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InventoryConsumer {
    private final InventoryService inventoryService;

    public InventoryConsumer(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @RabbitListener(queues = "inventory.reserve")
    public void onOrderCreated(String eventJson) {
        inventoryService.reserveOnce(eventJson);
    }
}
```

`InventoryService.reserveOnce(...)` is an **application-implemented business method** responsible for parsing the event, preventing duplicate processing, and updating stock. Under Spring AMQP's commonly used `AUTO` acknowledge mode, the listener container sends an acknowledgement after the listener succeeds; if the listener throws an error, rejection, requeue, or dead-letter behavior depends on container configuration and queue policies. Do not confuse Spring container's `AUTO` with the broker's `autoAck=true` mode, as they have different meanings.

When exact control over ack timing is required, you can configure manual acknowledgement, handle errors, and call `basicAck` or `basicNack` through the RabbitMQ Java client/`Channel`. Only ack **after** the required business changes have been successfully written.

### 5.4. Example of Response Timing

In an outbox design:

- Inside the HTTP request: validate, save order and outbox in one transaction, then respond.
- Outside the HTTP request: publisher turns outbox into a message, inventory and email consumers process it.
- When the customer checks status: Order API reads the current status data; UI can display `PENDING`, `RESERVED`, or `REJECTED` per business logic.

The inventory operation can fail after HTTP returns `201`. Therefore, the product must clearly communicate that **order created** does not necessarily mean **stock successfully reserved**.

## 6. Comparing Synchronous HTTP and Asynchronous Processing via RabbitMQ

| Criterion | Synchronous HTTP Call | Asynchronous RabbitMQ |
|---|---|---|
| Result returned to initiator | Usually receives direct result within one request | Usually only knows request/event was accepted at one stage; business result arrives later |
| Temporal coupling | Caller typically waits for callee | Producer and consumer do not need to run at the same time |
| When consumer is slow | If on the call path, can slow down the client too | Messages can wait in the queue; business processing latency still increases |
| Traffic spikes | Can easily overload service chain if uncontrolled | Queue can absorb load **within capacity limits**; still need throttling and consumer scaling |
| Transient errors | Usually must return error/timeout or retry directly | Can retry later, route to dead-letter, and run compensating actions |
| Extending to multiple functions | Must call additional services or build custom mechanisms | Exchange/binding can deliver one event to multiple independent queues |
| Consistency | Easier to query immediate results, though does not automatically create distributed transactions | Often requires accepting **eventual consistency** across services |
| Observability | Request trace, latency, HTTP status | Adds queue depth, delivery rate, unacked, retry, dead-letter, consumer lag |
| Operational complexity | Centered on timeouts, retries, circuit breakers, service discovery | Adds broker, topology, durability, ack, publisher confirm, idempotency, and backlog handling |

**Neither model is better in all cases.** Synchronous HTTP is usually simpler and suitable when the caller needs an immediate result; RabbitMQ is helpful when work can be processed later, multiple parties need to receive events, or load needs to be regulated between systems.

## 7. What Does RabbitMQ Solve, and Where Are Its Limits?

### 7.1. Decoupling Time Dependencies

The producer can continue after the message is accepted by the broker under the configured guarantee level, rather than waiting for the consumer to finish. Consumers can pause and resume to process messages remaining in the queue, provided the broker and queues are configured and operated with sufficient durability.

Even so, the producer **can still experience slowness or errors** when the RabbitMQ connection is disrupted, the broker applies flow control, queues fill up, or the application waits for publisher confirms. Asynchrony does not eliminate costs and failures; it shifts the dependency boundary elsewhere.

### 7.2. Bounded Load Absorption

For example, for 60 seconds the system receives 1,000 messages/second while consumers only process 600 messages/second. Ignoring overhead and errors, backlog grows by approximately:

```text
(1,000 - 600) × 60 = 24,000 messages
```

When ingress drops to 200 messages/second and consumers still process 600 messages/second, the backlog can shrink at a net rate of 400 messages/second, taking roughly 60 seconds to drain the 24,000 queued messages.

This rough calculation illustrates that a queue **trades peak load for wait time**. If the ingress rate continuously exceeds the processing rate, the queue will grow unbounded in theory and eventually hit memory, disk, or policy limits. You must set alert thresholds, queue limits, publish rate control, concurrency, prefetch, and consumer capacity.

### 7.3. Does Not Guarantee Exactly-Once Processing

In delivery mechanisms with acknowledgements, a common scenario is:

1. Broker delivers message to consumer.
2. Consumer commits changes to the database.
3. Connection drops before the broker receives the ack.
4. Broker redelivers the message to another consumer.

If the consumer simply deducts stock on every delivery, one order can have stock reserved twice. Consequently, systems usually choose **at-least-once delivery** with **idempotent** processing: reprocessing the same `eventId` still creates only one intended business effect.

Design-level example:

```text
BEGIN TRANSACTION
  INSERT (consumer_name, event_id) into processed_events table
  if record already exists -> skip business side effect
  if record is new -> reserve stock for order_id
COMMIT
ACK message
```

The `processed_events` table must have an appropriate unique constraint, and recording the event marker plus updating inventory must happen **atomically within the same transaction scope** if using a transactional database. For external tasks like sending emails or calling payment gateways, additional idempotency keys or deduplication at the target system are required. RabbitMQ itself does not provide an **end-to-end exactly-once** guarantee for all business side effects.

### 7.4. Does Not Automatically Guarantee Business Ordering

Queues maintain storage and delivery ordering under certain rules, but concurrent consumers, retries, redeliveries, and differing processing times can make **completion order** differ from generation order. Do not assume all events across the system are always processed in order simply because they pass through RabbitMQ.

If the business strictly requires per-order ordering, design version/sequence checks by `orderId`, validate state before applying events, limit parallelism per business key, or choose an appropriate partitioning/serialization mechanism. Ordering is a business requirement that must be addressed explicitly.

### 7.5. Does Not Automatically Guarantee Zero Data Loss

A publisher that commits an order to the database and crashes **before publishing** can leave an order existing while consumers never receive the event. Sending the message before committing to the database can likewise cause consumers to see an event for an order not actually persisted.

That is why the transactional outbox appears in the flow in Section 4: the order and event record are committed together, then a background publisher safely sends it. The outbox may send duplicates if it crashes before recording a confirm, so **outbox and consumer idempotency complement each other**.

Durability after publishing also depends on durable queues, persistent messages, publisher confirms, queue type (such as quorum queues), resources, broker policies, and cluster operations. Quorum queues improve queue fault tolerance by replicating data across eligible nodes, but come with overhead and do not replace application error handling.

## 8. Reliability Mechanisms to Distinguish

| Mechanism | Question Addressed | Limitation to Remember |
|---|---|---|
| **Publisher confirm** | To what extent has the broker accepted/processed the publish? | Does not confirm the consumer executed business logic; a positive confirm does not prove a matching queue received the message |
| **Mandatory return / alternate exchange** | What if a message is not routed into the expected queue? | Must be enabled/configured and results handled; sending to a valid exchange alone is not enough |
| **Durable queue + persistent message** | Can data potentially survive a broker crash/restart? | Must consider publish confirmation, queue type, policies, and specific failure modes |
| **Consumer acknowledgement** | Can the broker mark a delivery as processed and remove it from the queue? | Missing ack can cause redelivery; early ack can lose work |
| **Bounded retry** | Are transient errors retried later? | Infinite retries cause loops, increase load, and block other messages |
| **Dead-letter exchange/queue (DLX/DLQ)** | Where do unprocessable messages go for investigation/remediation? | Must configure routing and have monitoring, handling, or replay procedures |
| **Idempotency** | Will redelivering a message double business side effects? | Must be enforced at the appropriate data/external layer |
| **Transactional outbox** | What if the database commits but publishing fails? | Requires outbox relay, retries, cleanup, monitoring, and idempotency |

**Publisher confirm is different from consumer ack.** A confirm is the broker's response about a publish operation; a consumer ack is a response about one message delivery to a consumer. The two mechanisms protect two different segments of the data flow.

### 8.1. Processing Errors and Retry Strategies

Errors can be categorized as:

- **Transient errors:** inventory API disconnected, database overloaded, downstream service unavailable. Retry with backoff and a maximum attempt count.
- **Permanent / invalid errors:** invalid schema, non-existent order, unprocessable data. Route to an error flow or DLQ for investigation instead of looping forever.
- **Expected business failures:** insufficient stock. May be a valid `InventoryRejected` outcome; emit a clear event/record state instead of treating every rejection as a system error.

If a consumer continuously calls `nack(requeue=true)` immediately on error, the same message can return right away and create a **hot loop**. Delayed retries can be built using retry queues + TTL + dead-letter routing, an application-level scheduler, or other supporting mechanisms; clearly define attempt limits and final destination. Dead-lettering does not happen automatically unless the queue is configured accordingly.

### 8.2. Safety Checkpoints When Sending and Receiving

Sketch of several failure scenarios:

| Failure | Possible Consequence | Core Mitigation |
|---|---|---|
| Order DB commits, publisher crashes | Event not yet sent | Transactional outbox and retrying relay |
| Publisher sends, confirm response lost | Uncertain whether broker received it | Safe republish, stable `eventId`, idempotent consumer |
| Exchange receives, no matching binding | No queue processes the event | Verify topology, mandatory return/alternate exchange, monitor unroutable messages |
| Consumer processes successfully then disconnects before ack | Message may be redelivered | Idempotency and ack after commit |
| Consumer hits persistent data error | Backlog grows or message loops infinitely | Bounded retry, DLQ, alerts, and controlled replay tooling |
| Consumer slower than publish rate | Queue depth and wait time increase | Monitoring, scaling processing capacity, load limiting, tuning prefetch |

## 9. Observability, Security, and Operations in Practice

RabbitMQ is useful when operations teams know **where messages are, how long they take, and why they are not progressing**. At a minimum, monitor:

- Count of `ready` (waiting to be delivered) and `unacked` (delivered but not yet acked) messages.
- Publish, deliver, ack, redelivery rates, and actual consumer processing throughput.
- Message age or end-to-end processing time from event generation to business completion.
- Consumer count, broker resource utilization, memory/disk alarms, and flow control signals.
- Messages entering DLQ, retry counts, business failure rate, and unsent outbox records.
- `eventId`, `orderId`, `correlationId` in logs/traces to connect an HTTP request to the entire subsequent flow.

Queue depth is an important signal, **but not sufficient**: an empty queue could mean the publisher failed to send; a large queue could be an expected traffic peak or broken consumers. Correlate with ingress/egress rates and target wait times.

In real deployments, also ensure:

- Use least-privilege accounts and appropriate vhosts; restrict access to the management UI.
- Protect connections with TLS where needed, manage secrets centrally, and never hard-code passwords in source code.
- Configure queue limits, retention policies, TTL, and dead-lettering aligned with business requirements.
- Understand the differences between classic queues and quorum queues when weighing durability, fault tolerance, storage overhead, and cluster operations.
- Test scenarios of broker disconnection, consumer crash, duplicate messages, malformed schema messages, growing backlog, and service restarts.

## 10. Should You Choose Synchronous HTTP or RabbitMQ?

Decide based on **outcome requirements**, not technology preference.

| Scenario | Usually Suitable Approach | Reason |
|---|---|---|
| Logging in and needing authentication status immediately | Synchronous HTTP | Client needs the outcome to decide the next step |
| Looking up products and current stock balance | Synchronous HTTP or dedicated query mechanism | Caller needs data to display immediately; consistency level must be defined |
| Sending email after order creation | Asynchronous RabbitMQ | Email sending time should not block the order creation response |
| Updating analytics when customer views a product | Asynchronous RabbitMQ | Does not need to succeed before returning the page |
| Creating an order and reserving stock | Combine HTTP and events/commands via RabbitMQ | Can create order in a pending state, then update when reservation result arrives |
| Verifying payment to accept an instant transaction | Usually needs a controlled synchronous step, or a clear pending-state workflow | Must not report "payment succeeded" without business proof |
| Syncing changes to multiple independent systems | RabbitMQ with separate queues per business domain | Reduces direct coupling and allows scaling consumers |

A good application often **combines both**. Clients continue using HTTP to submit requests and read state. Independent or deferrable work is moved to asynchronous messaging.

### Pre-Design Question Set

1. Which results **must** the user know before HTTP responds?
2. If a secondary task fails, is the primary task still valid? If yes, how are pending/failed states represented?
3. If the same message is delivered twice, will data be deducted, credited, sent, or charged twice?
4. If the publisher or broker is down, where are messages stored and who is responsible for resending?
5. What is the maximum acceptable backlog, and at what threshold will alerts fire?
6. Must processing preserve strict ordering per order, account, or which business key?
7. Who monitors retries, DLQs, and performs replays after fixing bugs?

If these questions cannot yet be answered, adding RabbitMQ may simply turn synchronous errors into harder-to-observe errors.

## 11. Guided Practice Exercise

**Context:** an online store currently makes an HTTP call to an email system right inside `POST /orders`. When the email service slows down by 10 seconds, the customer also waits 10 seconds.

Proceed in order:

1. **Measure the current flow:** record `POST /orders` response times when the email service is normal, slow, and unreachable. Separate DB save time from email call time.
2. **Move email to RabbitMQ:** create topic exchange `orders.events`, queue `notification.email`, and binding `order.created`. After the order and outbox event commit, return the HTTP response; the outbox publisher sends the event to the email consumer.
3. **Verify decoupling:** stop the email consumer while continuing to create orders. Observe that orders are saved, the queue accumulates messages, and the consumer resumes processing when restarted.
4. **Simulate duplicate processing:** have the consumer perform part of the work and disconnect before acking. Verify that the same `eventId` causes no duplicate side effects thanks to idempotency.
5. **Simulate poison messages:** send a payload missing a required field; apply bounded retries and route to DLQ as configured; verify logs include `eventId` and error reason.
6. **Test load pressure:** emit a burst of messages faster than consumption speed, monitor `ready`, `unacked`, ack rate, and processing duration; define alert thresholds, throttling policies, and how to scale consumer capacity.

**Expected result:** when email is slow or down, HTTP response time no longer directly depends on email sending time; pending work remains observable and is processed when the consumer recovers, within the system's configured guarantees. If outbox, publisher confirms, unroutable return handling, and idempotency are not yet implemented, clearly document them as gaps to resolve before production deployment.

## 12. Key Takeaways

- **Synchronous** refers to the caller having to wait for a result; **HTTP** is a protocol that can serve both synchronous and asynchronous workflows.
- RabbitMQ decouples producers from consumers via **exchanges, bindings, and queues**. Producers do not necessarily wait for consumers to finish work.
- Moving to asynchronous processing typically reduces response time for non-mandatory tasks, at the cost of managing **pending states, eventual consistency, and post-response failures**.
- **Publisher confirms**, **consumer acks**, **outbox**, **retry/DLQ**, and **idempotency** have distinct responsibilities; no single mechanism guarantees the entire processing flow is accurate under all conditions.
- Queues help buffer load within **limits**. A system operates well only with backlog observability, consumer capacity, security policies, and failed-message handling workflows.

In the upcoming lessons of the RabbitMQ module, these concepts serve as the foundation for diving into exchanges, queues, bindings, routing, publisher confirms, acknowledgements, retries, dead-lettering, quorum queues, performance, and cluster operations.
