# Configuring Fragment Size and Accepted Payload Limits

## Lesson Objectives

An RSocket payload can be larger than the appropriate size for a single frame. RSocket supports splitting a payload into multiple fragments at the protocol layer and reassembling them on the receiving side. However, splitting frames does not mean payloads can be infinitely large: the receiving side still needs to limit the payload size after reassembly to protect memory and resources.

After this lesson, you will be able to:

- Distinguish between payload, RSocket frame, fragment, and transport packet.
- Explain how RSocket splits REQUEST/PAYLOAD frames using the Follows flag.
- Configure fragment size on the sending side.
- Configure inbound payload limits after reassembly on the receiving side.
- Coordinate configuration across client, server, and transport.
- Choose a fragment size based on payload characteristics and deployment environment.
- Test large payloads, large metadata, and limit-exceeded scenarios.

## What Are Payload, Frame, and Fragment?

An RSocket payload can contain two parts:

- **Data:** application data, such as JSON, protobuf, or binary content.
- **Metadata:** auxiliary information, such as route, MIME type, authentication info, or tracing.

RSocket wraps payloads into frames for transmission over the transport. A frame has a protocol header and the frame's payload section. If a request or payload exceeds the configured fragment threshold, the implementation can split it into multiple smaller frames.

Distinguish four concepts:

| Concept | Meaning | Example |
|---|---|---|
| Payload | Data and metadata of a message at the RSocket layer | A report download request |
| RSocket frame | Protocol framing unit, consisting of header and frame content | REQUEST_RESPONSE or PAYLOAD |
| Fragment | A portion of a payload placed inside a frame for transmission | Fragment 1/4 of a large payload |
| Transport packet | Transmission unit at TCP, WebSocket, or network layer | TCP segment or WebSocket frame |

RSocket fragmentation splits data at the RSocket protocol layer. TCP can still split the byte stream into separate segments, and WebSocket has its own framing. An RSocket fragment is not synonymous with a TCP segment, WebSocket frame, or Ethernet MTU. Therefore, do not take the network card's MTU size and apply it directly to fragment configuration without measurement.

## Fragmentation and Reassembly Mechanism

When a REQUEST frame or PAYLOAD frame needs splitting, the first fragment carries the **Follows (F)** flag to indicate that more fragments follow. Subsequent fragments are sent with the exact same stream ID. The receiving side reassembles the parts into a complete payload before passing the payload to the application layer.

There are two main cases:

- **Fragmented REQUEST:** the first frame remains REQUEST_RESPONSE, REQUEST_FNF, REQUEST_STREAM, or REQUEST_CHANNEL. If more fragments exist, this frame enables Follows; subsequent parts are transmitted as PAYLOAD frames.
- **Fragmented PAYLOAD:** a payload being emitted on a stream is split into a sequence of PAYLOAD frames. The frames use the same stream ID and the Follows flag indicates whether more parts follow.

Metadata must be completely transmitted before Data in a fragment sequence. Therefore, large metadata can also occupy multiple fragments before the Data section begins.

Simple diagram:

~~~mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S->>R: REQUEST_* / PAYLOAD, Follows=1
    S->>R: PAYLOAD fragment 2, Follows=1
    S->>R: PAYLOAD fragment 3, Follows=0
    Note over R: Reassemble fragments
    R-->>R: Produce complete payload
    R->>R: Deliver payload to handler
~~~

From a Spring handler's perspective, the application usually receives one complete payload. The handler does not have to manually assemble individual fragments. This makes the API easier to use, but it also means the receiving side must retain data in memory until reassembly finishes.

An incomplete fragment sequence cannot be treated as a complete payload. If the sender aborts sending fragments, the stream is cancelled, or the transport disconnects mid-way, the implementation must handle the incomplete state according to the stream/connection lifecycle.

## Fragmentation Does Not Replace Flow Control

Fragmentation splits one large payload into smaller frames. Backpressure throttles the number of elements the receiver requests in a stream. The two mechanisms solve different problems.

For example, a request-stream emits 100 payloads, each 2 MB in size. Fragmentation can split each 2 MB payload into multiple small frames. Backpressure throttles how many 2 MB payloads the consumer wants to receive. If the consumer requests too many elements at once, total memory can still climb high even though individual frames are small.

Fragmentation also does not increase the number of requests or demand credits:

- A large request split into multiple frames is still a single new request.
- A payload split into multiple fragments does not consume an extra demand credit per fragment.
- Subsequent payloads on the same stream still follow the stream's flow control.

