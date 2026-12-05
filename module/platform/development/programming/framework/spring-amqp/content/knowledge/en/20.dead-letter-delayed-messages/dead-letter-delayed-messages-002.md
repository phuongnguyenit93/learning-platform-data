# Dead-letter reasons: reject, expiration, queue limits, and delivery limit

In **Spring AMQP**, a message is sent by **RabbitTemplate** through an exchange and binding into a queue, then consumed by **@RabbitListener**. However, not every message is processed successfully. Some messages are rejected by the consumer; some wait too long and exceed their TTL; some queues fill up; and some messages are repeatedly redelivered on a **quorum queue** until they exceed the failure delivery limit. RabbitMQ calls moving these messages to a **dead-letter exchange (DLX)** *dead-lettering*.

This lesson belongs to the **Dead-letter and delayed messages** chapter of the **SPRING_AMQP** module. The goal is to distinguish the **four exact reasons** that lead to dead-lettering, learn how to configure RabbitMQ and Spring AMQP topology, read reason metadata, prevent message loss, and choose appropriate retry/dead-letter policies.

**Four reasons to remember:** **rejected**, **expired**, **maxlen**, and **delivery_limit**. These are the values of the **reason** field in AMQP 0-9-1 **x-death** metadata; keep the exact reason names when reading logs rather than renaming them to business terms.

After this lesson, you will be able to:

1. Explain how **DLX differs from DLQ** and describe the message flow between queues.
2. Intentionally trigger each reason—**rejected**, **expired**, **maxlen**, and **delivery_limit**—in a lab environment.
3. Distinguish **basic.reject/basic.nack** and **requeue=true/false**, along with how the Spring listener container affects the outcome.
4. Understand **message TTL**, **queue expiry**, **max-length/overflow**, **quorum queue delivery-limit**, and differences across RabbitMQ versions.
5. Read **x-death** and inspect it using RabbitMQ Management/CLI; design retry, idempotency, data protection, and DLQ monitoring.

## 1. What is dead-lettering, and what needs to be configured?

A **dead-letter exchange (DLX)** is simply a normal RabbitMQ exchange chosen as the destination for the broker to **republish** a message leaving a queue due to a dead-letter reason. A **dead-letter queue (DLQ)** is a queue bound to the DLX to hold messages for inspection, retry, reconciliation, or manual handling.

~~~mermaid
flowchart LR
    P["RabbitTemplate<br/>Publisher"] --> E{"Business exchange"}
    E -->|"Valid binding"| Q[("Main queue")]
    Q -->|"Reject / TTL / max length<br/>/ quorum delivery limit"| D{"Dead-letter exchange<br/>DLX"}
    D -->|"Dead-letter routing key"| DLQ[("Dead-letter queue<br/>DLQ")]
    Q -->|"Normal delivery"| C["@RabbitListener"]
    C -->|"ACK success"| END["Message completed"]
~~~

In this topology, a DLQ is not a "secret area that appears automatically." You need all the pieces:

1. **Source queue** configured to point to the DLX using **x-dead-letter-exchange** or a **dead-letter-exchange** policy.
2. **DLX** existing in the **same virtual host** as the source queue.
3. **Binding** from the DLX to the target queue matching the routing key used during dead-lettering.
4. Appropriate permissions for publisher/consumer and RabbitMQ users; misconfiguration can prevent messages from reaching the DLQ.
5. An application workflow for **observing, classifying, and processing messages in the DLQ**; landing in a DLQ does not mean the business error is resolved.

**Dead-letter ≠ requeue.** Requeue returns the message to the queue to be delivered again. Dead-lettering removes the message from the source queue for the broker to publish to the DLX; the DLX then routes according to bindings to another queue, if any.

### DLX and DLQ do not automatically guarantee exactly-once

In many configurations, dead-letter republishing **does not inherently provide end-to-end safety guarantees**. If the DLX is missing, no binding matches, the target queue refuses the message, or a node fails, the message may not reach the DLQ as expected. Quorum queues offer an **at-least-once dead-lettering** option, but the proper conditions must be enabled; by default, do not treat every DLX as a durable handoff.

## 2. Summary table of the four main reasons

| Reason in x-death | Triggering event | Mechanism/configuration | Applies to |
| --- | --- | --- | --- |
| **rejected** | Consumer sends **basic.reject** or **basic.nack** with **requeue=false** | Manual ACK, container error handler, or reject policy | Classic and quorum queues |
| **expired** | Message stays in queue past **message TTL** | **x-message-ttl**, **message-ttl** policy, or **expiration** property | Queues supporting message TTL |
| **maxlen** | Queue drops message due to exceeding **max length / max length bytes** per overflow strategy | **x-max-length**, **x-max-length-bytes**, corresponding policies, and **overflow** | Classic and quorum with overflow differences |
| **delivery_limit** | Message on a **quorum queue** exceeds the counted failed delivery limit | **delivery-limit** policy or **x-delivery-limit** | **Quorum queues only** |

**All four cases above occur after the message is already present in a source queue.** A message sent by a publisher with a wrong routing key that is never routed to a queue by the exchange is **not** a queue dead-letter; to detect unroutable publisher messages, use **mandatory/publisher returns** and publisher confirms with proper semantics.

### Events that are NOT dead-letter reasons

| Event | Automatically produces x-death? | Explanation |
| --- | --- | --- |
| Consumer **basic.ack** | **No** | The message was acknowledged as processed |
| Consumer **basic.nack(requeue=true)** | **Not immediately** | The message returns to the queue; may lead to **delivery_limit** under certain conditions |
| Publisher sends to exchange with no binding | **No** | Message never entered a source queue; depends on mandatory/returns |
| Entire queue expires due to **x-expires** | **No** | Queue is deleted when eligible; **messages in the queue are not dead-lettered** |
| Queue is **deleted/purged** | **No** | Delete/purge is not a dead-lettering flow |
| Consumer is inactive | **Not automatically** | Messages may remain Ready until hitting TTL/maxlen or another mechanism |
| Message stays Unacked too long | **Not by default just from wait time** | Broker may close channel on ACK timeout, causing redelivery; on quorum queues, may affect failure counters |

## 3. Reason 1 — rejected: consumer actively refuses

A consumer holding a delivery can:

- **ACK** when finished processing: broker removes the delivery from the queue, no dead-lettering.
- **basic.reject(tag, false)**: reject **without requeue** → message is dead-lettered with reason **rejected** if a DLX is configured.
- **basic.nack(tag, false, false)**: reject without requeue → can also dead-letter with reason **rejected**.
- **basic.reject(tag, true)** or **basic.nack(tag, false, true)**: return message for possible redelivery; **no x-death rejected at that moment**.

In the commands above, **tag** is the **deliveryTag on the receiving channel**, not an eventId. The last parameter is **requeue**; for **basic.nack**, the second boolean parameter is **multiple**.

