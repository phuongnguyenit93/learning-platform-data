# AMQP 1.0 and Integrating Non-Java Clients

> **Chapter:** Connection Protocols  
> **Scope:** ActiveMQ Artemis/Classic, AMQP 1.0, and Python and Node.js applications communicating through a message broker. Focuses on real wire compatibility, schemas, routing, settlement, and reliability.

## 1. Integration Scenario: Python Publishes, Node.js Consumes

A Java application already sends tasks to ActiveMQ Artemis. One team builds workers in Python, while another uses Node.js. They need to exchange events through the broker without building an extra REST gateway or depending on the Java JMS API.

**AMQP 1.0** is a wire-level messaging protocol with clients in many languages. We will use **Apache Qpid Proton Python** to send, **rhea Node.js** to receive, and **Artemis** as the broker.

```mermaid
flowchart LR
  P["Python producer<br/>Qpid Proton"] -->|"AMQP 1.0 / TCP"| A["ActiveMQ Artemis<br/>AMQP acceptor :5672"]
  A -->|"AMQP 1.0"| N["Node.js consumer<br/>rhea"]
  J["Java JMS service"] <-->|"Core or AMQP<br/>depends on Java client"| A
```

This lesson answers three questions: (1) did the client actually connect over **AMQP 1.0**, (2) did the message arrive at the **right queue or subscription**, and (3) after receiving it, did the **broker confirm and persist the state** as expected?

The lab outputs include a command queue `demo.jobs` (ANYCAST) and an event address `demo.events` (MULTICAST) with two dedicated receiving queues. This is a fixed topology to verify cross-language messaging without relying on broker destination auto-creation.

## 2. AMQP 1.0 Is Neither JMS Nor AMQP 0-9-1

| Concept | Nature | Implication When Choosing a Client |
|---|---|---|
| **AMQP 1.0** | Wire protocol: frames, links, message format, credit, disposition, settlement | Python, Node.js, .NET, or Java clients implementing the same standard can interoperate via a 1.0-capable broker |
| **JMS / Jakarta Messaging** | Java API: `Connection`, `Session`, `MessageProducer`, `MessageConsumer` | Using the same JMS API does not enforce the same wire protocol |
| **OpenWire** | Protocol tied to ActiveMQ Classic JMS clients | An OpenWire client does not become AMQP merely by changing a URL |
| **Artemis Core** | Native protocol of Artemis clients | A Java Artemis JMS client typically uses Core |
| **AMQP 0-9-1** | A different protocol version from AMQP 1.0 | Do not use standard `pika` or `amqplib` directly to connect to an AMQP 1.0 acceptor |

In practice, Python's `pika` and Node.js's `amqplib` normally speak **AMQP 0-9-1**. Those libraries are not directly compatible with an Artemis listener configured only for AMQP 1.0. Choose clients implementing the **matching protocol version**, such as `python-qpid-proton` and `rhea`.

| Language | Example AMQP 1.0 Client | Role |
|---|---|---|
| Python | Apache Qpid Proton (`python-qpid-proton`) | Producer, consumer, TLS |
| Node.js | rhea | Sender/receiver links, disposition |
| .NET | AMQPNetLite or a suitable AMQP 1.0 client | .NET integration |
| Java | Apache Qpid JMS | Uses JMS API while transmitting over AMQP 1.0 |

Check library versions and message-to-AMQP mapping before going to production; this table is a technology guide and does not guarantee every version implements every broker feature.

## 3. AMQP 1.0 Structure Directly Affects Operations

### 3.1. Connection → Session → Link

```mermaid
flowchart TD
    C["AMQP connection<br/>typically over TCP/TLS"] --> S["AMQP session"]
    S --> L1["Sender link<br/>target = demo.jobs"]
    S --> L2["Receiver link<br/>source = demo.jobs"]
    L1 --> T["Transfer / disposition / settlement"]
    L2 --> T
```

- **Connection:** protocol connection between two peers, optionally over TLS and SASL.
- **Session:** coordination context for links and frames; one connection can hold multiple sessions.
- **Sender link:** sends messages to a **target**.
- **Receiver link:** receives messages from a **source**.
- **Source/target address:** resource identifier string; the broker interprets it into an address/queue according to its rules.

