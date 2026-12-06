# Batching, Credits, and Flow Control in the Stream Protocol

A system capturing every order event can generate hundreds of thousands of messages per second. Using RabbitMQ Streams with the **Stream Protocol** lets applications record data as an *append-only log*, store/replay by offset, and optimize transfer via **batching**. However, configuring `batchSize=1000`, raising **credits**, or enabling Zstd compression without understanding each parameter's scope can inflate memory, delay confirmations, stall consumers, or cause inconsistency during retries.

Suppose a producer generates 20,000 events/second while a consumer sustainably commits only 8,000 events/second. Even if the broker keeps up with writes, the **backlog grows by roughly 12,000 events/second**. Batching reduces per-request overhead, yet **cannot eliminate a processing speed mismatch**. Credit-based flow control stops each side from sending unboundedly in its own way; retention, capacity, backpressure, and lag monitoring still require a complete design.

This lesson belongs to the **Streams** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, covering asynchronous messaging with RabbitMQ, exchanges/queues/bindings/routing, Java and Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations. Here we focus on the **native RabbitMQ Stream Protocol** and **RabbitMQ Stream Java Client**, clearly distinguishing their mechanics from AMQP 0-9-1/1.0 so you can configure and validate load with evidence.

**Version baseline:** Java API illustrations are based on the **RabbitMQ Stream Java Client 1.13.1** guide and the **RabbitMQ 4.4** Stream Plugin docs at the time of writing (28/11/2026). Defaults and APIs can change; always record your exact RabbitMQ server/stream client releases and verify against the [official documentation](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/). This material is a design/lab guide and **does not claim to have benchmarked a real production cluster**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **producer frame batching**, **sub-entry batching**, and **broker chunking**, and why they are not identical.
2. Distinguish **publisher-side flow control** (`stream.initial_credits`, `stream.credits_required_for_unblocking`), **client `maxUnconfirmedMessages`**, and **consumer chunk credits**.
3. State accurately that **1 consumer credit allows the broker to send 1 chunk**, where a chunk may hold from one to thousands of messages.
4. Choose `batchSize`, `batchPublishingDelay`, `subEntrySize`, `Compression`, and `maxUnconfirmedMessages` according to throughput, latency, bytes, memory, and recovery.
5. Explain why **sub-entry batching can introduce duplicates even when stream producer deduplication is enabled**, and distinguish it from normal publishing-frame batching.
6. Use `ConsumerFlowStrategy.creditOnChunkArrival` and `creditWhenHalfMessagesProcessed`, calling `context.processed()` at the right time.
7. Separate **consumer credits** from **offset tracking** and **business commits**, designing proper error handling, replay, and idempotency.
8. Write Java Stream Client producer/consumer examples with backpressure, async confirmations, bounded processing, and benchmarks.
9. Read signals to pinpoint whether a bottleneck lies in the **publisher**, **broker/replication**, **network**, **consumer**, **offset lag**, or **compression CPU**.
10. Build a lab to tune one parameter at a time, inject faults, and execute runbooks when credits stall, memory spikes, or streams lag.

## 2. First: A RabbitMQ Stream Is a Log, Not a Typical Work Queue

Streams have retention and offsets. When a consumer reads a message, it **does not delete the message from the log** as classic/quorum work queues typically do. Multiple consumer groups can replay offsets independently. Retention/segment settings dictate how long data survives, **regardless of whether consumers have read it**.

| Property | Classic/quorum work queue (typical AMQP 0-9-1) | Stream with Stream Protocol |
| --- | --- | --- |
| Data organization | Ready/unacked messages then ACK/reject; usually removed after ACK | Append-only log + offsets, retention |
| Consumer progress | Delivery ACK/NACK; prefetch bounds unacked deliveries | Offsets/tracking; **consumer credits granted per chunk** |
| Broker delivery unit | AMQP deliveries | Stream protocol frames with chunks |
| Reusing messages | Replay requires DLX/requeue or separate store | Re-read retained offsets |
| High-throughput optimizations | Publish/confirm batching and topology choices | Publishing frame batches, broker chunks, sub-entry batching/compression |
| Data after read | Usually removed upon ACK | Remains in stream until retention/truncation |
| Order management | Queue/order + concurrency/requeue | Offset order per stream/partition; multi-threaded processing can still reorder business effects |

**Do not use `channel.basicQos(50)` or AMQP 0-9-1 `@RabbitListener` examples as direct models for Stream Protocol credits.** They belong to a different protocol and code path. A stream can be accessed over multiple protocols, yet **the chosen protocol dictates the API and flow-control semantics**.

### Stream Plugin and Listener

RabbitMQ ships the `rabbitmq_stream` plugin; enable it if not already active. The Stream Protocol typically uses **TCP 5552** and TLS listener **5551**; **AMQP 0-9-1 ports 5672/5671 are not Stream Protocol ports**.

```bash
# Inspect on lab broker:
rabbitmq-plugins list -e
rabbitmq-diagnostics listeners

# Only if operator is permitted to enable stream protocol in lab:
rabbitmq-plugins enable rabbitmq_stream
```

On Kubernetes or managed brokers, check service ports, TLS/advertised host/port, vhost permissions, connectivity to the stream leader for publishing, and nodes hosting replicas for consuming. Never expose lab `guest/guest` credentials to the Internet or production.

## 3. Three Layers of Batching — Similar Names, Different Effects

```mermaid
flowchart LR
    APP["App events E1..E1000"] --> PF["Client publishing frames / batchSize"]
    PF --> SE["Optional sub-entry batching / subEntrySize > 1"]
    SE --> BR["Stream broker / append + replication"]
    BR --> CH[("Chunks on disk and wire")]
    CH --> C["Consumer subscription / chunk credits"]
    C --> PROC["Per-message processing + offset checkpoint"]
```

| Layer | Controlled By | Unit | Primary Knobs | Note |
| --- | --- | --- | --- | --- |
| **Publishing frame batching** | Stream client producer | Multiple messages in one publishing request/frame | `batchSize`, `batchPublishingDelay` | Cuts network/protocol overhead; can add wait time for lone messages |
| **Sub-entry batching** | Producer | Multiple messages **inside one sub-entry** | `subEntrySize > 1` | Boosts throughput, changes deduplication and recovery granularity |
| **Sub-entry compression** | Producer client + consumer client | A group of sub-entries/messages | `compression` with `subEntrySize > 1` | Compresses/decompresses on clients; saves disk/network at CPU/heap cost |
| **Broker chunks** | Stream broker | Storage and dispatch unit holding many messages | Broker-managed ingress/chunking | **One consumer credit equals one chunk**, not one message |
| **Application processing batch** | Business consumer | N messages per transaction or internal queue | Batch commit size, worker pool | Does not alter Stream Protocol credits unless paired with a matching feedback strategy |

**Never assume `batchSize=100` means the broker delivers exactly 100 messages per consumer credit.** The broker can merge publishes and write chunks of different sizes; a single chunk holds anywhere from one to thousands of messages depending on ingress traffic. One consumer credit grants permission to **dispatch one chunk**.

### A Thought Experiment

Suppose a producer sends 1,000 messages:

```text
Producer:
  batchSize=100 -> may group roughly 10 publishing frames
  subEntrySize=1 -> each message keeps its own entry

Broker:
  may pack multiple publish frames into disk chunks
  (purely illustrative: chunk#1=240 messages,
   chunk#2=260, chunk#3=500)

Consumer:
  initialCredits=2 -> broker can deliver the first 2 chunks
  => in this example consumer receives 500 messages total,
     NOT just 2 messages.
```

The numbers 240/260/500 are **purely illustrative**; the broker has no fixed rule closing chunks at 100/250/500 messages. To measure real behavior, use Stream PerfTest and metrics on your target version.

## 4. Publishing Frame Batching: Lower Overhead, More Wait Time

The Stream Java Client exposes producer knobs (defaults per client guide 1.13.1):

| ProducerBuilder | Documented Default | Meaning |
| --- | --- | --- |
| `batchSize` | **100** | Maximum messages accumulated per frame/batch |
| `batchPublishingDelay` | **100 ms** | Max wait to flush an incomplete batch |
| `subEntrySize` | **1** | 1 disables sub-entry batching |
| `compression` | `Compression.NONE` | No sub-entry compression |
| `maxUnconfirmedMessages` | **10,000** | Cap on unconfirmed messages inside the Java producer |
| `confirmTimeout` | **30 s** | Timeout before client reports unconfirmed timeout status |
| `enqueueTimeout` | **10 s** | Wait time when producer buffer is full; then callback gets negative status |
| `retryOnRecovery` | **true** | Client may republish unconfirmed messages after connection recovery |

These are **defaults of the referenced Java Client**, not fixed Stream Protocol properties or rules for every Go/.NET/Python library. `batchPublishingDelay` is the publish-frame accumulation delay—**not a broker delay holding back delivery to consumers**.

### Flush Triggers Typically Follow Two Conditions

```text
If in-memory queue reaches batchSize:
    build/send publishing frame (subject to client scheduling)
If batchSize not yet reached and batchPublishingDelay elapses:
    flush partial batch
```

This creates trade-offs:

- **Large batches:** lower per-message overhead and typically higher throughput under steady load, yet slow to fill at low ingress; can raise p99 latency and memory usage.
- **Small batches:** low wait time, fitting latency-sensitive notifications; higher network and callback overhead.
- **Overly short delay:** many tiny frames, increasing CPU and network overhead.
- **Overly long delay:** lone events sit waiting inside the client; process shutdown before flush widens the UNKNOWN/outstanding window.

**There is no single "best" `batchSize`.** Measure throughput and latency across sparse, steady, and bursty loads; tune size and delay to your SLO, not peak synthetic throughput alone.

### Example: Varying Message Arrival Rates

With `batchSize=500`:

| Ingress | Theoretical Time to Fill 500 Messages at Steady Rate | Practical Reality |
| --- | --- | --- |
| 50 msgs/s | 10 s | `batchPublishingDelay` flushes much sooner |
| 5,000 msgs/s | 100 ms | Size and delay triggers occur close together |
| 50,000 msgs/s | 10 ms | Size threshold hits well before delay |

The formula `batchSize / messageRate` only estimates batch fill time at uniform rates—it **does not predict end-to-end p99 latency**, which also depends on JVM scheduling, compression, backpressure, broker disk/replication, and consumer lag.

## 5. Sub-Entry Batching: Optimizing at the *Entry* Level

Unlike publishing-frame batching, `subEntrySize > 1` packs **multiple messages inside a single sub-entry** of a publishing frame. A sub-entry shares one publishing ID (for deduplication purposes) and is stored/read as a group at the storage layer, though consumer applications still receive individual messages.

```text
Frame batching (batchSize=4, subEntrySize=1):
  Frame F1: [E1] [E2] [E3] [E4]

Sub-entry batching (batchSize=4, subEntrySize=2):
  Frame F1: [E1|E2] [E3|E4]
             slot1   slot2

Broker chunks:
  can hold multiple appended frames/sub-entries.
```

**Do not enable sub-entry batching just to get batching:** `batchSize` already batches multiple publish messages into one frame with `subEntrySize=1`. For workloads needing **strict per-message publishing-ID deduplication**, keeping `subEntrySize=1` is far easier to reason about.

### Why Can Sub-Entry Batching Weaken Deduplication?

RabbitMQ Stream publisher deduplication relies on **producer name + strictly increasing publishing ID**. When multiple messages share one sub-entry, the group shares one ID at the storage/recovery layer; if confirms are lost or retries happen mid-flight, the system cannot always distinguish individual message outcomes by ID as when each message is its own entry. The Java Client docs state explicitly: **deduplication is not guaranteed when using sub-entry batching**.