~~~mermaid
flowchart TD
    Q[("Queue")] --> C{"Consumer processes"}
    C -->|"Success"| A["basic.ack"]
    C -->|"Retryable error"| R["requeue=true"]
    C -->|"Unrecoverable error"| N["basic.reject(tag,false)<br/>or basic.nack(tag,false,false)"]
    R --> Q
    N --> D{"DLX"} --> X[("DLQ<br/>x-death reason=rejected")]
~~~

### 3.1. In Spring AMQP, throwing an exception does not always go to the DLQ

A **@RabbitListener** using a container in **AUTO** mode is normally ACKed by the container when the handler succeeds. When the handler throws an exception:

- Setting **defaultRequeueRejected=true** (usually the default) causes ordinary exceptions to be rejected/nacked **with requeue**.
- **AmqpRejectAndDontRequeueException** causes the message to be rejected **without requeue**, regardless of the default.
- **defaultRequeueRejected=false** can cause ordinary errors not to requeue; a DLX is needed to dead-letter.
- Conversion/validation errors before the handler runs may be classified as fatal by the **ErrorHandler** per its own policy; do not assume every error shares identical requeue behavior.

Example when a payload has a permanent issue:

~~~java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InvalidOrderRejectListener {

    @RabbitListener(queues = "lab.dead.reject")
    public void onOrder(String payload) {
        if (!payload.startsWith("order.created:")) {
            throw new AmqpRejectAndDontRequeueException(
                    "Unsupported order event payload");
        }

        // Only finish once the business work is truly complete.
        System.out.println("Processed: " + payload);
    }
}
~~~

This is an **AUTO acknowledge** example. For an invalid payload, the exception instructs the container not to requeue, so if the queue has a valid DLX, it will be dead-lettered with reason **rejected**. Do not call **Channel.basicReject** manually inside an AUTO listener; doing both can cause duplicate ACK/NACKs.

### 3.2. Manual ACK/NACK for the same goal

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class ManualRejectListener {

    @RabbitListener(
            queues = "lab.dead.reject",
            ackMode = "MANUAL")
    public void onMessage(
            String payload,
            Channel channel,
            @Header(AmqpHeaders.DELIVERY_TAG) long deliveryTag)
            throws IOException {

        if (!payload.startsWith("order.created:")) {
            channel.basicReject(deliveryTag, false);
            return;
        }

        // Assume the business transaction committed successfully.
        channel.basicAck(deliveryTag, false);
    }
}
~~~

The two listeners in sections 3.1 and 3.2 are **alternatives** for the same queue. Do not enable both during a lab, because RabbitMQ distributes deliveries across competing consumers and makes the test unpredictable.

**Warning:** **requeue=true is not a delayed retry**. The broker may redeliver very quickly, creating a *hot loop*. Use bounded retry with backoff for transient errors; use dead-lettering or proper quarantine for permanent data errors.

## 4. Reason 2 — expired: message time-to-live expires

**Message TTL (time to live)** limits how long a message can stay in a queue. If a message **has not been successfully delivered** when its time in the queue exceeds the applicable TTL, the broker can discard it and route it to the DLX with reason **expired**.

### 4.1. Two ways to set message TTL

| Location | Configuration name | Meaning |
| --- | --- | --- |
| On the **queue** | Policy **message-ttl** or argument **x-message-ttl** | Lifetime of messages in that queue, in **milliseconds** |
| On the **publisher's message** | AMQP **expiration** property | Per-message TTL; represented as a **millisecond numeric string** per AMQP 0-9-1 |

Spring AMQP example setting default message TTL on a queue:

~~~java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;

Queue queue = QueueBuilder.durable("lab.dead.ttl")
        .ttl(2000)
        .deadLetterExchange("lab.dead.dlx")
        .deadLetterRoutingKey("dead.any")
        .build();
~~~

A message in **lab.dead.ttl** older than roughly **2,000 ms** can be dead-lettered if it is still waiting in the queue and the target DLX topology works. **TTL is not an exact wall-clock scheduler**: the broker may reclaim expired messages when they reach the head of the queue or during specific processing events.

Example setting per-publish TTL:

~~~java
rabbitTemplate.convertAndSend(
        "lab.dead.work",
        "case.ttl",
        "expires-after-1500-ms",
        message -> {
            message.getMessageProperties().setExpiration("1500");
            return message;
        }
);
~~~

If **both queue TTL and message TTL** apply, the stricter limit takes effect for the message. In the lab, avoid setting both simultaneously until you understand the interaction so causes remain easy to observe.

### 4.2. Why don't messages dead-letter to the exact millisecond?

In a **classic queue**, expired messages are generally dead-lettered when they reach the **head of the queue**, or when a policy change affects the queue. Therefore, a short-TTL message sitting behind a long-TTL message can expire without being physically removed immediately and may still appear in queue metrics. Quorum queues also process expired messages when reaching the head of the queue via their own mechanism.

~~~text
At t=0:
  Queue: [M1 TTL=60s] [M2 TTL=2s]

At t=3s:
  M2 has exceeded its TTL but may not be dead-lettered yet
  because M1 is at the head of the queue.

When M2 reaches the head of the queue:
  the broker does not deliver M2 to a consumer;
  instead it expires/forwards M2 to the DLX if eligible.
~~~

Do not use TTL as a millisecond-precision job scheduler. For delayed retry, accept the timing variance and queue characteristics; systems needing exact schedules should evaluate a scheduler or dedicated delayed delivery mechanism.

### 4.3. TTL applies per queue, not as a "global event age"

If the same event is fanned out to **queue A** (2-second TTL) and **queue B** (no TTL), the copy in A can become **expired** while the copy in B is still processed normally. `x-death` records the **source queue that dead-lettered**, which does not mean the event expired across all queues.

### 4.4. Queue TTL x-expires is a different case

| Setting | What expires | Dead-letters messages on expiry? |
| --- | --- | --- |
| **x-message-ttl**, **message-ttl** | **Messages** in the queue | **Yes (possible)**, reason **expired** if DLX is valid |
| AMQP **expiration** | A **specific message** | **Yes (possible)**, reason **expired** |
| **x-expires**, **expires** policy | **The queue itself** after an idle period | **No**; when the queue is deleted, messages inside are not dead-lettered solely due to queue expiration |

This is a common misconception: **QueueBuilder.expires(...)** is not equivalent to **QueueBuilder.ttl(...)**. If you intend to use a waiting queue to forward messages after a delay, configure **message TTL**, not **queue expiration**.

### 4.5. Dead-lettering and the expiration property

RabbitMQ may record **original-expiration** inside **x-death** to preserve the message's original TTL info, while stripping the **expiration** property when republishing via the DLX so the message does not immediately expire again in the target queue due to its old TTL. Therefore, when investigating, inspect **x-death** rather than only looking at the remaining expiration on the message in the DLQ.

## 5. Reason 3 — maxlen: queue exceeds length limit

RabbitMQ lets you cap the number of messages in a queue using **max-length**, or total body bytes using **max-length-bytes**. When the limit is reached and a new message arrives, the **overflow strategy** determines which message is dropped or rejected.

### 5.1. Limits on a queue or policy

