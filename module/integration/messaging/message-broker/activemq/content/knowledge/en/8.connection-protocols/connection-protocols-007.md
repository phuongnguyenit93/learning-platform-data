# Configuring URIs, Ports, Timeouts, and Dead Connection Detection

> **Chapter:** Connection Protocols  
> **Scope:** Apache ActiveMQ Classic and Apache ActiveMQ Artemis; Java JMS/Jakarta Messaging connections to a broker over TCP, URI parameters, timeouts, heartbeats, dead connection detection, and reconnect behavior.

## 1. Scenario: TCP Connection Still Exists, Yet the Broker Stopped Responding

The `OrderWorker` service uses JMS to consume from queue `orders.jobs`. Once, the network path between the application container and the broker breaks with **packet drops**: the socket receives neither a `FIN` nor an `RST` packet. The worker still sees the old connection in memory, while no data crosses the network. Without dead connection detection, consumers can hang waiting, in-flight messages may not be released promptly, and reconnect logic will not trigger as expected.

To analyze this accurately, answer **four distinct questions**:

1. **Where does it connect?** Client URI, hostname, port, and protocol must match the broker listener.
2. **How long does it wait when connecting or calling the broker?** TCP connect timeout, synchronous call response timeout, and message receive timeout **are not the same thing**.
3. **How is a dead peer detected when idle?** Use protocol-level heartbeats/inactivity monitors/connection TTL; OS-level TCP keepalive is not the sole mechanism.
4. **What happens after detection?** Reconnect, recreate consumers/sessions if needed, verify transaction state, and handle the risk of duplicate sends or deliveries.

This lesson focuses on connections. Queue/topic configuration, routing, transactions, redelivery, and DLQs are included only where they intersect the consequences of disconnects.

## 2. URI Syntax: Distinguishing **Broker Bind** from **Client Connect**

A basic URI:

```text
tcp://broker.internal:61616
│     │               │
│     │               └── listening port
│     └────────────────── hostname/IP resolvable and reachable by client
└──────────────────────── transport scheme
```

With Artemis and Classic, URIs can include transport/client parameters in the query portion. However, **the same parameter name does not necessarily exist on both providers**, and option-separator syntax can vary by configuration location:

```text
# Example Java client connect URI:
tcp://broker.internal:61616

# Example Artemis acceptor in broker.xml:
tcp://0.0.0.0:61616?protocols=CORE,AMQP;tcpNoDelay=true

# Example Classic transportConnector in XML:
tcp://0.0.0.0:61616?wireFormat.maxInactivityDuration=30000
```

These examples represent **different contexts**:

- **Bind/listen URI** goes in server configuration. `0.0.0.0` means listening on available IPv4 interfaces. This is not an address remote clients connect to.
- **Connect URI** is used by the client. The host must be an address **routable from where the app runs**, such as internal DNS or a routable IP.
- **Transport scheme** like `tcp://`, `ssl://`, or `amqp://` reflects a specific client library/protocol. Sharing TCP at the network layer does not mean the payload protocol is the same.
- Parameters after `?` take effect only when **the right library on the right side** understands them. Never copy Artemis query parameters blindly to a Classic client or vice versa.

### 2.1. Common URL Mistakes in Containers, VMs, and Kubernetes

| Where Client Runs | Suitable Example URI | Common Mistake |
| --- | --- | --- |
| App runs **on the same host** as the TCP broker | `tcp://127.0.0.1:61616`, if broker binds that interface | Using `localhost` when the broker is actually on another host |
| App container and broker on the same network with DNS `artemis` | `tcp://artemis:61616` | Using `localhost:61616`, which points to **the app container itself** |
| App outside Docker host with a published port | `tcp://broker-host.example:61616` if port is published and firewalled properly | Using a container name resolvable only on the internal Docker network |
| Kubernetes Pod connecting to Service `mq` in the same namespace | `tcp://mq:61616` when the Service exposes that port | Using a fixed Pod IP, or targeting a port the Service does not expose |
| Client behind NAT/load balancer | Listener DNS/port reachable by the client | Putting the bind address `0.0.0.0` into client configuration |

**Example:** Docker maps host port `16161` to container port `61616`. Clients outside the host use `broker-host:16161`, while another container on the same Docker network can use `broker-container:61616`. Do not guess the client port from the container's internal port; inspect the actual network path.

Verify **DNS**, routing, listeners, firewalls, network policies, proxies, and TLS certificates. A successful ping does not guarantee messaging ports are open; a successful TCP connect does not guarantee JMS/protocol handshakes or authentication succeed.

