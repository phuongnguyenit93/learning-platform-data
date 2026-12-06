# Distinguishing Application-Side APIs from Wire Protocols

> **Chapter:** Connection Protocols  
> **Scope:** Apache ActiveMQ Artemis is the primary broker in examples; ActiveMQ Classic is compared when using OpenWire.  
> **Objective:** Distinguish the application's **programming interface**, the **client provider** implementing that interface, the **byte-level exchange protocol** with the broker, and the **transport** carrying the data; thereby selecting the right library, port, acceptor configuration, and testing approach.

## 1. Writing the Same JMS Code Can Traverse Two Different Protocols

Suppose two Java applications both use `javax.jms.JMSProducer`:

- Application A uses `org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory`, connecting to Artemis via the **Artemis Core protocol**.
- Application B uses `org.apache.qpid.jms.JmsConnectionFactory`, connecting to the same Artemis instance via **AMQP 1.0**.

Both can write similar sending logic:

```java
try (JMSContext context = factory.createContext()) {
    Queue queue = context.createQueue("demo.orders");
    context.createProducer().send(queue, "order-1001");
}
```

Here, the `factory` type is **`javax.jms.ConnectionFactory`**, while what travels over the network depends on **the implementation assigned to that variable** and the broker configuration. JMS **does not** require data packets to be encoded into the same binary format.

```mermaid
flowchart LR
    A[Java Application A\nJMS API] --> AC[Artemis JMS client\nCore codec]
    B[Java Application B\nJMS API] --> BC[Qpid JMS client\nAMQP 1.0 codec]
    C[Application C\nMQTT API] --> CC[MQTT library\nMQTT codec]
    AC --> X[Artemis acceptor\nTCP/TLS]
    BC --> X
    CC --> X
    X --> R[Address / queue / routing\nArtemis Broker]
```

Conversely, an application using a **non-JMS API** can still exchange messages with the same broker: an MQTT client sends `PUBLISH`, a STOMP client sends `SEND`, or the Artemis Core API sends messages using Core-specific objects.

**Key takeaway:** **API = how developers call methods**; **wire protocol = the format and rules for exchanging messages over the wire**. The client library bridges these two worlds.

## 2. Four Layers to Distinguish

| Layer | Question It Answers | Examples | Role |
| --- | --- | --- | --- |
| **Application API / programming model** | With what types does code create, send, receive, ack, and transact messages? | `javax.jms.*`, `jakarta.jms.*`, Artemis Core API, MQTT Paho API | Source code contract |
| **Provider/client implementation** | Which library implements the API and encodes messages? | Artemis JMS client, Qpid JMS client, ActiveMQ Classic client | Translates method calls into protocol frames |
| **Wire protocol** | How do the two endpoints exchange frames, headers, settlement, and heartbeats? | Artemis Core, OpenWire, AMQP 1.0, STOMP, MQTT | Network contract between client and broker |
| **Network transport / channel security** | Over which connection do the bytes travel? | TCP, TCP + TLS, WebSocket (if supported/configured by the protocol) | Byte transmission, channel encryption, and connection management |

Example of a complete transmission path:

```text
Java method
  JMSProducer.send(queue, "hello")
       |
       v
javax.jms provider implementation
  Artemis JMS client
       |
       v
Artemis Core wire protocol
  handshake / session / send frames
       |
       v
TCP 10.0.0.20:61616 (or TLS)
       |
       v
Artemis acceptor -> address -> anycast queue
```

**Commonly misunderstood terms:**

- `JMS` is **not** a wire protocol.
- `AMQP 1.0` **is** a wire protocol, not a single Java API library.
- `tcp://host:61616` usually denotes a **transport/endpoint**; looking only at the `tcp` scheme and port is not enough to know whether the client speaks Core or OpenWire.
- `sslEnabled=true` changes **transport security**, not turning Core into AMQP or changing JMS into MQTT.
- `ConnectionFactory` is a **JMS interface**; only the actual implementation class name and dependency tell you how it communicates with the broker.

## 3. Looking from the API: JMS Has Multiple Providers

### 3.1. What Does JMS / Jakarta Messaging Provide?

JMS (Java Message Service), now maintained under Jakarta Messaging, standardizes application-side concepts:

- `ConnectionFactory`, `JMSContext` / `Connection`, and `Session`.
- `Queue` and `Topic`, `Message` and `TextMessage`.
- `JMSProducer` / `MessageProducer`, `JMSConsumer` / `MessageConsumer`.
- Delivery mode, acknowledgment, local transactions, selectors, and certain message properties.

