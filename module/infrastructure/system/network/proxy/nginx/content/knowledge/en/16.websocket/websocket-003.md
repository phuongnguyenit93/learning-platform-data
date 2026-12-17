# Using map to Set Connection Appropriately Per Request

## 1. Why Generate Connection Per Request?

When Nginx acts as a reverse proxy for both regular HTTP and WebSocket, the same virtual host can receive two types of requests:

- Standard HTTP requests that do not request a protocol upgrade.
- WebSocket requests starting with an HTTP/1.1 Upgrade asking to switch the connection to the WebSocket protocol.

These two request types require different `Connection` header values when Nginx forwards the request to the upstream. If you always set `Connection: upgrade`, even standard HTTP requests are marked as wanting an upgrade. If you always set `Connection: close`, WebSocket requests cannot perform the Upgrade handshake as intended.

Nginx provides the `map` directive to create a variable based on an input value. We can inspect the `Upgrade` header sent by the client and produce a `$connection_upgrade` variable with the right value:

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}
```

Meaning:

- When the request carries an `Upgrade` value, `$connection_upgrade` evaluates to `upgrade`.
- When the request has no `Upgrade`, the variable evaluates to `close`.
- Inside the WebSocket location, Nginx uses that variable to construct the `Connection` header on **the Nginx → upstream hop**.

This is the common configuration pattern for reverse-proxying WebSocket over HTTP/1.1. The `map` directive only produces a variable; it does not send headers on its own, authenticate users, or automatically upgrade connections. It must be combined with `proxy_set_header`, `proxy_http_version 1.1`, and a WebSocket-capable backend.

This lesson belongs to the **WebSocket** chapter of the `NETWORK_PROXY_NGINX` module. The module practices Nginx as a web server/reverse proxy with virtual hosts, `location`, `upstream`, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting in front of backends.

### Learning Objectives

After this lesson, you will be able to:

1. Explain the roles of `Connection` and `Upgrade` in a WebSocket handshake over HTTP/1.1.
2. Understand why these two headers must be re-set on the Nginx → backend hop.
3. Use `map` to derive `$connection_upgrade` from `$http_upgrade`.
4. Place `map` in the proper `http` context and use the variable inside `proxy_set_header`.
5. Distinguish WebSocket requests from standard HTTP requests through the same Nginx server.
6. Test handshakes, frame echoing, and upstream logs.
7. Troubleshoot errors caused by missing headers, wrong HTTP versions, URIs, timeouts, or backends that do not support WebSocket.
8. Recognize the limitations of the HTTP/1.1 Upgrade pattern when systems use HTTP/2, TLS, multiple backends, or long-lived connections.

## 2. Connection and Upgrade in HTTP/1.1

A traditional WebSocket starts with an HTTP/1.1 request. The client asks to upgrade the current connection from HTTP to WebSocket using two headers:

```http
GET /ws/ HTTP/1.1
Host: chat.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13

```

The two headers serve distinct purposes:

- `Upgrade: websocket` specifies the protocol the client wants to switch to.
- `Connection: Upgrade` indicates that the `Upgrade` header is meaningful for the current HTTP connection.

`Connection` is a **hop-by-hop** header. It controls the connection between two adjacent nodes rather than acting as end-to-end metadata copied verbatim across every proxy. `Upgrade` is likewise used in the upgrade mechanism of the current hop. A reverse proxy must process these two headers and re-create them on the upstream connection.

### 2.1. Why Must Nginx Re-Set the Headers?

Diagram:

```text
Browser                         Nginx                         WebSocket backend
   │                               │                                  │
   │ Connection: Upgrade           │                                  │
   │ Upgrade: websocket            │                                  │
   ├──────────────────────────────>│                                  │
   │                               │                                  │
   │                               │ Connection: upgrade              │
   │                               │ Upgrade: websocket               │
   │                               ├─────────────────────────────────>│
   │                               │                                  │
   │                               │<── HTTP/1.1 101 Switching ───────┤
   │<────── 101 Switching ─────────┤                                  │
   │                               │                                  │
   │<════════════ WebSocket tunnel through Nginx ════════════════════>│