## 3. Ports Are Listener Properties, Not Part of the JMS Standard

The numbers below are **common default ports**, not protocol mandates. Operators can change ports, disable acceptors, or multiplex protocols onto one acceptor.

| Protocol/Endpoint | Common Port | Matching Client | What to Verify |
| --- | ---: | --- | --- |
| OpenWire on ActiveMQ Classic | `61616` | `org.apache.activemq.ActiveMQConnectionFactory` (Classic) | Whether Classic transport connector opens `tcp://...` or TLS |
| Artemis CORE | `61616` | `org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory` | Whether Artemis acceptor enables `CORE` |
| AMQP 1.0 on Artemis | `5672` or `61616` | AMQP 1.0 client, e.g. Apache Qpid JMS | Whether listener enables `AMQP` and required TLS |
| STOMP on Artemis | `61613` or shared port | STOMP client | Whether acceptor enables `STOMP` and how STOMP heartbeats negotiate |
| MQTT on Artemis | `1883` or shared port | MQTT client | Whether acceptor enables `MQTT` and MQTT keepalive settings |
| Web console/HTTP management | Often `8161` | Browser/HTTP management client | **Not** a JMS messaging endpoint |

For instance, Artemis can enable multiple protocols together on `61616`. An OpenWire client and a CORE client can share that port **if the acceptor allows both**; sharing a port does not make a CORE client understand OpenWire. Likewise, a Qpid JMS client speaking AMQP still needs the proper scheme and AMQP handshake.

**Do not confuse Java APIs with wire protocols:**

- JMS/Jakarta Messaging is the application's **API**.
- ActiveMQ Classic JMS clients usually speak **OpenWire**.
- Artemis JMS/Jakarta clients usually speak **Artemis CORE**.
- Qpid JMS exposes the JMS API over **AMQP 1.0**.
- One Artemis broker can accept multiple protocols, yet each client must still speak a supported protocol.

Therefore, `tcp://host:61616` is sufficient connection info only once you know the client type, acceptor protocols, and TLS/authentication policy.

## 4. Configuring Broker Listeners

### 4.1. Artemis: `<acceptor>` in `broker.xml`

Fragment placed inside Artemis's `<core>` section (not a complete `broker.xml`):

```xml
<acceptors>
    <!-- CORE listener for Artemis JMS/Core clients -->
    <acceptor name="core">
        tcp://0.0.0.0:61616?protocols=CORE;tcpNoDelay=true
    </acceptor>

    <!-- AMQP 1.0 for Qpid JMS or AMQP clients -->
    <acceptor name="amqp">
        tcp://0.0.0.0:5672?protocols=AMQP
    </acceptor>
</acceptors>
```

Meaning:

- `name` identifies the acceptor in configuration.
- `tcp://0.0.0.0:61616` is the **server bind** address; `0.0.0.0` can be replaced with specific permitted IP/interfaces.
- `protocols=CORE` restricts which protocols that acceptor handles. To enable multiple protocols on one listener, provide a list such as `protocols=CORE,AMQP`.
- Artemis uses `;` to separate transport parameters in acceptor URIs like this example. Check exact syntax for your **Artemis version** and config location (broker, client, or connector).

In secure environments, avoid binding every listener to all interfaces automatically. If an acceptor listens on `0.0.0.0`, enforce ingress controls, TLS, authentication, and remote queue/address permissions.

To avoid conflicts, two acceptors cannot bind the **same IP:port** under ordinary transports simply by picking different `name` values. To share a port across multiple protocols, list them **on the same acceptor**.

### 4.2. ActiveMQ Classic: `<transportConnector>`

Fragment inside Classic broker configuration:

```xml
<transportConnectors>
    <transportConnector
        name="openwire"
        uri="tcp://0.0.0.0:61616?wireFormat.maxInactivityDuration=30000"/>
</transportConnectors>
```

`wireFormat.maxInactivityDuration=30000` sets OpenWire's inactivity check interval in milliseconds; the effective value can be **negotiated with the peer**. This differs from client-side `connectionTimeout` (TCP connect wait time).

When joining multiple options with `&` inside an XML attribute, escape `&` as `&amp;`:

```xml
<transportConnector
    name="openwire"
    uri="tcp://0.0.0.0:61616?wireFormat.maxInactivityDuration=30000&amp;maximumConnections=1000"/>
```

Verify your exact transport version supports each option. Do not copy option names from Artemis to Classic just because both URIs start with `tcp://`.

### 4.3. TLS Changes the Handshake, Not Just the Port

Two common setups:

```text
# Classic: SSL transport, when broker has a matching SSL connector
ssl://broker.example:61617

# Artemis CORE: TCP transport with TLS, when both acceptor and client configure TLS
tcp://broker.example:61616?sslEnabled=true
```

How TLS is enabled, how keystores/truststores are supplied, and how certificates are validated depend on the provider. **Never commit passwords, private keys, or URIs containing credentials to source control.** A non-TLS port will fail a TLS handshake even if you change `tcp://` to `ssl://`. Conversely, a plain TCP client will fail when pointed at a TLS-only listener.

The TLS certificate's hostname (SAN) must match the DNS name used by clients; when routing through internal DNS or proxies, do not disable hostname verification just to hide a configuration mismatch.

## 5. Four Different Kinds of Timeouts

All can be called a "5-second timeout", yet their meanings differ sharply. This diagram shows when each applies:

```mermaid
flowchart LR
    A["DNS / TCP connect"] --> B["TLS and protocol handshake"]
    B --> C["Active broker connection"]
    C --> D["JMS call / send or commit"]
    C --> E["Consumer receive(timeout)"]
    C --> F["Inactivity / heartbeat monitoring"]
    F -->|"Peer unreachable"| G["Flag failure / close connection"]
    G --> H["Failover / reconnect"]
```

| Timeout Type | Starts Counting When | Purpose | Do Not Confuse With |
| --- | --- | --- | --- |
| **TCP connect timeout** | Opening a new socket to broker | Avoid hanging long when IP/port drops SYNs | Detecting an already-open connection dying later |
| **TLS/handshake timeout** | TLS or protocol/auth negotiation | Avoid waiting forever during connection setup | Completed TCP connect |
| **Call/request timeout** | Client awaits broker reply to a synchronous op | Bound wait for send, create consumer, commit… per provider | `receive(timeout)` or heartbeats |
| **`MessageConsumer.receive(timeout)`** | Consumer begins waiting for a message | Returns `null` if **no message** arrives in time | Concluding the socket or broker is dead |
| **Heartbeat/inactivity interval** | Connection is established; watches traffic and pings | Detects a peer that stopped exchanging data | Business response timeout |
| **Connection TTL / idle timeout** | After last valid traffic/keepalive per protocol | Broker/client deems silent connection dead and frees resources | **Message** TTL (`JMSExpiration`) |
| **Reconnect retry interval / budget** | After a connect/reconnect attempt fails | Coordinates next retry and caps recovery window | Duplicate prevention |

### 5.1. The `receive(5000)` Trap

```java
Message message = consumer.receive(5_000);

if (message == null) {
    // No matching message arrived within 5 seconds.
    // NOT sufficient proof that the broker died or the TCP socket broke.
}
```

An empty queue, non-matching selector, competing consumer taking the message, connection not `start()`ed, or a broker policy blocking delivery can all make `receive(timeout)` return `null`. Treating `receive` timeouts as dead-broker signals causes pointless reconnect loops or connection churn.

### 5.2. Call Timeout Differs from Transaction Outcome

Suppose `session.commit()` times out right as the network drops. The application **cannot know for certain** whether the broker committed. A client timeout only means the client **did not receive confirmation in time**, not proof the transaction rolled back.

If a producer retries after this failure, it needs a business ID, idempotent consumer, or duplicate detection. If a consumer already called an external service and lost connection before ACKing, the message may be redelivered. These are JMS reliability concerns, whose root cause is **timeouts and confirmation boundaries**, not queue/topic routing.

## 6. Artemis CORE: `clientFailureCheckPeriod` and `connectionTTL`

Artemis CORE monitors connection liveness using traffic and protocol pings. Two parameters are frequently confused:

- **`clientFailureCheckPeriod`:** how often the **client** checks whether packets are still arriving from the **server**. If the server sends no valid packets within the threshold, the client detects failure and triggers reconnect/failure handling.
- **`connectionTTL`:** how long the **server** lets a connection stay silent before declaring the client dead and reclaiming resources. CORE clients send pings to keep connections alive when no business traffic flows.
- **`connection-ttl-override`:** an **Artemis broker-side** option forcing connection TTL on the server rather than relying solely on client-proposed values. Apply deliberately because it affects multiple clients.

The example values below are illustrative only, **not defaults or fixed recommendations**:

```text
clientFailureCheckPeriod = 10_000 ms (10 s)
connectionTTL            = 30_000 ms (30 s)
callTimeout              =  8_000 ms ( 8 s)
retryInterval            =  1_000 ms ( 1 s)
reconnectAttempts        =  5 attempts
```

