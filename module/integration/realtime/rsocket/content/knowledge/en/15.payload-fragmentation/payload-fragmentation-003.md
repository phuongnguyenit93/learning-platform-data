# Reassembling Data, Metadata, and Message Boundaries

RSocket transmits payloads inside frames of bounded size. When a payload is larger than the frame threshold permitted by the connection, the sender can split it into multiple fragments for transmission over TCP or WebSocket. At the receiving end, fragments must be reassembled in the correct order into one logical payload before the application decodes or processes it.

Reassembly must keep the `metadata` and `data` regions separate, accurately recognize each payload's boundary, and bound the memory allocated for payloads currently being reassembled. If a fragment is mistaken for an independent message, the application can decode incomplete data, process duplicates, or corrupt boundaries between messages in a stream.

## 1. Why Does RSocket Need Fragmentation?

Every RSocket frame has a header and a content body. Frames have a protocol-defined size limit and may also be subject to lower limits imposed by the transport or implementation configuration. A payload containing a file, image, large metadata, or a serialized object can exceed that threshold.

Fragmentation splits a logical payload into smaller frames. The receiver receives the frames in order, reassembles them, and only then delivers the complete payload to the application layer.

```text
Sending application
       |
       v
  Logical payload
  +-----------+----------------------+
  | metadata  |         data         |
  +-----------+----------------------+
       |
       v
  Split into fragments
       |
       +---- Frame 1 (F=1) ---------->
       +---- Frame 2 (F=1) ---------->
       +---- Frame 3 (F=0) ---------->
                                      |
                                      v
                              Reassembly buffer
                                      |
                                      v
                              Complete payload
                                      |
                                      v
                              Decoder / Handler
```

Fragmentation is a protocol-layer mechanism. It does not alter business content, does not automatically compress data, and does not turn a large payload into multiple application messages.

## 2. A Payload Has Two Independent Regions: Metadata and Data

An RSocket `Payload` has two byte regions:

- **Metadata** describes or controls how the payload is handled, such as route, authentication metadata, tracing, or routing information.
- **Data** contains business content, such as JSON, CBOR, Protobuf, images, or binary data.

The two regions are decoded according to the MIME types negotiated when establishing the connection. Metadata and data are not a single unified byte sequence. During reassembly, the receiver must preserve their exact boundary so the decoder does not misread metadata bytes as data or vice versa.

In a frame, the `M` flag indicates whether the current fragment contains metadata. If `M` is set, the frame includes the metadata length field and that fragment's metadata portion. If `M` is not set, the current fragment carries no metadata.

Example of a payload with routing metadata and JSON data:

```text
Logical Payload
  metadata = route: devices.upload
  data     = {"fileId":"f-100","part":1,"content":"..."}
```

When the payload is split, the receiver must still reconstruct the exact route metadata and the complete JSON data just like the original payload.

## 3. The F Flag: Identifying Continuing Fragments

In request and `PAYLOAD` frames, the `F` (*Follows*) flag indicates whether another fragment belonging to the same logical payload follows:

- `F = 1`: more fragments of the current payload follow.
- `F = 0`: the current fragment is the final fragment of the payload being reassembled.

Example of a data-only payload split into three fragments:

```text
PAYLOAD frame 1: F=1, data = bytes[0..999]
PAYLOAD frame 2: F=1, data = bytes[1000..1999]
PAYLOAD frame 3: F=0, data = bytes[2000..2499]

After frame 3:
reassembled data = bytes[0..2499]
```

`F = 0` only terminates the fragment sequence of the current payload. It does not by itself mean the stream has completed. A stream can continue sending the next logical payload on the same stream ID.

For `PAYLOAD` frames, also distinguish:

- `N` (*Next*) indicates a payload is emitted to the subscriber.
- `C` (*Complete*) indicates the stream has completed.
- `F` indicates whether fragments of the current payload continue.

These flags serve different purposes. Do not use `F` to infer `onComplete`, and do not use `N` to infer a payload is fully reassembled while `F` is still set.

## 4. Metadata Must Be Fully Transmitted Before Data

An important rule of RSocket fragmentation is that metadata must be completely transmitted before data. Metadata itself can be larger than a single frame and be split across multiple fragments. The sender continues sending metadata parts until metadata is complete; only then does it begin sending the data portion.

