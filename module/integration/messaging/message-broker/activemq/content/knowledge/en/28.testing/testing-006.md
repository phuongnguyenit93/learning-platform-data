# Testing Redelivery, DLQ, TTL, and Scheduled Message Delivery

> **Chapter:** Testing  
> **Scope:** ActiveMQ Classic and Artemis via Java/JMS; testing failed delivery, dead-letter queues, expiration, and scheduled delivery. Examples use Jakarta Messaging where supported by clients; applications using `javax.jms` must choose compatible dependencies/imports.  
> **Goal:** Build repeatable tests proving that messages are redelivered after rollback, routed to the DLQ after a finite number of failures, expire per TTL, and are dispatched only after the scheduled time; distinguish Classic client-side policies from Artemis broker-side policies; and verify redrive without duplicating side effects.

## 1. Four Mechanisms with Different Timing and Meanings

A message can be sent successfully yet fail in the consumer, be redelivered after rollback, be moved to a DLQ, expire before a consumer receives it, or be held until a future timestamp. These are **distinct states**; tests must establish the exact conditions that trigger each one.

| Mechanism | Trigger condition | Who decides? | Outcome |
|---|---|---|---|
| **Redelivery** | Consumer fails to complete delivery: rollback/recover or failed transaction | JMS transaction/acknowledgment and provider policy | Message may be delivered again after a delay |
| **DLQ** | Delivery failures exceed threshold or poison message is rejected | Broker/provider and client policy depending on product | Message is routed to a destination reserved for investigation |
| **TTL / expiration** | Message time-to-live has elapsed | Producer sets TTL; broker checks expiration | Message is no longer eligible for normal dispatch; may go to an expiry destination |
| **Scheduled delivery** | Future delivery time has not yet arrived | Producer schedules; broker scheduler | Message waits and becomes eligible for dispatch only at or after the scheduled time |

**Redelivery is not scheduled delivery:** redelivery is a retry after a failed processing attempt; scheduled delivery is an intentionally delayed initial delivery. **TTL is not a redelivery limit:** TTL bounds message age by wall-clock time, whereas delivery attempts bound the number of failed processing attempts.

```mermaid
flowchart TD
    S["Producer sends message"] --> T{"Has scheduled time?"}
    T -->|"Yes"| W["Broker holds until scheduled time"]
    T -->|"No"| D["Message eligible for dispatch"]
    W --> D
    D --> C["Consumer receives"]
    C --> P{"Processing + JMS commit succeed?"}
    P -->|"Yes"| ACK["Complete delivery"]
    P -->|"No: rollback"| R{"Attempts left and not expired?"}
    R -->|"Yes"| WAIT["Redelivery delay / retry"]
    WAIT --> D
    R -->|"No"| DLQ["Dead-letter destination"]
    D --> EXP{"TTL expired before dispatch?"}
    EXP -->|"Yes"| X["Expiry handling / discard"]
```

This diagram is a conceptual testing model; internal details vary by broker. Expired messages can be routed to an **expiry address/queue** if configured, whereas poison messages exceeding delivery attempts go to a **DLQ**. Do not conflate these two queue types.

## 2. Preparing a Reproducible Test Fixture

Use a dedicated test broker and pre-provisioned queues. Each test run should use its own destination or `eventId` so leftover messages from prior runs do not skew results.

A fixture should record:

- Broker and client versions, protocol, and JMS namespace (`jakarta.jms` or `javax.jms`).
- Source destination, DLQ, expiry destination, and routing type (Queue/Anycast).
- Delivery mode, transaction mode, and active redelivery policy.
- `eventId`, `JMSMessageID`, `JMSCorrelationID`, `JMSRedelivered`, and `JMSXDeliveryCount` if supported by the provider.
- Send timestamp, expected delivery timestamp, TTL, receive counts, and rollback/commit timestamps.
- Message counts on the source queue, DLQ, and expiry queue before/after the test.

**Never reuse the same test queue without cleaning state.** DLQ messages from an earlier test can make the next run falsely assume the broker just dead-lettered the new message.

### 2.1. Using Transactions to Induce Intentional Failures

With a transacted consumer, calling `Session.rollback()` after receiving a message triggers redelivery eligibility. If a listener merely logs an exception and returns normally, the container may commit and the message will not be redelivered.

