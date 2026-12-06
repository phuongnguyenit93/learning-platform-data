# Classic Client Redelivery Policy and Broker Redelivery Plugin

> **Chapter:** Redelivery and DLQ  
> **Scope:** Apache ActiveMQ **Classic** with JMS/OpenWire; distinguishing Java client `RedeliveryPolicy` from broker-installed `RedeliveryPlugin`. Includes a brief comparison with Artemis to prevent misapplying configuration.  
> **Goal:** Accurately explain when retries are still coordinated by the client, when the broker proactively schedules a resend, and when a message finally goes to the DLQ; configure, write a Java consumer, and test both layers.

## 1. One Poison Message, Two Very Different Retry Policies

Queue `orders.process` contains message `evt-42`. A consumer receives the message, calls the database, and hits a transient error. The developer sets `maximumRedeliveries=2` on the ActiveMQ Classic client; the administrator sets `maximumRedeliveries=3` in the broker `RedeliveryPlugin`.

Thinking "these two numbers add up to five attempts" leads to miscalculation. **The two policies trigger at two different boundaries**, and not every `rollback()` is scheduled by the broker plugin.

- **Client `RedeliveryPolicy`:** governs how the Classic JMS client handles **redelivering to the consumer** after rollback/recover and when a message is considered poison. When the limit is exceeded, the client sends a **Poison ACK** to the broker.
- **Broker `RedeliveryPlugin`:** intercepts the processing path for **messages about to be sent to the DLQ**. If a matching rule exists, the plugin uses the **broker scheduler** to resend the message to the **original destination** after a delay, instead of moving it straight to the DLQ.
- **Dead-letter strategy:** when the plugin does not apply or its configured limit is exhausted, the broker proceeds with normal DLQ handling (if the fallback options are enabled).

```mermaid
flowchart TD
    Q["Queue orders.process"] --> C["Classic JMS consumer"]
    C --> OK{"Processing succeeded?"}
    OK -->|Yes| ACK["session.commit / acknowledge"]
    OK -->|No| RB["session.rollback / recover"]
    RB --> CP{"Client redeliveries remaining?"}
    CP -->|Yes| CD["Client-side redelivery<br/>delay/backoff per RedeliveryPolicy"]
    CD --> C
    CP -->|Exhausted| POISON["Poison ACK to broker"]
    POISON --> BP{"Broker RedeliveryPlugin<br/>has policy and retries left?"}
    BP -->|Yes| SCH["Broker scheduler<br/>wait delay then resend"]
    SCH --> Q
    BP -->|No| DLQ["Dead-letter strategy<br/>route to DLQ or handle per policy"]
```

**Keep in mind:** the plugin is not a callback invoked on every consumer `rollback()`. It is wired into **the broker's dead-letter processing path** once the client has given up on the message or another qualifying DLQ trigger occurs.

## 2. Where Do the Two Layers Differ?

| Criterion | Classic client `RedeliveryPolicy` | Classic broker `RedeliveryPlugin` |
|---|---|---|
| Where it runs | Classic JMS client JVM | ActiveMQ Classic broker JVM |
| Configuration | `ActiveMQConnectionFactory`/`ActiveMQConnection`, URI, or destination-specific policy map | `<redeliveryPlugin>` in `activemq.xml` |
| Primary trigger | Rollback, recover, session/connection failure leading to redelivery | Broker preparing to process a message along the DLQ path |
| Delay mechanism | Client redelivery policy and dispatch protocol | **Broker scheduler** resends to the original destination |
| Receiving consumer | Usually tends to keep redeliveries pinned to the current consumer while active | May be **a different consumer** when the message is resent |
| Ordering impact | Can hold the message in-flight, slowing messages behind it | Resending after a delay can **alter message order** |
| Retry limit | Number of times the client accepts redelivery before Poison ACK | Number of broker resend cycles per broker policy when DLQ handling is invoked |
| When limit is exhausted | Client sends **Poison ACK** | Proceeds to DLQ or discards message per flags |
| Depends on broker scheduler | Not a condition for standard client policy | **Requires `schedulerSupport` enabled** |
| Applies to Artemis? | No; this is an ActiveMQ **Classic** client API | No; Artemis has its own broker redelivery configuration |

A Classic broker can send a **redelivery preference** via `BrokerInfo`, yet the client can configure/override `RedeliveryPolicy`. Therefore, do not assume every connection shares the same retry policy from broker config alone, especially with different client types, resource adapters, or multiple applications.

### 2.1. Distinguishing "Delivery Attempt" and "Broker Resend"

There are at least three numbers to watch:

1. **Client redelivery attempts:** number of times the client retries processing a message per `RedeliveryPolicy` after the initial receive.
2. **Broker resends:** number of cycles the plugin resends a message from the scheduler back to the original destination.
3. **Business attempts:** number of times the handler actually performs side effects or calls downstream.

