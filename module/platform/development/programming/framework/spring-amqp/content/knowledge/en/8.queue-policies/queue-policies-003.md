# Limiting Message Count and Total Queue Size

## 1. Objectives and Real-World Scenario

In a system using **RabbitMQ and Spring AMQP**, producers can generate messages faster than consumers can process them. For example, `Order Service` emits thousands of `orders.created` events per minute via `RabbitTemplate`, while `Billing Service` slows down due to a database or payment API bottleneck. The `billing.orders` queue accumulates messages, consuming memory, disk space, and increasing processing latency.

RabbitMQ provides **queue length limits** to control the number of waiting messages and their total body size:

- **`max-length`**: limits the **number of messages** waiting in the queue.
- **`max-length-bytes`**: limits the **total body size in bytes** of waiting messages.
- **`overflow`**: determines how the broker handles messages when the queue reaches its limit, such as dropping older messages or rejecting new ones.

This lesson belongs to the **Queue Policies** chapter of the **SPRING_AMQP** module. It builds on exchanges, queues, bindings, `RabbitTemplate`, and `@RabbitListener`; sections on publisher confirms, retries, dead-lettering, transactions, and observability are framed around bounded queues.

After this lesson, you will be able to:

1. Explain `max-length`, `max-length-bytes`, and how `ready` messages are counted compared to `unacknowledged` messages.
2. Choose between `drop-head` and `reject-publish` based on data-loss tolerance and producer feedback requirements.
3. Configure limits using a **RabbitMQ policy** or **queue x-arguments** in Spring AMQP.
4. Understand the interaction between queue limits, publisher confirms, consumer acknowledgments, and dead-letter exchanges (DLX).
5. Read queue metrics to detect backlogs, queue overflow, and dropped messages or rejected publishes.
6. Estimate sensible limits and test behavior when consumers are slow or offline.

## 2. Where Queue Limits Fit in the Message Lifecycle

A message is sent by a publisher to an exchange, then routed via a binding to a queue. The queue delivers messages to consumers, typically via `basic.consume`. In Spring AMQP, `RabbitTemplate` performs publishing and the listener container executes `@RabbitListener` methods.

```mermaid
flowchart LR
    P["Order Service<br/>RabbitTemplate"] --> E["orders.events<br/>TopicExchange"]
    E -->|"orders.created"| Q["billing.orders<br/>bounded queue"]
    Q --> C["@RabbitListener<br/>Billing consumer"]
    Q -.->|"overflow: drop-head"| DLX["Dead-letter exchange<br/>if configured"]
    P -.->|"publish rejected<br/>on reject-publish"| N["Publisher confirm NACK"]
```

These limits apply per **queue**, not directly across the entire exchange:

- An exchange can route the same message to multiple queues. Each queue has an independent limit policy.
- A queue can receive messages from multiple exchanges and multiple producers. All contribute to the same queue's backlog.
- An exchange finding no matching queue is an **unroutable** case; it is handled via publisher returns or an alternate exchange, which is **different** from a message being routed to a queue that has reached its limit.
- A message that entered the queue and failed consumer processing can be requeued or dead-lettered. That is an **acknowledgment/retry** concern, not necessarily overflow.

### 2.1. Ready and Unacknowledged Are Not the Same

Messages in a queue are typically observed in two groups:

| State | Meaning | Relation to length limits |
| --- | --- | --- |
| **Ready** (`messages_ready`) | Messages waiting to be delivered to a consumer | Counted toward queue count and byte limits |
| **Unacknowledged** (`messages_unacknowledged`) | Messages already delivered to a consumer while the broker awaits ack/nack | **Not counted** toward normal queue length limits |
| **Total** (`messages`) | Sum of ready and unacknowledged in common management views | Can exceed `max-length` because of in-flight messages |

For example, a queue has `max-length = 1_000`, with 900 ready messages and 250 unacknowledged messages. The observed total can be **1,150 messages**, even though the configured limit is only 1,000. This does not mean the broker is ignoring the limit: the limit targets messages **ready in the queue**, not all messages currently held by consumers.

If a consumer's connection drops, unacked deliveries can return to the ready state; therefore, check the backlog after reconnects and design consumers to handle duplicates.

> **Key point:** `max-length` does not limit the number of concurrently executing requests. To bound in-flight messages, also look at `prefetch`, listener concurrency, and downstream capacity.

## 3. Two Core Limits: Count and Total Bytes

### 3.1. `max-length`: Limiting Waiting Message Count

`max-length` is an integer representing how many **ready** messages the queue is configured to retain at a time via policy/arguments.

Suppose `billing.orders` has a limit of 5 messages and no consumer:

```text
Queue: [m1][m2][m3][m4][m5]    (at max-length = 5)
Publish m6:
  - drop-head      -> drops m1, keeps [m2][m3][m4][m5][m6]
  - reject-publish -> refuses m6 into queue, keeps [m1]...[m5]
```

This example shows logical behavior for messages of equal priority with no concurrent interactions. In real systems, delivery ordering is also affected by queue type, priorities, requeues, multiple consumers, and other mechanisms.

Strength: easy to relate to the number of pending transactions. Limitation: **does not control size** if message bodies vary widely (e.g., 1 KB vs. 1 MB).

### 3.2. `max-length-bytes`: Limiting Total Body Size

`max-length-bytes` limits the **total body bytes of ready messages** in the queue. This is not an exact measure of all RAM/disk space the queue uses: metadata, indexes, protocol framing, storage, and replication copies add separate overhead.

Suppose a queue has a **10 MiB** limit:

- 2,000 messages × 2 KiB/body ≈ 3.91 MiB; has not reached the byte limit.
- 400 messages × 32 KiB/body = 12.5 MiB; exceeds the byte limit even with a small message count.
- If both `max-length = 10_000` and `max-length-bytes = 10 MiB` are set, **whichever threshold is reached first triggers the corresponding overflow behavior**.

Do not treat `max-length-bytes` as a hard quota preventing total disk usage from exceeding an absolute number. Physical footprint also depends on internal metadata, queue type, replication, broker storage, and concurrency characteristics. Messages larger than the threshold or concurrent publishes should be tested on your actual broker version and queue type.

### 3.3. Comparing and Choosing Thresholds

| Attribute | `max-length` | `max-length-bytes` |
| --- | --- | --- |
| Unit | Message count | Message body bytes |
| Answers the question | How many events are waiting? | Roughly how heavy is the waiting payload? |
| Strength | Easy to size backlog by traffic rate/latency | Prevents large payloads from crowding out small ones |
| Weakness | One huge message still counts as one | Does not directly reflect business work item count |
| Recommendation | Size alongside consumer throughput | Size alongside real body sizes (average, P95/P99) |

For payloads with widely varying sizes, use **both limits** and verify the effect of whichever limit is hit first. Numbers should be grounded in SLOs and load testing, not one-size-fits-all defaults across every queue.

## 4. When Full: What Does Overflow Decide?

Limits only make sense when you understand how the broker handles new or old messages at the boundary. RabbitMQ supports these common overflow options (exact capabilities depend on queue type and broker version):

| Mode | When the queue reaches the limit | Good fit for | Things to watch out for |
| --- | --- | --- | --- |
| **`drop-head`** (typically default) | Drops oldest messages from the head of the queue to make room for new ones | Telemetry/latest state matters more than history; losing old messages is acceptable | Without a matching DLX, dropped messages can be lost; the publisher of the new message does not get a NACK just because an old message was dropped |
| **`reject-publish`** | Rejects new publishes to the queue at the limit; with publisher confirms, the broker sends a NACK per supported semantics | Workflows that must preserve already-queued messages; publisher can pause, back off, or retain in an outbox | Producer must handle NACKs and prevent infinite retries; multi-queue routing can produce mixed outcomes |
| **`reject-publish-dlx`** (where supported by broker/queue type) | Variant that rejects publishes and routes rejected messages to a DLX | Cases requiring capture of rejected messages where supported | Verify broker version, queue type, how publishers are notified, and dead-letter semantics before use |

**Do not assume every queue type supports every mode.** Classic queues and quorum queues have differences in overflow handling, replication, and dead-lettering. Check the documentation for your running RabbitMQ version, especially for `reject-publish-dlx` or strict dead-letter guarantees.

### 4.1. Does `drop-head` Automatically Save Messages to a DLQ?

No. With `drop-head`, messages evicted due to queue limits **can be dead-lettered** if the queue has an appropriate dead-letter exchange configured and the broker supports dead-lettering that condition. Without a configured DLX and binding to a destination queue, evicted messages risk being permanently lost to the application.

```mermaid
flowchart TD
    IN["Publish m6"] --> Q["Queue at max-length"]
    Q --> MODE{"overflow?"}
    MODE -->|drop-head| OLD["Evict oldest message at head"]
    OLD --> DLX{"Valid DLX?"}
    DLX -->|Yes| D["Attempt routing old message to DLQ"]
    DLX -->|No| LOST["Old message may be lost"]
    MODE -->|reject-publish| R["Reject message m6"]
    R --> PUB["Publisher receives NACK<br/>when using confirms"]
```