Example of a payload with 20 MB of metadata and 25 MB of data, split into three illustrative frames:

```text
Frame 1
  M = 1, F = 1
  16 MB metadata
  0 MB data

Frame 2
  M = 1, F = 1
  4 MB remaining metadata
  12 MB first data

Frame 3
  M = 0, F = 0
  13 MB remaining data
```

After receiving frame 1, the receiver does not yet have complete metadata and cannot decode metadata. After frame 2, all 20 MB of metadata is complete; data has started and can be appended starting from this frame. After frame 3, the receiver has all data and metadata to construct the logical payload.

Do not assume metadata only appears in the first frame. If metadata is large, it can span subsequent fragments; the `M` flag indicates the current fragment carries metadata. Once all metadata has been transmitted, subsequent fragments carry only data and `M = 0`.

## 5. Reassembling PAYLOAD Frames

When a large `PAYLOAD` requires fragmentation, the sender transmits a sequence of `PAYLOAD` frames on the same stream ID. The receiver uses the `F` flag to know whether the fragment sequence has ended.

General procedure:

1. Receive the first fragment and identify the stream ID.
2. If `M = 1`, read the metadata length and append the fragment's metadata portion to the metadata buffer being reassembled.
3. Only after metadata is complete, append data bytes in order.
4. If `F = 1`, continue waiting for the next fragment of the same payload.
5. When the final fragment arrives with `F = 0`, finalize the payload and deliver exactly one logical payload to the application layer.
6. Release buffers and reassembly state after the payload has been handed off or cancelled.

Example diagram:

```mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    participant A as Application
    S->>R: PAYLOAD (M=1, F=1, metadata part 1)
    Note over R: Store metadata, do not emit payload yet
    S->>R: PAYLOAD (M=1, F=1, metadata rest + data part 1)
    Note over R: Metadata complete, continue appending data
    S->>R: PAYLOAD (M=0, F=0, data part 2)
    R->>A: One reassembled Payload
```

The receiver must not invoke JSON/CBOR/Protobuf decoders after each fragment as though each fragment were an independent object. The decoder only receives the complete data region after the fragment sequence ends. Similarly, composite metadata is only parsed after all metadata bytes have been reassembled.

## 6. Reassembling REQUEST Frames

Not only `PAYLOAD` frames are fragmented. Request-initiating frames can also exceed the frame threshold, including:

- `REQUEST_RESPONSE`
- `REQUEST_FNF`
- `REQUEST_STREAM`
- `REQUEST_CHANNEL`

When a request frame requires fragmentation, the first frame retains its corresponding `REQUEST_*` type with `F = 1` set. Subsequent fragments are sent as `PAYLOAD` frames on the same stream ID. The receiver must reassemble them into the original request's payload before dispatching the request to the handler.

Example of a request-response with large metadata and data:

```text
REQUEST_RESPONSE (M=1, F=1)
    metadata part 1

PAYLOAD (M=1, F=1)
    metadata part 2 + data part 1

PAYLOAD (M=0, F=0)
    data part 2

After reassembly:
    invoke request-response handler exactly once
```

With request-channel, the channel-opening payload must be distinguished from subsequent channel messages. If the initial `REQUEST_CHANNEL` frame has `F = 1`, subsequent `PAYLOAD` frames may be continuation fragments of the channel-opening payload itself. Only after the channel-opening payload has finished reassembly are following payloads interpreted as subsequent elements of the channel input stream. Each subsequent channel element may also require separate fragmentation.

This preserves message boundaries: a fragment sequence completing the initial request must not be emitted as multiple separate commands, and later channel messages must not be mistakenly concatenated onto the first request's data.

## 7. Payload Boundaries Differ from Stream Boundaries

A stream can contain multiple logical payloads. Each logical payload can be transmitted in one frame or multiple fragments. Thus there are three concepts to distinguish:

| Concept | Meaning |
| --- | --- |
| Frame | Transmission unit on the transport, bounded in size |
| Fragment sequence | One or more frames that together form one logical payload |
| Stream | Sequence of an interaction carrying one or more logical payloads per the interaction model |

Example of a request-stream sending three results, where the second result is large and split into three fragments:

```text
Stream ID = 7

PAYLOAD A (F=0)                 -> Message A
PAYLOAD B fragment 1 (F=1)     ->
PAYLOAD B fragment 2 (F=1)     -> Message B after reassembly
PAYLOAD B fragment 3 (F=0)     ->
PAYLOAD C (F=0)                 -> Message C
COMPLETE                       -> Stream ends
```

The application receives three logical payloads, not five payloads. The final fragment of Message B only ends the reassembly of Message B; the stream continues with Message C. `COMPLETE` or the corresponding completion signal indicates the end of the stream.

Especially for request-channel or long payload streams, the receiver must process each logical payload independently. The specification requires reassembly to account for potentially infinite streams. You must not wait for the entire channel to complete and accumulate all messages in an in-memory list.

## 8. Fragmentation Does Not Alter Backpressure or LEASE Quotas

Splitting a payload into multiple fragments does not increase request permissions or demand credits:

- A logical payload split into multiple `PAYLOAD` frames still consumes one `request(n)` credit when requested by the subscriber.
- A request frame split into multiple fragments still consumes a single LEASE request count.
- Continuation fragments are not new requests.

Example:

```text
LEASE request count = 2

Large REQUEST_RESPONSE
  REQUEST_RESPONSE (F=1)
  PAYLOAD (F=1)
  PAYLOAD (F=0)
  -> consumes 1 lease request

Large PAYLOAD in a stream
  PAYLOAD (F=1)
  PAYLOAD (F=0)
  -> consumes 1 payload demand, not 2
```

Backpressure throttles the number of logical payloads a subscriber wants to receive. Fragmentation only splits how a single logical payload is transmitted across smaller frames. LEASE limits the number of new interactions opened; request fragmentation does not consume additional quota.

## 9. Configuring Fragmentation and Reassembly Limits in RSocket Java

In RSocket Java, `RSocketConnector.fragment(mtu)` configures the frame-splitting threshold on the client side. `RSocketServer.fragment(mtu)` configures the frame-splitting threshold on the server side. Each side must configure its sender to emit frames compatible with the transport and the peer's receiver configuration.

Client configuration example:

```java
int fragmentSize = 16 * 1024;
int maxInboundPayload = 32 * 1024 * 1024;

RSocketConnector connector = RSocketConnector.create()
        .fragment(fragmentSize)
        .maxInboundPayloadSize(maxInboundPayload);

Mono<RSocket> connection = connector.connect(transport);
```

When using Spring `RSocketRequester`, you can configure the underlying connector through the builder:

```java
RSocketRequester requester = RSocketRequester.builder()
        .rsocketConnector(connector -> connector
                .fragment(16 * 1024)
                .maxInboundPayloadSize(32 * 1024 * 1024))
        .tcp("localhost", 7000);
```

The builder still manages codecs and connections per Spring configuration; the `rsocketConnector` callback is used to customize protocol options such as fragmentation. If using WebSocket, replace `.tcp(...)` with `.websocket(uri)` according to your Spring version's API.

Server configuration example:

```java
int fragmentSize = 16 * 1024;
int maxInboundPayload = 32 * 1024 * 1024;

Mono<CloseableChannel> server = RSocketServer.create(acceptor)
        .fragment(fragmentSize)
        .maxInboundPayloadSize(maxInboundPayload)
        .bind(transport);
```

The API names in these examples are based on RSocket Java 1.1.x; transport types and bind return types depend on the module in use. When integrating with Spring Boot, configure `RSocketConnector` or `RSocketServer` via the customizer/connector mechanism supported by your Spring version.

The two settings have different meanings:

- `fragment(mtu)` limits the size of outgoing frames before splitting is needed. The MTU must be large enough to hold headers and required data; RSocket Java requires a minimum value of 64 bytes.
- `maxInboundPayloadSize(size)` limits the logical payload size after reassembly. This value must be at least equal to the transport's `Transport.maxFrameLength()` so that a single valid frame does not exceed the configured payload limit.

If `fragment(mtu)` is not configured, RSocket Java by default does not proactively fragment payloads by MTU; payloads are sent whole within the maximum frame limit. Therefore, if the application needs to transmit payloads larger than a desired MTU, configure fragmentation on the corresponding senders.

