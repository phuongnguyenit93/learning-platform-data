# Dead-letter reliability by queue type and policy

In a Spring AMQP application, sending a failed message to a **dead-letter exchange (DLX)** isolates unprocessable data and supports investigation and recovery. However, **having a DLX does not guarantee that a message will reach the dead-letter queue**. The level of guarantee also depends on the **source queue type**, **dead-letter strategy**, **overflow policy**, destination queue availability, and how the application acknowledges messages.

This lesson centers on a real-world problem: an order-processing system using `RabbitTemplate` and `@RabbitListener` must retain failed orders when RabbitMQ runs into trouble, while controlling duplicate messages, full queues, or misrouted DLXs.

**After this lesson, you will be able to:**

- Distinguish the dead-letter transfer reliability of **classic queues**, **quorum queues**, and the role of **streams**.
- Explain why `at-most-once` can lose messages, whereas `at-least-once` can create duplicate messages.
- Configure policies for quorum queues and identify conditions that invalidate `at-least-once`.
- Combine Spring AMQP, publisher confirms, manual acks, idempotent processing, and `x-death` inspection to design an operable error-handling workflow.

## 1. Dead-lettering is a new internal publish inside the broker

Suppose a producer sends an `order.created` event to `orders.main`. The consumer reads the event, detects invalid data, and calls `basicReject(deliveryTag, false)`. If `orders.main` has a DLX configured, RabbitMQ attempts to **republish** the message to the DLX, which then routes it to the target queue via bindings.

```mermaid
flowchart LR
    P["RabbitTemplate / producer"] --> E["orders.events"]
    E --> Q["orders.main<br/>source queue"]
    Q --> C["@RabbitListener"]
    C -->|"ACK success"| A["Complete"]
    C -->|"reject, requeue=false"| X["orders.dlx"]
    Q -->|"TTL / limit / delivery-limit"| X
    X --> D["orders.dead<br/>target queue"]
    D --> H["Investigate / fix / replay"]
```

RabbitMQ moves a message into the dead-letter flow in these common scenarios:

| Reason | Mechanism | `reason` value in `x-death` |
| --- | --- | --- |
| Consumer rejects without requeue | `basic.reject` or `basic.nack` with `requeue=false` | `rejected` |
| Message TTL expires | Per-message or per-queue TTL | `expired` |
| Message evicted by queue length limit | Depends on `max-length` and overflow mode | `maxlen` |
| Quorum queue exceeds failed delivery limit | `delivery-limit` | `delivery_limit` |

Note: **queue expiration via `expires` does not automatically dead-letter messages inside the queue**. `basicAck` signals successful processing and therefore never triggers dead-lettering.

A message can be lost along the **source queue → DLX → target queue** hop even when the producer successfully published to the source queue. That is why you must evaluate the reliability guarantee **of the dead-letter transfer step itself**, separate from initial publish guarantees and business processing guarantees.

## 2. The source queue type determines the guarantee

| Source queue / config | Dead-letter transfer guarantee | When DLX is wrong or target is unavailable | Primary trade-off |
| --- | --- | --- | --- |
| **Classic queue** with DLX | `at-most-once` | Message may already be deleted from source without reaching target | Lower overhead; cannot retain messages awaiting transfer confirmation |
| **Quorum queue** (default) | `at-most-once` | Still risks message loss during transfer | Replicates source data but **does not yet guarantee** the dead-letter hop |
| **Quorum queue** with `dead-letter-strategy=at-least-once` and prerequisites met | `at-least-once` **for the transfer step** to targets | Retains dead-lettered messages at source until target confirms; keeps retrying | Consumes more resources; can create storage pressure and duplicates |
| **Stream** as source | Does not support DLX in the same way as classic/quorum queues | Uses offset-based consumption and its own retention | Do not pick a stream as source for a DLX pattern |

**Distinguish source from target:** the `at-least-once` rule above depends on the **source quorum queue**. The target queue may be a classic queue, quorum queue, or stream, provided topology and ingestion capacity fit. Merely changing `orders.dead` to a quorum queue **does not upgrade** a classic source queue to `at-least-once`.

### 2.1. Why can `at-most-once` lose messages?