Having a DLX alone does not guarantee messages land in a DLQ: there must be a **matching exchange/binding/queue**, and you must check dead-letter policies, permissions, queue type, and broker health. Especially for high-reliability workloads, verify dead-letter guarantees and potential data loss under broker failures.

### 4.2. `reject-publish` Does Not Mean Auto-Retry

When the broker rejects a message because the queue is full:

1. The publisher must **detect** the rejection, typically via a publisher confirm NACK.
2. The application must decide whether to keep it in an outbox, retry with backoff, throttle upstream, or report a business error.
3. Tight immediate retries into an already full queue add load without resolving the bottleneck.
4. When a single publish routes to multiple queues, **one queue may reject while another accepts**; the application may receive a NACK, and retrying the whole message can create duplicates in the queues that already accepted it.

Therefore, event IDs and consumer idempotency are essential when designing retry paths. Do not interpret a single NACK as proof that every target queue failed to receive the message.

### 4.3. Do Not Confuse with TTL, DLX, and Alternate Exchange

| Feature | Where does it trigger? | Primary effect |
| --- | --- | --- |
| `max-length`, `max-length-bytes` | Queue receives new messages and threshold is reached | Caps ready backlog |
| `message-ttl` | Message waits longer than its lifetime | Expires messages; can dead-letter |
| DLX | Message is dead-lettered from a queue due to reject/nack without requeue, TTL, length limit, and other supported causes | Forwards removed messages via dead-letter mechanism |
| Alternate exchange | Exchange **cannot route a message to any queue** | Provides fallback routing for unroutable messages |
| Consumer prefetch | Broker delivers unacked messages to a consumer | Bounds in-flight messages per consumer |

If a queue has already accepted a message and no consumer is online, the message stays in the queue under the queue's length policy. **An alternate exchange is not triggered just because a queue is full, consumers are offline, or a listener is slow** once the primary exchange has routed the message to that queue.

## 5. Configuring Limits via RabbitMQ Policy

A **RabbitMQ policy** is usually the preferred way to manage and adjust queue limits in operations. Policies match queue name patterns within a vhost; you can adjust thresholds without editing queue declarations in source code and redeploying services.

### 5.1. Policy for Count, Byte Size, and Overflow Mode

Example targeting the exact queue name `billing.orders` in vhost `/`:

```bash
rabbitmqctl set_policy -p / --apply-to queues BILLING_QUEUE_LIMIT "^billing[.]orders$" '{"max-length":10000,"max-length-bytes":20971520,"overflow":"reject-publish"}'
```

Meaning:

- `BILLING_QUEUE_LIMIT` is the policy name.
- `^billing[.]orders$` is a regex matching only the `billing.orders` queue. The dot is written `[.]` so it matches a literal dot in regex.
- `max-length: 10000` caps ready messages at 10,000.
- `max-length-bytes: 20971520` corresponds to 20 MiB of message bodies.
- `overflow: reject-publish` rejects new publishes at the limit instead of dropping older messages.
- `--apply-to queues` and `-p /` specify the **resource type and vhost** the policy targets.

**Choose one clear source of truth** for limits. When a setting is both declared in queue x-arguments and defined in a regular policy, the client-provided argument typically takes precedence over the policy for the same key; operator policies have their own enforcement rules, especially for numeric caps. Do not assume updating a policy will override queues that already define x-arguments.

### 5.2. Policy Using `drop-head`

For example, if a queue stores state updates where newer messages supersede older ones:

```bash
rabbitmqctl set_policy -p / --apply-to queues STATUS_QUEUE_LIMIT "^devices[.]latest$" '{"max-length":5000,"max-length-bytes":10485760,"overflow":"drop-head"}'
```

This policy represents a **business trade-off**, not a safe default for payments/orders. With `drop-head`, you preserve newer messages at the cost of losing older ones; evaluate data replayability and DLX needs.

### 5.3. Inspecting, Updating, and Clearing Policies

```bash
# List policies declared in the vhost
rabbitmqctl -p / list_policies

# Inspect queues and waiting messages
rabbitmqctl -p / list_queues name messages_ready messages_unacknowledged consumers

# Clear policy if permitted in a test environment
rabbitmqctl -p / clear_policy BILLING_QUEUE_LIMIT
```

In production administration, prefer configuration management tools, IaC, or controlled change procedures. CLI options can vary across RabbitMQ releases; check `rabbitmqctl help set_policy`, `help list_policies`, and `help list_queues`.

### 5.4. Changing Policies When a Queue Already Holds Data

Updating a policy changes limits on a live queue. For example, lowering `max-length` from 10,000 to 2,000 while the queue holds 8,000 ready messages can cause the broker to apply overflow behavior to the existing backlog. With `drop-head`, the consequence can be **evicting older queued messages**.