They **do not have to be equal**; callbacks may fail before touching the DB, consumers may crash, or a single broker resend may undergo multiple client processing attempts. Do not treat `JMSXDeliveryCount` as the sole gauge of how many times the broker scheduled a resend or how many business effects actually happened.

## 3. Classic Client: Rollback Handling and Poison ACK

Common scenarios that can trigger redelivery:

- `Session.SESSION_TRANSACTED` and the application calls `session.rollback()`.
- Transacted Session closes without committing.
- `CLIENT_ACKNOWLEDGE` and the application calls `session.recover()` to request redelivery of unacknowledged messages.
- Connection/consumer loses its delivery due to timeout or failure and the broker must recover delivery.

For a transacted consumer, the conceptual sequence:

```text
receive(evt-42) -> processing error -> rollback()
      |
      v
Classic client applies RedeliveryPolicy
      |
      +-- retries left: wait delay/backoff, redeliver to consumer
      |
      +-- limit exceeded: Poison ACK -> broker evaluates DLQ/plugin path
```

`maximumRedeliveries` counts **redeliveries after the initial delivery**, not "total successful handler calls." For example, `maximumRedeliveries=2` allows one initial delivery and up to two redeliveries in a normal client cycle. When connection failover or broker plugin resends occur, counter behavior should be verified on the exact version in use rather than applying a rigid formula.

### 3.1. Important Properties

| Property | Purpose | How to choose |
|---|---|---|
| `initialRedeliveryDelay` | Delay before the first redelivery, in milliseconds | Avoid rapid retries on transient errors |
| `redeliveryDelay` | Base delay for subsequent attempts | Balance latency and dependency recovery time |
| `useExponentialBackOff` | Enables increasing delay across retries | Suits dependency failures with recovery windows |
| `backOffMultiplier` | Delay multiplier when exponential backoff is enabled | Avoid growing too fast |
| `maximumRedeliveryDelay` | Client delay cap in supported versions | Protects latency/recovery window |
| `maximumRedeliveries` | Limit of redeliveries before poison ACK | `0`: no retries after first attempt; `-1`: unlimited |
| `useCollisionAvoidance` and related factor | Adds random time variance when enabled | Reduces simultaneous retry bursts across failing consumers |

The Classic Redelivery Policy documentation describes common defaults such as `initialRedeliveryDelay=1000 ms` and `maximumRedeliveries=6`, but **do not treat defaults as a contract** across differing client versions, activation specs, Spring/JCA setups, or connection configs. Set required values explicitly and log the effective policy at startup.

**Caution:** `maximumRedeliveries=-1` lets the client keep retrying forever. In that case the client generally **never sends a Poison ACK due to threshold exhaustion**, so the broker `RedeliveryPlugin` never gets a chance to intervene on this poison/DLQ path. This is a common reason operators configure the plugin and never see it run.

## 4. Configuring the Classic Client in Java

Example using ActiveMQ Classic 5.x client with `javax.jms`. Set the policy **before creating consumers**, and do not mutate configuration while a Session is actively processing messages.

```java
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.RedeliveryPolicy;

public final class ClassicClientConfig {

    public static ActiveMQConnectionFactory createFactory() {
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(
                        "tcp://127.0.0.1:61616");

        RedeliveryPolicy policy = factory.getRedeliveryPolicy();
        policy.setInitialRedeliveryDelay(500L);
        policy.setRedeliveryDelay(1_000L);
        policy.setUseExponentialBackOff(true);
        policy.setBackOffMultiplier(2.0);
        policy.setMaximumRedeliveryDelay(5_000L);

        // At most two redeliveries in the client cycle.
        policy.setMaximumRedeliveries(2);
        return factory;
    }
}
```

**Effect of these settings:**

- On failure, the consumer does not spin in a hot loop, waiting according to the policy instead.
- When local quota runs out, the client can send a Poison ACK.
- If the broker **does not enable the plugin**, the regular dead-letter strategy handles the poison message.
- If the broker enables the plugin and a rule matches, the dead-letter path is converted by the plugin into a configured broker resend.

For systems with multiple queues having different requirements, Classic provides `RedeliveryPolicyMap` to select policies per destination. Do not share a single 5-minute retry profile for both `orders.commands` (low-latency) and `notifications.bulk` (delay-tolerant) when their SLAs differ.

### 4.1. Per-Destination Policy on the Client

The snippet illustrates defining queue-specific policies on Classic 5.x. Queue names and retry counts must match your deployment contract:

```java
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.ActiveMQQueue;
import org.apache.activemq.RedeliveryPolicy;
import org.apache.activemq.broker.region.policy.RedeliveryPolicyMap;

ActiveMQConnectionFactory factory =
    new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");

RedeliveryPolicy orderPolicy = new RedeliveryPolicy();
orderPolicy.setMaximumRedeliveries(1);
orderPolicy.setInitialRedeliveryDelay(1_000L);
orderPolicy.setRedeliveryDelay(1_000L);

RedeliveryPolicy defaultPolicy = new RedeliveryPolicy();
defaultPolicy.setMaximumRedeliveries(3);
defaultPolicy.setRedeliveryDelay(2_000L);

RedeliveryPolicyMap map = new RedeliveryPolicyMap();
map.put(new ActiveMQQueue("orders.process"), orderPolicy);
map.setDefaultEntry(defaultPolicy);
factory.setRedeliveryPolicyMap(map);
```

