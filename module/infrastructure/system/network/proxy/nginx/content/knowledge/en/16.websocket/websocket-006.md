# Ping, Pong, Heartbeat, and Application Responsibilities

## 1. Why Does WebSocket Need a Heartbeat?

WebSocket is used for chat, real-time notifications, dashboards, and applications needing continuous bidirectional communication. After the HTTP Upgrade handshake, the client and server keep a long-lived connection to exchange messages without opening a new HTTP request for each send.

A TCP connection can remain in the ESTABLISHED state even when the application on the other side hangs, a device switches networks, NAT/firewalls expire idle state, or the backend stops processing messages. Without a detection mechanism, the system can keep a seemingly active session around for a long time.

~~~text
Browser / mobile client
       │
       │ WebSocket handshake: HTTP 101
       ▼
Nginx reverse proxy
       │
       │ WebSocket tunnel
       ▼
Application server
       │
       ├── Ping / Pong at the WebSocket layer
       └── Heartbeat message at the application layer
~~~

Three questions must be separated:

1. **Does the network path still exist?** Do TCP and network layers still preserve the path?
2. **Is the peer still responding to the protocol?** Does a WebSocket Ping receive a corresponding Pong?
3. **Is the application still processing business logic?** Does the server receive, authenticate, and process heartbeats/messages at the application layer?

Pong can prove that the peer at the other end responds to WebSocket control frames, but it does not automatically prove the database, queue, or server business logic is healthy. Conversely, an application heartbeat can inspect deeper, yet must be designed and authenticated properly.

This lesson belongs to the **WebSocket** chapter of the **NETWORK_PROXY_NGINX** module, tied to practicing Nginx as a web server and reverse proxy via virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; while connecting timeouts, keepalive, logging, rate limiting, access control, and troubleshooting in front of backends.

**Learning objectives:**

- Explain WebSocket Ping/Pong control frames per RFC 6455.
- Distinguish control-frame heartbeats from application-defined heartbeat messages.
- Understand browser WebSocket API limitations and the role of server/client libraries.
- Configure an Nginx Upgrade tunnel and tune `proxy_read_timeout` to the heartbeat cycle.
- Choose the Ping sender, interval, Pong wait timeout, and dead-connection detection threshold.
- Design reconnects with backoff/jitter, state re-synchronization, and handling of dropped sessions.
- Monitor heartbeats with logs/metrics and test network faults, hung backends, timeouts, and rolling deployments.

## 2. WebSocket Is a Bidirectional Connection After HTTP Upgrade

### 2.1. Handshake Transitions from HTTP to WebSocket

For WebSocket over HTTP/1.1, the client initiates the handshake with a request containing Upgrade headers:

~~~http
GET /ws/notifications HTTP/1.1
Host: app.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
~~~

An accepting server replies:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: ...
~~~

After `101 Switching Protocols`, the connection switches to exchanging WebSocket frames. It is no longer a standard HTTP request/response chain; both sides can send frames at any time during the session.

An Nginx reverse proxy must forward the appropriate Upgrade headers. When the upstream returns `101`, Nginx can transition to bidirectional tunnel mode to pass data between the client and the backend.

### 2.2. Messages and Frames

A **message** can consist of one frame or multiple frames if data is fragmented. WebSocket also defines control frames for connection control:

- **Ping**: control frame used to check peer liveness or request a response.
- **Pong**: control frame responding to a Ping, or sent unprompted without a preceding Ping.
- **Close**: control frame used to initiate/complete connection closure.

Control frames have specific rules: they must not be fragmented, must have the FIN bit set, and payloads must not exceed 125 bytes. Control frames can appear interleaved between fragments of a data message.

Ping/Pong is not a normal JSON message, not an HTTP header, and not a new request.

## 3. Ping and Pong at the WebSocket Protocol Layer

### 3.1. Ping Frame

Per the WebSocket protocol (RFC 6455), Ping has opcode `0x9`. Either endpoint may send a Ping after the WebSocket connection is established.

Common purposes:

- Check whether the peer still responds on the current connection.
- Keep periodic activity on paths with idle timeouts.
- Measure round-trip time if the app records when Ping was sent and Pong received.
- Detect a lost connection that the operating system has not yet reported clearly.

A Ping payload may carry optional data up to 125 bytes. Applications can put a nonce or timestamp to correlate Pongs with sent Pings; the payload is not an authentication credential and should not contain secrets.

### 3.2. Pong Frame

Upon receiving a Ping, an endpoint must reply with a Pong per protocol rules; the Pong response payload must match the corresponding Ping payload.

~~~text
Client                                 Server
   │                                      │
   │              Ping(payload=P)         │
   ├─────────────────────────────────────>│
   │                                      │
   │              Pong(payload=P)         │
   │<─────────────────────────────────────┤
   │                                      │
   │       Peer responded to control frame│
~~~

Pong can also be sent unsolicited rather than in reply to a prior Ping. When measuring heartbeats, the application must correlate the right Pong with the pending Ping instead of treating any Pong frame as acknowledging every probe.

A peer may send Pings back-to-back; endpoints must limit frequency and resource usage to prevent control-frame flood abuse.

### 3.3. Ping/Pong Is Not Business Acknowledgement

Suppose the server sends a Ping and receives a Pong in 30 ms. That indicates the remote peer responded to the control frame across the WebSocket transport. It **does not prove**:

- The user is still looking at the screen or interacting.
- JavaScript event handlers are still able to process messages.
- The server successfully persisted earlier data.
- The database or message broker is healthy.
- A prior chat or payment command was committed.

If you need confirmation that the application processed a task, use an application-layer message/ack with an explicit operation ID and status.

## 4. Application-Layer Heartbeat Differs from Ping/Pong Control Frames

### 4.1. Application Heartbeat Is a Data Message

An application can define a JSON message:

~~~json
{"type":"heartbeat","id":"hb-1042","sentAt":"2026-12-06T10:15:00Z"}
~~~

The server responds:

~~~json
{"type":"heartbeat_ack","id":"hb-1042","serverTime":"2026-12-06T10:15:00Z"}
~~~

This is a **WebSocket data message**, typically text or binary. Content, schema, versioning, timeouts, and semantics are defined by the application.

Advantages:

- Can verify that the server application handler received and processed the message.
- Can carry a sequence number, session ID, or synchronization state.
- Can check dependencies/logic in a controlled way.
- Works with the browser JavaScript API, which does not expose an API to send control Pings directly.

In return, heartbeat messages consume application resources, require parsing/validation, and can be delayed if the event loop or worker is busy. They also need rate limits and small payloads.

