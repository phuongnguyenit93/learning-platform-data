# Designing Retry Schedules to Avoid Hot Loops and Retry Storms

> **Chapter:** Redelivery and DLQ  
> **Focus:** Designing **bounded redelivery schedules with backoff and jitter** for consumers on Apache ActiveMQ Artemis; spotting hot loops, preventing retry storms when downstream services fail simultaneously, and routing unprocessable messages to a dead-letter queue (DLQ) for controlled handling. Includes a comparison with how ActiveMQ Classic controls redelivery.

## 1. When Rollback Becomes a Failure Amplifier

Order Consumer pulls `OrderCreated(O-1001)` and calls the Inventory API. Inventory is returning HTTP 503. The consumer rolls back its JMS session, the broker redelivers the message, the consumer calls Inventory again, and rolls back again. Without a wait interval or attempt cap, **one message can trigger thousands of failed calls** within seconds. When thousands of messages fail together, they contend for connections, CPU, and broker resources, making Inventory even harder to recover.

```mermaid
flowchart LR
    Q["Queue orders.in"] --> C["Consumer"]
    C --> I["Inventory HTTP 503"]
    I --> R["Rollback"]
    R --> Q
    R -. "No delay<br/>loops very fast" .-> C
```

This is a **hot retry loop**: transient errors are amplified into continuous load. If multiple instances retry after exactly 5 seconds at once, you also get a **retry storm / thundering herd**: waves of concurrent calls slamming a recovering service.

A sound retry policy must answer all five questions:

1. **Which errors deserve retries?** HTTP 503/429, timeouts, and connection resets differ from invalid payloads, broken schemas, or permanent permission failures.
2. **When should retries occur?** Initial delay, growth curve, upper cap, and jitter.
3. **How many attempts at most?** Delivery attempts and total acceptable duration before moving to DLQ.
4. **Who orchestrates retries?** Broker redelivery, client library, or business-code retries—avoid nested retry loops.
5. **What to do during widespread downstream outages?** Bound concurrency, pause receiving, circuit-break, and manage backlog instead of merely increasing delay.

**Key distinction:** redelivery is the broker re-sending **the same unacknowledged message** after rollback/consumer failure. It is not the application creating a new message and re-publishing it to the queue; that second approach has a different lifecycle, delivery count, and duplicate risk.

## 2. Lifecycle Diagram of a Failed Message

```mermaid
flowchart TD
    A["Message enters queue"] --> B["Delivery 1"]
    B --> C{"Processing succeeded?"}
    C -->|"Yes"| OK["Commit / acknowledge"]
    C -->|"No"| D["Rollback / cancel delivery"]
    D --> E{"Attempts left?"}
    E -->|"Yes"| F["Compute redelivery delay<br/>backoff + jitter"]
    F --> G["Hold message for redelivery<br/>until due"]
    G --> C2["Next delivery"]
    C2 --> C
    E -->|"Exhausted"| DLQ["Dead-letter address / DLQ"]
```

In Artemis, **address settings** specify max delivery attempts, redelivery delay, multiplier, delay cap, and collision avoidance factor. When a consumer rolls back a transacted session or the provider reclaims unacknowledged deliveries, the broker schedules redelivery using message state and address/queue policy.

Remember: **rollback does not mean the message vanished**. The broker may hold the message waiting for redelivery, temporarily absent from ready-to-deliver counts. Exact redelivery timing also depends on the scheduler, consumer count, flow control, prefetch, and broker load.

### 2.1. Durations to Keep Separate

| Duration | Measured from when? | Related to |
|---|---|---|
| **Processing duration** | Consumer receives message until attempt succeeds/fails | HTTP/DB timeouts, CPU, locks, thread pools |
| **Redelivery delay** | After failed delivery per broker mechanics | When message becomes eligible again |
| **End-to-end age** | Producer emits event until completion or DLQ | Business SLA, TTL, data freshness |
| **Outage duration** | Dependency stops responding until healthy again | Wasted retries and storm risk |

A "retry every 30 seconds" schedule does not mean total processing time is 30 seconds: each attempt also consumes processing time and consumer availability. TTL/expiry can expire a message before its retry budget finishes.

## 3. Capped Exponential Backoff Formula and Jitter

Suppose initial delay `D₀ = 2 seconds`, multiplier `m = 2`, cap `Dmax = 30 seconds`. For the `k`-th **redelivery**, `k >= 1`, nominal delay is:

\[
D_k = \min\left(D_{\max},\, D_0 \times m^{k-1}\right)
\]

With `max-delivery-attempts = 6` in the example, the budget includes **one initial delivery and up to five redeliveries** before ending in success or moving to the DLQ per policy. Illustrative table **without jitter and without processing time**:

| Delivery | Delay before this delivery | Earliest elapsed time from start | If still failing |
|---|---:|---:|---|
| 1 | 0 sec | 0 sec | Wait 2 sec |
| 2 | 2 sec | ~2 sec | Wait 4 sec |
| 3 | 4 sec | ~6 sec | Wait 8 sec |
| 4 | 8 sec | ~14 sec | Wait 16 sec |
| 5 | 16 sec | ~30 sec | Wait 30 sec |
| 6 | 30 sec | ~60 sec | Budget exhausted; move to DLQ if still failing |

This schedule is **capped and bounded in attempts**; wait intervals do not grow infinitely. If processing still fails after 6 attempts, keeping the message indefinitely only bloats queues and hides permanent errors.

### 3.1. Jitter Prevents Many Messages from Waking Up Together

If all messages fail at 10:00:00 with a fixed 2-second delay, thousands become eligible simultaneously at 10:00:02. **Jitter** spreads out redelivery eligibility times. With an illustrative collision-avoidance factor of `0.15`, waits vary around the nominal delay—for example, around 2 seconds rather than all firing at exactly 2,000 ms. Spread width, order of applying the cap, and exact results depend on the broker implementation/version.

**Jitter does not reduce total failed messages needing work**; it primarily flattens concurrent spikes. If the backend stays unhealthy, add concurrency limits, circuit breakers, and throughput caps.

### 3.2. Retry Schedule Length Must Come from Business Goals

Do not pick `10` or `100` attempts simply because it sounds safe. For example:

- Shipment-status updates for a dashboard can tolerate waiting several minutes.
- Payment-confirmation events require tighter latency bounds and manual reconciliation paths when outcomes are uncertain.
- Non-real-time batch orchestration events can use minute- or hour-scale schedules, provided retention/TTL and backlog limits are accounted for.

Define a **retry budget** covering attempt count, total wait time, per-attempt timeout, concurrency, and allowed resource footprint. When expected total time exceeds SLA, consider transitioning early to pending/manual review rather than retrying blindly.

## 4. Configuring Artemis: Redelivery Delay, Multiplier, Cap, Jitter, and DLQ

This example targets a running Artemis instance with `broker.xml`. The snippets below are **child elements of `<core>`** to insert into existing `<addresses>` and `<address-settings>` blocks; do not create duplicate wrapper blocks if they already exist.

```xml
<!-- Inside existing <addresses> -->
<address name="lab.retry.orders">
    <anycast>
        <queue name="lab.retry.orders"/>
    </anycast>
</address>
<address name="DLQ">
    <anycast>
        <queue name="DLQ"/>
    </anycast>
</address>

<!-- Inside existing <address-settings> -->
<address-setting match="lab.retry.orders">
    <dead-letter-address>DLQ</dead-letter-address>
    <max-delivery-attempts>6</max-delivery-attempts>
    <redelivery-delay>2000</redelivery-delay>
    <redelivery-delay-multiplier>2.0</redelivery-delay-multiplier>
    <max-redelivery-delay>30000</max-redelivery-delay>
    <redelivery-collision-avoidance-factor>0.15</redelivery-collision-avoidance-factor>
</address-setting>
```

### 4.1. Exact Meaning of Each Field

| Setting | Meaning in Artemis | Effect on designed schedule |
|---|---|---|
| `match="lab.retry.orders"` | Applies policy to matching address name/pattern | Only the lab queue branch matches |
| `dead-letter-address` | Target address when delivery attempts are exhausted or dead-lettered | `DLQ`; needs a queue binding to store messages |
| `max-delivery-attempts` | Max deliveries before failed processing moves to dead-letter | `6` attempts including the first |
| `redelivery-delay` | Base redelivery delay, in milliseconds | `2000 ms` |
| `redelivery-delay-multiplier` | Multiplier for subsequent deliveries | `2.0` |
| `max-redelivery-delay` | Nominal upper cap as backoff grows | `30000 ms` |
| `redelivery-collision-avoidance-factor` | Allows random timing spread to keep many messages from arriving at the exact same instant | `0.15` |