This is a **client-JVM** configuration, not a broker plugin. Multiple producer/consumer services may use separate factories; verify the actual policy attached to each service's consumers.

### 4.2. Applying via Connection Instead of Factory

In systems sharing a factory where you want to tune a specific connection, Classic allows accessing the policy from `ActiveMQConnection`:

```java
import org.apache.activemq.ActiveMQConnection;
import org.apache.activemq.RedeliveryPolicy;

ActiveMQConnection connection =
        (ActiveMQConnection) factory.createConnection();

RedeliveryPolicy p = connection.getRedeliveryPolicy();
p.setMaximumRedeliveries(2);
// Only afterward create Session/Consumer and call connection.start().
```

This approach depends on the **ActiveMQ Classic implementation class**; do not cast a generic JMS Connection from Artemis or another provider to `ActiveMQConnection`. In applications running inside a JCA/Spring container, policy may be managed by the resource adapter, connection pool, or activation spec and must be configured at that layer.

## 5. Transacted Consumer: Inducing Errors to Observe Client Retry

The following example processes `TextMessage` items in queue `orders.process`. The `"POISON"` payload simulates a failure; in production, validate input properly and use real business errors.

```java
import javax.jms.Connection;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;

import org.apache.activemq.ActiveMQConnectionFactory;

public final class PoisonOrderConsumer {

    public static void run(ActiveMQConnectionFactory factory)
            throws JMSException {

        Connection connection = factory.createConnection();
        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue("orders.process");
                MessageConsumer consumer = session.createConsumer(queue);
                try {
                    connection.start();

                    for (int i = 0; i < 30; i++) {
                        Message message = consumer.receive(15_000L);
                        if (message == null) {
                            System.out.println("No message available");
                            continue; // Timeout is not a rollback.
                        }

                        String eventId = message.getStringProperty("eventId");
                        int deliveryCount =
                                message.propertyExists("JMSXDeliveryCount")
                                    ? message.getIntProperty("JMSXDeliveryCount")
                                    : -1;

                        try {
                            if (!(message instanceof TextMessage)) {
                                throw new IllegalArgumentException(
                                        "Expected TextMessage");
                            }
                            String body =
                                    ((TextMessage) message).getText();

                            System.out.printf(
                                    "eventId=%s deliveryCount=%d redelivered=%b%n",
                                    eventId, deliveryCount,
                                    message.getJMSRedelivered());

                            if ("POISON".equals(body)) {
                                throw new IllegalStateException(
                                        "Simulated failure");
                            }

                            // In production: idempotent processing before commit.
                            session.commit();
                        } catch (JMSException | RuntimeException error) {
                            try {
                                session.rollback();
                            } catch (JMSException rollbackError) {
                                error.addSuppressed(rollbackError);
                                throw error;
                            }
                            System.out.println("Rolled back " + eventId);
                        }
                    }
                } finally {
                    consumer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }
}
```

To run the demo, build a factory from `ClassicClientConfig.createFactory()` and call `PoisonOrderConsumer.run(factory)` against a test Classic broker having queue `orders.process`. Send a persistent message with `eventId="evt-42"` and body `POISON`.

**Why use `SESSION_TRANSACTED`?** Calling `rollback()` accurately reproduces redelivery and drives the client up to the Poison ACK threshold. With `AUTO_ACKNOWLEDGE` and synchronous `receive()`, the message may already be ACKed when the method returns; throwing an exception in business code **does not automatically trigger a rollback**.

**Do not misinterpret timeout:** `receive(15000)` returning `null` only means no message was delivered during that wait window. It does not consume a redelivery attempt and does not cause the broker plugin to increment any counter.

### 5.1. Sending a Test Message

```java
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;

Connection c = factory.createConnection();
try {
    Session s = c.createSession(true, Session.SESSION_TRANSACTED);
    try {
        Queue q = s.createQueue("orders.process");
        MessageProducer producer = s.createProducer(q);
        try {
            producer.setDeliveryMode(DeliveryMode.PERSISTENT);
            TextMessage m = s.createTextMessage("POISON");
            m.setStringProperty("eventId", "evt-42");
            producer.send(m);
            s.commit();
        } finally {
            producer.close();
        }
    } finally {
        s.close();
    }
} finally {
    c.close();
}
```

`PERSISTENT` messages let you practice durability across restarts according to the broker's persistence settings. They do not replace configuring dead-letter strategies, schedulers, or transactions.

## 6. Broker `RedeliveryPlugin`: Intercepting the DLQ Path and Scheduling Resends

