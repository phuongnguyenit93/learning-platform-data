# Origin Checking, Authentication, and Subprotocol Negotiation

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, we build asynchronous network clients/servers with Netty, understanding `EventLoop`, `Channel`, pipeline handlers, codecs, TCP/UDP, managing `ByteBuf`, reference counting, TLS, backpressure, and `EmbeddedChannel` testing. When upgrading from HTTP/1.1 to WebSocket, a connection can live for hours, exchange bidirectional messages, and carry existing browser cookies/sessions. Therefore, **you must control who is allowed to open a WebSocket, from which origin, and speaking which application subprotocol**.

This lesson belongs to the **WebSocket** chapter, directly covering **"Origin Checking, Authentication, and Subprotocol Negotiation."** The content uses the Netty 4.1.x API and presents `Origin` validation, **Cross-Site WebSocket Hijacking (CSWSH)** defense, pre-HTTP Upgrade authentication, post-handshake session handling, `Sec-WebSocket-Protocol`, and secure pipeline design. Examples enforce data limits, never block the `EventLoop`, and use demo credentials for localhost only. No additional notes from `SPECIAL_NOTE` apply.

> **Principle:** A successful WebSocket handshake with HTTP `101 Switching Protocols` does not mean the client is authenticated. `Origin` is a useful signal to stop another website from initiating a connection using the user's cookies, **not a trusted identity for all clients**. `Sec-WebSocket-Protocol` is an agreement on application format/semantics, **not a secret transport**. The server must verify origin, authentication, authorization, and subprotocol **before accepting the Upgrade**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the HTTP/1.1 Upgrade-to-WebSocket flow and where the security gate sits.
2. Distinguish a web page's origin from the WebSocket server address, HTTP `Host`, and CORS.
3. Recognize Cross-Site WebSocket Hijacking when browsers automatically attach session cookies.
4. Design an `Origin` allowlist checking exact scheme, hostname, and port; reject `null`, multiple values, or invalid origins per policy.
5. Distinguish authentication options: session cookies, non-browser bearer tokens, one-time tickets, and first-message auth.
6. Enforce authentication and authorization before Netty sends `101`; never block the `EventLoop` during session lookup.
7. Negotiate `Sec-WebSocket-Protocol`: select exactly one token supported by the server and offered by the client, or reject the handshake if a subprotocol is mandatory.
8. Configure `WebSocketServerProtocolHandler` and handle the `HandshakeComplete` event.
9. Manage `Channel` identity, session expiry/revocation, frame limits, ping/pong, close codes, and backpressure.
10. Build a Netty WebSocket server demo with an origin/auth/subprotocol gate and test both positive/negative cases using `EmbeddedChannel`.

## 2. HTTP Upgrade and Where Checks Are Placed

A classic WebSocket handshake uses HTTP/1.1 over TCP, optionally protected by TLS when the URL starts with `wss://`.

The client sends a request:

```http
GET /ws HTTP/1.1
Host: app.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Origin: https://app.example.test
Cookie: session=example-session-value
Sec-WebSocket-Protocol: chat.v2, chat.v1
```

If accepted, the server returns a response of the form:

```http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
Sec-WebSocket-Protocol: chat.v2
```

After `101`, the byte stream is no longer standard HTTP requests/responses. Netty processes **WebSocket frames**, such as `TextWebSocketFrame`, `BinaryWebSocketFrame`, `PingWebSocketFrame`, `PongWebSocketFrame`, and `CloseWebSocketFrame`. Client and server must agree on the selected subprotocol.

### 2.1. Distinguishing Each Check

| Check | Data inspected | Goal |
| --- | --- | --- |
| HTTP method/path | `GET /ws` | Permit only the intended endpoint |
| Valid HTTP Upgrade | `Connection`, `Upgrade`, `Sec-WebSocket-Key`, version | Valid RFC 6455 handshake |
| Origin policy | `Origin` | Prevent unauthorized browser pages from opening connections with cookies |
| Authentication | Session cookie, ticket, or bearer | Identify real principal/session |
| Authorization | Principal, tenant, room/resource | Allow only permitted functionality |
| Subprotocol | `Sec-WebSocket-Protocol` | Agree on an application wire contract |
| Quotas/rate limits | Connections/user/IP, handshake rate | Prevent exhausting FDs/CPU/heap |
| TLS and Host policy | `wss`, certificate, `Host`/SNI | Protect transport, match virtual host |
| Post-handshake | Frames, roles, expiry, backpressure | Keep upgraded sessions under control |

The order should be **reject early, before `101`**. If auth fails, the server can return HTTP `401 Unauthorized`; if Origin is disallowed, `403 Forbidden`; if a mandatory subprotocol fails to match, `400 Bad Request` or another policy-defined response. After `101`, there is no longer a way to return a normal HTTP `401` on that connection; WebSocket close semantics must be used instead.

### 2.2. Processing Flow Diagram

```mermaid
flowchart TD
    A["TCP / TLS (if wss)"] --> B["HttpServerCodec"]
    B --> C["HttpObjectAggregator with body cap"]
    C --> D{"Origin valid and allowed?"}
    D -->|"No"| X["HTTP 403 + close"]
    D -->|"Yes"| E{"Session/token valid?"}
    E -->|"No"| Y["HTTP 401 + close"]
    E -->|"Yes"| F{"Principal authorized for endpoint?"}
    F -->|"No"| Z["HTTP 403 + close"]
    F -->|"Yes"| G{"Subprotocol matches?"}
    G -->|"No"| Q["HTTP 400 + close"]
    G -->|"Yes"| H["WebSocketServerProtocolHandler"]
    H --> I{"Valid RFC 6455 Upgrade?"}
    I -->|"No"| R["HTTP 400/426/close per codec"]
    I -->|"Yes"| J["HTTP 101 + negotiated protocol"]
    J --> K["WebSocket frame pipeline + per-message authorization"]
```

Checking Origin/credentials **does not** replace RFC 6455 validation; let Netty's handshaker verify `Sec-WebSocket-Key`, `Sec-WebSocket-Version`, masking, and wire format per standard.

## 3. What Is Origin? How Does It Differ from Host, WebSocket URL, and CORS?

A web page loaded from `https://portal.example.test/dashboard` has an origin consisting of **scheme, host, effective port**: `https://portal.example.test`. From that page, JavaScript can call:

```javascript
const ws = new WebSocket(
  "wss://socket.example.test/ws",
  ["chat.v2", "chat.v1"]
);
```

In the handshake built by the browser, `Origin` reflects the **origin of the page opening the connection** (`https://portal.example.test` here); `Host` and the target URL reflect the server `socket.example.test`. The two **need not match** when an application intentionally permits cross-origin endpoints.

| Component | Example | What is it used for? |
| --- | --- | --- |
| Page origin | `https://portal.example.test` | Browser context initiating the handshake |
| WebSocket URL | `wss://socket.example.test/ws` | Target service address |
| `Host` | `socket.example.test` | HTTP target authority / virtual host |
| Cookie | `session=...` | Credential the browser may attach automatically |
| Subprotocol | `chat.v2` | Application message protocol version |
| CORS | `Access-Control-Allow-Origin` | Separate mechanism for HTTP fetch/XHR, not a WebSocket origin gate |

### 3.1. CORS Does Not Automatically Protect the WebSocket Handshake

The browser WebSocket API does not use the CORS preflight / `Access-Control-Allow-Origin` model to allow or block a page from connecting as `fetch` does. A page at `https://evil.example` can **attempt to open** `wss://socket.example.test/ws`. If the browser sends the user's cookies and the server accepts the handshake based on cookies **without checking Origin**, the malicious page can interact over the authenticated connection.

Therefore, configuring CORS for a REST API **does not replace** `Origin` checking on WebSocket endpoints. Never treat `Access-Control-Allow-Origin: *` as WebSocket security.

### 3.2. Origin Is a Browser Signal, Not Authentication

Native clients, scripts, and proxies can craft raw HTTP Upgrade requests and send a spoofed `Origin`. A non-browser client can set `Origin: https://portal.example.test` even though it is not running on that page. Thus:

- An Origin allowlist mitigates a class of browser-based attacks (CSWSH).
- Authentication establishes the principal; authorization controls permissions.
- TLS and server certificate validation protect the transport and server identity.
- Origin **does not prove** the user is logged in.

Never write logic like `if (Origin is valid) { allowAllMessages(); }`.

## 4. Cross-Site WebSocket Hijacking (CSWSH)

Suppose a user is logged into `https://portal.example.test`, and the browser holds a session cookie for the WebSocket backend. The user then visits an attacker-controlled page:

```javascript
// Attack model example; shown to understand defensive policy.
const ws = new WebSocket("wss://socket.example.test/ws");
ws.onopen = () => ws.send(
  JSON.stringify({type: "listPrivateMessages"})
);
ws.onmessage = (event) => {
  // The malicious page can read messages if the server
  // accepted the WebSocket session based on the cookie.
};
```

If the cookie is sent under cookie/browser rules and the server fails to check Origin, the attacker can drive the WebSocket session on the user's behalf. Exact exploitability depends on `SameSite`, cookie domain/path, browser behavior, other defenses, and session privileges.

### 4.1. Key Defensive Layers

1. Validate `Origin` against an exact allowlist for browser endpoints.
2. Authenticate the session/token; never rely on Origin alone.
3. Use production-grade cookies: `Secure`, `HttpOnly`, `SameSite`, and narrow `Path`/`Domain` scopes (e.g., `__Host-` cookies when applicable).
4. Enforce authorization on specific resources/rooms/tenants at handshake and on every important message.
5. Rate-limit connection opens, sessions per identity, and message rates.
6. Implement session expiration/revocation on long-lived connections.
7. Never send private data before identity and subprotocol are verified.

**`SameSite` is not a reason to skip Origin checking.** Certain same-site cross-origin scenarios (subdomains), legacy applications, or varying cookie policies can still expose risk; additional nonce/CSRF-style protections may also be needed depending on the threat model.

### 4.2. Which Endpoints May Omit Origin?

Some server-to-server clients, CLIs, or non-browser devices may omit `Origin`. If an endpoint serves browsers only, the safe policy is usually **rejecting missing Origin**. If native clients exist, two clear paths exist:

- Dedicate one endpoint to browsers with Origin allowlist + cookie session; use a separate native endpoint with independent strong auth (e.g., bearer token/mTLS) and its own policy.
- Or allow missing Origin **only when** the client presents another strong auth mechanism and is properly classified; never assume "no Origin → safe."