```java
import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.Message;
import jakarta.jms.MessageConsumer;
import jakarta.jms.Queue;
import jakarta.jms.Session;

public final class RedeliveryProbe {

    public static void rollbackThenCommit(ConnectionFactory factory)
            throws Exception {
        try (Connection connection = factory.createConnection()) {
            Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue("orders.retry.test");
                MessageConsumer consumer = session.createConsumer(queue);
                try {
                    connection.start();

                    Message first = consumer.receive(5_000L);
                    if (first == null) {
                        throw new AssertionError("First delivery missing");
                    }

                    System.out.println(
                        "first: redelivered=" + first.getJMSRedelivered()
                        + ", deliveryCount=" + deliveryCount(first));

                    session.rollback(); // Simulate processing failure.

                    Message second = consumer.receive(10_000L);
                    if (second == null) {
                        throw new AssertionError("Redelivery missing");
                    }
                    if (!second.getJMSRedelivered()) {
                        throw new AssertionError(
                            "Expected JMSRedelivered=true");
                    }

                    System.out.println(
                        "second: redelivered=" + second.getJMSRedelivered()
                        + ", deliveryCount=" + deliveryCount(second));

                    session.commit(); // Simulate subsequent attempt succeeding.
                } finally {
                    consumer.close();
                }
            } finally {
                session.close();
            }
        }
    }

    private static int deliveryCount(Message message) throws Exception {
        return message.propertyExists("JMSXDeliveryCount")
            ? message.getIntProperty("JMSXDeliveryCount")
            : -1;
    }
}
```

This is a synchronous probe, not a complete test for every broker. `JMSRedelivered` is the JMS flag indicating the message was previously delivered; `JMSXDeliveryCount` depends on provider/version and may be absent. Do not fail a test merely because an extension property is unsupported.

### 2.2. Choosing a Single Transaction Owner

- With `Session.SESSION_TRANSACTED`, the test explicitly calls `commit()` or `rollback()` on the Session.
- With Spring `@JmsListener`, let the listener container manage the transaction; never call `Session.commit()` manually inside the callback.
- With JTA/XA, the transaction manager coordinates the global transaction; tests must inspect that transaction manager and recovery log.
- Do not mix `CLIENT_ACKNOWLEDGE` with a container-managed local transaction.

## 3. Redelivery: Measuring Both Attempt Count and Wait Interval

A minimal redelivery test must prove three things:

1. The consumer receives the message on the first delivery.
2. The consumer rolls back or processing fails so the transaction does not commit.
3. The broker/client redelivers the message, and a later attempt can commit successfully.

Seeing a listener log an exception is not enough. You must observe `JMSRedelivered`, delivery count if available, queue state, and transaction outcome.

### 3.1. Delay and Backoff

A retry policy typically includes:

- **Initial delay:** wait interval before the first redelivery.
- **Redelivery delay:** base wait interval between attempts.
- **Multiplier:** factor increasing delay as failures accumulate.
- **Maximum delay:** upper cap so retries do not grow unbounded.
- **Maximum attempts:** threshold before dead-lettering or poison acknowledgment.

Illustrative backoff model:

\[
d_n = \min(d_{\max}, d_0 \times m^{n-1})
\]

Where `d0` is the base delay, `m` is the multiplier, and `n` is the redelivery index. Brokers may apply jitter or different counting semantics; **measure actual timestamps** instead of asserting millisecond-exact formulas.

### 3.2. Do Not Use `Thread.sleep()` Inside a Listener to Simulate Retry

`Thread.sleep()` blocks the worker thread and holds the Session/consumer open longer. It is neither a substitute for broker redelivery delay nor does it roll back the transaction. To test delay, configure the provider/broker policy and measure elapsed time from rollback to the next receive.

## 4. ActiveMQ Classic: Redelivery Policy Lives on the Client

In ActiveMQ Classic, `RedeliveryPolicy` is typically configured on the **client connection factory**. When a transacted Session rolls back, the client/provider applies the redelivery policy; once the limit is exceeded, the client can send a **Poison ACK** so the broker dead-letters the message.

```java
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.RedeliveryPolicy;

ActiveMQConnectionFactory factory =
    new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");

RedeliveryPolicy policy = factory.getRedeliveryPolicy();
policy.setInitialRedeliveryDelay(1_000L);
policy.setRedeliveryDelay(2_000L);
policy.setUseExponentialBackOff(true);
policy.setBackOffMultiplier(2.0);
policy.setMaximumRedeliveryDelay(30_000L);
policy.setMaximumRedeliveries(4);
```

This configuration illustrates exponential delay growth and a redelivery cap. `maximumRedeliveries` is the number of **redeliveries** after the initial delivery under Classic semantics; when testing, record total observed callbacks and cross-check against your broker/client version. Never infer total attempts solely from the parameter name.

