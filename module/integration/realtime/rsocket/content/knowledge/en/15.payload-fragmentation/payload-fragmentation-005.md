# Memory Cost, Latency, and Protection Against Oversized Payloads

RSocket allows a payload to be split into smaller frames for transmission over a transport. Fragmentation helps a large message fit within the connection's frame limits, but it does not automatically turn that message into a stream of small items and does not guarantee the application can consume individual pieces as they arrive. In many implementations, the receiver must collect and reassemble the fragments before delivering the complete payload to the application layer.

Therefore, fragmentation solves the wire-level frame size problem; it does not replace payload size limits, backpressure, memory controls, or business-layer streaming design. If an application sends a large file as a single payload, the receiver may still require memory for the entire payload after reassembly. To protect real-time services, you must account for byte counts, fragment counts, concurrently processed messages, decoding costs, and consumer speed.

## 1. Frame, Payload, and Fragmentation

RSocket exchanges frames over a transport such as TCP or WebSocket. A frame has a header containing information such as stream ID, frame type, and flags. A payload is the application content carried in interaction frames; it can consist of data and metadata.

When a payload exceeds the frame size permitted by the transport or configuration, RSocket can split the payload into multiple fragments. Fragments belong to the same stream and are marked so the receiver knows whether more fragments follow or the final piece has arrived. Once all fragments are present, the receiver reassembles them into a payload to pass to the processing layer.

```mermaid
flowchart LR
    A[Large application payload] --> B[Fragmentation]
    B --> C[Frame 1: fragment]
    B --> D[Frame 2: fragment]
    B --> E[Frame N: final fragment]
    C --> F[Transport]
    D --> F
    E --> F
    F --> G[Receiver collects fragments]
    G --> H[Reassembly]
    H --> I[Complete payload]
    I --> J[Application handler]
```

At a conceptual level:

- **Payload:** the logical message sent or received by the application.
- **Frame:** the protocol unit packaged for transmission over the connection.
- **Fragment:** a portion of a payload carried inside a frame.
- **Reassembly:** the process of combining parts back into the original logical payload.
- **Maximum frame size / fragment size:** the limit on frame or fragment size enforced by the transport/library/configuration.

A single logical payload may require multiple frames. Conversely, the fact that a payload fits in a frame does not mean it is safe for the application's memory or decoder.

## 2. Fragmentation Differs from TCP Segmentation and WebSocket Fragmentation

All three mechanisms can occur together, yet they operate at different layers:

| Mechanism | Layer | Purpose | What does the application typically see? |
|---|---|---|---|
| RSocket payload fragmentation | RSocket protocol | Split one payload into multiple RSocket frames per fragment limit | The library usually reassembles before delivering payload to handler |
| TCP segmentation | TCP/IP transport | Split byte stream into TCP segments matching MTU, congestion, and receive window | TCP reassembles byte stream; application does not see segment boundaries |
| WebSocket fragmentation | WebSocket protocol | Split one WebSocket message into multiple WebSocket frames | WebSocket stack reassembles message per WebSocket rules |

TCP segmentation does not replace RSocket fragmentation. TCP can split an RSocket frame into multiple segments, yet the RSocket frame can still exceed the frame limit accepted by a peer or implementation. Similarly, WebSocket fragmentation is a WebSocket mechanism; it does not mean an RSocket payload was split into multiple RSocket frames.

When analyzing packet captures, identify which layer you are observing. Small TCP segments do not prove an RSocket payload was fragmented. A WebSocket message spanning multiple frames likewise does not indicate how many RSocket payload fragments were created.

## 3. Protocol-Level Mechanics of Fragmentation

RSocket uses the `F` (Follows) flag to indicate more fragments follow in a fragment sequence. Frames carrying fragments belong to the same stream; the receiver tracks reassembly state to know when a payload is complete. The final fragment does not signal that more parts follow.

Depending on the interaction type and the payload's position in the stream, the first fragment is attached to the interaction-opening frame or the corresponding payload frame; subsequent parts continue carrying the remainder. Applications should let the RSocket implementation handle fragment formatting rather than manually building or reassembling RSocket frames at the handler layer.

