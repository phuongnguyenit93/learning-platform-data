# Using curl to Reproduce Requests While Preserving Exact Hostname and Security Context

An API reports a TLS error, yet an engineer runs `curl -k https://203.0.113.20/health` and gets HTTP 200. Is the bug gone? **You cannot conclude that.** That command swapped the hostname for an IP, potentially hitting a different virtual host, altering SNI and HTTP `Host`, and disabling server certificate verification. The request may also lack the application’s proxy, cookies, permissions, or body. The troubleshooter created a **completely different transaction** instead of reproducing the failing one.

This lesson belongs to the **HTTP and gRPC** chapter of the `NETWORK_TROUBLESHOOTING` module, training a workflow from symptoms and scope down to DNS, IP, routing, TCP, TLS, and HTTP/gRPC. The focus is using `curl` with controls, measurements, and logs to **preserve exact hostname and security context**, pinpointing where the error sits instead of changing configs by guesswork.

After this lesson, you can:

1. Reproduce the application’s exact URL, HTTP method, path, query, headers, body, redirects, and timeouts.
2. Distinguish URL hostname, DNS A/AAAA, remote IP, TLS SNI, server certificate identity, and HTTP `Host` / HTTP/2 `:authority`.
3. Use `--resolve`, `--connect-to`, and connection controls to probe specific IPs/edges **while keeping TLS verification active**.
4. Preserve trust stores, CAs, mTLS client identities, proxies, auth, cookies, tenants, and authorization policies.
5. Analyze `curl -v`, status/exit codes, DNS/TCP/TLS/HTTP timings, and errors at the proper layer.
6. Test HTTP/1.1, HTTP/2, and HTTP/3 without confusing the requested protocol with the actually used protocol.
7. Understand why `curl` can test HTTP/2/TLS paths yet cannot natively reproduce a gRPC/Protobuf method.
8. Collect evidence while protecting tokens, private keys, cookies, payloads, and traces during incident handoffs.

> **Example environment:** `api.internal.example`, `grpc.internal.example`, `edge-b.internal.example`, and IPs `203.0.113.20`, `198.51.100.25`, `2001:db8::20` are illustrative. Certificate/secret files exist only in authorized environments. Never execute side-effecting requests, access sensitive data, or disable security on live systems without owner approval.

## 1. Goal of the Probe: Hold Outcome-Determining Variables Constant

An HTTPS request crosses multiple boundaries:

```text
Live application / client
    |
    | URL: https://api.internal.example/v1/orders?limit=10
    | GET/POST, headers, request body, auth/cookies
    | Resolver/hosts/VPN/namespace/proxy
    v
Selected IP: 203.0.113.20:443 (or proxy first)
    |
    | TCP (or QUIC/UDP if HTTP/3)
    | TLS SNI api.internal.example, CA, hostname verification, mTLS
    v
Gateway / API ingress / virtual host
    |
    | HTTP Host/:authority, path, tenant, role, upstream route
    v
Backend -> HTTP response or gRPC status/trailers
```

If `curl` runs from a laptop while the app failure happens inside a pod, you changed **network namespace, DNS, source IP, proxy, policies, and potentially TLS trust store**. Assuming equivalence just from using the same URL lacks sufficient isolation power.

### 1.1. Variables to Freeze

| Variable | Example | Why record it |
|---|---|---|
| Host/source | Pod `order-client`, IP `10.20.4.18` | ACLs, source routing, service mesh, environment-specific DNS |
| URL | `https://api.internal.example/v1/orders` | SNI, authority, virtual host, and API route |
| Query, method, body | GET? JSON POST? Idempotency key? | Business action, side effects, caching |
| Proxy/VPN | Direct, CONNECT, HTTPS proxy | Who resolves origin DNS, policies, and path |
| Resolver/IP | IPv4/IPv6, single or multiple A/AAAA | Which CDN/edge/backend gets selected |
| HTTP version | HTTP/1.1, h2, h3 | TCP vs. UDP and gateway capabilities differ |
| TLS context | CA, SAN, SNI, client cert/key, ALPN | Identity verification, mTLS, and vhost selection |
| Authorization | Token scope, tenant, cookie, session | 401/403 and permission decisions |
| Runtime | curl version/TLS backend, OS | Cert selection, h2/h3 support, trust store |
| Timeout/retry | Connect 3 s, total 12 s | Distinguishing timeouts and comparing attempts |
| Timestamp | ISO 8601 with timezone, request ID | Correlating client, proxy, and server logs |

**Practical rule:** build a **baseline test** matching the app, then change **one deliberate variable** per hypothesis. For instance, change edge IP while keeping URL/SNI/CA/auth constant—never change IP, `Host` header, bypass proxy, and add `-k` all at once.

### 1.2. Questions to Check in Order

1. **Which exact transaction** failed, from where, and when?
2. Did it receive a DNS answer, and which IP was actually used?
3. Did TCP/QUIC connect succeed?
4. Did the TLS handshake and certificate verification complete?
5. Did the gateway receive the right hostname, route, identity, method, and body?
6. What do HTTP status, response body, or gRPC status say? Did failure happen client-facing or upstream?

A 200 response is valid only for the **recorded endpoint, permissions, protocol, and attempt**.

## 2. Six Concepts Commonly Lumped Together as “Hostname”

| Concept | Example | Meaning |
|---|---|---|
| Hostname in URL | `api.internal.example` | Logical origin, basis for SNI/Host, cookies, and hostname verification |
| DNS A/AAAA | `203.0.113.20` / `2001:db8::20` | Address returned by resolver |
| TCP/UDP remote IP | `203.0.113.20:443` | Socket target curl sees; **may be a proxy** |
| TLS SNI | `api.internal.example` | Selects virtual host/certificate and policy at TLS gateway |
| TLS certificate SAN | DNS:`api.internal.example` | Server identity verified by the client |
| HTTP Host / `:authority` | `api.internal.example` | Selects HTTP virtual host and route inside HTTP layer |