**Compatibility note:** this snippet uses the Classic client API. Spring Boot 3/Jakarta applications must choose a Classic client supporting the `jakarta.jms` namespace; legacy `javax.jms` clients cannot be mixed directly with `jakarta.jms.ConnectionFactory`.

### 4.1. Classic DLQ: Shared or Individual Destination?

Classic defaults to a shared dead-letter destination `ActiveMQ.DLQ` unless configured otherwise. To separate DLQs by source queue, configure an individual strategy:

```xml
<!-- Fragment inside activemq.xml for ActiveMQ Classic -->
<destinationPolicy>
  <policyMap>
    <policyEntries>
      <policyEntry queue=">">
        <deadLetterStrategy>
          <individualDeadLetterStrategy
              queuePrefix="DLQ."
              useQueueForQueueMessages="true"
              processExpired="false"/>
        </deadLetterStrategy>
      </policyEntry>
    </policyEntries>
  </policyMap>
</destinationPolicy>
```

For queue `orders.retry.test`, the corresponding DLQ uses the prefix, e.g., `DLQ.orders.retry.test`. `processExpired="false"` explicitly keeps expired messages out of this poison-message DLQ strategy. Sending expired messages to the DLQ is a separate decision whose operational impact must be tested.

- **Shared DLQ:** easier centralized monitoring, but requires metadata to identify the origin queue.
- **Individual DLQ:** easier per-queue authorization and redrive, at the cost of more destinations.
- **Expired messages:** are not by default failed-delivery poison messages; design a dedicated expiry path or enable expired handling deliberately.

### 4.2. Classic Scheduler Must Be Enabled

In the root `<broker>` element of `activemq.xml`, enable the scheduler:

```xml
<broker brokerName="classic-test"
        persistent="true"
        schedulerSupport="true">
    <!-- transportConnectors, persistenceAdapter, plugins... -->
</broker>
```

Do not place `schedulerSupport` inside `policyEntry`; it is a broker-level attribute. Classic's scheduler stores schedule state in its persistence store, so test persistence/restarts if workloads rely on scheduled delivery.

### 4.3. Classic Scheduled Messages

Classic uses properties defined in `org.apache.activemq.ScheduledMessage`. Example delaying a message by 5 seconds:

```java
import org.apache.activemq.ScheduledMessage;

jakarta.jms.TextMessage message =
    session.createTextMessage("retry-after-maintenance");

message.setStringProperty("eventId", "evt-classic-42");
message.setLongProperty(
    ScheduledMessage.AMQ_SCHEDULED_DELAY, 5_000L);

producer.send(message);
```

`AMQ_SCHEDULED_DELAY` is a Classic-specific extension, not a standard JMS header. Classic also supports other scheduler properties such as period/repeat/cron; use them only after verifying the broker version, scheduler configuration, and each property's exact semantics.

## 5. Artemis: Redelivery and DLQ Are Configured at the Broker

Artemis applies policies via address settings. Example fragment inside `<core>` of `broker.xml`:

```xml
<address-settings>
    <address-setting match="orders.#">
        <redelivery-delay>1000</redelivery-delay>
        <redelivery-delay-multiplier>2.0</redelivery-delay-multiplier>
        <max-redelivery-delay>30000</max-redelivery-delay>
        <max-delivery-attempts>4</max-delivery-attempts>
        <dead-letter-address>DLQ</dead-letter-address>
        <expiry-address>ExpiryQueue</expiry-address>
        <expiry-delay>60000</expiry-delay>
    </address-setting>
</address-settings>

<addresses>
    <address name="orders.retry.test">
        <anycast>
            <queue name="orders.retry.test" durable="true"/>
        </anycast>
    </address>

    <address name="DLQ">
        <anycast>
            <queue name="DLQ" durable="true"/>
        </anycast>
    </address>

    <address name="ExpiryQueue">
        <anycast>
            <queue name="ExpiryQueue" durable="true"/>
        </anycast>
    </address>
</addresses>
```

These fragments belong in the existing `broker.xml`; merge them into the proper elements without creating duplicate `<address-settings>` or `<addresses>` blocks.

- `redelivery-delay`: base delay before redelivery.
- `redelivery-delay-multiplier`: scales delay across failure attempts.
- `max-redelivery-delay`: caps delay at an upper bound.
- `max-delivery-attempts`: limit on delivery attempts before dead-letter handling; set an explicit value rather than relying on defaults.
- `dead-letter-address`: address receiving messages exceeding the threshold.
- `expiry-address`: address receiving expired messages.
- `expiry-delay`: default expiration for messages lacking their own expiration; do not use it to override producer TTL when a message already sets expiration.

