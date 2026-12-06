# At-most-once, at-least-once, and the scope of each guarantee

> **Chapter:** Reliability  
> **Context:** Java/JMS with Apache ActiveMQ Classic and ActiveMQ Artemis. This article precisely defines the **guaranteed unit**, the **completion point of a delivery**, and the **conditions under which the guarantee remains valid**. The examples use a work queue; differences for topic subscriptions are noted where relevant.

Suppose a message `PaymentRequested(paymentRequestId=PAY-42)` has been received by a consumer, the database has recorded "payment completed", but the connection to the broker drops right before the consumer acknowledges it. The broker cannot know for sure that business processing has completed and may **redeliver the message**. If the application blindly processes it again, the customer could be charged twice.

Conversely, if acknowledgment occurs too early, the broker may consider the message finished while the application has not yet persisted the data. A process crash at that point causes the work to **never be executed**. These two cases illustrate the core trade-off between **at-most-once** and **at-least-once**.

## 1. Properly defining the guaranteed target

For **a message that has been accepted by the broker and is eligible for distribution**, the concepts used in system design are typically understood as follows:

| Model | Number of times a unit of work/message may be delivered to the processing side | Trade-off | What must **not** be inferred |
|---|---|---|---|
| **At-most-once** | At most once within the delivery scope under consideration; **may be 0 times**. | Work may be lost if a failure occurs after the acknowledgment point but before business processing. | "Sent successfully" does not mean the business logic was definitely executed. |
| **At-least-once** | May be delivered one or more times; requires retention, retry, consumer recovery, and sufficient time for successful delivery. | May receive/redeliver **duplicates** when ack/commit has not been confirmed. | Does not guarantee each side effect runs only once; does not promise infinite retries. |
| **Exactly-once at the business level** | Each logical request produces **one business outcome** despite redelivery/producer retry. | Requires additional design: idempotency keys, data transactions, reconciliation, or an appropriate coordination mechanism. | Does not appear automatically just because the broker uses `PERSISTENT` or the JMS session has `commit()`. |

**Important scope:** "One message" may be identified by the **JMS message ID of a single send attempt**, whereas "one business request" must be identified by a **business key**, such as `paymentRequestId`. If a producer resends the same request by creating a **new message with a different JMSMessageID**, the broker can deliver each message strictly according to its policy, yet the business operation is still executed twice. Therefore, you must specify whether you are guaranteeing **message delivery**, **processing attempt**, or **business effect**.

### 1.1. Four milestones that are not synonymous

```mermaid
sequenceDiagram
    participant P as Producer
    participant B as Broker
    participant C as Consumer
    participant DB as Database / External API
    P->>B: send(M)
    B-->>P: send/transaction completion
    Note over P,B: A. Producer receives response
    B->>C: deliver(M)
    Note over B,C: B. Consumer receives message
    C->>DB: Execute side effect
    DB-->>C: Confirm data transaction
    Note over C,DB: C. Business processing completes
    C->>B: ack / JMS commit
    Note over B,C: D. Broker records consumption
```

**A ≠ B ≠ C ≠ D.** A successful `send()` return does not prove the consumer received the message; consumer receipt does not prove business processing completed; and completed business processing does not prove the broker received the acknowledgment. A failure between **C and D** is a classic source of redelivery.

### 1.2. Hidden conditions of "at-least-once"

The statement "a message is guaranteed to be delivered" is only reasonable when its conditions are explicitly stated, for example:

1. The producer has sent/committed successfully according to the provider's mechanism, and the message has been routed to the appropriate queue/subscription.
2. The message has not exceeded its TTL, has not been purged, evicted, or dropped by another policy; the subscription already existed when needed.
3. The broker has sufficient persistence/HA and resources to withstand the failure types under consideration.
4. The consumer eventually comes back online, can connect, has permission to receive, and does not encounter a permanent error.
5. Retry/redelivery and failed-message handling mechanisms allow the work to be retried; once retry attempts are exhausted, the message may go to a **DLQ** instead of continuing processing.

If someone says "at-least-once processing" when the policy only retries five times and then moves to a DLQ, a more accurate description is **redelivery capability for processing**, followed by **routing to a remediation flow**. You must not promise that the application will definitely execute every message successfully.

## 2. At-most-once: acknowledging before business processing completes