### 4.2. Comparing the Two Mechanisms

| Attribute | WebSocket Ping/Pong | Application Heartbeat |
|---|---|---|
| Frame type | Control frame | Data frame (text/binary) |
| Definition | RFC 6455 | Application-specific contract |
| Payload | Max 125 bytes | Application-defined schema |
| Processed by | WebSocket protocol stack/library | Application handler |
| Browser JavaScript | No standard API to send/observe control Ping/Pong; browser replies to Ping automatically | Can send/receive via send() and message events |
| Checks application handler | No | Yes, if ack is emitted after handler processing |
| Measures RTT | Yes, if library exposes Pong events | Yes, via message ID/timestamp |
| Auto-generated by Nginx? | No | No |
| Risks | Overly frequent probes, misinterpreting Pong | Higher handler load, schema/versioning, and abuse |

Both mechanisms can be used together. The server can send periodic control Pings to confirm the peer still responds, while a less frequent application heartbeat checks session and business state.

### 4.3. Distinguishing Terminology in Operations Docs

- **Protocol Ping/Pong**: control frame per RFC 6455.
- **Application ping/ack**: data message defined by the application.
- **TCP keepalive**: TCP-layer probe managed by the kernel/socket.
- **Nginx proxy timeout**: limit on read/write wait intervals between I/O operations.
- **Business acknowledgement**: confirmation that a business operation was processed/committed.

These have different goals and observation points; enabling one does not automatically make the others work.

## 5. Limitations of the Browser WebSocket API

### 5.1. Browser JavaScript Does Not Send Control Pings Directly

With the standard browser WebSocket API:

~~~javascript
const ws = new WebSocket("wss://app.example.test/ws");

ws.addEventListener("open", () => {
  console.log("WebSocket connected");
});

ws.addEventListener("message", (event) => {
  console.log("Application message:", event.data);
});
~~~

JavaScript can call `ws.send(data)` to send data messages and receive data messages via the `message` event. The browser API **does not provide a standard method for JavaScript to send control Pings or listen for control Pongs**.

When a browser receives a WebSocket Ping from the server, the browser implementation handles it and sends Pong per the protocol. JavaScript does not receive standard `ping`/`pong` events to manage those control frames directly.

Therefore:

- The server can send protocol Pings and observe Pongs via server libraries.
- The browser normally answers Pong at the protocol layer without JavaScript involvement.
- If JavaScript needs to know the application handler is still responsive, use an application heartbeat message.
- Do not assume a `ws.ping()` method or `pong` event exists in the standard browser WebSocket API.

Some non-browser client libraries (Node.js, Java, Go, Python, etc.) expose their own Ping/Pong APIs. Check library documentation and distinguish them from browser APIs.

### 5.2. Application Heartbeat from the Browser

A simple pattern is for the browser to send a heartbeat message and the server to return an acknowledgement:

~~~javascript
const ws = new WebSocket("wss://app.example.test/ws");
let heartbeatTimer;
let heartbeatDeadline;
let pendingHeartbeat = null;

function sendApplicationHeartbeat() {
  if (ws.readyState !== WebSocket.OPEN) return;
  if (pendingHeartbeat !== null) return;

  const id = crypto.randomUUID();
  pendingHeartbeat = { id, sentAt: Date.now() };

  ws.send(JSON.stringify({
    type: "heartbeat",
    id,
    sentAt: pendingHeartbeat.sentAt
  }));

  heartbeatDeadline = setTimeout(() => {
    if (pendingHeartbeat && pendingHeartbeat.id === id) {
      ws.close();
    }
  }, 10000);
}

ws.addEventListener("open", () => {
  heartbeatTimer = setInterval(sendApplicationHeartbeat, 30000);
});

ws.addEventListener("message", (event) => {
  let message;
  try {
    message = JSON.parse(event.data);
  } catch {
    return;
  }

  if (message.type === "heartbeat_ack" &&
      pendingHeartbeat &&
      message.id === pendingHeartbeat.id) {
    const rttMs = Date.now() - pendingHeartbeat.sentAt;
    console.log("Application heartbeat RTT:", rttMs);
    clearTimeout(heartbeatDeadline);
    pendingHeartbeat = null;
  }
});

ws.addEventListener("close", () => {
  clearInterval(heartbeatTimer);
  clearTimeout(heartbeatDeadline);
});
~~~

This is **illustrative code**, not a complete production client. It does not handle stale socket instances, reconnect races, page lifecycle, auth refresh, or component-unmount cleanup. The wall-clock timer in the example is for readability; applications should consider a monotonic timer when measuring RTT.

In real implementations, you need:
- A timeout on pending heartbeats.
- Avoiding sending a new heartbeat while an unacknowledged probe is outstanding, or managing a bounded ID set.
- Clearing timers on close, reconnect, or component unmount.
- Handling browser sleep/background throttling without assuming the server died solely from delayed timers.
- Authenticating sessions and rate-limiting heartbeats on the server.

### 5.3. Server-Sent Ping Is an Effective Way to Check Browser Peers

~~~text
Application server
    │ Ping(nonce)
    ▼
Nginx WebSocket tunnel
    │
    ▼
Browser WebSocket implementation
    │ Automatic Pong(same payload)
    ▼
Nginx tunnel
    │
    ▼
Application server receives Pong
~~~

The server can use control-frame heartbeats without requiring JavaScript handling. This detects when a peer stops responding at the protocol level. However, if you need the browser to confirm the UI processed data or the user session remains valid, use application-layer messages/acks.

## 6. Responsibilities of Server, Client, and Nginx

### 6.1. Server-Side Responsibilities

A WebSocket server can be responsible for:

1. Choosing the Ping interval based on Nginx, load balancer, and NAT timeouts as well as dead-peer detection requirements.
2. Sending Pings with a payload/nonce to identify probes.
3. Tracking corresponding Pongs and measuring RTT.
4. Setting a Pong deadline; if exceeded, marking the connection unhealthy and starting close/cleanup.
5. Releasing subscriptions, room memberships, sessions, and resources upon close.
6. Defending against heartbeat floods or clients sending heartbeats too quickly.
7. Distinguishing protocol-level peer liveness from healthy application/dependencies.

Many WebSocket server libraries automatically reply Pong upon receiving Ping, while periodic Ping emission, timeout tracking, and Pong event handling usually require configuration or application code. Verify the behavior of your library.

### 6.2. Client-Side Responsibilities

Clients should:

- Watch open/message/error/close events.
- Handle application heartbeats if required by the protocol.
- Detect disconnects and perform bounded reconnects.
- Avoid resending duplicate business operations when a connection drops between send and acknowledgement.
- Re-authenticate if needed after reconnect, re-register subscriptions, and resync missed state.
- Never treat a single Pong or an OPEN socket as proof that the user session is still valid.

For browsers, do not try to implement protocol Ping/Pong with standard JavaScript APIs; use application heartbeats when app-layer checks are needed.

### 6.3. Responsibilities of Nginx

An Nginx reverse proxy is responsible for:

- Forwarding the Upgrade handshake and transitioning to a tunnel when the upstream accepts.
- Passing data bidirectionally between client and upstream.
- Enforcing proxy read/write timeouts and managing connections/sockets.
- Logging handshake requests and HTTP outcomes; helping observe errors before/reaching the backend.

Nginx **does not emit periodic Pings itself**, does not generate application heartbeats, does not decide whether a user session remains valid, and does not know whether the backend processed a business message. Those policies belong to the WebSocket application or dedicated components.

## 7. Configuring Nginx as a WebSocket Reverse Proxy

### 7.1. Forwarding Upgrade and Connection

~~~nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ''      close;
    }

    upstream websocket_backend {
        server 10.20.0.11:9000;
        server 10.20.0.12:9000;
    }

    server {
        listen 443 ssl;
        server_name app.example.test;

        ssl_certificate     /etc/nginx/tls/app/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

        location /ws/ {
            proxy_pass http://websocket_backend;
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_read_timeout 75s;
            proxy_send_timeout 75s;
        }
    }
}
~~~

This is a standalone illustrative configuration; in an existing Nginx setup, add components into their proper contexts rather than nesting an `http` or `server` block inappropriately.

### 7.2. Role of map

`Upgrade` and `Connection` are hop-by-hop headers in HTTP. Proxies do not automatically forward them like standard end-to-end headers.

`map` produces `$connection_upgrade`:

- When the client sends `Upgrade: websocket`, the variable returns `upgrade`.
- When Upgrade is absent, the variable returns `close`.

Inside the WebSocket location, Nginx sends the appropriate Upgrade/Connection so the upstream recognizes the protocol-switch request. The upstream must actually return `101 Switching Protocols`; if the backend returns 200/404/500 instead of 101, no WebSocket tunnel is established.

### 7.3. proxy_read_timeout Limits Silence from Upstream

`proxy_read_timeout 75s` is not a cap on total WebSocket lifetime. It defines the maximum interval between consecutive reads from the upstream; if the upstream sends no data in that interval, Nginx may close the connection.

In a WebSocket tunnel, data from the backend toward Nginx can be:
- A server-sent WebSocket Ping frame.
- A WebSocket Pong frame replying to a client Ping.
- An application heartbeat ack.
- A business message.
- A Close frame or other protocol data.

If the server sends a Ping every 25 seconds and the browser replies with Pong automatically, Nginx regularly receives upstream traffic (Pong) before 75 seconds elapse. If the client sends no Ping and the server sends no Ping/message, the tunnel can sit idle past the timeout even though TCP remains ESTABLISHED.

### 7.4. Choosing a Timeout with Headroom

~~~nginx
location /ws/ {
    proxy_pass http://websocket_backend;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;

    proxy_read_timeout 75s;
    proxy_send_timeout 75s;
}
~~~

If the server sends protocol Pings every 25 seconds, a 75-second read timeout allows room for a couple of heartbeat cycles. These numbers are illustrative. Account for scheduling delays, CPU load, GC pauses, packet loss, RTT, and timeouts on load balancers in front of Nginx.

**Rule:** heartbeat traffic must appear in the exact direction the proxy is waiting to read. A heartbeat traveling only from client to backend without triggering return data upstream → Nginx may not refresh `proxy_read_timeout`.

### 7.5. proxy_send_timeout and send_timeout

- `proxy_send_timeout` limits the wait between writes from Nginx to upstream.
- `send_timeout` applies to Nginx sending data to the client.
- `proxy_read_timeout` applies to Nginx reading data from upstream.

These are timeouts between I/O operations, not total session duration. A WebSocket can live for hours if valid activity flows and every layer permits it; it can also be closed early by a CDN, load balancer, NAT, client, or backend.

## 8. Heartbeats Must Flow in the Right Direction to Keep the Tunnel Alive

### 8.1. Server Sends Ping, Browser Replies Pong

~~~text
Application server            Nginx                  Browser
       │                         │                       │
       │ Ping                     │                       │
       ├────────────────────────>│──────────────────────>│
       │                         │                       │
       │                         │              Automatic Pong
       │<────────────────────────┤<──────────────────────┤
       │                         │                       │
       │       upstream data received in proxy           │
~~~

This is an effective pattern for keeping tunnel activity flowing and checking peer liveness. **As soon as Nginx reads the Ping sent by upstream, upstream read activity is refreshed**; the automatic Pong from the browser also returns to the server, letting the application confirm the peer responded. If the browser does not return Pong, the server must detect the timeout and close/clean up the connection; merely keeping on sending Pings keeps upstream activity alive without proving the peer is alive.

### 8.2. Client Sends Ping, Server Replies Pong

A non-browser client (such as a service or CLI with a WebSocket library supporting control Pings) can proactively send Ping:

~~~text
Client library               Nginx                 Server
      │                        │                      │
      │ Ping                   │                      │
      ├───────────────────────>│─────────────────────>│
      │                        │                      │
      │                        │                 Pong
      │<───────────────────────┤<─────────────────────┤
~~~

Pong from the server travels in the upstream → Nginx direction, so it also produces upstream read activity. However, standard browser JavaScript cannot emit control Pings this way.

### 8.3. Client Sends Application Heartbeat, Server Acks

~~~text
Browser JS                    Nginx                 App handler
    │                            │                      │
    │ data: heartbeat(id=K)       │                      │
    ├───────────────────────────>│─────────────────────>│
    │                            │                      │ process message
    │ data: heartbeat_ack(K)     │                      │
    │<───────────────────────────┤<─────────────────────┤
~~~

This verifies the path through to the application handler if the ack is emitted only after handler execution. The ack message from backend to client also refreshes upstream read activity at Nginx.

If the server receives the heartbeat without sending an ack, the client knows it sent bytes but cannot know whether the server processed them; Nginx may likewise receive no data from upstream within the wait window.

### 8.4. Cases That Do Not Refresh proxy_read_timeout

