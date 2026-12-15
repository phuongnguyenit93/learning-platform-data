# Protecting TLS at Load Balancers and Applications: Encryption, Authentication, and Trust Boundaries

A public API accepts HTTPS at a load balancer (LB). Browsers display a padlock, the certificate is valid, and the connection negotiated TLS 1.3. Yet the LB forwards requests to backends over unencrypted HTTP across a shared network, or uses HTTPS **without verifying backend certificates**. In that setup, the user-to-LB segment is protected, while the hop behind the LB remains exposed to eavesdropping or steering to a rogue server.

**Protecting TLS at load balancers and applications** goes far beyond “opening port 443.” You must pinpoint **where TLS terminates**, what each hop protects, who authenticates whom, who manages certificates and private keys, and whether applications may trust metadata forwarded by reverse proxies.

In the **TLS and Transport Security** chapter of the **SECURITY_NETWORK_SECURITY** module, this lesson bridges TLS with network segmentation, firewalls, VPNs, IDS/IPS, WAFs, DNS, cloud, and traffic monitoring. TLS protects channel confidentiality/integrity **within each established session**; it never authorizes business access, cleans malware off servers, or replaces network policies.

After this lesson, you can:

1. Compare **TLS passthrough, TLS termination/offloading, and TLS re-encryption/bridging** at an LB.
2. Identify two or more **trust boundaries**, distinguishing encryption from **certificate verification** and mTLS.
3. Design client-facing TLS and backend TLS aligned with hostnames, SNI, ALPN, CAs, and certificate lifecycles.
4. Control headers like `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto`, `Host`, and **PROXY protocol** to prevent spoofing HTTPS context/identity.
5. Prevent **origin bypass** and restrict direct backend access using firewalls, private routing, mTLS, and application policies.
6. Understand how TLS interacts with HTTP/2, HTTP/3 (QUIC), WebSockets, gRPC, HSTS, session resumption, and 0-RTT.
7. Diagnose handshake, trust chain, hostname mismatch, routing, health check, redirect loop, HTTP 502/503/504, and backend TLS failures behind LBs.
8. Build checklists, certificate rotation plans, monitoring, and verifiable test scenarios.

> **Convention:** `.test` hostnames and `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` ranges are illustrative documentation values, never live Internet test targets. Commands and configs below apply strictly to authorized labs or managed systems after substituting verified parameters.

## 1. What Does a Load Balancer Do with TLS?

A **load balancer** distributes or forwards connections/requests across multiple backends using Layer 4 data (IP/port, transport) or Layer 7 data (HTTP host, path, headers, cookies, app policies). A **reverse proxy** typically fronts application servers, accepting requests on their behalf. An LB can act as a reverse proxy, yet not all LBs operate at the same layer.

TLS can be:

- **Passed straight through the LB** so application servers complete handshakes with clients.
- **Terminated at the LB**, after which the LB sends HTTP/plaintext to backends on a controlled network.
- **Terminated at the LB then re-established as a fresh TLS session** to backends, known as TLS bridging or re-encryption.

In all three models, identify **which component sees plaintext** and **which component holds certificate private keys**.

### 1.1. Overview Architecture

```mermaid
flowchart LR
    C["Client<br/>Browser, Mobile, API"] -->|"TLS A: HTTPS"| L["Edge LB / Reverse proxy<br/>TLS and HTTP policy"]
    L -->|"TLS B or HTTP<br/>model-dependent"| A["Application servers"]
    L --> W["WAF / rate limiting<br/>if deployed at edge"]
    A --> D["Database / Downstream services<br/>separately protected links"]
    I["Certificate/PKI + Secrets management"] -.-> L
    I -.-> A
    S["Logs / Metrics / Tracing"] -.-> L
    S -.-> A
```

This diagram shows **TLS termination at the LB**, not TLS passthrough. In practice, a WAF may sit inside the LB, in front of it, or at another hop. With CDN → WAF → LB → application, **every hop introduces its own trust boundary**.

### 1.2. Questions That Must Be Answered Clearly

| Question | Client → LB | LB → Application |
|---|---|---|
| Is TLS present? | Required for public HTTPS | Depends on termination/bridging/passthrough |
| Who presents the server certificate? | LB/CDN, or backend if passthrough | Backend when TLS B exists |
| Who verifies the certificate? | Client verifies LB-facing cert | LB must verify backend cert when using TLS B |
| Is HTTP payload visible? | LB termination reads HTTP at edge | Backend receives plaintext once TLS B ends |
| Who enforces routing/request policy? | L7 LB once HTTP is decrypted | App still enforces authorization independently |
| Are network restrictions needed? | Firewall/edge access policies | Private subnets, security groups, ACLs, egress policies |

Key takeaway: **TLS 1.3 from browser to LB does not guarantee TLS 1.3—or even TLS—from LB to backend.** Conversely, a backend with a valid certificate does not secure the public endpoint if the LB accepts weak client-facing ciphers/versions.

## 2. Three TLS Models Across Client, Load Balancer, and Application

### 2.1. TLS Passthrough

```text
Client                         L4 LB                        Backend App
  |                              |                              |
  |---- TLS ClientHello -------->|---- TLS ClientHello -------->|
  |<--- TLS handshake response --|<--- TLS handshake response --|
  |====================== 1 end-to-end TLS session ============>|
  |                    LB does not decrypt HTTP                 |
```

The LB forwards TCP or matching transport streams **without terminating TLS**. Service certificates and private keys reside on the backend (or a downstream TLS terminator behind the LB). Clients validate **the backend's server certificate** across the end-to-end session.

**Pros:**

- LB needs no application private keys and never sees HTTP plaintext.
- Preserves a single TLS session from client to the actual terminating endpoint.
- Helpful when direct client–application mTLS is needed or policy forbids LB decryption.

**Limits:**

- LB cannot inspect HTTP path/cookie/body for balancing or standard L7 WAF filtering.
- Some L4 proxies inspect **SNI inside ClientHello** if unencrypted and supported, yet that is not HTTP decryption.
- Certificates and TLS configs must be governed across backends or downstream terminators.
- Health checks may probe only TCP/TLS or custom hooks without testing full app auth/logic.

**Note:** “Passthrough” does not automatically mean end-to-end protection at every layer, as TCP proxies can chain further components and apps call downstream dependencies separately. Always trace actual data paths.

### 2.2. TLS Termination / TLS Offloading at the LB

```text
Client                    HTTPS / L7 LB               Backend App
  |                           |                             |
  |======= TLS A ============>|                             |
  |       HTTPS request       |---- Plaintext HTTP -------->|
  |                           |<--- HTTP response ----------|
  |<====== TLS response ======|                             |
```

The LB terminates TLS, decrypting requests for path routing, header policies, buffering, rate limiting, or integrated WAF inspection. It sends HTTP to the backend.

**Pros:** centralized public certificate management, simpler backend TLS, rich L7 routing, logging, and WAF.

**Risk:** the LB → backend hop **lacks TLS protection**. If that segment crosses shared networks, VPC peering, untrusted overlays, or compromised nodes, traffic can be observed or modified wherever attackers gain access. Real safety depends on network/platform controls—a “private subnet” is not a cryptographic boundary.

Backend HTTP can be acceptable under certain approved threat models, yet must be a **documented risk decision**, never assumed safe because browsers show a public padlock.

### 2.3. TLS Termination + Re-Encryption / Bridging

```text
Client                      L7 LB                     Backend App
  |                           |                             |
  |======== TLS A ===========>|                             |
  |      Decrypt HTTP         |                             |
  |                           |======== TLS B =============>|
  |                           |     Encrypt HTTP again      |
  |                           |<======= TLS B ==============|
  |<======= TLS A ============|                             |
```

The LB terminates **TLS A** to process HTTP, then opens an **independent TLS B** to the backend and verifies the backend certificate. Plaintext exists inside LB and application memory/processing, while LB → backend wire traffic stays TLS-protected.

Points to grasp:

- **TLS A and TLS B have distinct certificates, sessions, ciphers, ALPN, keys, and lifecycles.** One TLS session does not “tunnel through” the LB.
- The LB acts as **server** to the client and **TLS client** to the backend.
- TLS B authenticates the backend only when **the LB verifies CA/trust and hostname/SAN**, not merely setting HTTPS in `proxy_pass`.
- Backends do not automatically see client certificates/identities from TLS A; if **client authentication** or user identity is needed, build a verified propagation channel and separate authorization.

### 2.4. Comparing the Options

| Criterion | Passthrough | Terminate → HTTP | Terminate → TLS |
|---|---|---|---|
| LB reads HTTP plaintext | No (in pure L4 model) | Yes | Yes |
| LB → backend encrypted by TLS | Same client–backend TLS | No | Yes, second TLS session |
| Where public cert resides | Backend/post-LB terminator | LB | LB |
| Backend server certificate | Client verifies | Unneeded for HTTP | LB must verify |
| HTTP-path WAF/routing at LB | Usually no | Yes | Yes |
| Direct client–app mTLS | Possible | Not continuous across session | Not continuous; needs separate design |
| Internal CA/PKI needed | Service-dependent | No for HTTP hop | Yes if backend uses private CA |
| Edge logging/tracing | L4/metadata | Full HTTP context | Full HTTP context |

**Choose based on data sensitivity, threat model, compliance, and ops maturity**—not simply a console “TLS enabled” badge.

## 3. TLS Handshake and Properties an LB Must Handle

TLS **protects channel data and authenticates peers per policy**, typically via server X.509 certificates. It never proves a user is allowed to call an API.

### 3.1. Condensed TLS 1.3 Sequence

```mermaid
sequenceDiagram
    participant C as Client
    participant L as TLS endpoint (LB)
    C->>L: ClientHello: versions, key share, SNI/ALPN if used
    L-->>C: ServerHello: version, key share
    L-->>C: EncryptedExtensions, Certificate, CertificateVerify, Finished
    C->>C: Validate certificate chain, hostname, policy
    C-->>L: Finished (and client auth if requested)
    C->>L: Protected application data
    L-->>C: Protected application data
```

