# JMSContext, JMSProducer, JMSConsumer, and Checking Provider Support

> **Chapter:** JMS Programming  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — Apache ActiveMQ Classic and Artemis for asynchronous communication with queues, topics, routing, and JMS; Java producers/consumers, acknowledgment, transactions, redelivery, DLQ, security, and reliable operations.  
> **Focus:** The simplified API introduced in **JMS 2.0** (`JMSContext`, `JMSProducer`, `JMSConsumer`), its actual lifecycle and semantics, and how to verify whether a **specific provider/client version** genuinely supports each feature. Uses **Artemis 2.57.0 + Jakarta Messaging 3.x** as the primary runnable example, with controlled comparisons against ActiveMQ Classic 5.x/6.x.

## 1. Learning objectives and foundational questions

After this lesson, you will be able to:

1. Convert `Connection + Session + MessageProducer + MessageConsumer` code into `JMSContext + JMSProducer + JMSConsumer` while retaining full understanding of connections, sessions, and acknowledgments.
2. Pick the right session mode, close resources, handle `JMSRuntimeException`, and prevent `AUTO_ACKNOWLEDGE` from confirming messages too early.
3. Write producers/consumers using message properties, selectors, correlation IDs, TTL, persistent delivery, `CLIENT_ACKNOWLEDGE`, and `SESSION_TRANSACTED`.
4. Explain differences among `receive()`, `receiveBody()`, and `MessageListener`, plus thread-safety limits when using `JMSContext`.
5. Distinguish **API present on classpath**, **method implemented by provider**, and **end-to-end verified behavior**.
6. Read provider metadata, probe a feature on an isolated destination, and distinguish `UnsupportedOperationException` from timeouts, connection errors, and permission errors.
7. Choose matching Maven dependencies/namespaces for Artemis and Classic; recognize that several JMS 2.0/Jakarta Messaging features remain **incomplete** in certain ActiveMQ Classic releases.

**Problem statement:** A Java app needs to send `CreateInvoice` to a queue while a worker receives it, saves results, and ACKs. You want to streamline JMS code and prepare to move from ActiveMQ Classic to Artemis. `JMSContext` shortens the code, yet **does not automatically fix transaction boundaries, duplicate sends, missing ACLs, or provider differences**.

## 2. What does the simplified API replace?

JMS 1.1 typically uses:

```java
Connection connection = factory.createConnection();
Session session =
    connection.createSession(false, Session.AUTO_ACKNOWLEDGE);
Queue queue = session.createQueue("orders.incoming");
MessageProducer producer = session.createProducer(queue);
connection.start();
producer.send(session.createTextMessage("hello"));
// Afterward must close producer, session, connection in order.
```

JMS 2.0 introduces the simplified API:

```java
try (JMSContext context =
         factory.createContext(JMSContext.AUTO_ACKNOWLEDGE)) {
    Queue queue = context.createQueue("orders.incoming");
    context.createProducer().send(queue, "hello");
}
```

| Traditional JMS API | Simplified API | What must not be forgotten |
|---|---|---|
| `Connection` + `Session` | `JMSContext` | Connection and session **still exist semantically** |
| `session.createProducer(destination)` | `context.createProducer()` | `JMSProducer.send(destination, body/message)` accepts the destination on each send |
| `MessageProducer` | `JMSProducer` | Fluent setters for delivery mode, priority, TTL, properties, headers |
| `MessageConsumer` | `JMSConsumer` | Still governed by session mode, selectors, and destination type |
| `connection.start()` | Consumer is **auto-started** by default when created from context | Can call `setAutoStart(false)` before creating consumer |
| Checked `JMSException` on most calls | Unchecked `JMSRuntimeException` in simplified API | Never skip error handling just because exceptions are unchecked |
| Closing connection/session/consumer separately | `JMSContext.close()`, `JMSConsumer.close()` | `JMSContext` implements `AutoCloseable`; `JMSProducer` has **no `close()`** |

Lifecycle diagram:

```mermaid
flowchart TD
    CF["ConnectionFactory<br/>endpoint config + credentials"]
    CF -->|createContext(sessionMode)| CTX["JMSContext<br/>connection + session"]
    CTX -->|createProducer| P["JMSProducer<br/>configures send options"]
    CTX -->|createQueue / createTopic| D["Destination"]
    CTX -->|createConsumer / createDurableConsumer| C["JMSConsumer"]
    P -->|send destination| D
    D -->|broker dispatch| C
    C -->|receive or listener| APP["Business processing"]
    APP -->|acknowledge / commit / rollback| CTX
    CTX -->|close| END["Release resources"]
```

**Important:** `JMSContext` combines connection and session, yet **does not mean one instance can be used freely from multiple threads**. A JMS session is a sequential control zone; use **a dedicated context per worker/thread** for parallel processing, or let a framework manage concurrency.

### 2.1. When to create `JMSContext`?

In Java SE/CLI:

```java
// Default mode: AUTO_ACKNOWLEDGE.
try (JMSContext context = factory.createContext()) {
    // send/receive...
}

// Explicitly specify local JMS transaction mode.
try (JMSContext context =
         factory.createContext(JMSContext.SESSION_TRANSACTED)) {
    // send/receive...
    context.commit();
}
```

`ConnectionFactory` provides overloads `createContext()`, `createContext(int)`, `createContext(user, password)`, and `createContext(user, password, int)`. In Jakarta EE-managed applications, a `JMSContext` can be container-injected and closed; rules for local transactions and calling `close()` differ. Examples in this lesson use **application-managed `JMSContext` in Java SE**.

When a producer only sends, there is no need to create `JMSConsumer` or call `start()`. When creating a consumer, the context defaults to auto-starting the underlying connection to receive messages; if you need to set a client ID or prepare multiple consumers before starting, call `context.setAutoStart(false)` **before creating the consumer**, then call `context.start()` when ready.

