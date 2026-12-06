# Creating a Session by Transaction and Acknowledgment Mode

> **Chapter:** JMS Programming  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — hands-on Apache ActiveMQ Classic and Artemis via JMS/Jakarta Messaging, emphasizing message acknowledgment, transactions, redelivery, and reliable error handling.  
> **Goal:** Create the right `Session` or `JMSContext` for your needs, distinguish `AUTO_ACKNOWLEDGE`, `CLIENT_ACKNOWLEDGE`, `DUPS_OK_ACKNOWLEDGE`, and `SESSION_TRANSACTED`; understand exactly when messages are ACKed, how `commit()/rollback()/recover()` operate, and verify them yourself against an Artemis broker.

## 1. Session defines the message-processing boundary

In JMS, `Connection` manages the connection to the broker, while **`Session` is the context used to create producers/consumers, send, receive, acknowledge messages, and execute local transactions**. The same queue can be consumed by multiple independent Sessions; how a message is ACKed in a given Session depends on how that Session itself was created.

Suppose a payment worker receives `PaymentRequested(eventId=evt-101)`:

```text
Broker queue                   Java Worker
    |                             |
    |-------- message ----------->| receive()
    |                             | write DB / call service
    |<------- ACK / COMMIT -------| confirm processing
    |                             |
```

The decisive question is **when** the ACK arrow returns to the broker. If acknowledged before business processing, a worker crash can prevent the message from **being redelivered** even though the task did not finish. If acknowledged after processing, a crash between the two steps can cause the message to be delivered **a second time**; in that case, idempotency is required.

There are two APIs to know:

- **JMS classic API:** `Connection` → `Session` → `MessageProducer` / `MessageConsumer`. For example `connection.createSession(...)`; operations can throw `JMSException`.
- **Simplified API (JMS 2.0 / Jakarta Messaging):** `ConnectionFactory.createContext(...)` creates a `JMSContext` combining connection and session; uses `JMSProducer` / `JMSConsumer`, fits `try-with-resources`, and typically throws runtime exceptions.

Both implement the same **session mode semantics**. Do not mistake `JMSContext` for a different broker type or a new transaction manager.

## 2. Mode matrix: choose accurately before coding

| Session mode | Creating session/context | When does ACK occur? | Reverting after error | When to use |
| --- | --- | --- | --- | --- |
| `AUTO_ACKNOWLEDGE` | `createSession(false, Session.AUTO_ACKNOWLEDGE)` | Auto-ACKs when `receive()` returns successfully or `onMessage()` returns normally | No JMS transaction rollback button; no separate ACK control after synchronous receive | Lightweight receiving tasks where auto-ACK boundaries are acceptable |
| `CLIENT_ACKNOWLEDGE` | `createSession(false, Session.CLIENT_ACKNOWLEDGE)` | Calling `message.acknowledge()` or `context.acknowledge()` | `session.recover()` / `context.recover()` to request redelivery of un-ACKed messages | Explicit ACK after processing step |
| `DUPS_OK_ACKNOWLEDGE` | `createSession(false, Session.DUPS_OK_ACKNOWLEDGE)` | Provider ACKs *lazily/in batches* | `recover()` in non-transacted session; may redeliver duplicates on failure | High volume, duplicates acceptable |
| `SESSION_TRANSACTED` | `createSession(true, …)` or `createSession(Session.SESSION_TRANSACTED)` | ACK of received messages occurs at `commit()`; sends in the same transaction also commit here | `rollback()` to cancel uncommitted sends and recover uncommitted receives | Processing and forwarding messages within a single JMS local transaction |

**Note:** `SESSION_TRANSACTED` is a **transactional mode**, not a fourth ACK mode to combine alongside `CLIENT_ACKNOWLEDGE`. When `transacted=true`, the `acknowledgeMode` parameter **is ignored**. Furthermore, `commit()/rollback()` are valid only on transacted Sessions; `recover()` is for non-transacted Sessions.

## 3. Creating a Session with the traditional API

### 3.1. `createSession(boolean transacted, int acknowledgeMode)`

Java SE example with Jakarta Messaging and an existing `ConnectionFactory`:

```java
import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.Session;

// One Connection can have multiple Sessions (in Java SE).
Connection connection = factory.createConnection(user, password);
try {
    Session autoSession = connection.createSession(
            false, Session.AUTO_ACKNOWLEDGE);
    Session clientAckSession = connection.createSession(
            false, Session.CLIENT_ACKNOWLEDGE);
    Session dupsSession = connection.createSession(
            false, Session.DUPS_OK_ACKNOWLEDGE);
    Session txSession = connection.createSession(
            true, Session.AUTO_ACKNOWLEDGE); // ACK mode ignored because transacted=true

    try {
        // Create producer/consumer on the Session matching the workload.
        // Call connection.start() before receive() or using a listener.
    } finally {
        txSession.close();
        dupsSession.close();
        clientAckSession.close();
        autoSession.close();
    }
} finally {
    connection.close();
}
```

**Meaning of the two parameters:**

- `false`: Session does **not** use a local JMS transaction; the second parameter governs ACK behavior.
- `true`: Session **has** a local transaction; the second parameter is ignored. All input/output within the transaction is committed/rolled back together per JMS semantics.
- To write more explicitly in JMS 2.0/Jakarta: `connection.createSession(Session.SESSION_TRANSACTED)`, `connection.createSession(Session.CLIENT_ACKNOWLEDGE)`. The single-parameter overload makes clear there is only **one session mode**.

Useful methods to verify configuration:

```java
System.out.println(txSession.getTransacted());      // true
System.out.println(autoSession.getAcknowledgeMode()); // AUTO_ACKNOWLEDGE
```

**Do not confuse `Connection.start()` with `Session.commit()`.** `start()` enables delivery to consumers; it does **not** commit sent messages. Producers can usually send while the connection is unstarted, whereas consumer `receive()` waits until delivery is enabled or times out.

### 3.2. Simplified `JMSContext` API

```java
import jakarta.jms.ConnectionFactory;
import jakarta.jms.JMSContext;

try (JMSContext autoContext = factory.createContext(
        user, password, JMSContext.AUTO_ACKNOWLEDGE)) {
    // Create consumer/producer; JMSContext typically auto-starts when receiving.
}

try (JMSContext transactionContext = factory.createContext(
        user, password, JMSContext.SESSION_TRANSACTED)) {
    // send/receive in the same local transaction
    transactionContext.commit(); // confirmation boundary of the JMS transaction
}
```

`JMSContext` by default **auto-starts** when creating a consumer, unless `setAutoStart(false)` is called. When auto-start is disabled, you must call `start()` before expecting messages. `JMSContext.close()` releases resources; closing a transacted context with an uncommitted transaction causes that transaction to **roll back**, not implicitly auto-commit.

The runnable examples in this guide use `JMSContext`; `Session` is explained beforehand so you can work with legacy systems, Spring, or integration APIs that expose `Session`.

### 3.3. Important considerations for containers and multiple threads

The direct `createSession(...)` and `commit()` examples below target **Java SE/standalone applications**.

- Inside a Jakarta EE web/EJB container with an active JTA transaction, the transacted/acknowledge mode arguments may be **ignored by the container**; commit/rollback must be driven by the appropriate transaction manager. Do not copy local transaction code into a JTA environment without knowing the management boundary.
- In Spring `DefaultMessageListenerContainer` or `@JmsListener`, the framework may manage Sessions, transactions, and acknowledgment. Check `sessionTransacted` or the actual transaction manager; do not manually commit a container-managed Session.
- A JMS `Session` is a **sequential execution context** and must not be used concurrently by multiple worker threads. For parallel processing, create a separate Session/JMSContext per thread or use a properly configured listener container/pool. One Session can create multiple consumers, but operations within that Session must not run concurrently at random.

## 4. `AUTO_ACKNOWLEDGE`: assuming processed just because receive returned

In `AUTO_ACKNOWLEDGE` mode with **synchronous receive**, the provider automatically ACKs when `receive()` returns successfully:

```java
Session session = connection.createSession(
        false, Session.AUTO_ACKNOWLEDGE);
MessageConsumer consumer = session.createConsumer(queue);
connection.start();

Message message = consumer.receive(5000); // upon returning message, ACK has happened
if (message != null) {
    updateDatabase(message); // can fail AFTER broker already ACKed
}
```

If `updateDatabase()` throws an error or the JVM dies **after** `receive()`, the broker may already consider the message finished. Restarting the application does not guarantee receiving that message again.

With an **asynchronous message listener**, ACK by specification happens after `onMessage()` **returns normally**:

```java
consumer.setMessageListener(message -> {
    process(message);
    // Normal return => provider can complete auto-ACK.
});
```

This difference means "switching code from `receive()` to a listener" shifts where ACK occurs relative to business logic. If a listener throws an error, how the provider reacts also depends on exception type and session rules; avoid assuming any arbitrary exception always behaves like a rollback.

