# Checking Host, Scheme, Path, and Forwarded Headers

An API called over HTTPS returns HTTP 404 through ingress yet succeeds when accessed directly at the backend. A website redirects endlessly between HTTP and HTTPS even though its TLS certificate is valid. A gRPC RPC completes TCP/TLS handshakes and receives HTTP status 200, yet the client still reports UNIMPLEMENTED. These symptoms can arise when **Host**, **scheme**, **path**, or **forwarded headers** are altered between client, reverse proxy, and application.

This lesson belongs to the **HTTP and gRPC** chapter of the **NETWORK_TROUBLESHOOTING** module. The objective is to build a verification workflow from DNS, IP, routes, TCP, and TLS up to HTTP/gRPC, determine which fields each hop actually receives, and use tools and logs to isolate root causes instead of changing configs by guesswork. The lesson focuses on reading and cross-referencing evidence; commands note test scope and potential risks. Hostnames **api.example.test**, **grpc.example.test**, IPs **192.0.2.10**, **192.0.2.11**, request IDs, and log lines below are **illustrative examples**, not live systems.

## 1. The Problem to Solve: Same Request, What Does Each Hop See?

In modern architectures, a request can traverse multiple components:

~~~mermaid
flowchart LR
    C["Client<br/>https://api.example.test/api/v1/items"] --> E["Edge / WAF<br/>TLS termination"]
    E --> I["Ingress / Reverse proxy<br/>Host, scheme, path, Forwarded"]
    I --> A["HTTP or gRPC backend"]
    E -. "request ID, raw URI" .-> L["Logs / tracing"]
    I -. "upstream route, rewritten URI" .-> L
    A -. "handler, RPC status, response" .-> L
~~~

A user’s original request may differ across four attributes from what the backend receives:

| Attribute | Client sends / targets | Backend may see | Source of divergence |
| --- | --- | --- | --- |
| **Host/authority** | api.example.test | api.example.test or internal upstream name | Proxy alters Host or :authority |
| **Scheme** | https | http if TLS terminates at edge and backend uses HTTP | TLS termination, reconstruction from Forwarded |
| **Path and query** | /api/v1/items?id=42 | /v1/items?id=42 or /items?id=42 | Prefix stripping, rewrite, decode/normalize |
| **Client IP / origin metadata** | Connection from client host | IP of proxy closest to backend | NAT, reverse proxy, and X-Forwarded-For |

If the backend returns 404, do not assume the API route is wrong: ingress may have stripped or added a prefix. If the app generates `Location: http://...` despite users visiting `https://...`, the app may not be receiving the proper external scheme. If gRPC returns UNIMPLEMENTED, check **the service/method name in `:path`** and HTTP/2 routing before blaming firewalls.

**Investigation principle:** observe the request across at least two boundaries, keep the same request ID/time window, and distinguish original data from data validated by a trusted proxy.

## 2. Host in HTTP/1.1 and :authority in HTTP/2, HTTP/3

### HTTP/1.1

Example of a common HTTP request:

~~~http
GET /api/v1/items?id=42 HTTP/1.1
Host: api.example.test
Accept: application/json
X-Request-ID: lab-req-001
~~~

**Host** specifies the target authority of the request, including hostname and port when needed. Multiple services listening on one IP:port can use Host to select a virtual host. HTTP/1.1 requires Host in requests per protocol rules; the Host header is not proof that the hostname was verified by the TLS certificate.

Examples of values with distinct meanings:

~~~text
Host: api.example.test
Host: api.example.test:8443
Host: shop.example.test
~~~

If a system stores a canonical hostname and checks ports, sending authority with vs. without a port can yield different outcomes by design. Avoid assuming all applications normalize ports identically.

### HTTP/2 and HTTP/3

HTTP/2 represents requests using **pseudo-headers**; HTTP/3 uses similar pseudo-header fields over QUIC:

~~~text
:method     GET
:scheme     https
:authority  api.example.test
:path       /api/v1/items?id=42
accept      application/json
~~~

These are HTTP-layer fields, not literal HTTP/1.1 text lines on the wire. A reverse proxy can convert client HTTP/2 into HTTP/1.1 toward the backend, or preserve HTTP/2; verify the **protocol on each leg**. In HTTP/2, pseudo-headers have strict ordering/validity rules and cannot be arbitrarily spoofed with regular headers. If a request carries both Host and `:authority`, a mismatch may be rejected by the server/proxy or interpreted per policy.

**Do not confuse `:authority` with SNI:** SNI lives in TLS ClientHello and selects the certificate/TLS virtual host; Host or `:authority` is used by the HTTP application after the TLS handshake. While the two names usually match, they can diverge due to proxies, HTTP/2 connection reuse/coalescing, or custom configurations. Which names the TLS certificate is valid for and which authority the HTTP request targets are **two separate checks**. HTTP 421 Misdirected Request can appear when the server cannot serve the authority over the reused connection.

### Through a Forward Proxy

With an HTTP proxy, requests may use absolute-form for unencrypted HTTP, or CONNECT to establish a tunnel for HTTPS. Never infer from a standalone Host string that the proxy terminated TLS. In a standard HTTPS tunnel, the site’s HTTP Host/`:authority` stays **inside the TLS session** between client and site; the proxy merely relays tunnel bytes if it does not perform TLS inspection.

## 3. Scheme: External HTTPS Does Not Guarantee the Backend Sees HTTPS

**Scheme** is the protocol component of a URL, such as `http` or `https`. It affects redirect URLs, secure cookies, absolute links, OAuth/OIDC callbacks, origin policies, and certain security checks. When a load balancer terminates TLS, two legs appear:

~~~text
Client -- HTTPS --> Edge / Reverse proxy -- HTTP --> Backend
  scheme=https                             internal connection=http
~~~

If the backend inspects only the scheme of the **connection reaching it**, it may think the client used HTTP. The app then triggers a “force HTTPS” rule and redirects to `https://api.example.test`. The client was already using HTTPS to the edge; the edge forwards HTTP to the backend again, and the app keeps redirecting, creating a **redirect loop**.

To inform the backend of the external scheme, proxies usually set **`Forwarded: proto=https`** or **`X-Forwarded-Proto: https`**, and the application is configured to trust these headers **strictly from trusted proxies**. Never trust `X-Forwarded-Proto` sent by arbitrary Internet clients to drive redirects or security policies. With TLS re-encryption, the backend receives real HTTPS from upstream, yet external scheme/hostname must still be understood per architecture.

### Illustrative Redirect Loop

~~~text
1. Browser: GET https://api.example.test/login
2. Edge: terminates TLS; upstream HTTP to backend
3. Backend sees local scheme=http, emits:
   HTTP/1.1 301 Moved Permanently
   Location: https://api.example.test/login
4. Browser requests the exact same HTTPS URL again
5. Steps 2-4 repeat
~~~

**Required evidence:** `Location` chain and 301/302/307/308 status from the same request, scheme at edge, proto header received by backend, and trusted proxy configuration. Do not alter HSTS, DNS, or certificates before confirming whether the loop comes from incorrect scheme reconstruction.

**Note on redirects:** 301/302 can cause clients to change HTTP methods, whereas 307/308 preserve method/body; do not switch all redirect codes to fix a loop without evaluating impact on POST requests and transactions.

## 4. Path and Query: Which Exact Bytes Are Forwarded, Which Handler Matches?

In HTTP, **path** identifies the resource path; query string, if any, follows the question mark. Routing may inspect the raw path, decoded/normalized path, or post-rewrite path depending on the reverse proxy/framework. Small differences like trailing slashes, double slashes, percent-encoding, and case sensitivity can route a request to a different handler.

Example request:

~~~text
External URL: https://api.example.test/api/v1/items?sort=asc
External path: /api/v1/items
Query:         sort=asc
Ingress rule:  prefix /api/ -> backend; strip /api
Upstream path: /v1/items
Backend route: GET /v1/items
~~~

If ingress **fails to strip `/api`**, the backend receives `/api/v1/items` and may return 404. If ingress over-strips down to `/items`, the backend also returns 404. If a redirect `Location` uses the wrong external path from the backend, clients can be sent to a URL missing its prefix.

### Places Where Path Can Change

| Location | Data to collect | Pitfalls |
| --- | --- | --- |
| Client | Original URL, path, query, method | Browser may re-encode URL; redirects alter path |
| CDN/WAF | Raw request target, rewrite rules, HTTP version | Cache key or normalization differs from backend |
| Ingress | Original URI, rewritten path, route match, and upstream pool | Double prefix stripping or bad slash insertion |
| Backend | Handler path/method, query parameters | Framework auto-decoding or subpath mounting |
| Response | Location, Link, Set-Cookie Path | Generating absolute/relative links from wrong origin |

**Do not equate raw path with decoded/normalized path.** A proxy and an application can handle `%2F`, `%2e`, double slashes, and dot segments differently; normalization discrepancies can cause routing bugs or **security bypass risks**. When testing, prefer benign sample requests and per-hop logging; never probe path traversal on production systems outside authorized scope.

### Rewrites Can Break Signatures and Authentication

If an API signs requests over canonical path/query, a reverse proxy altering path, query parameter ordering, or encoding can invalidate the signature. The immediate cause then is not DNS/TLS. Verify canonicalization rules per the API contract instead of disabling auth to “prove network reachability.”

## 5. Forwarded Headers: Origin, Meaning, and Limits

In reverse proxy architectures, the backend normally sees connections coming from the proxy IP rather than the client IP. Proxies can forward original request metadata using common headers:

| Header | Information represented | Notes |
| --- | --- | --- |
| **Forwarded** | Standardized syntax for for, by, host, proto (RFC 7239) | May contain multiple entries across proxies; requires compliant parsing |
| **X-Forwarded-For** | Chain of source addresses through proxies | Do not assume the first IP is the true client if client-injected |
| **X-Forwarded-Host** | Original Host observed by proxy | Requires trust boundary; can cause bad redirects if spoofed |
| **X-Forwarded-Proto** | External scheme, e.g., https | Multiple proxies may yield multiple values; needs trusted source policy |
| **X-Forwarded-Port** | Original client-facing port if used by infrastructure | Deployment convention; does not replace all Host logic |
| **X-Forwarded-Prefix** | External URL prefix per some systems’ convention | **Not uniformly standardized**; frameworks may ignore it |
| **X-Request-ID / traceparent** | Links requests across hops | Does not prove provenance if supplied by untrusted client |

Example of headers set by a trusted reverse proxy:

~~~http
GET /v1/items?id=42 HTTP/1.1
Host: api.internal.test
Forwarded: for=198.51.100.25;proto=https;host=api.example.test
X-Forwarded-For: 198.51.100.25, 10.0.0.5
X-Forwarded-Host: api.example.test
X-Forwarded-Proto: https
X-Forwarded-Prefix: /api
X-Request-ID: lab-req-001
~~~

This is **illustrative output**. Domains and IPs in the example are not real user data. A system does not necessarily emit both `Forwarded` and every `X-Forwarded-*`; if both are sent and **conflict**, the application/proxy needs explicit precedence rules and logging for troubleshooting. Avoid blindly adding headers at every hop assuming uniform interpretation.

