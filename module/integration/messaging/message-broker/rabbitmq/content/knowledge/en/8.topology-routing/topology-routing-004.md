# Multiple Consumers on One Queue vs. Multiple Queues on One Exchange

In asynchronous messaging with RabbitMQ, two diagrams look fairly similar at first glance yet carry completely different semantics: **multiple consumers reading the same queue** and **multiple queues bound to the same exchange**. The first pattern is typically used to **distribute work among workers** (*competing consumers*). The second pattern is typically used to **distribute the same event to multiple independent processing groups** (*publish/subscribe*, *fan-out*). Confusing the two patterns can cause a service to miss events, perform duplicate business processing, break ordering, or accumulate unexpected backlogs.

This lesson belongs to the **Topology and Routing** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. We will go from exchanges, queues, bindings, and routing keys to organizing publishers/consumers in Java or Spring AMQP, and then analyze publisher confirms, consumer acknowledgements, prefetch, retry/dead-letter, quorum queues, and cluster operations.

After this lesson, you will be able to:

- Read a topology and determine **which queue(s)** each publish enters, and then **which consumer(s)** can receive it.
- Distinguish a message delivered to **one worker in a group** from an event sent to **multiple subscriber groups**.
- Explain scenarios involving redelivery, duplicate messages, and processing order when scaling consumers or queues.
- Configure both patterns using RabbitMQ Java Client and Spring AMQP, including publisher confirms and manual/automatic acknowledgement.
- Choose the right structure based on scaling goals, reliability, fault isolation, load limits, and access permissions.

## 1. Exchange Decides the Queue; Queue Decides the Consumer

A publisher sends `basic.publish` with an **exchange name**, **routing key**, message properties, and body. The exchange uses the **exchange type** and **bindings** to determine the **set of destination queues**. Each queue routed to manages its own copy of the message independently; RabbitMQ then distributes deliveries to consumers registered on that **specific queue**.

```mermaid
flowchart LR
    P["Publisher"] -->|"basic.publish"| E["Exchange"]
    E -->|"Routing via binding"| Q["Queue"]
    Q -->|"basic.deliver"| C["Consumer"]
    C -->|"basic.ack / basic.nack"| Q
```

Two distinct decisions must be separated:

1. **Routing:** does the message go into queue A, queue B, or both? This depends on exchange type, binding key, and routing key/headers.
2. **Delivery:** if queue A has multiple active consumers, which consumer does the broker hand a delivery to? This depends on registration state, prefetch, credit/readiness to receive, and actual processing conditions.

**RabbitMQ does not automatically multiply one message into one message per consumer on the same queue.** Conversely, **one exchange can route a single publish to multiple queues** when bindings match. Each queue then has its own backlog, deliveries, acknowledgements, and error handling.

### Quick Look at Both Topologies

### Case A — Three Consumers on One Queue

```mermaid
flowchart LR
    P["Order Service"] --> E["orders.events / topic"]
    E -->|"orders.created"| Q["billing.jobs / queue"]
    Q --> C1["Billing worker 1"]
    Q --> C2["Billing worker 2"]
    Q --> C3["Billing worker 3"]
```

With a single publish of `orders.created` routed to `billing.jobs`, **one message** enters the queue and is normally delivered to **one of the three workers** at a time. Which worker receives it is not rigidly guaranteed.

### Case B — Three Queues on One Exchange

```mermaid
flowchart LR
    P["Order Service"] --> E["orders.events / topic"]
    E -->|"orders.created"| QB["billing.jobs / queue"]
    E -->|"orders.*"| QA["audit.jobs / queue"]
    E -->|"orders.#"| QN["analytics.jobs / queue"]
    QB --> B["Billing consumer"]
    QA --> A["Audit consumer"]
    QN --> N["Analytics consumer"]
```

When publishing `orders.created`, all three bindings match, so **all three queues receive a separate copy of the message**. Billing ACKing does not ACK the message on Audit or Analytics.

## 2. Comparing the Nature of Both Patterns

