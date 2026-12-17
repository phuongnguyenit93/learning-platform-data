# Configuring `proxy_pass` to Forward Requests to an HTTP Application

## 1. Why Does Nginx Stand in Front of an HTTP Application?

In the **Reverse proxy** chapter of the **NETWORK_PROXY_NGINX** module, Nginx accepts a client connection and then sends an HTTP request to an application running behind it (**backend**). The backend can be a Node.js, Java, Go, Python, or PHP application via an HTTP server, or another web service. The client only needs to know the public address of Nginx; the backend can listen on an internal port and does not have to be exposed directly to the Internet.

The core directive is **`proxy_pass`**. It is placed in an appropriate context such as `location` to specify the upstream address receiving the request.

```text
Browser / curl
      |
      | HTTP / HTTPS to Nginx
      v
Nginx (web entry point)
  - listen / server_name / location
  - proxy_pass to backend
  - forward required headers
      |
      | HTTP to 127.0.0.1:3000
      v
HTTP Application
  - receive method, URI, body, and headers
  - generate HTTP response
      |
      v
Nginx forwards response back to client
```

**Lesson objectives:** Configure an Nginx `server` that forwards requests to an HTTP backend; verify method, path, query string, body, and headers; understand `proxy_pass` syntax with/without a URI; read logs and distinguish Nginx errors from errors returned by the backend.

The module roadmap after this lesson expands into virtual hosts, upstream and load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting in front of multiple backends. The current lesson focuses on **a single HTTP application**, building the foundation to understand those topics.

## 2. Distinguishing Web Server, Reverse Proxy, and Upstream

Nginx can generate responses itself with `return` or serve files with `root` and `try_files`. In the **reverse proxy** role, Nginx creates a new HTTP request on a server-side connection, sends it to the backend, reads the response, and forwards the result back to the client.

| Concept | Role in the Example |
| --- | --- |
| **Client** | `curl` or browser sending requests |
| **Nginx** | Listens on `127.0.0.1:18080` and forwards requests |
| **Backend** | HTTP application listening on `127.0.0.1:3000` |
| **`proxy_pass`** | Specifies the HTTP target to which Nginx sends requests |
| **`location`** | Selects the group of requests to proxy by URI |
| **Upstream** | A target server or group of backend servers referenced by Nginx |
| **Forwarded headers** | Provides the backend with client-side host, IP, and scheme information |

Whether the client sends POST, PUT, or GET, Nginx can forward the method and body to the backend. `proxy_pass` does not automatically turn every request into GET, nor does it mean Nginx will rewrite every URL. Actual behavior depends on `location`, `proxy_pass` syntax, rewrite rules, and additional directives.

To make the lab easy to reproduce, use two ports on the same machine: **18080** for Nginx and **3000** for the backend. The loopback address `127.0.0.1` is only reachable from that machine; this is a suitable choice for practice without exposing the service publicly.

## 3. Preparing an HTTP Application as the Backend

You can use any application that has an HTTP endpoint. To inspect requests without needing a framework, the following example uses Node.js and its built-in `http` module. If you do not use Node.js, you can replace it with a backend running on port 3000 supporting equivalent endpoints.

In the learner's own lab directory, create the file `app.js`:

```javascript
const http = require("http");

http.createServer((req, res) => {
  const chunks = [];

  req.on("data", (part) => chunks.push(part));
  req.on("end", () => {
    const reply = () => {
      const status = req.url.startsWith("/missing") ? 404 : 200;
      const result = {
        method: req.method,
        path: req.url,
        host: req.headers.host || null,
        xRealIp: req.headers["x-real-ip"] || null,
        xForwardedFor: req.headers["x-forwarded-for"] || null,
        xForwardedProto: req.headers["x-forwarded-proto"] || null,
        remoteAddress: req.socket.remoteAddress,
        body: Buffer.concat(chunks).toString("utf8")
      };

      res.writeHead(status, {
        "Content-Type": "application/json; charset=utf-8",
        "X-Backend-Instance": "app-3000"
      });
      res.end(JSON.stringify(result, null, 2));
    };

    // The /slow path waits 5 seconds to practice timeouts.
    if (req.url.startsWith("/slow")) {
      setTimeout(reply, 5000);
    } else {
      reply();
    }
  });
}).listen(3000, "127.0.0.1", () => {
  console.log("HTTP backend listening on 127.0.0.1:3000");
});
```

