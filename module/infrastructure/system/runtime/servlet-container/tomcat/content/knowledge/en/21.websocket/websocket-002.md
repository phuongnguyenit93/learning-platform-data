# Handshake, Upgrade, and Relationship with HTTP

WebSocket allows client and server to exchange **bidirectional** messages over a connection that is kept open, instead of having to repeatedly create HTTP requests to receive new data. When deployed on **Apache Tomcat**, the bridge between HTTP and WebSocket is the **handshake** phase: in the case of WebSocket over traditional HTTP/1.1, the client sends an HTTP request containing headers proposing an upgrade, Tomcat checks the conditions, and returns `101 Switching Protocols` if accepted. From that point onward, the connection switches to exchanging **WebSocket frames** according to the WebSocket protocol, no longer a series of ordinary HTTP request/response pairs.

Understanding this transition accurately is crucial when operating Tomcat behind Nginx, an ingress, or a load balancer: an HTTPS page may load fine while WebSocket still fails with `400`, `401`, `403`, `404`, `426`, or `502`; the proxy may forget to forward `Upgrade`/`Connection` headers, timeouts may close the socket, or the application may check `Origin` and sessions incorrectly. This lesson covers the protocol per RFC 6455, mapping in Tomcat, Jakarta WebSocket APIs, security, testing, and production troubleshooting.

The Jakarta examples use the `jakarta.websocket` namespace appropriate for Tomcat 10.x/11.x; Tomcat 9 uses `javax.websocket`. Different Tomcat versions have varying support for HTTP/2, TLS, endpoint deployment, and runtime limits; always check the release/documentation of your actual version.

## 1. Why does WebSocket start from HTTP?

Traditional HTTP follows a basic model: the client sends a request, the server returns a response; each response completes per HTTP rules. For chat applications, real-time dashboards, or multi-user notifications, clients often have to use polling or long polling to ask the server if new data is available.

WebSocket addresses the need for **full-duplex**: client and server can send data independently while the connection is open. Nevertheless, in HTTP/1.1, WebSocket starts with an **HTTP opening handshake** to leverage the same host address, routing mechanism, and part of existing web security policies.

```mermaid
flowchart TD
    CLIENT["Browser / WebSocket client"]
    REQ["HTTP/1.1 GET + Upgrade: websocket"]
    TOMCAT["Tomcat WebSocket endpoint"]
    CHECK{"Check if handshake is valid and permitted?"}
    REJECT["HTTP error or authentication response"]
    ACCEPT["101 Switching Protocols"]
    FRAMES["Bidirectional WebSocket frame exchange"]
    CLIENT --> REQ --> TOMCAT --> CHECK
    CHECK -->|"No"| REJECT
    CHECK -->|"Yes"| ACCEPT --> FRAMES
```

This is the **HTTP/1.1 Upgrade** model. WebSocket over HTTP/2 has a different connection-opening mechanism (extended CONNECT per RFC 8441) and does not use the exact `GET → 101` flow; a later section distinguishes them clearly.

## 2. Comparing HTTP, long polling, SSE, and WebSocket

| Mechanism | Primary data direction | How it starts | Suitable use cases |
|---|---|---|---|
| HTTP request/response | Client requests, server responds | HTTP request | CRUD APIs, resources, forms |
| Short polling | Client asks repeatedly | Multiple HTTP requests | Infrequent updates, simple setups |
| Long polling | Client asks; server holds request waiting for data | Long-lived HTTP request, then asks again | HTTP compatibility with push requirements |
| Server-Sent Events (SSE) | Server → client | HTTP response `text/event-stream` | Feeds, unidirectional notifications |
| WebSocket | Bidirectional, full-duplex | HTTP/1.1 Upgrade or HTTP/2 equivalent mechanism | Chat, collaboration, bidirectional real-time data |

WebSocket is not the best solution for every API. It creates long-lived connections requiring connection limits, backpressure, heartbeats, and resource management across multiple nodes. For unidirectional data, SSE or HTTP is often simpler.

## 3. How ws:// and wss:// URLs relate to HTTP/HTTPS

Clients typically use URLs:

```text
ws://app.example.test/chat
wss://app.example.test/chat
```

Meaning:

- `ws://` is WebSocket unprotected by TLS on that connection leg, analogous to unencrypted HTTP.
- `wss://` runs WebSocket over TLS, corresponding to a connection protected like HTTPS.
- `ws`/`wss` does not denote a special Servlet path: the URL path is still routed by Tomcat to the right Context/endpoint.
- On HTTPS pages, use `wss://` for public WebSocket to avoid mixed-content blocking and keep data protected.

With traditional HTTP/1.1 Upgrade, the browser uses the corresponding HTTP request over the TCP/TLS connection and then switches to WebSocket after the handshake. **TLS has already been negotiated before the WebSocket handshake** when using `wss://`.

## 4. Opening handshake of WebSocket over HTTP/1.1

Example request opening WebSocket per RFC 6455:

```http
GET /chat HTTP/1.1
Host: app.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
Origin: https://app.example.test
```

An accepting server can return:

```http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
```

After receiving and verifying the `101` response, the client/server continue using the same connection to send **WebSocket frames** instead of independent HTTP messages.

