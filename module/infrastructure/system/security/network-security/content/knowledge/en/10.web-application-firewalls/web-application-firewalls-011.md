# TLS Termination at the WAF: Decrypting HTTPS to Inspect and Protect Applications

A public web application uses HTTPS to protect data between browsers and servers. However, if all requests are encrypted, how can a **Web Application Firewall (WAF)** placed in the path inspect HTTP content such as URL paths, queries, headers, cookies, or bodies? A common approach is **terminating the TLS connection (TLS termination) at a trusted intermediary**, allowing the WAF to analyze decrypted HTTP before deciding whether to forward requests to the application.

In the **SECURITY_NETWORK_SECURITY** module, TLS termination at the WAF connects multiple defense layers: network firewalls control IPs/ports, the WAF controls HTTP requests, TLS protects data in transit, network segmentation restricts origin paths, VPNs and authentication guard management channels, and IDS/IPS, logs, and monitoring provide evidence during attacks. Effective design must address both **perimeter security** and **security along the WAF-to-backend hop**.

After this lesson, learners will be able to:

- Explain what TLS termination is and why a WAF typically needs plaintext HTTP to inspect content.
- Distinguish **TLS offloading**, **TLS bridging/re-encryption**, and **TLS passthrough**, along with the L7 inspection limits of each option.
- Describe the TLS handshake and the roles of certificates, SNI, ALPN, TLS 1.2/1.3, and HTTP/2/HTTP/3 in a WAF architecture.
- Design trust boundaries, mTLS authentication, and a secure WAF–origin transport path preventing direct bypasses of the WAF.
- Operate certificates/keys, troubleshoot TLS errors, read WAF logs, and test false positives, origin reachability, and performance.

## 1. TLS Termination and WAF Are Related Yet Distinct Functions

**TLS termination** is the point where one endpoint of a TLS session decrypts received data, verifies integrity/authentication per TLS mechanics, and passes the decrypted stream to the application layer. A proxy terminating TLS can act as a **TLS server toward the client** while simultaneously acting as an **HTTP client/TLS client toward the origin**.

A **WAF** inspects HTTP/HTTPS messages at the application layer—such as methods, paths, queries, headers, cookies, and request bodies within product limits. The WAF can enforce rule sets for application attacks, bots, request rates, and anomalous behaviors.

Not every product called a WAF holds private keys or executes TLS handshakes itself:

- In an **integrated reverse proxy/CDN WAF**, a perimeter component receives and terminates TLS, then the WAF module inspects the decrypted request.
- In a **WAF attached to a load balancer/API gateway**, the load balancer or gateway typically handles TLS termination; the WAF service receives HTTP context through platform integration.
- In an **application- or web-server-embedded WAF**, the web server terminates TLS and invokes the WAF engine inside the HTTP pipeline.
- A device **seeing only TLS ciphertext** without decryption access or corresponding HTTP context cannot fully inspect request contents using traditional HTTP rules. It can still use certain metadata/protocol features for monitoring or L3/L4 filtering.

Therefore, “TLS termination **at the WAF**” in this lesson practically means **at the perimeter point where the WAF is integrated and authorized to observe decrypted HTTP content**. The component holding keys/certificates and the component evaluating HTTP rules may be two separate modules.

### 1.1. Why Does TLS Encryption Change Visibility?

With a standard direct HTTPS connection:

```text
Client  ─── TLS-encrypted HTTP ───> Origin
```

A passive middlebox observes only fields exposed by the protocol and capture point—such as IPs, ports, timing, packet sizes, and partial TLS metadata. HTTP payload after the handshake completes is protected by encryption and integrity checks.

When placing a WAF-enabled proxy in the path:

```text
Client ── TLS session A ──> Edge reverse proxy / TLS terminator
                                  |
                                  v
                            Decrypted HTTP
                                  |
                          WAF L7 inspection
                                  |
                      Allow / Block / Challenge
                                  |
                                  v
                           Proxy to origin
```

Only when the WAF receives analyzable HTTP can it match application fields against rules. Decryption creates a **new trust boundary**: the TLS-terminating device/process accesses sensitive content and must be tightly hardened.

## 2. Step-by-Step Walkthrough of an HTTPS Request Through a WAF

Suppose a user visits `https://shop.example.test/orders`. The system runs an edge proxy integrated with a WAF and forwards traffic to an API backend.

```mermaid
sequenceDiagram
    participant C as Browser
    participant E as Edge TLS terminator
    participant W as WAF engine
    participant O as Origin API

    C->>E: TCP/QUIC and TLS handshake
    E-->>C: Certificate, TLS negotiation succeeds
    C->>E: Encrypted HTTPS request
    E->>W: Decrypted HTTP request
    W->>W: Normalize and evaluate policy
    alt Request blocked
        W-->>E: Block / Challenge / Rate limit
        E-->>C: Edge HTTP response
    else Request allowed
        W-->>E: Allow
        E->>O: HTTP or separate HTTPS session
        O-->>E: Application response
        E-->>C: Response over client–edge TLS session
    end
```

Simplified diagram: the proxy and WAF may share a process, the WAF may inspect multiple request/response phases, upstream connections may be pooled/reused, and blocks return product-specific responses. It does not imply every HTTP request opens a fresh TCP/TLS connection.

### 2.1. Critical Boundaries

| Boundary | Observable Data | Controls Requiring Attention |
|---|---|---|
| Client → Edge | Encrypted HTTPS traffic in transit | Valid certificates, TLS versions, protocol settings, anti-DoS. |
| Inside edge post-TLS termination | Plaintext HTTP in memory/processing pipeline | Process isolation, key security, log access controls, minimizing sensitive data. |
| WAF → Origin over HTTP | Plaintext HTTP on internal link | Strict segmentation, eavesdropping/tampering risk on this segment. |
| WAF → Origin over HTTPS | A **second TLS session**, independent of client → edge | Verify origin cert, hostname, trust store, mTLS if needed. |
| Origin/API | Requests that traversed the WAF if path is enforced | AuthN/AuthZ, input validation, logs, data access controls. |

A request **allowed by the WAF** can still be rejected by the API because the user lacks authorization. Conversely, a WAF may miss novel attacks or out-of-scope payloads, so the application still needs independent defenses.