The RSocket protocol caps maximum frame size at 16,777,215 bytes. Transports or implementations may impose lower limits. Hence, choose an MTU smaller than the actual frame limit, and set `maxInboundPayloadSize` according to the largest business payload the system genuinely accepts.

If fragmentation is only configured on the sender while the receiver has an inbound limit that is too low, payloads can still be rejected during reassembly. Verify both directions: client sending payloads to server and server sending payloads to client.

## 10. Memory Limits and Resource Protection

Fragmentation reduces the size of individual frames on the wire, but the receiver still needs enough data to reconstruct the logical payload. Thus, a large payload can still occupy significant memory during reassembly.

Measures to apply:

- Set a finite `maxInboundPayloadSize` aligned with business requirements.
- Limit metadata and data sizes separately if the application has different requirements for them.
- Limit the number of concurrently reassembling streams and monitor total buffers in use.
- Apply timeouts or connection-closing policies for stalled fragment sequences as supported by the implementation.
- Do not retain payloads or ByteBufs longer than the necessary processing lifecycle.
- If using a zero-copy payload decoder, manage retain/release properly to avoid memory leaks; if this optimization is unnecessary, the default decoder is simpler to use.
- Check sizes before parsing structured content or decompressing data.

A 40 MB payload split into thousands of small frames still requires roughly 40 MB of data after reassembly, plus buffer and object overhead. Fragmentation does not replace payload limits and does not protect the application from oversized payloads.

## 11. When Should Application-Level Chunking Be Used?

RSocket fragmentation fits when the application wants to send one large logical payload and let the protocol handle frame splitting. However, if data is very large or needs incremental processing without holding the entire payload in memory, split the data at the application level into multiple small payloads over request-stream or request-channel.

Example of uploading a file in chunks:

```java
public record FileChunk(
        String transferId,
        int chunkIndex,
        boolean last,
        byte[] content
) {}
```

Each `FileChunk` is an independent logical payload. The receiver can write each chunk to a file or object storage immediately upon receipt, instead of waiting to assemble the entire file in RAM. The application must manage on its own:

- `transferId` to distinguish transfers.
- `chunkIndex` to determine position and detect missing or duplicate chunks.
- Chunk size and total file size limits.
- Checksums to verify data after assembly.
- Retry, resume, deduplication, and cleanup of incomplete transfers.
- Completion signal and acknowledgment that the file has been stored intact.

Do not confuse the two mechanisms: protocol fragmentation creates multiple frames yet remains one payload; application-level chunking creates multiple logical payloads and the application must assemble the business content itself.

## 12. Cancelling Fragment Sequences and Handling Incomplete Data

If a sender cannot continue sending a fragment sequence, it can send `CANCEL` for the stream before finishing the sequence. The receiver must discard the data currently being reassembled for the cancelled interaction and release associated buffers. The application must not pass a payload missing fragments up to a decoder or handler.

Scenarios to handle:

- Connection closes mid-fragment sequence.
- Sender transmits `CANCEL` before the final fragment.
- Reassembled payload size exceeds `maxInboundPayloadSize`.
- Out-of-order fragment or fragment not matching an actively reassembling stream.
- Invalid metadata length or frame length.
- A fragment sequence fails to complete within the expected timeframe.

Exact behavior on malformed frames depends on the implementation and error scope. What matters at the application layer is never using incomplete data, never letting buffers live indefinitely, and logging errors with appropriate stream/correlation context.

## 13. Testing Fragmentation and Message Boundaries

Tests must verify metadata bytes, data bytes, and the count of logical payloads after reassembly. Do not merely check that the final request reports no error.

| Test case | What to verify |
| --- | --- |
| Payload smaller than MTU | Transmitted in one frame, content unchanged |
| Payload larger than MTU | Multiple fragments produced and reassembled into one exact payload |
| Metadata-only | Metadata reassembled intact, empty data remains valid per contract |
| Data-only | Data reassembled in exact order |
| Both metadata and data large | All metadata transmitted before data |
| Metadata spanning multiple fragments | Metadata not parsed before completion |
| Large request frame | Initial REQUEST_* plus continuation PAYLOADs create one logical request |
| Multiple payloads in a stream | Each fragment sequence creates one payload without merging into the next message |
| Request-channel | Channel-opening payload is reassembled separately from subsequent messages |
| CANCEL mid-sequence | Incomplete payload discarded and buffers released |
| Payload exceeding limit | Receiver rejects in a controlled manner |
| Multiple concurrent streams | Fragments from different streams are not interleaved |
| Backpressure / LEASE | Fragmentation does not increase payload demand or request quota |