The at-most-once model fits work that **is allowed to be missed**: real-time location updates, optional telemetry samples, or temporary display signals. In practice, a processing pipeline achieves "no consumer-layer retry" behavior when the broker/provider considers the message consumed **before the application completes the side effect**.

### 2.1. Example with `AUTO_ACKNOWLEDGE` and synchronous receive

```java
Session session = connection.createSession(
    false, Session.AUTO_ACKNOWLEDGE);
MessageConsumer consumer = session.createConsumer(
    session.createQueue("telemetry.samples"));
connection.start();

Message message = consumer.receive(5000);
if (message != null) {
    // With synchronous receive in AUTO_ACKNOWLEDGE,
    // the provider acknowledges the message when receive() returns successfully.
    saveSampleToDatabase(message); // The process may crash here.
}
```

`saveSampleToDatabase` is a hypothetical application method. If the process crashes **after `receive()` returns but before saving the data**, the message may already have been acknowledged by the provider, so the broker has no obligation to redeliver it merely because the application has not finished processing. This is a **work-loss window** when decoupling business logic from acknowledgment.

**Distinction needed:** With an asynchronous `MessageListener` and `AUTO_ACKNOWLEDGE`, ack semantics are tied to when the callback returns normally. Do not generalize that all `AUTO_ACK` modes acknowledge **before** the code inside `onMessage` runs. If the callback catches an error and returns normally, the provider may treat the delivery as successful. To choose accurately for each receive style, you must examine the exact API and acknowledgment timing.

### 2.2. Is `NON_PERSISTENT` equivalent to at-most-once?

**No.** `DeliveryMode.NON_PERSISTENT` is the **message persistence mode when sending**: it does not have the same survival guarantee across broker failures as `PERSISTENT`. By contrast, at-most-once/at-least-once refers to **delivery count/redelivery capability and the impact of the ack point**. A `PERSISTENT` message can still be lost from an application-processing perspective if acknowledged too early; a `NON_PERSISTENT` message can still be redelivered while the broker remains running.

`DUPS_OK_ACKNOWLEDGE` is **also not at-most-once**: this mode allows the provider to defer acknowledgment and increases the chance of duplicate delivery.

## 3. At-least-once: acknowledging after processing completes

In business queues where work must be preserved, the common pattern is to **ack/commit only after processing completes**. If the consumer dies before that point, the broker can treat the message as incomplete and redeliver it after recovery.

```mermaid
flowchart TD
    B["Queue has unacknowledged message"] --> C["Consumer receives M"]
    C --> D{"Business processing"}
    D -->|"Success"| DB["Commit side effect"]
    DB --> ACK["JMS ack / commit"]
    ACK --> END["Message completed on broker"]
    D -->|"Transient error"| RB["Rollback / no ack"]
    RB --> RETRY["Redelivery per policy"]
    RETRY --> C
    RETRY -->|"Exceeded retry limit"| DLQ["DLQ / manual remediation"]
    DB -->|"Crash before JMS commit"| RETRY
```

The diagram shows that a **stronger guarantee against missing work** comes at the cost of **possible duplicate processing**. The broker cannot automatically know whether an HTTP call, money transfer, or database transaction outside JMS has completed if it has not received the corresponding ack/commit.

### 3.1. Scope of `CLIENT_ACKNOWLEDGE` and JMS transactions

`CLIENT_ACKNOWLEDGE` allows the application to call `message.acknowledge()` after processing. However, a single `acknowledge()` call can acknowledge **all messages consumed within the same `Session`** up to that point, not just the message on which it was called. If the application needs clear batch boundaries, it can use a **transacted session**:

```java
Session session = connection.createSession(
    true, Session.SESSION_TRANSACTED);
MessageConsumer consumer = session.createConsumer(
    session.createQueue("orders.commands"));
connection.start();

Message m = consumer.receive(10000);
if (m != null) {
    try {
        updateBusinessState(m); // Assumes idempotent side effect.
        session.commit();       // Completes receive in JMS transaction.
    } catch (BusinessUnavailableException retryable) {
        session.rollback();     // Message may be redelivered.
    }
}
```

`updateBusinessState` and `BusinessUnavailableException` are illustrative business components. **A local JMS transaction does not automatically include database or REST calls** inside that method. If `session.commit()` throws a `JMSException` due to a lost connection, the commit state may be **indeterminate**: the broker may have completed it while the response was lost. Do not automatically assume "commit failed, so none of the business logic ran".

