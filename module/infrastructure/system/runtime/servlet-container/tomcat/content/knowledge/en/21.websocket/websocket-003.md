# Endpoint, WebSocket Session, and Connection Lifecycle

In Java web applications running on **Apache Tomcat**, WebSocket allows client and server to exchange data **bidirectionally, in near-real time over a long-lived connection**. Unlike traditional HTTP request/response, once a WebSocket connection is established, both client and server can proactively send messages. This suits chat, instant notifications, monitoring dashboards, collaboration boards, games, or progress tracking.

Tomcat provides a WebSocket implementation per the Java/Jakarta API corresponding to the container version. To operate it properly, you need to understand three core concepts:

- **Endpoint:** the entry point handling the application's WebSocket logic; defines the path and callbacks.
- **WebSocket Session:** a specific WebSocket connection with a client, distinct from HTTP HttpSession.
- **Connection lifecycle:** from HTTP handshake/upgrade, opening the session, exchanging messages, to closing the connection and cleaning up resources.

This lesson belongs to the **WebSocket** chapter of the **RUNTIME_SERVLET_CONTAINER_TOMCAT** module, focusing on Endpoint, Session, and lifecycle mechanisms, while connecting them to production Tomcat operational requirements: TLS, proxies, threads/concurrency, security, load balancing, logging, and troubleshooting.

## 1. What problem does WebSocket solve?

Traditional HTTP typically follows this pattern:

~~~text
Client -> HTTP request  -> Server
Client <- HTTP response <- Server
Request ends; subsequent requests are separate exchanges
~~~

For continuous update needs, an application might use polling or long polling. However, periodically creating requests can cause overhead, increase latency, or complicate code.

WebSocket provides a long-lived channel:

~~~mermaid
sequenceDiagram
    participant C as Browser / WebSocket client
    participant T as Tomcat WebSocket endpoint

    C->>T: HTTP opening handshake
    T-->>C: HTTP 101 Switching Protocols
    C->>T: WebSocket message A
    T-->>C: WebSocket message B
    T-->>C: Server push event C
    C->>T: WebSocket message D
    C->>T: Close frame
    T-->>C: Close frame
~~~

After a successful handshake, data flows through **WebSocket frames** over the upgraded connection; each message is not an independent HTTP request.

### 1.1. Suitable use cases

- Chat and notifications requiring instant push delivery.
- Monitoring dashboards updating multiple times per minute/second.
- Tracking progress of a long-running task.
- Collaborative applications needing state synchronization across multiple users.
- Bidirectional interactive event streams.

WebSocket is not strictly necessary for every real-time case. If only the server needs to send data unidirectionally, **Server-Sent Events (SSE)** can be simpler. If load is low and updates are infrequent, HTTP polling can be easier to scale and operate.

### 1.2. WebSocket does not replace HTTP APIs

An application often combines both:

~~~text
REST API: create orders, fetch initial data, save data
WebSocket: notify of new orders, status changes, messages
~~~

For business operations requiring transactions, idempotency, and retries, REST/HTTP can remain the primary execution point; WebSocket only broadcasts confirmed events. Never let a WebSocket event be mistaken for a successfully committed transaction.

## 2. Where does WebSocket sit inside Tomcat?

At the web container layer:

~~~mermaid
flowchart TD
    Client["Client ws:// or wss://"]
    Connector["Tomcat HTTP Connector"]
    Handshake["WebSocket handshake / upgrade"]
    Endpoint["ServerEndpoint or Endpoint"]
    Session["WebSocket Session"]
    App["Service, DB, messaging, cache"]

    Client --> Connector
    Connector --> Handshake
    Handshake --> Endpoint
    Endpoint --> Session
    Endpoint --> App
~~~

First the client connects to Tomcat's HTTP Connector. When the request is valid for a WebSocket endpoint, Tomcat can transition from HTTP to the WebSocket protocol, create a session, and hand off message handling to the application's endpoint.

After the upgrade, the connection continues to be managed by Tomcat, **no longer following the model of a new Servlet request per WebSocket message**.

### 2.1. Layers to separate

| Layer | Responsibility |
|---|---|
| HTTP Connector | Accepts TCP/TLS, parses opening handshake |
| WebSocket implementation | Validates handshake, handles frames, ping/pong, close |
| Endpoint | Receives connection and message callbacks |
| WebSocket Session | Represents a peer connection, supports sending/closing and metadata |
| Application service | Checks business permissions, manages rooms/subscriptions, and processes data |

An Endpoint does not need to read raw TCP frames itself; Tomcat's WebSocket implementation handles that protocol work. The application only needs to handle messages and connection policies at the API level.

## 3. Opening handshake: HTTP first, WebSocket second

With WebSocket over HTTP/1.1, the client starts with an upgrade request.

Illustrative example:

~~~http
GET /orders/ws/updates HTTP/1.1
Host: app.example.com
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Origin: https://app.example.com
~~~

An accepting server responds similarly to:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
~~~

The key values in the example are illustrative protocol documentation values, **not login tokens**.

Key points:

1. The initial URL is HTTP(S) and has an endpoint path.
2. The upgrade/handshake headers must be valid.
3. Tomcat identifies the matching application/endpoint.
4. Corresponding authentication, origin/subprotocol, or policy steps must be applied.
5. If accepted, the HTTP/1.1 connection transitions to WebSocket with status **101**.
6. If it fails before upgrade, the server may return a normal HTTP status such as 400, 401, 403, or 404 depending on the cause.

With newer HTTP protocols, there are other WebSocket setup mechanisms such as extended CONNECT per the corresponding RFC. **Do not assume every proxy, browser, and Tomcat supports WebSocket over HTTP/2 identically**; the examples here use the common HTTP/1.1 upgrade.

### 3.1. ws:// and wss://

| Scheme | Meaning | Recommendation |
|---|---|---|
| ws:// | WebSocket without TLS on the current leg | Consider only in test networks or security-reviewed internal channels |
| wss:// | WebSocket over TLS | Use when clients connect over the Internet or HTTPS pages |

When a web page is served over HTTPS, browser clients should normally connect using **wss://** to avoid mixed-content and ensure confidentiality/integrity on the public leg.

### 3.2. Context path and endpoint path

Suppose WAR **orders.war** is deployed at Context **/orders**, and the endpoint declares:

~~~java
@ServerEndpoint("/ws/updates")
public class UpdatesEndpoint {
    // Callbacks
}
~~~

The typical public URL is:

~~~text
wss://app.example.com/orders/ws/updates
                     ^^^^^^^ ^^^^^^^^^^^
                     Context Endpoint path
~~~

If the application is deployed under the ROOT Context, the path will differ. Do not hardcode paths missing the context path if the application can run across multiple environments.

### 3.3. The Upgrade header is not authentication

A client sending **Upgrade: websocket** only requests a protocol switch. It **does not prove identity**, does not grant roles, and does not verify permissions to access rooms/data.

