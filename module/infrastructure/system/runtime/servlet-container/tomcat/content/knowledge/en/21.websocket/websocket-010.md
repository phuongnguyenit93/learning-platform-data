# Closing Connections During Redeploy or Instance Shutdown

## 1. Problem: WebSockets do not end after a single request

In Apache Tomcat, Java web applications can use WebSocket for real-time bidirectional communication: chat, dashboards, notifications, device control panels, or long-running job progress. Unlike a regular HTTP request, once a WebSocket connection is established it can persist for **minutes or hours**.

This raises an operational question: when a WAR is redeployed, a Context is reloaded, a Tomcat instance must restart, or a Pod is replaced, what happens to the still-open connections?

~~~text
Browser A ---- Long-lived WebSocket ----> Tomcat node A
Browser B ---- Long-lived WebSocket ----> Tomcat node A
Browser C ---- Long-lived WebSocket ----> Tomcat node B

                          Rolling deployment:
                          Node A needs to stop serving
                          yet A still has connected clients.
~~~

If the node stops immediately, sockets can be severed abruptly. Clients receive error or abnormal-closure events and lose in-flight messages. If the node is kept up forever waiting for every WebSocket to drop on its own, deployments can drag on indefinitely.

Therefore, design a **controlled connection-closing procedure**: stop accepting new connections, notify clients when possible, perform the WebSocket close handshake, wait for a bounded duration, and only then stop the Context or JVM. Clients must know how to reconnect and resynchronize state after disruptions.

This lesson belongs to the **WebSocket** chapter of the Apache Tomcat module, focusing on interactions among the Servlet container lifecycle, the application, reverse proxies/load balancers, and clients in production environments.

## 2. How does WebSocket differ from regular HTTP requests?

A common WebSocket connection starts from an HTTP/1.1 Upgrade:

~~~http
GET /shop/ws/updates HTTP/1.1
Host: shop.example.com
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: example-only-key
~~~

If the handshake is valid, the server can respond:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: example-only-value
~~~

This is a **structural header illustration**, not a mathematically valid `Sec-WebSocket-Key`/`Sec-WebSocket-Accept` pair for live testing.

After upgrading, the HTTP connection becomes a stream carrying **WebSocket frames**. A Servlet Filter or HTTP readiness check running only on HTTP requests will not automatically manage the entire frame lifecycle of the upgraded connection.

| Criterion | HTTP request/response | WebSocket |
|---|---|---|
| Lifecycle | Typically a single request–response pair | Long-lived bidirectional connection |
| Routing | Proxy can choose a backend per request | Upgraded connection stays pinned to chosen backend |
| When node stops | In-flight requests need draining | Must close connections; clients must reconnect |
| State | May rely on HttpSession/database | May hold WebSocket Session and per-connection state |
| Health check | GET a short endpoint | Must combine HTTP readiness with WebSocket status |

Note: WebSocket can also be established via other mechanisms depending on HTTP version and proxy, such as HTTP/2 extended CONNECT support. Do not assume every gateway and Tomcat version behaves identically to HTTP/1.1 Upgrade; inspect your real stack.

## 3. Scenarios requiring connections to close

| Scenario | What normally happens | Can it close cleanly? |
|---|---|---|
| User closes tab or calls `WebSocket.close()` | Client initiates close procedure | Usually has opportunity to exchange close frames |
| Server proactively closes a session | Server sends WebSocket close frame | Possible if network and socket are still healthy |
| Context reloaded or WAR redeployed | Endpoint/classloader lifecycle ends | Depends on timing and how Tomcat stops Context |
| Normal Tomcat shutdown | Container stops Connector/Context | Can prepare drain beforehand, though delivery of every frame is not guaranteed |
| Process `kill -9`, JVM crash/OOM kill | Process ceases running | Cannot expect callbacks or close frames |
| Pod/container replaced | Kubelet/runtime signals then may force-kill | Depends on preStop/grace period, proxy, and app logic |
| Proxy idle timeout or network drop | Connection severed by intermediary | May lack full close handshake |
| Load balancer marks node unhealthy | Stops sending new traffic per policy | Existing connections may stay open or be cut depending on product |

**Do not assume Tomcat will automatically send your application's preferred close code during redeploy.** If clients should know the reason is “node maintenance,” the application must proactively drain **before** classloaders, endpoints, and Connectors stop. Abrupt crashes must be handled by client reconnect and state recovery.

## 4. WebSocket close handshake

Per the WebSocket protocol, one party can send a **Close control frame**. The frame can include a status code and short reason. The other side normally replies with a close frame if it has not already sent one, and the TCP connection then closes per implementation rules.

~~~text
Client                                      Tomcat
  |                                           |
  |<----- Close(code=1001, "Restart") --------|
  |                                           |
  |------ Close(code=1001) ------------------>|
  |                                           |
  |---------- TCP connection closes ---------|
  |                                           |
  v                                           v
Client onclose / application cleanup       @OnClose (if invoked)
~~~

A clean close informs both sides that the connection ended intentionally, yet **calling close on the server does not guarantee the client received the frame**. The socket may be cut mid-way, a proxy may time out, or the process may be killed before the frame finishes flushing.

A WebSocket close frame is a control frame with a maximum payload of 125 bytes; when containing a two-byte status code, the reason string has at most **123 UTF-8 bytes**. Keep reasons short and free of stack traces, credentials, personal data, or sensitive contents.

Do not use close frames as a guaranteed delivery channel for a final business message. Information that must be reliably received requires acknowledgements, transactions, or replay at the application layer.

## 5. Choosing the right close code

