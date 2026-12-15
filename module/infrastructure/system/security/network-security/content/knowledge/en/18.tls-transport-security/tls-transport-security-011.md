# HSTS and Connection Downgrade Prevention

> **Chapter:** TLS and Transport Security  
> **Module:** `SECURITY_NETWORK_SECURITY`  
> **Scope:** Protecting HTTP/HTTPS channels and TLS sessions within a defense-in-depth network architecture: DNS, firewalls, WAF/CDN, reverse proxies, VPNs, identity systems, intrusion monitoring, and cloud services.

## 1. What Do HSTS and Downgrade Prevention Solve?

**HTTPS** protects the confidentiality and integrity of HTTP content in transit via **TLS**, while enabling clients to authenticate the server's name via certificates when properly configured and verified. However, an HTTPS-enabled service **does not guarantee every visit starts and stays on a secure connection**.

A user might type **http://portal.example.com** or follow an old HTTP link. The server intends to return a **301/308 redirect to HTTPS**. If the initial request travels over plain HTTP, an on-path actor can intercept or alter the redirect before the browser ever establishes TLS. Weakening a connection path from HTTPS down to HTTP is commonly called **HTTPS stripping / SSL stripping**.

**HTTP Strict Transport Security (HSTS)** lets a website tell **supporting user agents**: for a specified duration, access this hostname exclusively via HTTPS and disallow bypassing TLS/certificate errors covered by HSTS. Once a valid HSTS policy is cached, the browser upgrades corresponding HTTP navigations to HTTPS **before sending an unencrypted request**.

**Connection downgrade prevention** spans more than HSTS. A transport path can be weakened at several layers:

- **HTTP → HTTPS:** requests start over HTTP or stay stuck on HTTP; HSTS mitigates this for supporting user agents.
- **Strong TLS → weak TLS:** client/server get forced into an older TLS version or unsafe fallback; requires protocol version limits, handshake rules, and anti-downgrade controls.
- **Inappropriate ciphers/features:** server/client enable obsolete cipher suites or disallowed algorithms; requires proper TLS configuration and validation.
- **Edge TLS yet plaintext to origin:** browsers have HTTPS, while CDN/WAF → application hops remain unprotected; HSTS does not encrypt that segment.
- **Mixed content or external links:** an HTTPS page loads HTTP assets or links to hosts lacking equivalent policy; the main page's HSTS does not shield external hostnames.

**Core point:** HSTS governs **client-side HTTPS usage policy for a hostname**, and does not replace modern TLS, valid certificates, DNS security, segmentation, firewalls, or application authentication.

### Learning Objectives

After this lesson, learners can:

1. Explain HSTS mechanics, header syntax, and browser HSTS state.
2. Distinguish **HTTP redirects, cached dynamic HSTS, HSTS preload**, and the “first visit” limitation.
3. Evaluate **`max-age`, `includeSubDomains`, `preload`**, rollout phases, and rollback constraints.
4. Distinguish **HTTP downgrade** from **TLS protocol downgrade**, understanding TLS 1.2/1.3 and fallback detection mechanisms.
5. Design HSTS properly across **CDN/WAF, load balancers, reverse proxies, origins**, alongside DNS, TLS certificates, and secure cookies.
6. Use read-only HTTP/TLS inspection tools safely, paired with test matrices across browsers, hostnames, and IPv4/IPv6.
7. Handle certificate errors, legacy subdomains, HSTS preload, CDN caches, reverse proxies, and policy drift.

## 2. Distinguishing HTTP, HTTPS, TLS, and HSTS State

| Component | Function | Limitation |
|---|---|---|
| **HTTP** | Application protocol exchanging requests/responses | Plain HTTP does not encrypt or authenticate servers by default |
| **HTTPS** | HTTP carried over a TLS-protected channel | Depends on TLS/certificate validation and the full path |
| **TLS** | Channel security protocol supporting peer auth and encryption | Does not decide whether a user is authorized for business data |
| **Server certificate** | Binds public key to domain identity under trust model | Holding a cert alone does not mean the app lacks bugs |
| **301/308 Redirect** | Tells client to move URL to HTTPS location | Redirects sent over HTTP can be tampered prior to TLS |
| **HSTS** | Client-cached policy enforcing HTTPS-only for a hostname | Non-supporting/unprimed user agents can still try HTTP |
| **HSTS preload** | List of HTTPS-mandatory hostnames bundled into browsers | Depends on preload program, client updates, and removal timelines |
| **Firewall/WAF** | Controls network flows or HTTP requests per policy | Cannot replace client-side TLS/certificate validation |
| **DNS/DNSSEC** | Resolves names and optionally verifies signed DNS data | DNSSEC does not force HTTP to become HTTPS |

### 2.1. HSTS Is Not a Server Redirect

With a standard **HTTP redirect**, the client must send an HTTP request to the server to receive instructions moving to HTTPS. With **active HSTS**, a policy-aware user agent **rewrites the URL to HTTPS locally before touching the network**.

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Browser unaware of HSTS
    participant N as HTTP network
    participant S as Website
    U->>N: GET http://portal.example.com
    N->>S: Initial HTTP request
    S-->>U: 301/308 Location: https://portal.example.com
    U->>S: TLS + GET https://portal.example.com
    S-->>U: HTTPS response + Strict-Transport-Security
    Note over U: Cache HSTS if policy valid
    Note over U,S: Next visit upgrades HTTP URL to HTTPS before network I/O
~~~

This diagram shows a **valid redirect**. If an attacker intercepts the first HTTP attempt, the client may **never reach the HTTPS response carrying HSTS**—which is why the **first-visit problem** matters.

## 3. SSL Stripping, HTTP Downgrade, and Limits of Redirects

Suppose **portal.example.com** supports HTTPS login, yet an old link begins with HTTP. An **on-path** attacker may try modifying or blocking the redirect on the unprotected HTTP hop. Users might land on an HTTP session and mistakenly assume safety unless they check URLs and warnings.

**Risk condition:** the user hits HTTP before the browser learns HSTS for that hostname, or uses a user agent ignoring HSTS. Never assume content was stolen without evidence; verify data paths and actual access logs to scope incidents.

### 3.1. Why “Always Redirect to HTTPS” Is Insufficient

1. The initial HTTP request still travels without TLS.
2. HTTP redirects can be intercepted before reaching the client.
3. Sensitive cookies or URLs can leak if the app ever issues plain HTTP requests.
4. Some non-browser clients ignore redirects or apply custom fallback logic.

**Combined defenses:** HTTPS by default, HTTP serving minimal redirects only where needed, HSTS on valid HTTPS responses, **`Secure`** cookies, strict certificate verification, and purging HTTP links from apps and docs.

### 3.2. HSTS Protects Only Hostnames in Scope

HSTS for **portal.example.com** does not automatically shield **login.other-example.net** or **api.example.org**. Whenever an app redirects to another domain or loads external assets, each hostname needs its own HTTPS/TLS policy review.

## 4. `Strict-Transport-Security` Syntax

A website advertises HSTS via an **HTTP response header** over a **properly authenticated HTTPS connection**:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

In this example:

- **`Strict-Transport-Security`** is the header name.
- **`max-age=31536000`** sets how many seconds the user agent remembers the policy from the last valid header—roughly **one 365-day year**.
- **`includeSubDomains`** extends the policy downward to all subdomains of the issuing hostname.

The **`preload`** parameter acts as a **signal of intent to join browser preload programs**, not a core HSTS directive causing browsers to preload automatically on sight:

~~~http
Strict-Transport-Security: max-age=63072000; includeSubDomains; preload
~~~

**`max-age` is not TLS certificate validity, DNS TTL, or HTML cache time.** It governs HSTS state retention at the user agent and refreshes upon receiving new valid HTTPS responses carrying the header.

### 4.1. Directives

| Directive | Effect | Operational Risk |
|---|---|---|
| **`max-age=N`** | Enables policy for *N* seconds from last valid receipt | Too large an *N* makes broken HTTPS configs slow to recover from website side |
| **`includeSubDomains`** | Applies policy to all names beneath the declared hostname | Can break legacy/dev/partner subdomains still on HTTP |
| **`preload`** | Opt-in signal for browser preload list registration | Grants no protection until accepted/shipped; removal is very slow |
| **`max-age=0`** | Requests clearing dynamic HSTS state for the sending hostname | Cannot override parent `includeSubDomains` or immediately clear baked-in preload |

### 4.2. Conditions for User Agents to Accept HSTS