### Headers Are Not Inherently Trustworthy

An external client **can also send**:

~~~http
X-Forwarded-For: 127.0.0.1
X-Forwarded-Proto: https
X-Forwarded-Host: admin.example.test
~~~

If the backend trusts these values without validating the source hop, it may log false user IPs, emit redirects to malicious hosts, misapply security policies, or expose admin routes. These examples only explain **header spoofing** risks, not an invitation to test unauthorized systems.

Best practices:

1. **Trusted edge proxies** should strip or overwrite origin headers sent by untrusted clients, resetting them from the actual connection and policy observed.
2. **Subsequent proxies** may append under a managed convention; the backend must trust only peer IP ranges/addresses belonging to the trusted proxy set.
3. **Determine client IP via trust boundaries**, not by blindly picking the leftmost item of `X-Forwarded-For`.
4. **Normalized Host and scheme** must be checked against an allowlist of permitted hostnames/schemes before building absolute URLs, redirects, email links, or security callbacks.
5. **Minimize PII retention:** client IP, trace ID, query, and headers can be sensitive; restrict log access and redact credentials.

Under RFC 7239, `for` parameters may hold IPv6 literals, quoted strings, or obfuscated identifiers; an ad-hoc parser splitting naively on commas/semicolons can break. Use the framework’s or gateway’s built-in parsing/trusted-proxy features and test against policy.

## 6. Capture Current State Before Changing Configuration

In a ticket, record at minimum:

- **Failing operation:** full URL (omit tokens from logs), method, sanitized path/query, HTTP or gRPC status, timestamp with timezone.
- **Source and network:** client IP, VLAN/VPN, proxy, DNS resolver, actual backend/edge IP; single host or multiple hosts?
- **Connectivity:** DNS A/AAAA, route, TCP connect, TLS handshake, SNI/ALPN, cert chain, and HTTP version.
- **Application:** Host/`:authority`, scheme, path, request ID, redirects present or not, which handler matched.
- **Infrastructure:** CDN/WAF/ingress/proxy, route rule, rewrite rule, upstream pool, trusted proxy policy.
- **Comparison:** same request via ingress vs. authorized internal/backend network; were Host/authority/scheme/path kept identical?

Example of an accurate description:

> “Since 10:20 UTC+7, GET https://api.example.test/api/v1/items returns 404 through ingress. Frontend DNS and TLS are valid, and TCP 443 connects. Ingress log for request ID lab-req-001 shows external path /api/v1/items and upstream path /items, whereas backend declares route GET /v1/items. An internal request to /v1/items returns 200. Not yet verified why the strip rule also removed /v1.”

This description separates **symptom**, **suspected immediate mechanism**, and **root cause** requiring change-history inspection.

## 7. Linux/Windows Command Toolkit to Separate Network and HTTP Errors

### Before HTTP: Name, IP, and Route

On Linux (substitute appropriate lab IPs/hostnames):

~~~bash
date -Is
dig api.example.test A +short
dig api.example.test AAAA +short
getent ahosts api.example.test
ip -4 route get 192.0.2.10
ip -4 neigh show
~~~

If DNS returns the wrong endpoint or the route to the gateway is invalid, subsequent HTTP commands may hit **the wrong backend**. Shell DNS can also differ from an application’s DNS-over-HTTPS/VPN/proxy; record the IP the actual client connects to.

Windows:

~~~powershell
Get-Date -Format o
Resolve-DnsName api.example.test -Type A
Resolve-DnsName api.example.test -Type AAAA
Get-NetIPConfiguration
Test-NetConnection -ComputerName api.example.test -Port 443
~~~

**Open TCP 443 does not imply Host/scheme/path are correct**. On Windows, invoke `curl.exe` to run the real curl binary if the shell aliases `curl`.

### Testing HTTP/1.1 and HTTP/2 with curl

~~~bash
curl -v --http1.1 --connect-timeout 5 --max-time 15 \
  -D - -o /dev/null \
  'https://api.example.test/api/v1/items?id=42'

curl -v --http2 --connect-timeout 5 --max-time 15 \
  -D - -o /dev/null \
  'https://api.example.test/api/v1/items?id=42'
~~~

`--http2` requires a curl build with HTTP/2 support. Verbose output reveals connected IP, TLS/ALPN, request method, Host or pseudo-headers, HTTP status, Location, and response headers. HTTP/2 uses binary framing; curl prints pseudo-headers in human-readable form rather than raw wire bytes.

**Never use HEAD (`curl -I`) as the sole control for GET**: backends or proxies may handle HEAD differently. These examples use GET while discarding the response body locally to inspect headers; if an endpoint mutates data or is unsafe, use an approved test API rather than firing arbitrary GET/POST calls.

### Pinning Frontend IP While Preserving Hostname

~~~bash
curl -v --resolve api.example.test:443:192.0.2.10 \
  'https://api.example.test/api/v1/items?id=42'

curl -v --resolve api.example.test:443:192.0.2.11 \
  'https://api.example.test/api/v1/items?id=42'
~~~

**`--resolve`** maps a hostname:port pair to a specific IP inside curl while keeping the hostname in the URL for SNI, certificate verification, and Host/`:authority` on normal direct connections. This is superior to calling `https://192.0.2.10/` with a manual `Host` header: SNI and hostname verification in IP-literal tests can **differ from reality**, causing false conclusions.

If curl uses an explicit proxy, `--resolve` may not force the proxy to connect to your chosen IP. Check proxy variables, CONNECT output, and proxy logs. Test direct paths only when authorized, and clearly mark them as **differing from the production path**.

### Observing Redirect Chains Without Looping Blindly

~~~bash
curl -v -I --max-time 10 \
  'https://api.example.test/login'

