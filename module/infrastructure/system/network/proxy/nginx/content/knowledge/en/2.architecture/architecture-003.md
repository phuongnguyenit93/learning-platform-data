# Connection and HTTP Request Lifecycle Across Processing Phases

In Nginx's architecture, an HTTP request passes through multiple steps before Nginx returns a static resource, calls a backend, or denies access. Understanding this order explains why a `rewrite` rule changes the selected `location`, why a request gets blocked before reaching the application, and why 502/504 errors appear even though the client successfully connected to Nginx.

This lesson belongs to the **NETWORK_PROXY_NGINX** module and focuses on Nginx as a **web server** and **reverse proxy**. Virtual hosts, locations, upstreams, load balancing, TLS/HTTPS, rate limiting, logging, and error diagnosis are placed at their exact points in the connection and request lifecycle.

After studying this lesson, you should be able to:

- Distinguish a **network connection** from an **HTTP request**, even when a single connection serves multiple requests.
- Trace the steps Nginx takes to accept, parse, select `server`/`location`, run HTTP phases, call upstreams, and return responses.
- Explain branches such as `return`, `rewrite`, `try_files`, access denial, and internal redirects.
- Use configuration, access logs, and error logs to determine where a request stopped and whether the fault lies with the client, Nginx, or the backend.

## 1. Two Related but Distinct Lifecycles

The **connection lifecycle** begins when a client establishes a transport connection to an address and port Nginx listens on. The **request lifecycle** begins when Nginx receives and parses an HTTP request over that connection. A single HTTP/1.1 connection can handle multiple requests via keep-alive; HTTP/2 or HTTP/3 can even carry multiple concurrent request streams.

For example, a browser opens an HTTPS connection to `app.example.test:443`, sends `GET /api/products`, and then sends another request. The TLS handshake typically happens only when establishing the connection; `location` selection and access checks happen for **each request**.

~~~mermaid
flowchart TD
    A["Client establishes connection"] --> B["Nginx accepts connection and negotiates protocol"]
    B --> C["Receive and parse HTTP request"]
    C --> D["Select virtual server and location"]
    D --> E["HTTP phases: rewrite, access control, content selection"]
    E --> F{"Processing outcome"}
    F -->|"File / return"| G["Generate HTTP response"]
    F -->|"proxy_pass / grpc_pass"| H["Communicate with upstream"]
    H --> G
    F -->|"Internal redirect"| D
    G --> I["Header/body filters and send response"]
    I --> J["Write logs, release request state"]
    J --> K{"Keep connection?"}
    K -->|"Next request arrives"| C
    K -->|"Close / timeout"| L["Terminate connection"]
~~~

This diagram is a conceptual model: Nginx executes via **non-blocking event handling** and callbacks rather than spawning a dedicated thread per connection. HTTP/2/HTTP/3 requests on different streams can progress interleaved; the diagram should not be read as a global sequential queue.

## 2. From Socket to HTTP Request

### 2.1. Master, Workers, and I/O Events

At startup, the **master** process reads the configuration and manages **worker** processes. Workers accept connections on listening sockets, read/write data, and process requests. On Linux, Nginx commonly uses `epoll`; on BSD systems it can use `kqueue`. While waiting for a client or backend to send more data, a worker can serve other connections.

One worker can manage many connections. The `worker_connections` value limits how many connections a worker can have open concurrently, including connections such as upstream connections; it should not be interpreted directly as HTTP requests per second.

Transport-layer sequence:

1. For HTTP over TCP, the OS completes the TCP handshake, and the connection is accepted and managed by Nginx.
2. For HTTPS over TCP, Nginx also performs the **TLS handshake** before it can read plaintext HTTP requests. TLS SNI can help select the certificate and part of the virtual server configuration during the handshake; ALPN can negotiate HTTP/1.1 or HTTP/2.
3. If HTTP/3 is deployed, the foundation is **QUIC over UDP**, which has its own handshake and stream management without a TCP handshake. High-level HTTP request processing rules still share many similarities.

TLS is handled **before** HTTP phases. A certificate error, TLS version mismatch, or handshake failure can prevent a request from ever reaching `location` or `proxy_pass`.