Do not confuse `dead-letter-address` with `expiry-address`. **DLQ** handles messages failing policy processing; **expiry** handles messages exceeding their lifespan. If a message's TTL is shorter than the retry window, it can expire before reaching its final delivery attempt.

**DLQ prerequisites:** a dead-letter receiving address/queue must exist with the proper routing type and permissions. Declaring `<dead-letter-address>DLQ</dead-letter-address>` without a valid binding may prevent messages from landing where operators expect. If multiple source queues forward into a shared DLQ, preserve enough origin metadata to trace and replay accurately.

### 4.2. Configuration Caveats to Verify

1. **Per-address policy:** if a source address has multiple queues or a wildcard matches multiple addresses, they share the policy—always cross-check against routing topology.
2. **Attempt limit:** counted per Artemis delivery semantics; do not equate `max-delivery-attempts=6` with "six retries after the initial delivery."
3. **Backoff/jitter:** the timing table is nominal; the broker does not guarantee millisecond-exact delivery. Verify on your actual broker version.
4. **Persistence:** use persistent messages and durable broker storage to retain scheduled redeliveries/backlogs across restarts. Journal and disk config still dictate real durability.
5. **Changing policy with backlog present:** existing delivery counts, scheduled deliveries, and `broker.xml` edits may not recalculate retroactively as expected. Test changes in a lab before production.
6. **Permissions:** processing consumers need consume rights; DLQ admin/replay operations need separate permissions. Never grant broad DLQ delete/replay permissions to all consumers.

### 4.3. When to Use One Shared DLQ vs. Separate DLQs

A shared DLQ simplifies observation in a small lab. In production, with high volume or sensitive data, consider **per-domain/address DLQs**, retention policies, RBAC, alert thresholds, and dedicated owners. Never mix failed Payments messages with Audit messages without origin tracking and separate reprocessing workflows.

## 5. Classifying Errors and Deciding "Retry or Not?"

Not every exception deserves a pass through the backoff schedule:

| Error class | Examples | Recommended response |
|---|---|---|
| **Transient** | 503, timeout, connection reset, DB temporarily unavailable | Roll back; let broker redeliver with backoff and retry budget |
| **Throttling** | HTTP 429, downstream returns `Retry-After` | Respect recovery/capacity; if broker only offers static backoff, pause/throttle appropriately |
| **Permanent/data invalid** | Schema mismatch, missing required field, unparseable contract | Quarantine early per policy; avoid burning budget on unrecoverable errors |
| **Authorization/config** | Bad credentials, missing permissions, wrong env endpoint | Alert and pause flow; retrying thousands of messages won't fix config |
| **Uncertain business outcome** | Payment HTTP timeout after downstream may have charged | Reconcile via idempotency key before retrying; blind retry duplicates effects |

If **every** message fails because the backend is down, a per-message retry cap can push the entire backlog into the DLQ. Once a widespread outage is confirmed, **pause consumption** or reduce concurrency to preserve retry budgets until the dependency recovers, instead of forcing every message through six failures.

**Do not use `Thread.sleep(...)` inside each consumer thread as your primary backoff mechanism.** It pins threads, sessions, and connections while merely waiting, lowering capacity for other work and risking pool exhaustion/deadlocks under load. On Artemis, prefer rolling back so the broker schedules redelivery, or use dedicated delay queues/schedulers.

## 6. Jakarta Messaging Lab: Observing Artemis Redeliveries

This lab simulates two message types on `lab.retry.orders`:

- `mode=transient`: simulates errors on the first two attempts; succeeds and calls `commit()` on **delivery 3**.
- `mode=poison`: every attempt fails; once budget runs out, the broker moves the message to `DLQ`.

The application simply calls **rollback** to trigger broker redelivery. It never calls `Thread.sleep`, creates no new messages, and maintains no custom attempt counter. `JMSXDeliveryCount` is read from the message when supplied by the broker/provider, and `JMSRedelivered` indicates whether JMS considers it a redelivery.

### 6.1. Maven and Environment

Uses Java 17, Maven, and the Artemis Jakarta client. Use a client version tested compatible with your broker; the version below simply pins the lab dependency:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab.messaging</groupId>
    <artifactId>artemis-redelivery-lab</artifactId>
    <version>1.0.0</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <artemis.version>2.38.0</artemis.version>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>artemis-jakarta-client</artifactId>
            <version>${artemis.version}</version>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.3.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

