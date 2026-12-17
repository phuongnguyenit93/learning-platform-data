# Server-Sent Events: Buffering, Timeouts, and Disconnect Detection

## 1. Scenario: Backend Emits Events, Yet Browser Does Not Receive Immediately

An order-progress tracking application uses **Server-Sent Events (SSE)** to send status updates from the server to the browser in real time. Connecting directly to the backend `http://127.0.0.1:3000/events` displays events continuously, yet after placing Nginx in front, users wait a long time and then see many events arrive all at once. In another environment, the connection drops after roughly one minute even though Nginx is healthy.

Those can be two distinct issues:

1. **Buffering:** Nginx, the backend, middleware, or a fronting proxy holds data instead of forwarding each batch to the client as data becomes available.
2. **Timeouts:** a component concludes the connection has been idle too long when no bytes traverse it.
3. **Disconnect detection:** the browser navigated away or the network dropped, yet the app retains subscriptions/timers, or lacks a way for the client to reconnect and resume from the last received event.

This lesson belongs to the **Data Streaming** chapter in the **NETWORK_PROXY_NGINX** module, focusing on Nginx as a web server and reverse proxy. These mechanisms relate directly to `location`, `upstream`, TLS/HTTPS, load balancing, logging, access control, caching, and operating alongside other long-lived protocols such as WebSocket or gRPC.

**After this lesson, learners can:**

1. Explain what SSE is and distinguish it from polling, WebSocket, and gRPC streaming.
2. Describe the syntax of `data:`, `event:`, `id:`, `retry:` lines, and comment-based heartbeats.
3. Explain why `proxy_buffering off` and `X-Accel-Buffering: no` can reduce event delivery latency.
4. Select and verify `proxy_read_timeout` based on the interval between two backend writes, rather than viewing it as maximum stream lifetime.
5. Distinguish timeouts across Nginx, backend, load balancers, CDNs, browsers, and networks.
6. Detect disconnects with appropriate signals, handle reconnect/`Last-Event-ID`, and avoid resource leaks.
7. Configure, test, and diagnose an Nginx → backend SSE path using logs and per-event receipt timestamps.

## 2. How Does SSE Work?

SSE is a **unidirectional server → client** mechanism over HTTP. The client sends an HTTP request, and the server returns a response with content type `text/event-stream` and then **keeps the response open** to send new events over time.

~~~mermaid
sequenceDiagram
    participant B as Browser EventSource
    participant N as Nginx reverse proxy
    participant A as Backend /events
    B->>N: GET /events
    N->>A: GET /events
    A-->>N: 200 Content-Type: text/event-stream
    N-->>B: HTTP response headers
    loop On changes or heartbeat
        A-->>N: data: ... + blank line
        N-->>B: Forward event bytes early
    end
    Note over B,A: Response can stay open long; not a new HTTP request per event
~~~

On the browser side, the built-in API is typically `EventSource`:

~~~javascript
const events = new EventSource("/events");

events.onmessage = (message) => {
  console.log("Event:", message.data);
};

events.onerror = () => {
  console.log("SSE error; EventSource may reconnect automatically");
};
~~~

`EventSource` typically reopens the connection automatically when lost, following browser rules and SSE directives. This does not mean every error recovers; the server can ask to stop retrying (for instance returning HTTP 204), authentication can fail, or the network may be down.

### SSE Is Not WebSocket

| Criterion | SSE | WebSocket |
| --- | --- | --- |
| Primary data direction | Server → client. | Bidirectional over a WebSocket session. |
| Common browser API | `EventSource`. | `WebSocket`. |
| Structure | HTTP response `text/event-stream`, UTF-8 text data. | WebSocket protocol with dedicated framing after handshake. |
| HTTP `Upgrade` | Does not require WebSocket Upgrade. | For WebSocket over HTTP/1.1, uses the Upgrade mechanism. |
| Automatic reconnect in client API | `EventSource` has built-in reconnect. | Applications usually implement reconnect themselves. |
| Application types | Notifications, job progress, dashboards, logs/tickers. | Two-way chat, games, real-time interactive apps. |

gRPC server streaming also transmits multiple messages from backend to client, yet uses a different protocol, framing, and usually HTTP/2 compared to SSE. Do not turn `grpc_pass` into `proxy_pass` or add WebSocket Upgrade headers merely because both systems "stream data."

### Why Can One HTTP Response Exist for a Long Time?

The server sends HTTP status + headers once, then writes multiple body chunks over time. Over HTTP/1.1, the response can use chunked transfer when appropriate; over HTTP/2, body bytes travel in DATA frames. **HTTP chunk or HTTP/2 frame boundaries are not SSE event boundaries**: the browser parses lines and blank lines inside the body to separate events.

You do not need to disable HTTP chunked encoding for SSE to work. What matters is that **event bytes are pushed through every layer and conform to valid SSE syntax**.

## 3. `text/event-stream` Format and Key Fields

An SSE HTTP response typically carries these headers:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream; charset=utf-8
Cache-Control: no-cache, no-transform
~~~

The response body is a UTF-8 text stream with line-based syntax. Illustrative example (each event ends with **a blank line**):

~~~text
retry: 3000

id: 101
event: progress
data: {"jobId":"J-42","percent":10}

id: 102
event: progress
data: {"jobId":"J-42","percent":35}

: keepalive

id: 103
event: done
data: {"jobId":"J-42","result":"ok"}

~~~

Meaning:

| Field | Role | Notes |
| --- | --- | --- |
| `data: ...` | Event payload. | One event can have multiple `data:` lines; the client joins lines with newlines. |
| `event: progress` | Optional event type. | Client subscribes via `addEventListener("progress", handler)`. |
| `id: 102` | Event ID supporting reconnection. | Requires a stable ID strategy if accurate replay is needed. |
| `retry: 3000` | Suggested reconnect delay in milliseconds. | Only valid integer values are processed per spec. |
| `: keepalive` | Comment line; commonly used as heartbeat. | Does not trigger an application data event when only a comment is sent. |
| Blank line | Ends an event block. | Missing blank line can cause the client to wait and not dispatch the event yet. |

