# Classic Transport Connectors and Artemis Acceptors & Connectors

> **Chapter:** Connection Protocols  
> **Scope:** Apache ActiveMQ Classic and Apache Artemis in Java/JMS asynchronous messaging over queues/topics. Focuses on **network endpoints and connection direction**: Classic `transportConnector`, Artemis `acceptor`, and `connector`. This lesson does not replace queue, redelivery, DLQ configuration, or general environment setup guides.

## 1. Distinguish Three Concepts in One Minute

The word *connector* appears in both brokers, yet **does not serve the same role**. Whenever reading a configuration, determine whether a component is **opening a port to receive connections** or simply **describing an address to connect out to**.

| Component | Where Defined | Connection Direction | What It Does |
|---|---|---|---|
| **Classic `transportConnector`** | `<transportConnectors>` in `conf/activemq.xml` | **Inbound**: broker socket waiting for clients or other brokers to connect | Binds/listens on a URI, e.g., `tcp://0.0.0.0:61616`, accepting OpenWire or another transport protocol |
| **Classic `networkConnector`** | `<networkConnectors>` in broker config | **Outbound** to another broker | Creates a network bridge via `static:`/discovery; this is the concept closest to "broker A connecting to broker B" |
| **Artemis `acceptor`** | `<acceptors>` in `etc/broker.xml` | **Inbound**: broker socket waiting for connections | Binds/listens on Netty TCP or in-VM; one TCP acceptor can handle multiple wire protocols |
| **Artemis `connector`** | `<connectors>` in `etc/broker.xml` | **Outbound**: describes how to reach another endpoint | A transport endpoint referenced by cluster connections, bridges, HA, or other components |

Diagram of two Artemis nodes:

```text
Java/JMS client ──TCP(Core)──▶ [acceptor 61616] ARTEMIS A
                                           │
                  <connector name="peer-b">│  (outbound address)
                                           ▼
                                   [acceptor 61616] ARTEMIS B
```

In this diagram, declaring `<connector name="peer-b">` **is not enough to open a connection by itself**. A mechanism such as a `cluster-connection` or core bridge must reference that connector name. Conversely, an `acceptor` opens its listener right after the broker starts cleanly, even before any client arrives.

### Three Layers Must All Match

1. **Transport:** TCP, TLS over TCP, in-VM… determines physical connectivity and encryption.
2. **Wire protocol:** Classic OpenWire, Artemis Core, AMQP 1.0, STOMP, or MQTT. Sharing TCP/61616 **does not** imply the same protocol.
3. **Java-side JMS provider:** Classic's `org.apache.activemq.ActiveMQConnectionFactory` speaks OpenWire; Artemis's `org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory` speaks Core. Both classes may implement `jakarta.jms.ConnectionFactory`, yet they do not send the same wire packets.

JMS is an application API; `tcp://host:port` is a transport address; compatibility requires matching both the **provider** and the **protocols accepted by the listener**.

## 2. Classic: Declaring `transportConnector` to Open a Listener

Classic reads its listener list from `<transportConnectors>` inside `<broker>` in `activemq.xml`. Example elements to **integrate into your active complete configuration file**:

```xml
<transportConnectors>
    <!-- OpenWire: ActiveMQ Classic Java client -->
    <transportConnector name="openwire"
                        uri="tcp://0.0.0.0:61616"/>

    <!-- AMQP 1.0: e.g. Apache Qpid JMS -->
    <transportConnector name="amqp"
                        uri="amqp://0.0.0.0:5672"/>

    <!-- STOMP: e.g. STOMP client applications -->
    <transportConnector name="stomp"
                        uri="stomp://0.0.0.0:61613"/>
</transportConnectors>
```

Meaning of each field:

- `name` identifies the transport connector for administration and logs. It is **not** a queue/topic name.
- `uri` determines the transport protocol and socket **bind** address. `0.0.0.0` listens on all IPv4 interfaces of the host/container; it is not an address remote clients are allowed to connect to.
- `tcp://...` in Classic config is the standard OpenWire listener; AMQP, STOMP, and MQTT need their corresponding transport/connectors unless using `AUTO`.
- Each TCP listener needs a unique available address/port pair. Never define two independent listeners binding `0.0.0.0:61616` on the same host.

If you only need one listener for OpenWire clients, **remove unused connectors** to minimize open ports. For multiple protocols, you can separate ports for per-group observability/security or enable protocol auto-detection.