### 2.2. Reading the Request Line, Headers, and Body

On an established connection, Nginx receives the request line and headers, for example:

~~~http
GET /api/orders?status=open HTTP/1.1
Host: demo.test
Accept: application/json
Connection: keep-alive
~~~

Nginx parses the method, URI, protocol version, and headers, and checks syntax and size limits. Malformed requests can be rejected early with 4xx errors. The **request body is not necessarily read completely right after headers arrive**: modules such as proxy or applications read the body as needed; buffering settings and streaming mechanisms govern when it is read, buffered, or forwarded.

Distinguishing common variables:

| Variable | Meaning | Example |
|---|---|---|
| `$request_uri` | Original URI sent by the client, usually including query string | `/api/orders?status=open` |
| `$uri` | Current normalized URI; may change after rewrite/internal redirect | `/api/orders` |
| `$args` | Current query string | `status=open` |
| `$request_method` | HTTP method | `GET` |
| `$host` | Hostname determined by Nginx from the request or fallback server name | `demo.test` |

`location` matching uses the **normalized URI without the query string**. Hence `/api/orders?status=open` and `/api/orders?status=closed` normally enter the same `location`. The URI can change during processing; therefore `$uri` and `$request_uri` are not always identical.

## 3. How Does Nginx Select the Virtual Host and Location?

### 3.1. The Virtual Server Can Be Determined at Multiple Points

A single listening port can serve multiple `server` blocks. Nginx starts with the default server for the address/port combination (`default_server` or the configuration default), then refines the match when **SNI**, the request-line host, or the `Host` header becomes known.

~~~nginx
server {
    listen 8080 default_server;
    server_name demo.test;
    # ...
}

server {
    listen 8080;
    server_name api.demo.test;
    # ...
}
~~~

Some decisions occur **before the `Host` header is available**, notably TLS certificates. Therefore, you cannot assume every directive applies strictly according to `server_name` from the header from the very start. The `Host` header is also client-supplied data and must be validated if applications use it to construct URLs or verify origin.

### 3.2. Selecting a Location Once the URI Is Known

Nginx selects a matching `location` from the URI. For typical sibling `location` blocks, the core matching order is:

1. Exact match `location = /path`: selected immediately.
2. Remember the **longest prefix** among matching `location /prefix` or `location ^~ /prefix` blocks.
3. If the longest prefix has `^~`, skip regex evaluation and use that prefix.
4. Otherwise, test `location ~ ...` or `location ~* ...` in order of appearance; the first matching regex is selected.
5. If no regex matches, use the remembered longest prefix.

Example:

~~~nginx
location = /health {
    return 200 "ok";
}

location ^~ /api/ {
    proxy_pass http://api_backend;
}

location ~* \.(css|js)$ {
    root /srv/assets;
}

location / {
    root /srv/www;
}
~~~

| URI | Selected Location | Reason |
|---|---|---|
| `/health` | `= /health` | Exact match |
| `/api/orders` | `^~ /api/` | Prefix dedicated to API |
| `/api/app.js` | `^~ /api/` | `^~` prevents the `.js` regex from capturing the request |
| `/css/site.css` | `~* \.(css\|js)$` | Regex matches file extension |
| `/about` | `/` | Fallback prefix |

If `location ^~ /api/` were changed to `location /api/`, the request `/api/app.js` in the example could be captured by the `.js` regex. This is a common routing mistake when adding static-asset locations. Nested `location` configurations have additional rules and should be analyzed separately rather than mechanically applying the table above.

## 4. Nginx HTTP Processing Phases

After parsing the request, Nginx invokes handlers registered by HTTP modules in the **phase engine**. Phases are ordered extension points; some are handled by Nginx core, others allow modules to register handlers, and not every request executes work in every phase.

