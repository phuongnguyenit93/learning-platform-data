# Comparing Host, SNI, and Source Address Across Forwarding Layers

## 1. One Hostname, Multiple Addresses, and Multiple Meanings of "Client"

Users visit `https://app.example.test/orders`. From browsers, the page works for most employees yet returns `404` or `421 Misdirected Request` for certain VPN machines. Operations sees DNS resolve to the right address and TCP/443 connect cleanly, yet backend logs record `remote_addr=10.0.2.20` instead of the user's IP. During the same window, the ingress logs `Host=app.example.test` while TLS SNI is `backend.internal.example.test`.

This **is not necessarily contradictory data**. A request can traverse multiple chained connections. Each connection has its own source/destination IP addresses; each TLS establishment can carry **its own SNI**; and each HTTP request can carry a **`Host`** (HTTP/1.1) or **`:authority`** (HTTP/2, HTTP/3) differing from the name used to dial the upstream.

In the **Proxies and Load Balancing** chapter of the **NETWORK_TROUBLESHOOTING** module, the job is not tweaking DNS, opening firewalls, or swapping certificates whenever a value looks unexpected. The job is **drawing hop boundaries, collecting evidence from both sides, and identifying which value is used for routing, TLS authentication, logging, or authorization**.

### Lesson Objectives

After this lesson, you can:

1. Distinguish **DNS hostname/target IP**, **TCP/UDP source address**, **TLS SNI**, **HTTP Host/`:authority`**, and **forwarded client identity**.
2. Describe how these values transform across L4 load balancers, L7 reverse proxies, CDNs, ingress, service meshes, NAT, and forward proxies.
3. Use `dig`, `curl --resolve`, `curl --connect-to`, `openssl s_client`, DevTools, logs, and packet captures to cross-check the exact hop.
4. Understand `X-Forwarded-For`, `Forwarded`, `X-Real-IP`, `X-Forwarded-Host`, and `X-Forwarded-Proto` along with their trust limits, and distinguish them from **PROXY protocol**.
5. Investigate virtual host bugs, certificate/SNI issues, wrong host/scheme redirects, `400/404/421/502`, and IP allowlists or rate limiters seeing the wrong client.
6. Write reports anchored with **timestamps, source/destination IP:port, Host, SNI, trace ID, upstream, and DNS/TCP/TLS/HTTP outcomes** instead of guessing causes.

> **Safety conventions:** `app.example.test` and `backend.internal.example.test` are illustrative names; `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` are documentation ranges. Private `10.0.0.0/8` IPs in diagrams are purely internal examples. Do not expect them to respond. Measure only on authorized infrastructure, use non-mutating GET/health requests, redact tokens/cookies, and never disable TLS verification "for a quick check".

## 2. Five Fields to Keep Separate

| Field / Identifier | Which Layer? | Who Emits or Selects It? | What Is It Used For? |
| --- | --- | --- | --- |
| **Hostname / target IP from DNS** | DNS and target selection | Resolver/client, DNS policy, and endpoint selection | Determines which IP the client attempts to connect to; may involve multiple A/AAAA, CDN, VIP |
| **Connection source IP:port** | IP/TCP or UDP | Sending endpoint; may be SNAT/NATed | Firewall, return path, connection tracking, direct peer logs |
| **TLS SNI (`server_name`)** | TLS ClientHello on one TLS connection | TLS client on that hop | Selects certificate/TLS virtual server or policy; not automatically HTTP Host |
| **HTTP/1.1 Host; HTTP/2, HTTP/3 `:authority`** | HTTP request | HTTP client on that hop, or proxy building upstream request | Selects virtual host, app route, URL construction, tenant resolution |
| **Forwarded source address** | Proxy metadata/header or PROXY protocol | A configured intermediate hop | Attributing original client, logging, IP allowlist/rate-limit given a trust boundary |

The question "What is the client's IP?" **has no single answer without specifying the vantage point**:

- At the CDN edge, the TCP peer may be the client's public IP or an egress NAT/VPN.
- At internal ingress, the TCP peer may be the CDN/LB itself.
- At the backend, the TCP peer is usually the ingress/service mesh IP.
- `X-Forwarded-For` may hold a proxy-recorded list of addresses, yet **is not automatically trustworthy**.
- A request ID across edge/backend proves the same request only if the system consistently propagates and logs it.

### 2.1. Host Is Neither SNI Nor the DNS Address

Suppose:

~~~text
URL entered by client:  https://app.example.test/orders
DNS A returns:          203.0.113.10
TCP destination:        203.0.113.10:443
TLS SNI:                app.example.test
HTTP/1.1 Host:          app.example.test
~~~

In simple cases, URL hostname, SNI, and Host **coincide**. Yet coincidence is **common behavior**, not a law forcing every layer to match. A reverse proxy may use SNI `backend.internal.example.test` to verify the upstream certificate while sending HTTP `Host: app.example.test` so the backend routes by tenant.

### 2.2. Never Call a Header Source the TCP Source

A backend may log:

~~~text
tcp_peer=10.0.2.20
x_forwarded_for="198.51.100.25, 10.0.1.10"
forwarded_proto="https"
http_host="app.example.test"
~~~

`tcp_peer` is the direct peer of the backend's socket. `X-Forwarded-For` is **content declared by HTTP hops**, spoofable without trust boundaries. You cannot infer a physical client or user IP purely from an arbitrary header.

## 3. Path Diagram and Per-Hop Transformations

Suppose a request traverses:

~~~mermaid
flowchart LR
    C["Client / VPN egress<br/>198.51.100.25:53142"] -->|"TLS SNI app.example.test<br/>HTTP Host app.example.test"| E["CDN / edge<br/>203.0.113.10:443"]
    E -->|"TLS to ingress<br/>SNI ingress.internal.example.test"| I["Ingress L7<br/>10.0.2.20:443"]
    I -->|"TLS to backend<br/>SNI backend.internal.example.test"| B["Backend API<br/>10.0.3.31:8443"]
    E -. "XFF set from verified peer" .-> I
    I -. "Forwarded metadata + request ID" .-> B
~~~

Detailed walk-through for one flow (assuming edge and ingress **terminate TLS and open new connections**):

| Hop | Source → Destination Socket | SNI on New TLS Connection | Host/`:authority` Seen After TLS | Client Address Stored as Metadata |
| --- | --- | --- | --- | --- |
| Client → Edge | `198.51.100.25:53142 → 203.0.113.10:443` | `app.example.test` | `app.example.test` | No trusted proxy header yet |
| Edge → Ingress | `10.0.1.10:46400 → 10.0.2.20:443` | `ingress.internal.example.test` | `app.example.test` if edge preserves Host | Edge sets `X-Forwarded-For: 198.51.100.25` |
| Ingress → Backend | `10.0.2.20:51111 → 10.0.3.31:8443` | `backend.internal.example.test` | `app.example.test` if ingress preserves Host | Ingress may append `10.0.1.10` per trust policy |

Here, the backend sees **TCP source `10.0.2.20`**, completely normal since the connection came from the ingress. The backend can trace the request back to the user via `X-Forwarded-For` or equivalent metadata **only if the proxy chain is trusted and properly configured**.

A valid variation: the ingress may **rewrite HTTP Host to the backend name** instead of keeping `app.example.test`, or terminate TLS only at the edge and speak plain HTTP internally. Always **read each hop's config and logs** rather than filling diagram gaps with guesses.

