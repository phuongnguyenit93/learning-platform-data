# TCP, TLS, WebSocket, and VM Transports: Scope of Use

> **Chapter:** Connection Protocols  
> **Practical Context:** Apache ActiveMQ Classic and Apache ActiveMQ Artemis, with Java/JMS producers–consumers, connections from backend services, browser clients, and embedded brokers in tests.

The same queue can be accessed over plain TCP, TLS-secured TCP, or a WebSocket gateway. In embedded tests, an application can even exchange messages with a broker inside the **same JVM** via VM/In-VM transport. These choices **do not change queue, topic, ack, or transaction semantics**; they determine the **network path, security level, reachability, and disconnect behavior**.

Misconfigurations commonly arise from confusing **transport** with **protocol**: a TCP port opens yet the client fails its JMS handshake; a browser opens a WebSocket yet the broker rejects the subprotocol; or a client points at a VM transport while the broker runs in another process. This lesson provides a layered model, selection table, configuration samples, and dedicated verification steps for each transport type.

## 1. Place the Layers Properly Before Comparing

A Java producer using JMS typically traverses these layers:

~~~mermaid
flowchart LR
    A["Java Application / JMS API"] --> C["JMS client library"]
    C --> P["Wire protocol<br/>OpenWire / Artemis Core / AMQP..."]
    P --> T["Transport<br/>TCP / TLS-over-TCP / WebSocket / In-VM"]
    T --> B["Broker acceptor / transport connector"]
    B --> Q["Queue / topic / address / subscription"]
~~~

**JMS** is the API Java code uses; **OpenWire**, **Artemis Core**, **AMQP**, **STOMP**, and **MQTT** are protocols with their own framing and semantics; **TCP**, **TLS**, **WebSocket**, and **VM/In-VM** are transport options carrying the protocol from client to broker.

Layer breakdown to prevent confusion:

| Layer | Examples | Answers the Question |
|---|---|---|
| API | JMS / Jakarta Messaging, `JMSContext` | Which interfaces does the app use to send/receive messages? |
| Wire protocol | OpenWire, Artemis Core, AMQP 1.0, STOMP, MQTT | Which frames, commands, and semantics do both peers understand? |
| Transport | TCP, TLS over TCP, WebSocket over TCP/TLS, In-VM | Over which channel do frames travel? |
| Broker endpoint | Classic transport connector; Artemis acceptor | Where does the broker listen, and which protocols does it allow? |
| Messaging semantics | Queues/topics, acks, transactions, redelivery | How are messages stored, routed, and confirmed? |

**Important consequence:** two programs both using URIs starting with **tcp://** are not automatically compatible. A Classic client defaults to **OpenWire**, whereas an Artemis client usually speaks **Artemis Core**; the broker must enable the matching protocol on its endpoint. TCP only moves a byte stream; it never translates protocols.

### 1.1. Four Options Seen from the Wire

~~~text
1. TCP (unencrypted at transport layer):
   Java/JMS → wire protocol → TCP socket → broker

2. TLS over TCP:
   Java/JMS → wire protocol → TLS → TCP socket → broker

3. WebSocket:
   Browser/client → HTTP Upgrade → WebSocket frames
                  → messaging subprotocol → broker/gateway
   ws://  = WebSocket over TCP
   wss:// = WebSocket protected by TLS

4. VM / In-VM:
   Java application ── JVM in-process transport ── embedded broker
   Does not cross a TCP socket between two processes
~~~

TLS can terminate directly on the broker or at a reverse proxy/gateway. When a proxy terminates TLS, evaluate separately whether the **proxy-to-broker hop** is encrypted and authenticated.

## 2. Quick Selection Table by Use Case

| Scenario | Transport to Consider | Why | What Must Be Verified |
|---|---|---|---|
| Java backend and broker on an isolated local test network | **TCP** | Simple config, easy packet/handshake inspection | Network trust boundary, wire protocol, JMS permissions |
| Java service communicating over a production internal network | **TLS-over-TCP** | Protects traffic and verifies broker identity | CA, hostname/SAN, credentials, firewall, reconnect |
| Connections across network zones or partially untrusted infrastructure | **TLS, optionally mTLS** | Encryption plus mutual authentication if needed | Certificate management, rotation, peer verification |
| Browser app needing a live event stream | **WebSocket/WSS** or application gateway | Browsers support WebSocket and cannot open arbitrary raw TCP | Subprotocol, auth, Origin, proxy Upgrade, heartbeats |
| Test suite running in the same JVM as an embedded broker | **VM/In-VM** | No ports needed, fast and convenient for integration tests | Same process, lifecycle, isolation, cleanup |
| Two Java programs running in separate JVMs/hosts | **TCP/TLS** | In-VM cannot cross process boundaries | Address, protocol, timeouts, TLS |
| Mobile/browser clients that must not hold broker credentials | **HTTPS API/gateway backed by TLS to broker** | Protects authorization and business contracts | Never ship broker admin credentials to clients |
| Requirement to survive broker failover | **TCP/TLS + client reconnect/failover config** | Transport alone does not handle failover | Proper URI/driver, duplicates/uncertain commits |

**Sensible default for production backends:** communicate over **TLS** with appropriate client reconnect support. **VM/In-VM** is best reserved for embedded tests or applications intentionally embedding a broker in-process. **WSS** suits browser connections when streaming is needed; do not add WebSocket if standard HTTP APIs meet the need.

## 3. TCP: Baseline Transport for Java Apps and Brokers

TCP provides a bidirectional ordered byte stream with network-layer packet retransmission. TCP **knows nothing about JMS messages**, does not guarantee an application committed a transaction, provides no data confidentiality, and cannot guarantee the broker stays alive after accepting a socket.

