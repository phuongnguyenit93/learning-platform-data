# Transacted Session: commit, rollback, and Local Transaction Boundaries in JMS

> **Chapter:** Acknowledgments and Transactions  
> **Module Scope:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — ActiveMQ Classic and Artemis in asynchronous communication using queues, topics, routing, and JMS; Java producers/consumers, acknowledgment, transactions, redelivery, DLQ, security, and reliable broker operations.  
> **Sole Focus:** Semantics of a **JMS transacted Session**, how `commit()` and `rollback()` simultaneously affect **messages sent and received on the same Session**, how to verify with Java code, and **the boundary of a local transaction** when the application also uses a database or a second broker.

## 1. Objective and Concrete Problem

Suppose a worker performs three steps:

1. Receives `OrderPaid(orderId=O-101)` from queue `lab.tx.in`.
2. Creates message `PrepareShipment(orderId=O-101)` and sends it to queue `lab.tx.out`.
3. Confirms to the broker that `OrderPaid` has been processed.

If the worker **acks the input first and then sends the output**, a crash in between drops creation of the shipping request. If it **sends the output first and then acks the input**, a crash in between can leave the output message existing while the input is redelivered, causing **duplicate sending**.

A **transacted Session** combines **both JMS operations within the same broker/session** into one unit of work:

```text
                         ONE JMS TRANSACTED SESSION
                    ┌────────────────────────────────┐
Queue lab.tx.in ────►│ receive(OrderPaid O-101)      │
                    │ send(PrepareShipment O-101)   ├────► Queue lab.tx.out
                    │ commit() OR rollback()        │
                    └────────────────────────────────┘

If COMMIT succeeds:
    input:  OrderPaid is acknowledged/removed from the input queue
    output: PrepareShipment is published, ready for another consumer

If ROLLBACK:
    input:  OrderPaid is not acknowledged; eligible for redelivery
    output: PrepareShipment is uncommitted, does not exist as a completed send
```

You do **not** need two separate “ack input” and “commit output” commands: the same `Session` is the atomic boundary for the JMS operations managed by that Session.

After reading this lesson, you should be able to explain and test:

- How to create a transacted `Session` and the effect of session mode.
- Exactly which messages `commit()`/`rollback()` encompass.
- When acknowledgment occurs in a transacted session.
- Why two Sessions, two Connections, two brokers, or JMS + JDBC **do not automatically share** a local transaction.
- What happens if a worker crashes, gets redelivered messages, or is unsure whether `commit()` succeeded.
- How to record logs/metrics and write tests without mistakenly concluding “end-to-end exactly once”.

## 2. Creating a Transacted Session and Identifying the Right Boundary

### 2.1. Traditional JMS API (Classic 5.x, `javax.jms`)

```java
Connection connection = connectionFactory.createConnection();
Session session = connection.createSession(
        true, Session.SESSION_TRANSACTED);

try {
    // MessageConsumer and MessageProducer are created FROM this session.
    // ...
    session.commit();
} catch (JMSException | RuntimeException error) {
    session.rollback();
    throw error;
} finally {
    session.close();
    connection.close();
}
```

An easily missed detail: the JMS 1.1 signature is `createSession(boolean transacted, int acknowledgeMode)`.