One VIP/IP can host multiple sites. A gateway can present different certificates per SNI and route backends by HTTP authority/path; thus **connecting to the right IP does not guarantee reaching the right service**.

### 2.1. Replacing URL with IP Changes Conditions

```bash
# Transaction using actual hostname
curl -v --connect-timeout 3 --max-time 12 \
  https://api.internal.example/health

# Different transaction: IP in URL can alter SNI and authority
curl -v --connect-timeout 3 --max-time 12 \
  https://203.0.113.20/health
```

The second command typically verifies the server certificate against **the IP in the URL** when hostname verification runs, rather than `api.internal.example`, and may hit a default virtual host. If the certificate lacks that IP SAN, verification failure is expected.

### 2.2. Why `-H 'Host:'` Cannot Replace SNI

```bash
# Alters HTTP Host only; DOES NOT change TLS SNI or hostname verification
curl -v -H 'Host: api.internal.example' \
  https://203.0.113.20/health
```

HTTP headers are sent after TLS negotiation completes. SNI sits inside TLS `ClientHello`, and hostname verification follows the URL/TLS config. With HTTP/2, `curl` may map a `Host` override to `:authority`, yet that **does not change SNI in lockstep**. To target an IP while keeping the hostname, use `--resolve` or `--connect-to`.

## 3. `--resolve`: Pin an IP Without Losing the Hostname

### 3.1. Basic Syntax

```bash
curl -v \
  --resolve api.internal.example:443:203.0.113.20 \
  --connect-timeout 3 --max-time 12 \
  https://api.internal.example/health
```

In a typical **direct** HTTPS connection:

- The URL hostname remains `api.internal.example`.
- `curl` uses IP `203.0.113.20` for that host:port instead of querying DNS normally.
- TLS SNI, verified certificate hostname, and HTTP Host/authority **still follow the URL hostname**.
- An invalid certificate for that hostname still fails verification; this is a **feature to keep**, not an obstacle.
- It does not modify authoritative DNS, `/etc/hosts`, or other applications’ resolvers.

`--resolve` is ideal for isolating a specific edge/CDN/backend when DNS returns multiple IPs, or separating DNS misconfiguration from server bugs.

### 3.2. Comparing Two Edges with Identical Hostname and TLS Context

```bash
# Edge A
curl -v \
  --resolve api.internal.example:443:203.0.113.20 \
  --connect-timeout 3 --max-time 12 \
  https://api.internal.example/health

# Edge B
curl -v \
  --resolve api.internal.example:443:198.51.100.25 \
  --connect-timeout 3 --max-time 12 \
  https://api.internal.example/health
```

For each run, record timestamp, remote IP, certificate, HTTP version, status, request ID, and total duration. If Edge A returns 200 while Edge B returns 503, investigate **gateway/backend B**; do not blame “broken DNS” when both IPs are valid edge records.

If Edge B serves a certificate for the wrong hostname, record the TLS error instead of passing `-k` to bypass it. **The differing failure is evidence.**

### 3.3. Using IPv6 When Valid Route and Endpoint Exist

```bash
curl -6 -v \
  --resolve 'api.internal.example:443:[2001:db8::20]' \
  --connect-timeout 3 --max-time 12 \
  https://api.internal.example/health
```

Quoting rules vary across Bash, PowerShell, and CMD. Verify your `curl` version and real IPv6 address; never treat a passing IPv4 test as proof IPv6 works.

### 3.4. Caution with Load Balancers and Proxies

Even when pinning VIP `203.0.113.20`, an LB behind it can route to multiple backends by connection, URL, cookie, SNI, or health state. Inspect backend selection logs across multiple runs.

With a **forward proxy**, clients normally send `CONNECT` by hostname so the proxy **resolves origin DNS itself**. Client-side `--resolve` does not guarantee the proxy picks that IP. Confirm direct vs. proxied paths before drawing conclusions.

## 4. `--connect-to`: Redirect the Connection Target While Keeping Origin

```bash
curl -v \
  --connect-to api.internal.example:443:edge-b.internal.example:8443 \
  --connect-timeout 3 --max-time 12 \
  https://api.internal.example/health
```

In a direct connection, `curl` connects to `edge-b.internal.example:8443` while preserving the **URL** hostname for TLS SNI, certificate verification, and standard HTTP authority. Useful when testing an endpoint on a **different port or hostname**.

| Goal | Option | What changes |
|---|---|---|
| One URL hostname, pin specific IP on same port | `--resolve host:port:IP` | Address mapping inside curl’s resolver |
| One URL hostname, connect to different host/port | `--connect-to host:port:otherhost:otherport` | Connection destination |
| Change real hostname/SNI/authority | Change the URL per design | Becomes a different request |
| Through mandatory proxy | Check CONNECT and proxy DNS/logs | Never assume local flags force proxy origin IP |

Avoid combining `--resolve`, `--connect-to`, `Host` overrides, and `-k` when simply testing one edge. Changing multiple variables makes results hard to interpret.

## 5. Baseline curl Test: Bounded Timeouts, Verification Enabled

### 5.1. Linux/macOS

```bash
curl -v \
  --connect-timeout 3 --max-time 12 \
  -o /dev/null \
  -w 'remote=%{remote_ip} code=%{http_code} total=%{time_total}\n' \
  https://api.internal.example/health
```

`--connect-timeout` caps connection setup per curl’s definition (steps such as DNS/TCP/TLS depending on path); `--max-time` caps the entire command transfer. `-o /dev/null` **does not turn GET into HEAD**; it merely discards body output locally for cleaner testing.

### 5.2. Windows PowerShell

```powershell
# Use curl.exe to avoid the curl alias in older PowerShell
curl.exe -v --connect-timeout 3 --max-time 12 -o NUL -w "remote=%{remote_ip} code=%{http_code} total=%{time_total}\n" https://api.internal.example/health
```

Some flags depend on curl/TLS backend versions; record `curl -V`. Never treat HTTP 200 from `/health` as proof all business logic works; `/health` might answer at the gateway while backends fail.