### 3.1. How Classic and Artemis Open Ports Differently

In **ActiveMQ Classic**, the broker typically declares a **transport connector**. Example configuration:

~~~xml
<!-- Fragment inside <broker> of activemq.xml -->
<transportConnectors>
    <transportConnector
        name="openwire-tcp"
        uri="tcp://127.0.0.1:61616"/>
</transportConnectors>
~~~

A Classic Java client typically uses:

~~~java
// ActiveMQ Classic client API using the matching library.
org.apache.activemq.ActiveMQConnectionFactory classicFactory =
    new org.apache.activemq.ActiveMQConnectionFactory(
        "tcp://127.0.0.1:61616");
~~~

**ActiveMQ Artemis** uses an **acceptor**. Example:

~~~xml
<!-- Fragment inside <acceptors> of broker.xml -->
<acceptors>
    <acceptor name="core-tcp">
        tcp://127.0.0.1:61616?protocols=CORE
    </acceptor>
</acceptors>
~~~

Matching Artemis client:

~~~java
// Artemis JMS client using the Core protocol.
org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory artemisFactory =
    new org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory(
        "tcp://127.0.0.1:61616");
~~~

**These two client snippets cannot be swapped arbitrarily.** Identical port numbers tell you neither which broker is running nor which protocols it accepts. Artemis can additionally enable OpenWire on an acceptor, but version/config compatibility must be verified; never infer compatibility solely from the **`tcp://`** URI.

Ports **61616**, **61617**, and **61614** appear often in docs/labs, yet all are **examples**, not mandatory configs. Always verify actual listener state.

### 3.2. When Is Unencrypted TCP Acceptable?

Acceptable for:

- Local tests and genuinely isolated environments holding no sensitive data.
- Initial broker–client tests on the same host to isolate TLS issues.
- Test networks with strict firewalls and explicit access controls.

Do not assume an "internal network" is automatically safe enough for production. Whenever multiple hosts, containers, pods, admin groups, or shared infrastructure exist, evaluate eavesdropping, broker spoofing, and credential exposure risks, and prefer TLS.

### 3.3. Distinguishing TCP Errors from Protocol Errors

| Symptom | Error Layer |
|---|---|
| **Connection refused** | No listening process, bound to wrong interface/port, or connection rejected |
| **Connection timeout** | Network path/firewall/routing or listener failing to respond in time |
| TCP connects and immediately closes | Possible **protocol mismatch**, TLS mismatch, policy rejection, or timeout |
| Connect and login succeed, send is denied | **Authorization/routing**, not TCP |
| Send succeeds, consumer receives nothing | Queue/topic/subscription/routing, ack, or consumer-side issue; not necessarily TCP |

Opening a socket only proves **the port accepts TCP**, not that messaging protocols match or queues hold messages.

## 4. TLS: Securing TCP Without Altering JMS Semantics

When properly configured, TLS provides three core capabilities:

1. **Encryption** of data over the connection.
2. **Server verification** via certificates and hostnames; clients should not trust a broker merely because TCP succeeded.
3. **Client certificate authentication (mTLS)** when enabled and fully configured. mTLS is distinct from username/password auth or destination authorization.

### 4.1. Mechanics Within a Connection

~~~mermaid
sequenceDiagram
    participant C as Java/JMS client
    participant B as Broker TLS listener
    C->>B: TCP connect
    C->>B: TLS ClientHello
    B-->>C: Server certificate + TLS handshake
    C->>C: Verify CA chain / hostname / validity
    opt mTLS
        B->>C: Request client certificate
        C-->>B: Client certificate / proof of possession
    end
    C->>B: Messaging protocol handshake (over TLS)
    B-->>C: Protocol / auth response
    C->>B: JMS send, receive, ack, transaction
~~~

A passing TLS handshake **does not** mean the application is logged in or allowed to consume. The messaging client must still complete its wire-protocol/authentication handshake; the broker then enforces destination ACLs.

### 4.2. KeyStore, TrustStore, and Identity

| Component | Contents | Typically Used By |
|---|---|---|
| **Server keystore** | Broker private key + certificate | Broker (or TLS-terminating proxy) |
| **Client truststore** | Trusted CAs/certificates to verify the broker | JMS client |
| **Client keystore** | Application private key + certificate for mTLS | Client when broker requires it |
| **Server truststore** | CAs used to verify client certificates | Broker when mTLS is enabled |

The DNS name in the client's connection URL must match the certificate's **Subject Alternative Name (SAN)**; never resolve hostname errors by disabling verification. When connecting through a load balancer, the certificate must match the **actual hostname the client connects to** at the TLS termination point.

**Rotation:** avoid relying on a certificate file being swapped behind a running process that does not reload it. Know whether your broker/proxy/client versions support dynamic certificate reload or require restarts/reconnects, and practice rotating CAs/certificates well before expiration.

### 4.3. Artemis TLS Acceptor: Deployable Example Once Secrets Are Wired

Artemis uses a TCP acceptor with **sslEnabled=true**, e.g.:

~~~xml
<!-- broker.xml fragment: replace sample values with real secrets and files. -->
<acceptors>
    <acceptor name="core-tls">
        tcp://0.0.0.0:61617?protocols=CORE;sslEnabled=true;keyStorePath=/opt/mq/certs/broker.p12;keyStoreType=PKCS12;keyStorePassword=REPLACE_VIA_SECRET
    </acceptor>
</acceptors>
~~~

In real environments:

- Restrict read permissions on **broker.p12** and inject the password via a version-compatible secret/config mechanism; **never commit real passwords** to a repository.
- Configure **needClientAuth=true** and a server truststore when requiring mTLS. For one-way TLS, the broker does not request a client certificate.
- Allow firewall access to the endpoint only from application zones; **0.0.0.0** listens on all system interfaces, so use it intentionally.
- Do not assume **sslEnabled** is broker-wide: it belongs to individual **acceptors/connectors**; plain TCP and dedicated TLS ports or integrated endpoints can coexist per architecture.

The Artemis client must enable TLS and trust the right CA. **Illustrative URI** with Netty connector parameters:

~~~text
tcp://mq.internal.example:61617?sslEnabled=true;trustStorePath=/app/certs/mq-trust.p12;trustStoreType=PKCS12;trustStorePassword=REPLACE_VIA_SECRET;verifyHost=true
~~~

Key/truststore configuration and available property names depend on the Artemis client version; verify via connection tests with your project's library. **Never put truststore passwords in URL strings that get logged/traced in production**; use secure application/client configuration channels instead.

### 4.4. Classic TLS: Different Transport URI from Artemis

ActiveMQ Classic provides an **SSL transport**, e.g. a transport connector:

~~~xml
<!-- Classic activemq.xml: requires valid sslContext/keystore configured separately. -->
<transportConnectors>
    <transportConnector
        name="openwire-tls"
        uri="ssl://0.0.0.0:61617?needClientAuth=false"/>
</transportConnectors>
~~~

On the Classic client side, a common class is **`ActiveMQSslConnectionFactory`**, using **`ssl://`** URIs and client truststore/keystore configuration:

~~~java
import org.apache.activemq.ActiveMQSslConnectionFactory;

ActiveMQSslConnectionFactory factory =
    new ActiveMQSslConnectionFactory("ssl://mq.internal.example:61617");

factory.setTrustStore("/app/certs/classic-trust.jks");
factory.setTrustStorePassword(System.getenv("MQ_TRUSTSTORE_PASSWORD"));

// When broker enables mTLS: also configure client keyStore/secret.
~~~

This is a **setup fragment**; the Classic broker must have a valid **`sslContext` and server key/certificate**. Changing a client URI to **`ssl://`** will not turn a plain TCP port into TLS.

**Difference to remember:** Artemis typically expresses TLS via **`tcp://...?sslEnabled=true`**; Classic typically expresses it via **`ssl://`**. Never copy one product's URI verbatim to the other product's client.

### 4.5. Testing TLS Independently Before Running JMS

Once you have a TLS endpoint and test CA:

~~~bash
openssl s_client \
  -connect mq.internal.example:61617 \
  -servername mq.internal.example \
  -verify_hostname mq.internal.example \
  -verify_return_error \
  -CAfile trusted-ca.pem
~~~

This checks the **TLS handshake, certificate chain, and hostname**; a healthy run confirms verification succeeded. If mTLS is required, pass the client certificate and private key options while protecting the key. This command **does not send JMS messages**; follow up with a JMS client using the right protocol and credentials.

Important negative tests:

- Connect using a **hostname not in SAN** → must be rejected when hostname verification is active.
- Use an **untrusted CA** → must fail.
- Point a **TLS client** at a **plaintext TCP port** or vice versa → handshake must fail rather than falling back silently to plaintext.
- Connect without a client certificate when the broker sets **needClientAuth** → handshake must fail per configuration.

If negative tests still connect, check whether the application accidentally **disabled hostname/certificate verification** or is hitting a TLS-terminating proxy with looser rules.

## 5. WebSocket: Entering the Broker via HTTP Upgrade

Browsers do not let JavaScript open arbitrary raw TCP sockets to broker ports. **WebSocket** establishes a bidirectional channel beginning with an **HTTP Upgrade request**. Once the handshake succeeds, client and server exchange **WebSocket frames**; inside those frames you still need a supported **messaging subprotocol** such as STOMP, AMQP, or MQTT.

### 5.1. How Does WebSocket Differ from Plain TCP JMS?

~~~mermaid
sequenceDiagram
    participant W as Browser / WS client
    participant R as Reverse proxy (optional)
    participant B as Broker WS endpoint
    W->>R: GET /messaging + Upgrade: websocket
    R->>B: Forward Upgrade + protocol headers
    B-->>R: HTTP 101 Switching Protocols
    R-->>W: HTTP 101
    W->>B: STOMP CONNECT frame over WebSocket
    B-->>W: STOMP CONNECTED
    W->>B: STOMP SUBSCRIBE / SEND
    B-->>W: MESSAGE frames
    W->>B: STOMP ACK (if client ack mode)
~~~

**HTTP 101** only confirms switching to WebSocket; it does not guarantee STOMP `CONNECT` succeeded or that the user has subscribe permissions. A browser can report the socket **`OPEN`** even while the broker rejects the subprotocol/login, or accepts `CONNECT` while destination names/routing fail.

In **`ws://`**, traffic has no TLS protection. **`wss://`** is WebSocket over TLS, including certificate verification like HTTPS. On HTTPS pages, browsers typically block **`ws://`** as mixed content; use **`wss://`** in real web deployments.

### 5.2. Classic: WebSocket Transport Connector

Classic supports WebSocket in compatible configs/versions alongside integrated messaging subprotocols, commonly STOMP over WebSocket. Example transport connector:

~~~xml
<!-- Classic activemq.xml: sample WebSocket endpoint on a dedicated port. -->
<transportConnectors>
    <transportConnector name="stomp-ws" uri="ws://127.0.0.1:61614"/>