The example above uses the well-known illustrative key/accept pair from the specification. In practice, every handshake uses a freshly generated random `Sec-WebSocket-Key`; do not copy the sample key across connections.

## 5. Meaning of each required header

| Header / request part | Role |
|---|---|
| `GET /chat HTTP/1.1` | Request using HTTP/1.1 GET to propose opening WebSocket |
| `Host` | Identifies the target logical host/virtual host per HTTP |
| `Upgrade: websocket` | Proposes switching to the WebSocket protocol |
| `Connection: Upgrade` | Indicates the Upgrade field applies to the current HTTP/1.1 connection |
| `Sec-WebSocket-Key` | Base64-encoded 16-byte random nonce |
| `Sec-WebSocket-Version: 13` | WebSocket version per RFC 6455 |
| `Origin` | Web page origin for browsers; supports cross-origin policy |
| `Sec-WebSocket-Accept` | Server-side value proving the nonce was processed per the protocol algorithm |

HTTP headers are case-insensitive in field names. For `Connection`, the `Upgrade` token must be interpreted properly within a token list, not required to be the entire field as one exact string. `Upgrade` is also a protocol list per HTTP rules.

**Do not use `Sec-WebSocket-Key` as a password, CSRF token, or session identifier.** It is a nonce for handshake verification, not user authentication or application-layer anti-request-forgery protection.

## 6. How is Sec-WebSocket-Accept calculated?

The server takes the `Sec-WebSocket-Key` string value per the protocol and concatenates it with the fixed GUID:

```text
258EAFA5-E914-47DA-95CA-C5AB0DC85B11
```

Then it computes the SHA-1 of the concatenated string and Base64-encodes the result:

```text
Sec-WebSocket-Accept = Base64(
    SHA-1(Sec-WebSocket-Key + GUID)
)
```

With the sample key:

```text
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
```

Illustrative Java example of the calculation (the application does not need to write this itself when using the Tomcat API):

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Base64;

String key = "dGhlIHNhbXBsZSBub25jZQ==";
String guid = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11";

MessageDigest sha1 = MessageDigest.getInstance("SHA-1");
byte[] digest = sha1.digest(
        (key + guid).getBytes(StandardCharsets.US_ASCII));

String accept = Base64.getEncoder().encodeToString(digest);
System.out.println(accept);
// s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
```

SHA-1 here is **a mandatory part of the RFC 6455 WebSocket handshake algorithm**, not a recommendation to use SHA-1 for password hashing or modern digital signatures. Nor is it proof of server identity: verifying server identity on a `wss://` channel must rely on **TLS certificates and hostname validation**.

## 7. When does Tomcat return 101 Switching Protocols?

A valid handshake alone is not enough; Tomcat and the application may also require:

1. The URL must be mapped to a deployed WebSocket endpoint.
2. The request must have a method, HTTP version, and headers matching a supported handshake mechanism.
3. The application/context and endpoint must be active.
4. Security constraints/authentication and Origin policy must match.
5. Container resources must be sufficient to accept the connection.
6. Extensions/subprotocols, if negotiated, must comply with protocol and application requirements.

When conditions are satisfied, the server sends `101 Switching Protocols` in the HTTP/1.1 model. Thereafter, WebSocket data handling generally moves to the WebSocket API/container rather than Servlet request/response.

If unsatisfied, the server may return a regular HTTP status (depending on error and handling layer) instead of `101`. Clients should distinguish an **HTTP handshake failure** from a **WebSocket that opened and was later closed**.

## 8. Upgrade is a protocol switch, not an HTTP redirect

Some common misconceptions:

- `101 Switching Protocols` is **not** like `301/302/307/308`; it does not tell the client to move to another URL.
- `101` is not a body announcing WebSocket is connected; after the response headers, the data stream switches to frames.
- `Upgrade: websocket` is a request to change protocol on the connection per HTTP/1.1 mechanics, not just an arbitrary metadata header.
- `Connection: Upgrade` is a **hop-by-hop header**, and should not be blindly forwarded by proxies like an end-to-end header.
- Completing the WebSocket handshake does not mean the user is logged in or allowed to execute every command on the channel.

An intermediary reverse proxy must actively recognize and support the Upgrade flow. It cannot assume the backend connection will switch protocols on its own just because the browser sent `Upgrade` to the edge.

## 9. Differences between HTTP headers and WebSocket frames

Before the handshake, data follows HTTP structure:

```text
Request line
Headers
Empty line
(Optional HTTP message body, if allowed by protocol)
```

After a successful handshake in HTTP/1.1:

```text
Frame header | Payload
Frame header | Payload
Frame header | Payload
...
```

WebSocket defines frames and messages with text, binary, and control frames. There is no `HTTP method`, `status code`, or `Content-Type` per WebSocket message the way HTTP does for each request/response.

Therefore, an application cannot automatically treat a WebSocket message as a new `HttpServletRequest`. Authorization, schema validation, size limits, request-rate measurement, and application errors need to be designed for WebSocket's **message protocol**.

## 10. Overview of WebSocket frames and messages

A WebSocket frame contains fields such as FIN, opcode, MASK, payload length, and payload data. A WebSocket **message** can fit in one frame or span multiple fragmented frames.