This is a **learning-only** application: it echoes request data and buffers the entire body into memory. Do not expose this prototype to a public environment or use it as a production backend.

Run it from a separate terminal window:

```bash
node app.js
```

In another terminal, test the backend **directly**, without going through Nginx:

```bash
curl --noproxy '*' -i 'http://127.0.0.1:3000/products?id=7'
```

You will see HTTP 200, the `X-Backend-Instance: app-3000` header, and JSON similar to:

```json
{
  "method": "GET",
  "path": "/products?id=7",
  "host": "127.0.0.1:3000",
  "xRealIp": null,
  "xForwardedFor": null,
  "xForwardedProto": null,
  "remoteAddress": "127.0.0.1",
  "body": ""
}
```

This output is the **baseline**. If the direct backend does not respond yet, resolve the backend issue before configuring the reverse proxy. The `curl --noproxy '*'` command forces curl to bypass proxies in environment variables to test loopback accurately.

## 4. Basic Nginx Configuration with `proxy_pass`

### 4.1. Locating Configuration Files

Before writing, inspect which files Nginx loads:

```bash
nginx -v
sudo nginx -T
```

On many distributions, `/etc/nginx/nginx.conf` contains `http { include /etc/nginx/conf.d/*.conf; }`, so files in `conf.d` **are already inside the `http` context**. Some systems use `sites-available` and `sites-enabled`. Confirm the actual path before creating configuration, and do not wrap an extra `http` block inside a file that is already included inside `http`.

### 4.2. Server Forwarding All Requests to the Backend

Assuming `/etc/nginx/conf.d/reverse-proxy-lab.conf` is included from `http`, configure:

```nginx
server {
    listen 127.0.0.1:18080 default_server;
    server_name proxy.lab.test;

    # Nginx endpoint, does not go to the backend.
    location = /nginx-health {
        default_type text/plain;
        return 200 "nginx ready\n";
    }

    # All remaining URIs are forwarded to the HTTP application.
    location / {
        proxy_pass http://127.0.0.1:3000;

        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Connection "";

        proxy_connect_timeout 3s;
        proxy_send_timeout 30s;
        proxy_read_timeout 30s;
    }
}
```

Explanation of each component:

- `listen 127.0.0.1:18080`: accepts IPv4 connections on loopback, port 18080. If another server is already listening on the same address/port, use a different lab port and adjust test commands accordingly.
- `default_server`: makes this server the default for that socket; allows testing by IP address even when Host does not match. In production with multiple virtual hosts, choose the default server according to your own policy.
- `server_name proxy.lab.test`: virtual host name used when the client requests this hostname.
- `location = /nginx-health`: checks Nginx itself; `=` means exact match.
- `location /`: general prefix, matching most remaining URIs.
- `proxy_pass http://127.0.0.1:3000;`: sends HTTP to the application; the upstream URL here **has no URI part** after host and port.
- `proxy_http_version 1.1`: uses HTTP/1.1 between Nginx and the backend, helping control connection handling and compatibility with HTTP/1.1 applications.
- `proxy_set_header`: explicitly creates/overrides headers sent to the backend; these are not headers Nginx always adds automatically with the same values if unconfigured.
- `proxy_connect_timeout`, `proxy_send_timeout`, `proxy_read_timeout`: limit waiting time at different stages when proxying.

The `proxy_pass` directive is usually placed in `location`; the example above creates a single HTTP reverse proxy. You do not need to define `upstream { ... }` to proxy a simple single backend, though it can be added later.

### 4.3. Validate and Reload Configuration

```bash
sudo nginx -t
sudo systemctl reload nginx
```

`nginx -t` must report valid configuration before reloading. If the machine does not use systemd, you can use `sudo nginx -s reload` when Nginx is running with matching pid/config. If Nginx is not running yet, start it with the distribution's service manager instead of reloading.

Verify Nginx is listening on the lab port:

```bash
sudo ss -lntp
```

Look for the Nginx process bound to `127.0.0.1:18080`. If not found, verify whether the configuration file is actually included and inspect startup logs.