| Setting | Purpose | Notes |
| --- | --- | --- |
| **x-max-length** / **max-length** policy | Maximum messages per queue rules | Classic queues count Ready messages; quorum queues include other states beyond Ready |
| **x-max-length-bytes** / **max-length-bytes** policy | Limit total bytes of message bodies | Excludes some overhead/properties |
| **x-overflow** / **overflow** policy | How broker handles being full | **drop-head**, **reject-publish**, or **reject-publish-dlx** depending on queue type |

Example of a **classic queue** limited to two messages, letting the broker drop the head message when a third arrives:

~~~java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;

Queue limited = QueueBuilder.durable("lab.dead.maxlen")
        .withArgument("x-max-length", 2)
        .withArgument("x-overflow", "drop-head")
        .deadLetterExchange("lab.dead.dlx")
        .deadLetterRoutingKey("dead.any")
        .build();
~~~

If no consumer is reading and the queue starts empty:

~~~text
Publish M1 -> queue: [M1]
Publish M2 -> queue: [M1, M2]
Publish M3 -> queue: [M2, M3]

M1 is dropped from the head of the queue.
M1 is republished to the DLX (if properly configured).
x-death reason = maxlen
~~~

**Keep the distinction clear:** in this scenario, **M1** is dead-lettered because the queue was full, **not M3**. This directly impacts how you trace eventIds in the DLQ.

### 5.2. Overflow strategy changes the outcome

| Overflow | Which message is affected? | Publisher confirm / DLX |
| --- | --- | --- |
| **drop-head** (usually default) | **Oldest message at queue head** is evicted when needed | Old message can dead-letter with reason **maxlen** if DLX is valid |
| **reject-publish** | **New message** is rejected by the full queue | With publisher confirms enabled, broker can return **basic.nack** for the rejected publish; does not dead-letter the new message |
| **reject-publish-dlx** | New message is rejected and routed through the DLX | Support depends on queue type/version; **not supported on modern quorum queues** |

**Queue-type warning:** per current RabbitMQ documentation, quorum queues support queue length limits but **do not support overflow reject-publish-dlx**. If you need safe quorum dead-lettering, configure an appropriate overflow policy (typically **reject-publish** for at-least-once dead-lettering).

### 5.3. Do not confuse queue length limit with unacknowledged count

In a **classic queue**, only **Ready** messages count toward the length limit; **Unacked** messages are not counted. Quorum queues also count additional message states related to delayed retry or at-least-once dead-lettering; **Unacked** messages are likewise not counted the same as Ready.

Thus, a queue can have **2 Ready, 20 Unacked** even with max-length=2. Do not use max-length as a substitute for setting **prefetch**, consumer concurrency, or protecting application resources.

### 5.4. Max length is not a retry count

The **maxlen** reason means the queue exceeded its **capacity limit**, not how many times a message failed processing. A message may never have been seen by a consumer and still be dead-lettered due to maxlen.

If a backlog frequently hits maxlen, investigate publish rates, consumer throughput, prefetch, CPU, DB/API bottlenecks, and retention policies. A DLQ only **moves the evicted backlog**; it does not fix the bottleneck.

## 6. Reason 4 — delivery_limit: quorum queue exceeds failure delivery threshold

**Quorum queues** use a counter to detect messages that fail processing and are redelivered too many times (poison messages). When the counted failure deliveries exceed the **delivery limit**, the broker can **drop the message** or **dead-letter** it with reason **delivery_limit** if a DLX is configured.

**Only quorum queues have this reason.** Classic queues do not have this built-in delivery-limit mechanism and do not produce `x-death` reason `delivery_limit` merely because a message is rejected/requeued multiple times.

### 6.1. Configuring the limit

In RabbitMQ **4.0 and later**, quorum queues have a **default delivery limit of 20**. It can be adjusted via the **delivery-limit** policy or the **x-delivery-limit** queue argument. Spring AMQP example:

~~~java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;

Queue quorumSource = QueueBuilder.durable("lab.dead.quorum")
        .quorum()
        .deliveryLimit(3)
        .deadLetterExchange("lab.dead.dlx")
        .deadLetterRoutingKey("dead.any")
        .build();
~~~

**deliveryLimit(3)** uses a low threshold for lab testing; production environments should choose based on metrics and policy. Setting **-1** disables the delivery limit in some configurations, which is **not recommended**, because poison messages can loop indefinitely.

Notably, a **delivery-limit** policy can take effect dynamically on existing quorum queues depending on the version; fixed queue arguments require careful declaration management. Prefer **policies** for long-term infrastructure operations.

### 6.2. RabbitMQ 4.3 changes failure counting

This is critical when integrating Spring AMQP:

| Action on a quorum queue message | RabbitMQ 4.2 and earlier | RabbitMQ 4.3+ |
| --- | --- | --- |
| **basic.nack(tag, false, true)** | Could increment the counter toward delivery limit | **Does not** increment the **delivery-count** used for the limit |
| **basic.reject(tag, true)** | Redelivers and can count toward the limit | **Yes**, counted as a failed delivery |
| **Consumer crash/connection closed while Unacked** | Could increment the counter | **Yes** |
| **basic.reject(tag, false)** | Dead-letters immediately with reason **rejected** if DLX exists | **Still rejected**, without waiting for delivery limit |
| **basic.ack(tag, false)** | Succeeds; finishes delivery | Succeeds; does not go to DLX |

RabbitMQ 4.3 separated **x-acquired-count** (how many times a message was handed to a consumer) from **x-delivery-count** (counted failed deliveries). In 4.3+, **basic.nack(requeue=true)** can requeue continuously without **reaching delivery_limit**. Therefore, **do not rely solely on delivery limit to stop a hot loop** when using Spring listeners or custom Channel code sending NACKs.

> Verify the **exact RabbitMQ version in your runtime environment**: this change directly impacts poison-message testing, alerting, and error-handling policies when upgrading from RabbitMQ 4.2 to 4.3+.

### 6.3. Safe lab test with basic.reject(tag, true)

Example of a **MANUAL** listener intentionally rejecting and requeuing messages on a quorum queue to observe the delivery limit on modern RabbitMQ:

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class QuorumDeliveryLimitLabListener {

    @RabbitListener(
            queues = "lab.dead.quorum",
            ackMode = "MANUAL")
    public void failIntentionally(
            String payload,
            Channel channel,
            @Header(AmqpHeaders.DELIVERY_TAG) long deliveryTag)
            throws IOException {
        // LAB USE ONLY: treat every delivery as failed.
        channel.basicReject(deliveryTag, true);
    }
}
~~~

With a **quorum** queue and a low limit such as 3, after the broker counts the failed deliveries, the message moves to the DLX with **x-death reason=delivery_limit**. Exact behavior can depend on version and specific delivery/requeue details; avoid asserting exact counts from method logs rather than inspecting the broker's counter.

**Do not use this listener in production:** it intentionally creates a tight redelivery loop. Test on an isolated lab broker with a DLQ and a low limit, and stop the consumer after verifying results. For real transient errors, use **bounded retry with backoff** in the application or an appropriate delayed retry mechanism.

### 6.4. Observing x-delivery-count and x-acquired-count