| Opcode / concept | Meaning |
|---|---|
| `0x1` | Text frame; the text message payload must be valid UTF-8 |
| `0x2` | Binary frame |
| `0x0` | Continuation frame for an in-progress fragmented message |
| `0x8` | Close control frame |
| `0x9` | Ping control frame |
| `0xA` | Pong control frame |
| FIN | Marks the final frame of a message |
| MASK | Client → server must mask payloads per RFC 6455 |

**Clients send frames with MASK; servers send frames without MASK** per RFC 6455. Masking is not encryption: confidential data requires `wss://` and authentication/authorization. Control frames have their own size and fragmentation rules; do not send control frames as arbitrary large data.

Application messages can be JSON, Protobuf, or custom binary, but WebSocket **does not define business schemas automatically**. Any JSON message still needs validation and limits.

## 11. Relationship between Servlets and WebSocket endpoints on Tomcat

Tomcat is a Servlet container that also implements the WebSocket API for Java web applications. In Tomcat 10.1, applications typically use Jakarta WebSocket:

```java
import jakarta.websocket.OnClose;
import jakarta.websocket.OnError;
import jakarta.websocket.OnMessage;
import jakarta.websocket.OnOpen;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;

@ServerEndpoint("/echo")
public class EchoEndpoint {

    @OnOpen
    public void onOpen(Session session) {
        System.out.println("WS opened: " + session.getId());
    }

    @OnMessage
    public String onMessage(String message) {
        return "echo: " + message;
    }

    @OnClose
    public void onClose(Session session) {
        System.out.println("WS closed: " + session.getId());
    }

    @OnError
    public void onError(Session session, Throwable error) {
        // Log in a controlled manner without exposing sensitive content.
    }
}
```

When the WAR is deployed and the endpoint is validly discovered, the URL typically consists of the **WAR's context path** plus the endpoint path. For example, WAR `chat.war` creates Context `/chat`, and endpoint `@ServerEndpoint("/echo")` has URL:

```text
ws://localhost:8080/chat/echo
wss://app.example.test/chat/echo
```

The second URL assumes proxy/TLS routing maps correctly. Do not add the Context path a second time in `@ServerEndpoint`; verify the actual context path and container mapping.

## 12. WebSocket Session differs from HttpSession

Both APIs have the name Session, but they manage different scopes:

| Property | `jakarta.websocket.Session` | `jakarta.servlet.http.HttpSession` |
|---|---|---|
| Subject | An open WebSocket connection | Server-side HTTP session |
| Identifier | `getId()` of the WebSocket connection | `getId()` of the HTTP session |
| Attached data | `getUserProperties()` per WS session | `getAttribute()/setAttribute()` |
| Lifecycle | Open, frame exchange, close/error | Created, request access, invalidate/timeout |
| Timeout | WebSocket idle and container/app policy | HTTP session maxInactiveInterval |
| Auth relationship | May have a principal attached to the handshake | May be used by authenticator/framework to store state |

An HTTP session may exist prior to the WebSocket handshake and the `JSESSIONID` cookie may be sent by the browser when opening WebSocket. However, **HTTP session expiration does not necessarily close an already open WebSocket immediately**, and **WebSocket activity does not by default refresh the HttpSession idle timer** like a new HTTP request.

If WebSocket must be terminated when the user logs out or permissions are revoked, the application must have a strategy to proactively notify/close the connection and check authorization throughout the WS session.

## 13. Does the handshake phase use cookies and HTTP authentication?

A WebSocket handshake over HTTP/1.1 is an HTTP request. Therefore, the request can carry:

- Cookies permitted by Domain/Path/SameSite/Secure policy, including session cookies.
- Authentication credentials supported by the client and browser per the corresponding HTTP flow.
- The HTTP Origin header from the browser.
- Headers added by a reverse proxy when properly controlled.

Tomcat can apply application/container security mechanisms during the handshake, but **there is no guarantee that every security framework configured for HTTP APIs will automatically enforce an equivalent policy for each WebSocket message**.

Distinguish between:

1. **Authentication at handshake:** initial identity of the connection.
2. **Authorization at handshake:** whether the client is allowed to open this channel.
3. **Per-message authorization:** whether the user is allowed to send the action type and operate on specific data.
4. **Revocation:** if the user is logged out or permissions are revoked while the connection remains open, how to handle it.

Do not treat a valid cookie at handshake as a perpetual license to operate on all resources over WebSocket.

## 14. Origin and Cross-Site WebSocket Hijacking risk

Browsers typically send the `Origin` header during the handshake to indicate the origin of the web page that created the WebSocket. Example:

```http
Origin: https://app.example.test
```

**WebSocket does not follow the same CORS preflight mechanism as `fetch()`**. A browser may allow JavaScript on another origin to attempt creating a WebSocket; the server needs an appropriate Origin policy to accept/reject the handshake.

A **Cross-Site WebSocket Hijacking (CSWSH)** attack can occur if:

- Session cookies are automatically sent to the WebSocket endpoint.
- The endpoint does not verify the browser's Origin against an allowlist.
- The system relies solely on cookies for authentication.
- JavaScript from an untrusted website can establish and use an authenticated socket.

A safer policy:

- Only allow specific public Origins that have been approved.
- Check exact scheme, host, and port per policy; do not merely check if a string contains the domain name.
- Authenticate and authorize independently of Origin.
- Design SameSite cookies and additional CSRF/CSWSH defenses.
- For non-browser clients, treat Origin as spoofable information; do not use it as proof of identity.

