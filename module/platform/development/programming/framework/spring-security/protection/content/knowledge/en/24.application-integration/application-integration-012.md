# Recording Assumptions About Clients, Credentials, and Infrastructure

## 1. The Problem: One Endpoint, Different Security Models Across Teams

A Spring Boot service handles traffic from multiple sources: a browser SPA, server-rendered web pages, mobile apps, an internal batch job, and partner webhooks. Behind the scenes, the backend sits behind a CDN, an API gateway, and a reverse proxy. The frontend team says "our API uses HTTPS and JWTs," the backend team says "REST needs no CSRF," and operations assumes the API gateway strips all untrusted headers.

All three claims **may be true along one request path and false along another**:

- The SPA sends Bearer tokens in `Authorization`, yet also sends an `HttpOnly` refresh-token cookie automatically.
- The server-rendered UI relies on `JSESSIONID` and requires CSRF on `POST`, even if API routes return JSON.
- The gateway validates Bearer tokens on `/api/**`, while `/actuator/**` arrives through a separate ingress.
- Browsers speak HTTPS to the edge, yet Spring observes plain internal HTTP unless forwarded metadata is handled properly.
- The CDN skips caching `POST`, yet accidentally caches private `GET` payloads containing user data.
- One partner signs webhooks with HMAC, while another application calls the same path relying solely on an IP allowlist without strong cryptographic authentication.

Whenever **assumptions remain unwritten rather than verifiable technical contracts**, every team configures CORS, CSRF, sessions, headers, HTTP firewalls, and authorization around a different mental model. Even a small shift in a proxy, cookie attribute, OAuth2 flow, or security chain can silently break a security invariant.

This lesson belongs to the **Application Integration** chapter in the **SPRING_SECURITY_HTTP_PROTECTION** module, which focuses on applying HTTP and browser defense layers in Spring Security—CSRF, CORS, security headers, CSP, HSTS, HTTP firewalls, and sessions—across Servlet and Reactive implementations, attack-scenario testing, and conflict diagnostics. This topic covers **"Recording Assumptions About Clients, Credentials, and Infrastructure"**: turning informal claims into an auditable security register with owners, evidence, falsification tests, and review triggers.

### Learning Objectives

After completing this lesson, you will be able to:

1. Classify browsers, SPAs, SSR/BFF apps, native mobile apps, CLIs, batch jobs, webhooks, and monitoring clients by **automatic credential attachment, origin, and control over client code**.
2. Document credential formats, storage locations, transport mechanisms, lifetimes, rotation, audience/issuer rules, revocation, and their impact on CSRF and sessions.
3. Map trust boundaries across clients, CDN/WAF, gateways, proxies, HTTP parsers, Spring Security chains, and service/data layers.
4. Author an **assumption register** with IDs, owners, evidence, counterexample tests, risks, validity windows, and statuses.
5. Determine proper boundaries for CORS, CSRF, cookies/`SameSite`, HSTS/CSP, firewalls, caching, and management exposure.
6. Distinguish Servlet `HttpSecurity` from Reactive `ServerHttpSecurity`, avoiding inferences across the non-running stack.
7. Build test suites spanning **positive paths, negative paths, cross-layer differentials, proxy bypasses, expiration/rotation, and object-level data authorization**.
8. Tie the assumption register to security reviews whenever clients, identity providers, networks, reverse proxies, Spring Boot, or Spring Security change.
9. Recognize when to record **UNKNOWN / NOT VERIFIED** and halt rollout instead of assuming a claim holds.

## 2. Moving from Verbal Claims to Verifiable Assumptions

A vague claim like "the app is safe because it uses JWTs" is insufficient. A well-formed assumption answers:

| Field | Question | Meaningful Example |
| --- | --- | --- |
| `id` | Tracking identifier? | `AUTH-03` |
| `statement` | What exact invariant is assumed? | "Browsers automatically attach session cookies only on designated paths" |
| `scope` | Which hosts, routes, clients, and environments? | `https://app.example.test/api/**` in production |
| `owner` | Who owns verification? | API security owner and platform owner |
| `source` | Where does evidence originate? | Versioned config, live HTTPS responses, integration tests |
| `threat_if_false` | What breaks if false? | CSRF, auth bypass, cookie leakage |
| `validation` | How is it proven true or false? | Cross-site browser test + cookie jar inspection + scrubbed Spring logs |
| `status` | Verified yet? | `VERIFIED`, `UNVERIFIED`, `REJECTED`, `EXPIRED` |
| `last_verified` | When was evidence produced? | Concrete release/test date |
| `review_trigger` | When must it be re-checked? | Login flow changes, CDN changes, cookie policy edits, new origins |
| `decision` | Which config depends on it? | CSRF enabled on cookie-authenticated routes |
| `fallback` | Safe posture lacking evidence? | Keep deny-by-default; do not expose origins or endpoints |

### 2.1. Four Distinct Categories That Must Never Be Mixed

- **Observed fact**: staging `Set-Cookie` responses carry `Secure` and explicit `SameSite`.
- **Testable assumption**: production clients reach the service solely through the public TLS gateway.
- **Policy decision**: all state-changing browser requests enforce CSRF protection.
- **Conditional accepted risk**: one legacy client uses an exceptional method until a documented sunset date.

A strong record separates these four clearly. Setting `server.forward-headers-strategy=framework` is a **configuration setting**, not proof that the proxy scrubs forged headers from Internet clients.

### 2.2. Keep Statuses Unambiguous

```text
PROPOSED      — newly proposed, lacking evidence
UNVERIFIED    — awaiting tests; never weaken controls based on this
VERIFIED      — backed by current version- and topology-matched evidence
REJECTED      — proven false by tests or inspection
EXPIRED       — stale evidence requiring re-verification after changes
ACCEPTED_RISK — approved exception with expiration and compensating controls
```

Never record `PASS` for an unexecuted test or a non-existent environment. Likewise, staging evidence does not automatically prove production shares the identical topology.

## 3. Map Trust Boundaries Before Configuring Anything

Suppose a system combines an SPA, an SSR backend, an API gateway, and a Spring Boot service:

```mermaid
flowchart LR
  U["Browser / Mobile / CLI"] --> E["CDN + WAF + HTTPS edge"]
  E --> G["API gateway / ingress"]
  G --> S["Spring Boot HTTP server"]
  S --> F["Spring Security chain"]
  F --> D["Service / DB owner checks"]
  J["Batch job / machine client"] --> G
  W["Webhook provider"] --> G
  O["Ops monitor"] --> M["Management listener"]
  I["Identity Provider"] -. "OIDC / OAuth2 / SAML per flow" .-> U
  I -. "Keys, issuer, metadata" .-> F
```

Each arrow represents a **contract**: who owns the connection, what HTTP/TLS transport applies, which credentials appear on that hop, whether proxies rewrite headers/methods/paths, and how the receiver validates upstream assertions.

### 3.1. Boundary #1 — Browser to Edge

Record:

- Origins, sites, hostnames, and HTTPS certificates/SNI.
- Which cookies the browser sends automatically under `Domain`/`Path`/`SameSite`/`Secure`.
- Whether JS manually attaches `Authorization` or CSRF headers.
- When frontend requests trigger CORS preflights.
- Whether edge or origin owns HTTP->HTTPS redirects and HSTS.
- Whether CSP, framing rules, and cookie flags appear cleanly on HTML, `401`, `403`, and redirects.

### 3.2. Boundary #2 — Edge/Gateway to Origin

Record:

- TLS termination vs. re-encryption or mTLS.
- Who produces `Forwarded` / `X-Forwarded-*` headers and who trusts them.
- Path rewrites, normalization, slash decoding, encoded segments, and HTTP method forwarding.
- Identity propagation: does the gateway pass through Bearer tokens untouched or mint trusted headers?
- HTTP parser rules, header/body limits, timeouts, retries, and caching.
- Whether any direct path reaches the origin bypassing the gateway.

### 3.3. Boundary #3 — Spring Security to Service Layer

Record:

- Which filter chain matches each URL/method and chain ordering.
- Authentication mechanism, CSRF repository, and session creation policy.
- Coarse URL authorization vs. **service-layer owner/tenant/resource ACLs**.
- Admin routes, Actuator endpoints, static resources, and deny-all fallbacks.
- Exception handlers, error payloads, and cache/security headers on early rejections.

### 3.4. Boundary #4 — Runtime State/Data and Control Plane

Record:

- Redis/JDBC session stores, caching proxies, and tenant-partitioned cache keys.
- Identity Provider / JWK endpoints and network trust paths.
- Split-port Actuator listeners, monitoring credentials, secret managers, and network policies.
- Logs/traces: confirm absence of raw Bearer tokens, session IDs, CSRF tokens, sensitive queries, or PII.
- Whether failover or rollback reverts to a weaker security profile.