Therefore, **a successful TCP connect is not enough**. A broker can accept the connection yet reject link attachment because the source/target does not exist, the routing type mismatches, or the user lacks consume permissions.

### 3.2. Link Credit Is Flow Control, Not Acknowledgment

A receiver grants **credit** allowing the sender to transfer a number of deliveries. Once credit reaches zero, the sender pauses until more credit arrives.

```text
Receiver grants credit = 3
Broker dispatches M1, M2, M3
Credit left = 0, broker waits for more credit

M1, M2, M3 may still be unacknowledged (unsettled).
```

A client with large credit can hold many **in-flight/unsettled** messages even while its business handler processes only one message at a time. Monitor credit, unsettled count, processing latency, and delivering counts; do not equate "ready queue depth dropped" with "workers finished processing."

### 3.3. Delivery Outcome and Settlement

| Concept | Meaning |
|---|---|
| **Transfer** | Transfers a delivery across a link |
| **Unsettled** | Delivery still requires state/settlement tracking between both peers |
| **Accepted** | Receiver accepts the delivery, usually confirming a delivery attempt |
| **Rejected** | Receiver rejects the delivery and may report an error reason |
| **Released** | Receiver returns the delivery without confirming completion |
| **Modified** | Receiver reports modified delivery state per AMQP |
| **Settled** | State tracking for that delivery on the link is finished |

A producer receiving an **Accepted outcome from the broker** only knows the broker accepted the send at the protocol level. **There is no guarantee a consumer has received it or completed business processing yet.** A consumer sending `Accepted` after processing is an independent event.

Not every `Rejected`, `Released`, or `Modified` outcome automatically leads to the same retry count, delay, or DLQ behavior: that also depends on Artemis/Classic policies and how the client configures settlement.

### 3.4. AMQP Messages Have Multiple Sections

| Section | Purpose | Cross-Language Notes |
|---|---|---|
| Header | `durable`, priority, TTL… | `durable` does not replace consumer ACK |
| Properties | `message-id`, `correlation-id`, `reply-to`, `content-type` | ID/UUID/string may map to different AMQP types |
| Application-properties | Business key/value pairs like `eventId`, `tenant` | Use consistent keys and data types |
| Body | `amqp-value`, `data`, `amqp-sequence` | JSON string differs from JSON bytes as a body type |
| Annotations | Message/delivery metadata | Some annotations are broker-specific |

**Do not assume `content-type: application/json` makes clients parse the body into a JavaScript/Python object automatically.** Both sides must agree on serialization and verify the actual body section.

## 4. Configuring ActiveMQ Artemis to Accept AMQP 1.0

### 4.1. Acceptor

In `etc/broker.xml`, configure an AMQP acceptor inside the **existing `<acceptors>` section**:

```xml
<acceptors>
  <acceptor name="amqp">
    tcp://0.0.0.0:5672?protocols=AMQP
  </acceptor>
</acceptors>
```

Do not declare two listeners on the same port if the broker configuration already binds `5672`. Artemis can support multiple protocols on the same acceptor if configured for them; when testing AMQP, verify that `protocols=AMQP` or a protocol list containing `AMQP` is set.

This is a plaintext example on a test network. For production, restrict bind addresses, enable TLS where required, and verify certificate/authentication policies.

### 4.2. Fixed Topology for the Experiment

Place under `<addresses>` in `broker.xml`:

```xml
<addresses>
  <address name="demo.jobs">
    <anycast>
      <queue name="demo.jobs"/>
    </anycast>
  </address>

  <address name="demo.events">
    <multicast>
      <queue name="demo.events.audit"/>
      <queue name="demo.events.metrics"/>
    </multicast>
  </address>
</addresses>
```

| Address | Binding | Routing Type | Meaning |
|---|---|---|---|
| `demo.jobs` | `demo.jobs` | ANYCAST | Messages enter one work queue; multiple workers compete to process them |
| `demo.events` | `demo.events.audit` | MULTICAST | Audit has its own backlog and ACKs |
| `demo.events` | `demo.events.metrics` | MULTICAST | Metrics has its own backlog and ACKs |

Note: producers send to an **address**; consumers receive from a **queue**. When multiple multicast queues match, each queue receives a reference/logical copy of the message; this does not mean the broker must store N full physical copies of the payload.

