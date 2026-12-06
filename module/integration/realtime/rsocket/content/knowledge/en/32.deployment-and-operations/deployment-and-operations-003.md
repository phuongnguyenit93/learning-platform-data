# Testing WebSocket Upgrade, Frame Limits, and Idle Timeouts

RSocket can run over WebSocket so browser clients, mobile applications, or services behind a reverse proxy can communicate in real time with Spring Boot. In deployment, a connection depends on more than the RSocket handler. The HTTP Upgrade must succeed, the proxy must forward the right headers, WebSocket must accept the frame/message sizes, RSocket must complete SETUP, and network layers must keep the connection open long enough.

Three common failure categories are:

- **Upgrade failure**: the client receives 400, 404, 426, or 502 instead of 101 Switching Protocols.
- **Oversized payload/frame**: the handshake succeeds, but interactions are rejected, WebSocket closes, or the server exhausts resources.
- **Idle connection closed**: while a stream awaits data or the client sends no new requests, the load balancer, proxy, NAT, or RSocket keepalive closes the connection.

This lesson walks through checking the HTTP/1.1 handshake, configuring the WebSocket transport for RSocket, distinguishing WebSocket frame limits from RSocket payloads, aligning idle timeouts and keepalives, observing close codes, and building deployment tests through a proxy.

## Learning Objectives

After this lesson, you will be able to:

- Explain the HTTP Upgrade handshake and the 101 response.
- Distinguish the WebSocket handshake from RSocket SETUP.
- Verify path, Origin, TLS, proxy headers, and subprotocols if used by the application.
- Configure a Spring Boot RSocket server running over WebSocket.
- Distinguish WebSocket frames, WebSocket messages, RSocket frames, and application payloads.
- Place size limits at the proxy, WebSocket server, and application layers.
- Distinguish WebSocket Ping/Pong from RSocket KEEPALIVE.
- Align keepalive intervals, max lifetimes, and intermediary idle timeouts.
- Diagnose close codes, handshake failures, frame-too-large errors, and idle disconnects.
- Test both direct transport and paths through ingress/load balancers.

## 1. RSocket-over-WebSocket Connection Flow

When a client connects to RSocket over WebSocket, two protocols are established in sequence:

1. The client sends an HTTP request to upgrade the connection to WebSocket.
2. The server or reverse proxy returns 101 Switching Protocols if the handshake is valid.
3. Both sides exchange WebSocket messages.
4. The RSocket client sends a SETUP frame inside the WebSocket connection.
5. The server accepts SETUP and begins processing RSocket interactions.

~~~mermaid
sequenceDiagram
    participant C as WebSocket / RSocket client
    participant P as Ingress / reverse proxy
    participant S as Spring RSocket server
    C->>P: HTTP GET + Upgrade: websocket
    P->>S: Forward Upgrade headers
    S-->>P: 101 Switching Protocols
    P-->>C: 101 Switching Protocols
    C->>S: WebSocket binary message containing RSocket SETUP
    Note over C,S: Server accepts SETUP; the RSocket connection is ready
    C->>S: REQUEST_RESPONSE / REQUEST_STREAM
    S-->>C: NEXT / COMPLETE / ERROR
~~~

**HTTP 101 only proves that the WebSocket handshake succeeded.** It does not prove that RSocket SETUP, authentication metadata, data MIME type, or business routes are valid. When diagnosing, determine whether the failure occurred at the HTTP Upgrade step or after WebSocket was established.

### 1.1. Protocol Layers

| Layer | Responsibility | Example Errors |
|---|---|---|
| HTTP handshake | Upgrading HTTP connection to WebSocket | 404 wrong path, 426 missing Upgrade |
| WebSocket | Binary messages, fragmentation, Ping/Pong, close | 1009 message too big, 1002 protocol error |
| RSocket | SETUP, interaction frames, keepalive, request/cancel | SETUP rejected, stream ERROR |
| Application | Routing, codecs, validation, authorization | Route not found, invalid DTO |

Do not lump every failure into "WebSocket cannot connect." Record the layer that detected the failure and its timing to narrow down the cause quickly.

## 2. HTTP/1.1 WebSocket Upgrade Handshake

The traditional WebSocket handshake uses HTTP/1.1. The client sends a GET request to the WebSocket endpoint with required headers:

~~~http
GET /rsocket HTTP/1.1
Host: api.example.com
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
Origin: https://app.example.com
~~~