Under the default strategy, RabbitMQ republishes messages via the DLX **without waiting for internal publisher confirms** from target queues. The message is removed from the source after republishing, creating a failure window:

1. `orders.main` removes the message from the source queue.
2. The DLX does not exist, the routing key matches no binding, or a target queue loses connectivity/quorum or rejects the publish because it is full.
3. No storage confirmation arrives from the target; the message may exist in neither source nor target.

This still holds when **the source queue is a quorum queue** without `at-least-once` enabled. Raft replication protects data currently inside the quorum queue, yet by itself does not make the DLX publish step a confirmed transfer.

### 2.2. How does quorum queue `at-least-once` work?

With the `at-least-once` strategy, RabbitMQ attaches an **internal dead-letter consumer** to the source quorum queue. Dead-lettered messages stay retained at the source while this process publishes to the DLX. Only after receiving **publisher confirms from all routed target queues** does it acknowledge and remove the message from the source.

```mermaid
sequenceDiagram
    participant S as Source quorum queue
    participant W as Internal DL consumer
    participant X as Dead-letter exchange
    participant T as Target queue
    S->>W: Dead-lettered message
    W->>X: Republish
    X->>T: Route message
    alt Target queue confirms
        T-->>W: Publisher confirm
        W-->>S: Ack, remove from source
    else DLX/route/target unavailable
        W-->>S: Not acked, keep stored
        W->>X: Retry later
    end
```

**Benefit:** temporary outages at the DLX or target queue do not force the source to immediately drop the message. **Limitation:** if a message routes to two queues and one confirms while the other fails, RabbitMQ may retry republishing to both. The queue that already received it may see a **duplicate**. Thus `at-least-once` is not `exactly-once`.

This guarantee only covers **moving dead-lettered messages to target queues**. It does not replace publisher confirms when the producer initially sends `order.created`, nor does it guarantee the consumer of `orders.dead` executes business logic exactly once.

## 3. Mandatory policies and their effects

To enable `at-least-once` on a **source quorum queue**, all of the following are required:

1. The queue was declared with `x-queue-type=quorum`.
2. A policy sets `dead-letter-strategy` to `at-least-once`.
3. A policy sets `overflow` to `reject-publish`, **not** `drop-head`.
4. A policy specifies `dead-letter-exchange`, and both the DLX and bindings actually exist.
5. The `stream_queue` feature flag is enabled if your RabbitMQ version/cluster still requires manual activation.

You should also set `dead-letter-routing-key` for explicit routing and `max-length`/`max-length-bytes` to bound message accumulation. They protect resources, though they **do not automatically resolve** a target queue that stops accepting messages.

| Policy key | Role | Common mistakes |
| --- | --- | --- |
| `dead-letter-exchange` | Specifies the exchange receiving failed messages | Exchange does not exist or lacks publish permissions |
| `dead-letter-routing-key` | Overrides routing key when passing through DLX | Routing key does not match target bindings |
| `dead-letter-strategy` | `at-most-once` or `at-least-once` for a **quorum source** | Assuming quorum queues default to `at-least-once` |
| `overflow` | `drop-head` or `reject-publish` | `drop-head` causes `at-least-once` to **fall back to `at-most-once`**, even without a length cap set |
| `max-length` / `max-length-bytes` | Caps logical capacity at the source | Messages awaiting DLX transfer also count toward the limit; queue may reject new publishes |
| `delivery-limit` | Caps failed delivery count on a **quorum queue** | Without a DLX, messages exceeding the limit may be dropped |

**Distinguishing `overflow`:** `drop-head` evicts old messages when full, potentially producing dead letters with `reason=maxlen`; `reject-publish` blocks new publishes when full, preventing silent eviction of old source messages. Producer publish rejections must be handled by the app using publisher confirms, bounded retries, or backpressure; do not mistake `reject-publish` for a producer delivery guarantee.

**Policy precedence:** RabbitMQ gives hard-coded queue declaration arguments (`x-dead-letter-exchange`, `x-dead-letter-routing-key`, ...) higher precedence than policies targeting the same property. Therefore, keep mutable DLX settings in **broker policies** so operators can update them without redeploying apps. By contrast, **queue type** (`x-queue-type`) is fixed at declaration time and cannot change an existing classic queue to quorum via policy alone.

