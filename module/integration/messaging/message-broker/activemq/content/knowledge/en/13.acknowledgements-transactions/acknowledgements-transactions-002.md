# CLIENT_ACKNOWLEDGE and Session-Wide Acknowledgment Scope

> **Chapter:** Acknowledgments and Transactions  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — ActiveMQ Classic and Artemis, queues/topics, routing, Java producers/consumers, acknowledgment, transactions, redelivery, DLQ, security, and reliable broker operations.  
> **Focus:** **JMS `Session.CLIENT_ACKNOWLEDGE` semantics**, especially when a single `Session` has multiple `MessageConsumer`s. Examples use **Apache ActiveMQ Artemis 2.40.0**, **Jakarta Messaging 3.1**, and Java 17; the acknowledgment scope rule belongs to JMS and also applies to compatible ActiveMQ Classic JMS clients.

## 1. The Real-World Problem: Why ACKing Message B Can Also Acknowledge Message A

Suppose a Java service uses **one JMS Session** and creates two consumers:

- `consumerA` receives payment check requests from queue `lab.ack.payment`.
- `consumerB` receives shipment creation requests from queue `lab.ack.shipping`.

The application receives message **A** but has not finished processing it yet, then receives message **B** and calls `messageB.acknowledge()`, thinking only B is acknowledged. In **`CLIENT_ACKNOWLEDGE`** mode, that assumption is wrong.

**JMS Rule:** When a client calls `Message.acknowledge()` on a message consumed using a Session in `CLIENT_ACKNOWLEDGE` mode, JMS acknowledges **all consumed messages within the same Session** that have not yet been acknowledged; the operation is not limited to the message on which the method was called, not limited to the consumer that received that message, and not limited to a specific queue.

~~~text
                             JMS Connection
                                    |
                             Session S  (CLIENT_ACKNOWLEDGE)
                              /                    \
                  Consumer A                        Consumer B
             queue lab.ack.payment              queue lab.ack.shipping
                     |                                |
               receive(A1)                      receive(B1)
               A1 not processed yet             processes B1
                     |                                |
                     +---------- B1.acknowledge() ----+
                                    |
                          Session S acknowledges A1 and B1
~~~

The danger: if **A1 has not finished its business work**, after B1 ACKs successfully, the broker can remove A1 from pending state. If the process dies at this point, A1 **will not be redelivered just because A1's processing did not finish**. This is a lost-work bug caused by **wrong ACK scope**, not a queue routing bug.

### Lesson Objectives

You will be able to explain and verify accurately:

1. Acknowledgment scope is per **Session**, not per `MessageConsumer`, queue, or connection.
2. An ACK acknowledges messages **delivered to the application and consumed in the Session**, as distinct from messages merely sitting in broker/client prefetch.
3. Behavior of `Session.recover()` for unacked messages and the differences among recover, close, and transaction rollback.
4. How to separate Sessions or use `SESSION_TRANSACTED` to establish safe business boundaries.
5. Failure points that can lead to duplicate processing, lost messages, or misleading observability metrics.

## 2. ACK Scope: Session Is the Critical Boundary

### 2.1. One Session Can Contain Multiple Consumers

The following diagram shows four messages delivered into two independent Sessions within **the same Connection**:

~~~mermaid
flowchart TB
    CONN["JMS Connection C"]
    CONN --> S1["Session S1: CLIENT_ACKNOWLEDGE"]
    CONN --> S2["Session S2: CLIENT_ACKNOWLEDGE"]
    S1 --> CA["Consumer A"]
    S1 --> CB["Consumer B"]
    S2 --> CC["Consumer C"]
    CA --> A1["A1 consumed, unacked"]
    CB --> B1["B1 consumed, unacked"]
    CC --> C1["C1 consumed, unacked"]
    B1 --> ACK["B1.acknowledge()"]
    ACK --> X["ACK A1 and B1 (Session S1)"]
    ACK -. "not ACKed" .-> C1
~~~