| Code | Name/meaning | When to consider |
|---|---|---|
| `1000` | Normal Closure | Ended per normal request/flow |
| `1001` | Going Away | Server stopping, node leaving service, or client leaving page |
| `1002` | Protocol Error | WebSocket protocol error |
| `1003` | Unsupported Data | Sent data type not accepted |
| `1008` | Policy Violation | Application-layer policy violation |
| `1009` | Message Too Big | Message exceeded limit |
| `1011` | Internal Error | Server cannot continue due to unexpected error |
| `1012` | Service Restart | Registered service-restart code; verify client/library support |
| `1013` | Try Again Later | Server temporarily unable to serve; verify client/library support |
| `1006` | Abnormal Closure | Observed locally on receiving end on abnormal loss; **must not be sent on wire** |
| `1005`, `1015` | Reserved values for no-code / TLS failure status | **Must not be sent inside Close frames** |

For shutdown and redeploy procedures, `1001 Going Away` is an understandable choice with wide compatibility. A system may also use `1012 Service Restart` after verifying policies and actual clients; never assume every client automatically reconnects just because it sees 1012.

Close codes do not trigger automatic retries in browsers. Client applications must implement `close` event handling and decide when to reconnect. Never pass `1006` to `Session.close()`: this code is **reserved to describe abnormal closure**, not a valid code to transmit.

## 6. WebSocket API lifecycle on Tomcat

When implementing endpoints with the Jakarta WebSocket API:

~~~java
import jakarta.websocket.OnClose;
import jakarta.websocket.OnError;
import jakarta.websocket.OnMessage;
import jakarta.websocket.OnOpen;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;

@ServerEndpoint("/ws/updates")
public class UpdatesEndpoint {

    @OnOpen
    public void onOpen(Session session) {
        // A WebSocket connection is established.
    }

    @OnMessage
    public void onMessage(String message, Session session) {
        // Process message per application contract.
    }

    @OnClose
    public void onClose(Session session, jakarta.websocket.CloseReason reason) {
        // Clean up connection state.
    }

    @OnError
    public void onError(Session session, Throwable error) {
        // Record error per policy without exposing sensitive data.
    }
}
~~~

The callbacks have distinct meanings:

- `@OnOpen`: when the connection opens, register the connection with the application's tracker.
- `@OnMessage`: on message arrival; enforce authorization and traffic acceptance policies.
- `@OnClose`: when the container reports connection closure, clean up resources.
- `@OnError`: error handling; **never assume every error means the session has closed**.

WebSocket `Session` represents a WebSocket connection; it is **not** the same object as Servlet `HttpSession`. Do not try storing live sockets in HttpSession expecting Tomcat to serialize and restore them after restarts.

The `jakarta.websocket.*` examples apply to Tomcat's Jakarta line (Tomcat 10+); if using Tomcat 9 and Java EE-generation WebSocket API, the package is `javax.websocket.*`. Choose the matching API branch and avoid bundling WebSocket implementations that conflict with the container.

## 7. Does `@OnClose` always run during redeploy?

There is no reliable guarantee for **every form of process termination**.

During a normal close, the container can fire `@OnClose` so the application cleans up. However, when a process is force-killed, crashes, or the network drops abnormally, the surviving peer may detect it only via timeout or I/O error. Java callbacks cannot run inside a dead JVM.

Even during normal shutdown:

1. The framework/Context may start stopping before business code receives a drain notice.
2. Some connections may currently be running callbacks or sending messages.
3. Reverse proxies may sever connections due to timeouts or network errors.
4. Service manager shutdown budgets may expire before all connections close cleanly.
5. Lifecycle ordering among the WebSocket container, listeners, and application resources can affect the ability to send close frames.

Therefore, treat `@OnClose` as a **best-effort cleanup point**, not a hook replacing durable state handling. For critical business operations, persist changes to durable storage before considering a message processed, never waiting until `@OnClose` to “commit” everything.

## 8. Controlled shutdown sequence

Ideal flow when taking down a node serving WebSockets:

~~~text
RUNNING
   |
   | 1. Begin intentional drain
   v
DRAINING
   | 2. Readiness = NOT_READY
   | 3. Stop receiving new connections from proxy/load balancer
   | 4. Reject or immediately close straggler upgrades
   | 5. Send Close(1001, "Server maintenance") to open connections
   |
   | 6. Wait a bounded window for close handshakes / in-flight work
   v
STOPPING
   | 7. Tomcat stops Context / Connector / JVM
   v
STOPPED
~~~

**Ordering matters:** if you wait until the Container has already torn down endpoints before sending Close frames, the application may no longer have a chance to close gracefully. Signal draining earlier than the actual shutdown command.

“Wait for all WebSockets to end naturally” is rarely feasible; a connection can stay active for hours. Always enforce a **finite grace period** and define clearly that lingering connections are force-closed afterward, while clients handle recovery.

In multi-node systems, update nodes sequentially and verify remaining nodes have capacity for client reconnect bursts. Marking the entire cluster NOT_READY simultaneously creates a full outage.

## 9. Rejecting new connections while draining

Readiness returning false instructs the load balancer to stop sending new requests, yet this change **does not take effect instantaneously** across every proxy. WebSocket Upgrade requests can still reach a draining node because:

- Health checks run periodically and require consecutive failures.
- Proxies/service discovery have not yet updated backend pools.
- A client connects directly via node IP.
- A request already entered the TCP accept queue before draining began.

Hence the application needs an **admission gate** for new WebSockets. Prior to upgrade, an HTTP gateway or suitable filter layer can return `503 Service Unavailable` (if the stack and execution order allow). Once the WebSocket handshake completes, `@OnOpen` can observe the draining state and proactively send a close frame.

Do not claim `@OnOpen` can turn an already-upgraded response into HTTP 503: by the time that callback executes, the protocol has already switched to WebSocket. In that case, sending an appropriate close code is the WebSocket-layer solution.

Test both scenarios separately: an upgrade **before** draining starts and an upgrade arriving **after** draining begins.

## 10. Tracking open connections in a thread-safe way