A technically valid handshake still requires appropriate security control layers.

## 4. Two Endpoint models in Jakarta WebSocket

The server API supports two primary ways of organizing endpoints:

| Approach | Characteristics | When suitable |
|---|---|---|
| Annotated Endpoint | Uses @ServerEndpoint and @OnOpen/@OnMessage/... callbacks | Easy to learn, minimal boilerplate |
| Programmatic Endpoint | Extends Endpoint and registers via ServerEndpointConfig/ServerContainer | Needs flexible configuration, special lifecycle/integration |

Both approaches use **jakarta.websocket.Session** on Jakarta-line Tomcat and have a similar connection lifecycle.

### 4.1. Javax and Jakarta versions

With Tomcat 9, the API is typically in namespace:

~~~java
import javax.websocket.Session;
import javax.websocket.server.ServerEndpoint;
~~~

With Tomcat 10.1+:

~~~java
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;
~~~

Tomcat 9 and Tomcat 10.1 do not share the same Servlet/WebSocket API namespace. A WAR using javax.websocket typically needs appropriate source/dependency migration before deploying onto the Jakarta line of Tomcat.

Applications should declare the WebSocket API as a compile dependency in a way that **does not package a duplicate API alongside the container-provided one** (e.g., Maven scope provided), matching the target Tomcat version.

## 5. Complete Annotated Endpoint example

Example of a minimal Echo Endpoint on Tomcat 10.1+:

~~~java
package com.example.orders.websocket;

import jakarta.websocket.CloseReason;
import jakarta.websocket.OnClose;
import jakarta.websocket.OnError;
import jakarta.websocket.OnMessage;
import jakarta.websocket.OnOpen;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;

import java.io.IOException;
import java.util.logging.Level;
import java.util.logging.Logger;

@ServerEndpoint("/ws/echo")
public class EchoEndpoint {

    private static final Logger LOG =
            Logger.getLogger(EchoEndpoint.class.getName());

    @OnOpen
    public void onOpen(Session session) {
        session.setMaxIdleTimeout(120_000L);
        session.setMaxTextMessageBufferSize(16 * 1024);

        LOG.info("WebSocket opened: id=" + session.getId());
    }

    @OnMessage
    public void onText(String text, Session session) {
        if (text == null) {
            return;
        }

        session.getAsyncRemote().sendText(
            "echo: " + text,
            result -> {
                if (!result.isOK()) {
                    LOG.warning(
                        "WebSocket send failed: id="
                        + session.getId());
                }
            }
        );
    }

    @OnError
    public void onError(Session session, Throwable error) {
        String id = session == null ? "<unknown>" : session.getId();

        LOG.log(Level.WARNING,
                "WebSocket error: id=" + id,
                error);
    }

    @OnClose
    public void onClose(Session session, CloseReason reason) {
        LOG.info("WebSocket closed: id=" + session.getId()
                + ", code=" + reason.getCloseCode().getCode());
    }
}
~~~

With the WAR at Context **/orders**, a browser client can connect:

~~~javascript
const socket = new WebSocket(
  "wss://app.example.com/orders/ws/echo"
);

socket.addEventListener("open", () => {
  socket.send("hello Tomcat");
});

socket.addEventListener("message", event => {
  console.log("received:", event.data);
});

socket.addEventListener("close", event => {
  console.log("closed:", event.code, event.reason);
});

socket.addEventListener("error", () => {
  console.error("WebSocket transport error");
});
~~~

This is a learning example, **not a complete production endpoint**: it lacks authentication, business data validation, quotas, distributed messaging, or slow consumer management.

### 5.1. Why use @OnOpen?

**@OnOpen** is called after the endpoint and WebSocket Session are successfully established. This is the right time to:

- Record connection events in logs/metrics.
- Set idle timeout and session limits.
- Confirm identity state or application-level subscriptions.
- Register the session in a registry if events need to be emitted.
- Initialize **connection-specific** resources, if the application truly needs them.

Do not run very long blocking queries in @OnOpen or perform work that could exhaust Connector/worker thread resources.

### 5.2. Why use @OnMessage?

**@OnMessage** receives WebSocket message contents matching the handler type. In the example, the handler receives a text message and sends a response using **AsyncRemote**.

Do not treat received messages as trustworthy: validate message type, size, JSON structure, roles, permissions on rooms/objects, and rate limits if needed.

### 5.3. Why must @OnError exist?

**@OnError** lets you observe errors during endpoint or connection processing. However:

- Not every network failure is detected immediately.
- @OnError does not necessarily mean the session is closed.
- Errors can occur during asynchronous sends; send results must be handled.
- Error logging must not leak payloads, tokens, or personal data.

### 5.4. Why must @OnClose exist?

**@OnClose** is where per-connection resources are cleaned up: removing the session from registries, canceling subscriptions, updating metrics, and releasing references and associated resources.

Write cleanup to be **idempotent** because errors and connection close paths can occur in varying orders. Also account for sudden TCP drops: the close callback only runs when the container detects the connection has ended; there can be significant delay.

## 6. Lifecycle of a WebSocket connection

The lifecycle can be modeled as:

~~~mermaid
stateDiagram-v2
    [*] --> HttpHandshake
    HttpHandshake --> Rejected: HTTP error / reject
    HttpHandshake --> Open: Upgrade accepted
    Rejected --> [*]
    Open --> Open: Receive / send message
    Open --> Open: Ping / pong
    Open --> Closing: Local close or peer close
    Open --> Closing: Fatal error / timeout detected
    Closing --> Closed: Close handshake or transport ends
    Closed --> [*]
~~~

In real execution, errors can happen at any stage and some behaviors are not guaranteed by a diagram alone.

### 6.1. Before @OnOpen

- Client opens a TCP/TLS connection.
- Sends the HTTP opening handshake.
- Tomcat and relevant security/handshake components inspect the request.
- If the handshake is rejected, **no open WebSocket Session is created** for the endpoint and @OnOpen is not invoked.

Therefore, an HTTP 401/403 error during the handshake cannot be handled solely inside the endpoint's @OnMessage.

### 6.2. In the open state

The endpoint can receive many messages over one connection. Messages can be sent by client or server; they may contain text/binary payloads, while ping/pong are WebSocket control frames.

**Session ID** only represents the connection within API/container scope; it is not a user ID, login session token, or a long-lived business identifier.

### 6.3. When closing the connection

Standard closure usually involves a WebSocket Close frame and close handshake. When the peer or application requests closing, the container transitions to closing state and handles cleanup.

When the network drops suddenly, there may not be a Close frame; one side may not know the peer vanished until a read/write error, heartbeat, or idle timeout occurs.

## 7. WebSocket Session differs from HTTP HttpSession

This is a very common source of bugs when building chat or notification features.

