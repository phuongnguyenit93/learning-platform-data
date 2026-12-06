# Distinguishing Item-Based Demand from Byte-Based Bandwidth Limits

In reactive communication, a subscriber requests data by the number of items it can process. RSocket uses this flow control mechanism to regulate streams: the receiver grants permission for a number of payloads, and the sender emits only within the granted demand. However, a payload can be just a few bytes or many megabytes in size. Therefore, a limit of 100 items does not mean a limit of 100 KB, and regulating demand does not automatically enforce a bandwidth cap in bytes per second.

Realtime design needs to separate two questions: **how many pending items may be sent** and **how many bytes may be transmitted over a time interval**. The first question belongs to item-based flow control in Reactive Streams/RSocket. The second question requires measuring encoded data size and applying a byte-limiting policy at the appropriate layer. This article explains the difference, how they work together, and how to build a controlled Java/Spring RSocket pipeline.

## Learning Objectives

After this lesson, you will be able to:

- Explain that Reactive Streams demand counts items, not bytes.
- Identify the role of REQUEST_N in request-stream and request-channel.
- Distinguish flow control, message size limits, throughput limits, and concurrency throttling.
- Estimate or measure serialized payload size, metadata, and transport overhead.
- Design bandwidth limits using byte budgets or token buckets.
- Combine item-based throttling with byte-based throttling while preserving backpressure and cancellation.
- Measure throughput, queues, and message sizes in an RSocket system.

## 1. Demand in Reactive Streams Is Counted in Items

Reactive Streams defines a subscription between a Publisher and a Subscriber. The Subscriber requests more data via an operation equivalent to **request(n)**, where n is the number of items the subscriber is ready to receive. The Publisher must honor demand and must not emit additional items without corresponding demand.

Example:

~~~java
Flux<Integer> numbers = Flux.range(1, 1_000);

numbers.subscribe(new BaseSubscriber<>() {
    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        request(5);
    }

    @Override
    protected void hookOnNext(Integer value) {
        process(value);
        request(1);
    }
});
~~~

The Subscriber requests the first five items, then requests one more item after each processing step. Demand here counts Integer items. Reactive Streams does not know whether an item will serialize to 12 bytes or 2 MB.

This remains true when items are large objects:

~~~java
Flux<Report> reports = reportService.streamReports();
~~~

One Report may contain a few short fields, while another Report contains long lists, large text, or embedded data. If the subscriber requests 10 items, the publisher is allowed to emit up to 10 items under current demand, but their total size can vary widely.

### 1.1. Example: Same Demand, Different Data Volumes

Suppose a request-stream is granted a demand of 20:

| Average size per payload | Payloads requested | Estimated total data |
|---:|---:|---:|
| 200 bytes | 20 | 4,000 bytes |
| 4 KB | 20 | 80 KB |
| 500 KB | 20 | 10 MB |

The same demand can lead to data volumes differing by thousands of times. Therefore, request(n) helps control the number of items allowed to be emitted, but cannot replace size or bandwidth limits.

### 1.2. Why Did Reactive Streams Choose Item-Based Demand?

Publishers and Subscribers can work with many different data types. The Reactive Streams interface does not require frameworks to know how to serialize every object type in order to count bytes. An item might be an integer, a record, a buffer, or an application-specific object.

Item-based demand provides a simple contract to coordinate production and consumption rates. Applications requiring byte limits must add size measurement where the actual data representation is known.

## 2. RSocket Propagates Demand via REQUEST_N

RSocket carries Reactive Streams flow control over the protocol. For stream-based interactions, the receiver grants an initial item count and can grant additional demand once it has consumed data.

- In **request-stream**, the client sends the request along with the initial number of items it is ready to receive. When more data is needed, the client sends a REQUEST_N frame.
- In **request-channel**, both sides can simultaneously send and receive streams. Demand for incoming data on each side is managed independently; each side must grant demand for the payloads it receives.
- In **request-response**, the interaction has a single response, so the semantics are not a multi-item stream requiring continuous demand grants like request-stream.
- **fire-and-forget** has no response stream for the caller to consume.

REQUEST_N carries a count of requested items. This value does not represent byte count, network frame count, or allowed kilobytes of transmission.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as RSocket server
    C->>S: REQUEST_STREAM (initial request N = 8)
    S-->>C: PAYLOAD 1
    S-->>C: PAYLOAD 2
    S-->>C: PAYLOAD 3
    Note over C: Client processes items
    C->>S: REQUEST_N (N = 4)
    S-->>C: PAYLOAD 4
    S-->>C: PAYLOAD 5
    S-->>C: PAYLOAD 6
    S-->>C: PAYLOAD 7
