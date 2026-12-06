# Distinguishing RSocket Fragmentation from TCP Segmentation

When sending a large payload over RSocket/TCP, data can be split at multiple layers. **RSocket fragmentation** splits a logical payload into multiple RSocket frames to fit within frame size limits. **TCP segmentation** splits a byte stream into TCP segments for network transmission. The two mechanisms solve different problems and can occur simultaneously on a single connection.

The key point is that RSocket understands payload boundaries, Stream IDs, and the FOLLOWS flag; TCP only transports an ordered byte stream. TCP does not know where an RSocket payload begins or ends, nor does it know whether a fragment is a continuation of a previous payload.

## 1. Two Data-Splitting Layers

A Java application creates a payload, for example a 200 KB JSON message. RSocket must encapsulate that payload into protocol frames. If a frame exceeds the limit allowed by the implementation, RSocket can fragment the payload into smaller frames. The TCP transport then carries the bytes of those frames; TCP can split those bytes into segments suitable for the network.

~~~mermaid
flowchart TD
    A[Application creates one logical payload] --> B[RSocket fragmentation]
    B --> C[Frame 1: FOLLOWS]
    B --> D[Frame 2: FOLLOWS]
    B --> E[Final frame: FOLLOWS off]
    C --> F[TCP byte stream]
    D --> F
    E --> F
    F --> G[TCP segmentation into segments]
    G --> H[Network transmission and TCP reassembly]
    H --> I[Restore transport byte stream]
    I --> J[Read RSocket frame boundaries]
    J --> K[RSocket reassembly]
    K --> L[One logical payload for application]
~~~

The two layers can split along completely different boundaries:

- A single RSocket frame can span multiple TCP segments.
- A single TCP segment can contain bytes from multiple RSocket frames.
- A single RSocket payload can be split into multiple RSocket frames; each of those frames can in turn be further split by TCP.
- TCP reassembly only restores the ordered byte stream. RSocket reassembly is what combines the fragments back into a logical payload.

Therefore, you cannot count TCP segments to deduce the number of payloads or RSocket fragments.

## 2. What Is RSocket Fragmentation?

RSocket fragmentation is a protocol-layer mechanism for splitting a large payload into multiple frames. It is useful when a payload exceeds the frame size accepted by the transport or implementation configuration.

Each fragment belongs to the same interaction and keeps the same **Stream ID**. The **FOLLOWS** flag indicates whether the current payload has subsequent fragments:

- Non-final fragments have FOLLOWS enabled.
- The final fragment has FOLLOWS disabled.
- The receiver collects the fragments in order and reassembles them into a single logical payload before delivering it to the application layer.

Example of a payload split into three fragments:

~~~text
Stream ID = 17

Fragment 1: initial frame, FOLLOWS = 1
Fragment 2: PAYLOAD, FOLLOWS = 1
Fragment 3: PAYLOAD, FOLLOWS = 0
                         |
                         v
                One logical payload
~~~

Three fragments are not three application events. With request-stream, the consumer receives one element after the entire payload has been reassembled. The first fragment must not be processed as a complete DTO and subsequent fragments must not be processed as separate DTOs.

### Initial Frame and Subsequent Frames

If the large payload is in the interaction-initiating frame, such as REQUEST_RESPONSE, REQUEST_STREAM, or REQUEST_CHANNEL, the first frame retains the corresponding request type. Subsequent frames carry the remainder of the payload according to fragmentation rules, typically represented by PAYLOAD frames.

If the large payload is an element of an active stream, the first frame is PAYLOAD and subsequent frames continue that payload. The receiver uses the Stream ID together with FOLLOWS to know which frames belong to the same payload being reassembled.

## 3. FOLLOWS Is Not TCP Segmentation

FOLLOWS is an RSocket frame flag. It carries meaning at the application/protocol layer: there are more fragments of the current logical payload.

TCP segmentation is how TCP packages bytes into segments. TCP has no FOLLOWS flag and has no knowledge of how many parts an RSocket payload was split into.

