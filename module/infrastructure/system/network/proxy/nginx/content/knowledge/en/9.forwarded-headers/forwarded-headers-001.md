# Hop-by-Hop Headers and End-to-End Headers in a Proxy Chain

## 1. Objectives and Use Cases

A request to an application can pass through a browser, CDN, load balancer, Nginx reverse proxy, and backend:

```text
Client ──HTTPS──> CDN/Load balancer ──HTTP(S)──> Nginx ──HTTP──> Backend
                Hop 1                    Hop 2          Hop 3
```

Each connection between two adjacent nodes is a **hop**. HTTP headers are not uniform in scope: some fields are only used to control the current hop, some carry meaning across proxies to the endpoint, and some describe the history of traversed hops. Without distinguishing between them, a configuration can send incorrect connection headers, lose the original Host, report HTTPS inaccurately, construct spoofable IP chains, or cause errors when upgrading to WebSocket.

This lesson belongs to the **Headers and Original IP** chapter of the `NETWORK_PROXY_NGINX` module, which covers practicing Nginx as a web server/reverse proxy with virtual hosts, `location`, `upstream`, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, logging, and backend diagnostics.

**Learning objectives**

1. Distinguish **hop-by-hop** headers from **end-to-end** headers, including arbitrary header names specified in `Connection`.
2. Explain why an HTTP proxy must process per-hop headers and construct a new message for the next hop.
3. Understand the meaning of `Host`, `Authorization`, `X-Forwarded-For`, `X-Forwarded-Proto`, `Forwarded`, and `Via`.
4. Design trust boundaries for IP/protocol information when Nginx sits behind one or more proxies.
5. Check the differences between HTTP/1.1, HTTP/2, WebSocket, and HTTPS.
6. Use `curl`, Nginx logs, and a header-echoing backend to verify actual data.

## 2. What Is a Hop-by-Hop Header?

**Hop-by-hop** headers are meaningful only for the connection between **two adjacent HTTP nodes**. When a request passes through a proxy, the proxy receives a message, processes it, or constructs a new message for the next hop. It must not blindly copy old hop-control options to the new hop.

For example:

```text
Client ───────> Proxy A ───────> Proxy B ───────> App
Connection A    Connection B    Connection C

Proxy A's keep-alive policy does not have to match B or C.
```

If the client sends `Connection: close`, this request applies to the **client–Proxy A** connection and does not force Proxy A to close all connections to Proxy B. A proxy can manage its upstream socket pool independently of client sockets.

In HTTP/1.1, the `Connection` header contains **connection options**. A proxy must treat the `Connection` field and the field names listed within it as data intended only for the current hop.

For example:

```http
GET /api/orders HTTP/1.1
Host: shop.example.test
Connection: keep-alive, X-Debug-Hop
X-Debug-Hop: only-for-this-link
Accept: application/json

```

In this request:

- `Connection` is a header controlling the current hop.
- `X-Debug-Hop` also has hop-by-hop scope because it is **listed in `Connection`**, even though its name is not a familiar connection header.
- `Accept` typically carries end-to-end semantics and can be forwarded to the application.
- An HTTP-compliant proxy must remove/process fields marked as connection-specific before constructing the message on the next hop.

### Connection-related headers

| Header | Meaning | Notes |
|---|---|---|
| `Connection` | Lists connection options | Field names in the list apply only to the current hop |
| `Keep-Alive` | Historical options related to maintaining connections | Not an agreement applying across the entire chain |
| `Upgrade` | Requests a protocol switch on the current connection | Important for HTTP/1.1 WebSocket |
| `TE` | Capabilities related to transfer coding/trailers | HTTP/2 only allows `TE: trailers` |
| `Transfer-Encoding` | Body framing method on an HTTP/1.1 hop | Not synonymous with `Content-Encoding` |
| `Trailer` | Information about trailer fields | Has its own semantics and must be handled per protocol |
| `Proxy-Connection` | Non-standard header historically used by some proxies | Should not be relied upon |
| Field listed in `Connection` | For example `X-Debug-Hop` | Becomes hop-specific for the message in question |

