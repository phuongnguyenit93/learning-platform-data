# WebSocket in Tomcat's Role

Apache Tomcat does not only serve regular HTTP requests for Servlets and JSPs. Tomcat can also act as a **WebSocket server**: accepting connection establishment requests, upgrading the protocol when conditions are met, and then passing bidirectional messages between clients and a Java application's **WebSocket Endpoint**. This is the foundation for chat, near-real-time notifications, live dashboards, multi-user collaboration, or features that require the server to proactively push data to clients.

Unlike clients repeatedly calling GET to fetch new information, a WebSocket connection typically persists long after the initial setup step. Therefore, the operational challenge does not stop at returning HTTP 200 quickly: Tomcat must manage **many long-lived connections, frames, ping/pong, buffers, callbacks, security, and timeouts**. Load balancers, rolling deployments, and application sessions also need to be designed for this connection model.

This lesson belongs to the **WebSocket** chapter of the **RUNTIME_SERVLET_CONTAINER_TOMCAT** module, in the context of learning the architecture and operation of Tomcat as a servlet container for Java web applications. The main scope is **Tomcat's role in a WebSocket connection**, the Jakarta WebSocket API, handshake flow, endpoint lifecycle, and production considerations. Examples use a hypothetical application with context path /orders; hosts, ports, and versions are for illustration only.

## 1. What problem does WebSocket solve?

Regular HTTP request/response follows this cadence:

~~~text
Client -> GET /updates -> Server -> response
Client -> GET /updates -> Server -> response
Client -> GET /updates -> Server -> response
~~~

Polling can generate many requests carrying no new data. WebSocket allows client and server to exchange messages over a single connection after a successful handshake:

~~~text
Client -> HTTP WebSocket handshake -> Tomcat
Client <-> WebSocket connection <-> Tomcat WebSocket Endpoint
      <- event/update from server whenever needed
      -> message/command from client whenever needed
~~~

WebSocket is suitable when **bidirectional, frequent, low-latency communication** is needed. However, it is not a mandatory choice for every near-real-time feature:

| Mechanism | Exchange pattern | Suitable scenario |
|---|---|---|
| HTTP polling | Client calls repeatedly | Low update frequency, simple requirements |
| HTTP long polling | Server holds request until event/timeout | When WebSocket cannot be used, HTTP-compatible environments |
| Server-Sent Events (SSE) | Unidirectional stream server → client over HTTP | Notifications/progress requiring only server → client direction |
| WebSocket | Bidirectional over a stateful connection | Chat, real-time updates with messages from both sides |

WebSocket **does not automatically guarantee** system-wide ordering, durable storage, exactly-once delivery, offline queues, automatic connection recovery, or pub/sub across multiple nodes. Those are the responsibility of the application protocol and supporting infrastructure.

## 2. How is WebSocket based on HTTP?

According to **RFC 6455**, WebSocket over HTTP/1.1 typically starts with an HTTP GET requesting an *Upgrade*:

~~~http
GET /orders/echo HTTP/1.1
Host: app.example.com
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
Origin: https://app.example.com
~~~

If the route, policy, and protocol version are valid, the server responds:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
~~~

Sec-WebSocket-Accept is computed from the key value in the request according to the standard algorithm; the example above uses the sample key/accept pair from RFC 6455. This header proves the server understands the handshake, **not a user identity authentication mechanism**.

After the **101 Switching Protocols** response, with HTTP/1.1, that TCP/TLS connection switches to exchanging **WebSocket frames**; each subsequent message is **not a new HTTP request** passing through servlet mapping like GET/POST.

Components of the handshake:

| Component | Role |
|---|---|
| GET and path /orders/echo | Selects the registered Context and Endpoint |
| Upgrade: websocket | Requests protocol upgrade |
| Connection: Upgrade | Specifies the Upgrade token as hop-by-hop for HTTP/1.1 |
| Sec-WebSocket-Key | Nonce for the handshake; not a login token |
| Sec-WebSocket-Version: 13 | WebSocket version per RFC 6455 |
| Sec-WebSocket-Accept | Value computed by the server to confirm the handshake |
| Origin | Origin of the browser page initiating the connection; must be checked by the server per policy |
| Sec-WebSocket-Protocol | Negotiates a subprotocol if supported by the application |
| Sec-WebSocket-Extensions | Negotiates extensions, such as compression, if supported |

If the handshake is invalid, Tomcat/proxy/application may return 400, 401, 403, 404, 426, or another status depending on the cause and policy. **101 only proves that a connection was established, not that the client is authorized to perform every operation in the system.**

### WebSocket over HTTP/2

Some implementations support WebSocket over HTTP/2 via the **extended CONNECT** mechanism per RFC 8441, which differs from the HTTP/1.1 Upgrade header and status 101 sequence. Actual support depends on the Tomcat version, Connector configuration, proxy/ingress, and client; do not assume that merely enabling HTTP/2 on a public TLS listener means every WebSocket automatically uses extended CONNECT.

When investigating production, determine whether the client → proxy → Tomcat path is running HTTP/1.1 Upgrade or a supported WebSocket-over-HTTP/2 variant; if there is conversion between hops, inspect both ends.

## 3. What does Tomcat do in the WebSocket path?

~~~mermaid
flowchart LR
    B["Browser / Native client"] -->|wss://| P["TLS ingress / reverse proxy"]
    P -->|"HTTP Upgrade or supported protocol"| C["Tomcat Connector / Coyote"]
    C --> R["Catalina Host and Context"]
    R --> U["WebSocket handshake / server container"]
    U --> E["Jakarta WebSocket Endpoint in WAR"]
    E --> A["Application service / message broker"]
    E -->|Message, Close, Ping/Pong| U
    U --> C
    C --> P
    P --> B
~~~

Tomcat is responsible for:

1. **Accepting the HTTP/TLS connection** at the configured Connector.
2. **Selecting the Host and Context** from the host name, context path, and application routing.
3. **Recognizing the WebSocket handshake**, validating the upgrade request per the container and endpoint mechanism.
4. **Handing off the connection** from regular HTTP processing to WebSocket processing when the upgrade succeeds.
5. **Parsing and generating WebSocket frames**, following masking, fragmentation, control frame, and close handshake rules.
6. **Managing WebSocket Sessions, callbacks, sending APIs, limits, and timeouts** at the WebSocket container layer.
7. **Invoking the application's Endpoint code** on open, message receipt, error, or connection close.
8. **Releasing resources** when the connection closes, times out, or the application/process stops.

The application remains responsible for determining identity, roles, per-message permissions, payload protocol, persistence, idempotency, business action limits, cross-node broadcasting, and reconnection.

### What Tomcat does not automatically provide

- It does not automatically turn each WebSocket message into an HTTP request to re-run the Servlet Filter chain from the beginning.
- It does not automatically create a durable message queue if the client is offline.
- It does not automatically synchronize the list of WebSocket sessions across JVMs in a cluster.
- It does not automatically authenticate and authorize every message just because the handshake returned 101.
- It does not automatically guarantee client reconnection after a load balancer or pod restart.

Tomcat is the **server-side transport and runtime container** for WebSocket; event logic and distributed consistency belong to the application/system.

## 4. Jakarta WebSocket API and Tomcat versions

Tomcat implements the WebSocket server API in the Java Servlet ecosystem. Applications can write Endpoints using an annotation-based or programmatic model:

| Model | Components | Meaning |
|---|---|---|
| Annotation-based | @ServerEndpoint, @OnOpen, @OnMessage, @OnClose, @OnError | Declares endpoints and callbacks |
| Programmatic | Endpoint, EndpointConfig, MessageHandler | Registers and handles messages explicitly |
| Server-side container | ServerContainer | Manages endpoints and default limits |
| Connection-level | jakarta.websocket.Session | Represents a WebSocket connection of an endpoint |
| Send API | RemoteEndpoint.Basic / RemoteEndpoint.Async | Sends text/binary synchronously or asynchronously |

**Tomcat 9** uses the javax.websocket namespace from legacy Java EE/Jakarta WebSocket. **Tomcat 10.1 and Tomcat 11** use the jakarta.websocket namespace. When migrating a WAR from Tomcat 9 to 10+, you cannot simply copy javax.websocket imports unchanged and expect compatibility.

In a WAR application running on Tomcat with a WebSocket implementation, the Jakarta WebSocket API is typically provided by the container. When using Maven, the WebSocket API dependency should have scope provided to avoid packaging an incompatible API/container version:

~~~xml
<dependency>
    <groupId>jakarta.websocket</groupId>
    <artifactId>jakarta.websocket-api</artifactId>
    <version>2.1.1</version>
    <scope>provided</scope>
</dependency>
~~~

The version in the example is for the API 2.1 branch; cross-check the Jakarta WebSocket version actually supported by the running Tomcat. Do not package Tomcat's internal implementation JARs into WEB-INF/lib just to “enable WebSocket”; this easily causes classloader duplication and API conflicts.

### Which web application is an Endpoint attached to?

If the WAR is deployed at context path /orders and has @ServerEndpoint("/echo"), the typical URL is:

~~~text
ws://localhost:8080/orders/echo
wss://app.example.com/orders/echo
~~~

The wss scheme corresponds to WebSocket running over TLS, similar to HTTPS. The external path may differ if a reverse proxy rewrites the context path; always verify the actual route and Host forwarded to Tomcat.

## 5. Java WebSocket Endpoint Example

The simplest example is an *echo* endpoint: receiving a text message from a client and sending back prefixed text. The annotation API makes the four milestones clear: **connection open, message receipt, connection close, and error**.

~~~java
package com.example.orders.websocket;

import jakarta.websocket.CloseReason;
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
        // Limits for illustration purposes; adjust per workload.
        session.setMaxIdleTimeout(120_000L);
        session.setMaxTextMessageBufferSize(8 * 1024);
    }

    @OnMessage
    public String onMessage(String message) {
        // Return a String for the container to send as a text message.
        if (message.length() > 1024) {
            return "error: message too long";
        }
        return "echo: " + message;
    }

    @OnClose
    public void onClose(Session session, CloseReason reason) {
        // Release registrations/resources attached to the connection.
        // Do not write raw tokens or user data to logs.
    }

    @OnError
    public void onError(Session session, Throwable cause) {
        // Report metric/error event while limiting sensitive information.
    }
}
~~~

The example uses the Java API corresponding to Tomcat 10.1+ and assumes Tomcat already supports WebSocket per its distribution. When the WAR runs and the endpoint is successfully discovered/registered, the endpoint has path /echo **inside the Context**. No separate Servlet is needed to handle each text message.

Limitations of the example:

- The String length check above is an **illustrative business limit**, not a replacement for container-enforced byte or buffer limits.
- It lacks authentication, authorization, rate limiting, JSON processing, message quotas, or a reconnect strategy; do not use it as-is for a sensitive system.
- Returning a String from @OnMessage is a simple API way to send a message; for systems sending many messages or needing backpressure, use AsyncRemote and manage a per-connection queue.
- @OnError is not a place that guarantees all network disconnects are observed immediately. Independent heartbeats, timeouts, and metrics are needed.

### Distinguishing Endpoint instance and Session

Under the default annotation model, the container typically creates an Endpoint instance per connection; the same EchoEndpoint class can have multiple instances active simultaneously. **Static fields, singleton services, registries, or shared caches remain shared resources** that require thread safety.

The jakarta.websocket.Session object represents **a WebSocket connection**, providing its ID, open/closed state, user principal when present, negotiated subprotocol, remote endpoints, and attributes. It is **not** jakarta.servlet.http.HttpSession used to store HTTP state across requests.

## 6. Browser client: establishing and closing a connection

The WebSocket API is built into modern browsers:

~~~javascript
const socket = new WebSocket("wss://app.example.com/orders/echo");

socket.addEventListener("open", () => {
  socket.send("Xin chào Tomcat!");
});

