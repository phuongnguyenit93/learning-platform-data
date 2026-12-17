# Choosing the HTTP Version for Connections from Nginx to Upstream

## 1. Why Must You Choose the Upstream HTTP Version?

In the **NETWORK_PROXY_NGINX** module, Nginx typically sits in front of one or more applications as a **reverse proxy**: accepting requests from clients, selecting a virtual host and `location`, and then issuing another request to an `upstream`. In doing so, Nginx acts simultaneously as an **HTTP server to the client** and an **HTTP client to the backend**.

Because the two connections are independent, **the HTTP versions on both sides do not have to match**. For instance, a browser may reach Nginx over HTTPS with HTTP/2, while Nginx sends requests to the backend over HTTP/1.1. Nginx can also receive HTTP/1.1 from clients and forward via HTTP/1.1; the choice is not a literal copy of the client's protocol version.

```mermaid
flowchart LR
  C["Browser / API client"]
  N["Nginx reverse proxy<br/>server + HTTP client"]
  B["HTTP Backend"]
  C -->|"HTTPS + HTTP/2 (example)"| N
  N -->|"HTTP/1.1 (example)"| B
  B -->|"HTTP response"| N
  N -->|"HTTP/2 response"| C
```

Operators must choose the upstream HTTP version to ensure **backend compatibility**, **connection reuse**, **request/response streaming**, and **WebSocket protocol upgrades** when needed. For **gRPC**, the upstream protocol is normally HTTP/2 and requires the gRPC-specific proxy mechanism.

This lesson belongs to the **Reverse proxy** chapter. After studying it, readers can:

- Distinguish **client → Nginx** HTTP protocols from **Nginx → upstream** HTTP protocols.
- Configure `proxy_http_version` appropriately for traditional HTTP backends.
- Understand the relationship between HTTP/1.1, `Connection`, `keepalive`, and `upstream`.
- Know when WebSocket, gRPC, or upstream TLS require separate configurations.
- Use an echo backend, `curl`, and logs to verify the version actually received by the backend.
- Isolate `400`, `426`, `502`, timeout, or lost connection-reuse errors caused by protocol settings.

## 2. Two Connection Hops with Separate Properties

A request passing through Nginx can be broken down into two hops:

| Property | Client → Nginx | Nginx → Upstream |
| --- | --- | --- |
| Role of Nginx | HTTP server | HTTP client / proxy |
| HTTP version selection | Depends on listener, TLS/ALPN, client, and Nginx capabilities | Depends on proxy module and upstream directives |
| HTTP/1.1 | Can be accepted by Nginx | Supported via `proxy_http_version 1.1` with `proxy_pass` |
| HTTP/2 | Nginx can accept on a configured listener | `proxy_pass` does not automatically infer HTTP/2 just because the client uses HTTP/2 |
| HTTP/3 | Nginx can accept if build, config, and QUIC support it | Does not mean the upstream hop also uses HTTP/3 |
| TLS | `listen ... ssl`, Nginx certificate, client-side SNI/ALPN | `proxy_pass https://...` and upstream TLS verification policy |
| Persistent connections | Client-to-Nginx keep-alive | Independent connection pool/keepalive between Nginx and backend |
| Per-hop headers | `Connection` and hop-by-hop headers on this hop | Nginx generates/adjusts headers appropriately for the new hop |

Example:

```text
Client                           Nginx                         Backend
  |--- TCP + TLS/ALPN ------------>|                               |
  |--- HTTP/2 GET /api/users ---->|                               |
  |                               |--- TCP to 10.0.0.5:9000 ----->|
  |                               |--- HTTP/1.1 GET /api/users -->|
  |                               |<-- HTTP/1.1 200 --------------|
  |<-- HTTP/2 200 ----------------|                               |
```

**ALPN** (Application-Layer Protocol Negotiation) during the TLS handshake lets the client and Nginx negotiate an application protocol like `h2` or `http/1.1`. It **does not negotiate the HTTP version for the backend**. Nginx establishes a separate connection to the upstream, which may omit TLS and use its own HTTP settings.

Changing `listen 443 ssl;`, enabling HTTP/2 on the listener, or adopting HTTP/3 on the client side **is not enough** to switch `proxy_pass` to HTTP/2 or HTTP/3.

## 3. `proxy_http_version`: The Essential Directive

For HTTP reverse proxying with `ngx_http_proxy_module`, the main directive is:

```nginx
proxy_http_version 1.1;
```

Common syntax in the Nginx HTTP proxy module:

```nginx
proxy_http_version 1.0;
proxy_http_version 1.1;
```

In real configurations, **choose one value** in the appropriate context; do not write both back-to-back as a final config.

This directive is valid in `http`, `server`, and `location` contexts. Values can be inherited or overridden at lower levels per module rules.

