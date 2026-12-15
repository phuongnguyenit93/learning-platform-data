# TLS Termination and TLS Passthrough in Reverse Proxies and Load Balancing

**TLS termination** is a configuration where an intermediary component—such as a **reverse proxy, API gateway, ingress gateway, CDN, or load balancer**—acts as the **TLS endpoint** for client connections: it completes the TLS handshake, presents a certificate, checks required conditions, decrypts traffic at that endpoint, and can inspect or process application-layer data before forwarding. **TLS passthrough** forwards TLS traffic **without terminating the client's TLS session**, typically relying on transport-layer TCP/UDP forwarding or reading limited handshake metadata where still visible.

These two designs differ fundamentally in **who owns TLS keys, where plaintext exists, where HTTP/WAF policies can be enforced, how servers and clients are authenticated, how the backend segment is secured, and who operates certificates**. A third crucial concept is **TLS re-encryption (TLS bridging)**: the proxy terminates the client's TLS session **and opens an independent TLS session** to the backend. This model is not passthrough, even though every hop on an architecture diagram may be labeled HTTPS.

This lesson belongs to the **Proxies, Reverse Proxies, and Load Balancing** chapter of the **SECURITY_NETWORK_SECURITY** module. Within a secure network architecture spanning segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS security, Wi-Fi, and cloud infrastructure, the TLS mode at the proxy dictates where WAFs sit, where mTLS is verified, where keys are stored, what monitoring can see, and where policy is enforced. The focus here is **secure design, observability, verification, and safe operations**, not a single config flag.

> **Conventions:** Domains like **api.example.test**, **orders.example.test**, and **internal.example.test** are illustrative examples only. **192.0.2.0/24, 198.51.100.0/24, and 203.0.113.0/24** are documentation TEST-NET ranges. **10.20.0.0/16** represents an example private lab network. Never use illustrative certificates/keys in production, and run tests only on authorized systems.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the boundaries of **TLS termination, L4 TLS passthrough, TLS offloading, and TLS re-encryption/TLS bridging**, and distinguish **Layer 4 proxies** from **Layer 7 proxies**.
2. Identify **who presents the server certificate, who holds the private key, who authenticates the TLS peer**, and where plaintext appears in each model.
3. Analyze **SNI, ALPN, ClientHello, TLS 1.3, HTTP/2, gRPC, WebSocket, HTTP/3/QUIC, and ECH** in routing decisions.
4. Design **backend TLS verification, hostname/SAN validation, client mTLS identity, and identity propagation** through proxies without introducing header spoofing.
5. Distinguish **original client IP**, NAT/source IP, **X-Forwarded-For, Forwarded**, and **PROXY protocol** along with their trust scopes.
6. Choose **load balancing, health check, connection draining, session affinity, and failover** strategies suited to L4/L7 and specific protocols.
7. Identify where **WAF, HTTP rate limiting, IDS/IPS, logging, and DDoS controls** can run versus where encrypted traffic limits inspection.
8. Build **certificate/key lifecycles, rotation, secret isolation, observability, allow/deny testing, and incident procedures**.
9. Read scoped illustrative configs, test TLS on localhost, and diagnose **502/503/504, SNI/ALPN mismatches, wrong client IPs, and certificate errors**.

## 2. Foundations: Proxies, Load Balancers, and TLS Across Layers

### 2.1. Everything Starts with a Connection, Not a URL

A client accessing **https://api.example.test/** typically must:

1. Resolve **api.example.test** to a reachable IP via the client's DNS configuration.
2. Traverse networks, firewalls, and NAT to open a transport connection: typically **TCP/443** for HTTPS over HTTP/1.1 or HTTP/2; **UDP/443** for HTTP/3/QUIC if supported.
3. Complete a TLS/QUIC security handshake with the **endpoint the client believes is api.example.test**; the client checks certificate, hostname, and trust policy.
4. Send HTTP requests once protocol and security requirements are satisfied.
5. Receive application responses from a backend whose **actual IP it may never know** because traffic passes through a proxy.

At each hop, the **logical service hostname** need not equal the backend's IP address. DNS may resolve to a load balancer's virtual IP (VIP), while the proxy picks a backend by SNI/Host/path, health, or load balancing algorithm.

### 2.2. Layer 4 and Layer 7

| Characteristic | L4 load balancing / transport proxy | L7 HTTP reverse proxy |
| --- | --- | --- |
| Processing unit | TCP/UDP connection/flow, IP/port, and possibly handshake metadata | HTTP request/response, headers, method, path, host, status |
| Must decrypt TLS to load balance? | **Not necessarily**; can passthrough | **Yes**, if decisions depend on HTTP inside TLS |
| Routes based on | Source/dest IP, port, connection hash; SNI if product reads ClientHello | Host/path/header/cookie, JWT/identity context when configured |
| WAF body inspection | No, if TLS remains encrypted here | Possible at termination point, subject to product and body size/format |
| Certificate seen by client | Backend certificate if end-to-end passthrough | Proxy/edge certificate if terminated |
| Preserving source IP | Depends on NAT/DSR/TProxy or PROXY protocol | Often requires trusted forwarding headers or alternative mechanism |
| Health checks | TCP handshake, configured TLS handshake, or external monitoring | Can inspect HTTP status/path/body and readiness |
| Suitable protocols | Diverse TCP/UDP protocols, including non-HTTP | HTTP/1.1, HTTP/2, gRPC, WebSocket per proxy capabilities |
| Logging | Flow/session and limited TLS metadata | HTTP status, request ID, route, latency, and security rules |

**L4 does not mean every L4 proxy reads zero initial stream bytes.** A TCP passthrough proxy may inspect **TLS ClientHello** for SNI/ALPN to route flows, provided those fields remain unencrypted and the product supports it. It still **does not decrypt HTTP content** unless it terminates TLS.

### 2.3. Three Common Models

~~~mermaid
flowchart TB
  subgraph T["A. TLS termination, HTTP backend"]
    C1["Client"] -->|"TLS A (HTTPS)"| P1["L7 proxy / WAF\nTerminates TLS A"]
    P1 -->|"Plaintext HTTP\nin controlled zone"| B1["Backend"]
  end
  subgraph R["B. TLS re-encryption / bridging"]
    C2["Client"] -->|"TLS A"| P2["L7 proxy / WAF\nTerminates TLS A"]
    P2 -->|"TLS B (independent)"| B2["Backend TLS server"]
  end
  subgraph S["C. TLS passthrough"]
    C3["Client"] -->|"Single TLS session"| P3["L4 load balancer\nDoes not terminate TLS"]
    P3 -->|"TLS bytes/flow"| B3["Backend\nTerminates TLS"]
  end
~~~

**All three models can present TCP/443 to the client.** The port number, the word "HTTPS" on a dashboard, or a browser padlock **does not reveal** where client TLS terminates or whether the downstream hop is encrypted. Verify actual configs, certificates, connection paths, and endpoint logs.

### 2.4. Reverse Proxy vs. Forward Proxy

A **reverse proxy** sits on the service side, accepting connections on behalf of one or more backends and choosing where requests go. A **forward proxy** typically sits on the client side, governing outbound access. Both handle TLS in distinct ways; however, in discussing **TLS termination vs. passthrough**, this lesson focuses on **reverse proxies and load balancers**.

For forward proxies, **HTTP CONNECT** establishes a tunnel to an external server; if a forward proxy performs controlled TLS interception, it must be explicitly trusted by clients via enterprise PKI and policy. That is fundamentally different from a reverse proxy presenting a server certificate for service domains it owns.

### 2.5. "End-to-End Encryption" Depends on Where Endpoints Terminate

If **client → proxy** is encrypted while **proxy → backend** runs plaintext HTTP, data is protected across the public network to the proxy, **not encrypted past the proxy**. If **proxy → backend** also uses TLS, both legs are encrypted **yet an authorized intermediary sees plaintext**: the proxy itself.

Only in **true passthrough** is client-to-backend TLS application data never terminated/read by the proxy. Even then, the proxy and network still observe IP/port metadata, timing, packet sizes, and unencrypted handshake fields; meanwhile, the backend must directly manage certificates, mTLS, HTTP security, and application defenses.

Avoid calling **TLS bridging** "pure end-to-end encryption" if you intend to mean **the proxy cannot read payload data**. The accurate term is **hop-by-hop TLS encryption**.

## 3. TLS Termination at a Reverse Proxy

### 3.1. Who Acts as the TLS Server?

When a client connects to an API via an L7 proxy:

- The **proxy** performs the handshake as a **TLS server** facing the client, presents the certificate for the hostname/SNI, and owns or has authorized access to the server private key (or key service/HSM).
- The **client verifies the proxy's certificate** and trusts it is speaking to the service hostname.
- After handshake, the proxy **decrypts HTTP**, applies WAF/rate limiting, injects request IDs, routes by path, and opens a new connection to the backend.
- The **backend** receives plaintext HTTP or a **separate TLS session** under re-encryption; by default, it does not directly observe the client's TLS certificate presented to the proxy.

~~~mermaid
sequenceDiagram
    participant C as Browser / API client
    participant P as Reverse proxy / TLS edge
    participant W as WAF / L7 policy
    participant B as Backend
    C->>P: TCP connect + TLS ClientHello (SNI)
    P-->>C: Certificate + TLS handshake
    C->>P: HTTP request protected in TLS A
    P->>W: Decrypted request
    W-->>P: Allow / deny / transform per policy
    alt Request allowed
        P->>B: HTTP or new TLS B, per design
        B-->>P: Application response
        P-->>C: TLS A encrypted response
    else Blocked
        P-->>C: Blocked response over TLS A
    end
~~~

**The proxy acts as a trust boundary and security enforcement point**, not merely a performance optimizer. Giving a WAF plaintext visibility is an architectural trade-off: stronger edge protection, at the cost of **higher impact if the proxy or its keys are compromised**.

### 3.2. How TLS Offloading Differs from TLS Termination

**SSL/TLS offloading** commonly refers to terminating TLS at a proxy/LB and forwarding plaintext HTTP to backends to reduce origin encryption CPU load. **TLS termination** is the broader concept: TLS ends at the proxy, regardless of whether the hop to origin uses HTTP or a new TLS session.

Thus:

- **Classic offloading:** client TLS → proxy → HTTP backend.
- **Termination + re-encryption:** client TLS → proxy → TLS backend.
- **Passthrough:** client TLS straight through proxy → backend termination.

Never assume from a legacy "SSL offload enabled" toggle that the backend leg is plaintext: inspect the **backend protocol** and actual TLS termination points in production.

### 3.3. L7 Capabilities Gained with Termination

| Capability | Why termination helps | Caveats to watch |
| --- | --- | --- |
| Routing by **Host/path/header** | Proxy reads HTTP requests | Host/authority is client-controllable; restrict vhosts/default routes |
| **WAF / API security** | Inspects method, URI, headers, body | Payloads need normalization and size bounds; cannot catch all logic flaws |
| HTTP **rate limiting** | Throttles by route, identity, API key, or verified source | X-Forwarded-For spoofing or NAT can target wrong users |
| **Authentication gateway** | Validates JWT/session or integrates with IdP | Does not replace fine-grained backend authorization |
| CORS, HSTS, cookie security, redirects | Centralizes HTTP security policies | Misconfiguration causes redirect loops or exposed cookies |
| Rich observability | Logs HTTP status codes, routes, request IDs, latency | Never log raw tokens, cookies, passwords, or unneeded PII |
| Content caching / compression | Optimizes per HTTP response | Must honor `Cache-Control`, `Vary`, and per-user isolation |
| Protocol translation | Client HTTP/2, backend HTTP/1.1 or gRPC h2 | Verify streaming semantics, timeouts, trailers, and `Connection` headers |

**Termination does not automatically guarantee security:** a proxy can read HTTP yet still misroute, trust forged headers, skip origin validation, or omit upload/timeout limits.

### 3.4. Centralized TLS Termination and Private Keys

Centralizing termination simplifies certificate management compared to hundreds of backends, yet concentrates **key-compromise risk**:

1. Grant private-key access strictly to required processes/nodes.
2. Use a secret manager/HSM/KMS or managed certificate service with **IAM and auditing** where supported.
3. Never embed private keys in repositories, container images, application logs, or support tickets.
4. Maintain rotation/renewal procedures, rollbacks, and expiration alerting.
5. Isolate certificates/keys per hostname, tenant, and environment rather than sharing keys without risk justification.
6. Protect proxy management planes with RBAC/MFA, dedicated management networks, and change controls.

### 3.5. Plaintext Backend Leg: When Is It Conditionally Acceptable?

Some legacy systems run inside controlled networks using HTTP to the backend. That creates a **plaintext segment** between proxy and app; allowing it must be justified by **threat model, data sensitivity, network/host trust, compliance, and infrastructure access controls**.

Even inside a private VPC, RFC1918 addresses **do not make every workload trustworthy**. Lateral movement, compromised nodes, shared infrastructure, packet capture, or overly broad admin access can expose plaintext on the backend leg. For sensitive, multi-tenant, or Zero Trust architectures requiring **per-hop verification**, prefer TLS re-encryption/mTLS where supported.

## 4. Transport-Layer TLS Passthrough

### 4.1. "Untouched" Client TLS Session Path

In **passthrough**, the L4 proxy/load balancer forwards connection bytes directly to the backend. The **backend** acts as the TLS server: presenting the certificate, holding the private key, and enforcing ciphers, mTLS, ALPN, and session policies. The client validates the **backend's certificate**, even though its initial TCP connection targets the load balancer's VIP.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant L as L4 load balancer
    participant B as Backend TLS server
    C->>L: TCP connect to VIP:443
    L->>B: Connect/forward TCP flow
    C->>L: TLS ClientHello
    L->>B: Forward ClientHello bytes
    B-->>L: ServerHello + Certificate + handshake
    L-->>C: Forward TLS handshake
    C->>L: Encrypted TLS application data
    L->>B: Forward ciphertext; never reads HTTP
    B-->>C: TLS application response via L4
~~~

This diagram illustrates **TCP proxy passthrough**. An L4 load balancer may also use NAT/DSR or other forwarding modes, altering source-IP and connection-tracking mechanics; the core point is **L4 does not decrypt TLS application data**.

### 4.2. Passthrough Can Still Observe Metadata

For TLS over TCP, some L4 proxies inspect the unencrypted **ClientHello** to route by **SNI** or extensions like **ALPN** where supported. However:

- **SNI is a client-declared hostname**, not authenticated proof.
- **ALPN offered by the client** is only a candidate list; a passthrough proxy may not know the **final negotiated protocol** if TLS 1.3 handshake extensions are encrypted.
- **ECH (Encrypted ClientHello)** can conceal the true SNI/extensions inside `ClientHelloInner`; proxies reading `ClientHelloOuter` may **not see the real application hostname**.
- **Cannot route by HTTP path/query/header** when HTTP is encrypted and the proxy does not terminate TLS.
- Cannot inspect raw HTTP bodies or tokens for WAF enforcement at the passthrough point.

**SNI-based passthrough routing** works well when backends manage TLS themselves, provided there is a **safe default backend / unknown-SNI policy** and ECH/TLS 1.3 compatibility testing.

### 4.3. L4 Passthrough Does Not Guarantee Client Source IP Preservation

A TCP proxy often opens a **separate downstream connection** or applies NAT, causing the backend to see the **proxy/LB's source IP**. Some L4 LBs support IP preservation, DSR, TProxy, or **PROXY protocol headers**, but never assume this merely from the label "passthrough."

Verify for each product:

- What is the actual source IP seen on the backend socket?
- Is SNAT or asymmetric routing present?
- Is PROXY protocol v1/v2 enabled strictly from trusted peers?
- Does the backend parse the PROXY header **before TLS**?
- Which IP do firewalls/ACLs, flow logs, and rate limits enforce against?

**A TCP passthrough LB may leave TLS bytes untouched while rewriting TCP IPs/ports or proxying transport connections.** "TLS passthrough" does not mean "IP passthrough."

### 4.4. When Passthrough Has Advantages

- The backend must **directly authenticate client certificates via mTLS** rather than trusting forwarded headers.
- The application uses a **non-HTTP TCP-over-TLS protocol** (databases, messaging, custom binary protocols) unsupported by L7 proxies.
- Policy requires the **backend to own the TLS session and private key** so the edge never sees plaintext.
- Backends are independently managed with custom certificates, ALPN, or TLS profiles.
- Minimizing plaintext footprint at shared edges or restricting reverse-proxy inspection.

