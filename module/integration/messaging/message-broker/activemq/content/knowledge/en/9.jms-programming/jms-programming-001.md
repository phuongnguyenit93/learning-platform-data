# ConnectionFactory, Connection, Session, and the Responsibilities of Each Object

## 1. Three objects, three scopes of responsibility

In **JMS programming** with **Apache ActiveMQ Classic** or **ActiveMQ Artemis**, the three objects **ConnectionFactory**, **Connection**, and **Session** determine how a client owns resources, receives messages, acknowledges processing, and recovers from failures. Most implementation bugs do not come from the syntax of **send()** or **receive()**, but from placing operations in the wrong scope: calling **start()** at the wrong time, sharing one Session across multiple threads, or assuming **Connection.close()** can replace **Session.commit()**.

~~~mermaid
flowchart TD
    CF["ConnectionFactory<br/>Broker address, client parameters, how to create connections"] -->|"createConnection()"| C["Connection<br/>Logical connection, authentication, start/stop/close"]
    C -->|"createSession()"| S1["Session A<br/>Producer + transaction A"]
    C -->|"createSession()"| S2["Session B<br/>Consumer + transaction B"]
    S1 --> P["MessageProducer"]
    S2 --> R["MessageConsumer"]
    P --> Q[("Broker / destination")]
    Q --> R
~~~

| Object | Question it answers | What it directly owns/controls | What it does **not** guarantee |
| --- | --- | --- | --- |
| **ConnectionFactory** | "How do I connect to the broker?" | Client configuration and the **Connection** creation operation | It is not an active connection; does not receive/ACK messages |
| **Connection** | "Does the client have a channel to the broker, and when does receiving start?" | Logical connection to the provider, its Sessions, **start/stop/close**, asynchronous error listener | Does not automatically commit the transactions of all Sessions |
| **Session** | "How are this flow's JMS operations grouped, acknowledged, and rolled back?" | Creating producer/consumer/message/destination; processing order within the session; **ACK/commit/rollback/recover** depending on mode | It is not an external database transaction; not safe for concurrent use by multiple threads |
| **MessageProducer** | "Which destination is the message sent to, and with what delivery options?" | **send()**, delivery mode, priority, TTL | Does not automatically guarantee the consumer has completed business processing |
| **MessageConsumer** | "Which messages are received and by which selector?" | **receive()**, **MessageListener**, **close()** | Does not decide its own transaction/ack mode outside the Session |

In the structure above, **one Connection can create multiple Sessions** and **one Session can create multiple producers/consumers**. The key point: **Session is the scope of serialization and transaction/ack**, while **Connection is the scope of connectivity and controlling when receiving starts**.

The scope of this guide focuses on the **JMS client API**. Artemis also provides the Core API, AMQP, and other protocols, but they do not turn **JMS Session** rules into database transactions or change the meaning of **ConnectionFactory**.

## 2. ConnectionFactory: describes how to create a connection, not yet a connection

**ConnectionFactory** is the starting point of JMS. It may contain information about:

- Broker URL, for example **tcp://127.0.0.1:61616** in a test environment.
- Provider-specific parameters such as timeouts, TLS, failover/reconnect, connection balancing.
- Authentication mechanism and client options.
- Mechanism for obtaining configuration from DI/JNDI or a managed container, if the application uses an application server/framework.

Creating a factory **does not mean a JMS session has been opened**. Depending on the implementation, the factory may just be a configuration object; allocating connection resources and authenticating typically happen when calling **createConnection()** or **createContext()**. You should not use successful factory instantiation as a broker health check.

### Instantiation examples by provider

**ActiveMQ Classic**, with the **javax.jms** client API compatible with the broker/classpath:

~~~java
import javax.jms.Connection;
import javax.jms.ConnectionFactory;
import org.apache.activemq.ActiveMQConnectionFactory;

ConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");

// From here, request the provider to create a Connection and authenticate.
Connection connection = factory.createConnection(user, password);
~~~

**ActiveMQ Artemis**, with **Jakarta Messaging**:

~~~java
import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

ConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://127.0.0.1:61617");

Connection connection = factory.createConnection(user, password);
~~~

These two examples belong to **two separate projects/classpaths**; imports for **javax.jms.Connection** and **jakarta.jms.Connection** cannot be swapped merely by changing the package name. The concrete factories differ, but the **factory → connection → session** organization has the same meaning.

A production project may obtain a **ConnectionFactory** from Spring/container instead of directly calling **new ActiveMQConnectionFactory(...)**. In that case, prefer the configuration and lifecycle management provided by the framework; do not create ad-hoc factories/connections on every request.

### Should you create one factory per message?