### Classic `tcp`, `nio`, `ssl`, and `auto`

| Classic Broker-Side URI | Meaning | Common Misconception |
|---|---|---|
| `tcp://0.0.0.0:61616` | TCP listener for OpenWire | Does not encrypt traffic |
| `nio://0.0.0.0:61616` | OpenWire listener using Java NIO on the broker | OpenWire clients still usually use `tcp://hostname:61616`; `nio` is mainly server-side transport |
| `ssl://0.0.0.0:61617` | OpenWire over TLS | Requires a valid SSL context/certificate and matching client URI |
| `nio+ssl://0.0.0.0:61617` | NIO listener combined with TLS | Server-side choice; do not assume clients must write `nio+ssl` |
| `auto://0.0.0.0:61616` | Auto-detects OpenWire, STOMP, AMQP, MQTT on one port | Classic's AUTO mechanism, not Artemis Core |
| `auto+ssl://0.0.0.0:61617` | AUTO over TLS | Still requires certificates, TLS checks, and broker authentication |
| `auto+nio://0.0.0.0:61616` | AUTO using NIO | Check Classic version; AUTO arrived in 5.13.0 |

**Example replacing OpenWire-only with AUTO:** use only **one of the two** listeners below on the same port:

```xml
<!-- Option 1: OpenWire only -->
<transportConnector name="openwire" uri="tcp://0.0.0.0:61616"/>

<!-- Option 2: replace the listener above with AUTO;
     do not configure both on port 61616 -->
<transportConnector name="multi-protocol" uri="auto://0.0.0.0:61616"/>
```

Classic `AUTO` detects one of the wire protocols supported by that mechanism. Do not treat it as equivalent to Artemis `CORE`: an Artemis Core client cannot natively connect to a Classic AUTO listener.

### URI Parameters and XML Escaping

If a transport URI has multiple `&`-separated options, you must **XML-escape `&` as `&amp;`**. The example below shows two common OpenWire parameters:

```xml
<transportConnector
    name="openwire-limited"
    uri="tcp://0.0.0.0:61616?wireFormat.maxFrameSize=10485760&amp;transport.soTimeout=30000"/>
```

`wireFormat.maxFrameSize` caps OpenWire frame sizes; its value may need coordination with clients and large-message policies. `transport.soTimeout` is a socket timeout and **does not** replace authentication timeouts, inactivity monitors, or broker resource policies. Only configure options you truly need and verify they are supported by your running version.

### Classic `networkConnector` Is Not `transportConnector`

For Classic broker A to establish a network bridge to Classic broker B, it needs a **separate outbound config**, e.g.:

```xml
<!-- Place inside <broker> of Classic A; not inside <transportConnectors>. -->
<networkConnectors>
    <networkConnector
        name="to-classic-b"
        uri="static:(tcp://classic-b.internal:61616)"
        duplex="false"/>
</networkConnectors>
```

Broker B must have an inbound `transportConnector` listening on that host/port; configuring a network connector on A does not open a listener on B. Network bridges have their own message forwarding, subscription, TTL, and reconnect rules; **TCP reachability alone does not prove messages flow in the right direction**. In multi-broker topologies, also test duplicates, loops, and consumers across the bridge.

## 3. Artemis: `acceptor` Receives, `connector` Reaches Out

Artemis stores configuration in `etc/broker.xml`. Acceptors usually use Netty TCP, while connectors define target endpoints for broker components to reference.

### 3.1. Acceptor: Bind Sockets and Choose Protocols

Example with a **single multi-protocol port**:

```xml
<!-- Child elements live inside <core> of broker.xml. -->
<acceptors>
    <acceptor name="client-port">tcp://0.0.0.0:61616?protocols=CORE,OPENWIRE,AMQP;connectionsAllowed=500</acceptor>
</acceptors>
```

This listener:

- Binds TCP at `0.0.0.0:61616`, so clients outside the container can connect via IP/DNS and published/firewalled ports.
- Accepts **Core**, **OpenWire**, and **AMQP 1.0** on the same port. The broker inspects handshake data to pick the right handler.
- Caps connections on this acceptor at `500` via `connectionsAllowed`. Once reached, the broker can reject new connections; client timeouts/errors vary by provider.
- **Does not** enable STOMP/MQTT on this listener because they are absent from `protocols`.

In Artemis, if you **omit the `protocols` parameter**, the acceptor defaults to supporting the protocols shipped with that broker build. Configuring an explicit allowlist therefore makes intent clear, especially when dedicating a port to a specific application group.

