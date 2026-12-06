# Distinguishing Commands, Events, and Reply Messages in RabbitMQ

## 1. Why Distinguish Them?

When building asynchronous messaging systems with RabbitMQ, we often encounter three sentences that sound similar:

- **Command:** "Reserve 2 items for order O-102."
- **Event:** "Order O-102 has been created."
- **Reply/Response:** "Inventory check request for O-102 returned `AVAILABLE`."

All three can be represented as an AMQP message and sent through exchanges, queues, and bindings. **RabbitMQ does not automatically classify messages into commands, events, or replies.** The difference comes from *business intent, data contract, receiver, and handling*, rather than from a special queue type or a broker-enforced field.

Recognizing these three message types properly clarifies responsibilities across services, guides routing choices, determines who needs to process what, establishes when a result must be awaited, and prevents duplicate side effects when RabbitMQ redelivers messages.

### Learning Outcomes

After this lesson, you can:

1. Identify commands, events, and replies from phrasing in the same business context.
2. Explain who the responsible receiver is for each message type.
3. Choose an appropriate exchange–queue–binding model for sending commands, publishing events, and replying to requests.
4. Illustrate all three types using Java/Spring AMQP.
5. Distinguish business replies from publisher confirms and consumer acknowledgements.
6. Handle common scenarios: duplicate messages, missing replies, timeouts, retries, and multiple subscribers.

## 2. Recap: How RabbitMQ Transfers Messages

In AMQP 0-9-1, a publisher typically sends a message to an **exchange** along with a **routing key**; the exchange uses **bindings** to route to one or more **queues**. Consumers receive messages from queues and process them. With the default exchange model, a publisher can also send directly by queue name via the routing key.

~~~text
Publisher ──(message + routing key)──> Exchange
                                         │
                                (binding/routing)
                                         │
                                  Queue A / Queue B
                                         │
                                      Consumer
~~~

Three common exchanges:

| Exchange | How It Routes | Usage Example |
| --- | --- | --- |
| `direct` | Routing key must match binding key | Send request to the inventory service's queue |
| `topic` | Routing key matches patterns like `order.*` or `order.#` | Share events with interested services |
| `fanout` | Broadcast to all bound queues, ignoring routing key | Broadcast notifications to multiple independent groups |

**Note:** Exchanges are not where consumers normally fetch messages directly; consumers read from **queues**. Two consumers reading from *one queue* typically split message deliveries (competing consumers). If **two services must both receive every event**, each service needs its own queue bound to the event-publishing exchange.

## 3. Quick Comparison of the Three Message Types

| Criterion | Command | Event | Reply/Response |
| --- | --- | --- | --- |
| Meaning | Requests an action **not yet performed** | Announces something **that has happened** | Returns a result for **a prior request** |
| Naming convention | Imperative verb: `ReserveInventory`, `CreateInvoice` | Past-tense fact: `OrderPlaced`, `InventoryReserved` | Request outcome name: `InventoryLookupResult` |
| Who emits it? | Party needing another party to do work | Owner of the business fact | Party handling the request |
| Who receives it? | One responsible **logical processing role**; may have multiple instances sharing a queue | Zero or more interested subscribers; each independent subscriber has its own queue | The party that sent the corresponding request |
| Expectation | Work is executed or failure reported per contract | Subscribers react on their own if needed; publisher does not require them to reply | Can be matched to the request via `correlationId` |
| Connection style | Often one-way, optionally with asynchronous outcome | One-way broadcast, usually supporting adding subscribers | Request/reply; has timeout and sometimes blocking wait |
| Typical risks | Duplicate execution on retry, unhandled command | Subscriber misses or processes event twice | Late reply, lost reply, timeout, mismatched reply across requests |

A quick reading rule:

- **"Do X"** → usually a *command*.
- **"X happened"** → usually an *event*.
- **"Here is the result for request Y"** → usually a *reply*.

Message names suggest intent **but are not enough to define semantics**. For instance, `PaymentCompleted` can be a valid event; if a producer sends `PaymentCompleted` to *command* the payment service to execute a transaction, the naming is misleading.

