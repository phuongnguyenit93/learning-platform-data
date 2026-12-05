# Overflow: Dropping Head Messages or Rejecting Publishes by Queue Capacity

In RabbitMQ, producers can send messages faster than consumers can process them. As the backlog grows, the queue consumes storage space, increases latency, and causes older messages to lose value. **Queue length limits** and **overflow behavior** are mechanisms that let RabbitMQ decide what to do when a queue reaches its limit: **drop older messages at the head of the queue** (`drop-head`) or **reject new messages** (`reject-publish`); some broker versions and queue types also provide the `reject-publish-dlx` variant.

This lesson belongs to the **Queue Policies** chapter in the **SPRING_AMQP** module. After learning how to use `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings, you need to understand overflow to design routing, delivery confirmations, retries, dead-lettering, transactions, and monitoring for reliable asynchronous systems. Overflow is a decision about **retaining or rejecting messages when a queue is full**; it does not replace retry mechanisms or consumer acknowledgments.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the message count limit `max-length` from the body size limit `max-length-bytes`.
2. Predict which messages a queue retains under `drop-head`, and what signal a publisher receives under `reject-publish`.
3. Distinguish messages evicted due to overflow, rejected publishes, expired TTLs, dead-lettered messages, and unroutable messages.
4. Configure queue limits via RabbitMQ policies or queue arguments in Spring AMQP, and understand the nuances when changing settings on existing resources.
5. Observe publisher confirms, queue depth, and DLQs; select overflow behavior based on business requirements and the capabilities of the **specific queue type and RabbitMQ version**.

## 2. Why Can a Queue Fill Up?

RabbitMQ buffers messages in queues to decouple producer and consumer rates:

~~~mermaid
flowchart LR
    P["Producer<br/>RabbitTemplate<br/>150 msg/s"] --> E["Exchange"]
    E --> Q["Queue<br/>Limit: 1,000 messages"]
    Q --> C["Consumer<br/>@RabbitListener<br/>60 msg/s"]
    Q -.-> O{"Backlog grows<br/>to the limit"}
    O --> A["drop-head:<br/>evict old messages"]
    O --> B["reject-publish:<br/>reject new messages"]
~~~

If a producer sends 150 messages/second and a consumer completes 60 messages/second, the backlog can grow by roughly 90 messages/second before considering factors like prefetch, retry delays, and other consumers. Without limits, a queue can grow very large even if the system is not immediately failing.

A limit **does not make consumers faster**. It only defines how the broker reacts when the backlog exceeds the threshold. To address the root cause, you still need to measure throughput, resolve bottlenecks, tune concurrency appropriately, throttle producers, and establish error-handling policies.

### Terminology

| Term | Meaning |
|---|---|
| **Ready messages** | Messages waiting in the queue to be delivered |
| **Unacknowledged messages** | Messages already delivered to consumers but not yet acknowledged |
| **Queue length limit** | Threshold limiting the number of messages held by the queue as counted by the broker |
| **Queue size limit** | Threshold limiting total body size of messages within the queue's limit scope |
| **Overflow behavior** | Action when the queue hits a limit: drop old messages or reject new ones |
| **Dead-letter exchange (DLX)** | Exchange that can receive messages dead-lettered by supported queue conditions |
| **Publisher confirm** | Signal from the broker reporting publish outcome to the producer; independent of consumer acknowledgment |

In RabbitMQ documentation on length limits, **unacknowledged messages are not counted as waiting messages in the queue** when evaluating length limits. Be careful how you read `messages_ready`, `messages_unacknowledged`, and `messages` in management tools. Do not use an ambiguously defined "total messages" figure to infer whether a queue has reached its threshold.

## 3. Two Types of Limits: Count and Size

RabbitMQ typically provides these parameters for supported queues:

| Policy property | Queue declaration argument | Example | Meaning |
|---|---|---|---|
| `max-length` | `x-max-length` | `1000` | Limit by message count |
| `max-length-bytes` | `x-max-length-bytes` | `10485760` | Limit total message body size in bytes |
| `overflow` | `x-overflow` | `drop-head` | Action to take when a limit is exceeded |

If **both `max-length` and `max-length-bytes`** are set, whichever condition is reached first triggers overflow. For instance, on a queue capped at 1,000 messages and 10 MiB of body bytes, 200 large messages may hit the byte limit before 1,000 messages, whereas many small messages may hit the count limit first.

`max-length-bytes` is based on total **message body** size as accounted by the broker; it does not equal the exact RAM or disk space consumed by the queue, since metadata, indexes, replication, and internal overhead add extra cost. Do not treat `max-length-bytes` as a hard cap on total server resource usage.

**Thresholds are not necessarily strict instantaneous caps at every observation point.** With concurrent publishing, asynchronous message ingestion, and queue-type characteristics, RabbitMQ may briefly exceed thresholds before applying overflow. Treat them as controlled backlog throttling mechanisms rather than byte-exact or message-exact guarantees under all circumstances.

## 4. drop-head: Prioritizing Newer Messages

`drop-head` is a common overflow behavior and typically the default for queues supporting length limits. When room is needed for a new message, the broker **drops one or more waiting messages from the head of the queue**. These are usually the oldest waiting messages, though you should not infer strict FIFO ordering from this description if the queue uses priorities, requeues, or special delivery behaviors.

### 4.1. Ordered Example

Assume a simple FIFO queue with no consumers, no priorities, `max-length = 5`, and `overflow = drop-head`:

| Step | Producer sends | Queue after step | Evicted message |
|---|---|---|---|
| 1 | M1 | M1 | — |
| 2 | M2 | M1, M2 | — |
| 3 | M3 | M1, M2, M3 | — |
| 4 | M4 | M1, M2, M3, M4 | — |
| 5 | M5 | M1, M2, M3, M4, M5 | — |
| 6 | M6 | M2, M3, M4, M5, M6 | **M1** |
| 7 | M7 | M3, M4, M5, M6, M7 | **M2** |

~~~mermaid
flowchart LR
    A["Queue full<br/>M1 · M2 · M3 · M4 · M5"]
    N["Publish M6"] --> A
    A --> D["Drop M1<br/>from head of queue"]
    D --> K["Queue now holds<br/>M2 · M3 · M4 · M5 · M6"]
~~~

This is an idealized model to illustrate the behavior. In live operation, a consumer may fetch messages early, messages may expire via TTL, and certain queue types have distinct backlog management semantics.

### 4.2. Does the Publisher Know M1 Was Dropped?

Do not rely on the publisher confirm for **M6** to know that **M1** was evicted. Under `drop-head`, M6 can be accepted by the broker and confirmed with `ack` to the publisher while M1 is removed from the queue. An earlier `ack` received when M1 was published **is not retroactively revoked** when M1 is later evicted.

Therefore:

- Publisher `ack=true` **does not mean** "the message will remain in the queue until processed."
- `drop-head` can cause **intentional policy-driven message loss**; it is unsuitable for data that must be processed completely without recovery mechanisms.
- Overflow eviction is not a `NO_ROUTE` error; the exchange may have initially routed the message to the queue successfully.

### 4.3. With a DLX Configured

If the queue configures a **dead-letter exchange** and the broker version/queue type supports dead-lettering for overflow, evicted messages can be dead-lettered instead of simply discarded. For example, M1 is routed via the DLX to an audit queue.

~~~mermaid
flowchart TD
    P["Publish M6"] --> Q["orders.work.q<br/>drop-head, max-length=5"]
    Q -->|"Keep M6"| C["New message waiting for processing"]
    Q -->|"M1 evicted from head"| DLX["orders.dlx"]
    DLX --> DLQ["orders.overflow.dlq"]
~~~

The DLX must exist, with a matching binding and necessary permissions to route; configuring a DLX name **does not automatically create a DLQ**. Depending on queue type and dead-lettering strategy, forwarding to a DLQ has its own reliability limits. If zero data loss is required, verify the dead-letter path and real broker guarantees.

## 5. reject-publish: Preserving Existing Backlog and Rejecting New Messages

With `overflow = reject-publish`, a full queue can **reject new publishes** rather than actively deleting older queued messages to make room. This fits cases where already-accepted data must be preserved and the producer is responsible for slowing down, reporting errors, or persisting messages for later retry.

Still using `max-length = 5` with no consumers:

| Step | Producer sends | Queue after step | Publish outcome |
|---|---|---|---|
| 1–5 | M1…M5 | M1, M2, M3, M4, M5 | Accepted |
| 6 | M6 | Mostly retains M1…M5 | M6 may be rejected by the broker |
| 7 | M7 | Mostly retains M1…M5 | M7 may be rejected by the broker |

Notice the word **"may"**: length limits and publish rejections can temporarily overshoot in real execution, especially with concurrent publishing. Do not write tests assuming that message `limit + 1` is always rejected at an exact boundary across every queue type and version.

### 5.1. Signal to the Publisher

With RabbitMQ supporting `reject-publish` and **publisher confirms** enabled, the broker can send a publisher `basic.nack` for publishes rejected due to a full queue. In Spring AMQP, the producer should observe the confirm callback or corresponding confirm mechanism on `RabbitTemplate`:

~~~text
publish M6 -> exchange finds binding to queue
queue rejects due to overflow = reject-publish
publisher receives negative confirm (nack) for rejected publish
~~~

A **publisher confirm** `basic.nack` is completely distinct from a **consumer** `basic.nack` sent to reject a delivery. They share a protocol method name, but the two signal flows serve different roles.

Without confirms enabled, `RabbitTemplate.convertAndSend(...)` completing without throwing an exception **does not prove** the message was accepted by the queue. The system must include publish rejection in the producer's error contract.

### 5.2. mandatory and basic.return Do Not Replace Confirms

A message rejected by `reject-publish` still had a valid route from the exchange to the queue; it was rejected at queue enqueue time due to capacity limits. This differs from **unroutable** (where the exchange finds no matching queue). Therefore:

- `mandatory=true` and **publisher returns** detect unroutable messages via `basic.return`.
- **Publisher confirms** observe whether the broker accepted or rejected a publish, including queue rejection on overflow.
- Do not treat a `312 NO_ROUTE` return callback as the primary signal for `reject-publish`.

If the target exchange does not exist, the broker normally closes the channel with `404 NOT_FOUND`; that is yet another separate case, not queue overflow.

### 5.3. A Single Publish Can Route to Multiple Queues

This is a critical risk:

~~~mermaid
flowchart TD
    P["Producer sends 1 publish"] --> E["Exchange"]
    E -->|"Binding A"| A["queue A<br/>has room: accepts message"]
    E -->|"Binding B"| B["queue B<br/>full: reject-publish"]
    B -.-> N["Publisher may receive nack"]
~~~

When a publish routes to multiple queues, **one queue rejecting** does not mean RabbitMQ rolls back copies accepted by the remaining queues. The producer may receive a negative confirm even though queue A already accepted the message. If the producer blindly resends the entire publish without deduplication, queue A can receive duplicate copies.

Design implication: producer retries need **stable message IDs / idempotency keys**, bounded retries, and system-state reconciliation. Never assume `nack` always means "no queue received the message."

## 6. Comparing drop-head, reject-publish, and reject-publish-dlx

| Criterion | `drop-head` | `reject-publish` | `reject-publish-dlx`* |
|---|---|---|---|
| When queue exceeds limit | Evicts old messages at the head to make room | Rejects newly published messages | Rejects new messages and attempts to dead-letter rejected messages |
| Priority | Keep newest data | Preserve already-accepted backlog | Preserve backlog and provide a path for rejected new messages |
| Producer feedback | New publishes can receive confirm `ack` | Rejected publishes can receive confirm `nack` | Verify confirm semantics for your broker version and queue type |
| Main risk | Loss of old messages if no DLX/retention exists | Producer must handle rejections; retries can duplicate | Depends on dead-letter support, topology, and queue type |
| Good fit for | Telemetry/live status where old readings stale quickly | Tasks/commands that must protect existing backlog | Throttling scenarios needing a fallback path for rejected messages where supported |

\* **`reject-publish-dlx` is not an option you can assume works across every queue type and RabbitMQ version.** Before using it, check the RabbitMQ documentation for your exact version, queue type, dead-letter features, and actual test results. For systems needing broad compatibility or uncertain queue types, the two modes to master first are `drop-head` and `reject-publish`.

Your choice should follow **message semantics**:

- **Fast-expiring data** such as sensor readings every 5 seconds or real-time UI metrics: keeping the latest snapshot may matter more than keeping every past sample; `drop-head` can make sense.
- **Payment charges, invoice creation, order confirmations:** evicting old messages can corrupt business workflows; prioritize preserving accepted data, handling publish rejections, and verifying durability requirements.
- **Multi-subscriber events:** one slow subscriber hitting `reject-publish` can trigger negative confirms for the publisher even while other subscribers accepted the message. Design to avoid blind retries causing duplicates.

Do not pick a policy solely because it keeps queue depth below a number. First establish who is accountable when data is dropped or publishing fails.

## 7. How Queue Type and RabbitMQ Version Affect Behavior

RabbitMQ supports multiple queue types, commonly **classic queues** and **quorum queues**. They differ in storage, replication, practical ordering under certain conditions, feature support, and semantics of advanced capabilities.

| Question when configuring | Why verify it? |
|---|---|
| Is the queue classic or quorum? | You cannot assume all overflow modes behave identically across queue types |
| Which broker version is running? | Features and limits can change between releases |
| Is `reject-publish-dlx` supported? | Support depends on queue type/version; do not copy from online snippets blindly |
| Does the queue use priority, TTL, DLX, or single active consumer? | Order and timing of messages leaving the queue may differ from minimal FIFO examples |
| What guarantees does dead-lettering provide? | Evaluate separately rather than assuming a DLX path automatically prevents data loss |
| Has a queue with the same name already been declared? | Changing client `x-arguments` does not automatically update an existing queue |

For **quorum queues**, certain limits and overflow modes have differences or restrictions compared to classic queues; read the documentation and changelog for the exact RabbitMQ server you run. Do not make blanket claims such as "quorum queues always allow all overflow modes" or "at exactly 1,000 messages every subsequent publish is guaranteed to be rejected." For critical workloads, test against the exact queue type and target production configuration.

Official reference docs (select the matching version):

- [RabbitMQ Queue Length Limits](https://www.rabbitmq.com/docs/maxlength) — limits and overflow.
- [RabbitMQ Policies](https://www.rabbitmq.com/docs/parameters) — policies, operator policies, and application rules.
- [RabbitMQ Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — dead-letter triggers, configuration, and limitations.
- [RabbitMQ Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — confirms and consumer acknowledgments.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — `RabbitTemplate`, listeners, and admin/declarations.

URLs under "docs" generally point to current documentation; if your system runs an older RabbitMQ/Spring AMQP version, switch to the matching branch/version and verify before applying.

## 8. Declaring Overflow with a RabbitMQ Policy

A **RabbitMQ policy** is a convenient way to apply a group of parameters to queues matching a pattern. Its advantage is that operational parameters can be managed or adjusted without editing Java code and redeploying consumers.

In a test environment, for queue name `lab.overflow.q`, max count 5, and mode `drop-head`:

~~~bash
rabbitmqctl set_policy --apply-to queues \
  "lab-drop-head" "^lab\.overflow\.q$" \
  '{"max-length":5,"overflow":"drop-head"}'
~~~

Switch to `reject-publish` by setting the corresponding policy **after verifying precedence rules and existing policies**:

~~~bash
rabbitmqctl set_policy --apply-to queues \
  "lab-reject-publish" "^lab\.overflow\.q$" \
  '{"max-length":5,"overflow":"reject-publish"}'
~~~

These examples use Bash-style shell quoting; in PowerShell/Windows, adjust quotes and backslashes for your shell. Run them in your lab virtual host and verify the effective policy applied in the RabbitMQ Management UI. Avoid having **two policies matching the same queue** without understanding priority, since policies follow specific selection/precedence rules.

In the RabbitMQ Management UI, the equivalent steps are:

1. Open the **Policies** management page for the right virtual host.
2. Create a policy with a pattern matching the exact lab queue and `Apply to = Queues`.
3. Set `max-length = 5` and `overflow = drop-head` or `reject-publish`, depending on the test run.
4. Confirm on the queue's detail page that the policy is in effect, rather than only checking the created policy record.

### 8.1. Policy vs. x-Arguments: Which Takes Precedence?

Clients can declare `x-max-length` and `x-overflow` directly when creating a queue. RabbitMQ also has **regular policies** and **operator policies** for administrative limits. When attributes overlap, precedence depends on policy type and parameter:

- For many parameters, a **client-provided x-argument** takes precedence over a **regular policy** for the same key.
- An **operator policy** can enforce administrative bounds, especially for numeric limits; the lower limit is typically selected when stricter bounds are required.
- Exact merging rules, especially for non-numeric properties, should be checked for your exact RabbitMQ version.

Therefore, if you change `overflow` in a policy yet the queue keeps using the old behavior, inspect **client arguments**, matching policies, policy priorities, and operator policies. Do not conclude a policy "doesn't work" merely by glancing at the message count in the queue.

### 8.2. Why Prefer Policies for Operational Configuration?

Thresholds often need adjustment with traffic: 5,000 messages today might be too low or too high after scaling consumers. With regular policies, operations teams can tune limits where supported by the queue type and feature. However, some attributes cannot be changed on existing resources or are restricted by the broker; **policies do not turn every queue argument into dynamic configuration**.

If you already hardcoded `x-max-length` in an annotation or `QueueBuilder`, changing a regular policy may **not override** the client value. When migrating to policy-based management, address precedence rules and plan changes to existing topology carefully.

## 9. Declaring Queue Limits with Spring AMQP

If the application owns the topology, you can set queue arguments via `QueueBuilder`. Spring AMQP example with `spring-boot-starter-amqp`:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OverflowLabTopology {

    @Bean
    DirectExchange overflowLabExchange() {
        return new DirectExchange("lab.overflow.x", true, false);
    }

    @Bean
    Queue dropHeadQueue() {
        return QueueBuilder.durable("lab.overflow.drop.q")
                .withArgument("x-max-length", 5)
                .withArgument("x-overflow", "drop-head")
                .build();
    }

    @Bean
    Queue rejectPublishQueue() {
        return QueueBuilder.durable("lab.overflow.reject.q")
                .withArgument("x-max-length", 5)
                .withArgument("x-overflow", "reject-publish")
                .build();
    }

    @Bean
    Binding dropHeadBinding(DirectExchange overflowLabExchange,
                            Queue dropHeadQueue) {
        return BindingBuilder.bind(dropHeadQueue)
                .to(overflowLabExchange)
                .with("drop");
    }

    @Bean
    Binding rejectPublishBinding(DirectExchange overflowLabExchange,
                                 Queue rejectPublishQueue) {
        return BindingBuilder.bind(rejectPublishQueue)
                .to(overflowLabExchange)
                .with("reject");
    }
}
~~~

Explanation:

- `lab.overflow.x` is a direct exchange.
- Key `drop` routes messages to `lab.overflow.drop.q`; key `reject` routes to `lab.overflow.reject.q`.
- Both queues are capped at 5 messages but use different overflow modes.
- `x-max-length` must be passed as a number, not the string `"5"`; mismatched field-table types can cause the broker to reject the declaration.
- Queue/exchange/binding `@Bean`s are normally declared by `RabbitAdmin` when configuration and broker permissions permit. If a resource already exists with incompatible attributes, the broker can return `PRECONDITION_FAILED`.

**Use this code only in a test environment** or rename the resources for your own lab. Do not deploy against a previously created queue with different arguments expecting Spring AMQP to auto-update every property.

### 9.1. Configuring via `@Queue` on `@RabbitListener`

For systems that declare topology right on the listener, you can use `@Argument`:

~~~java
import org.springframework.amqp.rabbit.annotation.Argument;
import org.springframework.amqp.rabbit.annotation.Exchange;
import org.springframework.amqp.rabbit.annotation.Queue;
import org.springframework.amqp.rabbit.annotation.QueueBinding;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class WorkConsumer {

    @RabbitListener(bindings = @QueueBinding(
        value = @Queue(
            value = "orders.work.q",
            durable = "true",
            arguments = {
                @Argument(
                    name = "x-max-length",
                    value = "1000",
                    type = "java.lang.Integer"
                ),
                @Argument(
                    name = "x-overflow",
                    value = "reject-publish"
                )
            }
        ),
        exchange = @Exchange(
            value = "orders.work.x",
            type = "direct",
            durable = "true"
        ),
        key = "order.process"
    ))
    public void handle(String payload) {
        // Business processing; idempotency needed if redelivery occurs.
    }
}
~~~

In the annotation, `@Argument(value = "1000", type = "java.lang.Integer")` converts the value to the numeric type required by the broker. `x-overflow` is a mode string. Setting `x-max-length` on the queue differs from setting `max-length` in a policy; choose one source of truth to avoid conflicts.

### 9.2. Caution When Modifying Existing Queues

If a queue has already been declared with certain arguments, editing code and restarting can be rejected due to **inequivalent arguments**. To transition management from x-arguments to policies, verify which attributes are updatable and prepare an appropriate migration. Never delete a durable queue containing live messages just "so it can be redeclared."

## 10. Enabling Publisher Confirms to Observe reject-publish

In Spring Boot, configure the appropriate properties on supported versions:

~~~properties
spring.rabbitmq.publisher-confirm-type=correlated
spring.rabbitmq.publisher-returns=true
spring.rabbitmq.template.mandatory=true
~~~

In this lesson, **publisher confirms are the most important signal for observing `reject-publish`**. Publisher returns and `mandatory` are also enabled so you do not confuse an **unroutable** message with a **queue-full rejection**.

The snippet below illustrates registering callbacks on `RabbitTemplate`; the connection factory must actually enable publisher confirms, and the publisher must use the template that has these callbacks registered:

~~~java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class OverflowPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OverflowPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
        this.rabbitTemplate.setConfirmCallback((correlation, ack, cause) -> {
            String id = correlation == null ? "unknown" : correlation.getId();
            System.out.printf(
                    "CONFIRM id=%s ack=%s cause=%s%n", id, ack, cause
            );
        });
        this.rabbitTemplate.setReturnsCallback(returned -> {
            System.err.printf(
                    "RETURN code=%d exchange=%s routingKey=%s%n",
                    returned.getReplyCode(),
                    returned.getExchange(),
                    returned.getRoutingKey()
            );
        });
    }

    public void publish(String routingKey, String messageId) {
        rabbitTemplate.convertAndSend(
                "lab.overflow.x",
                routingKey,
                messageId,
                new CorrelationData(messageId)
        );
    }
}
~~~

Implementation notes:

- `RabbitTemplate` has shared confirm/returns callbacks; registering them in a constructor here is for demonstration only. In a real application, configure callbacks in **one single component owning the template** so multiple components do not overwrite each other.
- `CorrelationData(messageId)` correlates a publisher confirm with its publish call; it does not automatically persist messages in an outbox or deduplicate processing.
- Callbacks and publish results are **asynchronous**. For workflows that make transactional decisions, implement a bounded wait with timeout or callback-driven state tracking.
- `ack=true` does not guarantee the consumer finished business logic or that the message stays in the queue. `ack=false` does not prove every target queue failed to receive the message.
- If the same template is shared across other parts of the application, never swap callbacks without clear ownership and correlation management.

Example loop sending seven messages to each test queue (run once the application has created the topology and **no consumer** is reading the queues):

~~~java
for (int i = 1; i <= 7; i++) {
    publisher.publish("drop", "D" + i);
    publisher.publish("reject", "R" + i);
}
~~~

Because publishes and confirms are asynchronous, wait long enough during testing and log correlation IDs; do not inspect the queue immediately after the loop and treat that snapshot as the final state.

## 11. Side-by-Side Queue Experiment

### Setup

1. Use a dedicated RabbitMQ instance for practice; verify the broker version and queue type. The two queues in the example primarily illustrate **classic queues** where the corresponding overflow behavior is supported.
2. Create the topology from section 9 and confirm the exchange/bindings appear in the RabbitMQ Management UI.
3. Do not start listeners for `lab.overflow.drop.q` and `lab.overflow.reject.q`; active consumers can drain messages immediately and skew backlog tests.
4. Enable publisher confirms matching your application configuration.
5. Send D1…D7 via key `drop` and R1…R7 via key `reject`.

### Expected Results in the Simplified Model

| Observation | drop-head, max-length 5 | reject-publish, max-length 5 |
|---|---|---|
| New messages D6/R6 | D6 can be accepted to replace older messages | R6 can be rejected because the queue is full |
| Steady backlog | Mostly D3…D7 | Mostly R1…R5 |
| Producer signal | New publishes typically confirm `ack` | Rejected publishes can confirm `nack` |
| Head of queue | D1, D2 evicted in this FIFO model | R1, R2 retained |
| Any `basic.return 312 NO_ROUTE`? | No, if exchange/binding are valid | Not the normal overflow signal |

This is a **conceptual simulation for learning**, not a hard assertion for every broker and version. Under concurrent burst load, different queue types, other policies, or active consumers, counts and ordering can vary. Cross-check confirm logs, queue arguments/policies, ready counts, and actual message lists.

### Extending the Experiment with a DLX

To see `drop-head`-evicted messages move to a DLQ, configure additional dead-letter topology:

~~~java
@Bean
DirectExchange overflowDlx() {
    return new DirectExchange("lab.overflow.dlx", true, false);
}

@Bean
Queue overflowDlq() {
    return QueueBuilder.durable("lab.overflow.dlq").build();
}

@Bean
Binding overflowDlqBinding(DirectExchange overflowDlx,
                           Queue overflowDlq) {
    return BindingBuilder.bind(overflowDlq)
            .to(overflowDlx)
            .with("drop");
}
~~~

To complete the example, source queue `lab.overflow.drop.q` must be created with `x-dead-letter-exchange = "lab.overflow.dlx"` (or an equivalent policy), and the dead-letter routing key must match the `drop` binding if not overridden. For example:

~~~java
QueueBuilder.durable("lab.overflow.drop.q")
        .withArgument("x-max-length", 5)
        .withArgument("x-overflow", "drop-head")
        .deadLetterExchange("lab.overflow.dlx")
        .build();
~~~

Note: the second snippet is an **alternative declaration when creating the source queue**, not a statement you can apply directly to an already-existing queue. To enable a DLX on an existing queue, use a policy or migration approach permitted by your RabbitMQ version.

After verifying the DLX, send more messages and check whether evicted messages land in `lab.overflow.dlq`. If not, inspect the DLX/binding, permissions, and dead-letter support of your queue type/version before drawing conclusions.

## 12. When Should You Choose Each Overflow Mode?

| Design question | If "yes" | Direction to consider |
|---|---|---|
| Do older messages quickly become stale? | E.g., only the latest sensor state matters | `drop-head` with loss metrics |
| Can accepted tasks never be dropped? | Financial commands, order creation, mandatory workflows | Avoid intentional `drop-head`; consider `reject-publish` and durable persistence |
| Can the producer throttle or store unaccepted messages? | Outbox/backpressure/bounded retries available | `reject-publish` is more viable |
| Does one publish go to multiple queues? | Multi-subscriber events with independent backlogs | Account for one queue nacking while another accepts |
| Do you need to inspect evicted messages? | Auditing, monitoring, or reprocessing required | Design an appropriate DLX and verify feature support |
| Does the queue use quorum or special features? | Yes | Check version/capabilities and test before configuring |

**Example 1 — real-time dashboard:** a queue stores temperature updates every second. If consumers fall behind, keeping recent data may be preferable while safely skipping older samples. `drop-head` fits if the application tolerates losing intermediate updates and emits warning metrics.

**Example 2 — payments:** every message triggers a payment step or invoice record. Using `drop-head` without recovery risks losing business operations. You typically need message preservation, publisher confirms, negative-confirm handling, an outbox, idempotency, and capacity scaling plans.

**Example 3 — multi-subscriber fanout:** a slow audit queue hits `reject-publish` while a notification queue keeps accepting. If the producer retries the entire publish, the notification queue may process duplicates. Separate subscriber responsibilities, define confirm semantics, and use stable event IDs.

## 13. Common Errors and How to Diagnose Them

| Symptom | Possible cause | How to check |
|---|---|---|
| Queue hovers near limit while new messages still enter | `drop-head` is active and evicting old messages | Check effective policy, queue arguments, DLQ, and publish rate |
| Publisher confirms `nack` despite valid exchange/binding | Queue rejecting publishes due to overflow, or another broker error | Check effective overflow policy, queue depth, queue type, and confirm cause |
| Producer sees no errors while messages vanish | Confirms disabled; `drop-head`; or messages expired via TTL | Trace publish, route, enqueue, consume, and TTL stages separately |
| Changing policy has no effect on overflow mode | Client `x-overflow` takes precedence or another policy matches | Inspect effective arguments, policy priorities, and operator policies |
| Spring AMQP startup fails with `PRECONDITION_FAILED` | Existing queue has incompatible arguments | Compare actual broker topology and plan a controlled migration |
| DLQ stays empty despite `drop-head` running | Missing DLX/binding, permissions, or dead-letter support | Verify DLX, dead-letter routing key, queue type, and broker logs |
| Queue grows past `max-length` | Counting unacked total, brief overshoot, or checking wrong metric | Compare ready vs. unacked, queue type/version, and effective policy |
| Test shows no overflow | Active consumer draining messages, wrong binding, or policy not matching | Stop consumers during test; verify queue, exchange, and routing key |

**Distinguish these four event categories:**

- **Unroutable:** exchange finds no queue; `mandatory=true` can trigger `basic.return`.
- **Overflow `reject-publish`:** exchange routed the message, but the queue rejected the new publish; observe publisher confirms.
- **Overflow `drop-head`:** the queue can evict an older already-routed message; the earlier publisher confirm for that old message does not retroactively change.
- **Consumer processing failure:** the message was delivered, the listener failed, and depending on ack/retry/DLX it is requeued, dead-lettered, or discarded. Overflow mode does not govern that entire flow.

## 14. Integrating Overflow with Retries, Dead-Lettering, and Resilience

A reliable asynchronous design treats overflow as **one resource-protection layer**, paired with business-level safeguards:

~~~mermaid
flowchart TD
    P["Producer + Outbox"] --> C{"Publish confirmed by broker?"}
    C -->|"Accepted"| Q["Queue holds backlog"]
    C -->|"Nack / uncertain outcome"| S["Persist state, bounded retry<br/>and idempotency"]
    Q --> O{"Overflow policy"}
    O -->|"drop-head"| D["Old message evicted<br/>or dead-lettered if configured"]
    O -->|"reject-publish"| R["New message rejected"]
    Q --> L["@RabbitListener processes"]
    L --> A{"Business logic succeeds?"}
    A -->|Yes| ACK["Consumer ack"]
    A -->|No| DLX["Retry / reject / DLQ<br/>per design"]
~~~

Key considerations:

1. **Publisher confirms and consumer acks are different.** Confirms report how the broker handled the publish; consumer acks relate to a delivered message.
2. **Producer retries are not consumer retries.** When a queue rejects a publish, the producer decides when to resend. When a consumer fails on a received message, retry/requeue belongs to delivery handling.
3. **An outbox prevents losing publish intent** when publish outcomes are uncertain, but requires stable identification and idempotent consumers to handle duplicates.
4. **A DLX is not an absolute guarantee** if target queues, bindings, permissions, or dead-letter strategies fall short. Verify end-to-end.
5. **Overflow does not replace backpressure.** With chronically slow consumers, dropping or rejecting only bounds damage; find the bottleneck and throttle producers.
6. **Transactions do not disable overflow.** Even when integrating transactions, understand rejection possibilities, connection drops, and the actual transaction scope of all participating components.

## 15. Self-Check Exercises

### Exercise 1 — Predicting Queue Contents

FIFO queue with no consumer, `max-length=3`, `overflow=drop-head`. Producer sends A, B, C, D, E. Which messages remain in the queue?

**Answer in the simplified model:** C, D, E. A and B are evicted from the head in order. In production systems, TTL, priorities, concurrency, and queue characteristics can alter observed ordering.

### Exercise 2 — Analyzing a Nack

A queue has a valid binding, `overflow=reject-publish`, `max-length=10`. The publisher receives a negative confirm when the queue is full. Is this `312 NO_ROUTE`, and should it retry immediately in a tight loop?

**Hint:** No; the broker routed to the queue, which rejected the new message. Continuous tight retries only increase load. Wait for the backlog to drain, apply bounded backoff, record publish state, and verify idempotency.

### Exercise 3 — Multiple Queues on One Exchange

A publish routes to queue A (has room) and queue B (`reject-publish`, full). The producer receives a `nack`. Why could resending immediately duplicate data?

**Hint:** Queue A may have already accepted the message even though B rejected it. Retrying the entire publish can deliver another copy to A. Use stable IDs and idempotent consumers, or separate publish paths and orchestrate appropriately.

### Exercise 4 — Choosing a Policy for the Business Case

System A emits sensor status 20 times/second; System B emits invoice-creation commands. Recommend an overflow mode for each and state the data-loss tolerance criteria.

**Hint:** System A can choose `drop-head` if only the latest reading matters and eviction metrics are tracked. System B should avoid dropping older tasks; prioritize preservation, monitor publish rejections, use an outbox, and handle full-queue conditions safely.

### Exercise 5 — Reading Metrics

RabbitMQ Management UI reports `messages_ready=5`, `messages_unacknowledged=20`, and policy `max-length=5`. Can you conclude the policy is broken because total messages equal 25?

**Hint:** No. Distinguish ready vs. unacknowledged and how queue length limits apply; unacknowledged messages already delivered to consumers cannot be combined into total count to claim a policy violation.

### Exercise 6 — Policy Update Has No Effect

A queue was created with `x-overflow=drop-head`. Operations adds a regular policy `overflow=reject-publish`, yet older messages still get dropped. Formulate a diagnostic hypothesis.

**Hint:** Check precedence between effective client arguments and regular policies, operator policies, queue type/version, and pattern/priority. If an existing x-argument must be removed, plan an appropriate topology migration.

### Exercise 7 — Testing Overflow DLX

A queue uses `drop-head` and defines `x-dead-letter-exchange`, yet the DLQ never receives M1 when the queue fills up. List diagnostic steps.

**Hint:** Verify the DLX exists, check the dead-letter routing key and binding, permissions, queue type support, effective policy/arguments, and broker logs. Do not assume the message is still in the queue simply because the DLQ is empty.

## 16. Checklist Before Enabling Overflow in Production

- [ ] Defined **data-loss semantics**: can old messages be dropped, or must every accepted task be preserved?
- [ ] Documented queue type, RabbitMQ version, count/byte limits, and the actually supported overflow mode.
- [ ] Decided the configuration source of truth: regular policy, operator policy, or client `x-arguments`, and verified precedence.
- [ ] Verified the target virtual host, existing queues, declaration permissions, and migration plan.
- [ ] Enabled publisher confirms if rejected publishes must be detected; do not rely solely on synchronous exceptions.
- [ ] Distinguished `basic.return NO_ROUTE` from negative publisher confirms caused by overflow.
- [ ] For multi-queue routing, designed **idempotency** before retrying whole publishes.
- [ ] If using a DLX, verified exchange/queue/binding/permissions and dead-letter capability of the queue type.
- [ ] Monitored `messages_ready`, `messages_unacknowledged`, publish/consume throughput, publisher nacks, DLQs, and drop/reject rates.
- [ ] Tested slow consumers, stopped consumers, publisher bursts, network failures, and broker restarts.
- [ ] Established operational responses as backlog nears limits: scaling consumers, throttling producers, alerting, and retaining critical payloads.

**Key takeaway:** `drop-head` frees space by evicting waiting messages at the head of the queue; `reject-publish` prioritizes retaining the existing backlog and rejects new publishes past the limit. They represent **two distinct business trade-offs**. Understanding queue limits, publisher confirms, dead-letter policies, and queue-type/version constraints helps Spring AMQP applications handle backlogs intentionally, prevent silent message loss, and build observable, verifiable asynchronous pipelines.