Before changing thresholds:

1. Check queue depth, ingress/egress rates, consumers, and current broker utilization.
2. Verify the overflow mode, effective policy, and whether the DLX actually routes anywhere.
3. Estimate the impact on existing queued messages and active producers.
4. Test in a production-like environment, then apply through a controlled change process.
5. Monitor publisher NACKs, DLQ depth, queue depth, and consumer latency immediately after the change.

## 6. Configuring via Queue x-Arguments in Spring AMQP

If topology is managed by the application and you want limits set **at queue declaration time**, use `QueueBuilder` with the corresponding x-argument keys:

| Broker policy key | Queue declaration argument |
| --- | --- |
| `max-length` | `x-max-length` |
| `max-length-bytes` | `x-max-length-bytes` |
| `overflow` | `x-overflow` |

Example:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BillingQueueArgumentsConfig {

    @Bean
    Queue billingOrders() {
        return QueueBuilder.durable("billing.orders")
                .withArgument("x-max-length", 10_000L)
                .withArgument("x-max-length-bytes", 20_971_520L)
                .withArgument("x-overflow", "reject-publish")
                .build();
    }
}
```

These arguments are sent when the client issues `queue.declare`; the broker stores them with the created queue resource. For an existing queue, redeclaring the same name with different properties/arguments can cause a `PRECONDITION_FAILED` error (typically code `406`), closing the declaring channel. **Do not delete a queue containing live data just to bypass this error.** Instead, plan a migration to a new queue or move mutable limits to policies.

The `BillingQueueArgumentsConfig` snippet is an **alternative** to using the `BILLING_QUEUE_LIMIT` policy; do not enable two conflicting sources at once. Also, avoid defining another `@Bean Queue` with the same name and conflicting configuration in the same application.

### When to Use a Policy vs. x-Arguments?

| Factor | RabbitMQ policy | Queue x-arguments |
| --- | --- | --- |
| Ownership | Infrastructure/vhost and operations workflows | Spring AMQP application configuration |
| Operational changes | Easy to update via policy without code changes | May require code changes and redeclare/migration handling |
| Scope | Name/regex pattern, can target multiple queues | Specific declared queue |
| Risk | Misconfigured pattern or unexpected policy priority | Hard to alter attributes on existing queues; mismatch errors |
| Best suited for | Backlog tuning in coordination with SRE/DevOps | Fixed topology fully controlled by the application owner |

Generally, **policies are preferable for operational thresholds** that may need tuning under load. Queue declarations should focus on stable structure such as name, durability, queue type, and bindings. Either way, align with your operations team and verify the effective configuration on the broker.

## 7. Spring AMQP: Complete Topology and Consumer

The example below uses a **policy** for limits; Spring AMQP code only declares the topology and processes messages. This keeps topology declarations separated from operational threshold tuning.

### 7.1. Dependency and Spring Boot Configuration

```xml
<!-- Let Spring Boot BOM manage compatible versions -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: ${RABBITMQ_VHOST:/}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 4
        prefetch: 20