```

Nginx terminates the client-side HTTP connection, processes the request, and opens another connection to the backend. Control headers on the client → Nginx hop do not automatically become control headers on the Nginx → backend hop.

In the HTTP proxy module, hop-by-hop headers are not forwarded by default like ordinary headers. To support WebSocket Upgrade, Nginx must explicitly set `Upgrade` and `Connection` on the request sent upstream.

### 2.2. The Backend Must Return 101

If the backend accepts the handshake, the response typically looks like:

```http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=

```

Nginx establishes a WebSocket tunnel only when the client requests Upgrade and the upstream returns `101 Switching Protocols`. If the backend returns 200, 400, 404, or 426 instead of 101, the connection has not been upgraded to WebSocket.

The `Sec-WebSocket-Accept` header is computed by the backend from `Sec-WebSocket-Key` per the WebSocket protocol. A standard Nginx reverse proxy does not replace the application to validate the handshake itself; the backend or WebSocket server is responsible for verifying and returning a valid response.

## 3. How Does map Work?

`map` creates a new variable from a source variable. General syntax:

```nginx
map string $variable {
    default value;
    key     value;
}
```

Example for WebSocket:

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}
```

| Component | Meaning |
|---|---|
| `map` | Declares the mapping |
| `$http_upgrade` | Variable containing the `Upgrade` header value received from the client |
| `$connection_upgrade` | New variable created by map |
| `default upgrade;` | Default value for non-empty keys not matching another entry |
| `'' close;` | Empty key; applies when `Upgrade` has no value |

### 3.1. Result for Each Request Type

| Client-Side Request | `$http_upgrade` | `$connection_upgrade` |
|---|---|---|
| Standard HTTP, no Upgrade | Empty | `close` |
| WebSocket, `Upgrade: websocket` | `websocket` | `upgrade` |
| Other protocol upgrade request with Upgrade value | Corresponding value | `upgrade` |
| Upgrade header present with empty value | Empty | `close` |

This common pattern only distinguishes **whether an Upgrade value is present or not**. It does not prove the value is a valid `websocket`, does not check `Sec-WebSocket-Key`, and does not validate Origin. The backend must still verify the handshake per the protocol and application policy.

If the system allows only WebSockets, restrict routes, enforce authentication, and check the protocol at the backend. Do not treat the `$connection_upgrade` variable as a security mechanism.

### 3.2. Where Is map Placed?

`map` can only be declared in the `http` context, not directly inside `server` or `location`.

Structural example:

```nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ''      close;
    }

    upstream websocket_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 80;
        server_name chat.example.test;

        location /ws/ {
            proxy_pass http://websocket_backend;
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
        }
    }
}
```

On many Linux installations, `/etc/nginx/conf.d/*.conf` files are included inside the `http` block of `nginx.conf`. If your file is included there, declare `map` at the top level of the included file and do not create an additional nested `http` block inside it.

### 3.3. map Is Evaluated When the Variable Is Used

The variable created by `map` is evaluated when referenced. Thus, you can declare one map at the `http` level and use `$connection_upgrade` only in WebSocket locations. No per-request separate statement or `if` logic inside the location is needed just to pick the Connection value.

## 4. Minimal WebSocket Configuration with map

Core configuration pattern:

```nginx
# In the http context:
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream websocket_backend {
    server 127.0.0.1:9000;
}

server {
    listen 80;
    server_name chat.example.test;

    location /ws/ {
        proxy_pass http://websocket_backend;

        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;

        proxy_set_header Host $host;
        proxy_read_timeout 1h;
    }
}
```

Explanation of each part:

- `map` produces the `$connection_upgrade` variable with the appropriate value.
- `upstream websocket_backend` names the backend group receiving WebSocket connections.
- `proxy_pass` forwards requests to that group.
- `proxy_http_version 1.1` requires HTTP/1.1 on the upstream hop, matching the traditional Upgrade mechanism.
- `proxy_set_header Upgrade $http_upgrade` forwards the Upgrade value sent by the client to the upstream.
- `proxy_set_header Connection $connection_upgrade` sets Connection corresponding to the request.
- `proxy_set_header Host $host` sends the hostname determined by Nginx to the backend.
- `proxy_read_timeout 1h` is an example for long-lived connections; adjust according to heartbeats and timeouts in other layers.