## 3. Three Common TLS Models When Deploying a WAF

### 3.1. TLS Offloading: Decrypt at Edge, HTTP to Origin

```text
Client ─── HTTPS/TLS ───> Edge + WAF ─── HTTP ───> Origin
            encrypted                     plaintext
```

The edge holds certificates/keys to terminate TLS. Processed HTTP requests are proxied over plaintext HTTP to the origin. This offloads TLS work from backends or accommodates legacy apps, yet **the edge–origin hop lacks TLS protection**.

Use it only after evaluating path risk and deploying compensating protections. A “private network” does not automatically prove traffic cannot be sniffed or altered. In multi-tenant, shared-network, cross-zone/cloud, or high-compliance environments, prefer re-encrypting to the origin.

### 3.2. TLS Bridging / Re-Encryption: Two Independent TLS Sessions

```text
Client ── HTTPS/TLS A ──> Edge + WAF ── HTTPS/TLS B ──> Origin
           edge cert                     origin cert
              │                               │
              └─ decrypt → WAF → re-encrypt ──┘
```

This model is also called **TLS bridging**, **TLS re-encryption**, or **TLS offload + backend TLS**.

- Session **A** is negotiated between client and edge. The browser verifies the edge certificate for the public hostname.
- The edge decrypts for WAF inspection, then opens or reuses session **B** toward the origin.
- The edge acts as a **TLS client** to the origin and must validate the origin certificate's hostname, chain, and trust policy; **mTLS** can be added if the origin demands an edge client certificate.
- The origin sees connections arriving from the edge/proxy or expected network source. **Client certificates from session A do not automatically carry over as TLS identity on session B.**

This is typically preferred when L7 inspection is needed alongside encrypted internal hops. However, **there is no single end-to-end TLS session from browser to origin**: the edge can read decrypted HTTP in the middle. If cryptographic requirements forbid any intermediary from reading plaintext, reposition inspection or accept reduced edge WAF inspection scope.

### 3.3. TLS Passthrough: Preserve TLS from Client to Origin

```text
Client ───────── HTTPS/TLS ────────> Origin
                    │
             Intermediary device
             forwards TCP/UDP only
```

An intermediary that neither terminates TLS nor holds decryption rights **cannot directly inspect HTTP paths, cookies, or JSON bodies** with traditional WAF rules. It can filter by IP/port, rates, unencrypted metadata, or apply transport/connection policies.

Some systems offer specialized out-of-band inspection or key-sharing technologies; verify real capabilities before equating them with inline L7 WAFs.

### 3.4. Comparison Table

| Criterion | Offload HTTP to Origin | Bridge / Re-Encrypt | Passthrough |
|---|---|---|---|
| Where does client TLS terminate? | Edge | Edge | Origin |
| Does edge WAF see decrypted HTTP? | Yes, if properly integrated | Yes, if properly integrated | No, unless separate decryption/visibility exists |
| Is edge → origin protected by TLS? | No | Yes | Single client–origin TLS session passes through |
| Who manages public certificates? | Edge | Edge | Origin |
| Must edge verify origin certificate? | No origin TLS session | Yes | Client verifies origin certificate |
| Edge HTTP rule enforcement capability | High per WAF features | High per WAF features | Limited |
| Prominent risk | Plaintext on internal link | Edge reads plaintext; managing two sessions/certs | No deep HTTP inspection at edge |

**Choose the model by goal:** L7 WAF inspection needs decrypted HTTP; protecting both network legs calls for re-encryption; keeping plaintext strictly limited to the origin strips deep HTTP inspection from an edge WAF.

## 4. TLS Handshake, Certificates, and Hostnames at the WAF

To terminate TLS, the edge must participate in the TLS handshake as a server for advertised hostnames. For public HTTPS, the edge typically holds or securely accesses **private keys and server certificates** for those hostnames.

### 4.1. Handshake Flow

A typical TLS 1.3 session involves these conceptual steps:

1. Client sends `ClientHello`, proposing versions/protocols, cipher suites, and key-exchange data; often includes **SNI** and **ALPN**.
2. Edge replies with `ServerHello` containing negotiated choices; both sides derive TLS session keys.
3. Edge proves server identity via its certificate and protocol-protected handshake messages.
4. Client verifies the certificate against hostname, trusted CA chain, validity period, and TLS policies.
5. Once the handshake succeeds, HTTP travels encrypted; the edge decrypts so the WAF can inspect it.

This summarizes TLS 1.3 conceptually; TLS 1.2 differs in several details. In TLS 1.3, many post-`ServerHello` handshake messages—including certificates—are encrypted, so an external packet capture **does not automatically reveal certificates or HTTP requests**.

### 4.2. What Do SNI and ALPN Determine?

**SNI (Server Name Indication)** in TLS lets the client indicate the desired hostname so the edge picks the matching config/certificate, e.g., `shop.example.test`. **ALPN (Application-Layer Protocol Negotiation)** negotiates the application protocol over TLS, such as HTTP/1.1 or HTTP/2; QUIC likewise embeds TLS 1.3 semantics.

Key points to remember:

- **SNI differs from HTTP `Host` or HTTP/2/3 `:authority`.** They occur at different stages; enforce consistent vhost/routing policies to prevent serving the wrong site or bypassing rules.
- SNI is not always present; with **Encrypted ClientHello (ECH)** in supporting environments, hostname info is hidden from passive observers.
- A TLS-terminating edge still handles requests for configured hostnames within its decryption authority; third-party passive visibility into SNI does not equal TLS endpoint visibility.
- **Client–edge ALPN and edge–origin ALPN are independent.** A browser can speak HTTP/2 to the edge while the edge speaks HTTP/1.1 to the origin.

Never use SNI, `Host`, or path alone to **authenticate users**; they are routing/context metadata, never substitutes for authentication and authorization.

### 4.3. Public Certificates and Origin Certificates Can Differ

In the bridge model:

```text
Client -- TLS A --> edge.shop.example.test / shop.example.test
                        |
                        |  TLS B, SNI: origin.internal.example
                        v
                   origin.internal.example
```

