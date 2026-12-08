# TLS Termination and Certificate Management on Load Balancers

When a user accesses `https://api.example.com`, the browser must verify server identity and establish a TLS session before sending HTTP requests. In an Alibaba Cloud architecture, the TLS termination point can be **Application Load Balancer (ALB)**, **Network Load Balancer (NLB)** with a TCPSSL listener, **Classic Load Balancer (CLB)** with an HTTPS listener, or the **ECS/ACK backend itself** when passing TLS straight through the load balancer. Where TLS terminates determines where certificates reside, who controls private keys, the protection level across network hops, and how incidents are diagnosed.

This lesson belongs to the **DNS and Load Balancing** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. The module teaches building and operating applications on Alibaba Cloud from accounts/RAM, VPC, ECS, OSS, and databases to containers, serverless, event integration, monitoring, and cost control. The running scenario is an API application on ECS or ACK serving `api.example.com` via ALB over HTTPS with two backends and a zero-downtime certificate rotation workflow.

## 1. Learning Objectives

After studying this lesson, learners can:

1. Interpret the **TLS handshake**, the relationship between DNS domain names, **SNI**, X.509 certificates, CA chains, and **HTTP Host**.
2. Compare **TLS termination**, **TLS passthrough**, and **TLS re-encryption** across Alibaba Cloud load balancers.
3. Choose the right product/listener: **ALB HTTPS**, **NLB TCPSSL**, or **CLB HTTPS**; understand backend protocol and instance-type constraints.
4. Prepare, issue, or upload certificates to **Certificate Management Service**, bind default and additional listener certificates, and verify TLS security policies.
5. Deploy HTTPS from client to load balancer, enable HTTPS to backends when needed, and safeguard forwarded request metadata.
6. Design **certificate rotation, expiration monitoring, rollback, and zero-downtime testing**; distinguish renewing a service subscription from issuing/deploying a new certificate.
7. Use `openssl`, `curl`, Log Service, and CloudMonitor to diagnose hostname, chain, TLS protocol, handshake, 502, and backend health check errors.
8. Build checklists for least privilege, private key access control, logging, and deployment cost assessment.

## 2. What Does TLS Protect?

**Transport Layer Security (TLS)** protects data in transit over a network connection. When a client connects over HTTPS, the main steps are:

1. The client sends **ClientHello**, advertising supported TLS versions/ciphers and the target hostname via **SNI** (if supported by the client).
2. The TLS termination endpoint selects a protocol/cipher allowed by the **TLS security policy**, then presents the **server certificate** and proof of private key possession.
3. The client verifies the **trust chain**, validity dates, domain names in Subject Alternative Name (**SAN**), and related validation checks.
4. Both sides complete key exchange, derive session keys, and exchange encrypted HTTP over the TLS connection.

In one-way TLS, **the client authenticates the server**. With **mutual TLS (mTLS)**, the server also requires the client to present a **client certificate** signed by a trusted CA. mTLS is a transport-layer identity control; the application still needs to enforce user/API authorization.

**TLS termination** is the point where TLS ciphertext from the client is decrypted into plain HTTP requests or raw TCP within the product. It enables the load balancer to inspect host/path/headers, apply forwarding rules, and distribute across backends; at the same time, it creates a new **trust boundary** between the load balancer and backends.

### Certificates, Keys, and Hostnames

| Component | Role | Critical check |
|---|---|---|
| **Server certificate** | Proves service domain/identity | SAN includes accessed hostname; not expired |
| **Private key** | Proves load balancer owns the matching key | Stored securely in certificate service; never committed to Git |
| **Certificate chain** | Links server cert via intermediate CAs to client trust anchor | Complete chain, CA trusted by clients |
| **SNI** | Hostname sent by client in TLS ClientHello | Selects right certificate on multi-domain listeners |
| **HTTP Host / :authority** | Host of HTTP request after TLS handshake | Used for Layer 7 routing; may differ from SNI if client sends mismatched values |
| **TLS security policy** | List of TLS versions/ciphers accepted by listener | Disable weak protocols unless strictly required |

**Note:** creating a DNS record does **not** create an SSL certificate. DNS directs clients to the load balancer; the certificate proves the hostname the client intends to reach. Both must align, yet they are independent systems.

## 3. Three Ways to Place TLS Termination

~~~mermaid
flowchart TB
  subgraph T1["A. Termination at load balancer"]
    C1["HTTPS Client"] -->|TLS| LB1["ALB: decrypts TLS"]
    LB1 -->|HTTP| B1["ECS / ACK backend"]
  end
  subgraph T2["B. Two-hop Re-encryption"]
    C2["HTTPS Client"] -->|TLS session 1| LB2["ALB: terminates TLS"]
    LB2 -->|TLS session 2| B2["HTTPS backend"]
  end
  subgraph T3["C. Passthrough"]
    C3["HTTPS Client"] -->|TCP carrying TLS| LB3["NLB/CLB TCP listener"]
    LB3 -->|TCP carrying TLS| B3["Backend: terminates TLS"]
  end
~~~

| Model | Where public domain private key lives | LB → backend hop | When to use | Trade-offs |
|---|---|---|---|---|
| **TLS termination** | Load balancer | Plaintext HTTP/TCP | Layer 7 apps needing host/path rules, simpler ops inside controlled networks | Encryption ends at LB; path behind LB needs separate network protection |
| **TLS re-encryption** | LB and backend have separate certs | Second HTTPS/TLS session | Sensitive data requiring encryption to backends | Backends must speak HTTPS; extra cert management/validation |
| **TLS passthrough** | Backends (LB never decrypts) | Original TLS carried over TCP | End-to-end TLS directly at backends, specialized apps/protocols | L4 cannot read HTTP Host/path; certs distributed across backends |