### Why Specify proxy_http_version 1.1 Explicitly?

Traditional WebSocket Upgrade operates over HTTP/1.1. Explicitly configuring the upstream version avoids relying on differing defaults across Nginx versions or existing configs. Do not assume that clients using HTTP/2 to the frontend automatically make Nginx use HTTP/2 to the backend.

### Why Not Always Set Connection to upgrade?

The following configuration is unsuitable for shared use across all requests:

```nginx
# Should not be used as a general configuration for all endpoints.
proxy_set_header Connection "upgrade";
proxy_set_header Upgrade $http_upgrade;
```

When the client sends standard HTTP, `$http_upgrade` is empty, yet `Connection` is still `upgrade`. The request received by the backend may carry upgrade signaling inconsistent with the request. Using `map` derives the value from the input header rather than forcing every request into the same mode.

### Why Not Set an Empty Connection for WebSocket?

```nginx
# Common configuration for HTTP keepalive upstreams,
# but not a replacement for WebSocket Upgrade.
proxy_set_header Connection "";
```

An empty value prevents Nginx from sending a `Connection` header upstream. While that can suit some normal HTTP keepalive configurations, HTTP/1.1 WebSocket requires `Connection: upgrade` on the upstream hop. The two cases serve different purposes.

## 5. Separating Regular HTTP and WebSocket in the Same Virtual Host

One server can serve an HTTP API and WebSocket on different locations:

```nginx
# In http:
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream app_http {
    server 127.0.0.1:9000;
}

upstream app_ws {
    server 127.0.0.1:9100;
}

server {
    listen 80;
    server_name app.example.test;

    location /api/ {
        proxy_pass http://app_http;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }

    location /ws/ {
        proxy_pass http://app_ws;
        proxy_http_version 1.1;

        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

        proxy_read_timeout 1h;
    }
}
```

`/api/` handles normal HTTP; `/ws/` sets the appropriate Upgrade/Connection headers. Only the WebSocket location needs to use the `$connection_upgrade` variable.

### Note on proxy_set_header Inheritance

Nginx inherits `proxy_set_header` directives from an outer level **only if the current level does not declare any `proxy_set_header` directive**. If you set common headers at `server` and then add one or two `proxy_set_header` directives inside `location /ws/`, the parent headers may not be inherited as expected.

For instance, if `X-Forwarded-For` is set at `server` while the WebSocket location declares `Upgrade` and `Connection`, verify and re-declare the required headers inside the location or use a well-organized shared include file. Never assume individual directives inherit independently.

## 6. Diagram of map Values Per Request

```mermaid
flowchart TD
    A["Request arrives at Nginx"] --> B["Read $http_upgrade"]
    B --> C{"Does Upgrade have a value?"}
    C -->|"Yes"| D["$connection_upgrade = upgrade"]
    C -->|"No / empty"| E["$connection_upgrade = close"]
    D --> F["proxy_set_header Connection"]
    E --> F
    F --> G["Build request on Nginx → upstream hop"]
```

Nginx does not use this Connection value to arbitrarily alter the browser → Nginx connection. It sets the header for **the new request sent to the backend**.

### Request and Upstream Header Table

| Request into Nginx | Upgrade Sent Upstream | Connection Sent Upstream |
|---|---|---|
| `GET /api/items` | Not sent if variable is empty | `close` per sample map if location uses map |
| `GET /ws/` with `Upgrade: websocket` | `websocket` | `upgrade` |
| Request with another Upgrade | Corresponding Upgrade value | `upgrade` |
| Request without Upgrade where client sent Connection: keep-alive | Does not automatically forward that Connection | `close` per sample map |

Standard HTTP locations do not necessarily need to apply this map. The table helps illustrate the result if a location uses `$connection_upgrade`; it does not prescribe putting WebSocket Connection headers on every route.

