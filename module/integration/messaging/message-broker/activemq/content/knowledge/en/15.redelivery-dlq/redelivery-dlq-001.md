# Distinguishing Client Retry, Broker Redelivery, and Manual Replay

> **Chapter:** Redelivery and DLQ  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — Apache ActiveMQ Classic, ActiveMQ Artemis, and Java/JMS.  
> **Main Scope:** A failed message can be retried **directly inside the application**, **redelivered by the broker**, or **replayed by an operator as a new message**. These three mechanisms differ in their starting point, identifiers, counters, and operational responsibilities.

## 1. Three Actions That Look Similar but Have Different Consequences

Suppose a consumer receives the `PrepareShipment` command with `eventId = E-100` and calls the warehouse system. The first call returns HTTP 503. There are three ways to handle it:

1. **Client retry (local retry):** Keep the message currently delivered to the consumer; call the warehouse API a few more times before deciding whether to JMS `commit()` or `rollback()`.
2. **Broker redelivery:** End the failed processing attempt with `rollback()`, `Session.recover()` where appropriate, or a connection loss while unacknowledged; an eligible message is redelivered by the broker/client to a consumer according to the redelivery policy.
3. **Manual replay:** The message has already entered the DLQ or resides in another storage source; an operator investigates the root cause and **actively re-sends** it to the processing destination. Typically, this is a new publish operation, creating a new `JMSMessageID`.

~~~mermaid
flowchart TD
    A[(Main queue)] --> B[Consumer receives E-100]
    B --> C{Processing succeeded?}
    C -->|Yes| D[Commit / ACK]
    C -->|Transient error| E{Local retry budget left?}
    E -->|Yes| F[Retry business call within same delivery]
    F --> C
    E -->|Exhausted| G[Rollback / unacknowledged]
    G --> H[Redelivery per broker/client policy]
    H --> I{Limit exceeded?}
    I -->|Not yet| A
    I -->|Eligible for dead-letter| J[(DLQ)]
    J --> K[Investigate and fix root cause]
    K --> L[Controlled manual replay]
    L --> A
~~~

**Goal of this lesson:** After observing the three cases, you must be able to answer accurately *who decides to retry*, *whether the message is redelivered or remains at the consumer*, *when the delivery count changes*, *what gets ACKed/committed*, and *how to avoid duplicate side effects*.

### Identification Matrix

| Criterion | Client retry inside handler | Broker redelivery | Manual replay |
|---|---|---|---|
| Who decides? | Application code processing the message | Delivery/unacknowledged/rollback cycle together with broker/provider policy | Operator, runbook, or controlled replay tool |
| Is there a new JMS delivery? | **No** between local attempts | **Possibly** a new delivery of an unacknowledged message | **Yes**, usually a newly published message |
| `JMSMessageID` | Remains unchanged within the same delivery | Usually the same message stored by the broker | Usually **changes** due to republishing as a new message |
| Business `eventId` | Must remain unchanged | Must remain unchanged | Should **remain unchanged** if it is still the same event/command |
| `JMSXDeliveryCount` | Does not increment merely from internal function retries | May increment across broker/provider redeliveries | Starts with the lifecycle of the newly published message; not a historical counter |
| Delay/backoff | Controlled by client code | Controlled by broker/provider policy | Operational procedure, rate limit, and replay timing |
| When errors persist | Risk of holding worker/in-flight too long | May move message to DLQ per max attempts | May create a `DLQ → main → DLQ` loop if replayed improperly |
| ACK boundary | After a successful local attempt; or rollback when budget is exhausted | ACK/commit on the successful delivery | After successful republishing and safe handling of the original in the DLQ |

**Terminology note:** "Client retry" also has a second meaning: **the producer re-sending when `send()/commit()` returns an error or timeout**. That is *producer-side retry*, distinct from consumer-local retry inside the handler. Section 3 distinguishes both so duplicate-send risks are not overlooked.

## 2. State Machine of a Message After a Failed Processing Attempt

A message can be in the following logical states:

~~~text
AVAILABLE  ── delivery ──> IN_FLIGHT
                              │
                 ┌────────────┼───────────────┐
                 │            │               │
           ACK / commit    rollback       connection lost
                 │            │               │
                 ▼            └───────┬───────┘
               DONE                   │
                                      ▼
                         WAITING_FOR_REDELIVERY
                                      │
                     ┌────────────────┴───────────────┐
                     ▼                                ▼
            AVAILABLE (next attempt)         DLQ when eligible
                                                      │
                                              investigate + replay
                                                      │
                                                      ▼
                                            NEW MESSAGE into main
~~~

This is a **conceptual model**, not a fixed set of internal Artemis state names. A message may have already been prefetched/buffered by the client, have its delivery cancelled, expire, or pass through a provider-specific policy. The key point is: **every time the application calls the warehouse API again is not automatically a broker redelivery**, and **manual replay is not a rollback of the same JMS delivery**.

### Counting Example for the Three Mechanisms

Assume `eventId=E-100`, `max-delivery-attempts=3` on Artemis, no other consumers, and no expiry:

| Action | Business API calls | Deliveries seen by broker | Observed `JMSRedelivered` / `JMSXDeliveryCount` |
|---|---:|---:|---|
| Received first time, handler performs 3 local retries then succeeds | 3 | 1 | On the held message, delivery info is still the first delivery |
| Received first time, handler fails and rolls back; received again and rolls back again | 2 (one call per delivery) | 2 | Subsequent delivery usually has `JMSRedelivered=true`, delivery count increases |
| Poison message, rolled back to the limit; operator replays from DLQ | May have been attempted multiple times | Initial attempts end in DLQ; one new message on replay | Replayed message usually has a new `JMSMessageID` and delivery count restarts |

These numbers are observation guidelines, **not a substitute for configuration/experimentation**: redelivery timing, client prefetch, failover, acknowledgement mode, and how `max-delivery-attempts` is counted must be verified against the exact Artemis/Classic product and version. The broker counter does not measure the number of HTTP requests retried internally by the handler.

## 3. Client Retry: Consumer-Local and Producer-Side Are Two Failure Paths

### 3.1. Consumer-Local Retry While Holding an Unacknowledged Message

In a **transacted JMS session**:

~~~java
Message message = consumer.receive(5000);
if (message == null) {
    return;
}

for (int attempt = 1; attempt <= 3; attempt++) {
    try {
        callWarehouseApi(message); // Needs timeout and idempotency key.
        context.commit();         // JMS ACK when processing succeeds.
        return;
    } catch (TransientWarehouseException failure) {
        if (attempt == 3) {
            context.rollback();   // Hand the next attempt over to redelivery.
            return;
        }
        Thread.sleep(200L * attempt);
    }
}
~~~

The snippet above illustrates the **mechanism**, not a standalone program: `TransientWarehouseException` and `callWarehouseApi` are hypothetical business components.

The three `callWarehouseApi()` iterations happen **within the same broker delivery of the message**. If all three fail, `rollback()` makes the message eligible for redelivery. Holding a message too long for retries prevents the worker from picking up other jobs, increases wait time, and can stretch past shutdown deadlines; therefore you must set a budget: number of local attempts, per-request timeout, backoff, and total consumer occupancy time.

**Errors suitable for local retry:** brief HTTP 503, temporary connection drop, DB deadlock likely to clear shortly. **Errors not suitable for local retry:** malformed schema, missing required field, permanently invalid access permissions, non-transitionable business state. Permanent errors require a separate handling path to avoid hot retry loops.

### 3.2. Producer-Side Retry After a Send Error with Uncertain Outcome

Consider two steps:

~~~text
1. Producer sends eventId=E-100
2. Broker persists the message and returns acknowledgement
3. Connection drops right as the client waits for the result
4. Producer observes a timeout
~~~

The producer **does not know for sure** whether the send committed or not. If it sends a new message with `eventId=E-101`, the consumer will not recognize that E-100 and E-101 are the same request. Safe approach:

- Attach **one fixed eventId** to the business event, stored in an outbox or pending send record.
- When retrying the send, **keep the same eventId**; treat duplicate publishing as an expected possibility.
- The consumer enforces idempotency based on `(consumerName, eventId)` or the corresponding business key.
- If DB persistence and message publishing must go together, use a **transactional outbox**; do not assume a database commit and a JMS commit across two systems are automatically atomic.

Producer retry **can create two different broker messages**, both carrying the same `eventId`, because it is a *resend*, not a redelivery of an existing message. When analyzing logs, correlate both **JMSMessageID** and **eventId** to avoid confusing a "new message from producer retry" with an "old message redelivered by the broker".

### 3.3. Local Retry and Broker Redelivery Can Multiply Actual Calls

If the handler retries locally **3 times per delivery**, and the broker allows up to **3 deliveries**, a poison message can cause downstream to be called roughly **9 times** before going to the DLQ. This is only an illustrative calculation with specific limits; it does not depend on the initial message count.

Therefore, do not configure `localAttempts=10` and `max-delivery-attempts=20` simultaneously with no delay: downstream request volume can explode while downstream is failing. Manage a **retry budget** by time, rate limit/circuit breaker, and job deadline.

## 4. Broker Redelivery: Triggers, Delay, Delivery Count, and DLQ

### 4.1. When Does a Redelivery Cycle Begin?

Common triggers in JMS:

1. A consumer in a transacted session calls `rollback()`.
2. The session/connection closes or the process dies while the message is unacknowledged.
3. A receiving session using an appropriate acknowledgment mode calls `Session.recover()` to start redelivering unacknowledged messages.
4. Broker failover or client reconnect causes unacknowledged deliveries to be redelivered.

Behavior depends on the ACK mode. For example, with a synchronous consumer using `AUTO_ACKNOWLEDGE`, the message may already be ACKed when `receive()` returns successfully, so throwing an exception afterward **does not automatically make the broker redeliver**. To demonstrate accurately, the lab uses **`JMSContext.SESSION_TRANSACTED`** and explicitly calls `commit()/rollback()`.

**`JMSRedelivered`** is a provider signal marking that a message may have been delivered previously; **`JMSXDeliveryCount`** is a JMSX property indicating the delivery count reported by the provider. Use these two signals for diagnostics—not as an idempotency key or proof of successful DB write. When manual replay creates a new message, they do not track the business event's history across publish operations.

### 4.2. Artemis Broker and Classic Client Differ in Where Policy Is Placed

**Artemis** provides per-address policies in `broker.xml`:

~~~xml
<address-setting match="lab.retry.orders">
    <dead-letter-address>lab.retry.dlq</dead-letter-address>
    <max-delivery-attempts>3</max-delivery-attempts>
    <redelivery-delay>1000</redelivery-delay>
</address-setting>
~~~

This is the common **broker-side** mechanism in Artemis: after eligible failed deliveries, the broker delays redelivery or routes to the dead-letter address per configuration. The exact meaning of the counter upon consumer disconnect, timeout, or failover also depends on the version and client behavior; observe it on a real broker.

**ActiveMQ Classic** differs: the ActiveMQ client has `RedeliveryPolicy`, configuring `maximumRedeliveries` and delay/backoff. When the client determines that redeliveries have exceeded the policy, it can send a **poison ACK** so the broker applies its dead-letter strategy, typically to `ActiveMQ.DLQ` if the policy has not been changed. Java example with the corresponding ActiveMQ Classic client:

~~~java
// ActiveMQ Classic client illustration; do not use with Artemis JMS factory.
ActiveMQConnectionFactory factory =
    new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");

RedeliveryPolicy policy = factory.getRedeliveryPolicy();
policy.setInitialRedeliveryDelay(1000);
policy.setMaximumRedeliveries(3);
policy.setUseExponentialBackOff(true);
policy.setBackOffMultiplier(2.0);
~~~

The snippet above requires importing `org.apache.activemq.ActiveMQConnectionFactory` and `org.apache.activemq.RedeliveryPolicy`, compatible with the Classic client branch. It is **not** an Artemis `broker.xml` configuration and does not configure an Artemis DLQ.

| Comparison point | ActiveMQ Artemis | ActiveMQ Classic |
|---|---|---|
| Common retry/redelivery policy | Broker `address-settings`: `redelivery-delay`, `max-delivery-attempts` | ActiveMQ client `RedeliveryPolicy` and destination/broker policy |
| Common DLQ mechanism | Broker moves message to configured `dead-letter-address` | Poison ACK + broker dead-letter strategy |
| DLQ name | Configured by administrator; many templates have address/queue `DLQ` | Usually `ActiveMQ.DLQ` under default policy; individual DLQ can be used |
| Verification tools | Queue count, delivering, delivery count, DLQ address/queue | Client redelivery policy, broker advisory/JMX, DLQ strategy |
| Pitfall to avoid | Assuming editing Classic client policy affects Artemis | Assuming Artemis `max-delivery-attempts` is a Classic setting |

Both broker families must handle duplicates, poison messages, and backoff control. **"Broker redelivery" in the diagram is the logical system behavior of continuing to deliver an unacknowledged message; timing, decisions, and protocol handshakes may involve both the broker and client provider**, especially on Classic.

### 4.3. Do Not Equate DLQ with "Message Has Lost Business Value"

The DLQ stores messages that **failed according to the processing policy**, not every message with "bad data." A message can land in the DLQ because:

- The consumer always throws a schema error.
- A downstream API is down longer than the retry budget.
- The consumer lacks permissions or uses the wrong schema version.
- A temporary code bug turns into a poison message.

Some messages only need a code fix and replay; others need payload repair or permanent business rejection. Operators must triage before moving messages out of the DLQ.

## 5. Configuring Artemis for a Lab Observing All Three Mechanisms

The goal is to have a **main queue** and a **dedicated DLQ**, enough to observe delivery count and a new publish during replay.

Assume an Artemis instance is already running on `tcp://127.0.0.1:61616` with a Core acceptor and an account having `send`/`consume` permissions. In `ARTEMIS_INSTANCE/etc/broker.xml`, add the following **inside the existing `<addresses>`**, if there are no name collisions:

~~~xml
<address name="lab.retry.orders">
    <anycast>
        <queue name="lab.retry.orders">
            <durable>true</durable>
        </queue>
    </anycast>
</address>

<address name="lab.retry.dlq">
    <anycast>
        <queue name="lab.retry.dlq">
            <durable>true</durable>
        </queue>
    </anycast>
</address>
~~~

Inside the existing `<address-settings>`, set:

~~~xml
<address-setting match="lab.retry.orders">
    <dead-letter-address>lab.retry.dlq</dead-letter-address>
    <max-delivery-attempts>3</max-delivery-attempts>
    <redelivery-delay>1000</redelivery-delay>
</address-setting>
~~~

Explanation:

- `lab.retry.orders` is the main queue receiving commands via anycast.
- `lab.retry.dlq` is the dead-letter address with a same-named queue to **hold messages moved to the DLQ**.
- `redelivery-delay=1000` is a one-second base delay between redeliveries under this policy, not time the consumer sleeps on its own.
- `max-delivery-attempts=3` limits failed deliveries according to Artemis mechanics. When eligible for dead-lettering, the message is moved to `lab.retry.dlq` instead of retrying forever.
- Not all queues on the broker use this policy: `match` applies to the specified address. If more specific `address-setting` entries exist, check their order and effective result.
- Do not assign `dead-letter-address=lab.retry.dlq` to **the DLQ itself** under this same policy, avoiding a loop if a DLQ consumer fails.

You can add permissions for role `retry-lab` inside the existing `<security-settings>` section:

~~~xml
<security-setting match="lab.retry.#">
    <permission type="send" roles="retry-lab"/>
    <permission type="consume" roles="retry-lab"/>