| Characteristic | RSocket fragmentation | TCP segmentation |
|---|---|---|
| Layer | RSocket application protocol | TCP transport |
| Unit of splitting | Logical payload into RSocket frames | Byte stream into TCP segments |
| Reason | Frame size limits, handling large payloads | MSS, path MTU, and network conditions |
| Boundary identification | Stream ID, Frame Type, FOLLOWS | TCP sequence number and segment length |
| Where is it reassembled? | RSocket layer reassembles payload | TCP stack reassembles byte stream |
| Visible to the application? | Usually fragments are hidden if reassembly succeeds | Segments are not visible in standard socket APIs |

TCP provides a reliable, ordered byte stream within a connection. An application reading bytes from a socket does not receive message boundaries corresponding to each write on the sender side. A single write may be received across multiple reads; multiple writes may also be coalesced in the data read by the receiver.

With RSocket running over TCP, the transport has a framing mechanism to recover RSocket frame boundaries from the byte stream. This framing is still distinct from TCP segmentation: the transport's length prefix determines the frame size, whereas TCP segments merely carry bytes.

TCP segmentation is also not synonymous with **IP fragmentation**. TCP creates segments based on MSS and path conditions; IP fragmentation is the splitting of an IP packet at the network layer when necessary. That is yet another mechanism, which neither creates RSocket frames nor carries the FOLLOWS flag.

## 4. Example of the Same Payload Passing Through Both Layers

Suppose the application creates a 90 KB payload and the implementation sets an RSocket fragment limit of around 32 KB. RSocket can create three logical fragments, for example 32 KB, 32 KB, and the remainder.

TCP can then split the bytes of these frames into multiple segments according to the path MSS. The actual segment size also depends on TCP options, MTU, TLS, and network conditions.

~~~text
Application:
  Payload P (90 KB)
       |
       v
RSocket:
  Frame A (fragment 1, FOLLOWS=1)
  Frame B (fragment 2, FOLLOWS=1)
  Frame C (fragment 3, FOLLOWS=0)
       |
       v
TCP:
  Segment 1: part of Frame A's bytes
  Segment 2: remaining bytes of Frame A + next bytes
  Segment 3: bytes of Frame B
  Segment 4: part of Frame C's bytes
  ...
       |
       v
Receiver:
  TCP restores byte stream
       |
  Transport separates RSocket frames
       |
  RSocket reassembles A + B + C
       |
  Application receives Payload P (90 KB)
~~~

The numbers are illustrative only. There is no rule that one RSocket fragment must correspond to one TCP segment. RSocket fragments are determined by the frame limit of the RSocket implementation; TCP segments are determined at the transport and network layers.

## 5. Role of Frame Limits and Fragment Size

The fragment size must be small enough so that the frame, after adding the header and metadata, stays within the limit accepted by the transport. When choosing the size, consider:

- Frame limit of the RSocket implementation.
- Overhead of headers, length prefixes, and metadata.
- Limits of the transport, proxy, or gateway.
- Typical payload size and maximum payload size.
- Number of streams that may transmit large payloads concurrently.
- Memory required for payloads currently being reassembled.

Do not set the fragment size equal to the exact maximum payload size if headers and metadata can push the frame over the limit. Also do not choose fragments that are too small: the number of frames increases, overhead rises, and the receiver has to manage more pieces.

Fragmentation configuration depends on the implementation and version of the RSocket Java library. Use the API for configuring max fragment/frame size provided by the deployed version and verify both client and server. Do not assume that merely tuning TCP MSS enables RSocket fragmentation.

Some implementations allow configuring the fragment threshold on the connector/server. When using Spring Boot, configuration is typically done through the RSocket connector used by the application; method names and how configuration is passed depend on the Spring/RSocket Java version. Check the documentation for your exact version before applying configuration to production.

## 6. Metadata and Data During Fragmentation

An RSocket payload can have metadata and data. When a payload is fragmented, the logical order of the two parts must be preserved so the receiver can accurately reconstruct the original payload.

Metadata is transmitted before data. If metadata also exceeds the fragment limit, early fragments can carry subsequent portions of metadata; only after all metadata has been transmitted does the data portion begin. The M flag indicates whether a fragment carries metadata. The receiver reassembles metadata and data in the exact order before decoding the payload.

This has several implications:

- Do not assume every fragment contains both metadata and data.
- Do not parse metadata or decode DTOs upon receiving only the first fragment.
- Limit metadata size separately from data.
- Ensure MIME types and codecs are compatible between the two peers.
- Do not put unnecessary tokens, passwords, or sensitive data into metadata.