## 7. Multiple WebSocket Backends and Load Balancing

If you have multiple WebSocket servers, group them with `upstream`:

```nginx
upstream websocket_pool {
    least_conn;
    server 10.0.0.11:9000;
    server 10.0.0.12:9000;
    server 10.0.0.13:9000;
}

location /ws/ {
    proxy_pass http://websocket_pool;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
}
```

A WebSocket connection selects one backend when the handshake succeeds. Thereafter, frames of that connection travel through the tunnel to the same backend; Nginx does not distribute individual WebSocket messages across different backends.

`least_conn` can be helpful when WebSocket connections are long-lived and active connection count is a meaningful load signal. However, it does not directly measure CPU, messages/second, or per-room processing cost. Monitor real connections and workloads.

### Does Sticky Session Replace Shared State?

No. If backend A keeps room/chat state in RAM, a connection routed to A uses that state while alive. But if A restarts, a reconnecting client may hit B and fail to find the room state. Multi-node chat systems typically need pub/sub, a message broker, or a shared state store so backends can exchange events.

### An Open WebSocket Cannot Be Rebalanced

Upstream algorithms select a backend only when creating a new connection. An open WebSocket does not automatically move to another node when its current node is overloaded or removed. To change nodes, the client must reconnect; the application must support resume/re-authentication and state synchronization if required by business logic.

## 8. Timeouts and Heartbeats for WebSocket Connections

A WebSocket can stay open for many minutes or hours. Nginx has a default upstream read timeout; if the backend sends no data within that window, the connection may be closed.

Example:

```nginx
location /ws/ {
    proxy_pass http://websocket_backend;
    proxy_http_version 1.1;

    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;

    proxy_read_timeout 75s;
    proxy_send_timeout 30s;
}
```

- `proxy_read_timeout` tracks the interval between consecutive reads by Nginx from the upstream.
- `proxy_send_timeout` tracks the interval between consecutive writes by Nginx to the upstream.
- `send_timeout` relates to the interval between response writes to the client.
- `keepalive_timeout` is the idle time between HTTP requests on a non-upgraded client connection; it does not replace WebSocket tunnel timeouts.

If the backend sends no data for more than 75 seconds, Nginx can close the tunnel due to `proxy_read_timeout`. One solution is configuring a ping/pong heartbeat or suitable periodic events. Note that data must appear in **the upstream → Nginx direction** to reset the upstream read timer; client → upstream activity alone does not necessarily reset `proxy_read_timeout`.

Timeouts may also exist at CDNs, load balancers, firewalls, NATs, clients, and backends. A longer Nginx value does not help if another intermediary closes the connection earlier.

## 9. Handshake Security and Access Control

`map` only produces the Connection header. It **does not authenticate WebSocket clients** and does not decide whether a user is authorized to enter a room.

Controls must be designed in the appropriate application/gateway layer:

- **TLS:** use `wss://` in production to protect data and cookies on the browser-to-Nginx leg.
- **Authentication:** verify cookies/sessions/tokens before or during the handshake per the application architecture.
- **Authorization:** check access permissions per room, channel, or action; do not check only that the connection upgraded.
- **Origin:** check `Origin` against an allowlist for cookie-using browser applications. The Origin header is not authentication proof because non-browser clients can craft it themselves.
- **Cookies:** set appropriate `Secure`, `HttpOnly`, and `SameSite` attributes; watch for CSRF mechanisms when cookies are sent automatically.
- **Rate/connection limits:** limit handshakes or concurrent connections per IP/user using trusted keys; never let clients choose the rate-limit key.
- **Message validation:** check size, format, and permissions on every message; these limits belong in the WebSocket backend and related layers.
- **Logging:** log request ID, route, backend, status, and connection duration; avoid logging tokens, cookies, or sensitive message payloads.

Do not use `map` on `$http_upgrade` to infer a trusted client. A request with a valid Upgrade header can still be unauthenticated.

## 10. Lab: Observing map With and Without Upgrade

The lab uses one Nginx reverse proxy and two Node.js WebSocket backends. The two backends return distinct identifiers so you can observe Nginx peer selection. This is a hands-on guide; commands were not executed during lesson authoring.