These interfaces **do not specify** whether packets on the wire are AMQP or Core. The provider is responsible for mapping the API to the broker protocol; the compatibility level of each feature still depends on both the **client version** and **broker version**.

**Namespace distinction:** Traditional JMS 2.0 uses `javax.jms`, whereas Jakarta Messaging 3.x uses `jakarta.jms`. These are not two import sets that can be mixed directly. Choose the **same namespace** for both the application API and the provider JAR:

| Application API | Suitable Client Examples | What to Verify |
| --- | --- | --- |
| `javax.jms` (JMS 2.0) | Artemis `artemis-jms-client`, Qpid `qpid-jms-client`, Classic 5.x `activemq-client` | The JAR must implement `javax.jms.ConnectionFactory` |
| `jakarta.jms` (Jakarta Messaging 3.x) | Artemis `artemis-jakarta-client`, Jakarta-compatible Qpid provider, Classic 6.x `activemq-client` | The JAR must implement `jakarta.jms.ConnectionFactory` |

In the examples below, both Java clients use **`javax.jms`** to demonstrate swapping providers without rewriting JMS logic. Do not mix `javax`/`jakarta` clients in the same example and attempt invalid casts.

### 3.2. Artemis JMS API and Artemis Core API Are Two Different Things

Artemis provides:

- **Artemis JMS client:** the `ActiveMQConnectionFactory` class implements the JMS interface and encodes messages using the **Artemis Core wire protocol**.
- **Artemis Core client API:** types such as `ServerLocator`, `ClientSessionFactory`, `ClientSession`, `ClientProducer`, and `ClientConsumer` in the `org.apache.activemq.artemis.api.core.client` package. This API is **not** JMS, though it also uses the Core protocol.

Therefore:

- "**Core API**" = programming directly against Artemis-specific APIs.
- "**Core protocol**" = the byte-level language exchanged between the Artemis client and broker.
- **Artemis JMS client** uses the JMS API on top while using the **Core protocol** underneath.

Relying solely on the name "Core" to decide between an API or a protocol often leads to picking the wrong dependency.

### 3.3. The Same API Does Not Guarantee Identical Behavior Across Providers

Even when two clients both support `JMSContext`, switching from Core to AMQP 1.0 may require re-checking:

- Where messages land: mapping `Queue`/`Topic` to Artemis **address + queue + routing type**.
- JMS header/property values when translated across protocols.
- Delivery settlement, acknowledgment, redelivery, and transactions.
- TTL, priority, scheduled delivery, large messages, and provider-specific extensions.
- Failover/reconnection URLs, topology discovery, and client-side buffering.
- JMS 2.0 / Jakarta Messaging feature support of the **exact client version**.

Applications should have compatibility tests for the behaviors they actually use, rather than merely proving that two libraries can compile the JMS code.

## 4. Common Wire Protocols in ActiveMQ Artemis

| Wire Protocol | Key Characteristics | Typical Clients | When Is It Suitable? |
| --- | --- | --- | --- |
| **Artemis Core** | Binary protocol tied to Artemis; broker-specific features and optimizations | Artemis JMS client, Artemis Core client | Java/JMS using the native Artemis client |
| **AMQP 1.0** | Open standard protocol with links, message transfers, settlement, and flow control | Apache Qpid JMS, AMQP SDKs in other languages | Polyglot systems; wanting to speak a standard AMQP 1.0 protocol |
| **OpenWire** | Binary protocol tied to ActiveMQ Classic | Classic's `org.apache.activemq.ActiveMQConnectionFactory` | Classic applications needing compatible connection to Artemis, with testing |
| **STOMP** | Text-frame protocol: `CONNECT`, `SEND`, `SUBSCRIBE`, `ACK` | STOMP clients for Java/JS/Python... | Simple integration, easy frame debugging |
| **MQTT** | Publish/subscribe protocol, topic filters, QoS, sessions | MQTT clients such as Eclipse Paho | IoT/devices, constrained networks or runtimes |

Artemis also offers other transport options and protocol configurations depending on the version. The table is meant to distinguish **typical communication paths** and does not mean every client and every Artemis version supports all protocol features on every connector.

### 4.1. Artemis Core vs. OpenWire

Both protocols are used within the ActiveMQ ecosystem, but they are **not identical**:

```text
org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory
    -> Artemis JMS provider
    -> Artemis Core frames

org.apache.activemq.ActiveMQConnectionFactory
    -> ActiveMQ Classic JMS provider
    -> OpenWire frames
```

Both classes share the short name `ActiveMQConnectionFactory`. **Check the full package name** and dependency before reading configuration. An Artemis broker can enable both CORE and OPENWIRE on the same acceptor; whichever client connects will speak the protocol implemented by **its library**.