The broker must have `broker.xml` from Section 4 loaded with `lab.retry.orders` and `DLQ`. Create `src/main/java/RetryScheduleLab.java`:

```java
import jakarta.jms.Connection;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.MessageConsumer;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.UUID;
import java.util.concurrent.TimeUnit;

public final class RetryScheduleLab {
    private static final String QUEUE = "lab.retry.orders";

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                "Usage: send transient|poison  OR  consume <seconds>");
        }

        String brokerUrl = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://localhost:61616");
        String user = System.getenv().getOrDefault("BROKER_USER", "lab");
        String password = System.getenv("BROKER_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Set BROKER_PASSWORD");
        }

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);
        Connection connection = factory.createConnection(user, password);
        try {
            if ("send".equals(args[0])) {
                if (!"transient".equals(args[1])
                        && !"poison".equals(args[1])) {
                    throw new IllegalArgumentException("Unknown mode");
                }
                sendOne(connection, args[1]);
            } else if ("consume".equals(args[0])) {
                int seconds = Integer.parseInt(args[1]);
                if (seconds < 1 || seconds > 180) {
                    throw new IllegalArgumentException("seconds in 1..180");
                }
                consumeFor(connection, seconds);
            } else {
                throw new IllegalArgumentException("Unknown action");
            }
        } finally {
            connection.close();
            factory.close();
        }
    }

    private static void sendOne(Connection connection, String mode)
            throws JMSException {
        Session session = connection.createSession(
                false, Session.AUTO_ACKNOWLEDGE);
        try {
            Queue queue = session.createQueue(QUEUE);
            MessageProducer producer = session.createProducer(queue);
            try {
                producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                producer.setTimeToLive(0L);
                String id = UUID.randomUUID().toString();
                TextMessage message = session.createTextMessage(
                        "Demo retry " + id);
                message.setStringProperty("eventId", id);
                message.setStringProperty("failureMode", mode);
                producer.send(message);
                System.out.printf(
                        "SENT eventId=%s mode=%s time=%d%n",
                        id, mode, System.currentTimeMillis());
            } finally {
                producer.close();
            }
        } finally {
            session.close();
        }
    }

    private static void consumeFor(Connection connection, int seconds)
            throws JMSException {
        Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
        try {
            Queue queue = session.createQueue(QUEUE);
            MessageConsumer consumer = session.createConsumer(queue);
            try {
                connection.start();
                long deadline = System.nanoTime()
                        + TimeUnit.SECONDS.toNanos(seconds);

                while (System.nanoTime() < deadline) {
                    Message message = consumer.receive(1000L);
                    if (message == null) {
                        continue;
                    }

                    String id = message.getStringProperty("eventId");
                    String mode = message.getStringProperty("failureMode");
                    int attempt = message.propertyExists("JMSXDeliveryCount")
                            ? message.getIntProperty("JMSXDeliveryCount")
                            : (message.getJMSRedelivered() ? 2 : 1);

                    boolean fail = "poison".equals(mode)
                            || ("transient".equals(mode) && attempt < 3);
                    System.out.printf(
                            "DELIVERY time=%d eventId=%s mode=%s"
                            + " count=%d redelivered=%s%n",
                            System.currentTimeMillis(), id, mode, attempt,
                            message.getJMSRedelivered());

                    if (fail) {
                        // Broker schedules redelivery; DO NOT sleep / resend.
                        session.rollback();
                        System.out.println("ROLLED_BACK eventId=" + id);
                    } else {
                        // Illustrates success; production commits ONLY AFTER
                        // business side effects succeed.
                        session.commit();
                        System.out.println("COMMITTED eventId=" + id);
                    }
                }
            } finally {
                consumer.close();
            }
        } finally {
            session.close();
        }
    }
}
```

**Limitations of the example:** `attempt < 3` merely simulates errors to reveal the retry schedule; production must classify failures by dependency state, data validity, and recoverability—never assume business issues resolve themselves based on delivery count. The code performs no database side effects and therefore does not simulate DB atomicity; in real deployments consumers still need idempotency.

### 6.2. Run Commands

On Bash/WSL:

```bash
export BROKER_URL='tcp://localhost:61616'
export BROKER_USER='lab'
export BROKER_PASSWORD='replace-with-local-secret'

# Test 1: transient error, succeeds on delivery 3.
mvn -q compile exec:java -Dexec.mainClass=RetryScheduleLab -Dexec.args="send transient"
mvn -q compile exec:java -Dexec.mainClass=RetryScheduleLab -Dexec.args="consume 20"

# Test 2: permanent error, verify DLQ after exhausting budget.
mvn -q compile exec:java -Dexec.mainClass=RetryScheduleLab -Dexec.args="send poison"
mvn -q compile exec:java -Dexec.mainClass=RetryScheduleLab -Dexec.args="consume 100"
```

On PowerShell, set `$env:BROKER_URL = 'tcp://localhost:61616'`, `$env:BROKER_USER = 'lab'`, and `$env:BROKER_PASSWORD = '...'` and run the same Maven commands. Across both tests, make sure the lab queue has no leftover messages or note `eventId` to distinguish runs. Only purge the dedicated test queue when discarding test data intentionally; never purge a shared DLQ containing events from other systems.

### 6.3. Interpreting the Output

Timing example is **illustrative only** (jitter, processing time, and scheduling cause actual times to vary):

```text
SENT eventId=... mode=transient time=...
DELIVERY time=T0   ... count=1 redelivered=false
ROLLED_BACK
DELIVERY time=T0+~2s ... count=2 redelivered=true
ROLLED_BACK
DELIVERY time=T0+~6s ... count=3 redelivered=true
COMMITTED
```

With `poison`, expect spaced deliveries until after the 6th rollback, when Artemis moves the message to `DLQ` per policy. Inspect **messages/queues in broker management** rather than relying only on application logs. If the consumer stops before six deliveries or the broker did not load the config, the message may remain in the source queue, stay scheduled, or fail to reach the DLQ.

**Do not compare timestamps with exact equality:** 2–4–8–16–30 second backoffs are nominal; jitter, rollback time, load, and flow control alter observed intervals. `consume 100` is a lab window, not a broker-guaranteed SLA.

### 6.4. Mandatory Verification Table

| Test | Expected count | Queue after test | Evidence |
|---|---|---|---|
| `transient` | Fail 1; fail 2; succeed 3 | Message leaves source, does not enter DLQ for this case | Same `eventId` across three DELIVERY lines, ending with `COMMITTED` |
| `poison` | Fail on every delivery up to limit | Message arrives in `DLQ` when policy and binding are valid | Rollback logs, delivery count, message with `eventId` in DLQ |
| Broker restart during wait delay | Depending on policy/persistence, message must recover | Source or scheduled state, then resumes routing | Persistent message, data volume, broker logs, and ID |
| Consumer completely stopped during outage | No new rollbacks | Message/backlog persists and waits | Consumer count, ready/scheduled count, age |

To avoid mutating data during inspection, use **browse** in the console/management API. A consumer calling `receive` and `commit` consumes the message and should not be used just to "peek at the DLQ."

## 7. How Retry Storms Form Despite Backoff

A valid **per-message** backoff does not automatically protect the system under high message volume. Suppose `100 new messages/sec` arrive and downstream handles at most `120 requests/sec`. If every independent attempt fails with probability `p` up to six attempts, expected attempts **per message** in a simplified model are:

\[
E[A] = 1 + p + p^2 + p^3 + p^4 + p^5
\]

| Failure probability per attempt (assumed independent) | Expected attempts / message | Equivalent attempt load at 100 new msgs/sec* |
|---|---:|---:|
| `p=0` | 1.00 | ~100/s |
| `p=0.30` | ~1.43 | ~143/s |
| `p=0.90` | ~4.69 | ~469/s |
| `p=1` | 6.00 | ~600/s |

*Equivalent load is a steady-state long-run average assuming the queue is served adequately; it is **not** an instantaneous RPS forecast under delay/jitter, and real failure probabilities are correlated rather than independent. Even so, it shows how retries can push total request rate past backend capacity and prolong outages.*

If HTTP client code also retries three times inside one JMS delivery while Artemis permits six deliveries, **one event can generate up to 18 downstream calls**. Adding SDK/database retries multiplies it further. Therefore designate **one primary retry-owning layer** and a pipeline-wide budget.

### 7.1. Layered Storm-Prevention Controls