curl -v -L --max-redirs 5 --max-time 20 \
  -o /dev/null \
  'https://api.example.test/login'
~~~

`-I` sends **HEAD** and only provides a quick look at Location; it does not replace a real GET. With `-L`, track each status/Location and the external scheme/Host constructed by the app. Avoid automatically following redirects carrying tokens/credentials across unapproved domains; never post Cookie, Authorization, or secret-bearing callback URLs into tickets.

### Reading HTTP Timings to Separate Network Slowness from Backend Slowness

~~~bash
curl -sS -o /dev/null \
  -w 'dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total} status=%{http_code}\n' \
  'https://api.example.test/api/v1/items'
~~~

curl’s milestones are cumulative phase times during the probe; proxies, HTTP connection reuse, and caches can shift values away from expectations. High TTFB alongside fast TCP/TLS suggests checking proxy/backend processing time, yet is insufficient to conclude the backend is root cause without logs/request IDs.

## 8. Comparing Requests Across Edge, Ingress, and Backend

Build an **evidence matrix** for the same request ID:

| Measurement point | Host/:authority | Contextual scheme | Path + query | Result |
| --- | --- | --- | --- | --- |
| Client | api.example.test | https | /api/v1/items?id=42 | Waiting for response |
| Edge | api.example.test | https (frontend TLS) | /api/v1/items?id=42 | Forward to ingress |
| Ingress upstream | api.internal.test | http (upstream) | /items?id=42 | Rewrite |
| Backend | api.internal.test | http | /items?id=42 | 404: route not found |

If the backend declares route **`/v1/items`**, this table shows the path was over-stripped at or before ingress. Still verify **whether logs record the raw request URI or post-rewrite URI**, since different proxy log fields carry different meanings. Never edit rewrite rules from two log lines without confirming which field represents which URL.

In Nginx environments, concepts commonly distinguished include **raw request target**, **normalized/rewritten URI**, **original Host header**, and **server name selected by Nginx**. Exact variable names and syntax depend on the deployment; when designing logs, explicitly separate original URI from rewritten URI instead of calling both “URL.”

### Verification Steps for a Rewrite Hypothesis

1. Check original path at client/edge and returned status.
2. Pull ingress logs for **the same request ID**, inspecting route match, selected backend, and pre/post-rewrite path.
3. Pull backend logs showing method, handler, actual path, status, and timing.
4. From an authorized lab environment, send a request directly to the backend on its declared path while safely preserving required auth headers and scheme to verify the handler.
5. Check ingress config/diffs if changes occurred near the failure onset; ensure any modification has a rollback plan.

Only after comparing before/after along the same flow should you state **“ingress mangled the path.”** Backend 404s can also stem from undeployed routes, different API versions, authorization concealing resources, or Host-based routing.

## 9. How Does gRPC Use Host/Authority, Scheme, and Method Path?

Native gRPC typically uses **HTTP/2**. An RPC is represented as an HTTP/2 request with pseudo-headers and a specific service/method path:

~~~text
:method     POST
:scheme     https
:authority  grpc.example.test
:path       /catalog.v1.Inventory/GetItem
content-type: application/grpc
te: trailers
grpc-timeout: 3000m
~~~

Where:

- **`:authority`** acts like the target host authority and can drive virtual host/gRPC routing at proxies.
- **`:scheme`** is `http` or `https` per the HTTP/2 context of that connection leg; under TLS termination and re-encryption, client-side and upstream schemes may differ.
- **`:path`** is typically **`/package.Service/Method`**, case-sensitive per the proto definition. A proxy stripping prefixes or rewriting the service name can cause the server to return **UNIMPLEMENTED**.
- **`content-type`** typically begins with `application/grpc` for native gRPC; gRPC-Web or JSON/HTTP transcoding uses different formats/mechanisms and is not automatically equivalent.
- **`te: trailers`** and **`grpc-status`** govern how the client reads gRPC status.

### HTTP Status 200 Does Not Mean RPC Success

With gRPC over HTTP/2, **`grpc-status`** normally sits in **trailing metadata** (trailers), or in a trailers-only response. Example:

~~~text
HTTP/2 :status = 200
content-type = application/grpc

[gRPC message frames]

grpc-status = 12
grpc-message = Method not found
~~~

HTTP status 200 here only indicates HTTP/2 transport delivered a valid response; **`grpc-status 12 = UNIMPLEMENTED`** indicates the RPC failed. When reporting gRPC errors, record HTTP status, grpc-status, grpc-message (if present), backend routing, and timestamp. Never use curl checking only HTTP 200 to verify an RPC succeeded.

Common gRPC codes:

| gRPC status | Meaning to check | Initial hypotheses |
| --- | --- | --- |
| 12 UNIMPLEMENTED | Service/method unimplemented or misrouted | Rewritten `:path`, wrong package/service, wrong backend version |
| 14 UNAVAILABLE | Service temporarily unavailable | LB unreachable to backend, GOAWAY/reset, upstream error, endpoint down |
| 4 DEADLINE_EXCEEDED | RPC deadline expired | Backend timeout, queuing, slow network, deadline too short |
| 16 UNAUTHENTICATED | Unauthenticated | Missing/unforwarded credential metadata |
| 7 PERMISSION_DENIED | Unauthorized to perform action | ACL/application authorization, identity mapping |
| 0 OK | RPC succeeded per status | Still verify payload/semantics match expectations |

A gateway may map errors to different HTTP statuses; if using gRPC-Web or HTTP JSON transcoding, identify **which leg is native gRPC** and which leg is protocol translation. Do not mechanically apply this status table to an HTTP REST endpoint.