### 3.1. "Who Can See What" by TLS Termination

| Intermediary Type | Reads HTTP Host/Headers? | Sees TLS SNI? | Possible Source IP at Backend |
| --- | --- | --- | --- |
| Router/NAT forwarding packets | Cannot read HTTP under normal TLS | Can observe un-ECHed ClientHello SNI if inspecting | Post-NAT IP; may stay client IP if no SNAT |
| L4 LB TCP pass-through | No plaintext HTTP payload if not terminating TLS | May inspect TLS ClientHello to route on unencrypted SNI | LB IP if proxied/SNATed; or client IP if preserve-source/DSR |
| L7 reverse proxy terminating TLS | Yes, after TLS terminates | Knows SNI of client → proxy session | Usually proxy IP on new connection |
| CDN TLS termination | Yes | Knows SNI to edge per TLS/ECH rules | Usually edge/CDN IP on upstream connection |
| Service mesh sidecar | Depends on TLS/mTLS and protocol handling | Knows SNI of connections terminated/initiated by sidecar | Depends on redirection/NAT and mesh mode |

**Not every L4 LB "hides the source IP".** Some preserve original source addresses or use Direct Server Return; some SNAT; some use PROXY protocol. To know for sure, check sockets/captures at the backend.

## 4. How Are HTTP Host and `:authority` Used for Routing?

### 4.1. HTTP/1.1 Host

A typical HTTP/1.1 request:

~~~http
GET /orders HTTP/1.1
Host: app.example.test
User-Agent: diagnostic-client
~~~

`Host` is part of the HTTP request; virtual-hosting servers select the site/application from this value. `Host` may include a **port** when non-default, e.g., `Host: app.example.test:8443`. Never include scheme or path in `Host`, such as `Host: https://app.example.test/orders`.

Servers may also define a **default vhost** when `Host` matches no specific config. Thus TCP/443 and TLS succeeding while HTTP returns 404 from the default server is a completely plausible scenario.

### 4.2. HTTP/2 and HTTP/3 Use `:authority`

HTTP/2 and HTTP/3 use the `:authority` pseudo-header to convey request authority:

~~~text
:method: GET
:scheme: https
:authority: app.example.test
:path: /orders
~~~

Some tools display this as "Host" for convenience, yet protocol details differ from HTTP/1.1. In HTTP/2 a `Host` header can also appear; **never supply conflicting `Host` and `:authority` values**, which causes inconsistent routing/validation or policy rejection.

When troubleshooting gRPC over HTTP/2, `:authority` is often critical for virtual hosts, proxy routing, and SNI/certificates; a backend's health RPC may pass while another gRPC method routes wrongly. Record gRPC service/method, HTTP/2 `:authority`, TLS peer, and `grpc-status`.

### 4.3. Host/`:authority` Can Differ from TLS SNI

Valid cases or cases needing verification:

- Reverse proxy **re-encrypts** TLS to upstream using the backend certificate's hostname while **preserving public Host** for the app.
- Client connects to a proxy or CDN and selects the HTTP origin via `:authority` inside a TLS session authenticated with the edge.
- HTTP/2 connection coalescing reuses one TLS connection across multiple origins when client/server/certificate/policy permit.
- Misconfiguration sends tenant A's Host to tenant B's TLS virtual server; proxy/server may return `421 Misdirected Request` or serve the wrong vhost.

**Do not treat Host ≠ SNI as an automatic bug.** Determine which layer needs the public host, which must validate the upstream certificate, and whether policy requires them to match. Conversely, do not ignore mismatches on public connections when design mandates one virtual server per host.

### 4.4. Failures Commonly Tied to Virtual Hosts

| Symptom | Hypothesis | Must Prove |
| --- | --- | --- |
| TCP/TLS OK, HTTP 404 default page | Host/`:authority` does not match vhost/route | Read `Host` received at exact TLS terminator and routing logs |
| HTTP `421 Misdirected Request` | Connection/authority mismatches origin server or route | Compare SNI, `:authority`, HTTP/2 reuse, cert/virtual host |
| HTTP 400 Bad Request | Invalid/conflicting `Host` or proxy policy | Read rule logs and inbound request; do not guess from status alone |
| Redirect `Location` points to internal host | Proxy failed to pass external host/proto; app built URL from upstream | Compare `Host`, `Forwarded`/XFH/XFP, backend config |
| 502 Bad Gateway | Upstream connect/TLS/route error; possibly wrong upstream Host/SNI | Compare upstream TCP/TLS, SNI, cert, Host, status/reason |

## 5. TLS SNI: Selects the Certificate, Does Not Verify HTTP Host

### 5.1. Where Does SNI Appear?

SNI (*Server Name Indication*) is typically sent by the TLS client inside **ClientHello** to name the server it wants to reach, allowing one IP:port to serve multiple certificates or virtual servers. Servers can use SNI to choose certificate, policy, route, or backend. Only after TLS finishes is the HTTP request sent over the **encrypted channel**.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as TLS terminator / edge
    participant A as HTTP application
    C->>E: TCP SYN, SYN-ACK, ACK
    C->>E: TLS ClientHello (SNI = app.example.test if present)
    E-->>C: Certificate / TLS handshake
    Note over C,E: TLS authenticated and encrypted
    C->>E: HTTP request Host / :authority (encrypted)
    E->>A: HTTP request after decryption and routing
    A-->>E: HTTP response
    E-->>C: Encrypted HTTP response
~~~

SNI **does not by itself prove** the URL typed by the user or the hostname used by the subsequent HTTP request. Servers must validate certificate hostnames and routing per design; applications must handle untrusted `Host` values safely per security rules.

### 5.2. A TLS Connection May Lack Visible SNI

- Older clients or tests using IP literals may omit SNI hostnames.
- HTTP/2 coalescing can reuse an already-authenticated TLS session and send `:authority` for another covered origin.
- **Encrypted ClientHello (ECH)** protects inner SNI so passive observers see only outer ECH metadata. Do not conclude "client failed to send right SNI" just because a pcap does not display the real name.
- QUIC/HTTP/3 also embeds TLS 1.3 inside QUIC; captures and handshake decoding differ from TLS over TCP.

Read logs at the endpoint **actually terminating TLS**. Middleboxes unable to decrypt cannot read HTTP Host from standard TLS captures; outer SNI may also differ from the application target under ECH.

### 5.3. SNI on Each Re-Encryption Hop Is Independent

If a CDN terminates client TLS and opens new TLS to the ingress, the **CDN → ingress** SNI is whatever the CDN/proxy is configured to send—not automatically inherited from the client's ClientHello. Likewise ingress → backend uses its own SNI matching the upstream certificate.

To prove "backend SNI is wrong", measure/log **the ingress → backend hop**, not a user-side pcap inspecting client → CDN SNI.

## 6. Source IP Changes via SNAT, Proxies, and Return Paths

### 6.1. Distinguishing DNAT and SNAT

- **DNAT** rewrites the **destination** IP/port of a flow, e.g., VIP `203.0.113.10:443` translated to backend `10.0.3.31:443`.
- **SNAT** rewrites the **source** IP/port of a flow, e.g., proxy/VPN gateway sends packets with its own source IP instead of the original client's IP.
- **Full proxy** opens a brand-new connection: the backend sees the **proxy's** source IP:port even without simple NAT-gateway SNAT rules.