A Classic broker supports OpenWire along with its own transport connectors/protocols depending on version; it **does not automatically understand Artemis Core** just because both products are named ActiveMQ. When migrating a Classic client to an Artemis broker over OpenWire, actually test legacy broker/client features (advisories, destinations, transactions, failover, redelivery) rather than assuming identical behavior.

### 4.2. AMQP 1.0 Does Not Mean AMQP 0-9-1

A client stating "AMQP" is not specific enough:

- **AMQP 1.0** is the protocol supported by Artemis via its AMQP acceptor.
- **AMQP 0-9-1** is a version common in some other messaging systems; its handshake, framing, and protocol model are different.

For example, a library designed for AMQP 0-9-1 **will not** automatically connect to an Artemis AMQP 1.0 acceptor merely by changing the hostname/port. You must verify the **major protocol version** and corresponding SDK.

### 4.3. STOMP and MQTT Carry Their Own Semantics

STOMP messages are sent with frames such as `SEND` and `SUBSCRIBE` and have `ack:auto`, `ack:client`, or `ack:client-individual` modes depending on the version. MQTT uses `PUBLISH`/`SUBSCRIBE`, topic filters `+`/`#`, and QoS 0/1/2.

These concepts **do not map one-to-one** to JMS `AUTO_ACKNOWLEDGE`, `CLIENT_ACKNOWLEDGE`, JMS local transactions, or durable topic subscriptions. If a message crosses multiple protocols, clearly verify what is preserved (payload, properties, durability, ordering, duplicates/redelivery) through end-to-end testing.

## 5. Broker Side: Which Acceptor Is Listening for Which Protocol?

### 5.1. `acceptor` and `connector` Are Not the Same Thing

In Artemis `broker.xml`:

- **Acceptor:** the broker **listens** for incoming connections from clients or other brokers on an address/port, with protocol and transport options.
- **Connector:** describes an endpoint that Artemis uses to **connect outbound** (for example, cluster, HA, or connection factories passed to clients), depending on the configuration section.
- **Application-side ConnectionFactory:** a **client library** object that selects the endpoint and how frames are encoded when connecting.

Do not see a `connector` and conclude there is a server socket listening. An actual listener must be declared by an **acceptor**.

### 5.2. Example `broker.xml` with Separate Ports

Below is a **fragment** to place inside `<acceptors>` of an Artemis broker, not a complete configuration:

```xml
<acceptors>
    <!-- Artemis Core for Artemis JMS/Core clients -->
    <acceptor name="core">
        tcp://0.0.0.0:61616?protocols=CORE
    </acceptor>

    <!-- AMQP 1.0 for Qpid JMS and AMQP 1.0 clients -->
    <acceptor name="amqp">
        tcp://0.0.0.0:5672?protocols=AMQP
    </acceptor>

    <!-- OpenWire for ActiveMQ Classic JMS clients -->
    <acceptor name="openwire">
        tcp://0.0.0.0:61617?protocols=OPENWIRE
    </acceptor>

    <!-- STOMP -->
    <acceptor name="stomp">
        tcp://0.0.0.0:61613?protocols=STOMP
    </acceptor>

    <!-- MQTT -->
    <acceptor name="mqtt">
        tcp://0.0.0.0:1883?protocols=MQTT
    </acceptor>
</acceptors>
```

In real XML, write the URI on a single continuous line inside each `<acceptor>` to avoid unnecessary whitespace or line breaks. The ports above are **illustrative conventions**: 5672 is commonly used for AMQP, 61613 for STOMP, and 1883 for MQTT, but **the port number itself does not define the protocol**. What decides it is the protocol enabled at the listener and the client's codec.

For a local lab only, you can replace `0.0.0.0` with `127.0.0.1` to restrict the listener to the local machine. In production, configure firewalls, authentication, TLS, and network bindings per channel.

### 5.3. One Acceptor Can Support Multiple Protocols

Artemis supports **multi-protocol acceptors**, for example:

```xml
<acceptor name="multi">
    tcp://0.0.0.0:61616?protocols=CORE,AMQP,STOMP,MQTT,OPENWIRE
</acceptor>
```

Clients send their respective handshake/frames; the broker detects the protocol within the enabled set. Thus, on the **same port 61616**, both an Artemis Core client and a Qpid JMS AMQP client can coexist if the configuration accepts both.

The Java example below uses two different ports for easier observation; if you use a multi-protocol acceptor, simply pick the **actual open endpoint** without changing the API.

