# One Queue with Multiple Bindings vs. One Exchange Serving Multiple Queues

In RabbitMQ, an **exchange** receives messages from publishers and routes them to **queues** based on the exchange type, routing key, and **bindings**. One queue can have multiple bindings; conversely, one exchange can route a single publish to multiple queues. This is the foundation for designing an asynchronous event-driven system where business processing, auditing, and analytics services are all interested in the same event.

These two setups are easy to confuse because both have multiple connecting lines on a diagram. The key rules to remember:

- **One queue with multiple bindings matching the same message:** RabbitMQ routes **one copy of the message into that queue** for **a single publish**, without adding extra copies just because multiple bindings matched.
- **One exchange with multiple matching destination queues:** each destination queue receives **its own separate copy** of the routed message. These queues have independent backlogs, consumers, and acknowledgements.

This lesson belongs to the **Topology and Routing** chapter of the RabbitMQ module: from the exchange–queue–binding model to declaring topology with Java/Spring AMQP, verifying routing, publisher confirms, consumer acknowledgements, retry/dead-letter, and managing topology in a cluster.

> **Scope:** Examples use the AMQP 0-9-1 protocol and routing via direct, topic, and fanout exchanges. Message/binding examples illustrate only a **single publish**; redeliveries due to failure, duplicate publishes, and consumer retries are separate concerns explained in the delivery-guarantees section.

## 1. What Roles Do Exchange, Queue, and Binding Play?

| Component | Role | Distinction to keep in mind |
| --- | --- | --- |
| **Publisher** | Sends messages with `exchange`, `routingKey`, payload, and properties | Publisher does not specify a list of destination queues in `basic.publish` |
| **Exchange** | Applies routing rules to find destination queues or exchanges | Standard exchanges do not hold a backlog like queues do |
| **Binding** | Relationship between a source exchange and a destination queue/exchange, with binding key/arguments depending on type | A binding is a **routing rule**, not a message copy |
| **Queue** | Receives routed messages, stores them as needed, and distributes deliveries to consumers | Different queues have independent `ready` and `unacked` states |
| **Consumer** | Subscribes to receive deliveries from a queue | Multiple consumers on the **same queue** usually share work, rather than everyone getting a copy |

Conceptually:

```text
Publisher
   |
   | basic.publish(exchange="orders.events", routingKey="order.paid")
   v
Exchange "orders.events"
   |                \
   | binding #1      \ binding #2
   v                  v
Queue "billing"    Queue "audit"
   |                  |
Consumer billing   Consumer audit
```

With a **single publish** where both bindings match, `billing` and `audit` are **two independent queues**. If the audit consumer pauses, the audit backlog can grow while billing continues processing normally.

### "Multiple Bindings" Has Two Cases

1. **Multiple bindings from one exchange to the same queue:** e.g., `orders.events` → `billing.events` for both `order.paid` and `order.refunded`.
2. **One queue receiving from multiple exchanges:** e.g., queue `billing.events` has one binding from `orders.events` and another binding from `payments.events`.

Both cases are valid, though a publisher still publishes to **one specified exchange** per `basic.publish` call. A message can only reach a queue via binding paths that actually match the source exchange.

## 2. One Queue with Multiple Bindings: Aggregating Multiple Event Types

Suppose the Billing service wants to handle two events: order paid and order refunded. Instead of creating two queues, you can use one queue with **two bindings** from a direct exchange:

```mermaid
flowchart LR
    P[Order publisher] --> X["Direct exchange<br/>orders.events"]
    X -->|"binding key: order.paid"| Q["Queue<br/>billing.events"]
    X -->|"binding key: order.refunded"| Q
    Q --> B[Billing consumers]
```

With a **direct exchange**, each binding has a key and a message is routed when the **routing key matches the binding key exactly**.

| Message routing key | Matching binding on `billing.events` | Result |
| --- | --- | --- |
| `order.paid` | `order.paid` | Queue receives **1** copy |
| `order.refunded` | `order.refunded` | Queue receives **1** copy |
| `order.cancelled` | None | Queue **does not receive** |
| `order.paid.eu` | None | Queue **does not receive** because direct does not understand `*` or prefixes |

Two bindings allow **one consumer group to process multiple event types through a single queue**. Consumers must branch on `eventType`/schema or routing key if appropriate routing metadata is provided.

### What Happens If Multiple Bindings Match the Same Message?

With a topic exchange, you can bind the same queue with both `order.*` and `order.#`. A message with routing key `order.paid` matches **both**. In RabbitMQ, this publish is still routed **once to that queue**, not twice because of the two bindings.