Fields such as `Proxy-Authorization` and `Proxy-Authenticate` relate to **proxy authentication**, not equivalent to `Authorization` meant for the origin server. Credentials for one proxy must not be arbitrarily forwarded to another proxy or the backend. A condensed hop-by-hop table in older documentation may place those fields together, but their meaning and authentication boundaries must be understood properly.

### Persistent connections are not a cross-proxy commitment

HTTP/1.1 generally allows persistent connections when there is no condition requiring closure. The `Connection: keep-alive` field is a connection control signal, not a request for the application to store session state. An Nginx reverse proxy can accept client keepalive, close upstream after each request, or maintain upstream keepalive according to its own configuration.

## 3. What Is an End-to-End Header?

**End-to-end headers** describe the request, response, or content meaningful to the client and the origin server, or to components handling application semantics. For example:

| Header | Meaning |
|---|---|
| `Accept`, `Accept-Language` | Formats/languages preferred by the client |
| `Authorization` | Authentication credentials for the target service |
| `Content-Type` | Media type of the body |
| `Content-Encoding` | Content representation, e.g. gzip |
| `Cache-Control` | Caching policy |
| `ETag`, `If-None-Match` | Validator and conditional requests |
| `Cookie`, `Set-Cookie` | Application state data per cookie policy |
| `traceparent`, `X-Request-ID` | Tracing metadata across components |

**End-to-end does not mean every proxy must preserve it byte-for-byte.** A proxy may add, remove, or modify headers when there is a legitimate protocol or policy reason, such as handling `Host`, re-compressing the body, managing cache, or preventing tokens from being sent to services that do not need them.

Distinguish two similar-looking headers:

- `Transfer-Encoding: chunked` describes **framing on an HTTP/1.1 hop**. A proxy can decode chunked transfer and re-frame the response according to the protocol on the next hop.
- `Content-Encoding: gzip` describes **content representation**. If a proxy decompresses it, it must update the data and related metadata; it cannot arbitrarily drop `Content-Encoding` while leaving the body compressed.

An application header may be considered end-to-end yet **untrusted**. For example, a client-sent `X-Request-ID` might be overly long, contain invalid characters, or collide with internal IDs. Using client-supplied IDs requires validation and length/limit policies.

## 4. Quick Comparison Table and Response Flow

| Criterion | Hop-by-hop | End-to-end |
|---|---|---|
| Scope | One HTTP link between two adjacent nodes | Request/response semantics for sender and recipient |
| Passing through a proxy | Must be handled per the old and new hop protocols | Can be forwarded, though each proxy may apply policy |
| Typical fields | `Connection`, `Upgrade`, `Keep-Alive` | `Content-Type`, `Accept`, `Authorization` |
| Common errors | Copying HTTP/1.1 parameters into HTTP/2, keeping Upgrade header on the wrong hop | Losing Host, leaking tokens, mismatched content metadata |
| Related Nginx directives | `proxy_http_version`, `proxy_set_header Connection` | `proxy_set_header Host`, forwarding/normalizing application headers |

The rule operates in both request and response directions:

```text
Request:  Client -> Edge -> Nginx -> Backend
Response: Client <- Edge <- Nginx <- Backend

In each direction, each proxy processes connection information for its adjacent hop.
```

The backend can send a chunked response to Nginx while Nginx returns a different framing to the client; that does not by itself alter the JSON or HTML content the application intends to transmit.

## 5. Host: An Application Header That Proxies May Actively Change

Suppose the client sends:

```http
GET /orders HTTP/1.1
Host: shop.example.test

```

Nginx forwards the request to internal backend `127.0.0.1:9000`. If the backend uses virtual hosts or needs the public domain to construct absolute URLs, set the appropriate upstream Host:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;
    proxy_set_header Host $host;
}
```

In the Nginx HTTP proxy module, by default the upstream Host is derived from `$proxy_host` if not reconfigured; you should not assume the client Host header is preserved automatically.

Distinguish:

- `$host`: the host name Nginx determines from the request according to its rules, usually without a port and with fallbacks.
- `$http_host`: the received Host header value; may include a port and is client-controlled.
- `$proxy_host`: the hostname/port used in the proxy upstream address.

Choosing `Host $host`, a fixed Host, or an internal hostname is a system decision. You must validate against an allowlist of permitted hostnames; never use an arbitrary client-supplied Host to generate redirects, select backends, or make authorization decisions.

```text
Client Host: shop.example.test
Nginx proxy_pass: http://127.0.0.1:9000

