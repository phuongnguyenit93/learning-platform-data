# JMSRedelivered, JMSXDeliveryCount, and Identifying Message Delivery Attempts

> **Chapter:** Redelivery and DLQ  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — practicing ActiveMQ Classic and Artemis in asynchronous communication using queues, topics, routing, and JMS, especially acknowledgment, transactions, redelivery, dead-letter handling, and reliable broker operations.  
> **Focus:** Two indicators **provided by the JMS provider when a consumer receives a message**: `JMSRedelivered` (boolean header) and `JMSXDeliveryCount` (integer property). This lesson focuses on how to read, interpret, and verify them in Java, and how to avoid wrong decisions when using delivery counts for retries, DLQ routing, or business deduplication.

## 1. Two Indicators Answering Different Questions

A worker receives `ChargePayment(paymentId=P-101)` and wants to know whether this is the first attempt or a redelivery after an error. JMS offers two pieces of information:

| Indicator | Where is it? | Question it answers | Typical values |
|---|---|---|---|
| `JMSRedelivered` | Standard `Message` **header** | Does the provider have reason to believe the message **was delivered previously without being acknowledged**? | `false` on first delivery; usually `true` on redelivery |
| `JMSXDeliveryCount` | Provider-set `JMSX` **message property** | Which **delivery attempt number** does the provider count this as for the message? | `1` on first delivery; `2`, `3`… on subsequent deliveries |

In Java code, you must call **two different APIs**:

```java
// javax.jms.Message or jakarta.jms.Message:
boolean redelivered = message.getJMSRedelivered();

boolean hasCount = message.propertyExists("JMSXDeliveryCount");
Integer deliveryCount = hasCount
        ? message.getIntProperty("JMSXDeliveryCount")
        : null;
```

There is no `message.getJMSXDeliveryCount()` in the standard JMS API. Conversely, do not use `getBooleanProperty("JMSRedelivered")` to read the header: `JMSRedelivered` is **not** an application property.

**JMS 2.0/Jakarta Messaging requires providers to supply `JMSXDeliveryCount` on messages delivered to consumers, starting at 1.** When working with older JMS providers/clients, protocol bridges, or mixed systems, still check `propertyExists` before reading so you have a clear handling path if the property is absent.

### 1.1. Lifecycle Example When a Transaction Rolls Back

Suppose the queue contains only one message `P-101`, the worker uses a **transacted JMS Session**, and the broker does not move to DLQ before the third attempt:

```mermaid
sequenceDiagram
    participant B as Broker
    participant C as JMS Consumer
    participant H as Business Handler
    B->>C: Delivery 1: redelivered=false, count=1
    C->>H: Process P-101
    H-->>C: Transient error
    C->>B: Session.rollback()
    Note over B: Message still requires redelivery<br/>may wait for redelivery delay
    B->>C: Delivery 2: redelivered=true, count=2
    C->>H: Process P-101
    H-->>C: Transient error
    C->>B: Session.rollback()
    B->>C: Delivery 3: redelivered=true, count=3
    C->>H: Process P-101
    H-->>C: Success
    C->>B: Session.commit() (ack)
    Note over B: Message acknowledged<br/>no longer waiting in queue
```

In a test run without complex prefetch/reconnect/HA, logs may look like:

```text
DELIVERED businessId=P-101 JMSRedelivered=false JMSXDeliveryCount=1
ROLLBACK
DELIVERED businessId=P-101 JMSRedelivered=true  JMSXDeliveryCount=2
ROLLBACK
DELIVERED businessId=P-101 JMSRedelivered=true  JMSXDeliveryCount=3
COMMIT
```

This is a **typical result for testing**, not a guarantee that every broker will preserve that exact count across every power loss, broker swap, or bridge mechanism. In particular, the count is **provider message delivery information**, not an absolute clock counting how many times business logic executed side effects.

## 2. Distinguishing Delivery Attempt, Retry, and Processing Attempt

In a reliable messaging flow, there are usually **at least four different counters**:

| Concept | Who increments it? | Example | Equals `JMSXDeliveryCount`? |
|---|---|---|---|
| **Broker delivery attempt** | JMS provider/broker when delivering a message | Sending message to consumer 1, 2, 3 | Often reflected, depending on runtime conditions |
| **Application handler attempt** | Application when handler starts executing | How many times `processPayment()` was invoked | **Not guaranteed** |
| **Business operation attempt** | External service/database/API | Number of charge requests sent to payment gateway | **Not guaranteed** |
| **Producer publish retry** | Producer when resending an event/command | `send(P-101)` called twice due to timeout | **No**; may be two distinct JMS messages |

A message can be dispatched/prefetched by the broker before the application **even invokes the handler**. If the consumer dies, the message can be redelivered. The delivery counter increases even though the handler never ran. Conversely, a handler can call an external API twice within **one** message receive. Furthermore, a producer may publish **two different JMS messages** for the same `paymentId`: both have `JMSXDeliveryCount=1`, yet business processing was requested twice.

An easily confused example:

```text
Producer sends MessageID=A (paymentId=P-101)
    → Worker receives: JMSXDeliveryCount=1
    → Writes DB successfully but crashes before JMS commit
    → Broker redelivers MessageID=A: JMSXDeliveryCount=2

Producer times out and resends the same paymentId=P-101
    → Creates MessageID=B
    → Worker receives MessageID=B: JMSXDeliveryCount=1
```

**From a business perspective**, there may have been three attempts to process a single payment. Yet there is **no** single JMS delivery count covering both MessageID A and B.

### 2.1. Can You Compute "Retry Count" as `count - 1`?

In a continuous delivery sequence **of the same message on the same provider**, `count=1` is the first attempt and `count-1` is usually the number of redeliveries that occurred prior to the current delivery:

- `count=1` → first attempt, no prior delivery observed.
- `count=2` → second delivery (one prior attempt).
- `count=4` → fourth attempt (three prior attempts).