| Criterion | Multiple consumers on one queue | Multiple queues on one exchange |
| --- | --- | --- |
| Unit being multiplied | Consumer/worker | Queue or subscriber group |
| One publish to a specific queue | Normally one active delivery at a time; may be redelivered | Each queue matching a binding receives an independent copy |
| Common purpose | **Share workload** across instances with the same responsibility | **Distribute events** to different business responsibilities |
| ACK/NACK | Workers share message state for **the same queue** | Each queue has its **own** ACK/NACK lifecycle |
| Backlog | Shared queue, shared waiting messages | Each queue has independent backlog and processing rate |
| Scaling | Add consumers to increase parallel jobs, within queue/CPU/downstream limits | Add queues to add subscribers, while increasing storage/routing/delivery |
| When one consumer stops | Other consumers on the **same queue** can keep taking messages | Only the consumer group on that specific queue is affected |
| When a subscriber service stops | If other workers remain active, the queue keeps draining | That service's queue accumulates backlog if it still exists and receives publishes |
| Business independence | Workers should do **the same type of work**, with equivalent capability | Each queue can perform **different work**, with its own contract |
| Processing order | Parallelism usually means **completion** order is not guaranteed | Each queue has its own delivery stream; no global ordering across queues |
| Typical risks | Duplicate processing after redelivery, uneven distribution, race conditions | Unintended fan-out, multiple stored copies, broader data access exposure |

A practical rule of thumb: if **any worker** in the group can complete the same task on behalf of another worker, consider **one queue, multiple consumers**. If **different business groups must all see the event**, use **separate queues** bound to the appropriate exchange.

## 3. One Queue with Multiple Consumers: Competing Consumers

Suppose Order Service emits an event requesting invoice creation. Billing Service has three instances `billing-1`, `billing-2`, `billing-3` all consuming queue `billing.jobs`. RabbitMQ can hand each waiting message to an available instance; the instances **compete** for work.

### Path of 6 Messages

An **illustrative** outcome, not a guaranteed delivery schedule:

| Message | Assigned worker | Final ACK |
| --- | --- | --- |
| M1 | billing-1 | ACK |
| M2 | billing-2 | ACK |
| M3 | billing-3 | ACK |
| M4 | billing-1 | ACK |
| M5 | billing-2 | ACK |
| M6 | billing-3 | ACK |

This schedule looks like **round-robin**, but **strict round-robin should not be treated as a RabbitMQ guarantee**. If `billing-1` processes slowly, already holds many unacked messages, or has a different prefetch, the broker may hand new messages to other consumers ready to receive. Actual distribution also depends on consumer count, channels, prefetch, ACK timing, and publish rate.

### What If a Worker Fails Mid-Flight?

If a worker receives M3, begins processing, and the connection/channel closes **before the broker records the ACK**, M3 may be **requeued/redelivered** to another worker (e.g., `billing-2`), depending on queue policy and broker state. At that moment, **the same business event may already have produced side effects on the old worker** before the ACK was lost.

Therefore:

- Each message needs a **stable event ID/task ID**.
- Consumers need **idempotency**, e.g., recording processed events in the appropriate transaction before ACKing.
- Never ACK before required business data has been committed.
- On transient errors, use retry with backoff/limits; avoid continuous `nack(requeue=true)` creating a hot loop.
- On permanently invalid data, consider rejecting without requeue and using a configured DLX/quarantine.

### Prefetch and Load Limits

`basic.qos`/prefetch sets a limit on unacked deliveries per consumer/channel according to how RabbitMQ and the client apply it. In RabbitMQ AMQP 0-9-1, limits are typically applied **per consumer** when calling `basic.qos` with `global=false`, differing from some default interpretations in generic AMQP specs. For example, with three consumers each having prefetch 10, the system can hold multiple in-flight/unacked deliveries across those consumers.

| Prefetch | Advantage | Risk |
| --- | --- | --- |
| `1` | A consumer only takes new work after ACKing/NACKing its current job; easy to observe | Low throughput when processing time and RTT are high |
| `10` | Can process/pipeline multiple deliveries, utilizing workers better | A slow worker can hold several unacked messages |
| `100+` | May suit very fast, thoroughly benchmarked workloads | Increases unacked count and client-side memory, prone to skewed distribution |

Prefetch must be based on processing time, true application parallelism, memory, downstream rate limits, and acknowledgement timeouts. **Increasing prefetch does not mean increasing processing threads**, and **adding consumers does not guarantee unlimited throughput** when a single queue, leader, disk, or database is the bottleneck.