## 5. Verifying the Path from Client to Backend

### 5.1. Endpoint Answered Directly by Nginx

```bash
curl --noproxy '*' -i \
  --resolve 'proxy.lab.test:18080:127.0.0.1' \
  'http://proxy.lab.test:18080/nginx-health'
```

The expected output is HTTP 200 and `nginx ready`. This endpoint **does not prove the backend is working** because it is returned directly by Nginx; it only confirms Nginx is receiving requests and selecting the right `server`/`location`.

### 5.2. Proxied Endpoint

```bash
curl --noproxy '*' -i \
  --resolve 'proxy.lab.test:18080:127.0.0.1' \
  'http://proxy.lab.test:18080/products?id=7'
```

The expected output is a response from the backend: containing the `X-Backend-Instance: app-3000` header and JSON with the key fields:

```json
{
  "method": "GET",
  "path": "/products?id=7",
  "host": "proxy.lab.test",
  "xRealIp": "127.0.0.1",
  "xForwardedFor": "127.0.0.1",
  "xForwardedProto": "http",
  "remoteAddress": "127.0.0.1",
  "body": ""
}
```

This is the typical lab output when there is no proxy in front of Nginx; `xForwardedFor` or `remoteAddress` values may differ in multi-hop infrastructure. The `host` field is set by Nginx from `$host`, so it does not necessarily match curl's original Host string (for URLs with port 18080, the incoming request Host to Nginx usually contains `:18080`).

Meaning of `--resolve`: curl connects to the specified IP while keeping `proxy.lab.test` in the URL to construct the appropriate Host. It does not change system DNS. This testing approach helps verify virtual hosts before public DNS is ready.

### 5.3. Testing POST and Request Body

```bash
curl --noproxy '*' -i \
  --resolve 'proxy.lab.test:18080:127.0.0.1' \
  -H 'Content-Type: application/json' \
  --data '{"sku":"A-01","qty":2}' \
  'http://proxy.lab.test:18080/orders'
```

In the backend JSON, verify:

- `method` is `POST` (curl defaults to POST when `--data` is used).
- `path` is `/orders`.
- `body` preserves the JSON data sent by the client.
- Forwarded fields reflect the Nginx-side hostname, IP, and scheme.

Nginx does not automatically validate business data merely because it acts as a reverse proxy. Token authentication, JSON validation, and resource authorization remain the responsibility of the backend or a separately configured protection layer.

### 5.4. Comparing the Two Call Paths

| Aspect | Direct Backend Call | Call Through Nginx |
| --- | --- | --- |
| URL | `http://127.0.0.1:3000/products?id=7` | `http://proxy.lab.test:18080/products?id=7` |
| First TCP target | Backend port 3000 | Nginx port 18080 |
| Path received by backend | `/products?id=7` | `/products?id=7` |
| Host received by backend | Usually `127.0.0.1:3000` | `proxy.lab.test` per `proxy_set_header` |
| Forwarded headers | None, unless sent by client | Present per Nginx configuration |
| Application content | Generated by application | Still generated by application and forwarded by Nginx |

If the response through Nginx lacks `X-Backend-Instance` or has the wrong JSON path, first check whether Nginx is selecting the right `server`/`location` and where `proxy_pass` points. HTTP 200 alone is not enough to prove the request reached the right backend.

## 6. `proxy_pass` Syntax and Trailing Slash in URL

This is the easiest part to get wrong when forwarding requests to an HTTP application. Consider a client sending:

```http
GET /api/users?active=1 HTTP/1.1
Host: proxy.lab.test
```

Compare three **mutually exclusive** configurations (do not place all three in the same location simultaneously):

**Case A — no URI after upstream:**

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000;
}
```

With this request, the backend receives `/api/users?active=1`. Nginx usually forwards the original request URI if the URI has not been changed by an internal rewrite.

**Case B — URI is `/`:**

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000/;
}
```

Nginx replaces the matched URI prefix `/api/` with `/`, so the backend receives `/users?active=1`.