~~~

The diagram illustrates item-based demand. The sizes of the seven payloads may be unequal; the protocol does not derive a byte budget from N.

### 2.1. What Does Flow Control Help With?

Flow control prevents a sender from pushing unbounded payloads to an unready subscriber. It helps:

- Reduce the risk of overwhelming the receiver with too many pending items.
- Allow the subscriber to request data according to its consumption capacity.
- Propagate demand signals through reactive publishers and operators.
- Support cancellation when the subscriber is no longer interested in the stream.

Flow control does not by itself solve the following issues:

- A single overly large payload.
- Total bytes transmitted per second exceeding the application quota.
- Multiple concurrent streams saturating bandwidth together.
- An operator holding too many bytes in a buffer even when the item count is small.
- Data serializing or compressing to a larger size than expected.

## 3. Distinguishing Types of Limits

The following mechanisms are often loosely grouped under "throttling," but they control different quantities:

| Mechanism | Controlled Quantity | Example |
|---|---|---|
| Reactive Streams demand / RSocket REQUEST_N | Number of items | Request 32 more payloads |
| take(N) | Total items in a stream | Terminate after 500 items |
| limitRate(N) | Size of upstream demand batches | Split demand into smaller batches |
| Max payload/frame length | Size of a single payload or frame | Reject messages exceeding the limit |
| Byte rate limiter | Bytes per unit of time | Average at most 2 MB/s |
| Concurrency limit | Number of active tasks or requests | At most 8 concurrent enrichment calls |
| TCP congestion/receive window | Bytes in flight or awaiting acknowledgment at the TCP layer | Throttle transmission based on network state |

A system may need to use several mechanisms simultaneously. For instance, RSocket flow control limits items sent per demand, the server sets a max payload size to block oversized messages, and a byte rate limiter caps total volume emitted per second.

## 4. Payload Size and Bytes on the Wire

To limit bandwidth, you first need to define which "bytes" are being measured. A Java object has no fixed wire size. A codec can serialize it into JSON, CBOR, Protobuf, or another binary format.

An RSocket payload contains a data section and optionally metadata. When encoded into a frame, there are also protocol headers and transport costs. If TLS or WebSocket is used, the wire carries additional overhead from those layers.

You can picture it as:

~~~text
Java Object
    -> serialize data
    -> encode metadata
    -> RSocket payload
    -> RSocket frame (headers and framing)
    -> transport (TCP or WebSocket)
    -> TLS / IP / Ethernet (if present)
~~~

Accordingly, distinguish among:

1. **Object size in heap**: depends on the JVM and object graph, and does not directly reflect bytes sent.
2. **Serialized data size**: number of bytes in the data and metadata representation produced by the codec.
3. **RSocket frame size**: includes the payload plus protocol headers/framing.
4. **Network wire bytes**: also includes transport, TLS, TCP/IP, retransmissions, and other overhead.

If the goal is an application quota, usually measure serialized data and metadata bytes. If the goal is link utilization or network billing, measure at the transport or network layer to include overhead. Do not double-count layers when aggregating metrics.

### 4.1. Both Data and Metadata Consume Bytes

For example, a message has:

- JSON data: 1,200 bytes.
- Routing metadata: 24 bytes.
- Trace metadata: 80 bytes.
- Tenant metadata: 32 bytes.

Application-level payload budgets must count both data and all metadata entries. Measuring only data will underestimate message size. For small messages, metadata and framing can represent a substantial share.

### 4.2. Compression Changes Byte Counts

Compression can reduce network bytes transmitted, but increases CPU usage and can add latency. Determine whether quotas apply before or after compression:

- **Application data quota**: measure bytes after serialization but before compression. This reflects logical payload size and depends less on compression ratios.
- **Transport bandwidth quota**: measure actual bytes after compression and framing at the transport.

The two metrics serve different purposes. If the system uses compression, monitor both pre-compression and post-compression sizes to detect poorly compressing payloads or excessive CPU consumption.

## 5. Limiting the Size of a Single Message

A byte rate limiter controls bytes over time, yet a single oversized message can still cause memory pressure before the rate limiter gets a chance to throttle. Therefore, individual payload sizes must be bounded.

Message size limits can be enforced at multiple points:

- Input API: reject files or fields exceeding allowed dimensions.
- Pre-serialization: limit logical content size such as record count or text length.
- Post-serialization: measure actual bytes and reject oversized payloads.
- Transport: configure frame/message limits supported by the library and transport.