Trade-offs include **managing certificates and TLS policies on backends**, losing WAF/L7 logging/routing at the LB, and coarser application error visibility when relying only on transport health checks.

### 4.5. Passthrough Is Not "Absolutely Safer"

If backend certificates expire, private keys leak, servers go unpatched, apps accept weak credentials, or backends sit directly exposed to the Internet, passthrough fixes nothing. **Never offload TLS to backends while neglecting certificate operations and network controls.**

For gRPC or WebSocket, passthrough lets backends speak the protocol natively, yet L4 load balancers still cannot distribute individual gRPC requests or WebSocket messages across backends. **Distribution usually occurs per connection**, which can last a long time and skew request load.

## 5. TLS Re-encryption / TLS Bridging: Two-Hop Encryption, Two-Hop Verification

### 5.1. Two Independent TLS Sessions

TLS bridging combines **L7 termination** with **upstream TLS to the backend**:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as TLS proxy / WAF
    participant B as Backend TLS server
    Note over C,P: TLS A: client verifies proxy certificate
    C->>P: TLS ClientHello / handshake A
    P-->>C: Certificate for api.example.test
    C->>P: HTTP request encrypted in TLS A
    Note over P: Decrypt and apply WAF/L7 policy
    Note over P,B: TLS B: proxy acts as TLS client, backend as TLS server
    P->>B: TLS ClientHello B with matching SNI
    B-->>P: Backend certificate / handshake B
    Note over P: Verify backend CA, SAN, hostname, policy
    P->>B: HTTP request encrypted in TLS B
    B-->>P: Response encrypted in TLS B
    P-->>C: Response encrypted in TLS A
~~~

On Leg A, **the client authenticates the proxy**. On Leg B, **the proxy must authenticate the backend**. If the backend requires mTLS, the backend authenticates the **proxy's client certificate on Leg B**, not the original client's Leg A certificate directly. Two TLS sessions **share no traffic secrets, sequence numbers, or resumption tickets** merely because they carry the same HTTP request.

### 5.2. Proper TLS B Configuration Is Mandatory

Key controls when the proxy **acts as a TLS client**:

1. **Enable server certificate verification**—never use "insecure" modes or skip verification just because the backend uses a private IP.
2. **Specify the expected backend name** to validate in the Subject Alternative Name (SAN) alongside the **SNI** for handshake B; these may differ from the public hostname but must be explicitly governed.
3. Trust only **approved backend CAs / trust roots**; prefer an internal PKI rather than trusting all public CAs or arbitrary self-signed certificates.
4. Enforce certificate expiration, rotation, key usage / extended key usage, and hostname validation rules supported by the TLS stack.
5. Ensure the **backend IP/port** and **network path** are authorized; hostname verification does not replace routing or firewalls.
6. Explicitly configure **ALPN and protocol** between proxy and backend (HTTP/1.1, HTTP/2, or gRPC) instead of guessing from client-side negotiation.
7. If using **mTLS on Leg B**, manage the proxy's client certificate and backend trust CA separately, enforcing permissions by service identity.
8. When failing over to another backend, verify **each new peer**, never accepting Backend A's certificate as valid for Backend B if identities differ.

**Enabling TLS without validating the backend certificate may deter passive eavesdropping in some cases yet still allows connecting to untrusted peers**, defeating endpoint authentication. Many reverse proxies require an explicit **upstream verify** flag; never assume specifying an `https://` upstream enables full validation automatically.

### 5.3. SNI, Host, and Certificate Names Across Two Hops

A single request can legitimately involve several distinct names:

~~~text
Client URL:          https://api.example.test/v1/orders
Client TLS SNI:      api.example.test
HTTP Host/authority: api.example.test
Proxy upstream IP:   10.20.10.11
Proxy TLS B SNI:     orders.internal.example.test
Backend cert SAN:    orders.internal.example.test
Backend HTTP Host:   api.example.test or a designed internal value
~~~

**Upstream SNI need not equal the public Host**, but routing intent, backend certificates, and application validation must align. Tweaking Host and SNI arbitrarily just to "make certificate errors go away" can misroute requests to unintended virtual hosts or tenants.

Note specifically:

- HTTP/2 uses the **:authority pseudo-header** instead of HTTP/1.1's `Host` header; the proxy must normalize semantics consistently.
- **SNI does not authenticate the user**; it is merely the client's proposed hostname during handshake.
- **Client-sent HTTP Host/authority** can be spoofed; reject unknown hosts and never let it select administrative backends alone.
- If the proxy connects by IP while the backend certificate lists only a DNS SAN, configure proper hostname verification rather than turning off checks.
- If a backend hosts multiple virtual hosts, **TLS B's SNI** selects the backend certificate/tenant per server config, while **Host** steers HTTP routing; test both.

### 5.4. Comparing HTTPS Setups That Do Not Provide Equal Security

| Configuration | Client → proxy | Proxy → backend | Does WAF see HTTP? | Does proxy verify backend? |
| --- | --- | --- | --- | --- |
| Termination + HTTP | TLS A | Plaintext HTTP | Yes | **No TLS server authentication** on Leg B |
| Bridging with verify | TLS A | TLS B, CA/SAN verified | Yes | Yes, per trust policy |
| Bridging with verify skipped | TLS A | TLS B, incomplete peer checks | Yes | **No guaranteed** backend authentication |
| Passthrough | TLS through proxy | Same client–backend TLS session | Not at LB | **Client** verifies backend; proxy opens no TLS B |
| Passthrough then internal backend proxy | Client–backend ingress TLS | New hop possible after backend ingress termination | Depends on termination point | Next hop must be evaluated separately |

**An HTTPS icon or scheme on the backend is insufficient** to prove certificate verification is enabled. Audits require evidence of verification settings, CA bundles, expected hostnames, negative wrong-cert tests, and handshake logs.

## 6. Routing via TLS Metadata: SNI, ALPN, ECH, and TLS 1.3

### 6.1. SNI and Three Distinct Usage Patterns

**Server Name Indication (SNI)** lets clients declare their intended server name in `ClientHello`. Scenarios:

| Model | What does the proxy do with SNI? | Can it see HTTP URL/path? |
| --- | --- | --- |
| L7 TLS termination | Selects certificate/virtual server, then decrypts HTTP for routing | **Yes**, after successful handshake |
| L4 TCP TLS passthrough sniffing ClientHello | Can select upstream from observed SNI without terminating TLS | **No** |
| L4 TCP passthrough without SNI inspection | Routes by IP/port/flow policy | **No** |
| TLS bridging | Uses SNI A downstream and can actively send SNI B upstream | **Yes at the proxy**, since it terminates TLS A |

**Never use SNI as an identity or access token.** Clients can send arbitrary SNI strings; servers and proxies must govern served hostnames, issued certificates, and downstream application permissions.

### 6.2. Unknown SNI and Catch-All Backends

A common operational mistake in L4 SNI passthrough is:

~~~text
api.example.test    -> API backend
admin.example.test  -> admin backend
anything else       -> admin backend   # WRONG
~~~

If unknown SNI falls through to an admin backend, attackers or misconfigured clients may reach privileged services unintentionally. **Default routes must be reviewed**: reject connections or route to an explicit non-sensitive endpoint under strict policy, never to high-privilege backends.

Do not default "empty SNI → `api.example.test`" in multi-tenant/multi-domain systems without testing non-SNI clients. TLS passthrough **cannot inspect encrypted HTTP Host headers** to recover from an upstream routing mistake made here.

### 6.3. ALPN and Protocol Selection

**Application-Layer Protocol Negotiation (ALPN)** lets TLS peers agree on an application protocol such as `h2` or `http/1.1`, while other TLS protocols use distinct identifiers. Common pitfalls:

- In L7 termination, **proxy** and client negotiate ALPN for **TLS A**.
- In TLS bridging, **proxy** and backend negotiate ALPN **independently for TLS B**.
- Client-side HTTP/2 with backend HTTP/1.1 is valid when the proxy handles request/response translation accurately.
- **gRPC generally requires HTTP/2 semantics on relevant hops**; never assume an HTTP/1.1 backend proxy handles full gRPC properly.
- In TLS passthrough, an L4 proxy may read the **client's offered ALPN list** from ClientHello when visible, yet this does not reveal which protocol the server ultimately chose, especially in TLS 1.3.
- HTTP/3/QUIC does not use TCP/443 proxying; it requires dedicated UDP/443 and TLS-in-QUIC data paths.

### 6.4. TLS 1.3 Restricts Handshake Sniffing

In TLS 1.3, messages following `ServerHello`—including the server certificate and selected ALPN in `EncryptedExtensions`—are **encrypted**. Thus, a passive L4 passthrough proxy **cannot inspect the full final certificate or negotiated ALPN** as was sometimes possible in TLS 1.2.

A passthrough monitor can observe:

- New TCP/UDP connections, source/destination IP/port.
- Offered SNI and ALPN when still visible in ClientHello.
- Limited TLS version/capability indicators from unencrypted handshake fields.
- Byte counts, packet timing, connection durations, TCP errors, and flow metadata.

It **cannot natively see**:

- HTTP method/path, Cookies, Authorization headers, request bodies, or response bodies.
- TLS 1.3 server certificates once encrypted, unless it is a TLS endpoint.
- HTTP status 401/403/500 or payload-based WAF rules.

**Never claim "an IDS sees nothing"**: network IDS tools can analyze flow metadata, TLS ClientHello anomalies, and JA3/JA4-style fingerprints where supported, though these signals are limited and never replace HTTP payload inspection.

### 6.5. ECH Changes Route-by-SNI

**Encrypted ClientHello (ECH)** protects fields inside `ClientHelloInner`, including the client's true hostname when properly deployed. A passthrough proxy seeing only `ClientHelloOuter` may not know the **real SNI** needed for routing, meaning:

- You cannot assume **plaintext SNI inspection** can separate backends when clients use ECH and conceal internal names.
- You may need an **ECH-capable TLS terminator** holding ECH configs/keys, or routing based on VIP/IP/allowed outer names.
- Verify how DNS HTTPS/SVCB records, ECH configs, certificates, and reverse proxies interact in your real platform.
- Never treat ECH as a client bug to disable universally; it changes privacy and observability models.
- If a platform lacks ECH support, document the limitation and test ECH-enabled and non-ECH clients per policy.

**Egress firewalls and IDSs** face similar blind spots from ECH, QUIC, and application encryption; place policies where authorized visibility exists rather than promising passive sensors can read every hostname.

### 6.6. Session Resumption and 0-RTT at Proxies

In termination or bridging, each TLS leg maintains independent **session tickets, resumption PSKs, and keys** where supported. **TLS A resuming** does not mean **TLS B resumed**. In passthrough, the **backend** issues/consumes tickets for client TLS; the L4 LB cannot decrypt or validate application PSKs.

**TLS 1.3/QUIC 0-RTT** introduces **replay risk**. If a proxy terminates TLS, accepts early data, and forwards side-effecting requests to a backend, the backend may not know the request arrived as early data. Controls:

1. **Disable 0-RTT by default** on APIs with state changes, payments, admin actions, or sensitive mutations unless an approved anti-replay architecture exists.
2. When enabled, restrict by **route/method semantics**, idempotency, and **425 Too Early** handling where appropriate.
3. Monitor `early_data_accepted`/`rejected` and duplicate side effects; never assume possessing a ticket makes early data safe.
4. Evaluate multi-node/multi-region edges where distributed anti-replay caches may diverge.

In **passthrough**, 0-RTT policy belongs to the backend TLS stack. In **termination**, 0-RTT policy belongs to the edge TLS stack, coordinated with backends. Never equate "TLS 1.3 enabled" with "0-RTT enabled."

## 7. Architecture Decision Matrix

### 7.1. Security and Operational Comparison

| Criterion | TLS termination + HTTP | TLS re-encryption (bridging) | TLS passthrough |
| --- | --- | --- | --- |
| Who holds client-facing cert/key? | L7 edge | L7 edge | Backend |
| Who proves server identity to client? | Client verifies edge | Client verifies edge | Client verifies backend |
| Who sees HTTP plaintext? | Edge + backend, via plaintext hop | Edge + backend, each hop TLS-encrypted | Backend, never LB |
| Encryption edge → backend | **No** | **Yes**, if configured properly | **Same client–backend TLS session** |
| WAF/HTTP routing at LB | Yes | Yes | No, unless decrypted elsewhere |
| SNI-based traffic steering | Yes | Yes | Possible when ClientHello is visible |
| Route by HTTP path/header at LB | Yes | Yes | No |
| Backend sees client mTLS cert directly | Not by default | Not by default | Yes if mTLS terminates at backend |
| Centralized edge TLS policy/certs | Yes | Yes at edge; plus upstream TLS policy | Distributed across backends |
| Cryptographic backend identity on hop B | None | Proxy verifies backend | Client verifies backend |
| Non-HTTP TLS protocols | Requires L7/protocol support | Requires L7/protocol support | Generally better suited for TCP/TLS |
| Client IP at backend | Header/PROXY/transport per design | Header/PROXY/transport per design | Depends on SNAT, DSR, or PROXY protocol |
| Application metrics at LB | Richer | Richer | Primarily flow/connection-level |
| Primary risk focus | Plaintext backend hop & edge key compromise | Two trust boundaries & misconfigured upstream verify | Backend cert/mTLS ops, LB WAF blindness & L4 limits |

### 7.2. When to Prefer Each Model

**Termination + HTTP** is suitable only when environment and policy permit plaintext on the backend leg, with strong network/host controls, no requirement for per-hop peer authentication there, and explicit risk acceptance. Never pick it simply because "backends sit in a private subnet."

**Bridging** is typically appropriate when you need **L7 WAF, API routing, and centralized observability** while still enforcing **TLS/mTLS inside backend networks**. It is robust when upstream certificate/hostname validation is properly configured and the proxy is hardened as a trusted boundary.

**Passthrough** fits when backends must terminate client mTLS directly, protocols are non-HTTP, policy prohibits L7 edges from reading payloads, or backends must retain TLS identity. The trade-off is losing path/header/body inspection at the LB, requiring an **internal WAF/API gateway behind the termination point** if HTTP inspection is needed.

### 7.3. Never Choose by Performance Before Threat Modeling

Benchmarks may show passthrough saves LB encryption CPU—simply shifting that cost onto backends. Bridging adds a second TLS session (plus CPU/latency) while enabling WAF and backend-link encryption. Termination + HTTP removes one encryption layer at the expense of exposing plaintext on that hop.

Measure **end-to-end throughput/latency, CPU, TLS handshake rates, connection pooling, backend load, and cache hit rates** under the same workload rather than looking solely at edge CPU graphs. **Data sensitivity, access control, mTLS, and compliance** constraints must precede micro-optimizations.

## 8. mTLS and Identity Propagation Through Proxies

### 8.1. mTLS Across the Three Models

**mTLS (mutual TLS)** enables both TLS peers to verify each other's certificates per policy. Across the three models:

| Model | Who requests and checks the original client certificate? | What does the backend receive? |
| --- | --- | --- |
| Edge termination | Edge proxy enforces/verifies mTLS on TLS A | Plain HTTP request by default; needs trusted identity propagation |
| Bridging | Edge verifies client cert on TLS A; backend may verify **proxy cert** on TLS B | Proxy's hop-B identity, plus protected original identity if forwarded |
| Passthrough | Backend enforces/verifies client mTLS | Directly observes client's TLS certificate on the shared session |

**Never confuse the proxy's hop-B mTLS certificate with the end-user/client certificate from hop A.** They often represent completely different principals with different trust scopes.

### 8.2. Propagated Client Identity Must Come from a Trusted Source

When TLS terminates at the edge, the backend does not observe the client's original TLS handshake. Proxies may pass verified identity in dedicated headers or metadata, such as:

~~~text
X-Authenticated-Client: service-account-orders
X-Verified-Client-Cert-Fingerprint: <edge-verified fingerprint>
X-Request-ID: req-...
~~~

**These are illustrative header names—nothing starting with `X-` is inherently secure.** If clients can supply those same headers and the backend trusts them, **identity spoofing** occurs. Safe propagation requires:

1. The edge **strips any client-supplied copies** of trusted identity headers before processing.
2. The edge **populates metadata only from actual mTLS verification**, after validating certificate chain, EKU, SAN/SPIFFE ID, and policy.
3. The backend accepts requests only from **authenticated edges**, e.g., via TLS/mTLS B, allowlists/segmentation, and service-identity authorization.
4. The backend validates **header/metadata format, trust provenance, and principal-to-permission mapping**, never granting access merely because a header string is non-empty.
5. Across multiple proxies, define **which trusted hop sets the headers** and which hops may preserve or transform them.
6. If passing signed identity assertions or JWTs between gateway and backend, validate signature, audience, issuer, expiry, and replay/rotation controls just like app tokens; never treat plain transport headers as cryptographic proof.

### 8.3. mTLS Identity Does Not Equal HTTP Authorization

A backend may see a "valid TLS peer," yet the request still lacks permission for the target resource. Distinct layers:

- **Transport peer identity:** cert/PSK/trust chain proving who opened the connection.
- **User/service principal:** account, workload identity, OAuth/OIDC claims, or mapped mTLS subject.
- **Authorization:** permissions for the specific endpoint, resource, tenant, action, and context.
- **Network policy:** firewalls, ACLs, or service mesh rules permitting source/dest/ports.

A client whose certificate or app permissions were revoked must not continue sensitive actions merely because a **TLS resumption/session ticket** from an earlier session remains valid. Enforce revocation/reauthentication and **per-request authorization** per policy.

### 8.4. Client Certificates Under Passthrough

With passthrough, backends can mandate mTLS so clients present TLS identity directly. Still:

- An L4 LB may apply **SNAT** or TCP proxying: the backend-observed source IP may not be the client's IP.
- Backends must manage **client CAs, certificate revocation, server hostname/identity, ALPN, session tickets**, and tenant separation.
- Backends must enforce WAF/API controls themselves or receive traffic via an internal ingress enforcing those policies.
- If multiple backends share a public hostname, **all must hold valid certificates for that hostname** or use a properly designed TLS virtual hosting setup.
- **Leg-B mTLS** from a terminating proxy cannot be passed off as proof that the original client presented a certificate unless explicit identity delegation is designed.

### 8.5. Client Certificate Policy Under TLS 1.3 Resumption

A resumed TLS 1.3 PSK handshake may not require the client to re-present its certificate as in a full handshake; prior authentication context may be reused per TLS stack/policy. When client certificates are revoked or permissions change, verify:

- Ticket lifetime and resumption scope.
- Conditions forcing **fresh client certificate authentication**.
- Invalidation mechanisms when identity, CA, or policy changes.
- That gateway/backend authorization still checks current state.
- Impact on mTLS across **both legs** when bridging.

Never treat a `resumed=true` flag as proof that mTLS validation ran against current revocation state just now.

## 9. Preserving and Validating Client IP: X-Forwarded-For, Forwarded, and PROXY Protocol

### 9.1. Why Client IP Gets Complicated

Behind a reverse proxy/LB, backends see the **proxy's TCP source IP** instead of the client's public IP. Adding NAT, CDNs, sidecars, VPNs, or multiple LBs complicates this further:

~~~text
Client public IP:         198.51.100.25
CDN address:              203.0.113.10
Edge proxy:               10.20.1.10
Backend:                  10.20.2.11

Backend TCP peer:         10.20.1.10
HTTP X-Forwarded-For:     may contain 198.51.100.25, 203.0.113.10
                          if the proxy chain is configured trustworthily
~~~

**Never treat X-Forwarded-For as user authentication.** Direct clients can spoof it if the edge fails to strip/replace/normalize it, and many users behind NAT share one public IP.

### 9.2. Metadata Mechanisms Are Not Interchangeable

| Mechanism | Location | Information | Trust requirement |
| --- | --- | --- | --- |
| **TCP socket peer address** | Network/transport | Peer IP/port seen by endpoint | May be proxy/NAT IP, not necessarily origin client |
| **X-Forwarded-For (XFF)** | Widely used HTTP header (not an auth mechanism) | List of IPs in proxy chain | Trust only from authenticated, properly configured proxies/CDNs |
| **Forwarded (RFC 7239)** | Standardized HTTP header | `for`, `by`, `host`, `proto` in defined syntax | Still sender-supplied; verify proxy chain |
| **X-Forwarded-Proto** | Common HTTP header | Client-facing scheme (`http`/`https`) asserted by proxy | Requires trusted proxy and overwrite; never client-controlled |
| **X-Forwarded-Host** | Common HTTP header | Original edge host where accepted | Prevent Host/header injection and open redirects |
| **PROXY protocol v1/v2** | Header at start of transport connection, **outside TLS payload** | Source/dest IP/port and version-specific extensions | **Enable only on listeners accepting trusted LB peers**; backend must support |
| **TPROXY/DSR/source-IP preservation** | Network mechanism | Can preserve real source IP at backend by topology | Routes, return paths, kernel/network controls must align |
| **X-Request-ID/trace context** | App/logging | Correlates multi-hop events | Not user identity or anti-spoofing proof |

### 9.3. Trusted Proxy Chain

For **Client → CDN → WAF → Reverse proxy → App**, safe rules are:

1. The first organization-trusted edge facing the Internet **must not trust client-supplied Forwarded/XFF** for security decisions; sanitize or rebuild the chain per policy.
2. Each downstream proxy trusts headers only from **authorized upstream IPs/certificates/service identities**.
3. The backend explicitly configures **trusted proxies**, never marking the entire Internet or all private subnets as trusted.
4. Proxies agree on **hop ordering**, IPv4/IPv6 formatting, ports, `unknown` tokens, and duplicate headers.
5. Normalized client IPs may inform **rate limiting and investigations**, while sensitive authorization still requires authenticated identity.

If a cloud LB permits direct traffic bypassing the CDN/WAF, callers can forge XFF to match an allowlisted IP. Therefore **network origin restrictions** must accompany header trust policies.

### 9.4. PROXY Protocol and TLS Passthrough

**PROXY protocol** passes transport metadata from an LB to backends in passthrough or termination modes where supported. In a TCP passthrough flow using PROXY protocol:

~~~text
LB -> Backend TCP bytes:

[PROXY protocol header][TLS ClientHello][TLS handshake/data...]
~~~

The backend must parse PROXY protocol to **strip the header before passing TLS bytes to the TLS parser**. If the backend lacks support or has it disabled:

- The TLS server sees ASCII/binary PROXY bytes instead of a TLS record and fails the handshake.
- Conversely, if the backend requires PROXY protocol and the LB omits it, connections stall or fail parsing.
- If a listener lets arbitrary Internet clients send PROXY headers directly, attackers can **spoof source IP/metadata** because PROXY protocol performs no sender authentication.

**PROXY protocol is not a TLS proxy and does not encrypt its header.** If metadata on the LB–backend link needs confidentiality/integrity, use encrypted tunnels or network protections—never treat a framing prefix as cryptographic security.

### 9.5. Forwarded Scheme and Redirect/Cookie Risks

When clients use HTTPS while the proxy speaks HTTP to the backend, the app sees an HTTP socket and may emit:

- Redirects from HTTPS to HTTP, or **301/302 redirect loops** if middleware forces HTTPS redirects.
- Absolute links with the wrong host/scheme.
- Cookies missing `Secure` or having misconfigured `SameSite`.
- Broken OAuth/OIDC redirect URIs/callbacks.
- WebSocket URLs using `ws://` instead of `wss://`, breaking upgrades.

Provide **trusted external scheme/host** metadata from the proxy via framework-supported mechanisms, trusting only the **trusted proxy list**. Never enable "trust all forwarded headers" on directly reachable services.

Issue **HSTS** on HTTPS hosts per policy, but never treat HSTS as a fix for unverified backend TLS. `Secure` cookies and forwarded schemes must reflect the verified client-facing connection—never let clients inject `X-Forwarded-Proto: https` to fool the server.

### 9.6. NAT, Source Addresses, and Attribution Limits

In enterprise networks, VPN clients or Wi-Fi devices often undergo **SNAT** before reaching the LB. XFF/PROXY protocol preserves what was observed at **the proxy boundary**, not behind upstream NAT unless mappings are logged. Attribution requires correlating **NAT translation logs, DHCP leases, VPN/NAC identities, timestamps, and app sessions**.

Applying IP-based rate limits behind large NAT gateways risks **blocking entire offices or carrier groups**. For authenticated APIs, prefer rate limits keyed by verified principal/tenant/API key alongside IP where sensible.

## 10. HTTP/1.1, HTTP/2, gRPC, WebSocket, SSE, and HTTP/3/QUIC

### 10.1. One Reverse Proxy Does Not Automatically Understand Every Protocol

| Protocol / Scenario | Termination + L7 | Passthrough + L4 | Key checks |
| --- | --- | --- | --- |
| HTTP/1.1 HTTPS | Host/path/header routing, WAF, caching | Backend terminates HTTPS directly | Keep-alive, Host validation, header normalization |
| HTTP/2 over TLS | Stream multiplexing; per-request routing if L7 speaks H2 | Entire HTTP/2 connection pinned to one backend | ALPN `h2`, pseudo-headers, flow control, max streams |
| gRPC over HTTP/2 | Gateway must support gRPC/H2 and trailers | Backend handles gRPC directly | gRPC status/trailers, streaming, deadlines/timeouts, H2 upstream |
| WebSocket over HTTP/1.1 | Proxy must support Upgrade and connection lifetime | Backend handles upgrade | Idle timeout, sticky connection, graceful close |
| Server-Sent Events (SSE) | Supports streaming HTTP responses | Backend streams inside TLS | Buffering, timeouts, connection drain |
| HTTP/3 over QUIC | L7 proxy must support QUIC/HTTP/3; may translate to H2/H1 upstream | L4 UDP/QUIC LB by flow/CID if supported | UDP/443, QUIC CID, TLS-in-QUIC, retries/migration |
| Custom TLS over TCP | Needs protocol-aware app proxy or TCP mode | Well suited to TCP passthrough | Never apply HTTP WAF to non-HTTP payloads |
| Database TLS | Do not route raw SQL packets through HTTP reverse proxies | TCP load balancing possible depending on DB protocol | Auth, transactions, connection persistence |
| MQTT over TLS / custom IoT | Terminate only with protocol-aware gateway | L4 passthrough | Client certs, keepalive, stateful sessions, gateway policy |

**gRPC is not just "ordinary HTTPS requests."** Proxies must preserve HTTP/2 semantics, metadata, trailers, and stream lifetimes. L4 passthrough avoids HTTP translation at the LB yet offers weaker **per-request** load distribution because routing binds per **connection**.

### 10.2. HTTP/2 Connection Pooling, Coalescing, and Route Fairness

A single HTTP/2 connection carries **many concurrent streams**, meaning:

- L4 least-connections sees one client with hundreds of streams as **a single TCP connection**.
- L7 proxies can balance **per request/stream** across backends if supported and properly configured.
- A long-lived gRPC stream can pin load onto one backend, creating **imbalanced load** under connection hashing.
- Client connection coalescing carries strict certificate/origin conditions; never assume a TLS session for domain A can serve domain B without Host/authority authorization.

Measure **active connections and active streams/requests** separately; never assume TCP connection counts reflect API request volume.

### 10.3. WebSocket and Idle Timeouts

WebSockets hold long-lived connections, effectively making connection-level load balancing **session-sticky**. When terminating TLS, proxies must support WebSocket handshakes/upgrades (or HTTP/2/HTTP/3 equivalents) while managing **ping/pong, idle timeouts, and connection draining**.

Switching from termination to passthrough without testing WebSockets can expose clients to different certificates, unready backends, or lost WAF inspection on handshakes. Switching passthrough to L7 can break long streams due to **proxy timeouts or buffering**.

### 10.4. HTTP/3 and QUIC Take a Different Path from TCP

HTTP/3 runs over **QUIC over UDP**, embedding TLS 1.3 inside QUIC CRYPTO frames. A TCP proxy using SNI preread **cannot balance HTTP/3** on UDP/443; dedicated QUIC/UDP support is required.

**QUIC Connection IDs (CIDs)** enable connection migration and routing; load balancers must honor flows and CIDs per platform support. Never assume 5-tuple UDP hashing handles client IP migration smoothly.

When serving both HTTPS/TCP and HTTP/3/UDP, traffic follows two paths:

~~~text
Client TCP/443  -> HTTPS HTTP/1.1 or HTTP/2 -> TLS TCP proxy/LB path
Client UDP/443  -> HTTP/3 QUIC              -> QUIC-aware LB/path
~~~

Verify **firewalls on both TCP/443 and UDP/443**, equivalent WAF/DoS policies, dual-path observability, and fallback behavior when UDP is blocked. Never assume "port 443" means TCP only.

### 10.5. TLS Passthrough for Non-HTTP Protocols

Systems running Postgres/TLS, AMQP/TLS, MQTT/TLS, or custom binary protocols often use L4 passthrough so backends handle authentication natively. Keep in mind:

- Long-lived connections and stateful transactions need tailored **draining and affinity**.
- TCP health checks passing do not prove a broker or DB can process queries.
- Client mTLS or SASL/DB auth requires separate enforcement.
- **Database failover and consistency** cannot be solved by an L4 LB picking random backends.
- Connection-based balancing ignores pending queries, transaction durations, and stream load.

## 11. Load Balancing, Health Checks, Failover, and Connection Draining

### 11.1. Backend Selection Algorithms Are Largely Independent of TLS

Common algorithms:

| Algorithm | Decision unit | Pros | Risks / limitations |
| --- | --- | --- | --- |
| **Round robin** | Each connection or request (L4 vs. L7) | Simple for homogeneous backends | Slow or smaller backends receive equal share |
| **Weighted round robin** | Connections/requests by weight | Accounts for varying backend capacity | Static weights lag real-time CPU/latency |
| **Least connections** | Active connections | Helpful for varying connection lifetimes | Single HTTP/2 connection can hold many requests |
| **Least requests / least outstanding** | Active requests (when L7 proxy tracks them) | Better for variable request durations | Often unavailable at L4; long streams need separate handling |
| **Source-IP hash** | Client IP seen at LB | Deterministic affinity | Shared NAT collapses users; IP/VPN shifts redistribute |
| **Consistent hash** | Chosen routing/identity key | Minimizes churn on pool changes | Guard against client-controlled keys causing hot spots |
| **Cookie-based persistence** | LB/app-managed cookie | Preserves session/tenant affinity | Cookies need integrity, lifetime, and SameSite/Secure flags |
| **Random / power of two choices** | Healthy pool subset, load stats | Scales well on large pools | Depends on load metrics and implementation |

**Distributing L4 connections** is not **distributing L7 HTTP requests**. A single gRPC channel carrying 50,000 requests may hit a single backend for the entire life of that L4 TCP connection.

### 11.2. Multi-Level Health Checks

| Health check level | Verifies | Does NOT prove |
| --- | --- | --- |
| **TCP connect** | IP/port accepts connections | Valid TLS/cert, functioning HTTP app |
| **TLS handshake** | Endpoint completes TLS handshake; checks cert if configured | API business paths, DB, authorization |
| **HTTP health endpoint** | HTTP status/path/content per policy | Downstream dependencies or all tenants healthy |
| **Application readiness** | Service is ready for traffic per app definition | Every business transaction succeeds |
| **Synthetic end-to-end** | DNS → TLS → HTTP/API/identity on real client path | Every region or edge case |

Under **passthrough**, an L4 LB running only **TCP checks** can report "healthy" even when the backend's TLS certificate has expired or SNI fails. If the LB supports **active TLS checks**, configure matching **SNI, ALPN, CA trust, and hostname validation**; otherwise add external synthetic probes.

Under **bridging**, the proxy can accept client HTTPS while Leg-B TLS to the backend fails—often manifesting as **502 Bad Gateway** or proxy-specific errors, unrelated to the client's certificate.

### 11.3. Readiness and Startup Management

Do not admit a backend into the pool solely because a TCP port opened; it may still be:

- Loading keys/certificates, CA bundles, or mTLS configs.
- Initializing DB connection pools or caches.
- Syncing routing/tenant metadata.
- Waiting for a service mesh workload certificate.
- Recovering state after restart.

Readiness probes should check **essential traffic-serving prerequisites** without dangerous side effects. Probes executing heavy operations or full dependency graphs every second can trigger self-inflicted overload. Keep **liveness** and **readiness** semantically distinct.

### 11.4. Graceful Drain and Long-Lived Connections

When removing a backend for deployment or certificate rotation:

1. Mark the backend **ineligible for new connections/requests** via the LB.
2. Let existing connections/streams finish within an approved deadline.
3. For HTTP/2/gRPC, emit **GOAWAY** where supported so clients migrate new streams smoothly.
4. For WebSocket or custom TCP, enforce idle/max lifetimes, client reconnect backoff, and state recovery.
5. Shut down or rotate only after draining confirms critical sessions have closed.

An L4 passthrough LB cannot read HTTP/2 stream frames to know which requests remain active; it tracks only **TCP connection state**. Draining a multiplexed gRPC connection can therefore take longer than on an application-aware L7 proxy.

### 11.5. Affinity, Sticky Sessions, and Login State

If an app holds session state in node RAM, source-IP hashing or sticky cookies can reduce short-term errors, but note:

- Affinity **does not replace durable databases/session stores** for true HA.
- Affinity cookies differ from **HTTP login session cookies** and **TLS session tickets**.
- Mobile/VPN/CGNAT clients change IPs or share IPs; source-IP hashing does not identify users.
- Failed backends must fail over; affinity must never pin clients to dead nodes.
- Under passthrough, backends handle TLS and HTTP cookies directly; L4 LBs cannot route on cookies encrypted inside HTTPS.

### 11.6. TLS Session Resumption Across Multiple Backends

With edge termination, resumption between client and edge depends on **edge** state/ticket keys. With passthrough, **backends** issue tickets; if an L4 LB shifts a client to a backend lacking shared resumption state, the client falls back to a full handshake.

With bridging, **two independent resumption mechanisms** exist. If edge node A holds TLS A tickets while proxy → backend B opens fresh TLS B connections, resumption rates differ per leg.

Never share ticket keys indiscriminately across environments or tenants just to show "100% resumption hit rate." Protect **key scope, lifetime, rotation, failover, and full-handshake fallback**, especially with mTLS and multi-tenancy.

### 11.7. Return Paths and Stateful Firewalls

LBs may use **SNAT**, **DSR (Direct Server Return)**, TProxy, or other forwarding modes. If traffic must traverse a stateful firewall/NAT symmetrically and the return path diverges, connections time out even when health checks pass.

When deploying:

- Map paths from client to VIP, LB to backend, and backend return.
- Note every NATed IP/port and where true source IP is visible.
- Restrict firewall/ACL rules to necessary paths without **opening overly broad rules**.
- For DSR/source-IP preservation, verify routing, ARP/ND, VIP ownership, and intentional asymmetry per platform.
- Monitor connection resets, retransmissions, SYN backlogs, ephemeral port exhaustion, and conntrack state.

**TLS handshake failures can stem from network paths**, not just certificates—for example, when a backend receives ClientHello and its reply is dropped by asymmetric routing, surfacing on clients as "SSL handshake timeout."

## 12. PKI, Certificates, Private Keys, and Configuration Lifecycle

### 12.1. Certificate Map by Endpoint

| Model | Client-facing certificate | Internal certificate | Where must private keys reside? |
| --- | --- | --- | --- |
| Termination + HTTP | `api.example.test` at edge | None on backend leg | Edge or edge key service |
| Bridging | `api.example.test` at edge | `orders.internal.example.test` at backend | Edge holds key A; backend holds key B; proxy may hold mTLS-B client key |
| Passthrough | `api.example.test` on each TLS backend | Optional downstream TLS behind backend ingress | Backend (or backend TLS service), never L4 LB |
| Multi-tenant virtual host | Per-tenant/host cert/SAN | Per-layer service cert | Isolated key scopes, IAM, and rotation |

These represent **logical ownership**; in practice, HSMs, hardware accelerators, or managed certificate services hold private keys without exporting files. What matters is **which identities/teams can use the keys**, not merely directory paths.

### 12.2. Proper Certificate Validation

Whenever a client verifies a server or a proxy verifies a backend, check:

1. Certificate chain leads to an approved CA/trust anchor.
2. Certificate validity window and synchronized system clocks.
3. Hostname/identity matches an appropriate SAN; never rely arbitrarily on Common Name alone.
4. Key usage / extended key usage policies match (`serverAuth`/`clientAuth` as applicable).
5. Signature algorithms, key sizes, and TLS versions meet security baselines.
6. Revocation controls per platform and policy (OCSP/CRL or alternative mechanisms).
7. Trust stores / CA bundles stay updated and synchronized across clusters.

**Never use `insecure skip verify` / `verify none` in production** to silence bridging certificate errors. Fix the **CA, SAN/SNI, DNS, and lifecycle** properly. If a backend lacks a valid SAN, issue a proper certificate rather than accepting an unverified peer.

### 12.3. Zero-Downtime Rotation

A standard workflow:

1. Inventory expiring certificates and every consumer, including **edges, origins, mTLS proxies, and service meshes**.
2. Issue new certificates/keys and store them via an approved secret manager/managed service.
3. Distribute updated trust roots **before** switching certificates if the CA changes.
4. Apply via hot reload / graceful deployment with strict file/secret permissions.
5. Verify a **fresh full TLS handshake** and chain for every hostname/SNI/ALPN—do not rely on resumed sessions.
6. Test proxy → backend connections **from the actual proxy nodes**, checking backend name validation and client mTLS if enabled.
7. Monitor handshake failures, 5xx, p95, active connections, and certificate expiry.
8. Retire old certs/keys after the grace window, keeping audit logs and controlled rollback options.

**Session resumption may skip resending the server certificate.** A probe reusing an old session ticket **does not prove the new certificate is active**. Always force a fresh full handshake with the expected SNI and verify the live chain.

### 12.4. Risks of Sharing Keys Across Environments

A wildcard certificate may legitimately span subdomains under policy, yet sharing **one certificate/key** across production, staging, and contractor services **expands blast radius if the key leaks**. Similarly, review TLS ticket keys shared across multiple edge clusters or tenants.

For strong tenant isolation:

- Prefer separate certificates/keys per tenant or hostname.
- Isolate secret stores, IAM/RBAC, and deployment pipelines.
- Separate permission to read public certificates from permission to use private keys.
- Never allow staging workers to load production keys merely because they share an LB.
- Audit secret exports/accesses, timestamps, and principals.

### 12.5. Cryptographic and Protocol Baseline

Establish clear baselines:

- Prefer **TLS 1.3** where supported; retain **TLS 1.2** only with approved compatibility requirements and strong cipher suites.
- Disable **TLS 1.0/1.1** and weak ciphers/key exchanges per organizational standards.
- Require forward secrecy, approved groups/ciphers, and bounded ticket lifetimes/resumption.
- Restrict **ALPN protocols** to required sets (e.g., HTTP/2, gRPC, HTTP/1.1).
- Validate HTTPS redirects, **HSTS**, and certificate hostnames at client-facing edges.
- When TLS B uses internal PKI, protect the **trust store/CA** rather than trusting arbitrary self-signed certs.

**TLS versions and ciphers may differ between the two bridging hops**, but any divergence must be intentionally reviewed so neither leg becomes a neglected weak link.

### 12.6. Private Key Compromise Incident

When private key compromise is suspected:

1. Identify all **hostnames, endpoints, nodes, regions, and tenants** using the key.
2. Revoke and rotate the certificate under PKI and secret-compromise procedures.
3. Rotate affected **ticket keys, TLS session resumption state, and client/server auth** if impacted.
4. Never keep traffic flowing on a suspected compromised key just because rollback is inconvenient.
5. Re-verify every TLS hop, new certificates, and application authorization.
6. Audit secret access logs, export paths, and potential payload exposure.

Never claim **all past TLS traffic can be decrypted** upon key theft: actual impact depends on TLS version, key exchange (forward secrecy), ticket keys/state, and captured data. Assess strictly from evidence and negotiated algorithms.

## 13. WAF, IDS/IPS, Firewalls, and Trust Boundaries

### 13.1. A WAF Can Only Inspect What It Can See

A **Web Application Firewall (WAF)** enforces HTTP policies at the inspection point. When TLS terminates before or at the WAF, it can inspect:

- HTTP method, path, query, headers, and body per capabilities.
- SQLi/XSS signatures, patterns, and suspicious behavior.
- API schema/JSON validation where configured, rate limits, and bot rules.
- Trusted session/identity context.

If TLS **passes through the WAF** without decryption, the WAF at that point **cannot inspect HTTP payloads**. You may place a WAF at an **internal backend ingress after TLS termination**, which represents a **different enforcement point** with distinct latency, coverage, and management properties.

**A WAF does not catch everything**, especially business authorization flaws, IDOR/BOLA, backend SSRF, transaction logic bugs, or bypass traffic. Maintain app-level authn/authz, input validation, and security controls.

### 13.2. Firewalls and IDS/IPS Outside TLS

Under passthrough, network devices can still control **IPs, ports, connection rates, volume, and visible TLS metadata**. NIDS/IPS can evaluate flows, TLS handshake fingerprints, and anomalies per product, without inspecting undecrypted plaintext HTTP.

Under termination, edges produce richer **HTTP/WAF logs**; sensors on **client→edge** still see **ciphertext**, while sensors on **edge→backend HTTP** see plaintext if placed inside an authorized zone. Under TLS bridging, network sensors behind the edge also see ciphertext unless endpoint logging/visibility is collected.

Therefore, **IDS/IPS + SIEM correlation** requires knowing **whether each sensor sits before or after TLS termination**, which paths bypass sensors, and whether sensor placement complies with privacy/compliance rules.

### 13.3. Protecting Origins from Edge-Bypass Access

A common insecure architecture:

~~~text
Internet Client -> CDN/WAF -> origin API
                   (WAF enforced)

Internet Client ------------> origin API public IP
                   (WAF bypassed)
~~~

If an origin exposes a public IP/port and relies solely on an HTTP header claiming "came through CDN," callers can connect directly, forge that header, and bypass the WAF. Defenses:

1. Restrict origin network reachability via **firewalls/security groups/ACLs/private links** where possible.
2. Authenticate **edge/proxy identity** on the origin hop (e.g., mTLS or provider-supported mechanisms).
3. Never trust **X-Forwarded-For/Host/Proto or client-cert headers** from unauthenticated sources.
4. Enforce independent backend authorization even for traffic arriving through the WAF.
5. Monitor **direct-origin attempts** and changes to DNS, routes, or network policies.

CDN-IP allowlists work only if **IP lists and shared-infrastructure risks** are managed; if CDN IPs are shared across tenants, enforce **additional authentication** per provider guidance.

### 13.4. Host Confusion, SSRF, and Request Smuggling

When an L7 proxy terminates TLS and forwards HTTP to backends, vulnerabilities arise if **proxy and backend parse HTTP inconsistently**:

- **Host-header injection:** building redirects, reset links, or tenant selection from unvalidated client-sent Host/authority.
- **HTTP request smuggling/desync:** hops disagreeing on request boundaries, `Content-Length`/`Transfer-Encoding`, or HTTP/2→HTTP/1.1 translation.
- **SSRF via proxy routing:** clients controlling upstream URLs or internal destinations accepted by the proxy.
- **Forwarded header spoofing:** backends trusting client-forged IP/identity/scheme headers.
- **Path normalization mismatch:** differing handling of percent-encoding, dot segments, or repeated slashes.
- **Cache poisoning:** cache keys omitting Host/headers/identity or caching private data.

**Design controls:** allowlist backend origins/vhosts, normalize HTTP consistently, cap headers/bodies, prohibit dynamic upstreams from untrusted input, rely on trusted forwarding metadata, and test protocol edge cases in authorized labs.

### 13.5. DDoS and TLS Handshake Performance

TLS termination consumes **CPU for handshakes, certificate operations, connection state, HTTP parsing, and WAF rules**. Connection floods can exhaust resources before clients send complete HTTP requests.

Platform controls include:

- Edge capacity, connection admission/rate limiting, and SYN protection at the right layer.
- TLS 1.3, properly scoped session resumption, and keep-alive/HTTP/2 pooling.
- WAF/API rate limits keyed by route and verified identity post-termination.
- L4 controls ahead of TLS for transport floods.
- Backpressure, max connections, bounded queues, and sensible timeouts.
- Monitoring **full/resumed handshakes, handshake failures, TCP resets, CPU, and p95/p99**.

**Never enable 0-RTT globally as a DDoS mitigation**: early data adds replay risk and still requires processing without replacing admission controls.

### 13.6. Internal Networks and Segmentation

A private-IP backend does not mean every workload in the VPC should reach it. Architecture:

~~~text
Internet client
   |
Edge WAF/VIP: only TCP/443 (and UDP/443 if HTTP/3 supported)
   |
Edge -> API backends: approved TLS/HTTP ports only
   |
API -> Database: required identity/port/flow only
   |
Management network: admin APIs, TLS secrets, isolated logging
~~~

Enforce **security groups/firewalls/NetworkPolicies, identity/authorization, and auditing**. Under passthrough, backends defend HTTP and peer TLS directly; under bridging, proxies authenticate backends; under plaintext offloading, network/host exposure risks must be explicitly accepted.

## 14. Cloud, Kubernetes, and Service Mesh Deployments

### 14.1. Classify Service Layers Rather Than Relying on Product Names

Cloud names such as **application load balancer, network load balancer, application gateway, ingress proxy, or edge front door** suggest capabilities, yet **do not tell you the active TLS mode**. Depending on provider and target type, a network LB may offer a TLS listener or pure TCP passthrough; application LBs commonly terminate HTTPS and route HTTP, while re-encryption, mTLS, and HTTP/3 support vary.

| Service category | Possible models | Must verify |
| --- | --- | --- |
| Cloud **L7 application LB** | Client TLS termination, HTTP routing, optional HTTPS targets | Does it verify backend cert/SAN? Support mTLS/HTTP2/gRPC/QUIC? |
| Cloud **L4 network LB** | TCP/UDP passthrough, NAT/DSR, or TLS listener | Does TLS really end at LB or target? Source-IP preservation & PROXY protocol? |
| CDN / managed WAF | Client TLS termination, L7 WAF, TLS to origin | Origin network locks, origin cert/mTLS, key scope, logging |
| Managed API gateway | TLS termination, authn/authz, API routing | Backend TLS, request/header normalization, quotas, identity propagation |
| Kubernetes Ingress Controller | HTTP(S) reverse proxy, typically edge TLS termination | TLS Secret/refs, IngressClass/controller behavior, upstream scheme |
| Kubernetes Service `LoadBalancer` | L4 network exposure via cloud integration | Do not assume K8s Service terminates TLS by itself |
| Kubernetes Gateway API implementation | Gateway/listeners/HTTPRoute or TLSRoute as supported | TLS mode, certificates, route attachment, controller feature parity |
| Service mesh gateway/sidecar | TLS termination, mTLS origination, or mesh passthrough | Sidecar identity, trust domain, cert rotation, authorization |

**Conceptual examples:** AWS offers Application Load Balancers and Network Load Balancers with distinct behaviors; Azure offers Application Gateway/Front Door and Load Balancer; Google Cloud offers multiple application and network load balancers. Never copy settings across types just because they are called "load balancers." Verify version, region, listeners, target groups, and backend types in your live environment.

### 14.2. Kubernetes Ingress and TLS Secrets

A typical Kubernetes Ingress manifest for HTTPS termination looks like:

~~~yaml
# ILLUSTRATIVE STRUCTURE ONLY — not a deploy-ready production manifest.
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: orders-https
  namespace: orders
spec:
  ingressClassName: approved-ingress-class
  tls:
    - hosts:
        - api.example.test
      secretName: api-example-test-tls
  rules:
    - host: api.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: orders-service
                port:
                  number: 8080
~~~

**Meaning:** in many Ingress controllers, the controller loads the certificate/key from the referenced Secret, terminates TLS, and forwards HTTP to Service port 8080. However, the **Ingress API does not inherently guarantee mTLS, upstream HTTPS verification, or security headers**; those depend on the **IngressClass, controller implementation, and annotations/policies**.

Specifically:

- Protect private-key Secrets via **Kubernetes RBAC, encryption at rest, namespace boundaries, and secret management**; never commit them to Git.
- Other namespaces or service accounts must never read another namespace/tenant's production TLS Secrets.
- To enforce **TLS to pods/backends**, explicitly configure **upstream HTTPS/mTLS** per controller, Gateway, or mesh support—never assume ingress TLS implies upstream TLS.
- **Passthrough** is not universally guaranteed across all standard Ingress implementations; some require controller extensions/CRDs or Gateway API modes.
- Service `type: LoadBalancer` exposes an external VIP without automatically providing HTTP WAF or certificate verification.