## 4. Client Classification: "Non-Browser" Is Not Descriptive Enough

| Client | Common Credential | Auto-Attached? | Relevant CSRF/CORS | Common Pitfall |
| --- | --- | --- | --- | --- |
| SSR HTML + form | Session cookie | Sent automatically by browser cookie rules | CSRF on unsafe methods; CORS if cross-origin | `POST` forms omitting CSRF token |
| Same-origin SPA + session | Session cookie | Yes | CSRF, `SameSite`, session, CSP | Treating `SameSite` as a CSRF substitute |
| Cross-origin SPA + cookie | `SameSite=None; Secure` cookie when appropriate | Yes, subject to browser policies | Credentialed CORS + CSRF + cookie scope | Wildcard CORS or flawed refresh cookies |
| SPA + in-memory Bearer | JS attaches `Authorization: Bearer` | Not auto-attached by browser | CORS when cross-origin; check any parallel cookie flows | Trusting Bearer while ambient refresh/auth cookies exist |
| BFF/SSR | Browser->BFF cookie; BFF->API Bearer | Browser auto-sends cookies to BFF | CSRF at BFF; separate API authn/authz | Securing API while forgetting the BFF |
| Native mobile | OAuth2/OIDC tokens via SDK & system browser | Implementation-dependent | CORS usually N/A for native HTTP; check WebView cookies for CSRF | Tokens leaked in logs/URLs, weak redirect URIs |
| CLI / Batch job | Client credentials, mTLS, short-lived tokens | Explicitly attached by client code | CORS N/A; watch shared cookie-auth endpoints | Overly broad scopes |
| Webhook provider | HMAC/JWS signature, mTLS, timestamp | Sent per integration contract | CORS irrelevant | Relying on IP allowlist as auth |
| Monitoring scraper | Machine credential / mTLS | Attached by scraper | No browser CORS needed | Public Actuator or cached metrics |

**CORS is browser-enforced policy**, never API authorization. **CSRF depends on whether an external party can induce a browser to attach credentials automatically**, not whether responses are HTML or JSON. Browser APIs relying strictly on JS-attached Bearer headers carry a different threat model than session cookies, yet parallel refresh cookies, login/logout endpoints, or cookie-enabled paths must still be assessed.

### 4.1. "Site" Differs from "Origin"

An origin comprises **scheme + host + port**; browser `SameSite` cookie rules evaluate **site** (typically schemeful registrable domain). Thus `https://app.example.test` and `https://api.example.test` are **cross-origin** yet **same-site**. Consequently:

- `SameSite` does not remove the need for CORS.
- A CORS allowlist never replaces CSRF protection.
- A `Domain=.example.test` cookie travels across sibling subdomains, expanding blast radius if one subdomain is compromised.
- A compromised same-site subdomain breaks assumptions that rely solely on `SameSite`.

### 4.2. Client Inventories Must Track Flows, Not Just App Names

A single SPA often spans multiple flows:

| Flow | Actual Credential | Risk |
| --- | --- | --- |
| Login callback | Browser redirect + `state`/`nonce` + temporary cookie | Login CSRF, redirect/cookie policy |
| `GET` API | `Authorization: Bearer` in JS | Token theft via XSS, CORS |
| Token refresh | `HttpOnly` refresh cookie | Ambient cookie, CSRF/logout lifecycle |
| Document `POST` | Bearer or session cookie depending on route | Differing CSRF needs |
| File download | Browser navigation may auto-attach cookies | Caching, `Content-Disposition`, object authz |
| Logout | Cookie session, flow-specific `POST` | CSRF and session invalidation lifecycle |

A blanket claim like "the SPA uses Bearer tokens" is insufficient to justify `csrf.disable()` across **the entire application**.

## 5. Documenting Credentials: The Credential Contract

Capture at minimum:

| Attribute | Question to Answer |
| --- | --- |
| `credential_type` | Session cookie, OAuth2 access token, API key, mTLS, or webhook signature? |
| `credential_issuer` | Which IdP/service issues it and how is trust anchored? |
| `holder` | Browser JS memory, native secure storage, server-side BFF, or workload identity? |
| `transport` | Cookie, `Authorization` header, TLS client cert, or signed payload? |
| `automatic_attachment` | Auto-attached by browser or explicitly supplied by client code? |
| `scope/audience` | Valid target resource servers, tenants, and privileges? |
| `lifetime` | Expiration, idle timeout, max absolute lifetime, and refresh rules? |
| `revocation` | Logout invalidation, denylists, short TTLs, key rotation? |
| `verification` | Signature/JWKS, `iss`/`aud`/`exp`, session lookup, or HMAC check? |
| `rotation` | Session fixation defense, refresh token rotation, key rollover? |
| `logging` | Guaranteed absent from URLs, exception text, and access logs? |
| `failure_contract` | `401`/`403`/`302`, retryable refresh vs. full re-authentication? |

### 5.1. Session Cookies Are Not JWTs

| Model | How the Server Verifies | Key Concerns |
| --- | --- | --- |
| `JSESSIONID` / `SESSION` | Lookup in container or Spring Session store | Cookie scope, `Secure`/`SameSite`, idle timeout, fixation, CSRF |
| Bearer JWT | Signature & claims validation per policy | `iss`/`aud`/`exp`, algorithm/key trust, authority mapping, replay/rotation |
| Opaque Bearer token | Introspection or internal token lookup | Endpoint resilience, cache invalidation, revocation, `aud`/scope |
| API key | Lookup/hash comparison/permissions | Rotation, secret leakage, scope, rate limits |
| mTLS client cert | TLS handshake + client identity mapping | CA trust chain, cert lifecycle, workload identity |
| Webhook HMAC/JWS | Raw-body verification + timestamp/nonce/secret | Replay protection, canonicalization, key rotation |

**Bearer tokens are bearer instruments:** anyone holding the raw token can replay it. Strict TLS, log redaction, and short lifetimes are mandatory; never place tokens in query strings where logs and browser history capture them.

### 5.2. Using JWTs Does Not Make the Whole App "Stateless"

An API call presenting a JWT access token might avoid `HttpSession`, yet login initiation, OAuth2 authorization requests, CSRF token repositories, or refresh-token rotation can still rely on cookies and sessions. Verify the **exact execution path** and active `SecurityContextRepository` / `SessionCreationPolicy`.

### 5.3. Token Validation and Authorization Are Two Separate Steps

A valid JWT signature proves only issuer trust and claims integrity. Serving `/api/documents/42` still requires verifying that the principal/tenant owns document 42. Never trust self-declared `tenantId` parameters or headers in place of service-layer authorization.

### 5.4. Distinguishing `401` and `403`

- `401` typically signals missing or invalid authentication; Bearer challenges may include `WWW-Authenticate`.
- `403` typically indicates an authenticated caller lacking permissions or failing CSRF validation.
- `302` may be a form-login redirect masquerading in place of an API `401`.
- `400` can originate from an HTTP firewall or parser before authentication runs.
- `429` indicates rate limiting, not bad credentials.

Never program client interceptors with "retry token refresh on every `403`," as a `403` may stem from insufficient permissions or a CSRF mismatch.

## 6. CSRF Assumption Table: Decide by Credential Flow

| Scenario | Initial Posture | Required Verification |
| --- | --- | --- |
| Browser cookie session, state-changing `POST` | Enable CSRF | Token retrieved/submitted accurately; tokenless `POST` rejected |
| SSR form `POST` | CSRF enabled | Framework renders and validates hidden input/header |
| Cookie-auth SPA with `SameSite=Lax` | Keep CSRF | `SameSite` does not replace tokens; test login/refresh/logout |
| Cross-site SPA using cookie credentials | CSRF + CORS allowlist | `SameSite=None; Secure` if needed plus safe CSRF delivery |
| Browser attaches Bearer from JS memory | CSRF may be skipped on Bearer-only endpoints | Prove cookies/Basic/ambient credentials are rejected on that route |
| Bearer SPA with refresh cookie | Refresh/logout keep CSRF threat model | Test unsafe endpoints accepting cookies |
| Native app header token | Usually outside browser CSRF | Confirm no shared WebView/session cookies exist |
| M2M client credentials | Exempt CSRF on reviewed M2M chain | Confirm browser cookies are rejected on that chain |
| HMAC-signed webhook | CSRF is not the primary control | Verify signature/timestamp/replay, method/path, and auth isolation |

**Never decide CSRF solely by labeling something "REST."** Spring Security enables CSRF for unsafe HTTP methods by default across many configurations. Whenever exempting routes, document exact matchers, credential isolation proofs, owner, tests, and review schedule.

### 6.1. Preflight Requests Carry No Session Cookies

CORS `OPTIONS` preflights omit cookies. Spring Security must process CORS prior to authentication so preflights are not rejected as unauthenticated `401`s. Never diagnose a preflight `401` as "expired token."