### gRPC Path Through a Proxy

~~~mermaid
flowchart LR
    C["gRPC client<br/>HTTP/2, :path=/catalog.v1.Inventory/GetItem"] --> P["Ingress / Envoy / API gateway"]
    P --> S["gRPC server<br/>Catalog v1"]
    P -. "May translate gRPC-Web/HTTP JSON" .-> G["Other gateway"]
~~~

An HTTP route matching `GET /api/*` **does not guarantee** handling `POST /catalog.v1.Inventory/GetItem`. The proxy must support upstream HTTP/2 or h2c if unencrypted internal gRPC is used by design. Downgrading HTTP/2 to HTTP/1.1 without proper gRPC translation will fail RPCs even though TCP 443 works.

## 10. Inspecting gRPC with Tools and Logs

On a lab host with **`grpcurl`** installed, you can explore services if the server enables **server reflection** and you have authorization:

~~~bash
grpcurl -vv grpc.example.test:443 list
grpcurl -vv grpc.example.test:443 describe catalog.v1.Inventory
~~~

With an approved internal CA, you may need:

~~~bash
grpcurl -vv -cacert /path/to/approved-ca.pem \
  grpc.example.test:443 list
~~~

The CA path is a placeholder. **Never use `-insecure` as a TLS workaround**: that flag skips certificate verification in `grpcurl` and can hide SNI/SAN/trust bugs. If a lab endpoint is non-TLS, use **`-plaintext`** per architecture; never use it against production HTTPS ports.

An illustrative RPC call (run only if API and payload are authorized):

~~~bash
grpcurl -vv -cacert /path/to/approved-ca.pem \
  -d '{"item_id":"sample-42"}' \
  grpc.example.test:443 catalog.v1.Inventory/GetItem
~~~

**If the server disables reflection**, `list`/`describe` will fail even while RPCs work normally. Obtain policy-approved descriptors/protos instead; do not conclude the service is down merely from reflection errors. Auth metadata (Authorization, cookies, tokens) must be handled securely; avoid printing tokens and sensitive payloads into stdout/tickets.

In gRPC/proxy logs, cross-check:

- Actual **`:authority`**, **`:scheme`**, **`:path`**, and **`content-type`** at each hop.
- Routed service/method, upstream cluster/backend, HTTP/2 stream ID, and request/trace ID.
- HTTP status, **`grpc-status`** in trailers, `grpc-message`, and reset reasons.
- TLS/SNI/ALPN if using TLS, plus internal h2/h2c policy.
- Deadlines, timeouts, retries, retry counts, and when the request reached the handler.

An **`UNIMPLEMENTED`** originating from the application when a method does not exist differs from **`UNIMPLEMENTED`** synthesized by a proxy/gateway before calling the backend; logs of method/route and request ID on both sides distinguish them.

## 11. How Do Host, Scheme, Path, and Forwarded Header Errors Surface?

| Symptom | Mechanisms to distinguish | Priority evidence |
| --- | --- | --- |
| HTTP 404 via ingress, direct backend 200 | Wrong path prefix strip/add, wrong Host-based route, different backend version | Original/rewritten path, route match, backend logs |
| HTTP 400 Bad Request | Invalid Host header/pseudo-header, invalid request target, policy validation | HTTP version, parser/proxy error logs |
| HTTP 403 | Auth/WAF/host policy, blocked forwarded spoofing | Rule hit, verified client IP, sanitized request headers |
| HTTP 421 Misdirected Request | Invalid authority for connection/virtual host | `:authority`, SNI, certificate, h2 connection reuse |
| Repeated HTTP 301/302/307/308 | Wrong external scheme/host, force-HTTPS loop, prefix redirect | Location chain, X-Forwarded-Proto, trusted proxies |
| HTTP 502/503 | Proxy/backend unavailable, upstream TLS/TCP, wrong route | Upstream error log, connect/handshake, backend health |
| gRPC status 12 UNIMPLEMENTED | Wrong `:path`/method or backend missing service implementation | gRPC `:path`, routing, proto version, backend dispatch |
| gRPC status 14 UNAVAILABLE | Backend unreachable, connection reset/GOAWAY, proxy error | HTTP/2 resets, upstream counters, route/firewall logs |
| Absolute URLs contain internal hostname | Lost X-Forwarded-Host/Forwarded host or wrong app external URL config | Headers at backend, URL builder config, Location |
| Session/cookie fails after TLS termination | Secure cookie, SameSite, domain/path, or misinferred scheme | Set-Cookie, XFP/trusted proxy, redirect chain |

**Do not touch DNS or TLS** when evidence shows requests reached the right edge and route/path/host were altered. Conversely, an HTTP timeout may simply be a symptom of upstream TCP/TLS/proxy issues rather than a wrong path.

## 12. Scenario A — Redirect Loop After TLS Termination

**Simulated context:** Client requests `https://api.example.test/login`. Edge terminates TLS and forwards HTTP to the backend. Backend enables “force HTTPS.”

~~~text
Client -> Edge: HTTPS /login
Edge -> Backend: HTTP /login
Backend sees scheme=http and returns:
  302 Location: https://api.example.test/login
Client follows Location, cycle repeats.
~~~

**Symptom:** Browser reports too many redirects; frontend DNS/TCP/TLS still succeed.

**Candidate immediate cause:** Backend derives scheme from the edge→backend HTTP connection because trusted forwarded proto config is missing or overwritten by a proxy. To confirm, compare edge/backend request logs and the Location chain at the same timestamp.

**Root cause to investigate:** Configuration change to TLS termination or trusted proxies caused the external scheme to be dropped, or the backend was not configured to accept headers from the edge. Inspect config diffs/deploy history before concluding.

