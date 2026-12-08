# WebSocket, Server-Sent Events, and Bidirectional vs. Unidirectional Communication

A web application may need to update its UI immediately when the server has new data: an incoming message, an order status change, a completed background job, or another user editing a document. If the browser only sends HTTP requests when the user clicks a button, the server has no proactive channel to push new events. WebSocket and Server-Sent Events (SSE) address this need by maintaining a long-lived communication channel over HTTP and IP networks.

The two technologies differ in communication direction. **WebSocket supports bidirectional communication**: both the browser and the server can send messages at any time over the same connection. **SSE supports unidirectional communication from server to browser**: the server pushes events over an open HTTP response; if the browser needs to send commands, it issues a separate HTTP request. Picking the right model helps applications reduce latency, avoid constant polling requests, and manage connection resources appropriately.

## 1. Why are long-lived connections needed?

With standard HTTP request/response, the browser sends a request, the server returns a response, and that exchange ends. When continuous updates are needed, an application can choose among these approaches:

- **Polling:** the browser sends requests periodically, such as every few seconds. This is easy to implement but generates requests even when no new data exists, and latency depends on the polling interval.
- **Long polling:** the browser sends a request and the server holds it open until an event occurs or a timeout elapses. After receiving the response, the browser immediately opens a new request. This cuts empty responses while still creating many request/response cycles.
- **SSE:** the browser opens one HTTP request; the server keeps the response open and writes additional events as data arrives. Flow runs primarily from server to browser.
- **WebSocket:** both sides establish one connection and exchange messages in both directions over that connection.

For example, a screen monitoring data upload progress usually only needs the server to report completion percentage, making SSE a good fit. A chat app needs to send messages, typing indicators, and acknowledgments from both sides, making WebSocket usually a better fit.

## 2. WebSocket: one connection, bidirectional

WebSocket is a bidirectional message-exchange protocol over a long-lived connection. In the browser, the `WebSocket` API allows sending and receiving data asynchronously without opening a new HTTP request for each message.

### 2.1. Establishing a connection

Over HTTP/1.1, the browser starts with an HTTP request asking to upgrade the protocol (`Upgrade`). The request includes headers such as `Upgrade: websocket`, `Connection: Upgrade`, `Sec-WebSocket-Version`, and `Sec-WebSocket-Key`. If the server accepts, it returns `101 Switching Protocols` along with `Sec-WebSocket-Accept`; from there, both sides exchange WebSocket frames over the upgraded connection.

```text
Browser                             Server
    |                                 |
    |--- HTTP GET + Upgrade ---------->|
    |    Sec-WebSocket-Key             |
    |                                 |
    |<-- 101 Switching Protocols ------|
    |    Sec-WebSocket-Accept          |
    |                                 |
    |<==== WebSocket frames ==========>|
    |      bidirectional messages      |
```

This is the common handshake when using HTTP/1.1. WebSocket over HTTP/2 uses an extended CONNECT mechanism instead of HTTP/1.1 Upgrade; do not assume every WebSocket connection receives a `101` response in the exact same way.

Applications typically use `wss://` to encrypt the connection with TLS, analogous to HTTPS. `ws://` is unencrypted and suitable only for development or controlled networks. Browsers normally block mixed/insecure content when an HTTPS page attempts to open a `ws://` connection.

### 2.2. Frames and messages

WebSocket transmits data in frames. A single message may consist of one or more frames; payloads can be UTF-8 text or binary data. Control frames maintain and close the connection:

- **Ping/Pong:** checks whether the peer is still responsive. The Ping receiver must reply with Pong per the protocol.
- **Close:** initiates an orderly connection teardown. Close frames can carry a status code and reason.
- **Continuation:** joins fragments of a message split across multiple frames.

By protocol rule, client-sent frames must be masked; server-sent frames are unmasked. This is a protocol formatting and protection rule, not a content encryption mechanism. Protecting data in transit still requires `wss://`.

Common close codes:

| Code | Meaning |
|---|---|
| `1000` | Normal closure |
| `1001` | Endpoint going away, e.g., server shutting down |
| `1002` | Protocol error |
| `1003` | Unsupported received data type |
| `1007` | Invalid payload data |
| `1008` | Application policy violation |
| `1009` | Message too big |
| `1011` | Server encountered an internal error |

Codes such as `1005`, `1006`, and `1015` are reserved to represent local state; applications do not transmit them in Close frames.

### 2.3. Browser-side example

The following example opens a connection, sends a JSON message, and handles responses. In real applications, handle errors, validate data, and close the connection when the UI component is no longer active.