### 10.1. Install the WebSocket Library for Node.js

In the lab directory:

```bash
npm init -y
npm install ws
```

The `ws` library provides a WebSocket server/client for Node.js. Use it only in a test environment, and manage dependency versions per your project.

### 10.2. Create the Test Backend

Create `ws-backend.js`:

```javascript
const http = require("http");
const WebSocket = require("ws");

const id = process.env.BACKEND_ID || "A";
const port = Number(process.env.PORT || 19001);

const httpServer = http.createServer((req, res) => {
  if (req.url === "/healthz") {
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.end("backend-" + id + "-ok\n");
    return;
  }

  res.writeHead(404);
  res.end("not found\n");
});

const wss = new WebSocket.Server({
  server: httpServer,
  path: "/ws/"
});

wss.on("connection", (socket, req) => {
  socket.send("connected-to-backend-" + id);

  socket.on("message", (message) => {
    socket.send(id + ": " + message.toString());
  });
});

httpServer.listen(port, "127.0.0.1", () => {
  console.log("backend " + id + " listening on " + port);
});
```

Run two processes in two terminals:

```bash
BACKEND_ID=A PORT=19001 node ws-backend.js
```

```bash
BACKEND_ID=B PORT=19002 node ws-backend.js
```

Each process has a different backend ID. Both bind to loopback and are for lab use only. The backend echoes message content and does not implement authentication, room management, or production state persistence.

### 10.3. Configure Nginx

Place `map` and `upstream` in the `http` context; place the server block in the same context. If the file is included from `http` (for example `/etc/nginx/conf.d/*.conf`), do not add a nested `http` block.

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream websocket_pool {
    least_conn;
    server 127.0.0.1:19001;
    server 127.0.0.1:19002;
}

server {
    listen 127.0.0.1:18080;
    server_name ws-lab.test;

    location /ws/ {
        proxy_pass http://websocket_pool;

        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;

        proxy_read_timeout 75s;
        proxy_send_timeout 30s;
    }

    location = /healthz {
        default_type text/plain;
        return 200 "nginx-ok\n";
    }
}
```

In this lab, `proxy_pass http://websocket_pool;` has no URI after the upstream name, so Nginx preserves the `/ws/` URI when there is no rewrite. The Node.js backend is configured with `path: "/ws/"` to match the path.

Check and reload:

```bash
sudo nginx -t
sudo nginx -s reload
sudo ss -ltnp | grep -E ':18080|:19001|:19002'
```

Reload only if `nginx -t` succeeds. If a port is already in use, update ports consistently across the backends and Nginx. If Nginx runs inside a container, loopback inside the container does not point to the host or another container by default.

### 10.4. Connect a Real WebSocket Using wscat

You can install `wscat` in the lab environment:

```bash
npx wscat -c ws://127.0.0.1:18080/ws/
```

When the handshake succeeds, the server sends a message like:

```text
connected-to-backend-A
```

Type:

```text
hello
```

The backend replies:

```text
A: hello
```

You may see B instead of A depending on the selected backend. An open connection continues going to the same backend that accepted the handshake.

If `websocat` is already installed, you can use it instead of `wscat`. Using a real WebSocket client verifies both the handshake and frame exchange; standard `curl` is not a full interactive WebSocket frame tool.

### 10.5. Observe a Request Without Upgrade

Send a standard HTTP request to the same location:

```bash
curl -i -H 'Host: ws-lab.test' \
  'http://127.0.0.1:18080/ws/'
```

The request has no Upgrade header, so `map` produces `$connection_upgrade=close`. `$http_upgrade` is empty, so Nginx does not send an Upgrade header upstream via `proxy_set_header Upgrade $http_upgrade`.

A WebSocket-only backend may return 400 or another status because the request is not a valid handshake. Getting 200 is not required; what matters is verifying this is not a 101 WebSocket handshake.

### 10.6. Send Handshake Headers with curl

You can observe the 101 response at the HTTP handshake level with:

```bash
curl --http1.1 -i -N --max-time 3 \
  -H 'Host: ws-lab.test' \
  -H 'Connection: Upgrade' \
  -H 'Upgrade: websocket' \
  -H 'Sec-WebSocket-Version: 13' \
  -H 'Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==' \
  'http://127.0.0.1:18080/ws/'
```

If the backend and configuration are correct, the response headers may start with `HTTP/1.1 101 Switching Protocols`. Curl may exit due to `--max-time 3` after the handshake because the tunnel stays open; a timeout exit code in this case does not necessarily mean the handshake failed. Use `wscat` to verify full frame exchange.

### 10.7. Check the map Log Output

In the `http` context, add a log format:

```nginx
log_format websocket_diag
    '$remote_addr "$request" status=$status '
    'upgrade="$http_upgrade" connection="$connection_upgrade" '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'request_time=$request_time';
```

In the lab server:

```nginx
access_log /var/log/nginx/websocket_diag.log websocket_diag;
```

Send one standard HTTP request and one WebSocket handshake, then compare:

- Standard HTTP: `upgrade=""` and `connection="close"`.
- WebSocket: `upgrade="websocket"` and `connection="upgrade"`.

Logs only record control header values and backend; do not log cookies/session tokens or sensitive message contents.

### 10.8. Clean Up the Lab

Exit `wscat` with `Ctrl+C`. Stop each Node.js backend with `Ctrl+C` in its respective terminal. Remove only the lab configuration, run `nginx -t`, and reload when valid. Delete only the test directory you created; never delete or overwrite production Nginx configuration.

## 11. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Handshake returns 400/426 | Backend did not receive proper Upgrade/Connection or request lacked required WebSocket headers | Check inbound/outbound headers, backend logs, and HTTP version |
| Returns 200 instead of 101 | Request was not upgraded or backend route handled normal HTTP | Inspect `$http_upgrade`, `$connection_upgrade`, and route |
| 502 Bad Gateway | Backend down, wrong port, wrong URI, or upstream connection failure | `$upstream_addr`, error log, test backend directly |
| Connection closes after ~60 seconds | `proxy_read_timeout` or intermediate layer idle timeout | Check backend heartbeat, CDN/LB/firewall |
| Normal HTTP requests fail handshake | Hardcoded `Connection: upgrade` for all requests | Use `map` to output `close` when Upgrade is empty |
| WebSocket fails despite having map | `map` in wrong context, variable unused, or missing proxy headers | `nginx -t`, `nginx -T`, inspect location |
| Backend sees wrong URI | `proxy_pass` has a prefix-replacing URI or rewrite changed the path | Check actual URI received by backend |
| One backend receives too many connections | Long-lived WebSockets, hash/least_conn, or other nodes failing | Count active connections, upstream logs, and metrics |
| Connections drop on deploy | Backend restarted; active tunnels cannot migrate nodes | Graceful drain, reconnect, and session recovery |
| Browser reports Origin/Auth error | Backend Origin, cookie, or token check rejected | Review application policy; do not disable auth |
| Log shows no backend | Request did not hit upstream or was handled before proxy | Verify location and status |
| `unknown directive "map"` | `map` placed outside `http` context or incompatible build/module | Move `map` into `http` context, check Nginx build |

### Investigation Workflow

1. Run `nginx -t` to check syntax.
2. Use `nginx -T` to confirm `map` is in `http` and the WebSocket location actually uses the variable.
3. Use a WebSocket client to confirm the request has `Upgrade: websocket` and `Connection: Upgrade`.
4. Verify Nginx sends `Upgrade` and `Connection` to upstream.
5. Verify whether the backend returns `101 Switching Protocols`.
6. If the handshake succeeds but disconnects later, check timeouts, heartbeats, network, and backend.
7. If only some backends fail, compare `$upstream_addr` and per-node logs.

Do not diagnose solely from response status. A 502 may mean the backend is down; 400 may mean the application rejected the handshake; a drop after 60 seconds may be an idle timeout rather than a broken map.

## 12. Misconceptions to Avoid

