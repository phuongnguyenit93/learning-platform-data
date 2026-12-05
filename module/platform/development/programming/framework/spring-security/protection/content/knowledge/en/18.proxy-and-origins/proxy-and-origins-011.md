# Testing applications through the real deployment access path

> **Chapter:** Proxy and origins  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — configuring and testing HTTP and browser defense layers in Spring Security: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection on both Servlet and Reactive.  
> **Lesson focus:** Do not stop at `MockMvc`/`WebTestClient` calling Spring Boot directly. Verify the full path **browser → DNS/TLS/CDN/WAF/load balancer/ingress → Spring Security → application**, including cache HITs, redirects, cookies, rejected requests, and unintended access paths.

## 1. Learning outcomes

After this lesson, learners can:

1. Distinguish **direct application testing**, **reverse proxy integration testing**, and **public entry point testing** with DNS, TLS, CDN, and real browsers.
2. Establish a **deployment contract** specifying public origin, path prefixes, proxy hops, TLS termination, trusted headers, cache behavior, and authentication modes.
3. Verify Spring observes scheme/host/port/path accurately from trusted forwarding while refusing control from client-spoofed `Forwarded`/`X-Forwarded-*`.
4. Test `Location`, OAuth2/OIDC callbacks, session cookies, logout, and CSRF along the exact URL path used by browsers.
5. Verify CORS preflight, HSTS, CSP, cache headers, and HTTP firewall in **responses after all proxies**, not only backend responses.
6. Prove private data is never shared by the CDN between two real sessions or two tenants and never leaked via cache HITs.
7. Test browser-cookie chains, bearer-only APIs, webhook verifiers, and authentication/authorization with both valid and invalid requests.
8. Build a test matrix covering GET/POST/OPTIONS methods, hosts/ports/prefixes, two origins, and 200/302/401/403/404 statuses.
9. Diagnose failures at the right layer: browser, edge, CDN, ingress, Spring Security, Servlet/WebFlux, handler, or cache.
10. Integrate matching tests into CI/CD and define deployment gates, rollback steps, and incident response workflows.

**Principle:** "Green Spring tests" does not mean "safe production entry point". A request may **never hit Spring** because the CDN returns a HIT, or Spring may receive a completely different URL/header set than the browser due to proxy rewrites.

## 2. The real deployment path to test

Suppose a service has:

```text
Browser:
  https://portal.example.test:8443/academy/api/web/orders

CDN/WAF:
  checks Host, TLS, cache rules, edge headers

Load balancer / ingress:
  rewrites /academy/api/web/orders -> /api/web/orders
  passes HTTPS/public origin metadata via trusted headers

Spring Boot:
  http://learning.internal:8080/api/web/orders
  Spring Security + MVC/Servlet or WebFlux/Reactive
```

Diagram:

```mermaid
flowchart LR
    B["Browser / Mobile client"] -->|HTTPS| D["DNS + CDN / WAF\nTLS + cache"]
    D -->|"MISS / bypass"| L["LB + Ingress\nheader normalization\npath rewrite"]
    L -->|"Internal HTTP/TLS"| S["Spring Security\nServlet or Reactive"]
    S --> H["Controller / Handler"]
    H --> S
    S --> L
    L --> D
    D --> B
    D -. "HIT: skips Spring" .-> B
```

When testing, inspect **both directions**:

- Inbound: Browser creates `Origin`, `Cookie`, `Authorization`, CSRF header; CDN/LB/ingress can add/strip/overwrite headers, rewrite paths, normalize URIs, or return cached responses immediately.
- Outbound: Spring emits status/`Location`/`Set-Cookie`/CORS/HSTS/CSP/Cache-Control; proxy/CDN can cache, strip, or overwrite them; browser resolves redirects and enforces cookies/CORS/CSP/HSTS.

**Correct results must hold at the browser-facing endpoint.** Never use a direct response at `http://localhost:8080` to conclude production `Secure` cookies, HSTS, public redirects, or CORS are right.

### 2.1. Tests must be distinguished clearly

| Test type | Execution path | What it proves | What it cannot prove |
|---|---|---|---|
| Unit test | Isolated header writer/matcher/service | Component logic | Proxy/CDN/TLS |
| `MockMvc` | Servlet filter/handler test | Spring MVC/Security behavior per fixture | Native Tomcat valve, edge headers, CDN |
| `WebTestClient` bound-to-controller | Reactive handler slice | Router/handler behavior | Full WebFlux transformer/security/web server |
| App integration, random port | Spring Boot + real server | Security chain and partial native config | CDN, WAF, public DNS |
| Local proxy integration | Proxy test fixture → Spring | Simulated rewrite/forwarding contract | Live cloud/CDN policies |
| Public staging E2E | Browser/curl → full staging path | Entry point, response policy, routing, auth flows | Not automatically identical to production |
| Production smoke (authorized) | Controlled public production routes | Actual live deployment config post-release | Never run destructive tests or mutate sensitive data |

**Do not force every test to run in production.** Negative tests that mutate state or trip WAFs belong in controlled staging, while production smoke checks use low-risk, authorized, rate-limited resources.

## 3. Prepare the deployment contract before sending requests

The template below is a **decision table** supplied by operations—never guessed from headers:

| Attribute | Example value | Owner/verification |
|---|---|---|
| Public origin | `https://portal.example.test:8443` | DNS/TLS/edge |
| Public base path | `/academy` | Ingress routing |
| Backend origin | `http://learning.internal:8080` | Internal service discovery |
| Prefix strategy | Ingress strips `/academy` | Ingress rules |
| Trusted forward scheme | `X-Forwarded-Proto: https` | CDN/ingress post-sanitization |
| Trusted host/port | `portal.example.test:8443` | Host allowlist/vhost |
| Forwarded prefix | `X-Forwarded-Prefix: /academy` | Ingress route |
| Servlet/Reactive strategy | `framework` or tested native | Spring Boot/runtime |
| Session cookie | `SESSION` or `JSESSIONID` | Web stack/session integration |
| Cookie Path | `/academy` | Application/session owner |
| CORS allowlist | `https://app.example.test` | API/security owner |
| Browser auth | Session cookie + CSRF | Spring Security |
| Machine API auth | Bearer header, no cookie fallback | Spring Security |
| Webhook auth | Signature + timestamp/anti-replay | Webhook verifier |
| CDN public cache | Only static and approved shared resources | CDN cache policy |
| CDN private bypass | Login/OAuth/session/`/api/web/**`/`/api/me` | CDN owner |
| HSTS owner | TLS edge **or** Spring Security | Security/edge owner |
| CSP owner | App/edge per route | Frontend/security owner |
| Trace correlation | Controlled `traceparent` or request-id | Observability |

A case like `public port=8443` is a **different origin** from HTTPS port 443, making redirect/callback tests on non-default ports mandatory.

### 3.1. Inventory every route and client type

Do not test only `GET /`. Classify:

- Public pages/static assets (cacheable).
- Browser pages/APIs using session cookies.
- POST login, logout, profile updates, password reset, session refresh.
- OAuth2/OIDC redirects/callbacks.
- Machine-to-machine APIs using bearer tokens.
- Server-to-server webhooks with signatures.
- SPA CORS OPTIONS preflights.
- Downloads/streaming, static files, WebSockets/SSE if used.
- Health/admin/internal endpoints **that must never be exposed accidentally**.
- Error/404/403/5xx responses generated by edge or app.

**Each route** must document its auth contract, CSRF policy, expected statuses, cache eligibility, headers, and permitted hosts/paths.

### 3.2. Test data must be harmless

Prepare **synthetic accounts** and test resources:

1. User Alice with a real session/cookie.
2. User Bob with a real session/cookie, distinct from Alice.
3. A user unauthorized for a resource owned by Alice.
4. Valid bearer token with known scopes.
5. Missing/invalid/insufficient-scope bearer tokens.
6. One valid and one invalid webhook signature per approved fixture.
7. Two frontend origins: one allowlisted, one disallowed.
8. A test subdomain/port/prefix for host spoofing.
9. A clearly public cacheable path and a clearly private path.