This is a conceptual diagram for a **server-certificate full handshake**, omitting exact messages, PSK resumption, HelloRetryRequest, and client cert details. In TLS 1.3, most post-ServerHello handshake info is encrypted. **Traditional ClientHello SNI is usually exposed**, though Encrypted ClientHello (ECH) hides inner names where client/server/CDN support it; never treat always-visible SNI as a sole security control.

### 3.2. Components to Understand

| Component | Role | Risk If Misconfigured |
|---|---|---|
| **Protocol version** | Picks supported TLS version | Exposes weak legacy SSL/TLS or breaks client interop |
| **Cipher suite / AEAD** | Encrypts and verifies data integrity | Weak algorithms or unsupported configurations |
| **ECDHE/key exchange** | Establishes session keys; enables forward secrecy when fitting | Unsuitable key groups and crypto policies |
| **Server certificate** | Hostname/service identity and public key | Expired, wrong SAN, untrusted chain, key compromise |
| **SNI** | Client signals target server name during handshake, if sent | LB serves wrong cert/vhost or misroutes backend |
| **ALPN** | Negotiates app protocol such as `h2`, `http/1.1` | Client and LB disagree on HTTP version |
| **Session resumption** | Optimizes reconnects via state/tickets/PSKs | Poor ticket key/lifetime governance; leak impact |
| **Client certificate (mTLS)** | Authenticates client in TLS session when required | Broken cert → identity/permission mapping |

In TLS 1.3, cipher suites do not encode key exchange, certificate signature, or elliptic curve choices; those negotiate separately. Never conclude an entire crypto policy is sound from a single cipher suite name.

### 3.3. TLS Versions and Hardening Principles

Modern baselines typically prefer **TLS 1.3** and allow **TLS 1.2** when legitimate clients require compatibility. SSL, TLS 1.0, and TLS 1.1 should not be used for new services. TLS 1.2 must restrict cipher suites and key exchanges to policy-approved choices (e.g., AEAD and forward secrecy where required).

No single cipher/cert/curve list fits every product. Cloud-managed LBs, NGINX, Envoy, HAProxy, F5, ingress controllers, and TLS libraries use **different defaults and cipher syntax**. Use vendor-supported policies, test actual negotiated ciphers, and maintain compatibility reviews.

**Never disable server certificate verification** or turn on “insecure/skip verify” to silence production handshake errors. That strips peer authentication from the exact TLS segment needing protection.

## 4. TLS Certificates: Public Endpoints and Backends Have Two Identity Sets

### 4.1. TLS A — Public Service Certificate

When calling `https://api.example.test`, the client must validate the server certificate against **hostname `api.example.test`** and its trust policy:

1. Certificate is valid against accurate system time.
2. Certificate chain reaches a client-accepted CA/trust anchor.
3. **Subject Alternative Name (SAN)** matches the requested hostname; never expect Common Name (CN) to substitute for SAN in modern clients.
4. Public/private key and signature algorithms are supported by the client.
5. Certificate policy, key usage, and revocation checks match client mechanics and applied rules.

**DNS returning an IP never proves the TLS peer is the right service.** Enforce hostname validation against the expected name even when dialing an IP from DNS or an LB VIP.

### 4.2. TLS B — Backend Certificates and Separate Trust

If the LB connects to `app-backend.internal.example.test:8443`, backends can use **certificates issued by an internal private CA**, provided the LB trusts that CA and verifies the matching SAN.

```text
Public client:
  URI        https://api.example.test/
  Trust      public/client-trusted CA policy
  TLS peer   edge LB

LB as backend TLS client:
  Upstream   app-backend.internal.example.test:8443
  Trust      approved internal CA bundle
  TLS peer   application server
```

A common mistake: LB dials a backend **IP address** while validating certificates against `app-backend.internal.example.test`. Config must explicitly define **the verified hostname**, SNI if needed by the backend, and the private CA bundle. If a backend serves a SAN for a different node, the LB must reject it—never disable verification to work around it.

### 4.3. Multi-Backend Pools Sharing One Service Identity

Suppose an LB balances across `app-01` and `app-02`, each holding its own certificate and distinct private key yet sharing **SAN `app-backend.internal.example.test`** for the same service identity. The LB verifies that single name across the pool.

Pros: simpler upstream verification config. Cons: when shared identity cannot distinguish nodes, add per-node asset identity/PKI and monitoring. **Nodes do not need to share one private key** to share a SAN; PKI can issue distinct certs and private keys per node per policy.

If architecture requires verifying **each exact node's identity** instead of a pooled service identity, LB/service discovery must bind per-node names into SNI and hostname validation for each connection. Never configure one shared `proxy_ssl_name` and claim individual hosts were uniquely authenticated.

### 4.4. Wildcards, Multi-Tenancy, and SAN Limits

Wildcards like `*.example.test` reduce cert counts across single-level hostnames yet widen blast radius if **private keys leak**. They do not cover arbitrary subdomain depths (e.g., `*.example.test` normally excludes `a.b.example.test`).

In multi-tenant setups, align certificate selection by SNI, HTTP `Host`/`:authority`, application tenant resolution, and access controls so requests never route into another tenant's data. **A hostname-matching certificate never proves a user may access a tenant.**

## 5. Mutual TLS (mTLS): Extra Authentication of Who Connects

**One-way TLS** requires clients to verify servers. **Mutual TLS** adds server verification of client certificates, enabling identity binding for devices or workloads via certificate mapping.

### 5.1. Two Distinct mTLS Cases

| Hop | Who Presents Client Cert? | Who Verifies? | Identity Proven |
|---|---|---|---|
| **Client → LB (TLS A)** | Browser/client app (if configured) | LB | Client cert identity within TLS A scope |
| **LB → App (TLS B)** | LB acting as backend TLS client | App | LB/proxy workload identity within TLS B scope |

Neither substitutes for the other. If mTLS ends at the LB, backends **do not directly observe** the client's cryptographic certificate handshake in TLS A.

### 5.2. Propagating Client Identity from LB to Application

When apps need edge-verified mTLS client identities, options depend on platform:

- LB passes verified cert metadata via a **strictly governed header**.
- LB mints a **signed token/assertion** or uses an authenticated identity propagation channel.
- App queries session identity via gateway/IdP.
- Or use TLS passthrough so the app verifies the client certificate directly.

**Never trust Internet-client-supplied headers** like `X-Forwarded-Client-Cert`, `X-SSL-Client-Verify`, or any “verified=true” string without strict trust boundaries:

1. Edge must **strip/overwrite** sensitive client-supplied headers.
2. Only trusted proxy components may inject verified metadata.
3. Proxy → app links must be secured, typically with mTLS and network policies.
4. Apps accept identity metadata strictly over verified hops, applying independent mapping/authorization.
5. Trust client certs only after validating chain, SAN/identity, policy, and revocation per requirements.

A header **does not become cryptographic proof** merely by naming certificate fields. Compromised proxies or direct-to-backend access paths let headers be forged.

### 5.3. Difference Between mTLS and Authorization

A certificate proves a peer holds a private key and a PKI-issued identity; it never grants database read rights or admin access. Apps must still check:

- Is this certificate/service identity permitted to call this endpoint?
- Do user/role rights, token scopes, tenant, and data boundaries align?
- Are step-up/MFA or approvals needed for sensitive actions?
- Was access revoked in the IdP/PKI/NAC?

In microservices, service meshes or inter-workload mTLS prove **service identity**, while **user authorization** remains a separate layer.

## 6. Preventing Load Balancer Bypass and Protecting Origins

**Origin bypass** happens when an untrusted client or actor connects straight to a backend, bypassing edge WAFs, rate limits, authn/authz gateways, header normalization, or monitoring.

Example:

```text
Intended design:
  Internet → LB/WAF → Private-subnet App

Unintended path:
  Internet → Alternate public IP/port on App  (bypasses LB/WAF)
```

Even when the LB runs strict TLS B, origin bypass persists if apps expose public IPs or overly broad security groups.

### 6.1. Defense in Depth

1. **Avoid backend public IPs unless strictly needed**; use private subnets/VPCs, private service endpoints, or restricted paths.
2. Backend security groups/firewalls **allow only authorized LB/proxy sources** onto app ports—never open to all Internet hosts.
3. Where east–west risk exists, authenticate the LB with **mTLS** or proper service identity.
4. Apps trust headers/identities solely from authorized proxy hops.
5. Enforce **app-level authorization**, never assuming WAF-passed requests are authorized.
6. Audit origin DNS, certificates, alternate/debug ports, and management interfaces for accidental public exposure.
7. Test unauthorized direct paths explicitly in lab/staging rather than checking only the normal VIP.

**LB IP allowlists have limits** when LBs use shared egress IPs, NAT, shifting CDN ranges, or multiple allowed paths; update from authoritative sources and pair with cryptographic identity where feasible.

### 6.2. Relationship Between TLS and Network Segmentation

TLS B encrypts backend hops and authenticates peers; it **does not restrict which workloads may initiate connections** without network policy. Firewalls restrict source/destination; they **do not replace certificate verification** across compromised links.

Defense in depth requires both:

```text
LB → Backend:
  Network reachability = authorized proxies/LBs only
  TLS encryption       = protects hop content
  Server identity      = backend cert verified against right name
  Optional client auth = backend verifies LB cert
  App authorization    = independent API/user/workload policies
```

## 7. HTTP Reverse Proxy Headers: A Frequent Source of Security Bugs

Post-termination, apps see the LB's IP rather than the real client IP. Scheme and origin metadata travel via headers—useful yet **untrustworthy from arbitrary senders**.

### 7.1. Common Headers

| Header / Mechanism | Common Purpose | Risk If Blindly Trusted by App |
|---|---|---|
| `X-Forwarded-For` | Client/proxy IP chain for audits and policies | Client injects fake IPs, bypassing IP allowlists/rate limits |
| `X-Forwarded-Proto` | Edge-facing scheme like `https` | App treats plain HTTP as HTTPS or emits broken redirects/cookies |
| `X-Forwarded-Host` | Original hostname through proxy | Host-header poisoning, broken password-reset/callback URLs |
| `Forwarded` (RFC 7239) | Standardized `for`, `proto`, `host` | Missing trust/normalization, parser discrepancies |
| `Host` / HTTP/2 `:authority` | Virtual host/application routing | Cross-tenant misrouting, unsafe URL generation |
| PROXY protocol v1/v2 | Passes client address/port at transport pre-payload | Exposed port lets untrusted senders spoof client IPs |
| Cert-identity headers | Edge-verified client identity | Unauthorized privilege escalation if client-settable |

