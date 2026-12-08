# Testing TLS, HTTP/2, and WebSocket Against Target Protocols

A Netty application can start up cleanly, accept TCP connections, and still misbehave at subtle protocol boundaries: TLS fails to verify the right server, ALPN picks the wrong protocol, HTTP/2 mixes data across streams, or WebSocket accepts an invalid handshake. Therefore, network testing must verify behavior at every layer the application commits to supporting.

This lesson explains how to build test suites for TLS, HTTP/2, and WebSocket in Netty. The focus is choosing the right test level, establishing repeatable local connections, verifying both happy paths and protocol errors, and safely managing asynchronous resources.

## 1. Identifying the layers to test

A secure connection can traverse these layers:

1. TCP establishes the connection between client and server.
2. TLS authenticates peer identity and negotiates protocol versions and cipher suites.
3. ALPN selects the application protocol running over TLS, such as HTTP/2 (**h2**) or HTTP/1.1 (**http/1.1**).
4. The application protocol handles HTTP/2 connections and streams, or HTTP/1.1 Upgrade to establish WebSocket.
5. Application handlers process requests, frames, data, errors, and connection teardown.

Each layer has its own contract. A test verifying only that a client can connect to the server port does not prove that the TLS certificate is valid, HTTP/2 was negotiated, or WebSocket finished its handshake.

### 1.1 Three levels of testing

| Level | Tooling and scope | Best suited to verify |
|---|---|---|
| Handler unit test | **EmbeddedChannel**, simulated frames or messages | Message processing rules, header validation, state transitions, error responses, and message release |
| Local integration test | **ServerBootstrap**, **Bootstrap**, NIO loopback, and dynamic ports | TCP, TLS handshake, ALPN, HTTP/2 streams, WebSocket Upgrade, timeouts, and connection close |
| Interoperability test | Independent client/server or compatibility environment | Interoperability with external libraries, proxies, load balancers, and real TLS configs |

`EmbeddedChannel` is valuable because it needs no sockets and tests handlers deterministically. However, it does not replace a real TLS connection: TLS handshakes, certificate validation, hostname verification, and ALPN depend on `SSLEngine`, cryptographic providers, and two connection endpoints. Those behaviors require loopback integration tests.

A practical strategy is testing handler logic with `EmbeddedChannel`, then using a local Netty server to test the full protocol. Interoperability tests can run as a separate group since they tend to be slower and more environment-dependent.

## 2. Preparing test fixtures and environments

### 2.1 Using dynamic ports and loopback addresses

Do not hardcode a fixed TCP port per test. Bind the server to port 0, then retrieve the OS-assigned port from `serverChannel.localAddress()`. Have the client connect to `127.0.0.1` or `localhost` matching the SAN of the test certificate.

Server startup example:

~~~java
ServerBootstrap serverBootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(serverChannelInitializer);

Channel serverChannel = serverBootstrap
    .bind(new InetSocketAddress("127.0.0.1", 0))
    .sync()
    .channel();

int port = ((InetSocketAddress) serverChannel.localAddress()).getPort();
~~~

This snippet illustrates obtaining a dynamic port; `bossGroup`, `workerGroup`, and `serverChannelInitializer` are created per test fixture. Dynamic ports reduce conflicts during parallel test runs and avoid developer-machine state dependencies.

### 2.2 Preparing dedicated test certificates

Generate a test CA and a server certificate signed by that CA. The server certificate should include Subject Alternative Names (SANs) matching the hostname the client connects to—such as `DNS:localhost` and, if needed, `IP:127.0.0.1`. Store the CA, certificate chain, and private key in `src/test/resources` or generate them inside the fixture.

Never use a trust-all trust manager for positive TLS tests. Doing so bypasses the exact verification the test is meant to protect. You may use self-signed certificates in certain tests, provided the client explicitly trusts that test certificate or CA.

Keep test private keys strictly within test scope; never use production certificates or keys. If testing mutual TLS (mTLS), generate a client certificate as well and configure the server to require client authentication.

