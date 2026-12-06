# Synchronous Send and Receive with the Traditional JMS API

> **Chapter:** JMS Programming  
> **Scope:** Using `ConnectionFactory`, `Connection`, `Session`, `MessageProducer`, and `MessageConsumer` to send/receive messages with the classic JMS API on Apache ActiveMQ Artemis; comparing with ActiveMQ Classic where needed. Exercises use **Jakarta Messaging** (`jakarta.jms`) while keeping the **traditional JMS** programming model, without `JMSContext` or `JMSProducer`.

## 1. What do the two "synchronous" operations mean?

Suppose the Order Service sends an `OrderCreated` message to queue `lab.sync.orders`. Another worker reads the message, records the order, and acknowledges it to the broker. When using the traditional JMS API, we typically write:

```java
producer.send(message);           // Synchronous API send call.
Message message = consumer.receive(5000L);  // Wait up to 5 seconds to receive.
```

**Synchronous receive** means **the Java thread calling `receive(...)` blocks/waits** until a matching message arrives, the timeout expires, or an error occurs. There is no `MessageListener` callback processing messages on a provider-invoked thread. This is the focus of this lesson.

**Synchronous send** means the application calls `MessageProducer.send(...)` and receives the result or exception on the same thread. However, when `send` returns depends on client settings and the provider's send-acknowledgment options. It **does not prove** the consumer has read it, processed the business logic, committed to a database, or that the broker can recover the message after every type of failure.

```mermaid
sequenceDiagram
    participant O as Order Producer
    participant B as ActiveMQ Artemis
    participant W as Worker Consumer
    O->>B: producer.send(OrderCreated)
    B-->>O: send() completes per client/provider semantics
    W->>B: connection.start(); consumer.receive(5000)
    alt Message available within wait window
        B-->>W: Message
        W->>W: Read and process
        W->>B: Ack/commit per session mode
    else 5000 ms elapsed
        B-->>W: null
    end
```

In an asynchronous system, both ends **still operate independently in time** even though the code calling `send` and `receive` is synchronous. The producer does not need to wait for the worker to be running; the message can be stored on the broker and the worker can start later. Do not confuse "synchronous receive API" with a producer directly calling a consumer function.

**Expected outcome:** after this lesson, you should be able to run a Java producer and consumer in **two separate processes**, explain accurately why `Connection.start()` is required, when `receive` returns `null`, when a message is acknowledged, and how to switch acknowledgment/transaction modes to avoid losing in-progress work.

## 2. Specific role of each object in the traditional API

The initialization chain typically looks like:

```text
ConnectionFactory (provider-specific configuration)
    └── Connection (logical connection to the provider)
          └── Session (send/receive, ack, transaction context)
                ├── Destination (Queue or Topic)
                ├── MessageProducer → send(...)
                └── MessageConsumer → receive(...)
```

| Component | Proper responsibility | Common mistake |
|---|---|---|
| `ConnectionFactory` | Configures endpoint, creates `Connection`; standard JMS interface, concrete class depends on provider | Thinking the standard factory auto-detects OpenWire/Artemis Core without a client library |
| `Connection` | Establishes logical connection, `start()`/`stop()` controls delivery to consumers, `close()` releases resources | Forgetting `start()` and waiting until `receive` times out |
| `Session` | Creates destinations, producers, consumers, messages; manages ack/transactions and operation ordering within the session | Sharing one `Session` across multiple Java threads for concurrent send/receive |
| `Queue` / `Topic` | Destination object referenced by producer/consumer | Assuming `session.createQueue(name)` guarantees the queue was provisioned on the broker |
| `MessageProducer` | `send(...)` and delivery mode, priority, TTL options | Equating a successful `send` with committed consumer business processing |
| `MessageConsumer` | `receive()`, `receive(timeout)`, `receiveNoWait()`, or async listener | Calling blocking receive directly inside an HTTP request thread with no time bound |
| `Message` / `TextMessage` | Payload, headers, and typed properties | Using a selector on a JSON field in the body without setting a message property |

**Resource lifecycle flow:**

1. Select the JMS/Jakarta client matching the broker.
2. Create a `Connection` from `ConnectionFactory` with credentials.
3. Create a `Session`, choosing transaction and acknowledgment mode.
4. Create the `Queue` and producer/consumer from the session.
5. For a **consumer**, call `connection.start()` before waiting to receive.
6. Send or receive, handle errors, and acknowledge messages per session mode.
7. Close consumer/producer, session, and connection when done.