**Never treat a header as user authentication.** IPs can reflect NAT/proxies and headers can be forged by any client outside trusted proxy chains.

### 7.2. Proper Trust Model for Forwarded Headers

Secure designs typically:

1. **Block direct** Internet → app access; allow only LBs/proxies.
2. Configure LBs to **strip or overwrite** client-sent headers used for security decisions.
3. Let apps trust headers only when the **network peer** is a managed LB/proxy; across multiple hops, parse chains explicitly.
4. Validate hostnames/schemes against per-service **allowlists** instead of echoing arbitrary client `Host` values.
5. Rely on OAuth2/OIDC/tokens/mTLS for user/service identity and authz rather than self-declared `X-Forwarded-User`.
6. Test requests carrying client-injected `X-Forwarded-For`, `Forwarded`, and `X-Forwarded-Proto` to prove they confer zero privilege shifts.

In NGINX, `$proxy_add_x_forwarded_for` **appends `$remote_addr` onto any existing client-sent `X-Forwarded-For` header**. Hence at the outermost edge, **never assume the entire chain is trustworthy**. Overwrite with the directly observed client IP (`$remote_addr`), or parse trusted proxy chains explicitly if a CDN sits upstream.

### 7.3. When a CDN Sits Ahead of the LB

```text
Internet client → CDN → LB → Backend
```

The LB sees **the CDN's IP** as its network peer. To recover original client IPs:

- Trust client-IP headers strictly from **verified, authorized CDNs**, confirming traffic arrived via trusted CDN IPs/tunnels.
- Refresh CDN IP ranges/identities from vendor feeds; never let arbitrary Internet hosts claim “from CDN.”
- Overwrite and normalize headers before apps consume them.
- Across multiple CDNs/proxies, walk chains from **the last trusted hop backward** rather than grabbing arbitrary positions.

If apps do not genuinely need client IPs for security decisions, minimize reliance on them and enforce identity/tokens and edge policies instead.

## 8. Application Frameworks Behind TLS Termination

Backends receiving internal HTTP or HTTPS from LBs can misread request origins if misconfigured. Common bugs:

- App redirects `https://` down to `http://` or loops redirects between LB and app.
- `Set-Cookie` omits `Secure` despite HTTPS at the frontend.
- Password-reset/email links build absolute URLs from untrusted `Host`.
- App rate-limits the LB's IP as one giant user, or trusts client-forged IPs.
- CSRF/callback/origin checks read the wrong scheme or host.

### 8.1. Separating “External URL” from “Upstream Transport”

```text
External URL: https://api.example.test
Client TLS:   Browser ↔ LB
Backend hop:  LB ↔ App (HTTP or HTTPS)
App origin:   api.example.test / https, per trusted proxy configuration
```

Behind reverse proxies, configure a **canonical external base URL** and strict lists of trusted proxies and allowed hosts. Never treat raw `X-Forwarded-Host`/`X-Forwarded-Proto` from clients as fact.

### 8.2. Conceptual Spring Boot Example

Spring Boot supports configuring forwarded-header handling, e.g.:

```yaml
# application.yml - illustrative example where direct access is already blocked.
server:
  forward-headers-strategy: framework
  servlet:
    session:
      cookie:
        secure: true
        http-only: true
```

**Warning:** enabling forwarded-header processing tells the app to trust forwarded metadata. Ensure proxies/ingress **overwrite untrusted inputs** and backends accept requests strictly from trusted hops. Exact filter behavior and support depend on Spring Boot version, servlet/reactive stack, and deployment.

`cookie.secure: true` restricts browser session cookies to HTTPS, yet does not replace HSTS, `SameSite`, CSRF defenses, or authentication/authorization. With extra reverse proxies, check both standard `Forwarded` and `X-Forwarded-*` to avoid **conflicting header semantics**.

### 8.3. Conceptual Express/Node.js Example

```javascript
const express = require("express");
const app = express();

// Trust only managed adjacent proxies; NEVER set true blindly
// when multiple paths exist or direct access is unrestricted.
app.set("trust proxy", "loopback");

app.get("/health", (req, res) => {
  res.json({ ok: true, secure: req.secure });
});

app.listen(3000, "127.0.0.1");
```

This snippet **suits only setups where the reverse proxy connects over loopback on the same host**. If the LB sits on another host/VPC, specify exact trusted CIDRs/hops and matching network rules—never paste `"loopback"` expecting production to match. Unrestricted `trust proxy=true` on directly reachable apps lets clients spoof IP and scheme.

Never leak cookies, session tokens, credentials, or sensitive identifiers inside `/health`. Always test live auth flows through the LB when configuring HTTPS termination.

## 9. NGINX Sample Config: Edge HTTPS with Verified Backend TLS

This section illustrates **an architecture with two independent TLS sessions**:

```text
                  TLS A                         TLS B
Client --------------------------> NGINX --------------------> App nodes
          api.example.test:443        |     10.20.40.11:8443
                                     |     10.20.40.12:8443
                                     |
                       Verify backend identity:
                       app-backend.internal.example.test
```

Assumptions:

- Public DNS `api.example.test` points to the NGINX VIP/edge.
- Each backend holds its **own certificate** from a trusted internal CA with SAN `app-backend.internal.example.test`.
- NGINX holds the cert/key for `api.example.test`, plus the **CA bundle** verifying backends.
- Firewall allows only the LB to reach backend TCP `8443`; Internet clients cannot reach backends directly.
- Backends serve HTTPS on `8443` or sit behind a trusted local TLS terminator.

### 9.1. Sample Configuration

```nginx
# nginx.conf or file included inside the "http" context.
# Educational example; NOT a complete production configuration.

upstream application_nodes {
    server 10.20.40.11:8443;
    server 10.20.40.12:8443;
}

server {
    listen 443 ssl;
    server_name api.example.test;

    # TLS A: client-facing certificate.
    ssl_certificate     /etc/nginx/tls/public-api-chain.pem;
    ssl_certificate_key /etc/nginx/tls/public-api-key.pem;
    ssl_protocols       TLSv1.2 TLSv1.3;

    # Short test HSTS; do not blindly enable
    # includeSubDomains or preload on live domains yet.
    add_header Strict-Transport-Security "max-age=300" always;

    location / {
        # TLS B: NGINX acting as TLS client toward application.
        proxy_pass https://application_nodes;
        proxy_ssl_protocols TLSv1.2 TLSv1.3;

        # Enforce backend certificate verification.
        proxy_ssl_trusted_certificate /etc/nginx/ca/internal-backend-ca.pem;
        proxy_ssl_verify on;
        proxy_ssl_verify_depth 3;
        proxy_ssl_server_name on;
        proxy_ssl_name app-backend.internal.example.test;

        # Edge is the first trust boundary: do not append
        # client-supplied X-Forwarded-For values.
        proxy_set_header Host api.example.test;
        proxy_set_header X-Forwarded-Host api.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Request-ID $request_id;

        # Prevent client-forged Forwarded or identity headers
        # from passing unchanged to the backend.
        proxy_set_header Forwarded "";
        proxy_set_header X-Forwarded-Client-Cert "";

        proxy_connect_timeout 5s;
        proxy_read_timeout 30s;
    }
}
```

**Read carefully before applying:**

1. `ssl_certificate` and `ssl_certificate_key` govern **TLS A**. Protect private keys via file permissions/KMS/HSM or platform secret stores; never commit to Git.
2. `proxy_pass https://...` enables TLS B, yet without `proxy_ssl_verify on`, CA, and matching name, **never assume the backend is authenticated**.
3. `proxy_ssl_name app-backend.internal.example.test` sets the verified TLS name and SNI sent when `proxy_ssl_server_name on` is set. Both pool IPs must present certs with a matching SAN.
4. `X-Forwarded-For $remote_addr` reflects the peer **directly seen by NGINX**. Behind a CDN, that may be the CDN IP—never call it end-user IP blindly. To get original IPs, configure trusted CDN ranges/real-IP handling separately.
5. `Host` and `X-Forwarded-Proto` are pinned to the vhost's hostname and HTTPS listener in this **single-vhost** sample. Multi-hostname setups need dynamic mappings/allowlists rather than hardcoding across tenants.
6. Setting `Forwarded ""` and `X-Forwarded-Client-Cert ""` in NGINX `proxy_set_header` omits those headers upstream per NGINX empty-header semantics; also strip any **vendor-specific identity headers** active in your stack.
7. `max-age=300` is test HSTS. Raise it only once HTTPS and all covered hostnames prove stable.
8. Timeouts here assume fairly short requests; gRPC/streaming, large uploads, or long polling need SLO-aligned tuning to prevent spurious 504s.
9. This sample omits HTTP port-80 redirects, client mTLS, OCSP, rate limits, request-size caps, access logging, and extra hardening; complete per your threat model.
10. Syntax/support depends on NGINX version and compiled SSL library. Follow organizational verification and rollout processes before touching production.

### 9.2. If the Backend Requires mTLS from the LB

Inside `location`, add a **dedicated LB client certificate/key**:

```nginx
# Enable only if backend actually mandates client certificates.
proxy_ssl_certificate     /etc/nginx/tls/lb-client.crt;
proxy_ssl_certificate_key /etc/nginx/tls/lb-client.key;

# Retain backend TLS verification directives:
# proxy_ssl_trusted_certificate ...
# proxy_ssl_verify on;
# proxy_ssl_name app-backend.internal.example.test;
```

At the backend TLS terminator, **mandate and verify the LB's certificate** against a dedicated CA/trust anchor—for example in an NGINX server block:

```nginx
# Illustrative config for a backend with dedicated TLS termination.
server {
    listen 8443 ssl;
    server_name app-backend.internal.example.test;

    ssl_certificate     /etc/nginx/tls/backend-chain.pem;
    ssl_certificate_key /etc/nginx/tls/backend-key.pem;

    ssl_client_certificate /etc/nginx/ca/approved-lb-client-ca.pem;
    ssl_verify_client on;

    location / {
        proxy_pass http://127.0.0.1:8080;
    }
}
```