**Use AUTO_ACK when:** post-receive work is very lightweight, losing retry at that boundary is acceptable, or the business domain has its own recovery mechanism. For payments, reservations, or inventory deductions, prefer post-processing transactions/acks paired with idempotency.

## 5. `CLIENT_ACKNOWLEDGE`: manual acknowledgment, yet Session-wide in scope

In `CLIENT_ACKNOWLEDGE` mode, the application decides when to call ACK:

```java
Session session = connection.createSession(
        false, Session.CLIENT_ACKNOWLEDGE);
MessageConsumer consumer = session.createConsumer(queue);
connection.start();

Message message = consumer.receive(5000);
if (message != null) {
    updateDatabase(message);
    message.acknowledge(); // acknowledge after processing succeeds
}
```

**Important pitfall:** `message.acknowledge()` is **not a per-message ACK** under the JMS standard. It acknowledges **all messages delivered/consumed in the same Session** since the last relevant ACK, even if called on the latest message received.

Suppose two messages are received in the same Session:

```java
Message first = consumer.receive(5000);  // evt-101
Message second = consumer.receive(5000); // evt-102

// Only evt-102 succeeded; evt-101 is still failing.
process(second);
second.acknowledge(); // ACKs first as well in the same Session!
```

Therefore, if your logic requires independent ACKs, do not pile up multiple pending asynchronous tasks in one `CLIENT_ACKNOWLEDGE` Session. Either **process and ACK each message before receiving the next**, use one Session per worker, or opt for a provider-specific acknowledgment mechanism while understanding portability trade-offs.

### 5.1. `recover()` in a non-transacted Session

When using `CLIENT_ACKNOWLEDGE` and an error happens before ACK, call `session.recover()`:

```java
try {
    process(message);
    message.acknowledge();
} catch (Exception error) {
    session.recover(); // ask Session to restart delivery of un-ACKed messages
    throw error;
}
```

`recover()` causes the Session to restart its delivery sequence from un-ACKed messages, per provider policy. Redelivery may not preserve strict original ordering due to TTL, priority, delays, or newer messages. Redelivered messages will have `JMSRedelivered=true` and `JMSXDeliveryCount` incremented per JMS rules.

With `JMSContext`, the corresponding methods are `context.acknowledge()` and `context.recover()`. `context.acknowledge()` likewise ACKs at the scope of the context's underlying Session.

**Do not call `recover()` on a transacted Session** to mimic rollback: you must use `rollback()`. Closing a Session/client connection while messages remain un-ACKed **does not implicitly ACK them**. The broker may redeliver them when the application reconnects.

## 6. `DUPS_OK_ACKNOWLEDGE`: lower overhead, duplicates accepted

`DUPS_OK_ACKNOWLEDGE` allows the provider to **batch ACKs** rather than acknowledging every message immediately. This typically reduces network ACK traffic, at the cost of higher chance that a message already processed on the client gets **redelivered** if a failure occurs before the batched ACK reaches the broker.

```java
Session batchSession = connection.createSession(
        false, Session.DUPS_OK_ACKNOWLEDGE);
MessageConsumer consumer = batchSession.createConsumer(queue);
connection.start();

Message message = consumer.receive(5000);
if (message != null) {
    processIdempotently(message);
}
```

Do not use this mode if duplicate processing causes unacceptable side effects without idempotency. Artemis has client settings for ACK batching such as `dupsOkBatchSize`; batch sizes, prefetch/consumer windows, and reconnect behavior should be measured on your exact version rather than treating this mode as "exactly once."

**Remember:** `DUPS_OK` is a **non-transacted** mode. It creates no transaction, nor does it replace business confirmation after a DB commit.

## 7. `SESSION_TRANSACTED`: commit/rollback binds sends and receives in one Session

### 7.1. Consumer only

```java
Session session = connection.createSession(
        true, Session.SESSION_TRANSACTED);
MessageConsumer consumer = session.createConsumer(queue);
connection.start();

Message message = consumer.receive(5000);
if (message != null) {
    try {
        process(message);   // work that must complete before JMS commit
        session.commit();   // ACKs all consumed inputs in the transaction
    } catch (Exception error) {
        session.rollback(); // uncommitted inputs return to redeliverable state
        throw error;
    }
}
```

A transacted Session starts a new transaction implicitly; after `commit()` or `rollback()`, subsequent send/receive operations belong to the next transaction. Applications **do not manually call `begin()`** on a local JMS Session.

### 7.2. Consuming one message and producing another: a single JMS transaction

Scenario `orders.incoming` → validate → `orders.validated`, both on the same broker/session:

```mermaid
sequenceDiagram
    participant B as Artemis broker
    participant W as Worker transacted Session
    B-->>W: receive orders.incoming
    W->>W: business validation
    W->>B: send orders.validated (uncommitted)
    W->>B: session.commit()
    Note over B,W: Input ACK + outgoing publish in same JMS transaction
    B-->>W: commit succeeded
```

Core code snippet:

```java
Session tx = connection.createSession(true, Session.SESSION_TRANSACTED);
MessageConsumer input = tx.createConsumer(
        tx.createQueue("orders.incoming"));
MessageProducer output = tx.createProducer(
        tx.createQueue("orders.validated"));
connection.start();

Message in = input.receive(5000);
if (in != null) {
    try {
        validate(in);
        TextMessage result = tx.createTextMessage("validated");
        result.setStringProperty("eventId",
                in.getStringProperty("eventId"));
        output.send(result); // does not make output visible as committed yet
        tx.commit();        // ACKs input + confirms transaction sends
    } catch (Exception e) {
        tx.rollback();      // input redelivered; uncommitted output discarded
        throw e;
    }
}
```

This provides **atomicity scoped to the local JMS Session/provider**. It does **not** automatically wrap a PostgreSQL write, payment HTTP call, or email into the same transaction. If the DB commits successfully while JMS commit disconnects, reprocessing can still happen and requires **inbox/idempotency**, or outbox and appropriate transaction coordination patterns.

### 7.3. Transacted producer must commit

```java
Session tx = connection.createSession(true, Session.SESSION_TRANSACTED);
MessageProducer producer = tx.createProducer(
        tx.createQueue("orders.incoming"));

producer.send(tx.createTextMessage("OrderCreated"));
tx.commit(); // without this line: sent message remains uncommitted in transaction
```

Returning from `send()` is not proof that the JMS transaction committed. Closing a transacted Session with an open transaction must roll back the uncommitted transaction. If a producer times out right at `commit()`, the state can be **ambiguous**: the broker committed, yet the reply was lost on the network. Retries must reuse a **stable business event ID** to prevent duplicating business side effects.

### 7.4. ACK and transaction across multiple messages in the same Session

Within one transaction, you can receive two messages and send three messages. `commit()` acts on the **transaction's unit of work**, not per individual message. If one message fails processing, `rollback()` can cause **all inputs consumed in that transaction** to be redelivered, and all uncommitted outputs to be discarded.

If you want per-order failure domains, standard practice is one message or a small work unit per transaction, committing frequently at a rate aligned with throughput and cost. Never bundle thousands of unrelated business operations into one JMS transaction expecting a rollback to affect only the last message.

## 8. Complete hands-on lab on ActiveMQ Artemis: verifying three ACK boundaries

The following example runs on **Java SE/JDK 17** against a running Artemis broker. We will intentionally inject failures after `receive()`, observe differences among `AUTO_ACKNOWLEDGE`, `CLIENT_ACKNOWLEDGE`, and `SESSION_TRANSACTED`, and test receiving and forwarding in one transaction.

### 8.1. Minimal broker configuration

Ensure the Artemis broker has an Artemis Core acceptor at `tcp://127.0.0.1:61616` and an account permitted to SEND/CONSUME. If not relying on auto-create queues for learning, predefine two queues inside the **existing `<addresses>` of `broker.xml`**:

```xml
<addresses>
    <address name="demo.session.orders">
        <anycast>
            <queue name="demo.session.orders"/>
        </anycast>
    </address>
    <address name="demo.session.completed">
        <anycast>
            <queue name="demo.session.completed"/>
        </anycast>
    </address>
</addresses>
```

This is an **excerpt**. If `<addresses>` already exists, add the corresponding `<address>` elements rather than duplicating the entire section. For queues used to observe recovery, enable broker persistence and use persistent messages. Never use a production queue holding real data to inject failures intentionally.

Maven `pom.xml` for Jakarta Messaging:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>example.messaging</groupId>
  <artifactId>artemis-session-modes</artifactId>
  <version>1.0.0</version>
  <properties>
    <maven.compiler.release>17</maven.compiler.release>
  </properties>
  <dependencies>
    <dependency>
      <groupId>org.apache.activemq</groupId>
      <artifactId>artemis-jakarta-client</artifactId>
      <version>2.38.0</version>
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
```

`2.38.0` is a consistent illustrative version, **not a claim of being the latest release**. The Java code uses `jakarta.jms`, matching the dependency above; for ActiveMQ Classic 5.x use the `javax.jms` API and corresponding client, while Classic 6.x requires selecting the appropriate Jakarta stack. The JMS ACK/transaction principles still apply, though provider URIs and configurations may differ.

### 8.2. Single Java program covering send, receive, fail, and forward

Create `src/main/java/example/messaging/SessionModesDemo.java`:

```java
package example.messaging;

