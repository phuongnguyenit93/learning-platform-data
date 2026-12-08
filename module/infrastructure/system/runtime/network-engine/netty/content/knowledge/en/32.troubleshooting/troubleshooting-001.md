# Isolating Errors Across DNS, TCP, TLS, Codec, and Business Logic

When a Netty client fails to connect or sends a request without receiving a response, the root cause may lie in different layers. DNS may fail to resolve the hostname; TCP may fail to establish a connection; TLS may reject the certificate; the codec may assemble frames incorrectly; or the message may reach the handler but be rejected by business logic or wait too long for a downstream service.

These layers operate sequentially. Therefore, an effective diagnostic approach is to find **the first step that does not complete**, based on evidence at each boundary. An error message at an upper layer is sometimes merely a consequence of a failure at a lower layer. For example, a codec reporting missing data may be caused by the peer closing the connection mid-frame; a business request timing out may be due to a blocked event loop; a TLS error may actually be the client connecting to a plaintext port by mistake.

## 1. Viewing a Request as a Chain of Steps

A TCP connection with TLS typically goes through the following chain:

~~~mermaid
flowchart TD
    A["Hostname and port"] --> B{"DNS resolved?"}
    B -- "No" --> BD["Check DNS, resolver, network, and name config"]
    B -- "Yes" --> C{"TCP connect succeeded?"}
    C -- "No" --> CD["Check listener, firewall, route, and timeout"]
    C -- "Yes" --> D{"TLS handshake succeeded?"}
    D -- "No" --> DD["Check certificate, hostname, SNI, protocol, and mTLS"]
    D -- "Yes" --> E{"Frame and message decoded correctly?"}
    E -- "No" --> ED["Check framing, codec, pipeline order, and ByteBuf"]
    E -- "Yes" --> F{"Business handler finished processing?"}
    F -- "No" --> FD["Check validation, auth, state, and dependencies"]
    F -- "Yes" --> G["Track response encoding and writing data to the socket"]
~~~

Not every application uses TLS or a DNS hostname. For direct IP connections, you can skip the DNS step; for plaintext protocols, skip TLS. Adjust the chain according to your actual configuration.

Netty milestones to distinguish:

| Milestone | Evidence | What that milestone confirms |
|---|---|---|
| Resolution complete | Resolved IP address present or resolver future succeeded | The hostname has been mapped to an address |
| Connect future succeeded, channelActive invoked | Channel is connected | TCP is established; does not yet confirm TLS or business logic |
| SslHandler.handshakeFuture() succeeded | TLS handshake complete | Both ends have negotiated TLS according to the current configuration |
| Decoder produced a message | Valid message object present | Framing and codec have processed the incoming data |
| Business handler completed | Log or metric correlated by request ID | Application logic has processed the request up to a defined milestone |
| Write future succeeded | Write operation future succeeded | Netty has handled the write operation; does not prove the peer received or processed the message |

The last point is crucial: `writeAndFlush()` completing does not mean the server processed the request. To confirm an end-to-end result, the protocol needs a response, an acknowledgement, or a corresponding business signal.

## 2. Collecting Evidence Before Changing Configuration

For each attempt, record the timestamp and enough details to correlate logs belonging to the same connection:

- Original target address, hostname, port, and the IPs returned by the resolver.
- Local and remote addresses of the channel, channel ID, and active/inactive state.
- Timestamps for starting resolve, connect, TLS handshake, sending the request, and receiving the response.
- Request ID or correlation ID; message type and message size.
- Handler names in the pipeline, full exception along with the cause chain.
- Application, Netty, and JDK versions, TLS configuration, and runtime environment such as host machine, container, or pod.

Log the exception with its full stack trace rather than only `cause.getMessage()`. An outer wrapper exception can mask the root cause. At the same time, avoid logging tokens, passwords, private keys, session cookies, or payloads containing personal data. Usually only the request ID, message type, size, result code, and a few permitted fields are needed in logs.

Separate timeouts by phase:

| Timeout | What is being measured? | Example causes |
|---|---|---|
| DNS | Name resolution duration | Unresponsive resolver, misconfigured DNS |
| TCP connect | TCP handshake duration | Server not listening on port, firewall dropping packets |
| TLS handshake | TLS negotiation duration | Unresponsive peer, certificate validation failure |
| Request/response | Processing duration of a single request | Slow handler, full queue, hanging dependency |
| Idle/read | Duration with no data per connection policy | Peer disconnected, application keepalive not working |