`match="orders.#"` is an **address-settings** wildcard, distinct from `<cluster-connection><address>...</address>` in Artemis cluster connections. Verify the exact address name to ensure the policy matches your test queue.

### 5.1. Distinguishing DLQ and Expiry Queue in Artemis

- Messages rolled back beyond max delivery attempts go to `dead-letter-address`.
- Messages exceeding `JMSExpiration` follow the expiry policy; if `expiry-address` is configured, the broker can route them to the expiry destination.
- The two destinations can have separate monitoring, permissions, and retention.
- If expiry/DLQ queues are not pre-provisioned and auto-create is disabled, address configuration must match how the broker handles those destinations; never assume auto-creating queues always succeeds.

### 5.2. Artemis Scheduled Delivery

Artemis uses the provider-specific property `_AMQ_SCHED_DELIVERY` holding an **absolute timestamp in epoch milliseconds**:

```java
long dueAt = System.currentTimeMillis() + 5_000L;

jakarta.jms.TextMessage message =
    session.createTextMessage("deliver-after-maintenance");

message.setStringProperty("eventId", "evt-artemis-42");
message.setLongProperty("_AMQ_SCHED_DELIVERY", dueAt);

producer.send(message);
```

`_AMQ_SCHED_DELIVERY` is not a JMS standard header. Because the value is an absolute timestamp, producer and broker clocks must be synchronized; clock skew causes scheduled messages to arrive early or late. Use NTP/chrony or platform time synchronization and verify using observed timestamps.

**Do not use Classic's `AMQ_SCHEDULED_DELAY` with Artemis**; the two providers have different extensions and semantics.

## 6. TTL: Messages Expire Based on Send Time

The JMS producer API accepts TTL in **milliseconds**. Example sending a persistent message with a 10-second TTL:

```java
import jakarta.jms.DeliveryMode;
import jakarta.jms.Message;

long ttlMs = 10_000L;

producer.send(
    message,
    DeliveryMode.PERSISTENT,
    Message.DEFAULT_PRIORITY,
    ttlMs
);
```

The provider calculates `JMSExpiration` from the send time and TTL. Applications read `getJMSExpiration()`; never set this header directly with `setJMSExpiration()` because it is provider-managed.

- A TTL of `0` means **does not expire** under the JMS producer API.
- Positive TTL values are measured in milliseconds.
- Once expired, a message is no longer eligible for normal dispatch.
- The exact instant the broker scans/moves expired messages may not align to the exact expiration millisecond.
- Expiry handling depends on broker config; check the expiry queue and metrics rather than merely waiting for consumer `receive()` to return `null`.

### 6.1. TTL Differs from `expiry-delay`

- **Producer TTL:** lifetime of a specific message, which can vary per message.
- **Artemis `expiry-delay`:** broker default expiration applied to messages that lack an explicit expiration.
- **Classic:** dead-letter strategy has a `processExpired` option; that is not an Artemis-equivalent expiry address.
- **Scheduled delivery:** sets when a message becomes eligible for delivery, without automatically extending TTL.

For instance, if a message is scheduled 30 seconds in the future with a 10-second TTL, it can expire **before its dispatch time arrives**. This is an important test to catch confusion between scheduled delay and time-to-live.

### 6.2. Per-Message TTL Instead of Mutating a Shared Producer

You can invoke the `send(message, deliveryMode, priority, timeToLive)` overload per message. `producer.setTimeToLive(...)` sets the default TTL for sends on that producer; because producers may be cached/reused, avoid mutating shared producer TTL across threads.

For concurrent business flows, build send options per message or use the per-send overload so message A's TTL never leaks onto message B.

## 7. Scheduled Delivery: Scheduling Initial Delivery, Not Retries

Scheduled delivery is useful for:

- Sending payment reminders after a delay.
- Scheduling retries at a defined business interval.
- Holding messages until business hours or after a maintenance window.
- Delaying workflow messages with deadlines.

Do not use the scheduler as your sole mechanism for transient-error retries. Retries after rollback should use redelivery policies so the broker tracks that the current delivery is unfinished. If a listener commits and the application sends a brand-new delayed message, that is **a new business message**, not a redelivery of the old one.

### 7.1. Classic and Artemis Have Different Representations