Per the standard model, user agents store/refresh HSTS only when:

- The header arrives over a **secure HTTPS connection with verified server identity**.
- Header syntax and key parameters are valid.
- The hostname fits HSTS scope (normally a **DNS hostname**, not an IP literal).

**HSTS headers sent over plain HTTP are ignored.** If a server sends:

~~~http
HTTP/1.1 301 Moved Permanently
Location: https://portal.example.com/
Strict-Transport-Security: max-age=31536000
~~~

over an **unencrypted HTTP connection**, compliant browsers **ignore that header** as untrusted. HSTS must arrive on **valid HTTPS responses**.

### 4.3. Which Responses Should Carry HSTS?

Emit HSTS consistently across **appropriate HTTPS responses**, not just HTTP 200 homepages. A user's first hit may be an API 401, a 404 page, an HTTPS redirect, or a proxy-generated error page. Omitting the header on those HTTPS responses forfeits opportunities for clients to learn or refresh HSTS.

Configure it at **the right TLS endpoint** and prevent conflicting duplicate headers across CDN, WAF, reverse proxy, and application.

## 5. HSTS Scoping by Hostname and Subdomain

Suppose:

- **example.com**: apex website.
- **www.example.com**: frontend.
- **api.example.com**: API.
- **admin.example.com**: admin portal.
- **legacy.example.com**: old app without HTTPS.

### 5.1. Declared Only on One Subdomain

If **www.example.com** sends:

~~~http
Strict-Transport-Security: max-age=31536000
~~~

policy applies strictly to **www.example.com**. It **does not automatically cover `example.com` or `api.example.com`**.

### 5.2. Declared on Parent Domain with `includeSubDomains`

If **example.com** sends:

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

browsers aware of **example.com**'s HSTS enforce HTTPS across **example.com and all subdomains**, including multi-level subdomains. Thus **legacy.example.com** becomes unreachable over HTTP from those browsers if it lacks valid HTTPS.

~~~mermaid
flowchart TD
    P[example.com - HSTS + includeSubDomains] --> W[www.example.com]
    P --> A[api.example.com]
    P --> M[admin.example.com]
    P --> L[legacy.example.com]
    L --> X{Does legacy have valid HTTPS + cert?}
    X -- No --> F[HSTS client blocks HTTP fallback]
    X -- Yes --> OK[Clean HTTPS access]
~~~

**Parent HSTS stays active on children even if a child omits HSTS.** Sending **`max-age=0`** from a subdomain clears only its own dynamic entry, **never overriding an active `includeSubDomains` policy inherited from the parent**.

### 5.3. Delegated Domains

If an organization assigns subdomains to **partners, dev environments, webmail, or VPN-internal tools**, turning on `includeSubDomains` at the apex impacts those services too. Even names managed by third-party vendors under your namespace must enter **inventory** and testing plans.

### 5.4. HSTS with IP Addresses and Ports

Do not rely on HSTS for **IP-literal** URLs like `https://192.0.2.10`; browser/spec HSTS applies primarily to DNS hostnames. Nor is HSTS a **port-based firewall**: when upgrading HTTP URLs, port 80 normally maps to 443; if a URL specifies a **non-80 port**, HSTS rules handle port preservation while still requiring HTTPS. Services on non-standard HTTPS ports must be tested across target user agents.

## 6. Dynamic HSTS and the First-Visit Problem

**Dynamic HSTS** is policy learned by the browser from an HTTPS header during a valid visit. It protects **subsequent visits**, yet before first receipt, a client may still issue plain HTTP.

| Browser State | User Enters `http://example.com` | Primary Risk |
|---|---|---|
| **Unaware of HSTS** | May send HTTP prior to redirect | First-visit attack surface |
| **Cached valid HSTS** | Upgrades to HTTPS prior to network I/O | Relies on TLS/cert and compliant user agent |
| **Expired HSTS** | Reverts to normal HTTP URL handling | Server must keep serving HTTPS/HSTS |
| **In browser preload list** | Upgrades to HTTPS from the very first visit | Depends on browser/bundled list updates |
| **Client ignores HSTS** | Follows its own HTTP/redirect logic | HSTS cannot enforce HTTPS on this client |

### 6.1. First Visit Cannot Be Fixed by Headers Alone

A server cannot secure an **unauthenticated HTTP response** merely by tacking HSTS onto that HTTP response. You need either **an authenticated HTTPS channel** or pre-existing browser protections (preload, or browser HTTPS-First/HTTPS-Only modes) to avoid initial HTTP exposure.

When launching sites, always **publish HTTPS URLs** in emails, docs, QR codes, API docs, OAuth redirect URIs, and internal portals; avoid unnecessary HTTP entry points.

### 6.2. When HSTS Expires or Browser Data Clears

Users clear browser state, switch devices, install fresh browsers, or use non-HSTS clients. Dynamic HSTS **is not a permanent guarantee**; keep redirects and HTTPS rock-solid, while using preload where suitable to shrink first-visit exposure on supporting browsers.

## 7. HSTS Preload: Benefits, Prerequisites, and Operational Duty

**HSTS preload** is a mechanism where browsers ship a built-in list of HTTPS-mandatory hostnames. For preloaded names, clients **do not wait for a prior HTTPS visit** to enforce HSTS.

### 7.1. What Must Happen Before Considering Preload?

1. Inventory **all subdomains**, including auxiliary services, public dev/staging, old user portals, and partner-run hostnames.
2. Ensure **valid HTTPS across the apex and every subdomain in scope**, including error pages and redirects.
3. Maintain reliable DNS, certificates, TLS, and automated cert renewal; prepare for cert rotations and CA incidents.
4. Configure HTTP → HTTPS redirects and proper HSTS headers.
5. Check **submission requirements** of your target preload program (e.g., the list consumed by Chromium-based browsers).
6. Understand **inclusion and removal timelines** depend on browser review/release cycles—changes are never instant.

Preload programs often mandate **long `max-age` (e.g., at least one year), `includeSubDomains`, and the `preload` token**, plus redirect/HTTPS rules. **These are program criteria, not RFC 6797 requirements**, and may change; verify current rules on the submission site beforehand.

### 7.2. Having `preload` in the Header Does Not Mean Preloaded

~~~http
Strict-Transport-Security: max-age=63072000; includeSubDomains; preload
~~~

This header assists registration, yet **browsers do not preload a domain merely by spotting the `preload` token**. Program acceptance and browser list distribution are required. Meanwhile, **the `preload` token is not required for dynamic HSTS to work**.

### 7.3. Severe Operational Risk

An enterprise running **printer.example.com** internally over plain HTTP or **legacy.example.com** can break staff access in supporting browsers once the parent domain preloads with `includeSubDomains`. **Deleting the header at the apex will not fix it immediately**: browsers retain the compiled preload entry until updated through release pipelines.

### 7.4. Never Treat Preload Submission as a Quick Test

Preload only when the domain owner controls DNS, TLS, and subdomain lifecycles with **long-term** HTTPS commitment. Validate first with **short dynamic HSTS** on narrow hostnames and scale up gradually; never submit a production domain to preload just to see “if it works.”

## 8. Safe HSTS Rollout Roadmap

### Phase 0 — Inventory and Standardize HTTPS

Collect:

- Domains, subdomains, owners, DNS views, and HTTPS readiness per service.
- Remaining HTTP URLs across emails, pages, API clients, mobile apps, and docs.
- TLS certs, SAN/hostnames, CAs, auto-renewal, expiry alerts, and key management.
- TLS termination across CDN/WAF, load balancers, reverse proxies, and origins.
- Hostnames scoped to VPNs, private DNS, staging, or OT/IoT gear.
- Non-browser clients that may **ignore HSTS**, such as older HTTP libraries.

### Phase 1 — HTTPS and Redirects First, Short HSTS

Once HTTPS is verified, deploy HSTS with a short `max-age` and **without `includeSubDomains`** on the target hostname:

~~~http
Strict-Transport-Security: max-age=300
~~~

This **5-minute** sample minimizes damage if rollback is needed. Remember: during those 5 minutes, browsers that received it still enforce HSTS even if you strip the header; rollback is never instant for primed clients.

### Phase 2 — Increase Lifetime Based on Testing

Once HTTPS, cert renewal, APIs, caching, and user agents prove stable, raise carefully:

~~~http
Strict-Transport-Security: max-age=86400
~~~

Then advance to longer durations matching risk tolerance and policy, such as:

~~~http
Strict-Transport-Security: max-age=31536000
~~~