One `Connection` can hold multiple sessions, yet **`Session` is a single-threaded processing context** and must not be used concurrently from multiple threads. For competing workers reading one queue, typically create **a dedicated session/consumer per worker**; depending on load requirements and connection pool configuration, they can use separate connections or separate sessions on a managed connection.

### 2.1. Traditional JMS and the simplified API are not two protocols

Both code snippets below use JMS concepts, with different programming APIs:

```java
// Traditional API (focus of this lesson): Connection + Session
Connection connection = factory.createConnection(user, password);
Session session = connection.createSession(
        false, Session.AUTO_ACKNOWLEDGE);

// Simplified API, introduced in JMS 2.0:
// JMSContext context = factory.createContext(user, password);
```

With **Jakarta Messaging 3.x**, interfaces live in package `jakarta.jms`. With older **JMS 1.1/JMS 2.0** stacks, code typically imports `javax.jms`. Switching namespaces must match the corresponding dependency/client; you cannot take a class implementing only `javax.jms.ConnectionFactory` and assign it directly to `jakarta.jms.ConnectionFactory`.

## 3. Preparing Artemis and Maven to run the example

The exercise uses:

- JDK 17 and Maven.
- A running Apache ActiveMQ **Artemis** broker accepting native client connections on an endpoint such as `tcp://localhost:61616`.
- An account permitted to send/receive messages on queue `lab.sync.orders`; password supplied via environment variable.
- `ANYCAST` queue configuration for competing consumers taking individual messages.

If the broker does not enable auto-create destinations, place **a pre-existing queue** inside the `<addresses>` section of `broker.xml`:

```xml
<address name="lab.sync.orders">
    <anycast>
        <queue name="lab.sync.orders"/>
    </anycast>
</address>
```

This is a **configuration snippet inside `<addresses>`**, not a complete `broker.xml` file. If your instance already has an `<addresses>` element, add this `<address>` inside it without creating a duplicate wrapper. Reload/restart the broker per your version's deployment procedure and confirm the queue appears in the management console.

`session.createQueue("lab.sync.orders")` creates a **client-side JMS Queue object**; whether Artemis auto-creates the address/queue depends on auto-create settings and user permissions. If the queue does not exist and auto-creation is disallowed, producer/consumer may fail or miss messages as expected.

### 3.1. Complete `pom.xml`

Use an Artemis client version tested with your broker. This example pins `2.38.0` for the lab and uses `artemis-jakarta-client` to import `jakarta.jms`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>lab.messaging</groupId>
    <artifactId>jms-sync-traditional-lab</artifactId>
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

**Distinguish clearly:** `artemis-jakarta-client` is the Java library for the Artemis broker. The application API is `jakarta.jms`, while native client communication typically uses **Artemis Core** over the configured TCP endpoint. Running `mvn compile` compiles the Java client; it does **not** start the broker.

## 4. Complete synchronous producer/consumer program

Create `src/main/java/TraditionalJmsSyncLab.java`. The program accepts two modes—`send <orderId>` and `receive [timeoutMs]`—using the traditional JMS interfaces, attaches properties to identify orders, and prints information for verification.

