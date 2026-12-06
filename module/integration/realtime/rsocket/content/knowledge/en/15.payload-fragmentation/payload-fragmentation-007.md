# Practicing Large Payload Transfers and Observing Frames

RSocket transmits application data inside frames. When a request or response payload is larger than the frame size the sender wishes to use, RSocket can split the message into multiple fragments and reassemble them on the receiving side. This mechanism is called fragmentation and reassembly.

Fragmentation enables a large message to traverse a transport without placing all data inside a single giant frame. At the application layer, the handler still receives a complete payload after reassembly. Therefore, protocol-level fragmentation differs from an application actively splitting a file into multiple smaller parts and processing each part individually.

In this lab, we configure RSocket Java with a 16 KB MTU, send an approximately 2 MB payload over TCP, observe the frame sequence using FrameLogger, and verify that the data is reassembled intact.

## 1. When Is Payload Fragmentation Needed?

An RSocket frame has a size limit dictated by the protocol format. RSocket allows frames to carry large payloads, yet if a message exceeds the maximum frame size or the application-configured MTU threshold, the sender must split the message into fragments.

Common scenarios:

- A client uploads large images, documents, or binary data.
- A server returns large document contents, reports, or query results.
- A request-channel transmits large records or data batches.
- A payload's metadata or data exceeds the desired frame size.

Fragmentation applies to PAYLOAD frames and REQUEST frames: REQUEST_RESPONSE, REQUEST_FNF, REQUEST_STREAM, and REQUEST_CHANNEL. Thus, both initial requests and response payloads can be fragmented.

RSocket Java provides the <code>fragment(int mtu)</code> method on <code>RSocketConnector</code> and <code>RSocketServer</code>. When enabled, frames larger than the MTU threshold are split into smaller frames. If not configured, payloads are sent intact in a single frame up to the protocol's maximum frame limit.

## 2. FOLLOWS and Fragment Reassembly Rules

RSocket uses the FOLLOWS (F) flag to indicate whether another fragment follows. The receiver continues collecting fragments belonging to the same stream until it receives the final fragment, and only then passes the complete payload up to the application layer.

For a fragmented response PAYLOAD:

~~~text
Responder                                      Requester
    |                                               |
    |--- PAYLOAD (FOLLOWS=1, fragment 1) ---------->|
    |--- PAYLOAD (FOLLOWS=1, fragment 2) ---------->|
    |--- PAYLOAD (FOLLOWS=0, final fragment) ------>|
    |                                               |
    |                  reassembly                   |
    |                                               |
    |                 onNext(complete payload)      |
~~~

For a fragmented initial request, the first frame retains the corresponding REQUEST type with FOLLOWS set. Subsequent portions are sent as PAYLOAD frames:

~~~text
Requester                                      Responder
    |                                               |
    |--- REQUEST_RESPONSE (FOLLOWS=1) ------------>|
    |--- PAYLOAD (FOLLOWS=1, next fragment) ------>|
    |--- PAYLOAD (FOLLOWS=0, final fragment) ----->|
    |                                               |
    |                  reassembly                   |
    |                                               |
    |              invoke handler once              |
~~~

Some important rules:

- Fragments belong to the same stream and must be reassembled in exact order.
- If the payload has metadata, all metadata must be transmitted before data. Metadata can span multiple fragments; only after metadata finishes does the data section proceed.
- The final fragment does not have FOLLOWS set.
- The sender can send CANCEL to stop an incomplete fragment sequence.
- A PAYLOAD split across multiple frames still counts as a single element toward Reactive Streams demand. Similarly, a request split across multiple frames still counts as a single request toward a lease.

For example, a payload with 20 MB of metadata and 25 MB of data can be transmitted across multiple frames: early fragments carry metadata, a transition fragment completes metadata and begins data, and the final fragment terminates the sequence. The actual size of each piece depends on the MTU and frame overhead.

## 3. Frame Limits and MTU

RSocket uses a 24-bit frame length field on transports requiring a length field. The maximum value is 16,777,215 bytes per frame, excluding TCP's 3-byte frame-length prefix. This is the protocol limit; the MTU configured in the library is usually smaller to control frame sizes on the wire.

In RSocket Java:

| Setting | Meaning |
| --- | --- |
| <code>fragment(mtu)</code> | Splits outbound frames exceeding the MTU threshold into fragments. Minimum MTU is 64 bytes. |
| <code>maxInboundPayloadSize(size)</code> | Limits the maximum payload size after reassembly on the receiving side. |
| Transport <code>maxFrameLength()</code> | Maximum frame limit accepted by the transport. |

