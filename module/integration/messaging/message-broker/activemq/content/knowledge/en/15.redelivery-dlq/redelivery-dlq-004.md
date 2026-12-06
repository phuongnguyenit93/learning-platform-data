# Artemis Redelivery Delay, Multiplier, and Maximum Delivery Attempts

> **Chapter:** Redelivery and DLQ  
> **Scope:** Apache ActiveMQ **Artemis** when a Java/JMS consumer fails processing and the message is redelivered by the broker. Focuses on the five parameters `redelivery-delay`, `redelivery-delay-multiplier`, `max-redelivery-delay`, `redelivery-collision-avoidance-factor`, and `max-delivery-attempts`. Examples use Artemis 2.57.x, JDK 17, and Jakarta Messaging (`jakarta.jms`); do not apply this XML to ActiveMQ Classic.

## 1. What Needs Control When a Message Repeatedly Fails

A consumer reads `orders.retry.lab` and calls `rollback()` because the inventory service is not ready. If the broker redelivers immediately, the application can receive the same message hundreds of times per second (*retry thrashing*). If errors are caught and retried infinitely, an unprocessable message consumes resources with no endpoint.

Artemis lets you configure on the broker side **the wait time before the next delivery**, **how the wait time grows across failures**, and **the threshold to stop retrying**:

```text
Consumer             Broker: orders.retry.lab               DLQ
   │  delivery 1                   │                           │
   ├── rollback ──────────────────▶│                           │
   │                    wait 1 sec │                           │
   │◀──────────────── delivery 2 ──┤                           │
   ├── rollback ──────────────────▶│                           │
   │                    wait 2 sec │                           │
   │◀──────────────── delivery 3 ──┤                           │
   ├── rollback ──────────────────▶│                           │
   │                    wait 3 sec │                           │
   │◀──────────────── delivery 4 ──┤                           │
   ├── rollback ──────────────────▶│ ── move to DLQ ─────────▶ │
   │                               │                           │
```

The diagram uses the sample configuration from Section 3: `redelivery-delay=1000`, multiplier `2.0`, cap `3000`, maximum `4` delivery attempts, and jitter `0`. **The first delivery counts** toward the limit of four; therefore there are only **three retry wait intervals**, not four. The timestamps are planned schedules; actual receive times also depend on scheduling, load, and consumers.

## 2. When Does Artemis Start Counting a Failed Delivery?

Artemis tracks delivery counts per **message/queue reference**, not merely Java function calls. A message becomes a candidate for redelivery when the broker needs to reclaim an unacknowledged delivery, commonly:

- The consumer uses `JMSContext.SESSION_TRANSACTED`, receives a message, and calls `rollback()`.
- The consumer/session disconnects or closes while messages remain unacknowledged/uncommitted; the broker reclaims the unconfirmed deliveries.
- Consumer processing fails inside a rolled-back transaction; a business error triggers redelivery only if the application actually rolls back or does not ACK.

Conversely, an application that **catches an exception and commits** (or ACKs the message under the appropriate mode) will not trigger redelivery for that message. Broker configuration cannot guess that application processing failed if the application confirms success.

### Signals to Read

| Signal | Interpretation in this lab |
|---|---|
| `JMSXDeliveryCount=1` | First delivery in a fresh test |
| `JMSXDeliveryCount=2,3,...` | Subsequent deliveries of the same message |
| `JMSRedelivered=false` | According to provider info, not yet a redelivery |
| `JMSRedelivered=true` | Provider marks the message as a redelivery |
| `JMSMessageID` and `labEventId` | Used to correlate the same message across multiple receives |
| Queue shows scheduled messages | Messages waiting for redelivery due time, **not lost** |

On a single broker under normal rollbacks, `JMSXDeliveryCount` typically increments `1, 2, 3, 4`, and `JMSRedelivered` flips to `true` from the next attempt onward. However, when **a broker crashes before persisting delivery count** or in topologies with redistribution/failover, do not treat this metric as absolute audit proof of every delivery that occurred; see Section 8.

## 3. Clear Artemis Configuration in `broker.xml`

Add or edit **one entry** in existing `<address-settings>`, then declare the source queue and DLQ in `<addresses>`. Below are **fragments to integrate**, not a complete `broker.xml`; do not create duplicate `<address-settings>` or `<addresses>` elements.

### 3.1. Retry Policy for the Target Address

```xml
<address-setting match="orders.retry.lab">
    <redelivery-delay>1000</redelivery-delay>
    <redelivery-delay-multiplier>2.0</redelivery-delay-multiplier>
    <max-redelivery-delay>3000</max-redelivery-delay>
    <redelivery-collision-avoidance-factor>0.0</redelivery-collision-avoidance-factor>
    <max-delivery-attempts>4</max-delivery-attempts>
    <dead-letter-address>orders.retry.dlq</dead-letter-address>
</address-setting>
```