Now the LB verifies **backend server identity**, and the backend verifies **LB client identity**. The app on port `8080` still enforces authorization and should accept connections strictly from the local TLS terminator. The LB's certificate never proves an Internet user was authenticated.

**Never share one LB mTLS client private key across all applications.** Issue role-scoped keys/identities, restrict access, rotate, and audit.

### 9.3. Checking Config Before Reloading

```bash
# On an authorized NGINX host.
sudo nginx -t

# Only after valid syntax and approved change control,
# reload via your operational process.
# sudo nginx -s reload
```

`nginx -t` validates syntax and basic resource paths; it **does not prove backends are healthy, CA/SAN match live connections, or origin bypass is closed**. Never reload a production LB that is your sole management path without a tested rollout/rollback plan.

## 10. Layer-4 Load Balancer TLS Passthrough Example

An L4 LB can simply forward TCP bytes:

```nginx
# Minimal example for NGINX stream module.
# Place "stream" in top-level context, separate from "http".
stream {
    upstream tls_application_nodes {
        server 10.20.40.11:8443;
        server 10.20.40.12:8443;
    }

    server {
        listen 443;
        proxy_pass tls_application_nodes;
    }
}
```

In this model:

- NGINX **presents no app certificate** and never decrypts HTTP; the TLS handshake runs between client and backend.
- Each backend must present a certificate matching the client-requested hostname, with proper TLS settings and key management.
- HTTP-path routing or L7 WAF inspection cannot run at this pure `stream` LB.
- The NGINX `stream` module must be compiled/loaded in your installation; sample syntax doesn't guarantee every build supports it.
- TCP reachability to the backend does not prove **valid TLS certificates**, healthy apps, or HTTP 200.

Some L4 proxies support **`ssl_preread`** to read ClientHello SNI/ALPN for backend routing **without decrypting**. Yet with **ECH** and encrypted ClientHello mechanisms, never assume real target SNI stays visible. Moreover, client-sent SNI **is never identity/authorization proof**.

### 10.1. Passthrough and Client IP

Backends may see the L4 proxy's IP instead of the client IP depending on forwarding/NAT/DSR mode. **PROXY protocol** is one mechanism passing source address/port metadata to backends.

PROXY protocol **is not client authentication**. If a backend exposes a PROXY-protocol port to untrusted sources, attackers can spoof arbitrary source IPs. Accept PROXY protocol strictly from authorized LBs, segmented networks, and pair with mTLS/ACLs where architecture demands.

## 11. TLS, HTTP/2, gRPC, WebSockets, and HTTP/3/QUIC

TLS policies must align with **application protocols and handoff points**. An LB might speak HTTP/2 to clients yet HTTP/1.1 to backends, or terminate HTTP/3 over QUIC at the edge and forward HTTP/2 HTTPS downstream.

| Protocol / Scenario | Key Characteristics | Operational Risks |
|---|---|---|
| HTTPS HTTP/1.1 | Multiple requests reuse connections | Idle timeouts, keep-alive, header normalization |
| HTTP/2 | Multiplexes streams over one connection; ALPN usually `h2` | Stream limits, flow control, proxy quirks, parser-mismatch smuggling |
| gRPC | Typically built on HTTP/2 with long-lived RPCs | LB/backend protocol mismatch, idle/read timeouts, unsafe retries |
| WebSocket | Uses HTTP Upgrade or version-specific frames | Handshake/header breaks and idle-timeout disconnects |
| HTTP/3 | QUIC over UDP with integrated TLS 1.3 handshake | UDP/443 firewalls, QUIC transport, H3 edge → H2/H1 backend, telemetry |
| Server-Sent Events/long polling | Streaming responses / long-lived connections | Buffering, read timeouts, connection draining |

### 11.1. Two Hops with Different HTTP Versions

```text
Browser -- HTTP/3 over QUIC --> Edge LB
Edge LB -- HTTP/2 over TLS --> Application
```

Here, the LB **terminates QUIC/TLS** and opens a distinct backend hop. Seeing `HTTP/3` in a browser never means the backend runs HTTP/3 or TLS 1.3. Likewise, HTTP/2 support at the edge does not guarantee NGINX or a service mesh proxies gRPC cleanly unless backend protocol settings match.

HTTP/3 embeds TLS 1.3 inside QUIC **rather than using TCP TLS records**. A firewall watching only TCP/443 misses QUIC; operations must govern UDP/443 deliberately and monitor that path.

### 11.2. HTTP/2, Parser Mismatch, and Request Smuggling

When an edge accepts HTTP/2 and translates to HTTP/1.1, both tiers must agree on **framing, headers, body lengths, and message boundaries**. Mismatched parsers can cause request desynchronization/smuggling in certain implementations.

To reduce risk:

- Keep LBs, gateways, servers, and HTTP libraries patched.
- Reject **ambiguous/invalid framing headers** before reaching backends.
- Ensure edge and app align on `Content-Length`, `Transfer-Encoding`, pseudo-headers, and duplicate/invalid headers per specs/implementations.
- Test valid and malformed requests using approved security test suites.
- Enable fitting WAF rules without treating WAFs as a substitute for sound parsers.

### 11.3. gRPC, Streaming, and Health Checks

An HTTP GET `/health` returning 200 does not prove a gRPC endpoint works with proper protocol, TLS identity, and authorization. Use gRPC Health Checking Protocol or authorized business probes, checking SNI, ALPN `h2`, service paths, and upstream timeouts.

If backends mandate mTLS, health probes need valid identities or a **tightly scoped, protected dedicated health endpoint**. Never turn off backend client certificate verification just to let LB probes pass.

## 12. HSTS, HTTPS Redirects, and Secure Application Behavior

**HTTP Strict Transport Security (HSTS)** is an HTTPS-emitted website policy telling browsers to access the domain solely via HTTPS for a set period. It curbs HTTP-to-HTTPS downgrades once cached by browsers or preloaded.

Sample header:

```http
Strict-Transport-Security: max-age=300
```

This is a **pilot value**. Increase duration via change control once stable. Exercise extreme care with:

- `includeSubDomains`: covers nested subdomains; can break legacy HTTP apps.
- `preload`: carries strict eligibility and slow addition/removal processes; rollback isn't simple.

### 12.1. Should Edge or Application Emit HSTS?

If the edge LB manages HTTP responses, HSTS usually lives at **the client-facing HTTPS termination point**. If the app also emits it, coordinate policy so conflicting headers aren't sent. HSTS applies only over valid HTTPS; plain HTTP responses cannot reliably set HSTS in standard browsers.

### 12.2. HTTP → HTTPS Redirects

An LB may listen on HTTP port `80` to redirect to HTTPS, while avoiding:

- Redirecting to non-allowlisted `Host` headers.
- Loops between LB (HTTPS) and app (HTTP backend) when the app misreads external scheme.
- Redirecting `https` back to `http` due to unsafe app URL generation.
- Leaking secrets/tokens inside query strings logged to access logs.
- Breaking health endpoints or machine-to-machine clients via unexpected redirects.

For HTTPS-only APIs, **closing port 80 entirely** can be a sound option; choosing redirect vs. deny depends on UX, HSTS, and client types.

### 12.3. Secure Cookies and Authorization

Session-based apps should configure `Secure`, `HttpOnly`, and `SameSite` per policy. Never trust `req.secure` solely from an unverified forwarded header. Across multi-hostname/tenant edges and apps, audit cookie `Domain`, `Path`, and redirect callbacks to avoid leaking cookies to unintended hosts.

**TLS encrypts in-session requests**; it does not fix IDOR/BOLA, CSRF, SSRF, injection, or broken user permissions—those belong to application and layered controls.

## 13. Session Resumption, Tickets, and TLS 1.3 Early Data (0-RTT)

LBs process heavy TLS handshake volume, so **session resumption** performance and security must be governed together.

### 13.1. Session Resumption

Clients reuse permitted state (e.g., session tickets/PSKs) to cut handshake overhead on reconnects. LBs must manage:

- Resumption/session ticket lifetimes and rotation policies.
- Key sync vs. isolation across LB nodes if sharing session state.
- Protecting ticket encryption keys inside secret managers.
- Emergency revocation or shortening lifetimes upon key-compromise risk.
- Interactions with certificate rotation, backend policies, and user auth/session revocation.

**Resumption is not user session authorization**: shorter TLS handshakes do not guarantee app tokens stay valid. Enforce user privileges independently.

### 13.2. TLS 1.3 0-RTT and Replay Risk

TLS 1.3 enables **early data (0-RTT)** under matching resumption state. Data arrives prior to full handshake completion, trimming latency, **yet 0-RTT lacks normal 1-RTT anti-replay guarantees**.

Therefore:

- Never enable 0-RTT unconditionally for side-effecting APIs like orders, transfers, password changes, or admin actions.
- If used, restrict strictly to proven replay-safe reads, backed by cluster-wide anti-replay controls and policies.
- Handling of `425 Too Early`/retries varies by client and server; never assume uniform compliance.
- Without clear latency justification and verification capacity, **keeping early data off** is simpler and safer for sensitive services.

**HTTP `GET` does not automatically guarantee zero side effects.** Inspect business logic before declaring any endpoint replay-safe.

## 14. Certificate, Private Key, and Rotation Lifecycles Across Hops

Certificates valid today expire tomorrow. Even well-tuned LBs suffer outages if private keys are swapped mismatched, SANs miss names, or backend trust bundles lag CA rotations.

### 14.1. Inventory Fields to Maintain

| Field | Meaning |
|---|---|
| Endpoint / domain | Public hostname, internal service name, and owner |
| TLS hop | Client–CDN, CDN–LB, LB–App, App–Service |
| Certificate SAN / issuer | Protected names and issuing CA |
| Private key storage | HSM/KMS/secrets manager/protected files, authorized principals |
| Expiry / renewal | Expiration timestamp, issuance/renewal automation, accountable owner |
| Trust bundle | Client trust store, LB backend CA, app mTLS client CA |
| Protocol policy | TLS versions, cipher suites, ALPN, client auth, SNI |
| Rotation/rollback | Versioned safe plan for swapping certs/keys/CAs |
| Monitoring | Expiry alerts, validation failures, 5xx, handshake errors |