socket.addEventListener("message", (event) => {
  console.log("Server message:", event.data);
});

socket.addEventListener("error", () => {
  console.error("WebSocket error; check Network and server logs");
});

socket.addEventListener("close", (event) => {
  console.log("Closed:", event.code, event.reason, event.wasClean);
});

// When the connection is no longer needed:
// socket.close(1000, "Client finished");
~~~

Browsers typically only allow WebSocket from HTTPS pages over **wss://**. An HTTPS-protected page should not open an unencrypted ws:// path due to mixed-content policy and eavesdropping risk. For localhost dev pages, ws:// can be used in an appropriate testing environment.

The Browser WebSocket API **does not allow applications to arbitrarily set all HTTP request headers**, for example you cannot add Authorization: Bearer ... in the usual fetch way. Authentication design therefore typically relies on secure session cookies, a supported gateway/handshake, or a purpose-built token mechanism; do not put long-lived tokens into the URL query just for programming convenience because URLs can enter access logs, history, and monitoring systems.

### Client-side states

| readyState | Meaning |
|---|---|
| CONNECTING (0) | Performing connection/handshake |
| OPEN (1) | Connection ready to send/receive |
| CLOSING (2) | Starting close handshake |
| CLOSED (3) | Closed or unable to connect |

Calling send() when the socket is not OPEN or is already closed can cause an error or fail to send as expected. The application needs to manage UI state, retry with backoff, maximum attempt count, and data recovery on reconnect; do not loop connections continuously in an unbounded loop when the backend is unavailable.

## 7. Lifecycle of a WebSocket connection in Tomcat

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant P as Reverse proxy
    participant T as Tomcat / WebSocket runtime
    participant E as Application Endpoint
    B->>P: GET + Upgrade (or supported handshake)
    P->>T: Forward handshake with correct protocol
    T->>E: Check route, origin, and auth policy
    T-->>B: HTTP/1.1 101 Switching Protocols
    T->>E: @OnOpen(Session)
    B->>T: Text/Binary frame
    T->>E: @OnMessage(...)
    E->>T: Send text/binary
    T-->>B: WebSocket frame
    B->>T: Close frame
    T->>E: @OnClose(Session, reason)
    T-->>B: Close frame and release connection
~~~

The diagram omits specific handshake/configurator callbacks. The order of callbacks/closing depends on circumstances and errors, so do not infer that every network failure always triggers @OnClose at the exact moment the user loses connectivity.

### Core API events

| Event | When it occurs | What the application needs to do |
|---|---|---|
| @OnOpen | After the WebSocket connection is established | Verify security context, register connection, set limits |
| @OnMessage | When receiving a message of the registered type | Validate payload, check permissions, process without long blocking |
| @OnClose | Connection closes per close handshake or runtime detects loss | Remove connection from registry, release state |
| @OnError | Container detects an error related to Endpoint/session | Record audit/metric, avoid leaking secrets, and classify error |

An Endpoint may be invoked by different worker threads over time. Do not hold shared mutable state without synchronization; avoid blocking database calls, file scans, or heavy CPU tasks directly in callbacks if they bottleneck Tomcat resources.

## 8. Frames, messages, masking, and control frames

WebSocket transmits **frames**, which can fragment a message into multiple frames. The MessageHandler or @OnMessage API level typically operates on **messages reassembled by the container** when using a whole-message handler.

| Type | Characteristics |
|---|---|
| Text | UTF-8 payload; the application can define JSON or custom text |
| Binary | Byte payload, e.g., small binary data or streaming |
| Ping | Control frame to check connection; peer typically responds with Pong |
| Pong | Response to Ping or can be sent per protocol |
| Close | Negotiates connection closure with an appropriate code/reason |

An important RFC 6455 requirement: **client → server must mask frame payloads**; server → client does not mask. Tomcat handles masking validation and frame formatting at runtime. Applications should not write their own frame parser if already using the Jakarta WebSocket API.

A message can be larger than a single frame and a connection can live for a very long time. Therefore it is necessary to distinguish **max frame/message size, buffer, connection count, and message rate**; merely blocking an overly long text message in code without container-side buffer limits is not enough.

### Common close codes

| Code | Common meaning |
|---|---|
| 1000 | Normal closure |
| 1001 | Going away, e.g., endpoint shutting down |
| 1002 | Protocol error |
| 1003 | Unsupported data type |
| 1008 | Policy violation |
| 1009 | Message too big |
| 1011 | Server encountered a condition preventing it from fulfilling the request |
| 1006 | Value representing abnormal closure on the observer side; **must not be sent as a close status on the wire** |

Do not include stack traces, tokens, internal information, or detailed security reasons in close reasons sent to clients. Handshake errors occurring **before 101** are usually HTTP statuses; errors **after 101** are observed via WebSocket close/error or TCP/TLS disconnect, not HTTP 500 per frame.

## 9. Authentication and authorization: handshake differs from individual messages

A WebSocket connection can carry HTTP session cookies in the **initial handshake**. Tomcat can use container security mechanisms or application-integrated components to authenticate this request. After the upgrade, frames are processed on the **WebSocket Session**, not a new Servlet request re-running the Filter chain on every message.

| Check | Timing | Responsibility |
|---|---|---|
| HTTPS/wss and server certificate | Before/during TLS handshake | TLS endpoint, proxy, and client |
| Route/Endpoint and Upgrade structure | WebSocket handshake | Proxy, Connector, and WebSocket server container |
| Cookie, HTTP authentication, principal | Before/at handshake | Container/framework/gateway and application |
| Allowed Origin | Handshake, especially for browsers | Configurator/application and proxy per design |
| Permission to subscribe to channel | Each subscribe request | Application, authorization service |
| Permission to read/modify object | Each message with a business operation | Application, per-user/tenant/object policy |
| Session logout/permission revocation | Throughout the entire connection lifetime | Application closes or invalidates related connections |

**Do not treat a connection that received 101 as permission to access every room, user, or piece of data.** A client can open a valid connection and then send a message requesting to view order data belonging to another tenant; the application must still enforce permissions per operation.