**Scope clarification:** Many raw AMQP senders only specify a target string rather than choosing a "JMS Topic" object type. For addresses that allow both ANYCAST and MULTICAST, the outcome also depends on AMQP terminus capabilities, default routing types, and broker settings. To prove fan-out cleanly, prefer a dedicated multicast address and inspect metrics on **both target queues**.

### 4.3. ActiveMQ Classic Also Supports AMQP, with Different Configuration

ActiveMQ Classic provides an **AMQP transport connector**; example `activemq.xml` snippet:

```xml
<transportConnectors>
  <transportConnector
      name="amqp"
      uri="amqp://0.0.0.0:5672"/>
</transportConnectors>
```

This AMQP connector differs from the OpenWire connector. Classic does not use Artemis's `<address><anycast>...` definitions. When moving the same AMQP 1.0 client between Classic and Artemis, re-test how sources/targets map to queues/topics, durable subscriptions, and redelivery/DLQ policies. **Wire protocol** compatibility does not mean the two brokers share identical **destination models and operational behavior**.

## 5. Cross-Language Lab: Python Producer and Node.js Consumer

### 5.1. Preparation

The Artemis broker must expose the AMQP port, have queue `demo.jobs`, and have a user with send/consume permissions. If authentication is enabled, set `BROKER_USER` and `BROKER_PASSWORD`. Ensure no other consumer is competing on the test queue.

Install libraries:

```bash
python -m pip install python-qpid-proton
npm install rhea
```

Pin verified dependency versions after testing. Installing `python-qpid-proton` may require matching wheels/binaries or build toolchains; package installation errors are not broker protocol errors.

### 5.2. Python Producer: `send_amqp.py`

```python
import json
import os
import sys
import uuid

from proton import Message
from proton.utils import BlockingConnection

url = os.getenv("AMQP_URL", "amqp://127.0.0.1:5672")
address = sys.argv[1] if len(sys.argv) > 1 else "demo.jobs"
event_id = str(uuid.uuid4())

options = {"timeout": 10}
user = os.getenv("BROKER_USER")
if user:
    options["user"] = user
    options["password"] = os.getenv("BROKER_PASSWORD", "")

connection = BlockingConnection(url, **options)
try:
    sender = connection.create_sender(address)

    payload = {
        "schemaVersion": 1,
        "eventId": event_id,
        "eventType": "ProcessOrder",
        "orderId": "O-1001",
    }

    message = Message(
        body=json.dumps(payload, ensure_ascii=False),
        durable=True,
        content_type="application/json",
        properties={
            "eventId": event_id,
            "eventType": "ProcessOrder",
        },
    )

    sender.send(message, timeout=10)
    print("Sent to", address, "eventId=", event_id)
finally:
    connection.close()
```

Technical notes:

- `create_sender(address)` attaches a sender link with target `demo.jobs`.
- Proton's `Message.properties` maps to **AMQP application-properties**, accessible in the Node client via `message.application_properties`.
- `body=json.dumps(...)` creates a **JSON string**, typically encoded as an `amqp-value` string; it **does not** automatically become a `data` section containing raw JSON bytes.
- `durable=True` expresses a durability preference when received by the broker; surviving crashes still depends on persistence and broker config.
- A successful `sender.send` does not confirm Node-side business logic finished. If unsure whether a prior send reached the broker after a network failure, never retry blindly without an idempotent `eventId`.

### 5.3. Node.js Consumer: `receive_amqp.js`

