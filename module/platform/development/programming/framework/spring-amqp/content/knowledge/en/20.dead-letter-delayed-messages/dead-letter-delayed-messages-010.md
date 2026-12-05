# Delayed-message exchange plugin when supported and installed

## 1. Why use a delayed-message exchange?

In systems using **Spring AMQP and RabbitMQ**, certain messages must be processed **after a waiting period** rather than immediately upon emission: sending a payment reminder after 15 minutes, dispatching a notification after a few seconds so another system can synchronize, or rechecking order status after a delay.

Standard RabbitMQ routes messages from an exchange to queues via bindings immediately upon publish. The **RabbitMQ Delayed Message Exchange plugin** adds an **x-delayed-message** exchange type: the producer sends a message with an **x-delay** header (in milliseconds); the exchange holds the message for that duration, then routes it to queues using its routing key and existing bindings.

This plugin is an **optional broker feature**. Spring AMQP code using a delayed exchange only works when your RabbitMQ version matches the plugin and the plugin is installed and enabled on the required nodes. Architectural decisions must therefore include a **fallback plan when the plugin is unsupported**.

After this lesson, you will be able to:

- Explain the difference between delaying with a delayed exchange and delaying with TTL + dead-letter exchange (DLX).
- Check plugin deployment prerequisites, declare exchanges/queues/bindings with Spring AMQP, and set delays when sending via `RabbitTemplate`.
- Distinguish between broker receipt, delay expiration, routing, and actual consumer processing.
- Design suitable retries, dead-lettering, observability, and fallback strategies.

## 2. How it works

~~~text
Spring Boot / RabbitTemplate
         |
         | publish: exchange = orders.reminder.delayed
         | routing key = reminder
         | headers["x-delay"] = 15 * 60 * 1000
         v
RabbitMQ exchange: type = x-delayed-message
         |  holds message for x-delay duration
         |  (not yet in target queue)
         v
Wait ends -> routes per x-delayed-type and bindings
         |
         v
Queue: orders.reminder.q
         |
         v
@RabbitListener -> check order status -> process -> ACK
~~~

A delayed exchange needs two distinct pieces of information:

| Component | Meaning |
| --- | --- |
| Exchange type = **x-delayed-message** | Enables the plugin's delay capability. |
| Exchange argument **x-delayed-type = direct** | Once the delay elapses, routes like a direct exchange. Any other supported exchange type, such as `topic`, may be used. |
| Message header **x-delay = 900000** | Delays ~900,000 ms (15 minutes) from when the broker receives and handles the message. |
| Routing key **reminder** | Identifies the target queue via bindings at the moment the message is routed. |

Example: the app schedules a payment reminder at **10:00** with `x-delay = 900000`. Around **10:15**, the plugin forwards the message through routing, and only then can the consumer pull it from the queue. **10:15 is not a guarantee that the consumer starts right on time**: the broker, queue, load, consumer scheduling, and network can all push the actual time later.

**Do not confuse a delayed exchange with a DLX.** A delayed exchange delays **initial** routing. A dead-letter exchange receives messages that were rejected, exceeded TTL, hit queue length limits, or triggered other dead-letter conditions. A system can use both: a delayed exchange for scheduled work, and a DLX to isolate failed messages.

## 3. Prerequisites and installing the plugin

### 3.1. Checks before choosing this strategy

Plugin availability must be verified in your **actual RabbitMQ environments** (dev, staging, and production):

1. Check the **RabbitMQ version** and download the **exact compatible plugin release** per RabbitMQ/plugin release notes. Never assume every RabbitMQ image includes the plugin.
2. Place the **.ez** plugin file into RabbitMQ's plugins directory if not already bundled. For containers, bake it into the image or mount it reliably so restarts do not lose the plugin.
3. Enable the plugin on the relevant nodes. In a cluster, verify configuration on every node that may serve this exchange and test node failover.
4. Verify the plugin is enabled, test declaring an `x-delayed-message` exchange, and measure actual delay behavior before turning the feature on in applications.

Commands run **on the RabbitMQ host/container** after installing the compatible plugin file:

~~~bash
rabbitmq-plugins enable rabbitmq_delayed_message_exchange
rabbitmq-plugins list -e

