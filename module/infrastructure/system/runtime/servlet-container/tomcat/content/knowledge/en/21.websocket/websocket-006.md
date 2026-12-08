# Idle Timeouts and Dead Connection Detection

## 1. Objectives and scope

WebSocket creates a bidirectional communication channel that outlives a typical HTTP request. After HTTP Upgrade, Tomcat holds the connection open so client and server can send WebSocket frames at any time. If a phone loses connectivity, a browser hangs, a proxy reclaims the connection, or a Tomcat node restarts, both sides might not immediately realize the connection is no longer usable.

This lesson examines **idle timeouts**, **heartbeats/Ping-Pong**, and **dead connection detection** in Apache Tomcat within the context of operating a Servlet container for Java applications. The focus is distinguishing policies that close connections when idle from verifying that the peer actually remains responsive.

After studying this, readers will be able to:

- Distinguish HTTP keep-alive, Servlet HttpSession timeout, and WebSocket Session idle timeout.
- Use Jakarta WebSocket Session.setMaxIdleTimeout(long), WebSocketContainer default idle timeout, and Tomcat-specific user properties.
- Understand clearly how READ_IDLE_TIMEOUT_MS and WRITE_IDLE_TIMEOUT_MS differ from overall idle timeout.
- Explain Ping/Pong control frames per RFC 6455 and design heartbeats with response deadlines.
- Distinguish protocol Ping/Pong from application-defined JSON heartbeats.
- Know the limitation of the browser WebSocket API: inability to directly send control-frame Pings from JavaScript.
- Identify half-open TCP connections and why Session.isOpen() does not prove the peer is still online.
- Configure timeouts consistently across Tomcat, proxies/load balancers, and clients.
- Design cleanup schedulers, backpressure, reconnect, and resubscribe on disconnect.
- Test disconnections via browser closure, network drops, proxy idle timeouts, or node restarts in authorized environments.
- Monitor close codes, heartbeat latency, connection counts, reconnect rates, and related errors.

Examples use **Tomcat 10.1 and Jakarta WebSocket API 2.1** with the jakarta.websocket package. For Tomcat 9 use the javax.websocket package; do not copy imports unchanged from these examples into Tomcat 9. Domain names, ports, and paths are illustrative values.

## 2. Lifecycle of a WebSocket connection

~~~mermaid
sequenceDiagram
    participant B as Browser / Client
    participant P as Reverse proxy / LB
    participant T as Tomcat WebSocket Endpoint
    B->>P: HTTPS GET /app/ws + Upgrade websocket
    P->>T: Forward HTTP Upgrade
    T-->>P: HTTP 101 Switching Protocols
    P-->>B: HTTP 101 Switching Protocols
    B->>T: WebSocket data frames via proxy
    T-->>B: WebSocket data frames
    Note over B,T: Not a new HTTP request per message
    T->>B: WebSocket Ping (may be scheduled)
    B-->>T: Corresponding WebSocket Pong
    Note over B,T: Close handshake or abnormal connection loss
~~~

Tomcat handles the initial HTTP Upgrade via its Connector, then maintains the WebSocket Session inside the application. A connection can end in several ways:

1. **Intentional close:** client or server sends a Close frame and completes the close handshake.
2. **Idle expiration:** container applies timeout because there was no activity matching configured conditions.
3. **Heartbeat unresponsiveness:** application concludes the peer is no longer responding and proactively closes/releases the connection.
4. **Network/TLS/proxy error:** socket receives FIN, RST, or an I/O error; sometimes notice arrives late.
5. **Lifecycle changes:** Context reload, WAR redeploy, Tomcat shutdown, pod restart, or scale-down.

These cases produce different signals in logs. Do not treat every @OnClose as an error, nor assume the absence of @OnClose means the socket is healthy.

### 2.1. HTTP 101 does not mean WebSocket lives forever

HTTP 101 proves the server accepted the Upgrade at handshake time. It does not guarantee the link will stay up forever, that close duration is infinite, or that authentication/sessions remain valid indefinitely. Connections remain subject to browser, proxy, OS, Tomcat, and application policies.

### 2.2. Three objects called "session"

| Object | Layer | What does its timeout mean? |
|---|---|---|
| HTTP keep-alive connection | HTTP Connector | Wait time for the next HTTP request on an HTTP connection |
| HttpSession | Jakarta Servlet | HTTP application session inactivity duration; usually measured in minutes |
| jakarta.websocket.Session | Jakarta WebSocket | Upgraded WebSocket channel, idleness tracked by WebSocket activity |

Do not assume HttpSession.setMaxInactiveInterval(1800) means WebSockets will be closed after 30 minutes. Some Tomcat versions/configurations have mechanisms tracking WebSockets bound to an authenticated HTTP session, but that is specific behavior to verify; do not equate the two timeouts at the application layer.

Similarly, Connector connectionTimeout or keepAliveTimeout applies to the corresponding HTTP/Connector states, **not** as a universal configuration knob for every upgraded WebSocket Session. For WebSocket idleness, use the WebSocket API and check proxy/network timeouts.

## 3. Distinguishing idle, liveness, and business health

Three related yet non-identical concepts:

- **Idle:** no send/receive activity counted toward the timer for a duration.
- **Liveness:** whether the peer and path still respond to probe messages.
- **Application readiness:** whether the remote application is still processing business work on time.

For example, if the server continuously pushes data to a client that can no longer process it:

- Write activity may still appear briefly due to OS buffers.
- Read activity may be 0 if the client sends nothing.
- The TCP socket might not report an error yet.
- Application-level acknowledgements may have already stopped.

Thus, **sending data does not prove the client is actually processing data**. If business rules require confirmation of receipt/processing, use a separate application acknowledgement; Pong only proves the WebSocket peer answered a control frame at probe time.

### 3.1. Half-open connections

One side losing connectivity without sending a FIN/Close frame can leave the other side seeing the socket as open. This is a half-open or undetected dead connection.

Example:

~~~text
12:00:00  Browser ↔ Tomcat: connection active
12:00:15  Phone suddenly loses network
12:00:16  Tomcat Session.isOpen() may still return true
12:00:30  Tomcat sends Ping
12:00:40  No Pong arrives by deadline
12:00:40  Application proactively closes and frees resources
~~~

These are hypothetical timestamps for illustration. There is no guarantee Tomcat or the OS will always detect network loss in exactly 25 seconds.

### 3.2. Session.isOpen is not a remote health check

Session.isOpen() reflects the local state known to the Jakarta WebSocket runtime. When connectivity drops abruptly, local state may lag behind. Therefore do not write:

~~~java
if (session.isOpen()) {
    // Wrong to conclude the peer is definitely still responsive
}
~~~

Instead, combine isOpen with ping/pong or deadline-driven heartbeats, send errors, and OnClose/OnError events.

## 4. Jakarta WebSocket Session.setMaxIdleTimeout

Jakarta WebSocket Session provides:

~~~java
void setMaxIdleTimeout(long milliseconds);
long getMaxIdleTimeout();
~~~

Per Jakarta WebSocket API 2.1, the timeout specifies the duration before the container closes the Session due to inactivity, i.e., no messages **sent or received** during that period. Units are **milliseconds**.

Example:

~~~java
@OnOpen
public void onOpen(jakarta.websocket.Session session) {
    session.setMaxIdleTimeout(60_000L);
}
~~~

Meaning: if Tomcat considers the session inactive per its rules for around 60 seconds, the container may close the connection. A session continuously sending/receiving data may not expire under the overall idle counter, even if the client stops answering an expected heartbeat.

### 4.1. Do not confuse with initial connection timeouts