RSocket can fragment large payloads into multiple frames when fragmentation is supported and configured appropriately. Fragmentation helps transport payloads across frames, but does not reduce total payload bytes and does not replace quotas. Configure frame, message, and reassembly limits to match the implementation in use.

### 5.1. Measuring Size from Encoded Buffers

If the application already has an RSocket Payload, it can read the readable byte counts of the data and metadata buffers:

~~~java
int dataBytes = payload.getData().readableBytes();
int metadataBytes = payload.hasMetadata()
        ? payload.getMetadata().readableBytes()
        : 0;

long payloadBytes = (long) dataBytes + metadataBytes;
~~~

This is the size of data and metadata in the payload at measurement time. It does not yet include all headers, framing, or TCP/TLS/WebSocket overhead. When working with ByteBuf, adhere to the library's ownership and reference-counting rules; do not release buffers that the application does not own.

If you are at the Spring handler layer and only have a Java object, the exact size is known only after codec serialization. You can use the same codec to estimate or measure, but avoid accidentally serializing twice as that increases CPU and allocations. For accurate quota enforcement, instrument at the encode/framing boundary or use a single serialization path and measure the resulting buffer.

## 6. Byte-Based Bandwidth Limiting

Suppose a server is allowed to send at most an average of 2 MB per second to a client. Setting demand to 100 payloads is insufficient, because 100 payloads could be 20 KB or 200 MB. A byte-budgeting mechanism is needed.

### 6.1. Byte-Based Token Bucket

A token bucket is a common rate-limiting model:

- The bucket has a maximum capacity, measured in bytes.
- Tokens are replenished at a configured rate, e.g., 2 MB per second.
- Each message consumes tokens corresponding to its measured size.
- If insufficient tokens are available, the message must wait or be rejected according to policy.

Bucket capacity determines allowed burst size. Replenishment rate determines long-term average throughput. For example, a 2 MB/s rate with a 4 MB bucket allows a burst up to nearly 4 MB when full, after which it must wait for tokens to replenish.

~~~mermaid
flowchart TD
    A["Serialized payload"] --> B["Measure bytes"]
    B --> C{"Payload exceeds max message?"}
    C -- Yes --> D["Reject / emit error"]
    C -- No --> E["Request byte tokens"]
    E --> F{"Enough tokens?"}
    F -- Not yet --> G["Wait or reject per quota"]
    G --> E
    F -- Yes --> H["Deduct tokens"]
    H --> I["Send over RSocket"]
~~~

If a message is larger than the maximum bucket capacity, it will never acquire enough tokens. Therefore, max message size must be compatible with bucket capacity, or the limiter must have a dedicated policy for large messages.

### 6.2. Example Integrating a Limiter with Reactor

An application can define an abstraction that grants byte tokens:

~~~java
public interface ByteRateLimiter {
    Mono<Void> acquire(long bytes);
}
~~~

Suppose an encoder provides an estimated size close to the bytes to be sent:

~~~java
Flux<EncodedEvent> limited = encodedEvents
        .concatMap(event -> {
            long bytes = event.encodedSizeBytes();
            if (bytes > MAX_MESSAGE_BYTES) {
                return Mono.error(
                        new IllegalArgumentException("Message too large"));
            }
            return byteRateLimiter.acquire(bytes)
                    .thenReturn(event);
        });
~~~

This example illustrates combining a byte budget with a reactive pipeline; ByteRateLimiter and EncodedEvent are application-defined types. acquire completes only when sufficient budget is available. concatMap preserves emission order and does not pass the next message through the limiter before the current message is granted tokens. If concurrent processing is needed, flatMapSequential with bounded concurrency can be used, provided the limiter is thread-safe and emission order is preserved as required.

Place the limiter after size measurement and before sending. If measuring by pre-serialization estimates, add a safety margin and validate against post-encode metrics. For wire-byte quotas, instrument at the transport layer because payload size excludes full overhead.

### 6.3. Per-Client, Per-Tenant, and System-Wide Quotas

Limiters can be applied at multiple scopes:

| Scope | Purpose | Example |
|---|---|---|
| Per stream | Prevent one stream from consuming excessive resources | Max 256 KB/s for a single stream |
| Per connection | Limit total traffic on one connection | Max 2 MB/s for one RSocket connection |
| Per user or tenant | Enforce customer quotas | Tenant A max 20 MB/minute |
| Service-wide | Protect overall system capacity | Total egress does not exceed set budget |

Limiters at different scopes must work together. A client can open multiple streams; if only individual streams are limited, the client's total traffic can still scale with stream count. When quotas must be enforced across multiple server instances, counters or token buckets need a distributed mechanism or explicit per-instance quota allocation.