**Operational considerations:** separating ports can help restrict permissions, network policies, monitoring, and TLS per client group. A single shared acceptor is simpler when fewer listeners are needed. Both options require authentication and testing.

### 5.4. Routing Decides Where a Message Goes After Decoding

The protocol brings a message **into the broker**, while Artemis uses **address / queue / routing type** to route it:

- **ANYCAST:** a message is routed to a matching queue for competing consumers.
- **MULTICAST:** a message is distributed to matching subscription queues following the topic model.
- **BOTH:** an address may allow both types, though senders/consumers must specify their intent or fall back to default rules.

Example of preparing a queue for the lab:

```xml
<!-- Fragment inside <addresses> of broker.xml -->
<address name="demo.orders">
    <anycast>
        <queue name="demo.orders" durable="true"/>
    </anycast>
</address>
```

Explicitly defining the `demo.orders` queue makes it easy for two JMS applications (Core provider and Qpid AMQP provider) to test the same destination. Avoid relying on **auto-create** when measuring compatibility or security, because different brokers/versions may have different auto-creation policies.

**Note:** A JMS Queue/Topic name is an **API abstraction**. In AMQP 1.0 it is the source/target address of a link; in STOMP there is a `destination` string; in MQTT there is a topic name/filter. Artemis maps these forms to addresses/queues according to configuration and prefixes. **Matching name strings alone are not enough** to prove two protocols are reading from the same physical queue.

## 6. Lab 1: One JMS Logic, Two Protocols to the Same Artemis

Goal: swap the **JMS ConnectionFactory implementation** while keeping the `sendAndReceive` method unchanged. This is the most direct way to see that the API and wire protocol are independent.

### 6.1. Lab Broker

Use an Artemis broker supporting CORE and AMQP 1.0; for example, initialize a broker from Artemis **2.50.0** and add the CORE 61616 and AMQP 5672 `acceptor` entries as above. Pre-create the ANYCAST queue `demo.orders` in `broker.xml` or via management tools.

Sample Maven dependencies using **JMS 2.0 / `javax.jms`** for both providers:

```xml
<dependencies>
    <!-- Artemis native JMS client: emits CORE frames -->
    <dependency>
        <groupId>org.apache.artemis</groupId>
        <artifactId>artemis-jms-client</artifactId>
        <version>2.50.0</version>
    </dependency>

    <!-- Apache Qpid JMS client: emits AMQP 1.0 frames -->
    <dependency>
        <groupId>org.apache.qpid</groupId>
        <artifactId>qpid-jms-client</artifactId>
        <version>2.5.0</version>
    </dependency>
</dependencies>
```

Starting from Artemis **2.50.0**, Artemis Maven artifacts moved to the `org.apache.artemis` groupId; for older Artemis versions, check the legacy groupId `org.apache.activemq`. For `jakarta.jms` projects, select `artemis-jakarta-client` and a **Jakarta-compatible** AMQP JMS provider, then update imports consistently; do not cast `javax.jms.ConnectionFactory` to `jakarta.jms.ConnectionFactory`.

To run against a broker with authentication enabled, pass username/password via secure application configuration or call `createContext(user, password)`; the example focuses on protocols and assumes the lab broker permits the test environment's account. Do not use sample accounts as production secrets.

### 6.2. Java Code Comparing Providers

```java
import javax.jms.ConnectionFactory;
import javax.jms.JMSConsumer;
import javax.jms.JMSContext;
import javax.jms.Message;
import javax.jms.Queue;
import javax.jms.TextMessage;

import java.util.UUID;

public final class JmsOverTwoProtocols {

    private static void sendAndReceive(ConnectionFactory factory,
                                       String label)
            throws Exception {
        String payload = "event-" + UUID.randomUUID();

        try (JMSContext ctx = factory.createContext(
                JMSContext.AUTO_ACKNOWLEDGE)) {

            Queue queue = ctx.createQueue("demo.orders");
            JMSConsumer consumer = ctx.createConsumer(queue);
            ctx.createProducer().send(queue, payload);

            Message received = consumer.receive(5_000);

            if (!(received instanceof TextMessage)) {
                throw new IllegalStateException(
                        label + ": did not receive TextMessage");
            }

            String body = ((TextMessage) received).getText();
            if (!payload.equals(body)) {
                throw new IllegalStateException(
                        label + ": received different payload: " + body);
            }

            System.out.println(label + " PASS: " + body);
        }
    }

    public static void main(String[] args) throws Exception {
        // Same javax.jms.ConnectionFactory interface, different client/codec.
        ConnectionFactory coreFactory =
                new org.apache.activemq.artemis.jms.client
                    .ActiveMQConnectionFactory("tcp://localhost:61616");

        ConnectionFactory amqpFactory =
                new org.apache.qpid.jms
                    .JmsConnectionFactory("amqp://localhost:5672");

        sendAndReceive(coreFactory, "JMS over Artemis Core");
        sendAndReceive(amqpFactory, "JMS over AMQP 1.0");
    }
}
```

