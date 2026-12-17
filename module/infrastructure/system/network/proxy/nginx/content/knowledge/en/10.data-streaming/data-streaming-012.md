# Role of X-Accel-Buffering and X-Accel-Redirect in Nginx

## 1. Why Can the Application Control How Nginx Handles Responses?

When Nginx acts as a reverse proxy, the backend typically decides the HTTP content and status, while Nginx delivers the response to the client. However, there are cases where the backend **knows the purpose of a response better** than Nginx configuration relying solely on URLs:

- A normal API returns short JSON and benefits from Nginx buffering the response.
- Another API returns Server-Sent Events (SSE), needing each event delivered to the client early.
- An application verifies permission to download a report and then wants Nginx to serve the large file from disk itself, instead of having the application process read and transmit the entire file.

Nginx supports special response headers in the `X-Accel-*` family. Two key headers for these problems are:

1. **`X-Accel-Buffering`** — asks Nginx to enable or disable *response* buffering for the response currently being handled.
2. **`X-Accel-Redirect`** — asks Nginx to perform an *internal redirect* to another URI, typically to serve a protected file after the application has authenticated and authorized the caller.

These are **not** two variants of the same feature. `X-Accel-Buffering` decides *how data is transferred*; `X-Accel-Redirect` decides *the processing path and resource used to build the final response*.

In the **NETWORK_PROXY_NGINX** module, understanding these two headers helps deploy reverse proxies with `location`, `upstream`, TLS/HTTPS, streaming content, caching, logging, and access control along the proper responsibility boundary between Nginx and the application.

**Expected learning outcomes:** learners can explain both headers accurately, deploy SSE without unintended buffering, build private file download flows using internal locations, control path-traversal and header-spoofing risks, and verify using `nginx -t`, `nginx -T`, `curl`, and logs.

## 2. Map of Response Flows and the Role of Both Headers

A normal response:

~~~text
Client ──request──> Nginx ──request──> Application
Client <─response── Nginx <─response── Application
~~~

With `X-Accel-Buffering: no`, the application still supplies the body; Nginx changes how it **reads and forwards that body**.

With `X-Accel-Redirect: /_private/reports/a.pdf`, the application supplies an **internal rerouting decision**; Nginx can discard the upstream body and serve the corresponding file from a protected location.

~~~mermaid
flowchart TB
    C["Client sends request"] --> N["Nginx selects location"]
    N --> A["Backend application"]
    A --> H{"Response has any X-Accel?"}
    H -->|"X-Accel-Buffering: no"| S["Nginx forwards response body incrementally"]
    H -->|"X-Accel-Redirect: /_private/..."| I["Internal redirect to permitted URI"]
    H -->|"None"| D["Handle response per proxy config"]
    I --> F["Nginx opens file or processes internal location"]
    S --> C
    F --> C
    D --> C
~~~

Conceptual diagram: Nginx still evaluates context, filters, memory, ignore-headers settings, and request conditions. Do not assume every application `write()` call maps to exactly one TCP packet or one client screen refresh.

### Quick Comparison Table

| Criterion | `X-Accel-Buffering` | `X-Accel-Redirect` |
| --- | --- | --- |
| Typical origin | Backend response header | Backend response header |
| Typical values | `no` or `yes` | Internal URI, e.g., `/_private/report.pdf` |
| Primary effect | Alters response buffering | Internally switches processing to another URI |
| Sends HTTP 301/302 to client? | No | No |
| Does backend send final body? | Yes, for normal streaming responses | Usually no; Nginx serves the target resource |
| Needs `internal` location? | No | Recommended for private files |
| Common use cases | SSE, streaming responses | Authorized file downloads, large resources |
| Primary risk | Increases upstream connections held when clients are slow | Resource leakage if target URI/authorization is poorly controlled |

## 3. `X-Accel-Buffering`: Controlling Response Buffering Per Response

### 3.1. What Is Nginx Response Buffering?

When `proxy_buffering on;`, Nginx tries to read data from upstream quickly, holding response parts in memory buffers and using temporary files if needed. The goal is avoiding keeping the backend waiting on slow-reading Internet clients.

~~~nginx
# Example inside an HTTP server.
location /api/ {
    proxy_buffering on;
    proxy_pass http://127.0.0.1:8080;
}
~~~