Abnormally large metadata can cause memory consumption similar to large data. Therefore, a total payload limit should be paired with a metadata limit and per-field size limits.

## 7. Reassembly on the Receiving Side

The receiver needs to hold the fragments of a payload until it receives the final fragment, i.e., the fragment without FOLLOWS set. It then combines the contents into a logical payload and delivers it to the handler/subscriber.

~~~mermaid
sequenceDiagram
    participant S as RSocket Sender
    participant T as Transport Receiver
    participant R as RSocket Reassembler
    participant A as Application
    S->>T: Byte stream containing frames
    T->>R: Frame 1 (Stream 17, FOLLOWS=1)
    T->>R: Frame 2 (Stream 17, FOLLOWS=1)
    T->>R: Frame 3 (Stream 17, FOLLOWS=0)
    Note over R: Reassemble metadata and data
    R->>A: One complete logical payload
~~~

Reassembly must preserve the exact order and the exact Stream ID. If a fragment is missing or the connection closes mid-way, the incomplete payload must not be delivered to the application as valid data.

Reassembling consumes memory. With multiple streams sending large payloads simultaneously, the required memory can approach the total size of payloads waiting to complete, plus buffer and object overhead. Thus, a single-frame size limit alone is not enough to protect the application.

Independent limits should be enforced:

- Maximum size of the logical payload after reassembly.
- Maximum size of metadata.
- Number of payloads being reassembled concurrently.
- Maximum time a payload is allowed to remain in an incomplete state.
- Number of fragments or total bytes allowed to accumulate.
- Cleanup when a stream receives CANCEL, ERROR, or when the connection closes.

## 8. TCP Segmentation Can Cause Head-of-Line Blocking

TCP guarantees in-order byte delivery. If a segment is lost, TCP must retransmit it, and subsequent data on the same byte stream may have to wait until the missing bytes are recovered.

This creates head-of-line blocking at the TCP layer. RSocket multiplexes multiple streams over one connection, but if they share a single TCP connection, the bytes of those streams still travel through the same ordered byte stream. A single packet loss can delay byte delivery for multiple streams on that connection.

RSocket fragmentation and TCP segmentation do not eliminate this phenomenon. Smaller fragments can help bound frame size and reassembly memory, but they do not take away TCP's ordered byte-stream nature.

If latency caused by packet loss is a critical concern, measure RTT, retransmissions, packet loss, and end-to-end latency. Switching transports or sharding load across multiple connections is a separate architectural decision, not an automatic effect of fragmentation.

## 9. When to Use RSocket Fragmentation vs. Application-Level Chunking

RSocket fragmentation is suitable when the application wants to send a large logical payload while still treating it as a single request or a single stream element. Fragmentation is handled at the protocol layer and is usually transparent to the handler.

Application-level chunking is suitable when business logic needs control over individual pieces of data:

| Requirement | RSocket fragmentation | Application-level chunking |
|---|---|---|
| Only need to transfer one large payload | Suitable | May not be needed |
| Track per-part progress | Does not express business progress | Suitable |
| Retry individual parts | Not the primary goal | Can be designed |
| Resume from an offset after disconnect | Does not inherently provide business offsets | Can design cursor/offset |
| Verify per-chunk checksum | Does not inherently provide business rules | Can be designed |
| Bound memory via incremental streaming | Reassembly still holds the logical payload | Can process each chunk then release |

For example, a 2 GB file upload should generally not create a single logical payload and wait to reassemble it entirely on the heap. It can be split into application-level chunks, each carrying an upload ID, offset, size, checksum, and acknowledgment status. The server writes each chunk to storage and only keeps memory for the part currently being processed.

Example contract for an application-level chunk:

~~~java
public record UploadChunk(
    UUID uploadId,
    long offset,
    byte[] content,
    String sha256,
    boolean last
) {}

public record ChunkAck(long nextOffset, boolean accepted) {}
~~~

The client can send each chunk and wait for acknowledgment of the next offset before continuing:

~~~java
Mono<ChunkAck> sendChunk(UploadChunk chunk) {
    return requester
        .route("uploads.chunk")
        .data(chunk)
        .retrieveMono(ChunkAck.class);
}
~~~