Infrastructure may combine several mechanisms. Thus `remote_addr` on the backend can be a proxy IP, egress NAT IP, or client IP depending on deployment.

### 6.2. Source IP:port Identifies a Flow, Not Just an IP

To correlate firewall NAT and logs, record **protocol, source IP:port, destination IP:port, timestamp, direction, and zone/VRF**. One egress NAT IP can represent thousands of users; IP alone cannot isolate a single request.

~~~text
Client before NAT:
  10.24.8.15:52341 -> 203.0.113.10:443

Internet after egress NAT:
  198.51.100.25:61003 -> 203.0.113.10:443

Edge sees peer:
  198.51.100.25:61003
~~~

To tie a flow back to the real client, you need **contemporaneous NAT mapping logs** or trusted VPN infrastructure metadata—not merely the Internet IP seen by the edge.

### 6.3. IPv4/IPv6 and Anycast Can Also Skew Comparisons

A hostname may have both A and AAAA records; Happy Eyeballs or resolver policy may pick IPv4 in test A and IPv6 in test B. CDN anycast can also route the **same IP** to different POPs depending on source location/BGP.

When comparing errors by source, record `remote_ip`, address family, VPN, and edge/POP/route ID if available. "Curling the same hostname" does not guarantee two clients hit the same IP, POP, or backend.

## 7. Forwarding Original Client Addresses: `X-Forwarded-For` and `Forwarded`

### 7.1. Common Headers

| Header | Intended Meaning | Caveat |
| --- | --- | --- |
| `X-Forwarded-For` | List of client and proxy addresses traversed | No single universal standard across all stacks; clients can forge if edge fails to strip |
| `Forwarded` | Standardized header with `for`, `by`, `host`, `proto` parameters | Must parse syntax/values, proxy chain, and trust; never "trust all" |
| `X-Real-IP` | Often used to carry one client IP by proxy convention | Offers zero security if accepted directly from the Internet |
| `X-Forwarded-Host` | Host proxy declares client requested | Can affect redirects/absolute URLs; Host spoofing risk |
| `X-Forwarded-Proto` | Client scheme observed by proxy, usually `https` | Trusting forged headers causes wrong redirects/cookies |
| CDN vendor headers | E.g., proprietary client IP metadata emitted by edge | Trust only when requests actually arrive from **trusted proxy IP ranges** per provider contract |

Example:

~~~http
GET /orders HTTP/1.1
Host: app.example.test
X-Forwarded-For: 198.51.100.25, 10.0.1.10
X-Forwarded-Host: app.example.test
X-Forwarded-Proto: https
X-Request-ID: 7b91d4d0-example
~~~

Suppose the edge directly accepts peer `198.51.100.25`, **strips any client-sent XFF**, and sets `X-Forwarded-For: 198.51.100.25`. The ingress accepts from edge `10.0.1.10` and appends that trusted peer address. The backend receives the chain above. Only by knowing both hops and how they handle headers can you interpret each entry.

### 7.2. Leftmost Value Is Not Automatically Trustworthy

A malicious client can send:

~~~http
X-Forwarded-For: 127.0.0.1
~~~

If the edge merely **appends** without stripping untrusted input headers, the backend receives:

~~~text
X-Forwarded-For: 127.0.0.1, 198.51.100.25, 10.0.1.10
~~~

Blindly picking the **leftmost IP** as "original client" enables allowlist bypass, rate-limit evasion, or log poisoning. You need a **trusted proxy chain**: verify the direct socket peer is a trusted proxy, walk backward from trusted hops per platform rules, and **discard unverified client-supplied claims**.

**Network identifier does not equal user identity.** Even a valid client IP may be an office NAT, VPN, ISP CGNAT, or proxy; user authorization must still rely on proper authentication and authorization.

### 7.3. The `Forwarded` Header Has Its Own Syntax

Illustrative example:

~~~http
Forwarded: for=198.51.100.25;proto=https;host=app.example.test
~~~

`for`, `proto`, and `host` carry hop-declared values. IPv6 has specific quoting/syntax rules, and multi-hop lists contain comma-separated elements. Never roll a custom parser that splits on a comma and picks an element for auth/allowlists. Use a battle-tested parser and accept headers only from trusted proxies.

### 7.4. PROXY Protocol Differs from HTTP Forwarded Headers

**PROXY protocol** (text-based v1 or binary v2) lets a proxy/LB pass original connection address metadata to an upstream **at the very start of the connection stream**. Illustrative v1 example:

~~~text
PROXY TCP4 198.51.100.25 10.0.3.31 61003 443
~~~

This **is not an HTTP header**. A PROXY v1 line must be sent **before protocol data on that upstream connection** when the backend is configured to accept it. PROXY v2 is binary, unreadable as HTTP text. In TCP+TLS architectures, the PROXY header precedes the **TLS ClientHello** on the PROXY-enabled backend hop.

If the upstream **does not support or enable PROXY protocol** yet the LB prepends `PROXY ...`, the TLS/HTTP listener may log "invalid TLS record", handshake failure, or HTTP 400. Conversely, if the upstream requires PROXY protocol yet the LB omits it, stream parsing also fails.

PROXY protocol preserves connection metadata within supporting architectures; **it does not authenticate real clients**, and must never be accepted from arbitrary Internet sources. Permit connections only from trusted LBs/proxies, and ensure listener and protocol modes match on both ends.

## 8. Client-Side Checks: Controlled Measurements of DNS, Host, and SNI

### 8.1. Verify DNS and Actual Connected IP

~~~bash
# Linux/macOS with dig
dig app.example.test. A
dig app.example.test. AAAA

# Linux, OS NSS path when appropriate
getent ahosts app.example.test

# Curl recording destination IP, HTTP version, status code, and timings
curl --noproxy '*' --connect-timeout 5 --max-time 15 \
  -sS -o /dev/null \
  -w 'remote=%{remote_ip} http=%{http_version} status=%{response_code} dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s first=%{time_starttransfer}s total=%{time_total}s\n' \
  https://app.example.test/health
~~~

`dig` does not necessarily follow the same resolver path as browsers/apps; curl may pick a different A or AAAA record and may also use a proxy. `--noproxy '*'` intentionally tests the **direct path**: if users actually traverse a corporate proxy, also measure along that proxy path before concluding.

### 8.2. Keep URL Hostname While Pinning an IP: `curl --resolve`

~~~bash
# Use only authorized service IPs
curl --noproxy '*' --resolve app.example.test:443:203.0.113.10 \
  -v https://app.example.test/health
~~~

This test typically:

- Connects to **IP `203.0.113.10`** for the specified host/port;
- Keeps URL hostname `app.example.test` for SNI, HTTP Host/`:authority`, and certificate verification;
- Bypasses normal DNS IP selection **for this test**, useful when comparing two edges;
- Leaves OS and other application DNS configurations untouched.

**Do not use** `curl https://203.0.113.10 -H 'Host: app.example.test'` as an equivalent default: with an IP literal URL, TLS SNI and certificate verification may no longer use `app.example.test`. If the handshake fails, you may merely be measuring **the SNI/verification mismatch introduced by your test**.

### 8.3. Keep URL SNI, Test a Different Host in Lab

~~~bash
# Intentional Host/SNI divergence test on an authorized test endpoint
curl --noproxy '*' --http1.1 \
  --resolve app.example.test:443:203.0.113.10 \
  -H 'Host: tenant-b.example.test' \
  -v https://app.example.test/health