| Aspect | WebSocket Session | HTTP HttpSession |
|---|---|---|
| API class | jakarta.websocket.Session | jakarta.servlet.http.HttpSession |
| Represents | One WebSocket connection | Server-side HTTP session usually tied to a session cookie |
| Created when | WebSocket handshake succeeds | Application/container creates HTTP session as needed |
| ID | session.getId() | httpSession.getId() |
| Terminates | Close/transport failure/timeout | HTTP session invalidation/timeout |
| Role | Sending/receiving WebSocket, connection metadata | Storing web session state per design |
| User relationship | May carry Principal, not identical to user | May hold login/session state |

**One user can open multiple WebSocket Sessions**: multiple tabs, devices, or reconnects. One HTTP session can relate to multiple WebSocket connections, but you must not infer a one-to-one mapping between HttpSession and WebSocket Session.

### 7.1. Important APIs on WebSocket Session

~~~java
String id = session.getId();
boolean open = session.isOpen();

session.getRequestURI();
session.getPathParameters();
session.getRequestParameterMap();

session.getUserPrincipal();
session.getNegotiatedSubprotocol();
session.getNegotiatedExtensions();

session.getBasicRemote();
session.getAsyncRemote();

session.setMaxIdleTimeout(60_000L);
session.getMaxIdleTimeout();

session.close();
~~~

Not every property always has a value; for example getUserPrincipal() may return null when the endpoint has no authentication mechanism.

### 7.2. userProperties for short-lived metadata

Session provides a metadata map:

~~~java
session.getUserProperties().put("roomId", "room-123");

Object roomId =
        session.getUserProperties().get("roomId");
~~~

Store only **small, necessary, connection-scoped** values such as roomId, subscription IDs, or verified user IDs.

Do not place passwords, secret tokens, entities holding sensitive data, or large objects into userProperties. When the connection ends, release references and related resources per lifecycle.

### 7.3. Does HttpSession logout automatically close WebSockets?

**Do not assume** invalidating HttpSession or logging out over HTTP will immediately close all established WebSocket connections. Handshake authentication is only a point-in-time check; an open connection can outlive permission changes.

If the application needs to revoke permissions immediately:

1. Associate open WebSocket Sessions with the appropriate user/session identity.
2. On logout/revocation, emit an event to close the relevant connections.
3. Check authorization for every message or every sensitive operation.
4. Perform cleanup and prevent stale tokens/roles from continuing to drive business actions.

With multiple Tomcat nodes, logout/revocation must be propagated to other nodes via an event-sharing mechanism.

## 8. Endpoint instance lifecycle and thread safety

Under the typical annotated endpoint model, the WebSocket container creates **one Endpoint instance per peer connection**. This makes instance fields suitable for certain connection-only state.

Example:

~~~java
@ServerEndpoint("/ws/counter")
public class CounterEndpoint {

    private long received;

    @OnMessage
    public String onText(String text) {
        received++;
        return "messages=" + received;
    }
}
~~~

This is an illustrative example, not a general concurrency solution for all runtimes/extensions.

### 8.1. A custom Configurator can change instance rules

A programmatic configuration or **ServerEndpointConfig.Configurator** can customize how Endpoint instances are created. If the application deliberately returns a singleton instance for multiple connections, data in instance fields becomes shared mutable state.

Do not assume every @ServerEndpoint is isolated per connection if the project has altered endpoint instantiation.

### 8.2. Static fields always require concurrency consideration

Registry example:

~~~java
private static final Map<String, Session> SESSIONS =
        new ConcurrentHashMap<>();
~~~

Multiple connections can add/remove concurrently, so using a regular HashMap with concurrent mutations is unsafe.

ConcurrentHashMap only protects map operations per its concurrency contract; **it does not automatically make WebSocket sends thread-safe**, does not control backpressure, and does not synchronize business data in the database.

### 8.3. Callbacks do not mean one fixed thread

Callbacks for the same session must not be designed around the assumption "always invoked on the same thread." The server container manages threads for I/O and dispatching.

An Endpoint using an additional scheduler, async send callbacks, or a message broker may have work executing in parallel with message-receiving callbacks. Therefore, all shared state must be thread-safe with a clear lifecycle.

Do not use **ThreadLocal** to store connection identity across multiple WebSocket messages; later callbacks may run on different threads, and Tomcat threads are routinely reused.

## 9. Receiving text and binary messages

WebSocket can carry text or binary data. The endpoint API has multiple message handler styles.

### 9.1. Text messages

~~~java
@OnMessage
public void onText(String text, Session session) {
    // Parse JSON, check permissions, and execute business logic
}
~~~

Text payloads often contain JSON, but JSON **is not automatically validated by WebSocket**. Validate schema, length, data types, event order, and allowed values.

### 9.2. Binary messages

~~~java
@OnMessage
public void onBinary(
        java.nio.ByteBuffer payload,
        Session session) {

    int bytes = payload.remaining();
    // Process binary per the application's own protocol.
}
~~~

Do not assume every binary message is an image, file, or compressed data. Define the content format at the application protocol level.

### 9.3. Whole messages and partial messages

A WebSocket message can consist of multiple frames. The API allows handling messages as **whole** or **partial**, depending on the handler.

Example of an illustrative partial text handler:

~~~java
@OnMessage
public void onPartialText(
        String fragment,
        boolean last,
        Session session) {

    // Accumulate data within per-connection limits,
    // process when last == true.
}
~~~

If accumulating fragments manually, cap total size and handle mid-stream errors. **Do not create an unbounded StringBuilder** because a client could send prolonged data and exhaust the heap.

Do not declare multiple conflicting handlers for the same message type on one endpoint outside the API contract.

### 9.4. Decoders and Encoders

Jakarta WebSocket has **Decoder** and **Encoder** concepts to convert between message payloads and application objects. For example, encoders/decoders can be declared on @ServerEndpoint.

Even when using a decoder, you still need to validate schemas and permissions. A decoder is only a data conversion step, not payload sanitization or sender authentication.

## 10. Sending messages: BasicRemote and AsyncRemote

A WebSocket Session provides two sending modes:

| API | Usage | Caveat |
|---|---|---|
| session.getBasicRemote() | Sends synchronously/blocking depending on operation | May hold the thread during I/O |
| session.getAsyncRemote() | Sends asynchronously and gets result via callback/Future | Must manage errors, queues, and send progress |
| @OnMessage return value | Container can send return value as response message | Fits simple handlers; does not replace complex dispatch |

Example sending a synchronous text message:

~~~java
try {
    session.getBasicRemote().sendText("hello");
} catch (IOException e) {
    // Log in a controlled manner and clean up connection if needed.
}
~~~

Asynchronous example:

~~~java
session.getAsyncRemote().sendText(
    "hello",
    result -> {
        if (!result.isOK()) {
            // Collect send failure, apply cleanup policy.
        }
    }
);
~~~

### 10.1. Do not send concurrently without coordination

If two threads send messages to the same Session at the same time, send state errors or invalid interleaved operations may occur. Exact behavior depends on the implementation and send type.