</security-setting>
~~~

In production, separate permissions for main consumers, DLQ viewers, and replay operators; do not grant bulk republish rights to every consumer. **Do not replace the entire `broker.xml` file with the snippets above**, nor create duplicate root sections; restart the lab instance and confirm both queues and the policy via console/JMX/management.

### 5.1. If the DLQ Does Not Have a Queue Yet

Declaring `<dead-letter-address>` alone is **not enough** for an operator to read messages from a queue. Artemis separates **address** and **queue**; ensure the DLQ address has at least one suitable queue as in the XML above or appropriate auto-create configuration. If the broker uses a wildcard DLQ or different auto-create settings, verify against the actual configuration. Otherwise, messages may not be stored where expected.

### 5.2. Why Use a Dedicated DLQ in the Lab?

Many Artemis templates provide a shared `DLQ`, but using `lab.retry.dlq` isolates a single workflow without mixing failed messages from other applications. Both centralized DLQ and per-address DLQ have valid use cases; choose based on access control, monitoring, retention, and replay requirements.

## 6. Java/JMS: An Experiment Distinguishable by Logs

### 6.1. Build and Run Requirements

The example uses Java 17 and Jakarta Messaging (`jakarta.jms.*`) via the Artemis Jakarta client. In a practice Maven project, pick a client version compatible with your broker/JDK:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <artemis.version>2.33.0</artemis.version>
</properties>
<dependencies>
    <dependency>
        <groupId>org.apache.activemq</groupId>
        <artifactId>artemis-jakarta-client</artifactId>
        <version>${artemis.version}</version>
    </dependency>
</dependencies>
~~~

`2.33.0` is an illustrative version; verify actual client, broker, and JDK compatibility. If using ActiveMQ Classic with `javax.jms.*` or `jakarta.jms.*` on another branch, swap the dependency/packages and broker policy accordingly. Do not plug the Classic client directly into Artemis code without changing the ConnectionFactory.

Set environment variables `ARTEMIS_USER` and `ARTEMIS_PASSWORD` in your run configuration; do not hardcode secrets.

### 6.2. Program Demonstrating Each Mode

Class `RetryModesLab` accepts the following modes:

- `send-local`: sends a message that a consumer will retry **three times within one delivery**.
- `client`: processes the message with local retry, succeeding after two simulated failures, then JMS commits.
- `send-poison`: sends a message that always fails processing.
- `broker`: receives the poison message and rolls back to observe broker redelivery and DLQ routing.
- `replay <eventId>`: after **confirming the root cause is fixed**, reads the matching message from the DLQ and publishes **a new message** to the main queue within **one JMS transaction**.
- `consume-ok`: receives the replayed message, confirms processing, and commits.

~~~java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.UUID;

public final class RetryModesLab {
    private static final String URL = "tcp://127.0.0.1:61616";
    private static final String MAIN_QUEUE = "lab.retry.orders";
    private static final String DLQ = "lab.retry.dlq";

    public static void main(String[] args) throws Exception {
        if (args.length < 1) {
            usage();
            return;
        }
        String user = requiredEnv("ARTEMIS_USER");
        String password = requiredEnv("ARTEMIS_PASSWORD");

        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory(URL);

        try (JMSContext ctx = factory.createContext(
            user, password, JMSContext.SESSION_TRANSACTED)) {

            switch (args[0]) {
                case "send-local" -> send(ctx, "local");
                case "send-poison" -> send(ctx, "poison");
                case "client" -> localRetry(ctx);
                case "broker" -> brokerRedelivery(ctx);
                case "replay" -> {
                    if (args.length != 2) {
                        throw new IllegalArgumentException(
                            "eventId required: replay <eventId>");
                    }
                    replayOne(ctx, args[1]);
                }
                case "consume-ok" -> consumeFixed(ctx);
                default -> usage();
            }
        }
    }

    private static Queue mainQueue(JMSContext ctx) {
        return ctx.createQueue(MAIN_QUEUE);
    }

    private static void send(JMSContext ctx, String scenario)
            throws JMSException {
        String eventId = "E-" + UUID.randomUUID();

        TextMessage message = ctx.createTextMessage(
            "{\"eventId\":\"" + eventId + "\"," +
            "\"operation\":\"PrepareShipment\"}");
        message.setStringProperty("eventId", eventId);
        message.setStringProperty("scenario", scenario);
        message.setIntProperty("manualReplayCount", 0);

        try {
            ctx.createProducer()
                .setDeliveryMode(DeliveryMode.PERSISTENT)
                .send(mainQueue(ctx), message);
            ctx.commit();
            System.out.println("PUBLISHED eventId=" + eventId +
                " JMSMessageID=" + message.getJMSMessageID());
        } catch (Exception failure) {
            ctx.rollback();
            throw failure;
        }
    }