To close all connections proactively, the application must know which `jakarta.websocket.Session` instances remain active. A web-application-scoped registry can use `ConcurrentHashMap.newKeySet()` and an atomic flag.

Example `WebSocketConnections` class in `WEB-INF/classes`:

~~~java
package com.example.ws;

import jakarta.websocket.CloseReason;
import jakarta.websocket.Session;
import java.io.IOException;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;

public final class WebSocketConnections {
    private static final Set<Session> ACTIVE = ConcurrentHashMap.newKeySet();
    private static final AtomicBoolean ACCEPTING = new AtomicBoolean(false);

    private WebSocketConnections() {}

    public static void start() {
        ACCEPTING.set(true);
    }

    public static boolean isAccepting() {
        return ACCEPTING.get();
    }

    public static boolean register(Session session) {
        if (!ACCEPTING.get()) {
            return false;
        }

        ACTIVE.add(session);

        // Double-check to prevent race between register and beginDrain.
        if (!ACCEPTING.get()) {
            ACTIVE.remove(session);
            return false;
        }
        return true;
    }

    public static void unregister(Session session) {
        ACTIVE.remove(session);
    }

    public static int activeCount() {
        return ACTIVE.size();
    }

    public static void beginDrain() {
        ACCEPTING.set(false);

        CloseReason reason = new CloseReason(
            CloseReason.CloseCodes.GOING_AWAY, "Server maintenance");

        for (Session session : ACTIVE) {
            if (!session.isOpen()) {
                continue;
            }
            try {
                session.close(reason);
            } catch (IOException ignored) {
                // In real systems: record controlled error metrics/logs.
                // Never print session IDs or sensitive data.
            }
        }
    }

    public static void closeGoingAway(Session session) {
        if (!session.isOpen()) {
            return;
        }
        try {
            session.close(new CloseReason(
                CloseReason.CloseCodes.GOING_AWAY, "Server maintenance"));
        } catch (IOException ignored) {
            // Best-effort close path.
        }
    }
}
~~~

Notes:

- `ConcurrentHashMap.newKeySet()` safely supports concurrent adds/removes from multiple callbacks.
- `ACCEPTING` expresses permission for new connections; **it does not by itself prove application dependencies are ready**.
- Rechecking the flag after adding to the registry resolves a common race condition.
- `Session.close()` can fail; calling it does not guarantee the peer received the close frame.
- This registry lives in **the web application's classloader**, is not shared across Tomcat nodes, and does not survive restarts.
- In production, add metrics/logs for close failures, drain duration, remaining connections, and avoid storing socket references inside static classes of Tomcat's common library.

This is an educational sample illustrating draining mechanics. A large-scale implementation also needs time budgets, handling of in-flight callbacks, and concurrency bounds on simultaneous closes to prevent stalls.

## 11. Registering and unregistering connections in `@ServerEndpoint`

Endpoints can integrate with the registry as follows:

~~~java
package com.example.ws;

import jakarta.websocket.CloseReason;
import jakarta.websocket.OnClose;
import jakarta.websocket.OnError;
import jakarta.websocket.OnMessage;
import jakarta.websocket.OnOpen;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;

@ServerEndpoint("/ws/updates")
public class UpdatesEndpoint {

    @OnOpen
    public void onOpen(Session session) {
        if (!WebSocketConnections.register(session)) {
            WebSocketConnections.closeGoingAway(session);
        }
    }

    @OnMessage
    public void onMessage(String payload, Session session) {
        if (!WebSocketConnections.isAccepting()) {
            WebSocketConnections.closeGoingAway(session);
            return;
        }

        // Process message per business contract.
        // Durable data must be persisted and ACKed separately.
    }

    @OnClose
    public void onClose(Session session, CloseReason reason) {
        WebSocketConnections.unregister(session);
    }

    @OnError
    public void onError(Session session, Throwable cause) {
        // Do not assume @OnError guarantees @OnClose.
        // Track error; clean up when connection is actually closed.
        if (session != null && !session.isOpen()) {
            WebSocketConnections.unregister(session);
        }
    }
}
~~~

Once draining starts, `@OnMessage` accepts no new business work. However, requests/callbacks **already started earlier** may still be executing. They require completion or cancellation within a time budget, not just reading an `AtomicBoolean`.

The example also lacks authentication/authorization, payload validation, message size limits, or subscription logic: those layers must be added before production use. Never echo, broadcast, or persist untrusted data without checking access rights.

## 12. Integrating with `ServletContextListener`

A `ServletContextListener` can initialize the flag and perform best-effort cleanup when Context stops:

~~~java
package com.example.ws;

import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

@WebListener
public class WebSocketLifecycle implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        WebSocketConnections.start();
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        WebSocketConnections.beginDrain();
    }
}
~~~

The benefit is tying the registry to the application lifecycle and having a fallback cleanup when Context stops. However, **relying solely on `contextDestroyed()` is insufficient for graceful draining**: by the time it runs, the container may have already started closing some WebSockets, proxies may have dropped connections, and no time budget remains to wait for close handshakes.

For controlled deployments, trigger `beginDrain()` **earlier** via a protected internal mechanism (orchestrator, lifecycle controller, or strictly restricted admin API). The listener serves purely as a backstop.

If exposing an API like `POST /internal/drain`, restrict it to internal networks, enforce authentication/authorization, apply CSRF policies matching the caller model, and audit calls. Never allow Internet clients to trigger node-wide draining.

## 13. Race condition: draining and opening a connection simultaneously

Consider two threads:

~~~text
Thread A: @OnOpen                     Thread B: beginDrain()
  checks ACCEPTING == true              |
  |                                     |
  |                                     ACCEPTING = false
  ACTIVE.add(session)                   |
  checks ACCEPTING a second time        |
  -> false, reject & close              iterates ACTIVE and closes
~~~

If you check the flag **only once before adding**, a session can be added right after the drain thread finishes iterating, remaining open as the whole Context prepares to stop. Rechecking after adding closes that common race.