### When Strict Ordering Is Required

A queue has broker-managed message order per queue semantics, but **business completion order** can change when multiple consumers process in parallel. With M1 and M2, M2 can finish before M1 despite being delivered later. Redeliveries, requeues, message priorities, and multiple publishers can also complicate observed ordering.

If per-entity ordering is a hard requirement, consider partitioning by a key such as `accountId` across appropriate queues, or using **single active consumer** (`x-single-active-consumer`) if supported by the queue type/version and the throughput limit is acceptable. Single active consumer picks one active consumer at a time and can fail over to another when needed; **it does not handle idempotency automatically** and cannot guarantee commit order if the app parallelizes internally without control.

## 4. Multiple Queues Sharing One Exchange: Fan-Out to Multiple Subscribers

Suppose Order Service emits `orders.created`. Billing Service needs to generate an invoice, Audit Service needs to record an audit trail, and Analytics Service needs to update statistics. **All three must know an order was created**, so each service owns its own queue:

- `billing.jobs`: receives `orders.created`.
- `audit.jobs`: receives `orders.*` events (exactly one level after `orders`).
- `analytics.jobs`: receives `orders.#` (0 or more levels after `orders`).

When the publisher sends `orders.created` to topic exchange `orders.events`, all these bindings match. RabbitMQ routes the same published content into **three queues**; each queue can store/deliver messages at its own rate and policy.

### Where Do Different Routing Keys Go?

Assuming only the three bindings above exist:

| Routing key | billing.jobs (`orders.created`) | audit.jobs (`orders.*`) | analytics.jobs (`orders.#`) |
| --- | :---: | :---: | :---: |
| `orders.created` | Yes | Yes | Yes |
| `orders.cancelled` | No | Yes | Yes |
| `orders.created.eu` | No | No | Yes |
| `payments.completed` | No | No | No |

**The set of destination queues depends on bindings and exchange type.** Sharing an exchange name does not mean every queue receives every message. With a **fanout exchange**, all queues bound to the fanout exchange are destinations for every publish without filtering by routing key. With a **direct exchange**, the binding key must match the routing key exactly. With a **headers exchange**, the broker evaluates header conditions/binding arguments accordingly.

### Each Queue Stores Independent State

Suppose a publisher sends 1,000 `orders.created` events and all three queues match:

- Billing ACKs quickly; `billing.jobs` may drop back to 0.
- Audit is slow; `audit.jobs` may still hold 400 `ready` or `unacknowledged` messages.
- Analytics stops running; `analytics.jobs` can accumulate all 1,000 waiting messages if the queue still exists, had no prior messages, and no TTL/limit/drop applies.

These numbers are illustrative; **the same backlog is not being split across three queues**. One broken/slow queue may not directly block another queue's ACKs; however, all queues still share **broker/cluster resources**, and an overly large backlog in one queue can trigger memory/disk alarms, affecting publishers or the whole node.

### What If One Queue Has Two Matching Bindings?

Suppose `analytics.jobs` is bound to the same exchange using both `orders.#` **and** `orders.created`. A single publish of `orders.created` has two matching binding paths to the **same queue**. RabbitMQ does not enqueue two copies into the **same queue** simply because two bindings match. Conversely, if there are **two different queues**, each matching queue receives its own copy.

This differs from a publisher performing **two separate publishes** or a consumer receiving a redelivery of an unacked message: those are separate sources of duplicate messages/deliveries, so idempotency is still needed.

## 5. Both Patterns Can Be Combined

A common architecture is **one exchange with multiple queues**, while **each queue has multiple consumers sharing the same task**.

```mermaid
flowchart LR
    P["Order Publisher"] --> E["orders.events / topic"]
    E -->|"orders.created"| BQ["billing.jobs"]
    E -->|"orders.#"| AQ["audit.jobs"]
    BQ --> B1["Billing worker 1"]
    BQ --> B2["Billing worker 2"]
    BQ --> B3["Billing worker 3"]
    AQ --> A1["Audit worker 1"]
    AQ --> A2["Audit worker 2"]
```

An `orders.created` event is routed to **both `billing.jobs` and `audit.jobs`**. Then within the Billing group, one of the three workers receives the delivery from `billing.jobs`; within the Audit group, one of the two workers receives the delivery from `audit.jobs`. **Both groups process the same event, but carry out two different responsibilities.**