```java
import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.MessageConsumer;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class TraditionalJmsSyncLab {
    private static final String QUEUE_NAME = "lab.sync.orders";

    private static String optionalEnv(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank() ? fallback : value;
    }

    public static void main(String[] args) throws Exception {
        if (args.length < 1 || args.length > 2) {
            throw new IllegalArgumentException(
                    "Usage: send <orderId> | receive [timeoutMs]");
        }

        String mode = args[0];
        if ("send".equals(mode) && args.length != 2) {
            throw new IllegalArgumentException("Usage: send <orderId>");
        }
        if (!"send".equals(mode) && !"receive".equals(mode)) {
            throw new IllegalArgumentException(
                    "Unknown mode. Use send or receive");
        }

        long timeoutMs = 5000L;
        if ("receive".equals(mode) && args.length == 2) {
            timeoutMs = Long.parseLong(args[1]);
            if (timeoutMs <= 0L || timeoutMs > 60000L) {
                throw new IllegalArgumentException(
                        "timeoutMs must be in 1..60000");
            }
        }

        String url = optionalEnv(
                "BROKER_URL", "tcp://localhost:61616");
        String user = optionalEnv("BROKER_USER", "lab");
        String password = System.getenv("BROKER_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Set BROKER_PASSWORD");
        }

        // Concrete factory is the Artemis client; remaining variables use JMS API.
        ConnectionFactory factory = new ActiveMQConnectionFactory(url);
        Connection connection = factory.createConnection(user, password);
        try {
            // false: non-transacted session.
            // AUTO_ACKNOWLEDGE: provider auto-acks after successful receive.
            Session session = connection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            try {
                Queue queue = session.createQueue(QUEUE_NAME);

                if ("send".equals(mode)) {
                    sendOrder(session, queue, args[1]);
                } else {
                    receiveOrder(connection, session, queue, timeoutMs);
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }

    private static void sendOrder(Session session, Queue queue,
                                  String orderId) throws JMSException {
        MessageProducer producer = session.createProducer(queue);
        try {
            producer.setDeliveryMode(DeliveryMode.PERSISTENT);
            // TTL = 0: no expiration requested by producer.
            producer.setTimeToLive(0L);

            TextMessage message = session.createTextMessage(
                    "OrderCreated:" + orderId);
            message.setStringProperty("eventType", "OrderCreated");
            message.setStringProperty("orderId", orderId);

            producer.send(message);
            System.out.printf(
                    "SENT orderId=%s messageId=%s%n",
                    orderId, message.getJMSMessageID());
        } finally {
            producer.close();
        }
    }

    private static void receiveOrder(Connection connection, Session session,
                                     Queue queue, long timeoutMs)
            throws JMSException {
        MessageConsumer consumer = session.createConsumer(queue);
        try {
            // Required before allowing message reception.
            connection.start();
            long started = System.nanoTime();
            System.out.println("WAITING timeoutMs=" + timeoutMs);

            Message message = consumer.receive(timeoutMs);
            long waitedMs =
                    (System.nanoTime() - started) / 1_000_000L;

            if (message == null) {
                System.out.printf(
                        "TIMEOUT waitedMs=%d (no message)%n",
                        waitedMs);
                return;
            }

            if (!(message instanceof TextMessage)) {
                System.out.println("RECEIVED non-TextMessage:"
                        + message.getClass().getName());
                return;
            }

            TextMessage text = (TextMessage) message;
            System.out.printf(
                    "RECEIVED orderId=%s messageId=%s "
                    + "redelivered=%s waitedMs=%d body=%s%n",
                    message.getStringProperty("orderId"),
                    message.getJMSMessageID(),
                    message.getJMSRedelivered(),
                    waitedMs,
                    text.getText());
            // AUTO_ACKNOWLEDGE: do not call message.acknowledge().
        } finally {
            consumer.close();
        }
    }
}
```

**Why does the code use `try/finally` instead of omitting `close()`?** The example models the exact resource lifecycle of the traditional API, working even if `send` or `receive` throws `JMSException`. Newer JMS/Jakarta APIs add `AutoCloseable` convenience, yet understanding `close()` remains essential for older codebases. In long-running programs, create resources at startup and manage pooling via a framework rather than opening a new connection per message.

### 4.1. What to observe in the source

**Send path:**

```java
Session session = connection.createSession(
        false, Session.AUTO_ACKNOWLEDGE);
Queue queue = session.createQueue("lab.sync.orders");
MessageProducer producer = session.createProducer(queue);
producer.setDeliveryMode(DeliveryMode.PERSISTENT);
producer.send(session.createTextMessage("OrderCreated:O-1001"));
```

A producer **does not need `connection.start()`** to send messages. `start()` controls message delivery to the connection's consumers. For a send-only path, after `producer.send(...)` the application should close resources at the appropriate point.

**Receive path:**

```java
MessageConsumer consumer = session.createConsumer(queue);
connection.start();
Message message = consumer.receive(5000L);
if (message == null) {
    // No message within the wait window.
} else {
    // Message received; AUTO_ACKNOWLEDGE has its own semantics.
}
```

Creating `MessageConsumer` before or after `connection.start()` can both be valid; what matters is that delivery on the connection is enabled before waiting to receive. When no message is in the queue yet, `receive` blocks the **calling thread**, not the JVM or the broker.

## 5. Running two processes to observe synchronous waiting

Set environment variables in **each terminal** running Maven. On Bash/WSL:

```bash
export BROKER_URL='tcp://localhost:61616'
export BROKER_USER='lab'
export BROKER_PASSWORD='replace-with-your-lab-password'
```

On PowerShell:

```powershell
$env:BROKER_URL = 'tcp://localhost:61616'
$env:BROKER_USER = 'lab'
$env:BROKER_PASSWORD = 'replace-with-your-lab-password'
```

### Experiment A — Receive first, send second