For example:

```text
E100..E109 -> sub-entry S (10 messages)
Broker may persist S, yet confirm is lost.
Producer recovers and retries part/group S.

Do not assume "producer has a name so E100..E109
can never duplicate," because dedup granularity changed.
```

Sub-entry batching suits high-throughput event logging or analytics where **at-least-once + idempotent consumers** are acceptable, provided you test integrity and duplicate windows on your release. If each event represents a financial transaction, prioritize correctness and event-ID idempotency over sub-entry packing.

## 6. Compression: Trading CPU and Latency for Disk and Network Savings

Options in the Stream Java Client:

| Algorithm | Trade-Off Hint | Characteristics |
| --- | --- | --- |
| `NONE` | Simple baseline, low CPU | No compression byte savings |
| `GZIP` | Usually strong ratio, higher CPU | Built into the JDK |
| `SNAPPY` | Favors encode/decode speed | Useful when CPU-bound on repetitive payloads |
| `LZ4` | Balances throughput and ratio by workload | Requires client codec support |
| `ZSTD` | Strong compression ratio and speed balance on similar payloads | Uses CPU/heap and appropriate codec library |

**Sub-entry compression runs on the clients:** the publisher compresses a batch of messages into a sub-entry, the broker stores the compressed bytes untouched, and the consumer library decompresses the batch before handing messages to the application. The server does not decompress events and recompress per consumer.

### Payload Characteristics Determine Effectiveness

- Repeated-schema JSON with recurring fields → usually benefits noticeably from batch compression.
- Already-compressed payloads (JPEG, gzipped JSON, high-entropy Protobuf) → minimal gain.
- Tiny payloads at low traffic → waiting to batch can hurt latency more than byte savings help.
- Sensitive multi-tenant payloads → consider compression boundaries and avoid mixing secrets from different trust domains in one compressed batch if side channels matter to your threat model.
- Codec absent in another client language → consumers on other platforms may fail to decode; **verify cross-language interoperability** before enabling on shared streams.

**There is no "free compression":** measure publisher CPU, consumer CPU, heap, wire bytes in/out, storage growth, and p95/p99 latency together.

### Why Are Size Guardrails Needed?

A small compressed batch can decompress into a very large payload. Depending on API and release, the Java Stream Client exposes caps on **uncompressed sub-entry batches** and total uncompressed chunk data; the broker enforces limits as well. If the broker accepts a larger group than a consumer allows, the producer succeeds while the consumer **repeatedly fails decompression**. Before raising limits, audit publisher, broker, consumer, heap, and codec caps—never just bump `stream.frame_max`.

## 7. Publisher-Side Credits: Protecting the Broker

The Stream Protocol enforces **publisher flow control** for connections publishing too fast. Because the broker must **write and replicate** incoming messages, it bounds the number of **outstanding/unconfirmed** messages. This protects the broker, not consumer processing speed.