**Never** place customer PII, session IDs, secrets, or access JWTs in chat, screenshots, shared logs, or command-line history.

## 4. Three-tier testing workflow

### Tier A — Direct Spring testing

Verify authentication, authorization, CSRF tokens, CORS configs, security headers, URL builders, and servlet/reactive filter chains in the test context. This rapidly isolates Java logic bugs.

### Tier B — Proxy testing with a real web server

Run an ingress/reverse-proxy test fixture in front of the app, or reach staging origin from a trusted network. Verify path rewrites, trusted `X-Forwarded-*`, HTTPS scheme, request bodies, header forwarding, and filter ordering.

### Tier C — Public staging entry point testing

Through the exact DNS/hostname, TLS, CDN/WAF, and deployed routing rules:

- Observe what browsers actually see.
- Check CDN HIT/MISS and cache bypasses.
- Attempt header spoofing **from outside the trusted edge**.
- Use real browser sessions for login/CSRF/cookies.
- Inspect TLS/HSTS/CSP and final error/redirect responses.

Three tiers answer **three different questions**. If Tier A passes while Tier C fails, investigate Tiers B/C—never modify Spring Security solely because the public response returned 403.

## 5. Baseline: confirming DNS, TLS, authority, and port

Before testing Security, confirm the public endpoint routes to the right deployment.

### 5.1. Simple request

```bash
curl -i --max-time 15 \
  'https://portal.example.test:8443/academy/login'
```

Replace `example.test` with your **project-owned staging** URL. Verify:

- TLS handshake succeeds; certificate is valid for hostname and chain is trusted.
- Any redirects preserve public scheme `https`, host, and port 8443.
- No `learning.internal:8080` leaks in `Location` or error payloads.
- `Date`/`Server`/`Via`/cache-status headers if present; never treat a single vendor header as sole proof.
- HSTS/CSP and security headers on the **final** response match policy.
- Response comes from the expected environment and deployment version.

**Never default to `curl -k`** because it skips certificate verification, leaving a critical part of the HTTPS path untested.

### 5.2. DNS/SNI/Host are distinct entities

- DNS resolves the IP/edge address to connect to.
- TLS SNI helps the edge select the certificate/vhost.
- HTTP `Host` or HTTP/2 `:authority` specifies the requested authority.
- `Forwarded: host`/`X-Forwarded-Host` supplied by a trusted proxy is **downstream-hop metadata**, not a browser-verified hostname.

Testing invalid Hosts or host-to-tenant mappings must account for both TLS/SNI and HTTP authority. Running `curl -H 'Host: other.example'` on one TLS connection **does not fully simulate** a request to another hostname, since SNI remains bound to the URL's hostname.

### 5.3. Pinning IPs when investigating CDN/ingress (staging only)

Tools like `curl --resolve` can force a public hostname to a **verified staging IP** while preserving the URL hostname for SNI and certificate validation:

```bash
# Run only when IP 192.0.2.10 is a fixture
# provisioned by your test environment, never an arbitrary production IP.
curl -i --resolve 'portal.example.test:8443:192.0.2.10' \
  'https://portal.example.test:8443/academy/login'
```

`192.0.2.10` belongs to documentation example ranges; substitute an approved staging endpoint in real tests. Never use `--resolve` to bypass third-party CDNs/WAFs without permission.

## 6. Verifying TLS termination and the forwarded trust boundary

Spring may receive internal HTTP connections even when browsers use public HTTPS. To emit accurate `Location`, cookies/HSTS, and security decisions, Spring needs public scheme from **trusted forwarding** or a canonical URL policy.

### 6.1. Positive test: metadata from trusted ingress

Once the edge sanitizes, origin may receive:

```http
GET /login HTTP/1.1
Host: learning.internal:8080
X-Forwarded-Proto: https
X-Forwarded-Host: portal.example.test
X-Forwarded-Port: 8443
X-Forwarded-Prefix: /academy
X-Forwarded-For: 198.51.100.25
```

Inspect against a real web server:

| Field | Servlet | WebFlux |
|---|---|---|
| Scheme | `request.getScheme()` | `request.getURI().getScheme()` |
| HTTPS state | `request.isSecure()` | URI scheme and runtime security handling |
| Host | `getServerName()` | `getURI().getHost()` |
| Port | `getServerPort()` | `getURI().getPort()`; may be `-1` when implicit |
| Prefix/context | `getContextPath()`/URI wrapper per setup | `getPath().contextPath()`/`pathWithinApplication()` |
| Remote peer/client IP | `getRemoteAddr()` per server/proxy | `getRemoteAddress()` per server |
| Redirect response | Final `Location` | Final `Location` |

**Never assume** the first `X-Forwarded-For` entry is always the client IP, or that `X-Forwarded-Prefix` alters security matchers identically across versions.

### 6.2. Spring Boot version and strategy

Spring Boot 2.2–4.1 typically use:

```yaml
server:
  forward-headers-strategy: framework
```

On Spring Boot 4.2, the new namespace is:

```yaml
server:
  request:
    header:
      forwarded:
        strategy: framework
        use-prefix: true
```

`use-prefix=true` in the example applies **only when ingress strips the prefix** and the framework must restore `/academy`. In 4.2, `X-Forwarded-Prefix` is disabled by default; server-native is named `web-server` instead of `native`, and servers carry distinct limits.

Verify against the **exact running Boot/Framework/container**, not just YAML files. In Servlet, framework uses `ForwardedHeaderFilter`; Reactive uses `ForwardedHeaderTransformer`. Native Tomcat/Jetty/Netty may differ in host/prefix/IP handling.

### 6.3. Negative test: client spoofs forwarding headers

Send a request from **the Internet side in front of the edge**, against authorized staging:

```bash
curl -i --max-time 15 \
  -H 'Forwarded: for=127.0.0.1;proto=http;host=attacker.example' \
  -H 'X-Forwarded-For: 127.0.0.1' \
  -H 'X-Forwarded-Proto: http' \
  -H 'X-Forwarded-Host: attacker.example' \
  -H 'X-Forwarded-Port: 8080' \
  -H 'X-Forwarded-Prefix: /admin' \
  'https://portal.example.test:8443/academy/login'
```

A secure edge may **reject the request** or **strip/overwrite untrusted values**. Never allow:

- Redirects, reset links, or callbacks containing `attacker.example`.
- Public HTTPS downgraded to HTTP due to client-sent headers.
- Public port 8443 replaced with 8080.
- Prefix `/academy` swapped to `/admin` in `Location`.
- HSTS on HTTPS dropped due to forged proto, if policy requires emission at that layer.
- Request treated as internal admin because of `X-Forwarded-For: 127.0.0.1`.

**Note:** This is boundary testing on project-owned systems, never to attack unauthorized services.

### 6.4. Negative test: direct-origin bypass

If an untrusted client can hit `http://learning.internal:8080` directly without traversing the edge, self-declared `Forwarded`/`X-*` headers can sway the app even if the public CDN sanitizes cleanly.

Verify from an **unauthorized source inside the test network** that backend connections are blocked by firewall/NetworkPolicy/security group/mTLS. Never assume "backend only has internal DNS" means it is unreachable; test actual network policies.

### 6.5. Multiple proxies and authoritative HTTPS source

```text
Browser HTTPS → CDN TLS termination → LB HTTP → ingress HTTP → Spring
```

Ingress must not set `X-Forwarded-Proto: http` merely because the **last hop uses HTTP**, when the public browser actually used HTTPS and `https` came from the verified CDN.

Specify clearly which hop:

1. Verifies public TLS.
2. Strips incoming `Forwarded`/`X-*` from the Internet.
3. Emits authoritative proto/host/port.
4. Appends client IP after verifying trusted upstreams.
5. Preserves consistent headers onward to Spring.

Another component reading raw headers before sanitization creates parser differentials. Never use forwarding headers as authentication factors.

## 7. URLs, redirects, and public prefixes: test both inbound and outbound

Example:

```text
Public:  https://portal.example.test:8443/academy/private/report
Ingress: /academy/private/report → /private/report
Spring:  /private/report
```

When unauthenticated, browsers should be directed to the public login route, e.g.:

```http
HTTP/1.1 302 Found
Location: /academy/login
```

or the matching absolute URL per contract. Never emit:

```http
Location: http://learning.internal:8080/login
```

### 7.1. Redirect forms to inspect individually

| `Location` form | How browsers resolve from the public URL above |
|---|---|
| `/login` | Origin root, **loses `/academy`** |
| `/academy/login` | Valid public prefix in this example |
| `login` | Relative to current path, risks unintended nested paths |
| `https://portal.example.test:8443/academy/login` | Valid absolute public URL |
| `http://learning.internal:8080/login` | Leaks internal origin, wrong scheme/host |
| `https://portal.example.test/academy/login` | Drops port 8443; different origin |
| `/academy/academy/login` | Duplicated prefix |

Never "fix" by prepending `/academy` across multiple layers. Choose either **proxy preserves** prefix and app owns context/base path, **or proxy strips** and framework restores public prefix when needed.

### 7.2. Testing redirects generated by Spring Security

Right controller redirects alone are insufficient. Test:

- Anonymous GET on protected route → login.
- Form-login success → original saved request URL.
- Login failure → error route.
- Logout success → public URL / cleared cookie.
- OAuth2/OIDC initiation → IdP with accurate `redirect_uri`.
- OAuth2/OIDC callback → valid session/correlation cookie, state/nonce.
- Password reset/invitation links → host allowlist/canonical base URL.
- Context-root redirects `/academy` ↔ `/academy/`.
- POST/redirect/GET with status 302/303, or 307/308 only when preserving method/body is truly required.

**Never use `curl -L` with secret headers** before inspecting each redirect destination; misconfigured environments could leak credentials to unintended hosts.

### 7.3. OAuth2 callbacks

A valid public callback may be:

```text
https://portal.example.test:8443/academy/login/oauth2/code/oidc
```

If proxy rewrites make the app see `http://learning.internal:8080` or lose the prefix, `redirect_uri` sent to the IdP mismatches. Never open wildcard redirect URIs or disable `state`/`nonce` validation to dodge deployment bugs.

**Test the full browser flow**, because a single `GET /oauth2/authorization/oidc` does not prove session cookies/state survive every redirect.

### 7.4. Public ports, default ports, and hosts

If deploying on 8443, assert `Location` never drops the port. Seeing `https` alone is not enough, since `https://portal.example.test` (443) differs from `https://portal.example.test:8443`.

For URIs without an explicit port, Java `URI.getPort()` returns `-1`; that does not mean the server runs on port -1.

## 8. Session cookies: browsers must receive and return them properly

Over public HTTPS, session cookies typically require:

```http
Set-Cookie: SESSION=<opaque>; Path=/academy; Secure; HttpOnly; SameSite=Lax
```

This is an example; Servlet may use `JSESSIONID`, Reactive `SESSION`, or a custom cookie name.

### 8.1. Test four lifecycle points

1. **Pre-login:** whether a session cookie exists yet per flow.
2. **Post-login:** browser receives `Set-Cookie`, value rotates where session-fixation protection applies.
3. **Subsequent request:** browser actually sends the cookie to `/academy/...`.
4. **Logout:** server invalidates the session and the cookie is cleared/replaced with matching name/path/domain; post-logout requests hold no access.

A `GET /login` that creates no session **may emit no `Set-Cookie`**; tests must exercise routes that actually establish sessions.

### 8.2. Impact of cookie attributes

| Attribute | What to verify in the browser |
|---|---|
| `Secure` | Auth cookies are withheld on plain HTTP; public HTTPS still works |
| `HttpOnly` | JavaScript cannot read session secrets via `document.cookie` |
| `SameSite=Lax` | Works for login/top-level navigations; never treated as CSRF replacement |
| `SameSite=Strict` | Does not break legitimate deep links/SSO redirects |
| `SameSite=None; Secure` | Cross-site flows work where needed, subject to third-party cookie policies |
| `Path=/academy` | Cookie travels to `/academy/**`, not `/admin` |
| `Domain` | Host-only unless subdomain sharing is required |
| `Expires`/`Max-Age` | Browser lifetime aligns with server-side session expiry |

Cookie `Path` is **not** an authorization boundary. Two apps sharing a hostname still require separate access controls.

### 8.3. Servlet and Reactive use different cookie configs

Servlet Boot:

```yaml
server:
  servlet:
    session:
      cookie:
        secure: true
        http-only: true
        same-site: lax
        path: /academy
```

Reactive Boot:

```yaml
server:
  reactive:
    session:
      cookie:
        secure: true
        http-only: true
        same-site: lax
        path: /academy
```

Choose **one config matching your stack**; if Spring Session/custom cookie serializers or custom resolvers exist, verify wherever cookies are actually written. Explicitly setting `Secure=true` is good defense on public HTTPS, yet **does not fix** URLs/redirects/HSTS if scheme forwarding remains broken.

### 8.4. Never confuse session cookies with CSRF cookies

An SPA may need to read a CSRF cookie and attach the token to a header; that cookie may intentionally set `HttpOnly=false`. **Never use CSRF cookie rules to relax readability on session cookies**.

Inspect session `Set-Cookie` and CSRF token `Set-Cookie` separately, as they can differ in name, Path, SameSite, and HttpOnly. Never print raw tokens into test reports.

## 9. CSRF via browsers: prove both blocked and permitted cases

CSRF occurs when browsers **automatically attach credentials** like session cookies or JWT cookies on unintended unsafe requests. HTTPS, HSTS, CORS, `SameSite`, and `Secure` do not replace CSRF tokens.

### 9.1. Two matching POST paths

```text
POST https://portal.example.test:8443/academy/api/web/orders
Cookie: SESSION=<valid-session>
Content-Type: application/json
(no CSRF token)
→ 403 from CSRF in the lesson design, no order created

POST same URL, same session, valid CSRF token
→ passes CSRF; if authorized and body valid, business logic runs
```

**Important:** A lone 403 does not prove CSRF. It could come from WAF, CORS, authz, or business validation. Confirm via appropriate logs/traces/filter reasons and **absence of side effects**.

### 9.2. CSRF tests require a real session

To prove tokens are actually enforced:

1. Log in a synthetic user through the real flow.
2. Fetch a CSRF token via the app's endpoint or render a form with a token per repository design.
3. Send an unsafe request **without a token** yet **with valid credentials** → blocked.
4. Send a wrong/mismatched-session token → blocked.
5. Send a valid token with sufficient permissions → succeeds.
6. Verify token lifecycle across login/logout/refresh, especially when sessions rotate.
7. Verify ingress/CDN **forwards CSRF headers and cookies** intact and never caches token issuance.
8. When SPAs send tokens in headers, verify the header name is allowed by CORS preflight.

An anonymous request without a CSRF token returning 401 is not proof CSRF is on. A `mockUser()` test proves filter behavior **yet does not prove real session cookies traverse the CDN from browsers**.

### 9.3. `permitAll` does not exempt CSRF

`POST /register` or `POST /login` can be anonymously reachable via `permitAll` while still needing CSRF protection if state changes rely on browser credentials or security design requires it.

Never swap CSRF exemptions for "disable everything under `/api/**`", because `/api/web/**` may use session cookies. Scope matchers accurately by path/method/authentication contract and test with public prefixes post-rewrite.

### 9.4. Cookie-only against a bearer chain

A bearer-only route `/api/m2m/**` can exempt CSRF **only when it refuses auto-sent browser credentials**:

- Valid Bearer with sufficient scope → permitted.
- Missing/invalid Bearer → rejected.
- Real valid browser session cookie **without bearer** → rejected.
- Invalid Bearer plus valid cookie → must not fall back to cookie.
- Insufficient role/scope → rejected despite authentication.

Never use fake cookie strings like `SESSION=alice`; tests need a real server-issued session to catch credential fallbacks.

## 10. Authentication, authorization, and security chains through ingress

Spring Security selects a chain by matcher and order; proxy rewrites can make the backend path **differ from the public path**.

### 10.1. Example chain contract