For small JSON, this usually makes sense. For long-lived responses, however, small chunks can sit inside buffers, causing clients to receive updates late.

`X-Accel-Buffering` lets the backend **make a per-response request**:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache
X-Accel-Buffering: no

event: progress
data: {"percent":10}

~~~

When Nginx processes the header in default fashion, `no` asks to disable response buffering for that response. `yes` can ask to enable buffering. Whether it takes effect still depends on actual config and proxy module behavior.

**Note:** the header is sent from **backend to Nginx**, not sent by the client to command Nginx. Nginx typically consumes `X-Accel-*` headers as internal control directives instead of forwarding them verbatim to the client. Thus, not seeing `X-Accel-Buffering` in `curl -i` on the client side **does not prove** the backend omitted it or Nginx ignored it.

### 3.2. Do Not Confuse with `proxy_request_buffering`

~~~nginx
location /api/upload/ {
    proxy_request_buffering off;
    proxy_buffering on;
    proxy_pass http://127.0.0.1:8080;
}
~~~

Two distinct directives:

- `proxy_request_buffering` acts on the **request body** going from client to backend.
- `proxy_buffering` acts on the **response body** going from backend to client.

`X-Accel-Buffering` relates to response buffering; it **does not turn** `proxy_request_buffering on` into `off` and does not make client upload requests forward incrementally.

Remember the rule: the backend returns `X-Accel-Buffering: no` when it knows a response must be **pushed incrementally**; the application still must actively flush data, otherwise there are no chunks for Nginx to forward.

### 3.3. Why Does `X-Accel-Buffering: no` Commonly Pair with SSE?

Server-Sent Events (SSE) is an HTTP response kept open for long periods, typically with `Content-Type: text/event-stream`. Each event is separated by a blank line:

~~~text
event: status
data: {"message":"started"}

event: progress
data: {"completed":25}

event: progress
data: {"completed":50}

~~~

If events only show up in batches after tens of seconds, the client loses real-time responsiveness. The backend can return:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache
X-Accel-Buffering: no

: heartbeat

event: status
data: {"message":"ready"}

~~~

In the example, the line starting with `:` is an SSE comment usable as a heartbeat. The backend needs to flush headers and each event as needed; Nginx cannot fabricate events still sitting inside application framework buffers.

### 3.4. Nginx Configuration for Response Streaming

Suppose an application serves both JSON and SSE from the same backend:

~~~nginx
# Placed inside an HTTP server.
location /api/ {
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header Connection "";

    proxy_buffering on;
    proxy_read_timeout 90s;
    proxy_pass http://127.0.0.1:8080;
}
~~~

In this setup, `proxy_buffering on` is the location's default policy. If endpoint `/api/events` returns `X-Accel-Buffering: no`, Nginx can turn off buffering **for that specific response**, while JSON responses continue using standard buffering policy.

An alternative is splitting the SSE route to configure it directly:

~~~nginx
location /api/events/ {
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header Connection "";

    proxy_buffering off;
    proxy_cache off;
    proxy_read_timeout 90s;

    proxy_pass http://127.0.0.1:8080;
}
~~~

These are **two design options**, not both needed simultaneously for the same request. The first is flexible when the backend knows which responses stream; the second lets Nginx manage policy by route.

Note that `proxy_read_timeout` is the wait **between read operations from upstream**, not a limit on the total lifetime an SSE connection can exist. The backend may need periodic heartbeats to keep idle links from being closed by Nginx or intermediate proxies.

### 3.5. What Causes the Header to Be Ignored?

Nginx provides the directive:

~~~nginx
proxy_ignore_headers X-Accel-Buffering;
~~~

If this directive is active in a location, Nginx **ignores the control effect** of the `X-Accel-Buffering` response header from the backend. At that point, having the backend emit `X-Accel-Buffering: no` is no longer a reliable way to alter buffering in that location.

Example illustrating two policies:

~~~nginx
# Option A: honor X-Accel-Buffering from backend.
location /api/events/ {
    proxy_buffering on;
    proxy_pass http://127.0.0.1:8080;
}

# Option B: ignore the backend's control header.
# Do not place the same prefix location name in the same server as A.
location /api/events/ {
    proxy_buffering on;
    proxy_ignore_headers X-Accel-Buffering;
    proxy_pass http://127.0.0.1:8080;
}
~~~