Choose topology by **business ownership unit**:

- Billing instances should share the Billing queue so one Billing operation is not processed simultaneously as three separate jobs just because three instances are running.
- Audit should have its own queue, because Billing ACKing successfully does not replace Audit needing to observe and process the event.
- When deploying a new `Notification` service, create a Notification queue and matching binding instead of adding a Notification consumer to the Billing queue. Sharing the Billing queue would make the two service types **compete**, so only one of them would receive each event.

## 6. RabbitMQ Java Client Example: Declaring Two Queues and Multiple Consumers

The sample below illustrates **declaring a topology** with one topic exchange and two queues. It runs on a test broker supporting AMQP 0-9-1 and an account with sufficient `configure`/`write`/`read` permissions. To avoid conflicting with production resources, choose separate vhosts/names when practicing.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;

public class MultiQueuePublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost"); // Adjust host/credentials/TLS/vhost as needed.

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare("orders.events", BuiltinExchangeType.TOPIC, true);
            channel.queueDeclare("billing.jobs", true, false, false, null);
            channel.queueDeclare("audit.jobs", true, false, false, null);

            channel.queueBind("billing.jobs", "orders.events", "orders.created");
            channel.queueBind("audit.jobs", "orders.events", "orders.#");

            byte[] body = """
                    {"eventId":"evt-1001","eventType":"orders.created",
                     "data":{"orderId":"O-1001"}}
                    """.getBytes(StandardCharsets.UTF_8);

            AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                    .contentType("application/json")
                    .contentEncoding("UTF-8")
                    .deliveryMode(2)
                    .messageId("evt-1001")
                    .build();

            channel.confirmSelect();
            channel.basicPublish("orders.events", "orders.created",
                    false, props, body);
            channel.waitForConfirmsOrDie(5000);
        }
    }
}
```

The code uses a **Java text block** (Java 15+) and the RabbitMQ Java Client library. If the project runs an older Java version, replace the text block with a standard JSON string.

Points to understand:

1. `exchangeDeclare` creates/verifies the exchange; `queueDeclare` creates/verifies queues with the given attributes. Declaring an existing resource name with different attributes can raise `406 PRECONDITION_FAILED`.
2. Two `queueBind` calls cause `orders.created` to be routed into **two queues**, not two copies in one queue.
3. `deliveryMode(2)` requests persistent message handling; actual durability also depends on durable queues, queue type, storage, and confirms.
4. `confirmSelect` and `waitForConfirmsOrDie` check publish results via confirms, **not whether both consumers processed it**.
5. The example uses `mandatory=false` for brevity. For production publishes needing detection of messages routed to no queue, configure `mandatory=true` with a **return listener/callback** and publisher confirms. `basic.return` can still happen even when the broker sends a confirm for the publish.

### Competing Consumers on the Same Queue

Run multiple instances of the **same program** subscribing to `billing.jobs`, with each instance opening its own managed connection/channel. The callback illustrates ACK rules:

```java
// Each worker creates its own channel from a connection managed by the worker.
channel.basicQos(10);
boolean autoAck = false;