</transportConnectors>
~~~

This is a test configuration fragment. Do not assume **`ws://`** carries OpenWire the same way **`tcp://`** does. Verify the list of subprotocols supported by your Classic version and the corresponding WebSocket client.

For WSS, configure TLS directly on a supported endpoint or place it behind an appropriate TLS reverse proxy. Using **`wss://`** at the frontend while keeping **`ws://`** on the backend does not secure the proxy → broker hop by itself.

### 5.3. Artemis: Acceptor with a WebSocket-Capable Protocol

Artemis can accept WebSocket connections for certain protocols via properly configured Netty acceptors. Example isolating a **`STOMP`** endpoint in a test environment:

~~~xml
<!-- Artemis broker.xml fragment: verify WebSocket support
     and HTTP/Upgrade requirements for your deployed version. -->
<acceptors>
    <acceptor name="stomp-endpoint">
        tcp://127.0.0.1:61614?protocols=STOMP
    </acceptor>
</acceptors>
~~~

**Verify empirically** that this broker version and Netty acceptor configuration accept WebSocket Upgrade on the chosen endpoint, not just raw STOMP-over-TCP. If your environment requires extra HTTP/WebSocket options or a reverse proxy, configure them according to your **running broker version's docs**, then verify both the HTTP 101 handshake and STOMP `CONNECTED`. A **TCP STOMP acceptor** alone does not guarantee WebSocket clients will connect cleanly.

Artemis can also serve WebSocket for other protocols depending on version and acceptor; do not point a **STOMP/WebSocket** client at a **`CORE`-only** acceptor.

### 5.4. JavaScript Client: WebSocket Still Requires STOMP and Destination Mapping

Example using **`@stomp/stompjs`** from a bundled browser app. The endpoint **`wss://mq.example.test/messaging`** and destination below only work once the reverse proxy/Artemis/Classic is configured with the **matching path, STOMP, and mapping**:

~~~javascript
import { Client } from "@stomp/stompjs";

// Issued dynamically per login session; avoid embedding broad
// broker passwords in publicly shipped frontend code.
const sessionCredential = getShortLivedMessagingCredential();

const client = new Client({
  brokerURL: "wss://mq.example.test/messaging",
  connectHeaders: {
    login: sessionCredential.user,
    passcode: sessionCredential.secret
  },
  reconnectDelay: 5000,
  heartbeatIncoming: 10000,
  heartbeatOutgoing: 10000
});

client.onConnect = () => {
  client.subscribe(
    "/topic/orders.lifecycle.events.v1",
    (frame) => {
      console.log("Event:", frame.body);
      frame.ack();
    },
    { ack: "client-individual" }
  );
};

client.onStompError = (frame) => {
  console.error("STOMP rejected:", frame.headers.message);
};

client.activate();

// When the UI no longer needs the subscription:
// await client.deactivate();
~~~

**Mandatory assumptions:**

- **`getShortLivedMessagingCredential`** is a *placeholder* for a short-lived credential provisioning mechanism that the app must implement securely. Never copy this snippet and hardcode a broker admin password into frontend code.
- The **`/topic/`** syntax in `subscribe` is an **illustrative mapping convention**. In Artemis, you may configure anycast/multicast prefixes or use the corresponding address name; in Classic, verify destination mapping and STOMP version separately. Using the wrong prefix can prevent subscribing to the intended topic.
- A STOMP library is **not guaranteed to work** merely because a `wss` URI exists; the endpoint must support WebSocket, the STOMP subprotocol, authentication, and the target destination.
- **`frame.ack()`** confirms the message under the requested STOMP ack mode; it does not confirm a database committed. Retry/redelivery behavior depends on the broker and subscription mode.

In real applications, if a browser only needs a user's payment progress, a **backend gateway** consuming broker events and pushing notifications over WSS can be safer and easier to authorize than letting every browser connect directly to the broker.

### 5.5. WebSocket Behind a Proxy: What Must Be Preserved

A reverse proxy must properly forward **HTTP Upgrade**, preserve the required headers (especially **`Upgrade`**, **`Connection`**, and subprotocol headers), and configure timeouts suited to long-lived connections. Watch for:

| Issue | Observed Consequence |
|---|---|
| Proxy lacks or strips Upgrade | HTTP 400/404/426 or never receives **101** |
| Invalid TLS/certificate | Browser rejects WSS before STOMP begins |
| Frontend path differs from backend path | Can return 404 even while broker is healthy |
| Idle timeout too short | WebSocket drops periodically when quiet |
| Missing heartbeat/ping policy | Broken path goes undetected by client for too long |
| Unchecked Origin | Other websites may attempt connections if server policy permits |
| Token not scoped to destination | Browser can subscribe to unauthorized data |

**Origin is not authentication:** Origin checks only reduce risk from unwanted web pages; you still need user/destination authentication and authorization. Because browsers cannot attach arbitrary custom HTTP headers when opening a standard WebSocket via the WebSocket API, auth via cookies, tokens, subprotocols, or STOMP `CONNECT` must be designed jointly across gateway and broker.

**STOMP heartbeats** and **WebSocket ping/pong** operate at different layers. They help detect silent connections, but do not replace messaging transactions/acks.

## 6. VM/In-VM Transport: Broker and Client in the Same JVM

**VM transport** here means **in-process communication**, **not VMware/VirtualBox virtual machines** and not two containers on the same host bypassing the network. Client and broker must run **inside the exact same JVM process** when using the product's VM/In-VM transport.

### 6.1. ActiveMQ Classic: VM Transport and Embedded Broker