The server responds:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
~~~

The `Sec-WebSocket-Accept` header is computed from `Sec-WebSocket-Key` and a GUID per RFC 6455. The client verifies this value to confirm the server understands the WebSocket handshake.

Headers to inspect:

| Header | Purpose |
|---|---|
| Upgrade | Requests switching protocol to websocket |
| Connection | Contains the Upgrade token |
| Sec-WebSocket-Key | Handshake nonce |
| Sec-WebSocket-Version | Protocol version, typically 13 |
| Origin | Origin of the webpage opening the connection, checked per policy |
| Sec-WebSocket-Protocol | Optional subprotocol if agreed upon by both sides |

`Upgrade` and `Connection` are hop-by-hop headers. A reverse proxy must actively forward them; you cannot assume a proxy preserves them like standard headers.

### 2.1. Testing the Handshake with curl

You can check whether an endpoint returns 101 using an HTTP/1.1 request:

~~~bash
curl --http1.1 -i \
  -H "Connection: Upgrade" \
  -H "Upgrade: websocket" \
  -H "Sec-WebSocket-Version: 13" \
  -H "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==" \
  -H "Origin: https://app.example.com" \
  https://api.example.com/rsocket
~~~

The expected result is status 101 along with the `Upgrade`, `Connection`, and `Sec-WebSocket-Accept` headers. `curl` only helps verify the HTTP handshake; it does not send RSocket SETUP or execute RSocket interactions.

If `curl` hangs after receiving 101, that can be normal because the connection has switched to WebSocket and is waiting for binary messages. Use a real WebSocket/RSocket client to test the protocol layers behind it.

### 2.2. Meaning of Status Codes on Upgrade Failure

| Status | Possible Cause | Check |
|---|---|---|
| 400 Bad Request | Missing or invalid handshake header | Upgrade, Connection, key, version |
| 401 Unauthorized | Authentication policy at gateway | Cookie, token, or handshake auth mechanism |
| 403 Forbidden | Origin or policy rejected | Origin allowlist, authorization |
| 404 Not Found | Wrong WebSocket mapping path | Path and ingress rewrite |
| 426 Upgrade Required | Request not recognized as WebSocket Upgrade | HTTP version and Upgrade headers |
| 502 Bad Gateway | Proxy cannot reach upstream or upstream closed early | Backend address, upstream TLS, port |
| 504 Gateway Timeout | Proxy waited too long for upstream | Timeouts, backend health, and routing |

Actual statuses depend on the gateway, proxy, and server. Read response bodies and access logs at each hop rather than inferring the cause solely from status codes.

## 3. WebSocket Upgrade and HTTP/2

The HTTP/1.1 handshake uses `Upgrade` and 101. WebSocket over HTTP/2 can use Extended CONNECT per RFC 8441; that is a different mechanism from standard HTTP/1.1 Upgrade. When Extended CONNECT succeeds, the server returns a 2xx response (typically 200), not HTTP/1.1 status 101.

Not every reverse proxy, ingress controller, CDN, or client supports WebSocket Extended CONNECT. If clients connect over HTTP/2 to the edge but the edge cannot forward WebSockets over HTTP/2, the system may need to terminate at the edge and open an HTTP/1.1 WebSocket connection to the upstream.

When verifying production, check:

- HTTP version between browser and edge.
- HTTP version between edge and upstream.
- Whether the proxy supports Extended CONNECT if needed.
- Whether TLS termination and ALPN alter the path.
- Whether WebSocket Upgrade headers are preserved on the HTTP/1.1 hop.

Do not manually add `Upgrade` headers to HTTP/2 requests; use the WebSocket mechanism supported by the client and proxy.

## 4. Configuring Spring Boot RSocket Server over WebSocket

For a WebFlux application running on Reactor Netty, Spring Boot can attach RSocket WebSocket to the existing HTTP web server. Configure the transport and mapping path:

~~~yaml
spring:
  rsocket:
    server:
      transport: websocket
      mapping-path: /rsocket
~~~

In this configuration:

- `transport` selects WebSocket instead of TCP.
- `mapping-path` is the HTTP path used for the handshake.
- RSocket shares the HTTP port of the WebFlux application, such as `server.port`.

Clients connect to the corresponding endpoint, for example:

~~~text
ws://localhost:8080/rsocket
~~~