## 4. Command — Requesting a Party to Perform an Action

### 4.1. Nature and Responsible Party

Suppose `Order Service` needs the inventory service to reserve stock for order O-102. It sends a `ReserveInventory` command that might contain:

~~~json
{
  "messageId": "cmd-8f31",
  "type": "ReserveInventory",
  "orderId": "O-102",
  "sku": "SKU-RED-01",
  "quantity": 2,
  "requestedAt": "2026-11-28T04:20:00Z"
}
~~~

In this example, **Inventory Service** is responsible for handling it. The system can run multiple Inventory Service instances all reading queue `inventory.reserve` to increase throughput; each delivery from the queue goes to only one consumer at a time, though RabbitMQ can still redeliver it if unacknowledged.

A command usually describes *what needs to be done*, so the questions to answer are:

- Which service has the authority and responsibility to execute it?
- If the command is resent or RabbitMQ redelivers it, is the action safe?
- Does the sender need to know "request accepted", "processing finished", or only learn the final outcome in another step?
- How do business-data rejections (`OUT_OF_STOCK`) differ from transient failures (database connection lost)?

**A command does not guarantee success by default.** For example, `ReserveInventory` can be rejected due to insufficient stock. The handler might emit `InventoryReservationRejected` as an event, return a failure response, or use another agreed outcome mechanism.

### 4.2. Common Routing

A simple design:

~~~text
Order Service
    │  command: ReserveInventory
    │  routing key: inventory.reserve
    ▼
Direct exchange: app.direct
    │  binding: inventory.reserve
    ▼
Queue: inventory.reserve
    │
    ├── Inventory instance 1
    └── Inventory instance 2     (same logical processing group)
~~~

Using a `direct` exchange is usually easy to follow because a command targets a specific capability. However, RabbitMQ does not require commands to use `direct`; the concrete topology can vary as long as the contract is clear.

**Avoid broadcasting a command with side effects** to multiple independent queues if the intent is to execute the action once. For instance, fanning out `ChargeCreditCard` to three services could result in charging three times.

### 4.3. Preventing Duplicates

RabbitMQ can redeliver a command that has not been acknowledged by a consumer. Therefore, commands with side effects such as deducting funds, reserving stock, or issuing invoices require **idempotency**: repeatedly processing the same request produces no extra side effects.

A common approach is using a stable `messageId` or `idempotencyKey`, recording processed requests in the consumer's database, and coordinating that marker with the business operation inside a single transaction. Never rely on assuming the consumer will "probably only receive it once."

## 5. Event — Announcing a Fact That Has Happened

### 5.1. Nature and Extensibility

After Order Service successfully saves an order, it can emit `OrderPlaced`:

~~~json
{
  "eventId": "evt-61a2",
  "type": "OrderPlaced",
  "version": 1,
  "orderId": "O-102",
  "totalAmount": 450000,
  "currency": "VND",
  "occurredAt": "2026-11-28T04:20:03Z"
}
~~~

This is **a fact that has happened**; the publisher does not dictate what specific work subscribers must perform. Billing Service can create an invoice, Notification Service can send an email, and Analytics Service can update dashboards. New subscribers can be added later without modifying the order-creation flow, provided the event contract stays stable enough.

~~~text
Order Service
    │  event: OrderPlaced
    │  routing key: order.placed
    ▼
Topic exchange: domain.events
    ├── binding: order.placed ──> billing.order.placed ──> Billing Service
    ├── binding: order.placed ──> notify.order.placed  ──> Notification Service
    └── binding: order.#      ──> analytics.orders     ──> Analytics Service
~~~

Three queues receive **three independent deliveries** of the event. If Billing Service starts a second instance and both instances read from `billing.order.placed`, they **split work** within that queue; they are not two independent subscribers each processing every event.

### 5.2. An Event Is Not a Mandatory Processing Call

A subscriber may ignore an event type, handle it per its own business rules, or go offline temporarily. The publisher should not wait synchronously until all subscribers finish before considering an event "to have happened."

Distinguish clearly:

- `OrderPlaced`: the order has been created — an event.
- `SendOrderConfirmationEmail`: request the email system to send a confirmation — a command.
- `OrderConfirmationEmailSent`: the email has been sent — an event.
- `SendEmailResult` returned directly to the original request — a reply.

An event can sometimes be named similarly to the outcome of a command, such as `InventoryReserved` following `ReserveInventory`. **It is still an event** if it announces a state that occurred to interested parties, rather than being a reply meant exclusively for the requester.

### 5.3. Event Contract

An event should carry enough data for subscribers to understand the context, while avoiding unnecessary sensitive or internal data. Useful fields typically include:

| Field | Role |
| --- | --- |
| `eventId` | Detect duplicate event processing |
| `type`, `version` | Identify event type and schema version |
| `aggregateId` / `orderId` | Link to the business entity |
| `occurredAt` | Timestamp when the event occurred in business terms |
| `correlationId` / `causationId` (if needed) | Trace a processing chain across multiple services |

Do not alter the meaning of an existing event in a way that breaks running subscribers. Manage schema versions and compatibility rules when changes are needed.

**Watch the "has happened" milestone:** if you have only sent an order-creation request and have not persisted it successfully, emitting `OrderPlaced` is semantically wrong. For systems that must update a database and emit events durably, consider **transactional outbox** to avoid cases where the database commits but the process dies before publishing.

## 6. Reply/Response — Outcome for a Specific Request

### 6.1. How Does a Reply Differ from an Event?

A request might ask for current stock:

~~~json
{
  "requestId": "req-903",
  "type": "LookupInventory",
  "sku": "SKU-RED-01"
}
~~~

The inventory service returns the result:

~~~json
{
  "requestId": "req-903",
  "type": "InventoryLookupResult",
  "sku": "SKU-RED-01",
  "availableQuantity": 15
}
~~~

A reply **corresponds to one request**, so it does not need to be broadcast to every subscriber. The requester normally waits for the matching result and bounds the waiting time.

Commonly used AMQP properties are:

- `reply-to`: address where the requester wants to receive the reply.
- `correlation-id`: value helping the requester identify which request a reply belongs to.
- `message-id`: unique identifier of the message if the application needs tracking.
- `expiration` / application deadline and requester timeout: help bound stale requests (must be configured properly, not treated as an absolute guarantee).

`reply-to` and `correlation-id` are **AMQP message properties**; the `requestId` field in the JSON above is a **business contract field**. Both levels can work together without requiring identical names or values.

### 6.2. Request/Reply Flow via RabbitMQ

~~~mermaid
sequenceDiagram
    participant O as Order Service
    participant R as RabbitMQ
    participant I as Inventory Service
    O->>R: Request LookupInventory (reply-to, correlation-id)
    R->>I: Deliver request from inventory.lookup
    I->>I: Look up inventory
    I->>R: Reply InventoryLookupResult
    R-->>O: Route reply to reply-to
    Note over O: Match reply to request and check timeout
~~~

In manual RPC, the requester sends the request with `reply-to` and `correlation-id`. The responder reads `reply-to` to know where to send the result and echoes `correlation-id` so the requester can correlate it. **Processing completion cannot be inferred solely from consumer ack or publisher confirm.**

Spring AMQP provides `RabbitTemplate.convertSendAndReceive(...)` to manage request/reply and correlate replies to requests. When the broker supports it, Spring AMQP can default to **Direct Reply-To** (`amq.rabbitmq.reply-to`), avoiding creating a dedicated reply queue per request.

**Important limitation:** Direct Reply-To has **at-most-once** reply delivery semantics: if the requester disconnects, the reply can be lost. When durable reply storage is needed, consider a regular reply queue or switch to an asynchronous stateful outcome mechanism instead of assuming every reply will always be received.

### 6.3. A Timeout Does Not Prove the Request Failed

Suppose a requester waits three seconds and times out. There are at least three possibilities:

1. The request never reached the processing service.
2. The service processed it successfully, but the reply has not arrived or was lost.
3. The service is processing slowly and will send the reply after the requester has timed out.

