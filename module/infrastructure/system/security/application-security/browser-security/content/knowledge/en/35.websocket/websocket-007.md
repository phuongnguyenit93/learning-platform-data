# Connection lifetime — managing the lifecycle of a WebSocket connection

> **Chapter:** WebSocket  
> **Objective:** Understand the lifecycle of a WebSocket connection from handshake to closure; read states and events in the browser API; distinguish orderly closure from abnormal disconnection; manage idle timeouts, heartbeats, reconnects, and graceful shutdown; handle sessions/authentication on long-lived connections; protect handshakes against Cross-Site WebSocket Hijacking (CSWSH); and test using DevTools.

## 1. What is connection lifetime?

WebSocket establishes a bidirectional communication channel between a client and a server. Once the handshake succeeds, both sides can send messages over the same connection without creating a new HTTP request for each message.

**Connection lifetime** is the entire span from when the application begins opening a WebSocket until the connection closes. During that span, the application must manage:

- Handshake and initial authentication.
- Connection state and message sending/receiving.
- Idle timeouts of servers, proxies, load balancers, or networks.
- Heartbeats to detect lost connections.
- Network changes, tab suspension, and device sleep.
- Reconnects, backoff, and application state recovery.
- Session expiration, logout, permission revocation, and graceful shutdown.

A WebSocket connection can remain open for a long time, but it must never be assumed to live forever. Browsers, operating systems, networks, and intermediate infrastructure can all close the connection.

## 2. Stages in the lifecycle

A connection typically moves through these stages:

1. The application creates a WebSocket object with a `ws` or `wss` URL.
2. The browser opens a network connection and performs the handshake.
3. The server validates the handshake, accepts the protocol, and returns an upgrade response.
4. The connection transitions to the `OPEN` state.
5. Both sides exchange messages and may send heartbeats.
6. One side initiates a close handshake or the connection errors out.
7. The connection transitions through `CLOSING` and then `CLOSED`.
8. The application decides whether to open a new connection.

```mermaid
stateDiagram-v2
  [*] --> CONNECTING: new WebSocket()
  CONNECTING --> OPEN: handshake succeeded
  CONNECTING --> CLOSED: handshake/network failed
  OPEN --> CLOSING: close frame / close()
  OPEN --> CLOSED: connection failure
  CLOSING --> CLOSED: close handshake completed
  CLOSED --> [*]
```

A reconnect is a brand-new connection with a new handshake. WebSocket does not automatically recover a dropped TCP connection and does not automatically replay unacknowledged application messages.

## 3. Four states in the browser WebSocket API

The `readyState` property indicates the current state:

| Constant | Value | Meaning |
| --- | ---: | --- |
| `WebSocket.CONNECTING` | 0 | Opening connection; handshake not yet complete |
| `WebSocket.OPEN` | 1 | Connection ready to send and receive messages |
| `WebSocket.CLOSING` | 2 | Performing close sequence |
| `WebSocket.CLOSED` | 3 | Connection closed or could not be opened |

Example:

```js
const socket = new WebSocket("wss://chat.example.com/ws");

console.log(socket.readyState);

socket.addEventListener("open", () => {
  console.log("WebSocket is open:", socket.readyState);
});

socket.addEventListener("close", (event) => {
  console.log("WebSocket is closed:", event.code, event.reason);
});
```

Do not call `send()` when the socket is not `OPEN`. If you need to send right after connecting, wait for the `open` event and still check `readyState` before every send.

## 4. Handshake and when the connection begins

Browser API creates a connection:

```js
const socket = new WebSocket("wss://chat.example.com/realtime", [
  "chat-v2",
]);
```

For traditional WebSocket over HTTP/1.1, the browser sends a handshake containing headers such as `Upgrade`, `Connection`, `Sec-WebSocket-Key`, `Sec-WebSocket-Version`, and `Origin`. The server accepts with a protocol-upgrade response and may select a subprotocol.

Once the handshake succeeds, the browser fires the `open` event. If the handshake is rejected, a network error occurs, or policy blocks the connection, `open` does not run; the application usually receives `error` followed by `close`.

Not all handshake errors expose details to JavaScript. Browsers intentionally restrict error information to avoid leaking network or security details.

HTTP/2 has an extension mechanism to bootstrap WebSocket via extended CONNECT under its own specification. In operations, never assume every proxy or server supports the same handshake style; verify actual infrastructure and browser configurations.

