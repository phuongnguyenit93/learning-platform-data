# Choosing Between One Large Payload and a Stream of Multiple Elements

When transferring a file, image, document, or dataset over RSocket, an application can send the entire content in one payload or split the content into multiple elements of a stream. On the surface, both approaches can produce multiple frames on the network, yet their meaning at the application layer is very different.

RSocket provides **protocol fragmentation** to split a large logical payload into multiple frames when needed. The runtime reassembles the fragments before delivering the complete payload to the application. This allows a payload exceeding the frame limit to traverse the connection, but does not turn it into a stream of small elements for incremental application processing.

Conversely, **application-level chunking** splits data into multiple independent payloads. Each chunk can be processed, acknowledged, stored, or cancelled separately; demand and backpressure throttle how many stream elements are transmitted. Choosing the right approach depends on data size, memory limits, latency, recoverability, and whether the application requires incremental progress.

## 1. Two Ways to Transfer Data

Suppose a client needs to upload a 40 MiB file.

**One large payload:** the client reads the entire file into a byte array, wraps it in one payload, and sends it via request-response. If the payload exceeds the allowed fragment size, the RSocket runtime can split it into multiple frames and reassemble them on the receiving side. The server application receives the logical payload only when reassembly finishes.

**A stream of multiple elements:** the client reads the file in chunks, e.g., 64 KiB each, and emits them sequentially in a request-channel. The server receives and writes each chunk while returning progress or acknowledgments. The client does not need to hold the entire file in heap if both the reader source and pipeline emit on demand.

```mermaid
flowchart TB
    subgraph Large[Option A: one logical payload]
        A1[Read entire file] --> A2[One large payload]
        A2 --> A3[Protocol fragmentation if needed]
        A3 --> A4[Server reassembles fragments]
        A4 --> A5[Handler receives complete payload]
    end
    subgraph Stream[Option B: multiple application payloads]
        B1[Read chunks on demand] --> B2[Chunk 1]
        B1 --> B3[Chunk 2]
        B1 --> B4[Chunk N]
        B2 --> B5[Server writes incrementally]
        B3 --> B5
        B4 --> B5
        B5 --> B6[Complete and verify whole file]
    end
```

Key takeaway: multiple frames in Option A can still be pieces of **one payload**. In Option B, each chunk is a **separate payload** in the stream.

## 2. Protocol Fragmentation Is Not Application Chunking

### 2.1. Protocol Fragmentation

RSocket transmits data using frames. When a logical payload is larger than the configured maximum fragment size, the implementation can split that payload into multiple fragments. The `FOLLOWS` flag indicates that more fragments of the payload follow; the final fragment does not set this flag. The receiver reassembles the parts in the exact order before passing the complete payload to the application layer.

To the application, this remains a single request or a single stream element. The handler does not receive individual fragments for independent processing. For instance, a request-response carrying a 40 MiB payload may be transmitted across many frames, yet the request-handling method still receives one object containing the entire content after reassembly.

Protocol fragmentation is useful when a logical message must stay unified yet does not fit in a single frame. It avoids requiring every payload to fit inside one single frame. However, the receiving side still needs sufficient memory or storage mechanisms to reassemble the payload; fragmentation does not automatically shrink the overall footprint of the message.

Maximum fragment size, frame limits, and inbound payload limits must be configured according to the implementation and transport in use. Do not assume all libraries share the same defaults or that every proxy accepts large frames. If a payload exceeds the limits allowed by the runtime or infrastructure, the request may be rejected or the connection closed.

### 2.2. Application-Level Chunking

Application chunking splits a file into independent payloads. For example, a 40 MiB file is split into 640 chunks of 64 KiB. Each chunk can carry its own `transferId`, sequence number, offset, length, and checksum.

Because each chunk is a separate payload:

- The consumer can write chunks to disk or object storage immediately upon receipt.
- The stream can use demand to bound the number of chunks in flight.
- The application can report progress after each chunk or in batches.
- On error, the application can know which chunks were received and decide to resume from a saved offset.
- The client can cancel the transfer without waiting for the entire file to be reassembled on the server.

In return, the application must manage ordering, duplicates, offsets, checksums, transfer state, timeouts, and cleanup of incomplete data. These are business-layer responsibilities, not automatically provided by RSocket simply because data is split.

## 3. Comparing One Large Payload vs. a Stream of Multiple Elements