channel.basicConsume("billing.jobs", autoAck, (consumerTag, delivery) -> {
    long deliveryTag = delivery.getEnvelope().getDeliveryTag();
    try {
        // Must implement yourself: validate schema, check duplicate eventId,
        // commit business transaction before sending ACK.
        processIdempotently(delivery.getBody());
        channel.basicAck(deliveryTag, false);
    } catch (InvalidMessageException invalid) {
        // Permanently invalid message: do not hot-requeue.
        // Goes to DLX if the queue is configured accordingly.
        channel.basicNack(deliveryTag, false, false);
    } catch (TransientProcessingException retryable) {
        // Example chooses not to requeue immediately to avoid a hot loop.
        // Real systems must have designed retry/DLX/quarantine.
        channel.basicNack(deliveryTag, false, false);
    }
}, consumerTag -> {
    // Callback when consumer is cancelled.
});
```

This callback only illustrates **control flow**; `processIdempotently`, `InvalidMessageException`, and `TransientProcessingException` must be defined in business code. Proper DLX/retry must be configured so `requeue=false` does not accidentally drop messages needing retry. Each delivery tag is **channel-scoped**: never ACK a delivery from channel A on channel B, and never ACK an already-ACKed tag. In Java Client, avoid sharing an unsynchronized `Channel` across multiple concurrent publisher threads.

When three identical worker processes run, each calls `basicConsume("billing.jobs", ...)`; RabbitMQ treats them as three consumers on **the same queue**. If an Audit worker runs, it must subscribe to `audit.jobs`, not `billing.jobs`.

## 7. Configuration with Spring AMQP

In Spring Boot, `RabbitTemplate` helps publish; `Queue`, `TopicExchange`, `Binding`, and `RabbitAdmin` support declaring topology; `@RabbitListener` registers consumers. Both patterns show clearly in the configuration:

### 7.1. Two Queues Bound to the Same Topic Exchange

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.beans.factory.annotation.Qualifier;

@Configuration
class OrderRoutingConfiguration {

    @Bean
    TopicExchange ordersEventsExchange() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    Queue billingJobsQueue() {
        return QueueBuilder.durable("billing.jobs").build();
    }

    @Bean
    Queue auditJobsQueue() {
        return QueueBuilder.durable("audit.jobs").build();
    }

    @Bean
    Binding billingBinding(
            @Qualifier("billingJobsQueue") Queue queue,
            TopicExchange ordersEventsExchange) {
        return BindingBuilder.bind(queue)
                .to(ordersEventsExchange)
                .with("orders.created");
    }

    @Bean
    Binding auditBinding(
            @Qualifier("auditJobsQueue") Queue queue,
            TopicExchange ordersEventsExchange) {
        return BindingBuilder.bind(queue)
                .to(ordersEventsExchange)
                .with("orders.#");
    }
}
```

If Spring has `RabbitAdmin` auto-declaration properly configured, the topology beans are used to declare the exchange, queues, and bindings. In a multi-service environment, standardize on **one authoritative topology definition source** or share the exact same contract; declaring the same queue name with different `durable`/arguments can trigger `406 PRECONDITION_FAILED`.

### 7.2. Three Billing Instances Consuming a Shared Queue

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class BillingJobListener {

    private final BillingService billingService;

    BillingJobListener(BillingService billingService) {
        this.billingService = billingService;
    }

    @RabbitListener(queues = "billing.jobs", concurrency = "3")
    public void handleBillingEvent(String json) {
        // Must parse/validate JSON, check eventId,
        // commit transaction, and handle errors per agreed policy.
        billingService.processIdempotently(json);
    }
}
```

Within one application instance, `concurrency="3"` tells the listener container to create concurrent consumers per supported settings. If **three pods** are deployed, each with `concurrency="3"`, a total of **nine consumers** can share queue `billing.jobs`. That boosts parallelism but can also overwhelm downstream databases/HTTP APIs. Always calculate **replicas × concurrency × prefetch** and measure actual performance.

Audit has its own listener:

```java
@Component
class AuditEventListener {
    private final AuditService auditService;

    AuditEventListener(AuditService auditService) {
        this.auditService = auditService;
    }

    @RabbitListener(queues = "audit.jobs", concurrency = "1")
    public void handleAuditEvent(String json) {
        auditService.recordIdempotently(json);
    }
}
```

`BillingService` and `AuditService` are business classes implemented by the learner. Having two listeners does not imply Billing and Audit belong in the same JVM; normally they are **two independently deployed services**. Placing them together in one example merely shows the relationship between queues and consumers.

### 7.3. Prefetch and ACK in Spring AMQP

```yaml
spring:
  rabbitmq:
    host: rabbitmq.internal
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
    publisher-confirm-type: correlated
    publisher-returns: true