### 6.2. Never Confuse CSRF and CORS Protections

- CSRF stops external sites from forcing a browser to submit auto-authenticated unsafe requests without a valid token.
- CORS restricts which origins' scripts can inspect cross-origin responses.
- CORS **neither authenticates users nor authorizes objects**.
- Simple cross-site HTML form POSTs still reach the server even when CORS blocks reading the response.
- Never fix errors by combining `Access-Control-Allow-Origin: *` with credentials.

## 7. Sessions and Cookies: Explicit Assumptions to Record

| Assumption | Required Evidence |
| --- | --- |
| Session cookies target only intended hosts | HTTPS `Set-Cookie` `Domain` and `Path` headers |
| Cookies carry `Secure` flag | Browser DevTools and HTTPS E2E checks |
| `HttpOnly` shields session ID from JS | Cookie attribute verification and XSS review |
| `SameSite` matches SSO/cross-site flows | Browser tests under real origin topology |
| Idle session timeout = 20 minutes | Runtime store config and E2E expiration tests |
| Absolute session lifetime = 8 hours | Explicit server cap, distinct from idle timeout |
| CSRF tokens track session repository lifecycle | Direct store tests and stale-token `POST` rejection |
| Logout invalidates server auth session | Session store deletion and cookie expiration |
| Session ID rotates upon authentication | Integration check comparing pre/post-auth IDs |
| Multi-node apps share session state | Redis/JDBC/Spring Session resilience tests |
| CDNs never cache user/token pages | `no-store` headers plus edge cache bypass tests |

**Cookies are never scoped by TCP port.** If the main app and management endpoints share a hostname across different ports, cookies sent under `Domain`/`Path` can cross between ports. Never rely on a dedicated management port for cookie isolation.

### 7.1. `SameSite` Does Not Replace CSRF

Same-site cross-origin requests can still transmit `SameSite` cookies, and a compromised subdomain sits same-site with the main app. `SameSite` strengthens defense-in-depth without eliminating unsafe browser request risk.

### 7.2. Session Timeouts and CSRF Token Lifecycles Differ

A server session may expire while a browser tab retains both an old cookie and stale CSRF token. Subsequent calls can return `403` CSRF or `401`/login redirects. Clients must re-authenticate and refresh tokens cleanly—**never silently replay sensitive mutations**.

### 7.3. Browser Cookie Standards Keep Evolving

Browsers actively evolve third-party cookie restrictions, `SameSite` defaults, and partitioning (CHIPS). If any flow depends on cross-site cookies, record supported browsers/versions, maintain BFF fallbacks, and run cross-browser E2E tests instead of citing "it works on Chrome locally."

## 8. HTTP/TLS Infrastructure and Forwarded-Header Contracts

Typical topology:

```text
Browser -- HTTPS:443 --> CDN TLS
CDN -- HTTPS or HTTP --> Ingress
Ingress -- HTTP:8080 --> Spring Boot
```

Spring's socket may see plain HTTP even when clients use HTTPS externally. Trusted proxies pass `Forwarded` or `X-Forwarded-Proto` / `X-Forwarded-Host` so Spring emits accurate redirects, links, and cookie policies.

### 8.1. Infrastructure Fields for the Assumption Register

| Attribute | Example |
| --- | --- |
| `public_origin` | `https://app.example.test` |
| `tls_termination` | CDN, Ingress, or origin |
| `upstream_transport` | CDN->Ingress HTTPS; Ingress->Pod HTTP inside private network |
| `trusted_proxy_set` | Explicit Ingress pod CIDRs or service identities—not all IPs |
| `forwarded_header_owner` | Edge strips client values and injects verified metadata |
| `host_policy` | Approved public host accepted; unknown `Host` rejected |
| `path_rewrite` | `/public-api/**` -> `/api/**` without loosening auth |
| `http_version` | HTTP/2 at edge, HTTP/1.1 to origin |
| `error_owner` | Edge owns `502`/`503`; Spring owns chain `401`/`403`/`400` |
| `direct_origin_access` | Blocked from Internet; reachable strictly from ingress |
| `hsts_owner` | HTTPS edge—never conflicting edge + origin policies |

**Never trust `X-Forwarded-Proto: https` blindly because it appears on a request.** If Internet clients inject that header and the edge fails to strip or overwrite it, Spring mistakes an HTTP request for HTTPS.

### 8.2. Boot 3.5 and Boot 4 Use Different Property Names

For Spring Boot **3.5** behind a trusted proxy:

```properties
# One of NONE / NATIVE / FRAMEWORK depending on adapter and topology.
server.forward-headers-strategy=framework
```

- Servlet uses `ForwardedHeaderFilter` under framework handling.
- Reactive uses `ForwardedHeaderTransformer`.
- `NATIVE` mode delegates to the underlying container/runtime; verify proxy trust ranges and supported headers.

**Spring Boot 4** reorganizes forwarded-header properties (e.g., `server.request.header.forwarded.strategy`); always check your exact BOM and runtime docs. Setting `FRAMEWORK` never turns arbitrary clients into trusted proxies—the edge must sanitize headers and network controls must block direct origin access.

### 8.3. HTTP Security Extends Beyond TLS

Document clearly:

- TLS verification, SNI, certificate rotation, and internal-hop mTLS where used.
- HTTP/1.1 vs. HTTP/2/3 translation and request-target normalization.
- Header size/duplication limits, method overrides, and URL decoding.
- Request buffering, retries, body limits, and idle timeouts.
- Rate limiting keyed on validated IP, user, token, or API key.
- WAF/CDN layers as defense-in-depth—never substitutes for application authorization.

## 9. Proxy Normalization and Firewalls: Never Assume Spring Sees Unaltered URLs

Intermediate hops can diverge on:

| Input Example | Risk of Wrong Assumption |
| --- | --- |
| `/api/../admin` | Edge normalizes differently than Spring's security chain matcher |
| `/api//documents/42` | Double slashes handled inconsistently |
| `/api;v=1/private` | Semicolons/matrix variables parsed inconsistently |
| `/api%2Fprivate` | Encoded slashes decoded at only one layer |
| `%252F` | Double-decoding divergence |
| `TRACE` or extension methods | Firewall allowlist diverges from proxy/controller |
| Conflicting `Host` / `Forwarded` headers | Broken redirects or tenant routing |
| Duplicate query parameters | First-wins vs. last-wins mismatch between edge and app |

Spring Security's HTTP firewall validates request shape—it **never replaces** Netty/Tomcat parsers, gateway routers, or service-layer authorization.

Direct unit tests against `StrictHttpFirewall` or `StrictServerWebExchangeFirewall` verify only those classes; live HTTP server tests expose container parsing, while edge E2E tests expose proxy normalization and header sanitization. Insisting "every malformed payload returns 400 at every layer" misses the point: the critical invariant is that ambiguous requests **never reach higher-privilege routes or unauthorized data**.

## 10. CORS Boundaries: Which Origins, Methods, and Credentials?

Production example:

```text
SPA:      https://app.example.test
API:      https://api.example.test
Ops UI:   https://ops.example.test
Actuator: private network only
```

`SPA -> API` is **cross-origin**: browser JS requires CORS even when both hosts are same-site. Ops UI and Actuator must not automatically inherit the SPA's CORS policy.

A complete CORS assumption documents:

- Exact permitted origins (never `*` on credentialed browser calls).
- Required methods, headers, and preflight handling.
- Whether `allowCredentials` is true and why.
- Whether the app or gateway emits `Access-Control-Allow-Origin`.
- Proper `Vary: Origin` and CDN cache-key inclusion.
- Confirmation that actual requests still pass authentication, CSRF, and authorization.
- Whether `401`/`403` error responses expose needed headers to the legitimate frontend.
- Whether CDNs or proxies rewrite CORS headers.

**Never open Actuator CORS just because the main API serves a cross-origin SPA.** Prometheus and CLI tools never use CORS.

## 11. Security Headers Depend on Route, Content Type, and Hostname

| Header | Where Applied | Required Underlying Assumptions |
| --- | --- | --- |
| `Strict-Transport-Security` | HTTPS hostnames/browsers | Valid TLS, full domain/subdomain inventory, single edge/app owner |
| `Content-Security-Policy` | HTML documents (especially admin) | Script/style/connect/form allowlists, nonces/hashes, Report-Only rollout |
| `X-Content-Type-Options: nosniff` | JSON, HTML, scripts, downloads | Accurate `Content-Type` |
| `X-Frame-Options` / `frame-ancestors` | Browser-rendered admin HTML | Are any iframes intentionally permitted? |
| `Cache-Control: no-store` | Private APIs, forms, tokens, admin | CDN bypass and zero shared caching |
| `Referrer-Policy` | Browser pages | No sensitive URL/query leakage |
| `Set-Cookie` | Session/auth responses | Valid `Secure`/`HttpOnly`/`SameSite`/`Domain`/`Path` |
| `Access-Control-Allow-Origin` | Cross-origin browser routes | Strict origin allowlist; never substitutes for auth |
| `Content-Disposition` | File downloads | Safe MIME/filename handling plus authn/authz |
| `WWW-Authenticate` | API `401` responses | Clear challenge scheme without leaking internals |