## 15. Configurator example checking Origin in Jakarta WebSocket

You can customize the handshake with `ServerEndpointConfig.Configurator` to enforce an Origin policy.

```java
package com.example.websocket;

import jakarta.websocket.server.ServerEndpointConfig;

public class AllowedOriginConfigurator
        extends ServerEndpointConfig.Configurator {

    @Override
    public boolean checkOrigin(String originHeaderValue) {
        // Example allowing only one approved Origin.
        return "https://app.example.test".equals(originHeaderValue);
    }
}
```

Attach to the endpoint:

```java
import jakarta.websocket.OnMessage;
import jakarta.websocket.server.ServerEndpoint;

@ServerEndpoint(
    value = "/events",
    configurator = AllowedOriginConfigurator.class
)
public class EventsEndpoint {
    @OnMessage
    public String reply(String incoming) {
        return "ack";
    }
}
```

The example rejects null or mismatched Origins; thus non-browser clients that do not send Origin are also rejected under this policy. If the application must serve both browsers and machine clients, design separate client groups and appropriate authentication mechanisms rather than arbitrarily loosening Origin checks.

**An Origin check is not authentication.** Non-browser clients can set a spoofed Origin. Production policies also require user/service authentication, authorization, message limits, and transport protection.

## 16. HandshakeRequest and accessing HTTP context

Applications sometimes need to read HTTP information at WebSocket handshake time. Jakarta WebSocket has APIs such as `HandshakeRequest` and `HandshakeResponse` for the Configurator.

Conceptual example:

```java
import jakarta.websocket.HandshakeResponse;
import jakarta.websocket.server.HandshakeRequest;
import jakarta.websocket.server.ServerEndpointConfig;

public class HandshakeContextConfigurator
        extends ServerEndpointConfig.Configurator {

    @Override
    public void modifyHandshake(
            ServerEndpointConfig config,
            HandshakeRequest request,
            HandshakeResponse response) {

        Object httpSession = request.getHttpSession();

        // Store minimal data only; do not copy tokens into logs.
        config.getUserProperties().put(
                "hadHttpSession",
                Boolean.valueOf(httpSession != null));
    }
}
```

`HandshakeRequest.getHttpSession()` can return null if no HTTP session exists, and is not a mechanism to create an HTTP session automatically. If identity or attributes need to be passed into the WebSocket Session, consider authorization, lifecycle, multiple concurrent connections, and the possibility that the Principal may change over time.

Do not store raw credentials, private tokens, or short-lived servlet request objects in the WebSocket session for indefinite use. Audit information should be minimal, protected, and time-bounded.

## 17. Subprotocols via Sec-WebSocket-Protocol

A WebSocket connection can negotiate an **application subprotocol**, such as a message protocol named `chat.v1` or `json.rpc.v2`.

Client proposes:

```http
Sec-WebSocket-Protocol: chat.v1, chat.v2
```

Server picks one supported value offered by the client:

```http
Sec-WebSocket-Protocol: chat.v2
```

With Jakarta WebSocket, the endpoint can declare supported subprotocols:

```java
@ServerEndpoint(
    value = "/chat",
    subprotocols = {"chat.v1", "chat.v2"}
)
public class ChatEndpoint {
    // ...
}
```

A subprotocol is **not equivalent to an authentication role**. A client saying it supports `chat.v2` does not prove access rights; this is only a selection of message format/semantics. The server should not select a subprotocol not proposed by the client.

When new designs change the message schema, versioning subprotocols and checking compatibility let client/server deploy independently without mixing message formats.

## 18. Extensions and Sec-WebSocket-Extensions

Client/server can negotiate extensions such as `permessage-deflate` to compress data in WebSocket messages, depending on container/proxy/client support.

Example proposal:

```http
Sec-WebSocket-Extensions: permessage-deflate
```

Operational notes:

- Extensions must be validly negotiated; do not unilaterally apply an extension not agreed upon by both sides.
- Compression can reduce bandwidth but increases CPU and memory.
- When sensitive data is compressed together with attacker-controlled data, evaluate side-channel risks per your threat model.
- Compression does not replace limits on uncompressed message size.
- Do not assume all Tomcat versions and WebSocket clients share the same compression support or defaults.

Inspect the actual handshake response to know which extension was selected, rather than inferring from client request headers.

## 19. Long-lived connections and Tomcat's thread model

WebSocket keeps the TCP/TLS connection open, but that does not mean Tomcat always assigns **one blocking Java thread** per socket for its entire lifetime. Tomcat uses Connectors and I/O mechanisms to manage many connections; when an event/message arrives, the container dispatches processing to the appropriate callback.

However, application code can still bottleneck workers:

- `@OnMessage` performing slow database queries.
- Writing large messages or heavy CPU processing directly in the callback.
- Sending data synchronously to slow-network clients.
- Creating unbounded tasks in an executor when message rates spike.
- Holding synchronization locks for a long time across multiple clients.

Applications should avoid long blocking operations in callbacks, bound executor queues and message rates, and observe container thread pools.

**A long-lived connection still consumes a socket, session state, buffers, and memory.** Even without holding a dedicated thread, tens of thousands of connections can exhaust file descriptors, buffers, or runtime limits if sizing is inadequate.