proxy_set_header Host $host;
=> Backend usually receives Host: shop.example.test

If using proxy_pass default Host:
=> Backend may receive Host: 127.0.0.1:9000
```

## 6. Forwarded and X-Forwarded-* Are Not Automatically Hop-by-Hop

A group of headers containing “Forwarded” or carrying proxy meaning are used to **describe the history or context** of a request across proxies. They are **not** connection-control headers as defined by `Connection`.

| Header | Common meaning | Notes |
|---|---|---|
| `Forwarded` | Standardizes `for`, `by`, `host`, `proto` parameters | RFC 7239; Nginx does not build it completely by default in all setups |
| `X-Forwarded-For` | List of addresses across the proxy chain | Trustworthy only when you know where it was created and how values are appended |
| `X-Real-IP` | A single IP declared by a proxy | No universal multi-proxy chaining rule |
| `X-Forwarded-Proto` | Protocol declared by a proxy | May differ from `$scheme` on the current hop |
| `X-Forwarded-Host` | Host before one or more proxy layers | Only trust from an authenticated/trusted proxy |
| `X-Forwarded-Port` | Port declared by a proxy | Frameworks may interpret it differently |
| `Via` | Information about participating intermediaries | Standard HTTP field, distinct from X-Forwarded-For |

Example of a standardized header:

```http
Forwarded: for=198.51.100.27;proto=https;host=shop.example.test
```

With multiple proxies, `Forwarded` has element-appending syntax and quoting rules, especially for IPv6. The header carries no built-in cryptographic signature; any client can attempt to send a forged string if the edge does not filter it.

**Key distinction:** a header **describing previous hops** can be transmitted across multiple proxies. It is not hop-by-hop simply because its name or content refers to proxies.

## 7. The X-Forwarded-For Chain and Original IP

Suppose:

```text
Client 198.51.100.27
      │
      ▼
Edge proxy 203.0.113.10
      │ X-Forwarded-For: 198.51.100.27
      ▼
Internal Nginx 10.0.0.20
      │ X-Forwarded-For: 198.51.100.27, 203.0.113.10
      ▼
Backend
```

These IPs are documentation example ranges. By common convention, a proxy appends the peer IP it observes to the **right** side of the XFF list.

However, a client can directly send:

```http
X-Forwarded-For: 10.0.0.5
```

If the edge only appends addresses without checking/sanitizing, the backend might see:

```text
X-Forwarded-For: 10.0.0.5, 198.51.100.27, 203.0.113.10
```

`10.0.0.5` could be completely forged. A backend that takes the **leftmost element** and treats it as a trusted internal IP for granting access faces serious risk.

**Trust boundaries must be explicitly designed:**

1. Identify the first public proxy controlled by the organization.
2. Decide whether the edge **overwrites** or only accepts forwarded headers from a trusted upstream such as a CDN.
3. Only accept IP/protocol values provided by trusted proxies; do not take direct client claims as proof.
4. Block paths that bypass the edge to reach internal proxies or backends directly.
5. Configure the backend framework/Real IP based on real proxy addresses and test header spoofing.

A header with a “trusted”-sounding name does not make an IP trustworthy. Trust comes from the **actual peer, network path, and policy** of the proxy chain.


## 8. Nginx as Public Edge: Recreating Forwarded Headers

Suppose Nginx receives connections **directly** from browsers and proxies to an application at `127.0.0.1:9000`. If you do not trust any client-sent XFF headers, the edge should **overwrite** these fields with data observed by the edge itself.

```nginx
server {
    listen 80;
    server_name app.example.test;

    location / {
        proxy_pass http://127.0.0.1:9000;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Host $host;
    }
}
```

Explanation:

- `$remote_addr` is the peer IP Nginx sees on the incoming connection. In a **direct client → Nginx** model, that is typically the client IP.
- `X-Forwarded-For $remote_addr` **re-initializes** the IP list and discards client-supplied XFF claims.
- `X-Real-IP $remote_addr` passes a single address per edge policy.
- `X-Forwarded-Proto $scheme` declares `http`/`https` on the incoming hop to the edge.
- `Host $host` passes the hostname Nginx determined per HTTP rules; add valid-hostname checks as required by the system.

If there is a CDN or load balancer **in front of Nginx**, `$remote_addr` at Nginx will normally be the CDN/LB IP. In that case, the sample config will not automatically reveal the original client IP: you need a mechanism to extract the IP from a **trusted upstream** matching the real topology.

### A difference with proxy_add_x_forwarded_for

```nginx
# Recreate at an edge receiving clients directly:
proxy_set_header X-Forwarded-For $remote_addr;