No. A factory is usually created based on application configuration and can be reused **according to the provider's or framework's contract/thread-safety**. For mutable configuration objects, avoid sharing them while concurrently modifying URLs/credentials/options as multiple threads create connections. The factory is where the connection method is configured; **Session** is the object directly tied to a specific JMS processing flow.

### Valid checks after creating a factory

| Observation | What does it prove? | What does it **not** prove yet? |
| --- | --- | --- |
| Factory object created successfully | Code found the provider class and instantiated the object | That the broker is online |
| **createConnection()** succeeded | Provider accepted creating a connection at that point in time | That consumers have received messages; that transactions have committed |
| **createSession()** succeeded | Client created a JMS operation scope | That the queue/topic has messages or the consumer has permissions on every destination |
| Send/receive + commit succeeded | The JMS path has been verified at the corresponding level | That side effects in an external non-JMS database are strictly accurate |

Granting **connect** permission also differs from **send/consume** permissions on a destination. A user might authenticate successfully yet not be permitted to send to or receive from a specific queue; this error surfaces when using the Session/destination, not necessarily when creating the Connection.

## 3. Connection: connection scope, start/stop, and resource closing

**Connection** represents a client's logical connection to the JMS provider. It is the parent of Sessions created from it and provides broad-scope operations:

- **createSession(...)**: creates a send/receive scope.
- **start()**: enables **delivery to consumers** managed by the Connection's Sessions.
- **stop()**: temporarily pauses delivery to consumers on the Connection per the JMS contract.
- **setExceptionListener(...)**: registers a callback to be notified of certain asynchronous Connection errors.
- **close()**: closes the Connection and related child JMS resources.

An easily overlooked trait: **a newly created Connection is in the stopped state** with respect to consumer delivery. An application can create Sessions, producers, consumers, and send messages before calling **start()**, but consumers belonging to that Connection are not yet permitted to receive messages via the normal delivery path. JMS 2.0 **JMSContext** has its own default auto-start behavior; see section 8.

### Standard timeline of the classic JMS client API

~~~mermaid
sequenceDiagram
    autonumber
    participant App as Java application
    participant CF as ConnectionFactory
    participant C as Connection
    participant S as Session
    participant B as Broker

    App->>CF: createConnection(user, password)
    CF-->>App: Connection C (delivery not started yet)
    App->>C: createSession(transacted, mode)
    C-->>App: Session S
    App->>S: createConsumer(queue)
    App->>C: start()
    App->>S: receive(timeout)
    S->>B: Receive message from destination
    B-->>S: Message
    S-->>App: Message
    App->>S: commit() / acknowledge()
    App->>C: close()
~~~

**Connection.start() does not commit messages.** It only enables delivery. If a consumer receives a message in a transacted Session without calling **commit()**, having a started Connection does not make the broker automatically treat the message as completed.

### Difference between stop and close

| Operation | Purpose | Impact |
| --- | --- | --- |
| **start()** | Enables consumers to receive messages | Applies to delivery across all Sessions belonging to the Connection |
| **stop()** | Temporarily pauses delivery | Connection remains alive; does not turn already processed messages into ACKs |
| **close()** | Ends use of the Connection | Closes Sessions and child JMS resources; incomplete transactions are not treated as committed |

Do not use **stop()** as a mechanism to guarantee a workflow is safely checkpointed. Messages already dispatched/in-flight and callbacks currently executing still need to be handled according to Session rules. If a Connection is closed while an uncommitted transaction remains, the outcome upon another consumer reconnecting may be **redelivery**, depending on broker policy.

**close() does not replace commit().** The correct model is to process data, commit the transaction as required, and only then close resources when the usage scope ends.

### What does ExceptionListener solve?

~~~java
connection.setExceptionListener(exception ->
        System.err.println("JMS connection problem: "
                + exception.getMessage()));
~~~

This callback helps observe **asynchronous** errors—for example, when the Connection encounters an issue that no current call directly throws an exception for. It **does not replace** catching **JMSException** from **send()/receive()/commit()**. Inside the callback, avoid blocking operations or arbitrarily reusing a broken Session; place recovery logic in the lifecycle coordinator component and follow the client's failover capabilities.

If the application enables automatic reconnect, you must clearly determine how the provider handles **Sessions/consumers/subscriptions** after failover. "Connection reconnect succeeded" does not by itself prove that uncommitted side effects were preserved exactly-once.

## 4. Session: boundary for send/receive, ACK, and transactions

**Session** is created from a Connection. It serves three important technical roles:

1. **Factory for scoped JMS objects:** messages, producers, consumers, queue/topic handles.
2. **Serialization context for message processing:** related operations and callbacks within a Session follow JMS's **single-threaded** model.
3. **Acknowledgment or transaction scope:** determines when a received message is acknowledged, when a send inside a transaction is committed, and the effect of rollback/recover.