### 5.3. Key Verbose Lines to Read

- `Trying <ip>:<port>`: IP/port curl attempts; behind a proxy this may be the proxy.
- `Connected to ...`: transport-layer connection established.
- Proxy and `CONNECT` info: which path is traffic traversing?
- TLS version, certificate verification, ALPN: negotiated TLS and HTTP version.
- Request method/path/headers, response status, and `Location` on redirects.
- Curl exit code and stderr error text: did failure happen at DNS, connect, TLS, or HTTP?

**Caution:** `-v` can reveal Authorization headers, cookies, query tokens, or internal headers. Never paste raw logs into tickets/chats. Redact sensitive data and avoid logging secrets before sharing.

## 6. HTTP Method and Request Body: Match Business Semantics

### 6.1. GET, HEAD, and Query Strings

```bash
# GET with URL-encoded query parameters matching real request params
curl --get -v \
  --data-urlencode 'tenant=demo' \
  --data-urlencode 'limit=10' \
  --connect-timeout 3 --max-time 12 \
  https://api.internal.example/v1/orders
```

Never substitute `curl -I` for GET when diagnosing response download bugs; `-I` sends **HEAD** and receives no body. HEAD may return 200 while GET fails due to logic or payload size.

When the original URL has query parameters, preserve encoding, repeated parameter order if app logic or signatures depend on it, plus cookies/tenant/request IDs.

### 6.2. Properly Formatted JSON POST

```bash
# Simulated payload containing no secrets or production data
curl -v --connect-timeout 3 --max-time 12 \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"region":"test","limit":10}' \
  https://api.internal.example/v1/reports/query
```

`--data-binary` sends raw bytes unchanged and defaults to POST unless overridden. By contrast, `-X POST` sets only the request method **without adding a body or `Content-Type`**. Some `--data` variants default `Content-Type` to form-urlencoded. When exact bytes matter (newlines, UTF-8, JSON/protobuf), pick the matching flag and compare against the real app’s request.

If using `--data-binary @payload.json`, protect the file; avoid copying personal data or production tokens to test hosts. Newer curl releases provide `--json`, though availability varies by version—check before relying on it.

### 6.3. Non-Idempotent PUT/PATCH/DELETE and POST

Reproduce data-creating/mutating calls only in labs or under approved production procedures. Timeouts do not prove the server skipped processing. **Never enable blind retries on order-creation or payment POSTs** without knowing idempotency keys or reconciliation logic, as duplicates may occur.

### 6.4. Headers and Content Negotiation

Headers commonly needing alignment:

- `Accept`, `Content-Type`, `Accept-Encoding`, `User-Agent`.
- `Authorization`, cookies, CSRF tokens, `Origin` when browser security applies.
- Tenant/organization headers, request/correlation IDs, feature flags.
- HTTP `Host`/`:authority`: generally let curl derive it from the exact URL.
- Redirects, compression, CORS, or `Cache-Control` if app logic relies on them.

`415 Unsupported Media Type` can happen simply from sending the wrong `Content-Type` in a test—unrelated to DNS/TCP. Missing a token yields 401 even when TLS works cleanly.

## 7. Preserving TLS Server Identity: CA, SNI, and Hostname Verification

### 7.1. Use the Right CA—Never Disable Checks

```bash
curl -v \
  --cacert server-root-ca.pem \
  --connect-timeout 3 --max-time 12 \
  https://api.internal.example/health
```

Here `--cacert server-root-ca.pem` tells **the client which CA to trust for the server certificate**; it does not grant server trust for client certs. If the server cert lacks a SAN for `api.internal.example`, curl must still raise a hostname mismatch under proper verification.

| Symptom | Investigation direction |
|---|---|
| `unable to get local issuer certificate` | Missing intermediate/trusted CA on client, incomplete server chain |
| Hostname mismatch | URL, SNI, SAN, and virtual host selection |
| Expired/not yet valid | Actual certificate chain, system clocks |
| TLS handshake alert | TLS version, cipher/ALPN, mTLS, gateway logs |
| TCP timeout before TLS | Route/ACL/TCP path; do not blame CA yet |
| TLS succeeds, HTTP 403 | App authorization/policy; not automatically a CA bug |

**Never use `-k`/`--insecure` as a “fix.”** It disables server certificate verification, weakens security, and masks root causes. If used in a lab strictly for comparative diagnostics, label it **non-secure test context** and never cite it to declare production healthy.

### 7.2. Preserve SNI When Testing a Specific Edge

```bash
curl -v \
  --resolve api.internal.example:443:203.0.113.20 \
  --cacert server-root-ca.pem \
  https://api.internal.example/health
```

SNI and hostname verification still follow the URL hostname; only the target IP changes. Changing the hostname in the URL to pick another certificate/mTLS policy creates a different test. Always record the actual hostname and cert issuer/SAN/serial during rotation troubleshooting.

### 7.3. TLS Version and ALPN

HTTP version flags can test specific ALPN/protocols, though you **must verify the actually negotiated version**. Never downgrade TLS policies by guesswork. TLS min/max flags have version-dependent semantics in curl; use them only when you know the exact behavior being tested.

## 8. mTLS: Client Certificate and Private Key Are Part of Request Context

Endpoints enforcing **mutual TLS** may complete TCP and server-cert verification yet reject the client for failing to present a valid client certificate.

```bash
curl -v \
  --cacert server-root-ca.pem \
  --cert client-chain.pem \
  --key client.key \
  --connect-timeout 3 --max-time 12 \
  https://api.internal.example/health
```

Explanation:

- `--cacert`: CA used by **client to verify server**.
- `--cert`: client leaf/chain presented as supported by the TLS backend.
- `--key`: matching private key proving possession of the client identity.
- Gateway/server maintains its **own client CA trust store**; curl flags cannot alter the server’s trust bundle.

With PKCS#12/PFX, hardware keys, Windows certificate stores, or HSMs, syntax/providers depend on curl’s TLS backend. Record `curl -V`, OS, certificate serial, and key provider per policy; never export plaintext private keys just to test.