**Case C — replacing `/api/` with `/v2/`:**

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000/v2/;
}
```

The backend receives `/v2/users?active=1`.

| `proxy_pass` in `location /api/` | Path received by backend (example) |
| --- | --- |
| `http://127.0.0.1:3000` | `/api/users?active=1` |
| `http://127.0.0.1:3000/` | `/users?active=1` |
| `http://127.0.0.1:3000/v2/` | `/v2/users?active=1` |

**Rule:** When `proxy_pass` includes a URI part, Nginx replaces the normalized URI segment matching the `location` prefix with the URI declared in `proxy_pass`. When `proxy_pass` has only the upstream address, Nginx processes the URI according to the no-URI rules; without a rewrite, the client path is normally preserved. For URIs with `%XX` encoding, repeated `/` characters, internal rewrites, or variables in `proxy_pass`, test separately because the normalized URI and original URI may differ.

**Case to watch out for:** With a prefix `location /api/` ending in `/` and containing `proxy_pass`, when a client requests `/api` exactly, Nginx may return 301 to normalize it to `/api/` under the special prefix-proxy rule. If the application needs to handle `/api` separately, define `location = /api` with explicit behavior.

### 6.1. `rewrite` Inside a Proxied Location

For example, to keep the public URL `/legacy/orders` while the backend receives `/v2/orders`:

```nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /v2/$1 break;
    proxy_pass http://127.0.0.1:3000;
}
```

The `break` flag keeps the current location and uses the rewritten URI for proxying. Do not arbitrarily change it to `last`: `last` searches for a `location` again using the new URI, which may prevent the current proxy configuration from remaining the handler.

In regex or named locations, Nginx cannot determine a URI prefix to replace as it does with prefix locations; per official guidance, use `proxy_pass` **without a URI part**, except in special cases explicitly documented. For foundational lessons, prefer prefix locations for predictable behavior.

## 7. Forwarding Headers: What Does the Backend Need to Know About the Client?

Proxying creates **a separate HTTP connection** from Nginx to the backend. The backend sees the connecting IP as Nginx, not necessarily the browser's IP. If the backend needs to construct URLs, log sources, evaluate the scheme, or check the hostname, it must receive that information intentionally.

Example directives:

```nginx
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header Connection "";
```

| Header | Example Content | Effect |
| --- | --- | --- |
| `Host` | `proxy.lab.test` | Backend knows which public hostname is being used |
| `X-Real-IP` | Peer IP seen by Nginx | Logging or referencing the upstream peer IP |
| `X-Forwarded-For` | List of hop IPs if present | Allows tracing the proxy chain under a trust policy |
| `X-Forwarded-Proto` | `http` or `https` at Nginx | Helps backend detect the scheme when Nginx terminates TLS |
| `Connection` (empty value) | Header not forwarded to upstream | Avoids passing unnecessary hop-by-hop headers in standard examples |

**Default `Host`:** If `proxy_set_header Host ...` is omitted, Nginx's default proxy configuration uses the upstream host/port (`$proxy_host`), which does not guarantee preserving the public hostname from the client. `$host` is usually the hostname determined by Nginx without a port; `$http_host` reflects the original Host header and may include a port. Choose based on backend requirements. If the application needs to validate a canonical hostname, you can set a fixed Host per virtual host and only accept valid domains at the edge.

**Trusting forwarded headers:** `X-Forwarded-For` can contain values injected by the client. `$proxy_add_x_forwarded_for` appends `$remote_addr` to the received chain, so the backend must only derive the true client IP using an algorithm that distinguishes trusted proxies. Never take the first element of the header and use it as authentication proof or security policy. When Nginx sits behind a CDN/load balancer, configure real-IP recognition based on a list of trusted proxies, such as a real IP mechanism suited to the infrastructure.

**Forwarding hop-by-hop headers:** Headers like `Connection` and `Upgrade` follow special rules. The lab configuration only serves regular HTTP; WebSocket requires dedicated handling for `Upgrade` and `Connection`, while gRPC uses another protocol and directive such as `grpc_pass`. Do not assume this HTTP template automatically supports every connection upgrade mechanism.

## 8. Timeouts, Body, Buffering, and Upstream Responses

### 8.1. Timeouts Are Not Maximum Request Durations

Inside the proxy location:

```nginx
proxy_connect_timeout 3s;
proxy_send_timeout 30s;
proxy_read_timeout 30s;
```