When the broker redelivers a message from a quorum queue, it may include headers:

- **x-delivery-count**: deliveries counted as failures; semantics depend on version (especially starting in 4.3).
- **x-acquired-count**: how many times the message was handed to a consumer, available from RabbitMQ 4.3; **does not necessarily prove the handler executed**.

These headers **differ from x-death**:

- **x-delivery-count** helps observe the **redelivery loop within the quorum queue**.
- **x-death** appears once the message is **actually dead-lettered** out of the queue.
- **x-death.count** counts dead-letter events per **(queue, reason)** pair, not how many times the handler attempted processing.

If a message hits the delivery limit without a **DLX**, it can be dropped from the queue; never assume a DLQ will exist for tracing.

## 7. Spring AMQP practice: one DLX for four reasons

We will create **four separate source queues** so one configuration does not interfere with another test, while routing all dead-letters to **a single DLQ**:

~~~mermaid
flowchart LR
    PUB["RabbitTemplate"] --> W{"lab.dead.work<br/>Direct exchange"}
    W -->|"case.reject"| RJ[("lab.dead.reject")]
    W -->|"case.ttl"| TTL[("lab.dead.ttl<br/>message TTL=2s")]
    W -->|"case.maxlen"| ML[("lab.dead.maxlen<br/>max-length=2")]
    W -->|"case.quorum"| QQ[("lab.dead.quorum<br/>quorum, delivery-limit=3")]
    RJ -->|"rejected"| D{"lab.dead.dlx"}
    TTL -->|"expired"| D
    ML -->|"maxlen"| D
    QQ -->|"delivery_limit"| D
    D -->|"dead.any"| DLQ[("lab.dead.audit")]
~~~

**The examples are designed for Java 17, Spring Boot 3.x, and Spring AMQP 3.x**. RabbitMQ 4.x (especially 4.3+) is used to explain delivery limit. If your project runs Boot 4.x or another RabbitMQ version, check the exact API and semantics for your version before deploying.

### 7.1. Dependencies and connection

Gradle:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
}
~~~

Maven:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

Broker settings in **application.yml**:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: app
    password: local_dev_password
    virtual-host: /
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 1

lab:
  case: none
  reject-listener: false
  quorum-listener: false
  dlq-listener: false
~~~

These connection details are **sample values for a lab environment**, not default credentials on every broker. Production should load secrets from a secure environment and grant only least-privilege permissions.

The **lab.case** property determines which test publishes at startup; the default **none** ensures the app does not emit unintended error messages. The **lab.*-listener** flags toggle the corresponding experimental consumers.

### 7.2. Declaring the full topology

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableRabbit
public class DeadLetterCausesTopology {
    public static final String EXCHANGE = "lab.dead.work";
    public static final String DLX = "lab.dead.dlx";
    public static final String DEAD_KEY = "dead.any";
    public static final String AUDIT_QUEUE = "lab.dead.audit";

    public static final String REJECT_QUEUE = "lab.dead.reject";
    public static final String TTL_QUEUE = "lab.dead.ttl";
    public static final String MAXLEN_QUEUE = "lab.dead.maxlen";
    public static final String QUORUM_QUEUE = "lab.dead.quorum";