### Examples of creating non-transacted and transacted Sessions

~~~java
// Non-transacted: provider auto-ACKs according to AUTO_ACKNOWLEDGE.
Session auto = connection.createSession(
        false, Session.AUTO_ACKNOWLEDGE);

// Non-transacted: application explicitly calls acknowledge().
Session manual = connection.createSession(
        false, Session.CLIENT_ACKNOWLEDGE);

// Transacted: commit()/rollback() decides ACK/send within the session.
Session tx = connection.createSession(
        true, Session.SESSION_TRANSACTED);
~~~

With the **Connection.createSession(boolean transacted, int acknowledgeMode)** API, when **transacted = true**, the JMS transaction governs the state; **acknowledgeMode is not used to replace commit/rollback**. Using **Session.SESSION_TRANSACTED** helps the code express intent clearly.

### A Session is not safe for concurrent use by multiple threads

Pragmatic rules:

- One thread handles **one Session** at a time.
- Do not let multiple workers call **receive()**, **send()**, or **commit()** concurrently on the same Session.
- When multiple consumers need parallel processing, create multiple Sessions or let a framework JMS listener container allocate Sessions according to concurrency.
- Do not use a Session currently being invoked inside a **MessageListener** from another thread to commit/rollback at the same time.
- When one Connection has multiple Sessions, **Connection.start()** enables delivery for all of them, but **Session A.commit() only commits A's transaction**.

A producer can be created from Session A and a consumer from Session B of the same Connection; the two Sessions have independent transactions. Sharing a Connection **does not merge them into a single transaction**.

### Behavior when a Session receives multiple messages

Suppose a **CLIENT_ACKNOWLEDGE** Session has received M1, M2, and M3 without ACKing yet. Calling **M3.acknowledge()** per the JMS contract acknowledges **all messages already consumed in that same Session**, not just M3 alone.

This is why you must understand **Session is the unit of ACK** before using an API that looks like it lives on the Message object.

## 5. Distinguishing acknowledgment modes in a Session

| Mode when Session is non-transacted | Who acknowledges? | Common pitfall |
| --- | --- | --- |
| **AUTO_ACKNOWLEDGE** | JMS provider ACKs per rules when **receive()** returns successfully or listener finishes normally | Application has not yet committed the DB but the message is already ACKed |
| **CLIENT_ACKNOWLEDGE** | Application calls **message.acknowledge()** | ACK covers all consumed messages in the **same Session** |
| **DUPS_OK_ACKNOWLEDGE** | Provider may delay and batch ACKs | Can increase the probability of message redelivery |
| **SESSION_TRANSACTED** | **session.commit()** acknowledges receives and completes sends in the JMS transaction | Calling acknowledge() does not replace commit(); an external DB outside JMS remains independent |

**Session.recover()** is intended for **non-transacted Sessions** to stop/restart delivery of unacknowledged messages according to provider mechanics. For **transacted Sessions**, use **rollback()** instead of recover(). Do not write code calling both as if they were equivalent retry operations on the same transaction.

### Illustrative failure scenario

Suppose a consumer receives **OrderPaid** in a transacted Session:

1. Consumer receives M1.
2. Writes to database successfully; DB commits.
3. Broker connection drops before **session.commit()**.
4. Broker may redeliver M1 because the JMS transaction was not successfully confirmed.

Thus **JMS ACK/commit** records progress on the broker and **is not equivalent** to the business transaction in the DB. To avoid charging money or deducting inventory twice, the consumer uses a stable **eventId**, unique constraint, or a `processed_events` table in the same DB transaction and only commits JMS after the DB transaction completes.

If one Session both receives a message and sends another message within a JMS transaction, **commit()** applies to that Session's receives/sends within the same JMS scope. This is an appropriate JMS-to-JMS forwarding pattern when suitable, but it does not automatically protect HTTP/JDBC side effects outside the Session.

## 6. Java ActiveMQ Classic lab: clearly seeing the three objects and start()

This example uses **ActiveMQ Classic** via **javax.jms**, explicitly managing a Connection and **two transacted Sessions**. We send a message before calling **start()** on the Connection, attempt to receive while the Connection is not started, then enable delivery and receive; afterward, we commit the consuming Session separately.

**Prerequisites:**

- Classic broker with OpenWire endpoint **tcp://127.0.0.1:61616** (or adjust **BROKER_URL**).
- Account **BROKER_USER**, **BROKER_PASSWORD** with send/consume permissions on queue **lab.jms.objects**.
- JDK 17+, Maven. The sample uses a Classic client version from the **javax.jms** family; in real systems you must verify client/broker compatibility.
- The queue can be auto-created by the broker if policy permits; if auto-create is disabled, an administrator pre-creates the queue with appropriate permissions.