In the `event: progress` example, listeners use `events.addEventListener("progress", ...)` instead of only `onmessage`. `onmessage` handles default events without a custom event name.

**Common formatting bug:** the server writes `data: {...}\n` without writing another `\n` to terminate the event. Nginx may have delivered the bytes to the browser, yet `EventSource` has not dispatched because the SSE block is incomplete. Therefore, distinguish **arrived at the socket** from **dispatched by the browser as an event**.

### Heartbeats Must Actually Be Sent Over the Network

A common heartbeat comment:

~~~text
: heartbeat

~~~

On the wire, this is represented as `": heartbeat\n\n"`. It does not alter application data, yet causes the connection to carry fresh bytes. If the backend does not flush, Nginx buffers, or a proxy outside Nginx holds the data, the heartbeat **never reaches the next hop** and fails to prevent timeouts.

## 4. Why Does Proxy Buffering Make SSE Arrive Late?

The Nginx HTTP proxy module includes a mechanism to **read and buffer responses from upstream** to improve efficiency for typical requests. For short HTML/JSON loads, buffering lets the backend finish quickly while Nginx handles slow client delivery.

For SSE, the goal is different: **the client must receive each event early, without waiting for response accumulation**. If Nginx buffers the response before forwarding, display latency can climb even when the backend invoked write functions on time.

~~~mermaid
flowchart LR
    A["Backend\nwrite event 1, 2, 3"] --> N["Nginx"]
    N --> D{"Response buffering"}
    D -->|"On"| Q["May accumulate bytes\nin buffers"]
    D -->|"Off"| F["Forward data early\nas Nginx receives it"]
    Q --> C["Browser receives late"]
    F --> B["Browser receives near emission time"]
~~~

This diagram illustrates **latency of response bytes**. Even when Nginx does not buffer, buffers can still exist in application libraries, compression middleware, TLS, kernel, CDN, or the browser.

### `proxy_buffering off`

In a location dedicated to SSE:

~~~nginx
location = /events {
    proxy_pass http://127.0.0.1:3000;
    proxy_buffering off;
}
~~~

With `proxy_buffering off`, Nginx tries to forward the upstream response to the client **as soon as it arrives**, rather than reading ahead or accumulating in proxy response buffers as in buffered mode. This eliminates buffering at **Nginx itself**, though it does not mean every backend `write()` becomes a separate network packet or appears instantaneously on screen.

**Do not confuse with `proxy_request_buffering`.** That directive controls the **client-to-upstream request body**, not the server-to-client SSE response. Changing `proxy_request_buffering off` is no substitute for `proxy_buffering off`.

### `X-Accel-Buffering: no` from Backend

Some applications ask Nginx to skip buffering for **specific SSE responses**, rather than turning it off across an entire location:

~~~http
Content-Type: text/event-stream
X-Accel-Buffering: no
Cache-Control: no-cache, no-transform
~~~

Nginx can use the `X-Accel-Buffering: no` response header sent by upstream to control proxy response buffering. **However, check `proxy_ignore_headers`**, since it can cause Nginx to ignore this control header.

Points to distinguish:

- `proxy_buffering off;` is a decisive Nginx configuration for responses within that context.
- `X-Accel-Buffering: no` is a **backend → Nginx** signal per response.
- The `X-Accel-Buffering` header is normally consumed internally by Nginx and does not automatically appear as a final header seen by the browser.
- Not every CDN or third-party reverse proxy understands Nginx's `X-Accel-Buffering`.

Using both Nginx's `proxy_buffering off;` and the backend's `X-Accel-Buffering: no` header in labs states intent clearly; in production assessments, identify which layer actually governs buffering.

### Compression and Caching Can Also Introduce Delay

Gzip compression can change how data is batched and flushed; some middleware/frameworks also compress bodies in buffered chunks. On SSE routes, consider disabling compression to reduce complexity:

~~~nginx
location = /events {
    proxy_pass http://127.0.0.1:3000;
    proxy_buffering off;
    gzip off;
}
~~~

`gzip off` disables gzip performed by Nginx's gzip module in that context; if the **backend itself sends Content-Encoding gzip**, handle it at the backend or adjust compression request headers rather than assuming Nginx `gzip off` automatically decompresses/strips the upstream stream.

SSE is a long-lived response and often carries user-specific data. Unless you have a very specific caching design, **do not cache SSE responses**:

~~~nginx
proxy_cache off;
~~~

On the backend, send `Cache-Control: no-cache, no-transform`. `no-transform` is a useful hint telling intermediaries not to alter the content; do not rely on that header alone to guarantee every proxy/CDN has stopped buffering.

## 5. A Basic Nginx SSE Config and Each Directive's Role

Example for an Nginx HTTP reverse proxy forwarding SSE route `/events` to a loopback HTTP backend:

~~~nginx
upstream notification_service {
    server 127.0.0.1:3000;
}

server {
    listen 127.0.0.1:8080;
    server_name sse.example.test;

    location = /events {
        proxy_pass http://notification_service;

        # Preserve Host and client info within appropriate trust boundaries.
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        # Explicitly set HTTP/1.1 on the backend hop when appropriate.
        proxy_http_version 1.1;
        proxy_set_header Connection "";

        # Settings directly tied to streaming.
        proxy_buffering off;
        proxy_cache off;
        gzip off;

        # Timeout when upstream stays silent too long between reads.
        proxy_read_timeout 75s;

        # Do not keep upstream alive after client closes, unless specially needed.
        proxy_ignore_client_abort off;
    }
}
~~~