With A, the backend can request `no` per response. With B, Nginx's own proxy buffering policy stays decisive and cannot be altered by that header.

**Distinguish easily confused directives:** `proxy_ignore_headers` stops Nginx from *processing* certain special upstream response headers, whereas `proxy_hide_header` controls *whether an upstream header is forwarded in the client response*. Two separate purposes; hiding a header from the client is not the standard way to govern buffering.

### 3.6. Limits of Streaming

Even when `X-Accel-Buffering: no` takes effect, when the client sees data still depends on:

- Whether the app/backend invokes flush after each event.
- Whether middleware compresses, batches bodies, or waits for buffer thresholds.
- Whether Nginx runs other filters or is overridden by proxy policies.
- Whether a CDN/load balancer in front of Nginx has its own buffers or timeouts.
- TLS, TCP congestion/flow control, HTTP/2 framing, and whether the client app itself buffers output.

**`X-Accel-Buffering: no` does not create a "zero-copy pipe" and does not guarantee absolute delivery times.** It is a signal controlling Nginx's response buffering mechanism when supported and not ignored.

## 4. `X-Accel-Redirect`: Handing Resource Serving to Nginx

### 4.1. The Private File Problem

Suppose a user requests to download an invoice report:

~~~text
GET /downloads/report-42
Cookie: session=...
~~~

The application must verify:

1. Is the session/token valid?
2. Does the user have permission to read `report-42`?
3. Has the report file been created and does it belong to the right org/user?

If the application must then read and send a multi-GiB file over an HTTP response, worker/backend connections can stay pinned long by slow-downloading clients. Nginx already serves static files more efficiently at the web server layer. The right split is **application decides authorization**, then **Nginx serves the file**.

After authenticating successfully, the backend can return:

~~~http
HTTP/1.1 200 OK
X-Accel-Redirect: /_private/reports/report-42.pdf

~~~

Nginx reads `X-Accel-Redirect` and switches processing **internally** to URI `/_private/reports/report-42.pdf`, per the matching location config. The client does not receive a 301/302 to fetch this URI itself; the browser keeps receiving the response under `/downloads/report-42`.

The backend **does not need to send the file contents** in the response carrying `X-Accel-Redirect`. Any upstream body, if present, is not the final download payload in this pattern.

### 4.2. Authenticate-Then-Serve Flow

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant A as Application
    participant F as Private file
    C->>N: GET /downloads/report-42 + cookie
    N->>A: Forward request
    A->>A: Authenticate & authorize
    alt Denied
        A-->>N: 401 / 403
        N-->>C: Forward error response
    else Permitted
        A-->>N: 200 + X-Accel-Redirect: /_private/reports/report-42.pdf
        N->>N: Internal redirect to location with internal
        N->>F: Read specified file
        F-->>N: File bytes
        N-->>C: 200/206 and file bytes
    end
~~~

Final HTTP status also depends on file existence, request type, and config: if the file is missing, Nginx may return 404; if the client requests a valid byte range and the file-serving mechanism supports it, the response can be 206. `X-Accel-Redirect` does not guarantee always returning 200.

### 4.3. Nginx Must Have an Internal Location

Suppose the real file sits at:

~~~text
/srv/app/private-files/reports/report-42.pdf
~~~

Configuration inside an HTTP server:

~~~nginx
location /_private/ {
    internal;
    alias /srv/app/private-files/;
}
~~~

When the backend sends `X-Accel-Redirect: /_private/reports/report-42.pdf`, Nginx maps the URI to:

~~~text
/srv/app/private-files/reports/report-42.pdf
~~~

`alias` replaces the URI prefix `/_private/` with the directory `/srv/app/private-files/`. The trailing slashes in the example are chosen consistently to avoid unintended path concatenation.

The `internal;` directive prevents external clients from requesting this location directly. If someone calls:

~~~http
GET /_private/reports/report-42.pdf HTTP/1.1
Host: files.example.test
~~~

Nginx normally returns **404** because the location is restricted to internal requests. Yet an internal redirect is permitted to route the request into that location.

**Important:** `internal` does not decide which user may download which report. The application itself must complete authorization checks before emitting the header. `internal` only blocks direct access via public URLs.

## 5. Complete Configuration: App Authorizes, Nginx Delivers File