**Note on Nginx versions:** the default value of `proxy_http_version` has changed across releases. Do not memorize "Nginx always defaults to HTTP/1.0" or "always defaults to HTTP/1.1." In lab exercises, we **explicitly declare `proxy_http_version 1.1;`** so intent is clear and verifiable. When operating existing systems, consult documentation for the **exact installed version** and inspect the effective configuration.

`nginx -V` displays version/build details; `nginx -T` prints the configuration Nginx reads. However, a directive **not appearing in `-T` does not tell you its internal default**: consult the build's documentation, because `-T` does not print every internal default.

### How Do HTTP/1.0 and HTTP/1.1 Differ on the Upstream Side?

| Aspect | HTTP/1.0 | HTTP/1.1 |
| --- | --- | --- |
| Connection reuse | Not persistent by default; some systems support keep-alive extensions | Persistent connections supported at the protocol level by default unless closure is requested |
| `Host` header | Not mandatory per HTTP/1.0 standard | Mandatory for standard HTTP/1.1 requests |
| Chunked body transfer | Does not support HTTP/1.1 `Transfer-Encoding: chunked` | Supports chunked transfer encoding |
| Traditional WebSocket upgrade | Unsuitable | HTTP/1.1 `Upgrade` is used for the standard WebSocket handshake |
| Multiplexing multiple streams on one connection | No | No; HTTP/1.1 has no multiplexing like HTTP/2 |
| Use case | Legacy backends or special compatibility needs | Modern HTTP reverse proxying, connection reuse, and protocol upgrades when needed |

**Choosing HTTP/1.1 does not turn the backend into HTTP/2.** HTTP/1.1 still exchanges requests/responses under HTTP/1.x semantics; using multiple connections or keeping a connection idle for the next request is a separate mechanism.

## 4. Basic HTTP/1.1 Reverse Proxy Configuration

Suppose the application backend runs HTTP on `127.0.0.1:9000`. Nginx accepts requests on port 8080:

```nginx
server {
    listen 8080;
    server_name api.example.test;

    location /api/ {
        proxy_pass http://127.0.0.1:9000;
        proxy_http_version 1.1;

        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Reading the configuration:

- `listen 8080`: Nginx accepts client connections on port 8080; this does not dictate the backend's port.
- `proxy_pass http://127.0.0.1:9000`: sends requests to the backend over **plain HTTP (no TLS)** on port 9000.
- `proxy_http_version 1.1`: requests Nginx creates on the **upstream hop** use HTTP/1.1.
- `Host $host`: forwards the hostname Nginx resolved from the client request; may be required for backend virtual host selection.
- `X-Forwarded-For` and `X-Forwarded-Proto`: forward client/protocol context when the backend is configured to trust reverse proxy headers.

With `proxy_pass` **without a trailing URI part**, request `/api/users` is normally forwarded to the backend with path `/api/users`. If changed to `proxy_pass http://127.0.0.1:9000/;` in prefix `location /api/`, Nginx normally replaces `/api/` with `/`, so the backend receives `/users`. **Path rewriting rules are separate from the HTTP version**, even though both live in the proxy configuration.

The example uses HTTP over loopback for learning. Public systems typically require HTTPS on the client side, firewalls, and access controls; Nginx speaking HTTP/1.1 to the backend says nothing about the network security of that hop.

## 5. When Might You Choose HTTP/1.0?

Some legacy systems only accept HTTP/1.0, or an older proxy/backend exhibits specific quirks. Once confirmed by testing, you can configure:

```nginx
location /legacy/ {
    proxy_pass http://127.0.0.1:9100;
    proxy_http_version 1.0;
    proxy_set_header Connection close;
}
```

Points to understand:

1. `proxy_http_version 1.0` instructs Nginx to issue HTTP/1.0 requests to the backend. A client sending HTTP/2 does not "upgrade" the upstream to a newer version.
2. HTTP/1.0 connections are generally **not kept alive by default**, so repeatedly opening connections can increase TCP and TLS overhead if TLS is used.
3. HTTP/1.0 lacks HTTP/1.1 chunked transfer encoding. When a client sends a chunked request body inbound, note that Nginx may buffer/read the body before sending it to the backend under certain setups.
4. Legacy backends may require custom `Host` header settings; test behavior rather than assuming every HTTP/1.0 backend handles virtual hosts like HTTP/1.1.

Choose 1.0 **for verified compatibility**, not under the belief that it reduces bandwidth in general. In typical systems, HTTP/1.1 is preferred when fully supported by the backend.

## 6. HTTP/1.1 and Upstream Keepalive: Two Coordinating Settings

When clients send many requests to Nginx, an upstream connection can be kept open to serve subsequent requests. This avoids constant socket creation and handshake overhead.

However, merely adding `proxy_http_version 1.1;` **is not enough to guarantee connection pooling**. You must also review the `Connection` header, `upstream` configuration, backend behavior, and connection limits.