**Do not confuse re-encryption with passthrough.** In re-encryption, **client ↔ ALB** and **ALB ↔ backend** are **two separate TLS sessions**; ALB can inspect and modify HTTP requests per configured rules. In passthrough, a TCP listener simply forwards encrypted byte streams to backends without seeing URLs/paths.

### Examples for Picking a Model

An e-commerce website routing `/api/*` to backend A and `/admin/*` to backend B should use **ALB HTTPS** because Layer 7 routing is needed. When security policies mandate internal encryption, configure backend server groups as **HTTPS** if supported by the edition and server group.

A non-HTTP TCP system needing centralized TLS offload can use **NLB TCPSSL**; NLB terminates TLS and forwards **unencrypted TCP** to TCP backends. If private keys must stay solely on backends, consider an **NLB TCP passthrough listener** and configure TLS on each backend.

## 4. Choosing ALB, NLB, or CLB

Alibaba Cloud offers several Server Load Balancer products. TLS features depend on **product, listener protocol, edition, and region**.

| Product & listener | TLS termination point | Routing & backends | Notes |
|---|---|---|---|
| **ALB HTTPS** | ALB decrypts client HTTPS | Layer 7: host/path/header, HTTP backends; optional **HTTPS backends** on supported editions | Suited for web/APIs, default/additional certs, SNI, TLS policies |
| **ALB QUIC** | ALB with QUIC/TLS per feature support | Layer 7, backend protocols per QUIC listener limits | mTLS and backend options may differ from HTTPS |
| **NLB TCPSSL** | NLB offloads TLS for TCP | Layer 4, typically forwards plain TCP to TCP server group | Cannot route by HTTP paths |
| **NLB TCP** | Does not terminate TLS if client sends TLS | Forwards TCP bytes to backends; backends handle TLS | Good for passthrough; no Layer 7 SNI routing |
| **CLB HTTPS** | CLB terminates client TLS | HTTP/HTTPS load balancing per CLB features | SNI via additional domain names; verify backend limits |
| **CLB TCP** | Does not terminate TLS | Forwards TCP to backends | Usable for passthrough when backends serve HTTPS |

**Important edition detail:** per 2026 ALB documentation, **Basic ALB does not support the HTTPS backend protocol**, while other editions do. Checking edition and server group support is mandatory before choosing end-to-end HTTPS. Per NLB docs, **TCPSSL** listeners perform SSL offloading and backend server groups must use TCP.

Never assume a listener labeled "HTTPS" encrypts the entire **client → backend** path automatically. Verify both **frontend protocol** and **backend protocol**.

## 5. From DNS to HTTPS Listener

Suppose we own lab domain `example.com` and want to serve `api.example.com`:

~~~mermaid
sequenceDiagram
  participant User as Browser
  participant DNS as DNS resolver
  participant ALB as ALB HTTPS listener :443
  participant APP as ECS/ACK backend :8080
  User->>DNS: Query api.example.com
  DNS-->>User: ALB DNS name / target address
  User->>ALB: TLS ClientHello (SNI=api.example.com)
  ALB-->>User: Certificate with SAN=api.example.com
  User->>ALB: GET /orders (Host=api.example.com)
  ALB->>APP: HTTP GET /orders per forwarding rule
  APP-->>ALB: HTTP 200 + JSON
  ALB-->>User: HTTPS 200 + JSON
~~~

**Resources to prepare:**

- Legally managed domain and DNS zone; record pointed to the **ALB DNS name** using record types per Alibaba Cloud DNS or your DNS provider's guidelines.
- Internet-facing ALB (for external access), right region/VPC, required zones, and matching security groups/network ACLs.
- An **HTTPS listener** on port 443 with a matching server certificate and TLS policy.
- A **server group** with ECS/ACK backends, matching HTTP/HTTPS port, passing health checks.
- Operator RAM permissions to manage ALB/certificates/DNS, while backend workloads need no permission to manage listener private keys.

**DNS records and HTTP/TLS are separate:** `api.example.com` resolves to the LB endpoint; upon connecting, the client must still send matching SNI/Host. Thus a correct DNS record with a mismatched hostname certificate still triggers TLS warnings. Conversely, a valid certificate without DNS pointing to ALB prevents users from reaching the right listener.

### CNAME and TTL

For ALB, typically create a CNAME pointing to the **ALB-provided DNS name**, or use a compatible alias/record supported by your DNS product. **Never hardcode an ALB IP into application config files** if the product does not guarantee static IPs. During cutover, lower TTL in advance per DNS policy, then raise it back once stable.

**TTL does not guarantee all clients update immediately** because resolver/OS caches and ISP policies vary. To test a new ALB prior to public DNS cutover, use `curl --resolve` to target an IP while keeping hostname/SNI intact.

## 6. Certificate Management Service: Where Certificates Live

Alibaba Cloud **Certificate Management Service (CMS)** provides workflows to purchase, request, upload external certificates, and deploy them to cloud products. ALB/NLB listeners select certificates **managed in Certificate Management Service**; the listener references the certificate while CMS manages its lifecycle.

### 6.1. Certificate Preparation Steps

1. Confirm domain ownership for `api.example.com` or wildcard `*.example.com`. Verify every hostname needing protection, including root domains or subdomains.
2. Select certificate type and CA matching organizational rules (DV/OV/EV, RSA/ECC, commercial or uploaded), subject to product/edition support.
3. Request issuance in Certificate Management Service and complete **domain control validation** via DNS/HTTP as instructed by the CA.
4. Wait for **Issued** status; verify expiration, **Subject Alternative Name** (SAN), issuer, certificate chain, and deployment targets.
5. For certificates from external CAs, upload **certificate, private key, and intermediate chain** in the exact required format.
6. Record owner, scheduled rotation date, alert timelines, and where the certificate ID is bound.

