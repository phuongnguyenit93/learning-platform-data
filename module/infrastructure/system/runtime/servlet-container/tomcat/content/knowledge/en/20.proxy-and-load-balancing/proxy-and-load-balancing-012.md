# WebSocket Upgrades and Long-Lived Connections Through Proxies

In a Java web application running on Apache Tomcat, a typical HTTP request ends as soon as the Servlet returns a response. However, chat, realtime dashboards, live notifications, streaming, and event-waiting endpoints hold connections open much longer. **WebSocket** runs a bidirectional session established via an HTTP handshake; **Server-Sent Events (SSE)** push one-way events over a long-lived HTTP response; and **long polling** holds each request open until data arrives or a timeout expires. Placing Tomcat behind a reverse proxy or load balancer requires tailored forwarding, timeout, and lifecycle configurations for each pattern.

A landing HTML page loading cleanly through a proxy does not prove WebSockets will work. A proxy can drop the `Upgrade` header, sever an idle connection after 60 seconds, buffer SSE so events arrive late, or abruptly kill open WebSocket sessions when draining a backend. This lesson covers browser-to-Tomcat connection flows, HTTP Upgrade mechanics, safe proxy configs, timeouts/heartbeats, multi-node scaling, security, observability, and production troubleshooting.

## 1. Distinguishing WebSocket, SSE, and long polling

| Mechanism | Data direction | Connection lifetime | Protocol / proxy handling | Best fit |
|---|---|---|---|---|
| Standard HTTP request/response | Client requests, server replies | Usually short | HTTP/1.1, HTTP/2, or supported versions | REST APIs, web pages, file downloads |
| **WebSocket** | Bidirectional; messages sent anytime | Usually long-lived | HTTP/1.1 `Upgrade` or separately supported mechanism | Chat, collaboration, bidirectional realtime |
| **SSE / EventSource** | Server → client | Long HTTP response; client auto-reconnects | HTTP streaming with `text/event-stream` | Notifications, one-way realtime dashboards |
| **Long polling** | Client polls; server waits then responds | Bounded per request, repeated in loops | Plain HTTP with adequate timeouts | HTTP-compatible fallback environments |

After the handshake, WebSocket is no longer a standard HTTP response stream subject to response buffering. SSE remains an HTTP response delivering incremental chunks, making proxy buffering critical. Long polling consists of discrete HTTP requests where each new poll may hit a different backend node behind a load balancer.

Pick the mechanism matching real requirements. For server-to-browser notifications alone, SSE often suffices and integrates more cleanly with HTTP. For low-latency bidirectional messaging, WebSocket fits better. Either way, plan authentication, resource caps, reconnects, and recovery when backends are replaced.

## 2. Tomcat architecture behind a reverse proxy

Suppose `shop.war` deploys at Context `/shop` and clients connect to:

```text
wss://app.example.test/shop/ws/chat
```

With TLS termination at Nginx:

```mermaid
flowchart LR
    C[Browser] -->|WSS :443| P[Nginx or load balancer]
    P -->|WS over HTTP/1.1 :8080| T[Tomcat Connector]
    T --> W[WebSocket endpoint /shop/ws/chat]
    W --> S[Room service / event broker]
```

With `wss://`, the browser establishes TLS to the public endpoint. The proxy may decrypt TLS and forward WebSocket over internal HTTP, or re-encrypt proxy → Tomcat per infrastructure policy. **`wss://` at the browser does not prove the Tomcat backend link uses TLS.** Every hop has its own protocol and security posture.

For HTTP/1.1 WebSocket, the proxy must pass a valid handshake and switch into a data tunnel when the backend returns `101 Switching Protocols`. For SSE or long polling, the proxy keeps handling standard HTTP responses while honoring wait times and unbuffered streaming.

### 2.1. Boundaries to define upfront

- **Public origin:** scheme, `Host`, port, and path users actually visit.
- **TLS termination:** who holds certificates and private keys; whether the backend hop needs TLS/mTLS.
- **Proxy chain:** CDN, ingress, LB, Nginx/HAProxy hops and IPs allowed to reach Tomcat.
- **Tomcat Context:** e.g., `/shop`, distinct from the endpoint path `/ws/chat` inside the Context.
- **Session/identity:** cookies, access tokens, principals, and authentication source during handshake.
- **Backend routing:** which node receives frames on an upgraded connection, and which node takes reconnects.
- **Timeout budget:** idle timeouts at each proxy, Tomcat/WebSocket limits, and heartbeat rules.

Never start troubleshooting by setting all timeouts to infinity. First determine which layer closed the connection and why.

## 3. How does the HTTP/1.1 WebSocket handshake work?

Following RFC 6455, the client sends an HTTP/1.1 request proposing a protocol upgrade:

```http
GET /shop/ws/chat HTTP/1.1
Host: app.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
Origin: https://app.example.test
```

If the endpoint and policy accept, the server responds:

```http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
```

The `Sec-WebSocket-Key` and `Sec-WebSocket-Accept` values shown here are well-known specification examples—**not** credentials or session tokens. The server computes `Sec-WebSocket-Accept` from the client's key and a protocol-defined GUID to confirm a valid handshake. That handshake verifies protocol compliance, not user identity.

After `101`, the same TCP/TLS socket transitions from HTTP headers to **WebSocket frames**. Clients send text/binary frames, servers push frames anytime, and control frames carry Ping, Pong, and Close. Each WebSocket message is not a fresh HTTP request, and proxies must not treat frames like an HTTP body delimited by `Content-Length`.

```mermaid
sequenceDiagram
    participant B as Browser
    participant P as Proxy
    participant T as Tomcat WebSocket endpoint
    B->>P: GET /shop/ws/chat + Upgrade websocket
    P->>T: HTTP/1.1 GET + Upgrade, Connection
    T-->>P: 101 Switching Protocols
    P-->>B: 101 Switching Protocols
    Note over B,T: WebSocket tunnel established
    B->>T: Text/binary frames through proxy
    T-->>B: Text/binary frames through proxy
    T-->>B: Ping or data heartbeat
    B->>T: Pong or application reply
    B->>T: Close frame on normal shutdown
```

