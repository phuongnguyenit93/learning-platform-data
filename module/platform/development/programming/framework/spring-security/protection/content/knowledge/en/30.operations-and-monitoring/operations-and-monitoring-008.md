# Assessing Domain, Subdomain, and TLS Infrastructure Changes

Changing a domain or placing a Spring Security application behind a new CDN, load balancer, reverse proxy, API gateway, or TLS termination endpoint is often described as an infrastructure task: update DNS, provision certificates, and adjust proxy config. Yet for applications relying on **session cookies, CSRF, CORS, CSP, HSTS, OAuth2/OIDC login, logout, and authorization**, hostnames and TLS topology form **part of the security boundary**. The fact that a website still loads over HTTPS does not prove every authentication, browser, and internal connection flow remains intact.

This lesson belongs to the **Operations and Monitoring** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. Its goal is to turn a domain/TLS change into a **risk-managed change backed by regression testing, observability, and a recovery plan**, instead of flipping DNS and waiting for user bug reports.

**Running scenario:** the DocumentHub record-management system has a browser UI using session cookies and CSRF tokens, an SPA API, a mobile Bearer API, OIDC login, partner webhooks, and an outbound Java `WebClient` service. The company is migrating:

| Component | Before Change | After Change |
| --- | --- | --- |
| Frontend UI | `https://portal.old-example.test` | `https://app.new-example.test` |
| Browser API | `https://api.old-example.test` | `https://api.new-example.test` |
| Identity provider callback | `/login/oauth2/code/company` on old host | Registered callback on new host |
| Public ingress | NGINX terminating TLS on app host | CDN/WAF → TLS load balancer → Spring |
| Internal API hop | Proxy → app on a private network | Load balancer → app over internal TLS if policy requires |
| File downloads | Separate host on old domain | New host/URL with separate download and cache policies |

The `*.example.test` hostnames are illustrative examples; production environments must use real DNS and certificates. This lesson does not assume subdomains of the same organization always share the same trust level. It also separates **changing hostnames** from **changing the authentication model**: combining both at once multiplies the variables needing testing.

## 1. Learning Outcomes

After completing this lesson, you will be able to:

1. Distinguish **origin**, **schemeful site**, hostname, registrable domain, DNS name, certificate SAN, SNI, and HTTP `Host`/`:authority`.
2. Inventory every domain/subdomain dependency across browsers, Spring Security, identity providers, partners, and internal services.
3. Assess impacts on cookie `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, `__Host-`/`__Secure-` prefixes, cookie sessions, and CSRF tokens.
4. Migrate CORS origin allowlists cleanly, including preflight and `Vary`, without using wildcards or unvalidated origin reflection.
5. Understand HSTS at the hostname level, `includeSubDomains`, `preload`, and the risks when migrating or rolling back non-HTTPS-ready subdomains.
6. Inventory absolute URLs, OAuth2/OIDC redirect URIs, SAML ACS/logout endpoints, callbacks/webhooks, email links, and CSP `connect-src`/`frame-ancestors`.
7. Verify certificate SANs/chains, expiry, SNI, hostname verification, TLS policies, mTLS where required, and TLS integrity across proxy hops.
8. Distinguish trusted proxy configuration from client-supplied HTTP headers, preventing host-header/open-redirect and forwarded-header spoofing.
9. Implement Spring Security Servlet and Reactive examples that preserve auth/CSRF/CORS/headers after migration.
10. Build a **regression test matrix** spanning DNS/TLS through browsers, `MockMvc`/`WebTestClient`, real HTTP clients, OIDC login, logout, uploads/downloads, and WebSockets.
11. Build monitoring for DNS, certificate expiry, TLS handshakes, origin mismatches, redirect loops, cookies, CSRF/CORS 403s, and authentication failures.
12. Author a canary plan, dual-domain overlap strategy, safe rollback plan, and identify when immediate rollback is impossible due to HSTS/cookie/identity-provider state.

## 2. Changing a Hostname Changes the Security Boundary

Target topology illustration:

```mermaid
flowchart LR
    U["Browser / mobile client"] --> DNS["DNS resolver"]
    DNS --> EDGE["CDN / WAF"]
    EDGE --> LB["TLS load balancer"]
    LB --> APP["Spring Security app"]
    APP --> DB["Database / sessions"]
    APP --> IDP["OIDC identity provider"]
    APP --> OBJ["Private object storage"]
    APP --> PARTNER["Outbound partner API"]
    PARTNER --> APP
    subgraph "Domain and TLS boundaries"
       DNS
       EDGE
       LB
    end
```

A change like `portal.old-example.test` → `app.new-example.test` can alter:

- **Browser origin:** which origin JavaScript fetches from/to, which origins CORS permits, and local storage or service worker scopes.
- **Cookie reachability:** whether host-only or `Domain` cookies are still sent, or blocked by `SameSite`/`Secure`.
- **Session continuity:** whether existing session IDs remain usable on the new host, or whether re-login must be intentionally triggered.
- **CSRF:** whether the token repository and frontend token-fetching/sending flow still align, and whether CSRF cookies are readable from the frontend origin.
- **Login callbacks:** which URIs the identity provider trusts, and how OAuth2 `state`/`nonce`/correlation persist across browser sessions.
- **HTTPS guarantees:** whether certificates are valid for the new SNI/hostname, whether edge-to-origin verifies certificates, and whether old/new infra differ in TLS policy.
- **HSTS:** whether old/new parent domains emit `includeSubDomains` or `preload`, and whether HTTP fallback/rollback remains feasible.
- **HTTP headers:** whether CSP `connect-src`/`form-action`, `frame-ancestors`, CORS, `Referrer-Policy`, and cross-origin isolation align with new hosts.
- **Outbound/partner trust:** webhook URLs, signed callback endpoints, mTLS SAN/hostname checks, and partner or corporate firewall allowlists.
- **Operations:** log domains, rate-limit keys, canonical redirects, SEO, DNS TTLs, monitors, incident runbooks, and alert ownership.

**Crucial takeaway:** "A record/CNAME cutover succeeded" is DNS evidence, **not** proof that cookies, CORS, CSRF, OIDC, TLS, and authorization all work.

### 2.1. Classify the Change Before Executing

| Change | Primary Risk | Key Test |
| --- | --- | --- |
| Move `app.example.test` to a new server, same host | TLS chain, trusted proxy, origin IP, sticky sessions | Handshakes, cookies/sessions, forwarded headers, health |
| `app.example.test` → `portal.example.test` | Different origin, possibly same site | Host/domain cookies, CSP, CORS, SSO callbacks |
| `app.example.test` → `app.example.net` | New site/registrable domain | `SameSite`, cookie scope, re-login, redirect allowlists |
| Add an API subdomain | CORS, preflights, cookies/CSRF | Browser fetch with credentials, `OPTIONS`/POST |
| Move TLS termination to CDN | HSTS/secure scheme, forwarding, origin TLS | HTTPS redirects, certificates, proxy trust |
| Enable HSTS `includeSubDomains` | Legacy subdomains forced onto HTTPS | Full subdomain inventory, browser tests |
| Enable HSTS preload | Long-term browser ecosystem commitment | Preload criteria, hard rollback, domain governance |
| Swap wildcard certificate | SAN matching, key exposure, SNI routing | TLS handshake per hostname |
| Change IdP or redirect host | Login state/nonce/callback and token validation | End-to-end OIDC/SAML, logout |
| Change download/upload hostname | Cookies, CORS, caching, browser MIME policy | Private file authz, redirects, `Content-Disposition` |

Do not bundle a migration from session cookies to stateless Bearer tokens with a domain change if rollouts can be separated; the two changes carry different CSRF assumptions.

## 3. Origin, Site, Hostname, and Cookie Scope Are Not Identical

A web page's **origin** is defined by scheme, hostname, and port. `https://app.example.test` and `https://api.example.test` are **cross-origin**, even though they may be **same-site** for `SameSite` cookies.

**Schemeful site** considers both scheme and registrable domain per public-suffix rules; switching `https` to `http` changes the site context as well. Never assume `example.co.uk` has registrable domain `co.uk`: understand the Public Suffix List and canonical host boundaries where needed.

| URL Pair | Same Origin? | Potentially Same Site? | Key Consequence |
| --- | --- | --- | --- |
| `https://app.example.test/a` and `https://app.example.test/b` | Yes | Yes | CORS unnecessary for same-origin fetch |
| `https://app.example.test` and `https://api.example.test` | No | Yes | CORS still required; `SameSite` differs from CORS |
| `https://app.example.test` and `http://app.example.test` | No | Not under schemeful site | TLS/HSTS/`Secure`/`SameSite` behavior |
| `https://app.example.test` and `https://app.example.net` | No | Usually no | Cross-site cookies/CSRF/SSO require review |
| `https://app.example.test` and `https://app.example.test:8443` | No | Potentially yes | CORS/redirect ports must be accounted for explicitly |

### 3.1. Host-Only Cookies vs Domain Cookies

A server returns:

```http
Set-Cookie: JSESSIONID=<opaque-value>; Path=/; Secure; HttpOnly; SameSite=Lax
```

When the **`Domain` attribute is omitted**, the cookie is **host-only**, sent strictly to the host that set it per user-agent rules. A cookie created on `portal.old-example.test` **does not automatically move** to `app.new-example.test` merely because both belong to one company.

Conversely:

```http
Set-Cookie: SHARED_SESSION=<opaque-value>; Domain=example.test; Path=/; Secure; HttpOnly; SameSite=Lax
```

A `Domain` cookie (when valid under public-suffix rules) can be sent to subdomains under that domain, widening both sharing **and** the blast radius of compromise or subdomain takeover. **Never broaden `Domain` just to fix a login failure** without evaluating trust across every subdomain.

### 3.2. SameSite Does Not Replace CORS or CSRF

- `SameSite` restricts when the **browser sends cookies** by site; it does not control which origin's JavaScript can read responses.
- **CORS** applies by **origin** to browser cross-origin fetches, responses, and preflights.
- **CSRF** protects unsafe browser requests carrying ambient credentials per threat model; `SameSite=Lax` cookies are defense in depth and should not be assumed to replace tokens.
- `HttpOnly` prevents JavaScript from reading session cookies directly, yet XSS running on the same origin can still send requests carrying cookies.
- `Secure` restricts cookie transmission to secure channels per user-agent behavior; it does not prove proxy-to-backend TLS is safe.

### 3.3. Cookie Prefixes to Reduce Broad-Domain Risk

When a host-only session cookie is needed, consider prefixes per browser support:

```http
Set-Cookie: __Host-DHSESSION=<opaque-value>; Path=/; Secure; HttpOnly; SameSite=Lax
```

The rule for `__Host-` is that the cookie must carry `Secure`, `Path=/`, and **no `Domain`**. It helps mitigate certain broad-scope/subdomain interference risks, yet does not replace server-side session validation, origin authorization, or XSS defenses.

**Note:** Renaming framework session/cookie IDs requires consistent configuration across app instances and reverse proxies; never add a prefix in an example and assume the backend automatically reads the new name.

## 4. Complete Inventory Before Changing DNS

Build an **operational inventory** for every hostname and URL (conceptual template below):

| Resource Type | Questions to Verify | Typical Owner |
| --- | --- | --- |
| Public DNS | A/AAAA/CNAME/ALIAS, TTL, DNSSEC if used, DNS zone owner? | DNS/platform |
| TLS certificate | SAN, issuer/chain, private-key management, expiry, auto-renewal? | Platform/security |
| CDN/WAF | Origin host, cache key, custom hostname, redirects, WAF/rate, TLS mode? | Edge/platform |
| Load balancer | Listeners, SNI map, health paths, backend TLS, forwarded headers? | SRE/platform |
| Spring application | External base URL, allowed hosts, CORS, CSRF, cookie config? | Backend |
| Frontend | CSP, `fetch` API base URL, WebSockets, service workers, assets? | Frontend |
| Identity provider | Exact redirect URI, logout callback, issuer, client registration? | Identity team |
| Mobile clients | Pinned hosts/certificates if any, deep links, API base URL? | Mobile |
| Webhook partners | Registered callback endpoints, signature validation, IP/network policies? | Integration |
| Emails/templates | Password-reset links, verification URLs, signed links, image assets? | Product/backend |
| OAuth state/session | Cookies across redirects, `SameSite`, secure scheme, session store? | Security/backend |
| Downloads/storage | Signed URL host, CDN/private cache, `Content-Disposition`, CORS? | Storage/backend |
| Observability | Synthetic monitors, certificate expiry alerts, logs, dashboards? | SRE |
| Ops/runbooks | DNS rollback, disaster recovery domain, incident contacts? | SRE/security |

### 4.1. Do Not Inventory Only Frontend-Visible URLs

Frequently overlooked hidden URLs:

- `redirect_uri`s registered with OIDC providers; SAML ACS/SLO callbacks.
- Password-reset and email-verification links built from request `Host` vs configured base URL.
- Swagger/OpenAPI `servers`, API SDK base URLs, callback URLs inside mobile apps.
- CSP source lists, `form-action`, `frame-ancestors`, `connect-src`, WebSocket endpoints.
- CORS allowed origins, CSRF cookie domains/paths, and custom cookie/header naming.
- Payment callbacks, webhooks, pre-signed upload/download origins, and CDN storage aliases.
- URLs persisted in databases, queued jobs, or notifications generated **before cutover**.
- Hardcoded URLs in partner allowlists, corporate firewalls, and mTLS SAN checks.
- Service mesh routing, health checks, readiness probes, and tracing collector hosts.
- SSO `post_logout_redirect_uri` and provider-specific allowed origins.

Avoid forcing unscheduled user logouts or session drops solely because infrastructure swapped domains without assessing impact.

## 5. DNS, Subdomain Ownership, and Takeover Risks

DNS resolves hostnames to infrastructure; DNS **does not prove** a SaaS/CNAME target remains under company control.

### 5.1. Dangling DNS Record Risks

Suppose a CNAME `legacy.example.test` still points to a decommissioned cloud app. Depending on the provider, an external actor can re-claim that target resource and serve content under your organization's hostname (subdomain takeover). Consequences include:

- Serving phishing pages or scripts on a trusted subdomain.
- Cookie scope conflicts / cookie tossing where broad `Domain` cookies exist.
- Abuse of overly broad `*.example.test` CSP allowlists or OAuth allowed origins.
- Redirects, email verification, or password resets trusting the hijacked subdomain.
- Certificate issuance or content hosting under an organizational host depending on DNS/cloud controls.

**Mitigations:** verify resource existence and ownership before pointing DNS; clean up records upon decommission, keep an ownership inventory, use cloud domain verification, and avoid wildcard trust. Never grant wildcard CORS/CSP across all subdomains if any subdomain has weaker governance.

### 5.2. DNS TTL Does Not Guarantee Simultaneous Client Migration

Lowering DNS TTL ahead of cutover shrinks cache duration in some resolvers, yet:

- Some clients/proxies apply custom cache overrides.
- Existing TCP/TLS connections can continue hitting old IPs.
- CDN propagation and load balancer health states follow their own timelines.
- Mobile apps or SDKs may pin hosts/IPs/certificates.
- DNS `AAAA`/IPv6 records may still point to old infra even after `A` records change.
- DNSSEC/CAA and certificate issuance follow separate lifecycles.

Therefore **keep legacy ingress running in a controlled way** during the transition window or explicitly decide when the old host can be shut off; never treat one successful `nslookup` as migration complete.

### 5.3. CAA and Certificate Transparency as Operational Signals

DNS CAA records restrict which Certificate Authorities may issue certificates for a domain per issuance policy; Certificate Transparency (CT) logs help spot unexpected certificate issuance. Neither replaces private-key management, certificate renewal, or DNS ownership protection.

Set alerts for suspicious certificate issuance, new subdomains, dangling CNAMEs, and DNS changes lacking a change ticket where your organization has monitoring visibility.

## 6. Certificates, SANs, SNI, and TLS Termination

When a client connects to `https://api.new-example.test`, hostname verification requires a certificate matching the connected host, typically via **Subject Alternative Name (SAN)**. A certificate valid only for `api.old-example.test` is not valid for the new host.

### 6.1. SNI and Hostname Verification

TLS clients typically send Server Name Indication (SNI) so the server/CDN picks the right certificate/virtual host. **SNI is not a user identity**, and clients can select or spoof SNI; infrastructure must align listeners, HTTP `Host`/`:authority` routing, and certificate mappings.

- Check SANs for **every hostname**: frontend, API, downloads, auth callbacks, uploads, and admin if exposed.
- A wildcard `*.example.test` typically covers **one subdomain level** under `example.test`, **not** the apex `example.test` or `a.b.example.test`.
- A single wildcard certificate expands blast radius if its private key leaks and is shared widely; consider splitting certificates along service boundaries.
- Never disable client hostname verification to work around certificate mismatches.
- Check certificate chains/intermediates; browsers may cache intermediates differently from CLI tools or mobile OSes.
- Verify certificate renewal with DNS/HTTP challenges and DNS update permissions after changing CDNs.

### 6.2. Multi-Hop TLS Topology

```mermaid
flowchart LR
    C["Browser / mobile"] -->|"TLS A"| E["CDN / WAF"]
    E -->|"TLS B or private link"| L["Load balancer"]
    L -->|"TLS C if policy requires"| A["Spring app"]
    A -->|"TLS D"| I["Identity provider / partner"]
```

"HTTPS is enabled" is an **incomplete statement** unless you specify the hop:

1. Client → CDN: public certificate and hostname verification.
2. CDN → load balancer/origin: origin TLS mode, certificate verification, and provider policy.
3. Load balancer → Spring: plaintext inside a trusted private network vs TLS/mTLS per risk; if end-to-end encryption is mandated, never drop this hop.
4. Spring → Identity Provider/partner: Java TLS truststore, hostname validation, proxy/mTLS policies.

A "Flexible" CDN mode terminating HTTPS at the edge while talking HTTP to the origin **is not equivalent to verified edge-to-origin TLS**. Pick the right TLS mode and validate origin certificates rather than encrypting only one leg.

### 6.3. Common Failures After TLS Migration

| Symptom | Hypothesis | Verification |
| --- | --- | --- |
| Browser reports certificate mismatch | SAN missing new host, wrong virtual host | SNI/certificate chain per hostname |
| 502 after enabling origin HTTPS | LB sends HTTP to wrong port or untrusted origin CA | Proxy upstream TLS logs, origin health |
| App loops HTTP ↔ HTTPS redirects | App misreads scheme after TLS termination | Trusted `X-Forwarded-Proto`/`Forwarded` and redirect config |
| HSTS absent | Spring sees insecure request or header placed on wrong response | Verify at public HTTPS ingress |
| Mobile SDK fails while browsers work | Different OS trust store, certificate pinning, chain/ALPN | Test mobile/SDK, chain & pin policies |
| One host works, another serves default cert | Missing SNI listener mapping | Check each hostname + edge config |
| WebSocket/SSE drops | Proxy idle timeout, upgrade, or HTTP/2 config | Network integration with real protocol |
| Login callback uses `http://` | Wrong external base URL / forwarded scheme | OIDC redirect URI and request scheme |

All cipher/protocol parameters must follow current infrastructure baselines and client support; never hardcode an obsolete cipher list in lesson material. TLS 1.2/1.3 is the modern target, subject to mobile/partner ecosystem and enterprise policy checks.

## 7. HSTS: Hostname-Scoped Browser Policy and Rollback Challenges

`Strict-Transport-Security` (HSTS) instructs HSTS-aware user agents to access a host strictly over HTTPS for `max-age` seconds. Once a browser caches HSTS for an old host, a DNS rollback or HTTP redirect **cannot arbitrarily erase that browser memory**. That is why HSTS must be evaluated **before** changing domains or expanding subdomains.

### 7.1. Three Rollout Levels to Distinguish

```http
Strict-Transport-Security: max-age=300
```

A short value can be used during a limited verification phase (per policy and environment). Once every host/hop is confirmed:

```http
Strict-Transport-Security: max-age=31536000
```

For organizations **with full control over every subdomain**, you may consider:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

`includeSubDomains` applies protection to subdomains of the emitting host, even subdomains that do not emit the header themselves. If parent `example.test` emits HSTS with `includeSubDomains`, a legacy HTTP-only subdomain `legacy.example.test` can **become unreachable in HSTS-compliant browsers**, even though the legacy team changed nothing.

### 7.2. Preload Is a Long-Term Commitment, Not "Just Another Flag"

`preload` is not merely a text directive; browser preload lists follow dedicated inclusion processes and criteria. Once preloaded, browsers shipping the list enforce HTTPS **before the very first visit**. Removing a domain from preload and propagating browser updates takes time and **is never an instant rollback**.

Never add `preload` or `includeSubDomains` on cutover day before inventorying every host/DNS level and confirming zero HTTP-only apps remain.

### 7.3. Changing Domains Does Not Transfer HSTS State by Organization

HSTS state binds to hostname/policy, **not to a "same company" legal entity**. `portal.old-example.test` having HSTS does not give `app.new-example.test` HSTS protection. Ensure TLS/HTTPS/safe redirects on the new name and emit HSTS appropriately. For browsers visiting the new name for the first time, evaluate **first-visit/downgrade threats** per policy.

### 7.4. Clearing HSTS Is Not a DNS Change

A server can emit `max-age=0` over valid HTTPS to ask compliant clients to clear HSTS for that exact host, yet:

- The client must **actually receive** the response over HTTPS from the right host.
- A **parent host's HSTS policy with `includeSubDomains`** can still enforce HTTPS.
- Preload lists are not cleared by a single response.
- Offline clients or clients that never revisit the host retain cached state until expiry per browser rules.

HSTS rollback therefore requires a runbook and real client testing, not just flipping DNS/CNAME records.

### 7.5. Who Should Emit HSTS: Edge or Spring?

Either CDN/ingress or Spring Security can emit it, provided there is **one clearly managed policy source**. If the edge emits one value and Spring emits another, duplicate headers and varying response paths (`302`/`401`/`403`/`5xx`) produce unpredictable behavior.

Verify **public HTTPS responses seen by real browsers**, including redirects and error pages, not just localhost requests to Spring. Behind a TLS-terminating proxy, Spring may perceive requests as HTTP, affecting HSTS and security redirects unless the forwarded scheme is handled cleanly from a trusted source.

## 8. Cookie/Session Migration: No Magic Session Transfer

A session cookie created on `portal.old-example.test` is not automatically sent by browsers to `app.new-example.test` if it is host-only. Even with the same tenant and shared database session store, **a different host scope stops browsers from sending the session ID**.

### 8.1. Session Migration Strategies

| Strategy | Benefit | Trade-Offs / Risks |
| --- | --- | --- |
| **Intentional re-login** on new host | Simple, clean cookie/host isolation | User interruption; requires UX communication |
| Keep old domain and redirect to new host | Old links keep working | Redirects **do not transfer host-only cookies** to the new host |
| Use central IdP SSO on new host | Smoother re-auth if IdP session remains active | Redirect URIs, state, callbacks, and cookies must align |
| Custom backend-mediated session handoff | Can reduce re-login if truly required | Complex; risks of token leakage, session fixation, open redirects |
| Shared `Domain` cookie across high-trust subdomains | Simpler internal SSO within same registrable domain | Blast radius, subdomain takeover/cookie tossing; impossible across different registrable domains |

**Practical recommendation:** prefer **re-authentication or IdP SSO** on the new domain when changing registrable domains, rather than trying to carry old cookies across hosts via URL tokens or overly broad `Domain` attributes.

### 8.2. Cookie Attributes Affecting Migration

Audit every attribute of each cookie:

- `Name`: does renaming prevent the app from recognizing old cookies, or collide with a same-named cookie on a parent domain?
- `Domain`: host-only or subdomain-wide? Do old and new names share a registrable domain?
- `Path`: an old `Path=/oldapp` cookie will not automatically match `/` or `/api` on the new path layout.
- `Secure`: new connections must use HTTPS; all proxy hops and secure scheme detection must be valid.
- `HttpOnly`: frontend JS cannot read the session ID to "copy it to another domain" (and must never do so).
- `SameSite`: evaluate OAuth redirects, iframes, cross-site SPA credentials, and cross-origin fetches.
- `Expires`/`Max-Age`: how long do old cookies survive, and does logout/expiry truly clear state?
- `Partitioned` (CHIPS/browser-specific if used): cookies partitioned by top-level site can shift when frontend/domain changes; test support and behavior separately.

### 8.3. Cookie Tossing and Subdomain Trust

With `Domain=example.test`, multiple subdomains can send or overwrite matching cookies on covered hosts. A compromised or untrusted subdomain can cause **cookie scope conflicts/overrides** in certain scenarios. The `__Host-` prefix enforces host-only semantics in supporting browsers:

```http
Set-Cookie: __Host-DHSESSION=<opaque>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Even so, server-side sessions still need fixation defenses, logout invalidation, session rotation on login, and per-resource authorization. Cookie prefixes/flags do not solve cross-tenant IDOR.

### 8.4. New Session Cookie Alongside Existing IdP Session

Common source of confusion:

- The browser **lacks** a DocumentHub session cookie on the new host.
- The browser **may still hold** an IdP SSO session on the IdP host.
- A fresh OAuth2/OIDC login redirect can authenticate the user without re-entering a password.
- Yet the app must still validate OAuth `state`, flow `nonce`, callback URI, token signature/issuer/audience, and domain-level authorization.

SSO "auto-relogin" is not transferring a host-only cookie; it is executing **another authentication protocol flow**.

## 9. CSRF When Splitting API and Frontend onto New Subdomains

Suppose frontend `https://app.new-example.test` calls `https://api.new-example.test` with cookie-based sessions. This is **cross-origin**, though potentially same-site within the same schemeful site. Never see "same `example.test`" and skip CORS/CSRF.