| Public URL | Post-strip backend path | Credential | CSRF policy |
|---|---|---|---|
| `/academy/api/web/orders` | `/api/web/orders` | Session cookie | Enabled |
| `/academy/api/m2m/orders` | `/api/m2m/orders` | Bearer | Narrow exemption possible |
| `/academy/login` | `/login` | Form login | Per browser flow |
| `/academy/logout` | `/logout` | Session cookie | Protected per policy |
| `/academy/webhooks/payments` | `/webhooks/payments` | HMAC signature | Exempt only with independent verifier |
| `/academy/assets/app.js` | `/assets/app.js` | Public static | Separate cache/headers |

Tests must confirm the **actual** selected chain rather than guessing from browser URLs. `SecurityFilterChain` (Servlet) and `SecurityWebFilterChain` (Reactive) have distinct matcher APIs.

### 10.2. Authorization negative cases

- User A accessing B's record → 403/404 per policy, no data leak.
- Anonymous hitting private API → 401 or login redirect per contract.
- Authenticated user lacking scope → 403, no side effects.
- Valid yet expired JWT → rejected.
- JWT with wrong issuer/audience → rejected.
- Request with cookie and no bearer hitting machine API → unauthenticated.
- Invalid webhook signature, modified body, or stale timestamp → rejected.
- Unknown/encoded paths cannot bypass security chains via path normalization.

If a WAF blocks ahead of Spring, traces must show **which layer** rejected—never claim "Spring Security blocked it well" from a WAF 403.

### 10.3. Webhook signatures and proxied bodies

A reverse proxy may decompress, normalize headers, or alter transfer encoding. Webhook contracts must specify the **exact bytes/body** used by both signer and verifier.

Never disable body verification when webhooks fail behind ingress. Test with signed payload fixtures, flip one byte, and verify anti-replay. CDNs must never cache webhook responses or store signatures in cache keys/logs.

## 11. CORS preflight through the public path

An SPA at `https://app.example.test` calls:

```text
https://portal.example.test:8443/academy/api/web/orders
```

and may issue a preflight:

```http
OPTIONS /academy/api/web/orders HTTP/1.1
Host: portal.example.test:8443
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

Ingress rewrites must also handle OPTIONS properly, and CORS must run in the right order relative to authentication.

### 11.1. Sending external preflight tests

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type,x-csrf-token' \
  'https://portal.example.test:8443/academy/api/web/orders'
```

Verify:

- `Access-Control-Allow-Origin` matches the permitted origin.
- `Access-Control-Allow-Methods` includes the method per policy.
- `Access-Control-Allow-Headers` covers valid header names.
- `Access-Control-Allow-Credentials` aligns with credential policy, no wildcard origin.
- `Vary: Origin` and related preflight fields when responses depend on request fields.
- OPTIONS is not mis-redirected to login.
- Non-allowlisted origins are **not allowed** to read credentialed responses.

**curl does not enforce browser CORS.** Curl only lets you inspect headers; browser tests prove whether frontend requests succeed or fail in reality.

### 11.2. CORS does not solve CSRF

An attacker webpage can trigger certain cross-site requests even when browsers block JavaScript from reading responses. Thus CORS allowlists are not CSRF exemptions.

With browser session cookies, `SameSite` adds defense without replacing CSRF tokens. Test both valid preflights and tokenless POSTs; never assume a 204 OPTIONS means POST is safe regarding CSRF.

### 11.3. CORS and CDN HITs

If origin permits A and B, and the CDN caches origin A's response and serves `Access-Control-Allow-Origin: A` to B, browser B fails even when Spring CORS tests pass.

When responses vary by `Origin`:

- Origin emits proper `Vary: Origin`.
- CDN cache keys/policies separate variants or bypass.
- CDN never overwrites ACAO to wildcard with credentials.
- Test A → B → A across both MISS and HIT if the route is cacheable.
- Browser preflight caches differ from **CDN OPTIONS caches**.

## 12. HSTS, CSP, and security headers in public responses

### 12.1. HSTS is a hostname policy over HTTPS

A public HTTPS response may carry:

```http
Strict-Transport-Security: max-age=86400
```

For browsers to store HSTS, the header must arrive **over valid HTTPS**. Manage `max-age` intentionally; `includeSubDomains`/`preload` require separate domain audits and criteria checks.

If Spring Security owns HSTS while the backend sees internal HTTP, the header may be missing. If the CDN/TLS edge owns HSTS, verify emission on HIT/MISS and redirects/errors as specified.

**Never use HSTS as proof that Secure cookies or CSRF are configured.**

### 12.2. CSP must match the final body