| Criterion | One large payload | Stream of multiple small payloads |
|---|---|---|
| Application model | One logical message | Multiple independent elements in a stream |
| Receiving-side processing | Usually requires reassembling and decoding entire payload before processing | Can process and store each element incrementally |
| Memory | May need to hold entire payload at sender, receiver, and codec; fragmentation still requires reassembly | Can hold a bounded number of in-flight chunks and buffers |
| First-element latency | Data available only after complete payload is received/reassembled | Can process the first chunk before the entire file arrives |
| Backpressure | Demand counts logical payloads; a huge payload is still one element | Demand throttles chunk count; chunk size must be bounded separately |
| Protocol overhead | Fewer logical payloads and less repeated chunk metadata | More logical payloads and chunk metadata; frame header count depends on chunk size |
| Progress | Usually only overall status | Can report progress by chunk/offset |
| Retry | Usually resends entire payload or uses a custom mechanism | Can retry chunk/segment if checkpoints and idempotency exist |
| Cancellation | Cancels request/stream; already reassembled data may already occupy memory | Can stop early and release pending chunks/buffers |
| Complexity | Lower if payload size is moderate | Higher due to transfer and integrity management |
| Suitable use cases | Small/medium blobs, snapshots, messages requiring atomic processing | Large files, continuous data, long uploads/downloads, or incremental processing |

There is no single byte threshold applicable to every system. The decision depends on heap limits, concurrent transfer counts, codecs, fragment limits, bandwidth, and how the server processes data.

## 4. How Does Backpressure Differ?

RSocket flow control is based on the number of payloads requested by the consumer, not directly on total byte count. In request-stream or request-channel, `initialRequestN` and `REQUEST_N` throttle the number of logical payloads emitted.

With one large payload fragmented into multiple frames, the application is still sending one logical payload. Demand does not turn individual fragments into separate application elements. Thus, a consumer might request only a single payload, yet that payload can still occupy tens of MiB after reassembly.

With a stream of multiple chunks, each chunk is a payload. If chunks have a fixed maximum size, demand helps approximately bound the amount of in-flight data. For instance, if a consumer allows at most 4 chunks of 64 KiB to be processed concurrently, the chunk data portion corresponds to roughly 256 KiB, excluding codec, queue, network buffer, and object overhead.

Because demand counts elements, you must still cap each chunk's size. If a single chunk could hold 20 MiB, a demand of 4 could allow around 80 MiB of payload data at once. Combine:

- A limit on the number of requested payloads.
- A maximum byte limit per payload/chunk.
- A limit on total in-flight or buffered bytes.
- A limit on concurrent transfers per client/tenant.
- An overflow or rejection policy when quotas are exceeded.

In a request-channel upload, the server is the consumer of client-sent chunks and sends `REQUEST_N` to throttle how many chunks the client may emit. The server is simultaneously the producer of progress messages; the client declares initial demand for the response stream via `initialRequestN` and sends subsequent `REQUEST_N` when it wants more progress updates. The two demand directions are independent. An application chunk may also undergo protocol fragmentation if that chunk itself exceeds the configured fragment size.

### 4.1. Memory Estimation

Let \(P\) be the logical payload size, \(C\) be the maximum chunk size, and \(D\) be the number of concurrently demanded/in-flight chunks.

With one large payload, sender and receiver may need to hold memory proportional to the entire payload:

\[
M_{large} = O(P)
\]

In practice, peak memory can exceed \(P\) due to copies during serialization, reassembly, decoding, and transport buffering.

With chunking and a bounded pipeline, pending chunk data can be estimated as:

\[
M_{chunks} \approx D \times C + M_{processing} + M_{buffers}
\]

For example, with \(D=4\) and \(C=64\text{ KiB}\), pending chunk volume is roughly 256 KiB before overhead. This benefit is only achieved if the file reader source emits on demand and the server writes incrementally; if the client reads the entire file and constructs a `List<Chunk>`, the application still holds nearly all data on the heap.

## 5. When to Choose One Large Payload?

One large payload is suitable when:

- Data size is small or moderate and stays within safe memory limits.
- The server needs the entire content before performing validation or atomic processing.
- The message must be validated and committed as a single unit.
- Incremental progress or offset-based recovery is unnecessary.
- Concurrent request count is low enough for total memory footprint to remain predictable.

For example, a client sends a resized avatar image, a few-hundred-KiB JSON snapshot, or a small document for the server to validate and save in one transaction. If the payload exceeds the fragment size, the runtime can fragment and reassemble it; application code stays simple.