| Operation | Which Messages Fall Under the Acknowledgment Scope? |
|---|---|
| `A1.acknowledge()` in `S1` | Consumed, unacknowledged messages in **S1**, including those from S1's consumer B |
| `B1.acknowledge()` in `S1` | Same **S1** scope, not B1 alone |
| `C1.acknowledge()` in `S2` | Consumed messages in **S2**, does not affect S1 |
| Two Sessions sharing a Connection | Does **not** merge the ACK scopes of the two Sessions |
| Two consumers on different queues sharing a Session | Does **not** create independent ACK scopes |
| Producer sending to the same queue as consumer | Does not change the consumer Session's ACK scope |

**Connection is not the acknowledgment boundary for `CLIENT_ACKNOWLEDGE`.** A Connection can create multiple Sessions; each Session maintains its own consumption state, acknowledgment state, and execution flow.

### 2.2. A Timeline Example

Suppose S1 has two consumers and receives in sequence:

~~~text
t0: Consumer A (S1) receive A1     -> unacked = {A1}
t1: Consumer B (S1) receive B1     -> unacked = {A1, B1}
t2: Consumer A (S1) receive A2     -> unacked = {A1, B1, A2}
t3: A1.acknowledge()              -> ACK {A1, B1, A2}
t4: Consumer B (S1) receive B2     -> unacked = {B2}
t5: B2.acknowledge()              -> ACK {B2}
~~~

At t3, you call `acknowledge()` on **A1**, the earliest received message. Nevertheless, the determining condition is **which messages the Session has consumed at the time of acknowledgment**, not “only messages ordered prior to A1”.

In a Session using `MessageListener` callbacks, callbacks are **serialized per Session** by the provider; a Session can still contain multiple different consumers. Do not assume that having two listeners on two consumers in the same Session gives independent ACKs.

### 2.3. “Consumed” Differs from “Prefetched”

A broker such as ActiveMQ can pre-deliver multiple messages to a client-side buffer (prefetch/consumer window). **Do not assume that because the broker reports delivering/in-flight, all of them are already within the application-level `Message.acknowledge()` scope.**

JMS semantics distinguish:

- **Queued on the broker:** not yet received by the application.
- **Prefetched/sitting in the provider's buffer:** may be in-flight from the broker's perspective, but the application has not necessarily received them via `receive()` or `onMessage()`.
- **Delivered/consumed by the Session at the JMS level:** included in the client acknowledgment scope per the JMS contract.

How a provider manages prefetch queues, ACK batching, and delivering counters is an **implementation detail**. Therefore, when testing ACK scope, use **message ID + content actually returned by `receive()`** and verify real redelivery rather than inferring from a single console metric.

## 3. Comparing `CLIENT_ACKNOWLEDGE` Scope with Adjacent Modes

| Mode | Acknowledgment Behavior | Scope to Understand |
|---|---|---|
| `Session.AUTO_ACKNOWLEDGE` | Provider auto-ACKs a message when receive/callback satisfies JMS success semantics | No manual ACK call from the application |
| `Session.CLIENT_ACKNOWLEDGE` | Application calls `Message.acknowledge()` | **All consumed unacked messages of the same Session** |
| `Session.DUPS_OK_ACKNOWLEDGE` | Provider is allowed to delay ACKs, trading duplicate redelivery risk for performance | Application does not control per-message ACK |
| `Session.SESSION_TRANSACTED` | `Session.commit()` finalizes receives/ACKs and sends in the JMS transaction; `rollback()` aborts current transaction | **Session's transaction**, not per-Message independent ACK |

With a transacted Session, the acknowledge mode argument passed to `createSession(true, ...)` does not govern ACKs; **commit/rollback** is the boundary. Do not write transacted code believing `message.acknowledge()` creates a separate commit.

### Why Did JMS Design It This Way?

A Session provides a sequential consumption context and can receive multiple messages; the `CLIENT_ACKNOWLEDGE` API lets an application **acknowledge a group of consumed messages**, reducing the number of ACK operations. However, Session-wide batching becomes a bug when a single Session handles **independent units of business work** that are not processed/committed together.

This is not a quirk specific to ActiveMQ Classic or Artemis: it is **standard JMS** semantics.

## 4. Hands-On: Proving ACKing One Message Affects Two Queues

The goal of this lab is to compare **same Session** versus **two independent Sessions**, without re-explaining broker basics. Use ActiveMQ Artemis 2.40.0 with native JMS endpoint `tcp://127.0.0.1:61616` and an account with `send`/`consume` permissions on both queues.