## 20. Sending messages, backpressure, and outbound buffers

Jakarta WebSocket has mechanisms to send data, such as `Session.getBasicRemote()` and `Session.getAsyncRemote()`.

Example sending a message asynchronously:

```java
import jakarta.websocket.Session;

public void sendUpdate(Session session, String json) {
    if (!session.isOpen()) {
        return;
    }

    session.getAsyncRemote().sendText(json, result -> {
        if (!result.isOK()) {
            // Controlled metric/log; prepare session cleanup.
        }
    });
}
```

Checking `session.isOpen()` alone does not prevent every race condition: the connection can close right after the check. The application must still handle send failures, timeouts, queues, and shutdown.

Backpressure means that when a client receives slower than the server emits, pending outbound data builds up. If unbounded:

- Heap or buffers grow.
- Message latency increases.
- Many slow clients degrade other clients.
- OOM or abrupt disconnections occur.

Set explicit policies: max pending messages, timeouts, dropping/coalescing non-critical events, or proactively closing connections when limits are exceeded. Never let outbound queues grow without bound per client.

## 21. Ping/Pong, idle timeout, and heartbeat

WebSocket has `Ping` (`0x9`) and `Pong` (`0xA`) control frames. They help verify path health at the protocol level and can help detect dead connections.

Points to distinguish:

- Standard browser JavaScript WebSocket APIs do **not** provide a method to manually send protocol Ping frames; a client can use application-level heartbeat messages if needed.
- Server or client libraries can send Ping control frames via appropriate APIs.
- A proxy with an idle timeout may close the connection if there is no data for a long period; heartbeat behavior interacts with timers, so check specific configurations.
- WebSocket's `Session.setMaxIdleTimeout(...)` takes milliseconds per API, unlike HTTP's `HttpSession.setMaxInactiveInterval(...)` which takes seconds.
- Idle timeout is not a mechanism guaranteeing authentication remains valid.

Example setting WebSocket timeout:

```java
@OnOpen
public void onOpen(Session session) {
    // 5 minutes, in milliseconds.
    session.setMaxIdleTimeout(5 * 60 * 1000L);
}
```

In production applications, coordinate heartbeat interval, server timeout, proxy timeout, mobile networks, and reconnect policy to avoid dropping valid sockets too frequently.

## 22. Closing connections and close codes

When a party wants to end a WebSocket, it normally sends a Close frame per protocol, with a code/reason if appropriate, and completes the connection-closing procedure.

Close codes to know:

| Code | Common meaning |
|---|---|
| `1000` | Normal closure |
| `1001` | Going away, e.g., server shutdown or tab closed |
| `1002` | Protocol error |
| `1003` | Unsupported data |
| `1008` | Policy violation |
| `1009` | Message too big |
| `1011` | Server encountered an unexpected error condition |
| `1006` | Abnormal closure **is only a locally reported code**, must not be sent in a Close frame |

Do not use WebSocket close codes as HTTP statuses. After a successful handshake, returning `403` as an HTTP response is no longer WebSocket's standard error mechanism; you can send Close frame `1008` for policy violation, then log metrics/events per scenario.

Example of intentional closing:

```java
import jakarta.websocket.CloseReason;
import jakarta.websocket.Session;

public void closeForPolicy(Session session) throws Exception {
    session.close(new CloseReason(
        CloseReason.CloseCodes.VIOLATED_POLICY,
        "Policy violation"
    ));
}
```

The close reason must be short and not expose internal data; the client may not receive the full reason if the connection drops abnormally.

## 23. Reverse proxy: must forward Upgrade/Connection properly

A common failure is regular HTTP APIs working through a proxy while WebSocket fails to open because the proxy does not support handshakes to the backend.

Nginx example (assuming TLS terminates at Nginx, Tomcat at `127.0.0.1:8080`):

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/server.key;

    location /chat/ {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;

        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
    }
}
```

Explanation:

- `proxy_http_version 1.1` ensures upstream requests use HTTP/1.1 to support Upgrade.
- `Upgrade` and `Connection` are **explicitly set** by the proxy because they are hop-by-hop headers.
- `proxy_read_timeout` limits the wait between consecutive reads from upstream, **not the absolute lifetime** of the WebSocket.
- `proxy_pass` and `location` must preserve the context path mapping to Tomcat; Nginx's trailing `/` rewrite behavior must be tested.
- Protect the Nginx → Tomcat network path; do not expose backend port 8080 publicly.

The example omits complete TLS hardening, authentication, IP forwarding, or multi-host policies. Do not copy directly into production without checking topology and other locations.

## 24. Which headers are affected by proxies/ingress?

Along the client → ingress → Tomcat journey, certain data must be preserved or normalized:

| Header / information | Behavior to verify |
|---|---|
| `Upgrade: websocket` | Upstream receives the protocol-switch request properly |
| `Connection: Upgrade` | Proxy sets hop-by-hop header properly on HTTP/1.1 backend |
| `Host` | Routes to the right Host/Context without being replaced by an internal hostname |
| `Origin` | Preserves Origin checking policy; never treat Origin as authentication |
| `Cookie` | Cookies/sessions forwarded per security policy |
| `Authorization` | If used, requires strict policy and no secret logging |
| `X-Forwarded-Proto` | Generated by trusted proxy; do not use client-supplied values |
| `X-Forwarded-For` | Only trust after properly processing the trust chain |
| TLS SNI/certificate | Matches public hostname and certificate before HTTP handshake |

**Do not use the WebSocket handshake to bypass proxy policies.** If the proxy has WAF, authentication, or rate limits for HTTP APIs, verify those controls also apply to the handshake path and that corresponding measures exist for post-upgrade WebSocket traffic.

## 25. HTTP/2: not traditional Upgrade 101

An important misconception: WebSocket over HTTP/2 does not use the same HTTP/1.1 request form:

```http
GET /chat HTTP/1.1
Upgrade: websocket
Connection: Upgrade
```

RFC 8441 defines the **extended CONNECT** mechanism for WebSocket over HTTP/2, with the `:protocol` pseudo-header set to `websocket` and requiring peer support negotiated via protocol settings.

Conceptual flow:

```text
HTTP/2 connection negotiated
  → SETTINGS_ENABLE_CONNECT_PROTOCOL supported
  → Extended CONNECT stream with :protocol = websocket
  → WebSocket connection over HTTP/2 stream