### 9.1. Token Flow Must Match Cookie Scope

An SPA frontend might send:

```javascript
async function renameDocument(id, title, csrfHeaderName, csrfToken) {
  const response = await fetch(
    "https://api.new-example.test/api/documents/" +
      encodeURIComponent(id) + "/rename",
    {
      method: "POST",
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
        [csrfHeaderName]: csrfToken
      },
      body: JSON.stringify({ title })
    }
  );
  if (!response.ok) {
    throw new Error("Rename failed");
  }
}
```

Verify all of the following simultaneously:

1. **CORS:** API allows the exact frontend origin, credentials policy, and custom CSRF header in preflight.
2. **Cookies:** session cookies reach the API host per `Domain`/`Path`/`Secure`/`SameSite` and browser policies.
3. **CSRF:** frontend retrieves valid tokens from the server matching the active repository/handler, rather than guessing tokens or reading a cookie scoped only to another host.
4. **Authorization:** the actor is authorized to modify that specific document, not just holding a generic role.
5. **TLS:** both frontend and API use valid HTTPS certificates and edge policies.

If the CSRF token was previously read by the frontend from a **non-HttpOnly host-only cookie on the API host**, JavaScript on a new separate frontend host **cannot read that cookie directly**. Design an appropriate bootstrap/token-retrieval endpoint or same-origin BFF with reviewed CORS and token transport. **Never widen a `Domain` cookie for session secrets just so the frontend can read a CSRF token.**

### 9.2. SameSite When Moving to a New Registrable Domain

While `app.old-example.test` calling `api.old-example.test` may be same-site, `app.new-example.test` calling the **old API** `api.old-example.test` is cross-site. `SameSite=Lax` cookies are normally withheld on cross-site fetch/XHR unlike same-site contexts, causing unexpected 401s or login redirects.

Depending on architecture, you can:

- Move both frontend and browser API onto the same schemeful site.
- Use a backend-for-frontend / same-origin proxy to eliminate cross-site cookie/CORS complexity.
- Use `SameSite=None; Secure` cross-site cookies where genuinely required, while accounting for third-party cookie blocking/partitioning and browser compatibility.
- Change the auth model for public APIs if business requirements differ — **never disable CSRF unconditionally**.

### 9.3. Do Not Automatically Blame "CORS" for Every Post-Migration 403 POST

- **CORS failure:** preflight/response violates browser CORS policy.
- **401/login redirect:** session cookie omitted or invalid.
- **403 CSRF:** missing/wrong/stale token, mismatched repository/handler, or rotated session.
- **403 authorization:** missing role/tenant/ownership despite valid CSRF.
- **400/413:** new gateway's request parser or body-size limits.
- **429:** new rate limiter using different keys or shared state.

Inspect server logs carrying safe reason codes rather than relying only on the DevTools console.

In Spring Security Servlet, `CsrfFilter` verifies CSRF tokens on unsafe requests per configuration; in WebFlux, `CsrfWebFilter` does so. Changing domains does not remove that mechanism, yet it can break alignment with cookies/sessions/token repositories or prevent frontends from fetching tokens. Inspect 403 root causes across method, session, and token transport rather than blindly editing CORS.

## 10. CORS Allowlist Migration: Careful with Dual-Domain Transitions

During host migration, **both old and new** browser frontends may serve users concurrently. The API may temporarily allow both approved origins, with a strict expiry and scope.

### 10.1. Exact Allowlists Instead of Wildcards

Illustrative Servlet `CorsConfigurationSource` (for a dual-origin browser API):

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
public class MigratingCorsPolicy {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();

        cors.setAllowedOrigins(List.of(
                "https://portal.old-example.test",
                "https://app.new-example.test"));

        cors.setAllowedMethods(List.of(
                "GET", "POST", "PUT", "PATCH", "DELETE"));

        cors.setAllowedHeaders(List.of(
                "Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"));

        cors.setExposedHeaders(List.of(
                "Content-Disposition", "Retry-After"));

        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/browser/**", cors);
        return source;
    }
}
```

Key notes:

- **Every origin** must match scheme, host, and port exactly. CORS has no "same company" heuristic.
- `allowCredentials(true)` with wildcard `Access-Control-Allow-Origin: *` is incompatible with credentialed browser CORS.
- **Never reflect arbitrary `Origin` headers** as an automatic allowlist.
- With CDNs/shared caches, handle `Vary: Origin` and preflight vary dimensions; never rely on CORS to protect private-data caches.
- `setMaxAge(600L)` is **preflight** cache duration, not session or CSRF token TTL.
- After cutover, **remove** the legacy origin once no longer trusted. An abandoned old app taken over while still allowlisted can read cross-origin data of authenticated users under applicable browser conditions.

### 10.2. CORS Is Neither an IP Allowlist Nor Authorization

A native client can send `Origin: https://app.new-example.test` or omit `Origin` entirely. The server must validate Bearer/session/mTLS credentials and authorize every resource. A CORS processor rejecting a disallowed `Origin` **does not prove** only genuine clients from allowlisted origins can call the API.

### 10.3. Preflight Normally Carries No Session Cookie

Browser sends:

```http
OPTIONS /api/browser/documents HTTP/1.1
Host: api.new-example.test
Origin: https://app.new-example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

Spring Security needs proper CORS integration so preflights are handled **before business-request authentication/authorization**. Passing preflight does not authorize the actual POST; POST still requires cookies, CSRF tokens, privileges, and validation.

### 10.4. URL Redirects and CORS Interact in Subtle Ways

An old API URL returning `301`/`302`/`307`/`308` to a new host can break browser CORS/preflights, unsafe methods, and credentials. Specifically:

- `301`/`302` have historical method-rewriting quirks in many clients; avoid them for unsafe API requests unless verified.
- `307`/`308` preserve method/body per HTTP semantics, yet do not automatically fix CSRF, cookies, or cross-origin credentials.
- A preflight to an old host redirecting to a new host may not be supported by browsers/clients as expected across contexts.
- Redirecting to a new API domain does not grant frontend scripts read access unless the target returns valid CORS headers.
- For large upload bodies, redirects force clients to retransmit payloads, wasting bandwidth and processing.

**Prefer updating API base URLs in clients/SDKs** rather than relying permanently on redirect chains; keep legacy routing under tested policies only for short-term compatibility.

## 11. OAuth2/OIDC, SAML, and Login Callbacks After Host Changes

### 11.1. Redirect URIs Normally Require Exact Matches

OIDC/OAuth2 authorization code flows register exact **redirect URIs** with the provider. Moving from `https://portal.old-example.test/login/oauth2/code/company` to a new host requires registering the new URI with the provider. Never use wildcard open redirects just to "avoid updating the IdP".

Example flow:

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as New app host
    participant I as Identity provider
    B->>A: GET /documents
    A-->>B: Redirect to IdP + state/nonce
    B->>I: Authorization request with new redirect_uri
    I-->>B: Login/consent then redirect callback
    B->>A: GET /login/oauth2/code/company?code=...&state=...
    A->>I: Redeem code over TLS
    I-->>A: Tokens
    A-->>B: Set session cookie on new host
```

Verify:

- Registered redirect URIs at the IdP match exact **HTTPS scheme, host, path, and port**.
- The Spring app builds external callback URLs using the real public host/scheme, never `http://internal:8080`.
- The browser preserves OAuth `state` and `nonce` correlation per implementation, and session/authorization-request repositories survive cross-site redirects.
- If the IdP uses POST callbacks (some SAML/OIDC response modes), `SameSite` and cookie availability behave differently from GET redirects — test the real flow.
- Resource Server JWT `issuer`/`audience`/signature checks do not change merely because the public app domain changed; update token validation settings only when the identity provider/issuer itself changes.
- Review logout, revocation, back-channel logout, and `post_logout_redirect_uri`, not only login callbacks.
- Update provider-side allowed web origins, CORS, logout origins, or domain allowlists where applicable.
- For multi-tenant IdPs, ensure tenant routing and account binding do not collide while old and new domains overlap.

### 11.2. Sessions and CSRF Tokens in Callback Flows

OAuth `state` defends against login CSRF and correlates OAuth flows; it is **not** a general CSRF token for `POST /api/documents`. Both serve browser security yet have distinct lifecycles and purposes.

If session cookies fail to survive redirects/callbacks or app instances do not share authorization request state, errors like `"invalid state"`, `"authorization request not found"`, or redirect loops appear. Fix cookie policies and shared session/authorization-request repositories properly rather than disabling state checks.

### 11.3. Absolute URL Generation and Password-Reset Links

Generating URLs from `Host`/`X-Forwarded-Host` without trusted-proxy and allowed-host enforcement enables **host-header injection**, opening the door to password-reset poisoning or open redirects.

Prefer a **configured public base URL** for emailed links and critical callbacks; if deriving from the current request URL, accept only external hosts/schemes verified by trusted proxies and an application allowlist.

## 12. CSP, Frame Protections, and Hostname-Bound Response Headers

After switching origins, a frontend may load HTML fine yet be blocked by CSP from calling the API or WebSocket on the new host. Pay special attention to:

- `connect-src`: `fetch`, XHR, WebSocket/EventSource per CSP semantics.
- `form-action`: where HTML forms can submit.
- `frame-ancestors`: whether new partner origins are permitted to embed the page.
- `frame-src`/`child-src`: which origins your page embeds in frames.
- `img-src`/`font-src`/`style-src`/`script-src`: assets from new CDNs or subdomains.
- `base-uri`: restricts `<base>` URL resolution manipulation.
- `report-uri`/`report-to` or Reporting API endpoints: whether reporting domains remain valid.

### 12.1. Example Policy for a Frontend Calling a Separate-Origin API

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; connect-src 'self' https://api.new-example.test; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

The policy must be emitted on the **HTML/document served at `app.new-example.test`**. Adding CSP to JSON responses from `api.new-example.test` **does not protect the frontend page** if that host does not serve the HTML document. In browsers, CSP can block fetches **before** CORS even becomes relevant; distinguish CSP `connect-src` blocks from preflight errors.

### 12.2. Migrating CSP Should Not Open Broad Wildcards for Parallel Support

Temporarily allowing both old and new API origins may be needed during dual-origin support, provided:

- You set a deadline to remove the old host after cutover.
- You avoid `*.example.test` or broad `https:` without evaluating subdomain governance.
- You avoid `'unsafe-inline'`/`'unsafe-eval'` just because an asset loader broke.
- You run CSP Report-Only on the new domain before enforcing, inspect real violations, and tighten down.
- Framing policies can break SSO popups/iframes or payment/partner portals; test concrete flows rather than disabling `frame-ancestors` unconditionally.

### 12.3. HSTS Differs from CSP and CORS

- HSTS governs per-host HTTPS transport policy.
- CSP governs per-document browser resource loading/execution and framing.
- CORS governs browser cross-origin response reads and preflights.
- CSRF defends against forged unsafe requests carrying ambient credentials.
- Authentication/authorization governs caller identity and business resources.

A new hostname may require updating all of them, yet **none substitutes for any other**.

## 13. Reverse Proxies and Forwarded Headers: Determining Trusted Public Scheme/Host

Spring apps behind CDNs/load balancers often receive internal connections like `http://10.0.0.10:8080` while browsers use `https://api.new-example.test`. The app may need the external scheme/host to construct redirects, secure cookies, HSTS, or absolute URLs. Proxies typically pass:

```http
Host: api.new-example.test
X-Forwarded-Proto: https
X-Forwarded-Host: api.new-example.test
X-Forwarded-Port: 443
X-Forwarded-For: 203.0.113.8
```

**Dangerous mistake:** enabling forwarding support while letting internet clients inject `X-Forwarded-Host: attacker.example.test` or `X-Forwarded-Proto: https` without sanitization/allowlisting. Any client sending raw headers could poison redirects, password-reset hosts, caches, or rate-limit keys.

### 13.1. Two Required Boundaries: Network Trust and Application Host Policy

1. **Network:** origin accepts traffic strictly from approved reverse proxies/load balancers (security groups, firewalls, mTLS as needed).
2. **Header sanitization:** the proxy at the trust boundary **strips/overwrites** untrusted forwarded headers; internal proxy hops only pass validated metadata onward.
3. **Host allowlist:** apps/gateways serve only permitted public hosts, e.g., `api.new-example.test` and temporarily approved legacy hosts.
4. **URL generation:** sensitive links like password resets or OIDC callbacks use configured public base URLs or validated metadata, never raw `Host`.
5. **Telemetry:** log normalized host/scheme and rejected-host reason codes, never raw secret-bearing URLs.

**Never treat `server.forward-headers-strategy=framework` or `native` as a complete trusted-proxy filter.** Those settings govern how the framework/server consumes headers; real trust depends on infrastructure blocking direct-to-origin paths and sanitizing incoming headers.

### 13.2. Illustrative NGINX TLS Termination and Forwarding

This snippet assumes **NGINX is the direct internet-facing ingress** and Spring is reachable solely from NGINX. Do not apply verbatim when a CDN/proxy sits ahead of NGINX; in that case configure trusted-real-IP handling along the verified chain.

```nginx
# Illustrative only; configure real certificate paths and upstream.
server {
    listen 443 ssl;
    server_name api.new-example.test;

    ssl_certificate     /etc/tls/api-fullchain.pem;
    ssl_certificate_key /etc/tls/api-key.pem;

    # Reject oversized request bodies early; learning example.
    client_max_body_size 8m;

    location / {
        proxy_pass http://spring_backend;

        # Fixed target host for backend URL routing.
        proxy_set_header Host api.new-example.test;

        # Do not forward client-supplied values.
        proxy_set_header X-Forwarded-Host api.new-example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-For $remote_addr;

        # Do not pass internet-supplied raw Forwarded headers upstream.
        proxy_set_header Forwarded "";
    }
}
```

Operational notes:

- The config above covers **one public host**. If serving a legacy host as well, define explicit `server`/vhost rules rather than accepting arbitrary `Host` headers.
- `$remote_addr` on a direct ingress is the connecting peer; behind a CDN it becomes the CDN IP, so parse the trusted-client-IP chain using real provider CIDRs rather than trusting raw `X-Forwarded-For`.
- `proxy_pass http://spring_backend` illustrates a private HTTP hop; if your threat model requires TLS to origin, use an `https` upstream with certificate verification, SNI, and proper trust chains. Never call a path "end-to-end TLS" when an internal leg is plaintext.
- `client_max_body_size` does not replace multipart per-file limits, actor quotas, or Spring Security authentication.
- If NGINX emits HSTS, verify host scope, `always` on appropriate status codes, and avoid policy conflicts with Spring.
- Add a default server block rejecting invalid `Host` headers according to your NGINX/CDN topology.

### 13.3. HTTP → HTTPS Redirects and Canonical Hosts

Conceptual example for a host with valid HTTPS:

```nginx
server {
    listen 80;
    server_name api.new-example.test;

    # Fixed absolute target; do not use arbitrary $host
    # to build redirects to attacker-controlled domains.
    return 308 https://api.new-example.test$request_uri;
}
```

`308` preserves method/body per HTTP semantics, yet **does not guarantee browsers/API clients safely replay every POST**. For endpoints handling credentials and unsafe operations, clients should use HTTPS directly from the start; redirects do not replace transport validation or CSRF. Sensitive data must never be served over HTTP.

Host canonicalization must account for old vs new hosts, cookie/session lifecycles, CORS preflights, OAuth callbacks, webhook methods, signed download URLs, and password-reset links. Never redirect all URLs globally without testing.

### 13.4. Spring Boot Forwarded-Header Handling

In a Servlet app receiving traffic strictly through trusted ingress:

```yaml
server:
  forward-headers-strategy: framework
  servlet:
    session:
      cookie:
        secure: true
        http-only: true
        same-site: lax
      timeout: 30m
```

`framework` uses Spring Framework forwarding infrastructure such as `ForwardedHeaderFilter` in Servlet; in WebFlux the equivalent is `ForwardedHeaderTransformer` per Boot/Framework config. **Never manually register duplicate filters/transformers** alongside Boot's auto-configuration. More importantly, using forwarded headers **is safe only when ingress sanitizes headers and the backend is unreachable directly**.

Some deployments choose `native` so the container handles them, or proxy-specific configs. Choose according to your real proxy/server and test `request.isSecure()`, redirect URLs, and HSTS headers along the public HTTPS path.

### 13.5. Host Headers and Password-Reset Poisoning

Anti-pattern:

```java
// DO NOT USE untrusted Host to generate links sent in email.
String resetLink = request.getScheme() + "://"
        + request.getHeader("Host")
        + "/reset?token=" + resetToken;
```

With a spoofed `Host`, emails can embed links pointing to an untrusted host. Use a configured public base URL or an allowlisted/verified external host:

```java
// Example value from managed server configuration,
// never read from raw request headers.
URI resetBase = URI.create(
        "https://app.new-example.test/reset");
```

Real link-generation code must also encode tokens safely, enforce short lifetimes and single use, never log tokens, and assess secret-in-URL risks in password-reset flows. Domain changes require updating email templates and expiring pre-cutover links per policy.

## 14. Spring Security Servlet: Browser/Session Policy After Hostname Change

Example Spring MVC app using session cookies at `api.new-example.test` with browser frontend `app.new-example.test`. The CORS allowlist from section 10 applies to `/api/browser/**`.

### 14.1. SecurityFilterChain Preserving CSRF, Authorization, and Headers

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class MigratedBrowserSecurity {

    @Bean
    SecurityFilterChain browserChain(HttpSecurity http)
            throws Exception {

        return http
                .cors(Customizer.withDefaults())
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(
                                "/health/public", "/login", "/assets/**")
                            .permitAll()
                        .requestMatchers(HttpMethod.GET,
                                "/api/browser/documents/*")
                            .hasRole("DOCUMENT_READER")
                        .requestMatchers(HttpMethod.POST,
                                "/api/browser/documents/*/rename")
                            .hasRole("DOCUMENT_EDITOR")
                        .anyRequest().denyAll())
                .formLogin(login -> login.permitAll())
                // Browser session still uses ambient cookies.
                .csrf(Customizer.withDefaults())
                .headers(headers -> headers
                        .httpStrictTransportSecurity(hsts -> hsts
                                .includeSubDomains(false)
                                // Short value for pre-rollout demo/measurement.
                                .maxAgeInSeconds(300))
                        .contentSecurityPolicy(csp -> csp
                                .policyDirectives(
                                        "default-src 'self'; "
                                      + "script-src 'self'; "
                                      + "connect-src 'self' "
                                      + "https://api.new-example.test; "
                                      + "object-src 'none'; "
                                      + "frame-ancestors 'none'")))
                .build();
    }
}
```

**Important constraints:**

- `httpStrictTransportSecurity` here illustrates a **short-lived host-only policy**; production values must follow your HSTS rollout plan. Some ingresses manage HSTS instead of Spring — pick one owner and verify public responses.
- `headers.contentSecurityPolicy` emits CSP on application responses. If frontend HTML is served by `app.new-example.test`/CDN, configure CSP **on the HTML-serving host**; JSON API policy does not replace frontend CSP.
- `formLogin(...permitAll())` illustrates session login; configure real auth endpoints and SSO/OIDC callbacks per your actual flow.
- `.authorizeHttpRequests(...denyAll())` is a safe demo default; production must declare other endpoints (logout, callbacks, assets, health) per your access matrix. Never broaden `permitAll` just because of CORS errors.
- `ROLE_DOCUMENT_READER` checks route-level role access, not document ownership; add domain-level authorization.
- Never combine this config verbatim with a multi-chain Bearer-only app without designing explicit matcher ordering and separate CSRF policies.
- HSTS `max-age=300` in this demo has nothing to do with `server.servlet.session.timeout`; the two are completely unrelated.

### 14.2. Controller and Service Permissions Independent of Origin

```java
import java.security.Principal;
import java.util.Map;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