Assume the auth app sits at `127.0.0.1:9000`; files are stored under `/srv/app/private-files/`. The lab uses port 8088 to avoid impacting production HTTPS services.

~~~nginx
# Place inside http context (do not nest another http if file is included).
upstream download_app {
    server 127.0.0.1:9000;
}

server {
    listen 127.0.0.1:8088;
    server_name files.example.test;

    access_log /var/log/nginx/download.access.log;
    error_log /var/log/nginx/download.error.log warn;

    # Clients only call this endpoint.
    location /downloads/ {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;

        proxy_cache off;
        proxy_pass http://download_app;
    }

    # Prevent clients from accessing the internal URI directly.
    location /_private/ {
        internal;
        alias /srv/app/private-files/;

        add_header Cache-Control "private, no-store" always;
    }
}
~~~

Example backend handling for `GET /downloads/report-42`:

~~~text
1. Receive cookie/token and identify user/tenant.
2. Look up report ID in DB and check read permission.
3. If invalid: return 401/403/404 per API contract.
4. If valid: fetch the controlled storage path of the report.
5. Return 200 with header:
   X-Accel-Redirect: /_private/reports/report-42.pdf
   No need to stream the PDF contents from the app.
~~~

Assume the backend maps report IDs to safe URI paths. The name `report-42.pdf` is not taken straight from an unchecked free-form client parameter. The program must never let users supply `../../../` or arbitrary internal URIs.

### Which File Gets Downloaded?

| Client calls | Application returns | Nginx performs |
| --- | --- | --- |
| `/downloads/report-42` with permission | `X-Accel-Redirect: /_private/reports/report-42.pdf` | Reads `/srv/app/private-files/reports/report-42.pdf` |
| `/downloads/report-42` without permission | `403` or `404` per policy | Forwards app response; does not serve file |
| `/_private/reports/report-42.pdf` directly | App not called | Returns 404 due to `internal` |
| `/downloads/report-42` authorized yet file deleted | Valid internal redirect header | May return 404 from Nginx when opening file |

If the file sits on another machine and **Nginx cannot see that filesystem**, `alias` will not magically establish a transfer link to the file host. Use a shared volume, object storage gateway, or another architecture ensuring Nginx can genuinely read the authorized resource.

### File Serving Can Be Optimized

Nginx can use file-serving optimizations such as `sendfile` where supported:

~~~nginx
# Example inside an appropriate http or server context:
sendfile on;
~~~

Actual optimization depends on OS, filesystem, TLS, traffic, and file-serving config. Do not treat `sendfile on` as a prerequisite for `X-Accel-Redirect` to work.

Nginx can also handle HTTP Range requests for static files under suitable conditions, enabling downloads to resume from a given offset. Still, test `206 Partial Content`, `Content-Range`, caching, and real download clients; do not assume every backend file pattern supports Range identically.

## 6. Security with `X-Accel-Redirect`: Non-Negotiable Safeguards

### 6.1. `internal` Is a Guard Layer, Not an Authorization Mechanism

An application with an authorization bug can still emit `X-Accel-Redirect` pointing to another user's file. Nginx will serve the authorized URI within its configured scope, so **the application must validate identity, resource permissions, tenant, and file state** before emitting the header.

Safety principles:

1. Use a dedicated internal prefix, such as `/_private/`, with the `internal` directive.
2. Point `alias` to the minimal required directory—never accidentally to `/`, `/etc/`, or all of storage.
3. Never pass raw client-supplied paths directly into `X-Accel-Redirect`; map validated resource IDs to permitted internal URIs.
4. Normalize/validate paths and filenames before constructing headers; watch out for `..`, separators, URL encoding, and symlinks.
5. Check Nginx worker read permissions; workers do not need write access to the file repository merely to serve downloads.
6. Avoid exposing internal paths or sensitive details in public responses or unprotected logs.

An `internal` location does not automatically block symlinks pointing outside the intended directory. Filesystem policies and, where applicable, Nginx symlink controls must be reviewed independently.

### 6.2. Do Not Trust Every Upstream to Return X-Accel-Redirect

`X-Accel-Redirect` is an **Nginx control header**, so backends emitting it must be treated as trusted sources within their scope. If a less-trusted backend or an app allowing client-controlled response headers emits it, Nginx could be steered into internal locations that ought not to be reachable that way.

