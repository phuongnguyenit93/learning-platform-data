# OpenWire in ActiveMQ Classic and Artemis Compatibility

> **Chapter:** Connection Protocols  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — learning Apache ActiveMQ Classic and Artemis for asynchronous messaging with queues, topics, routing, and JMS; practicing Java producers/consumers, acknowledgment, transactions, redelivery, DLQ, security, and reliable broker operations.  
> **Lesson focus:** Understand what OpenWire is as a protocol, how Classic clients use OpenWire to communicate with a broker, how Artemis accepts OpenWire, and the limits of **keeping the client unchanged while swapping the broker**. Java examples use `javax.jms` from ActiveMQ Classic 5.x and an Artemis broker with OpenWire enabled.

## 1. Expected Outcomes

After this lesson, you can:

1. Explain that **JMS API**, **OpenWire wire protocol**, **TCP/TLS transport**, and **broker** are separate layers; do not equate port 61616 with any single protocol.
2. Configure the OpenWire port on ActiveMQ Classic using `transportConnector` and on Artemis using a Netty `acceptor` with `protocols=OPENWIRE`.
3. Reuse `org.apache.activemq.ActiveMQConnectionFactory` and `javax.jms` unchanged to send/receive on a queue in Classic **or** Artemis, switching broker addresses via configuration.
4. Distinguish **connection protocol compatibility** from **full broker behavior equivalence**: queues/topics, routing, Virtual Topics, advisories, durable subscriptions, selectors, failover, and storage configuration may require changes.
5. Verify connections, persistent message delivery, transactions, rollback/redelivery, and error diagnosis after switching brokers.
6. Identify security and operational requirements that must be re-tested before migrating a real application to Artemis.

## 2. What Is OpenWire — At Which Exact Layer?

**OpenWire** is a **wire protocol** (*over the network*) developed by ActiveMQ. ActiveMQ Classic uses OpenWire for native clients (especially Java JMS clients); data is encoded into commands/frames to send over a transport such as TCP. Besides Java, corresponding client libraries for .NET/C++ can also implement OpenWire.

Visualize the API call flow of a Java program:

```mermaid
flowchart LR
    A["Java Application<br/>JMS API"] --> B["ActiveMQ Classic client<br/>ActiveMQConnectionFactory"]
    B --> C["OpenWire encode / decode"]
    C --> D["TCP or TLS"]
    D --> E{"Broker"}
    E --> F["ActiveMQ Classic<br/>TransportConnector"]
    E --> G["Artemis<br/>Netty Acceptor OPENWIRE"]
    F --> H["Classic queue/topic<br/>message store"]
    G --> I["Artemis address + queue<br/>anycast/multicast"]
```

Four concepts to separate:

| Concept | Example | Role |
|---|---|---|
| **Application API** | `javax.jms.Connection`, `Session`, `MessageProducer` | How Java code expresses connections, send/receive, ack, transactions |
| **Client library** | `org.apache.activemq:activemq-client:5.19.12` | Implements the JMS API and OpenWire for Classic applications |
| **Wire protocol** | `OpenWire` | Format of commands, message metadata, session/data exchange between client and broker |
| **Transport** | `tcp://host:61616`, `ssl://host:61617` | How bytes move over the network; TLS adds channel security |
| **Broker/server** | Classic or Artemis | Interprets commands, authenticates, routes, persists to journal/store, dispatches messages to consumers |

**JMS does not mandate a wire protocol.** Two applications both using JMS does not mean their network packets are compatible. Native Artemis clients use the **Artemis Core protocol** (even though they also expose a JMS/Jakarta Messaging API); Classic clients use **OpenWire**. Artemis includes a module that handles OpenWire, so a **Classic client** can connect to an **Artemis broker** while still sending OpenWire commands. This does not mean Artemis is "running Classic internally."

Official Artemis 2.57.0 documentation confirms that OpenWire can accept connections from ActiveMQ OpenWire JMS client libraries **5.12.x and later**. When changing brokers, pin and test the **actual client version** you use; do not assume very old clients or Classic-specific extensions will be fully compatible.

### 2.1. What Happens When a Classic Client Connects

A typical connection can be illustrated conceptually:

```text
Java application          Classic JMS client           Classic / Artemis broker
       |                          |                              |
       | createConnection()       |                              |
       |------------------------->| TCP connection               |
       |                          |----------------------------->|
       |                          | OpenWire WireFormatInfo      |
       |                          |<---------------------------->|
       |                          | negotiate version/capabilities
       |                          | ConnectionInfo, session ...  |
       |                          |----------------------------->|
       | start(), send(), receive | OpenWire Message/Command     |
       |------------------------->|<---------------------------->|
       | commit()/rollback()/ack  | protocol commands/response   |
       |------------------------->|<---------------------------->|
```

In OpenWire, client and broker exchange wire format information (such as `WireFormatInfo`) to negotiate capabilities and the protocol version supported by both sides. Commands to open connections, create sessions, create producers/consumers, send messages, or acknowledge are then encoded/decoded accordingly.

**OpenWire handshake differs from TCP/TLS handshake.** "TCP connection succeeded" only proves a socket reached the host/port. It does not prove the peer accepts OpenWire, has authenticated the client, or that a JMS producer has permission to send to the destination.

OpenWire includes parameters for **inactivity monitoring** and keepalive to detect connections that stop exchanging data. Values can be negotiated between the two sides; do not disable monitoring simply to mask timeout errors without checking the network, GC pauses, broker load, and processing time.

### 2.2. Must Port 61616 Be OpenWire?

No. **61616 is a commonly used port, not a protocol name**.