**Context:** `upstream` and `server` must reside inside `http`. If a `*.conf` file is already included inside `http`, do not nest another `http { ... }`. This example assumes the backend emits valid SSE, port 8080 is free, and you are testing in a lab; never expose public listeners without TLS/authentication outside plan.

| Directive | Reason used in example | What not to misunderstand |
| --- | --- | --- |
| `location = /events` | Scopes buffer/timeout changes strictly to this endpoint. | Does not cover `/events/` or other routes. |
| `proxy_pass http://notification_service;` | Forwards request to backend. | Does not create SSE if backend returns JSON and closes. |
| `proxy_http_version 1.1` | Specifies HTTP/1.1 on Nginx → backend hop when appropriate. | Does not force client to use HTTP/1.1; client can speak HTTP/2 to Nginx. |
| `proxy_set_header Connection "";` | Avoids forwarding the default hop-by-hop `Connection` header on the proxy hop. | Not WebSocket Upgrade; SSE does not need `Upgrade`. |
| `proxy_buffering off` | Avoids accumulating SSE responses in Nginx proxy buffering. | Does not disable buffers in the backend or external CDNs. |
| `proxy_cache off` | Disables proxy cache on the SSE route. | Does not replace CDN/browser cache policies. |
| `gzip off` | Prevents Nginx-performed gzip compression on the route. | Does not decompress responses already gzipped by upstream. |
| `proxy_read_timeout 75s` | Permits up to a set gap with no readable upstream data before timing out. | Does not cap total SSE lifetime at 75 seconds. |
| `proxy_ignore_client_abort off` | When the client drops, Nginx stops holding the proxy request solely after client departure. | Does not guarantee the backend detects disconnect instantaneously. |

Regarding IP info, `$remote_addr` is simply the peer IP Nginx sees under the active Real IP config; behind an LB/CDN, configure **trusted proxies** before trusting XFF for authentication, rate limiting, or auditing.

## 6. Understanding proxy_read_timeout and Other Timeouts Properly

### `proxy_read_timeout` Measures Silence, Not Total SSE Lifetime

`proxy_read_timeout` sets the timeout **between two consecutive read operations from upstream**. If the backend transmits zero bytes during that span, Nginx can close the upstream connection; if the response has already started, the client typically sees the stream drop rather than receiving a clean HTTP 504.

Example:

~~~nginx
location = /events {
    proxy_pass http://127.0.0.1:3000;
    proxy_buffering off;
    proxy_read_timeout 75s;
}
~~~

If the backend emits a heartbeat every **15 seconds**, silence intervals from upstream stay shorter than 75 seconds and the stream can stay alive for hours if other hops allow it. Yet if the backend writes nothing for **more than 75 seconds**, Nginx can close the connection due to an idle read timeout.

**75 seconds is not a cap on total request time.** An SSE stream can run much longer as long as data keeps flowing.

### Reading Related Timeouts Per Hop

| Timeout / limit | Which operation does it guard? | Is it max SSE duration? |
| --- | --- | --- |
| `proxy_connect_timeout` | Time to establish Nginx → backend connection. | No. |
| `proxy_send_timeout` | Wait interval between writes of the request from Nginx to backend. | No; SSE is mainly a backend response. |
| `proxy_read_timeout` | Wait interval between reads of the response from backend. | No; it is an idle read timeout. |
| `send_timeout` | Wait interval between response writes from Nginx to client when client stops reading. | No; can affect slow/disconnected clients. |
| `keepalive_timeout` | Wait time between HTTP requests on an idle keepalive connection. | Not a limit on an active SSE response. |
| Backend/framework timeouts | Can be response execution, worker, or middleware timeouts. | App-dependent; may be a hard timeout. |
| LB/CDN/ingress idle timeout | Time an intermediary sees insufficient traffic and closes the connection. | Can sever SSE even before Nginx times out. |

Some proxies or cloud load balancers impose **absolute duration limits** or connection-reset policies even when heartbeats continue. There is no universal default across all LBs, CDNs, or platforms; verify the exact layers you operate.

### Why Is Enabling TCP Keepalive Not Enough?

TCP keepalive can help detect dead connections at the TCP layer or preserve NAT mappings in suitable environments. Yet it **does not replace** application-layer SSE heartbeats. Depending on intermediate devices, keepalive probes may not count as HTTP response traffic or prevent timeouts at higher layers. An actual SSE comment traversing the HTTP/TLS response ensures every layer observes fresh application bytes.

## 7. Heartbeat: Choosing the Interval Based on the Shortest Timeout on the Path

Test infrastructure example:

~~~text
Backend --(HTTP)--> Nginx --(TLS)--> LB/CDN --(HTTPS)--> Browser
     15s heartbeat   proxy_read_timeout 75s   assumed 60s idle_timeout
~~~

In this **hypothetical** setup, sending a heartbeat every 15 seconds reduces the chance that either Nginx or the LB/CDN considers the response idle too long, provided the heartbeat is **not buffered** and intermediaries allow long-lived connections. The values 15s/60s/75s are illustrative design figures, not defaults for any specific Nginx/CDN.

### Criteria for Choosing the Interval

1. List all idle timeouts along **backend → Nginx → ingress/LB/CDN → client**.
2. Pick a heartbeat **clearly shorter** than the shortest idle timeout you control, leaving margin for jitter, queueing, and runtime delays.
3. Ensure the backend actually **flushes** the heartbeat to the socket, rather than leaving it in an app buffer.
4. Ensure `proxy_buffering off`/response policies in intermediate proxies allow bytes to pass through.
5. Test idle states with no real events for extended periods.
6. Test reconnect behavior if a layer enforces hard lifetimes or mobile clients switch networks.

Minimal heartbeat form:

~~~text
: ping

~~~

Comment lines do not trigger `onmessage`, yet when sent properly, they travel as real bytes across the HTTP stream.