```

These are **Spring Boot/Spring Rabbit properties for AMQP 0-9-1**, not RabbitMQ queue policy names. `max-length` and `max-length-bytes` are configured via broker policies as in section 5, or x-arguments in code as in section 6.

`acknowledge-mode: auto` means **the Spring listener container automatically acks after successful processing**. It is not the RabbitMQ Java client's `autoAck=true` mode. `prefetch: 20` caps unacked deliveries per configured consumer/container scope; it does not turn a 10,000 queue limit into 20.

### 7.2. Declaring the Exchange, Queue, and Binding

```java
package example.messaging;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderMessagingTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "billing.orders";
    public static final String CREATED_KEY = "orders.created";

    @Bean
    public TopicExchange orderEventsExchange() {
        return new TopicExchange(EXCHANGE, true, false);
    }

    @Bean
    public Queue billingOrders() {
        // Backlog limits are configured via RabbitMQ policy.
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    public Binding billingOrdersBinding(
            Queue billingOrders, TopicExchange orderEventsExchange) {
        return BindingBuilder.bind(billingOrders)
                .to(orderEventsExchange)
                .with(CREATED_KEY);
    }
}
```

If `RabbitAdmin` auto-declaration is enabled and the RabbitMQ user has sufficient permissions, Spring can send commands to create the exchange/queue/binding when a connection opens. However, successful queue declaration **does not prove a policy matched the queue**: verify the vhost, pattern, and effective arguments/policies on the broker.

### 7.3. Publisher and Listener

```java
package example.messaging;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String eventId) {
        rabbitTemplate.convertAndSend(
                OrderMessagingTopology.EXCHANGE,
                OrderMessagingTopology.CREATED_KEY,
                eventId);
    }
}
```

```java
package example.messaging;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingConsumer {

    @RabbitListener(queues = OrderMessagingTopology.QUEUE)
    public void onCreated(String eventId) {
        // Business logic example requiring idempotency by eventId.
        System.out.println("Handle event: " + eventId);
    }
}
```

When the listener processes quickly, the backlog stays small. When the listener slows down or stops, `messages_ready` grows; once it hits the policy threshold, the broker applies the `overflow` mode.

**Connecting topology and policy:** the producer sends to an **exchange**; the limit applies to the queue the exchange routes to. If the routing key does not match a binding, the message never enters this queue, and the queue limit is **not** why the message did not arrive.

## 8. Publisher Confirms: Detecting `reject-publish` in Spring

If the policy uses `reject-publish`, the producer must detect when the broker rejects a message due to a full queue. Spring AMQP supports publisher confirms; you can register callbacks on `RabbitTemplate` to observe ACK/NACK signals.

```java
package example.messaging;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class PublishConfirmObserver {

    public PublishConfirmObserver(RabbitTemplate template) {
        template.setConfirmCallback((correlationData, ack, cause) -> {
            if (ack) {
                // Broker confirms publish according to confirms semantics.
                return;
            }
            // Count publish failures, log correlation ID, and categorize the cause.
            System.err.println("Publish was nacked: " + cause);
        });

        template.setReturnsCallback(returned -> {
            // Invoked when a message is unroutable and mandatory is enabled.
            System.err.println("Unroutable routingKey="
                    + returned.getRoutingKey());
        });
    }
}
```

In production environments, use structured logging/metrics, correlation data, and an explicit publish-result handler. `RabbitTemplate` holds only one callback of each type per instance; do not let multiple components overwrite one another. To prevent data loss, consider storing events in a **transactional outbox** before publishing and marking status upon confirmation.

Distinguishing the signals:

| Signal | What does it tell you? | What does it **not** prove? |
| --- | --- | --- |
| Publisher confirm ACK | The broker processed the publish under confirm semantics | That the consumer finished processing or every target queue will keep the message forever |
| Publisher confirm NACK | The broker could not confirm the publish; with `reject-publish`, the message may have been rejected due to overflow | That all queues in a multi-route publish failed to receive the message |
| Publisher return with mandatory | The message could not be routed to any queue per return semantics | That a full queue caused it, or that a consumer processed it |
| Consumer ACK | Delivery was confirmed on the receiving side per ack mode | That the producer automatically received confirmation of a successful database transaction |

**Do not use publisher returns instead of publisher confirms to detect full queues.** A message can **route validly** to a queue yet be rejected by `reject-publish`; that is not the same failure as an unmatched routing key.

### 8.1. What If a Publish Routes to Multiple Queues?

Suppose `orders.events` is a topic exchange and two queues both bind `orders.created`:

```mermaid
flowchart LR
    P["RabbitTemplate<br/>orders.created"] --> E["orders.events"]
    E --> Q1["billing.orders<br/>full: reject-publish"]
    E --> Q2["audit.orders<br/>has room: accepts message"]
    Q1 -.-> N["Publisher may receive NACK"]
```

When `billing.orders` rejects the message while `audit.orders` accepts it, retrying the entire publish can create **duplicate messages in `audit.orders`**. Your retry policy must account for partial outcomes across multiple queues. Idempotent consumers and stable event IDs reduce the impact.

### 8.2. Why Not Just Enable Infinite Retries?

Client-side retries do not speed up consumers or create extra broker capacity. If the queue stays full, tight retry loops add pressure on connections/channels and the broker. Apply appropriate **exponential backoff, jitter, retry budgets, and circuit breakers/backpressure**, combined with monitoring and out-of-broker persistence if business requirements demand it.

## 9. Dead-Lettering and Queue Limits: Data Loss or Redirection?

In this SPRING_AMQP lesson, dead-lettering is an important companion to **`drop-head`** when you want visibility into evicted older messages.

### 9.1. DLX Diagram for Evicted Messages

```mermaid
flowchart TD
    E["Exchange orders.events"] --> Q["billing.orders<br/>max-length + drop-head"]
    Q -->|"old messages evicted"| DLX["billing.dlx"]
    DLX -->|"billing.evicted"| DLQ["billing.evicted.dlq"]
    Q -->|"remaining messages"| C["Billing @RabbitListener"]