### Distinguishing WebSocket Session and HttpSession

These are two different session types:

- **jakarta.websocket.Session:** identifies a WebSocket connection; exists while the socket remains open.
- **jakarta.servlet.http.HttpSession:** stores server-side HTTP state; referenced by JSESSIONID in mechanisms that use session cookies.

During the handshake, the server API can provide HandshakeRequest.getHttpSession() if an associated HttpSession exists, but it must not be assumed to always exist. An HttpSession expiring or being logged out **does not automatically close all previously opened WebSocket connections immediately**. The application needs a revocation policy: track connections by authenticated identity, close connections after logout/role change, or check permissions and token expiration during processing.

If using container-managed security, Session.getUserPrincipal() may reflect the principal at the time the connection was created. If the application only uses a separate framework authentication context, check the framework's handshake integration mechanism; do not assume the principal value is populated automatically in every architecture.

## 10. Origin, cookies, and Cross-Site WebSocket Hijacking

Browsers may send matching cookies when creating a WebSocket connection. If an application only checks cookies and accepts handshakes from any Origin, a malicious website could attempt to open a WebSocket to the application on behalf of a logged-in user. This risk is commonly called **Cross-Site WebSocket Hijacking (CSWSH)**.

For WebSocket, browsers **do not apply CORS like fetch/XHR** to automatically block all cross-origin WebSocket handshakes. The server must check Origin against a list of allowed websites and apply authentication/authorization/CSRF-like handshake protection where appropriate.

Example of a Configurator checking Origin for an application with only one frontend origin:

~~~java
package com.example.orders.websocket;

import jakarta.websocket.server.ServerEndpointConfig;

public final class StrictOriginConfigurator
        extends ServerEndpointConfig.Configurator {

    @Override
    public boolean checkOrigin(String originHeaderValue) {
        return "https://app.example.com".equals(originHeaderValue);
    }
}
~~~

Registering the Configurator with an Endpoint:

~~~java
import jakarta.websocket.server.ServerEndpoint;

@ServerEndpoint(
    value = "/private-events",
    configurator = StrictOriginConfigurator.class
)
public class PrivateEventsEndpoint {
    // @OnOpen, @OnMessage, ... and separate auth logic.
}
~~~

This is only an **Origin check**, not a login mechanism. Non-browser clients can set or spoof Origin themselves, so authentication, authorization, and network controls must still be used. If multiple Origins are valid, match normalized URLs per policy, avoiding ambiguous suffixes like *.example.com when you do not control every subdomain.

### Related measures

- Use **wss://** and Secure, HttpOnly, SameSite cookies appropriate to the actual flow.
- Restrict allowed browser Origins during the handshake.
- Do not put long-lived access tokens in the query string because they can be recorded in access logs or telemetry.
- If using a short-lived token for the handshake, verify it has an expiration, audience, is bound to the user/session, and cannot be replayed arbitrarily.
- Perform authorization for every subscribe, channel, object ID, and message.
- Validate JSON schema, size, operations per second, and content.
- After logout or permission revocation, close the connection or ensure new messages are no longer processed under old permissions.

Do not use Sec-WebSocket-Key as a CSRF token: this value serves the handshake protocol, **does not authenticate the user**, and does not replace CSRF/CSWSH protection.

## 11. Subprotocols, extensions, and message format

WebSocket only defines the message transport channel. **Payload semantics** are decided by the application. For example, the orders application might use JSON with fields type, requestId, channel, and payload:

~~~json
{
  "type": "subscribe",
  "requestId": "req-100",
  "channel": "order-status",
  "orderId": "42"
}
~~~

Upon receiving the message above, the server must verify the client has permission to view order 42 before subscribing to notifications; do not trust an orderId sent by the client as proof of ownership.

### Sec-WebSocket-Protocol

An application can negotiate a **subprotocol** during the handshake, such as orders.v1. The client offers a list of supported subprotocols, and the server selects a matching value per the Endpoint configuration:

~~~java
@ServerEndpoint(
    value = "/events",
    subprotocols = {"orders.v1"}
)
public class EventsEndpoint {
    // Handle messages per the orders.v1 contract.
}
~~~

~~~javascript
const socket = new WebSocket(
  "wss://app.example.com/orders/events",
  ["orders.v1"]
);
~~~

Do not use subprotocols as a channel to hide passwords or bearer tokens. If the message contract changes incompatibly, explicitly versioning the subprotocol/schema helps check compatibility between older clients and newer backends.

### Extensions and compression

WebSocket can negotiate extensions like **permessage-deflate** when both sides of the stack support it. Compression reduces bandwidth for text but increases CPU, memory, and can pose side-channel risks in cases where secret data is mixed with attacker-controlled data.

Do not enable compression unconditionally on every endpoint; weigh message size, sensitive data, CPU load, proxy capabilities, and the behavior of the running Tomcat implementation. Do not assume DefaultServlet's HTTP gzip configuration automatically applies to all WebSocket frames.

## 12. WebSocket resource limits in Tomcat

With WebSocket, holding 20,000 mostly idle connections has a different resource consumption model from serving 20,000 short HTTP requests. A connection still requires a socket/file descriptor, TLS state, WebSocket session, buffers, and application state. **Connection count, message size, and outbound backlog** are three independent limits.

| Resource | Risk | Guardrails to have |
|---|---|---|
| Socket/file descriptor | Too many long-lived connections | Proxy/Connector connection limits, OS ulimit, and per-user connection quota |
| TLS state/buffers | Idle connections still have a memory footprint | Connection capacity planning, timeouts, and load shedding |
| Text/binary message buffer | Client sends overly large messages | WebSocketContainer/Session buffer limits |
| Callback threads | Long-blocking message processing | Worker/Executor, async processing, business limits |
| Outbound queue | Slow client receiving, fast server sending | Bounded queue and slow-consumer policy |
| Message frequency | Spam of many small messages | Per-connection/user rate limit |
| CPU | JSON parsing, serialization, compression, crypto | Payload schema/depth limits and worker quota |
| Cluster | One node holds too many connections | Load distribution, per-node connection budget, and admission control |