# After the application declares the exchange, inspect type and arguments:
rabbitmqctl list_exchanges name type arguments
~~~

The plugin name is **rabbitmq_delayed_message_exchange**; the exchange type it provides is **x-delayed-message**. These two names are not interchangeable.

If RabbitMQ reports an unrecognized exchange type **x-delayed-message**, check the plugin, version, and nodes. If an exchange with the same name already exists with a **different type**, RabbitMQ will also refuse redeclaration with the new type: plan a rename or topology/producer/consumer migration rather than mutating old config ad hoc.

### 3.2. Minimal application-side setup

The example below uses Spring Boot with **spring-boot-starter-amqp** and a RabbitMQ broker with the plugin enabled. Connection details (host, port, username, password, TLS, etc.) are configured in application settings like any other Spring AMQP service.

~~~xml
<!-- Maven: place inside <dependencies> -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

Note: adding the starter only provides the Spring AMQP library; **it does not install the RabbitMQ plugin** onto the broker.

## 4. Declaring a delayed exchange with Spring AMQP

Spring AMQP supports marking an exchange as **delayed**. When **RabbitAdmin** declares it, it uses broker type **x-delayed-message** along with the corresponding **x-delayed-type** argument. The example below uses **direct** routing behavior:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.ExchangeBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ReminderAmqpConfig {
    public static final String EXCHANGE = "orders.reminder.delayed";
    public static final String QUEUE = "orders.reminder.q";
    public static final String ROUTING_KEY = "reminder";

    @Bean
    DirectExchange reminderDelayedExchange() {
        return ExchangeBuilder.directExchange(EXCHANGE)
                .durable(true)
                .delayed()
                .build();
    }

    @Bean
    Queue reminderQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding reminderBinding(Queue reminderQueue,
                            DirectExchange reminderDelayedExchange) {
        return BindingBuilder.bind(reminderQueue)
                .to(reminderDelayedExchange)
                .with(ROUTING_KEY);
    }
}
~~~

On the Java side, the bean has type **DirectExchange** because the app wants routing-key-based delivery. On the broker, when declared with Spring AMQP's delayed flag, the exchange has **type x-delayed-message** and argument **x-delayed-type = direct**. The queue and binding are declared normally.

Manual declaration via the RabbitMQ API can likewise specify exchange type **x-delayed-message** and argument **x-delayed-type**. In Spring AMQP, using **ExchangeBuilder...delayed()** preserves familiar exchange types and binding syntax.

**Startup note:** if the plugin is not enabled, auto-declaring the exchange can fail. Never silently ignore that error and assume messages are being delayed; either switch to a designed fallback topology or fail fast with a clear configuration error.

## 5. Sending delayed messages with RabbitTemplate

**MessagePostProcessor** lets you attach a custom delay to each message. In Spring AMQP, call **MessageProperties.setDelay(int)** to set `x-delay`. The sample below uses a String payload to focus on the delay mechanism; if switching to JSON DTOs, configure a matching message converter and data contract.

~~~java
import java.time.Duration;

import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ReminderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public ReminderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void schedulePaymentReminder(String orderId, Duration delay) {
        long delayMillis = delay.toMillis();
        if (delayMillis < 0 || delayMillis > Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Unsupported delay: " + delay);
        }

        rabbitTemplate.convertAndSend(
                ReminderAmqpConfig.EXCHANGE,
                ReminderAmqpConfig.ROUTING_KEY,
                orderId,
                message -> {
                    message.getMessageProperties()
                            .setDelay((int) delayMillis);
                    message.getMessageProperties()
                            .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    return message;
                }
        );
    }
}
~~~

Calling from business logic:

~~~java
reminderPublisher.schedulePaymentReminder(
        "ORDER-123",
        Duration.ofMinutes(15)
);
~~~

Two messages sent with the same routing key but delays of 5 seconds and 15 minutes will enter the queue at different times; you do not need a separate queue per delay duration.

In the snippet above, the **int** parameter of `setDelay` caps values passed through this method (up to roughly 24.8 days). Plugin/broker limits and storage guarantees also depend on the deployment version; avoid using a delayed exchange as a long-term scheduler, especially when strict execution times or schedule cancellation are required.