This is **routing-time deduplication within a single publish to the same queue**, **not exactly-once delivery**. If a publisher sends the same event twice, RabbitMQ can still store two messages; if a consumer loses its connection before ack, a message can be redelivered.

### Multiple Exchanges Routing to One Queue

For example, queue `billing.events` receives both order events from `orders.events` and reconciliation events from `payments.events`:

```mermaid
flowchart LR
    X1["Exchange<br/>orders.events"] -->|"order.paid"| Q["Queue<br/>billing.events"]
    X2["Exchange<br/>payments.events"] -->|"payment.settled"| Q
    Q --> W[Billing worker]
```

The two exchanges do not automatically "synchronize with each other"; each publisher chooses its target exchange and messages follow matching bindings on that exchange. Events from multiple sources can interleave in one queue; **do not infer global system ordering** simply because they reside in the same queue.

## 3. One Exchange Serving Multiple Queues: Distributing to Multiple Functions

An `order.paid` event may matter to multiple services:

- **Billing:** confirms payment and prepares the invoice.
- **Audit:** stores a business trail per policy.
- **Analytics:** computes metrics and reports.

These groups typically need **each group to have its own queue**, all bound to one exchange:

```mermaid
flowchart LR
    P[Orders API] -->|"order.paid"| X["Direct exchange<br/>orders.events"]
    X -->|"order.paid"| QB["Queue<br/>billing.events"]
    X -->|"order.paid"| QA["Queue<br/>audit.events"]
    X -->|"order.paid"| QN["Queue<br/>analytics.events"]
    QB --> B[Billing worker]
    QA --> A[Audit worker]
    QN --> N[Analytics worker]
```

In the example, **one message is published once** to `orders.events` with routing key `order.paid`. Since all three bindings match, each queue receives one copy.

| Queue | Backlog | Ack/retry | Impact when consumer stops |
| --- | --- | --- | --- |
| `billing.events` | Separate | Separate | Billing work waits to be processed |
| `audit.events` | Separate | Separate | Audit backlog grows; Billing does not have to wait for Audit ack |
| `analytics.events` | Separate | Separate | Analytics backlog grows; the other two groups can keep running |

**Do not use a single shared queue for all three services if the goal is for each service to receive the event.** Consumers subscribing to **one queue** typically participate in the *competing consumers* model: a delivery is given to one consumer in the group, not broadcast to all consumers.

### An Exchange Does Not Guarantee All Queues Receive the Message

An exchange only routes to queues with **matching bindings at the time the publish is processed**. If a queue does not exist yet, a binding was removed, or the routing condition does not match, that queue does not automatically get a copy just because it appears in an architecture diagram. Topology must be managed, declarations verified, and live data flows observed.

A publisher can also hit errors when a destination queue is unavailable, especially with queue types requiring quorum/replication. **Publisher confirms** relate to the publish result under the guarantees of the broker and destination queues, but **do not prove that consumers of each queue finished business processing**.

## 4. Comparing Direct, Topic, Fanout, and Headers Exchanges

| Exchange type | Matching rule | Best suited when |
| --- | --- | --- |
| **Direct** | `routingKey` matches binding key exactly | Multiple event types with specific codes; same event to multiple queues if bindings share the key |
| **Topic** | Routing key is dot-separated words; bindings use `*` and `#` | Routing by event name group, business domain, region/version |
| **Fanout** | Ignores routing key; sends to all bound queues | Need to broadcast an event to multiple subscriber queues without key filtering |
| **Headers** | Matches header attributes per binding arguments | Routing based on multi-field metadata instead of routing key |

### 4.1. Direct Exchange: Multiple Queues with the Same Binding Key

For example, both `audit.events` and `billing.events` bind `order.paid` to direct exchange `orders.events`. One publish with `order.paid` reaches **both queues**. Adding an `order.refunded` binding for `billing.events` does not cause `audit.events` to receive refunds automatically.

### 4.2. Topic Exchange: Wildcards and Overlapping Bindings

With a topic exchange:

- `*` matches **exactly one word** in the routing key, e.g., `order.*` matches `order.paid`.
- `#` matches **zero or more words**, e.g., `order.#` matches `order`, `order.paid`, and `order.eu.paid`.
- Dots `.` separate words. Pattern `order.*` does **not** match `order.eu.paid`.

Suppose:

```text
Exchange: orders.topic (topic)

Queue: billing.events
  Binding: order.paid
  Binding: order.refunded

Queue: audit.events
  Binding: order.#
  Binding: order.*

Queue: europe.events
  Binding: order.eu.*
```