```javascript
"use strict";

const rhea = require("rhea");
const address = process.argv[2] || "demo.jobs";

const options = {
  host: process.env.AMQP_HOST || "127.0.0.1",
  port: Number(process.env.AMQP_PORT || "5672"),
  reconnect: false,
};

if (process.env.BROKER_USER) {
  options.username = process.env.BROKER_USER;
  options.password = process.env.BROKER_PASSWORD || "";
}

const connection = rhea.connect(options);
const receiver = connection.open_receiver({
  source: { address: address },
  autoaccept: false,
});

const timer = setTimeout(() => {
  console.error("Timeout waiting for message from " + address);
  process.exitCode = 1;
  receiver.close();
  connection.close();
}, 15000);

receiver.on("message", (context) => {
  const incoming = context.message;
  const props = incoming.application_properties || {};

  try {
    const body = JSON.parse(String(incoming.body));
    if (body.eventId !== props.eventId) {
      throw new Error("eventId mismatch between body and properties");
    }

    console.log(
      "Received from " + address +
      " eventId=" + body.eventId +
      " orderId=" + body.orderId
    );

    // In a real service, accept only after the business transaction succeeds.
    context.delivery.accept();
    clearTimeout(timer);
    receiver.close();
    connection.close();
  } catch (error) {
    console.error("Processing failure: " + error.message);
    context.delivery.release(); // Not ACKed; may be retried per broker policy
    clearTimeout(timer);
    process.exitCode = 1;
    receiver.close();
    connection.close();
  }
});

receiver.on("receiver_error", (context) => {
  console.error("AMQP receiver error:", context.receiver.error);
});
```

This sample deliberately **receives only one message and closes** to make observation easy. Real services keep connections/links open long-lived, bound concurrency, set sensible credit, and implement reconnect/graceful shutdown rather than opening a connection per message.

Here `autoaccept: false` lets code choose when to send `Accepted` after processing. In the demo, "processing" is just parsing and checking the event ID; with a database, commit the database successfully before sending `Accepted`, and design idempotency for crashes between the two steps.

### 5.4. Running and Comparing

Terminal A:

```bash
node receive_amqp.js demo.jobs
```

Terminal B:

```bash
python send_amqp.py demo.jobs
```

Example output:

```text
Python: Sent to demo.jobs eventId= 6db8...
Node:   Received from demo.jobs eventId=6db8... orderId=O-1001
```

Both sides use **two different runtimes/languages** over the same AMQP 1.0 wire protocol without needing a Java JMS client. A passing run proves connectivity, queue routing, `amqp-value` JSON string transfer, application-properties, and consumer `Accepted` in this scenario; it does not by itself prove all message formats, crash recovery, high availability, or subscription semantics behave identically.

To test redelivery on a test broker, replace `context.delivery.accept()` with `context.delivery.release()` and run a subsequent consumer. Inspect whether the broker redelivers and check retry counts, delays, and DLQ behavior per policy. **`Released` is not a "force to DLQ" command.**

## 6. Extension: One AMQP Producer Fanning Out to Two MULTICAST Queues

With the `demo.events` topology declared, run two Node.js consumers (each targeting a specific queue):

```bash
node receive_amqp.js demo.events::demo.events.audit
node receive_amqp.js demo.events::demo.events.metrics
```

The `address::queue` syntax is Artemis's **Fully Qualified Queue Name (FQQN)**, allowing a receiver link to read a specific queue under an address. Then send:

```bash
python send_amqp.py demo.events
```

When the broker routes the event via MULTICAST, audit and metrics each receive a logical copy; ACKing audit does **not** ACK metrics.

| Time | Queue `demo.events.audit` | Queue `demo.events.metrics` |
|---|---|---|
| Before publish | No test event | No test event |
| Publish `E42` via MULTICAST | Holds reference `E42` | Holds reference `E42` |
| Audit accepts | `E42` ACKed in audit | `E42` still in metrics |
| Metrics accepts | Completed | `E42` ACKed in metrics |

**Practical verification:** targeting `demo.events` in a raw AMQP sender does not automatically express all JMS Topic semantics. If only one queue receives the message or neither does, inspect actual routing types, queue bindings, filters, auto-create settings, and protocol managers; do not trust a "send successful" log alone. Check `MessagesAdded` on each queue and log `eventId` in both consumers.

### 6.1. Pre-Created Queues and Durable AMQP Subscriptions Are Not Identical

The experiment uses **pre-defined multicast queues** that remain present while consumers are offline. This retains backlog according to queue lifetime/policies.

An AMQP receiver attaching to a multicast address and disconnecting **does not automatically become a durable subscription**. To use durable subscriptions over AMQP links, you must align source/terminus durability attributes, link identity, how the broker names subscription queues, detach lifetime, and reconnect behavior. Test the exact library, broker version, filters, and durable-queue creation permissions.

If a business requirement states "offline Analytics service must still receive all matching events," an operations-managed fixed durable queue can be easier to monitor than dynamic subscriptions; either choice must be verified with offline/reconnect and persistence tests.