Example explicitly enabling a connection pool:

```nginx
# Placed in the http context.
upstream api_pool {
    server 127.0.0.1:9000;
    server 127.0.0.1:9001;

    # Cache up to this many idle upstream connections per worker.
    keepalive 32;
}

server {
    listen 8080;
    server_name api.example.test;

    location /api/ {
        proxy_pass http://api_pool;

        proxy_http_version 1.1;

        # Avoid sending "Connection: close" to upstream.
        proxy_set_header Connection "";

        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 5s;
        proxy_read_timeout 60s;
    }
}
```

**General mechanism:**

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx worker
    participant B as HTTP/1.1 backend
    C->>N: Request A
    N->>B: TCP connection + HTTP/1.1 request A
    B-->>N: HTTP/1.1 response A
    N-->>C: Response A
    Note over N,B: Upstream connection may remain idle
    C->>N: Request B
    N->>B: HTTP/1.1 request B over reusable connection
    B-->>N: HTTP/1.1 response B
    N-->>C: Response B
```

`keepalive 32` inside `upstream` is the **maximum number of idle connections cached per worker** for that group, not a limit of 32 requests/sec and **not a cap on total active connections**. Actual connection limits also depend on `worker_connections`, file descriptor limits, and the backend.

`proxy_set_header Connection "";` tells Nginx not to send the `Connection` header with its default closure value found in many proxy configurations. To maintain HTTP/1.1 keepalive, avoiding `Connection: close` is crucial, along with a backend that allows persistent connections.

**Keepalive/pooling defaults can vary across Nginx versions.** The example writes `keepalive 32` and `proxy_set_header Connection "";` to state intent explicitly, though post-deployment testing is still required.

### What Keepalive Does Not Guarantee

- The backend can still close the connection after a response or after an idle timeout.
- When different workers handle requests, the pool is per-worker; a request will not necessarily reuse a connection opened by another worker.
- When the backend or a network device closes an idle connection, Nginx must detect it and open another; race conditions at closure time can occasionally surface errors.
- Connection reuse reduces connection-setup overhead, **not** backend processing time when CPU or DB is saturated.
- If Nginx sits in front of an application with a very short HTTP/1.1 keepalive timeout, tune the relevant limits based on actual measurements.

### Not Every `keepalive_timeout` Controls the Same Socket

```nginx
server {
    keepalive_timeout 65s;
}
```

`keepalive_timeout` in `http`/`server`/`location` controls how long connections **with the client** stay open. Inside `upstream`, keepalive directives have their own context and purpose. Never see the word "keepalive" and assume everything governs the same socket.

`proxy_socket_keepalive on;`, if used, controls **socket-level TCP keepalive**, which is also not equivalent to HTTP/1.1 connection reuse from `upstream keepalive`.

## 7. `Connection` and `Upgrade` Are Hop-by-Hop Headers

HTTP defines **hop-by-hop headers**, meaningful only on a single connection. Acting as a proxy, Nginx must manage them separately for the client hop and the upstream hop.

`Connection`, `Keep-Alive`, and `Upgrade` should not be treated as end-to-end headers copied verbatim across every proxy. Specifically:

- A client may send `Connection: keep-alive` or `Connection: Upgrade` on the client → Nginx hop.
- Nginx may need to rewrite or omit the `Connection` header on the Nginx → backend hop depending on the desired mechanism.
- The `Host` header carries HTTP/1.1 virtual host identity; it differs from the hop-by-hop `Connection` header and may be set by Nginx per proxy policy.
- If an architecture has multiple reverse proxies, each hop can use different idle durations and `Connection` handling.

Accordingly, for standard HTTP APIs, set `Connection` intentionally for keepalive; for WebSocket, switch to the appropriate **Upgrade** header set. Never blindly copy `proxy_set_header Connection "upgrade";` for all HTTP/1.1 requests.

## 8. HTTP/1.1 Is Essential for Upgrade-Based WebSocket

Traditional WebSocket starts with an HTTP/1.1 request carrying `Upgrade: websocket` and `Connection: Upgrade`. Once the backend accepts with `101 Switching Protocols`, the connection transitions to WebSocket framing.

Because `Upgrade`/`Connection` are hop-by-hop headers, Nginx must be configured to **forward upgrade information to the upstream** when proxying WebSocket.

Example `map` and dedicated location:

```nginx
# http context (outside server):
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream ws_backend {
    server 127.0.0.1:9010;
}