| Routing key | `billing.events` | `audit.events` | `europe.events` |
| --- | --- | --- | --- |
| `order.paid` | 1 | **1** (even though it matches `order.#` and `order.*`) | 0 |
| `order.refunded` | 1 | 1 | 0 |
| `order.eu.paid` | 0 | 1 | 1 |
| `order` | 0 | 1 (`order.#`) | 0 |
| `payment.paid` | 0 | 0 | 0 |

The table describes the number of copies **routed into each queue for a single publish**, excluding retries/redeliveries. If audit already uses `order.#`, the `order.*` binding may **add no new message types** and only make the topology harder to understand. Clean up redundant bindings after evaluating dependencies.

### 4.3. Fanout Exchange: Every Bound Queue Receives One Copy

```mermaid
flowchart LR
    P[Publisher] --> F["Fanout exchange<br/>global.notifications"]
    F --> Q1["Queue<br/>web.notifications"]
    F --> Q2["Queue<br/>mobile.notifications"]
    F --> Q3["Queue<br/>audit.notifications"]
```

Fanout does not filter by routing key; if three queues are bound, the message is routed to all three. Creating three **consumers on one queue** cannot replace three separate queues if you want all three groups to receive the message.

### 4.4. Headers Exchange: Binding Arguments Decide

Headers exchanges use header fields and conditions like `x-match=all` or `x-match=any` per configuration to route. It does not mean a message automatically distributes to every queue carrying the same header; each queue still needs a corresponding binding. When you only need to classify by event name, direct/topic is usually easier to observe.

## 5. Declaring Topology with RabbitMQ Java Client

The following example creates a direct exchange `orders.events` and two queues:

- `billing.events` has **two bindings**: `order.paid` and `order.refunded`.
- `audit.events` has **one binding**: `order.paid`.

When `order.paid` is published once, **both queues** receive one copy. When `order.refunded` is published, **only Billing** receives one copy.

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

public class RoutingTopologyDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection("routing-topology-demo");
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                    "orders.events", BuiltinExchangeType.DIRECT, true);

            channel.queueDeclare("billing.events", true, false, false, null);
            channel.queueDeclare("audit.events", true, false, false, null);

            // Multiple bindings routed into the same queue.
            channel.queueBind("billing.events", "orders.events", "order.paid");
            channel.queueBind("billing.events", "orders.events", "order.refunded");

            // One exchange routes the same event to another queue.
            channel.queueBind("audit.events", "orders.events", "order.paid");

            // Detect messages reaching no queue when mandatory=true.
            channel.addReturnListener(
                    (replyCode, replyText, exchange, routingKey, props, body) ->
                            System.err.println(
                                    "Unroutable: " + routingKey + " - " + replyText));

            channel.confirmSelect();
            channel.basicPublish(
                    "orders.events",
                    "order.paid",
                    true, // mandatory
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    "order-123 paid".getBytes(StandardCharsets.UTF_8));

            // Wait for broker publish confirm, NOT for consumer processing.
            channel.waitForConfirmsOrDie(5_000);
        }
    }
}
```

**Expected result:** message `order-123 paid` is routed to both `billing.events` and `audit.events`, because both queues have a binding matching `order.paid`. The queues are declared durable and the message is marked persistent; actual durability guarantees also depend on queue type, broker/cluster state, and publisher confirms.

**Example limitations:** the snippet does not implement consumers and is not a production publisher. Production needs TLS, least-privilege permissions, in-flight limits, failed/timeout confirm handling, returned-message callbacks, idempotency, and appropriate reconnect/outbox strategies. `mandatory=true` reports when a message **is not routed to any queue** under routing semantics; it **does not prove that every intended queue is properly configured**.

### 5.1. Adding a Binding Without Adding a Queue

For Billing to also receive the `order.cancelled` event type, simply create a new binding on the existing queue:

```java
channel.queueBind(
        "billing.events", "orders.events", "order.cancelled");
```

This expands which messages can enter `billing.events`, but **does not change** what `audit.events` receives. Consumer logic and schemas must be updated to handle the new event type properly; adding a binding whose payload the consumer does not understand can cause processing failures/retries.

Repeatedly declaring **the same binding** is not a way to send two copies into one queue. If the business wants two independent tasks for the same event, design **two separate queues** or explicit business job-generation logic.

### 5.2. Removing a Single Binding

```java
channel.queueUnbind(
        "billing.events", "orders.events", "order.refunded");