Therefore, **timeout means "outcome unknown"**, not "operation definitely failed." If retrying a command with side effects, attach an idempotency key and have a way to reconcile outcomes to avoid doing the work twice.

Request/reply over a broker still makes the requester **wait** when using a synchronous API; do not use long-running RPC for workflows taking many minutes. For long tasks, sending a command, persisting job state, and emitting a result event later is usually more appropriate.

## 7. Spring AMQP Example: Three Patterns in the Same System

The following example uses Spring Boot with `spring-boot-starter-amqp`. To focus on message flow, payloads are simplified to `String`; in real applications, use DTOs/JSON with schemas and metadata as shown above. The business services inside listeners represent illustrative application code.

### 7.1. Declaring Exchanges, Queues, and Bindings

~~~java
import org.springframework.amqp.core.*;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MessagingTopology {
    @Bean
    Declarables topology() {
        DirectExchange direct = new DirectExchange("app.direct", true, false);
        TopicExchange events = new TopicExchange("domain.events", true, false);

        Queue reserve = QueueBuilder.durable("inventory.reserve").build();
        Queue lookup = QueueBuilder.durable("inventory.lookup").build();
        Queue billing = QueueBuilder.durable("billing.order.placed").build();
        Queue notification = QueueBuilder.durable("notify.order.placed").build();

        return new Declarables(
            direct, events, reserve, lookup, billing, notification,
            BindingBuilder.bind(reserve).to(direct).with("inventory.reserve"),
            BindingBuilder.bind(lookup).to(direct).with("inventory.lookup"),
            BindingBuilder.bind(billing).to(events).with("order.placed"),
            BindingBuilder.bind(notification).to(events).with("order.placed")
        );
    }
}
~~~

`app.direct` serves two targeted requests: the `inventory.reserve` command and the `inventory.lookup` query. `domain.events` distributes `order.placed` to **two separate queues**, so both Billing and Notification receive every event. The exchange name does not determine whether a message is a command or an event; **the payload and contract do**.