| Configuration | Applies to | Example |
|---|---|---|
| Session.setMaxIdleTimeout | Connected WebSocket waiting for activity | 60_000L |
| WebSocketContainer.setDefaultMaxSessionIdleTimeout | Default value for container's Sessions | 120_000L |
| RemoteEndpoint.Async.setSendTimeout | Asynchronous message send deadline | 10_000L |
| Tomcat BLOCKING_SEND_TIMEOUT | Blocking send deadline | 20,000 ms default in Tomcat 10.1 |
| Tomcat IO_TIMEOUT_MS on ClientEndpointConfig | I/O during **client** WebSocket connection setup | 5,000 ms default |
| Reverse proxy idle timeout | Duration proxy waits for activity per direction/config | Provider-dependent |

Setting setMaxIdleTimeout does not alter handshake timeouts, async send timeouts, or proxy timeouts.

### 4.2. Non-positive values

Under the Jakarta WebSocket API, a value of 0 or negative for maxIdleTimeout disables this timeout mechanism. Do not pass 0 to mean “close immediately”; the actual behavior is the opposite.

A WebSocket Session with infinite idle timeout can still be closed by proxies, I/O errors, restarts, or the application. “No container idle timeout” does not mean “immortal connection.”

### 4.3. Where to set it?

Defaults can be configured via WebSocketContainer or server-specific mechanisms before Sessions are created. For a specific endpoint, setting it directly inside @OnOpen is usually clear and avoids affecting endpoints with different traffic profiles:

~~~java
session.setMaxIdleTimeout(90_000L);
~~~

When multiple endpoints have distinct activity patterns, do not apply an ultra-short timeout application-wide without assessing the impact. A chat channel, market-data streaming, and low-frequency notification channels have different needs.

### 4.4. Expiration checks are not millisecond-exact

Tomcat runs periodic background processing to check WebSocket session expiration. In Tomcat 10.1, WsWebSocketContainer has a default process period tied to roughly a 10-second check cycle; scheduler policy and load timing can cause closure to occur after the configured threshold.

Therefore, setMaxIdleTimeout(60_000L) is **not an SLA closing the socket at exactly 60,000 ms**. If strict liveness deadlines are required, add application heartbeat deadlines and handle scheduler jitter appropriately.

## 5. Tomcat-specific read and write timeouts

Tomcat 10.1 provides two specific user properties per WebSocket Session:

~~~text
org.apache.tomcat.websocket.READ_IDLE_TIMEOUT_MS
org.apache.tomcat.websocket.WRITE_IDLE_TIMEOUT_MS
~~~

They reside in session.getUserProperties(), and values must be of the proper type, typically Long in milliseconds.

### 5.1. READ_IDLE_TIMEOUT_MS

Closes the WebSocket if no WebSocket message is received within the configured duration:

~~~java
session.getUserProperties().put(
    "org.apache.tomcat.websocket.READ_IDLE_TIMEOUT_MS",
    Long.valueOf(75_000L)
);
~~~

This is a **read-direction** timer. If the server sends data continuously while the client sends no messages, read idle can still expire. This may be desirable when designing clients required to send heartbeats.

Conversely, if the client only receives push messages and is not required to send anything, a short read idle can close legitimately functioning connections. Avoid applying it indiscriminately to unidirectional push endpoints.

### 5.2. WRITE_IDLE_TIMEOUT_MS

Closes the WebSocket if no WebSocket message is sent within the configured duration:

~~~java
session.getUserProperties().put(
    "org.apache.tomcat.websocket.WRITE_IDLE_TIMEOUT_MS",
    Long.valueOf(120_000L)
);
~~~

Write idle is useful when the server is expected to push data periodically. If the application only receives data and sends no responses, a short write idle can close connections even while the client sends steadily.

### 5.3. Combining with overall idle timeout

Tomcat allows using READ_IDLE_TIMEOUT_MS and WRITE_IDLE_TIMEOUT_MS individually or together, with or without Session.setMaxIdleTimeout().

| Connection activity | Overall timeout | Read idle | Write idle |
|---|---|---|---|
| Neither send nor receive | May trigger | May trigger | May trigger |
| Only server sends continuously | Usually refreshed by send activity | May trigger | Usually refreshed |
| Only client sends continuously | Usually refreshed by receive activity | Usually refreshed | May trigger |
| Bidirectional activity | Usually not triggered | Depends on receive frequency | Depends on send frequency |

The table describes the concept, not a substitute for testing your specific Tomcat version with Ping/Pong, fragmentation, and background processing. Verify how “message” updates the timers in your runtime; do not assume every TCP byte resets all idle timers.

### 5.4. Do not use read idle as a substitute for a Pong deadline

Read idle checks for the occurrence of read activity; it does not verify that a Pong matches the payload of the Ping just sent. A client still sending other messages while failing to reply to Pings can keep read idle from expiring as expected.

When you want to verify a peer answers a specific liveness probe, store a nonce/timestamp for each Ping and check that the matching Pong returns within the deadline.

## 6. Other WebSocket timeouts that are not idle timeouts

The Tomcat WebSocket How-To also documents:

| Property/API | Function | Key point to remember |
|---|---|---|
| org.apache.tomcat.websocket.BLOCKING_SEND_TIMEOUT | Blocking send wait limit | Default 20,000 ms in Tomcat 10.1; Long value |
| org.apache.tomcat.websocket.SESSION_CLOSE_TIMEOUT | Waiting for peer's Close frame after Tomcat sends Close | Default 30,000 ms |
| org.apache.tomcat.websocket.ABNORMAL_SESSION_CLOSE_SEND_TIMEOUT | Limit for sending Close frame during abnormal close | Default 50 ms |
| jakarta.websocket.RemoteEndpoint.Async.setSendTimeout | Asynchronous send limit | Not an idle receive timeout |
| org.apache.tomcat.websocket.IO_TIMEOUT_MS (Tomcat WebSocket client) | I/O during connection establishment | String value, default 5,000 ms |

Example limiting blocking sends:

~~~java
session.getUserProperties().put(
    "org.apache.tomcat.websocket.BLOCKING_SEND_TIMEOUT",
    Long.valueOf(10_000L)
);
~~~

If a write blocks because the peer stops reading, that may be backpressure rather than idleness. Setting a finite blocking send timeout and handling IOException/close prevents holding worker threads forever.

Do not assume increasing BLOCKING_SEND_TIMEOUT fixes connections closed by a proxy due to idleness. Conversely, increasing READ_IDLE_TIMEOUT_MS does not solve blocked writes when buffers/links are full.

## 7. Ping and Pong at the WebSocket protocol layer

RFC 6455 defines three important control frame types:

| Opcode | Control frame | Purpose |
|---|---|---|
| 0x8 | Close | Negotiate connection closure |
| 0x9 | Ping | Probe peer or generate keepalive traffic |
| 0xA | Pong | Reply to Ping or unsolicited heartbeat |

Upon receiving a Ping and before receiving a Close frame, a WebSocket endpoint must send a Pong containing the same application data as soon as practicable per protocol requirements. Spec-compliant WebSocket implementations typically handle **automatic Pong replies**. The application should not manually send a duplicate Pong upon seeing a Ping when the runtime already does so.

~~~mermaid
sequenceDiagram
    participant S as Tomcat
    participant C as WebSocket client
    S->>C: Ping(payload=42)
    C-->>S: Pong(payload=42)
    S->>S: Match payload and deadline
    Note over S,C: If Pong does not arrive on time, suspect liveness issue
~~~

### 7.1. Control frame payload and limits

Per RFC 6455:

- Control frames must not be fragmented.
- Control frame payload is at most 125 bytes.
- A Pong replying to a Ping must carry the exact same application data as the received Ping.
- An unsolicited Pong without a prior Ping is valid, but should not be treated as a reply to a pending Ping.

