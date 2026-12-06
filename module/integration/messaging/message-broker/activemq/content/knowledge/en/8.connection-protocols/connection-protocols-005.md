# STOMP, MQTT, and Protocol Semantic Mapping Limits

> **Chapter:** Connection Protocols  
> **Scope:** ActiveMQ Classic and ActiveMQ Artemis accepting **STOMP** and **MQTT** connections, focusing on **message delivery semantics**, routing rules, and conversion limits between the two protocols or to JMS. Illustrative examples use **STOMP 1.2** and **MQTT 3.1.1**; other MQTT/STOMP versions must be checked separately against the deployed broker.

## 1. The Problem: Same Broker, Do Clients Really Communicate Equivalently?

A device telemetry system has three client groups:

- Sensor devices publishing status over **MQTT**, e.g., `factory/line-1/sensor-7/state`.
- A dashboard or middleware service sending/receiving commands over **STOMP**, e.g., destination `/topic/factory.alerts`.
- A Java business service using **JMS** to persist data and confirm high-reliability jobs.

ActiveMQ Classic and Artemis can accept multiple protocols, yet **accepting multiple protocols does not mean all semantics map 1–1**. MQTT has QoS, sessions, retained messages, and Last Will; STOMP has ACK/NACK, receipts, and STOMP transactions; JMS has `Session`, message headers/properties, queues/topics, acknowledgments, and local transactions. The broker must translate **destinations**, **headers**, **data types**, **acknowledgment mechanisms**, **subscription state**, and **retention policies** within each protocol's capabilities.

```mermaid
flowchart LR
    M["MQTT device<br/>topic + QoS + session"] -->|"MQTT"| B[("ActiveMQ broker")]
    S["STOMP client<br/>destination + ACK + receipt"] <-->|"STOMP"| B
    J["Java application<br/>JMS queue/topic + transaction"] <-->|"JMS client/protocol"| B
    B --> Q["Destination / address / queue"]
    B --> T["Subscription / topic routing"]
```

The goal of this lesson is to separate **what the protocol actually guarantees** from **what the application expects**, and then design and test the bridge points. It does not repeat JDK/Docker installation instructions or basic queue/topic concepts.

After this lesson, you can read STOMP frames, explain MQTT packets and QoS, configure STOMP/MQTT listeners on Classic and Artemis, build send/receive tests, and create a checklist of properties lost or transformed across protocol bridges.

## 2. Distinguishing Wire Protocols, APIs, and Broker Models

Three frequently confused layers:

| Layer | Examples | What Does This Layer Describe? |
|---|---|---|
| **Wire protocol** | STOMP 1.2, MQTT 3.1.1, AMQP 1.0, OpenWire, Artemis Core | How client and broker exchange bytes, packets/frames, auth, and control signals. |
| **Client API** | JMS/Jakarta Messaging, Eclipse Paho MQTT library, STOMP libraries | Programming methods: `send`, `publish`, `subscribe`, `receive`, `acknowledge`… |
| **Broker routing/storage** | Classic queue/topic destinations; Artemis addresses + ANYCAST/MULTICAST queues | Where messages are stored, how names map, how consumers receive them, and which policies apply. |

**JMS is an API**, not a mandatory network packet format. A Java application using JMS can connect using the broker's own client implementation. STOMP and MQTT are **wire protocols**; they have clients across many languages and do not require the JMS API. When people say "bridge MQTT to JMS", you must clarify where **destinations**, **payloads**, and **consumption semantics** are being translated—in the broker or in an application adapter.

### 2.1 Why You Shouldn't Say "Both Have Topics, So They're Equivalent"

MQTT defines **topic names** and **topic filters** using `/` hierarchy separators and `+`, `#` wildcards. STOMP only passes a **`destination` string**, whose syntax and meaning such as `/queue/orders` or `/topic/events` are defined by the broker. JMS has `Queue` and `Topic` destinations, but standardizes no rule converting MQTT `plant/a/temp` into JMS `plant.a.temp`.

For example:

```text
MQTT PUBLISH topic:       plant/line1/temperature
MQTT SUBSCRIBE filter:    plant/+/temperature
STOMP SEND destination:   /topic/plant.line1.temperature
JMS Topic:                plant.line1.temperature
```

**You cannot conclude** these three strings refer to the same destination without verifying the **protocol converter**, address/destination names, wildcard syntax, and broker config. Applications can establish a naming convention or use an explicit bridge/adapter to perform the mapping cleanly.

## 3. STOMP 1.2: Frames, Destinations, and Acknowledgment Mechanisms

**STOMP (Simple/Streaming Text Oriented Messaging Protocol)** uses text frames consisting of a command line, headers, and a body. A typical frame:

```text
COMMAND
header-1:value-1
header-2:value-2

body<NUL>
```

`<NUL>` represents a **`0x00` byte**, not six literal characters. After a blank line separating headers comes the body; if `content-length` is present, length is counted **in bytes**, which matters for UTF-8 and bodies containing `0x00` bytes. In STOMP 1.1/1.2, certain special characters in headers are escaped per protocol rules; never assemble headers from untrusted user input without escaping.

### 3.1 Connecting and Sending Messages

A STOMP 1.2 client can start with:

```text
CONNECT
accept-version:1.2
host:localhost
login:labuser
passcode:labpass123
heart-beat:10000,10000

<NUL>
```

The broker replies with `CONNECTED` if accepted, or `ERROR` on relevant failures. `host` is a required header in STOMP 1.1/1.2; whether the broker uses virtual hosts depends on its configuration. This example shows lab credentials and is **unsafe** over public networks without TLS.

A producer sends to a queue using **ActiveMQ Classic's** convention:

```text
SEND
destination:/queue/lab.protocol.orders
content-type:text/plain;charset=utf-8
receipt:send-001

create-order:ORD-101<NUL>
```

`/queue/...` is **Classic STOMP's destination convention**, not standardized by STOMP across all providers. The `receipt` header requests a `RECEIPT` reply once the broker processes the frame; it **does not confirm a consumer completed business processing or committed a database**. Nor should a single `RECEIPT` be read as a durability guarantee across power loss under every persistence/failover setting.

### 3.2 Subscribing and ACKing in Version 1.2

A consumer subscribes:

```text
SUBSCRIBE
id:orders-sub
destination:/queue/lab.protocol.orders
ack:client-individual

<NUL>
```

The broker delivers a message looking like:

```text
MESSAGE
subscription:orders-sub
message-id:ID:broker-123
ack:ack-token-456
destination:/queue/lab.protocol.orders
content-type:text/plain

create-order:ORD-101<NUL>
```

In **STOMP 1.2**, the client ACKs using the value of the **`ack` header in the `MESSAGE` frame**:

```text
ACK
id:ack-token-456

<NUL>
```

**Do not confuse** `MESSAGE message-id` with **`ACK id`**. Older STOMP 1.0/1.1 docs and clients differ; never copy ACK formats from older versions without checking negotiated headers/versions.

| `ack` on SUBSCRIBE | Mechanism | Operational Consequence |
|---|---|---|
| `auto` | Broker does not wait for per-message ACKs at the STOMP layer. | Unsuitable when the app must confirm only after business processing succeeds. |
| `client` | **Cumulative** ACK within the subscription per STOMP semantics. | One ACK can cover earlier delivered messages; out-of-order processing causes wrong assumptions. |
| `client-individual` | Individual ACK per message. | Suitable for independent processing, though deduplication is still needed on redelivery. |

If processing fails, STOMP 1.1/1.2 supports `NACK`. **`NACK` does not mean the broker will retry forever or immediately move to a DLQ**; redelivery, delays, and DLQs depend on the ActiveMQ broker and active policies. Verify outcomes by testing disconnects, rollbacks/transactions, and poison messages directly on the broker.

### 3.3 What Are the Limits of STOMP Transactions and Receipts?

STOMP supports:

```text
BEGIN
transaction:tx-1

<NUL>
```

Subsequent `SEND` or `ACK` frames can carry `transaction:tx-1`; `COMMIT` or `ABORT` ends the transaction. Example sending within a transaction:

```text
SEND
destination:/queue/lab.protocol.orders
transaction:tx-1

job-202<NUL>
```

```text
COMMIT
transaction:tx-1
receipt:commit-1

<NUL>
```

This is a **broker-supported transaction within the STOMP connection**, not XA and not an atomic transaction spanning PostgreSQL, REST APIs, or MQTT consumers. A receipt for `COMMIT` confirms the broker's protocol operation; it does not prove downstream services completed their tasks.

**Heartbeat** in STOMP is a liveness exchange negotiated via `heart-beat:cx,cy` with the broker; it helps detect dead connections sooner under suitable conditions. Do not treat heartbeats as message ACKs. Simple labs can disable heartbeats with `0,0`, while real deployments should choose timeouts balancing network stability and reconnect overhead.

## 4. MQTT 3.1.1: QoS, Sessions, Retained Messages, and Will

**MQTT** is widely used on IoT devices and clients on unstable networks. MQTT uses a **topic name** when publishing and a **topic filter** when subscribing; a client can subscribe to multiple filters and receive matching messages.

Examples:

```text
PUBLISH topic:           factory/line1/sensor7/state
SUBSCRIBE filter:        factory/+/sensor7/state
SUBSCRIBE filter:        factory/#
```

`+` matches a single topic level, while `#` matches multiple levels and must appear at the end of a topic filter per MQTT rules. `+`/`#` are wildcards for **subscription filters**; publishers never publish to wildcards instead of a concrete topic name. MQTT topics are case-sensitive and delimited by `/`.

### 4.1 QoS Is a Protocol Delivery Guarantee, Not a Business Transaction

| MQTT QoS | Protocol Exchange | Core Semantics | Business Limit |
|---|---|---|---|
| **0 — At most once** | PUBLISH, no mandatory protocol ACK | Messages can be lost on failure; minimal overhead. | Unsuitable for tasks requiring proof of delivery. |
| **1 — At least once** | PUBLISH → PUBACK | Client/broker can resend if unsure the previous attempt completed. | **Duplicates** can happen; consumers must be idempotent when needed. |
| **2 — Exactly once (protocol flow)** | PUBLISH → PUBREC → PUBREL → PUBCOMP | Handshake avoids processing a single QoS 2 delivery twice within that protocol/session exchange. | **Does not guarantee a single DB update** or exactly-once semantics across bridges, JMS, or other apps. |

QoS applies **per hop**: publisher → broker and broker → subscriber. A subscription requests a maximum QoS; the actual delivery QoS is decided by protocol rules and broker capabilities, so you cannot look only at the publisher's QoS and assume the same guarantee for downstream consumers.

A common scenario: a publisher sends `eventId=E7` at QoS 1; the broker receives it, `PUBACK` is lost, and the publisher resends. If a STOMP/JMS consumer writes business state on every arrival without deduplicating by `eventId`, MQTT QoS 1 **does not** protect data from double updates.

### 4.2 Clean Session and Client ID (MQTT 3.1.1)

In MQTT 3.1.1, the **Client Identifier** identifies the MQTT session, and the **Clean Session** flag decides whether the broker attempts to preserve session state:

- `cleanSession=true`: starts a clean session; previous subscriptions and backlogs are not expected to persist after disconnect.
- `cleanSession=false`: the broker can preserve subscriptions and eligible QoS delivery state, buffering offline messages within supported limits and configuration, provided the **client ID is stable** and the session already existed.
- Two concurrent connections using the same client ID can cause the broker to disconnect the earlier one; never share one client ID across a fleet of independent devices.

Do not read `cleanSession=false` as "store every message forever." What arrives on reconnect depends on prior subscriptions, QoS, session store, resource limits, expiration if applied, and the exact broker/version behavior. In **MQTT 5**, `Clean Start` and `Session Expiry Interval` change how this is expressed; do not treat them as identical to MQTT 3.1.1's single Clean Session boolean.

### 4.3 Retained Messages Are Completely Different from Offline Backlogs

A publisher can set the **RETAIN** flag on an MQTT PUBLISH. The broker retains the latest retained message **per topic** and can deliver it to **newly subscribing** clients matching the filter. A new retained publish on the same topic replaces the previous retained message. In MQTT 3.1.1, publishing a retained message with a **0-byte** payload normally clears the topic's retained message.

```mermaid
sequenceDiagram
    participant P as MQTT publisher
    participant B as Broker
    participant S as New MQTT subscriber
    P->>B: PUBLISH device/7/state = ON, RETAIN=1
    Note over B: Keep retained state for topic
    S->>B: SUBSCRIBE device/+/state
    B-->>S: Retained state device/7/state = ON
    P->>B: PUBLISH device/7/state = OFF, RETAIN=1
    B-->>S: New message while S is online
```

**Retained is not history:** the broker typically holds only the **latest** retained value per topic, not every historical change. **Retained is not a persistent session:** a brand-new client can still receive the retained snapshot without an existing session, whereas an offline persistent session receives eligible QoS backlog beyond retained messages.

When MQTT messages cross into STOMP/JMS, do not assume the retained flag turns into a standard JMS/STOMP header, or that a STOMP message sent to the same topic updates the retained store. Check how your specific broker version maps this feature.

### 4.4 Last Will and Testament (Will)

An MQTT client can specify a **Will** during CONNECT: topic, payload, QoS, and optional retain flag. The broker publishes the Will when it detects the connection ended **abnormally** under protocol conditions, such as power loss or network drop. A normal `DISCONNECT` does not trigger the Will.

For example, a monitoring app sets `device/7/availability = offline` as its Will and publishes `online` retained after connecting. When the device drops unexpectedly, the broker can publish `offline`. Latency depends on keepalive and broker disconnect detection; this is **not an instant failure detector**. Receivers must tolerate delayed updates, duplicates, and rapid reconnects.

## 5. Configuring STOMP/MQTT Listeners on Classic and Artemis

The two brokers use distinct configuration layouts. The snippets below are **lab snippets** to place inside the appropriate existing elements of your deployed release. Do not replace the entire config file and never expose plaintext listeners to the Internet.

### 5.1 ActiveMQ Classic: Transport Connectors

In Classic, listener configuration typically lives inside `<transportConnectors>` of `activemq.xml`:

```xml
<!-- Connectors in Classic 5.x broker configuration -->
<transportConnectors>
    <transportConnector name="stomp" uri="stomp://0.0.0.0:61613"/>
    <transportConnector name="mqtt" uri="mqtt://0.0.0.0:1883"/>
</transportConnectors>
```

- `61613` is the illustrative STOMP TCP port; `1883` is the standard MQTT TCP port.
- `0.0.0.0` listens on all interfaces; in Docker, publish host ports carefully, such as binding only `127.0.0.1` on a dev machine. On production servers, restrict network access and use TLS.
- If Classic already has other connectors like OpenWire, **append these two to the existing list** rather than deleting transports serving other apps.
- `stomp://` and `mqtt://` are **Classic** protocol schemes; SSL/TLS, auth, and transport options must be checked against your exact Classic version rather than inferred from illustrative URIs.

**Classic STOMP destinations:** the usual convention is `/queue/<name>` and `/topic/<name>`. A `SEND destination:/queue/lab.protocol.orders` targets a **queue**, while `/topic/lab.protocol.events` targets a **topic**. MQTT topic names and how Classic's converter represents internal destinations must be **verified experimentally**, especially around `/`, `.`, wildcard filters, and JMS bridges.

### 5.2 ActiveMQ Artemis: Protocol Acceptors

For Artemis, an illustrative `broker.xml` snippet:

```xml
<!-- Acceptors inside Artemis's existing <acceptors> section -->
<acceptor name="stomp-lab">tcp://0.0.0.0:61613?protocols=STOMP</acceptor>
<acceptor name="mqtt-lab">tcp://0.0.0.0:1883?protocols=MQTT</acceptor>
```

This is **content for `<acceptors>`**, not a complete XML file. Artemis uses the **address** + **queue** model with ANYCAST/MULTICAST routing; STOMP/MQTT clients talk through protocol adapters mapped onto that model. **Do not label a JMS Queue, MQTT topic, and STOMP destination as the exact same kind of object**; when testing, inspect what addresses, queues, filters/routing, and protocol managers created.

Depending on version, one Artemis port can accept multiple protocols via `protocols`. Using **separate ports** makes debugging clearer in examples. Auto-creation of addresses/queues, permissions, wildcard routing, and MQTT defaults must be verified in your deployed environment.

### 5.3 Verifying Listeners Before Comparing Semantics

Without working listeners, every cross-protocol test fails at the connection layer. Verification order:

1. Broker starts cleanly after adding connectors/acceptors with no XML errors or port conflicts.
2. TCP ports `61613` and `1883` are listening and reachable from where clients run.
3. Clients pass authentication and have send/subscribe permissions for target destinations.
4. STOMP negotiates its version; MQTT CONNECT receives an accepted CONNACK.
5. Destinations/addresses, consumers/sessions, and message metrics are visible in the broker console/management API.

If running the broker in a container, host `localhost` and container `localhost` are **not in the same network namespace**. Clients on the host must use published ports; other containers on the same Docker network usually connect via service/container DNS instead of `localhost`.

## 6. Semantic Mapping Limits Table: STOMP, MQTT, and JMS

This is the most critical reference when integrating different protocol clients on the same broker.

| Property | STOMP 1.2 | MQTT 3.1.1 | JMS / Broker | Risk If Treated as Equivalent |
|---|---|---|---|---|
| **Destination** | `destination` string header; broker-defined convention. | Hierarchical `/` topic names/filters. | JMS Queue/Topic; Artemis address/queue and routing. | Wrong name/routing: nobody receives, or every consumer gets copies instead of load-sharing. |
| **Queue distribution** | Classic `/queue/X` convention. | Subscriptions normally behave as topic pub/sub. | Competing consumers on a queue. | Standard MQTT topic subscribers **do not automatically** share work like a JMS queue. |
| **Acknowledgment** | `ACK`/`NACK` with `auto`/`client`/`client-individual`. | QoS 0/1/2 packet handshakes. | JMS acknowledgment or transacted sessions. | MQTT PUBACK does not prove STOMP consumer ACKed; STOMP ACK does not mean DB committed. |
| **Transactions** | `BEGIN`/`COMMIT`/`ABORT` for supported STOMP ops. | MQTT 3.1.1 has no multi-PUBLISH transaction like STOMP. | JMS session transactions, optional XA in specific setups. | Do not infer multi-message or DB atomic rollback from QoS 2. |
| **Offline sessions** | Durable subscriptions via broker extensions where supported. | Client ID + `cleanSession=false` + compatible state/QoS. | Durable JMS topic subscriptions. | Different identities, backlog scopes, and lifecycles; not a 1–1 state transfer. |
| **Retained / last value** | No standard STOMP retained message concept. | Per-topic retained message. | Broker- or app-specific store/headers. | STOMP sends do not automatically become MQTT retained; MQTT retained is not JMS history. |
| **Last Will** | No equivalent in core STOMP. | Will configured at CONNECT. | Custom business status events can be used. | Do not assume STOMP disconnects emit an MQTT Will. |
| **Wildcards** | Not standardized by STOMP; broker-specific destination patterns. | `+` single-level, `#` multi-level. | Classic `*`/`>` wildcards; Artemis wildcard config. | Filter `a/+/b` does not become `a.*.b` merely by string substitution without explicit mapping. |
| **Headers/properties** | Text headers with STOMP escaping/encoding. | Byte payload; MQTT 3.1.1 lacks generic app header sets like JMS. | JMS headers and typed properties. | Lost data types, priority, correlation IDs, selectors, or metadata across protocols. |
| **TTL/expiration** | No universal TTL across brokers; extension headers possible. | MQTT 3.1.1 lacks standard Message Expiry Interval (added in MQTT 5). | JMS expiration and broker policies. | TTL is not preserved across conversions without an explicit contract and converter. |
| **Ordering** | Depends on dispatch, subscriptions, transactions, and ACKs. | Has QoS/flow ordering rules, affected by retries and sessions. | Depends on producer/consumer, redelivery, priority, prefetch. | Do not assume end-to-end processing order holds across protocols/workers. |
| **Payload encoding** | Text/binary body with optional `content-type`. | Byte payload; app defines JSON, Protobuf, etc. | `TextMessage`/`BytesMessage`/`MapMessage`… | Byte arrays may not decode cleanly into `TextMessage` or consistent UTF-8 text. |

**Design principle:** whenever crossing a protocol converter or bridge, list **what is preserved**, **what is transformed**, **what is dropped**, and **what the application must add**. Never approve an integration based only on a "message reached the consumer" test.

### 6.1 Queues, MQTT Topics, and Shared Subscriptions

Business case: 10 workers need to split 1,000 jobs. With a Classic JMS queue or STOMP destination `/queue/jobs`, multiple consumers on the **same queue** compete for messages. In MQTT 3.1.1, if 10 clients subscribe to the **same topic filter**, each subscription normally receives a copy of matching messages: **it does not automatically distribute 1,000 jobs across 10 workers**.

Some brokers support **shared subscriptions** via extension syntax or MQTT 5, though support and behavior in MQTT 3.1.1 **cannot be assumed**. To use MQTT for job dispatch, verify whether your broker/version supports shared subscriptions properly or introduce an adapter that consumes MQTT and enqueues onto a business queue; do not rely on regular topics for competing consumers.

### 6.2 STOMP ACK Does Not Correspond to MQTT QoS 1/2

```mermaid
flowchart LR
    A["MQTT publisher<br/>QoS 1"] -->|"PUBLISH"| B[("Broker")]
    B -->|"PUBACK"| A
    B -->|"MESSAGE"| C["STOMP consumer<br/>client-individual"]
    C -->|"ACK"| B
    C -->|"Write database"| D[("DB")]
```

**PUBACK** confirms one MQTT hop per QoS; **STOMP ACK** applies to a message delivered to the STOMP consumer. Those two moments can be far apart, and a database failure can happen around either one. For **at-least-once + idempotency**, you need a stable message/event identifier, database transactions, and properly timed message acknowledgment.

If two messages with the same `eventId` arrive at a STOMP consumer after a producer retry, ACKing both deliveries **does not turn them into a single DB write**. A unique constraint on `eventId` inside the business transaction remains essential protection.