~~~

On this new HTTP/1.1-over-HTTPS request, the URL stays `app.example.test` so TLS SNI/certificate verification follow the URL hostname, while HTTP `Host` is overridden to `tenant-b.example.test`. The reply may be a default site, 400, 404, 421, or policy-specific; **there is no single mandatory status**.

This is an **intentional mismatch test** to find which layer reads Host vs SNI. Run it only on virtual hosts/tenants you control; never send mismatched Hosts to out-of-scope websites. Do not present this output as typical browser behavior if browsers never emit such mismatched requests.

In HTTP/2, `Host` from curl flags may be mapped to `:authority` depending on client build/mechanics. Check `--http2`, actual negotiated protocol, and `:authority` logs at the HTTP terminator rather than relying on the HTTP/1.1 example above.

### 8.4. Connect to Another Endpoint While Preserving Original URL

~~~bash
# Connect via specified edge host while URL/certificate identity remains app.example.test
curl --noproxy '*' \
  --connect-to app.example.test:443:edge-test.example.test:443 \
  -v https://app.example.test/health
~~~

`--connect-to` changes the **connection target** (host/port) without altering the URL hostname used for TLS SNI, certificate verification, and HTTP authority. `--resolve` overrides name→IP mapping, while `--connect-to` swaps the endpoint; both are useful only when you understand the exact address/route under test.

If `edge-test.example.test` fails resolution or is unauthorized to serve the original URL, the test fails due to test setup rather than a general network fault. Document endpoint/cert/Host alongside timestamp and proxy path.

### 8.5. Windows: Minimal Control Commands

~~~powershell
Resolve-DnsName app.example.test -Type A
Resolve-DnsName app.example.test -Type AAAA

# TCP connect; checks neither Host nor SNI
Test-NetConnection -ComputerName app.example.test -Port 443

# curl.exe avoids aliases in older PowerShell
curl.exe --noproxy "*" --resolve app.example.test:443:203.0.113.10 -v https://app.example.test/health
~~~

`Test-NetConnection` succeeding proves only **a TCP connect to the selected host/port**, not certificates, Host/`:authority` routing, backend responses, or forwarded client IP correctness.

## 9. Testing TLS SNI Independently with OpenSSL

On systems with `openssl s_client`:

~~~bash
# Test TLS to a specific IP, requesting SNI and verifying certificate hostname
openssl s_client -connect 203.0.113.10:443 \
  -servername app.example.test \
  -verify_hostname app.example.test -brief </dev/null
~~~

The goal is separating **did TCP connect? did TLS handshake finish? is the certificate valid for the hostname?** from HTTP Host routing.

**Two options with distinct roles:**

- `-servername app.example.test` requests sending that SNI (where supported).
- `-verify_hostname app.example.test` enforces OpenSSL certificate identity verification for that name.

They are not synonymous. Across OpenSSL versions, error formatting, exit codes, and `-brief` differ; inspect verify return codes and check tool version. With internal CAs, provide the valid trust store per policy; **never skip certificate verification to call TLS "working"**.

If opening `openssl s_client` to type HTTP manually, requests must follow the negotiated protocol syntax. A raw TLS connection **does not automatically speak HTTP/2 frames**; to test HTTP Host/routing cleanly, use `curl` and check `http_version`.

### 9.1. Comparing With and Without SNI in a Lab

Some OpenSSL versions support `-noservername` to omit SNI. If the device returns a default certificate or refuses service, that can be intended behavior. Never declare "the server is broken" simply because a **no-SNI** test fails when browsers send valid SNI.

### 9.2. When Certificate Is Valid Yet HTTP Still Fails

If `openssl s_client` with SNI `app.example.test` returns a valid chain and hostname match while `curl` to that URL returns `404`, this separates:

1. TLS virtual server/certificate **appears valid** in the test.
2. HTTP routing, Host/`:authority`, path, auth, or backend **may still be wrong**.
3. Collect L7 logs, vhost matching, upstream status, and request IDs.

Conversely, if TLS fails to connect or cert mismatches, do not prioritize editing HTTP Host before resolving certificate/SNI/endpoint issues.

## 10. Inspecting Each Boundary with Logs and Captures

### 10.1. Minimum Fields to Log

Example observation table needed at **every hop performing TLS/HTTP termination**:

| Field | Question It Answers |
| --- | --- |
| Timestamp with timezone | Which time window does the request belong to? |
| Connection peer source IP:port | Who connected directly to this hop? |
| Local destination IP:port / listener | Which VIP, interface, and port received packets? |
| Received TLS SNI | Which TLS name did the client of **this hop** ask for? |
| HTTP Host and/or `:authority` | Which HTTP origin did this hop's client send? |
| Raw XFF/Forwarded + computed trusted client IP | Actual headers and how the proxy computed client identity |
| Request ID / trace ID | Ties requests across edge/ingress/backend |
| HTTP status and upstream status | Did the error originate at proxy or upstream? |
| Upstream address, outbound TLS SNI | Which backend did the proxy dial and verify? |
| TCP/TLS/response timings | Delay in connect, handshake, or waiting on upstream? |

Not every platform exposes every field. Mark "unknown/not logged" when absent; **never equate outbound SNI with inbound Host automatically**.

### 10.2. NGINX: Illustrative Read-Only Logging for Host, SNI, and Peer

This is a **config illustration to understand fields**, not a directive to modify production:

~~~nginx
log_format routing_trace
  '$time_iso8601 id=$request_id '
  'peer=$remote_addr host=$host raw_host="$http_host" '
  'tls_sni="$ssl_server_name" '
  'xff="$http_x_forwarded_for" '
  'xfh="$http_x_forwarded_host" xfp="$http_x_forwarded_proto" '
  'status=$status upstream=$upstream_addr upstream_status=$upstream_status '
  'request_time=$request_time upstream_time=$upstream_response_time';

access_log /var/log/nginx/routing-trace.log routing_trace;
~~~

Interpretation:

- `$remote_addr` is NGINX's client address **as configured by the `realip` module**; it may be the proxy IP or rewritten from a trusted header.
- `$http_host` is the raw `Host` header NGINX received in the HTTP request; `$host` applies selection/normalization/fallback rules and can differ from `$http_host`, especially with ports or missing Host.
- `$ssl_server_name` is the TLS SNI of the **inbound connection to NGINX** when NGINX terminates TLS, not the SNI NGINX sends upstream.
- `$http_x_forwarded_for` is the raw XFF header received; **not automatically a verified client IP**.
- `$upstream_addr` reveals which upstream endpoint the proxy used, helping pinpoint the real backend/route.

If NGINX runs stream-layer TLS pass-through **without terminating TLS**, HTTP location logging above does not apply to encrypted HTTP payloads. Inspect logs from the matching listener/module.

### 10.3. What Can and Cannot Packet Captures Reveal?

~~~bash
# On Linux on an authorized interface, max 150 packets
sudo tcpdump -ni eth0 -tttt -c 150 \
  'host 203.0.113.10 and tcp port 443'
~~~

Captures usually show:

- **Source and destination** IP/ports at the capture point, SYN/SYN-ACK/ACK, FIN/RST;
- TCP retransmissions, timing, and packet direction;
- Observable TLS handshake details if supported by capture/decoder (e.g., un-ECHed ClientHello SNI);
- 5-tuple changes across NAT if captured on both sides.