In Classic, a **`vm://brokerName`** URI connects to a broker in the same JVM. Some Classic configs allow VM transport to **auto-create an embedded broker** if none exists with that name; to avoid surprises in tests, set **`create=false`** and start the broker explicitly.

Example starting an embedded Classic broker and opening a VM connection:

~~~java
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.broker.BrokerService;
import javax.jms.Connection;
import javax.jms.Session;

public class ClassicVmExample {
    public static void main(String[] args) throws Exception {
        BrokerService broker = new BrokerService();
        broker.setBrokerName("my-embedded-broker");
        broker.setPersistent(false); // Lab: messages are not persisted durably.
        broker.setUseJmx(false);
        broker.start();
        broker.waitUntilStarted();

        try {
            ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(
                    "vm://my-embedded-broker?create=false");

            Connection connection = factory.createConnection();
            try {
                connection.start();
                Session session = connection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
                try {
                    session.createQueue("lab.vm.commands");
                    // Create producer/consumer and send messages here.
                } finally {
                    session.close();
                }
            } finally {
                connection.close();
            }
        } finally {
            broker.stop();
            broker.waitUntilStopped();
        }
    }
}
~~~

This snippet is a **skeleton** initializing/testing the transport; **`session.createQueue()`** alone does not send or receive messages. To verify the full flow, create a producer and consumer inside the same VM, send a text message, and receive it back.

**API note:** in JMS 1.1, **`javax.jms.Connection` did not implement `AutoCloseable` across all APIs/versions**. Therefore, in broad compatibility examples, prefer **`try/finally + connection.close()`** rather than assuming `try-with-resources`. If your JMS library provides `AutoCloseable` via a newer API, use it after checking the version.

### 6.2. Artemis: In-VM Transport Differs from Classic's Implementation

Artemis provides an **In-VM transport** for brokers embedded in the same JVM, typically based on Core transport and in-vm acceptors/connectors. A common URI in Artemis examples is **`vm://0`**, where **`0`** identifies the server ID within the JVM.

~~~text
# Example Artemis In-VM endpoint; the broker must already be running
# in the same JVM with a compatible in-vm acceptor/connector.
vm://0
~~~

In Java, once the embedded broker is running with this endpoint enabled, the Artemis client can be configured as:

~~~java
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

ActiveMQConnectionFactory factory =
    new ActiveMQConnectionFactory("vm://0");

// Create JMSContext/Connection from factory, send and receive just like TCP.
~~~

**Differences to remember:**

- **Classic `vm://brokerName`** and **Artemis `vm://serverId`** belong to two separate implementations; do not mix Classic's URI or embedded-broker startup code with Artemis.
- Artemis In-VM does not make a broker in another JVM "local" simply by running on the same physical machine.
- In-VM requires strict lifecycle ordering: **start broker first, initialize client next, close client first, stop broker last**.
- If test apps use an in-memory/non-persistent broker, messages vanish when the test process exits. **VM is a data transport, not a durability promise.**

### 6.3. When Is VM/In-VM Worth Using?

| Case | Suitable? | Why |
|---|---|---|
| Unit/integration tests with an embedded in-process broker | Yes | Needs no external ports or network |
| Small JMS API demo running and cleaning up in one JVM | Yes | Easy to keep isolated |
| Production monolith intentionally embedding a broker | Possible, needs careful review | Lifecycle, storage, HA, and upgrades become tied to the app |
| Two Java services in separate JVMs on the same host | No | Crosses process boundaries |
| Pod A connecting to broker container/pod B on the same node | No | Requires TCP/TLS or supported networking |
| Testing failover, firewalls, TLS, or standalone brokers | No | In-VM bypasses the very layers under test |

Do not run your entire test suite solely on VM/In-VM if production uses TLS over the network: VM tests miss truststore, SAN, firewall, proxy, TCP idle timeout, and wire-protocol mismatch bugs.

## 7. One Java/JMS Probe Testing Identical Behavior Across Supported Transports

For a Java backend using Artemis Core, you can run the **same business code** against both **TCP** and **TLS** endpoints; if an embedded broker exposes a compatible In-VM endpoint, the same code can compare messaging behavior over **`vm://0`**. Example using **JMS 2.x namespace `javax.jms`** and a compatible **`artemis-jms-client`**:

~~~java
import java.util.UUID;
import javax.jms.ConnectionFactory;
import javax.jms.DeliveryMode;
import javax.jms.JMSContext;
import javax.jms.JMSConsumer;
import javax.jms.Message;
import javax.jms.Queue;
import javax.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class TransportProbe {
    private static final String DEST = "lab.transport.commands";

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                "Usage: send|receive <connection-uri>");
        }

        String user = requireEnv("MQ_USER");
        String password = requireEnv("MQ_PASSWORD");
        ConnectionFactory factory = new ActiveMQConnectionFactory(args[1]);

        try (JMSContext ctx = factory.createContext(
                 user, password, JMSContext.SESSION_TRANSACTED)) {

            Queue queue = ctx.createQueue(DEST); // Client-side handle.

            if ("send".equals(args[0])) {
                String eventId = UUID.randomUUID().toString();
                TextMessage message = ctx.createTextMessage(
                    "{\"task\":\"reindex\",\"id\":\"doc-42\"}");
                message.setStringProperty("eventId", eventId);

                ctx.createProducer()
                   .setDeliveryMode(DeliveryMode.PERSISTENT)
                   .send(queue, message);

                ctx.commit();
                System.out.println("Committed send: " + eventId);

            } else if ("receive".equals(args[0])) {
                JMSConsumer consumer = ctx.createConsumer(queue);
                try {
                    Message message = consumer.receive(5000);
                    if (message == null) {
                        System.out.println("No message received");
                        return;
                    }

                    System.out.println("Received: "
                        + message.getStringProperty("eventId"));
                    // Real app: commit idempotent business work first.
                    ctx.commit();
                    System.out.println("Committed receive");
                } finally {
                    consumer.close();
                }

            } else {
                throw new IllegalArgumentException("Use send or receive");
            }
        }
    }

    private static String requireEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalArgumentException("Missing env var: " + key);
        }
        return value;
    }
}
~~~