## 7. Combining Item Demand with Byte Budgets

A safe pipeline typically applies multiple layers of control:

1. Limit single-item size before allocating large resources.
2. Use demand to limit the number of items allowed to be emitted.
3. Use bounded concurrency for I/O or enrichment steps.
4. Measure bytes after serialization and apply a byte rate limiter.
5. Maintain buffer limits so pending data does not grow unboundedly.
6. Cancel work when the subscriber cancels or a deadline expires.

Example combining mechanisms:

~~~java
Flux<EncodedEvent> outbound = source
        .filter(Event::isRelevant)
        .map(encoder::encode)
        .filter(encoded -> encoded.encodedSizeBytes() <= MAX_MESSAGE_BYTES)
        .limitRate(32)
        .concatMap(encoded ->
                byteRateLimiter.acquire(encoded.encodedSizeBytes())
                        .thenReturn(encoded));
~~~

This pipeline enforces distinct limits:

- filter reduces the number of items to process.
- encode produces a representation whose size can be measured.
- size check filters out oversized messages.
- limitRate throttles upstream demand by item count.
- byteRateLimiter throttles bytes over time.

In production, do not silently drop oversized payloads with filter if the client needs to know data was rejected. Emit a structured error, record a metric, or route the event to a dead-letter path depending on semantics. If you need to cap the total number of items, use take separately; limitRate does not terminate a stream after a fixed item count.

### 7.1. Backpressure Does Not Replace Byte Queue Limits

A 100-item buffer holds 100 KB if each item is 1 KB, but can hold 1 GB if each item is 10 MB. Therefore, bounding buffers by item count alone is insufficient when sizes vary widely.

When queued items vary in size, track all of the following:

- Pending item count.
- Total pending bytes.
- Largest item size.
- Age of the oldest item in the queue.

If total bytes exceed the budget, the application must wait on upstream, reject, drop according to policy, or terminate the stream. For data that must be processed, persist durably rather than holding an unbounded in-memory queue.

### 7.2. Fairness Across Multiple Streams

A stream with small payloads at very high frequency can compete with a stream having large, infrequent payloads. If a limiter uses only a single global bucket, earlier-arriving streams can consume all tokens.

Hierarchical quotas can be applied:

- A service-wide bucket protects total egress.
- Per-tenant buckets ensure each tenant receives an appropriate budget share.
- Per-stream buckets prevent a single stream from exhausting a tenant's quota.

If fairness is required, choose an explicit scheduling algorithm such as weighted fair queueing or round-robin across tenant queues. Adding delays to individual streams alone does not guarantee global fairness.

## 8. Spring RSocket Example: Bounded Data Stream

The example below illustrates a handler emitting encoded events bounded by both item count and bytes. ByteRateLimiter, EncodedEvent, and encoder are application components:

~~~java
@Controller
public class TelemetryController {

    private static final int MAX_EVENTS = 500;
    private static final long MAX_MESSAGE_BYTES = 64 * 1024;

    private final TelemetryService telemetryService;
    private final EventEncoder encoder;
    private final ByteRateLimiter byteRateLimiter;

    public TelemetryController(
            TelemetryService telemetryService,
            EventEncoder encoder,
            ByteRateLimiter byteRateLimiter) {
        this.telemetryService = telemetryService;
        this.encoder = encoder;
        this.byteRateLimiter = byteRateLimiter;
    }

    @MessageMapping("telemetry.stream")
    public Flux<EncodedEvent> stream(
            @Payload TelemetryQuery query,
            Principal principal) {

        int maxEvents = Math.max(
                1, Math.min(query.maxEvents(), MAX_EVENTS));

        return telemetryService.streamVisibleTo(
                        principal.getName(), query.deviceId())
                .filter(TelemetryEvent::isValid)
                .map(encoder::encode)
                .concatMap(event -> {
                    long bytes = event.encodedSizeBytes();
                    if (bytes > MAX_MESSAGE_BYTES) {
                        return Mono.error(
                                new MessageTooLargeException(bytes));
                    }
                    return byteRateLimiter.acquire(bytes)
                            .thenReturn(event);
                })
                .take(maxEvents)
                .limitRate(32);
    }
}
~~~

This is an illustrative structure, not an implementation of a specific token bucket library. In a real integration, verify whether the encoder returns the exact byte count to be sent or only an estimate, whether the limiter handles cancellation while waiting for tokens, and at what scope the quota is applied.