There is no mandatory “5 minutes → 1 day → 1 year” schedule. **Timing increases** should follow coverage metrics, live TLS errors, dependent apps, and rollback readiness.

### Phase 3 — `includeSubDomains` Once Namespace Is Ready

Only after **every subdomain** in scope supports valid HTTPS with owner sign-off, consider:

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

### Phase 4 — Consider Preload

When first-visit protection and long-term governance justify it, verify preload criteria and impact across the entire DNS namespace before submitting.

~~~mermaid
flowchart TD
    A[Inventory hostname + cert + TLS termination] --> B[HTTPS active and redirects tested]
    B --> C[Short HSTS max-age on target hostname]
    C --> D{Browsers/APIs/cert rotation/errors stable?}
    D -- No --> E[Fix TLS/HTTPS, keep max-age short]
    E --> C
    D -- Yes --> F[Increase max-age per policy]
    F --> G{All subdomains & delegated hosts HTTPS-ready?}
    G -- No --> H[Hold off on includeSubDomains]
    G -- Yes --> I[Consider includeSubDomains]
    I --> J{Preload needed with long-term ops capacity?}
    J -- No --> K[Maintain dynamic HSTS + monitoring]
    J -- Yes --> L[Evaluate/submit per preload program]
~~~

## 9. HSTS Rollback and What Cannot Be Undone Instantly

### 9.1. How `max-age=0` Works

If a website sends over a **valid HTTPS connection**:

~~~http
Strict-Transport-Security: max-age=0
~~~

compliant user agents clear **dynamic HSTS state** for that hostname. However:

- The client must **actually receive a valid HTTPS response carrying that header**.
- If HTTPS fails due to a certificate error, HSTS browsers **refuse click-through** to receive the clearing header.
- If the parent keeps **`includeSubDomains`**, child hosts remain bound by parent policy.
- If the domain sits in a **built-in preload list**, `max-age=0` **does not immediately remove it** from the browser's list.
- Offline or non-returning users never fetch the clearing header.

### 9.2. Why Rollback Must Be Planned Ahead

If a long `max-age` HSTS header goes out accidentally on a **legacy HTTP-only hostname**, ops cannot trivially revert to “plain HTTP” once browsers cache it. The reliable recovery path is usually **fixing HTTPS/certificates/TLS first**, instead of asking users to wipe browser state or disable security checks.

### 9.3. Incident Response Principle

**Never tell users to bypass certificate warnings, install untrusted CAs, or turn off HSTS to log in.** Restore valid hostnames/certificates, roll back broken proxy rules, and verify all endpoints in scope.

## 10. HSTS and TLS Certificate Checks

HSTS is meaningful only when **HTTPS is properly authenticated**. Browsers check the server certificate against trust models, including chain to an accepted trust anchor, validity window, hostname, purpose, and related policies.

### 10.1. Typical Failures

| Failure | Impact Under Active HSTS | Proper Fix |
|---|---|---|
| **Expired certificate** | Browser blocks HTTPS and forbids HTTP fallback | Renew and deploy valid certificate |
| **Wrong hostname / SAN** | Browser cannot verify destination | Issue cert covering active hostname |
| **Missing intermediate chain** | Clients without cache fail chain building | Configure full chain properly |
| **Untrusted CA** | TLS validation fails | Use valid CA; private PKI requires proper client trust governance |
| **Incompatible TLS version/cipher** | Fails prior to receiving updated HSTS | Fix negotiation and supported version policy |
| **Wrong SNI/virtual host** | Server returns another host's certificate | Inspect SNI, listeners, edge routing |
| **Skewed client clock** | Misjudges certificate validity window | Fix clock/NTP sync; never disable validation |

### 10.2. Why HSTS Blocks Click-Through on TLS Errors

For hostnames governed by HSTS, compliant user agents must forbid **users clicking past invalid-certificate warnings** as normal operation. This prevents on-path attackers from exploiting “proceed anyway” habits to undermine the connection.

**Note:** UI error screens differ by browser, yet sound policy never relies on users bypassing certificate errors. For internal domains sitting under a parent with HSTS `includeSubDomains`, govern **private PKI and client trust stores** cleanly.

### 10.3. HSTS Does Not Replace Certificate Lifecycle Management

Certificate issuance, auto-renewal, rotation, key protection, alerting, SAN audits, TLS testing, and CA incident plans remain mandatory. HSTS raises the stakes of HTTPS operations **without fixing bad certificates**.

## 11. How TLS Protocol Downgrade Differs from HTTP Downgrade

**HTTP downgrade** alters how clients choose HTTP vs. HTTPS URLs/protocols. **TLS protocol downgrade** occurs when client/server negotiate a weaker TLS version than they could and should use, sometimes via unsafe fallback logic or handshake interference.

### 11.1. Logic Example

Client and server both support TLS 1.3. Normal connections should negotiate TLS 1.3 (barring conflicting config/deployment limits). If a design uses **unchecked fallback to older versions** on handshake failures, an attacker may try triggering fallback to weaken security.

Conversely, if a legitimate server supports only TLS 1.2 while the client supports 1.2/1.3, negotiating TLS 1.2 **is not itself a downgrade attack**. Evaluate **actual capabilities, minimum policy, and tampering evidence**.

### 11.2. Three Defensive Pillars

1. **Disallow weak versions**: on modern web systems prefer TLS 1.3 and keep TLS 1.2 where compatibility demands; disable TLS 1.0/1.1 and old SSL per standards/risk review.
2. **Implement standard-compliant negotiation**: avoid ad-hoc fallback loops and use protocol-native downgrade-detection signals.
3. **Monitor handshake failures and negotiated versions**: track TLS version/cipher splits, legacy clients, post-deploy shifts, and middleboxes.

**HSTS does not pick TLS versions**, force TLS 1.3, or substitute for server TLS configuration.

## 12. TLS 1.2, TLS 1.3, and Anti-Fallback

### 12.1. Setting Minimum TLS Version

For most modern HTTPS services, enforce **TLS 1.2** minimum and prefer **TLS 1.3**, tailored to client compatibility and organizational standards. RFC 8996 deprecated TLS 1.0 and TLS 1.1 from modern use. Never rely on “browsers have HSTS” to leave TLS 1.0/1.1 active on the server.

### 12.2. `TLS_FALLBACK_SCSV`

**`TLS_FALLBACK_SCSV`** (RFC 7507) helps servers detect when a client performs an **intentional fallback below the server's highest supported version**, curbing certain inappropriate fallbacks in pre-TLS 1.3 ecosystems. It **does not replace minimum TLS version policies** or HSTS.

### 12.3. TLS 1.3 Downgrade Protection

RFC 8446 defines version encoding and **downgrade sentinels** inside server random when a TLS 1.3-capable server negotiates an older version under specified conditions. This helps clients catch certain handshake downgrade attempts.

**Limits:** both ends must implement properly; no single flag replaces handshake validation, allowed-version lists, and fallback controls. **Do not manually tamper with handshake bytes** as routine testing.

### 12.4. TLS 1.3 0-RTT Is Not a Downgrade

TLS 1.3 can support **early data (0-RTT)** in certain setups. That presents a **replay risk** for non-idempotent operations if mishandled—**distinct from HTTP stripping or TLS version downgrade**. Whenever 0-RTT is enabled, evaluate applications and anti-replay architecturally.

## 13. Cipher Suites, SNI, ALPN, and Channel Authentication

| Concept | Function | Why Never Confuse with HSTS |
|---|---|---|
| **TLS cipher suite** | Chooses channel protection algorithms per TLS version | HSTS does not select algorithms |
| **SNI** | Client signals server name during TLS handshake to pick vhost/cert | Wrong SNI returns wrong cert; HSTS cannot fix that |
| **ALPN** | Negotiates application protocol like HTTP/1.1, HTTP/2 | ALPN does not equal TLS downgrade |
| **TLS certificate validation** | Authenticates endpoint by hostname and trust chain | Must succeed for HSTS to be trusted |
| **mTLS** | Mutual authentication via certificates per policy | HSTS does not replace client authentication |
| **HTTP/3/QUIC** | Transports HTTP over QUIC with TLS 1.3 | Still needs HTTPS/origin policies and edge tests |

**Never treat HTTP/2 → HTTP/1.1 as a TLS downgrade.** Those application protocols have separate negotiation mechanics; check TLS version, protocol-shift cause, and client/server support.

### 13.1. Disabling Weak TLS Versions Without Breaking Services