<code>maxInboundPayloadSize</code> is the limit on the message after reassembly, not the size of a single fragment. This value must be greater than or equal to <code>Transport.maxFrameLength()</code> of the transport in use. If set too low, a valid message may be rejected before the application receives the payload.

For example, a 16 KB MTU produces small frames to transmit a 2 MB message. The receiver still needs a sufficient reassembly limit to hold the entire 2 MB. Fragmentation does not reduce the final size of the payload after reassembly.

## 4. Configuring Fragmentation on Both Sides

Fragmentation is performed on the sending side. If the client can send large requests, configure MTU on the client. If the server can send large responses, configure MTU on the server. In bidirectional applications, configure both sides.

TCP server example using RSocket Java:

~~~java
import io.rsocket.SocketAcceptor;
import io.rsocket.core.RSocketServer;
import io.rsocket.transport.netty.server.TcpServerTransport;
import io.rsocket.util.DefaultPayload;
import reactor.core.publisher.Mono;

public class LargePayloadServer {

    public static void main(String[] args) {
        RSocketServer.create(
            SocketAcceptor.forRequestResponse(request -> {
                try {
                    String body = request.getDataUtf8();
                    return Mono.just(DefaultPayload.create(body));
                } finally {
                    request.release();
                }
            })
        )
        .fragment(16 * 1024)
        .maxInboundPayloadSize(16 * 1024 * 1024)
        .bindNow(TcpServerTransport.create("localhost", 7000));
    }
}
~~~

The server receives a request-response, reads the data content, and echoes back the payload. When the client sends a large request, the server receives one reassembled payload. Because the response is also large, configuring <code>fragment(16 * 1024)</code> on the server splits the response into smaller frames.

TCP client example:

~~~java
import io.rsocket.Payload;
import io.rsocket.RSocket;
import io.rsocket.core.RSocketConnector;
import io.rsocket.transport.netty.client.TcpClientTransport;
import io.rsocket.util.DefaultPayload;

public class LargePayloadClient {

    public static void main(String[] args) {
        String body = "RSocket ".repeat(250_000); // roughly 2 MB

        RSocket client = RSocketConnector.create()
            .fragment(16 * 1024)
            .maxInboundPayloadSize(16 * 1024 * 1024)
            .connect(TcpClientTransport.create("localhost", 7000))
            .block();

        try {
            Payload response = client
                .requestResponse(DefaultPayload.create(body))
                .block();

            try {
                int receivedBytes = response.getData().readableBytes();
                System.out.println("Received bytes: " + receivedBytes);
            } finally {
                response.release();
            }
        } finally {
            client.dispose();
        }
    }
}
~~~

The example uses <code>String.repeat</code>, available since Java 11. If using Java 8, you can build the string with <code>StringBuilder</code>. The code snippets are standalone demo programs for running server and client separately; in a real application, manage server lifecycle via Spring's lifecycle or a transport-management component.

On both sides, <code>maxInboundPayloadSize</code> is set to 16 MiB to limit the payload size after reassembly. This value is slightly larger than the default maximum frame of 16,777,215 bytes, satisfying RSocket Java's constraint with the default transport. When changing transports or <code>maxFrameLength</code>, recalculate this limit.

## 5. Practicing Large Payload Testing

Follow these steps:

1. Start the server on TCP port 7000.
2. Enable frame logging on both client and server.
3. Send a small payload, e.g., 1 KB, to observe normal requests and responses.
4. Send an approximately 2 MB payload as in the example above.
5. Compare the number of logged frames across the two runs.
6. Verify the handler receives the complete content and the client receives the exact number of response bytes.
7. Change the MTU to 64 KB and re-run to compare fragment counts.

Expected results:

| Experiment | Observation |
| --- | --- |
| Payload smaller than MTU | Request/response usually needs only one frame per message. |
| Payload larger than MTU | One message is transmitted across multiple fragments; intermediate fragments have FOLLOWS. |
| Decreased MTU | Fragment count increases because each frame carries less data. |
| Increased MTU | Fragment count decreases, though each frame is larger. |
| Payload exceeding <code>maxInboundPayloadSize</code> | Receiver cannot reassemble a message exceeding the limit; exact error depends on implementation and transport. |

Do not expect the fragment count to equal exactly <code>payloadBytes / mtu</code>. Each frame also contains headers, stream ID, flags, metadata length, and other fields. Metadata is also counted in the data to be transmitted. Use actual frame logs to observe counts and sizes.