The public certificate must be valid for the hostname **clients** access. The origin certificate must be valid for the name **the edge uses to verify the origin**, which may be an internal hostname. Origins may use an internal CA explicitly trusted by policy; **never disable certificate verification** merely because the backend sits on a private network.

An origin presenting an untrusted self-signed certificate will fail edge validation unless trust is properly configured. Fix this by issuing proper certs or adding the internal CA/cert to the edge trust store via approved processes—never by disabling validation.

## 5. Trust Boundaries When TLS Is Decrypted at the WAF

Even when both network legs use TLS, there is an interval of **plaintext HTTP inside the edge**. Components potentially accessing that data include the TLS terminator, WAF module, plugins, memory, logging pipelines, or debug tools depending on architecture.

### 5.1. Protecting Private Keys, Session Secrets, and TLS Config

- Store private keys in secure vaults, KMS/HSM, or product-supported key stores; restrict accounts and processes with access.
- Never commit keys/certificates into repositories, public container images, tickets, or logs.
- Maintain processes for issuance, renewal, revocation/rotation, expiry alerts, and deployment verification.
- Control who can swap certificates, alter TLS policies, or detach WAFs from apps; maintain audit logs.
- Enforce modern TLS versions/ciphers per current policy, retiring deprecated protocols; test client compatibility before tightening.
- Harden the edge OS, containers, proxy modules, and admin plane; any edge decrypting traffic is a high-value asset.

**A valid certificate does not prove the WAF is active.** TLS succeeds even if the WAF module is disabled, rules are in observe mode (*count/log*), or traffic hits a separate listener lacking a WAF.

### 5.2. Origin Authentication and Preventing WAF Bypass

A frequent architectural flaw is leaving the `origin` directly reachable publicly. Attackers can send requests straight to the origin IP/hostname, **bypassing the entire WAF** even though normal browsers route through the CDN/WAF.

```text
Intended path:
Internet → WAF/Edge → Origin

Unintended bypass path:
Internet ────────────→ Origin
```

Combine appropriate controls:

1. Place origins in private networks when feasible; minimize routing and public exposure.
2. On origin ingress firewalls/SGs, allow only **verified edge source ranges** or supported private connectivity.
3. Authenticate the edge to the origin using **mTLS** or an independent identity mechanism when risk warrants; never rely on IP lists alone as authentication.
4. If CDN/proxy IPs rotate, manage trusted sources using official provider lists/objects and automated safe updates.
5. Test direct connections to the origin from unauthorized sources rather than relying solely on public DNS not pointing to the origin.

A secret header or `X-Forwarded-For` **alone** is not a robust anti-bypass defense if outsiders can spoof or discover it. No single control guarantees the origin cannot be reached inadvertently.

### 5.3. Network Path Between Edge and Origin

When edge and origin reside in separate network zones, govern:

- **Egress from edge:** permit only target backend hosts/ports and essential infrastructure services.
- **Ingress to origin:** permit only approved edges; avoid allowing entire VPCs/subnets needlessly.
- **Internal DNS and routing:** ensure origin names resolve to expected private IPs rather than hairpinning across the public Internet.
- **TLS B:** enforce hostname/cert/CA checks; never disable verification to “fix” errors.
- **Logs/metrics:** trace both hops via request IDs and timestamps; do not expect an identical TCP 5-tuple across a reverse proxy.

A **security group permitting TCP/8443** does not prove origin authentication; it provides network-layer reachability only.

## 6. mTLS Before and After the WAF: Whose Identity Is Verified?

**Mutual TLS (mTLS)** lets both sides present and verify certificates per configuration. When an edge terminates TLS, the two independent sessions carry distinct identities:

```text
Client ── mTLS A ──> Edge/WAF ── mTLS B ──> Origin
  client identity    edge cert              proxy/edge identity
```

In session A, the edge verifies the **client certificate**. In session B, the origin normally sees only the edge as a TLS client using the edge's certificate; the origin **does not automatically see session A's client certificate**.

If the application needs edge-verified client identity, pass identity context over a protected channel:

- The edge injects identity headers only after **verifying the client certificate**, stripping/overwriting any same-named headers sent by clients.
- The origin trusts those headers solely over an **authenticated edge channel** (e.g., mTLS plus network restrictions), never from arbitrary Internet connections.
- For higher assurance, use signed tokens or short-lived delegated identity assertions with audience binding validated at the origin.
- Clearly distinguish **end-user client certificates** from the **edge's client certificate toward the origin**.

**A WAF does not replace an identity system.** Rules flagging suspicious requests do not prove who sent them or authorize data access.

### 6.1. `X-Forwarded-For`, `Forwarded`, and `X-Forwarded-Proto`

Proxies often pass original client metadata via headers such as:

```http
X-Forwarded-For: 192.0.2.10
X-Forwarded-Proto: https
X-Forwarded-Host: shop.example.test
```

These are **examples only**, not inherently trustworthy. Clients can send identical headers if the edge fails to sanitize them. Across multi-proxy chains, maintain a **trusted proxy list**, strip/overwrite untrusted headers, and extract client IP properly based on proxy position.

If the origin accepts direct connections, an outsider can send `X-Forwarded-Proto: https` over plain HTTP; applications must never infer transport security from headers arriving from untrusted sources.

## 7. What Does the WAF Read After TLS Termination?

A WAF properly integrated into the HTTP pipeline can inspect attributes such as these (depending on product, config, and size caps):

| HTTP Component | Example | Defensive Purpose |
|---|---|---|
| Method | `GET`, `POST`, `PUT` | Detect unexpected methods; enforce per-endpoint contracts. |
| Path and query | `/api/orders?id=123` | Detect attack patterns; guard sensitive URLs. |
| Headers | `Host`, `Content-Type`, `User-Agent` | Check format, protocol anomalies, client behavior. |
| Cookies | Session cookies and attributes | Apply rules/conditions or risk signals per WAF capabilities. |
| Request body | JSON, form fields, multipart | Scan for injection or anomalous payloads within parser limits. |
| Source context | Trusted-proxy-verified IP, ASN, geo, edge-verified identity | Rate limiting, allow/deny, bot/risk policies. |
| Response (if supported) | HTTP status, select headers/body | Response policy/logging/data checks; not every WAF inspects full responses. |

Example normal request:

```http
POST /api/orders HTTP/1.1
Host: shop.example.test
Content-Type: application/json
Authorization: Bearer <redacted>

{"itemId":"SKU-123","quantity":2}
```

Receiving decrypted HTTP enables the WAF to evaluate method, path, headers, and JSON within configured bounds. Yet the presence of `Authorization` highlights that **WAF logs must not store raw tokens**. Design log-security and masking rules from the start.

### 7.1. Four Common Action Types

1. **Allow:** request clears the WAF toward the origin; does not imply application authorization.
2. **Block:** WAF/edge rejects and responds, typically with a product-configured HTTP status.
3. **Count/Log/Monitor:** records rule matches while letting requests continue; ideal for measuring false positives before blocking.
4. **Rate limit / Challenge / CAPTCHA:** throttles or demands extra verification per product features. These can disrupt APIs, mobile apps, or automated clients.

Actual outcomes depend on **rule ordering, rule scope, group actions, exceptions, host/path, protocol, and deployment mode**. Never assume “rule enabled” guarantees requests are blocked.

### 7.2. Data Normalization and Parser Consistency

The WAF and origin must interpret **the exact same request**. Variations in percent-encoding, Unicode normalization, duplicate headers, HTTP/2 → HTTP/1.1 translation, chunked transfers, and body parsing can cause proxy/WAF and backend divergence.

For example, inconsistent URL or `Content-Length`/`Transfer-Encoding` handling across two components can enable **HTTP request smuggling/desynchronization** in some architectures. Mitigations:

- Patch proxies, WAFs, and web servers; align HTTP normalization/parsing behavior.
- Reject ambiguous requests, malformed headers, and suspicious framing per platform capability.
- Verify HTTP/1.1, HTTP/2, HTTP/3 paths and supported protocol downgrades/translations.
- Avoid relying solely on naive string-matching rules against exploitation.

### 7.3. Request Size Limits and Payload Formats

WAFs may cap inspected body bytes or support only specific content types. `multipart/form-data`, large uploads, deeply nested JSON, GraphQL, streamed bodies, WebSocket upgrades, or gRPC may require separate configs or inspection paths.

If only a body prefix is inspected, trailing bytes evade body rules. Know **how the WAF behaves past its cap**: skip remainder, pass through, block, or apply configured handling. Never assume “went through WAF” means every byte was scanned.

Specifically, if the application encrypts fields **inside** a JSON payload, TLS termination decrypts only the TLS layer; the WAF still cannot read application-encrypted contents without authorized decryption integration.

## 8. HTTP/2, HTTP/3, and Protocols Affecting the WAF

### 8.1. Client–Edge and Edge–Origin Can Use Different Protocols

```text
Browser → Edge: HTTP/2 over TLS 1.3 (TCP/443)
Edge → Origin:  HTTP/1.1 over TLS 1.2 or TLS 1.3 (TCP/8443)
```

Or:

```text
Browser → Edge: HTTP/3 over QUIC (UDP/443)
Edge → Origin:  HTTP/2 over TLS (TCP/443)
```

The WAF can still inspect HTTP once the edge decodes HTTP/2 or HTTP/3 if supported by the platform. Ensure traffic on **every advertised listener/protocol** attaches the WAF policy. Configuring the WAF solely on TCP/443 while serving HTTP/3 over UDP/443 on a separate stack creates monitoring gaps or policy skew.

### 8.2. HTTP/3 Uses QUIC, Not TLS Records Over TCP

QUIC runs over UDP and integrates the TLS 1.3 handshake into the QUIC protocol. Speaking of “TLS termination for HTTP/3” makes sense in terms of **cryptographic endpoint role**, though implementation differs from terminating TLS-over-TCP. Edge proxies must support QUIC/HTTP/3 to accept these connections, and the WAF must hook into that HTTP stack.

Seeing no TCP SYN on `443` does not prove a site is down; clients may be using QUIC/UDP. When capturing packets, check TCP `443`, UDP `443`, and protocol fallback behavior.

### 8.3. Session Resumption and TLS 1.3 0-RTT

Session resumption lowers handshake overhead. With **TLS 1.3 early data (0-RTT)** where enabled, initial application data arrives early and carries **replay risk**; enforce edge and application policies accordingly, especially for state-changing requests.

Not every WAF or CDN supports 0-RTT, and early-data handling varies. Verify actual behavior, block unsafe early-data acceptance, and ensure critical application checks never assume every request completed a full round-trip handshake.

### 8.4. WebSocket, gRPC, and Long-Lived Connections

WebSockets initiate via HTTP upgrade (under HTTP/1.1) or stream setup before switching to frame streams. gRPC typically runs over HTTP/2 and supports streaming requests/responses. Many WAFs inspect the **initial HTTP phase** well while per-message/stream inspection depends on the product. Test supported features, body caps, timeouts, and routing explicitly; never assume long-lived channel messages are all WAF-inspected.

## 9. Deployment Across Environments: CDN, Cloud WAF, and Reverse Proxy

### 9.1. Integrated CDN/Reverse Proxy with WAF

```text
Internet → CDN/Reverse proxy (TLS A + WAF + cache) → TLS B → Private origin
```

Design decisions include: edge domain and public cert, DNS pointing to edge, origin connection mode, origin cert verification, cache policy, WAF rules, bot/rate limits, logging, and direct-origin protection.

**Caching affects visibility:** edge cache hits may never reach the origin. A client `200` does not prove the origin saw that request. WAF evaluation may happen before or after cache lookups depending on vendor; learn your platform's exact pipeline order.

### 9.2. AWS WAF Attached to HTTP-Receiving Services

In AWS architectures, **AWS WAF** attaches to resources such as CloudFront, Application Load Balancer, or API Gateway where supported. HTTP-receiving services like CloudFront/ALB/API Gateway handle TLS; AWS WAF evaluates HTTP requests via **integration with those resources**. Thus, saying “AWS WAF holds private keys and terminates TLS itself” is inaccurate without naming the attached resource.

Example:

```text
Client ── HTTPS ──> CloudFront/ALB ── HTTP request metadata ──> AWS WAF evaluation
                             |
                             +── HTTP or HTTPS ──> Origin/Target
```