Key points to remember:

- Fragmentation does not create multiple independent business requests. The pieces still belong to one logical payload.
- A fragment is not an API chunk that a handler can process independently.
- The receiver needs all fragments to complete reassembly before processing the payload under normal contracts.
- Losing the connection mid-fragment sequence can leave an incomplete payload; recovery depends on transport, session, and configured resumption capabilities.
- Limiting fragment size does not imply a limit on total payload size after reassembly.

Do not rely on the receiver detecting every oversized payload before allocating memory. An implementation may need to hold fragments or a reassembly buffer while waiting for the remaining parts. Limits must be configured at the transport/protocol layer and additionally validated at the application layer.

## 4. Memory Cost of a Large Payload

A large payload can consume more memory than its raw byte size. Depending on the implementation and pipeline, the system may simultaneously retain:

- Buffers holding newly received fragments.
- The reassembly buffer for the complete payload.
- `ByteBuf` or `DataBuffer` instances held by the handler.
- Java objects created after deserialization, which can be much larger than the encoded bytes.
- Data copies created during charset conversion, decompression, DTO mapping, or logging.
- Downstream buffers waiting to be processed if the producer is faster than the consumer.

Therefore, do not estimate heap usage solely from bytes on the network. A 2 MB JSON payload can allocate many Java objects and strings; a 2 MB compressed payload can decompress into hundreds of MB. When many such requests run concurrently, memory pressure rises rapidly.

A simple estimation model can be used:

\[
M_{peak} \approx C \times (M_{fragments} + M_{reassembled} + M_{decoded} + M_{queued}) + M_{shared}
\]

Where:

- `C` is the number of large payloads being processed concurrently.
- `M_fragments` is memory holding fragments.
- `M_reassembled` is memory for the reassembled payload.
- `M_decoded` is memory for objects after decoding.
- `M_queued` is data waiting for downstream processing.
- `M_shared` is shared memory such as pools, caches, and connection-management structures.

This is a planning model, not an exact measurement formula for every implementation. Zero-copy, pooled buffers, or streaming decoders can eliminate some copies; however, do not assume those optimizations completely eliminate reassembly and object allocation costs.

For example, with 40 concurrent requests each carrying an 8 MB payload, the reassembled data alone can require around 320 MB. If each request also retains fragment buffers, deserialized objects, and downstream queues, actual heap usage can be considerably higher.

## 5. Latency and Throughput Cost

Fragmentation turns one logical payload into multiple frames. Each frame carries its own header and processing overhead. Given a payload of size `P` and average usable fragment capacity `F`, the approximate number of fragments is:

\[
N = \left\lceil \frac{P}{F} \right\rceil
\]

Usable capacity `F` is smaller than the total frame limit because a frame also holds headers, metadata, and protocol fields. Actual values depend on configuration and implementation.

Impacts may include:

- More headers and frame processing passes.
- More transport writes/reads or callbacks.
- Reassembly must wait for all pieces before the handler receives the complete payload.
- Memory is held longer if fragments arrive slowly or the connection experiences jitter.
- A stream with large payloads can contend for resources with other streams on the same connection.

Fragmentation does not necessarily increase total payload bytes by much, but frame overhead scales with fragment count. If fragments are too small, overhead and processing iterations increase. If fragments are too large, transport limits may be exceeded or large buffers created. Choose sizes based on benchmarks, network characteristics, and implementation limits.

Latency of large payloads also depends on bandwidth, round-trip time, congestion, consumer speed, and reassembly time. Even when fragments are transmitted continuously, the application may receive the payload only after the final fragment arrives. If parts need to be processed immediately upon receipt, design a stream of multiple small messages at the application layer.

## 6. Fragmentation Is Not Application-Level Streaming

This is the most important distinction when sending files, video, large images, or binary data.