Still, complete termination also involves:

- Running `@OnMessage` callbacks.
- Asynchronous sends sitting in queues.
- Sessions that received close yet haven't finished the handshake.
- Per-user/channel resources being cleaned up.
- Stop signals arriving multiple times from orchestrator and Context listener.

`beginDrain()` should be **idempotent**: calling it twice causes no harmful side effects. Setting `ACCEPTING=false` and repeating closes with `isOpen` checks forms the foundation, while high-load systems also need clean handling for in-flight sends, queues, and resource cleanup.

Never wait indefinitely in a `while(activeCount() != 0)` loop inside a lifecycle callback. Enforce a deadline so the service manager can finish stopping.

## 14. Readiness and drain must stay synchronized

A health endpoint can reflect admission state, for example:

~~~java
package com.example.ws;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/internal/health/ready")
public class ReadinessServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {

        response.setHeader("Cache-Control", "no-store");
        response.setContentType("text/plain; charset=UTF-8");

        boolean ready = WebSocketConnections.isAccepting();
        response.setStatus(ready
            ? HttpServletResponse.SC_OK
            : HttpServletResponse.SC_SERVICE_UNAVAILABLE);
        response.getWriter().write(ready ? "READY" : "NOT_READY");
    }
}
~~~

In this example, READY only reflects whether **the app permits new WebSocket connections**. In production, combine it with bootstrap status and critical dependencies. Never let the listener set `ACCEPTING=true` too early and return READY before required databases or message brokers have initialized.

A sound deployment sequence:

1. New node starts up, initial readiness NOT_READY.
2. Application initialization finishes, enables admission, and flips readiness to READY.
3. Old node begins draining, flipping readiness to NOT_READY **before** stopping.
4. Proxy stops sending new connections to the old node after propagation delay.
5. Old node proactively closes WebSockets, waits boundedly, then stops.

Do not confuse liveness with readiness. While draining, the JVM remains healthy so liveness should succeed; never let the orchestrator restart a node merely because readiness intentionally flipped false.

## 15. Is a WebSocket close frame a “server will return” notice?

A close code `1001` or `1012` tells the client the connection ended, yet makes no guarantees about:

- When the instance or cluster will serve again.
- Whether the client will reconnect to the same old node.
- Whether server-side sessions or subscription state survive.
- Whether in-flight messages were processed successfully.
- Whether the client automatically applies exponential backoff.

To improve user experience, the application can send a **business-layer message** such as `{"type":"server_draining"}` before closing. Still, that message has no delivery guarantee without acknowledgement and risks sitting behind a send queue.

For reliable data, use an application protocol with message IDs, sequences, and ACKs; drain notices merely hint clients to reconnect early rather than replacing durable persistence.

Never put internal server IPs, node secrets, access tokens, or implementation details inside close reasons. Data sent to browsers must be treated as publicly visible to users.

## 16. Message sending and backpressure during shutdown

A WebSocket server may still be streaming data when it receives a drain signal:

~~~text
Producer -> outbound queue -> WebSocket Session -> Proxy -> Client
                       ^
                       |
                beginDrain()
~~~

Merely calling `Session.close()` without handling queues can drop messages, trigger sends after close started, or throw exceptions. Appropriate policy depends on data semantics:

- **Non-critical notifications:** can be dropped during drain; clients pull a fresh snapshot after reconnect.
- **At-least-once events:** persist to a durable queue/log first, with IDs/ACKs and replay.
- **Transactional commands:** require transactions/idempotency; never treat WebSocket send-complete as business commit proof.
- **High-rate streams:** stop producers, bound queues, close streams within deadline, and count dropped messages.

WebSocket BasicRemote/AsyncRemote have different send models; asynchronous sends have their own callbacks/timeouts. Never assume enqueuing a send means the peer received the message. Closing connections concurrently with active sends also requires serialization/concurrency management per your chosen API.

Under overload, do not wait on queues indefinitely or spawn unbounded threads to close tens of thousands of sockets. Close in batches and measure elapsed time if needed, keeping the shutdown deadline firm.

## 17. Timeouts, ping/pong, and “orphaned” connections

Networks can drop without one side knowing, especially across NAT, firewalls, or proxies. Without detection, registries can retain stale connections considered open far too long.

Relevant timeout layers:

| Mechanism | Purpose | Notes |
|---|---|---|
| WebSocket idle timeout | Closes inactive connections per container policy | Verify semantics and configured values |
| WebSocket Ping/Pong | Detects peer responsiveness and keeps connections alive through suitable proxies | Pair with application-layer timeouts/heartbeats |
| Proxy read/idle timeout | Bounds quiet intervals between proxy and backend | Can close WebSockets before the server does |
| TCP keepalive | Checks TCP connection health at the OS level | Usually too slow/coarse for app SLOs |
| Application heartbeat | Confirms client/subscription remains meaningful | Must not run heavy queries |

Jakarta WebSocket API has `Session.setMaxIdleTimeout(long)` in milliseconds:

~~~java
@OnOpen
public void onOpen(Session session) {
    session.setMaxIdleTimeout(15 * 60 * 1000L);
}
~~~

This standalone snippet illustrates the API only; in a real endpoint it must be **combined** with registry registration and drain checks shown above, rather than replacing the full `@OnOpen` callback with a second callback.

The 15-minute timeout is illustrative. If the application has intentional long quiet periods, tune heartbeats and timeouts. Never disable timeouts to infinity just to hide broken client reconnect logic.

At shutdown, never wait for idle timeouts to expire every connection; proactively close within a deadline.

## 18. Clients must reconnect in a controlled manner

The browser WebSocket API emits a `close` event, yet **does not automatically reconnect**. Frontend applications must maintain a connection state machine:

~~~text
DISCONNECTED
      |
      | connect
      v