    // Multiple local attempts, but only one receive from the broker.
    private static void localRetry(JMSContext ctx) throws Exception {
        JMSConsumer consumer = ctx.createConsumer(mainQueue(ctx));
        try {
            Message message = consumer.receive(5000);
            if (message == null) {
                System.out.println("Queue is empty.");
                return;
            }
            if (!"local".equals(
                    message.getStringProperty("scenario"))) {
                ctx.rollback();
                throw new IllegalStateException(
                    "Run send-local before running client.");
            }

            printDelivery("FIRST_DELIVERY", message);

            for (int attempt = 1; attempt <= 3; attempt++) {
                try {
                    // Simulate transient API failure twice, succeed on third.
                    if (attempt < 3) {
                        throw new IllegalStateException("HTTP 503 (demo)");
                    }

                    System.out.println(
                        "BUSINESS_OK localAttempt=" + attempt);
                    ctx.commit(); // JMS ACK only once after success.
                    return;
                } catch (IllegalStateException transientFailure) {
                    System.out.println(
                        "LOCAL_RETRY attempt=" + attempt +
                        " error=" + transientFailure.getMessage());
                    if (attempt == 3) {
                        ctx.rollback();
                        return;
                    }
                    Thread.sleep(200L * attempt);
                }
            }
        } finally {
            consumer.close();
        }
    }

    // Each rollback makes the same message eligible for another delivery.
    private static void brokerRedelivery(JMSContext ctx)
            throws JMSException {
        JMSConsumer consumer = ctx.createConsumer(mainQueue(ctx));
        try {
            for (int observed = 0; observed < 8; observed++) {
                Message message = consumer.receive(3500);
                if (message == null) {
                    System.out.println(
                        "No more main messages within timeout.");
                    break;
                }

                printDelivery("BROKER_DELIVERY", message);

                if (!"poison".equals(
                        message.getStringProperty("scenario"))) {
                    ctx.rollback();
                    throw new IllegalStateException(
                        "Run send-poison before running broker.");
                }

                // Unrecoverable error to test broker DLQ.
                System.out.println(
                    "SIMULATED_FAILURE: rollback, no local retry");
                ctx.rollback();
            }
        } finally {
            consumer.close();
        }
    }

    private static void replayOne(JMSContext ctx, String eventId)
            throws JMSException {
        // Restrict characters before putting into a JMS selector.
        if (!eventId.matches("[A-Za-z0-9_-]{1,100}")) {
            throw new IllegalArgumentException("Invalid eventId");
        }

        Queue dlq = ctx.createQueue(DLQ);
        Queue main = mainQueue(ctx);

        JMSConsumer consumer = ctx.createConsumer(
            dlq, "eventId = '" + eventId + "'");

        try {
            Message old = consumer.receive(5000);
            if (old == null) {
                System.out.println("eventId not found in DLQ.");
                return;
            }
            if (!(old instanceof TextMessage oldText)) {
                ctx.rollback();
                throw new IllegalArgumentException(
                    "Demo only replays TextMessage.");
            }

            int previous = old.propertyExists("manualReplayCount")
                ? old.getIntProperty("manualReplayCount") : 0;

            if (previous > 0) {
                ctx.rollback();
                throw new IllegalStateException(
                    "Already replayed before; operator review required.");
            }

            // Demo simulation: code/payload root cause has been fixed.
            // Production requires reviewing actual root cause before replay.
            TextMessage newer = ctx.createTextMessage(oldText.getText());
            newer.setStringProperty("eventId",
                old.getStringProperty("eventId"));
            newer.setStringProperty("scenario", "fixed");
            newer.setStringProperty("originalJmsMessageId",
                old.getJMSMessageID());
            newer.setIntProperty(
                "manualReplayCount", previous + 1);

            ctx.createProducer()
                .setDeliveryMode(DeliveryMode.PERSISTENT)
                .send(main, newer);

            // One JMS transaction: receive from DLQ and send back to main.
            ctx.commit();

            System.out.println(
                "REPLAY_COMMITTED eventId=" + eventId);
            System.out.println(
                "oldJMSMessageID=" + old.getJMSMessageID());
            System.out.println(
                "newJMSMessageID=" + newer.getJMSMessageID());
        } catch (Exception failure) {
            ctx.rollback();
            throw failure;
        } finally {
            consumer.close();
        }
    }

    private static void consumeFixed(JMSContext ctx)
            throws JMSException {
        JMSConsumer consumer = ctx.createConsumer(mainQueue(ctx));
        try {
            Message message = consumer.receive(5000);
            if (message == null) {
                System.out.println("Queue is empty.");
                return;
            }
            printDelivery("AFTER_REPLAY", message);

            if (!"fixed".equals(
                    message.getStringProperty("scenario"))) {
                ctx.rollback();
                throw new IllegalStateException(
                    "Only process messages verified for replay.");
            }

            // Logging only for demonstration; real business logic needs
            // idempotency and success criteria before JMS commit.
            System.out.println("BUSINESS_OK eventId=" +
                message.getStringProperty("eventId"));
            ctx.commit();
        } finally {
            consumer.close();
        }
    }

    private static void printDelivery(String label, Message message)
            throws JMSException {
        int deliveryCount = message.propertyExists("JMSXDeliveryCount")
            ? message.getIntProperty("JMSXDeliveryCount") : -1;

        System.out.printf(
            "%s eventId=%s JMSMessageID=%s redelivered=%s " +
            "JMSXDeliveryCount=%d%n",
            label,
            message.getStringProperty("eventId"),
            message.getJMSMessageID(),
            message.getJMSRedelivered(),
            deliveryCount
        );
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing variable " + key);
        }
        return value;
    }

    private static void usage() {
        System.out.println("RetryModesLab send-local");
        System.out.println("RetryModesLab client");
        System.out.println("RetryModesLab send-poison");
        System.out.println("RetryModesLab broker");
        System.out.println("RetryModesLab replay <eventId>");
        System.out.println("RetryModesLab consume-ok");
    }
}
~~~