**Never commit private keys to source repositories or share them over chat.** When uploading external certificates, use only organization-approved channels and grant CMS permissions carefully.

### 6.2. Wildcards, SANs, and Multi-Domain Cases

| Certificate | Covered domains | Notes |
|---|---|---|
| `api.example.com` | Only `api.example.com` | Does not cover `www.example.com` |
| `*.example.com` | One level below `example.com`, e.g. `api.example.com` | Usually does **not** cover apex `example.com` or `v2.api.example.com` |
| SAN: `api.example.com`, `admin.example.com` | Both hostnames in SAN | Convenient for one listener; manage private key access carefully |
| `example.com` | Root domain | Does not automatically cover subdomains |

Wildcards and SANs must comply with CA policies; never assume a matching CN alone suffices if SAN is wrong. Modern clients validate hostnames strictly against SAN.

### 6.3. Public and Private CA Certificates

Standard Internet clients trust certificates issued by **publicly trusted CAs**. Internal backends or mTLS may use a **private CA**, provided every client validating that endpoint is configured to trust that CA.

A **server certificate** authenticates the load balancer to clients. A **CA certificate** attached to an mTLS listener verifies client certificates. Never attach a root CA as a server certificate or expect a client certificate to act as a server certificate.

## 7. Configuring an ALB HTTPS Listener: Step by Step

**Lab scenario:** public ALB, domain `api.example.com`, two ECS backends serving HTTP `:8080`, health check at `/health`. If using ACK, an ALB ingress controller can manage resources, though certificate/listener behavior still requires live verification.

### Step 1 — Create/Verify Server Group

In **ALB → Server Groups**, choose the backend VPC, create a server group with backend protocol **HTTP**, choose a scheduling algorithm, and register backend IPs/instances on port `8080`. Ensure:

- ALB has valid network paths and policies to reach backends.
- Backend security groups allow ALB traffic per deployment docs; never open backends directly to the Internet to work around health check failures.
- Health checks use HTTP GET or HEAD on `/health`, accepting `2xx` or `3xx` per configuration.
- Backends speak the exact protocol configured on the server group.

### Step 2 — Create HTTPS Listener

In **ALB → Instances → select instance → Listeners → Create Listener**:

1. Choose **HTTPS**, port `443`.
2. Choose the **server certificate** issued/uploaded in Certificate Management Service with SAN covering `api.example.com`.
3. Select an organization-approved **TLS security policy**. For modern clients, prefer TLS 1.2/1.3 per compatibility requirements; avoid keeping TLS 1.0/1.1 without an approved business exception.
4. If **mTLS** is needed, enable it where supported by the HTTPS listener edition, select the right CA certificate, and verify client certificates.
5. Link the HTTP `:8080` server group; review forwarding rules and health checks.
6. Confirm creation, wait for active status, and verify DNS and external connections.

**Certificate changes may experience a brief propagation delay.** During production rotations, test multiple fresh connections after the listener updates, watch handshake failure metrics, and avoid relying on a single cached browser session.

### Step 3 — Add HTTP Listener and Redirect

Create an **HTTP port 80 listener** and add a **redirect rule to HTTPS listener 443** if all content requires HTTPS. A redirect is a **3xx HTTP response** telling clients to reconnect over HTTPS; it **does not encrypt the initial HTTP request**. Once tested, consider **HSTS** per web policy, accounting for subdomains and rollback impact.

Avoid redirect loops, especially when backend apps attempt their own HTTP→HTTPS redirects without reading the scheme header passed by ALB.

### Step 4 — Verify HTTPS and Backends

Test:

~~~bash
# Inspect TLS/HTTP; -I fetches headers only to avoid printing sensitive bodies.
curl -Iv https://api.example.com/health

# Send a timed GET request and print status code.
curl --connect-timeout 5 --max-time 15 -sS \
  -o /dev/null -w '%{http_code}\n' \
  https://api.example.com/health

# Check HTTP -> HTTPS redirect
curl -I http://api.example.com/health
~~~

Note that `-I` sends `HEAD`, so the backend/health endpoint must support `HEAD` or reply cleanly. For GET-only endpoints, use the second `curl` command.

**Expected outcome:** client validates certificate and hostname, requests traverse listener 443, backends serve cleanly, health checks stay Healthy. The HTTP listener redirects to HTTPS, and backends expose no unnecessary public IPs/ports.

## 8. Multi-Domain HTTPS: Default Certificates, SNI, and Forwarding Rules

One ALB can simultaneously serve:

- `api.example.com` → API service.
- `admin.example.com` → Admin service.
- `www.example.com` → Frontend service.

**SNI** informs ALB which **certificate** to select during the TLS handshake before any HTTP request is sent. Afterward, **HTTP Host/routing rules** pick the backend server group. These two mechanisms differ in timing and responsibility.

Logical configuration example:

| Hostname | Certificate with matching SAN | Forwarding rule | Backend |
|---|---|---|---|
| `api.example.com` | `cert-api` | Host = API, path = `/api/*` if needed | API server group |
| `admin.example.com` | `cert-admin` | Host = admin | Admin server group |
| `www.example.com` | `cert-www` | Host = www | Web server group |

### 8.1. Default Certificate and Additional Certificates

- An HTTPS listener has one **default server certificate**.
- **Additional certificates** can be attached for extra hostnames.
- When a client sends SNI matching a certificate, ALB selects per product matching logic; **exact hostname matches** take precedence over wildcards under matching rules.
- If no certificate matches or the client omits SNI, ALB may fall back to the **default certificate**, causing **hostname mismatch** errors.