- On a common ActiveMQ Classic setup, the `transportConnector` `tcp://...:61616` carries OpenWire.
- On Artemis, a Netty acceptor `tcp://...:61616` can accept **multiple protocols on the same port** via protocol detection. To restrict it to OpenWire only, add `protocols=OPENWIRE`.
- Port `8161` usually serves administration/web console; it is not an OpenWire TCP endpoint for `ActiveMQConnectionFactory` to send messages.
- An open TCP port in a firewall can still point to the wrong broker, wrong protocol, or wrong TLS mode.

## 3. ActiveMQ Classic: `transportConnector` Serving OpenWire

In Classic, client-facing connectors are typically configured in `conf/activemq.xml`. Example **fragment** inside `<broker>`:

```xml
<transportConnectors>
  <transportConnector
      name="openwire"
      uri="tcp://0.0.0.0:61616" />
</transportConnectors>
```

Explanation:

- `name="openwire"` is the administrative name of the connector; compatibility comes from the actual transport/wire format, not just the name.
- `tcp://0.0.0.0:61616` listens on all interfaces. In a local lab, you can use `127.0.0.1` to limit direct access or restrict port publishing in Docker/network config.
- Clients on other machines use a **reachable IP/DNS** (for example `tcp://broker.example.internal:61616`), **not** `0.0.0.0` as the connection host.
- If Classic already has `<transportConnectors>`, edit/replace the existing connector rather than declaring duplicate ports.
- In XML files, query parameters joined with `&` must be XML-escaped as `&amp;`; this is a common configuration mistake when copying multi-parameter URIs verbatim.

Java clients typically initialize as:

```java
import org.apache.activemq.ActiveMQConnectionFactory;

ActiveMQConnectionFactory factory =
    new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");
```

The `tcp://` URI is a **transport URI** understood by the Classic client. There is no separate `openwire://` syntax in default examples. Failover transport can be configured on the client with `failover:(tcp://...,...)` (see Section 9).

**Do not confuse with VM transport:** Classic's `vm://` connects to an embedded/in-JVM broker using an in-process mechanism. `vm://localhost` is not a substitute OpenWire TCP URI for connecting to an Artemis broker on another machine.

## 4. Artemis: Accepting OpenWire via Netty Acceptor

Artemis does not use Classic's `transportConnector`. An Artemis broker defines `<acceptors>` in `etc/broker.xml` inside the broker instance. Each acceptor configures the transport and allowed protocol list.

### 4.1. Enabling OpenWire on a Dedicated Port

Fragment **inside `<core>` / `<acceptors>` of an existing `broker.xml`**:

```xml
<acceptors>
  <acceptor name="openwire-only">tcp://0.0.0.0:61616?protocols=OPENWIRE</acceptor>
</acceptors>
```

`protocols=OPENWIRE` tells this acceptor to accept OpenWire. If you already have an acceptor listening on 61616, **edit the existing acceptor or choose another port**—do not add two acceptors on the same port.

**Pitfall:** Putting an OpenWire listening URI inside Artemis's `<connectors>` section is the wrong purpose. An `acceptor` receives **inbound** connections; a `connector` describes an endpoint for Artemis or another component to create **outbound** connections.

### 4.2. Artemis Can Accept Multiple Protocols on One Port

Example of an acceptor accepting both OpenWire and Core:

```xml
<acceptor name="messaging">tcp://0.0.0.0:61616?protocols=CORE,OPENWIRE</acceptor>
```

If you **omit** the `protocols` parameter, protocol modules installed in the Artemis broker can be accepted on that acceptor per default configuration.

```xml
<acceptor name="multi-protocol">tcp://0.0.0.0:61616</acceptor>
```

This is why two clients both connecting to `tcp://host:61616` can use **different wire protocols**:

```text
Classic javax.jms client ── OpenWire ──┐
                                      ├─ Artemis acceptor :61616
Artemis Core/JMS client ── Core ───────┘
```

The broker detects and handles the matching protocol; **Artemis Core does not turn into OpenWire** just by sharing TCP/port.

### 4.3. Minimal Configuration to Test Queues and Topics

Artemis uses the **address, queue, routing type** model: `anycast` for competing consumers, `multicast` for pub/sub. On a Classic broker, JMS programs usually only need a `Queue` or `Topic` name; when moving to Artemis, ensure the corresponding address/queue exists properly.

`broker.xml` configuration fragment placed **inside the existing `<addresses>` element**:

```xml
<address name="lab.openwire.orders">
  <anycast>
    <queue name="lab.openwire.orders" />
  </anycast>
</address>

<address name="lab.openwire.events">
  <multicast />
</address>
```

- `lab.openwire.orders` is the JMS Queue in the Java example below. The `lab.openwire.orders` queue receives messages via **anycast**.
- `lab.openwire.events` is a JMS Topic (multicast address); the broker can create subscription queues when topic consumers connect.
- Manual configuration ensures predictable lab behavior **even when auto-create is disabled**. If the environment already has an address/queue with the same name, check its routing type and avoid duplicates.
- Avoid mixing a JMS queue and a JMS topic with the **exact same string name** unless you have explicitly designed and tested the routing impact.

Artemis also supports auto-creating addresses/queues on client demand depending on `address-settings`, but this should not be assumed as a universal guarantee across all environments.

### 4.4. Brief Configuration Comparison

| Aspect | Classic | Artemis |
|---|---|---|
| OpenWire endpoint | `<transportConnector uri="tcp://..."/>` | `<acceptor>tcp://...?protocols=OPENWIRE</acceptor>` |
| Typical location | `conf/activemq.xml` | Instance `etc/broker.xml` |
| Multiple protocols on one port | Classic has `auto://` mode on supported versions | Multi-protocol Netty acceptor |
| JMS Queue | Classic queue destination | Address and queue, typically anycast |
| JMS Topic | Classic topic destination | Multicast address and subscription queues |
| Native Java client | `org.apache.activemq.ActiveMQConnectionFactory`, OpenWire | `org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory`, Core |
| Keeping Classic JMS client for new broker | Uses Classic client | **Possible** to reuse the same Classic client via Artemis OpenWire acceptor |
| Message store | Classic KahaDB/JDBC per config | Artemis journal/JDBC per config |

