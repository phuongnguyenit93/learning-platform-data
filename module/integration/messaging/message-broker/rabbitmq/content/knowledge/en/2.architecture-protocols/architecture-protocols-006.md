# AMQP Methods, Frames, and Client–Broker Exchange Cycles

> **Chapter:** Architecture and Protocols  
> **Scope:** RabbitMQ when using **AMQP 0-9-1** over TCP/TLS, especially with the Java client (`com.rabbitmq:amqp-client`) or Spring AMQP (`RabbitTemplate`, `@RabbitListener`). This lesson explains **protocol methods**, **wire frames**, **channels**, **connections**, **content headers/bodies**, **heartbeats**, and the exchange sequence from handshake through confirmation, processing, and connection closing.
>
> **Distinguish immediately:** AMQP **0-9-1** and AMQP **1.0** are two protocols with different frame models, sessions/links, and semantics. This lesson covers **AMQP 0-9-1**, and you should not apply AMQP 1.0's link/delivery model to RabbitMQ Java Client 5.x or Spring `RabbitTemplate`.

## 1. Opening Scenario: What Does a `basicPublish` Call Actually Do?

A Java application calls:

```java
channel.basicPublish(
        "orders.events",
        "orders.created",
        true,
        properties,
        payload);
```

One might mistakenly picture this as “one TCP packet containing a message” followed immediately by RabbitMQ replying “OK”. In reality:

1. Earlier, the application already **opened a TCP socket**, optionally set up TLS, completed the **AMQP connection handshake**, and opened a **channel**.
2. The Java client encodes the **`basic.publish` method** into a **method frame** on that channel.
3. Because `basic.publish` is content-bearing, the client next sends a **content header frame** containing the body size and properties, followed by **one or more content body frames**.
4. The broker receives the frames per protocol, routing through exchanges/bindings to matching target queues if any exist.
5. `basic.publish` itself **has no** `basic.publish-ok` response. If the channel enabled publisher confirms, the broker sends **`basic.ack`/`basic.nack`** for the publish sequence; if `mandatory=true` and unroutable, the broker sends **`basic.return` along with the content**.
6. When a consumer receives the message, the broker sends **`basic.deliver` + content header + body** over the **consumer's channel**. The consumer processes it and may then send **`basic.ack`** with the corresponding delivery tag.
7. **Publisher confirm** and **consumer acknowledgement** are two signals at **opposite ends of the pipeline**. Neither signal by itself proves the business database committed.

Therefore, to diagnose a message that was “sent but never processed”, you must identify **which frame/method passed where**, not merely check whether a Java call returned.

### Learning Objectives

After this lesson, learners will be able to:

1. Define AMQP 0-9-1 methods, classes, frames, connections, and channels.
2. Sketch the structure of a frame and read frame type, channel ID, payload size, and frame-end.
3. Distinguish method frames, content header frames, content body frames, and heartbeat frames.
4. Describe the sequence `Connection.Start → Start-Ok → Tune → Tune-Ok → Open → Open-Ok`.
5. Explain why channel multiplexing differs from TCP connections and why delivery tags belong to a channel.
6. Describe exchange/queue/binding declarations and their corresponding `*-ok` methods.
7. Interpret publish/return/confirm sequences across routable and unroutable cases.
8. Interpret `basic.consume`/`deliver`/`ack`/`nack`, prefetch, redelivery, and flow control.
9. Distinguish heartbeats, TCP keepalive, application health checks, and `connection.blocked`.
10. Read `channel.close` and `connection.close` errors without confusing them with TCP connection refused.
11. Map Java Client/Spring AMQP APIs to wire method frames.
12. Use tracing, metrics, and diagnostic commands safely without exposing payloads or secrets.

## 2. Four Layers Viewing the Same Wire

```mermaid
flowchart LR
    A["Java / Spring business code"] --> B["RabbitMQ Java Client"]
    B --> C["AMQP 0-9-1 methods + frames"]
    C --> D["TCP socket, optionally TLS"]
    D --> E["RabbitMQ broker"]
    E --> X["Exchange / routing"]
    X --> Q["Queue"]
    Q --> F["Consumer channel"]
    F --> G["Business transaction / ACK"]
```

| Layer | Visible Objects | Examples |
| --- | --- | --- |
| **Application** | Orders, message DTOs, error handlers | `orderService.create()`, `@RabbitListener` |
| **Client library** | `ConnectionFactory`, `Connection`, `Channel`, listener callbacks | `channel.basicPublish(...)` |
| **AMQP 0-9-1** | Class/method, content header/body, delivery tag, channel ID | `basic.publish`, `basic.ack`, `queue.declare-ok` |
| **TCP/TLS** | Byte streams, TCP sockets, TLS records | `host:5672`, `host:5671` |

There is no mandatory 1:1 mapping between:

- One Java method and one AMQP frame; a Java API call may emit multiple methods/frames or handle asynchronous callbacks.
- One message and one TCP packet; a large message can split across multiple body frames, and TCP further segments or coalesces bytes by MTU and socket buffers.
- One AMQP frame and one TLS record; TLS has its own buffering and fragmentation.
- One consumer ACK and one publisher confirm; both can carry the method name `basic.ack`, yet they use **different delivery tags and directions**.

### Precise Terminology

- **Message**: payload + metadata/properties published and routed to queues/consumers.
- **Method**: a protocol command or signal, such as `queue.declare` or `basic.publish`.
- **Frame**: an AMQP encapsulation unit transported over the TCP byte stream.
- **Channel**: a logical protocol session multiplexed inside an AMQP connection.
- **Connection**: an AMQP session running over a TCP socket after negotiation and authentication.
- **Exchange**: where the broker accepts published messages to route via bindings.
- **Queue**: where the broker retains and delivers messages per queue type and policy.
- **Delivery**: a single attempt by the broker to deliver a message to a consumer; may repeat for the same logical message.

## 3. Distinguishing AMQP 0-9-1 from AMQP 1.0 and Other Protocols

| Technology | Wire Protocol | Mental Model to Keep |
| --- | --- | --- |
| RabbitMQ AMQP 0-9-1 Java Client (`amqp-client` 5.x) | AMQP **0-9-1** | Connection → channels; exchanges/queues/bindings; `basic.*` methods |
| Spring `RabbitTemplate`, standard Spring `@RabbitListener` | AMQP **0-9-1** | Built atop Java client; listener container manages channels/ACK |
| RabbitMQ AMQP 1.0 Java Client | AMQP **1.0** | Distinct connection/session/link and settlement/transfer model |
| RabbitMQ Streams Java Client | **Stream protocol** | Streams, offsets, distinct publish confirms and tracking |
| RabbitMQ MQTT/STOMP plugins | MQTT/STOMP | Protocol-specific frames/packets and QoS/ACK |
| Management UI/API | HTTP/HTTPS | Administration/metrics, **not AMQP 0-9-1** |

Even though all of these can connect to the same RabbitMQ broker, **do not** apply AMQP 0-9-1 wire layouts or methods to interpret AMQP 1.0, Streams, MQTT, or STOMP.

**Numeric scope:** Class IDs, method IDs, and frame types in this lesson belong to AMQP 0-9-1 and RabbitMQ extensions; consult separate documentation when using other protocols.

## 4. Connection, Channel, TCP: Three Distinct Levels

```mermaid
flowchart TB
    APP[Application process] --> TCP["One TCP socket, optional TLS"]
    TCP --> CONN["One AMQP connection"]
    CONN --> CH1["Channel 1: publish"]
    CONN --> CH2["Channel 2: consume"]
    CONN --> CH3["Channel 3: admin / declare"]
    CH1 --> BROKER[RabbitMQ node]
    CH2 --> BROKER
    CH3 --> BROKER
```

One AMQP 0-9-1 **connection** normally uses one TCP connection. Inside it, multiple numbered **channels** are multiplexed onto the same byte stream.

### Why Not Open a TCP Socket for Every Message?

Opening TCP/TLS/auth per publish creates heavy overhead. Keeping connections alive and using channels appropriately reduces handshakes, lowers socket counts, and manages broker resources efficiently.

### Why Not Cram Every Operation onto One Shared Channel Either?

- Channels are protocol sessions with independent state, delivery tags, and publisher confirm sequences.
- A `PRECONDITION_FAILED` error typically closes the **channel**, without necessarily closing the TCP connection.
- A Java client `Channel` **should not be shared for concurrent publishing across threads**; interleaved publishing sequences can corrupt framing and cause protocol errors.
- Spring AMQP listener containers manage channel lifecycles; do not pull a channel from a listener and pass it to another thread to ACK.
- Channels and connections still consume broker and client memory. Do not spawn tens of thousands of channels just because they are “cheaper than TCP”.

**Rule:** use framework-supported connection pooling/caching and scope channels cleanly to workloads/thread ownership; measure actual channel counts and broker limits.

## 5. Why Do Protocol-Level Methods Exist?

A method specifies an **action** or **event** between client and broker. In AMQP 0-9-1, methods belong to a protocol **class**, such as `Connection`, `Channel`, `Exchange`, `Queue`, or `Basic`.

| Method | Typical Direction | Purpose |
| --- | --- | --- |
| `connection.start` | Broker → client | Greets client and advertises auth mechanisms/locales |
| `connection.start-ok` | Client → broker | Selects auth mechanism, sends response, locale |
| `connection.tune` / `tune-ok` | Broker → client / client → broker | Negotiates channel/frame/heartbeat limits |
| `connection.open` / `open-ok` | Client → broker / broker → client | Opens a virtual host |
| `channel.open` / `open-ok` | Client → broker / broker → client | Opens a logical channel |
| `exchange.declare` / `declare-ok` | Client → broker / broker → client | Declares an exchange |
| `queue.declare` / `declare-ok` | Client → broker / broker → client | Declares a queue |
| `queue.bind` / `bind-ok` | Client → broker / broker → client | Creates a binding |
| `basic.qos` / `qos-ok` | Client → broker / broker → client | Configures prefetch limit |
| `basic.consume` / `consume-ok` | Client → broker / broker → client | Registers a consumer |
| `basic.publish` | Client → broker | Publishes a message to an exchange |
| `basic.deliver` | Broker → client | Sends a delivery to a consumer |
| `basic.ack` | Either direction in different contexts | Publisher confirm ACK **or** consumer delivery ACK |
| `basic.nack` | Either direction when supported | Publisher NACK or consumer NACK |
| `basic.reject` | Client → broker | Rejects a single delivery |
| `basic.return` | Broker → publisher | Returns an unroutable message when `mandatory` |
| `channel.close` / `close-ok` | Bidirectional | Closes a channel |
| `connection.close` / `close-ok` | Bidirectional | Closes an AMQP connection |

**A method is not a JVM method.** The Java call `channel.basicPublish(...)` is a library invocation; `basic.publish` is the protocol entity encoded onto the wire per specification.

## 6. Class IDs and Method IDs Inside Frames