- **`proxy_connect_timeout`**: time Nginx waits to establish a connection to the upstream.
- **`proxy_send_timeout`**: timeout between successive write operations sending request data to the upstream; not a total request send time limit.
- **`proxy_read_timeout`**: timeout between successive read operations reading response data from the upstream; not the total duration of the entire response.

For example, the demo backend waits 5 seconds before starting to return `/slow`. If `proxy_read_timeout 2s` is set in the lab, the request through Nginx can terminate with **504 Gateway Timeout**. For real APIs, choose timeouts based on workload characteristics and monitor slow backends rather than raising timeouts arbitrarily.

### 8.2. Request Body and Upload Size

By default, Nginx may read and buffer the request body before forwarding it to the backend (`proxy_request_buffering on`). If the request body exceeds `client_max_body_size` in the effective configuration, Nginx may return **413 Content Too Large** before the backend ever receives the request. Do not confuse a 413 at Nginx with a body validation error from the application.

For large uploads or streamed requests, you can consider:

```nginx
client_max_body_size 20m;
proxy_request_buffering off;
```

These values are only examples for endpoints with clear requirements. Disabling request buffering may reduce Nginx's ability to receive the full body before proxying, changing request transmission and retry behavior. Test under realistic load before applying.

### 8.3. Response Buffering and Streaming Applications

`proxy_buffering` is usually enabled by default so Nginx reads response data from the upstream into buffers and sends it to the client. For Server-Sent Events (SSE), streaming, or applications requiring real-time push, you can configure:

```nginx
location /events/ {
    proxy_pass http://127.0.0.1:3000;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_buffering off;
    proxy_read_timeout 1h;
}
```

Ensure the backend sends data/heartbeats within the timeout interval and check other proxies in the chain. Avoid disabling buffering site-wide when only one endpoint requires streaming.

### 8.4. What Does Nginx Do When the Backend Returns an Error?

Under common default behavior, HTTP responses from the backend such as `404` or `500` are forwarded by Nginx to the client. **502 Bad Gateway** appears when Nginx does not receive a valid response from the upstream or cannot connect; **504 Gateway Timeout** is typically associated with waiting on the upstream past the timeout. The final error code also depends on directives such as `proxy_intercept_errors`, `error_page`, and environment behavior.

With the demo backend, a direct request to `/missing/item` returns `404`. When called via Nginx and receiving a corresponding `404`, this proves the error can originate from the backend rather than Nginx failing to find a `location`.

Nginx does not automatically follow every `Location` header returned by the backend. If the backend redirects to an internal URL such as `http://127.0.0.1:3000/login`, inspect `proxy_redirect` and how the backend generates absolute URLs to ensure the client receives an appropriate public URL.

## 9. From a Single Backend to Upstream and HTTPS

### 9.1. Replacing a Direct IP with an Upstream Name

As configurations grow, an upstream group can be defined in the **`http` context**, not inside `server`:

```nginx
upstream app_http {
    server 127.0.0.1:3000;
}

server {
    listen 127.0.0.1:18081;
    server_name upstream.lab.test;

    location / {
        proxy_pass http://app_http;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

This is an **alternative** example to the port 18080 lab, using port 18081 to avoid duplicate declarations. A single server inside `upstream` is simply a named backend; it does not yet create load balancing. When multiple instances exist, the upstream group can distribute requests and apply appropriate error-handling policies.

### 9.2. Nginx Terminating TLS and Proxying HTTP to the Backend

When publishing an application, clients typically connect via HTTPS to Nginx, while Nginx proxies HTTP to the backend over a controlled internal network:

```text
Client -- HTTPS/TLS --> Nginx -- HTTP --> Backend
         :443                      127.0.0.1:3000
```

The following template applies **only when suitable certificates/keys exist** and port 443 is ready:

```nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /path/to/fullchain.pem;
    ssl_certificate_key /path/to/privatekey.pem;

    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Replace certificate paths with actual files and verify the chain, hostname, and expiration before deployment. With HTTPS connections to Nginx, `$scheme` is usually `https`, so the backend knows the scheme the client used at the point where Nginx accepted the connection. If Nginx sits behind another proxy that already terminated TLS, `$scheme` may be `http`; design a trusted header chain rather than guessing.