public interface MigratedDocumentService {
    String titleFor(UUID id, String actor);
    void rename(UUID id, String actor, String title);
}

@RestController
public class BrowserDocumentController {
    private final MigratedDocumentService documents;

    public BrowserDocumentController(
            MigratedDocumentService documents) {
        this.documents = documents;
    }

    public record Rename(String title) {}

    @GetMapping("/health/public")
    Map<String, String> health() {
        return Map.of("status", "ok");
    }

    @GetMapping("/api/browser/documents/{id}")
    Map<String, String> title(
            @PathVariable UUID id, Principal actor) {
        return Map.of("title",
                documents.titleFor(id, actor.getName()));
    }

    @PostMapping("/api/browser/documents/{id}/rename")
    ResponseEntity<Void> rename(
            @PathVariable UUID id,
            @RequestBody Rename body,
            Principal actor) {
        documents.rename(
                id, actor.getName(), body.title());
        return ResponseEntity.status(
                HttpStatus.NO_CONTENT).build();
    }
}
```

**Design goal:** the controller passes the authenticated principal while the service enforces tenant/owner checks and permissions before reading or modifying records. CORS/HSTS/cookie flags cannot protect cross-tenant data if the service skips ownership checks. `MigratedDocumentService` implementations must also validate titles, use parameterized queries, and never trust client-supplied `X-User-ID`/`tenantId` headers.

*In real Java projects, place each `public` top-level interface/class in its own `.java` file. Declarations are grouped above for concise presentation of contract and controller.*

### 14.3. HSTS/CSP Do Not Fix API Hostname Mismatches

If a proxy serves responses from the old host while the frontend fetches the new host, browsers evaluate **CORS against the real origin**, certificates against the **TLS hostname**, cookies against host/site, and redirects per policy. No single Spring Security property automatically updates every layer on a DNS change.

## 15. Reactive WebFlux: Same Threat Model, Different Configuration

A standalone Reactive app uses `ServerHttpSecurity`, `SecurityWebFilterChain`, and `org.springframework.web.cors.reactive.*`. Never copy Servlet `HttpSecurity`, `OncePerRequestFilter`, or `server.servlet.session.*` assuming they apply to Reactor Netty.

### 15.1. Reactive CORS Config for Temporary Dual-Origin

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
public class ReactiveMigratingCors {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();

        cors.setAllowedOrigins(List.of(
                "https://portal.old-example.test",
                "https://app.new-example.test"));
        cors.setAllowedMethods(
                List.of("GET", "POST", "PUT", "PATCH", "DELETE"));
        cors.setAllowedHeaders(
                List.of("Content-Type", "X-CSRF-TOKEN"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration(
                "/api/reactive/**", cors);
        return source;
    }
}
```