### 2.3 Choosing consistent providers and configurations

TLS and ALPN depend on the Netty version, JDK, and SSL provider. Pick a project-supported combination, then run integration tests on that exact combination in CI. If using the JDK provider, ensure the JDK supports ALPN; if using a native provider, ensure the matching native library is present in the test environment.

Avoid locking a single fixed result across every provider if the project actively supports multiple providers. Instead, test the set of TLS versions and application protocols permitted by each environment's configuration.

## 3. Testing TLS and ALPN

TLS must be tested as a negotiation between two endpoints. Key assertions include:

- The handshake completes within the configured deadline.
- The client trusts the server's certificate chain.
- The hostname the client connects to matches a SAN on the certificate.
- The TLS version and cipher suite belong to the allowed policy.
- If using ALPN, the selected protocol matches client and server capabilities.
- When a certificate is untrusted, the hostname mismatches, or no common ALPN protocol exists, the connection fails per policy.

### 3.1 Building SslContext for server and client

The example below uses pre-generated server certificate, private key, and test CA files:

~~~java
ApplicationProtocolConfig alpn = new ApplicationProtocolConfig(
    ApplicationProtocolConfig.Protocol.ALPN,
    ApplicationProtocolConfig.SelectorFailureBehavior.NO_ADVERTISE,
    ApplicationProtocolConfig.SelectedListenerFailureBehavior.ACCEPT,
    ApplicationProtocolNames.HTTP_2,
    ApplicationProtocolNames.HTTP_1_1
);

SslContext serverTls = SslContextBuilder
    .forServer(serverCertificateFile, serverPrivateKeyFile)
    .protocols("TLSv1.3", "TLSv1.2")
    .applicationProtocolConfig(alpn)
    .build();

SslContext clientTls = SslContextBuilder
    .forClient()
    .trustManager(testCaCertificateFile)
    .protocols("TLSv1.3", "TLSv1.2")
    .applicationProtocolConfig(alpn)
    .build();
~~~

`ApplicationProtocolConfig` declares the protocols the two sides can negotiate. The list in the example allows HTTP/2 and HTTP/1.1; the real server must select the matching pipeline after ALPN completes. If an endpoint supports only one protocol, the test configuration must reflect that contract.

When creating the client-side `SslHandler`, supply the target hostname and port. Enable endpoint identification to enforce hostname verification:

~~~java
SslHandler sslHandler = clientTls.newHandler(
    channel.alloc(),
    "localhost",
    port
);

SSLParameters parameters = sslHandler.engine().getSSLParameters();
parameters.setEndpointIdentificationAlgorithm("HTTPS");
sslHandler.engine().setSSLParameters(parameters);

channel.pipeline().addLast(sslHandler);
~~~

Passing the hostname to `newHandler` supplies peer info to the engine. Setting endpoint identification to the `HTTPS` algorithm requires the engine to verify the hostname according to HTTPS TLS certificate rules. Therefore, the test certificate must have a matching SAN.

### 3.2 Verifying the handshake and session details

In an integration test, after the client connects, retrieve `SslHandler` from the pipeline and await the handshake on the test thread:

~~~java
SslHandler ssl = clientChannel.pipeline().get(SslHandler.class);

assertNotNull(ssl);
assertTrue(ssl.handshakeFuture().await(5, TimeUnit.SECONDS));
assertTrue(ssl.handshakeFuture().isSuccess());

SSLSession session = ssl.engine().getSession();
assertTrue(
    "TLSv1.3".equals(session.getProtocol())
        || "TLSv1.2".equals(session.getProtocol())
);
assertNotNull(session.getCipherSuite());
assertEquals(
    ApplicationProtocolNames.HTTP_2,
    ssl.applicationProtocol()
);
~~~

These assertions illustrate an endpoint expecting HTTP/2. If the test targets WebSocket over HTTP/1.1 Upgrade, assert `ApplicationProtocolNames.HTTP_1_1` for ALPN. If the endpoint does not use ALPN, omit the ALPN assertion and verify whichever protocol selection mechanism the application implements.