**Client compatibility is not storage-file compatibility.** Do not copy Classic's KahaDB files straight into the Artemis journal directory expecting Artemis to recover queues. The brokers use different storage mechanisms; migrating data requires verified migration tools/procedures or a bridge/application forwarder.

## 5. Choosing a Client Library: Keep OpenWire or Move to Core?

Three common approaches:

| Java Application | Dependency/API | Actual Wire Protocol | When to Choose |
|---|---|---|---|
| Classic JMS client → Classic broker | `activemq-client`, `javax.jms` | OpenWire | Existing Classic system |
| **Classic JMS client → Artemis broker** | **Keep `activemq-client` and `javax.jms`** | **OpenWire** | Phased broker migration, minimizing client code changes |
| Artemis native JMS client → Artemis broker | `artemis-jms-client` or `artemis-jakarta-client` per API generation | Artemis Core | Intentionally migrating to the native client and Artemis features/release cycle |

**Keeping the same Java source when switching brokers** only holds insofar as the program uses standard JMS APIs and features supported by the Artemis OpenWire handler. If the application heavily relies on Classic-specific features (advisories, Virtual Topics, network-of-brokers, custom policies, plugins, JMX configs, unusual transport URIs), each feature must be checked individually.

**Namespace easily confused:**

- The Classic 5.x Java client in this lesson uses `javax.jms.*`.
- Artemis's `artemis-jakarta-client` library uses `jakarta.jms.*`; this is a different API/client line.
- Do not swap the Classic dependency for Artemis Jakarta while keeping `javax.jms` imports and expect Maven to compile. Update both the API namespace and connection factory according to the actual dependency if you decide to switch clients.
- Java/JMS code may look similar, but the **wire protocol** is not the same.

## 6. Java JMS Lab: Same Client, Two Brokers

This experiment uses **a single Java file**. First connect to a Classic broker with an OpenWire connector; then **change the `BROKER_URL` and credential environment variables** to connect to an Artemis broker with `OPENWIRE` enabled. The goal is to verify real wire compatibility without rewriting the producer/consumer.

**Prerequisites:**

- JDK 17, Maven 3.9+.
- An ActiveMQ Classic broker (compatible with the client version) and/or an Artemis broker with an OpenWire acceptor running; if both use host port 61616, run only one broker at a time during testing or assign a separate port to each broker.
- Queue `lab.openwire.orders` exists or can be auto-created, and policies allow send/consume.
- Username/password (if required by the broker) provided via environment variables, never hardcoded.
- This is a simple lab with no other consumers running on the same queue to avoid interfering with results.

### 6.1. Maven Project

Use the `pom.xml` below in an experimental Maven Java project **outside the lesson content files**:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
              https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>demo.messaging</groupId>
  <artifactId>openwire-compatibility-lab</artifactId>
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

Pick an `activemq-client` version **verified compatible** with your environment; `5.19.12` is a concrete pinned example. Do not change Maven coordinates just because the broker switched from Classic to Artemis: that is precisely what this lab verifies.

### 6.2. Producer + QueueBrowser + Transacted Consumer

Create `src/main/java/demo/OpenWireProbe.java`:

```java
package demo;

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

import org.apache.activemq.ActiveMQConnectionFactory;

import java.util.Enumeration;

public final class OpenWireProbe {
    private static final String QUEUE = "lab.openwire.orders";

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
                case "send" -> {
                    if (args.length != 2) {
                        usage();
                        return;
                    }
                    send(connection, args[1]);
                }
                case "browse" -> browse(connection);
                case "receive-commit" -> receive(connection, true);
                case "receive-rollback" -> receive(connection, false);
                default -> usage();
            }
        } finally {
            connection.close();
        }
    }

    private static void send(Connection connection, String orderId)
            throws JMSException {
        Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
        try {
            Queue queue = session.createQueue(QUEUE);
            MessageProducer producer = session.createProducer(queue);

            try {
                producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                producer.setTimeToLive(0L);

                TextMessage message =
                        session.createTextMessage("OrderPlaced:" + orderId);
                message.setStringProperty("eventType", "OrderPlaced");
                message.setStringProperty("orderId", orderId);
                message.setJMSCorrelationID("flow-" + orderId);

                producer.send(message);
                session.commit();

                System.out.println("SENT orderId=" + orderId);
                System.out.println(
                        "JMSMessageID=" + message.getJMSMessageID());
            } finally {
                producer.close();
            }
        } catch (JMSException | RuntimeException failure) {
            session.rollback();
            throw failure;
        } finally {
            session.close();
        }
    }

    private static void browse(Connection connection) throws JMSException {
        Session session = connection.createSession(
                false, Session.AUTO_ACKNOWLEDGE);
        try {
            Queue queue = session.createQueue(QUEUE);
            QueueBrowser browser = session.createBrowser(queue);

            try {
                Enumeration<?> cursor = browser.getEnumeration();
                int count = 0;

                while (cursor.hasMoreElements()) {
                    Message message = (Message) cursor.nextElement();
                    System.out.println("QUEUED orderId="
                            + message.getStringProperty("orderId")
                            + ", id=" + message.getJMSMessageID()
                            + ", persistent="
                            + (message.getJMSDeliveryMode()
                               == DeliveryMode.PERSISTENT));
                    count++;
                }

                System.out.println("BROWSED count=" + count);
            } finally {
                browser.close();
            }
        } finally {
            session.close();
        }
    }

    private static void receive(Connection connection, boolean commit)
            throws JMSException {
        Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);

        try {
            Queue queue = session.createQueue(QUEUE);
            MessageConsumer consumer = session.createConsumer(queue);

            try {
                Message message = consumer.receive(5000L);
                if (message == null) {
                    System.out.println("NO_MESSAGE");
                    session.rollback();
                    return;
                }

                System.out.println("RECEIVED orderId="
                        + message.getStringProperty("orderId")
                        + ", redelivered=" + message.getJMSRedelivered());

                if (commit) {
                    // Demo: real business logic must handle idempotency
                    // and persist results durably before committing.
                    session.commit();
                    System.out.println("COMMITTED");
                } else {
                    session.rollback();
                    System.out.println("ROLLED_BACK");
                }
            } finally {
                consumer.close();
            }
        } catch (JMSException | RuntimeException failure) {
            session.rollback();
            throw failure;
        } finally {
            session.close();
        }
    }

    private static void usage() {
        System.out.println("send <orderId>");
        System.out.println("browse");
        System.out.println("receive-commit");
        System.out.println("receive-rollback");
    }
}
```

