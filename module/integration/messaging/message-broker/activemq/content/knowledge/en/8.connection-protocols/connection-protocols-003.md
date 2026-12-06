# Artemis Core Protocol and Choosing the Core Client

> **Chapter:** Connection Protocols  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — Apache ActiveMQ Classic and Artemis, queues/topics/routing, JMS, Java producers/consumers, acknowledgment, transactions, redelivery, DLQ, security, and broker operations.  
> **Focus:** The **Core protocol of ActiveMQ Artemis**, the Core Java API, and criteria for choosing the Core client over JMS or AMQP clients. Examples use **Artemis 2.40.0** as a reference baseline; verify compatibility if deploying another version.

## 1. The Choice Problem: What Does "Core" Mean in an Artemis Connection?

Consider a Java service dedicated to processing shipment-creation commands. The Artemis broker already has address `shipping.commands` and queue `shipping.commands`; the service sends persistent messages, and a worker receives, processes, and acknowledges only after committing business data. The development team wants direct control over sending, receiving, buffering, acknowledgment, and connection recovery.

Three concepts are frequently conflated:

- **Core protocol**: the proprietary binary protocol of **ActiveMQ Artemis** between compatible clients and the broker; carries operations such as creating sessions, sending messages, receiving messages, acknowledging, and managing resources.
- **Core client API**: the set of Java interfaces/classes under `org.apache.activemq.artemis.api.core.*` for programming Core concepts directly, such as `ServerLocator`, `ClientSession`, `ClientProducer`, `ClientConsumer`, and `ClientMessage`.
- **JMS (Java/Jakarta Message Service)**: a standard Java application-layer API. An **Artemis JMS client** can use the Core protocol underneath, whereas another JMS provider, such as Qpid JMS, uses **AMQP 1.0**. The word "JMS" does not specify the wire protocol.

Meanwhile, **Netty/TCP** is the connection transport layer. The string `tcp://host:61616` indicates the transport/endpoint and **does not by itself prove** whether the broker expects Core, AMQP, or OpenWire packets.

~~~mermaid
flowchart TD
    A["Java application"] --> B{"Choose API/client"}
    B --> C["Artemis Core API\nartemis-core-client"]
    B --> D["Artemis JMS API\nartemis-jakarta-client or artemis-jms-client"]
    B --> E["AMQP 1.0 client\ne.g. Qpid JMS"]
    C --> F["Artemis Core wire protocol"]
    D --> F
    E --> G["AMQP 1.0 wire protocol"]
    F --> H["Netty TCP/TLS or InVM (if same JVM)"]
    G --> I["TCP/TLS"]
    H --> J[["Artemis acceptor with CORE"]]
    I --> K[["Artemis acceptor with AMQP"]]
~~~

**Design implication:** use the Core client when you genuinely need Artemis-specific models and features and can accept coupling to the Artemis client/broker. If you only need queues/topics via a standard API, choosing JMS generally reduces coupling to the Core API. If you need multiple languages, heterogeneous brokers, or a standardized protocol contract, consider AMQP 1.0.

## 2. Protocol, API, and Transport: Distinguishing by Example

| Question | Core Client | Artemis JMS Client | AMQP 1.0 Client |
|---|---|---|---|
| Which interfaces does Java code program against? | `ClientSession`, `ClientProducer`, `ClientConsumer`, `ClientMessage` | `jakarta.jms` or `javax.jms` per client build | Language-specific API or JMS of an AMQP provider |
| Representative library | `org.apache.activemq:artemis-core-client` | `artemis-jakarta-client` / `artemis-jms-client` matching the API | e.g., Qpid JMS or another AMQP client |
| Typical wire protocol | **Artemis Core** | **Artemis Core** for the native Artemis JMS client | **AMQP 1.0** |
| Send destination | **Address** | JMS `Queue` / `Topic` mapped by the provider to address/queue | Node/address per AMQP model and broker config |
| Consume destination | **Queue** created/bound to an address | JMS consumer of a queue/topic or subscription | Receiver/link to a declared node |
| Artemis-specific control | Direct and granular | Via JMS abstraction and provider options | Depends on AMQP/provider capabilities |
| Source code portability | Tightly coupled to Artemis Core API | Higher portability at the API layer; extensions may still be provider-specific | More standardized protocol for systems supporting AMQP 1.0 |
| Best suited when | Java service tied to Artemis needing Core behavior/control | Java application wanting standard JMS programming | Polyglot integration, AMQP ecosystem interoperability |

**ActiveMQ Classic does not speak the Artemis Core protocol.** Classic traditionally uses **OpenWire** with Classic clients, even though Artemis can expose an OpenWire acceptor to serve some Classic clients. Using TCP port `61616` does not make the two protocols alike. AMQP 1.0 is also **different from AMQP 0-9-1**, commonly seen in RabbitMQ.