Never accept `Origin: null` by default. That value appears in browser contexts such as sandboxed/opaque origins; supporting it requires an explicit threat-model decision.

## 5. Checking Origin with an Exact Allowlist

An Origin must be compared by **scheme, host, effective port**, and explicit canonicalization rules. Checks like `startsWith` or `endsWith` are error-prone:

```text
Intended allow:
  https://portal.example.test

Must NOT automatically allow:
  https://portal.example.test.attacker.invalid
  https://notportal.example.test
  http://portal.example.test
  https://portal.example.test:444
  null
  https://portal.example.test@attacker.invalid
```

### 5.1. Correct Delimiters and Effective Port

`https://portal.example.test` has effective port 443. You may accept the same origin written as `https://portal.example.test:443` when canonicalization permits. Conversely, `https://portal.example.test:8443` is a different origin. `http` and `https` are different origins.

In production, use a `URI` parser plus scheme/host/port normalization. If supporting internationalized domain names (IDN), canonicalize domains under a consistent policy; never compare just the last few characters of a host.

### 5.2. Java Example for Checking Origin

```java
import java.net.URI;
import java.util.Locale;
import java.util.Set;

final class OriginPolicy {
    // Canonical scheme://host:effectivePort.
    private final Set<String> allowed;

    OriginPolicy(Set<String> allowed) {
        this.allowed = Set.copyOf(allowed);
    }

    boolean allows(String raw) {
        if (raw == null || raw.isBlank()
                || raw.length() > 512
                || raw.indexOf(',') >= 0
                || "null".equals(raw)) {
            return false;
        }

        try {
            URI uri = URI.create(raw);
            String scheme = uri.getScheme();
            String host = uri.getHost();
            if (scheme == null || host == null
                    || uri.getRawUserInfo() != null
                    || uri.getRawQuery() != null
                    || uri.getRawFragment() != null
                    || (uri.getRawPath() != null
                        && !uri.getRawPath().isEmpty())) {
                return false;
            }
            String s = scheme.toLowerCase(Locale.ROOT);
            String h = host.toLowerCase(Locale.ROOT);
            if (!s.equals("https") && !s.equals("http")) {
                return false;
            }
            int port = uri.getPort();
            if (port < 0) {
                port = s.equals("https") ? 443 : 80;
            }
            return allowed.contains(s + "://" + h + ":" + port);
        } catch (IllegalArgumentException invalid) {
            return false;
        }
    }
}
```

Example configuration:

```java
OriginPolicy policy = new OriginPolicy(Set.of(
    "https://portal.example.test:443",
    "https://admin.example.test:443"
));

assert policy.allows("https://portal.example.test");
assert !policy.allows(
    "https://portal.example.test.attacker.invalid");
```

This sample primarily illustrates scheme/host/port matching and input bounds. For deployments with IPv6/IDN, complex proxies, or nonstandard schemes, design a tested canonical form; never populate allowlist entries from arbitrary client-supplied data.

### 5.3. Checking Origin Header Count

If an HTTP request contains multiple `Origin` headers or ambiguous values, do not arbitrarily pick the first or middle value. Require **exactly one `Origin` header** with one valid value for browser endpoints and reject everything else.

```java
List<String> origins =
    request.headers().getAll(HttpHeaderNames.ORIGIN);

if (origins.size() != 1 || !originPolicy.allows(origins.get(0))) {
    // HTTP 403, do not Upgrade.
}
```

`Host`/`Forwarded`/`X-Forwarded-Host` headers in reverse-proxy environments also need clear trust boundaries; never dynamically build an origin allowlist by trusting arbitrary client-sent headers.

### 5.4. TLS and wss://

In production, WebSockets carrying cookies/tokens should use `wss://`. The browser `Origin` will still normally carry the `https://` scheme of the web page, **not** `wss://`. An HTTPS origin allowlist does not remove the need for client-side TLS certificate verification.

## 6. Authenticating Before HTTP Upgrade

WebSocket starts with an initial HTTP handshake, so authentication can occur **before returning `101`**. For browsers, the JavaScript `WebSocket` API does not let applications attach an arbitrary `Authorization` header as `fetch` does. Hence session cookies, one-time tickets issued over HTTPS, or post-connect auth messages are common options depending on architecture.

| Auth method | Browser WebSocket JS | Pros | Risks / considerations |
| --- | --- | --- | --- |
| Cookie-backed session | Browser can send valid cookies automatically | Integrates with login sessions | CSWSH, SameSite, session expiry, CSRF-style policy |
| `Authorization: Bearer` | Native clients usually support; standard JS WebSocket cannot set custom headers | Explicit credential | Browser compatibility, token lifetime, logging |
| One-time short-lived ticket | Obtained beforehand over HTTPS then used per contract | Limits credential lifetime in Upgrade | Ticket replay/expiry, URI/log leaks if placed in query |
| First-message authentication | Supported by browsers | Needs no custom headers | Upgrade opens before auth; must block all business actions until authenticated |
| Mutual TLS (mTLS) | Depends on client/deployment | Machine identity, strong for service-to-service | Does not replace user-level authz, cert management |
| `Sec-WebSocket-Protocol` carrying token | Browsers can send this value | Should not be used for credentials | Token appears in protocol negotiation/logs/responses; misuse of header |

### 6.1. Cookie Sessions: Authentication Differs from Authorization

A `session=...` cookie is only a reference credential. The server must verify it exists, has not expired, has not been revoked, and binds to the right identity/tenant. Then it must still check that the user has permission to open `/ws` and execute specific actions like `joinRoom`, `publish`, or `subscribe`.

Do not accept a cookie merely because it is named `session` or looks like a UUID. Do not keep a copy of the raw session token in metrics, exception traces, or Channel attributes when a safer internal principal/session ID suffices.

### 6.2. If Authentication Needs Database/Redis Lookups

Never run synchronous JDBC or blocking Redis waits on the Netty `EventLoop`. An async design:

```text
FullHttpRequest arrives at gate
  → fast Origin/header/cap checks on EventLoop
  → start async session lookup (with timeout)
  → retain request / establish clear owner
  → callback returns to EventLoop
  → if auth OK: forward request to WebSocket handshaker
  → if auth FAIL: HTTP 401/403 + release request
  → if Channel closes/cancels/times out: release exactly once
```

The sample code later uses an **in-memory demo validator** to avoid blocking and illustrate the HTTP gate. With a real session store, use a state machine ensuring only one handshake proceeds, guarding against races with `channelInactive`, and returning quotas/ref counts cleanly on all error paths.

### 6.3. Tokens in URL Queries

A browser can open `wss://host/ws?ticket=...`, yet URLs can leak into access logs, reverse-proxy telemetry, browser-history tools, tracing, and error reports. If a URI ticket is unavoidable, make it **extremely short-lived, single-use, bound to user/session/audience and TLS**, and redact it from logs. Never pass long-lived bearer tokens in URLs.

### 6.4. First-Message Auth Must Not Unlock Permissions Early

If authentication occurs only in the first WebSocket message, the server already sent `101` before knowing the identity. Therefore it must lock publish/subscribe, apply strict unauthenticated quotas, enforce an auth deadline, and close on invalid tokens; never push private data during the waiting window.

## 7. Subprotocol Negotiation: Sec-WebSocket-Protocol

WebSocket is a transport for **frames**; RFC 6455 itself does not prescribe JSON schemas, message types, or business semantics. Application subprotocols define how both sides interpret payloads.

A client may send:

```http
Sec-WebSocket-Protocol: chat.v2, chat.v1
```

The server replies with **at most one** protocol that the client offered and the server supports:

```http
Sec-WebSocket-Protocol: chat.v2
```

### 7.1. Protocol Selection Rules

- Each token is an application subprotocol name with specific semantics.
- The server may select only a name present in both what the client **offered** and what the server **supports**.
- Never return a value outside the list sent by the client.
- If selecting no subprotocol, the server may omit the header in `101` when the application permits "no subprotocol."
- If the application **requires** a subprotocol to interpret frames, **reject the handshake before `101`** when there is no intersection.
- Tokens are case-sensitive per protocol semantics; do not silently rewrite `chat.v1` into `CHAT.V1` and treat them as equivalent.
- Never use subprotocol as a login session, authentication token, secret, or authorization grant.

The client learns the selected protocol via `ws.protocol` in browsers.

### 7.2. Subprotocol Differs from Version and Extensions

| Header | Role |
| --- | --- |
| `Sec-WebSocket-Version: 13` | WebSocket framing/handshake version per RFC 6455 |
| `Sec-WebSocket-Protocol: chat.v2` | Application subprotocol layered above WebSocket frames |
| `Sec-WebSocket-Extensions: permessage-deflate` | Frame/payload extensions, e.g., compression |
| `Origin` | Browser context origin, used in origin policy |
| `Cookie` / `Authorization` | Credentials for authentication |

For instance, `chat.v2` may define JSON:

```json
{"type":"join","room":"team-42"}
```

while `chat.v1` has an older schema. If the two versions genuinely differ, the server must route/parse according to the negotiated protocol rather than labeling `chat.v2` and parsing with the v1 schema.

### 7.3. A Server Requiring a Subprotocol

Suppose the server supports `chat.v2` and `chat.v1`:

| Client offers | Expected result |
| --- | --- |
| `chat.v2` | Select `chat.v2` |
| `chat.v1` | Select `chat.v1` |
| `chat.v1, chat.v2` | Select one shared protocol per policy/implementation |
| `unknown.v1, chat.v2` | May select `chat.v2` if policy allows unknown alternatives |
| `unknown.v1` | Reject because there is no intersection |
| Header absent | Reject if subprotocol is mandatory |
| `CHAT.V2` | Do not treat as `chat.v2` if only lowercase tokens are supported |
| Empty, duplicate, or malformed values | Reject per strict input policy |

A gate can enforce a **stricter** policy than the RFC: e.g., accepting only supported names, disallowing unknown alternatives, or disallowing two header values. Document this policy clearly to avoid unnecessary interoperability bugs.

### 7.4. Server Preference vs. Client Preference

Do not assume Netty's handler always picks according to server preference if the client sends a different order. If deterministic priority is required (e.g., always picking v2 when both are offered), inspect and verify the selection algorithm in your Netty version or implement tested negotiation logic. The invariant is that the protocol returned in `101` **must be in the client's offered list**.

## 8. Relevant Netty APIs

Netty 4.1.x provides common components:

| Component | Responsibility |
| --- | --- |
| `HttpServerCodec` | Parses HTTP/1.1 Upgrade request, encodes HTTP handshake response |
| `HttpObjectAggregator` | Combines HTTP start-line/headers/body into `FullHttpRequest` |
| Custom security gate | Validates Origin, session, authorization, and subprotocol offers before handshake |
| `WebSocketServerProtocolConfig` | Configures path, supported subprotocols, timeouts, max frame size, extensions |
| `WebSocketServerProtocolHandler` | Performs WebSocket handshake and handles control behaviors per config |
| `WebSocketServerProtocolHandler.HandshakeComplete` | Event containing URI, headers, and selected subprotocol |
| `WebSocketFrameAggregator` | Assembles fragmented WebSocket frames into a message with a limit |
| `SimpleChannelInboundHandler<TextWebSocketFrame>` | Processes application text messages |
| `Channel.attr(AttributeKey)` | Stores verified identity and protocol on the connection |
| `ChannelFutureListener` | Handles asynchronous write completion/closure |
| `IdleStateHandler` | Detects idle per policy; does not replace session expiry |

### 8.1. Pipeline Order to Maintain

```java
pipeline
    .addLast("http", new HttpServerCodec())
    .addLast("aggregate", new HttpObjectAggregator(8192))
    .addLast("security", new OriginAuthGate(...))
    .addLast("ws", new WebSocketServerProtocolHandler(config))
    .addLast("frameAggregate", new WebSocketFrameAggregator(16384))
    .addLast("application", new ChatFrameHandler());
```

This is the design: the gate sits **before `WebSocketServerProtocolHandler`** so it can reject with HTTP 401/403/400 prior to `101`. Placing the gate only after `WebSocketServerProtocolHandler` to inspect text frames means the connection is already upgraded; at that point you cannot reject with an HTTP status and unauthenticated sessions can consume WebSocket resources.

### 8.2. Aggregators and Data Limits

`HttpObjectAggregator(8192)` caps the **HTTP handshake request content** being assembled, not total WebSocket frames after Upgrade. `WebSocketServerProtocolConfig.maxFramePayloadLength(16384)` caps single-frame payloads handled by the codec, while **message fragmentation** needs `WebSocketFrameAggregator` or an application-level cumulative cap.

`WebSocketFrameAggregator(16384)` is useful when the application processes whole text messages; never buffer massive binary/file streams unboundedly. Post-handshake, enforce per-user and per-Channel quotas, inbound/outbound byte limits, auth expiry, and rate limits—not merely a single max frame size.

## 9. Gate Design: Validate First, Forward Only Approved Requests

We want to guarantee every `FullHttpRequest` reaching the WebSocket handshake handler has passed:

1. Correct endpoint/method.
2. Valid Origin allowlist and header syntax.
3. Valid, unexpired session cookie/ticket.
4. Permission to access the WebSocket endpoint.
5. At least one server-supported subprotocol.
6. Connection and handshake admission quotas.

**Crucial for Netty reference counting:** A `FullHttpRequest` is reference-counted. If the gate **forwards** the request with `ctx.fireChannelRead(msg)`, it transfers ownership down the pipeline and **must not release** it in the gate. If the gate **rejects** the request and does not forward it, it must release the inbound object exactly once.

### 9.1. Why Use ChannelInboundHandlerAdapter?

`SimpleChannelInboundHandler<FullHttpRequest>` auto-releases after `channelRead0` by default. Calling `ctx.fireChannelRead(request)` inside it without calling `retain()` or disabling autoRelease leaves the downstream handshaker seeing a released object or triggering a double-release.

Using `ChannelInboundHandlerAdapter` keeps ownership explicit:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (!(msg instanceof FullHttpRequest)) {
        ctx.fireChannelRead(msg); // WebSocket frames after Upgrade.
        return;
    }

    FullHttpRequest request = (FullHttpRequest) msg;
    if (approved(request)) {
        ctx.fireChannelRead(request); // Transfer ownership down to ws.
    } else {
        ReferenceCountUtil.release(request); // Gate owns rejected request.
        rejectWithHttpResponse(ctx);
    }
}
```

In real code, ensure the reject path never sends two responses, never retains raw credentials, and never performs blocking operations on the EventLoop.

### 9.2. Storing Session Identity in Channel Attributes

Once authenticated, you can store a verified principal in an attribute:

```java
static final AttributeKey<String> PRINCIPAL =
    AttributeKey.valueOf("ws.principal");

ctx.channel().attr(PRINCIPAL).set(verifiedUserId);
```

Store a safe **principal** or session reference, not the raw token. Attributes belong to a Channel, fitting a WebSocket connection; still, every action must be authorized per resource/tenant, because authentication does not grant permission to do everything.

### 9.3. Enforcing the Actually Selected Subprotocol

Before the handshake, the gate can record the set of subprotocols offered by the client. After the handshake, listen for:

```java
if (evt instanceof WebSocketServerProtocolHandler.HandshakeComplete) {
    WebSocketServerProtocolHandler.HandshakeComplete done =
        (WebSocketServerProtocolHandler.HandshakeComplete) evt;

    String selected = done.selectedSubprotocol();
    // Must belong to both client-offered and server-supported sets.
}
```

This event lets the application record the **negotiated result**, rather than trusting only the client's offered header. If no protocol was selected on an endpoint that requires one, close the connection per policy and disallow business messages.

## 10. Netty Server Example: Origin + Cookie + Subprotocol Before Upgrade

This is a **loopback demo** illustrating the validation sequence and ownership. The server binds only to `127.0.0.1:9108`, permits Origin `http://localhost:3000`, and requires a `session` cookie matching a test token supplied via the `WS_DEMO_SESSION` environment variable. **Never use this static shared token as a production auth mechanism**: real systems require a session store/identity provider with expiration, revocation, tenant binding, and auditing; real endpoints use `wss://` and cookies with `Secure`, `HttpOnly`, and `SameSite` per policy.

The demo requires exactly one `Sec-WebSocket-Protocol` header whose tokens are strictly from `chat.v2`/`chat.v1`. If there is no intersection or an unknown token appears, it rejects the HTTP Upgrade. This is the **demo's strict allowlist policy**; real products may allow clients to offer extra unsupported tokens and select a common one, provided RFC 6455 is respected.

### 10.1. Pipeline Layout

```text
NioServerSocketChannel (TCP listening)
  └── child NioSocketChannel
       ├── HttpServerCodec
       ├── HttpObjectAggregator (handshake request <= 8192 bytes)
       ├── OriginAuthGate
       │     ├── exact Origin allowlist
       │     ├── demo cookie session verification
       │     ├── require shared subprotocol token
       │     └── Principal/Offered stored in Channel attrs
       ├── WebSocketServerProtocolHandler
       │     ├── RFC 6455 handshake/101, ping/close
       │     └── selected subprotocol
       ├── WebSocketFrameAggregator (max message = 16384 bytes)
       └── ChatFrameHandler
             ├── verify HandshakeComplete event
             ├── TextWebSocketFrame → validated response
             └── authorization and limits per message
```

Depending on Netty config, `WebSocketServerProtocolHandler` handles certain control frames itself. The business handler must still define policies for non-text frames, fragmentation, and close events.

### 10.2. Code: SecureWebSocketServer.java

To keep the code self-contained, the sample below places the allowlist, session verifier, security gate, and frame handler in one Java class. It requires Java 11+ and Netty 4.1.x.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.http.DefaultFullHttpResponse;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.FullHttpResponse;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpHeaderValues;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpResponseStatus;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.HttpUtil;
import io.netty.handler.codec.http.HttpVersion;
import io.netty.handler.codec.http.cookie.Cookie;
import io.netty.handler.codec.http.cookie.ServerCookieDecoder;
import io.netty.handler.codec.http.websocketx.CloseWebSocketFrame;
import io.netty.handler.codec.http.websocketx.PingWebSocketFrame;
import io.netty.handler.codec.http.websocketx.PongWebSocketFrame;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketCloseStatus;
import io.netty.handler.codec.http.websocketx.WebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketFrameAggregator;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolConfig;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;
import io.netty.util.AttributeKey;
import io.netty.util.ReferenceCountUtil;

import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

public final class SecureWebSocketServer {
    private static final int PORT = 9108;
    private static final int MAX_MESSAGE_BYTES = 16 * 1024;

    static final AttributeKey<String> PRINCIPAL =
        AttributeKey.valueOf("demo.ws.principal");
    static final AttributeKey<Set<String>> OFFERED =
        AttributeKey.valueOf("demo.ws.offered");
    static final AttributeKey<String> SELECTED =
        AttributeKey.valueOf("demo.ws.selected");

    public static void main(String[] args) throws Exception {
        String demoToken = System.getenv("WS_DEMO_SESSION");
        if (demoToken == null || demoToken.length() < 32) {
            throw new IllegalStateException(
                "Set WS_DEMO_SESSION to a random demo token "
                + "of at least 32 characters");
        }

        OriginPolicy origins = new OriginPolicy(Set.of(
            "http://localhost:3000"
        ));
        DemoSessionVerifier verifier =
            new DemoSessionVerifier(demoToken);

        WebSocketServerProtocolConfig wsConfig =
            WebSocketServerProtocolConfig.newBuilder()
                .websocketPath("/ws")
                .subprotocols("chat.v2,chat.v1")
                .checkStartsWith(false)
                .allowExtensions(false)
                .maxFramePayloadLength(MAX_MESSAGE_BYTES)
                .handshakeTimeoutMillis(10_000)
                .build();

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        try {
            Channel server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(
                    new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            ch.pipeline()
                                .addLast("http",
                                    new HttpServerCodec(
                                        4096, 8192, 8192))
                                .addLast("aggregate",
                                    new HttpObjectAggregator(8192))
                                .addLast("gate",
                                    new OriginAuthGate(
                                        origins, verifier))
                                .addLast("websocket",
                                    new WebSocketServerProtocolHandler(
                                        wsConfig))
                                .addLast("frames",
                                    new WebSocketFrameAggregator(
                                        MAX_MESSAGE_BYTES))
                                .addLast("app",
                                    new ChatFrameHandler());
                        }
                    })
                .bind("127.0.0.1", PORT)
                .sync() // Only the main thread may wait.
                .channel();