| Criterion | RSocket fragmentation | Application chunking / streaming |
|---|---|---|
| Unit | One payload split into frames | Multiple independent business payloads |
| Handler | Usually receives payload after reassembly | Can process each chunk upon arrival |
| Memory | May need to buffer entire payload | Can bound memory per chunk/window |
| Backpressure | Applied per interaction and protocol-level demand | Can regulate each message/chunk via Reactive Streams demand |
| Recovery | Frame/session recovery if resumption supports it | Can resume by application-managed transfer ID, sequence, or offset |
| Integrity checks | Per logical payload or transport | Can verify per-chunk checksum and whole-file checksum |

If a 200 MB file is sent as a single payload, fragmentation only splits the payload into multiple frames for transmission. The receiver may still have to reassemble 200 MB before the handler runs. If the application splits the file into 256 KB chunks and sends them as a stream, the server can write each chunk to storage, acknowledge progress, and bound the number of pending chunks.

For large data, prefer application-level streaming when:

- The payload may exceed the memory budget of a single request.
- Progress display or per-part acknowledgment is desired.
- Resuming upload/download from a saved offset is needed.
- Concurrency and buffers should be bounded by chunk count.
- Checksums, sequences, or permissions must be verified per part.

## 7. Designing an Application-Layer Chunk Protocol

A chunk should carry enough information for the server to identify which transfer it belongs to, its position, and whether it is the last chunk. Example:

```java
public record UploadChunk(
    UUID transferId,
    long sequence,
    long offset,
    boolean last,
    byte[] content,
    String checksum
) {}
```

An upload protocol should define:

- **Transfer ID:** unique identifier of the business upload session.
- **Sequence/offset:** detects duplicate, missing, or out-of-order chunks.
- **Chunk size limit:** maximum bytes allowed per chunk.
- **Total size:** expected total size, if known in advance.
- **Checksum:** verifies each chunk and/or the entire content.
- **Completion:** completion marker and conditions to publish the finished file.
- **Resume:** how the client resumes from the offset already acknowledged by the server.
- **Expiry/cleanup:** cleaning up temporary data when a client abandons or a transfer expires.

Example of request-channel in Spring RSocket for an upload with progress feedback:

```java
@Controller
public class UploadController {
    private final UploadService uploadService;

    public UploadController(UploadService uploadService) {
        this.uploadService = uploadService;
    }

    @MessageMapping("files.upload")
    public Flux<UploadAck> upload(@Payload Flux<UploadChunk> chunks) {
        return chunks.concatMap(uploadService::acceptChunk);
    }
}
```

The client sends chunks and receives acknowledgments:

```java
Flux<UploadAck> acknowledgements = requester
    .route("files.upload")
    .data(uploadChunks)
    .retrieveFlux(UploadAck.class);
```

The example uses `concatMap` for sequential processing and preserving chunk order. If parallel writes are needed, bound concurrency and design storage to handle offsets/out-of-order writes safely. Never use unbounded `flatMap` for thousands of pending chunks.

For downloads, the client can send a request describing the file and receive a `Flux<DownloadChunk>` via request-stream. This way, the server emits individual chunks and the client writes incrementally to a file rather than waiting for a single massive payload to complete.

## 8. Backpressure Does Not Replace Byte Limits

RSocket `REQUEST_N` throttles the number of payloads permitted to be emitted on a stream. It does not limit the byte count of each payload. A demand of 10 can allow receiving 10 tiny payloads or 10 enormous payloads.

Combine multiple layers of protection:

| Layer | Limits to have | Example |
|---|---|---|
| Frame/transport | Maximum frame size | Max frame/fragment size of transport and RSocket implementation |
| Logical payload | Total bytes of one message after reassembly | Max inbound payload bytes |
| Metadata | Total bytes and entry count | Max metadata bytes, max entry count |
| Application chunk | Size per chunk and total transfer | 256 KB per chunk, 200 MB per transfer (illustrative values) |
| Reactive pipeline | Demand, prefetch, and concurrency | `limitRate`, bounded `flatMap` |
| Connection/user | Streams, requests, and bytes over time | Quotas per principal or tenant |
| Process | Total memory and active tasks | Bounded queues, admission control |

