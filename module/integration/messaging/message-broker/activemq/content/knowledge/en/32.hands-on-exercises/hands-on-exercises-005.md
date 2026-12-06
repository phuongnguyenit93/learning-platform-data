# Practicing Retries, DLQ, and Controlled Replay of Failed Messages

> **Chapter:** Hands-on Exercises  
> **Objective:** Complete an end-to-end lab for the `orders` flow: send persistent messages, intentionally trigger processing failures, observe rollback and redelivery with backoff, confirm poison messages move to the Dead Letter Queue (DLQ), investigate root causes, and perform bounded, audited replay. The lab uses **Java 17, Jakarta JMS, and ActiveMQ Artemis**; the end of the exercise compares the corresponding mechanisms in ActiveMQ Classic.

## 1. Learning Outcomes

After this exercise, you will be able to:

1. Distinguish a redelivery caused by rollback from a business replay created as a new message.
2. Configure delivery-attempt limits, redelivery delays, and DLQs on the right address/queue.
3. Use a JMS transacted session for explicit ACK/rollback; avoid swallowing exceptions and accidentally ACKing messages.
4. Read `JMSRedelivered`, `JMSXDeliveryCount`, `eventId`, and source metadata from DLQ messages.
5. Replay a message after fixing the root cause, preserving the logical `eventId`, recording a replay batch, and capping replay attempts.
6. Prove messages are neither lost nor replayed infinitely using queue metrics, inbox/idempotency, and failure-case tests.

The lab simulates an order event carrying a `failUntil` property. The consumer rolls back while the delivery count has not exceeded this value. Normal messages succeed after a couple of retries; poison messages use `failUntil=99` to exceed the delivery budget and be moved to the DLQ by the broker. This is a lab-only fault switch, not a business field to put into a production contract.

## 2. Preparing the Broker and Project

### 2.1. Create a Dedicated Artemis Instance for the Lab

Choose matching Artemis broker and client versions, running locally or in an isolated test environment. Example on Linux:

```bash
export ARTEMIS_HOME=/opt/apache-artemis
"$ARTEMIS_HOME/bin/artemis" create /var/lib/artemis-lab --user lab --password lab-password --role lab
/var/lib/artemis-lab/bin/artemis run
```

The lab broker listens on `tcp://localhost:61616` by default. If your environment already has a test broker, use your dedicated endpoint and user; do not create a new instance over a data directory in use by another broker.

### 2.2. Declare Queues and DLQ

In `broker.xml`, add the following fragments inside the existing `<core>` element. The lab uses an ANYCAST queue for orders, a DLQ queue, and a quarantine queue for messages that exhaust their replay budget:

```xml
<addresses>
    <address name="orders">
        <anycast><queue name="orders"/></anycast>
    </address>
    <address name="DLQ">
        <anycast><queue name="DLQ"/></anycast>
    </address>
    <address name="orders.quarantine">
        <anycast><queue name="orders.quarantine"/></anycast>
    </address>
</addresses>
<address-settings>
    <address-setting match="orders">
        <dead-letter-address>DLQ</dead-letter-address>
        <max-delivery-attempts>3</max-delivery-attempts>
        <redelivery-delay>1000</redelivery-delay>
        <redelivery-delay-multiplier>2.0</redelivery-delay-multiplier>
        <max-redelivery-delay>5000</max-redelivery-delay>
    </address-setting>
</address-settings>
```

These are configuration fragments, not a full replacement for `broker.xml`. Keep existing addresses/bindings intact; ensure each address/queue is declared only once. If security is enabled, user `lab` needs send/consume permissions on `orders`, `DLQ`, and `orders.quarantine`, plus any permissions required to create/use destinations per broker policy.

| Setting | Lab Value | Effect |
|---|---:|---|
| `dead-letter-address` | `DLQ` | Routes messages exceeding delivery attempts to the DLQ address |
| `max-delivery-attempts` | `3` | Limits how many times the broker delivers a message before dead-lettering |
| `redelivery-delay` | `1000` ms | Wait time before redelivery |
| `redelivery-delay-multiplier` | `2.0` | Exponentially increases delay |
| `max-redelivery-delay` | `5000` ms | Caps delay at 5 seconds |