## 3. Selecting Maven dependencies and namespaces matching the provider

**JMS 2.0** is the API generation that introduced the simplified API. **Jakarta Messaging 3.x** carries that forward while renaming the package from `javax.jms` to `jakarta.jms`. Changing the package does not automatically change the wire protocol.

| Provider/client | Typical dependency | Source namespace | Key takeaway |
|---|---|---|---|
| **Artemis 2.57.0, JMS 2.0** | `org.apache.artemis:artemis-jms-client:2.57.0` | `javax.jms` | For apps still using javax JMS |
| **Artemis 2.57.0, Jakarta Messaging 3.x** | `org.apache.artemis:artemis-jakarta-client:2.57.0` | `jakarta.jms` | **Used for main lab** |
| **ActiveMQ Classic 5.18+**, Classic client | `org.apache.activemq:activemq-client:5.19.x` | `javax.jms` | Simplified API **present**, several JMS 2.0 features still unsupported |
| **ActiveMQ Classic 6.4.x**, Classic client | `org.apache.activemq:activemq-client:6.4.0` | `jakarta.jms` | **Partial** Jakarta Messaging 3.1; must test features |
| Classic 5.18.x transitional | matching `activemq-client-jakarta` | `jakarta.jms` | For specific migrations; has embedded/VM limits |

**Never mix** `javax.jms.JMSContext` with `jakarta.jms.ConnectionFactory` or vice versa: despite identical interface names, they are **two distinct Java types**. With Artemis, the native client's `ActiveMQConnectionFactory` looks similar to Classic's class name yet lives in a different package:

```java
// Artemis native:
org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory

// Classic native OpenWire:
org.apache.activemq.ActiveMQConnectionFactory
```

Artemis 2.57.0 documentation explicitly lists both Maven coordinates `artemis-jms-client` and `artemis-jakarta-client`. Classic's JMS 2.0 support page notes `JMSContext`/`JMSProducer`/`JMSConsumer` exist starting in 5.18, yet **partial support** is not a promise that "every method works completely." See official links at the end.

### 3.1. Minimal Maven project for the Artemis/Jakarta lab

Use Java 17, Maven 3.9+, and an **Artemis 2.57.0** broker ready at `tcp://127.0.0.1:61616`. Broker credentials are passed via `BROKER_USER`/`BROKER_PASSWORD` environment variables. Permit the producer to send and consumer to receive on queue `lab.jms2.orders`; the anycast queue can be pre-created or auto-created per broker configuration.

Place in your test Maven project:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>demo.messaging</groupId>
  <artifactId>jms-simplified-api-lab</artifactId>
  <version>1.0-SNAPSHOT</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.apache.artemis</groupId>
      <artifactId>artemis-jakarta-client</artifactId>
      <version>2.57.0</version>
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

This is a client runtime dependency, **not** an embedded broker. To test Classic while keeping the simplified API, create a **separate project/JAR** with the Classic dependency and adjust namespaces and connection factory per the table above; never dump both client JARs and identically named APIs onto one classpath without an explicit isolation strategy.

## 4. Java lab: producer, browser, consumer, and session modes

The exercise uses **one program with multiple CLI modes**. Sends attach a distinct `orderId` for tracing, and `QueueBrowser` inspects messages **without consuming/acking**.

Create `src/main/java/demo/JmsApiLab.java`:

```java
package demo;

import jakarta.jms.ConnectionFactory;
import jakarta.jms.ConnectionMetaData;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSProducer;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.QueueBrowser;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.Enumeration;

public final class JmsApiLab {
    private static final String QUEUE_NAME = "lab.jms2.orders";

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            usage();
            return;
        }

        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = requiredEnv("BROKER_USER");
        String password = requiredEnv("BROKER_PASSWORD");

        ConnectionFactory factory =
                new ActiveMQConnectionFactory(url, user, password);

        switch (args[0]) {
            case "meta" -> metadata(factory);
            case "send" -> {
                if (args.length != 2) {
                    usage();
                    return;
                }
                send(factory, args[1]);
            }
            case "browse" -> browse(factory);
            case "client-ack" -> receive(factory, "client-ack");
            case "tx-commit" -> receive(factory, "tx-commit");
            case "tx-rollback" -> receive(factory, "tx-rollback");
            case "auto" -> autoReceive(factory);
            case "body" -> bodyReceive(factory);
            default -> usage();
        }
    }

    private static String requiredEnv(String name) {
        String result = System.getenv(name);
        if (result == null || result.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing environment variable: " + name);
        }
        return result;
    }

    private static Queue queue(JMSContext context) {
        return context.createQueue(QUEUE_NAME);
    }

    private static void metadata(ConnectionFactory factory)
            throws Exception {
        try (JMSContext context = factory.createContext()) {
            ConnectionMetaData metadata = context.getMetaData();
            System.out.println("provider="
                    + metadata.getJMSProviderName());
            System.out.println("providerVersion="
                    + metadata.getProviderVersion());
            System.out.println("jmsVersion="
                    + metadata.getJMSVersion());
            System.out.println("sessionMode="
                    + context.getSessionMode());
        }
    }

    private static void send(ConnectionFactory factory, String orderId)
            throws Exception {
        // A JMS transaction manages operations solely within the JMS session.
        try (JMSContext context =
                     factory.createContext(JMSContext.SESSION_TRANSACTED)) {
            Queue destination = queue(context);
            TextMessage message = context.createTextMessage(
                    "{\"type\":\"CreateInvoice\","
                    + "\"orderId\":\"" + orderId + "\"}");
            message.setStringProperty("idempotencyKey", orderId);

            JMSProducer producer = context.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .setTimeToLive(0L)
                    .setPriority(4)
                    .setProperty("kind", "invoice")
                    .setJMSCorrelationID("invoice-" + orderId);

            // If an error happens before commit, closing context rolls back.
            producer.send(destination, message);
            context.commit();

            System.out.println("SENT orderId=" + orderId);
            System.out.println("JMSMessageID="
                    + message.getJMSMessageID());
        }
    }

    private static void browse(ConnectionFactory factory)
            throws Exception {
        try (JMSContext context =
                     factory.createContext(JMSContext.AUTO_ACKNOWLEDGE)) {
            QueueBrowser browser = context.createBrowser(queue(context));
            try {
                Enumeration<?> enumeration = browser.getEnumeration();
                int count = 0;
                while (enumeration.hasMoreElements()) {
                    Message message = (Message) enumeration.nextElement();
                    System.out.println(
                            "QUEUED idempotencyKey="
                            + message.getStringProperty("idempotencyKey")
                            + ", messageId=" + message.getJMSMessageID());
                    count++;
                }
                System.out.println("BROWSED=" + count);
            } finally {
                browser.close();
            }
        }
    }

    private static void receive(ConnectionFactory factory, String mode)
            throws Exception {
        int sessionMode = mode.equals("client-ack")
                ? JMSContext.CLIENT_ACKNOWLEDGE
                : JMSContext.SESSION_TRANSACTED;

        try (JMSContext context = factory.createContext(sessionMode)) {
            Queue destination = queue(context);
            try (JMSConsumer consumer = context.createConsumer(
                    destination, "kind = 'invoice'")) {

                Message message = consumer.receive(5000L);
                if (message == null) {
                    System.out.println("NO_MESSAGE");
                    if (sessionMode == JMSContext.SESSION_TRANSACTED) {
                        context.rollback();
                    }
                    return;
                }

                System.out.println("RECEIVED idempotencyKey="
                        + message.getStringProperty("idempotencyKey")
                        + ", redelivered=" + message.getJMSRedelivered()
                        + ", correlationId="
                        + message.getJMSCorrelationID());

                if (mode.equals("tx-rollback")) {
                    context.rollback();
                    System.out.println("ROLLED_BACK");
                    return;
                }

                try {
                    // Demo: log only. Production must write DB
                    // and enforce idempotency before ack/commit.
                    System.out.println("PROCESSED");
                    if (mode.equals("client-ack")) {
                        context.acknowledge(); // Acks all consumed in session
                        System.out.println("ACKNOWLEDGED");
                    } else {
                        context.commit();
                        System.out.println("COMMITTED");
                    }
                } catch (RuntimeException failure) {
                    if (mode.equals("client-ack")) {
                        context.recover();
                    } else {
                        context.rollback();
                    }
                    throw failure;
                }
            }
        }
    }

    private static void autoReceive(ConnectionFactory factory)
            throws Exception {
        try (JMSContext context =
                     factory.createContext(JMSContext.AUTO_ACKNOWLEDGE);
             JMSConsumer consumer =
                     context.createConsumer(queue(context))) {
            Message message = consumer.receive(5000L);
            System.out.println(message == null
                    ? "NO_MESSAGE"
                    : "AUTO_ACK_RECEIVED " + message.getJMSMessageID());
            // In AUTO_ACKNOWLEDGE, receive() returning successfully
            // means the provider acked at the session level.
        }
    }

    private static void bodyReceive(ConnectionFactory factory) {
        try (JMSContext context = factory.createContext();
             JMSConsumer consumer =
                     context.createConsumer(queue(context))) {
            String body = consumer.receiveBody(String.class, 5000L);
            System.out.println(body == null ? "NO_MESSAGE" : body);
            // receiveBody does not expose headers/properties.
        }
    }

    private static void usage() {
        System.out.println("meta | send <orderId> | browse");
        System.out.println("client-ack | tx-commit | tx-rollback");
        System.out.println("auto | body");
    }
}
```

**Intentional design choices in the code:**

- `JMSProducer` is created from context and fluently chained; there is no `close()` because the simplified producer is a lightweight object managed by the context.
- `producer.send(destination, message)` sends to the destination passed on each call, whereas older `MessageProducer` typically binds a destination on creation.
- `context.commit()` after send marks the end of the **JMS local transaction**; it is not the business outcome "invoice issued."
- `browse` inspects without acking; run it before/after each step to see what happens.
- `receive` uses JMS selector `kind = 'invoice'`; if other non-matching messages sit in the queue, they are **not taken by this consumer** and stay waiting in the queue.
- `client-ack` and `tx-commit` read one message and ack/commit; easier to observe during testing.
- `tx-rollback` receives a message and rolls back so it can be redelivered per provider/broker policy.
- `auto` and `body` are intentionally isolated as comparison examples; **never use** those two modes for handlers with un-deduplicated side effects.
- JSON is built via string concatenation in the lab for simplified `orderId`s; production must use a proper serializer and validate payloads rather than concatenating untrusted inputs into JSON.

### 4.1. Step-by-step execution

Set environment variables in the lab shell. With Bash:

```bash
export BROKER_URL='tcp://127.0.0.1:61616'
export BROKER_USER='labuser'
export BROKER_PASSWORD='lab-only-password'
```

With PowerShell:

```powershell
$env:BROKER_URL = 'tcp://127.0.0.1:61616'
$env:BROKER_USER = 'labuser'
$env:BROKER_PASSWORD = 'lab-only-password'
```

Use your lab broker's actual account/connection details. Grant send/receive permissions on the queue; if address/queue auto-create is disabled, preconfigure an **anycast address + queue** for `lab.jms2.orders`.

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.JmsApiLab' '-Dexec.args=meta'

mvn -q compile exec:java '-Dexec.mainClass=demo.JmsApiLab' '-Dexec.args=send ord-101'

mvn -q compile exec:java '-Dexec.mainClass=demo.JmsApiLab' '-Dexec.args=browse'