**Code notes:** This demo is intentionally simple and uses one consumer at a time. `localRetry()` receives one message before the `for` loop; `JMSXDeliveryCount` does not increment due to the two simulated HTTP failures. `brokerRedelivery()` calls `rollback()` after **each receive** so the broker handles redelivery. `replayOne()` **does not move the same JMS message object back**: it creates a new `TextMessage`, preserves `eventId`, and records `originalJmsMessageId` for investigation.

In production, add time limits, graceful consumer shutdown, circuit breaker, error-classifying retry policy, retry budget, and pre-replay validation. `ctx.rollback()` after an error can fail if the connection is already lost; in that case handle the connection failure and inspect broker state rather than assuming the transaction definitely rolled back.

### 6.3. Important Constraints When Replaying from DLQ

`replayOne()` uses **the same transacted JMSContext** to:

1. Receive the old message from the DLQ (unacknowledged).
2. Create a new message from the verified payload.
3. Send the new message to the main queue.
4. `commit()` one JMS local transaction to ACK the DLQ message and publish the new message.

When source and target belong to the same broker/connection/session, this reduces the risk of "deleting from DLQ then failing to publish" or "publishing successfully then forgetting to ACK the DLQ." It **does not** cover external DB/HTTP transactions and does not guarantee atomicity for manual replay across two different brokers.

Do not directly call `consumer.receive()` with `AUTO_ACKNOWLEDGE` and then `producer.send()` on a separate connection if you want to ensure DLQ → main transfer without losing the message in between. For many messages, use bounded batches and rate limiting.

## 7. Run Scenarios and Expected Observations

Start with both `lab.retry.orders` and `lab.retry.dlq` **empty**. Stop other consumers and confirm `max-delivery-attempts=3` and `redelivery-delay=1000` are loaded.

### Scenario A — Client Local Retry, Only One Delivery

1. Run `RetryModesLab send-local`, record `eventId` and `JMSMessageID`.
2. Run `RetryModesLab client`. Logs show one `FIRST_DELIVERY` receive and two `LOCAL_RETRY` lines, followed by `BUSINESS_OK localAttempt=3`.
3. Observe the main queue drop to 0 when JMS commit succeeds; DLQ remains 0.

Expected result: **one broker delivery**, three internal business attempts, one JMS commit. The broker counter **does not increase to 3 just because the handler called the API three times**.

### Scenario B — Broker Redelivery and DLQ

1. Run `RetryModesLab send-poison`, record `eventId` and `JMSMessageID`.
2. Run `RetryModesLab broker`.
3. On each receive, observe the `BROKER_DELIVERY` label and the `JMSRedelivered`, `JMSXDeliveryCount` fields. The handler rolls back immediately instead of sleeping or retrying on the client.
4. Under the demo policy, the message fails multiple times and eventually qualifies to move to `lab.retry.dlq`. Observe the main queue drop to 0 and the DLQ rise to 1; exact timing depends on policy/delay.
5. If it does not appear in the DLQ within the expected timeframe, check whether the broker loaded the right policy, actual delivery count, in-flight status, other consumers, or DLQ routing errors.

Expected result: **the same broker message** is redelivered before entering the DLQ; no new event is created at the producer, and `eventId` does not change. If the provider exposes `JMSXDeliveryCount` starting at 1, after rollback and redelivery it usually increments with delivery count; avoid using this number as an exactly-once guarantee.

### Scenario C — Operator Replays from DLQ

1. Read the poison message's `eventId` in the DLQ, e.g., `E-...`.
2. Assume the root cause has been fixed in handler code or data (the demo replaces `scenario=poison` with `scenario=fixed`).
3. Run `RetryModesLab replay <eventId>` to move one message to main.
4. Log `oldJMSMessageID`, `newJMSMessageID`, and `eventId`.
5. Run `RetryModesLab consume-ok`. The new message is received and committed; main queue drops to 0.
6. Verify the DLQ decreased by 1 after the replay transaction succeeds.

Expected result: **JMSMessageID changes**, business `eventId` stays the same, `manualReplayCount=1`, and the broker starts counting the new message's delivery lifecycle fresh. If replayed without fixing the original error, the message returns to the DLQ and forms a loop; thus replay must be controlled.

### Comparison Table of What You Should Observe

| Metric | Local retry | Broker redelivery | Manual replay |
|---|---|---|---|
| `eventId` | Unchanged | Unchanged | Unchanged |
| `JMSMessageID` | Unchanged within delivery | Unchanged on redelivered message | Usually a new ID |
| Business call log count | 3 in one receive (demo) | Once per delivery (demo) | Depends on processing of the new message |
| `JMSXDeliveryCount` | Does not increment from local attempts alone | Increments on redelivery, if reported by provider | Starts on the new message |
| DLQ trigger | Not directly | Possible after max attempts | Only if the replayed message fails again |
| ACK/commit point | After local success | On successful delivery; failure rolls back | Transaction ACKs DLQ + sends to main, then main consumer commits |