```

This is a generic configuration example; adjust it to match your Spring Boot/Spring AMQP version. Spring's `acknowledge-mode: auto` **is not AMQP `autoAck=true`**: the container typically ACKs after the listener completes normally, while errors are handled by container/error-handler configuration. With `MANUAL`, the application itself must invoke `basicAck/basicNack` on the right channel and delivery tag.

`publisher-confirm-type: correlated` does not create queues or guarantee consumers have committed. To detect unroutable publishes, configure mandatory returns and an appropriate return handler callback.

## 8. What Happens When a Consumer or Queue Fails?

### 8.1. One Consumer in a Worker Group Loses Connection

Suppose three Billing consumers read `billing.jobs`. When one consumer loses its connection:

- The broker stops handing new deliveries to that consumer; other healthy consumers can keep taking work from the queue.
- Deliveries whose ACKs were not recorded by the broker before the connection/channel closed can be **redelivered**.
- Messages already processed in the database whose ACKs were lost can be processed again by another consumer, hence the need for **idempotency**.
- If all Billing consumers go down, the queue retains its backlog per storage/TTL/length-limit policies, while the Audit queue can continue operating.

On one queue, **adding consumers increases processing continuity when a worker crashes**, but does not replace queue replication or data recovery if the node hosting the queue fails.

### 8.2. One Subscriber Queue Pauses Consumption

If the Audit consumer stops, messages can still be routed to `audit.jobs` as long as the queue exists and bindings match. Billing keeps ACKing on `billing.jobs`. However, the audit backlog grows and may hit queue limits or node resource alarms. Manage **TTL, backlog limits, memory/disk monitoring, and drain capability** per subscriber queue.

An `autoDelete` or `exclusive` queue has a different lifecycle than a standard durable queue; **do not use temporary queues** if a subscriber must catch up on events emitted while offline without another mechanism.

### 8.3. Dead-Letter and Retry Per Queue

RabbitMQ only dead-letters messages from a **queue** when relevant conditions occur, such as a consumer rejecting with `requeue=false` or TTL/length/delivery-limit rules per configuration. Because Billing and Audit use separate queues, each queue can have its own **dead-letter exchange**, retry policy, and handling schedule.

For example:

- Billing cannot reach its database: controlled retry, avoiding a hot loop.
- Audit encounters invalid schema: send to a dedicated DLQ/quarantine for investigation.
- Billing ACKing successfully does not fix Audit's error and does not remove messages from the Audit queue.

**Do not confuse an exchange routing to multiple queues with the broker automatically retrying across queues.** Routing happens at publish time; retry/redelivery happens per queue's delivery results or policies.

### 8.4. Publisher Confirm Differs from Consumer ACK

| Signal | Timing and sender | What it indicates | Does not guarantee |
| --- | --- | --- | --- |
| Publisher confirm | Broker → publisher channel | Result of broker handling the publish per queue/data-path semantics | All consumers on all queues have finished |
| `basic.return` when mandatory | Broker → publisher | Message could not be routed to a queue per mandatory conditions | Consumer completed business processing |
| Consumer ACK | Consumer → broker | That delivery on one queue was acknowledged by the consumer | Deliveries in other queues were also ACKed |
| Consumer NACK/reject | Consumer → broker | Consumer rejected delivery with requeue or non-requeue option | Message automatically reaches a DLQ if no matching DLX/binding exists |

One fan-out publish to three queues can yield **one publisher confirm stream per publish**, rather than three business confirmations from three consumers. To know whether Billing, Audit, and Analytics have all completed, the application must implement **business completion tracking** per subscriber; publisher confirms do not provide a "business completion barrier".

## 9. Performance, Ordering, Quorum Queues, and Cluster Operations

### 9.1. Adding Consumers and Adding Queues Have Different Costs

**Adding consumers to one queue** generally increases concurrency and connection/channel/consumer counts; the queue still serves deliveries along its own data path. When the queue leader, disk, network, or downstream service is bottlenecked, adding workers may not help further.

**Adding queues to one exchange** creates extra stored/delivered message copies for each matching binding, increasing message counts, disk usage, replication traffic, and dedicated consumers. This isolates Billing/Audit/Analytics needs, but increases RabbitMQ load. Do not create one queue **per instance** of the same service when the goal is simply sharing work, because each instance would process the same event once.

### 9.2. One Queue and Processing Order

If orders with the same `orderId` must be **processed strictly in order**, multiple consumers on the same queue can race. Even if the queue delivers M1 before M2, M2 can still finish first. Mitigations may include single active consumer, controlled prefetch, partitioning by business key, and checking version/sequence in the consumer.

In the **multiple queues** model, Billing and Analytics may see the same event yet finish **at different times**. There is no global order across queues; avoid designs that assume Audit finishes writing before Billing proceeds merely because both queues received the same event.

### 9.3. A Cluster Does Not Automatically Replicate Every Queue's Data

A RabbitMQ cluster spans multiple nodes and shares topology metadata across the broker architecture, yet message data is **not automatically replicated to every node** just because multiple nodes exist.

- **Classic queues** normally store queue data on a single node depending on deployment and related settings.
- **Quorum queues** use Raft replication/consensus among members, requiring a **majority of members** online for quorum operations; they carry different CPU/network/disk costs than classic queues.
- **Adding consumers** does not turn a classic queue into a replicated queue.
- **Adding multiple queues on one exchange** does not make those queues share a single replicated dataset.

For example, suppose Billing uses a three-member quorum queue and Audit uses a classic queue; if one node fails, **the availability of the two queues can differ**. Monitor leaders, member placement, quorum health, disk alarms, and reconnect state instead of checking only consumer counts.

### 9.4. Security and Data Exposure Scope

A new binding to an Audit queue can expose message bodies and headers to **another team or service**. Do not send passwords, tokens, or unnecessary personal data in messages; separate users/vhosts/permissions as required and restrict `configure`, `write`, and `read` permissions appropriately.

In particular, a fanout exchange can send **all messages** to every bound queue, including events outside an intended processing scope. For sensitive data, use topic/direct with tight bindings, verify contracts before adding subscribers, and protect each queue's DLQ, logs, and backups.

## 10. Runbook for Observing Topology and Troubleshooting

Run these commands in an environment with RabbitMQ CLI and appropriate permissions:

```bash
# List exchanges and types in the default vhost.
rabbitmqctl list_exchanges -p / name type durable