| Mechanism | Where applied | Purpose |
|---|---|---|
| **Capped exponential backoff** | Artemis address settings | Slows retry cadence per message |
| **Jitter/collision avoidance** | Artemis redelivery policy | Flattens synchronized spikes when many messages fail together |
| **Max delivery attempts + DLQ** | Broker | Stops infinite hot loops and isolates poison messages |
| **Consumer/concurrency limits** | Consumer deployment / pool | Keeps total downstream requests within capacity |
| **Circuit breaker & consumer pause** | Application/operations | Stops generating failing calls during confirmed downstream outage |
| **Rate limiting/token bucket** | Worker/API client/gateway | Caps traffic even when backlog is huge |
| **Health checks, queue pressure alerts** | Monitoring | Detects retry storms and growing backlogs early |
| **Idempotency** | Consumer and downstream side effects | Prevents duplicate business effects upon redelivery |

**Caveat:** reducing consumers or pausing completely increases backlog and latency. That may be the right choice when a dependency is down, provided you track broker storage, retention/TTL, business SLAs, and recovery timing so you do not turn an outage into message loss via expiry or disk exhaustion.

### 7.2. How Should a Circuit Breaker Intervene?

When Inventory suffers a widespread outage:

1. Workers track 503/timeout rates and trip the circuit breaker at a threshold.
2. Gracefully pause/reduce fetching new messages on affected consumers; finish or roll back in-flight deliveries.
3. Retain backlog on the broker using persistent storage while watching queue depth and disk/paging.
4. Once Inventory recovers, reopen with a **ramp-up**: gradually increase active consumers or request rate with jitter and load caps.
5. Watch retry failure rate and DLQ; drop back into protective mode if errors resume.

Avoid having every replica open and close in lockstep under heavy load; tune thresholds, measurement windows, and randomization to prevent "open → overload → close → open" oscillations.

## 8. DLQ Is a Controlled Retry Exit, Not Error Erasure

For a **poison message** (unprocessable due to bad payload or fixed bug), retrying repeatedly only burns capacity. The DLQ separates that message from the main consumer stream so valid messages are not stuck behind a permanent failure.

What matters most after DLQ routing is identifying **root cause, owner, and replay policy**. A message in the DLQ has not been successfully processed; it is an **actionable state**.

### 8.1. Organizing DLQ Operations

| Stage | Action | What to preserve |
|---|---|---|
| **Detect** | Alert on DLQ growth, message age exceeding threshold, or many sources failing | Timestamp, source queue, event ID, error group |
| **Triage** | Separate invalid payload, code bug, dependency outage, auth/config | Sanitized exception/stack trace, application version |
| **Remediate** | Fix payload/schema/code/config or dependency; test beforehand | Root cause, rollout version, owner |
| **Controlled retry** | Select exact messages in small batches; enforce rate limit/ownership | Event ID, copy count, business state, replay time |
| **Reconcile** | Verify commit/ack, consumer logs, DB effects | No duplicate effects, no return to DLQ |
| **Archive/delete** | Follow retention and approval rules | Handling evidence, audit trail |

Never auto-replay the entire DLQ continuously back to the source queue. While a bug remains unfixed, messages cycle **source → retries → DLQ → replay → source** endlessly—an operational hot loop.

### 8.2. Where Might a "Missing" Message Be?

After a consumer rollback, a message can be:

- Waiting for its scheduled redelivery, not yet available to `receive()`.
- Being delivered to another consumer.
- Already committed/acked by another worker.
- Moved to the DLQ after exceeding the attempt budget.
- Expired by TTL and handled under a separate expiry policy.

When investigating, do not check only **ready** message counts. Include **scheduled count**, **delivering count**, consumer count, messages added/acknowledged, DLQ/expiry queues, and message ID/tracing to pinpoint exact state.

## 9. Comparing Artemis and ActiveMQ Classic Retry Schedules

This difference easily causes bugs during broker migration. **Artemis** typically configures redelivery policy on the broker via `address-setting`. In **ActiveMQ Classic**, the common approach configures **`RedeliveryPolicy` on the client**, depending on the JMS/OpenWire client and version; Classic can also use a broker-side redelivery plugin or dead-letter policies if deployed.

**Classic Java client** example illustrating common setting names (pick the `javax.jms` or `jakarta.jms` artifact matching your installed client; policy config only shown):

```java
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.RedeliveryPolicy;

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://localhost:61616");
RedeliveryPolicy policy = factory.getRedeliveryPolicy();
policy.setInitialRedeliveryDelay(2000L);
policy.setRedeliveryDelay(2000L);
policy.setUseExponentialBackOff(true);
policy.setBackOffMultiplier(2.0);
policy.setMaximumRedeliveryDelay(30000L);
policy.setMaximumRedeliveries(5);
policy.setUseCollisionAvoidance(true);
policy.setCollisionAvoidancePercent((short) 15);
```