If you need a standalone RSocket WebSocket server not attached to the WebFlux HTTP server, configure a dedicated port:

~~~yaml
spring:
  rsocket:
    server:
      transport: websocket
      port: 7000
~~~

These two models differ: `mapping-path` is used when RSocket is attached to the WebFlux server; `port` launches a separate embedded RSocket server. With the WebFlux model, Spring Boot only supports this integration on Reactor Netty.

In production, TLS is typically used at the edge:

~~~text
wss://api.example.com/rsocket
~~~

Do not confuse an RSocket route like `devices.lookup` with a WebSocket mapping path like `/rsocket`. The mapping path selects the transport endpoint; the route is sent after the RSocket connection has been established.

### 4.1. Connecting from RSocketRequester

Java client example:

~~~java
RSocketRequester requester = RSocketRequester.builder()
        .rsocketConnector(connector -> connector
                .keepAlive(
                        Duration.ofSeconds(20),
                        Duration.ofSeconds(60)))
        .websocket(URI.create(
                "wss://api.example.com/rsocket"));
~~~

The values 20 seconds and 60 seconds are examples only. Choose interval and max lifetime based on the smallest network idle timeout and dead-connection detection policy.

If using Spring Boot auto-configuration, verify the actual transport, mapping path, TLS termination, and codec strategy with integration tests. Do not assume an old TCP configuration still applies after switching to WebSocket.

### 4.2. Browser Clients

Browsers can open a WebSocket:

~~~javascript
const socket = new WebSocket(
  "wss://api.example.com/rsocket"
);
socket.binaryType = "arraybuffer";
~~~

The browser RSocket client library manages RSocket frames and SETUP over this WebSocket. The application should not manually serialize RSocket frames when already using an RSocket client library.

The browser WebSocket API does not allow JavaScript to arbitrarily set handshake headers like `Authorization` or `Sec-WebSocket-Key`. For browser clients, consider secure cookies or authentication metadata in RSocket SETUP according to your chosen security model. Do not put long-lived bearer tokens in the query string because URLs commonly appear in access logs and telemetry.

## 5. Configuring a Reverse Proxy for WebSocket

The reverse proxy must forward HTTP/1.1 Upgrade headers and keep the connection alive after the handshake. Nginx example:

~~~nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream rsocket_backend {
    server 127.0.0.1:7000;
}

server {
    listen 443 ssl;
    server_name api.example.com;

    location /rsocket {
        proxy_pass http://rsocket_backend;
        proxy_http_version 1.1;

        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_read_timeout 75s;
        proxy_send_timeout 75s;
        proxy_buffering off;
    }
}
~~~

This snippet assumes TLS terminates at Nginx and the upstream listens for unencrypted HTTP/WebSocket on a protected internal network. If encrypting the upstream hop as well, use HTTPS/WSS to the backend and configure trust appropriately.

Points to check:

- `proxy_http_version 1.1` for the upstream path using HTTP/1.1 Upgrade.
- `Upgrade` and `Connection` are forwarded.
- `proxy_pass` preserves the exact path or rewrites it to match Spring Boot's mapping path.
- Read/write timeouts align with heartbeats.
- Access logs do not record tokens or queries containing credentials.
- The proxy does not buffer or alter binary streams in a way that corrupts WebSocket.

### 5.1. Path Rewrite

Suppose Spring Boot listens on `/rsocket` while the public ingress exposes `/realtime`. The proxy must forward the request to the right backend path. If the path is rewritten to `/`, the server may return 404 even when Upgrade headers are completely valid.

Check the path in all three places:

1. The URL the client uses.
2. The path after rewriting at the ingress/reverse proxy.
3. The mapping path bound by the RSocket server.

Do not use an RSocket route to work around a mapping path error. Routes are only processed after the handshake and SETUP succeed.

## 6. Origin, TLS, and Subprotocols

The `Origin` header identifies the webpage initiating the WebSocket. For browser clients, the server/gateway should check `Origin` against an allowlist to reduce the risk of untrusted websites opening connections using a user's cookies.

`Origin` is not an authentication mechanism. A non-browser client can forge `Origin`; authenticate identity with cookies/sessions or verified RSocket authentication metadata.

Deployment checks:

- Allow only valid frontend Origins.
- Use WSS on public networks.
- Verify the certificate chain and hostname.
- Do not trust `X-Forwarded-Proto` from arbitrary sources; trust only headers set by trusted proxies.
- If using `Sec-WebSocket-Protocol`, client and server must agree on the selected value.
- Do not require an optional subprotocol if the application's RSocket client/server does not use it.