AMQP 0-9-1 uses a **class ID** and **method ID** to identify methods on the wire. Examples:

| Protocol Class | Class ID (decimal) | Representative Method IDs |
| --- | ---: | --- |
| Connection | 10 | `start=10`, `start-ok=11`, `tune=30`, `tune-ok=31`, `open=40`, `open-ok=41` |
| Channel | 20 | `open=10`, `open-ok=11`, `close=40`, `close-ok=41` |
| Exchange | 40 | `declare=10`, `declare-ok=11` |
| Queue | 50 | `declare=10`, `declare-ok=11`, `bind=20`, `bind-ok=21` |
| Basic | 60 | `qos=10`, `consume=20`, `publish=40`, `return=50`, `deliver=60`, `ack=80` |
| Tx | 90 | `select=10`, `commit=20`, `rollback=30` |
| Confirm (RabbitMQ extension) | 85 | `select=10`, `select-ok=11` |

In a **method frame** payload, the first two octets are the class ID, the next two octets are the method ID (in network byte order), followed by the method arguments.

```text
Method frame payload for basic.publish:
  class-id    = 60  (0x003c)
  method-id   = 40  (0x0028)
  arguments   = ticket, exchange, routing-key, mandatory, immediate...
```

**Do not confuse method IDs with channel IDs:** the channel ID belongs to the **frame header** and identifies the logical session; class/method IDs belong to the **method frame payload** and identify the action.

### Note on Extensions

RabbitMQ supports `confirm.select` and `basic.nack` as major AMQP 0-9-1 extensions. On other brokers, verify supported capabilities. The `immediate` field on `basic.publish` in AMQP 0-9-1 is not supported by RabbitMQ as an application feature; always use `immediate=false` via the appropriate Java API.

## 7. Structure of an AMQP 0-9-1 Frame

A frame on the wire has a fixed 7-octet header, a variable-length payload, and a 1-byte end marker:

```text
+----------+------------+-------------------+----------------------+-----------+
| Type     | Channel    | Size              | Payload              | Frame-end |
| 1 byte   | 2 bytes    | 4 bytes           | N bytes              | 1 byte    |
+----------+------------+-------------------+----------------------+-----------+
    0         1–2           3–6                  7…(7+N-1)          7+N

frame-end = 0xCE (206 decimal)
total bytes = 7 + N + 1 = N + 8
```

| Field | Meaning |
| --- | --- |
| `type` | Frame type: method, content header, content body, or heartbeat |
| `channel` | Channel number (16-bit), enabling multiplexing of multiple sessions |
| `size` | Number of **payload octets**, excluding the 7-byte header and 1-byte frame-end |
| `payload` | Data specific to the frame type |
| `frame-end` | Fixed marker `0xCE` |

**Big-endian/network byte order** is used for integer fields in the wire protocol. One AMQP frame may span multiple TCP segments, or multiple frames may share a single TCP segment. When TLS is enabled, the wire bytes are wrapped in TLS records, so plaintext TCP captures cannot inspect AMQP fields directly.

### Illustrative Frame View

```text
type = 1                 # method frame
channel = 1              # app channel
size = 5                 # illustrative example, not an actual basic.publish
payload = <method bytes>
frame-end = 0xCE
```

Do not assume `size=5` is the real length of `basic.publish`; the method carries arguments whose length depends on the exchange and routing key.

## 8. Four Frame Types to Remember

| Type ID | Name | Function | Can Contain Message Body? |
| ---: | --- | --- | --- |
| **1** | Method frame | Carries protocol commands/events such as `basic.publish` | **No** message body payload |
| **2** | Content header frame | Class, body size, property flags/properties | **No** body bytes |
| **3** | Content body frame | A byte chunk of the message body | **Yes** |
| **8** | Heartbeat frame | Maintains connection liveness/heartbeat | No |

**A content-bearing message** always travels through **at least** a method frame and a content header frame; with a non-empty body, one or more body frames follow. Not every method carries content: `queue.declare` or `basic.ack` normally needs only a single **method frame**.

### Difference Between “Method” and “Content”

- `basic.publish` tells the broker to publish to an exchange using a routing key and `mandatory` flag.
- The content header that follows describes **body size** and metadata/properties (`content-type`, `delivery-mode`, `headers`, etc.).
- Content body frames carry the bytes of the JSON/Protobuf/binary payload.
- `basic.ack` is a standalone method frame with **no content header or body**.

## 9. Content Header: Which Fields Live Here?

An AMQP 0-9-1 content header carries:

```text
content class ID (e.g. Basic = 60)
weight (normally 0)
body size (64-bit unsigned integer)
property flags
properties present according to flags:
  content-type, content-encoding, headers, delivery-mode,
  priority, correlation-id, reply-to, expiration, message-id,
  timestamp, type, user-id, app-id, ...
```

**Properties are not method arguments.** Example:

```text
Method basic.publish:
  exchange      = "orders.events"
  routing-key   = "orders.created"
  mandatory     = true

Content properties:
  delivery_mode = 2
  content_type  = "application/json"
  message_id    = "evt-a79..."
  headers       = {"schemaVersion": 1}

Content body:
  {"orderId":"ord-42","amount":120000}
```

### Commonly Misunderstood Properties

| Property | Purpose | Limitation |
| --- | --- | --- |
| `delivery_mode=2` | Marks message persistent | Needs durable queues and confirms for desired guarantees; does not replace HA/backups |
| `content_type` | Hints how to decode the body | Broker does not understand business JSON schemas |
| `message_id` | Application-assigned ID | RabbitMQ does not deduplicate all messages by this ID automatically |
| `correlation_id` | Matches request/reply or traces | Does not create exactly-once transactions on its own |
| `reply_to` | Reply address/queue | Requires a reply consumer and timeout/correlation handling |
| `expiration` | Message TTL, encoded as a millisecond string per protocol | Messages may expire without being processed |
| `headers` | Application or middleware metadata | Size/type limits apply; never put secrets in headers |
| `priority` | Priority per queue type/config support | Does not guarantee strict fairness |

**The header's body size is in bytes** of the body, not the number of frame chunks. A body can span multiple frames, while the header records the total byte length.

## 10. Content Bodies Can Split Across Multiple Frames

Suppose an application publishes a 260 KiB JSON or binary body. The negotiated `frame-max` may be smaller than the message, forcing the client to split the body into multiple content body frames.

```text
basic.publish METHOD [channel 3]
  ↓
CONTENT HEADER [channel 3, body size = 266,240 bytes]
  ↓
CONTENT BODY frame #1 [channel 3, chunk bytes]
  ↓
CONTENT BODY frame #2 [channel 3, chunk bytes]
  ↓
CONTENT BODY frame #3 [channel 3, remaining bytes]
```

For example, **if** the negotiated `frame-max` is **131072 bytes including 8 bytes of frame overhead**, each body frame carries at most **131064 payload bytes** under that limit. For 266240 bytes, at least three body frames are required. This calculation is **illustrative**; actual limits depend on negotiated settings and client/broker implementations.

### Three Consequences

1. **One AMQP message is not one AMQP body frame**; large bodies are chunked across frames.
2. **One body frame is not one TCP packet**; TCP splits or coalesces bytes per network conditions.
3. **Increasing `frame-max` does not grant unlimited throughput**: network, disk, CPU, heap, serialization, queue type, confirms, and broker memory alarms still apply.

### Content Sequencing on the Same Channel

AMQP 0-9-1 requires content frames to immediately follow their content-bearing method in order on the channel. If multiple threads try to publish concurrently on **one Java `Channel`** without synchronization, interleaving can prevent the broker from associating bodies with methods, causing protocol errors or corrupted messages. The fix is per-thread channel ownership or framework concurrency mechanisms—**not disabling publisher confirms**.

## 11. Heartbeat Frames: Not Business Messages

Heartbeat frames (type **8**) check the liveness of a **connection** when heartbeats have been negotiated. Heartbeat frames use **channel 0** and carry no message content.

```text
TCP connection established
    |
AMQP connection.tune / tune-ok agree heartbeat interval
    |
Normal AMQP frames flowing can count as activity
    |
When idle, client/broker exchange heartbeat frames
    |
No traffic for negotiated timeout window
    -> peer may conclude connection lost; close/recover
```

### What Heartbeats Help With

- Detecting dead connections before the TCP socket reports an error.
- Keeping network proxies/load balancers from closing idle connections.
- Helping client libraries detect when to reconnect.

### What Heartbeats Do Not Help With

- Do not detect a queue losing quorum while the AMQP connection stays alive.
- Do not prove a publisher confirm or consumer DB commit.
- Do not replace TCP connect timeouts, TLS handshake timeouts, or HTTP health checks.
- Do not fix a firewall blocking the TCP port before handshake.
- Should not be set aggressively low, which causes false positives during JVM GC pauses or brief network congestion.

In RabbitMQ, heartbeats are negotiated between client and server; exact timing depends on client implementation and RabbitMQ version. **Do not assume heartbeats are always sent strictly once per second.**

## 12. Client Main Path: From Socket to `connection.open-ok`

An AMQP 0-9-1 connection begins with an **8-byte protocol header** before any method frames:

```text
ASCII:  "AMQP" + 0x00 + 0x00 + 0x09 + 0x01
Hex:    41 4D 51 50 00 00 09 01
Meaning: AMQP protocol header for 0-9-1
```

After the header, broker and client exchange:

```mermaid
sequenceDiagram
    participant C as AMQP client
    participant B as RabbitMQ broker
    C->>B: TCP connect (optionally TLS first)
    C->>B: Protocol header AMQP 0-9-1 (8 bytes)
    B-->>C: connection.start (mechanisms, server-properties)
    C->>B: connection.start-ok (auth mechanism, response, locale)
    B-->>C: connection.tune (channel-max, frame-max, heartbeat)
    C->>B: connection.tune-ok (negotiated limits)
    C->>B: connection.open (virtual-host)
    B-->>C: connection.open-ok
    Note over C,B: AMQP connection established, now channels can be opened
```

### Steps to Understand

| Step | Meaning | Common Errors |
| --- | --- | --- |
| TCP connect | Socket to IP:port | DNS, `ECONNREFUSED`, timeout |
| Optional TLS | Encrypted channel before AMQP | CA/SAN/cipher/protocol mismatch |
| AMQP protocol header | Selects protocol version | Wrong port (HTTP/AMQP 1.0/stream) |
| `connection.start` | Broker advertises auth mechanisms/server properties | Client does not understand/support auth |
| `connection.start-ok` | Client sends auth response | Wrong username/password/mechanism |
| `connection.tune`/`tune-ok` | Negotiates limits/heartbeat | Incompatible values |
| `connection.open` | Requests virtual host | Missing vhost or permission denied |
| `connection.open-ok` | Broker accepts vhost | AMQP connection ready to open channels |

**Receiving `connection.open-ok` only proves the AMQP connection handshake succeeded**; it does not prove any exchange/queue exists or that the business flow is ready.

