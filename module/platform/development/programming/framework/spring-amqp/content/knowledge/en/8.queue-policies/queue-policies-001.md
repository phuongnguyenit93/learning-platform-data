# Queue-Level and Per-Message TTL

An ordering system using RabbitMQ can receive thousands of requests within minutes. However, some requests are only valid for a limited window: a verification code is only valid for 30 seconds, a quote request expires after 2 minutes, or a fallback task should not proceed after waiting 10 minutes. **Message Time-To-Live (TTL)** lets the broker limit how long a message is allowed to **wait in a queue** before it is considered expired.

In **Spring AMQP**, you can set TTL **for all messages in a queue** via `x-message-ttl` or a **RabbitMQ policy**, and you can set TTL **for an individual message** using the AMQP `expiration` property when sending with `RabbitTemplate`. This lesson belongs to the **Queue Policies** chapter of the **SPRING_AMQP** module, using exchanges, queues, bindings, and `@RabbitListener` for hands-on practice. We will also observe expired messages, dead-lettering, acknowledgments, retries, and observability to avoid mistaking TTL for a scheduler or a guarantee of successful processing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **queue-level** TTL and **per-message** TTL, stating the correct units and configuration locations.
2. Explain what happens when both types of TTL apply, when there are no consumers, and when a message has been delivered but not yet acked.
3. Configure `x-message-ttl` using `QueueBuilder` or a RabbitMQ policy; set `expiration` via `RabbitTemplate`.
4. Declare a dead-letter exchange (DLX) and queue to observe an expired message.
5. Practice inspecting queues with RabbitMQ Management and analyze cases where messages do not appear at the exact expected moment.
6. Choose an appropriate TTL in asynchronous systems, understanding the impact of retries, transactions, and idempotency.

## 2. TTL Limits the Age of Waiting Messages

A message flows through the basic path:

~~~mermaid
flowchart LR
    P["Producer<br/>RabbitTemplate"] -->|"publish"| X["Exchange<br/>orders.ttl.events"]
    X -->|"binding"| Q["Queue<br/>orders.ttl.work"]
    Q -->|"not expired"| C["Consumer<br/>@RabbitListener"]
    Q -->|"expired; DLX configured"| DX["Dead-letter exchange<br/>orders.ttl.dlx"]
    DX --> DQ["Dead-letter queue<br/>orders.ttl.expired"]
~~~

**TTL applies while the message is still in the queue, waiting to be delivered to a consumer.** If the message expires before being delivered, the broker removes it from the source queue when processing its expiration; if the queue has an appropriate dead-letter configuration, the message can be routed to the DLX, and from there into another queue. Without a suitable dead-letter destination, the message may be dropped.

TTL does not automatically revoke a message **that has already been delivered to a consumer and is awaiting ack**. A listener that takes too long still needs to manage its own timeouts, task cancellation, business deadline checks, and acknowledgments. Nor does TTL guarantee that a task is processed within the desired window.

Another important point: **an expired message does not necessarily disappear at the exact millisecond of expiration**. The broker may check and remove messages at specific intervals. With per-message TTL, an expired message can sometimes sit behind unexpired messages in the queue and only be removed when it reaches the front for inspection. Therefore, TTL is suitable for **limiting lifetime**, not as a high-precision timer service.

## 3. Two Types of Message TTL

### 3.1. Queue-Level TTL: `x-message-ttl`

This is the maximum wait time applied **to every message in the queue**. For example, a queue with `x-message-ttl=10000` means each message in the queue has a TTL of **10,000 milliseconds = 10 seconds**, measured by how long it spends in that queue.

~~~yaml
# Example queue argument (x-argument)
x-message-ttl: 10000
~~~

The name "queue-level TTL" **does not mean the queue is deleted after 10 seconds**: only **waiting messages** in the queue are subject to this limit. The queue continues to exist and accept new messages.

You can declare it in code:

~~~java
QueueBuilder.durable("orders.ttl.work")
        .ttl(10_000)
        .build();
~~~

Or use a **RabbitMQ policy** to configure TTL more flexibly:

~~~json
{
  "message-ttl": 10000
}
~~~

**Different key names:** The queue argument is `x-message-ttl`; in a **policy definition**, it is `message-ttl`. The value is a **non-negative integer**, in **milliseconds**. In production applications, prefer policies for parameters that may need operational changes, because changing fixed `x-arguments` on an existing queue may require queue recreation/migration.