### 6.3 Retained, Durable, and Recovery Cache Are Three Separate Mechanisms

Suppose a late-joining client needs to know `sensor7` is `ON`:

1. **MQTT retained:** can immediately deliver the latest retained message for **that exact topic**, if saved by the broker and matched by the subscription.
2. **MQTT persistent session:** can deliver eligible QoS messages queued for an **already-established session while offline**; it does not retroactively gather history from before the client ever subscribed.
3. **STOMP/JMS durable topic subscription:** backlog tied to a **named subscription with its own identity and lifecycle**.
4. **Classic retroactive subscription recovery:** a Classic-specific extension giving late subscribers a replay window retained by broker policy; unlike MQTT retained storage.

Do not lump all four together as "message retention" and assume identical semantics. Each differs in **when storage starts**, **topic vs. subscription scope**, **restart survival conditions**, and **eviction policies**.

**Classic-specific STOMP durable example:** on a `STOMP` connection (`CONNECT` headers), a client can send `client-id:dashboard-7`; when sending `SUBSCRIBE` to a topic, it adds `activemq.subscriptionName:status-sub`. Classic uses this identity to manage a durable subscription via its extension. On reconnect, keep client ID, subscription name, and topic identical; `activemq.subscriptionName` is **not a standard header across all STOMP brokers**, nor is it equivalent to MQTT `cleanSession=false`. During testing, inspect durable subscriber counts and actual backlogs in Classic's management tools.

### 6.4 Headers, Tracing, and Message Identity

In a multi-protocol design, define a **business envelope inside the payload** instead of relying solely on one protocol's headers:

```json
{
  "eventId": "evt-00192",
  "eventType": "DeviceStateChanged",
  "schemaVersion": 1,
  "deviceId": "sensor-7",
  "occurredAt": "2026-11-17T07:20:00Z",
  "state": "ON"
}
```

Pair this with clear conventions: UTF-8 JSON, ISO-8601 UTC timestamps, `eventId` preserved across retries, deduplication rules, and schema evolution rules. MQTT 3.1.1 has no generic typed properties like JMS; relying exclusively on `JMSCorrelationID` or a STOMP `correlation-id` header means MQTT clients may not receive that metadata as expected. Run **integration contract tests** to verify payload encoding and which metadata survives conversion.

## 7. Lab 1 — Inspecting STOMP 1.2 Using a Java Socket

The goal is to **observe real STOMP frames and ACK tokens** without relying on the JMS API. Uses JDK 17, a Classic broker with a STOMP TCP listener at `127.0.0.1:61613`, and lab credentials `labuser/labpass123` (adjust for your environment). If using Artemis, verify its STOMP acceptor and destination routing before running; `/queue/...` in the code targets **Classic's** convention.

Create **`StompProbe.java`**:

```java
import java.io.ByteArrayOutputStream;
import java.io.EOFException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class StompProbe {
    private static final String DEST = "/queue/lab.protocol.orders";

    public static void main(String[] args) throws Exception {
        String host = env("STOMP_HOST", "127.0.0.1");
        int port = Integer.parseInt(env("STOMP_PORT", "61613"));
        String user = env("STOMP_USER", "labuser");
        String password = env("STOMP_PASSWORD", "labpass123");

        try (Socket socket = new Socket(host, port)) {
            socket.setSoTimeout(10_000);
            InputStream input = socket.getInputStream();
            OutputStream output = socket.getOutputStream();

            // For local TCP lab only. Use TLS on real networks.
            writeFrame(output, "CONNECT\n"
                    + "accept-version:1.2\n"
                    + "host:localhost\n"
                    + "login:" + user + "\n"
                    + "passcode:" + password + "\n"
                    + "heart-beat:0,0\n\n");

            String connected = readTextFrame(input);
            if (!connected.startsWith("CONNECTED")) {
                throw new IllegalStateException("CONNECT failed: " + connected);
            }
            System.out.println("STOMP session established");

            writeFrame(output, "SUBSCRIBE\n"
                    + "id:sub-1\n"
                    + "destination:" + DEST + "\n"
                    + "ack:client-individual\n\n");

            writeFrame(output, "SEND\n"
                    + "destination:" + DEST + "\n"
                    + "receipt:send-1\n"
                    + "content-type:text/plain\n\n"
                    + "message-for-stomp-lab");

            boolean messageSeen = false;
            boolean sendReceiptSeen = false;
            boolean ackReceiptSeen = false;
            while (!(messageSeen && sendReceiptSeen && ackReceiptSeen)) {
                String frame = readTextFrame(input);
                if (frame.startsWith("ERROR")) {
                    throw new IllegalStateException(frame);
                }
                if (frame.startsWith("MESSAGE")) {
                    String ackToken = header(frame, "ack");
                    if (ackToken == null) {
                        throw new IllegalStateException(
                                "Missing STOMP 1.2 MESSAGE ack header");
                    }
                    messageSeen = true;
                    String normalized = frame.replace("\r\n", "\n");
                    int bodyOffset = normalized.indexOf("\n\n");
                    if (bodyOffset < 0) {
                        throw new IllegalStateException("Malformed MESSAGE frame");
                    }
                    System.out.println("MESSAGE body: "
                            + normalized.substring(bodyOffset + 2));
                    writeFrame(output, "ACK\n"
                            + "id:" + ackToken + "\n"
                            + "receipt:ack-1\n\n");
                } else if (frame.startsWith("RECEIPT")) {
                    String id = header(frame, "receipt-id");
                    if ("send-1".equals(id)) {
                        sendReceiptSeen = true;
                    } else if ("ack-1".equals(id)) {
                        ackReceiptSeen = true;
                    }
                    System.out.println("RECEIPT: " + id);
                }
            }
            writeFrame(output, "DISCONNECT\n\n");
            System.out.println("SEND, MESSAGE, ACK confirmed");
        }
    }

    private static void writeFrame(OutputStream out, String frame)
            throws Exception {
        out.write(frame.getBytes(StandardCharsets.UTF_8));
        out.write(0); // STOMP NUL terminator.
        out.flush();
    }

    private static String readTextFrame(InputStream in) throws Exception {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        int c;
        do {
            c = in.read();
            if (c < 0) throw new EOFException("Connection closed");
        } while (c == '\n' || c == '\r'); // Skip leading heartbeat bytes.
        buffer.write(c);
        while ((c = in.read()) >= 0) {
            if (c == 0) {
                return buffer.toString(StandardCharsets.UTF_8);
            }
            buffer.write(c);
        }
        throw new EOFException("Incomplete STOMP frame");
    }

    private static String header(String frame, String key) {
        for (String line : frame.split("\n")) {
            if (line.isEmpty()) break;
            if (line.startsWith(key + ":")) {
                return line.substring(key.length() + 1).trim();
            }
        }
        return null;
    }

    private static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank() ? fallback : value;
    }
}
```