**What to observe:**

- The same `ConnectionFactory`, `JMSContext`, `JMSProducer`, `JMSConsumer`, `Queue`, and `TextMessage` API.
- `org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory` speaks **Core**.
- `org.apache.qpid.jms.JmsConnectionFactory` speaks **AMQP 1.0**.
- The same ANYCAST queue `demo.orders` can serve both if the broker has routing configured properly.
- `tcp://` in the Core provider and `amqp://` in the Qpid provider are **URI schemes understood by each client**, not a way to switch protocols merely by editing text in the URL.

**Demo limitation:** receiving messages back on a single queue is only reliable in a lab environment **with no other consumers**. In production, another worker may consume the message first; when testing cross-protocol behavior, use a dedicated test queue or appropriate correlation IDs / temporary destinations.

### 6.3. Additional Cross-Protocol Tests to Run

To test real **interoperability**, do not stop at two self-send/self-receive runs:

1. Use the **Artemis Core JMS producer** to send a message with `eventId` to `demo.orders`.
2. Use the **Qpid JMS consumer** to receive from that queue and verify the body plus standard properties.
3. Reverse direction: Qpid producer sends, Core JMS consumer receives.
4. Send a persistent message; restart the broker; verify the queue survives and unacknowledged messages can still be received.
5. Test selectors, TTL, priority, transactions, rollback/redelivery, and large messages if the application requires them.
6. Verify failover/reconnect behavior of **each provider**, because identical APIs do not mean identical failover URLs and reconnect behavior.

At each step, correlate `JMSMessageID`, business `eventId`, and DLQ to avoid confusing duplicate messages with lost messages.

## 7. Lab 2: Same Broker, Completely Non-JMS APIs

### 7.1. STOMP Is a Text Protocol, Not a JMS Java API

If Artemis has a `STOMP` acceptor on 61613, a STOMP client sends text frames like the following (each frame terminated by a **NULL byte 0x00**, represented in the example as `\0`):

```text
CONNECT
accept-version:1.2
host:localhost

\0
```

After the broker replies `CONNECTED`, the client sends:

```text
SEND
destination:demo.stomp
content-type:text/plain

Hello from STOMP\0
```

In practice, frames must follow LF rules, `content-length` if using binary bodies, receipts, and authentication per the STOMP version. The two snippets above are for recognizing **wire frames**, not executable shell commands. In real programs, use a compatible STOMP client library instead of hand-rolling string parsers.

On the Artemis broker, determine which address/routing type `destination` maps to. To clearly illustrate queue vs. topic separation, you can configure prefixes on the STOMP acceptor, for example:

```xml
<acceptor name="stomp">
    tcp://0.0.0.0:61613?protocols=STOMP;anycastPrefix=queue/;multicastPrefix=topic/
</acceptor>
```

Then test `queue/demo.orders` or `topic/demo.events` according to the declared prefixes, while verifying the target address/queue in the Artemis console. Prefixes and auto-create must be checked on the **actual Artemis version in use**; do not assume from another broker that every STOMP client interprets `/queue/...` the same way.

### 7.2. MQTT Uses a Different API Set and Semantics

An IoT device can use Eclipse Paho (or another MQTT client) to `PUBLISH` to topic `devices/room1/temperature` over MQTT, for instance to an Artemis broker with an MQTT acceptor on port 1883.

Equivalent CLI commands when MQTT tools (such as Mosquitto clients) and an authorized account are available:

```bash
# Terminal 1: listen to the topic over MQTT
mosquitto_sub -h localhost -p 1883 \
  -t 'devices/room1/temperature' -q 1

# Terminal 2: publish from a simulated device
mosquitto_pub -h localhost -p 1883 \
  -t 'devices/room1/temperature' -m '27.5' -q 1
```

This example uses **MQTT commands/APIs**, with no `JMSContext`. `-q 1` is **MQTT QoS 1**, which is not identical to JMS `CLIENT_ACKNOWLEDGE` or `DeliveryMode.PERSISTENT`. MQTT subscriptions use `+` and `#` to match topic filters; do not confuse them with wildcard characters in ActiveMQ Classic destination syntax.