Here `await` runs on the test thread. Never call `await`, `sync`, or similar waits inside a handler executing on the EventLoop; doing so can block the EventLoop and stall the handshake itself.

### 3.3 Testing TLS failure cases

A good TLS suite covers both passing and rejected cases:

| Scenario | Setup | Behavior to verify |
|---|---|---|
| Untrusted CA | Client uses a different CA to verify server | Handshake fails and channel is never placed into serving state |
| Hostname mismatch | Connect using a hostname absent from SAN | Endpoint identification rejects the certificate |
| Expired or not-yet-valid certificate | Use a certificate fixture with matching validity dates | Handshake fails due to validity check |
| Disjoint TLS versions | Client and server allow non-overlapping versions | No TLS session is established |
| No common ALPN protocol | Both peers advertise disjoint protocol sets | Application handles missing negotiated protocol properly |
| Missing client certificate in mTLS | Server requires client certificate | Server rejects client lacking a valid certificate |

Do not assume every ALPN mismatch fails the TLS handshake itself. Depending on provider configuration and fallback policy, TLS may complete with no application protocol selected. What must be verified is that the application does not mistakenly initialize HTTP/2 or HTTP/1.1 when the required protocol was never negotiated.

For negative tests, verify both the failure cause at the appropriate level and the final channel state. A logged exception alone does not prove the application closed the connection or rejected the request properly.

## 4. Testing HTTP/2

HTTP/2 is a binary protocol featuring a connection and multiple independent streams. Testing must verify both connection setup and individual stream lifecycles.

### 4.1 Testing ALPN and the HTTP/2 pipeline

When running HTTP/2 over TLS, client and server typically negotiate `h2` via ALPN. After TLS finishes, the pipeline must install appropriate codecs and handlers. A common layout is:

~~~java
pipeline.addLast(Http2FrameCodecBuilder.forServer().build());
pipeline.addLast(new Http2MultiplexHandler(
    new ChannelInitializer<Channel>() {
        @Override
        protected void initChannel(Channel streamChannel) {
            streamChannel.pipeline().addLast(streamHandler);
        }
    }
));
~~~

This pipeline segment is installed after the negotiation handler confirms the protocol is HTTP/2. In a multi-protocol TLS server, `ApplicationProtocolNegotiationHandler` typically follows `SslHandler`; `configurePipeline` inspects the negotiated protocol before adding either the HTTP/2 or HTTP/1.1 codecs. If the endpoint allows HTTP/2 only, other protocols must be explicitly rejected.

For tests without TLS, you can use HTTP/2 cleartext with prior knowledge if the system supports that mode. If the system supports HTTP/1.1 Upgrade to HTTP/2 (`h2c`), test that upgrade path separately. Never use an `h2c` test to conclude that TLS and ALPN work properly.

### 4.2 Testing header and data frames

Each stream carries its own frames. A request typically begins with `HEADERS`, may continue with one or more `DATA` frames, and finishes with the `END_STREAM` flag. Tests should verify:

- Required pseudo-headers such as `:method`, `:scheme`, `:authority`, and `:path` match the request type.
- Regular headers are parsed, normalized, and validated per application policy.
- `END_HEADERS` and `END_STREAM` are interpreted accurately.
- Payloads reassemble in order across multiple `DATA` frames.
- Streams accept no additional data after ending.
- Data from two streams is never mixed.

You can test header-processing logic with `EmbeddedChannel` without opening sockets:

~~~java
final class HeaderCapture
        extends SimpleChannelInboundHandler<Http2HeadersFrame> {

    final List<String> requests = new ArrayList<>();

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            Http2HeadersFrame frame) {
        String method = String.valueOf(frame.headers().method());
        String path = String.valueOf(frame.headers().path());
        requests.add(method + " " + path);
    }
}

HeaderCapture capture = new HeaderCapture();
EmbeddedChannel embedded = new EmbeddedChannel(capture);