Example of an application-layer round-trip test:

```java
static Payload createPayload(byte[] data, byte[] metadata) {
    return DefaultPayload.create(data, metadata);
}

static void verifyReassembledPayload(
        Payload received,
        byte[] originalMetadata,
        byte[] originalData) {
    // After sending payload over RSocket with fragmentation enabled, peer receives one reassembled Payload.
    assertThat(copyBytes(received.getMetadata())).containsExactly(originalMetadata);
    assertThat(copyBytes(received.getData())).containsExactly(originalData);
}

private static byte[] copyBytes(ByteBuffer source) {
    ByteBuffer view = source.asReadOnlyBuffer();
    byte[] result = new byte[view.remaining()];
    view.get(result);
    return result;
}
```

This is illustrative assertion code; you need to import `java.nio.ByteBuffer`, `io.rsocket.Payload`, `io.rsocket.util.DefaultPayload`, and static `org.assertj.core.api.Assertions.assertThat`. In real tests, release `Payload` according to the ownership lifecycle and decoder in use, and spin up two peers over the transport under test. Run tests over both TCP and WebSocket if the application supports both transports.

Beyond round-trip checks, verify the number of handler invocations. A logical request split into five fragments must still invoke the handler once. A stream with three logical payloads, where the second payload is split into multiple fragments, must still emit exactly three payloads to the subscriber.

## 14. Common Misconceptions

**Each fragment is not an application message.** Frames with `F = 1` still belong to the logical payload being reassembled. Only after the final fragment is the complete payload delivered to the application.

**`F = 0` does not mean the stream has ended.** It only indicates that the fragment sequence for the current payload is done. The stream may continue with the next logical payload.

**Metadata is not data.** The two regions are reassembled and decoded separately. Metadata must be completely transmitted before data.

**Fragmentation does not make a payload smaller overall.** It only splits frames. The receiver still needs resources to reassemble the logical payload.

**Request fragmentation does not create extra requests.** A large request split into multiple frames still consumes one request permission and one lease count.

**An infinite channel cannot be collected into a single buffer.** Reassemble each logical payload individually, emit each message, and keep buffers bounded.

## 15. Implementation Checklist

- [ ] Determine the transport's maximum frame size and an appropriate MTU.
- [ ] Configure fragmentation on senders that may emit large payloads.
- [ ] Configure inbound payload limits on receivers.
- [ ] Reassemble fragments by stream ID and in exact order.
- [ ] Use the `F` flag to identify the final fragment of each payload.
- [ ] Keep metadata and data separate; transmit all metadata before data.
- [ ] For request fragmentation, reassemble the initial REQUEST_* with continuation PAYLOADs before invoking the handler.
- [ ] Do not decode or process individual fragments as independent messages.
- [ ] Do not confuse the final fragment with a stream completion signal.
- [ ] Handle CANCEL, closed connections, and oversized payloads to release buffers.
- [ ] Combine fragmentation with backpressure and concurrent stream limits.
- [ ] Use application-level chunking if very large data needs incremental processing.
- [ ] Test data, metadata, message boundaries, request-channel, and multiple concurrent streams.

RSocket fragmentation enables transmitting a large payload across appropriately sized frames while preserving a single logical message. The receiver must reassemble metadata and data in the right order, detect the final fragment via `F`, and only pass complete payloads to the application. When payloads are too large to hold entirely in memory, switch to application-level chunking and process messages incrementally with clear resource limits.

## References

- [RSocket Protocol — Fragmentation and Reassembly](https://rsocket.io/about/protocol/#fragmentation-and-reassembly)
- [RSocket Java `RSocketConnector` API](https://javadoc.io/doc/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketConnector.html)
- [RSocket Java `RSocketServer` API](https://javadoc.io/doc/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketServer.html)