Setting `connectionTTL` longer than the check period leaves room for heartbeats and moderate network jitter. Tune operational values based on GC pauses, network jitter, firewall/NAT idle timeouts, load, and failure-detection SLOs. Never set TTL too low if JVM pauses from GC, CPU starvation, or network congestion can occur.

### 6.1. Artemis Broker-Side Configuration

Excerpt inside `<core>` of `broker.xml`:

```xml
<!-- Set only when the broker should override client-proposed TTLs. -->
<connection-ttl-override>60000</connection-ttl-override>
```

`60000` means **60 seconds**. This setting does not govern client retry intervals, nor guarantee clients detect a dead server in exactly 60 seconds. Which side detects first and when depends on packet flow, protocol, peer settings, and broker sweep intervals.

For **AMQP 1.0**, liveness uses AMQP idle-timeout; **STOMP** negotiates `heart-beat` headers; **MQTT** uses Keep Alive in the CONNECT packet. Do not treat Artemis CORE's `clientFailureCheckPeriod` as a universal parameter that behaves identically for AMQP/STOMP/MQTT clients.

### 6.2. Java Jakarta JMS Configuration with the Artemis Client

Illustrative Maven dependency (pick actual version from your project BOM):

```xml
<dependency>
    <groupId>org.apache.artemis</groupId>
    <artifactId>artemis-jakarta-client</artifactId>
    <version>2.50.0</version>
</dependency>
```

Example creating a connection via the Artemis provider with timeouts and liveness checks configured:

```java
import jakarta.jms.Connection;
import jakarta.jms.JMSException;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.Session;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class ArtemisConnectionProbe {
    public static void main(String[] args) throws JMSException {
        String url = requiredEnv("BROKER_URL");
        String user = requiredEnv("BROKER_USER");
        String password = requiredEnv("BROKER_PASSWORD");

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        // Illustrative lab values; test against a real broker.
        factory.setClientFailureCheckPeriod(10_000L);
        factory.setConnectionTTL(30_000L);
        factory.setCallTimeout(8_000L);
        factory.setRetryInterval(1_000L);
        factory.setReconnectAttempts(5);

        Connection connection = factory.createConnection(user, password);
        try {
            connection.setExceptionListener(error ->
                    System.err.println("JMS connection error: "
                            + error.getMessage()));
            connection.start();

            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                // Queue ops.probe must exist or allow auto-create.
                Queue queue = session.createQueue("ops.probe");
                MessageProducer producer = session.createProducer(queue);
                try {
                    producer.send(
                            session.createTextMessage("connection-check"));
                    session.commit();
                    System.out.println("Probe committed");
                } finally {
                    producer.close();
                }
            } catch (JMSException failure) {
                try {
                    session.rollback();
                } catch (JMSException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalStateException("Missing " + key);
        }
        return value;
    }
}
```

Set `BROKER_URL`, e.g., `tcp://broker.internal:61616`, along with the credential variables. This code uses the **Artemis Jakarta client** and `jakarta.jms` interfaces, not Classic's `org.apache.activemq.ActiveMQConnectionFactory`.

**Explaining the timings in code:**

- `setClientFailureCheckPeriod(10_000L)` and `setConnectionTTL(30_000L)` relate to **CORE connection** liveness checking.
- `setCallTimeout(8_000L)` governs waiting for synchronous Artemis client operations. It is not a message receive timeout.
- `setRetryInterval(1_000L)` and `setReconnectAttempts(5)` control retry behavior once the client enters reconnection. They do not necessarily govern every initial connection failure; check version-specific initial-connect settings if needed.
- `ExceptionListener` observes asynchronous failures, but does not replace provider logging, health probes, or failover telemetry. Do not assume it is invoked exactly once for **every** network event.
- `session.commit()` can fail with an uncertain outcome if the connection drops right at commit time. Real systems need business IDs and deduplication.

In some applications, you need not call setters in Java if a framework/BOM manages `ConnectionFactory`. What matters is verifying the final configuration of the actual **physical connection** created.

## 7. ActiveMQ Classic OpenWire: InactivityMonitor and Failover Transport

Classic uses the **OpenWire InactivityMonitor** to detect when a connection carries no valid data for too long. When a peer goes quiet, the transport can emit `KeepAliveInfo` and/or mark the connection dead per negotiated settings.

Sample broker configuration:

```xml
<transportConnectors>
    <transportConnector name="openwire"
        uri="tcp://0.0.0.0:61616?wireFormat.maxInactivityDuration=30000"/>
</transportConnectors>
```