```

Therefore:

- Do not expect `101 Switching Protocols` when using extended CONNECT over HTTP/2.
- Do not inject HTTP/1.1's `Connection: Upgrade` header into HTTP/2; HTTP/2 has specific rules forbidding connection-specific headers.
- Do not claim “Tomcat has HTTP/2 so WebSocket over HTTP/2 definitely works.” You must verify **actual support across Tomcat, browser, reverse proxy, ALPN, and both legs**.

A common architecture remains browsers connecting over HTTPS/HTTP/2 to the edge for web traffic, while **the WebSocket path uses HTTP/1.1 Upgrade on the appropriate leg**. This is not necessarily a bug or an outdated configuration.

## 26. Browser client: opening, receiving, and closing WebSocket

Basic JavaScript example:

```javascript
const socket = new WebSocket("wss://app.example.test/chat/echo");

socket.addEventListener("open", () => {
  socket.send("hello");
});

socket.addEventListener("message", (event) => {
  console.log("Message received", event.data);
});

socket.addEventListener("error", () => {
  console.error("WebSocket transport error");
});

socket.addEventListener("close", (event) => {
  console.log("Closed", event.code, event.reason);
});
```

Browsers do not let JavaScript arbitrarily attach an `Authorization` header to the `new WebSocket(url)` constructor like with `fetch()`. If the system uses session cookies, protect Origin and against CSWSH; if using tokens, design an appropriate token-passing flow and avoid putting long-lived bearer tokens in URLs or logs.

Some libraries support tokens via application subprotocols or an initial message, though these approaches carry their own logging, replay, and access risks. Do not treat `Sec-WebSocket-Protocol` as a default Authorization header; enforce clear policies, TLS protection, and safe token handling.

## 27. Using curl/OpenSSL to inspect the HTTP/1.1 handshake

You can inspect the HTTP handshake layer without writing a full WebSocket client. Example against staging endpoint `wss://app.example.test/chat/echo`:

```bash
curl -i --http1.1 \
  -H 'Upgrade: websocket' \
  -H 'Connection: Upgrade' \
  -H 'Sec-WebSocket-Version: 13' \
  -H 'Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==' \
  -H 'Origin: https://app.example.test' \
  https://app.example.test/chat/echo
```

If the server accepts, you may see `101` and `Sec-WebSocket-Accept`. `curl` here is **not** a full WebSocket client for reading/writing frames after upgrade; the tool has limitations depending on version and environment.

You can test the handshake over a TLS connection with OpenSSL:

```bash
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -verify_return_error
```

After the TLS handshake succeeds, you can manually send an HTTP/1.1 Upgrade request if the terminal tool supports an interactive connection appropriately. Distinguish TLS certificate/SNI errors from HTTP WebSocket handshake errors.

When you want to test messages after opening the channel, use a supported WebSocket client in staging (e.g., Java/Jakarta client, browser DevTools, or a dedicated WebSocket CLI) rather than hand-typing binary frames in curl.

## 28. Verifying in browser DevTools

For browser WebSockets, DevTools typically lets you inspect:

1. Actual Request URL: `ws://` or `wss://` and whether the context path is right.
2. Handshake HTTP version and received status.
3. Request headers `Upgrade`, `Connection`, `Sec-WebSocket-*`, `Origin`.
4. Response headers `Sec-WebSocket-Accept` and selected subprotocol/extension.
5. Messages/frames after the connection opens (depending on browser).
6. Close code/reason and disconnect timing.
7. Cookie/SameSite/Secure and authentication behavior.
8. Mixed-content, certificate, or network errors from the browser console.

Do not paste raw session IDs, cookies, or tokens into widely shared debug tickets. When evidence is needed, redact sensitive contents and use controlled correlation IDs.

## 29. Troubleshooting: 400, 401, 403, 404, 426, and 502