### 3.1. Why must proxies forward `Upgrade` and `Connection`?

In HTTP/1.1, `Upgrade` and `Connection` are **hop-by-hop headers**: they govern a single network hop rather than end-to-end application metadata. Standard reverse proxies strip or replace them by default. To make WebSocket upgrades succeed, configure the proxy to pass `Upgrade: websocket` and `Connection: Upgrade` upstream when appropriate.

Never set `proxy_set_header Upgrade ...` while omitting `Connection`, nor inject `Connection: Upgrade` on every plain HTTP request unconditionally. Scope upgrade handling to WebSocket routes and verify with a `101` response plus real WebSocket message exchange.

### 3.2. `101` is not a business status response

`101 Switching Protocols` signals a successful protocol upgrade. Other codes reveal pre-tunnel errors: `401`/`403` for authentication/authorization failures, `404` for wrong path/context, `400` for invalid handshake headers, or `502`/`504` when the proxy cannot reach the backend or times out. Never diagnose non-`101` errors simply by raising `proxy_read_timeout`.

### 3.3. HTTP/2 and HTTP/3 do not automatically mirror HTTP/1.1 Upgrade

HTTP/1.1 WebSockets use `Connection: Upgrade`. HTTP/2 prohibits those hop-by-hop headers and uses **extended `CONNECT`** (RFC 8441) when supported across client, proxy, and server. Real-world support depends on browser, proxy, Connector, and runtime versions. Never assume enabling HTTP/2 on a listener automatically turns on extended-`CONNECT` WebSockets.

A common valid architecture serves HTML/APIs over HTTP/2 to browsers while negotiating WebSockets via **HTTP/1.1 Upgrade** on a dedicated connection—and using HTTP/1.1 upstream from the proxy. Inspect actual protocol negotiation per hop instead of forcing `Upgrade` headers onto HTTP/2 traffic blindly.

## 4. Nginx configuration for WebSockets to Tomcat

This example places Tomcat on two internal backends (`10.0.0.21:8080` and `10.0.0.22:8080`), with Nginx acting as the public TLS edge for `app.example.test`. Addresses in `10.0.0.0/8` are illustrative; real environments require explicit network policies and verified backend lists.

```nginx
http {
    # map sits in http context, not inside location.
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ''      close;
    }

    upstream tomcat_websocket {
        server 10.0.0.21:8080;
        server 10.0.0.22:8080;
    }

    server {
        listen 443 ssl;
        server_name app.example.test;
        ssl_certificate     /etc/nginx/tls/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/private.key;

        location /shop/ws/ {
            proxy_pass http://tomcat_websocket;
            proxy_http_version 1.1;

            proxy_set_header Upgrade    $http_upgrade;
            proxy_set_header Connection $connection_upgrade;

            proxy_set_header Host              $host;
            proxy_set_header X-Forwarded-Host  $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-Port  443;

            # Example where Nginx is the public edge: overwrite client-sent XFF.
            proxy_set_header X-Forwarded-For $remote_addr;

            proxy_connect_timeout 5s;
            proxy_read_timeout    75s;
            proxy_send_timeout    75s;
        }
    }
}
```

This is an **instructional snippet**, not a complete production `nginx.conf`. Combine it with TLS policies, HTTP→HTTPS redirects, default-host rejection, security headers, logging, health checks, connection caps, and network access controls. `map` appears once in the `http` context; if deploying via files included inside `http` (such as `conf.d`), omit the outer `http { ... }` wrapper.

### 4.1. Key directives explained

| Nginx directive | Role | Common mistake |
|---|---|---|
| `proxy_http_version 1.1` | Speaks HTTP/1.1 upstream for standard upgrades | Backend rejects or misses upgrade semantics |
| `proxy_set_header Upgrade $http_upgrade` | Passes client's upgrade request | Tomcat sees only a plain HTTP GET |
| `proxy_set_header Connection $connection_upgrade` | Sets `Connection: Upgrade` when upgrade requested | Proxy fails to switch into tunnel mode |
| `proxy_pass http://tomcat_websocket` | Forwards endpoint to Tomcat upstream | Unintended path rewrite from trailing slash or URI suffix |
| `proxy_read_timeout 75s` | Bounds quiet gaps between upstream reads | Socket drops after silence from server→proxy |
| `proxy_send_timeout 75s` | Bounds quiet gaps writing upstream | Upload/message stalls if backend stops reading |
| `X-Forwarded-Proto $scheme` | Conveys external scheme when Nginx terminates TLS | Tomcat thinks browser used HTTP instead of HTTPS |

In `location /shop/ws/`, `proxy_pass` **has no URI suffix**, preserving `/shop/ws/chat` to Tomcat. Adding a slash or URI path changes Nginx's path replacement rules. When Tomcat deploys at Context `/shop`, browsers connect to `/shop/ws/chat` for endpoint `/ws/chat`.

### 4.2. `$connection_upgrade` vs. hardcoded `Connection: upgrade`

Using `map` distinguishes upgrade requests from regular HTTP requests. This prevents accidentally emitting `Connection: Upgrade` on plain HTTP calls if locations or configs get reused. Also remember client-sent `Upgrade` headers carry zero authentication trust; Tomcat and the app still validate HTTP method, version, `Origin`/auth, and WebSocket handshake rules.

### 4.3. Trust `X-Forwarded-*` only at verified proxy boundaries

Here Nginx is the **public edge**, so it overwrites `X-Forwarded-For` with the client socket IP it sees. If Nginx sits behind a CDN or LB, `$remote_addr` is the prior hop's IP rather than the end user's—configure trusted proxy / real-IP handling instead of trusting client-sent `X-Forwarded-For` directly.