mvn -q compile exec:java '-Dexec.mainClass=demo.JmsApiLab' '-Dexec.args=tx-rollback'

mvn -q compile exec:java '-Dexec.mainClass=demo.JmsApiLab' '-Dexec.args=browse'

mvn -q compile exec:java '-Dexec.mainClass=demo.JmsApiLab' '-Dexec.args=client-ack'

mvn -q compile exec:java '-Dexec.mainClass=demo.JmsApiLab' '-Dexec.args=browse'
```

With a fresh broker, initially empty queue, no other workers, and no long redelivery delay:

| Checkpoint | Expected |
|---|---|
| `meta` | Shows provider name, provider-reported JMS version, session mode |
| `send ord-101` | `SENT` and `JMSMessageID` |
| `browse` | Shows `idempotencyKey=ord-101` |
| `tx-rollback` | Receives, prints `ROLLED_BACK`; message returns to available state after any delay |
| `browse` after rollback | Message was not committed away; may be scheduled/redelivering depending on broker |
| `client-ack` | Receives, prints `ACKNOWLEDGED` once message is ready |
| Final `browse` | `ord-101` is gone after successful ack |

If `client-ack` returns `NO_MESSAGE` right after rollback, **do not conclude the message vanished**: it might be in a redelivery delay window, moved to DLQ per retry policy, or consumed by another worker. Check queue depth/delivering/scheduled, DLQ, and broker logs, then try again when ready.

### 4.2. Experiment showing why AUTO_ACKNOWLEDGE easily goes wrong

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.JmsApiLab' '-Dexec.args=send ord-auto-1'
mvn -q compile exec:java '-Dexec.mainClass=demo.JmsApiLab' '-Dexec.args=auto'
```

When `receive()` returns successfully in `AUTO_ACKNOWLEDGE` mode, ack has already happened on return. Suppose the app receives and then calls a REST API to issue an invoice; if the API fails or crashes **after** `receive()`, the broker may no longer hold the message for redelivery. **`AUTO_ACKNOWLEDGE` is unsuitable for flows requiring external side effects to finish before ack**, unless an independent recovery mechanism exists.

Common solutions: `CLIENT_ACKNOWLEDGE` for handlers with a clear single-message processing step, or `SESSION_TRANSACTED` when committing/rolling back JMS sends and receives. When writing SQL, add idempotency/inbox/outbox because local JMS transactions and SQL do not automatically form one atomic transaction.

## 5. JMSProducer: what do the options actually do?

`JMSProducer` is a builder-like API; each setter generally returns the producer itself for chaining:

```java
JMSProducer producer = context.createProducer()
    .setDeliveryMode(DeliveryMode.PERSISTENT)
    .setPriority(6)
    .setTimeToLive(60_000L)
    .setProperty("eventType", "InvoiceRequested")
    .setProperty("schemaVersion", 1)
    .setJMSCorrelationID("flow-101");

producer.send(queue, "payload");
```

| API | Meaning | Caution |
|---|---|---|
| `send(queue, "text")` | Provider builds `TextMessage` from `String` | Watch encoding/contract; avoid manual JSON concatenation |
| `send(queue, message)` | Sends prebuilt `Message`, preserving headers/properties as applicable | Never share the same message object across threads during async sends |
| `setDeliveryMode(PERSISTENT)` | Requests durable storage upon broker acceptance | Does not prevent duplicate sends or duplicate side effects |
| `setTimeToLive(ms)` | Message can expire after TTL; `0` usually means no producer-imposed expiry | TTL differs from delivery delay; expiry policy is broker-controlled |
| `setDeliveryDelay(ms)` | Deliverable no earlier than after delay | **Must verify provider support**; some Classic releases lack support |
| `setPriority(0..9)` | JMS priority level | Brokers may apply custom dispatch policies; does not guarantee global order |
| `setProperty(name, value)` | Message property for selectors/routing/tracing | Use valid types; reusing names across messages can override values |
| `setJMSCorrelationID(id)` | Header linking request/reply/tracing | Not a business idempotency key |
| `setJMSReplyTo(destination)` | Specifies reply destination | Requires ACLs and handling of timeouts/late replies |
| `setAsync(listener)` | Asynchronous send with callback | **Do not assume every provider implements it**; callback reflects only the JMS provider send outcome |

**A `JMSProducer` can be reused and retains settings across sends.** If one send sets `eventType=A` and the next send forgets to change it, message B can carry the wrong property. Create short-lived producers per send type or explicitly configure each time to avoid state leakage.

### 5.1. Delivery delay and TTL are not the same

Suppose you send at 10:00:00:

- `setDeliveryDelay(5000)`: message **cannot be delivered before** 10:00:05.
- `setTimeToLive(3000)`: message can **expire** around 10:00:03.
- Using both as above causes the message to expire **before it ever becomes eligible for delivery**.

Setting a delay greater than TTL makes sense only if you actually want the message never to reach consumers (rarely intended). On providers not supporting `setDeliveryDelay`, never assume delay works simply because the code compiles.

### 5.2. Asynchronous send does not mean "business finished processing"

JMS 2.0 defines `setAsync(CompletionListener)` so the provider reports the outcome of the **send** operation:

```java
import jakarta.jms.CompletionListener;
import jakarta.jms.Message;

// Illustrative fragment inside a Jakarta JMS program.
context.createProducer()
    .setAsync(new CompletionListener() {
        @Override
        public void onCompletion(Message message) {
            System.out.println("JMS send completed");
        }

        @Override
        public void onException(Message message, Exception error) {
            System.err.println("JMS send failed: " + error);
        }
    })
    .send(queue, "sample");
```

This callback **does not mean the consumer has finished processing**. Likewise, the callback must not reuse the same `JMSContext` in ways causing thread/commit/close conflicts. Some providers may not support `setAsync` despite having the `JMSProducer` interface: run a dedicated feature probe on a safe destination.