In production systems, you generally need a **per-connection send queue** and a strategy to serialize send operations per the API/container the application uses.

One design:

~~~text
Events / business producers
         |
         v
Per-session bounded outbound queue
         |
         v
One send operation in-flight
         |
    send completion callback
         |
         v
Send next message or close on error
~~~

Do not hold a lock throughout a blocking send to a slow client on a business processing thread.

### 10.2. isOpen() does not guarantee send will succeed

Example:

~~~java
if (session.isOpen()) {
    session.getAsyncRemote().sendText("event");
}
~~~

Between checking isOpen() and sending, the peer may close the connection. Therefore you must handle send failures even when isOpen() just returned true.

### 10.3. Message sending order

If the application requires strict ordering of events, it must define an ordering at the business layer and manage the send queue accordingly.

Do not let multiple worker threads call AsyncRemote concurrently and implicitly assume message order matches transaction completion order.

## 11. Managing multiple connections and broadcasting

A chat room often has many connections needing to receive the same event.

Conceptual registry:

~~~java
private static final
    java.util.concurrent.ConcurrentMap<String, Session> CLIENTS =
        new java.util.concurrent.ConcurrentHashMap<>();
~~~

In @OnOpen:

~~~java
CLIENTS.put(session.getId(), session);
~~~

In @OnClose and terminal error branches:

~~~java
CLIENTS.remove(session.getId(), session);
~~~

This is only a logic sketch, not a full production program.

### 11.1. Why not store sessions without cleanup?

A Session holds references to connection resources and metadata. If the registry retains a Session after the client closes, the application can:

- Grow heap over time.
- Repeatedly attempt to send to inactive connections.
- Retain the old WAR's classloader after redeploy.
- Skew online user counts.

Cleanup must be idempotent and tied to lifecycle, timeouts, logout/revocation, or undeployment.

### 11.2. Broadcasting does not mean unbounded sending

A loop:

~~~java
for (Session client : CLIENTS.values()) {
    client.getAsyncRemote().sendText("event");
}
~~~

is illustrative and **does not handle concurrency/backpressure/send completion**. With tens of thousands of clients where some are very slow, outbound buffers can surge rapidly.

Bound queues, monitor send latency, apply retry/skip/close policies, and prevent one slow client from hindering other clients.

### 11.3. Each Tomcat node only knows its own sessions

If you have Tomcat A and B behind a load balancer:

~~~text
Client A --> Tomcat A (Session A)
Client B --> Tomcat B (Session B)
~~~

The registry in JVM A does not see Session B in JVM B. To broadcast cross-node, use a suitable **message broker/pub-sub/shared event layer**, while each node sends only to the connections it owns.

Do not replicate or directly serialize WebSocket Sessions to transfer them to another node.

## 12. Message limits and preventing resource exhaustion

A long-lived connection can consume:

- TCP connection and socket/file descriptor.
- Receive/send buffers.
- Session and Endpoint metadata.
- Outbound queue.
- Threads/CPU when processing messages.
- Memory for payloads, decoders, and subscriptions.

Set limits based on actual load:

~~~java
@OnOpen
public void configure(Session session) {
    session.setMaxTextMessageBufferSize(16 * 1024);
    session.setMaxBinaryMessageBufferSize(64 * 1024);
    session.setMaxIdleTimeout(120_000L);
}
~~~

Values are examples. Understand the units and contract of the WebSocket API/runtime when picking thresholds; application-layer message limits remain necessary, especially for compressed data, fragments, or decoded payloads.

### 12.1. Inbound controls

- Limit message size and messages per second.
- Limit connections per user/IP where appropriate.
- Limit rooms/subscriptions per connection.
- Validate JSON schemas and data types.
- Terminate policy-violating connections instead of allocating indefinitely.
- Never use message contents directly as filenames/SQL/commands.

### 12.2. Outbound controls

- Use bounded per-connection queues.
- Set send timeouts.
- Prefer dropping non-critical notifications or closing slow consumers per policy.
- Retain only necessary state.
- Observe queue depth and successful send rate.

### 12.3. Compression and memory

WebSocket extensions like **permessage-deflate** can reduce bandwidth but cost CPU/memory and affect decompressed payload limits.

Enable extensions only when you understand client/server/proxy behavior and have tested real traffic. Do not assume compressed client data is harmless.

## 13. Ping, pong, and detecting dead connections

WebSocket has **Ping** and **Pong** control frames. They help both sides check whether the path is still alive or detect an unresponsive peer.

Example of server sending a Ping via BasicRemote:

~~~java
import java.nio.ByteBuffer;

session.getBasicRemote().sendPing(
    ByteBuffer.wrap(new byte[] { 1, 2, 3 })
);
~~~

This is an operational example and should not be called repeatedly inside a request handler. Use a proper scheduler/lifecycle mechanism, rate-limit pings, and handle send errors.

### 13.1. Browser WebSocket API and ping/pong

The browser's JavaScript WebSocket API provides no standard method for applications to directly send WebSocket Ping control frames or read every Pong control frame. The browser/network stack handles part of the protocol logic.

If an application needs business-layer heartbeats across browsers, it can define JSON messages:

~~~json
{"type": "ping", "requestId": "heartbeat-123"}
~~~

and respond:

~~~json
{"type": "pong", "requestId": "heartbeat-123"}
~~~

This is an **application-level ping/pong**, distinct from protocol WebSocket control frames.

### 13.2. Idle timeout is not a heartbeat

**setMaxIdleTimeout** limits the inactivity window per implementation/API rules. It does not always equate to an automatically sent heartbeat.

If a peer loses network without traffic, the server may not know immediately. Heartbeats and timeouts across Tomcat, proxies, and LBs must be configured consistently.

### 13.3. A ping/pong handler in the API

Endpoints can also handle PongMessage per the Jakarta WebSocket API:

~~~java
@OnMessage
public void onPong(jakarta.websocket.PongMessage pong) {
    java.nio.ByteBuffer payload =
            pong.getApplicationData();

    // Record pong arrival time or update heartbeat state.
}
~~~

Avoid logging full ping/pong payloads. Keep only metadata needed to detect overdue connections.

## 14. Close handshake and CloseReason

When an application intentionally closes a WebSocket Session:

~~~java
session.close(
    new CloseReason(
        CloseReason.CloseCodes.NORMAL_CLOSURE,
        "server shutdown"
    )
);
~~~

The close method can throw IOException, which must be handled in production code. The reason should be short and contain no sensitive data.

### 14.1. Common close codes

| Code | Common practical meaning |
|---|---|
| 1000 | Normal closure |
| 1001 | Endpoint going away, e.g., service shutdown |
| 1002 | Protocol error |
| 1003 | Unsupported data type |
| 1008 | Policy violation |
| 1009 | Message too big |
| 1011 | Server encountered an unexpected condition |
| 1006 | Client observes abnormal closure; **must not send 1006 in a Close frame** |