Netty's `CONNECT_TIMEOUT_MILLIS` bounds the TCP connection establishment phase. It is not an overall timeout for DNS, TLS, and business processing. Configure and observe each time interval separately to avoid drawing wrong conclusions from a single combined timeout number.

## 3. Isolating DNS

### Symptoms

Common errors include `UnknownHostException`, `UnresolvedAddressException`, resolver errors, or timeouts during DNS queries. If connecting by IP succeeds while connecting by hostname fails, DNS is a strong suspect. However, connecting by IP can alter SNI and TLS hostname verification behavior, so this test only helps isolate DNS; it does not replace testing TLS with the real hostname.

### Checks

Run commands inside the exact environment where the application runs. Results on a developer workstation do not represent DNS inside a container or pod.

On Windows:

~~~powershell
Resolve-DnsName api.example.internal
Test-NetConnection api.example.internal -Port 8443
~~~

On Linux:

~~~bash
getent ahosts api.example.internal
dig +time=2 +tries=1 api.example.internal A
dig +time=2 +tries=1 api.example.internal AAAA
~~~

Verify the following points:

1. Are the hostname spelling, suffix, and search domain correct?
2. Is the resolver being used the DNS server intended for the current network?
3. Do the A and AAAA records point to appropriate addresses? An environment may have IPv4 reachability without an IPv6 route, or vice versa.
4. Are there differences between the host and container regarding `/etc/resolv.conf`, DNS policy, VPN, or split-horizon DNS?
5. Could a recently updated record still be cached by TTL in the resolver or in-process?
6. Does DNS return multiple addresses where only some are reachable?

If connecting to a specific IP works, compare that IP against the full resolution result. Do not use a hard-coded IP as a permanent fix: this bypasses load balancing, infrastructure changes, and failover mechanisms.

### DNS in a Netty Application

Distinguish between calling synchronous name-resolution APIs and the resolver Netty uses. Do not call potentially blocking operations like `InetAddress.getByName()` directly on the event loop. If asynchronous DNS resolution and resolver control are needed, configure `DnsAddressResolverGroup` from the `netty-resolver-dns` module via `Bootstrap.resolver(...)`. Configuration must match the Netty version, DNS servers, and network policy of the environment.

When logging connect failures, record both the original hostname and the root exception. A failed connect future may fail during the resolution phase or during the TCP socket open phase; logging only "connect failed" is insufficient to distinguish the two cases.

## 4. Isolating TCP

### Distinguishing Error Types

| Symptom | Common meaning | Direction to check |
|---|---|---|
| Connection refused | Destination is reachable, but no matching listener exists or the target actively rejects | Whether the server bound to the right IP/port; whether the service is listening yet |
| Connect timeout | No handshake response received within the deadline | Firewall, security group, route, NAT, overloaded server, or dropped packets |
| NoRouteToHostException | OS cannot find a route or receives an unreachable signal | Route, subnet, gateway, network policy |
| Connection reset | Connection reset by peer or intermediary device | Server closed socket, proxy/load balancer, protocol mismatch |
| Connects then closes immediately | TCP established, then peer closed afterward | TLS, protocol, server policy, idle timeout, or application error |

These messages are clues, not absolute proof. A firewall can return RST or silently drop packets; a proxy can also generate errors identical to server errors.

### Checking from Client to Server

On Windows:

~~~powershell
Test-NetConnection 10.20.30.40 -Port 8443 -InformationLevel Detailed
~~~

On Linux:

~~~bash
nc -vz -w 3 10.20.30.40 8443
ip route get 10.20.30.40
~~~

On the server side, verify the process is listening on the right address and port. For example on Linux:

~~~bash
ss -lntp
~~~

A service bound only to `127.0.0.1` will not accept connections from other machines over network interfaces. Also verify the actual port after configuration is loaded, host firewall, network policy, security group, load balancer, and NAT.

If you have network observation privileges, packet capture helps determine whether the SYN packet leaves the client, whether the server replies with SYN-ACK or RST, and when the connection is reset. Use a narrow filter by IP and port to avoid capturing unrelated traffic.

### Reading State in Netty

`Bootstrap.connect(...)` returns a `ChannelFuture`. Only when the future succeeds can you conclude that TCP connect has completed:

~~~java
bootstrap
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
    .connect(host, port)
    .addListener((ChannelFutureListener) future -> {
        if (future.isSuccess()) {
            log.info("TCP connected: channel={}, remote={}",
                future.channel().id().asShortText(),
                future.channel().remoteAddress());
        } else {
            log.warn("TCP connect failed: host={}, port={}",
                host, port, future.cause());
        }
    });