**Prerequisites before running:**

- Queue **`lab.transport.commands`** is declared ANYCAST or the test broker allows proper auto-creation. **`createQueue`** in JMS does not guarantee the physical queue exists.
- **`artemis-jms-client`** matches your broker version and uses **`javax.jms`**. If using Jakarta Messaging, switch consistently to the Jakarta client and **`jakarta.jms`** imports.
- User has send/receive permissions on the queue. For **`vm://0`**, the embedded broker runs in the program's own JVM; two separate **`java`** invocations are two JVMs, so they **cannot** share an In-VM test.
- Connection addresses and TLS truststores come from secret configuration rather than committing passwords to source code or passing them on command lines where process listings/logs can leak them.

**Expected observation:** when TCP/TLS/VM all target the **same queue on the same broker with identical session semantics**, messages are sent, received, committed, and redelivered under the same policy. They differ in **connection setup, channel protection, reachability scope, and failure modes**, not in business semantics when destination and ack settings match.

### 7.1. Do Not Pass a WebSocket URL to the Artemis Core JMS Factory

The following is **not** an equivalent substitution:

~~~text
tcp://mq.internal:61616               ← Suitable for Artemis Core JMS factory
wss://mq.example.test/messaging        ← Requires WebSocket client + subprotocol
~~~

The Artemis Core JMS factory does not turn into STOMP-over-WebSocket merely by replacing **`tcp://`** with **`wss://`**. To bridge Java backends and browsers, pick the **client/protocol** supported on each side and verify destination and ack mappings. A common architecture: Java backends use **Core/TLS**, browsers use **STOMP/WSS** via a gateway, both connecting to properly configured broker topics/queues.

## 8. Operational Comparison: Security, Performance, Reliability

| Criterion | TCP | TLS-over-TCP | WebSocket/WSS | VM/In-VM |
|---|---|---|---|---|
| Scope | Cross-process/host over network | Cross-process/host over network | Browsers, proxies, WS-capable clients | **Same JVM** |
| Channel encryption | None by default | Yes when properly configured/verified | **WSS** yes; plain WS no | No network hop; does not use TLS like TCP |
| Server certificate | No | Yes | WSS yes | Not applicable like TCP |
| HTTP proxies / web firewalls | Not directly compatible | Often needs TCP pass-through or suitable proxy | Often friendly thanks to HTTP Upgrade | No network transport |
| Overhead | Low at transport layer | TLS handshake and crypto overhead | HTTP Upgrade + WS framing + optional TLS | Typically minimal transport overhead |
| Network debugging | Socket/protocol logs | Adds TLS logs/certificates | Adds HTTP 101, proxies, WS frames | In-process debugging |
| Broker crash | Socket drops, client must reconnect | Like TCP, plus TLS handshake | WS closes/times out; client must reconnect | Embedded broker in same process can crash with app |
| Message delivery guarantees | Driven by broker/JMS policy | Not automatically increased by TLS | Driven by subprotocol and broker policy | Driven by broker/JMS policy |
| Primary role | Backend messaging | Secure backend messaging | Bidirectional interactive streaming | Testing/embedding |

**Never claim one transport is "always faster" than another.** Performance depends on message size, batching, TLS ciphers/hardware, persistent journals, transactions, network RTT, consumer credit/prefetch, and broker load. For persistent messages, **storage I/O and ack/commit** often dominate latency far more than a few bytes of WebSocket framing.

### 8.1. What Should You Benchmark?

Benchmark along at least these dimensions:

1. **Connectivity:** TCP, TLS, HTTP Upgrade handshake times or embedded broker startup; connect failure rates.
2. **Messaging:** send/commit latency p50/p95/p99, message/s throughput, payload sizes, consumer ACK latency, redelivery.
3. **Resources:** client/broker CPU, memory, connection counts, broker disk I/O, TLS session reuse.
4. **Failures:** network cuts, broker restarts, certificate rotation, idle timeouts, WebSocket reconnects, queue backlogs.

State explicitly whether benchmarks use **persistent messages** and **transacted sessions**. A benchmark sending unacked `NON_PERSISTENT` messages does not represent payment commands requiring durability.

## 9. Diagnosis: At Which Layer Did the Connection Succeed?

A simple port check or HTTP status can create a false sense of security. Verify in sequence:

~~~mermaid
flowchart TD
    A["Client not receiving messages"] --> B{"Network/endpoint reachable?"}
    B -->|No| N["DNS, port, bind, firewall"]
    B -->|Yes| C{"Transport handshake OK?"}
    C -->|No| T["TLS cert/SAN, WS Upgrade, transport mismatch"]
    C -->|Yes| D{"Wire protocol and auth OK?"}
    D -->|No| P["CORE vs OpenWire/STOMP/AMQP; credentials"]
    D -->|Yes| E{"Destination and ACLs right?"}
    E -->|No| R["Routing, queue binding, send/consume permissions"]
    E -->|Yes| F["Check queue / subscription / in-flight / ack"]
~~~

### 9.1. Symptoms → Likely Causes