Create a Maven project containing only the Classic example. **pom.xml** contents:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab.jms</groupId>
    <artifactId>classic-object-lifecycle</artifactId>
    <version>1.0.0</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>activemq-client</artifactId>
            <version>5.18.3</version>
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
~~~

Create **src/main/java/ClassicObjectsLab.java**:

~~~java
import java.util.Objects;
import java.util.UUID;

import javax.jms.Connection;
import javax.jms.ConnectionFactory;
import javax.jms.DeliveryMode;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;

import org.apache.activemq.ActiveMQConnectionFactory;

public final class ClassicObjectsLab {
    public static void main(String[] args) throws Exception {
        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = Objects.requireNonNull(
                System.getenv("BROKER_USER"), "Missing BROKER_USER");
        String password = Objects.requireNonNull(
                System.getenv("BROKER_PASSWORD"), "Missing BROKER_PASSWORD");
        String eventId = UUID.randomUUID().toString();

        // 1. Factory describes how to create a connection.
        ConnectionFactory factory = new ActiveMQConnectionFactory(url);

        // 2. Newly created Connection; delivery has not started yet.
        Connection connection = factory.createConnection(user, password);
        try {
            connection.setExceptionListener(error ->
                    System.err.println("Async JMS error: "
                            + error.getMessage()));

            // 3. Two Sessions: send transaction differs from receive transaction.
            Session sender = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            Session receiver = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = sender.createQueue("lab.jms.objects");
                MessageProducer producer = sender.createProducer(queue);
                MessageConsumer consumer = receiver.createConsumer(queue);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);

                    TextMessage outgoing =
                            sender.createTextMessage("OrderPaid:ORD-1001");
                    outgoing.setStringProperty("eventId", eventId);

                    producer.send(outgoing);
                    sender.commit();
                    System.out.println("SENT and sender.commit(): "
                            + eventId);

                    // Connection still stopped: must not deliver to consumer.
                    Message early = consumer.receive(600);
                    if (early != null) {
                        throw new IllegalStateException(
                                "Unexpected delivery before start()");
                    }
                    System.out.println("BEFORE start(): no message delivered");

                    connection.start(); // Enable delivery for all Sessions of C.
                    Message incoming = consumer.receive(5000);
                    if (!(incoming instanceof TextMessage)) {
                        receiver.rollback();
                        throw new IllegalStateException("Expected TextMessage");
                    }

                    String receivedId =
                            incoming.getStringProperty("eventId");
                    if (!eventId.equals(receivedId)) {
                        receiver.rollback();
                        throw new IllegalStateException(
                                "Unexpected eventId " + receivedId);
                    }

                    System.out.println("RECEIVED: "
                            + ((TextMessage) incoming).getText());
                    receiver.commit(); // ACK receiver's transaction.
                    System.out.println("ACK via receiver.commit()");
                } finally {
                    consumer.close();
                    producer.close();
                }
            } finally {
                receiver.close();
                sender.close();
            }
        } finally {
            connection.close();
        }
    }
}
~~~

**Note on durability:** the code intentionally uses **two Sessions on the same Connection**, each Session being a separate JMS transaction. **sender.commit()** can push the message into the broker even when the Connection has not called **start()**; **start()** controls delivery to consumers, not whether a producer can send. **receiver.commit()** acknowledges the received message and does not redo the already committed transaction of the sender.

In a clean lab, with no other competing consumers on this queue and no leftover messages from a previous run, the expected output is:

~~~text
SENT and sender.commit(): <eventId>
BEFORE start(): no message delivered
RECEIVED: OrderPaid:ORD-1001
ACK via receiver.commit()
~~~

When another consumer is reading the queue or the queue contains an old backlog, the test may fail even though Connection/Session usage is correct. Use a dedicated queue for the lab or clean it **deliberately in the test environment**—never purge a production queue. The illustration does not write to a real DB; therefore this verifies the JMS lifecycle, not a complete idempotent order processing pattern.

On PowerShell:

~~~powershell
$env:BROKER_URL = "tcp://127.0.0.1:61616"
$env:BROKER_USER = "classic_app"
$env:BROKER_PASSWORD = "<your-classic-password>"

mvn -q compile exec:java "-Dexec.mainClass=ClassicObjectsLab"
~~~

The password value in angle brackets is only a placeholder and must be replaced with the real secret. If the Classic broker uses a different account, set the matching username and URL. Run Java inside the Maven directory containing the two example files; Docker Compose **.env** is not automatically loaded into the terminal running Maven.

