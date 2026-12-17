# TLS, Certificates, and Where Encryption Terminates in Application Architecture

In a modern web system, users typically access `https://app.example.com`, yet requests may traverse a CDN, load balancer, API gateway, ingress controller, and service mesh before reaching the application. **The padlock icon in the browser confirms only the HTTPS session between the browser and its immediate TLS peer**; that indicator does not prove every downstream hop is encrypted and properly verified.

For the **DEVSECOPS_SAST_DAST** module, understanding TLS and certificates is essential for identifying **what SAST can inspect in code/config versus what DAST observes on the running application**, how to verify false positives, and how to integrate checks into CI/CD. This lesson belongs to the **Web Fundamentals** chapter and focuses on trust boundaries from browser to backend.

## 1. What Does TLS Protect and What Does It Not Protect?

**TLS (Transport Layer Security)** is a protocol that establishes a secure transport channel between two communicating endpoints. With HTTPS, HTTP runs inside a TLS channel.

| Property | What TLS Provides Within the Session | Limitations to Remember |
|---|---|---|
| **Confidentiality** | Encrypts application traffic between the two TLS endpoints | Whoever terminates TLS can inspect decrypted content; does not protect stored data or logs |
| **Integrity** | Detects in-transit data tampering within the TLS session | Does not stop an authenticated endpoint from sending unsafe content |
| **Endpoint authentication** | Clients typically verify server identity via certificates and a trust chain | Does not prove the server code is written securely; does not ensure the client is authenticated |
| **Eavesdropping resistance** | Network observers cannot easily read HTTP bodies, cookies, or tokens inside a valid TLS channel | Compromised clients, compromised servers, or TLS-terminating proxies can still see the data |

**HTTPS does not fix** SQL injection, XSS, Broken Access Control/IDOR, or sensitive data exposure in responses. TLS protects *the transport*; SAST and DAST must still verify *logic and data handling* at other layers.

### 1.1. TLS, HTTPS, and HTTP Are Three Related but Distinct Concepts

- **HTTP** defines methods, URLs, headers, status codes, and payloads like `GET /api/orders` or `Set-Cookie`.
- **TLS** provides an encrypted channel and endpoint authentication when configured with valid certificates and identity verification.
- **HTTPS** is HTTP transported over TLS. On the web, HTTPS connections commonly use port 443; the port is a deployment convention, not a security property in itself.

In HTTP/2 over TLS, ALPN negotiates application protocols like `h2`; HTTP/3 uses QUIC and integrates the TLS 1.3 handshake in its own way. These details affect how proxies, scanners, and packet captures observe traffic, without changing the principle of checking the right TLS endpoints.

### 1.2. Role of the TLS Handshake

Simplified view of an initial connection:

1. The client connects to a hostname and sends negotiation parameters, potentially including **SNI** (Server Name Indication) so the server selects the matching certificate and **ALPN** to select HTTP/1.1 or HTTP/2.
2. Server and client agree on a compatible TLS version and cipher suite, exchanging cryptographic parameters to derive session keys.
3. The server sends identity credentials (typically an X.509 certificate chain) and proves possession of the private key; the client validates identity and trust.
4. Once the handshake succeeds, both sides exchange application data protected by session keys.

TLS 1.3 uses modern key exchange for standard handshakes. TLS 1.2 still appears in systems needing compatibility; follow an organization-approved cryptographic baseline, disable obsolete protocol versions, and configure strong cipher suites. **TLS 1.3 does not eliminate certificates** when authenticating servers via certificates; resumed sessions may differ from initial handshake flows.

## 2. TLS Certificates: Identity, Trust Chains, and Private Keys

A **digital certificate** publicly binds a public key to an identity attested by an issuer. In common web PKI, certificates are signed by a **CA (Certificate Authority)**. A certificate is not a "website password", and the public certificate itself is not secret data.

Key parts testers should inspect:

| Component | Practical Meaning | Common Risks or Discrepancies |
|---|---|---|
| **Subject Alternative Name (SAN)** | List of DNS names/IPs covered by the certificate; hostname must match SAN per verification rules | Valid certificate that does not include the hostname users visit |
| **Validity (`notBefore`, `notAfter`)** | Time window during which the issued certificate is valid | Expired or not yet valid |
| **Issuer / chain** | Issuing CA and intermediate certificates forming a trust path to a client-accepted trust anchor | Missing intermediate, untrusted CA, broken chain |
| **Public key / signature** | Public key and signature algorithm used to verify identity | Algorithm or key strength fails security policy |
| **Key Usage / Extended Key Usage** | Restricts allowed purposes of key/certificate, e.g. `serverAuth` | Certificate used outside intended purpose or invalidly |
| **Corresponding private key** | Server holds the private key to prove identity during the handshake | Private key exposure, improper file permissions, lack of rotation plan |