Before raising minimum versions:

1. Measure **actual TLS version distribution** at edges/load balancers.
2. Identify legacy clients, their owners, and business criticality.
3. Test API/mobile apps, IoT devices, VPN clients, and custom internal tools.
4. Pilot changes in staging/canary with valid cert chains and SNI.
5. Scope unavoidable exceptions, **isolated onto dedicated hostnames/endpoints with expiry dates and compensating controls**, rather than weakening the entire website.

### 13.2. Separating Connection Failures from Attacks

Not every handshake failure or TLS 1.2 session signals tampering. Bad certs, no shared cipher, TLS inspection proxies, misconfigured firewalls, incompatible middleboxes, and old clients produce similar symptoms. Gather logs, baselines, network paths, and telemetry from both client and server.

## 14. HSTS at CDNs, WAFs, and Reverse Proxies

In live architectures, TLS often terminates in stages:

~~~mermaid
flowchart LR
    B[Browser] -->|HTTPS + valid cert| E[CDN / Edge WAF]
    E -->|Separately verified HTTPS| L[Load Balancer / Reverse proxy]
    L -->|TLS/mTLS per policy| A[Origin / Application]
    E -. HSTS response header to browser .-> B
    E -. WAF/TLS logs .-> S[SOC / SIEM]
    L -. Backend TLS logs .-> S
~~~

**Browsers see only the certificate and HTTP headers of the endpoint they directly connect to**, usually the CDN/WAF or public load balancer. Origin-emitted HSTS can be stripped, altered, or omitted on edge-generated error responses. Always inspect **actual external Internet responses**, not just app server configs.

### 14.1. Per-Layer Responsibilities

| Component | Required Duty | Risk |
|---|---|---|
| **DNS** | Point hostname to the right edge/endpoint | Pointing to wrong origin, WAF bypass, cert mismatch |
| **CDN/WAF** | HTTPS/TLS policy, HSTS on responses, redirects, certs | Edge HTTP mode, missing header, cross-region policy drift |
| **Load balancer** | Right listeners/TLS/certs and `X-Forwarded-*` trust boundary | Redirect loops or wrong scheme detection |
| **Reverse proxy** | Validated origin HTTPS when needed, header rules, clean redirects | Accepting spoofed client headers tricking app into assuming HTTPS |
| **Origin** | Upstream/app TLS auth, block direct-origin access | Uncontrolled plaintext inside internal/cloud segments |
| **Firewall/segmentation** | Permit only edge→origin; isolate management | Public origin bypasses WAF/CDN |
| **SOC/SRE** | Collect TLS/HSTS events, cert expiry, routing, availability | Telemetry blind spots or missing external synthetic checks |

### 14.2. Watch Every Hop's TLS

If Browser → CDN uses HTTPS while CDN → Origin uses plain HTTP over an untrusted network, the browser **cannot tell from HSTS** whether the downstream hop is safe. Require **HTTPS/mTLS and origin certificate validation** per threat model—never turn on origin HTTPS with cert validation disabled at the reverse proxy.

### 14.3. Headers Emitted at Multiple Layers

If CDN, WAF, and app all append **`Strict-Transport-Security`** with differing `max-age`, final responses may carry conflicting duplicate headers or overrides. Varying parser behavior makes effective policy unpredictable. Assign **one authoritative owner for HSTS at the TLS entrypoint**, or establish clean normalization and test post-proxy headers.

## 15. Intent-Based HSTS Configuration Examples (Vendor-Neutral)

### 15.1. Desired Policy

~~~yaml
# PSEUDOCODE: policy intent, not vendor syntax for CDN/Nginx/Apache.
https_transport_policy:
  hostname: "portal.example.com"
  owner: "Web Platform"
  tls:
    minimum_version: "TLS 1.2"
    prefer_tls_1_3: true
    validate_certificate_and_hostname: true
    origin_transport: "HTTPS validated where required"
  http:
    redirect_to_https: true
    never_accept_credentials_over_plain_http: true
  hsts:
    enabled: true
    max_age_seconds: 300
    include_subdomains: false
    preload: false
    emit_only_on_valid_https: true
    emit_on_https_error_responses: true
  cookies:
    secure_for_sensitive_sessions: true
    httponly_where_appropriate: true
    samesite_per_application_risk: true
  monitoring:
    check_external_edge_response: true
    detect_tls_version_regression: true
    alert_certificate_expiration: true
    audit_policy_changes: true
  rollout:
    canary: true
    rollback_plan: required
    include_subdomains_requires_owner_approval: true
~~~

### 15.2. Reverse Proxy Header in Nginx (Illustrative Snippet)

~~~nginx
# Place inside an HTTPS server block with valid listener, cert, and key.
# DO NOT treat as a complete production configuration.
add_header Strict-Transport-Security "max-age=300" always;
~~~

**Meaning of `always`:** in Nginx builds supporting it, this emits the header across error and non-200 status codes that plain `add_header` may skip. Check **Nginx `add_header` inheritance, location blocks, error handlers, and installed version**, because location-level `add_header` directives can drop server-level headers unexpectedly.

Never drop this line into an **HTTP server block** expecting browsers to cache HSTS. HSTS must arrive on **valid HTTPS responses**. And if a CDN sits in front of Nginx, verify what real browsers actually receive.

### 15.3. Never Bump `max-age` Before Testing

The snippet uses a short lifetime deliberately. Increase it along Section 8's roadmap only after QA. **Never paste `"max-age=63072000; includeSubDomains; preload"` onto a production domain** without a complete subdomain inventory.

## 16. HTTP → HTTPS Redirects and Reverse Proxy Loops

### 16.1. Proper Redirects

Requests to **`http://portal.example.com/path`** should redirect to HTTPS at the canonical hostname/URL without needlessly dropping context. **`301`/`308`** may fit depending on endpoint and HTTP methods; **`308`** preserves HTTP method and body per semantics, whereas historical clients handle `301` inconsistently across methods.

**Never send sensitive payloads over HTTP expecting a redirect to save them.** APIs/mobile apps should call HTTPS directly from the start—never POSTing passwords over HTTP awaiting a redirect.

### 16.2. Why Redirect Loops Happen

For example, a CDN terminates TLS then proxies to the backend over HTTP. Seeing plain HTTP, the backend redirects to HTTPS; the CDN forwards the next HTTPS hit back over HTTP, creating an infinite loop.

~~~mermaid
sequenceDiagram
    participant U as Browser
    participant E as CDN TLS endpoint
    participant O as Origin app
    U->>E: HTTPS GET /dashboard
    E->>O: HTTP request to backend (per config)
    O-->>E: 301 Location: https://portal.example.com/dashboard
    E-->>U: 301
    U->>E: HTTPS GET /dashboard again
    Note over E,O: Loops if backend keeps misreading scheme
~~~

**Fix:** standardize **trusted proxy headers**, scheme detection, and TLS hop architecture. Never trust **`X-Forwarded-Proto`** supplied by external Internet clients. Trusted edges/proxies must set or overwrite the header based on the verified incoming connection.

### 16.3. When `301`/`308` Gets Cached

Permanent redirects can be cached by browsers and proxies per policy. If the target hostname or path is wrong, rollback effects linger independently of HSTS. Always **verify location, HTTP methods, query parameters, canonical hostname, and cache behavior** before deploying wide redirects.

## 17. HSTS, `Secure` Cookies, and Mixed Content

### 17.1. Session Cookies

HSTS cuts browser plain-HTTP requests to known hostnames, yet session cookies must still be hardened properly:

~~~http
Set-Cookie: session_id=opaque-value; Secure; HttpOnly; SameSite=Lax; Path=/
~~~

Example only, not a session-token generation guide.

- **`Secure`:** browser transmits cookie only over secure connections per browser semantics.
- **`HttpOnly`:** blocks JavaScript from reading the cookie (does not alone stop all XSS/CSRF).
- **`SameSite`:** controls cross-site cookie transmission; choose per business workflow.

**HSTS does not replace `Secure`, `HttpOnly`, `SameSite`, CSRF defenses, or session governance.**

### 17.2. Mixed Content

An HTTPS page might attempt to fetch images, scripts, stylesheets, or sockets over HTTP. Modern browsers block or auto-upgrade some mixed content types differently depending on asset type and browser. Convert **all internal/partner URLs to HTTPS** and design appropriate Content Security Policy (CSP) rules.

Example policy **evaluated per application**—never paste untested:

~~~http
Content-Security-Policy: upgrade-insecure-requests
~~~