Operator ordering is also a business decision. If take is placed before the limiter, the server can read at most that many events from upstream and then wait for tokens before sending. If the limiter is placed before take, items acquiring tokens may exceed the finally emitted items depending on prefetch and cancellation. Measure and check actual bytes to avoid consuming tokens for payloads canceled before transmission.

## 9. Measurement and Operations

To know whether the system respects limits, observe demand, item counts, and bytes as separate quantities.

### 9.1. Recommended Metrics

| Metric | Unit | Meaning |
|---|---|---|
| Payloads emitted | items/second | Emission rate by message count |
| Payload bytes | bytes/second | Size of serialized data and metadata |
| Wire bytes | bytes/second | Traffic measured at the transport/network layer |
| Payload size histogram | bytes | Message size distribution |
| Outstanding demand | items | Items requested but not yet consumed |
| Queued bytes | bytes | Volume of pending data |
| Queue age | milliseconds | Time items spend waiting |
| Rate-limit wait | milliseconds | Time spent waiting for byte budget |
| Rejected/oversized messages | items | Messages exceeding limits |
| Cancellation | count | Streams canceled and resources released |

Track p50, p95, and p99 of payload size, not only averages. A few extremely large messages can cause memory spikes even when the average size is small.

### 9.2. Calculating Byte Throughput

Application throughput over an interval can be computed as:

~~~text
byte_per_second = total_encoded_payload_bytes / elapsed_seconds
~~~

If measuring wire throughput, replace the numerator with transport bytes written or observed network bytes. Use the same measurement boundary when comparing against quotas.

For example, 10,000 messages per second averaging 100 bytes equals roughly 1 MB/s of payload. 1,000 messages per second averaging 10 KB equals roughly 10 MB/s. Messages/second cannot substitute for bytes/second.

### 9.3. Alerting and Overload Checks

Alert when:

- Byte throughput approaches quota for a sustained period.
- Queued bytes or queue age grows continuously.
- Rejection rate for oversized messages spikes.
- Token wait time rises and causes request latency to exceed SLA.
- Many streams cancel or error simultaneously due to overload.
- Wire bytes diverge unusually from payload bytes, possibly due to framing, TLS, retransmissions, or compression changes.

In load tests, generate data with varied size distributions. Testing only with uniform small payloads will not expose issues caused by large messages or byte-bounded buffers.

## 10. Common Misconceptions

### "request(10) means send at most 10 KB"

Incorrect. request(10) permits at most 10 items under current demand. Individual item sizes may vary.

### "limitRate(100) limits to 100 messages per second"

Incorrect. limitRate throttles upstream demand batches by item count. It is not a time-based rate limiter.

### "A 100-item buffer uses little memory"

Not necessarily. If each item is large, 100 items can occupy a great many bytes. Bound total bytes and per-item size.

### "TCP already does flow control, so the application needs no byte quota"

TCP manages transport and congestion at the network layer. It knows nothing of per-user, per-tenant, or application cost quotas. A connection can behave cleanly at TCP while still exceeding a tenant's egress budget.

### "Frame length limits are bandwidth limits"

Incorrect. Max frame length bounds individual frame or message size by configuration. A stream can still send many small frames and exceed a bytes-per-second quota.

### "Compression always solves large payloads"

Compression does not guarantee every dataset shrinks. Already-compressed payloads or random data may shrink very little while still paying CPU costs for compression/decompression.

## 11. Design Checklist

Before releasing a high-volume request-stream, verify:

1. Demand is understood and measured in item counts.
2. Request-stream and request-channel grant demand in the right data directions.
3. Each payload or frame has a maximum size limit compatible with the transport.
4. Quota measurement is defined as pre- or post-compression.
5. Byte rate limiters measure the exact byte boundary being protected.
6. Bucket capacity is compatible with max message size and allowed bursts.
7. Queues are bounded by both item count and total bytes.
8. Concurrency of I/O and enrichment steps is bounded.
9. Cancellation stops waiting for tokens and releases upstream resources.
10. Separate metrics exist for items/second, payload bytes/second, and wire bytes/second.
11. Per-stream, per-tenant, and service-wide quotas are coordinated.
12. Tests cover small, large, variable-sized payloads and slow consumers.

## 12. Summary

Reactive Streams and RSocket flow control regulate demand by item count. REQUEST_N requests additional payloads, not a fixed byte allowance. Payload size depends on data, metadata, codec, and actual content; network wire bytes also include framing and transport overhead.

To control bandwidth, measure bytes at the appropriate boundary, cap individual message sizes, and apply a byte rate limiter such as a token bucket. Combining these mechanisms with demand, bounded concurrency, bounded queues, and cancellation allows request-streams to respect client consumption capacity while protecting system bandwidth and memory.