On Tomcat, use Connector `proxyName`/`proxyPort`/`scheme` for a single fixed origin, or `RemoteIpValve`/Filter with trusted peers—avoiding conflicting interpretation across layers. Forwarded `https` does not encrypt proxy→Tomcat; add TLS re-encryption or mTLS if backend links cross untrusted networks.

## 5. Other reverse proxies and load balancers: general principles

Nginx is not the only option. HAProxy, Apache HTTP Server, cloud load balancers, and ingress controllers support WebSockets with varying syntax and behavior. Confirm in your exact product and version docs:

1. Listeners terminate TLS and route hostname/path to the right Tomcat backend.
2. HTTP/1.1 Upgrade handshakes pass cleanly—or extended `CONNECT` works end-to-end when supported.
3. After `101`, bidirectional frames tunnel cleanly without HTTP body buffering or content-length interference.
4. Post-upgrade **tunnel timeouts** can be tuned separately from regular HTTP timeouts.
5. Concurrent connection limits, backend draining, and disconnect notifications are well-defined.
6. Health checks poll dedicated HTTP readiness endpoints rather than opening long WebSockets per probe.
7. Access logs, metrics, and debugging tools capture upgraded sessions accurately.

In HAProxy HTTP mode, dedicated tunnel timeouts apply via `timeout tunnel`. In Nginx, `proxy_read_timeout` is key; cloud LBs often enforce **listener idle timeouts** outside Nginx/Tomcat files. Never copy timeout numbers across products without verifying exact semantics.

### 5.1. Health checks are not WebSocket handshakes

A backend returning `200` on `/health/ready` can still fail WebSockets due to wrong `/ws/chat` mapping, missing endpoint classes, blocked auth handshakes, or stripped `Upgrade` headers. Release gates need **both checks**: HTTP readiness for pool eligibility, plus a WebSocket smoke test connecting, exchanging a message, and closing cleanly.

## 6. How does Tomcat handle WebSockets?

Tomcat provides a WebSocket server implementation matching its Servlet/Jakarta generation. Applications declare endpoints while the container executes handshakes and manages WebSocket connections/sessions. Tomcat 9 uses `javax.websocket.*`; Tomcat 10+ uses `jakarta.websocket.*`. Never mix the two namespaces or package conflicting WebSocket API jars inside WARs.

Echo endpoint example using Jakarta WebSocket:

```java
package com.example.shop.ws;

import jakarta.websocket.OnMessage;
import jakarta.websocket.OnOpen;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;
import jakarta.websocket.server.ServerEndpointConfig;

@ServerEndpoint(value = "/ws/echo",
        configurator = EchoEndpoint.OriginCheck.class)
public class EchoEndpoint {

    public static class OriginCheck
            extends ServerEndpointConfig.Configurator {
        @Override
        public boolean checkOrigin(String origin) {
            // Example for a single public origin.
            return "https://app.example.test".equals(origin);
        }
    }

    @OnOpen
    public void onOpen(Session session) {
        session.setMaxIdleTimeout(120_000L);
        session.setMaxTextMessageBufferSize(64 * 1024);
    }

    @OnMessage
    public String onMessage(String message) {
        return message;
    }
}
```

Deployed inside `shop.war` at Context `/shop`, browsers connect to `wss://app.example.test/shop/ws/echo`. **The annotation path is relative to the webapp**, excluding context path `/shop`.

This minimal example is **not a hardened public endpoint**. Origin allowlisting checks a browser-supplied header—it does not authenticate users and cannot stop non-browser clients from spoofing `Origin`. Production endpoints need authentication/authorization at handshake and per sensitive message, payload size/content validation, rate limits, error/close cleanup, and resource caps. When supporting non-browser clients or multiple public origins, design Origin checks deliberately rather than allowing every Origin blindly.

### 6.1. Sample browser client

```javascript
const url = "wss://app.example.test/shop/ws/echo";
const socket = new WebSocket(url);

socket.addEventListener("open", () => {
  console.log("WebSocket open");
  socket.send("hello");
});

socket.addEventListener("message", (event) => {
  console.log("Server replied:", event.data);
});

socket.addEventListener("close", (event) => {
  console.log("WebSocket closed", event.code, event.reason);
  // Production clients can apply bounded reconnect + backoff.
});

socket.addEventListener("error", () => {
  console.warn("WebSocket transport error");
});
```

Browser JavaScript WebSocket APIs do not let you set arbitrary HTTP headers on the handshake like native HTTP clients. Cookies follow browser origin/path/security rules; subprotocols have their own rules and **are not automatically a safe channel for access tokens**. Avoid putting sensitive tokens in URL query strings, which leak into access logs and monitoring tools.

### 6.2. A WebSocket session is not an `HttpSession`

`jakarta.websocket.Session` represents an open WebSocket connection—distinct from `jakarta.servlet.http.HttpSession`. Handshakes may inspect cookies or authenticated principals, yet the container does not automatically turn `HttpSession` attributes into shared cross-node realtime state.

After the handshake, **no HTTP Servlet Filter chain runs per WebSocket frame** as it does for HTTP requests. Enforce connection authentication at handshake and message-level authorization inside endpoints/services. When a user logs out or loses permissions while a socket stays open, actively close or reject new messages—do not assume invalidating `HttpSession` automatically terminates every active WebSocket.

### 6.3. Threads and memory

An idle WebSocket does not permanently pin a Servlet worker thread, yet it still consumes a socket, memory, session state, and Connector/proxy resources. `@OnMessage` callbacks run on container-managed threads: avoid long blocking DB/HTTP calls inside callbacks without bounded queues, timeouts, and executors, and never spawn one dedicated thread per connection.

When broadcasting to thousands of clients, handle slow consumers and backpressure. Storing `Session` objects in a plain static non-thread-safe `HashSet` causes race conditions and classloader leaks across deploys; use a thread-safe registry with strict lifecycle cleanup on close/error and bounded outbound queues.