If a JMS application on Artemis also needs to read data from an MQTT topic, verify the **MQTT topic → Artemis address/queue and MULTICAST routing** mapping, how subscriptions are established, and test cross-protocol delivery. Sharing the same broker does not mean an MQTT subscription is equivalent to a JMS queue consumer.

## 8. Transport, TLS, and Security Are Yet Another Layer

### 8.1. Distinguishing Channel Protection from the Protocol

A JMS client can use **Core over TCP**, **Core over TLS**, **AMQP 1.0 over TCP**, or **AMQP 1.0 over TLS**. TLS encrypts and authenticates the transport channel; it does not alter the JMS contract or the protocol frames riding on top of TLS.

Example Artemis acceptor fragment for **CORE with TLS**:

```xml
<acceptor name="core-tls">
    tcp://0.0.0.0:61618?protocols=CORE;sslEnabled=true;keyStorePath=/etc/artemis/tls/broker.p12;keyStorePassword=REPLACE_FOR_LAB
</acceptor>
```

This is only a lab fragment: production requires managing secrets outside public files, choosing store types/truststores, trust chains, hostname verification, and TLS versions according to organizational policy. The client must also enable TLS and trust the broker certificate using the syntax of its **client provider**; you cannot keep plaintext `tcp://...` and expect a TLS broker listener to complete a handshake.

AMQP 1.0 can use authentication mechanisms like SASL, while MQTT/STOMP have their own ways of passing credentials. Broker authentication/authorization is what decides what a client is permitted to do with an address/queue. TLS protects the wire, but **does not by itself grant JMS send/receive permissions**.

### 8.2. WebSocket Also Does Not Equal Application Protocol

When deploying a protocol over WebSocket, the path can look like:

```text
Browser / client
  -> WebSocket handshake (HTTP Upgrade)
  -> STOMP or MQTT frames inside WebSocket
  -> appropriate Artemis acceptor
```

WebSocket is a transport/framing layer for applications; STOMP/MQTT still keep their own semantics. A browser cannot arbitrarily connect over WebSocket to a CORE TCP port and expect the broker to translate it into JMS automatically.

### 8.3. Similar-Looking URLs Can Behave Differently

| Client | Example URL | Encoded Protocol | Notes |
| --- | --- | --- | --- |
| Artemis JMS client | `tcp://localhost:61616` | **Artemis Core** | `tcp` is the provider's transport URI |
| ActiveMQ Classic JMS client | `tcp://localhost:61617` | **OpenWire** | Class `org.apache.activemq.ActiveMQConnectionFactory` |
| Qpid JMS client | `amqp://localhost:5672` | **AMQP 1.0** | Qpid URI scheme; ensure matching broker port/protocol |
| STOMP client | `localhost:61613` / library-specific URI | **STOMP** | STOMP library builds `CONNECT`/`SEND` frames |
| MQTT client | `tcp://localhost:1883` per MQTT SDK | **MQTT** | Not an Artemis JMS client even though it also starts with `tcp://` |

When using a shared **multi-protocol port**, rows can point to the same host/port yet still speak different protocols. Therefore, **do not read a port number or `tcp://` string as "the client type"**.

## 9. Choosing an API and Protocol Based on Real Requirements

| Scenario | Application API to Choose | Suitable Client + Wire Protocol | What Must Be Verified |
| --- | --- | --- | --- |
| Java Spring/JMS using native Artemis | JMS/Jakarta Messaging | Artemis JMS client → Core | `javax`/`jakarta` namespace, Artemis version |
| Want to write Java JMS while using open standard AMQP 1.0 | JMS/Jakarta Messaging | API-compatible Qpid JMS → AMQP 1.0 | How JMS features map over AMQP, security, transactions |
| Existing Classic app connecting to an Artemis broker | Classic branch JMS | Classic client → OpenWire on Artemis | Classic-specific features and migration behavior |
| IoT device supporting only MQTT | MQTT API | MQTT client → MQTT | QoS, topic mapping, retained/session behavior on Artemis |
| Integration tool needing simple text frames | STOMP client API | STOMP client → STOMP | Destination mapping, ack mode, receipt |
| Internal Artemis component needing native API | Artemis Core API | Artemis Core client → Core | Differences from JMS, dependencies, and portability |

**Decision point:** If a requirement states "must use JMS", choosing the API only settles the **source code side**. If an integration contract states "AMQP 1.0 required", you must pick a provider with an **AMQP 1.0 codec**—you cannot take the default Artemis JMS client and just change its URI.

### 9.1. When Do You Need to Change the API Too?

Switching from the Artemis JMS client to the Qpid JMS client (both `javax.jms`) is **changing the implementation and wire protocol**, usually preserving most JMS business code. Switching from JMS to an MQTT client typically requires rewriting the entire programming model, error handling, ack/QoS, and subscription model.