**Counting note:** Classic `maximumRedeliveries` specifies **redeliveries**, whereas Artemis `max-delivery-attempts` specifies total **delivery attempts**. Do not copy `6` from Artemis straight into Classic and assume identical attempt counts. In Classic, DLQ routing on exhaustion depends on the broker dead-letter strategy and client poison acknowledgment handling; `ActiveMQ.DLQ` is a common default, not an unconditional rule for every deployment.

### 9.1. Operational Differences

| Aspect | ActiveMQ Artemis | ActiveMQ Classic |
|---|---|---|
| Typical delay control | Broker `address-settings` | JMS/OpenWire client `RedeliveryPolicy` |
| Sample setting names | `redelivery-delay`, `redelivery-delay-multiplier`, `max-redelivery-delay` | `initialRedeliveryDelay`, `redeliveryDelay`, `useExponentialBackOff`, `backOffMultiplier` |
| Collision avoidance | `redelivery-collision-avoidance-factor` | `useCollisionAvoidance`, `collisionAvoidancePercent` |
| Attempt cap | `max-delivery-attempts`: total delivery attempts | `maximumRedeliveries`: redelivery count |
| DLQ | Broker `dead-letter-address` and queue binding | Broker dead-letter strategy/policy |
| Consistency point | Address match/routing and broker instance config | Redelivery policy across **all clients** of that type, plus broker policy |

Swapping `ConnectionFactory` from Classic to Artemis without porting retry policies can drastically alter behavior: hot loops appear, attempt counts differ, or messages hit a different DLQ. During migration, build a **timeline table of attempts and rollback behavior** on both systems and verify with tests rather than comparing property names alone.

## 10. Production Retry Storm Playbook

### 10.1. Indicators

- Rollback/redelivery rate spikes while successfully committed messages drop.
- The same `eventId` floods logs across multiple consumers.
- Backend 429/503 responses rise, connection pools saturate, and thread counts climb.
- Queue scheduled/ready/delivering counts grow and message wait time increases.
- DLQ grows steadily once attempt budgets exhaust; disk/paging pressure threatens the broker.

### 10.2. Ordered Response Steps

1. **Isolate:** identify source address/queue, failure mode, downstream service, message IDs, and start time. Separate a few poison messages from a full dependency outage.
2. **Shed load immediately:** reduce consumer concurrency/rate limits; if downstream is completely down, pause consumers cleanly instead of burning retry budgets.
3. **Verify config:** which policy actually matches the queue? Do delay/multiplier/cap/jitter and limits match the intended deployment? Are nested client/HTTP retries multiplying calls?
4. **Preserve data:** keep persistent backlogs intact; monitor TTL/expiry, disk/paging limits, DLQ bindings, and alerts. Never "fix" by purging queues or deleting journals.
5. **Restore dependency:** fix config/bug, test one message in isolation, ensure consumers are idempotent for partially processed events.
6. **Gradual ramp-up:** start a few consumers first, cap RPS, and watch error rates; scale up only once downstream stabilizes.
7. **Handle DLQ:** filter eligible batches, verify event IDs and side effects, rate-limit replay after root cause fix, and record audit trail.
8. **Prevent recurrence:** run chaos/fault-injection tests for outages, alert on retry ratios and backlog age, and assign DLQ owners and SLAs.

### 10.3. Metrics to Inspect Together

| Metric | Why it is needed |
|---|---|
| `messagesAdded`, `messagesAcknowledged` | Compare ingress against successful processing throughput |
| Ready/scheduled/delivering counts | Separate waiting new work, waiting retries, and in-flight work |
| Redelivery count/rate, `JMSXDeliveryCount` | Spot looping messages and total retry pressure |
| DLQ count, oldest age, growth rate | Spot unprocessable failures and dwell time |
| Consumer count, processing p95/p99 | Correlate concurrency with processing latency |
| Downstream 429/503/timeouts, RPS | Confirm whether backoff protects the dependency or overloads it |
| Broker memory/paging/disk, journal latency | Assess risk of backlog outgrowing storage |

Do not treat `JMSRedelivered=true` as proof that business work already executed: the message might have been delivered and the consumer died **before starting any side effect**. Likewise, `JMSRedelivered=false` does not prove the producer didn't send a duplicate event with a different `JMSMessageID`. Use business `eventId` for idempotency.