| Symptom | Likely Cause | How to Verify |
|---|---|---|
| **Connection refused** on expected port | Broker not listening, bound to loopback, service stopped | Inspect listener, broker logs, and actual bind address |
| **Timeout** on connect | Firewall, routing, or proxy not forwarding | Test network reachability from exact client host/container |
| TCP test passes, JMS handshake fails | Wrong wire protocol or server endpoint | Compare acceptor protocols and client library |
| TLS reports hostname mismatch | DNS name differs from certificate SAN | Inspect certificate, SNI, and client URL |
| TLS **wrong version number** or early EOF | TLS client hitting plaintext port or misconfigured proxy | Check `sslEnabled` and port/termination setup |
| WSS returns 400/404/426 instead of 101 | Wrong path, proxy Upgrade issue, or WS unsupported on endpoint | Inspect HTTP request/response and proxy config |
| WebSocket 101 succeeds, STOMP returns ERROR | Wrong subprotocol, credentials, or destination mapping | Read STOMP `CONNECTED`/`ERROR` and broker logs |
| WebSocket closes after brief idle period | Proxy/load balancer timeout, missing heartbeats | Check ping/pong, STOMP heartbeats, and idle timeouts |
| **`vm://`** fails to connect | Broker not in same JVM, wrong broker name/server ID | Verify embedded broker lifecycle |
| Connects and sends cleanly, queue stays empty | Wrong routing/queue, TTL, subscription, or wrong broker | Check address/queue bindings and counters |
| Consumer processes duplicates after reconnect | Uncertain ack/commit before disconnect | Check redelivery and idempotency |

### 9.2. Three Distinct Health Check Layers

- **L1 – Transport:** TCP socket connects, TLS handshake passes, or WS returns 101.
- **L2 – Protocol/auth:** client opens a real session/connection; STOMP `CONNECTED` or valid JMS connection.
- **L3 – Business flow:** sends/receives a test message on a dedicated test destination, checking ack/commit/latency.

Passing L1 alone must not mark the entire messaging system healthy. For L3 health checks, avoid injecting probe messages into live business queues or triggering false alerts; use a dedicated test destination with a clear owner and retention policy.

## 10. Timeouts, Heartbeats, Reconnects, and Ambiguous Commit Outcomes

A transport that looks stable today does not mean the app will recover cleanly when the broker restarts tomorrow.

### 10.1. Wait Times to Distinguish

- **Connection timeout:** time allowed to open a socket or complete handshakes.
- **Read/inactivity timeout:** silence threshold, usually tied to protocol-level heartbeats.
- **TLS handshake timeout:** limit on security negotiation.
- **WebSocket idle/proxy timeout:** proxy closing connections lacking traffic or proper heartbeats.
- **JMS receive timeout:** time waiting for a message, **not** connection liveness.
- **Application processing timeout:** downstream business work duration; do not confuse with broker disconnect.

A consumer can hit **`receive` timeout** simply because the queue is empty while the connection is completely healthy. Conversely, a socket may still appear open while the broker failed over and the client relies on inactivity detection.

### 10.2. Reconnect Does Not Replace Idempotency

Suppose a producer sends a persistent message, the broker commits it, and TCP/TLS/WS drops before the client receives the response. The producer sees a timeout without knowing whether the broker stored the message. Retrying as a fresh message can cause consumers to execute the same business effect twice.

Apply:

- Stable **`eventId`/`commandId`** preserved across retries, never generating fresh IDs for the same business request.
- **Outbox** when message emission must stay consistent with database transactions.
- **Idempotent consumers** keyed by business ID via unique constraints or an inbox table.
- **Bounded, observable retries**.
- Client failover/reconnect **matching the product and protocol**. Classic's **`failover:(...)`** URI cannot be copied verbatim into Artemis expecting identical behavior.

### 10.3. TLS and WebSocket Under HA/Failover

When clients connect via **DNS/load balancer**, determine what shifts traffic when an active node dies, and confirm the new endpoint serves a certificate valid for that hostname. With WebSocket, a proxy can keep a dead socket open or route reconnects to a node lacking expected subscriptions; test with failure injection rather than trusting L4/L7 health checks alone.

With In-VM, broker and app share a process lifecycle; there is **no network failover** across independent brokers. To test HA, use TCP/TLS in a matching multi-node topology.

## 11. Verifiable Lab Comparing All Four Transports

Use a **lab broker** isolated from production. Provision an ANYCAST queue **`lab.transport.commands`** and a topic/multicast address **`lab.transport.events`** with appropriate send/receive permissions. Keep **payloads and ack/transaction settings identical** across comparable tests.

### Lab A — TCP: Distinguishing Reachability from Protocol

1. Run an Artemis **`CORE`** acceptor on a test TCP port.
2. Use **`TransportProbe`** from Section 7 to send and receive over **`tcp://host:port`**.
3. Record queue counts before/after send, receive, and commit.
4. Point a misconfigured protocol client or wrong port at the test endpoint to observe handshake failure.
5. Explain why "TCP port open" does not prove "JMS can send".

**Pass:** connect/send/commit/receive logs captured and errors isolated to network, protocol, or queue.

### Lab B — TLS: Proving Identity Verification

1. Create a certificate with a SAN matching the test hostname, plus server keystore and client CA/truststore.
2. Open a dedicated Artemis TLS acceptor and connect using a matching TLS URI/client.
3. Run send and receive, noting latency vs. TCP on the same broker config.
4. Test **wrong CA**, **wrong hostname**, and **TLS against a plaintext port**, confirming all fail as expected.
5. If testing mTLS, test a client lacking a certificate and a client with a trusted certificate that **lacks send permission**.