**Performance note:** a 15-second heartbeat may suit some systems, yet across hundreds of thousands of connections it generates substantial writes and traffic. Base the cadence on latency needs, infrastructure timeouts, and connection scale rather than copying a hardcoded number.

### Do Not Send Fake Data Events Just to Ping Unless Needed

A backend could send events named `heartbeat`, yet each data event may trigger app handlers, logging, parsing, and UI state updates. Comment lines starting with `:` work best when you only want to keep the stream alive without generating business-level events.

## 8. Three Places Data Can Be Held: Backend, Nginx, and Intermediaries

To diagnose "events arriving in one batch," distinguish:

~~~mermaid
flowchart LR
    W["App write/flush"] --> A["Library,\nframework, gzip buffers"]
    A --> B["Nginx proxy_buffering,\ncompression"]
    B --> C["LB/CDN/ingress,\nHTTP framing"]
    C --> D["Client network +\nEventSource parser"]
~~~

| Layer | Symptom | How to verify |
| --- | --- | --- |
| Backend | Direct connections to backend also receive events late. | `curl -N` directly to backend; check flush logs, server middleware, and compression. |
| Nginx | Direct backend is fast; via Nginx events clump. | `proxy_buffering off`, `X-Accel-Buffering`, `gzip off`, `nginx -T`. |
| LB/ingress/CDN | Internal Nginx is fast; via public endpoint it lags. | Compare bypassing CDN (where allowed), streaming/buffering policy, and intermediate timeouts. |
| Client | `curl -N` sees each event yet UI does not update. | SSE blank lines, event name, `onmessage`/`addEventListener` handling, and rendering/browser console. |

Changing `proxy_buffer_size` or `proxy_buffers` is not equivalent to disabling response buffering. If the goal is low-latency streaming through Nginx, `proxy_buffering off` is usually a clearer starting point.

### Compression Can Make a Difference Outside Nginx

A response compressed by the backend may be held in a gzip buffer before emitting a suitable chunk. `gzip off` in Nginx applies only to Nginx's gzip module, not guaranteeing the upstream stops compressing. During tests, ask the backend not to compress SSE or adjust `Accept-Encoding` policies if supported by the app. Do not break content negotiation site-wide just to fix one `/events` route.

## 9. Detecting Client Disconnects: You Cannot Rely Solely on Timeouts

Many situations occur:

- User closes the tab: the browser usually closes the connection, Nginx detects it at the network layer, and the backend may receive a response-close signal.
- Mobile network drops out: not every hop detects immediately; the connection may hang until a write fails or times out.
- A CDN/LB severs the connection mid-stream: Nginx and the backend may observe close events at different moments.
- Browser navigates via SPA routing while leaving an unclosed `EventSource`: the connection can remain open until runtime cleanup.

### `proxy_ignore_client_abort` and Upstream Lifecycle

Nginx HTTP proxy has the directive:

~~~nginx
proxy_ignore_client_abort off;
~~~

The `off` setting lets Nginx process client connection closures normally, instead of keeping the upstream proxy request open after downstream disconnects. For SSE systems, this is generally appropriate because keeping dead subscriptions wastes resources.

Still, even once Nginx closes its connection to the backend, **the backend does not always receive the close event instantaneously**. An app may notice via a response/socket close event, a write failure, or the next heartbeat. Detection also depends on the library, OS, and network state.

### In Node.js, Watch Response Close

For an open HTTP SSE response, a Node.js backend can use:

~~~javascript
res.on("close", () => {
  clearInterval(heartbeatTimer);
  clearInterval(eventTimer);
  // Cancel message broker subscriptions and client resources.
});
~~~

`res.on("close")` fits cleaning up when the response finishes or the connection closes. Do not blindly replace it with `req.on("close")` assuming it means the user aborted SSE: in common Node.js versions, request events can fire once the request body has finished being read while the SSE response stays open.

If the server also has deliberate close paths, make cleanup **idempotent** so timers or subscriptions are not torn down redundantly.

### Browsers Must Close EventSource When No Longer Needed

~~~javascript
const source = new EventSource("/events");

source.addEventListener("progress", (event) => {
  console.log(JSON.parse(event.data));
});

// Example when component unmounts or app no longer needs the stream.
function dispose() {
  source.close();
}
~~~

Never spawn a new `EventSource` on every render and orphan old ones. Accumulating dozens of SSE connections per tab can exhaust browser, upstream, and Nginx file descriptors, memory, and worker connection slots.

### HTTP 499 in Nginx Logs

Nginx can log status **499** (an internal non-standard HTTP code) when the client closes a request before Nginx finishes sending the response. For SSE, a request can stay open long before a user closes the tab, so some rate of 499 **does not automatically prove an error**.

However:

- A sudden spike in 499s after a deployment can hint that streams are dropping or clients are aggressively reconnecting.
- 499 can also stem from other client timeouts, network security rules, LBs, or application bugs—not just SSE.
- Access logs for long requests are normally written **when the request finishes**, not on every SSE event.

Thus, track metrics such as **open SSE connections**, reconnect counts, event counts, heartbeat intervals, upstream errors, and session durations—not `$status` alone.

## 10. Reconnect and Last-Event-ID: Recovering Streams Instead of Relying Only on Open Sockets

SSE is designed so clients can reconnect after disconnects. If the backend sends:

~~~text
id: 204
event: progress
data: {"percent":40}

id: 205
event: progress
data: {"percent":50}

~~~

The `EventSource` client remembers the **last event ID** and sends a header on reconnect:

~~~http
GET /events HTTP/1.1
Last-Event-ID: 205
Accept: text/event-stream
~~~

The backend must decide how to use that ID: replay events with IDs after 205, or emit a fresh state snapshot. **Nginx does not create replay logs or replay missed events automatically** just because a request carries `Last-Event-ID`.

### Three Conditions for Accurate Reconnects