```javascript
const socket = new WebSocket(
  "wss://example.com/realtime",
  "system-foundations.v1"
);

socket.addEventListener("open", () => {
  socket.send(JSON.stringify({
    type: "subscribe",
    channel: "order-42"
  }));
});

socket.addEventListener("message", (event) => {
  const message = JSON.parse(event.data);
  console.log("New event:", message);
});

socket.addEventListener("error", (event) => {
  console.error("WebSocket error", event);
});

socket.addEventListener("close", (event) => {
  console.log("Connection closed:", event.code, event.reason);
});

// When the connection is no longer needed:
// socket.close(1000, "Session finished");
```

The constructor's second argument lists subprotocols supported by the client. The server picks one subprotocol during the handshake if agreed upon; this lets both sides align on message format or application protocol version.

The browser API does not expose a method to directly send control Ping frames. Servers can proactively send Pings to check clients; applications can also define application-layer heartbeat messages if custom health tracking is needed. Never mistake a heartbeat for confirmation that a business operation has been processed.

### 2.4. Node.js server example with the `ws` library

The snippet below illustrates a minimal WebSocket server. Install the `ws` package before running. The code limits payload size and accepts only JSON messages of type `echo` to highlight input validation.

```javascript
const { WebSocketServer, WebSocket } = require("ws");

const server = new WebSocketServer({
  port: 8081,
  maxPayload: 64 * 1024
});

server.on("connection", (socket) => {
  socket.on("message", (raw, isBinary) => {
    if (isBinary) {
      socket.close(1003, "Text only");
      return;
    }

    let message;
    try {
      message = JSON.parse(raw.toString());
    } catch {
      socket.close(1007, "Invalid JSON");
      return;
    }

    if (message.type !== "echo") {
      socket.close(1008, "Unsupported message type");
      return;
    }

    if (socket.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({
        type: "echo",
        data: message.data
      }));
    }
  });

  socket.on("error", (error) => {
    console.error("WebSocket error:", error);
  });
});

server.on("error", (error) => {
  console.error("Server error:", error);
});
```

This is a learning example. Production servers must check `Origin`, authenticate users during the handshake, authorize each action, and enforce rate limits. Never treat the mere fact that a client is connected as proof that every message it sends is authorized.

## 3. Server-Sent Events: event stream from the server

SSE is a mechanism for a server to send a text event stream to a browser over an HTTP response with content type `text/event-stream`. The browser opens the connection via `EventSource`; the server keeps the response open and writes events as data becomes available.

SSE flows in one direction: **server → browser**. When a user needs to send a command—such as marking a notification read or canceling a job—the browser issues a separate HTTP request such as `POST`.

### 3.1. Event format

Each event consists of field lines and ends with a blank line. Common fields include:

- `data:` carries the event payload. Multiple `data:` lines may appear; the client joins them with newline characters.
- `event:` names the event type. If omitted, the event defaults to `message`.
- `id:` sets an event identifier that the client sends back in the `Last-Event-ID` header upon reconnecting.
- `retry:` suggests the wait duration in milliseconds before the browser attempts to reconnect.
- Lines starting with `:` are comments; often used as heartbeats to keep the stream alive through proxies.

Example stream:

```text
retry: 3000

: keep-alive

id: 105
event: order-update
data: {"orderId":"42","status":"shipping"}

id: 106
event: order-update
data: {"orderId":"42","status":"delivered"}

```

Events must terminate with a blank line. If the server writes data lines without the trailing blank line, the browser will not dispatch the event to JavaScript yet.

### 3.2. Node.js SSE server example

This example uses Node.js's built-in HTTP server. The `/events` endpoint keeps the response open, pushes a periodic event, and sends heartbeat comments. When the client disconnects, the server clears the timers to avoid leaking resources.

```javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  const url = new URL(req.url, "http://localhost");

  if (url.pathname !== "/events") {
    res.writeHead(404).end("Not found");
    return;
  }

  res.writeHead(200, {
    "Content-Type": "text/event-stream; charset=utf-8",
    "Cache-Control": "no-cache, no-transform",
    "X-Accel-Buffering": "no"
  });

  res.write("retry: 3000\n\n");

  let sequence = 0;
  const eventTimer = setInterval(() => {
    const event = {
      sequence: ++sequence,
      status: "processing"
    };
    res.write(
      `id: ${event.sequence}\nevent: progress\ndata: ${JSON.stringify(event)}\n\n`
    );
  }, 5000);

  const heartbeatTimer = setInterval(() => {
    res.write(": keep-alive\n\n");
  }, 15000);

  res.on("close", () => {
    clearInterval(eventTimer);
    clearInterval(heartbeatTimer);
  });
});

server.listen(3000, () => {
  console.log("SSE server listening on port 3000");
});
```

In production, events should come from an application data source or event queue rather than an illustrative timer. The server must also handle backpressure when `res.write()` returns `false`, meaning the write buffer is full and it should wait for the `drain` event before writing further.

### 3.3. Browser-side example