### Standard configuration via ServerContainer

When the WebSocket server container is initialized for a web application, it can be retrieved from ServletContext using the standard attribute name:

~~~java
import jakarta.servlet.ServletContext;
import jakarta.websocket.server.ServerContainer;

ServerContainer websocketContainer =
    (ServerContainer) servletContext.getAttribute(
        "jakarta.websocket.server.ServerContainer");

if (websocketContainer == null) {
    throw new IllegalStateException("WebSocket server container unavailable");
}

websocketContainer.setDefaultMaxSessionIdleTimeout(120_000L);
websocketContainer.setDefaultMaxTextMessageBufferSize(32 * 1024);
websocketContainer.setDefaultMaxBinaryMessageBufferSize(64 * 1024);
~~~

This snippet illustrates configuring from web application initialization code when the servletContext variable is available; it does not itself define a complete ServletContextListener. Default limits apply per the Jakarta WebSocket contract for the relevant sessions and can be overridden at the Session/Endpoint level. **This is not an HTTP POST byte limit** and does not replace rate limits, message schemas, or proxy size limits.

In real deployments, verify that the WebSocket runtime is initialized before calling and check effective values for your exact Tomcat/Jakarta WebSocket version. For internal properties of the Tomcat implementation, consult the WebSocket How-To documentation for the exact branch and do not copy settings arbitrarily from older Tomcat versions.

### Backpressure and AsyncRemote

A slow-reading client while the server continuously emits events can cause queued outbound data to grow. Switching from BasicRemote to AsyncRemote **does not automatically create bounded backpressure**.

~~~java
import jakarta.websocket.Session;

public void sendUpdate(Session session, String payload) {
    if (session == null || !session.isOpen()) {
        return;
    }

    session.getAsyncRemote().setSendTimeout(5_000L);
    session.getAsyncRemote().sendText(payload, result -> {
        if (!result.isOK()) {
            // Record metric, classify error, and clean up connection per policy.
        }
    });
}
~~~

The example only illustrates completion callbacks and send timeout. Production needs **per-connection limits on pending bytes/messages**, avoiding uncoordinated overlapping send calls, and choosing how to handle slow consumers: drop droppable events, coalesce latest-state, report overload, or close the connection per policy. Do not let one slow client fill the entire JVM heap.

### Heartbeat, idle timeout, and Ping/Pong

Tomcat and proxies can close connections that remain inactive long enough. WebSocket Ping/Pong control frames help check liveness and maintain data flow through some proxies. Browser WebSocket APIs typically handle Pong at the protocol layer automatically, **but do not allow JavaScript to send Ping control frames directly**.

Applications can use JSON-layer heartbeats if JS needs to measure liveness; however, these messages **do not replace** protocol Ping/Pong and must be rate-limited. Align timings across:

- Server WebSocket Session idle timeout.
- Reverse proxy or load balancer read/idle timeout.
- Heartbeat interval and disconnect-detection threshold.
- Client retry/backoff timing.

Do not set the heartbeat too short so all clients flood the server, nor set proxy timeouts shorter than expected quiet periods so connections get closed arbitrarily.

## 13. Reverse proxy, TLS, and WebSocket Upgrade

In production, browsers typically use **wss://app.example.com** over HTTPS port 443. TLS can terminate at the reverse proxy, which then forwards HTTP/1.1 Upgrade to an internal Tomcat Connector, e.g., port 8080. WebSocket **does not strictly require opening a completely separate TCP port** if the existing Connector and proxy can handle the appropriate protocol.

~~~text
Browser
  wss://app.example.com/orders/echo :443
         |
         v
Reverse proxy / TLS termination
         |
         |  HTTP/1.1 Upgrade to backend
         v
Tomcat HTTP Connector :8080
         |
         v
WAR /orders -> @ServerEndpoint("/echo")
~~~

### Nginx example for WebSocket over HTTP/1.1

~~~nginx
# Declare map at http scope, do not place inside location.
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 443 ssl;
    server_name app.example.com;

    # TLS certificates, hardening, and other locations must be configured.
    location /orders/ {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

        proxy_read_timeout 90s;
        proxy_send_timeout 90s;
    }
}
~~~

This is an **excerpt**, not a complete TLS configuration, and timeouts are illustrative values. proxy_read_timeout is typically the timeout between read activities from upstream, **not a limit on total WebSocket connection duration**. If the application has longer quiet periods, the proxy may close the connection; design heartbeats and timeouts consistently.

Check these points:

1. Does the proxy forward **Upgrade** and **Connection** properly for the HTTP/1.1 backend?
2. Does the route preserve context path /orders/echo or accidentally rewrite it to /echo?
3. Does the forwarded Host match Tomcat's virtual Host?
4. Do timeouts/buffers/firewalls allow long-lived connections?
5. If the proxy terminates TLS, does the WebSocket endpoint know the original HTTPS origin via headers provided by a **trusted proxy** when needed?
6. Are there multiple proxy layers, CDNs, WAFs, or API gateways that do not support WebSocket or apply separate policies?

Do not trust X-Forwarded-For or X-Forwarded-Proto sent directly by clients to the backend; only accept them from configured and network-restricted proxy layers. Do not expose the Tomcat backend port to the Internet just to work around Upgrade failures.

### HTTP/2 on client side, HTTP/1.1 on backend side

In some topologies, a public proxy may speak HTTP/2 with clients for regular requests while using **HTTP/1.1 Upgrade** for WebSocket to the backend. That does not mean Tomcat is directly receiving extended CONNECT. Check the protocol at each hop and the configuration of the proxy/ingress product in use.

## 14. Long-lived connections and the role of the load balancer

Once the handshake succeeds, frames of a WebSocket connection travel over the **same established TCP/TLS connection**, so the load balancer does not re-select a backend **for each message**. Backend selection occurs when the connection is created; subsequent reconnects may land on a different node.