```

After this operation, `billing.events` still exists and continues receiving `order.paid` via the remaining binding. Messages already in the queue are not automatically deleted just because a binding was removed. Publishers sending `order.refunded` to the exchange may become unroutable **if no other queue has a matching binding**.

**Do not confuse**:

- `queueUnbind(...)`: removes **one routing relationship**.
- `queueDelete(...)`: deletes the **queue** and messages stored inside it.
- `exchangeDelete(...)`: deletes the **exchange** along with related bindings; does not automatically delete independent queues.

In a multi-application system, do not remove a binding simply because one service temporarily stopped consuming messages; verify who owns the topology and the impact on other groups.

## 6. Declaring Multiple Bindings with Spring AMQP

Spring AMQP lets you describe exchanges, queues, and bindings as Spring beans, allowing a consistent topology configuration to be applied during application startup or deployment. The configuration below mirrors the Java client example from the previous section:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderRoutingConfiguration {
    @Bean("ordersExchange")
    DirectExchange ordersExchange() {
        return new DirectExchange("orders.events", true, false);
    }

    @Bean("billingQueue")
    Queue billingQueue() {
        return QueueBuilder.durable("billing.events").build();
    }

    @Bean("auditQueue")
    Queue auditQueue() {
        return QueueBuilder.durable("audit.events").build();
    }

    @Bean
    Binding billingPaid(
            @Qualifier("billingQueue") Queue queue,
            @Qualifier("ordersExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with("order.paid");
    }

    @Bean
    Binding billingRefunded(
            @Qualifier("billingQueue") Queue queue,
            @Qualifier("ordersExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with("order.refunded");
    }

    @Bean
    Binding auditPaid(
            @Qualifier("auditQueue") Queue queue,
            @Qualifier("ordersExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with("order.paid");
    }
}
```

`@Qualifier` clarifies which bean is the target queue and exchange when multiple beans share the same type. `RabbitAdmin`/auto-configuration can declare this topology on RabbitMQ depending on Spring Boot/Spring AMQP settings. Ensure the correct **vhost, credentials, and ConnectionFactory**, and watch for declaration errors when an exchange/queue already exists with incompatible attributes.

In a multi-microservice system, **not every service needs to declare the entire topology**. You can have a bootstrap/Infrastructure as Code job manage shared exchanges, while each service manages the queues/bindings it owns. Avoid two services re-declaring the same queue name with different `durable`, `autoDelete`, or queue type settings leading to `PRECONDITION_FAILED`.

### Publisher Example Using `RabbitTemplate`

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void emitPaid(String orderId) {
        rabbitTemplate.convertAndSend(
                "orders.events", "order.paid", "paid:" + orderId);
    }

    public void emitRefunded(String orderId) {
        rabbitTemplate.convertAndSend(
                "orders.events", "order.refunded", "refunded:" + orderId);
    }
}
```

The snippet sends **strings** to keep focus on routing. Real projects need versioned JSON payloads, `eventId`, `orderId`, processing metadata, and a consistently configured JSON message converter. `convertAndSend` returning normally **does not mean a publisher confirm was received**, much less that a consumer ACKed.

If you want to handle publisher confirms/returns in Spring Boot, refer to the basic configuration:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

The application must still actively **track confirms/returns** via callbacks or `CorrelationData` futures according to the Spring AMQP version. If you configure a custom `ConnectionFactory`, auto-configuration properties do not necessarily apply to every custom instance automatically.

### Two Independent Consumer Groups

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingConsumer {
    @RabbitListener(queues = "billing.events")
    public void onBillingEvent(String event) {
        // Handle both "paid:..." and "refunded:..." per business contract.
        System.out.println("Billing received " + event);
    }
}

@Component
public class AuditConsumer {
    @RabbitListener(queues = "audit.events")
    public void onAuditEvent(String event) {
        System.out.println("Audit received " + event);
    }
}
```

Consumers can run in **two separate applications/services**; placing them side by side is purely for illustration. Both can receive an `order.paid` event because there are **two separate queues**. If you spin up three instances of `BillingConsumer` reading `billing.events`, those instances **compete** for deliveries within **the single Billing queue**, rather than creating three copies for Billing.

In Spring AMQP, listener containers in `AcknowledgeMode.AUTO` normally ACK after the listener method succeeds; when an exception is thrown, reject/requeue/retry depends on configuration. Real systems need idempotency and explicit retry/DLQ policies rather than logging and assuming business processing is safe.

## 7. Topology Wiring Patterns to Avoid Confusing

| Configuration | How many copies from **one publish**? | Use case |
| --- | --- | --- |
| One queue, two matching bindings | **1 in that queue** | One worker group handles multiple event types |
| One exchange, three queues with matching bindings | **1 in each queue**, three destination queues total | Three independent services all need the event |
| One queue, three consumers | **One delivery to one consumer at a time** per queue distribution; may redeliver | Scaling out the same worker group |
| Three queues, one consumer per queue | **One copy per queue** | Broadcast/fanout to three groups |
| One queue receiving from two different exchanges | Messages from both sources can enter the same queue | Consolidating jobs that share the same processing logic |
| Same event sent **twice** by publisher | Can be **two messages** in every matching queue | Publish retry, outbox relay, or duplicate emission bug |