### 8.1. TLS Authentication Differs from HTTP Authorization

If the gateway verifies the client certificate yet HTTP returns 403, the cause may be **SAN/role/scope/tenant** rules at the authorization layer. Never widen CA trust or disable TLS verification when the root issue is application authorization.

If client→ingress mTLS succeeds while ingress→backend mTLS fails, the client may see HTTP 502/503. Check **both independent TLS sessions** instead of modifying laptop certs when the failure is upstream.

### 8.2. Things Never to Print into Logs

- Client cert private keys or passphrases.
- P12/PFX passwords, bearer tokens, session cookies.
- TLS session secrets/keylogs.
- Authorization headers, query strings containing signed URLs.
- Sensitive body payloads and unredacted HTTP traces.

Passing passwords directly on the command line exposes them in process lists and shell history. Use secret stores, interactive prompts, or protected config files per policy—never commit secrets.

## 9. Authentication and Sessions: Why curl Gets 401 While Browser Works

Browsers hold cookies, CSRF tokens, SPA auth state, or redirect-based logins; a fresh `curl` invocation carries none of that state.

Context to document:

- Auth scheme (Bearer/JWT/mTLS/API key/cookie) and claims/permissions (scope, role, tenant).
- Token expiry, valid audience/issuer, and whether the gateway verified identity.
- Redirects to login services and final URLs.
- Cookie domain/path/Secure/SameSite or CSRF/Origin policies.
- Whether proxies modify or strip headers.

**Never type live tokens into `curl -H 'Authorization: Bearer ...'` where shell history logs it.** When using authorized test tokens, use approved secret-injection or secure config mechanisms. Illustrative curl config file syntax:

```text
# Example only: private file with restricted permissions
header = "Accept: application/json"
header = "Authorization: Bearer [REDACTED]"
```

A file holding real tokens **remains a secret**, requiring tight permissions, expiration, and lifecycle control. Never create such files inside the lesson repo.

### 9.1. Redirects Must Be Inspected Step by Step

```bash
# Do not follow redirects; inspect status and Location
curl -v -o /dev/null \
  -w 'code=%{http_code} redirect=%{redirect_url}\n' \
  https://api.internal.example/v1/orders

# Follow at most 3 redirects only after verifying targets and policy
curl -L --max-redirs 3 -v \
  --connect-timeout 3 --max-time 12 \
  https://api.internal.example/v1/orders
```

A request returning 302 to `login.internal.example` and then 200 on the login page via `-L` **does not prove the original API succeeded**. Redirects can change hostnames, SNI, CAs, and credential-sending rules. Forwarding Authorization/cookies across redirects depends on version and flags; **avoid `--location-trusted`** unless strictly justified, as it widens credential exposure.

## 10. Proxies and CONNECT: Direct Probes Do Not Represent the Application

### 10.1. Two Separate Connections

```text
curl client
   |
   | TCP or TLS to proxy.internal.example:8443
   v
HTTPS forward proxy
   |
   | CONNECT api.internal.example:443
   v
Origin gateway / API
   |
   | TLS with SNI api.internal.example (unless inspection architecture differs)
   v
Backend
```

Here:

- Curl may see `remote_ip` as the **proxy’s** IP.
- The proxy may use its own DNS to resolve `api.internal.example`.
- The HTTPS proxy cert (client→proxy) differs from the origin cert (client→origin).
- Corporate TLS inspection may issue surrogate certificates per policy.
- HTTP proxy 407 is **Proxy Authentication Required**, not API origin 401.

### 10.2. Identifying Current Proxy Configuration

Linux/macOS:

```bash
# Inspect proxy env vars only; redact URLs if they contain credentials
env | grep -iE '^(http_proxy|https_proxy|all_proxy|no_proxy)='
```

Windows PowerShell:

```powershell
Get-ChildItem Env:*proxy*
```

Browsers may use PAC/WPAD/system proxies ignored by `curl`; conversely, a shell may have `HTTPS_PROXY` set while production apps connect directly. Verify exact config sources and `curl -v`.

### 10.3. Testing Properly Through the Proxy

```bash
# HTTP proxy with HTTPS origin
curl -v \
  --proxy http://proxy.internal.example:8080 \
  --connect-timeout 3 --max-time 12 \
  https://api.internal.example/health

# HTTPS proxy with separate CAs for each leg
curl -v \
  --proxy https://proxy.internal.example:8443 \
  --proxy-cacert proxy-root-ca.pem \
  --cacert server-root-ca.pem \
  --connect-timeout 3 --max-time 12 \
  https://api.internal.example/health
```

`--proxy-cacert` verifies the HTTPS proxy (when supported by the TLS backend), while `--cacert` verifies the origin. Never substitute `--proxy-insecure` or `--insecure` to mask trust errors.

### 10.4. Bypassing the Proxy Is a Conditional Control Test

```bash
# Use only when direct connections are authorized; differs from proxied app path
curl --noproxy '*' -v \
  --connect-timeout 3 --max-time 12 \
  https://api.internal.example/health
```

Direct passes while proxy fails → check proxy auth, CONNECT ACLs, proxy-side DNS, origin routing, or TLS inspection. **Never** suggest removing a policy-mandated corporate proxy to “fix” production.

### 10.5. `--resolve` Through a Proxy Does Not Force Proxy DNS

With a forward proxy, `CONNECT` can pass the origin hostname so the proxy resolves it independently. Client-side `--resolve hostname:443:IP` **does not guarantee** the proxy connects to that IP. To verify the proxy’s upstream origin IP, inspect proxy logs/telemetry or run an approved direct test. Never write “proxy connected to IP X” based solely on local resolver settings.

## 11. Separating HTTP/1.1, HTTP/2, and HTTP/3

### 11.1. Testing HTTP/1.1 and HTTP/2

```bash
curl --http1.1 -sS -o /dev/null \
  -w 'http_version=%{http_version} code=%{http_code}\n' \
  https://api.internal.example/health

curl --http2 -sS -o /dev/null \
  -w 'http_version=%{http_version} code=%{http_code}\n' \
  https://api.internal.example/health
```