### Why separate sender and receiver into two Sessions?

If only **one transacted Session** is used for both **producer.send()** and **consumer.receive()**, sending an **uncommitted** message can prevent receive from seeing the new message right away, because the sent message still resides in an incomplete transaction. Separating two Sessions and committing sender first makes verification unambiguous.

Afterward, when one Session has ACKed, the other Session does not need an extra commit to "jointly confirm." **Connection** is not a transaction coordinator across all child Sessions.

## 7. Same architecture with Artemis and Jakarta Messaging

With an Artemis client supporting **jakarta.jms**, the program can be written with the same three-object API:

~~~java
import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

// Snippet inside a method that throws Exception.
ConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://127.0.0.1:61617");
try (Connection connection = factory.createConnection(user, password)) {
    try (Session session = connection.createSession(
            true, Session.SESSION_TRANSACTED)) {
        Queue queue = session.createQueue("lab.jms.objects");
        // Create producer/consumer, process, and call session.commit()/rollback().
        connection.start();
    }
}
~~~

This is a **syntax illustration snippet**; producer/consumer logic must be added to run as a complete program. Changing the factory/provider does not alter the essence of **Connection.start()** and **Session.commit()**. You cannot mix the Classic javax and Artemis jakarta examples in the same source file as if they shared the same binary API.

For a more modern programming style, the **Jakarta Messaging/JMS 2.0 API** provides **JMSContext**, combining Connection and Session functionality in one object well suited to try-with-resources. The next section shows this mapping concretely.

## 8. JMSContext: does this convenience API make Connection and Session disappear?

**JMSContext** does not eliminate connection and transaction responsibilities; it **combines management operations** to reduce boilerplate code. It maps as follows:

| Legacy API | JMSContext API | Boundary that still must be understood |
| --- | --- | --- |
| **factory.createConnection(user, password)** | **factory.createContext(user, password, mode)** | Allocates client connection/session context |
| **connection.createSession(...)** | Mode chosen when creating **JMSContext** | Session mode determines ACK or transaction |
| **connection.start()** | **context.start()**, often auto-started when creating a consumer | Delivery still has a defined start point |
| **session.createProducer(queue)** | **context.createProducer()** creates **JMSProducer** | Producer uses context to send |
| **session.createConsumer(queue)** | **context.createConsumer(queue)** | Consumer receives within context |
| **session.commit()/rollback()** | **context.commit()/rollback()** | Still only the context's JMS transaction |
| **connection/session.close()** | **context.close()** or try-with-resources | Must still release resources and complete transactions |

**Key difference:** with **JMSContext**, by default calls that create a consumer can make the context automatically **start** the connection (**autoStart = true**). Therefore, to explicitly verify "receiving before start() returns null," call **context.setAutoStart(false)** before creating the consumer.

### Standalone runnable example with Artemis

Maven **pom.xml** for a separate Artemis project:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab.jms</groupId>
    <artifactId>artemis-context-lifecycle</artifactId>
    <version>1.0.0</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>artemis-jakarta-client</artifactId>
            <version>2.42.0</version>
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
~~~

Create **src/main/java/ArtemisContextLab.java**:

~~~java
import java.util.Objects;
import java.util.UUID;

import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class ArtemisContextLab {
    public static void main(String[] args) throws Exception {
        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61617");
        String user = Objects.requireNonNull(
                System.getenv("BROKER_USER"), "Missing BROKER_USER");
        String password = Objects.requireNonNull(
                System.getenv("BROKER_PASSWORD"), "Missing BROKER_PASSWORD");
        String eventId = UUID.randomUUID().toString();

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        // Each JMSContext has its own transaction scope.
        try (JMSContext sender = factory.createContext(
                     user, password, JMSContext.SESSION_TRANSACTED);
             JMSContext receiver = factory.createContext(
                     user, password, JMSContext.SESSION_TRANSACTED)) {

            receiver.setAutoStart(false); // Must be called before createConsumer().
            Queue queue = sender.createQueue("lab.jms.context");
            JMSConsumer consumer = receiver.createConsumer(queue);

            TextMessage outgoing = sender.createTextMessage(
                    "OrderPaid:ORD-2002");
            outgoing.setStringProperty("eventId", eventId);
            sender.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .send(queue, outgoing);
            sender.commit();
            System.out.println("SENT " + eventId);

            Message before = consumer.receive(600);
            if (before != null) {
                receiver.rollback();
                throw new IllegalStateException(
                        "Unexpected delivery before receiver.start()");
            }
            System.out.println("Before receiver.start(): empty");

            receiver.start();
            Message incoming = consumer.receive(5000);
            if (!(incoming instanceof TextMessage)) {
                receiver.rollback();
                throw new IllegalStateException("Expected TextMessage");
            }
            String actual = incoming.getStringProperty("eventId");
            if (!eventId.equals(actual)) {
                receiver.rollback();
                throw new IllegalStateException(
                        "Unexpected eventId: " + actual);
            }

            System.out.println("RECEIVED: "
                    + ((TextMessage) incoming).getText());
            receiver.commit();
            System.out.println("RECEIVER COMMITTED");
        }
    }
}
~~~