**One routed copy per queue is not an end-to-end exactly-once guarantee.** RabbitMQ can **redeliver** when a consumer has not ACKed; publishers can re-publish when confirms are lost. You need deduplication/idempotency based on event identity and persistent application state, not on binding counts.

### Combining Multiple Exchanges via Exchange-to-Exchange Bindings

RabbitMQ supports binding one exchange to another to build multi-layered routes. When a message traverses a chain of exchanges, RabbitMQ continues applying routing rules at each hop; a queue can be reached through multiple paths in the topology graph.

This feature is helpful for cross-domain flows, but makes route analysis harder. Unless needed, prefer a readable **publisher → single exchange → queues** topology, then expand in a controlled manner. Do not assume that multiple paths to the same queue within a single publish produce a number of copies equal to the number of paths; nor should you rely on this rule to mask duplicate event emissions by publishers.

## 8. When a Queue/Binding Is Missing: Can the Publisher Detect It?

Suppose the business contract requires every `order.paid` to reach both `billing.events` **and** `audit.events`, yet the binding from `orders.events` to `audit.events` is accidentally deleted.

```text
Publisher -- order.paid --> Exchange orders.events
                                   |
                                   +--> billing.events  (binding intact)
                                   |
                                   + -X-> audit.events  (binding deleted)
```

Because a valid binding to Billing still remains, the message **is still routed to at least one destination**. With `mandatory=true`, the broker **does not return `basic.return` just because Audit is missing**, since the message is not completely unroutable. A publisher confirm ACK also does not mean the contract "must reach both queues" was verified.

Distinguish three cases:

| Situation | Matching destination queue? | `mandatory=true` | Publisher confirm |
| --- | --- | --- | --- |
| Both Billing and Audit intact | Yes, two queues | No return because it routed | Confirms per publish guarantee; **does not** mean both consumers ACKed |
| Lost Audit binding while Billing intact | Yes, one queue | **No return just because Audit is missing** | May ACK if broker accepted per actual destination queues |
| No queue matches `order.cancelled` | No | Can emit **returned message** | Confirm may still ACK an unrouted publish |

To verify a requirement like "must have N destination queues", inspect **topology and bindings** before/during deployment, combined with per-queue metrics and end-to-end testing. `mandatory` helps detect **zero routes**, not verify the presence of **all required routes**.

### Other Failure Modes

- **Exchange does not exist:** publishing usually triggers an **AMQP channel** error, distinct from unroutable on a valid exchange.
- **Destination queue lost or auto-deleted:** bindings to that queue are removed; other queues can still receive events.
- **Queue exists but quorum/leader unavailable:** publish/confirm outcomes may be affected depending on queue type and cluster state.
- **Consumer processing error:** message entered the queue but business logic did not complete; inspect `unacked`, retry/DLQ, and consumer logs instead of looking only at publisher confirms.

**Do not call `exchangeDeclarePassive()` or `queueDeclarePassive()` on the main publisher channel before every send**: they can still error and close the channel, and they do not prevent a race where topology changes right after the check.

## 9. Inspecting Bindings in RabbitMQ Management and CLI

When the system looks right on paper but data does not reach the right group, inspect the **live topology on the broker**. Check vhost, exchange type, source, destination, binding key, and arguments.

### Management UI

1. Open RabbitMQ Management with an account having appropriate read/view permissions.
2. Select the right **vhost** and find exchange `orders.events` under **Exchanges**.
3. Check exchange type, durable/arguments, and the **Bindings** list.
4. Confirm paths `order.paid` → `billing.events`, `order.refunded` → `billing.events`, and `order.paid` → `audit.events` exist.
5. Open **Queues and Streams**, verify `billing.events` and `audit.events` exist with the expected queue type and consumers.
6. Observe publish/deliver/ack rates, `messages_ready`, `messages_unacknowledged`, and DLQs per queue if configured.

One queue can appear in **multiple binding rows**. Do not sum the number of binding rows to deduce how many messages will be stored. What you need to verify is the **set of unique destination queues with at least one matching route**.

### CLI

Example in vhost `/orders`:

```bash
rabbitmqctl list_exchanges -p /orders name type durable
rabbitmqctl list_queues -p /orders \
    name type messages_ready messages_unacknowledged consumers
rabbitmqctl list_bindings -p /orders \
    source_name source_kind destination_name destination_kind routing_key arguments
```