## 7. Timeouts: separating total lifetime from idle silence

A WebSocket connection may stay active for hours, yet a proxy can drop it after **a much shorter quiet period**. That is usually an idle timeout, not a cap on total age since handshake.

| Layer | Example timeout | What it typically measures | Consequence on expiration |
|---|---|---|---|
| Browser/client or SDK | Connection/heartbeat deadline | Missed heartbeat/ack or broken network | Client considers link dead and reconnects |
| Public LB/CDN | Idle connection timeout | No bytes flowing per listener policy | LB drops open connection |
| Nginx `proxy_read_timeout` | Gap between reads from upstream | Tomcat emits nothing for too long | Proxy closes tunnel |
| Nginx `proxy_send_timeout` | Gap between writes to upstream | Upstream stalls reading from proxy | Proxy errors/closes link |
| Tomcat WebSocket `Session` idle timeout | Inactivity window per implementation rules | Session idle too long with no valid activity | Container closes session |
| App heartbeat timeout | Missing Pong or heartbeat message | Client/network/backend unresponsive | App proactively closes and cleans up |

Never raise a timeout sky-high on one layer while ignoring others: the shortest timeout along the path usually wins. Document explicitly **which timeouts measure idle silence**, which bound total requests, which reset on data flow, and which apply post-upgrade.

### 7.1. Ping/Pong and heartbeats

WebSocket defines protocol-level Ping/Pong control frames. Servers send Ping, and compliant client stacks automatically reply with Pong. Browser JavaScript WebSocket APIs **cannot construct protocol Ping frames directly**; for browser-initiated heartbeats, implement an application-level message such as `{"type":"ping"}` with server replies/timeouts.

A practical rule sets the heartbeat interval **comfortably shorter** than the smallest idle timeout along the path, leaving margin for network jitter. For example, if a proxy upstream read timeout is 75 seconds, the server might send heartbeats every 20–30 seconds depending on environment. Those numbers are **illustrative**, not mandatory defaults. Heartbeats must actually transmit bytes across the wire—updating a `lastHeartbeat` variable in Java sends nothing through the proxy.

If only the client sends heartbeats upward while the server sends nothing back, a proxy enforcing a **read-from-upstream** timeout still sees silence from Tomcat and drops the socket. Check how each proxy counts idle activity and which direction traffic must flow.

### 7.2. Reconnects must never be immediate and unbounded

When connections drop, clients reconnect. If 50,000 browsers retry instantaneously after a node restart, they cause a **thundering herd**, hammering the fresh backend with TLS/HTTP handshakes and auth checks. Use exponential backoff with jitter, cap retry attempts or durations, and halt retries upon logout or revoked permissions.

Conceptual client delay strategy:

```javascript
const maxDelayMs = 30_000;
let failures = 0;

function reconnectDelay() {
  const exponential = Math.min(maxDelayMs, 1000 * 2 ** failures);
  failures += 1;
  return Math.floor(exponential * (0.5 + Math.random() * 0.5));
}

function resetAfterHealthyConnection() {
  failures = 0;
}
```

This calculates delay only—it is not a full reconnect manager. Production clients must handle online/offline transitions, tab closes, login/logout, credential refresh, duplicate messages, and stream resumption. A single `open` event does not prove data flow is healthy; reset backoff only after receiving a valid heartbeat or ack.

## 8. WSS, TLS termination, origin checks, and security

Pages loaded over HTTPS should connect via `wss://`, never `ws://` on public endpoints: browsers block mixed content and Internet traffic would travel unencrypted. With TLS termination at the reverse proxy, verify certificates/SNI match the public hostname; also secure proxy → Tomcat per your threat model.

Because WebSocket handshakes begin as HTTP, browsers attach cookies automatically per cookie policy. This introduces **Cross-Site WebSocket Hijacking (CSWSH)** risk if servers trust cookies without checking `Origin` and related controls. Enforce:

- Strict `Origin` allowlisting for browser clients, validating scheme, host, and port.
- Never treat an `Origin` header from non-browser clients as identity proof; authenticate via sessions, tokens, or appropriate mechanisms.
- Apply CSRF-equivalent handshake protections when relying on cookie authentication.
- Enforce authorization per endpoint, room/topic, resource, and message action—never let every logged-in user subscribe everywhere.
- Set cookie `Secure`, `HttpOnly`, and `SameSite` appropriately; keep tokens out of query strings and logs.
- Cap message sizes, frame rates, new handshakes per account/IP, subscriptions, and outbound queues.
- Sanitize untrusted JSON/binary payloads; never pass user data unsafely into commands, SQL, or HTML.
- Keep debug endpoints and admin WebSocket channels off the public Internet.

**WebSockets do not trigger `fetch()`-style CORS preflights**, so configuring CORS on REST APIs does not automatically protect WebSockets. Origin validation, authentication, authorization, and resource quotas must be tested independently.

### 8.1. Client IP and forwarded headers

If rate-limiting handshakes by IP, resolve client IPs through a trusted proxy chain (`RemoteIpValve`/LB policy) rather than trusting the leftmost client-supplied `X-Forwarded-For` element. Also remember IPs are not user identities: NAT, VPNs, mobile carriers, and CDNs share or rotate IPs dynamically.

### 8.2. WebSocket subprotocols and extensions

Handshakes can negotiate application subprotocols via `Sec-WebSocket-Protocol` and extensions like compression via `Sec-WebSocket-Extensions`. Proxies should forward negotiated headers cleanly without inventing unapproved subprotocols. Compression increases CPU/memory load and can pose risks with sensitive payloads; govern it explicitly and load-test it.

## 9. SSE: long-lived connections without `Upgrade`

SSE does not switch to the WebSocket protocol. The client issues an HTTP `GET`, the server replies `Content-Type: text/event-stream`, and **keeps the response open**, writing UTF-8 event blocks incrementally:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream; charset=utf-8
Cache-Control: no-cache, no-transform