If an application uses **Core API specifics** or provider extensions, switching JMS libraries or moving to AMQP may also require refactoring to replace semantics that have no standardized equivalent.

## 10. Diagnosing Errors at the Right Layer

| Symptom | Layer to Check First | Example Causes |
| --- | --- | --- |
| `ClassNotFoundException: javax.jms.*` or `jakarta.jms.*` | **API/classpath** | Missing API JAR, mixed namespaces |
| `ClassCastException` when casting `ConnectionFactory` | **API/provider** | Provider implements `javax.jms` while code uses `jakarta.jms` |
| `Unknown protocol`, handshake error, connection closed immediately | **Wire protocol** | Core client hitting AMQP-only port; Qpid AMQP 1.0 hitting OpenWire-only acceptor |
| `Connection refused` or TCP timeout | **Transport/network** | Wrong port, firewall, broker not listening, bound to localhost |
| TLS handshake failure | **TLS/trust** | Broker requires TLS but client sends plaintext; wrong truststore/hostname |
| `JMSSecurityException` / STOMP `ERROR` due to permissions | **Authentication/authorization** | Wrong credentials or missing send/consume/create permissions |
| Send succeeds but no message appears in the expected queue | **Address / routing** | ANYCAST vs. MULTICAST, prefix, auto-create differs from expectations |
| Message headers/properties change or redelivery differs | **Mapping semantics** | Provider/protocol translation, transactions, selectors, or settlement |
| Reconnect fails after failover | **Client + topology** | Qpid and Artemis Core have different failover and reconnect configs |

Useful observability tools:

- **Artemis console / JMX / CLI:** check active acceptors, connection protocols, addresses, queues, routing types, consumer count, and message count.
- **Broker/client logs:** protocol handshake, authentication, security exceptions, connection drops.
- **TCP connect test:** only tells you whether the port is open; **does not** confirm the right wire protocol.
- **Wireshark or packet capture in a lab:** inspect handshakes/protocols (with TLS you only see encrypted layers unless decryption conditions exist); never log credentials.
- **Compatibility test:** publish via provider A, consume via provider B, compare event ID + properties + ack/transactions.

### 10.1. A Typical Misconfiguration

Broker configuration:

```xml
<acceptor name="amqp">tcp://0.0.0.0:5672?protocols=AMQP</acceptor>
```

Application creates:

```java
new org.apache.activemq.artemis.jms.client
        .ActiveMQConnectionFactory("tcp://localhost:5672");
```

The Java application still uses the **right JMS API**, and port 5672 is still **open**, yet this client sends **Core frames** while the listener only understands **AMQP 1.0**. The fix is to use the **Qpid JMS provider** with `amqp://localhost:5672`, or open a proper CORE acceptor and connect the Core client to it.

Merely changing `tcp://localhost:5672` to a URL containing the word "amqp" on the Artemis Core client is **not** a valid way to change codecs. The protocol is determined by the client library.

## 11. Lab to Independently Verify API/Wire/Transport

Set up three tests against the **same lab Artemis broker**:

1. **Same API, different wire:** run `JmsOverTwoProtocols` using Artemis JMS Core and Qpid JMS AMQP against the same ANYCAST queue. Both must PASS; monitor the broker to confirm two different connection protocols.
2. **Same wire, different API:** compare the Artemis JMS client with an Artemis Core API program (both speaking Core protocol), sending to the same queue with configured semantics; verify body and ack.
3. **Same wire, different transport:** test the Artemis Core client over lab TCP and against a Core+TLS listener; the JMS API stays unchanged, while the client must use valid SSL/trust settings. Never send plaintext credentials in production tests.

Then intentionally inject failures:

- Point the Artemis Core client at an AMQP-only port: observe the handshake error.
- Point Qpid JMS at a closed port: observe the TCP connection error.
- Switch code to `jakarta.jms.*` while keeping a `javax.jms` provider: observe compile/classpath failure.
- Send to an address with mismatched routing configuration: observe destination/queue metrics.
- Cut the network while a producer sends a persistent message: verify uncertain outcome state and idempotency.

Record a results table:

| Test | API | Provider | Wire | Transport | Expected Result |
| --- | --- | --- | --- | --- | --- |
| T1 | `javax.jms` | Artemis JMS | CORE | TCP 61616 | Send/receive PASS |
| T2 | `javax.jms` | Qpid JMS | AMQP 1.0 | TCP 5672 | Send/receive PASS |
| T3 | Artemis Core API | Artemis Core client | CORE | TCP 61616 | Message delivery PASS |
| T4 | `javax.jms` | Artemis JMS | CORE | TLS 61618 | TLS-verified connection, send/receive PASS |
| T5 (negative) | `javax.jms` | Artemis JMS | CORE | TCP 5672, AMQP only | Handshake rejected, no false message |

