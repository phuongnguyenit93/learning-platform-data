# Payload Fragmentation and the Role of the FOLLOWS Flag

RSocket transmits interactions using frames. A large payload may exceed the frame size allowed by the application or the transport. Instead of sending an oversized frame, an implementation can split a logical payload into multiple fragments, transmit them sequentially, and reassemble them on the receiving end.

The `FOLLOWS` flag indicates that the current fragment is not the last part: there is still another fragment belonging to the same logical payload. When the final fragment is received, the receiver completes reassembly and delivers a single complete payload to the processing layer. Therefore, `FOLLOWS` controls the fragmentation and reassembly process; it does not mean the server will emit another business stream element.

## 1. Why Is Payload Fragmentation Needed?

An RSocket interaction typically carries small payloads such as an order ID, status, or a JSON object. However, real-time applications may also need to send large content, for example:

- A JSON document containing extensive aggregated data.
- Preview images or binary content.
- A channel message containing batched sensor data.
- A large query result returned in a single response.

If a payload exceeds the frame limit accepted by either peer or the transport, the frame may be rejected, fail to decode, or increase memory pressure. Fragmentation splits a payload into smaller parts so that each frame stays within the configured limit.

Fragmentation does not reduce the total number of bytes in the payload. The receiving end still has to combine the parts back into the original logical payload before the application processes it. Thus, fragmentation helps control frame size on the wire, but does not replace overall payload size limits, backpressure, or business-layer chunked transfer design.

## 2. What Is FOLLOWS?

`FOLLOWS` is a flag in the flags field of payload-bearing RSocket frames. This flag informs the receiver that the current payload is split across multiple frames and that another fragment follows.

Easy-to-remember rules:

- The first fragment carries the frame type of the original interaction, e.g., `REQUEST_RESPONSE`, `REQUEST_STREAM`, `REQUEST_CHANNEL`, or `PAYLOAD`.
- Subsequent fragments are transmitted as `PAYLOAD` frames on the same `Stream ID`.
- `FOLLOWS` is set on fragments that have a subsequent part.
- The final fragment does not have `FOLLOWS` set, signaling that the logical payload is complete for reassembly.
- The payload's metadata is carried starting in the first fragment; subsequent fragments carry the continuing data (after metadata completes).

`FOLLOWS` is not a separate frame type. Nor is it a flag signaling interaction completion. The `COMPLETE` flag indicates that one direction of data emission has finished, whereas `FOLLOWS` only indicates that the current frame's payload still has fragments to be reassembled.

## 3. Example of a Payload Split into Three Fragments

Suppose a client sends a request-response on `Stream ID = 3`. The payload consists of routing metadata and a long data section. The implementation splits the data into three parts so each frame stays below the configured limit.

| Order | Frame type | Stream ID | FOLLOWS | Content |
|---:|---|---:|---|---|
| 1 | `REQUEST_RESPONSE` | 3 | Yes | Metadata and first part of data |
| 2 | `PAYLOAD` | 3 | Yes | Next part of data |
| 3 | `PAYLOAD` | 3 | No | Final part of data |

```mermaid
sequenceDiagram
    participant C as Client
    participant R as RSocket Receiver
    C->>R: REQUEST_RESPONSE, Stream 3, FOLLOWS=1
    Note over C,R: Metadata + data fragment 1
    C->>R: PAYLOAD, Stream 3, FOLLOWS=1
    Note over C,R: Data fragment 2
    C->>R: PAYLOAD, Stream 3, FOLLOWS=0
    Note over C,R: Data fragment 3 - final fragment
    Note over R: Reassemble fragments into one logical payload then deliver one complete request to handler
```

The receiver uses the `Stream ID` to identify which interaction the fragments belong to, collects the data in received order, and reassembles it. Only after the final fragment arrives does the RSocket layer pass the complete logical payload to the handler. The handler does not receive three separate requests simply because the data traveled in three frames.

If the original payload has no metadata, the first fragment carries only the first part of the data. If metadata is present, metadata is included at the beginning so the receiver can preserve the payload's metadata after reassembly.