### 3.2. Per-Message TTL: the `expiration` Property

A producer can set an individual expiration when publishing. In Spring AMQP:

~~~java
rabbitTemplate.convertAndSend(
        "orders.ttl.events",
        "orders.created",
        "ORD-1001",
        message -> {
            message.getMessageProperties().setExpiration("3000");
            return message;
        });
~~~

`setExpiration("3000")` sets the AMQP `expiration` property as a **string representing milliseconds**, corresponding to 3 seconds. Note the distinction:

- **Queue TTL:** an integer value in `x-message-ttl` or policy `message-ttl`.
- **Message TTL:** a decimal string value in the AMQP `expiration` property, such as `"3000"`.

This is a **message property**, not an `expiration` field in the JSON body and not a regular header used for routing via `HeadersExchange`.

### 3.3. If Both Are Applied, Which Limit Takes Effect?

When a message has both `expiration` and sits in a queue with `x-message-ttl`/policy configured, **the shorter limit determines when it expires in the queue**.

Suppose the queue specifies 10 seconds:

| Queue TTL | Per-Message TTL | Effective wait limit in queue | Explanation |
|---:|---:|---:|---|
| 10 seconds | Not set | 10 seconds | Only queue TTL applies |
| 10 seconds | 3 seconds | 3 seconds | Message TTL is shorter |
| 10 seconds | 20 seconds | 10 seconds | Queue TTL is shorter |
| 10 seconds | 10 seconds | 10 seconds | Both limits are equal |
| Not set | 3 seconds | 3 seconds | Only message TTL applies |
| Not set | Not set | No TTL from these two settings | Other limits/policies may still apply |

These thresholds describe the **expiration condition**, not a guarantee of the exact moment the message moves to the DLQ. If a consumer receives the message before expiration, consumption and ack proceed according to the consumer's acknowledgment mode.

### 3.4. A Message Routed to Multiple Queues

Suppose the same message is routed by an exchange to **Queue A** (5-second TTL) and **Queue B** (60-second TTL). Each queue manages its own copy of the message and wait limit **independently**. The message may expire in A while still waiting or being processed in B. TTL is not a global timer controlling all copies across queues.

## 4. Do Not Confuse Message TTL with Queue TTL

RabbitMQ also has the `x-expires` argument for the **lifetime of an unused queue**, which is completely different from `x-message-ttl`:

| Property | Target affected | Behavior |
|---|---|---|
| `x-message-ttl` / policy `message-ttl` | **Messages in the queue** | Messages waiting too long are marked expired and removed from the queue; may be dead-lettered |
| Message `expiration` | **A specific message** | Sets an individual wait time limit for that message |
| `x-expires` / policy `expires` | **The queue itself** | The queue becomes eligible for deletion after a period of inactivity per broker rules |

For example, `x-message-ttl=30000` does not delete the queue after 30 seconds, and `x-expires=30000` is not a mechanism to set a 30-second TTL per message. When a queue is deleted, any remaining messages in it may be lost with the queue; understand this impact before configuring it in production.

## 5. Spring AMQP Example: Expire and Route to Dead-Letter

We will create a work queue with a **10-second** TTL and a separate queue to receive expired messages. With no consumer on the work queue, you will see messages wait in the main queue and then move via the DLX once expired.

### 5.1. Preparing the RabbitMQ Connection

The Spring Boot application needs two dependencies; Maven example with versions managed by Spring Boot dependency management:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
</dependencies>
~~~

If you do not have RabbitMQ running yet, you can use a container for the learning environment:

~~~bash
docker run -d --name rabbitmq-ttl-lab -p 127.0.0.1:5672:5672 -p 127.0.0.1:15672:15672 -e RABBITMQ_DEFAULT_USER=lab -e RABBITMQ_DEFAULT_PASS=lab123456 rabbitmq:4-management
~~~

Access RabbitMQ Management at `http://localhost:15672`; the demo credentials are `lab` / `lab123456`. If a broker is already running on these ports, use the existing broker or change the port mapping. In production deployments, never use sample passwords and never expose Management publicly to the Internet.

In `src/main/resources/application.yml`:

~~~yaml
server:
  port: 8080

spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: lab
    password: lab123456
    listener:
      simple:
        acknowledge-mode: auto
~~~