**Operational warning:** downgrading a quorum queue's strategy from `at-least-once` to `at-most-once`, or switching `overflow` from `reject-publish` to `drop-head`, can **delete dead letters awaiting confirmation**. Always assess pending message volume before changing these policies.

## 4. Spring AMQP example: quorum source queue and dead-letter queue

The example uses two direct exchanges: `orders.events` for business events and `orders.dlx` for failed messages. `orders.main` is the **source quorum queue**, and `orders.dead` also uses quorum for higher availability. The `dead-letter-strategy` is supplied via a RabbitMQ policy in the next step.

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersRabbitConfig {
    @Bean
    DirectExchange ordersEvents() {
        return new DirectExchange("orders.events", true, false);
    }

    @Bean
    DirectExchange ordersDlx() {
        return new DirectExchange("orders.dlx", true, false);
    }

    @Bean
    Queue ordersMain() {
        return QueueBuilder.durable("orders.main").quorum().build();
    }

    @Bean
    Queue ordersDead() {
        return QueueBuilder.durable("orders.dead").quorum().build();
    }

    @Bean
    Binding ordersMainBinding() {
        return BindingBuilder.bind(ordersMain())
                .to(ordersEvents()).with("orders.created");
    }

    @Bean
    Binding ordersDeadBinding() {
        return BindingBuilder.bind(ordersDead())
                .to(ordersDlx()).with("orders.dead");
    }
}
```

Assuming the app/Spring AMQP connects to the right vhost with topology declaration permissions, an operator applies the following policy on the broker (example Bash command with RabbitMQ admin privileges):

```bash
rabbitmqctl set_policy orders-main-reliable '^orders\.main$' \
  '{"dead-letter-exchange":"orders.dlx",
    "dead-letter-routing-key":"orders.dead",
    "dead-letter-strategy":"at-least-once",
    "overflow":"reject-publish",
    "delivery-limit":5,
    "max-length":100000}' \
  --priority 10 --apply-to quorum_queues
```

This policy applies to `orders.main` (quorum) and means:

- Messages rejected with `requeue=false` or exceeding `delivery-limit` go through `orders.dlx` with routing key `orders.dead`.
- RabbitMQ retains unconfirmed dead-lettered messages in the source queue and keeps retrying once the topology/target can accept them.
- In-flight dead letters still count against the queue limit; if enough accumulate, `orders.main` may reject new publishes.
- The 5-failure delivery cap prevents infinite loops **if** the consumer's rejection behavior increments the failure counter (see version note below).

In production, manage policies with broker IaC/automation and verify with `rabbitmqctl list_policies` or **Admin → Policies** in RabbitMQ Management. Ensure no stale `x-arguments` override the policy.

### 4.1. Producer: persistent messages and tracking send confirms

On the initial send path, `RabbitTemplate` should publish messages with `deliveryMode=PERSISTENT` and enable publisher confirms/returns in the connection factory config. Example:

```java
import java.util.UUID;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void send(String orderId) {
        rabbitTemplate.convertAndSend(
            "orders.events", "orders.created", "order:" + orderId,
            message -> {
                message.getMessageProperties()
                       .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                message.getMessageProperties()
                       .setMessageId(UUID.randomUUID().toString());
                return message;
            }
        );
    }
}
```

This illustrates payload and message properties; calling `convertAndSend` alone **does not prove the broker received it**. To avoid losing messages on the producer → source queue leg, handle actual publisher confirms/returns and use an outbox if consistency with database transactions is required.

**Often-overlooked detail:** a source quorum queue stores messages durably, yet when transferring via DLX, RabbitMQ **preserves the original delivery mode**. For messages in `orders.dead` to survive a broker restart, you need both a durable target queue and a persistent original message.

### 4.2. Consumer: timely ack, error classification, and no infinite requeue

The example below uses manual acknowledgement. `OrderService#processOnce` is a business service **implemented by your application** and must be idempotent by business key or event ID.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;

import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.stereotype.Component;

@Component
public class OrderConsumer {
    private final OrderService orderService;