Delay units are **milliseconds**; `1000` is 1 second, `3000` is 3 seconds. `match` matches the **address** to which messages are sent, not an arbitrary queue name with a different address. This example intentionally uses the same name for address and queue to avoid ambiguity.

### 3.2. Explicit Input Destination and DLQ Definitions

```xml
<address name="orders.retry.lab">
    <anycast>
        <queue name="orders.retry.lab"/>
    </anycast>
</address>

<address name="orders.retry.dlq">
    <anycast>
        <queue name="orders.retry.dlq"/>
    </anycast>
</address>
```

Place these two fragments **inside existing `<addresses>`**. With `ANYCAST` routing and pre-created queues, Java JMS `createQueue("orders.retry.lab")`/`createQueue("orders.retry.dlq")` resolve cleanly without relying on `auto-create-queues`. Ensure broker persistence is enabled and seeded messages use `DeliveryMode.PERSISTENT` if tests include restarts.

**Configuration pitfall that can lose data:** if you set `max-delivery-attempts` **without configuring `dead-letter-address`**, Artemis documentation specifies that messages will be **discarded** when the threshold is exceeded. Do not test retry limits on real messages before confirming the DLQ address has a receiving queue, no overriding policy applies, and administrative/monitoring permissions are in place.

### 3.3. Parameter and Default Value Table

| Parameter | Role | Default per Artemis 2.57.0 documentation |
|---|---|---|
| `redelivery-delay` | Initial wait before redelivering a cancelled/rolled-back message | `0` ms — may retry immediately |
| `redelivery-delay-multiplier` | Multiplier for subsequent wait intervals | `1.0` — wait time stays flat |
| `max-redelivery-delay` | Cap on exponentially growing wait time | `10 × redelivery-delay` if unspecified |
| `redelivery-collision-avoidance-factor` | Random jitter factor to avoid synchronized retries | `0.0`; valid range `0.0–1.0` |
| `max-delivery-attempts` | Failed delivery limit before moving to dead-letter address | `10`; `-1` for unlimited |
| `dead-letter-address` | Address receiving messages after attempts are exhausted | No mandatory default for every address |

Values in a `broker.xml` **generated from a container image** may override software defaults. Always inspect the **effective** configuration on the running broker rather than inferring from a defaults table. `max-delivery-attempts=-1` means unlimited redeliveries; it does not create a poison-message handling strategy.

## 4. Calculating the Exact Wait Schedule: Delay, Multiplier, and Cap

When `redelivery-collision-avoidance-factor=0`, the expected wait time model after the `n`-th failed delivery (before delivery `n+1`) can be written:

\[
D_n = \min(D_{\max},\; D_0 \times m^{\,n-1})
\]

Where:

- `D₀` = `redelivery-delay` (ms), used after the first receive;
- `m` = `redelivery-delay-multiplier`;
- `Dmax` = `max-redelivery-delay`;
- `n` = 1, 2, 3… **only when the broker still permits a subsequent delivery**.

With `D₀ = 1000 ms`, `m=2`, `Dmax=3000 ms`, `max-delivery-attempts=4`:

| Delivery | Expected `JMSXDeliveryCount` | Processing outcome | Delay before next step |
|---|---:|---|---|
| Attempt 1 | 1 | Rollback | `min(3000, 1000)=1000 ms` then attempt 2 |
| Attempt 2 | 2 | Rollback | `min(3000, 2000)=2000 ms` then attempt 3 |
| Attempt 3 | 3 | Rollback | `min(3000, 4000)=3000 ms` then attempt 4 |
| Attempt 4 | 4 | Rollback | **Budget exhausted: move to DLQ, no wait for attempt 5** |

Nominal total wait time across four deliveries is roughly **6 seconds**, excluding processing and scheduler overhead. Do not use this sum as a strict timeout assertion in an integration test: broker load, delayed consumer scheduling, or long transactions can shift actual timing.

**Distinguishing the threshold:** `max-delivery-attempts=4` in this lesson corresponds to **four deliveries that can fail** (one initial + three redeliveries), not "four retries after the first delivery." On the final failure, the broker routes the message to `dead-letter-address`. Being able to observe all four via `receive()` depends on rollback behavior and no competing consumer taking the message.

### Two Thought Experiments