Send a small payload containing a nonce or sequence/timestamp to correlate each Pong with its prior Ping. Do not put access tokens, session IDs, customer details, or passwords into Pings.

Example:

~~~text
Ping #45: sequence 45, sentAt monotonicTime
Pong #45: same payload
Round trip time = now - sentAt
~~~

Round trip time reflects peer probe latency; it does not accurately represent the application's business processing latency.

### 7.2. Jakarta WebSocket API sending Ping

On the server using Jakarta WebSocket:

~~~java
import jakarta.websocket.Session;
import java.io.IOException;
import java.nio.ByteBuffer;

public final class PingSender {
    private PingSender() { }

    public static void sendPing(Session session, long sequence)
            throws IOException {
        if (!session.isOpen()) {
            return;
        }
        ByteBuffer payload =
                ByteBuffer.allocate(Long.BYTES).putLong(sequence);
        payload.flip();

        session.getBasicRemote().sendPing(payload);
    }
}
~~~

This example is a helper sending a single Ping, **not a complete heartbeat scheduler**. The application must invoke it on an appropriate schedule, track pending Pings, handle Pongs, and close when deadlines expire.

RemoteEndpoint.Basic can block during sends. Do not concurrently call blocking send methods on one WebSocket session from unsynchronized threads; the runtime may report IllegalStateException when another message send is still in progress. At high connection counts, coordinate/serialize sends, enforce timeouts, and manage backpressure rather than spawning an unbounded thread per socket.

### 7.3. Receiving Pong in a Jakarta WebSocket endpoint

Jakarta WebSocket supports receiving PongMessage via MessageHandler or an `@OnMessage` method with a PongMessage parameter.

~~~java
import jakarta.websocket.OnMessage;
import jakarta.websocket.PongMessage;
import jakarta.websocket.Session;
import java.nio.ByteBuffer;

public class PongReceiverExample {
    @OnMessage
    public void onPong(PongMessage pong, Session session) {
        ByteBuffer payload = pong.getApplicationData();
        if (payload.remaining() != Long.BYTES) {
            return; // Not a payload from this heartbeat protocol
        }

        long sequence = payload.getLong();
        // Look up the pending Ping for this session + sequence.
        // Record round-trip time and clear the pending deadline.
        // State storage must be thread-safe.
    }
}
~~~

The snippet illustrates the handler method and payload-checking logic; in actual use, place the handler inside a `@ServerEndpoint` or register a MessageHandler per API. Do not declare a session healthy simply because any Pong arrived: verify **matching session, matching nonce/sequence, and timeliness**.

### 7.4. What Ping/Pong proves and does not prove

A timely Pong shows the remote WebSocket stack can respond to control frames over the link at the moment of measurement. It does **not** automatically guarantee:

- The user is still looking at the screen.
- Browser JavaScript is processing events on time.
- Business data was written to the database.
- Authentication/session authorization is still valid.
- The client will stay alive in the next second.

If business logic requires verifying the client application itself is still processing, use application-level heartbeats/acknowledgements or message sequence acknowledgements.

## 8. Application-layer heartbeats

Beyond protocol control frames, an application can define messages:

~~~json
{"type":"ping","id":"h-45"}
~~~

and responses:

~~~json
{"type":"pong","id":"h-45"}
~~~

These are **WebSocket text data messages**, not RFC 6455 Ping/Pong control frames. They share the ping/pong naming, yet their handling and semantics differ.

### 8.1. Browser WebSocket API cannot emit control Pings

JavaScript running in a browser with the standard WebSocket API has:

~~~javascript
const socket = new WebSocket("wss://example.internal/shop/presence");
socket.send("hello"); // Text/Binary message
~~~

Browsers handle protocol Ping/Pong control frames internally; JavaScript applications have no WebSocket.sendPing method or callback to receive Pong control frames. Hence, if JavaScript needs to actively check server liveness, an application text/binary heartbeat message and matching response are needed.

Conversely, a Jakarta WebSocket client, Node.js WebSocket library, or specialized WebSocket tool may allow sending/receiving control frames directly.

### 8.2. Using JSON heartbeats when checking the application path

Message design might include:

| Field | Role |
|---|---|
| type | Distinguishes heartbeat from business messages |
| id | Nonce/sequence to pair responses |
| sentAt | Timestamp for observability; never use as an authentication source |
| version | Optional for protocol versioning |

A heartbeat request should be small and contain no personal information. The server must authenticate/authorize the connection per policy, never treating a client's ping as proof of valid identity.

### 8.3. Application heartbeats need an independent timeout

Design example:

~~~text
t = 00s: client sends ping id=41
t = 03s: server returns pong id=41 => healthy
t = 25s: client sends ping id=42
t = 35s: no pong id=42 yet => unhealthy
t = 36s: client abandons old connection, starts reconnect with backoff
~~~

If the server continues sending other notifications yet fails to return the new heartbeat's pong, the application should decide based on **the committed liveness condition**, rather than clearing pending solely because some other message arrived.

If the browser's event loop is throttled in a background tab or sleeping device, timers may fire late. Use monotonic clocks such as performance.now() to measure elapsed deadlines across ticks; do not assume setInterval always fires accurately every second.

## 9. Jakarta WebSocket endpoint example on Tomcat 10.1

A minimal endpoint illustrating idle timeout configuration and responding to browser-sent heartbeat messages:

~~~java
package com.example.shop.websocket;

import jakarta.websocket.CloseReason;
import jakarta.websocket.OnClose;
import jakarta.websocket.OnError;
import jakarta.websocket.OnMessage;
import jakarta.websocket.OnOpen;
import jakarta.websocket.PongMessage;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;

@ServerEndpoint("/presence")
public class PresenceEndpoint {

    @OnOpen
    public void onOpen(Session session) {
        // Total time without any sent or received messages.
        session.setMaxIdleTimeout(90_000L);

        // Sample client sends heartbeat every 25 seconds;
        // read timeout checks incoming activity from client.
        session.getUserProperties().put(
                "org.apache.tomcat.websocket.READ_IDLE_TIMEOUT_MS",
                Long.valueOf(75_000L));

        // If the application also uses blocking sends, bound
        // the send operation to avoid waiting indefinitely.
        session.getUserProperties().put(
                "org.apache.tomcat.websocket.BLOCKING_SEND_TIMEOUT",
                Long.valueOf(10_000L));
    }

    @OnMessage
    public String onText(String text, Session session) {
        // Demo protocol: ping:<id> -> pong:<id>.
        // Bound length to prevent abuse and arbitrary input handling.
        if (text != null && text.length() <= 80
                && text.matches("ping:[A-Za-z0-9-]{1,64}")) {
            return "pong:" + text.substring(5);
        }
        return "unsupported";
    }

    @OnMessage
    public void onPong(PongMessage message, Session session) {
        // Only needed if the server actually sends protocol Pings.
        // Match the nonce properly if using a server-side heartbeat scheduler.
    }

    @OnClose
    public void onClose(Session session, CloseReason reason) {
        // Cancel subscriptions, pending heartbeats, references.
        // Do not assume close reason always suffices to determine root cause.
    }

    @OnError
    public void onError(Session session, Throwable error) {
        // Log in a controlled manner; never log tokens, cookies, or private payloads.
    }
}
~~~

This is a learning example: the text protocol is not a production schema and lacks authentication, rate limits, backpressure, message limits, metrics, a reconnect protocol, and state synchronization. Do not deploy this public endpoint before adding origin checks, authentication/authorization, and resource limits.

Specifically, **do not set a short READ_IDLE_TIMEOUT_MS** on a push-only endpoint where the client is not obligated to send heartbeats. Choose values matching each WebSocket endpoint's contract.

### 9.1. Sample WAR structure