## 6. JMSConsumer: receive(), receiveBody(), and MessageListener

### 6.1. `receive(timeout)`: use when metadata and ack control are needed

```java
try (JMSConsumer consumer =
         context.createConsumer(queue, "kind = 'invoice'")) {
    Message message = consumer.receive(5000);
    if (message != null) {
        String id = message.getStringProperty("idempotencyKey");
        String correlation = message.getJMSCorrelationID();
        boolean redelivered = message.getJMSRedelivered();
        System.out.println(id + " " + correlation + " " + redelivered);
    }
}
```

`receive(5000)` returning `null` means no message arrived within the timeout—**not that the provider is unsupported**, nor that the queue does not exist. Using unbounded `receive()` can block the thread indefinitely; ensure a proper shutdown mechanism.

### 6.2. `receiveBody(String.class, timeout)`: concise yet drops headers

```java
try (JMSConsumer consumer = context.createConsumer(queue)) {
    String body = consumer.receiveBody(String.class, 5000);
    if (body == null) {
        System.out.println("No message in timeout");
    } else {
        System.out.println(body);
    }
}
```

Use only when you do not need `JMSMessageID`, `JMSRedelivered`, `JMSCorrelationID`, properties, delivery count, or header-based business troubleshooting. A body incompatible with `String.class` can raise `MessageFormatRuntimeException`. Under `AUTO_ACKNOWLEDGE`, providers follow specific ack rules when `receiveBody` succeeds or fails conversion; never write "wrong type, so return it to queue" logic based on hidden assumptions. On Classic versions lacking `receiveBody` support, `UnsupportedOperationException` may be thrown even though the source compiles.

### 6.3. `setMessageListener`: push handling without concurrent receive calls

```java
JMSConsumer consumer = context.createConsumer(queue);
consumer.setMessageListener(message -> {
    try {
        System.out.println(message.getJMSMessageID());
        // Process concisely; do not share context across threads.
    } catch (Exception error) {
        throw new RuntimeException(error);
    }
});
```

After registering a listener, the application must **keep the context/consumer alive**. Never wrap context creation in try-with-resources that exits immediately and expect the listener to run in the background forever. Never call `receive()` concurrently on a consumer with a listener attached. Avoid calling `close()` or `commit()` on **the listener's own context** from inside callbacks in ways violating provider concurrency/lifecycle rules, especially with async sends.

**Exceptions in callbacks do not substitute for a rollback strategy.** In a transacted context, rollback/commit must be explicitly designed through the appropriate flow-management layer. Framework message listener containers typically create and bind context/session per worker with transaction/ack policies.

### 6.4. Shared/durable consumers require dedicated testing

`JMSContext` offers overloads such as `createDurableConsumer(topic, name)`, `createSharedConsumer(topic, name)`, and `createSharedDurableConsumer(topic, name)`. These are **topic-subscription-lifecycle-specific features**:

- Durable subscriptions must be created **before the moment offline retention is expected**.
- Shared consumers allow multiple consumers to share one subscription; implementation depends on the provider.
- Client IDs, subscription names, selectors, queue/subscription creation permissions, and retention policies must be verified.
- ActiveMQ Classic JMS 2.0 docs state **shared topic consumers** are not fully supported in corresponding releases; do not conflate them with "supports `JMSConsumer`."

With Artemis, run dedicated tests for durable/shared subscriptions using multicast topics and stable subscription identities. Never infer shared topic support from queue tests.

## 7. Acknowledgment and transactions: simplified API still keeps the old boundaries

| Session mode (Java SE) | When is a message considered acked? | Recommendation |
|---|---|---|
| `AUTO_ACKNOWLEDGE` | Synchronous `receive()`: when call returns normally; listener: after listener returns normally | Simple receive-and-read with no critical side effects |
| `CLIENT_ACKNOWLEDGE` | `context.acknowledge()`; acks **all messages received in the session** | Process first then confirm, clearly respecting session scope |
| `DUPS_OK_ACKNOWLEDGE` | Lazy acknowledgment | Only when redelivery/duplicates are tolerable |
| `SESSION_TRANSACTED` | `context.commit()`; `rollback()` redelivers per policy | JMS work needing explicit commit/rollback |

An easy mistake to make:

```java
Message first = consumer.receive(1000);
Message second = consumer.receive(1000);
// In CLIENT_ACKNOWLEDGE:
context.acknowledge();
```

The final statement **does not ack only `second`**; it acks every message consumed in the session, including `first`. If `first`'s business work is incomplete, the design is broken. The simplest approach is **one receive → process → ack** on an independent session, or managing a batch intentionally as a single unit of work.

### 7.1. Context transactions do not automatically merge with SQL transactions

Suppose a consumer receives `CreateInvoice`, writes `invoice` to PostgreSQL, and then calls `context.commit()`. If the DB commit succeeds yet the process crashes before JMS commit, the broker can redeliver the message. For the same `orderId`, without a DB unique constraint/idempotency, a second invoice could be inserted.

Sound pattern in principle:

```text
Receive CreateInvoice(orderId=ord-101)
  ├─ DB transaction: INSERT/UPSERT invoice, UNIQUE(orderId)
  ├─ Mark inbox processed by business key in same DB transaction
  ├─ Commit DB
  └─ JMS context.commit() (or acknowledge)
       ▲ if crash before here → JMS redelivery
         DB uniqueness/inbox blocks duplicate side effect
```

If `InvoiceCreated` must also be emitted to another broker after the DB commit, consider a transactional outbox. `JMSContext` simplifies the API; it does **not** supply exactly-once across database and broker.

### 7.2. `close()` and in-progress errors

