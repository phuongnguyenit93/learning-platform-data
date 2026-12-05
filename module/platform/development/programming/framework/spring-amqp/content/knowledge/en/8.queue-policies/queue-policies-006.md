# Quorum Queue Delivery Limits and Handling Poison Messages

A RabbitMQ consumer can encounter a message that fails no matter how many times it is processed: invalid data, an incompatible schema version, a deleted business record, or a recurring bug. If the listener keeps returning the message to the queue and immediately receiving it again, it creates a **redelivery loop** that consumes CPU, increases broker load, and blocks other messages. Such a message is commonly called a **poison message**.

In the **Queue Policies** chapter of the **SPRING_AMQP** module, this lesson explains RabbitMQ's **quorum queue delivery limit**, how to apply policies on the broker, routing failing messages to a dead-letter queue (DLQ), and how this combines with `RabbitTemplate`, `@RabbitListener`, acknowledgments, retries, and monitoring. The goal is reliable asynchronous processing: failures must be bounded, observable, and have a controlled recovery path.

## 1. What Is a Poison Message?

A message becomes problematic when it keeps returning to the queue without **being acknowledged as successfully processed**. The failure can stem from the message itself or the execution environment.

| Situation | Typical failure type | Appropriate handling |
| --- | --- | --- |
| Payload missing required field or wrong schema | Effectively permanent for current consumer version | Reject without requeue; isolate in DLQ for analysis |
| Business state forbids the operation | May be permanent or require compensation | Log reason, discard or route to DLQ per rules |
| Partner HTTP API times out a few times | Transient | Bounded retry with **backoff**, then route to error handling |
| Database temporarily unavailable | Transient at system level | Shed load, wait for recovery, avoid tight immediate requeue loops |
| Consumer killed before ack | Process/connection failure | Broker may redeliver; requires idempotency and redelivery monitoring |
| Code bug always throws on a given message | Repeats until code is fixed | Isolate message, fix bug, and perform **controlled replay** |

A transient error is not necessarily a poison message. What matters is **having a strategy to bound and classify errors**. If every exception is immediately requeued, a minor outage can trigger heavy load and become hard to recover from.

### Why Do Quorum Queues Have a Delivery Limit?

A **quorum queue** is a durable queue with Raft-based replication when running on an appropriate cluster. RabbitMQ supports *poison message handling* to cap repeated failed deliveries: the broker tracks a counter on the message and enforces a **delivery limit**.

```mermaid
flowchart TD
    P["Producer / RabbitTemplate"] --> X{{"payments.jobs.exchange"}}
    X --> Q[("payments.jobs.qq<br/>quorum queue")]
    Q --> C["@RabbitListener"]
    C -->|"Processing succeeds: ack"| OK["Complete delivery"]
    C -->|"Processing fails: reject / redelivery"| L{"Exceeded delivery limit?"}
    L -->|"No"| Q
    L -->|"Yes, has DLX"| D{{"payments.dlx"}}
    D --> DLQ[("payments.jobs.dlq")]
    L -->|"Yes, no DLX"| DROP["Message dropped"]
```

**The delivery limit is a broker-side safety threshold**, not a guarantee that every application error will be retried an exact number of times before moving to a DLQ. How the counter increments depends on the RabbitMQ version and how the consumer acks/nacks/rejects; the next section clarifies the differences.

## 2. Delivery Limit Mechanics and RabbitMQ Version Differences

### 2.1. From RabbitMQ 4.0: Default Is 20

For **quorum queues in RabbitMQ 4.0 and later**, the default delivery limit is **20** unless overridden. In RabbitMQ 3.x, the default was previously unlimited. When failed deliveries exceed the limit, RabbitMQ **dead-letters** the message if the queue has a valid dead-letter exchange; otherwise, the message may be **dropped**.

For example, a `delivery-limit=3` policy caps the failed deliveries counted by the broker; do not interpret it rigidly as "the listener will run exactly 3 times." The threshold, displayed delivery counts, and when the broker dead-letters a message also depend on how messages are settled, outstanding deliveries, and broker version.