However, do not name a variable `retryCount` for `JMSXDeliveryCount`: it **includes the first attempt**, whereas each provider's "maximum redeliveries" limit may exclude the first attempt. Especially after broker crash, failover, bridging, or DLQ replay, the count may not match the expected business history.

Use clearer naming:

```java
int providerDeliveryAttempt = message.getIntProperty("JMSXDeliveryCount");
int earlierDeliveries = Math.max(0, providerDeliveryAttempt - 1);
```

The second line is only a **local interpretation** when the property is valid and the provider maintains the count as assumed; do not use this value as the sole business audit trail.

## 3. When Does `JMSRedelivered` Become `true`?

Semantically, the provider sets `JMSRedelivered=true` if it has reason to believe the message reached a consumer previously but **was not fully acknowledged**.

Common causes:

1. Consumer uses `SESSION_TRANSACTED`, receives a message, and calls `Session.rollback()` / `JMSContext.rollback()`.
2. Consumer uses a **non-transacted** session without ACKing, and calls `Session.recover()` where permitted by the API.
3. Consumer or connection closes/disconnects while messages were dispatched but unacknowledged.
4. Broker restart/failover occurs after dispatching unacknowledged messages that require redelivery recovery.
5. Consumer receives a message but fails to commit before the worker/process dies.

**Do not equate an application error event with a redelivery event.** For example:

- A worker receives a message under `AUTO_ACKNOWLEDGE` via `receive()`; once the call returns successfully, the provider may already have ACKed it. A business error thrown **afterward** does not necessarily trigger redelivery.
- A worker in a transacted Session catches an exception and **still calls `commit()`**: the message is validly acknowledged from the broker's perspective and will not be redelivered.
- A message is delivered a second time because the **producer created a new JMS message**, not a redelivery of the old message; `JMSRedelivered` on the new message may still be `false`.

### 3.1. Scenario Table

| Event | Can the same JMS message be redelivered? | Expected signals |
|---|---|---|
| `Session.rollback()` after `receive` in transacted Session | Yes | `JMSRedelivered=true`, count increases on next delivery |
| `Session.recover()` in non-transacted session with unacknowledged deliveries | Yes | Similar, depending on provider and delivery order |
| Consumer crashes before ack/commit | Yes | Next delivery typically has redelivery flag/count |
| Consumer commits successfully then application crashes | Usually **not** a redelivery of that message | Queue already acknowledged the message |
| Producer resends same payload as a new message | **New message**, not redelivery of old one | May have count=1, redelivered=false |
| Message TTL expires and is expired/discarded | No longer delivered normally | No new receive; check expiry metrics |
| Broker moves poison message to DLQ | No longer in source queue as before | Inspect DLQ; metadata when reading DLQ may differ |
| Message dispatched but did not enter handler due to prefetch | May be redelivered after consumer dies | Count may rise even though handler attempt did not |

### 3.2. Must the Two Indicators Always Be Consistent?

In a fully compliant provider operating normally, **`JMSXDeliveryCount >= 2` and `JMSRedelivered=true` usually appear together**. If you observe:

```text
JMSRedelivered=false, JMSXDeliveryCount=3
or
JMSRedelivered=true, JMSXDeliveryCount=1
```

do not silently rewrite the count or delete the message. Log both and check:

- Broker/client version, protocol type, and any bridge in use.
- Whether the message was moved to a DLQ, replayed via a new producer, or copied to another destination.
- Broker restart/failover or delivery count persistence.
- Whether the provider omits the property or the client encountered a type-conversion error.
- Is this metadata observed via `QueueBrowser` or a **message actually fetched with `receive()`**?

Key takeaway: **do not infer an exact count solely from the boolean `JMSRedelivered`**. It cannot distinguish attempt 2, 3, or 100.

## 4. Reading Both Values Properly and Logging Enough for Diagnostics

### 4.1. Java JMS 1.1/2.0 with `javax.jms`

Safe handling even for older providers:

```java
import javax.jms.JMSException;
import javax.jms.Message;

static void logAttempt(Message message) throws JMSException {
    boolean redelivered = message.getJMSRedelivered();

    String deliveryCount = message.propertyExists("JMSXDeliveryCount")
            ? Integer.toString(message.getIntProperty("JMSXDeliveryCount"))
            : "NOT_PROVIDED";

    String businessId = message.propertyExists("businessId")
            ? message.getStringProperty("businessId")
            : "UNKNOWN";

    System.out.printf(
            "businessId=%s messageId=%s redelivered=%s "
            + "deliveryCount=%s%n",
            businessId,
            message.getJMSMessageID(),
            redelivered,
            deliveryCount);
}
```

For Jakarta Messaging 3.x, change the imports to `jakarta.jms.Message`/`jakarta.jms.JMSException`; **the getter methods are identical**.

**Do not let a logging error alter processing semantics:** `getIntProperty` can throw an exception if a provider/bridge wrote an incompatible type. In production handlers, diagnostic logging must not accidentally mask the primary exception, and if metadata cannot be read, mark it `unknown` and continue under safe handling rules.

### 4.2. Distinguishing Headers, Properties, and Application Metadata

| Field | Source | What should it be used for? |
|---|---|---|
| `JMSMessageID` | Assigned by provider on send | Tracing a **JMS message**; does not replace business ID |
| `JMSRedelivered` | Updated by provider on delivery | Identifying a delivery that is **likely** a redelivery |
| `JMSXDeliveryCount` | Updated by provider on delivery | Identifying the **delivery sequence number** per provider |
| `JMSCorrelationID` | Producer/application or request-reply convention | Linking messages across a flow |
| `businessId` / `eventId` | Assigned and kept stable by **application** | Idempotency, audit, correlating retries/re-publishes |
| `JMSXGroupID` | Assigned by application when using message groups | Keeping a group of messages with the same key on an appropriate consumer; **not** a delivery count |

Do not set these yourself:

```java
// DO NOT do this:
message.setIntProperty("JMSXDeliveryCount", 7);
message.setJMSRedelivered(true);
```