`JMSContext` is `AutoCloseable`; use try-with-resources to ensure closure on scope exit. With an **uncommitted** transacted context, closing the connection/session rolls back. With `CLIENT_ACKNOWLEDGE`, closing the context **does not auto-ack** unconfirmed messages. However, if a message was already acked before an exception occurred, closing does not "undo" that acknowledgment.

When using a pooled `ConnectionFactory`, verify whether the provider/pool supports `createContext()` and returns sessions on close per required semantics. Never assume an older JMS 1.1 pool supports the simplified API; ActiveMQ Classic implements `JMSContext` in `activemq-jms-pool` on its own roadmap/versions.

## 8. How to verify provider feature support: three layers of evidence

A proper check distinguishes:

1. **Compile-time:** Do the interfaces and methods exist in the dependencies? Does `javac` compile? This proves only that **the API exists**.
2. **Runtime provider:** Does `ConnectionFactory.createContext()` run? Are `receiveBody`, `setAsync`, and `setDeliveryDelay` actually implemented, or do they throw `UnsupportedOperationException`?
3. **End-to-end behavior:** Does a real message arrive at the right time/place? Do callbacks fire properly? Do timeouts and retries work as expected? This is the actual operational proof.

You can run these probes in CI/staging to catch regressions when upgrading client or broker versions.

### 8.1. Start with metadata, though metadata is not enough

```java
try (JMSContext context = factory.createContext()) {
    ConnectionMetaData md = context.getMetaData();
    System.out.println(md.getJMSProviderName());
    System.out.println(md.getProviderVersion());
    System.out.println(md.getJMSVersion());
}
```

Metadata values describe the **provider connection/runtime** and JMS specification version, yet there is **no standard bitmask** declaring "async send supported" or "delivery delay supported" for every method. Combine metadata with the vendor's support matrix and a **behavior probe**.

### 8.2. Probing `receiveBody` and `setDeliveryDelay` on a temporary queue

This example reuses `jakarta.jms` and the Artemis factory from the earlier lab, yet the probe demonstrates how to evaluate an **actual provider**, including when switching to another implementation on the same Jakarta API. Place it in `src/main/java/demo/ProviderFeatureProbe.java` inside the **lab project**, not in repo documentation:

```java
package demo;

import jakarta.jms.ConnectionFactory;
import jakarta.jms.ConnectionMetaData;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSProducer;
import jakarta.jms.JMSRuntimeException;
import jakarta.jms.TemporaryQueue;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class ProviderFeatureProbe {
    public static void main(String[] args) throws Exception {
        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = required("BROKER_USER");
        String password = required("BROKER_PASSWORD");

        ConnectionFactory factory =
                new ActiveMQConnectionFactory(url, user, password);

        try (JMSContext context =
                     factory.createContext(JMSContext.AUTO_ACKNOWLEDGE)) {
            ConnectionMetaData metadata = context.getMetaData();
            System.out.printf("provider=%s, version=%s, JMS=%s%n",
                    metadata.getJMSProviderName(),
                    metadata.getProviderVersion(),
                    metadata.getJMSVersion());

            // Isolate impact; temporary queue is scoped to connection.
            TemporaryQueue probeQueue = context.createTemporaryQueue();

            System.out.println("PROBE receiveBody");
            context.createProducer().send(probeQueue, "probe-text");

            try (JMSConsumer consumer =
                         context.createConsumer(probeQueue)) {
                try {
                    String value =
                            consumer.receiveBody(String.class, 3000L);
                    System.out.println(value == null
                            ? "NO_REPLY_OR_TIMEOUT"
                            : "SUPPORTED result=" + value);
                } catch (UnsupportedOperationException unsupported) {
                    System.out.println(
                            "UNSUPPORTED receiveBody: "
                            + unsupported.getClass().getSimpleName());
                }
            }

            System.out.println("PROBE delivery delay API");
            JMSProducer delayed = context.createProducer();
            try {
                delayed.setDeliveryDelay(1200L);
                long actual = delayed.getDeliveryDelay();
                System.out.println("requested=1200, reported=" + actual);
                if (actual != 1200L) {
                    System.out.println(
                            "INCONCLUSIVE: setter/getter mismatch");
                }
            } catch (UnsupportedOperationException unsupported) {
                System.out.println(
                        "UNSUPPORTED delivery delay API: "
                        + unsupported.getClass().getSimpleName());
            }
        } catch (JMSRuntimeException failure) {
            System.err.println("RUNTIME/INFRASTRUCTURE ERROR: "
                    + failure.getClass().getSimpleName()
                    + ", errorCode=" + failure.getErrorCode()
                    + ", message=" + failure.getMessage());
            throw failure;
        }
    }

    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing " + name);
        }
        return value;
    }
}
```

**Crucial guidance on reading results:**

- `UnsupportedOperationException`: the provider **explicitly indicates the method/feature is unimplemented** at runtime.
- `JMSRuntimeException`: can be auth, connection, destination, temporary queue permission, resource limit, or server error—**never lump this into "provider unsupported."**
- `receiveBody` returning `null`: timed out/no matching message arrived; could stem from routing, connection, or producer/consumer lifecycle. **Not equivalent to unsupported.**
- `setDeliveryDelay`/`getDeliveryDelay` succeeding proves only the **setter/getter API**; to prove actual delay works, **send a message with the delay-configured producer**, receive with a timeout shorter than the delay, then receive again after the appropriate delay, measuring timestamps and latency while allowing for scheduling jitter.
- The broker must permit creating temporary queues; without ACLs, the probe can fail before reaching the target feature.
- Run probes in an **isolated environment**, never sending test messages into business queues. If the provider throws an exception after receive starts, consumed/acked state can vary by implementation; never run probes against important data.

**No need to probe via reflection** just to see if a method exists: the Java compiler and dependencies already verify that. What must be verified is **whether the method runs and its semantics hold**.

### 8.3. Testing asynchronous send with callback