# Inspect binding sources, destinations, and routing keys.
rabbitmqctl list_bindings -p / source_name destination_name destination_kind routing_key

# Count backlog and consumers for EACH queue.
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers

# Inspect connections and channel counts.
rabbitmqctl list_connections name state channels

# Inspect node/cluster status during load issues or failover.
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

CLI columns can vary across RabbitMQ releases; verify against the commands for your running version. The Management UI (if enabled) displays consumer counts, queue depth, throughput, bindings, redeliveries, and resource alarms. **You do not need to read production payloads** just to inspect queue or consumer counts.

### When the Publisher Sends but Billing Does Not Receive

1. Verify the publisher used the right **exchange**, **routing key**, and **vhost**.
2. Check the exchange type and **bindings to `billing.jobs`**. With topic, remember `orders.*` differs from `orders.#`.
3. Verify `billing.jobs` exists, has consumers, and check `ready` or `unacknowledged` backlog.
4. Check listener logs, decoding/validation, ACKs, and DLQ/retries. A queue showing `messages_ready=0` may simply mean consumers process very quickly.
5. Check publisher returns and confirms: do not conclude routing succeeded simply because the publish method returned.

### When Every Instance Processes the Same Event Despite Expecting Only One Worker to Handle Each

Check whether instances are **subscribing to separate queues** all bound to the exchange. If each pod creates `billing.jobs.pod-1`, `billing.jobs.pod-2`, `billing.jobs.pod-3` and all three queues receive `orders.created`, then **this is fan-out to three queues**, not competing consumers.

The usual fix is to have all Billing instances subscribe to **one stable shared queue** `billing.jobs`; idempotency is still required for redelivery/publisher retries.

### When One Full Queue Slows Down the Entire Broker

With multiple subscriber queues, one backed-up queue can increase disk/memory pressure, trigger flow control, or raise resource alarms. Identify which queue has publish rate exceeding ACK rate, lacks consumers, or has growing `unacknowledged`, and check appropriate TTL/length policies. You may need to scale that specific consumer group, optimize downstream calls, or enforce load limits—do not assume adding more queues solves congestion.

## 11. Choosing a Topology Across Scenarios