Per [RabbitMQ Stream Plugin — Flow Control](https://www.rabbitmq.com/docs/stream#flow-control), broker options (RabbitMQ 4.4):

| Broker Setting | Documented Default | Scope |
| --- | ---: | --- |
| `stream.initial_credits` | **50,000** | Unconfirmed publisher messages allowed before blocking the connection |
| `stream.credits_required_for_unblocking` | **12,500** | Confirmations needed before unblocking the publisher connection |

Illustrative `rabbitmq.conf` snippet **only after benchmarking**:

```ini
# RabbitMQ Stream Protocol producer flow control.
# Do NOT treat these numbers as general recommendations.
stream.initial_credits = 100000
stream.credits_required_for_unblocking = 25000
```

The docs warn that higher values can raise throughput **at the cost of higher memory usage, or even broker crashes** under adverse conditions. Lower values help clusters with many moderate-rate publishing connections stay stable.

**Specifically:** those two settings **apply only to publishers and do not control consumer chunk credits**. If a consumer runs out of credits and stops receiving messages, raising `stream.initial_credits` from 50,000 to 100,000 **will not fix it**.

### Publisher Flow When Hitting the Credit Ceiling

```mermaid
sequenceDiagram
    participant P as Stream producer connection
    participant B as RabbitMQ stream broker
    participant D as Disk + replicas
    P->>B: Publish batches E1..EN
    B->>D: Persist/replicate messages
    Note over B: Outstanding unconfirmed count grows
    B-->>P: Credit budget exhausted: block producer ingress
    D-->>B: Committed/confirmed entries
    B-->>P: Publisher confirmations
    Note over B: Enough confirmations to unblock
    B-->>P: Allow publishing to resume
```

The credit ceiling and unblock threshold prevent publishers from exhausting broker memory when storage or replication slows down. Brokers also enforce **other limits** like memory/disk alarms, frame size limits, and connection caps. Do not assume raising credits overrides resource alarms.

### Pinpointing the Real Bottleneck

| Observation | Likely Cause | What to Verify Next |
| --- | --- | --- |
| Outstanding unconfirmed grows, confirm p99 rises | Broker replication/disk or leader is slow | Disk latency, stream replicas, alarms, leader changes |
| Connection frequently blocked / flow-controlled | Publish rate exceeds persist capacity or credits are tight | Broker throughput, credit defaults, producer count |
| Client `Producer#send` blocks before broker credit ceiling | **Client-side `maxUnconfirmedMessages`** reached | Java Client in-flight count and callback rate |
| Publishing is healthy yet consumer lag climbs | Downstream reading/processing is slow | Consumer credits, processing latency, offset checkpoints |
| Compression CPU high despite light network | Codec/sub-entry too CPU-heavy | Compression ratio, encode/decode time |

Never diagnose a bottleneck from an ingress throughput chart alone; inspect **unconfirmed counts**, confirmation latency, broker persistence/replication, and consumer lag together.

## 8. Java Producer Limit: `maxUnconfirmedMessages` Is Not Broker Credit

The Java Stream Client exposes `ProducerBuilder.maxUnconfirmedMessages(...)` (documented default **10,000**) to cap **messages enqueued/published but not yet confirmed** per producer object. Once reached, `Producer#send` can block waiting for room; `enqueueTimeout` bounds that wait and can trigger negative confirmation callbacks.

This is an **application-side guardrail**, distinct from the broker's `stream.initial_credits`.

```text
Application / Stream Java Client:
  Producer.maxUnconfirmedMessages = 2000
     |
     v
  Memory/inflight + publishing frames + confirm callbacks
     |
     v
RabbitMQ Stream Protocol connection:
  stream.initial_credits = 50000 (server default)
     |
     v
  Stream leader -> replicas/disk
```

In a benchmark with **one producer** and no other bottleneck, a client limit of 2,000 throttles before the server's 50,000 credit limit. However, if **multiple producer objects share one Stream connection**, their combined outstanding messages can trip server flow control first; **do not treat `min(2000, 50000)` as a universal rule across topologies**.

### Sizing Messages and Bytes Budgets

A useful estimate for logical in-flight payload data:

\[
\operatorname{inflightPayloadBytes}
\approx
\operatorname{outstandingMessageCount}
\times \operatorname{meanPayloadBytes}
\]

Example with a 2,000-message cap and 4 KiB average payload:

\[
2000 \times 4096 = 8{,}192{,}000 \text{ bytes}
\approx 7{,}81\ \text{MiB}
\]

This covers payload bytes only—**excluding** Java objects, callbacks, encoded frames, Netty buffers, retained copies, TLS, compression workspaces, metadata, and heap overhead. If payload sizes range from 0.5 KiB to 2 MiB, **counting messages alone is not enough to protect memory**; enforce byte-based budgets and max individual message sizes.

### Why Producer Callbacks Are Also Part of Backpressure

Confirmation callbacks typically run on client/connection I/O threads. If a callback runs slow DB writes or blocking HTTP calls:

- Publisher confirmations drain more slowly than expected.
- The in-flight table holds entries longer, causing `maxUnconfirmedMessages` to saturate easily.
- The client connection or `Environment` can stall.
- Latency gets misdiagnosed as "slow broker" when callback CPU/I/O is the real bottleneck.

**Rule:** keep callbacks lightweight (recording metrics or updating state) or hand durable persistence off to a **bounded** executor/queue. Never use an unbounded async task queue merely to keep `send` non-blocking.

## 9. Consumer-Side Credits: 1 Credit = **1 Chunk**

Per [RabbitMQ Stream Plugin — Consumer Credit Flow](https://www.rabbitmq.com/docs/stream#consumer-credit-flow), when a consumer subscribes, the client grants a number of **initial credits**. The broker deducts one credit **each time it dispatches one chunk**, stopping dispatch once the subscription reaches zero credits.

A chunk is the broker's storage and transfer unit, holding **from one to several thousand messages** depending on ingress. Thus:

\[
\operatorname{maxChunksDispatchableBeforeTopup}
=\operatorname{initialCredits}
\]

not:

\[
\operatorname{maxMessagesDispatchableBeforeTopup}
=\operatorname{initialCredits}
\]

### Illustrative Example

```text
Subscription initial credits: 5
Broker chunks:
  C1 = 120 messages
  C2 = 300 messages
  C3 = 250 messages
  C4 = 10 messages
  C5 = 800 messages

Broker can dispatch 5 chunks:
  total = 1480 messages
  credits remain = 0

If consumer/client grants no more credits:
  broker stops sending new chunks to this subscription.
```

This is an arithmetic illustration, not a fixed chunk-size rule. When a consumer processes slowly, messages **already delivered into the JVM yet uncommitted to business storage** can reach thousands even with `initialCredits = 5`.

### Credit Lifecycle

```mermaid
sequenceDiagram
    participant C as Stream Consumer Client
    participant B as Broker stream subscription
    participant APP as Business handler
    C->>B: Subscribe(initialCredits = 3)
    B-->>C: Chunk #1 (credit -> 2)
    B-->>C: Chunk #2 (credit -> 1)
    C->>APP: Decode messages in received chunks
    APP-->>C: Processing progress / processed()
    C->>B: Credit replenishment per strategy
    B-->>C: Chunk #3 and more (as credits allow)
```

**The application does not send one credit per processed message.** Credit replenishment operates **at the chunk level**, governed in the Java client by `ConsumerFlowStrategy`. A strategy replenishing when a **chunk arrives** favors throughput, whereas replenishing only once **a portion of messages are processed** tracks actual processing progress more closely.

### Default and Custom Flow Strategies in the Java Client

The Java Stream Client 1.13.1 guide documents:

| Consumer Setting | Documented Default | Meaning |
| --- | --- | --- |
| `flow.initialCredits` | **10** | Initial chunks allowed in flight |
| `flow.strategy` | `ConsumerFlowStrategy.creditOnChunkArrival(10)` | Grants credits upon chunk arrival per strategy |
| `ConsumerFlowStrategy.creditWhenHalfMessagesProcessed()` | Not default | Grants credit once `processed()` is called for roughly half of a chunk's messages |
| `ConsumerFlowStrategy.creditOnProcessedMessageCount(...)` | Optional | Throttles based on fraction of processed messages in a chunk |
| `ConsumerFlowStrategy.creditEveryNthChunk(...)` | Optional | Grants credits in groups of chunks |

These strategies are **client library APIs**, not `rabbitmq.conf` settings. The RabbitMQ Stream Plugin has no broker-side setting like `basic.qos(prefetch)` to change how consumers return credits.

### Pitfall With the Default Strategy

For fast synchronous handlers, default credit-on-arrival maintains high throughput. However, if `messageHandler` simply **submits tasks to an executor and returns immediately**, the Java client keeps pulling chunks while your worker pool or DB falls behind:

```java
// Anti-pattern: unbounded task queue / no processing feedback.
messageHandler((context, message) -> {
    executor.submit(() -> slowDatabaseWrite(message));
    // Callback returns immediately with no real progress feedback.
});
```

The fix is a **bounded work queue** paired with a `context.processed()`-based credit strategy, calling `processed()` **once after processing completes safely**. Never crank `initialCredits` arbitrarily to "fix" consumer lag—that simply moves the backlog from broker disk into JVM heap.

## 10. `processed()`, Offset Tracking, and ACK Are **Three Different Things**

This distinction is vital:

| Operation | Meaning | Does NOT Mean |
| --- | --- | --- |
| `context.processed()` | Signals the **client flow strategy** that the app finished a message so credits can replenish | Not a DB transaction commit; does not replace `storeOffset` |
| `context.storeOffset()` | Requests saving an offset checkpoint for a named consumer under its tracking strategy | Not AMQP `basic.ack` deleting a message from a stream |
| Business DB commit | Event applied / idempotently recorded | Does not automatically update broker offsets or credits |
| AMQP 0-9-1 `basic.ack` | Acknowledges delivery on a work queue/channel | **Not** Stream Protocol consumer chunk flow credits |
| Consumer credit replenishment | Lets the broker send the next chunk | Does not prove every message in earlier chunks committed |

**RabbitMQ Streams never delete messages from the log when a consumer calls `processed()` or stores an offset.** Consumers can replay retained offsets. When stored offsets lag behind the last committed business event, restarts can redeliver already-processed messages—**idempotency remains mandatory**.

### Offset Principles

- Without an explicit offset, consumers typically default to `OffsetSpecification.next()`: only messages arriving after subscription, so labs reading existing data need `first()` or an explicit offset.
- `storeOffset()` is a **post-business-commit** checkpoint under manual tracking; avoid advancing checkpoints past uncommitted events during parallel processing.
- RabbitMQ Stream offsets are **not guaranteed contiguous per business message** because system/tracking entries also occupy offset space; never use `offset % 1000 == 0` to assume 1,000 messages.
- Stored offsets can lag behind the last processed event; replays generate valid duplicate deliveries.
- Once retention deletes older data, an outdated checkpoint **cannot recover truncated messages**; maintain matching retention and lag SLOs.

### When Should `processed()` Be Called?

With `creditWhenHalfMessagesProcessed()`, **never call `processed()` before DB commit**. Doing so fools the flow strategy into thinking the app has spare capacity and requesting more chunks while the DB is slow or stuck.

Conversely, if your app **never calls `processed()`** under a processed-count strategy, credits drain to zero and the consumer **stops receiving messages** even though broker and network are healthy. On DB failures, implement explicit retry/quarantine/pause handling—never silently skip `processed()` and hang forever.

## 11. Comparing Commonly Confused Credit Mechanisms

| Mechanism | Protocol / Side | Unit | What It Controls |
| --- | --- | --- | --- |
| `stream.initial_credits` | RabbitMQ Stream broker → publishers | Outstanding unconfirmed **messages** | Protects broker write/replication path |
| `ProducerBuilder.maxUnconfirmedMessages` | Java Stream Client producer | Unconfirmed **messages** on producer | Protects client memory / in-flight table |
| Stream consumer `initialCredits` | RabbitMQ Stream subscription | **Chunks** | Protects consumer dispatch path |
| Stream `ConsumerFlowStrategy` | Java Stream Client | Chunk arrival / processed progress | When to request more credits |
| AMQP 0-9-1 `basic.qos(prefetch)` | Work queue/channel/consumer | Unacked deliveries | Does not configure Stream Protocol credits |
| AMQP 1.0 `link-credit` | AMQP 1.0 receiver/link | Messages | **Different protocol**; not Stream Protocol chunk credits |
| TCP receive window | Operating system / socket | Bytes | Insufficient to protect business queues when handlers submit async |

**Do not copy AMQP 1.0 "one credit = one message" examples** into Stream Protocol designs. Even though the Stream Protocol uses the **AMQP 1.0 message format**, it is a **separate binary protocol**, and consumer credits count **chunks**.

## 12. Using the Java Stream Client: Producer With Batching and Bounded In-Flight

Examples below are based on the [RabbitMQ Stream Java Client stable reference](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/) version 1.13.1. They use Stream Protocol port **5552**, not AMQP 0-9-1 `com.rabbitmq.client.Channel`.

### Preparing the Lab Environment

Ensure the lab broker has the stream plugin enabled, vhost permissions set, and a fresh stream. Creating a stream via Java Client:

```java
import com.rabbitmq.stream.Environment;

public final class StreamLabSetup {
    public static void main(String[] args) {
        // Use localhost/guest ONLY with a private local LAB broker.
        try (Environment environment = Environment.builder()
                .uri("rabbitmq-stream://guest:guest@localhost:5552/%2f")
                .build()) {
            environment.streamCreator()
                    .stream("lab.stream.flow.008")
                    .create();
        }
    }
}
```

If the stream already exists, `create` behavior can depend on matching parameters and version. On shared dev brokers, isolate names with a `runId` or manage lifecycle via IaC. **Never delete someone else's stream to reset a lab.**

### Standalone Producer With Frame Batching and `subEntrySize=1`

```java
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.Producer;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class BoundedStreamProducerLab {
    public static void main(String[] args) throws Exception {
        final int count = 1_000;
        final String runId = UUID.randomUUID().toString();

        try (Environment environment = Environment.builder()
                .uri("rabbitmq-stream://guest:guest@localhost:5552/%2f")
                .build()) {
            Producer producer = environment.producerBuilder()
                    .stream("lab.stream.flow.008")
                    .batchSize(256)
                    .batchPublishingDelay(Duration.ofMillis(20))
                    .subEntrySize(1) // do not pack multiple messages per entry
                    .maxUnconfirmedMessages(2_048)
                    .enqueueTimeout(Duration.ofSeconds(3))
                    .confirmTimeout(Duration.ofSeconds(15))
                    .retryOnRecovery(true)
                    .build();

            CountDownLatch done = new CountDownLatch(count);
            AtomicInteger confirmed = new AtomicInteger();
            AtomicInteger notConfirmed = new AtomicInteger();

            try {
                for (int i = 0; i < count; i++) {
                    final String eventId = runId + "-" + i;
                    byte[] bytes = ("{\"eventId\":\"" + eventId
                            + "\",\"sequence\":" + i + "}")
                            .getBytes(StandardCharsets.UTF_8);

                    // Each send requires a new messageBuilder.
                    producer.send(
                            producer.messageBuilder()
                                    .addData(bytes)
                                    .build(),
                            status -> {
                                // Keep callback brief; avoid blocking I/O.
                                if (status.isConfirmed()) {
                                    confirmed.incrementAndGet();
                                } else {
                                    notConfirmed.incrementAndGet();
                                }
                                done.countDown();
                            });
                }

                boolean allCallbacks =
                        done.await(40, TimeUnit.SECONDS);
                System.out.println(
                        "run=" + runId
                        + " callbacksDone=" + allCallbacks
                        + " confirmed=" + confirmed.get()
                        + " negativeOrTimeout=" + notConfirmed.get());
                if (!allCallbacks || notConfirmed.get() != 0) {
                    System.err.println(
                            "Do NOT mark all source events delivered");
                }
            } finally {
                producer.close();
            }
        }
    }
}
```

**Limitations of this example:**

- Stream `lab.stream.flow.008` must exist before running.
- Messages include `eventId` in the JSON body for lab consumer verification; this producer **does not set `.name(...)` or durable publishing IDs**, so broker-side stream deduplication is off.
- Negative callbacks can reflect several causes: enqueue timeout, confirm timeout, broker error, or recovery. **Never conclude "the broker definitely did not persist the message" from a negative/timeout callback alone.**
- `done.await` returning `false` means some messages have unknown outcomes. Never delete source outbox records merely because `send` was called 1,000 times.
- To prove zero event loss across restarts, persist `runId`, `eventId`, and payloads outside the JVM (outbox or source registry).
- In production, callbacks should report status to a controlled durable/at-least-once tracker rather than an in-memory `AtomicInteger`.
- Never close the producer immediately after submitting sends without awaiting callbacks or having a recovery plan; doing so widens the outstanding/UNKNOWN window.
- Producers should be **long-lived** objects—never construct a fresh producer per event.

### Why Did the Example Pick `batchSize=256` and `maxUnconfirmed=2048`?

Those are **suggested lab values to apply measurable pressure**, not universal defaults. If a source emits 20,000 events/second with 100 ms average confirmation latency, Little's Law approximates outstanding messages as:

\[
\operatorname{outstanding}\approx
\operatorname{acceptedRate}\times
\operatorname{confirmLatency}
=20{,}000\times0.1=2{,}000
\]

A limit of 2,048 will sit nearly full; any tail-latency spike can block `send`. Raising headroom requires evaluating **heap and broker capacity**, not blindly bumping the limit to 1,000,000 messages.

## 13. Enabling Sub-Entry Batching and Compression in the Java Producer

For a synthetic workload of many small, similar-schema records, test a second configuration:

```java
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.Producer;
import com.rabbitmq.stream.compression.Compression;

import java.time.Duration;

public final class CompressedStreamProducerLab {
    public static Producer build(Environment environment) {
        return environment.producerBuilder()
                .stream("lab.stream.flow.008")
                .batchSize(256)
                .batchPublishingDelay(Duration.ofMillis(20))
                .subEntrySize(16)
                .compression(Compression.ZSTD)
                .maxUnconfirmedMessages(2_048)
                .build();
    }
}
```

For a fair comparison:

1. Use the **exact same payload set**, size distribution, and source rate.
2. Measure Configuration A: `subEntrySize=1`, `Compression.NONE`.
3. Measure Configuration B: `subEntrySize=16`, `Compression.NONE` to isolate sub-entry batching gains from compression.
4. Measure Configuration C: `subEntrySize=16`, `Compression.ZSTD` and compare GZIP/SNAPPY/LZ4 where codecs exist.
5. Track **unique confirmed events**, persisted/consumed counts, compression ratio, and CPU/heap.
6. Simulate reconnects while unconfirmed messages exist to measure duplicates and recovery; **deduplication is not guaranteed with sub-entry enabled**.

If data is largely pre-compressed, Zstd burns CPU without shrinking wire bytes much. If consumers run multiple languages, verify **codec support across every client** before changing a shared stream's producer.

### Note on Adaptive/Dynamic Batching

Some versions of the Stream Java Client exposed `dynamicBatch(boolean)`—currently marked **deprecated** in API docs—and describe how the client adapts to ingress rates to lower latency at low traffic. Accordingly, `batchSize` and `batchPublishingDelay` act as **caps/pacing bounds**, not a promise that "every frame holds exactly 256 messages and waits exactly 20 ms." Always measure on your exact client release instead of assuming uniform chunks from a theoretical formula.

## 14. Java Consumers: Credit on Chunk Arrival vs. Credit on Processing Progress

### Synchronous, Very Fast Handlers

If the callback performs lightweight non-blocking work, the default flow strategy granting credits on chunk arrival usually works well. Example:

```java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;

import java.nio.charset.StandardCharsets;

public final class FastStreamConsumerLab {
    public static void main(String[] args) throws Exception {
        try (Environment environment = Environment.builder()
                .uri("rabbitmq-stream://guest:guest@localhost:5552/%2f")
                .build()) {
            Consumer consumer = environment.consumerBuilder()
                    .stream("lab.stream.flow.008")
                    .offset(OffsetSpecification.first())
                    .messageHandler((context, message) -> {
                        byte[] bytes = message.getBodyAsBinary();
                        // LAB: read demo only; logging every record
                        // skews throughput benchmarks.
                        if (bytes.length == 0) {
                            throw new IllegalStateException("Empty payload");
                        }
                    })
                    .build();

            // Run under a lab-coordinated lifecycle.
            Thread.sleep(5_000);
            consumer.close();
        }
    }
}
```

This example reads **from the earliest retained offset** via `first()`; with **no `name` or offset tracking**, reopening it re-reads from the beginning. It does not demonstrate durable business processing—only connectivity, decoding, and baseline throughput, not production use.

### Slow DB Processing or Asynchronous Handlers

Select a flow strategy that grants credits **when actual processing progresses**:

```java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.ConsumerFlowStrategy;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;

public final class ProgressBasedStreamConsumerLab {

    public interface DurableSink {
        // Return ONLY AFTER transaction commit / idempotent no-op.
        void applyCommitted(byte[] body) throws Exception;
    }

    public static Consumer subscribe(
            Environment environment, DurableSink sink) {

        return environment.consumerBuilder()
                .stream("lab.stream.flow.008")
                .offset(OffsetSpecification.first())
                .flow()
                    .strategy(
                        ConsumerFlowStrategy
                            .creditWhenHalfMessagesProcessed())
                .builder()
                .messageHandler((context, message) -> {
                    try {
                        // In this example processing is synchronous.
                        sink.applyCommitted(message.getBodyAsBinary());
                        // Report processed once after commit.
                        context.processed();
                    } catch (Exception error) {
                        // Do NOT call processed before resolving error.
                        // Production: alert, pause/stop subscriber,
                        // bounded retry or durable quarantine.
                        throw new IllegalStateException(
                                "Durable processing failed", error);
                    }
                })
                .build();
    }
}
```

**Important:** this example uses a `processed()`-based strategy yet **lacks durable offset checkpoints**; restarts can re-read from the start (due to `first()`), so `DurableSink` must be idempotent. Exceptions in callbacks must be supervised with stop/restart handling; post-exception behavior depends on Stream Client release. Never use `throw` as an infinite retry mechanism.

### If Processing Asynchronously, Use a Bounded Executor

The sketch below emphasizes **durable commit → processed** ordering and a bounded task queue:

```java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.ConsumerFlowStrategy;
import com.rabbitmq.stream.Environment;

import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class AsyncBoundedStreamConsumer {
    public static Consumer subscribe(
            Environment env,
            ProgressBasedStreamConsumerLab.DurableSink sink,
            ThreadPoolExecutor workers) {
        return env.consumerBuilder()
                .stream("lab.stream.flow.008")
                .flow()
                    .strategy(
                        ConsumerFlowStrategy
                            .creditWhenHalfMessagesProcessed())
                .builder()
                .messageHandler((context, message) -> {
                    final byte[] payload = message.getBodyAsBinary();
                    workers.execute(() -> {
                        try {
                            sink.applyCommitted(payload);
                            context.processed(); // ONLY ONCE after commit
                        } catch (Exception failure) {
                            // A real supervisor must quarantine/pause
                            // and avoid advancing offsets past a gap.
                            reportProcessingFailure(failure);
                        }
                    });
                })
                .build();
    }

    private static void reportProcessingFailure(Exception failure) {
        System.err.println("Processing failed: "
                + failure.getClass().getSimpleName());
    }

    public static ThreadPoolExecutor newWorkers() {
        return new ThreadPoolExecutor(
                4, 4, 0, TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(128),
                new ThreadPoolExecutor.CallerRunsPolicy());
    }
}
```

Here `CallerRunsPolicy` makes the callback thread **execute the task itself when the queue fills**, creating backpressure rather than allocating unbounded futures. However:

- Slow callback execution can affect other consumers sharing the same connection; consider `maxConsumersByConnection`/isolation.
- `creditWhenHalfMessagesProcessed()` throttles by chunk progress, not directly by **bytes** queued in the executor.
- Several outstanding chunks may still arrive before slowness registers; keep `initialCredits` modest.
- When a worker task fails, never call `processed()` carelessly or store checkpoints past it; implement explicit recovery/quarantine policies. This teaching sample only logs failures and is **not production poison-message handling**.
- Parallel tasks can finish **out of offset order**. When accurate replay is required, use contiguous checkpoint/gap tracking; never `storeOffset()` a higher offset while lower offsets remain uncommitted.
- On shutdown, stop receiving, drain/finish executor tasks, and then close the consumer and environment; never terminate the JVM mid-flight and assume data committed.

### Why Must `processed()` Be Called Strictly Once?

Per Java Client docs, processed-message-counting strategies are **not necessarily idempotent** with respect to `context.processed()`. Calling it twice for one message makes the client request credits faster than real progress and pull chunks before downstream has capacity. Calling it **zero times** on success starves credits and stalls reads. Ensure your completion/finally logic invokes it strictly once **after work is considered done**.

## 15. Offset Tracking When Using Flow Control

A named consumer can store offsets on the broker. Still, **granting consumer credits** and **storing offsets** are two independent operations. Quick tests without tracking can still read streams; resuming cleanly at the right position requires configuring a tracking strategy per contract.

### Manual Tracking + Batch Checkpointing After Commit

```java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.ConsumerFlowStrategy;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;

import java.util.concurrent.atomic.AtomicInteger;

public final class CheckpointedStreamConsumerLab {
    public static Consumer subscribe(
            Environment environment,
            ProgressBasedStreamConsumerLab.DurableSink sink) {
        AtomicInteger processedCount = new AtomicInteger();

        return environment.consumerBuilder()
                .stream("lab.stream.flow.008")
                .name("lab-flow-consumer-008")
                .offset(OffsetSpecification.first())
                .manualTrackingStrategy()
                .builder()
                .flow()
                    .strategy(
                        ConsumerFlowStrategy
                            .creditWhenHalfMessagesProcessed())
                .builder()
                .messageHandler((context, message) -> {
                    try {
                        sink.applyCommitted(message.getBodyAsBinary());

                        // Synchronous, sequential: checkpoint never skips
                        // an earlier in-progress message.
                        int total = processedCount.incrementAndGet();
                        if (total % 2_000 == 0) {
                            context.storeOffset();
                        }
                        context.processed();
                    } catch (Exception e) {
                        throw new IllegalStateException(
                                "Stop/recover subscriber", e);
                    }
                })
                .build();
    }
}
```

**Real limitations:** this is a synchronous callback example with no multi-threaded out-of-order side effects. `context.storeOffset()` runs only after business commit, checkpointing every 2,000 **processed messages** rather than using `offset % 2000`. If the process crashes before the next checkpoint, resubscribing can replay up to ~1,999 already-committed messages; `DurableSink` must be idempotent. For high throughput and reliability, combine time- and count-based checkpointing with a **durable business registry** aligned to retention and SLOs.

**Consumer name:** `lab-flow-consumer-008` is fixed for that stream; never run **two independent consumer instances** with the same name and server-side tracking without SAC/handoff design, as offsets will overwrite/interleave. Configure group names and placement properly across replicas/partitions.

## 16. How Does Spring AMQP Use the Stream Protocol?

Because this module also teaches Java/Spring AMQP, let's clarify: **typical AMQP 0-9-1 `RabbitTemplate` and `SimpleRabbitListenerContainer` are not the native Stream Protocol path**. Spring AMQP provides the **`spring-rabbit-stream`** module built on the **RabbitMQ Stream Java Client**, offering:

- `RabbitStreamTemplate` to publish and receive confirmation futures.
- `StreamListenerContainer` or `StreamRabbitListenerContainerFactory` to consume.
- `ProducerCustomizer` and `ConsumerCustomizer` to configure native `ProducerBuilder`/`ConsumerBuilder`.
- `StreamAdmin` or `Environment.streamCreator()` to provision streams.

Per [Spring AMQP — Using the RabbitMQ Stream Plugin](https://docs.spring.io/spring-amqp/reference/stream.html), with **Spring AMQP 4.2.0** you can declare the dependency:

```xml
<dependency>
    <groupId>org.springframework.amqp</groupId>
    <artifactId>spring-rabbit-stream</artifactId>
    <version>4.2.0</version>
</dependency>
```

In Spring Boot applications using dependency management, **align `spring-rabbit-stream` with `spring-amqp`/`spring-rabbit` via the supported BOM**; never copy a mismatched standalone version that causes classpath conflicts. The Java Stream Client API/lifecycle must also match your Spring release.

### Spring Config: Native Producer Customizer

```java
import com.rabbitmq.stream.Environment;
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.time.Duration;

@Configuration
public class StreamFlowLabConfig {

    @Bean
    RabbitStreamTemplate flowLabStreamTemplate(Environment env) {
        RabbitStreamTemplate template =
                new RabbitStreamTemplate(env, "lab.stream.flow.008");

        template.setProducerCustomizer((name, builder) ->
                builder.batchSize(256)
                       .batchPublishingDelay(Duration.ofMillis(20))
                       .subEntrySize(1)
                       .maxUnconfirmedMessages(2_048)
                       .enqueueTimeout(Duration.ofSeconds(3)));

        return template;
    }
}
```

This configures **`RabbitStreamTemplate`**, not an AMQP 0-9-1 `RabbitTemplate`. `Environment` must be provisioned as a proper Bean (URI/connection/TLS/secrets) and the stream must exist before publishing. If your Spring version alters package names or callback signatures, check release docs; **never substitute `BatchingRabbitTemplate`**, because AMQP batching does not map to Stream Protocol sub-entries.

### Publishing and Reading the Confirmation Future in Spring

```java
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;
import org.springframework.stereotype.Service;

import java.util.concurrent.CompletableFuture;

@Service
public class StreamFlowEventPublisher {
    private final RabbitStreamTemplate streamTemplate;

    public StreamFlowEventPublisher(RabbitStreamTemplate streamTemplate) {
        this.streamTemplate = streamTemplate;
    }

    public CompletableFuture<Boolean> publish(String jsonEvent) {
        // Future true = Stream Protocol publisher confirmation.
        // False/exception/timeout does NOT prove broker did not write.
        return streamTemplate.convertAndSend(jsonEvent);
    }
}
```

If downstream cannot afford **losing an event** on service crash, the caller must persist an outbox/source event before calling `convertAndSend`. `CompletableFuture<Boolean>` reports the client's publish outcome—**not consumer ACK**, and it does not make business DB and stream broker commits atomic.

### Native Spring Consumer With Flow Strategy

In a native `StreamRabbitListenerContainerFactory`, customize the builder before the container builds the consumer:

```java
import com.rabbitmq.stream.ConsumerFlowStrategy;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import org.springframework.amqp.rabbit.listener.RabbitListenerContainerFactory;
import org.springframework.rabbit.stream.listener.StreamListenerContainer;
import org.springframework.rabbit.stream.config.StreamRabbitListenerContainerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class StreamFlowConsumerFactoryConfig {
    @Bean
    RabbitListenerContainerFactory<StreamListenerContainer>
    nativeFlowListenerFactory(Environment environment) {
        StreamRabbitListenerContainerFactory factory =
                new StreamRabbitListenerContainerFactory(environment);
        factory.setNativeListener(true);
        factory.setConsumerCustomizer((id, builder) -> {
            builder.offset(OffsetSpecification.first())
                   .flow()
                   .strategy(
                       ConsumerFlowStrategy
                           .creditWhenHalfMessagesProcessed())
                   .builder();
        });
        return factory;
    }
}
```

**Verify packages/imports for your Spring release** and real listener setup, as Spring 3.x/4.x may vary APIs and Bean wiring. The core pattern stays consistent: `ConsumerCustomizer` passes configuration into the **native Java Stream `ConsumerBuilder`**, rather than setting `spring.rabbitmq.listener.simple.prefetch` and expecting Stream Protocol behavior to change.

Native stream listeners must invoke **`Context.processed()`** right when application processing completes (usually after business commit) when using processed-message-based strategies. When using Spring `@RabbitListener` with a native listener, wire the factory via `containerFactory`; common AMQP container annotation attributes like `concurrency` or `prefetch` **are not interpreted identically** on stream listeners.

### Advice When Only `RabbitTemplate` Exists Today

If your app uses `RabbitTemplate.convertAndSend(exchange, routingKey, body)` and `@RabbitListener` with `basic.qos`, that can access a **stream-type queue** via AMQP 0-9-1, yet **does not enable native stream frame batching, client-side sub-entry compression, or chunk credits**. When benchmarking, record the exact **protocol/client** on both producer and consumer sides. Comparing both paths is worthwhile, though their tuning knobs do not map 1:1.

## 17. End-to-End Backpressure: Don't Tune Just One Number

A realistic data pipeline:

```mermaid
flowchart LR
    SOURCE["Event source / Outbox"] --> APP["Producer rate limiter / bounded queue"]
    APP --> PB["Batching + client maxUnconfirmed"]
    PB --> BC["Broker publisher credits / flow control"]
    BC --> DISK[("Stream leader + replicas + retention")]
    DISK --> CC["Consumer subscription chunk credits"]
    CC --> WORK["Bounded worker pool / DB transactions"]
    WORK --> CKPT["Offset tracking / idempotency"]
```

A stable system requires feedback at **every layer**:

1. The source may outpace the broker briefly, yet outbox/backlog must stay **bounded with retention**.
2. Producers must not buffer unbounded messages or confirmation futures.
3. The broker needs proper memory/disk alarms, stream credits, and storage throughput.
4. Consumers must not decompress or dispatch more chunks than memory and worker pools can handle.
5. Business DB processing and checkpoints need retries, recovery, and idempotency.
6. Consumer lag must never exceed the **retention window**, or replay data vanishes.

### Backlog Growth Formula

Let `P` be production rate (messages/s) and `C` be business commit rate:

\[
\frac{d\,\operatorname{backlog}}{dt}
\approx \max(0,P-C)
\]

If `P=20\,000/s` and `C=8\,000/s`, over 5 minutes:

\[
\operatorname{newBacklog}
\approx(20\,000-8\,000)\times300
=3{,}600{,}000\ \text{messages}
\]

This is before factoring deduplication, compression, batching, or retention. **Batching cannot change the math of a processing gap** if your consumer DB genuinely commits only 8,000/s.

### Estimating Drain Time After Producers Stop

With a 3.6 million event backlog and steady error-free consumer commits at 8,000/s:

\[
\operatorname{drainTime}\approx
\frac{3\,600\,000}{8\,000}=450\ \text{seconds}
\]

That 7.5 minutes assumes **ideal conditions**: zero new publishes, zero retries/duplicates, sustained 8,000/s throughput, data still within retention, and no broker alarms. If producers still emit 5,000/s, net drain rate drops to 3,000/s and drain time rises to ~20 minutes.

### Size-Based Budgets Instead of Counting Messages Alone

```text
Producer inflight budget:
  max_unconfirmed_messages = 2,048
  average_wire_payload     = 4 KiB
  rough payload bytes      = ~8 MiB (excluding object overhead)

Consumer:
  initialCredits           = 5 chunks
  chunk A                  = 600 messages
  chunk B                  = 800 messages
  chunk C                  = 100 messages
  chunk D                  = 900 messages
  chunk E                  = 350 messages
  possible delivered count = 2,750 messages

  average decompressed payload = 4 KiB
  rough decompressed bytes     = ~11 MiB
  plus chunk buffers, objects, executor tasks, DB context, JVM ...
```

**Never keep the same credit count when payload sizes jump from a few hundred bytes to several MiB.** A credit does not represent a fixed byte budget, and the client may decode an entire chunk; measure p99 chunk messages/bytes and heap/GC.

## 18. Two Load Profiles and Two Different Tuning Approaches

| Workload | Example | Priority | Starting Config for Benchmarking |
| --- | --- | --- | --- |
| **Latency-sensitive, low ingress** | 100 events/s, real-time notifications | Minimize producer batch wait and callback delay | `batchSize=32–100`, test `batchPublishingDelay=5–20ms`, `subEntrySize=1` |
| **High-throughput event ingestion** | 100,000–500,000 events/s, analytics pipeline | Reduce network overhead, bound CPU/disk | `batchSize=256–1000`, test sub-entry 10–32, codec matched to payload |
| **Slow consumer DB** | DB commits 1,000/s, source 10,000/s | Keep backlog out of RAM; rely on durable replay | Progress-based consumer credits, bounded executor, controlled batch DB commits |
| **Large payloads** | Document metadata/serialized records 256 KiB–2 MiB | Protect byte caps / chunk decompression | Lower in-flight count and chunk credits, measure heap/GC |
| **Multi-tenant shared stream** | Tenant A bursts while B stays tiny | Fairness and isolation | Per-source rate limits/quotas, consider super streams/partitions |
| **Cross-language clients** | Java publisher, Go/Python consumers | Codec/format compatibility | `subEntrySize=1` or codec verified across all clients |

**Values in the last column are experimental starting points only**, not defaults or guarantees. Because the Stream Java Client can perform dynamic/adaptive batching, re-measure on your exact release and ingress shape.

### Sensible Tuning Sequence

1. **Establish baseline:** `subEntrySize=1`, no compression, default credits, bounded producer and consumer.
2. **Capture full metrics:** accepted event rate, confirms, heap, disk, CPU, lag, p99 latency, and errors.
3. **Step up `batchSize`** while holding `batchPublishingDelay` fixed; test both low-rate and high-rate traffic.
4. **Vary delay** and inspect p99 and frame-size distribution rather than peak throughput alone.
5. **Evaluate sub-entry** separately, testing duplicates/recovery before enabling on real data.
6. **Evaluate compression** on representative payloads, measuring CPU and wire bytes.
7. **Adjust client `maxUnconfirmed`** after knowing confirm latency, heap, and producer object count.
8. **Adjust broker publisher credits** only when proven to be the bottleneck and memory headroom exists.
9. **Tune consumer credit strategy** to business commit rate and chunk metrics, not producer batching.
10. **Validate retention and lag** under sustained load before declaring tuning successful.

### Why Shouldn't You Tune All Five Knobs at Once?

If you raise `batchSize`, `subEntrySize`, compression, `maxUnconfirmed`, and `initialCredits` in a single deploy and throughput rises 20%, you **cannot tell which knob helped** and which harmed p99 or memory. Good benchmarks vary **one variable at a time**, take steady-state repeated measurements, and record exact versions.

## 19. Designing Scientific and Safe Benchmarks

RabbitMQ provides **[Stream PerfTest](https://github.com/rabbitmq/rabbitmq-stream-perf-test)** built on the Stream Java Client to simulate workloads. You can use it or your own Java harness, keeping environment and metrics consistent.

### Minimum Manifest for Each Test Run

| Field | What to Record |
| --- | --- |
| RabbitMQ broker release | Exact version/patch; Stream plugin and feature flags |
| Stream Java Client release | Exact artifact/version; Java runtime |
| Cluster layout | Node count, stream leader/replica placement, AZ, disk/FS |
| Protocol | **Stream Protocol** (TCP 5552/5551), not another AMQP variant |
| Data profile | Payload size p50/p95/p99, schema, entropy, compression ratio |
| Producer count / connections | Logical producers, shared connections/ports |
| Consumer count / groups | Concurrent consumers, `initialCredits`, flow strategy |
| Publishing knobs | `batchSize`, `batchDelay`, `subEntrySize`, compression, `maxUnconfirmed`, `confirmTimeout` |
| Broker knobs | `stream.initial_credits`, unblock threshold, frame limits |
| Processing mode | In-memory counter, mock DB, real DB; sync/async |
| Retention | `max-age`/`max-length`/`max-segment` and disk growth rate |
| Resource budgets | Broker memory/disk/network/CPU, JVM heap/GC, consumer queue bytes |
| SLO & stop conditions | p99 latency, event loss/duplicate caps, CPU/memory/disk thresholds |
| Test phases | Warm-up, steady-state, burst, recovery, cooldown |
| Repeat count | Multiple runs per config, median/dispersion |

**A test is only a benchmark under controlled load variation.** A 10-second laptop run never proves a system holds SLOs across 24 hours with disk fragmentation, retention cleanup, failovers, and consumer lag.

### Measurement Axes You Must Not Omit

```text
Producer:
  submitted messages/s
  confirmed messages/s
  confirmation p50/p95/p99 latency
  unconfirmed messages (count, bytes)
  send blocking/enqueue timeout
  callback execution latency
  compressed/uncompressed bytes

Broker/stream:
  append/persist/replication throughput
  stream leader and replicas health
  disk IOPS and latency, memory/disk alarms
  network throughput and connection status
  segment count and retained size

Consumer:
  received chunks/s
  messages/chunk distribution
  decoded messages/s, processed+committed messages/s
  processing p95/p99 and thread pool queue depth
  in-memory queued bytes, GC
  credit stalls or replenishment rate (client-side telemetry)
  last received offset and last durable checkpoint offset

Business:
  source unique event IDs
  terminal unique processed IDs
  duplicate physical deliveries
  duplicate business effects
  retry/quarantine rate
```

These metric names are **instrumentation and benchmark suggestions**, not guaranteed built-in Prometheus series on the RabbitMQ broker. Actual metric names depend on RabbitMQ/client exporters and Micrometer releases. Never use `eventId` as a Prometheus label due to cardinality and privacy; store per-event details in retention-bounded DBs or logs.

### Protecting Shared Environments

Create fresh streams and synthetic data only in a lab vhost. Never run benchmark code that:

- Accidentally connects to production via copied URIs/secrets.
- Cranks producer credits high enough to OOM the broker.
- Disables TLS or exposes the Stream Protocol port without firewall rules.
- Logs real customer payloads without retention controls.
- Spawns unbounded `first()` consumers with no stop conditions.
- Triggers node/leader failures on a cluster serving other teams.

## 20. Hypothesis-Driven Experiment Matrix

| Code | Change **One Variable** | Hold Fixed | Hypothesis to Measure |
| --- | --- | --- | --- |
| P1 | `batchSize=32,100,256,1024` | `subEntry=1`, no compression, same source rate | Frame overhead drops, though low-load p99 may rise |
| P2 | `batchPublishingDelay=5,20,100 ms` | `batchSize=256`, same rate | Flush delay impact on latency at low ingress |
| P3 | `subEntrySize=1,8,16,32` | payload/other knobs | Throughput vs. duplicate/dedup trade-off |
| P4 | `Compression.NONE/GZIP/ZSTD/SNAPPY/LZ4` | `subEntry=16`, same payload | Disk/network savings vs. CPU/GC cost |
| P5 | `maxUnconfirmedMessages=512,2048,10000` | default server credits, steady rate | Client blocking and heap pressure |
| P6 | Broker `stream.initial_credits` low/med/high (lab) | client in-flight/capacity | Throughput vs. server memory risk |
| C1 | Consumer `initialCredits=2,5,10` | same handler/chunk profile | Chunk prefetch vs. JVM memory |
| C2 | `creditOnChunkArrival` vs. `creditWhenHalfMessagesProcessed` | consumer DB rate | Flow under slow processing and async workers |
| C3 | Worker pool queue size 32/128/512 | fixed consumer strategy | Task backlog and p99 commit latency |
| F1 | Producer reconnect while unconfirmed | same IDs/outbox | UNKNOWN/recovery and duplicate windows |
| F2 | Consumer crash after DB commit before checkpoint | same stream/retention | Replay/idempotency behavior |
| F3 | Consumer intentionally omits `processed()` | progress-based strategy | Credits exhaust and dispatch stalls |

For P6, change broker settings **only in a dedicated lab** because it affects all publishing connections. In P5, raising `maxUnconfirmedMessages` may **yield zero throughput gain** if broker disk/replication is the bottleneck—only worsening memory and latency.

### Comparing Across Multiple Rates

In benchmarks, cover:

1. **Low rate:** 100–1,000 msgs/s to expose batching wait latency.
2. **Steady rate:** near real production rate with headroom.
3. **High rate:** just below and just above broker/consumer capacity, with stop conditions.
4. **Bursty rate:** spikes 3–5x average rate to test peak buffers.
5. **Slow downstream:** controlled DB/consumer latency increases.
6. **Recovery:** disconnect clients / recover producers in a lab without harming production queues.

Do not judge solely on p50:

| KPI | Looks Good When Increasing | Yet Must Be Paired With |
| --- | --- | --- |
| Ingress throughput | Larger batches / sub-entries | Broker memory and persist lag stay bounded |
| Compression ratio | Stronger codec | Producer/consumer CPU stays below saturation |
| Consumer receive rate | More chunk credits | Processed/committed rate does not drop; GC stays healthy |
| Confirm rate | Higher `maxUnconfirmed` | p99 confirm/timeouts and heap stay within SLO |
| Lower broker CPU | Less frame overhead | End-to-end application latency stays acceptable |

**Faster producers do not mean healthier consumers.** A producer raising ingress from 40,000 to 100,000/s while consumers stay at 10,000/s simply accelerates backlog growth and risks retention pruning unprocessed data.

## 21. Tracking "Lag" Properly: Dispatched, Processed, and Checkpointed

Distinguish at least four offset positions:

```text
Stream tail offset             = end of log currently held by broker
Consumer last received offset  = last message dispatched to client
Consumer last committed offset = last message durably applied
Stored checkpoint offset       = offset saved for resume
```

In async consumers, `lastReceivedOffset` can race ahead via `initialCredits` while business commits lag behind. Therefore:

- **Dispatch lag:** `stream tail - last received` (remembering offsets can have gaps).
- **Processing lag:** distance between `last received` and **contiguous committed checkpoint**, not merely the highest completed offset.
- **Checkpoint lag:** `last committed - stored offset` (replay window).
- **Time lag:** age of the oldest unprocessed event, often cleaner to tie to SLOs than offset subtraction when rates fluctuate.

**Never assume offsets increment contiguously per business message:** RabbitMQ streams store tracking/metadata entries in the same offset space. To count unprocessed business events, use event IDs, producer/outbox counters, or stream-aware lag tooling.

### Example: Out-of-Order Completion

```text
Last durable checkpoint: offset 100
Received offsets: 101, 102, 103, 104

Async completion:
  101 committed
  103 committed
  104 committed
  102 still pending

Wrong: checkpoint = 104
Right: checkpoint must reflect "all required events
       up to this point are committed" (at most 101 now).
After 102 commits and 103/104 are verified:
       checkpoint can advance to 104.
```

Checkpointing past 102 means a restart **skips an uncommitted business event**, even though every chunk was dispatched once. For strict per-stream ordered processing, use a sequential lane or contiguous offset tracker; if out-of-order completion is allowed, maintain a durable gap inbox/ledger for recovery.

### Retention and Replay Risk

If consumer time lag exceeds `stream max-age` or the stream truncates via max-length, old offsets **disappear from the log**. Raising credits only speeds up momentary client reads; it cannot close a gap when downstream commit rate stays below ingress. Scale processing capacity, partition with super streams, throttle ingress/backpressure, or adjust retention/backups to match SLOs.

## 22. Multi-Producer, Deduplication, and Super Streams

RabbitMQ Stream deduplication relies on **logical producer name + publishing ID** scoped **per stream/partition**. This imposes strict constraints:

1. One producer name on a stream should have **one active producer instance** at a time.
2. Publishing IDs must **strictly increase** in send order; multiple threads sharing a producer name can reorder IDs.
3. If publisher B sends publishing ID 200 before publisher A sends ID 198 using the **same producer name**, the broker can filter 198 as stale even though that business event was never recorded.
4. `subEntrySize > 1` changes dedup granularity; **full per-event deduplication cannot be promised**.
5. With **super streams**, each partition maintains its own log, offsets, and producer dedup state; to preserve per-aggregate order, route the **same key to the same partition** and plan carefully around partition-count changes.

### Example: Named Producer Config (Without Sub-Entry)

```java
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.Producer;

public final class NamedProducerFactory {
    public static Producer create(Environment environment) {
        return environment.producerBuilder()
                .stream("lab.stream.flow.008")
                .name("lab-flow-producer-008")
                .subEntrySize(1)
                .batchSize(256)  // publishing frame batching still works
                .build();
    }
}
```

**Only one live instance may use that name** on the same stream; on restart, query `getLastPublishingId()`/resume properly and keep `eventId → publishingId` mapping tied to the business source—never share this name across competing pods. `batchSize` still works without sub-entry batching. If your system needs multiple concurrent writers, split producer names/partitions or enforce a fenced single-leader dispatcher.

### Impact on Producer Retries

The Stream Java Client defaults to `retryOnRecovery=true`, republishing unconfirmed messages after reconnects, yet:

- Without an appropriate logical producer name/dedup setup, **a persisted message whose confirm was lost can be appended again**.
- With dedup enabled across multiple instances sharing a name, ID races can cause the broker to filter **a valid new event**.
- With sub-entry compression enabled, exact per-message deduplication is not guaranteed.
- Always enforce consumer idempotency and never delete source business obligations while publish status is uncertain.

**Exactly-once business processing never arises automatically from producer names or credits.** Across external stores/APIs (DB/HTTP), rely on idempotency keys, outboxes, and reconciliation.

## 23. Flow Control During Broker Restarts or Failover

When a stream leader or replica slows down or changes roles:

```mermaid
sequenceDiagram
    participant P as Stream Producer
    participant L as Stream Leader / broker
    participant R as Replica/Disk
    participant C as Stream Consumer
    P->>L: Batches of messages
    L->>R: Append/replicate
    Note over L,R: Lag/leader transition slows confirms
    P->>P: maxUnconfirmed hit -> send blocks
    L--xP: Some confirms may be lost
    Note over P: Outcome UNKNOWN, retryOnRecovery possible
    C->>L: Subscription with chunk credits
    L-->>C: Resumed chunks when available
    C->>C: Dedup/checkpoint after business commit
```

**Never reflexively raise credits or `batchSize` during a broker election.** Increasing in-flight buffers holds more unconfirmed data needing replay and spikes memory while the real cause is replication or networking. During recovery, producer replays of unconfirmed batches can create bursts; apply rate limits and consumer idempotency.

### Signals to Inspect Together

- Stream leader/replica online status, disk/replication lag, and recovery logs.
- Producer confirmation latency and incomplete callbacks.
- Broker flow-control flags or resource alarms.
- Client reconnect counts, outstanding message counts, and enqueue timeouts.
- Consumer subscription credit/dispatch rates, stream tail, and stored offsets.
- Reconciled business completion, loss, and duplicate counts.

Never delete a stream or reset consumer offsets to `next()` to "clear lag" while business obligations remain unmet; that **drops data**, not fixes flow control.

## 24. Runbook: Producer Slow or Blocked

### A. `Producer#send` Blocks or Hits Enqueue Timeout

1. Verify you are using the **RabbitMQ Stream Java Client**, not an AMQP 0-9-1 producer.
2. Record `maxUnconfirmedMessages`, confirmed/unconfirmed counts, `enqueueTimeout`, producer count, and connections.
3. Check whether confirmation callbacks perform synchronous DB/HTTP calls or block too long.
4. Measure confirm p50/p95/p99 and inspect broker resource alarms, stream replication, and disk latency.
5. If client `maxUnconfirmed` is the sole bottleneck while the broker has headroom, increase it **conservatively** while watching JVM heap and queued bytes.
6. If the broker is enforcing flow control, **do not raise client limits to push past backpressure**; fix the storage/replication bottleneck and throttle ingress.
7. On enqueue timeout, keep the source event in an outbox when publish status is unknown; retry with backoff keeping the same event ID.
8. Verify post-change that confirm p99, send blocking, memory, and business outcomes all meet SLO.

### B. Broker Blocks a Publishing Connection

1. Inspect Stream Plugin `stream.initial_credits`/`credits_required_for_unblocking` and active publishing connection count.
2. Inspect stream leader, replication traffic, disk throughput/latency, and memory/disk alarms.
3. Identify which app caused the burst; apply rate limits/quotas at the source.
4. Verify whether `batchSize`/sub-entry actually lowered overhead or whether raw payload bytes/s remain too high.
5. Consider raising broker credits **only in staging/benchmarks** once memory headroom and stop conditions are verified.
6. Never configure different nodes inconsistently so publishers behave unpredictably per endpoint.
7. Verify blocked/unblocked counts, confirm rate, and broker resource recovery before rollout.

### C. Producer p99 Latency Rises After Enabling Batching

1. Measure message arrival rates in 1s/10s buckets; is traffic sparse?
2. Inspect actual `batchSize` and `batchPublishingDelay`; check whether dynamic batching applies in your client version.
3. Measure client queueing wait, network RTT, and broker confirm latency separately.
4. Lower batch delay or size for latency-sensitive workloads if p99 breaches SLO.
5. Inspect codec CPU/copy overhead if compression was enabled simultaneously.
6. Include synthetic low-rate tests instead of optimizing solely for peak messages/s.

### D. Duplicates Increase After Enabling Sub-Entry Batching

1. Confirm whether the producer uses `subEntrySize > 1` and/or non-`NONE` `Compression`.
2. Inspect logs for publish retries, connection recovery, producer names, and publishing IDs.
3. Verify **no producer name has multiple active writers**.
4. Reconcile event IDs against business effects; distinguish duplicate deliveries from duplicate business commits.
5. If the contract requires strict publish deduplication, revert to `subEntrySize=1` with an ordered named producer.
6. Keep consumer idempotency active even when broker dedup runs, because DB side effects are independent.

## 25. Runbook: Consumer Stalls or Heap Grows

### A. Consumer Receives a Few Chunks and Stops

1. Inspect the Stream Client **flow strategy**; are you using `creditWhenHalfMessagesProcessed` or a count-based strategy?
2. Is `context.processed()` called **strictly once** after each message completes?
3. Are handler exceptions swallowed, futures left incomplete, or DB transactions hung?
4. Is the client replenishing credits as processing progresses? Inspect client telemetry/logs.
5. Never raise `stream.initial_credits` on the broker: that is a **publisher control**, not consumer credits.
6. If a handler is stuck on a poison event, use bounded retries/quarantine or supervised stop/resume.
7. After fixing, monitor consumer processed rate, chunk dispatch rate, credit stalls, and stored offsets.

### B. Consumer JVM Heap/GC Climbs Rapidly

1. Measure `initialCredits`, p95/p99 messages/chunk, and **decompressed** payload sizes.
2. Check whether the handler returns immediately after `executor.submit` into an **unbounded** queue.
3. Switch to a bounded queue/executor and avoid retaining multiple payload copies or huge decoded object graphs.
4. Adopt `creditWhenHalfMessagesProcessed` when downstream processing feedback is needed.
5. Lower `initialCredits` when chunk byte sizes are large; never assume 5 credits = 5 messages.
6. Check compression codec/decompression limits; one chunk can unpack into large memory buffers.
7. Consider isolation: move slow consumers off shared connections and cap threads/heap.
8. Measure true committed event rate; if still below ingress, scale consumer capacity or throttle the source.

### C. Processing Succeeds, Yet Restarts Replay Many Records

1. Check consumer name, tracking strategy, and `storeOffset` interval.
2. Verify the application **commits business effects before storing offset checkpoints**.
3. With batch checkpointing every 2,000 records, replaying up to ~1,999 after a crash is normal.
4. Maintain an idempotent processed-event ledger; never "solve" this by setting `next()` and skipping data.
5. Measure checkpoint lag and retention window; tune the interval to match SLOs and recovery budgets.
6. If async tasks complete out of order, store the **contiguous committed offset**, not the highest finished offset.

### D. Consumer CPU Spikes After Enabling Compression

1. Verify which codec producers send and which client versions consumers run.
2. Measure decompression CPU/time, heap allocation, and p99 decompressed chunk bytes.
3. Test `NONE`/`SNAPPY`/`LZ4`/`ZSTD` on representative workloads, measuring **end-to-end business throughput**.
4. Increase consumer/super-stream partitions where ordering contracts allow, rather than adding threads on one stream that cause out-of-order commits.
5. If payloads are already compressed upstream, consider disabling sub-entry compression to save CPU.
6. Align max decompressed batch/chunk limits across broker and clients rather than raising them unboundedly.

### E. Consumer Lag Exceeds Retention

1. Measure `oldest unprocessed event age` against stream retention/`max-age`.
2. Check backlog growth = `ingress - actual business commit rate`.
3. If commit rate stays sustainably below ingress, **more credits only pull more data into RAM**.
4. Scale processing capacity/partitions safely and fix slow DBs/consumers.
5. Throttle producer rates or preserve a durable external source during upgrades.
6. Review retention/backups against business RPO; if data has been truncated, restore from source event stores/outboxes/backups rather than expecting offsets to recreate data.

## 26. Failure Scenarios and Proper Classification

| Failure | Symptom | Proper Handling |
| --- | --- | --- |
| Producer hits `maxUnconfirmedMessages` | `send` blocks or negative enqueue | Backpressure/rate-limit; never delete source events |
| Broker has many unconfirmed messages | Stream publisher connection blocked | Reduce ingress, inspect disk/replication |
| Consumer out of credits | No new chunks despite retained log | Inspect replenishment/`processed()` and downstream progress |
| Chunk carries huge message count | Consumer receives big burst | Lower credits / bounded decode + worker queue |
| Consumer credits on arrival while DB is slow | Heap/tasks grow | Progress-based strategy and bounded executor |
| Publisher uses sub-entry + reconnect | Valid duplicate messages may occur | Event ID / consumer idempotency |
| Two pods share one producer name | Publishing ID overlap; may drop unrecorded events | Single owner/fencing, distinct names/partitions |
| Confirm callback times out | Publish outcome may be UNKNOWN | Outbox/retry with the same event ID |
| Offset stored before business commit | Crash can drop business work | Checkpoint only after contiguous commits |
| Offset stored lazily | Replay duplicates after restart | Idempotent consumer, checkpoint SLO |
| Retention prunes old offsets | Cannot replay from stream | Rehydrate from durable source/backup |
| Codec unsupported by one client | Consumer decode fails | Interop testing, gated rollout |
| Compressed group too large | Consumer OOM / decode limit failure | Byte/size caps at producer/broker/consumer |
| Wire frame exceeds limit | Broker rejects publish | Split batches appropriately; check `stream.frame_max` |
| Stream leader failover | Client reconnects; in-flight UNKNOWN | Recovery/backoff/offset+event reconciliation |
| Consumer code calls `basic.qos` on Stream Client | Does not control Stream chunk credits | Use `ConsumerFlowStrategy` |

### Frame Max and Heartbeat Are Also Constraints

RabbitMQ Stream Plugin docs cite a default `stream.frame_max` of **1 MiB**; max configurable frame size depends on release. Raising `batchSize` or `subEntrySize` **must not push wire frames past the limit**. Client and broker handle framing/packing per implementation; test max payload sizes rather than estimating purely from raw payload size.

The default Stream Protocol server heartbeat is **60 s** per plugin docs. Setting it too low over congested networks or high compression CPU can trigger false-positive connection drops, causing extra retries and `UNKNOWN` states. The docs caution that very low values like 1 s easily cause false positives; benchmark and size to your network rather than dropping heartbeat to 1 s to "fail fast."

### Stream Topology and Advertised Addresses

The Java Stream Client uses topology discovery to choose the **stream leader for publishing** and a **suitable member/replica for consuming**, because reading chunks depends on where data lives. If the broker advertises a hostname unresolvable from the client (Docker/Kubernetes/LB), producers/consumers can fail to connect even though port 5552 is open on the entry node. Inspect `stream.advertised_host`/`advertised_port`, TLS counterparts, or client `addressResolver`. This is a **connectivity bug**, not a lack of consumer credits.

## 27. Operational Practices That Prevent New Incidents

- **Pin versions:** record exact RabbitMQ, Erlang/OTP, Java Stream Client, and Spring AMQP versions.
- **TLS & permissions:** use `rabbitmq-stream+tls://` with trust/hostname verification; dedicated vhost for streams and least-privilege credentials.
- **Connection locality:** stream producers connect to the leader, consumers to data-holding members; avoid load balancers breaking locality or returning unreachable addresses.
- **Rate limits:** cap publish/s and bytes/s per source/tenant so one tenant cannot starve the stream cluster.
- **Quotas:** bound outstanding messages, executor backlog bytes, active streams/consumers, and disk retention.
- **Persistence:** broker replication does not replace business truth/outboxes when publish states are `UNKNOWN`.
- **Monitoring:** inspect resource alarms, latencies, and capacity before increasing credits or batching.
- **Change management:** never enable a new compression codec on a shared stream until every consumer platform is tested.
- **Recovery:** never reset offsets to `next()` or delete a stream just to zero out lag.
- **Privacy:** never log PII payloads to debug chunks; use hashed event IDs, tracing, and access controls.

## 28. Practice Labs With Objectives and PASS Criteria

**Common prerequisites:** use an isolated lab cluster/vhost, synthetic stream `lab.stream.flow.008`, and permission to configure plugins. Never change broker credits or retention on production or shared clusters. For each lab, record `runId`, client/broker versions, source message count, confirmation count, and unique business commit count; reset to baseline afterward.

### Lab A — Distinguishing Stream Protocol From AMQP 0-9-1

1. Verify the lab broker has `rabbitmq_stream` enabled and Stream Protocol port 5552 open.
2. Use `Environment.builder()` in the Stream Java Client to publish/consume synthetic events.
3. Compare with an AMQP 0-9-1 client over 5672 reading a stream queue in a separate test.
4. Identify which APIs expose `batchSize`/`subEntrySize` and which expose `basic.qos`.
5. **PASS:** accurately explains why `basic.qos(prefetch)` does not control Stream Protocol chunk credits.

### Lab B — Frame Batching Without Sub-Entry

1. Keep `subEntrySize=1`, `Compression.NONE`.
2. Measure `batchSize=32,100,256,1024` with 512 B and 4 KiB payloads.
3. Record confirmed msgs/s, frame-size distribution, and p99 confirm latency.
4. **PASS:** observes frame batching boosts throughput even while every message stays its own entry.

### Lab C — Impact of `batchPublishingDelay` at Low Ingress

1. Hold `batchSize=256` at 50 msgs/s.
2. Test delays of 5, 20, and 100 ms.
3. Record p50/p95/p99 from `send` to publisher confirm.
4. Repeat at 50,000 msgs/s.
5. **PASS:** produces a table illustrating the flush-delay vs. overhead trade-off without claiming one optimal delay for all rates.

### Lab D — Sub-Entry and Duplicates/Recovery

1. Use a fresh lab stream and a named producer with one active instance.
2. Compare `subEntrySize=1,8,16` in separate runs.
3. Trigger a client reconnect while messages are outstanding (lab only).
4. Reconcile event IDs at the consumer, recording duplicates and publish outcomes.
5. **PASS:** does not claim full dedup when `subEntrySize > 1`, and enforces idempotency.

### Lab E — Real Compression Ratios

1. Build two payload sets: repetitive-schema JSON (compressible) and random/high-entropy bytes.
2. Keep `subEntrySize=16`.
3. Test `NONE`, `GZIP`, `SNAPPY`, `LZ4`, `ZSTD` on clients with codecs.
4. Measure wire bytes, storage growth, producer/consumer CPU, JVM allocations, and p99 latency.
5. **PASS:** selects codecs based on *end-to-end* throughput/latency and interoperability, not smallest compressed file alone.

### Lab F — Client `maxUnconfirmedMessages`

1. Cap at 256, 2048, then 10000 messages in separate runs.
2. Throttle confirm speed via controlled broker load in the lab.
3. Measure when `Producer#send` blocks, enqueue timeouts, and memory growth.
4. **PASS:** clearly distinguishes **producer client limits** from **broker `stream.initial_credits`**.

### Lab G — Broker Publisher Credits (Isolated Lab Cluster Only)

1. Baseline with default server settings.
2. Stepwise vary `stream.initial_credits`/`credits_required_for_unblocking` in an isolated environment per your release's config rules.
3. Hold Java producer limits and source rate constant.
4. Measure blocked/unblocked behavior, confirm p99, and broker memory.
5. **PASS:** documents memory cost vs. benefit; does not push extreme values to production solely for peak throughput.

### Lab H — Consumer Credits Are Chunks

1. Populate a stream with many messages and enable metrics to inspect chunks and messages per chunk.
2. Subscribe with low `initialCredits` across runs and observe dispatch counts.
3. Compare chunk counts against received message counts; test controlled flow strategies.
4. **PASS:** proves with lab numbers that `5 credits` **does not equal** `5 messages`.

### Lab I — `processed()` Not Called

1. Configure `creditWhenHalfMessagesProcessed()`.
2. In a synthetic lab consumer, intentionally **omit calling `processed()`**.
3. Observe dispatch stalling once credits drain even though the stream still holds data.
4. Add `processed()` strictly once after durable processing in a fresh run.
5. **PASS:** demonstrates the difference between "broker has messages" and "consumer has flow credits."

### Lab J — Default Credit-on-Arrival With a Saturated Async Executor

1. Have the handler submit a 100 ms DB task and return immediately.
2. Use default credit-on-arrival and an unbounded executor **inside a memory-guarded lab**.
3. Observe task queue and heap growth.
4. Replace with a bounded `ArrayBlockingQueue` and a progress-based strategy.
5. **PASS:** proves lower memory backlog and steadier commit rate, or explains the trade-off.

### Lab K — Checkpointing Offsets After DB Commit

1. Build an idempotent DB subscriber.
2. Process 10,000 events, storing offsets in batches of 2,000 messages.
3. Crash the consumer after DB commit yet before the next checkpoint.
4. Restart and measure replayed/duplicate physical events.
5. **PASS:** 0 duplicate business side effects and zero skipped uncommitted work.

### Lab L — Async Out-of-Order Offsets

1. Publish E101..E104; delay E102 relative to E103/E104.
2. Log completion order.
3. Demonstrate the anti-pattern of checkpointing offset 104 while E102 is uncommitted (lab only).
4. Observe the risk of dropping E102 after restart.
5. Fix with a **contiguous checkpoint** or ordered worker lane.
6. **PASS:** every business event reaches a terminal outcome and checkpoints never skip a gap.

### Lab M — Compression With Polyglot Consumers

1. Have a Java producer enable `subEntrySize=16` with an approved codec.
2. Read the same stream from another client (Go/.NET/Python as applicable).
3. Verify codec support, payload bytes/hashes, event counts, and memory.
4. **PASS:** every consumer decodes cleanly with zero silent data corruption.

### Lab N — Large Decompressed Chunks

1. Send synthetic payloads of increasing size within safe bounds.
2. Build sub-entry batches and observe max decompressed bytes.
3. Compare size caps across producer, broker, and consumer.
4. **PASS:** over-limit batches fail visibly and cleanly without OOM or infinite retry loops.

### Lab O — Consumer Slower Than Producer and Retention

1. Producer emits 10,000 messages/s; consumer commits at most 3,000/s in a monitored lab.
2. Record backlog growth over time and estimate drain duration.
3. Observe oldest unprocessed event age vs. retention window.
4. Raise credits in one run while keeping DB commit rate fixed.
5. **PASS:** explains why adding credits cannot fix a processing-capacity deficit.

### Lab P — Failover With Unconfirmed Messages

1. Publish synthetic event IDs from an outbox.
2. Trigger a network disconnect or leader failover in the lab only.
3. Reconcile confirmed/negative/timeout callbacks against consumer committed IDs.
4. Have the client retry outstanding items with the same event IDs; if using a named producer, uphold publishing ID/ownership rules.
5. **PASS:** 0 lost business obligations and 0 duplicate side effects despite duplicate physical deliveries.

### Lab Q — Spring AMQP Stream vs. `RabbitTemplate`

1. Build a Spring app with compatible `spring-rabbit-stream`.
2. Configure `RabbitStreamTemplate` and `StreamRabbitListenerContainerFactory` with `ConsumerFlowStrategy`.
3. Compare against `RabbitTemplate`/`SimpleRabbitListenerContainerFactory` over AMQP 0-9-1.
4. **PASS:** accurately maps which configs govern native Stream Protocol vs. AMQP prefetch/batching.

### Lab R — End-to-End Optimization Exercise

Given two workloads: 200,000 events/s logging, and 200 events/s notifications requiring p99 under a lab threshold. For each workload, choose `batchSize`, delay, sub-entry, compression, in-flight limits, consumer credits/strategy, and retention. Document rationale, failure modes, monitoring, and benchmark evidence.

**PASS:** avoids reusing one config for both differing SLOs and provides a rollback plan when memory, latency, or duplicates breach thresholds.

## 29. Self-Check Questions

1. In what consumer flow-control unit does the RabbitMQ Stream Protocol differ from AMQP 0-9-1?
2. Why does a stream not delete messages from the log after a consumer finishes processing them?
3. What is the difference between a publishing frame, a sub-entry, and a broker chunk?
4. Does `batchSize=100` guarantee one consumer credit delivers exactly 100 messages?
5. Does `batchPublishingDelay` delay consumer delivery like a scheduled message?
6. Why is an overly large `batchSize` usually poor for low-rate streams?
7. Does `subEntrySize=1` disable publishing-frame batching?
8. Why can sub-entry batching prevent publisher deduplication from being fully guaranteed?
9. Does sub-entry compression happen on the broker or on producer/consumer clients?
10. Does enabling Zstd on already-JPEG/gzipped payloads always save significant disk or network?
11. When raising compression ratios, which CPU/heap metrics should you measure alongside?
12. What is the documented RabbitMQ 4.4 default for broker `stream.initial_credits`?
13. How does `stream.credits_required_for_unblocking` differ from `stream.initial_credits`?
14. Do those two broker settings control consumer chunk credits?
15. How does Java Client `maxUnconfirmedMessages` differ from server publisher credits?
16. If `Producer#send` blocks, can you immediately conclude the broker has failed?
17. At which stages do `enqueueTimeout` and `confirmTimeout` occur?
18. Why shouldn't a confirmation callback run blocking HTTP or DB calls?
19. Does one consumer credit let the broker send one message or one chunk?
20. If a chunk holds 800 messages and `initialCredits=5`, can dispatched messages exceed 5?
21. Why can the default credit-on-arrival consumer strategy misbehave with callbacks that submit async tasks?
22. Which signal drives `ConsumerFlowStrategy.creditWhenHalfMessagesProcessed()`?
23. What happens if an app forgets to call `context.processed()` with a count-based strategy?
24. Why is calling `context.processed()` twice for one message dangerous?
25. Does `context.processed()` mean the business DB transaction committed?
26. Does `context.storeOffset()` delete messages from the log?
27. What offset does a consumer start at by default, and why might a lab reading older data need `first()`?
28. Why are RabbitMQ Stream offsets not necessarily contiguous across business messages?
29. With async workers, may you checkpoint 104 while 102 is still uncommitted?
30. When a consumer restarts and replays already-committed messages, what mechanism does the system need?
31. Within what scope do `ProducerBuilder.name` and publishing ID provide deduplication?
32. How can two publisher instances sharing a producer name cause a valid new event to be wrongly filtered?
33. Does `retryOnRecovery=true` guarantee a single business side effect?
34. With super streams, why is routing the same aggregate key to the same partition important?
35. Why won't raising consumer `initialCredits` fix a DB commit rate lower than the producer rate?
36. If ingress is 20,000/s and consume is 8,000/s, roughly how much does backlog grow in 5 minutes?
37. When retention deletes offsets older than a checkpoint, what can happen?
38. How does `stream.frame_max` constrain publish frame sizes?
39. Why can a client fail to connect to the stream leader even when entry node port 5552 is open?
40. Where do `RabbitStreamTemplate` and `StreamListenerContainer` differ from `RabbitTemplate`/`basic.qos`?
41. When the broker hits memory alarms and flow control, should you immediately raise server credits to speed up producers?
42. Why does a benchmark need both low-rate latency and high-rate throughput measurements?
43. What evidence is required to confirm a batching change does not drop business obligations?
44. When a producer gets a negative confirmation or timeout, why must the event stay in the outbox?
45. Why shouldn't event IDs or tenant IDs become high-cardinality Prometheus labels?
46. How does a bounded executor on the consumer differ in purpose from `maxUnconfirmedMessages` on the producer?
47. Which client platforms must be tested for a compression codec before rollout?
48. Why isn't falling queue depth or stream lag sufficient proof of business correctness?

## 30. Official References

- [RabbitMQ — Stream Plugin](https://www.rabbitmq.com/docs/stream): connection ports, publisher flow control/`initial_credits`, consumer chunk credit semantics, heartbeat, and frame max.
- [RabbitMQ — Streams and Super Streams](https://www.rabbitmq.com/docs/streams): retention, offsets, stream queue semantics, super streams, and topology management.
- [RabbitMQ Stream Java Client — Reference, stable](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/): producer batching, sub-entry compression, deduplication, `maxUnconfirmedMessages`, consumer flow strategies, and offset tracking.
- [RabbitMQ Stream Java Client — ProducerBuilder API](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/api/com/rabbitmq/stream/ProducerBuilder.html): builder defaults, `batchSize`, `batchPublishingDelay`, `subEntrySize`, `compression`, `enqueueTimeout`, `retryOnRecovery`.
- [RabbitMQ Stream Java Client — ConsumerFlowStrategy API](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/api/com/rabbitmq/stream/ConsumerFlowStrategy.html): arrival/progress-based credit methods and `processed()` semantics.
- [RabbitMQ — Stream Client Connections](https://www.rabbitmq.com/docs/stream-connections): stream leader/replica locality and cluster advertised host/port.
- [RabbitMQ — Stream Core vs Plugin](https://www.rabbitmq.com/docs/stream-core-plugin-comparison): differences between Stream Protocol, AMQP 0-9-1, and sub-entry/compression capabilities.
- [RabbitMQ — Effectively-Once Stream Processing](https://www.rabbitmq.com/docs/stream-effectively-once-processing): publishing IDs, sub-entry batching caveats, and processing correctness.
- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control): broker publisher backpressure and flow states; contrast with Stream Protocol consumer chunk credits.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): queues/streams, node resource alarms, Management, and Prometheus.
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability): network failures, publisher confirms, replays, and message duplicates.
- [RabbitMQ — Stream PerfTest](https://github.com/rabbitmq/rabbitmq-stream-perf-test): Stream Protocol throughput and latency benchmarking tool.
- [RabbitMQ — Delivery Optimization for Streams (26/09/2025)](https://www.rabbitmq.com/blog/2025/09/26/stream-delivery-optimization): how the broker builds chunks and optimizes stream reads under load, notably since RabbitMQ 4.2.
- [Spring AMQP — Using the RabbitMQ Stream Plugin](https://docs.spring.io/spring-amqp/reference/stream.html): `spring-rabbit-stream`, `RabbitStreamTemplate`, `StreamListenerContainer`, `ProducerCustomizer`, and `ConsumerCustomizer`.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): for comparison against the traditional AMQP path, **not** the native Stream Protocol client.

## 31. Key Takeaways

**RabbitMQ Stream Protocol has multiple batching layers.** `ProducerBuilder.batchSize` and `batchPublishingDelay` pack messages into publishing frames; `subEntrySize` packs messages inside an entry and enables **client-side compression**; meanwhile, the broker writes and dispatches **chunks** it manages itself. These three layers do not share the same size or unit. In particular, **sub-entry batching restricts broker-side deduplication**, so test recovery and duplicates before enabling it on critical data.

**There are two distinct credit mechanisms:** broker `stream.initial_credits`/`stream.credits_required_for_unblocking` protect **publisher connections with unconfirmed messages**, while `ProducerBuilder.maxUnconfirmedMessages` bounds the **producer client**. On the consumer side, **one credit permits dispatching one chunk**, which can hold many messages. `ConsumerFlowStrategy` governs when more credits are requested; progress-based strategies require calling **`context.processed()` strictly once after work finishes**, never to be confused with offset checkpoints or AMQP `basic.ack`.

**Optimization is not just pushing the highest messages/s.** Evaluate p99 latency, confirmed/committed rates, broker disk/replication, JVM memory/GC, decompression CPU, offset lag, retention, unknown publish outcomes, and business duplicates together. If producers persistently outpace consumers, backlog grows; raising batches or credits never raises DB commit capacity. Rely on bounded queues, idempotency, contiguous offset checkpoints, backoff, and a durable replay source.

When you align **SLO-driven batching → broker/client backpressure → consumer chunk credits matched to processing capacity → offset tracking and business commits at the right boundaries**, the Stream Protocol handles high-throughput log/event workloads without turning memory, replication, or downstreams into uncontrolled bottlenecks. Consider tuning successful only when **throughput, resource cost, latency, and post-failure business outcomes are all measured**, not when a single throughput chart spikes.