### 4.1. Destination Configuration on the Artemis Broker

In `broker.xml`, if the queues do not exist yet, insert two addresses under the **existing `<addresses>` element**:

~~~xml
<address name="lab.ack.payment">
    <anycast>
        <queue name="lab.ack.payment"/>
    </anycast>
</address>

<address name="lab.ack.shipping">
    <anycast>
        <queue name="lab.ack.shipping"/>
    </anycast>
</address>
~~~

Two independent queues, each with **ANYCAST** routing. These XML snippets are **configuration fragments**, not a complete `broker.xml` file. If they already exist, do not recreate them; if the broker allows auto-create, you can run the lab without editing `broker.xml`. Run tests in an isolated environment without production consumers competing for messages on these queues.

### 4.2. Maven and Namespace

Project layout:

~~~text
client-ack-scope-lab/
├── pom.xml
└── src/main/java/lab/ClientAckScopeLab.java
~~~

`pom.xml` with Java 17 and Artemis client compatible with **`jakarta.jms`**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab</groupId>
    <artifactId>client-ack-scope-lab</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>artemis-jakarta-client</artifactId>
            <version>2.40.0</version>
        </dependency>
        <dependency>
            <groupId>jakarta.jms</groupId>
            <artifactId>jakarta.jms-api</artifactId>
            <version>3.1.0</version>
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
                <version>3.5.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Note: with ActiveMQ Classic 5.x, `org.apache.activemq:activemq-client` and `javax.jms` are typically used. Do **not** use `javax.jms` imports with the Artemis Jakarta client in this example. Regardless of the provider used, Session-scoped ACK remains the JMS rule.

### 4.3. Java Lab Covering Three Scenarios

Create `src/main/java/lab/ClientAckScopeLab.java`. The program supports four modes:

- `seed`: sends one persistent message to each queue using a transacted producer.
- `shared`: creates two consumers in the **same Session**, receives A and B, and ACKs only message B.
- `isolated`: creates two consumers in **two Sessions** within the same Connection; ACKs A, closes Session B while unacked, then opens a new Session to re-receive B.
- `probe`: checks whether the queues contain messages; if a message is seen, it **does not ACK** and closes the session to avoid removing test data.

~~~java
package lab;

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

public final class ClientAckScopeLab {

    private static final String PAYMENT = "lab.ack.payment";
    private static final String SHIPPING = "lab.ack.shipping";