A restricting mechanism is:

~~~nginx
location /untrusted-service/ {
    proxy_ignore_headers X-Accel-Redirect;
    proxy_pass http://127.0.0.1:9100;
}
~~~

When active, Nginx **does not treat** `X-Accel-Redirect` from that upstream response as an internal redirect request. Pair this with denying unnecessary filesystem access to components that do not need it.

**Do not set `proxy_ignore_headers X-Accel-Redirect;` on authorized download routes** that depend on the header working. It belongs to a different context, when you deliberately want to disable upstream internal-redirect control.

### 6.3. Download Filenames and Response Headers

The application may want users to receive a meaningful filename via `Content-Disposition`, and file format via `Content-Type`. During an internal redirect, Nginx generates the final response from the target resource; **do not assume every header from the initial upstream response is preserved in every situation**.

Inspect the final response with `curl -i` and set necessary headers in the internal location or design a trusted metadata-passing mechanism. Never inject unvalidated control characters from filenames into HTTP headers; for internationalized filenames, consider HTTP `filename*` syntax.

For private resources, you can set:

~~~nginx
location /_private/ {
    internal;
    alias /srv/app/private-files/;
    add_header Cache-Control "private, no-store" always;
}
~~~

This is an HTTP policy signal for client/proxy caches; it **does not encrypt files on disk** or prevent all internal temporary storage. File permissions, volumes, and data retention policies must still be evaluated.

### 6.4. Do Not Turn Download Endpoints into Open Redirects or Arbitrary File Gateways

Dangerous design example:

~~~text
Client: GET /downloads?path=/_private/other-tenant/secret.pdf
Backend: X-Accel-Redirect = raw client-supplied query path
~~~

If the backend fails to enforce permissions and restrict URIs, Nginx can be abused to serve files outside the caller's scope. Better:

~~~text
Client: GET /downloads/report-42
Backend: look up report-42 in DB and verify permissions
Backend: map report-42 -> internal URI within allowed file set
Backend: return X-Accel-Redirect for the controlled URI
~~~

Audit-log the **resource ID, authenticated user/tenant, and authorization decision**, rather than logging only a file path.

## 7. Why Is X-Accel-Redirect Not an HTTP Redirect?

For a standard HTTP redirect:

~~~http
HTTP/1.1 302 Found
Location: /new-url
~~~

The client sends a **second request** to `/new-url`; the URL may change and the second request may have to re-authenticate.

For `X-Accel-Redirect`:

~~~http
HTTP/1.1 200 OK
X-Accel-Redirect: /_private/reports/report-42.pdf
~~~

The header is processed by Nginx **inside the current request**. The client never accesses `/_private/` directly and does not see a 302 response just because the app emitted `X-Accel-Redirect`.

| Comparison point | `return 302` / HTTP `Location` | `X-Accel-Redirect` |
| --- | --- | --- |
| Who executes the next step? | Client (if following redirect) | Nginx |
| Does client see the new URL? | Usually yes | No |
| Additional client requests? | May generate another request | No extra request needed |
| Can target an `internal` location? | Client cannot access directly | Yes, if URI and config allow |
| Used to serve private files after app authorization? | Possible via separate signed URLs | Fits Nginx-serves-file pattern cleanly |
| Must backend still check permissions? | Architecture-dependent | **Yes**, before emitting the header |

`X-Accel-Redirect` also differs from `rewrite` and `try_files`: `rewrite` alters URIs by config rules; `try_files` probes candidate files; `X-Accel-Redirect` lets the **upstream respond with an internal URI** after the application makes its decision.

## 8. Relationship with Caching, Buffering, and Large File Transfers

`X-Accel-Buffering` and `X-Accel-Redirect` are not caching mechanisms. They fit across three layers:

| Mechanism | Question answered | Example |
| --- | --- | --- |
| Response buffering | Read ahead/buffer response bytes for the current request? | `proxy_buffering on/off`, `X-Accel-Buffering: no` |
| Internal redirect | Which resource produces the final response? | `X-Accel-Redirect: /_private/report.pdf` |
| Proxy cache | Store response to serve future requests? | `proxy_cache`, `proxy_cache_path` |

In the SSE case, disabling buffering gets events to clients early, while caching usually must be disabled or strictly controlled.