TLS captures **cannot directly read HTTP Host/`:authority`** inside encrypted data. To verify Host, use logs at the TLS terminator or DevTools/HTTP client logs; never treat "pcap didn't show Host" as "Host wasn't sent".

With HTTP/3/QUIC on UDP/443, SNI, HTTP authority, and capture mechanics differ from TCP/TLS. Use QUIC endpoint logs/qlogs, protocol/version, TLS/ECH behavior, and edge access logs; never run a `tcp port 443` filter and claim HTTP/3 has zero traffic.

### 10.4. Correlating Across NAT Using Both Source and Destination

~~~text
Client:      10.24.8.15:52341 -> 203.0.113.10:443
VPN/NAT:     198.51.100.25:61003 -> 203.0.113.10:443
Edge TCP:    peer=198.51.100.25:61003
Edge HTTP:   Host=app.example.test, SNI=app.example.test
Backend TCP: peer=10.0.2.20:51111
Backend HTTP: XFF=198.51.100.25,10.0.1.10
~~~

To accurately link a user to a backend request, map `10.24.8.15:52341 ↔ 198.51.100.25:61003` in NAT logs, match the edge request ID, and follow hop by hop. A shared egress IP alone cannot single out an individual; respect data-handling policies and log access boundaries.

## 11. Troubleshooting Re-Encrypting Reverse Proxies: Outbound TLS SNI and HTTP Host

Suppose ingress accepts `https://app.example.test` and dials an HTTPS upstream whose certificate is `backend.internal.example.test`. Two independent decisions:

1. Which **forwarded HTTP Host** should the backend see to route to the right app?
2. Which **outbound TLS SNI and hostname verification** validate the upstream properly?

Illustrative NGINX example:

~~~nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    # Managed frontend certificate here (illustrative paths)
    ssl_certificate     /etc/nginx/tls/public.crt;
    ssl_certificate_key /etc/nginx/tls/public.key;

    location / {
        # Preserve original HTTP virtual host if backend expects it
        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Host app.example.test;
        proxy_set_header X-Forwarded-Proto https;

        # At the Internet trust boundary, set source from verified peer.
        # Across other trusted proxy chains, append/sanitize rules must be tailored.
        proxy_set_header X-Forwarded-For $remote_addr;

        proxy_pass https://backend.internal.example.test:8443;

        # Outbound TLS uses upstream cert name, which may DIFFER from HTTP Host
        proxy_ssl_server_name on;
        proxy_ssl_name backend.internal.example.test;
        proxy_ssl_verify on;

        # Configure appropriate CA trust for backend certificate on real systems.
    }
}
~~~

**This illustrates semantics, not a copy-paste production config.** Certificates/trust, allowlists, forwarded headers, upstream load balancing, and request IDs must be engineered per system. Notably, if `$remote_addr` was rewritten by `realip` from a trusted chain, it may no longer reflect the raw TCP peer; never treat it as unspoofable without knowing `realip` settings.

### 11.1. When the Upstream Expects a Different Host

Some backends serve only virtual host `backend.internal.example.test`. Preserving `Host: app.example.test` may return 404; check the backend's route contract and send the matching upstream Host if required. Yet if the app builds redirects or cookies from `Host`, switching to an internal hostname can leak internal URLs or break redirects.

Thus changing `Host` is not a universal "404 cure-all". Verify:

- Does the backend route on public host or internal host?
- Which names is the upstream TLS certificate valid for?
- Does the app trust `X-Forwarded-Host`/`Forwarded host` only from trusted proxies?
- Does the app know the user's real scheme is HTTPS even if receiving internal plain HTTP?
- Do multiple tenants share the backend, and how is Host injection prevented?

### 11.2. Missing Outbound SNI or Skipping Certificate Verification

If the ingress speaks HTTPS upstream without sending SNI, an upstream shared VIP may return a **default certificate** or wrong route. If the ingress disables hostname verification, the handshake succeeds while losing upstream authentication. When 502s stem from certificate mismatches, never "fix" by turning off verification; fix **SNI, name verification, CA trust, and upstream DNS/endpoint** per design.

### 11.3. Wrong Host/Scheme During HTTP → HTTPS Redirects

A request reaches the CDN over HTTPS, yet the upstream app sees HTTP because CDN/ingress terminated TLS and forwarded cleartext HTTP internally. If the app is not configured to trust the proxy's `X-Forwarded-Proto`, it loops redirects:

~~~text
Browser HTTPS -> Edge TLS -> App sees HTTP -> returns 301 HTTPS
Browser HTTPS -> Edge TLS -> App sees HTTP -> returns 301 HTTPS
...
~~~

Conversely, if the app trusts `X-Forwarded-Proto: https` from **any Internet client**, it can be spoofed. Configure **trusted proxy addresses/hop counts**, and record the true `scheme` at each hop.

## 12. L4 Pass-Through, SNI Routing, and PROXY Protocol

### 12.1. TLS Pass-Through: LB Does Not Know HTTP Host

In TCP pass-through, an L4 LB forwards TLS bytes without terminating. It can choose backends by VIP/port and sometimes inspect ClientHello for unencrypted SNI. Yet HTTP Host/`:authority` is encrypted **inside TLS**, readable only by the TLS-terminating backend.

~~~mermaid
flowchart LR
    C["Client TLS SNI app.example.test"] --> L["L4 LB<br/>TCP pass-through"]
    L --> B1["Backend A terminates TLS<br/>reads Host post-handshake"]
    L --> B2["Backend B terminates TLS<br/>reads Host post-handshake"]
~~~

With **ECH**, an intermediary sees only the outer ClientHello info by design, not necessarily the true origin SNI for routing. Verify client/edge ECH capabilities and routing architecture rather than blaming a capture as showing "empty SNI".

### 12.2. Preserve Client IP, SNAT, or PROXY Protocol

Three options that are not synonymous:

- **Preserve source IP / DSR / routed mode:** backend sees the real client address on TCP peer per topology/return-path design.
- **SNAT / full proxy:** backend sees the LB/proxy IP and must rely on trusted metadata if the original address is needed.
- **PROXY protocol:** prepends original IP metadata at the start of the upstream connection stream; backend must enable the matching parser and accept connections only from trusted LBs.

If the LB sends binary PROXY v2 to a TLS listener not expecting PROXY, the server may log `wrong version number` or handshake failure even when DNS and TCP work. To troubleshoot, inspect the first bytes of the upstream connection **in a lab/authorized vantage** alongside listener configs; never flip LB backend protocols blindly in production.

### 12.3. When Should PROXY Protocol Be Logged?

On PROXY-protocol-enabled listeners, logs typically separate:

- **Real TCP peer/source:** LB IP;
- **Proxied client address:** address declared by LB in the PROXY header;
- **Listener TLS SNI:** name from TLS ClientHello after stripping the PROXY prefix;
- **HTTP Host:** visible only after TLS termination.

If the platform maps the proxied client into `remote_addr`, also log the original TCP peer if possible. Never use an ambiguously defined "remote" field as proof of the original IP.

## 13. Health Checks and Routing: Why Probes Stay Green While User Requests Fail

Load balancers may probe backends via:

- TCP connect to IP:port, **with no Host or SNI**;
- TLS handshake with a default hostname/SNI;
- HTTP `GET /health` with an LB-supplied Host;
- HTTPS health check with SNI and Host differing from user requests;
- gRPC Health Checking with a specific `:authority` or service name.