### 14.2. Public and Internal Certificate Rotation

**Public-facing certificates** may use ACME or provider-managed LB/CDN cert services. Audit **domain control validation** methods (DNS/HTTP/TLS-ALPN challenges), DNS permissions, automation credentials, and renewal status.

**Backend certificates** may come from private CAs with short lifetimes per PKI capabilities. Ensure:

- The LB trusts **the new CA** before backends shift to certs signed by the new CA.
- New certificates hold matching SANs, EKU/key usages, and key algorithms.
- Backend nodes roll out sequentially while watching TLS B failure rates.
- Once migration is verified, revoke or purge retired CAs/credentials from trust bundles per policy.
- Rollback plans never leave untrusted CAs open indefinitely.

### 14.3. Controlled Rotation Workflow

```mermaid
flowchart TD
    A["Inventory cert/key/CA/SAN & trust dependencies"] --> B["Issue new cert per policy"]
    B --> C["Verify SAN/chain/expiry/key storage"]
    C --> D["Update trust bundle first if CA changes"]
    D --> E["Canary one LB/backend node"]
    E --> F{"Handshakes, app health, metrics OK?"}
    F -- No --> G["Rollback per plan, preserve evidence"]
    F -- Yes --> H["Roll out remaining nodes"]
    H --> I["Monitor validation errors, traffic, expiry"]
    I --> J["Revoke old trust/keys and audit"]
```

### 14.4. Common Rotation Failures

- **Chain missing intermediate:** clients with cached intermediates work while clean clients fail.
- **SAN missing hostname:** health probes dial IPs or node names absent from the issued cert.
- **Leaf cert swapped yet backend trust store stale** after CA rotation.
- **Private key mismatches cert** or file permissions block LB reload.
- **One node serves stale cert:** intermittent errors as LBs balance across nodes.
- **Clock skew:** “not yet valid” or “expired” errors.
- **Broken CRL/OCSP policy:** causes validation failures or unexpected fallbacks depending on implementation; know your active policy.
- **Client-cert CA rotated:** mTLS backends reject the LB despite valid server certificates.

To prevent outages, set **advance expiry alerts** on both hops, automate with least privilege, and always test against live client/backend TLS policies rather than reading dates in static files.

## 15. Cloud Load Balancers, Kubernetes Ingress, and Service Meshes

### 15.1. Cloud-Managed LBs: Do Not Confuse HTTPS Listeners with Backend TLS

A cloud LB might configure:

```text
Public listener:
  HTTPS :443 → public certificate → TLS policy

Backend / target group:
  HTTP :8080 or HTTPS :8443 (per setting)
```

**Enabling an HTTPS listener does not automatically enable backend HTTPS.** Even “HTTPS target groups” differ across cloud vendors regarding **backend certificate validation**, SNI, health probes, and mTLS. Read exact docs for your product/version and **test live behavior**—never assume `protocol=HTTPS` enforces browser-grade CA/chain hostname verification.

Cloud security groups/network ACLs must also lock backends strictly to authorized paths. An edge LB/WAF never stops direct public origin access if routes/firewalls remain open.

### 15.2. Kubernetes Ingress Controllers

```text
Internet
   |
Ingress Controller: HTTPS cert for api.example.test
   |
   +-- HTTP to Service/Pod (some defaults/designs)
   |
   +-- HTTPS to Service/Pod (when backend TLS configured)
          |
      Application TLS terminator
```

An Ingress object holding a client-facing TLS Secret **does not prove** traffic to Pods is protected. Check:

- Does the ingress TLS secret/cert match namespace, hostname, and validity?
- Does the controller speak HTTP, HTTPS, or gRPC/TLS to the Service?
- If backend HTTPS is on, are **CA trust and hostname verification** actually enabled?
- Do Service endpoints/Pod readiness reflect healthy apps?
- Do namespaces/NetworkPolicies/CNIs block direct Pod bypass?
- Do cert Secrets enforce RBAC/rotation/safe reloading without storing private keys in manifests or logs?

Controllers use differing annotations/CRDs for backend protocol, verify depth, trusted CAs, and upstream SNI. **Config names are not portable**; never copy annotations from another controller assuming they work.

### 15.3. Service Meshes and Sidecar mTLS

In service meshes, sidecar/ambient proxies terminate and initiate **workload-to-workload mTLS** on the app's behalf:

```text
Client --TLS A--> Ingress --HTTP--> Local proxy
Local proxy --mTLS mesh--> Destination proxy --HTTP--> Application
```

Mesh mTLS protects **proxy-to-proxy hops** and verifies workload identities, yet app ↔ local proxy may run plaintext over loopback/pod namespace by design. Document trust boundaries accurately instead of labeling everything “end-to-end encrypted” when apps don't terminate TLS themselves.

Verify **mTLS modes**, `PeerAuthentication`/`AuthorizationPolicy` equivalents, certificate rotation, service identities, and non-mesh/bypass ports. Service meshes never replace user authentication or internal app authorization.

### 15.4. Multi-Hop CDN → WAF → LB → App

```text
Client ── TLS 1 ──> CDN ── TLS 2 ──> WAF/LB ── TLS 3 ──> App
```

At every hop check:

1. Which endpoint **terminates TLS**, holds private keys, and sees plaintext?
2. Does the initiator validate **server identity/certificate** of the next hop?
3. Are **client certs/mTLS** required internally?
4. Can traffic bypass any hop?
5. How are headers, SNI, ALPN, `Host`, request IDs, and user identities propagated?
6. How do logs/monitoring/IR correlate events across hops?

Avoid saying “end-to-end TLS” without naming endpoints. With three distinct TLS sessions, data is encrypted **hop-by-hop**, while decrypted at intermediaries.

## 16. Diagnosing TLS Hop-by-Hop with Safe Tools

When users report “HTTPS broken,” isolate **DNS**, **TCP/QUIC**, **TLS A**, **LB routing**, **TLS B**, **backend app**, and **authorization**. One browser warning or HTTP `502` can originate in multiple layers.

### 16.1. Investigation Workflow

```mermaid
flowchart TD
    A["Client fails calling HTTPS API"] --> B{"DNS & route to LB/VIP right?"}
    B -- No --> C["DNS, IP/VIP, IPv4/IPv6, network routing"]
    B -- Yes --> D{"Transport to LB working?"}
    D -- No --> E["Firewall, TCP/443 or QUIC/UDP/443, LB listener"]
    D -- Yes --> F{"TLS A handshake + hostname verify OK?"}
    F -- No --> G["Cert/SAN/CA, expiry, SNI, TLS versions, ALPN"]
    F -- Yes --> H{"LB picks healthy upstream & routes right?"}
    H -- No --> I["Host/path rules, health checks, target registry"]
    H -- Yes --> J{"TLS B to backend OK?"}
    J -- No --> K["Backend SNI, SAN, internal CA, mTLS, crypto policy"]
    J -- Yes --> L{"HTTP/app response & authZ OK?"}
    L -- No --> M["Proxy headers, request routing, tokens, app logs, timeouts"]
    L -- Yes --> N["Verify SLOs, logs, performance, and policy"]
```

**With passthrough**, the handshake runs directly client ↔ backend, so replace the TLS A/TLS B branches above with **one end-to-end TLS session** forwarded by the LB.

### 16.2. Testing TLS A with OpenSSL

On Linux/macOS or Bash with OpenSSL, from an authorized network:

```bash
# Observe TLS handshake with SNI and hostname verification.
# .test hostnames work only with lab DNS or hosts file entries.
openssl s_client \
  -connect api.example.test:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error \
  -showcerts \
  -alpn h2,http/1.1 < /dev/null
```

Verify:

- Negotiated protocol and cipher match baseline.
- Peer cert chain, issuer, validity, and SAN match `api.example.test`.
- `-servername` drives SNI cert/vhost selection.
- `-verify_hostname` enforces hostname checks; `-verify_return_error` prevents silently ignoring validation failures.
- ALPN selects `h2`/`http/1.1` as expected.

**Limits:** TLS A passing does not prove backend TLS B is verified; `s_client` tests TLS only, not HTTP authorization. Validation depends on local trust stores and exact OpenSSL options.

### 16.3. Bypassing DNS to Test One VIP While Keeping TLS Hostname

To separate wrong DNS answers from LB TLS in a lab, test an illustrative VIP IP:

```bash
# --resolve pins the IP for this test only.
# Never skip cert checks with -k/--insecure.
curl -v \
  --resolve api.example.test:443:198.51.100.10 \
  --max-time 10 \
  https://api.example.test/health
```

`curl --resolve` retains the URL hostname for HTTP Host, SNI, and cert validation while dialing the specified IP. `198.51.100.10` is **for documentation only**; swap in a valid VIP inside your authorized test environment.

If direct IP works while normal DNS fails, inspect DNS resolvers/caches, IPv4/IPv6, multiple VIPs, or per-address routes before touching certificates.

### 16.4. Testing TLS B Directly from an Authorized Network

Connect from a host/namespace allowed to reach the backend:

```bash
# Backend certificate uses an approved private CA.
openssl s_client \
  -connect 10.20.40.11:8443 \
  -servername app-backend.internal.example.test \
  -verify_hostname app-backend.internal.example.test \
  -CAfile ./internal-backend-ca.pem \
  -verify_return_error < /dev/null
```

Expectation: backend serves a cert with matching SAN and CA; handshake completes cleanly. If the backend **mandates a client certificate**, this command fails unless given an **authorized test client cert** (`-cert`/`-key`)—never pull production keys outside authorized boundaries.

This tests **from test client to backend**, not proving the LB itself enabled `proxy_ssl_verify` or right `proxy_ssl_name`. Inspect LB config and LB handshake logs directly.

### 16.5. Reading Certificate Files Without Exposing Private Keys

```bash
openssl x509 \
  -in ./backend-cert.pem \
  -noout -subject -issuer -dates -ext subjectAltName
```