| Scenario | Does Nginx Receive Data from Upstream? | Impact on proxy_read_timeout |
|---|---|---|
| Server sends Ping frame | Yes | Counts as an upstream read event |
| Client sends Ping, server replies Pong | Yes, when Pong returns | Refreshes when Nginx receives Pong |
| Client sends app ping, server sends ack | Yes, when ack returns | Refreshes when Nginx receives ack |
| Client sends data only, server stays silent | Not guaranteed | Do not assume read timeout is refreshed |
| Pure kernel TCP ACK | Not WebSocket data read by proxy | Does not replace heartbeat |
| OS TCP keepalive probe | Not a WebSocket message from upstream | Should not be assumed to reset proxy_read_timeout |
| Server sends nothing and connection is idle | No | Can expire proxy_read_timeout |

This is why heartbeats must be designed around **traffic direction and timeouts of every intermediary**, not an arbitrary period.

## 9. Designing the Heartbeat Interval and Missed-Pong Threshold

### 9.1. Choosing the Ping Interval

Suppose Nginx `proxy_read_timeout` is 75 seconds, a front CDN closes idle WebSockets after 90 seconds of no traffic, and the application wants to detect unresponsive peers within ~60 seconds. You might start testing server Pings every 25 seconds:

~~~text
t=0s     Server sends Ping #1
t=25s    Server sends Ping #2
t=50s    Server sends Ping #3
t=75s    Nginx inactivity timeout if no upstream data
~~~

With Ping/Pong working normally, Pong arriving after each Ping generates upstream → Nginx traffic before the timeout. Moreover, **the Ping sent by the server is itself upstream data read by Nginx**, resetting `proxy_read_timeout` as it passes through the proxy. The server still needs to track Pongs separately to detect unresponsive browsers/peers; keeping on sending Pings without checking Pongs would keep the tunnel open even when the peer is dead.

The heartbeat interval must be shorter than the smallest idle timeout along the entire path, with margin for scheduling, network delay, and jitter. Never set the interval equal to the proxy/LB timeout.

### 9.2. Pong Wait Timeout

The server can configure three parameters:

- `ping_interval`: time between Pings.
- `pong_timeout`: wait time for a Pong to a Ping.
- `missed_pong_limit`: consecutive unacknowledged probes before closing the connection.

Illustrative example:

| Parameter | Value | Meaning |
|---|---:|---|
| Ping interval | 25s | Send probe every 25 seconds |
| Pong timeout | 10s | Each Ping requires a reply within 10 seconds |
| Missed pong limit | 2 | Two consecutive missed Pongs mark peer dead |
| Nginx proxy_read_timeout | 75s | Proxy closes if upstream sends no data for 75 seconds |

Choose these parameters together. If the Pong timeout is too long, dead-peer detection is slow; if too short, mobile networks or busy event loops can cause false positives.

### 9.3. Avoiding Synchronized Pings Across Thousands of Connections

If many connections open at the same time and the server schedules Ping timers on the exact same period, tens of thousands of connections can emit Pings simultaneously. That creates spikes on CPU, network, and schedulers.

Spread heartbeat schedules using jitter:

~~~text
Base Ping interval: 25 seconds
Each connection picks a small random offset within allowed bounds
Connection A: 23.8s, 48.9s, 74.1s...
Connection B: 26.2s, 51.0s, 76.4s...
~~~

Jitter must still keep heartbeats earlier than the proxy/LB idle timeout with safe margin. Never use jitter large enough to push some connections past the timeout.

### 9.4. RTT and Detection Thresholds

If Ping is sent at `t0` and the matching Pong arrives at `t1`:

\[
RTT = t_1 - t_0
\]

Track median, p95, p99 RTT, and Pong timeout rates. A fixed 1-second threshold does not suit all clients; mobile networks, roaming, and server load create varying RTTs.

Distinguish:
- **Single probe timeout**: Pong not yet received on time.
- **Connection dead**: policy threshold has enough evidence to close/reconnect.
- **Application unhealthy**: business heartbeat or dependency health check failed.
- **Network degraded**: RTT/loss increased, yet the connection still responds.

Do not close a session over a single elevated RTT sample if the application can tolerate network jitter.

## 10. Server-Side Heartbeat Handling

### 10.1. Simple State Machine

~~~text
CONNECTED
   │
   ▼
WAIT_UNTIL_NEXT_PING
   │ timer
   ▼
PING_SENT (nonce, sent_at)
   │
   ├── Pong with matching nonce within deadline
   │       └── update RTT -> CONNECTED
   │
   └── deadline expired
           │
           ▼
      MISSED_PONG
           │
           ├── still within allowed threshold -> retry
           │
           └── threshold exceeded -> close connection
                               │
                               ▼
                         CLEANUP SESSION
~~~

Each connection needs independent heartbeat state, while timers and tasks must be bounded. On connection close, cancel timers, clear pending nonces, and release subscriptions.

### 10.2. Server Pseudocode

Simulated example of a WebSocket server library API; replace method/event names for your real library:

~~~javascript
function startHeartbeat(connection) {
  let pending = null;
  let missed = 0;

  function sendPing() {
    if (connection.readyState !== OPEN || pending !== null) return;

    const nonce = createRandomNonce();
    pending = {
      nonce,
      sentAt: monotonicNow(),
      timeout: null
    };

    connection.ping(nonce);

    pending.timeout = setTimeout(() => {
      if (pending === null || pending.nonce !== nonce) return;

      missed += 1;
      pending = null;

      if (missed >= 2) {
        connection.close(4000, "heartbeat timeout");
      }
    }, 10000);
  }

  const timer = setInterval(sendPing, 25000);
  sendPing();

  connection.on("pong", (payload) => {
    if (pending === null || !samePayload(payload, pending.nonce)) return;

    clearTimeout(pending.timeout);
    recordPingRtt(monotonicNow() - pending.sentAt);
    pending = null;
    missed = 0;
  });

  connection.on("close", () => {
    clearInterval(timer);
    if (pending !== null) clearTimeout(pending.timeout);
    pending = null;
  });
}
~~~

This is pseudocode explaining logic, not a universal API across all libraries. Check how your library sends Ping, emits Pong events, manages timers, bounds pending probes, and behaves under event-loop congestion.

A sound implementation typically keeps only one pending Ping per connection; if sending concurrent Pings, use a bounded nonce → timestamp map with limits to prevent memory growth.

### 10.3. Monotonic Clock vs. System Time

Measure RTT using a monotonic clock because system wall clocks can be adjusted by NTP or operators. Wall-clock timestamps suit log correlation, not measuring short intervals accurately.

You do not need to send internal server timestamps in payloads to clients just to calculate RTT; the server can retain the Ping send time in per-connection memory and compare when Pong returns.

### 10.4. Closing Connections and Cleanup