**Controlled remediation:** Explicitly define trusted proxies, standardize `Forwarded`/`X-Forwarded-Proto`, and ensure the app trusts only edge-verified values; preserve the force-HTTPS rule as designed. Re-measure login flow and Secure cookies afterward. **Never** disable HTTPS redirects or trust arbitrary headers from the Internet to hide the loop.

## 13. Scenario B — Excessive Prefix Stripping Causing API 404

**Simulated context:** Public API sits at **`/api/v1/items`**. Ingress is expected to strip `/api`, while backend declares `GET /v1/items`.

| Point | Illustrative path |
| --- | --- |
| Client | /api/v1/items |
| Edge | /api/v1/items |
| Ingress post-rewrite | /items |
| Backend receives | /items |
| Backend actual route | /v1/items |

**Symptom:** 404 through ingress; calling `/v1/items` from an authorized backend network returns 200.

**Immediate cause:** The path reaching the backend lost `/v1` in addition to the intended prefix; not a wrong TLS certificate. **Candidate root cause:** overlapping rewrite rules across two proxy tiers, changed ingress annotations, or changed backend mount path without updating route rules. Verify via before/after rewrite logs, request ID, and config diffs.

**Remediation:** Fix the exact rewrite layer stripping the extra prefix, preserving query strings and path encoding per API contract; add tests through public URLs and canary paths before rollout. Never modify backend routes to “accept any URL” when the bug sits in the proxy.

## 14. Scenario C — gRPC HTTP 200 Yet RPC UNIMPLEMENTED

**Simulated context:** Client calls **`/catalog.v1.Inventory/GetItem`** through ingress. A rewrite rule designed for REST strips `/catalog.v1` from the path.

~~~text
Client HTTP/2:
  :authority grpc.example.test
  :path /catalog.v1.Inventory/GetItem

Proxy upstream HTTP/2:
  :authority inventory.internal.test
  :path /Inventory/GetItem

Response:
  :status 200
  grpc-status 12
  grpc-message "unknown service"
~~~

**Symptom:** TCP/TLS work; tools inspecting only HTTP 200 falsely report “success,” yet the gRPC client returns UNIMPLEMENTED.

**Immediate cause:** `:path` reaching the gRPC backend no longer matches `package.Service/Method` defined in the proto, if dispatch logs and proxy rewrites confirm. **Candidate root cause:** reusing a REST rewrite rule for gRPC or gateway config failing to segregate gRPC routes.

**Verification:** Compare `:path`, upstream cluster, and `grpc-status`/trailers on both sides; invoke the same service/method directly against an authorized backend. Update routes/rewrites only after verification; add real gRPC tests rather than relying on curl returning 200.

## 15. Scenario D — HTTP 421 Because Authority Differs from TLS Connection

**Simulated context:** An HTTP/2 client reuses an existing TLS connection to the edge, sending `:authority shop.example.test` on a connection/node not configured to serve that name; result is HTTP 421.

**Hypotheses:** Edge authority routing differs from listener/SNI/certificate configuration, or HTTP/2 connection coalescing conflicts with virtual host policy. Inspect SNI in the TLS handshake, certificate SANs, stream `:authority`, actual frontend IP, and edge access/error logs.

**Do not conclude:** “certificate expired” solely from 421. Nor tweak SNI manually to match another hostname when the real app requires `shop.example.test`. Remediation depends on authority serving policy, DNS/frontend routing, and client connection handling.

## 16. Scenario E — X-Forwarded-Host Trusted Across an Unverified Boundary

**Simulated context:** A reverse proxy forwards external requests while the backend constructs callback URLs using `X-Forwarded-Host`. An untrusted client sends a custom `X-Forwarded-Host`; the edge fails to overwrite it and the backend trusts it.

**Symptom:** `Location` headers or absolute links are generated with unintended hostnames; the system faces **host-header poisoning / open redirect** risk depending on how URLs are used. This is a **security and correctness** issue, not a minor URL formatting glitch.

**Immediate cause:** The backend uses an unverified forwarded header as canonical host. **Candidate root cause:** missing strip/rebuild rules at the trusted edge and missing hostname allowlist in the app. Do not test malicious payloads on production; use unit/integration tests or labs with controlled logs to verify.

**Remediation:** Edge normalizes headers, backend trusts only authorized proxies, external host is checked against an allowlist, and an explicit external-base-URL is used where appropriate. Re-verify redirects and auth flows after the change.

## 17. Scenario F — Proxy Downgrading HTTP/2 to HTTP/1.1 Breaks gRPC

**Simulated context:** A gRPC client negotiates HTTP/2 with the edge, yet ingress forwards upstream over plain HTTP/1.1 while the backend only speaks native gRPC over HTTP/2.

**Symptom:** Client reports UNAVAILABLE or response/protocol errors; external TCP and TLS succeed. Investigation must separate protocol-layer errors from `:path` issues and backend service versions.

**Evidence:** Edge frontend ALPN = `h2`, upstream protocol logged as HTTP/1.1 or lacking h2c/TLS h2 per design, and backend sees no valid gRPC requests. **Candidate root cause:** recent deploy altered upstream protocol or used an HTTP/1.1 route for a gRPC endpoint.

**Remediation:** Configure proper gRPC-over-HTTP/2 upstream communication (or supported translation), verify mTLS/TLS if used, and test with `grpcurl` running a real RPC. Never switch all ports to plaintext or disable TLS verification just to test.

## 18. Scenario G — Forged X-Forwarded-For Misleads Investigation Logs

**Simulated context:** Edge receives external requests carrying a forged `X-Forwarded-For`. The application logs the leftmost entry as “client IP”; when investigating HTTP 403, logs blame an internal address that never sent the request.