The `\` characters above are for line continuation in POSIX-style shells. In PowerShell, put each command's parameters on one line. CLI field names must be checked against the running RabbitMQ version; `list_bindings` output inventories **bindings at read time**, not the routing history of past messages.

### Management HTTP API

The Management API can also list bindings by vhost:

```http
GET /api/bindings/%2Forders
```

Here `%2Forders` represents the URL-encoded vhost `/orders`. You can also use exchange/queue-filtered endpoints of the Management API when needed. Scripts reconciling desired definitions against live topology must handle authentication, authorization, path encoding, and differences across API versions.

### No Queue Growing in `ready` Despite New Messages?

`messages_ready` is not the cumulative count of messages that ever passed through a queue. If consumers are running fast, a queue can receive and deliver messages immediately, keeping `ready` near 0. Combine **publish/deliver/ack rates**, consumer logs, and `eventId` tracking to verify receipt; do not rely solely on a single queue-depth snapshot.

## 10. Delivery Guarantees, Retry, and Dead-Lettering Across Multiple Queues

Each queue is a relatively independent delivery stream. When a message from `orders.events` is routed to Billing and Audit:

- The broker stores/dispatches messages per queue according to queue type and available resources.
- The Billing consumer ACKs delivery on `billing.events`; this action **does not ACK** the delivery on `audit.events`.
- The Audit consumer can fail and retry, or move the message to a **dead-letter exchange** per the Audit queue's policy, while Billing has already completed processing.
- If the publisher loses a confirm and sends **the same event again**, both queues can receive a **copy from the new publish**, even if previously processed successfully.

```mermaid
flowchart TD
    X[Exchange orders.events] -->|order.paid| QB[Queue billing.events]
    X -->|order.paid| QA[Queue audit.events]
    QB --> B[Billing consumer]
    QA --> A[Audit consumer]
    B -->|Success - ACK| DONE[Billing completed]
    A -->|Transient error| R[Retry with backoff / limit]
    R -->|Still failing| DLQ[Audit DLQ]