1. Ensure queue `lab.sync.orders` has no old test messages; purge only the lab queue if needed and permitted.
2. Open **Terminal A**, run the consumer with a 15-second wait timeout.
3. Within those 15 seconds, open **Terminal B**, run the producer with a specific order ID.
4. Observe Terminal A exit the wait state and print the exact order ID and message ID. If sent after 15 seconds, the consumer has already returned `TIMEOUT` and the producer still puts the message in the queue for a future receive.

Terminal A:

```bash
mvn -q compile exec:java -Dexec.mainClass=TraditionalJmsSyncLab -Dexec.args="receive 15000"
```

Terminal B, run while A is on the `WAITING` line:

```bash
mvn -q compile exec:java -Dexec.mainClass=TraditionalJmsSyncLab -Dexec.args="send O-1001"
```

**Illustrative** sample output, not fixed numbers:

```text
# Terminal B
SENT orderId=O-1001 messageId=ID:...

# Terminal A
WAITING timeoutMs=15000
RECEIVED orderId=O-1001 messageId=ID:... redelivered=false waitedMs=... body=OrderCreated:O-1001
```

Both printed `messageId` values let you verify the consumer received **the exact message sent**. With a single message and no competing consumers, they match; in real systems, also use `orderId` or a business event ID for correlation.

### Experiment B — Wait until timeout

With an empty queue and no producer, run:

```bash
mvn -q compile exec:java -Dexec.mainClass=TraditionalJmsSyncLab -Dexec.args="receive 2000"
```

Expected: `TIMEOUT waitedMs=...` and **no message is acknowledged or deleted merely because of a timeout**. Measured wait times may vary slightly due to JVM scheduling, network, and overhead.

### Experiment C — Send first, receive second

Run the producer first and let it exit. Then run the consumer afterward:

```bash
mvn -q compile exec:java -Dexec.mainClass=TraditionalJmsSyncLab -Dexec.args="send O-1002"
mvn -q compile exec:java -Dexec.mainClass=TraditionalJmsSyncLab -Dexec.args="receive 5000"
```

If the broker retains the queue and the message has not been ACKed by another consumer or expired, the consumer receives `O-1002` even though the producer already exited. This verifies **temporal decoupling between the two services** while each Java API call remains synchronous.

## 6. Three `receive` variants and timeouts

| Call | How long does it wait? | When no message exists | When suitable |
|---|---|---|---|
| `consumer.receive()` | Waits indefinitely until a message arrives or an interrupt/error occurs | Never returns on timeout | Dedicated worker with an explicit shutdown mechanism |
| `consumer.receive(5000L)` | Waits up to ~5 seconds | Returns `null` on timeout | Timed poll, processing loop checking stop signals |
| `consumer.receive(0L)` | **Waits indefinitely**, equivalent to no timeout | Never times out | Understand clearly to avoid accidentally hanging a thread |
| `consumer.receiveNoWait()` | Does not wait | Returns `null` immediately if no message is ready | Non-blocking queue check, quick probe |

**Never use `receive(0)` to mean "do not wait."** This is a very common design bug. For non-blocking checks, use `receiveNoWait()`.

A JMS receive timeout is **not** an overall timeout for executing business logic after receiving. If `receive(5000)` returns after 300 ms and database processing takes 30 seconds, total method duration still exceeds 30 seconds. Nor does it replace connection-open, reconnect, DNS, or client failover timeouts.

### 6.1. Designing a polling worker loop with an exit point

Example snippet inside an already created session/consumer with `connection.start()` called:

An easily controlled option is an `AtomicBoolean` flag held by the worker's lifecycle manager and passed into the processing loop. Below is code inside a worker that owns `consumer`, where `processBusinessMessage` is implemented by the application:

```java
import java.util.concurrent.atomic.AtomicBoolean;

AtomicBoolean running = new AtomicBoolean(true); // Managed by lifecycle manager.
while (running.get()) {
    Message message = consumer.receive(1000L);
    if (message != null) {
        processBusinessMessage(message);
    }
}
```

When stopping the worker, the lifecycle manager sets `running.set(false)`, waits for the `receive(1000)` iteration to finish, and then closes consumer/session/connection. Never close or use the same `Session` concurrently from multiple threads arbitrarily; shutdown orchestration must respect library/provider lifecycle and thread ownership. In real applications, combine finite timeouts, cancellation, and monitoring rather than infinite polling without an exit condition.

### 6.2. Message selectors with synchronous receive

The traditional API provides the `session.createConsumer(destination, selector)` overload:

```java
MessageConsumer consumer = session.createConsumer(
        queue, "eventType = 'OrderCreated'");
connection.start();
Message message = consumer.receive(5000L);
```