~~~text
shop.war
├── index.html
├── js/presence.js
└── WEB-INF/
    ├── classes/
    │   └── com/example/shop/websocket/PresenceEndpoint.class
    └── lib/
        └── [Runtime dependencies if required by the application]
~~~

With Tomcat 10.1, the Jakarta WebSocket API is provided by the container, so the jakarta.websocket-api dependency during WAR builds normally uses Maven scope provided. Do not package an incompatible API version attempting to override the container runtime.

### 9.2. `@ServerEndpoint` endpoints use a per-connection instance

Jakarta WebSocket normally creates a separate endpoint instance per WebSocket connection under the annotated endpoint model. Even so, callbacks and external tasks may access state from multiple threads; shared state variables, session registries, and heartbeat metadata must be thread-safe.

Do not assume `@OnMessage` always runs on the same thread as a custom scheduler. Avoid unsynchronized Maps to track pending heartbeats across sessions.

### 9.3. When the server needs to send protocol Pings

PresenceEndpoint above only **receives** Pong if the server sends Ping. To have server-initiated Ping heartbeats:

1. Create **one application-level scheduler** or service with a clear lifecycle; never create one thread per WebSocket.
2. Register the Session in a registry at `@OnOpen`, and remove it at `@OnClose` or `@OnError`.
3. On each tick, if the Session is still open and has no overdue pending Ping, send a Ping with a nonce/sequence.
4. Record the send timestamp using a monotonic clock and match the corresponding Pong in the handler.
5. If the deadline expires or sending fails, mark the connection unhealthy, close, and release resources.
6. When the Context stops, shut down the scheduler, cancel futures, and release references to WebSocket Sessions.

Sending Pings and recording pending state must guard against race conditions with `@OnClose`, `@OnError`, and concurrent sends. Decoupling the scheduler from per-session threads avoids tens of thousands of threads at high connection counts.

## 10. Browser heartbeat and reconnect example

Browsers cannot send protocol Pings directly, so the JavaScript below uses the ping:id and pong:id message pair handled by the sample server in section 9.

~~~javascript
(() => {
    const contextPath = "/shop";
    const protocol = location.protocol === "https:" ? "wss:" : "ws:";
    const endpoint = protocol + "//" + location.host
            + contextPath + "/presence";

    const HEARTBEAT_EVERY_MS = 20_000;
    const PONG_DEADLINE_MS = 10_000;

    let ws = null;
    let heartbeatTimer = null;
    let reconnectTimer = null;
    let pending = null;
    let serial = 0;
    let attempts = 0;
    let stopped = false;

    function clearHeartbeat() {
        if (heartbeatTimer !== null) {
            clearInterval(heartbeatTimer);
            heartbeatTimer = null;
        }
        pending = null;
    }

    function scheduleReconnect() {
        if (stopped || reconnectTimer !== null) return;
        const base = Math.min(30_000, 1_000 * 2 ** Math.min(attempts++, 5));
        const jitter = 0.5 + Math.random();
        reconnectTimer = setTimeout(() => {
            reconnectTimer = null;
            connect();
        }, Math.round(base * jitter));
    }

    function connect() {
        if (stopped || ws !== null) return;

        const socket = new WebSocket(endpoint);
        ws = socket;

        function declareUnhealthy() {
            if (ws !== socket) return;
            clearHeartbeat();
            ws = null; // Drop reference to old connection immediately.
            try {
                socket.close();
            } catch (ignored) {
                // Socket already errored/closing.
            }
            scheduleReconnect();
        }

        socket.onopen = () => {
            if (ws !== socket) return;
            attempts = 0;
            clearHeartbeat();

            heartbeatTimer = setInterval(() => {
                if (ws !== socket || socket.readyState !== WebSocket.OPEN) {
                    return;
                }

                const now = performance.now();
                if (pending !== null) {
                    if (now - pending.sentAt > PONG_DEADLINE_MS) {
                        declareUnhealthy();
                    }
                    return;
                }

                const id = String(++serial);
                pending = {id, sentAt: now};
                try {
                    socket.send("ping:" + id);
                } catch (ignored) {
                    declareUnhealthy();
                }
            }, HEARTBEAT_EVERY_MS);
        };

        socket.onmessage = event => {
            if (ws !== socket || typeof event.data !== "string") return;

            if (pending !== null &&
                    event.data === "pong:" + pending.id) {
                const rtt = performance.now() - pending.sentAt;
                pending = null;
                console.debug("WebSocket heartbeat RTT (ms):", rtt);
                return;
            }

            // Handle business messages in a separate branch.
        };

        socket.onerror = () => {
            // Browsers usually do not expose detailed network error info.
            // A close event may follow; do not schedule duplicate reconnect here.
        };

        socket.onclose = event => {
            if (ws !== socket) return;
            clearHeartbeat();
            ws = null;
            console.debug("WebSocket closed:", event.code);
            scheduleReconnect();
        };
    }

    window.addEventListener("pagehide", () => {
        stopped = true;
        clearHeartbeat();
        if (reconnectTimer !== null) clearTimeout(reconnectTimer);
        reconnectTimer = null;
        if (ws !== null) ws.close(1000, "Page is leaving");
        ws = null;
    });

    connect();
})();
~~~

This is a practical example for a simple web page, not a full client library. In an SPA, you must also stop the client when a component unmounts, on logout, or when the route no longer needs WebSocket. The pagehide handler here only prevents reconnecting when navigating away; manage lifecycle separately for bfcache, background pages, or framework lifecycles.

### 10.1. Why does the code check the websocket instance?

An old connection can fire close or message events **after a new connection has been created**. The guard:

~~~javascript
if (ws !== socket) return;
~~~

prevents callbacks from the old socket from accidentally clearing timers or mutating state of the new connection.

### 10.2. Pending heartbeats must not be cleared by other messages

In the example, only a pong response with the **matching id** clears pending. An arbitrary business message, an old Pong, or a message from an old socket is insufficient to prove liveness.

With a 20-second heartbeat interval and 10-second deadline, the code checks the deadline on the next tick, so **actual detection time can exceed 10 seconds**. If tighter precision is needed, use a dedicated timer for pending Pongs or a shorter check tick; still accept browser timer throttling.

### 10.3. Browser timers are not SLA clocks

When a tab is in the background, a device sleeps, or a mobile app is frozen, setInterval can be significantly delayed. Upon resuming:

- The client should verify connection state before sending business traffic.
- If an old heartbeat already expired, abandon the connection and reconnect.
- Do not assume a browser online event proves the WebSocket is usable.
- Prevent thousands of clients reconnecting in lockstep with exponential backoff + jitter.

### 10.4. Reconnecting does not restore business state

After reconnecting, the server typically creates a **new** WebSocket Session. The client may have to:

1. Re-authenticate with a valid session/token.
2. Restore topic/room subscriptions.
3. Send the last received event ID or sequence.
4. Receive a snapshot and catch up on missed data if supported by the protocol.
5. Deduplicate resent events.

WebSocket does not automatically provide durable message delivery or replay across a reconnect. For systems requiring zero message loss, implement sequences, acknowledgements, and event stream storage at the application layer.

## 11. Server-side scheduler and detecting overdue heartbeats

When the server needs to proactively probe clients, a common pattern is an application-level heartbeat service:

~~~mermaid
flowchart TD
    A["Scheduled heartbeat tick"] --> B["Take snapshot of managed sessions"]
    B --> C{"Is Session still open?"}
    C -->|No| D["Remove from registry and cleanup"]
    C -->|Yes| E{"Pending Ping past deadline?"}
    E -->|Yes| F["Mark unhealthy, close, cleanup"]
    E -->|No| G{"Ping currently pending?"}
    G -->|Yes| H["Wait for reply; do not pile up"]
    G -->|No| I["Send Ping with new nonce, record sentAt"]
    I --> J["On Pong: verify nonce and measure RTT"]
    J --> K["Clear pending Ping for matching session"]