Run with PowerShell on the host:

~~~powershell
$env:BROKER_URL = "tcp://127.0.0.1:61617"
$env:BROKER_USER = "artemis_app"
$env:BROKER_PASSWORD = "<your-artemis-password>"

mvn -q compile exec:java "-Dexec.mainClass=ArtemisContextLab"
~~~

In a lab where the Artemis broker publishes on **61616** instead of **61617**, adjust **BROKER_URL** accordingly. You should have a clean test queue and no competing consumers. With strict security settings, queue **lab.jms.context** must be pre-created/bound with **ANYCAST** routing or the user must have permission to auto-create queues.

Expected output:

~~~text
SENT <eventId>
Before receiver.start(): empty
RECEIVED: OrderPaid:ORD-2002
RECEIVER COMMITTED
~~~

This demonstrates that **JMSContext still requires a session mode, start, and commit**, even though the code does not need to explicitly call **Connection.createSession()**. Methods like **context.createProducer().send(...)** do not auto-commit the send transaction when the context is in **SESSION_TRANSACTED**.

### When to choose which API?

- New Java applications with a suitable **Jakarta Messaging** library: prefer **JMSContext** if lifecycle simplification is a clear benefit.
- Legacy applications or frameworks/SDKs already using **javax.jms.Connection/Session**: keep the compatible API and upgrade according to plan.
- If you need explicit control over multiple Sessions, client IDs, or multiple consumers with complex resource structures: you can use the classic API even when the provider supports JMSContext.

Do not treat **JMSContext** as an object freely shared across all requests/threads. It still represents a session usage context, holds transaction state, and must be closed according to its lifecycle.

## 9. The "one Connection, multiple Sessions" relationship and concurrency limits

A common deployment pattern is **one Connection serving multiple Sessions managed by individual workers**. Depending on the client library, provider, and pooling mechanism, applications may use different numbers of Connections. The rule does not change: **never share a Session concurrently**.

Architecture example:

~~~mermaid
flowchart TB
    CF["Configured ConnectionFactory"] --> C["Managed Connection"]
    C --> S1["Session worker-1"]
    C --> S2["Session worker-2"]
    C --> S3["Session worker-3"]
    S1 --> R1["Consumer-1 / transaction-1"]
    S2 --> R2["Consumer-2 / transaction-2"]
    S3 --> R3["Consumer-3 / transaction-3"]
    R1 --> Q[("orders.in")]
    R2 --> Q
    R3 --> Q
~~~

With queue **orders.in**, the three consumers normally divide messages among themselves; if the broker dispatches message M1 to worker-1 and M2 to worker-2, **worker-2.commit()** does not acknowledge M1 held by worker-1. Each transaction/ACK is bound to its respective Session.

### Anti-patterns to avoid

**Wrong: one Session used by multiple threads**

~~~java
// WRONG example: the same Session is processed concurrently by two tasks.
ExecutorService workers = Executors.newFixedThreadPool(2);
workers.submit(() -> useSessionForOrder(session, "ORD-1"));
workers.submit(() -> useSessionForOrder(session, "ORD-2"));
~~~

Two calls sharing **session** can interleave on receive/send/commit; there is no way to infer which request a commit belongs to using ad-hoc Java synchronization. Create a dedicated Session per worker or let a listener container manage them.

**Wrong: opening a connection for every message**

~~~text
for each message:
    new ConnectionFactory
    createConnection
    createSession
    send
    close
~~~

This approach usually incurs handshake/auth overhead, makes sockets hard to manage, and increases broker load. For applications with steady traffic, use an appropriate connection/session lifecycle and a pool/client manager supported by the provider/framework. Only for a demo CLI program that sends one message and exits is creating/closing a connection per run reasonable.

**Wrong: assuming sending Session's transaction A is receiving Session's transaction B**

~~~text
Connection C
├─ Session A: producer.send(M1); A.commit()    -> send completed on A
└─ Session B: consumer.receive(M1); B.rollback() -> B may redeliver
~~~

Two Sessions belong to the same Connection yet have separate transactions. Isolation here is per Session, not per Connection.

### JMS Listener and Session responsibilities