Here `30000` is **30 seconds**, though you should not assume crashes are always detected at exactly 30 seconds. Handshakes, initial delays, scheduling, OS latency, and client-side settings all contribute.

### 7.1. The `failover:(...)` URI Is a Reconnect Mechanism, Not a Heartbeat

Classic client example:

```text
failover:(tcp://broker-a:61616,tcp://broker-b:61616)?randomize=false&initialReconnectDelay=1000&maxReconnectAttempts=10&timeout=10000
```

Illustrative options:

| Component | Meaning |
| --- | --- |
| `tcp://broker-a:61616`, `tcp://broker-b:61616` | Broker endpoints the client may attempt |
| `randomize=false` | Try URIs in listed order rather than randomly |
| `initialReconnectDelay=1000` | Initial wait before retry attempts per configuration |
| `maxReconnectAttempts=10` | Maximum reconnect attempts; negative values typically allow unlimited retries—verify per version |
| `timeout=10000` | Wait limit for **send operations** while failover is recovering; does not disable reconnect after 10 seconds |

**Distinction:** `InactivityMonitor` **detects** a failed connection; Failover Transport **tries reconnecting** or switching endpoints. Failover configuration does not automatically replicate data onto broker B. If A and B are two standalone brokers without compatible HA/shared-store/replication topology, switching endpoints can land the client on a broker **lacking the expected queue state**.

### 7.2. Java Client Example Using Classic Failover Transport

Maven dependency:

```xml
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>activemq-client</artifactId>
    <version>5.19.12</version>
</dependency>
```

Illustrative code:

```java
import javax.jms.Connection;
import javax.jms.ConnectionFactory;
import javax.jms.JMSException;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class ClassicFailoverProbe {
    public static void main(String[] args) throws JMSException {
        String brokerUrl =
                "failover:(tcp://broker-a:61616,tcp://broker-b:61616)"
                + "?randomize=false"
                + "&initialReconnectDelay=1000"
                + "&maxReconnectAttempts=10"
                + "&timeout=10000";

        ConnectionFactory factory = new ActiveMQConnectionFactory(brokerUrl);
        Connection connection = factory.createConnection();
        try {
            connection.setExceptionListener(error ->
                    System.err.println("Classic JMS error: "
                            + error.getMessage()));
            connection.start();
            // Create sessions/consumers or producers once connected.
        } finally {
            connection.close();
        }
    }
}
```

In production, move URLs and credentials into configuration/secrets rather than hardcoding, and monitor failover transport logs to see which endpoint the client connects to. Choose retry counts and wait limits aligned with SLOs: infinite retries can stall threads indefinitely, while too few retries drop connections before a broker finishes recovering.

**Do not mechanically apply Classic's `failover:(...)` URI to an Artemis CORE client.** Artemis uses its own reconnect/HA mechanisms and client URI syntax. Always use the syntax supported by your actual provider.

## 8. Heartbeats, TCP Keepalive, and "Half-Open" Connections

When a broker shuts down cleanly, sockets normally close orderly and peers detect EOF or an error quickly. When a router/firewall silently drops every packet, connections can enter a **half-open** state: one side still sees an active socket while the peer is unreachable.

### 8.1. Three Levels of Liveness Checks

| Layer | Examples | Strengths | Limits |
| --- | --- | --- | --- |
| **OS TCP** | `SO_KEEPALIVE` / OS TCP keepalive | Detects some dead sockets at the OS socket layer | Defaults are often very long; depends on OS, NAT, and proxies |
| **Messaging protocol** | Artemis CORE ping/connection TTL, OpenWire InactivityMonitor, AMQP idle-timeout, STOMP heart-beat, MQTT Keep Alive | Tailored to client-broker liveness; tunable near SLOs | Cannot eliminate all false positives under heavy network/GC stalls |
| **Application business layer** | Request–reply timeouts, health checks, acked probes, latency SLOs | Tests end-to-end business flow | Business timeouts do not immediately pinpoint network root causes |

**Do not rely solely on OS TCP keepalive** to guarantee sub-minute failure detection. OS defaults rarely suit fast recovery, and load balancers/NATs may reap idle connections under their own policies.

### 8.2. Disconnect Timeline

```mermaid
sequenceDiagram
    participant C as JMS Client
    participant N as Router / network
    participant B as Artemis Broker
    C->>B: TCP + CORE handshake
    C->>B: Message / CORE ping
    Note over N: Network blackhole: drops packets both ways
    C-xN: Ping or request never reaches broker
    B-xN: Receives no new heartbeats
    Note over B: Once connection TTL actually expires
    B-->>B: Mark dead, close connection, release resources
    Note over C: After client failure check / call timeout
    C-->>C: Mark failure, start reconnect policy
    C->>B: Open new connection once network recovers
```