These two fields describe **provider-managed** delivery state. Producers should not spoof values to control retries. Even if the API allows modifying some headers on a `Message` object before sending, that is not how you configure broker redelivery or provide reliable counts.

### 4.3. Minimal Log for a Delivery

```text
timestamp=...
broker=...
destination=lab.delivery.attempts.caseA
consumerGroup=payments
workerId=payments-03
businessId=P-101
jmsMessageId=ID:...
jmsRedelivered=true
jmsxDeliveryCount=3
handlerStarted=true
handlerResult=TRANSIENT_FAILURE
transactionResult=ROLLBACK_RETURNED
```

A log line claiming "DeliveryCount=3, business charged three times" is a **wrong inference**. Only by checking the application transaction and gateway/DB state can you know how many times the charge actually ran.

## 5. Factors That Cause Counts to Differ from Expectations

### 5.1. Prefetch and Messages Dispatched Before the Handler Runs

With ActiveMQ Classic, OpenWire clients typically use **prefetch**: the broker dispatches multiple messages to the client while the handler is processing only one. If the worker dies:

```text
Broker ──dispatch──► Client buffer [M1, M2, M3]
                              │
                              └── Handler only got to run M1
                       process crash
Broker must redeliver unacknowledged M1, M2, M3
```

Depending on the provider, count update timing, and recovery, `M2`/`M3` may arrive with redelivery indicators even though **the application handler never ran** for them. This is the most important reason **not to turn `JMSXDeliveryCount` into a handler retry counter**.

To make lab measurements easier, you can reduce queue prefetch on a Classic client. However, in production do not drop prefetch to 1 without measuring throughput/latency and understanding load-balancing impacts.

### 5.2. Restart/Failover and Count Persistence

Some brokers flush delivery counts to store only at specific checkpoints to reduce I/O cost. After a broker crash, **the delivery count may be lower than the number of dispatches that actually occurred** if the count was not persisted durably.

**Artemis** provides the `persist-delivery-count-before-delivery` option to consider persisting delivery counts before dispatching a message. Enabling it can increase write I/O/latency; do not flip it just to "make numbers look tidy" without measuring overhead and checking version behavior. Observe the actual defaults in the running broker configuration rather than guessing from an isolated config snippet.

In **Classic**, redelivery policy and OpenWire client/consumer state affect redelivery behavior, while the broker journal/queue state determines recovery after an outage. Do not assume all JMSX values are preserved across network connectors or when moving messages into a DLQ with admin tools.

### 5.3. Changing Brokers or Replaying by Sending a New Message

If operations takes a payload from the DLQ and **creates a new JMS TextMessage** to send back to the original queue, it is a brand-new message from the provider's perspective. `JMSXDeliveryCount` can reset to 1 and `JMSMessageID` can change, even though `businessId` is still the old payment.

Replay procedures should preserve:

- `originalJmsMessageId` (for forensics if needed).
- Stable `businessId` / `eventId`.
- `replayBatchId`, who approved the replay, and reason.
- `originalDeliveryCount` as **reference info**, not as a critical logic threshold.
- Idempotency rules and per-business replay limits.

### 5.4. Topics: Each Subscription Has Its Own Delivery Context

With topics and multiple durable subscriptions, a single published event may be stored/dispatched to multiple distinct **subscription queues**. Subscriber A rolling back 3 times **does not mean** Subscriber B also had 3 deliveries. Evaluate `JMSXDeliveryCount` in the **consumer/subscription context** rather than summing into a "global event retry count."

With an offline non-durable subscriber, messages have no backlog during disconnected periods; you cannot ask for `JMSXDeliveryCount` of a message never stored/received for that subscription.

## 6. Java Lab: Clearly Observing 1 → 2 → 3 Without Guessing

The lab uses **ActiveMQ Classic JMS client 5.19.12** (`javax.jms` + OpenWire). The broker can be:

- **ActiveMQ Classic** accepting OpenWire at `tcp://127.0.0.1:61616`; or
- **Apache Artemis** with an OpenWire acceptor enabled and an appropriate anycast queue.

In this lesson, we use **one broker per run**. A different queue name for each `runId` avoids mixing messages from other tests and avoids deleting old data.

### 6.1. Maven Dependency

Create a standalone lab project with `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                  https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>demo.activemq</groupId>
  <artifactId>delivery-count-lab</artifactId>
  <version>1.0-SNAPSHOT</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.apache.activemq</groupId>
      <artifactId>activemq-client</artifactId>
      <version>5.19.12</version>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.14.1</version>
      </plugin>
      <plugin>
        <groupId>org.codehaus.mojo</groupId>
        <artifactId>exec-maven-plugin</artifactId>
        <version>3.5.1</version>
      </plugin>
    </plugins>
  </build>
</project>
```

Keep `activemq-client` and `javax.jms` if you want to test **the same OpenWire client** against both Classic and Artemis. To use Artemis native Jakarta JMS, switch the dependency to `artemis-jakarta-client` and use `jakarta.jms` with the Artemis factory; do not mix both namespaces in one source file.

### 6.2. Program `DeliveryAttemptsLab.java`

Create `src/main/java/demo/DeliveryAttemptsLab.java`:

```java
package demo;

import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.RedeliveryPolicy;

import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.QueueBrowser;
import javax.jms.Session;
import javax.jms.TextMessage;

import java.util.Enumeration;

public final class DeliveryAttemptsLab {
    private static final String PREFIX = "lab.delivery.attempts.";

    public static void main(String[] args) throws Exception {
        if (args.length < 2) {
            usage();
            return;
        }

        String runId = validateRunId(args[1]);
        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        // CLASSIC OPENWIRE CLIENT policy for the lab.
        // This is not Artemis max-delivery-attempts configuration.
        RedeliveryPolicy policy = new RedeliveryPolicy();
        policy.setInitialRedeliveryDelay(250L);
        policy.setRedeliveryDelay(250L);
        policy.setUseExponentialBackOff(false);
        policy.setMaximumRedeliveries(5);
        factory.setRedeliveryPolicy(policy);

        Connection connection =
                user == null || user.isBlank()
                        ? factory.createConnection()
                        : factory.createConnection(user, password);
        try {
            connection.start();
            String queueName = PREFIX + runId;

            switch (args[0]) {
                case "send" -> {
                    requireArgs(args, 2);
                    sendOne(connection, queueName, runId);
                }
                case "trace" -> {
                    requireArgs(args, 3);
                    int rollbacks = Integer.parseInt(args[2]);
                    if (rollbacks < 0 || rollbacks > 3) {
                        throw new IllegalArgumentException(
                                "trace rollbacks must be 0..3");
                    }
                    trace(connection, queueName, rollbacks);
                }
                case "poison" -> {
                    requireArgs(args, 3);
                    int maxReceives = Integer.parseInt(args[2]);
                    if (maxReceives < 1 || maxReceives > 12) {
                        throw new IllegalArgumentException(
                                "poison maxReceives must be 1..12");
                    }
                    poison(connection, queueName, maxReceives);
                }
                case "browse" -> {
                    requireArgs(args, 2);
                    browse(connection, queueName);
                }
                default -> usage();
            }
        } finally {
            connection.close();
        }
    }

    private static String validateRunId(String runId) {
        if (!runId.matches("[A-Za-z0-9_-]{1,40}")) {
            throw new IllegalArgumentException(
                    "runId must contain 1..40 letters/digits/_/-");
        }
        return runId;
    }

    private static void requireArgs(String[] args, int expected) {
        if (args.length != expected) {
            throw new IllegalArgumentException(
                    "Expected " + expected + " arguments");
        }
    }

    private static void sendOne(Connection connection,
                                String queueName, String runId)
            throws JMSException {
        Session session =
                connection.createSession(true, Session.SESSION_TRANSACTED);
        try {
            Queue queue = session.createQueue(queueName);
            MessageProducer producer = session.createProducer(queue);
            try {
                producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                TextMessage message =
                        session.createTextMessage("test-payment:" + runId);
                message.setStringProperty("businessId", "PAY-" + runId);
                producer.send(message);
                session.commit();

                System.out.println("SENT businessId=PAY-" + runId
                        + " jmsMessageId=" + message.getJMSMessageID());
            } finally {
                producer.close();
            }
        } catch (JMSException | RuntimeException error) {
            rollbackQuietly(session, error);
            throw error;
        } finally {
            session.close();
        }
    }

    // Two copies of the SAME message? No.
    // Only one message was sent earlier; the same consumer session
    // receives and rolls back, so the broker decides to redeliver.
    private static void trace(Connection connection,
                              String queueName, int rollbacks)
            throws JMSException {
        Session session =
                connection.createSession(true, Session.SESSION_TRANSACTED);
        try {
            Queue queue = session.createQueue(queueName);
            MessageConsumer consumer = session.createConsumer(queue);
            try {
                for (int localReceive = 1;
                     localReceive <= rollbacks + 1; localReceive++) {

                    Message message = consumer.receive(10000L);
                    if (message == null) {
                        session.rollback();
                        System.out.println("TIMEOUT after receive #"
                                + localReceive);
                        return;
                    }

                    printDelivery(message, localReceive);

                    if (localReceive <= rollbacks) {
                        session.rollback();
                        System.out.println("ROLLBACK #" + localReceive);
                    } else {
                        // Commit only after observing enough deliveries.
                        session.commit();
                        System.out.println("COMMIT after last receive");
                    }
                }
            } finally {
                consumer.close();
            }
        } catch (JMSException | RuntimeException error) {
            rollbackQuietly(session, error);
            throw error;
        } finally {
            session.close();
        }
    }

    // Intentionally never commit to observe retry/DLQ policy.
    // Run only on a lab queue, bounded to a finite number of iterations.
    private static void poison(Connection connection, String queueName,
                               int maxReceives) throws JMSException {
        Session session =
                connection.createSession(true, Session.SESSION_TRANSACTED);
        try {
            MessageConsumer consumer =
                    session.createConsumer(session.createQueue(queueName));
            try {
                for (int localReceive = 1;
                     localReceive <= maxReceives; localReceive++) {
                    Message message = consumer.receive(10000L);
                    if (message == null) {
                        session.rollback();
                        System.out.println("NO_MORE_DELIVERIES"
                                + " (possible DLQ/delay/other consumer)");
                        return;
                    }

                    printDelivery(message, localReceive);
                    session.rollback();
                    System.out.println("INTENTIONAL_ROLLBACK");
                }
            } finally {
                consumer.close();
            }
        } catch (JMSException | RuntimeException error) {
            rollbackQuietly(session, error);
            throw error;
        } finally {
            session.close();
        }
    }

    private static void browse(Connection connection, String queueName)
            throws JMSException {
        Session session =
                connection.createSession(false, Session.AUTO_ACKNOWLEDGE);
        try {
            QueueBrowser browser = session.createBrowser(
                    session.createQueue(queueName));
            try {
                Enumeration<?> entries = browser.getEnumeration();
                int count = 0;
                while (entries.hasMoreElements()) {
                    Message message = (Message) entries.nextElement();
                    System.out.println("QUEUED businessId="
                            + message.getStringProperty("businessId")
                            + " id=" + message.getJMSMessageID());
                    count++;
                }
                System.out.println("BROWSED=" + count);
            } finally {
                browser.close();
            }
        } finally {
            session.close();
        }
    }

    private static void printDelivery(Message message, int localReceive)
            throws JMSException {
        String providerCount = message.propertyExists(
                "JMSXDeliveryCount")
                ? Integer.toString(message.getIntProperty(
                        "JMSXDeliveryCount"))
                : "NOT_PROVIDED";

        System.out.printf(
                "LOCAL_RECEIVE=%d businessId=%s jmsMessageId=%s "
                + "JMSRedelivered=%s JMSXDeliveryCount=%s%n",
                localReceive,
                message.getStringProperty("businessId"),
                message.getJMSMessageID(),
                message.getJMSRedelivered(),
                providerCount);
    }

    private static void rollbackQuietly(Session session, Exception error) {
        try {
            session.rollback();
        } catch (JMSException rollbackError) {
            error.addSuppressed(rollbackError);
        }
    }

    private static void usage() {
        System.out.println("send <runId>");
        System.out.println("trace <runId> <rollbacks:0..3>");
        System.out.println("poison <runId> <maxReceives:1..12>");
        System.out.println("browse <runId>");
    }
}
```