## 13. `channel 0` and the Meaning of Negotiated Limits

In AMQP 0-9-1, **connection-level methods** and heartbeats use **channel 0**. Application channels are normally numbered **1, 2, 3…** within the connection scope.

In `connection.tune`, the broker proposes three key values:

| Parameter | Meaning | Operational Impact |
| --- | --- | --- |
| `channel-max` | Limit on channel IDs/multiplex width per connection | Too many channels can hit the limit or consume substantial broker resources |
| `frame-max` | Maximum negotiated AMQP frame size | Larger bodies must split across multiple content body frames |
| `heartbeat` | Heartbeat interval/timeout per protocol/client mechanism | Must balance failure detection speed against false positives |

**`connection.tune-ok` is a negotiated outcome**, not necessarily a blind echo of broker defaults. The Java client can propose limits via `ConnectionFactory` before `newConnection()`.

### `channel-max` Is Not Consumer Prefetch

`channel-max` limits the number of **channels** on a connection; `basic.qos(prefetch-count)` limits **unacknowledged deliveries** for a consumer/channel per RabbitMQ's rules. They are completely unrelated parameters.

### `frame-max` Is Not Maximum Message Size

`frame-max` limits each individual **frame**; a content body can span multiple frames. The broker may enforce a separate **maximum message size** independently of `frame-max`. Raising `frame-max` will not let you exceed a broker message-size limit.

### Should `heartbeat = 0` Be Used?

Some configurations allow `heartbeat = 0` to disable heartbeats under negotiation rules, yet **you should not use it to mask timeouts or network issues**. Across networks with LB/proxy idle timeouts, disabling heartbeats removes fast dead-connection detection.

## 14. Once Connected, `channel.open` Is Still Needed

The client can open logical channels after `connection.open-ok`:

```mermaid
sequenceDiagram
    participant C as Java client
    participant B as RabbitMQ
    Note over C,B: Existing AMQP connection on TCP/TLS
    C->>B: channel.open (channel 1)
    B-->>C: channel.open-ok (channel 1)
    C->>B: channel.open (channel 2)
    B-->>C: channel.open-ok (channel 2)
    Note over C,B: Channel 1 publishes, channel 2 consumes
    C->>B: exchange.declare (channel 1)
    B-->>C: exchange.declare-ok (channel 1)
    C->>B: basic.consume (channel 2)
    B-->>C: basic.consume-ok (channel 2)
```

Every frame carries a **channel ID**. The broker knows `queue.declare` frames belong to channel 1 and `basic.deliver` frames belong to channel 2 even when their bytes interleave on the same TCP socket.

### Classifying Errors by Scope

- Invalid queue declaration arguments can trigger **`channel.close`** (e.g., `PRECONDITION_FAILED`), while the connection stays alive and other channels keep running.
- Authentication or virtual host errors during **connection negotiation** prevent the **connection from opening**.
- Network/TLS failures close the socket, taking down **every channel** on that connection.
- When a channel closes, unacknowledged consumer deliveries on that channel become eligible for redelivery per queue semantics/type.
- Java client automatic recovery can reopen connections/channels and consumers, yet it **cannot “turn back time”** for unconfirmed publishes. The application/outbox remains responsible for retries and idempotency.

## 15. Method Categories: Request–Response vs. Asynchronous

Not every method has an immediate synchronous response:

| Exchange Pattern | Example | Meaning |
| --- | --- | --- |
| **Synchronous request/ok** | `channel.open → open-ok` | Client waits for broker to confirm channel creation |
| **Synchronous request/ok** | `queue.declare → declare-ok` | Broker confirms declaration or returns error |
| **Synchronous request/ok** | `queue.bind → bind-ok` | Broker confirms binding |
| **Asynchronous command** | `basic.publish` | There is no `basic.publish-ok` method |
| **Asynchronous delivery** | `basic.deliver` | Broker pushes a message to a consumer |
| **Asynchronous acknowledge** | `basic.ack` | One-way; there is no `basic.ack-ok` |
| **Asynchronous return** | `basic.return` | Broker returns an unroutable message when `mandatory` |
| **Protocol error** | `channel.close`/`connection.close` | Peer signals close with reply code/text |
| **Control/heartbeat** | Heartbeat frame | Not a user business request |

Some methods include a `no-wait` flag to skip waiting for `*-ok`; skipping the response **does not prove the operation succeeded**. If a `no-wait` declaration is invalid, the error surfaces asynchronously via **`channel.close`**.

### Do Not Mistake a Java Return Value for Broker Confirmation

`channel.basicPublish(...)` typically returns once the client library finishes queuing/writing the frames per its implementation; there is **no guarantee** a business message was durably accepted just because the Java method returned without throwing. To know broker acceptance at the protocol level, use **publisher confirms**.

## 16. Exchanges, Queues, Bindings: Topology Declaration Sequence

Suppose an application needs a `topic` exchange `orders.events`, a durable queue `orders.created.q`, and binding key `orders.created`.

```mermaid
sequenceDiagram
    participant C as Client on channel 1
    participant B as RabbitMQ broker
    C->>B: exchange.declare orders.events topic durable
    B-->>C: exchange.declare-ok
    C->>B: queue.declare orders.created.q durable
    B-->>C: queue.declare-ok
    C->>B: queue.bind orders.created.q to orders.events routing_key=orders.created
    B-->>C: queue.bind-ok
    Note over C,B: Topology created; this did not publish any business message
```

### Characteristics of Each Method

- `exchange.declare`: sets exchange name, type (`direct`/`topic`/`fanout`/`headers`, or plugin exchange), durability, and flags.
- `queue.declare`: sets queue type, durable/exclusive/auto-delete, and optional arguments.
- `queue.bind`: attaches a queue to an exchange by routing key/arguments.
- `queue.unbind`: removes a binding; **can route future messages elsewhere or leave them unroutable**.
- `exchange.delete` and `queue.delete`: **topology-altering/destructive operations** requiring ownership and data-safety checks.

### Bounded Idempotency of Declarations

Repeating declarations with **the same name and equivalent attributes** is normally accepted. However, redeclaring an existing durable queue as non-durable, or changing classic to quorum via `queue.declare` with mismatched arguments, triggers `PRECONDITION_FAILED` and closes the channel.

**Do not purge or delete a queue holding data just to “retry a declaration”.** Inspect existing topology, queue type, policies, and plan a proper migration.

### Passive Declaration

`queue.declare(passive=true)` checks whether a queue exists without creating it. If missing, the broker closes the channel with `NOT_FOUND`. This is handy for canary checks, yet because failures have the **side effect of closing the channel**, avoid running it on a channel carrying active consumer deliveries.

## 17. A Complete Message Send on the Wire

Suppose the producer has a connection, channel 1 open, and the exchange/binding already exist:

```text
Client → Broker, Channel 1

FRAME type=1 (METHOD):
  class=Basic(60), method=Publish(40)
  exchange="orders.events"
  routing-key="orders.created"
  mandatory=true
  immediate=false

FRAME type=2 (CONTENT HEADER):
  content-class=Basic(60)
  body-size=27  # illustrative only; must match actual UTF-8 bytes
  properties:
    content-type="application/json"
    delivery-mode=2
    message-id="evt-101"

FRAME type=3 (CONTENT BODY):
  bytes="{... JSON payload ...}"  # length depends on actual body

Broker:
  exchange routing → matching queues
  queues accept according to semantics
```

**Length note:** `body-size=27` in the diagram is illustrative and does not match the literal text `"{... JSON payload ...}"`. On the real wire, the content header must declare **the exact byte length of the body**, and the body frames must sum to that exact length.

### What If the Broker Cannot Route It?

With `mandatory=true` and no valid destination queue, the broker sends:

```text
Broker → Client, same publisher channel:
  basic.return (reply-code, reply-text, exchange, routing-key)
  content header
  content body carrying returned message

If publisher confirms enabled:
  basic.ack or basic.nack for publish sequence as appropriate
```

Do not think of `basic.return` as a consumer reject or NACK. Returns report **routing to queues**, not whether a consumer succeeded or failed.

## 18. How `basic.publish` Differs from `basic.deliver`

```mermaid
flowchart LR
    P[Producer] -->|"basic.publish + header + body"| EX[Exchange]
    EX -->|"routing via bindings"| Q[(Queue)]
    Q -->|"basic.deliver + header + body"| C[Consumer]
    C -->|"basic.ack delivery-tag"| Q
    EX -.->|"basic.return + header + body when mandatory/unroutable"| P
```

| Attribute | `basic.publish` | `basic.deliver` |
| --- | --- | --- |
| Who sends the method frame? | Producer client | Broker |
| Who receives it? | Broker exchange | Consumer client |
| Specifies exchange/routing-key? | Yes | Broker includes original exchange/routing-key in delivery |
| Has content header/body? | Yes | Yes |
| Has a delivery tag? | Publish does not use a consumer delivery tag | Yes, scoped to the consumer channel |
| Has a consumer tag? | No | Yes |
| Has a `redelivered` flag? | No | Yes |
| Confirmation? | Publisher confirms if enabled | Consumer ACK/NACK if manual ack |
| Business meaning? | Emits a message | Delivers one attempt, not a DB commit |

One published message can route to **multiple queues**. The broker delivers separately to each queue's consumers with **different delivery tags**. Thus, neither a publisher publish sequence nor a consumer delivery tag can serve as a **global business event ID**.

## 19. Publisher Confirms: Which Blind Spot Does This Extension Close?

Without confirms, if a connection drops after `basic.publish`, the producer cannot tell whether the broker received/committed the message. RabbitMQ provides publisher confirms:

```mermaid
sequenceDiagram
    participant P as Producer
    participant B as RabbitMQ
    participant Q as Queue
    P->>B: confirm.select on channel 1
    B-->>P: confirm.select-ok
    P->>B: basic.publish #1 + header/body
    B->>Q: Route/accept under queue semantics
    B-->>P: basic.ack delivery-tag=1 (confirm)
    P->>B: basic.publish #2 + header/body
    B->>Q: Process #2
    B-->>P: basic.nack delivery-tag=2 (failure scenario)
```

After `confirm.select-ok`, every publish on **that channel** receives a sequence number under confirm semantics. The broker sends `basic.ack` or `basic.nack` with `delivery-tag` so the producer correlates against outstanding publishes. `multiple=true` can confirm **a range** of sequence numbers.

### Key Points to Remember

- Sequence numbers belong to **publisher confirms on the publishing channel**, not business IDs.
- The broker may confirm **out of publish order** under internal scheduling; producers must track sequence numbers accurately and handle `multiple`.
- A confirm ACK proves the broker **accepted the publish** per queue/routing/durability semantics, yet **does not prove a consumer ACKed or committed to a DB**.
- A confirm NACK tells the producer the broker could not confirm that publish; the application must retain the event for retry.
- Timeouts or connection drops **do not automatically mean NACK**. The outcome is **IN_DOUBT**; retry with the same logical `messageId` paired with consumer idempotency.
- Combine `mandatory=true` and `basic.return` to detect unroutable publishes; a confirm ACK **can accompany a return** for an unroutable message.