### 14.3. Gateway API and Route Delegation

In the Gateway API, a **Gateway** defines listeners paired with **Routes**. Depending on controller/version support, an HTTPS listener can terminate TLS and route L7 via `HTTPRoute`, while TLS passthrough may use **TLSRoute** or an implementation-supported mode.

Verify:

1. Whether the **listener protocol/TLS mode** is actually terminate or passthrough.
2. Which routes may **attach** to the listener under namespace and route admission policies.
3. Which namespace/Secret **CertificateRefs** point to, and cross-namespace reference controls if permitted.
4. SNI/hostname matching, unknown-host handling, and route conflict resolution.
5. `BackendRefs`, `BackendTLSPolicy`, or implementation-supported backend verification.
6. Controller status conditions such as **Accepted, ResolvedRefs, Programmed**, or equivalents.

Never equate **"Gateway API accepted the YAML"** with **"the network dataplane enforces backend TLS verification and isolation."** Inspect the generated controller config and run end-to-end TLS/API tests.

### 14.4. Service Mesh and Workload Identity

Within a mesh, traffic may flow:

~~~text
Client
  -> External Gateway (TLS A, edge policy)
  -> Ingress/sidecar (mTLS B)
  -> Orders sidecar (mTLS C)
  -> Orders process (localhost HTTP or another TLS hop)
~~~

Every TLS termination point **marks a trust boundary**. Workload certificates encode service/namespace/trust-domain identities; mesh authorization should enforce principals/services rather than IPs alone. Still:

- NetworkPolicies remain necessary to constrain reachability and egress.
- A sidecar proxy cannot protect in-process data if the application itself is compromised.
- Workload certificates have distinct lifecycles and rotations from client-facing public certificates.
- If a sidecar terminates mTLS and sends plaintext to the local process, secure host/pod isolation and local trust boundaries accordingly.
- Connections bypassing the sidecar or targeting excluded ports may evade mesh policies.

### 14.5. Multi-Cluster and Multi-Region

An application gateway in Region A may terminate TLS and forward to backends in Region B. Across regions:

- **Internal hops are longer** and cross administrative boundaries, so never treat plaintext backends as "safe internal traffic" merely because both regions belong to the same organization.
- Verify private DNS zones, peering/VPN routes, and firewalls for real backend IPs.
- Backend SANs/CAs in Region B must validate cleanly from Region A proxies, especially during failover.
- Edge and upstream TLS session resumption states shift when LBs steer across nodes/regions.
- Health checks must separate **region unreachable** from **invalid backend TLS**.
- Prevent over-sharing ticket keys across tenants/clusters purely to boost resumption hit rates.

**Passing a cloud health check does not replace application/TLS tests from real client regions**, especially with split DNS, WAF, header routing, or SNI virtual hosting.

### 14.6. Multiple Trust Domains and Zero Trust Models

Under Zero Trust, "inside the VPC" is never automatically trusted. Requirements:

1. Authenticate **each hop** appropriately.
2. Authorize access by **service identity, user identity, and resource policy**.
3. Restrict backend networks strictly to authorized gateways.
4. Monitor changes to TLS secrets, certificates, and proxy routes.
5. Place WAF/authorization at authorized plaintext inspection points.
6. Separate production/staging, tenants, and trust domains across keys and routes.

## 15. Illustrative Configs: NGINX Termination + Re-encryption and Stream Passthrough

This section gives **learning templates** highlighting key settings. They are **two mutually exclusive configs** on the same TCP/443 listener, not two blocks to run simultaneously on the same IP:port. **Never deploy templates verbatim to production**: add rate limiting, monitoring, timeouts, CA/cert lifecycle, config validation, trusted ingress, mTLS policies, and version-verified syntax.

### 15.1. L7 HTTPS Termination + HTTPS Upstream

Assume NGINX runs with HTTP/TLS proxying support. In the lab network, backends listen at `10.20.10.11:8443` with certificate SAN **orders.internal.example.test** signed by a trusted internal CA.

~~~nginx
# ILLUSTRATIVE: snippet belonging inside NGINX's http { ... } context.
upstream orders_pool {
    server 10.20.10.11:8443;
    server 10.20.10.12:8443;
    keepalive 32;
}

server {
    listen 443 ssl;
    server_name api.example.test;

    ssl_certificate     /etc/nginx/tls/api.crt;
    ssl_certificate_key /etc/nginx/tls/api.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    location / {
        proxy_pass https://orders_pool;

        # TLS B: proxy verifies exact backend hostname + CA.
        proxy_ssl_server_name on;
        proxy_ssl_name orders.internal.example.test;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/pki/backend-ca.pem;
        proxy_ssl_verify_depth 3;

        # Edge directly faces clients; overwrite known metadata.
        # If placed behind a CDN, redesign trusted proxy chain handling.
        proxy_set_header Host api.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Request-ID $request_id;

        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }
}
~~~

**Reading the configuration:**

- **listen 443 ssl** terminates TLS A at NGINX.
- **proxy_pass https://orders_pool** opens TLS B to backends—**not passthrough**.
- **proxy_ssl_server_name on** and **proxy_ssl_name** set upstream SNI/verified name; **proxy_ssl_verify on** with a trusted CA enforces verification.
- **proxy_set_header X-Forwarded-For $remote_addr** overwrites client-supplied XFF when NGINX is the first Internet-facing edge; **it would lose the client IP behind a CDN**, where you must authenticate CDN peers and configure `real_ip`/trusted chains.
- **proxy_http_version 1.1** is illustrative for HTTP upstreams; **do not reuse as-is for gRPC upstreams**, which require gRPC/HTTP/2 proxying.
- Omitted here for brevity: WAF, HSTS, default server, body limits, timeouts, DNS resolver, upstream mTLS client cert, active health checks, and error pages.

If backends require **mTLS B**, add NGINX's client certificate and configure backend CA/policy; **NGINX's certificate does not represent external clients**.

**Important:** NGINX OSS vs. Plus, modules, runtimes, and versions differ in health checks, upstream HTTP/2, and TLS directives. Always run **syntax checks and functional/negative tests** on your exact managed build.

### 15.2. L4 TCP TLS Passthrough by SNI

Example using NGINX **stream** with the **ssl_preread** module compiled/enabled:

~~~nginx
# ILLUSTRATIVE: snippet belonging inside NGINX's stream { ... } context.
map $ssl_preread_server_name $tls_upstream {
    api.example.test 10.20.10.11:8443;
    default          127.0.0.1:9;  # never route unknown SNI to sensitive backends
}

server {
    listen 443;
    ssl_preread on;
    proxy_connect_timeout 5s;
    proxy_timeout 120s;
    proxy_pass $tls_upstream;
}
~~~

**Meaning:**

- No `listen ... ssl`, no server certificate/private key on the NGINX stream listener; backend **10.20.10.11:8443** presents the certificate for **api.example.test**.
- **ssl_preread** reads visible ClientHello metadata **without decrypting HTTP**.
- Unknown SNI routes to an unused local lab port so connections fail closed; production should enforce an **explicit reject/default policy** and monitor attempts.
- If the backend certificate lists **orders.internal.example.test** while clients request **api.example.test**, handshakes **will fail**: the backend must hold a valid certificate for **api.example.test** (or use matching TLS virtual hosting).
- With ECH, `ClientHelloOuter` may hide true SNI; **SNI preread routing cannot guarantee target selection**.
- Backend TCP connections do not automatically preserve client source IPs; check SNAT/PROXY protocol and backend listeners.

Both snippets use **TCP/443**; supporting HTTP/3/QUIC requires a dedicated **UDP/443** path rather than tweaking TCP stream parameters.

### 15.3. PROXY Protocol: Sender and Receiver Must Match

To send PROXY protocol from an LB to a TLS backend:

~~~text
L4 LB:
  proxy_protocol = enabled, sent only to trusted backends

Backend TCP listener:
  expect_proxy_protocol = enabled
  parse PROXY header BEFORE TLS record handling
  accept ONLY from approved LB peers

Firewall:
  backend port reachable only from trusted LB source identities/networks
~~~

This is **pseudo-configuration**, not vendor syntax. Mismatches where one side enables PROXY protocol and the other does not **break TLS handshakes**. Exposing a PROXY-protocol listener directly to untrusted clients lets callers spoof source IPs.

### 15.4. Security-Intent YAML Policy

~~~yaml
# Design intent ONLY — NOT a manifest for cloud/NGINX/HAProxy.
service: orders-api
public_host: api.example.test
client_transport: HTTPS-over-TCP
tls_mode: bridging
front_end:
  tls_versions: [TLSv1.3, TLSv1.2]
  server_certificate_owner: edge-security
  mTLS_client_auth: required_for_partner_routes
  waf: enabled
  trusted_http_forwarders: approved_only
back_end:
  endpoints:
    - 10.20.10.11:8443
    - 10.20.10.12:8443
  protocol: HTTPS
  hostname_to_verify: orders.internal.example.test
  ca_bundle: internal-service-ca
  verify_server_certificate: true
  mTLS_proxy_identity: edge-orders-service
  access_policy: edge_only
  health_check: HTTPS-with-hostname-validation-and-app-readiness
traffic:
  algorithm: least_requests
  connection_drain: reviewed_for_websocket_and_grpc
  fallback_on_tls_verification_failure: deny_upstream
monitoring:
  distinguish_downstream_tls_and_upstream_tls: true
  report_unexpected_sni_and_certificate_expiry: true
  do_not_log_secrets: true
~~~

When translating intent to real products, features like **per-route mTLS, least requests, active HTTPS health checks, or upstream validation** may differ by edition or license. Never substitute `verify none` or silently drop policies without documenting the architectural gap.

## 16. Controlled Lab: Proving Where TLS Terminates

**Objective:** distinguish client-observed certificates from origin certificates, observe TLS A vs. TLS B, test SNI passthrough, test unknown hosts, and analyze client-IP metadata. Use only localhost or authorized lab networks; never sniff others' traffic or probe production apps.

### 16.1. Lab Topology

| Component | Lab endpoint | Certificate by role |
| --- | --- | --- |
| Simulated client | localhost | Trusts lab CA or specified test certificate |
| Edge HTTPS proxy | `127.0.0.1:443` (or alternate lab port) | SAN: `api.example.test` |
| Backend Orders TLS | `10.20.10.11:8443` | SAN: `orders.internal.example.test` (bridging) or `api.example.test` (passthrough) |
| Standby backend | `10.20.10.12:8443` | Certificate matching active mode |
| WAF/L7 policy | Runs at edge termination | Sees HTTP after TLS A |
| Client origin identity | Lab mTLS cert if tested | Trusted only after verification |
| Monitoring | Proxy/backend logs | TLS handshake, SNI, verified peer, backend, and HTTP code |

**The same service need not share identical certificates across all hops**, yet each hop's certificate must validate for the name checked by its peer. Under passthrough, the client sees the **backend's** certificate; under bridging, the client sees the **proxy's** certificate.

### 16.2. Preparing Test Certificates

On a Linux/macOS lab host or OpenSSL shell:

~~~bash
umask 077
mkdir -p "$HOME/tls-proxy-lab"
cd "$HOME/tls-proxy-lab"
chmod 700 .

# Self-signed certificates strictly for lab exercises.
openssl req -x509 -newkey rsa:2048 -nodes \
  -keyout edge.key -out edge.crt -days 1 \
  -subj "/CN=api.example.test" \
  -addext "subjectAltName=DNS:api.example.test"

openssl req -x509 -newkey rsa:2048 -nodes \
  -keyout backend.key -out backend.crt -days 1 \
  -subj "/CN=orders.internal.example.test" \
  -addext "subjectAltName=DNS:orders.internal.example.test"
~~~

Trust each self-signed lab certificate **explicitly with `-CAfile` or `--cacert`** rather than disabling TLS checks. To mirror production PKI more closely, create a lab CA signing both names, protect the CA key, and never commit keys/certs to Git.

The two certificates above serve **bridging**. To run passthrough for `api.example.test`, the **backend must hold a certificate valid for `api.example.test`**, not `backend.crt` bearing only `orders.internal.example.test`.

### 16.3. Testing Backend TLS Directly

If the lab backend runs as a TLS server on loopback port 8443:

~~~bash
# Terminal A: listen strictly on loopback in the lab.
openssl s_server \
  -accept 127.0.0.1:8443 \
  -cert backend.crt -key backend.key \
  -tls1_3 -www
~~~

Terminal B tests with the actual backend hostname:

~~~bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername orders.internal.example.test \
  -verify_hostname orders.internal.example.test \
  -verify_return_error \
  -CAfile backend.crt -brief
~~~

**Expected:** trust and hostname verification succeed against the lab CA file; verifying `api.example.test` against this certificate **must fail** hostname validation. Never pass flags that disable verification to bypass hostname errors. Option syntax varies across OpenSSL versions; check `--help` on your installed build.

### 16.4. Testing Client-Facing TLS Under Termination

When the lab proxy terminates TLS for `api.example.test`, pass **matching SNI and HTTP Host** even without DNS pointing to localhost:

~~~bash
curl --resolve api.example.test:443:127.0.0.1 \
  --cacert edge.crt \
  --head --verbose \
  https://api.example.test/
~~~

Verify:

1. The client receives **edge.crt** with SAN `api.example.test`.
2. The proxy HTTPS handshake succeeds without disabling CA or hostname checks.
3. The proxy records the corresponding HTTP access log.
4. Under bridging, the proxy opens TLS B and **verifies** the backend certificate.
5. The backend sees the proxy as TLS peer and **does not automatically see original client certs** across TLS B.
6. If the backend is unreachable, the proxy returns 502/503/504 while TLS A still succeeds.

**Getting HTTP 200 from `curl` to the edge does not prove upstream TLS verification is active.** Run negative wrong-cert tests and inspect TLS B logs/configs.

### 16.5. Verifying Passthrough

Switch to the **alternative L4 TCP passthrough configuration** (not sharing TCP/443 simultaneously with L7 termination). The lab backend needs a certificate for **api.example.test**:

~~~bash
openssl s_client \
  -connect 127.0.0.1:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -CAfile passthrough-backend-api.crt \
  -brief
~~~

`passthrough-backend-api.crt` here represents a **lab-generated backend certificate** carrying SAN `api.example.test`. **Expected:** the client sees the backend's certificate; the L4 LB logs no HTTP path/body, though it may log TCP flows and SNI if enabled. The backend receives ClientHello and handles certificates/mTLS directly.

### 16.6. Unknown SNI Must Fail Closed per Policy

~~~bash
openssl s_client \
  -connect 127.0.0.1:443 \
  -servername unknown.example.test \
  -brief
~~~

In **SNI passthrough routing**, unknown hostnames **must never route to admin or alternate-tenant backends**. Connections should reject per lab policy with route decisions logged. In **L7 termination**, the default virtual host must similarly reject arbitrary Hosts.

### 16.7. Testing Client IP/Header Spoofing in the Lab

When the edge directly faces clients and is configured to **replace X-Forwarded-For**, a harmless test sends forged headers:

~~~bash
curl --resolve api.example.test:443:127.0.0.1 \
  --cacert edge.crt \
  -H "X-Forwarded-For: 192.0.2.200" \
  -H "X-Forwarded-Proto: http" \
  -H "X-Authenticated-Client: forged-lab" \
  https://api.example.test/debug/request-metadata
~~~

`/debug/request-metadata` is solely a **self-created lab mock endpoint**, never exposed in production. Verify:

- The backend **does not treat `192.0.2.200` as trusted client IP** when the edge is the first hop overriding XFF.
- The backend rejects **`forged-lab`** as verified mTLS identity.
- The external scheme remains HTTPS per proxy policy rather than client-overridden HTTP.
- Debug endpoints do not dump credentials, secrets, or excessive private data into logs.

Some frameworks parse forwarded headers automatically; configure trusted proxies at the app layer too, since edge overrides alone fail if bypass paths exist.

### 16.8. Testing Backend Certificate Verification

Configure the lab backend to present a certificate **without SAN `orders.internal.example.test`** or signed by an untrusted CA, then query the edge:

~~~text
Client TLS A:
    Edge certificate api.example.test: valid.

Proxy TLS B:
    Backend certificate orders.internal.example.test: INVALID
    due to wrong SAN or untrusted CA.

Expected:
    Proxy does NOT send HTTP requests to the misidentified backend.
    Proxy logs upstream TLS verification failure.
    Client receives 502/503/5xx per proxy, NEVER
    200 from an unverified backend.