### 5.1. Request-Response Example

```java
public record SingleFilePayload(
    String transferId,
    String fileName,
    byte[] content,
    String sha256
) {}

public record UploadReceipt(
    String transferId,
    String storageKey,
    String status
) {}
```

Server processes the entire payload:

```java
@Controller
class FileController {

    private final FileService fileService;

    FileController(FileService fileService) {
        this.fileService = fileService;
    }

    @MessageMapping("files.upload.single")
    Mono<UploadReceipt> upload(SingleFilePayload payload) {
        return fileService.validateAndStore(payload);
    }
}
```

Client invokes request-response:

```java
Mono<UploadReceipt> receipt = requester
    .route("files.upload.single")
    .data(payload)
    .retrieveMono(UploadReceipt.class);
```

The code assumes the application's codec supports the payload type. If using JSON, `byte[]` may be represented in Base64, inflating data size. For large binaries, consider an appropriate binary codec and measure the post-serialization size, not merely the original file size.

## 6. When to Choose a Stream of Multiple Elements?

A stream of multiple chunks is suitable when:

- The file or dataset is larger than what should be kept in heap at once.
- The server can write, parse, or process elements incrementally.
- Progress reporting, early cancellation, or transfer rate control is needed.
- Resuming/retrying from an acknowledged offset is desired.
- Both source and destination can operate in streaming fashion without materializing the entire content.

Examples include video uploads, backup transfers, large log downloads, database exports, or batched telemetry. For data flowing from server to client, request-stream is usually the natural fit. For uploads where the server returns progress or acknowledgments while the client keeps sending chunks, request-channel accurately models the bidirectional flow.

### 6.1. Designing Chunk Metadata

A chunk should carry enough information for the server to verify and store it at the right position:

| Field | Role |
|---|---|
| `transferId` | Identifies a single upload/download session |
| `sequence` | Chunk sequence number within the transfer |
| `offset` | Starting byte position of the chunk within the file |
| `totalSize` | Expected total size if known |
| `data` | Chunk content |
| `chunkChecksum` | Verifies chunk integrity |
| `last` | Marks the final chunk if the application protocol uses this flag |

The server should check `sequence` and `offset` to detect missing, duplicate, or out-of-order chunks. Do not rely solely on arrival order if data can be retried or resumed after interruption. Per-chunk checksums can detect local corruption, and a whole-file checksum verifies the final result.

### 6.2. Request-Channel Example in Spring Boot

```java
public record FileChunk(
    String transferId,
    long sequence,
    long offset,
    long totalSize,
    byte[] data,
    String chunkChecksum,
    boolean last
) {}

public record FileProgress(
    String transferId,
    long acceptedSequence,
    long receivedBytes,
    String status
) {}
```

Server receives the chunk stream and returns a progress stream:

```java
@Controller
class ChunkUploadController {

    private final ChunkUploadService uploadService;

    ChunkUploadController(ChunkUploadService uploadService) {
        this.uploadService = uploadService;
    }

    @MessageMapping("files.upload.chunks")
    Flux<FileProgress> upload(Flux<FileChunk> chunks) {
        return chunks.concatMap(uploadService::acceptChunk, 1);
    }
}
```

`concatMap(..., 1)` processes sequentially and bounds prefetch to one chunk in the illustrative pipeline. `acceptChunk` must verify the transfer, checksum, sequence, offset, and write permissions; then write the chunk to storage before emitting the corresponding progress. Upon receiving the final chunk, the service verifies total size and whole-file checksum before marking the transfer complete.

Client opens the channel:

```java
// chunkSource reads the file on demand and keeps only a bounded number of chunks in memory.
Flux<FileChunk> chunks = chunkSource.read(path, 64 * 1024);

Flux<FileProgress> progress = requester
    .route("files.upload.chunks")
    .data(chunks)
    .retrieveFlux(FileProgress.class);

progress.subscribe(
    updateProgressBar,
    this::handleUploadError,
    this::handleUploadComplete
);
```

`chunkSource.read` is an application-implemented adapter; the critical contract is that it reads and emits chunks on demand instead of loading the entire file into a collection. In a command-line test runner you can block to wait for completion, but never call `blockLast()` on WebFlux or Netty event-loop threads.

### 6.3. Downloading via Request-Stream

For downloads, the server can return a `Flux<FileChunk>`:

```java
@MessageMapping("files.download.{fileId}")
Flux<FileChunk> download(@DestinationVariable String fileId) {
    return fileService.readChunks(fileId, 64 * 1024);
}
```