When using **setMessageListener(...)**, the provider invokes callbacks according to the Session's delivery model. Avoid using the same Session from an external thread to concurrently interfere with the callback. If a listener starts background work and returns immediately under **AUTO_ACKNOWLEDGE**, the provider may acknowledge the message before the background work succeeds. For data requiring durability, use explicit transactions/acks and complete side effects before reporting done.

## 10. Closing resources: order and common mistakes

In a pure JMS CLI application, the safe cleanup order is usually:

1. Stop accepting new work and wait for or deliberately cancel in-progress operations.
2. **commit()** successfully processed transactions or **rollback()** failed transactions.
3. Close consumers/producers if the application manages them directly.
4. Close the **Session**.
5. Close the **Connection**.

Closing the Connection may also close child resources per the provider contract, but **explicit closing and deliberate transaction management** help avoid masking business errors. With try-with-resources (if the API types support **AutoCloseable**) or **JMSContext**, resource management becomes easier to follow.

### Bug when closing with an uncommitted transaction

Suppose a consumer has received M1 in a transacted Session, but the program returns early:

~~~java
Session session = connection.createSession(
        true, Session.SESSION_TRANSACTED);
MessageConsumer consumer = session.createConsumer(queue);
Message message = consumer.receive(5000);
// Missing processing and session.commit().
session.close();
~~~

Result: the broker **must not be assumed to have ACKed** M1; with an appropriate queue and policy, M1 may be redelivered to another consumer. Never treat **close()** as an "auto commit" for unprocessed receives.

### Framework-managed lifecycles differ from raw code

If using a Spring JMS listener container or an application server-managed ConnectionFactory, the framework may supply the Connection/Session, transaction, and auto-close at the end of a callback. Do not arbitrarily call **close()** on a Connection shared by the framework, or retain a Session past the callback's lifetime, as doing so can interrupt other consumers. Identify **who owns the object**: your code, the container, or the pool. JMS scoping rules still apply even when the object lifecycle is managed automatically.

## 11. Experiments to distinguish object roles

| Experiment | Single change | What to observe |
| --- | --- | --- |
| Unconnected factory | Create factory while broker is down, without calling createConnection | Factory creation may succeed; proves connectivity has not yet been verified |
| Unstarted Connection | Send + commit via producer Session; consumer receive with timeout before start | No delivery to consumer on a stopped Connection |
| Start delivery | Call **connection.start()** after creating consumer | Consumer can receive waiting messages |
| Two Sessions | Sender commits, receiver rolls back | Sent message stays on broker; un-ACKed receive can redeliver |
| Client ACK | Receive two messages on the same Session, then ACK the second message | Recognize that ACK covers messages already consumed in the Session |
| One Session shared across threads | Try simulating concurrency in an isolated environment | Observe invalid API usage/broken transaction isolation; never use as a production solution |
| Connection.close before commit | Receive in a transacted Session then close | Incomplete message may reappear |
| JMSContext autoStart | Compare **setAutoStart(false)** and default | Notice the start control difference vs the classic Connection API |
| Wrong user/destination | Use a user without send/consume permissions | Connection authentication may succeed while operations on the destination are rejected |
| Broker loss after receive | Drop connection before session.commit() | Redelivery may occur; requires eventId and DB idempotency |

Any test of Session concurrency must be carried out cautiously because violating the thread-safety contract can cause provider-dependent behavior; a "worked once" result does not validate concurrent Session sharing.

### Illustration of verifying delivery before start

Question: **"Can a producer send when the Connection has not started?"**

In the classic JMS API, you can create a producer, **send()**, **commit()**, and only then **start()** the Connection. While the Connection has not started, calling **consumer.receive(timeout)** will not return the message for processing just because the send succeeded. Only when **start()** is called is delivery allowed to begin.

Calling **start()** does not make the broker re-route messages or alter queue durability. It controls delivery state to consumers belonging to the Connection. Committed messages reside at the corresponding destination and can wait for a consumer.

### Illustration of verifying independent Session transactions

Question: **"If Connection C has Sessions A and B, does calling A.commit() ACK a message on B?"**

No. A JMS transaction is scoped per Session. Doing **B.receive(M2)** followed by **A.commit()** does not mean M2 is ACKed. B must call **commit()** or **rollback()** itself. This is why worker concurrency designs must never use a single "Connection committed" flag to track all messages.

## 12. Differences across Classic, Artemis, and modern APIs