## 5. open, message, error, and close events

The browser WebSocket API provides these primary events:

| Event | When it fires | Typical actions |
| --- | --- | --- |
| `open` | Handshake succeeded | Mark online, send subscribe/auth message if design requires |
| `message` | Message received | Parse, validate schema, and update UI |
| `error` | Connection-related error occurred | Log generic error, wait for close to decide on reconnect |
| `close` | Connection closed | Inspect code/reason/wasClean, clean up, and decide on retry |

Example:

```js
const socket = new WebSocket("wss://chat.example.com/ws");

socket.addEventListener("open", () => {
  updateConnectionStatus("connected");
});

socket.addEventListener("message", (event) => {
  handleIncomingMessage(event.data);
});

socket.addEventListener("error", () => {
  updateConnectionStatus("connection error");
});

socket.addEventListener("close", (event) => {
  updateConnectionStatus("disconnected");
  console.log({
    code: event.code,
    reason: event.reason,
    wasClean: event.wasClean,
  });
});
```

The `error` event is not a reliable place to extract detailed causes. Use `close` alongside server, proxy, and network logs for diagnosis.

## 6. Orderly connection closure

The application can initiate closure explicitly:

```js
if (socket.readyState === WebSocket.OPEN) {
  socket.close(1000, "User left the room");
}
```

Calling `close()` starts the WebSocket closing sequence. Both sides can exchange close control frames to finish the closing handshake, after which the browser fires `close`.

Points to remember:

- `close()` does not mean the TCP socket vanishes instantaneously.
- Data queued before calling `close` may still be transmitted before the close frame per API rules.
- If the socket is still `CONNECTING`, calling `close` fails/closes the connection attempt.
- Calling `close` repeatedly on a socket that is `CLOSING` or `CLOSED` does not create a new connection.
- Reconnecting must create a new `WebSocket` instance.

Do not rely on calling `close` to guarantee the server has persisted all business changes. If confirmation is required, the application must use acknowledgment messages before closing.

## 7. Close codes and reasons

Close frames can carry a status code and reason describing why the connection closed. Browsers expose them via `CloseEvent`.

Common codes:

| Code | Meaning |
| ---: | --- |
| 1000 | Normal Closure |
| 1001 | Going Away |
| 1002 | Protocol Error |
| 1003 | Unsupported Data |
| 1007 | Invalid frame payload data |
| 1008 | Policy Violation |
| 1009 | Message Too Big |
| 1011 | Server Error |
| 1012 | Service Restart |
| 1013 | Try Again Later |
| 1006 | Abnormal Closure, synthesized in the API when no valid close frame is received |

Values 1005, 1006, and 1015 are reserved for local status reporting; never send them as close codes on the wire. Code 1004 is also reserved. Codes in the 3000–4999 range are reserved for libraries or applications per registration/allocation rules.

Browser JavaScript imposes a specific constraint on `socket.close(code, reason)`: if passing a code, it must be 1000 or in the 3000–4999 range; any other value throws `InvalidAccessError`. Thus, clients usually use 1000 for normal closure or application codes within 3000–4999. Servers can still send other valid protocol codes to clients.

Reasons are UTF-8 encoded and capped at 123 bytes in the close control frame. Never put tokens, session IDs, personal data, or internal info in the reason; the content can appear in logs and DevTools.

## 8. wasClean and abnormal closure

The `close` event has these properties:

- `code`: received close code or synthesized value.
- `reason`: reason provided by the close frame sender, if any.
- `wasClean`: indicates whether the connection closed following WebSocket's clean closing handshake.

Example:

```js
socket.addEventListener("close", (event) => {
  if (event.wasClean) {
    console.log("Connection closed cleanly:", event.code);
  } else {
    console.log("Connection dropped abnormally:", event.code);
  }
});
```

Code 1006 typically appears when the browser receives no valid close frame, such as TCP resets, network loss, or a proxy abruptly closing the socket. 1006 is not a code sent by the server in a close frame.

Do not treat every `wasClean === false` occurrence as an application bug. Network drops, laptop sleep, Wi-Fi handoffs, or device network switches can drop connections unexpectedly.

## 9. Graceful shutdown on the server

The server may need to close connections when:

- Deploying a new version.
- Restarting a process or node.
- Performing system maintenance.
- Revoking a session or access permissions.
- The client is no longer permitted to use the channel.

A graceful shutdown workflow:

1. Stop accepting new connections on the stopping instance.
2. Send an application notice such as `server_restarting` if supported by the protocol.
3. Give clients time to save required state or shift to another node.
4. Send a close frame with an appropriate code, such as 1012 for service restart.
5. Wait for a bounded drain period.
6. Close remaining sockets once the deadline expires.

Never wait indefinitely because a client may hang or stop responding. Cap drain time and monitor open connection counts.

## 10. Idle timeouts in proxies and infrastructure

WebSocket connections typically pass through multiple layers:

```mermaid
flowchart LR
  B["Browser"] --> P["Reverse proxy"]
  P --> L["Load balancer"]
  L --> A["Application server"]
  A --> D["Backend services"]
```

Each layer can have its own idle timeout or maximum duration limit. Without traffic within the configured interval, a proxy/load balancer/NAT may close the connection even while the application believes the socket is still open.

Common causes:

- Reverse proxy timeout is shorter than connection lifetime.
- Load balancer has an idle timeout.
- NAT or firewall evicts state for long-idle connections.
- Server restarts or instance scale-downs.
- Mobile networks switching between Wi-Fi and cellular.
- Device sleeping or browser putting the tab into resource-saving mode.

Do not blindly set timeouts to 0 or infinity. Determine business requirements, layer constraints, and the cost of holding connections open.

## 11. Heartbeats via Ping/Pong control frames

The WebSocket protocol defines Ping and Pong control frames. Servers often send Ping periodically; browser WebSocket implementations automatically reply with Pong per protocol.

Ping/Pong is useful for:

- Detecting unresponsive peers or broken network paths.
- Generating periodic traffic so proxies/NATs do not treat the connection as idle.
- Measuring round-trip time on the server.
- Pruning dead connections from management tables.

The browser WebSocket API provides no JavaScript method to send or receive Ping/Pong control frames directly. Frontend code cannot call `socket.ping()`; the browser handles Pong automatically when it receives Ping.

Therefore, control-frame heartbeats are usually implemented on the server. The server sends Ping, waits for Pong within a deadline, and closes the connection if no response arrives.

Do not confuse Ping/Pong control frames with application messages carrying string payloads like `ping` or `pong`. The two have different semantics and observability.

## 12. Application-layer heartbeats

When client JavaScript needs to proactively report that the application is still alive, you can define application-level heartbeat messages:

```js
function sendHeartbeat(socket) {
  if (socket.readyState !== WebSocket.OPEN) return false;

  socket.send(JSON.stringify({
    type: "heartbeat",
    sentAt: Date.now(),
  }));

  return true;
}
```

The server responds with an application message:

```json
{
  "type": "heartbeat_ack",
  "serverTime": 1795000000000
}
```

Application heartbeats help detect application health, sync state, or measure latency. They do not fully replace protocol Ping/Pong because application messages can be queued, processed slowly, or delayed by the event loop.

Choose a heartbeat interval based on the shortest infrastructure idle timeout and battery efficiency. Do not send heartbeats too aggressively and waste battery, bandwidth, and server resources.

## 13. Heartbeats and background tabs

JavaScript timers can be throttled when a tab is in the background. On mobile devices, browsers can suspend pages or the OS can put apps to sleep.

Consequences:

- Client heartbeats may arrive late.
- Clients may miss timeout windows even on healthy networks.
- Sockets may be closed when the device sleeps.
- When the user returns, old connection state may be stale.

Client design should:

- Treat the `close` event as the primary signal to begin reconnecting.
- When the tab becomes visible again, check `readyState` and application state.
- Avoid treating a single delayed heartbeat timer as definitive proof that the server died.
- Use timeouts with margins accommodating browser/mobile lifecycles.
- Avoid continuous reconnect loops while the device is offline.

```js
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible") {
    if (!socket || socket.readyState === WebSocket.CLOSED) {
      reconnectIfNeeded();
    }
  }
});
```

The snippet above is illustrative; `reconnectIfNeeded` must ensure multiple concurrent sockets are never created.

## 14. Reconnecting does not continue the old connection

When a connection closes, the application creates a new WebSocket:

```js
function createSocket() {
  const socket = new WebSocket("wss://chat.example.com/ws");
  return socket;
}
```

The new connection undergoes a new handshake and may be routed to a different server instance. The application must restore required state, such as:

- Re-authenticating the session or access token.
- Re-subscribing to rooms/channels.
- Syncing cursors or sequence numbers.
- Reloading snapshots if messages were missed.
- Sending acknowledgment/resume tokens per application protocol.