### The `basic.ack` Naming Trap

**Same method name `basic.ack`, two distinct contexts:**

1. Broker → publisher: confirms a publish sequence **on the publisher confirm channel**.
2. Consumer → broker: acknowledges a delivery **on the consumer channel**.

Direction, tag state, and business meaning are completely different. When reading packet traces, always note **direction + channel ID + connection + tag**.

## 20. Mandatory Return and Ordering with Publisher Confirms

With publisher confirms and `mandatory=true` on a channel, RabbitMQ sends `basic.return` for an unroutable message before sending the confirm for that publish.

```mermaid
sequenceDiagram
    participant P as Publisher channel
    participant B as Broker
    P->>B: basic.publish mandatory=true
    P->>B: content header + body
    Note over B: No matching destination queue
    B-->>P: basic.return (NO_ROUTE) + header/body
    B-->>P: basic.ack (publish confirm sequence)
    Note over P: Publish confirmed but returned: routing failed
```

### Why Can a “Confirm ACK” Still Be an Application Failure?

The broker can process a protocol-valid publish attempt and confirm that it evaluated it, even when **no queue accepted the message**. On a mandatory return, the producer must keep the business event pending/retried after fixing topology.

| Scenario | Return | Confirm | Interpretation |
| --- | --- | --- | --- |
| Exchange+binding routes to queue, broker handles normally | No | ACK | Broker-level publish accepted; consumer outcome unknown |
| No matching queue, `mandatory=true` | Yes | ACK may occur | **Unroutable**; do not mark business-delivered |
| Broker cannot process the attempt | Depends | NACK may occur | Retry / investigate error |
| Connection lost before confirm | May be unseen | Unseen | **IN_DOUBT** |
| No matching queue, `mandatory=false` | No | ACK may occur | Message may be dropped silently per routing semantics |

**Application recommendation:** enable correlated publisher confirms + mandatory returns, use an outbox and stable event IDs; never replace them with `Thread.sleep` followed by checking queue depth.

## 21. Consumers Subscribing via `basic.consume`

A consumer subscribes to a queue with `basic.consume`, and the broker replies with `basic.consume-ok` (unless `no-wait`). When messages are available and credit permits, the broker pushes asynchronous `basic.deliver` frames.

```mermaid
sequenceDiagram
    participant C as Consumer channel
    participant B as RabbitMQ
    C->>B: basic.qos(prefetch_count=10)
    B-->>C: basic.qos-ok
    C->>B: basic.consume(queue=orders.created.q, autoAck=false)
    B-->>C: basic.consume-ok (consumer-tag)
    B-->>C: basic.deliver(tag=1, redelivered=false)
    B-->>C: content header + body
    Note over C: Validate, execute DB transaction, COMMIT
    C->>B: basic.ack(delivery-tag=1, multiple=false)
    B-->>C: basic.deliver(tag=2,...)
    B-->>C: content header + body
    C->>B: basic.nack(tag=2, multiple=false, requeue=false)
```

### Consumer Tag vs. Delivery Tag

- **Consumer tag:** registration name/ID of a consumer on a channel; used by the broker to identify the consumer subscription.
- **Delivery tag:** an incrementing number scoped to the **channel delivery scope** used by the client to ACK/NACK a specific delivery.
- **Message ID:** business identifier in properties; set by the producer and not enforced unique by the broker.
- **Publisher sequence:** publish confirmation sequence number on the publisher channel, separate from consumer delivery tags.

Never take `deliveryTag=5` from channel 2 and ACK it on channel 4. The broker may close the channel with `PRECONDITION_FAILED / unknown delivery tag`.

## 22. Consumer `basic.ack`, `basic.reject`, and `basic.nack`

| Method | Important Fields | Meaning |
| --- | --- | --- |
| `basic.ack` | `delivery-tag`, `multiple` | Confirms delivery processing; broker clears unacked state |
| `basic.reject` | `delivery-tag`, `requeue` | Rejects **one** delivery |
| `basic.nack` (RabbitMQ extension) | `delivery-tag`, `multiple`, `requeue` | Negatively acknowledges one or multiple deliveries by tag |
| `basic.recover` | `requeue` | Requests recovery of outstanding unacked deliveries per semantics |

### How Does `multiple` Work?

- `multiple=false`: ACKs/NACKs a single delivery tag.
- `multiple=true`: ACKs/NACKs all outstanding deliveries **up to and including the specified tag** on the **same channel**.
- If multiple worker threads share a channel and send bulk ACKs without coordinating in-flight tasks, you can accidentally ACK deliveries still being processed.

### Does `requeue=false` Guarantee Delivery to a DLQ?

**No.** If the queue has a valid DLX configured, the message may be dead-lettered; if there is none or DLX routing fails, the message may be discarded. Dead-lettering durability and transfer guarantees also depend on queue type, version, and strategy. Do not treat `basicNack(tag,false,false)` as “a guaranteed retry command”.

### Manual ACK and At-Least-Once

A consumer should ACK **after committing the local business transaction**. If it crashes after commit and before ACK, the broker can redeliver; therefore the application needs an inbox/idempotency check to preserve **one logical business effect**, rather than expecting exactly-once physical delivery.

## 23. `basic.get` vs. `basic.consume`

AMQP 0-9-1 provides two consumption modes:

| Method | Behavior | When to Use |
| --- | --- | --- |
| `basic.consume` | Broker pushes deliveries asynchronously when messages and credit are available | Continuous consumers; recommended for most workloads |
| `basic.get` | Client polls for one message; broker replies `basic.get-ok` + content or `basic.get-empty` | Ad-hoc tools, tests, authorized diagnostics |

Continuous polling with `basic.get` is typically less efficient than a push consumer and creates CPU/network overhead. In Spring AMQP, `RabbitTemplate.receive` generally maps to `basic.get`, whereas listener containers use `basic.deliver` pushes.

**Do not use Management UI/API “get messages” in production as a harmless peek**: ACK/requeue modes affect delivery state, ordering, TTL, and message retention.

## 24. Prefetch: Bounding Unacknowledged Deliveries

`basic.qos(prefetch-count=N)` controls how many unacknowledged deliveries the broker may grant to a consumer/channel per its semantics. RabbitMQ has a notable difference from AMQP 0-9-1's purely channel-scoped interpretation:

- In RabbitMQ's standard behavior, `prefetch_count` is applied **per newly registered consumer on the channel** when `global=false` (the default in many APIs).
- If `global=true` is enabled, RabbitMQ applies a **shared channel-level limit** per RabbitMQ's implementation.
- When both per-consumer and shared channel limits exist, the broker must coordinate not to exceed either, adding overhead.
- Depending on RabbitMQ version/config, a default consumer prefetch may apply if none is specified by the client.
- Prefetch does not replace concurrency counts or thread pool sizing in the application.

### Example

```text
Channel 2
  consumer A: prefetch=10, unacked=8
  consumer B: prefetch=10, unacked=10

In RabbitMQ per-consumer interpretation:
  A can receive roughly 2 additional deliveries
  B should wait for ACK before more deliveries

This is NOT the same as an unconditional total of 10
for the entire channel.
```

**Tuning:** choose prefetch based on processing latency, payload size, downstream DB capacity, consumer fairness, and target throughput. Overly large prefetch holds too many `unacked` deliveries and can cause load/duplicate spikes if a consumer dies.

## 25. `basic.cancel`, Consumer Cancellation, and Server-Initiated Events

A consumer is not a thread blocking on a read forever in protocol terms. Control signals include:

- `basic.cancel`: client requests cancelling a consumer registration.
- `basic.cancel-ok`: broker confirms the cancellation request (per semantics).
- RabbitMQ can emit **server-initiated consumer cancellation notifications**, for instance when a queue is deleted or becomes unavailable. The Java client needs an appropriate handler.
- `basic.recover` requests recovering unacked deliveries; it is not a “DB transaction rollback”.
- When a connection/channel closes, unacked deliveries are handled per queue semantics and may be redelivered to another consumer.

### Spring AMQP Abstraction

`@RabbitListener` hides raw `basic.consume-ok`, `basic.deliver`, and `basic.cancel` calls from application code. The listener container manages:

- Creating/reconnecting connections and channels.
- Registering consumers, prefetch, and concurrency.
- Invoking the listener method on delivery.
- ACKing/NACKing according to `AcknowledgeMode` and error handlers.
- Recovering consumers if the connection drops.

That does not eliminate the wire protocol. When a listener stops processing messages, inspect container logs and RabbitMQ consumer state to tell whether the fault occurred at **connection**, **channel**, **subscription**, **delivery**, or **business handler**.

## 26. Channel Errors vs. Connection Errors: Different Close Scopes

AMQP 0-9-1 defines `channel.close` and `connection.close` methods carrying reply codes and text. A queue declaration mistake may close only **that channel**, whereas socket, TLS, or connection-level protocol errors take down every channel on the connection.

```mermaid
sequenceDiagram
    participant C as Client
    participant B as Broker
    C->>B: queue.declare with conflicting durable flag (channel 1)
    B-->>C: channel.close 406 PRECONDITION_FAILED
    C->>B: channel.close-ok
    Note over C,B: TCP connection may still be open
    C->>B: channel.open (new channel 2)
    B-->>C: channel.open-ok
```

| Error | Likely Cause | Typical Scope |
| --- | --- | --- |
| `404 NOT_FOUND` | Passive declare/consume on missing queue | Channel close |
| `403 ACCESS_REFUSED` | Insufficient permissions on vhost/queue/exchange | Channel or connection depending on step |
| `405 RESOURCE_LOCKED` | Exclusive queue owned by another connection | Channel close |
| `406 PRECONDITION_FAILED` | Mismatched queue arguments, unknown delivery tag | Channel close |
| `connection.close` | Protocol/auth/session error | Connection and all channels |
| TCP `ECONNREFUSED` | No listener at destination / active reject | Before AMQP handshake |
| `SSLHandshakeException` | CA/SAN/cipher/protocol mismatch | Before AMQP methods |

**Not every login error produces an observable `connection.close` method**: the broker or proxy may close the socket before or mid-handshake. Read both broker logs and the full exception chain.

When a channel closes, outstanding publisher confirms may become **IN_DOUBT**, consumer subscriptions are cancelled, and unacked deliveries may redeliver. Do not keep calling methods on a closed `Channel`. If a declaration is still invalid, opening a new channel and repeating the same command will not fix the system.

## 27. Graceful Close vs. Sudden TCP Socket Loss

```mermaid
sequenceDiagram
    participant C as Client
    participant B as Broker
    C->>B: channel.close (channel 1)
    B-->>C: channel.close-ok
    C->>B: connection.close (channel 0)
    B-->>C: connection.close-ok
    Note over C,B: TCP socket closes gracefully
```