Do not rely solely on `REQUEST_N` to protect the heap. Also do not cap only frame size while leaving aggregate payload size unbounded: an attacker can send many fragments to force the receiver to hold large buffers.

## 9. Protection Against Oversized Payloads and Malicious Data

Large payloads can come from legitimate clients sending big files, misconfigured clients, or malicious behavior. The server must check both size and decoding cost.

### Limit Before Deserializing

Set a max frame size at the transport/protocol layer to reject oversized frames early. Set a max reassembled payload size if supported by the implementation. Once a payload reaches the application layer, check data and metadata sizes separately before converting into business structures or persisting.

Checking after deserialization may be too late to stop the decoder from allocating memory. For JSON, CBOR, or other serializers, bound input size, nesting depth, collection element counts, and string lengths right in the decoder if supported by the library.

### Limit Metadata

Metadata is typically small, but can be abused to send numerous entries, long routes, large tokens, or deeply nested structures. Enforce byte limits, entry limits, and per-field length limits. Only decode supported MIME types; reject malformed data.

### Be Careful with Compression

Compression reduces wire bytes, but decompressed data can be vastly larger. This is the decompression bomb risk. Limit decompressed size, compression ratio, CPU time, and concurrent decompression tasks. Never trust client-declared sizes; measure actual bytes while decompressing.

### Admission Control and Quotas

Limit the number of large payloads concurrently reassembling, total buffer bytes per connection/principal, and active transfers. When quotas are exceeded, reject early or apply bounded backpressure. Do not queue unbounded requests waiting for memory.

### Authentication and Authorization

Authenticate peers before allowing uploads or expensive processing. Check permissions on target routes and resources. A client-sent tenant ID or transfer ID does not by itself prove the client is authorized to write to that resource.

## 10. Application-Layer Size Validation

The example below illustrates size checks on a decoded DTO. It is an additional validation layer; frame limits and decoder limits still need to be configured at lower layers to prevent oversized allocations before the handler runs.

```java
public final class PayloadLimits {
    public static final int MAX_COMMAND_BYTES = 256 * 1024;
    public static final int MAX_METADATA_BYTES = 16 * 1024;

    private PayloadLimits() {}

    public static void validate(byte[] data, byte[] metadata) {
        if (data != null && data.length > MAX_COMMAND_BYTES) {
            throw new PayloadTooLargeException("Command payload is too large");
        }

        if (metadata != null && metadata.length > MAX_METADATA_BYTES) {
            throw new PayloadTooLargeException("Metadata is too large");
        }
    }
}
```

The 256 KB and 16 KB limits are illustrative values only. Choose thresholds tailored to each route and data type. A device status lookup route might only need a few KB; a chunk upload route might allow a few hundred KB; a large transfer must be split into multiple chunks rather than raising single-payload limits to hundreds of MB.

When rejecting an oversized payload, return an error with a clear code per contract, such as `PAYLOAD_TOO_LARGE`. Do not expose stack traces or internal details to the client. Record metrics on route, authenticated principal, actual size, and rejection reason; avoid logging sensitive payload contents.

## 11. Keeping Memory Bounded in Pipelines

Even when individual payloads are bounded, many concurrent requests can still exhaust memory. Concurrency and queues must be managed across layers:

- Limit active uploads per user/tenant and across the entire process.
- Limit the number of chunks being processed concurrently.
- Use `concatMap` when sequential execution is needed; use `flatMap(mapper, concurrency)` with an explicit bound when parallel execution is safe.
- Avoid `collectList()` or joining all chunks into one large `byte[]` if the goal is streaming.
- Write chunks to file/object storage early, release buffers after processing, and retain only necessary progress metadata.
- Set timeouts waiting for the next chunk and expiry for abandoned transfers.
- When a client cancels or the connection drops, stop the subscription and clean up temporary resources per policy.

Example of limiting concurrency when processing chunks:

```java
Flux<UploadAck> acknowledgements = chunks
    .flatMap(uploadService::acceptChunk, 4);
```