When exceeding the missed-Pong threshold:

1. Mark the connection unhealthy.
2. Send a Close frame with an appropriate code/reason if the transport still works.
3. Wait a bounded time for the close handshake if the library supports it.
4. Close the socket when the handshake cannot finish.
5. Remove subscriptions, room memberships, timers, and resources.
6. Emit metrics/logs about the close reason without logging sensitive payloads.

Do not invent arbitrary application close codes without documentation. Private-use codes within the allowed range may be used under internal contracts. `1006` is an observation code for abnormal closure and **must not be sent in a Close frame**.

## 11. Application Heartbeat in the Browser

### 11.1. Server Processes Message and Sends Ack

Server-side pseudocode example:

~~~javascript
async function onWebSocketMessage(connection, rawMessage) {
  const message = parseJsonSafely(rawMessage);

  if (message?.type !== "heartbeat") {
    return handleBusinessMessage(connection, message);
  }

  validateHeartbeatSchema(message);
  validateSession(connection);

  connection.send(JSON.stringify({
    type: "heartbeat_ack",
    id: message.id,
    serverTime: new Date().toISOString()
  }));
}
~~~

If the ack confirms only that the handler received the message, do not describe it as proving the database/queue processed it. If the goal is checking dependencies, use a dedicated health message type with clear timeouts and load bounds; do not execute heavy database queries every 20 seconds per connection.

### 11.2. Browser Heartbeat with a Deadline

Illustrative example with a basic timeout:

~~~javascript
let ws;
let heartbeatTimer;
let heartbeatDeadline;
let pendingId = null;

function clearHeartbeatTimers() {
  clearInterval(heartbeatTimer);
  clearTimeout(heartbeatDeadline);
  heartbeatTimer = undefined;
  heartbeatDeadline = undefined;
  pendingId = null;
}

function sendHeartbeat() {
  if (!ws || ws.readyState !== WebSocket.OPEN) return;
  if (pendingId !== null) return;

  const id = crypto.randomUUID();
  pendingId = id;

  ws.send(JSON.stringify({
    type: "heartbeat",
    id
  }));

  heartbeatDeadline = setTimeout(() => {
    if (pendingId === id) ws.close(4000, "heartbeat timeout");
  }, 10000);
}

function onSocketOpen() {
  clearHeartbeatTimers();
  heartbeatTimer = setInterval(sendHeartbeat, 30000);
}

function onSocketMessage(event) {
  let message;
  try {
    message = JSON.parse(event.data);
  } catch {
    return;
  }

  if (message.type === "heartbeat_ack" && message.id === pendingId) {
    clearTimeout(heartbeatDeadline);
    heartbeatDeadline = undefined;
    pendingId = null;
  }
}

function onSocketClose() {
  clearHeartbeatTimers();
  scheduleReconnectWithBackoff();
}
~~~

This code illustrates the flow only. Real code must handle stale socket instances, reconnect races, page lifecycle, pending messages, auth refresh, and component unmount cleanup.

### 11.3. Browser Timers Are Not Exact

Browsers throttle timers when tabs are in the background, devices sleep, battery saver engages, or the OS suspends an app. A late JavaScript timer is not sufficient proof that the server is dead.

Design for:
- Tolerance for foreground/background states.
- Preferring server-initiated protocol Pings to check peer liveness while the browser stack remains active.
- Checking readyState and re-syncing state when the page returns to the foreground.
- Avoiding a reconnect storm when many tabs wake up together.
- Never treating heartbeats as session re-authentication; the server still requires expiry/authorization enforcement.

## 12. Reconnecting After a Heartbeat Failure

### 12.1. Closing a Connection Is Not the End of Business Logic

Once a WebSocket closes, the client may need to:
1. Establish a new connection.
2. Re-send a valid token/session or re-authenticate.
3. Re-register channels/rooms/subscriptions.
4. Send the last received cursor/sequence to retrieve missed data.
5. Synchronize current state from the server.
6. Resolve in-flight operations whose outcome is unknown.

For action-creating messages, clients should not automatically replay them without an operation ID/idempotency key and deduplication. A WebSocket reconnect does not turn a previously sent message into "unprocessed."

### 12.2. Exponential Backoff and Jitter

Do not reconnect continuously every 100 ms. If a backend or network fails, thousands of clients reconnecting immediately can overload the system.

Policy example:

~~~text
Attempt 1: random wait 0–1 second
Attempt 2: random wait 0–2 seconds
Attempt 3: random wait 0–4 seconds
Attempt 4: random wait 0–8 seconds
...
Maximum cap: 30 seconds
Reset backoff once connection stays stable long enough
~~~

Jitter spreads retry attempts over time. Specific values depend on SLOs and capacity. You can combine max retry counts, device online/offline detection, contract-provided Retry-After hints, and circuit breakers at the right layer.

### 12.3. Avoiding Reconnect Storms After Deployment

When Nginx or a backend restarts, many WebSockets can close nearly simultaneously. If all clients reconnect at once, a newly started backend receives a massive wave of handshakes.

Solutions:
- Backoff with full/equal/decorrelated jitter.
- Handshake/authentication rate limiting.
- Readiness verification before accepting new connections.
- Batched/canary rollouts.
- Maintaining capacity headroom for reconnects.
- Staged client resubscription avoiding unnecessary full data reloads.

## 13. Timeouts Across Nginx, Load Balancers, and NAT

### 13.1. proxy_read_timeout Is Not WebSocket Max Lifetime

`proxy_read_timeout 75s` sets the wait interval between consecutive reads from upstream. If the upstream sends no data in this window, Nginx closes the connection. It does not say "a WebSocket may live at most 75 seconds."

A WebSocket can operate for hours if heartbeats/messages arrive on time and intermediaries allow it. Conversely, the connection can close early if the backend sends nothing.

### 13.2. Timeouts to Evaluate Together

| Component | Timeout/Limit | Meaning |
|---|---|---|
| Nginx | `proxy_read_timeout` | Wait interval between reads from upstream |
| Nginx | `proxy_send_timeout` | Wait interval between writes to upstream |
| Nginx | `send_timeout` | Wait interval between sending data to client |
| CDN/load balancer | Idle timeout | May close tunnel when no traffic is seen |
| NAT/firewall | Connection state timeout | May evict idle connection mapping |
| Application server | Heartbeat/Pong deadline | Evaluates whether peer responds |
| Client | App heartbeat deadline | Evaluates whether server application acks |
| Auth/session | Session expiry | Whether access permissions remain valid |

The smallest value on the path typically determines whether an idle connection survives. Never look solely at Nginx if a CDN/LB sits in front.