## 7. Cross-Language Message Schema Design

Example message body for Python, Node, and Java services:

```json
{
  "schemaVersion": 1,
  "eventId": "evt-42",
  "eventType": "OrderCreated",
  "occurredAt": "2026-11-17T07:00:00Z",
  "orderId": "O-1001",
  "tenant": "vn"
}
```

Alongside AMQP `content-type=application/json` and application-properties `eventId` and `eventType`, the contract should specify:

1. **Encoding:** UTF-8 JSON; state explicitly whether the body section is `amqp-value` containing a string or `data` containing bytes. Receiver code must handle the exact type.
2. **ID:** `eventId` is a business ID stable across retries; do not regenerate it randomly on retries of the same event. AMQP `message-id` may carry a different ID.
3. **Version:** `schemaVersion` supports backward-compatible field evolution.
4. **Timestamps:** UTC timestamps with explicit timezone.
5. **Numeric types:** JSON integers exceeding JavaScript's safe integer range must be transmitted as strings/decimals per schema.
6. **Binary and UUID:** AMQP has native binary/UUID types; a JSON string UUID does not automatically become an AMQP UUID; selectors/filters must match exact types.
7. **Null:** a missing property differs from an existing property with a null value during predicate evaluation.

When using Qpid JMS Java to speak AMQP 1.0 with the broker, `TextMessage`, `BytesMessage`, `MapMessage`, and JMS headers map to AMQP sections per provider rules. Do not assume every AMQP `data` section becomes a JMS `TextMessage` or every Artemis header is preserved. For strict schemas, write contract tests from **both sides**.

### 7.1. Minimum Serialization Tests

| Data | Python Producer | What Node Must Verify |
|---|---|---|
| Vietnamese Unicode | `"Đã thanh toán"` | Preserves exact characters after decoding |
| Very large integer | `"9007199254740993"` as string | No precision loss via `Number` |
| Optional property | `tenant` omitted | Not confused with `tenant="vn"` |
| Date | ISO 8601 UTC | Parsed in proper timezone |
| Byte body | Binary JSON/Protobuf | Uses a bytes decoder rather than blind `String(body)` |
| Unknown schema version | `schemaVersion=99` | Rejects/quarantines per policy instead of silently misprocessing |

## 8. Settlement, Transactions, and Business Reliability

Message flow through the broker:

```mermaid
sequenceDiagram
  participant P as Python producer
  participant B as Broker
  participant N as Node consumer
  participant D as Database
  P->>B: Transfer E1
  B-->>P: Accepted for send
  Note over B: E1 queued per policy
  B->>N: Transfer E1
  N->>D: Write result
  D-->>N: Commit succeeded
  N-->>B: Accepted for receive
  Note over B: E1 acknowledged on queue
```

**Two different `Accepted` outcomes:** broker `Accepted` to the sender does not guarantee the consumer's DB has committed; consumer `Accepted` does not become atomic with a DB transaction merely because of code ordering.

### 8.1. Case Requiring Duplicate Protection

```text
1. Node receives E1.
2. Node commits DB successfully.
3. Node crashes before Accepted is recorded by the broker.
4. Broker redelivers E1 to another consumer.
5. The new consumer may repeat side effects if it does not check eventId.
```

A standard defense: store `eventId` with a unique constraint inside the **same DB transaction** as the business update; if the event was already processed, skip side effects and accept the current delivery. If calling external payment/email APIs, add downstream idempotency or an appropriate orchestration workflow.

### 8.2. Retries and DLQ

In Artemis, redelivery delay, max delivery attempts, and DLQ are usually configured in `address-settings`:

```xml
<address-settings>
  <address-setting match="demo.jobs">
    <redelivery-delay>1000</redelivery-delay>
    <max-delivery-attempts>5</max-delivery-attempts>
    <dead-letter-address>DLQ</dead-letter-address>
  </address-setting>
</address-settings>
```

Place this inside the corresponding `<address-settings>` section of `broker.xml`. **A matching DLQ queue/binding must exist** or dead-letter auto-creation must be enabled; `dead-letter-address` alone is not enough to ensure failed messages can be inspected.