### 7.2. Sending Commands, Emitting Events, and Request–Reply

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class OrderMessaging {
    private final RabbitTemplate rabbit;

    OrderMessaging(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    // Command: request Inventory to reserve stock.
    void reserveInventory(String orderId) {
        rabbit.convertAndSend("app.direct", "inventory.reserve", orderId);
    }

    // Event: emit only after the order has actually been created.
    void publishOrderPlaced(String orderId) {
        rabbit.convertAndSend("domain.events", "order.placed", orderId);
    }

    // Request/reply: return the exact result of one query.
    String lookupInventory(String sku) {
        Object result = rabbit.convertSendAndReceive(
            "app.direct", "inventory.lookup", sku
        );
        if (result == null) {
            throw new IllegalStateException("Inventory lookup timed out");
        }
        return (String) result;
    }
}
~~~

Here `reserveInventory` and `publishOrderPlaced` only send messages; `convertAndSend` returning **does not prove the business handler processed them**. `lookupInventory` uses a synchronous API to wait for the reply; `RabbitTemplate` handles the `reply-to` and correlation mechanism. You can configure a timeout, for example:

~~~yaml
spring:
  rabbitmq:
    template:
      reply-timeout: 3s
~~~

### 7.3. Command and Request/Reply Consumers

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class InventoryListeners {
    private final InventoryService inventoryService;

    InventoryListeners(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @RabbitListener(queues = "inventory.reserve")
    public void reserve(String orderId) {
        inventoryService.reserveOnce(orderId);
    }

    @RabbitListener(queues = "inventory.lookup")
    public String lookup(String sku) {
        return inventoryService.availabilityOf(sku);
    }
}
~~~

`reserveOnce` represents stock reservation **with duplicate protection** by business key. With full messages, use an explicit idempotency key rather than assuming each order has only one reservation request. `availabilityOf` is a lookup operation. Spring AMQP uses the return value from the `lookup` listener to send a reply when the request includes an appropriate `reply-to` address.

When **Spring listener container** `AUTO` acknowledgement mode is enabled, the framework normally acks only when the listener succeeds. `AUTO` here **differs** from the broker's `auto-ack/no-ack`: it does not mean the broker deletes the message before the application processes it.

### 7.4. Independent Event Subscribers

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class OrderEventListeners {
    private final BillingService billing;
    private final NotificationService notification;

    OrderEventListeners(BillingService billing,
                        NotificationService notification) {
        this.billing = billing;
        this.notification = notification;
    }

    @RabbitListener(queues = "billing.order.placed")
    public void onOrderForBilling(String orderId) {
        billing.createInvoiceOnce(orderId);
    }

    @RabbitListener(queues = "notify.order.placed")
    public void onOrderForNotification(String orderId) {
        notification.sendConfirmationOnce(orderId);
    }
}
~~~

Both listeners receive `OrderPlaced`, yet each processes according to its own responsibility. Those `*Once` methods are illustrative business operations you implement in the application, not built-in Spring AMQP methods. In a multi-service system, each listener lives in its respective service and deploys independently.

**Limitations of the code snippet:** This is a focused example on topology and APIs, not yet integrating databases, transactions, outbox, publish confirms, error handling, DLQs, authentication, or the `InventoryService`, `BillingService`, and `NotificationService` classes. Do not use this minimal snippet as a production configuration as-is.

## 8. Distinguishing Replies from RabbitMQ "Confirmations"

This is the most common source of design bugs:

| Signal | Signal Emitter | What Does It Confirm? | Is It a Business Outcome? |
| --- | --- | --- | --- |
| **Publisher confirm** (`basic.ack` / `basic.nack` on publisher channel) | Broker → publisher | Broker accepted/processed the publish at the broker/queue level under corresponding conditions | **No** |
| **Consumer acknowledgement** (`basic.ack` on consumer channel) | Consumer → broker | Consumer confirms the delivery has finished processing per the consumer's contract | **No** |
| **Business reply** (`InventoryLookupResult`) | Processing service → requester | Result of a request with business semantics | **Yes** |
| **Business event** (`InventoryReserved`) | Data-owning service → subscribers | A business fact that has occurred | **Fact notification**, not a private reply for the requester |

Although sharing the protocol name `basic.ack`, **publisher confirm** and **consumer ack** sit on two independent sides. Publisher confirm does not mean a consumer completed processing; consumer ack also does not guarantee the entire cross-service workflow succeeded.

If publishing to an exchange where **no queue matches the routing key**, publisher confirm can still ack that publish. To detect unroutable messages, combine the `mandatory` option with an appropriate publisher returns mechanism in addition to checking publisher confirms.

## 9. Reliability, Retries, and Operations by Message Type

| Issue | Command | Event | Reply |
| --- | --- | --- | --- |
| Duplicates | Use idempotency keys; avoid charging/reserving twice | Use `eventId` or processing keys to avoid re-applying | Use `correlationId`; ignore replies already completed or no longer awaited |
| Transient errors | Controlled retries; after threshold move to DLQ or error workflow | Independent retry per subscriber; one subscriber's DLQ does not affect other queues | Timeout and reconcile state; retry request only when safe |
| Message loss | Consider durable queues, persistent messages, publisher confirms, outbox | Same, plus replay mechanism if business requires | Direct Reply-To can lose replies; pick a reply queue if persistence is needed |
| Overload | Limit prefetch, concurrency; protect downstream | Scale consumers per queue/subscriber | Limit pending RPCs and timeouts |
| Ordering | Assume ordering only within controlled scope | Design to handle late/out-of-order arrival if multiple producers/consumers exist | Match by correlation, do not rely on reply order |

Several principles apply across the board:

1. **At-least-once delivery does not mean exactly-once business processing.** Improving durability with durable queues/persistent messages and publisher confirms still requires applications to handle duplicates.
2. **Retries must be bounded.** Repeatedly calling `nack(requeue=true)` on unrecoverable errors can create a hot loop; typically use delayed/backoff retries and dead-letter exchanges/queues to isolate failing messages.
3. **Quorum queues improve fault tolerance at the queue layer**, but do not replace idempotency, business contracts, or timeout handling. Weigh load, capacity, and appropriate retention policies.
4. **Prefetch and consumer count govern processing pressure:** raising concurrency too high can overwhelm databases or downstream APIs.
5. **Security:** grant vhost, exchange, and queue permissions under least privilege, use TLS and dedicated service accounts; omit sensitive data from payloads if subscribers do not need it.
6. **Observability:** log and trace by `messageId`, `correlationId`, `orderId`; monitor queue depth, ack rate, redeliveries, DLQs, and request/reply timeouts.

These safeguards connect directly to running RabbitMQ at real-world scale: publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and broker clusters. They support reliable message delivery without deciding which business type a message represents.

## 10. Choosing the Right Message Type in Real Scenarios

Consider an order creation and payment workflow:

~~~mermaid
sequenceDiagram
    participant O as Order Service
    participant R as RabbitMQ
    participant I as Inventory Service
    participant B as Billing Service
    participant N as Notification Service
    O->>R: Command ReserveInventory
    R->>I: Deliver command via inventory.reserve
    I->>I: Reserve stock, prevent duplicate processing
    I->>R: Event InventoryReserved
    R-->>O: Deliver event to interested queue (if bound)
    O->>O: Save order state
    O->>R: Event OrderPlaced
    R->>B: OrderPlaced via Billing queue
    R->>N: OrderPlaced via Notification queue
    O->>R: Request LookupInventory (reply-to + correlation-id)
    R->>I: Deliver lookup request
    I-->>R: Reply InventoryLookupResult
    R-->>O: Reply to matching request
~~~

The diagram shows **two different ways of receiving outcomes**:

- `InventoryReserved` is an **event** for interested services to update state asynchronously. Order Service only receives the event if a queue/binding exists for it; RabbitMQ does not automatically "send an event back" to the command sender.
- `InventoryLookupResult` is a **reply** sent to the request's `reply-to` address and matched by correlation. It is not broadcast to all subscribers.

When designing, answer in order:

1. **Is the message requesting a state change or describing a state that already changed?** If requesting work, choose a command; if announcing a fact, choose an event.
2. **Is there one responsible processing role or multiple independent interested parties?** One role typically uses a command queue; multiple subscribers need separate queues for events.
3. **Does the sender need a result for each specific request?** If yes, use a reply with correlation and timeout; if not, send one-way and observe outcomes via events/state.
4. **When messages repeat or arrive late, does the system handle them safely?** Design idempotency, retries, and business states right into the contract.

### Misconceptions to Avoid

- **"Using RabbitMQ means everything is asynchronous."** False: `convertSendAndReceive` still makes the calling thread wait for a result, even though data travels via the broker.
- **"One queue with two consumers means both receive every event."** False: two consumers on the same queue normally share deliveries. Two separate queues are needed if both must receive everything.
- **"Publisher confirm means business processing finished."** False: confirm only reflects the broker accepting/handling the publish.
- **"If a command succeeds, the result message is always a reply."** False: `InventoryReserved` can be an event announcing state, whereas `ReserveInventoryResult` sent to `reply-to` is a reply.
- **"On timeout, resending the command is safe."** Not necessarily: the first attempt may have succeeded; idempotency or state lookup is needed before deciding to retry.

## 11. Summary

A **command** expresses the intent *"do this"*, targeting one logical processing responsibility. An **event** expresses the fact *"this happened"*, allowing independent subscribers to react. A **reply** expresses *"here is the result for that request"*, requiring correlation and timeout handling.

RabbitMQ provides mechanisms—**exchanges, queues, bindings, routing, acknowledgements, publisher confirms, and request/reply**—to transmit all three message types; the application is responsible for assigning **business semantics**, ensuring consistency, preventing duplicates, and handling failures. Separating these three meanings cleanly from message names, schemas, and routing makes Java/Spring AMQP architectures easier to understand, scale, and operate.

### References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Direct Reply-To](https://www.rabbitmq.com/docs/direct-reply-to)
- [Spring AMQP — Request/Reply Messaging](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html)