**Important points:**

- `ConnectionFactory` is the **Classic client**, so it still emits OpenWire whether the server is Classic or Artemis.
- `Session.SESSION_TRANSACTED` with `session.commit()` finalizes sending/consuming **within the JMS session**. An external SQL transaction does not automatically commit together with JMS.
- `DeliveryMode.PERSISTENT` requests durable messages, but surviving a restart also depends on persistence, store, queue durability, and broker configuration.
- `QueueBrowser` lets you inspect messages without acknowledging them, useful for observing without consuming.
- `receive-rollback` explicitly rolls back, allowing the broker to redeliver; timing and attempt count depend on the client/broker redelivery policy.
- `JMSCorrelationID` is for tracing a flow; it does not replace the `orderId`/idempotency key needed to prevent duplicate side effects.

This program demonstrates **messaging within a single broker per run**, not bridging messages between two brokers. A message sent to Classic will not automatically appear in Artemis simply by changing `BROKER_URL`.

### 6.3. Running Against ActiveMQ Classic

On Linux/macOS:

```bash
export BROKER_URL='tcp://127.0.0.1:61616'
export BROKER_USER='labuser'
export BROKER_PASSWORD='lab-password'

mvn -q compile exec:java '-Dexec.mainClass=demo.OpenWireProbe' '-Dexec.args=send classic-001'
mvn -q compile exec:java '-Dexec.mainClass=demo.OpenWireProbe' '-Dexec.args=browse'
mvn -q compile exec:java '-Dexec.mainClass=demo.OpenWireProbe' '-Dexec.args=receive-rollback'
mvn -q compile exec:java '-Dexec.mainClass=demo.OpenWireProbe' '-Dexec.args=receive-commit'
mvn -q compile exec:java '-Dexec.mainClass=demo.OpenWireProbe' '-Dexec.args=browse'
```

Replace `labuser`/`lab-password` only with real credentials for your **test broker**. If your current Classic broker allows anonymous access, you can unset `BROKER_USER` so the program calls the zero-argument `createConnection()`.

Expected output with an empty queue and no other consumers:

1. `send` prints `SENT orderId=classic-001`.
2. `browse` prints `BROWSED count=1` and `persistent=true`.
3. `receive-rollback` receives without acking; redelivery may be delayed per configured policy.
4. `receive-commit` receives and commits (wait for the message to be ready; if redelivery delay is large, re-run after an appropriate wait).
5. The final `browse` prints `BROWSED count=0` if no other backlog exists.

**Why does rollback not mean "message immediately redelivered within 5 seconds"?** The broker/client may apply redelivery delay, maximum redeliveries, or DLQ routing. If you see `NO_MESSAGE` after rollback, check the delay interval, queue depth, DLQ, and logs; do not jump to concluding protocol incompatibility.

### 6.4. Running Against Artemis with the Same JAR and Source

Configure Artemis to accept `protocols=OPENWIRE` on the chosen port and have anycast queue `lab.openwire.orders` as in Section 4. If Classic and Artemis run on the same machine, map Artemis to a **different host port** (such as `61626`) while the container/broker can still listen on 61616 internally. Change the environment variables:

```bash
export BROKER_URL='tcp://127.0.0.1:61626'
export BROKER_USER='artemis-lab-user'
export BROKER_PASSWORD='artemis-lab-password'

mvn -q compile exec:java '-Dexec.mainClass=demo.OpenWireProbe' '-Dexec.args=send artemis-001'
mvn -q compile exec:java '-Dexec.mainClass=demo.OpenWireProbe' '-Dexec.args=browse'
mvn -q compile exec:java '-Dexec.mainClass=demo.OpenWireProbe' '-Dexec.args=receive-commit'
mvn -q compile exec:java '-Dexec.mainClass=demo.OpenWireProbe' '-Dexec.args=browse'
```

You do not have to change `new ActiveMQConnectionFactory(url)`, `javax.jms` imports, or the `activemq-client` dependency. This is **practical proof of OpenWire compatibility at the client layer**.

If only **one** broker is running on port 61616, use `BROKER_URL=tcp://127.0.0.1:61616`. Do not create the illusion of "the same queue" across two brokers: distinguish them by host, port, credentials, broker name/node ID, and management console.

### 6.5. Lab Results Table to Fill In

| Test | Classic | Artemis Accepting OpenWire | Conclusion |
|---|---|---|---|
| `createConnection()` succeeds | Record PASS/FAIL | Record PASS/FAIL | Verifies network, protocol, auth |
| `send` persistent + commit | Record result | Record result | Client calls the same API |
| `browse` shows matching `orderId` | Record result | Record result | Queue routing configured properly |
| `receive-commit` removes message from queue | Record result | Record result | Transacted JMS consumption works |
| `receive-rollback` enables redelivery | Record timing | Record timing | Broker/client policies may differ |
| Restart broker, check unacked message | Record result | Record result | Durability depends on broker store |
| Disable send/consume permissions | Record exact error | Record exact error | ACLs differ but must be enforced |
| Wrong `protocols` or TLS | Record error | Record error | TCP reachability alone is not enough for JMS |