A "healthy" status verifies **only that exact configured probe**.

### Example Explainable Contradiction

~~~text
LB health:
  TCP to 10.0.3.31:8443 -> success
  Host: backend.internal.example.test
  SNI: backend.internal.example.test
  GET /health -> 200

User request:
  Host: app.example.test
  SNI at frontend: app.example.test
  Ingress to backend SNI: backend.internal.example.test
  GET /orders -> 404
~~~

This is **not contradictory**: the health check hits a different route/host/path. Check the Host forwarded by the proxy against the backend's contract; health 200 does not prove the `/orders` vhost is configured properly.

### 13.1. Health Checker Source IP Can Differ from Client

Backend firewalls may allow the LB health checker's IP while denying a different proxy dataplane IP, or health checks may traverse a separate management plane/zone. When health is green yet requests return 502, compare **source IP:port, destination, SNI, Host, route, and timestamp** of health checks vs real traffic instead of relying on "backend is pingable".

## 14. Boundary-Based Isolation Workflow

~~~mermaid
flowchart TD
    A["Record URL, source, time, HTTP/gRPC symptom"] --> B["DNS A/AAAA and actual IP/POP client connects to"]
    B --> C["Client -> edge: TCP/QUIC, TLS SNI, certificate"]
    C --> D{"TLS/transport to edge succeeded?"}
    D -->|No| E["DNS/IP/route/ACL, TLS SNI, cert, and edge listener"]
    D -->|Yes| F["Edge HTTP Host/:authority, route, status, request ID"]
    F --> G{"Did edge send request upstream?"}
    G -->|No| H["Rule/vhost/host validation, cache, auth, WAF, redirect"]
    G -->|Yes| I["Upstream source/dest IP, outbound TLS SNI, forwarded Host"]
    I --> J{"Did backend receive and serve right route?"}
    J -->|No| K["PROXY protocol, upstream TLS, backend vhost, source allowlist"]
    J -->|Yes| L["App logic, HTTP/gRPC status, dependency, timeout"]
    E --> M["Single-variable control test, verify at boundary"]
    H --> M
    K --> M
    L --> M
    M --> N["Evidenced conclusion, approved change, re-measure"]
~~~

### Step 1 — Record Full User-Visible Details

A good ticket:

> Between 09:00–09:15 (UTC+7), VPN users opening `https://app.example.test/orders` receive 421 on 4/20 requests. Clients use IPv6, Host/`:authority` `app.example.test`, edge POP B; LAN users on IPv4 edge POP A see no errors. Compare SNI, routing, and connection reuse on POP B.

A poor ticket: "Proxy host broken." It states no origin, source, endpoint, status, path, or timestamp.

### Step 2 — Identify the Client's Real Endpoint

- Collect DNS A/AAAA and the `remote_ip` used by the HTTP client.
- Record source network, VPN, corporate proxy, and IPv4/IPv6 family.
- Verify TCP/QUIC connect, TLS SNI/certificate, then HTTP Host/`:authority`.
- Record CDN POP/edge ID from valid logs; **do not guess from IP without a mapping**.

If DNS returns multiple IPs, use `curl --resolve` where permitted to test each IP **with the same hostname/SNI/Host**. Never change system DNS just to compare.

### Step 3 — Follow Request ID from Edge to Backend

- At edge: request ID, inbound peer IP, SNI, Host/`:authority`, status, and upstream.
- At ingress: peer IP (edge), upstream TLS SNI, received/forwarded Host, raw XFF, and client address **computed via trusted chain**.
- At backend: peer IP (ingress), Host, route match, HTTP/gRPC status, request ID.
- At firewall/NAT: source/dest IP:port, direction, and time-matched mapping.

Absence of backend logs does not prove the backend is down: requests can be answered at edge cache/WAF/vhost or fail upstream connect before the app writes access logs.

### Step 4 — Pick a Discriminating Test

| Competing Hypotheses | Discriminating Test |
| --- | --- |
| DNS/CDN picks wrong edge vs wrong Host route | Pin URL/Host/SNI with `--resolve`, change only edge IP, compare routing logs |
| Wrong outbound TLS SNI vs wrong upstream HTTP Host | Test upstream TLS handshake/cert/SNI separately, then inspect Host arriving at backend |
| Client IP denied vs XFF spoof/wrong trust | Compare TCP peer, NAT logs, trusted-proxy chain, and rule matches |
| PROXY protocol mismatch vs certificate error | Inspect listener mode and initial upstream stream bytes; check TLS parsing logs |
| Scheme redirect loop vs backend genuinely returning 404 | Compare `Location`, XFP/`Forwarded` proto, vhost route, and path |
| Health check hits different route vs broken backend | Reproduce health and user request with matching Host/SNI/path/authorized source |

### Step 5 — Re-Verify After Change

A credible fix verifies **before/after** under identical endpoint/source/conditions:

1. Are DNS/IP/edge still right?
2. Does inbound TLS SNI pick the right certificate and vhost?
3. Does HTTP Host/`:authority` route properly?
4. Is upstream TLS SNI/hostname verification valid?
5. Does the backend derive client identity from the trusted chain, rejecting spoofed data?
6. Are status, request ID, redirect URLs, `grpc-status`, and body right?
7. Are requests from **unauthorized origins/hosts/IPs** still rejected per policy?

Never declare "fixed" by disabling TLS verification, accepting arbitrary Hosts, trusting all XFFs, or opening firewalls wide.

## 15. Eight Practical Scenarios

### Scenario A — Changing DNS Won't Fix a 404 Default Vhost

**Symptom:** `curl` using `https://app.example.test` to VIP passes TLS yet returns a 404 default page.

**Hypothetical evidence:** `remote_ip=203.0.113.10`, SNI `app.example.test`, valid cert. Edge logs `Host=app.example.test`, yet the route table only lists `apps.example.test`.

**Inference:** TCP and TLS to the edge already work; investigate **vhost/route mismatch**. Editing DNS cannot fix a misconfigured route on the edge. After a controlled fix, verify request ID reaches the right backend with HTTP 200 while rogue hosts still cannot route to sensitive services.

### Scenario B — Wrong Outbound TLS SNI When Ingress Calls Backend

**Symptom:** frontend cert is valid, edge returns `502`, backend HTTPS vhosts share one IP.

**Evidence:** ingress initiates TLS to `10.0.3.31:8443` without SNI or using `app.example.test`; backend certificate is valid only for `backend.internal.example.test`. Ingress logs upstream hostname verification failure.

**Inference:** **the ingress → backend hop** has a TLS name/config error; HTTP Host may never have reached the backend. Configure outbound SNI and name verification matching the valid cert and right CA trust; never disable verification to fix 502.

### Scenario C — Backend Logs Only Proxy IP, Rate Limiter Blocks Wrong Users

**Symptom:** independent users hit HTTP 429 together; backend logs `remote_addr=10.0.2.20`.

**Evidence:** ingress opens fresh TCP to backend; backend rate-limits by socket peer IP instead of trusted client IP. Edge sets sanitized XFF, yet the app has not enabled/trusted proxy mapping.

**Inference:** rate limiting collapses every client into **one proxy peer IP**. Configure trusted proxy chains and proper rate-limit keys rather than assuming "every user shares one IP". Test IP spoofing and NAT users before rollout.

### Scenario D — Client Spoofs `X-Forwarded-For` to Bypass IP Allowlist