~~~

The snippet above only illustrates the timeout and logging the TCP result. If separate timeouts are needed for DNS, TLS, or requests, measure and handle them at their respective phases. Do not call `future.sync()` or `await()` on the event loop, because synchronous waiting can block the very thread needed to process I/O.

`SO_KEEPALIVE` can help the OS detect certain dead TCP connections over long periods, but it cannot fix wrong DNS, firewall blocks, a non-listening server, or a hung business request. TCP keepalive also differs from application-layer heartbeats.

## 5. Isolating TLS

If TCP connect succeeds but the channel closes during the handshake, check TLS. Common symptoms are `SSLHandshakeException`, `SSLException`, certificate validation errors, or `NotSslRecordException`.

`NotSslRecordException` usually suggests that the received data is not a valid TLS record: the client may be connecting to a plaintext port by mistake, the server may be running a different protocol, or the two ends have inconsistent TLS configurations. Do not rush to change the truststore before confirming the right endpoint and protocol.

### Points to Check

- Is the certificate still valid, is the certificate chain complete, and is the root CA in the truststore used by the application?
- Does the hostname the client connects to match the certificate's SAN? Connecting by IP requires a certificate with a matching IP SAN if hostname verification policy is enabled.
- Is SNI sending the correct hostname when the server uses virtual hosting?
- Do both ends share a common TLS protocol version and cipher suite?
- Does the server require mutual TLS (mTLS)? If so, has the client loaded the right certificate and private key?
- Is the system clock skewed, causing a valid certificate to be treated as not yet valid or expired?
- Is a proxy or load balancer terminating TLS along the path? The certificate to inspect is the one at the actual TLS termination point.

You can inspect a TLS endpoint using OpenSSL:

~~~bash
openssl s_client -connect api.example.internal:8443 \
  -servername api.example.internal -showcerts
~~~

This command lets you observe the handshake, SNI, and the certificates sent by the server. To verify the hostname and validate the chain, use verification options appropriate for your OpenSSL version and environment CA bundle, such as `-verify_return_error` and `-verify_hostname`. For mTLS, provide a client certificate and key according to permitted testing configuration.

### Checking SslHandler and Pipeline Order

For TLS connections, `SslHandler` must precede frame decoders and business codecs in the inbound direction so that data is TLS-decrypted before being parsed into frames. You can track the handshake future separately:

~~~java
SslHandler sslHandler =
    sslContext.newHandler(channel.alloc(), host, port);

channel.pipeline().addLast("tls", sslHandler);
sslHandler.handshakeFuture().addListener(future -> {
    if (future.isSuccess()) {
        log.info("TLS handshake completed: channel={}",
            channel.id().asShortText());
    } else {
        log.warn("TLS handshake failed: channel={}",
            channel.id().asShortText(), future.cause());
    }
});
~~~

This snippet assumes `sslContext`, `host`, `port`, and `channel` are prepared during pipeline initialization. Register the handler before the channel begins exchanging application data. On the client, configure hostname verification according to security policy; successful encryption alone does not prove the server matches the expected hostname. Never disable certificate or hostname verification to "quickly fix" an error in production.

## 6. Isolating Framing and Codec

TCP provides a byte stream. A single `channelRead` invocation does not correspond to a single application message: one message can arrive across multiple reads, and multiple messages can arrive within the same read. Therefore, decoders must handle framing before decoding message structure.

### Checking Framing

For protocols using a length field at the start of a frame, verify:

1. Are the position and size of the length field correct?
2. Does length represent the payload byte count or the total frame size?
3. Is the length field itself included in the value or not?
4. Is the byte order big-endian or little-endian?
5. Is the maximum length value bounded to protect against oversized frames?
6. Does the decoder handle cases where the header or payload arrives only partially?

For example, if the first four bytes are the payload length, the frame decoder can be configured as follows:

~~~java
pipeline.addLast("frameDecoder",
    new LengthFieldBasedFrameDecoder(
        1_048_576, // maximum frame size
        0,         // offset of the length field
        4,         // width of the length field
        0,         // length does not include extra header bytes
        4          // strip the four header bytes from the output frame
    ));
~~~

This example assumes the length field is the payload byte count, excluding the four header bytes. If the protocol defines length as including the header, `lengthAdjustment` must be adjusted accordingly. Decoder configuration must derive directly from the actual wire format specification.

### Checking Pipeline Order

Inbound events flow from the head of the pipeline to the tail. Outbound events flow in the opposite direction, from tail to head. For a TLS protocol with a length field, decoder, and encoder, a pipeline typically looks like:

~~~java
pipeline.addLast("tls", sslHandler);
pipeline.addLast("frameDecoder", frameDecoder);
pipeline.addLast("messageDecoder", messageDecoder);
pipeline.addLast("messageEncoder", messageEncoder);
pipeline.addLast("business", businessHandler);
~~~

Inbound, data is decrypted by TLS, split into frames, decoded into messages, and passed to the business handler. When the business handler calls `write` on its context, outbound data travels backward through the encoder and then TLS before hitting the socket. If you change handler positions, trace both directions; a pipeline might read properly yet write incorrectly, or vice versa.

### Checking ByteBuf and Memory Ownership

Codec errors often stem from reading at wrong indices or improper reference count management:

- Calling `readInt()` or `readBytes()` when insufficient data is available causes decoder errors; check `readableBytes()` before reading.
- Do not confuse `readerIndex`, `writerIndex`, and `capacity`. Only the region from `readerIndex` to `writerIndex` contains readable data.
- `ByteToMessageDecoder` manages cumulation to wait for subsequent data chunks. Do not assume an entire frame is present in a single `decode` call.
- When passing a `ByteBuf` across an ownership boundary, understand clearly which handler is responsible for releasing it. Decoders like `MessageToMessageDecoder` automatically release the input message after decoding; if retaining input data, call `retain` properly.
- Do not share a decoder holding per-channel state across multiple channels unless the handler is designed to be sharable.
- Check charset, byte order, protocol version, unknown enums, and optional fields.

Exceptions such as `CorruptedFrameException`, `TooLongFrameException`, or `DecoderException` help narrow down the cause, but also log the channel, decoder name, frame size, and processing offset. Avoid logging full payloads if data may contain secrets.

### Testing the Codec Independently

`EmbeddedChannel` lets you test decoders and encoders without opening a socket:

~~~java
EmbeddedChannel channel = new EmbeddedChannel(
    new LengthFieldBasedFrameDecoder(1_048_576, 0, 4, 0, 4),
    new MyMessageDecoder()
);

channel.writeInbound(Unpooled.wrappedBuffer(frameBytes));
MyMessage message = channel.readInbound();

// Assert message fields against the wire format.
channel.finishAndReleaseAll();
~~~

Tests should cover complete frames, partial headers, partial payloads, multiple coalesced frames, zero length, negative length if the representation allows, lengths exceeding limits, wrong protocol versions, and truncated frames on channel close. When tests return a `ByteBuf` or an object with dedicated ownership, release resources properly.

If `EmbeddedChannel` tests pass while real connections fail, inspect TLS, transport, the actual pipeline, and configuration differences between tests and runtime.

## 7. Isolating Business Handlers

Once the decoder produces structurally valid messages, the error may lie in the application. Place logs or metrics at boundaries:

1. Message produced by the decoder.
2. Handler receives the message and identifies the request ID.
3. Authentication, authorization, and validation complete.
4. Request is forwarded to a service or dependency.
5. Dependency returns a result or times out.
6. Handler builds the response and calls `write`.
7. Client receives the corresponding response.

If step 1 is logged but step 2 is not, review the pipeline, the message types accepted by the handler, and any exceptions occurring between the two handlers. If step 4 is logged but step 5 is not, check dependencies, queues, timeouts, and execution threads. If step 6 is logged but the client receives no response, continue inspecting the write future, channel state, closed connections, and response correlation logic by request ID.

A common cause is running blocking operations on the event loop, such as synchronous database queries, synchronous HTTP calls, file reads, or waiting on locks. One event loop serves many channels; a single blocked handler can slow down every channel attached to that loop. Measure handler execution duration and check event loop lag before increasing thread counts.

For blocking work, you can offload the handler to a `DefaultEventExecutorGroup` using the overload `pipeline.addLast(executorGroup, name, handler)`. Evaluate processing order, shared state access, and thread safety before offloading. Offloading neither speeds up dependencies nor replaces timeouts, queue limits, or backpressure.

Additional checks:

- Does the request match the schema version and message type supported by the server?
- Do authentication and authorization clearly distinguish credential errors, expired tokens, and missing permissions?
- Does the handler depend on per-channel state or message ordering?
- Are queues full, tasks rejected, or tasks processed more than once?
- Do dependencies have appropriate timeouts, retries, and concurrency limits?
- Could retries cause repeated side effects? If so, an idempotency key or deduplication mechanism is required.
- Does the response preserve the exact request ID so the client can correlate it with the original request?