### 13.3. TCP Keepalive Differs from WebSocket Heartbeat

`proxy_socket_keepalive on` enables the TCP keepalive socket option for upstream connections:

~~~nginx
location /ws/ {
    proxy_pass http://websocket_backend;
    proxy_socket_keepalive on;
}
~~~

TCP keepalive probes are kernel-driven, usually on OS-level timers. They help detect certain peer/network dead conditions, yet:
- Do not prove the application handler is processing.
- Do not replace WebSocket Ping/Pong or application heartbeats.
- Do not guarantee refreshing `proxy_read_timeout`, because TCP probes are not WebSocket data Nginx reads from upstream.
- Do not guarantee every type of NAT/LB preserves state as desired.

Do not conflate TCP keepalive and WebSocket heartbeats into a single mechanism.

## 14. Load Balancing, Session Affinity, and Graceful Drain

### 14.1. Backend Is Selected at Handshake

When Nginx receives a WebSocket handshake and selects an upstream, the tunnel generally stays bound to the backend that accepted that handshake for the connection's lifetime. Nginx does not move an open WebSocket from backend A to B merely because the load-balancing algorithm changes or DNS returns a new IP.

~~~text
Handshake 1 -> Backend A -> tunnel stays until closed
Handshake 2 -> Backend B -> separate tunnel
Handshake 3 -> Backend A -> separate tunnel
~~~

Backends must have capacity for long-lived connections. Some clients may keep tunnels open for hours, even when regular HTTP requests are very short.

### 14.2. Scaling Up/Down

When scaling up, new connections can be distributed to new backends via upstream selection. Existing connections do not automatically shift to new replicas.

When scaling down or rolling out a deploy:
- Stop accepting new connections on the replica being drained.
- Notify the application/clients to prepare to reconnect if needed.
- Let active sessions close cleanly during a grace period.
- After the deadline, close remaining connections.
- Clients reconnect with backoff/jitter and resubscribe.

If the backend holds local in-memory state, account for reconnects landing on a different replica. Session/subscription state should be recreated or stored in a shared system.

### 14.3. Sticky Sessions Do Not Replace Heartbeats

Session affinity can route a client's new connections to one backend under the configured mechanism, but it does not confirm that backend is healthy and does not migrate old tunnels. Heartbeats check liveness; load balancing decides the backend for new connections; session stores determine how state is restored.

## 15. Security and Resource Limits for Heartbeats

### 15.1. Preventing Heartbeat Floods

If a client sends an application heartbeat every 10 ms, the server must parse/validate and respond to hundreds of messages per second per connection. Across thousands of connections, cost escalates quickly.

Requirements:
- Pick a reasonable interval; do not send heartbeats faster than the detection goal requires.
- Limit concurrent in-flight heartbeats.
- Rate limit per connection/user/tenant.
- Ignore or close connections violating the contract.
- Keep payloads small and schemas simple.
- Track heartbeat share of total messages and CPU/event-loop impact.

Control Pings can also be abused; WebSocket servers must enforce frame rate limits and handle control frames appropriately.

### 15.2. Do Not Use Heartbeats Instead of Authorization

A client successfully sending heartbeats does not mean its token is still valid or the user is allowed in every room. The server must check session expiry, authorize every subscription/action, and revoke connections when required.

Never put access tokens, session secrets, or personal data inside Ping/Pong payloads. Control payloads can appear in debug tooling/logs of some libraries.

### 15.3. Close Codes and Close Reasons

Applications should record clear close reasons: peer timeout, session expired, server draining, policy violation, or internal error. Use appropriate close codes per the RFC and application contract; never emit reserved internal-state codes where disallowed.

`1000` normally denotes normal closure; `1001` is going away. `1006` is only a client-observable value for abnormal closure and must never be transmitted on the wire in a Close frame. Document any private-use application codes and how clients should handle them.

## 16. Logging, Metrics, and Diagnostics

### 16.1. Nginx Access Logs Primarily Record the HTTP Handshake

~~~nginx
log_format websocket_audit
    'time=$time_iso8601 client=$remote_addr host=$host '
    'request="$request" status=$status '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'request_time=$request_time '
    'upgrade="$http_upgrade" connection="$connection_upgrade"';

server {
    location /ws/ {
        access_log /var/log/nginx/websocket-access.log websocket_audit;
        proxy_pass http://websocket_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_read_timeout 75s;
    }
}
~~~

A successful handshake usually logs status `101`. However, Nginx access logs do not record individual WebSocket frames or individual application heartbeats. `request_time` reflects how long the request/tunnel ran as logged by Nginx, not Ping/Pong counts or per-message latency.

In a complete configuration, declare `log_format` in the `http` context and place `access_log` in `server` or `location`. The snippet above shows two fragments of one example and assumes `$connection_upgrade` was already defined via `map` as in the WebSocket configuration section.

To observe heartbeats, the application server must emit its own metrics/logs.

### 16.2. Metrics to Collect

| Metric | Meaning |
|---|---|
| Active WebSocket connections | Number of currently open tunnels |
| Handshake success/failure | Upgrade success rate, auth/route/upstream errors |
| Ping sent / Pong received | Control heartbeat activity |
| Pong RTT p50/p95/p99 | Peer round-trip latency |
| Missed Pong / heartbeat timeout | Connections failing to respond per policy |
| Application heartbeat ack latency | Time taken for handler to reply |
| Close code/reason | Why sessions terminated |
| Reconnect rate | Reconnect pressure after failures/deploys |
| Messages per connection | Usage levels and anomalies |
| Event loop lag / worker saturation | Whether server load caused missed heartbeats |
| Upstream 502/504/reset | Proxy/backend failures |

Distinguish network-induced heartbeat timeouts from event-loop-lag timeouts. If many connections miss Pongs simultaneously during CPU/event-loop saturation, the cause is likely an overloaded backend rather than all clients losing connectivity at once.

### 16.3. Correlation IDs and Session IDs

You can link:
- Nginx HTTP handshake request ID.
- Application-generated connection/session ID.
- Policy-protected or hashed user/tenant ID.
- Backend instance/Pod.
- Ping nonce, RTT, and close reason.

An HTTP request ID identifies only the handshake request, not necessarily every message across a long-lived WebSocket session. Never log sensitive payloads or tokens to build correlation.

## 17. Testing WebSocket and Heartbeats

### 17.1. Checking Nginx Configuration

~~~bash
sudo nginx -t
sudo nginx -T
~~~