server {
    listen 8080;
    server_name app.example.test;

    location /ws/ {
        proxy_pass http://ws_backend;

        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_read_timeout 1h;
    }
}
```

When a client sends a valid Upgrade request, `$http_upgrade` typically evaluates to `websocket`, `$connection_upgrade` becomes `upgrade`, and Nginx establishes a tunnel after the upstream's `101` response.

**Difference from standard HTTP APIs:** on the WebSocket branch we want to pass `Connection: upgrade` for the handshake, whereas on the normal HTTP keepalive branch we typically clear `Connection: close` so the backend can reuse connections.

`proxy_read_timeout 1h` allows longer quiet intervals between reads from the upstream, helpful for low-traffic WebSocket sessions; it is **not a guarantee** a WebSocket connection will stay alive for at least an hour. If the application does not send ping/pong frames or intermediate network devices have shorter idle timeouts, the connection can still drop earlier.

Once upgraded, a WebSocket connection carries that session's traffic; it does not return to an HTTP connection pool as an idle socket reusable by other requests.

**Note on HTTP/2:** WebSocket over HTTP/2 uses a distinct mechanism (extended CONNECT), not HTTP/1.1 Upgrade. The configuration here covers common HTTP/1.1 WebSocket upgrades; verify support in clients, Nginx, and intermediate proxies if WebSocket over HTTP/2 is required.

## 9. gRPC Uses HTTP/2: Do Not Use `proxy_http_version 1.1` to "Upgrade"

gRPC typically runs over HTTP/2 to transport requests/responses, metadata, and streams. When Nginx proxies gRPC, use the **`grpc_pass`** module/directive rather than applying an HTTP/1.1 `proxy_pass` template assuming it supports gRPC.

Simplified example for a gRPC upstream at `127.0.0.1:50051`:

```nginx
server {
    # Client-side listen and HTTP/2 must be configured
    # according to Nginx version, TLS, and infrastructure.
    listen 443 ssl;
    server_name grpc.example.test;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    # Example on versions with the "http2 on;" directive
    http2 on;

    location /acme.EchoService/ {
        grpc_pass grpc://127.0.0.1:50051;
        grpc_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        grpc_read_timeout 60s;
    }
}
```

This configuration illustrates the path, assuming certificates exist and the Nginx version uses `http2 on;`. Older Nginx releases use different syntax to enable HTTP/2; verify against documentation for the installed version before applying.

With `grpc://`, Nginx connects to the gRPC upstream using unencrypted gRPC over HTTP/2 (h2c as supported by the module). If the gRPC upstream requires TLS, use `grpcs://` and configure proper upstream certificate verification.

| Workload | Main Directive | Upstream Protocol |
| --- | --- | --- |
| Standard REST/HTTP API | `proxy_pass` + `proxy_http_version 1.1` | HTTP/1.1 |
| Legacy HTTP/1.0 backend | `proxy_pass` + `proxy_http_version 1.0` | HTTP/1.0 |
| Traditional WebSocket | `proxy_pass`, `proxy_http_version 1.1`, Upgrade/Connection | HTTP/1.1 handshake then tunnel |
| gRPC | `grpc_pass` | HTTP/2 per gRPC protocol |
| FastCGI, uwsgi, SCGI | `fastcgi_pass`, `uwsgi_pass`, `scgi_pass` | Dedicated application protocol, not HTTP/1.0 or 1.1 options of `proxy_http_version` |

**Technical takeaway:** clients using HTTP/2 does not automatically switch `proxy_pass` to HTTP/2. Never put `proxy_http_version 2.0;` as a generic configuration when your Nginx version's documentation does not support that value. For gRPC, use the dedicated gRPC proxy capability; for backends requiring HTTP/2 upstream in other contexts, verify module and version support.

## 10. HTTP Protocol and Upstream TLS Are Two Independent Axes

Another misconception is thinking `proxy_http_version 1.1;` makes the connection more secure, or that `https://` forces Nginx to use HTTP/2 upstream.

In reality, there are **two separate choices**:

1. **HTTP protocol version**: 1.0 or 1.1 via `proxy_http_version`.
2. **Transport security**: `http://` (no TLS) or `https://` (TLS), along with certificate validation policy.

Example HTTPS backend on port 8443:

```nginx
location /api/ {
    proxy_pass https://backend.internal.example:8443;
    proxy_http_version 1.1;

    proxy_set_header Connection "";
    proxy_set_header Host $host;

    # Upstream SNI and TLS verification.
    proxy_ssl_server_name on;
    proxy_ssl_name backend.internal.example;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/pki/internal-ca.pem;
}
```

This configuration means **HTTP/1.1 over TLS** from Nginx to the backend. It does not specify that the upstream uses HTTP/2.

The example assumes:

- `backend.internal.example` resolves from the Nginx host.
- The backend presents a valid certificate for `backend.internal.example`.
- `/etc/nginx/pki/internal-ca.pem` contains the appropriate CA and is readable by Nginx.
- Nginx is allowed to connect to port 8443 and the backend supports HTTP/1.1.

**SNI and the Host header are not the same thing.** `proxy_ssl_name` controls the name used for upstream TLS certificate verification/SNI; `proxy_set_header Host $host` controls the HTTP host the backend receives. A backend may use an internal hostname for TLS while routing HTTP virtual hosts by public domain; configure both deliberately.