**"map automatically enables WebSocket."** No. `map` only creates a variable. You must use the variable in `proxy_set_header`, set HTTP/1.1, and have a backend supporting the handshake.

**"Connection is an end-to-end header."** No. `Connection` is hop-by-hop; the proxy must generate the appropriate value for the next hop.

**"Having Upgrade guarantees a valid WebSocket."** No. The header could carry another protocol or a spoofed request. The backend must validate the handshake, key, version, Origin, and authentication.

**"You can set Connection: upgrade for all locations."** Not recommended. Standard HTTP does not need an upgrade; using `map` distinguishes requests with and without Upgrade.

**"Without Upgrade, omitting Connection completely is identical to close."** Not necessarily. The sample map explicitly outputs `close`. For normal HTTP upstream keepalive configurations, `Connection ""` may be used for a different goal; do not conflate the two policies.

**"proxy_read_timeout 1h guarantees WebSockets stay alive for one hour."** No. It is the interval between reads from upstream; timeouts at a CDN, firewall, client, or backend can close the connection earlier.

**"When a backend dies, Nginx moves open WebSockets to another node."** No. Open tunnels are interrupted; clients must reconnect and the application must restore state.

**"Using HTTP/2 on the frontend means Connection: Upgrade still applies to every hop."** No. This pattern is for WebSocket Upgrade over HTTP/1.1. HTTP/2 uses extended CONNECT for WebSocket; do not copy HTTP/1.1 hop-by-hop headers into HTTP/2.

## 13. HTTP/2, TLS, and Other Protocols

### 13.1. WebSocket over HTTP/1.1 and HTTP/2

The map pattern in this lesson applies to **WebSocket Upgrade over HTTP/1.1**:

```http
Connection: Upgrade
Upgrade: websocket
```

HTTP/2 forbids HTTP/1.1 connection-specific headers such as `Connection` and `Upgrade`. WebSocket over HTTP/2 is defined by **extended CONNECT** (RFC 8441), with its own pseudo-headers and rules. Never send `Connection: upgrade` inside an HTTP/2 request.

If your system requires WebSocket over HTTP/2, verify that the Nginx version, modules, client, and upstream support the needed extended CONNECT mechanism. Do not assume simply enabling `listen ... http2` turns the HTTP/1.1 map pattern into HTTP/2 WebSocket support.

### 13.2. WSS: WebSocket over TLS

Clients use `wss://chat.example.test/ws/` when connecting to WebSocket over TLS at Nginx. Nginx can terminate TLS on the client side and proxy to the backend over internal HTTP:

```text
Browser -- WSS/TLS --> Nginx -- HTTP/1.1 Upgrade --> Backend
```

Or re-encrypt the upstream hop:

```text
Browser -- WSS/TLS --> Nginx -- HTTPS/TLS --> Backend
```

In the HTTPS upstream case, use `proxy_pass https://...` and configure CA, hostname, and SNI verification per policy. `map` still sets `Connection` for HTTP/1.1 Upgrade on the upstream hop; TLS does not alter header semantics.

### 13.3. gRPC Does Not Use This map Pattern

gRPC typically uses HTTP/2 and is proxied with `grpc_pass` and gRPC directives. Do not apply WebSocket HTTP/1.1 `proxy_set_header Connection $connection_upgrade` to gRPC. Each protocol has its own control mechanisms and modules.

## 14. Self-Check Exercises

### Exercise 1 — Result of map