| Broker | Enable/configure | Scheduling mechanism |
|---|---|---|
| ActiveMQ Classic | `schedulerSupport="true"` on broker | `ScheduledMessage.AMQ_SCHEDULED_DELAY` (delay in milliseconds) |
| Artemis | Built-in scheduler per broker/version; check persistence and address | `_AMQ_SCHED_DELIVERY` (absolute epoch milliseconds) |

Even though both use JMS message properties, those properties are **provider extensions**, not portable across the two brokers. If the application requires portability, wrap scheduling in a provider-specific adapter or manage release times via an application scheduler/outbox.

### 7.2. Scheduled Time and Clocks

Artemis `_AMQ_SCHED_DELIVERY` uses epoch milliseconds. If the producer host's clock is 2 minutes ahead of the broker, messages may be considered due earlier than intended. Log `scheduledAt`, `dueAt`, `publishedAt`, and `receivedAt` to diagnose clock skew.

Do not use `Thread.sleep()` in tests to assert exact delivery timing; use deadlines, polling, and tolerances. In slow CI environments, choose delays large enough to distinguish before/after the due time clearly.

## 8. Testing Redelivery with Finite Attempts

A complete test must verify:

1. The message is received on the first delivery.
2. The consumer rolls back consecutively for the designed number of attempts.
3. The message is not lost while waiting between retries.
4. Once the threshold is crossed, the message moves to the DLQ.
5. The DLQ message preserves required business metadata.
6. Redriving after fixing the fault does not cause duplicate side effects.

### 8.1. Inspecting the DLQ After Exceeding the Threshold

The probe below shows how to inspect the DLQ; the number of rollbacks must match the Classic client or Artemis broker configuration under test:

```java
import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.MessageConsumer;
import jakarta.jms.Queue;
import jakarta.jms.Session;

public final class DlqProbe {

    public static void assertMessageInDlq(
            ConnectionFactory factory,
            String dlqName,
            String expectedEventId) throws Exception {

        try (Connection connection = factory.createConnection()) {
            Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
            try {
                Queue dlq = session.createQueue(dlqName);
                MessageConsumer consumer = session.createConsumer(dlq);
                try {
                    connection.start();
                    jakarta.jms.Message message =
                        consumer.receive(10_000L);

                    if (message == null) {
                        throw new AssertionError("Expected DLQ message");
                    }

                    String actualEventId =
                        message.getStringProperty("eventId");
                    if (!expectedEventId.equals(actualEventId)) {
                        throw new AssertionError(
                            "Unexpected eventId: " + actualEventId);
                    }

                    session.commit();
                } finally {
                    consumer.close();
                }
            } finally {
                session.close();
            }
        }
    }
}
```

Classic individual DLQ in Section 4 uses a name like `DLQ.orders.retry.test`; the Artemis example in Section 5 uses the queue `DLQ`. Never hard-code a single DLQ name across both brokers.

### 8.2. Delivery Count Is Not a Business Contract

`JMSRedelivered` is a helpful flag; `JMSXDeliveryCount` can expose delivery counts per provider. However:

- A message can be manually re-sent as a new message, changing provider ID/delivery count.
- A transaction rollback can increment the delivery count on the next receive.
- DLQ redrive can start a new delivery lineage.
- Broker/client versions may update extension properties differently.

Any required business retry budget must be recorded explicitly in application metadata/audit logs rather than relying solely on `JMSXDeliveryCount`.

## 9. Redriving from the DLQ Without Losing Messages on ACK

Redrive is a risky operation: an operator takes messages out of the DLQ and sends them back to the original destination after fixing the root cause. A safer pattern within the **same broker and same JMS transacted Session** is:

1. Receive the message from the DLQ.
2. Construct a new message for the original destination.
3. Copy an **allowlist** of required application properties.
4. Preserve `eventId` so the consumer deduplicates, generate a `redriveId`, and increment `redriveAttempt`.
5. Send the new message.
6. Commit the transaction so consuming from the DLQ and re-sending complete together.

Example using `TextMessage` and an operator-verified original destination:

```java
import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.MessageConsumer;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;

import java.util.UUID;

public final class DlqRedriver {

    public static void redriveOne(
            ConnectionFactory factory,
            String dlqName,
            String originalQueueName) throws Exception {

        try (Connection connection = factory.createConnection()) {
            Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
            try {
                Queue dlq = session.createQueue(dlqName);
                Queue target = session.createQueue(originalQueueName);

                MessageConsumer consumer = session.createConsumer(dlq);
                MessageProducer producer = session.createProducer(target);
                try {
                    connection.start();
                    TextMessage dead = (TextMessage) consumer.receive(5_000L);
                    if (dead == null) {
                        return;
                    }

                    TextMessage replay =
                        session.createTextMessage(dead.getText());

                    String eventId = dead.getStringProperty("eventId");
                    if (eventId != null) {
                        replay.setStringProperty("eventId", eventId);
                    }

                    String correlationId = dead.getJMSCorrelationID();
                    if (correlationId != null) {
                        replay.setJMSCorrelationID(correlationId);
                    }

                    replay.setStringProperty(
                        "redriveId", UUID.randomUUID().toString());
                    replay.setIntProperty("redriveAttempt", 1);

                    // Do not copy JMSMessageID/JMSExpiration:
                    // provider assigns a new message ID, TTL must be re-evaluated.
                    producer.send(replay);
                    session.commit();
                } catch (Exception failure) {
                    try {
                        session.rollback();
                    } catch (Exception rollbackFailure) {
                        failure.addSuppressed(rollbackFailure);
                    }
                    throw failure;
                } finally {
                    producer.close();
                    consumer.close();
                }
            } finally {
                session.close();
            }
        }
    }
}
```

Within a single local JMS transaction on the same broker, receiving from the DLQ and sending to the target queue can commit/roll back together. If the send fails before commit, rollback keeps the DLQ message intact; if the commit response is lost, the outcome can be uncertain, so the target consumer still needs idempotency via `eventId`.

**Limitations:** this example handles `TextMessage` only, relies on an operator-supplied destination, and resets TTL to default policy. For `BytesMessage`, `MapMessage`, `ObjectMessage`, or provider-specific messages, implement corresponding converters/allowlists. Never blindly copy all properties, especially internal scheduling, delivery, routing, or expiration properties.

### 9.1. Redrive Must Require Approval and Rate Limits

Do not blindly auto-redrive the entire DLQ every few seconds: poison messages will bounce back into the source queue and return straight to the DLQ, creating a tight loop. A runbook should require:

- Root cause confirmed fixed.
- Original destination and schema/version verified.
- Batch size and rate limits enforced.
- `redriveId`, operator, timestamp, and reason audited.
- `eventId` preserved to prevent duplicate side effects.
- Messages that continue failing are held or routed to quarantine rather than looping indefinitely.

## 10. Testing TTL and Expiry

### 10.1. Sending a Short-TTL Message

```java
jakarta.jms.TextMessage expiring =
    session.createTextMessage("temporary-status");

expiring.setStringProperty("eventId", "evt-ttl-1");

producer.send(
    expiring,
    jakarta.jms.DeliveryMode.PERSISTENT,
    jakarta.jms.Message.DEFAULT_PRIORITY,
    2_000L
);
```

Leave the consumer **stopped** until the TTL elapses. Then:

- The source queue must not dispatch the expired message.
- If Artemis `expiry-address` is configured, inspect the message in the expiry queue.
- With Classic, check the configured `processExpired` policy; if false, expired messages may be discarded rather than routed to the DLQ.
- Record `JMSExpiration` before/after if the message API exposes it; never modify that header directly.

### 10.2. Measuring TTL by Deadline Instead of Exact Sleep

CI can pause, and broker expiry scanners run on periodic intervals. Never assert that a message disappears at exactly `2_000 ms`. Testing procedure:

1. Record `sentAtNanos`/wall-clock time and the sent TTL.
2. Wait past the expiration deadline with generous tolerance.
3. Poll the source/expiry destinations within a bounded window.
4. Assert the message is not dispatched from the source.
5. Assert expiry routing if policy requires it.
6. If it does not appear in the expiry queue, inspect broker expiry scan intervals, address settings, queue auto-create, and logs before assuming message loss.

### 10.3. Scheduled Messages Can Expire Before Due Time

For example, send a message scheduled 5 seconds ahead with a 2-second TTL. Expected: the message expires before the scheduled delivery time arrives; the consumer receives no normal delivery. This test cleanly separates **message lifetime** from **dispatch eligibility time**.

## 11. Testing Scheduled Delivery

### 11.1. Artemis: Epoch Milliseconds Timestamp

```java
long delayMs = 3_000L;
long dueAt = System.currentTimeMillis() + delayMs;

jakarta.jms.TextMessage scheduled =
    session.createTextMessage("run-after-window");
scheduled.setStringProperty("eventId", "evt-schedule-artemis");
scheduled.setLongProperty("_AMQ_SCHED_DELIVERY", dueAt);

producer.send(scheduled);
```