| Order | Phase (Nginx Name) | Typical Work |
|---|---|---|
| 1 | `POST_READ` | Processes data right after headers are read, e.g., resolving real client IP from trusted proxies (Real IP, if configured). |
| 2 | `SERVER_REWRITE` | Executes `rewrite`/`return` directives in `server` scope before finding a location. |
| 3 | `FIND_CONFIG` | Finds the `location` matching the current URI and determines the applicable location config. |
| 4 | `REWRITE` | Runs `rewrite`/`return` belonging to the selected location. |
| 5 | `POST_REWRITE` | Checks if the URI changed due to rewrite and triggers location re-selection when needed. |
| 6 | `PREACCESS` | Pre-authentication/authorization controls, typically rate limiting (`limit_req`) and connection limiting (`limit_conn`). |
| 7 | `ACCESS` | Checks IP allow/deny (`allow`/`deny`), Basic Auth (`auth_basic`), or auth subrequests (`auth_request`), as configured. |
| 8 | `POST_ACCESS` | Combines access check results and decides whether to proceed or error based on `satisfy` policy. |
| 9 | `PRECONTENT` | Steps prior to content generation, such as file probing and fallback routing via `try_files`. |
| 10 | `CONTENT` | Generates the response or delegates to a content handler: static files, `proxy_pass`, `fastcgi_pass`, `grpc_pass`, etc. |
| 11 | `LOG` | Runs log handlers when the request finishes for access logs and statistics. |

The full source-code names are `NGX_HTTP_POST_READ_PHASE`, `NGX_HTTP_SERVER_REWRITE_PHASE`, ..., `NGX_HTTP_LOG_PHASE`. The table describes **logical order**; it does not mean every phase corresponds to one configuration line or that every directive is a phase handler.

Three points are especially important:

- **A handler can terminate a request early.** `return 301` in `SERVER_REWRITE` or `return 403` in `REWRITE` can produce a response without calling a backend.
- **URI changes can repeat parts of the chain.** A `rewrite` with the `last` flag or an internal redirect from `try_files` can trigger selecting a new `location`. Thus a request does not necessarily pass through the table strictly once.
- **Header filters and body filters are not HTTP phases in the table.** After the content handler produces a response, Nginx applies header/body filter chains, which can compress, alter headers, or stream body chunks before writing to the socket.

### 4.1. Rewrite and Internal Redirect

Suppose a client sends `GET /old/items?id=2`:

~~~nginx
location /old/ {
    rewrite ^/old/(.*)$ /api/$1 last;
}

location /api/ {
    proxy_pass http://api_backend;
}
~~~

Nginx selects location `/old/`, executes the rewrite changing the current URI to `/api/items`, and with the `last` flag **searches for a location again**. The request enters `/api/` and is proxied to the backend, preserving the query string `id=2` in this case.

Distinguish:

- `rewrite ... last`: stops the current rewrite ruleset and restarts location matching for the new URI.
- `rewrite ... break`: stops the current rewrite ruleset and **continues processing within the current location**; does not trigger a new location search.
- `return 301/302/307/308 ...`: sends a **client redirect**; the browser/client must make a new request to the returned URL.
- `try_files $uri $uri/ /index.html`: if preceding paths are not found, can perform an **internal redirect** to `/index.html`; this is not an HTTP 3xx redirect.
- `error_page`, `index`, and certain other mechanisms can also trigger internal redirects or jump to named locations.

Nginx limits the number of internal redirects to detect loops; configurations creating loops can cause 500 errors and corresponding messages in the error log. When handling an error from an **upstream**, to make Nginx apply `error_page` to that status code, also look at `proxy_intercept_errors`; by default, error responses returned by backends are forwarded to the client.

### 4.2. Preaccess vs. Access

In `PREACCESS`, `limit_req` can delay or reject requests exceeding the allowed rate. In `ACCESS`, `allow`/`deny` or authentication modules check access permissions. Therefore:

- A 429 response from `limit_req` (when `limit_req_status 429` is set) can occur **before authentication**.
- A 403 from `deny`, or 401 from Basic Auth, occurs during access checks and normally **does not call the upstream**.
- When multiple access modules exist, `satisfy all` (default) and `satisfy any` affect how results are combined. Do not assume an `allow` directive always bypasses all other authentication mechanisms.

Depending on handlers and configuration, a request can finish in an early phase, or reach the content phase with no specific access checks configured.

## 5. Content Phase: Serve Directly or Call Backend?

At `CONTENT`, Nginx needs a handler to produce the response:

**Serving static files:** `root` or `alias` maps the URI to a filesystem path; the static module opens the file, reads metadata, and prepares the response. `try_files` may already have verified the file or chosen a fallback in `PRECONTENT`. Whether the system uses OS page cache, `sendfile`, or chunked sending are I/O details after content selection.

**Returning directly:** `return 200 "ok"`, `return 403`, or `return 301 ...` can complete the request right in the corresponding rewrite phase without waiting for `CONTENT`.

**Reverse proxy:** `proxy_pass` chooses an upstream, prepares the backend request, opens or reuses a backend connection, sends the request, reads the response, and forwards it to the client. Waiting on sockets does not stall the worker from serving other connections.

Example:

~~~nginx
upstream api_backend {
    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
    keepalive 16;
}

location /api/ {
    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_pass http://api_backend;
}
~~~

Nginx balances requests across servers in the `upstream` group using the configured algorithm (normally round-robin by default). `keepalive 16` allows each worker to cache idle upstream connections for reuse; pairing `proxy_http_version 1.1` with `proxy_set_header Connection ""` avoids telling the backend to close the HTTP/1.1 connection after every request.

**The path sent to the backend must be checked carefully.** With `location /api/` and `proxy_pass http://api_backend;` **without a URI part** after the upstream name, `/api/orders?id=2` is normally forwarded with the same path `/api/orders?id=2` (assuming no URI rewrite altered it). If `proxy_pass http://api_backend/;` is used, the `/api/` part matching the standard prefix location is replaced by `/`, so the backend receives `/orders?id=2`. When combining regex locations, named locations, or rewrites, check the exact `proxy_pass` rules because URI replacement has specific restrictions.

### 5.1. What Happens While Waiting on the Upstream?

A proxy round-trip may involve: selecting a backend → opening/reusing a connection → sending the request → waiting for headers → transferring the response body → finishing. Key behavioral options:

| Setting | Effect |
|---|---|
| `proxy_connect_timeout` | Maximum time allowed to establish a connection to the upstream. |
| `proxy_read_timeout` | Timeout **between two successive read operations** from the upstream, not an absolute limit for the entire request. |
| `proxy_request_buffering` | Determines whether Nginx reads/buffers the request body before forwarding or streams it to the upstream. |
| `proxy_buffering` | Determines whether Nginx buffers the upstream response; affects memory, temp files, and chunk-delivery latency. |
| `proxy_next_upstream` | Rules for trying the next upstream in specific conditions; retry counts and request idempotency must be weighed. |
| `proxy_cache` | Enables response caching under configured rules; a cache hit can avoid contacting the backend. |

The **client → Nginx** connection and **Nginx → backend** connection are separate. A backend connection error can cause Nginx to return 502 or 504 even though the client completed the TLS handshake with Nginx. Likewise, `proxy_read_timeout 30s` does not mean every request taking over 30 seconds fails: this timeout applies to the gap between consecutive reads from the upstream.

### 5.2. From Response to the Client Socket

Once Nginx has the status, headers, and body chunks, **header filters** then **body filters** run as configured: adding/modifying headers, applying `gzip` compression, running filters, or chunking the body. Nginx writes to the socket when writable; with slow clients, I/O and buffering affect transmission progress.

After the request completes or is aborted, Nginx writes to the access log as configured. If the client connection remains reusable, the worker can accept another request on it. With HTTP/2/HTTP/3, closing one stream does not mean closing the whole connection.

## 6. Complete Configuration Example and Tracing a Request

The configuration below runs Nginx on port 8080. Two backend apps listen on `127.0.0.1:9001` and `127.0.0.1:9002`; `/srv/www` holds static content. This is a hands-on configuration: ensure the backends, directory, and permissions exist in the test environment.

~~~nginx
events {}