Here at most four `acceptChunk` calls run concurrently. Only use parallel processing if the service guarantees accurate offset writes, handles duplicate chunks, and preserves integrity. If strict ordering is required, use `concatMap` or a sequence-based ordering/commit mechanism.

Do not rely on Netty's pooled `ByteBuf` to justify holding buffers arbitrarily. Buffer pools reduce allocation cost, but do not make memory infinite; holding references too long still starves the pool and pressures the process.

## 12. Handling Errors, Cancellation, and Incomplete Data

An incomplete fragment sequence is not a valid business payload. If the transport drops mid-way, the RSocket implementation may signal a stream/connection error or handle it via resumption if the session is recoverable. The application should never treat partially received bytes as a complete payload.

With application-level chunking, the server must manage transfer state:

- Chunk with invalid checksum: reject chunk and allow retransmission per rules.
- Chunk with duplicate sequence: return an idempotent acknowledgment if content matches; reject if content differs.
- Missing sequence or offset: request retransmission or write to a bounded staging area.
- Expired transfer: clean up temporary files and metadata.
- Client cancellation: stop accepting chunks, mark transfer paused or cancelled per contract.
- Final chunk: publish the finished file only after verifying total size and full checksum.

Cancellation does not automatically undo already-committed side effects. If the server has already written part of the data to storage, it must know what has been acknowledged and which offset can be resumed from. Use transfer ID together with sequence/offset to prevent duplicate writes or data gaps when resuming at the application layer.

## 13. Observability and Load Testing

Monitor both protocol and application streaming:

- Payload size before/after decompression and metadata size.
- Number of fragments per payload, if the implementation exposes metrics.
- Time from first fragment to final fragment and reassembly time.
- Number of active large payloads, total buffer bytes, and rejections due to limit violations.
- Heap usage, direct memory, pooled buffer usage, and allocation rate.
- Number of active uploads/downloads, outstanding chunks, and queue depth.
- Rates of timeouts, cancellations, checksum failures, retries, and expired transfers.
- p50/p95/p99 latency and throughput by route, payload type, and size.

Test suites should cover:

1. Small payload fitting inside a single frame.
2. Large payload forcing fragmentation and reassembling accurately.
3. Payloads exceeding max frame or max reassembled payload are rejected.
4. Multiple concurrent large payloads to measure peak heap/direct memory.
5. Slow consumer to verify demand and that buffers do not grow unbounded.
6. Oversized metadata or metadata with too many entries.
7. Compressed payload with an abnormal decompression ratio.
8. Disconnecting mid-fragment sequence and verifying error/resumption behavior.
9. Out-of-order upload chunks, duplicate sequences, bad checksums, and missing final chunk.
10. Client cancels transfer and server cleans up resources on time.

Measure both warm-up and sustained load. A test that sends one large payload and exits will not expose memory leaks from unreleased buffers or uncleaned temporary transfers. With Netty, observe both heap and direct memory because `ByteBuf` can use off-heap memory.

## 14. Design Rules

1. Use RSocket fragmentation to fit frame limits; do not treat it as application-level streaming.
2. Set separate limits for frames, post-reassembly payloads, and metadata.
3. Estimate peak memory based on concurrent requests, fragments, reassembled payloads, decoded objects, and downstream queues.
4. Use request-stream/request-channel with business chunks for files or large data needing incremental processing.
5. Design transfer IDs, sequence/offset, checksums, acknowledgments, and expiry for chunk protocols.
6. Use `REQUEST_N` to throttle payload counts while separately bounding bytes, concurrency, and buffers.
7. Bound decompressed data and decoder complexity.
8. Release buffers, handle cancellation, and clean up incomplete transfers.
9. Measure heap, direct memory, reassembly latency, and fragment counts under realistic load.
10. Reject oversized payloads early with stable error codes and safe logs.

Fragmentation helps RSocket transmit a large payload across appropriately sized frames, yet the receiver may still have to retain and reassemble the entire payload before application processing. To control memory and latency, limit logical payloads, concurrent requests, metadata, decoders, and buffers. For very large data, application-level chunking combined with request-stream or request-channel, backpressure, and integrity checks is the more suitable choice.