: heartbeat

id: 842
event: status
data: {"online":true}

```

A blank line terminates an event. Lines starting with `:` are comments, useful as heartbeats keeping proxies active during quiet spells. If the server emits `id`, `EventSource` clients send `Last-Event-ID` on reconnect; **the server must implement replay/cursor logic** to avoid missing events—`Last-Event-ID` does not create durability by itself.

Minimal browser client:

```javascript
const events = new EventSource("/shop/events/status");

events.addEventListener("status", (event) => {
  const payload = JSON.parse(event.data);
  console.log("Online:", payload.online);
});

events.addEventListener("error", () => {
  console.warn("SSE disconnected; browser may reconnect");
});
```

A classic SSE failure is **proxy buffering**: Tomcat flushes every event promptly, yet Nginx buffers output and delivers batches seconds or minutes late. Dedicated SSE route config:

```nginx
location /shop/events/ {
    proxy_pass http://tomcat_websocket;
    proxy_http_version 1.1;
    proxy_set_header Host              $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Forwarded-For   $remote_addr;

    proxy_buffering off;
    proxy_cache off;
    proxy_read_timeout 90s;
}
```

`proxy_buffering off` and `proxy_cache off` serve **SSE**, not as a replacement for WebSocket `Upgrade`. Some apps also send `X-Accel-Buffering: no` to turn off Nginx buffering per response; whether it works depends on Nginx config allowing that header. Always verify events arrive at the browser **immediately on server flush**, rather than checking only for status `200`.

Other SSE considerations include browser per-origin connection caps under HTTP/1.1, proxy idle timeouts, auth cookies, CDN caching, and reconnect storms on deploys. HTTP/2 multiplexing eases per-origin connection limits without solving server-side resource constraints.

## 10. Long polling: repeated waiting requests, not a WebSocket

Long polling flow:

1. Client sends `GET /shop/notifications/poll?cursor=421`.
2. Tomcat waits for new events or until a request deadline; async Servlets free worker threads while waiting.
3. On new events, the server returns JSON with the updated cursor; on empty timeout, it returns `204 No Content` per contract.
4. Client immediately sends the next poll with the new cursor, adding backoff on errors and stopping on logout.

```mermaid
sequenceDiagram
    participant C as Browser
    participant P as Proxy
    participant T as Tomcat async servlet
    C->>P: GET /poll?cursor=421
    P->>T: HTTP request
    Note over T: Hold request in async mode waiting for event
    T-->>P: 200 + events + cursor=422
    P-->>C: JSON response
    C->>P: GET /poll?cursor=422
    P->>T: HTTP request
    Note over T: No event before deadline
    T-->>P: 204 No Content
    P-->>C: 204 No Content
```

Long polling remains subject to normal HTTP timeouts. If the app holds polls up to 25 seconds, ensure proxy/LB/client timeouts do not sever connections after 10 seconds. Equally, avoid infinite waits: `AsyncContext.setTimeout()` bounds Servlet lifetimes, and cancel/disconnect listeners must clean up event subscriptions if clients abort early.

Each poll may land on a different Tomcat node; if events live only in node A's memory while the next poll hits B, messages get dropped. Use persistent cursors backed by a shared event source or explicit routing—never assume sticky sessions guarantee message durability.

## 11. Managing Tomcat connections and resources

Handling 1,000 short HTTP requests/sec behaves very differently from holding 100,000 idle WebSocket connections. For long-lived connections, track **concurrency** rather than request rate alone:

- Open connection limits on Connectors and proxies (`maxConnections` and version-specific settings).
- Worker thread pools and message callbacks; open sockets do not equate to busy worker threads.
- OS file descriptors/sockets, `ulimit`, ephemeral ports, and proxy/LB connection capacity.
- Memory per WebSocket session, user state, subscriptions, text/binary buffers, and TLS state where terminated.
- CPU spent on handshakes, JSON parsing, TLS, compression, and broadcast fan-out.
- Outbound queues for slow consumers; never let one slow client grow heap unboundedly.
- DB/HTTP client pools if handlers perform downstream I/O; never block workers indefinitely.

### 11.1. Distinguishing busy workers from open sockets

With NIO/NIO2 Connectors, thousands of idle sockets stay open without dedicating a running worker thread per socket. Still, each socket occupies descriptors and memory; if many clients burst messages simultaneously, workers, executors, and dependency pools can saturate fast. Measure **open connections**, **active message processing**, **queue depth**, and **message latency** together.

`maxThreads` does not impose a 1:1 cap on WebSocket connections. Conversely, low `currentThreadsBusy` does not prove the OS or proxy can absorb another 10,000 WebSocket sessions.

### 11.2. Capacity estimation and backpressure

Never size capacity from a marketing benchmark's maximum idle connection number. Load tests should simulate:

- Connection arrival rate/sec and TLS handshake cost.
- Idle vs. active message-sending client ratios.
- Message sizes, average fan-out, and heartbeat frequency.
- Backend count, session routing, and restart/drain timings.
- Network RTT, packet loss, mobile reconnects, and offline spikes.
- Slow consumers, outbound buffering, and losing one backend node.

Under overload, shed new handshakes, cap subscriptions, throttle update rates, or disconnect overly slow clients per policy—**never** just grow heap or leave queues unbounded.

## 12. Load balancing WebSockets across multiple Tomcat nodes

An upgraded WebSocket connection stays pinned to **the single backend picked at handshake** for the life of that socket. An LB cannot slice a message stream mid-connection and route half to another Tomcat like stateless HTTP requests. When that backend dies, the socket drops and the client must reconnect—potentially landing on a different node.

```mermaid
flowchart TD
    C1[Client A] --> LB[Load balancer]
    C2[Client B] --> LB
    LB -->|WebSocket A| N1[Tomcat 1]
    LB -->|WebSocket B| N2[Tomcat 2]
    N1 --> PUB[Shared pub/sub or event broker]
    N2 --> PUB
    PUB --> DB[(Durable event/data store when needed)]