**Example separating ports by role:**

```xml
<acceptors>
    <acceptor name="core-only">tcp://0.0.0.0:61616?protocols=CORE</acceptor>
    <acceptor name="openwire-only">tcp://0.0.0.0:61617?protocols=OPENWIRE</acceptor>
    <acceptor name="amqp-only">tcp://0.0.0.0:5672?protocols=AMQP</acceptor>
</acceptors>
```

Each acceptor is an independent listener. When switching from a multi-protocol config to dedicated ports, update **application URIs** and firewall/network rules too; adding `protocols=AMQP` alone will not make applications switch ports automatically.

### 3.2. Connector: Reachable Outbound Endpoint, Does Not Bind Ports

```xml
<connectors>
    <!-- Advertisable address of node A itself for other cluster members -->
    <connector name="node-a">tcp://artemis-a.internal:61616</connector>

    <!-- Node B endpoint that node A needs to contact -->
    <connector name="node-b">tcp://artemis-b.internal:61616</connector>
</connectors>
```

Artemis uses connectors in cluster connections, core bridges, and certain HA setups. **Merely declaring two `<connector>` entries does not open sockets, form a cluster, or route any queues.** Target endpoints must have listening acceptors, working DNS/networking, and valid security credentials.

**Example referencing connectors in a cluster connection** (minimal snippet only; requires complete cluster security and configuration on both sides):

```xml
<cluster-connections>
    <cluster-connection name="orders-cluster">
        <address>orders.</address>
        <connector-ref>node-a</connector-ref>
        <retry-interval>1000</retry-interval>
        <message-load-balancing>ON_DEMAND</message-load-balancing>
        <max-hops>1</max-hops>
        <static-connectors>
            <connector-ref>node-b</connector-ref>
        </static-connectors>
    </cluster-connection>
</cluster-connections>
```

Here `node-a` is the connector representing the local node's address advertised in the topology; `node-b` is the initial peer to contact. For this to actually work, **node B must have its own broker, a matching acceptor, and compatible cluster credentials**, and typically symmetrical configuration back toward node A. `<address>orders.</address>` is the address prefix tracked by the cluster connection, not a JMS queue declaration.

A connector used for a **Core cluster** is not a generic tool to link Artemis to Classic merely because Classic has a TCP port. The two products only interoperate when both use a compatible protocol/bridge mechanism (such as OpenWire clients or an AMQP bridge with the right provider), and routing/message semantics must be tested separately.

### 3.3. A Normal Java Client Does Not Need a `<connector>` on the Broker

A JMS application using the Artemis client can supply the URI directly:

```java
import jakarta.jms.ConnectionFactory;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

ConnectionFactory cf =
    new ActiveMQConnectionFactory("tcp://artemis-a.internal:61616");
```

The Java factory creates the required client-side connector/transport from the URI. You do not need to add `<connector name="java-app">` to `broker.xml` for every producer/consumer application. That avoids bloating Artemis configuration as microservices grow.

## 4. Endpoint Selection Matrix by Client and Broker

| Client / Wire Protocol | Classic `tcp://...:61616` OpenWire | Classic `auto://...` | Artemis Acceptor `protocols=CORE` | Artemis Acceptor `protocols=CORE,OPENWIRE,AMQP` |
|---|:---:|:---:|:---:|:---:|
| Classic `ActiveMQConnectionFactory` / OpenWire | ✓ | ✓ | ✕ | ✓ |
| Artemis `ActiveMQConnectionFactory` / Core | ✕ | ✕ | ✓ | ✓ |
| AMQP 1.0 JMS provider / AMQP | ✕ | ✓ | ✕ | ✓ |
| STOMP client / STOMP | ✕ | ✓ | ✕ | ✕ |

Legend: **✓** viable protocol path when the broker enables the protocol and is properly configured; **✕** rejected by the stated listener. This table **does not** automatically validate authentication, TLS, transactions, durable subscriptions, message mapping, or all client versions. In particular, an "AMQP client" must speak **AMQP 1.0** when connecting to the brokers shown.

For instance, a Java 17 app using `jakarta.jms` can:

- Connect to Classic 6.x via the **Classic OpenWire client** using `tcp://classic:61616`.
- Connect to Artemis via the **Artemis Core client** using `tcp://artemis:61616`.
- Connect to an Artemis acceptor enabling `OPENWIRE` using the **Classic OpenWire client** if that version/feature combination has been tested.