1. If `redelivery-delay=0`, multiplying by `2` still equals 0: the multiplier **does not create delay on its own**. Choose a base delay greater than 0 to avoid continuous retries.
2. If you set `max-redelivery-delay=3000` but omit `max-delivery-attempts`, the gap between deliveries is capped at 3 seconds, which **does not mean** the broker only tries three times. One parameter limits **time**; the other limits **attempts**.

## 5. Collision Avoidance: Reducing Simultaneous Retry Bursts

In a multi-consumer environment, transactions failing together due to a brief database outage can roll back nearly simultaneously. If all wait exactly 2 seconds, they hit the database at the same moment, triggering another cascade of errors.

`redelivery-collision-avoidance-factor` adds random variation (*jitter*) to the computed delay to spread retries over time. With factor `f` and random variable `r` in `[0,1]`, one can visualize:

\[
D_{\text{actual}} \approx D_{\text{base}} \times (1 \pm f r)
\]

Artemis chooses the sign and random factor internally; this is an illustrative model of variance, not an API guarantee of exact timestamps. For instance, `f=0.15` varies wait times roughly ±15% around the base value. With jitter enabled, **do not write millisecond-exact timing assertions**.

**Configuration used for multi-consumer environments:**

```xml
<redelivery-delay>1000</redelivery-delay>
<redelivery-delay-multiplier>2.0</redelivery-delay-multiplier>
<max-redelivery-delay>15000</max-redelivery-delay>
<redelivery-collision-avoidance-factor>0.15</redelivery-collision-avoidance-factor>
```

These are only four replacement fields inside `address-setting`, **not** a complete XML policy. Enable jitter after validating the non-jitter pattern, because randomized intervals make timing tests harder to read. If your application depends on message order, understand that delays can let **newer messages overtake a rolled-back message**: the broker only defers the failed message while other messages keep flowing. Never assume strict FIFO after rollback.

## 6. Java/JMS Practice: Measuring Four Deliveries Then Checking the DLQ

Goal: send **one** new message, use **one consumer**, call `rollback()` four times, record `JMSXDeliveryCount` and inter-receive intervals, and then receive that same message from the DLQ. The lab uses the Artemis **Core client**; do not mix with ActiveMQ Classic client `RedeliveryPolicy`.

### 6.1. Maven Dependency

```xml
<!-- pom.xml: add inside <dependencies> of a JDK 17 application. -->
<dependency>
    <groupId>org.apache.artemis</groupId>
    <artifactId>artemis-jakarta-client</artifactId>
    <version>2.57.0</version>
</dependency>
```

Set `maven.compiler.release=17` in the project. Use an Artemis 2.57.x broker configured with the queues/policy from Section 3; provide `BROKER_USER` and `BROKER_PASSWORD` from a secure lab configuration source.

### 6.2. Program `ArtemisRedeliveryProbe.java`

```java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.UUID;
import java.util.concurrent.TimeUnit;

public final class ArtemisRedeliveryProbe {
    private static final String SOURCE = "orders.retry.lab";
    private static final String DLQ = "orders.retry.dlq";
    private static final int MAX_ATTEMPTS = 4;

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing " + name);
        }
        return value;
    }

    public static void main(String[] args) {
        String user = requiredEnv("BROKER_USER");
        String password = requiredEnv("BROKER_PASSWORD");
        String url = System.getenv().getOrDefault(
            "BROKER_URL",
            "tcp://127.0.0.1:61616?consumerWindowSize=0");
        String eventId = "probe-" + UUID.randomUUID();

        ActiveMQConnectionFactory factory = new ActiveMQConnectionFactory(url);
        try {
            // Seed with a separate context: message is already sent
            // before starting the receive/rollback transaction.
            try (JMSContext sender = factory.createContext(
                    user, password, JMSContext.AUTO_ACKNOWLEDGE)) {
                Queue source = sender.createQueue(SOURCE);
                sender.createProducer()
                      .setDeliveryMode(DeliveryMode.PERSISTENT)
                      .setProperty("labEventId", eventId)
                      .send(source, "DEMO-RETRY");
            }

            long previousAt = -1;
            try (JMSContext tx = factory.createContext(
                    user, password, JMSContext.SESSION_TRANSACTED)) {
                JMSConsumer consumer = tx.createConsumer(tx.createQueue(SOURCE));
                tx.start();

                for (int expected = 1; expected <= MAX_ATTEMPTS; expected++) {
                    Message message = consumer.receive(15_000L);
                    if (message == null) {
                        throw new IllegalStateException(
                            "Timed out waiting for attempt " + expected);
                    }
                    String observedId = message.getStringProperty("labEventId");
                    int count = message.getIntProperty("JMSXDeliveryCount");
                    boolean redelivered = message.getJMSRedelivered();
                    long now = System.nanoTime();
                    long deltaMs = previousAt < 0 ? -1
                        : TimeUnit.NANOSECONDS.toMillis(now - previousAt);

                    System.out.printf(
                        "attempt=%d deliveryCount=%d redelivered=%s deltaMs=%d%n",
                        expected, count, redelivered, deltaMs);

                    if (!eventId.equals(observedId) || count != expected) {
                        tx.rollback(); // do not commit unexpected message
                        throw new IllegalStateException("Unexpected message/count");
                    }
                    previousAt = now;
                    tx.rollback(); // trigger delayed redelivery
                }
            }

            // Fourth rollback exceeds threshold -> DLQ.
            // AUTO_ACKNOWLEDGE only consumes this LAB's DLQ test message.
            try (JMSContext inspect = factory.createContext(
                    user, password, JMSContext.AUTO_ACKNOWLEDGE)) {
                Message moved = inspect.createConsumer(inspect.createQueue(DLQ))
                    .receive(10_000L);
                if (moved == null ||
                    !eventId.equals(moved.getStringProperty("labEventId"))) {
                    throw new IllegalStateException("Expected message missing in DLQ");
                }
                System.out.println("PASS: eventId=" + eventId + " reached DLQ");
            }
        } finally {
            factory.close();
        }
    }
}
```