    private ClientAckScopeLab() {}

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Choose one mode: seed | shared | isolated | probe");
        }

        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = requiredEnv("BROKER_USER");
        String password = requiredEnv("BROKER_PASSWORD");

        ActiveMQConnectionFactory factory = new ActiveMQConnectionFactory(url);
        Connection connection = factory.createConnection(user, password);
        try {
            switch (args[0]) {
                case "seed" -> seed(connection);
                case "shared" -> sharedSession(connection);
                case "isolated" -> isolatedSessions(connection);
                case "probe" -> probe(connection);
                default -> throw new IllegalArgumentException(
                        "Invalid mode: " + args[0]);
            }
        } finally {
            connection.close();
        }
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing " + key);
        }
        return value;
    }

    private static void seed(Connection connection) throws JMSException {
        // Producer Session is an independent transaction, not one
        // of the consumer CLIENT_ACKNOWLEDGE Sessions.
        Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
        try {
            Queue payment = session.createQueue(PAYMENT);
            Queue shipping = session.createQueue(SHIPPING);
            MessageProducer producer = session.createProducer(null);
            try {
                producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                String runId = UUID.randomUUID().toString().substring(0, 8);

                producer.send(payment,
                        session.createTextMessage("PAYMENT-" + runId));
                producer.send(shipping,
                        session.createTextMessage("SHIPPING-" + runId));

                session.commit();
                System.out.println("SEEDED: A and B in two queues");
            } finally {
                producer.close();
            }
        } finally {
            session.close();
        }
    }

    private static void sharedSession(Connection connection)
            throws JMSException {
        // BOTH consumers share ONE Session.
        Session session = connection.createSession(
                false, Session.CLIENT_ACKNOWLEDGE);
        try {
            MessageConsumer a =
                    session.createConsumer(session.createQueue(PAYMENT));
            MessageConsumer b =
                    session.createConsumer(session.createQueue(SHIPPING));

            connection.start();

            Message messageA = require(a.receive(5000), "PAYMENT");
            Message messageB = require(b.receive(5000), "SHIPPING");

            show("A received, not yet acked", messageA);
            show("B received, not yet acked", messageB);

            // IMPORTANT:
            // B.acknowledge() acknowledges both A and B because they share the Session.
            messageB.acknowledge();

            System.out.println(
                    "ACK_B_CALLED: all consumed messages "
                    + "in the shared Session are ACKed.");
        } finally {
            session.close();
        }
    }

    private static void isolatedSessions(Connection connection)
            throws JMSException {
        // Two Sessions in the SAME Connection; each Session ACKs independently.
        Session sessionA = connection.createSession(
                false, Session.CLIENT_ACKNOWLEDGE);
        Session sessionB = connection.createSession(
                false, Session.CLIENT_ACKNOWLEDGE);
        try {
            MessageConsumer a =
                    sessionA.createConsumer(sessionA.createQueue(PAYMENT));
            MessageConsumer b =
                    sessionB.createConsumer(sessionB.createQueue(SHIPPING));

            connection.start();

            Message messageA = require(a.receive(5000), "PAYMENT");
            Message messageB = require(b.receive(5000), "SHIPPING");
            show("Session A got", messageA);
            show("Session B got", messageB);

            messageA.acknowledge(); // Only Session A is acknowledged.
            System.out.println("ACK_A: Session B is still unacked");

            // Close Session B while B is unacknowledged.
            // B becomes eligible for redelivery per broker/client policy.
            sessionB.close();
            sessionB = null;

            Session retrySession = connection.createSession(
                    false, Session.CLIENT_ACKNOWLEDGE);
            try {
                MessageConsumer retry = retrySession.createConsumer(
                        retrySession.createQueue(SHIPPING));
                Message redelivered = require(retry.receive(10000),
                        "SHIPPING redelivery");
                show("New session received B again", redelivered);
                redelivered.acknowledge();
                System.out.println("ACK_B_ON_NEW_SESSION");
            } finally {
                retrySession.close();
            }
        } finally {
            if (sessionB != null) {
                sessionB.close();
            }
            sessionA.close();
        }
    }

    private static void probe(Connection connection) throws JMSException {
        // Do not ACK: observe only; if a queue still holds a message,
        // it becomes eligible for redelivery after the Session closes.
        Session session = connection.createSession(
                false, Session.CLIENT_ACKNOWLEDGE);
        try {
            MessageConsumer a = session.createConsumer(
                    session.createQueue(PAYMENT));
            MessageConsumer b = session.createConsumer(
                    session.createQueue(SHIPPING));

            connection.start();
            Message messageA = a.receive(1500);
            Message messageB = b.receive(1500);

            System.out.println("PROBE_PAYMENT="
                    + (messageA == null ? "EMPTY" : "HAS_MESSAGE"));
            System.out.println("PROBE_SHIPPING="
                    + (messageB == null ? "EMPTY" : "HAS_MESSAGE"));
        } finally {
            session.close();
        }
    }

    private static Message require(Message message, String label) {
        if (message == null) {
            throw new IllegalStateException(
                    "Did not see " + label
                    + " within timeout; check queues and seed data");
        }
        return message;
    }

    private static void show(String label, Message message)
            throws JMSException {
        String body = message instanceof TextMessage text
                ? text.getText() : "<not TextMessage>";
        String count = message.propertyExists("JMSXDeliveryCount")
                ? String.valueOf(message.getIntProperty("JMSXDeliveryCount"))
                : "not-provided";

        System.out.println(label
                + " id=" + message.getJMSMessageID()
                + " body=" + body
                + " redelivered=" + message.getJMSRedelivered()
                + " deliveryCount=" + count);
    }
}
~~~

**Scope Explanation in the Code:**