Changing the URI **without changing the JMS provider** only changes the target location; it does not translate Core into OpenWire. Many "port is open yet connection fails" issues stem from this exact mistake.

### Protocol and Port Quick Reference

| Example Port | Common in Classic | Common in Artemis | What to Verify |
|---|---|---|---|
| `61616` | OpenWire over `tcp`, or AUTO if configured | Core / multi-protocol Netty | Does the actual listener accept the client's protocol? |
| `61617` | Often TLS or secondary connector | Often OpenWire or TLS acceptor | Never guess from port number alone |
| `5672` | AMQP connector | AMQP acceptor | Is AMQP 1.0 open? Is TLS enabled? |
| `61613` | STOMP connector | STOMP acceptor (if configured) | Are STOMP client and frame encoding right? |
| `1883` | MQTT connector | MQTT acceptor (if configured) | Do not confuse MQTT with JMS |

Port numbers are **common conventions**, guaranteed neither by JMS nor by product names. Actual runtime configuration determines what listens where.

## 5. Bind Addresses, Client-Visible Addresses, and Container Environments

Distinguish the **bind/listen** address from the address **used by clients or other brokers to connect**.

| String | Proper Meaning | Do Not Use For |
|---|---|---|
| `0.0.0.0:61616` on acceptor/transportConnector | Binds all IPv4 interfaces of the container/host | Target URI inside an app running on another host |
| `127.0.0.1:61616` | Loopback of the **current network namespace** only | Connections from other containers/hosts without port publishing/forwarding |
| `broker:61616` | Service/container DNS within the same Docker Compose network | Clients outside Docker lacking matching DNS |
| `broker.company.internal:61616` | DNS reachable across the deployment network | Container bind address if that hostname does not belong to a container interface |
| `localhost:61616` in Java on the host | Host port published to the broker | Java running inside another container, because `localhost` points to the **Java container itself** |

Example Compose publishing the port only to the development host:

```yaml
services:
  broker:
    # image and volumes configured separately
    ports:
      - "127.0.0.1:61616:61616"
```

Inside the broker container, the listener still binds an appropriate interface, usually `0.0.0.0:61616`. Java running on the host connects to `tcp://127.0.0.1:61616`, while Java in another container connects to `tcp://broker:61616` over the Docker network. Binding `127.0.0.1` on the host **does not** automatically block traffic between containers on the same Docker network; configure broker authentication and permissions too.

### Why Should an Artemis `connector` Address Not Be `0.0.0.0`?

Acceptors use `0.0.0.0` to **listen**. Node A's connector is used by clusters/bridges as a **reachable address**. Writing:

```xml
<!-- DO NOT use as an advertised address for other nodes -->
<connector name="node-a">tcp://0.0.0.0:61616</connector>
```

leaves node B without a valid address to contact node A. Replace it with a DNS name or IP reachable from B, such as `tcp://artemis-a.internal:61616`. In Kubernetes, account for Service DNS, headless Services, NAT, topology updates, and pod lifecycles; do not assume a container's internal hostname is reachable across nodes.

In Classic, `transportConnector` is also a **bind address**; when using failover or topology updates, ensure the broker advertises client-reachable addresses. Use the publish/advertise settings supported by your version and test from real client environments, especially across NAT or reverse proxies.

## 6. Transport Security: TLS and Authentication Are Two Separate Jobs

A client connecting over TLS is not automatically authorized to send messages. Conversely, a client with valid username/password credentials connecting over plaintext `tcp://` can leak credentials and payloads on untrusted networks.

| Layer | Classic | Artemis | How to Verify |
|---|---|---|---|
| Channel encryption | `ssl://`, `nio+ssl://`, or `auto+ssl://` with SSL context | `sslEnabled=true` on Netty acceptor and matching client transport | TLS handshake, certificate chain, hostname verification |
| Client authentication | `simpleAuthenticationPlugin`, JAAS, or chosen mechanism | Security manager/JAAS, users/roles; optional mTLS | Valid/invalid user, valid/invalid cert, broker logs |
| Authorization | Destination authorization plugin | `security-settings` per address/queue | Unauthorized producers/consumers must be rejected |
| Exposure | Per-connector bind and firewall | Per-acceptor bind and firewall | Only required ports are reachable |

**Classic TLS listener, brief sketch:**