CONNECTING --success--> CONNECTED
      |                       |
      | timeout/error         | close / network error
      v                       v
WAIT_BACKOFF <----------- DISCONNECTED
      |
      | retry with backoff + jitter
      v
CONNECTING
~~~

Requirements:

1. Enforce timeouts/guards on every connect attempt; never loop continuously.
2. Use exponential backoff with jitter so thousands of clients do not reconnect in lockstep.
3. Cap maximum backoff; optionally cap total retry attempts per app needs.
4. Stop reconnecting when the user logs out, navigates away, or the app no longer needs the connection.
5. Refresh authentication tokens/cookies per policy; never reuse expired tokens indefinitely.
6. After reconnecting, resubscribe and resynchronize required state.
7. If a user opens multiple tabs, consider total WebSocket connections per user.

In production with tens of thousands of clients, a single node restart can drop many connections simultaneously. If every client reconnects instantly, a **reconnect storm** can overwhelm fresh nodes even when CPU was previously idle.

## 19. JavaScript reconnect example with backoff and jitter

Simple frontend pattern; for readability, this example omits token refresh, subscriptions, or UI notices:

~~~javascript
const url = "wss://shop.example.com/shop/ws/updates";
let socket = null;
let stopped = false;
let retry = 0;
let retryTimer = null;

function connect() {
    if (stopped) return;

    socket = new WebSocket(url);

    socket.onopen = () => {
        retry = 0;
        console.info("WebSocket connected");
        // Send subscribe/cursor recovery request if needed.
    };

    socket.onmessage = (event) => {
        // Validate schema, sequence, and classify message.
        console.info("WebSocket event received");
    };

    socket.onclose = (event) => {
        if (stopped) return;

        // Do not automatically retry all policy-violation closures.
        if (event.code === 1008) {
            console.warn("Policy violation; user action required");
            return;
        }

        const base = Math.min(30000, 1000 * (2 ** Math.min(retry++, 5)));
        const delay = Math.floor(Math.random() * base);
        retryTimer = setTimeout(connect, delay);
    };

    socket.onerror = () => {
        // Browsers normally omit full network failure details.
        // onclose coordinates retries to avoid scheduling twice.
    };
}

function stop() {
    stopped = true;
    clearTimeout(retryTimer);

    if (socket &&
        (socket.readyState === WebSocket.OPEN ||
         socket.readyState === WebSocket.CONNECTING)) {
        // close() during CONNECTING may behave differently across browsers.
        socket.close(1000, "Client leaving");
    }
}

connect();
~~~

In a real frontend:

- Never print `event.data` or sensitive cookies/tokens into logs.
- Guarantee only one reconnect timer exists; prevent racing events from spawning two WebSockets.
- Maintain offline/reconnecting UI state and cancel on component unmount.
- Codes `1001` or `1012` can reconnect per policy, yet never retry infinitely on authentication/authorization failures.
- If a tab is hidden or the device is offline, defer retries.
- Verify sending readiness before calling `socket.send()`, never assuming `readyState` stays `OPEN`.

The example uses simple random backoff to desynchronize clients. High-scale systems may add total retry duration caps, different jitter strategies, server-provided backoff hints, and circuit breakers.

## 20. Reconnecting does not mean message recovery

WebSocket transport does not store messages lost while the socket was down. If the server sends event `#104` while the client dropped offline after `#103`, reconnecting successfully **does not magically make event #104 reappear**.

A business protocol should support:

~~~json
{
  "type": "event",
  "stream": "orders",
  "sequence": 104,
  "eventId": "evt-104",
  "payload": {
    "orderId": "order-42",
    "status": "READY"
  }
}
~~~

The client tracks the last processed sequence/event ID and requests resume:

~~~json
{
  "type": "subscribe",
  "stream": "orders",
  "afterSequence": 103
}
~~~

The server reads a durable event log or snapshot from an authoritative store and replays missing events. If retention has expired, the server can instruct the client to fetch a new snapshot and continue from the new cursor.

Principles:

- Sequences must have a well-defined scope (per stream, partition, user, or aggregate).
- Deduplicate replayed events to prevent double processing.
- Return data only after authenticating/checking subscription permissions.
- Use idempotency for operations with side effects.
- Never treat the number of `sendText` calls as the number of client-processed messages.

Specifically, sending close frame 1001 does not guarantee immediately preceding outbound messages reached the client. Durability belongs in the application protocol/data store, not the transport close procedure.

## 21. `HttpSession` and WebSocket Session after redeploy

Distinguish these two states:

| State type | Belongs to | Across redeploy/restart |
|---|---|---|
| `jakarta.websocket.Session` | Open WebSocket connection | Connection cannot be “moved” intact to another JVM |
| `jakarta.servlet.http.HttpSession` | Session managed by Servlet container | May be persisted/restored when Manager supports it |
| Subscription list in heap | Application/endpoint/service | Lost when classloader/process unloads without a store |
| Cursor/sequence in durable store | Database/message broker/event store | Readable after restart if store persists and schema is compatible |
| `JSESSIONID` cookie | Client | May still exist, yet does not recreate the old WebSocket |

With WebSocket, the browser must **establish a new connection** after a restart. Even if Tomcat restores `HttpSession`, the old socket cannot resume from its prior TCP sequence.

To preserve room lists or subscriptions, clients must resubscribe or the server must reload permissions/subscriptions from a store after the new handshake. Re-check authorization; never treat old routes/cookies as unconditional proof for every subscription.

Tomcat 9 uses `javax.websocket`/`javax.servlet` APIs, while Tomcat Jakarta uses the `jakarta.*` namespace. Class/serialization compatibility when upgrading a WAR is also separate from reconnects.

## 22. Load balancers and upgraded connections

After the WebSocket handshake, a connection is typically held by the proxy to **one backend** until closed. You cannot move an open WebSocket connection to another backend simply by changing load-balancing algorithms.