Conversely, when a process is killed or the network drops, **no `close/close-ok` handshake occurs**:

```text
Process crash / TCP path failure
    -> broker eventually detects disconnect or heartbeat timeout
    -> unacked deliveries eligible for redelivery
    -> unconfirmed publishes may have IN_DOUBT outcomes
    -> client recovery can reopen channels and consumers
    -> app-level event IDs/outbox/inbox still required
```

Even a graceful protocol close **does not prove** consumers committed transactions. Before shutdown, producers must drain/handle pending confirms/outbox and consumers must ACK-after-commit.

## 28. `connection.blocked` and Backpressure

RabbitMQ can actively throttle publishers when memory or disk resource alarms trigger. The `connection.blocked`/`connection.unblocked` extensions and TCP flow control provide key signals.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as Broker
    P->>B: basic.publish frames
    Note over B: Disk/memory resource alarm
    B-->>P: connection.blocked(reason)
    Note over P,B: Backpressure; writes/confirm callbacks may stall
    Note over B: Pressure resolved
    B-->>P: connection.unblocked
```

- AMQP 0-9-1 defines `channel.flow`, yet RabbitMQ **should not be assumed** to throttle publishers via that method; the broker uses connection blocking and TCP backpressure.
- `connection.blocked` is **not** publisher `basic.nack`; outstanding confirms must still be tracked.
- `basic.qos` is consumer delivery credit/prefetch, **not** a publish rate limiter.
- When publishers are blocked, check `rabbitmq-diagnostics alarms`, consumers/ACK rates, queue age, disk headroom, and quorum first.
- Never purge messages or disable publisher confirms just to make throughput graphs rise; use an outbox, bounded in-flight counts, and backoff.

## 29. AMQP Transactions vs. Publisher Confirms vs. PostgreSQL Transactions

AMQP 0-9-1 has a `Tx` class with `tx.select`, `tx.commit`, `tx.rollback`, and `*-ok` methods. However:

```text
PostgreSQL BEGIN / COMMIT
    !=
AMQP tx.select / tx.commit
    !=
Publisher confirms
    !=
Consumer basic.ack
```

- AMQP transactions apply at **channel/protocol scope** and do not coordinate PostgreSQL or HTTP calls.
- Publisher confirms and AMQP transaction mode should not be enabled together on the same channel; they are distinct mechanisms.
- Using RabbitMQ transactions does not solve the **dual-write gap** if a DB commits and the AMQP commit fails, or vice versa.
- To build reliable workflows, use **transactional outbox + publisher confirms + idempotent consumer/inbox**, per requirements.

## 30. RPC over Request/Reply: Method Frames Are Still Publish/Deliver

A request/reply pattern still simply publishes and consumes messages:

```mermaid
sequenceDiagram
    participant R as Requester
    participant B as Broker
    participant W as RPC worker
    R->>B: basic.publish request (reply_to, correlation_id=K)
    B-->>W: basic.deliver request
    W->>B: basic.publish reply (correlation_id=K)
    W->>B: basic.ack request after business processing
    B-->>R: basic.deliver reply
    R->>B: basic.ack reply if manual ACK
```

`correlation_id` lets the requester match replies to requests, and `reply_to` specifies the reply destination. There is no automatic “exactly-once RPC”: a worker may finish while the reply is delayed or lost, causing the client to time out and retry. Use server-side idempotency and controlled timeouts. In Spring AMQP, `RabbitTemplate.convertSendAndReceive(...)` and `AsyncRabbitTemplate` provide abstractions; test reply-queue or direct reply-to behavior for your version.

## 31. Decoding a Heartbeat Frame and a Method Frame in Hex

An empty-payload heartbeat frame is **8 bytes** total:

```text
08 00 00 00 00 00 00 CE
|  |     |           |
|  |     |           +-- frame-end = 0xCE
|  |     +-------------- size = 0 bytes
|  +-------------------- channel = 0
+----------------------- type = 8 (heartbeat)
```

Method frame `channel.open` with an empty `out-of-band` shortstr on channel **1**:

```text
01 00 01 00 00 00 05 00 14 00 0A 00 CE
|  |     |           |     |     |  |
|  |     |           |     |     |  +-- 0xCE frame-end
|  |     |           |     |     +----- empty shortstr, length=0
|  |     |           |     +----------- method-id=10 (Channel.Open)
|  |     |           +----------------- class-id=20 (Channel)
|  |     +----------------------------- payload-size=5
|  +----------------------------------- channel-id=1
+-------------------------------------- frame type=1
```

| Offset | Bytes | Meaning |
| --- | --- | --- |
| 0 | `01` | Method frame |
| 1–2 | `00 01` | Channel 1 |
| 3–6 | `00 00 00 05` | 5-byte payload |
| 7–8 | `00 14` | Class ID 20 |
| 9–10 | `00 0A` | Method ID 10 |
| 11 | `00` | Empty shortstr |
| 12 | `CE` | Frame-end |

**Total frame length is 13 bytes, payload length is 5 bytes.** This is AMQP 0-9-1 framing, not a fixed 13-byte TCP packet.

## 32. Java Client: From API Calls to `connection.open`/`channel.open`

Example using `com.rabbitmq:amqp-client` (5.x), an AMQPS lab broker, and a vhost with `configure` permission:

```java
package lab.amqp;

import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public final class AmqpMethodWalkthrough {
    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_LAB_AMQPS_URI");
        if (uri == null || !uri.startsWith("amqps://")) {
            throw new IllegalArgumentException(
                "Provide secret-backed lab AMQPS URI");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.enableHostnameVerification();
        factory.setRequestedHeartbeat(30);
        factory.setConnectionTimeout(5_000);

        try (Connection connection =
                     factory.newConnection("amqp-methods-lab");
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                "demo.events", BuiltinExchangeType.TOPIC, true);
            channel.queueDeclare(
                "demo.events.q", true, false, false, null);
            channel.queueBind(
                "demo.events.q", "demo.events", "demo.created");

            System.out.println("Topology declared");
        }
    }

    private AmqpMethodWalkthrough() {}
}
```

| Java Call | Protocol Methods/Steps |
| --- | --- |
| `factory.newConnection` | TCP/TLS, AMQP protocol header, `connection.start`, `tune`, `open` |
| `createChannel` | `channel.open → open-ok` |
| `exchangeDeclare` | `exchange.declare → declare-ok` |
| `queueDeclare` | `queue.declare → declare-ok` |
| `queueBind` | `queue.bind → bind-ok` |
| `channel.close` | `channel.close → close-ok` |
| `connection.close` | `connection.close → close-ok` |

**Security:** Use an isolated lab with a valid CA/truststore; `enableHostnameVerification` does not establish CA trust on its own. Production should provision topology via CI/Operator with a dedicated identity. Never use `guest` remotely or hardcode passwords.

## 33. Java Publisher: Confirms and Mandatory Returns

Example sending **one message** on a publisher channel with pre-provisioned exchange/binding. Never share this channel across multiple publishing threads.

```java
package lab.amqp;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

public final class ConfirmedPublisher {
    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_LAB_AMQPS_URI");
        if (uri == null || !uri.startsWith("amqps://")) {
            throw new IllegalArgumentException("Missing lab AMQPS URI");
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.enableHostnameVerification();

        try (Connection conn = factory.newConnection();
             Channel channel = conn.createChannel()) {

            channel.exchangeDeclarePassive("demo.events");
            channel.confirmSelect();

            AtomicBoolean returned = new AtomicBoolean(false);
            channel.addReturnListener(ret -> {
                returned.set(true);
                System.err.println(
                    "AMQP return code: " + ret.getReplyCode());
            });

            String eventId = UUID.randomUUID().toString();
            byte[] body = ("{\"eventId\":\"" + eventId + "\"}")
                .getBytes(StandardCharsets.UTF_8);
            AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                    .contentType("application/json")
                    .deliveryMode(2)
                    .messageId(eventId)
                    .build();

            channel.basicPublish(
                "demo.events", "demo.created",
                true, props, body);

            channel.waitForConfirmsOrDie(10_000);

            if (returned.get()) {
                throw new IllegalStateException("Unroutable message");
            }

            System.out.println("Broker confirm ACK; eventId=" + eventId);
            // Consumer business COMMIT is NOT proven by this line.
        }
    }

    private ConfirmedPublisher() {}
}
```

**Note:** This is a sequential/one-shot lab. In systems handling many events, correlate returns/confirms properly, map publish sequences accurately, and use async confirms with bounded outstanding messages. On confirm timeout or connection close, treat the publish as **IN_DOUBT** and retry with the same logical `eventId` via outbox/idempotency.

### Method Sequence

```text
confirm.select -> confirm.select-ok
basic.publish (method frame) -> content header -> body frame(s)
broker basic.return + returned content (if unroutable, mandatory)
broker basic.ack / basic.nack (publisher confirm)
```

`basicPublish` **has no `basic.publish-ok`**.

## 34. Java Consumer: Manual ACK by Delivery Tag

This example assumes `demo.events.q` already exists. `applyBusinessTransaction` is only a placeholder illustrating ordering; production strictly requires a **transactional inbox/DB idempotency**.

```java
package lab.amqp;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class AckingConsumer {
    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_LAB_AMQPS_URI");
        if (uri == null || !uri.startsWith("amqps://")) {
            throw new IllegalArgumentException("Missing lab AMQPS URI");
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.enableHostnameVerification();

        try (Connection conn = factory.newConnection();
             Channel consumer = conn.createChannel()) {

            consumer.queueDeclarePassive("demo.events.q");
            consumer.basicQos(10);
            CountDownLatch processed = new CountDownLatch(1);

            DeliverCallback callback = (consumerTag, delivery) -> {
                long deliveryTag =
                    delivery.getEnvelope().getDeliveryTag();

                try {
                    String messageId =
                        delivery.getProperties().getMessageId();
                    applyBusinessTransaction(
                        messageId, delivery.getBody());
                    // This must be AFTER real DB COMMIT in production.
                    consumer.basicAck(deliveryTag, false);
                    processed.countDown();

                } catch (Exception error) {
                    // Lab only: reject without hot requeue.
                    // Requires verified DLX/DLQ in production.
                    consumer.basicNack(deliveryTag, false, false);
                }
            };

            String consumerTag = consumer.basicConsume(
                "demo.events.q",
                false, // AMQP autoAck=false
                callback,
                cancelledTag -> System.err.println(
                    "Consumer cancelled: " + cancelledTag)
            );

            processed.await(20, TimeUnit.SECONDS);
            consumer.basicCancel(consumerTag);
        }
    }

    private static void applyBusinessTransaction(
            String messageId, byte[] body) {
        if (messageId == null || body.length == 0) {
            throw new IllegalArgumentException("Invalid event");
        }
        // DEMO PLACEHOLDER: no DB write actually performed.
        // Real code: local transaction with inbox unique eventId.
    }

    private AckingConsumer() {}
}
```

### Do Not Misunderstand These Details

- The code above **does not actually commit to a DB**; it only illustrates frame/method flow. Replace the placeholder with a real service transaction and inbox before production.
- `deliveryTag` belongs to the **current consumer channel**; never ACK across another channel or ACK twice.
- `basicNack(tag,false,false)` does not guarantee routing to a DLQ without a verified DLX/route and reliability strategy.
- Never log raw payloads or secrets.
- A consumer may receive redeliveries after a crash; a stable `messageId` and unique constraint are the foundation of idempotency.
- `processed.await(...)` only keeps the test process alive, not a production lifecycle.

## 35. Comparing the Two `basic.ack` Signals Sharing a Name

```java
// Producer channel: wait for broker confirmation.
publisher.confirmSelect();
publisher.basicPublish(
    "demo.events", "demo.created", true, props, body);