**Notes on the correctness of the example:**

- Each `runId` uses a distinct queue, such as `lab.delivery.attempts.caseA`. The broker must allow auto-creation of queues or an administrator must create the corresponding queue beforehand. On Artemis OpenWire, the corresponding queue must use anycast routing.
- `send` creates **one** `TextMessage` with `DeliveryMode.PERSISTENT` and commits the producer transaction so rollback testing is not confused with an unsent message.
- `trace` uses a **transacted Session** and receives from the same queue. After each `rollback()`, the next receive may be a redelivery; once enough deliveries are observed, it commits to clean up the lab queue.
- `poison` is strictly for DLQ experiments, intentionally rolling back and bounding receives so it does not hang forever. It does **not** configure a DLQ itself: the policy must be enabled on the broker.
- `RedeliveryPolicy` here belongs to the **Classic OpenWire client**. If connecting to Artemis, the broker also has `max-delivery-attempts`, `redelivery-delay`, and its own policies; do not treat client settings as the sole way delivery limits are controlled.
- `LOCAL_RECEIVE` only counts **successful `receive()` calls in the current test process**. It does not replace `JMSXDeliveryCount` and restarts from 1 in a new JVM run.
- `browse` only inspects waiting messages. **Do not use a browser as a source for counting deliveries**: dispatch-related properties may not carry the same meaning as on an actually received message, and a browser may not see in-flight messages.
- If `commit()` encounters a network error, the outcome may be ambiguous; do not conclude a message was ACKed or rolled back solely from an exception.

### 6.3. Scenario A: Roll Back Twice, Commit on the Third Attempt

Set the **lab** endpoint and credentials in your shell.

Bash:

```bash
export BROKER_URL='tcp://127.0.0.1:61616'
export BROKER_USER='labuser'
export BROKER_PASSWORD='lab-only-password'
```

PowerShell:

```powershell
$env:BROKER_URL = 'tcp://127.0.0.1:61616'
$env:BROKER_USER = 'labuser'
$env:BROKER_PASSWORD = 'lab-only-password'
```

If the test broker allows connections without credentials, you can **omit** `BROKER_USER`. Production environments must manage credentials/ACLs separately.

From the Maven project:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.DeliveryAttemptsLab' '-Dexec.args=send caseA'
mvn -q compile exec:java '-Dexec.mainClass=demo.DeliveryAttemptsLab' '-Dexec.args=browse caseA'
mvn -q compile exec:java '-Dexec.mainClass=demo.DeliveryAttemptsLab' '-Dexec.args=trace caseA 2'
mvn -q compile exec:java '-Dexec.mainClass=demo.DeliveryAttemptsLab' '-Dexec.args=browse caseA'
```

Expected output when the queue starts empty, with no other consumers, no TTL, and the broker allows at least three deliveries:

```text
SENT businessId=PAY-caseA id=...
BROWSED=1

LOCAL_RECEIVE=1 ... JMSRedelivered=false JMSXDeliveryCount=1
ROLLBACK #1
LOCAL_RECEIVE=2 ... JMSRedelivered=true  JMSXDeliveryCount=2
ROLLBACK #2
LOCAL_RECEIVE=3 ... JMSRedelivered=true  JMSXDeliveryCount=3
COMMIT after last receive

BROWSED=0
```

**Key observation to note:** The `JMSXDeliveryCount` value is read from the message **actually received via the consumer**, not inferred from `LOCAL_RECEIVE` in the loop. If results differ, inspect retry policy, broker queues/other consumers, logs, and versions before blaming a bug.

There may be a delay after rollback; `receive(10000)` waits at most 10 seconds and can time out if the delay policy is longer. On `TIMEOUT`, the message is not necessarily lost: check queue status, scheduled/delivering count, DLQ, or set a timeout matching the lab policy. Do not loop endlessly.

### 6.4. Scenario B: Turning a Message into a Poison Message

In a separate run with a different `runId`:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.DeliveryAttemptsLab' '-Dexec.args=send casePoison'
mvn -q compile exec:java '-Dexec.mainClass=demo.DeliveryAttemptsLab' '-Dexec.args=poison casePoison 10'
mvn -q compile exec:java '-Dexec.mainClass=demo.DeliveryAttemptsLab' '-Dexec.args=browse casePoison'
```

**Expected output depends on the broker and policy**: after repeated rollbacks, the message may move to the DLQ (if a policy is configured), expire, keep waiting for retry, or not yet be ready. Do not automatically equate `NO_MORE_DELIVERIES` with DLQ; inspect broker management and the **actual DLQ queue** to confirm. For easy comparison, the test configuration should use a finite attempt limit and short delays.

### 6.5. Scenario C: Connection Loss Before ACK

On another lab queue:

1. Run `send caseCrash` and confirm the queue has a message.
2. Open a **transacted** consumer, receive the message, and intentionally kill the process before `commit()`, **without** manually calling `rollback()`.
3. Start another consumer on the same queue after the broker detects the dropped connection.
4. Record `JMSRedelivered` and `JMSXDeliveryCount`, comparing with the first receive.
5. Repeat with a clean broker restart and with failure injection right before commit; document cases where the count changes or does not.

This is an **extended experiment**; the `DeliveryAttemptsLab` CLI above only provides `send/trace/poison/browse` modes and does not include crash injection. To run it, add a dedicated mode in your lab project or use an existing test application worker transaction; never claim to have tested it solely from the `trace` code.

## 7. Classic and Artemis: Policies That Increment Count and Trigger DLQ Routing