Adding `frame-ancestors 'none'` to admin HTML does not protect an OPS JSON API. Select headers per response profile instead of copying one global config blindly.

### 11.1. Never Disable Cache Headers Globally for Static Assets

Content-hashed static JS/CSS can safely carry immutable long-lived caches, while `/api/me` and `/admin/dashboard` need `no-store`. Spring Security preserves `Cache-Control` explicitly emitted by controllers/resource handlers—so verify final responses per asset and CDN rather than disabling cache headers globally in the DSL.

### 11.2. HSTS Is Never Scoped to `/admin/**` Only

Browsers enforce HSTS per hostname, not per path. Before enabling `includeSubDomains`, inventory every internal ops or legacy HTTP-only subdomain. Browsers ignore HSTS received over plain HTTP.

## 12. Operational Management Is a Distinct Client and Trust Boundary

`/actuator/health`, `/actuator/prometheus`, `/actuator/info`, `/actuator/loggers`, and `/actuator/env` serve distinct operational roles. Application admins are not automatically OPS admins.

Record explicitly:

- Which endpoints are **exposed** over HTTP (Boot 3.5 defaults to `health` only)—never default to `*`.
- Whether management shares the main port or uses `management.server.port`, and where each listener is reachable.
- Whether monitoring scrapers use mTLS, Basic auth, Bearer tokens, or workload identity.
- Which networks may query `health` anonymously without exposing `details`.
- Whether business admins lacking `ROLE_OPS` are denied Actuator access.
- That split-port management never isolates browser session cookies automatically (cookies ignore TCP port).
- Whether management port headers differ due to separate web contexts or security chains.
- That `/livez` and `/readyz` probes on the main port (when additional paths are enabled) are tested independently.

Network isolation, endpoint exposure, and authorization are **three separate layers**—never use `X-Frame-Options` or CORS in their place.

## 13. Environment and Source-of-Truth Assumptions

| Config / Path | Local Dev | CI Integration | Staging | Production |
| --- | --- | --- | --- | --- |
| Browser origins | `localhost` | test origins | staging hostname | public hostname |
| TLS termination | Often none | test TLS proxy | ingress | CDN + ingress |
| Authentication | Mock user / test IdP | test IdP | staging IdP | production IdP |
| Session store | In-memory | Test Redis | Staging Redis | HA Redis/JDBC |
| CORS policy | `localhost` allowlist | E2E allowlist | staging allowlist | strict production list |
| CSRF | Match threat model | Negative tests | Real policy | Real policy |
| Security chains | May be overridden/mocked | Integration | Identical topology | Identical topology |
| Management port | Local only | Test port | Private listener | Private listener |
| CDN caching | Absent | Simulated proxy | Staging edge | Production edge |
| IdP key rotation | Static | Simulated rollover | Staging keys | Live keys/rollover |

**Environment differences are assumptions to document, not excuses to skip verification.** If CI uses `@WithMockUser` while production validates JWTs, add real HTTP JWT tests. If staging omits a CDN, test CDN rules separately or mark CDN coverage unverified.

### 13.1. Test Evidence Must Track Exact Software Versions

Record Spring Boot, Spring Security, Spring Framework, Reactor Netty/Tomcat, proxy/CDN/WAF, JDK, OAuth2 provider configuration, and artifact digests used during testing. `VERIFIED` status expires whenever any assumption-bearing component changes.

## 14. Core Assumption Matrix: Implementation Template

| ID | Assumption | Risk If False | Minimum Evidence |
| --- | --- | --- | --- |
| CLI-01 | Browser frontends use only listed origins | Broken or over-permissive cross-origin CORS/cookies | Browser network trace + deployed origins |
| CLI-02 | SPA attaches Bearer manually on Bearer-only APIs | Broken CSRF safety if cookies remain accepted | Negative cookie-only request test |
| CLI-03 | Refresh endpoint relies on `HttpOnly` cookie | CSRF / refresh bypass | Request credential matrix |
| AUTH-01 | JWT trusts strictly approved issuer/audience/keys | Token confusion | Bad `iss`/`aud`/signature tests |
| AUTH-02 | M2M tokens hold least-privilege scopes | Privilege escalation | Scope/role negative tests |
| AUTH-03 | Authenticated users still pass owner/tenant checks | IDOR | Alice/Bob cross-tenant tests |
| SESS-01 | Session cookies enforce `Secure`/`HttpOnly`/`SameSite` | Credential theft / cross-site sends | HTTPS browser + response headers |
| SESS-02 | Timeouts and rotation follow policy | Stale logins / session fixation | Live HTTP session store tests |
| CSRF-01 | Unsafe cookie-auth calls require valid tokens | Cross-site state mutation | Missing/invalid/valid CSRF tests |
| CORS-01 | No wildcard credentialed CORS | Cross-origin data leakage | Foreign `Origin` tests |
| EDGE-01 | Edge strips client-supplied `Forwarded`/`X-Forwarded-*` | Host/scheme spoofing | Forged-header tests via edge |
| EDGE-02 | Origin unreachable bypassing proxy | WAF/TLS/auth bypass | Direct network reachability test |
| EDGE-03 | URI normalization never bypasses chains | ACL mismatch | Raw multi-hop path tests |
| CACHE-01 | Private responses bypass shared caches | Cross-user data leaks | Two-principal CDN cache tests |
| HDR-01 | Single clear owner for HSTS/CSP/frame/`nosniff` | Header collisions / broken UI | Public HTTPS 200/401/403/5xx tests |
| OPS-01 | Management exposure/roles/network enforced | Secrets/ops endpoint leaks | Scraper/anonymous/role tests |
| OBS-01 | Logs/traces redact secrets | Token/session exposure | Log redaction audit |
| ROLLOUT-01 | Rollbacks preserve security invariants | Silent security regressions | Run negative suite on rollback |

## 15. Ready-to-Use Assumption Register Template

A Markdown doc or ADR stored in the repository can track structured data as shown below. This is an **in-lesson illustrative template**, not a directive to create extra repository files or modify module metadata.

```yaml
document:
  id: SEC-ASSUMPTIONS-2026-01
  service: SPRING_SECURITY_HTTP_PROTECTION
  scope: "Browser, API, and gateway boundaries of the document app"
  runtime:
    spring_boot: "3.5.x - verify runtime patch"
    spring_security: "6.5.x - verify runtime patch"
    stack: "SERVLET|REACTIVE"
    public_origin: "https://app.example.test"
  owners:
    client: frontend-team
    application: api-team
    identity: iam-team
    infrastructure: platform-team
    security_review: appsec-team
  review:
    last_reviewed: "2026-11-26"
    next_review: "per release/change trigger"
    triggers:
      - "Add browser origin or mobile client"
      - "Change cookie/session or refresh-token flow"
      - "Change OAuth2 issuer, audience, or token lifetime"
      - "Modify TLS termination, gateway, or forwarded headers"
      - "Expose Actuator endpoints or modify CDN cache rules"

assumptions:
  - id: CLI-02
    statement: "/m2m/** accepts only explicitly attached Bearer tokens"
    scope: "PRODUCTION /m2m/**"
    status: UNVERIFIED
    owner: api-team
    threat_if_false: "CSRF wrongly disabled on a route accepting cookies"
    evidence_required:
      - "Integration test rejecting cookie-only POST"
      - "OAuth2 Bearer validation against live HTTP server"
      - "Confirm zero session auth on /m2m/**"
    decision: "Exempt CSRF on /m2m/** chain only after VERIFIED"
    fallback: "Keep CSRF / deny-by-default until verified"

  - id: EDGE-01
    statement: "Edge strips client-supplied forwarded headers"
    scope: "Public HTTPS ingress to Spring origin"
    status: UNVERIFIED
    owner: platform-team
    threat_if_false: "Spoofed scheme/host corrupts redirects and auth decisions"
    evidence_required:
      - "Ingress config review"
      - "Negative test sending Host/X-Forwarded-Proto from staging Internet"
      - "Confirm origin unreachable except via approved ingress"
    fallback: "Never trust external forwarded metadata in the app"

  - id: AUTH-03
    statement: "Document reads enforce principal and tenant checks"
    scope: "GET /api/documents/{id}"
    status: VERIFIED
    owner: api-team
    evidence_required:
      - "Alice/Red reads 42 successfully"
      - "Bob/Blue reading 42 is denied"
      - "Identical check through edge after path rewrite"
    review_trigger: "Route, auth claims, or ownership model changes"
```

### 15.1. Mark `VERIFIED` Only with Real Evidence