This plugin has been available since ActiveMQ Classic 5.7. It is implemented as a broker plugin intercepting the handling of messages **about to be sent to a dead-letter destination**:

1. The client receives a message, redelivers per its local policy, and finally sends a **Poison ACK** when its quota is exceeded.
2. The broker enters the DLQ processing path for that message.
3. `RedeliveryPlugin` looks up a `RedeliveryPolicy` matching the original destination.
4. If broker resend quota remains and the scheduler is properly configured, the plugin **schedules a resend** after a delay back to the **original destination**.
5. When due, the broker delivers the message to an available consumer; **it is not guaranteed to be the same consumer**.
6. When no policy matches or quota is exhausted, the plugin proceeds according to `fallbackToDeadLetter` and `sendToDlqIfMaxRetriesExceeded`.

```mermaid
sequenceDiagram
    participant C1 as Consumer A
    participant B as Classic broker
    participant S as Broker scheduler
    participant Q as orders.process
    participant C2 as Consumer B
    participant DLQ as ActiveMQ.DLQ
    Q->>C1: deliver evt-42
    C1->>C1: rollback/retry per client policy
    C1->>B: Poison ACK after exhausting client quota
    alt Broker policy matches, resends left
        B->>S: schedule evt-42 + delay
        Note over S: Wait per broker redelivery policy
        S->>Q: resend to original destination
        Q->>C2: deliver possibly to another consumer
    else No policy or broker quota exhausted
        B->>DLQ: dead-letter per strategy
    end
```

**Motivation:** a failing message does not need to stall that consumer's processing loop for too long; the broker can defer the failing message and keep dispatching other work. In exchange, **message ordering can change**, especially with multiple consumers or message groups.

### 6.1. Illustrative `activemq.xml` Configuration

This snippet belongs inside `<broker>` in **ActiveMQ Classic**. It follows the XML plugin structure described in the Classic documentation; merge it with your persistence adapter, transport connectors, security, and other existing broker elements.

```xml
<broker xmlns="http://activemq.apache.org/schema/core"
        brokerName="orders-broker"
        persistent="true"
        schedulerSupport="true">

    <plugins>
        <redeliveryPlugin
                fallbackToDeadLetter="true"
                sendToDlqIfMaxRetriesExceeded="true">

            <redeliveryPolicyMap>
                <redeliveryPolicyMap>
                    <redeliveryPolicyEntries>
                        <redeliveryPolicy
                                queue="orders.process"
                                maximumRedeliveries="3"
                                redeliveryDelay="10000"/>
                    </redeliveryPolicyEntries>
                </redeliveryPolicyMap>
            </redeliveryPolicyMap>
        </redeliveryPlugin>
    </plugins>

    <!-- Other parts of the broker config kept per deployment. -->
</broker>
```

**Meaning of each setting:**

- `schedulerSupport="true"`: **mandatory prerequisite** for the broker to schedule resends. Adding `redeliveryPlugin` without enabling the scheduler will not produce the intended retry behavior.
- `queue="orders.process"`: rule for that destination; other queues **do not automatically inherit** the same quota unless another policy or default entry applies.
- `redeliveryDelay="10000"`: wait **10 seconds** before a broker resend under this illustrative rule, not blocking inside the consumer JVM.
- `maximumRedeliveries="3"`: limits **broker redeliveries/resends** under the plugin policy; this is not the client's `maximumRedeliveries`.
- `fallbackToDeadLetter="true"`: when **no policy matches**, use regular DLQ handling.
- `sendToDlqIfMaxRetriesExceeded="true"`: when plugin quota is exhausted, use regular DLQ handling.

**Do not set the last two flags to `false` on critical business queues** unless you intentionally accept dropping messages. According to the plugin documentation/API, `false` can prevent messages from being sent to the DLQ in the respective case, causing loss of investigative and recovery capability.

### 6.2. Where Does the Broker Scheduler Store Pending Messages?

This is a scheduler task **inside the broker**, not a `Thread.sleep(10000)` on the consumer. You should:

- Verify the scheduler is enabled and the broker starts cleanly without errors.
- Provision disk space and monitor the scheduler store, persistent store, and queue backlog; messages waiting for resend do not necessarily show up as pending messages on the original queue during the delay window.
- Practice restarting the broker while messages are waiting to confirm recovery behavior under your actual persistence/configuration.
- Bound overly long delays and scheduled job counts to avoid unbounded disk growth.

**Do not treat `QueueSize=0` during the scheduled delay as proof of successful processing**; the message may be waiting inside the scheduler. Dashboards should include scheduled jobs and oldest unfinished message age.

### 6.3. Default Policy and Specific Policies

You can add `<defaultEntry>` inside the plugin's `<redeliveryPolicyMap>` to apply an explicit fallback rule:

```xml
<redeliveryPolicyMap>
    <redeliveryPolicyEntries>
        <redeliveryPolicy queue="orders.process"
                          maximumRedeliveries="3"
                          redeliveryDelay="10000"/>
    </redeliveryPolicyEntries>
    <defaultEntry>
        <redeliveryPolicy maximumRedeliveries="1"
                          initialRedeliveryDelay="3000"
                          redeliveryDelay="5000"/>
    </defaultEntry>
</redeliveryPolicyMap>
```

This snippet is the **inner core** of the nested wrapper in the full example in `6.1`, **not** a standalone XML file. When defining a default rule, check its impact on unintended queues such as system queues or DLQs, and avoid applying a policy that creates unbounded resend cycles.

### 6.4. Final DLQ Routing Is Still Decided by Dead-Letter Strategy

The plugin only alters **the path before dead-lettering**. Where a message lands once final retries are exhausted can still be:

- `ActiveMQ.DLQ` — Classic's usual default dead-letter queue.
- Per-queue/topic DLQs — if `individualDeadLetterStrategy` is configured.
- A drop/discard mechanism per policy — if the system is designed that way.

Example per-queue DLQ option for a known queue, placed in `<destinationPolicy>` of the Classic broker:

```xml
<destinationPolicy>
    <policyMap>
        <policyEntries>
            <policyEntry queue="orders.process">
                <deadLetterStrategy>
                    <individualDeadLetterStrategy
                            queuePrefix="DLQ."
                            useQueueForQueueMessages="true"/>
                </deadLetterStrategy>
            </policyEntry>
        </policyEntries>
    </policyMap>
</destinationPolicy>
```

With this prefix, the expected DLQ for `orders.process` is `DLQ.orders.process`. **Do not mix** per-queue DLQ config examples with shared DLQ configs without evaluating broker policy ordering/matching.

## 7. Combining Both Policies: Tuning for Latency and Throughput Goals

Suppose in staging:

```text
Classic client:
  initialRedeliveryDelay = 500 ms
  redeliveryDelay        = 1,000 ms
  maximumRedeliveries    = 2

Classic broker plugin:
  queue                  = orders.process
  redeliveryDelay        = 10,000 ms
  maximumRedeliveries    = 3
  fallbackToDeadLetter   = true
  sendToDlqIfMaxRetriesExceeded = true
```

A message can follow this conceptual sequence:

```text
Initial delivery
  -> rollback
  -> client redelivery #1
  -> rollback
  -> client redelivery #2
  -> rollback
  -> Poison ACK
  -> broker scheduler (10s delay)
  -> resend to orders.process
  -> possibly goes to a different consumer
  -> subject again to current delivery rules
  -> finally DLQ once broker policy is exhausted
```

**Do not publish an SLA using the rigid product** `(clientMax+1) × (brokerMax+1)`. Actual callback counts also depend on client/broker behavior, whether counters are carried over or reset on resend, failover, message expiration, consumer restarts, selectors/grouping, and the DLQ path. Test with exact deployment versions and measure **time from first failure to DLQ or success**.

### 7.1. Three Distinct Configuration Intentions

| Goal | Client policy | Broker plugin | Notes |
|---|---|---|---|
| Minor transient errors, need relative ordering | Several short retries, moderate backoff | Disabled or tightly bounded quota | A failing message can block the consumer stream longer |
| Want retry after long delay, let other consumers handle | Small finite client retries (even `0`) | Scheduler enabled, per-queue broker policy | Isolates poison from consumer; may reorder messages |
| Need poison diagnostics as early as possible | Low finite client retries | No resend policy or small broker quota | Messages reach DLQ quickly for support investigation |
| Cannot tolerate disappearing messages | Client retries bounded, DLQ enabled | `fallbackToDeadLetter=true`, `sendToDlqIfMaxRetriesExceeded=true` | Still must verify persistence and DLQ security |

**Important:** if the client sets `maximumRedeliveries=-1`, repeated failures generally do not produce a Poison ACK from limit exhaustion—so the plugin may **never be invoked** via this branch. Conversely, client `maximumRedeliveries=0` can hand off to the broker plugin very quickly after the first failure; measure how your actual provider version counts attempts.

### 7.2. Should Exponential Backoff Be Enabled on Both Layers Simultaneously?

It is possible, but do not enable it just because it "feels safer." If the client already waits 1s, 2s, 4s and then the plugin waits 30s across multiple cycles, **message age** and processing SLOs can rise substantially.

Define a **retry budget** rather than just setting counts:

```text
retry budget =
  maximum acceptable retry window
  + processing time per attempt
  + backlog/scheduler queueing allowance
  + business deadline / message TTL
```

If the system sets `JMSExpiration`/TTL shorter than the total retry schedule, the message may expire before reaching a consumer again. DLQ/expiration may follow separate paths; do not treat TTL as a plugin retry attempt.

### 7.3. Message Ordering and Fairness

Client redelivery usually keeps the failing message attached to the current consumer while it remains in-flight, which can delay subsequent messages. Broker resending returns the message to the destination after a delay:

- Another consumer may pick it up before the old consumer recovers.
- Newer messages may finish before the failing message.
- With `JMSXGroupID`, redelivery and consumer ownership changes can affect group ordering expectations; test during failover/rebalance.