`nginx -t` validates syntax and some references; `nginx -T` shows the loaded `map`, `location`, Upgrade/Connection headers, and timeouts. Neither command verifies whether the backend returns 101 or whether heartbeats actually run.

After reviewing configuration, apply per environment. With systemd:

~~~bash
sudo systemctl reload nginx
~~~

Containers/Kubernetes require their own reload/rollout procedures. Make sure you test the right binary, config file, and replicas.

### 17.2. Testing the HTTP Upgrade Handshake

An HTTP tool can check the handshake with a request like:

~~~bash
curl -i --http1.1 \
  --max-time 3 \
  -H 'Host: app.example.test' \
  -H 'Upgrade: websocket' \
  -H 'Connection: Upgrade' \
  -H 'Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==' \
  -H 'Sec-WebSocket-Version: 13' \
  http://127.0.0.1:8080/ws/notifications
~~~

This command demonstrates the HTTP handshake; ordinary curl is not a full interactive WebSocket tool for checking Ping/Pong, messages, and close frames. Expect 101 and valid Upgrade headers. If the backend returns 404/200/502, check routes, Host, forwarded headers, and upstream logs.

When the handshake succeeds, the tunnel stays open, so `--max-time 3` intentionally terminates the check after a few seconds. Curl may exit with a timeout code after printing the `101` response; in this test, verify the `101` headers before interpreting the exit code.

With HTTPS, use `https://`/`wss://` URLs and verify certificates/hostnames per environment; never treat bypassing certificate verification as proof of valid production TLS.

### 17.3. Using Dedicated WebSocket Tools

You can use a CLI WebSocket client or framework test client capable of:
- Connecting through Nginx.
- Sending/receiving text/binary messages.
- Sending control Pings and observing Pongs if supported by the library.
- Automatically answering Pings.
- Closing connections and simulating network drops.
- Printing timestamps and RTT.

Check tool documentation before assuming flags/commands support control Pings. Some CLIs send only data messages without direct control-frame options.

### 17.4. Test Matrix

| Scenario | What to Verify |
|---|---|
| Valid handshake | Nginx returns 101, backend receives right Host/path |
| Missing Upgrade | Request is not misclassified as a WebSocket tunnel |
| Backend does not return 101 | Nginx does not fake a successful handshake |
| Server Ping, browser client | Browser auto-replies Pong; server logs RTT |
| Client Ping, server library | Server returns Pong with matching payload |
| Browser app heartbeat | Server acks matching ID; browser receives right message |
| Lost Pong | Server detects missed probe per threshold |
| Blocked backend event loop | Increased RTT/timeouts are observed |
| Small Nginx proxy_read_timeout | Idle tunnel closes as expected |
| CDN/LB idle timeout shorter than Nginx | Identify exact layer closing connection |
| Client sleep/background | Delayed timers do not cause reconnect storm |
| Rolling deployment | Connections drain and clients reconnect smoothly |
| Backend crash | Client receives close/error and resyncs state |
| Heartbeat flood | Server enforces rate limit/resource policy |
| Session expired | Server revokes connection and prevents heartbeats from extending unauthorized access |

## 18. Common Errors and Fixes

| Symptom | Possible Cause | Investigation Direction |
|---|---|---|
| Handshake returns 200 instead of 101 | Upgrade/Connection not forwarded or backend did not recognize handshake | Check map, headers, and backend response |
| Nginx returns 400/404 | Wrong path, Host, auth, or virtual host | Check location, proxy_pass URI, and backend logs |
| Handshake returns 502 | Upstream unreachable or backend error | Error log, upstream address/port |
| Connection closes around 60/75 seconds | proxy_read_timeout or intermediary idle timeout | Check upstream→Nginx traffic and shortest timeout |
| Client sends app ping yet Nginx still times out | Backend returns no app ack or produces no upstream data | Check heartbeat direction and server handler |
| Browser fires no Pong event | WebSocket API does not expose control Pong | Use server-side Ping or application heartbeat |
| Server sends Ping yet gets no Pong | Dead peer/network, library not handling, congested event loop | Check client library, RTT, server event loop |
| Pong arrives yet app still fails | Control frames do not verify business logic/dependencies | Use separate application-level health/ack |
| Connection alive yet user session expired | Heartbeat does not replace authorization | Revalidate session and revoke access |
| Many simultaneous reconnects after deploy | Missing backoff/jitter or drain plan | Stagger reconnects and roll out in batches |
| CPU spikes due to heartbeats | Too frequent interval or heavy ack processing | Lower frequency, shrink payload, cap concurrency |
| Old backend still holds many sockets | Existing tunnels do not auto-migrate | Drain, controlled close, and reconnect |
| WebSocket drops despite TCP keepalive enabled | Confusing TCP probes with proxy/app heartbeats | Check proxy_read_timeout and WebSocket traffic |
| Ping/Pong healthy yet database unresponsive | Protocol liveness differs from application readiness | Dependency metrics, app health check, and circuit breaker |

### 18.1. Diagnostic Sequence

1. Verify whether the handshake returned 101; if not, fix HTTP Upgrade/routing/auth first.
2. Identify which layer closes the connection: client, Nginx, CDN/LB, backend, or NAT.
3. Read Nginx error/access logs, especially close timestamps and upstream status.
4. Check whether the server emits periodic Pings/messages.
5. Check whether matching Pongs return to the server; measure RTT and missed counts.
6. If using application heartbeats, confirm the handler receives messages and returns acks.
7. Compare `proxy_read_timeout` against upstream → Nginx heartbeats and timeouts of every layer.
8. Inspect backend event loop, CPU, workers, session cleanup, and rolling deploys.
9. Re-test in staging with packet loss, delay, client sleep, and controlled backend restarts.

Never raise timeouts indefinitely to hide heartbeat bugs. If a server has lost processing ability, keeping thousands of tunnels open longer only increases consumed resources.

## 19. Practice Exercises with Suggested Answers

### Exercise 1 — Distinguishing Ping/Pong and JSON Heartbeat

An application sends `{"type":"ping"}` via `ws.send()` and the server replies `{"type":"pong"}`.

**Hint:** This is an application data message, not a control frame. Control Ping/Pong frames use distinct opcodes and are handled at the protocol/library layer.

### Exercise 2 — Browser Sees No Pong Event

The server sends a WebSocket Ping every 20 seconds; the browser stays connected, yet JavaScript sees no Pong event.

**Hint:** The standard browser WebSocket API does not expose control Ping/Pong events. The browser responds to Ping at the protocol layer; the server-side library observes the Pong. If JavaScript needs an app ack, use an application heartbeat.

### Exercise 3 — Nginx Closes After Timeout