1. **Meaningful, stable IDs:** e.g., offsets from a message broker/durable log. In-memory incrementing IDs that reset on backend restart are insufficient for safe replay.
2. **Stored data to replay:** the backend or pub/sub system must retain events needed for recovery for an appropriate window. If not retained, provide snapshots or accept gaps.
3. **Avoid duplicates or gaps:** the frontend deduplicates by ID, the server delivers ordered events, and it does not assume a new connection lands on the same replica.

### Load Balancing and Multiple Replicas

A client may reconnect to a different backend due to round-robin, worker restarts, IP changes, or scale-outs. If each replica keeps event IDs/sessions strictly in local memory, `Last-Event-ID` may not be interpreted consistently.

Common design patterns:

- Use a **shared event log or message broker** so multiple replicas read/recover from the same offsets.
- Use explicit topic/partition keys, tenant IDs, and stream IDs; verify authorization on replay.
- Provide snapshots or resynchronization if the ID is too old or history has been purged.
- Use sticky routing only deliberately, understanding sticky sessions do not replace durable storage.

**Never treat Last-Event-ID as proof of authorization.** It is a client-supplied value; the backend must validate user/tenant identity and permitted stream scope. Prevent clients from arbitrarily picking someone else's ID/stream and replaying sensitive data.

### When the Browser Reconnects Without Old Events

A demo backend may simply start emitting new events from the moment of reconnection; that is **live streaming**, not **lossless replay**. Document the application contract clearly so users do not mistakenly assume SSE automatically guarantees zero missed events.

## 11. Self-Contained Lab: Node.js SSE Backend and Nginx

This lab demonstrates **paced event emission**, **heartbeats**, **proxying through Nginx**, and **cleanup on client disconnect**. Node.js serves merely as a sample backend; the Nginx config applies equally to backends in any language.

**Prerequisites:** Nginx and Node.js installed on the lab host, ports `3000` and `8080` free, permission to create backend files in a lab folder and edit appropriate Nginx config files. The Node snippet below is **example code for learners to create during practice**; authoring this lesson creates no extra files in the workspace.

### 11.1. Sample Node.js Backend

Save the following as `sse-demo.js` in a dedicated lab directory, then run `node sse-demo.js`:

~~~javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  if (req.url !== "/events") {
    res.writeHead(404, { "Content-Type": "text/plain" });
    res.end("Not found\n");
    return;
  }

  res.writeHead(200, {
    "Content-Type": "text/event-stream; charset=utf-8",
    "Cache-Control": "no-cache, no-transform",
    "X-Accel-Buffering": "no"
  });
  res.flushHeaders();

  let id = 0;

  // One event right upon connecting to check initial latency.
  function sendProgress() {
    id += 1;
    res.write("id: " + id + "\n");
    res.write("event: progress\n");
    res.write("data: " + JSON.stringify({
      id,
      at: new Date().toISOString()
    }) + "\n\n");
  }

  res.write("retry: 3000\n\n");
  sendProgress();

  const eventTimer = setInterval(sendProgress, 5000);
  const heartbeatTimer = setInterval(() => {
    res.write(": heartbeat\n\n");
  }, 15000);

  res.on("close", () => {
    clearInterval(eventTimer);
    clearInterval(heartbeatTimer);
    console.log("SSE response closed; timers cleaned up");
  });
});

server.listen(3000, "127.0.0.1", () => {
  console.log("SSE backend on http://127.0.0.1:3000/events");
});
~~~

Lab characteristics:

- Backend emits a `progress` event every **5 seconds** and a heartbeat comment every **15 seconds**.
- `res.flushHeaders()` sends response headers early.
- Each event ends with `\n\n`, allowing `EventSource` to dispatch immediately upon receipt.
- `res.on("close")` clears timers when the response closes.
- IDs count from 1 **per connection**, strictly illustrating `id:` syntax. There is **no durable replay**, so do not use it as a production event-recovery mechanism.

A real `EventSource` in a browser must subscribe to the `progress` event via `addEventListener("progress", ...)`. `onmessage` alone will not receive events named anything other than `message`.

### 11.2. Lab Nginx Configuration

Place the following HTTP server block in a valid `http` context:

~~~nginx
server {
    listen 127.0.0.1:8080;
    server_name sse.example.test;

    access_log /var/log/nginx/sse-lab-access.log;
    error_log  /var/log/nginx/sse-lab-error.log warn;

    location = /events {
        proxy_pass http://127.0.0.1:3000;

        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_buffering off;
        proxy_cache off;
        gzip off;

        proxy_read_timeout 75s;
        proxy_ignore_client_abort off;
    }

    location = /health-nginx {
        default_type text/plain;
        return 200 "nginx-ok\n";
    }
}
~~~

This example listens on loopback only and is not exposed to the Internet. Do not add `proxy_set_header Upgrade` or `Connection "upgrade"` to the SSE location; SSE **is not WebSocket**.

In a systemd environment:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
~~~

**Reload only when `nginx -t` succeeds.** If Nginx is not running yet, start the service; in non-systemd containers, use the appropriate process control. Do not overwrite configs on ports serving production traffic.

### 11.3. Testing Direct Connection to the Backend

~~~bash
curl --http1.1 -i -N http://127.0.0.1:3000/events
~~~

Meaning:

- `-i` displays response headers.
- `-N` or `--no-buffer` reduces buffering on **curl's output**, so you see new data as it reaches the client.
- `--http1.1` pins HTTP/1.1 for the test; SSE does not require clients to always use HTTP/1.1.

If the backend works, you will see the first event immediately, followed by `progress` every 5 seconds and heartbeat comments every 15 seconds. Use **Ctrl+C** to abort; that is an intentional disconnect test.

`curl -N` only affects curl's display buffer; it **does not turn off Nginx proxy buffering**.

### 11.4. Testing Through Nginx with the Right Host