`AUTH-03` above is purely a **formatting illustration**, not a claim that a real app was tested. Replace placeholders with dated, versioned test artifacts and links strictly to **redacted** logs or summaries—never embed raw JWTs, session IDs, or CSRF tokens in the assumption register.

### 15.2. Do Not Turn Documentation into a Secrets Dump

Documents committed to Git **must never contain**:

- Private keys, API keys, OAuth2 client secrets, or webhook HMAC secrets.
- Active Bearer tokens, real session cookies, or live CSRF tokens.
- Raw HTTP dumps containing PII, `code`/`state` queries, or credentials.
- Sensitive internal IPs or hostnames restricted from disclosure.
- Unsalted hashes of session IDs that permit unintended correlation or re-identification.

Store only **secret references** (such as Secret Manager key names) and synthetic test fixtures. Enforce strict access controls and retention on observability logs storing evidence.

## 16. Turning Assumptions into Configuration: Splitting Two Credential Boundaries

Verified policy assumptions:

- `/m2m/**`: non-browser clients, **Bearer-only**, rejects cookie/session credentials, creates no sessions. With zero ambient browser credentials on this route, the team approved a narrow CSRF exemption.
- `/ui/**` and `/api/**`: form-login browsers using session cookies; default CSRF remains active on unsafe methods.
- `/public/**`: public routes still traversing the security chain for response headers.
- `/admin/**`: requires `ROLE_APP_ADMIN`.
- All other URLs: deny all.
- `/actuator/**`: managed under dedicated OPS/network policies; never accidentally exposed just because this snippet omits the Actuator chain.