import java.util.UUID;

import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class SessionModesDemo {
    private static final String IN = "demo.session.orders";
    private static final String OUT = "demo.session.completed";

    private SessionModesDemo() {}

    public static void main(String[] args) throws JMSException {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Usage: seed|tx|tx-fail|client|client-fail|auto|auto-fail|forward|out");
        }

        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = required("BROKER_USER");
        String password = required("BROKER_PASSWORD");
        ConnectionFactory factory = new ActiveMQConnectionFactory(url);

        switch (args[0]) {
            case "seed"       -> seed(factory, user, password);
            case "tx"         -> consumeTx(factory, user, password, IN, false);
            case "tx-fail"    -> consumeTx(factory, user, password, IN, true);
            case "client"     -> consumeClient(factory, user, password, false);
            case "client-fail"-> consumeClient(factory, user, password, true);
            case "auto"       -> consumeAuto(factory, user, password, false);
            case "auto-fail"  -> consumeAuto(factory, user, password, true);
            case "forward"    -> forwardTx(factory, user, password);
            case "out"        -> consumeTx(factory, user, password, OUT, false);
            default -> throw new IllegalArgumentException(
                    "Unknown mode: " + args[0]);
        }
    }

    private static String required(String envName) {
        String value = System.getenv(envName);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing environment: " + envName);
        }
        return value;
    }

    private static void seed(ConnectionFactory factory,
                             String user, String password) {
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            String eventId = UUID.randomUUID().toString();
            TextMessage event = context.createTextMessage(
                    "OrderCreated eventId=" + eventId);
            event.setStringProperty("eventId", eventId);
            Queue queue = context.createQueue(IN);

            context.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .send(queue, event);
            context.commit(); // this is the JMS transaction completion point
            System.out.println("seed commit: " + eventId);
        }
    }

    private static void consumeTx(ConnectionFactory factory,
                                  String user, String password,
                                  String queueName, boolean fail)
            throws JMSException {
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            Queue queue = context.createQueue(queueName);
            Message message = context.createConsumer(queue).receive(5000);
            if (message == null) {
                System.out.println("No message from " + queueName);
                return;
            }

            try {
                inspect("tx", message);
                if (fail) {
                    throw new IllegalStateException(
                            "Simulated failure BEFORE JMS commit");
                }
                context.commit();
                System.out.println("TX COMMIT: input ACK completed");
            } catch (JMSException | RuntimeException error) {
                context.rollback();
                System.out.println("TX ROLLBACK: message can be redelivered");
                throw error;
            }
        }
    }

    private static void consumeClient(ConnectionFactory factory,
                                      String user, String password,
                                      boolean fail)
            throws JMSException {
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.CLIENT_ACKNOWLEDGE)) {

            JMSConsumer consumer = context.createConsumer(
                    context.createQueue(IN));
            Message message = consumer.receive(5000);
            if (message == null) {
                System.out.println("No message for CLIENT_ACK");
                return;
            }

            inspect("client", message);
            if (fail) {
                context.recover(); // request redelivery of un-ACKed messages
                System.out.println("CLIENT recover() invoked");
                return;
            }

            // ACK delivered messages in the SAME JMSContext/Session.
            context.acknowledge();
            System.out.println("CLIENT ACK completed");
        }
    }

    private static void consumeAuto(ConnectionFactory factory,
                                    String user, String password,
                                    boolean fail)
            throws JMSException {
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.AUTO_ACKNOWLEDGE)) {

            Message message = context.createConsumer(
                    context.createQueue(IN)).receive(5000);
            if (message == null) {
                System.out.println("No message for AUTO_ACK");
                return;
            }

            // AUTO_ACK for synchronous receive already occurred when receive returned.
            inspect("auto", message);
            if (fail) {
                throw new IllegalStateException(
                        "Simulated DB failure AFTER auto-ACK");
            }
            System.out.println("AUTO: business simulation completed");
        }
    }

    private static void forwardTx(ConnectionFactory factory,
                                  String user, String password)
            throws JMSException {
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            Message source = context.createConsumer(
                    context.createQueue(IN)).receive(5000);
            if (source == null) {
                System.out.println("No input to forward");
                return;
            }

            try {
                inspect("forward-in", source);
                String eventId = source.getStringProperty("eventId");
                TextMessage output = context.createTextMessage(
                        "Processed eventId=" + eventId);
                output.setStringProperty("eventId", eventId);

                context.createProducer()
                        .setDeliveryMode(DeliveryMode.PERSISTENT)
                        .send(context.createQueue(OUT), output);

                // Single JMS transaction: ACK source + commit output.
                context.commit();
                System.out.println("FORWARD COMMIT: " + eventId);
            } catch (JMSException | RuntimeException error) {
                context.rollback();
                throw error;
            }
        }
    }

    private static void inspect(String label, Message message)
            throws JMSException {
        if (!(message instanceof TextMessage text)) {
            throw new IllegalStateException(
                    "Expected TextMessage");
        }

        int deliveryCount = message.propertyExists("JMSXDeliveryCount")
                ? message.getIntProperty("JMSXDeliveryCount") : -1;

        System.out.printf("%s: eventId=%s, body=%s, redelivered=%s, "
                        + "deliveryCount=%d%n",
                label, message.getStringProperty("eventId"),
                text.getText(), message.getJMSRedelivered(), deliveryCount);
    }
}
```

Several intentional design choices in the code:

- `seed` uses `PERSISTENT` + transacted Session so the message is committed before printing "seed commit."
- `tx-fail` intentionally fails **before** commit; `rollback()` allows the broker to redeliver.
- `client-fail` calls `recover()` instead of `rollback()` because it is a non-transacted Session.
- `auto-fail` intentionally fails **after** `receive()`; thus observing the risk of auto-ACK when business work sits after receive.
- `forward` uses the **same single transacted JMSContext** for both receive and send; `commit()` confirms input and output in the same JMS transaction.
- `JMSXDeliveryCount` is checked with `propertyExists` before reading. A value of `-1` in the illustrative log means the provider has not supplied the property at read time, not a valid delivery count.

The code uses Java 17 syntax (switch arrows, instanceof pattern matching) and `jakarta.jms`. Java SE `JMSContext` automatically starts delivery on consumer creation under default configuration.

### 8.3. Verifying with command sequences

Assume `BROKER_USER`, `BROKER_PASSWORD` are set and the broker is running at the default URL. Run each command inside the example's Maven directory:

**Experiment A — rollback causes redelivery:**

```bash
mvn -q compile exec:java -Dexec.mainClass=example.messaging.SessionModesDemo -Dexec.args=seed
mvn -q compile exec:java -Dexec.mainClass=example.messaging.SessionModesDemo -Dexec.args=tx-fail
mvn -q compile exec:java -Dexec.mainClass=example.messaging.SessionModesDemo -Dexec.args=tx
mvn -q compile exec:java -Dexec.mainClass=example.messaging.SessionModesDemo -Dexec.args=tx
```

The `tx-fail` command **is expected to exit with a non-zero exit code** due to the simulated exception after rollback. The next `tx` invocation receives the same `eventId` message again (subject to redelivery policy; you may have to wait if the broker configures a delay), typically with `JMSRedelivered=true` and incremented `JMSXDeliveryCount`. After `tx` commits, the subsequent `tx` invocation finds no remaining message if there is no old backlog or other producer.

**Experiment B — client ACK and recover:**

```bash
mvn -q compile exec:java -Dexec.mainClass=example.messaging.SessionModesDemo -Dexec.args=seed
mvn -q compile exec:java -Dexec.mainClass=example.messaging.SessionModesDemo -Dexec.args=client-fail
mvn -q compile exec:java -Dexec.mainClass=example.messaging.SessionModesDemo -Dexec.args=client
```

`client-fail` does not ACK; `recover()` requests redelivery of un-ACKed messages. `client` receives it and calls `context.acknowledge()`. If the queue has a backlog, compare `eventId` rather than assuming the first message position.

**Experiment C — auto-ACK after synchronous receive:**

```bash
mvn -q compile exec:java -Dexec.mainClass=example.messaging.SessionModesDemo -Dexec.args=seed
mvn -q compile exec:java -Dexec.mainClass=example.messaging.SessionModesDemo -Dexec.args=auto-fail
mvn -q compile exec:java -Dexec.mainClass=example.messaging.SessionModesDemo -Dexec.args=tx
```

`auto-fail` also **intentionally** fails. Because synchronous `receive()` already auto-ACKed, `tx` typically does not receive the consumed message again in this test. That illustrates why auto-ACK does not guarantee completion of business work after `receive()`. If a backlog exists from prior runs, `tx` may pick up another message; always compare `eventId`.

**Experiment D — consume and forward in a single transaction:**

```bash
mvn -q compile exec:java -Dexec.mainClass=example.messaging.SessionModesDemo -Dexec.args=seed
mvn -q compile exec:java -Dexec.mainClass=example.messaging.SessionModesDemo -Dexec.args=forward
mvn -q compile exec:java -Dexec.mainClass=example.messaging.SessionModesDemo -Dexec.args=out
```

A successful `forward` commit removes the input from pending in `demo.session.orders` and places the output in `demo.session.completed`. Run `out` to consume and ACK the output. For a production-grade test, add failure injection **before `context.commit()`** and verify the output was not committed while the input remains eligible for redelivery.

## 9. Redelivery, DLQ, and durability: what ACK modes do not solve

Even a Session created with the right mode still needs policies when a consumer repeatedly fails. On Artemis, you can configure the test queue:

```xml
<!-- Place inside existing address-settings/addresses sections of broker.xml -->
<address-settings>
    <address-setting match="demo.session.orders">
        <dead-letter-address>DLQ</dead-letter-address>
        <max-delivery-attempts>5</max-delivery-attempts>
        <redelivery-delay>1000</redelivery-delay>
    </address-setting>