```javascript
const events = new EventSource("/events", {
  withCredentials: true
});

events.addEventListener("progress", (event) => {
  const progress = JSON.parse(event.data);
  console.log("Progress:", progress.sequence, progress.status);
});

events.onerror = () => {
  // EventSource automatically retries connecting when appropriate.
  // Call events.close() only if the application truly wants to stop.
  console.log("Event stream interrupted or reconnecting");
};

async function cancelTask(taskId) {
  await fetch(`/tasks/${taskId}/cancel`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ reason: "user-request" })
  });
}

// When leaving the monitoring screen:
// events.close();
```

`EventSource` automatically handles reconnecting after certain network errors. If the server sent an `id`, the browser can include `Last-Event-ID` on the next request. However, this header only restores the stream if the server stores or can replay events from that identifier. A server that broadcasts live events and discards them will not automatically replay events missed while the client was offline.

The native `EventSource` API only issues GET requests and provides no option to set custom headers. Applications typically use session cookies for authentication, or use `fetch()` with `ReadableStream` when deeper control over headers and requests is needed. Avoid placing long-lived access tokens in query strings since URLs appear in logs, browser history, and observability tools.

## 4. Comparing WebSocket and SSE

| Criterion | WebSocket | Server-Sent Events |
|---|---|---|
| Data direction | Bidirectional on the same connection | Server to browser |
| Browser API | `WebSocket` | `EventSource` |
| Setup | WebSocket handshake; HTTP/1.1 uses Upgrade | HTTP GET and `text/event-stream` response |
| Format | Text or binary | UTF-8 text following SSE format |
| Reconnection | Usually implemented by the application | `EventSource` has built-in reconnection |
| Event replay | Must be designed at application layer | Can use `id` and `Last-Event-ID`, though server must store/replay |
| Client commands | Sent directly over WebSocket | Sent via separate HTTP requests |
| Suitable use cases | Chat, live collaboration, games, device control | Notifications, progress updates, live logs, status dashboards |
| Infrastructure | Requires upgrade and long-lived connection support | Requires holding responses open and disabling proxy buffering/timeouts |

SSE excels when data flows primarily from server to client and the application wants to leverage standard HTTP, built-in browser reconnection, and human-readable event formatting. WebSocket fits when both sides exchange messages frequently with low latency and maintain an interactive session.

Neither option guarantees exactly-once business execution. TCP preserves byte order and retransmits while the connection stays alive, yet when a connection drops, the client cannot tell whether the server processed the final message. Applications need request IDs, business-level acknowledgments, deduplication, and persisted cursors for reliable recovery.

## 5. Reconnection, ordering, and reliability

Long-lived connections can still drop due to network roaming, sleeping devices, idle proxy timeouts, server rollouts, or client process exits. Applications must define behavior when connections break.

### WebSocket

Browsers do not automatically reconnect a closed WebSocket. Applications typically follow these steps:

1. Listen for the `close` event and distinguish normal shutdown from errors.
2. Wait before retrying.
3. Increase wait duration with exponential backoff plus jitter so many clients do not reconnect simultaneously.
4. Re-authenticate and re-subscribe to required channels or topics.
5. Request replay of missed events from the last processed sequence/cursor if business requirements forbid gaps.

When resending commands after reconnecting, include a unique request ID. The server stores results or tracks processed IDs to avoid executing a transaction twice. For ordered messages, applications can use monotonically increasing sequence numbers to detect gaps.

### SSE

`EventSource` automatically attempts to reconnect after stream interruption, using a default delay or the server-sent `retry` interval. If events include `id`, the browser sends `Last-Event-ID` on the next connection. The server checks the cursor, fetches missing events from storage, and resumes streaming from that point.

Replaying can produce duplicate events if a client received an event but disconnected before recording it locally. Thus, handlers should be idempotent or track applied event IDs. If the server does not persist history, accept potential missed events and expose a state-sync API upon reconnection.

## 6. Backpressure and resource limits

Even an idle long-lived connection consumes resources. The server retains sockets, session state, buffers, and memory per client. Tens of thousands of idle connections are feasible with proper design, yet surging connection counts and event rates pressure file descriptors, memory, CPU, and bandwidth.

**Backpressure** arises when producers emit data faster than consumers receive or process it. If the server keeps pushing messages into unbounded queues, one slow client can cause unbounded memory growth. Applications should:

- Cap message sizes and per-connection queue lengths.
- Coalesce consecutive state updates when only the latest state matters.
- Drop or sample non-essential data when a client falls too far behind.
- Disconnect slow clients past thresholds and let them resync via snapshot/cursor.
- Monitor queued outgoing bytes, queue depth, and message processing time.

In browsers, `WebSocket.bufferedAmount` reports queued outgoing bytes. Clients can pause sending when this exceeds a threshold. On Node.js servers using `ws`, monitor send state and application queues; with SSE, `res.write()` returning `false` signals waiting for `drain` before writing more.