- `seed()` uses a **transacted** producer Session to send two test messages. It does not participate in the consumer Sessions' ACKs.
- `sharedSession()` calls **only `messageB.acknowledge()`**. Afterward, all messages already consumed by the application from the shared Session, including A and B, fall within the ACK scope.
- `isolatedSessions()` ACKs A via Session A; B in Session B remains unacked. Closing Session B allows the broker to return B to redelivery-eligible state. A new Session receives B and ACKs it independently.
- `probe()` uses `receive()` to observe without **ACKing** if it finds a message, and closes the Session immediately. Run only on test queues because observing via receive can affect ordering and delivery count; if non-consuming inspection is needed, use broker management browse.
- `JMSXDeliveryCount` is not an idempotency key; its value depends on JMS provider support and redelivery policy. The `JMSRedelivered` flag helps observe redelivery but does not replace a business event ID.

### 4.4. Running the Two Independent Scenarios

In PowerShell, set environment variables matching the lab broker:

~~~powershell
$env:BROKER_URL = "tcp://127.0.0.1:61616"
$env:BROKER_USER = "lab"
$env:BROKER_PASSWORD = "lab-broker-password"
mvn -q -DskipTests package
~~~

**Scenario A — Two Queues Sharing a Session:**

~~~powershell
mvn -q exec:java "-Dexec.mainClass=lab.ClientAckScopeLab" "-Dexec.args=seed"
mvn -q exec:java "-Dexec.mainClass=lab.ClientAckScopeLab" "-Dexec.args=shared"
mvn -q exec:java "-Dexec.mainClass=lab.ClientAckScopeLab" "-Dexec.args=probe"
~~~

Expected observation:

~~~text
A received, not yet acked id=... body=PAYMENT-... redelivered=false deliveryCount=1
B received, not yet acked id=... body=SHIPPING-... redelivered=false deliveryCount=1
ACK_B_CALLED: all consumed messages in the shared Session are ACKed.

PROBE_PAYMENT=EMPTY
PROBE_SHIPPING=EMPTY
~~~

**Scenario B — Two Different Sessions in the Same Connection:**

~~~powershell
mvn -q exec:java "-Dexec.mainClass=lab.ClientAckScopeLab" "-Dexec.args=seed"
mvn -q exec:java "-Dexec.mainClass=lab.ClientAckScopeLab" "-Dexec.args=isolated"
mvn -q exec:java "-Dexec.mainClass=lab.ClientAckScopeLab" "-Dexec.args=probe"
~~~

Expected observation:

~~~text
Session A got id=... body=PAYMENT-... redelivered=false deliveryCount=1
Session B got id=... body=SHIPPING-... redelivered=false deliveryCount=1
ACK_A: Session B is still unacked
New session received B again id=... body=SHIPPING-... redelivered=true deliveryCount=2
ACK_B_ON_NEW_SESSION

PROBE_PAYMENT=EMPTY
PROBE_SHIPPING=EMPTY
~~~

Delivery counts and redelivery flags in the logs may differ if the queues already contained messages or if client/broker policies differ. The key point is that **B is not ACKed when we only ACK A in an independent Session**, so B can be redelivered after Session B closes.

**Condition for cleanly comparable results:** before each `seed`, verify both lab queues **are empty** and have no other consumers. `seed` creates new messages and does not clean up old ones. Do not run the lab on real business queues and do not purge queues without verifying data ownership.

## 5. `Session.recover()`: Redelivering Unacked Messages in the Session

`CLIENT_ACKNOWLEDGE` does not have `rollback()` like a JMS transaction; it is a **non-transacted Session**. JMS provides `Session.recover()` to stop and restart message delivery in the Session, redelivering messages that were consumed but **not yet acknowledged**.

Abbreviated example with a synchronous consumer:

~~~java
Session session = connection.createSession(
        false, Session.CLIENT_ACKNOWLEDGE);
try {
    MessageConsumer consumer = session.createConsumer(
            session.createQueue("lab.ack.payment"));
    connection.start();

    Message first = consumer.receive(5000);
    if (first != null) {
        System.out.println("Attempt 1: " + first.getJMSMessageID());

        // first.acknowledge() has not been called yet.
        session.recover();

        Message redelivered = consumer.receive(5000);
        if (redelivered != null) {
            System.out.println("Attempt 2: "
                    + redelivered.getJMSMessageID());
            System.out.println("JMSRedelivered="
                    + redelivered.getJMSRedelivered());

            // Only ACK after processing succeeds.
            redelivered.acknowledge();
        }
    }
} finally {
    session.close();
}
~~~

**Distinguishing the Operations:**