Verify explicitly: is the WAF Web ACL associated with the exact distribution/ALB/stage, which service holds the TLS listener/cert, is origin protocol policy HTTP or HTTPS, does the backend restrict traffic exclusively to that tier, and do any alternate endpoints bypass the WAF?

### 9.3. Self-Managed Reverse Proxy and WAF Module

In self-managed setups, NGINX, Apache, or another proxy performs TLS termination and HTTP proxying while integrating a WAF engine like ModSecurity via a loaded module/config. **Inspection capabilities and WAF syntax do not appear automatically just because HTTPS is enabled on the reverse proxy.**

The NGINX example below focuses strictly on **two TLS sessions** and origin certificate verification. It **omits enabling a WAF engine/rule set**; integrate and verify that separately per your exact module and version:

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    # Certificate for the public hostname accessed by browsers.
    ssl_certificate     /etc/nginx/tls/public-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/public-private.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    location / {
        # Protect the origin hop with TLS B as well.
        proxy_pass https://origin.internal.example:8443;

        # Set forwarding headers only at a trusted proxy.
        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $remote_addr;

        # SNI and origin certificate verification.
        proxy_ssl_server_name on;
        proxy_ssl_name origin.internal.example;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/tls/origin-ca.pem;
        proxy_ssl_verify_depth 3;
    }
}
```

Explanation:

1. Browsers verify the public certificate of `app.example.test`. NGINX decrypts session A.
2. NGINX opens TLS B to `origin.internal.example:8443`, enabling `proxy_ssl_verify on` to validate the origin.
3. `proxy_ssl_name` sets the hostname for origin SNI/certificate verification where supported.
4. `X-Forwarded-For $remote_addr` reflects the **direct peer IP seen by NGINX**, which is not the end-user IP if a CDN/proxy sits ahead of NGINX. Recovering client IP across proxies requires configuring trusted proxies and `real_ip`/header rules properly; never trust client-supplied headers.
5. `Host app.example.test` is hardcoded in this example. Multi-tenant/multi-host proxies need explicit Host/SNI routing and allowed-hostname enforcement.
6. This NGINX snippet shows reverse proxy + TLS only, **not WAF inspection**. Load/enable the WAF module, attach rules, and check logs before claiming WAF protection.

Certificate paths are placeholders; adapt for OS, NGINX version, module loading, networking, origin config, and TLS policy. Never commit real private keys into tutorials or repositories.

### 9.4. Logical Pipeline Example for a WAF Policy

```text
TLS termination at edge
      ↓
Identify site / Host / trusted client context
      ↓
Parse and normalize HTTP request
      ↓
Check size / format / app rules / rate limits
      ├── Block or Challenge → respond from edge + log
      └── Allow → proxy over HTTPS to origin
                        ↓
                 Origin auth + validation
                        ↓
                 Response back to client
```

When enabling new rules, start in monitor/count mode over an appropriate window to gauge false positives, then enable controlled blocking, track error rates, and prepare rollbacks.

## 10. Certificate Management and Key Rotation

Terminating TLS at the WAF increases the number of certificates to manage:

| Certificate / Key | Where Used? | What to Check |
|---|---|---|
| Public server certificate | Edge proves public hostname to browsers | Accurate SANs, chain, expiry, private key security, renewal automation. |
| Origin server certificate | Origin proves identity to edge | SAN matching what edge verifies, CA/trust chain, expiry, SNI. |
| Edge client certificate (if mTLS B) | Edge authenticates to origin | Proxy identity, CA scope, expiry, rotation permissions. |
| Client certificate (if mTLS A) | Client authenticates to edge | Trusted CA, identity policy, revocation/expiry, app identity mapping. |

### 10.1. Zero-Downtime Certificate Rotation Workflow

1. Inventory **hostnames, SANs, endpoints, listeners, trust stores, key owners, and expiry dates** for both TLS sessions.
2. Issue/renew new certs with full chains; verify private key permissions and proxy config.
3. When rotating CAs for origin or mTLS, stage a period **trusting both old and new CAs** where suitable to avoid outages.
4. Test in staging/canary; verify both handshakes A and B via clients and TLS logs.
5. Deploy via supported reload/rotate mechanisms; confirm consistent config across all edge nodes/regions.
6. Monitor handshake errors, expiry alerts, and latency; verify WAF rules remain enforced post-deploy.
7. Revoke/retire old keys, CAs, or configs per policy; leave no stray private key copies on unneeded systems.

A common failure occurs when a new public certificate deploys smoothly yet **edge–origin TLS B breaks** due to trust store or hostname mismatch. Never lump every “SSL handshake failed” alert together; isolate whether **session A or session B** failed.

## 11. Observing and Verifying Both TLS Sessions

### 11.1. Inspecting the Public Certificate with OpenSSL

From a machine authorized to test the endpoint:

```bash
# Check handshake, hostname, and certificate chain of the client–edge session.
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -verify_hostname app.example.test \
  -verify_return_error \
  -showcerts
```

Observe TLS version, presented certificate, SANs/hostname, trust chain, validity dates, verification exit code, and ALPN if configured. When using an enterprise CA, supply the appropriate trust store to the test host; skipping verification just hides errors.

### 11.2. Checking the Origin from the Edge Network

Run from an environment with **network reachability to the origin** and authorization:

```bash
# CA file is the trusted CA certificate for verifying the origin cert.
openssl s_client \
  -connect origin.internal.example:8443 \
  -servername origin.internal.example \
  -verify_hostname origin.internal.example \
  -CAfile /etc/nginx/tls/origin-ca.pem \
  -verify_return_error
```

If the origin enforces **mTLS**, supply the edge's client cert/key securely during verification and distinguish server-cert errors from client-cert auth errors.

### 11.3. Checking Hostname, DNS, and HTTP Status with `curl`

```bash
# Inspect TLS handshake/HTTP response from public endpoint.
curl -Iv https://app.example.test/health

# Keep hostname for SNI/Host/cert checks while targeting a specific edge IP.
# 203.0.113.20 is a documentation example IP only.
curl --resolve app.example.test:443:203.0.113.20 \
  -I https://app.example.test/health