Example:

```text
User URL: https://api.example.com
Certificate SAN: DNS:api.example.com, DNS:admin.example.com
Issuer: Intermediate CA trusted via valid chain
notBefore: 2026-10-01T00:00:00Z
notAfter:  2027-01-01T23:59:59Z
```

To treat HTTPS as valid, the client must also verify hostname, validity period, trust chain, and other policy-defined checks. **Having a CA-signed certificate is not enough** if the SAN does not match `api.example.com` or the certificate has expired. Wildcards like `*.example.com` follow strict matching rules and usually do not cover bare `example.com` or multi-level names like `a.b.example.com`.

### 2.1. How Does the Certificate Chain Work?

```mermaid
flowchart TB
    R["Root CA\nPre-installed in client trust store"] --> I["Intermediate CA\nSigned by root or parent CA"]
    I --> L["Leaf certificate\nSAN: api.example.com"]
    L --> S["TLS Server\nHolds leaf private key"]
```

Servers typically send **the leaf and required intermediates**. Root CAs are generally pre-trusted by the OS/browser; having the server send the root does not create new trust. Testers should inspect the chain **actually received by the client**, rather than checking only certificate files in a repository.

**Certificate revocation** may be handled via OCSP, CRLs, and client policy mechanisms, though checking behavior varies across platforms. Hence, you cannot declare a "completely secure certificate" solely from an expiration-date check. Likewise, never skip hostname/certificate checks using `curl -k` during standard verification.

### 2.2. Who Manages Certificates?

There are at least three independent areas of responsibility:

- **External TLS:** certificates for `app.example.com` at the CDN, load balancer, or ingress; requires automated issuance/renewal, expiry alerts, and private key protection.
- **Internal TLS:** certificates from gateway to application or service-to-service; may be issued by internal PKI, requiring matching SANs and trust stores.
- **Client certificates (mTLS):** beyond the server certificate, the client also proves identity with a certificate; common between microservices.

**mTLS authenticates both sides of a connection**, yet **does not replace authorization**: a service with a valid certificate must still be restricted to permitted APIs, resources, and actions.

## 3. What Is the TLS Termination Point?

**TLS termination** is where a specific TLS session ends: that component decrypts traffic to inspect, process, or forward it at the application layer. Each connection hop may establish its own TLS session.

An HTTPS request passing through a CDN and a load balancer does not mean "one continuous TLS session from browser to backend". There can be **multiple TLS sessions with multiple certificate sets and trust boundaries**.

### 3.1. Common Topologies

| Model | Illustrative Path | Termination Point | What to Verify |
|---|---|---|---|
| **App self-terminates** | Browser `--TLS->` App | App | Certificates, ciphers, web server/framework config at the app |
| **TLS at reverse proxy / ingress** | Browser `--TLS->` Ingress `--HTTP->` App | Ingress | External certificate; the ingress->app hop is plain HTTP and must be risk-assessed |
| **TLS offload then re-encryption** | Browser `--TLS->` Ingress `--TLS->` App | Ingress **and** App, one session each | Certs/trust/hostnames on both hops; upstream verification config |
| **TLS passthrough** | Browser `--TLS->` L4 LB `--TLS->` App | App; LB forwards TLS bytes | LB does not decrypt HTTP; app holds cert and TLS config; routing relies on L4/SNI |
| **CDN + gateway + service mesh** | Browser `--TLS->` CDN `--TLS->` Gateway `--mTLS->` Service | CDN, Gateway, and proxy/service in separate sessions | Certs per hop, inter-hop trust, mTLS identity and policies |

**"End-to-end encryption" requires defining which ends.** In a CDN-terminate-and-re-encrypt setup, traffic is encrypted on each hop, yet **the CDN can still read decrypted HTTP**. If the requirement is that only the final application can read content, you need application-layer encryption or a different architecture.

### 3.2. Visual Comparison of Three Flows

```mermaid
flowchart TB
    subgraph A["A. TLS offload"]
       A1["Client"] -->|"TLS / HTTPS"| A2["Ingress\nDecrypts"]
       A2 -->|"HTTP, no TLS"| A3["App"]
    end
    subgraph B["B. Re-encryption"]
       B1["Client"] -->|"TLS session 1"| B2["Ingress\nDecrypts and starts new session"]
       B2 -->|"TLS session 2"| B3["App"]
    end
    subgraph C["C. Passthrough"]
       C1["Client"] -->|"TLS"| C2["L4 Load Balancer\nForwards TLS"]
       C2 -->|"Same TLS connection"| C3["App\nDecrypts"]
    end
```