| Aspect | ActiveMQ Classic in examples | Artemis in examples | General principle |
| --- | --- | --- | --- |
| Provider factory | **org.apache.activemq.ActiveMQConnectionFactory** | **org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory** | Creates client connections per configuration |
| Example namespace | **javax.jms** with Classic 5.x | **jakarta.jms** with Artemis Jakarta client | Do not mix binary APIs arbitrarily |
| Connection | **factory.createConnection()** | **createConnection()** or **createContext()** | Connecting and authenticating carry cost/lifecycle |
| Session | **connection.createSession(...)** | Same, or encapsulated in **JMSContext** | ACK/transaction belongs to the session scope |
| Starting receive | **connection.start()** | **connection.start()**; JMSContext usually auto-starts | Delivery state is distinct from send and commit |
| Default routing | Queue/Topic per Classic | Queue/Topic may map to ANYCAST/MULTICAST | Consumer must use the matching destination |
| Failover/HA | Configuration and capabilities vary by release/client | Configuration and capabilities vary by release/client | Reconnect does not automatically yield an exactly-once business result |

Do not use these examples to infer that **all Classic clients are javax.jms** or **all Artemis clients are jakarta.jms**. The ecosystem has multiple versions and artifacts compatible with different API generations. Choose **broker release → JMS client artifact → package imports → JDK** as one consistent set.

### Mapping for readers using Spring JMS

If using **JmsTemplate** or a listener container, the three underlying objects still exist, but the framework manages them:

~~~text
Configured ConnectionFactory
          |
          v
Spring JmsTemplate / Listener Container
          |
          v
Borrow/create Connection -> Session -> Producer/Consumer
          |
          v
ACK/commit/rollback according to container transaction config
~~~

What needs verification when configuring the framework are **sessionTransacted**, acknowledge mode, listener error handling, concurrency, transaction manager, and connection/session caching. Do not assume **@JmsListener** by default creates a joint transaction with the database or guarantees exactly-once processing.

## 13. Common errors and how to isolate them

| Symptom | Likely area involved | Diagnostic step |
| --- | --- | --- |
| Factory instantiation succeeds but **createConnection()** fails | Wrong URL, broker not running, TLS or invalid credentials | Check endpoint, broker logs, and connector type |
| Producer can send but **receive()** always times out | Forgot **connection.start()**, wrong queue/selector, or send not committed | Check start state, Session mode, and destination |
| Message reappears after restart | Consumer received it but transacted Session did not commit | Inspect **commit()/rollback()** boundary and DB state |
| ACK one message and multiple messages in batch disappear | **CLIENT_ACKNOWLEDGE** confirms consumed receives in the same Session | Check how many messages were consumed on that Session |
| Multiple threads sometimes commit the wrong work/receive strangely | Session used concurrently | Separate Sessions per worker and verify lifecycle |
| App has multiple consumers that all stop together | **connection.stop()/close()** called on a shared Connection | Identify Connection owner and impact on all Sessions |
| Creating consumer starts receiving immediately without calling start | **JMSContext autoStart** | Check **setAutoStart(false)** |
| Broker restart causes duplicate processing | ACK/transaction not successfully confirmed before failure | Use eventId/idempotency in business logic |
| Classic/Artemis client fails to compile | Mixed **javax.jms** and **jakarta.jms** or wrong artifact | Verify Maven dependencies, packages, and release |
| Connection closed/pooled yet listeners remain hung | Framework-managed lifecycle or unfinished callbacks | Check ownership and shutdown sequence |
| Too many Connections created, many sockets on broker | Creating Connection/Session per message | Use managed lifecycle and tune pool/concurrency with measurement |

### Three questions for JMS code review

1. **Where is the Factory created and configured?** Is it reused properly, configured appropriately for secrets/TLS/failover, and does the code distinguish configuration from an actual connection?
2. **Who owns the Connection and calls start/close?** Every Session/consumer attached to that Connection is affected by start/stop/close; can any listener be closed unexpectedly?
3. **Does the Session belong to a single processing flow and commit/rollback at the right time?** Are side effects durable before JMS ACK, and is duplicate processing prevented upon redelivery?

## 14. Remembering the boundaries of responsibility

**ConnectionFactory** determines **how connections are created**; **Connection** determines **the lifecycle and when delivery is permitted**; **Session** determines **operation context, ordering, ACK, and transactions**. Having multiple Sessions on one Connection does not make those Sessions share a transaction, and having a started Connection does not make messages automatically complete business work. With JMSContext, those responsibilities still exist even though the API is simplified.

When writing Java producers/consumers for **ActiveMQ Classic** or **Artemis**, check the lifecycle in order: **factory → connection/context → session mode → producer/consumer → start if needed → send/receive → commit/ack or rollback → close**. By placing responsibility boundaries correctly, you easily catch missing starts, committing the wrong Session, sharing Sessions across threads, and duplicate processing when the broker redelivers messages.