```

`-I` sends HTTP HEAD; some apps treat HEAD differently from GET, so pick an appropriate method. `--resolve` overrides hostname → IP mapping to target a specific edge node while **retaining the URL hostname** for TLS verification and Host routing. Never pass `-k` to skip cert checks during security verification.

### 11.4. What Do Packet Captures Show?

```bash
# At client or authorized sensor, observe TLS-over-TCP and QUIC/UDP.
sudo tcpdump -ni eth0 'host 203.0.113.20 and (tcp port 443 or udp port 443)'

# On edge, capture traffic toward origin if authorized and on the right interface.
sudo tcpdump -ni eth0 'host 10.0.2.15 and tcp port 8443'
```

Under re-encryption, captures on **both network legs show ciphertext**, even though the edge WAF inspects HTTP inside its process. To verify which rules the WAF applied, inspect WAF logs, request IDs, and metrics rather than guessing from ciphertext. Replace addresses, interfaces, and ports with those of your authorized test environment.

### 11.5. Correlating Client–Edge and Edge–Origin Logs

| Log Source | Fields to Retain | Limitations |
|---|---|---|
| Edge TLS access/error | Timestamp, vhost, TLS version, handshake error, ALPN, connection ID | Does not itself show which WAF rule blocked an HTTP request. |
| WAF event | Rule/group, action, normalized URI/path, request ID, client IP trust level, inspected body size | May be masked/truncated; omits full payloads. |
| Proxy upstream | Backend IP/name, status, connect/TLS time, response time, upstream errors | Requests may retry across backends or hit cache. |
| Origin application | Request ID, endpoint, auth decision, status, processing duration | Sees only requests reaching the app; edge-blocked requests leave no origin log. |
| Firewall/flow logs | Source/destination IP/port/protocol, allow/reject, time window | Does not prove TLS or application success. |

Generate or refresh **request ID/correlation ID** at the trusted edge and pass it to the origin over a trusted channel. Never let clients inject arbitrary IDs prone to collisions or log spoofing. Synchronize clocks for cross-log matching, and mask/redact tokens, cookies, payment data, and PII before storing or sharing logs.

## 12. Diagnosing TLS Termination Issues at the WAF

Troubleshoot by identifying **which boundary succeeded or failed**:

```mermaid
flowchart TD
    A["Client cannot use HTTPS"] --> B{"Does TCP or QUIC reach edge?"}
    B -- No --> C["Check DNS, routing, SG/firewall, listener, IPv4/IPv6"]
    B -- Yes --> D{"Client–edge TLS A succeeds?"}
    D -- No --> E["Check SNI, public cert, chain, TLS version, ALPN"]
    D -- Yes --> F{"WAF blocks/challenges request?"}
    F -- Yes --> G["Check rule, action, false positive, policy scope"]
    F -- No --> H{"TLS B / route to origin succeeds?"}
    H -- No --> I["Check origin cert/SNI/CA, mTLS, DNS, route/SG"]
    H -- Yes --> J["Check HTTP status, origin auth, app logs, timeouts"]