publisher.waitForConfirmsOrDie(10_000);

// Consumer channel: ACK received delivery after DB COMMIT.
long tag = delivery.getEnvelope().getDeliveryTag();
businessService.commitIdempotently(message);
consumer.basicAck(tag, false);
```

| | Publisher ACK | Consumer ACK |
| --- | --- | --- |
| Frame direction | Broker → producer | Consumer → broker |
| Channel | Publish/confirm channel | Deliver/consumer channel |
| Delivery tag | Publish confirm sequence | Consumer delivery tag |
| Meaning | Broker accepted the publish | Delivery acknowledged by consumer |
| Does not mean | Business processing succeeded | Producer publication succeeded end-to-end |
| Crash window | Broker accepted, client missed ACK | DB committed, consumer ACK lost in flight |
| Safeguard | Outbox + stable event ID | Inbox + unique event ID |

**Key phrase:** `direction + channel + tag + business eventId`. Seeing a log line saying “`basic.ack` received” alone never tells you which side it belonged to.

## 36. Spring AMQP: Mapping to the AMQP Protocol

```mermaid
flowchart TB
    T[RabbitTemplate.convertAndSend] --> P[Channel.basicPublish]
    P --> PF[basic.publish + content header/body]
    C[CorrelationData/Confirm callback] --> PC[Broker basic.ack / basic.nack]
    R[Returns callback] --> PR[Broker basic.return + returned content]
    L["@RabbitListener"] --> D[basic.consume + basic.deliver]
    A[AcknowledgeMode.MANUAL] --> ACK[basic.ack / basic.nack]
    ADM[RabbitAdmin topology] --> TO[exchange.declare / queue.declare / queue.bind]
```

### Spring Boot 3.x Lab Configuration

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: lab
    username: lab_user
    password: ${LAB_RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 10
        concurrency: 2
        max-concurrency: 4
```

This is a **loopback plaintext lab**; production requires AMQPS/TLS, CA/hostname verification, a secret manager, least privilege, and version-specific Spring Boot property validation.

```java
@RabbitListener(queues = "orders.created.q", ackMode = "MANUAL")
public void onEvent(
        Message message, com.rabbitmq.client.Channel channel)
        throws java.io.IOException {

    long tag = message.getMessageProperties().getDeliveryTag();
    // Must return only after a REAL business database COMMIT.
    businessService.commitIdempotently(message);
    channel.basicAck(tag, false);
}
```

**Spring `AcknowledgeMode.AUTO` differs from AMQP `autoAck=true`.** Spring `AUTO` normally ACKs after the synchronous listener finishes; Spring `NONE` maps to broker auto-ACK, while `MANUAL` leaves ACKing to application code. If a listener delegates to an async task and returns early, configure an async-aware listener properly to avoid premature ACKs, and test crash scenarios.

## 37. Common Failure Table: Pinpointing Which Layer Broke

| Log/Symptom | Layer | What to Check |
| --- | --- | --- |
| `UnknownHostException` | DNS | Resolver, service hostname |
| `ConnectException: Connection refused` | TCP | Port/listener/LB/backend |
| `SSLHandshakeException` | TLS | Truststore/CA/SAN/cipher |
| `ACCESS_REFUSED` on login | AMQP connection | User/pass/vhost/auth plugin |
| `channel.close 404` | AMQP channel | Missing queue/exchange |
| `PRECONDITION_FAILED` | AMQP channel | Queue args/type mismatch or wrong ACK tag |
| `AlreadyClosedException` | Channel/connection lifecycle | Find the root close reason |
| RPC method continuation timeout | Method request/ok | Broker load, network, channel state |
| `basic.return` | Publish routing | Mandatory flag, exchange/bindings |
| Confirm timeout | Publish/queue | Quorum/disk alarms/network; `IN_DOUBT` |
| Heartbeat timeout | Existing connection | Idle proxy, network stall, GC pause |
| `connection.blocked` | Resource protection | Broker memory/disk alarm |
| Consumer cancellation | Subscription/queue lifecycle | Queue deleted, consumer recovery |
| Duplicate business side effect | Application | Inbox, ACK-after-commit, event ID |

Never fix TCP connection refused by changing an AMQP password, never fix `PRECONDITION_FAILED` by deleting/purging a queue, and never treat a confirm timeout as “definitely not received”. Always record connection, channel, direction, timestamp, and source to isolate the fault.

## 38. End-to-End Exchange: From Request to ACK

Trace an `OrderCreated` order event passing through producer, broker, and consumer:

```mermaid
sequenceDiagram
    participant P as Producer channel 1
    participant B as RabbitMQ
    participant Q as Queue orders.created.q
    participant C as Consumer channel 2
    participant DB as Order/inventory DB
    Note over P,B: TCP/TLS + connection handshake already done
    P->>B: channel.open (ch=1), confirm.select
    B-->>P: channel.open-ok, confirm.select-ok
    C->>B: channel.open (ch=2), basic.qos(10), basic.consume(autoAck=false)
    B-->>C: channel.open-ok, basic.qos-ok, consume-ok
    P->>B: basic.publish(exchange,key,mandatory)
    P->>B: Content header(properties, body-size)
    P->>B: Content body frame(s)
    B->>Q: Route and accept according to queue semantics
    B-->>P: basic.ack (publisher confirm tag=1)
    Q-->>C: basic.deliver (consumer delivery tag=1)
    Q-->>C: Content header + body frame(s)
    C->>DB: Idempotent business transaction + COMMIT
    DB-->>C: Commit success
    C->>B: basic.ack (consumer delivery tag=1)
    Note over P,C: Both ACKs share a method name, not a purpose
```

**Reading the diagram:**

- `ch=1` and `ch=2` are **channel IDs**, which may reside on the same or different TCP connections.
- Publisher confirm `tag=1` and consumer delivery `tag=1` only happen to share the numeric value 1; they **do not reference the same protocol state**.
- Both publish content and delivery content require headers/bodies because payloads do not live inside `basic.publish`/`basic.deliver` method frames.
- The broker may send the publisher confirm **before or after the consumer begins receiving** depending on queue/consumer timing and queue semantics; this diagram shows one happy-path illustration.
- To prove order processing succeeded, verify the **DB COMMIT**, not just publisher or consumer frames.

### What Happens If a Crash Occurs Mid-Sequence?

| Crash Point | Possible Outcome | Application Safeguard |
| --- | --- | --- |
| After DB order commit, before publish | Broker lacks the message | Transactional outbox |
| After broker accepts, before producer sees confirm | `IN_DOUBT`, retry may duplicate | Stable `messageId`, inbox |
| After broker confirms, before consumer delivery | Message waits in queue if durable/retained properly | Queue durability, monitoring, DR |
| After consumer delivery, before DB commit | Unacked delivery may redeliver | Manual ACK, local transaction |
| After DB commit, before consumer ACK | Redelivery, duplicate handler invocation | Inbox unique ID + idempotency |
| After consumer ACK | Broker delivery complete | Business ledger already committed before ACK |

**At-least-once delivery ≠ exactly-once physical delivery.** Distinguishing each crash window lets you apply the right safeguard.

## 39. What Wireshark or a Protocol Trace Can Prove

When inspecting **plaintext AMQP traffic in an authorized lab**, you can observe:

- AMQP 0-9-1 protocol header.
- Connection/class methods and channel IDs.
- Frame types: method type 1, header type 2, body type 3, heartbeat type 8.
- `queue.declare-ok`, `basic.consume-ok`, `basic.deliver`, `basic.ack`.
- `basic.return` in mandatory/unroutable scenarios.
- `channel.close` reply codes on invalid declarations.
- Message body size and body frame count.

### Observation Limits

| Observed | Valid Conclusion | Does Not Prove |
| --- | --- | --- |
| TCP SYN/SYN-ACK/ACK | TCP path is open | AMQP login or routing |
| AMQP `connection.open-ok` | Broker accepted vhost/connection | Queues/consumers are healthy |
| `queue.declare-ok` | Declaration request accepted | Message arrived in queue |
| `basic.publish` frames | Client emitted publish attempt | Broker confirmed it |
| `basic.return` | Mandatory route found no target queue | Consumer rejected it |
| Publisher `basic.ack` | Broker confirmed publish attempt | Consumer DB COMMIT |
| `basic.deliver` | Broker sent a delivery | Consumer processed it |
| Consumer `basic.ack` | Client ACKed the delivery | Local DB side effects are valid |
| Heartbeat | Connection sees traffic per negotiated rules | Quorum queue has a majority |
| `channel.close` | Protocol channel closed | TCP socket also closed |

### TLS and Packet Capture

- With `amqps://...:5671`, AMQP frames are encrypted inside TLS. Inspecting raw TCP bytes on the network cannot decode them.
- Packet captures or proxy/broker tracing can expose **usernames/passwords, payloads, headers, tokens, and PII** if enabled without controls.
- Capture only with approval, synthetic traffic, narrow scope/window, and a redaction/retention policy.
- Never instruct decrypting production traffic by extracting private keys or storing unencrypted payloads.
- **Prefer** RabbitMQ metrics, logs, app correlation IDs, and contract tests before enabling deep packet tracing.

## 40. RabbitMQ Diagnostic Commands Without Reading Raw Payloads

In an authorized environment, useful read-only commands include:

```bash
rabbitmq-diagnostics -q status
rabbitmq-diagnostics -q listeners
rabbitmq-diagnostics -q alarms
rabbitmqctl cluster_status

# View only queue names and status, without reading message bodies.
rabbitmqctl list_queues -p lab \
  name type messages_ready messages_unacknowledged consumers

# Inspect channels and connections; verify fields supported by your release.
rabbitmqctl list_connections
rabbitmqctl list_channels

# Plugin list and feature flags, when relevant:
rabbitmq-plugins list -e
rabbitmqctl list_feature_flags
```

**Read-only does not mean zero-cost.** On large clusters, listing all connections/channels or scraping high-cardinality per-object metrics adds overhead. Limit frequency, scope, and permissions.