WebSocket transport does not guarantee exactly-once delivery for business messages. If reliability is required, the application protocol must implement message IDs, sequences, acknowledgments, retries, and idempotency.

## 15. Exponential backoff and jitter

Reconnecting immediately in a tight loop can cause a connection storm when the server is failing. Use exponential backoff to increase wait intervals:

```js
function retryDelay(attempt) {
  const base = 500;
  const cap = 30000;
  const ceiling = Math.min(cap, base * (2 ** attempt));
  return Math.random() * ceiling;
}
```

This is full jitter: picking a random delay between 0 and the growing ceiling. Jitter keeps clients from reconnecting all at once when the server recovers.

Implementation rules:

- Reset the attempt counter after the connection stays stable past a suitable threshold.
- Cap the maximum delay.
- Stop retrying when the user logs out or closes the feature.
- Pause or back off retries when the browser reports offline.
- Do not retry infinitely on authentication/policy errors requiring user intervention.
- Prevent multiple components from independently triggering reconnects for the same endpoint.

## 16. Classifying close codes to decide on retries

Not every close code should be retried:

| Code/group | Suggested action |
| --- | --- |
| 1000 Normal Closure | Typically do not retry if the user left or the operation finished |
| 1001 Going Away | Can reconnect if the application still needs real-time updates |
| 1006 Abnormal Closure | Can retry with backoff and check network status |
| 1008 Policy Violation | Never retry blindly; fix policy/auth/input issues |
| 1009 Message Too Big | Do not resend the same payload; shrink size or fix protocol |
| 1011 Server Error | Can retry with backoff |
| 1012 Service Restart | Can reconnect after a delay |
| 1013 Try Again Later | Increase delay and retry later |
| Application codes 3000–4999 | Interpret per documented protocol |

Close code 1006 is synthesized on the client, not actively sent by the server. For application codes, keep meanings aligned between client and server.

Example internal conventions:

- 4001: session expired, needs refresh or re-login.
- 4003: no longer permitted to join channel, do not auto-retry.
- 4008: rate limited, wait per server policy.

These are illustrative application codes; document them to avoid collisions with other system conventions.

## 17. Session management on long-lived connections

Initial authentication at the WebSocket handshake does not mean the session is re-verified for every message. Connections can outlive access tokens or session cookies.

Scenarios to handle:

- Session expires while the socket remains `OPEN`.
- User logs out in another tab.
- Admin revokes the session or access permissions.
- User is removed from a room/channel.
- Token is rotated or account is locked.

The server should:

1. Bind the connection to the identity/session authenticated at handshake.
2. Track session expiration and revocation status.
3. Check authorization for every sensitive operation/message.
4. Close or update the connection when the session is revoked.
5. Never assume an `OPEN` socket means the user still holds permissions.

Clients should handle session-expiration application codes/reasons, perform refresh via a secure flow when permitted, and avoid endless reconnect loops with stale credentials.

## 18. Authentication in the handshake

The browser WebSocket constructor does not allow apps to arbitrarily add an `Authorization` header to the handshake like Fetch. Common authentication approaches include:

- Session cookies sent by the browser according to URL and context cookie rules.
- Short-lived, single-use tickets issued via an authenticated HTTPS endpoint.
- Subprotocols used to negotiate application protocols; never turn them into a place to stuff arbitrary secrets.

Never place long-lived access tokens or session secrets in the query string:

```js
// Avoid: token can appear in URLs, logs, and telemetry.
new WebSocket("wss://chat.example.com/ws?token=secret");
```

URLs can be logged in reverse proxy logs, monitoring, crash reports, or observability systems. If a token must be used for the handshake, prefer short-lived, single-use, audience/scope-restricted tickets and avoid logging the value.

Cookie authentication also requires CSWSH protection; browsers can send cookies automatically during the handshake if cookie policies permit.

## 19. Cross-Site WebSocket Hijacking (CSWSH)

A malicious website can attempt to open a WebSocket to an application's server where the user is logged in. If the browser automatically attaches session cookies and the server fails to check the initiating source, the server may treat the connection as a legitimate user.

This is Cross-Site WebSocket Hijacking (CSWSH). CORS response headers are not the mechanism protecting WebSocket handshakes the way Fetch CORS works.

Mitigations:

- Verify the `Origin` header on the server using an exact allowlist for browser clients.
- Use appropriate SameSite cookies and understand third-party cookie constraints.
- Authenticate the handshake and bind the connection to a session.
- Optionally require a short-lived CSRF-style token during application authentication if architecture calls for it.
- Check authorization per channel and message.
- Use WSS to protect the connection in transit.

`Origin` in the handshake is sent by the browser, and page JavaScript cannot arbitrarily modify this header via the WebSocket constructor. However, non-browser clients can craft the Origin header themselves; therefore, Origin checks do not replace authentication and authorization.

Do not use `Access-Control-Allow-Origin` and assume WebSocket is protected. The WebSocket handshake does not rely on CORS response sharing like Fetch.

## 20. WSS, certificates, and connection lifetime

In production, use `wss://` to encrypt connections with TLS:

```js
const socket = new WebSocket("wss://realtime.example.com/events");
```

TLS protects data confidentiality and integrity in transit while authenticating the server via its certificate. It does not authorize business permissions for individual messages.

When a certificate expires, the hostname mismatches, or the TLS handshake fails, the WebSocket cannot open. Browsers may expose only a generic error to JavaScript; check certificates, Network, and infrastructure logs.

Never use `ws://` for sensitive data on public networks. If an HTTPS page connects to an insecure WebSocket, browsers may block it as mixed content.

## 21. Message queues, backpressure, and connection lifespan

An `OPEN` connection does not mean the application can send unlimited messages. If the producer sends faster than the consumer/network processes, data can accumulate in buffers.

Browsers expose `bufferedAmount` to observe queued outbound bytes:

```js
function sendIfBufferIsSmall(socket, payload) {
  const MAX_BUFFERED_BYTES = 256 * 1024;

  if (socket.readyState !== WebSocket.OPEN) return false;
  if (socket.bufferedAmount > MAX_BUFFERED_BYTES) return false;

  socket.send(payload);
  return true;
}
```

The limit in the example is an application policy, not a protocol limit. When the buffer grows:

- Throttle send rates or coalesce mergeable updates.
- Drop stale real-time data that is no longer valuable if the protocol allows.
- Enforce bounded queues.
- Disconnect clients unable to keep up per an explicit policy.

Never queue unbounded messages in memory waiting for reconnects. Store only messages with clear retry semantics and idempotency.

## 22. Lifetime caps and re-authentication

Some systems actively cap connection lifetimes to:

- Rotate sessions or tokens.
- Rebalance connections across servers.
- Roll out new versions.
- Reclaim resources and eliminate hung connections.
- Apply authorization changes.

An expiring notice can be sent:

```json
{
  "type": "session_expiring",
  "expiresAt": 1795000000000
}
```

The client can display a notice or refresh via the designed flow. The server must verify the new token/session and update the identity bound to the connection or require reconnecting.

Never extend a session merely because the socket keeps sending heartbeats. Heartbeats prove the peer/network responds, not that the user remains authenticated or authorized.

## 23. Proxies and servers must support WebSocket upgrades

Reverse proxies must forward handshakes properly and sustain bidirectional connections. For HTTP/1.1, configuration typically needs to forward Upgrade/Connection headers and use an appropriate HTTP version toward the upstream.

Illustrative Nginx configuration example:

```nginx
location /ws/ {
    proxy_pass http://websocket_backend;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_set_header Host $host;
    proxy_read_timeout 75s;
    proxy_send_timeout 75s;
}
```

Timeout values are illustrative; coordinate them with heartbeat intervals and timeouts across load balancers, firewalls, ingresses, and servers. If a proxy timeout is shorter than the heartbeat interval, connections can still be closed when idle.

Never assume ordinary HTTP proxy configs automatically support WebSocket. Test handshake, idle behavior, graceful draining, and connection distribution.

## 24. Client example managing connections and reconnects

A client can encapsulate state and retries in a small wrapper:

```js
class RealtimeConnection {
  constructor(url) {
    this.url = url;
    this.socket = null;
    this.attempt = 0;
    this.retryTimer = null;
    this.stableTimer = null;
    this.stopped = false;
  }

  connect() {
    if (this.stopped) return;
    if (this.socket &&
        (this.socket.readyState === WebSocket.CONNECTING ||
         this.socket.readyState === WebSocket.OPEN)) {
      return;
    }

    const socket = new WebSocket(this.url);
    this.socket = socket;

    socket.addEventListener("open", () => {
      this.onStatus("connected");
      this.resubscribe(socket);
      this.stableTimer = setTimeout(() => {
        this.attempt = 0;
        this.stableTimer = null;
      }, 10000);
    });

    socket.addEventListener("message", (event) => {
      this.onMessage(event.data);
    });

    socket.addEventListener("close", (event) => {
      if (this.socket === socket) this.socket = null;
      if (this.stableTimer !== null) clearTimeout(this.stableTimer);
      this.stableTimer = null;
      this.onStatus("disconnected");

      if (!this.stopped && this.shouldRetry(event)) {
        this.scheduleReconnect();
      }
    });

    socket.addEventListener("error", () => {
      this.onStatus("error");
    });
  }

  scheduleReconnect() {
    if (this.retryTimer !== null || this.stopped) return;

    const cap = 30000;
    const ceiling = Math.min(cap, 500 * (2 ** this.attempt));
    const delay = Math.random() * ceiling;
    this.attempt += 1;

    this.retryTimer = setTimeout(() => {
      this.retryTimer = null;
      this.connect();
    }, delay);
  }

  shouldRetry(event) {
    // Only retry transient cases permitted by the application.
    return [1001, 1006, 1011, 1012, 1013].includes(event.code);
  }

  resubscribe(socket) {
    socket.send(JSON.stringify({ type: "subscribe", channel: "updates" }));
  }

  onStatus(status) {
    console.log("Connection:", status);
  }

  onMessage(data) {
    console.log("Message:", data);
  }

  stop() {
    this.stopped = true;
    if (this.retryTimer !== null) clearTimeout(this.retryTimer);
    if (this.stableTimer !== null) clearTimeout(this.stableTimer);
    this.retryTimer = null;
    this.stableTimer = null;

    if (this.socket &&
        this.socket.readyState < WebSocket.CLOSING) {
      this.socket.close(1000, "Client stopped");
    }
  }
}
```

This is a skeleton illustrating lifecycle management, not a complete production library. Real applications must add offline/online handling, retry caps, authentication refresh, unsubscribing, cleanup on component unmount, subscription confirmation, and avoiding sending messages while the socket is closing.

## 25. Testing connection lifetime with DevTools

Practice on staging or a lab environment you control. Never use real sessions or send sensitive data.

### Step 1 — Observe the handshake

Open DevTools → Network → WS, initiate a WebSocket, and select the request. Check:

- `ws`/`wss` URL.
- Handshake status and response protocol.
- Request `Origin`.
- Subprotocol if any.
- When the connection transitions to `OPEN`.

### Step 2 — Send and receive messages

Open the Messages/Frames tab of the WebSocket request. Send test messages and observe ordering, payload, and send/receive timestamps.

### Step 3 — Normal closure

Call `socket.close(1000, "test complete")`. Observe the close frame if shown by DevTools, `CloseEvent` code/reason/wasClean, and `readyState`.

### Step 4 — Simulate network loss

Use Network throttling or offline mode, switch networks, or stop the lab server. Observe error/close events, code 1006 if synthesized abnormally by the browser, and reconnect behavior.

### Step 5 — Test idle timeouts

Leave the connection without traffic longer than the test proxy/server timeout. Then add server Ping/Pong or application heartbeats and compare.

### Step 6 — Test background tabs

Move the tab to the background or sleep the test device. Return and verify the application checks the socket, reconnects, and syncs state.

### Step 7 — Test session expiration

Expire or revoke the test session on the server. Verify the server stops permitting operations, sends an appropriate close code, and the client does not endlessly reconnect with stale credentials.

### Step 8 — Test Origin validation

Try opening a WebSocket from a lab origin not in the allowlist. Verify the server rejects the handshake before creating a real-time session.

## 26. Diagnosing common issues

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Socket stuck in CONNECTING | Hanging handshake, proxy not upgrading, or network error | Check Network handshake, proxy, and timeouts |
| No open event | Handshake rejected, TLS/CSP/network error | Check Console, certificate, and server logs |
| Error event lacks details | Browsers restrict WebSocket error details | Use close event and server/proxy logs |
| Closes with code 1006 | Network loss, TCP reset, abrupt proxy/server close | Check infrastructure and reconnect with backoff |
| Idle connection drops | Proxy/load balancer/NAT timeout | Align timeouts and heartbeats |
| Background tab drops socket | Timer throttling or device sleep | Re-check on visibility and reconnect cleanly |
| Reconnect creates multiple sockets | Multiple timers or components managing connections | Use single owner, single timer, and cleanup |
| Server receives messages after client close | Messages queued before close | Use acknowledgments when processing confirmation matters |
| User logs out but socket stays active | Server did not revoke connection/session | Validate sessions and authorization across lifetime |
| Browser sends cookies to cross-site WebSocket | Cookie policy permits and server lacks Origin check | Check Origin allowlist, SameSite, and CSWSH |
| Connections dropped by proxy after deploy | Ungraceful instance drain | Stop accepting new, notify clients, and close with deadline |
| Buffer grows continuously | Producer faster than consumer/network | Cap `bufferedAmount`, queues, and rates |