In ALB, manage certificates via **Listener → Manage Certificates** or APIs such as `AssociateAdditionalCertificatesWithListener`, `DissociateAdditionalCertificatesFromListener`, and `ListListenerCertificates`. **Never remove a hostname's certificate while DNS still routes traffic to that listener**, as new connections may drop back to the default cert and fail domain validation.

### 8.2. SNI Is Not HTTP Host

A common misconception is: "I added a Host rule so the certificate will automatically work." Browsers validate certificates **before** sending HTTP Host. If the cert mismatches, requests fail during TLS handshake before forwarding rules ever execute.

Against the same ALB IP, you can run `openssl s_client -servername api.example.com` to verify the API certificate, then repeat with `admin.example.com` to confirm SNI mapping.

## 9. TLS Security Policies, Protocol Versions, and Ciphers

A **TLS policy** defines which TLS versions and cipher suites a listener negotiates with clients. It is a **security baseline and compatibility boundary**, not merely a performance toggle.

### 9.1. Choosing a Policy Based on Evidence

| Goal | Recommended practice |
|---|---|
| Modern clients | Enable TLS 1.2/1.3 per edition/listener support |
| Modern certificate algorithms | Use RSA/ECDSA per CA, clients, and ALB cert selection capabilities |
| Avoid weak ciphers | Audit listener policies and drop weak ciphers/protocols when feasible |
| Environments with legacy clients | Inventory real clients before tightening policies; plan client upgrades |
| Compliance environments | Map against internal/customer standards; pick predefined or custom policies if supported by edition |

For example, tightening from a policy accepting TLS 1.0/1.1 to TLS 1.2+ only can cause very old clients to fail handshakes even when the certificate is valid. Test with **representative client types**, not just one Chrome version.

**Edition affects features:** 2026 ALB docs state that ALB Extensible Edition has limits on custom TLS policies; check which policies are actually selectable rather than assuming identical custom policy support across all editions.

### 9.2. TLS Handshake Errors vs. HTTP Errors

- **Handshake failure:** Client and listener fail to agree on version/cipher, hostname/cert chain fails, or mTLS client cert is missing; typically **produces no HTTP status code**.
- **HTTP 404/403:** TLS succeeded enough to carry HTTP; inspect routing, WAF, app authorization, and rules.
- **HTTP 502:** ALB failed to communicate cleanly with the backend or received invalid replies; if the server group uses HTTPS while backends speak HTTP, ALB hits a **backend-hop TLS handshake failure**.
- **HTTP 504:** Timeout on upstream/response; check backend health, routes, protocols, and timeouts.

To diagnose accurately, isolate whether the fault sits on **client ↔ ALB** or **ALB ↔ backend**.

## 10. End-to-End HTTPS: Re-Encrypting to ECS/ACK

For applications handling sensitive data, configure **ALB HTTPS listener → HTTPS backend server group** on supported editions. Backend ECS/Pods must serve HTTPS on their target port with their own certificates and private keys managed per organizational standards.

~~~mermaid
flowchart LR
  C["Client"] -->|"TLS A: cert api.example.com"| LB["ALB HTTPS listener :443"]
  LB -->|"TLS B: backend HTTPS"| BE["ECS / ACK :8443"]
  LB --> HC["HTTPS or TCP Health check"]
~~~

### 10.1. Preparing an HTTPS Server Group

1. Backends genuinely listen for HTTPS on port `8443` or `443` and complete TLS handshakes.
2. Create an **ALB Server Group**, selecting **Backend Protocol: HTTPS**; confirm edition support.
3. Attach ECS/backend IPs using the TLS port.
4. Configure matching health checks, e.g., HTTPS GET `/health` if supported by edition; otherwise pick an allowed check type while noting its coverage limits.
5. Bind the server group to the ALB HTTPS listener and test both hops.

**Never assume ALB validates backend certificates exactly like a web browser.** "Encrypting the wire" and "verifying backend identity" are separate requirements; inspect exact certificate validation, SNI, CA trust, and hostname checks in your ALB edition docs. When policy requires mutual authentication or app-level backend verification, add platform-appropriate controls.

### 10.2. Handling Original Client Headers

When backends receive HTTP/HTTPS requests through ALB, they may need original scheme/IP/host details for callback URLs, cookies, and redirects. Common headers:

- `X-Forwarded-For` or equivalent client IP header.
- `X-Forwarded-Proto` (client-facing HTTPS).
- `Host` or `X-Forwarded-Host` depending on routing.
- Tracing/request ID headers if configured.

Backends **must trust forwarded headers only from trusted proxies**, as clients can spoof headers if direct backend access is left open. Configure trusted proxies properly in Spring Boot, Nginx, Envoy, etc.

For session cookies, verify `Secure`, `HttpOnly`, and `SameSite` flags. Never strip `Secure` just because backends see HTTP behind an ALB termination setup.

### 10.3. Health Checks Are an Independent Channel

Health checks are separate from user HTTP requests and can use **HTTP, HTTPS, or TCP** depending on server group/edition. Wrong paths, methods, or Host headers can leave an app healthy for users yet marked unhealthy by ALB. ALB documents **fail-open behavior when all backends are unhealthy**; test actual traffic forwarding rather than assuming all requests get blocked.

Configure only status codes representing genuine readiness; never whitelist `4xx`/`5xx` as healthy just to silence alerts.

## 11. NLB TCPSSL and TLS Passthrough

### 11.1. NLB TCPSSL Offloading

An **NLB TCPSSL listener** accepts TLS-encrypted TCP connections, completes TLS handshake and decryption, and forwards **plain TCP** to a **TCP server group**. Useful for TCP/TLS applications that do not need HTTP Host/path routing.

Logical steps:

1. Create an NLB in the right VPC/region and a TCP server group targeting backends.
2. Create a **TCPSSL** listener on the desired port.
3. Select a server certificate from Certificate Management Service.
4. Choose a TLS security policy; attach a CA certificate if enabling mTLS where supported.
5. Link the listener to the TCP server group, configure health checks, and test the real protocol.