### Interpreting Protocol Details from Logs

A log entry shows:

```text
channel error:
  class_id=50, method_id=10
  reply_code=406 PRECONDITION_FAILED
```

You can deduce:

- Class 50 = Queue.
- Method 10 = Declare.
- The error occurred in `queue.declare`.
- The channel closed; look for mismatched queue properties/arguments.

**Do not confuse class 50 with TCP port 50**; class ID is an **AMQP method** namespace.

## 41. Security at Every Protocol Layer

| Layer | Risk | Control |
| --- | --- | --- |
| TCP network | Ports 5672/15672 overly exposed | Private networking, firewall/NetworkPolicy |
| TLS | CA/SAN/cipher mismatch; plaintext credentials exposed | AMQPS/TLS, CA trust, hostname verification |
| Connection auth | Wrong user/password/PAM/OAuth/cert | Scoped identities, secrets rotation |
| Vhost permissions | Producer/consumer has excessive rights | Least privilege, isolated vhosts |
| Channel methods | Apps delete/purge topology or declare invalidly | Separate provisioner, controlled ACLs |
| Content header | PII/tokens placed in properties/headers | Schema validation and redaction |
| Content body | Sensitive payload traced/logged | Encryption in transit, minimal retention, controlled logging |
| Publish routing | Messages land in wrong queue/vhost | Mandatory returns, ownership/contract tests |
| Consumer ACK | ACK before business commit loses work | Idempotent inbox, ACK after COMMIT |
| Management API | Admin HTTP port unrelated to AMQP data plane | TLS, RBAC, private exposure, audit |

### SASL PLAIN and TLS

In AMQP 0-9-1, authentication may use the `PLAIN` mechanism in `connection.start-ok`. That mechanism **does not encrypt credentials on its own**; **TLS protects credentials in transit**. Never capture unredacted auth frames in real environments. Do not equate AMQP client authentication with the Erlang cookie (used for node/CLI distribution).

### Ports Not to Confuse

| Common Port | Function |
| ---: | --- |
| 5672/TCP | Plaintext AMQP 0-9-1 if enabled |
| 5671/TCP | AMQP over TLS if configured |
| 15672/TCP | Management UI/API HTTP, **not AMQP** |
| 15671/TCP | Management HTTPS if configured |
| 15692/TCP | Prometheus metrics plugin HTTP |
| 4369/25672/TCP | Erlang distribution/cluster/CLI, **not Java AMQP clients** |

Port numbers can change via config/proxy. Always check **effective listeners** with `rabbitmq-diagnostics listeners`.

## 42. Performance: Looking from Frames to Broker and Business SLOs

Every message incurs protocol overhead. Small messages produce high method/header/body frame ratios relative to payload bytes; large messages require many body frames and raise memory/network pressure.

### Knobs to Distinguish

| Knob | Effect | Do Not Infer |
| --- | --- | --- |
| `frame-max` | Max size of each AMQP frame | Raising it automatically raises throughput |
| `channel-max` | Max channels per connection | Equal to consumer prefetch |
| Heartbeat | Detects dead connections | Measures business health |
| Prefetch | In-flight unacked deliveries | Throttles producer publish rate |
| Concurrent consumers | Processing parallelism | Infinite scaling won't overload DB |
| Publisher confirms | Publisher learns broker acceptance outcome | Confirm ACK equals consumer ACK |
| Batching / outstanding confirms | Amortizes round trips, boosts throughput | Unlimited in-flight is safe |
| TCP buffers / TLS | Network throughput/latency | Fixes a queue lacking quorum |
| Queue type/replication | Storage/consensus overhead | Durable classic is automatically HA |
| TTL/max-length | Retention/capacity | Can drop valid business data |

### Estimating Body Frame Count

```text
body_bytes = 400,000
negotiated_frame_max = 131,072 bytes total
per_body_frame_payload_capacity ≈ 131,064 bytes
minimum_body_frames = ceil(400000 / 131064) = 4

Total protocol frames per content-bearing publish:
  1 basic.publish METHOD frame
  1 CONTENT HEADER frame
  4 CONTENT BODY frames
= 6 AMQP frames
```

Illustrative condition: no other protocol constraints force smaller chunks; actual negotiated `frame-max` must be verified at runtime. TCP segments or TLS records do **not** necessarily equal 6.

### Why Not Measure by Frame Count Alone?

Total I/O also includes exchange routing, queue storage, persistence/replication, disk flushes, confirms, ACKs, consumer processing, and downstream transactions. A useful benchmark should report:

- Payload size distribution and message body size.
- Queue type (durable/classic/quorum/stream) and member layout.
- Concurrent publisher channels and in-flight confirms.
- Consumer count, prefetch, ACK mode, and processing time.
- TLS, CPU, memory, disk, and network headroom.
- Throughput and p95/p99 publish-confirm latency.
- Oldest unprocessed event age and business commit SLO.

## 43. Lab Setup: Observing Frames and Methods in a Disposable Vhost

**Use only a dedicated lab/staging RabbitMQ** with configuration permission, synthetic payloads, and zero PII. You can run RabbitMQ in Docker on localhost or use an assigned dev broker. Never access, purge, or extract payloads from production queues.

### Preparation

1. RabbitMQ running with AMQP 5672 plaintext listener **bound only to localhost in the lab**, or AMQPS 5671 with a configured CA.
2. Vhost `lab` with user `lab_user` authorized on `demo.*`.
3. Java 17+ with pinned `com.rabbitmq:amqp-client` 5.x library.
4. Two terminals for publisher and consumer.
5. RabbitMQ Management UI for queue/channel metrics.
6. Scoped INFO/DEBUG logs, printing no credentials or sensitive payloads.
7. If viewing raw frame bytes: capture only on plaintext lab loopback, and stop immediately after the test.

### Environment Check

```bash
rabbitmq-diagnostics -q listeners
rabbitmq-diagnostics -q alarms
rabbitmqctl list_vhosts

# If the lab queue is already provisioned:
rabbitmqctl list_queues -p lab \
  name messages_ready messages_unacknowledged consumers
```

Never run `rabbitmqctl reset`, `purge_queue`, or delete a vhost to “reset the exercise” if other data resides there. Use only disposable queues created specifically for the lab with clear ownership.

## 44. Lab A — Identifying the Connection/Channel Handshake

### Steps

1. Open a TCP connection to the exact AMQP endpoint via Java `ConnectionFactory`.
2. Record the connection name, vhost, and negotiated heartbeat/frame/channel settings if client diagnostics expose them.
3. Create a channel and run `exchangeDeclare`/`queueDeclare`/`queueBind` in the lab vhost.
4. Observe broker metrics/logs without needing to read message bodies.
5. If an authorized protocol trace is used, identify the sequence:
   - Protocol header `AMQP 0-9-1`.
   - `connection.start/start-ok`.
   - `connection.tune/tune-ok`.
   - `connection.open/open-ok`.
   - `channel.open/open-ok`.
   - `exchange.declare/declare-ok`.
   - `queue.declare/declare-ok`.
   - `queue.bind/bind-ok`.
6. Close channel and connection in order and note `close/close-ok` if tracing.

### Verification Questions

- How many TCP connections and how many AMQP channels were created?
- Which channel did the connection method frames use?
- Does an exchange declaration carry a body content frame?
- What does `connection.open-ok` prove, and what does it not yet prove?
- Why does declaring a queue not require sending `basic.publish`?

**PASS:** accurately explains the frame/method order and the difference between a connection and a channel.

## 45. Lab B — Publish/Return/Confirm and Body Frames

### Test B1: Valid Routing

1. Provision `demo.events` topic exchange, `demo.events.q`, and binding `demo.created`.
2. Enable publisher confirms on one publisher channel.
3. Publish a JSON message with `mandatory=true` and a stable `messageId`.
4. Observe the `basic.publish` method, content header, and body frame(s).
5. Wait for the publisher confirm ACK.
6. If a consumer is attached, wait for the consumer ACK after processing; that is a **separate stage**.

**PASS:** confirm ACK received, no mandatory return; consumer can receive the message. Do not declare business success from confirm alone.

### Test B2: Routing with No Matching Queue

1. In the lab, publish with routing key `demo.unbound` that has no binding.
2. Keep `mandatory=true`.
3. Observe `basic.return` and returned content arriving before the publisher confirm.
4. Verify the publisher **does not** mark the event successful merely because confirm ACK arrived.
5. Fix routing or use key `demo.created`, then retry with **the same logical `eventId`**.

**PASS:** distinguishes `returned`, `confirmed`, and `processed`.

### Test B3: Large Body

1. Build a synthetic body over 256 KiB, **within broker limits**.
2. Record the negotiated `frame-max`.
3. Observe multiple content body frames when the body exceeds per-frame payload capacity.
4. Verify the sum of body frame bytes equals `body-size` in the content header.
5. Compare AMQP frame count with TCP segment count if capture is permitted.

**PASS:** does not confuse a message with a frame or a TCP packet.

## 46. Lab C — Consume, ACK, Redelivery, and Prefetch

### Test C1: Manual ACK

1. Create a consumer with `autoAck=false`, `prefetch=2`.
2. Send five synthetic messages to the test queue.
3. Delay processing of the first two deliveries in a controlled way and observe `messages_unacknowledged`.
4. ACK one delivery and watch the broker deliver the next one.
5. Note how consumer tag, delivery tag, and business message ID **differ**.

**PASS:** unacked count stays bounded by prefetch under lab conditions, and ACK frees credit.

### Test C2: Crash Before ACK

1. With a synthetic event, simulate killing the consumer process **after business COMMIT** and before ACK.
2. Start a consumer backed by an inbox with a unique event ID.
3. Observe redelivery with the same `messageId`.
4. Verify the DB effect happened only once and the consumer ACKs the duplicate.

**PASS:** multiple delivery attempts, single logical business effect.

### Test C3: ACK on the Wrong Channel

Never test invalid ACKs on production. In a disposable lab, calling `basicAck` on a channel that does not own the delivery tag causes the broker to close the channel with `PRECONDITION_FAILED`. Verify via trace/log and explain why the callback's channel must be used.

**PASS:** identifies a channel-level protocol error rather than misdiagnosing a lost TCP socket.

## 47. Lab D — Protocol Errors, Heartbeats, and Broker Readiness

### Test D1: Wrong Declaration

Against an existing durable test queue, attempt to declare the same name as non-durable or with different arguments (only in a disposable vhost). Observe `channel.close 406 PRECONDITION_FAILED`. Open a **new channel** to continue, and **do not** purge the queue to make the mismatched declaration “fit”.

### Test D2: Wrong Port

- Point an AMQP 0-9-1 client at 15672 (Management HTTP) or a TLS client at plaintext 5672 in the lab to observe handshake/protocol failures.
- Distinguish TCP connect succeeding while AMQP negotiation fails to complete.
- Never use `curl` against 5672 as an AMQP test.