| Operation | Meaning |
|---|---|
| `message.acknowledge()` on CLIENT_ACK Session | Acknowledges all consumed unacked messages in the Session |
| `session.recover()` on non-transacted Session | Restarts delivery for consumed but unacked messages in the Session |
| `session.close()` / Connection loss while unacked | Unacked messages may be returned for broker redelivery per policy |
| `session.rollback()` | Only for **transacted** Sessions; aborts transaction and allows redelivery |
| `session.commit()` | Only for **transacted** Sessions; acknowledges consumed messages in transaction and commits sends in transaction |

When **multiple consumers share a Session**, `recover()` is also **Session-scoped**, not limited to a single consumer. If A and B were already ACKed via `messageB.acknowledge()`, calling recover afterward cannot “undo” the completed ACK to get A back.

**Do not call `Session.recover()` concurrently from multiple threads or mix `receive()` with `MessageListener` on the same consumer.** If an asynchronous consumer reports an error, design recovery handling appropriate for the Session's owning thread/lifecycle, or switch to a transacted Session with explicit rollback. Do not treat recover as a selective, safe single-message retry mechanism.

### 5.1. Relationship with Redelivery Policy and DLQ

Calling recover can trigger redelivery; the broker or client may apply delays, attempt limits, and DLQ strategies according to **specific mechanisms and versions**. Some paths can increment the delivery count and set the redelivered flag. Do not write logic that depends strictly on `JMSXDeliveryCount == 2` across all brokers.

For **Artemis**, `redelivery-delay`, `max-delivery-attempts`, and `dead-letter-address` policies live in address settings. For **ActiveMQ Classic**, redelivery policy and dead-letter strategy have their own mechanisms; copying Artemis XML into Classic will not work properly.

## 6. Business Bugs When Multiple Messages Share a Session

### 6.1. Mistake: ACKing “the last completed message” When the First Message Failed

~~~java
Message payment = paymentConsumer.receive(5000);
Message shipping = shippingConsumer.receive(5000);

try {
    processShipping(shipping);  // Succeeds
    shipping.acknowledge();     // Also ACKs payment if in the same Session
} catch (Exception error) {
    log(error);
}

// processPayment(payment) has not been called yet or already failed.
~~~

If A and B are two independent tasks, the snippet above is **unsafe**. Calling ACK does not check whether `processPayment(payment)` succeeded. That is the application's responsibility.

### 6.2. Proper Design Matching Business Requirements

**Option A — One Session per Business Flow**

If payment and shipping are independent, create **separate Sessions** for each consumer. Payment's ACK only affects messages consumed in the payment Session; shipping's ACK only affects the shipping Session.

You do not necessarily need two TCP Connections: both Sessions can live on **the same Connection** while keeping separate ACK boundaries. In long-running applications, manage session/consumer lifecycles and thread-safety explicitly.

**Option B — Intentionally ACKing in Batches Within One Session**

If a Session receives **multiple messages belonging to the same unit of work**, you can ACK at the end after **all** work in the batch is confirmed successful. Understand the risks:

- If the application crashes before ACK, **the entire unacked batch** may be redelivered.
- If one message fails while others have already produced side effects, idempotency is required to avoid duplication.
- `CLIENT_ACKNOWLEDGE` has no transaction rollback to atomically finalize side effects and ACK together.

For example, a unit of work comprising A1, A2, and A3 in the same Session: process and commit business work for all of them, then call `A3.acknowledge()`. This is a **Session/batch** ACK, not an individual ACK for A3 alone.

**Option C — `SESSION_TRANSACTED` When Explicit Rollback Is Needed**

For a work queue with multi-step processing that must roll back if a step fails, a transacted Session usually expresses the logic more clearly:

~~~java
Session session = connection.createSession(
        true, Session.SESSION_TRANSACTED);
MessageConsumer consumer = session.createConsumer(
        session.createQueue("shipping.create"));
connection.start();

try {
    Message message = consumer.receive(5000);
    if (message != null) {
        businessHandler(message); // Only when successful
        session.commit();         // ACK via JMS transaction
    }
} catch (Exception failure) {
    session.rollback();
    throw failure;
} finally {
    session.close();
}
~~~