```

**One group succeeding does not mean all other groups have completed.** If the business requires confirmation that Billing, Audit, and Analytics all finished, build a **workflow/aggregation state** using a database or appropriate orchestration; RabbitMQ bindings do not aggregate that state automatically.

### Beware of DLQ Replay

If a message from the **Audit DLQ** is replayed into the **original exchange** `orders.events` with routing key `order.paid`, it can be routed again to **both Billing and Audit**. Billing then risks duplicate processing even though it never failed.

Ways to mitigate the risk:

1. Re-drive to a **dedicated retry route for Audit** or the appropriate target queue, rather than accidentally re-broadcasting to every group.
2. Use `eventId` and idempotent consumers even when dedicated retry routes are designed.
3. Distinguish the original `eventId` from `retryAttempt`/processing metadata; do not emit new business events solely because of an old delivery retry.
4. Bound retry attempts, use backoff/jitter, and monitor DLQs; avoid hot loops between the main queue and DLX.

### Durability Does Not Come from Binding Count

Two bindings to one queue **do not perform replication**. Two queues receiving the same message do not create failover for each other either: each queue has its own consumption and backlog. If you need node fault tolerance, choose the right queue/replication type, such as a **quorum queue** with an appropriate quorum configuration and member/leader monitoring. Having multiple queues does not replace publisher confirms, consumer acknowledgements, or cluster resilience.

## 11. Rules for Designing Resilient and Observable Topologies

### Defining the Event Contract

Standardize:

- **Exchange name** by domain, e.g., `orders.events`.
- **Exchange type** matched to routing needs; use topic when pattern matching is required; use direct when exact code matching is needed.
- **Routing key** stable by event type, e.g., `order.paid`, `order.refunded`.
- **Queue name** by processing group, e.g., `billing.orders`, `audit.orders`, rather than a specific pod name.
- **Schema version** in the message and compatible handling when adding event types.
- **Topology owner** responsible for creating/migrating/deleting bindings; avoid multiple services arbitrarily modifying a shared bus.

### When Does Consolidating Multiple Events into One Queue Make Sense?

Appropriate when the events:

- Have the **same owning team** and operational policy.
- Have **similar throughput/priority**, avoiding high-volume events starving others.
- Share the **same retry/DLQ and SLO expectations**.
- Can be safely processed by the **same consumer group**.

If refunds require high priority while stats updates can lag by hours, lumping them into one queue can cause **head-of-line blocking** and make separate policies hard to set; splitting queues by business requirement is worth considering.

### What Does One Exchange Serving Multiple Queues Require?

- Test the **routing matrix** whenever bindings change.
- Evaluate storage and traffic costs since fanout to N queues creates N separate backlog streams; quorum replication can increase overhead further.
- Grant appropriate permissions by vhost and service; do not treat routing keys as a security mechanism.
- Watch out for large messages: if an event needs to deliver large files to multiple services, send a **reference to object storage** instead of embedding raw bytes in the message.
- Execute topology changes with a plan, testing publisher returns/confirms, monitoring, and rollback capability. Deleting a queue or changing bindings does not recover missed messages.

### Ordering Characteristics

Within a single queue, message insertion order and delivery behavior are affected by multiple publishers, priorities, prefetch, concurrent consumers, redeliveries, and queue types. When an exchange routes the same event to **multiple queues**, there is **no shared processing clock** across groups. Audit may finish before Billing or vice versa. If business rules require cross-group ordering and dependencies, design a workflow keyed by business ID, sequencing/idempotency, or an explicit orchestration mechanism.

## 12. Lab Exercises: Verifying Copy Counts and Routing Paths

Run these on a **development/test** RabbitMQ instance with a dedicated vhost; avoid modifying production exchanges/queues. With Spring Boot, verify startup creates the right exchange, queue, and binding beans; with the Java client, operate on valid channels with appropriate `configure` permissions.

### Exercise 1 — One Queue, Two Different Bindings

1. Create direct exchange `lab.orders`.
2. Create queue `lab.billing`.
3. Bind `lab.billing` to `lab.orders` with `order.paid` and `order.refunded`.
4. Stop consumers, send one message for each routing key plus one `order.unknown` message.
5. Verify `lab.billing` has only **two routed messages**, not three. If consumers are active, observe deliveries and ACKs rather than only queue depth.

**Result to explain:** one queue can receive multiple message types via multiple bindings; messages not matching any binding do not enter the queue.

### Exercise 2 — One Exchange, Three Independent Queues

1. Create `lab.billing`, `lab.audit`, `lab.analytics`.
2. Bind all three queues to direct exchange `lab.orders` with key `order.paid`.
3. Publish **once** with routing key `order.paid`.
4. With no consumers reading yet, observe each queue receives one message.
5. Run a consumer only for `lab.billing`, ACK the delivery, and verify `lab.audit` and `lab.analytics` still hold their messages.

**Result to explain:** fan-out via queue topology means processing groups have separate backlogs and ACKs, even when the exchange type is **direct**.

### Exercise 3 — Two Overlapping Topic Bindings

1. Create topic exchange `lab.topic` and queue `lab.overlap`.
2. Bind the queue with `order.*` **and** `order.#`.
3. Publish **once** with `order.paid`.
4. Verify the queue was routed one message, not two.
5. Publish `order.eu.paid`; verify only pattern `order.#` matches, yet the queue still receives one message.

**Result to explain:** multiple matching bindings **do not duplicate copies in the same queue for a single publish**. Do not conflate this with re-publishing or redelivery.

### Exercise 4 — One Queue, Multiple Consumers

1. Have three separate consumers subscribe to `lab.billing`, each with a recognizable name/ID.
2. Publish a sequence of messages with distinct `eventId`s.
3. Verify each event is delivered to one consumer in the group on a normal delivery, rather than all three consumers receiving it.
4. Disconnect one consumer before ACK in a test environment and observe redelivery.

**Result to explain:** *competing consumers* share load from the same queue; redelivery can cause an event to be processed again unless idempotency is designed.

### Exercise 5 — Missing a Critical Binding

1. Keep `lab.billing` bound to `order.paid`, but remove the `order.paid` binding for `lab.audit`.
2. Publish `order.paid` with `mandatory=true` and publisher confirms.
3. Verify the message still enters `lab.billing`, with no returned message merely because `lab.audit` is missing.
4. Check Audit's backlog and logs to observe the routing contract violation.

**Result to explain:** publisher confirms and `mandatory` **do not replace verifying all expected destination queues**.

### Exercise 6 — Per-Group Isolated Retry

1. Set up queue `lab.billing` to process successfully and ACK; set up queue `lab.audit` to fail intentionally.
2. Route Audit's message to retry/DLQ per test configuration.
3. Try re-driving the message back to the **original exchange**, observing the risk of Billing receiving it again if the routing key still matches.
4. Try the solution of re-driving to a dedicated route for Audit, combined with `eventId` and idempotency.

**Result to explain:** retry mechanisms must stay within the **scope of the failing consumer**, without accidentally replaying events to groups that already succeeded.

## 13. Quick Troubleshooting for Topology Issues