RSocket SETUP can carry data MIME type, metadata MIME type, and setup metadata. Success at the HTTP handshake does not imply RSocket authentication or authorization succeeded.

## 7. Distinguishing WebSocket Frames, Messages, and RSocket Payloads

A common configuration mistake is using a single size limit for every layer. Multiple distinct units exist on the WebSocket path:

| Unit | Meaning |
|---|---|
| WebSocket frame | Transmission unit on WebSocket; can be text, binary, continuation, or control frame |
| WebSocket message | A logical message; can be split across multiple WebSocket frames |
| RSocket frame | Protocol frame carrying SETUP, REQUEST, NEXT, ERROR, KEEPALIVE, or other types |
| RSocket payload | Data and metadata carried by an interaction |
| Application object | DTO after codec decoding and validation |

In the WebSocket transport, RSocket frames are carried in binary WebSocket messages. WebSocket can fragment one message into multiple wire-level frames; the WebSocket stack reassembles them before delivering the message to the upper layer.

WebSocket fragmentation is not the same as RSocket payload fragmentation. Each layer has its own framing and limits.

Unlike the TCP transport, which uses a length prefix to delimit RSocket frames, the WebSocket transport uses WebSocket message boundaries. Do not manually prepend a TCP length prefix to binary messages when writing a custom transport adapter.

### 7.1. Three Categories of Size Limits

**WebSocket frame limit** controls the payload of a single WebSocket frame. The server or WebSocket library may reject frames exceeding the limit and close the connection.

**WebSocket message limit** controls total data after reassembling fragments into a single message. A large message can exceed the limit even when individual fragments are small.

**RSocket/application limit** controls the RSocket frame or payload accepted by the implementation, plus the DTO size the application allows to be decoded.

Do not conclude that increasing the max WebSocket frame size solves all payload-too-large errors. Requests may still be limited by the RSocket decoder, proxy, gateway, or business validation.

### 7.2. Placing Limits at Multiple Layers

| Layer | What to Limit |
|---|---|
| CDN / load balancer | Request size, connection count, and processing time |
| Reverse proxy | WebSocket frame/message per implementation capabilities |
| WebSocket server | Maximum frame payload and total message if separately configurable |
| RSocket transport | Inbound frame/payload size per implementation |
| Codec | Object size, nesting depth, string/collection limits |
| Application | Field limits, file/chunk size, item counts, and business constraints |

Place limits as close to the ingress source as possible to reject early. Application limits remain necessary because a transport-valid payload can still contain deeply nested JSON, huge collections, or fields invalid for business rules.

### 7.3. Configuring Limits in Spring Boot

Spring Boot provides dedicated properties for WebSocket frame payloads and RSocket fragmentation:

~~~yaml
spring:
  rsocket:
    server:
      spec:
        max-frame-payload-length: 64KB
      fragment-size: 60KB
~~~

Meaning:

- `spring.rsocket.server.spec.max-frame-payload-length` limits the payload of a single WebSocket frame. The documented Spring Boot default is 65536 bytes.
- `spring.rsocket.server.fragment-size` sets the maximum transmission unit for RSocket; frames larger than this threshold are split into RSocket fragments.

Choose an RSocket `fragment-size` smaller than the WebSocket frame limit to leave room for the RSocket frame header and other overhead. The values 64KB and 60KB are examples only; check how your implementation computes sizes and run boundary tests. If you increase `fragment-size`, revisit `max-frame-payload-length` accordingly.

These two properties do not limit the total size of an application message after multiple fragments are reassembled. You still need inbound payload, metadata, and DTO structure limits at the respective layers. `max-frame-payload-length` only governs WebSocket frame payloads, not the total data a business handler is allowed to process.

Spring Boot also provides `spring.rsocket.server.spec.handle-ping` and `spring.rsocket.server.spec.compress`. These control WebSocket Ping frame handling and the compression extension; enable compression only after evaluating memory/CPU costs and decompression limits of the Reactor Netty version in use.

The properties under `spec` are documented in Spring Boot 3.2 and later. For older versions, inspect the `application-properties` for that exact version and the corresponding WebSocket upgrade strategy API; do not copy newer properties into older versions without verifying.

## 8. Choosing Frame and Payload Sizes