The consumer can start before the send; `receive(500)` must time out before due time if the timing window is wide enough, and `receive(...)` after due time receives the message. Measure the receive timestamp and compare against `dueAt` within tolerance.

### 11.2. Classic: Relative Delay

```java
import org.apache.activemq.ScheduledMessage;

jakarta.jms.TextMessage scheduled =
    session.createTextMessage("run-after-window");
scheduled.setStringProperty("eventId", "evt-schedule-classic");
scheduled.setLongProperty(
    ScheduledMessage.AMQ_SCHEDULED_DELAY, 3_000L);

producer.send(scheduled);
```

The Classic broker must enable `schedulerSupport="true"`. This is a Classic extension property; tests must not send it to Artemis expecting the same meaning.

### 11.3. Pass Criteria for Scheduled Delivery

- The message does not appear before the scheduled time, within defined tolerance.
- The message is received after the scheduled time while consumer and broker are running.
- `eventId` and required application properties remain intact.
- TTL does not expire before the due time.
- Across a broker restart, behavior matches the persistence/scheduler semantics of the chosen version and configuration.

Do not demand exact millisecond precision; measure actual latency and set realistic SLAs for scheduled dispatch.

## 12. Test Matrix: Each Broker/Provider Needs Separate Expected Results

| Test | Trigger | Classic | Artemis | Evidence |
|---|---|---|---|---|
| Redelivery | Transacted Session rollback | Client `RedeliveryPolicy` | Broker `address-settings` | `JMSRedelivered`, delivery count if available |
| Retry delay | Consecutive rollbacks | Initial/fixed/exponential client delay | `redelivery-delay` + multiplier/cap | Timestamps of each receive |
| Exhausted attempts | Exceed redelivery threshold | Client Poison ACK then broker DLQ strategy | `max-delivery-attempts` and `dead-letter-address` | Message in DLQ with exact `eventId` |
| Expiration | TTL elapses | Configured expired-message/DLQ policy | `expiry-address` if configured | Source queue and expiry queue |
| Scheduled | Delay/due time | `schedulerSupport` + `AMQ_SCHEDULED_DELAY` | `_AMQ_SCHED_DELIVERY` | Not received before due time |
| Schedule + TTL | TTL smaller than schedule delay | Expires before dispatch | Expires before dispatch | No normal delivery |
| Redrive | Receive DLQ + send source | Same transacted Session/broker | Same transacted Session/broker | Atomic commit, `eventId` preserved |
| Restart | Broker restarts with scheduled/pending | Per persistence/scheduler store | Per persistence/scheduled state | Event inventory after recovery |

### 12.1. Detailed Result Matrix

| Case | Source queue | DLQ | Expiry queue | Delivery count | Event ID | Result |
|---|---:|---:|---:|---:|---|---|
| Rollback then commit | | | | | `evt-redeliver-1` | |
| Retry limit exceeded | | | | | `evt-poison-1` | |
| TTL expired, expiry enabled | | | | | `evt-ttl-1` | |
| TTL expired, expiry disabled | | | | | `evt-ttl-2` | |
| Scheduled before due time | | | | | `evt-sched-1` | |
| Scheduled after due time | | | | | `evt-sched-1` | |
| Schedule > TTL | | | | | `evt-sched-ttl-1` | |
| DLQ redrive | | | | | `evt-redrive-1` | |

When comparing Classic and Artemis, run the **same business scenario** using provider-specific configurations; never force both brokers to match identical internal delivery counts or exact retry timings.

## 13. Testing Pitfalls That Lead to False Conclusions