    public OrderConsumer(OrderService orderService) {
        this.orderService = orderService;
    }

    @RabbitListener(queues = "orders.main", ackMode = "MANUAL")
    public void onMessage(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String payload = new String(
                message.getBody(), StandardCharsets.UTF_8);

        try {
            if (!payload.startsWith("order:")) {
                channel.basicReject(tag, false); // Bad data -> DLX
                return;
            }

            orderService.processOnce(payload);    // Idempotent
            channel.basicAck(tag, false);         // Ack only on success
        } catch (TransientDataAccessException ex) {
            channel.basicReject(tag, true);      // Retry via broker
        } catch (RuntimeException ex) {
            channel.basicReject(tag, false);     // Do not retry forever
        }
    }
}
```

Here `basicReject(tag, true)` is a simple example showing how to return a message to the queue. Real systems should **cap retries and add backoff** to avoid hot loops; you can use quorum queue native delayed retry when supported by your RabbitMQ version, or an explicitly designed retry mechanism. Permanent errors need `requeue=false` to enter the DLX instead of looping forever.

**RabbitMQ 4.3+ note:** `basic.nack(requeue=true)` no longer increments `delivery-count` as in earlier versions. If you rely on `delivery-limit` to move poison messages to a DLX, verify broker-version semantics and prefer `basic.reject(requeue=true)` for failed deliveries that should be counted. Do not confuse `x-delivery-count` (quorum queue failed deliveries) with `x-death` (queue **dead-letter** history).

In Spring AMQP AUTO ack mode, exceptions are handled by the listener container's requeue policy; by default it may requeue depending on configuration. You can throw `AmqpRejectAndDontRequeueException` or configure `defaultRequeueRejected=false` if errors should dead-letter. Never arbitrarily mix manual channel acks with AUTO ack mode.

## 5. Edge cases `at-least-once` still must handle

| Scenario | `at-most-once` | Quorum `at-least-once` | Action needed |
| --- | --- | --- | --- |
| DLX not yet created or wrong binding | Can lose messages | Message stays pending at source, keeps retrying | Check exchange, routing key, bindings, and permissions |
| Target queue loses quorum, cannot accept publishes | Can lose messages | Awaits confirmation; builds backlog at source | Restore target, monitor backlog/disk |
| Target queue full with `reject-publish` | Can lose messages | Source not acked; will retry | Increase consumer capacity / review target limits |
| DLX routes to **two** queues, only one confirms | Can miss one target | May republish, creating duplicates on the confirming target | Idempotency on every target |
| Source changes `overflow` to `drop-head` | Still `at-most-once` | **Disables `at-least-once`**, pending items may be deleted | Govern policy changes |
| Producer sends `transient` message, target restarts | Easily lost on restart | Transfer confirmation does not replace message persistence | Persistent messages + durable target |

**Why can the source queue fill up even after the consumer finished handling messages?** Rejected messages are "dead" to business logic, yet still count as **live messages for resource accounting** until the internal consumer receives confirmations from all targets. If a DLX outage persists, pending items grow and the source may hit `max-length`; with `reject-publish`, new publishers are refused. Proactively configure alerts and runbooks to fix topology or restore targets.

**Why avoid creating an unbounded DLX loop?** If a dead-letter queue is configured to route straight back to the source queue without a stop condition, a cycle forms. RabbitMQ detects and drops certain dead-letter cycles lacking consumer rejections; this does not replace bounded retries, backoff, and a final DLQ.

## 6. Verification and observability in test environments

Test each scenario separately in an integration environment; never intentionally break production topology:

1. **Happy path:** send `order:123`; `OrderService` processes and consumer acks. `orders.dead` stays flat.
2. **Permanent error:** send `payload-invalid`; listener calls `basicReject(..., false)`. Message appears in `orders.dead` with `x-death.reason=rejected`.
3. **Target queue unroutable:** temporarily remove `orders.dead`'s binding from `orders.dlx` and send a failing message. With quorum `at-least-once`, the unconfirmed dead letter remains pending at the source; recreate the binding and observe delivery resume.
4. **Target queue stops accepting:** make the target refuse publishes in an isolated setup. Verify the source does not discard messages awaiting confirms; observe backlog and potential duplicates after recovery.
5. **Verify policy state:** inspect active policies and confirm `dead-letter-strategy=at-least-once` and `overflow=reject-publish`. Never modify them while pending messages exist just to test in production.

Suggested inspection commands (depending on broker/vhost permissions):

```bash
rabbitmqctl list_policies
rabbitmqctl list_queues name type durable messages_ready messages_unacknowledged
rabbitmq-queues quorum_status orders.main
```

Signals to monitor via RabbitMQ Management, metrics exporters, and logs:

- **Source queue:** ready/unacked counts, publish/ack rates, disk usage, quorum/leader health, and indicators of dead letters awaiting transfer.
- **Target queue:** depth of `orders.dead`, ingress/egress rates, publish failures, replica/quorum state, and backlog of quarantined messages.
- **Routing path:** exchange/binding existence, accurate routing keys, broker logs when DLX forwarding fails.
- **Data quality:** `x-death` counts by queue and reason; attach event IDs/correlation IDs, measure latency from initial failure to DLQ arrival.
- **Retry operations:** alert on growing backlogs, unusual failure-delivery spikes, or recurring error classes; define SLAs for remediation and replay.

In `x-death`, RabbitMQ tracks history by `{queue, reason}` pair so it does not grow indefinitely on every dead-letter. Fields like `x-first-death-queue`, `x-first-death-reason`, and `x-last-death-reason` aid investigation. **Do not treat `x-death.count` as a universal retry counter**: requeues within the same queue do not necessarily count as dead-letter events.

When replaying from `orders.dead` back into business processing, verify the data is fixed, enforce approval/rate limits, and ensure **idempotency** keyed by a stable identifier. Never use delivery counts or queue position as a unique key.

## 7. Choosing based on reliability requirements

| Requirement | Direction |
| --- | --- |
| Dead-letter only for sampling; partial loss of failed data is acceptable | Classic queue or default quorum queue with DLX; document the `at-most-once` limitation |
| Orders, payments, or tasks requiring failed messages kept for reprocessing | **Source** quorum queue + `at-least-once` policy + `reject-publish` + valid DLX/bindings |
| Long-term retention, multiple analytics consumers, or offset replay | Consider a stream at the **target** with suitable retention; streams do not act as DLX source queues via the same mechanism |
| Zero message loss across every hop and duplicate prevention | Add publisher confirms/returns, persistent messages, durable queues, outbox, idempotent consumers, and monitoring |

A reliable design explicitly specifies **guarantees at every hop**:

```text
Producer --(confirm/return + outbox if needed)--> Source queue
Consumer --(intentional manual ack/reject)------> Business logic
Source queue --(at-least-once DLX if quorum)----> Dead-letter queue
DLQ consumer --(idempotency + replay controls)--> Final outcome
```

No single configuration flag turns the entire pipeline into `exactly-once`. The key is **choosing the right source queue, configuring the right policies, recognizing pending states, and embracing safe duplicate handling**.

## 8. Self-check questions

1. If `orders.main` is a classic queue while `orders.dead` is a quorum queue, is dead-lettering guaranteed `at-least-once`? Why or why not?
2. You set `dead-letter-strategy=at-least-once` on a quorum source queue, but keep `overflow=drop-head`. What is the risk if the DLX fails?
3. Why can the same message appear twice in `orders.dead` even though RabbitMQ did not lose it during transfer?
4. When `orders.main` fills up with dead letters awaiting confirmation, why might scaling up business consumers fail to resolve the problem?
5. In RabbitMQ 4.3+, what must you watch out for if retries use `basic.nack(requeue=true)` and rely on `delivery-limit`?

## References

- RabbitMQ — [Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter reasons, routing, policies, `x-death`, and internal publish risks.
- RabbitMQ — [Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): `at-least-once`, `overflow`, limits, resources, and version-specific delivery limits.
- RabbitMQ — [Streams](https://www.rabbitmq.com/docs/streams): differences between streams and standard queues.
- RabbitMQ — [Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): distinguishing producer and consumer confirmations.
- Spring AMQP — [Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): `@RabbitListener` and ack modes.