### 3.2. Producers can also create duplicates

Suppose a producer sends `PaymentRequested`:

1. The broker receives and stores message M1.
2. The response to the producer is lost; `send()` or `commit()` reports an error.
3. The producer retries with a new send command, creating M2 with the same `paymentRequestId` but a **different JMSMessageID**.
4. The consumer processes M1 and M2; each message is acknowledged once, yet the customer is still charged twice if idempotency is missing.

This type of duplicate cannot be solved solely with `JMSRedelivered` or `JMSXDeliveryCount`: M2 is a **new message** and may carry the first-delivery flag. You must distinguish requests using a stable business request key, such as `paymentRequestId`.

## 4. Failure matrix: what has been confirmed?

Assume the message is sent `PERSISTENT` to an appropriate queue, the broker has persistence enabled, and the consumer performs a database side effect using a JMS transaction:

| Failure point | Possible database state | What can the broker do? | Impact on the application |
|---|---|---|---|
| Before producer `send/commit` completes | Not yet involved. | The message may not exist **or may already have been accepted** if the response was lost. | Producer retries require business idempotency. |
| After broker accept, before delivery | Not yet processed. | Store/recover if policy and persistence conditions are met. | Can be delivered once the consumer is active. |
| After delivery, before database commit | Not completed. | If JMS has not acked, it can redeliver. | Retry is usually safe if the DB has no side effect yet. |
| **After DB commit, before JMS commit** | **Completed.** | May redeliver M. | Risk of **double processing**; requires idempotency. |
| During `session.commit()`, response lost | May already be completed. | The JMS transaction **may or may not have committed**. | JMS outcome is **UNKNOWN**; requires reconciliation and idempotency. |
| After successful JMS commit | Completed if DB committed earlier. | No longer pending M because the receive turn committed. | Completed under normal conditions; does not prevent the producer from sending M2 with the same business key. |
| Handler returns permanent error | May not be processed. | Redelivers up to limit; may move to DLQ per policy. | At-least-once delivery attempt **is not synonymous** with business success. |

**Lesson from the table:** a message can only be considered "guaranteed processed exactly once" within a specific scope. Because the database and the broker are **two independent transactional resources**, there is always a boundary that can cause duplicate delivery unless coordination or idempotency is present.

## 5. Classic and Artemis configuration: multi-layered guarantees

There is no single broker option `deliveryGuarantee=atLeastOnce`. You must combine send mode, queue/subscription existence, persistence, acknowledgment, and redelivery/DLQ.

| Layer | ActiveMQ Classic | ActiveMQ Artemis |
|---|---|---|
| Send durability request | `MessageProducer.setDeliveryMode(PERSISTENT)`. | Same JMS semantics when using an appropriate client. |
| Message storage on broker | Persistence adapter such as KahaDB/JDBC; verify broker has persistence enabled and the store is working. | Durable queue binding and configured journal/paging/store, with persistence health monitored. |
| Receive completion | `acknowledge()` or `Session.commit()` depending on mode. | Same JMS principles; core routing to the queue must also be correct. |
| Redelivery | Classic client has `RedeliveryPolicy`; broker has dead-letter strategy. | Broker typically uses `address-setting` with `redelivery-delay`, `max-delivery-attempts`, `dead-letter-address`. |
| Offline topic | Requires a durable subscription registered **before** publishing events. | Also requires the corresponding durable subscription/queue binding to already exist. |
| Exceeding retry limit | Policy may move the message to a DLQ; this **does not** confirm business processing succeeded. | Similarly, the actual DLQ queue/address must be configured and monitored. |

### 5.1. Classic: limiting redelivery from the client

With the **Classic client `org.apache.activemq.ActiveMQConnectionFactory`**, for example:

```java
ActiveMQConnectionFactory factory =
    new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");
factory.getRedeliveryPolicy().setInitialRedeliveryDelay(1000L);
factory.getRedeliveryPolicy().setUseExponentialBackOff(true);
factory.getRedeliveryPolicy().setBackOffMultiplier(2.0);
factory.getRedeliveryPolicy().setMaximumRedeliveries(5);
```