    @Bean
    DirectExchange workExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    DirectExchange deadExchange() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean("rejectQueue")
    Queue rejectQueue() {
        return QueueBuilder.durable(REJECT_QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
    }

    @Bean("ttlQueue")
    Queue ttlQueue() {
        return QueueBuilder.durable(TTL_QUEUE)
                .ttl(2000)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
    }

    @Bean("maxlenQueue")
    Queue maxlenQueue() {
        return QueueBuilder.durable(MAXLEN_QUEUE)
                .withArgument("x-max-length", 2)
                .withArgument("x-overflow", "drop-head")
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
    }

    @Bean("quorumQueue")
    Queue quorumQueue() {
        return QueueBuilder.durable(QUORUM_QUEUE)
                .quorum()
                .deliveryLimit(3)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
    }

    @Bean("auditQueue")
    Queue auditQueue() {
        return QueueBuilder.durable(AUDIT_QUEUE).build();
    }

    @Bean
    Binding rejectBinding(
            @Qualifier("rejectQueue") Queue queue,
            @Qualifier("workExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange).with("case.reject");
    }

    @Bean
    Binding ttlBinding(
            @Qualifier("ttlQueue") Queue queue,
            @Qualifier("workExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange).with("case.ttl");
    }

    @Bean
    Binding maxlenBinding(
            @Qualifier("maxlenQueue") Queue queue,
            @Qualifier("workExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange).with("case.maxlen");
    }

    @Bean
    Binding quorumBinding(
            @Qualifier("quorumQueue") Queue queue,
            @Qualifier("workExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange).with("case.quorum");
    }

    @Bean
    Binding deadBinding(
            @Qualifier("auditQueue") Queue queue,
            @Qualifier("deadExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange).with(DEAD_KEY);
    }
}
~~~

This is an **experimental topology**, so it uses **dedicated queue names on a lab broker**. In production, RabbitMQ recommends configuring DLX/TTL/max-length/delivery-limit via **policies** whenever possible instead of hard-coding x-arguments. Changing an existing queue's arguments generally causes **PRECONDITION_FAILED** if redeclared non-equivalently; changing queue type **classic → quorum** cannot be done by merely editing a string in a `@Bean` while the old queue still holds data.

With Spring Boot's default `RabbitAdmin` auto-configuration enabled and sufficient account permissions, Queue/Exchange/Binding beans are declared when the application connects. If infrastructure manages these resources, inspect existing topology and intentionally disable or customize auto-declaration.

### 7.3. Two failure listeners toggled by lab flags

Listener producing **rejected** on the classic queue. Here a Spring exception is used to avoid manual `Channel` calls:

~~~java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(
        prefix = "lab",
        name = "reject-listener",
        havingValue = "true")
public class LabRejectListener {

    @RabbitListener(queues = DeadLetterCausesTopology.REJECT_QUEUE)
    public void reject(String payload) {
        throw new AmqpRejectAndDontRequeueException(
                "Lab: permanent failure -> rejected");
    }
}
~~~

Listener testing **quorum delivery limit** using **basic.reject(tag,true)** with manual ack:

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(
        prefix = "lab",
        name = "quorum-listener",
        havingValue = "true")
public class LabQuorumFailureListener {

    @RabbitListener(
            queues = DeadLetterCausesTopology.QUORUM_QUEUE,
            ackMode = "MANUAL")
    public void rejectAndRequeue(
            String payload,
            Channel channel,
            @Header(AmqpHeaders.DELIVERY_TAG) long deliveryTag)
            throws IOException {
        // Test only with a small quorum queue and low limit on a lab broker.
        channel.basicReject(deliveryTag, true);
    }
}
~~~

**Enable only the consumer matching the active experiment.** For TTL and maxlen, **do not declare a `@RabbitListener`** on those two queues: if consumed immediately, messages will not wait long enough to expire or accumulate enough to hit max-length.

### 7.4. Publisher selecting the test case by configuration

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration(proxyBeanMethods = false)
public class LabDeadLetterSender {

    @Bean
    ApplicationRunner sendTestMessages(
            RabbitTemplate template,
            Environment env) {
        return args -> {
            String testCase =
                    env.getProperty("lab.case", "none");

            switch (testCase) {
                case "reject" -> template.convertAndSend(
                        DeadLetterCausesTopology.EXCHANGE,
                        "case.reject",
                        "bad-order-event");

                case "ttl" -> template.convertAndSend(
                        DeadLetterCausesTopology.EXCHANGE,
                        "case.ttl",
                        "event-waiting-too-long");

                case "maxlen" -> {
                    for (int i = 1; i <= 3; i++) {
                        template.convertAndSend(
                                DeadLetterCausesTopology.EXCHANGE,
                                "case.maxlen",
                                "maxlen-" + i);
                    }
                }

                case "quorum" -> template.convertAndSend(
                        DeadLetterCausesTopology.EXCHANGE,
                        "case.quorum",
                        "poison-quorum-message");

                case "none" -> { /* Do not auto-publish */ }
                default -> throw new IllegalArgumentException(
                        "Unknown lab.case: " + testCase);
            }
        };
    }
}
~~~

To avoid turning a lab session into accidental duplicate publishing, reset **lab.case: none** after each run. The runner only sends messages; it does not enforce publisher confirms, so when stronger assurance is required, enable **publisher-confirm-type: correlated**, publisher returns/mandatory, and track confirmations at the sending layer.

### 7.5. Inspecting the reason in DLQ messages

You can enable a DLQ inspection consumer when ready to drain messages from the queue. This consumer is **disabled by default** so you can still inspect Ready messages and properties in RabbitMQ Management:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(
        prefix = "lab",
        name = "dlq-listener",
        havingValue = "true")
public class LabDeadLetterInspector {

    @RabbitListener(queues = DeadLetterCausesTopology.AUDIT_QUEUE)
    public void inspect(Message message) {
        var properties = message.getMessageProperties();
        List<Map<String, ?>> history =
                properties.getXDeathHeader();

        System.out.println(
                "body=" + new String(
                        message.getBody(), StandardCharsets.UTF_8));
        System.out.println("messageId=" + properties.getMessageId());

        if (history == null || history.isEmpty()) {
            System.out.println("No x-death history");
            return;
        }

        Map<String, ?> mostRecent = history.get(0);
        System.out.println("deadFromQueue=" + mostRecent.get("queue"));
        System.out.println("reason=" + mostRecent.get("reason"));
        System.out.println("deathCount=" + mostRecent.get("count"));
    }
}
~~~

**getXDeathHeader()** is a Spring AMQP **MessageProperties** API in the illustrative framework version. With multiple dead-letterings, the list can hold multiple entries; this example reads only **the most recent entry**. Under AUTO ACK, the inspector acknowledges the message after the method succeeds, so check the queue in Management **before** enabling the inspector if you want to keep messages for manual observation.

In production, never log full bodies, tokens, or personal data simply because a message landed in a DLQ. Read metadata only as needed, store audits securely, and restrict access to dead-letter payloads.

## 8. Configuring with policies instead of hard-coding queue arguments

The **QueueBuilder** examples in section 7 intentionally hard-code arguments so the lab is self-contained, easy to stand up, and easy to verify. However, for long-lived RabbitMQ operations, **policies** are usually a better fit:

- Policies can target **multiple queues by name pattern**.
- You can update **DLX, message TTL, max length, overflow** (and certain quorum delivery-limit settings) without changing declaration code for every queue.
- Helps operations standardize management across many queues and lowers the risk of hard-coded topology across services.

An illustrative policy definition:

~~~json
{
  "name": "orders-source-dlx",
  "pattern": "^orders\\.(normal|priority)$",
  "apply-to": "queues",
  "priority": 5,
  "definition": {
    "dead-letter-exchange": "orders.dead.exchange",
    "dead-letter-routing-key": "orders.failed"
  }
}
~~~

This is a **reference payload** for a policy via Management HTTP API/CLI, not a Spring Boot application config file. You still need to create **orders.dead.exchange** and a binding to a dedicated dead-letter queue in the **same vhost**. The pattern should match **only the source queues you intend to manage**, avoiding accidentally applying a DLX policy to the DLQ itself.

### How do policies and x-arguments take precedence?

If both a policy and client-declared arguments set the same DLX property, **client x-arguments take precedence** over the policy. For **message TTL** and **max-length**, effective values also depend on settings/policies/operator policies (often the stricter limit applies). Do not state a blanket rule that "every key is always won by policies" across all of RabbitMQ.

Before testing a policy, ensure the corresponding arguments are **not** hard-coded on existing lab queues, or create a separate test queue managed purely by policy. Inspect **effective policy + arguments** in RabbitMQ Management → Queues.

### Permissions and queue state notes

Declaring a DLX requires an exchange with the exact name in the same vhost and a user with appropriate permissions on both the source queue and DLX. **Having a DLX name in x-arguments does not prove the exchange exists**; if the exchange does not exist when dead-lettering occurs, messages may be lost depending on the dead-lettering strategy.

When a queue already exists and holds messages, **do not delete the queue** just to change x-arguments without a data-preservation plan. For critical queues, prefer dynamically updatable policies and a migration procedure tested on staging.

## 9. Reading x-death: why did a message actually leave a queue?

When RabbitMQ dead-letters a message in AMQP 0-9-1, the broker adds/updates the **x-death** header. Each entry records details about the corresponding dead-letter event and is grouped by **queue + reason pair** so it does not grow without bound.

An illustrative representation of an `x-death` value:

~~~json
[
  {
    "queue": "lab.dead.reject",
    "reason": "rejected",
    "count": 1,
    "exchange": "lab.dead.work",
    "routing-keys": ["case.reject"]
  }
]
~~~

**Note:** The JSON above **only illustrates how to read it**, not the exact raw structure returned by the AMQP Java client. In reality, `x-death` is an **AMQP field-array** containing tables, timestamps, and AMQP data types; in Spring AMQP it maps to **List<Map<String, ?>>**. Do not copy this JSON format and assume the broker stores JSON.

| Field | Meaning | Notes when analyzing |
| --- | --- | --- |
| **queue** | Source queue that dead-lettered the message | Not the current destination queue |
| **reason** | **rejected, expired, maxlen, delivery_limit** | Used to classify the actual cause |
| **count** | Dead-letter count per **queue + reason** pair | **Not** synonymous with consumer retry attempts |
| **time** | Timestamp when the queue/reason pair was first recorded in AMQP 0-9-1 per current docs | Not when the publisher created the event |
| **exchange** | Exchange the message was published to before dead-lettering at that queue | Not necessarily the target DLX |
| **routing-keys** | Routing keys prior to that dead-letter event | May differ from the routing key the broker uses to enter the DLQ |
| **original-expiration** | Original message TTL if present | May appear because the broker strips the `expiration` property on dead-letter |

The broker also provides metadata such as **x-first-death-queue**, **x-first-death-reason**, **x-last-death-queue**, and **x-last-death-reason** in current versions to help identify the first and most recent dead-letter events.

### A single message can have multiple x-death reasons

Example of a TTL-based retry flow:

~~~text
1) main.queue:
     handler rejects requeue=false
     -> x-death(reason=rejected, queue=main.queue)

2) retry.wait.queue:
     message outlives TTL
     -> x-death(reason=expired, queue=retry.wait.queue)

3) main.queue:
     handler still fails and rejects again
     -> increments count for (main.queue, rejected)
~~~

At this point, the message can have multiple `x-death` entries; the **most recent** item generally appears first, but each entry's **count** is the total dead-letter events for that pair, **not the total number of times the message was delivered**.

**Do not treat x-death as an unbounded retry counter arbitrarily modified by the app.** The broker manages this metadata and may merge/reorder it per spec; if you need an accurate business retry policy, store a **stable eventId** and explicit application state/counters. Spring AMQP also provides appropriate retry interceptors and recoverers.

## 10. Hands-on scenarios for each reason

Before running, confirm the app connects to the lab broker, `RabbitAdmin` has declared all resources, and DLQ **lab.dead.audit** is empty or its initial state has been noted.

### 10.1. Testing rejected

Set:

~~~yaml
lab:
  case: reject
  reject-listener: true
  quorum-listener: false
  dlq-listener: false
~~~

Start one application instance. The runner sends **bad-order-event** to the reject queue. **LabRejectListener** throws **AmqpRejectAndDontRequeueException**, telling the container not to requeue.

Expected result:

~~~text
Source queue: lab.dead.reject
DLX:          lab.dead.dlx
DLQ:          lab.dead.audit
x-death:
  queue  = lab.dead.reject
  reason = rejected
~~~

To test the manual version, disable **LabRejectListener** and use **ManualRejectListener** from section 3.2 instead; ensure only one consumer participates in the test. Do not run both options simultaneously on this queue.

### 10.2. Testing expired

Set:

~~~yaml
lab:
  case: ttl
  reject-listener: false
  quorum-listener: false
  dlq-listener: false
~~~

The runner sends **event-waiting-too-long** to **lab.dead.ttl**. There is **no consumer** on the TTL queue. After roughly the 2-second TTL and once the broker executes expired-message removal, the message moves to the DLX.

Expected result:

~~~text
Source queue: lab.dead.ttl
TTL:          2000 ms
DLQ:          lab.dead.audit
x-death:
  queue  = lab.dead.ttl
  reason = expired
~~~

**Do not test against an exact 2,000 ms stopwatch.** RabbitMQ may process expiration when the message reaches the head of the queue or at an internal check point. If you rerun the lab while the queue still holds old backlog, results may be affected; use a clean dedicated queue or check `messageId` to identify the message you just sent.

### 10.3. Testing maxlen

Set:

~~~yaml
lab:
  case: maxlen
  reject-listener: false
  quorum-listener: false
  dlq-listener: false
~~~

The runner sequentially sends **maxlen-1, maxlen-2, maxlen-3** to a classic queue capped at **2 Ready messages** with **drop-head** overflow; there is no consumer on the source queue.

Result when the queue starts empty:

~~~text
lab.dead.maxlen:
  Ready: maxlen-2, maxlen-3

lab.dead.audit:
  Message: maxlen-1
  x-death queue  = lab.dead.maxlen
  x-death reason = maxlen
~~~

This is a noteworthy test because the **oldest message** is dead-lettered, not the newest one. If a consumer is reading from the queue or old messages already exist on the broker, counts and identities will differ. Check **Queue Arguments → x-overflow** before drawing conclusions.

### 10.4. Testing delivery_limit

Set:

~~~yaml
lab:
  case: quorum
  reject-listener: false
  quorum-listener: true
  dlq-listener: false
~~~

The runner sends **poison-quorum-message** to the quorum queue. **LabQuorumFailureListener** uses **basicReject(tag,true)** so the broker records the failed deliveries. After exceeding the threshold defined for the quorum queue, the message is dead-lettered:

~~~text
Source queue: lab.dead.quorum
Queue type:   quorum
Limit:        3 (lab)
DLQ:          lab.dead.audit
x-death:
  queue  = lab.dead.quorum
  reason = delivery_limit
~~~

**Always check the RabbitMQ version.** On RabbitMQ 4.3+, using **basic.nack(requeue=true)** instead can cause the message to loop **without incrementing x-delivery-count**, preventing the test from reaching `delivery_limit`. **Do not run this test on a production cluster** or shared queue, because the requeue loop creates hot load.

### 10.5. Safely inspecting results

Initially keep **lab.dlq-listener=false**. In RabbitMQ Management:

1. Open **Queues → lab.dead.audit**.
2. Check **Messages Ready** after each experiment.
3. Use **Get messages** with a **requeue** mode if you want to inspect without deleting messages; note that this action also counts as a message delivery.
4. Read **message properties and the x-death header** to verify **reason** and **queue**.
5. Once ready to process/drain messages from the DLQ, enable **lab.dlq-listener=true** to run **LabDeadLetterInspector**. After the listener ACKs, the message leaves the DLQ.

**Do not publish all four cases simultaneously without control** and guess failure types from queue position. Use distinct eventIds/messageIds or payloads with clear test prefixes for traceability.

## 11. Is dead-lettering safe if the broker or DLQ fails?

**A message leaving the source queue does not guarantee it is durably stored in the DLQ.** RabbitMQ must republish it to the DLX and target queues. Under some default dead-lettering strategies, this transfer **does not use publisher confirms** to guarantee destination acceptance.

### 11.1. At-most-once is a visible risk

Scenarios to test on staging:

- DLX does not yet exist or was deleted.
- DLX exists but has no binding matching the dead-letter routing key.
- Target queue was deleted or is unavailable.
- Target queue is full and overflow policy rejects publishes.
- A RabbitMQ node or inter-node link fails during dead-lettering.

If the source uses **at-most-once dead-lettering**, there may be no safe copy at the destination. Thus **a DLX is not an atomic transaction preserving messages in all cases**.

### 11.2. Quorum queues and at-least-once dead-lettering

Quorum queues can enable **at-least-once dead-lettering** to increase safety when transferring messages to destinations. Internally, the mechanism retains the source message until target queues confirm according to its protocol. However, this requires **proper policies**, not just a DLX.

Per RabbitMQ documentation, key conditions include:

1. **dead-letter-strategy=at-least-once**.
2. **overflow=reject-publish**, not drop-head.
3. **dead-letter-exchange** must be configured.
4. Meet any applicable feature flag/RabbitMQ version requirements.
5. Account for source queue length limits and monitor dead-lettered messages awaiting destination confirmation.

**At-least-once can produce duplicates in the DLQ** if a transfer is retried after an uncertain state. Therefore, any inspector or DLQ processor still needs idempotency keyed by **eventId** and business-state reconciliation.

A dangerous misconfiguration is enabling the at-least-once strategy while using **drop-head** on the source quorum queue: the guarantee conditions may no longer be met and behavior can fall back to at-most-once. Inspect **effective policy** rather than just queue declaration arguments.

### 11.3. Dead-letter cycles

When a queue's DLX/binding routes messages back to the original queue or through a loop of queues, it can form a **dead-letter cycle**:

~~~mermaid
flowchart LR
    A[("source.queue")] -->|"expired / rejected"| E{"DLX"}
    E --> B[("retry.queue")]
    B -->|"TTL expired"| RE{"retry exchange"}
    RE --> A
~~~

Sometimes this cycle is an **intentional delayed retry design**. Without a stopping condition, however, messages can loop indefinitely, raising load and `x-death` count. RabbitMQ has cycle-detection logic that drops messages in certain cases (such as cycles without consumer rejection), but **you should not rely on it instead of application-enforced retry limits**.

## 12. DLX, TTL, and delayed retry: related but distinct

This lesson belongs to the **Dead-letter and delayed messages** chapter, so distinguish carefully:

| Mechanism | Triggered by | Typical purpose |
| --- | --- | --- |
| **Reject → DLX** | Consumer decides not to requeue | Isolate failed messages |
| **Message TTL → DLX** | Time spent in queue expires | Expire stale messages or wait before forwarding |
| **Max length → DLX** | Queue reaches capacity limit | Protect capacity and handle evicted messages |
| **Quorum delivery limit → DLX** | Too many counted failed deliveries | Stop certain poison-message loops |
| **Retry queue TTL + DLX back to main queue** | Logic routes message to a waiting queue, expires TTL, then republishes | Topology-based delayed retry |
| **Other delayed message mechanisms** | Plugin or broker-version delayed retry feature | Scheduled delayed delivery |

### 12.1. Example of a retry queue using TTL

~~~mermaid
flowchart LR
    MAIN[("orders.main")] -->|"Consumer failed<br/>decides to retry"| WAIT[("orders.retry.wait<br/>TTL=30s")]
    WAIT -->|"expired"| DLX{"retry.return.exchange"}
    DLX -->|"routing key to main"| MAIN
    MAIN -->|"Max attempts reached"| PARK[("orders.parking.dlq")]
~~~

**Important distinction:** in this diagram, the **retry queue's TTL** produces dead-letter reason **expired** when the message returns to main. Yet the **original business reason** was still a transient consumer error. To understand the full history, inspect `x-death`/metadata and track retry policy in the application.

A bounded TTL queue topology:

- Queue **orders.retry.wait** has **message-ttl=30000** and a DLX pointing back to the main exchange/routing key.
- On error, the consumer moves the message from main to the retry queue in a controlled way; do not simply call **basic.nack(requeue=true)** expecting a delay.
- Once the message enters the retry queue and its TTL expires, the broker republishes via the DLX back to main.
- When attempt count exceeds the threshold or the error is permanent, route to a **parking DLQ** for investigation instead of looping forever.

**Note:** TTL does not guarantee millisecond-accurate scheduling, and messages can be blocked behind messages with different TTLs. In modern RabbitMQ, quorum queues also have their own delayed retry capabilities; choose a design based on version, ordering needs, and SLAs. Do not lump every pattern into a single "delay queue" without verification.

### 12.2. Do not use x-death.count as proof that business logic ran N times

In a TTL retry queue cycle, **x-death.reason=expired** on the retry queue counts how many times the message expired in **that queue**. It does not necessarily equal how many times the business method executed—for example, if the process crashed right after delivery or if the message was placed in the wait queue without running the actual handler.

For reliable business decisions, use:

- A stable **eventId** to identify the same event.
- An application-controlled **attempt counter** or durable retry state.
- Bounded retry/backoff with an explicit maximum attempt count.
- A DLQ/parking queue for messages requiring manual intervention.
- Idempotency in consumers and downstream systems to prevent duplicate side effects.

## 13. Monitoring reasons and DLQ health

**RabbitMQ Management** lets you view queue status, bindings, policies, and some message metadata. When multiple source queues share a DLQ, do not monitor only a total count; break down by reason and originating queue.

| Metric/question | Where to read? | Meaning |
| --- | --- | --- |
| Source queue **Ready/Unacked** | Queues/CLI | Is there a backlog or unacked work in progress? |
| DLQ **Ready** | DLQ queue | How many messages are awaiting error handling? |
| **x-death.reason** | Message headers in DLQ | Was it rejected, expired, maxlen, or delivery_limit? |
| **x-death.queue** | Message headers | Which queue dead-lettered the message? |
| **x-death.count** | Message headers | Dead-letter count per queue/reason; not business retry count |
| Quorum **x-delivery-count** | Message header on redelivery | Broker-counted failures, dependent on RabbitMQ version |
| **Policy/Arguments** | Queue detail, policy view | How are DLX, TTL, max-length, overflow, and delivery-limit taking effect? |
| **Consumer count, ACK/redelivery rate** | Management/metrics | Are consumers actively processing or stuck in an error loop? |
| **Publisher confirm/return** | Spring RabbitTemplate and broker metrics | Were messages lost before entering a source queue due to routing? |

If RabbitMQ runs via Docker Compose with service name **rabbitmq**, you can inspect:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_queues -p / name type arguments policy messages_ready messages_unacknowledged consumers
docker compose exec rabbitmq rabbitmqctl list_exchanges -p / name type
docker compose exec rabbitmq rabbitmqctl list_bindings -p /
~~~

Column names and formats can differ between RabbitMQ releases; if the CLI rejects a column, check **rabbitmqctl help list_queues** and adjust. On Windows, running these via **docker compose exec** executes inside the broker container, avoiding PowerShell JSON quoting issues.

### How should a DLQ incident trigger alerts?

Example metric alerts:

- Unusual growth in **DLQ backlog** for a service.
- Rising rate of **x-death.reason=rejected**: suspect schema/validation issues or unmet business rules.
- Rising rate of **expired**: TTL too short, slow consumers, or heavy retry wait queue traffic.
- Rising rate of **maxlen**: queue hitting capacity limits, heavy backlog, or unsuitable overflow policy.
- Rising rate of **delivery_limit**: quorum queue poison messages, frequent consumer crashes/rejects, or flawed retry policy.

Do not use each message's unique **eventId** as a metric label; that creates massive cardinality. Use **queue, reason, service, eventType** as bounded dimensions. Keep eventId in data-controlled logs and traces.

## 14. Troubleshooting and common misconceptions

| Symptom | Why it happens | How to fix |
| --- | --- | --- |
| Consumer throws exception but message keeps returning | Container defaults to requeuing ordinary exceptions | Use `AmqpRejectAndDontRequeueException` or intentional `defaultRequeueRejected` policy; configure DLX |
| Called basicNack(requeue=true) and nothing enters DLQ | Requeue is not dead-lettering | Reject without requeue for permanent errors; use bounded retry for transient errors |
| DLQ stays empty even though source queue TTL elapsed | Missing DLX, wrong binding, or expiration not yet physically processed | Check policy/arguments, DLX, and head-of-queue timing |
| Expired message still shows in queue stats | TTL head-of-line blocking or expiry sweep hasn't reached it | Check queue type and expiration timing; do not treat TTL like cron |
| Queue deleted via x-expires with no x-death | Queue expiration does not dead-letter contained messages | Use message TTL when expiry → DLX is needed |
| Max-length=2, third message is not in DLQ | `drop-head` evicts the **oldest message**, not the newest | Check overflow strategy; look for M1 instead of M3 |
| Queue full, publisher receives NACK | `reject-publish` overflow rejects new messages | Inspect publisher confirms, raise throughput, or adjust policy |
| Delivery limit on classic queue never triggers | Only quorum queues support `delivery_limit` | Use a quorum queue or application-level retry/limit |
| RabbitMQ 4.3+, basic.nack(true) loops without hitting limit | Requeue NACK no longer increments delivery-count for the limit | Understand 4.3 behavior, use bounded retry; test lab with `basic.reject(true)` |
| Quorum exceeded limit with no DLQ | No DLX configured or DLX/destination failed | Configure DLX, verify policy/permissions and dead-letter strategy |
| x-death.count differs from handler execution count | Count tracks dead-letter events per queue/reason | Track attempts in the application and inspect `x-delivery-count` appropriately |
| x-death has multiple different reasons | Message passed through multiple queues/dead-letter cycles | Read the full list and first/last death metadata |
| Deleting and redeclaring queue gives PRECONDITION_FAILED | Arguments/type do not match the existing queue | Check migration/policy plan; avoid accidentally deleting messages |
| A message returns to the original queue many times | Unbounded dead-letter cycle or retry wait queue | Add a retry budget, parking queue, and monitoring |
| DLQ has duplicate messages | At-least-once retry/dead-lettering, publisher resends, or replay | Idempotent DLQ processor and durable eventId |

## 15. Self-check questions

**Question 1.** Name the four main RabbitMQ AMQP 0-9-1 **x-death.reason** values and the event that triggers each.

**Question 2.** A Spring AMQP listener uses AUTO ACK, throws an ordinary `IllegalArgumentException`, and `defaultRequeueRejected=true`. Will the message definitely go to the DLQ?

**Question 3.** What is the difference between **basicReject(tag,false)** and **basicReject(tag,true)**? Which one produces reason `rejected`?

**Question 4.** A queue has **x-message-ttl=2000** and **x-expires=60000**. What reason can a message exceeding 2 seconds get? When the entire queue expires due to inactivity, are messages inside it dead-lettered?

**Question 5.** A classic queue has **max-length=2**, `drop-head` overflow, and no consumer. You send M1, M2, M3. Which message enters the DLQ?

**Question 6.** If overflow changes to **reject-publish**, can you still expect M1 to always enter the DLQ with reason `maxlen`?

**Question 7.** Does delivery limit work on **classic** or **quorum** queues? What is the default introduced in RabbitMQ 4.0?

**Question 8.** Why might a consumer using **basic.nack(requeue=true)** stop hitting the delivery limit after upgrading RabbitMQ from 4.2 to 4.3?

**Question 9.** In a TTL retry queue, a message has `x-death` reason `expired`. Does that prove the handler ran and failed exactly once?

**Question 10.** Does enabling quorum queue at-least-once dead-lettering guarantee zero duplicates in the DLQ? What overflow condition is also required?

**Answers:**

1. **rejected** on reject/nack without requeue; **expired** when message TTL expires; **maxlen** when the queue exceeds its length limit and evicts a message; **delivery_limit** when a quorum queue exceeds counted failed deliveries.
2. **No.** Ordinary exceptions may be requeued; you need exception/error-policy control and a valid DLX.
3. **false**: reject without requeue, can dead-letter with reason **rejected**. **true**: returns message to queue for redelivery, no immediate `rejected`.
4. Messages can dead-letter with reason **expired**. Deleting the queue itself via `x-expires` does **not** dead-letter its messages.
5. **M1** is evicted from the head of the queue and can enter the DLQ with reason **maxlen**.
6. **No.** `reject-publish` refuses **new** messages instead of `drop-head`; it can return a publisher NACK.
7. **Quorum queues**, defaulting to **20** since RabbitMQ 4.0.
8. Starting in 4.3, NACK with requeue no longer increments **delivery-count** used for the delivery limit.
9. **No.** `expired` only reflects time spent waiting in the queue; the count is not the number of handler attempts.
10. **No.** At-least-once can create duplicates during DLQ transfer retries; it also requires **overflow=reject-publish** and other dead-lettering conditions.

## 16. Production checklist before enabling DLX

1. **Identify the cause**: was the message `rejected`, `expired`, `maxlen`, or `delivery_limit`? Do not label every failure "retry exceeded."
2. **Build the right topology**: source queue → DLX → binding → DLQ in the same vhost; check permissions and broker health.
3. **Choose policies over hard-coding** when runtime updates are needed; check precedence against queue arguments.
4. **Classify consumer errors**: permanent errors go to the DLQ; transient errors use bounded retry with backoff.
5. **Distinguish TTL types**: message TTL differs from queue `x-expires`; never treat TTL as an exact timer.
6. **Control overflow**: `drop-head` evicts oldest, `reject-publish` refuses newest; assess data-loss risks and publisher NACKs.
7. **Check RabbitMQ version** when relying on quorum delivery limit, especially the `basic.nack` counting change in 4.3.
8. **Choose a safe strategy** if dead-lettered data cannot be lost; verify quorum at-least-once prerequisites.
9. **Prevent infinite dead-letter cycles** or hot-loop requeues; use a parking queue and explicit retry budget.
10. **Keep eventId stable** and enforce idempotency in consumers and during DLQ replay.
11. **Inspect x-death.queue/reason/count** without mistaking `count` for business retry count.
12. **Measure Ready/Unacked, redeliveries, and DLQ backlog**, alert by queue/reason, and drain messages cleanly after controlled investigation.
13. **Test real failure modes on staging**: invalid schemas, TTL expiry, full queues, quorum limit exceeded, missing DLX, consumer restarts.
14. **Access control and security**: DLQs may hold sensitive payloads; govern retention, logging, read access, and replay procedures.

**Conclusion:** RabbitMQ has four clear dead-letter reasons: **rejected, expired, maxlen, delivery_limit**. The first two relate to **consumer rejection decisions** and **message age**, while the remaining two relate to **queue capacity** and **quorum queue failure delivery limits**. With Spring AMQP, combine **RabbitTemplate, @RabbitListener, ACK/NACK, queue/exchange/binding, DLX/DLQ, TTL, overflow, bounded retry, idempotency, and monitoring**. Only by knowing *why* a message dead-lettered can you fix the root cause instead of merely moving a backlog to another queue.

### References

- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Quorum Queues and Delivery Limit](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [Spring AMQP — Error Handling and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
- [Spring AMQP — QueueBuilder API](https://docs.spring.io/spring-amqp/docs/3.1.x/api/org/springframework/amqp/core/QueueBuilder.html)
- [Spring AMQP — MessageProperties API](https://docs.spring.io/spring-amqp/docs/3.1.x/api/org/springframework/amqp/core/MessageProperties.html)