~~~

**Never "fix" a failing negative test by disabling verification.** Correct the SAN, CA, SNI, and certificate lifecycle. If the proxy still returns HTTP 200 with an invalid backend cert, verify whether traffic actually hit the altered backend or verification is turned off.

### 16.9. Allow/Deny Test Matrix

| ID | Scenario | Expected outcome | Evidence |
| --- | --- | --- | --- |
| L01 | Valid client TLS to edge termination | TLS A succeeds | Edge certificate SAN, TLS version/cipher |
| L02 | Client connecting via passthrough | Backend certificate presented directly | Client TLS trace and backend handshake log |
| L03 | Bridging with valid backend cert | TLS B verified; app serves HTTP | Proxy verify logs, backend request |
| L04 | Bridging with wrong backend SAN | **Upstream request blocked** | Proxy TLS verify error, appropriate 5xx |
| L05 | Bridging with untrusted backend CA | Reject backend peer | Chain verify error, no backend processing |
| L06 | L4 unknown SNI | Fails closed; never routes to sensitive backend | Route log and backend access counts |
| L07 | Client spoofs XFF/XFP | Edge strips/overwrites per policy | Backend metadata excludes forged values |
| L08 | Client spoofs mTLS identity header | Never treated as authenticated principal | Header stripping and app denial |
| L09 | HTTP/2 client, HTTP/1.1 upstream | Supported semantics preserved if enabled | ALPN and backend logs |
| L10 | gRPC over L7 | H2/trailers/streams function properly | gRPC status/deadlines |
| L11 | Valid vs. invalid client mTLS | Allowed/denied accurately at responsible TLS endpoint | Certificate verification and authorization |
| L12 | Backend TCP port open while app unready | Health readiness does not mark healthy falsely | App/synthetic check and backend selector |
| L13 | Backend failover and draining | New connections shift to healthy nodes; existing streams drain | Connection/stream counts, error rates |
| L14 | Lab PROXY protocol mismatch | Handshake failure categorized cleanly | Backend parser/log and LB config |
| L15 | Tickets after key rotation | Full handshake fallback works cleanly | Full/resumed metrics and TLS success |
| L16 | UDP/443 blocked | HTTP/3 falls back per client policy; TCP/443 stays up | QUIC/TCP logs |
| L17 | Edge HTTPS OK while origin cert fails | TLS B alert raised; verification remains enabled | Edge/origin per-hop metrics |
| L18 | ECH or hidden SNI per lab capabilities | SNI-preread limits documented | Effective route and policy coverage |
| L19 | Direct origin request bypassing edge | Blocked by network/identity policy | SG/ACL, origin access logs |
| L20 | Unauthorized network path to backend | Denied even when private IP is known | Firewall/NetworkPolicy counters |

**Note:** Execute L14, L16, and L18 only where lab-supported without disrupting shared networks. Record **timestamp, source, TLS endpoint, certificate, expected outcome, observed outcome, and deviations** for each test.

## 17. Troubleshooting: Pinpointing TLS A, TLS B, L4, or Application Failures

### 17.1. Don't Start by Asking "Is SSL Broken?"

When a client reports an HTTPS error, verify **the path, TLS termination point, and failure stage**:

1. Which **DNS** answer and **VIP/IP** is the client hitting?
2. Is the client using **TCP/443 or UDP/443 (HTTP/3)**?
3. Does TLS actually terminate at the **edge or backend**?
4. Did the client send the right **SNI and ALPN**, and which hostname's cert did the endpoint present?
5. Under bridging, does **TLS B to the backend** validate CA/SAN and pass routing/firewalls?
6. Post-handshake, did failure occur at **HTTP parsing, WAF, auth, routing, health checks, or the backend**?
7. Do failures vary across nodes, regions, SNI hosts, TLS versions, or request types?

Passive packet captures outside the TLS termination point cannot read HTTP bodies. Combine **TLS termination logs**, proxy access/error logs, health status, flow logs, and application logs.

### 17.2. Investigation Decision Tree

~~~mermaid
flowchart TD
  A["Client sees HTTPS / TLS / 5xx error"] --> B{"DNS and transport to VIP valid?"}
  B -- "No" --> B1["Check DNS, routing, firewall,\nNAT, TCP/UDP, QUIC fallback"]
  B -- "Yes" --> C{"TLS A / client-facing TLS valid?"}
  C -- "No" --> C1["Check SNI, cert SAN/CA,\nTLS versions, ALPN, mTLS"]
  C -- "Yes" --> D{"Termination/bridging or passthrough?"}
  D -- "Termination / bridging" --> E{"Proxy selected right HTTP route/backend?"}
  E -- "No" --> E1["Host, path, trusted headers,\nWAF policy, and route rules"]
  E -- "Yes" --> F{"Upstream TLS B or backend HTTP working?"}
  F -- "No" --> F1["Backend CA/SAN/SNI, health,\nnetwork, mTLS B, and timeouts"]
  F -- "Yes" --> G["Check application auth,\nHTTP status, database, and SLOs"]
  D -- "Passthrough" --> H{"SNI route and backend TLS valid?"}
  H -- "No" --> H1["SNI/ECH, backend cert,\nPROXY header, backend listener"]
  H -- "Yes" --> I["Check backend application\nand connection/stream state"]
~~~

**If client TLS A succeeds and returns HTTP 502**, do not blame the client-facing server certificate. The **edge likely completed HTTPS cleanly** and failed upstream—potentially due to TLS B certificate verification failure.

### 17.3. Symptom-to-Cause Matrix

| Symptom | Common causes | Priority checks |
| --- | --- | --- |
| Client certificate hostname mismatch | SNI routed to wrong vhost, wrong backend SAN in passthrough, wrong DNS/VIP | Cert seen by client, SNI, selected backend |
| TLS handshake timeout before HTTP | Firewall/route/NAT, TLS mode mismatch, dead backend listener | TCP/QUIC flows, ClientHello & reply, routing |
| Proxy returns 502 Bad Gateway | Backend TLS verification failed, port/protocol mismatch, upstream reset | Proxy error log, backend TLS B, service readiness |
| Proxy returns 503 Service Unavailable | No healthy backend in pool, circuit breaker, or quota policy | Upstream health list, readiness, capacity |
| Proxy returns 504 Gateway Timeout | Slow/unresponsive upstream, timeout, or asymmetric return path | Request trace, backend latency, firewall conntrack |
| HTTP redirect loop | Backend sees HTTP and misreads untrusted/wrong scheme | `X-Forwarded-Proto`, trusted proxy config, redirect rules |
| All client IPs show proxy IP | SNAT/TCP proxy, missing trusted XFF/PROXY | L4 topology, backend socket peer, forwarding config |
| Forged XFF bypasses IP allowlist | Backend trusts client-sent headers or allows edge bypass | Header overwrite, trusted proxy list, origin ACL |
| Passthrough breaks immediately on TLS | LB sends PROXY protocol while backend doesn't parse it (or vice versa) | Initial stream bytes, proxy/backend listener configs |
| Passthrough hits wrong backend | Missing SNI, ECH, bad default route, ClientHello inspect timeout | SNI policy, unknown hosts, effective backend |
| gRPC fails while web HTTPS works | ALPN `h2`, upstream HTTP/2, trailers, streaming/buffering | Proxy gRPC support, h2 on hop B |
| WebSocket disconnects after 60s | Idle timeout / proxy buffering / drain | Per-hop timeouts, Upgrade/stream logs |
| HTTP/3 fails while H2 works | UDP/443 blocked, missing QUIC listener, LB ignores CID | UDP flows, QUIC handshake, fallback policy |
| Full TLS A succeeds, origin returns 401/403 | Backend authn/authz separate from TLS validation | API gateway token/session, mTLS identity propagation |
| Backend mTLS rejects proxy | Proxy omits client cert B, wrong CA/subject policy | Upstream mTLS cert and trust, auth logs |
| One backend serves stale cert after deploy | Desynchronized cert/key rotation across pool | Per-node cert inspection, rollout & health |
| New cert deployed, client still sees old cert | VIP hits un-reloaded node or client session resumption | Forced full handshake, per-node cert inventory |
| Backend logs plaintext HTTP despite TLS design | `proxy_pass` accidentally uses `http://`, TLS B disabled | Effective upstream config, packet/endpoint logs |
| Connections balanced, request rate skewed | HTTP/2/gRPC multiplexing, long-lived connections | Stream/request metrics and L4/L7 algorithm |
| 400 surge after HTTP/2→H1 translation | Host/authority, Content-Length, Transfer-Encoding, or invalid headers | Request normalization, proxy/backend parsers |
| WAF misses requests hitting backend IP | Origin bypass or passthrough traffic | Effective route, security groups, WAF placement |

**Exact 502/503/504 codes depend on product and configuration**; TLS failures may also reset connections directly without an HTTP response. Rely on **per-hop evidence**, never guesswork from a lone 5xx code.

### 17.4. When a Backend Certificate Fails

Scenario:

~~~text
Client:
  TLS A to api.example.test -> OK.

NGINX:
  proxy_pass to 10.20.10.11:8443;
  SNI B = orders.internal.example.test;
  verify_hostname = orders.internal.example.test.

Backend:
  SAN = legacy.internal.example.test.

Result:
  TLS B verification FAILS.
  Client may see HTTP 502 or proxy-specific upstream error.
~~~

Remediate properly by **issuing a certificate with the right SAN, setting the right SNI/CA, or routing to the right backend**—never disable verification. Also verify **Leg A stays healthy**, since two independent certificate issues can overlap.

### 17.5. When Upstream Network Fails Despite Valid DNS

A client can resolve DNS to the VIP and finish TLS A cleanly while the proxy fails TCP/TLS B to the backend due to:

- Proxy's private DNS zone differs from the client's and returns a stale IP.
- VPC/VNet peering/VPN routes do not reach the backend.
- Firewall/SG blocks proxy source IP or backend port.
- NAT/conntrack breaks the return path.
- Proxy pool retains decommissioned endpoints.
- Backend listener isn't ready or accept queues are full.

To isolate, test:

1. DNS queries **from the proxy node** for the upstream hostname.
2. **Proxy → backend** routing/flows, not just client → VIP.
3. Direct backend TLS handshakes from authorized infra with **real SNI and hostname validation**.
4. Backend readiness/health and error logs.
5. Connection pool saturation, pending queues, and upstream timeouts.

### 17.6. Proxy and Backend Certificates Expire Independently

Under bridging, an expired edge certificate causes **client distrust** at TLS A before reaching WAF/backends. An expired backend certificate causes the proxy to **reject TLS B** while client-to-edge HTTPS still succeeds.

Track **two expiry metrics**, two CA/certificate owners, and per-hop synthetic probes. A generic "TLS cert expiring soon" alert is incomplete without hostname, endpoint, owner, and position in the traffic path.

### 17.7. Verifying PROXY Protocol Without Breaking TLS

When adding PROXY protocol to a TLS backend, test both:

- **Allowed path** from the LB sending matching PROXY format/version to the enabled backend parser.
- **Disallowed path** from a direct client: firewalls/identity policies must block it before the backend trusts spoofed headers.
- **Version mismatches** (v1 vs. v2) if one side lacks support.
- Accurate **IPv4/IPv6 addresses and ports** in backend logs.
- **TLS SNI/certificates** still validating cleanly after header parsing.

Never treat a plausible-looking IP inside a PROXY header as verified provenance if non-LB peers can reach that listener.

## 18. Threat Modeling: Termination vs. Passthrough Risks

### 18.1. Assets and Trust Boundaries

Critical assets:

1. **Public server certificates and private keys** at edge or backend.
2. **Origin certificates, internal CAs, and proxy/workload mTLS credentials**.
3. **Plaintext data paths** during termination and proxy HTTP processing.
4. **Route tables, SNI/Host/ALPN mappings**, and backend pools.
5. **WAF/security policies, client identity propagation, and trusted headers**.
6. **NAT, source-IP mappings, PROXY protocol**, and origin network access.
7. **TLS session tickets, resumption keys, and 0-RTT policies**.
8. **Observability, health checks, audit trails, and config versions**.

### 18.2. Threat Matrix

| ID | Scenario | Precondition | Impact | Control / Test |
| --- | --- | --- | --- | --- |
| P-T01 | Proxy terminates TLS; plaintext Leg B eavesdropped | Untrusted internal workload/host/network | Exposure of HTTP payloads/credentials | Re-encryption/mTLS, segmentation, sniff restrictions; verify Leg B |
| P-T02 | Proxy enables upstream HTTPS with verify disabled | Untrusted upstream peer accepted | Undetected MITM / wrong backend | CA + SAN/SNI verification, negative cert tests |
| P-T03 | L4 passthrough sends unknown SNI to admin backend | Overly broad default route | Unintended reachability to admin endpoints | Fail closed, backend network ACL, test empty/unknown SNI |
| P-T04 | ECH conceals true SNI | L4 routes solely on observed SNI | Misrouting or outage | ECH-aware design, per-VIP routing, capability tests |
| P-T05 | Forged XFF/Proto/Identity headers | Backend trusts client-sent metadata | IP allowlist bypass, identity confusion, bad redirects | Strip/overwrite, trusted proxy list, authenticated upstream |
| P-T06 | Public origin reachable bypassing WAF | Missing ingress ACL/mTLS | Requests evade L7 inspection | Origin restriction, mTLS, direct-origin negative test |
| P-T07 | PROXY protocol exposed to untrusted clients | Backend trusts pre-TLS header unchecked | Spoofed client IP/port, wrong policy | Accept strictly from trusted LB, proper parser |
| P-T08 | Cross-tenant cert/key sharing | Overly broad RBAC/secret scopes | One key compromise impacts multiple tenants | Isolate keys/secret stores, audit, rotate |
| P-T09 | Client mTLS at edge, backend trusts spoofable header | Unprotected identity delegation | API privilege bypass without backend auth | Edge header stripping/signing, backend mTLS, per-request auth |
| P-T10 | TLS 1.3 resumption reuses stale auth context | Revoked cert or changed role | Continued unauthorized access | Ticket invalidation, fresh auth, app authorization |
| P-T11 | 0-RTT early data reaches payment/admin endpoints | Replay or retry triggers duplicate side effects | Duplicate transactions, state corruption | Disable 0-RTT on sensitive routes, idempotency/anti-replay |
| P-T12 | HTTP protocol translation desync | Inconsistent H1/H2 parsing | Request smuggling / cache poisoning | Header normalization, hardening, regression tests |
| P-T13 | Host/authority injection | Dynamic backend/redirect trusts client Host | SSRF, wrong tenant, open redirect | Host allowlist, fixed upstream policy, app validation |
| P-T14 | TCP-only LB health check | Listener open while TLS/app broken | Routes traffic to broken nodes | TLS+app readiness health, synthetic probes |
| P-T15 | Desynchronized rotation | One node holds stale cert/CA | Intermittent TLS failures/5xx | Per-node inventory, canary, forced full handshake tests |
| P-T16 | L4 balancing long-lived gRPC/TCP | Connection hashing ignores request/stream load | Hotspot/DoS on one backend | Request-aware balancing where supported, max conn/drain |
| P-T17 | Proxy control plane compromised | Weak RBAC/MFA/management network | Alter routes, drop WAF, steal private keys | IAM, least privilege, config drift/audit |
| P-T18 | QUIC path lacks equivalent WAF | Rules cover only TCP/443 | Policy bypass via UDP/443 | QUIC-aware gateway/WAF, test TCP/UDP parity |
| P-T19 | Over-logging decrypted payloads | HTTP bodies/tokens/PII sent to SIEM | Data leakage via logs | Redaction, RBAC, retention, exclude secrets |
| P-T20 | Stateful firewall bypassed by routing/DSR | Asymmetric return path | Timeouts, enforcement/visibility gaps | Route/conntrack tests and segmentation |

### 18.3. STRIDE for Proxy Boundaries

- **Spoofing:** forging client IP via XFF/PROXY, impersonating a backend when proxy skips TLS B verification, forging mTLS identity headers.
- **Tampering:** altering proxy routes/Host handling, WAF rules, certificates/CAs, or HTTP payloads on plaintext hops.
- **Repudiation:** missing config audits, request IDs, or backend selection/verify logs, hiding who altered TLS modes.
- **Information disclosure:** key compromise, plaintext backend hops, raw tokens in HTTP logs, exposed metadata.
- **Denial of Service:** TLS handshake floods, connection exhaustion, HTTP/2 stream overload, unhealthy backends, botched rotations.
- **Elevation of privilege:** WAF/origin bypass, tenant confusion, authorization trusting stale headers or mTLS resumption state.