**Explanation of choices in the code:**

- `SESSION_TRANSACTED` makes `rollback()` revert the current receive, triggering the retry mechanism. `recover()` does not replace rollback inside a transacted Session.
- `consumerWindowSize=0` is an **Artemis Core client** option used to reduce client-side pre-buffering, making redeliveries easier to observe; it is not mandatory for production.
- `JMSXDeliveryCount` and `JMSRedelivered` verify delivery counts. The code only asserts exact counts in a **clean, single-consumer lab**; do not use them as business preconditions in a cluster with failover.
- `System.nanoTime()` measures **elapsed intervals**, unaffected by system wall-clock jumps. `deltaMs` includes Java processing and broker scheduling overhead, so expect roughly 1,000/2,000/3,000 ms.
- Reading the DLQ with `AUTO_ACKNOWLEDGE` **consumes the test record**. Do not run this program against a shared DLQ containing real incident data; during production investigations, use a read-only browser/management API.

### 6.3. Expected Output

```text
attempt=1 deliveryCount=1 redelivered=false deltaMs=-1
attempt=2 deliveryCount=2 redelivered=true  deltaMs≈1000
attempt=3 deliveryCount=3 redelivered=true  deltaMs≈2000
attempt=4 deliveryCount=4 redelivered=true  deltaMs≈3000
PASS: eventId=probe-... reached DLQ
```

These values are an **expected illustration**, not output executed in the current environment. Actual delays are not exact to the millisecond. If a 5th delivery occurs, first verify the effective configuration on the exact **address**, check for another consumer, redistribution, or a higher-priority `max-delivery-attempts` setting.

## 7. Varying One Parameter at a Time to Understand Its Effect

| Experiment | Single change | Reasonable observation |
|---|---|---|
| A — baseline | `delay=1000`, `multiplier=2`, `cap=3000`, `attempts=4`, `jitter=0` | Deliveries around 1s, 2s, 3s; after 4th failure → DLQ |
| B — no delay | `redelivery-delay=0` | Redeliveries may arrive almost immediately; prone to retry thrashing |
| C — flat delay | `redelivery-delay-multiplier=1.0` | Wait remains ~1s for every retry |
| D — lower cap | `max-redelivery-delay=1500` | Expected waits 1s, 1.5s, 1.5s |
| E — collision avoidance | `redelivery-collision-avoidance-factor=0.15` | Waits have jitter; cannot assert exact 1000/2000/3000 |
| F — unlimited | `max-delivery-attempts=-1` | Never auto-moves to DLQ by count; **must stop test manually** |
| G — mid-way success | On 3rd receive call `commit()` instead of rollback | Message is ACKed and does not go to DLQ |

Change one field at a time in `address-setting` and **verify the broker loaded the new config** (check logs/management, reload or restart per deployment) before measuring again. Use a **new message ID for each scenario** or clean the lab queue via an authorized procedure; do not mix retry data from a previous case into the next.

## 8. Operational Limits and Scenarios to Watch

### 8.1. Do Not Assume FIFO Order Is Preserved After Rollback

Artemis only delays **the cancelled message**; other messages can be delivered while it waits. A consumer may process `order-102` before `order-101` when `order-101` rolls back. For workflows requiring order by order ID, design keys/grouping or appropriate concurrency limits; simply increasing delay does not preserve business order.