~~~bash
curl --http1.1 -i -N \
  --resolve sse.example.test:8080:127.0.0.1 \
  http://sse.example.test:8080/events
~~~

With Nginx proxying properly and buffering off, event arrival times through Nginx will closely track backend emission times, within scheduler, network, and client limits. If the response waits until curl aborts or arrives in batches, compare the direct path and Nginx path before drawing conclusions.

Verify an Nginx endpoint independent of the backend:

~~~bash
curl -i --resolve sse.example.test:8080:127.0.0.1 \
  http://sse.example.test:8080/health-nginx
~~~

If `/health-nginx` does not return 200, fix the listener, `server_name`, include/reload, or connectivity before investigating SSE.

### 11.5. Testing Client Disconnect Signal

Keep the Node backend terminal visible to watch `console.log`, and in another terminal run `curl -N` through Nginx. After a few events, press **Ctrl+C**. The backend should log:

~~~text
SSE response closed; timers cleaned up
~~~

The cleanup signal may arrive after a brief delay depending on OS and connection chain. If it does not appear right away, wait for the next write or check Nginx; do not assume closing a tab is detected instantaneously by every component.

For long-lived requests, Nginx access logs usually appear **after the request finishes**, and a status 499 may appear when a client aborts before the server finishes the response. Do not use that status as the sole conclusion.

### 11.6. Simulating an Idle Upstream

In a dedicated lab environment, adjust the heartbeat and event periods or temporarily disable the emission timers while setting `proxy_read_timeout 10s;` on Nginx to observe an idle timeout. Note that with the sample backend emitting events every 5 seconds, **turning off only the 15-second heartbeat is not enough** to create >10s of silence; periodic events must also be paused.

When Nginx reads zero bytes from the backend longer than `proxy_read_timeout`, the stream can be severed. With a browser, `EventSource` usually retries; with `curl`, you will see the response terminate rather than an Nginx-generated SSE event.

**After the lab, restore appropriate timeouts and timers**—never use 10 seconds as a production default.

## 12. Testing Browser EventSource and Reconnect

The following client example handles named events and cleanup:

~~~javascript
const source = new EventSource("/events");

source.addEventListener("progress", (event) => {
  try {
    const payload = JSON.parse(event.data);
    console.log("progress", event.lastEventId, payload);
  } catch (error) {
    console.error("Invalid SSE data", error);
  }
});

source.onerror = () => {
  console.log("EventSource state:", source.readyState);
  // EventSource usually reconnects automatically; do not open another source here.
};

// When route/component closes or user no longer needs the stream:
function stopStreaming() {
  source.close();
}
~~~

`readyState` distinguishes CONNECTING, OPEN, and CLOSED at the API level, yet provides no granular network root cause such as HTTP status, TLS errors, or proxy timeouts. Inspect browser Network/console alongside Nginx/backend logs to isolate failures.

### When Frontend and API Are on Different Origins

Suppose a page on `https://app.example.com` consumes SSE at `https://api.example.com/events`. This is a **cross-origin** request. Configure CORS on the SSE route and appropriate cookie/auth policies:

~~~javascript
const source = new EventSource("https://api.example.com/events", {
  withCredentials: true
});
~~~

If credentials are enabled, the server must not use wildcard `Access-Control-Allow-Origin: *` for credentialed responses; allow explicit origins per policy and include `Access-Control-Allow-Credentials` where suitable. Cookies are also governed by `SameSite`, `Secure`, domain, and browser rules.

Standard `EventSource` **does not let JavaScript attach custom Authorization headers like `fetch`**. If an application requires bearer tokens in headers, use a compatible auth architecture or another streaming client; **putting sensitive access tokens in query strings is discouraged**, as URLs readily leak into history, logs, and telemetry.

### Connection Limits

Over HTTP/1.1, browsers enforce per-origin concurrent connection limits, so opening multiple `EventSource` connections across tabs can starve other requests. HTTP/2 multiplexes multiple streams over one TCP connection with its own concurrency caps, yet does not eliminate limits in Nginx, LBs, backends, or browsers.

If multiple widgets need the same event set, consider **sharing one EventSource** within a tab and dispatching events internally instead of opening a fresh connection per widget.

## 13. Performance and Operations at High Long-Lived Connection Counts

SSE does not consume one worker thread per client under Nginx's event-driven architecture, yet **each long-lived connection still consumes resources**:

- Sockets/file descriptors and connection state in Nginx.
- Backend connections or streams, depending on architecture.
- Small memory buffers, TLS state, timers, and backend subscriptions.
- Bandwidth for heartbeats and data events.
- Connection slots/limits at LBs, ingress/CDN, and browsers.

### Metrics Worth Monitoring

| Metric | Operational value |
| --- | --- |
| Open SSE connections | Detects uncontrolled growth or missing cleanup. |
| Reconnect frequency per endpoint/client | Detects idle timeouts or crash loops. |
| Latency from event creation to client receipt | Measures buffering and intermediary impact. |
| Interval between heartbeats | Confirms real emission cadence under load. |
| 499, 502, 504, and upstream errors | Classifies client aborts, backend failures, and timeouts. |
| SSE connection duration | Separates high churn from normal long sessions. |
| File descriptors / `worker_connections` | Assesses resource headroom for many long connections. |
| Subscriber / timer / backend connection counts | Catches leaks after browser close/reconnect. |

If Nginx uses `limit_conn`, remember long-lived SSE connections count toward concurrent connections per module rules; overly tight limits can block legitimate users. If using `limit_req`, distinguish **rate of opening new SSE requests** from event rate within a stream: each SSE event is not a new HTTP request from the client.

### Load Balancing and Rolling Deployments

When Nginx proxies to an `upstream` with multiple replicas, an SSE stream generally stays pinned to one replica for that response's lifetime; it does not "round-robin" backends on every event. When a replica restarts, the request drops and the client reconnects to another replica.