### Test D3: Heartbeat Timeout

In the lab only, simulate a controlled network cut or broker stop. Observe connection recovery, heartbeat detection, and outstanding confirms. Never claim every timeout means message loss; rely on outbox/`IN_DOUBT`.

### Test D4: Resource Alarm Concept

Prefer simulating the logic with a test harness/dedicated config rather than filling up your laptop disk. Verify that `connection.blocked`/`unblocked` (when triggered) differs from publisher `basic.nack` and consumer ACK; explain how to monitor disk/memory alarms via metrics.

**PASS:** accurately pinpoints faults across DNS/TCP/TLS/connection/channel/queue/business without using delete/reset commands as default fixes.

## 48. Lab Verification Matrix

| Test | Protocol Evidence | Application Evidence | PASS Criterion |
| --- | --- | --- | --- |
| Connection handshake | `start/start-ok/tune/open` | Java `Connection` created | Vhost accepted, auth valid |
| Channel open | `channel.open-ok` | Channel usable | Not confused with TCP socket |
| Topology declare | `declare-ok`/`bind-ok` | Queue/binding present | No conflicting arguments |
| Publish valid route | `basic.publish` + header/body; confirm ACK | Event awaiting consumer | No mandatory return |
| Unroutable publish | `basic.return` + content | Routing error logged | Not marked delivered |
| Large payload | Header `body-size` + multiple body frames | Body reassembled accurately | Exact byte count |
| Consumer registration | `consume-ok` | Consumer active | Queue subscription active |
| Manual ACK | `basic.deliver` + `basic.ack` | Business commit before ACK | No ACK-before-commit |
| Crash after commit | Redelivery after channel close | Inbox duplicate no-op | Single logical effect |
| Queue declare mismatch | `channel.close 406` | Channel replaced after fix | No purge |
| Heartbeat/network loss | Timeout/close/reconnect | Outbox `IN_DOUBT` handling | No unverified loss claims |
| Broker pressure | Blocked/slow flow | Pending confirms tracked | No infinite retries |

**Note:** Some protocol events do not appear in full in the Management UI. Combine Java instrumentation, broker logs, metrics, and synthetic tests; do not assume the UI displays every wire frame.

## 49. Production Design and Troubleshooting Checklist

- [ ] Protocol is confirmed **AMQP 0-9-1**, not confused with AMQP 1.0 or Streams.
- [ ] Host/port/vhost/TLS CA/SAN verified at runtime.
- [ ] AMQP protocol header + connection negotiation succeeds.
- [ ] Channels are reused sensibly, never shared unsafely across publishing threads.
- [ ] Queue/exchange/binding declarative topology has a single owner and compatible arguments.
- [ ] Basic properties never expose secrets or PII in logs/traces.
- [ ] Publisher confirms enabled; handles ACK, NACK, and `IN_DOUBT`.
- [ ] Mandatory returns handled for unroutable publishes.
- [ ] Consumer ACK/NACK uses the owning channel and valid delivery tags.
- [ ] Business DB COMMIT occurs **before** ACK; idempotency/unique event IDs are tested.
- [ ] Prefetch/concurrency match downstream capacity and failure recovery.
- [ ] Heartbeat and LB idle timeouts align; liveness checks are not disabled casually.
- [ ] Broker alarms, quorum queues, confirm latency, ready/unacked, and ACK rates are monitored.
- [ ] Never purge/delete queues or reset nodes to fix frame/channel errors.
- [ ] Client library/Spring AMQP versions verified against the target RabbitMQ release.
- [ ] Production tracing/captures occur only with authorization and a redaction plan.
- [ ] Incident closure relies on business SLOs and event reconciliation, not merely open ports.

## 50. Common Pitfalls

| Mistake | Why It Is Wrong | Accurate Understanding |
| --- | --- | --- |
| “One publish = one TCP packet” | TCP is a byte stream | Publish spans method/header/body frames |
| “One message = one body frame” | Large bodies are split | Header records total `body-size` |
| “Method ID is channel ID” | Two separate namespaces | Channel in frame header; class/method in payload |
| “`basicPublish` returning = broker ACK” | No `publish-ok` exists | Confirms are required |
| “Confirm ACK = consumer processed” | Broker and consumer are separate layers | Needs business COMMIT and consumer ACK |
| “Returned message is consumer NACK” | Return is a routing signal | Check bindings and `mandatory` |
| “Confirm ACK cannot accompany return” | Unroutable publishes can confirm | Check both return and confirm |
| “Delivery tag is an event ID” | Scoped to a channel | App defines a stable `messageId` |
| “Can ACK on any channel” | Tag/channel state is local | ACK on the delivery's owning channel |
| “Auto ACK prevents losing messages” | Early ACK can lose work | Use manual or Spring `AUTO` after COMMIT |
| “`NACK(false)` guarantees DLQ” | Depends on DLX/topology/strategy | Verify routing and durability |
| “Prefetch equals `channel-max`” | Different controls | Consumer credit vs. channel count |
| “Heartbeat proves queue health” | Connection liveness only | Quorum/confirms/business SLOs are separate |
| “Raising `frame-max` raises message limit” | Frame != message | Broker size/capacity policies are separate |
| “`channel.close` = entire TCP connection dead” | Channel scope can be independent | Check close reason and scope |
| “Opening a new channel fixes bad queue args” | Root cause remains | Fix topology or migrate |
| “RabbitMQ AMQP 1.0 works like AMQP 0-9-1” | Different wire/protocol models | Pick the matching client |
| “Spring `AUTO` = AMQP `autoAck=true`” | Spring container ACKs differently | Distinguish `AUTO` and `NONE` |
| “Graceful TCP close = zero in-doubt events” | Confirms may still be pending | Use outbox and reconciliation |
| “Seeing frames in Wireshark means prod capture is safe” | Can expose credentials/payloads | Use synthetic lab traffic, redaction, approval |

## 51. Self-Check Questions

1. Why is a Java `basicPublish` call not equivalent to a single TCP packet?
2. Which fixed components make up an AMQP 0-9-1 frame?
3. What hex value always marks `frame-end`?
4. How does a method frame differ from a content header frame?
5. How is a large message's content body split?
6. In what unit does the content header record body size?
7. Why does `delivery_mode` belong in properties rather than the `basic.publish` method?
8. What types correspond to frame types 1, 2, 3, and 8?
9. Which channel do heartbeat frames normally use?
10. Which eight bytes form the AMQP 0-9-1 protocol header?
11. What does the sequence `Connection.Start → Start-Ok → Tune → Tune-Ok → Open → Open-Ok` accomplish?
12. When can application channels first be opened?
13. How does `channel-max` differ from `prefetch-count`?
14. How does `frame-max` differ from maximum message size?
15. Why can multiple channels share one TCP connection?
16. Why should you avoid publishing concurrently on a shared Java `Channel`?
17. What do class ID 60 and method ID 40 represent?
18. Where in a frame does the channel ID reside?
19. Is `queue.declare-ok` proof that a message routed?
20. Does `basic.publish` have a `basic.publish-ok` response?
21. Which method enables publisher confirms?
22. To which scope is a publisher confirm `delivery-tag` bound?
23. Under what condition does `basic.return` occur?
24. Why can a confirm ACK accompany a mandatory return?
25. When a confirm times out, does the producer know for sure the broker never received the message?
26. What does `basic.consume-ok` signal?
27. Which fields does `basic.deliver` typically carry?
28. How do consumer tag and delivery tag differ?
29. How do publisher `basic.ack` and consumer `basic.ack` differ in direction?
30. What risk does `multiple=true` pose on consumer ACKs?
31. How does `basic.reject` differ from `basic.nack`?
32. Does `basic.nack(requeue=false)` guarantee a durable DLQ copy?
33. When should `basic.get` vs. `basic.consume` be used?
34. How does RabbitMQ handle `basic.qos(global=false)` per consumer?
35. What error typically triggers `channel.close 406`?
36. If a channel closes, must the TCP connection also close?
37. When a connection drops, how must outstanding confirms be classified?
38. How does `connection.blocked` differ from publisher NACK?
39. Why do AMQP transactions not guarantee atomicity with PostgreSQL?
40. What roles do `reply_to` and `correlation_id` play in RPC?
41. Why is a heartbeat not an application health probe?
42. Does Wireshark over AMQPS/TLS immediately show raw AMQP payloads?
43. Why do plaintext AMQP captures carry security risks?
44. How does Spring `AcknowledgeMode.AUTO` differ from AMQP `autoAck`?
45. Which signals prove end-to-end business processing completed?

## 52. Key Takeaways

**AMQP 0-9-1 is a method- and frame-oriented protocol multiplexed across channels inside a TCP/TLS connection.** A business message is not simply one “packet”: `basic.publish` travels in a method frame, the content header describes properties and body size, and the content body travels in one or more body frames. When the broker delivers to a consumer, a matching structure begins with `basic.deliver`.

Basic handshake: **TCP → TLS (if configured) → protocol header → `connection.start/start-ok` → `connection.tune/tune-ok` → `connection.open/open-ok` → `channel.open/open-ok`**. Only then do topology declarations, publishes, and consumes occur. `channel-max`, `frame-max`, and `heartbeat` each have distinct meanings; never confuse channels, frames, messages, or TCP packets.

Key takeaways to keep in mind:

- **There is no `basic.publish-ok`**; rely on publisher confirms and mandatory returns.
- **Same name `basic.ack`, different directions and states**: the broker confirms publishes; the consumer acknowledges deliveries.
- **Delivery tags belong to channels**, never global event IDs.
- **Manual ACK after DB COMMIT** plus inbox idempotency prevents duplicate business side effects.
- **Heartbeats and `connection.open-ok` reflect only the connection layer**, not queue quorum or business outcomes.
- **`channel.close` is not necessarily `connection.close`**, and TCP/TLS errors happen outside AMQP methods altogether.
- **Protect payloads and credentials during traces**, and never fix incidents with ungrounded purges or resets.

Understanding each signal's boundary keeps you from declaring a message “succeeded” prematurely or assuming “data loss” from a mere connection timeout.

## Official References

### AMQP 0-9-1 Protocol and RabbitMQ

- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — AMQP 0-9-1 Protocol Reference](https://www.rabbitmq.com/amqp-0-9-1-reference)
- [RabbitMQ — AMQP 0-9-1 Complete Specification](https://www.rabbitmq.com/amqp-0-9-1-protocol)
- [RabbitMQ — Connections](https://www.rabbitmq.com/docs/connections)
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels)
- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking)
- [RabbitMQ — Heartbeats](https://www.rabbitmq.com/docs/heartbeats)
- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control)
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms)
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)

### Java and Spring AMQP

- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Java Client API Reference](https://rabbitmq.github.io/rabbitmq-java-client/api/current/)
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/)
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Listener Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring Boot — AMQP/RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