| Broker version | Behavior to remember |
| --- | --- |
| RabbitMQ 3.x (pre-4.0) | Delivery limit was configurable, though the historical default was unlimited |
| RabbitMQ 4.0–4.2 | Quorum queues default to a limit of 20; requeues generally increment the limit counter, including many `basic.nack` cases |
| RabbitMQ 4.3+ | Distinguishes how many times a message was delivered/returned from **actual failed** deliveries; `basic.nack` returning a message no longer increments `delivery-count` by default |

The **4.3** change is especially important when designing `@RabbitListener`: an application that previously relied on `basic.nack(requeue=true)` to eventually hit the delivery limit may **never hit that limit** after a broker upgrade. Whenever changing RabbitMQ versions, re-verify the actual ack/reject path with integration tests. Source: [RabbitMQ Quorum Queues – Poison Message Handling](https://www.rabbitmq.com/docs/quorum-queues#poison-message-handling).

### 2.2. `x-delivery-count` and `x-acquired-count`

Quorum queues can expose headers about redelivered messages:

- **`x-delivery-count`**: reflects failed deliveries counted by the broker toward the delivery limit. This header may **be absent on the first delivery**.
- **`x-acquired-count`**: introduced in RabbitMQ **4.3**, tracks how many times a message was handed to consumers, including returns not treated as failures. This helps diagnose how many times a message may have been seen.
- The AMQP delivery **redelivered** flag only indicates whether the message was redelivered; it is **not** a total retry count and does not replace the headers above.

Do not use broker counters as business keys or treat them as a global `attemptId`. If a consumer performs in-memory retries before settling with the broker, a single delivery can execute business logic multiple times without incrementing the broker's delivery count.

### 2.3. `basic.reject`, `basic.nack`, and Connection Loss

For **AMQP 0-9-1 on RabbitMQ 4.3 and later**:

| Consumer action | Message returned to queue? | Increments `delivery-count`? | Notes |
| --- | --- | --- | --- |
| `basicAck(tag, false)` | No | No | Confirms processing; broker settles delivery |
| `basicReject(tag, true)` | Yes | **Yes** | Marks a failed delivery; can reach delivery limit |
| `basicReject(tag, false)` | No | Does not wait for limit | Rejected without requeue; dead-letters immediately if DLX exists, otherwise dropped |
| `basicNack(tag, false, true)` | Yes | **No** on RabbitMQ 4.3+ | Returns message; do not rely on delivery limit to break loops |
| `basicNack(tag, false, false)` | No | Does not wait for limit | Rejected without requeue; can route to DLX immediately |
| Consumer disconnects with unacked deliveries | May redeliver | **Yes** when treated as failed delivery | Affects one or more unacked messages |

In RabbitMQ 4.2 and earlier, `basic.nack` accounting differs; do not use the 4.3 table to infer older broker behavior. With `prefetch > 1`, a consumer crash can return **a batch of unacked deliveries** and increment counters on many messages at once.

With Spring AMQP, the listener container may invoke `reject` or `nack` on behalf of application code; behavior depends on acknowledgment mode, Spring AMQP version, listener type, and error handler. Therefore, merely seeing `throw new RuntimeException(...)` **is not enough to conclude** the quorum queue's counter will increment. Spring AMQP documentation notes changes to how listener containers settle errors in newer versions; verify both Spring AMQP and RabbitMQ in practice: [Spring AMQP – Broker Delivery Limits](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html#broker-delivery-limits).

## 3. How Delivery Limits, Client Retries, and DLQs Differ

| Mechanism | Who decides? | Purpose | Risk if misunderstood |
| --- | --- | --- | --- |
| **Listener/client retries** | Spring Retry, error handler, consumer code | Retry work before settling a delivery or within an application cycle | One delivery may execute business logic multiple times; does not equal broker redelivery count |
| **Delivery limit** | RabbitMQ quorum queue | Cap failed deliveries **as counted by the broker** | Not every `nack` or internal retry increments the count |
| **Dead-letter exchange (DLX)** | Broker routing | Route unprocessable messages through another exchange | Missing DLX/binding can cause message loss |
| **Dead-letter queue (DLQ)** | System-designed target queue | Hold messages for inspection, data repair, or replay | Having a DLQ alone does not guarantee alerting or recovery |
| **Idempotency** | Business logic/DB | Prevent duplicate side effects upon redelivery | Delivery limits do not replace deduplication |

Two common error-handling paths:

```text
A. Transient error: listener -> retry with backoff -> success -> ack
                                                   -> retries exhausted -> reject -> DLQ

B. Persistent error: listener -> repeated reject(requeue=true)
                               -> quorum delivery limit -> DLX -> DLQ
```

**Prefer strategy A** when errors can be classified and messages can be proactively sent to a DLQ after a reasonable number of attempts. The delivery limit is an **additional safeguard** against poison messages or repeated consumer crashes, not a replacement for backoff. Using immediate requeue causes messages to bounce back to consumers rapidly, spiking CPU and queue churn even with a limit of 3 or 5.

## 4. Creating a Quorum Queue and Dead-Letter Topology with Spring AMQP

This example uses Spring Boot with `spring-boot-starter-amqp` and a RabbitMQ broker supporting quorum queues. Use only on an authorized **local/test** virtual host such as `orders_local`.

Target topology:

```text
payments.jobs.exchange --[payments.execute]--> payments.jobs.qq (quorum)
                                                     |
                                                     | delivery limit / reject
                                                     v
                                                  payments.dlx --[payments.poison]-->
                                                     payments.jobs.dlq (classic)
```

Declare exchanges, queues, and bindings:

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
public class PaymentPoisonTopology {
    public static final String MAIN_EXCHANGE = "payments.jobs.exchange";
    public static final String MAIN_KEY = "payments.execute";
    public static final String WORK_QUEUE = "payments.jobs.qq";
    public static final String DLX = "payments.dlx";
    public static final String DL_KEY = "payments.poison";
    public static final String DLQ = "payments.jobs.dlq";

    @Bean
    public DirectExchange paymentExchange() {
        return new DirectExchange(MAIN_EXCHANGE, true, false);
    }

    @Bean
    public DirectExchange paymentDeadLetterExchange() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    public Queue paymentWorkQueue() {
        return QueueBuilder.durable(WORK_QUEUE)
                .withArgument("x-queue-type", "quorum")
                .build();
    }

    @Bean
    public Queue paymentDeadLetterQueue() {
        return QueueBuilder.durable(DLQ)
                .withArgument("x-queue-type", "classic")
                .build();
    }

    @Bean
    public Binding paymentWorkBinding(
            @Qualifier("paymentWorkQueue") Queue queue,
            @Qualifier("paymentExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(MAIN_KEY);
    }

    @Bean
    public Binding paymentDeadLetterBinding(
            @Qualifier("paymentDeadLetterQueue") Queue queue,
            @Qualifier("paymentDeadLetterExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(DL_KEY);
    }
}
```

**Intentional design:** `paymentWorkQueue()` declares only the **quorum queue type** in code. The delivery limit and DLX will be applied via a **RabbitMQ policy** in section 5, allowing operational policy adjustments without editing `QueueBuilder`. Java beans alone do not guarantee the topology is declared: Spring `RabbitAdmin`, broker connectivity, and user permissions must all work. Verify the actual exchange, queues, and bindings in RabbitMQ Management.

## 5. Configuring Delivery Limit via RabbitMQ Policy

### 5.1. Policy Is the Recommended Approach for Tunable Settings

Example on a **test** broker setting delivery limit to **3** and dead-lettering to `payments.dlx` with routing key `payments.poison`. In a Bash shell with `rabbitmqctl`:

```bash
rabbitmqctl set_policy -p orders_local qq-payment-poison "^payments[.]jobs[.]qq$" '{"delivery-limit":3,"dead-letter-exchange":"payments.dlx","dead-letter-routing-key":"payments.poison"}' --priority 10 --apply-to "quorum_queues"
```

If RabbitMQ runs inside a Docker container, you can execute this command inside the broker container via `docker exec` with appropriate shell escaping. On Windows PowerShell, JSON quoting rules differ from Bash; you can use the **Management UI** to avoid quoting issues.

In the RabbitMQ Management UI:

1. Go to **Admin → Policies** and select the `orders_local` virtual host.
2. Create a policy named `qq-payment-poison`, pattern `^payments[.]jobs[.]qq$`, applied to **quorum queues**.
3. Define `delivery-limit = 3`, `dead-letter-exchange = payments.dlx`, `dead-letter-routing-key = payments.poison`.
4. Save the policy; open the `payments.jobs.qq` queue page to verify effective policy/arguments.
5. Verify that `payments.dlx` and the binding to `payments.jobs.dlq` exist.

Policies use the **`delivery-limit`** key, whereas queue declaration AMQP arguments use **`x-delivery-limit`**. Do not mistakenly use `x-delivery-limit` inside a policy JSON definition. When editing a policy, existing quorum queues can pick up the updated delivery limit without redeclaration; verify against your broker version and active policy configuration.

**Permissions note:** The application account must have the required permissions on the queue and DLX; the target exchange must exist when a message is dead-lettered. If the DLX is missing or lacks a matching binding, messages can fail to reach the DLQ even when the delivery limit triggers.

### 5.2. The x-Argument Option in QueueBuilder

For a simple test setup, you can declare it directly:

```java
Queue queue = QueueBuilder.durable("payments.jobs.qq")
        .withArgument("x-queue-type", "quorum")
        .withArgument("x-delivery-limit", 3)
        .withArgument("x-dead-letter-exchange", "payments.dlx")
        .withArgument("x-dead-letter-routing-key", "payments.poison")
        .build();
```

In Spring AMQP versions providing the `QueueBuilder.deliveryLimit(int)` helper, you can use that helper instead of `.withArgument("x-delivery-limit", 3)`. However, **do not combine this approach with the section 5.1 policy on the same queue** if your goal is broker-side policy tuning. Directly declared `x-arguments` generally **take precedence over matching policies** and are difficult to change after queue creation; redeclaring the same name with different arguments can cause `PRECONDITION_FAILED`. For environments needing limit/DLX adjustments, policies are usually easier to operate.

### 5.3. Do Not Disable with `-1`

Setting `delivery-limit = -1` or `x-delivery-limit = -1` disables the limit. This option should only be considered in special compatibility cases after thorough evaluation. Without a limit, a poison message can loop forever, creating continuous load; raising a limit from 3 to 1000 will not fix a bug in consumer logic either.

**Do not apply a single number to every queue.** The right threshold depends on processing cost, backoff strategy, SLA, recovery speed, duplicate risk, and DLQ operations.

## 6. @RabbitListener: Classifying Ack, Reject, and Retry

To **explicitly** observe how the broker counts failures, the demo below uses `ackMode="MANUAL"` and `Channel.basicReject`. On RabbitMQ **4.3+**, `basicReject(tag, true)` is recorded as a failed delivery when returning the message to the queue; this differs significantly from `basicNack`.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import com.rabbitmq.client.Channel;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("local")
public class PaymentPoisonDemoListener {
    private static final Logger log =
            LoggerFactory.getLogger(PaymentPoisonDemoListener.class);

    @RabbitListener(queues = PaymentPoisonTopology.WORK_QUEUE, ackMode = "MANUAL")
    public void consume(Message message, Channel channel) throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String value = new String(message.getBody(), StandardCharsets.UTF_8);
        Object failures = message.getMessageProperties()
                .getHeaders().get("x-delivery-count");
        Object acquired = message.getMessageProperties()
                .getHeaders().get("x-acquired-count");

        log.info("Delivery tag={}, failureCount={}, acquiredCount={}",
                tag, failures, acquired);

        if ("TEST_POISON".equals(value)) {
            // FOR TESTING ONLY: intentionally mark failure and requeue.
            channel.basicReject(tag, true);
            return;
        }

        if ("TEST_INVALID".equals(value)) {
            // Do not retry invalid data: route to DLX/DLQ immediately if configured.
            channel.basicReject(tag, false);
            return;
        }

        // In production, complete business logic and record idempotency before acking.
        channel.basicAck(tag, false);
    }
}
```

This is a **demonstration listener enabled only in the `local` profile**. The `TEST_POISON` branch intentionally creates a tight loop to test the broker delivery limit; **never use immediate requeue like this for transient errors in production**. Keep tests short with a small limit, and verify the DLX/DLQ is ready beforehand.

A demo producer can publish messages via:

```java
rabbitTemplate.convertAndSend(
        PaymentPoisonTopology.MAIN_EXCHANGE,
        PaymentPoisonTopology.MAIN_KEY,
        "TEST_POISON");
```

When a queue is declared with `QueueBuilder.durable(...)` and the producer uses `RabbitTemplate`, publishing through an exchange still follows standard **routing key/binding** rules. Using the quorum queue type does not alter message routing rules.

**Why not just `throw new RuntimeException(...)`?** Letting the listener container settle errors automatically (`AUTO`) can invoke `reject` or `nack` differently depending on Spring AMQP version and configuration. Manual ack ensures the experiment invokes the exact API intended. In real applications, choose `AUTO` or `MANUAL` based on processing requirements and test your error handler behavior; do not mix manual acks with auto retry/ack mechanisms without understanding the boundary.

### Recommended Production Processing Pattern

A production business consumer should:

1. **Validate and classify errors**: schema violations or unrecoverable business rule failures go to the DLQ immediately; recoverable timeouts use bounded retries.
2. **Retry with backoff**: avoid rapid `reject(requeue=true)` loops; consider Spring Retry, broker-supported delayed retries in compatible versions, or TTL/DLX retry queues.
3. **Cap total attempts** at the application layer: once exceeded, record metadata and move to a DLQ or investigation workflow. Do not rely solely on a header whose semantics vary across broker versions.
4. **Ack after business state is safe**: if a DB write succeeds and the process crashes before acking, the message can be redelivered; use `eventId` or a business key for idempotency.
5. **Keep delivery limit as a final safety net**: pair with DLX/DLQ and alerting so failures are never dropped silently.

If using a Spring AMQP listener with `defaultRequeueRejected=false` or throwing `AmqpRejectAndDontRequeueException`, matching failures can be **rejected without requeue and dead-lettered immediately** without waiting for the delivery limit. Conversely, an in-delivery retry interceptor can run business logic several times before the broker considers it a redelivery. Account for both limits separately when planning total execution attempts.

## 7. Hands-On Walkthrough: Proving Delivery Limit with One Message

### 7.1. Preparation

1. Choose RabbitMQ **4.3 or newer** if you want to test the `basic.reject` vs. `basic.nack` difference from section 2 directly; if running 4.0–4.2, cross-check the version table and matching docs.
2. Start the Spring Boot app with `local`, ensuring the user has permissions on vhost `orders_local`, `payments.jobs.qq` exists, and its type is `quorum`.
3. Confirm `payments.dlx` and `payments.jobs.dlq` have the `payments.poison` binding and that policy `delivery-limit=3` is active.
4. Start the demo listener with a low prefetch (e.g., 1) for easier observation. Run only one consumer on the test queue so redelivery counts are easy to follow.

### 7.2. Publish and Observe

Publish `TEST_POISON` to `payments.jobs.exchange` with routing key `payments.execute`. In the application logs, watch `x-delivery-count` and `x-acquired-count` (depending on broker) increment according to your broker version's semantics. On RabbitMQ 4.3+, `basicReject(tag, true)` increments the failed delivery count; once the effective limit is reached, the broker stops redelivering and routes the message to the DLQ if dead-letter routing is working.

Open the RabbitMQ Management UI and verify:

| Check | Expected in the test |
| --- | --- |
| `payments.jobs.qq` has **type quorum** | True; do not judge merely by queue name |
| Effective policy | `delivery-limit=3` and DLX `payments.dlx` |
| Log `x-delivery-count` | May be absent on first delivery; increments on broker-counted failed deliveries |
| Log `x-acquired-count` | Expected only on RabbitMQ 4.3+ where supported |
| Source queue | `TEST_POISON` stops looping once past limit |
| Queue `payments.jobs.dlq` | Holds the failed message, if DLX + binding + permissions are valid |
| Message headers in DLQ | May contain `x-death` and reason metadata related to delivery limit |

Next, publish `TEST_INVALID`. It gets **rejected with `requeue=false`**, typically moving to the DLQ **immediately**, demonstrating that permanent error classification does not have to wait for the broker limit. Finally, publish a normal message, verify the listener acks successfully, and confirm no leftover demo artifacts remain in the source queue.

### 7.3. Comparing `nack` Behavior in RabbitMQ 4.3+

In a **test environment**, temporarily swap `channel.basicReject(tag, true)` for `channel.basicNack(tag, false, true)` solely for payload `TEST_POISON`. On RabbitMQ 4.3+, this operation **does not increment `delivery-count`**, so the message can keep getting redelivered without reaching the delivery limit. Stop the test quickly, restore `basicReject`, and verify the loop stops.

This is why you must test **both the broker and Spring AMQP versions** before upgrading: application code or the listener container can change `nack/reject` behavior, and the delivery limit does not automatically catch every requeue case.

## 8. Dead-Lettering Does Not Mean Zero Data Loss

When a message exceeds the delivery limit and the queue **has no DLX**, RabbitMQ can drop the message. If a DLX exists, yet the target exchange is missing, the routing key has no binding, or the target queue rejects the message, dead-lettering can still fail.

For quorum queues, RabbitMQ supports **at-least-once dead-lettering** as an optional feature, while the default mode is generally **at-most-once**. If your application needs stronger safety for failed messages moving from source queue to DLQ, evaluate at-least-once mode under your broker version's requirements, specifically:

- `dead-letter-strategy = at-least-once`.
- `overflow = reject-publish` instead of `drop-head`.
- Valid `dead-letter-exchange` and binding to the target queue.
- Required feature flags/plugins, resource quotas, and RabbitMQ constraints are met.

At-least-once dead-lettering retains the message in the source queue until confirmed by the target queue, which increases resource usage and can introduce **duplicates at the destination** during forwarding retries. It **does not** guarantee end-to-end business exactly-once processing. If the DLQ fills up or becomes unavailable, failed messages can back up in the source queue and block new message ingestion; enforce limits and alerting. Details: [RabbitMQ – Quorum Queues, Dead Lettering](https://www.rabbitmq.com/docs/quorum-queues#dead-lettering) and [RabbitMQ – Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx).

### Designing an Operable DLQ

Never treat a DLQ as an unmonitored dumping ground. A well-designed DLQ should:

- Capture **eventId**, message source, exception category, timestamp, correlation ID, and dead-letter history if present; avoid logging sensitive personal data.
- Track metrics for message count, growth rate, oldest message age, and alert by severity.
- Have a verification and remediation workflow before **replay**, with rate limiting and deduplication.
- Never auto-route the DLQ endlessly back into the source queue; a retry loop between DLQ and source defeats the safeguard.
- Define operator permissions, retention periods, backups, and cleanup rules for resolved messages.

## 9. Distinguishing Key Limits

| Setting | Where it applies | What it limits | Replaces delivery limit? |
| --- | --- | --- | --- |
| `delivery-limit` | Quorum queue policy | **Failed** deliveries counted by the broker | Is the delivery limit |
| `x-delivery-limit` | Queue declaration argument | Equivalent to delivery limit, but hard to change after creation | Can override policy |
| Spring Retry `maxAttempts` | Client/listener | Logical attempts inside the retry interceptor | **Does not** equal broker delivery count |
| `prefetch` | Consumer | Unacked deliveries issued ahead of time | No; affects how many unacked messages return on consumer crash |
| Message TTL | Queue/publisher/broker | How long a message stays before expiring | No; TTL expiration dead-letters for a different reason |
| Queue length limit | Queue/policy | Number or bytes of messages accepted/retained | No; evicts/rejects messages on overflow |
| `dead-letter-exchange` | Queue/policy | Exchange receiving dead-lettered messages | No; decides **destination** once limit is exceeded |
| `dead-letter-strategy` | Quorum queue policy | Delivery guarantee of the **dead-letter forwarding hop** | No; distinct from the delivery threshold |

**Specifically:** `redelivered=true` indicates the message was redelivered, but does not tell you "how many times code retried it." A consumer can succeed in updating the DB and lose connection before acking, then receive the same message again. Thus, **idempotency** remains mandatory even when quorum queues configure delivery limits and DLQs.

## 10. Troubleshooting Common Issues

| Symptom | Causes to check | Resolution |
| --- | --- | --- |
| Message vanishes after several deliveries | Quorum delivery limit triggered without a valid DLX | Verify effective policy, DLX, binding, permissions, and broker logs |
| Limit set to 3, yet message loops forever | Broker 4.3+ and consumer uses `basic.nack(requeue=true)`; or policy did not match | Check queue type, broker version, actual settle method, and effective policy |
| Header `x-delivery-count` is missing | First delivery, or broker did not count prior return as failed delivery | Inspect `redelivered`, `x-acquired-count` (4.3+), and test controlled rejection |
| Message enters DLQ immediately without hitting limit | Consumer `reject/nack(requeue=false)` or retry recoverer rejecting without requeue | Check error handler and reject/nack behavior |
| DLQ stays empty though source dead-lettered | Wrong dead-letter exchange, routing key, binding, or permissions | Inspect topology in the same vhost and broker logs |
| After consumer crash, many messages are affected at once | Large prefetch causing many unacked deliveries to return | Review prefetch, consumer concurrency, transactions, and task duration |
| Quorum queue fails to declare | Vhost/permissions, incompatible type, cluster issue, or mismatched redeclare | Check `x-queue-type`, `RabbitAdmin`, version, `PRECONDITION_FAILED` |
| DLQ keeps growing | Unresolved systemic failure or schema/logic bug | Alert, group root causes, fix bug, and run controlled replay |
| Broker upgrade changed poison message path | `nack`/delivery-count behavior changed between 4.2 and 4.3 | Pin version in tests, update ack/reject tests, and plan migration |

## 11. Deployment Checklist and Exercises

Before enabling delivery limits on a production queue:

- [ ] Confirmed the actual queue is **quorum**, along with exact RabbitMQ and Spring AMQP versions.
- [ ] Verified effective `delivery-limit` via policy/arguments; aware of the default 20 on RabbitMQ 4.0+.
- [ ] Configured DLX, binding, DLQ, and full permissions; tested a failing message end-to-end.
- [ ] Understand how `basic.reject` and `basic.nack` differ on RabbitMQ 4.3+.
- [ ] Implemented bounded retries with backoff for transient errors and reject without requeue for permanent errors.
- [ ] Made consumers safe against duplicates using `eventId` or a business key for idempotency.
- [ ] Monitored `ready`, `unacked`, redelivery rate, DLQ depth, and error alerts.
- [ ] Established DLQ triage/replay and rollback procedures for policy changes or broker upgrades.
- [ ] Tested a consumer crash at realistic prefetch to observe impact across multiple unacked deliveries.

**Exercise 1 – Updating Policy:** From `delivery-limit=3`, change to 5 via a RabbitMQ policy in test, verify the effective policy updates without modifying the queue's Java bean, and observe when a new poison message dead-letters.

**Exercise 2 – Error Classification:** Publish `TEST_POISON`, `TEST_INVALID`, and `TEST_OK` in sequence. Explain why the first hits the redelivery limit, the second moves to the DLQ immediately, and the last is acked.

**Exercise 3 – 4.2/4.3 Compatibility:** In a controlled test environment, compare `basicReject(tag,true)` and `basicNack(tag,false,true)` on the same queue across relevant RabbitMQ versions. Compare `x-delivery-count`, `x-acquired-count`, and DLQ routing.

**Exercise 4 – Incident Recovery:** Seed a failing message in the DLQ, fix the underlying business cause, then replay **one copy** to the target queue using an operator tool/app with confirmation. Verify no duplicate DB side effects occur if the message had partially executed earlier.

## 12. Reference Documentation

- [RabbitMQ – Quorum Queues, Poison Message Handling](https://www.rabbitmq.com/docs/quorum-queues#poison-message-handling): default delivery limit, RabbitMQ 4.3+ counting, policies, and limit behavior.
- [RabbitMQ – Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter causes, routing rules, and permissions.
- [RabbitMQ – Quorum Queues, At-least-once Dead Lettering](https://www.rabbitmq.com/docs/quorum-queues#dead-lettering): conditions, limitations, and duplicate risks.
- [Spring AMQP – Resilience, Broker Delivery Limits](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): retry/recoverers and how listener containers interact with delivery limits. When applying, select the **documentation version** matching the Spring AMQP managed by your project's Spring Boot version.

**Key takeaway:** Delivery limit is a **RabbitMQ quorum queue** policy protecting against repeated failed deliveries. Since RabbitMQ 4.0, the default threshold is 20; since 4.3, `basic.nack` no longer increments failed delivery count like `basic.reject`. Always verify your broker version and `@RabbitListener` settlement behavior, implement **observable DLX/DLQs**, apply **bounded retries with backoff**, and protect business state with **idempotency**. Only together do these limits build a reliable asynchronous Spring AMQP processing pipeline.