To avoid losing events, design event IDs and a shared replay log rather than relying on one immortal connection. During Nginx reloads, old workers may keep connections alive during graceful shutdown, subject to shutdown policies/timeouts such as `worker_shutdown_timeout` if configured; test under realistic conditions.

`proxy_next_upstream` cannot be expected to move an SSE response to another replica **once headers/body have already been sent to the client**: at that point Nginx cannot start a new HTTP response inside the same request without corrupting the stream. Application-level recovery via reconnect/replay is the proper architecture.

## 14. Security When SSE Carries Per-User Data

SSE payloads may contain order progress, transaction states, security alerts, or per-tenant dashboards. Therefore:

1. **Authenticate before opening the stream:** the backend must verify session/token and read permissions for the event channel. Never treat route names or `Last-Event-ID` as authorization proof.
2. **Enforce authorization across the lifetime if needed:** a long-lived subscription may outlive permission revocations; design revocation or reconnect/reauthorize mechanisms.
3. **Do not cache personalized responses:** prevent proxies/CDNs from sharing data across users.
4. **Protect CORS/cookies:** allow only required web origins and configure credentials properly.
5. **Avoid leaking tokens in URLs/logs:** despite `EventSource` header limits, avoid placing long-lived secrets in query strings.
6. **Limit connections/subscriptions:** apply sensible per-user/tenant quotas to prevent resource exhaustion.
7. **Do not trust `X-Forwarded-For` blindly:** when using IPs for rate limits/ACLs, validate trusted proxies first.

When backends reuse connections or message broker subscriptions, isolate data strictly by tenant and wipe state cleanly on disconnect so prior users' events never bleed into new sessions.

## 15. Symptom-Driven Diagnostics: From Client to Backend

| Symptom | Common possibilities | First check |
| --- | --- | --- |
| Direct backend streams smoothly; via Nginx events clump | `proxy_buffering`, compression, or `X-Accel-Buffering` handling. | Compare `curl -N` directly vs. via Nginx; check `proxy_buffering off`. |
| Internal Nginx streams smoothly; via public CDN/LB it lags | Intermediary buffering or response transformation. | Check streaming policy, HTTP framing, and allowed bypass path. |
| `curl -N` shows data yet EventSource emits nothing | Missing blank line, wrong `Content-Type`, custom event name vs. `onmessage`, or JS parser error. | Inspect raw response and browser console. |
| SSE drops after period without events | `proxy_read_timeout`, backend/LB/CDN timeout, or missing heartbeats. | Compare last-byte timestamp against shortest timeout. |
| Intermittent drops despite regular heartbeats | Hard lifetimes, restarts/deployments, network faults, LB policies, or buffered heartbeats. | Correlate drop timestamps with per-hop logs and infra events. |
| Nginx returns 504 before sending response | Backend failed to send headers in time or upstream timeout. | Error log, `proxy_read_timeout`, and backend header flush/startup. |
| Stream starts then ends abruptly with no 504 body | Timeout/connection reset after headers were already sent. | Check error log, close events, browser reconnects, and upstream. |
| Nginx logs many 499s | Client/LB closed before completion; normal SSE closure or churn. | Combine session duration, reconnect rate, 499s, and backend cleanup. |
| Backend retains timers/subscribers after client closes | Missing cleanup or delayed disconnect detection. | `res.on("close")`/socket close, subscriber counts, release latency. |
| EventSource reconnects yet misses events | Backend lacks replay store or IDs diverge across replicas. | `Last-Event-ID`, event log, ID ordering, and replay endpoint. |
| Frontend gets HTTP 200 yet body is not SSE | Wrong virtual host/location, backend returned HTML/JSON, or login redirect. | Check `Content-Type`, HTTP status, Host/URL, and response body. |
| SSE works over HTTP yet fails over HTTPS | TLS/SNI, CDN, idle timeouts, or protocol negotiation differences. | Test exact TLS hostname and compare per-hop configs. |
| SSE destabilizes under load | Socket/FD limits, `worker_connections`, proxy/LB limits, or backend subscriber leaks. | Active connection metrics, CPU/memory/FD, reconnects, and error log. |

### Distinguishing Timeouts from Buffering by Timestamps

Suppose the backend logs "emitted event A" at 10:00:00, 10:00:05, and 10:00:10.

- Browser receives all three at 10:00:11 → likely **buffering/delayed flush** at some layer.
- Browser receives A promptly, then stream closes at 10:01:15 while backend is quiet → inspect **idle timeout**.
- Browser receives steadily, yet closing the tab leaves backend subscriber counts intact → inspect **cleanup/disconnect detection**.
- Browser reconnects and misses events after restart → inspect **replay ID/shared state**.

These milestones illustrate deductive reasoning; log timestamps at each hop or embed timestamps in events to isolate precisely.

## 16. Logging When Responses Stay Open Long

Nginx access logs are typically written after a request ends, so for continuous SSE you may not see a log entry when the browser first receives events. You can define a format in `http`:

~~~nginx
log_format sse_debug
    'host=$host remote=$remote_addr '
    'request="$request" status=$status '
    'duration=$request_time sent=$body_bytes_sent '
    'upstream=$upstream_addr upstream_status=$upstream_status '
    'upstream_time=$upstream_response_time';

server {
    listen 127.0.0.1:8080;
    server_name sse.example.test;

    location = /events {
        access_log /var/log/nginx/sse-debug.log sse_debug;
        proxy_pass http://127.0.0.1:3000;
        proxy_buffering off;
        proxy_read_timeout 75s;
    }
}
~~~

Notes:

- `$request_time` spans from when Nginx starts processing the request until log writing, so for SSE it can be huge **without meaning the response was slow**.
- `$body_bytes_sent` is body bytes sent by Nginx to the client, not the count of events processed.
- `$upstream_response_time` for streaming can also be very large, reflecting the upstream response lifecycle; never use it alone as per-event latency.
- `$status=499` can reflect user closure of SSE, though not every disconnect yields 499.
- Per-request log variables do not report **per-event latency**; measure end-to-end latency with event timestamps and backend/client telemetry.

Do not log secret tokens in query strings into unprotected access logs; SSE routes may run for minutes or hours using cookies/tokens.

## 17. Pre-Deployment Configuration Checklist

| Item | Verification question |
| --- | --- |
| Formatting | Does the backend return valid `Content-Type: text/event-stream` and end each event with a blank line? |
| Backend flush | Does the backend write headers/bytes early and flush each event/heartbeat? |
| Nginx buffering | Is `proxy_buffering off` effective in the right location/virtual host? |
| X-Accel-Buffering | Does the backend send `X-Accel-Buffering: no` if needed, and is Nginx not ignoring it? |
| Compression | Are Nginx/frameworks/CDNs coalescing events due to compression/buffering? |
| Caching | Is the SSE route excluded from shared/personalized proxy/CDN caches? |
| Idle timeout | Is `proxy_read_timeout` larger than the heartbeat interval with margin? |
| Per-hop timeouts | Do LB/CDN/ingress/backends have separate idle or hard lifetime caps? |
| Cleanup | Does the backend clear timers, subscriptions, and connections on response close? |
| Reconnect | Does the client use `EventSource` properly without piling duplicate connections? |
| Replay | Are IDs stable and `Last-Event-ID` handled/authorized properly? |
| TLS/Host | Are HTTPS, SNI, virtual hosts, upstream HTTP, and certificates configured correctly? |
| Scaling | Have connection/FD limits, load balancing, and restarts been tested? |
| Logging | Are upstream errors, connection counts, reconnects, lifetimes, and event latencies logged? |
| Security | Are auth, CORS, cookies, IP trust, tenant isolation, and rate limits appropriate? |

A safe procedure for applying Nginx changes:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
~~~

Reload only after `nginx -t` succeeds; avoid `systemctl` in non-systemd environments. After reloading, test the SSE route with the proper hostname and observe long enough to span several heartbeat cycles. `nginx -t` does not verify whether the backend flushes events, whether an LB times out, or whether clients reconnect properly.

## 18. Self-Check Questions

**Question 1.** How does SSE differ from WebSocket in transfer direction and underlying protocol?

**Question 2.** Why might a backend call `res.write()` yet `EventSource` still has not fired an event?

**Question 3.** Which hop does `proxy_buffering off` change? Does it automatically disable buffering in CDNs and backends?

**Question 4.** Between which components is `X-Accel-Buffering: no` signaled? When can it be ignored?

**Question 5.** Does `proxy_read_timeout 75s` force every SSE connection to close after exactly 75 seconds?

**Question 6.** Why can a `: heartbeat\n\n` comment help keep connections alive, and why might it still fail?

**Question 7.** Can `proxy_request_buffering off` replace `proxy_buffering off` for SSE?

**Question 8.** The user closes the tab, yet the backend still counts the subscriber. Which lifecycle and cleanup mechanism should be checked?

**Question 9.** Why are some HTTP 499s in access logs not automatically a serious SSE failure?

**Question 10.** The browser reconnects with `Last-Event-ID: 205`. Does Nginx automatically replay events 206 onward?

**Question 11.** If Nginx load-balances SSE across three backends, why do a shared event log or replay capabilities matter?

**Question 12.** Direct backend delivery is steady and internal Nginx is steady, yet through the CDN the client receives events in batches. Which layer should be checked first?

**Question 13.** Should `proxy_set_header Upgrade $http_upgrade` and `Connection "upgrade"` be added just to make SSE work?

**Question 14.** In Node.js, why is `res.on("close")` generally more reliable than relying solely on `req.on("close")` to clean up SSE timers?

**Question 15.** Does `$request_time` = 3600 seconds on an SSE request mean the user waited an hour for the first event?

### Reference Answers

1. SSE is a unidirectional server → client UTF-8 text HTTP response; WebSocket has its own framing and bidirectional connection.
2. Missing SSE blank line, un-flushed data, buffering in backend/proxy/CDN, or client listening to the wrong event type.
3. It disables response buffering at Nginx in that context; it does not control all other components.
4. Sent by the backend for Nginx to control response buffering; `proxy_ignore_headers` can make Nginx ignore the signal.
5. No. It is the idle read wait interval between upstream reads, not total stream lifetime.
6. Comments produce application bytes when transmitted; they are useless if unflushed or held by intermediate proxies.
7. No. Request buffering is client → backend, whereas response buffering is backend → client.
8. Check response/socket close, write errors, and timer/subscription cleanup; do not expect every network drop to be detected instantly.
9. Users deliberately closing tabs terminate long responses and log 499; evaluate alongside reconnect rates, session durations, and errors.
10. No. The backend or event system must manage IDs and replay; Nginx maintains no persistent event log.
11. Reconnects can route to another replica; shared ID sources, ordering, and replay or snapshots are needed.
12. The intermediate CDN/ingress/LB between Nginx and client, along with its buffering/streaming policies.
13. No. SSE is not a WebSocket Upgrade, and those headers can break upstream HTTP semantics.
14. The request close event can fire when request reading finishes while the SSE response remains open.
15. No. It can reflect a one-hour streaming response lifecycle; per-event latency must be measured separately.

**Conclusion:** for SSE to run reliably behind Nginx, address **valid SSE formatting + per-event flushing + unbuffered responses across necessary proxies + heartbeats shorter than idle timeouts + disconnect detection/resource cleanup + proper reconnect/replay semantics** together. No single directive fixes every issue; the reliable method compares direct backend, internal Nginx, and public paths while measuring per-event arrival timestamps rather than merely checking HTTP 200.