</address-settings>

<addresses>
    <address name="DLQ">
        <anycast>
            <queue name="DLQ"/>
        </anycast>
    </address>
</addresses>
```

Do not overwrite or duplicate existing `<addresses>`, `<address-settings>`, or `DLQ` queue sections; these are only **snippets to merge** into a valid configuration. In operations, verify other wildcard address settings that might match, durable storage, and DLQ ACLs.

- `redelivery-delay` delays retries after a message is canceled/rolled back per broker mechanics. The example sets 1 second, so redelivery **is not necessarily immediate**.
- `max-delivery-attempts` caps unsuccessful delivery attempts before moving the message to `dead-letter-address` per Artemis behavior. Specific thresholds should be observed via delivery count on the queue.
- `DLQ` retains poison messages for investigation or controlled replay; simply pulling messages from the DLQ and pushing them back endlessly does not fix logic bugs.
- Even with transactions and persistence, a network error during `commit()` can leave the application **unsure whether the commit succeeded**. Business retries need a durable event ID rather than generating a brand-new ID for the same root event.

### 9.1. Why can ACK after DB write still produce duplicate processing?

```text
1. Worker receives evt-101 from broker
2. Database COMMIT for payment succeeds
3. JVM dies before JMS ACK/COMMIT
4. Broker redelivers evt-101
5. Worker runs again -> risk of charging twice
```

`SESSION_TRANSACTED` only groups **JMS operations within the same Session**. To make it safe with a database, store `eventId` in an inbox table with a unique constraint **inside the same DB transaction as the business update**. If a subsequent run finds the eventId already exists, skip the side effect and ACK/commit JMS accordingly. Outbox is used on the producer side to avoid losing events between a DB commit and sending a message.

This is the boundary between **message delivery semantics** and **exactly-once business effects**: the same message may be redelivered, while business effects must be designed to be idempotent.

## 10. Decision table and common errors

| Symptom / requirement | Mode or cause | How to handle |
| --- | --- | --- |
| Need to receive one message and perform simple processing, auto-ACK acceptable | `AUTO_ACKNOWLEDGE` | Remember synchronous receive may ACK before post-receive logic |
| Need manual ACK after processing without sending output in the same JMS transaction | `CLIENT_ACKNOWLEDGE` | ACK after success, `recover()` on error, avoid holding multiple unfinished messages in one Session |
| High throughput, duplicates tolerable | `DUPS_OK_ACKNOWLEDGE` | Idempotency and redelivery monitoring; measure batching effectiveness |
| Need atomic receive + output send within the same JMS provider/session | `SESSION_TRANSACTED` | Single Session, explicit `commit()/rollback()` |
| `commit()` on a non-transacted Session | Calling wrong method for the mode | Use transacted mode or remove commit call |
| `recover()` on a transacted Session | Confusing recovery with transaction rollback | Use `rollback()` |
| Message disappears after `AUTO_ACK receive()` then code fails | ACK already happened | Switch to CLIENT_ACK/transacted and design retries |
| `second.acknowledge()` makes the first message disappear too | CLIENT_ACK is session-wide | Process/ACK sequentially or separate Sessions |
| Message keeps returning after rollback | Not committed or recurring processing error | Fix business logic, configure retry/backoff/DLQ |
| Broker still has messages yet `receive()` times out | Connection not `start()`ed, wrong queue, redelivery delay pending, or missing permissions | Check start/autoStart, destination, ACL, broker state |
| Jakarta EE app using JTA manually calls `session.commit()` | Session is container-managed | Let container/transaction manager coordinate; check framework config |

**When debugging**, log `eventId`, `JMSMessageID`, `JMSRedelivered`, `JMSXDeliveryCount`, session mode, commit/ACK call site, processing error, and DB outcome. Never log credentials or secret payloads. On commit timeouts, never conclude from a thrown exception that the broker **definitely** did not process the commit.

## 11. Self-assessment exercises

**Exercise A — determining ACK timing:** Code creates `AUTO_ACKNOWLEDGE`, calls `receive()`, and then updates the DB, which fails. Is the message guaranteed to be redelivered? How should you change the mode and call order if you want a chance to reprocess?

*Solution guide:* Not guaranteed, because ACK occurred after `receive` returned successfully. Choose CLIENT_ACK or a transacted Session, and ACK/commit JMS after the DB update succeeds; idempotency is still needed due to the crash window after DB commit.

**Exercise B — session-wide CLIENT_ACK:** One Session receives `evt-101` and then `evt-102`; processing `evt-102` succeeds so it calls `acknowledge()` on the second message, while `evt-101` failed. Will the queue still hold `evt-101` for redelivery?

*Solution guide:* Not under standard semantics: ACKing the second message acknowledged all consumed messages in that Session. Design one Session per worker with sequential process-then-ACK, or use an appropriate transaction.

**Exercise C — atomic forward:** A worker receives from `orders.incoming` and sends to `orders.validated`. Write the Session initialization, `send`, and `commit/rollback` logic so input ACK and output send belong to the same JMS local transaction.

*Solution guide:* Create a `SESSION_TRANSACTED` Session, create both consumer and producer from **the same Session**, `send()` output before `commit()`; if processing fails, call `rollback()`, so uncommitted output is not published.

**Exercise D — network error at commit:** A producer calls `commit()` and times out. May it generate a new `eventId` and resend immediately? How do you prevent the consumer from executing business effects twice?

*Solution guide:* Do not assume the transaction failed to commit. Retry with a stable business eventId; the consumer uses an inbox/unique key, and the producer uses an outbox if events originate from the DB.

**Exercise E — verifying on Artemis:** Run command sequences A, B, C, and D in order. Capture logs of `eventId` / `JMSXDeliveryCount` and queue pending counts before/after; explain each difference using the exact ACK mode.

*Solution guide:* With transaction rollback and CLIENT_ACK recover, un-ACKed messages can redeliver. With AUTO synchronous receive, the message may already be ACKed before the business error. With forward transactions, input ACK and output send commit in the same JMS unit.

## 12. References

1. Jakarta EE — [Jakarta Messaging 3.1 Specification](https://jakarta.ee/specifications/messaging/3.1/jakarta-messaging-spec-3.1.html), sections on **Session**, **Transactions**, **Message acknowledgment**, and **Session recovery**.
2. Jakarta EE — [`jakarta.jms.Connection` API](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/connection): `createSession(...)` overloads, differences between Java SE and JTA-managed containers.
3. Jakarta EE — [`jakarta.jms.Session` API](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/session): `commit()`, `rollback()`, `recover()`, `acknowledgeMode`, and single-threaded Session execution rules.
4. Apache ActiveMQ Artemis — [Using JMS or Jakarta Messaging](https://artemis.apache.org/components/artemis/documentation/latest/using-jms): connecting and JMS clients, batching configuration for DUPS_OK.
5. Apache ActiveMQ Artemis — [Message Redelivery and Undelivered Messages](https://artemis.apache.org/components/artemis/documentation/latest/undelivered-messages): backoff, `redelivery-delay`, `max-delivery-attempts`, and DLQ.
6. Apache ActiveMQ Artemis — [High Availability and Failover](https://artemis.apache.org/components/artemis/documentation/latest/ha): impact of failover on transactions and commit outcomes.

> **Remember for correct coding:** Choose the session mode when creating the Session/JMSContext. `AUTO_ACKNOWLEDGE` can acknowledge before business logic after synchronous receive; `CLIENT_ACKNOWLEDGE` acknowledges **the entire Session**, not just one individual message; `DUPS_OK_ACKNOWLEDGE` can deliver duplicates; and `SESSION_TRANSACTED` uses `commit()/rollback()` to confirm/cancel **a JMS unit of work**. External DB/system changes still require idempotency and separate recovery design.