Scenario with two Tomcat nodes:

~~~mermaid
flowchart TD
    B["Browser"] --> LB["Load balancer"]
    LB --> A["Tomcat node A"]
    LB --> C["Tomcat node B"]
    A --> SA["Local WebSocket sessions A"]
    C --> SB["Local WebSocket sessions B"]
    SA <--> BROKER["Shared event broker"]
    SB <--> BROKER
~~~

If node A has 500 WebSocket sessions and node B has 700, those sessions are runtime objects in **two different JVMs**. A broadcast call on node A does not automatically reach sessions on node B.

### Why is a message broker needed for cluster-wide broadcast?

Chat/orders applications often need to emit events to users who may be connected to any node. Common pattern:

1. The business service writes the change to a database or event stream.
2. A broker/pub-sub layer forwards the event to the required nodes.
3. Each node manages its **local** list of WebSocket sessions.
4. Each node sends the event to local sessions with valid subscriptions.
5. Clients have a mechanism to identify event IDs and catch up on data if recently disconnected.

Tomcat does not automatically provide durable pub/sub for WebSocket across JVMs. Using Redis Pub/Sub, Kafka, another message broker, or a dedicated service is an architectural decision; each choice differs in durability, ordering, retry, and delivery semantics.

**Sticky sessions** may be needed for HTTP sessions if the backend uses a local session store, but sticky sessions **do not solve cross-node broadcasting**. They also do not guarantee reconnects always land on the exact same JVM after a node is replaced.

### Correctness during reconnection

When a connection drops, in-flight messages may not arrive or the client may have received them without acknowledging. Applications should consider:

- Attaching an **event ID/sequence** to important events.
- Providing a mechanism to fetch a snapshot or missed events via HTTP/stream.
- Having idempotency keys for client actions that might be resent.
- Not assuming an OPEN WebSocket connection means the user has seen and processed every event.
- Having retry/backoff limits to avoid a reconnect storm when a cluster is under maintenance.

For applications needing only the latest state, a fresh snapshot can be sent after reconnect instead of replaying every event. For financial/order operations, a durable event store or state store is needed rather than using WebSocket as the source of truth.

## 15. Redeploy, shutdown, and graceful draining

When deploying a new WAR version, reloading a Context, or stopping Tomcat, long-lived WebSocket connections may be closed. WebSocket sessions must not be assumed to survive **redeploy or JVM restart**, even if HttpSession is persisted/replicated via another mechanism.

Safe operational plan:

1. Mark the node as **not accepting new handshakes** at the load balancer before stopping.
2. If supported by the application, broadcast a prepare-to-reconnect notice or close with an appropriate code, such as 1001 (going away).
3. Keep a bounded drain period for in-flight messages; do not wait indefinitely.
4. Close remaining sessions and release registries/threads/queues.
5. Deploy/start the new node; verify endpoint operation and auth policy are correct.
6. Allow new traffic, monitor handshake success, active connections, and reconnect failures.
7. On the client, reconnect with backoff and restore subscriptions/state by event ID or snapshot.

Do not only check that the HTTP health endpoint returns 200. A normal Servlet may be healthy while WebSocket handshakes are blocked by a proxy or message callbacks are failing. A test that **opens connection → sends valid message → receives response → closes cleanly** is needed.

### Parallel deployment in Tomcat

Tomcat supports parallel deployment of web applications via Context versions. Existing HTTP sessions may continue bound to the old Context version per routing rules; established WebSocket connections are also bound to the runtime Endpoint/Context serving them. **Do not assume a Context upgrade automatically migrates a live WebSocket session to the new WAR's code.**

During rollout, old and new clients may use two message schema versions. Use versioned protocols, compatibility checks, and drain deadlines to avoid errors between new frontend assets and old backends. If the application needs cross-node subscriptions, verify both the broker and the running node versions.

## 16. Observing WebSocket activity and detecting incidents

A WebSocket application can have **many open connections yet very few HTTP requests**. Traditional HTTP access logs help trace handshakes, but **do not log one line per WebSocket message**. Do not use HTTP request counts to estimate messages processed or online clients.

Metrics to track:

| Layer | Suggested metric | Meaning |
|---|---|---|
| Proxy/ingress | Handshake count, status 101, handshake errors, active connections | Network path and upgrade capability |
| Tomcat Connector | Connections, bytes, busy threads, errors | Connection acceptance and transport capacity |
| WebSocket runtime/application | Active sessions per node/endpoint | Live connections at one JVM |
| Application protocol | Messages in/out, rate, size, validation errors | Business load and abnormal requests |
| Outbound sending | Pending messages/bytes, send timeout, slow-consumer disconnect | Backpressure |
| Connection lifecycle | Close codes, abnormal disconnects, session duration | Network issues, idle timeout, or restarts |
| Security | Origin denied, auth denied, subscription denied, rate limited | Handshake and message policies |
| Cluster/broker | Publish latency, subscriber lag, reconnect/replay failures | Latency and cross-node consistency |
| JVM/OS | Heap/GC, direct memory, file descriptors, CPU, network | Capacity and stability |

Tomcat has JMX/MBeans and Connector/JVM metrics for observing the foundation; metrics like **active WebSocket sessions and per-channel queue length** usually need to be added by the application or a monitoring agent. Do not assume a single Tomcat MBean always provides complete WebSocket info across all versions.

### Log with correlation IDs, avoid exposing sensitive content

A useful diagnostic event:

~~~text
utc=2026-11-28T10:02:12Z
event=websocket_connection_closed
instance=tomcat-node-a
context=/orders
endpoint=/events
connection_ref=opaque-connection-47
principal_ref=masked-user-ref
close_code=1001
duration_ms=190532
outbound_queue_bytes=0
~~~

connection_ref is an internal identifier not used as authentication proof. Do not write raw JSESSIONID, bearer tokens, private message payloads, authentication keys, or passwords into logs. If there is a request ID at handshake, correlate it with the internal connection identifier and controlled audit messages rather than copying cookies.