Reads permitted cert fields without touching private keys. Yet a valid cert file on disk does not prove the live backend daemon **loaded it**, matches the key, or sends the full chain. Always inspect the live presented certificate.

### 16.6. Are TLS 1.2 and TLS 1.3 Actually Supported?

```bash
# Tests negotiation only; does not replace full crypto policy validation.
openssl s_client -connect api.example.test:443 \
  -servername api.example.test -tls1_2 < /dev/null

openssl s_client -connect api.example.test:443 \
  -servername api.example.test -tls1_3 < /dev/null
```

These bare commands **lack full hostname checks**; pair them with `-verify_hostname` above. Never take TLS 1.2/1.3 connectivity alone as proof that ciphers, certificates, or app authz are safe.

### 16.7. Testing the End Request Without Disabling TLS Verify

```bash
curl -v --max-time 10 https://api.example.test/health
curl -I --max-time 10 https://api.example.test/
```

`-I` sends `HEAD`; some apps return `405 Method Not Allowed` on `HEAD` even when `GET` works. **Never rely solely on `HEAD`** to judge an API. For private CAs on client tests, supply an approved CA bundle instead of `-k`.

## 17. Troubleshooting by Symptom: From TLS Errors to HTTP 5xx

### 17.1. Quick Diagnostic Table

| Symptom | Likely Cause | Evidence to Inspect |
|---|---|---|
| Browser reports **certificate name mismatch** | LB picked wrong cert via SNI, SAN lacks hostname, wrong vhost route | `s_client -servername`, SAN, cert selection, LB listeners |
| **Unknown CA / untrusted issuer** | Chain lacks intermediate, wrong trust bundle, or un-pushed new CA | Wire chain, client trust store, CA rotation status |
| **Certificate expired/not yet valid** | Expired leaf/CA, clock skew, stale LB node cert | Cert validity, NTP, all LB/backend nodes |
| TLS handshake reset after ClientHello | Protocol/cipher/curve mismatch, mTLS requirement, gateway/firewall | TLS version, SNI, LB logs, client capabilities |
| Some clients fail, others succeed | Differing trust stores/TLS support/IPv6 VIPs or per-node LB certs | Group by client OS, IP, SNI, LB zone, ciphers |
| LB-to-backend reports **hostname verification failed** | Wrong `proxy_ssl_name`, mismatched backend SAN, IP mismatch | LB upstream TLS config, backend cert/SNI, SAN |
| LB-to-backend reports **untrusted CA** | Missing internal CA/chain, new cert signed by different CA | `proxy_ssl_trusted_certificate`, CA rotation & chain |
| Backend rejects LB **client cert** | Missing/wrong CA mTLS cert, EKU, expiry, identity, revocation | Backend TLS logs, client cert, LB proxy SSL settings |
| HTTP `502` or equivalent | LB cannot connect/handshake upstream, bad upstream response, protocol mismatch | LB error logs, target state, TLS B handshake, HTTP protocol |
| HTTP `503` or equivalent | Zero healthy targets, policy/saturation, app unavailable | Target health, probes, scaling, backend logs |
| HTTP `504` or equivalent | Connect/read timeout toward upstream per LB semantics | Connect/read timeouts, backend latency, routes, traces |
| **Redirect loop** | LB sees HTTPS while app sees HTTP; wrong forwarded proto | LB/app scheme, trusted headers, external URL, redirect code |
| **Cookies dropped/not sent** | `Secure`/`SameSite`/domain/path or cross-origin policy | Browser DevTools, `Set-Cookie`, `Host`/scheme, app config |
| **Wrong/spoofed client IP** | Trusts client `X-Forwarded-For`, wrong `trust proxy`, CDN hop confusion | Header overwrites, trusted proxy ranges, LB/app logs |
| **HTTP/2/gRPC fails while HTTP/1.1 works** | ALPN/proxy protocol/streaming timeout/flow-control mismatch | Client protocol, LB backend protocol, app/gRPC logs |
| **QUIC/HTTP/3 fails on one network** | Blocked UDP/443, MTU/path/QUIC differences | UDP flows, ALPN/H3, HTTP/2 fallback, client telemetry |
| **Passthrough shows zero HTTP logs at LB** | LB doesn't decrypt traffic, lacks HTTP context | L4/L7 mode, where TLS terminates |

**HTTP 502/503/504 codes do not map identically across every LB/CDN/WAF.** Cloud/vendor error representation varies; verify which component emitted the status and read its logs.

### 17.2. Case A — Public HTTPS Healthy, Origin TLS Skips Validation

**Context:** public `api.example.test` has a valid cert; LB speaks HTTPS to backend. When a backend cert carries a wrong SAN, requests still succeed.

**Hypothesis:** LB turned on TLS B **without certificate verification** or with overly loose trust. This is a security flaw even without user-visible outages.

**Investigation:** audit `proxy_ssl_verify` or equivalent, internal CA bundle, expected backend name, and SNI. In an authorized lab, serve a mismatched cert from a test backend to confirm the LB **rejects** it. Never disrupt live production.

**Fix:** enable proper hostname/chain validation, deploy valid backend certs, and verify no plaintext fallback exists outside policy.

### 17.3. Case B — Half of Requests Return 502 After CA Rotation

**Context:** two backend nodes switched to a new CA; LB lacks the new trust bundle, or only one LB instance updated.

**Hypothesis:** TLS B verification fails on a subset of nodes/LBs, creating sporadic LB errors.

**Investigation:** group errors by `upstream address`, LB instance, timestamp, cert issuer, and target health. Probe each node from the LB's network namespace. Roll out trust bundles sequentially via canary with rollback ready.

### 17.4. Case C — Redirect from HTTPS Back to HTTP

**Context:** LB terminates TLS A and forwards HTTP to backend; app builds absolute URLs from `req.scheme=http`.

**Hypothesis:** app ignores external scheme or misreads forwarded proto.

**Investigation:** compare LB listener, LB-set headers, `trust proxy` configs, and URL builders. Enforce canonical public URLs, header normalization, and proper scheme detection. Never let apps trust raw `X-Forwarded-Proto` from Internet clients.

### 17.5. Case D — mTLS-Protected Backend Fails Health Checks

**Context:** backend requires LB's certificate; health checker sends TLS probes without a client certificate.

**Hypothesis:** health checker and data-plane TLS client use different identities/transports. Probes might also check the wrong name, path, or hit business auth.

**Investigation:** check probe config, trust CA, client identity, method/path, status, and backend logs. Provision an authorized probe cert or a tightly scoped dedicated health channel—never disable `ssl_verify_client` across the backend because probes fail.

### 17.6. Case E — CDN → LB Works, Direct Origin Access Still Open

**Context:** CDN/WAF enforces rate limits, yet a backend public IP keeps TCP/443 open.

**Risk:** untrusted actors can bypass edge policies if routing or service config allows it.

**Fix:** remove unnecessary public exposure, lock ingress to CDN/LB, add mTLS/service auth, maintain app authorization, and alert on direct-origin hits. Check IPv4 and IPv6, auxiliary/debug ports, and legacy LBs.

### 17.7. Case F — Browser Uses HTTP/3, Backend Supports Only gRPC HTTP/2

**Context:** edge accepts QUIC/HTTP3; internal app serves gRPC needing HTTP/2.

**Explanation:** edge must translate protocols. If the backend speaks HTTP/1.1 or lacks gRPC trailers/streaming support, RPCs fail despite healthy TLS A.

**Fix:** inspect edge ALPN, upstream HTTP version, gRPC proxy mode, timeouts, keepalives, and backend TLS. Never assume HTTPS GET `/` passing means gRPC streams work.

### 17.8. Case G — Audit Logs Show Client IP `127.0.0.1` for Internet Users

**Context:** client sends `X-Forwarded-For: 127.0.0.1`; app trusts the header and applies internal ACL/logging logic.

**Flaw:** proxy/app broke trust boundaries; client IP logs are forged, and rate limits or IP-based auth can be bypassed.

**Fix:** block direct access; overwrite/strip headers at edge; trust only defined proxy hops; use tokens/identities instead of IPs for sensitive rights; test `Forwarded` and equivalents too.

### 17.9. Case H — TLS 1.3 Handshake Succeeds Yet App Returns `403`

**Context:** browsers report zero cert errors, LB and backend TLS look fine, API returns `403`.

**Explanation:** likely authorization denial at WAF, identity gateway, app, or backend—not a TLS failure.

**Investigation:** correlate request ID, policy logs, and selective response headers to find which component returned 403, then inspect tokens, roles, tenants, and actions. Never “fix” this by weakening TLS or turning off mTLS.

## 18. Observing and Monitoring Multi-Hop TLS Quality

TLS observability must catch not only **service outages**, but also **services staying up while failing to verify properly**. An LB can return HTTP `200` while backend certificate verification is silently disabled.

### 18.1. Key Metrics

| Group | Example Measurements | Interpretation |
|---|---|---|
| **TLS A success/errors** | Client handshake success, cert errors, protocol mismatch | Group by SNI, LB node/zone, client TLS capabilities |
| **TLS B success/errors** | Backend handshake/verify failures, upstream TLS connect latency | Pinpoint failing backends, CAs, SNIs, mTLS, targets |
| **Protocol/cipher usage** | TLS 1.2/1.3, ALPN `h2`/`http/1.1`, QUIC adoption | Spot legacy clients and crypto policy bypasses |
| **Cert inventory/expiry** | Days to expiry for public/backend/client certs | Alert on live presented certs and stale nodes |
| **HTTP responses** | 4xx/5xx, 502/503/504 by upstream/route | Distinguish routing/app errors from TLS |
| **Performance** | Handshake latency, request duration, connection reuse, backend queues | Track TLS cost, resumption, saturation, timeouts |
| **Authorization/risk** | mTLS identity failures, unexpected direct-origin hits, header anomalies | Protect trust boundaries, not just success rates |
| **Deployment state** | TLS policy version, CA bundle version, config rollout hash | Spot drift across LB/backend instances |

### 18.2. Useful Log Fields

Conceptual record:

```json
{
  "request_id": "req-example-001",
  "timestamp": "2026-11-28T08:30:00Z",
  "edge_host": "api.example.test",
  "tls_front_version": "TLSv1.3",
  "tls_front_alpn": "h2",
  "upstream_id": "app-node-02",
  "upstream_tls_verify": "passed",
  "upstream_tls_peer_name": "app-backend.internal.example.test",
  "http_status": 200,
  "upstream_status": 200,
  "policy_version": "release-42"
}
```

**This is a lesson-created illustrative schema**, not built-in NGINX or cloud LB fields. Specifically, `upstream_tls_verify` must come from **real telemetry** or verified configuration/testing—never auto-fill `"passed"` simply because the HTTP request succeeded.

### 18.3. Multi-Hop Request Correlation

When CDN, WAF, LB, and app all log, maintain a securely managed **request/correlation ID**. Edges should mint fresh IDs or sanitize client-supplied ones—never trusting raw client ID headers for audit/security correlation.

```text
Client request
  → CDN log: request_id, edge decision, TLS info
  → WAF log: request_id, rule/action
  → LB log:  request_id, upstream, TLS B errors
  → App log: request_id, user identity, AuthZ decision
```

Synchronize clocks; proxies often emit UTC at differing precisions. Never equate NAT/CDN IPs with user identities. Logs must exclude **private keys, bearer tokens, cookies, passwords, full authorization headers, and sensitive bodies**.

### 18.4. Failure-Mode-Driven Alerts

- Public or backend certs nearing expiry; live served cert mismatches inventory.
- New handshake errors across an LB/backend group post-config/CA rotation.
- Backend config **disables hostname verification** or widens CA trust.
- Out-of-baseline TLS version/cipher suddenly active.
- Direct-origin traffic, unexpected port hits, or Internet traffic reaching backends directly.
- Rising HTTP 502/504 after toggling mTLS/HTTP2/QUIC.
- Significant header-spoofing anomalies or misattributed client IPs.
- RADIUS/PKI/Secrets/ACME failures blocking renewals and risking future outages.

Never track expiry alone: **misconfigurations returning HTTP 200** can be riskier than visible outages.

## 19. Threat Modeling TLS at LBs and Applications

### 19.1. Assets to Protect

| Asset | Example | Impact If Exposed / Altered |
|---|---|---|
| Public endpoint TLS private key | Key tied to `api.example.test` | Aids server impersonation under trust rules, widens incident scope |
| Internal CA / trust bundle | CA validating TLS B and mTLS clients | Allows trusting rogue services, undermines issuance control |
| LB mTLS client key | Proxy identity to backends | Backends may trust LB-impersonating connections |
| HTTP headers/metadata | Forwarded identity, origin scheme, tenant routing | Policy bypass, forged logs, broken URL/token generation |
| Application tokens/cookies | User sessions and privileges | Session hijacking, unauthorized actions |
| Service routing/health state | Backend targets, DNS, SNI routing | Steers requests to wrong systems or causes outages |
| Logs/tracing/metrics | Client identity, request metadata, security events | Data exposure or blind incident response |

### 19.2. Threats and Defenses

| Threat | Behavior / Risk | Defense |
|---|---|---|
| **Backend-hop MITM** | TLS A solid yet TLS B unverified | Re-encrypt with CA/hostname verification, mTLS, network rules |
| **Origin bypass** | Direct app access bypassing LB/WAF/rate limits | Private networking, firewalls, mTLS, app authorization |
| **Certificate/key compromise** | Private key stolen from files/CI/logs/secrets | HSM/KMS where supported, RBAC, rotation, audit, IR |
| **SNI/hostname mismatch** | LB picks wrong cert/backend/vhost | SAN verification, SNI routing tests, allowed hosts |
| **Client IP/identity spoofing** | App trusts client-sent `X-Forwarded-*` | Trusted proxy chains, strip/overwrite headers, strong identity |
| **TLS downgrade/weak legacy** | Out-of-policy protocols/ciphers permitted | TLS 1.2/1.3 baselines, crypto scanning, versioned policies |
| **0-RTT replay** | Re-executing side-effecting requests | Disable early data or anti-replay + replay-safe ops only |
| **HTTP request desync** | LB/app parser divergence | Patching, request normalization, framing-mismatch tests |
| **Handshake or app DoS** | Exhausting TLS/connection pools | Rate/concurrency caps, LB scaling, firewalls, capacity planning |
| **Expired/misissued cert** | Outages or broken peer authentication | PKI lifecycles, SAN/CA audits, renewal alerts |
| **Broken HSTS/redirects** | Downgrade, redirect loops, subdomain outages | Staged HSTS, canonical URLs, scheme-aware apps |
| **Unauthorized mTLS identity** | App/backend trusts overly broad CA | Dedicated CA/identity policies, SAN mapping, revocation |
| **IPv6/secondary-port bypass** | Backend exposed over unguarded routes | Inventory IPv4/IPv6 listeners, SGs/firewalls across all paths |

### 19.3. Top Priority Verification Points

When prioritizing by risk, verify first:

1. **Client TLS A** authenticates the public hostname using approved crypto policies.
2. **TLS B** genuinely encrypts and verifies right CA/SAN where backend TLS is required.
3. **Backends cannot be reached around the edge** via public IPs, private peering, or unguarded ports.
4. **Applications ignore client-sent forwarded headers/identities** and enforce authorization independently.
5. **Certificate/key rotation** executes cleanly without outages, backed by verifiable telemetry.

Performance, QUIC, compression, caching, and compatibility matter too—yet never compensate for missing peer identity or broken trust boundaries.

## 20. Production TLS Policy Changes: Rollout and Rollback

A small LB tweak can impact thousands of clients or dozens of backend instances. Rollout plans must account for management-plane lockout, legacy clients, and node/version drift.

### 20.1. Pre-Change

1. **Redraw traffic paths:** DNS → CDN/WAF → LB → backend, marking TLS hops and open interfaces/ports.
2. **Inventory certificates:** public/backend/client mTLS, SAN, issuer, private key storage, owner, expiry, trust bundles.
3. **Verify protocols:** TLS versions/ciphers, ALPN, HTTP/2/gRPC, HTTP/3/QUIC, and permitted legacy clients.
4. **Map trust boundaries:** TLS terminators, HTTP inspection points, authorized identity/forwarded-header senders.
5. **Capture baseline:** handshake rates, 4xx/5xx, latency, backend health, auth failures, traffic split.
6. **Impact analysis:** if backend certs fail validation, do all targets go unready? Are CA transitions/rollbacks staged?
7. **Prepare contingencies:** out-of-band management, HA targets, versioned configs, valid backup secrets, approvers.

### 20.2. During Rollout

1. Deploy policy to **staging/canary** mirroring production hostnames/certs.
2. Run **positive and negative tests**—confirm wrong SAN/CA fails at verification-mandated hops.
3. Roll out across LB/backend nodes sequentially, keeping vetted rollback paths ready.
4. Watch handshake failures, target health, backend mTLS, HTTP error rates, and latency against baseline.
5. Verify **no plaintext fallback** or mTLS bypass opens mid-transition.
6. If drift breaches thresholds, roll back, preserve evidence, and fix root cause before resuming.

### 20.3. Post-Deployment

- Inspect live presented certificates across **all** LBs/backends.
- Trace **client → LB → backend → app** with live requests and request IDs.
- Re-run negative tests: wrong SAN, untrusted CA, direct-origin, forged headers.
- Inspect TLS A and TLS B logs proving policy enforcement—not merely open listener ports.
- Finalize inventory, owners, rotation schedules, change tickets, and runbooks.

### 20.4. Trust-Aware Rollback Checklist

Rollback is never just “reinstall the old certificate.” If old keys leaked or an old CA lost trust, re-enabling them reopens vulnerabilities. Pick rollback actions fitting **real security posture**: deploy a verified replacement cert, route around healthy targets, or accept a controlled outage rather than restoring a dangerous trust policy.

## 21. Hands-On Lab: Two-Hop TLS Protection Across a Load Balancer

### 21.1. Lab Topology

```text
Test client
    |
    | TLS A: api.example.test
    v
LB/reverse proxy (NGINX)
    |
    | TLS B: app-backend.internal.example.test
    |
    +-------> App 1: 10.20.40.11:8443
    |
    +-------> App 2: 10.20.40.12:8443

Internal PKI issues backend certificates.
Firewall restricts LB → App on TCP/8443.
```

Prepare two certificate sets:

- **Edge certificate:** SAN `api.example.test`, signed by a CA trusted by the test client.
- **Backend certificates:** SAN `app-backend.internal.example.test`, signed by an internal CA trusted by the LB. Each backend holds its own private key. If TLS B uses mTLS, the LB also holds its own **client certificate**.

Use lab-only IPs and hostnames; **never advertise documentation ranges onto the live Internet**.

### 21.2. Test Cases with Expected Outcomes

| Test | Lab Change / Action | Expected Outcome |
|---|---|---|
| **T01 — Baseline** | Client calls public HTTPS; backend certs valid | TLS A & B succeed; HTTP response obeys permissions |
| **T02 — Wrong public SAN** | Test edge serves cert mismatching `api.example.test` | Client hostname verification rejects |
| **T03 — Wrong backend SAN** | Test backend serves cert mismatching backend identity | LB rejects TLS B to that target |
| **T04 — Untrusted backend CA** | Test backend uses CA absent from LB allowlist | LB rejects TLS B |
| **T05 — Missing LB client cert** | Test backend requires mTLS; LB sends no cert | Backend rejects TLS B per policy |
| **T06 — Direct-origin attempt** | Unauthorized client connects straight to backend | Firewall/policy denies; cannot bypass LB |
| **T07 — Header spoof** | Client forges `X-Forwarded-For`, `Forwarded`, `X-Forwarded-Proto` | Backend sees only trusted proxy metadata; zero privilege escalation |
| **T08 — Expired cert** | Present expired cert in lab | Receiving peer rejects handshake per validation policy |
| **T09 — Rotation** | Rotate backend CA/cert sequentially with canary | Zero unplanned trust loss; all nodes return valid results |
| **T10 — Wrong protocol** | Edge receives gRPC/H2 or HTTP/3 to unsupported backend | Classified as protocol mapping bug, not mistaken for TLS failure |
| **T11 — Connection drain** | Swap LB/backend nodes during long-lived connections | Streaming/gRPC recovers within SLO without unexpected data loss |
| **T12 — HSTS/redirect** | Client tries HTTP/HTTPS and rogue `Host` | Redirects to canonical HTTPS; zero loops or host poisoning |
| **T13 — Backend down** | Stop one app node in lab | Health/routing drains failing node; healthy nodes keep serving if designed |
| **T14 — False-success test** | Disable backend cert verify in lab to observe behavior | Config compliance/monitoring flags **misconfiguration**, never treated as healthy |