This is a **conceptual progression**. Broker and client can detect failure at different times; nothing forces both sides to transition simultaneously. During a network partition, the client may think the broker died while the broker is still processing an earlier request. That is precisely why send retries and idempotency are essential.

### 8.3. Matching Timeouts to Infrastructure

Suppose a load balancer policy closes completely idle connections after 5 minutes. If protocol heartbeats are sent more frequently and treated as activity by the LB, the connection stays alive; otherwise, it will be cut whenever the app sends no business messages.

A design approach:

1. Identify every hop with an **idle timeout**: NATs, firewalls, proxies, load balancers, service meshes, and brokers.
2. Pick a heartbeat frequency so packets genuinely traverse intermediate hops before idle timeouts expire; verify behavior with TLS and proxies.
3. Set connection TTL high enough to survive GC pauses, jitter, and brief packet loss; too low triggers false disconnects, too high delays resource cleanup.
4. Set connect/call timeouts according to latency and business needs. Separate limits for **connect**, **command calls**, **dead detection**, and **reconnect**.
5. Use metrics and fault-injection tests to measure real detection times rather than inferring them directly from a single config value.

## 9. After a Connection Dies: JMS State Becomes Uncertain

When a client receives a `JMSException` or the broker disconnects, separate two cases:

- **Failure before broker receives the request:** the broker may never have seen the message or created the consumer.
- **Failure after broker processes it, before client receives confirmation:** the client **cannot know for sure** how the synchronous operation ended.

Example:

```text
Producer             Broker
   |--- send M -------->|
   |                    | accepted M
   |<--- confirm --X    | ACK/response lost on the network
   |
   |  Timeout: client does not know if broker received M.
   |  Retrying M can create duplicates without deduplication.
```

Implementation notes:

- For producers, attach a **unique business ID**, and use an outbox/deduplication or broker duplicate-detection mechanism where suitable.
- For consumers using `SESSION_TRANSACTED`, dying before `commit()` leaves unacked messages eligible for redelivery; handlers must be **idempotent**.
- For in-flight messages during reconnect, **do not assume** old sessions, transactions, and consumers preserve seamless semantics. Providers/frameworks may recover parts; verify exact behavior on your version and HA mode.
- If a connection died and you use temporary queues/topics, do not keep reusing an old reply-to address as if it were permanent; temporary destination lifetimes are tied to their owning connection.
- When using connection pooling, check how the **physical connection** is actually managed by the pool; closing a logical wrapper may not immediately close the socket or release broker resources.

### 9.1. Reconnect Does Not Replace Broker HA

Suppose a client configures two URIs, `broker-a` and `broker-b`. The client **can** connect to B after A dies, yet continuing to read existing backlogs and process prior messages accurately requires proper broker storage/replication/failover topology. Two independent brokers sharing no state do not become an HA system merely because the client holds two URLs.

### 9.2. Parameters to Tune Together

| Parameter / Limit | If Too Low | If Too High |
| --- | --- | --- |
| TCP connect timeout | Slow networks fail prematurely | Delays startup or each reconnect attempt |
| Call timeout | Valid commands time out under load | Threads block long when peer stops responding |
| Heartbeat interval / failure check | Extra ping traffic, false positives on GC/network spikes | Slow detection of half-open sockets |
| Connection TTL / idle-timeout | Broker drops live connections during brief silence | Dead consumers hold resources/locks for too long |
| Reconnect attempts / backoff | Gives up before broker finishes recovering | Long retry storms masking systemic errors |
| Business request timeout | User requests fail while broker is still working | Holds app resources long, hard to enforce SLAs |

A set like `connectionTTL=30s`, `clientFailureCheckPeriod=10s`, `callTimeout=8s` is a **starting baseline for testing**, not a universal formula. Workloads with long GC pauses or noisy WAN links may require larger values and proper backoff.

## 10. Verifying URIs, Ports, and Liveness Layer by Layer

### 10.1. First Check Reachability

On a Linux broker host:

```bash
# Inspects listeners only; example command requiring appropriate permissions.
ss -lnt | grep ':61616'
```

On a Linux client host:

```bash
# TCP reachability: does not verify JMS handshake.
nc -vz broker.internal 61616
```

On Windows PowerShell:

```powershell
Test-NetConnection broker.internal -Port 61616
```

These commands cannot verify protocol, TLS, authentication, or consumer creation. To test end-to-end, run the **actual client** performing a short operation such as opening a connection and sending/receiving on a properly permitted test queue.