```

### 12.1. Symptom and Verification Table

| Symptom | Common Hypothesis | Evidence to Inspect |
|---|---|---|
| Browser shows certificate/hostname mismatch | Edge presents wrong cert, wrong SNI/vhost, missing chain | `openssl s_client`, SAN/chain, listener/cert binding, SNI. |
| TLS A handshake fails | Incompatible version/cipher, bad public cert/identity, client mTLS failure | Client and edge TLS error logs, versions, cert policies. |
| TLS A succeeds, edge returns `403` or challenge | WAF rule block, bot/geo/rate limit, or edge auth | WAF event/action, request ID, matched rule, and scope. |
| HTTP `502` from edge | Upstream unreachable, TLS B/transport failure, or invalid upstream response | Proxy upstream logs, TCP connectivity, TLS B cert/trust/hostname. |
| HTTP `504` from edge | Upstream timed out | Upstream timing, app latency, routing, health, timeout/retry policy. |
| Client times out before TLS | DNS, firewall, routing, edge overload, or unexpected QUIC/TCP | Captures at both ends, flow logs, listeners, health, IP/port/protocol. |
| Works for some clients, fails for others | TLS/HTTP/3 differences, IPv6, SNI, inconsistent edge nodes/certs | Group by UA, ALPN, IP version, edge PoP/node, and handshake logs. |
| Origin sees request yet app returns `401/403` | AuthN/AuthZ failure, wrong client-identity header, app policy | Origin logs, token/identity checks, trusted proxy config. |
| Only large request bodies fail | WAF/body buffer cap, proxy size/timeouts, or backend limit | Request size, WAF inspection cap, `413/4xx`, upstream metrics. |
| Origin logs strange requests missing from WAF | Direct origin access, WAF detached from listener/policy, monitor mode | Origin paths, SG/routes, WAF associations, edge logs. |

HTTP status **is never sole proof** of the failing component. `403` can come from WAF, proxy, or origin; `502` has many upstream causes; use trusted response headers, logs, and request IDs to confirm the responder.

### 12.2. Checking False Positives When Enabling Rules

A **false positive** occurs when a valid request is misclassified as malicious, causing blocks or degraded UX—for instance, searches with special characters, large uploads, or APIs using unusual formats.

Handling workflow:

1. Identify affected valid requests via request ID, path, method, timestamp, and business impact.
2. Find the exact matching rule, inspected HTTP field, action, and normalization applied.
3. Cross-check app logs/API contracts and whether attackers could abuse that path.
4. Trial a **narrow** adjustment: restrict exceptions to specific endpoint, parameter, method, or rule; avoid disabling entire rule groups site-wide.
5. Stage rules/exceptions through staging/canary, monitoring false positives and negative tests; keep a rollback ready.
6. Record owner, rationale, expiration, and track exceptions to prevent “allow forever.”

Never add an early allow rule ahead of all checks on sensitive paths just to fix one blocked valid request.

## 13. Threat Analysis Around the TLS Termination Point

Because TLS termination concentrates decryption and routing power, it is a high-value target. Model the risks:

| Threat | Potential Impact | Mitigation |
|---|---|---|
| Edge private key compromise | Endpoint impersonation under certain conditions, identity/service compromise | KMS/HSM/key vaults, least privilege, audits, rotation, key-compromise playbooks. |
| Plaintext HTTP on edge–origin | Sniffing/tampering if network segment is exposed | TLS re-encryption with origin cert validation, private networks, and strict policies. |
| Public origin accepts direct access | Bypasses WAF, caching, rate limits, and edge logging | Restrict origin ingress, private links, mTLS, or proxy identity. |
| Spoofed `X-Forwarded-For`/client cert headers | Wrong client identity, rate-limit/authz bypass | Trusted proxy config, strip/overwrite untrusted headers, edge–origin auth. |
| WAF/body parser differs from backend | Malicious payloads slip past due to parse/partial-inspect gaps | Align parsers, patch, enforce body limits, negative tests, app input validation. |
| WAF policy missing on an ingress path | Unprotected hostname/port/protocol | Inventory listeners/ALPN/QUIC, verify WAF associations and direct origin. |
| TLS B skips origin verification | Edge connects to spoofed or wrong endpoint | Enable verification, trust stores/CAs, right SAN/SNI, mTLS if needed. |
| WAF rule misblocks traffic | Valid service outage, lost transactions | Monitor/count mode, narrow tuning, canary, and rollback. |
| WAF/edge overloaded or down | Traffic outage or fallback bypass | Redundancy, capacity planning, risk-aligned fail-open/closed, monitoring. |
| Logs expose sensitive data | Leaked tokens, cookies, PII, payment info | Masking, minimal body logging, RBAC, encryption at rest, retention. |
| Incomplete HTTP/3, WebSocket, gRPC inspection | Blind spots on modern traffic paths | Verify product capabilities, test all protocols/endpoints, add app-layer checks. |

**Fail-open** preserves availability when the WAF module fails while letting traffic pass uninspected; **fail-closed** preserves enforcement while risking downtime. Supported behaviors and settings vary by vendor. Base this decision on service sensitivity and availability SLAs rather than applying one rule blindly everywhere.

### 13.1. WAF Is a Complement, Not a Code Fix

Even a well-tuned WAF misses authorization bugs (e.g., User A reading User B's order), anomalous logic, zero-days, payload-encrypted fields, or out-of-scope APIs. Maintain:

- Endpoint/object permission checks (`authN`, `authZ`).
- Validation, output encoding, parameterized queries, and secure API design.
- Session/token hygiene, secret management, identity-based rate limits, anti-business-abuse controls.
- Patching, app testing, dependency management, and audit logging.
- Network segmentation, security groups, VPN/mTLS, and intrusion monitoring.

HTTP inspection at the WAF **reduces risk** and boosts visibility; it is never a certificate that every permitted request is harmless.

## 14. Practice Lab: Designing and Verifying a Bridge Model

**Context:** Shop uses public domain `shop.example.test`, origin API `origin.internal.example:8443`, an edge WAF, and a database in a private zone. Requirements: browsers get valid HTTPS, WAF inspects HTTP, edge–origin stays encrypted, and origin is unreachable from the Internet.

### 14.1. Decisions to Document Explicitly

| Item | Illustrative Design | Verification |
|---|---|---|
| Public DNS | `shop.example.test` points to managed edge | `dig`/DNS lookup and client routing traces. |
| TLS A | Edge accepts public HTTPS with valid certificate | `openssl s_client`, `curl` without disabling verify. |
| WAF HTTP inspection | Policy attached to exact site/listener and supported protocols | WAF logs show request ID and expected action. |
| TLS B | HTTPS from edge to `origin.internal.example:8443` | Origin cert validation with matching CA and SAN. |
| Origin reachability | Only edge/trusted network may reach origin | SG/firewall rules; probe from authorized and unauthorized sources. |
| Forwarded identity | Headers/tokens trusted solely from trusted proxy | Verify Internet-forged headers cannot bypass policy. |
| API security | AuthN/AuthZ enforced at origin | Positive/negative user and role tests. |
| Logging | Edge–origin correlation ID; sensitive fields masked | Inspect WAF, proxy, and app logs without token leaks. |
| Resilience | Multi-edge/origin if required; approved failure policy | Test failover, overload, and rollback. |

### 14.2. Minimum Test Suite

1. **Valid path:** client accesses HTTPS via edge; TLS A and B succeed; API responds cleanly; WAF action is allow.
2. **Active WAF rule:** in staging, send a benign test request crafted to match a **dedicated test rule**; WAF logs/blocks as expected and origin never sees blocked requests.
3. **No bypass:** an untrusted external host attempts direct origin access; connection is rejected at the network boundary per policy.
4. **Origin cert validation:** in a test environment, present an invalid CA/name to prove the edge does not silently skip validation; restore valid config.
5. **False-positive checks:** valid business requests with special characters, JSON bodies, and uploads succeed.
6. **Protocol coverage:** TCP/HTTPS, HTTP/2, HTTP/3/QUIC if enabled, and WebSocket/gRPC if used all traverse WAF-governed paths.
7. **Controlled failures:** measure errors/timeouts when origin is down, when WAF policies change, and during cert rotation; verify rollback.

Never send live attack payloads outside authorized scope. For negative WAF tests, prefer controlled test rules yielding reproducible outcomes without risking live data.

### 14.3. Sample Verification Log

| Check | Expectation | Observations to Record |
|---|---|---|
| Browser → Edge TLS | Pass | Hostname, TLS version, cert chain, timestamp. |
| WAF receives request | Pass | Request ID, matched policy scope, action. |
| Edge → Origin TLS | Pass | Origin SNI, cert chain, hostname verification, upstream status. |
| Direct client → Origin | Deny | Firewall deny/route, actual source IP. |
| Staging WAF test rule | Block | Rule ID log, edge response, zero matching origin requests. |
| Normal checkout/API request | Allow and complete | App logs, HTTP status, and duration. |
| No secrets leaked in logs | Pass | Token/cookie redaction, read permissions, retention. |

## 15. Diagnostic Scenarios to Practice Reasoning

### Scenario A: Browser Reports Bad Certificate While Origin Works Normally

**Observation:** `openssl s_client` against the public hostname returns a certificate mismatching `shop.example.test`; hitting the internal origin by its own name shows valid TLS.

**Reasoning:** The issue lies in **TLS A**, likely wrong edge vhost/SNI/cert binding, not the origin cert. Inspect listeners and public certs across every edge node. Never alter origin trust stores without evidence TLS B failed.

### Scenario B: TLS A Succeeds Yet Edge Returns `502`

**Observation:** Browser completes TLS handshake to edge; WAF logs show no block; proxy error logs report origin hostname verification failure upstream.

**Reasoning:** TLS B failed when the edge verified the origin, preventing requests from reaching the app. Check origin SNI, SAN, CA, hostname, and endpoint; **never disable `proxy_ssl_verify`** just to hide the error. After fixing, retry, check proxy logs, and confirm WAF rules still apply.

### Scenario C: Direct Requests to Origin Never Appear in WAF Logs

**Observation:** From an external network, the origin still serves requests on a public IP/port bypassing the edge; WAF logs have no matching correlation IDs.

**Reasoning:** There is a **WAF bypass path**. Close unneeded public exposures, restrict origin ingress to edge sources, enforce backend TLS/mTLS per policy, and verify from multiple networks.

### Scenario D: Enabling WAF Blocks Valid Transactions

**Observation:** Valid JSON requests to an endpoint get `403` from the edge; WAF logs show a specific rule ID matching a parameter with special characters.

**Reasoning:** Suspected false positive. Verify app logic, rule/action, and input scope; trial a narrow exclusion in staging before deploying. Never disable the entire WAF for the application.

### Scenario E: Users Receive `2xx` While Origin Logs Show Nothing

**Observation:** Client receives `200`, origin shows zero matching requests at that timestamp, yet edge cache logs record a cache hit.

**Reasoning:** Responses were likely served from edge/CDN cache without hitting origin. Inspect WAF policy ordering relative to cache paths and audit cache bypass/authorization, especially on personalized pages; do not immediately assume broken origin logging.

### Scenario F: Client mTLS Succeeds at Edge Yet API Reports Missing Identity

**Observation:** Edge logs confirm valid client cert; API sees only the edge's mTLS cert, or identity headers were stripped.

**Reasoning:** TLS A and TLS B are two independent sessions; client identity does not automatically traverse into the origin. Forward edge-verified identity over a trusted channel and check API policy.

### Scenario G: HTTP/3 Bypasses WAF Statistics

**Observation:** TCP/443 traffic has complete request logs, while HTTP/3/QUIC over UDP/443 enters a separate listener/cluster lacking the same policy.

**Reasoning:** WAF coverage gap across protocols/entrypoints. Audit QUIC support, endpoints, policy attachments, rule parity, and client fallback; advertise HTTP/3 only once its path is fully governed.

## 16. Misconceptions to Avoid

| Claim | Accurate Understanding |
|---|---|
| “Every WAF performs TLS handshakes natively.” | TLS termination may happen in CDN, ALB, reverse proxy, or web server; WAF hooks into HTTP via integration. |
| “Turning on HTTPS means the WAF reads requests.” | WAF reads HTTP only when decrypted or given HTTP context inside the right pipeline. |
| “TLS A and TLS B form one end-to-end TLS session.” | They are **two independent sessions**; the edge reads plaintext in the middle. |
| “TLS to origin is safe even with cert verification off.” | Skipping origin cert checks leaves the hop vulnerable to spoofing/misrouting. |
| “Hiding the origin via DNS prevents WAF bypass.” | Public origin IPs may still be reachable directly; enforce ingress policies and auth. |
| “`X-Forwarded-For` is always the real IP.” | Headers can be spoofed; require a trusted proxy chain and header overwriting/checks. |
| “TLS termination lets the WAF read app-encrypted payloads.” | Decrypting TLS does not decrypt application-layer encryption inside the body. |
| “WAF inspects full bodies and all WebSocket/gRPC messages.” | Body inspection, streaming, and protocol coverage vary by platform and configured caps. |
| “WAF block means origin received and rejected the request.” | Requests can be blocked right at the edge without touching the origin. |
| “`403` means the WAF blocked it.” | WAF, proxy, auth layer, or origin can all return `403`. |
| “WAF replaces input validation and authorization.” | WAF is complementary; the app owns business security. |
| “Enabling HTTP/3 doesn’t affect the WAF.” | HTTP/3 runs over QUIC/UDP and must be explicitly supported and covered by policies. |

## 17. Checklist for Deploying TLS Termination at the WAF

- [ ] Identified **who terminates TLS A**: CDN, reverse proxy, load balancer, gateway, or web server.
- [ ] WAF is integrated into the HTTP pipeline across **every advertised hostname, listener, and protocol**.
- [ ] Public certificates have valid names and CA chains; private keys are protected and rotated.
- [ ] TLS versions/ALPN/HTTP/2/HTTP/3 are deliberately designed; advertise only protocols fully supported by WAF and edge.
- [ ] Explicitly chose HTTP offload, HTTPS bridging, or passthrough; understand inspection and security limits of the choice.
- [ ] If bridging, TLS B **verifies origin certificate and hostname**, manages CAs/SNI, and considers backend mTLS.
- [ ] Origin blocks direct unauthorized access; ingress policies, routing, and internal DNS are verified.
- [ ] Client identity/IP and forwarded headers are trusted only across verified proxy chains, transports, and auth rules.
- [ ] WAF rules have clear scope/priority/actions; know block vs. count modes and body inspection caps.
- [ ] Tested valid requests and synthetic deny tests; verified false positives, caching, streaming, uploads, WebSocket/gRPC if used.
- [ ] End-to-end edge–origin correlation IDs, TLS/WAF/proxy/app logs, and sensitive-data masking are active.
- [ ] Monitoring tracks TLS A/B errors, `4xx/5xx`, backend latency, blocks/challenges, cert expiry, and capacity.
- [ ] Failure strategy (fail-open/fail-closed per risk), load balancing, canary, and rollback plans exist.
- [ ] Authentication, authorization, input validation, network restrictions, data protection, and IDS/IPS run independently.

**Core takeaway:** TLS termination grants the WAF HTTP visibility to enforce application-layer controls, while creating a trusted boundary where traffic sits decrypted. A secure architecture safeguards keys and the edge, **re-encrypts and authenticates the origin hop where needed**, blocks bypasses, enforces source controls, and keeps comprehensive defenses inside the application.