This directive instructs user agents to upgrade insecure subresource requests per CSP rules, **yet is not equivalent to HSTS** and does not shield all clients/contexts. Before enabling, audit for HTTP-only assets or exceptions.

### 17.3. WebSockets and APIs

HTTPS pages should use **`wss://`** for protected WebSockets; HTTP APIs should target **`https://`**. Never assume HSTS upgrades SDKs, native apps, or non-browser HTTP clients automatically. Custom HTTP clients need **dedicated HTTPS/TLS/certificate policies**.

## 18. DNS, DNSSEC, Captive Portals, and Misrouting

HSTS keys off **hostname**, while DNS supplies the IP address. If a resolver returns an unexpected IP via cache poisoning or hijacking, HSTS browsers still demand HTTPS and **validate the hostname certificate**. An unauthorized host lacking a valid cert fails TLS instead of being blindly trusted.

**Limits:** DNSSEC authenticates signed DNS records on validating resolvers, without replacing HSTS and TLS. Conversely, HSTS does not guarantee DNS accuracy and cannot defeat an attacker who controls certificate issuance or trusted client roots.

### 18.1. Public Wi-Fi and Captive Portals

Captive portals rely on OS connectivity probes detecting login walls. If a user visits an HSTS hostname while intercepted by a captive portal, browsers block the portal's fake HTTPS page. That is **intended security behavior**, though users may report “the website won't open.”

**Proper operations:** rely on OS-native captive portal detection; never instruct users to click past certificate errors on HSTS hostnames to sign onto Wi-Fi.

### 18.2. Private DNS and VPNs

A subdomain like **`admin.example.com`** might resolve only inside a VPN yet still inherit **`includeSubDomains`** from `example.com` in the browser. If that backend uses HTTP or an untrusted private-PKI cert, access breaks even when DNS and VPN work. Always **test via VPN clients** and enforce valid private-hostname TLS.

## 19. How HSTS Differs from WAF, IDS/IPS, and Network Defenses

| Layer | How It Helps Prevent Downgrade / Reduce Risk | Does Not Replace |
|---|---|---|
| **Browser HSTS** | Blocks HTTP navigations for known hosts, forces strict TLS errors | Edge → origin encryption or business authorization |
| **TLS 1.2/1.3 + cert validation** | Protects channel and stops several TLS downgrades | Stopping unauthorized API calls on valid TLS |
| **WAF/CDN** | HTTPS redirects, emits HSTS, filters edge requests | First-visit gap in unprimed browsers without preload |
| **Network firewall** | Restricts inbound/outbound flows, blocks direct-to-origin | Ensuring browsers reject invalid certificates |
| **VPN/mTLS** | Protects remote links and internal hops | Public web HTTPS or client app authorization |
| **DNSSEC/secure resolvers** | Protects DNS data integrity where supported | Requiring HTTP apps to use HTTPS |
| **IDS/IPS/NDR** | Spots on-path anomalies and certain policy drifts | Reading encrypted TLS payloads without lawful decryption |
| **Segmentation/Zero Trust** | Constrains paths and access to origin, backends, management | Browser HSTS enforcement |
| **Cert/key governance** | Preserves trustworthy TLS identity and limits key-leak impact | Content inspection or HTTP response security |

### 19.1. Unobserved Zones

Under TLS, passive network sensors see **IPs/ports and limited handshake metadata**, not HTTP headers, cookies, or bodies. HSTS arrives inside encrypted HTTPS responses; inspect headers at trusted termination points, app/proxy logs, or authorized client tools.

Never take “IDS raised zero alerts” as proof the server enforces the right TLS version or emits HSTS.

## 20. Safely Checking HSTS with `curl`

Run these read-only HTTP checks only against organization-owned or authorized test hostnames. Replace **`portal.example.com`** with your own authorized domain.

~~~bash
# Inspect headers actually returned by the HTTPS endpoint
curl --head --silent --show-error https://portal.example.com/

# Inspect HTTPS response on another endpoint (e.g., API or error route)
curl --head --silent --show-error https://portal.example.com/health

# Check HTTP redirect ONLY on authorized hostnames and send NO credentials
curl --head --silent --show-error http://portal.example.com/

# Follow bounded redirects without passing tokens/cookies
curl --head --location --max-redirs 5 --silent --show-error \
  http://portal.example.com/
~~~

**Two crucial limits:**

1. **`curl` is not a browser.** Reading the header does not prove user agents cached HSTS or preloaded it. `curl` HSTS caching depends on build flags and explicit configuration, not default behavior.
2. The first HTTP probe remains **plain HTTP**; never send passwords, cookies, access tokens, or sensitive data in redirect tests.

### 20.1. What to Cross-Check in Output

- Does the HTTPS response emit **one valid HSTS policy**, or multiple conflicting headers?
- Does **`max-age`** fit the current rollout stage?
- Were **`includeSubDomains`/`preload`** approved by owners?
- Does the header appear from the **CDN/WAF edge** and on non-200 HTTPS statuses?
- Does HTTP redirect cleanly to **the right HTTPS hostname/path** without loops?
- Are TLS and the certificate valid for the real destination hostname seen by clients?

## 21. Checking TLS Versions and Certificates with OpenSSL

Examples using **`openssl s_client`** to observe handshakes on authorized endpoints:

~~~bash
# Handshake with SNI and strict hostname/certificate validation
openssl s_client -connect portal.example.com:443 \
  -servername portal.example.com \
  -verify_hostname portal.example.com \
  -verify_return_error </dev/null

# Verify TLS 1.2 support per policy (if local OpenSSL supports)
openssl s_client -connect portal.example.com:443 \
  -servername portal.example.com -tls1_2 \
  -verify_hostname portal.example.com \
  -verify_return_error </dev/null

# Verify TLS 1.3 support per policy (if local OpenSSL supports)
openssl s_client -connect portal.example.com:443 \
  -servername portal.example.com -tls1_3 \
  -verify_hostname portal.example.com \
  -verify_return_error </dev/null
~~~

**Operational notes:**

- Local OpenSSL version and trust store shape outcomes. Missing local CAs fail checks **even when the server is fine**.
- Specify **SNI and hostname verification** accurately to avoid hitting the wrong virtual host.
- `s_client` is a TLS tool, **not a browser HSTS check**; TLS success never proves browsers cached HSTS.
- Authorized TLS 1.0/1.1 audits may fail **locally inside OpenSSL** due to client defaults, so one local failure alone never proves the server blocked those versions.
- Across multi-edge/region CDNs, testing one PoP does not prove uniform config everywhere.

### 21.1. When a Tested Server Supports Only TLS 1.2

A failed TLS 1.3 attempt followed by successful TLS 1.2 **does not prove a downgrade attack**: the listener may simply support up to 1.2. Which versions are permitted is a **security policy and compatibility** decision requiring log/routing/config checks on both ends.

## 22. Checking HSTS in Browsers and Operating Systems

### 22.1. Has the Browser Learned HSTS Yet?

Two browsers—or a normal profile vs. a fresh profile—behave differently due to **HSTS caches, preload lists, HTTPS-First modes, extensions, and enterprise policies**. Distinguish:

- **Is the response header emitted properly?**
- **Is the browser actively enforcing HSTS for that hostname?**
- **Is the hostname in that browser version's preload list?**
- **Does the client traverse a proxy/VPN/SSL inspection with a different trust store?**

Never turn off certificate verification to “test HSTS.” Use **Network/DevTools** and authorized test logs to see whether HTTP went onto the wire or upgraded internally, noting UI terms vary by browser version.

### 22.2. Windows PowerShell

~~~powershell
# Read header from HTTPS endpoint if supported by PowerShell/.NET
$response = Invoke-WebRequest -Uri "https://portal.example.com/" -Method Head
$response.Headers["Strict-Transport-Security"]

# Check client-resolved DNS for hostname
Resolve-DnsName portal.example.com
~~~

Some servers reject **`HEAD`** or omit headers present on GET. Use authorized GET when needed, avoiding printing/logging sensitive bodies. **PowerShell does not mirror browser HSTS policy**, as its HTTP client library behaves independently.

### 22.3. DNS, IPv4/IPv6, and SNI

When a hostname resolves to multiple IPv4/IPv6 addresses, edges or listeners may serve differing TLS/certs/HSTS. Never judge an entire fleet from one IP. Test via **real hostnames with SNI**, across regions/networks and critical endpoints.

## 23. Connection Downgrade Prevention Testing Matrix