`--http2` requests HTTP/2 yet over TLS can fall back to HTTP/1.1 per ALPN/server; **read `%{http_version}`** to confirm. HTTP/2 multiplexes streams on one TCP connection, so an HTTP/2 `RST_STREAM` differs from a TCP RST.

### 11.2. HTTP/3 Over QUIC/UDP

If `curl -V` shows HTTP/3 support:

```bash
curl --http3-only -v \
  --connect-timeout 4 --max-time 15 \
  -o /dev/null \
  -w 'version=%{http_version} http=%{http_code} remote=%{remote_ip}\n' \
  https://api.internal.example/health
```

`--http3-only` enforces HTTP/3 without falling back to TCP/HTTP2 during the probe (in supporting curl builds), isolating the UDP/QUIC path. A site loading in a browser does not prove HTTP/3 works: browsers silently fall back when UDP is blocked. TCP checks like `Test-NetConnection -Port 443` do not test UDP/443.

### 11.3. When the App Uses HTTP/2, Testing HTTP/1.1 Is Only a Control

Hold IP, SNI, auth, proxy, method, and body constant while varying protocol deliberately. If HTTP/1.1 returns 200 while HTTP/2 resets streams, investigate HTTP/2 framing, `RST_STREAM`, gateway limits, ALPN, or proxy paths—**not** broken DNS or TCP globally.

## 12. With gRPC, curl Tests Only Part of the Stack

### 12.1. gRPC Is HTTP/2 Plus Its Own Protocol Semantics

A typical unary gRPC method:

```text
gRPC client / generated stub
   |
   | package.Service/Method
   | Protobuf request bytes, metadata, deadline, auth
   v
HTTP/2 POST :path /package.Service/Method
   | content-type: application/grpc
   | :authority grpc.internal.example
   | gRPC framing: compression flag + length + message
   v
TLS (possibly mTLS), ALPN h2, TCP/IP
   v
gRPC backend
   |
   | HTTP/2 response + trailers grpc-status, grpc-message
   v
Client interprets RPC outcome
```

Sending a `POST` in `curl` with `Content-Type: application/grpc` and a JSON body **does not automatically make a valid gRPC request**: most services speak binary Protocol Buffers with length-prefixed framing. `curl` knows nothing about service definitions, reflection, message schemas, or gRPC status semantics.

### 12.2. What Can curl Diagnose at a gRPC Ingress?

```bash
# Verifies TLS/HTTP transport to ingress only; NOT a business RPC
curl --http2 -v \
  --cacert server-root-ca.pem \
  --connect-timeout 3 --max-time 12 \
  https://grpc.internal.example/
```

Confirming TCP/TLS/ALPN `h2` completes is useful for network troubleshooting. Receiving HTTP 404/405 on `/` can be normal because gRPC serves specific method paths. **Never report “gRPC is healthy” from a `GET /` test.**

### 12.3. Reproducing RPCs Properly with a Protobuf-Aware Client

When schemas or server reflection are authorized, `grpcurl` (a **distinct** tool from `curl`) diagnoses RPCs properly:

```bash
# Example only: method and fields must match the real schema
grpcurl -vv \
  -cacert server-root-ca.pem \
  -cert client-chain.pem \
  -key client.key \
  -d '{"item_id":"item-test-01"}' \
  grpc.internal.example:443 \
  inventory.v1.InventoryService/GetItem
```

Depending on the server, you need reflection or `-proto`/`-protoset`. Still preserve authority, CA, client certs, auth metadata, deadlines, and proxy/mesh context relative to the live app. Never bypass TLS verification as a solution.

### 12.4. HTTP Status and `grpc-status` Are Independent

A gRPC call can return HTTP/2 `:status 200` alongside trailers:

```text
grpc-status: 14
grpc-message: upstream unavailable
```

In gRPC, status 14 is `UNAVAILABLE` despite HTTP 200; status 7 is `PERMISSION_DENIED`, status 4 is `DEADLINE_EXCEEDED`. Inspect gRPC trailers/errors, metadata, deadlines, and backend logs. Gateway HTTP 200 never guarantees business RPC success.

### 12.5. gRPC-Web Is a Separate Case

Browsers use gRPC-Web through a proxy; wire format, CORS, trailers, and gateway translation differ from native HTTP/2 gRPC. `grpcurl` succeeding against the backend does not prove browser gRPC-Web calls work. Separate **browser→gateway** from **gateway→backend**.

## 13. curl Telemetry: HTTP Code, Exit Code, and Timing

```bash
curl -sS -o /dev/null \
  --connect-timeout 3 --max-time 12 \
  -w 'remote=%{remote_ip} local=%{local_ip} version=%{http_version} http=%{http_code} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} first=%{time_starttransfer} total=%{time_total}\n' \
  https://api.internal.example/health
```

| Field | How to read | Conditions / limits |
|---|---|---|
| `remote_ip` | Remote socket IP seen by curl | Through a proxy, this may be the proxy, not origin |
| `local_ip` | Local socket source IP | NAT can translate this at the server |
| `http_version` | Actual HTTP version negotiated | Essential when `--http2` falls back |
| `http_code` | HTTP status if received | `000` means no HTTP response arrived; does not state cause |
| `time_namelookup` | Name resolution completion milestone | Does not reflect origin DNS when a proxy resolves |
| `time_connect` | Connection setup milestone per curl | May be proxy; QUIC semantics differ from TCP |
| `time_appconnect` | App-layer connect milestone (usually TLS handshake) | **Not** standalone TLS duration |
| `time_starttransfer` | First response byte milestone | Includes backend/queue/buffering/network |
| `time_total` | Total transfer elapsed time | Account for redirects/retries and connection reuse |

Timing variables are **cumulative milestones from the start of the transfer**. On a direct new HTTPS/TCP connection, TLS time after TCP connect is estimated by `time_appconnect - time_connect`. Never apply that subtraction blindly with proxies, HTTP/3, redirects, or connection reuse.