Never disable upstream TLS verification (`proxy_ssl_verify off;`) just to hide certificate errors. If a backend uses an internal CA, configure the proper trust store or certificate.

## 11. Streaming Requests/Responses: What Impact Does HTTP/1.1 Have?

For large uploads, Server-Sent Events (SSE), or incremental responses, Nginx can buffer bodies to optimize throughput. Buffering is a **separate policy** from HTTP version, yet certain combinations interact technically.

### Request Body Buffering

```nginx
location /upload/ {
    proxy_pass http://127.0.0.1:9000;
    proxy_http_version 1.1;

    proxy_request_buffering off;
    proxy_read_timeout 60s;
}
```

`proxy_request_buffering off;` instructs Nginx to forward request body data to the backend as it arrives instead of waiting to collect the entire body first. When a client sends a request body using HTTP/1.1 **chunked transfer encoding**, Nginx may still have to buffer if the upstream hop uses HTTP/1.0; enabling HTTP/1.1 upstream is an important prerequisite to avoid forced buffering here.

Even so, **`proxy_request_buffering off` does not guarantee zero latency**: TCP, kernel buffering, upstream behavior, intermediate proxies, and request characteristics all play a part. Once Nginx begins streaming a request body to an upstream, retrying to another backend on failure is restricted; factor this into retry and load-balancing design.

### Response Buffering

```nginx
location /events/ {
    proxy_pass http://127.0.0.1:9000;
    proxy_http_version 1.1;

    proxy_buffering off;
    proxy_read_timeout 1h;
}
```

`proxy_buffering off;` lets Nginx send response data to the client as received from the backend, suitable for SSE/streaming applications. This is a **buffering** choice, not a directive upgrading HTTP/1.1 to HTTP/2.

Additionally, `proxy_read_timeout` measures **wait time between successive reads from the upstream**, not a total maximum response duration. A stream can remain open longer than the timeout value as long as data flows steadily.

### HTTP/1.1 Does Not Provide Multiplexing

Reusing an HTTP/1.1 connection differs from **HTTP/2 multiplexing**:

- HTTP/1.1 can reuse one connection across multiple requests **sequentially over time**.
- HTTP/2 can carry multiple concurrent streams over one connection via its framing layer.
- Enabling `upstream keepalive` on HTTP/1.1 **does not provide HTTP/2 stream multiplexing**.

Measure latency and backend capacity rather than assuming "keepalive equals HTTP/2."

## 12. Lab: Verifying the Version Actually Reaching the Backend

The most reliable way to confirm the upstream hop's HTTP version is to **observe at the backend**. Running `curl --http1.0` or `curl --http2` against **Nginx** reveals the version on the client → Nginx hop; it **does not directly prove** which protocol the upstream receives.

We can use a small Node.js backend (if Node.js is available) to return `req.httpVersion`. This is a test backend only; do not use it as-is in production.

### Step 1 — Start the Echo Backend

Create `echo-backend.js` in the learner's own lab directory:

```javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  const result = {
    httpVersion: req.httpVersion,
    method: req.method,
    url: req.url,
    host: req.headers.host,
    connection: req.headers.connection ?? null,
    remotePort: req.socket.remotePort
  };

  console.log("upstream request:", result);
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  res.end(JSON.stringify(result));
});

server.listen(9000, "127.0.0.1", () => {
  console.log("Echo backend listening on 127.0.0.1:9000");
});
```

Run it in a terminal:

```bash
node echo-backend.js
```

`req.httpVersion` is the HTTP version Node.js actually **received from Nginx**. `req.socket.remotePort` is the source TCP port on the upstream connection; if multiple requests share one connection, this value may repeat, though **matching port numbers alone are not absolute proof** if a socket was closed and the OS reused the ephemeral port.

### Step 2 — Configure Nginx to Point to the Backend

Example server in the `http` context:

```nginx
server {
    listen 8080;
    server_name proxy-lab.example.test;

    location /test/ {
        proxy_pass http://127.0.0.1:9000;
        proxy_http_version 1.1;

        proxy_set_header Connection "";
        proxy_set_header Host $host;
    }
}
```

Choose the config file matching your environment's Nginx setup. If the site file is already included inside `http` in `nginx.conf`, place only the `server` block; do not nest an invalid `http { ... }`.

Validate before reloading:

```bash
sudo nginx -t
sudo systemctl reload nginx
```

Only reload when `nginx -t` succeeds. In containers, you can use `docker exec <container> nginx -t` and `docker exec <container> nginx -s reload` against the running container; ensure `127.0.0.1:9000` targets a backend in **the same network namespace**, since the Nginx container's loopback does not reach another container.

### Step 3 — Send Client Requests with Different HTTP Versions