**Testing implication:** sending requests solely to `https://app.example.com` lets DAST observe TLS and HTTP conditions presented by the **public entry point**. It does not prove the gateway verifies the backend's certificate, nor that internal traffic uses mTLS. Verifying downstream hops requires architecture docs, access to corresponding configs, or controlled observation from the proper network vantage point.

### 3.3. How TLS Termination Affects Web Security Features

When an application sits behind a proxy, it may receive plain internal HTTP connections even when external users use HTTPS. This impacts:

- **`Secure` cookies:** apps/frameworks may rely on whether the request appears "secure" when setting cookies. If unaware of edge HTTPS, session cookies may omit `Secure`; explicitly setting `Secure` by policy is usually safer for sensitive cookies.
- **Redirects:** if the app sees `http` and improperly redirects to HTTPS, it can cause redirect loops or generate absolute URLs with the wrong scheme.
- **OAuth/OIDC callbacks and absolute URLs:** mismatched scheme/host can break redirect URI validation or login flows.
- **HSTS:** the header must appear in **HTTPS responses seen by the client** and align with hostname/subdomain policy.
- **Logs and tracing:** headers like `X-Forwarded-For`, `Forwarded`, and `X-Forwarded-Proto` convey origin info, yet can be spoofed unless restricted to trusted proxies.

Application source code might contain zero certificate configuration if it lives in ingress/CDN layers. Therefore, do not conclude "HTTPS is not deployed" simply because SAST finds no TLS config inside the application repo.

## 4. Trust Boundaries: Verifying TLS at Each Hop

Example ordering system architecture:

```text
[Browser]
   |  HTTPS (SAN: shop.example.com)
   v
[CDN / WAF]           TLS termination #1
   |  HTTPS to origin (verifies origin cert?)
   v
[Ingress]             TLS termination #2
   |  Internal HTTP or TLS/mTLS?
   v
[Order API]           Reads cookies, authenticates, authorizes
   |  TLS to DB?
   v
[Database]
```

Ask specific questions at every link:

1. **Browser -> CDN:** which certificate does the browser receive? What are its SANs and expiry? How are HSTS and HTTP->HTTPS redirects handled?
2. **CDN -> origin:** does it actually use HTTP or HTTPS? If HTTPS, does it **verify the origin certificate and hostname**, or merely encrypt while accepting any certificate?
3. **Ingress -> API:** is there an internal plain-HTTP hop? If so, which networks/tenants can reach it? Does organizational policy mandate internal encryption?
4. **API -> DB / other services:** is TLS enabled? Does the app skip hostname or CA validation? Are network access and service identities restricted?
5. **TLS termination -> app:** does the proxy set/strip forwarding headers from a trusted allowlist, or does the app blindly trust client-sent headers?

A private network or internal cluster **does not automatically** guarantee traffic cannot be sniffed, accessed improperly, or tampered with. Accepting plain internal HTTP requires explicit risk assessment, trust-zone isolation, network controls, and compliance alignment.

### 4.1. External HTTPS with HTTP Origin: Understanding the Risk

An edge provider may terminate HTTPS for clients and connect via HTTP to the origin. Browsers still show HTTPS because **browser->edge** is valid, yet content lacks TLS protection over **edge->origin**. Assessing solely from the browser misses this hop.

Conversely, the same setup may be acceptable under a documented design for an isolated network segment, but **must never be assumed safe by default**; document the unencrypted hop and who approved the risk.

### 4.2. Re-encryption Is Not Enough if Upstream Trust Is Misconfigured

A serious misconfiguration is enabling HTTPS from proxy to backend while **disabling certificate verification** or skipping hostname checks. Traffic is encrypted, yet the proxy cannot verify it is talking to the intended backend.

Illustrative Nginx snippets for upstream TLS (reference only, not a complete production config):

```nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/tls/public-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/public-key.pem;

    location / {
        proxy_pass https://app.internal.test:8443;
        proxy_ssl_server_name on;
        proxy_ssl_name app.internal.test;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Meaning of key directives:

- `proxy_pass https://...` opens a **new TLS session** to upstream.
- `proxy_ssl_server_name on` and `proxy_ssl_name` set TLS/SNI name and verification name per config.
- `proxy_ssl_verify on` enables upstream certificate verification; `proxy_ssl_trusted_certificate` specifies the trusted CA on the proxy.
- `X-Forwarded-Proto` informs the app of the proxy-facing scheme **provided the app trusts forwarding headers only from trusted proxies**.