A JMS transaction **does not automatically include database transactions**. If the DB commits and the process dies before JMS commit, the message may be redelivered. Design an idempotent consumer keyed by `eventId`, use an outbox when coordinating DB writes with JMS publishing, and reconcile external side effects.

### 6.3. What If Individual Per-Message ACK Is Needed?

**Standard JMS `CLIENT_ACKNOWLEDGE` does not provide independent per-message ACK within the same Session.**

Some providers support extensions, such as **`ActiveMQSession.INDIVIDUAL_ACKNOWLEDGE`** in ActiveMQ Classic; the Artemis Core API also has native-level acknowledgment controls. However, these mechanisms **are not part of the portable semantics of `CLIENT_ACKNOWLEDGE`** and carry their own constraints on Sessions, batching, and brokers. Do not treat changing a constant as a substitute for transaction/idempotency design.

If you need to limit ACK impact per task while sticking to standard JMS, the most provable approach is **independent Sessions per processing stream**, then tuning Session/consumer counts for load and resources.

## 7. Special Note on `MessageListener`: ACK Scope Remains Unchanged

Asynchronous reception does not change the scope rule.

~~~java
Session session = connection.createSession(
        false, Session.CLIENT_ACKNOWLEDGE);

MessageConsumer consumerA = session.createConsumer(
        session.createQueue("lab.ack.payment"));
MessageConsumer consumerB = session.createConsumer(
        session.createQueue("lab.ack.shipping"));

consumerA.setMessageListener(message -> {
    // Cannot assume ACKing in callback A is independent of callback B.
});

consumerB.setMessageListener(message -> {
    // This ACK covers consumed messages in the shared Session.
    try {
        handleShipping(message);
        message.acknowledge();
    } catch (Exception error) {
        reportFailure(error);
    }
});

connection.start();
~~~

This is an **illustrative snippet**, not a standalone Java program: `handleShipping` and `reportFailure` are application-implemented methods.

Per JMS, listener callbacks within the **same Session** are serialized. However, one Session can hold multiple consumers, and an ACK in a later callback can still acknowledge a message consumed earlier by another consumer if it was not yet ACKed.

**Do not try to fix this by offloading `message.acknowledge()` to a thread pool.** A JMS Session must not be used concurrently from arbitrary threads; dispatching business tasks to an executor and ACKing before the executor finishes creates a risk of lost work. For concurrency, create multiple Sessions/consumers managed by a lifecycle manager or framework.

## 8. Failure Scenarios, Lost Work, and Message Redelivery

### 8.1. Early ACK Loses Automatic Redelivery

~~~text
t0: S1 receives payment A; business A not committed yet
t1: S1 receives shipping B; business B commits
t2: B.acknowledge() succeeds -> A is also ACKed
t3: JVM crash
t4: Broker does not redeliver A even though business A did not finish
~~~

Here, the issue **is not that the broker ignored a transaction**, but that the application unintentionally ACKed A via Session scope. To prevent this, separate Sessions and ACK only after business commit.

### 8.2. Late ACK Creates Duplicate Delivery Possibility

~~~text
t0: S1 receives payment A
t1: Business DB commits A
t2: JVM crashes before message.acknowledge()
t3: Broker may redeliver A
t4: Consumer must check eventId so it does not repeat business side effects
~~~

Common handling: within the same DB transaction, insert into `processed_events(event_id)` and apply the business change, enforcing a unique constraint; on redelivery, detect the event was already processed and ACK without repeating side effects.

### 8.3. Lost Response During ACK

If the network fails right when `acknowledge()` is called, the client cannot be certain whether the broker received the ACK. **Whether `acknowledge()` returned or failed on the client must not be used as proof of whether the business work committed.** Business state must have its own source of truth, and consumers must tolerate duplicate delivery.

### 8.4. ACKing a Group and Calling recover Afterward

After a successful ACK, `Session.recover()` has no effect to undo the acknowledgment. Therefore, there is no valid strategy like:

~~~text
ACK B (accidentally ACKs A) -> detect A failed -> recover A
~~~

This is not a transaction rollback. If you need all-succeed or all-redeliver semantics for a group of messages, design a transacted Session or split units of work with proper idempotency.

## 9. Observing and Verifying on the Broker

Use ActiveMQ Classic or Artemis **web console/JMX** to cross-check:

| Metric | Used to Evaluate | Must Not Be Inferred |
|---|---|---|
| Queue message count | Pending/incomplete messages as counted by the broker | How many messages succeeded in business processing |
| Delivering/in-flight count | Messages dispatched/pending ACK completion | All have reached the application's `receive()` method |
| Acknowledged/dequeued count | Broker acknowledged/removed messages per specific metric | DB transaction has committed |
| Consumer count | How many consumers are registered | Every consumer is healthy and processing properly |
| Redelivery count or `JMSXDeliveryCount` | Whether redelivery is occurring | Exact root cause or number of business side effects |
| DLQ queue depth | Number of messages routed to error handling per policy | Producer failed to send |

The most valuable experiment combines **message ID, session identity, ACK logs, and queue state**. In the shared-Session demo, seeing both queues empty after a single `acknowledge()` confirms the scope. In the two-Session demo, seeing B redelivered after only A is ACKed provides contrasting evidence.

Do not measure using two queues that have external consumers, because other clients can consume/ACK messages and skew results. Do not delete/purge a queue without verifying data ownership.

## 10. Conceptual Check Questions

**1. A Connection has two Sessions `S1` and `S2`. Does ACKing a message in S1 acknowledge a message consumed in S2?**

No. The scope of `CLIENT_ACKNOWLEDGE` is the **Session**, not the Connection. Two Sessions maintain independent ACK states even when sharing a TCP/JMS Connection.

**2. Two consumers for two different queues share the same Session. Consumer B calls `acknowledge()`; is a message already received by consumer A ACKed?**

Yes, if message A was consumed by that Session and not yet ACKed. There is no per-queue ACK rule in `CLIENT_ACKNOWLEDGE`.

**3. If `acknowledge()` is called on message A1, do messages A2/B1 received by the same Session after A1 but before the ACK call fall within scope?**

Yes. Scope covers **all consumed, unacknowledged messages in the Session at the time ACK is called**, not merely messages ordered prior to A1 in some assumed reception order.

**4. Can `Session.recover()` be called to retrieve a message that has already been successfully ACKed?**

No. Recover applies to **unacknowledged** deliveries in a non-transacted Session; completed ACKs are not undone.

**5. Does switching to `SESSION_TRANSACTED` make the DB and JMS commit atomically together?**

No. A JMS transaction only controls JMS operations in the Session; the DB transaction remains independent without an appropriate coordination mechanism. Idempotency and commit ordering are still required.

**6. Can ACK scope be verified solely from a log saying “consumer B processed”?**

No. You must know **which Session** consumer B used, which messages were consumed in that Session, when ACK happened, and verify the result on the broker or via a redelivery test.

## 11. `CLIENT_ACKNOWLEDGE` Design Checklist

- [ ] Which Session is each consumer attached to? Are there other consumers on the same Session?
- [ ] What unprocessed messages could a single `acknowledge()` call cover?
- [ ] If using batch ACK, have all messages in scope been processed/committed at the business level?
- [ ] If one message fails, is the recovery approach or switch to a transacted Session clearly defined?
- [ ] Is the Session accessed from multiple threads or a handler/worker pool?
- [ ] When the DB commits before ACK completes, are `eventId`/idempotency in place?
- [ ] Are broker redelivery, DLQ, queue depth, and receive logs monitored?
- [ ] If independent per-task ACK is needed, have Sessions been separated or an explicit extension chosen intentionally?
- [ ] Have tests verified both **two consumers sharing a Session** and **two consumers on separate Sessions**?
- [ ] Are broker metrics cross-checked against business outcomes rather than equating ACK with business success?

## 12. Technical Summary

**`CLIENT_ACKNOWLEDGE` is Session-scoped acknowledgment.** Calling `Message.acknowledge()` on any consumed message in a Session acknowledges all unacked consumed messages **belonging to that same Session**, including messages from another consumer or another queue. It does not affect separate Sessions, even if both Sessions share the same Connection.

If tasks are independent, **separate Sessions** to prevent unintended ACKs; if explicit transaction rollback is needed, use **`SESSION_TRANSACTED`** with proper commit/rollback. Whichever option you choose, business reliability still requires duplicate handling, redelivery monitoring, and placing ACKs after business changes have been committed.