`JMSRedelivered` and `JMSXDeliveryCount` are signals observed by the receiver. **Retry limits and DLQ routing** are not decided by those two fields themselves; they live in client/broker policy.

### 7.1. ActiveMQ Classic: Client RedeliveryPolicy, Poison ACK, and DLQ

For the Classic OpenWire client, typical parameters include:

```java
import org.apache.activemq.RedeliveryPolicy;

RedeliveryPolicy policy = new RedeliveryPolicy();
policy.setInitialRedeliveryDelay(250L);
policy.setRedeliveryDelay(250L);
policy.setUseExponentialBackOff(false);
policy.setMaximumRedeliveries(5);
factory.setRedeliveryPolicy(policy);
```

- `maximumRedeliveries` is the limit on **redeliveries** in Classic client policy, typically **excluding the initial delivery**. Therefore `maximumRedeliveries=5` does not mean "at most 5 deliveries total including the first."
- When the client determines a message exceeded the limit, it can send a **poison acknowledgment** so the broker applies its dead-letter strategy.
- Classic's default DLQ is commonly `ActiveMQ.DLQ`, though the broker may use individual DLQs or another policy. If a DLQ consumer is already attached, do not assume the message stays in the DLQ forever.
- If Artemis serves OpenWire connections, behavior also depends on Artemis address settings; **do not** copy Classic's `maximumRedeliveries` number directly into Artemis's `max-delivery-attempts`.

Example Classic broker policy routing dead-letter messages to dedicated queues (fragment **merged into existing `destinationPolicy`** in `conf/activemq.xml`):

```xml
<policyEntry queue="lab.delivery.attempts.>">
  <deadLetterStrategy>
    <individualDeadLetterStrategy
        queuePrefix="DLQ."
        useQueueForQueueMessages="true" />
  </deadLetterStrategy>
</policyEntry>
```

If the source queue is named `lab.delivery.attempts.casePoison`, the actual dead-letter queue name depends on the strategy and prefix; check management rather than assuming every system shares the same name. Ensure appropriate DLQ read/write permissions, retention, and quotas.