**Immediate cause:** Source IP was inferred from an untrusted header instead of a verified proxy chain. **Candidate root cause:** the app does not bound trusted proxy hops or the edge does not strip client-sent headers.

**Resolution:** Cross-check remote peer IPs per hop, trusted proxy CIDRs, header append rules, and access logs; confirm real source per policy, then fix parsing/edge sanitization. Never use spoofable IPs as proof of user identity or to enforce account lockouts.

## 19. Quick Decision Matrix

~~~mermaid
flowchart TD
    A["HTTP/gRPC error at client"] --> B{"DNS, IP, TCP, TLS to peer correct?"}
    B -->|No| C["Inspect DNS, routes, firewall, TLS/SNI/CA"]
    B -->|Yes| D{"Host/:authority and scheme right at edge?"}
    D -->|No| E["Check virtual host, Host, SNI, trusted Forwarded"]
    D -->|Yes| F{"Path/query reaching backend matches contract?"}
    F -->|No| G["Compare original URI and rewrites per proxy"]
    F -->|Yes| H{"Is service gRPC?"}
    H -->|Yes| I["Check h2/h2c, :path, grpc-status, trailers"]
    H -->|No| J["Check HTTP status, handler, redirects, app logs"]
    C --> K["Correlate same request ID / source / timestamp"]
    E --> K
    G --> K
    I --> K
    J --> K
    K --> L["Apply minimal approved fix and re-measure"]
~~~

Branches are not mutually exclusive: a reverse proxy can both rewrite paths and alter Host; an HTTP 502 may also stem from upstream TLS. This matrix guides **the next measurement**, not automatic blame assignment.

## 20. Misconceptions to Avoid

| Hasty claim | How to verify |
| --- | --- |
| “DNS is right and TLS succeeded, so API routing must be right.” | Compare Host/:authority, scheme, path across edge/ingress/backend |
| “HTTP Host is the same as TLS SNI.” | Inspect both layers separately and check certificate SANs |
| “External HTTPS means the backend also sees https.” | Check termination and proto headers set by trusted proxies |
| “First X-Forwarded-For entry is always the client IP.” | Trace chain from trusted proxies and overwrite rules |
| “X-Forwarded-Host seen by backend is always authentic.” | Check header source, trust boundary, and allowlist |
| “X-Forwarded-Prefix is understood automatically by every framework.” | Check framework/proxy support and actual path logs |
| “HTTP 404 can only mean the backend lacks a handler.” | Check Host-based routes, rewrites, versions, auth, and virtual hosts |
| “curl -H Host to an IP equals a browser.” | That test may send a different SNI; prefer `--resolve` for HTTPS |
| “HTTP 200 means gRPC succeeded.” | Read `grpc-status` in trailers and payload |
| “grpcurl list failing means the gRPC server is dead.” | Reflection may be disabled or restricted; use provided proto/descriptors |
| “Proxy CONNECT decrypted HTTPS.” | CONNECT may just be a tunnel; verify cert/inspection policy |
| “A single curl output proves root cause.” | Correlate same request ID across multiple points, times, and conditions |

## 21. Safe Changes and Post-Remediation Verification

| Action | Risk | Pre- and post-verification |
| --- | --- | --- |
| Change upstream Host/:authority | Sends requests to wrong virtual host or auth policy | Check listener/routes, upstream cert/SNI, backend handler |
| Change X-Forwarded-Proto | Alters redirect/cookie/origin/security logic | Log external scheme, redirect chain, Secure cookies, callbacks |
| Rewrite/strip prefix | Accidentally alters routes, encoding, query, request signatures | Golden tests for raw path, query, trailing slash, and each API version |
| Change trusted proxy list | Trusts external headers or loses real client IP | Lab spoofing tests, peer/trust chain logs, allowlist |
| Switch upstream to HTTP/2 for gRPC | Affects health, TLS, ALPN, retries, stream limits | Real `grpcurl` RPC, `grpc-status`, backend load, error metrics |
| Skip cert checks for a quick test | Hides TLS bugs and weakens security | **Never use as a fix**; verify SNI/SAN/CA at the right leg |

After fixing, use **the exact previously affected source/user**, matching FQDN, IP path, and proxy. Measure DNS/TCP/TLS, Host/scheme/path at every boundary, HTTP status or `grpc-status`, latency, and request ID. If multiple backends exist, run canary/per-branch checks as feasible. Declare completion only when real application workflows succeed without disabling authentication, TLS, or security policies.

## 22. HTTP/gRPC Investigation Ticket Template

~~~text
Incident ID, timestamp, timezone, and scope:
URL/FQDN, HTTP method, redacted path and query:
Client, source IP, VLAN/VPN, proxy, and DNS resolver:
Actual connected IP:port, route/gateway, TCP/TLS, SNI, ALPN:
HTTP version / gRPC / gRPC-Web / HTTP transcoding:
Host or :authority, :scheme, :path actually sent by client:
Edge: virtual host, raw request target, Host, scheme:
Forwarded / X-Forwarded-* set by trusted proxies:
Ingress: route match, original path, post-rewrite path, backend pool:
Backend: received Host, scheme context, path, method, handler:
HTTP status, Location, Set-Cookie, request/trace ID:
If gRPC: service/method, :path, HTTP status, grpc-status, trailers:
Proxy chain, trusted hops, and header parse/strip policy:
Logs/captures, interface, clock, request ID, data confidence level:
Competing hypotheses with falsifying tests:
Immediate cause backed by evidence:
Root cause and related change (if verified):
Approved change, rollback plan, and owner:
Control verification across DNS/TCP/TLS/HTTP/gRPC from affected source:
Preventive measures, monitoring, and owner:
~~~