### 10.2. Classifying Errors by Failure Point

| Symptom | Suspected Location | Verification Step |
| --- | --- | --- |
| `UnknownHostException` | DNS | Service name, domain name, network namespace |
| `Connection refused` | TCP/port | Is broker listening on expected IP:port; is port mapping right |
| Connect timeout | Routing/firewall/packet drops | Test TCP from **exact client location**, inspect LB/network policies |
| TLS handshake failure | TLS/certificate setup | Scheme, truststore, server cert SAN, TLS versions |
| Protocol handshake failure | Wrong protocol on shared port | Artemis `protocols`, JMS client class, and URI scheme |
| Authentication/authorization failure | User/password/permissions | Broker security settings, send/consume ACLs |
| Java `receive(timeout)` returns `null` | Empty queue, selector mismatch, consumer idle | Check queue/consumer/selector before suspecting dead connection |
| Client logs constant reconnects | Heartbeat, jitter, timeout, routing, or broker overload | Compare timestamps across client, broker, LB, and GC logs |
| Broker holds "ghost" connections/consumers | TTL too high or dead socket undetected | Check connection TTL and socket/heartbeat state |
| Switching to backup URI loses backlog | Two brokers share no state | Check HA/shared-store/replication topology |

### 10.3. Lab to Verify Dead Connection Detection

**Assumptions:** An Artemis or Classic broker serving queue `lab.connection`, plus separate Java producer and consumer processes. Use a test environment and synchronize clocks/timezones across client and broker.

1. **Baseline:** Open client, send one message, receive and commit cleanly. Record timestamps of connect, `receive`, commit, and close.
2. **Graceful broker stop:** Shut down the broker via its management mechanism. Measure how quickly the client detects socket close vs. waiting for a timeout.
3. **Simulate a blackhole:** Drop packets in one or both directions in the test environment (without orderly socket close). Measure time from the last valid packet until both client and broker **independently detect** the failure. Do not expect identical timestamps.
4. **Vary heartbeat/TTL:** Adjust one parameter within reasonable bounds, repeat the test, and note any false disconnects under load. Changing `receive(5000)` is **not** changing liveness detection.
5. **Test failover:** Restore the broker or switch endpoints per your HA topology; measure reconnect time and verify session, consumer, and outstanding transactions.
6. **Verify data integrity:** Use message IDs/business IDs to catch duplicates and reprocessing. Check backlog, redelivery, and DLQ rather than only checking when the client logs "reconnected".
7. **Test wrong-protocol port:** Point a CORE client at an AMQP-only listener (or vice versa). TCP may connect, yet the messaging handshake fails; verify via broker logs.

Example lab results table:

| Scenario | Disconnect Time | Client Detects | Broker Detects | Reconnect | Message Impact |
| --- | --- | --- | --- | --- | --- |
| Clean broker stop | `T0` | `T1` | N/A | `T2` | Check ack/transaction |
| Network blackhole | `T0` | `T1` | `T3` | `T2` | Measure redelivery/duplicates |
| Wrong protocol URI | At connect | `T1` | Handshake log | Fails | Never reaches send |
| `receive` timeout | Not disconnected | Not dead | Unchanged | Not triggered | Queue may simply be empty |

**Experimental requirement:** record real timestamps and logs; never fill in timings assuming they equal configured timeouts. Schedulers, packet loss, GC, and middleboxes cause real results to differ from theoretical numbers.

## 11. Common Real-World Connection Scenarios

### A Service Sending/Receiving Inside Docker Compose

```text
app container                broker container
BROKER_URL=tcp://artemis:61616
       │                           │
       └──── Docker network ──────►│ acceptor :61616
```

If the broker service only exposes ports internally, clients outside on the host cannot connect using `artemis`. Publish the port or use a reachable infrastructure endpoint. Never configure `localhost` inside an application container expecting it to reach the broker container.

### A Kubernetes Cluster with Multiple Broker Nodes

`BROKER_URL=tcp://mq:61616` can point to a Service. Yet **TCP load balancing is not Artemis HA**: the connection lands on one backend, and where queue/session state lives depends on cluster/replication setup. When a Pod is replaced, old connections must reconnect; there is no guarantee an active TCP session transfers transparently to another Pod.

Depending on topology, use endpoint lists, connector discovery, broker-specific HA, or an appropriate Service. Watch redirects/advertised addresses if the provider sends node lists to clients: **broker-advertised addresses** must be resolvable and reachable by clients, especially behind NAT or private Pod DNS.

### An Application with a Connection Pool