### 5.2. Declaring Exchanges, Queues, and Bindings

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TtlTopologyConfig {
    @Bean
    DirectExchange workExchange() {
        return new DirectExchange("orders.ttl.events", true, false);
    }

    @Bean
    DirectExchange deadLetterExchange() {
        return new DirectExchange("orders.ttl.dlx", true, false);
    }

    @Bean
    Queue workQueue() {
        return QueueBuilder.durable("orders.ttl.work")
                .ttl(10_000)
                .deadLetterExchange("orders.ttl.dlx")
                .deadLetterRoutingKey("orders.expired")
                .build();
    }

    @Bean
    Queue expiredQueue() {
        return QueueBuilder.durable("orders.ttl.expired").build();
    }

    @Bean
    Binding workBinding(Queue workQueue, DirectExchange workExchange) {
        return BindingBuilder.bind(workQueue)
                .to(workExchange)
                .with("orders.created");
    }

    @Bean
    Binding expiredBinding(Queue expiredQueue,
                           DirectExchange deadLetterExchange) {
        return BindingBuilder.bind(expiredQueue)
                .to(deadLetterExchange)
                .with("orders.expired");
    }
}
~~~

When the application declares these resources on RabbitMQ, the `orders.ttl.work` queue has the equivalent arguments:

~~~yaml
x-message-ttl: 10000
x-dead-letter-exchange: orders.ttl.dlx
x-dead-letter-routing-key: orders.expired
~~~

Flow of execution:

1. The producer publishes to `orders.ttl.events` with routing key `orders.created`.
2. The exchange routes the message into `orders.ttl.work`.
3. If the message **is not received by a consumer** before expiration, the broker processes the expired message.
4. The broker forwards the message from the source queue to `orders.ttl.dlx` with routing key `orders.expired`.
5. The DLX routes it into `orders.ttl.expired`, where you can observe or handle failures/expirations.

The `orders.ttl.expired` queue in this example **has no TTL of its own** so it is easy to observe. Without a matching DLX/binding, expired messages can be discarded without appearing in any queue. Dead-lettering is a separate mechanism; messages do not automatically move to a DLQ simply because a queue has a TTL.

**In production systems:** you can manage TTL and DLX using **RabbitMQ policies** to make configuration changes easier. The code above uses fixed queue arguments to directly demonstrate how the mechanism works.

### 5.3. Sending Messages with Per-Message TTL via `RabbitTemplate`

Create an HTTP endpoint to actively publish messages. The `ttlMs` parameter is optional; omitting it means the message is governed only by the queue's TTL.

~~~java
import java.util.UUID;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/lab/ttl")
public class TtlPublishController {
    private final RabbitTemplate rabbitTemplate;

    public TtlPublishController(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    @PostMapping("/send")
    public ResponseEntity<String> send(
            @RequestParam String orderId,
            @RequestParam(required = false) Integer ttlMs) {
        if (ttlMs != null && ttlMs < 0) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "ttlMs must be non-negative");
        }

        rabbitTemplate.convertAndSend(
                "orders.ttl.events",
                "orders.created",
                orderId,
                message -> {
                    if (ttlMs != null) {
                        message.getMessageProperties()
                                .setExpiration(Integer.toString(ttlMs));
                    }
                    message.getMessageProperties()
                            .setHeader("eventId", UUID.randomUUID().toString());
                    return message;
                });

        return ResponseEntity.accepted()
                .body("Requested to publish order " + orderId);
    }
}
~~~

HTTP `202 Accepted` in this demo only indicates that the application invoked the publish API without throwing an immediate exception when responding; it **does not prove the message entered the queue or was processed by a consumer**. To confirm the broker accepted the publication, use publisher confirms; to detect unroutable messages when no queue matches, consider mandatory publishing and publisher returns.

### 5.4. Listener to Read Expired Messages

For your first observation, **leave the work queue without a listener**. You can add a listener for the dead-letter queue with auto-startup disabled so messages remain visible in RabbitMQ Management:

~~~java
import java.nio.charset.StandardCharsets;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ExpiredOrderListener {
    private static final Logger log =
            LoggerFactory.getLogger(ExpiredOrderListener.class);

    @RabbitListener(
            id = "expiredOrdersListener",
            queues = "orders.ttl.expired",
            autoStartup = "false")
    public void onExpired(Message message) {
        String body = new String(
                message.getBody(), StandardCharsets.UTF_8);
        log.info("EXPIRED order={}, headers={}",
                body, message.getMessageProperties().getHeaders());
    }
}
~~~