## 4. First Fragment and Subsequent Fragments

The first fragment has a special role because it defines the original interaction. It retains the initial frame type along with the fields required to initiate the interaction, such as request channel or request stream. If the payload has metadata, the metadata also appears starting in the first fragment.

Subsequent fragments use `PAYLOAD` frames with the same `Stream ID` to continue the data section of the payload being reassembled. They do not initiate a new interaction and do not repeat metadata. The final fragment is the last continuation frame, with `FOLLOWS` unset.

The structure can be visualized as follows:

```text
Fragment 1
+------------------------------------------------+
| Header: Stream ID, original frame type          |
| Flags: FOLLOWS=1, METADATA if present           |
| Original interaction fields                    |
| Metadata (if present)                           |
| Data bytes: initial part                        |
+------------------------------------------------+

Fragment 2 ... N-1
+------------------------------------------------+
| Header: same Stream ID, frame type PAYLOAD      |
| Flags: FOLLOWS=1                                |
| Data bytes: continuation part                   |
+------------------------------------------------+

Fragment N (final)
+------------------------------------------------+
| Header: same Stream ID, frame type PAYLOAD      |
| Flags: FOLLOWS=0                                |
| Data bytes: final part                          |
+------------------------------------------------+
```

This is a conceptual diagram, not the complete byte layout of a frame. Headers, field lengths, other flags, and payload encoding must follow the RSocket specification. Do not construct frames manually by concatenating byte sequences without accurately handling the protocol structure.

## 5. How Does FOLLOWS Differ from NEXT and COMPLETE?

These flags carry meaning at different levels:

| Flag | Meaning | Question answered |
|---|---|---|
| `FOLLOWS` | More fragments of the same logical payload follow | Has this payload been fully reassembled yet? |
| `NEXT` | Payload frame carries a next data element of the interaction | Is there a new payload element to deliver to the subscriber? |
| `COMPLETE` | Sender has finished emitting data in the corresponding direction | Does this emission direction continue? |

`FOLLOWS` pertains strictly to completing a single fragmented payload. `NEXT` and `COMPLETE` describe payload semantics and interaction lifecycle. Do not use `FOLLOWS` to infer that a stream has ended or that another business element will be emitted.

For example, a `REQUEST_STREAM` can carry a very large initial request. That request is split into multiple fragments; when the final fragment arrives, the server processes one logical request. Afterward, the server can emit multiple independent response payloads according to request-stream semantics. Each logical response can itself be fragmented separately if it exceeds the frame limit.

## 6. Fragmentation Is Not Request-Stream or Business Chunking

This is an important distinction when designing APIs:

| Criterion | Fragmentation with FOLLOWS | Request-stream | Application-level chunking |
|---|---|---|---|
| Purpose | Split one logical payload into smaller frames | Send multiple logical payloads in one interaction | Split business data into parts with distinct meaning |
| Data boundaries | Internal to protocol layer | Each payload is a stream element | Each chunk has its own contract |
| What application sees | One fully reassembled payload | Multiple elements | Multiple chunks and business metadata |
| Has business cursor/sequence? | Not built-in | Not built-in | Can be explicitly designed |
| Partial recovery | Does not replace business recovery mechanisms | Depends on data source and application | Can resume from acknowledged chunk/offset |

If you need to send a large file, fragmentation can split the frames of a single payload, but the receiver still needs memory to reassemble that payload. If the file is too large to hold entirely in memory, design the file transfer as multiple business chunks over request-stream or request-channel. Each chunk can include a file ID, sequence number, offset, checksum, and acknowledgment information.

In other words, fragmentation solves frame size limits. Business chunking solves how an application transfers, acknowledges, and recovers a large object incrementally.

## 7. How Does Fragmentation Work with Different Interaction Models?

Interaction-initiating frames that carry a payload may need to be fragmented if the initial payload is too large. Payloads sent within an active stream may also need separate fragmentation. Fragmentation does not change the interaction model chosen by the application.