### 2.1. What Operations Does the Core Protocol Support?

From the Core client's perspective, a typical interaction looks like this:

1. `ServerLocator` knows the configured endpoints/transports to locate the broker.
2. `ClientSessionFactory` creates a session factory connected to the appropriate broker.
3. `ClientSession` represents a working session, configured with authentication, auto-commit, and acknowledgment settings.
4. `ClientProducer` sends a `ClientMessage` to an **address**; the broker routes it to queues per configuration.
5. `ClientConsumer` subscribes to receive from a **queue**; the session must be `start()`ed for delivery to begin.
6. Once processing completes, the application calls `acknowledge()` and, if using transactions, `commit()`; on error it can `rollback()`.

These are **Core API semantics**. Do not infer exact wire packets or packet-sending timing from method names: the Core client can batch acknowledgments and apply flow control according to configuration.

### 2.2. Transport and Deployment Scope

The Core client normally connects to a remote broker over **Netty TCP** (optionally with TLS). When the client and broker share the same JVM, Artemis also provides the **InVM transport** in suitable embedded setups. InVM is an intra-process transport, **not** a TCP port reachable over the network; the example code in this lesson uses Netty to suit separate-process services.

Keep these separate:

- **Acceptor** lives on the broker and **listens for inbound connections**, e.g., `0.0.0.0:61617` with `protocols=CORE`.
- **Client-side `TransportConfiguration`/connector** supplies the broker address and Netty connector factory to open **outbound connections**.
- `<connector>` in `broker.xml` is typically an **outbound connection endpoint definition** for brokers/clusters/bridges; declaring it does not open a listening port by itself.
- **Firewalls, container port mappings, TLS, and authentication** must still align before a Core connection can succeed.

## 3. When Should You Actually Choose the Core Client?

### 3.1. Selection Criteria

**The Core client is a good candidate** if most of the following hold:

- The service is written in Java and the **broker is Artemis**, controlled long-term, with no requirement to swap JMS providers.
- You want direct manipulation of `address`, `queue`, `routing type`, `ClientSession`, `ClientMessage`, and Artemis-specific flow-control/acknowledgment settings.
- The team understands Core session lifecycle, callbacks/consumers, transactions, retries, and broker configuration, and is prepared to test across version upgrades.
- You need direct configuration/observability of specific Core details rather than mapping them to JMS destinations and provider properties.
- You can standardize client/broker versions and set up appropriate permissions, TLS, HA, and operations.

**Prefer JMS** when application needs only cover `send`, `receive`, selectors, and standard JMS acknowledgment/transactions; when frameworks already integrate Spring JMS/Jakarta Messaging; or when provider portability matters. Native Artemis JMS still uses the **Core protocol beneath JMS**, so "JMS" does not automatically mean a different wire protocol.

**Prefer AMQP 1.0** when you need polyglot/cross-vendor clients communicating over a standardized wire protocol. Verify address/queue mapping, settlement/ack, outcomes, transactions, and extensions in your actual stack; "both use AMQP" does not mean identical out-of-the-box behavior.

### 3.2. Practical Decision Table

| Project Requirement | What to Try First | Rationale |
|---|---|---|
| Java worker just sends/receives on queues, already using Jakarta JMS/Spring JMS | Artemis JMS client | Familiar API, framework support, still uses Core wire protocol |
| Java worker directly managing Core `ClientSession`, ack batching, consumer credits, and `QueueConfiguration` | Artemis Core client | Direct control with Artemis's native model |
| Node.js/Python and Java microservices communicating over a standard protocol | AMQP 1.0 client | Language-native APIs, shared wire protocol when supported by broker |
| Existing app using Classic 5.x `org.apache.activemq.ActiveMQConnectionFactory` | Evaluate OpenWire compatibility / migration path | Cannot replace Classic client with Core client merely by changing the URL |
| Project wants ability to switch brokers with minimal business code changes | JMS or standard protocol, avoiding extensions | Reduces lock-in to the Artemis Core API |
| Replaying multi-day event history by offset with independent consumer groups | Evaluate a suitable event log system | Core queue consumption/acking does not turn into an offset-replay event log |

**Do not pick Core just because "Core is definitely fastest."** Benchmarks must fix message durability, send confirmation, batching/credit, payload size, producer/consumer counts, broker settings, and tail latency metrics. Gains in a synthetic benchmark do not guarantee real-world system performance.

## 4. Configuring the Broker to Accept Only Core on an Acceptor

Examples use ActiveMQ Artemis **2.40.0** with an initialized and runnable broker instance. In `broker.xml`, inside the **existing `<acceptors>`** element, add a dedicated lab acceptor:

~~~xml
<!-- Fragment inside existing <acceptors>. -->
<acceptor name="core-lab">tcp://0.0.0.0:61617?protocols=CORE</acceptor>
~~~

Analysis:

- `tcp://0.0.0.0:61617`: the broker binds all network interfaces in the broker environment on port **61617**.
- `protocols=CORE`: on **this acceptor**, only the Core protocol is accepted (from the broker's protocol list).
- `core-lab` is the acceptor name for identifying it in config/logs, not a queue name.
- There is no requirement for all Core connections to use 61617. Many Artemis setups use a **multi-protocol** acceptor on **61616** (allowing Core, AMQP, OpenWire, MQTT, or STOMP per configuration). The protocol depends on acceptor config, **not** on the port number.

This is an **XML fragment**, not the full `broker.xml`. Only add it to the existing `<acceptors>` block, check for name/port collisions with other acceptors, and restart the broker when required by the change. If running the broker in Docker, map the container port to the host appropriately, e.g., **host 127.0.0.1:61617 → container 61617**; do not confuse `localhost` inside the container with the host.

When practicing on a single machine, restrict access via firewall or appropriate loopback binding for your topology. Using `0.0.0.0` in the example highlights network requirements across containers/VMs and is **not** a recommendation to expose broker ports to the Internet.

### 4.1. Creating a Durable Queue with Explicit ANYCAST

In Artemis, Core producers send to an **address**, while Core consumers receive from a **queue**. Things become harder to verify if you rely solely on auto-create without knowing which queue was created.

Example adding **an address** inside the existing `<addresses>`:

~~~xml
<address name="lab.core.jobs">
    <anycast>
        <queue name="lab.core.jobs"/>
    </anycast>
</address>
~~~

For the lab:

- **Address:** `lab.core.jobs`, receives Core messages from the producer.
- **Queue:** `lab.core.jobs`, holds messages for consumers.
- **Routing:** **ANYCAST**, suitable for work queues: when multiple workers share the same queue, messages are distributed across consumers by the broker's dispatcher rather than copied to every worker.
- Because the queue is pre-configured on the broker, the Java example does not need to call `createQueue()` and does not need **create durable queue** permission just to send/receive.

If multiple independent groups must each receive every event, design separate queues/subscriptions and **MULTICAST**; do not mistakenly attribute routing to the Core protocol itself. **Routing is an Artemis address/queue configuration**, not a "Core vs. AMQP" property.

### 4.2. Permissions on Addresses and Queues

Security configuration must grant **producers `send` permission**, **consumers `consume` permission**, and if queues are created dynamically, the corresponding create permissions. An illustrative authorization snippet to place inside the existing `<security-settings>` and merge with overlapping rules:

~~~xml
<security-setting match="lab.core.#">
    <permission type="send" roles="lab-producer"/>
    <permission type="consume" roles="lab-consumer"/>
</security-setting>
~~~

Role names are examples only; they must exist in the broker's actual user/role configuration. To run the demo with a single credential for both sending and receiving, the lab account must hold **both** appropriate roles. In real environments, separate users per task are safer. If the broker already has broader security settings or admin roles, inspect how this specific rule applies before editing.

**Do not toggle permissions randomly because of a TCP connection error.** TCP errors, authentication, and authorization are three distinct layers to diagnose separately.

## 5. Java Core API: From `TransportConfiguration` to Messages

This is a **native Core client** example without importing JMS. It uses a Netty connector pointing to the `CORE` acceptor at `127.0.0.1:61617`.

### 5.1. Maven Project

Project structure:

~~~text
artemis-core-lab/
├── pom.xml
└── src/
    └── main/java/lab/CoreClientDemo.java
~~~

Contents of `pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab</groupId>
    <artifactId>artemis-core-lab</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>artemis-core-client</artifactId>
            <version>2.40.0</version>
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

**The correct dependency is `artemis-core-client`.** Do not substitute `artemis-jakarta-client` when intending to program directly with `ClientSession`. Do not import `javax.jms` or `jakarta.jms` in this example class.

### 5.2. Producer/Consumer Sharing Session Creation

Create `src/main/java/lab/CoreClientDemo.java`:

~~~java
package lab;

import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

import org.apache.activemq.artemis.api.core.TransportConfiguration;
import org.apache.activemq.artemis.api.core.client.ActiveMQClient;
import org.apache.activemq.artemis.api.core.client.ClientConsumer;
import org.apache.activemq.artemis.api.core.client.ClientMessage;
import org.apache.activemq.artemis.api.core.client.ClientProducer;
import org.apache.activemq.artemis.api.core.client.ClientSession;
import org.apache.activemq.artemis.api.core.client.ClientSessionFactory;
import org.apache.activemq.artemis.api.core.client.ServerLocator;
import org.apache.activemq.artemis.core.remoting.impl.netty.NettyConnectorFactory;
import org.apache.activemq.artemis.core.remoting.impl.netty.TransportConstants;

public final class CoreClientDemo {

    // Configured in broker.xml: address and queue share the same name in this lab.
    private static final String ADDRESS = "lab.core.jobs";
    private static final String QUEUE = "lab.core.jobs";

    private CoreClientDemo() {}

    public static void main(String[] args) throws Exception {
        if (args.length == 0
                || (!"send".equals(args[0]) && !"receive".equals(args[0]))) {
            throw new IllegalArgumentException(
                    "Usage: send [payload] or receive");
        }

        String user = requiredEnv("CORE_USER");
        String password = requiredEnv("CORE_PASSWORD");
        String host = System.getenv().getOrDefault(
                "CORE_HOST", "127.0.0.1");
        int port = Integer.parseInt(System.getenv().getOrDefault(
                "CORE_PORT", "61617"));

        Map<String, Object> connectorParams = new HashMap<>();
        connectorParams.put(TransportConstants.HOST_PROP_NAME, host);
        connectorParams.put(TransportConstants.PORT_PROP_NAME, port);

        // NettyConnectorFactory builds the client-side transport.
        TransportConfiguration connector = new TransportConfiguration(
                NettyConnectorFactory.class.getName(), connectorParams);

        // No HA in a single-broker lab. Do not infer HA merely from retries.
        try (ServerLocator locator =
                     ActiveMQClient.createServerLocatorWithoutHA(connector)) {

            // Illustrative values; tune according to real SLAs.
            locator.setInitialConnectAttempts(2);
            locator.setReconnectAttempts(3);
            locator.setRetryInterval(1000);

            try (ClientSessionFactory factory = locator.createSessionFactory();
                 ClientSession session = factory.createSession(
                         user, password,
                         false,  // xa: not using XA
                         true,   // autoCommitSends
                         false,  // autoCommitAcks: ACK requires commit
                         false,  // preAcknowledge: disabled
                         0)) {  // ackBatchSize: 0, do not batch ACKs

                if ("send".equals(args[0])) {
                    String payload = args.length >= 2
                            ? args[1]
                            : "ship-" + UUID.randomUUID();
                    sendOne(session, payload);
                } else {
                    receiveOne(session);
                }
            }
        }
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "Environment variable not set: " + key);
        }
        return value;
    }

    private static void sendOne(ClientSession session, String body)
            throws Exception {
        ClientProducer producer = session.createProducer(ADDRESS);
        try {
            // true: durable message; requires proper broker/store config.
            ClientMessage message = session.createMessage(true);
            message.getBodyBuffer().writeString(body);

            producer.send(message);
            System.out.println("SENT address=" + ADDRESS);
            System.out.println("body=" + body);
        } finally {
            producer.close();
        }
    }

    private static void receiveOne(ClientSession session) throws Exception {
        ClientConsumer consumer = session.createConsumer(QUEUE);
        try {
            // Core session must be started for the broker to begin delivery.
            session.start();

            ClientMessage message = consumer.receive(5000);
            if (message == null) {
                System.out.println("TIMEOUT: no message within 5 seconds");
                return;
            }

            String body = message.getBodyBuffer().readString();
            System.out.println("RECEIVED queue=" + QUEUE);
            System.out.println("body=" + body);

            // ACK only after processing has succeeded.
            message.acknowledge();
            session.commit(); // Commit ACK because autoCommitAcks=false.
            System.out.println("ACK_COMMITTED");
        } finally {
            consumer.close();
        }
    }
}
~~~

### 5.3. Running and Observing

In a PowerShell session dedicated to the lab, use the user/password configured on the broker:

~~~powershell
$env:CORE_USER = "lab"
$env:CORE_PASSWORD = "your-lab-password"
$env:CORE_HOST = "127.0.0.1"
$env:CORE_PORT = "61617"
~~~

In this example, the account needs `send` and `consume` permissions on the lab address/queue. Do not commit this password to Git or print it in application logs. For Bash, use the equivalent environment variable syntax.

Compile and send a message:

~~~powershell
mvn -q -DskipTests package
mvn -q exec:java "-Dexec.mainClass=lab.CoreClientDemo" "-Dexec.args=send hello-core"
~~~

Expected output:

~~~text
SENT address=lab.core.jobs
body=hello-core
~~~

If using the web console/management API, verify that queue `lab.core.jobs` now holds **one waiting message** before running the consumer. Then run:

~~~powershell
mvn -q exec:java "-Dexec.mainClass=lab.CoreClientDemo" "-Dexec.args=receive"
~~~

Expected output:

~~~text
RECEIVED queue=lab.core.jobs
body=hello-core
ACK_COMMITTED
~~~

Run `receive` a second time with no other producer: after roughly 5 seconds, it prints `TIMEOUT`. You have now verified **sending to an address**, **ANYCAST routing to a queue**, **receiving with the Core client**, and **committed acknowledgment**.

If the broker only opens a multi-protocol acceptor on `61616`, you can change `CORE_PORT=61616` **if that acceptor actually allows CORE**. Do not assume Core is enabled merely from a port number or web console page.

## 6. Deep Dive into Core Objects and Common Misconfigurations

### 6.1. `ServerLocator` vs. `ClientSessionFactory`

`ServerLocator` holds information to locate one or more broker endpoints along with connection/retry policies. From the locator, the application creates a `ClientSessionFactory`—the entry point for creating sessions. One factory can serve multiple sessions; each session holds state for sends, receives, transactions, and acknowledgments.

- Do not create a new locator/factory **per message** in production applications: repeatedly establishing and tearing down connections causes unnecessary overhead.
- Do not use **the same `ClientSession` concurrently from multiple threads** without an explicit concurrency contract; Core sessions are generally single-threaded or sequentially managed. Each worker can maintain its own session.
- Connection establishment can happen during `locator.createSessionFactory()` / `factory.createSession()`, depending on transport and client. If the program fails there, it is not a consume error yet.
- Close resources in proper order. `try-with-resources` in the example closes the session, factory, and then locator even when exceptions occur.

### 6.2. Producers Send to an **Address**, Consumers Receive from a **Queue**

This is the single most important difference when programming Core directly.

~~~text
ClientProducer.send(address = lab.core.jobs)
                  |
                  v
           [Artemis address]
                  |
        routing type = ANYCAST
                  |
                  v
         [Queue lab.core.jobs]
                  |
                  v
ClientConsumer.createConsumer(queue = lab.core.jobs)
~~~

One address can have multiple queues; routing decides which messages enter which queues. Because the example gives the address and queue the same name, it is easy to overlook this distinction. In production they may have **different names**—producers still send to the address, and consumers still subscribe to the queue.

If an **address exists but does not route to an appropriate queue**, sending may succeed per config while consumers never receive messages. Inspect address routing, queue bindings, auto-create policies, filters, expiry, and unrouted-message handling; do not assume a client bug.

### 6.3. Durable Message vs. Durable Queue

- `session.createMessage(true)` creates a **durable message** at the Core API layer.
- The queue on the broker must be configured as **durable** with appropriate storage/persistence; message durability does not compensate for a temporary queue or a non-persistent broker configuration.
- Send confirmation does not replace **replication, backups, journal verification, and failure testing**.
- `acknowledge()` does not mean "business transaction succeeded"; it marks reception progress on the broker/session. Because the example sets `autoCommitAcks=false`, `session.commit()` is required to commit the ACK.

This lab verifies the connection path and basic operations; it does not promise data survives every kind of host or disk failure.

## 7. ACK, Transactions, and Disconnected-Connection Scenarios

### 7.1. Reading `createSession` Flags Correctly

In the call:

~~~java
ClientSession session = factory.createSession(
    user, password,
    false, // xa
    true,  // autoCommitSends
    false, // autoCommitAcks
    false, // preAcknowledge
    0      // ackBatchSize
);
~~~

| Parameter | Role in the Lab | Consequences of Changing It |
|---|---|---|
| `xa=false` | Session does not participate in XA | XA is only needed for supported distributed transaction coordination; more complex |
| `autoCommitSends=true` | Sends do not wait for an application session commit | If `false`, sends belong to a transaction and require `commit()`; `rollback()` discards uncommitted sends |
| `autoCommitAcks=false` | ACKs after processing must be committed | If `true`, ACKs may be committed automatically by Core mechanics |
| `preAcknowledge=false` | Do not ack before the application receives | Enabling pre-ack can forfeit redelivery if the consumer crashes before processing |
| `ackBatchSize=0` | Do not buffer/batch ACKs by size in the example | Batching can improve throughput but complicates observing exact ack timing |

**Core `preAcknowledge` requires particular caution.** It is intended for cases willing to risk lost processing to reduce overhead. Do not enable it in critical transactional workers merely to chase throughput.

### 7.2. Producer Uncertain About Outcome After Timeout

Suppose a producer sends a durable message, the broker receives and writes it to the store, but the network drops **before the client receives the response**. The producer may observe an exception/timeout even though the broker already holds the message.

~~~text
Producer                Broker
   |   send(M)             |
   |---------------------->|
   |                       | persisted M
   |     acknowledgment    |
   X<----------------------|  (network failure)
   |
   | retry(M)  --->  may create a second copy of M
~~~

Therefore, **send retries are not automatically exactly-once**. Use an application-generated stable `eventId` (distinct from provider-generated IDs), a transactional outbox when paired with a database, and an idempotent consumer. Define explicitly whether "send succeeded" means client confirmation received, local broker disk persisted, or replication met a specific RPO.

### 7.3. Consumer Finished Processing but Has Not Committed ACK

If a worker commits to the DB and crashes before `session.commit()`, the broker may redeliver the message. A real-world consumer needs to:

1. Read the `eventId` or stable business key.
2. Inside the DB transaction, check whether the key was already processed and record the business update alongside the deduplication marker.
3. Only after the DB commit succeeds, call `acknowledge()` and `session.commit()`.
4. On error, `rollback()` the session if still connected, or let the broker redeliver per policy after the session drops.

**Core transactions and DB transactions are two separate transactions.** Use XA only if you genuinely meet its resource-manager and operational requirements; for most workers, an idempotent + outbox pattern with explicit at-least-once handling is far easier to control.

### 7.4. Where Do Redelivery and DLQ Live?

The Core protocol carries ACK/rollback operations; **redelivery policies, delivery attempts, and dead-letter addresses** are determined by Artemis broker configuration. Example rule for the lab address:

~~~xml
<!-- Place inside existing <address-settings>, merging with any overlapping match rules. -->
<address-setting match="lab.core.#">
    <dead-letter-address>DLQ</dead-letter-address>
    <max-delivery-attempts>5</max-delivery-attempts>
    <redelivery-delay>1000</redelivery-delay>
</address-setting>
~~~

Illustrative snippet: after failed delivery attempts, a message can move to `DLQ` **if the DLQ is configured/created with valid routing**. Do not create multiple `<address-setting>` elements with the same match and conflicting values. Do not attribute DLQ behavior to "choosing the Core client": JMS clients over the Core wire protocol are governed by the same broker policies.

## 8. Connection Lifecycle, Flow Control, and Failover

### 8.1. Retry Is Not HA

In the lab we used:

~~~java
ServerLocator locator =
    ActiveMQClient.createServerLocatorWithoutHA(connector);
locator.setInitialConnectAttempts(2);
locator.setReconnectAttempts(3);
locator.setRetryInterval(1000);
~~~

- **Initial connection attempts** tune connection attempts at startup when the broker is not yet ready.
- **Reconnect attempts** tune reconnection attempts after a failure according to the locator/client policy.
- **Retry interval** sets the wait time between attempts.

These values **do not** create a cluster or standby broker. HA requires cluster/topology configuration, replication/shared store, or appropriate failover mechanisms. When using an HA locator, the client must discover/create connections per the configured topology—verify behavior against real failure injections rather than merely noting that `createServerLocatorWithHA(...)` exists.

After reconnecting, you still must handle **uncertain in-flight send/ack states**. A consumer may receive a redelivery, or a send may already have been accepted by the broker before the network failure. Automatic reconnection does not replace idempotency.

### 8.2. Consumer Credit / Window and Performance

The Artemis Core client exposes flow-control settings, such as **consumer window size** and **producer/confirmation window sizes** in various contexts. These affect prefetch volume, credits, and how client/broker balance delivery rates.

Example:

~~~java
// Performance option to evaluate in load tests;
// must be set before creating the session factory/session.
locator.setConsumerWindowSize(1024 * 1024);
~~~

Considerations:

- A large window can increase throughput under high network latency, but buffers more messages on the client, potentially reducing fairness across multiple consumers on the same queue and increasing RAM usage.
- A small window reduces prefetch buffering, but can increase credit chatter and lower consumption speed.
- Large payloads require checking message size limits, broker paging/large-message handling, and memory/disk.
- Do not treat `consumerWindowSize` alone as a cure for backlogs: measure enqueue rate, dequeue rate, queue depth, message age, GC, and worker processing time.

Optimal values vary by version, latency, consumer count, and message size. Benchmark with production-equivalent durability and ACK modes.

### 8.3. `ServerLocator` and Thread Safety

Do not share one `ClientSession` concurrently across multiple worker threads and assume sends, receives, and commits remain isolated. A session holds transaction/acknowledgment state, so concurrent access can cause race conditions or interleave work.

A safe pattern: **each consumer thread owns its own session/consumer**, using a `ClientSessionFactory` managed over the application lifecycle; sessions are closed at shutdown. For high-throughput producers, design pooling/concurrency per your client version's documentation and load test it. Avoid creating/closing sessions per message if setup cost impacts SLAs.

## 9. TLS and Security When Using Core Over the Network

Because this is a real network protocol, you must protect **transport, identity, and authorization**.

- **TLS:** encrypts traffic and authenticates the broker via truststore/certificate validation. With mTLS, the client also presents a client certificate and the broker validates it.
- **Broker credentials:** the Core client passes user/password when creating a session. Never hardcode credentials in source code, public XML, commits, or logs.
- **Authorization:** restrict users by address/queue and operation such as send, consume, browse, and create queue/address. Do not grant consumers permissions to create/delete destinations if unnecessary.
- **Network:** allow only required hosts/containers to reach the Core acceptor. In Docker/Kubernetes, align listener bind addresses, port mappings/services, and network policies.
- **Operations:** track authentication failures, connection/session counts, enqueue/dequeue rates, queue depth, memory/disk, failover, and redelivery/DLQ.

### 9.1. Example Core Acceptor Over TLS

**Conceptual fragment** inside `<acceptors>` of `broker.xml`:

~~~xml
<!-- Broker requires a real keystore and password obtained via a proper secret mechanism. -->
<acceptor name="core-tls">
    tcp://0.0.0.0:61618?protocols=CORE;sslEnabled=true;keyStorePath=/secrets/broker.p12;keyStorePassword=CHANGE_ME
</acceptor>
~~~

These URI properties are server-side settings for the Netty acceptor; verify version, keystore type, and secret provisioning before applying. **Never commit real passwords to a repository.** Enabling `sslEnabled` on the broker alone is not enough: the Core client must also enable SSL on its connector and configure an appropriate truststore and certificate verification.

Illustrating client-side connector params additions (not a standalone program):

~~~java
connectorParams.put(TransportConstants.SSL_ENABLED_PROP_NAME, true);
connectorParams.put(TransportConstants.TRUSTSTORE_PATH_PROP_NAME,
                    "/path/to/client-truststore.p12");
connectorParams.put(TransportConstants.TRUSTSTORE_PASSWORD_PROP_NAME,
                    System.getenv("CORE_TRUSTSTORE_PASSWORD"));
~~~

Do not use `trustAll=true` or disable hostname validation as a production setting. If mTLS is required, add client keystore properties per the transport constants and the broker's client-auth policy. Note that `tcp://` can still be the transport URI of a **TLS socket** when SSL properties are enabled; the letters `tcp` alone do not mean unencrypted traffic.

## 10. Troubleshooting Common Core Connection Errors

| Symptom | What to Check on the Broker | What to Check on the Client / How to Fix |
|---|---|---|
| `Connection refused` | Is an acceptor actually bound on port 61617? Has Docker published the port? | Is host/port right? Firewall/DNS/network namespace |
| TCP opens, but handshake fails | Does the acceptor include `protocols=CORE`, or only AMQP/OpenWire? | Point **artemis-core-client** at a Core acceptor; do not send Core using a Classic/OpenWire client |
| Authentication fails | User/role and authentication configuration | Does `createSession(user,password,...)` pass valid credentials? |
| Connects, but send is rejected | `send` permission on the address | Check security-setting matching the **address** name |
| Consumer is rejected | `consume` permission on the queue/address and security policy | Check account roles and exact queue name |
| Send succeeds without error, consumer receives nothing | Is the address bound to an ANYCAST queue, does the queue have a filter? | Producer sends to **address**, consumer receives from **queue**; do not mix up names |
| `receive(5000)` always times out | Queue empty, consumer forgot `session.start()`, or unrouted | Compare queue depth, `session.start()`, and exact queue name |
| Missing `ClientSession` class | Correct client artifact/version? | Add `artemis-core-client`, inspect Maven dependency tree |
| TLS certificate/handshake error | Server keystore, TLS version/client-auth config | Truststore, hostname, certificate chain, and client SSL settings |
| Message reappears after worker error | Ack not committed or session rolled back/dropped | Idempotency, transactions, redelivery policy, and DLQ |
| Reconnects, yet app still suffers business errors | Broker topology/HA, what state were unconfirmed operations in? | Reconcile send/ack state, avoid duplicate-creating retries |
| Low throughput despite idle CPU | Paging, storage sync, flow control, message size, backlog | Measure `consumerWindowSize`, network latency, ack/commit, and worker processing |

### 10.1. Concrete Isolation Procedure

1. **Transport:** does the broker have an acceptor listening on the Core port? Are Netty connector host/port mapped properly on the network?
2. **Protocol:** does the acceptor list `CORE` in `protocols`? Is the client genuinely an Artemis Core client?
3. **TLS:** do broker and client share compatible encryption settings, trust chain, and hostname validation?
4. **Authentication:** can a session be created with the supplied user/password?
5. **Authorization:** does the account have sufficient send permission on the address and receive permission on the queue, without being overly broad?
6. **Routing:** is the address bound to the right queue with the right ANYCAST/MULTICAST routing?
7. **Delivery:** has the session called `start()`, does the queue have queued/delivering messages, are filters/expiry taking effect?
8. **ACK/transaction:** was the message acknowledged and committed as intended; were there timeouts or redeliveries?
9. **Recovery:** after broker restart/failover, which sends/acks were unconfirmed, and where could duplicates or loss occur?

Do not change transport protocol, TLS, credentials, and routing all at once. After each change, verify the failing layer via broker logs and message state.

## 11. Design Reasoning Exercises for System Architects

### Scenario A — A Core Service and a JMS Service Send to the Same Queue

A Java producer uses Core `ClientProducer` to send to address `lab.core.jobs`; another worker uses the **native Artemis JMS client** to send/receive the corresponding JMS queue. Can they interoperate?

**Yes**, if both client and broker versions are compatible, JMS destination and Core address/queue mappings align, permissions are right, and payload/properties share a consistent decoding contract. JMS is an API; with the native Artemis JMS client, the wire protocol can still be Core. However, **body format and properties** must be agreed upon: a Core `writeString` does not automatically guarantee a JMS client can call `getBody(String.class)` as with a `TextMessage`; you must set the proper message type/encoding or use a compatible exchange contract.

### Scenario B — Core Producer Sends Successfully, Yet Queue Is Empty

The broker has address `events` configured as **MULTICAST** with no matching queue. A Core producer sends to `events`, while consumer `events.orders` waits forever.

**Solution:** verify queue bindings and routing type. Producers send to an address and the broker routes to bound queues; you cannot assume having an address automatically creates an arbitrarily named queue.

### Scenario C — Worker Finishes DB Update, Connection Drops Before ACK Commit

After failover, the worker receives the message again. Is this a Core protocol bug?

**No.** This is normal at-least-once/redelivery under an uncertain commit state. Handle it with a stable `eventId`, DB transaction, and idempotency; ACK only after completion. If emitting messages from a DB transaction, consider a transactional outbox.

### Scenario D — Team Chose Core Because a Benchmark Showed High TPS

In real testing, scaling up to many consumers and queues reveals a fast consumer hoarding many messages while other workers sit idle.

**Solution:** measure consumer credits/window/prefetch, worker processing times, dispatch fairness, and topology instead of blaming the protocol. Lowering the window can improve distribution at the expense of throughput; benchmark against actual SLAs.

### Scenario E — A Java Service May Need to Migrate from Artemis to Another Broker

The Core client was woven deeply into business layers, calling `ClientSession` in many places. Switching brokers will heavily impact the codebase.

**Solution:** if portability matters, consider a JMS abstraction or a standard protocol contract, wrap send/receive behind an application interface, and isolate client-specific code inside an adapter. Choose Core when the value of Artemis's direct controls outweighs the coupling cost.

## 12. Core Client Selection and Deployment Checklist

- [ ] Confirm you genuinely need the **Core Java API**, not merely "connecting to Artemis."
- [ ] Select the right `artemis-core-client` artifact matching Java/runtime and verify client–broker version compatibility.
- [ ] Ensure an acceptor includes `CORE`; understand that port numbers do not dictate protocols.
- [ ] Client uses Netty connector/`TransportConfiguration` pointing to the right host/port, or InVM in the right topology.
- [ ] Explicitly define **address for sending** and **queue for consuming**, routing type, and queue durability.
- [ ] Grant accurate send/consume roles; enable auto-create only if truly needed.
- [ ] Configure TLS/truststore, secret management, and network ACLs per environment.
- [ ] Define session lifecycle, thread ownership, acknowledgment, and transactions.
- [ ] Implement idempotency, redelivery, DLQ, and recovery strategies for uncertain timeout states.
- [ ] Test reconnect/failover against an actual HA broker setup if HA is required.
- [ ] Measure flow control, consumer window, throughput, message age, queue depth, and failure metrics.
- [ ] If interoperability/multi-provider support is needed, compare against JMS/AMQP options.

**Conclusion:** The Core protocol is **Artemis's** binary wire protocol; the Core client is a **direct Java API choice** for working with addresses, queues, sessions, producers/consumers, acknowledgments, and connections. Choose Core when coupling to Artemis is acceptable and you need its native controls. Choose the Artemis JMS client when JMS suffices and you want to preserve a JMS API contract; choose AMQP 1.0 when cross-language interoperability over a standard wire protocol is the priority. Regardless of whether you use Core, JMS, or AMQP, **durability, security, routing, retries, and business correctness** must still be designed and tested explicitly.