```xml
<transportConnectors>
    <!-- Requires a valid <sslContext> on the broker, not just changing the scheme -->
    <transportConnector name="openwire-tls"
                        uri="ssl://0.0.0.0:61617"/>
</transportConnectors>
```

**Artemis TLS acceptor, brief sketch:**

```xml
<!-- Partial configuration only; cannot run without keystore and password. -->
<acceptor name="core-tls">tcp://0.0.0.0:61617?protocols=CORE;sslEnabled=true;keyStorePath=/etc/broker/tls/broker.p12;keyStoreType=PKCS12</acceptor>
```

In Artemis, supply the keystore password **using a secret/masked-credential mechanism supported by your deployment** and configure a truststore on the client. For mTLS, also check `needClientAuth=true` on the acceptor and a truststore trusting client certificates. Never commit private keys, passwords, or sensitive certificates to Git. Never set `trustAll=true` on connectors to "fix" production certificate errors; fix the certificate chain, hostname, or truststore properly.

**Warning on URLs with parameters:** In Artemis XML, many documentation examples use `;` to separate Netty options. In URIs using `&`, XML-escape it to `&amp;` just like in Classic. Follow the valid syntax for your exact broker/version; a single invalid character can prevent the listener from parsing at startup.

## 7. Java/JMS: Verifying the Same Queue Name Across Two Different Transports

To test **transport**, write a small program that sends and receives a message tagged with a random marker on a lab queue, running it with **one broker-matching provider at a time**. Never treat opening a TCP socket as sufficient proof of handshake, authentication, and JMS functionality.

### 7.1. Maven Dependencies by Broker

Assuming JDK 17 and `jakarta.jms`.

**Classic 6.4.x / OpenWire**:

```xml
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>activemq-client</artifactId>
    <version>6.4.0</version>
</dependency>
```

**Artemis 2.57.x / Core** (place in a **separate Artemis test project**, replacing the Classic provider dependency):

```xml
<dependency>
    <groupId>org.apache.artemis</groupId>
    <artifactId>artemis-jakarta-client</artifactId>
    <version>2.57.0</version>
</dependency>
```

If using Classic 5.x, `activemq-client` normally belongs to the `javax.jms` namespace, with separate Jakarta client artifacts in 5.18.1+/5.19.x. Do not try to bridge `javax.jms` and `jakarta.jms` with casts. The examples below use only the two **Jakarta** client lines shown.

### 7.2. Shared JMS Probe Logic

**`TransportProbe.java`:**

```java
import jakarta.jms.ConnectionFactory;
import jakarta.jms.JMSContext;
import jakarta.jms.Queue;
import java.util.UUID;

public final class TransportProbe {
    private TransportProbe() {}

    public static void run(ConnectionFactory factory,
                           String user, String password) {
        String marker = "probe-" + UUID.randomUUID();
        try (JMSContext context =
                 factory.createContext(user, password, JMSContext.AUTO_ACKNOWLEDGE)) {
            Queue queue = context.createQueue("lab.transport.probe");

            context.createProducer().send(queue, marker);
            String received = context.createConsumer(queue)
                .receiveBody(String.class, 5000L);

            if (!marker.equals(received)) {
                throw new IllegalStateException(
                    "No matching message; received=" + received);
            }
            System.out.println("PASS " + marker);
        }
    }
}
```

This snippet depends only on `jakarta.jms.ConnectionFactory`, so it can be reused across two lab apps with **different providers**. Queue `lab.transport.probe` must exist or auto-create must be allowed, and the account must hold send and receive permissions. When running multiple concurrent tests, isolate queues per run or use selectors/correlation IDs so tests do not steal each other's messages.

**Classic application main class** (compiled with `activemq-client:6.4.0`):

```java
import org.apache.activemq.ActiveMQConnectionFactory;

public class ProbeClassic {
    public static void main(String[] args) {
        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");
        if (user == null || password == null) {
            throw new IllegalStateException("Missing broker credentials");
        }

        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");
        TransportProbe.run(factory, user, password);
    }
}
```

**Artemis application main class** (compiled with `artemis-jakarta-client:2.57.0`):

```java
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public class ProbeArtemis {
    public static void main(String[] args) {
        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");
        if (user == null || password == null) {
            throw new IllegalStateException("Missing broker credentials");
        }

        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");
        try {
            TransportProbe.run(factory, user, password);
        } finally {
            factory.close();
        }
    }
}
```