The client requests the stream and writes each chunk to the destination. When the client processes slowly, client demand throttles the rate at which the server emits chunks, provided `readChunks` and downstream operators do not buffer all data unboundedly.

## 7. Choosing Chunk Size

Chunks that are too small increase the number of payloads, frame headers, metadata, callbacks, and management overhead. Chunks that are too large increase per-element memory, per-chunk processing time, and the amount of data that must be resent when a chunk fails.

There is no universally optimal size. Benchmark levels such as 16 KiB, 64 KiB, 256 KiB, or 1 MiB against your actual workload, then choose based on latency, throughput, heap, direct memory, and concurrent transfer counts.

| Chunk size | Strengths | Costs to watch |
|---|---|---|
| Small | Low memory per element, frequent progress updates | More frames/payloads, metadata, and callbacks |
| Medium | Balance between element count and memory | Needs measurement against real payloads and concurrency |
| Large | Fewer elements, may improve codec/sequential IO efficiency | Increases in-flight bytes, peak memory, and retry cost |

A good starting rule is to cap total in-flight bytes, then derive how many chunks can be requested concurrently. For example, if the in-flight data budget is 1 MiB and max chunk size is 64 KiB, allow roughly 16 outstanding chunks for that transfer; in practice, subtract headroom for buffers and processing.

## 8. Data Integrity, Ordering, and Retries

When transmitting a large payload, applications typically verify a checksum of the entire payload after receipt. With chunking, there should be two layers of checks:

1. **Chunk checksum:** detects corrupted chunks before writing or upon reading back.
2. **Whole-file checksum:** verifies the entire dataset after assembling by offset.

Each chunk needs a stable `transferId` and `sequence`/`offset`. If a client retries an already-sent chunk, the server must recognize the duplicate and not overwrite at the wrong position. A checkpoint storing transfer ID, committed offsets, and corresponding checksums can be maintained.

Do not treat RSocket stream ordering within a single stream as a business-level recovery mechanism. When a reconnect creates a new session, the application needs to know up to which offset data was saved. RSocket resumption can resume a protocol session if state remains sufficient, but does not replace durable checkpoints when a process or server loses state.

For large data, a safe strategy is:

- Generate a unique transfer ID.
- Write chunks by offset to a temporary file or object multipart storage.
- Acknowledge a chunk only after storage has accepted/durably persisted it as required.
- On reconnect, the client queries the committed offset and resumes from that position.
- Once all data is present, verify total size and whole-file checksum, then atomically publish/rename the resource.
- Clean up temporary files and expired transfers using a bounded job.

## 9. Fragmentation, Frame Limits, and Payload Limits

Three limits must be distinguished:

- **Frame limit:** maximum frame size accepted by the protocol implementation and transport.
- **Fragment size:** fragment size used by the runtime when splitting one logical payload into multiple frames.
- **Application payload limit:** maximum data size a route/business operation permits for processing.

A payload can be fragmented to fit within the frame limit yet still exceed the application payload limit. Conversely, a payload below the application limit may still require fragmentation if the configured fragment size is smaller.

With application chunking, keep each chunk below the inbound payload limit while ensuring metadata plus data still fit within the frame limit after serialization/encoding. Do not measure only `data.length`; codecs can add envelopes, Base64, metadata fields, or headers.

Fragmentation helps transmit a large payload across multiple frames, but should not be used to bypass server safety limits. Set limits on total payload, total transfer bytes, chunk count, transfer duration, and concurrent uploads to prevent memory exhaustion or resource abuse.

## 10. Serialization and Compression

Data size on the wire can differ substantially from object size in Java. JSON can repeat field names, escape characters, and encode `byte[]` as Base64. Protocol Buffers, CBOR, or other binary codecs can reduce overhead, but require schema management and version compatibility.

With one large payload, serialization/deserialization can create large copies on the heap. With chunk streams, each element is smaller, yet adds envelope and metadata overhead. Measure allocation rate and peak memory rather than merely comparing wire bytes.

Compression can reduce transmission size if data compresses well, but consumes CPU and may require large buffers. Already compressed data such as JPEG, MP4, or ZIP usually yields little reduction when compressed further. If compressing per chunk, each chunk can be decompressed and retried independently, though compression efficiency may be lower than compressing the whole file. If compressing the whole file, the receiver may need to wait for all data before decompressing/verifying.

## 11. Cancelling Transfers and Cleaning Up Incomplete Data