**Completion criteria:** identify **all four layers accurately** in each test; verify the connection protocol type on the broker; distinguish errors across client classpath, handshake, transport, TLS, and routing.

## 12. Production Configuration Checklist

- [ ] Specify the application API: `javax.jms` / `jakarta.jms` / Core / STOMP / MQTT.
- [ ] Specify the exact **`ConnectionFactory` class name** and Maven dependency; do not just write "JMS client".
- [ ] Specify the **wire protocol**: CORE / AMQP 1.0 / OPENWIRE / STOMP / MQTT.
- [ ] Broker `acceptor` enables the right protocol(s) and binds the right interface/port; do not confuse `connector` with listener.
- [ ] Verify actual TCP/TLS/WebSocket connectivity and client-side certificates, trust, and hostname verification.
- [ ] Verify destination mapping to Artemis address, queue, and ANYCAST/MULTICAST routing.
- [ ] Test actual features: headers, selectors, ack/transactions, redelivery, durable subscriptions, TTL, DLQ, failover.
- [ ] Disable unused protocols/ports, enforce least-privilege broker permissions, and keep production credentials out of code.
- [ ] Test both producer A → consumer B and producer B → consumer A when interoperability is required.
- [ ] Record exact client/broker **versions**, especially when upgrading from Classic to Artemis or migrating from `javax.jms` to `jakarta.jms`.

## 13. Self-Check Questions

1. Two applications both call `JMSProducer.send`; why can one send Core frames while the other sends AMQP 1.0 frames?
2. How do `org.apache.activemq.ActiveMQConnectionFactory` and `org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory` differ?
3. The broker has an acceptor on 5672 enabling only AMQP. Why can an Artemis JMS Core client using `tcp://localhost:5672` still not send?
4. If a device uses MQTT QoS 1, can it be treated as equivalent to JMS `CLIENT_ACKNOWLEDGE`? Why or why not?
5. Does testing that a TCP port is open prove the client chose the right protocol?
6. Why can two clients using the same Queue name still fail to receive the same messages when routing configurations differ?
7. Which layer changes when switching from CORE/TCP to CORE/TLS? Does it require rewriting JMS business logic?

**Hints:** (1) different providers/codecs; (2) Classic OpenWire vs. Artemis Core; (3) codec does not match acceptor; (4) no, different contracts; (5) no; (6) address/queue/routing/prefixes determine it; (7) transport and TLS settings change, while the JMS API can remain unchanged.

## 14. Official Documentation for Version Verification

- [Apache ActiveMQ Artemis — Protocols and Interoperability](https://artemis.apache.org/components/artemis/documentation/latest/protocols-interoperability.html): protocols, semantics, and message exchange between clients.
- [Apache ActiveMQ Artemis — Configuring Transports](https://artemis.apache.org/components/artemis/documentation/latest/configuring-transports.html): acceptors/connectors, TCP, and TLS.
- [Apache ActiveMQ Artemis — AMQP](https://artemis.apache.org/components/artemis/documentation/latest/amqp.html): AMQP 1.0 configuration.
- [Apache ActiveMQ Artemis — STOMP](https://artemis.apache.org/components/artemis/documentation/latest/stomp.html): STOMP acceptors and destination mapping.
- [Apache ActiveMQ Artemis — MQTT](https://artemis.apache.org/components/artemis/documentation/latest/mqtt.html): topics, QoS, and MQTT sessions on Artemis.
- [Apache ActiveMQ Artemis — OpenWire](https://artemis.apache.org/components/artemis/documentation/latest/openwire.html): supporting ActiveMQ Classic clients via OpenWire.
- [Apache ActiveMQ Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): mapping addresses, queues, ANYCAST, and MULTICAST.
- [Apache ActiveMQ Artemis — Client Classpath](https://artemis.apache.org/components/artemis/documentation/latest/client-classpath.html): choosing the right Artemis JMS/Jakarta client and dependencies.
- [Apache Qpid JMS](https://qpid.apache.org/components/jms/): Java JMS provider using AMQP 1.0.

> **Remember:** Choosing the **API** determines which methods the application calls; choosing the **provider** determines which **wire protocol** frames those calls become; the **acceptor** determines which frames the broker understands; **transport/TLS** determines which channel the frames travel over. After decoding, it is **address/queue/routing** that decides which consumer receives the message.