**Backends behind TCPSSL receive unencrypted traffic from NLB** under offloading. Never attach TCPSSL to a backend that speaks TLS only on that port expecting encrypted delivery; both sides must match protocols.

### 11.2. When TLS Must Reach Backends Intact

If backends must directly hold certificates/private keys, use an **NLB TCP listener** and let backends terminate TLS (passthrough), subject to protocol and architecture. In that mode NLB does not offload TLS and cannot enforce listener-level TLS policies/certificates like TCPSSL.

### 11.3. CLB HTTPS and Its Limits

CLB offers **HTTPS listeners** with server certificates and additional domain management for SNI, with feature differences across generations and listener types. When **end-to-end HTTPS** is needed, CLB docs advise evaluating **ALB HTTPS + HTTPS backends**, or using a **CLB TCP listener** so backends terminate TLS themselves.

Before expanding legacy CLB deployments, assess host/path routing, mTLS, logging, quotas, and ALB migration options; never copy ALB config parameters blindly onto CLB because their APIs differ.

## 12. Mutual TLS (mTLS) for Trusted Clients

mTLS suits **B2B APIs, partner integrations, and internal services** requiring strong client identity verification at the listener. Flow:

1. ALB/NLB sends its **server certificate** to the client.
2. The listener requests a **client certificate**.
3. The client proves private key ownership and presents a certificate signed by a CA trusted by the listener.
4. The listener validates CA chain, expiration, and verification policies; failures reject the handshake.
5. After mTLS succeeds, the app still checks business-level authorization.

Per 2026 docs, **ALB mTLS** applies to **HTTPS listeners** on supported editions such as Standard/WAF-enabled; QUIC listeners do not support mTLS per current docs. **NLB TCPSSL** also offers mTLS via CA certificates per listener config.

Example client test using authorized lab certs/keys:

~~~bash
curl --cert ./client-cert.pem \
     --key ./client-key.pem \
     --cacert ./trusted-server-ca.pem \
     -I https://api.example.com/health
~~~

**Never commit `client-key.pem` to Git** or share private key files casually. With private CAs, clients must trust the server's CA, and listeners must trust the CA signing client certs. mTLS does not replace application RBAC, OAuth tokens, rate limiting, or auditing.

## 13. Certificate Rotation Before Expiration

Certificates expire and can be replaced, revoked, or compromised. Treat **certificate rotation** as scheduled routine operations rather than waiting for browser warnings.

### 13.1. Distinguishing Three Operations

| Action | Outcome | What is **not yet** guaranteed |
|---|---|---|
| **Renewing subscription/plan** | Extends commercial certificate entitlement per policy | Does not extend `NotAfter` on the already-issued cert |
| **Issuing/requesting a new cert** | CA issues a new certificate with fresh dates | Listener might not yet serve the new cert |
| **Deploying/replacing on listener** | ALB/NLB/CLB references the new certificate | Must test from clients across all hostnames, regions, and live listeners |

Certificate Management Service V2.0 (2026) docs distinguish subscription **auto-renewal** from **certificate hosting/auto-management**. Hosting can auto-request and auto-deploy renewed certificates when criteria are met; **uploaded third-party certificates** do not receive identical automatic lifecycle management as commercial certificates.

### 13.2. Safe Manual Rotation Workflow

1. Inventory all domains, listeners, certificate IDs, accounts/regions, and expiration dates.
2. Request/obtain the new certificate **ahead** of expiration; verify SANs, intermediate chain, algorithm, and Issued status.
3. Bind the new certificate to the ALB listener via **replace default** or additional certificate updates as appropriate; retain the old valid cert during transition where supported.
4. Test new handshakes from multiple clients/regions with exact hostname/SNI; verify fingerprint, `NotAfter`, protocol/cipher, and HTTP paths.
5. Watch TLS handshake failures, request errors, backend health, and low-traffic hostnames.
6. Remove the old certificate only after confirming no dependencies remain; update inventory, new expiry dates, and review schedules.

**NLB differs from ALB in certain update behaviors.** Per 2026 NLB docs, replacing the default TCPSSL certificate can impact some new connections briefly while leaving existing connections unaffected. For sensitive systems, execute off-peak and verify immediately afterward.

### 13.3. Automation Does Not Remove the Need for Monitoring

Even with hosting and auto-deployment enabled, keep monitoring:

- Alerts for upcoming expiration and failed domain validations.
- Deployment task status, RAM permissions, and verifying the new cert is bound to the exact listener.
- Verifying the certificate **visible to external Internet clients**, since CMS may show Issued while a listener/DNS still serves another cert.
- A rollback plan if the new cert has wrong SANs, broken chain, incompatible algorithm, or client compatibility failures.

**Scheduling example:** trigger reminders at 30/14/7 days before expiry per organizational policy; tune thresholds to CA issuance times and service criticality.

## 14. Testing TLS from the Client Side

### 14.1. Verify DNS Before Inspecting Certificates

~~~bash
# Domain must point to the right environment's ALB
nslookup api.example.com

# Inspect full client TLS handshake and HTTP response
curl -Iv https://api.example.com/health
~~~

If DNS points to the wrong ALB or region, a valid certificate on the console listener will not prevent clients from hitting a different endpoint.

### 14.2. Using `openssl` to Inspect the Served Certificate

~~~bash
# SNI determines certificate selection on multi-domain listeners
openssl s_client \
  -connect api.example.com:443 \
  -servername api.example.com \
  -showcerts < /dev/null

# Extract key fields from leaf certificate
openssl s_client -connect api.example.com:443 \
  -servername api.example.com < /dev/null 2>/dev/null \
  | openssl x509 -noout -subject -issuer -dates -ext subjectAltName