Exchange/queue durability and persistent delivery mode help reliability, yet **they do not replace testing how the plugin itself recovers pending delayed messages** across node restarts, failovers, or upgrades.

## 6. Receiving messages and safe business handling

The consumer only receives a message **after it has been routed into the queue**:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PaymentReminderListener {
    private final OrderService orderService;

    public PaymentReminderListener(OrderService orderService) {
        this.orderService = orderService;
    }

    @RabbitListener(queues = ReminderAmqpConfig.QUEUE)
    public void onReminder(String orderId) {
        // Business example: only remind if the order is still unpaid.
        // OrderService is an application-provided business component.
        if (orderService.isUnpaid(orderId)) {
            orderService.sendReminderOnce(orderId);
        }
    }
}
~~~

Here **OrderService** is an illustrative business interface/service, not a built-in Spring class. **sendReminderOnce** must ensure idempotency, for example by recording sent markers keyed by order ID and reminder type. If the order was paid during the 15-minute wait, the listener checks the latest state and skips the message.

Key design points:

- **ACK does not mean publish succeeded:** publisher confirms only cover broker receipt/handling of the publish per confirm config; consumer ACK confirms processing on the consumer side. No single signal covers the whole lifecycle.
- **Idempotency:** RabbitMQ and retries can cause redelivery. Never send duplicate emails, charge twice, or issue duplicate invoices just because a message is redelivered.
- **Bounded retry and DLQ:** handle transient errors with appropriate retry/backoff; once thresholds are exceeded, send messages to a dead-letter queue for inspection. Avoid infinite requeues that spin CPU.
- **No generic per-message cancellation inside the plugin:** when a scheduled task needs cancellation, check business state or a schedule table to skip execution when the consumer receives the message.

If the consumer throws an exception, actual ACK/NACK/requeue behavior depends on the listener container and retry configuration. Do not assume every exception automatically enters a DLQ: dead-lettering requires declaring a DLX and configuring appropriate rejection/retry policies.

## 7. Verifying behavior and observing the system

A quick verification test in an environment with the plugin installed:

1. Start the application and verify RabbitMQ has exchange **orders.reminder.delayed**, queue **orders.reminder.q**, and the binding for routing key **reminder**.
2. Send message A with delay = **10,000 ms** and log the publish timestamp, e.g., **10:00:00**.
3. Check the target queue right after publishing: message A typically **does not appear in the queue yet** because it is held inside the exchange/plugin.
4. Watch the listener: the message becomes ready only after about **10 seconds**; log the receive timestamp and drift against the expected due time.
5. Test varying delays (1s and 10s), multiple messages, paused consumers, publishing with a missing binding, and then test retry/DLQ and restart/failover per operational policy.

Some versions/paths of the plugin negate the **x-delay** header when delivering the message, indicating the delay was applied. Spring AMQP may also expose received delay metadata via **receivedDelay** depending on version. **Do not rely on this header as an exact clock**; explicitly record business fields such as **eventId**, **scheduledAt**, and **notBefore** if you need to measure actual latency.

Monitor at least: producer publish successes/failures; exchange declaration errors; latency between **notBefore** and consumer start; redelivery/retry counts; DLQ depth; node/plugin health; and recovery after failure. **Target queue depth does not reflect messages currently waiting inside the delayed exchange**.

Additional note: bindings are evaluated when the plugin routes the message after the wait expires. Changing or deleting a binding/queue while messages are waiting can change routing outcomes unexpectedly. Test missing-route scenarios; do not rely solely on initial publisher returns to catch every unroutable case after delay.

## 8. When you cannot install the plugin: TTL combined with DLX

If your organization prohibits plugins, your RabbitMQ version is incompatible, or policy mandates built-in broker features only, use **TTL + dead-letter exchange**:

~~~text
Producer -> waiting queue "orders.wait.10s" (TTL = 10,000 ms)
             |
             | message TTL expires, dead-lettered
             v
         direct exchange "orders.work"
             |
             | routing key = reminder
             v
         queue "orders.reminder.q" -> @RabbitListener
~~~

Example declaring a waiting queue with a fixed 10-second TTL:

~~~java
@Bean
Queue waitingQueue() {
    return QueueBuilder.durable("orders.wait.10s")
            .ttl(10_000)
            .deadLetterExchange("orders.work")
            .deadLetterRoutingKey("reminder")
            .build();
}
~~~