            System.out.println("Demo WebSocket: ws://localhost:"
                + PORT + "/ws");
            server.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    static final class OriginPolicy {
        private final Set<String> allowlist;

        OriginPolicy(Set<String> allowlist) {
            this.allowlist = Set.copyOf(allowlist);
        }

        boolean allows(String raw) {
            if (raw == null || raw.isBlank()
                    || raw.length() > 512
                    || raw.indexOf(',') >= 0
                    || "null".equals(raw)) {
                return false;
            }
            try {
                URI uri = URI.create(raw);
                if (uri.getScheme() == null || uri.getHost() == null
                        || uri.getRawUserInfo() != null
                        || uri.getRawQuery() != null
                        || uri.getRawFragment() != null
                        || (uri.getRawPath() != null
                            && !uri.getRawPath().isEmpty())) {
                    return false;
                }
                String s = uri.getScheme().toLowerCase(Locale.ROOT);
                String h = uri.getHost().toLowerCase(Locale.ROOT);
                if (!s.equals("http") && !s.equals("https")) {
                    return false;
                }
                int port = uri.getPort();
                if (port == -1) {
                    port = s.equals("https") ? 443 : 80;
                }
                return allowlist.contains(
                    s + "://" + h + ":" + port);
            } catch (IllegalArgumentException invalid) {
                return false;
            }
        }
    }

    // Demo only! Production needs a real session
    // store/IdP with expiry, revocation, and tenant checks.
    static final class DemoSessionVerifier {
        private final byte[] token;

        DemoSessionVerifier(String expected) {
            token = expected.getBytes(StandardCharsets.UTF_8);
        }

        String authenticate(String presented) {
            if (presented == null || presented.length() > 512) {
                return null;
            }
            byte[] candidate =
                presented.getBytes(StandardCharsets.UTF_8);
            return MessageDigest.isEqual(token, candidate)
                ? "demo-user" : null;
        }
    }