There is no single optimal value for all applications. Determine:

- Largest payload of a normal request/response.
- Metadata and header sizes.
- Message frequency and concurrent connections.
- Memory needed to hold bytes, decoded objects, and copies in the pipeline.
- Processing capacity of proxies, gateways, and browser clients.
- File or binary data transfer requirements.

A 1 MiB payload does not consume only 1 MiB of RAM. During decoding, the application may simultaneously hold the raw buffer, decoded object, mapped copies, and queued buffers. Across thousands of connections, memory amplification can be significant.

### 8.1. Example Threshold Tests

If policy allows a maximum data payload of 256 KiB, test:

| Size | Expected Result |
|---|---|
| 256 KiB - 1 byte | Accepted if other limits permit |
| Exactly 256 KiB | Accepted if inclusive by definition |
| 256 KiB + 1 byte | Controlled rejection |
| Metadata exceeding its own limit | Rejected |
| Many small fields totaling a large DTO | Rejected by application validation |

Numbers in this example are illustrative. Specify clearly whether limits apply to data bytes, metadata bytes, or total payload; do not leave configuration names ambiguous.

### 8.2. Binary Transfers and Chunking

If large files must be transferred, consider splitting them into chunks with an ID, sequence number, checksum, and per-chunk size limit. Do not send one huge payload just because the WebSocket stack allows it.

Chunking helps:

- Bound memory per interaction.
- Retry individual chunks.
- Track progress.
- Verify order and checksums.
- Cancel transfers without holding the entire file in heap.

Chunk protocol designs need timeouts, limits on concurrent transfers, cleanup on client cancel, and a policy to purge temporary data if the connection drops mid-transfer.

## 9. WebSocket Ping/Pong and RSocket KEEPALIVE

Two heartbeat mechanisms are frequently confused:

| Mechanism | Layer | Purpose |
|---|---|---|
| WebSocket Ping/Pong | WebSocket control frames | Check peer and keep connection active at the WebSocket layer |
| RSocket KEEPALIVE | RSocket protocol frame | Check RSocket peer, detect dead connections, and support protocol lifecycle |

WebSocket Ping is a control frame; the WebSocket peer must reply with Pong per protocol. The browser WebSocket API does not let JavaScript send Ping control frames directly, though the browser stack handles Pong automatically upon receiving Ping.

RSocket KEEPALIVE is an RSocket frame transmitted inside a binary WebSocket message. The RSocket client/server library manages this frame. In the RSocket protocol, KEEPALIVE can set a flag requesting a peer response; the peer sends a corresponding KEEPALIVE back when needed.

WebSocket Pong does not replace RSocket KEEPALIVE. A peer may reply to Pong successfully while the RSocket application is unresponsive; conversely, RSocket KEEPALIVE still works even without WebSocket Ping control frames.

### 9.1. Configuring RSocket Keepalive

Java client example:

~~~java
RSocketRequester requester = RSocketRequester.builder()
        .rsocketConnector(configurer ->
                configurer.keepAlive(
                        Duration.ofSeconds(20),
                        Duration.ofSeconds(60)))
        .websocket(URI.create(
                "wss://api.example.com/rsocket"));
~~~

The builder configures the connector used by `RSocketRequester`. Interval is how often KEEPALIVE is sent; max lifetime is the duration without receiving KEEPALIVE before the connection is considered expired.

Do not set max lifetime equal to interval. Leave margin for scheduling delays, GC pauses, and network jitter. If interval is too short, heartbeats add unnecessary load; if too long, an intermediary may close the connection before the next heartbeat arrives.

### 9.2. KEEPALIVE with the RESPOND Flag

A KEEPALIVE request can ask the peer to respond. This response generates traffic in the reverse direction, which is useful when a proxy enforces a read timeout on data from the upstream server.

Do not check only whether the client sends heartbeats. Verify the server returns a response when the protocol requests it and that the response traverses the entire reverse proxy/load balancer chain.

## 10. Aligning Idle Timeouts Across Layers

A WebSocket connection can be closed by any intermediary:

- Browser or mobile OS suspending the app.
- Wi-Fi, NAT, or firewall expiring idle connection state.
- CDN or load balancer idle timeout.
- Ingress/reverse proxy read or send timeout.
- WebSocket server idle policy.
- RSocket max lifetime detecting the peer stopped sending KEEPALIVE.