If Nginx and the backend reside on **two machines not in the same trust zone**, HTTP between them can expose data on the network. Consider TLS to the upstream and verifying the backend certificate; using `proxy_pass https://...` requires configuring proper upstream TLS verification rather than assuming changing `http` to `https` alone is enough.

## 10. Observing Requests, Upstream, and Latency

Before adding custom logs, inspect the currently configured access/error logs with `sudo nginx -T` and check existing logs. To track upstream behavior, define `log_format` in the `http` context:

```nginx
log_format proxy_lab
    'remote=$remote_addr host=$host method=$request_method '
    'uri=$uri status=$status upstream=$upstream_addr '
    'upstream_status=$upstream_status '
    'request_time=$request_time '
    'upstream_time=$upstream_response_time';
```

Then in the lab server:

```nginx
access_log /var/log/nginx/proxy-lab-access.log proxy_lab;
```

Explanation:

- `$status`: final response code returned to the client.
- `$upstream_status`: response code received from upstream if any; may contain multiple values when multiple upstream attempts occur.
- `$upstream_addr`: upstream address Nginx attempted to reach.
- `$request_time`: request processing duration at Nginx.
- `$upstream_response_time`: time to receive response from upstream as measured by Nginx.

For the `/nginx-health` endpoint answered directly by Nginx, upstream variables may be empty or `-`. For requests going through `proxy_pass`, they reveal which backend was called and whether the upstream responded.

Do not log full `Authorization` headers, cookies, or request bodies solely for debugging; URLs/query strings can also occasionally contain sensitive information. If a cross-tier request ID is needed, design and verify consistent ID generation/forwarding between Nginx and the application.

Practical commands:

```bash
sudo nginx -t
sudo nginx -T
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/nginx/access.log
```

Log paths depend on distribution, configuration, or container setup. `nginx -T` can print sensitive information from configuration, so review it before sharing.

## 11. Troubleshooting Along the Request Path

When `curl` through Nginx does not behave as expected, break the path down into **client → Nginx → backend → response**. Compare a direct request to the backend against a proxied request to isolate the issue.

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| `Connection refused` on Nginx port | Nginx not running, not listening on socket, or config not loaded | `systemctl status nginx`, `ss -lntp`, `nginx -t` |
| Default page returned instead of JSON | Wrong `Host`, `listen`, or `location`; lab file not included | Use `curl --resolve ... -v` and `nginx -T` |
| HTTP 502 | Backend stopped, wrong IP/port, upstream connection refused, invalid HTTP from upstream | Direct `curl` to backend, Nginx error log, `ss -lntp` |
| HTTP 504 | Upstream did not respond in time | Check `proxy_read_timeout`, timing logs, and backend latency |
| HTTP 404 | Backend returns 404 or request did not reach the intended Nginx handler | Compare direct and proxied responses, check URI |
| HTTP 413 | Request body exceeds configured limit at Nginx | Check `client_max_body_size` and logs |
| 403 | Nginx access policy, file permissions, or application denial | Distinguish error source using logs and headers/backend |
| Backend sees wrong path | Trailing `/` on `proxy_pass`, `location` prefix, `rewrite` | Compare backend JSON `path` |
| Backend sees wrong Host/scheme | Missing forwarded headers or an upstream proxy in front | Check echoed headers, SNI/TLS, and proxy chain |
| WebSocket/SSE disconnects early | Upgrade headers, buffering, or timeout unsuitable | Check dedicated streaming/upgrade configuration |
| File upload failures | Large body, buffering, timeout, unsupported by backend | Check 413/4xx/5xx status, logs, and actual size |

**Four-step procedure:**

1. **Verify the backend first:** `curl -i http://127.0.0.1:3000/products?id=7`. If this fails, fix the backend or port.
2. **Verify Nginx accepts requests:** call `/nginx-health` on port 18080. If it fails, check the server block and socket.
3. **Verify proxying:** call `/products?id=7` via `--resolve`, inspect `X-Backend-Instance` header and JSON `path`/`host`.
4. **Read Nginx logs:** if encountering 502/504, correlate timestamps, upstream address, and messages in the error log.

### 11.1. Reproducing a 502 Error in the Lab