Run from the directory containing the file:

```bash
javac StompProbe.java
java StompProbe
```

Expected output prints `STOMP session established`, `MESSAGE body`, two `RECEIPT`s for send and ACK, and `SEND, MESSAGE, ACK confirmed`. The receive loop **makes no assumption about the order** of `MESSAGE` and `RECEIPT` frames, because the broker may dispatch messages and emit receipts on different schedules.

**Probe limitations:** this is a minimal parser for **text bodies containing no NUL bytes** so learners can clearly see the frames. It does not handle full `content-length` framing, header escaping, heartbeats, reconnects, or TLS; do not use it as a production STOMP client. For binary payloads or text containing `0x00` bytes, you must read the exact byte count given by `content-length` before consuming the trailing NUL frame terminator.

If you get `Connection refused`, check listener `61613`; if you receive an `ERROR` frame, check authentication, send/subscribe permissions, and destination conventions; if it times out, check the STOMP version, broker logs, and message routing.

## 8. Lab 2 — MQTT QoS, Retained, and Persistent Sessions

This lab uses **mosquitto-clients** (`mosquitto_pub`, `mosquitto_sub`) connecting to the MQTT listener `127.0.0.1:1883` on Classic or Artemis. Install the client package for your OS; this is only a test tool for the **MQTT protocol**, with no need to deploy a separate Mosquitto broker when testing ActiveMQ. Adjust user/password to match your lab broker.

### 8.1 MQTT QoS 1 and Topic Filters

Open Terminal A first:

```bash
mosquitto_sub -h 127.0.0.1 -p 1883 -u labuser -P labpass123 \
  -t 'lab/devices/+/state' -q 1 -v
```

Terminal B publishes a message:

```bash
mosquitto_pub -h 127.0.0.1 -p 1883 -u labuser -P labpass123 \
  -t 'lab/devices/sensor7/state' -q 1 -m 'ON'
```

Terminal A usually prints `lab/devices/sensor7/state ON`. This is an **MQTT pub/sub test** and does not automatically prove this topic maps to STOMP `/topic/lab.devices.sensor7.state`. To test cross-protocol routing, inspect the destinations/addresses created by the broker and design an explicit mapping test.

### 8.2 Retained Messages with a Late Subscriber

Publish a retained message:

```bash
mosquitto_pub -h 127.0.0.1 -p 1883 -u labuser -P labpass123 \
  -t 'lab/devices/sensor7/state' -q 1 -r -m 'READY'
```

After the producer finishes, start a **new** subscriber:

```bash
mosquitto_sub -h 127.0.0.1 -p 1883 -u labuser -P labpass123 \
  -t 'lab/devices/sensor7/state' -q 1 -v -C 1
```

In a broker setup supporting retained storage as expected, the new subscriber can immediately receive `READY` even though it was not online during publishing. `-r` sets the retained flag on the publisher, `-C 1` exits after one message, and `-v` prints the topic alongside the payload.

To **clear the retained value on your lab topic only**:

```bash
mosquitto_pub -h 127.0.0.1 -p 1883 -u labuser -P labpass123 \
  -t 'lab/devices/sensor7/state' -q 1 -r -n
```

`-n` sends an empty payload. Only run this clear command on lab topics you own. If the broker does not behave as expected, check ActiveMQ's version/retained support, authorization, topic mapping, and persistence state rather than blaming the CLI immediately.

### 8.3 Persistent Sessions Across Disconnects in MQTT 3.1.1

Set a stable client ID and subscribe with **Clean Session false** via the mosquitto `-c` flag:

```bash
mosquitto_sub -h 127.0.0.1 -p 1883 -u labuser -P labpass123 \
  -c -i lab-stable-subscriber-7 -q 1 -t 'lab/offline/jobs/#' -v
```

After receiving SUBACK and confirming the subscription exists, stop the client command. While the client is offline, send QoS 1 messages:

```bash
mosquitto_pub -h 127.0.0.1 -p 1883 -u labuser -P labpass123 \
  -t 'lab/offline/jobs/a' -q 1 -m 'job-A'
```

Reconnect with the **exact same `-c -i lab-stable-subscriber-7`** and topic filter. If the broker still holds the session/subscription and the message was not expired/evicted by policy, the client can receive messages sent while offline. Results depend on persistence, QoS, broker limits, and how the tool handles `SUBSCRIBE` upon reconnect; this is a **session-state test**, not a retained-message test. Never run two clients with the same ID concurrently.

