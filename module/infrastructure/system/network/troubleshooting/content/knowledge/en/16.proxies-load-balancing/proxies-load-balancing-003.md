# Comparing Direct Backend Calls Against Proxied Calls

## 1. Context and Objectives

An API works when an engineer calls `http://10.x.x.x:8080/health` directly from the application host, yet users calling `https://api.example.com/health` through a reverse proxy receive `502 Bad Gateway`. The backend team insists "the service is alive", while the network team says DNS and TCP 443 are normal. The reverse situation also occurs: requests through the load balancer return 200, while hitting a backend directly returns 503. So does the difference lie in the proxy, network policy, endpoint, TLS, HTTP, load balancing, or the actual request?

This lesson belongs to the **Proxies and Load Balancing** chapter of the **NETWORK_TROUBLESHOOTING** module. The core skill is not taking sides between "network bug" and "application bug", but designing **verifiable comparative tests** across client, proxy, and backend; inspecting DNS, IP, routing, TCP, TLS, HTTP/gRPC, and logs at the right boundary, and isolating the cause before modifying configuration.

After this lesson, you can:

- Diagram the **client → proxy/load balancer → backend** path and distinguish forward proxies, reverse proxies, L4 passthrough, L7 proxies, service meshes, and ingress.
- Compare **proxied calls** against **direct backend calls** without inadvertently changing hostname, HTTP Host, TLS SNI, ALPN, port, protocol, method, auth, and source context all at once.
- Correctly interpret `200`, `301/302`, `400/403/404`, `421`, `502`, `503`, `504`, along with timeouts and handshake failures.
- Use `curl`, `openssl s_client`, `ss`, `ip route`, proxy logs, backend access logs, and packet captures to pinpoint differences on a specific hop.
- Cross-check upstream pools, health checks, routing rules, session affinity, retries, timeouts, TLS re-encryption, and forwarding headers.
- Write a report containing **observations, evidence limits, priority hypotheses, and next measurements**, rather than concluding the proxy is broken merely because direct backend "worked".

> **Principle:** Two requests form a valid control comparison only when they actually exercise **the same business objective**, and path differences are explicitly documented. `GET /health` to the backend from localhost and `POST /orders` through the proxy from the Internet **do not** test the same conditions.

In this lesson, addresses `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` are documentation ranges. Hostnames `api.example.com`, `backend.internal`, and pod names are illustrative; they are not real services to run commands against. Substitute endpoints **authorized by your organization**. Prefer read-only GET/health requests to avoid creating transactions or transmitting sensitive data during tests.

## 2. Which Parts of a Request Does a Proxy Change?

Basic diagram:

~~~text
Client C (192.0.2.10)
      |
      | A: https://api.example.com:443/orders
      |    TLS SNI=api.example.com, Host=api.example.com
      v
Reverse proxy / load balancer P (198.51.100.20)
      |   route, auth/WAF, cache, retry, headers, TLS termination...
      |
      | B: http://backend.internal:8080/orders
      |    or HTTPS:8443 with separate SNI/CA/mTLS
      v
Backend instance B1 (203.0.113.20)
      |
      +--> HTTP response / gRPC status
      |
      v
Proxy decides which status/body/headers to return to client
~~~

On **hop A**, the client talks to the proxy using the public hostname/port. On **hop B**, the proxy may act as a **new HTTP client** toward the upstream. The two hops can differ in:

- Source/destination IPs, ports, network namespaces, DNS resolvers, NAT, firewalls, and routes.
- TCP connection pools, keep-alive, connection counts, timeouts, and retries.
- TLS: termination point, whether upstream uses TLS, TLS SNI, CA trust, client certificates, and protocol version.
- HTTP: version (h1/h2/h3), `Host`/`:authority`, URI/path, method, body, request headers, and response headers.
- Auth, token forwarding, rate limiting, WAF, CORS, caching, compression, rewrites, and session affinity.
- Selected backend in a pool; B1 may differ from B2 in version, certificate, data, or state.

An L7 proxy can actively generate `301`, `401`, `403`, `429`, or `503` responses **without ever asking the backend**. An L4 TCP passthrough load balancer normally does not parse or rewrite HTTP path/Host, and TLS termination may live at the backend. **Know which mode the device is running in**; never assume every "LB" is an L7 reverse proxy.

### 2.1. Forward Proxy vs Reverse Proxy

| Aspect | Forward Proxy (Client-Side Proxy) | Reverse Proxy (Service-Side Proxy) |
| --- | --- | --- |
| Whom does it represent? | Client sends requests to the proxy to reach other destinations | Front-end entry point accepting requests and distributing to backends |
| Typical config | `HTTPS_PROXY`/`HTTP_PROXY`, browser policy, egress gateway | NGINX, HAProxy, Envoy, Ingress, API gateway, CDN |
| With HTTPS | Often uses `CONNECT` to set up a tunnel; also TLS inspection models | May terminate TLS and re-encrypt, or passthrough |
| Where is DNS? | Client may resolve proxy; proxy resolves target | Proxy typically resolves/routes upstream; client DNS points to frontend |
| Common failures | Proxy auth 407, `no_proxy` rules, egress blocks, proxy DNS | Wrong backend pool/port, host rewrite, upstream TLS, health, retry/timeouts |
| Tests must record | Was the proxy actually used, and who resolved the destination name? | Did the request reach the frontend, and which upstream did the proxy call? |

If an application uses **both a forward proxy and a reverse proxy**, requests traverse two layers. `curl` run from a host and `curl` run inside a container may differ in proxy environment, policies, or network namespaces. Do not treat them as the same path without verification.

### 2.2. Do Not Confuse Proxy Health with Backend Health

A load balancer's `/healthz` endpoint may verify only that the **proxy process is running**; a backend's `/health` endpoint may verify that the app process started. Neither necessarily checks the same dependencies, database, authentication, or business API. When picking a comparison endpoint, identify **where it runs and what it checks**.

## 3. What Makes a Direct-vs-Proxy Comparison Valid?

A diagnostic test can vary the **network path** while keeping other business-affecting conditions as equivalent as possible. Before running commands, write a "comparison contract":

| Variable | Via Proxy | Direct Backend | Difference Notes |
| --- | --- | --- | --- |
| Caller source | User machine or client pod C | Machine C if routed, or debug pod on same network as proxy | **Different sources** can change ACLs, DNS, NAT, NetworkPolicy |
| URL/operation | `https://api.example.com/orders?id=7` | Designed upstream URI | Do not substitute POST or `/health` for GET |
| Method/body | Specific GET or POST | Same method and authorized test body | Avoid replaying operations with side effects |
| Host/authority | `api.example.com` | Per upstream virtual-host contract | Backend may route by Host |
| Scheme/port | External HTTPS 443 | Internal HTTP 8080 or HTTPS 8443 | If different, **record this as a differing variable** |
| TLS SNI/CA/mTLS | Public SNI, client CA | Upstream SNI, internal CA/trust, proxy client cert | Cannot treat as the same TLS handshake |
| HTTP version | External h2/h1 or h3 | Internal h1/h2/h2c | Backend may support different versions |
| Headers | Authorization/cookies and tracing | Corresponding designed headers | Proxy may add/strip/normalize |
| Path/query | `/api/v1/orders?id=7` | May be rewritten to `/v1/orders?id=7` | Compare path **actually received by backend**, not just frontend path |
| Outcome | HTTP/gRPC status, body, latency | HTTP/gRPC status, body, latency | Compare both payload and response source |

To draw conclusions, explicitly list **held variables**, **necessarily differing variables**, and **what is not equivalent**. If a backend exposes only internal APIs, a 100%-equivalent direct comparison to a public request may not exist; in that case compare **hop by hop** instead of forcing two URLs to look identical.

### A Small Detail That Matters Greatly: Host Differs from SNI