**Symptom:** logs show client IP `127.0.0.1` or an internal trusted subnet on Internet requests.

**Evidence:** public source sends `X-Forwarded-For: 127.0.0.1`, edge appends instead of stripping untrusted headers, and backend takes the leftmost element as client ID.

**Inference:** **broken trust boundary**. Have the edge strip/reset inbound metadata from observed peers, and configure the backend to trust only verified proxies. Test safely from controlled sources; never use an IP header as sole authentication.

### Scenario E — PROXY Protocol Enabled on One Side Breaks TLS Handshake

**Symptom:** TCP/443 health check passes yet clients hit TLS handshake failures through the L4 LB.

**Evidence:** LB sends PROXY v2 ahead of TLS ClientHello, while the backend TLS listener has PROXY parsing disabled. Captures/backend logs show streams starting with a PROXY prefix instead of a TLS record.

**Inference:** protocol framing mismatch between LB and backend, not public DNS or certificates. Align configuration on **both sides** per architecture and allow connections only from trusted LBs. Do not drop PROXY on a listener needing client metadata without assessing impact.

### Scenario F — HTTPS Redirect Loop Due to `X-Forwarded-Proto`

**Symptom:** browser hits repeated `301 Location: https://app.example.test/login` to the exact same URL.

**Evidence:** CDN terminates HTTPS yet upstream app receives HTTP; ingress fails to set XFP/`Forwarded` proto or the app does not trust the proxy properly, so the app always sees HTTP and redirects to HTTPS.

**Inference:** failure in **public scheme recovery** across TLS termination, not IP routing. Check proxy trust, redirect generation, scheme, and hostname; never accept XFP from arbitrary clients.

### Scenario G — HTTP/2 Returns 421 on Certain Connections

**Symptom:** HTTP/1.1 requests through the edge work, while some HTTP/2 requests return `421 Misdirected Request`.

**Evidence:** HTTP/2 client reuses a connection for another origin under coalescing; edge/backend vhost policy rejects `:authority` on the current connection/SNI.

**Inference:** investigate **HTTP/2 `:authority`, SNI, connection coalescing, cert SANs, and vhost mapping**. Do not assume TCP packet loss. Compare HTTP/1.1 vs HTTP/2 and log exact `:authority`; do not disable HTTP/2 globally when routing can be fixed.

### Scenario H — gRPC Health Passes Yet Business RPC Has Wrong Authority

**Symptom:** LB reports gRPC backend healthy, while clients get `UNAVAILABLE` or `404/421` at the proxy for a business method.

**Evidence:** health RPC uses `:authority=backend.internal.example.test`, whereas clients use `:authority=grpc.example.test`. The proxy routes the service under only one authority; backend logs never show the failing method.

**Inference:** compare **gRPC authority, upstream SNI, service/method, proxy logs, and `grpc-status`**. Health checks on a different route do not rule out HTTP/2 virtual-host errors. Do not tweak TCP keepalive just because the channel reports disconnects/retries.

## 16. Reasoning Traps to Avoid

| Hasty Conclusion | Why Insufficient | Right Check |
| --- | --- | --- |
| "DNS returned the right IP so Host/SNI must be right." | DNS/IP, TLS SNI, and HTTP Host operate at different layers | Record remote IP, inbound SNI, Host/`:authority` separately |
| "Host and SNI differ, so config is broken." | Re-encrypting reverse proxy can use internal SNI + public Host | Check per-hop contract and certificates |
| "TLS succeeded so HTTP vhost must be right." | HTTP routing inspects Host/`:authority` post-handshake | Compare HTTP status and vhost logs |
| "HTTP 404 means backend is down." | Default vhost/route can generate 404 | Check request ID and upstream/backend logs |
| "Backend `remote_addr` is the customer's IP." | Backend may see only proxy/LB IP | Check NAT/full-proxy and trusted metadata |
| "Leftmost XFF is always the real client IP." | Client can spoof headers at trust boundaries | Strip untrusted input, walk trusted chain |
| "Client-sent `Forwarded` header is trustworthy." | HTTP headers can be forged | Trust only verified proxies |
| "PROXY protocol is an HTTP header." | It is an upstream transport stream prefix | Check listener mode, parser, and trust |
| "Enabling PROXY v2 on LB makes backend understand it." | Backend must support and enable matching parser | Compare both sides' config and first stream bytes |
| "Healthy LB proves all Host/SNI work." | Health checks use different host/path/source | Compare exact health and user flows |
| "`curl -H Host` with IP URL simulates a browser." | SNI/cert hostname can differ when URL uses IP | Use URL hostname with `--resolve` |
| "SNI is always readable from pcap." | ECH and QUIC restrict passive visibility | Read TLS endpoint logs; note ECH |
| "One TCP connection carries only one HTTP origin." | Conditional HTTP/2 coalescing exists | Check `:authority`, SNI, cert, and 421 |
| "XFP=https from Internet proves client used HTTPS." | Header can be spoofed | Use value set by trusted TLS terminator |
| "Disabling TLS verification fixes every 502." | Masks cert/SNI bugs and weakens security | Fix hostname, CA trust, upstream TLS |
| "IP alone ties NAT logs to a user." | NAT shares IPs across flows; source ports/times change | Use 5-tuple mapping, timestamps, and request IDs |

## 17. Practice Exercises with Guided Answers

### Exercise 1 — Classify Host, SNI, and IPs of One Request

Data:

~~~text
URL: https://app.example.test/orders
DNS: 203.0.113.10
Client TCP: 198.51.100.25:61003 -> 203.0.113.10:443
Inbound TLS SNI: app.example.test
HTTP Host: app.example.test
Edge -> ingress TCP: 10.0.1.10:46400 -> 10.0.2.20:443
Upstream TLS SNI: ingress.internal.example.test
Ingress HTTP Host: app.example.test
~~~

**Question:** Do Host and SNI "contradict" each other? What is the ingress peer IP?

**Guided solution:** Not necessarily, because TLS terminated and opened an outbound connection with its own certificate identity. Ingress sees TCP peer `10.0.1.10`, not `198.51.100.25`; you need edge-set trusted metadata to identify the client seen at the edge.

### Exercise 2 — How Do `curl -H Host` and `--resolve` Differ?

Two lab commands:

~~~bash
curl -v -H 'Host: app.example.test' https://203.0.113.10/health
curl -v --resolve app.example.test:443:203.0.113.10 https://app.example.test/health
~~~

**Question:** Which command better matches a browser opening the hostname URL? Why?

**Guided solution:** The second command, because the URL hostname drives TLS SNI/certificate verification and HTTP Host while pinning the IP. The first uses an IP-literal URL, which may omit SNI hostname or verify the certificate against the IP, introducing differences unrelated to HTTP vhosts.

### Exercise 3 — Which IP Does the Backend Receive Under Full Proxy?

Diagram: client `198.51.100.25` → CDN `10.0.1.10` → ingress `10.0.2.20` → backend. Both CDN and ingress terminate and open new connections.

**Question:** Which TCP peer IP does the backend normally see? What XFF makes sense if the edge sanitized?

**Guided solution:** Backend TCP peer is `10.0.2.20`. Edge can set XFF `198.51.100.25` and ingress append `10.0.1.10` per design; backend must apply a trust chain rather than trusting XFF from arbitrary sources.

### Exercise 4 — Distinguish Upstream SNI and HTTP Host