**Pass:** distinguish **successful TLS handshake**, **successful JMS login**, and **successful authorization** using three distinct tests.

### Lab C — WebSocket/WSS: Testing Full HTTP Upgrade + STOMP

1. Configure a Classic WebSocket transport or an Artemis acceptor confirmed to support WebSocket + STOMP.
2. If behind a reverse proxy, enable WSS, Upgrade forwarding, and agreed path routing.
3. Connect with a STOMP-over-WebSocket client; verify HTTP **101**, STOMP **`CONNECTED`**, then `SEND`/`SUBSCRIBE`/`ACK`.
4. Drop the WebSocket abruptly and inspect subscriptions, in-flight messages, and policy-driven redelivery.
5. Leave the socket idle past one heartbeat interval and verify whether the proxy keeps or closes it.
6. Test an endpoint without WebSocket support to distinguish HTTP Upgrade errors from STOMP errors.

**Pass:** never confuse browser socket **`OPEN`** with STOMP success or business completion.

### Lab D — VM/In-VM: Testing Process Boundaries

1. Start an embedded broker inside the **same JVM** as the client.
2. Connect using **`vm://brokerName`** (Classic) or **`vm://serverId`** (Artemis) accordingly.
3. Send/receive a text message and ack/commit.
4. Stop the embedded broker and verify the client cannot continue exchanging messages as before.
5. Attempt to connect from a **different JVM** using only the VM URI to prove it is not an inter-process transport.

**Pass:** explain why VM transport is convenient for integration tests yet cannot replace network/TLS tests or out-of-process broker testing.

### Lab Results Table

| Test | Connection | Protocol Handshake | Send/Commit | Receive/Ack | Failure Injection |
|---|---|---|---|---|---|
| TCP + Core | TCP socket | Artemis Core | Per test queue | Per test consumer | Wrong port/protocol |
| TLS + Core | TLS + cert | Artemis Core | Same semantics as TCP | Same semantics as TCP | Wrong CA/SAN |
| WSS + STOMP | HTTP 101 + TLS | STOMP `CONNECTED` | STOMP `SEND` | STOMP `SUBSCRIBE`/`ACK` | Proxy timeout/auth |
| In-VM + Core | Intra-JVM | Core/In-VM | Same broker semantics | Same broker semantics | Broker stop/wrong JVM |

## 12. Common Architectural Mistakes

1. **Changing `tcp://` to `ssl://` or `wss://` to "enable encryption."** Client, endpoint, and protocol must all be configured for TLS or WebSocket. Changing the URI string does not switch listener mode.
2. **Enabling TLS while disabling hostname/certificate verification.** You get encryption without reliable server authentication.
3. **Treating WSS as a messaging protocol.** WSS only secures WebSocket; you still need STOMP/AMQP/MQTT or another supported subprotocol.
4. **Treating OpenWire, Core, and STOMP as interchangeable.** All talk to a message broker, yet frames, features, and destination mappings differ; test with the real client.
5. **Using VM transport between two separate processes.** VM/In-VM works within one JVM, not merely because two programs run on the same host.
6. **Relying on VM tests to claim production TLS will work.** VM tests skip firewalls, DNS, proxies, certificates, and real network failures.
7. **Exposing the broker directly to every browser with shared credentials.** Encrypted WSS does not fix excessive permissions; use short-lived scoped tokens and a backend gateway where appropriate.
8. **Assuming a successful TCP connect means the queue is ready.** Protocol/auth, destination bindings, ACLs, and consumers still matter.
9. **Treating reconnect as an exactly-once guarantee.** In disconnect windows during commit, outcomes can be ambiguous; apps must be idempotent.
10. **Disabling heartbeats because the WebSocket looks "green."** Proxies/load balancers reap idle connections, and half-open failures require active detection.

## 13. Checklist Before Choosing a Transport for a Service

- [ ] Confirm **Classic or Artemis**, broker and client versions, and wire protocols enabled on the endpoint.
- [ ] Identify whether clients run in **browsers, separate backend processes, or the same JVM** as the broker.
- [ ] Choose TCP, TLS, WS/WSS, or VM/In-VM based on network boundaries and security requirements; document the rationale.
- [ ] Diagram endpoints, bind interfaces, ports, proxies/LBs, protocols, and destination mappings.
- [ ] For TLS/WSS: verify CA, SAN, hostname, mTLS if needed, and certificate rotation procedures.
- [ ] For WebSocket: test HTTP Upgrade 101, subprotocol negotiation, login, Origin, heartbeats, and proxy timeouts.
- [ ] For VM/In-VM: verify broker truly shares the JVM, startup/shutdown lifecycle, and persistence mode.
- [ ] Broker enforces tight send/consume permissions, never handing admin credentials to regular clients or browsers.
- [ ] Test **transport handshake → protocol/auth → send/receive/ack** as distinct steps.
- [ ] Test behavior on network cuts/broker stops, reconnects, ambiguous commit outcomes, and consumer redelivery.
- [ ] Track metrics for connect failures, TLS failures, WS disconnects, queue age, in-flight counts, and ACK latency.
- [ ] Run at least one integration test using the **actual production transport**, not embedded VM alone.

**Remember:** TCP provides the network foundation, TLS protects the channel, WebSocket opens a path for HTTP clients/proxies, and VM/In-VM handles **intra-JVM** exchange. All four only govern **how messages reach the broker**; durability, routing, transactions, redelivery, and DLQs are still governed by the broker and Java/JMS application. Choose the right transport by verifying your real system's **process boundaries, wire protocols, connection identities, and failure scenarios**.