Nginx sets `proxy_read_timeout 60s`. The browser sends only an application heartbeat to the server every 30 seconds; the server sends no ack/message back to the client.

**Hint:** You cannot rely on the tunnel staying open. `proxy_read_timeout` waits for data from upstream; client→upstream traffic alone does not refresh the upstream read timeout. The server should send Pings or acks/messages on an appropriate interval.

### Exercise 4 — Selecting a Heartbeat Interval

Nginx read timeout is 75 seconds and CDN idle timeout is 90 seconds. The server plans to send Ping every 80 seconds.

**Hint:** An 80-second interval exceeds Nginx's read timeout, so the tunnel may close before the next Ping. Pick an interval shorter than the smallest timeout with margin, then measure RTT/jitter and verify every layer.

### Exercise 5 — Does Pong Prove the Backend Is Healthy?

The server sends Ping and receives Pong in 15 ms, yet the chat API fails to save messages because the database is unavailable.

**Hint:** No. Pong proves the peer responds to control frames, not that the database or business logic is healthy. Use dependency health metrics and post-processing application acknowledgements as appropriate.

### Exercise 6 — Two Pending Pongs

The server sends multiple Pings before receiving a reply and stores only a single timestamp.

**Hint:** There is risk of matching a Pong to the wrong probe or overwriting state. Keep one pending Ping per connection or use a bounded nonce/timestamp map with timeouts and cleanup.

### Exercise 7 — Reconnect Storm

After a deploy, 50,000 clients are disconnected simultaneously and all reconnect immediately.

**Hint:** Use exponential backoff with jitter, handshake rate limiting, batched rollout/drains, and readiness checks. Clients must resubscribe/sync state after reconnecting.

### Exercise 8 — TCP Keepalive Enabled Yet WebSocket Still Times Out

Nginx enables `proxy_socket_keepalive on`, yet the tunnel still closes after 60 seconds with no WebSocket traffic.

**Hint:** OS-managed TCP keepalive probes are not WebSocket data from upstream and do not replace `proxy_read_timeout`. Design server Ping/Pong or app heartbeat acks to send traffic in the right direction.

### Exercise 9 — Backend Rolling Deploy

Backend A holds 10,000 WebSocket tunnels. Deployment replaces A with B and DNS updates.

**Hint:** Open tunnels do not automatically migrate to B. Drain A, close sessions cleanly, let clients reconnect with backoff/jitter, and restore subscriptions/state from a shared system.

### Exercise 10 — Designing a Heartbeat Matrix

A browser dashboard connects through CDN → Nginx → two WebSocket backends. Nginx read timeout is 75 seconds; clients have background tabs and the app must detect lost sessions.

**Task:** Propose an interval, heartbeat mechanism, metrics, and at least eight test cases.

**Hint:** Start testing server control Pings every 20–25 seconds, track Pongs with an appropriate deadline, and ensure upstream→Nginx traffic before timeout. If application handler verification is needed, add a lower-frequency app heartbeat/ack. Collect active connections, ping/pong counts, RTT percentiles, missed pongs, app ack latency, close reasons, reconnect rates, and event loop lag. Test 101 handshake, browser auto-Pong, background client, blocked server event loop, dead backend, Nginx/LB idle timeout, packet loss, reconnect storm, session expiry, heartbeat flood, and rolling deploy. Finalize parameters from real measurements.

## 20. Pre-Deployment Checklist

- **Handshake:** Does Nginx forward Upgrade/Connection and does the backend return 101 correctly?
- **Heartbeat type:** Are you using protocol Ping/Pong, application heartbeats, or TCP keepalive?
- **Browser:** Did you avoid calling non-existent Ping/Pong APIs in the browser WebSocket API?
- **Traffic direction:** Does the heartbeat produce upstream → Nginx data often enough to satisfy `proxy_read_timeout`?
- **Timeouts:** Do the interval and Pong deadline have margin relative to Nginx/CDN/LB/NAT?
- **Peer detection:** Are nonces, pending probes, missed thresholds, and timer cleanup implemented?
- **App health:** Do you distinguish Pong from application acknowledgements/dependency health?
- **Reconnect:** Are exponential backoff/jitter, retry caps, resubscription, and state recovery implemented?
- **Scale/deploy:** Do you drain long-lived connections and mitigate reconnect storms?
- **Security:** Are authentication, authorization, rate limits, and small heartbeat payloads enforced?
- **Observability:** Are RTT, missed Pongs, active connections, close codes, reconnect rates, and event loop lag tracked?
- **Testing:** Have you tested idle timeout, blocked backend, client sleep, packet loss, 502/504, and rolling deploy?

## 21. Summary

1. **WebSocket Ping/Pong are control frames** per RFC 6455; Ping requires a matching Pong reply whose payload is echoed back.
2. **Application heartbeats are separate data messages** defined by the application; they can verify application handlers if the ack is sent after processing.
3. **The browser WebSocket API does not let JavaScript send/observe control Ping/Pong**; browsers reply to Pings at the protocol layer. Use app heartbeats when JavaScript needs to check app responsiveness.
4. **Nginx does not generate heartbeats itself.** It forwards the tunnel and enforces timeouts; the application/server is responsible for Ping/Pong intervals, missed thresholds, and cleanup.
5. **`proxy_read_timeout` is the wait interval between reads from upstream**, not a maximum lifetime. Heartbeats must generate traffic in the right direction to keep the tunnel open.
6. **TCP keepalive, WebSocket Ping/Pong, and application heartbeats are distinct.** Enabling one does not replace the other two.
7. **Reconnects require backoff/jitter and state recovery.** A new connection does not automatically recover messages or guarantee prior business operations were not already processed.
8. **Measure liveness and readiness separately.** Pong shows protocol responsiveness; application health requires appropriate metrics/acks.
9. **Test end-to-end:** CDN/LB, Nginx, backend, browser timers, NAT, event loops, and rolling deploys can all affect WebSocket lifetime.

A good heartbeat is not sending Pings as fast as possible. It is a policy whose interval, timeout, and missed threshold are tuned to the shortest idle timeout on the path, backend capacity, and the failure-detection speed the application requires. Nginx's role is forwarding the tunnel; the application must define what a live peer means, when to close a session, and how to recover safely after a reconnect.

**Official references:**

- [The WebSocket Protocol — RFC 6455](https://www.rfc-editor.org/rfc/rfc6455)
- [Nginx WebSocket proxying](https://nginx.org/en/docs/http/websocket.html)
- [Nginx HTTP proxy module — proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout)
- [MDN — WebSocket API](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket)