This is a **Classic extension API**, not a standard method on JMS `ConnectionFactory`. `maximumRedeliveries=5` is the Classic client's **redelivery** limit and must not be equated directly with Artemis's `max-delivery-attempts` field. You must inspect the Classic broker's dead-letter strategy and how the client sends a poison acknowledgment once attempts are exhausted.

### 5.2. Artemis: policy on the broker

A **snippet** inside `<address-settings>` of `<artemis-instance>/etc/broker.xml`:

```xml
<address-setting match="orders.commands">
    <redelivery-delay>1000</redelivery-delay>
    <redelivery-delay-multiplier>2.0</redelivery-delay-multiplier>
    <max-delivery-attempts>6</max-delivery-attempts>
    <dead-letter-address>DLQ</dead-letter-address>
</address-setting>
```

`DLQ` here is the **target address**; the broker must also have a mechanism to create/bind a suitable queue to receive dead-letter messages (static configuration or supported auto-create). This XML snippet is not the entire broker file. You must check address patterns, routing types, expiry policies, dead-letter resources, and the running Artemis version.

**A general limitation:** a `PERSISTENT` message can still exceed its TTL, be purged/evicted, or move to a DLQ; the consumer can still fail to ever process it successfully. To promise recovery across power loss, you must also evaluate store/replication, disk, failover mechanisms, and operational procedures, not just these redelivery lines.

## 6. Hands-on: at-least-once delivery with idempotent database outcome

The lab goal is to surface **the exact failure window after database commit and before JMS commit**:

1. The producer sends an `ORDER-1001` message to the `lab.reliability.orders` queue with delivery mode `PERSISTENT`.
2. The consumer uses a **transacted JMS session** to receive the message and insert a row into an H2 database **with a primary key on the business ID**.
3. The `consume-gap` mode completes the database commit and intentionally closes the JMS session **without committing the JMS receive**, simulating a process crash in the gap between the two systems.
4. The next `consume` run receives the message again and sees the key already exists; it **does not create a second side effect**, and then commits JMS to finish receiving.
5. Running `send` again creates a different JMS message for the **same business ID**; the consumer still does not create an extra database row.

This is a **database-effect counting** experiment, not a proof of broker exactly-once delivery. For reproducibility, it uses **ActiveMQ Classic 5.x** and `javax.jms`; business state is stored in an **H2 file database** so it persists across Java runs.

### 6.1. Maven

Create a Maven project with two files, `pom.xml` and `src/main/java/lab/DeliveryGuaranteeLab.java`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>lab.activemq</groupId>
  <artifactId>delivery-guarantee-lab</artifactId>
  <version>1.0-SNAPSHOT</version>
  <properties>
    <maven.compiler.release>11</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
  <dependencies>
    <dependency>
      <groupId>org.apache.activemq</groupId>
      <artifactId>activemq-client</artifactId>
      <version>5.18.4</version>
    </dependency>
    <dependency>
      <groupId>com.h2database</groupId>
      <artifactId>h2</artifactId>
      <version>2.2.224</version>
    </dependency>
  </dependencies>
  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.11.0</version>
      </plugin>
      <plugin>
        <groupId>org.codehaus.mojo</groupId>
        <artifactId>exec-maven-plugin</artifactId>
        <version>3.2.0</version>
      </plugin>
    </plugins>
  </build>
</project>
```

The versions listed above are **reproducible examples** for `javax.jms` code, not claims that they are the latest releases. Choose libraries and a JVM compatible with your environment in real usage; an Artemis application with Jakarta Messaging requires changing both the dependency and the `jakarta.jms` package.

### 6.2. Java consumer and producer

```java
package lab;