Documentation: [ActiveMQ Classic — Message Redelivery and DLQ Handling](https://activemq.apache.org/components/classic/documentation/message-redelivery-and-dlq-handling).

### 7.2. Artemis: Broker `max-delivery-attempts` and `dead-letter-address`

Artemis configures retries via broker **address settings**. Fragment placed in `<address-settings>` of `etc/broker.xml`:

```xml
<address-setting match="lab.delivery.attempts.#">
  <redelivery-delay>250</redelivery-delay>
  <max-delivery-attempts>4</max-delivery-attempts>
  <dead-letter-address>DLQ</dead-letter-address>
</address-setting>
```

And fragment **inside `<addresses>`** defining the anycast DLQ:

```xml
<address name="DLQ">
  <anycast>
    <queue name="DLQ" />
  </anycast>
</address>
```

Meaning:

- Artemis `max-delivery-attempts=4` limits **attempted deliveries**, typically **including the first delivery**. After failing at the configured threshold, the broker can move the message to the dead-letter address.
- `redelivery-delay=250` sets a 250 ms broker retry delay (backoff multipliers and max delay can also be configured).
- `dead-letter-address=DLQ` routes messages exceeding the retry threshold to the DLQ; if the broker uses auto-created DLQs or another DLQ, follow the existing configuration instead of creating duplicate declarations.
- `JMSXDeliveryCount` is **an indicator of the current delivery**, while the max attempts policy is a **broker decision**. Do not equate "observed count=4" with "already in DLQ": the message typically must **fail/roll back at the threshold delivery** before the broker performs dead-letter handling.

In the lab with `trace caseA 2`, the three deliveries 1/2/3 stay within the limit of 4 so the third can commit. To test DLQ, use `casePoison`/a separate queue and verify counts on actual receives, without forcing values to match 1:1 if Artemis has other policies or client reconnects occur.

Documentation: [Apache Artemis — Undelivered Messages](https://artemis.apache.org/components/artemis/documentation/latest/undelivered-messages.html).

### 7.3. Why a "retry=4" Configuration Easily Differs by One Attempt

| Concept | Common interpretation |
|---|---|
| **Classic `maximumRedeliveries=4`** | Initial delivery **+** up to 4 redeliveries per client policy |
| **Artemis `max-delivery-attempts=4`** | Up to 4 delivery attempts per broker policy, **including** initial delivery |

| Observed value | Exact meaning |
|---|---|
| `JMSXDeliveryCount=4` | Message is on its **4th delivery** according to the provider |
| "Handler failed 4 times" | **Only proven by handler logs/DB**, not from JMS count alone |

Do not write "4 deliveries equals 4 retries" in operational documentation. State clearly **whether the first delivery counts toward the limit**, after which attempt's failure DLQ routing triggers, how backoff works, and message expiration conditions.

## 8. Should Logic Branch on Delivery Count?

You can use these two signals for **observability** and **handling optimization**, but do not assign them sole responsibility for idempotency or auditing.

### 8.1. Generally Safe Business Rules

```java
boolean redelivered = message.getJMSRedelivered();

Integer count = message.propertyExists("JMSXDeliveryCount")
        ? message.getIntProperty("JMSXDeliveryCount")
        : null;

if (redelivered || (count != null && count > 1)) {
    // Increment "observed_redelivery" metric.
    // Check inbox/idempotency key before performing side effects.
}

// Always check idempotency, even when count==1:
// producer may have created a new message carrying the same businessId.
processIdempotently(message.getStringProperty("businessId"));
```

`processIdempotently` is a **hypothetical application function**, not a JMS API. Implementation must rely on a business key, unique constraint/inbox, or durable transaction state—not merely an in-memory variable.

### 8.2. Inbox Pattern to Prevent Duplicate Charges

```text
Receive ChargePayment(paymentId=P-101)
  |
  | JMSRedelivered=true / count=3?  (telemetry only)
  v
BEGIN database transaction
  |
  +-- INSERT payment_inbox(paymentId) with UNIQUE(paymentId)
  |      If key already exists -> do not charge again
  |
  +-- Idempotently update payment state
  |
COMMIT DB
  |
JMS Session.commit() / acknowledge()
```

If DB commit succeeds but the process crashes before JMS commit, the broker can redeliver the message. On the next attempt, check the inbox to **avoid repeating the side effect**, then finalize JMS. This achieves effectively "exactly once" business semantics over **at-least-once** delivery.

**Do not use:**

```java
if (message.getJMSRedelivered()) {
    message.acknowledge(); // WRONG: skips every redelivery!
}
```

A redelivered message **does not mean it was processed successfully** before. ACKing to skip it can drop payment or fulfillment obligations.

### 8.3. Should the Application Move to DLQ Manually on High Count?

If the provider has standard retry/DLQ policies, it is usually better to let the **broker/client policy handle it**, because:

- Counts may not be strictly accurate after crashes/bridges.
- **Transient** errors must be distinguished from **permanent** errors.
- Sending to a DLQ and ACKing the source across **two separate transactions** can lose or duplicate messages if a crash occurs in between.
- Providers often rely on standard permissions/metadata/DLQ formats so administrators can replay properly.

If you intentionally route business errors to a quarantine queue, design an **atomic JMS receive+send** inside the same transacted Session where the broker allows, or use outbox/idempotency when crossing broker/resource boundaries. Never just check `count >= N` and `ack` the source without saving the failed record.

## 9. End-to-End Observability: Using Counts for the Right Purpose

### 9.1. Four Numbers to Separate on Dashboards

| Metric | Source | Question |
|---|---|---|
| `delivery_attempts_observed` | Consumer message-receive logs/metrics | How many deliveries did the consumer app observe? |
| `redelivered_messages_observed` | `JMSRedelivered`/`JMSXDeliveryCount` | How many deliveries were flagged as redeliveries? |
| `handler_failures_by_cause` | Application exception taxonomy | Why did the handler fail? DB, network, payload, or bug? |
| `broker_dlq_enqueued` | Broker queue/address metrics | How many messages were dead-lettered? |
| `business_duplicate_prevented` | Inbox/idempotency layer | How many duplicate side effects were actually prevented? |

Do not sum all observed `JMSXDeliveryCount` values over an interval to compute "retry count" because **one message can be logged at counts 1/2/3**, yielding 1+2+3=6 for only three receives. Instead, count receive events and tag each delivery with `redelivered`/`deliveryCount`; use a histogram/distribution when needed.

### 9.2. Finding Root Causes When Counts Spike Unexpectedly

| Symptom | Hypothesis | Verification |
|---|---|---|
| `count` increases while handler reports never running | Prefetch/disconnect before handler | Broker dispatch/in-flight, worker startup/crash logs |
| `count=1` yet DB shows duplicate data | Producer republished new message, or handler side effect repeated | Business ID, multiple `JMSMessageID`s, inbox/outbox logs |
| `redelivered=true` yet count missing | Legacy provider/bridge does not supply JMSX property | `propertyExists`, provider version, protocol |
| Count differs after restart | Delivery count persistence/recovery | Broker config, journal, crash timeline |
| Message does not return after rollback | Redelivery delay, TTL/expiry, DLQ, selector, another consumer | Scheduled/delivering queue counts, expiry/DLQ, policy |
| Count reaches threshold yet message not in DLQ | Current attempt not yet rolled back or different policy semantics | Confirm failure/poison ack timing and broker settings |
| DLQ message shows "strange" count | DLQ transport, copy/replay, or provider metadata | OriginalMessageID, route, replay logs, source queue |
| Consumer logs show count rising endlessly | Poison payload, handler crash, missing backoff/limit | Error type, delivery count, redelivery policy, DLQ |
| Count does not rise despite repeated processing | Two distinct JMS messages share the same business key | Compare business ID and `JMSMessageID` |

### 9.3. Checklist for Investigating One `businessId`

1. Identify `businessId` (business key), related `JMSMessageID` values, broker, and destination.
2. For each JMS message ID, order actual **receive** log entries by timestamp and `JMSXDeliveryCount`.
3. Look for ack/commit/rollback, disconnects, timeouts, failovers, and handler start/finish events.
4. Check prefetch, redelivery delay, max attempts, and DLQ/expiry policy for **the exact broker and version**.
5. Compare with durable state in the DB/gateway; do not infer charge count from delivery count.
6. If replay is required, preserve the business key, log the replay batch, and enforce idempotency.

## 10. Advanced Scenarios to Understand

### 10.1. `JMSRedelivered` Can Be `true` Even Though Business Logic Never Ran

Messages M1, M2, M3 are prefetched. The worker invokes the handler only for M1 before the process dies; the broker redelivers M2 and M3 to another worker. The new worker may see `JMSRedelivered=true` on M2/M3 even though this is the first time the business handler actually runs for them. **Therefore, never skip a message just because it is redelivered.**

### 10.2. `JMSXDeliveryCount=1` Can Still Be a Repeated Business Event

A producer published `paymentId=P-101` twice due to a timeout, creating two message IDs. Consumers receive both for the first time with `count=1`. Without an inbox/unique key, the payment could be executed twice. **Delivery count does not detect producer duplicates.**

### 10.3. Failover Causes the Client to Report an Uncertain Commit Outcome

The consumer updated the DB, called JMS commit, and lost the network right as the broker acknowledged. The broker may have committed, yet the client never received the response. If the application only checks `JMSRedelivered` next time without inspecting the DB, it misses the ambiguous commit outcome. Design for **idempotency** rather than trying to deduce commit outcome from header flags.

### 10.4. High Count Does Not Automatically Mean a "Poison" Message

A message with `count=10` could result from transient DB errors, repeated broker restarts, or an overly aggressive redelivery config. A message with `count=2` could have a permanently broken schema payload. **Error classification** determines retry vs. quarantine; `count` only supports resource bounding and observability.

### 10.5. Moving Messages from Classic to Artemis

Do not carry Classic `maximumRedeliveries` rules or `JMSXDeliveryCount` assumptions straight over to Artemis. Even though both expose JMS headers, their policies, count persistence, queue routing, and poison/DLQ handling differ. When moving messages via a bridge/application, preserve the business ID and log transfer history; **do not assume** the count will continue incrementing seamlessly on the new broker.

## 11. Self-Check Exercises

### Exercise 1 — Counting Deliveries and Retries

A message shows these logs:

```text
receive #1: JMSRedelivered=false, JMSXDeliveryCount=1
rollback
receive #2: JMSRedelivered=true,  JMSXDeliveryCount=2
rollback
receive #3: JMSRedelivered=true,  JMSXDeliveryCount=3
commit
```

**Question:** How many deliveries occurred? How many redeliveries? How many deliveries were ultimately acknowledged? Can you conclude business processing succeeded exactly once?

**Answer:** Three deliveries, two redeliveries, and one final JMS-level commit. You **cannot** deduce the number of business side effects from metadata alone; inspect handler/DB state.

### Exercise 2 — Count Increases Even Without Handler Execution

A client prefetches 50 messages; the handler processes 1, and the process crashes. Afterward, many messages arrive with `JMSRedelivered=true`. Is this proof that the remaining messages failed processing once?

**Answer:** No. Broker dispatch into the client buffer can also create a state requiring redelivery. Check `handlerStarted` in the logs.

### Exercise 3 — Do Classic and Artemis Share Threshold 4?

A Classic client has `maximumRedeliveries=4`; Artemis has `max-delivery-attempts=4`. Do both configs mean the same "maximum total delivery attempts"?

**Answer:** No. Classic counts **redeliveries** after the initial delivery, whereas Artemis usually counts **total delivery attempts**, including the first. Test with your actual broker/client and inspect when DLQ movement occurs.

### Exercise 4 — Missing Property

An application calls `message.getIntProperty("JMSXDeliveryCount")` and fails when connected to an older provider. What is the right fix?

**Answer:** Check `propertyExists`, log `NOT_PROVIDED` when missing, record the provider/client version, avoid inferring count from `JMSRedelivered`, and rely on business ID + application telemetry for recovery.

### Exercise 5 — Avoiding Message Loss During Redelivery

A worker sees `JMSRedelivered=true` and immediately ACKs, assuming the message was handled on the first attempt. What is wrong?

**Answer:** Redelivered only indicates it **may have been delivered previously** without an ACK; it does not prove side effects completed. To skip safely, verify **idempotent completion** in DB/inbox first, then ACK.

### Exercise 6 — Message Not Seen After Rollback

After `rollback()`, `receive(1000)` returns `null`. Has the message definitely moved to the DLQ?

**Answer:** No. It could be waiting for a redelivery delay, delivered to another consumer, expired by TTL, excluded by a selector, or moved to the DLQ. Cross-check queue metrics, scheduled/delivering counts, and DLQ/expiry.

### Exercise 7 — Designing a Replay Tracking Table

You need to track DLQ message replays without relying on `JMSXDeliveryCount`. Which keys are required?

**Answer:** Stable `businessId`/`eventId`, original JMS message ID, replay ID/batch ID, reason, operator, source/destination, timestamp, outcome, and idempotency check. Store the old delivery count only as diagnostic metadata.

## 12. Completion Checklist

- [ ] I correctly read `message.getJMSRedelivered()` and `message.getIntProperty("JMSXDeliveryCount")` when present.
- [ ] I understand `JMSXDeliveryCount=1` is the **first attempt**; retry count does not directly equal count.
- [ ] I distinguish provider delivery attempts from handler attempts and business side effects.
- [ ] I ran `send → trace 2 rollbacks → commit` on an isolated lab queue.
- [ ] I recorded broker/client versions, queue, business ID, and JMS message ID in test results.
- [ ] I know prefetch, reconnect, crash, and bridging can affect delivery count/redelivery flags.
- [ ] I do not use `JMSRedelivered=true` to skip a message without verifying business completion.
- [ ] I distinguish Classic client `maximumRedeliveries` from Artemis broker `max-delivery-attempts`.
- [ ] I verify DLQ/expiry using broker metrics/actual queues rather than inferring from `receive()` timeouts.
- [ ] I use idempotency/inbox, retry policies, and dead-letter queues to protect business correctness.

## 13. Summary

**`JMSRedelivered` is a boolean indicator: the message *may have been delivered previously*. `JMSXDeliveryCount` is the provider-recorded delivery number, starting at 1.** Both are valuable for observing retries and diagnosing DLQs, but **they are not counters of handler executions or business successes/failures**.

Use both alongside `JMSMessageID`, `businessId`, commit/rollback logs, queue metrics, redelivery/DLQ policies, and durable DB state. That is the accurate way to explain "how many times has this message been delivered" in ActiveMQ Classic or Artemis without turning a transport indicator into a faulty business decision.

## 14. References

- [Jakarta Messaging 3.1 — Message API: JMSRedelivered, JMS properties](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/message).
- [Jakarta Messaging Specification 3.1](https://jakarta.ee/specifications/messaging/3.1/jakarta-messaging-spec-3.1.html) — `JMSXDeliveryCount`, delivery, acknowledge, and redelivery.
- [Apache ActiveMQ Classic — Message Redelivery and DLQ Handling](https://activemq.apache.org/components/classic/documentation/message-redelivery-and-dlq-handling).
- [Apache ActiveMQ Classic — What is the prefetch limit?](https://activemq.apache.org/components/classic/documentation/what-is-the-prefetch-limit-for).
- [Apache ActiveMQ Artemis — Undelivered Messages](https://artemis.apache.org/components/artemis/documentation/latest/undelivered-messages.html).
- [Apache ActiveMQ Artemis — Message Expiry](https://artemis.apache.org/components/artemis/documentation/latest/message-expiry.html).
- [Apache ActiveMQ Artemis — Persistence](https://artemis.apache.org/components/artemis/documentation/latest/persistence.html).