| Interaction model | Example of fragmentable payload | Meaning after reassembly |
|---|---|---|
| Request-response | Request with large query filter or response with large result | One request and at most one response |
| Fire-and-forget | Large event to send without expecting a response | One request with no business response |
| Request-stream | Large stream-opening request or a large response payload | One request opening a stream of multiple responses |
| Request-channel | Large channel input payload or channel output payload | Both directions can continue exchanging multiple payloads |
| PAYLOAD in active stream | A large stream element | One logical element after reassembly |

Each logical payload is processed independently. Once one payload has been reassembled, subsequent payloads on the same stream remain separate elements according to the original interaction model.

## 8. Fragment Size and Aggregate Payload Limits

Implementations typically provide settings to limit outbound frame or fragment size, while also limiting inbound accepted payload size. API names and configuration properties may vary across versions of RSocket Java, Spring Framework, and Spring Boot, so verify the documentation for the exact version in use.

Distinguish two limits:

- **Fragment/frame size:** limits the number of bytes in a single transmitted frame. This value must match the configuration of both peers and the transport.
- **Reassembled payload size:** limits the total data a receiver accepts for one logical payload. A payload can consist of many fragments and still exceed the aggregate limit.

For example, if a 4 MiB payload is split into 64 KiB fragments, each frame may fit within the frame limit, yet the receiver still has to reassemble a 4 MiB payload. If the inbound payload limit is only 2 MiB, that payload must still be rejected.

When choosing a fragment size, consider:

- Header and metadata sizes reduce the actual data space in each frame.
- Fragments that are too small increase frame count, header overhead, scheduling, and reassembly work.
- Fragments that are too large may exceed frame limits of peers or intermediary infrastructure.
- Many concurrent large payloads can increase memory used by reassembly buffers.
- The total payload limit must match memory capacity and valid application data sizes.

Do not equate network MTU with RSocket max fragment size. TCP transmits a byte stream and may split data into multiple segments; WebSocket also has its own framing. RSocket framing is an application-layer framing sitting on top of the transport.

## 9. Configuration in RSocket Java and Spring

In RSocket Java, fragmentation is configured on the corresponding client/server or connector components. Applications need to agree on frame limits with peers and set appropriate inbound payload limits. Fragmentation configuration APIs, maximum sizes, and default values depend on the library version; do not copy a method or property name from an example for another version without cross-checking the dependencies in use.

In Spring, `RSocketRequester` and Spring Messaging endpoints use the underlying RSocket implementation. Spring handles converting the payload into Java types after RSocket has received and reassembled the logical payload. Therefore, `@MessageMapping` handlers usually do not need to manually reassemble fragments or read the `FOLLOWS` flag.

Example of a handler receiving a large logical payload:

```java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Mono;

@Controller
public class ReportController {

    private final ReportService reportService;

    public ReportController(ReportService reportService) {
        this.reportService = reportService;
    }

    @MessageMapping("reports.preview")
    public Mono<ReportPreview> preview(ReportRequest request) {
        return reportService.createPreview(request);
    }
}
```

The client can send a request by route:

```java
Mono<ReportPreview> preview = requester.route("reports.preview")
    .data(largeReportRequest)
    .retrieveMono(ReportPreview.class);
```

If the payload exceeds the configured fragment threshold and the implementation supports fragmentation for this interaction, the library handles frame splitting and reassembly. The handler still receives a single logical `ReportRequest`. This example only illustrates the programming flow; it does not replace configuring frame/inbound payload limits or verifying the library version's capabilities.

## 10. Flow Control and Reassembly Memory

Fragmentation and backpressure solve two different problems. Fragmentation bounds the size of individual frames. Backpressure controls the rate and number of logical elements a subscriber requests from a publisher.

The receiver typically must collect all fragments before passing the logical payload up to the application layer. Thus, while a payload is being reassembled, memory may be held until the final fragment arrives or the process is cancelled/errors. If many streams concurrently send large payloads, total reassembly memory can grow substantially.

Measures to consider:

- Set an inbound payload limit to prevent abnormally large payloads from exhausting memory.
- Limit the number of connections and concurrent interactions according to system capacity.
- Monitor the number of payloads currently reassembling, their sizes, and reassembly times if the implementation exposes metrics.
- Cancel or release reassembly state when a stream is cancelled, errors, or the transport closes.
- Use request-stream or business chunking when data is too large to reassemble into a single payload.

A stream with small demand can still have a single very large payload. Therefore, backpressure does not replace payload size limits. Conversely, fragmentation does not prevent a producer from generating too many consecutive logical payloads if the application does not manage demand.

## 11. Metadata and Payload Reassembly Order

Metadata such as route, MIME type, or authentication info belongs to the logical payload. When a payload with metadata is fragmented, metadata is carried starting with the first fragment. Subsequent fragments continue the data portion and do not repeat metadata.

After reassembly, the receiver must preserve the association between metadata and data so that the routing or message conversion layer interprets the payload properly. If writing a custom frame processor, avoid mixing fragments from two different streams, reordering data, or attaching metadata from one request to another payload.

In typical Spring applications, decoding metadata and data is handled by RSocket/Spring codecs. Developers primarily need to ensure client and server agree on MIME types, routes, and codecs. Only when working at the protocol, transport, or custom interceptor level is it necessary to handle fragment structures directly.

## 12. Common Pitfalls When Fragmenting Payloads

| Symptom | Possible cause | What to check |
|---|---|---|
| Large payload rejected before handler runs | Exceeds frame or inbound payload limit | Check if fragmentation is enabled and verify limits on both ends |
| Receiver waits indefinitely for an incomplete payload | Missing final fragment or transport disconnected mid-way | Check `FOLLOWS`, fragment order, timeouts, and transport status |
| Handler receives incomplete data or decode error | Inconsistent reassembly, codec, or metadata | Check stream ID, first/last fragments, MIME type, and decoder |
| Memory rises when multiple clients send large payloads | Too many payloads reassembling or inbound limit set too high | Limit size, concurrent interactions, and buffer retention time |
| Increased overhead even for small data | Fragment size set too low | Measure frame count and adjust fragment size |
| Using request-stream yet still losing large data | Confusing fragmentation with business replay | Design cursors, sequence numbers, and acknowledgment at the application layer |

When diagnosing frames, inspect frame type, `Stream ID`, `FOLLOWS`, `METADATA`, and other payload flags together. Do not treat every continuation `PAYLOAD` frame as an independent element before determining whether it belongs to a payload currently being fragmented.

## 13. Testing Fragmentation

A test suite should verify both the non-fragmented case and cases where a payload is split across multiple frames:

1. Send a payload smaller than the fragment limit and verify request-response works normally.
2. Send a payload larger than the fragment limit but smaller than the inbound payload limit; verify the receiver reassembles completely and the handler processes only one logical payload.
3. Send a payload exceeding the inbound payload limit; verify the receiver rejects it in a controlled way without exhausting memory.
4. Send a payload with metadata; verify metadata is preserved intact after reassembly.
5. Disconnect the transport between fragments; verify the interaction terminates with an error or is cleaned up per the implementation, without passing an incomplete payload to the handler.
6. Run multiple concurrent streams with large payloads; observe memory, reassembly time, and recovery after one stream is cancelled.

For protocol-level tests, you can record the number of emitted frames, `FOLLOWS` on initial/final fragments, and the `Stream ID` of fragments. For Spring integration tests, verify the final DTO contents and confirm the handler is invoked only with the complete payload.

## 14. Conclusion

Fragmentation enables a large logical payload to be transmitted across smaller RSocket frames. The first fragment carries the original interaction's frame type and metadata if present; subsequent fragments use `PAYLOAD` on the same `Stream ID`. `FOLLOWS` is set when more fragments follow and cleared on the final fragment so the receiver knows when to complete reassembly.

`FOLLOWS` is not synonymous with `NEXT` or `COMPLETE`, and fragmentation is not request-stream or business chunking. When implementing Java or Spring clients/servers, configure appropriate frame and aggregate payload limits, monitor reassembly memory, and choose application-level streaming/chunking when transferring large data that requires resumability, acknowledgment, or per-part recovery.