If a pool holds connections long-lived, align broker idle timeouts, TTL, and physical connection checks across deployments. Setting a very long pool max-idle while NAT drops idle sessions sooner can hand applications stale connections; use provider liveness checks or reconnect mechanisms rather than raising `receive(timeout)`.

### High-Latency WAN Networks

Raise timeouts to fit RTT, TLS handshakes, and jitter. Still, raising timeouts is not enough on its own: apply backpressure, retry backoff, bounded concurrency, application circuit breakers if needed, and duplicate handling. Test under packet loss and broker GC pauses before finalizing settings.

## 12. Comprehension Check Questions

1. **Is URI `tcp://0.0.0.0:61616` suitable as a client address?** — Usually no; `0.0.0.0` is for binding listeners, while clients need a routable IP/DNS.
2. **If you see port 61616, do you know for sure it is CORE or OpenWire?** — No; inspect the broker, acceptor/connector, and client protocol.
3. **Does `MessageConsumer.receive(5000)` returning `null` mean the broker is dead?** — No; there may simply have been no eligible message within 5 seconds.
4. **Is Artemis `connectionTTL` the same as message TTL?** — No; it governs connection lifetime, whereas message TTL governs message expiration.
5. **Do `clientFailureCheckPeriod` and `connectionTTL` serve the same role?** — No; one checks server health from the client side, while the other helps the server detect dead clients.
6. **Does Classic `failover:(...)` automatically build an HA cluster?** — No; you still need proper broker topology and data replication/shared storage.
7. **Is a successful TCP connect sufficient proof that the JMS handshake succeeded?** — Not yet; TLS, wire protocol, authentication, and permissions still follow.
8. **If the network drops during `commit()`, are you certain the broker did not accept the message?** — No; the outcome can be uncertain to the client.
9. **Why shouldn't OS TCP keepalive be the only liveness mechanism?** — Default detection times are typically long and do not guarantee business SLOs.
10. **What must you verify after reconnecting?** — New connection/session/consumers, uncertain transactions, consumer redelivery, producer duplicates, and temporary destinations bound to the old connection.

## 13. Pre-Production Configuration Checklist

- [ ] Identify the exact **client library + wire protocol** (Artemis CORE, Classic OpenWire, AMQP, STOMP, or MQTT).
- [ ] Verify client URI, DNS, IP, bind interfaces, Service/load balancer, and port mappings.
- [ ] Do not treat HTTP management ports as JMS endpoints.
- [ ] Open only required listeners; configure TLS, truststores, authentication, and proper ACLs.
- [ ] Distinguish TCP connect timeout, handshake/call timeout, consumer receive timeout, and connection liveness.
- [ ] For Artemis CORE, verify `clientFailureCheckPeriod`, `connectionTTL`, and broker `connection-ttl-override` if used.
- [ ] For Classic OpenWire, verify InactivityMonitor and Failover Transport separately.
- [ ] Align timeouts with NAT/LB idle timeouts, GC pauses, and real packet loss.
- [ ] Define retry/backoff, reconnect limits, readiness checks, and when the app surfaces errors to callers.
- [ ] Test dead connections via both graceful stops **and** network blackholes.
- [ ] Verify message correctness after disconnects: acks, transactions, redelivery, DLQs, and idempotency.
- [ ] Monitor connection counts, reconnect counts, detection times, queue backlogs, and broker/client logs.

## References

1. [Apache ActiveMQ Artemis — Configuring the Transport](https://artemis.apache.org/components/artemis/documentation/latest/configuring-transports.html): acceptors/connectors, transport URIs, and TCP parameters.
2. [Apache ActiveMQ Artemis — Detecting Dead Connections](https://artemis.apache.org/components/artemis/documentation/latest/connection-ttl.html): Core `connectionTTL`, failure checks, and broker overrides.
3. [Apache ActiveMQ Artemis — High Availability and Failover](https://artemis.apache.org/components/artemis/documentation/latest/ha.html): reconnection, HA, and recovery conditions.
4. [Apache ActiveMQ Classic — TCP Transport Reference](https://activemq.apache.org/components/classic/documentation/tcp-transport-reference): TCP URIs, timeouts, and transport options.
5. [Apache ActiveMQ Classic — Failover Transport Reference](https://activemq.apache.org/components/classic/documentation/failover-transport-reference): multiple URIs, retries, and send timeouts.
6. [Jakarta Messaging 3.1 Specification](https://jakarta.ee/specifications/messaging/3.1/jakarta-messaging-spec-3.1.html): `Connection`, `ExceptionListener`, `receive(timeout)`, and transaction APIs.