Codes 1005 and 1006 are reserved for representing protocol status conditions; not every code may be sent on the wire.

For custom application close codes, use the application range defined by the RFC and chosen API contract; do not arbitrarily use reserved codes.

### 14.2. Common mistake: confusing error with close

Do not code:

~~~text
@OnError occurs
  => always close immediately without inspecting state/cause
~~~

A message-processing error may be application-handled or fatal. Define a clear policy: record the error, reply with an appropriate business error, and close the connection if it cannot continue safely.

Whether the application or container closes it, final cleanup must avoid retaining the old session.

### 14.3. Client reconnect is not a continuation of the old Session

When a browser opens a new connection, Tomcat creates a **new WebSocket Session**. The ID may differ, and initial connection state is not automatically restored.

If the product needs to continue an event stream, the application protocol must provide mechanisms for:

- Re-authentication or re-verifying identity.
- Resubscribing to rooms/topics.
- Resuming cursor/last event ID if supported.
- Preventing duplicate processing and lost events per business requirements.
- Reconciliation with HTTP APIs or datastores.

Do not treat a reconnect as "reopening the same Session" in Jakarta WebSocket.

## 15. Authentication and authorization at the WebSocket handshake

WebSocket initially goes through HTTP, so cookies/sessions and application security mechanisms can be involved during the handshake. However, WebSocket does not automatically create authorization just because the path upgrades.

Risks:

- Public endpoint lacking required authentication.
- Client accessing another room or tenant via an arbitrary roomId.
- Login session cookie sent by the browser from another website.
- Token placed in the URL query and recorded in access logs.
- Permissions revoked after the session opened while the server still lets messages flow.

### 15.1. Checking Principal

If the endpoint is authenticated via an appropriate integrated mechanism, you can read the Principal from the WebSocket Session:

~~~java
@OnOpen
public void onOpen(Session session) throws IOException {
    java.security.Principal principal =
            session.getUserPrincipal();

    if (principal == null) {
        session.close(
            new CloseReason(
                CloseReason.CloseCodes.VIOLATED_POLICY,
                "authentication required"
            )
        );
        return;
    }

    // Attach verified user ID safely to connection metadata.
    session.getUserProperties().put(
        "principalName",
        principal.getName()
    );
}
~~~

This is **defense-in-depth in @OnOpen**, not the only or earliest way to block a handshake. If you need to reject **before upgrade**, design URL/handshake protection at the Servlet/container/gateway layer and verify real enforcement.

### 15.2. Per-message authorization

Example:

~~~json
{"type":"subscribe","roomId":"finance-room"}
~~~

Do not accept roomId just because the client sent syntactically valid JSON. The endpoint must:

1. Identify the user from an authenticated source.
2. Verify the user has permission to subscribe to finance-room.
3. Register the subscription only after the check passes.
4. Re-check permissions when sensitive operations occur or permissions change.
5. Revoke/close subscriptions when the account/logout is invalidated.

Having a regular user role does not imply access to every room or tenant.

### 15.3. Query parameters are not a secret store

Example not to use by default:

~~~text
wss://app.example.com/orders/ws/chat?access_token=SECRET
~~~

URLs can end up in browser history, access logs, proxy tracing, or diagnostics. If a token is needed for WebSocket, design an authentication mechanism suited to the browser/client, token lifetime, and log protection level; avoid passing long-lived secrets in query strings.

## 16. Origin and Cross-Site WebSocket Hijacking

WebSockets from browsers can carry cookies matching the target domain, yet WebSocket **is not subject to the same CORS preflight model as fetch/XHR**. Therefore, you must check **Origin** at the handshake step if using browser cookie authentication.

A malicious page can attempt to open a WebSocket to another service using cookies the browser attaches automatically. If the server does not check Origin and control session/authorization, there is a risk of **Cross-Site WebSocket Hijacking (CSWSH)**.

### 16.1. Configurator example checking Origin

~~~java
package com.example.orders.websocket;

import jakarta.websocket.server.ServerEndpointConfig;

public class AllowedOriginConfigurator
        extends ServerEndpointConfig.Configurator {

    @Override
    public boolean checkOrigin(String originHeaderValue) {
        return "https://app.example.com"
                .equals(originHeaderValue);
    }
}
~~~

Attach to endpoint:

~~~java
@ServerEndpoint(
    value = "/ws/secure",
    configurator = AllowedOriginConfigurator.class
)
public class SecureEndpoint {
    // Callbacks and authn/authz logic.
}
~~~

Limitations of the example:

- Origin checks the **browser web page origin**, not user identity.
- The Origin header may be absent on some non-browser clients; define an explicit policy.
- Non-browser clients can set Origin themselves; do not use it as authentication.
- Proxies can alter public hostnames; the allowed origin list must match the real architecture.
- If multiple origins are needed, use an exact allowlist covering scheme, host, and port.

Combine Origin validation with session/token authentication and per-message permissions.

## 17. Subprotocol and extension negotiation

WebSocket can negotiate an **application subprotocol** and extensions during the handshake.

Example endpoint supporting a subprotocol:

~~~java
@ServerEndpoint(
    value = "/ws/chat",
    subprotocols = { "chat.v1" }
)
public class ChatEndpoint {
    // Handle messages conforming to the chat.v1 contract.
}
~~~

Browser client:

~~~javascript
const ws = new WebSocket(
  "wss://app.example.com/orders/ws/chat",
  ["chat.v1"]
);

ws.addEventListener("open", () => {
  console.log("chosen protocol:", ws.protocol);
});
~~~

Only choose a subprotocol when client and server agree on the corresponding schema, message types, and version.

**Sec-WebSocket-Protocol is not an arbitrary bearer token carrier by default.** Use it to negotiate the application protocol or only when backed by a clear, verified authentication design and log-redaction policy.

### 17.1. Extensions

WebSocket extensions like permessage-deflate are negotiated between both sides. Applications must understand their impact on:

- CPU and heap.
- Uncompressed data size.
- Buffer allocation and fragmentation.
- Client/proxy compatibility.
- Framing or extension negotiation errors.

Do not enable extensions simply because browsers support them if production load and security policies have not been tested.

## 18. Programmatic Endpoint and ServerContainer

Besides annotations, Endpoints can be built programmatically via the API:

~~~java
package com.example.orders.websocket;

import jakarta.websocket.Endpoint;
import jakarta.websocket.EndpointConfig;
import jakarta.websocket.MessageHandler;
import jakarta.websocket.Session;

public class ProgrammaticEchoEndpoint extends Endpoint {

    @Override
    public void onOpen(
            Session session,
            EndpointConfig config) {

        session.addMessageHandler(
            String.class,
            (MessageHandler.Whole<String>) message -> {
                session.getAsyncRemote().sendText(
                    "echo: " + message);
            }
        );
    }
}
~~~

To register endpoints programmatically, the application can use **jakarta.websocket.server.ServerContainer** and **ServerEndpointConfig** during container-supported startup.