In HTTPS:

- **TLS SNI** sits in ClientHello and helps the TLS terminator pick a certificate/configuration/virtual host.
- **HTTP Host** (HTTP/1.1) or **`:authority`** (HTTP/2, HTTP/3) is processed at the HTTP layer after the connection is established.
- **The name in the URL** drives DNS, default SNI, hostname verification, and HTTP authority when the client is not specially overridden.

For example, `curl -H 'Host: api.example.com' https://192.0.2.20/...` **is not** a standard way to reproduce HTTPS to a hostname, because the IP URL can cause SNI and certificate checks to use the IP. When testing a frontend at a fixed IP, keep the hostname in the URL and use `--resolve` (within an authorized direct path).

## 4. The Three-Point Measurement Method: Client, Proxy, and Backend

To isolate the hop, ideally gather three observations:

~~~text
Point C: client
  Which IP did DNS choose? Did TCP/TLS to proxy succeed?
  What HTTP status/headers/body/latency were received?
       |
       v
Point P: proxy
  Did the request reach the proxy? Which route/cluster was chosen?
  Which upstream IP:port, and how did connect/TLS/response behave?
       |
       v
Point B: backend
  Did it receive the exact request from the proxy?
  What were Host/path/auth? What HTTP/gRPC status did it return?
~~~

### Distinguishing Questions Across Points

| Client C | Proxy P | Backend B | Initial Assessment |
| --- | --- | --- | --- |
| Timeout before TCP/TLS | No related request | Nothing | Suspect DNS/route/firewall/TLS before proxy; do not blame backend yet |
| Receives 403 | Access log records policy deny, no upstream attempt | Nothing | Proxy/WAF/auth likely actively rejected |
| Receives 502 | Logs upstream connect refused/TLS failure | No valid request seen | Prioritize proxy→backend hop; check port, bind, route, TLS |
| Receives 504 | Upstream connect or response timeout | May or may not appear | Distinguish slow connect, slow headers/response, or lost return path |
| Receives 200 | Proxy logs selecting B2 | B2 has access log 200 | Transaction via P→B2 works; **do not conclude B1 is also healthy** |
| Receives wrong redirect | Proxy may log generated redirect | Request not seen | Proxy may generate `Location`; if backend returned 302, compare original |
| Receives gRPC error | Proxy HTTP status != 200 or missing trailers | Backend returns different `grpc-status` | Inspect HTTP/2 and gRPC semantics separately |

**Not seeing a backend access log does not prove packets never reached the backend.** Logs may be written only after sending a response, requests may fail at listener/TLS, logging may be filtered, or another process may write logs. Combine packet captures, metrics, and timestamped logs.

## 5. Client-Side Inspection Workflow: Capture a Baseline First

Pick an **authorized read-only GET or HEAD** endpoint; verify whether the application treats HEAD the same as GET before substituting methods. Assume `https://api.example.com/health` is a safe test endpoint.

### 5.1. A Single curl Command Measuring Network and HTTP Layers

~~~bash
# Baseline from the real client or a vantage point with an equivalent path
curl -sS -o /dev/null \
  --connect-timeout 4 --max-time 15 \
  -w 'code=%{http_code} remote=%{remote_ip} local=%{local_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} firstbyte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.com/health
~~~

Read the result alongside **exit code and stderr**, not just `code`:

- `code=000`: curl did not receive a valid HTTP status; could be DNS, TCP, TLS, proxy, or timeout; insufficient alone to identify the layer.
- `remote`: peer IP curl connected to in session context; via a forward proxy, this may be the **proxy IP**, not the backend.
- `dns`, `tcp`, `tls`, `firstbyte`, `total` are cumulative timestamps, not independent intervals. Over reused connections or through proxies, interpret according to the actual path.
- `code=200` is only an HTTP response for one specific request, not proof all features or backends are healthy.

For header inspection:

~~~bash
# Capture response headers without following redirects automatically
curl -sS -D - -o /dev/null \
  --connect-timeout 4 --max-time 15 \
  https://api.example.com/health

# Read one request in verbose mode when authorized.
# Logs may contain Authorization, cookies, URL queries, internal names.
curl -v --connect-timeout 4 --max-time 15 \
  https://api.example.com/health -o /dev/null
~~~

Do not paste raw `curl -v` output into tickets if it contains credentials/tokens or personal data. Record status, `Location`, `Content-Type`, request ID, permitted server/edge IDs, and **redacted values** of sensitive metadata.

### 5.2. Check DNS/IP Before Comparing the Backend

~~~bash
# Addresses returned by the Linux measurement point's resolver
getent ahosts api.example.com

# Direct DNS query (if dig is available), distinct from NSS/app cache
dig +noall +comments +question +answer api.example.com. A
dig +noall +comments +question +answer api.example.com. AAAA

# Route to the expected proxy IP; substitute verified IP in real runs
ip -4 route get 198.51.100.20
~~~

If the hostname returns multiple A/AAAA records or CDN IPs change, record the **actual IP curl selected**. When proxy and backend are two separate TLS hops, verify the exact IP and SNI for each hop; do not treat "backend DNS from the host" as representative of the proxy process's resolver.

## 6. Pinning the Frontend IP While Preserving Hostname, SNI, and Host

### 6.1. Using `--resolve` to Test a Specific Proxy Edge

~~~bash
# Connect to frontend IP 198.51.100.20 while keeping URL hostname.
# Useful when comparing edges that hold certificates for api.example.com.
curl -sS -D - -o /dev/null \
  --resolve 'api.example.com:443:198.51.100.20' \
  --connect-timeout 4 --max-time 15 \
  https://api.example.com/health
~~~

The command keeps `api.example.com` in the URL, so on a direct connection curl still uses that name for SNI and hostname verification. It helps detect **one frontend IP returning 502 while another returns 200**, pointing to config/pool/policy drift across proxy nodes.

**Limitation:** If curl uses an HTTP/HTTPS forward proxy, the proxy may resolve the name or choose the upstream IP itself. `--resolve` on the client **is not guaranteed** to alter the IP the forward proxy uses. Inspect `curl -v`, proxy configuration, and real peer logs. Never disable mandatory proxies or bypass egress policy just to force a result.

### 6.2. Using `--connect-to` for Controlled Endpoint Selection

~~~bash
# Connect to a different address for the original URL hostname and port.
# This option does not change the hostname in the URL.
curl -sS -D - -o /dev/null \
  --connect-to 'api.example.com:443:198.51.100.20:443' \
  --connect-timeout 4 --max-time 15 \
  https://api.example.com/health
~~~

`--connect-to` helps when you need to change both target host and port in valid tests while retaining the logical hostname. However, it **does not turn a backend into a real frontend**: virtual-host routes, upstream SNI, mTLS, and forwarding headers can still differ. When used with a forward proxy, verify actual mechanics and do not treat it as a policy bypass.

### 6.3. Avoid Calling HTTPS by IP Without Preserving SNI

Wrong comparison:

~~~text
Via proxy: https://api.example.com/health
Direct:    https://192.0.2.20/health
~~~

Replacing hostname with IP can alter TLS SNI, certificate validation, and HTTP authority, causing the backend to return a default certificate/route or `421 Misdirected Request`. If the backend serves a certificate for the external hostname and direct access is permitted, test:

~~~bash
# The HTTPS backend MUST actually serve this hostname with a valid certificate.
curl -sS -D - -o /dev/null \
  --resolve 'api.example.com:443:203.0.113.20' \
  --connect-timeout 4 --max-time 15 \
  https://api.example.com/health
~~~

If the upstream uses an **internal name, private trust store, or mTLS**, the test above **is not equivalent**. Measure according to the real upstream contract (hostname/SNI, CA, client certificate, port, and proxy source identity) instead of forcing an external hostname onto the backend.