~~~text
Browser ---- WebSocket #1 ----> Proxy ----> Tomcat A
                                      |
             Node A removed from pool |
                                      v
                        Existing socket may remain,
                        or proxy may disconnect it,
                        depending on infrastructure.
~~~

Health checks can stop routing new connections to A, yet **do not necessarily** sever existing WebSocket connections immediately. Some load balancers have connection-draining/termination timeouts; some proxies handle stopped upstreams in product-specific ways.

Thus two parts are required:

1. **Routing drain:** stop sending new connections.
2. **Connection drain:** application or proxy proactively ends upgraded connections within a finite budget.

Doing only step 1 lets rolling deployments wait forever on old connections. Doing only step 2 risks sending reconnecting clients straight back to the shutting-down node. Both steps must work together.

## 23. Sticky sessions cannot migrate an open WebSocket

`jvmRoute` and sticky sessions route **new** HTTP/WebSocket handshakes or subsequent HTTP requests to a preferred backend. They do not “migrate” an already-upgraded TCP connection.

Example:

- Connection `WS#1` is open on Tomcat A.
- Tomcat A starts draining and sends close 1001.
- Browser reconnects, creating `WS#2`.
- Proxy picks a new backend (maybe B); if affinity cookies/routes still point to A, failover policies must override.
- Tomcat B must restore identity, subscriptions, and event cursors from appropriate sources.

If state lived only in A's heap, B cannot know all old subscriptions. Systems expecting lossless reconnects must design state sharing or require clients to resend subscriptions/sequences.

In autoscaling, route IDs must not depend permanently on a vanished Pod. Never let client retries stay pinned to a non-READY node because of stale affinity cookies.

## 24. Tomcat WAR redeploy and classloaders

When a WAR is redeployed, Tomcat stops the old Context and creates a new lifecycle for the updated version. WebSocket endpoints, listeners, and static registries belonging to the old application classloader can no longer continue serving connections.

Key precautions:

- Never expect WebSocket connections to survive a Context classloader reload.
- Never store `jakarta.websocket.Session` references in singletons/JARs in `$CATALINA_BASE/lib` that outlive the webapp; this causes **classloader leaks**.
- Never let custom threads, scheduled executors, or application timers keep running once Context stops.
- Close publishers/subscribers, message broker listeners, and related resources during drain.
- Inspect Tomcat logs for thread leaks, classloader retention, endpoint close errors, and unstopped workers.

Enabling `autoDeploy=true` can cause replacing a WAR on disk to trigger a redeploy while Tomcat is running. Without prior WebSocket draining, connections are severed abruptly. For apps with many long-lived connections, use controlled rollout pipelines instead of copying WARs directly into `appBase` under live traffic.

Even editing a JSP or resource and triggering a Context reload affects WebSockets; never assume reloads preserve old WebSocket connections.

## 25. Closing connections in Kubernetes

For Tomcat running in Pods, shutdown typically involves endpoint removal, `preStop`, SIGTERM, and `terminationGracePeriodSeconds`. Events do not guarantee all edge/load-balancer systems update instantaneously.

Desired sequence:

~~~text
Deployment controller requests Pod termination
              |
              v
Pod no longer eligible for new routing
              |
              v
preStop / application drain signal
              |
              +-- readiness NOT_READY
              +-- stop new WebSocket admissions
              +-- Close(1001) existing connections
              +-- short bounded drain wait
              |
              v
SIGTERM and Tomcat graceful stop
              |
              v
Grace period expires -> forced termination if not finished
~~~

Kubernetes enforces specific rules on lifecycle hook timing and TERM signals: the grace budget begins around when Pod termination starts, **including `preStop` execution time**. Therefore, do not add `preStop` duration and grace period as two independent budgets.

Example config fragment (script assumed provided and secured by the project):

~~~yaml
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: tomcat
      image: registry.example.com/shop-tomcat:approved-version
      lifecycle:
        preStop:
          exec:
            command:
              - /bin/sh
              - -c
              - /opt/app/bin/start-drain-and-wait.sh
~~~

The `start-drain-and-wait.sh` script is a **placeholder**, not supplied in this lesson; to run in practice, it must exist in the image, be executable, invoke an authenticated internal drain mechanism, and wait up to a deadline. Never expose a public HTTP drain endpoint just so the script can call it easily.

45 seconds is illustrative; measure real proxy propagation, connection count, close overhead, and JVM stop duration to pick your budget. Multi-hour WebSockets cannot be preserved indefinitely simply by setting a huge `terminationGracePeriodSeconds`.

## 26. Docker, systemd, and service managers

On VMs/service managers, maintenance can follow this flow:

1. Mark the node DRAINING via orchestrator or a protected internal operations channel.
2. Wait for proxy/LB to stop routing new connections.
3. Proactively close WebSockets within a bounded window.
4. Send normal stop command to Tomcat.
5. Wait for logs confirming Context and process shutdown.
6. If past deadline, the service manager may force-kill per policy.

With systemd, `TimeoutStopSec` governs how long the service gets to stop. With Docker, `docker stop` or the container runtime has a timeout before sending SIGKILL. Align these settings with drain duration; **raising a service manager timeout does not automatically add WebSocket close logic**.

In Windows services, container runtimes, or cloud orchestrators, signal names/stop hooks may differ; the principle remains **drain first, stop process second**.

If a rollout mechanism cannot send drain notices before shutdown, safe client reconnection is mandatory since connections can end abnormally.

## 27. Reverse proxies must be configured for WebSocket

An HTTP/1.1 reverse proxy must forward Upgrade/Connection headers properly and keep upstream connections alive long enough. Nginx example **illustrating structure**:

~~~nginx
# Placed in http context.
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream tomcat_ws {
    server 10.20.10.11:8080;
    server 10.20.10.12:8080;
}