This separate probe uses a temporary or lab queue. Run it in a unit/integration harness **with a timeout**, rather than using `Thread.sleep()` to "guess the callback finished."

```java
import jakarta.jms.CompletionListener;
import jakarta.jms.JMSProducer;
import jakarta.jms.Message;
import jakarta.jms.TemporaryQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

// Fragment assumes context is open and not shared across threads.
TemporaryQueue destination = context.createTemporaryQueue();
CountDownLatch done = new CountDownLatch(1);
AtomicReference<Exception> failure = new AtomicReference<>();

try {
    JMSProducer producer = context.createProducer()
        .setAsync(new CompletionListener() {
            @Override
            public void onCompletion(Message message) {
                done.countDown();
            }

            @Override
            public void onException(Message message, Exception error) {
                failure.set(error);
                done.countDown();
            }
        });

    producer.send(destination, "async-probe");
    boolean finished = done.await(5, TimeUnit.SECONDS);

    if (!finished) {
        System.out.println("INCONCLUSIVE: callback timed out");
    } else if (failure.get() != null) {
        System.out.println("ASYNC SEND FAILED: " + failure.get());
    } else {
        System.out.println("ASYNC SEND CALLBACK PASSED");
    }
} catch (UnsupportedOperationException unsupported) {
    System.out.println("UNSUPPORTED async send");
}
```

This is a **fragment inside a method declaring `throws InterruptedException`**, not a complete Java file. Never call `context.commit()` or `context.close()` **inside** the callback; using the context in the callback while the application thread also uses it can violate JMS constraints. Callback success reflects **provider-side send completion**, not that a business consumer processed the message.

### 8.4. Test matrix to maintain in the project

| Feature | Minimum probe | True PASS criterion |
|---|---|---|
| `createContext` | Create and close context, read metadata | No exceptions, resources released |
| `JMSProducer.send` | Send text, browse/receive | Accurate body/properties, delivered |
| `JMSConsumer.receive` | Send then `receive(timeout)` | Right message, no misinterpretation of `null` |
| `receiveBody` | Send `TextMessage`, receive `String.class` | Body accurate, not unsupported |
| `CLIENT_ACKNOWLEDGE` | Receive, ack, browse | Message disappears after ack and does not redeliver spuriously |
| `SESSION_TRANSACTED` | Send/receive commit, rollback | Commit keeps/delivers; rollback redelivers per policy |
| `setDeliveryDelay` | Send with delay, check before/after | Not delivered early; not just setter PASS |
| `setAsync` | `onCompletion`/`onException` callback + timeout | Callback receives accurate result once per send |
| Shared topic consumer | Two consumers sharing subscription name, publish | Dispatched once per subscription, no unsupported error |
| Durable subscription | Subscriber offline after creation, publish, reconnect | Receives backlog per contract |
| Selector | Publish varied properties, receive with filter | Receives only selector-matching messages |
| Failover/reconnect | Drop connection per lab topology | Recovers state cleanly without duplicate business side effects |

### 8.5. Provider support matrix: do not confuse "API exists" with "complete"

Per current published JMS 2.0/3.1 support documentation for Apache ActiveMQ Classic:

| Feature | Classic 5.18+/5.19.x (`javax.jms`) | Classic 6.4.0 (`jakarta.jms`) | Artemis 2.57.0 |
|---|---|---|---|
| Basic `JMSContext`, `JMSProducer`, `JMSConsumer` | Simplified API supported from 5.18 | Yes | Yes via matching JMS/Jakarta client |
| `CLIENT_ACKNOWLEDGE` with simplified API | Supported from 5.18 | Yes | Yes per JMS/Jakarta semantics |
| `JMSConsumer.receiveBody(Class<T>)` | **Incomplete** historically in Classic | Supported from 6.4.0 | Per client/spec; still test |
| `JMSProducer.setAsync(CompletionListener)` | Unsupported in 5.19 line | Listed by Apache as targeted toward 6.5.0 | Per client/spec; still test |
| `JMSProducer.setDeliveryDelay` | Unsupported in 5.19 line | Listed by Apache as targeted toward 7.0.0 | Per client/spec; still test |
| Shared topic consumers | Not fully supported | Listed by Apache as targeted toward 7.0.0 | Per client/spec; still test |
| Pool supporting `JMSContext` | Check specific artifact/version | `activemq-jms-pool` adds support in 6.4.0 | Depends on pool/framework used |

**This is a snapshot based on published support docs showing targeted and completed versions.** Status in releases after 6.4.0 should be re-checked on deployment. "Per spec" rows for Artemis do not replace running capability tests with your exact broker/client security settings and transport.

**Selection tip:** If a Classic 5.19.x service needs only queue producers/consumers, message properties, `CLIENT_ACKNOWLEDGE`, or local JMS transactions, the simplified API can fit. If the business requires **delayed delivery, async send, or shared topic consumers**, do not look only at `JMSProducer`/`JMSConsumer` interfaces; either use tested Artemis or design an alternative whose behavior is proven on your running provider/version.

## 9. Typical implementation errors and fixes