| Requirement | Typically suitable topology | Reason |
| --- | --- | --- |
| 8 workers processing identical thumbnail jobs | **One queue, 8 consumers** | Each job normally needs only one worker at a time |
| Billing, Audit, and Analytics all need order events | **Three queues on one exchange**, each with its own consumers | Each subscriber needs independent receipt and ACK |
| Billing needs to scale from 2 to 6 pods | Keep **one Billing queue**, add consumers | Scale processing capacity without six-fold fan-out |
| Notification needs to track `orders.created` without affecting Billing | **New Notification queue**, appropriate binding | Add an independent responsibility |
| Need per-account ordered event processing | Partition by key / single active consumer or control concurrency | Reduce race conditions and protect contract ordering |
| Audit risks larger backlogs than other groups | Separate Audit queue, cap backlog, and scale Audit | Isolate processing rate and retry/DLQ policies |
| Need node fault tolerance for critical tasks | Choose suitable queue type, e.g., **quorum queue** | Data fault tolerance is decided at the queue layer, not worker count |

## 12. Scenario Exercises

**Scenario A — Three Billing pods:** three pods call `basicConsume("billing.jobs", false, ...)`. Order Service publishes an event and a binding routes it to `billing.jobs`. How many queues receive the message? How many pods normally process one delivery? If the processing pod disconnects before ACK, what can happen?

**Scenario B — Three Billing queues:** each Billing pod has its own queue and all three bind with routing key `orders.created`. Why is one event processed by all three pods? What should change if the requirement is "each event creates an invoice once at the business level"?

**Scenario C — Slow Audit:** Billing ACKs 10,000 events, while Audit has no consumers for an hour. Do Billing and Audit share the same backlog counter? When Audit resumes, are the messages still there if the queue is durable, messages are persistent, and no TTL/limit was breached?

**Scenario D — Topic binding:** Analytics queue binds `orders.#`, Billing binds `orders.created`. Publisher sends `orders.created.eu`. Which queue receives it? Can routing be fixed by adding more Billing consumers?

**Scenario E — No duplicate from bindings, yet duplicate delivery occurs:** a queue has two matching bindings. A consumer sees the same event twice when the publisher loses connection and retries. Distinguish duplicates caused by multiple bindings from those caused by two publishes or redeliveries.

**Scenario F — 3-node cluster:** Billing uses a 3-member quorum queue, Audit uses a classic queue; one node fails. Why can Billing and Audit availability differ even though both receive from the same exchange? Does adding Audit consumers recover the node holding the failed classic queue?

**Scenario G — Security:** a new Notification queue is bound with `orders.#` to send SMS, while the publisher also emits order events containing data Notification does not need. How should you change the contract, bindings, and permissions to avoid widening data exposure?

## 13. Self-Check Questions

1. Why is **one queue with four consumers** not the same as **four queues with one consumer each**?
2. Who decides which queue a message enters: the exchange/binding or the consumer? Who decides which worker receives a delivery from a queue?
3. In a topic exchange, how do `orders.*` and `orders.#` differ?
4. Is RabbitMQ guaranteed to distribute messages in strict **round-robin** across consumers on the same queue? How does prefetch affect this?
5. When one message is routed into two queues, does ACKing on queue A remove the message from queue B?
6. Why does a message routed via two different bindings to the **same queue** not necessarily create two copies in the queue?
7. What distinct problems do publisher confirms, mandatory returns, and consumer ACKs solve?
8. In Spring AMQP, how many consumers does `concurrency=3` across three pods create if each pod runs the same listener?
9. What kinds of work does adding queues to an exchange scale, and how does it increase resource usage?
10. When processing order is a business constraint, what limits should be considered before increasing concurrency?
11. What risk does a quorum queue solve that multiple consumers or multiple bindings cannot?
12. In operations, should retry, dead-letter, TTL, and consumer idempotency be attached to the **queue** or the **exchange**?

## 14. Key Takeaway

**Multiple consumers on one queue** is the pattern for **splitting one work stream** among workers with equivalent responsibilities; each delivery goes to one consumer, though messages can be redelivered so idempotency is still required. **Multiple queues on one exchange** is the pattern for **distributing events to independent subscriber groups**; each queue has its own backlog, ACKs, retry/DLQ, and load limits when bindings match. Both patterns can be combined: **each business group owns its own queue, and each queue scales with multiple consumers**.

Good design starts with processing responsibilities and event contracts, then selects exchange type, routing keys, bindings, queue count, and concurrency. Publisher confirms, consumer acknowledgements, prefetch, idempotency, dead-lettering, quorum queues, permissions, and monitoring keep a RabbitMQ system reliable when real-world network errors, retries, backlogs, or node failovers occur.