### 18.4. Defensive Attack Tree

~~~mermaid
flowchart TD
  G["Risk: proxied service loses confidentiality,\nintegrity, or availability"] --> A{"Surface"}
  A --> T["TLS termination/keys"]
  A --> R["Route/SNI/ALPN/Host"]
  A --> I["Client identity / headers"]
  A --> B["Backend TLS/network"]
  A --> H["HA/health/observability"]
  T --> T1["PKI, RBAC, rotation,\nTLS policy, log redaction"]
  R --> R1["SNI/host allowlists,\nECH/QUIC capabilities"]
  I --> I1["mTLS, trusted proxy chain,\nper-request authorization"]
  B --> B1["CA/SAN verification,\norigin ACL, segmentation"]
  H --> H1["Readiness, graceful drain,\nper-hop SLO and recovery"]
  T1 --> V["Security regression tests"]
  R1 --> V
  I1 --> V
  B1 --> V
  H1 --> V
~~~

This diagram **organizes defensive controls**, not an exploitation sequence. Each branch creates real risk only under specific conditions and assets; a single bad header does not automatically indicate compromise.

## 19. Deployment, Monitoring, and Change Management Process

### 19.1. Step 1 — Inventory TLS Termination and Trust Boundaries

Build a table covering **every application and hostname**:

| Field | Lab example | Why it matters |
| --- | --- | --- |
| Service/owner | Orders API / Platform team | Accountable for changes and incident response |
| Public hostname | `api.example.test` | Expected SNI/SAN/Host |
| Client entry | TCP/443 VIP, HTTP/2; UDP/443 if enabled | Captures all transport paths |
| TLS mode | Bridging | Distinguishes termination vs. passthrough |
| Frontend cert owner | Edge security | Controls private keys and rotation |
| Frontend client auth | Public HTTPS or per-route mTLS | Defines client identity enforcement |
| L7 policy | WAF, rate limits, API authorization | Pinpoints where HTTP is inspected |
| Upstream endpoint/name | `10.20.10.11:8443`, `orders.internal.example.test` | SNI B / SAN and routing target |
| Upstream trust | Internal CA, verify required | Defines genuine trust root |
| Forwarded metadata | XFF/XFP/identity from edge, trusted proxy | Prevents header spoofing |
| Backend firewall | Edge/proxy service identity only | Blocks origin bypass |
| Load-balancing algorithm | Least requests / round robin by workload | Clarifies request vs. connection unit |
| Health check | HTTPS TLS verify + readiness | Goes beyond TCP connect |
| Observability | TLS A/B errors, HTTP status, WAF, flows | Enables per-hop investigation |
| Rollback owner | Network + Application + Security | Handles faulty releases |

**Keep inventories aligned with live effective configs**, not just architecture slide decks. If a legacy service uses passthrough while a new one uses bridging on the same gateway, document **each listener/hostname/port** individually to prevent false generalizations.

### 19.2. Step 2 — Define Security Requirements

Answer:

1. What **sensitive data** crosses the proxy/backend, and under which compliance rules?
2. Must backends **verify client mTLS directly**, or may the edge authenticate on their behalf?
3. Is **L7 WAF HTTP body inspection** required, or only network/transport policy?
4. Is **plaintext HTTP on the internal hop** acceptable, and under what compensating controls?
5. Are **HTTP/2, gRPC, WebSocket, HTTP/3**, and Host/path routing needed?
6. Are there multiple tenants, regions, clouds, or accounts with distinct trust zones?
7. If client IP informs rate limits or authorization, which IP source is **actually trustworthy**?
8. What must happen when a backend credential, certificate, or service identity is revoked?
9. Which redundancy/failover and SLO targets outweigh session resumption hit rates?
10. If TLS termination is compromised, what is the **blast radius** across keys, tenants, and traffic?

Choose termination, bridging, or passthrough based on **authentication and policy requirements**, never because a config block takes fewer lines.

### 19.3. Step 3 — Design Config Policies and Access Controls

- Separate **dev/staging/prod** secrets and config pipelines.
- Assign an **owner** and default-deny behavior to every virtual host, route, and upstream.
- Specify TLS versions/ciphers, certificates, CA trust, SNI/ALPN, mTLS, and ticket scopes.
- Define **trusted proxies** and strip client-supplied forwarded/identity headers.
- Restrict origin/private endpoints exclusively to **authorized gateways**.
- Configure health probes, timeouts, body/header limits, retry policies, and long-lived stream behavior.
- Govern WAF, SSL policies, backend pools, and secret changes with IAM/RBAC/auditing.
- Segment management/observability traffic from application data traffic.

### 19.4. Step 4 — Multi-Layer Validation

Changing TLS mode impacts at least four layers:

| Layer | Core checks |
| --- | --- |
| **Network** | DNS, routing, TCP/UDP ports, NAT, return paths, firewall allow/deny |
| **TLS** | Client-facing cert, backend TLS verify, SNI/ALPN, mTLS, revocation, fallback |
| **HTTP/application** | Host/path routing, WAF, headers, gRPC/WebSocket/QUIC compatibility, authn/authz |
| **Operations** | Health, load balancing, draining, rollover, secrets lifecycle, logging, capacity, rollback |

**Negative tests matter as much as positive tests**: test unknown SNI, backend certs with wrong SANs, forged XFF headers, direct-origin bypass, unready backends, and guest→management flows. Never declare an architecture secure from a single HTTPS 200 response.

### 19.5. Step 5 — Observed Canary / Rollout

When migrating from passthrough to bridging:

1. **Validate the new frontend certificate** and verify client mTLS authentication parity.
2. Configure **upstream TLS B** with CA/SAN verification and mTLS where required.
3. Test WAF/L7 rules, header normalization, body limits, and authn/authz.
4. Test HTTP/2, gRPC streams, WebSockets, and timeouts with representative traffic.
5. Shift a **canary group** or authorized lab hostname before full cutover.
6. Watch 4xx/5xx, handshake failures, CPU, p95/p99, origin bypass attempts, backend connection counts, and client IP accuracy.
7. Test failover/draining and session continuity.
8. Expand traffic only when SLOs and security gates pass.

When migrating from bridging to passthrough, **transfer client-facing certificates, mTLS/WAF/API policies, and logging** to the backend or a deeper termination point. Never drop edge WAF without deploying an equivalent control if WAF remains mandatory.

### 19.6. Step 6 — Rollback Without Dropping Verification

When post-rollout errors occur:

- Revert to a **tested configuration** that preserves TLS/mTLS/security policies.
- Separate **certificate trust** errors from **routing/health** errors.
- If a new policy enables backend verification and uncovers a bad backend cert, **do not revert to `verify none`** solely for a quick fix unless formally approved as a risk-managed security exception.
- Verify secret/cert/trust-store validity windows and consider rolling forward with a valid certificate.
- Ensure backends stay isolated from direct-origin traffic.
- Retain audit diffs, incident timelines, and test results to prevent recurrence.

Safe rollback means **restoring an approved secure state** or **throttling traffic to the broken backend**—never erasing authentication boundaries.

### 19.7. Daily Monitoring and Reporting

| Metric group | Suggested metrics | What to detect |
| --- | --- | --- |
| TLS A | Full/resumed handshakes, versions, ciphers, SNI, client cert failures | Clients failing handshakes, wrong/expired certs |
| TLS B | Upstream verification failures, mTLS errors, cert expiry | Proxy rejecting invalid backends |
| L4 | TCP/UDP opens, resets, bytes, flows, PROXY protocol errors | Dropped traffic or corrupt transport metadata |
| L7 | 4xx/5xx, WAF rule hits, upstream routes, request IDs | Backend errors, WAF blocks, header routing issues |
| SLO | p50/p95/p99 latency, active streams, throughput | Regressions after TLS mode changes |
| HA | Backend health, pool sizes, queues, drain and failover | Pool exhaustion or traffic skew onto one node |
| Security | Direct-origin attempts, unexpected Host/SNI, suspected XFF spoofing | Bypass attempts or policy mismatches |
| Secrets | Cert TTLs, key rotations, unexpected secret reads | Key compromise or out-of-date nodes |
| Pipeline | Collector heartbeats, log lag, schema parse errors | Telemetry loss mistaken for fewer incidents |

### 19.8. Sample SIEM Event

**Synthetic JSON** example, not a fixed proxy schema:

~~~json
{
  "event_id": "edge-tls-20261128-004",
  "event_time": "2026-11-28T09:45:00Z",
  "service": "orders-api",
  "edge": {"id": "edge-hn-01", "region": "lab-hn"},
  "request": {
    "request_id": "req-lab-004",
    "host": "api.example.test",
    "method": "GET",
    "path_template": "/v1/orders/{id}"
  },
  "downstream_tls": {
    "mode": "terminated",
    "version": "TLSv1.3",
    "sni": "api.example.test",
    "alpn": "h2",
    "client_certificate_verified": false,
    "client_certificate_required": false
  },
  "upstream_tls": {
    "enabled": true,
    "backend": "10.20.10.11:8443",
    "sni": "orders.internal.example.test",
    "server_identity_verified": true,
    "verification_policy": "approved-internal-ca"
  },
  "waf": {"decision": "allow"},
  "response": {"status": 200, "latency_ms": 43},
  "synthetic": true
}
~~~

This sample logs **configuration metadata and check outcomes**, never raw private keys, HTTP Authorization/Cookies, TLS tickets, or customer payloads. In passthrough mode, the **LB** produces no upstream TLS verification record as shown above; the **client and backend** perform TLS validation. SIEM logs must record the actual observation point rather than inferring `verified=true`.

### 19.9. Triggers Requiring Architecture Re-Review

Revisit your TLS mode whenever:

- A service shifts from REST/HTTP to gRPC bidirectional streaming.
- HTTP/3/QUIC or ECH is enabled for public hostnames.
- Partner mTLS requires backends to inspect client certificates directly.
- Adding WAF/bot controls that need HTTP payload visibility.
- Moving to multi-tenant/multi-region with strict key isolation.
- Changing cloud LBs, Ingress controllers, or service meshes.
- Certificate CAs/SANs or trust domains change.
- Backends move to private links or new network segments.
- Long-lived connections (WebSocket, IoT/MQTT) grow sharply.
- Origin bypass, header spoofing, or mTLS revocation incidents occur.

Any of these shifts can invalidate **earlier assumptions about visibility, identity, or health**. Trust-boundary-driven design supports adaptation without sacrificing security just to "keep the old setup working."

## 20. Real-World Operational Scenarios

### Scenario A — WAF Bypassed After Switching to Passthrough

A team switches a public API from edge TLS termination to TCP passthrough so backends see client certificates directly. After deployment, edge WAF logs show zero HTTP requests while dashboards report "TLS traffic healthy."

**Analysis:** this is an architectural consequence: **an L4 edge does not decrypt HTTP**, so a WAF placed there cannot inspect paths or bodies. If WAF remains mandatory, move the WAF to an **internal termination ingress on the backend**, or use termination/bridging with properly designed **identity delegation**. Never interpret "zero WAF alerts" as "zero HTTP attacks."

### Scenario B — Client HTTPS Green, Upstream Returns 502

Clients verify **api.example.test** cleanly, yet all requests return 502 right after configuring upstream HTTPS on the proxy. Logs show the backend certificate SAN is **orders-old.internal.example.test**, whereas the proxy verifies **orders.internal.example.test**.

**Analysis:** TLS A succeeds; **TLS B fails hostname verification**. Issue a backend cert with the right SAN or point the upstream config to the approved hostname/certificate. **Never remove `proxy_ssl_verify`.** Run a negative wrong-SAN test afterward to confirm bad peers are still rejected.

### Scenario C — Valid Client mTLS, Backend Sees Wrong Certificate

The proxy terminates mTLS at the edge. The backend reads the socket's TLS client certificate and sees the **proxy's TLS B certificate**, not the external client's certificate, causing backend rules to reject requests.

**Analysis:** under bridging, TLS A and TLS B are two distinct sessions. If the backend needs original client identity, build **trusted identity propagation** from edge to backend backed by inter-proxy mTLS and authorization. If backend validation of the raw client certificate is mandatory, consider passthrough for that flow. Never trust raw client-cert headers sent unchecked by clients.

### Scenario D — Rate Limit Locks Out an Entire Office

Many employees reach an API through a corporate NAT/VPN, while the backend sees only the edge's source IP. Enabling remote-address rate limiting collapses the whole office onto one IP and triggers collateral lockouts.

**Analysis:** map the trusted proxy chain and NAT boundaries, then rate limit by **authenticated principal/tenant** paired with IP where appropriate. Never trust unchecked XFF or merge every user behind one NAT IP into a single identity.

### Scenario E — Enabling PROXY Protocol Breaks TLS Handshakes

An L4 LB prepends PROXY v2 headers toward a TLS backend that expects raw TLS records. Previously working connections now fail immediately at handshake.

**Analysis:** the backend reads **PROXY bytes ahead of ClientHello** without parsing them. Enable PROXY v2 on the backend listener (or disable it on the LB per design), while restricting connections strictly to the LB. Never let untrusted clients inject PROXY headers to spoof IPs.

### Scenario F — Only HTTP/3 Fails

An API works over HTTP/2/TCP, yet mobile clients on QUIC-capable networks time out. Firewalls permit only TCP/443, or the LB lacks a UDP/443 listener.

**Analysis:** separate transports; HTTP/3 uses QUIC/UDP with its own policies and lifecycles. If supported, open scoped UDP paths, add QUIC-aware LB/WAF, and monitor them—never open all UDP blindly. Test HTTP/2 fallback behavior and cases where clients fail to fall back.

### Scenario G — Regional Failover Encounters Divergent Backend Trust

Edge in Region A validates the internal CA; upon failover to Region B, backends present certificates from a new CA missing from the proxy's trust store. TCP health checks stay green while HTTPS requests return 502.

**Analysis:** TLS B trust-chain/CA rollout was out of sync. Update trusted roots, verify SANs/mTLS consistently, and test per-region forced full handshakes and readiness. Retire legacy CAs orderly rather than keeping old roots forever.

### Scenario H — SNI Passthrough Routes Traffic to Wrong Backend

An L4 gateway uses SNI preread to pick backends. A client omits SNI or hides the real hostname via ECH, and the default route points to an admin backend.

**Analysis:** violates fail-closed design. Route unknown/hidden SNI to an approved non-privileged policy rather than privileged backends. If ECH is required, evaluate per-VIP routing or ECH-capable termination instead of dumping unmatched traffic into a sensitive backend.

### Scenario I — gRPC Timeouts After Moving from Passthrough to L7

Previously, gRPC clients connected through L4 passthrough. After enabling TLS termination, the edge used HTTP/1.1 upstreams with REST-style buffering and timeouts, breaking bidirectional gRPC streams and dropping trailers.

**Analysis:** the L7 proxy must **support upstream gRPC/HTTP/2**, preserving stream/trailer semantics, deadlines, and keepalives. Fix routing, protocol, and timeouts, testing long-lived streams and app logs; gRPC need not stay on passthrough, nor can it be forced through an HTTP/1.1-only reverse proxy.

### Scenario J — WAF Logs Look Clean During Direct-Origin Abuse

The origin retained a public IP "for easy troubleshooting." A caller bypasses the CDN/WAF, sends the production Host header straight to the origin, and receives data. SIEM monitors only the edge and misses the requests.

**Analysis:** enforce **origin ingress restrictions and edge–origin authentication**, add backend access logs, direct-origin alerts, and network controls. Host headers, DNS, and public certificates **never force clients through a WAF**.

### Scenario K — Certificate Rotation Succeeds on One Node While Clients See Intermittent Errors

A load balancer has three edge nodes; two reload the new certificate while the third lags. Monitoring checks only the VIP, and resumed client sessions mask the stale cert briefly.

**Analysis:** run **fresh full TLS handshakes against every node/region**, checking SNI, serials, SANs, and rollout versions. Use safe cert-metadata canaries, synchronized reloads, and draining. Never check one request from a laptop and declare rotation complete.

### Scenario L — Backend Drops TLS B While TCP Health Stays "Up"

A bridging gateway expects HTTPS on origin port 8443. After a release, the backend serves plaintext HTTP on that port. L4 TCP checks continue passing while every TLS B handshake fails.