server {
    listen 443 ssl;
    server_name shop.example.com;

    # TLS certificates and policies are managed separately.

    location /shop/ws/ {
        proxy_pass http://tomcat_ws;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;
        proxy_read_timeout 3600s;
    }
}
~~~

This is not yet a complete production configuration. Add TLS, backend network isolation, trusted forwarded headers, authentication, limits, timeouts, logging, and draining strategy. `proxy_read_timeout 3600s` is illustrative; align it with heartbeats and application requirements.

If the reverse proxy's idle timeout is shorter than WebSocket quiet periods, connections drop like random errors. Use ping/pong or application heartbeats within sensible bounds instead of setting infinite timeouts.

During rolling restarts of the proxy itself, also account for **client–proxy connections**. Tomcat may be healthy while WebSockets still drop if proxy instances upgrade, load balancers rotate, or TLS connections reset.

## 28. Multi-node rollout workflow

Example three-node Tomcat cluster A/B/C:

~~~text
START:   A READY, B READY, C READY

Drain A:
         A NOT_READY, B READY, C READY
         Close existing WebSockets on A
         Clients reconnect to B/C
         Deploy new WAR on A

Verify A:
         A READY with new version
         Confirm handshake, subscription and event replay

Continue:
         Drain B -> deploy B -> verify
         Drain C -> deploy C -> verify
~~~

Before rolling out:

- Ensure remaining nodes have headroom for the **reconnect burst**.
- Verify old and new clients are compatible with message schemas and authentication.
- While old and new versions coexist, never introduce breaking protocol format changes abruptly.
- Canary with a small group of connections first.
- Set thresholds/guards preventing all nodes from flipping NOT_READY at once.
- Maintain artifact rollback and event-schema compatibility plans.

In blue/green deployments, do not switch only HTTP request routing; define how open WebSocket connections in the old environment are drained, how clients transition to the new environment, and how event cursors stay synchronized.

For applications unable to tolerate even a few seconds of reconnect, direct WebSockets on each app node may not fit; consider a dedicated real-time gateway/streaming tier with an independent lifecycle and shared state.

## 29. Observing connection closure: metrics and logs

Useful indicators:

| Signal | Operational question |
|---|---|
| Active WebSocket connections per node | How many connections remain when stopping begins? |
| WebSocket opens/closes over time | Is there a disconnect/reconnect burst after deploy? |
| Observed close codes | How many 1000/1001/1011/1006 events occurred? |
| Clean close vs abnormal close | Did clients receive valid close handshakes? |
| New upgrade attempts during drain | Is LB/proxy still sending connections to the old node? |
| Drain duration and remaining sessions | Was the deadline sufficient, or which connections got stuck? |
| Outbound queue depth, send timeouts | Did backpressure slow shutdown? |
| Reconnect attempts and latency | Are clients causing a reconnect storm? |
| Replay gap/missed event count | Did state sync properly after reconnect? |
| Proxy 502/503, upstream resets | Did the failure happen at proxy or Tomcat? |

Code `1006` reported by clients indicates abnormal closure; it is not a close frame sent by Tomcat. Thus a metric labeled “server sent 1006” reflects a measurement misunderstanding.

Logs should include timestamp, node ID, deployment version, independent connection correlation ID, and close category, **never raw JSESSIONIDs or tokens**. Bound metric label cardinality; never use per-user/per-socket IDs as Prometheus labels.

Beyond app logs, inspect proxy logs, Catalina logs, JVM/GC, CPU, and orchestrator events. If clients drop due to load balancer idle timeouts, reading Tomcat endpoint logs alone may miss the root cause.

## 30. Lab exercise: testing WebSocket draining

**Objective:** verify a Tomcat node stops accepting new connections and closes existing ones with the right close code before redeploying, inside an authorized staging environment.

### Preparation

1. Build a WAR with `@ServerEndpoint("/ws/updates")`, the registry, and listener from the examples above.
2. Provide an internal orchestrator trigger calling `WebSocketConnections.beginDrain()`, never exposed to the public Internet.
3. Expose a readiness endpoint returning 503 while draining.
4. Deploy the same WAR onto at least two Tomcat nodes behind a proxy if testing failover.
5. Prepare a WebSocket client displaying close code, `wasClean`, and reconnect timing.
6. If testing sessions, use only synthetic accounts and test data.

### Normal checks

- Connect WebSocket; confirm `@OnOpen` increments active count.
- Send a valid message; confirm server handles it per contract.
- Client initiates close 1000; verify `@OnClose` and active count returning to baseline.
- Verify readiness returns 200 after bootstrap while accepting new connections.

### Drain checks

1. Open several WebSocket connections and keep them active.
2. Trigger the internal `beginDrain` signal.
3. Confirm readiness switches to 503 and no new meaningful connections are admitted.
4. Check client-side close codes; expect 1001 when close frames reach clients.
5. Watch active count fall; network-faulted connections may observe 1006 client-side.
6. Let clients reconnect to the other node; verify auth/subscriptions/cursors restore.
7. After the grace period, stop/redeploy Context and confirm zero thread/classloader leaks.
8. Start the new version, enable readiness READY, and test WebSocket handshakes.
9. Repeat with the proxy cutting early to inspect abnormal-close handling.

### Abnormal scenario checks

- Force-kill one node in the lab: clients must detect disconnect and retry; **never expect `@OnClose` or close 1001 to be sent**.
- Shut down the proxy holding upgraded connections: verify clients reconnect with backoff.
- Simulate a very slow-reading client: check outbound buffers and shutdown timeouts.
- Open a connection right as `ACCEPTING` flips from true to false: test the race.
- Drain two nodes simultaneously to observe backend starvation and reconnect storms.
- Deploy a WAR with a different message schema: test migration/compatibility.

Never use production users or real traffic to induce node failures. Kill/crash tests belong strictly in controlled staging.

## 31. Troubleshooting table