DefaultHttp2Headers headers = new DefaultHttp2Headers();
headers.method("GET");
headers.scheme("https");
headers.authority("localhost");
headers.path("/health");

embedded.writeInbound(new DefaultHttp2HeadersFrame(headers, true));

assertEquals("GET /health", capture.requests.get(0));
embedded.finishAndReleaseAll();
~~~

This test verifies that the handler receives and reads `Http2HeadersFrame` properly. It does not test the HTTP/2 connection preface, `SETTINGS`, HPACK, flow control, or TLS; those require codec and integration tests.

### 4.3 Testing multiple streams on the same connection

Use `Http2MultiplexHandler` to split each stream into a child channel. On the client side, you can open streams using `Http2StreamChannelBootstrap` after the parent channel has `Http2FrameCodec` and `Http2MultiplexHandler` installed:

~~~java
Http2StreamChannel stream = new Http2StreamChannelBootstrap(connection)
    .handler(new ChannelInitializer<Http2StreamChannel>() {
        @Override
        protected void initChannel(Http2StreamChannel streamChannel) {
            streamChannel.pipeline().addLast(responseHandler);
        }
    })
    .open()
    .sync()
    .getNow();

Http2Headers requestHeaders = new DefaultHttp2Headers()
    .method("GET")
    .scheme("https")
    .authority("localhost")
    .path("/health");

stream.writeAndFlush(
    new DefaultHttp2HeadersFrame(requestHeaders, true)
).sync();
~~~

This covers sending a request on an opened stream; `connection` is a parent channel that already completed TLS/ALPN and installed codecs and multiplex handlers. In real tests, `responseHandler` collects header and data frames and reports outcomes to the test thread via a `Promise`, `CompletableFuture`, or `CountDownLatch`.

Open at least two streams on the same parent connection and verify:

1. Two concurrent requests receive the exact responses belonging to each stream.
2. Resetting one stream does not close the other stream.
3. Ending one stream with `END_STREAM` does not terminate the parent connection.
4. Stream IDs are managed with proper parity/direction and never reused illegally.
5. Concurrent stream limits are respected when the server sends `SETTINGS`.

This test group is crucial for uncovering shared mutable state across streams. Request state, cumulation buffers, and timeouts must belong to the corresponding stream or request rather than an unsynchronized shared field.

### 4.4 Testing flow control and backpressure

HTTP/2 enforces flow control at both the connection and stream levels. A peer must not send `DATA` exceeding the current receive window. Tests should simulate a slow-reading consumer and verify:

- The application does not buffer unbounded `DATA` frames in memory.
- Window updates are emitted as data is consumed.
- One stalled stream does not corrupt processing of another stream's data.
- When writing data, the application tracks write promises and writability state rather than assuming every write flushed immediately.
- When canceling a stream, pending buffers are freed and unnecessary data generation stops.

You can test queue-management handlers with `EmbeddedChannel` and simulated buffers. However, verifying real interactions between HTTP/2 flow control, `SETTINGS`, and `WINDOW_UPDATE` requires integration tests with two real HTTP/2 endpoints.

### 4.5 Testing stream errors and connection lifecycle

Include these scenarios:

- Malformed headers or headers violating size limits.
- `DATA` frames exceeding the application's allowed payload limit.
- Streams reset via `RST_STREAM`.
- Server sending `GOAWAY` when starting shutdown.
- Client opening a new stream after the server announces it will accept no more streams.
- Connection closing while streams remain active.
- Timeout or handler failure on one stream does not leak child channels.

Test retry behavior separately. A request should only be retried when request semantics and processing state permit it; never automatically retry every request after `GOAWAY` or connection errors, as the server may have already processed the request before the connection dropped.

## 5. Testing WebSocket

WebSocket begins with an HTTP handshake and transitions to bidirectional frame exchange. Tests should separate these two phases to isolate whether failures occur during HTTP Upgrade or frame handling.

### 5.1 Setting up server and client pipelines

Servers typically use `HttpServerCodec`, `HttpObjectAggregator`, and `WebSocketServerProtocolHandler`:

~~~java
pipeline.addLast(new HttpServerCodec());
pipeline.addLast(new HttpObjectAggregator(64 * 1024));
pipeline.addLast(new WebSocketServerProtocolHandler(
    "/ws",
    "chat.v1",
    true,
    64 * 1024
));
pipeline.addLast(new WebSocketFrameAggregator(64 * 1024));
pipeline.addLast(webSocketFrameHandler);
~~~

Here `/ws` is the endpoint, `chat.v1` is the subprotocol accepted by the server, and frame limits follow application policy. Never inflate limits just to test oversized payloads; limits must reflect the resources the server is willing to commit per connection.

Clients use a handshaker and `WebSocketClientProtocolHandler` after the HTTP codec:

~~~java
URI uri = URI.create("ws://127.0.0.1:" + port + "/ws");

WebSocketClientHandshaker handshaker =
    WebSocketClientHandshakerFactory.newHandshaker(
        uri,
        WebSocketVersion.V13,
        "chat.v1",
        true,
        new DefaultHttpHeaders()
    );

pipeline.addLast(new HttpClientCodec());
pipeline.addLast(new HttpObjectAggregator(64 * 1024));
pipeline.addLast(new WebSocketClientProtocolHandler(handshaker));
pipeline.addLast(new WebSocketFrameAggregator(64 * 1024));
pipeline.addLast(webSocketFrameHandler);
~~~

For secure endpoints, use `wss://`, install `SslHandler` ahead of the HTTP codec, and test TLS/ALPN separately. Traditional WebSocket relies on HTTP/1.1 Upgrade, so tests must confirm ALPN selects `http/1.1` when running over TLS.

### 5.2 Verifying HTTP Upgrade and subprotocols

A valid handshake test must verify:

- Request targets the right WebSocket path.
- Server returns `101 Switching Protocols`.
- `Upgrade` and `Connection` headers match expectations.
- `Sec-WebSocket-Accept` is computed and validated properly by the client handshaker.
- The WebSocket version is supported.
- The selected subprotocol appears in the client's offered list.
- After the handshake, the pipeline transitions to WebSocket frame processing and stops interpreting frames as ordinary HTTP messages.

Test failed handshakes with invalid paths, unsupported versions, missing or invalid headers, and incompatible subprotocols. Verify the client does not mark the connection WebSocket-ready before the server finishes the handshake.

### 5.3 Testing frames and messages

WebSocket splits data into frames. One message may span a single frame or multiple fragmented frames. Test cases should cover:

| Frame type or scenario | Behavior to verify |
|---|---|
| Text frame | UTF-8 content decodes properly; Vietnamese/Unicode characters are not corrupted |
| Binary frame | Bytes are preserved intact without charset conversion |
| Fragmented message | Initial and continuation frames reassemble in order; message completes on final frame |
| Ping/Pong | Peer replies with Pong matching the payload per specification |
| Close frame | Close code and reason are handled; both sides finish closing |
| Oversized frame | Connection or message is rejected per configured limit |
| Malformed frame | Decoder rejects invalid data and releases resources |
| Consecutive messages | Payloads or state never bleed across messages |

Example testing a text-frame handler using `EmbeddedChannel`:

~~~java
final class EchoTextHandler
        extends SimpleChannelInboundHandler<WebSocketFrame> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            WebSocketFrame frame) {
        if (frame instanceof TextWebSocketFrame) {
            String text = ((TextWebSocketFrame) frame).text();
            ctx.writeAndFlush(new TextWebSocketFrame(text));
        }
    }
}

EmbeddedChannel embedded = new EmbeddedChannel(new EchoTextHandler());
embedded.writeInbound(new TextWebSocketFrame("Xin chào Netty"));

TextWebSocketFrame response = embedded.readOutbound();
assertEquals("Xin chào Netty", response.text());
ReferenceCountUtil.release(response);
embedded.finishAndReleaseAll();
~~~