```bash
curl -sS --http1.0 \
  -H 'Host: proxy-lab.example.test' \
  http://127.0.0.1:8080/test/version

curl -sS --http1.1 \
  -H 'Host: proxy-lab.example.test' \
  http://127.0.0.1:8080/test/version
```

Once the configuration is active, both responses typically contain JSON:

```json
{
  "httpVersion": "1.1",
  "method": "GET",
  "url": "/test/version",
  "host": "proxy-lab.example.test",
  "connection": null,
  "remotePort": 48230
}
```

`remotePort` is illustrative and varies per environment. `connection` may vary depending on headers and Nginx/backend policy. The key observation is **`httpVersion: "1.1"` regardless of whether the client called Nginx using HTTP/1.0 or HTTP/1.1**.

Next, temporarily change `proxy_http_version 1.1;` to `proxy_http_version 1.0;` in the same location, run `nginx -t` and reload, then resend the requests. The backend will report `httpVersion: "1.0"` when handled by the updated location. Restore the configuration after the experiment.

### Step 4 — Controlled Keepalive Test

To test upstream connection reuse, declare an `upstream`:

```nginx
upstream echo_pool {
    server 127.0.0.1:9000;
    keepalive 8;
}

server {
    listen 8080;
    server_name proxy-lab.example.test;

    location /test/ {
        proxy_pass http://echo_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
    }
}
```

Send multiple sequential requests and observe `remotePort` at the backend. If requests are handled by the same Nginx worker, the backend keeps connections open, and the pool has an idle socket available, you **may** see the same source port repeated across requests. However, with multiple workers, closed sockets, or un-reused connections at test time, not seeing repetition **does not prove keepalive is misconfigured**.

Never use a client `curl` command alone to claim Nginx reused an upstream connection without observations or metrics from the Nginx → backend hop.

### Step 5 — Testing from an HTTPS/HTTP/2 Client

If the lab has an Nginx TLS listener with HTTP/2 enabled and a `curl` build supporting it, you can run:

```bash
curl -v --http2 https://proxy-lab.example.test/test/version
```

The backend can still report `httpVersion: "1.1"` because `proxy_http_version` is an **independent** rule. Client-side HTTPS/HTTP/2 does not force the Node.js echo backend to receive HTTP/2. This lesson does not cover certificate issuance; only run the HTTPS test where valid domains and certificates exist.

## 13. Inspecting Logs When Choosing Upstream HTTP Version

When troubleshooting, log status and upstream address so you know which backend Nginx contacted. In `http`:

```nginx
log_format proxy_diag
    '$remote_addr "$request" request_proto=$server_protocol '
    'status=$status upstream=$upstream_addr '
    'upstream_status=$upstream_status '
    'upstream_time=$upstream_response_time request_time=$request_time';
```

In `server`:

```nginx
access_log /var/log/nginx/proxy-access.log proxy_diag;
error_log  /var/log/nginx/proxy-error.log warn;
```

| Variable / Field | Meaning | Inference Limitation |
| --- | --- | --- |
| `$server_protocol` | Protocol/version on the **client → Nginx** hop, e.g., `HTTP/1.1` or `HTTP/2.0` | **Not** proof of the upstream HTTP version |
| `$upstream_addr` | Upstream endpoint contacted by Nginx | Does not directly show backend HTTP version |
| `$upstream_status` | Status from upstream, if received | Can be empty if connection failed |
| `$upstream_response_time` | Time of upstream phase in seconds | Does not indicate HTTP version |
| `$request_time` | Total request duration at Nginx in seconds | Does not prove connection reuse |
| `error_log` | Connection errors, timeouts, protocol/header errors | Must correlate with request and timestamp |

**There is no standard default access log variable directly displaying the HTTP version of the request `proxy_pass` sent to the backend.** To verify with certainty, use an echo backend as in Section 12 or an authorized protocol inspection tool in your lab.

Hypothetical log line:

```text
192.0.2.10 "GET /test/version HTTP/1.0" request_proto=HTTP/1.0 status=200 upstream=127.0.0.1:9000 upstream_status=200 upstream_time=0.002 request_time=0.003
```

This line only shows the client called Nginx with HTTP/1.0; if the echo backend reports HTTP/1.1, the two hops use different versions, **matching the configuration**.

## 14. Common Errors and Isolation Table