```

To establish that path, you need to:

1. Declare the DLX, DLQ, and target binding.
2. Configure the DLX/routing key on the **source queue** via policy or x-arguments.
3. Choose `overflow: drop-head` on the source queue if old evicted messages should go to the DLX.
4. Check dead-letter guarantees for your queue type and broker version; do not assume every broker failure preserves messages.
5. Monitor DLQ growth and define a handling/redrive process rather than accumulating messages indefinitely.

### 9.2. Spring AMQP Example Declaring a Source Queue with DLX

This is an **alternative illustration** to `BillingQueueArgumentsConfig` in section 6; do not enable two queue beans with the same name and conflicting settings:

```java
@Configuration
class LimitedQueueWithDlxConfig {

    @Bean
    Queue limitedQueue() {
        return QueueBuilder.durable("billing.orders")
                .deadLetterExchange("billing.dlx")
                .deadLetterRoutingKey("billing.evicted")
                .build();
    }

    @Bean
    DirectExchange deadLetterExchange() {
        return new DirectExchange("billing.dlx", true, false);
    }

    @Bean
    Queue evictedMessages() {
        return QueueBuilder.durable("billing.evicted.dlq").build();
    }

    @Bean
    Binding evictedMessagesBinding(
            Queue evictedMessages, DirectExchange deadLetterExchange) {
        return BindingBuilder.bind(evictedMessages)
                .to(deadLetterExchange)
                .with("billing.evicted");
    }
}
```

With this example, the limit and overflow mode can be set via policy:

```bash
rabbitmqctl set_policy -p / --apply-to queues BILLING_DROP_OLD "^billing[.]orders$" '{"max-length":10000,"max-length-bytes":20971520,"overflow":"drop-head"}'
```

For this Java snippet to compile standalone, the imports used are `org.springframework.context.annotation.*`, `org.springframework.amqp.core.Queue`, `QueueBuilder`, `DirectExchange`, `Binding`, and `BindingBuilder` (in a real file, declare full imports per your project). If replacing the `billing.orders` bean from section 7, keep a single queue bean/configuration source.

**Note:** A DLX also receives messages rejected/nacked by consumers without requeue, expired via TTL, and other supported cases. If you need to distinguish overflow evictions from processing failures, inspect broker dead-letter metadata (when available), separate queues/policies, or attach explicit event metadata.

### 9.3. With `reject-publish`, Should You Expect Messages in the DLQ?

Not automatically. In standard `reject-publish`, **new messages are rejected at enqueue time**, rather than older messages being evicted from the queue to dead-letter as in `drop-head`. If rejected new messages must be captured, the producer must handle publish results or use a supported mechanism such as `reject-publish-dlx` on a broker/queue type where it is supported and tested.

Hence, **a DLX does not replace NACK handling** in the publisher. In payment systems, an outbox and controlled retries are usually far more important than relying solely on a DLQ for unaccepted messages.

## 10. Sizing Limits from Business Load

Setting thresholds too low causes frequent message drops/rejections; setting them too high can mask slow consumers and shift storage pressure onto the broker.

### 10.1. From Traffic Rate, Outage Window, and Body Size

You can use these variables:

- `R`: message arrival rate to the queue, in messages/second.
- `C`: actual processing rate, in messages/second.
- `T`: outage or slowdown duration to tolerate, in seconds.
- `S`: average or relevant percentile body size, in bytes/message.

When consumers stop completely, estimated backlog is **N ≈ R × T** messages; estimated total body bytes is **B ≈ N × S**.

When consumers remain active but slower than producers, backlog grows at roughly **N ≈ max(R − C, 0) × T** messages.

For example, suppose a queue receives an average of **200 messages/second**, must tolerate **60 seconds** of consumer downtime, and each body is about **2 KiB**:

- Estimated backlog: 200 × 60 = **12,000 messages**.
- Approximate total body size: 12,000 × 2 KiB = **24,000 KiB** (about 23.4 MiB).
- A starting hypothesis could be `max-length = 15000` and `max-length-bytes = 33554432` (32 MiB), **provided** the broker has sufficient resources and the team has chosen the right overflow mode.

These numbers are illustrative only; real capacity sizing must account for traffic bursts, P95/P99 payload sizes, headers, replication, storage latency, recovery time, and overall broker resource limits.

### 10.2. Validating Decisions Against SLOs

| Question | If the answer is "yes" |
| --- | --- |
| Must every message be processed and never silently lost? | Prefer `reject-publish` + producer confirm handling + outbox/backpressure |
| Do newer messages completely supersede older ones? | Consider `drop-head`, but verify the true business condition |
| Do payload sizes vary dramatically? | Add `max-length-bytes` and inspect body-size percentiles |
| Are multiple queues bound to the same event? | Design idempotency because publish retries can duplicate events in other queues |
| Must you tolerate minutes/hours of consumer downtime? | Size for peak load, check storage/replication, and plan consumer scaling |
| Can fallback/DLQs also fill up? | Set monitoring, retention, and processing policies for secondary queues too |
| Does the broker use quorum queues? | Verify quota, replication, overflow, and dead-lettering behavior for your exact version |

Do not treat queue limits as the sole load-control mechanism. Combine producer rate control, consumer concurrency, prefetch tuning, downstream latency management, and scaling plans.

## 11. Observing and Diagnosing a Full Queue

### 11.1. Metrics to Monitor

| Metric / Signal | Meaning |
| --- | --- |
| `messages_ready` | Messages waiting to be processed; primary figure for evaluating `max-length` |
| `message_bytes_ready` (if exposed by your environment) | Total body/message bytes reported for ready messages; verify exact metric semantics for your broker |
| `messages_unacknowledged` | Deliveries handed to consumers awaiting ack; high values indicate slow processing, large prefetch, or stuck consumers |
| `messages` | Total displayed messages, typically ready + unacked |
| Ingress / publish rate | Incoming message rate compared against consumer processing rate |
| Deliver / ack rate | Delivery and completion rate |
| Publisher NACK / confirm timeout | Indicates rejected publishes or other failures; correlate with broker logs |
| Dead-letter queue depth | Tracks messages routed due to overflow, TTL, rejections, and other causes |
| Disk/memory alarms, blocked connections | Broker throttling publishers due to resource exhaustion, independent of queue `max-length` |
| Consumer count and backlog age | Identifies stopped consumers, slow processing, or aging messages |

A queue with low, flat `messages_ready` does not always mean a healthy system: if `messages_unacknowledged` is climbing and processing times are growing, consumers may be holding many messages without finishing them. Monitor both.

### 11.2. Inspection Commands on a Test Broker

```bash
# List queues and backlogs on vhost /
rabbitmqctl -p / list_queues name messages_ready messages_unacknowledged messages consumers