A selector matches **message headers/properties**, and does not parse a JSON body. Our producer called `setStringProperty("eventType", "OrderCreated")`, so the selector above has matching metadata. If the selector does not match, the consumer may return `null` even while the queue contains other types of messages. Never conclude a queue is empty solely from `receive(timeout) == null` on a consumer with a selector.

## 7. AUTO_ACKNOWLEDGE: synchronous receive does not mean business processing succeeded

In the first program, we created the session with:

```java
Session session = connection.createSession(
        false, Session.AUTO_ACKNOWLEDGE);
```

With **synchronous `receive`** and `AUTO_ACKNOWLEDGE`, the JMS provider can treat the message as acknowledged as soon as **the receive call returns successfully**. If business logic runs *after* `receive`, the message may already be acked **before the database commits**.

```text
consumer.receive() returns Message
    ↓ provider auto-acks per session semantics
application writes order to database
    ↓ JVM dies before write completes
broker may not redeliver already-acked message
```

This is the core risk: naive `receive()` → `process()` code **does not guarantee at-least-once processing at the business layer**. If the task is sending test logs or regenerable data, `AUTO_ACKNOWLEDGE` can be enough. If business logic must succeed before acking, consider `CLIENT_ACKNOWLEDGE` or a **transacted session**.

### 7.1. CLIENT_ACKNOWLEDGE: explicit ack after processing

Change session creation mode:

```java
Session session = connection.createSession(
        false, Session.CLIENT_ACKNOWLEDGE);
MessageConsumer consumer = session.createConsumer(queue);
connection.start();

Message message = consumer.receive(5000L);
if (message != null) {
    try {
        processBusinessMessage(message); // Your business method.
        message.acknowledge();           // Only after processing succeeds.
    } catch (Exception ex) {
        session.recover(); // Non-transacted: request appropriate redelivery.
        throw ex;
    }
}
```

This snippet is a **replacement fragment inside a managed connection/session lifecycle**, not a standalone Java class; close consumer/session/connection in matching `finally` blocks. `Session.recover()` is for **non-transacted sessions**; never call it in place of `rollback()` on a transacted session.

**Very important point:** in a `CLIENT_ACKNOWLEDGE` session, `message.acknowledge()` acknowledges **all messages consumed by that session awaiting acknowledgment**, not just the single message reference you hold. For clean boundaries, receive and process one message at a time in the session, or use a transacted session with carefully designed commit boundaries.

A common failure mode: code receives 10 messages on one session, processes the first message, and calls `acknowledge()`; that call can ack messages received earlier whose processing has not finished yet. Therefore, if batching, treat the whole batch as one unit with matching error handling.

### 7.2. Is DUPS_OK_ACKNOWLEDGE suitable for critical business flows?

`Session.DUPS_OK_ACKNOWLEDGE` allows the provider to **defer acknowledgment** for performance while accepting the risk of **duplicate delivery**. It does not replace transactions or idempotency. For order data needing strict completion control, prefer a clearer ack policy.

## 8. SESSION_TRANSACTED: receive, process, then commit/rollback

A verifiable practice is using a transacted session:

```java
Session session = connection.createSession(
        true, Session.SESSION_TRANSACTED);
```

When `transacted=true`, the standard ack mode parameter is no longer the primary ack mechanism; **`session.commit()`** confirms JMS operations in the transaction, and **`session.rollback()`** aborts the transaction and restores receive state appropriately so the broker can redeliver.

### 8.1. Transacted consumer (flow-complete snippet)

```java
Session session = connection.createSession(
        true, Session.SESSION_TRANSACTED);
try {
    Queue queue = session.createQueue("lab.sync.orders");
    MessageConsumer consumer = session.createConsumer(queue);
    try {
        connection.start();
        Message message = consumer.receive(5000L);
        if (message == null) {
            System.out.println("TIMEOUT");
        } else {
            try {
                String orderId = message.getStringProperty("orderId");
                processOrderIdempotently(orderId); // App business method.
                session.commit();                   // Ack JMS transaction.
                System.out.println("COMMITTED " + orderId);
            } catch (Exception ex) {
                session.rollback();
                System.err.println("ROLLED_BACK: " + ex.getMessage());
                throw ex;
            }
        }
    } finally {
        consumer.close();
    }
} finally {
    session.close();
}
```

`processOrderIdempotently` must be implemented to prevent duplicate side effects (for example, a unique constraint on `orderId`). The snippet above illustrates logic placed **inside a connection-managed block**; it does not imply the JMS transaction wraps a separate database.