In the private download case, the backend only sends a header; Nginx serves the internal file. Thus **backend-proxy response buffering settings** are not the main lever for optimizing static file reads after an internal redirect. Focus on static file serving settings, client speed, file permissions, and HTTP caching on the target location.

If a public endpoint is cacheable, decide based on permissions and data. **Never casually cache authenticated responses tied to cookies, Authorization, or tenants**, even when the backend uses `X-Accel-Redirect`. Nor should you assume enabling `proxy_buffering on` saves the response for the next user.

## 9. Observing and Verifying X-Accel-Buffering in Practice

### 9.1. How to Test SSE Properly

Suppose Nginx listens on `127.0.0.1:8088` with host `app.example.test` and route `/api/events`. The backend must actually emit events spaced a few seconds apart.

~~~bash
curl -i -N --http1.1 \
  --resolve app.example.test:8088:127.0.0.1 \
  http://app.example.test:8088/api/events
~~~

`-N` or `--no-buffer` turns off `curl`'s own output buffering. When testing, log **when the backend flushes an event** and **when the client sees it**.

Run controlled experiments:

1. Backend omits `X-Accel-Buffering`, Nginx sets `proxy_buffering on`.
2. Backend emits `X-Accel-Buffering: no`, Nginx keeps `proxy_buffering on` and does not ignore the header.
3. Nginx adds `proxy_ignore_headers X-Accel-Buffering;` for comparison.
4. Nginx explicitly sets `proxy_buffering off` on the SSE location.

If there is no clear difference, check event size, app flushing, compression, CDN layers, client program, and loaded Nginx config. Do not conclude a header is broken from one observation showing no change.

### 9.2. Do Not Look for the Header Only in Client Responses

Because Nginx can consume `X-Accel-Buffering` as an internal header, `curl -i` against Nginx **may not display it**. To confirm the backend actually emits the header, check direct backend responses in a test environment or use internal logging/tracing.

You can log upstream response headers via Nginx variables like `$upstream_http_x_accel_buffering` when appropriate, while verifying config and avoiding dumping unnecessary details into public access logs.

### 9.3. Distinguishing Timeouts from Buffering

If an SSE client disconnects after roughly 60 seconds of silence, the cause may be `proxy_read_timeout` or another proxy's timeout. If events arrive late yet the connection remains open, the cause may be buffering/flushing. These are **two distinct symptom groups**.

Measure concurrently:

| Signal | Possible indication |
| --- | --- |
| Events received in uneven bursts | Buffering in backend, Nginx, CDN, or client |
| Connection closed after long gap with no new bytes | Idle/read timeout |
| Backend emits events steadily yet client sees them late | Check intermediate proxies/filters |
| Nginx logs 502/504 | Upstream/timeout/protocol issue; check error log |
| Client sees HTTP 200 headers yet no events | Unflushed, buffered, or backend stopped emitting data |

## 10. Observing and Verifying X-Accel-Redirect

### 10.1. Three Mandatory Test Scenarios

Using the section 5 example, test:

1. **Authorized user:** call `/downloads/report-42`, confirm response delivers the right file and metadata.
2. **Unauthorized user:** call the same endpoint, confirm only the API contract's error response returns, leaking no file.
3. **Direct access to internal URI:** call `/_private/reports/report-42.pdf`, confirm it is denied (normally 404).

Example lab commands:

~~~bash
# Request file through the app endpoint. Add valid lab cookie/token if needed.
curl -i \
  --resolve files.example.test:8088:127.0.0.1 \
  http://files.example.test:8088/downloads/report-42

# Attempt direct external access to the internal path.
curl -i \
  --resolve files.example.test:8088:127.0.0.1 \
  http://files.example.test:8088/_private/reports/report-42.pdf
~~~

For large or binary files, do not print the entire body to the terminal. Inspect headers with `curl -I` when the backend supports HEAD properly, or use `curl -D headers.txt -o downloaded.pdf ...` **in an authorized test folder**. GET and HEAD can follow different code paths in apps; testing only HEAD may not fully validate the GET flow.

For a file supporting byte ranges, test a partial slice:

~~~bash
curl -i \
  -H "Range: bytes=0-99" \
  --resolve files.example.test:8088:127.0.0.1 \
  http://files.example.test:8088/downloads/report-42