### 13.1. curl Exit Codes Differ from HTTP Statuses

| Exit code | Common meaning | Diagnostic direction |
|---|---|---|
| 0 | Curl completed per curl’s criteria | Does not guarantee HTTP 2xx unless `--fail` is set |
| 6 | Could not resolve host | DNS, hosts, resolver/proxy hostname |
| 7 | Failed to connect | IP/port/TCP/connect ACLs |
| 22 | HTTP error when `--fail` or equivalent is enabled | Read HTTP code and response body |
| 28 | Operation timed out | Isolate timeout across DNS/connect/TLS/first byte/body |
| 35 | TLS/SSL connect error | TLS/ALPN/mTLS/ciphers/certs |
| 52 | Empty reply from server | No valid HTTP response; inspect proxy/closing behavior |
| 56 | Failure receiving network data | Reset/recv error, path/peer state |
| 60 | Peer cert/remote key verification failed | CA/SAN/chain/hostname/clock |

`curl` can exit 0 on HTTP 404/500 without `--fail`; record `%{http_code}`. `--fail-with-body` (where supported) flags HTTP >= 400 as tool errors while still printing the body, yet never replaces reading response/error semantics.

### 13.2. Measure Error Rates Instead of Single Samples

When authorized, run a bounded number of probes recording timestamp, remote IP, HTTP version, status, curl exit code, duration, and request ID. Avoid tight high-rate loops against production. A 3/20 failure rate may point to one specific edge/backend; keep source/target and time window aligned to verify.

## 14. Responsible Logging: Verbose, Trace, and Secrets

`curl -v` reveals valuable details yet can expose URL tokens, Authorization headers, cookies, or internal hostnames. `--trace`/`--trace-ascii` log full payloads and protocol-level TLS bytes, carrying higher exposure risk. `--trace-time` prepends timestamps to trace output.

**Principles:**

1. Prefer `--write-out` and low-sensitivity metrics whenever sufficient to decide.
2. When verbose/trace is necessary, scope endpoints, request counts, and storage tightly.
3. Protect all logs; redact tokens/cookies/PII/headers/bodies before sharing.
4. Never pass P12/key passphrases or mTLS private keys in CLI arguments, queries, or shell history.
5. Never capture TLS secrets/keylogs without an approved procedure.

**Implicit** configuration can also skew probes. `curl` reads `.curlrc` by default; passing `-q` as the **first argument** suppresses it as a control test:

```bash
curl -q -v --connect-timeout 3 --max-time 12 \
  https://api.internal.example/health
```

This does not disable proxy env vars, OS trust stores, or other policies. It also **changes conditions** relative to apps relying on `.curlrc`, so document it clearly.

## 15. Practice Case A: `-k` and IP URL Yield a False 200

**Symptom:** App calling `https://api.internal.example/health` gets a hostname mismatch. An engineer runs `curl -k https://203.0.113.20/health` and sees 200.

**Analysis:** Both hostname/SNI/Host changed and cert verification was disabled; the 200 likely came from a default virtual host. That does not prove the real endpoint is healthy.

**Proper test:**

```bash
curl -v \
  --resolve api.internal.example:443:203.0.113.20 \
  --cacert server-root-ca.pem \
  --connect-timeout 3 --max-time 12 \
  https://api.internal.example/health
```

If hostname mismatch persists, inspect cert SAN/SNI/edge config. **Keep the TLS error as evidence**—do not add `-k`.

## 16. Practice Case B: Same Hostname, Two Edges Return Different HTTP Statuses

DNS returns `203.0.113.20` and `198.51.100.25`. Intermittent errors affect ~30% of requests.

| Probe | IP pinned via `--resolve` | TLS/hostname | HTTP |
|---|---|---|---|
| A | `203.0.113.20` | PASS | 200 |
| B | `198.51.100.25` | PASS | 503 |

Hold URL/SNI/CA/auth/method constant and vary only IP. Correlate request IDs and Edge B gateway/backend logs. Both IPs may be valid DNS records, so there is no basis to blame DNS; failure sits at Edge B’s upstream/backends.

**Bounded conclusion:** under the recorded conditions, Edge B returns 503 while Edge A returns 200; root cause of 503 requires Edge B logs.

## 17. Practice Case C: 407 Through Proxy, 200 Direct

In CI, `HTTPS_PROXY` points to an HTTPS proxy. Verbose curl shows `CONNECT` to origin receiving `407 Proxy Authentication Required`, while direct from a laptop returns 200. These are **two distinct paths**.

Check proxy credentials/policy, CONNECT allowlists, proxy-side DNS, and proxy CA trust; do not rotate the origin API token because 407 occurs before origin ever sees an HTTP request. If policy mandates the proxy, never bypass it to “fix” production.

## 18. Practice Case D: mTLS Succeeds Yet Authorization Fails

Attempt 1: `curl` omits client cert; gateway returns a TLS alert demanding a certificate.

Attempt 2: `curl` passes `--cert client-chain.pem --key client.key`; gateway logs client verified, yet returns HTTP 403 because the cert’s SAN URI lacks the API role.

**Interpretation:** Attempt 1 failed mTLS; Attempt 2 **passed mTLS** and failed HTTP authorization. Never widen CA trust to fix 403.

## 19. Practice Case E: HTTP/2 200 Yet gRPC UNAVAILABLE

An engineer runs `curl --http2 https://grpc.internal.example/` and gets HTTP 200. Meanwhile, the gRPC client reports:

```text
HTTP/2 :status = 200
grpc-status = 14
grpc-message = upstream unavailable
```

`curl` hitting `/` never invoked the gRPC method. The gRPC call failed via `grpc-status` despite HTTP 200. Reproduce with `grpcurl` or the real client carrying schema/metadata/identity, and check upstream mTLS or backend logs. Never blame DNS solely because of the word “unavailable.”

## 20. Practice Case F: HEAD Healthy, GET Times Out