With the sample delays, retry intervals increase roughly as 1 second, 2 seconds, up to 5 seconds max. Actual timing depends on broker scheduling, load, and version. `max-delivery-attempts` is Artemis's delivery budget; do not assume it counts the same way as Classic's `maximumRedeliveries`.

### 2.3. Maven Project

Create a Java 17 project with the Artemis Jakarta client dependency. The client version should match the running broker release:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
<dependencies>
    <dependency>
        <groupId>org.apache.activemq</groupId>
        <artifactId>artemis-jakarta-client</artifactId>
        <version>2.37.0</version>
    </dependency>
</dependencies>
<build>
    <plugins>
        <plugin>
            <groupId>org.codehaus.mojo</groupId>
            <artifactId>exec-maven-plugin</artifactId>
            <version>3.5.0</version>
        </plugin>
    </plugins>
</build>
```

`2.37.0` is an example pinned version for the lab; if the broker uses another release, change the client version to a compatible one from the same release train. If the project manages versions via a BOM, place the dependency in `dependencyManagement` following project conventions.

Set connection details in environment variables:

```bash
export ARTEMIS_URL=tcp://localhost:61616
export ARTEMIS_USER=lab
export ARTEMIS_PASSWORD=lab-password
```

Do not commit real passwords to a repository. Put the lab classes in package `lab.retry` and keep each public class in a Java file of the same name.

## 3. Producer: Sending Persistent Messages with a Stable Event ID

The producer uses a transacted session. `eventId` is the UUID of the logical event; if the producer retries sending the same order event after an indeterminate timeout, the application must keep the same event ID across retries.

Create `OrderProducer.java`:

```java
package lab.retry;

import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;
import java.util.UUID;

public final class OrderProducer {
    public static void main(String[] args) throws Exception {
        String url = System.getenv().getOrDefault(
                "ARTEMIS_URL", "tcp://localhost:61616");
        String user = System.getenv("ARTEMIS_USER");
        String password = System.getenv("ARTEMIS_PASSWORD");
        String eventId = args.length > 0
                ? args[0] : UUID.randomUUID().toString();
        int failUntil = args.length > 1
                ? Integer.parseInt(args[1]) : 2;

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);
        Connection connection = factory.createConnection(user, password);
        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue orders = session.createQueue("orders");
                MessageProducer producer = session.createProducer(orders);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                    TextMessage message = session.createTextMessage(
                            "{\"orderId\":\"O-1001\",\"amountMinor\":129900}");
                    message.setStringProperty("eventId", eventId);
                    message.setStringProperty("eventType", "OrderCreated");
                    message.setStringProperty("orderId", "O-1001");
                    message.setIntProperty("schemaVersion", 1);
                    message.setIntProperty("failUntil", failUntil);
                    producer.send(message);
                    session.commit();
                    System.out.printf(
                            "SENT eventId=%s failUntil=%d%n",
                            eventId, failUntil);
                } catch (Exception e) {
                    session.rollback();
                    throw e;
                } finally {
                    producer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
            factory.close();
        }
    }
}
```

Send two types of messages:

```bash
# Message fails twice, then processes successfully on the next delivery
mvn -q exec:java -Dexec.mainClass=lab.retry.OrderProducer -Dexec.args="evt-retry-001 2"

# Message fails continuously to test DLQ routing
mvn -q exec:java -Dexec.mainClass=lab.retry.OrderProducer -Dexec.args="evt-poison-001 99"
```

`exec-maven-plugin` is declared in the `pom.xml` fragment above. The two sample event IDs must differ; when repeating the test, generate new IDs to avoid confusion with leftover messages from a previous run.

## 4. Consumer: Rollback, Redelivery, and Commit

### 4.1. Using a Transacted Session

Create `OrderConsumer.java`:

```java
package lab.retry;