http {
    limit_req_zone $binary_remote_addr zone=api_rate:10m rate=10r/s;
    limit_req_status 429;

    log_format lifecycle
        'id=$request_id client=$remote_addr host=$host '
        'request="$request" status=$status '
        'time=$request_time upstream=$upstream_addr '
        'upstream_status=$upstream_status upstream_time=$upstream_response_time';

    upstream api_backend {
        server 127.0.0.1:9001;
        server 127.0.0.1:9002;
        keepalive 16;
    }

    server {
        listen 8080 default_server;
        server_name demo.test;

        access_log /var/log/nginx/lifecycle_access.log lifecycle;
        error_log /var/log/nginx/lifecycle_error.log warn;
        client_max_body_size 2m;

        location = /health {
            default_type text/plain;
            return 200 "ok";
        }

        location ^~ /api/ {
            limit_req zone=api_rate burst=20 nodelay;

            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;

            proxy_connect_timeout 3s;
            proxy_read_timeout 30s;
            proxy_pass http://api_backend;
        }

        location / {
            root /srv/www;
            index index.html;
            try_files $uri $uri/ =404;
        }
    }
}
~~~

To observe the path, send a request (once the config is loaded and test backends are running):

~~~bash
curl -i -H "Host: demo.test" \
  "http://127.0.0.1:8080/api/orders?status=open"
~~~

**Expected progression:**

1. **Connection:** client opens TCP to `127.0.0.1:8080`. This port uses plain HTTP in the example, so there is no TLS step.
2. **Request parsing:** Nginx reads `GET`, initial URI `/api/orders?status=open`, header `Host: demo.test`; query string is `status=open`.
3. **Server/location selection:** listener `8080` selects the matching server, `location ^~ /api/` matches `/api/orders` and is retained.
4. **Rewrite:** no rewrite changes the URI, so no location re-match is needed.
5. **Preaccess:** `limit_req` checks rate; if exceeded, Nginx can return 429 directly. Otherwise it proceeds.
6. **Access/precontent:** the example configures neither auth nor `try_files` in the API location, so the request moves to the content handler.
7. **Content/upstream:** `proxy_pass` selects a backend; the request is sent with path `/api/orders?status=open` and configured headers. `X-Request-ID` carries the same ID logged by Nginx.
8. **Response/log:** Nginx forwards the backend status, headers, and body to the client, then writes the access log with `$status`, `$upstream_addr`, `$upstream_status`, and timings.

Compare with two other paths:

- `GET /health` matches the exact location; `return 200` produces the response right in the location's rewrite processing, **without calling a backend**.
- `GET /missing.html` selects `location /`; `try_files` checks `/srv/www` and returns 404 if missing, **with no upstream**.

If the backend expects `/orders` instead of `/api/orders`, adjust URI translation intentionally, such as `proxy_pass http://api_backend/;` in a suitable prefix location.

### Where Does Adding TLS/HTTPS Change the Order?

With `listen 443 ssl`, Nginx performs the TLS handshake (SNI, certificate, TLS version, ALPN) **before** parsing the HTTP request and selecting `location`. Once the HTTP request is parsed, the rewrite/access/content/log phases still apply. When the backend also uses HTTPS, Nginx acts as a TLS client on the **upstream connection** (`proxy_pass https://...`), which is a separate TLS session from the client's. Backend certificate verification must be configured properly; HTTPS on the client side does not automatically guarantee the upstream connection is verified.

## 7. Observing and Diagnosing Where a Request Stopped

To investigate, combine **status code**, **access log**, **error log**, and backend status. A single status code is not enough to pinpoint the cause.

| Symptom | Where to Check First | What to Cross-Check |
|---|---|---|
| TLS handshake fails, client receives no HTTP response | Before request/HTTP phases | Certificate, SNI, listener, TLS versions, error log |
| 400 or headers too large | Request/header parsing | Request syntax, header size limits, error log |
| 413 Request Entity Too Large | Body size limit check | `client_max_body_size`, upload size |
| Unexpected 301/302 | Rewrite or application logic | `return`, `rewrite`, `Location` header, upstream status |
| 403 or 401 before backend | Access | `deny`, `auth_basic`, `auth_request`, error log |
| 429 in the example | Preaccess | `limit_req`, `limit_req_status`, incoming request rate over time |
| 404 from Nginx, no upstream | Location/precontent/static content | Normalized URI, `root`/`alias`, `try_files` |
| 404 but `$upstream_status=404` | Proxy handler/backend | Path forwarded to backend, application routing |
| 502 Bad Gateway | Backend communication | Backend down, connect error, invalid upstream response, error log |
| 504 Gateway Timeout | Backend communication | Connect/read timeouts, upstream latency and progress |
| 499 in Nginx access log | Client closed before request completed | Client timeout/cancellation, wait time, upstream load and status |