This is only an example of an application contract. A complete implementation must validate the upload ID, offset, chunk size, checksum, access permissions, and idempotency when a chunk is resent.

Conversely, a 200 KB JSON request that needs to be processed as a single object can use RSocket fragmentation, provided payload limits and reassembly resources are properly configured.

## 10. Resource Control and Safety

Large payloads can be exploited to increase memory usage, decoding CPU, or stream holding time. A sender could transmit many fragments, send fragments slowly, or open many concurrent streams to increase the number of payloads currently reassembling.

Measures to consider:

- Set max frame size and max reassembled payload size.
- Limit data and metadata sizes separately.
- Limit the number of concurrent streams and payloads being reassembled.
- Set timeouts for reassembly or non-progressing streams.
- Clean up buffers upon receiving CANCEL, ERROR, or when the transport closes.
- Authenticate and authorize peers before executing business logic.
- Monitor fragment counts, total bytes, reassembly duration, and overflows.
- Avoid logging sensitive payload contents.

Backpressure limits the number of logical payloads a consumer requests; it does not automatically limit the byte size of each payload. A single payload can still be huge even if the consumer only has one credit. Therefore, demand, payload size limits, and reassembly memory limits must be designed together.

## 11. Observing Both Layers During Debugging

When analyzing a large payload that fails or is slow, collect information separately at each layer.

**At the RSocket layer:**

- Stream ID and frame type.
- Number of fragments per payload.
- FOLLOWS status of the final fragment.
- Data and metadata sizes.
- Duration from the first fragment until reassembly completes.
- Number of payloads currently reassembling and limit-exceeded errors.

**At the TCP layer:**

- Number of TCP segments and segment sizes.
- Retransmissions, duplicate ACKs, and packet loss.
- RTT and retransmission time.
- Connection resets or closures.
- MTU/MSS and the impact of TLS or proxies.

Wireshark can help observe TCP segments and the byte stream. To identify RSocket frames, you need to decode or reconstruct the corresponding RSocket framing. Do not infer the number of RSocket fragments solely from the number of TCP segments in a packet capture.

## 12. Testing Fragmentation and TCP Segmentation

Test each layer separately as well as in integration tests:

1. Payload smaller than the fragment threshold: no fragmentation needed.
2. Payload slightly exceeding the threshold: receiver reassembles accurately into one payload.
3. Payload spanning many fragments: FOLLOWS is enabled on non-final fragments and disabled on the final fragment.
4. Payload with metadata: metadata is reassembled properly and precedes data.
5. Multiple streams sending large payloads: reassembly does not mix fragments across Stream IDs.
6. Connection closes mid-fragment transmission: incomplete payload is discarded and buffers are freed.
7. Client cancels stream while payload is reassembling: temporary resources are cleaned up.
8. Payload exceeding the aggregate size limit: rejected in a controlled manner.
9. Simulate TCP segmentation or packet loss: RSocket still receives the byte stream properly when TCP recovers, or receives a transport error when the connection cannot recover.

At the unit test level, you can verify payload processing logic and size limits. At the integration test level, use a real RSocket client/server with a small configured fragment size to easily produce multiple fragments. At the network level, packet-loss simulation tools or packet capture help observe TCP segmentation independently.

## 13. Conclusion

RSocket fragmentation splits one logical payload into multiple RSocket frames and uses FOLLOWS to signal that more fragments follow. The receiver combines fragments by Stream ID, order, and metadata/data before delivering a complete payload to the application.

TCP segmentation splits a byte stream into segments for network transport. TCP does not understand Stream ID, payload, or FOLLOWS; it only guarantees in-order byte recovery. One RSocket frame can span multiple TCP segments and one TCP segment can contain bytes from multiple frames.

When designing Java/Spring Boot applications, use fragmentation for payloads that need to be processed as a single logical unit, set reassembly and metadata limits, and use application-level chunking when you need progress tracking, per-part retries, or offset-based resumption. Distinguishing these two layers helps you read packet captures accurately, control memory, and diagnose real-time latency more effectively.

References: [RSocket Protocol](https://rsocket.io/about/protocol/) and [RSocket Java](https://github.com/rsocket/rsocket-java).