For this example to run, you must also declare **orders.work** (direct exchange), receiving queue **orders.reminder.q**, and binding **reminder**; the producer publishes to the waiting queue (via the default exchange with the queue name as routing key, or via a dedicated exchange). **Do not attach a consumer directly to the waiting queue**, or it will consume messages before the TTL elapses.

| Criterion | Delayed-message exchange plugin | TTL + DLX |
| --- | --- | --- |
| Deployment requirement | Requires compatible plugin installed and enabled. | Uses standard built-in RabbitMQ features. |
| Per-message delay | Set via `x-delay` at publish; can vary on the same exchange. | Uses queue or per-message TTL; mixed TTLs in one queue can cause head-of-line blocking. |
| Arrival at work queue | After plugin wait completes and routes. | After message TTL expires and dead-letters/routes. |
| Operational considerations | Plugin compatibility, pending message recovery, plugin observability. | Wait queue/DLX topology, TTL, ordering, and head-of-line blocking. |
| Timing precision | Best-effort; not a strict precision scheduler. | Best-effort; can drift due to TTL, queue order, and broker load. |

With varying TTLs in **the same queue**, expired messages behind an unexpired head item get stuck (**head-of-line blocking**). Use fixed-delay bucket queues or a dedicated scheduler/task table for complex schedules. For multi-day/multi-month schedules, cancellations, rescheduling, auditing, or strict execution SLAs, consider a **dedicated persistent scheduler** or database-backed job scheduling.

## 9. Common errors and troubleshooting

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| App fails to create delayed exchange | Plugin not installed/enabled, incompatible, or missing on a node. | Check `rabbitmq-plugins`, plugin/broker versions, and exchange declaration logs. |
| `PRECONDITION_FAILED` on declaration | Exchange with same name already exists with different type/arguments. | Inspect existing topology; plan rename/migration instead of overwriting declaration. |
| Message reaches queue immediately | Missing `x-delay`, wrong exchange, or exchange declared non-delayed. | Check `MessagePostProcessor`, exchange name, actual exchange type, and routing key. |
| Delay elapsed but message never arrived | Wrong binding, queue/consumer not ready, plugin issue, or unroutable message. | Check exchange, binding, queue, consumer, broker logs, and test routing path. |
| Message processed multiple times | Retry, redelivery, or consumer crashed before ACK. | Add idempotency, bounded retries, and dead-lettering. |
| Queue depth shows 0 right after publish | Message is still inside the plugin's delay store, not routed to queue yet. | Log publish/`notBefore` timestamps; do not use queue depth alone to count pending delays. |

## 10. Practice exercise

**Context:** When an unpaid order is created, the system wants to send a reminder after 30 seconds. If paid during the wait, skip the reminder. If sending the reminder hits a transient error, retry within limits; if it still fails, route to a DLQ.

**Tasks:**

1. On a broker with the plugin installed, declare a delayed direct exchange, receiving queue, and binding.
2. Publish order IDs with a 30,000 ms delay via `RabbitTemplate`; log **orderId**, **publishedAt**, and **notBefore**.
3. In the listener, look up the latest order state; send a reminder only for unpaid orders; ensure at-most-once reminder per business key.
4. Simulate handler failures and verify the configured retry + DLQ flow without infinite requeues.
5. Repeat on an environment **without the plugin** using a separate TTL + DLX topology, then compare arrival timings and operational complexity.

**Self-check question:** If message A has `x-delay` of 30 seconds and its binding is deleted at second 20, does having received a publisher confirm prove A will reach the queue? **No.** Publisher confirm does not prove the consumer received or processed it; routing runs when the delay expires, at which point the topology has already changed.

## 11. Key takeaways

A **delayed-message exchange** fits when RabbitMQ operations support the plugin and the app needs flexible per-message delays. In Spring AMQP, declare the exchange with **ExchangeBuilder...delayed()**, send via **RabbitTemplate** with **setDelay(...)**, consume with **@RabbitListener**, and validate outcomes against business timestamps. For reliable usage, verify broker/plugin versions, test broker failures, enforce idempotency, configure retries/DLQ, and keep a fallback like **TTL + DLX** when the plugin is unavailable.