Given:

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    '' close;
}
```

The client sends a request without an Upgrade header. What is the value of `$connection_upgrade`?

**Answer:** `close` because the empty input key matches the line `'' close;`.

### Exercise 2 — WebSocket Request

The client sends `Upgrade: websocket`. What is the value of `$connection_upgrade`?

**Answer:** `upgrade` because the non-empty value falls into the `default upgrade;` branch.

### Exercise 3 — Placement of map

Can `map` be placed directly inside `location /ws/`?

**Answer:** No. The `map` directive belongs in the `http` context. Declare `map` at the `http` level and reference the variable inside the location.

### Exercise 4 — Why Must proxy_http_version 1.1 Be Used?

**Answer:** Traditional WebSocket Upgrade relies on HTTP/1.1. Explicitly setting the upstream version ensures Nginx sends the request using the proper Upgrade mechanism.

### Exercise 5 — Why Not Hardcode Connection upgrade?

**Answer:** Because standard HTTP requests would also be sent `Connection: upgrade` even when not requesting an upgrade. `map` selects `upgrade` when Upgrade is present and `close` when it is absent.

### Exercise 6 — Does map Authenticate the Client?

**Answer:** No. `map` only inspects a header value to produce a routing/header variable. Authentication, authorization, and Origin validation must be handled at the appropriate layer.

### Exercise 7 — Backend Returns 200

The client sends a WebSocket handshake, but the backend returns HTTP 200. Has the tunnel been established?

**Answer:** No. Nginx needs a `101 Switching Protocols` response to switch to a WebSocket tunnel under this Upgrade mechanism.

### Exercise 8 — Connection Disconnected After 60 Seconds

`map` still produces `Connection: upgrade` properly, but the tunnel closes after about 60 seconds. What should you inspect?

**Answer:** `proxy_read_timeout`, upstream data heartbeat, and idle timeouts of any CDN/load balancer/firewall/client/backend. Do not blame `map` if the handshake already succeeded.

### Exercise 9 — Two Backends

Nginx selects backend A at handshake. Will a subsequent WebSocket message be round-robined to B?

**Answer:** No. Frames of the upgraded connection travel over the tunnel to A until the connection closes. Only a new WebSocket request can be assigned to a different peer.

### Exercise 10 — HTTP/2

Can `Connection: Upgrade` be sent verbatim in HTTP/2?

**Answer:** No. That is an HTTP/1.1 connection-specific header; WebSocket over HTTP/2 uses extended CONNECT with its own mechanism.

## 15. Checklist and References

Before deploying WebSocket through Nginx, verify:

- [ ] `map` is declared in the `http` context.
- [ ] `$http_upgrade` is the source value and `$connection_upgrade` is referenced in the WebSocket location.
- [ ] Empty values map to `close`; Upgrade values map according to the chosen policy.
- [ ] `proxy_http_version 1.1` is explicitly configured for HTTP/1.1 WebSocket Upgrade.
- [ ] `proxy_set_header Upgrade $http_upgrade;` and `proxy_set_header Connection $connection_upgrade;` are present in the right location.
- [ ] Backend actually supports WebSocket and returns `101 Switching Protocols`.
- [ ] URI, Host, upstream address, and TLS scheme match the backend.
- [ ] Upstream read timeout is larger than the chosen heartbeat interval and aligned with other proxy layers.
- [ ] Authentication, authorization, Origin, cookies, and connection limits are handled at the appropriate layers.
- [ ] Logs capture upstream/status/duration without leaking tokens or sensitive contents.
- [ ] Tested both standard HTTP requests without Upgrade and WebSocket handshakes with Upgrade.
- [ ] Clarified HTTP/2 extended CONNECT limitations if the system requires that protocol.

References:

- [Nginx — WebSocket proxying](https://nginx.org/en/docs/http/websocket.html): forwarding Upgrade/Connection and establishing tunnels.
- [Nginx — ngx_http_map_module](https://nginx.org/en/docs/http/ngx_http_map_module.html): syntax and context of `map`.
- [Nginx — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_http_version`, `proxy_set_header`, and upstream timeouts.
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455): handshake, frames, and WebSocket protocol.
- [RFC 8441 — Bootstrapping WebSockets with HTTP/2](https://www.rfc-editor.org/rfc/rfc8441): extended CONNECT for WebSocket over HTTP/2.

**Remember:** `map` translates the incoming `Upgrade` value into the appropriate `Connection` for the upstream request. For HTTP/1.1 WebSocket, the branch with Upgrade uses `Connection: upgrade`; the branch without Upgrade uses `Connection: close` per the standard pattern. Combining a properly scoped map, the two proxy headers, HTTP/1.1, and a valid backend handshake lets Nginx serve both standard requests and WebSockets without forcing upgrade mode on every request.