Production setups also need TLS version policies, chain validation lifetimes, key management and rotation, trust stores, timeouts, header forwarding, anti-spoofing, logging, and other HTTP settings. Never copy the snippet above and assume all security criteria are met.

### 4.3. Trust Forwarding Headers Only from Trusted Proxies

**Wrong scenario:** an app lets any client send `X-Forwarded-Proto: https` directly and treats the request as HTTPS, generating redirects/URLs or bypassing scheme-based controls. Client-sent HTTP headers **are not independent proof** that the connection was TLS-protected.

**Correct principle:** restrict app ingress through trusted reverse proxies; proxies must overwrite or sanitize untrusted forwarding headers; frameworks should enable `trust proxy` only for exact trusted IPs/subnets/hops and include anti-spoofing tests. Also verify direct paths cannot bypass gateway policies.

## 5. Valid-Certificate HTTPS Can Still Be Misconfigured

| Configuration Layer | Example Flaw | Verification Signal | Remediation |
|---|---|---|---|
| Certificate | Expired, wrong SAN, missing intermediate | Standard client verification fails; `openssl` reports specific reason | Issue/deploy full chain, align SNI, automate renewal |
| Versions & algorithms | Weak/deprecated protocols or cipher suites enabled | Dedicated TLS scanner or probe against org baseline | Configure TLS 1.2/1.3, sound ciphers, check compatibility |
| Internal hops | CDN->origin uses HTTP when policy requires TLS | Inspect route/target config, observe from authorized vantage point | Enable origin HTTPS, validate CA/hostname |
| Upstream checks | `insecureSkipVerify`/`verify=false` or equivalent without valid justification | Config review and controlled testing | Fix trust store, SAN, SNI; enable verify |
| HTTP->HTTPS | Login page still served over plain HTTP | Request HTTP and inspect redirects/behavior | Serve all sensitive paths over HTTPS, check redirects |
| HSTS | Missing header or max-age shorter than baseline | Inspect HTTPS response, check host scope | Apply `Strict-Transport-Security` carefully |
| Session cookies | Missing `Secure` on HTTPS login sessions | Inspect `Set-Cookie` on valid response | Set `Secure`, combine with `HttpOnly`, `SameSite` per flow |
| Mixed content | HTTPS page loads scripts/CSS over HTTP | Browser tools/network logs show blocked/upgraded/loaded resources | Serve all assets via HTTPS and enforce matching CSP |
| Host/forwarded headers | App accepts spoofed scheme or host | Test proxy vs direct paths with modified headers | Trust only declared proxies and sanitize headers |
| Certificate lifecycle | After renewal, one POP/node serves old cert | Probe multiple routes/access points in scope | Synchronize rollouts, health checks, expiry alerts |

Do not lump every warning above into "a TLS bug". For instance, **HSTS and cookie flags are application-layer HTTP policies**, whereas **certificates, ciphers, SNI, and handshakes belong to TLS configuration**. They relate to HTTPS yet have different evidence and fix locations.

### 5.1. What Role Does HSTS Play?

Example header:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

This tells HSTS-compliant browsers to enforce HTTPS for the hostname over the duration; `includeSubDomains` extends to subdomains. Scope must be audited **before** enabling: if any subdomain lacks valid HTTPS, misconfiguration can break access. **Preload** carries strict eligibility criteria and requires careful rollout/rollback planning.

Browsers process HSTS from HTTPS responses; receiving it over plain HTTP gives no equivalent guarantee. Not seeing the header on **an HTTP 301 response** does not automatically prove HSTS is missing on the target HTTPS endpoint. Conversely, HSTS does not replace valid HTTPS/certificates or origin connection verification.

### 5.2. Securing Cookies Behind Proxies

Example session cookie:

```http
Set-Cookie: session=opaque-value; Secure; HttpOnly; SameSite=Lax; Path=/
```

- `Secure`: browser sends the cookie only over secure connections per user-agent rules, with special dev exceptions like localhost.
- `HttpOnly`: restricts JavaScript cookie access; does not stop all XSS attacks or replace server controls.
- `SameSite`: reduces certain cross-site cookie transmissions, yet is not a complete CSRF solution for every flow.
- TLS encrypts cookies **in transit across TLS hops**, but backends, logs, and terminating proxies can still read decrypted values.