### 15.2. SecurityWebFilterChain with Browser CSRF

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveMigratedSecurity {

    @Bean
    SecurityWebFilterChain browserChain(
            ServerHttpSecurity http) {

        return http
                .cors(Customizer.withDefaults())
                .authorizeExchange(auth -> auth
                        .pathMatchers("/health/public", "/login")
                            .permitAll()
                        .pathMatchers(HttpMethod.GET,
                                "/api/reactive/documents/*")
                            .hasRole("DOCUMENT_READER")
                        .pathMatchers(HttpMethod.POST,
                                "/api/reactive/documents/*/rename")
                            .hasRole("DOCUMENT_EDITOR")
                        .anyExchange().denyAll())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

Reactive HSTS/CSP use separate security-header configurations or sit at trusted HTTPS ingress; **never assume Spring MVC filters or Servlet headers apply in WebFlux**. If ingress emits headers, test 200s, redirects, and errors from the public host.

In Reactive:

- Cookies and `WebSession` have different repositories/lifecycles from Servlet; test session persistence and CSRF tokens across distributed instances.
- Use `ForwardedHeaderTransformer` (or matching Boot forwarding strategy) **only when proxy metadata is trustworthy**, never accepting client-supplied values.
- Never block the Reactor Netty event loop with Redis/DB/filesystem I/O to verify hosts/schemes.
- Outbound `WebClient` uses its own TLS/hostname verification and is not protected by browser CORS/CSP.
- When writing custom `WebFilter`s for host validation, define ordering relative to the security chain and error handling, then test cancellation and redirect behavior.

### 15.3. Migrating Bearer-Only Resource Servers

APIs relying strictly on Bearer tokens explicitly sent in `Authorization`, without ambient cookie authentication, have a different CSRF threat model from browser sessions. Separate chains/matchers while keeping `issuer`/`audience`/scopes and object authorization intact. Never disable CSRF application-wide simply because one mobile client sends no cookies; browser routes still require protection.

If the public API hostname changes while the IdP issuer stays unchanged, **do not change `issuer-uri` to the new API host**. The JWT issuer identifies the token issuer, not whichever host serves the resource.

## 16. Assessing Impact on WebSockets, SSE, Uploads, and Downloads

These flows rarely show up in a `GET` 200 smoke test yet routinely break when switching CDNs or TLS.

### 16.1. WebSocket Origin, Scheme, and Upgrade

- HTTPS frontends must use `wss://` for WebSockets; matching hostnames/certificates must be valid.
- Browser WebSocket handshakes include `Origin`, yet **do not use fetch-style CORS preflights**. Validate handshake `Origin` per your browser threat model alongside authentication/authorization; non-browser clients can spoof `Origin`.
- Load balancers must support connection upgrades/protocols, sticky/session strategies where needed, and sensible timeouts.
- After connection establishment, still authorize per message/channel/tenant rather than relying only on handshake roles.
- When changing WebSocket URLs, update CSP `connect-src` and clients, and verify proxy routing to the right service.

### 16.2. SSE / Long Polling

SSE via browser `EventSource` has origin-dependent CORS/credentials behavior; proxy idle/buffering settings and timeouts can drop streams. Test reconnects, auth/session expiry, `Last-Event-ID` replay per contract, and active subscription quotas.

### 16.3. Uploads

- The new domain may traverse a CDN with a lower body-size cap than before, causing 413s before Spring.
- Multipart parsing/temp disk writes can run before the CSRF filter, particularly when tokens sit in form bodies.
- CORS preflights for JS `FormData`/custom CSRF headers may differ from prior logic.
- Signed upload URLs bind host/bucket/path/timestamp/signature; **host redirects can invalidate signatures**.
- Clients may have to resend large bodies after redirects; never rely on redirects for large uploads.
- Test request-size/part/field/concurrency quotas against a **real HTTP server and gateway**, not only `MockMvc`.

### 16.4. Downloads

- `Content-Disposition`, `X-Content-Type-Options: nosniff`, cache policies, and owner authorization are still mandatory on the new host.
- Misconfigured CDN keys/`Vary`/cookies can serve Alice's document to Bob even when browser CORS is valid.
- Legacy signed download URLs may need to survive until expiry or transition through a safe authorized flow rather than forwarding secrets.
- Avoid serving untrusted HTML/SVG from a trusted app origin if browser policies allow script execution.
- If downloads move to a different storage origin, give the frontend matching URL/cross-origin policies, while ensuring ownership checks occur **before issuing signed URLs**.

## 17. Building a Per-Boundary Regression Matrix

An HTTP `200` on the new domain does not prove end-to-end CORS/CSRF/SSO/TLS, and a `MockMvc` test does not prove the CDN serves the right certificate. Categorize evidence:

| Boundary | Pre-Cutover Evidence | Post-Cutover Test | Expectation |
| --- | --- | --- | --- |
| DNS/ownership | A/AAAA/CNAME/zone/TTL inventory | Query multiple resolvers/regions | Reaches right edge, zero dangling subdomains |
| SNI/SAN/cert | Certificate issuance/chain inventory | TLS client with exact SNI/hostname | Valid chain, unexpired |
| Edge→origin TLS | Upstream TLS/mTLS policy | TLS handshakes/health/logs | No unapproved security downgrade |
| Redirect/forwarded | Trusted proxy config review | Public HTTPS request/login redirects | No internal host/scheme, no loops |
| Cookie/session | Name/Domain/Path/SameSite/expiry inventory | Browser login + requests + logout | Cookie scoped to right host, no session drops |
| CSRF | Repository/handler/CSRF token flow | Browser unsafe POST, missing/valid token | Zero mutations on bad token |
| CORS | Exact origin allowlist | Browser preflight old/new/unknown origin | Accurate policy, no wildcard credentials |
| OAuth/OIDC/SAML | Registered redirect URIs/state storage | End-to-end login/logout | Right callback host, state intact |
| CSP/framing | Source lists and owners | Browser Report-Only/enforced | UI intact; bad sources blocked |
| HSTS | Host/preload/inherited-policy inventory | HTTPS probes/browser state | Right hostname/`max-age`, subdomains healthy |
| Authorization | Role/method tests | Two tenants and private documents | No unauthorized reads/writes |
| Upload/download | Body limits, signed links/cache | Real HTTP through CDN, staging files | 413/owner/caching/signatures accurate |
| WebSocket/SSE | Origin, idle timeout, reconnect | Browser/WS client through LB | Connect/auth/stream/cancel intact |
| Observability | Dashboards/alert thresholds | Synthetic canary metrics | Separates TLS/CORS/CSRF/5xx |

**Every row needs an owner, test data, PASS criteria, and FAIL severity.** Do not merely check header presence; prove the mechanism works in browsers or live connections.

## 18. MockMvc: Verifying Spring Security Servlet After Host Changes

Uses `BrowserDocumentController`, `MigratedBrowserSecurity`, and `MigratingCorsPolicy` from prior sections. Targets Spring Framework 6.2+/Spring Boot 3.4+ with `@MockitoBean`; on older versions use the corresponding mocking annotation.

```java
import static org.mockito.Mockito.*;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.*;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(BrowserDocumentController.class)
@Import({MigratedBrowserSecurity.class, MigratingCorsPolicy.class})
class BrowserDomainMigrationTests {
    static final UUID ID = UUID.fromString(
            "65e9fba6-f5b3-49af-9ae4-ef5ee52b2d29");

    @Autowired MockMvc mvc;
    @MockitoBean MigratedDocumentService documents;

    @Test
    void approvedPreflightDoesNotExecuteBusinessCode() throws Exception {
        mvc.perform(options("/api/browser/documents/" + ID + "/rename")
                .header(HttpHeaders.ORIGIN,
                        "https://app.new-example.test")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD,
                        "POST")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                        "content-type,x-csrf-token"))
                .andExpect(status().isOk())
                .andExpect(header().string(
                        HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
                        "https://app.new-example.test"));
        verifyNoInteractions(documents);
    }

    @Test
    void unknownOriginPreflightIsRejected() throws Exception {
        mvc.perform(options("/api/browser/documents/" + ID + "/rename")
                .header(HttpHeaders.ORIGIN,
                        "https://untrusted.example.test")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD,
                        "POST"))
                .andExpect(status().isForbidden());
        verifyNoInteractions(documents);
    }

    @Test
    void trustedOriginDoesNotGrantRole() throws Exception {
        mvc.perform(get("/api/browser/documents/" + ID)
                .header(HttpHeaders.ORIGIN,
                        "https://app.new-example.test")
                .with(user("bob").roles("VIEWER")))
                .andExpect(status().isForbidden());
        verifyNoInteractions(documents);
    }

    @Test
    void approvedOriginAndRoleDoNotBypassCsrf() throws Exception {
        mvc.perform(post("/api/browser/documents/" + ID + "/rename")
                .header(HttpHeaders.ORIGIN,
                        "https://app.new-example.test")
                .with(user("alice").roles("DOCUMENT_EDITOR"))
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                        {"title":"Updated title"}
                        """))
                .andExpect(status().isForbidden());
        verifyNoInteractions(documents);
    }

    @Test
    void validCsrfCanReachAuthorizedDomainOperation()
            throws Exception {
        mvc.perform(post("/api/browser/documents/" + ID + "/rename")
                .header(HttpHeaders.ORIGIN,
                        "https://app.new-example.test")
                .with(user("alice").roles("DOCUMENT_EDITOR"))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                        {"title":"Updated title"}
                        """))
                .andExpect(status().isNoContent());
        verify(documents).rename(ID, "alice", "Updated title");
    }

    @Test
    void hstsEmittedWhenRequestIsKnownSecure() throws Exception {
        mvc.perform(get("/health/public").secure(true))
                .andExpect(status().isOk())
                .andExpect(header().string(
                        HttpHeaders.STRICT_TRANSPORT_SECURITY,
                        "max-age=300"));
    }
}
```

Test limitations:

- `.secure(true)` **simulates** an HTTPS request inside Servlet; it does not check real certificates/SNI or gateway forwarded headers.
- `MockMvc` does not execute browser SOP/CORS engines, `SameSite` cookies, or real OIDC redirect flows.
- `with(user(...))` creates a test principal, not a browser-logged-in session.
- Service mocks do not prove tenant/owner checks; pair with repository integration tests across two tenants.
- Once the legacy domain is retired, update preflight tests: the legacy origin must **no longer be allowed**.
- If a CDN emits HSTS/CSP, public-host tests remain necessary to catch conflicting or duplicate headers across HTTP 2xx, redirects, and errors.

## 19. WebTestClient: Equivalent Protection in WebFlux

A standalone Reactive app can define a domain interface and controller:

```java
import java.security.Principal;
import java.util.Map;
import java.util.UUID;
import org.springframework.web.bind.annotation.*;
import reactor.core.publisher.Mono;

// Place each public top-level type in its own .java file when implementing.
public interface ReactiveMigratedDocuments {
    Mono<String> titleFor(UUID id, String actor);
    Mono<Void> rename(UUID id, String actor, String title);
}

@RestController
public class ReactiveMigrationController {
    private final ReactiveMigratedDocuments documents;

    public ReactiveMigrationController(
            ReactiveMigratedDocuments documents) {
        this.documents = documents;
    }

    public record RenameBody(String title) {}

    @GetMapping("/health/public")
    Mono<Map<String, String>> health() {
        return Mono.just(Map.of("status", "ok"));
    }

    @GetMapping("/api/reactive/documents/{id}")
    Mono<Map<String, String>> title(
            @PathVariable UUID id, Mono<Principal> principal) {
        return principal.flatMap(actor ->
                documents.titleFor(id, actor.getName())
                    .map(value -> Map.of("title", value)));
    }

    @PostMapping("/api/reactive/documents/{id}/rename")
    Mono<Void> rename(
            @PathVariable UUID id,
            @RequestBody Mono<RenameBody> body,
            Mono<Principal> principal) {
        return principal.flatMap(actor ->
                body.flatMap(value ->
                    documents.rename(id, actor.getName(), value.title())));
    }
}
```

Test Reactivity + Spring Security with `WebTestClient`; never use Servlet `MockMvc` for WebFlux filter behavior:

```java
import static org.mockito.Mockito.*;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Mono;

@WebFluxTest(ReactiveMigrationController.class)
@Import({ReactiveMigratedSecurity.class, ReactiveMigratingCors.class})
class ReactiveDomainMigrationTests {
    static final UUID ID = UUID.fromString(
            "65e9fba6-f5b3-49af-9ae4-ef5ee52b2d29");

    @Autowired ApplicationContext context;
    @MockitoBean ReactiveMigratedDocuments documents;
    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToApplicationContext(context)
                .apply(springSecurity()).configureClient().build();
    }

    @Test
    void newOriginPreflightIsPermitted() {
        client.options()
            .uri("/api/reactive/documents/" + ID + "/rename")
            .header(HttpHeaders.ORIGIN,
                    "https://app.new-example.test")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD,
                    "POST")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                    "content-type,x-csrf-token")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                    HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
                    "https://app.new-example.test");
        verifyNoInteractions(documents);
    }

    @Test
    void allowedOriginDoesNotGrantRole() {
        client.mutateWith(mockUser("bob").roles("VIEWER"))
            .get().uri("/api/reactive/documents/" + ID)
            .header(HttpHeaders.ORIGIN,
                    "https://app.new-example.test")
            .exchange().expectStatus().isForbidden();
        verifyNoInteractions(documents);
    }

    @Test
    void cookieSessionPostWithoutCsrfStillForbidden() {
        client.mutateWith(
                mockUser("alice").roles("DOCUMENT_EDITOR"))
            .post().uri("/api/reactive/documents/" + ID + "/rename")
            .header(HttpHeaders.ORIGIN,
                    "https://app.new-example.test")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue("""
                    {"title":"Updated title"}
                    """)
            .exchange().expectStatus().isForbidden();
        verifyNoInteractions(documents);
    }

    @Test
    void csrfAndRoleCanReachService() {
        when(documents.rename(ID, "alice", "Updated title"))
                .thenReturn(Mono.empty());
        client.mutateWith(
                mockUser("alice").roles("DOCUMENT_EDITOR"))
            .mutateWith(csrf())
            .post().uri("/api/reactive/documents/" + ID + "/rename")
            .header(HttpHeaders.ORIGIN,
                    "https://app.new-example.test")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue("""
                    {"title":"Updated title"}
                    """)
            .exchange().expectStatus().isOk();
        verify(documents).rename(ID, "alice", "Updated title");
    }
}
```

`WebTestClient.bindToApplicationContext` uses an in-process mock exchange and **does not run Netty TLS, CDN/certificates, public DNS, or a browser cookie jar**. Use `RANDOM_PORT` with real client authentication for network tests. Tenant ownership checks need separate service/repository tests. To verify Reactive HSTS/cookie behavior, probe responses **through public HTTPS ingress** rather than faking Servlet secure requests.

## 20. TLS, Certificates, and DNS: Verifying Against Real Endpoints

The commands below target authorized staging/prod systems under your ownership. Domains and IPs are illustrative; never run them against unauthorized services.

### 20.1. Verifying DNS

```bash
dig +short A api.new-example.test
dig +short AAAA api.new-example.test
dig +short CNAME api.new-example.test
dig +short A api.old-example.test
```

Query multiple DNS resolvers/regions if needed and compare records/TTLs against expectations. Do not overlook `AAAA`/IPv6 records or wildcard/subdomain records.

### 20.2. TLS Handshake with Exact SNI/Hostname

```bash
openssl s_client \
  -connect api.new-example.test:443 \
  -servername api.new-example.test \
  -verify_hostname api.new-example.test \
  -verify_return_error </dev/null
```

Check certificate SANs, issuer/chain, negotiated TLS version, hostname verification, and responses on **every public hostname**. This differs from merely parsing a certificate file in an internal repository.

### 20.3. Certificate Validity Offline and at the Edge

```bash
openssl x509 -in api-fullchain.pem -noout \
  -dates -issuer -subject -ext subjectAltName

# Check at least ~30 days remaining validity
openssl x509 -in api-fullchain.pem -noout -checkend 2592000
```

Also inspect the certificate actually served by the CDN/LB; a new cert file in Git does not mean the edge has rolled it out.

### 20.4. Public HTTPS and Preflight Checks

```bash
curl -i "https://api.new-example.test/health/public"

curl -i -X OPTIONS \
  -H "Origin: https://app.new-example.test" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token" \
  "https://api.new-example.test/api/browser/documents/42/rename"
```

Test an invalid `Origin` as well, yet remember **curl does not enforce CORS itself**. Proving disallowed-origin JavaScript cannot read responses requires a real browser. When inspecting redirects/cookies, never send real credentials or auto-follow redirects to unverified hosts.

### 20.5. Checking Origin IP Before Cutover

```bash
curl --resolve \
  api.new-example.test:443:203.0.113.10 \
  -i "https://api.new-example.test/health/public"
```

`--resolve` targets a specific test IP while preserving the URL hostname for TLS SNI/verification and HTTP routing. `203.0.113.10` is a documentation placeholder, not a live host; substitute your authorized staging ingress IP.

### 20.6. Classifying Failures by Layer

| Symptom | Possibility | Source to Investigate |
| --- | --- | --- |
| `NXDOMAIN`/`SERVFAIL` | DNS zone/record/delegation | Authoritative DNS / resolvers |
| TLS mismatch/untrusted | SAN, SNI, CA chain, origin cert | CDN/LB TLS config |
| 301/302 loop | Wrong scheme/host/forwarded headers | Proxy + Spring redirects |
| 400/421 wrong host | SNI/`Host`/`:authority` mismatch | Virtual host / HTTP server |
| 401/login loop | Cookie scope/session/IdP callback | Browser cookie jar + security logs |
| 403 CSRF | Token/repository/session mismatch | Spring CSRF filter |
| 403 CORS | Wrong origin/preflight/method/header | CORS processor / gateway |
| 403 business | Missing role or owner/tenant | Security / service |
| 413 | Gateway/body/multipart file cap | CDN / HTTP server / parser |
| 429 | Per-IP/user/tenant limiter | Gateway / app rate policy |
| 502/503/504 | Upstream health/TLS/timeout/overload | LB / origin / dependencies |
| CSP error | `connect-src`/`script-src`/frame policy | HTML origin CSP reports |
| OAuth invalid state | Broken session/redirect/correlation | IdP + app login state |
| WebSocket disconnect | Upgrade/timeout/handshake auth | Proxy + WS endpoint |

Never disable CSRF, open wildcard CORS, or turn off TLS hostname verification just to make health checks turn green.

## 21. Browser E2E: What MockMvc/WebTestClient Cannot Prove

Browser E2E is necessary because **cookie jars, `SameSite`, CORS engines, CSP, HSTS, and redirect handling are user-agent behaviors**. Simulating headers inside the JVM is never proof that changing a registrable domain is safe.

### 21.1. Pre/Post-Cutover Test Scenarios

Set up at least three test environments:

- **Legacy host:** `https://portal.old-example.test` (active during transition).
- **New host:** `https://app.new-example.test` (with HTTPS, UI, and API integration).
- **Untrusted origin:** `https://untrusted.example.test` (controlled by QA, outside allowlist).

E2E steps:

1. Open a fresh cookie-free browser profile on the new host and verify HTTPS/certificate validity.
2. Trace HTTP→HTTPS and canonical host redirects; ensure zero loops and zero internal hosts.
3. Log in via IdP on the new host; verify `state`/nonce callback and confirm the session cookie lands on the right host.
4. In DevTools, inspect `Set-Cookie` Name/Domain/Path/Secure/HttpOnly/SameSite and confirm cookies actually accompany API calls.
5. From the new frontend, send a private GET with `credentials: include`; verify role/tenant and JSON response.
6. Test POST missing CSRF token → zero data mutation; POST with valid token → succeeds when authorized.
7. Test browser fetch from the untrusted origin → blocked from reading responses; check whether the request executed server-side before being blocked.
8. Inspect CSP violations on the **frontend HTML page**, covering `connect-src` for new API/WebSockets, `form-action`, and CDN assets.
9. Test small valid file upload/download; verify `Content-Disposition`, `nosniff`, cache policy, and ownership.
10. Log out; confirm session invalidation and that subsequent API calls require re-authentication.
11. Open old bookmarks/email links; confirm redirects/signed URLs behave per migration contract.
12. Test browsers holding **legacy cookies and HSTS state**, not only clean profiles — that matches real users' path.

### 21.2. Cross-Site Behavior During Dual-Domain Overlap

When `app.new-example.test` calls `api.old-example.test` before the API finishes migrating, requests become cross-site. Modern browsers may withhold `SameSite=Lax` cookies on cross-site fetches. Passing CORS preflights **does not fix** `SameSite` cookies. Browser tests must observe actual `Cookie` headers and session lookups.

A variant using `SameSite=None; Secure` may be needed for certain flows yet faces third-party cookie restrictions/partitioning, so never assume it "magically works" across all browsers.

### 21.3. Test CSP Report-Only Before Enforcing

On the new domain, an HTML response may emit:

```http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; connect-src 'self' https://api.new-example.test; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

This is a **reporting policy** — supported directives log violations instead of blocking, which is not equivalent to enforced CSP. Verify the report receiver, store telemetry safely, and avoid leaking URLs/tokens/PII in report data.

Distinguish genuine CSP violations from an un-allowlisted new host vs unaddressed script injections. Never open wildcards `script-src *` or `connect-src *` merely because reports spiked without classifying them.

## 22. Monitoring: Place Indicators Along User Journeys

DNS, TLS, and Spring Security surface failures at different layers. A synthetic monitor calling only `GET /health/public` can stay green while **every user fails to log in** due to a broken callback URI.

### 22.1. Layered Synthetic Probes

| Probe | Where It Runs | PASS Criteria |
| --- | --- | --- |
| DNS resolve/TTL | Multiple resolvers/locations | Expected A/AAAA/CNAME, zero unexpected targets |
| Certificate SAN/expiry | Public edge + origin if needed | Valid hostname/chain, expiry beyond alert threshold |
| TLS handshake | Real client with SNI/ALPN | Zero verification errors, policy-compliant version/ciphers |
| HTTP→HTTPS/canonical redirect | Public internet via edge | No loops, no open redirects, no sensitive data over HTTP |
| HSTS/headers | Public HTTPS responses | Right scope, `max-age`, CSP/cookie policy |
| CORS preflight | Browser-like `OPTIONS` | Allows only approved origins/methods/headers |
| Login E2E | Browser synthetic test account | Redirect→IdP→callback→session succeeds |
| CSRF E2E | Browser with test data | Valid token succeeds, invalid token rejected |
| Private document access | Synthetic users A/B | A cannot read B's documents; ownership holds |
| Logout/session revocation | Synthetic browser | Session cannot access resources post-logout |
| Bearer API | API test client | Valid token works; wrong audience/expiry denied |
| WebSocket/SSE | Protocol client through edge | Connections and heartbeats stay healthy |
| Upload/download | Test tenant, small files | Signed links/ownership/cache/body limits work |
| Origin bypass | Authorized network check | Direct-to-backend unreachable publicly |

Probe cadence depends on criticality and cost; avoid creating synthetic load or leaking credentials. For IdP login E2E, use authorized test accounts and handle MFA per policy.

### 22.2. Useful Metrics and Dimensions

Emit **low-cardinality** metrics classified by policy and host:

| Metric (illustrative) | Meaning |
| --- | --- |
| `tls_handshake_failures_total{edge,reason}` | Certificate/handshake/negotiation failures |
| `certificate_days_remaining{hostname_class}` | Certificate expiry tracking per host group |
| `http_requests_total{host,route,status_class}` | Separates legacy/new hosts and 2xx/3xx/4xx/5xx |
| `http_redirects_total{host,target_class}` | Detects loops and broken canonical redirects |
| `security_denials_total{reason,route}` | Separates auth/CSRF/authorization |
| `cors_preflight_rejected_total{policy}` | Monitors preflight allowlist post-cutover |
| `oidc_callback_failures_total{reason}` | State/redirect/correlation errors |
| `login_completed_total{host}` | Actual funnel after Identity Provider callback |
| `session_created_total{host_class}` | Session creation trends and login loops |
| `csp_violations_total{directive,frontend_release}` | Classifies CSP regressions |
| `gateway_upstream_errors_total{reason}` | TLS/origin health/capacity |
| `download_errors_total{reason}` | Signed link/cross-host/caching issues |

Never embed raw user IDs, cookie values, JWTs, password-reset tokens, full query strings, or arbitrary Origins/Hosts in metric labels: they trigger **cardinality explosions and sensitive-data leaks**.

### 22.3. Thresholds and Alerts Must Not Rely Solely on HTTP 500s

A cutover can produce **many 401/403s and very few 500s**. Therefore:

- Compare login success rates, CSRF 403s, and CORS preflight failures **by host and browser version** against baselines.
- Alert on rising OAuth invalid-state errors after rollout, not only IdP downtime.
- Configure tiered certificate expiry alerts (e.g., 30/14/7 days remaining per policy) alongside renewal automation checks.
- Watch redirect chain lengths and canonical-host loops.
- Watch edge 502/503s when origin TLS/certificates change.
- Watch 413s when a new CDN imposes stricter default body limits.
- Watch 429s in case hostname/ingress IP rate-limit keys merge unintentionally.
- Watch session creation and logout spikes, as missing cookies trigger login loops.
- Track API p95/p99 latency, WebSocket disconnects, cache hit/miss ratios, and file download error spikes.

A legitimate 403 when a user lacks permission is not an outage; use **reliable reason codes** and synthetic E2E to distinguish proper policy denials from migration bugs.

### 22.4. Log Correlation Across Edge, Gateway, App, and IdP

Propagate one request/correlation ID across trusted infrastructure; logs hold:

```text
traceId = 7f...
edge: host=api.new-example.test, tls_valid=true
gateway: route=/api/browser/documents/{id}, origin=allowed
security: session=valid, csrf=valid, role=allowed
domain: tenant_permission=allowed
response: status=200, hsts_policy=v2
```

Avoid logging session IDs, raw cookies/CSRF tokens, raw `Authorization` headers, OIDC `code`/`state`, password-reset tokens, or full redirect URLs — those carry credentials or sensitive correlation data.

If denied hosts/Origins must be logged, normalize or classify them (`approved`/`unknown`) rather than inserting raw attacker-controlled strings into log messages or metric dimensions.

## 23. Staged Rollout Plan with PASS/STOP Gates

Domain/TLS changes are difficult to roll back once long-lived HSTS/preload, cookie names/domains, or identity-provider registrations change. Rather than a single "DNS flip", split into gated stages.

### 23.1. Phase A — Preparation and Approval

- Freeze inventory of domains, subdomains, A/AAAA/CNAME/CAA records, certificates, and public base URLs.
- Audit DNS/cloud resource ownership, dangling aliases, and wildcard trust.
- Review all cookie/session/CSRF/CORS/CSP/HSTS/SSO/callback/download flows.
- Assign owners: DNS, edge, identity, Spring app, frontend, integration, on-call.
- Provision certificates ahead of DNS cutover; verify SANs, chains, and auto-renewal.
- Register redirect URIs/allowed origins with IdPs and partners beforehand.
- Confirm target TLS topology and trusted forwarded headers; block direct-to-origin.
- Align rate-limit/caching policies on the new gateway.
- Define rollback checkpoints and **when HTTP fallback is impossible** once browser HSTS/preload applies.

### 23.2. Phase B — Preproduction / Dark Launch

- Configure the new host and valid certificates on staging/production edge ahead of public traffic.
- Use `curl --resolve` overrides or authorized test routes hitting the exact SNI/host.
- Run synthetic HTTP/TLS, browser login/CSRF/CORS, signed links, and real WebSockets.
- Run negative security tests: unknown Origin denied, missing role/CSRF denied, cross-tenant IDs isolated.
- Test host-header spoofing and forwarded-header sanitization at ingress.
- Enable CSP Report-Only if migration affects frontend assets/API domains.
- Record baseline latency and error rates before shifting users.

**PASS:** all primary security invariants hold, core browser features work, TLS/SNI/redirects are clean. **STOP:** cert mismatches, insecure origins, invalid login state, open redirects, unknown origins allowed, cross-tenant access, or private cache leaks.

### 23.3. Phase C — Canary Traffic and Dual-Host Support

- Shift a small traffic slice or internal user cohort if infra supports sticky routing.
- Keep the legacy domain **valid over HTTPS** during transition if needed.
- Keep scoped old/new CORS allowlists for a fixed window.
- Avoid forcing all users to log out unannounced; if re-login is necessary, coordinate UX/helpdesk messaging.
- Monitor login success, CSRF 403s, CORS preflights, 301/302 loops, TLS errors, and 502s.
- Compare canary against baseline for matching clients/browsers/regions to avoid traffic-mix skew.
- Keep on-call ready with rehearsed, approved rollback commands.

**STOP when** certificate errors, login callback failures exceeding thresholds, unauthorized data access, broken signed links, or unexplained 5xx/403 spikes occur.

### 23.4. Phase D — Full Cutover

- Switch DNS/routing per plan; monitor TTLs, active connections, and regions.
- Monitor both legacy and new hosts, including traffic from older SDKs and email links.
- Update public URLs in apps, templates, developer docs, and mobile clients per version support.
- Keep an API/session-compatible application rollback artifact ready if needed.
- Do not enable long-lived HSTS `preload`/`includeSubDomains` until after a soak period and subdomain readiness verification.
- Confirm certificate renewal jobs succeed against the DNS/challenge path **after** cutover.

### 23.5. Phase E — Decommission and Narrowing Trust

Once legacy traffic/links expire per policy:

- Remove old CORS origins, old CSP allowlists, and unused OAuth redirect URIs.
- Delete DNS records/aliases pointing to decommissioned cloud resources (prevent dangling CNAMEs).
- Revoke old certificates/credentials as needed, delete unused secrets, and update the certificate inventory.
- Retire legacy ingress per plan, ensuring direct-to-origin ports stay closed.
- Tighten firewall rules, partner callbacks, and login/logout allowlists.
- Retain audit/change records and update runbooks and alert ownership.
- Check whether pre-cutover session/token/callback links remain usable until expiry or require controlled revocation.

**Never leave dual-origin state permanently**, as it expands the attack surface and turns a decommissioned old origin into a takeover risk.

## 24. Rollback: DNS Can Revert, Browser/Security State Often Cannot

### 24.1. What Usually Reverts Quickly

- Routing/DNS or canary weights (still subject to caches/open connections).
- App releases/configs or CORS allowlist versions.
- Proxy upstream targets and TLS cert mappings while both remain valid.
- Header policies for clients without long-lived cached state.

### 24.2. State That Is Hard to Reverse

| State | Why Rollback Is Not Instant |
| --- | --- |
| Long HSTS `max-age` | Browsers already cached the policy and refuse plain HTTP |
| HSTS `includeSubDomains` | Parent policy continues enforcing HTTPS on child hosts |
| HSTS preload | Browser lists/updates follow separate release lifecycles |
| New host-only cookies | Browsers never move cookies back to the old host |
| `SameSite` and third-party cookie restrictions | Cookie transmission depends on site/top-level context, not DNS |
| OAuth redirect registration | IdP/partner propagation/approval delays; URIs must match exactly |
| Signed URLs in email | Hosts and signatures may be fixed; clients click old links |
| CDN/private caches | Objects/variants follow TTLs and purge propagation |
| DNS resolver caches | TTL does not force immediate global client switchover |
| Mobile pinned hosts/certs | App releases and pin rotation follow mobile lifecycles |
| In-flight jobs/webhooks | Queued callbacks may carry old URLs and keep retrying |

Therefore **keep HTTPS and required hosts/callbacks alive** until safe to retire, and never treat rollback as reverting to plain HTTP once HSTS/preload is published.

### 24.3. Rollbacks Must Preserve Security Invariants

- **Never disable hostname verification/certificate validation** to restore connectivity.
- **Never disable CSRF/authorization** to lower 403 counts.
- **Never grant wildcard CORS credentials** so both old and new frontends "just work".
- **Never allow arbitrary signed-URL redirects** or pass tokens in URLs across domains.
- **Never expose direct-to-origin** to bypass a broken CDN if it drops WAF/rate/body/TLS protections.
- **Never forget to roll back edge-to-origin TLS policies** when reverting a load balancer or certificate.

If no safe rollback exists for a planned change (especially HSTS/preload), **defer the change** and design an alternative migration instead of promising instant reversibility.

## 25. Runbook: Diagnosing Cutover Incidents

| Symptom | Possible Root Cause | Inspection & Remediation Steps |
| --- | --- | --- |
| Browser TLS cert warning | SAN missing new host, wrong SNI/vhost | Inspect public cert with SNI; fix routing/cert before shifting traffic |
| Browser redirect loop | Wrong proxy scheme, app mishandling forwarded headers | Trace 3xx chain, `request.isSecure`, trusted proxies |
| API returns 401 after frontend change | Host-only/domain/`SameSite` cookie withheld | Inspect actual `Cookie` in browser and session server |
| OIDC login invalid state | Lost cookie/correlation session, callback on wrong host, unshared node state | Check redirect URI, cookies, session store, and state handling |
| OIDC redirect URI mismatch | Host/scheme/path URI unregistered | Register exact callback at IdP and deploy aligned config |
| Browser preflight 403 | Origin/method/header not allowed | Fix CORS allowlist + `OPTIONS` ordering without wildcards |
| Unsafe POST 403 yet GET 200 | Stale/missing CSRF token or missing privilege | Check repository/handler, token bootstrap, and 403 reason |
| CSP blocks API | `connect-src` still points only to old host | Update policy on HTML origin; test Report-Only |
| HSTS breaks legacy subdomain | Parent `includeSubDomains`/preload while child lacks HTTPS | Provision HTTPS on child; evaluate HSTS rollback conditions |
| 502 from CDN | Broken edge-to-origin TLS trust/SNI/port/health | Inspect origin handshake, upstream cert, and listeners |
| 421 / wrong host | TLS SNI vs HTTP `Host`/`:authority` routing mismatch | Check vhost map and trusted host policy |
| New upload 413 | Lower CDN/gateway body cap | Compare request/file/part limits; never drop all caps |
| Signed download URL 403 | Host/path in signature differs or URL expired | Re-issue URL after authorization; support legacy per expiry |
| PDF/HTML preview fails | MIME/CSP/frame/download hostname policy | Check content class and browser enforcement |
| WebSocket `wss` drops | TLS/Upgrade/proxy idle timeout/Origin mismatch | Handshake logs, connections, CSP `connect-src` |
| Cache returns another tenant's data | Wrong shared CDN cache key/`Vary`/cookie rule | Stop caching private data, purge, investigate, and fix leakage |
| Sudden 429 spike | IP key shifted at new proxy, NAT collision | Trusted real-IP chain, per-principal quotas |
| Mobile cert error, desktop works | Different chain/pinning/trust store | Test SDK/OS trust and pin rotation |
| Outbound partner call fails | Incompatible client truststore, outbound proxy/SNI/mTLS | Verify server identity, rotate client certs/allowlists properly |
| Plain HTTP responses on old origin | Legacy host still open plaintext / direct bypass | Network policy and HTTPS-only plan |
| CSP/HSTS headers missing on 403/302 | Headers emitted only on 2xx or mismatch between app and edge | Test public error/redirect paths and configure owner |
| Duplicate same-named cookies | Cookie `Domain`/`Path`/name collision | Inspect browser cookie jar and decommission policy |

### 25.1. Priority Investigation Sequence

1. Check **DNS/TLS/SNI** on the public hostname before reading Spring logs.
2. Trace the full redirect chain and request `Host`/scheme through trusted proxies.
3. Classify whether the request is browser session, mobile Bearer, OAuth callback, webhook, or WS/SSE.
4. Check whether cookies are **actually sent** rather than merely sitting in browser storage.
5. Inspect CORS preflight and CSP violations on the **true HTML origin**.
6. Separate 401, CSRF 403, authorization 403, 413/429, and gateway 502.
7. Verify ID/tenant authorization and cache safety, not just route 200s.
8. Check rate/size limits, WebSockets/redirects, signed URLs, and background callbacks.
9. Decide to hold canary, roll back **safely**, or proceed; never lower controls before understanding root cause.
10. Document incident timeline, user impact, exposed data/sessions, corrective actions, and regression tests.

## 26. Operational Checklists Before, During, and After Migration

### 26.1. DNS, Domain Ownership, and Certificates

- [ ] All public hostnames/aliases/subdomains listed with owner, purpose, and lifecycle.
- [ ] A/AAAA/CNAME/ALIAS records, DNS provider, TTL, and DNSSEC/CAA (if used) reviewed.
- [ ] Zero dangling CNAMEs or DNS pointing to decommissioned cloud resources.
- [ ] Certificate SANs cover **every** new hostname at the right wildcard depth, not relying on legacy CNs.
- [ ] Certificate chains, expiry, key storage, and auto-renewal verified across CDN/LB/origin.
- [ ] SNI listener maps and HTTP `Host`/`:authority` routing match permitted hosts.
- [ ] Certificate Transparency / issuance alerts (if configured) updated for the new domains.
- [ ] Every TLS hop (client-edge, edge-LB, LB-app, app-partner) has clear policy, hostname verification, and no unapproved TLS downgrade.
- [ ] TLS hostname verification in SDKs/mobile/`WebClient` is never disabled to bypass errors.
- [ ] Direct-to-origin public access blocked where traffic must traverse gateway/WAF.

### 26.2. Spring Security, Browser, and Identity

- [ ] Cookie `Name`/`Domain`/`Path`/`Secure`/`HttpOnly`/`SameSite`/expiry inventoried for **old/new hosts**.
- [ ] Clear decision made between new-host re-login vs SSO; never assume host-only cookies transfer automatically.
- [ ] Session fixation/logout/rotation and multi-instance session stores verified.
- [ ] Browser unsafe requests retain CSRF protection; token retrieval/header/form flows intact.
- [ ] CORS exact origins have explicit old/new sunset dates; zero wildcard credentials or `Origin` reflection.
- [ ] Passing CORS preflight does not authorize real POSTs; auth/CSRF/ownership still enforced.
- [ ] SPA `fetch` API base URL, credentials handling, WebSocket URL, and CSP `connect-src` updated.
- [ ] CSP, frame protections, HSTS, `nosniff`, and `Cache-Control` placed on the right **HTML/API/download response classes**.
- [ ] Parent HSTS `includeSubDomains`/preload and HTTP-only subdomains audited before rollout.
- [ ] OAuth2/OIDC/SAML redirect/callback/logout URIs registered with exact public scheme/host/path; `state`/`nonce` working.
- [ ] Password-reset/email-verification links, mobile deep links, and signed upload/download URLs updated or covered by a compatibility plan.
- [ ] Bearer-only APIs retain `issuer`/`audience`/scopes/role checks; JWT `issuer` unchanged when only public API hostname changes.
- [ ] Domain services still verify tenant/owner/record state ahead of data access regardless of CORS/cookies/SSO.

### 26.3. Proxy Trust, Networking, and Resource Budgets

- [ ] Ingress sanitizes forwarded headers and only approved proxy sources can reach app origins.
- [ ] Public external base URL configured explicitly for emails/OAuth redirects; password-reset links never built from raw `Host`.
- [ ] Host allowlist/challenge routing prevents Host-header injection and cache poisoning.
- [ ] Redirects preserve HTTPS without looping; unsafe API methods do not rely on redirects to preserve payloads/CSRF.
- [ ] Edge and Spring emit neither conflicting nor unmanaged duplicate HSTS/CSP headers.
- [ ] New gateway enforces appropriate request-body/file/part/header limits and timeouts; CORS never substitutes for body limits.
- [ ] Rate-limit keys do not rely on spoofed forwarded IPs; actor/tenant quotas do not collide on proxy changes.
- [ ] WebSocket/SSE Upgrade, heartbeats, idle timeouts, `Origin`/auth, and CSP `connect-src` tested via public ingress.
- [ ] Outbound `WebClient`, webhooks/mTLS, and partner DNS/certificate allowlists updated.
- [ ] Private CDN caching, `Vary`, and owner access cannot serve cross-user responses.
- [ ] Retry/idempotency/queue policies defined for in-flight webhook jobs and legacy signed URLs.

### 26.4. Testing, Rollout, and Monitoring

- [ ] `MockMvc`/`WebTestClient` test preflights for old/new/unknown origins, roles, CSRF, and HSTS (where applicable).
- [ ] Real browser integration tests cover cookies, `SameSite`, CORS, CSP, and OIDC callbacks.
- [ ] TLS/SNI hostname verification run against **public ingress** for each host.
- [ ] Synthetic login/logout, Bearer API, and A/B-tenant private document tests active.
- [ ] Uploads/downloads/signed URLs, WS/SSE, and `Cache-Control` tested through gateway.
- [ ] Baseline vs canary error rates compared for login, CSRF 403, CORS 403, 413, 429, 502, and redirect loops.
- [ ] Certificate renewal alerts configured with owners, thresholds, on-call, and backup cert rotation.
- [ ] HSTS and preload rollouts have separate plans rather than high-risk cutover-day flips.
- [ ] Feature flags/traffic weights/canary and stop criteria grounded in security invariants.
- [ ] Legacy hostname HTTPS stays active as long as needed; rollback never requires disabling TLS/CSRF/auth.
- [ ] Unused origins/callbacks/DNS/credentials/old trust rules scheduled for removal post-decommission.
- [ ] Incident runbooks separate app, CDN, DNS, IdP, and browser issues with assigned alert owners.
- [ ] Logs exclude raw session cookies, CSRF tokens, OAuth codes/states, Bearer tokens, and reset links.
- [ ] Post-cutover review scheduled with owner sign-off and risk-register updates.

## 27. Case Studies: Three Seemingly Simple Changes Causing Distinct Incidents

### 27.1. Scenario A — Moving Frontend to a New Registrable Domain

**Change:** `portal.old-example.test` → `app.new-example.test`, while the API hostname stays unchanged.

**Symptoms:** page loads, yet `fetch` API calls return 401 even though login on the old host succeeded.

**Reasoning:**

1. TLS and frontend HTML may already be valid.
2. Fetching from the new site to the old API host altered the **schemeful-site relationship**.
3. Modern browsers withhold `SameSite=Lax` cookies on cross-site XHR/fetch; passing the new CORS allowlist alone does not attach cookies.
4. Old host-only session cookies belonged to the old API/host and are unreadable by the new frontend; CSRF token bootstrap can also break.
5. The fix requires redesigning browser-to-API trust: move the API onto the same new site, adopt a same-origin backend-for-frontend, or implement a supported flow — never weaken roles/CSRF to dodge 401s.

**Incident-closing tests:** browser E2E with old/new users, actual `Cookie` headers, valid/missing CSRF POSTs, owner permissions, and OIDC callbacks; confirm zero unexpected 403/401s on valid flows.

### 27.2. Scenario B — New CDN Terminates TLS, Causing Spring Redirect Loops

**Change:** browser TLS terminates at the CDN; Spring receives internal HTTP.

**Symptoms:** browsers visiting `https://app.new-example.test` loop indefinitely, or OAuth redirect URIs become `http://internal-host:8080`.

**Reasoning:**

1. Public HTTPS at the edge may be fine; the break is in **external request scheme/host propagation**.
2. Forwarded headers are missing or stripped, or Spring's forwarding strategy mismatches the proxy.
3. Turning on trust for arbitrary internet-supplied forwarded headers to "fix" this creates **host-header/forwarded spoofing risk**.
4. You need ingress sanitization, blocked direct-to-origin access, proper Boot strategy config, and verified absolute URL generation.
5. Spring-emitted HSTS can also vanish because the app sees an "insecure" request.

**Incident-closing tests:** trace public redirect chains, check `Set-Cookie Secure`, HSTS, OAuth callback host/scheme, rejection of spoofed `Forwarded` headers, and 502/health metrics.

### 27.3. Scenario C — Enabling HSTS `includeSubDomains` on a Multi-Service Domain

**Change:** `example.test` emits `Strict-Transport-Security: max-age=31536000; includeSubDomains`.

**Symptoms:** previously HTTP-only `legacy.example.test` suddenly becomes unreachable in browsers with cached HSTS state.

**Reasoning:**

1. Browsers inherit the parent domain's policy onto child hosts.
2. Changing DNS while the child remains HTTP-only fixes nothing; browsers keep forcing HTTPS.
3. `max-age=0` on the child does not cancel the parent policy; preload adds a separate lifecycle.
4. The safe fix is provisioning valid HTTPS for the child or migrating all subdomains before enabling `includeSubDomains`.
5. Never pass `--insecure` in browser automation or disable certificate validation to force tests green.

**Incident-closing tests:** subdomain inventory, public TLS handshakes per host, tests with browser profiles holding cached HSTS state, and a rollback runbook free of plain HTTP assumptions.

## 28. Capstone Lab: 48-Hour Cutover Plan and Security Verification

**Context:** DocumentHub runs a Spring Boot Servlet app and a separate Reactive service with browser cookie sessions, OIDC login, CSRF-protected POSTs, a mobile Bearer API, public downloads, and inbound webhooks. During transition, infrastructure must support both old and new hosts over HTTPS.

### 28.1. Tasks

1. **Build an asset and dependency inventory** across frontend, API, mobile, IdP, callbacks, DNS, CDN, TLS, storage, and queues.
2. **Diagram trust boundaries**: browser → CDN → TLS LB → app → DB/storage and app → partners over TLS.
3. **Create a domain migration table** listing old/new hosts, schemes, ports, owners, certificate SANs, CORS/CSP/cookie dependencies, and legacy-host shutdown criteria.
4. **Classify site/origin relationships** for every old/new flow; explain where CORS is required and where `SameSite` behavior shifts.
5. **Choose a session strategy**: re-login vs IdP SSO, explaining why host-only cookies never automatically follow to the new host.
6. **Configure a time-boxed dual-origin exact CORS allowlist** without wildcard credentials.
7. **Configure Spring Security Servlet** preserving browser-session CSRF and URL role checks; test with `MockMvc`.
8. **Configure equivalent WebFlux security** and test with `WebTestClient`; do not paste Servlet filter APIs.
9. **Audit parent/child HSTS** and decide whether `includeSubDomains`/`preload` can be enabled or must be deferred.
10. **Verify SAN/SNI/TLS chains** for frontend/API/download/IdP redirect hosts; verify appropriate edge-to-origin TLS.
11. **Design trusted forwarded headers** and external base URLs; simulate Host spoofing in ingress tests.
12. **Update OIDC redirect/logout URIs** and verify `state`/`nonce`/session correlation in a browser.
13. **Update CSP** on frontend HTML, especially `connect-src`/`form-action`/assets; run Report-Only before enforcing.
14. **Test WebSockets/SSE** from the new frontend, covering `Origin`, credentials, `Upgrade`, and idle timeouts.
15. **Test API uploads/downloads** with CSRF, body limits, signed URLs, and private CDN caching.
16. **Set up synthetic probes** for DNS, certificate expiry, TLS handshakes, GETs, login/logout, CSRF, CORS preflights, and cross-tenant access.
17. **Define stop criteria** grounded in certificate errors, invalid state, wrong-host redirects, unintended CSRF 403s, cross-tenant data leaks, and 502/503s.
18. **Simulate rollback** after users already hold HSTS/cookie state on the new host; explain what DNS edits cannot undo.
19. **Plan the decommission phase**: remove legacy CORS/CSP/IdP allowlists, unused DNS aliases/certificates, and old webhook endpoints after sunset.
20. **Write a post-cutover report** with timeline, SLIs/metrics, remaining incidents/risks, and owners.

### 28.2. Acceptance Matrix

| Condition | Expected Outcome |
| --- | --- |
| New HTTPS host | Valid certificate chain matching exact SAN/SNI |
| Approved browser origin | CORS preflight passes; authentication/CSRF still enforced on POST |
| Disallowed origin | Browser blocked from reading response by CORS; unknown Origin grants zero privilege |
| Tokenless API call | 401/denied per contract even with valid Host/Origin |
| Token with wrong tenant | Private data withheld; private storage keys unexposed |
| Browser session on new host | Cookies properly scoped; login/logout/CSRF work |
| Cookies from old host | No assumption of auto-migration; re-login/SSO strategy active |
| New-host OIDC callback | `state`/`nonce`/redirect URI align; zero redirect loops |
| HSTS with subdomains | No unintended outage on HTTP-only legacy hosts |
| CDN TLS-to-origin | Complies with policy; hostname/trust verification accurate |
| WebSocket from new frontend | `wss://`/certificate/`Origin`/auth/`Upgrade` work |
| Oversized upload | Gateway/multipart size caps still block properly |
| Legacy signed download link | Honored until expiry or safely transitioned with authorization |
| Error redirects | Never expose internal hosts or forward sessions/tokens to unapproved hosts |
| CDN cache | Never serves user A's document to user B |
| Post-canary anomaly | Alerts fire and STOP/rollback runs per runbook |
| Decommission | Zero dangling DNS, wildcard trust, or unneeded legacy callbacks remain |

**Completion criteria:** learners must go beyond updating a list of hostnames — they must prove **every trust boundary remains intact after the change** and maintain viable responses when HSTS, cookies, IdP, or TLS state cannot be reverted instantaneously.

## 29. Summary

Six principles for reviewing any domain/subdomain/TLS change in Spring Security:

1. **Hostnames are part of security architecture.** Origin/`SameSite`/cookies/certificates/SNI/CORS/CSP/HSTS/OIDC all depend on hostnames in distinct ways.
2. **Application defenses require the right enforcement point.** CORS governs browser response reads, CSRF guards unsafe browser requests, HTTPS/HSTS protects transport, route/owner authorization guards data, and gateway limits protect resources.
3. **TLS is more than an outer-edge certificate.** Check every hop, SNI/hostname verification, forwarded-proxy trust, and origin bypass paths.
4. **Cookies/sessions and HSTS hold browser-side state.** DNS rollbacks neither migrate host-only cookies nor erase cached HSTS/preload; plan migrations intentionally.
5. **Test across multiple layers.** `MockMvc`/`WebTestClient` test security filters; browser E2E tests sessions/CORS/CSRF/CSP; HTTPS probes and network checks test certificates, proxies, and public routing.
6. **Operations is part of security.** Inventories, owners, canaries, synthetic probes, alerts, rollback criteria, and legacy decommission prevent migrations from leaving long-lived attack surfaces behind.

Final review question:

> **"If users still hold cookies/HSTS from an old domain, a new proxy terminates TLS, IdP callbacks moved hosts, and the frontend calls an API on another subdomain, which layer verifies every request before data is returned or state is mutated?"**

## References

- [Spring Security — Servlet Security Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `SecurityFilterChain`, filter order, request matching.
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): CSRF tokens for browser cookie-session flows.
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter`, Reactive token flows.
- [Spring Security — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): preflight and `CorsConfigurationSource`.
- [Spring Security — WebFlux CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html): Reactive CORS configuration.
- [Spring Security — Servlet Security Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): HSTS, CSP, clickjacking, `nosniff`.
- [Spring Security — Reactive Security Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): Reactive header configuration.
- [Spring Security — Servlet Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html): cookie/session lifecycle, fixation, and logout.
- [Spring Security — OAuth2 Login](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/index.html): login redirects/callback handling.
- [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): issuer and JWT validation.
- [Spring Framework — Forwarded Headers](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html#filters-forwarded-headers): `ForwardedHeaderFilter` and trusted proxy assumptions.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html): session cookies, forwarded-header strategies, and TLS/server settings by version.
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy): origin vs browser security boundaries.
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): preflight, credentials, and `Vary`.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie): `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, and cookie prefixes.
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Strict-Transport-Security): HSTS `max-age`, `includeSubDomains`, preload.
- [MDN — Content-Security-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Content-Security-Policy): CSP sources and browser enforcement.
- [RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797): hostname-scoped HSTS mechanism.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265): cookie scope and transmission (see also current browser updates).
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): redirects, `Host`, representations, and HTTP behaviors.
- [OWASP — Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html): TLS design, certificates, and validation.
- [OWASP — HTTP Strict Transport Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Strict_Transport_Security_Cheat_Sheet.html): safe HSTS deployment.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session/cookie security.
- [OWASP — Cross-Site Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Request_Forgery_Prevention_Cheat_Sheet.html): cookie/CSRF/browser threat model.
- [OWASP — Content Security Policy Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html): CSP rollout and pitfalls.
- [OWASP — Unvalidated Redirects and Forwards Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Unvalidated_Redirects_and_Forwards_Cheat_Sheet.html): canonical hosts, redirects, and allowlists.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): password-reset URL integrity and host-header risks.
- [OWASP — Subdomain Takeover](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/02-Configuration_and_Deployment_Management_Testing/10-Test_for_Subdomain_Takeover): dangling DNS records and ownership checks.
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): upstream headers/proxy configuration.
- [NGINX — ngx_http_ssl_module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html): TLS termination and certificate mapping.
- [OpenSSL — s_client](https://docs.openssl.org/master/man1/openssl-s_client/): SNI/hostname/chain verification in TLS probes.