**Analysis:** use HTTPS readiness or synthetic checks validating **TLS and HTTP**, not just open TCP sockets. Restore proper backend TLS rather than downgrading the proxy to HTTP outside approved architecture. Verify release checklists so client-facing and upstream TLS modes do not drift unexpectedly.

## 21. Security Design, Testing, and Acceptance Checklist

### 21.1. TLS Mode and Ownership

- [ ] Architecture diagram pinpoints the exact **client-facing TLS termination point** for each hostname/listener/port.
- [ ] Explicitly distinguishes **termination + HTTP**, **re-encryption**, and **passthrough** rather than assuming from TCP/443.
- [ ] Maps **every TLS hop**, plaintext segments, private key/cert/CA ownership, and operators.
- [ ] Never describes bridging as proxy-unreadable end-to-end TLS.
- [ ] Defines when **backends must verify client mTLS directly** versus when the edge authenticates on their behalf.
- [ ] Ensures **an inspecting termination point** sits ahead of protected endpoints whenever WAF/L7 authz is required.
- [ ] Unknown/missing SNI or hostname hits a **safe default policy**, never leaking to admin or other tenants.
- [ ] Separately configures TCP/443 and UDP/443 where HTTP/3/QUIC is used.

### 21.2. PKI and Backend TLS Verification

- [ ] Clients validate certificate chains, hostnames/SANs, and TLS policy against the connected endpoint.
- [ ] Bridging proxies **enforce backend CA/certificate/hostname verification** on TLS B.
- [ ] Upstream SNI, verified name, and Backend Host align cleanly per service/tenant.
- [ ] Backend and proxy private keys reside in scoped secret stores with IAM and auditing.
- [ ] Cert expiry/rotation is monitored at **both edge and origin**, including mTLS CAs/trust roots.
- [ ] Lab procedures test **wrong SAN, wrong CA, expired certs, and unknown SNI**.
- [ ] Session resumption / ticket-key scopes are reviewed so stale tickets cannot bypass mTLS/permission updates.
- [ ] TLS versions/ciphers/ALPN and forward secrecy match approved baselines.
- [ ] Zero **skip-verification / insecure TLS fallbacks** exist outside governed exceptions.

### 21.3. Identity, Headers, and Access Controls

- [ ] Edge **strips/overwrites** untrusted XFF/XFP/identity headers.
- [ ] Apps trust forwarded metadata only from **authenticated/allowlisted proxy peers**.
- [ ] Client mTLS identity over bridging uses protected propagation; backends reject forged headers.
- [ ] **PROXY protocol** is enabled only when sender/receiver versions align and backends restrict accepted peers.
- [ ] Origins cannot be reached directly to bypass WAF or auth gateways outside approved design.
- [ ] Hosts/authorities and routes are allowlisted; client Host never drives arbitrary SSRF upstreams.
- [ ] Application authn/authz operate independently of TLS sessions/tickets and network allowlists.
- [ ] Backends receive accurate client IP/identity across NAT/VPN/CDN using verified metadata.
- [ ] Guest/IoT/untrusted networks cannot reach production backends even if private IPs are known.

### 21.4. Load Balancing and Availability

- [ ] LB algorithms match **connection vs. request/stream** semantics.
- [ ] Backend health checks cover **TCP, TLS, and HTTP/readiness** as supported.
- [ ] Plans exist for **failover, graceful drain, long-lived WebSocket/gRPC streams, and retry idempotency**.
- [ ] Return paths through NAT/stateful firewalls and failover routes are verified.
- [ ] Proxies/edges have CPU/connection headroom for full-handshake spikes during key rotation.
- [ ] TCP health checks never mask broken backend TLS/certificates.
- [ ] HTTP/3/QUIC maintains parity across networking, LB, WAF/DoS, and logging.
- [ ] Synthetic probes run from key networks/regions/tenants rather than relying on one VIP check.

### 21.5. Monitoring, Data Protection, and Operations

- [ ] Logs distinguish **downstream TLS A and upstream TLS B**; passthrough logs note visibility limits accurately.
- [ ] Logs capture request ID, selected backend, route, WAF rules, TLS error categories, and latency without secrets.
- [ ] Never store raw private keys, TLS tickets/PSKs, Authorization/Cookies, or sensitive payloads in SIEM.
- [ ] Alerts cover **cert expiry, upstream verify failures, unknown SNI, direct-origin attempts, 0-RTT anomalies, and header spoofing**.
- [ ] Collector heartbeats/ingestion lag are monitored to distinguish **telemetry loss** from quiet periods.
- [ ] Config changes and secret accesses require owners, change tickets, RBAC/MFA, and auditing.
- [ ] Negative tests re-run after changing **LBs, Ingress controllers, service meshes, CAs, SNI, ALPN, or cloud routes**.
- [ ] Recovery runbooks never **disable certificate validation, open origin bypasses, or weaken authorization**.

## 22. Design Exercises and Review Questions

### 22.1. Comprehensive Prompt

A company deploys an **Orders API** and a **Payment API** across multiple regions featuring:

- Web/mobile clients connecting through a **CDN/WAF**.
- An **API gateway** routing by Host/path and validating OAuth/JWTs.
- Two backend clusters in separate VPCs/VNets; Orders uses HTTP/2/gRPC, while Payment executes state-changing writes.
- Partner callers using **mTLS client certificates**, and end users using cookies/JWTs.
- Backend workloads using **service mesh mTLS**.
- Corporate **VPN, IDS/IPS, firewalls/NetworkPolicies, and private DNS** for backends.
- HTTP/3 under evaluation at the edge; TLS 1.3 session resumption enabled, **0-RTT disabled**.

Tasks:

1. Diagram routing from clients through CDN/WAF/API gateway to both backend clusters, **marking every TLS termination and plaintext boundary**.
2. Choose **TLS termination/bridging/passthrough** for each service, justified by WAF requirements, mTLS identity, and protocols.
3. Identify **certificate SAN/CA and private key owners** per hop, ensuring TLS B verification.
4. Design **trusted forwarded headers and identity propagation** so clients cannot spoof IPs or mTLS identity.
5. Design **firewalls/SGs/NetworkPolicies** blocking direct-origin access and Guest/IoT traffic to production.
6. Select **load-balancing algorithms**, health checks, and graceful draining for gRPC and REST traffic.
7. Design the **HTTP/3/QUIC path** and test fallback to HTTP/2 when UDP/443 is blocked.
8. Define **20 test cases** (10 positive, 10 negative): valid/invalid certs, unknown SNI, invalid mTLS, gRPC, backend 502s, PROXY mismatches, HTTP header spoofing, origin bypass, failover, and WAF blocking.
9. Define a **SIEM event schema** capturing TLS A/B, route, mTLS identity, selected backend, and WAF outcome without logging secrets.
10. Write a **playbook** for when a backend certificate gets issued with a wrong SAN and when a client-facing certificate is compromised, including blast-radius scoping and safe rollback.

**Passing criteria:** accurate explanation of TLS termination points without calling bridging passthrough; WAF positioned where HTTP is readable; backend TLS verified; client IP/identity trusted strictly by provenance; negative tests pass; operations remain viable.

### 22.2. Review Questions

**Question 1.** What is the fundamental difference between TLS termination and TLS passthrough?

*Hint:* Termination makes the proxy the TLS endpoint capable of decrypting/processing HTTP; passthrough forwards the TLS flow to the backend as the TLS endpoint without decrypting HTTP at the LB.

**Question 2.** Why is TLS bridging not a single TLS session between client and backend?

*Hint:* There are two handshakes, two peer pairs, and two sets of traffic secrets; the proxy sees plaintext in the middle even though both legs are encrypted.

**Question 3.** Can a WAF inspect request bodies under pure L4 TLS passthrough at the LB?

*Hint:* No. HTTP payloads remain ciphertext; inspection requires a termination point, potentially at a backend ingress.

**Question 4.** Does configuring an `https://` upstream prove the proxy verifies the backend's server certificate?

*Hint:* No. Check explicit verify flags, CA bundles, and hostname/SAN/SNI validation rather than assuming from the URI scheme.

**Question 5.** When a client accesses `api.example.test` via passthrough, what SAN must the certificate contain?

*Hint:* The backend TLS server presents the certificate verified by the client—so it must include `api.example.test`, not merely an internal private name.

**Question 6.** Under bridging, is sending an upstream SNI B different from the public Host always wrong?

*Hint:* No. It is valid when backend TLS identity and application Host policy are intentionally aligned; SAN/CA validation still applies.

**Question 7.** Can SNI prove user identity or tenant authorization?

*Hint:* No. SNI is client-declared; it only selects TLS context/route/cert. Permissions require independent authn/authz.

**Question 8.** Why does ECH complicate L4 SNI-based passthrough routing?

*Hint:* `ClientHelloInner` conceals the true hostname, leaving proxies seeing only outer metadata; use ECH-capable termination or alternative designed routing.

**Question 9.** Does a TLS 1.3 passthrough proxy see HTTP status codes or server certificate contents?

*Hint:* It sees neither HTTP ciphertext nor TLS 1.3 server certificates encrypted during the handshake when not terminating TLS.

**Question 10.** What distinguishes X-Forwarded-For from PROXY protocol?

*Hint:* XFF is an HTTP header across proxy chains; PROXY protocol is a transport preamble preceding TLS/application data. Both require trusted senders and never prove user identity.

**Question 11.** A backend runs a TLS listener without PROXY protocol support, while an L4 LB sends PROXY v2. What happens?

*Hint:* The backend tries to parse PROXY bytes as a TLS record and fails the handshake. Both sides must align format and restrict accepted senders.

**Question 12.** Can a client forging `X-Forwarded-For` bypass an API rate limit?

*Hint:* Yes, if the edge or backend trusts client-sent headers. Stripping/overwriting and trusted proxy configs are mandatory.

**Question 13.** When does a backend directly inspect the client's mTLS certificate?

*Hint:* Typically under passthrough where TLS terminates at the backend. Under bridging, the backend verifies the proxy on TLS B, requiring secure delegation for original client identity.

**Question 14.** Why can an HTTP/2/gRPC connection unbalance L4 least-connections distribution?

*Hint:* One connection multiplexes many streams/requests; L4 counts connections, blind to actual request load.

**Question 15.** An HTTP GET succeeds over L7 while bidirectional gRPC streams fail. Why?

*Hint:* Check H2/ALPN, upstream gRPC support, trailers, buffering, timeouts, and connection draining—not just TLS certificates.

**Question 16.** Why doesn't a passing TCP health check prove backend HTTPS is healthy?

*Hint:* An open TCP port does not validate certificates, SNI, mTLS, readiness, or valid HTTP responses.

**Question 17.** When a client sees 502 after TLS A succeeds, which logs should you inspect?

*Hint:* Proxy upstream/backend routing, TLS B verification, health, timeouts, and application logs; the client-facing certificate may be completely healthy.

**Question 18.** Why must TCP/443 and UDP/443 be tracked separately?

*Hint:* HTTP/1.1 and H2 HTTPS run over TCP+TLS, while HTTP/3 runs over QUIC/UDP+TLS 1.3; load balancing, firewalls, and observability differ.

**Question 19.** Can a client–edge session ticket resume a proxy–backend session?

*Hint:* Not automatically. TLS A and TLS B are separate sessions with distinct peers, ticket keys, and policies.

**Question 20.** Does disabling 0-RTT disable TLS 1.3 session resumption?

*Hint:* No. TLS 1.3 resumes cleanly in 1-RTT without early data; 0-RTT is an optional feature carrying replay risk.

**Question 21.** Why isn't allowlisting CDN IPs at the origin always enough to prevent bypass?

*Hint:* CDN IP ranges may be shared across customers; assess provider architecture and add origin mTLS/service identity and network controls.

**Question 22.** A service enables backend TLS, yet the proxy accepts certificates with the wrong hostname. What is wrong?

*Hint:* Encryption without verifying peer identity fails authentication. Enable hostname validation and proper CA trust.

**Question 23.** Does enabling passthrough automatically preserve client source IP at the backend?

*Hint:* No. NAT or TCP proxying can overwrite the IP; preservation, DSR, or PROXY protocol must be explicitly engineered.

**Question 24.** May a backend trust Authorization or mTLS identity headers supplied directly by clients?

*Hint:* No. Trusted metadata must be verified and replaced by the edge, accepted by the backend only over authenticated channels, with independent authorization.

**Question 25.** Why must testing certificate rotation force a fresh full handshake?

*Hint:* Session resumption can skip sending the server certificate; a resumed connection does not prove the new cert is served.

### 22.3. Synthetic Log Analysis Exercise

A proxy reports the following metrics:

~~~text
Client-facing edge:
  TLS A handshakes: 10,000 successful
  Client TLS verification errors observed: 0
  HTTP responses: 2,800 status 502; 7,200 status 200

Proxy -> Backend:
  TLS B verify failures: 2,800
  Backend pool:
    node-1 10.20.10.11:8443: cert valid, 200 responses
    node-2 10.20.10.12:8443: cert SAN mismatch, verify denied

Health:
  TCP checks: both nodes UP
  HTTPS checks with proper hostname: node-1 UP, node-2 DOWN

Routing:
  Weighted round robin 70:30 approximately.
~~~

**Questions:**

1. Is the failure on TLS A or TLS B? Which evidence supports this?
2. Should you disable backend verification so all requests return 200?
3. Why did the TCP health check mark `node-2` UP?
4. When temporarily removing `node-2`, what capacity and draining checks are needed?
5. After issuing a valid SAN certificate to `node-2`, what must be verified before returning it to the pool?

**Reference answers:**

- **TLS A succeeded** per logs; the 502s correlate with **TLS B certificate verification failures**, which alone does not imply data exposure.
- **Never disable verification**: issue the proper SAN/CA and confirm the proxy validates the backend.
- **TCP health checks** verify only port reachability; use HTTPS checks/readiness where supported.
- **Removing `node-2`** may overload `node-1`; check queue backlogs, connection draining, backend scaling, and user SLOs.
- After fixing the certificate, test a **fresh TLS B handshake from the proxy with matching SNI/CA**, verify wrong-SAN negative tests still fail, check app readiness, and canary `node-2` back into the pool.

## 23. Summary

- **TLS termination** makes the reverse proxy the client's TLS endpoint. It gains plaintext HTTP visibility for WAF/L7 routing/authorization, while requiring strict protection of private keys, plaintext hops, and backend policies.
- **TLS passthrough** forwards TLS flows to the backend as the TLS endpoint; the L4 LB cannot inspect HTTP payloads. It can route by SNI when ClientHello is visible, but lacks HTTP path/body access for WAF enforcement there.
- **TLS re-encryption/bridging** creates **two independent TLS sessions**: client→edge and proxy→backend. It enables edge WAF plus internal hop encryption, provided the proxy **verifies the backend's CA/SAN/hostname** rather than merely enabling upstream HTTPS.
- **mTLS client identity** terminated at the edge does not reach the backend automatically. Backends see the proxy's TLS identity on hop B; propagating original identity requires **clear trust boundaries, header stripping/signing, and authorization**.
- **SNI/ALPN/ECH** govern routing scope: SNI does not prove identity, ALPN can differ across hops, and ECH can conceal true hostnames from L4 passthrough.
- **X-Forwarded-For/Forwarded and PROXY protocol** carry distinct metadata requiring trusted senders. Passthrough does not automatically preserve client IPs, and NATed IPs do not represent single users.
- **HTTP/2/gRPC/WebSocket and HTTP/3/QUIC** carry distinct connection/stream and transport traits; verify routing, protocol translation, timeouts, draining, and UDP/443 explicitly.
- **TCP, TLS, and application readiness health checks differ.** Open ports do not prove valid certs or healthy apps, and HTTP 502 after a clean TLS A handshake often points to TLS B.
- **PKI, certificate rotation, secret isolation, resumption, 0-RTT, WAF, and firewalls/segmentation** form layered defenses; never let a ticket, IP allowlist, or header replace application authorization.
- **Choose TLS modes based on trust boundaries, data sensitivity, WAF, mTLS, and protocols**, then measure performance across both hops. Never trade away certificate verification or origin access controls just for throughput or quick fixes.
- **Complete verification includes negative tests**: unknown SNI, wrong backend certs, spoofed forwarded headers, direct-origin access, PROXY protocol mismatches, HTTP/3 fallback, and node/region failures—backed by **per-hop evidence**, not a single HTTP 200.