A missing-`Secure` cookie alert must be verified on the app's **actual cookie-issuing response**, matching hostname, login flow, and active proxy layer. If a cookie holds non-sensitive preferences or serves an unrelated purpose, assess risk by data and function rather than blindly trusting an alert title.

## 6. Which Tool Sees What: SAST and DAST at Each Layer

This module focuses on SAST (**Semgrep, CodeQL**) and DAST (**OWASP ZAP**). Choose tools based on **the evidence needed**, especially when TLS terminates outside application source code.

| Objective | SAST / Code & Config Review | DAST / Runtime | Sound Conclusion |
|---|---|---|---|
| Verify public cert for `app.example.com` | May inspect declarative config, cannot confirm active served leaf | Use TLS client/`openssl`/external probe; ZAP observes connected endpoint | Must verify **actual edge certificate** |
| App disables TLS verification for outbound calls | Code rules can spot `verify=false`, `rejectUnauthorized: false`, etc. per language/framework | External HTTP scanners rarely observe internal outbound calls | SAST/config review and integration tests are the starting point |
| Ingress->app uses HTTP or mTLS | Review IaC/manifests, service mesh policies, or ingress config if in scope | Probe from authorized network/telemetry; public scans are insufficient | Combine configuration and internal-hop runtime evidence |
| Missing `Strict-Transport-Security` | Check HTTP header config in code/IaC | ZAP passive scan and `curl` on HTTPS response | DAST observes actual HTTP headers returned at the vantage point |
| Session cookie missing `Secure` | Check cookie creation and how framework detects proxies | ZAP or browser captures `Set-Cookie` during real flows | Must verify exact route, auth context, and proxy |
| TLS 1.0/1.1 or deprecated ciphers | Config may show intended policy | Specialized TLS scanner probes server negotiation | Do not rely solely on SAST or ZAP baseline for full cipher auditing |
| Hostname/`X-Forwarded-Proto` spoofed | Review proxy/trust settings and URL-building logic | Behavioral testing via controlled requests comparing direct/proxy paths | Understand trust boundaries; requires authorized testing |
| SQL injection inside HTTPS handler | SAST traces source->sink in code | DAST probes runtime API with auth | Valid HTTPS does not reduce injection risk |

**Critical limit:** a clean ZAP scan on `https://app.example.com` does not mean it verified the certificate for `app.internal.test`. Likewise, a Semgrep rule reporting "no SSL verification disabled" does not prove proper TLS if edge/certs reside outside the repo or rules lack coverage for the active framework.

## 7. Hands-On: Reading TLS and HTTPS Evidence

Run checks only against hostnames and environments you are authorized to evaluate. Commands below assume Linux/macOS terminals or runners with `curl` and `openssl`; replace example hostnames with authorized targets.

### 7.1. Checking HTTPS Responses and Headers

```bash
curl --verbose --head https://app.example.test/
```

Observe:

- Did the client verify the certificate and hostname successfully?
- Which TLS version did the connection use, and which hostname does the server certificate cover?
- Does the HTTPS response include `Strict-Transport-Security`?
- Is there a redirect? If so, what hostname and scheme does `Location` target?
- If the endpoint creates sessions, inspect `Set-Cookie` on the relevant request; `HEAD` need not issue the same cookies as a real login flow.

**Note:** `app.example.test` is an illustrative `.test` hostname and will not resolve without matching DNS/lab setup. Never use `curl -k`/`--insecure` to claim certificate verification passed, as that disables the very authentication check being evaluated.

### 7.2. Inspecting the Certificate Chain and Hostname

```bash
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -verify_hostname app.example.test \
  -verify_return_error \
  -showcerts < /dev/null
```

Read:

1. **`-servername`** sends SNI; omitting it may cause the server to serve a default certificate for the wrong hostname.
2. **`-verify_hostname`** checks the hostname against the certificate.
3. **`-verify_return_error`** makes verification failures fail the command cleanly instead of printing a warning and continuing.
4. **`-showcerts`** displays the chain sent by the peer so you can inspect leaf and intermediates. Provide an appropriate trust store/CA, especially for internal PKI.

For an internal CA, pass the approved test CA bundle, e.g. `-CAfile /path/to/internal-ca.pem`. Never "fix" trust failures by disabling verification. Compare across multiple access points if a CDN or load balancer spans multiple nodes; a lagging node may still serve an expired certificate.

### 7.3. Checking HTTP->HTTPS Properly

```bash
curl --head http://app.example.test/login
curl --head https://app.example.test/login
```