    static final class OriginAuthGate
            extends ChannelInboundHandlerAdapter {
        private final OriginPolicy origins;
        private final DemoSessionVerifier sessions;

        OriginAuthGate(
                OriginPolicy origins,
                DemoSessionVerifier sessions) {
            this.origins = origins;
            this.sessions = sessions;
        }

        @Override
        public void channelRead(
                ChannelHandlerContext ctx, Object msg) {
            if (!(msg instanceof FullHttpRequest)) {
                // After Upgrade, WebSocketFrames pass through.
                ctx.fireChannelRead(msg);
                return;
            }

            FullHttpRequest req = (FullHttpRequest) msg;

            if (!req.decoderResult().isSuccess()) {
                reject(ctx, req, HttpResponseStatus.BAD_REQUEST);
                return;
            }
            if (req.method() != HttpMethod.GET
                    || !"/ws".equals(req.uri())) {
                reject(ctx, req, HttpResponseStatus.NOT_FOUND);
                return;
            }

            List<String> originValues =
                req.headers().getAll(HttpHeaderNames.ORIGIN);
            if (originValues.size() != 1
                    || !origins.allows(originValues.get(0))) {
                reject(ctx, req, HttpResponseStatus.FORBIDDEN);
                return;
            }

            String cookie = sessionCookie(req);
            String principal = sessions.authenticate(cookie);
            if (principal == null) {
                // Cookie-only demo: use 403; if using 401
                // a proper WWW-Authenticate challenge must be provided.
                reject(ctx, req, HttpResponseStatus.FORBIDDEN);
                return;
            }

            Set<String> offered = offeredProtocols(req);
            if (offered == null || offered.isEmpty()) {
                reject(ctx, req, HttpResponseStatus.BAD_REQUEST);
                return;
            }

            // Single point transferring ownership to
            // WebSocketServerProtocolHandler.
            ctx.channel().attr(PRINCIPAL).set(principal);
            ctx.channel().attr(OFFERED).set(offered);
            ctx.fireChannelRead(req);
        }

        private String sessionCookie(FullHttpRequest req) {
            List<String> values =
                req.headers().getAll(HttpHeaderNames.COOKIE);
            if (values.isEmpty() || values.size() > 4) {
                return null;
            }

            String session = null;
            int sessionOccurrences = 0;
            for (String raw : values) {
                if (raw.length() > 4096) {
                    return null;
                }
                // Extra raw cookie-name check since decoder
                // may merge duplicate cookie names.
                for (String pair : raw.split(";")) {
                    String p = pair.trim();
                    int eq = p.indexOf('=');
                    if (eq > 0 && "session".equals(
                            p.substring(0, eq).trim())) {
                        sessionOccurrences++;
                    }
                }
                for (Cookie cookie :
                        ServerCookieDecoder.STRICT.decode(raw)) {
                    if ("session".equals(cookie.name())) {
                        if (session != null) {
                            return null; // Reject duplicates.
                        }
                        session = cookie.value();
                    }
                }
            }
            return sessionOccurrences == 1 ? session : null;
        }

        private Set<String> offeredProtocols(
                FullHttpRequest req) {
            // Strict demo: exactly one header and only
            // the two defined tokens.
            List<String> values = req.headers()
                .getAll("Sec-WebSocket-Protocol");
            if (values.size() != 1
                    || values.get(0).length() > 128) {
                return null;
            }

            String[] tokens = values.get(0).split(",", -1);
            if (tokens.length < 1 || tokens.length > 2) {
                return null;
            }
            Set<String> result = new HashSet<>();
            for (String item : tokens) {
                String token = item.trim();
                if (!"chat.v1".equals(token)
                        && !"chat.v2".equals(token)) {
                    return null;
                }
                if (!result.add(token)) {
                    return null; // Duplicate token.
                }
            }
            return Set.copyOf(result);
        }

        private void reject(
                ChannelHandlerContext ctx,
                FullHttpRequest req,
                HttpResponseStatus status) {
            // Do not forward: gate owns the rejected inbound request.
            ReferenceCountUtil.release(req);

            byte[] body = "WebSocket handshake rejected\n"
                .getBytes(StandardCharsets.UTF_8);
            FullHttpResponse response = new DefaultFullHttpResponse(
                HttpVersion.HTTP_1_1,
                status,
                Unpooled.wrappedBuffer(body));
            response.headers().set(
                HttpHeaderNames.CONTENT_TYPE,
                "text/plain; charset=utf-8");
            response.headers().set(
                HttpHeaderNames.CACHE_CONTROL, "no-store");
            response.headers().set(
                HttpHeaderNames.CONNECTION,
                HttpHeaderValues.CLOSE);
            HttpUtil.setContentLength(response, body.length);

            ctx.writeAndFlush(response)
                .addListener(ChannelFutureListener.CLOSE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            ctx.close();
        }
    }

    static final class ChatFrameHandler
            extends SimpleChannelInboundHandler<WebSocketFrame> {
        @Override
        public void userEventTriggered(
                ChannelHandlerContext ctx, Object evt) {
            if (evt instanceof WebSocketServerProtocolHandler
                    .HandshakeComplete) {
                WebSocketServerProtocolHandler.HandshakeComplete done =
                    (WebSocketServerProtocolHandler.HandshakeComplete) evt;

                String selected = done.selectedSubprotocol();
                Set<String> offered =
                    ctx.channel().attr(OFFERED).get();
                String principal =
                    ctx.channel().attr(PRINCIPAL).get();

                if (principal == null || selected == null
                        || offered == null
                        || !offered.contains(selected)) {
                    // After 101 only WebSocket close exists, not HTTP 401.
                    ctx.close();
                    return;
                }
                ctx.channel().attr(SELECTED).set(selected);
            }
            ctx.fireUserEventTriggered(evt);
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, WebSocketFrame frame) {
            String principal =
                ctx.channel().attr(PRINCIPAL).get();
            String protocol =
                ctx.channel().attr(SELECTED).get();

            if (principal == null || protocol == null) {
                close(ctx,
                    WebSocketCloseStatus.POLICY_VIOLATION.code());
                return;
            }

            if (frame instanceof PongWebSocketFrame) {
                return; // May be handled by protocol handler.
            }
            if (frame instanceof PingWebSocketFrame) {
                ctx.writeAndFlush(new PongWebSocketFrame(
                    frame.content().retain()));
                return;
            }
            if (!(frame instanceof TextWebSocketFrame)) {
                close(ctx,
                    WebSocketCloseStatus.INVALID_MESSAGE_TYPE.code());
                return;
            }

            TextWebSocketFrame text =
                (TextWebSocketFrame) frame;

            // FrameAggregator already bounded bytes; still
            // verify size per business policy.
            if (text.content().readableBytes() > MAX_MESSAGE_BYTES) {
                close(ctx,
                    WebSocketCloseStatus.MESSAGE_TOO_BIG.code());
                return;
            }

            String body = text.text();
            // Demo only echoes harmless info. Production
            // must parse schema and authorize each action.
            String response = ("chat.v2".equals(protocol)
                    ? "v2:" : "v1:") + body;

            ctx.writeAndFlush(
                new TextWebSocketFrame(response))
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        private void close(
                ChannelHandlerContext ctx, int code) {
            ctx.writeAndFlush(new CloseWebSocketFrame(
                code, "Policy violation"))
                .addListener(ChannelFutureListener.CLOSE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            ctx.close();
        }
    }
}
```

### 10.3. Notes When Reading the Example

- **Before `101`:** `OriginAuthGate` inspects `FullHttpRequest`, returns HTTP errors, and keeps invalid requests out of the handshaker.
- **Accepted path:** the gate sets principal and offered list in `Channel.attr`, then calls `ctx.fireChannelRead(req)`. That transfers ownership; do not call `release(req)` anymore.
- **Rejected path:** the gate calls `ReferenceCountUtil.release(req)`, builds a new HTTP response, writes it, and closes the Channel.
- **After `101`:** `HandshakeComplete` confirms the selected protocol; the business handler processes frames only once both principal and selected protocol are present.
- **Subprotocols:** the handler returning a `v1:`/`v2:` prefix merely simulates schema dependence. In real systems, instantiate the corresponding parser/schema/version handler.
- **Cookie parser:** the demo parses cookies with `ServerCookieDecoder.STRICT`. Production needs strict policies for duplicate/ambiguous cookie headers, proxy normalization, session expiry/revocation, and logging, plus tests against diverse clients/proxies.
- **Loopback:** the demo server **does not use TLS**. Never send real credentials over `ws://` on public networks. Enable `wss://` and TLS certificate validation in production.
- **SessionVerifier:** comparing a token from an environment variable is solely for testing; never treat a long-lived shared token as a real identity system.
- **Netty API:** when upgrading Netty versions, verify enum/constant names and `WebSocketServerProtocolConfig` builder signatures in your target release and run tests.
- **Non-blocking:** `main` may call `sync()`; the gate and frame handler never call `get()`/`sync()`.

### 10.4. Demo Origin Configuration

`OriginPolicy` normalizes strings into `scheme://host:effectivePort`. Because the browser origin `http://localhost:3000` already includes port 3000, the allowlist entry **must** be `http://localhost:3000` (without repeating the port). That is also the value used in the demo code:

```java
OriginPolicy origins = new OriginPolicy(Set.of(
    "http://localhost:3000"
));
```

With `Origin: http://localhost:3000`, the policy accepts it. In production, configure allowlist entries like `https://portal.example.test:443` for HTTPS pages using canonical scheme/host/port. Origins must be checked against trusted config, never derived from client-sent `Host`/`X-Forwarded-Host`.

## 11. Testing a Browser Client with Subprotocols

Once the demo server is running and a web page is served from `http://localhost:3000`, JavaScript example:

```javascript
const socket = new WebSocket(
  "ws://localhost:9108/ws",
  ["chat.v2", "chat.v1"]
);

socket.addEventListener("open", () => {
  if (!["chat.v1", "chat.v2"].includes(socket.protocol)) {
    socket.close(1002, "Subprotocol mismatch");
    return;
  }
  console.log("Selected subprotocol:", socket.protocol);
  socket.send("hello");
});

socket.addEventListener("message", (event) => {
  console.log("Received:", event.data);
});

socket.addEventListener("close", (event) => {
  console.log("Closed", event.code, event.reason);
});

socket.addEventListener("error", () => {
  console.error("WebSocket connection failed");
});
```

### 11.1. Browser Cannot Set the Demo Cookie Automatically

For the gate to accept, the browser also needs a valid `session` cookie scoped for the target host. A page served on `http://localhost:3000` could receive that cookie from an appropriate demo login route; **do not** try attaching a `Cookie` header via JS—the WebSocket constructor does not allow setting custom request headers.

In production, sensitive cookies should be `HttpOnly` so JavaScript cannot read them, plus `Secure` and `SameSite` as appropriate. The demo does not provide an actual login endpoint; replace it with a protected login flow or test raw HTTP Upgrade with session fixtures in a test environment. Never treat an environment-variable token string as a production credential.

### 11.2. Browser Checks the Negotiated Protocol

`socket.protocol` is the protocol returned by the server, or an empty string if the server chose none. If the client offered subprotocols yet the server returned a token outside that list, the browser normally rejects the handshake per RFC 6455. Still, the app should check `protocol` to select its message codec and avoid sending incompatible schemas.

### 11.3. WebSocket Constructor Has No Custom Authorization Headers

Do not write imaginary code like:

```javascript
// Standard WebSocket API does NOT have this options.headers form.
new WebSocket("wss://socket.example.test/ws", {
  headers: { Authorization: "Bearer ..." }
});
```

If a browser app needs a bearer-based flow, obtain a **one-time ticket** over HTTPS and use a carefully designed and redacted mechanism, or require first-message authentication with tight restrictions before allowing business actions. Native clients can send `Authorization` via their own APIs.

## 12. Choosing Status Codes When Rejecting the Handshake

Before `101`, the server can return HTTP statuses per policy:

| Situation | Suggested response | Notes |
| --- | --- | --- |
| Wrong path | `404 Not Found` | Do not expose excessive endpoint internals |
| Wrong method | `405 Method Not Allowed` or `400` | If 405, include a valid `Allow` header |
| Origin missing/disallowed | `403 Forbidden` | Strict browser endpoint policy |
| Session missing/expired | `403 Forbidden` (cookie-only demo), or `401` with challenge | Per policy; `401` responses need an appropriate `WWW-Authenticate` |
| Principal lacks permission | `403 Forbidden` | Authentication differs from authorization |
| Subprotocol mismatch | `400 Bad Request` or explicit policy | Never send 101 and then receive unintelligible frames |
| Wrong WebSocket version | `426 Upgrade Required` and version header per RFC 6455 | Let Netty's handshaker handle standard handshake |
| Header/frame payload too large | `400`/`413` or close per pipeline policy | Prevent unbounded accumulation |

Never return distinguishing messages like `"token exists but user locked"` or `"session belongs to tenant X"` to anonymous attackers. Never log raw cookies, `Sec-WebSocket-Key`, bearer tokens, or sensitive payloads.

### 12.1. HTTP 403 Is Not a CORS Block

When the server returns 403 due to Origin policy, that is direct enforcement by the WebSocket endpoint. It does not rely on browser CORS preflight or `Access-Control-Allow-Origin`. A non-browser client can spoof Origin to pass this check, yet must still pass authentication/authorization.

### 12.2. Errors Before and After 101

```text
Before Upgrade:
  HTTP 400/401/403/404/426 + close

After Upgrade:
  WebSocket Close frame (1002, 1003, 1008, 1009, ...)
  + close Channel when appropriate
```

Close code `1008` is commonly used for policy violations, `1009` for message too big, and `1003` for unsupported data. Never send code `1006` on the wire, as it is reserved for reporting abnormal closure rather than a Close frame status. HTTP statuses have no meaning once the protocol has switched to WebSocket.

## 13. Enforcing Per-Message Authorization for Sensitive Actions

Handshake authentication establishes a principal on the Channel, yet a user may be allowed to read room A while forbidden from publishing to room B. Therefore, **never** do:

```java
if (channel.attr(PRINCIPAL).get() != null) {
    allowAnyFrame();
}
```

Standard pattern:

```text
WebSocket Text message:
  parse JSON / binary frame per selected subprotocol
    → validate type + schema + max bytes
    → resolve tenant/room/target from message
    → authorization(principal, action, resource)
    → bounded business dispatch
    → response/result with correlation ID
```

### 13.1. Example Per-Action Permission Check

```java
// PSEUDOCODE: schema and aclService are defined by the application.
Command command = parserFor(selectedProtocol).decode(text);
if (!aclService.can(principal, command.action(),
                    command.resource())) {
    closeOrSendError(WebSocketCloseStatus.POLICY_VIOLATION);
    return;
}
dispatchBounded(command);
```

These methods are application abstractions, not built into Netty. Enforce authorization at message-processing time because roles/ACLs can change after the handshake.

### 13.2. Subprotocol Does Not Grant Permissions

`chat.v2` may indicate the schema supports `type: subscribe`, yet it does not grant permission to subscribe to every chat room. Even when both protocol and user are valid, per-action/per-tenant authorization remains mandatory.

## 14. Session Expiry, Revocation, and Reconnect

WebSockets can outlive the HTTP handshake. **A session accepted when opening the connection does not remain valid forever.** For sensitive applications, design:

- Expiry deadline tied to the session or access token; close with an appropriate WebSocket close code upon expiration.
- Logout/account lock/revocation: close all Channels tied to the affected session or require reauthentication.
- Role/tenant changes: per-action authorization must evaluate current effective state.
- Reauthentication if permitted: temporarily lock sensitive actions, enforce a short deadline, fail-closed.
- Reconnect: re-run all Origin/auth/subprotocol checks; never trust past connection history.
- Cleanup: cancel timers, room subscriptions, pending requests, and retained buffers on `channelInactive`.

```mermaid
stateDiagram-v2
    [*] --> HANDSHAKE
    HANDSHAKE --> REJECTED: Invalid Origin/auth/protocol
    HANDSHAKE --> OPEN: HTTP 101 + principal + selected protocol
    OPEN --> OPEN: Authorized message
    OPEN --> REAUTH: Session nearing expiry
    REAUTH --> OPEN: Reauthentication OK
    REAUTH --> CLOSING: Timeout/revoked
    OPEN --> CLOSING: Logout/overload/policy
    CLOSING --> CLOSED: Close frame + Channel close
    REJECTED --> CLOSED
    CLOSED --> [*]
```

### 14.1. Do Not Infer Session from IP

Multiple users may share an IP behind NAT, and one user may change IPs across VPNs or cellular networks. `remoteAddress()` is useful for network telemetry/limits, not for replacing verified session credentials and identity.

### 14.2. Do Not Block EventLoop When Revalidating

`EventLoop.schedule` works well for lightweight deadlines. If hitting Redis/DB/IdP is required, use an async client or bounded offload, then dispatch the result back to the Channel's EventLoop before mutating state. Cancellation/close callbacks must return quotas and release exactly once.

## 15. Proxies, Host, SNI, and Trust Boundaries

A WebSocket deployment often spans multiple hops:

```text
Browser at https://portal.example.test
         │  wss://socket.example.test/ws
         ▼
Reverse proxy / CDN (TLS termination)
         │  ws://127.0.0.1:9108/ws (trusted internal hop)
         ▼
Netty backend
```

- `Origin` is normally the **source browser origin**, not the Netty backend's IP.
- `Host` is the HTTP target authority/virtual host, not a credential.
- `SNI` and TLS certificate/hostname validation belong to transport security.
- `Forwarded`/`X-Forwarded-Host`/`X-Forwarded-Proto` are trustworthy only when emitted by a configured trusted proxy that overwrites client-supplied values.

Never construct a dynamic origin allowlist from untrusted `Host` or `X-Forwarded-Host` headers. Never treat the fact that a connection arrived from a proxy IP as proof that the end user is authenticated; if relying on proxy-injected auth headers, lock down the network boundary and authenticate the hop.

### 15.1. Separate Environments

```text
Development: http://localhost:3000
Staging:     https://staging-portal.example.test:443
Production:  https://portal.example.test:443
Production:  https://admin.example.test:443
```

Do not carry localhost/staging origins into production without a reviewed reason. Avoid arbitrary wildcard subdomains when subdomains are vulnerable to takeover or belong to other tenants.

## 16. Do Not Conflate Subprotocol, Extensions, and Authentication

| Mechanism | Header | What is negotiated? |
| --- | --- | --- |
| WebSocket protocol version | `Sec-WebSocket-Version` | Wire handshake/framing version, typically 13 |
| Application subprotocol | `Sec-WebSocket-Protocol` | `chat.v1`, `chat.v2`, custom wire contract |
| WebSocket extension | `Sec-WebSocket-Extensions` | E.g., `permessage-deflate` |
| Origin policy | `Origin` | Permitted browser context |
| Session/auth | `Cookie`, `Authorization`, ticket | Principal/session |
| TLS | TLS handshake, SNI | Encryption, server certificate/trust |

### 16.1. Do Not Carry Bearer Tokens in Sec-WebSocket-Protocol

Browsers allow sending `Sec-WebSocket-Protocol` and the server echoes the selected protocol name in the response. Headers routinely appear in proxy logs, tracing, and developer tools. Tokens placed there easily leak and corrupt application protocol semantics. Use short-lived one-time tickets/secure cookies/first-message auth per the analyzed policy instead of turning a protocol ID into a password.

### 16.2. permessage-deflate Needs Its Own Policy

If enabling `Sec-WebSocket-Extensions: permessage-deflate` in the future:

- Verify proper client/server extension negotiation; `chat.v2` does not automatically enable compression.
- Bound **decompressed message bytes**, not only compressed frame bytes.
- Measure per-connection CPU/memory and context-takeover behavior.
- Evaluate length side-channels when compressing secrets alongside attacker-controlled input.
- Test fragmented text/binary frames, cancellations, oversized bodies, and cleanup.

The demo intentionally sets `allowExtensions(false)` to isolate the Origin/auth/subprotocol problem.

### 16.3. Masking Is Not Identity

Client-to-server WebSocket frames must be masked per RFC 6455; server-to-client frames are unmasked. Checking masking is protocol validation—it **does not replace authentication** and does not make a non-browser client's forged Origin trustworthy.

### 16.4. WebSocket over HTTP/2 Is a Different Mechanism

WebSocket over HTTP/2 via extended CONNECT (RFC 8441) does not use HTTP/1.1 `Upgrade` over the exact same pipeline. It requires HTTP/2 stream handlers, `SETTINGS` negotiation, subprotocol validation, and corresponding origin/auth policies. Never copy HTTP/1.1 `WebSocketServerProtocolHandler` onto HTTP/2 and assume it works.

## 17. Limits, Backpressure, and ByteBuf Ownership

After `101`, HTTP `HttpObjectAggregator` no longer bounds WebSocket business frames. Multi-layer protection is needed:

| Resource | Mitigation |
| --- | --- |
| Handshake initial line/headers | `HttpServerCodec` size limits |
| Handshake HTTP body | `HttpObjectAggregator(maxContentLength)` |
| Pending handshake auth | Deadlines, concurrency caps |
| Connections/user | Per-principal/per-tenant quotas |
| Frame payload | `maxFramePayloadLength` |
| Fragmented logical message | `WebSocketFrameAggregator(maxContentLength)` |
| Message schema | JSON depth, field counts, body length |
| Messages/s | Rate limits per principal and Channel |
| Outbound buffer | `Channel.isWritable()`, hard pending byte cap |
| Business I/O | Bounded async executor, never block EventLoop |
| Liveness | Ping/pong, idle & total deadlines |
| Session lifetime | Expiry/revocation |
| Room subscriptions | Max count, cleanup on close |

### 17.1. Do Not Mistake Writability for a Hard Limit

`WriteBufferWaterMark` flips the Channel to unwritable when the outbound queue grows too large, yet does not stop producers automatically. The application must bound pending `ByteBuf`s, pause data producers, and close persistently slow clients. `setAutoRead(false)` does not replace message/in-flight work quotas.

### 17.2. Reference Counting of WebSocketFrame

`TextWebSocketFrame` and `BinaryWebSocketFrame` are `ByteBufHolder`s. `SimpleChannelInboundHandler<WebSocketFrame>` auto-releases inbound frames after the callback by default. Do not keep `frame.content()` in an async task without copying or retaining.

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, WebSocketFrame frame) {
    int n = frame.content().readableBytes();

    if (n > MAX_MESSAGE || !quota.tryReserve(n)) {
        return;
    }

    byte[] snapshot = new byte[n];
    frame.content().getBytes(
        frame.content().readerIndex(), snapshot);

    // Worker owns snapshot; quota is returned exactly once
    // across success, timeout, rejection, or cancellation.
    submitBounded(snapshot);
}
```

`MAX_MESSAGE`, `quota`, and `submitBounded` here are application abstractions, not built-in Netty APIs. If using `retain()` instead of copying, every retain needs one matching release on the proper owner, including on Channel close.

### 17.3. WebSocket Has No Built-in Application ACK

`ctx.writeAndFlush(new TextWebSocketFrame(...))` reports local transport write completion, not that the peer read or processed the business operation. If end-to-end reliability is required, design message IDs, application ACKs, timeouts/deduplication, and bounded pending requests per subprotocol.

## 18. Testing the Origin/Auth/Subprotocol Gate with EmbeddedChannel

`EmbeddedChannel` lets us feed `DefaultFullHttpRequest` directly into `OriginAuthGate` without sockets or an HTTP parser. The goal is verifying **forward vs. reject**, HTTP status, and reference counting. Place the Java test in the same package as `SecureWebSocketServer`; the demo's nested classes have package-private visibility.

### 18.1. Code: WebSocketGateEmbeddedTest.java

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.DefaultFullHttpRequest;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.FullHttpResponse;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpResponseStatus;
import io.netty.handler.codec.http.HttpVersion;

import java.util.Set;

public final class WebSocketGateEmbeddedTest {
    private static final String DEMO_TOKEN =
        "0123456789abcdef0123456789abcdef";

    private static EmbeddedChannel newGate() {
        return new EmbeddedChannel(
            new SecureWebSocketServer.OriginAuthGate(
                new SecureWebSocketServer.OriginPolicy(
                    Set.of("http://localhost:3000")),
                new SecureWebSocketServer
                    .DemoSessionVerifier(DEMO_TOKEN)));
    }

    private static FullHttpRequest request(
            String origin, String session, String protocol) {
        FullHttpRequest req = new DefaultFullHttpRequest(
            HttpVersion.HTTP_1_1, HttpMethod.GET, "/ws");

        if (origin != null) {
            req.headers().set(HttpHeaderNames.ORIGIN, origin);
        }
        if (session != null) {
            req.headers().set(
                HttpHeaderNames.COOKIE, "session=" + session);
        }
        if (protocol != null) {
            req.headers().set(
                "Sec-WebSocket-Protocol", protocol);
        }
        return req;
    }

    private static void expectRejected(
            FullHttpRequest input,
            HttpResponseStatus expected) {
        EmbeddedChannel ch = newGate();
        try {
            ch.writeInbound(input);
            ch.runPendingTasks();

            if (ch.readInbound() != null) {
                throw new AssertionError(
                    "Rejected handshake was forwarded");
            }

            FullHttpResponse response = ch.readOutbound();
            if (response == null) {
                throw new AssertionError("No HTTP rejection");
            }
            try {
                if (!expected.equals(response.status())) {
                    throw new AssertionError(
                        "Expected " + expected
                        + ", got " + response.status());
                }
            } finally {
                response.release();
            }

            if (input.refCnt() != 0) {
                throw new AssertionError(
                    "Rejected input was not released");
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    private static void expectAccepted(FullHttpRequest input) {
        EmbeddedChannel ch = newGate();
        try {
            ch.writeInbound(input);
            FullHttpRequest forwarded = ch.readInbound();

            if (forwarded != input || input.refCnt() != 1) {
                throw new AssertionError(
                    "Ownership was not forwarded once");
            }

            try {
                String principal = ch.attr(
                    SecureWebSocketServer.PRINCIPAL).get();
                if (!"demo-user".equals(principal)) {
                    throw new AssertionError("Missing identity");
                }
            } finally {
                forwarded.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    public static void main(String[] args) {
        expectAccepted(request(
            "http://localhost:3000", DEMO_TOKEN, "chat.v2"));

        expectRejected(request(
            "https://attacker.invalid", DEMO_TOKEN, "chat.v2"),
            HttpResponseStatus.FORBIDDEN);

        expectRejected(request(
            "http://localhost:3001", DEMO_TOKEN, "chat.v2"),
            HttpResponseStatus.FORBIDDEN);

        expectRejected(request(
            "http://localhost:3000", null, "chat.v2"),
            HttpResponseStatus.FORBIDDEN);

        expectRejected(request(
            "http://localhost:3000", "bad", "chat.v2"),
            HttpResponseStatus.FORBIDDEN);

        expectRejected(request(
            "http://localhost:3000", DEMO_TOKEN, "unknown.v1"),
            HttpResponseStatus.BAD_REQUEST);

        expectRejected(request(
            "http://localhost:3000", DEMO_TOKEN, null),
            HttpResponseStatus.BAD_REQUEST);

        System.out.println("Security gate tests passed");
    }
}
```

### 18.2. What the Tests Prove

- Only requests with valid Origin, cookie, and subprotocol are forwarded.
- An Origin with a different scheme/host/port is rejected even with a valid cookie.
- Missing/invalid sessions cannot upgrade.
- Missing or unsupported subprotocols are rejected.
- Rejected `FullHttpRequest` inputs have `refCnt()==0`; accepted inputs have exact ownership for downstream/test.
- Principal is attached to a Channel attribute after authentication.

**Limitation:** This test covers only the security gate, not RFC 6455 `Sec-WebSocket-Accept`, `101`, or frame masking. Add full-pipeline tests next.

### 18.3. Negative Test Cases to Add

```text
Origin absent, "null", empty, or two header values
Origin http://localhost:3000.attacker.invalid
Origin http://localhost:3000@attacker.invalid
Origin https://localhost:3000 (different scheme)
Origin http://localhost:3001 (different port)
Sec-WebSocket-Protocol: CHAT.V2
Sec-WebSocket-Protocol: chat.v2, chat.v2
Empty Sec-WebSocket-Protocol
Cookie with duplicate/ambiguous session
Method POST, URI /ws/other
Oversized credential, oversized header
```

For Origin parsers, also test IPv6, default ports, IDN/punycode, and trusted proxy headers if implemented. Never assume testing a single URL prefix is enough against CSWSH.

## 19. Testing HTTP 101 and Selected Subprotocol

To verify **HTTP Upgrade** properly, pass raw HTTP/1.1 requests through `HttpServerCodec` → `HttpObjectAggregator` → gate → `WebSocketServerProtocolHandler`. Then drain outbound bytes from `EmbeddedChannel` to inspect the HTTP response and `Sec-WebSocket-Protocol`.

### 19.1. Code: WebSocketHandshakeEmbeddedTest.java

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.websocketx.WebSocketFrameAggregator;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolConfig;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;

import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.Set;

public final class WebSocketHandshakeEmbeddedTest {
    private static final String TICKET =
        "0123456789abcdef0123456789abcdef";

    private static EmbeddedChannel newServer() {
        WebSocketServerProtocolConfig config =
            WebSocketServerProtocolConfig.newBuilder()
                .websocketPath("/ws")
                .subprotocols("chat.v2,chat.v1")
                .checkStartsWith(false)
                .allowExtensions(false)
                .maxFramePayloadLength(16 * 1024)
                .handshakeTimeoutMillis(10_000)
                .build();

        return new EmbeddedChannel(
            new HttpServerCodec(),
            new HttpObjectAggregator(8192),
            new SecureWebSocketServer.OriginAuthGate(
                new SecureWebSocketServer.OriginPolicy(
                    Set.of("http://localhost:3000")),
                new SecureWebSocketServer
                    .DemoSessionVerifier(TICKET)),
            new WebSocketServerProtocolHandler(config),
            new WebSocketFrameAggregator(16 * 1024),
            new SecureWebSocketServer.ChatFrameHandler());
    }

    private static String handshake(
            String origin, String token, String subprotocol) {
        return "GET /ws HTTP/1.1\r\n"
            + "Host: localhost:9108\r\n"
            + "Upgrade: websocket\r\n"
            + "Connection: Upgrade\r\n"
            + "Sec-WebSocket-Version: 13\r\n"
            + "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n"
            + "Origin: " + origin + "\r\n"
            + "Cookie: session=" + token + "\r\n"
            + "Sec-WebSocket-Protocol: " + subprotocol + "\r\n"
            + "\r\n";
    }

    private static String collectOutbound(EmbeddedChannel ch)
            throws Exception {
        ByteArrayOutputStream bytes =
            new ByteArrayOutputStream();

        ByteBuf part;
        while ((part = ch.readOutbound()) != null) {
            try {
                byte[] segment = new byte[part.readableBytes()];
                part.readBytes(segment);
                bytes.write(segment);
            } finally {
                part.release();
            }
        }
        return bytes.toString(
            StandardCharsets.ISO_8859_1.name());
    }

    public static void main(String[] args) throws Exception {
        EmbeddedChannel accepted = newServer();
        try {
            accepted.writeInbound(Unpooled.copiedBuffer(
                handshake("http://localhost:3000",
                          TICKET, "chat.v2"),
                StandardCharsets.US_ASCII));
            accepted.runPendingTasks();

            String response = collectOutbound(accepted);
            if (!response.startsWith(
                    "HTTP/1.1 101 Switching Protocols")) {
                throw new AssertionError(
                    "WebSocket Upgrade not accepted");
            }
            if (!response.toLowerCase(Locale.ROOT).contains(
                    "sec-websocket-protocol: chat.v2")) {
                throw new AssertionError(
                    "Wrong selected subprotocol");
            }
        } finally {
            accepted.finishAndReleaseAll();
        }

        EmbeddedChannel forbidden = newServer();
        try {
            forbidden.writeInbound(Unpooled.copiedBuffer(
                handshake("https://attacker.invalid",
                          TICKET, "chat.v2"),
                StandardCharsets.US_ASCII));
            forbidden.runPendingTasks();

            String response = collectOutbound(forbidden);
            if (!response.startsWith(
                    "HTTP/1.1 403 Forbidden")) {
                throw new AssertionError(
                    "Origin policy bypassed");
            }
        } finally {
            forbidden.finishAndReleaseAll();
        }

        System.out.println("Handshake tests passed");
    }
}
```

### 19.2. What the Tests Prove

- Valid requests pass the gate and receive `101 Switching Protocols`.
- `Sec-WebSocket-Protocol` sent by the server matches the client-offered token.
- Requests from disallowed Origins do not receive `101` even with a valid cookie.
- Outbound HTTP bytes are collected across **all** `ByteBuf`s from `EmbeddedChannel` rather than assuming the HTTP codec emits only one buffer.
- The test releases every retrieved `ByteBuf` and drains queued messages on completion.

This is an in-process pipeline test and **does not** verify browser cookie policies, TLS, load balancers, or WebSocket frame masking on real sockets. Those require integration tests.

### 19.3. Testing Non-Matching Protocols

Change `Sec-WebSocket-Protocol` to `unknown.v1`, `CHAT.V2`, or omit the header. The demo gate must reject before `101`. Change it to `chat.v1` and the server must return `chat.v1`, with the application parser using `v1`. If both `v1`/`v2` are sent, measure selection behavior in your exact Netty version rather than guessing untested priority.

### 19.4. Testing Masking and Text Frames over Transport

In integration tests, browsers or compliant WebSocket clients send client-to-server **masked** frames. The server must decode them and reject malformed/unmasked frames when client masking is mandatory. Also verify server-to-client frames are unmasked.

When using `EmbeddedChannel` for frame-level testing, create a client pipeline with a WebSocket frame encoder (with client-side masking) and a server pipeline with the corresponding decoder; pass `ByteBuf`s between both sides and assert text/binary/control semantics. Never construct non-compliant frames by hand and call the result interoperability.

## 20. Real-Network Test Matrix

Tests should run on loopback `ws://` for demos and staging/production-like `wss://` using real browsers and native clients.

| Case | Data / scenario | Result |
| --- | --- | --- |
| Origin allowlist | Browser from permitted page | Handshake succeeds if auth is valid |
| Cross-origin browser | Disallowed page; cookie may still be sent | Rejected before 101 |
| Missing Origin | Native/no Origin hits browser-only endpoint | Rejected per policy |
| `null` Origin | Sandboxed/opaque origin | Rejected unless reviewed exception exists |
| Host suffix spoof | `https://portal.example.test.evil.invalid` | Rejected |
| Scheme/port mismatch | HTTP instead of HTTPS, wrong port | Rejected |
| Duplicate Origin headers | Two headers or invalid list | Rejected |
| Valid session | Valid cookie, unexpired | Principal attr set, eligible to upgrade |
| Missing/invalid/expired session | Cannot authenticate | Rejected before 101 |
| Session revoked while open | Logout or revoke | Close or reauthenticate per policy |
| Slow auth store | Timeout/rejection | Never block EventLoop, clean up |
| No subprotocol | Missing `Sec-WebSocket-Protocol` | Rejected when protocol is mandatory |
| Unknown-only subprotocol | `other.v1` | No 101 |
| Supported offer | `chat.v1` or `chat.v2` | Selects exactly one offered protocol |
| Case mismatch | `CHAT.V2` | Not treated as `chat.v2` under strict policy |
| Invalid WebSocket key/version | Malformed RFC 6455 | Netty rejects handshake |
| Oversized frame | Exceeds maxFrame or max logical message | Close 1009 / reject per policy |
| Fragmented text | Text + continuation frames | No dropped bytes, within cap |
| Unmasked client frame | Protocol violation | Rejected per decoder policy |
| Ping/Pong | Heartbeat from client/server | Proper response/timeout policy |
| Unauthorized business action | User joins forbidden room | Reject/close, leak no data |
| Rate flood | Exceeds messages/s | Throttle/drop/close with quota |
| Slow receiver | Server sends fast, client reads slowly | Bounded queues, backpressure |
| Reconnect | Close then reconnect | Revalidate Origin/auth/subprotocol |
| Invalid TLS certificate | Browser/native client | Never bypass certificate validation |
| Proxy Upgrade | WebSocket-capable reverse proxy | Headers/connection lifecycle intact |
| HTTP/2 extended CONNECT | If RFC 8441 enabled | Test dedicated handler, do not assume Upgrade |
| Shutdown | Channels holding subscriptions/timers | Clean up without leaks |

### 20.1. Protecting Against Half-Open States

WebSocket ping/pong checks liveness, yet does not replace overall session deadlines. A connection may keep sending valid pings while performing unauthorized actions. Monitor heartbeats, authentication lifetimes, and action authorization together.

### 20.2. Avoid Relying on IP for Security Policy

When running behind a proxy, `remoteAddress()` is usually the proxy's address. Rate limiting must account for trusted proxy configs and identity/sessions. Never allow Origin solely because a proxy added headers while ignoring that clients can spoof Origin themselves.

### 20.3. When Browsers Do Not Send Cookies as Expected

Check cookie `Domain`, `Path`, `SameSite`, `Secure`, `ws://` vs. `wss://`, cross-site context, and browser policies. Do not fix it by disabling Origin checks or moving long-lived session tokens into query strings. If legitimate cross-site access is needed, design a vetted, threat-reviewed ticket/auth contract.

## 21. Observability and Alerting

Record security-gate and handshake outcomes **without secrets**. Useful metrics:

| Metric | Purpose |
| --- | --- |
| `ws_handshake_attempts_total{result="accepted"}` | Accepted Upgrade rate |
| `ws_handshake_rejected_total{reason="origin"}` | Requests blocked by Origin policy |
| `ws_handshake_rejected_total{reason="auth"}` | Failed authentications |
| `ws_handshake_rejected_total{reason="subprotocol"}` | Failed protocol negotiations |
| `ws_handshake_latency_seconds` | Duration from HTTP GET to 101/reject |
| `ws_connections_active{protocol="chat.v2"}` | Active connections per selected subprotocol |
| `ws_messages_received_total{type=...}` | Validated message types |
| `ws_messages_rejected_total{reason=...}` | Schema/authorization/quota rejections |
| `ws_frames_too_large_total` | Oversized frames/messages |
| `ws_outbound_pending_bytes` | Backpressure/memory pressure |
| `ws_connection_duration_seconds` | Connection lifetime |
| `ws_session_revocations_total` | Disconnects due to session revocation |
| `ws_close_total{code=...}` | WebSocket close reasons |

### 21.1. Do Not Log Raw Credentials

Avoid logging raw `Cookie`, `Authorization`, one-time tickets, WebSocket bodies, identity secrets, or full URLs carrying query tokens. Metric labels must stay low-cardinality—like `originPolicy="allowed/denied"`, `subprotocol="chat.v1/chat.v2"`, `errorClass`—never raw sessions, users, or IPs.

### 21.2. Abnormal Operational Signals

A spike in `origin_reject` can indicate CSWSH probing or a frontend origin misconfiguration. Rising `auth_reject` can indicate expired sessions, cookie scope issues, or attacks. Rising `subprotocol_reject` after a deploy typically signals frontend/backend version mismatch. Distinguish security incidents from rollout mismatches before changing policy.

### 21.3. Do Not Make Origin Allowlists Silent Configuration

At deploy time, log the **normalized Origin allowlist** as non-sensitive metadata, config revision, and supported subprotocol versions. Run staging integration tests verifying the real frontend origin is allowed rather than disabling checks to unblock traffic.

## 22. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming CORS protects WebSockets | CSWSH still possible | Enforce Origin allowlist at WS handshake |
| Accepting Origin just because the header exists | Attacker sites still connect | Exact comparison of scheme/host/port |
| Checking Origin with `startsWith` | Suffix spoofing | Parse URI and canonicalize |
| Allowing any Origin with session cookies | Cross-site actions/reads via cookies | Strict browser allowlist |
| Treating Origin as authentication | Native clients can spoof Origin | Session/token/mTLS + authorization |
| Allowing `Origin: null` by default | Unexpected opaque origins | Reject unless explicit policy |
| Trusting client-supplied `X-Forwarded-Host` | Origin allowlist bypass | Trust only configured trusted proxies |
| Checking only that a cookie is present | Accepts fake/expired sessions | Verify expiry/revocation/tenant |
| Using JS WebSocket with nonexistent custom `Authorization` header | Client fails to run | Use cookie or ticket flow |
| Putting bearer tokens in `Sec-WebSocket-Protocol` | Leaks/logs, breaks protocol meaning | Separate token channel |
| Putting long-lived tokens in URL query | Leaks in logs/traces | One-time ticket + redaction if needed |
| Authenticating only after 101 while allowing business frames | Leaks data to unauthenticated clients | Gate before Upgrade or locked state |
| Upgrading unknown-only subprotocols anyway | No agreed payload format | Reject if protocol is mandatory |
| Returning a protocol not offered by the client | Browser/peer rejects handshake | Pick from intersection |
| Treating `chat.v2` as an authorization grant | Unauthorized actions | Per-message authorization |
| Gate releasing a forwarded request | Use-after-release/double release | One owner, clear forward/reject paths |
| Holding `ByteBuf` past auto-release | Leaks/`IllegalReferenceCountException` | Snapshot/retain with cleanup |
| Using `HttpObjectAggregator` as WebSocket frame cap | Frame flooding | `WebSocketFrameAggregator` + quotas |
| Forgetting session expiry on long-lived connections | Revoked users keep connections open | Expiry/revocation/reauth |
| Enabling `permessage-deflate` without decoded quotas | Memory/CPU abuse | Compression policies/limits |
| Sending HTTP 401 after 101 | Wrong-protocol HTTP bytes on wire | WebSocket close frame |
| Skipping TLS certificate verification | MITM steals credentials/sessions | WSS + verify trust/SNI/hostname |
| Testing only with `EmbeddedChannel` | Misses browser cookies/proxies/TLS | Write integration tests |

## 23. Practical Exercises

**Exercise 1 — Origin exact match.** Create an allowlist for `https://portal.example.test:443` and test allowed/disallowed cases: default port, different scheme, domain suffix, userinfo, null/missing, duplicate Origin.

**Exercise 2 — CSWSH threat model.** Diagram a logged-in browser while an attacker site calls the WebSocket server. Show when cookies can be sent and where the Origin gate blocks access.

**Exercise 3 — CORS differs from WebSocket.** Explain why `Access-Control-Allow-Origin` on a REST endpoint cannot replace `Origin` checking in the WS handshake.

**Exercise 4 — Gate before Upgrade.** Use `ChannelInboundHandlerAdapter` and `FullHttpRequest` to return HTTP 403 ahead of `WebSocketServerProtocolHandler` on invalid Origin; test that no `101` is emitted.

**Exercise 5 — Ownership.** Attempt forwarding a request from an auto-releasing `SimpleChannelInboundHandler<FullHttpRequest>` without calling `retain` and observe the failure in tests. Fix with `ChannelInboundHandlerAdapter` or proper ownership transfer.

**Exercise 6 — Session cookie.** Replace `DemoSessionVerifier` with a `SessionVerifier` interface reading an async session cache with expiry/revocation/tenant checks without blocking the EventLoop.

**Exercise 7 — Browser credentials.** Explain how browser JS WebSocket uses session cookies and why it cannot set a custom `Authorization` header as `fetch` does.

**Exercise 8 — One-time ticket.** Design a ticket with very short expiry, single-use nonce, audience, and log redaction. Analyze the trade-offs if the ticket travels via query string.

**Exercise 9 — Mandatory subprotocol.** Server supports `chat.v2,chat.v1`; test `chat.v2`, `chat.v1`, unknown-only, missing, duplicates, and case mismatches.

**Exercise 10 — Selection order.** Client offers `chat.v1,chat.v2` and vice versa. Verify which protocol the server handler chooses in your Netty version rather than guessing.

**Exercise 11 — HandshakeComplete.** Use `WebSocketServerProtocolHandler.HandshakeComplete` to record the selected protocol in a Channel attribute; ensure the business handler processes no text frames before authentication.

**Exercise 12 — Role authorization.** Implement `joinRoom`, `publish`, `subscribe` with ACLs by principal/tenant/room. Test a valid user attempting an unauthorized action.

**Exercise 13 — Session revocation.** Open a WebSocket, log out over HTTPS, emit a revoke signal; server closes the connection or enforces reauth within a deadline.

**Exercise 14 — Slow auth store.** Simulate a slow Redis lookup; use an async callback with timeout, `channelInactive` race cleanup, and a cap on pending handshakes.

**Exercise 15 — Fragmentation.** Send fragmented text frames whose combined payload exceeds the cap; verify the server closes per policy without accumulating `ByteBuf`s infinitely.

**Exercise 16 — Masking.** Send an unmasked client frame in a transport test; assert the decoder handles the protocol violation properly.

**Exercise 17 — Backpressure.** Slow-reading client, server sending 10,000 responses; use a hard pending byte cap and `channelWritabilityChanged` to avoid OOM.

**Exercise 18 — WebSocket compression.** Test `permessage-deflate` in a lab, cap decoded bytes, and assess length side-channels with secret + attacker text.

**Exercise 19 — Reverse proxy.** Deploy behind a trusted proxy, validate Origin, Host, SNI, Forwarded headers, and Upgrade; verify no spoofing from direct clients.

**Exercise 20 — WebSocket over HTTP/2.** Compare HTTP/1.1 Upgrade with RFC 8441 extended CONNECT, identifying which handlers/SETTINGS need dedicated verification.

**Exercise 21 — Security dashboard.** Measure 101s, rejections by origin/auth/subprotocol, active connections, frame-size rejections, close codes, and memory pressure without leaking credentials in labels.

**Exercise 22 — Reconnect.** Client reconnects with an expired cookie and an older protocol version; server must re-run the gate and reject if it fails the contract.

## 24. Self-Check Questions

1. Does `Origin` in a WebSocket handshake refer to the source page or the target WebSocket URL?
2. Must `Host` and `Origin` be identical?
3. Does browser WebSocket enforce CORS preflight like fetch/XHR?
4. Under what conditions does CSWSH occur?
5. Why does a `SameSite` cookie not replace an Origin allowlist?
6. Why is an Origin sent by a native client not proof of identity?
7. Why is `startsWith("https://portal.example")` unsafe?
8. Why must scheme and effective port be compared?
9. Should `Origin: null` be accepted by default?
10. When should a browser-only endpoint reject missing Origin?
11. Can browser WebSocket JS set a custom `Authorization` header?
12. What checks does a cookie-based session need beyond cookie presence?
13. If an auth lookup needs a synchronous DB call, may it run on the EventLoop?
14. Why authenticate before `101` whenever possible?
15. How do `Sec-WebSocket-Version`, `Sec-WebSocket-Protocol`, and `Sec-WebSocket-Extensions` differ?
16. Can the server return a subprotocol not in the client's offered list?
17. When may the server omit the selected subprotocol header, and when must it reject?
18. What does `HandshakeComplete` help confirm?
19. Why is `chat.v2` not an authorization grant?
20. When a `FullHttpRequest` is rejected, who releases it?
21. When a request is forwarded via `fireChannelRead`, should the gate also release it?
22. Does `HttpObjectAggregator` limit total WebSocket messages after Upgrade?
23. How must fragmented WebSocket frames be bounded?
24. After `101`, can you send HTTP `401` to reject an action?
25. How should an expired session on an open Channel be handled?
26. Why should raw bearer tokens not be placed in the subprotocol header?
27. Why are `wss://` and certificate verification necessary?
28. Does `WriteBufferWaterMark` create a hard outbound byte cap?
29. How can subprotocol mismatches be detected using `EmbeddedChannel`?
30. Is HTTP/2 extended CONNECT the same as HTTP/1.1 Upgrade?

**Conclusion:** Protecting a WebSocket server in Netty requires a **security gate before HTTP 101**: check Origin strictly by scheme/host/port, authenticate sessions/tokens and endpoint permissions, negotiate an application subprotocol acceptable to both sides, and only then allow frame processing. Origin mitigates CSWSH from browsers yet does not replace identity; a valid session likewise does not replace per-message authorization. `WebSocketServerProtocolHandler` handles the RFC 6455 handshake and frame protocol, while the application must manage session expiry, quotas, `ByteBuf` ownership, TLS, backpressure, and test both reject and success paths. `EmbeddedChannel` verifies pipeline/ownership; integration tests with browsers, WSS, and proxies prove real protection in deployment.

## References

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — WebSocketServerProtocolHandler](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketServerProtocolHandler.html)
- [Netty 4.1 API — WebSocketServerProtocolConfig](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketServerProtocolConfig.html)
- [Netty 4.1 API — WebSocketServerHandshakerFactory](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketServerHandshakerFactory.html)
- [Netty 4.1 API — WebSocketFrameAggregator](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketFrameAggregator.html)
- [Netty 4.1 API — TextWebSocketFrame](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/TextWebSocketFrame.html)
- [Netty 4.1 API — WebSocketCloseStatus](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketCloseStatus.html)
- [Netty 4.1 API — HttpServerCodec](https://netty.io/4.1/api/io/netty/handler/codec/http/HttpServerCodec.html)
- [Netty 4.1 API — HttpObjectAggregator](https://netty.io/4.1/api/io/netty/handler/codec/http/HttpObjectAggregator.html)
- [Netty 4.1 API — ServerCookieDecoder](https://netty.io/4.1/api/io/netty/handler/codec/http/cookie/ServerCookieDecoder.html)
- [Netty 4.1 API — SimpleChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455.html)
- [RFC 8441 — Bootstrapping WebSockets with HTTP/2](https://www.rfc-editor.org/rfc/rfc8441.html)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html)
- [OWASP — WebSocket Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html)
- [OWASP — Cross-Site WebSocket Hijacking](https://owasp.org/www-community/attacks/Cross-Site_WebSocket_Hijacking)
- [MDN — WebSocket API](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket)