In both programs, the URI strings look identical yet the **providers emit different protocols**. When the Artemis acceptor only allows `CORE`, the Artemis program passes and the Classic OpenWire program is rejected at the protocol layer. When switching to `protocols=CORE,OPENWIRE` with compatible security settings, you can test both providers against Artemis; still, test real message behaviors beyond basic probes before claiming production compatibility.

This program only verifies **connection + basic send/receive + basic permissions**. It does not prove transactions, XA, durable subscriptions, DLQs, failover, message durability, or performance. Those features require dedicated tests aligned with system goals.

### 7.3. Matrix Testing

| Broker/Config | Test Client | Expected Outcome |
|---|---|---|
| Classic `tcp://127.0.0.1:61616` OpenWire | `ProbeClassic` | PASS with valid user/queue |
| Classic OpenWire only | `ProbeArtemis` Core | FAIL: incompatible protocol |
| Artemis `protocols=CORE` | `ProbeArtemis` | PASS with valid user/queue |
| Artemis `protocols=CORE` | `ProbeClassic` OpenWire | FAIL: protocol blocked |
| Artemis `protocols=CORE,OPENWIRE` | Both probes, run **separately** | Both can PASS per provider; verify version compatibility |
| Artemis `protocols=AMQP` | Artemis Core probe | FAIL: protocol blocked; AMQP requires switching providers |

Do not run "intentional FAIL" tests in production; use a dedicated lab broker and inspect server logs to distinguish protocol rejection from invalid credentials.

## 8. From "Open Port" to "Healthy JMS Connection": Verification Order

### 8.1. Checking Listeners and Network

On the Linux host running the broker:

```bash
# Checks listening processes only; does not prove JMS works.
ss -lnt | grep -E ':61616|:61617|:5672'

# Checks TCP reachability from where the client runs (if nc is installed).
nc -vz broker.example.internal 61616
```

On Windows PowerShell:

```powershell
Test-NetConnection broker.example.internal -Port 61616
```

If checks fail, inspect layer by layer: broker running, listener bound to right interface/port, container port published if needed, DNS, firewalls, network policies, and routing. Do not tweak JMS passwords before TCP can even handshake.

### 8.2. Checking TLS When Listeners Are Encrypted

```bash
# Use only when the port is actually configured for TLS.
openssl s_client -connect broker.example.internal:61617 \
  -servername broker.example.internal
```

Verify the certificate chain, expiration dates, SAN/hostname, and Java client truststore. `openssl s_client` alone does not prove the Java app trusts the certificate or has broker permissions; you still must run the JMS probe over the proper TLS URI.

### 8.3. Checking Startup and Protocol Status

Look in Classic/Artemis logs for:

- Which listeners **started** on which addresses; any `BindException: Address already in use` errors.
- Whether the Artemis acceptor loaded the requested protocol managers, or logged invalid parameter warnings.
- Messages like "bad magic", "invalid wire format", "protocol not recognized", SSL handshake errors, or authentication rejections.
- Whether an Artemis node connected its cluster/bridge to the target connector; seeing `<connector>` in XML does not guarantee an active link.

Once `nc`/`Test-NetConnection` passes, run the Java probe to test **wire protocol + authentication + JMS**. On failure, capture both server logs and client stack traces with matching timestamps instead of guessing port numbers.

## 9. Real-World Errors and Root Cause Isolation

| Symptom | Common Cause | How to Verify/Fix |
|---|---|---|
| Immediate `Connection refused` | No listener on target host/port; bound to loopback in wrong namespace | Check `ss`, startup logs, bind address / published ports |
| Connect timeout | Firewall, routing, DNS, pod/service endpoint, connection limit, or listener not ready | Test from client location; check `connectionsAllowed` and logs |
| TCP opens, but JMS connect fails immediately | Core client hitting OpenWire, OpenWire hitting CORE-only acceptor, or AMQP hitting wrong port | Check exact client provider and `protocols`/transport URI |
| SSL handshake failure | Client sends plaintext to TLS port or does not trust server cert | Compare URL scheme, `sslEnabled`, keystore/truststore, cert hostname |
| Auth succeeds, but sending to queue is denied | User lacks send/consume permissions on address | Check security/authorization without blindly loosening permissions |
| `Address already in use` | Two connectors/acceptors binding the same IP:port | Review all listeners and Docker port mappings |
| App inside container connects to `localhost` and fails | `localhost` refers to the app container, not the broker | Use Docker service DNS or exposed reachable address |
| Artemis cluster does not form despite `<connectors>` | Connector unreferenced, remote acceptor not listening, or wrong cluster credentials | Inspect `cluster-connection`, `connector-ref`, DNS, and cluster auth |
| Another Artemis node tries connecting to `0.0.0.0` and fails | Bind address used as advertised address | Change connector to a DNS/IP reachable from remote nodes |
| Classic network bridge does not forward messages | Only `transportConnector` opened or `networkConnector` lacks matching demand/subscriptions | Inspect `networkConnectors`, bridge status, demand/filters/TTL |
| Multi-protocol port behaves strangely on message properties | Different JMS provider, AMQP mapping, or cross-broker feature gap | Test headers/bodies, selectors, topics, transactions, redelivery |