### 8.2. Delivery Count After a Crash Does Not Always Reflect Every Dispatch

By default, Artemis persists delivery counts only when a message is rolled back, not durably **before every** dispatch. If the broker crashes after dispatch but before rollback, the post-restart receive may not increment the count as expected or `JMSRedelivered` may not reflect the prior attempt. To prioritize flag/count accuracy across crashes, configure inside `<core>`:

```xml
<persist-delivery-count-before-delivery>true</persist-delivery-count-before-delivery>
```

In return, the broker performs an extra journal write on every delivery, impacting throughput. Benchmark and evaluate business goals; **do not** infer that this option makes consumers exactly-once.

### 8.3. Clusters, Failover, and Multiple Consumers

The lab in Section 6 intentionally uses **one broker, one message, one consumer** to measure parameters cleanly. In a network of brokers/cluster, redistribution, failover, or competing consumers can alter ordering and timing; test under your real topology, especially if consistent retry counting across nodes is required. Never use a single-node lab timing table to commit to cluster SLOs without measurements.

### 8.4. Quantifying Load and Choosing Parameters Reasonably

Suppose each retry calls a failing API taking 200 ms. With `delay=0`, one message continuously generates load; 10,000 messages failing together compound the outage. Delay with multiplier and cap reduces retry frequency, while jitter spreads concurrent peaks.

Pick values according to **expected dependency recovery time** and business requirements:

| Constraint | Selection guidance |
|---|---|
| Brief errors of a few hundred ms | Base delay 0.5–2s, moderate multiplier |
| DB/API may take tens of seconds | Larger base, multiplier >1, cap aligned with recovery time |
| Cannot hold poison messages in queue too long | Set finite `max-delivery-attempts`, monitor DLQ, handle separately |
| Many consumers failing simultaneously | Enable moderate collision avoidance factor, measure load |
| Maximum processing time bound | Sum wait intervals + processing + scheduler overhead; test under realistic load |

These ranges are **benchmark starting points**, not universal optima. If an external dependency **cannot** process a payload (schema error, permanent data issue), raising retry counts only delays DLQ routing; instead classify errors and inspect failed messages.

## 9. Quick Review Checklist

Before rolling a policy out to a reliable Artemis broker:

1. `match` matches the **actual address** the Java producer sends to; broker loaded the updated `broker.xml`.
2. `redelivery-delay` is in **ms** and greater than 0 if immediate retries must be avoided.
3. `redelivery-delay-multiplier` and `max-redelivery-delay` are chosen together; do not confuse time cap with attempt limit.
4. `max-delivery-attempts` has a finite value per operational needs; understand **the first delivery is already counted**.
5. A valid `dead-letter-address` with a receiving queue exists; without it, messages may be **discarded** after exhausting attempts.
6. Test `rollback()` across attempts 1–4 comparing `JMSXDeliveryCount`, timing, and DLQ; also test `commit()` on an intermediate attempt.
7. With multiple consumers, check jitter, message order, and synchronized retry spikes; for broker crashes/clusters, assess delivery count accuracy.
8. Monitor failed messages, redelivery rate, waiting/scheduled messages, DLQ backlog, and actual wait times. Separate alerts for permanent errors from transient dependency failures.

**Conclusion:** `redelivery-delay` sets the initial wait, `redelivery-delay-multiplier` scales subsequent waits, `max-redelivery-delay` caps growth, `redelivery-collision-avoidance-factor` avoids synchronized retry storms, and `max-delivery-attempts` terminates the loop by moving to the DLQ after enough failures. Truly reliable configuration requires verifying **both timing intervals and the stopping point**, not just seeing a consumer receive a message again.

## Official Documentation

1. [Apache Artemis 2.57.0 — Message Redelivery and Undelivered Messages](https://artemis.apache.org/components/artemis/documentation/latest/undelivered-messages.html): calculating delay, multiplier, collision avoidance, DLQ thresholds, and delivery count persistence limits.
2. [Apache Artemis — Address Settings](https://artemis.apache.org/components/artemis/documentation/latest/address-settings.html): `address-setting`, `match`, per-address policies, and parameters.
3. [Apache Artemis — Configuration Reference](https://artemis.apache.org/components/artemis/documentation/latest/configuration-index.html): default values and `persist-delivery-count-before-delivery`.
4. [Apache Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): `ANYCAST` configuration and how addresses and queues differ.
5. [Apache Artemis — Consumer Flow Control](https://artemis.apache.org/components/artemis/documentation/latest/flow-control.html): `consumerWindowSize` and effects of client-side prefetch.