- When `transacted=true`, **the acknowledgeMode value is ignored**. Use `Session.SESSION_TRANSACTED` to **express intent**, even though the boolean `true` is what decides in this overload.
- `Session.SESSION_TRANSACTED` is **not** a peer acknowledgment choice that can be enabled in a `transacted=false` session.
- The session operates in transacted mode until closed; `commit()`/**`rollback()` ends the current transaction**, and the next JMS operation belongs to a new transaction.
- `Connection.start()` is required for a consumer to begin receiving messages. A producer can send before the connection starts, though labs should call `start()` before attempting to receive.

**The transaction scope is the `Session`**, not the entire `Connection` and certainly not the entire application. Two Sessions on the same Connection still have **two independent local transactions**.

### 2.2. JMS 2.0 / Jakarta Messaging Simplified API

JMS 2.0 added `JMSContext`; Jakarta Messaging 3.x uses `jakarta.jms` instead of `javax.jms`. In Java SE:

```java
try (JMSContext context =
         factory.createContext(JMSContext.SESSION_TRANSACTED)) {
    // Consumer and producer are created from the same JMSContext.
    Message message = context.createConsumer(inputQueue).receive(5000L);
    if (message != null) {
        context.createProducer().send(outputQueue, "next-step");
        context.commit();
    } else {
        context.rollback();
    }
}
```

`JMSContext` hides the `Connection`/`Session` objects, **without changing the transaction boundary**. `context.commit()` and `context.rollback()` still only affect JMS operations of **that context**.

Jakarta EE / container-managed applications may use `JTA` or container-managed transactions with their own rules; **do not copy Java SE `commit()` code** directly into an environment managed by a transaction manager. The examples below use **application-managed local JMS transactions**.

### 2.3. Do Not Confuse Scope by Object

| Object | Is It a Local JMS Transaction Boundary? | Consequence |
|---|---|---|
| `Message` | No | An individual message does not own a transaction |
| `MessageProducer` | No | Two producers in the same Session can participate in one transaction |
| `MessageConsumer` | No | Two consumers in the same Session can receive in the same transaction |
| **`Session`** | **Yes** | `commit/rollback` applies to all send/receive operations since the previous boundary |
| `JMSContext` in simplified API | Yes, via the session it manages | Logically equivalent to a transacted session |
| `Connection` | No | Two Sessions on the same Connection do not automatically commit together |
| `DataSource`/`JDBC Connection` | No | DB's own transaction, not covered by JMS local commit |
| Second broker | No | A local Session on broker 1 does not commit the journal of broker 2 |

**Golden rule:** If you want **atomic ack input + publish output**, create both **consumer and producer from the same transacted Session** targeting **the same JMS provider/broker transaction domain**. Splitting them across two Sessions even on the same broker loses that atomic boundary.

## 3. Commit and Rollback Mechanics: What Exactly Is Finalized?

### 3.1. Transaction Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Active: create transacted Session
    Active --> Active: receive / send / receive / send...
    Active --> Committing: commit()
    Active --> RollingBack: rollback()
    Committing --> Active: commit succeeds, new transaction starts on next operation
    RollingBack --> Active: rollback succeeds, new transaction starts on next operation
    Active --> Closed: close() / connection closed
    Closed --> [*]
```

You can think of each interval between two `commit/rollback` calls as a **set of JMS changes**:

```text
Transaction T1:
   receive(A)
   receive(B)
   send(X)
   send(Y)
   commit()     -> A and B are acked; X and Y are committed

Transaction T2:
   receive(C)
   send(Z)
   rollback()   -> C is not acked; Z is discarded in transaction T2

Transaction T3:
   send(K)
   commit()     -> K is sent; no messages to ack
```

**There is no mechanism to “commit X separately, roll back B separately” within the same T1.** If independent boundaries are needed, split into appropriate transactions/sessions. Calling `Message.acknowledge()` on a message in a transacted Session **is not a substitute for `commit()`**; acknowledgment in a transacted session is governed by commit.

### 3.2. Outcomes After Commit/Rollback

Suppose input has one message `I-1`, output is empty, and there are no other consumers:

| Event | Input Queue | Output Queue | Explanation |
|---|---|---|---|
| Not received yet | `I-1` ready | Empty | Initial state |
| `receive(I-1)` before commit | `I-1` delivering/in-flight | Empty | Input not yet acked; message not necessarily browsable |
| `send(O-1)` on same Session, before commit | `I-1` in-flight | `O-1` not visible as a committed message | Producer send has not committed the transaction |
| `commit()` succeeds | No `I-1` pending | Committed `O-1` present | Both JMS changes complete together |
| **Or** `rollback()` | `I-1` eligible for redelivery | No `O-1` from that transaction | Discards uncommitted JMS changes |
| Connection lost before transaction ends | May redeliver after recovery | No output **if transaction was not committed** | Broker handles incomplete transaction per recovery |
| Connection lost *during commit* | **Uncertain from client perspective** | **Uncertain from client perspective** | Must inspect broker/business state before retrying |

**Important:** `commit()` throwing an exception when the network drops **does not prove** the broker rolled back. The broker may have committed and lost the response on the return path. This is an **in-doubt outcome** from the application's viewpoint; you cannot conclude no output exists simply by catching `JMSException`.

### 3.3. Rollback Does Not Mean Immediate Re-receipt

When calling `rollback()` after `receive()`:

- Unacked messages may return to dispatch-eligible state.
- `JMSRedelivered` is usually set to `true` on the corresponding redelivery; `JMSXDeliveryCount`, if supplied by the provider, helps count delivery attempts to consumers.
- Broker/client may apply **redelivery delay/backoff**; the consumer will not necessarily receive it again within 1–2 seconds.
- When TTL expires, max retries are reached, or poison message policy triggers, the message may go to **expiry/DLQ** instead of returning to the queue forever.
- When consumers use prefetch, other messages may already be in dispatched state; `rollback()` affects messages received in the session and does not mean the entire queue restores strict original ordering.

Use transactions to control **JMS delivery outcomes**, not `rollback()` as an infinite loop for unprocessable payloads.

## 4. Definitive Example: One Session Moving Messages Between Two Queues

We build a lab running on **ActiveMQ Classic 5.19.x** over OpenWire with Java 17 and Maven 3.9+. If the broker is **Artemis**, keep the same Classic client and enable an **OpenWire acceptor**, and configure two corresponding anycast queues. The goal is to clarify **local transactions**, so use one broker per test run and do not confuse this with transferring messages between two brokers.

### 4.1. Preparation

The broker has endpoint `tcp://127.0.0.1:61616` and an account allowed to send/receive/browse both queues:

```text
lab.tx.in
lab.tx.out
```

Pre-create the queues via management/broker declaration if destination auto-create is disabled. Use **dedicated lab queues starting empty**, with no background workers running. If stale messages exist, counts may differ; compare using the `businessId` property rather than relying strictly on `QueueSize`.

Set environment variables for the test broker (e.g., Bash):

```bash
export BROKER_URL='tcp://127.0.0.1:61616'
export BROKER_USER='labuser'
export BROKER_PASSWORD='lab-only-password'
```

On PowerShell:

```powershell
$env:BROKER_URL = 'tcp://127.0.0.1:61616'
$env:BROKER_USER = 'labuser'
$env:BROKER_PASSWORD = 'lab-only-password'
```

Do not put production credentials in source code or logs. For lab brokers allowing anonymous access, the program has a `createConnection()` branch without user credentials; in production, require authentication and ACLs.

### 4.2. Maven Dependency

Create a standalone lab Maven project with `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                  https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>demo.activemq</groupId>
  <artifactId>jms-local-transaction-lab</artifactId>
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

`activemq-client` in this example uses `javax.jms` and OpenWire. When choosing the native Artemis Jakarta client, swap the dependency, namespace, and connection factory accordingly; **transacted Session semantics remain JMS/Jakarta Messaging in principle**, though transport, redelivery, and broker config must be retested.

### 4.3. Program `LocalTransactionLab.java`

Create `src/main/java/demo/LocalTransactionLab.java`:

```java
package demo;

import org.apache.activemq.ActiveMQConnectionFactory;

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

public final class LocalTransactionLab {
    private static final String IN = "lab.tx.in";
    private static final String OUT = "lab.tx.out";

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            usage();
            return;
        }

        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);
        Connection connection =
                user == null || user.isBlank()
                        ? factory.createConnection()
                        : factory.createConnection(user, password);

        try {
            connection.start();
            switch (args[0]) {
                case "seed" -> {
                    if (args.length != 2) {
                        usage();
                        return;
                    }
                    seed(connection, args[1]);
                }
                case "browse-in" -> browse(connection, IN);
                case "browse-out" -> browse(connection, OUT);
                case "transfer-commit" -> transfer(connection, true);
                case "transfer-rollback" -> transfer(connection, false);
                default -> usage();
            }
        } finally {
            connection.close();
        }
    }

    // T1: send message to input queue, then commit producer transaction.
    private static void seed(Connection connection, String businessId)
            throws JMSException {
        Session session =
                connection.createSession(true, Session.SESSION_TRANSACTED);
        try {
            Queue input = session.createQueue(IN);
            MessageProducer producer = session.createProducer(input);
            try {
                producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                TextMessage message =
                        session.createTextMessage("OrderPaid:" + businessId);
                message.setStringProperty("businessId", businessId);
                message.setStringProperty("type", "OrderPaid");

                producer.send(message);
                session.commit();
                System.out.println("SEED COMMITTED " + businessId);
            } finally {
                producer.close();
            }
        } catch (JMSException | RuntimeException error) {
            try {
                session.rollback();
            } catch (JMSException rollbackError) {
                error.addSuppressed(rollbackError);
            }
            throw error;
        } finally {
            session.close();
        }
    }

    // Browse queue without consuming/acking messages.
    private static void browse(Connection connection, String queueName)
            throws JMSException {
        Session session =
                connection.createSession(false, Session.AUTO_ACKNOWLEDGE);
        try {
            Queue queue = session.createQueue(queueName);
            QueueBrowser browser = session.createBrowser(queue);
            try {
                int count = 0;
                Enumeration<?> items = browser.getEnumeration();
                while (items.hasMoreElements()) {
                    Message message = (Message) items.nextElement();

                    String deliveryCount = message.propertyExists(
                            "JMSXDeliveryCount")
                            ? String.valueOf(message.getIntProperty(
                                    "JMSXDeliveryCount"))
                            : "not-provided";

                    System.out.printf(
                            "%s businessId=%s type=%s redelivered=%s"
                            + " deliveryCount=%s%n",
                            queueName,
                            message.getStringProperty("businessId"),
                            message.getStringProperty("type"),
                            message.getJMSRedelivered(),
                            deliveryCount);
                    count++;
                }
                System.out.println(queueName + " BROWSED=" + count);
            } finally {
                browser.close();
            }
        } finally {
            session.close();
        }
    }

    // T2: consume input + publish output in the SAME Session.
    private static void transfer(Connection connection, boolean commit)
            throws JMSException {
        Session session =
                connection.createSession(true, Session.SESSION_TRANSACTED);
        try {
            Queue input = session.createQueue(IN);
            Queue output = session.createQueue(OUT);

            MessageConsumer consumer = session.createConsumer(input);
            MessageProducer producer = session.createProducer(output);
            try {
                producer.setDeliveryMode(DeliveryMode.PERSISTENT);

                Message received = consumer.receive(5000L);
                if (received == null) {
                    session.rollback();
                    System.out.println("NO_INPUT_MESSAGE");
                    return;
                }

                String businessId =
                        received.getStringProperty("businessId");

                if (businessId == null || businessId.isBlank()) {
                    // Do not commit malformed message.
                    session.rollback();
                    System.out.println("INVALID_MESSAGE_ROLLED_BACK");
                    return;
                }

                TextMessage outgoing = session.createTextMessage(
                        "PrepareShipment:" + businessId);
                outgoing.setStringProperty("businessId", businessId);
                outgoing.setStringProperty("type", "PrepareShipment");

                producer.send(outgoing);
                System.out.println(
                        "STAGED receive+send businessId=" + businessId);

                if (commit) {
                    // Atomically ack input AND publish output
                    // within this local JMS transaction.
                    session.commit();
                    System.out.println("TRANSFER COMMITTED");
                } else {
                    // Abort BOTH input acknowledgment and output send.
                    session.rollback();
                    System.out.println("TRANSFER ROLLED_BACK");
                }
            } finally {
                producer.close();
                consumer.close();
            }
        } catch (JMSException | RuntimeException error) {
            try {
                session.rollback();
            } catch (JMSException rollbackError) {
                error.addSuppressed(rollbackError);
            }
            throw error;
        } finally {
            session.close();
        }
    }

    private static void usage() {
        System.out.println("seed <businessId>");
        System.out.println("browse-in | browse-out");
        System.out.println("transfer-rollback | transfer-commit");
    }
}
```

**Essential Details in the Code:**

- `seed` is **transaction T1**, containing only a send to the input queue. `session.commit()` makes the message effective in the broker.
- `transfer` is **a separate transaction T2**, containing `consumer.receive` from input and `producer.send` to output. Both objects are created from **the same `session`**.
- `transfer-rollback` **produces no committed output**, even though the code called `producer.send`.
- `transfer-commit` makes the output appear simultaneously with the input being acked at the JMS transaction level; business callbacks or other systems can still fail later.
- `QueueBrowser` runs on a **non-transacted Session** and does not acknowledge; in-flight messages may not appear in browse results until completed/rolled back.
- In this program, `rollback()` is called explicitly in the test and error branches. If a network error occurs **during `commit()`**, calling `rollback()` afterward may also fail or fail to prove the previous transaction was aborted. **Do not use the catch result to assert rollback certainty.**
- `createSession(true, Session.SESSION_TRANSACTED)` specifies the transacted boolean; acknowledgment mode is ignored when transacted.
- `businessId` is the business key; do not use `JMSMessageID` as the deduplication key because retrying a business action may create a new message.

### 4.4. Experiment A: Rolling Back Both Receive and Send

Run sequentially in the Maven lab directory:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.LocalTransactionLab' '-Dexec.args=seed O-101'

mvn -q compile exec:java '-Dexec.mainClass=demo.LocalTransactionLab' '-Dexec.args=browse-in'
mvn -q compile exec:java '-Dexec.mainClass=demo.LocalTransactionLab' '-Dexec.args=browse-out'

mvn -q compile exec:java '-Dexec.mainClass=demo.LocalTransactionLab' '-Dexec.args=transfer-rollback'

mvn -q compile exec:java '-Dexec.mainClass=demo.LocalTransactionLab' '-Dexec.args=browse-in'
mvn -q compile exec:java '-Dexec.mainClass=demo.LocalTransactionLab' '-Dexec.args=browse-out'
```

When queues start empty with no other consumers:

| Point in Time | `lab.tx.in` | `lab.tx.out` |
|---|---:|---:|
| After seed commit | 1 | 0 |
| While transfer has received/sent but not committed | 1 in-flight message | 0 committed messages |
| After transfer rollback, once eligible for redelivery | 1 | 0 |

The critical point is not “receiving again immediately after rollback”; the broker/client may apply a redelivery delay. **What must be proved:** No **committed** `PrepareShipment(O-101)` exists in the output queue from the rolled-back transaction.

### 4.5. Experiment B: Committing Both JMS Changes

When `O-101` is ready to be received again:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.LocalTransactionLab' '-Dexec.args=transfer-commit'

mvn -q compile exec:java '-Dexec.mainClass=demo.LocalTransactionLab' '-Dexec.args=browse-in'
mvn -q compile exec:java '-Dexec.mainClass=demo.LocalTransactionLab' '-Dexec.args=browse-out'
```

Expected output:

```text
lab.tx.in  BROWSED=0
lab.tx.out businessId=O-101 type=PrepareShipment ...
lab.tx.out BROWSED=1
```

This is atomicity of **consume+send on the same broker/session**. There is no SQL transaction and no external REST call, so you **must not claim** the system guarantees “creating the shipment in the database exactly once”.

**If commit returns an error/timeout:** do not immediately re-seed or re-transfer using a new businessId. Inspect the queues, broker logs, and business state table, because the broker commit may have succeeded even though the client lost the response.

### 4.6. Experiment C: Multiple Messages in One Transaction

Temporarily adjust the local lab to this logic:

```java
Message first = consumer.receive(3000);
Message second = consumer.receive(3000);
producer.send(session.createTextMessage("downstream-1"));
producer.send(session.createTextMessage("downstream-2"));

session.rollback(); // Or session.commit();
```

If all messages belong to **one Session**, `rollback()` cancels **both sends** and leaves **both receives** unacked. There is no “roll back second while keeping first” in the same transaction. In real code, check `first`/`second` are non-null before processing; this fragment only illustrates the boundary once both are received.

**Batch consequence:** When grouping 100 messages into one transaction, an error on the 100th message can cause the previous 99 messages **to roll back together**, even if 99 handlers already ran external logic. The larger the batch transaction, the costlier rollback/retry becomes, the longer locks/store resources are held, and the harder duplicate side effects are to control.

## 5. Two Sessions on the Same Connection: Cross-Queue Atomicity Is Lost

The snippet below looks similar but is **wrong if the goal is atomic transfer**:

```java
Session inputSession =
    connection.createSession(true, Session.SESSION_TRANSACTED);
Session outputSession =
    connection.createSession(true, Session.SESSION_TRANSACTED);

MessageConsumer consumer =
    inputSession.createConsumer(inputSession.createQueue("lab.tx.in"));
MessageProducer producer =
    outputSession.createProducer(outputSession.createQueue("lab.tx.out"));

// Receive on inputSession.
Message incoming = consumer.receive(5000);

// Send on outputSession.
if (incoming != null) {
    producer.send(outputSession.createTextMessage("next-step"));
    outputSession.commit(); // T2 finishes here.

    // If the process dies right now:
    // inputSession has not committed, so input may redeliver.
    inputSession.commit(); // T1 finishes here (if still running).
}
```

A `Connection` is not a transaction manager. `outputSession.commit()` and `inputSession.commit()` are **two separate commit commands**:

```text
    input Session transaction T1             output Session transaction T2

    receive(OrderPaid)                       send(PrepareShipment)
          |                                         |
          |                                 commit T2 ✓
          |                                   output exists
       CRASH ✗
          |
      T1 uncommitted
      input redelivers    ->   risk of creating output a second time
```

Reversing the order creates the opposite risk: input is acked and then a crash before output send commits causes **loss of the next step**.

**Conclusion:** To keep receiving from queue A and sending to queue B on the same broker atomic, do not split the operation across two local Sessions. If the system must span multiple independent resources, use **distributed transactions, outbox/inbox, or idempotency** instead of trying to reorder two commits.

## 6. The Most Important Boundary: JMS Local Transactions Do NOT Cover Databases

A worker processing `OrderPaid` often also needs JDBC:

```text
Receive OrderPaid from JMS
    |
    v
UPDATE orders SET status='PAID'   (JDBC transaction)
    |
    v
INSERT shipments(...)             (JDBC transaction)
    |
    v
JMS commit / ack
```

Even when JMS uses `SESSION_TRANSACTED`, **`JMS Session` and `JDBC Connection` are two separate resource managers**. `session.commit()` does not commit `jdbcConnection`; `jdbcConnection.commit()` does not ack the JMS message.

### 6.1. Both Commit Orders Have a Failure Window

**DB commits first, JMS commits second:**

```text
JMS receive
DB INSERT shipment
DB commit ✓
-- crash --
JMS transaction uncommitted
-> Message redelivers
-> Without dedup: INSERT shipment a second time
```

**JMS commits first, DB commits second:**

```text
JMS receive
JMS commit ✓       (message acked)
-- crash --
DB INSERT/commit fails
-> Message no longer available for redelivery
-> Lost business update
```

You cannot eliminate both failure windows by swapping the order or adding `try/catch`. Local JMS transaction atomicity applies **only to JMS operations on that Session**, not JDBC.

### 6.2. Inbox + Idempotency Pattern (Often More Practical Than XA)

A familiar solution is an **inbox** persisting the business key of processed messages inside the **same JDBC transaction** as the business result.

Suppose a message has `businessId=O-101`, and the database has tables:

```sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(100) NOT NULL,
    business_id   VARCHAR(100) NOT NULL,
    processed_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, business_id)
);

CREATE TABLE shipments (
    order_id     VARCHAR(100) PRIMARY KEY,
    status       VARCHAR(30) NOT NULL
);
```

Processing flow:

```mermaid
flowchart TD
    A["JMS receive OrderPaid"] --> B["BEGIN JDBC transaction"]
    B --> C{"Inbox has businessId for consumer?"}
    C -->|Yes| D["Do not repeat side effects"]
    C -->|No| E["INSERT inbox + UPSERT shipment"]
    E --> F["COMMIT JDBC"]
    D --> G["JMS commit / ack"]
    F --> G
    G --> H["Done"]
    F --> I["If crash before JMS commit"]
    I --> J["JMS redelivery"]
    J --> C
```

Illustrative pseudocode (not a complete JDBC DAO):

```java
Message incoming = consumer.receive(5000);
if (incoming != null) {
    String id = incoming.getStringProperty("businessId");

    // Start JDBC transaction (setAutoCommit(false)).
    // INSERT processed_messages(consumer_name, business_id)
    // if not present, in the same transaction:
    // UPSERT shipments(order_id=id, status='READY')
    // If businessId already processed, DO NOT repeat side effects.
    jdbcConnection.commit();

    // Only finalize JMS once DB is durable.
    session.commit();
}
```

In production code:

- **Unique constraints** prevent races when multiple workers process duplicates.
- The inbox insert and business mutations must belong to **the same JDBC transaction**.
- If SQL fails, roll back JDBC **and** roll back JMS; do not ack.
- If JDBC commit succeeds but JMS commit times out, redelivery hits the inbox key, skips side effects, and commits JMS.
- Business keys must be **business-stable**, not relying solely on `JMSMessageID`, because a producer resending a logical command may assign a new JMS ID.
- This flow does not turn transport into “exactly once delivery”, but achieves **effectively once side effects** when idempotency is properly enforced.

**Outbox** solves the symmetric problem: write the DB change and a “need to publish message” record in the same JDBC transaction, then have a publisher relay send that record to the broker with retries and dedup. This is an alternative to trying to commit JDBC + JMS via two local transactions.

### 6.3. When Is XA/JTA Needed?

If the requirement truly calls for a distributed transaction between a JMS broker and a database, consider **XA** with a transaction manager (JTA/XA, two-phase commit). In that case:

- Resource managers (broker and DB) must support XA and be enlisted into **the same global transaction**.
- The transaction manager coordinates prepare/commit/rollback and must have a reliable recovery log.
- Do not just call `createSession(true, ...)` then `jdbc.commit()`: those remain **two local transactions**.
- XA adds latency, requires operating recovery/in-doubt transactions, and introduces more complex failure modes.
- XA support/integration differs by provider/client, framework, and topology, requiring intentional crash/recovery testing.

In many microservice systems, **idempotency + inbox/outbox** is simpler and easier to operate than XA; the final choice depends on actual atomicity constraints.

## 7. Producer Transaction: Send Does Not Mean the Message Is Finalized

A common misconception: “`producer.send(message)` returned, so downstream can already see the message.” With a transacted Session, `send()` belongs to an incomplete transaction. Only `commit()` finalizes the entire batch of sends.

```java
Session session =
    connection.createSession(true, Session.SESSION_TRANSACTED);
MessageProducer producer =
    session.createProducer(session.createQueue("lab.tx.out"));

producer.setDeliveryMode(DeliveryMode.PERSISTENT);
producer.send(session.createTextMessage("first"));
producer.send(session.createTextMessage("second"));

// At this point, the transaction is uncommitted.
// Consumers on other sessions must not see these sends as finalized.
session.commit();
```

If `commit()` in this example is replaced with `rollback()`, **both uncommitted sends are discarded**.

When sending very large batches, a single transaction can accumulate many messages and stress memory, journal/store, commit latency, network timeouts, or resource flow control. Do not wrap millions of messages in one transaction just to reduce commit calls.

**Persistence:** With `DeliveryMode.PERSISTENT`, the broker requires a persistent store for crash recovery. However, `PERSISTENT` **cannot rescue** a message whose transaction rolled back or was never committed. Even restarting the broker with intact volumes will not turn uncommitted sends into committed transactions.

## 8. Consumer Transaction: Where Does Acknowledgment Happen?

In a transacted session, a received message is not considered **fully acknowledged** simply because `receive()` returned.

```text
receive(M) ──> process(M) ──> session.commit()
   │                                 │
   │                                 └── ACK/dequeue finalized
   │
   └── inside JMS transaction; broker may track
       as delivering/in-flight for the Session
```

Quick comparison:

| Session Mode | Message Acknowledgment |
|---|---|
| `AUTO_ACKNOWLEDGE` (non-transacted) | For synchronous `receive`, acked when the receive call completes successfully |
| `CLIENT_ACKNOWLEDGE` (non-transacted) | Calls `message.acknowledge()`; ack scope typically covers consumed messages in the session |
| **`SESSION_TRANSACTED`** | **`session.commit()`** acknowledges all messages received in the current transaction |
| **`SESSION_TRANSACTED + rollback`** | Not acked; asks broker to redeliver per policy |

`Session.recover()` is for non-transacted sessions to request recovery of unacked deliveries; **do not use it instead of `rollback()` in a transacted Session**. When using `JMSContext`, `context.rollback()` is the required operation.

**Why do operators see an “empty queue” when receive has not committed?** Management metrics may count dispatched messages under `delivering/in-flight` rather than pending; `QueueBrowser` is not obligated to display all in-flight messages. Inspect pending, delivering, dequeue/ack, and broker transaction state together. Do not infer a message has been durably deleted from a single `QueueSize` number.

## 9. Crash Timing, Connection Errors, and In-Doubt Transactions

### 9.1. Failure Injection Table

| Failure Point | What Normally Happens in JMS | What the Application Should Do |
|---|---|---|
| Before `receive` | Input remains in queue | Retry connection, do not blindly emit output |
| After `receive`, before `send` | Session uncommitted; input eligible for redelivery | Ensure repeated processing is safe |
| After `send`, before `commit` | Input unacked; output uncommitted | When transaction rolls back/recovers, reprocess |
| After `commit` confirmed by broker | Input ack and output send finalized | Do not blindly repeat business logic |
| **During `commit`/response in transit** | **Outcome may be unknown** | Inspect state by businessId, recover safely |
| After JDBC commit, before JMS commit | DB mutated, input may redeliver | Inbox/unique constraint prevents duplicate side effects |
| After JMS commit, before JDBC commit | JMS acked, DB may lose update | **Do not use this ordering** when DB side effects are critical |
| During redelivery delay | Message may not be ready yet | Wait per policy, inspect scheduled/delivering |
| After multiple rollbacks | Message may move to DLQ | Monitor DLQ, max attempts, and replay plan |

**Do not write:**

```java
try {
    session.commit();
} catch (JMSException ignored) {
    // Wrong: "commit failed so the broker definitely didn't process it"
    // -> immediately resends a new business command without idempotency.
}
```

Instead: log the error, mark **commit status unknown**, close/refresh the broken connection, query message/business outcome from authoritative sources, and only retry using **the same business key** with idempotency.

### 9.2. Crash Before Commit vs. Error During Commit

When the broker knows for sure a transaction did not commit and the connection/session disappears, the broker can roll back and redeliver. However, when the network drops right while the broker is processing commit, the two sides may **not share knowledge of the outcome**. Claiming “disconnect automatically rolls back everything” is inaccurate at all failure points.

When using failover transport or HA replication, recovery mechanics, duplicate detection, and transaction replay may differ between **ActiveMQ Classic** and **Artemis**. Test with your exact client/broker version rather than relying solely on identical Java APIs.

### 9.3. Rollback and Poison Messages

Suppose a message contains a schema-invalid payload. The consumer always hits an exception and calls `rollback()`. Without limits, the message loops back and blocks other backlog.

Design:

- Classify **transient** errors (DB timeout, network) vs. **permanent** errors (malformed payload).
- Retry backoff, `maximumRedeliveries`/max delivery attempts, and **DLQ** per provider.
- Metrics for delivery attempts, message age, broker DLQ, and rollback counts.
- Capability to **quarantine/replay** repaired messages by `businessId`; do not blindly republish to a topic where all consumers receive duplicates.
- TTL/expiry: a message may expire before the next retry attempt.

**Classic vs. Artemis:** Classic typically uses client-side redelivery policy on `ActiveMQConnectionFactory` and poison ACKs for the broker to move messages to DLQ; Artemis uses broker-side `address-settings` such as `redelivery-delay`, `max-delivery-attempts`, and `dead-letter-address`. The two systems can produce different retry timing and DLQ behavior even when both call `Session.rollback()`.

## 10. Risks of Long Transactions, Prefetch, and Concurrency

### 10.1. Overly Long Transactions

A worker receiving 500 messages, calling an external API for each, and calling `commit()` only at the end causes:

- Delivered messages remain unacked for a long period.
- A late crash rolls back **all 500 receives**, even though 499 external actions may already have executed.
- Backpressure/memory, transaction limits, disk journal, timeouts, and DLQs can cause cascading issues.
- Operators see high `delivering` and low `pending` and mistakenly think the queue is done processing.
- Other messages may be delayed due to prefetch or dispatch strategies.

Choose transaction size by **the business unit requiring atomicity**, not just to optimize throughput. One message per transaction is usually simplest for handlers with side effects; small batches only when the business tolerates rolling back the entire batch and has strong idempotency.

### 10.2. Session Is Not a Shared Concurrency Tool

Do not share a single `Session`/`JMSContext` across multiple worker threads concurrently calling `receive`, `send`, and `commit`:

```text
Worker A: receive(A), processing
Worker B: receive(B), processing
Worker A: session.commit()  ── may unintentionally commit B
```

Even before considering JMS session thread-safety, **commit scope encompasses all operations in the session**, so this sharing pattern is logically wrong. Create **one Connection/Session per worker or one explicitly managed Session per worker**; listener container frameworks can coordinate session pooling and per-message transactions.

### 10.3. Prefetch Is Not ACK

An ActiveMQ client can **prefetch** messages to increase throughput. A message dispatched by the broker into the client buffer before the application receives/commits it is still not equivalent to “processed”. When the consumer crashes, unacked messages can be redelivered.

Measure separately:

- `enqueue`: broker accepted the message.
- `dispatch/in-flight`: message sent to consumer.
- `dequeue/ack`: processing acknowledged.
- `rollback/redelivery`: redelivered.
- `DLQ/expiry`: left normal processing flow.

Transaction commit can update these metrics asynchronously relative to management UI refresh timing; observing logical outcomes and business keys matters more than an instantaneous counter.

## 11. Simplifying with JMSContext Using Artemis Jakarta

If the application already uses the **Artemis Jakarta JMS client** (`jakarta.jms`), the same atomic transfer example can be written more concisely. This is a **separate pattern**; do not mix namespaces with `javax.jms` from Classic's `activemq-client`.

Corresponding Maven dependency:

```xml
<dependency>
  <groupId>org.apache.activemq</groupId>
  <artifactId>artemis-jakarta-client</artifactId>
  <version>2.57.0</version>
</dependency>
```

Java sample (assuming `url`, `user`, `password` are supplied from secure configuration):

```java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSConsumer;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

// Same context = same JMS local transaction.
try (ActiveMQConnectionFactory factory =
         new ActiveMQConnectionFactory(url, user, password);
     JMSContext context =
         factory.createContext(JMSContext.SESSION_TRANSACTED)) {

    Queue input = context.createQueue("lab.tx.in");
    Queue output = context.createQueue("lab.tx.out");

    try (JMSConsumer consumer = context.createConsumer(input)) {
        Message message = consumer.receive(5000L);
        if (message == null) {
            context.rollback();
        } else {
            String businessId =
                    message.getStringProperty("businessId");

            if (businessId == null || businessId.isBlank()) {
                context.rollback();
                throw new IllegalArgumentException("Missing businessId");
            }

            context.createProducer()
                   .setDeliveryMode(DeliveryMode.PERSISTENT)
                   .send(output, "PrepareShipment:" + businessId);

            context.commit(); // JMS receive + send in the same transaction
        }
    }
}
```

If the application needs to handle exceptions between receive and commit, wrap the logic in `try/catch` and call `context.rollback()` while the connection is still usable; do not let execution fall through and `commit()` after a business error. `JMSRuntimeException` is an unchecked exception in the simplified API; do not ignore it just because the compiler does not enforce `throws JMSException`.

**Note:** `JMSContext` does not magically span SQL transactions; do not split producer and consumer into two contexts if you want to preserve JMS atomicity. Do not use the same context from multiple threads.

## 12. Testing Atomicity with Evidence

### 12.1. Lab Criteria

Use isolated queues, PERSISTENT messages, the same broker instance, and no other consumers:

| Test Case | Input After Test | Output After Test | Criterion |
|---|---|---|---|
| Seed commit | `OrderPaid(O-101)` present | Empty | Producer transaction finalized |
| Receive then rollback, even after `send` output | Input remains / eligible for redelivery | **No committed output** | Atomic rollback |
| Receive then commit same Session | No such input left | `PrepareShipment(O-101)` present | Atomic commit |
| Send two messages only, then rollback | N/A | Neither new output present | Discards all uncommitted sends |
| Consume two messages then rollback | Both inputs unacked | No transaction output | Rolls back all receives |
| Commit succeeds, restart broker with intact store | Input remains acked | Persistent output remains if unconsumed/unexpired | Transaction state recovery |
| Crash before commit | Input recovered/redelivered per policy | No finalized output | Uncommitted transaction recovery |
| Connection lost right at commit | **Do not conclude from exception alone** | **Do not conclude from exception alone** | State reconciliation/idempotency |

**Do not use a test “restart and queue is empty = commit succeeded”** without checking whether messages expired, another consumer acked them, the queue was deleted, or the data volume changed.

### 12.2. Testing Failures Right at the Commit Boundary

In a staging environment with a dedicated broker, you can simulate:

1. Run a consumer receiving `OrderPaid(O-201)` and creating output in the same Session.
2. Sever the network *near commit* or stop the broker in controlled steps at distinct points.
3. After recovery, record the state of `lab.tx.in` and `lab.tx.out` by `businessId`.
4. Verify only one of the two valid JMS states holds for the decided transaction: **input unacked, output uncommitted** or **input acked, output committed**.
5. If the client has an unknown outcome, rerun the idempotent handler and verify DB side effects are not duplicated.
6. Repeat with the actual persistent store/HA/failover setup of the broker version you deploy.

**Do not simulate by deleting journals/data volumes**, as that destroys storage outside the guarantees of local transactions. Do not perform failure injection in production or on real business queues.

### 12.3. Observing Accurate State

A log set should correlate:

```text
businessId=O-201
consumerGroup=shipping
inputDestination=lab.tx.in
outputDestination=lab.tx.out
jmsMessageId=<JMS ID>
attempt=<JMSXDeliveryCount if provider supports>
transactionStage=RECEIVED|OUTPUT_STAGED|COMMIT_RETURNED|ROLLBACK_RETURNED|IN_DOUBT
sqlOutcome=NOT_STARTED|COMMITTED|ROLLED_BACK|UNKNOWN
```

Do not log full payloads containing sensitive data unnecessarily; never log passwords/tokens. Log `COMMIT_RETURNED` only when `commit()` actually returns successfully; if `commit()` throws an exception, log `IN_DOUBT` when the broker decision is unknown, rather than logging “ROLLED_BACK” by default.

### 12.4. Code Review Checklist

- [ ] `consumer` and `producer` requiring atomicity are created from **the same transacted Session/JMSContext**.
- [ ] `commit()` is called only after all steps within the local JMS transaction are ready.
- [ ] All valid failure branches have `rollback()` logic; rollback errors are not swallowed.
- [ ] Code distinguishes **definitely uncommitted** from **commit outcome unknown due to connection loss**.
- [ ] `message.acknowledge()` is not used instead of `commit()` in a transacted session.
- [ ] `Session.recover()` is not used instead of `rollback()` in a transacted session.
- [ ] Transactions are not held open across multiple external network calls without clear reason/bounds.
- [ ] JDBC transactions are kept separate; unique constraints/inbox/outbox or XA/JTA exist per design.
- [ ] Retries have an idempotency key; rollbacks do not loop infinitely on poison messages.
- [ ] Commit, rollback, crash, redelivery, and restart have been tested with the deployed broker/store.

## 13. Scenario Questions and Answers

### Question 1 — Two Producers in the Same Session

One Session received one message and used two `MessageProducer`s created from that same Session to send to two target queues. If `rollback()` is called, how many output messages are committed?

**Answer:** None from that transaction. Multiple producers do not create additional transactions; the receive and both sends belong to the same local JMS transaction.

### Question 2 — Same Connection, Two Sessions

A consumer belongs to `sessionA`, a producer belongs to `sessionB`, on the same Connection. `sessionB.commit()` succeeds and then the process crashes before `sessionA.commit()`. What can happen?

**Answer:** Output is committed, while input is unacked and may redeliver. This is **not** an atomic transfer, even on the same Connection.

### Question 3 — Does Rollback Undo DB Side Effects?

A worker receives `OrderPaid`, writes an invoice to the DB, and then calls `session.rollback()`. Does the invoice in the DB automatically disappear?

**Answer:** No. JMS rollback does not control JDBC transactions. If the DB committed, the invoice remains; redelivery must use idempotency/inbox so no second invoice is created.

### Question 4 — `commit()` Returns an Error

The broker records the commit successfully, but the TCP response is lost. The client catches `JMSException`. Can it assert the input is unacked?

**Answer:** No. From the client's perspective, the outcome may be unknown. Inspect broker/business state and use idempotency to retry safely; do not automatically generate a new business command.

### Question 5 — Acking a Single Message in a Session?

A Session receives A and B and calls `session.commit()`. Can B be acked while A stays pending as if unreceived?

**Answer:** No. Commit closes the transaction encompassing all messages received in the Session. For separate ack boundaries, structure separate transactions receiving/processing/committing one message at a time.

### Question 6 — Receiving Again After Rollback

A worker rolls back and immediately calls `receive(1000)`, getting `null`. Is it certain the broker deleted the message?

**Answer:** No. Redelivery delay, prefetch, queue state, TTL, DLQ, or another consumer can prevent the message from arriving within 1 second. Check broker metrics by businessId.

### Question 7 — Does XA Appear Automatically When Calling `createSession(true, ...)`?

**Answer:** No. That is a local JMS transaction. XA/JTA requires XA-capable resources, a transaction manager, and enlistment; toggling one boolean does not give distributed transactions.

### Question 8 — Why Not Put All Work into One Big Transaction?

**Answer:** All session receives/sends commit/roll back together, holding many in-flight messages and broker resources, increasing recovery duration, and risking full-batch rollbacks and external duplicate side effects. Prefer small transactions sized to the business unit of work and use idempotency.

## 14. Key Summary

**A transacted Session is JMS's local transaction boundary**, not a transaction across all system resources:

1. `Session.commit()` finalizes **all receive acknowledgments and sends** since the previous boundary on the same Session.
2. `Session.rollback()` discards uncommitted sends and leaves unacked receives eligible for redelivery per policy.
3. **Sharing a Connection is not enough**: two Sessions are two independent local transactions. **JMS + SQL are not automatically atomic.**
4. Crashing before commit differs from failing during commit; in the latter case **the outcome may be unknown** to the client.
5. For safe business side effects: keep JMS transactions short, use idempotency keys, inbox/outbox or XA/JTA when genuinely required, and monitor metrics for redelivery, DLQ, in-flight, and commit status.

## 15. References

- [Jakarta Messaging 3.1 — Session API](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/session) — transacted session, commit, rollback, recover.
- [Jakarta Messaging 3.1 — JMSContext API](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/jmscontext) — simplified local transaction.
- [Jakarta Messaging Specification 3.1](https://jakarta.ee/specifications/messaging/3.1/jakarta-messaging-spec-3.1.html) — rules for local transactions, acknowledgment, recovery.
- [Apache ActiveMQ Classic — Redelivery Policy](https://activemq.apache.org/components/classic/documentation/message-redelivery-and-dlq-handling) — rollback, retry, and dead-letter.
- [Apache ActiveMQ Artemis — Transactions](https://artemis.apache.org/components/artemis/documentation/latest/transaction.html) — transactions and XA.
- [Apache ActiveMQ Artemis — Undelivered Messages](https://artemis.apache.org/components/artemis/documentation/latest/undelivered-messages.html) — redelivery delay, max attempts, dead letter.