Consequently, the system still needs to limit concurrent streams, in-flight payloads, queues, and post-reassembly payload sizes.

## Two Important Settings in RSocket Java

RSocket Java provides two settings that must be distinguished:

| API | Applied side | Effect |
|---|---|---|
| fragment(mtu) | Sending side | Splits large frames into fragments not exceeding the configured threshold |
| maxInboundPayloadSize(bytes) | Receiving side | Limits the maximum payload size permitted for reassembly |

### fragment(mtu)

The `fragment(mtu)` method configures the fragment threshold for outgoing frames. For example, setting 64 KiB causes frames larger than this threshold to be split according to the implementation's fragmentation mechanism.

In RSocket Java 1.1.5, the passed MTU value must be at least 64 bytes. If fragmentation is not configured, a payload can be sent intact in a single frame up to the protocol's maximum frame limit of 16,777,215 bytes. Transports or intermediaries may impose lower limits.

The parameter name is MTU, but this is a fragment threshold at the RSocket implementation layer. Check the documentation for the library version and transport in use before choosing a value.

### maxInboundPayloadSize(bytes)

The `maxInboundPayloadSize(bytes)` method limits the payload size after reassembly on the receiving side. This is a critical safeguard when a peer sends large payloads.

In RSocket Java 1.1.5:

- The value must be at least 64 bytes.
- The value must be greater than or equal to the corresponding transport's `Transport.maxFrameLength()`.
- If not configured, a post-reassembly payload size limit is not enforced by this property.

Inbound limits do not automatically split payloads on the sending side. Conversely, fragment configuration on the sending side does not determine the maximum payload accepted by the receiving side. Both sides must coordinate these limits.

## Configuring the Client with RSocketConnector

The example below uses TCP and RSocket Java. The client splits outbound frames into fragments of roughly 64 KiB and accepts inbound payloads up to 16 MiB after reassembly.

~~~java
import io.rsocket.RSocket;
import io.rsocket.core.RSocketConnector;
import io.rsocket.transport.netty.client.TcpClientTransport;
import reactor.core.publisher.Mono;

class RSocketClientFactory {

    private static final int FRAGMENT_SIZE = 64 * 1024;
    private static final int MAX_INBOUND_PAYLOAD = 16 * 1024 * 1024;

    Mono<RSocket> connect() {
        return RSocketConnector.create()
            .fragment(FRAGMENT_SIZE)
            .maxInboundPayloadSize(MAX_INBOUND_PAYLOAD)
            .connect(TcpClientTransport.create("localhost", 7000));
    }
}
~~~

In the example:

- `fragment(FRAGMENT_SIZE)` applies to frames that the client sends to the server.
- `maxInboundPayloadSize(MAX_INBOUND_PAYLOAD)` limits payloads that the client receives from the server after reassembly.
- 16 MiB is one byte larger than the protocol maximum frame limit, though you must still verify that this value is not smaller than the actual `Transport.maxFrameLength()` of the configured transport.

If the server returns large payloads, client-side fragmentation does not cause the server to automatically split responses. The server must also have fragmentation configured for its outbound direction.

## Configuring the Server with RSocketServer

The server side has corresponding settings. This example illustrates the direct RSocket Java API; `SocketAcceptor` represents the application's request-handling acceptor.

~~~java
import io.rsocket.SocketAcceptor;
import io.rsocket.core.RSocketServer;
import io.rsocket.transport.netty.server.TcpServerTransport;

class RSocketServerFactory {

    private static final int FRAGMENT_SIZE = 64 * 1024;
    private static final int MAX_INBOUND_PAYLOAD = 16 * 1024 * 1024;

    void start(SocketAcceptor acceptor) {
        RSocketServer.create(acceptor)
            .fragment(FRAGMENT_SIZE)
            .maxInboundPayloadSize(MAX_INBOUND_PAYLOAD)
            .bind(TcpServerTransport.create("localhost", 7000))
            .subscribe();
    }
}
~~~

This configuration has two effects:

- The server splits outbound frames when responses or server-initiated requests exceed the fragment threshold.
- The server rejects inbound payloads exceeding the configured reassembly limit.

In a real application, manage the subscription or server close handle according to the application lifecycle, rather than calling `subscribe()` standalone without retaining a management handle.

## Integrating Configuration with Spring Boot

When creating a client with Spring `RSocketRequester`, you can configure `RSocketConnector` via the `rsocketConnector` callback. Example:

~~~java
import org.springframework.messaging.rsocket.RSocketRequester;