import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.Message;
import jakarta.jms.MessageConsumer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class OrderConsumer {
    public static void main(String[] args) throws Exception {
        String url = System.getenv().getOrDefault(
                "ARTEMIS_URL", "tcp://localhost:61616");
        String user = System.getenv("ARTEMIS_USER");
        String password = System.getenv("ARTEMIS_PASSWORD");

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);
        Connection connection = factory.createConnection(user, password);
        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue orders = session.createQueue("orders");
                MessageConsumer consumer = session.createConsumer(orders);
                try {
                    connection.start();
                    for (int poll = 0; poll < 8; poll++) {
                        Message received = consumer.receive(10_000L);
                        if (received == null) {
                            System.out.println("No more messages in this window.");
                            break;
                        }
                        if (!(received instanceof TextMessage message)) {
                            System.out.println("Unsupported message type; rollback.");
                            session.rollback();
                            continue;
                        }

                        String eventId =
                                message.getStringProperty("eventId");
                        int deliveryCount =
                                message.propertyExists("JMSXDeliveryCount")
                                ? message.getIntProperty("JMSXDeliveryCount")
                                : 1;
                        int failUntil =
                                message.getIntProperty("failUntil");
                        boolean redelivered = message.getJMSRedelivered();

                        System.out.printf(
                                "RECEIVED eventId=%s deliveryCount=%d " +
                                "redelivered=%s failUntil=%d%n",
                                eventId, deliveryCount,
                                redelivered, failUntil);

                        if (deliveryCount <= failUntil) {
                            session.rollback();
                            System.out.printf(
                                    "ROLLBACK eventId=%s attempt=%d%n",
                                    eventId, deliveryCount);
                            continue;
                        }

                        try {
                            processOrder(message);
                            session.commit();
                            System.out.printf(
                                    "COMMITTED eventId=%s attempt=%d%n",
                                    eventId, deliveryCount);
                        } catch (Exception processingFailure) {
                            session.rollback();
                            System.err.printf(
                                    "PROCESSING_FAILED eventId=%s type=%s%n",
                                    eventId,
                                    processingFailure.getClass().getSimpleName());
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
            factory.close();
        }
    }

    private static void processOrder(TextMessage message) throws Exception {
        String eventId = message.getStringProperty("eventId");
        String orderId = message.getStringProperty("orderId");
        if (eventId == null || eventId.isBlank()
                || orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Missing event identity");
        }
        // Replace with idempotent business processing in the extended lab.
        System.out.printf("PROCESS orderId=%s eventId=%s body=%s%n",
                orderId, eventId, message.getText());
    }
}
```

`Session.SESSION_TRANSACTED` ensures message ACK only takes effect when `commit()` succeeds. `rollback()` returns the uncommitted delivery to the broker to apply the redelivery policy. `JMSRedelivered` is a flag indicating the message was delivered previously; `JMSXDeliveryCount` shows the provider-reported delivery count. Read both for diagnostics, but rely on the broker's semantics and limits as the final source of truth.

If a handler throws an exception, it must roll back. Catching an exception and returning without rolling back may allow the container/session to commit or ACK the message depending on configuration; the poison message would not be retried as intended. In production, only commit after the business transaction and inbox/idempotency record complete consistently.

### 4.2. Running the Lab and Reading Logs

Once the broker is ready, run the producer twice and then run the consumer:

```bash
mvn -q exec:java -Dexec.mainClass=lab.retry.OrderProducer -Dexec.args="evt-retry-001 2"
mvn -q exec:java -Dexec.mainClass=lab.retry.OrderProducer -Dexec.args="evt-poison-001 99"
mvn -q exec:java -Dexec.mainClass=lab.retry.OrderConsumer
```

Expected results:

| Event | Delivery Attempts | Behavior | Final State |
|---|---:|---|---|
| `evt-retry-001` | 1, 2 | Rollback per `failUntil=2` | — |
| `evt-retry-001` | 3 | Process and commit | Queue `orders` no longer has this message |
| `evt-poison-001` | Up to delivery budget 3 | Repeated rollback | Broker moves message to queue `DLQ` |

`JMSXDeliveryCount` usually starts at 1 on the first delivery; brokers may show minor differences by protocol/version. Cross-check consumer logs with queue counters and the actual DLQ. If the count exceeds expectations, verify that the address-setting matches the address, the client actually uses a transacted session, and no other consumer is reading from the queue.

Do not use `Thread.sleep()` to simulate redelivery delays. Delay belongs to the broker policy; the consumer waits via `receive(timeout)` to avoid turning the lab into an uncontrolled polling loop.

## 5. Investigating the DLQ Before Replaying

### 5.1. The DLQ Is for Quarantine, Not Automatic Retry

Once a message enters the DLQ, the broker has exhausted the source destination's retry budget. Consumers of queue `orders` do not automatically read from the DLQ; a separate triage/replay operation is required. Keep DLQ messages until a clear handling decision, retention policy, and owner are established.

Check in the management console or JMX:

| Queue | Metrics to Inspect | Expected Post-Lab Result |
|---|---|---|
| `orders` | `MessageCount`, `DeliveringCount`, `ConsumerCount` | Poison message has left the source queue |
| `DLQ` | `MessageCount`, `MessagesAdded`, oldest age | Incremented by one poison message |
| `orders.quarantine` | `MessageCount` | Initially 0 |

### 5.2. Reading Source Metadata and Event Identity

Artemis typically attaches source metadata when dead-lettering, including:

- `_AMQ_ORIG_ADDRESS`: original address.
- `_AMQ_ORIG_QUEUE`: original queue.

These are Artemis diagnostic properties, not portable header names across all JMS providers. Always check that a property exists before reading it; never use it as the logical event ID. The application-generated `eventId` is the correlation key to link producer logs, consumer logs, and business records.

Example browsing the DLQ without removing messages:

```java
import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.QueueBrowser;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;
import java.util.Enumeration;

public final class DlqInspector {
    public static void main(String[] args) throws Exception {
        String url = System.getenv().getOrDefault(
                "ARTEMIS_URL", "tcp://localhost:61616");
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);
        Connection connection = factory.createConnection(
                System.getenv("ARTEMIS_USER"),
                System.getenv("ARTEMIS_PASSWORD"));
        try {
            Session session = connection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            try {
        Queue dlq = session.createQueue("DLQ");
                QueueBrowser browser = session.createBrowser(dlq);
                try {
                    connection.start();
                    Enumeration<?> messages = browser.getEnumeration();
                    while (messages.hasMoreElements()) {
                        Message message = (Message) messages.nextElement();
                        String eventId =
                                message.getStringProperty("eventId");
                        String sourceAddress = message.propertyExists(
                                "_AMQ_ORIG_ADDRESS")
                                ? message.getStringProperty("_AMQ_ORIG_ADDRESS")
                                : "unknown";
                        String sourceQueue = message.propertyExists(
                                "_AMQ_ORIG_QUEUE")
                                ? message.getStringProperty("_AMQ_ORIG_QUEUE")
                                : "unknown";
                        System.out.printf(
                                "DLQ eventId=%s sourceAddress=%s sourceQueue=%s " +
                                "redelivered=%s%n",
                                eventId, sourceAddress, sourceQueue,
                                message.getJMSRedelivered());
                        if (message instanceof TextMessage text) {
                            System.out.println(text.getText());
                        }
                    }
                } finally {
                    browser.close();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
            factory.close();
        }
    }
}
```

`QueueBrowser` only browses; it does not ACK/remove messages. Avoid printing sensitive payloads to terminals/logs; in production, log only event ID, source, failure class/reason code, and sanitized trace/correlation IDs.

### 5.3. Triage Record Before Deciding to Replay

For each DLQ message, record:

1. `eventId`, provider message ID, source address/queue, and timestamp of DLQ entry.
2. Final `JMSXDeliveryCount` if still provided, `JMSRedelivered`, schema version, and event type.
3. Matching consumer exception/log; the DLQ does not automatically store full application stack traces.
4. Business state: whether the order is still valid, whether side effects already occurred, and whether an inbox/dedup record exists.
5. Whether the root cause has been fixed: code, dependency, credentials, schema, queue policy, or data.

Only replay after triage. Expired messages, obsolete events, or events whose side effects have already been applied must not be mechanically replayed. If a message cannot be safely repaired, keep it in DLQ/quarantine and hand it to the business owner for decision.

## 6. Controlled Replay and Atomic ACK + Send

### 6.1. Replay Rules

Replay is the act of creating a new message from an approved DLQ message. Preserve `eventId` so an idempotent consumer recognizes the same logical event, while generating `replayBatchId` and incrementing `replayCount` for auditing and loop bounding.

| Property | Replay |
|---|---|
| `eventId` | Preserved; represents the same logical event |
| `JMSMessageID` | Provider assigns a new ID to the new message |
| `JMSXDeliveryCount` | Not copied; broker tracks anew from fresh delivery |
| `replayCount` | Incremented by one |
| `replayBatchId` | Generated ID for the approved replay run |
| `_AMQ_ORIG_ADDRESS`, `_AMQ_ORIG_QUEUE` | Artemis metadata not treated as an application contract |
| Body | Preserved unless an approved migration/repair is applied |

The replay tool accepts a specific approved `eventId` and uses a selector to retrieve that exact message from the DLQ. Never blindly replay "the first message in the DLQ" when the queue holds messages from multiple sources/events.

In the lab, `failUntil` is a simulated fault switch. The replay tool resets it to 0 to simulate that the root cause has been fixed. This is purely for simulation. Production must never arbitrarily alter business payloads/properties; fix the consumer/dependency or run a versioned, audited, and explicitly approved transformation.

### 6.2. ReplayTool Using the Same Transacted JMS Session

Create `DlqReplay.java`. The consumer reads from the DLQ, the producer sends a new message to `orders` or `orders.quarantine`, and both operations commit inside the same JMS transaction:

```java
package lab.retry;

import jakarta.jms.Connection;
import jakarta.jms.DeliveryMode;
import jakarta.jms.MessageConsumer;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;
import java.util.UUID;

public final class DlqReplay {
    private static final int MAX_REPLAY_COUNT = 1;

    public static void main(String[] args) throws Exception {
        if (args.length != 1 || args[0].isBlank()) {
            throw new IllegalArgumentException(
                    "Pass the eventId that has been approved for replay");
        }
        String targetEventId = args[0];
        String selectorValue = targetEventId.replace("'", "''");
        String url = System.getenv().getOrDefault(
                "ARTEMIS_URL", "tcp://localhost:61616");
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);
        Connection connection = factory.createConnection(
                System.getenv("ARTEMIS_USER"),
                System.getenv("ARTEMIS_PASSWORD"));
        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue dlq = session.createQueue("DLQ");
                Queue orders = session.createQueue("orders");
                Queue quarantine = session.createQueue("orders.quarantine");
                MessageConsumer consumer = session.createConsumer(
                        dlq, "eventId = '" + selectorValue + "'");
                MessageProducer orderProducer = session.createProducer(orders);
                MessageProducer quarantineProducer =
                        session.createProducer(quarantine);
                try {
                    orderProducer.setDeliveryMode(DeliveryMode.PERSISTENT);
                    quarantineProducer.setDeliveryMode(
                            DeliveryMode.PERSISTENT);
                    connection.start();

                    if (!(consumer.receive(5000L) instanceof TextMessage dead)) {
                        System.out.println("DLQ is empty in this window.");
                        session.rollback();
                        return;
                    }

                    String eventId = dead.getStringProperty("eventId");
                    int previousReplayCount =
                            dead.propertyExists("replayCount")
                            ? dead.getIntProperty("replayCount") : 0;
                    String replayBatchId = UUID.randomUUID().toString();

                    TextMessage copy = session.createTextMessage(dead.getText());
                    copy.setStringProperty("eventId", eventId);
                    copy.setStringProperty(
                            "eventType", dead.getStringProperty("eventType"));
                    copy.setStringProperty(
                            "orderId", dead.getStringProperty("orderId"));
                    copy.setIntProperty(
                            "schemaVersion", dead.getIntProperty("schemaVersion"));
                    copy.setIntProperty(
                            "replayCount", previousReplayCount + 1);
                    copy.setStringProperty("replayBatchId", replayBatchId);
                    if (dead.getJMSCorrelationID() != null) {
                        copy.setJMSCorrelationID(dead.getJMSCorrelationID());
                    }
                    if (dead.getJMSType() != null) {
                        copy.setJMSType(dead.getJMSType());
                    }

                    if (previousReplayCount >= MAX_REPLAY_COUNT) {
                        copy.setStringProperty(
                                "quarantineReason", "replay_limit_exceeded");
                        quarantineProducer.send(
                                copy, DeliveryMode.PERSISTENT, 4, 0);
                        session.commit();
                        System.out.printf(
                                "QUARANTINED eventId=%s batch=%s%n",
                                eventId, replayBatchId);
                    } else {
                        // Lab-only repair: simulate transient error fixed.
                        copy.setIntProperty("failUntil", 0);
                        orderProducer.send(
                                copy, DeliveryMode.PERSISTENT, 4, 0);
                        session.commit();
                        System.out.printf(
                                "REPLAY_COMMITTED eventId=%s batch=%s " +
                                "replayCount=%d%n",
                                eventId, replayBatchId, previousReplayCount + 1);
                    }
                } catch (Exception e) {
                    session.rollback();
                    throw e;
                } finally {
                    consumer.close();
                    orderProducer.close();
                    quarantineProducer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
            factory.close();
        }
    }
}
```

Inside the same JMS transacted session, receiving the DLQ message and sending the new message to source/quarantine commit as a single broker transaction. If the send fails before commit, `rollback()` retains the DLQ message. If commit succeeds, the DLQ message is acknowledged and the new message is sent. If the client loses connection right at commit time, the client-side outcome may be indeterminate; a stable `eventId` and inbox deduplication remain necessary to protect side effects.

The code copies an **allowlist** of application properties belonging to the contract; it does not copy `JMSXDeliveryCount`, `JMSMessageID`, or broker metadata. If the contract adds properties, add them deliberately and validate data types. `replayCount` caps replay to one attempt; if the message continues failing after replay, the next DLQ pass routes it to `orders.quarantine`.

### 6.3. Auditing Replays in a Real Environment

Tool logs aid investigation, but an operational system should persist a durable replay request:

```sql
CREATE TABLE replay_request (
    replay_batch_id UUID PRIMARY KEY,
    event_id        VARCHAR(64) NOT NULL,
    source_address  VARCHAR(255),
    source_queue    VARCHAR(255),
    requested_by    VARCHAR(160) NOT NULL,
    approval_ref    VARCHAR(160) NOT NULL,
    status          VARCHAR(24) NOT NULL,
    requested_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at    TIMESTAMPTZ
);
```

Operational workflow:

1. Operator creates a request with event ID, reason, requester, and approval reference; status is `REQUESTED`.
2. Replay tool claims the request, verifies the event ID is still in the DLQ, and generates `replayBatchId`.
3. Tool sends the new message with the same event ID and batch ID, then commits the ACK + send JMS transaction.
4. After commit, update the audit row to `COMMITTED`; if moved to quarantine, use the corresponding status.
5. If the process crashes after the JMS commit but before updating the DB, the audit row stays `REQUESTED`. A reconciler searches for `replayBatchId` in replayed messages or checks DLQ/source to determine the outcome and update status.

DB auditing and JMS transactions are not automatically atomic with one another. If atomicity across both resources is required, evaluate XA/JTA; otherwise, use request status, batch ID, and reconciliation as above to handle indeterminate commit windows. Never mark `COMMITTED` before the JMS commit succeeds.

### 6.4. Running Replay and Verifying

After `evt-poison-001` has arrived in the DLQ and been investigated:

```bash
mvn -q exec:java -Dexec.mainClass=lab.retry.DlqInspector
mvn -q exec:java -Dexec.mainClass=lab.retry.DlqReplay -Dexec.args="evt-poison-001"
mvn -q exec:java -Dexec.mainClass=lab.retry.OrderConsumer
```

Expected results:

- The DLQ decreases by one message after the replay commit.
- Queue `orders` receives a new message with the same `eventId`, `replayCount=1`, and `replayBatchId`.
- The consumer processes and commits the message after the simulated fault is fixed.
- If the replayed message still fails, it returns to the DLQ with `replayCount=1`; the next replay moves it to `orders.quarantine` rather than continuing the loop.

Do not run multiple ReplayTool instances in parallel in the lab. Production replay requires batch sizes, rate limits, locks/claims, or assignment so two operators do not replay the same message concurrently.

## 7. Protecting Side Effects with Idempotency

### 7.1. Both Delivery Retries and Replays Can Produce Duplicates

There are two kinds of repetition:

- **Redelivery:** the broker delivers the same message again after a rollback or session/connection failure. The broker preserves delivery state and increments the delivery count.
- **Replay:** an operator/tool creates a new message from the DLQ. The provider assigns a new `JMSMessageID` and resets the delivery count; the logical `eventId` must still be preserved.

Therefore, never use `JMSMessageID` or `JMSXDeliveryCount` as a business deduplication key. Use a stable `eventId` and a unique constraint in the inbox.

### 7.2. Sample Inbox Table

PostgreSQL example:

```sql
CREATE TABLE consumed_event (
    event_id       VARCHAR(64) PRIMARY KEY,
    event_type     VARCHAR(120) NOT NULL,
    first_seen_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    processed_at   TIMESTAMPTZ
);
```

The consumer opens a DB transaction, inserts the event ID, and only then applies the business update:

```sql
INSERT INTO consumed_event(event_id, event_type)
VALUES (:eventId, :eventType)
ON CONFLICT (event_id) DO NOTHING;
```

- If the insert creates a new row, execute the business side effect in the same DB transaction and commit the DB.
- If the row already exists, this is a duplicate delivery/replay; skip the side effect and complete the JMS transaction.
- If the DB transaction fails, roll back both the DB and the JMS session so the broker can redeliver per policy.

The DB transaction and JMS transaction in this example are two separate resources. Committing the DB and then failing the JMS commit can cause the message to be redelivered; the `event_id` unique key prevents the redelivery from executing the side effect again. If atomic commit between DB and broker is required, evaluate XA/JTA, recovery logs, and operational overhead; inbox idempotency remains valuable for handling unexpected duplicates.

### 7.3. Commit Order Matters

| Order | Possible Failure | Consequence |
|---|---|---|
| JMS commit first, DB commit second | Process crashes after ACK but before DB commit | Message is gone from the queue while the side effect was never persisted |
| DB commit first, JMS commit second | Process crashes or JMS commit outcome is indeterminate | Message may redeliver; inbox detects the duplicate |
| DB + JMS XA transaction | Coordinator/recovery must handle both resources | Better atomicity, but more complex setup and operations |

For typical consumers, finish the idempotent DB transaction first and commit the JMS session afterward. Never claim "exactly once" merely because transacted sessions are enabled; deliveries can still repeat, while idempotency protects business outcomes.

## 8. Measuring and Verifying Lab Results

### 8.1. Metrics to Observe

| Metric | Question Answered |
|---|---|
| `orders.MessageCount` | How many messages are ready in the source queue? |
| `orders.DeliveringCount` | How many messages are currently in-flight? |
| `orders.MessagesAdded` | How many messages has the producer added? |
| `orders.MessagesAcknowledged` | How many messages has the consumer committed/ACKed? |
| `DLQ.MessageCount` | How many messages are quarantined in the DLQ? |
| `orders.quarantine.MessageCount` | How many messages exceeded the replay budget? |
| Redelivery ratio | What fraction of delivery attempts are redeliveries? |
| Oldest message age | Has the oldest waiting message breached the SLA? |
| Replay committed/quarantined | How many replays did operators perform, and how many succeeded vs. were quarantined? |

Artemis QueueControl/JMX and the management console provide queue counters. Exact attribute/API names vary by broker version; use the same source for before/after snapshots. With Classic, read destination MBeans and BrokerView usage. Do not sum active and backup metrics to double-count traffic.

### 8.2. Reconcilable Logs

A useful log line should include:

```text
timestamp
broker
sourceAddress
sourceQueue
eventId
JMSMessageID
JMSXDeliveryCount
JMSRedelivered
replayCount
replayBatchId
outcome = committed | rolled_back | dead_lettered | replayed | quarantined
failureClass
```

Do not log passwords, tokens, full payloads, or unnecessary PII. `JMSMessageID` traces a physical message; `eventId` correlates the same logical event across producer retries, redeliveries, and replays.

### 8.3. Expected Counts After the Full Lab

| Point in Time | `orders` | `DLQ` | `orders.quarantine` |
|---|---:|---:|---:|
| Before sending | 0 | 0 | 0 |
| After producer | 2 | 0 | 0 |
| After consumer | 0 | 1 | 0 |
| After replay commit and consumer processing | 0 | 0 | 0 |

These counts are expected when only the two lab messages are sent with no leftover messages. With auto-created queues, parallel tests, or leftover messages from prior runs, counts may differ; reconcile using event IDs rather than relying solely on totals.

## 9. Comparing with ActiveMQ Classic

Classic uses client-side redelivery policies and broker-side dead-letter strategies. Do not apply Artemis attributes such as `max-delivery-attempts`, `dead-letter-address`, or address-settings to Classic.

The Classic code below requires the Jakarta client matching Classic 6.x (artifact `org.apache.activemq:activemq-client-jakarta`) in a separate Maven profile. Do not place the Classic client into the same Artemis example and mix factories; older Classic lines using `javax.jms` require corresponding sources/imports and are not directly compatible with Spring Boot 3/Jakarta applications.

### 9.1. Classic Client RedeliveryPolicy

Example with an application-compatible ActiveMQ Classic Jakarta client:

```java
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.RedeliveryPolicy;

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://localhost:61616");
RedeliveryPolicy policy = factory.getRedeliveryPolicy();
policy.setInitialRedeliveryDelay(1000L);
policy.setUseExponentialBackOff(true);
policy.setBackOffMultiplier(2.0);
policy.setMaximumRedeliveryDelay(5000L);
policy.setMaximumRedeliveries(3);
```

In Classic, `maximumRedeliveries` is the number of redeliveries after the initial delivery according to the client policy. When the budget is exceeded, the client sends a poison acknowledgment so the broker applies its dead-letter strategy. Because the counting differs from Artemis, inspect `JMSXDeliveryCount` and test on your exact version rather than copying configuration numbers verbatim.

### 9.2. Individual Dead Letter Strategy

Fragment in `activemq.xml`:

```xml
<destinationPolicy>
    <policyMap>
        <policyEntries>
            <policyEntry queue=">">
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

For source queue `orders`, the individual strategy creates a prefixed DLQ, typically `DLQ.orders`. Provision destinations and ACLs per broker configuration; do not assume all messages always go to `ActiveMQ.DLQ` once individual strategy is selected.

Classic replay still follows the same principles: consume from the DLQ and send a new message inside the same transacted session when supported by the provider/broker; preserve the logical event ID, bound replays, record audits, and enforce consumer idempotency. DLQ names, client APIs, and management metrics must be verified against the running Classic version.

## 10. Extended Exercises

**Exercise 1 — Backoff:** change `redelivery-delay` to 500 ms, multiplier to 3, and max to 4 seconds. Record timestamps for each delivery; compare actual delays against configured delays.

**Exercise 2 — Budget:** send three messages with `failUntil=0`, `2`, and `99`. Predict the number of rollbacks and final state before running; cross-check `JMSXDeliveryCount`, the source queue, and the DLQ.

**Exercise 3 — Replay cap:** replay a poison message once and then intentionally let it fail again. Prove that the next pass goes to quarantine and does not create a replay loop.

**Exercise 4 — Duplicate event:** send two physical messages with the same `eventId` and different `JMSMessageID`s. Use an inbox unique key to prove the business side effect happens only once.

**Exercise 5 — Crash window:** simulate an exception after the replay tool sends the message but before `session.commit()`. Confirm rollback keeps the message in the DLQ and leaves no new message in the source queue. Then remove the exception and rerun.

**Exercise 6 — Origin:** send poison messages from two source queues with different address settings. Browse the DLQ, classify by `_AMQ_ORIG_ADDRESS`/`_AMQ_ORIG_QUEUE`, and note differences from Classic.

**Exercise 7 — Approved replay:** build an audit table containing eventId, source, reason, operator, approval, replayBatchId, replayCount, timestamp, and outcome. Disallow replay without a reason and owner.

## 11. Acceptance Checklist

- [ ] Lab Artemis broker has the source queue, DLQ, and quarantine queue properly provisioned.
- [ ] Producer sends persistent messages with a stable eventId and properly typed properties.
- [ ] Consumer uses a transacted session; processing errors trigger rollback.
- [ ] Redelivery delay/backoff takes effect and delivery attempts are bounded.
- [ ] Poison messages move to the DLQ; the source queue does not retain them indefinitely.
- [ ] DLQ can be browsed without removing messages, identifying source and event ID.
- [ ] Replay preserves eventId, creates replayBatchId, increments replayCount, and does not copy provider delivery metadata.
- [ ] DLQ ACK and source/quarantine send occur in the same JMS transaction.
- [ ] Messages exceeding the replay cap move to quarantine instead of looping.
- [ ] Inbox/idempotency protects business side effects against duplicate deliveries/replays.
- [ ] Dashboards/logs reconcile source, DLQ, quarantine, redelivery, and replay outcomes.
- [ ] Understand the differences between Artemis address settings and Classic RedeliveryPolicy/DeadLetterStrategy.

**Conclusion:** retry is the opportunity to reprocess a transient failure within the delivery budget; DLQ is the isolation point when a message can no longer be retried; replay is an operational decision to create a new message after investigating and fixing the root cause. Combining transacted sessions, backoff, DLQ metadata, replay caps, auditing, and inbox idempotency enables recovery without turning isolated errors into retry storms or duplicate side effects.