When you want to test the consumer, change `autoStartup` to `"true"` and restart the application; any messages remaining in the DLQ will be consumed by the listener. In real applications, a DLQ listener needs proper handling and idempotency; **do not automatically republish endlessly** from the DLQ back to the main queue.

## 6. Hands-On Practice with Three Messages Having Different TTLs

Start the broker and application, then open Management. Verify:

- **Exchanges** includes `orders.ttl.events` and `orders.ttl.dlx`.
- **Queues and Streams** (or **Queues**) includes `orders.ttl.work` and `orders.ttl.expired`.
- The work queue has `x-message-ttl=10000` and the correct DLX arguments.
- **Consumers = 0** for `orders.ttl.work`; the expired listener is also stopped.

Use a terminal (on Windows PowerShell, you may want `curl.exe` instead of the `curl` alias) to send them one by one:

~~~bash
curl -X POST "http://localhost:8080/lab/ttl/send?orderId=ORD-3S&ttlMs=3000"
curl -X POST "http://localhost:8080/lab/ttl/send?orderId=ORD-20S&ttlMs=20000"
curl -X POST "http://localhost:8080/lab/ttl/send?orderId=ORD-DEFAULT"
~~~

In a clean lab environment with no other messages:

| Message | Queue TTL | Per-Message TTL | Max Wait Limit | Expected |
|---|---:|---:|---:|---|
| `ORD-3S` | 10 seconds | 3 seconds | 3 seconds | Expires first, routed to DLX |
| `ORD-20S` | 10 seconds | 20 seconds | 10 seconds | Queue TTL governs |
| `ORD-DEFAULT` | 10 seconds | Not set | 10 seconds | Queue TTL governs |

Watch the **Ready / Unacked / Total** columns of the work queue, and later inspect `orders.ttl.expired`. Expired messages can move to the DLQ and increase its **Ready** count. Because Management refreshes metrics periodically and RabbitMQ does not promise dead-lettering at the exact TTL millisecond, these counts are only **point-in-time observations**.

One way to record results:

| Observation Point | Queue `orders.ttl.work` | Queue `orders.ttl.expired` |
|---|---|---|
| Right after sending | Messages waiting | Usually still empty |
| After ~3 seconds | `ORD-3S` eligible for expiration | May receive `ORD-3S` after broker processes it |
| After ~10 seconds | Remaining two messages also eligible for expiration | May also receive `ORD-20S` and `ORD-DEFAULT` |

**Do not draw conclusions solely from screenshot timing.** When you need to verify a specific message, use metadata such as `eventId`, consumer logs, and dead-letter info. If you inspect message contents from the UI, carefully check the ack/requeue mode of the **Get messages** action, as that action can alter queue state.

### Testing with an Active Consumer

If you add `@RabbitListener(queues = "orders.ttl.work")` and the consumer receives a message before its TTL expires, the message is delivered for normal processing; **TTL does not automatically kill the listener after 3 or 10 seconds**. A message in the **Unacked** state must be managed via acks, processing timeouts, and business logic. If the message is acked successfully, it is removed from the queue and will not be dead-lettered simply because the original TTL elapsed during processing.

## 7. Using a RabbitMQ Policy to Configure Queue-Level TTL

A **policy** is the right operational approach when you want to apply or adjust TTL by queue name pattern without hardcoding parameters in application code. In RabbitMQ Management, go to **Admin → Policies** (UI labels may vary by version) and create a policy:

| Field | Example value |
|---|---|
| Name | `ttl-work-10s` |
| Pattern | `^orders\.ttl\.work$` |
| Apply to | Queues |
| Definition | `{"message-ttl":10000}` |

Or on a machine with the RabbitMQ CLI and appropriate permissions, the conceptual command syntax is:

~~~bash
rabbitmqctl set_policy ttl-work-10s '^orders\.ttl\.work$' '{"message-ttl":10000}' --apply-to queues
~~~

This command uses Unix-style shell quoting; PowerShell/CMD handle JSON quote escaping differently. On Windows, use the Management UI if you prefer not to deal with CLI escaping.

**Very important when testing the policy approach:** `workQueue()` in section 5.2 included `.ttl(10_000)`, which declares `x-message-ttl` from the client. A regular policy **does not override an x-argument explicitly set by the client**. To test policies properly, use a **queue declared without `.ttl(...)`**:

~~~java
@Bean
Queue workQueue() {
    return QueueBuilder.durable("orders.ttl.work")
            .deadLetterExchange("orders.ttl.dlx")
            .deadLetterRoutingKey("orders.expired")
            .build(); // TTL managed by policy.
}
~~~

If a queue has already been declared on the broker with a fixed `x-message-ttl`, you cannot simply change the incompatible declaration and restart to "patch" the queue in place: RabbitMQ may reject redeclaration when arguments conflict. In a clean lab, you can use a **new queue name** to test policies. In an environment with live data, plan an appropriate migration before modifying or deleting a queue.

Policies can also manage dead-lettering, for example by adding `dead-letter-exchange` and `dead-letter-routing-key` keys to the definition. Standardize on a single source of configuration to avoid confusion over precedence between policies and application arguments. RabbitMQ **operator policies** can enforce separate limits; if present, inspect the effective policy and operator permissions before concluding which configuration actually applies.

## 8. When TTL Expires: Drop or Dead-Letter?

TTL determines **when a message is no longer valid in the queue**, while the DLX decides **where the message goes next** if configured:

~~~mermaid
flowchart TD
    A["Message waiting in queue"] --> B{"Eligible for expiration?"}
    B -->|"No"| C["Continues waiting or delivered to consumer"]
    B -->|"Yes"| D{"Queue has matching DLX?"}
    D -->|"Yes"| E["Dead-letter to DLX"]
    E --> F["Routed to DLQ if binding matches"]
    D -->|"No"| G["Message dropped"]
~~~

Things to check when a message cannot be found:

- Does the source queue have `x-dead-letter-exchange` or a dead-letter policy configured?
- Does the DLX exist, in the right vhost, with the right exchange type and a binding matching the dead-letter routing key?
- Was the message already delivered to a consumer and sitting **Unacked** rather than waiting to expire?
- Is the message sitting behind other messages and not yet removed from the queue by the broker when you checked?
- Does the DLQ have a fast consumer draining messages so **Ready** always looks small or 0?
- Does the policy match the exact queue name, or are existing x-arguments taking precedence?

Dead-lettered messages usually carry dead-letter history metadata, such as the `x-death` header; exact fields depend on the version and scenario. Application logs should include `eventId`, queue name, failure reason, and correlation ID to trace a message's lifecycle rather than relying solely on queue counts.

## 9. Technical Limitations to Understand Before Using TTL

### 9.1. TTL Is Not a Precision Timer

If you set a 5-second TTL, **do not design business logic that requires execution at exactly 5.000 seconds**. Message removal, DLX routing, broker scheduling, backlogs, publisher/consumer load, and queue policies can all introduce variance. In particular, per-message TTL can leave an **expired message stuck behind an unexpired message** without being removed right away. Using a single queue with many different expirations as a scheduling mechanism can produce unpredictable delays.

If your use case requires exact scheduling, large-scale timers, or deadline ordering, consider a dedicated scheduler, delayed-messaging mechanism, or appropriate queue design instead of relying solely on TTL + DLX.

### 9.2. TTL Does Not Replace Business Deadlines in the Consumer

A message that was valid when delivered may pass its business deadline while the consumer is running a slow external call. If an order request must not be processed after `expiresAt`, **include the deadline in the payload** and check it in the consumer before applying business side effects. When needed, re-check the deadline around critical operations according to your system's consistency requirements.

### 9.3. TTL Does Not Provide Atomic Transactions

If `Order Service` saves to the database successfully but fails to publish the message, TTL will not fix the missing event. Publishing the message and then hitting a database transaction failure also causes inconsistent state. A common pattern is the **transactional outbox**: write the business change and the event to an outbox table in the same transaction, then have a separate process publish and retry appropriately.

### 9.4. TTL and Retries Need Clear Policies

Some systems implement retries using a TTL queue that dead-letters messages back to the work queue. That design requires **a maximum retry limit**, attempt-count metadata, loop alerting, and a final DLQ for investigating permanently failing messages. An uncontrolled TTL/dead-letter cycle can create an infinite loop and saturate the broker. A message expiring from a work queue does not mean **retry failures will resolve themselves**.

### 9.5. TTL Does Not Guarantee Exactly-Once Delivery