## 11. Anti-Patterns to Avoid

| Anti-pattern | What happens | Fix |
|---|---|---|
| `while(true) { receive(); rollback(); }` with zero delay | Continuous hot loop | Broker backoff + DLQ budget |
| `Thread.sleep` inside every consumer on error | Ties up threads, sessions, and connections; backlog unmanaged | Let broker schedule retries and limit concurrency |
| HTTP retries 3x **inside** each JMS delivery while broker retries 6x | Can multiply to 18 calls/event | Design total retry budget and single owning layer |
| Retrying all errors | Permanent schema/auth errors jam the queue | Classify errors; quarantine or fix config |
| Identical fixed delay across all replicas | Thundering herd | Jitter, ramp-up, rate limiting |
| Infinite retries with no DLQ | Poison messages accumulate or hold processing debt forever | Max attempts and owned DLQ |
| `max-delivery-attempts` too low during widespread outage | Floods DLQ even during brief dependency downtime | Pause/throttle consumers, incident recovery plan |
| Re-sending a new message on every error | Resets delivery count; risks duplicates/loops | Roll back for broker redelivery; requeue only via deliberate workflows |
| Replaying entire DLQ immediately after deploy fix | Causes spike and renewed failures | Rate-limited batch replay, verify idempotency |
| Monitoring only ready queue depth | Misses scheduled, delivering, and DLQ states | Observe full message lifecycle |

## 12. Applied Exercises and Analysis Questions

**Exercise 1 — Timing Schedule.** With delay 2 s, multiplier 2, cap 30 s, max attempts 6, compute nominal delays and earliest times of each delivery. If each attempt runs for 1.5 seconds before rolling back, how much total extra time is added from the first attempt until entering the DLQ?

**Exercise 2 — Jitter and Synchronized Failures.** Send 500 messages simultaneously hitting HTTP 503. Compare redelivery timings with `redelivery-collision-avoidance-factor=0` vs. `0.15`, measuring peak RPS and 503 rate. Why doesn't jitter replace rate limiting?

**Exercise 3 — Proving Broker Redelivery.** Run `send transient` then `consume 20`; record timestamps, `eventId`, `JMSXDeliveryCount`, and `JMSRedelivered`. Explain why neither `Thread.sleep` nor sending a new message is needed.

**Exercise 4 — Poison Message.** Run `send poison` and `consume 100`. Verify the message in the DLQ, preserving its event ID and checking source queue metadata. Document a safe replay procedure **after** the handler bug is fixed.

**Exercise 5 — Overlapping Budgets.** JMS broker permits six attempts; HTTP client permits three attempts per delivery. Calculate maximum calls to Inventory for one event. Propose how to reduce total calls when Inventory returns 503 for 15 minutes.

**Exercise 6 — Pause Decision.** A queue holds 20,000 persistent messages, downstream is down, 20 GB disk remains, and SLA is 30 minutes. Design pause/throttle, backoff, storage alerts, resume criteria, and DLQ policy without dropping valid events.

**Exercise 7 — Classic → Artemis Migration.** Explain why Classic `maximumRedeliveries=5` usually corresponds to **at most six deliveries** in a simple model, whereas Artemis needs `max-delivery-attempts=6`. Propose a verification test instead of relying only on setting names.

### Design Checklist

- [ ] Clearly classify transient, permanent, throttling, and uncertain-outcome errors.
- [ ] Choose initial delay, multiplier, cap, and jitter; document expected retry timeline.
- [ ] Configure **max delivery attempts**, DLQ binding, and an accountable owner.
- [ ] Account for **total attempts** when retries exist across multiple layers (HTTP/JMS/SDK).
- [ ] Cap concurrency and request rate; define pause/ramp-up strategies for downstream outages.
- [ ] Keep event IDs stable and consumers idempotent; avoid unwittingly creating new messages on rollback.
- [ ] Check TTL/expiry, persistence, scheduled backlog, and broker disk capacity.
- [ ] Test realistic failure/recovery, verifying message IDs, attempt counts, timings, and DLQ.

**Lesson completion criteria:** able to configure Artemis broker-side redelivery delay, exponential backoff, cap, collision avoidance, and DLQ; prove via transaction rollback that transient errors redeliver and succeed while poison messages end in the DLQ; and explain why **retry budget + backpressure + jitter + idempotency** must work together to prevent hot loops and retry storms.