# Append to incoming XFF sent with the request:
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
```

`$proxy_add_x_forwarded_for` normally builds the string from the existing `$http_x_forwarded_for` (if present), then appends `$remote_addr`. At a public edge **without input sanitization**, this formula can retain a forged client-supplied IP at the front of the list. Therefore, do not mechanically apply the same formula at every proxy layer.

### TLS at the edge

If Nginx terminates HTTPS directly:

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:9000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

The certificate files are examples; they must exist, be valid, and be managed securely. With this configuration, the **client → Nginx** hop uses HTTPS, while the **Nginx → backend** hop uses HTTP because `proxy_pass` uses `http://...`. These are two independent links requiring appropriate internal network protection policies.

## 9. Nginx as Middle Proxy: Accepting Verified Information

Suppose a trusted edge proxy has stripped client-sent XFF/XFP and set:

```http
X-Forwarded-For: 198.51.100.27
X-Forwarded-Proto: https

```

An **internal** Nginx instance, reachable only by the edge and without Real IP enabled, can use:

```nginx
location / {
    proxy_pass http://127.0.0.1:9000;
    proxy_set_header Host $host;

    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
}
```

Here:

- `$proxy_add_x_forwarded_for` appends the peer IP the middle proxy sees to the XFF chain **already sanitized by the edge**.
- `$http_x_forwarded_proto` preserves the protocol recorded by the **verified edge**.
- Do not overwrite with the middle proxy's `$scheme`: the middle proxy might receive HTTP from the edge even when the external client used HTTPS.

If the edge has address `203.0.113.10`, the application typically receives:

```text
X-Forwarded-For: 198.51.100.27, 203.0.113.10
X-Forwarded-Proto: https
```

**Mandatory condition for this pattern to be meaningful:** clients must be prevented from calling the middle Nginx/backend directly, and incoming headers must **only come from the trusted edge**. If the internal proxy is publicly exposed, clients can send direct requests with forged headers and bypass all edge controls.

### Avoiding duplicate IPs when Real IP is enabled

If the middle proxy uses the Real IP module to replace `$remote_addr` from the edge IP to the original client IP, and then calls `$proxy_add_x_forwarded_for`, the appended portion may be the **replaced IP**. The resulting XFF may contain duplicate IPs rather than accurately representing the peer path.

When full history must be preserved, distinguish:

- The **original actual peer** IP when the middle proxy receives the request.
- The **restored logical client** IP after Real IP.
- The **verified XFF** value received by the middle proxy.
- The header string the **middle proxy sends to the backend**.

No single append directive is universally right for every combination of Real IP and multiple proxies.

## 10. Real IP Module: Restoring Client Addresses in a Controlled Way

Nginx provides `ngx_http_realip_module` to replace the IP used as the client address with information provided by a **trusted proxy**, when the Nginx build includes this module.

For example, an internal Nginx trusting only the edge at `10.0.0.10`:

```nginx
# In an allowed http or server context:
set_real_ip_from 10.0.0.10;
real_ip_header X-Forwarded-For;
real_ip_recursive on;
```

Meaning:

| Directive/variable | Purpose |
|---|---|
| `set_real_ip_from 10.0.0.10;` | Only peers in the trusted set are permitted to supply replacement addresses |
| `real_ip_header X-Forwarded-For;` | Specifies the input field that Real IP reads |
| `real_ip_recursive on;` | Walks the trusted proxy chain per the module's mechanism to find the nearest untrusted client address from the right |
| `$remote_addr` | After processing, may contain the replaced logical client IP |
| `$realip_remote_addr` | Reports the original peer address before replacement, when the module performed Real IP |

Example of a log format placed in the `http` context:

```nginx
log_format ip_trace
    'peer=$realip_remote_addr client=$remote_addr '
    'xff="$http_x_forwarded_for" status=$status';
```

The core requirement is that the `set_real_ip_from` list must be **accurate and maintained against the real topology**. Never arbitrarily configure `set_real_ip_from 0.0.0.0/0;` because trusting every peer lets self-declared client IPs affect logs, IP-based `limit_req`/`limit_conn`, `allow`/`deny`, or backend policies.

When Nginx sits behind a CDN, use the CDN's official IP list and block direct access to the origin outside the allowed path. XFF headers may only be trusted from sources crossing an appropriate network/trust boundary.

## 11. Original HTTP/HTTPS and Hops After TLS Termination

Consider the chain:

```text
Browser --HTTPS:443--> CDN --HTTP:80--> Nginx --HTTP:9000--> App
                           │               │
                           │               └── $scheme may be http
                           └── External TLS has already terminated
```

If the middle Nginx sets `X-Forwarded-Proto $scheme`, the backend receives `http` because the middle proxy sees an HTTP request. As a result, the backend may generate wrong redirects, HTTPS redirect loops, or unexpected URL/cookie handling if the framework trusts this header.

Appropriate implementation:

1. Identify **which hop terminates the client's original TLS**.
2. Allow that trusted hop to generate headers reflecting the external protocol.
3. Subsequent hops only receive and pass through the verified value, preventing clients from sending requests directly to internal proxies.
4. The backend only trusts forwarded headers from permitted proxies; frameworks usually have dedicated settings for trusted proxies and allowed hosts.

Example of a **protected middle proxy receiving headers only from a trusted edge**:

```nginx
proxy_set_header Host $host;
proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
proxy_set_header X-Forwarded-Host $host;
```

Do not interpret `X-Forwarded-Proto: https` sent directly by a public client as proof of TLS. `Forwarded: proto=https` shares the same trust-source issue if the client controls the string.

## 12. How Do HTTP/1.1, HTTP/2, and gRPC Differ?

HTTP/1.1 uses `Connection` to declare connection options, whereas HTTP/2 has its own framing and multiplexing. Therefore:

- HTTP/2 **forbids** HTTP/1.1-style connection-specific headers such as `Connection`, `Keep-Alive`, and `Upgrade`.
- `Transfer-Encoding` must not be used to frame HTTP/2 DATA frames.
- `TE` is only permitted with the value `trailers` under HTTP/2 rules.
- HTTP/2 expresses requests using pseudo-headers such as `:method`, `:scheme`, `:authority`, and `:path`.

Nginx can receive HTTPS + HTTP/2 from clients while speaking HTTP/1.1 to the backend. It must handle each hop according to its protocol version and cannot copy connection-specific headers verbatim from HTTP/1.1 to HTTP/2.

**gRPC** typically uses HTTP/2; with Nginx, proxying gRPC uses `grpc_pass` and its corresponding directives. Do not blindly apply HTTP/1.1 `proxy_set_header Connection` configurations to all other protocols.

### WebSocket: Upgrade must be configured on the upstream hop

HTTP/1.1 connection-upgrade style WebSocket has an initial request like:

```http
GET /ws/chat HTTP/1.1
Host: app.example.test
Connection: Upgrade
Upgrade: websocket

```

`Connection` and `Upgrade` are hop-specific. Nginx does not by default forward the Upgrade header as end-to-end data. When you want the backend to upgrade the connection, you must generate the appropriate headers on the **Nginx → backend hop**:

```nginx
# In http:
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

# In server:
location /ws/ {
    proxy_pass http://127.0.0.1:9000;
    proxy_http_version 1.1;

    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;

    proxy_set_header Host $host;
    proxy_read_timeout 1h;
}
```