### Analyzing a "Classic Client to Artemis" Case

Suppose:

```text
Client: org.apache.activemq.ActiveMQConnectionFactory
Client URI: tcp://artemis.internal:61616
Broker: Artemis
Acceptor: tcp://0.0.0.0:61616?protocols=CORE
TCP test: PASS
JMS test: FAIL
```

Diagnosis: the Classic client speaks **OpenWire**, whereas the acceptor enables only **Core**. The fix depends on your goal:

1. Keep the Classic client: enable `OPENWIRE` on the Artemis acceptor and run client/provider compatibility tests.
2. Migrate to Artemis Core: change the **JMS dependency/provider** in the application (not just the URL) and connect to the `CORE`-enabled acceptor.

Do not "fix" errors by disabling authentication or pointing JMS clients to management console port `8161`. The HTTP management port is not a JMS transport.

## 10. Pre-Handoff Configuration Checklist

| Question | Classic | Artemis |
|---|---|---|
| Is the TCP-receiving component declared properly? | `transportConnector` | `acceptor` |
| Is the broker-to-broker outbound component declared properly? | `networkConnector` / network bridge | `connector` referenced by cluster/bridge/HA |
| Bound to the right interface and port? | `uri` of transportConnector | URL of acceptor |
| Does the client URI use a reachable address? | `tcp://dns:port`, `ssl://...`, failover if applicable | Artemis client `tcp://dns:port`, TLS options if applicable |
| Does the protocol match the provider? | OpenWire or enabled AUTO/AMQP/STOMP | Explicit `protocols=CORE,OPENWIRE,AMQP,...` |
| Is TLS fully configured? | SSL context, certs, client trust | `sslEnabled`, keystore/truststore, hostname verification |
| Is broker-to-broker actually running? | Active bridge forwarding expected messages | Active cluster/bridge with valid `connector-ref` |
| Which layers have been tested? | Socket → protocol → JMS → business | Socket → protocol → JMS → business |

**Lab acceptance criteria:** create a Classic `transportConnector` or Artemis `acceptor` with the proper URI; have a matching Java client provider send/receive a lab message; run one intentional protocol-mismatch test to observe the failure cause; verify an outbound Artemis `connector` only takes effect when referenced; record bind address, client-reachable endpoint, wire protocol, TLS config, and timestamped logs. Never mark PASS merely because `telnet` or `nc` opened a socket.

## Official Reference Documentation

1. [ActiveMQ Classic — Configuring Transports](https://activemq.apache.org/components/classic/documentation/configuring-transports): `transportConnector`, TCP/NIO/SSL URIs, and server-side options.
2. [ActiveMQ Classic — AUTO Transport](https://activemq.apache.org/components/classic/documentation/auto): automatic detection for OpenWire, STOMP, AMQP, and MQTT.
3. [ActiveMQ Classic — Networks of Brokers](https://activemq.apache.org/components/classic/documentation/networks-of-brokers): `networkConnector`, `static:`, bridges, and outbound routing.
4. [Apache Artemis — Configuring the Transport](https://artemis.apache.org/components/artemis/documentation/latest/configuring-transports.html): `acceptors`, `connectors`, Netty TCP, TLS, and parameters.
5. [Apache Artemis — Protocols and Interoperability](https://artemis.apache.org/components/artemis/documentation/latest/protocols-interoperability.html): multi-protocol acceptors and protocol names `CORE`/`OPENWIRE`/`AMQP`/`STOMP`/`MQTT`.
6. [Apache Artemis — Clusters](https://artemis.apache.org/components/artemis/documentation/latest/clusters.html): `connector-ref`, `static-connectors`, cluster connections, and topology.