App downloads a file via GET and times out; `curl -I https://api.internal.example/reports/export` quickly returns 200. `-I` sends **HEAD**, downloading no body, so it is not representative of GET.

```bash
# Keep GET while discarding body output from terminal
curl -sS -o /dev/null \
  --connect-timeout 3 --max-time 30 \
  -w 'code=%{http_code} first=%{time_starttransfer} total=%{time_total}\n' \
  https://api.internal.example/reports/export
```

Check body size, buffering, backend timeouts, proxies, and permissions; avoid repeating large downloads rapidly.

## 21. Practice Case G: `h2` Fails, HTTP/1.1 Succeeds

With identical hostname/IP/SNI/cert/auth, `curl --http2` confirms `http_version=2` and logs stream resets; `curl --http1.1` returns 200. Investigate HTTP/2 framing, `RST_STREAM`, gateway connection/stream limits, or upstream protocol conversion. Never equate `RST_STREAM` with TCP RST; inspect HTTP/2 logs and what the live app actually negotiates.

## 22. Practice Case H: `-L` Returns 200 on Login Page, Not the API

Initial request returns 302:

```text
HTTP/1.1 302 Found
Location: https://login.internal.example/signin
```

With `-L`, `curl` gets 200 HTML from the login page. Reading only the final status would falsely close the incident. Record the redirect chain, `url_effective` (if supported), cookies/auth, and per-host SNI; avoid forwarding credentials across redirects to unverified targets.

## 23. Practice Case I: HTTP/3 Slow Over VPN, Default curl Gets 200

After `Alt-Svc`, browsers try QUIC/UDP 443, hit a UDP block, and fall back to h2/TCP. Running `curl https://...` may use HTTP/2 and return 200. On an HTTP/3-capable curl build:

```bash
curl --http3-only -v --connect-timeout 4 --max-time 15 \
  https://api.internal.example/health
curl --http1.1 -v --connect-timeout 4 --max-time 15 \
  https://api.internal.example/health
```

If `h3` fails while `h1` succeeds, capture UDP/443 at both ends and inspect policy/QUIC server logs. You cannot prove a firewall drop solely from an `h3` timeout.

## 24. Eight-Step Practical Workflow

### Step 1 — Record the Original Failing Request

Source, namespace, VPN/proxy, URL/hostname, method, query/body, headers, auth identity (no secrets), HTTP version, timeout/retry, timestamp, and request ID. Flag any unverified variables.

### Step 2 — Choose an Authorized Safe Test Endpoint

Prefer side-effect-free GET/health endpoints or staging. Mutating business calls require explicit approval and idempotency controls.

### Step 3 — Verify Tooling and Context

```bash
curl -V
```

Record TLS backend, HTTP/2 and HTTP/3 support, proxy env vars, source interface, trust store, and OS. Two hosts running identical flags may behave differently due to Schannel vs. OpenSSL, cert stores, or proxy config.

### Step 4 — Establish Baseline Using Hostname and TLS Verification

Hit the original URL with bounded timeouts and metrics, without `-k`. Record DNS/remote IP, TLS verification result, status, and errors. If CA mismatch happens, preserve it for investigation.

### Step 5 — Test One Hypothesis at a Time

- Edge IP: `--resolve`.
- Alternate connect target: `--connect-to`.
- IP family: `-4` vs. `-6`.
- HTTP version: `--http1.1` vs. `--http2`/`--http3-only`.
- Proxy: compare proxied vs. direct when authorized.
- Identity/authorization: use test accounts and gateway logs without exposing tokens.

### Step 6 — Correlate Logs at the Proper Boundaries

DNS failure → resolver, TCP timeout → route/firewall, TLS verify → chain/SNI, HTTP 401/403 → auth, 502/503/504 → gateway/upstream, gRPC status → RPC/client/backend. With proxies or service meshes, separate independent connections.

### Step 7 — Write Conclusions Strictly Bounded by Evidence

Template: “From client S, URL H, via proxy P, when pinning edge I, TLS verified cleanly and HTTP returned K across N runs; this supports hypothesis G, without yet proving X.” Separate observed facts from suspected causes.

### Step 8 — Verify After Approved Remediation

Re-run **the exact request and security context**. Verify error rate, latency, HTTP body, gRPC status, auth, TLS cert, edge/replica behavior, and logs—never stop at a single 200 on an unrelated endpoint.

## 25. curl Report Template

```text
Incident: HTTPS intermittent on edge B
Time: 2026-12-08T10:10:00+07:00
Client/source: client-17 / 10.20.4.18 / corporate VPN
URL: https://api.internal.example/v1/orders?limit=10
Method: GET
Auth context: test service role reports:read (token omitted)
Proxy: none for this direct test (verified)
curl version/TLS backend: recorded from curl -V
TLS: SNI api.internal.example; CA server-root-ca.pem; verified
HTTP version: h2 actually negotiated

Test A: --resolve api.internal.example:443:203.0.113.20
  HTTP 200, request ID req-a-72
Test B: --resolve api.internal.example:443:198.51.100.25
  HTTP 503, request ID req-b-88

Assessment:
  Same logical origin/security context; edge B fails for observed requests
Not established:
  Root cause of upstream 503 or impact across all clients
Next:
  Correlate req-b-88 with edge/backends and policy logs
Validation:
  Retest A/B, response completeness, error rate, and HTTP latency
Sensitive data:
  No bearer token, session cookie, or private key in report
```

This is an illustrative example. Real reports must preserve sanitized commands, source/target, protocol, timestamps, remote IP, HTTP status, curl exit code, and request ID. Never publish traces/headers containing credentials.

## 26. Practice Exercises with Answers

### Exercise 1 — Does `curl -k` to an IP Prove the Service Is Secure?

App fails certificate hostname verification, yet `curl -k https://203.0.113.20/` returns 200.

**Answer:** No. That changed URL/SNI/Host and disabled verification. Use the hostname URL with `--resolve` and the proper CA.

### Exercise 2 — Pin Edge IP While Keeping Server Identity