~~~

### 11.1. Minimal data structures

A heartbeat manager needs per-WebSocket-Session state:

~~~text
sessionId -> {
  sessionReference,
  lastPingSequence,
  lastPingSentAtMonotonic,
  pendingSequence,
  lastValidPongAtMonotonic,
  connectionState
}
~~~

This is in-memory server data serving active connections. There is no need to persist every Pong to a database. Session ID here is the WebSocket Session identifier inside the JVM, not an HttpSession ID, and should not be used as an authentication token.

### 11.2. Create one shared scheduler, not one thread per socket

Design to avoid:

~~~text
@OnOpen:
  new Thread(() -> while connectionOpen: sleep(20s); sendPing())
~~~

With 50,000 connections, a separate thread per socket causes severe memory and scheduler overhead. Instead, use a ScheduledExecutorService with a bounded number of workers or an appropriate event-loop/timer service.

Plan to prevent one long-blocking Ping from stalling all sessions on the same scheduler thread. Separate deadline evaluation from I/O operations, set send timeouts, bound in-flight Pings, and avoid unbounded buffers.

### 11.3. Cleanup on close or redeploy

On `@OnClose`/`@OnError`:

- Remove the session from the registry.
- Cancel pending heartbeats/deadlines and subscriptions.
- Clean up all references to Session, Endpoint, or objects created by the webapp classloader.
- Never retry a closed session as though it could still send.

When the Context stops, a ServletContextListener or lifecycle service must shut down the shared scheduler, cancel tasks, and release the registry. Otherwise, live threads can retain the old Webapp ClassLoader and cause leaks across WAR redeploys.

### 11.4. Deadlines and race conditions

This sequence can occur:

~~~text
t0: Deadline checker decides Pong is overdue
t0+1ms: Pong arrives just as close begins
t0+2ms: @OnClose cleanup
~~~

Therefore state transitions must be synchronized or use concurrent/atomic structures; the goal is not preventing an already-decided close, but ensuring cleanup runs once and never revives a connection already marked terminal.

Do not log a late heartbeat as “client intentionally disconnected.” It could be a network partition, thread starvation, GC pause, proxy timeout, or scheduler delay.

## 12. Proxy and load balancer timeouts

A WebSocket passing through a reverse proxy can be closed by an intermediary **before** Tomcat's idle timeout or the application's heartbeat deadline triggers.

~~~mermaid
flowchart LR
    B["Browser"]
    P["Ingress / Nginx / Load Balancer"]
    T["Tomcat WebSocket endpoint"]
    B <-->|"WSS / WebSocket"| P
    P <-->|"HTTP Upgrade + WebSocket frames"| T
~~~

Each component may measure “idle” differently:

| Layer | What idle timeout may be based on | Consequence |
|---|---|---|
| Tomcat WebSocket Session | Sent/received messages per Jakarta API | Container closes Session |
| Tomcat read/write idle | Received or sent messages per direction | Closes if one direction stops |
| Nginx proxy_read_timeout | No data received from upstream server within window | Nginx closes proxy connection |
| Load balancer/ingress | TCP flow/connection idle or provider-defined timeout | Connection reclaimed |
| Firewall/NAT | No traffic seen/state evicted from NAT table | Connection can become half-open |
| Browser/OS | Network switch, sleep, power saving | Client disconnected or timers throttled |

Per Nginx WebSocket proxying docs, reading from upstream defaults to a 60-second timeout. If the server transmits no data during that window, the proxy may close the connection; the server sending periodic WebSocket Ping frames is an appropriate way to refresh that timer.

### 12.1. Example Nginx WebSocket proxy

~~~nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 443 ssl;
    server_name shop.example.internal;

    location /shop/presence {
        proxy_pass http://tomcat_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;

        proxy_read_timeout 100s;
        proxy_send_timeout 100s;
    }
}
~~~

This is an **illustrative configuration snippet**, omitting upstream and certificate/TLS policy declarations, and is insufficient for production deployment. `proxy_http_version 1.1` is explicitly declared for compatibility across Nginx versions; WebSocket proxying requires proper Upgrade/Connection headers.

### 12.2. Choose heartbeat interval smaller than proxy idle

Reference configuration for an app-level heartbeat endpoint:

~~~text
Client application ping:       every 20 seconds
Expected application pong:     within 10 seconds
Tomcat READ_IDLE_TIMEOUT_MS:   75 seconds
Tomcat overall max idle:       90 seconds
Nginx proxy_read_timeout:     100 seconds
~~~

If the server replies with an application pong after each ping, server→proxy responses occur often enough to avoid the 100-second proxy_read_timeout under normal conditions. However, threshold ordering alone does not guarantee every case: allow headroom for network jitter, JVM GC pauses, event-loop scheduling, and browser background throttling.

With **server protocol Pings** every 25 seconds, Nginx observes server→proxy data and refreshes proxy_read_timeout per Nginx's WebSocket proxying guide. If only **the client sends text messages** while the server never responds, client→proxy traffic might not reset proxy_read_timeout's upstream read timer.

### 12.3. LB idle timeouts have no universal number

Cloud LBs, API gateways, ingress controllers, service meshes, and CDNs have their own defaults, caps, and timeout enforcement rules. Never assume “every load balancer is 60 seconds.” Verify the exact product, version, listener/route settings, and configuration change timing.

If an LB does not support long-lived WebSockets or has an unraisable idle timeout, increasing Tomcat Session.setMaxIdleTimeout will not keep connections open through that LB.

### 12.4. Timeouts do not fix NAT/congested links

If NAT/firewalls drop state, heartbeat traffic can help keep the path alive. Yet if the connection is genuinely broken, heartbeats only **detect** it and trigger reconnect; they cannot resurrect a dead TCP socket.

Choosing an overly short interval increases traffic/CPU and can drain mobile device batteries quickly. Choosing an overly long interval delays network-loss detection, shows stale online UI state, or retains unnecessary server resources.

## 13. TCP keepalive and WebSocket heartbeats differ

TCP has OS-level keepalive, but it should not be equated with WebSocket Ping/Pong:

| Mechanism | Layer | What is being checked? | Limitations |
|---|---|---|---|
| TCP keepalive | OS / TCP stack | TCP peer responsiveness to probes | OS intervals can be very long; does not prove WebSocket handler health |
| WebSocket protocol Ping/Pong | RFC 6455 | WebSocket peer responds to control frames | Does not prove business logic processed data |
| Application-level ping/pong | App protocol | App handler and event loop can answer messages | Must be written, monitored, and protected manually |
| Application acknowledgement | App protocol | Business message was received/processed per definition | Requires state storage/idempotency/replay |

TCP keepalive can help detect some dead connections at the network layer, but its defaults are usually too slow for second-level presence updates. Timings depend on OS and Connector; do not rely on “TCP automatically knowing” to ensure rapid UI updates when a user loses connectivity.

In many systems, **protocol Ping/Pong** fits low-overhead connection liveness; **application heartbeats** fit verifying browser JavaScript or client logic is responsive. Either or both can be used, while avoiding redundant pings that cause needless load.

### 13.1. One user can have multiple connections

A user can open multiple tabs, a phone, and a desktop at once. One WebSocket connection timing out does not mean the account is completely offline.

Presence should be modeled over the user's set of connections, with per-connection TTL/liveness aggregated into overall online status. Do not clear online status for the entire account when only one tab fires `@OnClose`.

## 14. Close frames, close codes, and close reasons

When a side wishes to close gracefully, it sends a Close control frame. The peer may return Close, and the TCP connection is then closed per RFC 6455.