~~~

Output should confirm **subject/SAN**, **issuer**, `NotBefore/NotAfter`, and any chain warnings. Pass the real hostname in `-servername`; omitting SNI causes ALB to return the listener's default cert instead of the target domain's cert.

**Tool caveat:** `openssl s_client` still prints handshake details even when the trust chain fails verification. Always inspect **Verify return code** and client trust results; never declare TLS "safe" merely because `s_client` printed a certificate.

### 14.3. Testing a New Listener Before DNS Cutover

Given a valid lab ALB public IP, force `curl` to connect to that IP while **preserving Host and SNI**:

~~~bash
# Replace 203.0.113.10 with the real public IP of your lab endpoint.
curl --resolve api.example.com:443:203.0.113.10 \
  -Iv https://api.example.com/health
~~~

`203.0.113.10` is a documentation IP. **Never use it on real networks.** Because ALB spans multiple IPs/AZs, test supported entry points rather than pinning a single IP long-term.

### 14.4. Testing TLS Versions When Tightening Policies

~~~bash
# Verify whether client negotiates TLS 1.2
openssl s_client -tls1_2 \
  -connect api.example.com:443 \
  -servername api.example.com < /dev/null

# If local OpenSSL supports TLS 1.3
openssl s_client -tls1_3 \
  -connect api.example.com:443 \
  -servername api.example.com < /dev/null
~~~

In production, avoid hammering listeners with high-frequency test loops across clients. These checks are **read-only** against service configuration and require no listener edit permissions.

## 15. Observing TLS, HTTP, and Backend Errors in ALB

**ALB access logs** ship to **Simple Log Service (SLS)** to query status codes, paths, latency, IPs, and TLS fields like `ssl_protocol`, `ssl_cipher`, `upstream_addr`, and `upstream_status`. **CloudMonitor** exposes connection, request, and **listener TLS handshake failure** metrics.

**Visibility limit:** ALB access logs mainly capture HTTP/HTTPS requests that progressed far enough to be processed; **TLS handshake failures occurring before HTTP typically leave no access log entry**. Investigate those using metrics, client TLS diagnostics, and network tools.

### Symptom → Evidence Source Table

| Symptom | Suspected layer | Where to inspect |
|---|---|---|
| Browser reports `NET::ERR_CERT_COMMON_NAME_INVALID` | SAN/hostname mismatch, wrong SNI/default cert | DNS, `openssl s_client -servername`, listener certificates |
| Browser reports certificate expired | `NotAfter` passed | Certificate Management Service, served cert, hosting/deploy tasks |
| TLS handshake failure with no HTTP status | TLS policy, version/cipher, chain, or mTLS client cert | Listener metrics, `curl -v`, `openssl`, CMS, mTLS CA |
| Client HTTPS succeeds yet backend gives 502 | Wrong server group protocol/port, health check, backend TLS | ALB server group, backend logs, metrics, routes/SG |
| HTTP↔HTTPS redirect loop | Proxy scheme not passed/parsed, competing redirect rules | ALB forwarding rules, forwarded headers, app reverse-proxy config |
| One hostname works, another gets wrong cert | Additional cert/SNI mapping error | Listener certificate list, SANs, test each `-servername` |
| `/health` unhealthy | Health check path/method/Host/protocol issue | ALB Health Check logs/status, backend endpoint |
| API 403 after TLS | Rules/WAF/RAM/app authorization | Access logs, WAF logs, app audit, request ID |
| 504 / rising latency | Backend or network | Upstream latency, CloudMonitor, ECS VPC Flow Logs, app tracing |

### Reference SLS Queries

In an ALB access log Logstore, search HTTP 502s:

~~~sql
status:502
~~~

Summarize TLS versions **from requests recorded in access logs** (assuming `ssl_protocol` is indexed):

~~~sql
*
| SELECT ssl_protocol, count(*) AS requests
  FROM log
  GROUP BY ssl_protocol
  ORDER BY requests DESC
~~~

If `ssl_protocol` is missing, verify Logstore indexes and record schema. **Never use access logs to count all failed handshakes**, because handshakes failing before HTTP produce no request log.

### Isolating the Two Connection Hops

On 502 errors, probe the backend directly **from an authorized lab network** using its exact protocol:

~~~bash
# HTTP backend under TLS termination design
curl --connect-timeout 3 --max-time 10 -I http://10.60.1.20:8080/health

# If server group uses HTTPS, probe the TLS port
curl --connect-timeout 3 --max-time 10 -Iv https://10.60.1.20:8443/health
~~~

For HTTPS backends with hostname-bound certificates, test with DNS/`--resolve` and the proper CA to separate hostname mismatches from network faults. Never treat flags that disable certificate validation as proof a production backend is secure.

## 16. Security and Access Control for Certificates

### 16.1. Private Keys Are Service-Level Secrets

If an attacker steals the private key of an active certificate, they can impersonate your endpoint under suitable network conditions. Therefore:

- Grant purchase/upload/deploy/delete certificate permissions strictly to responsible operators.
- Protect private keys inside CMS secret vaults/import flows; never paste keys into repos, ConfigMaps, tickets, screenshots, CI logs, or app logs.
- Purge temporary local key files after safe import per policy, avoiding unmanaged copies.
- If private key compromise is suspected, rotate to a **new key and new certificate**, evaluate revoking the old certificate, and audit logs.
- Separate operator **certificate/listener administration** from ECS/ACK **application runtime** permissions; HTTP backends behind ALB never need the listener's public private key.

### 16.2. RAM and Auditing

Use **RAM roles** for automation where feasible, scoped to exact services and resources; enforce **least privilege** on certificates and listeners. Audit changes via **ActionTrail** and review deployment schedules. Ensure one workload's identity cannot overwrite another domain's certificate.