If processing is **strictly order-sensitive** such as applying ledger sequences, do not enable broker resending without ordering controls or DB version checks. Conversely, independent event processing generally benefits from avoiding head-of-line blocking.

## 8. What Does Not Count as Broker/Plugin Redelivery?

### 8.1. Exceptions in Code Do Not Automatically Trigger Retry

```java
Session session = connection.createSession(
        false, Session.AUTO_ACKNOWLEDGE);

Message message = consumer.receive(1000);
process(message); // Throwing here does not automatically trigger rollback.
```

With synchronous `AUTO_ACKNOWLEDGE`, the provider may auto-ack as soon as `receive` returns. Throwing in business code after `receive` does not cause the Classic client to automatically send a Poison ACK. Use a transacted Session/rollback or properly configured listener container to exercise the retry path.

### 8.2. `receive(timeout)==null` Is Not a Failed Attempt

Receiving no message within the wait timeout does not increment redelivery counters and does not cause the broker plugin to schedule a resend. Avoid code treating `null` as a poison message.

### 8.3. The Broker Plugin Does Not Fix Database Transaction Splits

If the consumer committed the DB but the JVM died before the JMS commit, the broker can still redeliver the message via client policy or broker plugin. Consumers need **database-level idempotency by `eventId`**. The plugin does not make side effects exactly-once.

### 8.4. Non-Persistent and Expired Messages Have Separate DLQ Rules

Standard Classic dead-letter strategies **do not route non-persistent messages to the DLQ** by default, unless configured appropriately (e.g., `processNonPersistent="true"`). Expired messages also have their own policy and may go to the DLQ or be discarded per `processExpired`.

Therefore, **"plugin enabled yet nothing in DLQ"** does not prove the plugin is broken. Check delivery mode, expiry, queue policy, drop flags, and the specific message path.

### 8.5. Client `nonBlockingRedelivery` Is Not the Broker Plugin

Some Classic client versions provide a separate non-blocking redelivery option. It is not synonymous with `RedeliveryPlugin` on the broker. They differ in execution location, scheduler usage, and ordering effects; verify client version/API when using it.

## 9. Observing Retries Across Three Data Layers

| Source | What to measure and log | Meaning |
|---|---|---|
| **Java consumer** | `eventId`, `JMSMessageID`, `JMSRedelivered`, `JMSXDeliveryCount` (if present), rollback count, handler duration, exception type | Identify which step failed |
| **Broker destination** | Pending, in-flight, enqueue/dequeue, consumer count, poison/DLQ advisories/logs | Track whether messages are dispatched/acked |
| **Broker scheduler** | Scheduled jobs count, oldest due time, scheduler storage, job failures | Know messages are waiting for broker resend, not mistaking for an empty queue |
| **DLQ** | Message count, oldest age, source destination, eventId, latest failure reason | Triage poison messages, prevent silent loss |
| **Business database** | Idempotency key, unique effects, dependency failures | Distinguish multiple deliveries from actual side effects |

Observed MBean names and properties vary by ActiveMQ Classic version, exporter, and management tool. `JMSXDeliveryCount` counts deliveries per provider semantics and **must not be assumed to equal total broker plugin resends**. A republished message may get a new `JMSMessageID`; retain **business `eventId`** to correlate attempts.

### 9.1. Structured Log for One Attempt

```text
eventId=evt-42
brokerDestination=orders.process
consumerInstance=orders-worker-2
jmsMessageId=ID:...
jmsRedelivered=true
jmsxDeliveryCount=3
handlingOutcome=ROLLBACK
exceptionClass=java.sql.SQLTransientConnectionException
processingLatencyMs=97
```

Do not log sensitive payloads or credentials. When a message enters the DLQ, record `eventId`, original source, and enough processing details to decide on redrive. Redriving may cause the broker/plugin to apply retries again; cap **manual redrive** attempts and maintain an anti-loop runbook.

## 10. Lab Suite to Distinguish Both Layers

Run all experiments on a **dedicated Classic staging broker** and a fresh `orders.process` queue. Create persistent `POISON` messages using the producer snippet in section 5.1, ensuring a stable `eventId`. Record the Classic server/client versions, broker config, effective redelivery policy, and milestone timestamps.

### Experiment A — Client Policy Only, No Plugin

1. Disable `RedeliveryPlugin` and restart the test broker.
2. Client: `maximumRedeliveries=2`, 1-second delay.
3. Send `evt-42`; consumer intentionally rolls back every receive.
4. Observe receive count, timing between attempts, and final Poison ACK.
5. Inspect default `ActiveMQ.DLQ` or your configured individual DLQ.

**Expected result:** in the normal case, the client retries per quota and the broker moves the message to the DLQ; there is **no** broker scheduler resend phase.

### Experiment B — Broker Plugin Enabled, Finite Client Retries