~~~text
Ingress → backend TCP connect: success
Ingress → backend TLS handshake: verify hostname mismatch
Ingress sent SNI: app.example.test
Backend certificate: backend.internal.example.test
HTTP request not forwarded
~~~

**Question:** Fix the Host header or TLS SNI/verification first?

**Guided solution:** HTTP never reached the backend; fix upstream TLS SNI/verify name, CA, and endpoint to match the certificate first. Only check HTTP Host routing once the handshake is valid. Never use `proxy_ssl_verify off` as a permanent fix.

### Exercise 5 — Spotting Spoofed XFF

~~~text
External TCP peer to edge: 198.51.100.25
Client-supplied XFF: 127.0.0.1
Edge appended peer without sanitizing:
  X-Forwarded-For: 127.0.0.1, 198.51.100.25
Backend chose leftmost -> trusted admin subnet bypass
~~~

**Question:** Which trust boundary failed, and what principle fixes it?

**Guided solution:** The edge preserved untrusted Internet client headers, and the backend trusted the leftmost entry as the real client. Strip and re-establish metadata at the first trusted ingress; backend must trust only designated proxy sources and parse chains properly. Add real auth/authorization; never rely solely on header IPs.

### Exercise 6 — PROXY Protocol Mismatch

~~~text
TCP connect to backend: success
LB configured PROXY v2: enabled
Backend TLS listener PROXY parser: disabled
TLS error: unexpected first bytes / wrong version
~~~

**Question:** Is this a certificate error?

**Guided solution:** No. The PROXY v2 prefix arrives ahead of TLS ClientHello so the TLS listener cannot parse the stream; align protocol modes on both ends with authorization and test on the right listener/port. Once parsing succeeds, still verify certificate/SNI/HTTP independently.

### Exercise 7 — HTTP/2 421 While HTTP/1.1 Returns 200

**Data:** edge shares a multi-origin certificate and reuses HTTP/2 connections; failing request has `:authority=tenant-b.example.test` on a connection whose initial SNI was `tenant-a.example.test`. HTTP/1.1 opens a separate connection to B and gets 200.

**Question:** Does this prove SNI must always match authority? Next check?

**Guided solution:** No. HTTP/2 connection coalescing has rules and servers may emit 421 when rejecting an authority on that connection. Compare cert SAN/authority routes, SNI/certificate, connection reuse, vhost policy, and 421 logs. Find out why the edge deemed the connection mismatched before altering routes.

### Exercise 8 — Propose a Workflow for a VPN Incident

Ticket: "VPN users hitting `app.example.test` intermittently get 502. DNS returns the right IP, LB is healthy, backend logs show only the ingress IP."

**Requirement:** design at least six **non-mutating** steps and two competing hypotheses.

**Guided solution:**

1. Record timestamp, VPN source, URL, method, HTTP version, status, and request ID.
2. Collect DNS A/AAAA, actual connected IP/port, edge/POP, IPv4/IPv6, and proxy.
3. Measure inbound TLS SNI/certificate and HTTP Host/`:authority` on failing requests.
4. Trace ID to edge/ingress; inspect upstream IP, outbound TLS SNI, forwarded Host, and 502 reason.
5. Check whether backend logs/health checks use **the exact same Host/SNI/path/source**.
6. Correlate NAT/ACL/flow counters with timeouts and boundary packet captures if needed.
7. Hypothesis H1: upstream TLS/SNI/verification fails on one ingress; H2: route/backend pool or source allowlist fails from VPN edge. Test each ingress/edge via pinned IP and request IDs to distinguish.
8. Never open XFF trust or disable TLS verification before proving root cause.

## 18. Handoff Report Template

~~~text
Incident ID / user impact:
Client source / VPN / egress IP / timestamp / timezone:
URL, hostname, method/path, HTTP version, gRPC method if any:
DNS A/AAAA/HTTPS, resolver, IPv4/IPv6, remote IP:
Client source IP:port -> edge destination IP:port:
Inbound TLS SNI, certificate identity, verify result:
HTTP Host or :authority, path, request ID:
Edge/POP, listener, selected route/vhost:
Edge peer IP and raw XFF/Forwarded headers:
Sources trusted by edge, forwarded-header sanitization policy:
Edge -> ingress source/dest IP:port, outbound TLS SNI, Host:
Ingress trusted client IP and computation, XFF chain:
Ingress -> backend source/dest IP:port, TLS SNI, cert/CA verify:
PROXY protocol on/off/v1/v2 at each respective end:
Backend TCP peer IP, HTTP Host/:authority, vhost/tenant match:
X-Forwarded-Host/Proto or Forwarded host/proto:
HTTP/gRPC status, upstream status, timings, and error message:
Connection reuse, HTTP/2 coalescing, redirect Location:
Health check: source, Host, SNI, URL/method, backend:
Log/capture points, NAT mapping, firewall policy, timestamps:
Controlled comparison with same hostname/IP/source/time:
Verification observations:
Priority hypothesis and supporting evidence:
Competing hypotheses, unproven items:
Next discriminating test / execution authority:
Approved change, rollback, re-measurement results:
Verify unauthorized hosts/origins/sources remain rejected:
~~~

This template is valuable only when **every value is tied to its exact hop and vantage**. A bare line "client IP `10.0.2.20`" without context fails to tell whether that is the backend's TCP peer, a rewritten proxy address, or a header-supplied IP.

## 19. Takeaways

- **DNS hostname/target IP**, **connection source IP**, **TLS SNI**, and **HTTP Host/`:authority`** belong to different layers and moments. They often coincide in simple clients yet can differ **by design** across proxies/LBs.
- TLS termination and re-encryption create **new connections with new SNIs**; HTTP Host may be preserved or rewritten per backend routing contracts. Never infer outbound SNI from inbound SNI.
- **Backend TCP peer** is typically the proxy/LB, not necessarily the end client. Recovering the original client IP requires understanding **NAT mappings**, trusted forwarded headers, or PROXY protocol.
- **`X-Forwarded-For`, `Forwarded`, and `X-Real-IP`** are spoofable metadata. Trust them only after verifying trusted proxies/sources and sanitization/parsing rules; never authorize access from self-declared headers.
- **PROXY protocol** is a transport stream prefix ahead of TLS/HTTP on upstream connections, not an HTTP header. Both LB and listener must match modes.
- `curl --resolve` pins IP while keeping hostname/SNI/Host, whereas `curl -H 'Host: ...'` intentionally alters Host; `openssl s_client -servername ... -verify_hostname ...` isolates TLS SNI/verification. They test **different layers**.
- TCP/TLS success does not prove HTTP virtual hosts work; tie `404/421/502` to **routes, Host/`:authority`, upstream TLS SNI, source identity, and logs**.
- A green health check proves only that health probe passed; real requests can differ in **source, Host, SNI, route, or backend**.
- Strongest conclusions combine **DNS/IP/captures/client outcomes + edge/ingress/backend logs sharing a request ID**. Never edit DNS, disable TLS verification, accept arbitrary Hosts, or trust Internet XFF by guesswork.

**Final principle:** before saying "the proxy routed the request wrongly", determine **which request, which connections it traversed, what source/destination IPs each hop saw, what TLS SNI was used, what HTTP Host/`:authority` was sent, and how original client info crossed trust boundaries**. An accurate diagram with per-hop data isolates faults far faster and safer than random config edits.