If the consumer writes to the database successfully and the JVM dies **before** `session.commit()`, the broker may redeliver the message after reconnect. Without idempotency, the consumer could create a duplicate order/payment. The practical target is usually **at-least-once delivery plus idempotent business processing**, rather than claiming end-to-end exactly-once from a JMS transaction alone.

### 8.2. Transacted producer: `send` is not enough without `commit`

```java
Session session = connection.createSession(
        true, Session.SESSION_TRANSACTED);
try {
    Queue queue = session.createQueue("lab.sync.orders");
    MessageProducer producer = session.createProducer(queue);
    try {
        producer.setDeliveryMode(DeliveryMode.PERSISTENT);
        TextMessage message = session.createTextMessage("OrderCreated:O-2001");
        message.setStringProperty("orderId", "O-2001");
        producer.send(message);

        // Before commit: JMS transaction is not confirmed complete yet.
        session.commit();
    } catch (JMSException ex) {
        session.rollback();
        throw ex;
    } finally {
        producer.close();
    }
} finally {
    session.close();
}
```

In a transacted session, sends take effect at `commit()`; a `rollback()` leaves no committed message in the queue. Do not confuse `DeliveryMode.PERSISTENT` with "auto-commit." Persistence expresses storage expectations once a valid message is accepted by the broker; **transaction** governs completing a group of send/receive operations.

### 8.3. Three guarantee layers to keep separate

| Layer | Guarantee/policy in view | What must **not** be inferred |
|---|---|---|
| Sending to broker | `send`, TTL, persistent delivery, producer transaction `commit` | That the consumer has executed business logic |
| Receiving and confirming | `receive`, ack, `commit`/`rollback`, redelivery, and DLQ | That the consumer's database commits atomically with JMS |
| Off-broker business logic | Database transaction, unique key, inbox/outbox, idempotency | That the broker will prevent all duplicate application runs |

For a synchronous consumer, choosing among AUTO_ACK, CLIENT_ACK, and SESSION_TRANSACTED must follow **the business success milestone**, not Java syntax preferences.

## 9. Differences between queue and topic with synchronous receive

The `connection.start(); consumer.receive(timeout)` pattern also works for a `Topic`:

```java
Topic topic = session.createTopic("orders.events");
MessageConsumer consumer = session.createConsumer(topic);
connection.start();
Message message = consumer.receive(5000L);
```

However, for a **non-durable topic subscriber**, messages published while the subscriber does not exist or is offline are normally **not retained individually** by the broker for that subscriber. With a queue, messages can wait for another consumer or a later reconnect if not yet acked/expired. Thus a "send first, receive later" demo with a non-durable topic **does not behave like** the queue demo in section 5.

If a topic subscriber needs events published while offline, use a **durable subscription** with a stable identity and appropriate persistence settings. Durable client IDs/subscription names have their own rules; for this lesson, simply remember that **blocking receive does not create durability**.

When two consumers read **the same queue**, they **compete** for each message. With two independent non-durable subscribers on the same topic while online, each subscription can receive a copy of the event. Therefore, understanding the destination type is essential to explain `receive(...)` results.

## 10. Connection management, shutdown, and errors with synchronous APIs

### 10.1. `Connection.start()` and `stop()`

| Call | Actual effect |
|---|---|
| `createConnection(...)` | Creates logical connection; does not yet start delivering messages to consumers as a started connection does |
| `connection.start()` | Enables message delivery to the connection's consumers; idempotent if already started |
| `connection.stop()` | Pauses delivery to the connection's consumers; does not delete queues or messages |
| `connection.close()` | Closes connection, sessions, and related resources per provider; does not replace `unsubscribe` on durable subscriptions |

In traditional JMS, **`Connection.start()` does not mean opening a TCP socket for the first time**: the factory may already have opened network resources during connection creation. The effect to remember in code is **allowing messages to be delivered to consumers**. Producers can still send while the connection has not called `start`.

If the application closes resources with incomplete transactions, verify rollback/recovery policies and message states per broker/client. Never use "closing the connection to commit," nor rely on `stop()` as a completion confirmation mechanism.

### 10.2. Blocking receive and shutdown handling

A worker running unbounded `receive()` can be hard to stop cleanly without a lifecycle mechanism. Use `receive(1000)` or a bounded timeout when the worker needs to check stop flags; shorten the timeout for faster shutdown, while avoiding tight `receiveNoWait()` loops that spike CPU.