~~~mermaid
sequenceDiagram
    participant A as Endpoint A
    participant B as Endpoint B
    A->>B: Close(code=1000, reason)
    B-->>A: Close(code=1000)
    Note over A,B: Close handshake completes and TCP ends
~~~

Common close codes:

| Code | Protocol meaning | When encountered |
|---|---|---|
| 1000 | Normal Closure | Intentional, orderly connection close |
| 1001 | Going Away | Peer leaving, server shutdown, or page navigation |
| 1002 | Protocol Error | Non-compliant frame |
| 1003 | Unsupported Data | Peer received an unsupported data type |
| 1006 | Abnormal Closure (reserved) | Local-only observation when no valid Close frame arrived |
| 1008 | Policy Violation | Application or endpoint rejected per policy |
| 1009 | Message Too Big | Message exceeded permitted size |
| 1011 | Unexpected Condition | Server hit an unexpected condition preventing continuation |

**Do not send code 1006 in a Close frame**. Per RFC 6455, 1006 represents abnormal closure when no close status was received from the peer. Browser onclose may observe event.code=1006, but applications must never call socket.close(1006).

### 14.1. 1000 and 1006 do not reveal the full cause

1000 can come from logout or tab navigation; 1006 can result from Wi-Fi loss, proxy cutoffs, crashes, or TLS/socket errors. You cannot determine root cause from a close code alone.

Supplement with:

- Context path, instance/node, and ephemeral connection ID.
- Connection open duration.
- Last inbound/outbound message timestamps.
- Last Ping/Pong timestamp and RTT (if any).
- Whether a heartbeat exceeded its deadline or a send failed.
- Proxy/server deployment events near close time.

Never log raw cookies, authorization headers, or private payloads just to trace close causes.

### 14.2. Closing from the server

In Jakarta WebSocket:

~~~java
import jakarta.websocket.CloseReason;
import jakarta.websocket.Session;
import java.io.IOException;

public final class SessionCloser {
    private SessionCloser() { }

    public static void closeNormally(Session session) throws IOException {
        if (session.isOpen()) {
            session.close(new CloseReason(
                    CloseReason.CloseCodes.NORMAL_CLOSURE,
                    "Client requested disconnect"));
        }
    }
}
~~~

Per RFC 6455, close reasons must be short and valid UTF-8; never include exception stack traces, session IDs, or secrets. If the transport connection is already dead, sending a Close frame can fail; the application must still clean up even without receiving a Close from the peer.

### 14.3. `@OnClose`, `@OnError`, and abnormal events

`@OnClose` is the right place for cleanup when the runtime learns the Session closed; `@OnError` is useful for recording WebSocket runtime errors. However:

- Some abrupt network drops do not trigger events immediately.
- `@OnError` is not guaranteed to fire on every normal close scenario.
- Errors may happen inside schedulers/sends before `@OnClose` runs.
- Context shutdown may tear down Sessions in a different sequence from a user clicking Disconnect.

Design cleanup to be **idempotent**: calling it twice causes no errors and leaves no leaked registry entries or pending tasks.

## 15. Authentication, session expiration, and security

WebSocket connections typically start via HTTP Upgrade and may carry cookies or credentials per application policy. After Upgrade, subsequent WebSocket messages do not necessarily re-traverse every HTTP Servlet Filter or interceptor.

Scenarios to consider:

- User logs out in one tab while another tab's WebSocket stays open.
- HttpSession expires, yet the WebSocket Session is not closed immediately due to a long idle timeout.
- Access token expires mid-WebSocket-session.
- User permissions are revoked while the connection remains active.
- Reverse proxy switches nodes after an outage and the client reconnects.

Do not treat Ping/Pong as proof that authentication remains valid. Heartbeats only check the transport or responsiveness.

### 15.1. Relationship between HttpSession and WebSocket Session

Jakarta Servlet HttpSession stores HTTP session state; jakarta.websocket.Session represents the WebSocket connection. Tomcat has specific mechanisms in certain cases to track WebSocket connections linked to an authenticated HTTP session, but behavior must be verified for your Tomcat version and security configuration.

If business requires closing WebSockets immediately on logout or account lock:

1. Maintain a controlled mapping of account/session → set of WebSocket connections.
2. On logout/revocation, send close or a reauthentication notice, then clean up the mapping.
3. In a cluster, propagate revocation messages to nodes holding matching WebSockets.
4. Never assume deleting a browser cookie automatically closes an upgraded socket.

### 15.2. Origin, WSS, and rate limits

A public WebSocket endpoint needs:

- `wss://` when pages run over HTTPS; avoid mixed content or `ws://` on untrusted networks.
- Origin verification against allowed origins for browser clients. Regular fetch CORS does not automatically protect WebSocket handshakes the same way.
- Authentication and authorization for both the connection and critical business messages.
- Limits on connections per user/IP/tenant, message sizes, and heartbeat frequency.
- Avoiding leaking session IDs or bearer tokens in URLs/logs.
- Verifying idle connection cleanup after invalid authentication.

If using cookie authentication without checking Origin, the application may face cross-site WebSocket hijacking in certain scenarios. SameSite helps mitigate risk but should not be the sole defense layer.

### 15.3. Do not use heartbeats to bypass expiration policies

Regular heartbeats can keep connections from hitting idle timeouts, yet **must not extend authentication sessions indefinitely**. Distinguish logical access lifetime, login TTL, and connection liveness.

For instance, if policy requires users to re-authenticate after 8 hours, a browser sending pings every 20 seconds must not bypass that rule. Evaluate authentication expiry independently of heartbeats.

## 16. Backpressure, heartbeats, and overload

When the server sends faster than a client consumes, buffers and outbound queues can grow. A server-side WebSocket send succeeding may only mean data entered local/network-stack buffers; it does not ensure the client processed it.

Signs:

- Blocking sends take long or time out.
- Async send futures/callbacks error or lag.
- Outbound queues grow steadily.
- Heap/direct memory rises with connection count.
- Heartbeat Pings fall behind because many messages are queued.
- Pong timeout rate rises under CPU/GC or I/O overload.

### 16.1. Liveness false positives when the server is congested

If the server lacks time to run its scheduler or fails to emit Pings on cadence, a deadline checker using only wall-clock time can falsely mark healthy connections as dead.

To reduce false positives:

- Use a monotonic clock like System.nanoTime() to measure elapsed time.
- Monitor scheduler lag and JVM GC pauses.
- Measure deadlines from when the **Ping was actually sent successfully**, not when the scheduler intended to send it.
- Allow grace headroom matching real latency/GC.
- Avoid sending a new Ping while an older Ping is still pending.
- Bound pending sends and close slow consumers per an explicit policy.

### 16.2. Blocking send and async send

RemoteEndpoint.Basic.sendText usually blocks until the message is written to the underlying connection; when the socket is busy, concurrent sends can throw IllegalStateException. RemoteEndpoint.Async supports asynchronous sending with SendHandler/Future and send timeouts.

With many connections, choose the right sending model, bound queues, and ensure heartbeat schedulers are not blocked by slow I/O. Test scenarios where clients intentionally stop reading to verify resource release works cleanly.

### 16.3. Do not set infinite timeouts to mask backpressure

If a connection loses connectivity, stops sending Pongs, and all writes stall, raising every timeout to hours merely retains more memory/queues/FDs. Find the root cause first and handle slow consumers, send timeouts, heartbeat deadlines, and connection cleanup.

## 17. Monitoring and analyzing abnormal connections

WebSockets often have high concurrent connection counts, long lifetimes, and variable message rates. Monitoring only HTTP 101 or total HTTP requests is insufficient.

Suggested metrics at the WebSocket layer:

| Suggested metric | Type | Meaning |
|---|---|---|
| websocket_connections_active | Gauge | Connections currently tracked in server registry |
| websocket_connections_opened_total | Counter | Total new connections |
| websocket_connections_closed_total | Counter | Total cleaned-up connections |
| websocket_close_abnormal_total | Counter | Closes without normal handshake or due to failure |
| websocket_idle_timeout_total | Counter | Connections expired due to idle policy |
| websocket_heartbeat_sent_total | Counter | Total heartbeats/Pings sent |
| websocket_heartbeat_pong_total | Counter | Valid Pong responses received |
| websocket_heartbeat_timeout_total | Counter | Failed liveness checks |
| websocket_heartbeat_rtt_seconds | Histogram | Heartbeat RTT distribution |
| websocket_reconnect_total | Client-side Counter | Times clients had to reconnect |
| websocket_send_failures_total | Counter | Send/backpressure failures |
| websocket_send_queue_depth | Gauge | Messages awaiting send if queued |
| websocket_heartbeat_scheduler_lag_seconds | Gauge/Histogram | Delay in running heartbeat ticks |

Names are illustrative conventions, not built-in metrics automatically provided by Tomcat. When implementing, pick names/units matching your metrics system.

### 17.1. Distinguishing normal closes from network loss

A connection can be cleaned up when:

- User closes tab.
- Server disconnects proactively due to authorization expiry.
- Proxy closes due to idleness.
- Heartbeat timeout.
- Tomcat context reload.
- Send failure.

Record a low-cardinality internal reason code, such as normal, idle, heartbeat_timeout, send_failure, shutdown, auth_expired, transport_error. Never use raw exception text or user IDs as metric labels.

### 17.2. Estimating heartbeat failure ratio

Example over a 5-minute window:

~~~text
heartbeat sent delta    = 100000
heartbeat timeout delta = 320
heartbeat timeout ratio = 320 / 100000 = 0.32%
~~~

This ratio is meaningful only if each heartbeat request produces at most one success/timeout outcome and pending heartbeats are reconciled when connections close. If a session closes before expiring, decide how to account for it so counts stay accurate.

Slice by node cluster, endpoint class, client version, or network region where appropriate; avoid attaching account names or individual IPs directly as high-cardinality metric labels.

### 17.3. Distinguishing downtime from low connection volume

A drop in websocket_connections_active may reflect natural traffic dips, deployment draining, or infrastructure failure. Combine with:

- Successful/failed WebSocket Upgrade request counts;
- Median and percentile connection durations;
- Close 1006/heartbeat timeout rates;
- Client reconnect counts;
- Error rate/latency of related HTTP APIs;
- Proxy and Tomcat node health.

Do not page on a single 1006; examine frequency/ratios and context. Conversely, many connections sitting completely silent forever without Pongs can signal a leak rather than “stability.”

## 18. Practical test suite

Practice in staging with operational permissions, test clients, and synthetic data. Avoid cutting networks or restarting production just to test heartbeats.

### 18.1. Testing idle timeout without traffic

1. Create a test endpoint with setMaxIdleTimeout(30_000L).
2. Connect a WebSocket client sending/receiving no messages after handshake.
3. Observe `@OnClose` timing and idle metrics.
4. Compare the lag against Tomcat's background expiration cycle.
5. Repeat without a reverse proxy to isolate container behavior.

Expectation: Tomcat closes the inactive session, though not necessarily to the exact millisecond; do not assert the test must close at exactly t=30,000ms.

### 18.2. Testing read idle and write idle independently

**Case A: server-only push.** If READ_IDLE_TIMEOUT_MS is short while the client never sends, the connection may close even though the server keeps pushing. This indicates a mismatched policy if the app model only expects clients to receive.

**Case B: client-only push.** If WRITE_IDLE_TIMEOUT_MS is short and the server has no obligation to send, connections may close even while the client sends steadily.

**Case C: bidirectional activity.** When both read and write idle are configured, verify neither direction exceeds its threshold.

Testing aims to prove policies fit the **traffic pattern**, not to minimize every timeout number.

### 18.3. Testing protocol Ping/Pong

Use a client library/tool supporting WebSocket control frames to:

1. Connect and receive Pings from the server.
2. Verify the client returns Pong with identical payload.
3. Intentionally block Pong replies in a controlled test client.
4. Observe pending heartbeat timeout, close/cleanup, and reconnect.
5. Verify the app does not fire unbounded new Pings while one Ping remains unanswered.

Browser DevTools can show WebSocket messages/frames depending on the browser, yet the JavaScript WebSocket API does not allow emitting protocol Pings directly. For browsers, test application ping/pong as shown in section 10.

### 18.4. Testing network loss without a Close frame

In a test environment:

- Cut the client's network while the session is open without calling WebSocket.close().
- Observe local readyState and `@OnClose`/`@OnError` on both sides.
- Measure time until the heartbeat deadline detects unresponsiveness.
- Restore network; verify reconnect and resubscribe.

Expectation: there is no guarantee both sides receive close events the instant connectivity drops. Applications must rely on timeouts and reconnect policies rather than assuming clean Close delivery.

### 18.5. Testing proxy idle timeouts

1. Connect through Nginx/ingress and note the active proxy_read_timeout.
2. Temporarily disable server heartbeats in the test environment and send no outbound messages.
3. Observe the proxy closing the connection at its timeout.
4. Enable periodic server protocol Pings or application replies at an interval shorter than the timeout.
5. Verify connections stay open longer without spurious heartbeat timeouts.

Never alter cluster-wide production proxy settings just to verify a test endpoint; use a dedicated staging route.

### 18.6. Testing restarts, redeploys, and scale-down

When Context reloads or a node drains:

- The server should send an appropriate close reason when possible, without promising delivery if the process is killed.
- Clients observe onclose or heartbeat timeout if the link drops abruptly.
- Reconnects spread out instead of slamming one node (jitter).
- Clients restore subscriptions, authorization, and unsynchronized data.
- Registries/schedulers on the old node release resources.

If the load balancer uses sticky sessions, verify the reconnect plan when the old node disappears; session stickiness cannot keep clients on a dead node forever.

### 18.7. Testing browser backgrounding and mobile devices

Put tabs in the background, lock screens, and sleep machines. On resume:

1. Check how long timers were delayed.
2. Ensure expired heartbeat deadlines do not trigger continuous reconnect loops.
3. If the socket stayed open yet the app needs exact state, require re-verification.
4. Cap retries to avoid connection storms when thousands of clients come online together.

Never assume setInterval fires at the exact specified seconds across all browsers and operating systems.

### 18.8. Choosing test tools

- Browser DevTools: inspect WebSocket handshakes, Frames/Messages, close codes, and headers.
- JDK Jakarta WebSocket client: send/receive protocol Ping/Pong, simulate controlled timeouts.
- WebSocket CLI tools like wscat/websocat: connect, send text heartbeats, or script scenarios depending on tool capabilities.
- Proxy logs: inspect Upgrade timing, upstream disconnects, and timeouts.
- Tomcat application logs: log `@OnOpen`, `@OnClose`, `@OnError`, and cleanup reasons with anonymized connection IDs.
- Metrics/traces: measure heartbeat RTT, reconnects, and close rates.

Simple `curl -I`/GET commands do not replace a WebSocket client capable of completing Upgrade and exchanging frames after HTTP 101. Use WebSocket-aware tools for complete diagnostics.

## 19. Troubleshooting by symptom