**Results must be recorded from a real environment**; do not mark PASS simply because the sample compiles or the console opens.

### 6.6. Equivalent Example on PowerShell

On Windows PowerShell, set environment variables analogously:

```powershell
$env:BROKER_URL = 'tcp://127.0.0.1:61616'
$env:BROKER_USER = 'labuser'
$env:BROKER_PASSWORD = 'lab-password'

mvn -q compile exec:java '-Dexec.mainClass=demo.OpenWireProbe' '-Dexec.args=send PS-001'
mvn -q compile exec:java '-Dexec.mainClass=demo.OpenWireProbe' '-Dexec.args=browse'
```

Never store production passwords in code, `pom.xml`, logs, or terminal screenshots. For real systems, use secret management and restrict shell/log access.

## 7. JMS Topics and Durable Subscriptions When Switching from Classic to Artemis

Compatibility is not just about queues. An application using a JMS Topic must verify **subscription lifetime** when changing brokers.

- **Non-durable subscriber:** receives messages only while the subscription is active; messages published while offline may not be retained.
- **Durable subscriber:** a previously created subscription can receive matching messages published while the client was offline upon reconnecting, subject to persistence, expiration, and broker config.
- **Client ID + subscription name:** key identifiers for traditional durable subscriptions; changing the name/ID can create a different logical subscription, leaving old backlog unread.
- **Artemis:** topics are typically mapped to a multicast address with subscription queues; durable queues and subscription names must be verified via management tools when changing brokers.

Example Java **`javax.jms`** fragment for a separate program, assuming an existing Classic JMS `connection` with a new ID not currently used by another client:

```java
// Client ID must be configured before connection.start().
connection.setClientID("billing-app");
connection.start();

Session session =
    connection.createSession(false, Session.CLIENT_ACKNOWLEDGE);
Topic topic = session.createTopic("lab.openwire.events");

MessageConsumer subscriber =
    session.createDurableSubscriber(topic, "billing-subscription");

try {
    Message event = subscriber.receive(5000);
    if (event != null) {
        // Only ack after completing required work.
        event.acknowledge();
    }
} finally {
    subscriber.close();
    session.close();
}
```

To test offline backlog, **initialize the durable subscription first**, disconnect the consumer, publish a persistent message to the topic with another publisher, then reconnect using the **same client ID and subscription name**. Verify whether each broker retains and replays the expected message.

**Note on `CLIENT_ACKNOWLEDGE`:** `acknowledge()` can acknowledge **all consumed messages in the session**, not just a single individual message. The example receives only one message to avoid confusion; real applications must manage sessions and acknowledgment boundaries carefully. If you need strict group-by-group rollback/commit control, use a transacted session.

In Artemis, you can inspect the subscription queues under the multicast address `lab.openwire.events`. Do not guess queue names from subscriber names without checking the protocol mapping and broker version.

## 8. When "OpenWire Works" Still Isn't Equivalent to Classic: Feature-by-Feature Checks

OpenWire lets Classic clients send/receive; applications may also depend on behaviors beyond basic JMS:

| Feature Area | What to Check When Moving to Artemis |
|---|---|
| Queues and competing consumers | Anycast address/queue properly configured; auto-create, prefetch, dispatch, completion order |
| Topics and durable subscriptions | Multicast address, subscription queues, client ID, selectors, offline backlog, expiration |
| JMS selectors | Filtered at consumer or queue; changing when filtering occurs can alter message counts |
| Persistent messages | Store/journal, sync, TTL, ack/transactions, volume/DB, recovery after restart |
| Client-side redelivery | Redelivery delay, max attempts, poison ack, DLQ mapping, and observed outcomes |
| Advisory topics | Artemis creates/supports advisories per OpenWire config; visibility/monitoring may differ |
| Classic Virtual Topics | Must **translate destinations** to Artemis FQQN/multicast queues or update consumer names |
| Temporary destinations | Permissions to create/delete temporary queues, reply-to, request/reply, and connection lifecycle |
| Failover URI | Whether Classic client reconnects, which broker holds queues/backlog, in-flight send/ack |
| Classic-only extensions | KahaDB config, transport-specific options, Network of Brokers, JMX/plugins, composite destinations; do not assume 1:1 support |

This is a **behavior-testing checklist**, not a claim that Artemis lacks these features. Artemis has other mechanisms that address the same needs, but they require configuration and verification.

### 8.1. The Trickiest Point: Classic Virtual Topics

A Classic application might do:

```text
producer sends to Topic:   VirtualTopic.Orders
consumer reads Queue:      Consumer.Billing.VirtualTopic.Orders
```

In Classic, a Virtual Topic interceptor copies messages to group queues following a naming convention. Artemis uses a multicast address `VirtualTopic.Orders` and a subscription queue `Consumer.Billing.VirtualTopic.Orders` under that address. To let Classic consumers **keep their existing queue name**, Artemis can configure the OpenWire option `virtualTopicConsumerWildcards`.

Example **acceptor fragment** (URL-encoding special characters):

```xml
<acceptor name="openwire">tcp://0.0.0.0:61616?protocols=OPENWIRE;virtualTopicConsumerWildcards=Consumer.*.%3E%3B2</acceptor>
```

Option meaning:

- Expression before encoding: `Consumer.*.>;2`.
- `%3E` is `>` and `%3B` is `;`, encoded for valid acceptor URI syntax.
- `2` indicates the number of leading segments used to identify consumer queues in the translation rule.
- For example, a consumer request for `Consumer.Billing.VirtualTopic.Orders` is translated to **FQQN**:

```text
VirtualTopic.Orders::Consumer.Billing.VirtualTopic.Orders
```