## 27. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| “WebSocket always persists until the tab closes.” | Proxies, networks, servers, and browsers can close connections at any time. |
| “close() closes TCP immediately.” | `close` starts the WebSocket closing handshake; closure completes after the protocol flow. |
| “1006 is a code sent by the server.” | 1006 is a synthesized value when a connection closes abnormally without a valid close frame. |
| “Browser JavaScript can send Ping control frames.” | The browser WebSocket API does not expose ping/pong control-frame methods. |
| “Heartbeats prove the session is still valid.” | Heartbeats prove only that a peer/network still responds; authorization must be checked separately. |
| “CORS protects the WebSocket handshake.” | Servers must check Origin and authentication; CORS response headers do not replace these checks. |
| “OPEN means the user still has permissions.” | A session can expire or be revoked while the socket stays open. |
| “Reconnect automatically recovers lost messages.” | Applications need sequences, acknowledgments, replays, or resync protocols. |
| “Retrying immediately on close is best.” | Exponential backoff and jitter prevent reconnect storms. |
| “TLS is enough to protect WebSocket.” | WSS protects transport; servers still need authn, authz, validation, and resource limits. |

## 28. Connection lifetime management checklist

- Use `wss` in production and verify certificates/hostnames.
- Verify Origin in the handshake via an exact allowlist for browser clients.
- Authenticate sessions at handshake and authorize every operation.
- Track `CONNECTING`, `OPEN`, `CLOSING`, and `CLOSED` states.
- Handle `open`, `message`, `error`, and `close`; never rely on `error` events for details.
- Use documented close codes/reasons; never send reserved codes and never put secrets in reasons.
- Align idle timeouts across servers, proxies, load balancers, and NATs.
- Use server Ping/Pong or application heartbeats as needed; remember browser APIs do not expose ping control frames.
- Account for timer throttling, background tabs, device sleep, and network switches.
- Reconnect with a new socket, exponential backoff, and jitter; keep only one retry timer.
- Classify close codes; never blindly retry policy or authentication errors.
- Design resubscribe, sequencing, acknowledgment, and idempotency if message recovery is needed.
- Revoke connections when sessions expire or permissions are revoked.
- Cap message sizes, `bufferedAmount`, connection counts, rates, and processing times.
- Drain connections with a deadline during deployments/restarts.
- Test handshakes, idle timeouts, network loss, background tabs, session expiration, and Origin validation.

## 29. Self-check questions

1. What are the main stages in the WebSocket lifecycle?
2. What do `CONNECTING`, `OPEN`, `CLOSING`, and `CLOSED` mean?
3. Why does `close()` not guarantee the server processed every message?
4. What do `wasClean` and code 1006 tell you?
5. Why is 1006 never sent in a close frame?
6. Can browser JavaScript send Ping control frames itself?
7. How do server Ping/Pong and application heartbeats differ?
8. How do proxy/load balancer idle timeouts affect connections?
9. Why can background tabs or device sleep cause false timeouts?
10. What problems do exponential backoff and jitter solve?
11. Why does an `OPEN` socket not mean the session is still valid?
12. When does CSWSH happen and what must the server check?
13. Why does CORS not replace Origin validation for WebSocket?
14. How do you restore application state after reconnecting?
15. What problem does `bufferedAmount` help detect?

**Key takeaway:** WebSocket is a long-lived connection, but not permanent. Browsers and servers manage `CONNECTING`, `OPEN`, `CLOSING`, and `CLOSED` states; the close handshake can finish cleanly or drop abnormally. Align idle timeouts with heartbeats, reconnect with backoff/jitter, manage sessions throughout the connection lifetime, and verify Origin at handshake to prevent CSWSH. Reconnecting creates a new connection; message recovery and access control must be designed at the application layer.