Because the handler extends `SimpleChannelInboundHandler`, inbound messages are auto-released after `channelRead0`. The outbound frame pulled from `EmbeddedChannel` must be released by the test after assertions. In real applications, `ByteBuf` and frame ownership must obey Netty reference counting rules.

`EmbeddedChannel` in the snippet only tests echo logic. To test masking, decoders, fragmentation, handshakes, and Ping/Pong on the wire, connect a real WebSocket client and server over loopback.

### 5.4 Distinguishing WebSocket over HTTP/1.1 vs. HTTP/2

Traditional WebSocket uses HTTP/1.1 Upgrade. WebSocket over HTTP/2 uses Extended CONNECT per RFC 8441, with the `:protocol` pseudo-header and capability negotiation via `SETTINGS`. These are two distinct setup paths.

If the system supports WebSocket over HTTP/1.1 only, verify ALPN selects `http/1.1` and test Upgrade with the matching WebSocket pipeline. If the system claims support for WebSocket over HTTP/2, add dedicated tests for Extended CONNECT, `SETTINGS` enabling connect protocol, stream lifecycle, and the implementation's frame mapping. Do not assume `WebSocketServerProtocolHandler` for HTTP/1.1 Upgrade automatically supports Extended CONNECT.

## 6. Organizing repeatable integration tests

### 6.1 Waiting with events, not sleep

Never use `Thread.sleep` to guess when a handshake or response completes. Use Netty `Future`, `Promise`, `CompletableFuture`, or `CountDownLatch` with timeouts:

~~~java
assertTrue(responseLatch.await(5, TimeUnit.SECONDS));
assertEquals(expectedBody, actualBody.get());
~~~

Every test must have a finite timeout. Upon timeout, record channel state, the latest exception, and the unfinished protocol step so diagnostics remain actionable.

### 6.2 Never blocking the EventLoop

`sync`, `await`, `get`, and latch waits belong on the test thread. Handlers running on the EventLoop should only perform short work, avoiding synchronous I/O or waiting on another callback on the same EventLoop. When a handler needs time-consuming work, offload to an appropriate executor and return to the EventLoop to update the pipeline if needed.

### 6.3 Closing channels and EventLoopGroups

Every test must close client channels, server channels, and any `EventLoopGroup` instances it created. Use `try/finally` so cleanup still executes when assertions fail:

~~~java
try {
    // Open connection, await handshake, and run assertions.
} finally {
    if (clientChannel != null) {
        clientChannel.close().syncUninterruptibly();
    }
    if (serverChannel != null) {
        serverChannel.close().syncUninterruptibly();
    }
    clientGroup.shutdownGracefully().syncUninterruptibly();
    workerGroup.shutdownGracefully().syncUninterruptibly();
    bossGroup.shutdownGracefully().syncUninterruptibly();
}
~~~

Cleanup must run on the test thread, never from a handler on the EventLoop. If a group is shared across multiple tests, only the component owning that group may shut it down.

Beyond channels, check all buffers, frames, timers, scheduled tasks, and listeners created by the test. For reference-counted messages, make clear who retains and who releases. You can run the leak detector at an appropriate level in CI or a dedicated leak-checking suite; never rely on GC running to prove buffers were freed.

### 6.4 Keeping tests independent

- Use dynamic ports and isolated fixtures per test.
- Never depend on test execution order or leftover state from prior tests.
- Never share mutable state across connections without explicit synchronization.
- Set timeouts on connect, handshake, response, and close.
- When running tests in parallel, never share a single server channel or temporary certificates that another test could delete.
- Use the same TLS and protocol settings as production, except where a test explicitly overrides them.

## 7. Recommended test matrix

The matrix below serves as a starting point for a Netty module providing TLS, HTTP/2, and WebSocket:

| Category | Representative test cases | Test level |
|---|---|---|
| TLS | Successful handshake, TLS version, cipher, certificate, and hostname | Loopback integration |
| Negative TLS | Wrong CA, wrong hostname, expired certificate, mTLS missing client cert | Loopback integration |
| ALPN | Select `h2`, select `http/1.1`, no common protocol | Loopback integration |
| HTTP/2 | Headers, `DATA`, `END_STREAM`, multiple concurrent streams | `EmbeddedChannel` and loopback |
| HTTP/2 flow control | Slow consumer, `WINDOW_UPDATE`, queue limits | Loopback integration |
| HTTP/2 lifecycle | `RST_STREAM`, `GOAWAY`, connection close, retry policy | Loopback integration |
| WebSocket handshake | HTTP 101, path, version, subprotocol, and failed handshakes | Loopback integration |
| WebSocket frames | Text, binary, fragmentation, Ping/Pong, Close | `EmbeddedChannel` and loopback |
| WebSocket limits | Oversized frames, malformed frames, consecutive messages | `EmbeddedChannel` and loopback |
| Operations | Timeouts, channel close, EventLoop shutdown, reference counting | Both unit and integration |

Not every change needs to run the entire interoperability matrix. Handler unit tests can run quickly on every build; TLS/HTTP2/WebSocket integration tests should run in CI; interoperability and load tests can run on a schedule or before release milestones.

## 8. Common testing mistakes

**Testing TCP connect only.** A successful socket connection does not prove TLS or the application protocol is ready. Await the handshake and assert the selected protocol.

**Using trust-all in positive tests.** That setup prevents tests from catching wrong CAs or server certificates. Use an explicitly trusted test CA and add negative tests.

**Skipping hostname verification.** A certificate with a valid trust chain can still belong to another hostname. Verify SANs against the actual hostname used by the client.

**Using EmbeddedChannel to prove ALPN works.** `EmbeddedChannel` does not perform a TLS negotiation between two peers. Use loopback sockets to test TLS and ALPN.

**Testing HTTP/2 like HTTP/1.1.** HTTP/2 uses binary framing, pseudo-headers, and multiple streams per connection. Never send raw HTTP/1.1 requests and treat that as an HTTP/2 test.

**Sharing state across streams.** One connection can carry many simultaneous requests. State and buffers must be scoped per stream to avoid mixed responses or data leaks.

**Testing WebSocket frames while skipping Upgrade.** Handlers might process frames cleanly while the handshake still fails on path, subprotocol, or headers. Test the HTTP Upgrade phase as well.

**Treating HTTP/1.1 WebSocket and HTTP/2 WebSocket as identical.** Extended CONNECT has distinct negotiation rules and stream lifecycles. Only test RFC 8441 if the product actually supports that path.

**Sleeping or blocking the EventLoop.** Such tests are flaky and can deadlock themselves. Await futures or latches on the test thread with timeouts.

**Forgetting reference counting and cleanup.** A test can pass assertions while leaking channels, EventLoops, or `ByteBuf` instances. Always close resources and release test-owned messages.

## 9. Practice exercises

1. Create a loopback TLS server using a test CA. Write one test for a successful handshake and one rejecting an untrusted certificate.
2. Enable ALPN for `h2` and `http/1.1`. Verify an HTTP/2 client negotiates `h2`, a traditional WebSocket client negotiates `http/1.1`, and the no-common-protocol case does not misinitialize the pipeline.
3. Install `Http2FrameCodec` with `Http2MultiplexHandler`. Open two concurrent streams, send two distinct requests, and prove responses are never mixed.
4. Build an HTTP/2 test with a slow-reading consumer. Observe flow control, outbound queues, and how the application reacts when a stream is reset.
5. Stand up a WebSocket server at `/ws`. Test a successful handshake, wrong path, mismatched subprotocol, text frames, fragmented messages, and close handshakes.
6. Add timeouts and cleanup across all integration tests. Run tests repeatedly and in parallel to surface port dependencies or shared mutable state.

Once complete, you should be able to explain clearly which contract each assertion protects: TLS protects identity and encrypted sessions, ALPN selects the application protocol, HTTP/2 protects stream multiplexing and flow control, and WebSocket protects handshakes and bidirectional message lifecycles. A strong suite tests valid cases, rejected cases, and resource teardown after every scenario.