`Session` and consumers **must not be used arbitrarily across threads**. Never let one thread call `session.close()` while another calls `session.commit()` without an explicit stop protocol. Nor should an HTTP request executing on a request thread pool call unbounded `receive()`, as requests can block indefinitely and exhaust the thread pool.

### 10.3. Distinguishing receive timeouts from connection errors

**`receive(timeout) == null`** only states that within the current wait window, the consumer **was not given a message**. It does not assert the broker has no messages: messages could be in another queue, filtered out by a selector, currently delivering to another consumer, expired, or moved to DLQ.

If the broker is unreachable, authentication fails, or transport breaks, JMS calls can throw **`JMSException`**. That is an error distinct from a `null` timeout. Never convert every `JMSException` into an "empty queue" result; doing so hides outages.

You can register an `ExceptionListener` on the connection to observe some asynchronous connection errors:

```java
connection.setExceptionListener(exception ->
        System.err.println("ASYNC JMS ERROR: " + exception.getMessage()));
```

An error listener **does not replace** `try/catch` around `send`, `receive`, or `commit`. Since the callback runs on a provider thread, avoid accessing non-thread-safe sessions/consumers from it; signal the lifecycle manager to handle connection recovery.

### 10.4. Choosing the right number of connections/sessions

In production applications, creating a new `Connection` and `Session` for **every message** typically incurs heavy setup and authentication overhead. Reuse resources safely, use framework-managed connection/session pooling, or let each worker own its own session. Conversely, **sharing one session across multiple requests/threads** is a broken design because sessions are not thread-safe.

For ActiveMQ Artemis, reconnect/failover, heartbeats, TLS, durable persistence, paging, address security, and broker HA are additional configuration decisions. These features do not alter the core semantics of `receive(timeout)` or ack/transactions; they determine how the program recovers under real-world failures.

## 11. When replacing Artemis with ActiveMQ Classic

The programming model of this lesson still uses the traditional APIs: `ConnectionFactory` → `Connection` → `Session` → `MessageProducer/MessageConsumer` → `send/receive`. What changes are **client library/namespace, URI, and broker configuration**, not just the port number.

| Factor | Artemis example | ActiveMQ Classic example |
|---|---|---|
| Broker | Apache ActiveMQ Artemis | Apache ActiveMQ Classic |
| Typical factory class | `org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory` | `org.apache.activemq.ActiveMQConnectionFactory` |
| API imports in this lesson | `jakarta.jms.*` | Commonly `javax.jms.*` with older JMS Classic clients |
| Common native protocol | Artemis Core | OpenWire |
| Example URL | `tcp://localhost:61616` per configured acceptor | `tcp://localhost:61616` per configured transport connector |
| Queue provisioning | Artemis address/anycast queue and auto-create policy | Destination policy/auto-create and Classic broker configuration |

**Sharing the same URL `tcp://localhost:61616` does not make two clients compatible.** Both sides must speak a wire protocol accepted by the broker; Artemis's client class differs from Classic's client class. If using Classic with `javax.jms`, update all imports and dependencies accordingly. Never mix `artemis-jakarta-client` with `javax.jms` APIs merely because both are called JMS.

During migration, also verify persistence, session acknowledgments, transactions, redelivery policies, DLQ, selectors, and broker security. A message being retried or expired due to broker configuration can produce different lab results even when Java's `receive(...)` call looks identical.

## 12. Failure scenarios and systematic troubleshooting

| Symptom | Common cause | Verification / fix |
|---|---|---|
| `receive(5000)` always returns `null` | Missing `connection.start()`; wrong queue; producer sent to another address; selector mismatch; taken by another consumer | Check start, queue/address name, selector, consumer count, and ready/delivering |
| `receive()` hangs indefinitely | Using non-timeout overload or `receive(0)`; queue has no messages | Use bounded timeouts and shutdown mechanism |
| Producer prints `SENT` yet queue is empty | Consumer acked fast; queue not provisioned; TTL expiry; different route; send failed with swallowed error | Pause consumers, check messages added/acked, queue bindings, and logs |
| Message re-read after worker crash | Uncommitted/un-acked, broker redelivered | Check session mode, transactions, and idempotency |
| No redelivery despite database failure | `AUTO_ACKNOWLEDGE` confirmed upon successful `receive` before business logic | Switch to CLIENT_ACK or transacted session when needed |
| `message.acknowledge()` clears multiple messages | `CLIENT_ACKNOWLEDGE` confirms all messages consumed by the session | Review session/batch boundaries, split sessions, or use transactions |
| `send()` returned yet message missing after restart | Uncommitted producer transaction; non-persistent; persistence/volume setup; already acked/expired | Check producer transaction, delivery mode, storage, TTL, and shutdown |
| `JMSException` when connecting | Wrong credentials, broker down, mismatched endpoint or protocol | Check logs, URL/acceptor, TLS, and user permissions; do not treat as receive timeout |
| Two workers receive the same `orderId` over time | Redelivery after rollback/crash or duplicate producer send | Compare `JMSMessageID`, business ID, `JMSRedelivered`, and enforce idempotent handling |
| Low processing throughput | Opening a new connection per message; single-threaded synchronous worker; slow database | Reuse resources, scale independent workers/sessions, measure latency and backlog |