```

If chat rooms live inside `static Map<String, List<Session>>` on Tomcat 1, Tomcat 2 knows nothing about those sessions. Cross-node broadcasting requires an event broker/pub-sub, shared presence, or distributed messaging layer. When messages cannot be lost, add durable storage, message IDs, acks, and replay; transient pub-sub alone does not provide transactions or exactly-once delivery.

### 12.1. What sticky sessions help with—and what they don't

Session affinity keeps related HTTP calls landing on the node holding local `HttpSession`, helpful when WebSocket handshakes read login state from that session. Yet **an open WebSocket is already bound to one backend**; sticky sessions cannot migrate a live socket seamlessly when a backend is removed.

Sticky routing also never replaces replication or shared stores. After a node failure, reconnecting clients can hit another node and lose local state. Verify authentication, room subscriptions, and cursor resumption work smoothly on new nodes.

### 12.2. Load balancing cannot rely on handshake rate alone

Round-robin across **new handshakes** can skew resource usage dramatically: one client might sit idle all day while another streams nonstop. Least-connections or weighted algorithms help, subject to proxy capabilities, health checks, stickiness, and workload patterns. Monitor active WebSocket connections per node, message throughput, and CPU/memory to tune distribution rather than assuming one algorithm always wins.

## 13. Draining and rolling deployments without abrupt drops

During WAR/Tomcat upgrades, a single backend may hold tens of thousands of open WebSockets. Running `systemctl stop tomcat` immediately drops all sockets at once, triggering a massive reconnect storm. Design a graceful deployment sequence:

1. Mark the node **not-ready/draining** at the LB so new connections and handshakes stop arriving.
2. Keep existing connections open within a bounded drain window consistent with SLOs.
3. Notify clients to prepare for reconnect if your application protocol supports it; skip clients already unresponsive.
4. Send valid WebSocket Close frames (e.g., code `1001 Going Away` where supported), clean up subscriptions as the drain deadline arrives.
5. Wait for active connections to drop below target threshold; monitor impact if forced termination is required.
6. Boot the new version, verify readiness plus WebSocket smoke test, rejoin the pool, and watch reconnection rates.

```mermaid
sequenceDiagram
    participant LB as Load balancer
    participant O as Old Tomcat
    participant C as Browser
    participant N as New Tomcat
    LB->>O: Mark draining (no new handshakes)
    O-->>C: App event: server restarting (if supported)
    O-->>C: WebSocket Close (1001 Going Away)
    C-->>C: Backoff + jitter
    LB->>N: New node passes readiness + WS smoke test
    C->>LB: Reconnect WebSocket
    LB->>N: New handshake
    N-->>C: 101 Switching Protocols
    C->>N: Resubscribe, resume cursor
```

**Connection draining does not transfer a live TCP/WebSocket tunnel onto another node.** Preserve continuity via resume tokens/cursors, idempotency, deduplication, and externalized state. Never treat a raw WebSocket session ID as a durable business transaction identifier.

### 13.1. State recovery after reconnect

On reconnect, clients should:

- Re-authenticate / refresh credentials per policy and confirm active permissions.
- Re-subscribe to authorized rooms/topics/streams.
- Send the last processed message ID or cursor if the app supports replay.
- Avoid duplicating side-effecting operations when prior acks were lost by using message IDs and idempotency keys.
- Handle out-of-order or duplicate events per system contract.

If your app lacks replay, state clearly that delivery is "best-effort realtime" rather than claiming WebSockets guarantee zero message loss.

## 14. WebSocket close codes and interpreting disconnects

WebSocket Close frames carry status codes where applicable. Commonly observed codes:

| Close code | Common meaning | Notes |
|---|---|---|
| `1000` | Normal Closure | Intentional clean shutdown by client/server, not an error |
| `1001` | Going Away | Browser navigated away or server restarting/shutting down |
| `1002` | Protocol Error | Malformed frame or protocol violation |
| `1008` | Policy Violation | Application rejected due to policy/authorization contract |
| `1009` | Message Too Big | Message exceeded allowed size limit |
| `1011` | Internal Error | Server hit an unexpected condition preventing completion |
| `1006` | Abnormal Closure (observed client/API-side) | **Never sent** inside a Close frame; indicates connection dropped without a clean Close |

Do not blame every `1006` on "Tomcat crashed." LB idle timeouts, proxy reloads, mobile network drops, firewalls, failovers, and closed browser tabs all produce `1006`. Correlate close timestamps with proxy logs, Tomcat logs, backend health, and heartbeat metrics.

## 15. Testing handshakes externally and per backend

### 15.1. Testing with a real WebSocket client

Use tools like `wscat` or `websocat` if installed and authorized in your test environment:

```bash
# Example: pre-installed WebSocket CLI client.
wscat -c wss://app.example.test/shop/ws/echo

# Or use websocat if available.
websocat wss://app.example.test/shop/ws/echo
```

Send `hello`, confirm `hello` echoes back, leave the socket idle past typical failure windows, then test clean close and reconnect. For authenticated endpoints, supply test credentials securely without pasting production tokens into shell history.

### 15.2. `curl` tests the HTTP/1.1 handshake only—it does not replace a WebSocket client

To confirm the proxy passes `Upgrade` headers, send an RFC 6455 handshake:

```bash
curl --http1.1 -i -N --max-time 5 \
  -H 'Connection: Upgrade' \
  -H 'Upgrade: websocket' \
  -H 'Sec-WebSocket-Version: 13' \
  -H 'Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==' \
  -H 'Origin: https://app.example.test' \
  https://app.example.test/shop/ws/echo