In Artemis, `address::queue` is the Fully Qualified Queue Name (FQQN) syntax. This is **destination name translation** for legacy client compatibility; the broker still needs an appropriate address/queue and multicast structure, created either automatically per policy or manually:

```xml
<address name="VirtualTopic.Orders">
  <multicast>
    <queue name="Consumer.Billing.VirtualTopic.Orders" />
  </multicast>
</address>
```

In real configuration, this address fragment sits **inside `<addresses>`**, while `virtualTopicConsumerWildcards` sits on the OpenWire acceptor. Those are two separate locations.

If you can modify the client, an alternative is to have the consumer use the FQQN `VirtualTopic.Orders::Consumer.Billing.VirtualTopic.Orders` directly, avoiding server-side translation from the Classic queue name.

**Warning on changed semantics:** `selectorAware` in Classic Virtual Topics and `selectorAware` in Artemis mapping may operate at **different filtering stages**. Artemis documentation notes that the mapping option `selectorAware=true` transfers the OpenWire consumer's selector to a **queue filter** when auto-creating the subscription queue, storing the filter on the queue binding. This is not simply flipping the same boolean and expecting offline-consumer behavior identical to Classic. Test messages when consumers are online/offline, when selectors change, and when queues already exist.

Reference documentation: [Artemis — Virtual Topics migration](https://artemis.apache.org/components/artemis/migration-documentation/VirtualTopics.html), [Artemis — OpenWire](https://artemis.apache.org/components/artemis/documentation/latest/openwire.html).

### 8.2. Advisory Topics: Seeing Unfamiliar Addresses Doesn't Mean the App Created Them

ActiveMQ Classic uses advisory topics for events such as connections, destinations, consumers, and producers. When Artemis accepts OpenWire, depending on configuration it can support advisories for legacy client compatibility; this causes extra advisory addresses/queues to appear in the management console.

The Artemis OpenWire acceptor has documented options:

```xml
<acceptor name="openwire">tcp://0.0.0.0:61616?protocols=OPENWIRE;supportAdvisory=true;suppressInternalManagementObjects=true</acceptor>
```

- `supportAdvisory=true` (default) allows creating/supporting advisories per the protocol handler.
- `supportAdvisory=false` disables advisories, which can break apps/tools that depend on them.
- `suppressInternalManagementObjects=true` (default) avoids registering internal advisory objects with the management service even while supporting advisories; disabling it makes them more visible.

If an application uses `AdvisorySupport` or watches advisory topics for coordination, **test the content, frequency, and subscribe permissions** rather than just checking that a similarly named destination exists.

### 8.3. Destination Cache and Inactivity Monitor

Artemis's OpenWire handler has the `openWireDestinationCacheSize` option (default 16, recommended to be a power of 2) to cache frequently accessed destinations:

```xml
<acceptor name="openwire">tcp://0.0.0.0:61616?protocols=OPENWIRE;openWireDestinationCacheSize=64</acceptor>
```

Do not raise it blindly without metrics: it is a lookup optimization cache; it **does not increase retention or queue durability** and will not cure producer timeouts caused by slow store/disk I/O.

OpenWire inactivity monitoring negotiates settings to detect idle connections, such as `maxInactivityDuration` and initial delay. If applications disconnect during GC pauses or broker congestion, measure timings from logs/tracing and review network/TLS keepalives plus settings on **both client and acceptor**. Disabling keepalive/monitoring to "stabilize" connections can prevent timely detection of broken networks, leaving sessions hung or delaying failover.

## 9. Failover: Transport Reconnect Does Not Replace Business Recovery

Classic clients have a `failover:` URI:

```text
failover:(tcp://broker-a.internal:61616,tcp://broker-b.internal:61616)?randomize=false&maxReconnectAttempts=10
```

This URI is understood by the Classic client. It lets the client try broker addresses and reconnect after transport errors; **there is no magic auto-sync of journals/queues** between two servers that do not share/replicate state. If A and B are two independent brokers, reconnecting to B may lead to empty queues or messages in different states than on A.

With Artemis, HA/replication/shared-store architecture is managed by Artemis mechanisms. When using a **Classic OpenWire client**, test the exact failover URI your application uses and check:

1. Does the client detect disconnects and reconnect?
2. Does the new connection land on the active broker with the expected state?
3. Are consumers, durable subscriptions, and selectors restored as the app requires?
4. Can in-flight send/commit/ack operations during a disconnect yield an **uncertain** outcome?
5. Do idempotency keys and state reconciliation prevent double charges, duplicate invoices, or double notifications?

**Scenario:** a producer calls `send()`, the broker receives/persists the message, but the network response is lost. The client may see an exception or uncertain result. Retrying with a new business ID can cause duplicate side effects. Keep a **business idempotency key** and be able to look up results by that key.

Do not use infinite retries for every failure: distinguish auth errors, protocol mismatch, missing addresses, quota exhaustion, broker shutdown, and transient errors. Retries cannot fix static configuration errors.

## 10. OpenWire TLS, Authentication, and Authorization

**OpenWire itself does not encrypt the network channel.** For connections outside trusted private networks, use TLS with proper broker/client verification.

Configuration differences:

- **Classic:** has an SSL transport connector on the broker; Classic clients normally use `ssl://host:port` and configure an appropriate truststore/keystore.
- **Artemis:** the Netty acceptor must enable TLS with `sslEnabled` and key material configured; an OpenWire client still sends OpenWire **inside** that TLS channel. The client must use the corresponding TLS transport.
- Connecting a **plain TCP** client to a TLS-only port (or vice versa) will fail before the OpenWire handshake completes.
- TLS controls encryption and peer identity; **send/consume permissions** must still be defined separately on the broker.

Permission model for the lab queue:

| Principal/Service | Required Permissions | Permissions to Avoid |
|---|---|---|
| Order producer | Send to `lab.openwire.orders` | Reading/deleting queues, broker admin |
| Order worker | Consume corresponding queue, create subscription if required | Sending to unrelated destinations |
| Monitoring | Read-only metrics and status if using management API | Reading all message payloads unnecessarily |
| Administrator | Controlled changes to broker settings, roles, and policies | Using an admin account for everyday applications |

In Artemis, ACLs apply per address/queue and operation such as `send`, `consume`, `createDurableQueue`, `createNonDurableQueue`; in Classic, authorization uses its own model with read/write/admin destination operations. **Do not copy a Classic security file straight into Artemis and assume equivalence.**

**Note on serialized payloads:** If a Classic client uses `ObjectMessage` to send serialized Java objects, evaluate deserialization risks and allowlists/trusted packages; prefer `TextMessage`/`BytesMessage` with a controlled schema. Having Artemis accept OpenWire does not make unsafe Java serialization data safe.

## 11. Layered Diagnosis When Connections Fail

Diagnose from bottom to top to pinpoint where things fail instead of randomly tweaking parameters:

| Symptom | Layer to Check | How to Verify |
|---|---|---|
| `Connection refused` | Socket/port/process | Correct IP, port mapping, broker process, firewall, listener bind address |
| Socket connects, but JMS fails to open | Wire protocol/TLS | Does acceptor include `OPENWIRE`? Client `tcp://` vs `ssl://`? Is this the web console port? |
| `JMSSecurityException` / auth failure | Authentication/authorization | Broker user, password, roles, address/queue permissions, TLS identity |
| Send succeeds, but consumer sees nothing | Routing | Classic Queue vs Topic, Artemis anycast vs multicast, queue exists, selector, subscription |
| Producer commits, then message disappears after restart | Persistence/expiry | `PERSISTENT`, journal/store, disk/volume, TTL, consumer ack, DLQ |
| Rollback does not immediately redeliver | Redelivery policy | Backoff, max attempts, DLQ, queue delivering count |
| Many advisory destinations appear | OpenWire advisory | `supportAdvisory`, `suppressInternalManagementObjects`, client advisory usage |
| Classic VirtualTopic consumer runs, but queue is empty | Destination translation | `virtualTopicConsumerWildcards`, FQQN, multicast queue binding |
| Switched broker and got `ClassNotFoundException` | JVM dependencies | `activemq-client`, `javax.jms`, missing JAR/logging dependency, or mixed `jakarta.jms` |
| Reconnect causes duplicate processing | In-flight send/ack + retry | `JMSMessageID`, business ID, idempotency table, producer/consumer logs |
| Core client works, Classic client fails on same port | Protocol list | Acceptor has `protocols=CORE` without `OPENWIRE` |
| Many clients drop simultaneously | Resources/inactivity monitor | Broker load, GC, TCP keepalive, OpenWire inactivity settings |

### 11.1. Three Independent Checks

**Network check**, e.g. PowerShell:

```powershell
Test-NetConnection 127.0.0.1 -Port 61616
```

or Linux:

```bash
nc -vz 127.0.0.1 61616
```

These only verify **TCP reachability**.

**Protocol and authentication check** using the `OpenWireProbe` Java program above. Successful `createConnection()` and `send` give far stronger application-level proof than a TCP port scan.

**Routing and persistence check** via `browse`/`receive-commit`, management console, queue metrics, and broker logs. If logs report auth failure, tuning the journal is the wrong direction.

### 11.2. Logging When Tracing OpenWire Commands

Artemis documentation notes that `TRACE` logging can be enabled for:

```text
org.apache.activemq.artemis.core.protocol.openwire.OpenWireConnection
```

Note: OpenWire command logs may contain sensitive metadata and increase I/O, CPU, and log volume. Enable only temporarily with restricted read permissions and turn it off after collecting needed data. In Classic, logging configuration, wire-format tracing, and transport options use different mechanisms; do not copy Artemis logging categories verbatim into Classic.

## 12. Controlled Plan for Migrating a Classic Client to Artemis

If the goal is to **change the broker first**, keeping the OpenWire client reduces code changes. Still, any go-live decision must rest on concrete evidence:

1. **Inventory how the app uses JMS/OpenWire:** queues, topics, durable subscriptions, transactions/XA, selectors, advisories, temporary queues/reply-to, Virtual Topics, client failover URIs, redelivery, and message payloads.
2. **Stand up Artemis staging:** pin broker version, open `OPENWIRE` acceptor, configure anycast/multicast/queues, security, persistence, DLQ, paging, journal, disk quotas, and metrics.
3. **Keep Classic client/JARs initially:** run producer/consumer smoke tests and failure scenarios; do not change the broker, client API namespace, payload schema, and topology all at once, or root causes become hard to isolate.
4. **Compare contracts and behavior:** message properties, selectors, headers, correlation IDs, durable subscriptions, TTL, redelivery, dead-letter handling, queue depth, ordering/reprocessing, and delays.
5. **Inject deliberate failures:** restart the broker with persistent messages present; crash a consumer before ack; cut network during producer commit; test failover; test disk full/throttling in an isolated environment; verify idempotency.
6. **Plan backlog migration:** OpenWire compatibility **does not migrate KahaDB data automatically**; use supported bridges/migration procedures or a controlled drain following business order, with deduplication and a rollback plan.
7. **Shift traffic gradually:** monitor message age, queue depth, DLQ, OpenWire connection count, error rate/latency, disk usage, and duplicate side effects; define clear stop/rollback criteria.
8. **Only if desired**, separate the effort to migrate to a native Artemis/Core client or Jakarta Messaging to optimize architecture; that is a distinct migration step.

### 12.1. Scope of "Compatibility" to Document in Architecture Decisions

| Claim | Assessment |
|---|---|
| "Artemis accepts connections from Classic OpenWire JMS clients 5.12.x+" | **Supported by Artemis docs**, if the acceptor is configured properly |
| "I kept `ActiveMQConnectionFactory`, `javax.jms` and tested queue send/receive" | **Feasible**, must test against actual version/broker config |
| "Just changing the URL makes all Classic KahaDB messages appear in Artemis" | **False**: storage/data does not move automatically |
| "Same TCP port 61616 means the same wire protocol" | **False**: multi-protocol acceptors exist |
| "Artemis supports OpenWire, so all plugins, advisories, Virtual Topics, and network connectors behave like Classic" | **Cannot be assumed**; each feature requires mapping and testing |
| "JMS transactions guarantee SQL + broker exactly-once" | **False** for local transactions; requires idempotency/outbox or deliberate transaction architecture |
| "Failover URI means message state failover" | **False** if the target broker lacks corresponding state |

## 13. Exercises and Self-Check Questions

**Exercise 1 — Explain two clients sharing a port.** A Classic JMS client connects to `tcp://artemis:61616`, and an Artemis JMS client also connects to `tcp://artemis:61616`. Why can both work when the acceptor is multi-protocol?

**Answer:** Each client sends its own protocol framing (OpenWire or Core); Artemis has protocol-detection modules on the same TCP acceptor. Their JMS APIs may look similar, but their wire protocols differ.

**Exercise 2 — Misconfigured acceptor.** An Artemis broker has `protocols=CORE` on port 61616. A Classic client fails during handshake. What should be fixed?

**Answer:** Add `OPENWIRE` to the accepted protocol list (for example `protocols=CORE,OPENWIRE`) or open a separate OpenWire-only acceptor. Verify port/bind/TLS after changing configuration; do not replace `ActiveMQConnectionFactory` with Core if the goal is to keep the Classic client.

**Exercise 3 — Queue had data before switching brokers.** Classic held 500 unprocessed persistent messages in KahaDB. Changing `BROKER_URL` to Artemis with the same queue name shows 0 on browse. Why?

**Answer:** OpenWire compatibility only handles **client↔broker** protocol compatibility; a new Artemis instance does not automatically hold Classic's 500 messages. You need a backlog migration plan and processing-state verification.

**Exercise 4 — Classic Virtual Topic.** A legacy consumer uses `Consumer.Billing.VirtualTopic.Orders`. Give an example of the FQQN Artemis should receive after translation, along with the address and queue names.

**Answer:** `VirtualTopic.Orders::Consumer.Billing.VirtualTopic.Orders`, where the multicast address is `VirtualTopic.Orders` and the subscription queue is `Consumer.Billing.VirtualTopic.Orders`. You can use `virtualTopicConsumerWildcards=Consumer.*.%3E%3B2` or update the client to use the FQQN.

**Exercise 5 — Rollback and retry.** A consumer writes an order to the DB successfully, then loses connection before JMS commit. Upon reconnect, can the message be redelivered? Does OpenWire automatically prevent updating the DB twice?

**Answer:** It can be redelivered. No. A JMS local transaction protects JMS operations within the session; an external DB is not committed atomically with it. You must use an idempotency key, unique constraint/inbox, and proper transaction design.

**Exercise 6 — Verifying protocol safety.** TCP port 61616 is open, yet the client still cannot send. List at least four causes across different layers.

**Answer:** Wrong wire protocol list; TLS mismatch; wrong username/password; missing send permission; wrong queue/address or routing type; policy rejection due to resource limits.

**Exercise 7 — Choosing the lowest-risk migration step.** If the goal is to replace a Classic broker with Artemis while keeping the running Java service unchanged, what should be done first?

**Answer:** Keep the Classic OpenWire client dependency and `javax.jms` code, configure Artemis to accept OpenWire, verify queue/topic contracts, and test workload/error behavior in staging; separate the decision to move to the native Artemis client into a later step.

## 14. Key Takeaways

- **OpenWire is a wire protocol** of ActiveMQ Classic; it is distinct from the **JMS API**, TCP, and TLS.
- **Artemis accepts OpenWire** via a Netty acceptor, e.g., `tcp://...:61616?protocols=OPENWIRE`; Classic Java clients continue to use `org.apache.activemq.ActiveMQConnectionFactory`.
- **Artemis routing differs from Classic:** queues generally map to anycast and topics to multicast; destinations like Virtual Topics require translation/FQQN or client/config changes.
- **Connecting successfully is not enough:** you must test send, receive, commit, rollback, durable subscriptions, selectors, advisories, failover, security, persistence, DLQ, and backlog against real requirements.
- **Switching brokers does not migrate store/data.** Message durability, idempotency, and backlog migration are independent of wire compatibility.

## 15. References

1. [Apache ActiveMQ Classic — OpenWire](https://activemq.apache.org/components/classic/documentation/openwire) — protocol overview.
2. [Apache ActiveMQ Classic — Connection URIs](https://activemq.apache.org/components/classic/documentation/activemq-classic-connection-uris) — Classic client transports, URIs, and failover.
3. [Apache ActiveMQ Classic — Failover Transport](https://activemq.apache.org/components/classic/documentation/failover-transport-reference) — reconnection policies.
4. [Apache Artemis 2.57.0 — Protocols and Interoperability](https://artemis.apache.org/components/artemis/documentation/latest/protocols-interoperability.html) — OpenWire and Netty acceptors.
5. [Apache Artemis 2.57.0 — OpenWire](https://artemis.apache.org/components/artemis/documentation/latest/openwire.html) — advisories, inactivity, destination cache, and Virtual Topic mapping.
6. [Apache Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html) — addresses/queues, anycast/multicast, and FQQN.
7. [Apache Artemis Migration — Connectors](https://artemis.apache.org/components/artemis/migration-documentation/connectors.html) — Classic connectors vs. Artemis acceptors.
8. [Apache Artemis Migration — Virtual Topics](https://artemis.apache.org/components/artemis/migration-documentation/VirtualTopics.html) — FQQN and consumer destination translation.