Build a timeout table before choosing keepalive values:

| Component | Timeout to Identify |
|---|---|
| Browser/mobile | Background suspension, network transitions |
| NAT/firewall | TCP/WebSocket idle expiration |
| CDN/load balancer | Idle connection timeout |
| Reverse proxy | Upstream read/write inactivity timeout |
| WebSocket server | Idle timeout or ping policy |
| RSocket | Keepalive interval and max lifetime |
| Application | Session idle timeout and business subscription timeout |

### 10.1. Alignment Rules

1. Identify the smallest idle timeout along the client-server path.
2. Set the heartbeat interval significantly lower than that timeout with margin.
3. Ensure traffic flows in the exact direction the proxy measures.
4. Set RSocket max lifetime large enough to tolerate jitter yet smaller than the system's acceptable failure-detection time.
5. Test in an environment with the same CDN, ingress, and load balancer as production.

For example, if an intermediary closes connections after 60 seconds without data, you might start testing an interval around 15 seconds and monitor heartbeat round-trips. This is only a starting point; verify actual timers and traffic direction.

### 10.2. Read Timeout and Send Timeout Are Not the Same

With Nginx:

- `proxy_read_timeout` is the wait period between consecutive reads from the upstream server.
- `proxy_send_timeout` is the wait period between consecutive writes to the upstream server.

A client sending data to the server may reset the send-direction timeout without necessarily resetting `proxy_read_timeout`. If the server sends nothing back to the client for a long period, the proxy may close the connection even while the client keeps sending traffic. RSocket KEEPALIVE responses or WebSocket server Pings can generate server-to-client traffic, but you must verify the actual configuration.

### 10.3. Absolute Timeout vs. Idle Timeout

Idle timeout closes a connection after a period with no traffic. Absolute lifetime closes a connection after a total elapsed age, even if traffic is flowing. Some gateways enforce both.

Heartbeats can keep a connection alive past an idle timeout, but cannot bypass an absolute lifetime. If the platform enforces an absolute connection lifetime, the client must reconnect cleanly and the application must recover subscriptions per its chosen semantics.

## 11. Close Codes and Diagnostic Signals

A WebSocket close frame can carry a status code and reason:

| Close Code | Common Meaning | Investigation Path |
|---|---|---|
| 1000 | Normal closure | Who initiated closure and why |
| 1001 | Going away | Browser navigating away, server shutdown, or endpoint stopping |
| 1002 | Protocol error | Frame or handshake violated protocol |
| 1003 | Unsupported data | Server does not accept the data type |
| 1008 | Policy violation | Origin, authorization, or policy |
| 1009 | Message too big | Frame/message exceeded limit |
| 1011 | Internal server error | Internal server failure |
| 1006 | Abnormal closure observed locally | Network loss or closure without a close frame |

Code 1006 is reserved for representing abnormal closure in local APIs; it is never sent in a close frame on the wire. If the client reports 1006, inspect proxy/server logs and TCP resets instead of looking for a 1006 frame from the peer.

Close reasons can contain peer-supplied data. Do not log them verbatim if they might contain tokens, payloads, or untrusted strings; sanitize before logging.

## 12. Operational Observability

Track handshake, connection, and protocol layers separately:

| Metric/Log | Used to Detect |
|---|---|
| WebSocket upgrade attempts | Connection volume |
| Upgrade success / status code | Handshake failure rate |
| Active WebSocket connections | Open connections |
| Close code and initiator | Disconnect causes |
| WebSocket frame/message size | Abnormal payloads |
| RSocket SETUP success/failure | Errors after HTTP Upgrade |
| RSocket keepalive RTT/missed count | Slow or unresponsive peers |
| Connection age and idle duration | Periodic disconnects |
| Request rate and active streams | Interaction load |
| Payload-too-large count | Frame/payload limits hit |

Do not use connection ID or session ID as high-cardinality metric labels. Put detailed IDs in structured logs or traces. Logs should include timestamp, path, upstream, status, close code, duration, and correlation ID if available.

### 12.1. Periodic Signatures

If connections frequently close after an almost fixed duration, compare the disconnect time against:

- Load balancer idle timeout.
- `proxy_read_timeout`/`proxy_send_timeout`.
- NAT/firewall timeout.
- RSocket max lifetime.
- Gateway absolute connection lifetime.
- Browser/mobile background suspension.