```

With an authorized test endpoint and valid handshake, you should observe `101 Switching Protocols`. However, `curl` **does not send, receive, or parse WebSocket frames** like a real client. Exiting due to `--max-time` after `101` does not mean the handshake failed—inspect the initial HTTP response. Never treat this command as full end-to-end validation without testing actual message exchange.

### 15.3. Inspect each hop, not just the public hostname

When public handshakes fail, check authorized layers sequentially:

1. Public `wss://` via CDN/LB/Nginx: verify DNS, TLS certificate/SNI, and HTTP status.
2. Nginx access/error logs: verify `Upgrade`, upstream status, and chosen upstream node.
3. Tomcat access and application logs: verify endpoint received handshake and `@OnOpen` fired.
4. Test directly against the backend over internal staging/diagnostic networks when permitted; never expose backends to the Internet to test.
5. Verify message send/receive, idle survival, close codes, and post-drain reconnects.

While `curl --resolve` pins a specific edge IP while keeping hostname/SNI for TLS/HTTP testing, it cannot force a connection past an LB onto one hidden backend. Use diagnostic routes or infrastructure-level target selection to test individual backends.

## 16. Testing SSE and long polling through a proxy

For SSE, verify **event arrival timing**, not merely HTTP `200`:

```bash
# --no-buffer makes curl print data immediately as received.
curl -N --fail --silent --show-error \
  -H 'Accept: text/event-stream' \
  https://app.example.test/shop/events/status
```

If the server emits heartbeats/events every 20 seconds yet your terminal prints nothing for minutes and then dumps a batch at once, check `proxy_buffering`, CDN caching, compression middleware, and server flushing. Never treat increasing timeouts as the first fix.

For long polling, verify each poll finishes cleanly before proxy/client deadlines, cursors advance properly, and clients back off on `429`/`503`. With `AsyncContext`, verify timeout/error listeners clean up event subscriptions so client disconnects never leak memory.

## 17. Observability for long-lived connections

Standard HTTP access logs write entries when a request completes. For WebSocket upgrades, many proxies write the access log line only when **the tunnel closes**, not at handshake time. Dashboards tracking only requests/sec and `101` counts in access logs lag behind live open-connection state.

Key metrics to collect:

| Metric / log | Question answered |
|---|---|
| Active WebSocket connections per node/version | How many tunnels are open on each backend right now? |
| Handshake attempts, `101` successes, `401`/`403`/`404` rejects, proxy `502`/`504` | Are failures due to auth, routing, or upstreams? |
| Connection lifetimes and close codes | Are sockets dropping abruptly or closing cleanly? |
| Inbound/outbound message rates and sizes | Does processing throughput diverge from connection count? |
| Heartbeat RTT, missed heartbeats, reconnect rates | Are idle timeouts or network drops increasing? |
| Outbound queue depth, dropped messages, slow consumers | Is memory backlog building up? |
| CPU, heap, GC, file descriptors, busy threads, open sockets | Which Tomcat/OS/proxy resource is saturating? |
| LB upstream health and backend distribution | Is load balanced evenly or skipping a node? |
| SSE delivery lag and long-poll timeout counts | Are streams buffered or timing out early? |

Log request/correlation IDs, backend/version, endpoint type, and close reasons without exposing credentials. Never log raw `JSESSIONID`, bearer tokens, sensitive WebSocket payloads, or high-cardinality user IP metric labels. For tracing, emit a random non-credential connection ID governed by retention rules.

### 17.1. Tracking lifecycle milestones

Track distinct WebSocket lifecycle transitions:

```text
connect-attempt -> handshake-accepted -> on-open
              -> message/ping/pong -> close-requested
              -> on-close / transport-error -> cleanup
```

If logs show `on-open` without a matching `on-close`, the process may have been killed, the link severed silently, or instrumentation missed an edge case; never assume the container invokes cleanup callbacks on hard crashes. Make recovery and cleanup resilient when close events never arrive.

## 18. Symptom-based troubleshooting

| Symptom | Common cause | First thing to check |
|---|---|---|
| Browser reports `WebSocket connection failed`, status `404` | Wrong `/shop` Context, endpoint path, or proxy URI rewrite | Compare public URL, `proxy_pass`, `@ServerEndpoint` path, and Tomcat deploy logs |
| Handshake returns `400`/`426` | Missing/invalid `Upgrade`, version, key, or protocol expectations | Inspect request/response headers at each hop and Tomcat WS mapping |
| Handshake returns `401`/`403` | Rejected cookie/token, `Origin` policy, or missing permission | Inspect cookie scope, auth, and authz; never weaken policies blindly |
| Proxy returns `502`/`504` | Upstream unreachable, Connector error, or proxy timeout | Check Nginx error logs, backend health, and internal handshake |
| Works directly on Tomcat, fails `101` through Nginx | Missing `proxy_http_version 1.1` or `Upgrade`/`Connection` | Check location block and `$connection_upgrade` map |
| Socket drops cleanly around 60–75 seconds idle | Proxy/LB idle timeout or missing server→client heartbeat | Measure time from last byte to close; check all hop timeouts |
| Repeated `1006` closures | Unclean drop without Close frame: network, proxy, backend stop, idle | Correlate LB/proxy logs, backend restarts, heartbeats, and network |
| SSE arrives in delayed bursts | Proxy buffering, caching, or compression middleware holding chunks | Check `proxy_buffering off`, server flushes, and event timestamps |
| Long polling hits `504` repeatedly | Proxy timeout shorter than async request deadline | Align deadlines cleanly and return contract-defined timeout response |
| Messages lost after rolling deploy | Reconnect hit another node, memory-only state, or missing cursor/replay | Add broker/shared state, idempotency, and replay/resubscribe |
| REST login works yet WS rejected | Cookie `Path`/`Domain`/`SameSite`/`Origin`, or differing WS auth | Inspect handshake cookies and validation; avoid tokens in URLs |
| Sockets climb, heap/FDs exhaust | Missing cleanup, unbounded subscriptions, or growing outbound queues | Measure active sessions, close lifecycle, and enforce limits |
| Only one node fails | Divergent config/version/endpoint/TLS or undeployed WAR | Diff image digests, Connectors, proxy routes, and node metrics |
| HTTP/2 enabled yet WS breaks | Confusing HTTP/1.1 Upgrade with extended `CONNECT` or unsupported version | Check protocol per hop; use HTTP/1.1 where needed |