**Observation principle:** Count *business attempts* with an application metric, *broker deliveries* with delivery count, and *manual replays* with a separate audit field. Do not use one counter as a stand-in for all three.

## 8. A Manual Replay Process Safer Than Arbitrary "Move messages"

Manual replay requires a much stricter operational procedure than opening a console and clicking move messages:

### 8.1. Triage Before Acting

- **Poison payload:** malformed JSON, missing fields, wrong schema version. Fix the data (if permitted and backed by evidence) or fix the consumer; do not replay as-is when failure is certain.
- **Dependency failure:** downstream DB/API was unavailable but has recovered. Confirm downstream stability and appropriate retry budget.
- **Business error:** order already canceled, invalid state transition. May require an audited discard decision rather than replay.
- **Unknown cause:** keep in DLQ, collect payload hash, eventId, stack trace, and delivery history; do not bulk replay.

### 8.2. Preconditions Before Replay

1. Verify the event has not already produced side effects or that side effects are **idempotent**.
2. Know the exact source DLQ, target main destination, routing type, message selector/ID, and existing queues.
3. Verify schema version, tenant, access permissions, and that the handler fix is deployed.
4. Set limits on count, rate, and maximum replays per event.
5. Record audit details: actor, reason, timestamp, original JMSMessageID, new JMSMessageID, eventId, payload hash, and outcome status.
6. Be able to stop replay and retain unprocessed messages if the error rate rises.

**Do not "copy the message" and then ACK the original in the DLQ over two independent connections** without a compensation mechanism: losing the connection between steps can cause duplicates or message loss. If both must be in a JMS transaction, use the same broker/session as in the lab code; across multiple systems, a different design is required.

### 8.3. Preserve Business Keys, Do Not Blindly Reuse Provider Headers

When creating a replay message:

- **Keep:** original `eventId/commandId`, `aggregateId`, version/schema, correlation/trace ID if used.
- **Add:** `manualReplayCount`, `replayReason`, `originalJmsMessageId`, actor/time in audit.
- **Do not blindly copy:** `JMSMessageID`, `JMSRedelivered`, `JMSXDeliveryCount`, delivery timestamp, internal Artemis/ActiveMQ headers, ACK tokens, or broker administrative properties.
- **Recheck:** TTL, priority, delivery mode, selector-required properties, and JMS message type. If the original TTL has already expired, copying the TTL without understanding it can cause the replayed message to expire immediately.

Manual replay puts work back into the pipeline; it **does not erase redelivery history and does not prove the business outcome succeeded**.

## 9. Idempotency: Where All Three Mechanisms Meet

Suppose the consumer wrote to the DB successfully but lost the connection before `JMSContext.commit()`:

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant DB as Business DB
    B->>C: Delivery E-100
    C->>DB: Write order / shipment
    DB-->>C: DB commit succeeded
    Note over C: Connection lost before JMS commit
    B->>C: Redelivery E-100
    C->>DB: Check if E-100 already processed
    DB-->>C: Already processed, skip side effect
    C->>B: JMS commit / ACK
~~~

Producer resend and manual replay can also bring **eventId E-100** back into the pipeline. Therefore, idempotency must be at the **business level**, not merely based on `JMSRedelivered`:

~~~sql
BEGIN;

-- Requires UNIQUE(consumer_name, event_id).
INSERT INTO processed_messages (consumer_name, event_id)
VALUES ('fulfillment', 'E-100');

-- Runs only when the deduplication insert succeeds.
UPDATE orders
SET status = 'READY_FOR_SHIPPING'
WHERE order_id = 'ORD-100'
  AND status = 'PAID';

COMMIT;
~~~

If the insert hits a unique violation for an already-processed event, the handler skips executing the side effect again and can ACK the current message. Ensure the idempotency insert and business update execute within the **same DB transaction**; a separate `SELECT/INSERT` pair can race under two concurrent consumers.

If business logic calls external APIs such as shipment creation or email sending, use API-supported idempotency keys or outbox/saga, because DB/JMS transactions do not automatically span external effects.

**Counter key issue:** `manualReplayCount` is useful operationally, but a new message may arrive via producer resend or broker replay without this field; it does not replace a unique constraint on `eventId`.

## 10. Monitoring to Distinguish Incidents

| Signal | Suggested cause | First action |
|---|---|---|
| Business attempt rate rises while `JMSXDeliveryCount` stays flat | Multiple client-local retries within the same delivery | Check attempt count, backoff, timeout, and circuit breaker |
| `JMSXDeliveryCount`, rollbacks, and redeliveries increase | Consumer fails/rolls back, broker redelivers | Inspect processing errors, max attempts, redelivery delay, and DLQ |
| DLQ count increases | Poison message or dependency did not recover within retry budget | Triage errors before replaying |
| Main queue grows right after an operator batch runs | Manual replay is re-injecting backlog | Rate-limit replay, monitor consumer throughput |
| Multiple `JMSMessageID` values with the same `eventId` | Producer retry or manual replay/new publish | Check audit/outbox/replay metadata; verify idempotency protection |
| `JMSMessageID` stays the same, `JMSRedelivered=true` | Unacknowledged message redelivered by provider | Check transaction boundaries and crash windows |
| Duplicate event downstream despite successful JMS ACK | Consumer processed twice before ACK or non-idempotent side effect | Inspect business keys and actual commit state |