| Symptom | Possible cause | Resolution |
|---|---|---|
| Rollback shows no redelivery | Non-transacted session, swallowed exception, or auto-ack already finished | Inspect transaction owner and ack mode |
| Message enters DLQ after one receive | Small attempts policy, client Poison ACK, or other rejection | Read broker/client logs and count semantics |
| Retry delay differs from configured value | Confusing Classic client policy with Artemis broker policy; backoff/jitter | Identify provider, measure actual timestamps |
| Classic redelivers but skips DLQ | DLQ strategy does not match queue or client did not send Poison ACK per policy | Check destination policy and client factory |
| Artemis rolls back endlessly | `max-delivery-attempts` does not match address or DLQ address missing | Check `match`, address, and queue provisioning |
| Expired messages appear in DLQ | Classic `processExpired=true` or another policy | Separate expected expiry handling from poison handling |
| TTL test passes/fails flakily | Asserting exact millisecond, broker expiry scan hasn't run yet | Use deadline/polling and tolerance |
| Scheduled message arrives immediately | Classic scheduler disabled/wrong extension or due time in the past | Check broker scheduler and property |
| Artemis schedule off by minutes | Producer/broker clock skew or wrong epoch unit | Sync clocks, use milliseconds |
| Scheduled message never appears | Missing queue/consumer, scheduler state/persistence, wrong property | Check broker logs and destination |
| DLQ redrive creates duplicates | New event ID or consume/send not in the same transaction | Keep `eventId`, transacted Session, and DB unique key |
| Redrive loses messages on failure | DLQ ACKed before send/commit succeeded | Consume + send in one local JMS transaction |
| `JMSXDeliveryCount` missing | Provider/version does not supply extension | Use `JMSRedelivered`, logs, and broker metrics |
| Consumer receives message after TTL | Received before expiration; wrong test clock/timing | Compare expiration timestamp with receive time |
| DLQ mixes multiple queues together | Shared DLQ strategy | Store original destination or use individual DLQs |
| Test affected by old messages | Queue not isolated/cleaned | Unique destination/`eventId` and check depth before test |

## 14. Operational Checklist and References

### Checklist

- [ ] Consumer tests use intentional transaction/ack modes; rollbacks actually execute.
- [ ] First deliveries and redeliveries are distinguished via `JMSRedelivered`, delivery counts if available, and logs.
- [ ] Classic `RedeliveryPolicy` is configured on the right client factory; Artemis `address-settings` on the right broker address.
- [ ] Delay, multiplier, maximum delay, and maximum attempts have explicit values.
- [ ] Poison messages exceeding thresholds are routed to a provisioned, monitored DLQ.
- [ ] Expired messages have an explicit policy: expiry address, discard, or Classic `processExpired` as decided.
- [ ] TTL is set via the JMS send API in milliseconds; never edit `JMSExpiration` directly.
- [ ] Scheduled delivery uses the right provider extension and scheduler config.
- [ ] Schedule time > TTL is tested to verify expiration occurs before dispatch.
- [ ] Timing tests use deadlines/polling/tolerances rather than relying on an exact `Thread.sleep()`.
- [ ] DLQ redrives enforce auditing, batch/rate limits, property allowlists, and preserve `eventId`.
- [ ] Receiving from the DLQ and re-sending to the source happen in the same JMS transaction when supported on the same broker.
- [ ] Consumers are idempotent to tolerate duplicates/unknown commit outcomes.
- [ ] Restart/persistence tests cover scheduled and pending messages when workloads require it.
- [ ] Metrics separate retries, DLQ, expiry, scheduled backlog, and oldest message age.
- [ ] Classic and Artemis are tested under separate configs/provider versions; never mix extensions.

### References

1. [ActiveMQ Classic — Message Redelivery and DLQ Handling](https://activemq.apache.org/components/classic/documentation/message-redelivery-and-dlq-handling): `RedeliveryPolicy`, Poison ACK, shared/individual dead-letter strategies.
2. [ActiveMQ Classic — Scheduler](https://activemq.apache.org/components/classic/documentation/delay-and-schedule-message-delivery): `schedulerSupport` and `AMQ_SCHEDULED_DELAY`/scheduled properties.
3. [ActiveMQ Artemis — Undelivered Messages](https://artemis.apache.org/components/artemis/documentation/latest/undelivered-messages.html): redelivery delay, max attempts, and dead-letter addresses.
4. [ActiveMQ Artemis — Message Expiry](https://artemis.apache.org/components/artemis/documentation/latest/message-expiry.html): expiry addresses, expiry delay, and expired-message handling.
5. [ActiveMQ Artemis — Scheduled Messages](https://artemis.apache.org/components/artemis/documentation/latest/scheduled-messages.html): `_AMQ_SCHED_DELIVERY` and scheduled dispatch.
6. [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/3.1/): delivery modes, time-to-live, expiration headers, transacted Sessions, acknowledgment, and JMS headers.

> **Takeaway:** Rollback makes a message eligible for **redelivery**; exhausting retry policies leads to the **DLQ**; TTL elapsing triggers **expiration**; scheduled properties set the **dispatch time**. Classic typically drives redelivery via client `RedeliveryPolicy` and Poison ACK, whereas Artemis applies `address-settings` on the broker. Reliable tests separate these clocks, use transacted Sessions and dedicated destinations, measure timestamps with tolerance, and preserve a stable `eventId` across retries/redrives so business consumers never produce duplicate side effects.