### 18.1. Ordered investigation steps

1. Identify public endpoint, Context path, and mechanism (WebSocket, SSE, long polling).
2. Verify TLS, SNI, `Host`, `Origin`, and cookies match the public URL.
3. Check whether handshake returns `101` or `4xx`/`5xx`; only investigate idle timeouts once handshakes succeed.
4. Inspect proxy upstream protocol, `Upgrade`, `Connection`, and `proxy_pass`/path rewrites.
5. Verify Tomcat deployed the endpoint, `javax`/`jakarta` namespace matches, `@OnOpen` logs, and auth rules.
6. If connections open then drop later, measure silence gaps, heartbeat direction, close codes, and node restarts/draining.
7. If connections stay up yet data lags, inspect proxy buffering (SSE), queues/backpressure (WS), dependencies, and workers.
8. If failures happen only on failover, verify shared messaging, state resumption, session stores, and reconnect logic.
9. Fix at the right layer, deploy cleanly, and test with a **brand-new connection** rather than reloading over a stale socket.

## 19. Example production WebSocket rollout plan

Suppose `/shop` adds realtime notifications across two Tomcat instances behind Nginx:

1. **Architecture:** document `wss://app.example.test/shop/ws/notifications`, TLS termination point, hops to Tomcat, and any SSE/long-polling routes.
2. **WebSocket endpoint:** define URL path, `Origin` allowlist, authentication, max message size, idle/heartbeat rules, and cleanup lifecycle.
3. **Proxy:** configure HTTP/1.1 `Upgrade`/`Connection` on the WS route; preserve public `Host` and scheme across the trusted boundary; lock down backend ports.
4. **Timeouts:** audit Nginx/LB and WebSocket session timeouts; emit server→client heartbeats below the lowest idle threshold.
5. **Load testing:** simulate idle connections, message bursts, slow consumers, and reconnect storms while monitoring FDs, heap, CPU, and workers/executors.
6. **Multi-node:** ensure subscriptions, event fan-out, and event cursors span nodes—never rely on single-node `static Map` state for cluster-wide features.
7. **Smoke test:** connect a real WebSocket client, send a message, receive an ack, wait past idle windows, close cleanly; test SSE flush if used.
8. **Rollout:** drain nodes one at a time, handle graceful close/reconnect, deploy new version, pass readiness and WS smoke test, then rejoin pool.
9. **Observability:** dashboard active WS connections, `101`/error rates, `1006` closes, reconnects, heartbeat lag, outbound queues, LB health, and user-visible event latency.
10. **Recovery:** kill one backend in staging and verify clients reconnect with backoff, re-subscribe, and replay events per contract.

## 20. Production checklist

### Handshake and routing

- [ ] Public URL, WebSocket path, Tomcat Context path, and upstream path rewrites are clearly defined.
- [ ] Frontend uses WSS/TLS with valid certificates; backend TLS matches threat model.
- [ ] For HTTP/1.1 WebSockets, proxy forwards `Upgrade` and `Connection` properly and valid handshakes return `101`.
- [ ] HTTP/1.1 Upgrade is distinguished from HTTP/2 extended `CONNECT` and verified against actual support.
- [ ] Smoke tests exchange real WebSocket messages rather than testing HTTP readiness alone.

### Security and sessions

- [ ] Tomcat backend accepts traffic only from approved proxies/networks.
- [ ] `Host`/scheme/client IP follow the trust chain; raw client `X-Forwarded-For` is distrusted.
- [ ] Handshakes enforce authentication, `Origin` policy, and authorization; sensitive messages re-verify permissions.
- [ ] Cookies/tokens never leak in URLs or logs; logout/revocation handles open sockets.
- [ ] Caps exist for message size, handshake rate, subscriptions, and slow consumers.

### Lifetime and scalability

- [ ] Lowest idle timeout measured across every hop, including cloud LB/CDN.
- [ ] Heartbeats flow in the exact direction required by timeouts with verified intervals and margins.
- [ ] Never dedicate one blocking thread/task per WebSocket connection indefinitely.
- [ ] Limits and capacity plans exist for sockets/FDs, heap, workers, queues, and reconnect storms.
- [ ] Across multiple nodes, event fan-out, session auth, and resume/replay do not depend on single-node RAM where business needs require durability.

### SSE, long polling, and deployment

- [ ] SSE serves `text/event-stream`, flushes per event, and avoids unintended proxy buffering/caching.
- [ ] Long polling enforces sound deadlines, timeout/disconnect cleanup, and cursors where needed.
- [ ] Rolling deploys/drains stop new handshakes before stopping nodes; clients reconnect with backoff + jitter.
- [ ] Tested failover, close codes, subscription restoration, and message deduplication/idempotency.
- [ ] Metrics track active connections, `101`/4xx/5xx, idle closes, missed heartbeats, reconnects, and slow-consumer queues.

## Conclusion

WebSockets behind a reverse proxy require more than raising timeouts. For HTTP/1.1, the proxy must forward **`Upgrade` and `Connection`** so Tomcat returns `101 Switching Protocols`, then sustain a bidirectional tunnel without severing idle links prematurely. Other long-lived patterns work differently: SSE needs unbuffered streaming responses, while long polling needs bounded deadlines and disconnect cleanup. Across multi-node Tomcat clusters, each upgraded socket binds to one backend for its lifetime; failover and rolling deployments depend on client reconnects, resubscription, shared messaging, and often cursors/replay. In production, validate **real handshakes, message delivery, TLS and Origin/auth, idle timeouts, heartbeats, draining, resources, and observability** end-to-end across browser → proxy → Tomcat.