### 8.4 Java MQTT Publisher with Eclipse Paho

If a Java application needs to speak MQTT directly, use an **MQTT client library** instead of `javax.jms`/`jakarta.jms`. Example Gradle dependency for MQTT 3.1.1:

```groovy
dependencies {
    implementation 'org.eclipse.paho:org.eclipse.paho.client.mqttv3:1.2.5'
}
```

A simple Java main method publishing a QoS 1 retained status:

```java
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import org.eclipse.paho.client.mqttv3.MqttClient;
import org.eclipse.paho.client.mqttv3.MqttConnectOptions;
import org.eclipse.paho.client.mqttv3.MqttMessage;

public final class MqttStatusPublisher {
    public static void main(String[] args) throws Exception {
        String clientId = "lab-pub-" + UUID.randomUUID();
        MqttClient client = new MqttClient(
                "tcp://127.0.0.1:1883", clientId);
        MqttConnectOptions options = new MqttConnectOptions();
        options.setCleanSession(true);
        options.setUserName("labuser");
        options.setPassword("labpass123".toCharArray());
        try {
            client.connect(options);
            MqttMessage message = new MqttMessage(
                    "READY".getBytes(StandardCharsets.UTF_8));
            message.setQos(1);
            message.setRetained(true);
            client.publish("lab/devices/sensor7/state", message);
        } finally {
            if (client.isConnected()) {
                client.disconnect();
            }
            client.close();
        }
    }
}
```

This code uses **lab** credentials for easy alignment with the CLI examples. In production, load secrets securely and enable TLS; manage reconnects, publish completion, timeouts, and client IDs over the application lifecycle. Library versions are illustrative and must be reviewed for compatibility and security before deployment.

## 9. Cross-Protocol Integration Testing: What Must Be Proven?

To evaluate a broker or bridge before connecting real systems, build a **test matrix** recording the ActiveMQ Classic/Artemis version, STOMP/MQTT versions, listener addresses, converter settings, destination mappings, and message properties.

| Test | Experiment | Result to Record |
|---|---|---|
| P1 — STOMP basic | STOMP `SEND` to Classic `/queue/lab.protocol.orders`; STOMP `SUBSCRIBE` to the same queue. | Do `MESSAGE` frames, ACK tokens, and receipts work per STOMP 1.2? |
| P2 — MQTT basic | MQTT `PUBLISH` `lab/devices/sensor7/state`; subscribe filter `lab/devices/+/state`. | Do topic/filter matching, QoS, byte payloads, and metadata appear? |
| P3 — MQTT → JMS/STOMP | Send payload with `eventId` via MQTT, receive via another consumer if the broker supports mapping. | Which destination does the message reach? What are body type, encoding, headers, delivery mode, and duplicates? |
| P4 — STOMP/JMS → MQTT | Send message to a destination mapped to an MQTT topic. | Does it reach MQTT subscribers? How is QoS chosen? Is retained preserved? |
| P5 — ACK vs. QoS | Kill STOMP consumer before ACK, or drop MQTT QoS 1 PUBACK. | Where can messages be redelivered? Is `eventId` preserved across retries? |
| P6 — offline semantics | Disconnect MQTT persistent subscriber, durable JMS subscriber, and non-durable STOMP subscriber. | For whom does the broker retain state/backlog, and under what policy? |
| P7 — retained | MQTT retained publish, new subscribe; compare with new STOMP/JMS subscribers. | Does retained appear across the other protocol? If so, does mapping survive restarts? |
| P8 — TTL/priority | Send from JMS with expiration/priority, receive via MQTT/STOMP. | Which fields are kept, lost, or altered by the converter? |
| P9 — wildcards and ACL | Subscribe broad filter like `lab/#`; compare against topic/queue permissions. | Does the broker enforce permissions accurately on mapped destinations/addresses? |
| P10 — load/failover | Drop network or restart broker with in-flight QoS 1/2, STOMP ACKs, and backlog. | How are duplicates, loss, delay, reordering, session recovery, and source of truth handled? |

**Do not treat P3/P4 as mandatory passes at all costs.** Some protocol/destination pairs lack automatic conversion or require specialized bridge configuration. A completely valid conclusion can be "direct mapping unsupported; use a controlled conversion adapter."

### 9.1 An Explicit Integration Contract Is Safer Than Assuming Auto-Conversion

For an IoT pipeline requiring business processing via JMS:

```mermaid
flowchart LR
    M["MQTT device<br/>PUBLISH JSON"] --> B[("MQTT listener / broker")]
    B --> A["Adapter: validate schema,<br/>normalize topic, eventId"]
    A --> Q[("JMS queue<br/>business.jobs")]
    Q --> W["Java worker<br/>transaction + idempotency"]
    W --> DB[("Database")]
```

The adapter holds clear responsibilities: validating topic filters and permissions, decoding payloads, attaching `eventId` and `schemaVersion`, selecting the target queue, and handling duplicates, retries, DLQ, and latency metrics. When producers only fire-and-forget, determine when the adapter ACKs the MQTT hop, how messages are protected between **MQTT receive** and **JMS queue enqueue**, and how crashes of the broker/adapter recover. Without a cross-hop atomic transaction, use outbox/inbox, idempotency, and explicit at-least-once contracts rather than claiming exactly-once.

## 10. Security and Operations When Exposing Multiple Protocol Listeners

STOMP and MQTT add extra **connection surfaces** to a broker. A new listener can introduce vulnerabilities if previously only internal JMS clients had access:

1. **Transport security:** plaintext TCP `61613` and `1883` are only suitable for trusted lab networks. Production requires TLS and server verification, and mutual TLS when environments demand it. MQTT over TLS commonly uses port `8883` by convention, though actual ports are determined by broker config.
2. **Authentication/authorization:** authenticate users/devices and authorize post-conversion destinations/addresses. Test broad wildcard subscribe permissions, not just single-topic publish rights.
3. **Resource limits:** cap connection counts, frame/message sizes, session backlogs, queue/address memory, timeouts, and reconnect rates; long-lived MQTT sessions or slow STOMP subscribers can create heavy pressure.
4. **Observability:** log client ID/user, protocol, listener, mapped destination, `eventId`, publish/consume latency, unacked/in-flight counts, redelivery/DLQ, and retained/session counts when exposed by broker metrics.
5. **Upgrades/migrations:** when changing Classic/Artemis versions or moving MQTT 3.1.1 → MQTT 5, re-run the P1–P10 matrix because property, wildcard, routing, and persistence behavior can change.

**Avoid conflating security identities:** MQTT `Client Identifier` identifies a session, not an authorized user; STOMP `login` provides authentication credentials, not automatic durable subscription identity; JMS `clientID` governs subscription/lifecycle. Verify how the broker binds these identities to security roles.

### 10.1 Commonly Misdiagnosed Symptoms

| Symptom | Where to Verify |
|---|---|
| TCP connects, but STOMP never receives `CONNECTED` | Check STOMP version, `host`, credentials, frame NUL terminator, broker logs, and TLS/plaintext match. |
| MQTT `CONNECT` succeeds, but publishes are not received | Check topic name/filter, QoS, subscription state, ACLs, retained flag, and broker mapping. |
| STOMP message enters a queue, yet MQTT subscriber gets nothing | Verify an MQTT topic is **not a JMS queue**; check converter/routing and whether an adapter or shared subscription is needed. |
| MQTT QoS 1 message processed twice in database | Add `eventId` and business idempotency; check retries, hop ACKs, and DB commit timing. |
| MQTT retained visible in MQTT, missing for new STOMP subscriber | Likely a retained mapping limit; do not assume STOMP shares retained semantics. |
| Changing client ID "loses" MQTT offline backlog | Persistent session is tied to the old ID; check Clean Session and session store before assuming broker data loss. |
| STOMP consumer ACKs using `message-id` and broker errors | STOMP 1.2 uses `ACK id` from `MESSAGE ack`; check negotiated version. |
| Broker runs out of memory after thousands of devices disconnect | Check persistent sessions/subscription backlogs, in-flight counts, quotas, expiry, reconnect storms, and producer flow control. |

## 11. Protocol Selection Rules by Requirement

| Scenario | Candidate Choice | What Must Be Verified |
|---|---|---|
| Sensors sending small telemetry over flaky networks | MQTT QoS 0/1 based on loss vs. duplicate tolerance | Sessions, retained/Will, device auth, quotas, and idempotency. |
| Dashboard needing latest device state | MQTT retained per topic or a snapshot service | Retained store and timestamps/versions to prevent stale state. |
| Multi-language apps wanting human-readable text messaging | STOMP | Headers, broker-specific destinations, receipts, ACKs, and TLS. |
| Multiple workers processing **each job once in business terms** | JMS/STOMP queue + idempotent workers | Queue routing, transactions/ACKs, redelivery, DLQ. |
| Java consumer needing local JMS transactions and typed properties | Classic/Artemis matching JMS client | `javax.jms`/`jakarta.jms` namespace, provider behavior. |
| Turning MQTT events into business jobs | Contracted adapter + queue | Topic mapping, payload, event ID, ACK boundaries, retries, crash consistency. |
| Long retention with replay by offset/timestamp | Suitable event store/log or database | Durability, retention, canonical data format, and access protocol. |

Do not choose a protocol just because "the broker supports it." Choose based on **client capabilities**, **required guarantees**, and **what the broker genuinely delivers**, then verify on the exact version and topology you will operate.

## 12. Self-Check Questions and Exercises

1. A STOMP consumer sends `ACK id=...`, while the upstream MQTT publisher earlier received `PUBACK`. What do these two ACKs prove, and what still remains unconfirmed regarding the database write?
2. Why do two MQTT 3.1.1 clients subscribing to the same `factory/#` filter not automatically act as two competing consumers on a JMS queue?
3. An MQTT retained message holds `ON`. Later, a STOMP producer sends `OFF` to a destination with a "similar-looking" name. Is that sufficient reason to assume the retained value changed to `OFF`?
4. Compare `ack:client` and `ack:client-individual` in STOMP 1.2; why should you not ACK using `message-id`?
5. An MQTT client reconnects with a new client ID and `cleanSession=false`. Will it automatically pick up the backlog of the old client ID?
6. Give a scenario where MQTT QoS 2 still results in **two business side effects** in a downstream system lacking idempotency.
7. What would you test before accepting a mapping from `factory/line1/temperature` (MQTT) to a JMS Topic or STOMP destination?
8. Why is merely opening TCP 61613/1883 insufficient to declare a production integration ready?

**Conclusion:** STOMP and MQTT deliver messages to ActiveMQ using two distinct packet/frame models. **STOMP ACK/NACK, receipts, and transactions**; **MQTT QoS, persistent sessions, retained messages, and Will**; and **JMS acknowledgments/transactions** are not interchangeable concepts with different names. With ActiveMQ Classic or Artemis, you must verify exact destination/address mappings, subscription lifecycles, retention policies, and which metadata survives translation. A reliable integration rests on **tested contracts**, **event IDs/idempotency**, **boundary-aware ACKs**, and **hop-by-hop observability**, not merely on two clients connecting to the same broker.