On HTTP, verify whether the endpoint redirects cleanly to HTTPS and whether any sensitive content is still served over plain HTTP. On HTTPS, inspect headers, cookies, and certificates. A single `301`/`308` does not guarantee **all** routes use HTTPS; check login, APIs, and primary entry points.

Some clients do not enforce HSTS like browsers; interpret `curl` results according to client type. For HSTS preload, behavior also depends on the preload list and browser, which a single HTTP request cannot verify.

### 7.4. Checking Internal Hops After Termination

In re-encryption architectures, use a runner/vantage point authorized to reach the backend and internal CA:

```bash
openssl s_client \
  -connect app.internal.test:8443 \
  -servername app.internal.test \
  -verify_hostname app.internal.test \
  -verify_return_error \
  -CAfile /path/to/internal-ca.pem < /dev/null
```

This proves only that **the runner** can establish a valid connection to the backend using the supplied config and trust store. It **does not prove the ingress enables upstream verification**; verify that in ingress/proxy configs, live deployments, or dedicated authorized tests.

If the ingress connects to the backend over plain HTTP inside an isolated network design, there is **no TLS handshake on that hop**. Record that in your scope matrix rather than fabricating an unrelated "cert finding".

### 7.5. Minimal Evidence Table

| Item | Illustrative Value | Evidence Type |
|---|---|---|
| Target | `https://app.example.test` | Hostname, staging environment, test timestamp |
| TLS endpoint | CDN edge | Architecture/config diagram and vantage point |
| Certificate | SAN matches, valid chain, unexpired | Client verify output and cert details |
| Client->edge | TLS 1.3 | Client-negotiated session parameters |
| Edge->origin | HTTPS, verify upstream = on | Applied config + test from authorized network |
| Origin->API | mTLS via service mesh | Active mTLS policy + telemetry/test evidence |
| Response headers | HSTS, Set-Cookie captured per flow | Redacted HTTP responses |
| Owner | Platform + application teams | Owners per hop and remediation responsibility |

When archiving reports, **redact `Cookie`, `Authorization`, tokens, personal data, and private keys**. Public leaf certificates may be shared for troubleshooting; private keys must never be attached to tickets or CI artifacts.

## 8. Finding Scenarios, False Positives, and Root Causes

### Scenario A: ZAP Reports Missing HSTS Even Though the App Configures the Header

Suppose the app has middleware adding HSTS, yet ZAP reaches it via a load balancer and hits a `502` error page from the proxy lacking that header.

**Triage steps:**

1. Record exact URL, status, TLS endpoint, hostname, and alerted response.
2. Check which component generated the `502` response and whether it falls within HSTS policy scope.
3. Retry a successful HTTPS flow while reviewing whether HSTS belongs on the app or edge.
4. If policy requires all qualifying HTTPS responses to carry HSTS, identify which layer emits responses without it and fix the right layer.

Do not auto-close as "false positive" just because app code has an HSTS line. Nor should one abnormal error response be used to claim the entire site lacks HSTS without further verification.

### Scenario B: Public Certificate Is Valid, Yet Internal Clients Distrust the Origin

Browser checks against the CDN pass, while service-to-service requests fail due to a missing intermediate/internal CA or a SAN mismatch against the backend name.

**Likely cause:** each hop uses its own certificate and trust store. Inspect the TLS termination point, chain served by the backend, and internal client configuration. Never disable `verify` just to make requests succeed, as that forfeits backend authentication.

### Scenario C: Redirect URL Becomes HTTP After Login

An app behind an ingress TLS terminator receives internal HTTP requests and builds redirects from the scheme it observes. If proxy trust is misconfigured, redirects may emit `http://...`.

**Fix:** configure trusted proxies/forwarded headers with strict boundaries, test login redirects, and enforce HTTPS at the appropriate layer. Avoid trusting client-supplied `X-Forwarded-Proto`.

### Scenario D: Edge TLS Scan "PASSES" While Post-Proxy Traffic Is Unencrypted

This is a **coverage gap**, not a contradiction. The scanner measured browser->edge, whereas internal traffic spans edge->origin or ingress->service. Add architecture review, route config checks, and hop-specific evidence.

### Scenario E: Self-Signed Certificate Warning on Staging

A self-signed certificate in a test environment is not automatically severe if the system uses an intentional trust anchor distributed via controlled channels and clients validate strictly. However, "ignoring cert errors" differs fundamentally from "trusting an approved internal CA". Distinguish:

- Does the trust store hold the exact authorized CA/leaf?
- Does the certificate name match the target host?
- Is staging reachable from the Internet or using real data?
- Do clients preserve full chain and hostname validation?

Assess against actual risk and organizational policy, documenting justification for any time-bound exception.

## 9. Integrating TLS Checks into CI/CD

TLS spans **application code**, **deployment configuration**, and **running infrastructure**, so a pipeline can split checks across stages:

```mermaid
flowchart LR
    C["Commit / PR"] --> S["SAST + IaC review\nTLS verification, headers, trust proxy"]
    S --> D["Deploy to staging\nIngress, cert, application"]
    D --> T["TLS probe\nSNI, SAN, chain, protocol"]
    T --> H["Passive DAST\nHSTS, cookies, redirects"]
    H --> U["Upstream/mTLS checks\nFrom authorized vantage point"]
    U --> G["Triage + policy gate\nArchive evidence"]
```

### 9.1. Checks by Pipeline Stage

| Trigger | Recommended Check | Ownership / Limits |
|---|---|---|
| **Pull request** | Semgrep/CodeQL flagging disabled verification or unsafe URL/redirect building; IaC/ingress rule scans | Code rules cannot verify live edge certificates |
| **Post-staging deploy** | HTTPS client verifies SAN, chain, validity; ZAP/curl checks redirects, HSTS, and cookies | Record hostname, build, environment, and vantage point |
| **Post ingress/CDN/cert update** | Re-check every termination point and served certificates | Cert changes do not always coincide with code deploys |
| **Scheduled** | Track expiration dates, cipher/protocol baselines, all POPs/nodes, and internal certs | Alert ahead of expiry and catch config drift |
| **Pre-release / security review** | Cross-check both client->edge and edge->origin/service per scope; review exceptions | Needs clear ownership at each hop |

A CI probe can check the exit code of `openssl s_client` and hostname verification outcomes, while emitting structured logs, sanitizing secrets, and handling transient infra readiness gracefully. Never mark PASS merely because port 443 is open or HTTP returns 200.

### 9.2. Sample Quality Gate Criteria

- **Certificate gate:** in-scope hostnames present valid chain/SAN/validity with minimum remaining lifetime per org policy, verified against the deployed endpoint.
- **Transport gate:** protocol versions and cipher suites meet baseline; certificate verification is never disabled on mandatory HTTPS hops.
- **HTTPS behavior gate:** sensitive routes never serve content over HTTP; redirects use expected scheme/host; session cookies are configured properly; HSTS is applied appropriately.
- **Internal hop gate:** origin/upstream hops use TLS or have approved exceptions; where mTLS is used, verify identity/trust and live enforcement.
- **Coverage gate:** unobserved hostnames, hops, roles, and environments must be recorded as **unverified**, never treated as PASS.

Tie results to **commit/build, config version, hostname, SNI, timestamp, vantage point, and owner**. Distinguish transient network timeouts from certificate errors; **INCONCLUSIVE** is usually more accurate than "cert FAIL" when no handshake completed to inspect.

## 10. Guided Practice Exercises

### Exercise 1: Draw the TLS Termination Diagram

Given the architecture:

```text
Browser --HTTPS--> CDN --HTTPS--> Ingress --HTTP--> API
                                          |
                                          +--HTTPS--> Auth service
```

Answer:

1. How many **separate TLS sessions** exist on the Browser->API path? Where are the termination points?
2. Does the browser directly verify the Ingress certificate?
3. Which hop uses unencrypted HTTP? What evidence is needed before assessing risk?
4. If Auth service uses HTTPS but Ingress skips cert checks, can you conclude upstream authentication is secure?

**Suggested Answers:** Browser->CDN and CDN->Ingress are two separate TLS sessions; Ingress->API uses plain HTTP. The browser directly verifies the CDN's certificate, not the Ingress certificate. Inspect route/ingress config, network scope, and internal encryption policy. The Ingress->Auth hop uses HTTPS, yet cert/hostname verification must be enabled to substantiate end-to-end authentication.

### Exercise 2: Debugging a CI TLS Alert

CI emits two results:

```text
curl https://app.example.test:
  Certificate verified: OK
  TLS version: TLSv1.3

Configuration review:
  proxy_pass https://order.internal.test:8443
  proxy_ssl_verify off
```

Question: Do these two results contradict each other? What must be fixed?

**Suggested Answer:** No contradiction. `curl` verified the TLS session from the runner to the public endpoint; proxy config shows the **proxy->order service** session disables upstream verification. Inspect the trust store, backend certificate, and SAN, enable verification, retest from the right network vantage point, and save evidence for both hops. Do not work around with `curl -k` or swap only the public certificate.