Do not treat every client timeout as the server failing to process the request. The server may have completed business processing while the response was lost in transit or the client closed the channel before reading. For operations with side effects, design safe retries instead of resending unconditionally.

## 8. A Channel Lifecycle Observation Handler

A small observation handler can help identify when a channel became active, inactive, or encountered an exception:

~~~java
public final class ConnectionTraceHandler extends ChannelDuplexHandler {

    @Override
    public void channelActive(ChannelHandlerContext ctx) throws Exception {
        log.info("channel active: id={}, remote={}",
            ctx.channel().id().asShortText(),
            ctx.channel().remoteAddress());
        ctx.fireChannelActive();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        log.info("channel inactive: id={}, remote={}",
            ctx.channel().id().asShortText(),
            ctx.channel().remoteAddress());
        ctx.fireChannelInactive();
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        log.error("channel error: id={}, remote={}, pipeline={}",
            ctx.channel().id().asShortText(),
            ctx.channel().remoteAddress(),
            ctx.pipeline().names(),
            cause);
        ctx.close();
    }
}
~~~

This is an example of a policy that closes the channel on unhandled exceptions; applications should adjust it according to their protocol and recovery policy. Place the handler in an appropriate position so it observes the necessary events. Do not add numerous payload-logging handlers to production without evaluating overhead and sensitive data exposure.

## 9. Quick Triage Table

| First observation | Layer to check first | Next evidence |
|---|---|---|
| Hostname does not resolve to IP | DNS | Resolver result inside the exact container/pod, A/AAAA, DNS server |
| IP present but socket fails to open | TCP | Connect future, listener, firewall, route, packet capture |
| TCP active then closes during handshake | TLS or protocol | Handshake future, certificate, SNI, TLS/plaintext port |
| TLS succeeds but decoder reports error | Framing/codec | Byte stream, length field, byte order, pipeline, ByteBuf |
| Decoder produces message but request fails | Business logic | Validation, auth, state, dependencies, and exceptions in handler |
| Server finishes processing but client waits | Response path | Request ID, write future, channel state, timeout, and response decoder |
| Multiple channels slow down together | Event loop or shared resources | Event loop lag, blocking tasks, queues, CPU, GC, and dependencies |

## 10. Procedure for Troubleshooting a Real Incident

Follow this order so each test eliminates one group of causes:

1. **Capture a reproducible failure.** Record hostname, port, timestamp, request ID, full exception, and runtime environment.
2. **Verify DNS.** Resolve the hostname from the exact runtime; compare A/AAAA and check the resolver. Only test by IP to isolate DNS; keep the proper hostname when checking TLS.
3. **Verify TCP.** Check the server listener, probe the port from the client, and read the connect future. Distinguish refused, timeout, and unreachable.
4. **Verify TLS.** Observe the handshake future, check the certificate chain, SAN, SNI, protocol, and mTLS. Keep certificate/hostname verification enabled.
5. **Verify codec.** Check frame bytes against the specification, pipeline order, frame limits, and `ByteBuf` ownership; reproduce with `EmbeddedChannel`.
6. **Verify business logic.** Trace the request ID through validation, handler, dependencies, and response; measure duration at each segment.
7. **Check the return data path.** Trace the outbound encoder, TLS, write future, channel close, and client-side decoder.
8. **Change only one factor at a time.** Record before/after configurations and repeat the exact same test to know which change made the difference.

Once the root cause is found, add a test or metric at the exact boundary that failed. For example: a resolver test for internal hostnames, a handshake test with test certificates, an `EmbeddedChannel` test for fragmented frames, or a handler execution duration metric. That way, future incidents can be detected and isolated earlier.

## 11. Practices That Easily Skew Results

- Increasing timeouts immediately upon error without identifying which phase expired.
- Using a static IP to bypass DNS and forgetting to verify hostname, SNI, and certificate.
- Disabling TLS verification to make connections succeed, allowing the client to trust the wrong server.
- Assuming one `channelRead` equals one complete message.
- Ignoring `readerIndex`, `writerIndex`, or reference counts when modifying decoders.
- Logging entire payloads for debugging and inadvertently storing tokens or sensitive data.
- Calling blocking operations or awaiting futures on the event loop.
- Retrying requests with side effects without idempotency or deduplication.
- Treating a successful write future as proof that the server processed the request.

Good diagnostics link a symptom to a specific observable milestone. Once you know DNS resolved, TCP became active, TLS completed its handshake, the codec produced a message, and how far the handler got, the search space narrows dramatically. This approach also builds lasting logs, metrics, and tests for both Netty clients and servers.