While the backend is running and the proxy configuration is valid, stop the Node process with Ctrl+C and call again:

```bash
curl --noproxy '*' -i \
  --resolve 'proxy.lab.test:18080:127.0.0.1' \
  'http://proxy.lab.test:18080/products'
```

Nginx usually returns **502 Bad Gateway** because it cannot connect to `127.0.0.1:3000`. In the error log on Linux, you may see an entry equivalent to `connect() failed (111: Connection refused) while connecting to upstream`. Restart the backend to restore the lab.

### 11.2. Reproducing a 504 Error in the Lab

The demo backend waits 5 seconds when the path starts with `/slow`. In the **lab proxy location**, change `proxy_read_timeout 30s;` to `proxy_read_timeout 2s;`, run `nginx -t` and reload, then call:

```bash
curl --noproxy '*' -i \
  --resolve 'proxy.lab.test:18080:127.0.0.1' \
  'http://proxy.lab.test:18080/slow'
```

Nginx may return HTTP **504 Gateway Timeout**, with a timeout message while reading response headers from the upstream in the log. After testing, restore the 30-second timeout and validate/reload again. Never use infinite timeouts to mask a slow backend.

## 12. Comprehensive Practice Exercises

In the lab environment, complete the following tasks and record **commands executed + responses + explanations**, rather than only taking screenshots of a default page.

### Exercise 1 — Proxy an HTTP Backend

Start the application on `127.0.0.1:3000` and configure Nginx on `127.0.0.1:18080`. Call `/nginx-health` and `/products?id=7`. Explain why the first endpoint is returned by Nginx while the second is returned by the backend.

### Exercise 2 — Headers and Methods

Send GET and POST requests with a JSON body and inspect `method`, `path`, `host`, `xForwardedFor`, and `xForwardedProto` at the backend. State which TCP IP the backend sees and which header carries the client IP. Describe why IP headers from a client are not inherently trustworthy.

### Exercise 3 — Replacing the URI Prefix

In **separate test runs**, use each of the three forms in turn:

```nginx
proxy_pass http://127.0.0.1:3000;
proxy_pass http://127.0.0.1:3000/;
proxy_pass http://127.0.0.1:3000/v2/;
```

Place each form inside `location /api/`, reload, and call `/api/users?active=1`. Record the `path` actually received by the backend; explain the impact of the URI in `proxy_pass`. Do not put all three `proxy_pass` directives in the same location at the same time.

### Exercise 4 — Backend Error and Slow Backend

Use `/missing/item` to observe a 404 actively returned by the backend. Next, stop the backend to observe 502; finally test `/slow` with `proxy_read_timeout 2s` to observe 504. Combine HTTP status, error log, and process state to distinguish the root causes.

### Exercise 5 — Upgrading to HTTPS

In an environment with a valid certificate, configure Nginx to accept HTTPS and continue proxying HTTP to the internal backend. Verify the backend sees `X-Forwarded-Proto: https`; explain when the Nginx → backend connection should also be encrypted and why simply changing `proxy_pass` to `https` does not guarantee upstream certificate verification.

### Acceptance Criteria

- The backend responds successfully when called directly and when called through Nginx.
- The Nginx configuration passes `nginx -t` and actually listens on the declared socket after reload.
- GET, POST, query string, and request body arrive at the backend with accurate values.
- Can explain the effect of the trailing `/` in `proxy_pass`.
- Deliberately configures Host and forwarded headers, recognizing trust limitations of `X-Forwarded-For`.
- Distinguishes backend 404 responses from 502/504 errors caused by proxy-path failures.
- Provides logs, status codes, headers, and response bodies as diagnostic evidence.
- Can explain the next steps for using `upstream`, load balancing, and TLS/HTTPS.

## 13. References

- [NGINX: ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) — `proxy_pass`, `proxy_set_header`, timeouts, buffering, and URI handling.
- [NGINX: ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html) — `listen`, `location`, `client_max_body_size`, and logging.
- [NGINX: ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html) — backend groups and upstream policies.
- [NGINX: How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html) — virtual host and location selection.
- [curl manual](https://curl.se/docs/manpage.html) — `-i`, `-v`, `--data`, `--resolve` for testing requests and responses.