When testing with rhea `release()`, check how the broker actually counts retries/delivery attempts. AMQP `Released`/`Modified` dispositions, closing an unacknowledged connection, and explicit application rejections do not necessarily follow identical paths. Do not claim "releasing 5 times always sends to DLQ" without verifying broker metrics and logs.

### 8.3. Producer Retries Under Uncertain Outcomes

If the broker receives a message and the socket drops before the producer sees `Accepted`, the client may not know whether the message was enqueued. Blindly retrying can generate duplicate business events. Producer designs should use a **stable `eventId`**, an outbox when consistency with a database is needed, and tracking of accepted/unsettled state across reconnects.

AMQP 1.0 supports protocol-level transactions, though practical support and DB/XA integration vary by client/broker. Do not assume every `sender.send` or `delivery.accept` forms a distributed transaction.

## 9. TLS, SASL, and Broker Authorization

AMQP 1.0 supports authentication exchange via **SASL** and transport security via **TLS**; these two layers have distinct responsibilities:

| Layer | Function | What to Verify |
|---|---|---|
| TLS | Encrypts traffic, verifies certificates/hostnames | CA, SAN, expiry, client truststore configuration |
| SASL | Authenticates client identity | Mechanisms like PLAIN/EXTERNAL per broker, credentials |
| Authorization | Send, consume, create address/queue permissions | Role ACLs on target addresses/queues |

SASL **PLAIN does not encrypt passwords on its own**; run it over a TLS channel on untrusted networks. Never disable CA/hostname verification just to make a production check pass.

**Illustrative** Artemis TLS acceptor example using a placeholder secret:

```xml
<acceptor name="amqps">
  tcp://0.0.0.0:5671?protocols=AMQP;sslEnabled=true;keyStorePath=/etc/artemis/broker.p12;keyStoreType=PKCS12;keyStorePassword=CHANGE_ME
</acceptor>
```

Never store real passwords in source code; use environment-appropriate secret management / credential stores. The broker certificate must match the hostname clients connect to.

Example configuring Proton Python to verify CA and hostname:

```python
from proton import SSLDomain
from proton.utils import BlockingConnection

tls = SSLDomain(SSLDomain.MODE_CLIENT)
tls.set_trusted_ca_db("/etc/app/certs/company-ca.pem")
tls.set_peer_authentication(SSLDomain.VERIFY_PEER_NAME)

connection = BlockingConnection(
    "amqps://broker.example.com:5671",
    ssl_domain=tls,
    user="orders-producer",
    password="READ_FROM_SECRET_MANAGER",
    timeout=10,
)
```

`READ_FROM_SECRET_MANAGER` marks where the value must come from a secret manager, not a literal password. Client and broker must align on TLS configuration and library versions. For Node.js, verify how rhea accepts TLS and CA options in the deployed version.

**Least-privilege authorization:** the Python producer needs `send` on the address; the Node worker needs `consume` on its queue; only services permitted to create dynamic subscriptions should get queue/address creation rights. With pre-created demo queues, removing queue creation permissions prevents client typos from creating unintended resources.

## 10. Troubleshooting Multi-Language AMQP 1.0 Issues

| Symptom | Common Cause | How to Check |
|---|---|---|
| Handshake/framing failure | Using an AMQP 0-9-1 client against an AMQP 1.0 listener | Check `pika/amqplib` vs. Proton/rhea libraries |
| TCP connects, but link attach fails | Invalid/missing source/target or missing permissions | Inspect address, FQQN, ACL, auto-create policy |
| TLS handshake failure | Mismatched CA, hostname, TLS version, or client certificate | Check SAN, CA, handshake logs |
| Python send succeeds, Node receives nothing | Message not routed to target queue or another consumer took it | Inspect queue bindings, routing type, `MessagesAdded` |
| One of two groups misses events | Missing multicast binding or event filter mismatch | Verify routing type, queue list, and filters |
| Body fails to parse | AMQP `data` vs. `amqp-value`, inconsistent schema | Log body section/type and content-type |
| Consumer "hangs" | Zero credit, detached link, no events, or blocking handler | Credit, unsettled count, consumer count, link logs |
| Duplicate messages after reconnect | ACK not applied or producer retried uncertain outcome | Event ID, delivery state, application idempotency |
| Failing messages do not reach DLQ | Mismatched address-settings or missing DLQ binding | Check address-settings, retry counts, DLQ queue |
| Classic ↔ Artemis migration behaves differently | Same protocol, different destination semantics | Test source/target, durable subscriptions, routing, DLQ |