The backend must support WebSocket and return `101 Switching Protocols` to complete the Upgrade handshake. `proxy_read_timeout` is the read timeout between successive data reads, not a guarantee that a connection stays alive for exactly one hour.

WebSocket over HTTP/2 uses a different mechanism than HTTP/1.1 `Connection: Upgrade`. Do not mechanically copy the above example onto an HTTP/2 hop.

## 13. Lab: Three Nginx Layers to Inspect Headers Directly

You can use **one Nginx process with three server blocks** to simulate edge, middle, and backend on different ports:

```text
curl -> Edge :18080 -> Middle :18081 -> Echo backend :19000
```

The goal is to verify for yourself that spoofed client headers are overwritten by the edge, the middle proxy can append to the IP chain from the edge, and `Connection` is set independently on each hop.

Place the following blocks in Nginx's `http` context. For example, on Linux, `/etc/nginx/conf.d/*.conf` files are typically already included inside `http`. Do not nest a new `http` block inside a file already included at that level.

```nginx
# Backend echoing a few non-sensitive headers.
server {
    listen 127.0.0.1:19000;
    server_name backend.test;
    default_type text/plain;

    location / {
        return 200 "host=$host\npeer=$remote_addr\nxff=$http_x_forwarded_for\nxreal=$http_x_real_ip\nxfp=$http_x_forwarded_proto\nconnection=$http_connection\n";
    }
}

# Middle: reachable only over loopback in the lab.
server {
    listen 127.0.0.1:18081;
    server_name middle.test;

    location / {
        proxy_pass http://127.0.0.1:19000;
        proxy_set_header Host $host;

        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Real-IP $http_x_real_ip;
        proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
        proxy_set_header Connection close;
    }
}

# Edge: always overwrites XFF and XFP from the client.
server {
    listen 127.0.0.1:18080;
    server_name public.test;

    location / {
        proxy_pass http://127.0.0.1:18081;
        proxy_set_header Host $host;

        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Connection close;
    }
}
```

Because it runs on loopback, `$remote_addr` at every hop may be `127.0.0.1`. This test targets **how the configuration behaves**, not measuring real Internet IPs. Having middle/backend bind only to loopback also illustrates why bypass paths around the edge should not be opened arbitrarily.

### Check configuration and ports

```bash
sudo nginx -t
sudo nginx -s reload
sudo ss -ltnp | grep -E ':18080|:18081|:19000'
```

Only reload if `nginx -t` succeeds. If these ports are already occupied, pick other ports and update both `listen` and `proxy_pass` accordingly.

### Send a normal request

```bash
curl -i -H 'Host: public.test' \
  'http://127.0.0.1:18080/demo'
```

The backend will print the host, peer IP, XFF, X-Real-IP, XFP, and Connection it received. In a loopback HTTP-only lab, `xfp=http` is the normal result.

### Test XFF/XFP spoofing

```bash
curl -i -H 'Host: public.test' \
  -H 'X-Forwarded-For: 10.10.10.10' \
  -H 'X-Forwarded-Proto: https' \
  'http://127.0.0.1:18080/demo'
```

With the sample configuration, the backend **should not receive the forged `10.10.10.10` address in the XFF chain** merely because the client sent it. `xfp` must also still reflect the protocol observed by the edge: `http` in this lab.

If results differ from expected, confirm the request actually traversed edge `:18080` and did not call middle/backend directly. This experiment demonstrates why a policy of **recreating headers at the entry point** is critical for original IP and protocol integrity.

## 14. Logging to Track Headers Across Layers

When diagnosing issues, log purposefully rather than dumping all request headers to disk. Headers may contain tokens, cookies, session IDs, or sensitive data.

Example format placed in `http`:

```nginx
log_format proxy_headers
    'remote=$remote_addr realip_peer=$realip_remote_addr '
    'host="$host" scheme="$scheme" '
    'xff="$http_x_forwarded_for" xfp="$http_x_forwarded_proto" '
    'request="$request" status=$status '
    'upstream="$upstream_addr" upstream_status="$upstream_status"';
```

Attach to the appropriate `server`:

```nginx
access_log /var/log/nginx/proxy_headers.log proxy_headers;
```

Distinguish:

- `$remote_addr` may be the IP replaced by Real IP.
- `$realip_remote_addr` is useful when you need to see the peer before replacement.
- `$http_x_forwarded_for` and `$http_x_forwarded_proto` are the **headers received by the current hop**, not necessarily the values Nginx will send upstream after `proxy_set_header`.
- `$upstream_addr` indicates which backend was contacted.
- `$status` and `$upstream_status` help distinguish proxy response errors from upstream errors.

Actual log paths depend on the installation and write permissions. If you want to know the **final values received by the application**, the most reliable method is logging or echoing right at the backend in a test environment.

### Quick diagnostic table

| Symptom | Cause to check | Verification |
|---|---|---|
| Backend only sees Nginx IP | Forwarded headers not sent or app does not trust proxy | Check headers arriving at backend and framework trusted proxies |
| XFF starts with an unfamiliar internal IP | Edge kept forged client header, backend picked wrong element | Send spoofed XFF request to test |
| XFF contains duplicate IPs | Real IP replaced `$remote_addr` and then append ran | Compare IP before/after Real IP and XFF at each hop |
| Backend thinks request is HTTP despite client using HTTPS | Middle overwrote XFP with HTTP hop's `$scheme` | Check where TLS terminates and XFP policy |
| HTTPS redirect loop | Framework trusts wrong protocol or Host | Check XFP, Host, and trusted proxy settings |
| Backend selects wrong virtual host | Wrong upstream Host, defaulting to `$proxy_host` | Check `proxy_set_header Host` and request at backend |
| WebSocket does not return 101 | Missing Upgrade/Connection headers upstream or backend lacks support | Check HTTP/1.1 handshake and timeouts |
| HTTP/2 rejects request | HTTP/1.1 connection-control header injected into HTTP/2 | Check protocol version on each hop |
| HTTP 502/504 | Backend or upstream connection issue | `error_log`, backend IP/port, TLS, timeouts |

Do not infer solely from a status code that the issue lies in headers: a 502 can also occur because the backend is down, on the wrong port, or failing DNS or TLS.

## 15. Common Misconceptions

**“A header about proxies is a hop-by-hop header.”** No. `X-Forwarded-For` records the history of proxies and can be forwarded across multiple hops, but it is not an HTTP/1.1 connection option.

**“End-to-end headers cannot be modified by proxies.”** No. Proxies can still modify Host, Content-Length, encoding, cookies, or application headers according to semantics and policy. Modifications must be correct and intentional.

**“`Connection: close` on the client forces the backend to close its socket.”** No. Each hop has its own connection policy.

**“The first IP in `X-Forwarded-For` is always the real IP.”** No. Clients can declare forged IPs if the edge does not strip or validate input.

**“`$remote_addr` is always the end user's IP.”** No. When proxies sit in front, Nginx normally sees the proxy IP; Real IP can replace the address based on a list of trusted peers.

**“`X-Forwarded-Proto: https` proves HTTPS by itself.”** No. It is a claim in a header; you must identify which trusted component produced it.

**“`proxy_add_x_forwarded_for` is always right.”** No. It can preserve initial forged headers or append duplicate IPs when Real IP has already altered `$remote_addr`.

**“HTTP/2 can use `Connection` and `Transfer-Encoding` just like HTTP/1.1.”** No. HTTP/2 has its own framing and forbids many connection-specific headers.

**“Having `proxy_pass` makes WebSocket work automatically.”** No. HTTP/1.1 WebSocket Upgrade requires appropriate upstream headers and handshake handling.

## 16. Self-Check Exercises

### Exercise 1 — Header listed in Connection

Client sends:

```http
GET / HTTP/1.1
Host: example.test
Connection: keep-alive, X-Hop-Info
X-Hop-Info: 123
Accept: application/json

```

**Question:** Which fields have single-hop scope?

**Answer:** `Connection` and `X-Hop-Info`, because the name `X-Hop-Info` is listed in `Connection`. `Accept` is normally an end-to-end header.

### Exercise 2 — Spoofed IP

A client sends `X-Forwarded-For: 10.0.0.8`, while the edge directly sees the client at `198.51.100.27`. The public edge does not want to trust the client's XFF. What should be configured?