Run tests on **owned or authorized environments** using non-sensitive URLs and test hosts. Separate **website behavior** from **browser-state behavior**.

| Test | Scenario | Expected Result |
|---|---|---|
| **T-01** | Primary site HTTPS | Valid cert/hostname, HSTS matches policy |
| **T-02** | HTTP to HSTS-unprimed hostname in test browser | Clean redirect to HTTPS, no credentials sent |
| **T-03** | HSTS-primed browser visits HTTP URL | Upgrades to HTTPS prior to network HTTP I/O |
| **T-04** | Valid HTTPS 301/302/308 | Header emitted if required by policy, no loops |
| **T-05** | HTTPS returns 401/404/5xx from edge/origin | HSTS does not vanish unexpectedly |
| **T-06** | Fresh client lacking dynamic HSTS | First-visit limit documented; preload checked if used |
| **T-07** | `www`, `api`, `admin`, and secondary hosts | Each hostname has valid TLS/cert and scoped policy |
| **T-08** | Parent domain `includeSubDomains` | All subdomains and delegated hosts are HTTPS-ready |
| **T-09** | Subdomain sends `max-age=0` under parent `includeSubDomains` | Does not falsely assume subdomain disables parent policy |
| **T-10** | Long `max-age` or preload planned | Clear owner, inventory, rollback, and formal approval |
| **T-11** | HTTPS across IPv4 and IPv6 | TLS/certs/headers uniform across listeners |
| **T-12** | Multi-PoP/region CDN/WAF | Consistent edge responses, no region missing HSTS |
| **T-13** | Redirects across multi-tier proxies | Zero loops; spoofed `X-Forwarded-Proto` ignored |
| **T-14** | Edge HTTPS → origin | TLS and hostname validated across hops per policy |
| **T-15** | Direct-to-origin access | Firewalls/identity block defined bypass paths |
| **T-16** | TLS 1.3 endpoint | Negotiates cleanly on supporting clients/servers |
| **T-17** | TLS 1.2 endpoint | Active only if permitted by policy; strong ciphers |
| **T-18** | TLS 1.0/1.1 or old SSL | Disallowed per modern policy, backed by server/audit proof |
| **T-19** | Wrong/expired cert in authorized lab | HSTS browser rejects, bars HTTP fallback |
| **T-20** | HTTPS page loads HTTP subresource | Fixed/blocked/upgraded per policy, zero unsafe mixed content |
| **T-21** | Session cookies | `Secure`, `HttpOnly`, `SameSite` per app risk; never over HTTP |
| **T-22** | Non-browser API/SDK | Enforces HTTPS/TLS directly, never relies on HSTS |
| **T-23** | Wi-Fi captive portal & private VPN subdomains | Preserves TLS trust; onboarding works cleanly |
| **T-24** | Cert renewal and rotation | Zero outages while HSTS is active |
| **T-25** | `max-age=0` in lab | Understands dynamic removal scope vs. preload/parent |
| **T-26** | Firewall/WAF/IDS rules post-TLS change | Legitimate services run; visibility/logs match expectations |
| **T-27** | HTTP/2, HTTP/3, WebSockets if used | Transports and HTTPS/WSS secure per platform capabilities |
| **T-28** | Proxy/cert policy rollback | Proven recovery without telling users to skip cert errors |

### 23.1. Deny Tests and Allow Tests

Seeing browsers upgrade to HTTPS isn't enough: verify **HTTP carries no sensitive data, TLS versions/ciphers meet policy, certificates are valid, and service SLIs hold**. Conversely, “HTTP failed to open” alone does not prove HSTS worked—port 80 might simply be closed, the host offline, or routing broken.

### 23.2. Limits on Testing with Live Users

Never tamper with real users' HSTS caches/profiles or inject certificate errors into production. Use **dedicated test hostnames** and isolated test profiles/devices to verify HSTS-primed vs. unprimed browser behavior.

## 24. Monitoring, Logs, and Anomaly Signals

### 24.1. Telemetry Sources

| Source | Useful Fields | Questions Answered |
|---|---|---|
| **CDN/WAF access logs** | Hostname, TLS version, edge status, redirects, policy version | Is edge enforcing HTTPS/redirect/HSTS policies? |
| **Reverse proxy/load balancer** | Listener, certificate, SNI, negotiated TLS, upstream | Any TLS mismatch or redirect loop at a hop? |
| **Origin server** | Upstream connections, TLS validation errors, app status | Is proxy–origin secure and available? |
| **Certificate manager** | SAN, expiry, issuer, rotation, key ID | Any imminent expiry or wrong-host cert risk? |
| **Browser/synthetic checks** | Redirects, HSTS header, cert validity, handshake, SLI | What do clients see from multiple vantage points? |
| **DNS monitoring** | A/AAAA, CNAME, edge routing, record diffs | Did any hostname bypass edge straight to origin or drift regions? |
| **Firewall/VPN/IDS** | Flow metadata, deny events, private endpoint reachability | Any unarchitected bypasses or unexpected paths? |
| **Change management** | HSTS `max-age`, policy diffs, cert deploys, WAF versions | Does an incident align with a deploy? |

**HSTS headers may not appear in network-layer logs** since responses are encrypted. Use **synthetic HTTPS fetches at clients or logs right at TLS termination** to inspect live headers.

### 24.2. Meaningful Alerts

- Public hostname serves **HTTPS without HSTS** despite policy mandate.
- Edge/region sends **`max-age=0`**, drops **`includeSubDomains`**, or adds `preload` outside change control.
- Spikes in **certificate errors**, SAN mismatches, impending cert expiry, or handshake failures.
- Spikes in **redirect loops, 3xx chains**, HTTP endpoints receiving credentials, or lingering HTTP URLs.
- Detection of **TLS 1.0/1.1** or unapproved ciphers on production endpoints.
- TLS policy drift between **IPv4/IPv6, edge/origin, or primary/backup listeners**.
- A backend falls back to plain HTTP or disables upstream cert checks.
- Subdomain under an HSTS parent fails HTTPS right after adding DNS records or switching providers.

### 24.3. Operational Metrics

- % of hostnames covered by HTTPS with valid certificates.
- % of hostnames returning compliant HSTS `max-age`/scope.
- % of subdomains owner-confirmed HTTPS-ready prior to `includeSubDomains`.
- Share of TLS 1.3/1.2 and out-of-policy versions per vantage point.
- Handshake/cert error rates; support tickets tied to HSTS-enforced browsers.
- Clean HTTP → HTTPS redirect rates with zero loops.
- Expiry/renewal monitoring health, latency, 5xx, and DNS/edge availability.

**Never count HSTS headers in server logs to claim which browsers cached the policy.** Servers have no single authoritative telemetry source for client browser HSTS caches.

## 25. Runbook: HSTS Rollout and TLS Hardening

### Step 1 — Verify Assets and Owners

Inventory domains, subdomains, certificates, DNS, endpoints, CDN/WAF/NGINX, API clients, VPN private zones, and app owners. Identify **which hostnames can adopt `includeSubDomains`** and which need standalone policies.

### Step 2 — Standardize Minimum TLS and Certificates

Enforce TLS 1.2/1.3 per policy, strip legacy versions/ciphers, configure SNI/cert chains, and automate renewal. Where mTLS/private PKI secures origins, verify trust stores and hostname checks at every hop.

### Step 3 — Fix All Internal HTTP URLs

Update internal links, API URLs, redirect targets, WebSocket URLs, images/scripts/CSS, OAuth callbacks, and docs to HTTPS/WSS. Keep HTTP redirects for legacy entry points while ensuring no secrets travel over HTTP.

### Step 4 — Pilot Short-Lived HSTS

Emit HSTS on HTTPS at the entrypoint with **short `max-age` and no `includeSubDomains`**. Verify via browsers and `curl`/`openssl`, including error pages, proxies, IPv4/IPv6, CDN edges, and API clients.

### Step 5 — Monitor and Ramp Up

Watch certificate failures, availability, redirect loops, misrouted local/mDNS names, and user reports on private subdomains or captive portals. Increase `max-age` via change control once stability is proven.

### Step 6 — `includeSubDomains`/Preload If Warranted

Proceed only after **a full-namespace inventory, sign-off on every delegated/legacy host, and long-term HTTPS commitment**. If preloading, follow registration steps knowing removal depends on browser release cycles.

### Step 7 — Regression and Maintenance

Re-run the test matrix after changes to **certificates, CDN/WAF, reverse proxies, DNS, minimum TLS versions, cloud LBs, VPN/private DNS, or server migrations**. Never treat HSTS as a set-and-forget project.