| Symptom | Common cause | Check / fix |
| --- | --- | --- |
| Billing does not receive `order.refunded` | Missing `order.refunded` binding or consumer does not understand schema | Check binding key and listener logs |
| Audit receives the same event twice at different times | Publisher sent twice, redelivery, or DLQ replay | Reconcile by `eventId`, check redelivered flag and publish logs |
| Queue has two matching bindings but only sees one message | **Expected by design** for a single publish | Do not treat as message loss |
| Three consumers running but only one processes each event | All three read **the same queue** | Create three separate queues when all three groups must receive |
| Publisher gets no `basic.return` even though Audit didn't receive | Billing is still a valid destination queue | Verify required bindings/destination queues |
| Queue `ready` grows but consumers don't receive | Consumers offline, missing permissions, wrong vhost, or downstream errors | Check consumer count, vhost, connections, errors |
| Broadening binding causes consumer to retry continuously | Consumer cannot handle the new event type yet | Update schema/handler before changing routing |
| Exchange type change causes `406` on startup | Services declare same exchange with incompatible type/flags | Standardize topology or migrate with a newly named exchange |
| Queue deleted while exchange still exists | Queue deletion removes bindings; messages may lose routes | Verify queues, bindings, mandatory returns |
| Same event reaches two queues with different business results | Both groups have independent retry, backlog, and ACK | Track each group's state and overall workflow |

### Distinguishing Counts Across Three Layers

```text
1 publish
      |
      +-- 2 bindings matching same queue A --> 1 message in A
      |
      +-- 1 binding matching queue B --------> 1 message in B
      |
      +-- 1 binding matching queue C --------> 1 message in C

Then:
- A has 3 competing consumers: one delivery goes to one consumer.
- B has no consumers: message can wait in B.
- C consumer errors: message can be redelivered/retried in C.
```

The diagram cleanly separates **routing into queues**, **delivery to consumers**, and **error handling**. When observing the "same event" multiple times, first determine whether duplication occurred at the **publisher**, **queue topology**, or **redelivery**, since each cause requires a different remedy.

## 14. Production Readiness Checklist

| Question | Expectation |
| --- | --- |
| Does each business group need its own copy or share work? | Split **queues per group** if independent receipt is needed |
| Do multiple bindings on one queue truly share SLO/retry/owner? | Yes, or split queues |
| Checked for overlapping topic wildcards? | Yes; do not equate binding count with message count |
| Exists a routing key → destination queue matrix? | Yes, tested when topology changes |
| Are exchange, queue, routing key, and vhost names consistent? | Yes, managed via reliable config/IaC |
| Does publisher detect unroutable and uncertain outcomes? | Has `mandatory`/returns, publisher confirms, and safe retry |
| Do consumers have idempotency, ACK/retry/DLQ? | Yes, isolated per processing group |
| Could DLQ re-drive replay to groups that already succeeded? | Evaluated and dedicated retry route designed |
| Do queues have appropriate type/durability/replication? | Yes; monitor quorum if needed |
| Are there alerts if a critical binding/queue disappears? | Yes; combine topology checks with business flow checks |
| Does each queue have suitable capacity/prefetch/concurrency? | Yes; limit load per downstream capacity |

## 15. Summary

**A binding is a routing path, not a message copy.** One queue can have multiple bindings to receive multiple event types or receive events from multiple exchanges; if multiple bindings match **a single publish**, RabbitMQ places only **one copy into that queue**. Conversely, when **one exchange serves multiple queues**, each matching queue receives its own copy with independent backlog, consumer acknowledgements, and retries.

Proper design starts with the question **"who needs to receive all events, and who only needs to share load?"**: independent functional groups need separate queues; workers sharing load within the same group can share one queue. When implementing with Java/Spring AMQP, verify exchange type, routing keys, bindings, queues, and vhost; use publisher confirms/returns and consumer acknowledgements for their intended purposes; and combine with idempotency, monitoring, and retry/dead-letter policies to ensure consistent operation after failures.

### References

- [RabbitMQ – Exchanges](https://www.rabbitmq.com/docs/exchanges): exchange types and routing.
- [RabbitMQ – Tutorials, Routing](https://www.rabbitmq.com/tutorials/tutorial-four-java): multiple routing keys and bindings with Java.
- [RabbitMQ – Tutorials, Topics](https://www.rabbitmq.com/tutorials/tutorial-five-java): `*`, `#`, and topic bindings.
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publish confirms and delivery acknowledgements.
- [RabbitMQ – Management HTTP API](https://www.rabbitmq.com/docs/http-api-reference): querying exchanges, queues, and bindings.
- [Spring AMQP – Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): declaring exchanges, queues, and bindings in Spring.