**Answer:** You can use `proxy_set_header X-Forwarded-For $remote_addr;` to recreate the list, and allow internal proxies/backends to accept traffic only from the trusted edge.

### Exercise 3 — TLS termination point

The client uses HTTPS to the CDN, the CDN calls Nginx over HTTP, and Nginx calls the backend over HTTP. What is `$scheme` on Nginx typically?

**Answer:** `http`. If you need to know the outermost client protocol, you must use metadata generated by the trusted CDN and preserve it across the proxy chain.

### Exercise 4 — Number of XFF elements

The edge sanitized and set `X-Forwarded-For: 198.51.100.27`. The middle proxy does not have Real IP enabled, sees edge peer `203.0.113.10`, and uses `$proxy_add_x_forwarded_for`. What does the backend receive?

**Answer:** Typically `198.51.100.27, 203.0.113.10`, assuming requests actually traverse only the edge as designed.

### Exercise 5 — WebSocket

Why must appropriate `Upgrade` and `Connection` headers be set on the Nginx–backend hop when using HTTP/1.1 WebSocket?

**Answer:** Because these fields control the **current connection**. The proxy needs to issue a valid upgrade request to the upstream rather than assuming all client headers are forwarded verbatim.

### Exercise 6 — HTTP/2

Can an HTTP/2 request carry `Connection: keep-alive`?

**Answer:** No. HTTP/2 does not permit HTTP/1.1-style connection-specific fields.

### Exercise 7 — Real IP

Why can configuring `set_real_ip_from 0.0.0.0/0` corrupt IP logs and IP-based rate-limit policies?

**Answer:** Because it allows trusting IP values claimed by any peer, including uncontrolled sources. You must specify the exact addresses of trusted proxies and restrict bypass access around proxies.

### Exercise 8 — Upstream Host

Nginx receives `Host: shop.example.test`, while the backend needs the public domain to select a virtual host. Why must `proxy_set_header Host` be considered?

**Answer:** By default, the upstream Host may be `$proxy_host` derived from the `proxy_pass` address. You need to set the appropriate Host and validate against an allowlist of permitted hostnames when the backend relies on this information.

## 17. Conclusion and References

- **Hop-by-hop headers** describe the connection between two HTTP nodes. The `Connection` field and the field names listed in it must be processed at each proxy.
- **End-to-end headers** carry request/response semantics across hops; they can still be modified or filtered by proxies according to rules and policies.
- `Forwarded` and `X-Forwarded-*` describe **context across a proxy chain**. They are not by themselves proof authenticating an IP or protocol.
- At a public edge, explicitly define how headers are overwritten/sanitized; at internal proxies, only trust data from permitted peers.
- `$remote_addr`, `$realip_remote_addr`, `$http_x_forwarded_for`, and `$proxy_add_x_forwarded_for` represent different pieces of data. Understand how Real IP replaces values before using them for logging, rate limiting, or access control.
- HTTP/2, WebSocket, and gRPC have their own connection rules, so do not blindly copy HTTP/1.1 control headers.

Technical references:

- [RFC 9110, Connection section](https://www.rfc-editor.org/rfc/rfc9110.html#section-7.6.1) — handling connection-specific fields at intermediaries.
- [RFC 7239, Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239) — syntax and semantics of the `Forwarded` header.
- [RFC 9113, HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) — HTTP/2 header and framing rules.
- [Nginx proxy_set_header](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_set_header) — setting headers sent upstream.
- [Nginx Real IP module](https://nginx.org/en/docs/http/ngx_http_realip_module.html) — `set_real_ip_from`, `real_ip_header`, `real_ip_recursive`.
- [Nginx WebSocket proxying](https://nginx.org/en/docs/http/websocket.html) — forwarding HTTP/1.1 Upgrade.

Whenever reading a reverse proxy configuration, ask yourself **which hop this header controls, which component produces its value, whether the backend needs it, and whether it is allowed to trust it**. Answering these four questions clearly is the foundation for preserving accurate IPs, hostnames, protocols, and HTTP semantics as requests traverse multiple layers of Nginx and backends.