1. Enable `schedulerSupport=true` and `RedeliveryPlugin` from section 6.1; restart the broker.
2. Use the same client policy as Experiment A.
3. Run two consumers on the same queue, logging `consumerInstance` and `eventId`.
4. Send a poison message; wait for the client to exhaust its quota.
5. Observe the phase where the main queue temporarily has no ready messages while the scheduler holds a job; after the delay, the message reappears.
6. Let failures continue until the plugin exhausts its quota and the message goes to the DLQ.

**Expected result:** there is a broker delay between plugin cycles, and an attempt may go to the other consumer. **Do not claim the message always switches consumers**; that depends on dispatch and consumer availability.

### Experiment C — Infinite Client Retries Mask the Plugin

1. Keep the broker plugin from Experiment B.
2. Change the client to `maximumRedeliveries=-1`.
3. Send `evt-43` with a permanent error.
4. Monitor local attempts and the broker scheduler within a bounded test window, then stop cleanly.

**Expected result:** while the client keeps actively retrying forever without sending a Poison ACK, the plugin is not triggered via this poison path. Do not wait indefinitely just to prove a potentially infinite loop.

### Experiment D — Fallback When No Broker Rule Matches

1. Plugin has rule `queue="orders.process"` and `fallbackToDeadLetter=true`.
2. Create queue `payments.process` with no matching plugin rule and no default entry.
3. Send a poison message to `payments.process` with finite client redeliveries.
4. Verify the message goes to the DLQ under regular strategy rather than being broker-scheduled.

**Expected result:** the broker plugin is not a broker-wide policy unless a default rule or wildcard match exists.

### Experiment E — Broker Restart While a Message Is Scheduled

1. Send a poison message and monitor until the plugin schedules it successfully.
2. Stop the test broker before the delay elapses.
3. Restart with configured persistence/scheduler store and check recovery.
4. Record whether resend occurs after restart, ordering, timing, and final destination.

**Expected result:** determine the **actual recovery behavior of your setup**; do not infer solely from `schedulerSupport`. Measure both disk/scheduler store and recovery logs.

### Experiment F — Quota Exhaustion and Policy That Preserves Messages

1. Set `fallbackToDeadLetter=true` and `sendToDlqIfMaxRetriesExceeded=true`.
2. Let the plugin exhaust its resend quota and check the final DLQ.
3. In a completely isolated test broker, compare with `sendToDlqIfMaxRetriesExceeded=false`.
4. Compare message recoverability and why `false` must not be enabled in production.

**Expected result:** verify that `false` can discard messages instead of retaining them in the DLQ on quota exhaustion. **Never test the drop branch with real business messages.**

### Test Data Sheet Template

| Case | Client max | Broker max | Broker delay | Consumers | Scheduled observed? | Final DLQ | Notes |
|---|---:|---:|---|---:|---|---|---|
| A: client only | 2 | N/A | — | 1 | No | Yes | |
| B: two layers | 2 | 3 | 10s | 2 | Yes | Yes after quota exhausted | |
| C: infinite client | -1 | 3 | 10s | 1 | Not via Poison ACK path | Not within test window | |
| D: unmatched rule | 1 | No match | — | 1 | No | Yes via fallback | |
| E: restart while scheduled | 0–2 | 3 | 10s | 1 | Yes before restart | Per recovery | |
| F: broker quota exhausted | 0–2 | 1 | 10s | 1 | Yes | Depends on flag | |

During testing, clean up test queues via controlled procedures; never purge an unreconciled DLQ. For accurate triage counts, exclude stale test messages and check pending, in-flight, scheduled, and expired messages alike.

## 11. Common Deployment Pitfalls

| Symptom | Likely cause | How to verify |
|---|---|---|
| `RedeliveryPlugin` configured yet messages are not scheduled | Client retries infinitely or has not sent Poison ACK; broker scheduler disabled | Check client `maximumRedeliveries`, broker config/scheduler logs |
| After rollback, message keeps returning to the same consumer | Still inside client redelivery layer | Observe timing of Poison ACK and scheduled jobs |
| Source queue is empty yet message is not in DLQ | Message is waiting in broker scheduler | Inspect scheduler jobs/store and delay |
| Retry waits longer than expected | Combined client backoff, broker delay, failover, handler latency | Log timestamps of each delivery, Poison ACK, and resend |
| Failing message slows messages behind it | Client holding in-flight/ordering | Lower client quota if reordering is allowed; use verified broker resend |
| After resend, message goes to a different worker | Broker resends to destination without consumer pinning | Verify multiple consumers and eventId |
| Non-persistent messages missing from DLQ | Default dead-letter strategy skips non-persistent | Check delivery mode and `processNonPersistent` |
| Message enters DLQ sooner than expected | Unmatched rule, fallback, client config override | Check destination name, XML policy map, effective client policy |
| Broker scheduler grows continuously | Many poison messages, overly large retry budget | Alert on scheduled count/oldest age, throttle inflow, investigate upstream errors |
| `JMSXDeliveryCount` does not match app attempt count | Provider-tracked counter, reconnects, or broker resends | Correlate `eventId` and app attempt logs instead of rigid sums |
| Reordering corrupts business state | Broker resend delivers old message after a newer one | Check sequence/version/idempotency in DB |
| `false` flags make messages vanish from DLQ | Plugin drops message when no fallback / quota exceeded | Keep flags `true` for recoverable workloads |
| Applying this config to Artemis has no effect | Artemis does not use Classic `RedeliveryPlugin` | Use corresponding Artemis `address-settings` |