## 7. Calling an HTTP Backend Directly the Right Way

Suppose the proxy terminates external HTTPS and calls an **HTTP/1.1 upstream on port 8080**, where the backend is designed to accept `Host: api.example.com`:

~~~bash
# ONLY from an authorized network point to the backend and a safe GET endpoint.
# -H Host reproduces the expected upstream HTTP authority.
curl -sS -D - -o /dev/null \
  -H 'Host: api.example.com' \
  --connect-timeout 4 --max-time 12 \
  http://203.0.113.20:8080/health
~~~

This assumes the upstream is **plaintext HTTP by design**. Do not use HTTP if the upstream requires HTTPS/mTLS; never open backend ports to the Internet to test. In real systems, the proxy may rewrite `/api/health` to `/health`, set `Host: backend.internal`, inject service identity auth, or allow traffic only from a specific namespace/proxy. Therefore, before comparing with the frontend, check **what request the backend actually receives**.

### 7.1. Which Test Best Represents the Backend?

| Approach | Strength | Limitation |
| --- | --- | --- |
| Direct curl from engineer host to backend IP | Checks endpoint when host has reachability | Source differs from proxy; ACL, firewall, mesh policy differ |
| Curl from proxy node/namespace to backend | Close to the P→B network path | Shell curl differs from proxy process; TLS config/cert/connection pool differ |
| Curl from debug pod in same Kubernetes namespace | Observes DNS/route/policy from a neighboring workload | Pod with different labels/service account/sidecar may have different policy |
| Proxy-instrumented request to backend | Closest to real requests when tracing/logs exist | Requires permissions and telemetry; logs may hold only partial metadata |
| Testing via Service VIP instead of Pod IP | Exercises service routing/load balancing too | Cannot identify the exact chosen backend without logs |
| Testing one Pod IP directly | Targets a single replica | Bypasses service proxy/health/affinity; does not replace Service tests |

**A curl from the proxy host is not automatically equivalent to a request from NGINX/Envoy itself.** The proxy process may run in a container/netns, use a different outbound source IP, client certificate/mTLS identity, DNS cache, retry policy, SNI, custom headers, or service mesh interception. Document **the gap between the test and the real data path**.

### 7.2. Use the Backend Path, Not Just the User-Facing Path

Ingress rewrite example:

~~~text
Client:  GET https://api.example.com/store/v1/orders/7
Proxy:   route /store/* → orders-service
Proxy:   rewrite /store/v1/orders/7 → /v1/orders/7
Backend: GET http://orders:8080/v1/orders/7
~~~

If you curl the backend directly with `/store/v1/orders/7` and get 404, that **does not** prove the backend is broken: that may be a frontend path the backend was never designed to accept. Cross-check actual route/rewrite rules in proxy logs and backend access logs.

## 8. HTTPS Backends and TLS Re-Encryption

Many organizations mandate encryption on the proxy→backend hop as well:

~~~text
Client -- HTTPS (TLS A) --> Reverse proxy
          SNI=api.example.com

Proxy  -- HTTPS (TLS B) --> Backend
          SNI=backend.internal
          Internal CA / possibly mTLS
~~~

The two handshakes are **independent**. TLS A working proves only **client↔proxy** is good; if the proxy does not trust the backend CA or sends the wrong SNI, users may see `502` even while TCP 443 is open on the proxy.

### 8.1. Checking Upstream Certificate, SNI, and Port

On an approved test path, suppose the backend serves a certificate for `backend.internal` on port 8443 and the test host has the appropriate internal CA configured:

~~~bash
# Read-only upstream handshake check; do not skip certificate verification.
openssl s_client \
  -connect 203.0.113.20:8443 \
  -servername backend.internal \
  -verify_hostname backend.internal \
  -verify_return_error \
  -brief < /dev/null
~~~

If the internal CA is not in the test tool's default trust store, supply the **managed CA file** via your OpenSSL version's option; never use `-k/--insecure` to declare backend TLS healthy. Even if the OpenSSL test succeeds, the proxy's TLS config **may still differ**: protocol versions, ciphers, CA, client cert, ALPN, and SNI can differ from the CLI runtime.

### 8.2. Upstream mTLS

If the backend accepts only **client certificates from the proxy**, curl/OpenSSL from another machine without an approved credential can fail **by design**. Do not ask for or copy the proxy's private key to a laptop; use the proxy's own logs, handshake traces, or dedicated test credentials issued via security processes. A failing direct test due to mTLS **does not** prove the backend is unhealthy.

### 8.3. TLS Version and Cipher Mismatch Across Hops

Example:

| Hop | Result |
| --- | --- |
| Client→proxy | TLS 1.3, public certificate, HTTP/2 |
| Proxy→backend | TLS 1.2, internal CA certificate, HTTP/1.1 |
| Backend just hardened | Accepts TLS 1.3 only |
| Symptom | Client TLS succeeds, yet proxy upstream handshake fails and returns 502 |

Suspected cause is **no mutually supported TLS version on hop B**. Do not use `curl --tlsv1.3` from client to frontend as proof the proxy used TLS 1.3 to the backend. Inspect upstream handshake/proxy configs and backend logs; adjust according to approved policy.

## 9. Reading HTTP Status Codes and Connection Errors by Origin

A proxy can **generate an error code** or **forward an error code returned by the backend**. The same `502`/`503`/`504` can mean different things depending on product, configuration, or intermediate layers, so read logs and upstream statuses.

| Client Symptom | Suspect Branch | Distinguishing Evidence |
| --- | --- | --- |
| TCP to frontend times out | DNS/IP/route/firewall/L4 LB, not necessarily HTTP proxy | SYN/SYN-ACK, listener, source/destination |
| TLS fails before HTTP | SNI/certificate/protocol/cipher at edge, forward proxy, or interception | TLS alert and logs at exact termination point |
| `301/302/307/308` wrong target | Canonical URL, TLS offload scheme, rewrite, auth flow | First `Location`, `Host`, `Forwarded`/`X-Forwarded-*` |
| `400` or `421` | Host/authority/SNI route mismatch, HTTP version/proxy protocol | Headers/request path and virtual host/certificate |
| `401/403` | Auth at frontend or backend, WAF, ACL | Proxy policy log, upstream attempt, backend response |
| `404` | Wrong path/Host, route mismatch, backend returned 404 | Proxy route ID, rewritten URI, `upstream_status` |
| `429` | Rate limit/quota at proxy or app | Limit policy, response headers, and logs |
| `502 Bad Gateway` | Upstream connect refused, TLS failure, invalid response, or proxy issue | Upstream connect/TLS logs, backend access/packet capture |
| `503 Service Unavailable` | No healthy upstreams, overload, maintenance, or backend returned 503 | Healthy endpoints, pool metrics, `upstream_status` |
| `504 Gateway Timeout` | Proxy did not receive upstream response within a deadline | Connect timeout or response/header timeout? Timing logs, backend duration |
| `200` with wrong data | Cache, routed to wrong tenant/backend, rewrite, auth context | Cache hit, selected backend, response body/hash, trace ID |
| `200` via proxy, direct `503` | LB picked a healthy backend; direct hit an unhealthy instance or different conditions | Endpoint/IP, selected upstream, health/affinity, request equivalence |

**Distinguish TCP-layer from HTTP-layer errors:** `ECONNREFUSED` on a direct backend test usually means no matching listener or a device actively rejecting TCP under test conditions; `502` is an **HTTP response generated by an intermediary** after an upstream failure. Both can coexist, but must not be conflated.

### 9.1. "502" Can Have Completely Different Causes

~~~text
Client receives HTTP 502 from proxy
       |
       +-- P cannot resolve B's name
       +-- P cannot route to B or TCP times out
       +-- B refuses TCP due to wrong port/bind/listener
       +-- TLS P→B fails due to SNI/CA/cipher/mTLS
       +-- B resets connection before P receives headers
       +-- B returns invalid protocol response
       +-- P hits a bug/resource pressure/broken connection pool
~~~

This diagram lists candidate branches; **do not** assume a given proxy uses 502 for every branch. Error/upstream reason logs and endpoint/backend correlation are decisive evidence.

### 9.2. Reading Proxy Timing Fields Correctly

An L7 access log may record:

- Total request time as seen by the proxy.
- Time to establish the connection to the upstream.
- Time waiting for response headers/first byte from the upstream.
- Time to read the full upstream response and send it to the client.

If connect time is long and times out, investigate route/listener/TLS on hop B. If connect is fast yet header time is large, investigate server processing/DB/workers. If the backend replies quickly yet the client is slow, examine downstream network, buffering, slow-reading client, or congestion. Never blame every `504` on "high backend CPU".

In `curl -w`, timing values are usually **cumulative timestamps**; in NGINX/Envoy/HAProxy, log field definitions differ. Before comparing, check the exact semantics and units of the running product.

## 10. Reverse Proxy Logs: Tying Each Request to the Real Upstream

### 10.1. NGINX: Useful Variables

In access logs **pre-configured by operations**, useful investigation fields commonly include:

| NGINX Variable | What It Usually Represents | Limitation |
| --- | --- | --- |
| `$status` | HTTP status sent to client | Does not show who originated the error without upstream info |
| `$request_method`, `$request_uri` | Method/URI received by proxy | Backend URI may be rewritten |
| `$host`, `$scheme` | Host/scheme from proxy's perspective | May not match outer scheme across multiple proxies |
| `$upstream_addr` | Upstream IP:port attempted | May hold multiple values on retries |
| `$upstream_status` | HTTP status of upstream attempts if any | May be empty/`-` when proxy replies locally |
| `$upstream_connect_time` | Time to connect to upstream per NGINX logging | Must understand timeouts, multiple attempts, and TLS connections |
| `$upstream_header_time` | Time to upstream header | Not the full time until user receives body |
| `$upstream_response_time` | Upstream response time | May contain multiple values for attempts |
| `$request_time` | Total request processing time within NGINX | Not synonymous with end-to-end client time |

Example **simulated, sanitized log**:

~~~text
2026-12-08T10:15:01+07:00
req_id=R100 method=GET uri=/health status=502
upstream_addr=203.0.113.20:8443 upstream_status=-
upstream_connect_time=0.021 request_time=0.022
error="upstream TLS handshake failed"

2026-12-08T10:15:05+07:00
req_id=R101 method=GET uri=/health status=200
upstream_addr=203.0.113.21:8443 upstream_status=200
upstream_connect_time=0.004 upstream_response_time=0.018
~~~

What can be inferred: R100 received no valid upstream HTTP response from B1 per logs, and an upstream TLS error was reported; R101 to B2 succeeded. **It cannot yet be concluded** whether B1 has a bad certificate or the proxy lacks the CA until inspecting SNI, TLS policy, certificate, and backend logs for that hop.

Do not alter NGINX access log formats or reload production for extra fields without authorization. Use existing logging/metrics, ingress controller logs, or standard organizational tracing. **Never print full Authorization/Cookie/Set-Cookie** into logs for debugging.

### 10.2. HAProxy, Envoy, Ingress, and Cloud Load Balancers

Field names differ, yet look for equivalent information:

- Selected route/virtual host/cluster or backend pool.
- Upstream endpoint IP:port, attempt count, and reason (reset, connect fail, TLS failure, timeout).
- Downstream status, upstream status/gRPC status, retries, and health state.
- Connection/response timings; pending queues and connection pool saturation.
- Proxy-generated redirects, WAF/auth denies, caching, rate limiting.
- Config revision/hash, node/zone, and request/trace ID.

**Do not infer that a 200 response from the proxy means all backends were tested and healthy.** It may have come from **one backend**, from cache, from a successful retry, or from the proxy's own health handler.

### 10.3. Backend Access Logs Only Make Sense When Matched to the Exact Request

An HTTP request traversing a proxy may carry an edge-assigned request ID, an internal trace ID, or both. Correlate by timestamp, path, method, upstream endpoint, status, and an ID free of sensitive data. With retries, **one client request can generate multiple upstream attempts** and multiple backend log entries. Record this rather than treating duplicate entries as statistical errors.

## 11. Forwarding Headers and Source Identity

Proxies commonly attach metadata so the backend knows the public request context:

| Header/Field | Common Use | Diagnostic Trap |
| --- | --- | --- |
| `Host` or `:authority` | HTTP host the backend routes on | Direct call by IP may hit default virtual host |
| `Forwarded` | Standardized `for`, `proto`, `host` per hop | Can be spoofed by client if edge fails to normalize |
| `X-Forwarded-For` | Chain of source addresses across proxies | First/last IP is not always "real client" if trust chain is unclear |
| `X-Forwarded-Proto` | Public scheme, typically `https` when proxy offloads TLS | Backend sees internal HTTP and loops HTTPS redirects if unaware |
| `X-Forwarded-Host` | Public host called by client | Unchecked trust risks open redirect |
| `X-Forwarded-Prefix` | URL prefix stripped/rewritten by proxy | Redirects missing or duplicating path prefix |
| `X-Request-ID` / trace context | Correlates logs across hops | May be reset/regenerated or multiplied by retries |
| PROXY protocol | Transport-level source metadata for compatible listeners | Sending PROXY header to a listener without PROXY protocol causes errors |

**Security:** Never send spoofed `X-Forwarded-*` headers to production to "make the backend respond right". Backends must trust them **only** from trusted proxies/addresses after ingress normalization. Enabling "trust all proxies" to fix wrong redirects or client IPs risks Host header poisoning, open redirects, and broken access checks.

### 11.1. Why Does a Direct Backend Call Return a Different HTTP Status?

Suppose the backend checks client IP:

~~~text
Via proxy:
    TCP peer seen by backend: 198.51.100.20 (proxy IP)
    Client public IP passed only via trusted metadata

Direct call:
    TCP peer seen by backend: 192.0.2.10 (test host IP)
~~~

If the backend allowlists the proxy IP, calling directly from an engineer's laptop can receive `403` or connection reset **by design**. Conversely, direct backend access succeeding from an internal pod while public traffic is blocked by WAF reflects two different policies. **Do not** open allowlists or disable rate limits to make two tests "look alike"; identify where the policy applies.

## 12. Load Balancing: One Healthy Backend Does Not Represent the Whole Pool

A pool might look like:

~~~text
Load Balancer P
   |
   +-- B1 203.0.113.20:8080   (healthy / revision A)
   +-- B2 203.0.113.21:8080   (healthy / revision A)
   +-- B3 203.0.113.22:8080   (unhealthy / revision B)
~~~

If an engineer calls B1 directly and gets 200 while users through the LB occasionally get 503, that is **insufficient** to conclude the LB caused the bug. B3 may be failing, LB health checks may miss the real failure, sticky routing may pin a group to the bad backend, or the proxy may enforce another policy.

### 12.1. Four Questions About the Pool

1. Which **backend did the proxy select for the failing request**? Is there a request ID/upstream address?
2. Is this backend **healthy/ready** according to the proxy, and which endpoint/port/protocol does the health check probe?
3. Is there **session affinity**, consistent hashing, cookie stickiness, topology/zone preference, or weighted/canary routing?
4. Does the proxy **retry**, sending one request to multiple backends, masking initial failures or causing side effects?

### 12.2. Health Checks Do Not Necessarily Represent Business Logic

| Health Check | What It Can Verify | What It Does Not Prove |
| --- | --- | --- |
| TCP connect to port | TCP listener accepts handshakes | TLS, HTTP, DB, or business API health |
| HTTP GET `/health` returning 200 | Health handler returns a response | Real operations succeed; dependencies also checked? |
| Composite HTTP readiness | Certain dependencies/conditions checked | Every tenant, route, auth, and dataset works |
| gRPC health check | Declared health service status | Every RPC method and stream succeeds |
| Custom active checks with mTLS/SNI | Simulated TLS/client identity conditions | All client types or network paths are equivalent |

If the LB sends HTTP health checks to a port serving only HTTPS, or health checks lack the right `Host`, it can misclassify B as healthy/unhealthy relative to real traffic. Inspect **probe configuration, source address, SNI/Host, expected status, interval/threshold**, and health logs.

### 12.3. Retries and Idempotency

A proxy can retry on connect failure, reset, or specific HTTP statuses. For GET/idempotent operations, reasonable retries can mask a bad backend. For a POST creating an order, **carelessly configured retries risk duplicate operations**. Therefore:

- When diagnosing, record upstream attempt count, each IP, and status; a final 200 does not mean all attempts succeeded.
- Do not test POST with `--retry`/`-L` if side effects exist; use test data and designed idempotency mechanisms.
- Do not crank up retries indefinitely to reduce visible 502s; a retry storm increases load and worsens incidents.

### 12.4. Session Affinity

User A always lands on B3 and fails, while user B lands on B1 and succeeds. When routing uses cookies or consistent hashing, **per-user differences** may be different backends rather than WAN/VPN issues. When correlating, record route/upstream ID (with sensitive details redacted), never raw session cookies.

## 13. Timeouts, Connection Pools, and Backpressure

Both proxy and backend have their own limits:

| Layer | Limit Example | Suggestive Symptom |
| --- | --- | --- |
| Client→proxy | TCP connect timeout, TLS handshake timeout, idle timeout | No upstream attempt; client receives no HTTP |
| Proxy upstream connect | Connect timeout, backend port refused, SYN retransmit | 502/504, rising upstream connect time |
| Proxy upstream TLS | SNI/CA/mTLS failure, handshake timeout | 502 or proxy-specific error, backend sees no HTTP |
| Proxy upstream read/header | Response header deadline, request timeout | 504 when backend accepted yet processes slowly |
| Proxy connection pool | Exhausted max connections, pending requests/queues, reuse errors | 503/overload or latency scaling with concurrency |
| Backend worker | Accept backlog, thread/event loop, DB pool, GC | Direct requests also slow under same load and method |
| Downstream response | Slow-reading client, buffering, HTTP/2 flow control | Proxy has early upstream response yet client delivery drags |

### 13.1. Distinguishing "Proxy Timeout" from "Slow Backend"

Suppose the proxy times out waiting for upstream headers after 5 seconds. When the backend takes 7 seconds and eventually returns 200, the client may already have received 504 from the proxy. A direct backend test with a 15-second timeout returns 200—**this does not prove the proxy is misconfigured**; it proves the two paths have **different deadlines** and the backend exceeded the limit enforced by the proxy.

Check latency requirements/SLOs: should the backend be optimized, should the proxy timeout be higher, or should long work move to an async job? Do not blindly raise all timeouts to mask bottlenecks, as that can exhaust connection pools and worsen tail latency.

### 13.2. Keep-Alive, Connection Reuse, and Intermittent Failures

An upstream connection reused by a proxy can be closed by the backend/LB due to mismatched idle timeouts, causing a reset on the first request after idle time. A direct `curl` normally opens a new connection and fails to reproduce the bug. Inspect:

- Upstream keep-alive pool, idle/max lifetime, connection reuse.
- Error logs such as "upstream prematurely closed connection" or reset timing, and retry behavior.
- HTTP/2 multiplexing, max concurrent streams, and connection draining after deploys.
- Backend graceful shutdown, readiness, and LB deregistration.

Do not conclude "the proxy has a bug" just because a fresh direct `curl` succeeded: that test may **not reuse the same socket and timing**.

## 14. HTTP/1.1, HTTP/2, HTTP/3, and gRPC Through Proxies

### 14.1. Do Not Assume the Same HTTP Version on Both Hops

The client may speak HTTP/2 over TLS to the proxy while the proxy speaks HTTP/1.1 to the backend. HTTP/3 uses QUIC over UDP from client to edge, and then the edge may use TCP/HTTP to the backend. This introduces multiple places where buffering, concurrency, header mapping, trailers, and timeouts can differ.

~~~text
Client -- HTTP/3 QUIC UDP 443 --> Edge proxy
Edge proxy -- HTTP/2 TCP TLS --> Backend

or

Client -- HTTP/2 TCP TLS --> Ingress
Ingress -- HTTP/1.1 TCP --> Backend
~~~

**Healthy TCP 443 does not prove HTTP/3/QUIC UDP 443 works.** When comparing direct backend, specify the negotiated protocol rather than just the same URL. If HTTP/3 clients fail while HTTP/2 succeeds, check UDP 443, edge QUIC listener, path/loss, and HTTP/3-specific policy before blaming the backend.

### 14.2. Native gRPC: HTTP 200 Is Not Enough

Native gRPC typically runs over HTTP/2, with **gRPC status in trailers** (or equivalent metadata). An HTTP/2 status 200 can carry a non-zero `grpc-status` (failed RPC). A proxy returning 502/503 without valid gRPC trailers can be mapped by clients into different RPC errors depending on implementation.

| Point to Compare | Via Proxy | Direct Backend |
| --- | --- | --- |
| Scheme/TLS/ALPN | TLS, ALPN `h2`, mTLS if any | Designed h2 TLS or h2c |
| Authority/Host | Public authority | Expected upstream authority |
| Path | `/package.Service/Method` | Same RPC path unless intentionally rewritten |
| Content-Type | `application/grpc` or variant | Exact gRPC content type |
| Status | HTTP status **and** `grpc-status`/message | Corresponding HTTP/gRPC status |
| Stream behavior | Deadline, flow control, idle timeout, trailers | Same streaming method, timeout, and metadata |

Example `grpcurl` against an authorized service:

~~~bash
# List services only when server reflection is enabled.
grpcurl -vv api.example.com:443 list

# When proto/descriptors and an approved health method exist,
# invoke appropriately via organization-approved gRPC tools/libraries.
~~~

Do not treat "reflection unavailable" as a dead gRPC backend: many servers disable reflection. Do not use `-plaintext` or skip TLS certificate verification if the endpoint requires TLS/mTLS. When comparing gRPC via proxy vs direct, use the **same method, metadata, and deadline** via approved mechanisms.

### 14.3. gRPC Streaming and Long-Lived Connections

A fast unary RPC does not prove bidi streaming works. Proxies can have idle timeouts, max stream durations, HTTP/2 flow-control, max concurrent streams, or buffering different from direct backends. For streams failing after a fixed interval, measure:

- Stream start timestamp, last message, PING/keepalive (if any), close/reset.
- Deadlines at client/proxy/backend; proxy gRPC timeouts and TCP idle timeouts.
- Trailers `grpc-status`, HTTP/2 reset/error codes, upstream connection reuse.
- Stream count, rate, and buffer pressure.

Do not enable aggressive keepalives to dodge timeouts without verifying limits and resource costs.

## 15. Kubernetes, Containers, and Service Mesh: Compare in the Right Context

A common topology:

~~~text
External client
      |
      v
Ingress / Gateway
      |
      v
Kubernetes Service VIP
      |
      +---- Pod B1: app container + sidecar
      +---- Pod B2: app container + sidecar
      +---- Pod B3: app container + sidecar
~~~

**Do not confuse these addresses:**

- `Ingress IP/hostname`: cluster entry point, may terminate TLS.
- `Service ClusterIP`: virtual IP implemented by service proxy/CNI; does not require a process listening (`LISTEN`) on the node.
- `Pod IP`: specific workload address; routing/policy may differ from VIP.
- `127.0.0.1` inside a pod: loopback **of the pod network namespace**; containers in the same pod generally share it, host or other pods do not.
- `containerPort` in a manifest is metadata and does not make the app bind or receive traffic on its own.

### 15.1. Read-Only Observation Commands

~~~bash
# Find pods, nodes, IPs; namespace demo is illustrative only
kubectl get pod -n demo -o wide

# Inspect Service config and current endpoints
kubectl get svc -n demo
kubectl get svc -n demo api-service -o yaml
kubectl get endpointslice -n demo \
  -l kubernetes.io/service-name=api-service

# Inspect related policies and labels
kubectl get networkpolicy -n demo
kubectl get pod -n demo --show-labels

# If container has ss, identify listeners inside pod
kubectl exec -n demo api-abc123 -c app -- ss -lnt
~~~

`kubectl get svc -o yaml` may contain internal annotations/metadata; share only port, `targetPort`, protocol, selector, `sessionAffinity`, and sanitized diagnostic fields. Minimal images lacking shell/`ss` **do not** prove no socket exists. Use telemetry or an authorized debug process.

### 15.2. NetworkPolicy and Service Mesh

Sidecar proxies can intercept traffic automatically, add mTLS, rewrite authority, enforce retries, or route elsewhere. A `curl` inside an app container **can be intercepted by its sidecar**, even when targeting a Pod IP; "direct pod" does not necessarily bypass proxy/mesh. A separate debug pod may also differ in service account, labels, mTLS identity, and NetworkPolicy.

Do not disable sidecar injection, alter `iptables`, or relax all NetworkPolicies to "prove the proxy is at fault". Inspect route/cluster configs, inbound/outbound telemetry, and policies from the exact workload; perform comparisons in an authorized environment.

### 15.3. Service Endpoint Matches Yet App Listens Only on Loopback

If a Service forwards traffic to `PodIP:8080`, while the app binds only `127.0.0.1:8080` inside the pod, calling curl inside the pod to localhost succeeds while going through the Service fails. This is a **bind address / listener reachability difference**, without assuming `kube-proxy` is broken. Compare `ss -lnt` listeners, PodIP, Service `targetPort`, and ingress logs.

## 16. Packet Capture and Inspecting the Proxy→Backend TCP/TLS Path

When proxy logs report connect timeout/refused or upstream TLS handshake failure, bounded packet captures within authorized scope help show where packets are dropped.

~~~bash
# From an observation point carrying proxy→backend traffic.
# Replace illustrative interface/IP/port with real values.
sudo tcpdump -ni eth0 -tttt -s 128 -c 100 \
  'host 203.0.113.20 and tcp port 8443'
~~~

| At Proxy | At Backend | Priority Hypothesis |
| --- | --- | --- |
| SYN sent, no SYN-ACK seen | No SYN seen | Route, firewall/NAT/CNI, wrong capture point, or path drop |
| SYN sent, no SYN-ACK seen | SYN arrived, SYN-ACK sent | Return path/asymmetric routing, stateful firewall, NAT |
| SYN sent, RST received | RST from backend or middlebox | Wrong port, no listener, or policy reject |
| TCP handshake OK, TLS alert | Backend received ClientHello | SNI, CA, mTLS, version/cipher/algorithm |
| TCP/TLS OK, request sent | Backend has no access log | App log filtering, request unread, proxy path, or timing; need more telemetry |
| Backend returns HTTP 200 | Proxy sends 503/504 to client | Proxy policy, buffer/timeout, response parser, downstream path; correlate request ID |

**NAT and service mesh:** source IP/port may change across proxy capture point, node, and backend. Correlate sessions via timestamps, pre/post-NAT 5-tuples, connection metadata, or trace IDs. Not seeing SYN on one interface does not prove SYN never left the host; it may traverse veth, overlay, loopback, eBPF, or another namespace.

TLS encrypts payloads; captures cannot always show HTTP statuses/headers. Use proxy/backend logs to match decrypted request/response at the termination point. Do not collect private keys/session keys or sensitive payloads outside policy.

## 17. A Minimal, Reproducible Experiment Matrix

Suppose client C, proxy P, and two backends B1/B2; test the same GET `/health` that all measurement points are authorized to serve.

| Test | Where Run | Target/Path | Held Constant | Used to Distinguish |
| --- | --- | --- | --- | --- |
| T1 | Client C | Public URL via proxy/LB | URL, method, auth state | Real user symptom |
| T2 | Client C | Pin edge IP P1 with `--resolve` | Host/SNI/URL and source | Config drift across frontend nodes |
| T3 | Authorized proxy env | Upstream B1:port, Host/SNI per contract | Endpoint/method, normalized auth | Hop P→B1 and backend B1 |
| T4 | Authorized proxy env | Upstream B2:port | Same conditions as T3 | Differences between B1 and B2 |
| T5 | Client C | Repeat T1 across time/load window | Same conditions, with trace ID | Intermittent, pool/health/affinity |
| T6 | Telemetry only | Real requests through P to Bn | Generates no extra requests | Maps HTTP/gRPC status to upstream and retry attempts |

**Note:** T3/T4 often cannot match T1 identically because TLS scheme, source identity, and headers change by design at the proxy. Document this property rather than abandoning the comparison.

### 17.1. Per-Attempt Evidence Sheet

~~~text
Timestamp: ...
Test ID: T1/T2/T3/T4...
Source and network namespace, source IP: ...
Client library/version and proxy env/policy: ...
URL method path/query (token redacted): ...
DNS, connected IP, port, route: ...
TLS SNI/verify/mTLS, ALPN/HTTP version: ...
Request Host/authority and upstream path: ...
HTTP status, gRPC status, Location, response fingerprint: ...
curl exit code/stderr, DNS/TCP/TLS/TTFB/total: ...
Proxy route/cluster, upstream address, retry attempts: ...
Backend process/version, log/request ID: ...
Equivalence limits relative to other tests: ...
~~~

Do not compare response bodies containing customer data. For test endpoints, compare status, safe response size/hash, version header, or organization-approved request IDs.

## 18. Six Diagnostic Scenarios with Solutions

### Scenario A — Direct Backend 200, Proxy Returns 502 Due to Upstream TLS

**Hypothetical context:** Backend B1 listens on `https://backend.internal:8443` with an internal CA. An engineer from an authorized bastion using the right upstream SNI/CA gets HTTP 200; users calling `https://api.example.com` through the proxy get 502.

| Evidence | Observation |
| --- | --- |
| Client→proxy TCP/TLS | Succeeded |
| Proxy access/error log | 502; upstream TLS verify failure |
| Proxy upstream endpoint | B1:8443; configured SNI sent was a wrong name |
| Backend | TLS listener present, no HTTP request for failing call |
| Bastion→B1 with right SNI and CA | TLS verify OK, HTTP 200 |

**Assessment:** Strong suspicion lies in **proxy→backend TLS**: the proxy uses an SNI/CA/verification incompatible with the backend certificate. Direct 200 evidence does not refute this because bastion and proxy had different TLS configs. Inspect upstream SSL `server_name`, CA, mTLS, and both ends' logs; fix per policy, never use `proxy_ssl_verify off`/`curl -k` as a fix.

### Scenario B — Proxy Returns 504, Direct Backend Returns 200 After 8 Seconds

**Hypothetical context:** An aggregation reporting API takes 8 seconds. Direct backend returns `200` when the client waits 15 seconds; the proxy has a 5-second upstream response timeout so clients get `504`.

**Evidence:** Proxy connect time is low, yet no upstream response headers arrive before 5 seconds; backend logs show 8 seconds processing followed by 200, matched by request ID.

**Assessment:** **Deadline/latency differences** explain both results. No need to guess DNS or routing is broken when upstream TCP/TLS already succeeded. Review business SLOs, optimize handler/DB or switch to async architecture; if timeout policy must change, evaluate connection pool impact and roll out under control. Raising timeouts rarely fixes the root cause of slowness.

### Scenario C — One Backend in Pool Returns 500, Direct to Another Returns 200

**Hypothetical context:** LB distributes across B1, B2, B3. Engineer calls B1 directly and repeatedly gets 200, while users via LB get 500 on 1/3 of requests. Proxy access logs show failures always hit B3; B3 runs a different revision and cannot read a dependency config.

**Assessment:** Primary focus is **state/version skew across replicas or health checks not covering real business paths**, not "LB is always broken". Identify selected backend by trace ID, compare revisions/configs/health and required operations; remediate per change process. Do not manually remove B3 from the pool without assessing system impact and policy.

### Scenario D — Direct Call Succeeds, Proxied Call Returns 403

**Hypothetical context:** Same `GET /v1/data` from an internal pod to the backend returns 200, while public URL via API gateway returns `403 Forbidden`.

**Evidence:** Gateway logs record WAF/authz deny before any upstream attempt; backend has no matching request. Gateway policy requires a token/scope or blocks a source group.

**Assessment:** The proxy is **actively enforcing policy**; `403` proves neither backend failure nor policy misconfiguration. Inspect authorization requirements and the actual sanitized request (method/path/headers) to determine whether it is an expected deny or bad rule; do not disable WAF/auth just to make tests return 200.

### Scenario E — Ingress Rewrites Path Wrongly, Direct Backend Returns 200 for Right Path

**Hypothetical context:** Client calls `https://api.example.com/store/items/7`. Backend expects `/v1/items/7`. Proxy mistakenly rewrites to `/items/7`, so backend returns 404. Engineer calling `/v1/items/7` directly gets 200.

**Evidence:** Proxy logs external `/store/items/7`, upstream URI `/items/7`; backend access log records 404 for `/items/7`. Tests with `/v1/items/7` under the same auth context return 200.

**Assessment:** Isolated a **wrong rewrite/routing policy** before the backend, not a missing backend route. Confirm path mapping contract and fix with regression tests covering query encoding, trailing slashes, and methods; do not expose extra public endpoints by guesswork.

### Scenario F — Direct gRPC Unary Works, Stream Fails After One Minute via Proxy

**Hypothetical context:** gRPC client calling the backend directly in the lab succeeds on long streams; via ingress, streams terminate near 60 seconds while unary RPCs still succeed.

**Evidence:** Ingress has an idle/max stream duration near 60 seconds; proxy logs stream timeout/reset while backend remains up. TLS/ALPN `h2` is valid; backend logs no business error.

**Assessment:** Priority suspect is **proxy timeout/stream-handling limits**, not TLS cipher mismatch or DNS. Compare streaming mode, keepalive/flow-control, client deadline, ingress timeouts, and logs at both ends; adjust if streaming design requires and after review, rather than arbitrarily enabling aggressive keepalives or infinite timeouts.

### Scenario G — Public URL Returns 301 Wrong Scheme Due to TLS Termination

**Hypothetical context:** Client already used `https://api.example.com/portal` yet proxy→backend is HTTP; backend always returns `301 Location: https://api.example.com/portal` because it thinks the inbound scheme is HTTP, causing a redirect loop.

**Evidence:** Every proxied client request gets 301 to the same URL; backend logs scheme HTTP and does not receive/trust proxy metadata; calling backend directly with HTTP URL also redirects.

**Assessment:** Root suspect is **URL generation/HTTPS enforcement unaware of external scheme**. Verify TLS termination, `Forwarded`/`X-Forwarded-Proto`, trusted proxy chain, and where canonical redirects run; do not trust arbitrary client-sent headers or turn off HTTPS.

### Scenario H — Proxy Serves 200 from Cache While Direct Backend Returns 503

**Hypothetical context:** CDN/proxy returns 200 for user GETs from a valid cached copy per policy, while the origin backend currently returns 503 due to maintenance.

**Evidence:** Proxy logs/cache metrics confirm cache HIT; zero upstream attempts for the 200 request; direct backend returns 503 at the exact timestamp. Response carries consistent cache age/version info.

**Assessment:** No contradiction: the proxy served a **cached response** while the backend is failing. Assess freshness, `stale-while-revalidate`/`stale-if-error` policies, business impact, and stale data exposure. Do not use CDN 200s to claim the backend is healthy, nor globally purge caches without assessment.

## 19. Diagnostic Mistakes to Avoid

1. **Comparing two functionally different endpoints:** direct `/health` 200 does not prove proxied `/orders` works.
2. **Changing scheme/hostname/port/path simultaneously:** impossible to tell which variable caused the error.
3. **Calling HTTPS by IP and dropping SNI:** may hit a different virtual host or certificate.
4. **Looking only at HTTP status without response origin:** backend 503 and "no healthy upstream" 503 have different causes.
5. **Treating direct from a laptop as proxy→backend:** ACLs, DNS, source IP, mTLS, and network namespace typically differ.
6. **Ignoring request rewrites:** proxy receives `/store/v1` while backend receives `/v1`; direct tests must match the rewritten URI.
7. **Assuming frontend TCP 443 success means upstream TLS is healthy:** two independent handshakes.
8. **Assuming one backend returning 200 means all replicas are healthy:** LBs pick multiple backends and use retries/affinity.
9. **Assuming missing upstream access logs mean the backend received no packets:** TLS or connection can fail before HTTP logging, and logs may be filtered.
10. **Lumping gRPC together with REST:** HTTP 200 is insufficient when `grpc-status` fails; streams also hit proxy timeouts/flow control.
11. **Using `curl -k`, trust-all-proxies, opening firewalls, or disabling mTLS to "fix":** weakens security and hides root causes.
12. **Ignoring caches/retries:** proxy 200 may come from cache or from a second backend attempt after the first failed.
13. **Increasing all timeouts:** can push congestion into connection pools without fixing slow backend processing.
14. **Misreading log timing/units:** `curl` and proxy timing variables have distinct semantics; verify against product docs.
15. **Drawing conclusions from a single sample for intermittent bugs:** collect failure timestamps, selected backend, config revision, and adequate samples.

## 20. Quick Decision Flow

~~~text
Application fails when called through proxy/LB
                 |
                 v
  Identify URL/method, client, DNS/IP, scheme/proxy policy
                 |
                 v
  Does client reach proxy and get an HTTP response?
      | No → DNS, routing, TCP, front-end TLS, WAF/L4
      | Yes
      v
  Did the proxy generate the response or did the backend return it?
      | Proxy generated → auth/WAF/cache/route/health/timeouts
      | Upstream involved
      v
  Which upstream IP:port did proxy pick, and how was request rewritten?
      | Unknown → access/error logs, request ID, selected pool
      | Known
      v
  Did TCP/TLS P→B complete with right SNI/CA/mTLS?
      | No → route, listener, firewall, cert/trust, policy
      | Yes
      v
  Did backend receive right Host/path/method/auth and return what status?
      | Not received → proxy path/stream buffering/timing
      | Error returned → backend/app/dependency or contract mismatch
      | Returned OK yet client fails → proxy transform/cache/retry,
                                       downstream/TLS/HTTP version
                 |
                 v
  Compare T1–T4 holding verified variables constant, note equivalence limits
~~~

### Repeatable Eight-Step Workflow

1. **Pin down the failing request:** client/runtime, URL/method/path, redacted auth state, timestamp, HTTP/gRPC status, request ID, and impact scope.
2. **Diagram the two network hops:** TLS termination point, L4/L7 proxy mode, forward vs reverse proxy, and DNS/IP/route/port/SNI per hop.
3. **Measure client baseline:** `curl`/client telemetry keeping original hostname, recording peer IP, TCP/TLS/HTTP, headers/latencies, and exit code; never bypass mandatory proxies.
4. **Trace request at the proxy:** did it receive the request? Did it generate the status or did upstream? Which route/cluster/backend/IP, health, and retry attempts?
5. **Measure the upstream hop accurately:** from an authorized context, matching rewritten path, Host/SNI/protocol/trust per upstream contract; note differences from the real proxy process.
6. **Correlate backend logs and captures when needed:** did the server receive TCP/TLS/HTTP, return what status/bytes/latency, or differ in revision or resource pressure?
7. **Pick a discriminating hypothesis:** e.g., wrong upstream TLS SNI, wrong backend port, health mismatch, path rewrite, policy deny, response timeout, or cache. Design a test varying only one variable.
8. **Report and verify after fix:** re-measure both proxied **and** direct backend paths with the same safe operation; verify business outcome, not merely a single `curl` returning 200.

## 21. Technical Handoff Report Template

~~~text
Incident description and impact: ...
Time/timezone; frequency; node/site/user cohort: ...
Client app/runtime and proxy policy/forward proxy: ...
Public URL, method, redacted path/query: ...
DNS and actual peer IP, source IP, TCP/TLS status, ALPN/HTTP version: ...
Reverse proxy/LB mode: L4/L7, terminate/re-encrypt/passthrough: ...
Proxy route/virtual host, cluster/pool, instance/revision: ...
Upstream contract: scheme, address:port, Host/authority, SNI, CA/mTLS: ...
Path/query/header rewrites and identity propagation: ...
T1 client→proxy: status, body summary, timings, request ID: ...
T2 pinned frontend IP if needed: status, IP, differences: ...
T3 proxy context→B1: endpoint, status, limitations: ...
T4 proxy context→B2: endpoint, status, limitations: ...
Proxy upstream_addr/status/attempts/timings/health/cache: ...
Backend access/error log: request seen? status? latency? ...
Two-sided packet capture (if needed): SYN/SYN-ACK/TLS/RST: ...
HTTP redirect/Location or gRPC trailers if relevant: ...
Verified evidence and confidence level: ...
Non-equivalent/unverified items: ...
Priority hypothesis, next test, owner, and rollback: ...
~~~

When collecting, **never record passwords, API keys, session tokens, Cookie/Set-Cookie, client certificate private keys, or raw user data** in tickets. Likewise do not copy raw `docker inspect`, full environments, HAR/pcaps, or sensitive traces without authorization. Extract only diagnostic metadata; keep logs and tests within organization-approved scope.

## 22. Self-Check

**Q1.** `curl http://203.0.113.20:8080/health` from the backend host returns 200, while the public URL via LB returns 502. Is that enough to conclude the LB is broken?

**A:** Not yet. The two requests differ in source, scheme, Host, network path, and TLS. You need the actual upstream endpoint, proxy logs, P→B route/port/TLS, and a controlled comparison.

**Q2.** When calling HTTPS by IP, does merely adding `-H 'Host: api.example.com'` guarantee the exact same SNI request as using the hostname?

**A:** No. SNI and hostname verification tie to the TLS URL/config. To test a specific IP while keeping the logical hostname in direct curl, use `--resolve` with the hostname URL.

**Q3.** The proxy returns 403 yet the backend has no access log. What should you check?

**A:** Proxy/WAF/authz policies and upstream attempts. A 403 can be generated legitimately by the proxy under policy, without proving the backend rejected or failed.

**Q4.** The backend returns 200 after 8 seconds, while the proxy times out waiting for headers at 5 seconds and returns 504. Is there a contradiction?

**A:** No. Direct and proxied paths use different deadlines. Compare request ID, upstream timings, SLOs, and why the backend is slow; do not blindly raise timeouts.

**Q5.** An LB pool has healthy B1 and unhealthy B2. Does a direct test to B1 represent the entire pool?

**A:** No. Identify the selected backend for the failing request, health checks, affinity, retries, and per-instance revisions.

**Q6.** Client connects to the proxy using TLS 1.3 successfully. Does that prove proxy-to-backend HTTPS also uses TLS 1.3?

**A:** No. The two TLS hops are independent. Proxy→backend may use TLS 1.2, an internal CA, a different SNI, or mTLS.

**Q7.** Proxy returns 404 for `/store/items/7`, while direct backend `/v1/items/7` returns 200. Suspect direction?

**A:** Path routing/rewrite between frontend and backend. Inspect the actual upstream URI and backend access logs before changing backend endpoints.

**Q8.** A gRPC call through the proxy gets HTTP/2 status 200 yet the client reports RPC failure. Why?

**A:** `grpc-status`/trailers may be non-zero, or stream/proxy handling failed. Inspect `grpc-status`, HTTP/2, trailers, and RPC logs, not just HTTP status.

**Q9.** Direct from a debug pod to a Pod IP works, while going via Service VIP fails. Can you conclude DNS is wrong?

**A:** Not yet. Service routing, EndpointSlice, readiness, `targetPort`, CNI/NetworkPolicy, or LB policy differ from direct pod access. Compare Service name, resolved VIP, endpoints, and rules.

**Q10.** Proxy returns 200 while direct backend currently returns 503. What could cause this?

**A:** Proxy may serve from cache, retry to another instance, or reply from its own health handler. Check cache hit, upstream attempts/addr, and backend state before concluding.

**Q11.** The backend sees a different source IP than the user's IP. Is that a bug?

**A:** Not necessarily. NAT/reverse proxies replace source IP; the backend sees the proxy IP. If client identity is needed, use normalized proxy metadata like `Forwarded`/`X-Forwarded-For` only via a trusted proxy chain.

**Q12.** Direct backend calls fail due to required mTLS client certificate while the proxy succeeds. Does that prove the backend is unhealthy?

**A:** No. The direct test lacks the required identity by design. Inspect the proxy's upstream mTLS logs and managed test credentials rather than copying private keys to a personal machine.

**Q13.** A unary gRPC RPC succeeds while a bidi stream fails after 60 seconds through the ingress. What should you inspect?

**A:** Stream/idle timeouts, deadlines, gRPC HTTP/2 flow control, keepalives, trailers/resets, and ingress/backend logs—not merely DNS or initial TLS handshake.

**Q14.** Does client-side `curl --resolve` always force a corporate forward proxy to connect to the pinned IP?

**A:** No. A forward proxy can resolve and pick targets itself. Verify the proxy path and actual peer; never disable mandatory proxy policies.

**Q15.** One client request shows multiple values in `upstream_status` ending with 200. What does that suggest?

**A:** The proxy likely retried or tried multiple upstream attempts. Correlate each upstream address/status/timing to uncover initial failures rather than assuming the entire pool is healthy from the final 200.

**Q16.** If HTTP/3 via proxy fails while HTTP/2 succeeds, does a successful TCP 443 check resolve the question?

**A:** No. HTTP/3 runs over QUIC/UDP 443; inspect the UDP path, QUIC listener, edge config, and actual negotiated protocol.

**End-of-lesson practical exercise:** In a lab or authorized test service, set up **one reverse proxy and at least two backends** (or use simulations/sanitized logs). Choose a safe GET endpoint and record baselines via the frontend and directly to each backend, preserving hostname/SNI/Host and path per each hop's contract. Reproduce or analyze three hypothetical faults: (1) wrong upstream port/SNI causing 502, (2) a slow backend causing 504 via proxy yet completing late directly, (3) one backend returning 500 in the pool while the other returns 200. For each scenario, build a **T1–T4, selected upstream, status/latency, log/capture** table and identify the **first step where the two paths diverge**. A passing conclusion distinguishes **proxy/policy differences**, **backend-specific errors**, **proxy→backend path failures**, **test non-equivalence**, and **items still needing verification**, without disabling TLS, bypassing WAF, or guessing production config changes.