| Symptom | Possibilities to check | Resolution direction |
|---|---|---|
| `400 Bad Request` | Missing/wrong headers, invalid key/version, wrong protocol | Inspect handshake request and Tomcat logs |
| `401 Unauthorized` | Handshake rejected by authenticator requiring credentials | Check cookie/session/Realm/SSO |
| `403 Forbidden` | Origin policy, authz, WAF, IP restriction, or security framework | Identify the layer returning 403, roles, and Origin |
| `404 Not Found` | Wrong Context path/endpoint, WAR not deployed, wrong proxy rewrite | Mapping, context logs, and URL |
| `426 Upgrade Required` | Server/app requires protocol upgrade or unsupported version | Headers and `Sec-WebSocket-Version` response when applicable |
| `502 Bad Gateway` | Proxy cannot reach backend, upstream error, or bad upstream handshake | Reverse proxy logs, Tomcat port/health |
| Browser reports handshake failed | TLS, policy, non-101 status, or proxy error | DevTools Network + TLS certificate |
| Connection opens then closes after `60s` | Proxy idle timeout, WS idle timeout, or missing heartbeat | Compare timestamps and timeouts across hops |
| Code `1006` in browser | Abnormal connection loss without valid Close frame | Network, proxy, server restart, OOM |
| Client receives `1009` | Message exceeds limit | Message size, payload, quota |
| HTTP APIs work but WebSocket fails | Proxy not forwarding Upgrade/Connection or wrong location | Nginx/ingress WebSocket support |
| One node works, another fails | Mismatched WAR/endpoint/config version, inconsistent routing | Deployment, LB, and node logs |
| User logs out but WS still works | No revocation/close strategy for connection | Session/auth events, WS session registry |
| Browser from other origin still connects | Missing Origin policy or overly broad policy | Configurator, cookie/CSWSH protection |

**HTTP status 426 is not a mandatory error code for every bad handshake.** RFC 6455 specifies response rules for unsupported versions; endpoint, auth, or proxy errors can produce other statuses. Always observe the actual response rather than guessing from a single number.

## 30. Load balancing, sticky sessions, and message sharing

In a multi-node Tomcat cluster, an open WebSocket connection is typically held at **one backend node** for the lifetime of the connection. The load balancer does not automatically migrate an open connection to another node like a new HTTP request.

```mermaid
flowchart LR
    C1["Client A"]
    C2["Client B"]
    LB["Load balancer / ingress"]
    N1["Tomcat node 1<br/>WS sessions A"]
    N2["Tomcat node 2<br/>WS sessions B"]
    BUS["Pub/Sub broker or shared event bus"]
    C1 --> LB --> N1
    C2 --> LB --> N2
    N1 <--> BUS <--> N2
```

Design considerations:

- **Connection affinity:** TCP/WebSocket connections stay on the chosen node; sticky HTTP sessions may be needed if authentication depends on local HttpSession storage.
- **Reconnect:** when a node dies or redeploys, the client must open a new connection; it may land on a different node.
- **Broadcast messages:** `Session.getOpenSessions()` only reflects container/endpoint scope and does not share events across JVMs.
- **Data distribution:** if a chat room has users on multiple nodes, use an appropriate pub/sub, broker, or shared state.
- **Scalability:** limit connections/node, heap, outbound buffers, file descriptors, and drain times.
- **Ordering/idempotency:** reconnecting can drop or duplicate messages per application design; use sequence IDs, acks, and replay if business requires.

WebSocket does not inherently carry “exactly once delivery” or durable message storage. Those requirements need application protocol/architecture.

## 31. Graceful shutdown and redeploy

When a Tomcat Context stops, the container can close open WebSocket sessions. From the user's perspective, a shutdown or rolling deployment can cause connections to drop and require client applications to reconnect.

Production procedure:

1. Stop accepting new connections on the node undergoing maintenance (load balancer drain).
2. Emit an imminent-disconnect notice event if the application has a corresponding protocol.
3. Give in-flight messages bounded time to complete.
4. Close WebSocket sessions cleanly and record close-reason metrics.
5. Stop executors, clean up registries/caches, and release references to endpoints/Context.
6. Redeploy and verify the new node has compatible endpoints/subprotocols.
7. Clients reconnect with exponential backoff + jitter, with retry limits.
8. If needed, resubscribe to rooms and replay events by sequence number.

Do not hold a static map of a WAR's WebSocket sessions in the Common ClassLoader across redeploys. That can retain the old Webapp ClassLoader and cause a memory leak.

## 32. WebSocket security after upgrade

A WebSocket with a valid handshake still has its own attack surface:

| Risk | Control |
|---|---|
| CSWSH via cookies | Check Origin for browsers, appropriate authentication |
| User sends unauthorized message | Authorization per action, resource, and tenant |
| Malformed JSON/schema | Validate messages, limit nesting/size |
| Message flood | Rate limits, quotas, backpressure |
| Slow client | Bounded outbound queues, timeout/close policy |
| Uncontrolled binary payload | Size, MIME/payload validation, and business policy |
| Mid-session token/session expiry | Revocation, periodic authorization checks, or close |
| Cross-tenant broadcast | Per-tenant session registry; do not trust self-declared room IDs |
| Opening too many connections | Limits per IP/user/account and system capacity |
| Logging secrets | Do not log raw payloads/tokens/cookies; redact per policy |

Message sizes can be limited at the container/WebSocket Session level and directly in code. Optimal values depend on the application; do not pick arbitrary limits without measuring valid messages, heap, compression, fragmentation, and concurrent clients.