### 16.1. Spring Security 6.5 Servlet Configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class CredentialBoundariesServlet {

    @Bean
    @Order(1)
    SecurityFilterChain machineApi(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/m2m/**")
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            // Allowed only for M2M Bearer-only traffic proven to reject
            // ambient browser credentials.
            .csrf(csrf -> csrf.disable())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/m2m/health").authenticated()
                .requestMatchers("/m2m/jobs/**").hasAuthority("SCOPE_jobs")
                .anyRequest().denyAll())
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain browserAndFallback(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**", "/login").permitAll()
                .requestMatchers("/admin/**").hasRole("APP_ADMIN")
                .requestMatchers("/ui/**", "/api/**").authenticated()
                .anyRequest().denyAll())
            .formLogin(Customizer.withDefaults())
            // Keep default CSRF enabled; never disable here.
            .csrf(Customizer.withDefaults())
            .build();
    }
}
```

This is a **conditional pattern**, not blanket permission to disable CSRF on any API labeled M2M. It requires compatible resource server / JOSE dependencies, a valid `JwtDecoder` or issuer/JWK config, a form-login authentication provider, and controllers/test fixtures.

**Crucial distinction:** `SessionCreationPolicy.STATELESS` on the M2M chain prevents reading or saving `SecurityContext` in `HttpSession`; it **does not prove** cookies or browser credentials aren't accepted by another filter or gateway. Always write negative cookie-only tests. When a gateway translates identity into trusted headers, document a separate config and threat model.

### 16.2. Scope and Limitations of the Servlet Example

- `/login` is permitted by the fallback chain; login `POST` still enforces CSRF by default.
- There is no `.permitAll()` on `/**` or `/actuator/**`.
- URL rules alone are insufficient: `/api/documents/{id}` still needs service-layer owner/tenant checks.
- Never grant `SCOPE_jobs` from a self-asserted `X-Role` header.
- If any route accepts both cookies and Bearer tokens, re-evaluate the entire CSRF exemption.
- If M2M traffic uses Basic auth that browsers can cache and auto-attach, never blindly apply Bearer-only assumptions without re-evaluating CSRF.
- Error responses, CORS, and HTTPS redirects must align with distinct browser vs. M2M response contracts.

## 17. Reactive Configuration for the Same Assumptions

In WebFlux, use `SecurityWebFilterChain` and `ServerHttpSecurity`. Never port Servlet `SecurityFilterChain` idioms verbatim into Reactive.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

@Configuration
class CredentialBoundariesReactive {

    @Bean
    @Order(1)
    SecurityWebFilterChain machineApi(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher("/m2m/**"))
            // CSRF exemption scoped strictly to M2M Bearer-only chain.
            .csrf(csrf -> csrf.disable())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            .authorizeExchange(auth -> auth
                .pathMatchers("/m2m/health").authenticated()
                .pathMatchers("/m2m/jobs/**")
                    .hasAuthority("SCOPE_jobs")
                .anyExchange().denyAll())
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain browserAndFallback(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/public/**", "/login").permitAll()
                .pathMatchers("/admin/**").hasRole("APP_ADMIN")
                .pathMatchers("/ui/**", "/api/**").authenticated()
                .anyExchange().denyAll())
            .formLogin(Customizer.withDefaults())
            // Keep CSRF enabled on the browser chain.
            .csrf(Customizer.withDefaults())
            .build();
    }
}
```

Note that this Spring Security 6.5 sample assumes production login/cookie infrastructure and illustrates **trust boundaries and authorization** only, not a complete production application. `ReactiveSecurityContextHolder` and `WebSession` behave differently from Servlet `HttpSession`. Across multiple `SecurityWebFilterChain` beans, always ensure proper `@Order` and a **catch-all fallback**.

### 17.1. Why "Stateless" Cannot Be Asserted via One Reactive Property Alone

Depending on configuration, WebFlux may store `SecurityContext` or sessions in `ServerSecurityContextRepository` / `WebSession`; Servlet's `SessionCreationPolicy.STATELESS` does not apply directly to Reactive APIs. Verify stateless Bearer behavior by proving **zero session cookies or session side effects**, not by hoping for identical DSL flags.

### 17.2. Same Security Policy, Different API Contracts

| Item | Servlet | Reactive |
| --- | --- | --- |
| Chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| DSL | `HttpSecurity` | `ServerHttpSecurity` |
| Matcher | `securityMatcher("/m2m/**")` | `PathPatternParserServerWebExchangeMatcher` |
| Authorization | `authorizeHttpRequests` | `authorizeExchange` |
| CSRF filter | `CsrfFilter` | `CsrfWebFilter` |
| CORS integration | Servlet `CorsFilter` / source | Reactive `CorsWebFilter` / source |
| Session | `HttpSession` | `WebSession` |
| JWT resource server | Servlet security context | Reactive security context |
| Unit/integration tests | `MockMvc` | `WebTestClient` |
| HTTP server | Tomcat / Jetty / Undertow / ... | Reactor Netty or Reactive adapter |

Never extrapolate from a Servlet mock test that Reactive Netty will parse URIs, headers, and forwarded metadata identically.

## 18. CORS Configuration Must Have an Explicit Owner and Tests

Example CORS configuration source **for the main browser API** on Servlet:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class BrowserApiCors {

    @Bean
    UrlBasedCorsConfigurationSource corsConfigurationSource() {
        var config = new CorsConfiguration();
        config.setAllowedOrigins(
            List.of("https://app.example.test"));
        config.setAllowedMethods(
            List.of("GET", "POST", "PUT", "DELETE"));
        config.setAllowedHeaders(
            List.of("Content-Type", "X-CSRF-TOKEN"));
        config.setAllowCredentials(true);

        var source = new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/ui/**", config);
        source.registerCorsConfiguration("/api/**", config);
        return source;
    }
}
```

In Servlet chains, enable `http.cors(Customizer.withDefaults())` on the browser chain when not auto-wired, and confirm CORS runs ahead of authentication. When multiple CORS sources or chains exist, bind the right source explicitly per chain.

**Important:** This example applies only when `https://app.example.test` genuinely needs credentialed cross-origin API access. If app and API share the same origin, keep CORS closed. Browser cookie policies and CSRF remain independent controls.

In Reactive, configure `CorsWebFilter` or a reactive `CorsConfigurationSource` from `org.springframework.web.cors.reactive`, matching routes and origins cleanly. Never import Servlet's `org.springframework.web.cors.UrlBasedCorsConfigurationSource` into WebFlux assuming it will apply. Verify preflight and actual requests on the real stack.

### 18.1. CORS Verification Questions

- Do `OPTIONS` preflights from allowed origins succeed without cookies?
- Are disallowed methods and headers rejected?
- Do unknown origins receive zero credential-allowing CORS headers?
- Do actual `POST` requests still enforce session/auth and CSRF tokens when cookie-backed?
- Is `Vary: Origin` emitted whenever responses depend on `Origin`?
- Does CDN caching key on `Origin` alongside `Access-Control-Allow-Origin`?
- Do allowed `Origin` schemes and hosts match exact public HTTPS domains?
- Can authorized frontends read `401`/`403` error payloads when required by contract?

Never broadcast CSRF tokens to arbitrary `Origin`s simply to suppress browser CORS errors.

## 19. From Assumptions to Servlet Tests: `MockMvc`

Create an endpoint fixture:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class UiSettingsFixture {

    @PostMapping("/ui/settings")
    ResponseEntity<Void> update() {
        // Test fixture; production must verify owner/tenant
        // and prevent unauthorized state mutations.
        return ResponseEntity.noContent().build();
    }
}
```

Testing credential assumptions with `MockMvc`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CredentialAssumptionsServletTest {

    @Autowired MockMvc mvc;

    @Test
    void browserPostWithoutCsrfIsForbidden() throws Exception {
        mvc.perform(post("/ui/settings")
                .with(user("alice").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void browserPostWithCsrfCanReachController() throws Exception {
        mvc.perform(post("/ui/settings")
                .with(user("alice").roles("USER"))
                .with(csrf()))
            .andExpect(status().isNoContent());
    }

    @Test
    void anonymousMachinePostIsNotAllowed() throws Exception {
        mvc.perform(post("/m2m/jobs/run"))
            .andExpect(status().isUnauthorized());
    }
}
```

Assumptions behind this test suite:

- Both security chains from Section 16 are active.
- `/ui/settings` controller fixture exists and permits the test user.
- The M2M chain has JWT resource server decoding/config wired for tests.
- `@AutoConfigureMockMvc` includes Spring Security filters.

These tests verify **filter and authorization routing on mock requests**. They **do not prove** live JWT signature/issuer/audience validation, real browser cookie attachment, or absence of gateway bypasses.

### 19.1. Mock JWT Tests Do Not Replace Cryptographic Validation Tests

`spring-security-test`'s `jwt()` post-processor impersonates a token, which is convenient for testing authority mapping while bypassing JWK fetches and signature checks. Always maintain separate tests sending:

- Forged JWTs with invalid signature, issuer, or audience;
- Expired JWTs;
- Valid JWTs missing required scopes;
- Valid JWTs holding approved scopes;
- Cookie-only requests targeting Bearer-only routes.

Run these against a live HTTP server and trusted test issuer/JWKS fixture—never use production tokens.

## 20. From Assumptions to Reactive Tests: `WebTestClient`

In WebFlux, combine `spring-security-test` with mock integration:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@SpringBootTest(properties =
    "spring.main.web-application-type=reactive")
@AutoConfigureWebTestClient
class CredentialAssumptionsReactiveTest {

    @Autowired WebTestClient client;

    @Test
    void browserPostWithoutCsrfIsForbidden() {
        client.mutateWith(mockUser("alice").roles("USER"))
            .post().uri("/ui/settings")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void browserPostWithCsrfIsAccepted() {
        client.mutateWith(mockUser("alice").roles("USER"))
            .mutateWith(csrf())
            .post().uri("/ui/settings")
            .exchange()
            .expectStatus().isNoContent();
    }

    @Test
    void publicGetStillWorks() {
        client.get().uri("/public/ping")
            .exchange()
            .expectStatus().isOk();
    }
}
```

Ensure matching Reactive controllers/fixtures and Section 17 chains exist, and `/public/ping` returns 200. `mutateWith(mockUser())` and `mutateWith(csrf())` run against mock WebFlux integration rather than real browser cookies or wire HTTP parsers.

### 20.1. A Real HTTP Server Remains Mandatory for Topology Assumptions

Use `@SpringBootTest(webEnvironment = RANDOM_PORT)` with `WebTestClient.bindToServer()` (or `TestRestTemplate`/real HTTP clients for Servlet) to exercise TCP and real HTTP parsing. When validating proxies, CORS, or TLS, test through staging ingress/CDN rather than localhost alone.

### 20.2. Why `MockMvc` / `WebTestClient` Alone Are Insufficient

- Mock users do not exercise IdP interactions or key rotation.
- Mock `https` requests perform no TLS handshake.
- Mock forwarded headers do not prove the edge sanitized forged client headers.
- Mock CSRF tokens do not simulate expired sessions.
- Mock paths do not prove real HTTP clients, proxies, and servers preserve raw request targets.
- Mock authorization checks do not exercise tenant isolation in real database queries.

Keep **unit**, **application integration**, and **edge-to-origin E2E** verification cleanly layered.

## 21. E2E Verification of Infrastructure Assumptions

Inside an authorized staging environment, for example:

```bash
# 1. Public HTTPS health/ping: verify TLS and response headers.
curl --http1.1 --silent --show-error \
  --dump-header - --output /dev/null \
  'https://app.example.test/public/ping'

# 2. Avoid auto-following redirects to inspect the first HTTP hop.
curl --http1.1 --silent --show-error \
  --dump-header - --output /dev/null \
  'http://app.example.test/public/ping'

# 3. Send unnormalized raw path from curl.
curl --http1.1 -i --path-as-is \
  'https://app.example.test/api/../admin/reports'

# 4. CORS preflight with explicit Origin.
curl --http1.1 -i -X OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type,x-csrf-token' \
  'https://api.example.test/api/documents'

# 5. TRACE method blocked at an appropriate layer.
curl --http1.1 -i -X TRACE \
  'https://api.example.test/public/ping'
```

`example.test` hosts are placeholders. Run only against authorized test infrastructure with synthetic fixtures—never send production cookies or Bearer tokens, and never pass `--insecure` to bypass TLS verification.

### 21.1. `--path-as-is` Does Not Stop Proxy Normalization

`curl --path-as-is` stops `curl` from collapsing dot segments locally; CDNs, NGINX, Ingress, or Netty may still normalize or reject them. Compare the client's raw request target, rewritten proxy URI, Spring-observed path, and matched security chain via scrubbed telemetry.

### 21.2. Negative Tests for Forged Headers

Inside an authorized test environment:

- Send `X-Forwarded-Proto: https` on a plain HTTP request to the edge; confirm HTTPS redirect is not bypassed.
- Send `X-Forwarded-Host: attacker.invalid`; confirm `Location` headers never redirect to attacker hosts.
- Send conflicting `Forwarded` and `X-Forwarded-*` headers; confirm edge strips/normalizes cleanly.
- Verify direct origin requests from untrusted networks fail closed.
- Confirm `Host` alone never grants tenant access without an authenticated principal check.

This verifies **trust boundaries**—never attempt unauthorized gateway bypasses or unapproved scanning.

### 21.3. HSTS, CSP, and Early Edge Errors

Receiving HSTS over plain HTTP does not prove browsers accept it (RFC 6797 restricts acceptance to trusted HTTPS). Verify admin CSP in real browsers/Report-Only mode, and match `X-Content-Type-Options` with valid content types.

Edge-generated `502` errors never reach Spring Security; test edge error baseline headers separately rather than assuming Spring's header writers failed.

## 22. Verification Matrix: Every Assumption Requires a Falsification Test

| ID | Positive Test | Negative / Counterexample Test | Level |
| --- | --- | --- | --- |
| CLI-01 | Trusted SPA origin calls API | Unlisted origin cannot read credentialed responses | Browser + edge |
| CLI-02 | Bearer-only request succeeds | Cookie-only unsafe request does not authenticate | Real HTTP |
| CLI-03 | Valid refresh flow succeeds | Cross-site refresh blocked cleanly | Browser |
| AUTH-01 | JWT matching `iss`/`aud`/`exp`/sig accepted | Wrong `iss`, `aud`, signature, or expired rejected | Decoder + real HTTP |
| AUTH-02 | Machine token with `jobs` scope reaches route | Missing scope or wrong audience denied | Integration |
| AUTH-03 | Alice/Red reads doc 42 | Bob/Blue denied doc 42 despite valid ID | Service + edge |
| SESS-01 | `Secure`/`HttpOnly`/`SameSite` over HTTPS | Cookies not improperly sent/accepted cross-site | Browser |
| SESS-02 | Active session succeeds | Expired session never revives via old cookie | Real session store |
| CSRF-01 | Form/session `POST` with valid token succeeds | Missing/wrong/stale token mutates nothing | Mock + real HTTP |
| CORS-01 | Allowed-origin preflight succeeds | Unknown `Origin` denied credentialed CORS | Browser + edge |
| EDGE-01 | Trusted proxy `XFP` honored | Client-forged `XFP`/`Forwarded` ignored | Edge E2E |
| EDGE-02 | Ingress->origin succeeds | Untrusted network cannot reach origin directly | Network test |
| EDGE-03 | Canonical route authorized properly | Dots/semicolons/encoded slashes never bypass auth | Edge + origin |
| CACHE-01 | User A gets User A's payload | User B never gets User A's cached body | Browser/CDN |
| HDR-01 | Valid HTTPS emits HSTS/CSP/`no-store` | HTTP HSTS ignored by browsers; CSP conflicts flagged | Browser + edge |
| OPS-01 | Authorized scraper reads metrics | Anonymous blocked from `env`/`loggers`/`heapdump` | Network + auth |
| OBS-01 | Traces carry synthetic request ID | Zero tokens, PII, or raw credentials logged | Controlled log audit |
| ROLLOUT-01 | New release preserves invariants | Rollbacks and feature flags preserve protections | Release regression |

### 22.1. Define Unambiguous Failure Criteria

Asserting "status is not 200" can miss handlers that mutate state before throwing an access error. For unsafe requests lacking auth or CSRF, assert **zero database/state mutations** and zero downstream side effects (emails, payments, jobs).

For owner/tenant boundaries, assert bodies and caches leak zero foreign data rather than checking status alone. For proxy headers, inspect generated schemes, hosts, and redirect `Location`s rather than merely checking for a `400`.

## 23. Investigation Runbook When Reality Contradicts Assumptions

Suppose after swapping the API gateway, the UI hits `403` on `POST` and some `Location` headers expose internal hosts:

1. Identify the exact request, client, and flow; **never blame every `403` on CSRF**.
2. Capture redacted evidence: public `Origin`, method, status, route category, request ID, and instance.
3. Determine the route's actual authentication mechanism: cookie/session, Bearer, Basic, or mTLS.
4. For cookie routes, inspect CSRF token presence, session state, `SameSite`, and credentials mode.
5. For Bearer routes, verify issuer, audience, scope, signature/expiration, and authority mapping.
6. Check `OPTIONS` CORS preflight ordering ahead of auth plus origin/method/header allowlists.
7. Check TLS edge, forwarded scheme/host headers, redirect generation, and unknown-`Host` handling.
8. Inspect path rewrites, selected security chain, and service-layer owner/tenant checks.
9. Compare direct-to-origin vs. edge E2E; `400`/`401`/`403`/`404` can come from different layers.
10. When an assumption fails, mark it `REJECTED`, assign a fix owner, add a regression test, and update config cleanly.
11. Never disable CSRF, enable `permitAll()` globally, or trust raw `X-Forwarded-*` headers just to force `200`s.
12. Re-run positive and negative suites; update ADRs/records and review dates.

### 23.1. Examples of Disproving Initial Assumptions

**Initial claim:** "The app uses JWTs only, so disabling CSRF is safe."

**New evidence:** The SPA sends `Authorization` headers on GET/POST API calls, yet automatically sends an `HttpOnly` refresh cookie on `POST /auth/refresh`.

**Conclusion:** The assumption "no unsafe endpoints carry ambient browser credentials" is **false**. Global CSRF removal is unjustified. Apply CSRF/cookie/Origin defenses to the refresh flow while keeping the M2M Bearer-only chain separate.

**Initial claim:** "The gateway guarantees HTTPS, so the app can trust forwarded headers."

**New evidence:** Plain HTTP Internet requests carrying `X-Forwarded-Proto: https` pass unmodified into the origin.

**Conclusion:** Trust boundary violated. Fix gateway header sanitization and network access controls rather than trusting client-supplied TLS assertions.

## 24. Instrumentation and Logging Must Not Violate Security Assumptions

| Safe to Log | Never Log |
| --- | --- |
| Event codes (`CSRF_MISSING`, `AUTH_INVALID`, `FORWARDED_SPOOF_BLOCKED`) | Raw CSRF tokens or session cookies |
| Route templates (`/api/documents/{id}`) | Raw URLs/queries with user PII |
| Auth category (`cookie` / `bearer`) | Raw `Authorization` headers or API keys |
| HTTP status, latency, upstream status | Sensitive JWT claims or refresh tokens |
| System-generated synthetic trace ID | Secret material or private keys |
| Release version / image digest | Unredacted `env` or `configprops` dumps |
| Allowed-origin classification | Arbitrary raw `Origin` headers as metric labels |
| Token validation failure **reason codes** | Token payloads or key material |

Logging credential category and validation outcome never justifies logging raw credential **values**. Validate or replace client-supplied `X-Request-ID` headers to prevent log injection and correlation spoofing.

When debugging HTTP firewall rejections, avoid logging raw rejected exception strings carrying malicious URLs or headers. Limit collected fields and retention on CSP violation reporting endpoints.

### 24.1. Telemetry Crosses Trust Boundaries Too

A gateway tracing header propagates through every downstream log. If Internet clients control its value, they can spoof user correlation or blow up metric cardinality. Normalize, bound length, and mint authoritative trace IDs at the edge.

## 25. Reviewing When Clients, Credentials, or Infrastructure Change

### 25.1. Mandatory Triggers to Re-Verify Assumptions

- Adding mobile clients, CLIs, webhooks, or newly supported browsers.
- Migrating an SPA from in-memory Bearer to cookie refresh or BFF.
- Enabling OAuth2 SSO or changing IdP/issuer/audience/key algorithms.
- Modifying cookie `Domain`/`SameSite`, session stores, or logout/refresh behavior.
- Adding CORS origins/methods or altering credentials mode.
- Introducing proxies, CDNs, service meshes, or changing TLS termination.
- Updating `Forwarded` header strategies or HTTP server libraries.
- Exposing new Actuator endpoints or changing management ports/network rules.
- Upgrading Spring Security, Spring Boot, Spring Framework, or Reactor Netty.
- Modifying security matchers, URL patterns, path rewrites, or authorization rules.
- Enabling caching/edge error templates or moving private routes behind a CDN.
- Adding webhook providers, signature formats, or rotating shared secrets.

### 25.2. Change Management Flow

```mermaid
flowchart TD
    A["Proposed change"] --> B["Identify affected assumptions"]
    B --> C{"Existing evidence still valid?"}
    C -- "No" --> D["Mark UNVERIFIED/EXPIRED"]
    C -- "Yes" --> E["Review threat model & test plan"]
    D --> E
    E --> F["Update security config / policy"]
    F --> G["Run positive + negative tests"]
    G --> H{"All invariants pass?"}
    H -- "No" --> I["Fix / safely roll back"]
    I --> E
    H -- "Yes" --> J["Security review / canary"]
    J --> K["Record evidence + owner + review date"]
```

Do not wait for an incident to verify assumptions like "the origin cannot be reached directly." Changes to IaC, ingress annotations, SecurityGroups/NetworkPolicies, and routing must trigger re-verification immediately.

### 25.3. Review Outcomes Must Be Concrete Decisions

Never settle for "looks good." Document:

- Did each assumption hold or fail?
- Where did trust boundaries shift?
- Which CSRF, CORS, session, JWT, header, or proxy rules changed?
- Which environment hosts positive and negative proof?
- Which regression tests entered CI and who owns them?
- Residual risks and next review deadline?
- Do rollbacks keep authn, authz, and HTTPS intact?

## 26. Sample Cross-Functional Security Review

Four distinct owners participate:

- **Frontend owner:** browser origins, cookies, SPA login/logout, and CSRF token retrieval.
- **Backend owner:** security chains, Bearer validation, service-layer ACLs, and error contracts.
- **Identity owner:** OIDC/OAuth2 flows, issuer/audience, refresh tokens, and logout/session rules.
- **Platform owner:** TLS edge, forwarded headers, CDNs, internal ingress, Actuator, and logging.

Security reviewers collect verifiable evidence rather than guessing.

| Review Question | Answer Owner | Red Flag |
| --- | --- | --- |
| Which credentials do browsers auto-send per endpoint? | Frontend + Backend | "JWT-only" alongside an active refresh cookie |
| Which JWT issuer/audience/scopes are validated? | IAM + Backend | Decoding JWT claims without verification |
| Does the service enforce owner/tenant checks? | Backend | Relying on `.authenticated()` alone |
| Which chains exempt CSRF and why? | Backend + AppSec | App-wide `csrf.disable()` |
| Which origins allow credentialed CORS? | Frontend + Backend | Wildcard origin with `credentials=true` |
| Does the edge strip forged forwarded headers? | Platform | Blind trust in client `X-Forwarded-Proto` |
| Is the management port exposed publicly? | Platform | Actuator reachable on public ingress |
| Can private APIs hit shared caches? | Platform + Backend | `Cache-Control: public` on user responses |
| How are `401`/`403`/`404`/`5xx` logged? | Backend + Platform | Tokens or cookies written to logs |
| Do E2E tests cover real topology? | QA + Platform | `MockMvc` cited as "production verified" |

Whenever an owner lacks evidence, mark the item `UNVERIFIED` and refuse policy relaxations built upon it.

## 27. Scenario Exercise

Consider a Spring Boot application featuring:

- SSR admin HTML at `https://app.example.test/admin/**` authenticated by session cookies.
- An SPA on `https://app.example.test` calling `https://api.example.test/api/**` with an in-memory Bearer token.
- An SPA refresh endpoint `POST /auth/refresh` using an `HttpOnly` cookie.
- A mobile app holding OAuth2 access tokens.
- A batch worker calling `/m2m/jobs/**` via client credentials.
- A webhook provider signing payloads with HMAC.
- A CDN terminating TLS and forwarding HTTP via Ingress to the origin.
- `management.server.port=9090` exposing health and Prometheus on a private network.
- Separate `SecurityFilterChain`s for Bearer API and browser traffic plus tenant-checked document controllers.
- CDN caching observed on some `GET` endpoints despite claims that "responses set `no-store`."
- Client-supplied `X-Forwarded-Proto` never sanitized by the platform edge.
- Post-Spring Boot upgrade issues: redirect loops and `401` on CORS preflights.

### Tasks

1. Diagram trust boundaries (`Client -> CDN -> Ingress -> Spring -> Service/DB`) and the isolated OPS path.
2. Build the client inventory separating SPA, SSR, mobile, M2M, webhook, and scraper traffic.
3. Write the credential contract for every flow, including the refresh cookie.
4. Evaluate/refute the claim "the SPA uses JWTs, so CSRF is completely unnecessary."
5. Design CORS for `app.example.test` calling `api.example.test` with and without credentials.
6. Design CSRF rules across SSR admin, the refresh endpoint, and the Bearer-only chain.
7. Specify cookie `Secure`/`HttpOnly`/`SameSite` flags and idle/absolute session timeouts.
8. Enumerate JWT issuer, audience, scope, signature, expiry, and rotation tests.
9. Design webhook signature, timestamp, and replay-window controls beyond IP allowlists.
10. Identify risks when the edge trusts client-supplied `X-Forwarded-Proto`.
11. Diagnose possible causes of redirect loops behind TLS termination.
12. Tailor HSTS/CSP/`nosniff`/`no-store` across admin HTML, API JSON, and Actuator.
13. Distinguish a CORS preflight `401` from a rejected access token `401`.
14. Implement the two Servlet security chains for browser vs. M2M traffic.
15. Implement the Reactive equivalent.
16. Write `MockMvc` tests for missing/valid CSRF and `WebTestClient` tests for WebFlux.
17. Add an E2E test verifying cookie-only requests fail on Bearer-only routes.
18. Verify Alice / Red tenant cannot read Bob / Blue tenant documents (and vice versa).
19. Verify proxy path normalization prevents `/public/../admin` bypasses.
20. Confirm `/actuator/env` stays unexposed and `/actuator/prometheus` restricts to OPS/machines.
21. Confirm the CDN never serves User A's private data to User B.
22. Assign `VERIFIED` or `UNVERIFIED` to each assumption based on real evidence.
23. Define rollout halt conditions and rollback plans if gateway/CDN behavior violates assumptions.
24. Draft an ADR summarizing cookie vs. Bearer tradeoffs, HSTS ownership, CORS ownership, and test accountability.

### Guided Reference Solutions

- Never assume "every endpoint is JWT-only": the refresh cookie introduces a separate browser-credential boundary.
- Evaluate CSRF strictly by **browser-attached credentials**, never by API naming conventions.
- CORS preflights carry no cookies/identity and must be processed ahead of authentication.
- Never trust forwarded headers not sanitized by trusted edge hops.
- Public HTTPS and internal HTTP are distinct hops; Spring's effective scheme must reflect external TLS accurately.
- JWT checks never substitute for owner/tenant checks or protect secrets leaked into logs.
- Isolate Actuator exposure, network reachability, and OPS authorization from business admin privileges.
- Origin `no-store` headers alone do not prove CDN bypass—verify end-to-end.
- Mock tests form only one tier; live HTTP servers and proxies validate real parsers and topology.
- Mark unverified claims `UNVERIFIED` with owners and test plans rather than faking `PASS`.

## 28. Pre-Deployment Handoff Checklist

- [ ] Client inventory covers browser SPA, SSR, mobile, CLI, M2M, webhooks, and monitors where applicable.
- [ ] Every key route lists an owner and authorized client profiles.
- [ ] Credential type, issuer, audience, transport, storage, lifetime, and revocation documented.
- [ ] Routes carrying ambient browser credentials (including refresh/login/logout) mapped explicitly.
- [ ] CSRF rules tied to credential models; any exemptions are chain-scoped and evidence-backed.
- [ ] CORS origins, methods, headers, credentials, and preflight ordering verified.
- [ ] JWT checks verify signature, issuer, audience, expiry, scopes, and authority mapping.
- [ ] Service layer checks owner/tenant independent of URL authentication.
- [ ] Session cookies (`Secure`/`HttpOnly`/`SameSite`) and timeouts verified against policy.
- [ ] `SameSite` and CORS never substituted for CSRF or authorization.
- [ ] Edge controls `Forwarded`/`X-Forwarded-*`; origin unreachable directly from the Internet.
- [ ] Scheme, host, and port remain accurate behind TLS proxies without redirect loops.
- [ ] HTTP method/path normalization never bypasses intended security chains.
- [ ] Single HSTS owner, tailored HTML CSP, and `nosniff` matching real `Content-Type`s verified.
- [ ] Private responses enforce `no-store` with CDN shared-cache bypass.
- [ ] Management exposure, network ACLs, and OPS auth documented and never accidentally public.
- [ ] Servlet/Reactive configs and test harnesses match actual runtime stack.
- [ ] `MockMvc`/`WebTestClient` cover CSRF, authorization, and chain selection.
- [ ] Real HTTP server tests cover JWT verification and session timeouts.
- [ ] Edge E2E tests cover TLS, CORS, forwarded headers, caching, and path normalization.
- [ ] Webhooks verify signatures, timestamp/replay windows, and key rotation.
- [ ] Logs and traces exclude tokens, cookies, CSRF tokens, PII, and raw secrets.
- [ ] Every assumption tracks ID, owner, status, evidence, scope, and review triggers.
- [ ] Zero `UNVERIFIED` assumptions used to relax security controls.
- [ ] Canary/rollback plans ready with clear halt triggers on bypass or data leaks.
- [ ] Domain expert content QA scheduled next; file readback confirms technical completeness only.

## References

- [Spring Security 6.5 — Servlet CSRF](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/csrf.html): credential-matched CSRF and SPA integration.
- [Spring Security 6.5 — Reactive CSRF](https://docs.spring.io/spring-security/reference/6.5/reactive/exploits/csrf.html): WebFlux CSRF and `ServerCsrfTokenRepository`.
- [Spring Security 6.5 — Servlet CORS](https://docs.spring.io/spring-security/reference/6.5/servlet/integrations/cors.html): preflight handling and `CorsConfigurationSource`.
- [Spring Security 6.5 — Reactive CORS](https://docs.spring.io/spring-security/reference/6.5/reactive/integrations/cors.html): `CorsWebFilter` and Reactive integration.
- [Spring Security 6.5 — Servlet Security Filter Architecture](https://docs.spring.io/spring-security/reference/6.5/servlet/architecture.html): filter ordering, `FilterChainProxy`, and `SecurityFilterChain`.
- [Spring Security 6.5 — Reactive Authorization](https://docs.spring.io/spring-security/reference/6.5/reactive/authorization/authorize-http-requests.html): `SecurityWebFilterChain` authorization.
- [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): issuer, JWT validation, and authority mapping.
- [Spring Security — WebFlux OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/jwt.html): Reactive Bearer validation.
- [Spring Boot 3.5 — Running Behind a Front-end Proxy](https://docs.spring.io/spring-boot/3.5/how-to/webserver.html): `server.forward-headers-strategy` and TLS edge handling.
- [Spring Framework — Servlet Forwarded Headers](https://docs.spring.io/spring-framework/reference/6.2/web/webmvc/filters.html): `ForwardedHeaderFilter`, trust boundaries, and `removeOnly`.
- [Spring Framework — WebFlux Filters](https://docs.spring.io/spring-framework/reference/web/webflux/filters.html): `ForwardedHeaderTransformer` in Reactive apps.
- [Spring Boot 3.5 — Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html): exposure, security, probes, and management policy.
- [Spring Security — Servlet HTTP Security Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): HSTS, CSP, caching, and `nosniff`.
- [Spring Security — Reactive HTTP Security Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): reactive header writers.
- [OWASP — Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html): assets, trust boundaries, and threat assumptions.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): authn policies and lifecycles.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): cookies and idle/absolute timeouts.
- [OWASP — Cross-Site Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF and ambient credentials.
- [OWASP — CORS Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/CORS_Security_Cheat_Sheet.html): origin allowlists, credentials, and proxies.
- [OWASP — REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): API authorization and token transport.
- [OWASP — JSON Web Token for Java](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html): JWT validation and rotation.
- [RFC 6265 — Cookies](https://www.rfc-editor.org/rfc/rfc6265.html): cookie scope and lifetimes.
- [RFC 6797 — HSTS](https://www.rfc-editor.org/rfc/rfc6797.html): HTTPS browser policy.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html): proxy metadata and trust.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): safe methods, status codes, and HTTP semantics.