## 7. Proxies, load balancers, and multi-server deployments

Long-lived connections traverse multiple layers: browser, network, reverse proxy, load balancer, and application. Each layer can enforce its own timeouts. If a proxy closes an idle connection, the client must reconnect even while the app process remains healthy.

With SSE, proxies may buffer small writes into large blocks before forwarding, delaying browser event delivery. Disable response buffering for SSE endpoints, emit headers like `X-Accel-Buffering: no` where supported, and send periodic heartbeat comments. Heartbeat intervals must be shorter than intermediate idle timeouts; no single constant fits every infrastructure.

With WebSockets, reverse proxies must support connection upgrades or the equivalent HTTP mechanism, forward required headers, and permit long connection lifetimes. Heartbeats detect dead connections and keep intermediaries alive. Audit timeout settings on both proxies and load balancers.

When running multiple app replicas, a client's connection usually pins to a single instance for the socket's lifetime. If channel subscriptions live solely in that instance's memory, other servers do not know what topics that client subscribes to. Use a shared message broker or pub/sub layer to fan out events to the instance holding the socket. Sticky sessions help route related requests, but do not replace shared state when scaling and fault tolerance are required.

During new deployments, servers should stop accepting new connections, notify clients or close connections gracefully, wait briefly for active work to finish, and allow clients to reconnect to new instances. Application protocols must support restoring subscriptions and syncing state after disconnects.

## 8. Connection and message security

Long-lived connections sustain a session far longer than a single HTTP request. Therefore, authenticating solely at handshake time is necessary but insufficient.

- **Transport encryption:** use `wss://` for WebSockets and HTTPS for SSE to protect data, cookies, and session state.
- **Origin verification:** for WebSockets, validate the `Origin` header against an allowlist, especially when relying on session cookies. This helps prevent other websites from opening connections on behalf of logged-in users.
- **Authentication and authorization:** authenticate on setup, then authorize each channel, topic, and message type. Permissions can change mid-connection, so support expiration or session revocation.
- **Input validation:** validate schemas, types, sizes, and values; never trust messages merely because they arrive on an authenticated socket.
- **Rate limiting:** cap connections, messages per second, payload sizes, and subscriptions per user.
- **Secret hygiene:** avoid long-lived tokens in URLs and logs. Never dump full sensitive message payloads into operational logs.
- **Abuse mitigation:** close connections violating protocol rules or limits while logging sufficient error codes for investigation.

For cross-origin SSE, configure CORS accurately. When sending cookies via `withCredentials`, the server must specify the exact allowed origin and allow credentials; wildcard `*` is invalid for `Access-Control-Allow-Origin` here. Configure cookie domain and `SameSite` policies accordingly as well.

## 9. Choosing a model for a specific application

Start from data flow direction and business behavior:

| Requirement | Commonly suitable choice | Rationale |
|---|---|---|
| Monitoring build or upload progress | SSE | Server streams status over time; client sends little data |
| Live log and alert dashboards | SSE | Event stream flows primarily from server to many clients |
| Chat or live collaborative editing | WebSocket | Both sides send events frequently |
| Real-time multiplayer games | WebSocket | Low-latency bidirectional state exchange |
| Simple notifications, infrequent updates | Polling or SSE | Choose based on latency needs and connection cost |
| Client submits commands while streaming status | HTTP POST + SSE | Separates commands from notification channel, leveraging HTTP |

If updates are only needed every few minutes, polling can be simpler and cheaper than holding thousands of open connections. If bidirectional communication consists mostly of occasional commands, separate HTTP requests paired with SSE can reduce protocol complexity. When both sides exchange data continuously, WebSockets avoid creating a new request per message.

## 10. Observability and testing

Long-lived connections need dedicated operational metrics. Beyond HTTP request counts, monitor:

- Open connection counts and new connection rates over time.
- Ratios of normal closes, timeouts, and error closes.
- Connection lifetimes and end-to-end event delivery latency.
- Bytes and messages sent/received per connection.
- Queue depth, slow client counts, and backpressure events.
- Reconnect counts, replayed event counts, and invalidated cursors.
- Authentication failures, `Origin` rejections, and malformed message rates.

Testing should cover slow networks, brief outages, sleeping/waking clients, proxy idle timeouts, server restarts, oversized client messages, and slow consumers. For SSE, verify the server honors `Last-Event-ID` and replays accurately. For WebSockets, test backoff, subscription recovery, and duplicate suppression after reconnects.

A healthy system does more than open a socket. It tracks session state, recovers cleanly from disconnects, bounds resource usage, validates messages, and provides visibility on both ends. When data flows mainly from server to browser, SSE offers a lean model. When both sides exchange continuously, WebSockets deliver the appropriate bidirectional channel.