Specifically: if an HTTP API only returns data after checking `@RolesAllowed` or a Filter, do not assume WebSocket messages automatically go through that same Filter/annotation. Enforce permissions in message handler logic or in an integrated WebSocket security layer.

## 33. Observing metrics and logs for operations

For production WebSockets, in addition to HTTP metrics, track:

- Handshake attempts/success/failure by endpoint and HTTP status.
- Open, newly created, and closed WebSocket connections over time.
- Close codes and connection durations.
- Inbound and outbound message/byte counts.
- Message handler latency and business errors.
- Outbound pending queues and send failures.
- Ping/Pong latency or heartbeat failures per policy.
- Connections/node, file descriptors, heap/direct memory, and GC.
- Reconnect rates and reconnect storms when nodes or proxies restart.
- TLS/proxy read/write timeouts and LB connection counts.

Which figures are exposed depends on Tomcat version, monitoring agent, and application instrumentation; do not assume all metrics are available in default JMX.

HTTP access logs typically record the **handshake request** with status 101, not every WebSocket message. To investigate post-handshake activity, use metrics/logs in WebSocket handlers with bounded verbosity and data protection.

## 34. Lab exercise: observing HTTP → WebSocket on staging

**Objective:** recognize the handshake boundary, verify Upgrade, and observe proxy, auth, Origin, and timeout errors.

1. Deploy a sample WAR with `@ServerEndpoint("/echo")` on staging Tomcat.
2. Connect directly from a browser or WebSocket client to `ws://localhost:8080/chat/echo` (with the right context path).
3. Inspect the Network/WS tab to capture the Upgrade request and 101 response.
4. Send a text message and observe `@OnMessage` returning the echo.
5. Use `curl --http1.1` to check headers and the sample accept algorithm.
6. Configure staging Nginx with proper `proxy_http_version 1.1`, `Upgrade`, and `Connection`.
7. Connect using `wss://`, verify certificate and proper URL/Context mapping.
8. Intentionally omit Upgrade configuration in the test proxy; observe status/logs then restore.
9. Test a different Origin and verify `AllowedOriginConfigurator` rejects the handshake.
10. Verify cookies/sessions and roles protecting the endpoint, not confusing WebSocket Session with HttpSession.
11. Set a low idle timeout in staging and observe close/reconnect.
12. Perform a controlled node restart and verify client reconnection does not bypass permission checks.
13. Measure many concurrent connections, latency, heap, and file descriptors within staging limits.
14. Revert test changes and record findings.

Record from tests: request URL, HTTP version, status, subprotocol, Origin policy, proxy hop, TLS endpoint, close code, metrics, and client behavior. Do not store session IDs, tokens, or sensitive payloads in reports.

## 35. Production checklist: WebSocket and HTTP Upgrade

- [ ] Use `wss://` for public connections; verify TLS certificate/SNI properly.
- [ ] Know the exact Context path and `@ServerEndpoint` mapping on every node.
- [ ] Distinguish HTTP/1.1 Upgrade (101) from HTTP/2 extended CONNECT (not 101).
- [ ] Reverse proxy/ingress supports WebSocket and forwards Upgrade/Connection properly for HTTP/1.1 backends.
- [ ] Do not trust client-supplied X-Forwarded-* or Host headers; proxy must sanitize.
- [ ] Enforce Origin allowlist for browser WebSockets and CSWSH countermeasures.
- [ ] Authenticate the handshake, and authorize **every sensitive message/action**.
- [ ] Design revocation/logout/session timeout to affect open WS connections.
- [ ] Do not use `Sec-WebSocket-Key` as an authentication secret.
- [ ] Do not put long-lived bearer tokens in query strings or logs.
- [ ] Validate schema, length, rate, and quota of each message type.
- [ ] Bound inbound/outbound buffers and enforce backpressure.
- [ ] Align heartbeat/idle timeouts across Tomcat, proxy, LB, and mobile clients.
- [ ] Handle Ping/Pong/Close properly; recognize code 1006 as a local abnormal report.
- [ ] Ensure handler code does not block worker threads for long periods.
- [ ] Have a cross-node message distribution policy via broker if business needs broadcast.
- [ ] Client reconnect uses backoff/jitter, with sequence/ack/replay if business requires.
- [ ] Have rolling deployment/drain and cleanup of WebSocket Sessions/registries/executors.
- [ ] Track handshake failures, open connections, close codes, send queues, memory, and file descriptors.
- [ ] Test 400/401/403/404/426/502 errors, spoofed Origins, proxy timeouts, and node failures.
- [ ] Do not assume HTTP access logs record every WebSocket message.
- [ ] Use the right `javax.websocket` or `jakarta.websocket` namespace per target Tomcat.
- [ ] Test both direct Tomcat and the production path through proxy/TLS/LB, not just locally.

**WebSocket begins with an HTTP negotiation and then switches to a separate frame-exchange protocol.** A valid HTTP/1.1 handshake leads to `101 Switching Protocols`; thereafter the connection stays open and data flows under WebSocket semantics, without repeated HTTP responses per message. Operating WebSocket on Tomcat requires checking both sides together: **HTTP handshake/routing/security** and **the lifecycle, resources, and message authorization of long-lived connections**. Understanding this boundary helps accurately diagnose Upgrade, proxy, TLS, session, and scale-out issues when running applications in production.