In the example, log variables should be read as follows:

- `$status` is the final status Nginx sent/recorded for the request.
- `$upstream_addr` shows contacted backend address(es); multiple values may appear on retries, or `-` if the request did not go to an upstream.
- `$upstream_status` and `$upstream_response_time` reflect upstream results and timing; multiple values correspond to multiple attempts.
- `$request_time` measures request handling duration from Nginx's perspective, covering both client-side and backend-side activity; it is not identical to `$upstream_response_time`.
- `$request_id` correlates Nginx access logs with application logs if forwarded and logged by the app.

A short investigation workflow:

1. Validate configuration with `nginx -t`; when needing the merged config, run `nginx -T` with appropriate admin privileges.
2. Reproduce with `curl -i` or `curl -v` using the exact Host and URI. For HTTPS with multiple virtual hosts, test **both SNI and Host**; changing only the `Host` header does not necessarily change SNI.
3. Find the access log entry by timestamp, path, or `request_id`; compare `status` with `upstream_status`.
4. If `upstream_addr` is absent, inspect virtual host, location, rewrite, access, `try_files`, and direct returns. If an upstream was called, inspect error logs, backend logs, timeouts, health, and the forwarded path.
5. Only after pinpointing the fault location should you adjust the corresponding directive and re-test on the reproduced request.

**Note on client IP:** `X-Forwarded-For` can contain values injected by clients or intermediate proxies. If used for rate limiting or access control, configure trusted proxy lists and the Real IP mechanism properly; never blindly trust arbitrary externally supplied headers.

## 8. Practical Variants That Follow the Same Architecture

**WebSocket.** The client typically starts with an HTTP/1.1 request carrying upgrade headers. Nginx checks `location` and access rules like any HTTP request; when proxying WebSocket, `Upgrade` and `Connection` headers must be forwarded appropriately so the backend accepts the upgrade. After `101 Switching Protocols`, the connection is used for bidirectional data exchange, and closing/timeouts behave differently from a short standard response body.

**gRPC.** gRPC typically runs over HTTP/2; Nginx uses `grpc_pass` as the content handler. Virtual server/location selection and corresponding checks still apply, but framing and upstream connections must be configured for gRPC/HTTP/2 rather than treated as a plain HTTP/1.1 request.

**Cache.** With `proxy_cache` enabled, the proxy handler can serve cached content instead of contacting the backend. The request still undergoes location matching, configured controls, and logging; the absence of an upstream connection on a cache hit is not an error. For clear analysis, add `$upstream_cache_status` to your log format.

**Subrequests.** Modules such as `auth_request` can issue internal subrequests to an authentication service. Subrequests have their own processing cycle; access log line counts do not necessarily equal internal activity counts because subrequest logging depends on configuration. Distinguish main client requests from internal subrequests when analyzing traffic.

## 9. Self-Check Exercises

1. Why can a browser send multiple requests over a single HTTPS connection while Nginx still selects a `location` for each request?
2. With `location /api/` and regex `location ~* \.js$`, what can happen to `/api/app.js`? Where should `^~` be added to protect API routing?
3. A request receives 429 and the access log has no `$upstream_addr`. Identify the phase that likely terminated the request and why the backend logged nothing.
4. Changing `rewrite ... last` to `rewrite ... break` can alter the final content handler in what way?
5. If a client receives 504 after a successful TLS handshake, which connection and which timeouts should you inspect first?
6. Compare `proxy_pass http://api_backend;` vs. `proxy_pass http://api_backend/;` inside `location /api/`: predict the URI the backend receives for `GET /api/orders?page=2`, then verify using application logs.
7. One request `/health` returns 200 and another `/api/orders` returns 502, both arriving on port 8080. Identify the shared phases and where the two paths diverge.

You can practice by logging a request ID in the access log, sending `/health`, `/missing.html`, and `/api/orders`, and explaining each log line based on the phases the request traversed.