Conceptual example:

~~~java
ServerEndpointConfig config =
    ServerEndpointConfig.Builder
        .create(ProgrammaticEchoEndpoint.class, "/ws/programmatic")
        .build();

serverContainer.addEndpoint(config);
~~~

These operations can throw DeploymentException and must run at a **valid deployment/startup phase** per API, rather than arbitrarily adding endpoints after the web application has finished deploying.

### 18.1. Obtaining ServerContainer in the application

The container typically publishes ServerContainer via a ServletContext attribute defined by the Jakarta WebSocket specification, with a key matching the API namespace:

~~~java
Object value = servletContext.getAttribute(
    "jakarta.websocket.server.ServerContainer"
);

if (value instanceof jakarta.websocket.server.ServerContainer) {
    jakarta.websocket.server.ServerContainer container =
        (jakarta.websocket.server.ServerContainer) value;

    // Register endpoints only during a valid phase.
}
~~~

On Tomcat 9, the attribute name and types belong to the corresponding javax namespace.

Do not replace Tomcat's WebSocket implementation by arbitrarily packaging conflicting API/server implementation JARs inside the WAR.

### 18.2. When is a programmatic endpoint needed?

- Controlled dynamic configuration at startup.
- Complex custom Encoders/Decoders/Configurators.
- Integration with lifecycle/service frameworks.
- Needing an endpoint instantiation model different from the default annotated endpoint.

If a simple endpoint only sends/receives messages and needs no dynamic registration, annotated @ServerEndpoint is usually easier to understand.

## 19. Handshake metadata and relationship with HTTP session

A **ServerEndpointConfig.Configurator** can customize the handshake via API hooks.

Example retrieving Principal identity during handshake and saving a minimal copy of the info:

~~~java
public class IdentityConfigurator
        extends jakarta.websocket.server.ServerEndpointConfig.Configurator {

    @Override
    public void modifyHandshake(
            jakarta.websocket.server.ServerEndpointConfig config,
            jakarta.websocket.server.HandshakeRequest request,
            jakarta.websocket.HandshakeResponse response) {

        java.security.Principal principal =
                request.getUserPrincipal();

        if (principal != null) {
            config.getUserProperties().put(
                "principalName",
                principal.getName()
            );
        }
    }
}
~~~

In the Endpoint, metadata can be retrieved from the WebSocket Session's userProperties per the container's handshake contract implementation.

**Note:** Principal name is only identity data, not necessarily sufficient to authorize every action. An effective authorization mechanism is needed, including refresh/revocation if roles can change.

### 19.1. Do not inadvertently retain HttpSession long-term

HandshakeRequest may provide a reference to the associated HTTP session, but do not keep a mutable HttpSession as a large data store across every WebSocket Session without a clear need/lifecycle.

Risks:

- Holding objects/attributes longer than the HTTP login lifetime.
- Race conditions between Servlet requests and WebSocket callbacks.
- Complicated session serialization/replication.
- Reference leaks during redeploy.
- Stale state used after logout.

Prefer storing small IDs or verified claims with a policy-driven revalidation mechanism.

## 20. Reverse proxy and WebSocket Upgrade on Tomcat

In production, clients may access WebSocket through Nginx/HAProxy or an ingress in front of Tomcat.

Nginx example over HTTP/1.1:

~~~nginx
# The map block is placed in the http context.
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/tls/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/app.key;

    location /orders/ws/ {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;

        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $remote_addr;

        proxy_read_timeout 300s;
    }
}
~~~

This is an illustrative configuration; add TLS policies, proxy trust, timeouts, and backend protection suited to your real environment.

### 20.1. Why are Upgrade and Connection needed?

HTTP/1.1 uses these headers to establish the protocol switch. If the proxy does not forward the handshake properly, the browser may not receive 101 and WebSocket cannot open.

Once the request has upgraded, the proxy must pass bidirectional data for the long-lived connection rather than treating it like a normal HTTP response.

### 20.2. Preserving the Context path

Suppose Tomcat deploys WAR **orders** at /orders, endpoint path /ws/echo.

Nginx uses:

~~~nginx
location /orders/ws/ {
    proxy_pass http://127.0.0.1:8080;
}
~~~

to preserve the corresponding path per the rule of proxy_pass without a replacement URI.

If a trailing / is added after the upstream under a different rewrite rule, Tomcat may receive a path missing the /orders prefix and return 404 for the handshake.

### 20.3. Timeouts and heartbeat

WebSockets may carry low traffic while needing to stay connected. If the proxy timeout is too short, a connection that sends no frames during that window may be closed even though the application wants to keep it open.

Do not simply set huge timeouts on all endpoints. Design heartbeats, idle timeouts, connection limits, resource capacity, and deployment drain times.

### 20.4. TLS termination

If the client uses **wss://app.example.com**, the public certificate may sit on the proxy. If proxy → Tomcat uses HTTP, that is a separate leg unencrypted by TLS. If the backend requires TLS, the proxy must verify the backend certificate against the appropriate hostname.

Forwarded headers only carry metadata; **they do not create TLS on the backend leg**.

## 21. Load balancing, sticky connections, and reconnect

Once a WebSocket connection has upgraded, frames of that connection travel over the same TCP/proxy route to the chosen backend for the lifetime of the connection.

However, **when a client reconnects**, the load balancer may pick a different node.

~~~text
Attempt 1:
Browser -> LB -> Tomcat A (WebSocket Session A)

Network drop / deploy:
Browser -> LB -> Tomcat B (New WebSocket Session B)
~~~

Consequences:

- Java WebSocket Session on A is not transferred to B.
- A's local registry does not contain Session B.
- Per-connection subscriptions and state must be recreated.
- Cross-node broadcasting requires pub/sub or a shared broker.
- Authentication/authorization must be re-checked.
- Clients must handle duplicate/missing events per the application protocol.

### 21.1. Is sticky load balancing necessary?

Affinity can help stabilize HTTP sessions or reduce node hops across close reconnects, but it is not a prerequisite for WebSocket frames reaching the same backend after upgrade: **a connection is already pinned by the proxy to one upstream**.

Do not treat sticky sessions as a solution for all state-sharing requirements. A node failure can still sever the connection; reconnection and application state recovery mechanisms are required.

### 21.2. Graceful shutdown during redeploy

In a rolling deployment:

1. Remove the node from the pool for new connections.
2. Notify clients if supported by the protocol.
3. Allow an appropriate drain period.
4. Close WebSocket connections cleanly.
5. Clean up session registries, schedulers, and message subscriptions.
6. Undeploy/redeploy the WAR.
7. Return the node to the pool only after startup/health checks pass.

**WebSocket can hold connections very long**, so waiting for every client to close naturally before deploying is not always feasible. Define policies for drain duration, close reason, and reconnect backoff.

## 22. Cleanup, memory leaks, and redeploy