**T14 is vital:** requests still return HTTP 200 when security verification is turned off. Enforce **configuration compliance checks**, not just functional happy-path tests.

### 21.3. Verification Sequence

1. Configure **lab-local** DNS or hosts entries for `api.example.test` pointing to the LB.
2. Run `nginx -t` or LB config validation before applying changes.
3. Run `openssl s_client` and `curl` from client to edge; verify CA/SAN/SNI/TLS version.
4. Run `openssl s_client` from an authorized network to backends; verify private CA/SAN and mTLS if used.
5. Send API requests through LB; correlate LB and backend logs via request ID.
6. Run each negative test against an isolated lab backend/cert; never deliberately break production certs.
7. Test forged headers confirming edge overwrites or strips untrusted metadata.
8. Test direct-origin paths confirming denial across IPv4/IPv6 and secondary ports.
9. Monitor handshake metrics, errors, target health, latency, and policy versions.
10. Clean up lab state, retire test credentials per policy, and record pass/fail/inconclusive verdicts.

### 21.4. Report Template

```text
Test ID: TLS-LB-APP-03
Environment: isolated staging/lab
External hostname: api.example.test
LB endpoint: 198.51.100.10:443 (documentation)
Backend service identity: app-backend.internal.example.test
Backend CA: approved-internal-test-ca

Condition:
  Test backend presents a certificate with unexpected SAN.

Expected:
  LB refuses TLS B to that target.
  No plaintext fallback.
  Other healthy targets remain available according to policy.

Evidence:
  - LB policy and expected proxy_ssl_name/trust bundle
  - TLS B handshake/verification failure
  - Correlation ID and upstream target
  - App log/health state

Result: PASS / FAIL / INCONCLUSIVE
Reviewer: ...
Rollback: Restore valid test certificate/config.
```

If a product lacks telemetry proving the LB verified backend certs, record **INCONCLUSIVE** and add controlled tests instead of marking PASS simply because the public URL loads.

## 22. Review Questions and Guided Answers

### Q1. Client uses TLS 1.3 to the LB, and the LB sends HTTP to the app. Can this be called “end-to-end TLS”?

**Guided answer:** No, if taken to mean client-to-application along the entire path. TLS A ends at the LB and the backend hop is plaintext. Document exact TLS scope and internal-hop risks.

### Q2. LB uses `proxy_pass https://...` without verifying the backend certificate. Is it secure?

**Guided answer:** Incomplete. TLS encrypts data yet lacks backend CA/hostname authentication, risking connections to unintended peers. Enforce hostname/chain validation, SNI, and the right trust bundle.

### Q3. Why do `proxy_ssl_name` or upstream SNI matter?

**Guided answer:** Backends select certs/vhosts using SNI; LBs must match cert names to expected service identities. Dialing by IP while verifying the wrong hostname causes failures or breaks peer identity assurance.

### Q4. Does TLS passthrough let an LB's WAF read URL paths?

**Guided answer:** Not in pure L4 passthrough, since the LB never decrypts HTTP. It may observe limited metadata like unencrypted SNI, never matching L7 WAF HTTP inspection.

### Q5. Do frontend mTLS and backend mTLS authenticate the same entity?

**Guided answer:** Not by default. TLS A client certs prove the client to the LB; TLS B client certs prove the LB to the backend. Propagating user identity requires a trusted, verified propagation mechanism.

### Q6. How can `X-Forwarded-For` be abused to spoof identity?

**Guided answer:** It is a client-settable HTTP header. If apps trust un-overwritten/un-normalized inputs from edges, clients can inject fake IPs. Lock down trusted hops and base authorization on strong identity.

### Q7. LB terminates TLS and the app returns an infinite redirect loop. What should you check first?

**Guided answer:** External scheme/host and forwarded headers. The app likely sees plain HTTP from the backend hop and keeps redirecting to HTTPS, or ignores trusted proxy metadata.

### Q8. A cloud LB has an HTTPS listener and an HTTPS target group. What still needs verifying?

**Guided answer:** How the vendor actually implements backend cert checks, SNI, hostname/SAN validation, CA trust, health probes, origin firewalls, and direct access controls. Seeing “HTTPS” in config is not enough.

### Q9. Should HSTS `includeSubDomains` be enabled immediately on every domain?

**Guided answer:** No. It can break subdomains lacking HTTPS; inventory first, stage rollouts, ramp `max-age` carefully, and plan for rollback/preload constraints.

### Q10. Can a payment API turn on TLS 1.3 0-RTT for all requests?

**Guided answer:** No. Early data carries replay risk, especially on side effects. Consider only for verified idempotent/replay-safe paths backed by cluster-wide anti-replay policies.

### Q11. Why doesn't sharing one backend certificate SAN require sharing one private key?

**Guided answer:** PKI can issue distinct certificates carrying the same service identity SAN with unique private keys per node. That contains blast radius if one key leaks, though shared-SAN checks don't individually distinguish nodes.

### Q12. Public LB works, yet the backend has a public IP open to all Internet traffic. What is the bug?

**Guided answer:** Origin bypass: requests hit the app straight, skipping WAF/rate limits/header normalization. Enforce private routing, firewalls, mTLS where required, and app authorization.

### Q13. Does an HTTP `502` right after backend CA rotation prove certificate failure?

**Guided answer:** Not yet. Inspect upstream TLS error details, trust bundles, SAN/SNI, and target health; 502s can also reflect connection resets, routing, or HTTP framing bugs. Correlate by node and timestamp.

### Q14. App must verify users presented mTLS client certs at the LB. Is `X-Forwarded-Client-Cert` alone sufficient?

**Guided answer:** No. Trust metadata only when verified by the LB, stripped of client input, passed across a secured LB–app hop, and mapped cleanly to policy; consider signed assertions or passthrough if required.

### Q15. Why doesn't HTTP/3 at the edge guarantee HTTP/3 at the backend?

**Guided answer:** The LB can terminate QUIC/TLS and open HTTP/2 or HTTP/1.1 downstream. Check protocol mapping and compatibility, especially for gRPC/streaming.

### Q16. Are HTTP 200 responses and an unexpired public cert enough to measure TLS security?

**Guided answer:** No. Test negative wrong-cert cases, verify TLS B checks, private key security, origin bypass, header spoofing, crypto baselines, mTLS identities, monitoring, and app permissions.

## 23. LB and Application TLS Protection Checklist

- [ ] Architecture diagram covers all hops: client, CDN, WAF, LB, ingress, backend, service mesh, app, and downstream.
- [ ] Every hop clearly labeled **passthrough / termination / re-encryption**, showing plaintext locations and key owners.
- [ ] Public endpoints allow only approved TLS versions/cipher suites/ALPN; legacy SSL/TLS disabled.
- [ ] Client-facing certs match CA/chain/SAN/hostname and validity; TLS SNI/vhosts configured cleanly.
- [ ] DNS/route/VIP inventory covers both IPv4 and IPv6; never mistake a right IP for verified TLS identity.
- [ ] Where TLS B exists, LB **actively verifies** CA/chain/hostname/SAN/backend identity; proper SNI sent when needed.
- [ ] Backend certs and LB mTLS client certs issued under PKI/least privilege with rotation and revocation.
- [ ] No `skip verify`, `-k`, trust-any-cert, or HTTP fallbacks used to mask production errors.
- [ ] Under passthrough, team understands LB does not decrypt HTTP or run L7 WAF/path routing.
- [ ] Backends lack unintended public exposure; firewalls/security groups allow only LBs/proxies on required ports.
- [ ] Origin bypass audited across IPv4/IPv6, alternate ports, debug endpoints, old LBs, private peering, and cloud routes.
- [ ] If client mTLS ends at the LB, metadata propagates over trusted channels with client headers stripped/overwritten.
- [ ] `X-Forwarded-For`, `Forwarded`, `X-Forwarded-Proto`, `Host`, and PROXY protocol trusted strictly from controlled proxies.
- [ ] Canonical external URLs, HTTPS redirects, secure cookies, CSRF/origin checks, and app AuthN/AuthZ verified end-to-end.
- [ ] HSTS rolled out in phases; `includeSubDomains`/`preload` only after auditing every hostname.
- [ ] HTTP/2, gRPC, WebSockets, streaming, and HTTP/3/QUIC have fitting backend protocol mapping, timeouts, and health checks.
- [ ] 0-RTT active only with vetted anti-replay controls; side-effecting logic protected.
- [ ] TLS session/ticket keys, cert private keys, and internal CA secrets protected and rotated safely.
- [ ] Monitoring distinguishes TLS A, TLS B, HTTP app, backend health, cert expiry, handshake errors, and 5xx.
- [ ] Trusted request/correlation IDs in place; logs exclude private keys, credentials, bearer tokens, cookies, and unneeded secrets.
- [ ] Key configs tested with **positive and negative tests**: wrong SAN, untrusted CA, direct origin, forged headers.
- [ ] Cloud LBs/ingress/service meshes verified against **actual behavior**, never assumed from “HTTPS” or “mTLS enabled” labels.
- [ ] Changes follow plans with canary, HA, out-of-band management, rollback, impact analysis, and auditing.
- [ ] Never confuse TLS with WAFs, firewalls, IAM, or app controls; every layer preserves its distinct duties.

**Remember:** Protecting TLS at load balancers and applications means securing **every individual trust boundary**, not just toggling HTTPS at the front door. Under terminate-and-re-encrypt, enforce **sound TLS A for clients and verified TLS B for backends**, governing certs/keys, forwarded identity, origin reachability, and application authorization. Thorough verification tests both happy paths and **rejecting invalid certs, forged headers, and rogue routes**—because returning HTTP 200 does not prove a system is secure.