## 6. Observing Frames with FrameLogger

RSocket Java includes the <code>io.rsocket.FrameLogger</code> logger to print frames for debugging. In a Spring Boot application, DEBUG logging can be enabled in <code>application.yml</code>:

~~~yaml
logging:
  level:
    io.rsocket.FrameLogger: DEBUG
~~~

When sending a large payload, illustrative logs may look like:

~~~text
sending ->
Frame => Stream ID: 1 Type: REQUEST_RESPONSE Flags: FOLLOWS Length: ...

sending ->
Frame => Stream ID: 1 Type: PAYLOAD Flags: FOLLOWS Length: ...

sending ->
Frame => Stream ID: 1 Type: PAYLOAD Flags: ... Length: ...

receiving ->
Frame => Stream ID: 1 Type: NEXT_COMPLETE Flags: ... Length: ...
~~~

Exact flag names and formatting depend on the RSocket Java version. Look for the following indicators:

- <code>Stream ID</code>: all fragments of the same interaction share the same stream ID.
- <code>Type</code>: the first request retains REQUEST_RESPONSE, REQUEST_FNF, REQUEST_STREAM, or REQUEST_CHANNEL; subsequent fragments are PAYLOAD.
- <code>FOLLOWS</code>: set when more fragments follow and absent on the final fragment.
- <code>Length</code>: frame length, useful for comparing against the configured MTU.
- <code>NEXT</code> and <code>COMPLETE</code>: PAYLOAD flags reflecting data emission and stream completion; they have different meanings from FOLLOWS.

FrameLogger observes frames at the RSocket layer, making it easier to count fragments than inspecting TCP packets alone. A single RSocket frame can be split into multiple TCP packets, or multiple frames can arrive in a single socket read. TCP packet boundaries are not synonymous with RSocket frame boundaries.

Do not enable logging of frames containing sensitive data in production. FrameLogger can print metadata and payload content; use only test data or mask sensitive information while debugging.

## 7. TCP and WebSocket When Observing Frames

Fragmentation is an RSocket mechanism, so it works across supported transports such as TCP and WebSocket. Frame encapsulation differs across transports:

| Transport | Frame encapsulation |
| --- | --- |
| TCP | RSocket uses a 3-byte frame-length prefix field to delimit frame boundaries on the byte stream. |
| WebSocket | Each RSocket frame is carried inside a WebSocket message; no extra RSocket frame-length prefix is needed because WebSocket preserves message boundaries. |

When observing TCP with Wireshark, follow the TCP stream and reassemble the byte stream before reasoning about frames. TCP segmentation, retransmissions, or coalescing can make packet counts differ from frame counts. If the connection uses TLS, RSocket content on the wire is encrypted; use FrameLogger in the application to inspect frames before or after the encrypted transport layer.

## 8. Fragmentation Does Not Replace Application-Layer Chunking

Fragmentation is a transparent protocol-layer mechanism. The receiver gathers all fragments before delivering one complete payload to the handler. Therefore, when sending a 500 MB file, the server still needs enough resources to reassemble the 500 MB payload before processing.

If data is very large or needs incremental processing, split the file into application-layer chunks. Each chunk is an independent message that can be saved, acknowledged, retried, or resumed from a received position.

Example chunk contract:

~~~java
public record FileChunk(
    String fileId,
    long sequence,
    boolean last,
    byte[] content,
    String checksum
) {}
~~~

A chunked upload/download protocol should include:

- <code>fileId</code> to identify the file or transfer session.
- <code>sequence</code> to determine chunk order.
- <code>last</code> or total chunk count to know when transfer completes.
- <code>checksum</code> to verify data.
- Acknowledgment, retry, and duplicate-chunk rejection policies.
- Chunk size limits and backpressure to throttle transfer rate.

Request-stream fits when the client sends one request and the server emits multiple chunks. Request-channel fits when the client and server need to exchange multiple chunks in both directions. With both models, demand still applies to application messages; a message may subsequently be fragmented at the protocol layer if it exceeds the MTU.

## 9. Impact on Backpressure and Resources

Fragmentation does not create additional demand credits. A response payload split into 10 frames still consumes only one <code>request(n)</code> credit. This is crucial when analyzing throughput: the number of frames on the wire is not the number of elements received by the Subscriber.

Fragmentation also does not make a message smaller after reassembly. The receiver needs buffers to hold fragments and assemble the complete payload. Therefore, control:

- Outbound MTU to limit transmitted frame size.
- <code>maxInboundPayloadSize</code> to limit payloads after reassembly.
- Concurrent streams and total volume of payloads currently being reassembled.
- Metadata and data sizes.
- Timeouts when sending or receiving large payloads.
- Memory and data copies created by serializers, decoders, or application code.

If enabling <code>PayloadDecoder.ZERO_COPY</code> to reduce copying, the application must properly manage lifecycle and release of Payloads. The default decoder may create independent copies; choosing zero-copy requires a solid understanding of ByteBuf reference counting.

## 10. Testing and Error Handling

Test sizes, contents, and edge cases:

| Scenario | Expected outcome to verify |
| --- | --- |
| Payload smaller than MTU | No fragment sequence needed. |
| Payload larger than MTU | Receiver reassembles and handler receives exactly one complete payload. |
| Metadata larger than one fragment | All metadata is transmitted before data. |
| Large request and large response | Both client and server have outbound fragmentation configured. |
| Payload exceeding inbound limit | Receiver rejects or terminates interaction per implementation; no unbounded allocation. |
| Cancelling mid-fragment sequence | Sender stops fragment sequence per CANCEL mechanism if interaction permits. |
| Multiple streams sending large payloads | Streams are reassembled independently without mixing data. |
| TCP and WebSocket | Both receive the complete payload despite differing transport encapsulation. |

When testing content, compare checksums or hashes of sent and received data rather than only checking byte counts. Two payloads of the same size can still contain different data.

Some common errors:

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Large payload fails before reaching handler | Fragmentation not enabled or frame exceeds limit. | Configure <code>fragment(mtu)</code> on sender and check transport max frame. |
| Large request succeeds but large response fails | Fragmentation only configured on client. | Configure outbound MTU on server. |
| Small frames yet reassembly still fails | <code>maxInboundPayloadSize</code> is smaller than complete payload. | Increase limit in a controlled way and ensure it is not smaller than <code>Transport.maxFrameLength()</code>. |
| Handler invoked with incomplete content | Broken fragment sequence, transport error, or implementation bug. | Check stream ID, FOLLOWS, logs on both sides, and checksums. |
| Memory spikes during multiple concurrent uploads | Each stream holds reassembled payload in memory. | Lower payload limits, limit concurrency, or switch to application chunking. |
| Frame count mismatches element count | One message was split into multiple frames. | Distinguish frame count from logical PAYLOAD count and demand credits. |

## 11. Practice Checklist

- [ ] Configure <code>fragment(mtu)</code> on every side that may send large payloads.
- [ ] Set <code>maxInboundPayloadSize</code> matching expected message sizes and transport limits.
- [ ] Run a test with a small payload to capture baseline frame logs.
- [ ] Run a test with a payload larger than MTU and confirm FOLLOWS appears.
- [ ] Verify the final fragment no longer has FOLLOWS.
- [ ] Confirm server/client receives complete content using byte length and checksum.
- [ ] Test large metadata and metadata-before-data ordering.
- [ ] Test payloads exceeding inbound limits and multiple concurrent streams.
- [ ] Disable FrameLogger after debugging and avoid logging sensitive payloads.
- [ ] Use application-layer chunking for oversized files or streams requiring incremental processing.

## 12. Takeaways

- RSocket fragmentation splits a large request or PAYLOAD into multiple small frames; the receiver reassembles them before delivering the payload to the application.
- FOLLOWS indicates more fragments follow; the initial request retains the REQUEST frame type, while subsequent fragments use PAYLOAD.
- Metadata must be completely transmitted before data.
- A fragmented payload remains a single message and consumes one demand credit.
- <code>RSocketConnector.fragment(mtu)</code> and <code>RSocketServer.fragment(mtu)</code> configure outbound fragmentation; <code>maxInboundPayloadSize</code> caps post-reassembly payloads.
- FrameLogger with the <code>io.rsocket.FrameLogger</code> logger at DEBUG helps observe stream ID, frame types, flags, and sizes.
- A TCP packet is not synonymous with an RSocket frame; inspect at the appropriate protocol layer.
- Fragmentation does not turn a massive file into an incrementally processed stream. For large data requiring retries, resumption, or incremental processing, design application-level chunking.

## References

- [RSocket Protocol — Fragmentation and Reassembly](https://rsocket.io/about/protocol/#fragmentation-and-reassembly)
- [RSocketConnector API — RSocket Java 1.1.5](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketConnector.html)
- [RSocketServer API — RSocket Java 1.1.5](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketServer.html)
- [RSocket Java — Debugging and FrameLogger](https://github.com/rsocket/rsocket-java#debugging)