~~~

If Nginx serves the file with range support, the response can be `206 Partial Content` with a valid `Content-Range`. Do not treat every non-206 reply as a bug if the route/app or file conditions do not support ranges.

### 10.2. Separating Auth Errors from File Errors

| Result | What to check |
| --- | --- |
| App returns 401/403 | Session/token, app permission check; never reached file serving |
| Client gets 404 calling `/_private/...` directly | `internal` is blocking external access as expected |
| Authorized yet client gets 404 | URI inside `X-Accel-Redirect`, `alias`, file existence/read permissions |
| Authorized yet client gets 403 | File/directory permissions, location policy, or filesystem |
| Wrong file downloaded | Resource ID → internal URI mapping bug, normalization/path traversal, tenant data |
| Wrong `Content-Type` or filename | Final response headers in internal location and backend metadata |
| Very slow download | Client speed, disk, sendfile, TLS, ranges, I/O, and file read capability |
| Internal path leaked in response | Check how proxy handles headers and which headers are exposed/logged |

### 10.3. Nginx Logs Do Not Tell the Whole Story

A download via `X-Accel-Redirect` can involve both an **upstream authorization response** and an **internal file-serving phase**. Final `$status` reflects the response sent to the client; upstream variables may reflect contacting the backend.

To trace root cause, inspect:

- Nginx access log: initial request URI, final status, timing, bytes sent.
- Nginx error log: file open errors, permission errors, internal URIs, upstream errors.
- Application log: authenticated user/tenant, resource ID, authorization decision, selected internal URI (in restricted-access logs).
- Filesystem checks: real file, read permissions, volume mounts, and symlinks.

Avoid logging tokens, cookies, or sensitive paths to public logs. A shared correlation ID between Nginx and the app links phases of the same request without logging secrets.

## 11. When to Use the Two X-Accel Headers and When Not To

| Problem | Option to consider | Why |
| --- | --- | --- |
| Short, standard JSON APIs | Keep default response buffering | Helps isolate backend from slow-reading clients |
| SSE needing per-event push | `X-Accel-Buffering: no` from app or `proxy_buffering off` on location | Prevents unintended event batching |
| Conditional streaming responses on the same route | Backend controls with `X-Accel-Buffering` | The app knows which specific responses need streaming |
| Large body uploads from client to app | `proxy_request_buffering`, body/temp limits | `X-Accel-Buffering` does not govern the request direction |
| Private report downloads sitting on Nginx disk | `X-Accel-Redirect` + `internal` location + `alias` | App authorizes, Nginx transfers the file |
| Public images from static directory | `root`, `alias`, `try_files` | No need for per-request app authorization |
| Files stored on remote object storage | Signed URLs or suitable storage gateway | `alias` can only read files/volumes accessible to Nginx |
| Untrusted backend able to set response headers | `proxy_ignore_headers X-Accel-Redirect` if feature unused | Prevents unintended redirection to internal URIs |
| Want browser to navigate to another URL | HTTP 3xx/`Location` | `X-Accel-Redirect` does not change the client URL |

## 12. Behavior Prediction Exercises

### Exercise 1 — Will Buffering Be Turned Off?

Consider the location:

~~~nginx
location /events/ {
    proxy_buffering on;
    proxy_pass http://127.0.0.1:8080;
}
~~~

Backend returns `Content-Type: text/event-stream` and `X-Accel-Buffering: no`.

**Question:** Can Nginx deliver events to the client earlier than default? Does this header switch `proxy_request_buffering` to `off`?

**Answer:** Yes, if Nginx honors the header and it is not disabled by `proxy_ignore_headers`. The header requests disabling **response** buffering and does not alter request buffering.

### Exercise 2 — What Does `proxy_ignore_headers` Do?

~~~nginx
location /events/ {
    proxy_buffering on;
    proxy_ignore_headers X-Accel-Buffering;
    proxy_pass http://127.0.0.1:8080;
}
~~~

Backend continues returning `X-Accel-Buffering: no`.

**Answer:** Nginx ignores the control effect of that header; you cannot rely on the backend disabling buffering via `X-Accel-Buffering` in this location. To ensure the route streams responses intentionally per config, set `proxy_buffering off` directly and inspect all layers.

### Exercise 3 — Which File Does the Internal URI Map To?