A consumer might update the database and lose connection before sending an ack, causing redelivery. **Idempotency** based on `eventId` or a business key is still required. Publisher confirms, consumer acknowledgments, DLQs, and TTL are distinct parts of reliable message processing design.

## 10. Choosing a TTL Approach

| Requirement | Configuration to Consider | Reason |
|---|---|---|
| No message in a queue should wait longer than 10 seconds | Queue `x-message-ttl` or policy `message-ttl` | Uniform limit for the queue |
| Each order has a different wait time | Message `expiration` | Producer sets per-message expiration |
| Queue enforces a 10-second max, but some messages need 3 seconds | Combine queue TTL + message TTL | The shorter limit applies |
| Want to change TTL per environment or during operations | RabbitMQ policy | Centralized tuning for policy-managed queues |
| Need visibility into expired messages for investigation | TTL + DLX/DLQ + logging | Dedicated path for no-longer-valid messages |
| Need on-time execution or strict business deadline enforcement | Scheduler / application-level `expiresAt` check | Queue TTL lacks timer precision and business guarantees |

**Evaluate based on business impact:** if a message is a notification that can safely be dropped when stale, TTL helps control backlog. If a message is a funds transfer or critical state transition, design explicit state tracking, confirmations, retries, and error handling; never let TTL silently discard mandatory work without oversight.

## 11. Practice and Self-Check

### Practice A — Queue TTL and Per-Message TTL

Keep the queue with a 10-second TTL and no consumer on the source queue. Publish three messages with `expiration` values of `3000`, `20000`, and unset. Before running, predict which message becomes eligible to expire first. Then observe `orders.ttl.work` and `orders.ttl.expired`, record the actual timings, and explain any difference between the TTL prediction and when the broker dead-letters the messages.

### Practice B — Policy-Based TTL

Create a new demo queue **without hardcoding `x-message-ttl`** (for example, `orders.ttl.policy-lab`) and a policy matching only that queue. Set `message-ttl=5000`, send a message, then update the policy to `15000` and send a new message. Record the behavior and explain why policies should be used for parameters that require operational updates.

### Practice C — Slow Consumer

Add a listener that intentionally takes 15 seconds (for experiment purposes only), while sending a message with a 3-second TTL. Make sure the listener receives the message **before** it expires. Observe the **Unacked** state and verify that TTL does not interrupt code already in progress. Afterward, remove the artificial delay and implement a business deadline check.

### Quick Check Questions

**Question 1.** A queue has `x-message-ttl=10000`, and a message has `expiration="2500"`. Which wait limit applies?

**Answer:** 2,500 ms (2.5 seconds) because it is the shorter limit. The exact moment the broker removes or routes the message may not match that millisecond precisely.

**Question 2.** A queue has `x-message-ttl=10000`, and a message has no `expiration` set. Will the message expire after 10 seconds even with no consumers?

**Answer:** Yes, the message becomes eligible to expire after waiting about 10 seconds in the queue. If a matching DLX/binding is configured, it can move to the DLQ; otherwise, it may be dropped.

**Question 3.** Does `x-expires=30000` mean messages can only wait 30 seconds?

**Answer:** No. `x-expires` applies to the lifetime of an **unused queue**, not the TTL of individual messages.

**Question 4.** A listener receives a message at second 1, takes 20 seconds to process it, and then acks it. Will the message's 3-second TTL terminate the listener at second 3?

**Answer:** No. TTL limits the time **waiting in the queue before delivery**. Processing time after delivery must be managed by the consumer.

**Question 5.** A message expired, but it does not appear in the DLQ: what should you check?

**Answer:** The source queue's DLX configuration, the target exchange/binding/routing key/vhost, any consumer draining the DLQ, Ready/Unacked states, and broker delay in cleaning up expired messages.

## 12. Key Takeaways

- **Queue-level TTL:** uses `x-message-ttl` or policy `message-ttl` in **milliseconds**; every waiting message in the queue is subject to this limit.
- **Per-message TTL:** sets the `expiration` property, in Spring AMQP via `MessageProperties.setExpiration("3000")`; the value is a **string of milliseconds**.
- **When both are set, the shorter limit applies.** A message already delivered to a consumer is not automatically canceled by TTL while the listener is processing it.
- **Dead-lettering must be configured separately.** Management, logs, and metrics provide observability; TTL is not an exact scheduler and does not replace acks, retry/DLQ handling, idempotency, or transactional consistency.