| Symptom | Possible cause | How to investigate |
|---|---|---|
| Client sees close 1006 after deploy | Process killed, proxy reset, network drop, missed close handshake | Check stop timestamps, grace periods, proxy logs |
| `@OnClose` did not run on JVM crash | Callback had no chance to execute | Never depend on callbacks for durable data |
| WebSockets still connect to DRAINING node | Slow readiness propagation or client bypassing proxy | Check LB health, routing, admission gate |
| Client reconnects back to stopping node | Sticky route/cookie still points to old node | Check affinity failover policy |
| HTTP session survived yet WebSocket dropped | Different session types; old TCP connection cannot revive | Open new connection and restore subscriptions |
| Messages lost after reconnect | Missing cursor/replay or events not durably persisted | Implement ACKs, sequences, and durable logs |
| Post-restart client flood spikes CPU | Retries lack backoff or jitter | Add backoff, capacity, and retry limits |
| Pod killed before closing connections | Insufficient preStop/grace deadline or hook failed to run | Inspect lifecycle events and drain timings |
| Nginx returns 502/504 or WebSocket drops | Upstream timeout, bad proxy config, or stopped backend | Check Upgrade headers, idle/read timeouts, proxy errors |
| `Close()` throws `IOException` | Broken connection, race, or lost peer | Log errors cleanly, clean up, never wait forever |
| Active registry never returns to 0 | Missing unregister, stuck callbacks, unclosed sessions | Audit `@OnClose`, timeouts, memory retention |
| Thread leak after WAR redeploy | Scheduler/producer holding old endpoint/classloader | Cancel executors, subscriptions, static refs; check Catalina warnings |
| Readiness 200 yet upgrades close immediately | Bootstrap/dependencies unsynchronized with gate | Check state machine and probe/endpoint race |
| WebSocket 101 succeeds then closes immediately | `@OnOpen` rejected due to DRAINING, auth, or policy | Inspect application close code and reason |
| Some older clients fail to reconnect | Missing retry logic or expired tokens/sessions | Test exact client versions and credential refresh |
| Metrics record “server sent 1006” | Misunderstood reserved close code | Fix distinction between sent codes and observed abnormal closes |

**Investigation order:** deployment timeline → Pod/service stop → proxy/upstream connection → HTTP upgrade → Tomcat endpoint → registry/drain flag → close reason → client reconnect → event replay. Never blame Tomcat for every 1006; it simply indicates connection loss without a valid close handshake.

## 32. Security policy during reconnect and shutdown

A WebSocket connection carries identity and access rights per system authentication. After a close/reconnect, never skip identity verification simply because the client was connected prior to deployment.

Requirements:

- New handshakes must authenticate requests per policy and check channel permissions.
- Re-subscribes must re-verify permissions on specific channels/rooms.
- Never log URLs containing sensitive tokens or `JSESSIONID` cookies.
- Use `wss://` over the Internet, configure TLS, and verify certificates client-side.
- Enforce `Origin` checks for browser WebSockets and matching CORS policies on HTTP endpoints; **HTTP CORS does not automatically protect WebSocket handshakes**.
- Bound message sizes, send rates, connections/user, and memory resources.
- Never expose drain/restart endpoints publicly, even if triggered by GET.
- For revoked credentials, disconnect affected sessions per IAM policy rather than keeping old connections alive indefinitely.

If connections drop during deployment, clients must not infinitely hammer auth backends with expired tokens. Route users back into authorized login/token-refresh flows on authentication failures.

Distinguish maintenance disconnects from policy-violation disconnects; never automatically reconnect to an endpoint that deliberately rejected access for authorization reasons.

## 33. Pre-, mid-, and post-rollout checklist

**Before rollout**

- Inventory WebSocket connection counts per node and typical lifespans.
- Identify Session Manager, subscription state, and where replay data is stored.
- Design close codes and client reconnect behavior.
- Verify proxy Upgrade config, idle timeouts, sticky routing, health, and drain semantics.
- Provide a readiness endpoint reflecting admission capability for new connections.
- Provide an authenticated, non-public internal `beginDrain` trigger.
- Select grace period from measurements and prepare rollback/headroom capacity.

**During drain and deploy**

- Flip node to NOT_READY before starting stop.
- Stop accepting new connections at both proxy and application admission gate.
- Send close 1001 to existing WebSockets while the network is alive.
- Wait boundedly for closing connections and in-flight work.
- Stop producers/subscriptions/schedulers; prevent classloader leaks.
- Stop/redeploy Tomcat Context via pipeline rather than copying WARs without drain.
- Shift clients reconnecting across remaining READY nodes using backoff/jitter.

**After rollout**

- Confirm new node is READY and WebSocket handshakes succeed.
- Confirm clients resubscribe and synchronize event cursors.
- Monitor abnormal closes, reconnect rates, proxy errors, and missed events.
- Check active session counts, thread/memory leaks, and leftover resources.
- Correlate deployment version, node ID, and close metrics.
- Re-evaluate timeouts/grace periods if many clients dropped abnormally.
- Document scenarios where clean close cannot be guaranteed and recovery steps.

## 34. Conclusion

An open WebSocket connection **cannot survive intact across Context unloading, WAR redeploy, or Tomcat JVM shutdown**. Clean closure is conditional: the server must send close frames before endpoints unload, proxies must stop routing new connections, and clients must react within the time budget. Network faults, crashes, or force-kills can prevent close handshakes from completing.

The production solution is a coordinated pipeline: **readiness → admission drain → close 1001 → bounded wait → stop/redeploy**, paired with client reconnects using exponential backoff/jitter and business-layer replay/state recovery. Neither `@OnClose`, Tomcat Manager, nor merely raising shutdown timeouts replaces this architecture. Good operations mean **knowing how many connections each node holds, closing them safely within real bounds, and keeping user experience and data intact when clients must establish new connections**.