You want to test IP `198.51.100.25` for `api.internal.example`.

**Answer:** Run `curl --resolve api.internal.example:443:198.51.100.25 https://api.internal.example/health` with proper CA, auth, and proxy context. Inspect remote IP and HTTP/cert details.

### Exercise 3 — Does Changing the `Host` Header Change SNI?

**Answer:** Not in the way needed to reproduce HTTPS. `Host` operates at HTTP; SNI/hostname verification follow the URL hostname. Use the hostname in the URL with `--resolve` or `--connect-to`.

### Exercise 4 — curl HTTP 404 Yet Exit Code 0

**Answer:** Curl treats the transfer as finished even on HTTP 404. Record `%{http_code}` and consider `--fail`/`--fail-with-body` depending on curl version; inspect the error body too.

### Exercise 5 — Gateway Accepts mTLS Cert Yet API Returns 403

**Answer:** TLS client authentication succeeded; HTTP authorization lacked the required role/scope/tenant. Inspect request IDs and authz logs rather than loosening CA trust.

### Exercise 6 — gRPC Returns HTTP/2 200 Yet `grpc-status` 14

**Answer:** RPC failed with `UNAVAILABLE` despite HTTP 200. Use a gRPC/Protobuf-aware client and inspect trailers/backend logs; a curl GET on `/` does not test RPCs.

### Exercise 7 — HEAD 200, GET Times Out

**Answer:** HEAD does not download the body like GET. Run a controlled GET with `-o /dev/null` and measure timings/content; inspect gateway/body streaming.

### Exercise 8 — Forward Proxy Shows `remote_ip` as the Proxy

**Answer:** Curl connected to the proxy as its TCP peer; the proxy may resolve origin independently. Local `--resolve` cannot prove origin IP; inspect proxy logs.

### Exercise 9 — Does `--http2` Guarantee `h2` Is Used?

**Answer:** Not all servers accept `h2`; TLS ALPN may fall back to HTTP/1.1. Verify `%{http_version}` and ALPN in logs.

### Exercise 10 — Can a Timed-Out POST Be Retried?

**Answer:** Never retry blindly on side-effecting calls; a timeout does not prove the server didn’t commit. Check idempotency keys and transaction state first.

### Exercise 11 — Redirect to Login Ends in 200

**Answer:** A 200 on the login page is not the API response. Omit `-L` to see the 302, then check the redirect chain, cookies/auth, and hostnames.

### Exercise 12 — HTTP/3 Fails on VPN While TCP/443 Works

**Answer:** Test `--http3-only` with a supporting client, UDP/443 captures/logs, and QUIC server logs. Passing TCP/HTTPS does not prove UDP/443 works.

### Exercise 13 — curl Timings 0.030, 0.110, 0.300

`time_connect=0.030`, `time_appconnect=0.110`, `time_total=0.300` on a new direct HTTPS/TCP connection.

**Answer:** TLS after connect is approximately 0.080 s; `time_appconnect` is a cumulative milestone, not standalone 0.110 s TLS time. Interpret differently under proxies, HTTP/3, or connection reuse.

### Exercise 14 — Two Machines Run Same Command with Different TLS Backends

**Answer:** Record `curl -V`, trust stores, cert selection, key providers, proxies, and OS. Identical CLI flags do not ensure identical security context.

### Exercise 15 — Server Cert Valid Yet Proxy Trust Fails

HTTPS origin cert verifies cleanly, yet curl throws an SSL error connecting to the HTTPS proxy.

**Answer:** Verify the proxy’s CA with `--proxy-cacert` and check proxy trust/policy; origin `--cacert` does not cover the proxy’s certificate. Never bypass with `--proxy-insecure`.

### Exercise 16 — Running curl from a Laptop Instead of a Container

**Answer:** A laptop has a different source IP, DNS, proxy, and sidecar from the container. Passing on a laptop does not disprove failures inside the container namespace; measure from the actual source per operational permissions.

## 27. Pre-Conclusion Checklist

- [ ] Stated exact symptom, client/source namespace, timestamp, URL, IP, and proxy/VPN.
- [ ] Preserved scheme/hostname, method, query, body, headers, auth/tenant, and redirect behavior of the real request.
- [ ] Avoided replacing URLs with bare IPs; used `--resolve`/`--connect-to` when pinning IPs to preserve SNI/hostname verification.
- [ ] Confirmed whether remote IP is origin or proxy, and whether origin DNS was resolved by client or proxy.
- [ ] Verified server certificate, CA, SAN, and SNI; never used `--insecure` to claim success.
- [ ] For mTLS, supplied matching client cert/key and honored server trust policy without exposing private keys.
- [ ] Checked **actually negotiated** HTTP version, distinguishing TCP HTTP/1.1 & HTTP/2 from QUIC HTTP/3.
- [ ] For gRPC, recognized curl tests only part of the path; verified gRPC status, schema, metadata, deadline, and real methods.
- [ ] Read curl exit code, HTTP status, TLS outcome, response body/headers, and timings together.
- [ ] Distinguished HEAD from GET, avoided blind retries on non-idempotent POSTs, and avoided unverified redirect following.
- [ ] Collected minimal necessary logs/traces while redacting tokens/cookies/PII and never logging TLS secrets.
- [ ] Ran A/B comparisons changing one deliberate variable at a time, and explicitly documented unproven gaps.
- [ ] After authorized remediation at the source, re-verified the exact security/application request across multiple runs.

**Conclusion:** Using `curl` to reproduce failures is never just “hit a URL and look for 200.” You must preserve **hostname, SNI, TLS identity, proxies, auth, HTTP version, request method, and body**, changing one variable at a time to test hypotheses. `--resolve` lets you probe a specific IP without breaking hostname verification; logs and packets correlate DNS, TCP, TLS, and HTTP. For gRPC, supplement with a gRPC client, statuses, and trailers before concluding on RPC behavior. Doing so pinpoints the true failure boundary instead of disabling security or changing configs by guesswork.