### 12.1. Minimum observation set for the lab

In the broker management console, inspect queue `lab.sync.orders`:

- **Message count/ready:** messages waiting for a consumer.
- **Delivering count:** messages dispatched whose acknowledgment/transaction is still incomplete, depending on broker state.
- **Consumer count:** consumers attached to the queue.
- **Messages added/acknowledged:** distinguish producer not sending, consumer draining too fast, or messages being retried.
- **DLQ/expiry:** where messages move after failures or TTL expiration per policy.

When debugging, log **`orderId` and `JMSMessageID`** on both sides. To capture queue depth before consumption, stop consumers or use a non-acking message browser supported by the broker; running `receive` under AUTO_ACK just to "print and inspect" already removes messages from the queue.

## 13. Practice exercises and verification criteria

**Exercise 1 — Comparing blocking and timeout.** Start with an empty queue. Run `receive 5000` without sending anything; measure time until `null` returns. Then run `receive 15000` and send `O-3001` after the consumer begins waiting. Explain why the two runs behave differently.

**Exercise 2 — Missing `Connection.start()`.** In a separate lab branch, temporarily remove `connection.start()` in the consumer and run `receive(2000)` while the queue holds a message. Observe the behavior; re-enable `start()`, receive, and verify the matching message ID. Never purge the queue to "fix" a missing start.

**Exercise 3 — Replacing AUTO_ACK with CLIENT_ACK.** Create a `CLIENT_ACK` session and call `acknowledge()` only after simulated processing succeeds. For a simulated failure, call `session.recover()` and observe `JMSRedelivered` and redelivery counts per broker policy.

**Exercise 4 — Transactions and rollback.** Using `SESSION_TRANSACTED`, send `O-3002` and roll back before committing; verify no message from that transaction exists. Resend and commit; have the consumer receive and roll back once, receive again, and finally commit. Explain why `send` does not equal commit and why redelivery is not a broker bug.

**Exercise 5 — Two competing consumers.** Run two `receive 15000` processes on **the same queue**, then send one message. Normally only **one** consumer receives the message while the other times out; repeat with multiple messages to observe distribution. Do not expect strictly equal round-robin balancing.

**Exercise 6 — Selector.** Change the consumer to `createConsumer(queue, "eventType = 'OrderCreated'")`. Send one message with property `eventType=OrderCancelled` (adding a send mode if needed) and one `OrderCreated` message. Verify the selector consumer receives only the matching type, then use an unfiltered consumer to inspect the remaining waiting message.

**Exercise 7 — Assessing business risk.** Draw timelines for two cases: (a) database commits then JMS commit fails, (b) AUTO_ACK delivers the message and the JVM dies before database commit. Identify how data can be duplicated or business effects lost, and propose suitable unique keys/idempotency.

### Self-check questions

1. Why does a producer not need `Connection.start()`, while a consumer does?
2. How does `receive(0)` differ from `receiveNoWait()`?
3. After `receive(timeout)` returns `null`, can you assert the queue is completely empty? Why or why not?
4. At what point does `AUTO_ACKNOWLEDGE` acknowledge during synchronous receive? What is the risk with database processing?
5. Does `CLIENT_ACKNOWLEDGE` acknowledge a single message or all unacknowledged messages received by the session?
6. How does `Session.rollback()` differ from `Session.recover()`?
7. Why are `DeliveryMode.PERSISTENT`, `session.commit()`, and idempotency three separate requirements?

**Lesson completion criteria:** you can run a Java producer and consumer in separate processes using `Connection`/`Session`/`MessageProducer`/`MessageConsumer`; demonstrate `receive` waiting then receiving or timing out; explain the meaning of `Connection.start()`; switch among AUTO_ACK, CLIENT_ACK, and SESSION_TRANSACTED; provide `orderId`/`JMSMessageID` correlation evidence; and inspect Artemis queue state to diagnose failures.