| Symptom | Possible cause | Right action |
|---|---|---|
| `Cannot find symbol JMSContext` | JMS API too old or wrong namespace/dependency | Choose proper JMS 2.0 `javax.jms` or Jakarta `jakarta.jms` |
| `ClassCastException` between `javax.jms` and `jakarta.jms` | Mixed two differently packaged APIs | Separate modules/switch all clients to matching namespace |
| `UnsupportedOperationException` on `receiveBody` | Partial Classic provider version | Check version; use `receive()` + `Message.getBody` when supported or `TextMessage.getText()` |
| `UnsupportedOperationException` on `setAsync` | Async producer unimplemented by provider | Use supported version, keep synchronous send, or design dedicated send queue |
| `setDeliveryDelay` has no effect | Provider unsupported or setter/getter does not reflect real send | Send test message, measure delivery time, inspect broker scheduled policy |
| `receive(5000)` returns `null` | Timeout, selector, empty queue, connection not started | Check routing/selector, `setAutoStart(false)`, broker metrics |
| Receive succeeds yet DB uncommitted and message gone | Using `AUTO_ACKNOWLEDGE` with side effects | Switch to `CLIENT_ACKNOWLEDGE`/`SESSION_TRANSACTED` plus idempotency |
| Acking one message clears multiple messages | `CLIENT_ACKNOWLEDGE` confirms whole session | Process one message/ack or split sessions explicitly |
| Context shared across threads causes elusive bugs | Session is a sequential context | Dedicated context per thread/worker |
| Context closes and listener stops running | Try-with-resources exited immediately | Manage worker lifecycle and shutdown explicitly |
| Provider metadata claims JMS 2.0 yet feature fails | API version does not equal capability | Run per-method behavior probe |
| JMS transaction commits while SQL transaction rolls back | Two independent transactions | Inbox/idempotency/outbox or managed transaction architecture |
| Test runs while queue holds old messages | Unisolated test data | Use isolated queues/temporary destinations, test IDs, and dedicated environment |
| Producer sends cleanly yet duplicates appear after failover | Uncertain in-flight send/ack outcome | Business idempotency key, replay/duplicate handling, and logs |

## 10. Observational exercises

**Exercise 1 — Comparing line count and lifecycle.** Rewrite a `Connection/Session/MessageProducer` producer into `JMSContext/JMSProducer` using try-with-resources. Explain why you still must specify session mode even though the code no longer creates `Session` explicitly.

**Exercise 2 — Detecting premature ack.** Send a message to the lab queue. Use `auto` to receive, then intentionally throw an exception in the business handler. Inspect the queue. Switch to `tx-rollback` and prove the message can redeliver per policy. Describe how to prevent duplicate DB inserts.

**Exercise 3 — Checking partial provider support.** Run `ProviderFeatureProbe` on Artemis and a pinned Classic client/provider version (adjusting imports/dependencies to match the namespace). Record metadata, status of `receiveBody`, `setDeliveryDelay`, and any errors. Explain why `getJMSVersion()` is **insufficient** as a feature detector.

**Exercise 4 — Testing delivery delay end-to-end.** On a temporary queue, send a message with a 2-second delay, immediately call `receive(500)`, and then receive again with a sufficiently long timeout. The first result should be `null` if the provider genuinely applies delay and connection/consumer are ready; if unexpected, check clocks, TTL, and broker policy.

**Exercise 5 — Migrating Classic to Artemis.** Choose one path: keep `javax.jms` code and switch to `artemis-jms-client`, or use `jakarta.jms` and `artemis-jakarta-client`. Identify every class import and Maven dependency to change. Write a regression checklist covering queues, ack, transactions, selectors, `receiveBody`, and shared subscription support.

**Exercise 6 — Concurrency management.** Eight workers read the same queue concurrently. Why is sharing **one `JMSContext`** across all 8 threads an unsafe design? Propose a model giving each worker its own context/consumer (or a listener container managing connections/sessions).

**Pass criteria:** The learner executes `send → browse → tx-rollback → client-ack`, captures metadata and at least one capability probe outcome, distinguishes unsupported errors from timeouts/ACLs, explains JMS transaction boundaries, and does not mistake the simplified API for an exactly-once guarantee.

## 11. Rules to remember when using the simplified JMS API

1. **`JMSContext` merges Connection and Session in API syntax; it does not remove transaction, acknowledgment, or thread-safety boundaries.**
2. **`JMSProducer` is a lightweight sender** supporting fluent configuration; `JMSConsumer` receives synchronously or via listener. Close consumers/contexts per lifecycle.
3. **Choose ack mode before writing the handler:** `AUTO_ACKNOWLEDGE` can ack before business work finishes; `CLIENT_ACKNOWLEDGE` acks per session; `SESSION_TRANSACTED` commits/rolls back per JMS.
4. **Verify providers across three layers:** compile-time API → runtime method → end-to-end observable behavior. `UnsupportedOperationException` differs from timeouts and connection/permission errors.
5. **Verify namespaces and artifacts:** Artemis provides both `javax.jms`/`jakarta.jms` clients, and Classic 5.x vs. 6.x have different API support levels.
6. **Idempotency, outbox/inbox, DLQ, and observability remain essential:** the simplified API makes code cleaner without changing the reality of possible duplicate deliveries or partial failures.

## 12. Official references

- [Apache ActiveMQ Classic — JMS 2.0 and Jakarta Messaging support matrix](https://activemq.apache.org/components/classic/documentation/jms2) — feature-by-feature and per-version status.
- [Apache Artemis 2.57.0 — The Client Classpath](https://artemis.apache.org/components/artemis/documentation/latest/client-classpath.html) — Maven coordinates for `javax.jms` and `jakarta.jms` clients.
- [Jakarta Messaging 3.1 — JMSContext API](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/jmscontext) — modes, lifecycle, auto-start, ack/commit/rollback.
- [Jakarta Messaging 3.1 — JMSProducer API](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/jmsproducer) — send options, properties, async, delivery delay.
- [Jakarta Messaging 3.1 — JMSConsumer API](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/jmsconsumer) — receive, receiveBody, listeners, selectors.
- [Jakarta Messaging Specification 3.1](https://jakarta.ee/specifications/messaging/3.1/jakarta-messaging-spec-3.1.html) — detailed semantics of ack, local transactions, auto-start, receiveBody, and callbacks.
- [Jakarta EE Tutorial — Jakarta Messaging Concepts](https://jakarta.ee/learn/docs/jakartaee-tutorial/current/messaging/jms-concepts/jms-concepts.html) — applying the simplified API in applications.