## 12. Artemis Implements Broker Redelivery Differently

When migrating from ActiveMQ Classic to **Apache Artemis**, do not copy `<redeliveryPlugin>` or Classic's `org.apache.activemq.RedeliveryPolicy` class into Artemis brokers/clients. Artemis provides broker-side redelivery through **address settings** such as `redelivery-delay` and `max-delivery-attempts`.

Artemis syntax reference example:

```xml
<address-settings>
  <address-setting match="orders.#">
    <redelivery-delay>10000</redelivery-delay>
    <max-delivery-attempts>5</max-delivery-attempts>
    <dead-letter-address>DLQ</dead-letter-address>
  </address-setting>
</address-settings>
```

This is **a fragment** of Artemis `broker.xml`, omitting `DLQ` address/queue declarations, security, or persistence. In Artemis, `max-delivery-attempts` and DLQ handling belong to broker policy; **do not use Poison ACK + Classic broker plugin terminology** to explain Artemis mechanics verbatim.

The purpose of this comparison is to avoid configuration mistakes on teams running both Classic and Artemis: both support redelivery/DLQ, yet control points, parameter names, and scheduling paths differ.

## 13. Pre-Production Decision Checklist

- [ ] Clearly identify which **Classic client** uses `RedeliveryPolicy`, its exact version, and config source.
- [ ] Configure finite `maximumRedeliveries` on flows that must eventually reach the broker DLQ/plugin.
- [ ] Verify the client emits Poison ACK on quota exhaustion; do not infer merely from `rollback()` calls.
- [ ] For the broker plugin, enable `schedulerSupport=true` and confirm the scheduler is actively running.
- [ ] Destination rules match **the exact destination name/type**, with an explicit fallback policy.
- [ ] Keep `fallbackToDeadLetter` and `sendToDlqIfMaxRetriesExceeded` set to `true` unless dropping poison messages is acceptable.
- [ ] Dead-letter strategy routes to the proper DLQ; permissions, alerts, retention, and redrive have owners.
- [ ] Define a **time-based** retry budget rather than attempt counts alone, accounting for TTL.
- [ ] Verify broker resends can change consumers and ordering; implement idempotent handling by `eventId`.
- [ ] Monitor client retries, Poison ACKs, broker scheduled jobs, DLQ, and business side effects.
- [ ] Practice broker/client restarts while messages are scheduled, rolled back, and during consumer failover.
- [ ] Do not apply Classic client/plugin config directly to Artemis; check Artemis address settings.
- [ ] Test all policy changes with positive/negative cases in isolation before enabling in production.

## 14. Official References

1. [ActiveMQ Classic — Message Redelivery and DLQ Handling](https://activemq.apache.org/components/classic/documentation/message-redelivery-and-dlq-handling): rollback/Poison ACK mechanics, DLQ strategy, and *Broker Redelivery (v5.7)* XML `redeliveryPlugin`.
2. [ActiveMQ Classic — Redelivery Policy](https://activemq.apache.org/components/classic/documentation/redelivery-policy): parameter list and Java client policy semantics.
3. [ActiveMQ Classic — `RedeliveryPlugin` Java API](https://activemq.apache.org/components/classic/documentation/maven/apidocs/org/apache/activemq/broker/util/RedeliveryPlugin.html): `fallbackToDeadLetter`, `sendToDlqIfMaxRetriesExceeded` flags, and replacing DLQ handling with resends.
4. [ActiveMQ Classic — `RedeliveryPolicy` Java API](https://activemq.apache.org/components/classic/documentation/maven/apidocs/org/apache/activemq/RedeliveryPolicy.html): setters and policy map/destination matching.
5. [ActiveMQ Artemis — Undelivered Messages](https://artemis.apache.org/components/artemis/documentation/latest/undelivered-messages.html): comparing `redelivery-delay`, `max-delivery-attempts`, and dead-letter address in Artemis.

> **Conclusion:** In ActiveMQ Classic, **client `RedeliveryPolicy` decides when a consumer runs out of attempts and sends a Poison ACK**; **broker `RedeliveryPlugin` decides whether to schedule a resend to the original destination before ultimately sending to the DLQ**. The two retry limits are **two separate layers**—never add or multiply them mechanically. Reliable operation requires properly enabling the scheduler, keeping DLQ fallback enabled, monitoring scheduled backlogs, and handling messages idempotently regardless of which consumer receives the redelivery.