In multi-account setups, explicitly clarify which account owns certificates, which manages ALB, and which supported sharing/deployment mechanism bridges them. **Never assume a certificate in Account A automatically appears in Account B's Console**; configure cross-account sharing/permissions per CMS capabilities.

### 16.3. Defense in Depth

- **HTTPS everywhere:** redirect HTTP to HTTPS; enable HSTS after testing all covered domains/subdomains.
- **mTLS** for B2B clients or internal APIs requiring machine-level identity checks.
- **WAF** on web apps for Layer 7 attack protection where supported by edition/product.
- **Security groups** permitting ALB → backend only per deployment docs; avoid exposing unnecessary public backend ingress.
- **Modern TLS policies** with ongoing audits of ciphers, cert expiry, and mTLS CA rotations.
- **Access visibility:** TLS handshake metrics, access logs, health checks, and backend app logs.

## 17. Controlling Performance, Reliability, and Cost

TLS termination offloads client-side handshake/encryption CPU from backends onto the LB. Yet it **is not free**: the LB consumes capacity for connections, certificates, and rules, potentially accruing connection/capacity fees. Choosing HTTPS backends adds backend TLS handshake CPU and certificate management as well.

| Component | Operational/cost impact | Control approach |
|---|---|---|
| **ALB/NLB/CLB instance** | Product usage fees, capacity or billing units by type | Pick appropriate product/edition/region and capacity; measure connections |
| **Listener TLS** | Handshakes, ciphers, certificates, SNI, rules add processing work | Optimize keep-alive and TLS policies; monitor handshake failures |
| **Internet EIP/public traffic** | Public data transfer fees per billing mode | Distinguish internal vs. public LBs; budget from actual egress |
| **Certificate Management Service** | Commercial certs, hosting, deployment, private CA, or related features | Pick needed tiers only, avoid redundant certs, track subscriptions |
| **End-to-end HTTPS** | Backend cert ops, CPU/network overhead, distinct health checks | Standardize automation and credential/cert lifecycles |
| **SLS/CloudMonitor** | Access log storage/querying and metric charges | Align retention, indexing, and alerts to actual needs |
| **WAF/DNS** | Possible separate fees when features are enabled | Review pricing tables and active scopes |

For dual-AZ deployments, verify ALB zone settings, health checks, scaling, and balanced backend spread. **Certificate rotation** is also an availability concern: if rolling back to an old cert, make sure the old cert is still valid and unrevoked.

### Pre-Production Test Plan

1. Verify certificate SANs, chain, and comfortable remaining validity.
2. Verify DNS/alias setup from at least two client vantage points.
3. Run HTTPS health checks, API paths, auth flows, and redirects.
4. Test missing SNI, wrong SNI, unsupported TLS versions, and invalid mTLS client certs if enabled.
5. Rotate a certificate in staging, measure handshake failures, and confirm backends need no full restart.
6. Verify alerts/owners and budgeted log/certificate costs.

## 18. Comprehensive Lab: From DNS to Certificate Rotation

**Context:** a development team manages `api.example.com` on ALB with ECS or ACK backends serving HTTP `:8080`. The objective is establishing a valid HTTPS endpoint, enforcing HTTP redirects, proving SNI-based certificate selection, and documenting cert rotation.

**Prerequisites:** lab account authorized for ALB/DNS/CMS; a team-controlled real domain or organization-issued lab domain. Without permissions to provision paid LBs/certs, complete the **design**, draft proposed configs, and **analyze simulated command outputs** without creating billable resources.

### Part A — Design

Diagram:

~~~mermaid
flowchart LR
  DNS["DNS: api.example.com"] --> ALB["ALB HTTPS :443"]
  ALB --> SG["Server group HTTP :8080"]
  SG --> E1["ECS/Pod A"]
  SG --> E2["ECS/Pod B"]
  CMS["Certificate Management Service"] -. "Certificate ARN/ID" .-> ALB
  ALB --> SLS["SLS access logs"]
~~~

Design table:

| Item | Proposed configuration |
|---|---|
| Domain | `api.example.com` |
| Certificate | Issued, SAN covers hostname, complete chain |
| Listener | HTTPS `:443` |
| TLS policy | TLS 1.2/1.3 per edition/client support |
| HTTP redirect | Port 80 → HTTPS 443 |
| Backends | HTTP `:8080`, two instances/Pods |
| Health check | HTTP GET/HEAD `/health`, `2xx` status |
| Logs | ALB access logs → SLS, retention per budget |
| Rotation owner | Platform/cloud security team |
| Expiry monitoring | Pre-expiry alerts and direct client checks |

### Part B — Configuration (Only When Authorized)

1. Create or reuse an ALB with a server group containing two backends.
2. Import/issue a valid cert in CMS and set it as default cert on the HTTPS listener.
3. Set TLS security policy, bind the server group, and add the HTTP redirect.
4. Point domain CNAME to the ALB DNS name per DNS provider instructions.
5. Enable ALB access logs if needed and within budget.
6. Wait for activation; run `curl -Iv` and `openssl s_client -servername` to verify.

### Part C — Controlled Failure Analysis

Never intentionally break production. Analyze these hypothetical scenarios:

| Symptom | Evidence to collect | Preliminary conclusion |
|---|---|---|
| `api.example.com` returns cert for `www.example.com` | DNS, SNI, SAN, default/additional certs | Wrong SNI mapping or DNS hitting a different listener |
| HTTPS 502 while direct backend returns HTTP 200 | Backend protocol, server group, health checks | Check if ALB uses HTTPS backend while server speaks HTTP only |
| TLS 1.0 client rejected while TLS 1.2 works | `openssl -tls1_2` output, TLS policy | Policy intentionally disables weak protocol |
| HTTPS works, HTTP hits redirect loop | Host/scheme headers, ALB redirect, app proxy config | Multiple conflicting redirect layers active |
| CMS cert is valid yet clients report expired | Listener cert ID, SNI/hostname, cache, live endpoint | Listener has not deployed the new cert yet |