A repeating interval usually points to a timer at an intermediary layer rather than a bug in the handler.

## 13. Testing WebSocket Upgrade and Frame Limits

Tests should span from handshake through interactions:

### 13.1. Handshake Tests

- Request to valid path returns 101.
- Missing `Upgrade` or `Connection` header is rejected.
- Unsupported `Sec-WebSocket-Version` returns an appropriate error.
- Wrong path returns 404.
- `Origin` not in allowlist is rejected.
- TLS certificate and hostname are valid for WSS.
- Proxy forwards Upgrade headers properly.
- Subprotocol is negotiated if required by contract.

### 13.2. RSocket SETUP Tests

- After 101, client sends valid SETUP and obtains a connection.
- Unsupported data MIME type is rejected.
- Invalid authentication metadata is rejected per policy.
- Request-response route works after SETUP.
- Client/server closes connection cleanly when SETUP fails.

### 13.3. Size and Fragmentation

- Messages smaller than the limit are accepted.
- Messages exactly at the limit are handled per inclusive/exclusive policy.
- Messages larger than the limit receive controlled rejection.
- Large metadata is tested separately.
- Fragmented WebSocket messages are reassembled properly.
- Binary data is not altered by the proxy.
- Multi-item payloads do not grow buffers unboundedly.

Do not test only tiny frames and huge messages. One message can span multiple WebSocket frames; tests should verify both frame limits and total message limits for the running implementation.

## 14. Testing Idle Timeouts and Keepalive

Include at least these scenarios:

| Scenario | Expected Outcome |
|---|---|
| Connection idle but KEEPALIVE active | Connection stays alive longer than idle timeout |
| Peer returns KEEPALIVE response on time | Max lifetime is not exceeded |
| Stop sending KEEPALIVE | Connection closes after max lifetime threshold |
| WebSocket Ping without Pong | WebSocket stack detects unresponsive peer |
| Server sends RSocket KEEPALIVE response | Proxy read timeout resets if response traverses upstream |
| Browser moves to background | Timer and reconnect behavior observed |
| Network switches Wi-Fi to cellular | Old connection closes; client reconnects per policy |
| Proxy idle timeout shorter than client interval | Connection closes; test must catch mismatched config |
| Absolute lifetime expires despite heartbeats | Client reconnects cleanly |

Integration tests through a proxy or staging environment are more valuable than testing the server directly, because idle timeouts typically reside in infrastructure.

### 14.1. Do Not Use Long Sleeps in Unit Tests

Unit tests can use virtual time to verify application retry or timer logic. However, Reactor virtual time does not control timers inside browsers, the kernel, Netty event loops, or load balancers. Testing end-to-end network idle timeouts requires integration tests with real wall-clock time and controlled timeouts.

## 15. Diagnostic Runbook

When a client cannot connect:

1. Record URL, path, `ws`/`wss` scheme, HTTP status, and response headers.
2. Check `Upgrade`/`Connection`/`Sec-WebSocket-Version` in edge access logs.
3. Verify path rewrite and Spring Boot mapping path.
4. Check TLS, certificate, `Origin`, and handshake auth.
5. If 101 occurred, check RSocket SETUP and MIME types.
6. If SETUP succeeded, check routes, codecs, and application errors.
7. If the connection closes after an idle period, compare close codes against each intermediary's timeout.
8. If only large payloads fail, measure frame/message/payload sizes at each layer.

When connections drop periodically:

1. Measure time from handshake to disconnect.
2. Measure time since the last message in each direction.
3. Check whether the client sends RSocket KEEPALIVE.
4. Check whether the server returns KEEPALIVE responses.
5. Check WebSocket Ping/Pong if enabled.
6. Compare proxy read/send timeouts and load balancer idle timeouts.
7. Check absolute connection lifetime.
8. Retest over the exact production path.

When encountering oversized payload errors:

1. Record data bytes, metadata bytes, and total payload.
2. Identify whether the error comes from the proxy, WebSocket frame/message limit, RSocket decoder, or application validator.
3. Check close code 1009 or the corresponding error frame.
4. Align limits across client, edge, and server.
5. If payloads are genuinely large, design chunking rather than merely raising limits.

## 16. Common Pitfalls

### Server Returns 404 Even Though the Port Is Open

A reachable TCP port does not prove the mapping path is correct. Check client path, proxy rewrite, and `spring.rsocket.server.mapping-path`.

### Proxy Strips Upgrade Headers