## 23. Self-Practice Exercises with Guided Hints

### Exercise 1 — HTTP Host and SNI

Clients access `https://api.example.test/` via VIP `192.0.2.10`. An engineer tests `https://192.0.2.10/` with header `Host: api.example.test` and sees a certificate mismatch. Can they conclude the backend API has a bad certificate?

**Hint:** Not yet. With an IP-literal URL, SNI or hostname verification can differ from real domain access. Use `curl --resolve api.example.test:443:192.0.2.10` to keep the hostname for SNI, TLS verification, and Host/`:authority`; then inspect the HTTP layer.

### Exercise 2 — Scheme and Redirects

HTTPS client behind LB receives repeated `Location: https://api.example.test/login` from an HTTP backend. Which field should be checked first?

**Hint:** External scheme is not being reconstructed properly at the backend, or force-HTTPS middleware does not receive trusted `Forwarded`/`X-Forwarded-Proto`. Compare request logs, proxy trust, and Location chain; never disable HTTPS redirects on a hunch.

### Exercise 3 — Prefix Stripping

Client sends `GET /api/v1/items`, backend only exposes `/v1/items`. Ingress rewrites it to `/items`. State the immediate mechanism and next measurement.

**Hint:** Over-aggressive path rewrite prevents backend handler matching. Collect original/rewritten URI logs and request ID at ingress, compare backend routes, check rules and change history; do not conclude from a single 404.

### Exercise 4 — Source IP Header

Client sends `X-Forwarded-For: 127.0.0.1`. Edge fails to strip it, and the backend treats the first entry as the real IP. Can that IP identify who sent the request?

**Hint:** No. That value came from an untrusted client; rely on remote peer and a trusted proxy chain with explicit strip/append policy. Never use spoofable headers to block users or grant access.

### Exercise 5 — HTTP 200 Yet gRPC Error

A gRPC response carries HTTP/2 `:status 200` yet trailer `grpc-status: 12`. Did the probe succeed?

**Hint:** No. `grpc-status` 12 is `UNIMPLEMENTED`. Check `:path` `/package.Service/Method`, proxy routes, and backend version; HTTP 200 does not replace gRPC application status.

### Exercise 6 — gRPC Reflection Disabled

`grpcurl list` returns a reflection error, while a client using proto files calls the method successfully. Can you say the gRPC server is down?

**Hint:** No. Reflection is an optional feature; use provided descriptors/protos to invoke a real RPC and record `grpc-status` and backend logs.

### Exercise 7 — HTTP 421

An HTTP/2 client uses `:authority shop.example.test` over an existing TLS connection, yet the edge does not serve that authority there and returns 421. Which details must be compared?

**Hint:** SNI during TLS setup, certificate SANs, stream `:authority`, HTTP/2 connection reuse, listener/virtual host policy, and frontend IP. Do not stop at “TLS OK.”

### Exercise 8 — Risky Redirect Generation

A backend builds `Location` from an unverified `X-Forwarded-Host`. Callers can inject arbitrary hosts. State the risks and mitigations.

**Hint:** Host-header poisoning, open redirects, or poisoned links; verify in a lab, strip/rebuild headers at the edge, restrict backend trust to an explicit proxy list, enforce a hostname allowlist, and log safely.

### Exercise 9 — gRPC Upstream Over HTTP/1.1

Edge accepts HTTP/2 gRPC yet uses plain HTTP/1.1 upstream to the gRPC server. Client reports UNAVAILABLE. Should you tune the RPC deadline first?

**Hint:** First verify protocol translation / upstream h2/h2c, ALPN, HTTP/2 resets, and whether the backend received requests; failure may occur before the handler, not from a short deadline.

### Exercise 10 — Raw Path vs. Normalized Path Differences

Client sends an encoded URL per API contract; ingress logs a raw path different from the framework-decoded path. Should you assume ingress is attacking or dropping data?

**Hint:** Not yet. Determine each hop’s decode/normalization policy and compare actual URI, route match, query, and request signature in a harmless probe; do not assume every transformation is a bug, yet watch closely for security mismatches.

### Exercise 11 — One Backend Fails, One Passes

Pin the same hostname/SNI to two edge IPs. One edge forwards `Host: api.example.test`, the other forwards `Host: default.internal.test`. Only the second edge returns 404. What next?

**Hint:** Compare route/frontend config, request ID, and upstream Host on each edge; fix the divergent node via approved rollout and audit the whole pool. This is a candidate Host-based routing issue, not a DNS bug by default.

### Exercise 12 — Diagnosing Immediate vs. Root Cause

Logs show ingress dropped `/v1` from the path after a deployment update, causing backend 404. Separate symptom, immediate mechanism, and root cause.

**Hint:** Symptom is public API returning 404; immediate mechanism is path rewrite omitting `/v1` causing route mismatch; candidate root cause is a change in ingress template/annotations, requiring config diff, history, and before/after tests to confirm.

## Key Takeaways

In HTTP and gRPC, **Host/`:authority` selects the virtual host**, **scheme sets the HTTP/HTTPS context**, **path/query selects the route or RPC method**, and **`Forwarded`/`X-Forwarded-*` relay info across proxies—trustworthy only after verifying source boundaries**. When errors strike, trace the same request across client → edge → ingress → backend, compare values **before and after rewrites**, separate SNI from HTTP authority, and check **`grpc-status`** instead of stopping at HTTP 200. Correlate logs/request IDs, DNS, TCP, TLS, and application behavior to verify the immediate cause; examine configuration history to confirm the root cause. Every change requires approval, security checks, and a clear rollback plan.