A chunk stream lets the client cancel when a user navigates away or no longer wishes to continue. The server must react to cancellation by stopping source reads, closing files/channels, freeing buffers, and marking the transfer incomplete per policy.

Not all storage writes can be rolled back. If some chunks have already been written, the server needs to retain partial state with an expiry or delete temporary files. If the client resumes later, the service must verify the transfer ID, access permissions, and checkpoint before accepting the next chunk.

With one large payload, client cancellation mid-transfer can prevent the entire payload from being delivered to the handler. With a chunk stream, the server may already have saved part of the data; therefore, a clear policy for partial uploads, timeouts, and cleanup is required.

## 12. Security and Resource Limits

Large payloads and long-lived streams can be abused to consume memory, bandwidth, or storage. Each route should enforce:

- Maximum payload/chunk size after decoding.
- Maximum total bytes for a transfer.
- Maximum chunk count and concurrent transfers per user/tenant.
- Inactivity timeout and maximum transfer duration.
- Access permissions on transfer ID and storage destination.
- File names, paths, content types, and actual content; never trust client-declared metadata.
- Checksums, sequences, offsets, and duplicates.
- Buffer limits and overload policies.

For a single large payload, never allocate a byte array based on a client-sent `totalSize` before checking quotas. For chunk streams, never create an unbounded buffer holding every chunk until the final chunk arrives. Authentication and authorization must apply across transfer creation, chunk submission, progress queries, and transfer completion.

## 13. Measuring and Comparing the Two Approaches

A fair benchmark should use the same file, codec, transport, client count, and infrastructure. Measure at least:

| Metric | What to observe |
|---|---|
| Time to first byte/chunk | How quickly client/server can begin processing data |
| Total completion time | Time to transmit and process the entire content |
| Throughput | Actual bytes/second after serialization and on the wire |
| Peak heap/live set | Java memory retained during the transfer |
| Direct memory/RSS | Netty buffers and total process memory |
| Allocation rate/GC | Object creation, copies, and garbage collection cost |
| In-flight bytes | Total bytes currently requested, transmitted, or processed |
| Retry/replay cost | Amount of data that must be retransmitted upon interruption |
| CPU/codec time | Serialization, deserialization, checksum, and compression cost |

Results typically follow these patterns:

- One large payload can have lower application overhead and simpler code, but higher peak memory and longer wait time until the full payload arrives.
- A chunk stream can begin processing early, bound memory to outstanding chunks, and support progress; in return, payload counts, metadata, and validation logic increase.
- If the chunk source materializes the entire file or the server collects all chunks into a single array before processing, the memory benefit of streaming disappears.
- If payloads are small and transfers infrequent, the complexity of chunking may yield no meaningful benefit.

## 14. Selection Workflow

Answer the following questions before choosing a transfer approach:

1. What is the largest payload after serialization, and does it fit inside the memory budget when multiple clients are active concurrently?
2. Does the server need the entire content before processing, or can it process incrementally?
3. Are time-to-first-chunk, progress, cancellation, or offset-based resumption needed?
4. Can the consumer throttle the source via demand, or must the source buffer?
5. What are the frame, fragment, and application payload limits of the client, server, and proxies?
6. Can chunk size and total in-flight bytes be bounded?
7. What level of checksums, sequences, idempotency, and checkpoints is required?
8. When a client disconnects, should partial data be kept, deleted, or allowed to resume?
9. What are the concurrent transfer limits and per-tenant quotas?
10. Which approach does benchmarking show meets latency, throughput, and memory budgets better?

## 15. Conclusion

One large payload fits when data has a manageable size, must be processed as a single unit, and the application does not require incremental progress. RSocket can fragment the payload into multiple frames to satisfy frame limits, yet the receiver still reassembles it into one logical payload; the application usually still requires memory proportional to payload size.

A stream of multiple elements fits large files or data that can be processed incrementally. Because each chunk is an independent payload, demand/backpressure can bound the number of in-flight elements, helping control memory and supporting progress, cancellation, and checkpoints. In exchange, the application must manage transfer IDs, ordering, offsets, checksums, duplicates, and cleanup.

Distinguish protocol fragmentation from application-level chunking. Choose the transfer pattern based on memory budgets, incremental processing needs, frame/payload limits, and realistic benchmarks. If choosing streaming, ensure both the reader source and writer destination operate on demand and all buffers are bounded; if choosing one large payload, enforce size limits and concurrent request limits to protect resources.