RSocketRequester requester = RSocketRequester.builder()
    .rsocketConnector(connector -> connector
        .fragment(64 * 1024)
        .maxInboundPayloadSize(16 * 1024 * 1024)
    )
    .tcp("localhost", 7000);
~~~

The callback allows customizing the underlying connector. Exact settings may vary across versions of Spring Framework and RSocket Java.

On the server side, if the application uses Spring Boot auto-configuration, wire the fragmentation and inbound limit configuration into the API or customizer supported by the Spring/RSocket version in use. Do not copy a property name from another version without verifying that the property exists. When precise control is needed, configure the underlying `RSocketServer` using the corresponding API.

It is important to configure both directions:

| Component | Outbound fragmentation | Inbound payload cap |
|---|---|---|
| Client | Splits requests and payloads sent by client | Caps responses/payloads returned by server |
| Server | Splits responses and payloads sent by server | Caps requests/payloads sent by client |

If only the client configures fragmentation while the server does not, large client requests can be split, but large server responses can still exceed frame or intermediary limits. Conversely, a client-side inbound limit does not protect the server's memory.

## Choosing an Appropriate Fragment Size

There is no single optimal value for every system. Fragment size should be chosen based on:

- Actual payload sizes and the distribution of small vs. large payloads.
- Frame limits of the transport, proxies, gateways, and deployment environment.
- Number of concurrently active streams.
- Network latency and frame processing overhead.
- CPU, memory, and buffer utilization.
- Frequency of large payloads and latency sensitivity.

Some values that can serve as starting points for experimentation:

| Fragment size | Characteristics |
|---|---|
| 16 KiB | Smaller frames, more fragments; may increase overhead |
| 32 KiB | Balanced starting point for benchmarking |
| 64 KiB | Fewer fragments for large payloads, larger individual frames |
| 256 KiB | May reduce frame count but requires checking transport and buffer limits |

These values are benchmark examples, not fixed recommendations. Small fragments increase frame count, headers, and reassembly work. Large fragments reduce frame count but require larger buffers and may not fit within proxy or transport limits.

Measure on both TCP and WebSocket if the system supports both transports. The same fragment size can yield different results when traversing different proxies or gateways.

## Choosing an Inbound Payload Limit

The inbound limit must be large enough for the largest valid payload the application needs to receive, while still protecting the system against oversized payloads.

For example, if business logic only needs to send documents up to 8 MiB, set the inbound limit with a reasonable headroom above that. Do not set a 16 MiB limit merely because it appears in an example if the application does not require payloads that large.

When choosing the limit, account for:

- Serialized data may be larger than the in-memory object.
- Metadata also occupies space in frames and payloads.
- A reassembled payload may need additional memory for buffers and deserialized objects.
- Multiple large payloads may be reassembled concurrently across different streams.
- A payload may be copied during decoding depending on the `PayloadDecoder` and implementation.

For example, a 16 MiB limit per payload does not mean the entire server uses at most 16 MiB. If 50 streams concurrently reassemble payloads near the limit, memory demand can be far greater. Pair the inbound cap with concurrency limits, stream limits, queues, and application memory budgets.

## When a Payload Exceeds the Limit

If the post-reassembly payload exceeds `maxInboundPayloadSize`, the receiver cannot accept that payload under its configuration. Depending on the implementation and version, the stream may terminate with an error and be recorded via error handlers or protocol logs.

Do not solve this by raising the limit indefinitely. Consider:

- Can data size be reduced by sending only the necessary fields?
- Can a binary format or more compact serialization be used?
- Can large content be offloaded to object storage and only a URI/ID sent over RSocket?
- Can data be split into multiple application messages with sequence numbers?
- Can request-stream be used to send parts of the data in a controlled manner?

RSocket-layer fragmentation still reassembles a complete payload before the handler receives it. If the goal is to process large files incrementally without holding the entire file in memory, design application-level chunking or a stream of multiple small payloads. In that case, add sequence numbers, checksums, total size, a resumption mechanism, and policies for duplicate or missing chunks.

## Example Application-Level Chunking Design

Suppose a client needs to send a 200 MiB file. Sending the entire file as a single payload and relying on fragmentation forces the receiver to reassemble a massive payload. An alternative is splitting the file into application-level chunks.

~~~java
record FileChunk(
    String uploadId,
    int sequence,
    boolean last,
    byte[] content,
    String checksum
) {}
~~~

The client can emit chunks over a request-stream or request-channel:

~~~java
Flux<FileChunk> chunks = fileChunkSource
    .map(chunk -> new FileChunk(
        uploadId,
        chunk.sequence(),
        chunk.last(),
        chunk.bytes(),
        chunk.sha256()
    ));

Mono<UploadResult> result = requester
    .route("files.upload")
    .data(chunks)
    .retrieveMono(UploadResult.class);
~~~

This is an outline of an application contract; the choice of interaction type and handler signature must match the system's upload model. Each chunk remains a separate RSocket payload and can still undergo fragmentation if a chunk is too large.

The server must validate the checksum, chunk order, `uploadId`, per-chunk size limit, and total file size. For large data, write each chunk to durable storage instead of keeping everything in RAM. When a client reconnects, sequence numbers or upload state help determine which parts have already been saved.

## Metadata Also Needs Limits

Metadata can contain routes, authentication, tracing, and other routing information. Large metadata can push a payload over the limit even when the Data section is small.

Some principles:

- Include only necessary information in metadata.
- Do not put entire business objects into metadata.
- Limit the length of routes, tokens, and metadata fields per the contract.
- Avoid repeating large metadata on every payload in a stream if connection-level metadata or another suitable design can be used.
- Do not log tokens, credentials, or sensitive metadata.

Per RSocket's fragmentation rules, metadata is completely transmitted before Data in a fragment sequence. Therefore, large metadata can increase the number of fragments before Data transmission even begins.

## Testing Fragment and Payload Sizes

Test in both directions and over actual transports:

1. Payload smaller than fragment size: verify normal transmission.
2. Payload larger than fragment size: verify the receiver obtains the complete payload.
3. Payload near the inbound limit: verify it is accepted.
4. Payload exceeding the inbound limit: verify it is rejected and the error is observed.
5. Large metadata with small Data.
6. Large Data with small metadata.
7. Combined Data and Metadata near the inbound threshold.
8. Client sends large request and server sends large response.
9. Multiple concurrent streams sending large payloads to measure memory and latency.
10. Cancelling a stream while a fragment sequence is incomplete.
11. TCP and WebSocket through proxies/gateways if the deployment environment uses them.

Do not test only a single large payload. A system might run fine with one 10 MiB stream yet fail when dozens of streams reassemble 10 MiB payloads concurrently.

Also verify the actual payload after serialization. The Java object size before serialization is not the final byte size transmitted on the wire.

## Observability and Operational Safeguards

Useful metrics and information to monitor:

- Inbound and outbound payload sizes by route.
- Number of payloads rejected for exceeding limits.
- Decode or reassembly errors.
- Number of concurrent streams processing large payloads.
- Heap/direct buffer memory and GC pressure.
- Latency from request dispatch until the handler receives the complete payload.
- Rates of timeouts, cancellations, and transport errors when transmitting large payloads.

Inbound payload limits are part of resource-exhaustion defense. Combine them with early authentication, per-client/tenant quotas, concurrency limits, timeouts, and bounded queues. Never allow an untrusted client to open many streams and concurrently send payloads near the limit across all streams.

If using `PayloadDecoder.ZERO_COPY`, follow the implementation's payload management and release rules. Zero-copy can reduce memory copies, but makes buffer ownership more critical. With the default decoder, the library may copy Data and Metadata; this is simpler, though it can increase memory overhead.

## Configuration Checklist

Before deploying, answer:

1. What is the largest valid payload in bytes after serialization for each route?
2. How large can metadata get?
3. What is the outbound fragment size and what measurements is it based on?
4. What is the actual `Transport.maxFrameLength()`?
5. Is `maxInboundPayloadSize` greater than or equal to the transport's frame limit?
6. Have client and server both configured fragmentation for both directions?
7. Do client and server each have their own inbound payload cap?
8. How many concurrent streams can reassemble large payloads?
9. Should large payloads be switched to application-level chunking?
10. Have limit-exceeded cases been tested and is memory monitored?

Fragmentation allows a large payload to be transmitted across smaller RSocket frames, while `maxInboundPayloadSize` controls the complete payload accepted by the receiver. By coordinating both settings on client and server, limiting concurrency, and testing with realistic data sizes, the system can handle large payloads while keeping memory and load under control.

## References

- [RSocket Protocol: Fragmentation and Reassembly](https://rsocket.io/about/protocol/#fragmentation-and-reassembly)
- [RSocket Java 1.1.5: RSocketConnector](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketConnector.html)
- [RSocket Java 1.1.5: RSocketServer](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketServer.html)
- [Spring Framework: RSocketRequester](https://docs.spring.io/spring-framework/reference/rsocket.html)