Track abnormal closures 1006 from client/application properly: 1006 is an observed condition, not a close frame code sent by the peer. A spike in 1006 may relate to proxy idle timeouts, network loss, deployment, or node crash; do not conclude it is an Endpoint bug the moment you see this number.

## 17. Testing from client to Tomcat

Testing WebSocket requires a **client that understands the real WebSocket protocol**. Checking TCP ports or using a regular HTTP GET request does not prove handshakes, message framing, and close handshakes work.

### Direct verification via browser DevTools

1. Open the test page on the exact domain; open Developer Tools → Network.
2. Filter by WS/WebSocket if supported by the browser; create a connection to the endpoint.
3. Verify the request has the correct Host, path, Origin, appropriate cookie/credential, and protocol.
4. If using HTTP/1.1 Upgrade, check status 101 and Upgrade/Sec-WebSocket-Accept headers.
5. Open the Frames/Messages tab to inspect text/binary messages and transmission timing.
6. Try sending small text, receiving echo; verify connection closes properly.
7. Try using a disallowed Origin in an authorized test harness, expecting the handshake to be rejected.
8. Test oversized payloads, unauthorized sessions, invalid messages, and bursts of consecutive messages.
9. Test reconnect, session expiry, proxy idle timeout, and node shutdown.

In HTTP/2 extended CONNECT, the handshake will not resemble the HTTP/1.1 status 101 sequence. Avoid hardcoding tests that assume every valid WebSocket connection must return 101 without checking the protocol in use.

### Command-line clients

A tool with real WebSocket support, such as wscat or websocat, can help send/receive messages in a staging environment. Example syntax with wscat:

~~~bash
wscat -c ws://127.0.0.1:8080/orders/echo
~~~

After connecting, send:

~~~text
hello
~~~

Expected response from EchoEndpoint:

~~~text
echo: hello
~~~

The command only illustrates syntax when the tool is properly installed. Do not install arbitrary tools onto production hosts if policy forbids it; prefer running from an authorized test machine. When authentication is needed, use an approved method of the tool to pass credentials safely, without leaving raw cookies/tokens in command history or public docs.

### Recommended test matrix

| Test | Expectation |
|---|---|
| Valid HTTP/1.1 handshake | Upgrade/connection accepted |
| Wrong URL or Context | Does not reach Endpoint; clear routing error |
| Missing/invalid credentials | No privileges granted; handshake or message rejected per policy |
| Origin outside allowlist | Browser handshake rejected |
| Valid message, under limits | Accepted, processed, and responded per schema |
| Oversized message/invalid JSON | Rejected cleanly without filling heap |
| Client sends message bursts | Rate/backpressure limits trigger |
| Slow-reading client | Does not accumulate unbounded queue |
| Proxy idle timeout | Heartbeat or reconnect per design |
| Connections across multiple nodes | Message routing and broadcast work properly |
| Restart/redeploy | Drain and reconnect/replay work; no critical state lost |
| Logout while socket is open | Does not continue receiving privileged events for logged-out account |
| Regular HTTP endpoints | Not significantly degraded when WebSocket load increases |

Load/concurrency tests must use environments with quotas and approval. Do not launch thousands of unplanned WebSocket connections against a production cluster as it can consume real users' resources.

## 18. Layered WebSocket troubleshooting

| Symptom | Possibilities to check | Priority evidence |
|---|---|---|
| 404 at handshake | Wrong Context path, endpoint not registered, proxy rewrite | Tomcat deploy log, endpoint mapping, Host/path |
| 400/426 at handshake | Wrong Upgrade/Connection/Version headers, proxy not forwarding properly | Request/response headers at each hop |
| 401 or login redirect | Invalid cookie/token or endpoint requires authentication | Authenticator/framework logs, cookie scope |
| 403 at handshake | Origin blocked, WAF/Valve/authorization denied | Proxy rule log, configurator/security audit |
| 502/504 from proxy | Backend unreachable, upstream timeout, or failed handshake | Proxy upstream address/status, Connector logs |
| 101 succeeds but no messages received | Endpoint handler mismatch, send queue blocked, schema error | Browser WS frames, Endpoint metrics |
| Disconnects after fixed interval | Proxy idle timeout, WebSocket idle timeout, wrong heartbeat | Connection duration, timeout config, close code |
| Browser sees random 1006 | Network reset, proxy restart, JVM crash, connection lost without close frame | Client timeline, proxy/system events |
| Two nodes receive different events | Missing cross-node pub/sub or local subscription state | Node metrics, broker logs, message IDs |
| CPU/heap grows with many sockets | Buffers, message size, compression, outbound queue, or shared registry | Heap/GC, connection count, queue length |
| Logged out but still receiving events | WebSocket not revoked or permission only checked at handshake | Auth lifecycle, session registry, per-message authorization |
| After redeploy clients constantly reconnect | Rollout lacked drain, retry lacks backoff, URL/protocol mismatch | LB routing, reconnect metrics, build/protocol version |

### Step-by-step isolation procedure

1. Determine the exact URL, ws/wss scheme, Host, Context path, and app version.
2. Capture timestamp, client type, handshake status, headers, and proxy upstream.
3. Cross-check Tomcat access/deploy logs to see which runtime the request reached.
4. If handshake failed, check HTTP route, TLS, Origin, session, and security policy.
5. If handshake succeeded, inspect WS frames and @OnOpen/@OnMessage/@OnError/@OnClose events.
6. Check idle timeout, outbound send timeout, message size, CPU/memory, and network resets.
7. If it is an event-delivery bug, verify broker/subscriptions and correct user/tenant on each node.
8. If deployment-related, check drain, client reconnect, and message protocol versions.
9. Fix at the right layer; re-verify both authorized and unauthorized cases.

## 19. Real-world scenario: 101 succeeds but socket closes after 60 seconds

A WebSocket dashboard on Tomcat works fine while users interact continuously, but when there are no events for about a minute, the client receives an abnormal close and starts reconnecting. Initial checks show:

- Endpoint /orders/events is registered properly, HTTP/1.1 handshake gets 101.
- Tomcat has no major errors and no @OnError corresponding to every close.
- Reverse proxy has an idle/read timeout around 60 seconds.
- Application sends no heartbeat during quiet dashboard periods.

**Probable cause:** The proxy closes the connection because it sees no upstream data within the configured period. That is not a Servlet session timeout or an Endpoint mapping bug.

**How to diagnose and fix:**

1. Measure connection duration in logs/proxy metrics; confirm disconnects cluster around the same threshold.
2. Read proxy_read_timeout/idle timeouts across the entire path, including external load balancers.
3. Verify whether Ping/Pong or app-level heartbeats actually traverse the network path.
4. Design a heartbeat with an interval smaller than the network-layer timeout with sufficient headroom, avoiding overly dense traffic.
5. If needed, adjust proxy timeouts based on risk and connection capacity, never leaving them infinite.
6. Verify reconnect backoff and ensure clients recover state after reconnecting.
7. Test during quiet periods, network loss, and backend restarts.

Another variant: all clients reconnect together when a new version is deployed. In that case the more likely cause is **Tomcat Context shutdown/redeploy or lack of load balancer drain**, not merely raising the idle timeout.

## 20. Real-world scenario: chat only receives messages from the same node

A chat app is deployed across two Tomcat nodes A and B. Users connected to A only see messages from people on A, while users on B only see messages from B. Each node uses an in-memory Session list:

~~~text
Node A: open sessions [u1, u3, u5]
Node B: open sessions [u2, u4, u6]
~~~

The application uses Session.getOpenSessions() or a local registry and sends to each session. This approach **only knows connections in the current runtime**, and does not automatically access sessions of another JVM.

Remediation approach:

1. Separate the **local connection list** from **system-wide subscriptions**.
2. Route cross-node event delivery through a broker/event bus chosen for durability and ordering requirements.
3. Each node sends only to WebSocket sessions in its own JVM after verifying subscription permissions.
4. Use message/event IDs to avoid duplicate processing or detect missing data on reconnect.
5. Test when a node loses broker connectivity, restarts, or clients switch nodes.

Do not use sticky sessions as the primary solution: sticky routing can try to keep one user on one node but **does not deliver messages from one node to another**. If the application requires delivering sent messages to offline users, add storage/replay; regular pub/sub does not retain every message by default.

## 21. Production checklist for WebSocket on Tomcat

1. Determine whether the feature truly needs bidirectional communication or HTTP polling/SSE fits.
2. Match Tomcat version and corresponding Jakarta WebSocket API; avoid javax/jakarta conflicts and JARs in WAR.
3. Register the Endpoint under the right Context path and verify routing through Host/proxy.
4. Check the handshake per the real protocol: HTTP/1.1 Upgrade/101 or another stack-supported mechanism.
5. Use wss:// and verify TLS certificates, trust chain, Host, and backend path.
6. Block unauthorized browser Origins; do not treat Origin as authentication for non-browser clients.
7. Authenticate user/session at handshake or via security integration; check permissions per subscribe/message.
8. Do not put long-lived tokens in URLs; do not write Cookie/JSESSIONID/sensitive payloads to logs.
9. Set max text/binary message buffer sizes, validate schemas, and limit messages per second.
10. Limit connections per user/tenant/IP per threat model, accounting for NAT.
11. Design bounded outbound queues, send timeouts, and a slow-consumer policy.
12. Align heartbeats, WebSocket Session idle timeouts, and proxy/load balancer idle timeouts.
13. Do not run long blocking tasks inside WebSocket callbacks if they bottleneck threads/IO.
14. If running multiple JVMs, design appropriate broker/pub-sub and subscription state/authorization.
15. Implement reconnect with backoff, message ID/snapshot/replay per business needs.
16. On logout, token expiration, or permission changes, ensure connections do not keep receiving unauthorized data.
17. During rolling deploys, drain handshakes, close sockets, and test client reconnection.
18. Monitor active connections, message rates, close codes, abnormal closures, heap/GC, and outbound backlog.
19. Test both WebSocket and regular HTTP APIs under increased WebSocket load.
20. Re-run regression tests after upgrading Tomcat, JVM, proxy, security framework, or protocol schema.

## 22. References

- RFC 6455 — The WebSocket Protocol: https://www.rfc-editor.org/rfc/rfc6455
- RFC 8441 — Bootstrapping WebSockets with HTTP/2: https://www.rfc-editor.org/rfc/rfc8441
- Jakarta WebSocket Specification and API: https://jakarta.ee/specifications/websocket/
- Apache Tomcat 10.1 — WebSocket How-To: https://tomcat.apache.org/tomcat-10.1-doc/web-socket-howto.html
- Apache Tomcat 10.1 — HTTP Connector: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 10.1 — Security Considerations: https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html
- Nginx — WebSocket proxying: https://nginx.org/en/docs/http/websocket.html

URLs are reference documentation for further lookup and **do not replace checking the exact branch and patch** of the running Tomcat/JDK/proxy. When using Tomcat 9, consult the corresponding javax.websocket documentation and API; Tomcat 10.1/11 use the Jakarta namespace with the container-supported API version. Tomcat's internal WebSocket configuration properties may change across versions.

## Conclusion

**Tomcat acts as the WebSocket server runtime**: receiving the HTTP handshake via the Connector, switching the connection to the WebSocket protocol when valid, handling frames, and dispatching callbacks of Endpoints in the WAR. After the handshake, a WebSocket message is **not** a separate HTTP request, and a WebSocket Session is **not** an HttpSession. Because connections are long-lived, operations must account for socket/buffer/queue resources, heartbeats, closing, reconnection, Origin/auth policies, and per-message authorization. When running multiple Tomcat nodes, a separate event distribution/state recovery layer is needed for cluster-wide requirements. A successful design is one where **the handshake is protected, data follows proper permissions, slow clients cannot exhaust resources, and the system recovers when a proxy or Tomcat node changes**.