### Part D — Planning Certificate Rotation

Draft a change record containing: old/new certificates (ID, SAN, expiry; zero private keys), account/region/ALB listener, approver, deployment window, `openssl` tests, TLS handshake failure metrics, rollback to still-valid old cert, and old cert removal timing.

**Pass criteria:** learners can describe **DNS → ALB → backend**; explain why certificates must pass SAN/SNI before HTTP routing; distinguish client-side HTTPS from backend HTTPS; prove the served cert changed after rotation; and inspect the right metrics/logs when handshakes fail.

## 19. Self-Assessment Questions and Common Misconceptions

### Questions

1. Why can a browser still report certificate mismatch even when CNAME points to the right ALB?
2. At which stage of processing do SNI and HTTP Host differ?
3. Why does an ALB HTTPS listener not automatically encrypt the ALB → ECS connection?
4. When should you pick ALB HTTPS + HTTPS backends vs. NLB TCP passthrough?
5. What data format does NLB TCPSSL offloading send to its TCP server group?
6. Does wildcard `*.example.com` cover `example.com` and `a.b.example.com`?
7. Why might **renewing a certificate subscription** fail to clear browser expired-cert warnings?
8. Why are ALB access logs not the best source for counting all TLS handshake failures?
9. A request returns 502 when backend protocol is HTTPS while the server listens on HTTP: which layer needs fixing?
10. When mTLS is enabled on a listener, why do applications still need separate tokens/authorization?

### Misconceptions to Avoid

| Misconception | Accurate understanding |
|---|---|
| "Adding an HTTPS DNS record makes certificates valid automatically." | DNS and TLS validation are independent; listeners need proper SAN/chain/cert. |
| "HTTPS on ALB equals end-to-end encryption." | Verify backend server group protocol and backend certificates. |
| "Adding a Host rule handles multi-domain TLS." | Certificate selection occurs during TLS handshake via SNI before HTTP Host. |
| "Private networks always justify sending sensitive data unencrypted." | Assess trust boundaries and internal encryption requirements. |
| "NLB TCPSSL is passthrough." | TCPSSL offloads TLS; raw TCP listeners pass original TLS to backends. |
| "Every ALB tier supports HTTPS backends and mTLS identically." | Support varies by edition, listener, and product version. |
| "Renewing a cert means the new cert is deployed." | Subscription renewal/issuance and listener deployment are distinct; verify from clients. |
| "Empty access logs mean zero TLS errors." | Handshake errors before HTTP may generate no access log entries. |
| "An unexpired cert guarantees client trust." | Hostname, chain, CA trust, algorithm, revocation, and client policies also apply. |
| "`curl -k` succeeding means TLS is secure." | `-k` disables certificate verification and proves nothing about endpoint identity. |

## 20. Official Alibaba Cloud Documentation and Next Steps

The documents below serve as references for ALB/NLB/CLB and Certificate Management Service features and workflows published in 2026:

- [ALB — Manage certificates](https://www.alibabacloud.com/help/en/slb/application-load-balancer/manage-certificates): default/additional certs, SNI, mTLS, certificate replacement.
- [ALB — Create and manage listeners](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-listeners): listener setup, certs, TLS policies, and forwarding.
- [ALB — TLS security policies](https://www.alibabacloud.com/help/en/slb/application-load-balancer/tls-security-policies): TLS versions/ciphers and predefined/custom policies.
- [ALB — Server groups](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-a-server-group): listener/backend protocol relationship, health checks, edition limits.
- [ALB — End-to-end HTTPS encryption](https://www.alibabacloud.com/help/en/slb/application-load-balancer/end-to-end-data-transfer-over-https): HTTPS frontend and HTTPS backends.
- [ALB — Health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check): methods, status codes, Host, and health check protocols.
- [ALB — Access logs](https://www.alibabacloud.com/help/en/slb/application-load-balancer/access-logs): SLS logs, SSL fields, and handshake visibility limits.
- [NLB — Create a TCPSSL listener](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/create-a-listener-that-uses-ssl-over-tcp): TLS offloading, certificates, and TCP backends.
- [NLB — Manage certificates](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/management-certificate): certificate updates and mTLS.
- [CLB — Create HTTPS listener](https://www.alibabacloud.com/help/en/slb/classic-load-balancer/user-guide/add-an-https-listener-1): HTTPS/multi-domain/CLB and end-to-end options.
- [Certificate Management Service — SSL certificate renewal and expiration](https://www.alibabacloud.com/help/en/ssl-certificate/ssl-official-certificate-renewal): subscription renewal vs. issuing/deploying new certs.
- [Certificate Management Service — Enable certificate hosting](https://www.alibabacloud.com/help/en/ssl-certificate/enable-certificate-hosting): automated issuance/deployment by cert type.
- [Certificate Management Service V2.0](https://www.alibabacloud.com/help/en/ssl-certificate/ssl-certificate-management-v2-operation-guide): issuance, domain validation, deployment, and hosting workflows.

**How to apply:** starting from a small ECS API, this TLS model scales to multi-server-group ALBs, **ACK with Ingress**, and serverless/backend services as supported by each product. When building real environments, define encryption boundaries, domains/SANs, certificate owners, TLS policies, traffic sources, backend protocols, resilience, IAM security, logging, and cost. Features such as mTLS, HTTPS backends, custom TLS policies, and auto-deployment vary by edition/region/product state, so always verify against your Console and current documentation before production.