# List policies in the vhost
rabbitmqctl -p / list_policies

# Inspect arguments and byte counts if supported by your version
rabbitmqctl -p / list_queues name arguments message_bytes_ready
```

Appropriate permissions are required. Column names can vary across RabbitMQ versions and queue types; check `rabbitmqctl help list_queues` or use the RabbitMQ Management UI, HTTP API, or your organization's metrics stack. Inspect **effective policy/queue arguments** alongside message counts.

### 11.3. Diagnostic Scenarios

**Scenario A: Ready approaches the limit, producer gets NACKs**

- Confirm the queue uses `reject-publish`, and the policy pattern and vhost match.
- Check whether consumers are running and whether the ack rate lags behind the publish rate.
- Ensure NACKs are logged with event IDs; retain messages at the source/outbox and apply controlled backoff.
- Do not hammer a full queue with continuous immediate retries.

**Scenario B: Ready stays flat, yet older events disappear**

- Check `drop-head` or message TTL/expiration, queue arguments/policies, and DLX configuration.
- Check whether the DLQ is receiving evicted messages.
- Compare ingress/egress rates and policy change events; do not assume consumer acks are the cause.

**Scenario C: Dashboard shows total messages exceeding `max-length`**

- Compare `messages_ready` and `messages_unacknowledged`.
- Remember that queue limits generally count ready messages, not directly capping in-flight deliveries.
- Check consumer prefetch, concurrency, and connection health if unacked counts are high.

**Scenario D: Lowered `max-length`, yet messages keep accumulating**

- Verify the policy matches the right vhost and queue pattern.
- Check whether the queue has matching x-arguments overriding a regular policy.
- Check whether the broker enforces the limit on your queue type and whether concurrency or implementation differences apply.
- Do not delete a production queue just to experiment. If incompatible attributes must change, plan a migration.

## 12. Hands-On Lab: Observing Both Overflow Modes

Run this in a local/test RabbitMQ instance with the Spring Boot code from section 7. The lab intentionally uses small limits for easy observation.

### Step 1: Prepare the Queue and Policy

Start the test broker and Spring Boot app, and verify that `orders.events`, `billing.orders`, and the `orders.created` binding exist. Pause the Billing listener or run a separate publisher-only app so the queue is not drained immediately.

Set a `drop-head` policy with a limit of 5 messages:

```bash
rabbitmqctl set_policy -p / --apply-to queues BILLING_TEST "^billing[.]orders$" '{"max-length":5,"overflow":"drop-head"}'
```

### Step 2: Publish 8 Messages with Clear IDs

Invoke the publisher sequentially with `event-01` through `event-08`, then inspect ready message counts and drain them with a test consumer.

Under simple lab conditions with no competing consumers and no other eviction causes, the queue retains **the 5 newer messages** after the broker evicts older ones to make room. If a DLX is bound, inspect the dead-letter queue as well.

Do not interpret this lab as an absolute ordering guarantee across all queue types, priorities, or multi-consumer topologies.

### Step 3: Switch to `reject-publish`

In the same test environment, empty the queue cleanly and update the policy:

```bash
rabbitmqctl set_policy -p / --apply-to queues BILLING_TEST "^billing[.]orders$" '{"max-length":5,"overflow":"reject-publish"}'
```

Publish 8 messages sequentially with correlation IDs and publisher confirms enabled. Observe:

- The queue caps ready messages at 5 (under lab conditions).
- Messages past the limit are rejected under `reject-publish`.
- Publisher confirms can report NACKs for rejected publishes.
- Once consumers process some messages, a publisher retrying **with backoff** can resume enqueueing, while still guarding against duplicates.

### Step 4: Test the Byte Limit

Start with a cleanly observable test queue; set `max-length` sufficiently high and `max-length-bytes` small (e.g., 4 KiB) to trigger overflow by **body size**. Send small-body and large-body messages and compare results under `drop-head` vs. `reject-publish`.

Note: byte limits apply to message bodies and broker enforcement internals; do not measure purely by Java `String.length()`, because UTF-8 encoding can take more bytes than character count.

### Step 5: Test with In-Flight Consumers

Slow down the listener or hold unacked messages (in the lab) and observe `messages_ready`, `messages_unacknowledged`, and total `messages`. Use the numbers to explain why total can exceed `max-length`. Then restore the listener and confirm no unexpected duplicate-processing errors occur.

### Step 6: Clean Up the Lab

Remove the test policy and restore the original setup:

```bash
rabbitmqctl -p / clear_policy BILLING_TEST
```

Only change policies, stop consumers, or drop messages in environments you control. In production, changing thresholds or overflow modes can directly affect live queued data.

## 13. Pre-Production Checklist

- [ ] Confirmed which vhost, broker, and queue type the queue uses.
- [ ] Measured peak publish rate, ack rate, backlog, and real body sizes.
- [ ] Sized `max-length` and `max-length-bytes` against SLOs, including consumer outage windows.
- [ ] Decided whether **dropping old messages** or **rejecting new publishes** fits the business workflow.
- [ ] Verified overflow behavior supported by classic/quorum queues on the target broker version.
- [ ] Established a single configuration source (policy or x-arguments) and checked precedence.
- [ ] If using `drop-head`, verified DLX/bindings and defined handling for evicted messages.
- [ ] If using `reject-publish`, ensured producers observe confirms and implement retry/backoff/outbox as needed.
- [ ] Ensured consumers are idempotent and handle redeliveries and publish-retry duplicates.
- [ ] Configured metrics/alerts for `ready`, `unacked`, publisher NACKs, DLQ depth, and broker alarms.
- [ ] Ran integration tests for normal load, offline consumers, overflow, and reconnects before rollout.

## 14. Self-Check Questions

1. A queue has `max-length = 1000`, `messages_ready = 900`, and `messages_unacknowledged = 250`. Why can the total still be 1,150?
2. When message bodies range from 1 KiB to 200 KiB, is setting only `max-length` enough to control storage pressure? Why?
3. Under `drop-head`, which messages can be evicted when the queue is full? How can you capture evicted messages in a DLQ?
4. With `reject-publish`, what must the publisher enable to detect broker rejections? Why cannot `mandatory` and publisher returns replace it?
5. A message is routed to two queues: one queue is full and rejects it, while the other accepts it. What can happen if the publisher retries the entire message?
6. Why must lowering a `max-length` policy on a queue that already holds data be evaluated for message-loss risk?
7. Both a RabbitMQ policy `max-length` and a queue argument `x-max-length` exist with different numbers. How would you check which value is actually in effect?
8. If a system has many `unacknowledged` messages but few `ready` messages, will raising the queue limit fix a slow consumer?
9. When a business event must be processed without silent drops, should you choose `drop-head` or `reject-publish`? What additional mechanisms are needed?
10. Design a lab comparing `max-length` and `max-length-bytes` using 10 messages of varying sizes, and list the metrics to collect.

**Key takeaway:** `max-length` and `max-length-bytes` are **per-queue ready backlog limits**, while `overflow` determines how messages are handled when thresholds are reached. Queue policies help protect the broker, but do not guarantee business data integrity on their own. In Spring AMQP, combine proper topology, publisher confirms, acks, retry/backoff, DLX, idempotency, and queue-metrics observability for reliable asynchronous processing.