Monitor simultaneously:

- `client_local_attempts_total{operation,outcome}` (omit `eventId` from metric labels due to high cardinality).
- `jms_redelivery_observed_total{queue}` and rollback/commit ratio.
- `dlq_messages{queue}`, oldest message age, failure reason.
- `manual_replay_total{operator,reason}` with the operator field handled under appropriate metric label policies.
- `idempotency_duplicate_detected_total{consumer}`.
- Downstream 5xx, timeouts, circuit breaker open state, processing rate vs. enqueue rate.

To trace a specific event, structured logs should include `eventId`, `JMSMessageID`, delivery count, replay count, exception class, correlation ID, and duration. Avoid logging sensitive payloads or passwords.

## 11. Design Mistakes and Fixes

| Mistake | Why it is dangerous | Fix |
|---|---|---|
| Catching exceptions in consumer and ACKing to "avoid duplicates" | Loses work even though business processing failed | ACK only after successful processing or an audited discard decision |
| Infinite local retry within one delivery | Worker stays in-flight, never hits broker DLQ limit | Finite local retry budget then rollback |
| Both client and broker retrying dozens of times without backoff | Amplifies downstream failure | Coordinate total retry budget, backoff, circuit breaker |
| Treating `JMSRedelivered=false` as proof of first-time processing | Producer resend/manual replay creates a new message for the same business event | Use `eventId` and unique constraints |
| Using `JMSMessageID` as idempotency key | Manual replay and producer retry can generate a new ID | Use a stable `eventId`/`commandId` |
| Unlimited automatic DLQ replay | Creates an endless poison loop | Require investigation, remediation, rate limiting, and audit |
| Copying all DLQ message properties/headers | Carries over internal metadata or expired TTL | Create a new message with allowlisted fields |
| Moving DLQ via two independent transactions | Crash between DLQ receive and publish causes loss/duplicates | Use one transacted JMS session on the same broker or an equivalent safe workflow |
| Using `AUTO_ACKNOWLEDGE` and throwing after `receive()` expecting rollback | Message may already be ACKed when `receive()` returns | Use transacted session or appropriate acknowledgment mode |
| Seeing an empty DLQ and concluding there are no errors | DLQ may be missing a queue binding or messages expired | Check DLQ routing, queues/expiry, broker logs, and error metrics |

## 12. Verification Exercises

1. A worker receives E-100 once, calls the API three times, then JMS commits. Must `JMSXDeliveryCount` increment to 3? Why?
2. A poison message is redelivered by the broker three times and enters the DLQ. If an operator resends it using `createTextMessage()`, which fields should be kept and which usually change?
3. A producer sends E-100; the broker commits, but the response is lost; the producer sends again. Is this **broker redelivery** or **producer-side retry**? Why can there be two `JMSMessageID` values?
4. If Artemis is configured with `max-delivery-attempts=3` while the consumer performs 5 local retries per delivery, how many downstream requests could occur? Where should you reduce it?
5. A message fails because JSON is missing a required field. Should you retry locally, roll back repeatedly, or route to a fix/replay workflow? State the decision criteria.
6. If an operator copies 1,000 messages from the DLQ to main within one transacted session and the client times out before knowing the commit result, what evidence must they rely on to avoid blindly replaying again?
7. In Classic, why can client `RedeliveryPolicy` settings and poison ACK be more significant when explaining DLQ movement?
8. Why can a consumer that sent an email successfully still risk sending it a second time after a JMS rollback even without a producer resend?

**Guided answers:** (1) No, it is still one delivery; (2) keep `eventId`, generate a new `JMSMessageID`, record replay audit; (3) producer retry, which can create a duplicate message; (4) up to roughly 15 calls assuming 3 deliveries, requiring a total retry budget/backoff; (5) permanent error—do not hot-retry, isolate/investigate instead; (6) inspect broker state, DLQ/main queues, and audit/idempotency rather than guessing from the timeout; (7) the Classic client participates in redelivery decisions and sends poison ACK; (8) HTTP/email sits outside the JMS transaction, so it must be idempotent.

## 13. References

- [Apache ActiveMQ Artemis — Message Redelivery and Undelivered Messages](https://artemis.apache.org/components/artemis/documentation/latest/undelivered-messages.html): `redelivery-delay`, `max-delivery-attempts`, and DLQ.
- [Apache ActiveMQ Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): address, queue, routing, and dead-letter configuration.
- [Apache ActiveMQ Classic — Message Redelivery and DLQ Handling](https://activemq.apache.org/components/classic/documentation/message-redelivery-and-dlq-handling): `RedeliveryPolicy`, poison ACK, and broker DLQ strategy.
- [Jakarta Messaging — JMSContext / Session / Message](https://jakarta.ee/specifications/messaging/): transaction/rollback, message headers, and JMSX delivery properties.

**Conclusion:** **Client-local retry** retries logic within the same delivery; **broker redelivery** is the redelivery cycle of an unacknowledged message; **manual replay** is an operational action to replay a message after investigation, usually creating a new broker message. Producer retry on an uncertain send result is yet another path that can introduce duplicates. Keep `eventId` stable, separate counters per mechanism, enforce a retry budget, and only ACK once business state is safe. The DLQ is an isolation point to fix root causes, not an "infinite retry" button.