~~~mermaid
flowchart TD
    A[Inventory DNS/TLS/hostnames] --> B[HTTPS + certs + modern TLS]
    B --> C[Fix HTTP URLs + redirects]
    C --> D[Short HSTS max-age]
    D --> E[Browser + edge + origin + IPv6 tests]
    E --> F{Certs & services stable?}
    F -- No --> G[Fix TLS/headers/routes; planned rollback]
    G --> D
    F -- Yes --> H[Increase max-age per change control]
    H --> I{Subdomains ready?}
    I -- No --> J[Keep policy per eligible hostname]
    I -- Yes --> K[Consider includeSubDomains/preload]
    K --> L[Long-term monitoring & regression]
    J --> L
~~~

## 26. Incident Runbook: HSTS Blocks Application Access

### Initial Trigger

Users report **`admin.example.com`** abruptly became unreachable, with browsers showing certificate errors and refusing click-through. Shortly prior, the web team enabled **`includeSubDomains`** on **`example.com`**.

### Phase 1 — Isolate and Confirm

1. Record hostname, browser/version, DNS view (public/private/VPN), timestamp, and exact TLS error.
2. Confirm whether the **parent domain emits HSTS `includeSubDomains`/preload**.
3. Check whether the target endpoint has **valid HTTPS, matching cert SAN, chain/trust store, and TLS version**.
4. Compare responses across **CDN vs. private VPN paths**, IPv4/IPv6, redirects, and SNI.
5. Check whether sibling subdomains under the same parent policy are also affected.

### Phase 2 — Preserve Evidence

Save **policy version, change ticket, certificates, listener/proxy configs, authorized HTTP/TLS headers**, handshake errors, and DNS state. Never ask users for cookies, passwords, or private keys.

### Phase 3 — Safe Recovery

- **Prioritize fixing HTTPS/certificates on the subdomain** so HSTS browsers can connect safely.
- If the parent header was just mis-pushed **without preload**, evaluate updating parent policy per change control—bearing in mind **removing the header will not immediately clear primed browsers**.
- If preloaded, coordinate with domain owners and the preload program for removal if needed; **never promise instant effect**.
- If an internal app is impacted, provision managed private PKI/trust anchors cleanly onto corporate devices; never instruct users to ignore cert errors.
- Confirm CDN/edges and proxies aren't serving a wrong cert per SNI or location.

### Phase 4 — Verify and Postmortem

Test with **both fresh browser profiles and HSTS-primed profiles**, across VPN and Internet, over both IPv4/IPv6. Verify user-facing SLIs, cert renewal, login/APIs, and 3xx/4xx/5xx rates. Add mandatory **subdomain owner and TLS readiness reviews** before future `includeSubDomains` changes.

## 27. Deep-Dive Analysis Scenarios

### Scenario A — HTTPS + 301 Exists Yet First-Visit Risk Remains

**Facts:** user types `http://portal.example.com` in an unprimed browser. Server redirects to HTTPS and emits HSTS on the HTTPS response.

**Analysis:** after receiving the valid HTTPS response, subsequent visits are well protected. However, the first HTTP request traveled unencrypted. **Preload or user-agent HTTPS-first modes** reduce first-visit risk where supported; never treat “putting an HSTS header on HTTP” as a solution.

### Scenario B — HSTS Active Yet Browser Flags Insecure

**Facts:** HSTS header is present on the HTTPS site, yet browsers display certificate mismatch.

**Analysis:** HSTS does not validate bad certificates. Rather, HSTS browsers must refuse connection and disallow HTTP fallback. Fix **SNI, SAN, chain, DNS, or certificate rollout**, rather than disabling HSTS/TLS checks to hide the bug.

### Scenario C — CDN Uses HTTPS While Origin Is Unencrypted

**Facts:** browsers see valid HTTPS and HSTS; the CDN proxies to the origin over HTTP across a network where security forbids plaintext.

**Analysis:** Browser → CDN protection does not imply CDN → Origin protection. Enforce **origin-hop TLS, certificate validation, and direct-origin restrictions**, then audit logs and SLIs post-change.

### Scenario D — One Host Emits HSTS While Another Does Not

**Facts:** `www.example.com` sends HSTS yet `api.example.com` does not; apex has not turned on `includeSubDomains`.

**Analysis:** browsers caching `www`'s HSTS **do not apply it to `api`**. Audit each hostname individually or roll out parent policy once the namespace is ready; for non-browser API SDKs, enforce HTTPS directly in client code.

### Scenario E — `preload` in Header Yet Fresh Browser Still Sends HTTP

**Facts:** server sends long `max-age; includeSubDomains; preload`, yet a clean browser build lacks HSTS for that domain.

**Analysis:** the header alone does not mean the domain was **accepted and shipped** in the preload list. Verify listing status in the program and browser version; never cite the header alone as first-visit protection.

### Scenario F — `includeSubDomains` Breaks Internal VPN Systems

**Facts:** a management appliance runs only `http://router.mgmt.example.com`, while `example.com` enables HSTS `includeSubDomains`.

**Analysis:** HSTS-aware browsers upgrade the URL to HTTPS. Remediation requires **deploying HTTPS with valid certs/trust or re-architecting hostnames** with owners, never telling users to disable browser security.

### Scenario G — TLS 1.3 Test Fails While TLS 1.2 Succeeds

**Facts:** OpenSSL TLS 1.3 fails to connect while TLS 1.2 succeeds.

**Analysis:** the listener may only support 1.2, or middleboxes/proxies handle TLS 1.3 differently; do not jump to a protocol downgrade attack verdict. Inspect server configs, handshake logs, client version, SNI, and routes to classify.

### Scenario H — HTTPS Enabled Yet a Script Still Loads Over HTTP

**Facts:** browser blocks an HTTP third-party script on an HTTPS page.

**Analysis:** the main page's HSTS does not cover third-party hostnames. Switch the dependency to HTTPS, review CSP/SRI, or remove untrusted scripts; never downgrade the main site to HTTP to make the script run.

### Scenario I — Reverse Proxy Causes Redirect Loop After Enabling HTTPS-Only

**Facts:** CDN forwards HTTPS to proxy via HTTP; app sees HTTP scheme and redirects endlessly.

**Analysis:** this is a **scheme detection / trusted headers / hop TLS** bug, not a `max-age` bug. Fix proxy configuration and verify from real browsers; never re-open HTTP credentials to break the loop.

### Scenario J — Cert Renewed on One Edge While Another Serves Old Cert

**Facts:** users in one region connect cleanly while another hits cert errors on an HSTS domain.

**Analysis:** inconsistent certificate rollout across PoPs/regions or IPv4/IPv6 listeners. Audit every endpoint and certificate deployment pipeline instead of judging from one office `curl` run.

## 28. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| **“Having HTTPS stops SSL stripping.”** | Users can start on HTTP; HSTS/HTTPS-first/preload are needed. |
| **“A 301 redirect is as safe as HSTS.”** | First HTTP redirects can be tampered; HSTS is cached by browsers from HTTPS. |
| **“HSTS on HTTP responses is honored.”** | Compliant user agents ignore HSTS on insecure HTTP. |
| **“HSTS protects the very first visit in all browsers.”** | Dynamic HSTS has a first-visit gap; preload depends on browsers/programs. |
| **“Adding `preload` means preloaded.”** | Requires program acceptance and browser distribution. |
| **“`includeSubDomains` affects only `www`.”** | Covers all subdomain tiers under the parent, including delegated/legacy names. |
| **“Subdomain `max-age=0` disables parent HSTS.”** | Cannot override active `includeSubDomains` inherited from parent. |
| **“Removing the HSTS header clears browsers instantly.”** | Browsers retain state until expiry or valid clear; preload takes release cycles. |
| **“HSTS lets users click past cert errors so sites stay up.”** | HSTS makes user agents stricter on certificate errors. |
| **“HSTS mandates TLS 1.3.”** | HSTS enforces HTTPS only; TLS version comes from handshake negotiation/config. |
| **“TLS 1.2 always means downgrade attack.”** | May be the strongest mutually supported version per policy. |
| **“`TLS_FALLBACK_SCSV` replaces disabling old TLS.”** | Aids improper-fallback detection; never replaces minimum version policy. |
| **“CDN has HTTPS so origin is encrypted too.”** | TLS may end at the edge; verify edge–origin separately. |
| **“WAF/IDS see HSTS headers on every flow.”** | TLS hides HTTP headers where un-decrypted; check at termination or clients. |
| **“HSTS replaces DNSSEC or TLS cert validation.”** | Different mechanisms guarding different trust boundaries. |
| **“`Secure`/`HttpOnly`/`SameSite` cookies are unnecessary now.”** | HSTS never replaces cookie/session security. |
| **“One IP/`curl` test proves all CDN regions good.”** | Test multiple endpoints, IPv4/IPv6, browsers, and policy versions. |
| **“Checking 200 responses is enough.”** | Redirects and 401/404/5xx may drop or alter edge/proxy headers. |
| **“Internal hosts under a preloaded parent can still use HTTP.”** | Parent HSTS forces browsers to upgrade internal hosts to HTTPS too. |