WebSocket endpoints can hold sessions, callbacks, queues, and schedulers throughout a connection's life. When an application undeploys, if threads or static objects in a loader outliving the webapp still hold references, the old ClassLoader may not be garbage-collected.

Common causes:

- Static session registries failing to remove closed sessions.
- Custom schedulers not shut down.
- Listeners in message brokers not unregistered.
- ThreadLocals holding objects belonging to the WAR.
- Shared classloader caches holding Endpoint classes or callbacks.
- Queues holding messages and contexts of dead sessions.
- Singleton custom configurators retaining state across deployments.

### 22.1. Idempotent cleanup

Conceptual cleanup pattern:

~~~java
private static final
    java.util.concurrent.ConcurrentMap<String, Session> ACTIVE =
        new java.util.concurrent.ConcurrentHashMap<>();

private static void forget(Session session) {
    if (session != null) {
        ACTIVE.remove(session.getId(), session);
    }
}
~~~

Call forget in @OnClose and in branches detecting an invalid connection. Do not rely solely on @OnError because an error callback does not guarantee the connection has closed.

### 22.2. Cleaning up resources on application lifecycle

If the application has its own ExecutorService or broker subscriptions, release them in **ServletContextListener.contextDestroyed** or a framework-managed lifecycle hook.

Do not use an unmanaged thread running forever just to keep WebSockets alive; use a scheduler with an explicit lifecycle and shutdown.

## 23. Diagnosing common errors

| Symptom | Possible cause | How to check |
|---|---|---|
| HTTP 404 during handshake | Wrong context path/endpoint path, endpoint not deployed | WAR, @ServerEndpoint, servlet context, and proxy rewrite |
| HTTP 400 on upgrade | Invalid handshake headers/WebSocket version | Request headers and proxy Upgrade/Connection |
| HTTP 401/403 | Authentication, Origin, or security policy denied | Container/framework logs, Origin, cookies, role |
| No HTTP 101 seen | Proxy blocking Upgrade or wrong routing | Browser network inspector, proxy access/error logs |
| Browser reports mixed content | HTTPS page opening ws:// | Use wss:// or appropriate policy |
| @OnOpen runs but @OnMessage does not | Client hasn't sent, wrong handler type, protocol error | Client events, message format, callback logs |
| Message truncated/closed with 1009 | Exceeded message/buffer limit | Session limits, payload size, compressed data |
| Random send failures | Peer closed, concurrent sends, network failure | Async send callbacks, per-session send queue |
| Browser closes with 1006 | Transport/close frame lost or proxy cut connection | Proxy idle timeout, TLS/network, heartbeat |
| 1008 policy violation | Server rejected per application policy | Authentication/authorization and protocol schema |
| Connection dies after a few idle minutes | Proxy/LB/Tomcat timeout | Idle timeout at each hop, ping/pong |
| Multiple connections for same user | Multiple tabs/reconnects, registry missing cleanup | Session registry and browser lifecycle |
| Broadcast only reaches some users | Sessions split across multiple Tomcat nodes | Pub/sub/shared broker and node assignment |
| Memory grows after redeploy | Leaked sessions/statics/threads/schedulers | Heap dump, thread dump, lifecycle cleanup |
| Login cookie present yet WebSocket rejected | Origin, SameSite, path, or auth check | Handshake headers and session policy |
| WebSocket works directly, fails via proxy | Upgrade headers, path rewrite, timeout | Proxy config and request logs |
| Duplicate endpoint/deploy exception | Annotation and programmatic path collision | Deployment logs, scanning, and ServerContainer |
| Cannot find jakarta.websocket.* | Wrong namespace/API dependency | Tomcat 9 vs Tomcat 10+, provided dependency |

### 23.1. Difference between HTTP error and WebSocket close code

If the upgrade has not succeeded, the client receives an **HTTP status** such as 400/401/403/404.

If the connection already opened and then ended, the client may observe a **WebSocket CloseEvent code** or transport error, e.g., 1000, 1008, or 1006.

Do not confuse HTTP 403 during the handshake with WebSocket close code 1008; they belong to two different phases.

### 23.2. Why does the browser receive 1006?

**1006** is a value representing abnormal closure on the client side, not a close code normally sent by the peer on the wire. It can be caused by:

- Proxy or load balancer closing the connection.
- Tomcat node restart/kill.
- TLS/network interruption.
- Resource exhaustion.
- Connection severed before the close handshake.

Inspect proxy, Tomcat, and client logs together; you cannot deduce the root cause from the number 1006 alone.

## 24. Testing the endpoint and connection lifecycle

A baseline test should cover from handshake through cleanup:

1. Deploy the WAR into the expected Context.
2. Verify Tomcat discovers the endpoint.
3. Connect from a WebSocket client using ws:// in test environments or wss:// outside internal environments.
4. Verify HTTP 101 on valid handshake.
5. Send a text message and receive the corresponding response.
6. Send invalid data or an oversized payload to verify policies.
7. Test normal close and @OnClose callback.
8. Test client closing a tab or network interruption.
9. Test idle timeout, heartbeat, and reconnect.
10. Verify open session count returns to baseline after tests.

### 24.1. Testing via browser

Example:

~~~javascript
const ws = new WebSocket(
  "wss://app.example.com/orders/ws/echo"
);

ws.onopen = () => {
  console.log("OPEN");
  ws.send("hello");
};

ws.onmessage = event => {
  console.log("MESSAGE", event.data);
  ws.close(1000, "test completed");
};

ws.onclose = event => {
  console.log("CLOSE", event.code, event.wasClean);
};

ws.onerror = () => {
  console.error("ERROR");
};
~~~

Inspect the Network → WS tab in browser developer tools: request URL, handshake response, headers, frames/messages, and close reason. Do not use developer tools to print real tokens/passwords into public reports.

### 24.2. Multi-client testing

Open multiple tabs or create multiple separate clients:

- Verify each connection gets a distinct Session ID.
- Closing one tab does not close other tabs unless policy dictates.
- Broadcast reaches the exact list of subscriptions.
- Unauthorized user for a room is rejected.
- Closing one connection removes the right registry entry.
- After reconnect, the client gets a new Session and must resubscribe.

### 24.3. Disconnect testing

In a test environment, you can:

- Close the browser or cut the network.
- Restart the reverse proxy or Tomcat test node.
- Temporarily lower the idle timeout to observe close behavior.
- Send many messages and monitor queue/memory.
- Fail over the LB backend after the old connection drops.

Do not intentionally kill a production node serving real traffic without a maintenance plan.

## 25. Designing an application protocol over WebSocket

WebSocket only provides framing and a connection; **it does not define a business protocol automatically**. An application should have an explicit message schema.

Example:

~~~json
{
  "version": 1,
  "type": "subscribe",
  "requestId": "req-123",
  "payload": {
    "roomId": "orders-live"
  }
}
~~~

Server response:

~~~json
{
  "version": 1,
  "type": "subscribed",
  "requestId": "req-123",
  "payload": {
    "roomId": "orders-live"
  }
}
~~~

Server-pushed event:

~~~json
{
  "version": 1,
  "type": "order.updated",
  "eventId": "event-456",
  "payload": {
    "orderId": "order-99",
    "status": "SHIPPED"
  }
}
~~~

### 25.1. Protocol principles

- Include explicit version and message type.
- Validate schema on both client and server.
- Include requestId or correlation ID when needed.
- Use event ID/sequence to support resume/deduplication.
- Distinguish commands, acknowledgements, and events.
- Define error payloads that do not leak stack traces.
- Apply authorization for each message type.
- Specify maximum payload size and throughput.
- Never log tokens, sensitive data, or full payloads indiscriminately.

### 25.2. Delivery semantics

A message sent over WebSocket **is not automatically guaranteed to have been saved to the database or business-processed successfully by the client**.

If the application requires business-level at-least-once/exactly-once semantics, implement appropriate acknowledgements, idempotency, event logs, or transactional outbox patterns.

An open connection does not mean data is fully synchronized.

## 26. Hands-on scenario: real-time order notifications

Suppose an Orders system has a REST API and WebSocket:

~~~text
REST:
  POST /orders/api/orders
  GET  /orders/api/orders/{id}

WebSocket:
  wss://app.example.com/orders/ws/updates
~~~

The client logs in, opens WebSocket, and subscribes to its own channel. When an order changes status, the service writes to the database and emits an event to the broker; Tomcat nodes receive the event and forward it to subscribed WebSocket Sessions.

~~~mermaid
flowchart LR
    Browser["Browser"]
    Proxy["Reverse proxy / LB"]
    TA["Tomcat A"]
    TB["Tomcat B"]
    DB["Orders database"]
    Broker["Event broker / pub-sub"]

    Browser -->|"wss"| Proxy
    Proxy --> TA
    Proxy --> TB
    TA --> DB
    TB --> DB
    TA <--> Broker
    TB <--> Broker
~~~

### 26.1. Implementation steps

1. Create @ServerEndpoint("/ws/updates").
2. Validate authentication and Origin during the handshake.
3. In @OnOpen, record connection ID and create minimal metadata.
4. On subscribe, verify the user has permission for the order/tenant.
5. Store subscriptions in the node's thread-safe registry.
6. When the broker emits order.updated, enqueue the event to the matching sessions' queues.
7. Use AsyncRemote with completion/error handling and a backpressure policy.
8. Monitor heartbeat, idle timeout, and session count.
9. In @OnClose, remove subscriptions and the session.
10. When a user logs out/is revoked, close the related connections.
11. During redeploy, drain connections and shut down listeners/schedulers.
12. When clients reconnect, perform resubscribe and replay as needed.

### 26.2. Failure cases to deliberately test

- Client subscribes to an unauthorized room.
- Client sends a JSON message violating the schema.
- Client sends a payload exceeding limits.
- Client opens multiple tabs and closes them one by one.
- Tomcat A dies while sending events.
- Load balancer routes reconnect to Tomcat B.
- One client consumes too slowly, filling its outbound queue.
- User permissions are revoked while the connection remains open.
- Proxy closes an idle connection due to timeout.
- After redeploy, old session and listener counts must drop to zero.

### 26.3. Completion criteria

- Endpoint handles open/message/close per lifecycle.
- Session/Principal is never confused with HttpSession or user ID.
- Never sends events violating object/tenant permissions.
- Concurrency and outbound queues are bounded.
- Send failures and disconnects are detected and cleaned up safely.
- Multi-node broadcasting works via broker without relying on a single-JVM static map.
- Reconnecting clients can restore subscriptions per protocol.
- Logs/metrics exist without exposing secrets or sensitive payloads.

## 27. Production operations checklist

- [ ] WebSocket URL calculates Context path and public hostname accurately.
- [ ] Use **wss://** for connections outside test environments.
- [ ] Tomcat and WebSocket dependencies use the matching javax/jakarta namespace.
- [ ] Endpoints are discovered/registered properly; no duplicate paths.
- [ ] Valid handshakes receive HTTP 101; invalid requests are rejected cleanly.
- [ ] Authentication and Origin checks match the client type.
- [ ] Roles and permissions on each room/tenant/message are enforced.
- [ ] No long-lived tokens in WebSocket URLs or logs.
- [ ] @OnOpen creates small state and does not block long.
- [ ] @OnMessage validates schema, length, and frequency.
- [ ] Session registry is thread-safe; cleanup is idempotent across close paths.
- [ ] Do not confuse WebSocket Session with HttpSession.
- [ ] Logout/revocation affects open connections per policy.
- [ ] Outbound sends use serialization and bounded queues.
- [ ] Async send completion/errors are observed.
- [ ] Message size, binary buffer, and idle timeout have appropriate values.
- [ ] Ping/pong or application heartbeat is designed and measured.
- [ ] Close codes/reasons are appropriate; never send reserved codes like 1006.
- [ ] Proxy supports HTTP/1.1 Upgrade and proper Connection header.
- [ ] Proxy/LB timeouts accommodate heartbeats and desired connection durations.
- [ ] Frontend/backend TLS and forwarded headers have a proper trust policy.
- [ ] Multiple Tomcat nodes use an event broker for cross-node broadcasting.
- [ ] Reconnects do not assume the old Session still exists.
- [ ] Rolling deployments include drain/close and a client reconnect strategy.
- [ ] Threads, schedulers, broker listeners, and session registries shut down on undeploy.
- [ ] Metrics exist for connection count, close reasons, send failures, queue depth, and latency.
- [ ] Tested multi-tab, slow client, network drop, node restart, and permission changes.

## 28. Summary

**Endpoint, WebSocket Session, and connection lifecycle** are the three core building blocks of WebSocket on Tomcat:

1. **Endpoint** is where logic and callbacks such as @OnOpen, @OnMessage, @OnError, and @OnClose are implemented. Either the annotated or programmatic API can be used.
2. **WebSocket Session** represents an open connection, providing metadata and message-sending channels; it **differs from HttpSession**, differs from user ID, and does not survive reconnects automatically.
3. **The WebSocket lifecycle** starts with an HTTP handshake, transitions to a bidirectional connection after upgrade, continues through messages/ping/pong, and ends via close or detected network failure.
4. **Concurrency, backpressure, and cleanup** are just as critical as message processing: a slow client or an uncleaned registry can exhaust Tomcat's resources.
5. **Handshake authentication does not replace continuous authorization**, especially regarding rooms, tenants, logout/revocation, and browser Origin.
6. **Reverse proxies and multi-node deployments** require proper Upgrade, timeouts, TLS, routing, reconnect, and pub/sub; static session maps apply only within a single JVM.

A well-built endpoint does not merely echo messages. It must **establish connections securely, process messages per contract, bound resources, close and clean up on time, and recover at the application layer when connections drop**.