Example HTML response:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
```

This is an **illustrative policy**, not a universal template for all SPAs. Apps using OAuth popups, CDN resources, or WebSockets must tailor `connect-src`/`frame-ancestors`/`form-action` and other directives to reality.

Verify:

- CSP appears on public HTML responses, including after redirects/errors.
- No two unexplained conflicting CSP policies exist.
- Per-request CSP nonces/HTML are **never shared-cached by the CDN**.
- HTML/CSP never points to internal hosts or wrong ports.
- `X-Frame-Options`/`frame-ancestors` match clickjacking policy.
- `Referrer-Policy` is strict enough not to leak URL tokens to external origins.

### 12.3. Proxy-generated responses must also be tested

301/302 responses, 403 WAF blocks, 404 edge pages, and 5xx upstream timeouts **may skip Spring Security**. When organizational policy requires HSTS/security headers across all browser-facing HTTPS responses, inspect edge policies for those cases.

Never conclude from missing Spring logs that "the request never arrived"; it may be a CDN HIT, WAF block, DNS/TLS failure, or ingress 404.

## 13. CDN and caching: testing two real sessions is mandatory

A CDN can answer directly from cache, skipping Spring Security. Forwarding cookies/`Authorization` to origin on MISS **does not mean** they entered the cache key.

### 13.1. Public vs. private routes

| Route | Expectation |
|---|---|
| `/academy/assets/app.versioned.js` | Long public cache when properly fingerprinted |
| `/academy/public/catalog` | Cacheable if shared content and right key |
| `/academy/api/me` | **Bypass shared cache + no-store** |
| `/academy/api/web/**` | Never cache private/session/CSRF responses |
| `/academy/login`, `/academy/logout` | Never cache auth/session flows |
| `/academy/oauth2/**` | Never cache redirects/state/correlation cookies |
| `/academy/csrf` | Never cache token issuance |
| `/academy/api/m2m/**` | No default shared cache with bearer auth |
| `/academy/webhooks/**` | Never cache mutation requests/responses |
| Private 401/403/404 | Never shared-cache per principal |

`Cache-Control: no-cache` is not `no-store`. `private` forbids shared caches per HTTP semantics yet permits private browser caches. For sensitive content, both `no-store` and **CDN bypass** must be verified.

### 13.2. Testing Alice, Bob, and anonymous

In staging, create two real sessions:

```text
Alice GET /academy/api/me -> Alice body; no-store; BYPASS
Bob   GET /academy/api/me -> Bob body;   no-store; BYPASS
Alice GET /academy/api/me -> Alice body; no-store; BYPASS
Anon  GET /academy/api/me -> 401/login per contract, no Alice/Bob
```

Verify:

- Bodies never contain another session's data.
- Responses carry proper `Cache-Control`; CDN **never** reports HIT on private routes.
- CDN cache key/route policy truly bypasses.
- Another user's `Set-Cookie` session is never replayed.
- Tenant A never receives tenant B's data.
- No cached 200 bypasses authorization.

If the CDN wrongly cached an object from an older version, fixing Spring code does not delete that cached object; purge/invalidate alongside updating cache rules.

### 13.3. CORS variants and `Cache-Control` policies

A response with `Vary: Origin` requires cache semantics aligned with origin variants. Yet a CDN with custom cache keys might not key on `Origin` as assumed. Test A/B/A on `/public` and preflight variants, and inspect actual vendor policies.

Never turn on caching for `/api/me` merely because keys include `Cookie`; that is not a simple guarantee of auth on HITs.

### 13.4. Static asset versioning and CSP

For hashed assets, long-lived caching can be valid, yet test:

- `Content-Type`/`Content-Encoding` match the body through the CDN.
- `Cache-Control`/`Vary: Accept-Encoding` as needed.
- `nosniff`/CSP are not stripped by the CDN.
- Public path `/academy/assets/**` rewrites cleanly.
- Post-deploy, HTML points to new asset hashes without stale cached objects breaking the app.
- Never cache HTML containing CSRF tokens, CSP nonces, or session bootstraps.

## 14. HTTP firewall and URI normalization across multiple layers

A URL can be interpreted by browsers, CDNs, WAFs, ingress, containers, and Spring Security under **different rules**.

Staging test examples:

```text
/academy/api/web/orders
/academy//api/web/orders
/academy/api/../admin
/academy/api/%2e%2e/admin
/academy/api%2fweb/orders
/academy/api/web/orders;debug=true
```

The goal is **not** bypassing third-party WAFs; this is an internal system test matrix ensuring:

1. Edge and backend share canonicalization rules or reject ambiguous input.
2. Requests to protected handlers cannot route into a less-protective security chain.
3. Servlet HTTP firewall or reactive security/routing validation rejects disallowed forms.
4. No broad bypass rules or `permitAll` exist for unusual URL encodings.
5. Public URLs and cached objects are never keyed under one path while origin routes another.
6. Redirects never reflect external hosts from user-supplied paths/Hosts.

**Caution:** For encoded slashes, some proxies/containers reject requests before Spring. Tests should accept **policy-compliant rejections** rather than demanding every input reach handlers.

## 15. WebSockets, SSE, streaming, and downloads (if used)

These paths often fail only in real deployments due to gateway timeouts or upgrade buffering.

- **WebSockets:** Verify HTTPS pages open `wss://` to public host/path/port; proxies support upgrades with proper Spring Security auth; CSP `connect-src` where applicable.
- **SSE:** Verify CDN/ingress do not buffer and stall events unintentionally; test timeouts/reconnects; authorize before streaming.
- **File downloads:** Check `Content-Disposition`, `Content-Type`, `Cache-Control`, range requests, and private-cache bypass.
- **Large uploads:** Consistent size/timeout limits; authentication/CSRF/Content-Type; no dropped bodies across proxies.
- **gRPC/m2m if used:** HTTP/2/TLS/authority and bearer/mTLS contracts differ from browsers; never extrapolate from WebFlux HTTP/1.1 tests.

These checks are conditional on features used; **do not force apps to implement every protocol**.

## 16. Servlet example: checking backend request observations

To compare directly against proxy behavior, create a **test-only controller**:

```java
import java.util.LinkedHashMap;
import java.util.Map;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ServletDeploymentProbe {

    @GetMapping("/__test/request-view")
    Map<String, Object> requestView(HttpServletRequest request) {
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("scheme", request.getScheme());
        result.put("secure", request.isSecure());
        result.put("serverName", request.getServerName());
        result.put("serverPort", request.getServerPort());
        result.put("contextPath", request.getContextPath());
        result.put("servletPath", request.getServletPath());
        result.put("requestURI", request.getRequestURI());
        result.put("pathInfo", request.getPathInfo()); // May be null.
        return result;
    }
}
```

**Never expose this probe in production.** It reveals internal network topology and is not a security validator. Mount it strictly in test profiles or guard access/tracing tightly.

### 16.1. Testing framework request semantics with MockMvc

```java
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.filter.ForwardedHeaderFilter;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class ServletForwardingUnitTest {

    private final MockMvc mvc = MockMvcBuilders
        .standaloneSetup(new ServletDeploymentProbe())
        .addFilters(new ForwardedHeaderFilter())
        .build();

    @Test
    void trustedHeadersRestorePublicSchemeAndPort() throws Exception {
        mvc.perform(get("/__test/request-view")
                .header("X-Forwarded-Proto", "https")
                .header("X-Forwarded-Host", "portal.example.test")
                .header("X-Forwarded-Port", "8443"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.scheme").value("https"))
            .andExpect(jsonPath("$.secure").value(true))
            .andExpect(jsonPath("$.serverName")
                .value("portal.example.test"))
            .andExpect(jsonPath("$.serverPort").value(8443));
    }
}
```

**Limitation:** `standaloneSetup` **does not run Tomcat's native `RemoteIpValve`** and does not represent full security filters/Boot configs. The test only proves `ForwardedHeaderFilter` consumes provided metadata; it **does not prove headers are trustworthy**.

### 16.2. Testing Spring Security and CSRF in Servlet

With a `MockMvc` wired with `springSecurity()` and a handler `POST /api/web/orders` assumed to return 201:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void browserPostWithAuthButNoCsrfIsRejected() throws Exception {
    securityMvc.perform(post("/api/web/orders")
            .with(user("alice").roles("USER"))
            .contentType("application/json")
            .content("{\"sku\":\"A42\",\"quantity\":1}"))
        .andExpect(status().isForbidden());
}

@Test
void browserPostWithValidCsrfCanProceed() throws Exception {
    securityMvc.perform(post("/api/web/orders")
            .with(user("alice").roles("USER"))
            .with(csrf())
            .contentType("application/json")
            .content("{\"sku\":\"A42\",\"quantity\":1}"))
        .andExpect(status().isCreated());
}
```

`securityMvc` is an app-configured test fixture with the Spring Security chain; `201` is an illustrative API contract, not a universal controller default. `user()`/`csrf()` helpers do not prove real browser cookies/CSRF tokens traverse the CDN. This test covers Tier A, not Tier C.

### 16.3. Native containers require a real web server

When using `server.forward-headers-strategy=native` (older Boot) or `server.request.header.forwarded.strategy=web-server` (Boot 4.2), run `@SpringBootTest(webEnvironment=RANDOM_PORT)` on the matching container/version. `MockMvc` does not model Tomcat/Jetty/Netty remote-IP or context-root-redirect behavior.

## 17. Reactive example: testing WebFlux through the right pipeline

Test-only controller:

```java
import java.net.URI;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;

@RestController
class ReactiveDeploymentProbe {

    @GetMapping("/__test/request-view")
    Map<String, Object> requestView(ServerWebExchange exchange) {
        URI uri = exchange.getRequest().getURI();
        return Map.of(
            "scheme", uri.getScheme(),
            "host", uri.getHost(),
            "port", uri.getPort(),
            "contextPath",
                exchange.getRequest().getPath().contextPath().value(),
            "pathWithinApplication",
                exchange.getRequest().getPath()
                    .pathWithinApplication().value());
    }
}
```

In WebFlux, `ForwardedHeaderTransformer` processes request metadata at the HTTP handler layer per framework config; it is **not a regular `WebFilter`**.

### 17.1. Full-app WebTestClient

With `@SpringBootTest(webEnvironment=RANDOM_PORT)`, `@AutoConfigureWebTestClient`, or equivalent fixture when Boot configures framework forwarding:

```java
webTestClient.get()
    .uri("/__test/request-view")
    .header("X-Forwarded-Proto", "https")
    .header("X-Forwarded-Host", "portal.example.test")
    .header("X-Forwarded-Port", "8443")
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.scheme").isEqualTo("https")
    .jsonPath("$.host").isEqualTo("portal.example.test")
    .jsonPath("$.port").isEqualTo(8443);
```

This test still supplies headers itself, so it **tests framework integration only**, not edge sanitization. Test `X-Forwarded-Prefix` separately against `contextPath()`/`pathWithinApplication()` and real route mappings; never assume behavior matches Servlet identically across versions.

### 17.2. Reactive CSRF with Spring Security test

```java
import org.springframework.http.MediaType;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@Test
void reactiveBrowserPostWithoutCsrfIsRejected() {
    webTestClient.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/api/web/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("{\"sku\":\"A42\",\"quantity\":1}")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void reactiveBrowserPostWithCsrfCanProceed() {
    webTestClient.mutateWith(mockUser("alice").roles("USER"))
        .mutateWith(csrf())
        .post().uri("/api/web/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("{\"sku\":\"A42\",\"quantity\":1}")
        .exchange()
        .expectStatus().isCreated();
}
```

**Conditions:** `WebTestClient` must traverse the full `SecurityWebFilterChain`/`CsrfWebFilter`, matching fixture routes/authorization, with `201` as expected business response. Real session cookie tests in browsers remain mandatory at Tier C.

## 18. Browser end-to-end: inspect real behavior, not just headers

Real browsers enforce cookie flags, SameSite, HSTS, CSP, and CORS. None of these are fully proven by curl.

### 18.1. Illustrative Playwright scenario

The snippet below uses TypeScript Playwright to show E2E structure; adapt selectors and cookie names to your real app. Credentials come from a CI secret store, never hardcoded.

```ts
import { test, expect } from '@playwright/test';

const base = process.env.STAGING_PUBLIC_BASE_URL ?? '';
const username = process.env.E2E_USERNAME ?? '';
const password = process.env.E2E_PASSWORD ?? '';

test('login through public URL keeps session cookie secure', async ({ page }) => {
  if (!base || !username || !password) {
    throw new Error('Missing staging E2E configuration');
  }

  await page.goto(base + '/login');
  await page.getByLabel('Username').fill(username);
  await page.getByLabel('Password').fill(password);
  await page.getByRole('button', { name: 'Sign in' }).click();

  await expect(page).toHaveURL(/\/academy\/(home|dashboard)/);

  const cookies = await page.context().cookies(base);
  const session = cookies.find(
    c => c.name === 'SESSION' || c.name === 'JSESSIONID'
  );

  expect(session).toBeDefined();
  expect(session?.secure).toBe(true);
  expect(session?.httpOnly).toBe(true);
  expect(session?.path.startsWith('/academy')).toBe(true);

  await page.goto(base + '/profile');
  await expect(page.getByTestId('signed-in-user')).toBeVisible();
});
```

**Limits:** This is an **E2E pattern**, not a drop-in test for every site. Apps need matching labels/selectors, login forms, fixture accounts, and `/home`/`/dashboard` paths. `STAGING_PUBLIC_BASE_URL` here must include `https://portal.example.test:8443/academy`, not just the origin.

Never capture passwords, raw cookies, or tokens in screenshots or test artifacts. If Playwright traces record credentials/sessions in HAR files, enforce strict retention, redaction, and access control.

### 18.2. Browser CSRF scenario

After successful login:

1. Send a POST from a **same-origin browser context** with a real session but **no CSRF token**.
2. Verify rejection status and that the server created no resource.
3. Obtain the token via the app's UI/CSRF endpoint and send the matching header/body.
4. Verify a valid authorized POST executes exactly once.
5. Log out and retry the old token/session to verify lifecycle invalidation.

If the UI framework attaches tokens automatically, negative tests should send a controlled request **omitting the token while keeping the cookie**; do not delete the cookie, or rejection may simply reflect missing authentication.

### 18.3. Browser CORS/CSP

- Run an allowed frontend origin calling the API via `fetch` with credentials per contract.
- Run a disallowed origin and verify browsers block response reads.
- Inspect browser console/CSP violation reports.
- Verify scripts, API requests, WebSockets, and forms are not blocked by redirects to the wrong host/port/prefix.
- Never use `page.route` to mock APIs in tests meant to prove real CDN/ingress paths, because mocking bypasses the exact layers under test.

## 19. Observability and diagnosis without exposing sensitive data

### 19.1. Log sources to correlate

| Place | What to observe | Avoid logging |
|---|---|---|
| Browser | Public URL, response status, Location, cookie attributes | Raw passwords/sessions/JWTs/CSRF tokens |
| CDN/WAF | Cache HIT/MISS, rule/route, request ID, edge status | Credential-bearing headers/bodies |
| LB/ingress | Route, upstream status, sanitized proto/host/port/prefix | Raw authorization/cookies |
| Container | Effective request scheme/host/port/path, remote peer per policy | Tokens, signing keys |
| Spring Security | Chain/matcher, auth decision, CSRF/CORS rejection reason | Secrets, full sensitive payloads |
| Handler/database | Correlated request ID, side-effect success/failure | Unnecessary PII |

Never enable `TRACE`/`DEBUG` across all of Spring Security in production without log-protection rules. Framework/gateway logs can record Authorization/cookies/headers; redact them first.

### 19.2. Trace IDs are not authentication proof

`X-Request-ID`/`traceparent` headers can be sent by clients. They aid correlation without proving trusted client source or access rights.

Edges may mint fresh IDs or normalize incoming ones; establish policy to avoid log injection and unintended collisions.

### 19.3. Identifying which layer returned 403

`403 Forbidden` can originate from:

- CDN/WAF geo/rule/abuse blocking.
- Ingress path/method/access policy.
- Spring Security authorization.
- Spring Security CSRF filter.
- CORS handling/preflight.
- Business rules.

Never conclude "CSRF works" solely from a 403 response. Gather selected-chain/filter/side-effect evidence in test environments plus correlation IDs across layers.

### 19.4. Identifying which layer returned 404 and 302

`404` may be CDN negative caching, ingress prefix mismatch, missing Spring handler mapping, or a masked route. `302` may be edge slash normalization, Spring login entry points, or controllers.

Inspect `Location`, upstream status, cache status, and origin request logs. Fix at the right layer rather than scattering redirect regexes across multiple components.

## 20. Acceptance matrix against real requests

| Scenario | Where tested | Passing evidence |
|---|---|---|
| Valid public TLS | Browser/public curl | Accurate cert/SNI/host/port, no `-k` |
| Public HTTP | Edge | HTTPS redirect per policy, no sensitive credentials sent |
| Trusted proto/host/port | Proxy + Spring | Accurate public scheme/authority |
| Header spoof from Internet | Public edge | Rejected or overwritten, no altered Location/rights |
| Direct backend bypass | Untrusted network test | Backend blocked |
| Multi-hop CDN | Staging CDN/LB/ingress | Public HTTPS never flipped to HTTP |
| Path preserve/strip | Ingress + Spring | Right handler, prefix neither missing nor duplicated |
| Root vs. trailing slash | Public URL | No redirect loop, accurate Location |
| Port 8443 | Public URL | Redirects/OAuth callbacks retain port |
| Anonymous protected GET | Browser | Login redirect matches public path |
| Login success | Browser | Secure cookie and accurate saved request |
| Login failure | Browser | No leaked credentials/hosts, policy-aligned response |
| OAuth2/OIDC | Browser + test IdP | Accurate redirect URI/state/correlation cookies |
| Logout | Browser | Session invalidated, cookies cleared cleanly |
| CSRF missing | Authenticated browser | Rejected by CSRF, no side effects |
| CSRF invalid | Authenticated browser | Rejected, no side effects |
| CSRF valid | Authenticated browser | Reaches business logic with proper authorization |
| Browser session cookie | Browser | Secure/HttpOnly/SameSite/Path/Domain per policy |
| Valid Bearer / sufficient scope | Public API | Allowed, authorization enforced |
| Missing/invalid Bearer | Public API | No cached 200, rejected |
| Cookie-only on bearer route | Public API | No fallback authentication |
| Role/tenant boundary | Two test users | Cannot read/modify another user's resources |
| Valid/invalid webhook | Staging verifier | Signature & anti-replay verified |
| CORS allowed origin | Browser + OPTIONS | Accurate ACAO/credentials/method/headers |
| CORS disallowed origin | Browser + OPTIONS | Not permitted |
| CORS cache variants | CDN A→B→A | Never serves another origin's ACAO |
| HSTS HTTPS | Browser/public response | Header matches owner/policy over HTTPS |
| CSP/nosniff/frame | Browser/public response | Headers right, scripts/assets function |
| Private cache | CDN Alice/Bob | BYPASS, no-store, no cross-leakage |
| Public cache | CDN HIT/MISS | Consistent body/headers/ETag/Vary |
| 304 revalidation | CDN + origin | Accurate metadata/security headers |
| WAF/edge errors | Public route | No leaked internals; headers per owner |
| URI canonicalization | Edge + Spring | Never bypasses matchers/firewall |
| WebSocket/SSE (if used) | Browser + ingress | Upgrade/stream/auth work |
| Observability | Correlated traces | Rejecting layer identified; no leaked secrets |
| Rollback | Staging release | Config/app/proxy roll back together |

Mark a case PASS only when **evidence matches the exact objective**, never from a status code alone.

## 21. Strategy for CI/CD integration and deployment gates

### 21.1. Recommended pipeline

```mermaid
flowchart TD
    A["Unit + MockMvc/WebTestClient"] --> B{"PASS?"}
    B -- "No" --> X["Block release"]
    B -- "Yes" --> C["App integration + local reverse proxy"]
    C --> D{"PASS?"}
    D -- "No" --> X
    D -- "Yes" --> E["Deploy to owned staging\npublic-like ingress/CDN rules"]
    E --> F["E2E browser + API + security negatives"]
    F --> G{"PASS?"}
    G -- "No" --> X
    G -- "Yes" --> H["Approve controlled rollout"]
    H --> I["Production safe smoke + monitoring"]
    I --> J{"Unexpected regression?"}
    J -- "Yes" --> K["Rollback app + edge config\ninvalidate cache if needed"]
    J -- "No" --> L["Monitor / complete"]
```

### 21.2. Splitting suites by risk

- **PR suite:** Unit/MockMvc/WebTestClient, Spring Security matchers, CSRF and CORS contracts, generated URLs.
- **Integration suite:** Real embedded server, proxy rewrites, native forwarding, server-version behavior, cookie serializers.
- **Staging E2E:** Full login/CSRF/CORS/OAuth, TLS/HSTS/CSP, cache HIT/MISS, two-user isolation, spoofing and direct-origin negative tests.
- **Production smoke:** Read-only, zero destructive payloads, zero brute forcing, zero sensitive data creation; confirms public endpoints/certificates/headers/redirects.
- **Periodic scheduled regression:** Whenever CDN policies or ingress configs change, re-verify trust/caching/headers outside code.

### 21.3. Changes that must re-trigger the test suite

| Change | Test groups to run |
|---|---|
| CDN / CDN cache policy change | Cache HIT/MISS, auth/CSRF isolation, CORS variants |
| TLS termination change | HTTPS scheme, HSTS, Secure cookies, redirects |
| Ingress route/prefix change | Context path, matchers, Location, cookie Path, OAuth |
| Spring Boot/Framework upgrade | Forwarded strategy, native/framework differences, URIs |
| Spring Security chain change | Authn/authz, CSRF, HSTS/CSP/CORS headers |
| New browser client | Cookies/SameSite, CSRF, CORS, sessions |
| New bearer client | Token auth, cookie fallback, scopes |
| New WAF rule | Error status source, preflight, allowed methods, request bodies |
| New tenant/custom domain | Host validation, isolation, redirects/certs, cache keys |
| New webhooks | Body/signature integrity, anti-replay, cache bypass |

### 21.4. Rollback must include infrastructure

If the app rolls back while CDN/ingress keep new prefix/cache/header rules, failures persist. A safe rollback may require:

1. Reverting app artifact/version.
2. Reverting matching profile/env/Boot properties.
3. Reverting ingress routes/forwarding contracts.
4. Reverting CDN cache/response policies.
5. Invalidating potentially corrupted cached objects.
6. Re-running safe public smoke/negative checks and inspecting side effects.

Never roll back only the JAR and declare the prior release restored.

## 22. Common failures when testing through the deployment path

### 22.1. Localhost tests pass yet public redirects point to HTTP

**Possible causes:** TLS terminates at CDN/LB, Spring sees HTTP; wrong forwarding strategy or ingress overwrote `proto` with internal scheme.

**Check:** Public `Location`, trusted forwarded proto, filter/transformer/container configs, HTTPS HSTS owner.

### 22.2. Public 404 while root app tests pass

**Possible causes:** Proxy strips/preserves prefix differently from `server.servlet.context-path`/`spring.webflux.base-path`, double-applied `X-Forwarded-Prefix`, or CDN negative caching.

**Check:** Public path, upstream `requestURI`, Spring path matchers, cache status, `Location`.

### 22.3. Browser POST returns 403 even though MockMvc with `csrf()` passes

**Possible causes:** Browser withholds cookie due to Path/SameSite/Secure; CDN/ingress strips CSRF header; app picks another chain; CSRF token rotates post-login; WAF blocks JSON POST.

**Check:** Browser Network tab, `Set-Cookie` responses, request cookies/headers/tokens, selected chain, WAF traces, and side effects.

### 22.4. CORS fails only through the CDN

**Possible causes:** Origin stripped by CDN before backend, OPTIONS preflight cached without variant keys, ACAO overwritten, or redirect changes origin/port.

**Check:** OPTIONS preflight, A/B/A origins, `Vary`/cache keys, CDN response policies, and browser Network tab.

### 22.5. HSTS present at backend yet missing publicly

**Possible causes:** CDN strips headers, edge adds headers only on select statuses, Spring misses secure requests on other routes, or stale cached objects.

**Check:** HIT/MISS, 200/302/403/404, HSTS owner, public HTTPS certificate, and response headers.

### 22.6. Login succeeds yet next request is anonymous

**Possible causes:** Wrong cookie `Path`/`Domain`/`SameSite`/`Secure`, redirect to another origin, CDN strips `Set-Cookie` or fails to forward `Cookie`.

**Check:** Browser cookie storage and post-login requests, CDN policies, session server, public URLs.

### 22.7. Authenticated user B sees user A's data

This signals **cross-user data exposure**; likely from faulty CDN cache keys, unpartitioned app caches across tenants/users, or authorization bugs.

**Action:** Halt shared caching on the affected route, purge stored objects, and treat as a security incident. Never merely add `Cache-Control` at origin while leaving stale cache entries live.

### 22.8. 403 at edge while team thinks Spring Security blocked it

**Possible causes:** WAF/geo/IP policy, request body size limits, method restrictions, CDN bot protection.

**Check:** Edge trace/rule IDs, whether an origin request occurred, Spring logs with correlation ID. Never disable CSRF to "fix" a WAF 403.

### 22.9. Browsers handle HSTS/cookies differently from curl

Browsers maintain HSTS caches, cookie jars, SameSite/CORS/CSP policies, and redirect histories. Curl does not replicate all of these; use clean browser profiles and check Network/Storage/CSP consoles.

Never assume browsers stored HSTS merely because `curl -I` printed the header.

### 22.10. Webhook signature fails behind proxy

Likely due to modified request body, stripped signature/timestamp headers, gzip/encoding mismatches, or WAF rules blocking the webhook route.

Verify raw-byte contracts, signed fixtures, anti-replay, and redacted logs; never disable signature verification.

## 23. Comprehensive practical scenario

An online learning platform deploys:

```text
Browser:
  https://learning.example.test:9443/learn/

CDN:
  Public TLS, caches /assets/** and select GETs

Ingress:
  /learn/** → /** (strips prefix), internal HTTP

Spring Boot WebFlux:
  /api/web/**: browser session cookie + CSRF
  /api/m2m/**: bearer-only
  /oauth2/authorization/oidc
  /login/oauth2/code/oidc
```

The team ran only direct `WebTestClient` tests against `http://localhost:8080`; all passed. After deployment:

1. Browsers get redirected `Location: http://learning.internal:8080/login`.
2. `SESSION` cookie carries `Path=/internal`, so browsers withhold it when calling `/learn/api/web/orders`.
3. SPA OPTIONS preflight gets cached by the CDN for origin A; client B receives A's ACAO.
4. Alice's `GET /learn/api/me` gets cached by the CDN under host/path; Bob receives Alice's body.
5. An internal test allows `X-Forwarded-For: 127.0.0.1` straight to the backend, bypassing an IP-based admin rule.
6. A developer proposes disabling CSRF and enabling wildcard CORS to "fix" the 403/OPTIONS errors.

### 23.1. Questions

1. Why did green WebTestClient tests fail to catch these bugs?
2. Which layer must fix the internal HTTP redirect?
3. Why do browsers withhold the cookie, and what must be tested?
4. How do you separate a CORS key bug from a CORS filter bug?
5. Why can a CDN HIT bypass Spring Security?
6. What are the direct-backend and forwarded-IP flaws?
7. Should CSRF be disabled, CORS widened to wildcard, or `Vary: Cookie` used as a fix?
8. What do minimum acceptance tests and rollback require?

### 23.2. Reference analysis

1. Tests hit only the app, bypassing CDN/TLS/ingress. They never tested path rewrites, edge caching, or browser cookie policies.
2. Establish **trusted public HTTPS metadata** at CDN/ingress, configure WebFlux `ForwardedHeaderTransformer` or native strategy per Boot version, then test public `Location`/`redirect_uri` and prefix `/learn`.
3. Cookie `Path=/internal` does not match `/learn/**`. Fix cookie serializer/Boot session cookie config and verify browser receipt and submission post-login; `Secure`/`SameSite` must also align.
4. Test CORS A→B→A through the CDN; check `Vary: Origin`, cache keys, and edge response policies. If direct origin calls work while public HITs fail, the bug is in the CDN.
5. When a shared cache returns a cached 200 to Bob, Bob's request **never reaches Spring**. Bypass private routes, emit `no-store` at origin, and purge stale objects.
6. The backend allows direct-origin bypass and IP logic trusts raw XFF. Block direct connections; normalize XFF at the edge and never use client headers for authorization.
7. **No.** CSRF still protects unsafe browser-cookie requests; CORS requires allowlists. `Vary: Cookie` does not guarantee auth per HIT; private routes must bypass.
8. Run TLS/redirect, cookie/login, CSRF positive-negative, CORS variants, auth chain/tenant, two-user cache, spoofed forwarding, direct backend blocking, and public HSTS/CSP tests. Roll back app/ingress/CDN configs together, and purge caches if polluted.

**Lesson:** An incident appearing as **CSRF 403** can stem from cookie Path, proxy rewrites, or CDNs. Never weaken Spring Security defenses before proving what happens on the real HTTP path.

## 24. Deployment testing checklist

- [ ] Deployment contract documents public origin/port/prefix, upstream URL, CDN/LB/ingress hops, and TLS termination.
- [ ] All routes are classified by public/browser/m2m/webhook/admin, auth mode, and cache eligibility.
- [ ] Two synthetic users/tenants exist with isolated data and known permissions.
- [ ] Browser, API client, session auth, bearer, and webhook test harnesses cover used features.
- [ ] Public certificates and hostname/SNI are verified; never default to `curl -k`.
- [ ] Public HTTP redirects/locks per policy; client-spoofed XFP never bypasses enforcement.
- [ ] Host allowlists and route/vhost mappings are verified at the edge.
- [ ] CDN/LB/ingress strip/overwrite Internet `Forwarded`/`X-Forwarded-*`.
- [ ] Raw XFF is never used for authentication/authorization; trusted proxy chain is approved.
- [ ] Direct backend access from unauthorized sources is blocked.
- [ ] Spring Boot version and Servlet/Reactive strategy match with no double-processing of forwarded headers.
- [ ] Public scheme/host/port are accurate in requests observed by Spring.
- [ ] Proxy prefix preserve/strip has one clear owner; handlers/security matchers observe expected paths.
- [ ] `Location` redirects contain no internal origins, dropped ports, or duplicated prefixes.
- [ ] Login success/failure, saved requests, logout, and OAuth2 callbacks are tested via browser public URLs.
- [ ] IdP `redirect_uri` is never widened with wildcards to mask proxy errors.
- [ ] Session auth cookies carry accurate `Secure`/`HttpOnly`/`SameSite`/`Domain`/`Path`.
- [ ] Browsers receive cookies post-login and return them on subsequent requests.
- [ ] Logout genuinely invalidates old sessions and clears cookies on the right path.
- [ ] SPA CSRF cookies/headers are forwarded intact and token issuance is never cached.
- [ ] Browser POSTs **with valid sessions** and missing/invalid CSRF tokens are blocked with zero side effects.
- [ ] Browser POSTs with valid tokens and permissions execute business logic.
- [ ] `permitAll` and CSRF exemptions are never confused; browser cookie APIs never land in bearer-only CSRF-off chains.
- [ ] Bearer-only APIs reject cookie-only requests, even with valid sessions.
- [ ] Scope/role/tenant isolation is tested through public URLs.
- [ ] Webhooks verify signatures, raw bodies, and anti-replay; never exempted unconditionally from auth.
- [ ] CORS preflight method/header/origin/credential policies are verified through the edge.
- [ ] Disallowed browser origins receive no CORS permissions.
- [ ] CORS A→B→A across CDN HIT/MISS never mixes ACAO across variants.
- [ ] HSTS has a clear owner and is accurate on HTTPS viewer responses (including HITs/errors per policy).
- [ ] CSP/nosniff/frame/referrer/security headers are verified on HTML, APIs, and static assets per route.
- [ ] CDN bypasses private/login/logout/OAuth/CSRF/session endpoints with `no-store` responses.
- [ ] Public static/cache keys/ETag/304/`Vary`/compression are tested across HIT/MISS.
- [ ] Alice/Bob/anonymous never receive cached private bodies or cached 200 privilege bypasses.
- [ ] Encoded/ambiguous URI paths never bypass firewalls, routing, or security matchers.
- [ ] WebSockets/SSE/downloads/uploads are tested through the proxy where used.
- [ ] Observability request IDs distinguish edge/WAF/ingress/Spring sources of 403/404/302.
- [ ] Logs/traces/test reports omit raw cookies, JWTs, passwords, CSRF tokens, and webhook secrets.
- [ ] CI enforces clear boundaries across PR tests, server integration, staging E2E, and safe production smoke checks.
- [ ] Changes to CDN/cache policies, ingress/TLS/prefixes, or Boot/Security versions trigger regression suites.
- [ ] Rollback covers app artifacts, configs, ingress/CDN rules, and cache purges when needed.

## 25. References

Always pick docs matching your **exact Spring Boot/Spring Security/ingress/CDN versions**:

1. [Spring Security — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): security filter chains, filter ordering, and request matching.
2. [Spring Security — Reactive Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html): `SecurityWebFilterChain` and WebFlux security.
3. [Spring Security — CSRF (Servlet)](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): token repositories, request handlers, and MockMvc testing.
4. [Spring Security — CSRF (Reactive)](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter`/`WebTestClient`.
5. [Spring Security — CORS (Servlet)](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): CORS and filter ordering.
6. [Spring Security — HTTP Response Headers](https://docs.spring.io/spring-security/reference/features/exploits/headers.html): HSTS, cache control, and protective headers.
7. [Spring Framework — Forwarded Headers](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html#filters-forwarded-headers): proxy trust boundaries and `ForwardedHeaderFilter`.
8. [Spring Boot — Embedded Web Servers](https://docs.spring.io/spring-boot/how-to/webserver.html): forwarded strategies and container behavior.
9. [Spring Boot 4.2.0 Release Notes](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.2-Release-Notes): forwarded strategy namespace and opt-in prefix changes.
10. [Nginx — proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass): URI rewrites and differences with/without URI suffixes.
11. [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `no-store`, `private`, `Vary`, shared caches, and revalidation.
12. [OWASP — Web Cache Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Web_Cache_Security_Cheat_Sheet.html): cache keys, sensitive content, and isolation testing.
13. [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): `Secure`, `HttpOnly`, `SameSite`, `Path`.
14. [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security): HSTS browser semantics.
15. [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): preflight, credentials, and browser enforcement.
16. [Playwright — Browser Testing](https://playwright.dev/docs/intro): browser E2E, network/session/cookie assertions.

**Remember:** The real deployment path can **modify requests before Spring** and **modify responses after Spring**; a CDN HIT may even **skip Spring Security entirely**. Therefore, thorough verification must combine **Spring app tests + proxy/ingress integration + public staging browser/CDN E2E**. Verify public TLS, trusted forwarding, redirects/prefixes, session cookies, CSRF, CORS, HSTS/CSP, cache isolation, and authorization using **both valid and rejected cases**, backed by evidence from the appropriate execution layer. Only then can an application be considered secure **along the exact access path real users take**.