| Symptom | Possible Cause | How to Verify / Fix |
| --- | --- | --- |
| Legacy backend returns `400 Bad Request` when Nginx sends requests | Backend rejects or misparses version, Host, or headers | Inspect backend logs/echo; test HTTP/1.0 vs. HTTP/1.1 carefully |
| Backend responds `426 Upgrade Required` | Upstream demands another protocol/version or Upgrade mechanism | Read response and backend docs; do not blindly add `Upgrade` to all requests |
| WebSocket handshake fails to reach `101` | Missing `proxy_http_version 1.1`, `Upgrade`, or `Connection`; backend lacks support | Inspect upstream hop headers, WebSocket server logs, and TLS/URL |
| WebSocket connects then drops early | Idle timeout, proxy read timeout, or intermediate network closure | Check `proxy_read_timeout`, ping/pong, backend, and LB |
| HTTP API loses upstream keepalive | `Connection: close`, missing pooling config, backend closes idle sockets | Check `upstream keepalive`, `Connection`, idle timers, reused socket signs |
| `502 Bad Gateway` | Wrong port/protocol, backend down, upstream TLS error, invalid response headers | Check `error_log` and call backend from the proper network |
| `504 Gateway Timeout` | Slow upstream, connect/read did not finish before timeout | Check `proxy_connect_timeout`/`proxy_read_timeout`, backend latency |
| gRPC fails with HTTP/1.1 `proxy_pass` | gRPC requires HTTP/2-capable proxying | Use `grpc_pass` and compatible listener/upstream settings |
| Client uses HTTP/2 yet backend sees HTTP/1.1 | Independent HTTP hops | May be expected behavior; verify `proxy_http_version` |
| HTTPS backend reports certificate mismatch | Wrong SNI, CA, or verification hostname | Check `proxy_ssl_server_name`, `proxy_ssl_name`, `proxy_ssl_trusted_certificate` |
| Streaming upload buffered despite `proxy_request_buffering off` | Upstream hop uses HTTP/1.0 while client body is chunked | Enable HTTP/1.1 where appropriate; review module/request path |
| SSE responses arrive in large bursts | Response buffering or intermediate buffer | Check `proxy_buffering`, app headers, and other proxy layers |

Do not start switching every location to HTTP/1.0 whenever you see `502`. The error may be caused by the backend not running, or Nginx using `https://` against a plain HTTP port (or vice versa), completely unrelated to `proxy_http_version`.

### Distinguishing "HTTP/2 Backend" from "TLS Backend"

Sometimes a backend advertises "HTTP/2 only" and opens an HTTPS port. Using `proxy_pass https://backend; proxy_http_version 1.1;` **does not satisfy** an HTTP/2-only backend: `https://` only enables TLS, whereas `proxy_http_version 1.1` selects HTTP/1.1. Find a module/proxy supporting the protocol the backend requires, or configure the backend to support HTTP/1.1 where architecture permits.

## 15. Design and Performance with Multiple Upstreams

In a load-balancing configuration:

```nginx
upstream orders_pool {
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
    keepalive 32;
}

server {
    listen 8080;

    location /orders/ {
        proxy_pass http://orders_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }
}
```

Nginx picks a backend using the `upstream` strategy (weighted round-robin by default if no algorithm is declared). `proxy_http_version 1.1` specifies **how Nginx speaks to the chosen backend**, while `keepalive 32` enables caching idle connections for reuse.

Points to measure before optimizing:

1. **Frequency of upstream TCP/TLS setup**: reusing connections reduces handshakes, but may not improve latency if the bottleneck is the database or application CPU.
2. **Idle connections per worker**: many workers and many upstream pools can yield more idle sockets than intuitively expected.
3. **Backend idle timeout and max connection limits**: if too low, the backend frequently closes sockets; if too high, the backend spends resources holding idle sockets.
4. **Request body / response streaming**: streaming needs dedicated buffering, timeout, and retry policies.
5. **Backend address changes**: in containers/clusters, upstream hostnames and IPs can change; select DNS resolution mechanisms supported by your Nginx version and ensure network policies allow new connections.

**No single upstream HTTP version is optimal for every protocol**: HTTP/1.1 is generally sensible for REST/HTTP, whereas gRPC requires HTTP/2 via its corresponding module. For legacy backends, verified compatibility takes priority.

## 16. Reasoning Exercises and Suggested Answers

**Exercise 1 — Two HTTP Hops.** A client calls Nginx over HTTP/2. Inside the location, `proxy_http_version 1.1;` is set. Which version does the HTTP API backend receive?

*Hint:* HTTP/1.1 on the Nginx → backend hop. Client-side HTTP/2 is not automatically preserved across `proxy_pass`.

**Exercise 2 — Replacing Defaults.** Why should documentation write `proxy_http_version 1.1;` rather than relying on defaults?

*Hint:* Defaults can vary across Nginx versions. Explicit declaration makes intent clear and testing consistent.

**Exercise 3 — Keepalive.** Is `proxy_http_version 1.1;` alone sufficient to guarantee upstream connection reuse?

*Hint:* Not yet. You must inspect `Connection`, `upstream keepalive`, backend socket retention, idle timers, and connection state.

**Exercise 4 — Units of `keepalive 32`.** Does 32 mean "32 requests/second"?

*Hint:* No. It is the maximum number of **idle** upstream connections cached per worker in the configured pool, not a throughput cap.