The HTTP request reaches the backend but is never upgraded. Forward `Upgrade` and `Connection` on the HTTP/1.1 hop.

### Treating 101 as RSocket Ready

WebSocket can open while SETUP fails due to MIME type, metadata, or authentication. Observe both phases.

### Increasing Only the Netty Frame Limit

The proxy or application may still reject large messages. Identify the layer actually enforcing the limit.

### Confusing WebSocket Frame with WebSocket Message

One message can be split across multiple frames. Test frame limits and message limits separately.

### Using WebSocket Ping Instead of RSocket KEEPALIVE

Ping/Pong checks the WebSocket peer; KEEPALIVE checks the RSocket peer and protocol semantics. Pick the right mechanism or use both when justified.

### Sending Heartbeats in Only One Direction

Some proxies measure timeouts on the upstream read direction. Ensure responses or server-originated traffic traverse that direction.

### Setting Keepalive Equal to the Idle Timeout

Scheduling delays and network jitter can delay heartbeats. Set the interval noticeably lower and test it.

### Assuming Heartbeats Bypass Absolute Lifetime

Absolute timeouts close connections even with active traffic. Intentional reconnection is required.

### Trying to Send WebSocket Ping from Browser JavaScript

The browser WebSocket API does not expose Ping control frames. Use RSocket KEEPALIVE or an appropriate server-side mechanism.

## 17. Production Deployment Checklist

Before shipping RSocket WebSocket to production, confirm:

1. The endpoint returns 101 for a valid HTTP/1.1 handshake.
2. The mapping path matches across client, proxy, and Spring Boot.
3. `Upgrade` and `Connection` headers are forwarded by the proxy.
4. HTTP/2 Extended CONNECT is used only when supported end-to-end.
5. Origin allowlist and TLS/WSS are configured.
6. Handshake authentication and RSocket SETUP are tested separately.
7. WebSocket frame and message limits are defined.
8. RSocket/application payload limits are configured separately.
9. Codecs and application validation bound large objects/collections.
10. Large payloads have a chunking strategy if needed.
11. WebSocket Ping/Pong and RSocket KEEPALIVE are not confused.
12. Keepalive interval is lower than the smallest idle timeout with margin.
13. KEEPALIVE responses traverse the exact direction measured by the proxy.
14. RSocket max lifetime and absolute connection lifetime have clear policies.
15. Close codes, handshake statuses, SETUP failures, and payload-too-large events are observed.
16. Integration tests run through the actual ingress/load balancer.
17. Browser backgrounding, mobile sleep, and network transitions are tested.
18. Reconnects do not cause subscription or connection leaks.

## 18. Summary

RSocket over WebSocket must be operated as a stack of protocol layers. HTTP Upgrade must return 101; only then does RSocket SETUP establish the RSocket connection. Reverse proxies must forward Upgrade headers and hold connections open; WebSocket frame/message limits must be kept distinct from RSocket payload and application limits.

Idle disconnects must be diagnosed intermediary by intermediary. WebSocket Ping/Pong operates at the WebSocket layer, whereas RSocket KEEPALIVE checks peers at the RSocket layer. Align the heartbeat interval with the smallest idle timeout, ensure traffic flows in the direction the proxy measures, and handle absolute connection lifetimes separately. Combining handshake tests, frame boundary tests, idle integration tests, and close code observability catches deployment errors early before they disrupt realtime streams.

## References

- [Spring Boot Reference — RSocket](https://docs.spring.io/spring-boot/reference/messaging/rsocket.html)
- [Spring Boot Common Application Properties — RSocket server spec](https://docs.spring.io/spring-boot/appendix/application-properties/)
- [Spring Framework Reference — RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Reactor Netty API — WebsocketServerSpec](https://projectreactor.io/docs/netty/release/api/reactor/netty/http/server/WebsocketServerSpec.html)
- [Spring Framework API — ReactorNettyRequestUpgradeStrategy](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/reactive/socket/server/upgrade/ReactorNettyRequestUpgradeStrategy.html)
- [RSocket Protocol — Keepalive and Frame Format](https://rsocket.io/about/protocol/)
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455)
- [RFC 8441 — Bootstrapping WebSockets with HTTP/2](https://www.rfc-editor.org/rfc/rfc8441)
- [Nginx Documentation — WebSocket proxying](https://nginx.org/en/docs/http/websocket.html)