**Useful logs** without exposing payloads or credentials: timestamp, AMQP protocol, broker endpoint, connection/link ID, source/target, `eventId`, schema version, outcome, duration, redelivered flag, and error class. Combine with broker metrics such as `MessagesAdded`, `MessageCount`, `DeliveringCount`, `MessagesAcknowledged`, and DLQ counts **per queue**.

## 11. Recommended Integration Test Suite

| Test Case | Action | Pass Criteria |
|---|---|---|
| Basic queue | Python sends `E1`, Node receives on `demo.jobs` | Exact body and application-properties, accept succeeds |
| Data type interop | Unicode JSON, big integers, byte bodies | Decoders honor schema without data corruption |
| Fan-out | Python sends one event to `demo.events` | Both audit and metrics queues receive under MULTICAST routing |
| Offline subscriber | Stop Node, publish, then reconnect to fixed queue | Backlog retained per storage/TTL policy |
| Crash before Accepted | Kill process mid-processing | Message can be redelivered; handler is idempotent |
| Retry and DLQ | Produce repeatedly failing messages | Observed expected retry delay and dead-letter destination |
| Permissions | Send-only client attempts to consume | Broker rejects consumption |
| TLS | Client uses wrong CA/hostname | Connection rejected |
| Flow control | Slow down handler, increase message rate | Unsettled/credit and memory stay bounded |
| Broker restart | Send durable message then restart | Message preserved per persistence config |

Do not measure send/receive speed alone. To evaluate operational reliability, measure **ACK rate**, p95/p99 latency, backlog depth, redelivery rate, DLQ arrivals, duplicate `eventId` occurrences, and reconnect/failover duration.

## 12. Applied Questions

1. Why can Python `pika` not talk directly to an Artemis acceptor configured only for AMQP 1.0, even though both say "AMQP"?
2. If Qpid Proton sends a JSON string while a Node receiver expects a binary `data` section, how would you align the schema and write the decoder?
3. Artemis has two multicast queues under one address. Why is an AMQP sender merely targeting that address name not enough to conclude both queues receive every message?
4. A Node consumer committed to the database and crashed before `delivery.accept()`. What can happen, and how do you prevent duplicates?
5. The broker returned `Accepted` to the Python producer. Can you infer Node finished processing? Identify the two distinct confirmation points.
6. When an AMQP receiver goes temporarily offline, why does that link not automatically behave as a durable subscription? Explain how fixed queues work and what must be tested for durable links.
7. Which metrics/logs would you pick to distinguish "message never routed to queue" from "message dispatched but not yet ACKed"?

## 13. References

- [OASIS AMQP 1.0 Specification](https://docs.oasis-open.org/amqp/core/v1.0/os/amqp-core-overview-v1.0-os.html) — links, transfers, deliveries, and settlement model.
- [Apache ActiveMQ Artemis — AMQP](https://artemis.apache.org/components/artemis/documentation/latest/amqp.html) — acceptor configuration and AMQP features.
- [Apache ActiveMQ Artemis — Protocols and Interoperability](https://artemis.apache.org/components/artemis/documentation/latest/protocols-interoperability.html) — multi-protocol support on the broker.
- [Apache ActiveMQ Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html) — anycast, multicast, queues, and FQQN.
- [Apache ActiveMQ Classic — AMQP](https://activemq.apache.org/components/classic/documentation/amqp) — AMQP transport in Classic.
- [Apache Qpid Proton Python](https://qpid.apache.org/proton/) — AMQP 1.0 library and API documentation.
- [rhea Node.js AMQP 1.0 client](https://github.com/amqp/rhea) — connection, link, and message disposition APIs.

**Remember:** AMQP 1.0 enables **Python, Node.js, and Java applications to interoperate through the same broker**, but correctness still depends on **matching protocol versions, proper addresses/routing, agreed message schemas, and business-aligned ACK/settlement**. Start with explicitly declared queues, verify cross-language behavior, and only then expand to multicast, durable subscriptions, TLS, and HA.