~~~nginx
location /_files/ {
    internal;
    alias /data/private/;
}
~~~

Application returns:

~~~http
HTTP/1.1 200 OK
X-Accel-Redirect: /_files/invoices/2026-12.pdf

~~~

**Question:** Which file does Nginx open, and can a client request `/_files/invoices/2026-12.pdf` directly?

**Answer:** Nginx is expected to open `/data/private/invoices/2026-12.pdf`. Clients calling the internal URI directly are blocked by `internal`, normally receiving 404. Through an authorized application endpoint, the internal redirect can still serve that file.

### Exercise 4 — Does the X-Accel-Redirect Header Grant Authorization?

An application returns `X-Accel-Redirect: /_files/tenant-B/secret.pdf` even though the caller belongs to tenant A.

**Analysis:** That is a severe authorization or resource-mapping flaw in the backend. `internal` cannot rescue a case where the backend **already emitted** an invalid internal URI; Nginx was told to serve a resource the app wrongly "authorized." Verify ownership/tenant, sanitize URIs, restrict allowed paths, and audit-log.

### Exercise 5 — Nginx Is Healthy, Yet Download Returns 404

The user logged in and was authorized by the app to download `report-42`, yet the client still receives 404. Backend logs confirm it returned `X-Accel-Redirect`.

**Suggested answer:** Compare the URI in the header against the `internal` location, verify `alias` trailing slashes, check whether the file actually exists on the host/container running Nginx, check worker read permissions, and check symlinks/mounts. A 404 can also happen if the redirect URI misses the location; do not conclude an auth failure solely from the final status code.

### Exercise 6 — Designing a Reporting System with SSE and Downloads

An app generates long-running reports and wants:

1. Clients to view progress every few seconds.
2. Once finished, authorized users to download a 2 GiB PDF.
3. PDF files live on a volume readable by Nginx.

**Suggested design:** Use an SSE endpoint with response streaming and `X-Accel-Buffering: no` (or disable `proxy_buffering` on the route), with heartbeats and proper timeouts. Once done, the client calls the download endpoint; the backend checks permission for that exact report ID and returns `X-Accel-Redirect` to an internal URI with `internal` and `alias`. Nginx serves the PDF so the app avoids streaming the whole file to the client. Never use `X-Accel-Redirect` as an auth substitute or `X-Accel-Buffering` to cap upload sizes.

## 13. Pre-Operation Verification Workflow

In an environment with Nginx access, inspect the binary, config, and live paths:

~~~bash
nginx -V 2>&1
sudo nginx -t
sudo nginx -T
~~~

`nginx -V` identifies version and compiled modules; `nginx -t` validates syntax and file-open conditions; `nginx -T` prints included config files. **A passing `nginx -t` does not prove the backend emits the right headers, private files exist, or download permissions are secure.**

`nginx -T` output can expose internal addresses or sensitive config data; keep it within authorized scope. Do not run test reloads or production config edits just to practice this lesson.

Practical verification list:

- **For streaming:** backend flushes data, `X-Accel-Buffering` is not unintentionally ignored, other proxies/filters do not buffer, caching is appropriate, and gaps between events stay below timeouts when needed.
- **For private downloads:** backend authenticates/authorizes, internal URIs are derived from controlled data, location has `internal`, `alias` points to the right folder with read permissions, direct access is blocked, and final responses and filenames are accurate.
- **For operations:** Nginx and backend logs share correlation IDs, app status vs. final status are distinguished, latency and Nginx resources are monitored, and secrets are kept out of logs.

## 14. Conclusion

The two headers have similar names yet solve two independent problems:

**`X-Accel-Buffering` is a signal about how to transfer the response body.** It lets the backend tell Nginx that a specific response must be forwarded incrementally, particularly helpful for SSE; it does not create a new request and does not control the request body direction.

**`X-Accel-Redirect` is an internal rerouting signal.** It lets the application make access decisions first and then hand off serving a file or resource through a protected location to Nginx; it is not an HTTP 302 and never replaces application-level authorization checks.

The shared principle is that **Nginx should only trust control response headers from properly designed and governed backends**. When buffering, internal redirects, resource permissions, and caching are clearly separated, a reverse proxy can both deliver data promptly and serve large files efficiently without weakening security boundaries.