## 29. HSTS and Connection Downgrade Prevention Checklist

- [ ] Maintain inventory of public/private hostnames, subdomains, delegated zones, owners, and data paths.
- [ ] All critical apps carry **valid HTTPS/TLS certificates** with matching SAN/hostnames and chains.
- [ ] Minimum TLS version/ciphers align with modern policy; no obsolete SSL/TLS left outside approved exceptions.
- [ ] HTTP endpoints serve minimal redirects only where needed; zero credentials/sessions over HTTP.
- [ ] HSTS emitted **only over valid HTTPS**, never relying on HTTP headers.
- [ ] `max-age` matches rollout phase, with one consistent final policy.
- [ ] HSTS emitted across key HTTPS responses including error and redirect pages per policy.
- [ ] Individual hostnames tested prior to enabling **`includeSubDomains`** on parent.
- [ ] All subdomains, delegated hostnames, legacy apps, and VPN hosts have managed HTTPS.
- [ ] Preload evaluated against program rules and **long-term** ops readiness, never tried casually.
- [ ] Team understands `max-age=0` does not clear parent HSTS and preload removal isn't instant.
- [ ] Certificate renewal, expiry alerts, key protection, and CA incident plans active.
- [ ] SSL/TLS verified across CDN/WAF, load balancers, reverse proxies, and origins.
- [ ] Edge → origin uses threat-model-appropriate TLS/identity checks, blocking direct-origin bypass.
- [ ] Accurate scheme detection/trusted headers; no loops from spoofed or faulty `X-Forwarded-Proto`.
- [ ] Sensitive cookies enforce `Secure`/`HttpOnly`/`SameSite` per app risk.
- [ ] HTML/API/WebSocket/subresource URLs use HTTPS/WSS; mixed content/CSP tested.
- [ ] Procedures cover testing TLS 1.2/1.3, SNI, ALPN, and disallowed versions/ciphers.
- [ ] Tests span IPv4 and IPv6, CDN PoPs/regions, and primary/backup listeners.
- [ ] Tested with HSTS-primed and unprimed browsers plus non-browser clients; never infer browser caching from `curl`.
- [ ] DNS, split DNS, captive portals, and private PKI/VPN function cleanly under HSTS.
- [ ] Test matrix covers HTTPS 200, redirects, 401/404/5xx, cert errors, and cert rotations.
- [ ] SOC/SRE monitor TLS versions, cert mismatches, redirect loops, and policy drift.
- [ ] HSTS/cert/config changes enforce owners, approvals, canary, rollback, and post-change checks.
- [ ] Never instruct users to bypass certificate errors or disable HSTS as a fix.

## 30. Self-Check Questions

**1. How does HSTS differ from an HTTP redirect?**  
Redirects come from the server after a client sends a request; if the first request is HTTP, an unprotected window exists. Browser-cached HSTS upgrades HTTP URLs to HTTPS prior to sending network traffic.

**2. Why doesn't enabling HSTS on HTTPS responses completely solve the first visit?**  
A browser lacking cached HSTS state may send HTTP before reaching the HSTS-bearing HTTPS page. Preload or browser HTTPS-first modes help close this gap where supported.

**3. What does `max-age=31536000` mean?**  
HSTS retention time of roughly one year from the last valid HTTPS header receipt—not DNS TTL or certificate validity.

**4. Which apps can `includeSubDomains` break?**  
Any subdomain beneath the parent, especially legacy or private-VPN systems lacking HTTPS/valid certificates or operated by third parties.

**5. Is adding `preload` to the header enough for new browsers to know the domain upfront?**  
No. It must be accepted by the preload program and shipped into target browsers.

**6. Can a subdomain sending `max-age=0` disable HSTS inherited from a parent's `includeSubDomains`?**  
No. It cannot override active parent policy, nor instantly remove a hostname from compiled preload lists.

**7. Does HSTS prevent all TLS downgrades?**  
No. HSTS stops HTTP downgrades for in-scope hosts; TLS version downgrades are mitigated by negotiation, minimum versions, and protocol mechanisms like `TLS_FALLBACK_SCSV`/TLS 1.3.

**8. Is negotiating TLS 1.2 always a sign of an attack?**  
No. If the server supports up to TLS 1.2, that can be normal per config. Evaluate policy, mutual capabilities, and tampering evidence.

**9. What will an HSTS-aware browser do if a certificate expires?**  
Refuse the insecure connection, disallowing HTTP fallback or user click-through that weakens HSTS policy.

**10. Why doesn't HSTS at a CDN prove the origin hop is secure?**  
Browsers speak TLS to the CDN, whereas CDN → origin is a separate connection. Authenticate/encrypt each hop per trust boundaries.

**11. Why doesn't `curl -I https://host` prove browsers cached HSTS?**  
`curl` sees only that response header; browser cache/preload state and `curl` behavior are separate.

**12. If an HTTPS page loads an HTTP script from another domain, can the main page's HSTS fix it?**  
Not automatically. Change the script URL to HTTPS and enforce appropriate CSP/mixed-content policies for that hostname.

**13. Should an API rely on an HTTP 301 redirect when POSTing a password in the body?**  
Never send credentials over HTTP waiting for a redirect. Clients must call HTTPS upfront; redirects cannot shield data exposed in the initial HTTP request.

**14. When enabling HSTS triggers a redirect loop, which layer should you check?**  
Inspect TLS termination, trusted proxy headers, scheme detection, redirect logic across CDN/LB/origin, and per-hop paths—not just `max-age`.

**15. Why shouldn't you enable `includeSubDomains` and preload across a whole domain on day one?**  
Because every subdomain and delegated hostname must be HTTPS-ready, any cert mistake causes wide outages, and preload removal is slow.

## 31. References

- [RFC 6797 — HTTP Strict Transport Security (HSTS)](https://www.rfc-editor.org/rfc/rfc6797): defines HSTS policy, `max-age`, `includeSubDomains`, and user-agent behavior.
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446): TLS 1.3 negotiation and anti-downgrade mechanisms.
- [RFC 7507 — TLS Fallback Signaling Cipher Suite Value (SCSV)](https://www.rfc-editor.org/rfc/rfc7507): helps detect improper fallbacks to lower TLS versions.
- [RFC 8996 — Deprecating TLS 1.0 and TLS 1.1](https://www.rfc-editor.org/rfc/rfc8996): status of legacy TLS versions.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP semantics, redirects, and status codes.
- [RFC 6066 — Transport Layer Security (TLS) Extensions](https://www.rfc-editor.org/rfc/rfc6066): SNI and related TLS extensions.
- [RFC 7301 — TLS Application-Layer Protocol Negotiation Extension](https://www.rfc-editor.org/rfc/rfc7301): ALPN.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265): cookies and `Secure`/`HttpOnly` attributes.
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Strict-Transport-Security): header explanation and browser deployment notes.
- [HSTS Preload List Submission](https://hstspreload.org/): preload program details and requirements; always check current rules.
- [NIST SP 800-52 Rev. 2 — Guidelines for the Selection, Configuration, and Use of TLS Implementations](https://csrc.nist.gov/pubs/sp/800/52/r2/final): selecting secure TLS versions and configs.
- [OWASP Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html): TLS, HTTPS, and transport security practices.

**Remember:** HSTS stops **policy-aware user agents** from dropping HTTPS down to HTTP and enforces strict handling of certificate errors for hosts in scope. True protection requires combining **HTTPS-first design, staged dynamic/preload HSTS, TLS 1.2/1.3 with strict certificate validation, sound CDN/WAF/reverse-proxy/origin configs, subdomain governance, and monitoring**. Never confuse **redirects with HSTS**, **HSTS with TLS protocol downgrade protection**, or **edge HTTPS with full-path encryption**.