**Exercise 5 — WebSocket Protocol.** A WebSocket backend uses HTTP/1.1 Upgrade. Which directives/headers need attention?

*Hint:* `proxy_http_version 1.1;`, `proxy_set_header Upgrade $http_upgrade;`, `proxy_set_header Connection $connection_upgrade;` with `map`, plus timeouts for long-lived connections.

**Exercise 6 — gRPC.** A team plans to change `proxy_http_version 1.1` to `2.0` to proxy gRPC with `proxy_pass`. Is that the right direction?

*Hint:* Do not rely on that approach. Use `grpc_pass` with compatible HTTP/2 listener/client and gRPC upstream settings, checking documentation for your Nginx module/version.

**Exercise 7 — HTTPS Upstream.** With `proxy_pass https://backend.internal.example:8443; proxy_http_version 1.1;`, will Nginx automatically send HTTP/2 upstream?

*Hint:* No. HTTPS relates to TLS; the HTTP version on this hop is still governed by HTTP proxy settings.

**Exercise 8 — Verification.** `curl --http1.0` to Nginx returns 200. Does that prove the backend also received HTTP/1.0?

*Hint:* No. You must observe at the backend using `req.httpVersion` or an upstream protocol inspection tool.

**Exercise 9 — Request Body.** When Nginx proxies HTTP/1.0, why might `proxy_request_buffering off;` be insufficient to stream a chunked client body?

*Hint:* HTTP/1.0 lacks HTTP/1.1 chunked transfer coding; Nginx may need to buffer the content before sending upstream. Select HTTP/1.1 when the backend supports it and test behavior.

**Exercise 10 — Performance.** An API remains slow despite enabling `keepalive 32`. Is it reasonable to conclude "Nginx isn't using HTTP/1.1"?

*Hint:* Insufficient evidence. Check the version actually received by the backend, connection reuse, database query times, upstream latency, CPU/RAM, and network latency.

## 17. Checklist for Choosing Upstream HTTP Version

1. **Identify backend type**: legacy HTTP/1.0, REST/HTTP, WebSocket, or gRPC; for FastCGI/uwsgi/SCGI use specialized modules.
2. **Separate the two hops' protocols**: client HTTP/1.1, HTTP/2, or HTTP/3 does not dictate `proxy_pass` upstream protocol.
3. **Declare intentionally**: use `proxy_http_version 1.1;` for suitable HTTP APIs; `1.0` only when tested compatibility requires it.
4. **If keepalive is desired**, configure the pool, `Connection`, idle limits, and verify reuse at the backend.
5. **If WebSocket is needed**, add Upgrade/Connection, timeouts, and verify `101` responses.
6. **If gRPC is needed**, use `grpc_pass` and compatible HTTP/2; do not treat `proxy_http_version` as a selector for all HTTP versions.
7. **If upstream TLS is needed**, use `https://` or `grpcs://` accordingly, configuring SNI, hostname, and trust chain properly; never confuse TLS with HTTP version.
8. **For streaming**, check `proxy_request_buffering`, `proxy_buffering`, timeouts, and retry behavior.
9. **Test at the backend**: log/echo `httpVersion`, method, path, and headers; watch error logs on protocol errors.
10. **Verify Nginx version**: run `nginx -V` and check directive documentation for the deployed version before relying on defaults.

## 18. Summary

Nginx is a true HTTP boundary: it receives a request on one connection and creates a request to the backend on another connection. Therefore, **the HTTP version used by the browser is not automatically identical to the HTTP version received by the upstream**.

In traditional HTTP reverse proxying, `proxy_http_version 1.1;` explicitly specifies HTTP/1.1 on the upstream side; when socket reuse is needed, configure `Connection` and `upstream keepalive` properly. For WebSocket, HTTP/1.1 Upgrade requires dedicated headers; for gRPC, use `grpc_pass` and appropriate HTTP/2 configuration. Upstream TLS, buffering, and URI routing are separate decisions that must be verified together without conflating their meanings.

When protocol errors occur, verify each hop: **what client → Nginx uses, what Nginx → backend uses, and what the backend actually receives**. Evidence from a backend echo/log and effective configuration is far more reliable than guessing from the HTTP version displayed by `curl` on the client side.

### References

- [NGINX — ngx_http_proxy_module: proxy_http_version](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_http_version).
- [NGINX — ngx_http_proxy_module: proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass).
- [NGINX — ngx_http_upstream_module: keepalive](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#keepalive).
- [NGINX — WebSocket proxying](https://nginx.org/en/docs/http/websocket.html).
- [NGINX — ngx_http_grpc_module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html).
- [NGINX — ngx_http_proxy_module: proxy_request_buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_request_buffering).
- [NGINX — ngx_http_proxy_module: proxy_ssl_verify](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_verify).