| Symptom | Common cause | How to verify/resolve |
|---|---|---|
| Connections close almost every 60 seconds | Default Nginx proxy_read_timeout or similar middlebox timeout | Inspect proxy config and server→proxy frames |
| Tomcat closes even though server pushes steadily | Short READ_IDLE_TIMEOUT_MS, client sends nothing | Check inbound direction, heartbeat contract |
| Tomcat closes even though client sends steadily | Short WRITE_IDLE_TIMEOUT_MS, server sends nothing | Check outbound policy |
| Connections never expire | Non-positive maxIdleTimeout, no read/write timeouts | Set timeouts per business needs, add heartbeats if needed |
| Network lost yet isOpen remains true | Undetected half-open TCP | Deadline-bound Ping/Pong, track send failures |
| Browser JS sees no Ping control frames | Browser WebSocket API does not expose protocol Pings | Use application-level heartbeats |
| Pong received yet client UI frozen | Runtime replied to protocol Pong, app event loop unhealthy | Use application acks/heartbeats to check app health |
| Many connections time out simultaneously | JVM GC pause, scheduler lag, proxy/LB restart | Correlate GC/scheduler/infra events, add appropriate grace |
| onclose reports code 1006 | Abnormal closure without valid Close frame | Check proxy logs, network, node restarts; never send 1006 |
| Reconnect storm after wide network outage | Clients retry immediately without backoff/jitter | Exponential backoff, jitter, retry budgets |
| After reconnect, old topics not received | Subscription state tied to old WebSocket Session | Resubscribe and sync message offsets |
| Memory grows across redeploys | Schedulers/session registries not shut down | Clean up in contextDestroyed, `@OnClose`, cancel futures |
| Heartbeats spike CPU | Too-frequent ticks, one task/thread per connection, excessive logging | Single shared scheduler, sampled metrics, rate limits |
| Send Ping throws IOException or IllegalStateException | Broken socket or concurrent sends | Serialize sends, timeouts, close & cleanup |
| Client receives 401/403 before WebSocket opens | Handshake authentication/authorization rejected | Check HTTP Upgrade auth and Origin |
| Server returns 101 then client immediately fails | Proxy not forwarding frames properly, TLS/network, or protocol failure | Inspect WS Frames and logs on both sides |
| Session logged out yet socket still receives data | WebSocket Session not revoked synchronously | Session–connection mapping, close on logout/revocation |
| App ping not recognized as Pong | Protocol mismatch: ping:id vs JSON, mismatched id | Compare message schema/correlation IDs |
| Client→server sends steadily yet proxy closes | proxy_read_timeout measures upstream→proxy | Server sends heartbeats or protocol Pings |

### 19.1. Root-cause isolation order

1. Confirm whether HTTP 101 succeeded.
2. Determine if disconnect occurred before or after Upgrade.
3. Record connection lifetime and close code.
4. Compare idle timeouts on Tomcat and proxy/LB.
5. Check whether protocol Ping/Pong or application heartbeats exist.
6. Inspect last inbound/outbound activity and pending Ping deadlines.
7. Check scheduler lag, GC pauses, blocked sends, and backpressure.
8. Check restarts/redeploys, proxy failovers, and client network conditions.
9. Inspect reconnect state machine and old session cleanup.
10. Adjust **one** parameter/layer at a time and re-verify.

### 19.2. Do not log sensitive information

Diagnostic logs should contain ephemeral connection ID, endpoint, node, internal close reason, and timestamp. Never log full cookies, session tokens, access tokens, personal data, or message bodies. Heartbeat payloads should carry no secrets so tracing/debugging stays safe.

## 20. Production deployment checklist

1. Clearly classify each WebSocket endpoint as bidirectional, receive-only, or send-only.
2. Configure an appropriate finite Session.setMaxIdleTimeout or document why infinite is used.
3. If using READ_IDLE_TIMEOUT_MS/WRITE_IDLE_TIMEOUT_MS, test against real traffic in each direction.
4. Verify timeouts across Tomcat, Nginx, ingress, LB, service mesh, and firewalls/NAT.
5. Heartbeat interval leaves margin below proxy timeouts.
6. Protocol Pings have short payloads, matching nonces, and reasonable deadlines.
7. If clients are browsers, use application heartbeats when JS needs to verify responsiveness.
8. Never mark a peer healthy solely from isOpen or a successful send call.
9. Never allow multiple pending Pings to pile up on the same Session.
10. Configure send timeouts, backpressure handling, and bounded message queues.
11. Never spawn a dedicated thread per WebSocket connection.
12. Schedulers/registries are cleanly torn down on connection close and Context shutdown.
13. Cleanup is idempotent and thread-safe against late callbacks and duplicate reconnects.
14. Never send reserved close code 1006 in a Close frame.
15. Clients use exponential backoff, jitter, and retry rate limits.
16. After reconnecting, clients re-authenticate, resubscribe, and recover missed messages when needed.
17. Authentication/session expiry is evaluated independently of heartbeats.
18. Endpoints use WSS, check Origin, enforce authorization, and limit resources.
19. Track metrics for active connections, timeouts, closes, RTT, reconnects, and scheduler lag.
20. Alerts combine multiple signals, not just a single 1006 or busy-connection count.
21. Tested Wi-Fi drops, browser backgrounding, proxy idleness, node restarts, and slow clients on staging.
22. Verified each node/backend after deployment with a rollback plan.
23. Do not expose debug URLs, raw payloads, or secrets in logs/metrics.
24. Confirmed configurations match the exact Tomcat/Jakarta WebSocket API branch.

## 21. Conclusion

Long-lived WebSocket connections require **two independent policies**: one to manage resources when idle, and one to probe whether the peer remains responsive when needed. In Tomcat, Jakarta WebSocket Session.setMaxIdleTimeout configures overall idle timeout; the two user properties READ_IDLE_TIMEOUT_MS and WRITE_IDLE_TIMEOUT_MS add per-direction controls.

To detect dead connections, RFC 6455 Ping/Pong or application-defined heartbeats require nonces/sequences, deadlines, and cleanup. Browser WebSocket APIs do not emit protocol Pings directly; JavaScript needs application ping/pong messages to measure browser-level liveness.

Connections can be reclaimed by proxies before Tomcat, especially if the server does not transmit frequently enough. Timeout configurations must therefore be verified along **the entire path from browser through proxy/LB to Tomcat**, not only inside `@OnOpen`. Production systems must also prevent reconnect storms, manage session/authorization lifecycles, bound send queues, and shut down schedulers cleanly on WAR redeploy.

A sound design does not try to keep WebSockets alive forever; it **detects failures fast enough, closes and releases resources properly, and reconnects and recovers state in a controlled manner**.

## 22. Official references

- Apache Tomcat 10.1 - WebSocket How-To: https://tomcat.apache.org/tomcat-10.1-doc/web-socket-howto.html
- Apache Tomcat 10.1 - WsWebSocketContainer API: https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/tomcat/websocket/WsWebSocketContainer.html
- Apache Tomcat 10.1 - WebSocket Constants API: https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/tomcat/websocket/Constants.html
- Apache Tomcat 10.1 - HTTP Connector: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Jakarta WebSocket 2.1 Specification: https://jakarta.ee/specifications/websocket/2.1/
- Jakarta WebSocket 2.1 - Session API: https://jakarta.ee/specifications/websocket/2.1/apidocs/
- Jakarta WebSocket - RemoteEndpoint API: https://jakarta.ee/specifications/websocket/2.1/apidocs/
- RFC 6455 - The WebSocket Protocol, Ping/Pong/Close control frames: https://www.rfc-editor.org/rfc/rfc6455
- Nginx - WebSocket proxying and proxy_read_timeout: https://nginx.org/en/docs/http/websocket.html
- MDN - WebSocket API: https://developer.mozilla.org/en-US/docs/Web/API/WebSocket
- MDN - CloseEvent codes: https://developer.mozilla.org/en-US/docs/Web/API/CloseEvent/code