### Exercise 3: Assessing False Positive vs. Coverage Gap

A team reports: "ZAP found no TLS issues, so all services use mTLS." List at least four pieces of evidence to request.

**Hint:** hop diagram, termination points, deployed mTLS policies/manifests, peer identities and trust domain, probe/telemetry outputs from the service network, and list of uninspected endpoints/namespaces. **Zero alerts from public DAST does not prove internal mTLS.**

### Exercise 4: Building a Test Matrix

Build a table for a service with `web.example.test`, `api.example.test`, one ingress, and two internal services. Each row includes:

| Required Field | Contents |
|---|---|
| **Connection path** | Who connects to whom, over which protocol |
| **TLS termination point** | Component holding cert/private key or terminating the session |
| **Identity / trust** | Hostname/SAN, CA/trust store, mTLS if applicable |
| **Verification method** | SAST, IaC review, TLS probe, ZAP, integration test |
| **Evidence** | Cert chain, verify output, responses, live config |
| **Owner / status** | Assignee, PASS/FAIL/INCONCLUSIVE/N/A |

Mark **PASS** only for controls with evidence on the exact hop, build, and environment. Mark **N/A** with justification when a requirement does not apply, such as a non-TLS hop excluded by policy; never use N/A simply because access to test was missing.

## 11. Thinking Traps to Avoid

1. **"The browser shows a padlock, so all traffic is encrypted."** False: the browser validates only the TLS session it directly participates in.
2. **"We already have HTTPS to the backend, so certificate verification doesn't matter."** False: encryption does not authenticate the right peer if verification is skipped.
3. **"A CA-signed certificate means the hostname is right."** False: always check SANs and verification conditions.
4. **"TLS termination at ingress is a vulnerability."** Not by default; it is an architectural choice. Evaluate trust boundaries, data sensitivity, and downstream encryption requirements.
5. **"Enabling mTLS means authorization is handled."** False: service authentication does not replace API/resource-level authorization.
6. **"ZAP baseline reported zero TLS alerts, so all criteria pass."** False: passive tools check from one perspective; certificates, ciphers, and internal hops need dedicated checks.
7. **"`X-Forwarded-Proto: https` proves the client connection was encrypted."** False if clients can supply or spoof the header directly.
8. **"HSTS fixes an expired certificate."** False: HSTS enforces HTTPS via browser policy and never validates a broken certificate.

## 12. Checklist Before Concluding TLS Security

- [ ] Mapped every hop from client to backend and identified **TLS termination points** for each session.
- [ ] Verified **SAN/hostname, validity, trust chain, and live served certificate** at each relevant point.
- [ ] Evaluated **TLS versions, ciphers, and upstream verification config** against baseline.
- [ ] Documented any internal plain-HTTP hops, rationale for acceptance, or plan to migrate to HTTPS/mTLS.
- [ ] Checked HTTPS redirects, HSTS, `Secure` cookies, mixed content, and reverse-proxy URLs/headers.
- [ ] Restricted trust of `Forwarded`, `X-Forwarded-Proto`, and `X-Forwarded-For` to valid proxies.
- [ ] Separated SAST findings (intended code/config) from DAST/probes (running behavior).
- [ ] Recorded hostname, SNI, environment, build, timestamp, and vantage point of every test.
- [ ] Triaged alerts with evidence, classifying false positives or coverage gaps; never equated "0 alerts" with absolute safety.
- [ ] Added certificate expiry monitoring, post-deploy checks, and per-hop ownership to CI/CD and operations.

**Conclusion:** To understand TLS in web architecture, ask **"where does each TLS connection start, where does it terminate, who verifies whose identity, and what evidence proves it?"**. Certificates identify endpoints, while terminating TLS at CDN, ingress, or application determines actual encryption scope. SAST catches dangerous TLS API usage and configs in code; DAST and TLS probes verify behavior from a specific vantage point. Combining both with a trust-boundary diagram enables sound transport evaluation.

## Further Reading

- [RFC 8446 – The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446).
- [RFC 6797 – HTTP Strict Transport Security (HSTS)](https://www.rfc-editor.org/rfc/rfc6797).
- [OWASP Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html).
- [OWASP HTTP Strict Transport Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Strict_Transport_Security_Cheat_Sheet.html).
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/).
- [Mozilla Server Side TLS – server-side TLS configuration](https://wiki.mozilla.org/Security/Server_Side_TLS).