import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class DeliveryGuaranteeLab {
    private static final String BROKER =
            "tcp://127.0.0.1:61616";
    private static final String QUEUE =
            "lab.reliability.orders";
    private static final String BUSINESS_ID = "ORDER-1001";
    // Database file persists across runs (same working directory).
    private static final String DB =
            "jdbc:h2:file:./reliability-demo-db";

    private DeliveryGuaranteeLab() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: send | consume-gap | consume | count");
        }
        initDatabase();
        if ("count".equals(args[0])) {
            printRowCount();
            return;
        }
        String url = System.getenv("ACTIVEMQ_BROKER_URL");
        if (url == null || url.trim().isEmpty()) {
            url = BROKER;
        }
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        switch (args[0]) {
            case "send":
                send(factory);
                break;
            case "consume-gap":
                consume(factory, true);
                break;
            case "consume":
                consume(factory, false);
                break;
            default:
                throw new IllegalArgumentException("Invalid mode");
        }
    }

    private static void initDatabase() throws SQLException {
        try (java.sql.Connection db =
                    DriverManager.getConnection(DB, "sa", "");
             Statement statement = db.createStatement()) {
            statement.execute(
                "CREATE TABLE IF NOT EXISTS processed_orders (" +
                " business_id VARCHAR(100) PRIMARY KEY," +
                " processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)");
        }
    }

    private static void printRowCount() throws SQLException {
        try (java.sql.Connection db =
                    DriverManager.getConnection(DB, "sa", "");
             Statement statement = db.createStatement();
             ResultSet rows = statement.executeQuery(
                 "SELECT COUNT(*) FROM processed_orders")) {
            rows.next();
            System.out.println("BUSINESS_ROWS=" + rows.getLong(1));
        }
    }

    private static Connection openConnection(
            ActiveMQConnectionFactory factory) throws JMSException {
        String user = System.getenv("ACTIVEMQ_USER");
        String password = System.getenv("ACTIVEMQ_PASSWORD");
        return (user == null || user.trim().isEmpty())
                ? factory.createConnection()
                : factory.createConnection(user, password);
    }

    private static void send(ActiveMQConnectionFactory factory)
            throws JMSException {
        Connection connection = openConnection(factory);
        Session session = null;
        MessageProducer producer = null;
        try {
            session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            Queue destination = session.createQueue(QUEUE);
            producer = session.createProducer(destination);
            producer.setDeliveryMode(DeliveryMode.PERSISTENT);
            TextMessage message = session.createTextMessage(
                    "Create an order record");
            message.setStringProperty("businessId", BUSINESS_ID);
            producer.send(message);
            session.commit();
            System.out.println("SENT/COMMITTED businessId=" + BUSINESS_ID
                    + " JMSMessageID=" + message.getJMSMessageID());
        } finally {
            close(producer);
            close(session);
            close(connection);
        }
    }

    private static void consume(
            ActiveMQConnectionFactory factory, boolean simulateGap)
            throws Exception {
        Connection connection = openConnection(factory);
        Session session = null;
        MessageConsumer consumer = null;
        try {
            session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            consumer = session.createConsumer(session.createQueue(QUEUE));
            connection.start();

            Message message = consumer.receive(10000);
            if (message == null) {
                System.out.println("NO_MESSAGE in 10 seconds");
                return;
            }
            String businessId = message.getStringProperty("businessId");
            if (businessId == null || businessId.isEmpty()) {
                session.rollback();
                throw new IllegalArgumentException("Missing businessId");
            }
            System.out.println("DELIVERED id="
                    + message.getJMSMessageID()
                    + " redelivered=" + message.getJMSRedelivered());

            boolean inserted;
            try {
                // Database transaction is independent of JMS transaction.
                inserted = insertOnce(businessId);
            } catch (SQLException databaseFailure) {
                // Retryable; rollback JMS so broker still has a chance to redeliver.
                try {
                    session.rollback();
                } catch (JMSException rollbackFailure) {
                    databaseFailure.addSuppressed(rollbackFailure);
                }
                throw databaseFailure;
            }
            System.out.println(inserted
                    ? "DB_INSERTED " + businessId
                    : "DB_DUPLICATE_SKIPPED " + businessId);

            if (simulateGap) {
                System.out.println(
                    "SIMULATED_GAP: DB committed, JMS not committed.");
                // Returning closes the session with the receive transaction uncommitted.
                // The broker may redeliver on the next run.
                return;
            }
            try {
                session.commit(); // Acknowledge message after database effect.
                System.out.println("JMS_COMMITTED " + businessId);
            } catch (JMSException commitFailure) {
                System.err.println(
                    "JMS_COMMIT_UNKNOWN: result may already be committed");
                throw commitFailure;
            }
        } finally {
            close(consumer);
            close(session);
            close(connection);
        }
    }

    // One database effect with a unique key per BUSINESS request.
    private static boolean insertOnce(String businessId)
            throws SQLException {
        try (java.sql.Connection db =
                    DriverManager.getConnection(DB, "sa", "")) {
            db.setAutoCommit(false);
            try (PreparedStatement insert = db.prepareStatement(
                    "INSERT INTO processed_orders(business_id) VALUES(?)")) {
                insert.setString(1, businessId);
                boolean inserted;
                try {
                    insert.executeUpdate();
                    inserted = true;
                } catch (SQLException duplicateOrFailure) {
                    if (!"23505".equals(duplicateOrFailure.getSQLState())) {
                        throw duplicateOrFailure;
                    }
                    inserted = false; // Primary key already exists.
                }
                if (inserted) {
                    db.commit();
                } else {
                    db.rollback();
                }
                return inserted;
            } catch (SQLException failure) {
                try {
                    db.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    private static void close(MessageProducer item) {
        if (item != null) {
            try { item.close(); } catch (JMSException e) {
                System.err.println("Producer cleanup: " + e);
            }
        }
    }
    private static void close(MessageConsumer item) {
        if (item != null) {
            try { item.close(); } catch (JMSException e) {
                System.err.println("Consumer cleanup: " + e);
            }
        }
    }
    private static void close(Session item) {
        if (item != null) {
            try { item.close(); } catch (JMSException e) {
                System.err.println("Session cleanup: " + e);
            }
        }
    }
    private static void close(Connection item) {
        if (item != null) {
            try { item.close(); } catch (JMSException e) {
                System.err.println("Connection cleanup: " + e);
            }
        }
    }
}
```

### 6.3. What is guaranteed in the code above?

Each transacted `Session` handles **one receive turn**, then either calls `commit()` or closes the uncommitted session. The `consume-gap` experiment does not actually kill the JVM; it reproduces the exact **transaction gap** by completing the DB commit and then closing the session with an uncommitted JMS receive turn. When the session/connection closes, the broker can redeliver the message. This experiment is safer than killing the process and is sufficient to observe the duplicate risk.

**The `processed_orders.business_id` primary key is the deduplication point.** A redelivered message with the same business ID, even with a different `JMSMessageID` from a producer retry, cannot insert a second row. This approach only protects **effects inside the H2 transaction**; if the function also calls an external payment service after writing to the database without idempotency on that service, it does not solve exactly-once payment.

`SQLException` and JMS errors can occur at different stages. The code logs `JMS_COMMIT_UNKNOWN` when commit loses its response; it does not call `commit()` again or claim the broker rolled back. For the database, if `db.commit()` hits an I/O error and the outcome is unclear, redelivery with the same key and checking the state in the database are reconciliation tools, **not proof that no effect occurred**.

## 7. Execution and verification

Start a **dedicated ActiveMQ Classic broker for the lab**, with persistence enabled and an OpenWire endpoint matching `ACTIVEMQ_BROKER_URL` (default 61616). The two receive commands should only run when no other worker is consuming from the `lab.reliability.orders` queue. If leftover messages exist from a previous attempt, ordering results may differ; inspect the lab queue or use a fresh business ID/lab queue for a clean test run.

From the Maven project directory, run sequentially:

**Step 1 — record database state and send one message:**

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.DeliveryGuaranteeLab" "-Dexec.args=count"
mvn -q compile exec:java "-Dexec.mainClass=lab.DeliveryGuaranteeLab" "-Dexec.args=send"
```

If the database/queue is new, the row count before sending is `BUSINESS_ROWS=0`. The producer sends a `PERSISTENT` message and only prints `SENT/COMMITTED` after the producer's `session.commit()`.

**Step 2 — receive the message, commit the database, and do *not* commit JMS:**

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.DeliveryGuaranteeLab" "-Dexec.args=consume-gap"
mvn -q compile exec:java "-Dexec.mainClass=lab.DeliveryGuaranteeLab" "-Dexec.args=count"
```

Typical output:

```text
DELIVERED id=ID:... redelivered=false
DB_INSERTED ORDER-1001
SIMULATED_GAP: DB committed, JMS not committed.
BUSINESS_ROWS=1
```

**Step 3 — new consumer receives the redelivered message:**

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.DeliveryGuaranteeLab" "-Dexec.args=consume"
mvn -q compile exec:java "-Dexec.mainClass=lab.DeliveryGuaranteeLab" "-Dexec.args=count"
```

Typical output:

```text
DELIVERED id=ID:... redelivered=true
DB_DUPLICATE_SKIPPED ORDER-1001
JMS_COMMITTED ORDER-1001
BUSINESS_ROWS=1
```

The second receive may carry `JMSRedelivered=true`; the exact state also depends on the provider/broker. What matters is that **the business key already exists, no extra effect occurs**, and the JMS receive turn is eventually committed. Do not use the `JMSRedelivered` flag as the sole source of deduplication.

**Step 4 — producer resends the same business ID under a new JMS message ID:**

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.DeliveryGuaranteeLab" "-Dexec.args=send"
mvn -q compile exec:java "-Dexec.mainClass=lab.DeliveryGuaranteeLab" "-Dexec.args=consume"
mvn -q compile exec:java "-Dexec.mainClass=lab.DeliveryGuaranteeLab" "-Dexec.args=count"
```

The result must still be **one row in the database** for `ORDER-1001`. This illustrates a producer retry creating a **separate message**: `JMSRedelivered` may be `false`, yet the idempotency logic still recognizes that the request has already been processed.

**Conclusions permitted from the lab:** the queue was able to redeliver an uncommitted JMS receive, and the H2 table with a business primary key did not write duplicates under the test conditions. **Not proven:** that the broker or database achieves exactly-once across all crash/failover types, all kinds of side effects, or in production.

## 8. Which guarantees apply to queues, topics, and DLQs?

| Scenario | Guaranteed delivery unit | Design limitations |
|---|---|---|
| **Queue**, one consumer present | Messages in the queue are delivered to an eligible consumer; multiple consumers compete for processing. | A consumer crash after a side effect but before ack may cause the message to move to another consumer. |
| **Topic + non-durable subscriber** | Events are routed to active subscriptions. | An offline subscriber may miss events, even when the producer sends `PERSISTENT`. |
| **Topic + durable subscription** | Dedicated backlog for a subscription created **before publishing** and still existing. | Ack, TTL, quotas, and broker recovery still determine whether events remain pending. |
| **Shared durable subscription** when supported by client/broker | One subscription with multiple consumers sharing a message stream. | Redelivery to another consumer can occur; each service needing an independent backlog must have its own subscription. |
| **DLQ** after retries exhausted | Message is moved to an error-handling branch per policy. | **Not equivalent to the consumer having successfully completed the work.** Requires alerts, triage, and idempotent reprocessing. |

In Artemis, `ANYCAST`/`MULTICAST` routing selects the queues that receive messages; at-most/at-least-once **is not a routing type**. For a multicast address with two subscription queues, each queue has its own ack/backlog position. One subscription finishing processing does not mean the other subscription has finished.

## 9. Options commonly mistaken for "exactly once"

- **`PERSISTENT`:** increases message retention guarantees across broker failures, does not force the database and broker to commit atomically.
- **JMS local transacted `Session`:** can coordinate JMS sends/receives **within the same session transaction**, does not automatically include JDBC/HTTP transactions.
- **`JMSXDeliveryCount` or `JMSRedelivered`:** useful for observing retries, not a business deduplication key; a producer resend creating a new message does not necessarily carry the redelivered flag.
- **Single-instance consumer:** can still crash after a side effect, with the broker redelivering when the instance restarts.
- **`AUTO_ACKNOWLEDGE`:** reduces control over the ack point in certain receive styles; does not make running business logic atomic.
- **XA/JTA:** can coordinate resource managers that genuinely participate in a distributed transaction, but does not by default cover an external REST API and requires evaluating timeouts, recovery, supportability, and operational cost.
- **Transactional outbox:** ties database updates and event/outbox records into **one DB transaction**, after which a relay publishes the message; the relay can still publish duplicates, so the consumer needs idempotency/inbox.

### 9.1. Inbox/idempotency pattern for multi-worker systems

With multiple competing consumers on a queue accessing the same database, you need **an atomic uniqueness constraint** such as:

```sql
CREATE TABLE processed_requests (
    consumer_name VARCHAR(100) NOT NULL,
    business_request_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, business_request_id)
);
```

If each service has different business logic for the same event, use the `(consumer_name, business_request_id)` pair instead of a system-wide shared business ID key. If other database side effects exist, put the key check and the side effect writes in the **same DB transaction**, avoiding a separate "check existence → process → write key" flow that has a race condition.

If the business logic calls an external payment API, you need an **API-supported idempotency key** or a payment status reconciliation process; a local inbox table alone cannot make an HTTP call and a DB transaction atomic.

## 10. Operations and guarantee verification criteria

To evaluate an "at-least-once" claim for an ActiveMQ pipeline, do not just run a single send/receive in the happy path. Test the critical failure windows:

| Test scenario | Expected observation | Conclusion to draw |
|---|---|---|
| Consumer dies before database commit | Unacknowledged message can be redelivered. | Work still has a chance to complete when the service recovers. |
| Consumer dies **after** DB commit, before JMS commit | Message may be redelivered, DB deduplicates. | Side effect is not duplicated. |
| Producer loses `send/commit` response and retries | Two JMSMessageIDs with the same business ID may appear. | Business deduplication by stable key, not relying on the redelivered flag. |
| Broker restarts with unacknowledged messages | Persistent messages are recovered given proper store/config. | Must verify journal/store, TTL, and queue state. |
| Consumer hits a permanent processing error | Bounded retries, then DLQ/quarantine per policy. | Have alerts/triage/reprocessing; do not treat as successful processing. |
| Topic subscriber offline during publish | Durable subscription receives appropriate backlog; non-durable may miss it. | Guarantee scope depends on the pre-created subscription type. |
| `commit()` loses response | Log `UNKNOWN` state and apply idempotency. | Do not infer from the exception that the broker definitely rolled back. |

Minimum metrics to observe include **pending/in-flight**, message wait time, redelivery count, expired/DLQ message count, `send/commit` errors, duplicate business keys, and successful processing rate. If DLQ grows while the "successful receive rate" remains high, the system may still be **losing business requests on the main processing path**.

Do not rely on a single clean restart to conclude that the system survives power loss or disk failure. Those failure modes require testing and durable storage/replication infrastructure aligned with real SLAs.

## 11. Scenario questions

**1. A consumer receives M, writes to the DB successfully, and dies before ack. Is this at-most-once or at-least-once?**  
At the delivery level, an **at-least-once design with redelivery** can deliver M again. The business outcome can be duplicated if idempotency is missing.

**2. A producer sends M1 and M2 with the same `paymentRequestId`, and each message is received once by the consumer. Is single payment guaranteed?**  
No. M1 and M2 are two different JMS messages. Business idempotency must rely on a stable `paymentRequestId`, not on the delivery count of each JMSMessageID.

**3. Does switching all messages to `NON_PERSISTENT` turn the pipeline into at-most-once?**  
No. That is a persistence property; the broker can still redeliver messages that remain alive. Delivery guarantees depend on the ack point and retry behavior.

**4. The broker moves a message to the DLQ after six delivery attempts. Does this satisfy "every payment completes"?**  
Not yet. It satisfies the requirement to **retain a trace of unprocessable work** when the DLQ works properly, but the payment operation is still pending or failed. Remediation, reconciliation, and reprocessing workflows are required.

**5. Do a transacted JMS session and a JDBC local transaction automatically give exactly-once?**  
No. Two independent commits create a failure window between the DB and JMS. To achieve a single business effect, use a unique business key/idempotent side effect or an appropriate coordinated transaction mechanism.

**6. A durable topic subscription was enabled after an event was published. Can we ask the broker to redeliver the old event?**  
Not by default. The subscription must exist beforehand to accumulate the appropriate backlog; reading historical events by offset requires a separate replay/event store design.

## 12. Key takeaways on guarantee scope

**At-most-once** prioritizes avoiding delivery retries while accepting potential work loss; **at-least-once** prioritizes keeping processing opportunities via retry/redelivery while accepting duplicates. Both are meaningful only when explicitly defining the **unit** (message or business request), the **completion point** (broker ack or side effect), and the **operating conditions** (persistence, TTL, subscription, retry limit, DLQ, recoverability).

With ActiveMQ Classic and Artemis, a business pipeline requiring reliability typically chooses **persistent delivery + ack/transaction after processing + controlled redelivery + DLQ + business idempotency**. Broker-layer guarantees and external database/API-layer guarantees are **two different scopes**; proper design means controlling the boundary between them, especially when the producer retries or `commit()` returns an indeterminate result.
